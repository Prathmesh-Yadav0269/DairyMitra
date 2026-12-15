"""Centralized audit logging service with sensitive-data redaction."""

from enum import Enum
import re
from typing import Any

from src.config.settings import redact_mongo_uri
from src.core.exceptions import DatabaseError, ValidationError
from src.core.logging_config import get_logger
from src.core.validators import require_non_empty_str
from src.db.repositories.audit_repo import AuditRepository
from src.db.repositories.base import utc_now
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize

_logger = get_logger("services.audit")

_SENSITIVE_KEY_MARKERS = frozenset(
    {
        "password",
        "passwd",
        "pwd",
        "password_hash",
        "secret",
        "app_secret_key",
        "secret_key",
        "token",
        "token_hash",
        "raw_token",
        "session_token",
        "api_key",
        "credential",
        "credentials",
        "mongodb_uri",
        "connection_string",
        "authorization",
    }
)
_INLINE_SECRET_RE = re.compile(
    r"(?i)(password|passwd|secret|token|api_key)\s*[=:]\s*['\"]?[^\s,;'\"]+"
)


class AuditOutcome(str, Enum):
    """Standardized outcomes for audit trail events."""

    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    DENIED = "DENIED"


def _is_sensitive_key(key: str) -> bool:
    normalized = key.strip().lower()
    if normalized in _SENSITIVE_KEY_MARKERS:
        return True
    return any(
        marker in normalized
        for marker in ("password", "passwd", "secret", "token", "credential", "api_key")
    )


def sanitize_audit_value(value: Any) -> Any:
    """Recursively scrub credentials, secrets, and URIs from audit metadata."""
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if _is_sensitive_key(key_str):
                sanitized[key_str] = "[REDACTED]"
            else:
                sanitized[key_str] = sanitize_audit_value(v)
        return sanitized
    if isinstance(value, (list, tuple)):
        return [sanitize_audit_value(item) for item in value]
    if isinstance(value, str):
        masked = redact_mongo_uri(value)
        masked = _INLINE_SECRET_RE.sub(r"\1=[REDACTED]", masked)
        return masked
    return value


class AuditService:
    """Centralized append-only audit logger for Phase 1 and future modules."""

    def __init__(self, audit_repo: AuditRepository) -> None:
        self._repo = audit_repo

    def log_event(
        self,
        *,
        actor_id: str | None,
        actor_username: str | None,
        actor_role: str | None,
        action: str,
        module: str,
        outcome: AuditOutcome | str,
        resource_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Validate, sanitize, and persist an immutable audit log event."""
        clean_action = require_non_empty_str(action, "action", min_len=2, max_len=120)
        clean_module = require_non_empty_str(module, "module", min_len=2, max_len=64)

        if isinstance(outcome, AuditOutcome):
            clean_outcome = outcome.value
        elif isinstance(outcome, str):
            try:
                clean_outcome = AuditOutcome(outcome.strip().upper()).value
            except ValueError as exc:
                raise ValidationError("Invalid audit outcome.", field="outcome") from exc
        else:
            raise ValidationError("Audit outcome must be a valid outcome.", field="outcome")

        clean_metadata = sanitize_audit_value(metadata or {})
        if not isinstance(clean_metadata, dict):
            clean_metadata = {"detail": str(clean_metadata)}

        event = {
            "actor_id": actor_id or "anonymous",
            "actor_username": actor_username or "anonymous",
            "actor_role": actor_role or "UNAUTHENTICATED",
            "action": clean_action,
            "module": clean_module,
            "resource_id": str(resource_id) if resource_id is not None else None,
            "outcome": clean_outcome,
            "timestamp": utc_now(),
            "metadata": clean_metadata,
        }
        return self._repo.append_event(event)

    def safe_log_event(
        self,
        *,
        actor_id: str | None,
        actor_username: str | None,
        actor_role: str | None,
        action: str,
        module: str,
        outcome: AuditOutcome | str,
        resource_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str | None:
        """Best-effort audit logging when an operation is already failing."""
        try:
            return self.log_event(
                actor_id=actor_id,
                actor_username=actor_username,
                actor_role=actor_role,
                action=action,
                module=module,
                outcome=outcome,
                resource_id=resource_id,
                metadata=metadata,
            )
        except (DatabaseError, ValidationError) as exc:
            _logger.error("Audit log persistence failed for %s.%s: %s", module, action, exc.error_code)
            return None

    def list_events(
        self,
        actor: ActorContext | None,
        *,
        module: str | None = None,
        action: str | None = None,
        outcome: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Query audit events after verifying AUDIT_READ permission."""
        authorize(actor, Permission.AUDIT_READ, audit_service=self, module="audit")
        bounded_limit = max(1, min(int(limit), 500))
        events = self._repo.list_events(
            module=module,
            action=action,
            outcome=outcome,
            limit=bounded_limit,
        )
        for item in events:
            if "_id" in item:
                item["id"] = str(item.pop("_id"))
        return events
