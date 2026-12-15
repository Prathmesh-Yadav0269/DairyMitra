"""Milk sales persistence repository for `milk_sales` collection."""

import re
from typing import Any

from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument

from src.db.indexes import MILK_SALES_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class MilkSaleRepository(BaseRepository):
    """Stores milk sale transactions independently from milk collections."""

    collection_name = MILK_SALES_COLLECTION

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("correction_history", [])

        with safe_db_operation(
            "milk_sale_create",
            conflict_message="A milk sale record with this reference already exists.",
        ):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, sale_id: ObjectId) -> dict[str, Any] | None:
        with safe_db_operation("milk_sale_find_by_id"):
            return self.collection.find_one({"_id": sale_id})

    def find_by_ref(self, sale_ref: str) -> dict[str, Any] | None:
        with safe_db_operation("milk_sale_find_by_ref"):
            return self.collection.find_one({"sale_ref": sale_ref.upper()})

    def search(
        self,
        *,
        milk_type: str | None = None,
        buyer_type: str | None = None,
        status: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        query_text: str | None = None,
        limit: int = 200,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if milk_type:
            query["milk_type"] = milk_type
        if buyer_type:
            query["buyer_type"] = buyer_type
        if status:
            query["status"] = status
        if start_date or end_date:
            date_filter: dict[str, Any] = {}
            if start_date:
                date_filter["$gte"] = start_date
            if end_date:
                date_filter["$lte"] = end_date
            query["sale_date"] = date_filter
        if query_text and query_text.strip():
            escaped = re.escape(query_text.strip())
            query["$or"] = [
                {"sale_ref": {"$regex": escaped, "$options": "i"}},
                {"buyer_name": {"$regex": escaped, "$options": "i"}},
            ]

        with safe_db_operation("milk_sale_search"):
            cursor = (
                self.collection.find(query)
                .sort("sale_datetime", DESCENDING)
                .skip(skip)
                .limit(limit)
            )
            return list(cursor)

    def update_fields(self, sale_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation("milk_sale_update"):
            return self.collection.find_one_and_update(
                {"_id": sale_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
            )
