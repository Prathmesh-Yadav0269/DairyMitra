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

    session_ttl_minutes: int = Field(default=480, ge=5, le=10080)
    bcrypt_rounds: int = Field(default=12, ge=4, le=16)
    password_min_length: int = Field(default=8, ge=8, le=128)
    max_failed_login_attempts: int = Field(default=5, ge=1, le=20)
    lockout_minutes: int = Field(default=15, ge=1, le=1440)

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(default="INFO")
    model_artifacts_dir: str = Field(default="models_store")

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

    def safe_summary(self) -> dict[str, object]:
        """Return non-sensitive diagnostic summary of current configuration."""
        return {
            "app_env": self.app_env,
            "app_name": self.app_name,
            "default_language": self.default_language,
            "mongodb_uri_masked": redact_mongo_uri(self.mongodb_uri),
            "mongodb_db_name": self.mongodb_db_name,
            "session_ttl_minutes": self.session_ttl_minutes,
            "password_min_length": self.password_min_length,
            "log_level": self.log_level,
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
