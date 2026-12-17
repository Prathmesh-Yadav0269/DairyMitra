"""Service-layer Role-Based Access Control (RBAC) enforcement with default-deny."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from src.core.exceptions import AccountInactiveError, AuthenticationError, AuthorizationError
from src.security.permissions import Permission, get_role_permissions
from src.security.roles import Role, parse_role

if TYPE_CHECKING:
    from src.services.audit_service import AuditService


@dataclass(frozen=True)
class ActorContext:
    """Verified caller identity attached to authenticated service calls."""

    user_id: str
    username: str
    full_name: str
    role: Role
    is_active: bool
    preferred_language: str = "en"
    session_id: str | None = None


def require_authenticated(actor: ActorContext | None) -> ActorContext:
    """Ensure caller is authenticated and account is active."""
    if actor is None:
        raise AuthenticationError("Authentication is required to perform this action.")
    if not actor.is_active:
        raise AccountInactiveError("Inactive accounts cannot perform protected actions.")
    return actor


def has_permission(actor: ActorContext | None, permission: Permission | str) -> bool:
    """Default-deny permission predicate checking auth, active status, and role matrix."""
    if actor is None or not actor.is_active:
        return False
    if not isinstance(actor.role, Role):
        return False
    perm_name = permission.value if isinstance(permission, Permission) else str(permission)
    if not perm_name:
        return False
    return perm_name in get_role_permissions(actor.role)


def authorize(
    actor: ActorContext | None,
    permission: Permission | str,
    *,
    audit_service: "AuditService | None" = None,
    module: str | None = None,
    resource_id: str | None = None,
) -> ActorContext:
    """Enforce authentication, active status, and RBAC permission at service layer."""
    verified_actor = require_authenticated(actor)
    perm_name = permission.value if isinstance(permission, Permission) else str(permission)

    if not has_permission(verified_actor, perm_name):
        if audit_service is not None:
            resolved_module = module or (perm_name.split(":", 1)[0] if ":" in perm_name else "security")
            audit_service.safe_log_event(
                actor_id=verified_actor.user_id,
                actor_username=verified_actor.username,
                actor_role=verified_actor.role.value,
                action=f"permission_denied:{perm_name}",
                module=resolved_module,
                outcome="DENIED",
                resource_id=resource_id,
                metadata={"required_permission": perm_name},
            )
        raise AuthorizationError(
            "You do not have permission to perform this operation.",
            details={"required_permission": perm_name, "role": verified_actor.role.value},
        )
    return verified_actor


def authorize_role_assignment(
    actor: ActorContext | None,
    target_role: Any,
    *,
    audit_service: "AuditService | None" = None,
    resource_id: str | None = None,
) -> Role:
    """Authorize role-assignment capability and validate target role."""
    authorize(
        actor,
        Permission.USERS_ROLE_ASSIGN,
        audit_service=audit_service,
        module="users",
        resource_id=resource_id,
    )
    return parse_role(target_role)
