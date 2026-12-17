"""Typed application exceptions with safe user-facing messages."""

from typing import Any


class DairyMitraError(Exception):
    """Base exception for all DairyMitra domain and infrastructure errors."""

    error_code: str = "INTERNAL_ERROR"
    default_user_message: str = "An unexpected application error occurred."

    def __init__(
        self,
        user_message: str | None = None,
        *,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.user_message = user_message or self.default_user_message
        if error_code:
            self.error_code = error_code
        self.details = details or {}
        super().__init__(self.user_message)


class ConfigurationError(DairyMitraError):
    """Raised when environment or application configuration is missing or invalid."""

    error_code = "CONFIGURATION_ERROR"
    default_user_message = "Application configuration is invalid or incomplete."


class DatabaseError(DairyMitraError):
    """Raised on database connectivity or persistence errors without leaking internals."""

    error_code = "DATABASE_ERROR"
    default_user_message = "Database service is temporarily unavailable."


class ValidationError(DairyMitraError):
    """Raised when input data fails type, format, or constraint validation."""

    error_code = "VALIDATION_ERROR"
    default_user_message = "Provided input is invalid."

    def __init__(
        self,
        user_message: str | None = None,
        *,
        field: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        merged_details = dict(details or {})
        if field:
            merged_details["field"] = field
        self.field = field
        super().__init__(user_message, details=merged_details)


class AuthenticationError(DairyMitraError):
    """Raised when credentials or session tokens fail verification."""

    error_code = "AUTHENTICATION_ERROR"
    default_user_message = "Invalid credentials or expired session."


class AccountInactiveError(AuthenticationError):
    """Raised when an inactive/deactivated user attempts to authenticate or act."""

    error_code = "ACCOUNT_INACTIVE"
    default_user_message = "Your account is inactive. Contact an administrator."


class AccountLockedError(AuthenticationError):
    """Raised when too many failed login attempts temporarily lock an account."""

    error_code = "ACCOUNT_LOCKED"
    default_user_message = "Account is temporarily locked due to failed login attempts."


class AuthorizationError(DairyMitraError):
    """Raised when an authenticated actor lacks required permission."""

    error_code = "AUTHORIZATION_ERROR"
    default_user_message = "You are not authorized to perform this action."


class ConflictError(DairyMitraError):
    """Raised when a unique constraint or state conflict occurs."""

    error_code = "CONFLICT_ERROR"
    default_user_message = "A record with these details already exists."


class NotFoundError(DairyMitraError):
    """Raised when a requested entity does not exist."""

    error_code = "NOT_FOUND"
    default_user_message = "Requested record was not found."
