"""Feed sales persistence repository for `feed_sales` collection."""

import re
from typing import Any

from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument

from src.db.indexes import FEED_SALES_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class FeedSaleRepository(BaseRepository):
    """Stores farmer-linked feed sale records and correction history."""

    collection_name = FEED_SALES_COLLECTION

    def create(self, doc: dict[str, Any], *, session: Any = None) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("correction_history", [])

        with safe_db_operation(
            "feed_sale_create",
            conflict_message="Duplicate feed sale reference or idempotency key detected.",
        ):
            result = self.collection.insert_one(payload, session=session)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, sale_id: ObjectId, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("feed_sale_find_by_id"):
            return self.collection.find_one({"_id": sale_id}, session=session)

    def find_by_idempotency_key(self, idempotency_key: str, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("feed_sale_find_idempotency"):
            return self.collection.find_one({"idempotency_key": idempotency_key}, session=session)

    def delete_by_id(self, sale_id: ObjectId, *, session: Any = None) -> None:
        """Internal rollback helper when a multi-step non-transactional sale fails."""
        with safe_db_operation("feed_sale_rollback_delete"):
            self.collection.delete_one({"_id": sale_id}, session=session)

    def sum_credit_due_by_farmer(self, farmer_id: ObjectId, *, session: Any = None) -> float:
        pipeline = [
            {"$match": {"farmer_id": farmer_id, "status": {"$ne": "CANCELLED"}}},
            {"$group": {"_id": None, "balance_due": {"$sum": "$balance_due"}}},
        ]
        with safe_db_operation("feed_sale_sum_farmer_due"):
            rows = list(self.collection.aggregate(pipeline, session=session))
            return float(rows[0]["balance_due"]) if rows else 0.0

    def sum_credit_due_by_all_farmers(self) -> dict[ObjectId, float]:
        pipeline = [
            {"$match": {"status": {"$ne": "CANCELLED"}}},
            {"$group": {"_id": "$farmer_id", "balance_due": {"$sum": "$balance_due"}}},
        ]
        with safe_db_operation("feed_sale_sum_all_farmer_dues"):
            return {row["_id"]: float(row["balance_due"]) for row in self.collection.aggregate(pipeline)}

    def aggregate_summary(self, *, start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        base: dict[str, Any] = {}
        if start_date or end_date:
            dt_filter: dict[str, Any] = {}
            if start_date:
                dt_filter["$gte"] = start_date
            if end_date:
                dt_filter["$lte"] = end_date
            base["sale_date"] = dt_filter
        active_match = {**base, "status": {"$ne": "CANCELLED"}}
        pipeline = [
            {"$match": active_match},
            {
                "$group": {
                    "_id": None,
                    "entries": {"$sum": 1},
                    "total_quantity": {"$sum": "$quantity"},
                    "total_amount": {"$sum": "$total_amount"},
                    "total_collected": {"$sum": "$amount_paid"},
                    "total_credit_due": {"$sum": "$balance_due"},
                }
            },
        ]
        with safe_db_operation("feed_sale_aggregate_summary"):
            rows = list(self.collection.aggregate(pipeline))
            cancelled_count = int(self.collection.count_documents({**base, "status": "CANCELLED"}))
            if not rows:
                return {
                    "entries": 0,
                    "cancelled_count": cancelled_count,
                    "total_quantity": 0.0,
                    "total_amount": 0.0,
                    "total_collected": 0.0,
                    "total_credit_due": 0.0,
                }
            r = rows[0]
            return {
                "entries": int(r["entries"]),
                "cancelled_count": cancelled_count,
                "total_quantity": float(r["total_quantity"]),
                "total_amount": float(r["total_amount"]),
                "total_collected": float(r["total_collected"]),
                "total_credit_due": float(r["total_credit_due"]),
            }

    def aggregate_by_date(self, *, start_date: str | None = None, end_date: str | None = None) -> list[dict[str, Any]]:
        match: dict[str, Any] = {"status": {"$ne": "CANCELLED"}}
        if start_date or end_date:
            dt_filter: dict[str, Any] = {}
            if start_date:
                dt_filter["$gte"] = start_date
            if end_date:
                dt_filter["$lte"] = end_date
            match["sale_date"] = dt_filter
        pipeline = [
            {"$match": match},
            {"$group": {"_id": "$sale_date", "total_amount": {"$sum": "$total_amount"}}},
        ]
        with safe_db_operation("feed_sale_aggregate_by_date"):
            return list(self.collection.aggregate(pipeline))

    def aggregate_demand_by_item(self) -> dict[str, Any]:
        """Exact non-cancelled feed demand per item_id plus distinct sale dates count."""
        item_pipeline = [
            {"$match": {"status": {"$ne": "CANCELLED"}}},
            {"$group": {"_id": "$item_id", "total_qty": {"$sum": "$quantity"}}},
        ]
        days_pipeline = [
            {"$match": {"status": {"$ne": "CANCELLED"}}},
            {"$group": {"_id": None, "sale_dates": {"$addToSet": "$sale_date"}}},
        ]
        with safe_db_operation("feed_sale_aggregate_demand_by_item"):
            by_item = {str(r["_id"]): float(r["total_qty"]) for r in self.collection.aggregate(item_pipeline)}
            day_rows = list(self.collection.aggregate(days_pipeline))
            distinct_days = len(day_rows[0]["sale_dates"]) if day_rows else 0
            return {"by_item": by_item, "distinct_sale_days": distinct_days}

    def search(
        self,
        *,
        farmer_id: ObjectId | None = None,
        item_id: ObjectId | None = None,
        payment_status: str | None = None,
        status: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        query_text: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if farmer_id is not None:
            query["farmer_id"] = farmer_id
        if item_id is not None:
            query["item_id"] = item_id
        if payment_status:
            query["payment_status"] = payment_status
        if status:
            query["status"] = status
        if start_date or end_date:
            dt_filter: dict[str, Any] = {}
            if start_date:
                dt_filter["$gte"] = start_date
            if end_date:
                dt_filter["$lte"] = end_date
            query["sale_date"] = dt_filter
        if query_text and query_text.strip():
            escaped = re.escape(query_text.strip())
            query["$or"] = [
                {"sale_ref": {"$regex": escaped, "$options": "i"}},
                {"farmer_code": {"$regex": escaped, "$options": "i"}},
                {"farmer_name": {"$regex": escaped, "$options": "i"}},
                {"item_name": {"$regex": escaped, "$options": "i"}},
            ]

        with safe_db_operation("feed_sale_search"):
            cursor = self.collection.find(query).sort("sale_datetime", DESCENDING).limit(limit)
            return list(cursor)

    def list_all_for_forecasting(self, *, batch_size: int = 5000) -> list[dict[str, Any]]:
        """Fetch all feed sales via pagination without silent truncation."""
        query: dict[str, Any] = {}
        results: list[dict[str, Any]] = []
        skip = 0
        with safe_db_operation("feed_sale_list_all"):
            while True:
                batch = list(
                    self.collection.find(query)
                    .sort("sale_date", 1)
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

    def update_fields(self, sale_id: ObjectId, updates: dict[str, Any], *, session: Any = None) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation("feed_sale_update"):
            return self.collection.find_one_and_update(
                {"_id": sale_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
                session=session,
            )
