"""Farmer payments persistence repository for `farmer_payments` collection."""

import re
from typing import Any

from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument

from src.db.indexes import FARMER_PAYMENTS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class FarmerPaymentRepository(BaseRepository):
    """Stores farmer payment disbursements and correction/cancellation history."""

    collection_name = FARMER_PAYMENTS_COLLECTION

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("correction_history", [])

        with safe_db_operation(
            "farmer_payment_create",
            conflict_message="Duplicate farmer payment reference or idempotency key detected.",
        ):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, payment_id: ObjectId) -> dict[str, Any] | None:
        with safe_db_operation("farmer_payment_find_by_id"):
            return self.collection.find_one({"_id": payment_id})

    def find_by_idempotency_key(self, idempotency_key: str) -> dict[str, Any] | None:
        with safe_db_operation("farmer_payment_find_idempotency"):
            return self.collection.find_one({"idempotency_key": idempotency_key})

    def search(
        self,
        *,
        farmer_id: ObjectId | None = None,
        payment_method: str | None = None,
        status: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        query_text: str | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if farmer_id is not None:
            query["farmer_id"] = farmer_id
        if payment_method:
            query["payment_method"] = payment_method
        if status:
            query["status"] = status
        if start_date or end_date:
            dt_filter: dict[str, Any] = {}
            if start_date:
                dt_filter["$gte"] = start_date
            if end_date:
                dt_filter["$lte"] = end_date
            query["payment_date"] = dt_filter
        if query_text and query_text.strip():
            escaped = re.escape(query_text.strip())
            query["$or"] = [
                {"payment_ref": {"$regex": escaped, "$options": "i"}},
                {"farmer_code": {"$regex": escaped, "$options": "i"}},
                {"farmer_name": {"$regex": escaped, "$options": "i"}},
                {"external_reference": {"$regex": escaped, "$options": "i"}},
            ]

        with safe_db_operation("farmer_payment_search"):
            cursor = (
                self.collection.find(query)
                .sort("payment_datetime", DESCENDING)
                .limit(limit)
            )
            return list(cursor)

    def update_fields(self, payment_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation("farmer_payment_update"):
            return self.collection.find_one_and_update(
                {"_id": payment_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
            )
