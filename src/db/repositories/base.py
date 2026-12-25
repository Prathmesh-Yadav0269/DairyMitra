"""Shared repository helpers and safe MongoDB error translation."""

from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from src.core.exceptions import ConflictError, DatabaseError
from src.core.logging_config import get_logger

_logger = get_logger("db.repository")


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


@contextmanager
def safe_db_operation(operation_name: str, conflict_message: str | None = None) -> Iterator[None]:
    """Translate PyMongo exceptions into safe domain errors without exposing internals."""
    try:
        yield
    except DuplicateKeyError as exc:
        _logger.warning("Duplicate key during %s", operation_name)
        raise ConflictError(conflict_message or "A record with this unique value already exists.") from exc
    except PyMongoError as exc:
        # Preserve MongoDB retryable transaction labels so session.with_transaction() retries WriteConflict
        if (
            exc.has_error_label("TransientTransactionError")
            or exc.has_error_label("UnknownTransactionCommitResult")
        ):
            raise
        _logger.error("Database failure during %s: %s", operation_name, type(exc).__name__)
        raise DatabaseError("A database error occurred while processing the request.") from exc


class BaseRepository:
    """Base MongoDB repository providing collection access and safe error boundaries."""

    collection_name: str

    def __init__(self, db: Database) -> None:
        self._db = db

    @property
    def collection(self) -> Collection:
        return self._db[self.collection_name]
