"""Shared pytest fixtures for DairyMitra Phase 1 tests."""

import pytest

from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.services.system_service import AppContainer, build_container
from tests.fakes import FakeDatabase


class FakeMongoClient:
    """Minimal MongoClient test double wrapping FakeDatabase."""

    def __init__(self, fake_db: FakeDatabase) -> None:
        self._db = fake_db
        self.closed = False

    def __getitem__(self, name: str) -> FakeDatabase:
        self._db.name = name
        return self._db

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def test_settings(tmp_path) -> Settings:
    """Isolated test settings with fast bcrypt rounds for unit tests."""
    return Settings(
        _env_file=None,
        app_env="test",
        app_name="DairyMitra-Test",
        app_secret_key="test-secret-key-at-least-32-characters-long",
        default_language="en",
        mongodb_uri="mongodb://localhost:27017",
        mongodb_db_name="dairymitra_test_db",
        session_ttl_minutes=60,
        bcrypt_rounds=4,
        password_min_length=8,
        max_failed_login_attempts=3,
        lockout_minutes=15,
        log_level="WARNING",
        model_artifacts_dir=str(tmp_path / "models_store"),
    )


@pytest.fixture
def fake_db() -> FakeDatabase:
    return FakeDatabase("dairymitra_test_db")


@pytest.fixture
def container(test_settings: Settings, fake_db: FakeDatabase) -> AppContainer:
    """Fully wired AppContainer backed by isolated in-memory test database."""
    fake_client = FakeMongoClient(fake_db)
    db_manager = MongoDatabaseManager(test_settings, client=fake_client)
    return build_container(
        settings=test_settings,
        db_manager=db_manager,
        init_indexes=True,
    )


@pytest.fixture
def admin_actor(container: AppContainer):
    """Bootstrap initial ADMIN user and return authenticated ActorContext."""
    container.user_service.bootstrap_initial_admin(
        username="admin1",
        password="AdminPass123",
        full_name="Primary Admin",
        email="admin1@dairymitra.local",
    )
    login_res = container.auth_service.login("admin1", "AdminPass123")
    return login_res.actor
