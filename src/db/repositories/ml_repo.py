"""ML Model Registry and Forecast persistence repositories."""

from typing import Any

from bson import ObjectId
from pymongo import DESCENDING, ReturnDocument

from src.db.indexes import ML_FORECASTS_COLLECTION, ML_MODELS_COLLECTION
from src.db.repositories.base import BaseRepository, safe_db_operation, utc_now


class ModelRegistryRepository(BaseRepository):
    """Stores immutable ML model versions and activation status."""

    collection_name = ML_MODELS_COLLECTION

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        payload = dict(doc)
        payload.setdefault("created_at", now)
        payload.setdefault("updated_at", now)
        with safe_db_operation(
            "ml_model_create",
            conflict_message="Model version already exists in registry.",
        ):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def find_by_id(self, model_id: ObjectId) -> dict[str, Any] | None:
        with safe_db_operation("ml_model_find_by_id"):
            return self.collection.find_one({"_id": model_id})

    def find_latest_version_number(self, model_name: str) -> int:
        with safe_db_operation("ml_model_latest_version"):
            cursor = (
                self.collection.find({"model_name": model_name})
                .sort("version", DESCENDING)
                .limit(1)
            )
            docs = list(cursor)
            return int(docs[0]["version"]) if docs else 0

    def find_active_by_domain(self, target_domain: str) -> dict[str, Any] | None:
        with safe_db_operation("ml_model_find_active_domain"):
            cursor = (
                self.collection.find({"target_domain": target_domain, "is_active": True})
                .sort("version", DESCENDING)
                .limit(1)
            )
            docs = list(cursor)
            return docs[0] if docs else None

    def list_models(
        self,
        *,
        model_name: str | None = None,
        target_domain: str | None = None,
        is_active: bool | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if model_name:
            query["model_name"] = model_name
        if target_domain:
            query["target_domain"] = target_domain
        if is_active is not None:
            query["is_active"] = is_active

        with safe_db_operation("ml_model_list"):
            cursor = (
                self.collection.find(query)
                .sort("created_at", DESCENDING)
                .limit(limit)
            )
            return list(cursor)

    def deactivate_by_name(self, model_name: str) -> int:
        with safe_db_operation("ml_model_deactivate_name"):
            res = self.collection.update_many(
                {"model_name": model_name, "is_active": True},
                {"$set": {"is_active": False, "status": "RETIRED", "updated_at": utc_now()}},
            )
            return int(res.modified_count)

    def update_status(self, model_id: ObjectId, *, is_active: bool, status: str) -> dict[str, Any] | None:
        with safe_db_operation("ml_model_update_status"):
            return self.collection.find_one_and_update(
                {"_id": model_id},
                {"$set": {"is_active": is_active, "status": status, "updated_at": utc_now()}},
                return_document=ReturnDocument.AFTER,
            )


class ForecastRepository(BaseRepository):
    """Stores generated forecast runs separately from operational records."""

    collection_name = ML_FORECASTS_COLLECTION

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        payload = dict(doc)
        payload.setdefault("generated_at", utc_now())
        with safe_db_operation("ml_forecast_create"):
            result = self.collection.insert_one(payload)
            payload["_id"] = result.inserted_id
            return payload

    def list_forecasts(
        self,
        *,
        target_domain: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}
        if target_domain:
            query["target_domain"] = target_domain
        with safe_db_operation("ml_forecast_list"):
            cursor = (
                self.collection.find(query)
                .sort("generated_at", DESCENDING)
                .limit(limit)
            )
            return list(cursor)
