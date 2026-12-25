"""Phase 1 user management service with service-layer RBAC enforcement."""

from typing import Any

from src.config.settings import Settings
from src.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from src.core.validators import (
    require_non_empty_str,
    validate_bool,
    validate_email,
    validate_language,
    validate_object_id,
    validate_password_strength,
    validate_username,
)
from src.db.repositories.session_repo import SessionRepository
from src.db.repositories.user_repo import UserRepository
from src.security.password import hash_password, verify_password
from src.security.permissions import Permission
from src.security.rbac import (
    ActorContext,
    authorize,
    authorize_role_assignment,
)
from src.security.roles import Role, parse_role
from src.services.audit_service import AuditOutcome, AuditService

_UNSET = object()


def to_public_user(user_doc: dict[str, Any]) -> dict[str, Any]:
    """Convert raw MongoDB user document into a safe public dictionary without secrets."""
    return {
        "id": str(user_doc["_id"]),
        "username": user_doc["username"],
        "full_name": user_doc["full_name"],
        "email": user_doc.get("email"),
        "role": user_doc["role"],
        "is_active": bool(user_doc.get("is_active", False)),
        "preferred_language": user_doc.get("preferred_language", "en"),
        "created_at": user_doc.get("created_at"),
        "updated_at": user_doc.get("updated_at"),
        "last_login_at": user_doc.get("last_login_at"),
    }


