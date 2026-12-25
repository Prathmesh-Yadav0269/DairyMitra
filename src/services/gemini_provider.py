"""Google Gemini ONLY sequential fallback provider abstraction.

Strict execution rules:
- Google Gemini is the sole external LLM provider.
- Calls models strictly sequentially: primary -> secondary -> tertiary -> caller offline fallback.
- Never calls multiple models in parallel.
- Never calls the next model after a successful response.
- Cascades ONLY on eligible transient/service errors (429/quota, timeout, 503/5xx, unavailable).
- Stops immediately on invalid requests (400), auth failures (401/403), invalid model IDs (404),
  or safety/policy refusals.
- Logs only model_id, latency_ms, sanitized status/error_class, and token usage (when available).
  Never logs raw prompts, farmer PII, financial amounts, API keys, or secrets.
- No Google Search grounding, no paid tools, no automatic billing changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
import time
from typing import Any

from src.config.settings import Settings
from src.core.logging_config import get_logger

_logger = get_logger("services.gemini")

_SENSITIVE_KEY_RE = re.compile(
    r"(name|phone|contact|mobile|email|address|farmer_id|user_id|actor_id|token|secret|password|api_key|uri|id$)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class GeminiCallResult:
    """Sanitized result metadata from a sequential Gemini invocation."""

    text: str
    model_used: str
    latency_ms: int
    status: str = "SUCCESS"
    token_usage: dict[str, int] = field(default_factory=dict)
    attempts: int = 1


class GeminiProviderError(RuntimeError):
    """Sanitized error raised when Gemini cannot satisfy a request."""

    def __init__(
        self,
        message: str,
        *,
        error_class: str,
        eligible_for_fallback: bool,
        model_attempted: str = "",
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.error_class = error_class
        self.eligible_for_fallback = eligible_for_fallback
        self.model_attempted = model_attempted
        self.status_code = status_code


def sanitize_prompt_payload(payload: Any) -> Any:
    """Recursively strip PII, IDs, secrets, and credential fields before sending context to Gemini."""
    if isinstance(payload, dict):
        cleaned: dict[str, Any] = {}
        for k, v in payload.items():
            ks = str(k)
            if _SENSITIVE_KEY_RE.search(ks):
                continue
            cleaned[ks] = sanitize_prompt_payload(v)
        return cleaned
    if isinstance(payload, list):
        return [sanitize_prompt_payload(item) for item in payload[:25]]
    return payload


def extract_status_code(exc: BaseException) -> int | None:
    for attr in ("code", "status_code", "http_status"):
        val = getattr(exc, attr, None)
        if isinstance(val, int) and 100 <= val <= 599:
            return val
    msg = str(exc)
    m = re.search(r"\b(400|401|403|404|408|429|500|502|503|504)\b", msg)
    return int(m.group(1)) if m else None


def classify_gemini_error(exc: BaseException) -> tuple[bool, bool, str, int | None]:
    """Return (eligible_for_next_model, retryable_same_model, error_class, status_code).

    Eligible fallback errors: 429/quota/rate limit, timeout/408/deadline, 500/502/503/504,
    service unavailable / connection reset.
    Non-eligible (stop immediately): 400 invalid arg, 401/403 auth, 404 invalid model ID,
    safety/policy refusal.
    """
    code = extract_status_code(exc)
    etype = type(exc).__name__
    msg_up = f"{etype} {exc}".upper()

    if isinstance(exc, GeminiProviderError):
        return exc.eligible_for_fallback, False, exc.error_class, exc.status_code

    # Explicit non-eligible config / request / auth / policy stops
    if code in (400, 401, 403, 404):
        cls_map = {
            400: "BAD_REQUEST",
            401: "AUTH_ERROR",
            403: "PERMISSION_DENIED",
            404: "MODEL_NOT_FOUND",
        }
        return False, False, cls_map[code], code
    if any(
        tok in msg_up
        for tok in (
            "API_KEY_INVALID",
            "INVALID_ARGUMENT",
            "UNAUTHENTICATED",
            "PERMISSION_DENIED",
            "NOT_FOUND",
            "MODEL NOT FOUND",
            "SAFETY",
            "POLICY",
            "BLOCKED",
            "RECITATION",
        )
    ):
        return False, False, "CONFIG_OR_POLICY_ERROR", code

    # Eligible transient / quota / outage errors
    if isinstance(exc, TimeoutError) or code == 408 or any(
        tok in msg_up for tok in ("TIMEOUT", "DEADLINE_EXCEEDED")
    ):
        return True, True, "TIMEOUT", code
    if code == 429 or any(
        tok in msg_up for tok in ("RESOURCE_EXHAUSTED", "RATE_LIMIT", "QUOTA", "TOO MANY REQUESTS")
    ):
        return True, False, "QUOTA_EXHAUSTED", 429
    if (code is not None and 500 <= code <= 599) or any(
        tok in msg_up for tok in ("UNAVAILABLE", "INTERNAL", "CONNECTION", "OVERLOADED", "SERVICE_UNAVAILABLE")
    ):
        return True, True, "SERVICE_UNAVAILABLE", code

    # Default fail-safe: treat unknown errors as non-cascading configuration/runtime error
    return False, False, etype, code


def resolve_configured_models(settings: Settings) -> list[str]:
    """Return ordered, deduplicated list of configured Gemini model IDs (never invents IDs)."""
    candidates = [
        (settings.gemini_primary_model or "").strip(),
        (settings.gemini_model or "").strip(),
        (settings.gemini_secondary_model or "").strip(),
        (settings.gemini_tertiary_model or "").strip(),
    ]
    models: list[str] = []
    for mid in candidates:
        if mid and mid not in models:
            models.append(mid)
    return models


class _GenAISDKRunner:
    """Thin wrapper over official google-genai SDK (free-tier compatible, no search grounding)."""

    def __init__(self, *, api_key: str, timeout_seconds: int, max_output_tokens: int) -> None:
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._max_output_tokens = max_output_tokens

    def invoke(self, *, model_id: str, system_prompt: str, user_prompt: str) -> tuple[str, dict[str, int]]:
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=self._api_key,
            http_options=types.HttpOptions(timeout=self._timeout_seconds * 1000),
        )
        response = client.models.generate_content(
            model=model_id,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
                max_output_tokens=self._max_output_tokens,
            ),
        )
        # Detect safety/policy block explicitly
        candidates = getattr(response, "candidates", None) or []
        if candidates:
            finish = str(getattr(candidates[0], "finish_reason", "") or "").upper()
            if any(b in finish for b in ("SAFETY", "RECITATION", "BLOCK", "PROHIBITED")):
                raise GeminiProviderError(
                    "Model response blocked by safety policy.",
                    error_class="POLICY_REFUSAL",
                    eligible_for_fallback=False,
                    model_attempted=model_id,
                )
        text = getattr(response, "text", None)
        if not isinstance(text, str) or not text.strip():
            raise GeminiProviderError(
                "Empty response returned by Gemini model.",
                error_class="EMPTY_RESPONSE",
                eligible_for_fallback=True,
                model_attempted=model_id,
            )
        usage: dict[str, int] = {}
        um = getattr(response, "usage_metadata", None)
        if um is not None:
            for src_attr, dst_key in (
                ("prompt_token_count", "prompt_tokens"),
                ("candidates_token_count", "completion_tokens"),
                ("total_token_count", "total_tokens"),
            ):
                val = getattr(um, src_attr, None)
                if isinstance(val, int):
                    usage[dst_key] = val
        return text.strip(), usage


class GeminiFallbackProvider:
    """Sequential multi-model Gemini provider with bounded retries & sanitized telemetry."""

    def __init__(
        self,
        settings: Settings,
        *,
        runner: Any | None = None,
        backoff_base_seconds: float = 0.3,
        sleep_fn: Any | None = None,
    ) -> None:
        self._settings = settings
        self._runner = runner
        self._models = resolve_configured_models(settings)
        self._backoff_base = max(0.0, float(backoff_base_seconds))
        self._sleep_fn = sleep_fn or time.sleep

    @property
    def configured_models(self) -> list[str]:
        return list(self._models)

    def generate_with_fallback(self, *, system_prompt: str, user_prompt: str) -> GeminiCallResult:
        if not self._settings.gemini_enabled:
            raise GeminiProviderError(
                "Gemini integration is explicitly disabled (GEMINI_ENABLED=false).",
                error_class="GEMINI_DISABLED",
                eligible_for_fallback=False,
            )
        api_key = self._settings.gemini_api_key.strip()
        if not api_key and self._runner is None:
            raise GeminiProviderError(
                "Gemini API key is not configured.",
                error_class="NO_API_KEY",
                eligible_for_fallback=False,
            )
        if not self._models:
            raise GeminiProviderError(
                "No Gemini model IDs configured.",
                error_class="NO_MODEL_CONFIGURED",
                eligible_for_fallback=False,
            )

        max_chars = int(self._settings.gemini_max_prompt_chars)
        safe_user_prompt = user_prompt[:max_chars]
        max_retries = max(0, min(int(self._settings.gemini_max_retries), 3))
        runner = self._runner or _GenAISDKRunner(
            api_key=api_key,
            timeout_seconds=self._settings.gemini_timeout_seconds,
            max_output_tokens=self._settings.gemini_max_output_tokens,
        )

        last_err: GeminiProviderError | None = None
        total_attempts = 0

        for model_id in self._models:
            for retry_idx in range(max_retries + 1):
                total_attempts += 1
                started = time.perf_counter()
                try:
                    raw_text, usage = runner.invoke(
                        model_id=model_id,
                        system_prompt=system_prompt,
                        user_prompt=safe_user_prompt,
                    )
                    if not isinstance(raw_text, str) or not raw_text.strip():
                        raise GeminiProviderError(
                            "Invalid or empty text output from Gemini model.",
                            error_class="INVALID_OUTPUT",
                            eligible_for_fallback=True,
                            model_attempted=model_id,
                        )
                    # Cap displayed output conservatively
                    clean_text = raw_text.strip()[:8000]
                    latency_ms = int((time.perf_counter() - started) * 1000)
                    _logger.info(
                        "gemini_call model=%s status=SUCCESS latency_ms=%d attempts=%d tokens=%s",
                        model_id,
                        latency_ms,
                        total_attempts,
                        usage.get("total_tokens", "n/a"),
                    )
                    return GeminiCallResult(
                        text=clean_text,
                        model_used=model_id,
                        latency_ms=latency_ms,
                        status="SUCCESS",
                        token_usage=usage,
                        attempts=total_attempts,
                    )
                except Exception as exc:
                    latency_ms = int((time.perf_counter() - started) * 1000)
                    eligible, retry_same, err_cls, code = classify_gemini_error(exc)
                    _logger.warning(
                        "gemini_call model=%s status=%s code=%s eligible_fallback=%s latency_ms=%d attempt=%d",
                        model_id,
                        err_cls,
                        code if code is not None else "n/a",
                        eligible,
                        latency_ms,
                        total_attempts,
                    )
                    last_err = GeminiProviderError(
                        f"Gemini model call failed ({err_cls}).",
                        error_class=err_cls,
                        eligible_for_fallback=eligible,
                        model_attempted=model_id,
                        status_code=code,
                    )
                    if not eligible:
                        # Do NOT cascade on 400 / 401 / 403 / 404 / policy refusal!
                        raise last_err from None
                    if retry_same and retry_idx < max_retries:
                        if self._backoff_base > 0:
                            delay = min(2.0, self._backoff_base * (2 ** retry_idx))
                            self._sleep_fn(delay)
                        continue
                    # Move sequentially to next configured Gemini model
                    break

        raise last_err or GeminiProviderError(
            "All configured Gemini models failed.",
            error_class="ALL_MODELS_FAILED",
            eligible_for_fallback=True,
        )
