"""Feed purchases persistence repository for `feed_purchases` collection."""

import re
from typing import Any

from bson import ObjectId
from pymongo import DESCENDING

from src.db.indexes import FEED_PURCHASES_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class FeedPurchaseRepository(BaseRepository):
    """Stores feed purchase transactions and prevents duplicate invoices/keys."""

    collection_name = FEED_PURCHASES_COLLECTION

    def create(self, doc: dict[str, Any], *, session: Any = None) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)

        with safe_db_operation(
            "feed_purchase_create",
            conflict_message="Duplicate purchase reference, idempotency key, or supplier invoice detected.",
        ):
            result = self.collection.insert_one(payload, session=session)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, purchase_id: ObjectId, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("feed_purchase_find_by_id"):
            return self.collection.find_one({"_id": purchase_id}, session=session)

    def find_by_idempotency_key(self, idempotency_key: str, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("feed_purchase_find_idempotency"):
            return self.collection.find_one({"idempotency_key": idempotency_key}, session=session)

    def delete_by_id(self, purchase_id: ObjectId, *, session: Any = None) -> None:
        """Internal rollback helper when a multi-step purchase fails before commit."""
        with safe_db_operation("feed_purchase_rollback_delete"):
            self.collection.delete_one({"_id": purchase_id}, session=session)

    def _date_match(self, start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        match: dict[str, Any] = {}
        if start_date or end_date:
            dt_filter: dict[str, Any] = {}
            if start_date:
                dt_filter["$gte"] = start_date
            if end_date:
                dt_filter["$lte"] = end_date
            match["purchase_date"] = dt_filter
        return match

    def count(self, *, start_date: str | None = None, end_date: str | None = None) -> int:
        with safe_db_operation("feed_purchase_count"):
            return int(self.collection.count_documents(self._date_match(start_date, end_date)))

    def aggregate_summary(self, *, start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        pipeline = [
            {"$match": self._date_match(start_date, end_date)},
            {
                "$group": {
                    "_id": None,
                    "entries": {"$sum": 1},
                    "total_quantity": {"$sum": "$quantity"},
                    "total_amount": {"$sum": "$total_amount"},
                    "paid_amount": {"$sum": {"$cond": [{"$eq": ["$payment_status", "PAID"]}, "$total_amount", 0]}},
                    "credit_amount": {"$sum": {"$cond": [{"$eq": ["$payment_status", "CREDIT"]}, "$total_amount", 0]}},
                }
            },
        ]
        with safe_db_operation("feed_purchase_aggregate_summary"):
            rows = list(self.collection.aggregate(pipeline))
            if not rows:
                return {"entries": 0, "total_quantity": 0.0, "total_amount": 0.0, "paid_amount": 0.0, "credit_amount": 0.0}
            r = rows[0]
            return {
                "entries": int(r["entries"]),
                "total_quantity": float(r["total_quantity"]),
                "total_amount": float(r["total_amount"]),
                "paid_amount": float(r["paid_amount"]),
                "credit_amount": float(r["credit_amount"]),
            }

    def aggregate_by_date(self, *, start_date: str | None = None, end_date: str | None = None) -> list[dict[str, Any]]:
        pipeline = [
            {"$match": self._date_match(start_date, end_date)},
            {"$group": {"_id": "$purchase_date", "total_amount": {"$sum": "$total_amount"}}},
        ]
        with safe_db_operation("feed_purchase_aggregate_by_date"):
            return list(self.collection.aggregate(pipeline))

    def search(
        self,
        *,
        supplier_id: ObjectId | None = None,
        item_id: ObjectId | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        query_text: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if supplier_id is not None:
            query["supplier_id"] = supplier_id
        if item_id is not None:
            query["item_id"] = item_id
        if start_date or end_date:
            dt_filter: dict[str, Any] = {}
            if start_date:
                dt_filter["$gte"] = start_date
            if end_date:
                dt_filter["$lte"] = end_date
            query["purchase_date"] = dt_filter
        if query_text and query_text.strip():
            escaped = re.escape(query_text.strip())
            query["$or"] = [
                {"purchase_ref": {"$regex": escaped, "$options": "i"}},
                {"invoice_number": {"$regex": escaped, "$options": "i"}},
                {"supplier_name": {"$regex": escaped, "$options": "i"}},
                {"item_name": {"$regex": escaped, "$options": "i"}},
            ]

        with safe_db_operation("feed_purchase_search"):
            cursor = (
                self.collection.find(query)
                .sort("purchase_datetime", DESCENDING)
                .limit(limit)
            )
            return list(cursor)