class UserService:
    """Service-layer user provisioning, role assignment, and status management."""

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

    def bootstrap_initial_admin(
        self,
        *,
        username: str,
        password: str,
        full_name: str = "System Administrator",
        email: str | None = None,
        preferred_language: str = "en",
    ) -> dict[str, Any]:
        """Create the first ADMIN account when no ADMIN exists in the system."""
        existing_admin_count = self._users.count_users(role=Role.ADMIN.value)
        if existing_admin_count > 0:
            self._audit.safe_log_event(
                actor_id="cli_bootstrap",
                actor_username="cli_bootstrap",
                actor_role="SYSTEM",
                action="bootstrap_admin",
                module="users",
                outcome=AuditOutcome.FAILURE,
                metadata={"reason": "admin_already_exists"},
            )
            raise ConflictError("An ADMIN account already exists in DairyMitra.")

        clean_username = validate_username(username)
        clean_password = validate_password_strength(
            password,
            min_length=self._settings.password_min_length,
        )
        clean_name = require_non_empty_str(full_name, "full_name", min_len=2, max_len=120)
        clean_email = validate_email(email, required=False)
        clean_lang = validate_language(preferred_language)

        password_hash = hash_password(clean_password, rounds=self._settings.bcrypt_rounds)
        created = self._users.create(
            {
                "username": clean_username,
                "password_hash": password_hash,
                "full_name": clean_name,
                "email": clean_email,
                "role": Role.ADMIN.value,
                "is_active": True,
                "preferred_language": clean_lang,
                "created_by": "cli_bootstrap",
            }
        )
        public_user = to_public_user(created)
        self._audit.safe_log_event(
            actor_id="cli_bootstrap",
            actor_username="cli_bootstrap",
            actor_role="SYSTEM",
            action="bootstrap_admin",
            module="users",
            resource_id=public_user["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={"username": clean_username, "role": Role.ADMIN.value},
        )
        return public_user

    def create_user(
        self,
        actor: ActorContext | None,
        *,
        username: str,
        password: str,
        full_name: str,
        role: Role | str,
        email: str | None = None,
        is_active: bool = True,
        preferred_language: str = "en",
    ) -> dict[str, Any]:
        """Create a new user after enforcing USERS_CREATE and USERS_ROLE_ASSIGN."""
        verified_actor = authorize(
            actor,
            Permission.USERS_CREATE,
            audit_service=self._audit,
            module="users",
        )
        validated_role = authorize_role_assignment(
            verified_actor,
            role,
            audit_service=self._audit,
        )

        clean_username = validate_username(username)
        clean_password = validate_password_strength(
            password,
            min_length=self._settings.password_min_length,
        )
        clean_name = require_non_empty_str(full_name, "full_name", min_len=2, max_len=120)
        clean_email = validate_email(email, required=False)
        clean_active = validate_bool(is_active, "is_active")
        clean_lang = validate_language(preferred_language)

        if self._users.find_by_username(clean_username) is not None:
            raise ConflictError("Username is already taken.")
        if clean_email and self._users.find_by_email(clean_email) is not None:
            raise ConflictError("Email address is already in use.")

        password_hash = hash_password(clean_password, rounds=self._settings.bcrypt_rounds)
        created = self._users.create(
            {
                "username": clean_username,
                "password_hash": password_hash,
                "full_name": clean_name,
                "email": clean_email,
                "role": validated_role.value,
                "is_active": clean_active,
                "preferred_language": clean_lang,
                "created_by": verified_actor.user_id,
            }
        )
        public_user = to_public_user(created)
        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="create_user",
            module="users",
            resource_id=public_user["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "username": clean_username,
                "assigned_role": validated_role.value,
                "is_active": clean_active,
            },
        )
        return public_user

    def get_user(self, actor: ActorContext | None, user_id: str) -> dict[str, Any]:
        """Fetch user details; self-read allowed via AUTH_SELF_READ, others need USERS_READ."""
        obj_id = validate_object_id(user_id, "user_id")
        if actor is not None and actor.user_id == str(obj_id):
            authorize(actor, Permission.AUTH_SELF_READ, audit_service=self._audit, module="users")
        else:
            authorize(
                actor,
                Permission.USERS_READ,
                audit_service=self._audit,
                module="users",
                resource_id=str(obj_id),
            )
        doc = self._users.find_by_id(obj_id)
        if doc is None:
            raise NotFoundError("User account not found.")
        return to_public_user(doc)

    def list_users(
        self,
        actor: ActorContext | None,
        *,
        role: Role | str | None = None,
        is_active: bool | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        """List user accounts after verifying USERS_READ permission."""
        authorize(actor, Permission.USERS_READ, audit_service=self._audit, module="users")
        role_filter = parse_role(role).value if role is not None else None
        active_filter = validate_bool(is_active, "is_active") if is_active is not None else None
        bounded_limit = max(1, min(int(limit), 200))
        bounded_skip = max(0, int(skip))
        docs = self._users.list_users(
            role=role_filter,
            is_active=active_filter,
            limit=bounded_limit,
            skip=bounded_skip,
        )
        return [to_public_user(doc) for doc in docs]

    def assign_role(
        self,
        actor: ActorContext | None,
        target_user_id: str,
        new_role: Role | str,
    ) -> dict[str, Any]:
        """Assign a new role to an existing user with last-admin protection."""
        obj_id = validate_object_id(target_user_id, "user_id")
        verified_actor = authorize(
            actor,
            Permission.USERS_ROLE_ASSIGN,
            audit_service=self._audit,
            module="users",
            resource_id=str(obj_id),
        )
        validated_role = authorize_role_assignment(
            verified_actor,
            new_role,
            audit_service=self._audit,
            resource_id=str(obj_id),
        )

        target_doc = self._users.find_by_id(obj_id)
        if target_doc is None:
            raise NotFoundError("User account not found.")

        old_role = target_doc["role"]
        if (
            old_role == Role.ADMIN.value
            and validated_role != Role.ADMIN
            and target_doc.get("is_active", False)
            and self._users.count_users(role=Role.ADMIN.value, is_active=True) <= 1
        ):
            raise ValidationError("Cannot demote the last active ADMIN account.", field="role")

        updated = self._users.update_fields(obj_id, {"role": validated_role.value})
        if updated is None:
            raise NotFoundError("User account not found.")

        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="assign_role",
            module="users",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={"old_role": old_role, "new_role": validated_role.value},
        )
        return to_public_user(updated)

    def set_user_active_status(
        self,
        actor: ActorContext | None,
        target_user_id: str,
        is_active: bool,
    ) -> dict[str, Any]:
        """Activate or deactivate a user account and revoke active sessions on deactivation."""
        obj_id = validate_object_id(target_user_id, "user_id")
        verified_actor = authorize(
            actor,
            Permission.USERS_STATUS_UPDATE,
            audit_service=self._audit,
            module="users",
            resource_id=str(obj_id),
        )
        clean_active = validate_bool(is_active, "is_active")

        target_doc = self._users.find_by_id(obj_id)
        if target_doc is None:
            raise NotFoundError("User account not found.")

        if not clean_active:
            if str(obj_id) == verified_actor.user_id:
                raise ValidationError(
                    "You cannot deactivate your own active account.",
                    field="is_active",
                )
            if (
                target_doc.get("role") == Role.ADMIN.value
                and target_doc.get("is_active", False)
                and self._users.count_users(role=Role.ADMIN.value, is_active=True) <= 1
            ):
                raise ValidationError(
                    "Cannot deactivate the last active ADMIN account.",
                    field="is_active",
                )

        updated = self._users.update_fields(obj_id, {"is_active": clean_active})
        if updated is None:
            raise NotFoundError("User account not found.")

        revoked_sessions = 0
        if not clean_active:
            revoked_sessions = self._sessions.revoke_all_for_user(obj_id)

        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="activate_user" if clean_active else "deactivate_user",
            module="users",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "is_active": clean_active,
                "revoked_sessions": revoked_sessions,
            },
        )
        return to_public_user(updated)

    def update_user_profile(
        self,
        actor: ActorContext | None,
        target_user_id: str,
        *,
        full_name: str | None = None,
        email: Any = _UNSET,
        preferred_language: str | None = None,
    ) -> dict[str, Any]:
        """Update non-privilege profile fields after verifying USERS_UPDATE permission."""
        obj_id = validate_object_id(target_user_id, "user_id")
        verified_actor = authorize(
            actor,
            Permission.USERS_UPDATE,
            audit_service=self._audit,
            module="users",
            resource_id=str(obj_id),
        )

        updates: dict[str, Any] = {}
        if full_name is not None:
            updates["full_name"] = require_non_empty_str(
                full_name,
                "full_name",
                min_len=2,
                max_len=120,
            )
        if email is not _UNSET:
            clean_email = validate_email(email, required=False)
            if clean_email:
                existing = self._users.find_by_email(clean_email)
                if existing is not None and existing["_id"] != obj_id:
                    raise ConflictError("Email address is already in use.")
            updates["email"] = clean_email
        if preferred_language is not None:
            updates["preferred_language"] = validate_language(preferred_language)

        if not updates:
            raise ValidationError("No profile fields provided for update.")

        updated = self._users.update_fields(obj_id, updates)
        if updated is None:
            raise NotFoundError("User account not found.")

        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="update_user",
            module="users",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={"updated_fields": sorted(updates.keys())},
        )
        return to_public_user(updated)

    def change_password(
        self,
        actor: ActorContext | None,
        *,
        current_password: str,
        new_password: str,
    ) -> dict[str, Any]:
        """Allow an authenticated user to change their own password."""
        verified_actor = authorize(
            actor,
            Permission.AUTH_SELF_READ,
            audit_service=self._audit,
            module="users",
        )
        obj_id = validate_object_id(verified_actor.user_id, "user_id")
        user_doc = self._users.find_by_id(obj_id)
        if user_doc is None:
            raise NotFoundError("User account not found.")

        if not isinstance(current_password, str) or not verify_password(
            current_password, user_doc.get("password_hash", "")
        ):
            self._audit.safe_log_event(
                actor_id=verified_actor.user_id,
                actor_username=verified_actor.username,
                actor_role=verified_actor.role.value,
                action="change_password",
                module="users",
                resource_id=str(obj_id),
                outcome=AuditOutcome.FAILURE,
                metadata={"reason": "invalid_current_password"},
            )
            raise AuthenticationError("Current password is incorrect.")

        clean_new = validate_password_strength(
            new_password,
            min_length=self._settings.password_min_length,
        )
        if clean_new == current_password:
            raise ValidationError(
                "New password must differ from the current password.",
                field="new_password",
            )

        new_hash = hash_password(clean_new, rounds=self._settings.bcrypt_rounds)
        updated = self._users.update_fields(obj_id, {"password_hash": new_hash})
        if updated is None:
            raise NotFoundError("User account not found.")

        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="change_password",
            module="users",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={"self_service": True},
        )
        return to_public_user(updated)

    def reset_password(
        self,
        actor: ActorContext | None,
        target_user_id: str,
        *,
        new_password: str,
    ) -> dict[str, Any]:
        """Admin-authorized password reset with session revocation and lockout clear."""
        obj_id = validate_object_id(target_user_id, "user_id")
        verified_actor = authorize(
            actor,
            Permission.USERS_UPDATE,
            audit_service=self._audit,
            module="users",
            resource_id=str(obj_id),
        )
        target_doc = self._users.find_by_id(obj_id)
        if target_doc is None:
            raise NotFoundError("User account not found.")

        if target_doc.get("role") == Role.ADMIN.value and verified_actor.role != Role.ADMIN:
            self._audit.safe_log_event(
                actor_id=verified_actor.user_id,
                actor_username=verified_actor.username,
                actor_role=verified_actor.role.value,
                action="reset_password",
                module="users",
                resource_id=str(obj_id),
                outcome=AuditOutcome.DENIED,
                metadata={"reason": "admin_target_requires_admin_actor"},
            )
            raise AuthorizationError("Only an ADMIN can reset another ADMIN account's password.")

        clean_new = validate_password_strength(
            new_password,
            min_length=self._settings.password_min_length,
        )
        new_hash = hash_password(clean_new, rounds=self._settings.bcrypt_rounds)
        updated = self._users.update_fields(
            obj_id,
            {
                "password_hash": new_hash,
                "failed_login_attempts": 0,
                "locked_until": None,
            },
        )
        if updated is None:
            raise NotFoundError("User account not found.")

        revoked_sessions = self._sessions.revoke_all_for_user(obj_id)
        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="reset_password",
            module="users",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={"revoked_sessions": revoked_sessions},
        )
        return to_public_user(updated)

    def unlock_user(
        self,
        actor: ActorContext | None,
        target_user_id: str,
        *,
        reason: str = "Administrative unlock",
    ) -> dict[str, Any]:
        """Admin-authorized unlock clearing temporary lockout counters with audit trail."""
        obj_id = validate_object_id(target_user_id, "user_id")
        verified_actor = authorize(
            actor,
            Permission.USERS_UPDATE,
            audit_service=self._audit,
            module="users",
            resource_id=str(obj_id),
        )
        target_doc = self._users.find_by_id(obj_id)
        if target_doc is None:
            raise NotFoundError("User account not found.")

        clean_reason = require_non_empty_str(reason, "reason", min_len=3, max_len=200)
        updated = self._users.clear_lockout(obj_id)
        if updated is None:
            raise NotFoundError("User account not found.")

        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="unlock_user",
            module="users",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={"reason": clean_reason, "target_username": target_doc["username"]},
        )
        return to_public_user(updated)
