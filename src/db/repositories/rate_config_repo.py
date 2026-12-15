"""Persistence repository for configurable cooperative milk rate rules."""

from typing import Any

from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument

from src.db.indexes import MILK_RATE_CONFIGS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class RateConfigRepository(BaseRepository):
    """Stores cooperative-configured milk rate formulas and slab charts."""

    collection_name = MILK_RATE_CONFIGS_COLLECTION

    def create(self, config_doc: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        payload = dict(config_doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        payload.setdefault("is_active", True)

        with safe_db_operation(
            "rate_config_create",
            conflict_message="A rate configuration with this code already exists.",
        ):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_code(self, config_code: str) -> dict[str, Any] | None:
        with safe_db_operation("rate_config_find_by_code"):
            return self.collection.find_one({"config_code": config_code.upper()})

    def find_active_for_milk_type(self, milk_type: str) -> dict[str, Any] | None:
        with safe_db_operation("rate_config_find_active"):
            cursor = (
                self.collection.find({"milk_type": milk_type, "is_active": True})
                .sort("effective_from", DESCENDING)
                .limit(1)
            )
            results = list(cursor)
            return results[0] if results else None

    def deactivate_for_milk_type(self, milk_type: str) -> int:
        with safe_db_operation("rate_config_deactivate"):
            result = self.collection.update_many(
                {"milk_type": milk_type, "is_active": True},
                {"$set": {"is_active": False, "updated_at": utc_now()}},
            )
            return int(result.modified_count)

    def list_configs(
        self,
        *,
        milk_type: str | None = None,
        is_active: bool | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if milk_type is not None:
            query["milk_type"] = milk_type
        if is_active is not None:
            query["is_active"] = is_active

        with safe_db_operation("rate_config_list"):
            cursor = (
                self.collection.find(query)
                .sort("effective_from", DESCENDING)
                .limit(limit)
            )
            return list(cursor)

    def update_fields(self, config_id: ObjectId, updates: dict[str, Any]) -> dict[str, Any] | None:
        payload = dict(updates)
        payload["updated_at"] = utc_now()
        with safe_db_operation("rate_config_update"):
            return self.collection.find_one_and_update(
                {"_id": config_id},
                {"$set": payload},
                return_document=ReturnDocument.AFTER,
            )
