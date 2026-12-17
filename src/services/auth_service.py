"""Authentication and server-side session management service."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from bson import ObjectId

from src.config.settings import Settings
from src.core.exceptions import (
    AccountInactiveError,
    AccountLockedError,
    AuthenticationError,
)
from src.core.validators import validate_username
from src.db.repositories.base import utc_now
from src.db.repositories.session_repo import SessionRepository
from src.db.repositories.user_repo import UserRepository
from src.security.password import (
    generate_session_token,
    hash_session_token,
    verify_password,
)
from src.security.rbac import ActorContext
from src.security.roles import parse_role
from src.services.audit_service import AuditOutcome, AuditService


@dataclass(frozen=True)
class LoginResult:
    """Result returned on successful authentication."""

    actor: ActorContext
    raw_token: str
    expires_at: datetime


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _build_actor(user_doc: dict, *, session_id: str | None = None) -> ActorContext:
    return ActorContext(
        user_id=str(user_doc["_id"]),
        username=user_doc["username"],
        full_name=user_doc["full_name"],
        role=parse_role(user_doc["role"]),
        is_active=bool(user_doc.get("is_active", False)),
        preferred_language=user_doc.get("preferred_language", "en"),
        session_id=session_id,
    )


class AuthService:
    """Handles login, logout, password verification, and session validation."""

    def __init__(
        self,
        *,
        user_repo: UserRepository,
        session_repo: SessionRepository,
        audit_service: AuditService,
        settings: Settings,
    ) -> None:
        self._users = user_repo
        self._sessions = session_repo
        self._audit = audit_service
        self._settings = settings

    def login(self, username: str, password: str) -> LoginResult:
        """Authenticate user credentials and create a server-side session."""
        if not isinstance(password, str) or not password:
            raise AuthenticationError("Invalid username or password.")

        try:
            normalized_username = validate_username(username)
        except Exception:
            self._audit.safe_log_event(
                actor_id=None,
                actor_username=str(username)[:32] if username else "anonymous",
                actor_role="UNAUTHENTICATED",
                action="login",
                module="auth",
                outcome=AuditOutcome.FAILURE,
                metadata={"reason": "invalid_username_format"},
            )
            raise AuthenticationError("Invalid username or password.")

        user_doc = self._users.find_by_username(normalized_username)
        if user_doc is None:
            self._audit.safe_log_event(
                actor_id=None,
                actor_username=normalized_username,
                actor_role="UNAUTHENTICATED",
                action="login",
                module="auth",
                outcome=AuditOutcome.FAILURE,
                metadata={"reason": "user_not_found"},
            )
            raise AuthenticationError("Invalid username or password.")

        user_id = str(user_doc["_id"])
        user_role = str(user_doc.get("role", "UNKNOWN"))

        if not user_doc.get("is_active", False):
            self._audit.safe_log_event(
                actor_id=user_id,
                actor_username=normalized_username,
                actor_role=user_role,
                action="login",
                module="auth",
                resource_id=user_id,
                outcome=AuditOutcome.FAILURE,
                metadata={"reason": "account_inactive"},
            )
            raise AccountInactiveError()

        now = utc_now()
        locked_until = user_doc.get("locked_until")
        if isinstance(locked_until, datetime) and _ensure_utc(locked_until) > now:
            self._audit.safe_log_event(
                actor_id=user_id,
                actor_username=normalized_username,
                actor_role=user_role,
                action="login",
                module="auth",
                resource_id=user_id,
                outcome=AuditOutcome.FAILURE,
                metadata={"reason": "account_locked"},
            )
            raise AccountLockedError()

        if not verify_password(password, user_doc.get("password_hash", "")):
            attempts = int(user_doc.get("failed_login_attempts", 0)) + 1
            new_lock: datetime | None = None
            if attempts >= self._settings.max_failed_login_attempts:
                new_lock = now + timedelta(minutes=self._settings.lockout_minutes)
            self._users.record_login_failure(
                user_doc["_id"],
                failed_attempts=attempts,
                locked_until=new_lock,
            )
            self._audit.safe_log_event(
                actor_id=user_id,
                actor_username=normalized_username,
                actor_role=user_role,
                action="login",
                module="auth",
                resource_id=user_id,
                outcome=AuditOutcome.FAILURE,
                metadata={"reason": "invalid_password", "failed_attempts": attempts},
            )
            if new_lock is not None:
                raise AccountLockedError()
            raise AuthenticationError("Invalid username or password.")

        self._users.reset_login_state(user_doc["_id"])

        raw_token = generate_session_token()
        token_hash = hash_session_token(raw_token, self._settings.app_secret_key)
        expires_at = now + timedelta(minutes=self._settings.session_ttl_minutes)
        session_doc = self._sessions.create(
            {
                "token_hash": token_hash,
                "user_id": user_doc["_id"],
                "username": normalized_username,
                "role": user_role,
                "expires_at": expires_at,
                "is_active": True,
            }
        )

        actor = _build_actor(user_doc, session_id=str(session_doc["_id"]))
        self._audit.safe_log_event(
            actor_id=actor.user_id,
            actor_username=actor.username,
            actor_role=actor.role.value,
            action="login",
            module="auth",
            resource_id=actor.user_id,
            outcome=AuditOutcome.SUCCESS,
            metadata={"session_id": actor.session_id},
        )
        return LoginResult(actor=actor, raw_token=raw_token, expires_at=expires_at)

    def validate_session(self, raw_token: str | None) -> ActorContext:
        """Validate an opaque session token and verify active user status."""
        if not isinstance(raw_token, str) or not raw_token.strip():
            raise AuthenticationError("Authentication is required.")

        token_hash = hash_session_token(raw_token.strip(), self._settings.app_secret_key)
        session_doc = self._sessions.find_active_by_token_hash(token_hash)
        if session_doc is None:
            raise AuthenticationError("Session is invalid or has expired.")

        user_id = session_doc.get("user_id")
        if not isinstance(user_id, ObjectId):
            self._sessions.revoke_by_token_hash(token_hash)
            raise AuthenticationError("Session is invalid.")

        user_doc = self._users.find_by_id(user_id)
        if user_doc is None:
            self._sessions.revoke_by_token_hash(token_hash)
            raise AuthenticationError("Account no longer exists.")

        if not user_doc.get("is_active", False):
            self._sessions.revoke_all_for_user(user_id)
            raise AccountInactiveError()

        self._sessions.touch(session_doc["_id"])
        return _build_actor(user_doc, session_id=str(session_doc["_id"]))

    def logout(self, raw_token: str | None) -> bool:
        """Invalidate an active session and record logout audit event."""
        if not isinstance(raw_token, str) or not raw_token.strip():
            return False

        token_hash = hash_session_token(raw_token.strip(), self._settings.app_secret_key)
        session_doc = self._sessions.find_active_by_token_hash(token_hash)
        revoked = self._sessions.revoke_by_token_hash(token_hash)

        if revoked:
            actor_id = str(session_doc["user_id"]) if session_doc and "user_id" in session_doc else None
            actor_username = session_doc.get("username") if session_doc else "unknown"
            actor_role = session_doc.get("role") if session_doc else "UNKNOWN"
            self._audit.safe_log_event(
                actor_id=actor_id,
                actor_username=actor_username,
                actor_role=actor_role,
                action="logout",
                module="auth",
                resource_id=actor_id,
                outcome=AuditOutcome.SUCCESS,
            )
        return revoked
