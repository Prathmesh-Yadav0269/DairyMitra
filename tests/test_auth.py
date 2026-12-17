"""Tests for authentication, password hashing, lockout, logout, and session lifecycle."""

from datetime import timedelta

import pytest

from src.core.exceptions import (
    AccountInactiveError,
    AccountLockedError,
    AuthenticationError,
)
from src.db.indexes import SESSIONS_COLLECTION, USERS_COLLECTION
from src.db.repositories.base import utc_now
from src.security.password import hash_password, verify_password
from src.security.roles import Role
from src.services.system_service import AppContainer
from tests.fakes import FakeDatabase


def test_password_hashing_never_plaintext() -> None:
    raw = "DairyPass2026"
    hashed = hash_password(raw, rounds=4)
    assert hashed != raw
    assert hashed.startswith("$2")
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass2026", hashed) is False


def test_valid_login_creates_hashed_session_and_validates(
    container: AppContainer,
    fake_db: FakeDatabase,
) -> None:
    container.user_service.bootstrap_initial_admin(
        username="sakshi",
        password="AdminPass123",
        full_name="Sakshi",
    )

    result = container.auth_service.login("sakshi", "AdminPass123")
    assert result.actor.username == "sakshi"
    assert result.actor.role == Role.ADMIN
    assert result.raw_token

    # Raw token must never be stored in MongoDB sessions collection
    stored_session = fake_db[SESSIONS_COLLECTION].find_one({})
    assert stored_session is not None
    assert stored_session["token_hash"] != result.raw_token

    # Stored password in users collection must be hashed
    stored_user = fake_db[USERS_COLLECTION].find_one({"username": "sakshi"})
    assert stored_user is not None
    assert stored_user["password_hash"] != "AdminPass123"

    actor = container.auth_service.validate_session(result.raw_token)
    assert actor.user_id == result.actor.user_id
    assert actor.role == Role.ADMIN


def test_invalid_login_and_wrong_password_lockout(
    container: AppContainer,
    admin_actor,
) -> None:
    container.user_service.create_user(
        admin_actor,
        username="operator1",
        password="ValidPass123",
        full_name="Operator One",
        role=Role.OPERATOR_STAFF,
    )

    with pytest.raises(AuthenticationError):
        container.auth_service.login("nonexistent_user", "ValidPass123")

    # max_failed_login_attempts is 3 in test_settings
    with pytest.raises(AuthenticationError):
        container.auth_service.login("operator1", "Wrong1")
    with pytest.raises(AuthenticationError):
        container.auth_service.login("operator1", "Wrong2")
    with pytest.raises(AccountLockedError):
        container.auth_service.login("operator1", "Wrong3")

    # Even right password blocked while locked
    with pytest.raises(AccountLockedError):
        container.auth_service.login("operator1", "ValidPass123")


def test_inactive_account_cannot_login_or_keep_session(
    container: AppContainer,
    admin_actor,
) -> None:
    created = container.user_service.create_user(
        admin_actor,
        username="viewer1",
        password="ViewerPass123",
        full_name="Viewer One",
        role=Role.VIEWER,
        is_active=True,
    )
    login_res = container.auth_service.login("viewer1", "ViewerPass123")

    # Deactivate user -> active sessions must be invalidated immediately
    container.user_service.set_user_active_status(admin_actor, created["id"], False)

    with pytest.raises(AccountInactiveError):
        container.auth_service.login("viewer1", "ViewerPass123")

    with pytest.raises(AuthenticationError):
        container.auth_service.validate_session(login_res.raw_token)


def test_logout_revokes_session_and_rejects_reuse(
    container: AppContainer,
) -> None:
    container.user_service.bootstrap_initial_admin(
        username="admin_logout",
        password="AdminPass123",
        full_name="Admin Logout",
    )
    login_res = container.auth_service.login("admin_logout", "AdminPass123")

    assert container.auth_service.logout(login_res.raw_token) is True
    assert container.auth_service.logout(login_res.raw_token) is False

    with pytest.raises(AuthenticationError):
        container.auth_service.validate_session(login_res.raw_token)


def test_expired_session_rejected(
    container: AppContainer,
    fake_db: FakeDatabase,
) -> None:
    container.user_service.bootstrap_initial_admin(
        username="admin_exp",
        password="AdminPass123",
        full_name="Admin Exp",
    )
    login_res = container.auth_service.login("admin_exp", "AdminPass123")

    fake_db[SESSIONS_COLLECTION].update_one(
        {},
        {"$set": {"expires_at": utc_now() - timedelta(minutes=1)}},
    )

    with pytest.raises(AuthenticationError):
        container.auth_service.validate_session(login_res.raw_token)
