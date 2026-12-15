"""Tests for five-role RBAC, default-deny, and service-layer authorization."""

import pytest

from src.core.exceptions import (
    AccountInactiveError,
    AuthenticationError,
    AuthorizationError,
    ValidationError,
)
from src.security.permissions import Permission, ROLE_PERMISSIONS
from src.security.rbac import ActorContext, authorize, authorize_role_assignment, has_permission
from src.security.roles import ALL_ROLES, Role
from src.services.system_service import AppContainer


def test_all_five_roles_defined_and_mapped() -> None:
    expected = {"ADMIN", "MANAGER", "ACCOUNTANT", "OPERATOR_STAFF", "VIEWER"}
    assert {r.value for r in ALL_ROLES} == expected
    assert set(ROLE_PERMISSIONS.keys()) == set(ALL_ROLES)


def test_default_deny_for_unauthenticated_inactive_and_unknown_permissions() -> None:
    assert has_permission(None, Permission.AUTH_SELF_READ) is False
    with pytest.raises(AuthenticationError):
        authorize(None, Permission.AUTH_SELF_READ)

    inactive_admin = ActorContext(
        user_id="123",
        username="inactive_admin",
        full_name="Inactive Admin",
        role=Role.ADMIN,
        is_active=False,
    )
    assert has_permission(inactive_admin, Permission.USERS_CREATE) is False
    with pytest.raises(AccountInactiveError):
        authorize(inactive_admin, Permission.USERS_CREATE)

    active_admin = ActorContext(
        user_id="123",
        username="active_admin",
        full_name="Active Admin",
        role=Role.ADMIN,
        is_active=True,
    )
    assert has_permission(active_admin, "unknown_module:magic_action") is False
    with pytest.raises(AuthorizationError):
        authorize(active_admin, "unknown_module:magic_action")


@pytest.mark.parametrize(
    "role,allowed_users_read,allowed_users_create,allowed_audit_read",
    [
        (Role.ADMIN, True, True, True),
        (Role.MANAGER, True, False, False),
        (Role.ACCOUNTANT, False, False, False),
        (Role.OPERATOR_STAFF, False, False, False),
        (Role.VIEWER, False, False, False),
    ],
)
def test_role_permission_matrix(
    role: Role,
    allowed_users_read: bool,
    allowed_users_create: bool,
    allowed_audit_read: bool,
) -> None:
    actor = ActorContext(
        user_id="u1",
        username="testuser",
        full_name="Test User",
        role=role,
        is_active=True,
    )
    assert has_permission(actor, Permission.AUTH_SELF_READ) is True
    assert has_permission(actor, Permission.SYSTEM_HEALTH_READ) is True
    assert has_permission(actor, Permission.USERS_READ) is allowed_users_read
    assert has_permission(actor, Permission.USERS_CREATE) is allowed_users_create
    assert has_permission(actor, Permission.AUDIT_READ) is allowed_audit_read


def test_direct_service_layer_authorization_blocks_unauthorized_roles(
    container: AppContainer,
    admin_actor: ActorContext,
) -> None:
    # Create users across non-admin roles
    non_admin_roles = [Role.MANAGER, Role.ACCOUNTANT, Role.OPERATOR_STAFF, Role.VIEWER]
    actors: dict[Role, ActorContext] = {}

    for role in non_admin_roles:
        uname = f"user_{role.value.lower()}"
        container.user_service.create_user(
            admin_actor,
            username=uname,
            password="UserPass123",
            full_name=f"{role.value} User",
            role=role,
        )
        actors[role] = container.auth_service.login(uname, "UserPass123").actor

    # Unauthenticated direct service call fails
    with pytest.raises(AuthenticationError):
        container.user_service.list_users(None)
    with pytest.raises(AuthenticationError):
        container.audit_service.list_events(None)
    with pytest.raises(AuthenticationError):
        container.system_service.get_health_status(None)

    # Non-admins cannot create users, assign roles, deactivate users, or read audit logs
    for role, actor in actors.items():
        with pytest.raises(AuthorizationError):
            container.user_service.create_user(
                actor,
                username="unauth_target",
                password="TargetPass123",
                full_name="Target",
                role=Role.VIEWER,
            )
        with pytest.raises(AuthorizationError):
            container.user_service.assign_role(actor, admin_actor.user_id, Role.VIEWER)
        with pytest.raises(AuthorizationError):
            container.user_service.set_user_active_status(actor, admin_actor.user_id, False)
        with pytest.raises(AuthorizationError):
            container.audit_service.list_events(actor)

        if role != Role.MANAGER:
            with pytest.raises(AuthorizationError):
                container.user_service.list_users(actor)
        else:
            # Manager can list users read-only
            listed = container.user_service.list_users(actor)
            assert len(listed) >= 5


def test_invalid_role_assignment_rejected(
    admin_actor: ActorContext,
    container: AppContainer,
) -> None:
    with pytest.raises(ValidationError):
        authorize_role_assignment(admin_actor, "SUPER_ADMIN")

    with pytest.raises(ValidationError):
        container.user_service.create_user(
            admin_actor,
            username="badrole_user",
            password="ValidPass123",
            full_name="Bad Role",
            role="ROOT",
        )
