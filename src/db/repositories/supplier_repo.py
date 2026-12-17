"""Supplier persistence repository for `suppliers` collection."""

import re
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, ReturnDocument

from src.db.indexes import SUPPLIERS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class SupplierRepository(BaseRepository):
    """CRUD and search queries for feed suppliers."""

    collection_name = SUPPLIERS_COLLECTION

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("is_active", True)

        with safe_db_operation(
            "supplier_create",
            conflict_message="A supplier with this supplier code already exists.",
        ):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, supplier_id: ObjectId) -> dict[str, Any] | None:
        with safe_db_operation("supplier_find_by_id"):
            return self.collection.find_one({"_id": supplier_id})

    def find_by_code(self, supplier_code: str) -> dict[str, Any] | None:
        with safe_db_operation("supplier_find_by_code"):
            return self.collection.find_one({"supplier_code": supplier_code.upper()})

    def search(
        self,
        *,
        query_text: str | None = None,
        is_active: bool | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if is_active is not None:
            query["is_active"] = is_active
        if query_text and query_text.strip():
            escaped = re.escape(query_text.strip())
            query["$or"] = [
                {"supplier_code": {"$regex": escaped, "$options": "i"}},
                {"name": {"$regex": escaped, "$options": "i"}},
                {"contact_number": {"$regex": escaped, "$options": "i"}},
            ]

        with safe_db_operation("supplier_search"):
            cursor = self.collection.find(query).sort("name", ASCENDING).limit(limit)
            return list(cursor)

    def update_fields(self, supplier_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation("supplier_update"):
            return self.collection.find_one_and_update(
                {"_id": supplier_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
            )
