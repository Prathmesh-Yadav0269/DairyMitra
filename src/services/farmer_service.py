"""Farmer management service with service-layer RBAC and audit logging."""

from typing import Any

from src.core.exceptions import ConflictError, NotFoundError
from src.core.validators import (
    require_non_empty_str,
    validate_bool,
    validate_contact_number,
    validate_farmer_code,
    validate_milk_type,
    validate_object_id,
    validate_utc_datetime,
)
from src.db.repositories.base import utc_now
from src.db.repositories.farmer_repo import FarmerRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditOutcome, AuditService

_UNSET = object()


def to_public_farmer(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert raw MongoDB farmer document into a clean application dictionary."""
    return {
        "id": str(doc["_id"]),
        "farmer_code": doc["farmer_code"],
        "full_name": doc["full_name"],
        "contact_number": doc["contact_number"],
        "village": doc["village"],
        "address": doc["address"],
        "registration_date": doc["registration_date"],
        "milk_types_supplied": list(doc.get("milk_types_supplied", [])),
        "notes": doc.get("notes") or "",
        "is_active": bool(doc.get("is_active", False)),
        "is_demo": bool(doc.get("is_demo", False)),
        "demo_batch_id": doc.get("demo_batch_id"),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
    }


def _validate_milk_types_list(milk_types: list[str] | tuple[str, ...] | None) -> list[str]:
    if not milk_types:
        return []
    seen: list[str] = []
    for item in milk_types:
        normalized = validate_milk_type(item)
        if normalized not in seen:
            seen.append(normalized)
    return seen


class FarmerService:
    """Service-layer farmer registration, profile management, search, and activation."""

    def __init__(
        self,
        *,
        farmer_repo: FarmerRepository,
        audit_service: AuditService,
    ) -> None:
        self._farmers = farmer_repo
        self._audit = audit_service

    def register_farmer(
        self,
        actor: ActorContext | None,
        *,
        farmer_code: str,
        full_name: str,
        contact_number: str,
        village: str,
        address: str,
        registration_date: Any = None,
        milk_types_supplied: list[str] | tuple[str, ...] | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Register a new farmer account with duplicate prevention and audit trail."""
        verified_actor = authorize(
            actor,
            Permission.FARMERS_CREATE,
            audit_service=self._audit,
            module="farmers",
        )

        clean_code = validate_farmer_code(farmer_code)
        clean_name = require_non_empty_str(full_name, "full_name", min_len=2, max_len=120)
        clean_contact = validate_contact_number(contact_number)
        clean_village = require_non_empty_str(village, "village", min_len=2, max_len=100)
        clean_address = require_non_empty_str(address, "address", min_len=2, max_len=250)
        clean_reg_dt = (
            validate_utc_datetime(registration_date, "registration_date")
            if registration_date is not None
            else utc_now()
        )
        clean_milk_types = _validate_milk_types_list(milk_types_supplied)
        clean_notes = (
            require_non_empty_str(notes, "notes", min_len=1, max_len=300)
            if isinstance(notes, str) and notes.strip()
            else ""
        )

        if self._farmers.find_by_code(clean_code) is not None:
            raise ConflictError(f"Farmer ID '{clean_code}' is already registered.")

        created = self._farmers.create(
            {
                "farmer_code": clean_code,
                "full_name": clean_name,
                "contact_number": clean_contact,
                "village": clean_village,
                "address": clean_address,
                "registration_date": clean_reg_dt,
                "milk_types_supplied": clean_milk_types,
                "notes": clean_notes,
                "is_active": True,
                "created_by": verified_actor.user_id,
                "updated_by": verified_actor.user_id,
            }
        )
        public = to_public_farmer(created)
        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="register_farmer",
            module="farmers",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={"farmer_code": clean_code, "village": clean_village},
        )
        return public

    def get_farmer(self, actor: ActorContext | None, farmer_id: str) -> dict[str, Any]:
        """Fetch farmer profile by ObjectId string."""
        obj_id = validate_object_id(farmer_id, "farmer_id")
        authorize(
            actor,
            Permission.FARMERS_READ,
            audit_service=self._audit,
            module="farmers",
            resource_id=str(obj_id),
        )
        doc = self._farmers.find_by_id(obj_id)
        if doc is None:
            raise NotFoundError("Farmer record not found.")
        return to_public_farmer(doc)

    def get_farmer_by_code(self, actor: ActorContext | None, farmer_code: str) -> dict[str, Any]:
        """Fetch farmer profile by cooperative Farmer ID."""
        clean_code = validate_farmer_code(farmer_code)
        authorize(
            actor,
            Permission.FARMERS_READ,
            audit_service=self._audit,
            module="farmers",
        )
        doc = self._farmers.find_by_code(clean_code)
        if doc is None:
            raise NotFoundError("Farmer record not found.")
        return to_public_farmer(doc)

    def search_farmers(
        self,
        actor: ActorContext | None,
        *,
        query_text: str | None = None,
        village: str | None = None,
        is_active: bool | None = None,
        milk_type: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        """Search and filter farmer records."""
        authorize(actor, Permission.FARMERS_READ, audit_service=self._audit, module="farmers")
        clean_active = validate_bool(is_active, "is_active") if is_active is not None else None
        clean_milk = validate_milk_type(milk_type) if milk_type else None
        bounded_limit = max(1, min(int(limit), 200))
        bounded_skip = max(0, int(skip))
        docs = self._farmers.search(
            query_text=query_text,
            village=village,
            is_active=clean_active,
            milk_type=clean_milk,
            limit=bounded_limit,
            skip=bounded_skip,
        )
        return [to_public_farmer(doc) for doc in docs]

    def count_farmers(
        self,
        actor: ActorContext | None,
        *,
        query_text: str | None = None,
        village: str | None = None,
        is_active: bool | None = None,
        milk_type: str | None = None,
    ) -> int:
        """Exact count of matching farmers without pagination cap (DEC-07)."""
        authorize(actor, Permission.FARMERS_READ, audit_service=self._audit, module="farmers")
        clean_active = validate_bool(is_active, "is_active") if is_active is not None else None
        clean_milk = validate_milk_type(milk_type) if milk_type else None
        return self._farmers.count(
            query_text=query_text,
            village=village,
            is_active=clean_active,
            milk_type=clean_milk,
        )

    def search_farmers_paginated(
        self,
        actor: ActorContext | None,
        *,
        query_text: str | None = None,
        village: str | None = None,
        is_active: bool | None = None,
        milk_type: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> dict[str, Any]:
        """Paginated farmer search with exact total_count metadata (DEC-07)."""
        bounded_limit = max(1, min(int(limit), 200))
        bounded_skip = max(0, int(skip))
        items = self.search_farmers(
            actor,
            query_text=query_text,
            village=village,
            is_active=is_active,
            milk_type=milk_type,
            limit=bounded_limit,
            skip=bounded_skip,
        )
        total = self.count_farmers(
            actor,
            query_text=query_text,
            village=village,
            is_active=is_active,
            milk_type=milk_type,
        )
        return {
            "items": items,
            "total_count": total,
            "skip": bounded_skip,
            "limit": bounded_limit,
            "has_more": (bounded_skip + len(items)) < total,
        }

    def update_farmer(
        self,
        actor: ActorContext | None,
        farmer_id: str,
        *,
        full_name: str | None = None,
        contact_number: str | None = None,
        village: str | None = None,
        address: str | None = None,
        milk_types_supplied: Any = _UNSET,
        notes: Any = _UNSET,
    ) -> dict[str, Any]:
        """Update editable farmer profile fields."""
        obj_id = validate_object_id(farmer_id, "farmer_id")
        verified_actor = authorize(
            actor,
            Permission.FARMERS_UPDATE,
            audit_service=self._audit,
            module="farmers",
            resource_id=str(obj_id),
        )

        existing = self._farmers.find_by_id(obj_id)
        if existing is None:
            raise NotFoundError("Farmer record not found.")

        updates: dict[str, Any] = {}
        if full_name is not None:
            updates["full_name"] = require_non_empty_str(full_name, "full_name", min_len=2, max_len=120)
        if contact_number is not None:
            updates["contact_number"] = validate_contact_number(contact_number)
        if village is not None:
            updates["village"] = require_non_empty_str(village, "village", min_len=2, max_len=100)
        if address is not None:
            updates["address"] = require_non_empty_str(address, "address", min_len=2, max_len=250)
        if milk_types_supplied is not _UNSET:
            updates["milk_types_supplied"] = _validate_milk_types_list(milk_types_supplied)
        if notes is not _UNSET:
            updates["notes"] = (
                require_non_empty_str(notes, "notes", min_len=1, max_len=300)
                if isinstance(notes, str) and notes.strip()
                else ""
            )

        if not updates:
            return to_public_farmer(existing)

        updates["updated_by"] = verified_actor.user_id
        updated = self._farmers.update_fields(obj_id, updates)
        if updated is None:
            raise NotFoundError("Farmer record not found.")

        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="update_farmer",
            module="farmers",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "farmer_code": updated["farmer_code"],
                "updated_fields": sorted(k for k in updates if k != "updated_by"),
            },
        )
        return to_public_farmer(updated)

    def set_farmer_active_status(
        self,
        actor: ActorContext | None,
        farmer_id: str,
        is_active: bool,
    ) -> dict[str, Any]:
        """Activate or deactivate a farmer while preserving all historical records."""
        obj_id = validate_object_id(farmer_id, "farmer_id")
        verified_actor = authorize(
            actor,
            Permission.FARMERS_STATUS_UPDATE,
            audit_service=self._audit,
            module="farmers",
            resource_id=str(obj_id),
        )
        clean_active = validate_bool(is_active, "is_active")

        existing = self._farmers.find_by_id(obj_id)
        if existing is None:
            raise NotFoundError("Farmer record not found.")

        updated = self._farmers.update_fields(
            obj_id,
            {"is_active": clean_active, "updated_by": verified_actor.user_id},
        )
        if updated is None:
            raise NotFoundError("Farmer record not found.")

        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="activate_farmer" if clean_active else "deactivate_farmer",
            module="farmers",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={"farmer_code": updated["farmer_code"], "is_active": clean_active},
        )
        return to_public_farmer(updated)
