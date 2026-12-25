"""Milk sales service kept distinct from collection and inventory assumptions."""

from decimal import Decimal
import secrets
from typing import Any

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.core.idempotency import compute_request_fingerprint
from src.core.validators import (
    require_non_empty_str,
    validate_buyer_type,
    validate_date_str,
    validate_milk_type,
    validate_object_id,
    validate_optional_contact_number,
    validate_optional_idempotency_key,
    validate_quantity_liters,
    validate_rate_per_liter,
    validate_utc_datetime,
)
from src.db.repositories.base import utc_now
from src.db.repositories.milk_sale_repo import MilkSaleRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditOutcome, AuditService
from src.services.milk_rate_service import round_currency

_UNSET = object()
_ALLOWED_SALE_STATUSES = {"RECORDED", "CORRECTED", "CANCELLED"}


def to_public_sale(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert raw milk sale document into clean application dict."""
    return {
        "id": str(doc["_id"]),
        "sale_ref": doc["sale_ref"],
        "sale_datetime": doc["sale_datetime"],
        "sale_date": doc["sale_date"],
        "milk_type": doc["milk_type"],
        "quantity_liters": doc["quantity_liters"],
        "sale_rate_per_liter": doc["sale_rate_per_liter"],
        "total_amount": doc["total_amount"],
        "buyer_name": doc["buyer_name"],
        "buyer_type": doc["buyer_type"],
        "buyer_contact": doc.get("buyer_contact"),
        "status": doc["status"],
        "recorded_by_id": doc["recorded_by_id"],
        "recorded_by_username": doc["recorded_by_username"],
        "notes": doc.get("notes") or "",
        "correction_history": list(doc.get("correction_history", [])),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
    }


class MilkSaleService:
    """Service-layer milk sales entry, listing, and correction with audit trail."""

    def __init__(
        self,
        *,
        sale_repo: MilkSaleRepository,
        audit_service: AuditService,
    ) -> None:
        self._sales = sale_repo
        self._audit = audit_service

    def record_sale(
        self,
        actor: ActorContext | None,
        *,
        milk_type: str,
        quantity_liters: Any,
        sale_rate_per_liter: Any,
        buyer_name: str,
        buyer_type: str = "RETAIL",
        buyer_contact: str | None = None,
        sale_datetime: Any = None,
        notes: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Validate, compute, and store a milk sale transaction."""
        verified_actor = authorize(
            actor,
            Permission.MILK_SALES_CREATE,
            audit_service=self._audit,
            module="milk_sales",
        )
        clean_milk = validate_milk_type(milk_type)
        clean_qty = validate_quantity_liters(quantity_liters)
        clean_rate = validate_rate_per_liter(sale_rate_per_liter)
        clean_buyer = require_non_empty_str(buyer_name, "buyer_name", min_len=2, max_len=120)
        clean_buyer_type = validate_buyer_type(buyer_type)
        clean_contact = validate_optional_contact_number(buyer_contact)
        clean_dt = (
            validate_utc_datetime(sale_datetime, "sale_datetime")
            if sale_datetime is not None
            else utc_now()
        )
        clean_date = clean_dt.date().isoformat()
        clean_notes = (
            require_non_empty_str(notes, "notes", min_len=1, max_len=300)
            if isinstance(notes, str) and notes.strip()
            else ""
        )
        clean_idem = validate_optional_idempotency_key(idempotency_key)
        fingerprint: str | None = None
        if clean_idem is not None:
            fingerprint = compute_request_fingerprint(
                "milk_sales",
                {
                    "milk_type": clean_milk,
                    "quantity_liters": clean_qty,
                    "sale_rate_per_liter": clean_rate,
                    "buyer_name": clean_buyer,
                    "buyer_type": clean_buyer_type,
                    "buyer_contact": clean_contact,
                    "sale_datetime": clean_dt if sale_datetime is not None else None,
                    "notes": clean_notes,
                },
            )
            existing = self._sales.find_by_idempotency_key(clean_idem)
            if existing is not None:
                if existing.get("request_fingerprint") == fingerprint:
                    return to_public_sale(existing)
                raise ConflictError("Idempotency key already used with different milk sale details.")

        total_amount = round_currency(clean_qty * clean_rate)
        sale_ref = f"MS-{clean_date.replace('-', '')}-{secrets.token_hex(3).upper()}"

        doc_payload: dict[str, Any] = {
            "sale_ref": sale_ref,
            "sale_datetime": clean_dt,
            "sale_date": clean_date,
            "milk_type": clean_milk,
            "quantity_liters": float(clean_qty),
            "sale_rate_per_liter": float(clean_rate),
            "total_amount": float(total_amount),
            "buyer_name": clean_buyer,
            "buyer_type": clean_buyer_type,
            "buyer_contact": clean_contact,
            "status": "RECORDED",
            "recorded_by_id": verified_actor.user_id,
            "recorded_by_username": verified_actor.username,
            "notes": clean_notes,
        }
        if clean_idem is not None:
            doc_payload["idempotency_key"] = clean_idem
            doc_payload["request_fingerprint"] = fingerprint

        try:
            created = self._sales.create(doc_payload)
        except ConflictError:
            if clean_idem is not None:
                existing = self._sales.find_by_idempotency_key(clean_idem)
                if existing is not None and existing.get("request_fingerprint") == fingerprint:
                    return to_public_sale(existing)
            raise
        public = to_public_sale(created)
        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="record_milk_sale",
            module="milk_sales",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "sale_ref": sale_ref,
                "milk_type": clean_milk,
                "quantity_liters": float(clean_qty),
                "sale_rate_per_liter": float(clean_rate),
                "total_amount": float(total_amount),
                "buyer_type": clean_buyer_type,
            },
        )
        return public

    def get_sale(self, actor: ActorContext | None, sale_id: str) -> dict[str, Any]:
        """Fetch a single milk sale record."""
        obj_id = validate_object_id(sale_id, "sale_id")
        authorize(
            actor,
            Permission.MILK_SALES_READ,
            audit_service=self._audit,
            module="milk_sales",
            resource_id=str(obj_id),
        )
        doc = self._sales.find_by_id(obj_id)
        if doc is None:
            raise NotFoundError("Milk sale record not found.")
        return to_public_sale(doc)

    def get_summary(
        self,
        actor: ActorContext | None,
        *,
        milk_type: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
    ) -> dict[str, Any]:
        """Exact non-cancelled milk sales revenue and volume via MongoDB aggregation."""
        authorize(
            actor,
            Permission.MILK_SALES_READ,
            audit_service=self._audit,
            module="milk_sales",
        )
        clean_milk = validate_milk_type(milk_type) if milk_type else None
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")
        agg = self._sales.aggregate_grouped(
            group_id=None,
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
            include_cancelled_count=True,
        )
        row = agg["rows"][0] if agg["rows"] else None
        if row is None:
            return {"entries": 0, "cancelled_count": int(agg.get("cancelled_count", 0)), "total_liters": 0.0, "total_amount": 0.0}
        return {
            "entries": int(row["entries"]),
            "cancelled_count": int(agg.get("cancelled_count", 0)),
            "total_liters": float(round_currency(Decimal(str(row["total_liters"])))),
            "total_amount": float(round_currency(Decimal(str(row["total_amount"])))),
        }

    def list_sales_paginated(
        self,
        actor: ActorContext | None,
        *,
        milk_type: str | None = None,
        buyer_type: str | None = None,
        status: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
        query_text: str | None = None,
        limit: int = 200,
        skip: int = 0,
    ) -> dict[str, Any]:
        """Paginated milk sales listing with exact total_count metadata (DEC-07)."""
        bounded_limit = max(1, min(int(limit), 500))
        bounded_skip = max(0, int(skip))
        items = self.list_sales(
            actor,
            milk_type=milk_type,
            buyer_type=buyer_type,
            status=status,
            start_date=start_date,
            end_date=end_date,
            query_text=query_text,
            limit=bounded_limit,
            skip=bounded_skip,
        )
        clean_milk = validate_milk_type(milk_type) if milk_type else None
        clean_buyer_type = validate_buyer_type(buyer_type) if buyer_type else None
        clean_status = require_non_empty_str(status, "status").upper() if status else None
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        total = self._sales.count(
            milk_type=clean_milk,
            buyer_type=clean_buyer_type,
            status=clean_status,
            start_date=clean_start,
            end_date=clean_end,
            query_text=query_text,
        )
        return {
            "items": items,
            "total_count": total,
            "skip": bounded_skip,
            "limit": bounded_limit,
            "has_more": (bounded_skip + len(items)) < total,
        }

    def list_sales(
        self,
        actor: ActorContext | None,
        *,
        milk_type: str | None = None,
        buyer_type: str | None = None,
        status: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
        query_text: str | None = None,
        limit: int = 200,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        """Search and filter milk sale transactions."""
        authorize(actor, Permission.MILK_SALES_READ, audit_service=self._audit, module="milk_sales")
        clean_milk = validate_milk_type(milk_type) if milk_type else None
        clean_buyer_type = validate_buyer_type(buyer_type) if buyer_type else None
        clean_status = None
        if status:
            clean_status = require_non_empty_str(status, "status").upper()
            if clean_status not in _ALLOWED_SALE_STATUSES:
                raise ValidationError("Invalid sale status filter.", field="status")
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")

        docs = self._sales.search(
            milk_type=clean_milk,
            buyer_type=clean_buyer_type,
            status=clean_status,
            start_date=clean_start,
            end_date=clean_end,
            query_text=query_text,
            limit=max(1, min(int(limit), 500)),
            skip=max(0, int(skip)),
        )
        return [to_public_sale(doc) for doc in docs]

    def correct_sale(
        self,
        actor: ActorContext | None,
        sale_id: str,
        *,
        reason: str,
        milk_type: str | None = None,
        quantity_liters: Any = None,
        sale_rate_per_liter: Any = None,
        buyer_name: str | None = None,
        buyer_type: str | None = None,
        buyer_contact: Any = _UNSET,
        cancel_sale: bool = False,
    ) -> dict[str, Any]:
        """Correct or cancel an eligible milk sale record with full audit trail."""
        obj_id = validate_object_id(sale_id, "sale_id")
        verified_actor = authorize(
            actor,
            Permission.MILK_SALES_CORRECT,
            audit_service=self._audit,
            module="milk_sales",
            resource_id=str(obj_id),
        )
        clean_reason = require_non_empty_str(reason, "reason", min_len=5, max_len=300)

        existing = self._sales.find_by_id(obj_id)
        if existing is None:
            raise NotFoundError("Milk sale record not found.")
        if existing.get("status") == "CANCELLED":
            raise ValidationError("Cancelled milk sale records cannot be modified.")

        new_milk = validate_milk_type(milk_type) if milk_type is not None else existing["milk_type"]
        new_qty = (
            validate_quantity_liters(quantity_liters)
            if quantity_liters is not None
            else Decimal(str(existing["quantity_liters"]))
        )
        new_rate = (
            validate_rate_per_liter(sale_rate_per_liter)
            if sale_rate_per_liter is not None
            else Decimal(str(existing["sale_rate_per_liter"]))
        )
        new_buyer = (
            require_non_empty_str(buyer_name, "buyer_name", min_len=2, max_len=120)
            if buyer_name is not None
            else existing["buyer_name"]
        )
        new_buyer_type = (
            validate_buyer_type(buyer_type) if buyer_type is not None else existing["buyer_type"]
        )
        new_contact = (
            validate_optional_contact_number(buyer_contact)
            if buyer_contact is not _UNSET
            else existing.get("buyer_contact")
        )
        new_amount = round_currency(new_qty * new_rate)
        new_status = "CANCELLED" if cancel_sale else "CORRECTED"

        prior_snapshot = {
            "milk_type": existing["milk_type"],
            "quantity_liters": existing["quantity_liters"],
            "sale_rate_per_liter": existing["sale_rate_per_liter"],
            "total_amount": existing["total_amount"],
            "buyer_name": existing["buyer_name"],
            "buyer_type": existing["buyer_type"],
            "status": existing["status"],
            "reason": clean_reason,
            "corrected_by_id": verified_actor.user_id,
            "corrected_by_username": verified_actor.username,
            "corrected_at": utc_now(),
        }
        history = list(existing.get("correction_history", []))
        history.append(prior_snapshot)

        updated = self._sales.update_fields(
            obj_id,
            {
                "milk_type": new_milk,
                "quantity_liters": float(new_qty),
                "sale_rate_per_liter": float(new_rate),
                "total_amount": float(new_amount),
                "buyer_name": new_buyer,
                "buyer_type": new_buyer_type,
                "buyer_contact": new_contact,
                "status": new_status,
                "correction_history": history,
            },
        )
        if updated is None:
            raise NotFoundError("Milk sale record not found.")

        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="cancel_milk_sale" if cancel_sale else "correct_milk_sale",
            module="milk_sales",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "sale_ref": existing["sale_ref"],
                "reason": clean_reason,
                "old_amount": existing["total_amount"],
                "new_amount": float(new_amount),
                "new_status": new_status,
            },
        )
        return to_public_sale(updated)
