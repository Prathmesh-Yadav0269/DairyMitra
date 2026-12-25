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

    def create(self, doc: dict[str, Any], *, session: Any = None) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("correction_history", [])

        with safe_db_operation(
            "finance_tx_create",
            conflict_message="Duplicate financial transaction reference or idempotency key detected.",
        ):
            result = self.collection.insert_one(payload, session=session)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, tx_id: ObjectId, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("finance_tx_find_by_id"):
            return self.collection.find_one({"_id": tx_id}, session=session)

    def find_by_idempotency_key(self, idempotency_key: str, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("finance_tx_find_idempotency"):
            return self.collection.find_one({"idempotency_key": idempotency_key}, session=session)

    def find_by_source(self, source_module: str, source_id: str, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("finance_tx_find_source"):
            return self.collection.find_one(
                {"source_module": source_module, "source_id": source_id},
                session=session,
            )

    def aggregate_grouped(self, *, start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        """Exact ledger aggregation by type/account/category/date without limit truncation."""
        base: dict[str, Any] = {}
        if start_date or end_date:
            dt_filter: dict[str, Any] = {}
            if start_date:
                dt_filter["$gte"] = start_date
            if end_date:
                dt_filter["$lte"] = end_date
            base["transaction_date"] = dt_filter
        active_match = {**base, "status": {"$ne": "CANCELLED"}}
        pipeline = [
            {"$match": active_match},
            {
                "$group": {
                    "_id": {
                        "tx_type": "$tx_type",
                        "category": "$category",
                        "account_type": "$account_type",
                        "transaction_date": "$transaction_date",
                    },
                    "count": {"$sum": 1},
                    "total_amount": {"$sum": "$amount"},
                }
            },
        ]
        with safe_db_operation("finance_tx_aggregate"):
            rows = list(self.collection.aggregate(pipeline))
            cancelled_count = int(self.collection.count_documents({**base, "status": "CANCELLED"}))
            return {"rows": rows, "cancelled_count": cancelled_count}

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

    def list_all_for_forecasting(self, *, batch_size: int = 5000) -> list[dict[str, Any]]:
        """Fetch all financial transactions via pagination without silent truncation."""
        query: dict[str, Any] = {}
        results: list[dict[str, Any]] = []
        skip = 0
        with safe_db_operation("finance_tx_list_all"):
            while True:
                batch = list(
                    self.collection.find(query)
                    .sort("transaction_date", 1)
                    .skip(skip)
                    .limit(batch_size)
                )
                if not batch:
                    break
                results.extend(batch)
                if len(batch) < batch_size:
                    break
                skip += batch_size
        return results

    def update_fields(self, tx_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation("finance_tx_update"):
            return self.collection.find_one_and_update(
                {"_id": tx_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
            )
