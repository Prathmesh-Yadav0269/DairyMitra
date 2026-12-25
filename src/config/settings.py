"""Centralized environment-based configuration for DairyMitra."""

from functools import lru_cache
import re
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

from pydantic import Field, ValidationError as PydanticValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.core.exceptions import ConfigurationError

_PLACEHOLDER_PREFIX = "CHANGE_ME"
_SUPPORTED_LANGUAGES = ("en", "hi", "mr")


def redact_mongo_uri(uri: str) -> str:
    """Mask userinfo credentials inside a MongoDB connection URI."""
    if not uri:
        return ""
    try:
        parts = urlsplit(uri)
        if parts.username or parts.password:
            host_part = parts.hostname or ""
            if parts.port:
                host_part = f"{host_part}:{parts.port}"
            netloc = f"***:***@{host_part}"
            return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
    except Exception:
        pass
    return re.sub(r"://[^/@]+@", "://***:***@", uri)


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        protected_namespaces=("settings_",),
    )

    app_env: Literal["development", "test", "production"] = Field(default="development")
    app_name: str = Field(default="DairyMitra")
    app_secret_key: str = Field(...)
    default_language: Literal["en", "hi", "mr"] = Field(default="en")

    mongodb_uri: str = Field(...)
    mongodb_db_name: str = Field(default="dairymitra_db")
    mongodb_connect_timeout_ms: int = Field(default=5000, ge=500, le=60000)
    mongodb_server_selection_timeout_ms: int = Field(default=5000, ge=500, le=60000)
    mongodb_socket_timeout_ms: int = Field(default=20000, ge=1000, le=120000)
    mongodb_max_pool_size: int = Field(default=50, ge=5, le=200)

    session_ttl_minutes: int = Field(default=480, ge=5, le=10080)
    bcrypt_rounds: int = Field(default=12, ge=4, le=16)
    password_min_length: int = Field(default=8, ge=8, le=128)
    max_failed_login_attempts: int = Field(default=5, ge=1, le=20)
    lockout_minutes: int = Field(default=15, ge=1, le=1440)

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(default="INFO")
    model_artifacts_dir: str = Field(default="models_store")

    # Isolated Demo Mode (never modifies live dairymitra_db)
    demo_mode: bool = Field(default=False)
    demo_db_name: str = Field(default="dairymitra_demo_db")

    # Phase 7: Forecast data-quality guardrails (DEC-05)
    forecast_min_observed_days: int = Field(default=14, ge=7, le=365)
    forecast_max_missing_ratio: float = Field(default=0.30, ge=0.0, le=1.0)

    # Google Gemini ONLY sequential fallback configuration (backend-only; never expose key)
    gemini_enabled: bool = Field(default=True)
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="")
    gemini_primary_model: str = Field(default="")
    gemini_secondary_model: str = Field(default="")
    gemini_tertiary_model: str = Field(default="")
    gemini_timeout_seconds: int = Field(default=30, ge=5, le=120)
    gemini_max_retries: int = Field(default=1, ge=0, le=3)
    gemini_max_output_tokens: int = Field(default=512, ge=64, le=2048)
    gemini_max_prompt_chars: int = Field(default=4000, ge=500, le=12000)
    rag_knowledge_dir: str = Field(default="knowledge_base")
    rag_chunk_size: int = Field(default=600, ge=150, le=2000)
    rag_chunk_overlap: int = Field(default=100, ge=0, le=500)
    rag_top_k: int = Field(default=4, ge=1, le=12)
    rag_min_similarity: float = Field(default=0.12, ge=0.0, le=1.0)

    @property
    def effective_db_name(self) -> str:
        """Return isolated demo DB when demo_mode is active, else configured mongodb_db_name."""
        if self.demo_mode:
            return self.demo_db_name.strip() or "dairymitra_demo_db"
        return self.mongodb_db_name

    @property
    def is_demo_dataset(self) -> bool:
        return bool(self.demo_mode) or self.effective_db_name.strip().lower().endswith("_demo_db")

    @property
    def gemini_model_chain(self) -> list[str]:
        items = [
            (self.gemini_primary_model or "").strip(),
            (self.gemini_model or "").strip(),
            (self.gemini_secondary_model or "").strip(),
            (self.gemini_tertiary_model or "").strip(),
        ]
        out: list[str] = []
        for mid in items:
            if mid and mid not in out:
                out.append(mid)
        return out

    @field_validator("app_secret_key")
    @classmethod
    def _validate_secret_key(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or cleaned.startswith(_PLACEHOLDER_PREFIX):
            raise ValueError("APP_SECRET_KEY must be set to a secure non-placeholder value.")
        if len(cleaned) < 32:
            raise ValueError("APP_SECRET_KEY must be at least 32 characters long.")
        return cleaned

    @field_validator("mongodb_uri")
    @classmethod
    def _validate_mongodb_uri(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("MONGODB_URI must not be empty.")
        if not (cleaned.startswith("mongodb://") or cleaned.startswith("mongodb+srv://")):
            raise ValueError("MONGODB_URI must start with mongodb:// or mongodb+srv://.")
        return cleaned

    @field_validator("mongodb_db_name")
    @classmethod
    def _validate_db_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("MONGODB_DB_NAME must not be empty.")
        return cleaned

    @field_validator("default_language")
    @classmethod
    def _validate_language(cls, value: str) -> str:
        if value not in _SUPPORTED_LANGUAGES:
            raise ValueError(f"DEFAULT_LANGUAGE must be one of {_SUPPORTED_LANGUAGES}.")
        return value

    def validate_runtime_security(self) -> None:
        """Enforce stricter security checks for non-test environments."""
        if self.app_env != "test" and self.bcrypt_rounds < 10:
            raise ConfigurationError(
                user_message="Application security configuration is invalid.",
                details={"reason": "BCRYPT_ROUNDS must be at least 10 outside test environment."},
            )

    @property
    def is_gemini_active(self) -> bool:
        """True only when GEMINI_ENABLED is true, an API key is set, and a model chain exists."""
        return bool(self.gemini_enabled and self.gemini_api_key.strip() and self.gemini_model_chain)

    def safe_summary(self) -> dict[str, object]:
        """Return non-sensitive diagnostic summary of current configuration."""
        active = self.is_gemini_active
        return {
            "app_env": self.app_env,
            "app_name": self.app_name,
            "default_language": self.default_language,
            "mongodb_uri_masked": redact_mongo_uri(self.mongodb_uri),
            "mongodb_db_name": self.effective_db_name,
            "demo_mode": self.is_demo_dataset,
            "session_ttl_minutes": self.session_ttl_minutes,
            "password_min_length": self.password_min_length,
            "log_level": self.log_level,
            "gemini_enabled": self.gemini_enabled,
            "gemini_configured": active,
            "gemini_model": (self.gemini_model_chain[0] if self.gemini_model_chain else "Not configured") if self.gemini_enabled else "Not configured",
            "gemini_fallback_count": len(self.gemini_model_chain) if active else 0,
            "rag_knowledge_dir": self.rag_knowledge_dir,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load, validate, and cache application settings."""
    try:
        settings = Settings()
        settings.validate_runtime_security()
        return settings
    except PydanticValidationError as exc:
        raise ConfigurationError(
            user_message="Application configuration is missing or invalid. Check environment settings.",
            details={"validation_errors": str(exc)},
        ) from exc


def clear_settings_cache() -> None:
    """Clear cached settings instance (useful for tests)."""
    get_settings.cache_clear()
