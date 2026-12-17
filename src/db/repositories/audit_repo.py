"""Append-only audit log repository for `audit_logs` collection."""

from typing import Any

from pymongo import DESCENDING

from src.db.indexes import AUDIT_LOGS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class AuditRepository(BaseRepository):
    """Append-only persistence for security and operational audit trails.

    Modification and deletion methods are intentionally omitted to protect
    audit integrity at the application layer.
    """

    collection_name = AUDIT_LOGS_COLLECTION

    def append_event(self, event_doc: dict[str, Any]) -> str:
        payload = dict(event_doc)
        payload.setdefault("timestamp", utc_now())
        with safe_db_operation("audit_append"):
            result = self.collection.insert_one(payload)
            return str(result.inserted_id)

    def list_events(
        self,
        *,
        actor_id: str | None = None,
        module: str | None = None,
        action: str | None = None,
        outcome: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if actor_id is not None:
            query["actor_id"] = actor_id
        if module is not None:
            query["module"] = module
        if action is not None:
            query["action"] = action
        if outcome is not None:
            query["outcome"] = outcome

        with safe_db_operation("audit_list"):
            cursor = (
                self.collection.find(query)
                .sort("timestamp", DESCENDING)
                .limit(limit)
            )
            return list(cursor)
