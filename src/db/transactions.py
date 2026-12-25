"""MongoDB multi-document transaction helper with safe non-replica-set fallback."""

from typing import Callable, TypeVar

from pymongo.errors import PyMongoError

from src.core.exceptions import DairyMitraError, DatabaseError
from src.core.logging_config import get_logger
from src.db.connection import MongoDatabaseManager

_logger = get_logger("db.transactions")
_T = TypeVar("_T")


def run_in_transaction(
    db_manager: MongoDatabaseManager | None,
    callback: Callable[[object | None], _T],
) -> _T:
    """Execute ``callback(session)`` inside a MongoDB ACID transaction when supported.

    On replica-set / mongos deployments, PyMongo's ``with_transaction`` guarantees
    all-or-nothing atomicity across collections and retries transient conflicts.
    When no ``db_manager`` is supplied or the target does not support transactions
    (e.g. unit-test ``FakeDatabase`` or standalone ``mongod``), ``callback(None)``
    runs so the caller's explicit compensating rollback path handles failures.
    """
    if db_manager is None or not db_manager.supports_transactions():
        if db_manager is not None:
            _logger.warning(
                "MongoDB deployment does not report replica-set/mongos transaction support; "
                "falling back to explicit compensation."
            )
        return callback(None)

    client = db_manager.get_client()
    with client.start_session() as session:
        def _wrapped(active_session: object) -> _T:
            return callback(active_session)

        try:
            return session.with_transaction(_wrapped)
        except DairyMitraError:
            raise
        except PyMongoError as exc:
            _logger.error("MongoDB transaction failed: %s", type(exc).__name__)
            raise DatabaseError("A database error occurred while processing the request.") from exc
