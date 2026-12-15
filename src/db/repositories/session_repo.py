"""Server-side session persistence repository for `sessions` collection."""

from datetime import datetime
from typing import Any

from bson import ObjectId

from src.db.indexes import SESSIONS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class SessionRepository(BaseRepository):
    """Stores hashed opaque session tokens with TTL expiry and explicit revocation."""

    collection_name = SESSIONS_COLLECTION

    def create(self, session_doc: dict[str, Any]) -> dict[str, Any]:
        payload = dict(session_doc)
        now = utc_now()
        payload.setdefault("created_at", now)
        payload.setdefault("last_seen_at", now)
        payload.setdefault("is_active", True)
        payload.setdefault("revoked_at", None)

        with safe_db_operation("session_create"):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_active_by_token_hash(self, token_hash: str) -> dict[str, Any] | None:
        now = utc_now()
        with safe_db_operation("session_find_active"):
            return self.collection.find_one(
                {
                    "token_hash": token_hash,
                    "is_active": True,
                    "expires_at": {"$gt": now},
                }
            )

    def touch(self, session_id: ObjectId) -> None:
        with safe_db_operation("session_touch"):
            self.collection.update_one(
                {"_id": session_id, "is_active": True},
                {"$set": {"last_seen_at": utc_now()}},
            )

    def revoke_by_token_hash(self, token_hash: str) -> bool:
        now = utc_now()
        with safe_db_operation("session_revoke"):
            result = self.collection.update_one(
                {"token_hash": token_hash, "is_active": True},
                {"$set": {"is_active": False, "revoked_at": now}},
            )
            return result.modified_count > 0

    def revoke_all_for_user(self, user_id: ObjectId) -> int:
        now = utc_now()
        with safe_db_operation("session_revoke_user"):
            result = self.collection.update_many(
                {"user_id": user_id, "is_active": True},
                {"$set": {"is_active": False, "revoked_at": now}},
            )
            return int(result.modified_count)
