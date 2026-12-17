"""Financial ledger repository for `financial_transactions` collection."""

import re
from typing import Any

from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument

from src.db.indexes import FINANCIAL_TRANSACTIONS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class FinancialTransactionRepository(BaseRepository):
    """Stores cooperative income and expense transactions across Cash and Bank."""

    collection_name = FINANCIAL_TRANSACTIONS_COLLECTION

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("correction_history", [])

        with safe_db_operation(
            "finance_tx_create",
            conflict_message="Duplicate financial transaction reference or idempotency key detected.",
        ):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, tx_id: ObjectId) -> dict[str, Any] | None:
        with safe_db_operation("finance_tx_find_by_id"):
            return self.collection.find_one({"_id": tx_id})

    def find_by_idempotency_key(self, idempotency_key: str) -> dict[str, Any] | None:
        with safe_db_operation("finance_tx_find_idempotency"):
            return self.collection.find_one({"idempotency_key": idempotency_key})

    def find_by_source(self, source_module: str, source_id: str) -> dict[str, Any] | None:
        with safe_db_operation("finance_tx_find_source"):
            return self.collection.find_one(
                {"source_module": source_module, "source_id": source_id}
            )

    def search(
        self,
        *,
        tx_type: str | None = None,
        category: str | None = None,
        account_type: str | None = None,
        status: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        query_text: str | None = None,
        limit: int = 1000,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if tx_type:
            query["tx_type"] = tx_type
        if category:
            query["category"] = category
        if account_type:
            query["account_type"] = account_type
        if status:
            query["status"] = status
        if start_date or end_date:
            dt_filter: dict[str, Any] = {}
            if start_date:
                dt_filter["$gte"] = start_date
            if end_date:
                dt_filter["$lte"] = end_date
            query["transaction_date"] = dt_filter
        if query_text and query_text.strip():
            escaped = re.escape(query_text.strip())
            query["$or"] = [
                {"transaction_ref": {"$regex": escaped, "$options": "i"}},
                {"description": {"$regex": escaped, "$options": "i"}},
                {"category": {"$regex": escaped, "$options": "i"}},
                {"external_reference": {"$regex": escaped, "$options": "i"}},
            ]

        with safe_db_operation("finance_tx_search"):
            cursor = (
                self.collection.find(query)
                .sort("transaction_datetime", DESCENDING)
                .limit(limit)
            )
            return list(cursor)

    def update_fields(self, tx_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation("finance_tx_update"):
            return self.collection.find_one_and_update(
                {"_id": tx_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
            )
