"""Tests for Phase 1 user management service, validation, and safeguards."""

import pytest

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.security.roles import Role
from src.services.system_service import AppContainer


def test_bootstrap_admin_allowed_once_then_blocked(container: AppContainer) -> None:
    first = container.user_service.bootstrap_initial_admin(
        username="rootadmin",
        password="AdminPass123",
        full_name="Root Admin",
    )
    assert first["role"] == "ADMIN"
    assert "password_hash" not in first

    with pytest.raises(ConflictError):
        container.user_service.bootstrap_initial_admin(
            username="secondadmin",
            password="AdminPass123",
            full_name="Second Admin",
        )


def test_create_user_validation_and_public_output(
    container: AppContainer,
    admin_actor,
) -> None:
    with pytest.raises(ValidationError):
        container.user_service.create_user(
            admin_actor,
            username="ab",  # too short
            password="ValidPass123",
            full_name="Short Name",
            role=Role.VIEWER,
        )

    with pytest.raises(ValidationError):
        container.user_service.create_user(
            admin_actor,
            username="validuser1",
            password="onlyletters",  # missing digit
            full_name="Valid Name",
            role=Role.VIEWER,
        )

    with pytest.raises(ValidationError):
        container.user_service.create_user(
            admin_actor,
            username="validuser2",
            password="ValidPass123",
            full_name="Valid Name",
            role=Role.VIEWER,
            email="not-an-email",
        )

    created = container.user_service.create_user(
        admin_actor,
        username="Accountant_One",
        password="AccPassword1",
        full_name="Meera Joshi",
        role=Role.ACCOUNTANT,
        email="Meera@DairyMitra.org",
        preferred_language="mr",
    )
    assert created["username"] == "accountant_one"
    assert created["email"] == "meera@dairymitra.org"
    assert created["role"] == "ACCOUNTANT"
    assert created["preferred_language"] == "mr"
    assert "password_hash" not in created


def test_last_admin_cannot_be_demoted_or_deactivated(
    container: AppContainer,
    admin_actor,
) -> None:
    with pytest.raises(ValidationError):
        container.user_service.assign_role(admin_actor, admin_actor.user_id, Role.MANAGER)

    with pytest.raises(ValidationError):
        container.user_service.set_user_active_status(admin_actor, admin_actor.user_id, False)


def test_role_assignment_and_profile_update(
    container: AppContainer,
    admin_actor,
) -> None:
    user = container.user_service.create_user(
        admin_actor,
        username="staff1",
        password="StaffPass123",
        full_name="Kiran Pawar",
        role=Role.OPERATOR_STAFF,
    )

    promoted = container.user_service.assign_role(admin_actor, user["id"], Role.MANAGER)
    assert promoted["role"] == "MANAGER"

    updated = container.user_service.update_user_profile(
        admin_actor,
        user["id"],
        full_name="Kiran D. Pawar",
        email="kiran@dairymitra.local",
        preferred_language="hi",
    )
    assert updated["full_name"] == "Kiran D. Pawar"
    assert updated["email"] == "kiran@dairymitra.local"
    assert updated["preferred_language"] == "hi"

    # Self-read allowed for non-admin
    staff_actor = container.auth_service.login("staff1", "StaffPass123").actor
    self_profile = container.user_service.get_user(staff_actor, user["id"])
    assert self_profile["username"] == "staff1"

    with pytest.raises(NotFoundError):
        container.user_service.get_user(admin_actor, "507f1f77bcf86cd799439011")
