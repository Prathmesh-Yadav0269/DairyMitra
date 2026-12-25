"""User persistence repository for `users` collection."""

from datetime import datetime
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, ReturnDocument

from src.db.indexes import USERS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class UserRepository(BaseRepository):
    """CRUD and auth-state queries for DairyMitra user accounts."""

    collection_name = USERS_COLLECTION

    def create(self, user_doc: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        payload = dict(user_doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("failed_login_attempts", 0)
        payload.setdefault("locked_until", None)
        payload.setdefault("last_login_at", None)

        with safe_db_operation(
            "user_create",
            conflict_message="A user with this username or email already exists.",
        ):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, user_id: ObjectId) -> dict[str, Any] | None:
        with safe_db_operation("user_find_by_id"):
            return self.collection.find_one({"_id": user_id})

    def find_by_username(self, username: str) -> dict[str, Any] | None:
        with safe_db_operation("user_find_by_username"):
            return self.collection.find_one({"username": username.lower()})

    def find_by_email(self, email: str) -> dict[str, Any] | None:
        with safe_db_operation("user_find_by_email"):
            return self.collection.find_one({"email": email.lower()})

    def list_users(
        self,
        *,
        role: str | None = None,
        is_active: bool | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if role is not None:
            query["role"] = role
        if is_active is not None:
            query["is_active"] = is_active

        with safe_db_operation("user_list"):
            cursor = (
                self.collection.find(query)
                .sort("created_at", ASCENDING)
                .skip(skip)
                .limit(limit)
            )
            return list(cursor)

    def count_users(
        self,
        *,
        role: str | None = None,
        is_active: bool | None = None,
    ) -> int:
        query: dict[str, Any] = {}
        if role is not None:
            query["role"] = role
        if is_active is not None:
            query["is_active"] = is_active

        with safe_db_operation("user_count"):
            return int(self.collection.count_documents(query))

    def update_fields(self, user_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation(
            "user_update",
            conflict_message="A user with this username or email already exists.",
        ):
            return self.collection.find_one_and_update(
                {"_id": user_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
            )

    def record_login_failure(
        self,
        user_id: ObjectId,
        *,
        failed_attempts: int,
        locked_until: datetime | None,
    ) -> None:
        with safe_db_operation("user_record_login_failure"):
            self.collection.update_one(
                {"_id": user_id},
                {
                    "$set": {
                        "failed_login_attempts": failed_attempts,
                        "locked_until": locked_until,
                        "updated_at": utc_now(),
                    }
                },
            )

    def reset_login_state(self, user_id: ObjectId) -> None:
        now = utc_now()
        with safe_db_operation("user_reset_login_state"):
            self.collection.update_one(
                {"_id": user_id},
                {
                    "$set": {
                        "failed_login_attempts": 0,
                        "locked_until": None,
                        "last_login_at": now,
                        "updated_at": now,
                    }
                },
            )

    def clear_lockout(self, user_id: ObjectId) -> dict[str, Any] | None:
        now = utc_now()
        with safe_db_operation("user_clear_lockout"):
            return self.collection.find_one_and_update(
                {"_id": user_id},
                {
                    "$set": {
                        "failed_login_attempts": 0,
                        "locked_until": None,
                        "updated_at": now,
                    }
                },
                return_document=ReturnDocument.AFTER,
            )
