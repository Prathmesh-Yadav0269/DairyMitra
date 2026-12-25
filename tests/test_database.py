"""Tests for configuration validation, MongoDB health checks, indexes, and error safety."""

from unittest.mock import MagicMock

import pytest
from pymongo.errors import ConnectionFailure, DuplicateKeyError

from src.config.settings import Settings, clear_settings_cache, get_settings, redact_mongo_uri
from src.core.exceptions import ConfigurationError, ConflictError, DatabaseError
from src.db.connection import MongoDatabaseManager
from src.db.indexes import (
    AUDIT_LOGS_COLLECTION,
    SESSIONS_COLLECTION,
    USERS_COLLECTION,
    ensure_phase1_indexes,
)
from src.db.repositories.user_repo import UserRepository
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase


def test_config_rejects_missing_or_placeholder_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_settings_cache()
    monkeypatch.setenv("APP_SECRET_KEY", "CHANGE_ME_TO_SOMETHING_ELSE")
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27017")
    with pytest.raises(ConfigurationError):
        get_settings()
    clear_settings_cache()


def test_config_rejects_invalid_mongodb_uri(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_settings_cache()
    monkeypatch.setenv("APP_SECRET_KEY", "valid-secret-key-with-more-than-32-chars")
    monkeypatch.setenv("MONGODB_URI", "postgresql://localhost:5432/bad")
    with pytest.raises(ConfigurationError):
        get_settings()
    clear_settings_cache()


def test_config_rejects_weak_bcrypt_outside_test() -> None:
    settings = Settings(
        app_env="production",
        app_secret_key="prod-secret-key-with-more-than-32-chars",
        mongodb_uri="mongodb://localhost:27017",
        mongodb_db_name="dairymitra_db",
        bcrypt_rounds=4,
    )
    with pytest.raises(ConfigurationError):
        settings.validate_runtime_security()


def test_redact_mongo_uri_masks_credentials() -> None:
    masked = redact_mongo_uri("mongodb+srv://dbuser:SuperSecret123@cluster0.example.net/dairymitra_db")
    assert "dbuser" not in masked
    assert "SuperSecret123" not in masked
    assert "***:***@cluster0.example.net" in masked


def test_db_ping_success_and_failure(test_settings: Settings) -> None:
    fake_db = FakeDatabase("dairymitra_test_db")
    manager = MongoDatabaseManager(test_settings, client=FakeMongoClient(fake_db))

    health = manager.ping()
    assert health == {"status": "healthy", "database": "dairymitra_test_db"}
    assert manager.is_healthy() is True

    fake_db.ping_ok = False
    with pytest.raises(DatabaseError):
        manager.ping()
    assert manager.is_healthy() is False


def test_db_error_masks_connection_secrets(test_settings: Settings) -> None:
    secret_settings = test_settings.model_copy(
        update={"mongodb_uri": "mongodb://secretuser:secretpass@db.internal:27017"}
    )
    broken_db = MagicMock()
    broken_db.command.side_effect = ConnectionFailure("mongodb://secretuser:secretpass@db.internal:27017 refused")
    broken_client = MagicMock()
    broken_client.__getitem__.return_value = broken_db

    manager = MongoDatabaseManager(secret_settings, client=broken_client)
    with pytest.raises(DatabaseError) as exc_info:
        manager.ping()

    msg = exc_info.value.user_message
    assert "secretuser" not in msg
    assert "secretpass" not in msg
    assert "db.internal" not in msg


def test_phase1_collections_and_indexes_created(fake_db: FakeDatabase) -> None:
    ensure_phase1_indexes(fake_db)

    collections = set(fake_db.list_collection_names())
    assert {USERS_COLLECTION, SESSIONS_COLLECTION, AUDIT_LOGS_COLLECTION}.issubset(collections)

    user_idx = fake_db[USERS_COLLECTION].index_information()
    assert "uq_users_username" in user_idx
    assert user_idx["uq_users_username"]["unique"] is True
    assert "uq_users_email" in user_idx
    assert user_idx["uq_users_email"]["unique"] is True

    session_idx = fake_db[SESSIONS_COLLECTION].index_information()
    assert "uq_sessions_token_hash" in session_idx
    assert session_idx["ttl_sessions_expires_at"]["expireAfterSeconds"] == 0

    audit_idx = fake_db[AUDIT_LOGS_COLLECTION].index_information()
    assert "idx_audit_timestamp_desc" in audit_idx
    assert "idx_audit_actor_ts" in audit_idx


def test_duplicate_key_wrapped_as_conflict_error(fake_db: FakeDatabase) -> None:
    ensure_phase1_indexes(fake_db)
    repo = UserRepository(fake_db)
    repo.create(
        {
            "username": "ramesh",
            "password_hash": "hash1",
            "full_name": "Ramesh Patil",
            "email": None,
            "role": "VIEWER",
            "is_active": True,
        }
    )
    with pytest.raises(ConflictError):
        repo.create(
            {
                "username": "ramesh",
                "password_hash": "hash2",
                "full_name": "Duplicate Ramesh",
                "email": None,
                "role": "VIEWER",
                "is_active": True,
            }
        )


def test_multiple_users_without_email_allowed_by_partial_index(fake_db: FakeDatabase) -> None:
    ensure_phase1_indexes(fake_db)
    repo = UserRepository(fake_db)
    u1 = repo.create(
        {
            "username": "op1",
            "password_hash": "hash1",
            "full_name": "Operator One",
            "email": None,
            "role": "OPERATOR_STAFF",
            "is_active": True,
        }
    )
    u2 = repo.create(
        {
            "username": "op2",
            "password_hash": "hash2",
            "full_name": "Operator Two",
            "email": None,
            "role": "OPERATOR_STAFF",
            "is_active": True,
        }
    )
    assert u1["_id"] != u2["_id"]


def test_mongo_client_hardened_options_and_reconnect(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    class _DummyClient:
        def __init__(self, uri: str, **kwargs: object) -> None:
            captured["uri"] = uri
            captured.update(kwargs)
            self.closed = False

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr("src.db.connection.MongoClient", _DummyClient)
    s = Settings(
        _env_file=None,
        app_env="test",
        app_secret_key="test-secret-key-at-least-32-characters-long",
        mongodb_uri="mongodb://localhost:27017",
        mongodb_db_name="dairymitra_test_db",
        mongodb_connect_timeout_ms=4500,
        mongodb_server_selection_timeout_ms=4500,
        mongodb_socket_timeout_ms=15000,
        mongodb_max_pool_size=40,
    )
    mgr = MongoDatabaseManager(s)
    c1 = mgr.get_client()
    assert captured["connectTimeoutMS"] == 4500
    assert captured["serverSelectionTimeoutMS"] == 4500
    assert captured["socketTimeoutMS"] == 15000
    assert captured["maxPoolSize"] == 40
    assert captured["retryWrites"] is True
    assert captured["tz_aware"] is True
    mgr.close()
    assert c1.closed is True
    c2 = mgr.get_client()
    assert c2 is not c1
