"""Tests for centralized audit logging, failure events, and secret redaction."""

from unittest.mock import MagicMock

import pytest
from pymongo.errors import PyMongoError

from src.core.exceptions import AuthenticationError, AuthorizationError, DatabaseError
from src.db.repositories.audit_repo import AuditRepository
from src.security.roles import Role
from src.services.audit_service import AuditOutcome, AuditService, sanitize_audit_value
from src.services.system_service import AppContainer


def test_audit_repository_has_no_mutation_methods() -> None:
    assert not hasattr(AuditRepository, "update")
    assert not hasattr(AuditRepository, "update_one")
    assert not hasattr(AuditRepository, "delete")
    assert not hasattr(AuditRepository, "delete_one")


def test_audit_records_success_failure_and_denied_events(
    container: AppContainer,
    admin_actor,
) -> None:
    viewer = container.user_service.create_user(
        admin_actor,
        username="audit_viewer",
        password="ViewerPass123",
        full_name="Audit Viewer",
        role=Role.VIEWER,
    )
    assert viewer["username"] == "audit_viewer"

    # Failed login generates FAILURE audit event
    with pytest.raises(AuthenticationError):
        container.auth_service.login("audit_viewer", "WrongPassword1")

    # Unauthorized operation generates DENIED audit event
    viewer_actor = container.auth_service.login("audit_viewer", "ViewerPass123").actor
    with pytest.raises(AuthorizationError):
        container.user_service.create_user(
            viewer_actor,
            username="illegal_create",
            password="ValidPass123",
            full_name="Illegal",
            role=Role.VIEWER,
        )

    all_events = container.audit_service.list_events(admin_actor, limit=50)
    actions_outcomes = {(e["action"], e["outcome"], e["actor_username"]) for e in all_events}

    assert ("create_user", "SUCCESS", "admin1") in actions_outcomes
    assert ("login", "FAILURE", "audit_viewer") in actions_outcomes
    assert ("permission_denied:users:create", "DENIED", "audit_viewer") in actions_outcomes


def test_audit_excludes_sensitive_data() -> None:
    dirty = {
        "username": "sakshi",
        "password": "MyPlainPassword123",
        "password_hash": "$2b$12$hash",
        "session_token": "raw-token-abc",
        "nested": {
            "mongodb_uri": "mongodb+srv://user:pass@cluster.local/db",
            "note": "connect string mongodb://admin:secret@localhost:27017/dairymitra_db",
            "api_key": "xyz-999",
        },
    }
    cleaned = sanitize_audit_value(dirty)
    assert cleaned["username"] == "sakshi"
    assert cleaned["password"] == "[REDACTED]"
    assert cleaned["password_hash"] == "[REDACTED]"
    assert cleaned["session_token"] == "[REDACTED]"
    assert cleaned["nested"]["mongodb_uri"] == "[REDACTED]"
    assert cleaned["nested"]["api_key"] == "[REDACTED]"
    assert "secret" not in cleaned["nested"]["note"]
    assert "***:***@" in cleaned["nested"]["note"]


def test_audit_db_failure_raises_database_error_and_safe_log_does_not_mask_caller() -> None:
    broken_repo = MagicMock(spec=AuditRepository)
    broken_repo.append_event.side_effect = DatabaseError("Database error")
    audit = AuditService(broken_repo)

    with pytest.raises(DatabaseError):
        audit.log_event(
            actor_id="u1",
            actor_username="admin1",
            actor_role="ADMIN",
            action="create_user",
            module="users",
            outcome=AuditOutcome.SUCCESS,
        )

    # safe_log_event swallows audit write error cleanly so primary auth error isn't lost
    res = audit.safe_log_event(
        actor_id="u1",
        actor_username="admin1",
        actor_role="ADMIN",
        action="login",
        module="auth",
        outcome=AuditOutcome.FAILURE,
    )
    assert res is None
