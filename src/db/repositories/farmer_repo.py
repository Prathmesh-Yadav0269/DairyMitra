"""Farmer persistence repository for `farmers` collection."""

import re
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, ReturnDocument

from src.db.indexes import FARMERS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class FarmerRepository(BaseRepository):
    """CRUD and search queries for cooperative farmer accounts."""

    collection_name = FARMERS_COLLECTION

    def create(self, farmer_doc: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        payload = dict(farmer_doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("is_active", True)

        with safe_db_operation(
            "farmer_create",
            conflict_message="A farmer with this Farmer ID already exists.",
        ):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, farmer_id: ObjectId) -> dict[str, Any] | None:
        with safe_db_operation("farmer_find_by_id"):
            return self.collection.find_one({"_id": farmer_id})

    def find_by_code(self, farmer_code: str) -> dict[str, Any] | None:
        with safe_db_operation("farmer_find_by_code"):
            return self.collection.find_one({"farmer_code": farmer_code.upper()})

    def _build_query(
        self,
        *,
        query_text: str | None = None,
        village: str | None = None,
        is_active: bool | None = None,
        milk_type: str | None = None,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {}
        if is_active is not None:
            query["is_active"] = is_active
        if village:
            query["village"] = {"$regex": re.escape(village.strip()), "$options": "i"}
        if milk_type:
            query["milk_types_supplied"] = milk_type
        if query_text and query_text.strip():
            escaped = re.escape(query_text.strip())
            query["$or"] = [
                {"farmer_code": {"$regex": escaped, "$options": "i"}},
                {"full_name": {"$regex": escaped, "$options": "i"}},
                {"village": {"$regex": escaped, "$options": "i"}},
                {"contact_number": {"$regex": escaped, "$options": "i"}},
            ]
        return query

    def count(
        self,
        *,
        query_text: str | None = None,
        village: str | None = None,
        is_active: bool | None = None,
        milk_type: str | None = None,
    ) -> int:
        query = self._build_query(
            query_text=query_text,
            village=village,
            is_active=is_active,
            milk_type=milk_type,
        )
        with safe_db_operation("farmer_count"):
            return int(self.collection.count_documents(query))

    def iter_batched(
        self,
        *,
        is_active: bool | None = None,
        batch_size: int = 500,
    ):
        """Yield farmers in deterministic bounded batches without truncating total set."""
        query: dict[str, Any] = {}
        if is_active is not None:
            query["is_active"] = is_active
        skip = 0
        while True:
            with safe_db_operation("farmer_iter_batched"):
                batch = list(
                    self.collection.find(query)
                    .sort("farmer_code", ASCENDING)
                    .skip(skip)
                    .limit(batch_size)
                )
            if not batch:
                break
            yield batch
            if len(batch) < batch_size:
                break
            skip += batch_size

    def search(
        self,
        *,
        query_text: str | None = None,
        village: str | None = None,
        is_active: bool | None = None,
        milk_type: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        query = self._build_query(
            query_text=query_text,
            village=village,
            is_active=is_active,
            milk_type=milk_type,
        )
        with safe_db_operation("farmer_search"):
            cursor = (
                self.collection.find(query)
                .sort("farmer_code", ASCENDING)
                .skip(skip)
                .limit(limit)
            )
            return list(cursor)

    def update_fields(self, farmer_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation(
            "farmer_update",
            conflict_message="A farmer with this Farmer ID already exists.",
        ):
            return self.collection.find_one_and_update(
                {"_id": farmer_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
            )

    def touch_balance_lock(self, farmer_id: ObjectId, *, session: Any = None) -> None:
        """Serialize concurrent balance-mutating transactions for one farmer (prevents write skew)."""
        with safe_db_operation("farmer_balance_lock"):
            self.collection.find_one_and_update(
                {"_id": farmer_id},
                {"$inc": {"balance_lock_version": 1}},
                session=session,
            )
