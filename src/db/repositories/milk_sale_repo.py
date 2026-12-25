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

    def create(self, doc: dict[str, Any], *, session: Any = None) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("correction_history", [])

        with safe_db_operation(
            "milk_sale_create",
            conflict_message="Duplicate milk sale reference or idempotency key detected.",
        ):
            result = self.collection.insert_one(payload, session=session)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, sale_id: ObjectId, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("milk_sale_find_by_id"):
            return self.collection.find_one({"_id": sale_id}, session=session)

    def find_by_idempotency_key(self, idempotency_key: str, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("milk_sale_find_idempotency"):
            return self.collection.find_one({"idempotency_key": idempotency_key}, session=session)

    def find_by_ref(self, sale_ref: str) -> dict[str, Any] | None:
        with safe_db_operation("milk_sale_find_by_ref"):
            return self.collection.find_one({"sale_ref": sale_ref.upper()})

    def _build_query(
        self,
        *,
        milk_type: str | None = None,
        buyer_type: str | None = None,
        status: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        query_text: str | None = None,
    ) -> dict[str, Any]:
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
        return query

    def count(
        self,
        *,
        milk_type: str | None = None,
        buyer_type: str | None = None,
        status: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        query_text: str | None = None,
    ) -> int:
        query = self._build_query(
            milk_type=milk_type,
            buyer_type=buyer_type,
            status=status,
            start_date=start_date,
            end_date=end_date,
            query_text=query_text,
        )
        with safe_db_operation("milk_sale_count"):
            return int(self.collection.count_documents(query))

    def aggregate_grouped(
        self,
        *,
        group_id: Any,
        milk_type: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        include_cancelled_count: bool = False,
    ) -> dict[str, Any]:
        base_match = self._build_query(milk_type=milk_type, start_date=start_date, end_date=end_date)
        active_match = {**base_match, "status": {"$ne": "CANCELLED"}}
        pipeline = [
            {"$match": active_match},
            {
                "$group": {
                    "_id": group_id,
                    "entries": {"$sum": 1},
                    "total_liters": {"$sum": "$quantity_liters"},
                    "total_amount": {"$sum": "$total_amount"},
                }
            },
        ]
        with safe_db_operation("milk_sale_aggregate"):
            rows = list(self.collection.aggregate(pipeline))
            out: dict[str, Any] = {"rows": rows}
            if include_cancelled_count:
                out["cancelled_count"] = int(
                    self.collection.count_documents({**base_match, "status": "CANCELLED"})
                )
            return out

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
        query = self._build_query(
            milk_type=milk_type,
            buyer_type=buyer_type,
            status=status,
            start_date=start_date,
            end_date=end_date,
            query_text=query_text,
        )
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
