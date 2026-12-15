"""Milk collection persistence repository for `milk_collections` collection."""

import re
from typing import Any

from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument

from src.db.indexes import MILK_COLLECTIONS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class MilkCollectionRepository(BaseRepository):
    """Stores farmer-linked milk collection entries and correction trails."""

    collection_name = MILK_COLLECTIONS_COLLECTION

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("correction_history", [])

        with safe_db_operation(
            "milk_collection_create",
            conflict_message="A milk collection record with this reference already exists.",
        ):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, collection_id: ObjectId) -> dict[str, Any] | None:
        with safe_db_operation("milk_collection_find_by_id"):
            return self.collection.find_one({"_id": collection_id})

    def find_by_ref(self, collection_ref: str) -> dict[str, Any] | None:
        with safe_db_operation("milk_collection_find_by_ref"):
            return self.collection.find_one({"collection_ref": collection_ref.upper()})

    def search(
        self,
        *,
        farmer_id: ObjectId | None = None,
        farmer_code: str | None = None,
        milk_type: str | None = None,
        shift: str | None = None,
        status: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        query_text: str | None = None,
        limit: int = 200,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if farmer_id is not None:
            query["farmer_id"] = farmer_id
        if farmer_code:
            query["farmer_code"] = farmer_code.upper()
        if milk_type:
            query["milk_type"] = milk_type
        if shift:
            query["shift"] = shift
        if status:
            query["status"] = status
        if start_date or end_date:
            date_filter: dict[str, Any] = {}
            if start_date:
                date_filter["$gte"] = start_date
            if end_date:
                date_filter["$lte"] = end_date
            query["collection_date"] = date_filter
        if query_text and query_text.strip():
            escaped = re.escape(query_text.strip())
            query["$or"] = [
                {"collection_ref": {"$regex": escaped, "$options": "i"}},
                {"farmer_code": {"$regex": escaped, "$options": "i"}},
                {"farmer_name": {"$regex": escaped, "$options": "i"}},
            ]

        with safe_db_operation("milk_collection_search"):
            cursor = (
                self.collection.find(query)
                .sort("collection_datetime", DESCENDING)
                .skip(skip)
                .limit(limit)
            )
            return list(cursor)

    def update_fields(self, collection_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation("milk_collection_update"):
            return self.collection.find_one_and_update(
                {"_id": collection_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
            )
