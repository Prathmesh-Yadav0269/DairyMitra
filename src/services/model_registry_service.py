"""ML Model Registry & Version Management service."""

from pathlib import Path
from typing import Any

import joblib

from src.config.settings import Settings
from src.core.exceptions import NotFoundError, ValidationError
from src.core.validators import require_non_empty_str, validate_code, validate_object_id
from src.db.repositories.ml_repo import ModelRegistryRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditOutcome, AuditService


def to_public_model(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "model_name": doc["model_name"],
        "model_type": doc["model_type"],
        "target_domain": doc["target_domain"],
        "version": int(doc["version"]),
        "trained_at": doc["trained_at"],
        "training_date_range": doc["training_date_range"],
        "feature_names": list(doc.get("feature_names", [])),
        "metrics": dict(doc.get("metrics", {})),
        "baseline_metrics": dict(doc.get("baseline_metrics", {})),
        "beats_baseline": bool(doc.get("beats_baseline", False)),
        "artifact_path": doc["artifact_path"],
        "status": doc["status"],
        "is_active": bool(doc.get("is_active", False)),
        "config": dict(doc.get("config", {})),
        "metadata": dict(doc.get("metadata", {})),
        "trained_by_username": doc["trained_by_username"],
    }


class ModelRegistryService:
    """Manages immutable ML model versions, artifacts, and controlled activation."""

    def __init__(
        self,
        *,
        model_repo: ModelRegistryRepository,
        settings: Settings,
        audit_service: AuditService,
    ) -> None:
        self._models = model_repo
        self._settings = settings
        self._audit = audit_service

    def _artifacts_root(self) -> Path:
        root = Path(self._settings.model_artifacts_dir).resolve()
        root.mkdir(parents=True, exist_ok=True)
        return root

    def _safe_artifact_path(self, file_name: str) -> Path:
        root = self._artifacts_root()
        candidate = (root / file_name).resolve()
        if root not in candidate.parents and candidate != root:
            raise ValidationError("Invalid model artifact path.", field="artifact_path")
        return candidate

    def register_model_version(
        self,
        actor: ActorContext | None,
        *,
        model_name: str,
        model_type: str,
        target_domain: str,
        model_object: Any,
        training_date_range: dict[str, str],
        feature_names: list[str],
        metrics: dict[str, Any],
        baseline_metrics: dict[str, Any],
        beats_baseline: bool,
        config: dict[str, Any],
        metadata: dict[str, Any] | None = None,
        activate: bool = True,
    ) -> dict[str, Any]:
        """Persist a new immutable model version and artifact without overwriting old versions."""
        verified = authorize(
            actor,
            Permission.MODELS_MANAGE,
            audit_service=self._audit,
            module="ml_models",
        )
        clean_name = validate_code(model_name, "model_name")
        clean_type = require_non_empty_str(model_type, "model_type", min_len=2, max_len=64)
        clean_domain = require_non_empty_str(target_domain, "target_domain", min_len=2, max_len=64).upper()

        next_version = self._models.find_latest_version_number(clean_name) + 1
        artifact_file = f"{clean_name}_v{next_version}.joblib"
        artifact_path = self._safe_artifact_path(artifact_file)
        joblib.dump(model_object, artifact_path)

        if activate:
            self._models.deactivate_by_name(clean_name)

        from src.db.repositories.base import utc_now

        created = self._models.create(
            {
                "model_name": clean_name,
                "model_type": clean_type,
                "target_domain": clean_domain,
                "version": next_version,
                "trained_at": utc_now(),
                "training_date_range": training_date_range,
                "feature_names": list(feature_names),
                "metrics": metrics,
                "baseline_metrics": baseline_metrics,
                "beats_baseline": bool(beats_baseline),
                "artifact_path": str(artifact_path),
                "status": "ACTIVE" if activate else "REGISTERED",
                "is_active": bool(activate),
                "config": config,
                "metadata": metadata or {},
                "trained_by_id": verified.user_id,
                "trained_by_username": verified.username,
            }
        )
        public = to_public_model(created)
        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="register_ml_model_version",
            module="ml_models",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "model_name": clean_name,
                "version": next_version,
                "model_type": clean_type,
                "target_domain": clean_domain,
                "is_active": bool(activate),
            },
        )
        return public

    def list_models(
        self,
        actor: ActorContext | None,
        *,
        model_name: str | None = None,
        target_domain: str | None = None,
        is_active: bool | None = None,
    ) -> list[dict[str, Any]]:
        authorize(actor, Permission.MODELS_READ, audit_service=self._audit, module="ml_models")
        clean_name = validate_code(model_name, "model_name") if model_name else None
        clean_domain = target_domain.strip().upper() if target_domain else None
        docs = self._models.list_models(
            model_name=clean_name,
            target_domain=clean_domain,
            is_active=is_active,
        )
        return [to_public_model(doc) for doc in docs]

    def get_active_model(
        self,
        actor: ActorContext | None,
        target_domain: str,
    ) -> dict[str, Any] | None:
        authorize(actor, Permission.MODELS_READ, audit_service=self._audit, module="ml_models")
        doc = self._models.find_active_by_domain(target_domain.strip().upper())
        return to_public_model(doc) if doc is not None else None

    def activate_version(self, actor: ActorContext | None, model_id: str) -> dict[str, Any]:
        """Controlled replacement: deactivate prior active version for model_name and activate target."""
        obj_id = validate_object_id(model_id, "model_id")
        verified = authorize(
            actor,
            Permission.MODELS_MANAGE,
            audit_service=self._audit,
            module="ml_models",
            resource_id=str(obj_id),
        )
        target = self._models.find_by_id(obj_id)
        if target is None:
            raise NotFoundError("Model version not found.")

        self._models.deactivate_by_name(target["model_name"])
        updated = self._models.update_status(obj_id, is_active=True, status="ACTIVE")
        if updated is None:
            raise NotFoundError("Model version not found.")

        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="activate_ml_model_version",
            module="ml_models",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={"model_name": updated["model_name"], "version": updated["version"]},
        )
        return to_public_model(updated)

    def deactivate_version(self, actor: ActorContext | None, model_id: str) -> dict[str, Any]:
        obj_id = validate_object_id(model_id, "model_id")
        verified = authorize(
            actor,
            Permission.MODELS_MANAGE,
            audit_service=self._audit,
            module="ml_models",
            resource_id=str(obj_id),
        )
        updated = self._models.update_status(obj_id, is_active=False, status="RETIRED")
        if updated is None:
            raise NotFoundError("Model version not found.")

        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="deactivate_ml_model_version",
            module="ml_models",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={"model_name": updated["model_name"], "version": updated["version"]},
        )
        return to_public_model(updated)

    def load_artifact(self, model_doc: dict[str, Any]) -> Any:
        """Safely load persisted joblib artifact located inside configured artifacts directory."""
        root = self._artifacts_root()
        artifact_path = Path(model_doc["artifact_path"]).resolve()
        if root not in artifact_path.parents:
            raise ValidationError("Model artifact path is outside authorized directory.")
        if not artifact_path.exists():
            raise NotFoundError("Persisted model artifact file was not found on disk.")
        return joblib.load(artifact_path)
