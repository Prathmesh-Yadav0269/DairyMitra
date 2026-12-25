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

    def create(self, doc: dict[str, Any], *, session: Any = None) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("correction_history", [])

        with safe_db_operation(
            "milk_collection_create",
            conflict_message="Duplicate milk collection reference or idempotency key detected.",
        ):
            result = self.collection.insert_one(payload, session=session)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, collection_id: ObjectId, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("milk_collection_find_by_id"):
            return self.collection.find_one({"_id": collection_id}, session=session)

    def find_by_idempotency_key(self, idempotency_key: str, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("milk_collection_find_idempotency"):
            return self.collection.find_one({"idempotency_key": idempotency_key}, session=session)

    def find_by_ref(self, collection_ref: str) -> dict[str, Any] | None:
        with safe_db_operation("milk_collection_find_by_ref"):
            return self.collection.find_one({"collection_ref": collection_ref.upper()})

    def _build_query(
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
    ) -> dict[str, Any]:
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
        return query

    def count(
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
    ) -> int:
        query = self._build_query(
            farmer_id=farmer_id,
            farmer_code=farmer_code,
            milk_type=milk_type,
            shift=shift,
            status=status,
            start_date=start_date,
            end_date=end_date,
            query_text=query_text,
        )
        with safe_db_operation("milk_collection_count"):
            return int(self.collection.count_documents(query))

    def sum_by_farmer(self, farmer_id: ObjectId, *, session: Any = None) -> float:
        """Exact non-voided milk earnings total for one farmer via aggregation."""
        pipeline = [
            {"$match": {"farmer_id": farmer_id, "status": {"$ne": "VOIDED"}}},
            {"$group": {"_id": None, "total_amount": {"$sum": "$total_amount"}}},
        ]
        with safe_db_operation("milk_collection_sum_farmer"):
            rows = list(self.collection.aggregate(pipeline, session=session))
            return float(rows[0]["total_amount"]) if rows else 0.0

    def sum_by_all_farmers(self) -> dict[ObjectId, float]:
        """Exact non-voided milk earnings grouped by farmer_id."""
        pipeline = [
            {"$match": {"status": {"$ne": "VOIDED"}}},
            {"$group": {"_id": "$farmer_id", "total_amount": {"$sum": "$total_amount"}}},
        ]
        with safe_db_operation("milk_collection_sum_all_farmers"):
            return {row["_id"]: float(row["total_amount"]) for row in self.collection.aggregate(pipeline)}

    def aggregate_grouped(
        self,
        *,
        group_id: Any,
        milk_type: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        include_voided_count: bool = False,
    ) -> dict[str, Any]:
        """Run server-side weighted aggregation without row-limit truncation."""
        base_match = self._build_query(milk_type=milk_type, start_date=start_date, end_date=end_date)
        active_match = {**base_match, "status": {"$ne": "VOIDED"}}
        pipeline = [
            {"$match": active_match},
            {
                "$group": {
                    "_id": group_id,
                    "entries": {"$sum": 1},
                    "total_liters": {"$sum": "$quantity_liters"},
                    "total_amount": {"$sum": "$total_amount"},
                    "w_fat": {"$sum": {"$multiply": ["$quantity_liters", "$fat_percent"]}},
                    "w_snf": {"$sum": {"$multiply": ["$quantity_liters", "$snf_percent"]}},
                }
            },
        ]
        with safe_db_operation("milk_collection_aggregate"):
            rows = list(self.collection.aggregate(pipeline))
            out: dict[str, Any] = {"rows": rows}
            if include_voided_count:
                voided_match = {**base_match, "status": "VOIDED"}
                out["voided_count"] = int(self.collection.count_documents(voided_match))
            return out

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
        query = self._build_query(
            farmer_id=farmer_id,
            farmer_code=farmer_code,
            milk_type=milk_type,
            shift=shift,
            status=status,
            start_date=start_date,
            end_date=end_date,
            query_text=query_text,
        )
        with safe_db_operation("milk_collection_search"):
            cursor = (
                self.collection.find(query)
                .sort("collection_datetime", DESCENDING)
                .skip(skip)
                .limit(limit)
            )
            return list(cursor)

    def list_all_for_forecasting(
        self,
        *,
        farmer_id: ObjectId | None = None,
        batch_size: int = 5000,
    ) -> list[dict[str, Any]]:
        """Fetch all collection records via pagination without silent truncation."""
        query: dict[str, Any] = {}
        if farmer_id is not None:
            query["farmer_id"] = farmer_id
        results: list[dict[str, Any]] = []
        skip = 0
        with safe_db_operation("milk_collection_list_all"):
            while True:
                batch = list(
                    self.collection.find(query)
                    .sort("collection_date", 1)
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

    def update_fields(
        self,
        collection_id: ObjectId,
        updates: dict[str, Any],
        *,
        session: Any = None,
    ) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation("milk_collection_update"):
            return self.collection.find_one_and_update(
                {"_id": collection_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
                session=session,
            )
