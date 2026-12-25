"""Feed inventory and stock movement repositories."""

import re
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument

from src.db.indexes import INVENTORY_ITEMS_COLLECTION, STOCK_MOVEMENTS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class InventoryItemRepository(BaseRepository):
    """Persistence and atomic stock updates for `inventory_items`."""

    collection_name = INVENTORY_ITEMS_COLLECTION

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("is_active", True)

        with safe_db_operation(
            "inventory_item_create",
            conflict_message="An inventory item with this item code already exists.",
        ):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, item_id: ObjectId, *, session: Any = None) -> dict[str, Any] | None:
        with safe_db_operation("inventory_item_find_by_id"):
            return self.collection.find_one({"_id": item_id}, session=session)

    def find_by_code(self, item_code: str) -> dict[str, Any] | None:
        with safe_db_operation("inventory_item_find_by_code"):
            return self.collection.find_one({"item_code": item_code.upper()})

    def search(
        self,
        *,
        query_text: str | None = None,
        category: str | None = None,
        is_active: bool | None = None,
        limit: int = 200,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if category:
            query["category"] = category
        if is_active is not None:
            query["is_active"] = is_active
        if query_text and query_text.strip():
            escaped = re.escape(query_text.strip())
            query["$or"] = [
                {"item_code": {"$regex": escaped, "$options": "i"}},
                {"name": {"$regex": escaped, "$options": "i"}},
                {"description": {"$regex": escaped, "$options": "i"}},
            ]

        with safe_db_operation("inventory_item_search"):
            cursor = (
                self.collection.find(query)
                .sort("item_code", ASCENDING)
                .skip(skip)
                .limit(limit)
            )
            return list(cursor)

    def update_fields(self, item_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation("inventory_item_update"):
            return self.collection.find_one_and_update(
                {"_id": item_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
            )

    def aggregate_summary(
        self,
        *,
        category: str | None = None,
        is_active: bool | None = None,
    ) -> dict[str, Any]:
        """Aggregate exact inventory counts and valuation without limit truncation."""
        match: dict[str, Any] = {}
        if category:
            match["category"] = category
        if is_active is not None:
            match["is_active"] = is_active
        pipeline = [
            {"$match": match},
            {
                "$group": {
                    "_id": None,
                    "total_items": {"$sum": 1},
                    "active_items": {"$sum": {"$cond": [{"$eq": ["$is_active", True]}, 1, 0]}},
                    "low_stock_count": {
                        "$sum": {
                            "$cond": [
                                {
                                    "$and": [
                                        {"$eq": ["$is_active", True]},
                                        {"$lte": ["$current_stock", "$min_stock_level"]},
                                    ]
                                },
                                1,
                                0,
                            ]
                        }
                    },
                    "total_valuation": {
                        "$sum": {
                            "$cond": [
                                {"$eq": ["$is_active", True]},
                                {"$multiply": ["$current_stock", "$unit_cost"]},
                                0,
                            ]
                        }
                    },
                }
            },
        ]
        with safe_db_operation("inventory_item_aggregate_summary"):
            rows = list(self.collection.aggregate(pipeline))
            if not rows:
                return {"total_items": 0, "active_items": 0, "low_stock_count": 0, "total_valuation": 0.0}
            r = rows[0]
            return {
                "total_items": int(r["total_items"]),
                "active_items": int(r["active_items"]),
                "low_stock_count": int(r["low_stock_count"]),
                "total_valuation": float(r["total_valuation"]),
            }

    def iter_batched(self, *, category: str | None = None, is_active: bool | None = None, batch_size: int = 500):
        query: dict[str, Any] = {}
        if category:
            query["category"] = category
        if is_active is not None:
            query["is_active"] = is_active
        skip = 0
        while True:
            with safe_db_operation("inventory_item_iter_batched"):
                batch = list(
                    self.collection.find(query)
                    .sort("item_code", ASCENDING)
                    .skip(skip)
                    .limit(batch_size)
                )
            if not batch:
                break
            yield batch
            if len(batch) < batch_size:
                break
            skip += batch_size

    def adjust_stock_atomic(
        self,
        item_id: ObjectId,
        delta: float,
        *,
        require_active: bool = False,
        min_stock_required: float | None = None,
        new_unit_cost: float | None = None,
        session: Any = None,
    ) -> dict[str, Any] | None:
        """Atomically increment or decrement stock with non-negative guard."""
        query: dict[str, Any] = {"_id": item_id}
        if require_active:
            query["is_active"] = True
        if min_stock_required is not None:
            query["current_stock"] = {"$gte": min_stock_required}

        set_fields: dict[str, Any] = {"updated_at": utc_now()}
        if new_unit_cost is not None:
            set_fields["unit_cost"] = new_unit_cost

        with safe_db_operation("inventory_adjust_stock_atomic"):
            return self.collection.find_one_and_update(
                query,
                {"$inc": {"current_stock": delta}, "$set": set_fields},
                return_document=ReturnDocument.AFTER,
                session=session,
            )


class StockMovementRepository(BaseRepository):
    """Append-only stock movement audit trail for `stock_movements`."""

    collection_name = STOCK_MOVEMENTS_COLLECTION

    def create(self, doc: dict[str, Any], *, session: Any = None) -> dict[str, Any]:
        payload = dict(doc)
        payload.setdefault("created_at", utc_now())
        with safe_db_operation("stock_movement_create"):
            result = self.collection.insert_one(payload, session=session)
            payload["_id"] = result.inserted_id
            return payload

    def delete_by_id(self, movement_id: ObjectId, *, session: Any = None) -> None:
        """Internal rollback helper when a multi-step non-transactional write fails."""
        with safe_db_operation("stock_movement_rollback_delete"):
            self.collection.delete_one({"_id": movement_id}, session=session)

    def aggregate_by_date(
        self,
        *,
        movement_type: str,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        match: dict[str, Any] = {"movement_type": movement_type}
        if start_date or end_date:
            dt_filter: dict[str, Any] = {}
            if start_date:
                dt_filter["$gte"] = start_date
            if end_date:
                dt_filter["$lte"] = end_date
            match["movement_date"] = dt_filter
        pipeline = [
            {"$match": match},
            {"$group": {"_id": "$movement_date", "qty_abs": {"$sum": {"$abs": "$quantity_delta"}}}},
        ]
        with safe_db_operation("stock_movement_aggregate_by_date"):
            return list(self.collection.aggregate(pipeline))

    def list_movements(
        self,
        *,
        item_id: ObjectId | None = None,
        movement_type: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if item_id is not None:
            query["item_id"] = item_id
        if movement_type:
            query["movement_type"] = movement_type
        if start_date or end_date:
            dt_filter: dict[str, Any] = {}
            if start_date:
                dt_filter["$gte"] = start_date
            if end_date:
                dt_filter["$lte"] = end_date
            query["movement_date"] = dt_filter

        with safe_db_operation("stock_movement_list"):
            cursor = (
                self.collection.find(query)
                .sort("movement_datetime", DESCENDING)
                .limit(limit)
            )
            return list(cursor)
