"""Centralized MongoDB connection management and health verification."""

from threading import Lock
from typing import Any

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from src.config.settings import Settings, get_settings, redact_mongo_uri
from src.core.exceptions import ConfigurationError, DatabaseError
from src.core.logging_config import get_logger

_logger = get_logger("db.connection")
_MANAGER_LOCK = Lock()
_DEFAULT_MANAGER: "MongoDatabaseManager | None" = None


class MongoDatabaseManager:
    """Manages MongoClient lifecycle and provides safe access to dairymitra_db."""

    def __init__(self, settings: Settings, client: MongoClient | None = None) -> None:
        if not settings.mongodb_uri or not settings.mongodb_db_name:
            raise ConfigurationError("MongoDB URI and database name must be configured.")
        self._settings = settings
        self._client = client
        self._lock = Lock()

    def get_client(self) -> MongoClient:
        """Return lazily initialized MongoClient."""
        with self._lock:
            if self._client is None:
                try:
                    self._client = MongoClient(
                        self._settings.mongodb_uri,
                        connectTimeoutMS=self._settings.mongodb_connect_timeout_ms,
                        serverSelectionTimeoutMS=self._settings.mongodb_server_selection_timeout_ms,
                        socketTimeoutMS=self._settings.mongodb_socket_timeout_ms,
                        maxPoolSize=self._settings.mongodb_max_pool_size,
                        retryWrites=True,
                        tz_aware=True,
                    )
                except Exception as exc:
                    _logger.error(
                        "Failed creating MongoClient for %s: %s",
                        redact_mongo_uri(self._settings.mongodb_uri),
                        type(exc).__name__,
                    )
                    raise DatabaseError("Unable to initialize database client.") from exc
            return self._client

    def get_database(self) -> Database:
        """Return configured MongoDB database handle (honors demo_mode isolation)."""
        client = self.get_client()
        return client[self._settings.effective_db_name]

    def ping(self) -> dict[str, Any]:
        """Verify active MongoDB connectivity and return safe health metadata."""
        try:
            db = self.get_database()
            result = db.command("ping")
            if result.get("ok") != 1:
                raise DatabaseError("Database health check returned an unexpected response.")
            return {
                "status": "healthy",
                "database": self._settings.effective_db_name,
            }
        except DatabaseError:
            raise
        except PyMongoError as exc:
            _logger.error("MongoDB ping failed: %s", type(exc).__name__)
            raise DatabaseError("Database connection check failed.") from exc
        except Exception as exc:
            _logger.error("Unexpected MongoDB health check error: %s", type(exc).__name__)
            raise DatabaseError("Database connection check failed.") from exc

    def is_healthy(self) -> bool:
        """Boolean health check helper that swallows DatabaseError safely."""
        try:
            self.ping()
            return True
        except DatabaseError:
            return False

    def supports_transactions(self) -> bool:
        """Return True if connected MongoDB deployment supports multi-document transactions."""
        client = self.get_client()
        if not hasattr(client, "start_session"):
            return False
        try:
            hello = client.admin.command("hello")
            return bool(hello.get("setName") or hello.get("msg") == "isdbgrid")
        except Exception:
            return False

    def close(self) -> None:
        """Close underlying MongoClient if initialized."""
        with self._lock:
            if self._client is not None:
                try:
                    self._client.close()
                except Exception:
                    pass
                self._client = None


def get_db_manager(settings: Settings | None = None) -> MongoDatabaseManager:
    """Return process-wide MongoDatabaseManager singleton."""
    global _DEFAULT_MANAGER
    with _MANAGER_LOCK:
        if _DEFAULT_MANAGER is None:
            resolved = settings or get_settings()
            _DEFAULT_MANAGER = MongoDatabaseManager(resolved)
        return _DEFAULT_MANAGER


def reset_db_manager() -> None:
    """Close and clear cached MongoDatabaseManager (for tests or reconfig)."""
    global _DEFAULT_MANAGER
    with _MANAGER_LOCK:
        if _DEFAULT_MANAGER is not None:
            _DEFAULT_MANAGER.close()
            _DEFAULT_MANAGER = None
