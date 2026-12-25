"""Milk collection service with farmer linkage, validation, correction trail, and audit."""

from decimal import Decimal
import secrets
from typing import Any

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.core.idempotency import compute_request_fingerprint
from src.core.validators import (
    require_non_empty_str,
    validate_date_str,
    validate_fat_percent,
    validate_milk_type,
    validate_object_id,
    validate_optional_idempotency_key,
    validate_quantity_liters,
    validate_rate_per_liter,
    validate_shift,
    validate_snf_percent,
    validate_utc_datetime,
)
from src.db.connection import MongoDatabaseManager
from src.db.repositories.base import utc_now
from src.db.repositories.farmer_payment_repo import FarmerPaymentRepository
from src.db.repositories.farmer_repo import FarmerRepository
from src.db.repositories.feed_sale_repo import FeedSaleRepository
from src.db.repositories.milk_collection_repo import MilkCollectionRepository
from src.db.transactions import run_in_transaction
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditOutcome, AuditService
from src.services.milk_rate_service import MilkRateService, round_currency

_ALLOWED_COLLECTION_STATUSES = {"RECORDED", "CORRECTED", "VOIDED"}


def to_public_collection(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert raw milk collection document into clean dictionary."""
    return {
        "id": str(doc["_id"]),
        "collection_ref": doc["collection_ref"],
        "farmer_id": str(doc["farmer_id"]),
        "farmer_code": doc["farmer_code"],
        "farmer_name": doc["farmer_name"],
        "collection_datetime": doc["collection_datetime"],
        "collection_date": doc["collection_date"],
        "shift": doc["shift"],
        "milk_type": doc["milk_type"],
        "quantity_liters": doc["quantity_liters"],
        "fat_percent": doc["fat_percent"],
        "snf_percent": doc["snf_percent"],
        "rate_per_liter": doc["rate_per_liter"],
        "total_amount": doc["total_amount"],
        "rate_source": doc["rate_source"],
        "rate_config_code": doc.get("rate_config_code"),
        "operator_id": doc["operator_id"],
        "operator_username": doc["operator_username"],
        "status": doc["status"],
        "notes": doc.get("notes") or "",
        "correction_history": list(doc.get("correction_history", [])),
        "is_demo": bool(doc.get("is_demo", False)),
        "demo_batch_id": doc.get("demo_batch_id"),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
    }


def _generate_ref(prefix: str, date_str: str) -> str:
    compact_date = date_str.replace("-", "")
    suffix = secrets.token_hex(3).upper()
    return f"{prefix}-{compact_date}-{suffix}"


class MilkCollectionService:
    """Service-layer milk collection workflow, calculation, and correction."""

    def __init__(
        self,
        *,
        collection_repo: MilkCollectionRepository,
        farmer_repo: FarmerRepository,
        rate_service: MilkRateService,
        audit_service: AuditService,
        payment_repo: FarmerPaymentRepository | None = None,
        feed_sale_repo: FeedSaleRepository | None = None,
        db_manager: MongoDatabaseManager | None = None,
    ) -> None:
        self._collections = collection_repo
        self._farmers = farmer_repo
        self._rates = rate_service
        self._audit = audit_service
        self._payments = payment_repo
        self._feed_sales = feed_sale_repo
        self._db_manager = db_manager

    def record_collection(
        self,
        actor: ActorContext | None,
        *,
        farmer_id: str,
        milk_type: str,
        quantity_liters: Any,
        fat_percent: Any,
        snf_percent: Any,
        shift: str = "MORNING",
        collection_datetime: Any = None,
        manual_rate: Any = None,
        notes: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Validate, compute, and store a farmer-linked milk collection entry."""
        verified_actor = authorize(
            actor,
            Permission.MILK_COLLECTION_CREATE,
            audit_service=self._audit,
            module="milk_collections",
        )
        farmer_obj_id = validate_object_id(farmer_id, "farmer_id")
        farmer_doc = self._farmers.find_by_id(farmer_obj_id)
        if farmer_doc is None:
            raise NotFoundError("Referenced farmer does not exist.")
        if not farmer_doc.get("is_active", False):
            raise ValidationError(
                "Cannot record milk collection for an inactive farmer.",
                field="farmer_id",
            )

        clean_milk = validate_milk_type(milk_type)
        clean_shift = validate_shift(shift)
        clean_qty = validate_quantity_liters(quantity_liters)
        clean_fat = validate_fat_percent(fat_percent)
        clean_snf = validate_snf_percent(snf_percent)
        clean_dt = (
            validate_utc_datetime(collection_datetime, "collection_datetime")
            if collection_datetime is not None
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
                "milk_collections",
                {
                    "farmer_id": str(farmer_obj_id),
                    "milk_type": clean_milk,
                    "shift": clean_shift,
                    "quantity_liters": clean_qty,
                    "fat_percent": clean_fat,
                    "snf_percent": clean_snf,
                    "collection_datetime": clean_dt if collection_datetime is not None else None,
                    "manual_rate": str(manual_rate).strip() if manual_rate is not None and str(manual_rate).strip() else None,
                    "notes": clean_notes,
                },
            )
            existing = self._collections.find_by_idempotency_key(clean_idem)
            if existing is not None:
                if existing.get("request_fingerprint") == fingerprint:
                    return to_public_collection(existing)
                raise ConflictError("Idempotency key already used with different milk collection details.")

        rate, rate_source, rate_config_code = self._rates.resolve_applicable_rate(
            milk_type=clean_milk,
            fat_percent=clean_fat,
            snf_percent=clean_snf,
            manual_rate=manual_rate,
        )
        total_amount = self._rates.calculate_amount(clean_qty, rate)

        collection_ref = _generate_ref("MC", clean_date)
        doc_payload: dict[str, Any] = {
            "collection_ref": collection_ref,
            "farmer_id": farmer_obj_id,
            "farmer_code": farmer_doc["farmer_code"],
            "farmer_name": farmer_doc["full_name"],
            "collection_datetime": clean_dt,
            "collection_date": clean_date,
            "shift": clean_shift,
            "milk_type": clean_milk,
            "quantity_liters": float(clean_qty),
            "fat_percent": float(clean_fat),
            "snf_percent": float(clean_snf),
            "rate_per_liter": float(rate),
            "total_amount": float(total_amount),
            "rate_source": rate_source,
            "rate_config_code": rate_config_code,
            "operator_id": verified_actor.user_id,
            "operator_username": verified_actor.username,
            "status": "RECORDED",
            "notes": clean_notes,
        }
        if clean_idem is not None:
            doc_payload["idempotency_key"] = clean_idem
            doc_payload["request_fingerprint"] = fingerprint

        try:
            created = self._collections.create(doc_payload)
        except ConflictError:
            if clean_idem is not None:
                existing = self._collections.find_by_idempotency_key(clean_idem)
                if existing is not None and existing.get("request_fingerprint") == fingerprint:
                    return to_public_collection(existing)
            raise
        public = to_public_collection(created)
        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="record_milk_collection",
            module="milk_collections",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "collection_ref": collection_ref,
                "farmer_code": farmer_doc["farmer_code"],
                "milk_type": clean_milk,
                "quantity_liters": float(clean_qty),
                "rate_per_liter": float(rate),
                "total_amount": float(total_amount),
                "rate_source": rate_source,
            },
        )
        return public

    def get_collection(self, actor: ActorContext | None, collection_id: str) -> dict[str, Any]:
        """Fetch a single milk collection record."""
        obj_id = validate_object_id(collection_id, "collection_id")
        authorize(
            actor,
            Permission.MILK_COLLECTION_READ,
            audit_service=self._audit,
            module="milk_collections",
            resource_id=str(obj_id),
        )
        doc = self._collections.find_by_id(obj_id)
        if doc is None:
            raise NotFoundError("Milk collection record not found.")
        return to_public_collection(doc)

    def list_collections(
        self,
        actor: ActorContext | None,
        *,
        farmer_id: str | None = None,
        farmer_code: str | None = None,
        milk_type: str | None = None,
        shift: str | None = None,
        status: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
        query_text: str | None = None,
        limit: int = 200,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        """Search and filter milk collection records."""
        authorize(
            actor,
            Permission.MILK_COLLECTION_READ,
            audit_service=self._audit,
            module="milk_collections",
        )
        farmer_obj_id = validate_object_id(farmer_id, "farmer_id") if farmer_id else None
        clean_milk = validate_milk_type(milk_type) if milk_type else None
        clean_shift = validate_shift(shift) if shift else None
        clean_status = None
        if status:
            clean_status = require_non_empty_str(status, "status").upper()
            if clean_status not in _ALLOWED_COLLECTION_STATUSES:
                raise ValidationError("Invalid collection status filter.", field="status")
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")

        docs = self._collections.search(
            farmer_id=farmer_obj_id,
            farmer_code=farmer_code,
            milk_type=clean_milk,
            shift=clean_shift,
            status=clean_status,
            start_date=clean_start,
            end_date=clean_end,
            query_text=query_text,
            limit=max(1, min(int(limit), 500)),
            skip=max(0, int(skip)),
        )
        return [to_public_collection(doc) for doc in docs]

    def get_summary(
        self,
        actor: ActorContext | None,
        *,
        milk_type: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
    ) -> dict[str, Any]:
        """Exact non-voided milk collection totals via MongoDB aggregation."""
        authorize(
            actor,
            Permission.MILK_COLLECTION_READ,
            audit_service=self._audit,
            module="milk_collections",
        )
        clean_milk = validate_milk_type(milk_type) if milk_type else None
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")
        agg = self._collections.aggregate_grouped(
            group_id=None,
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
            include_voided_count=True,
        )
        row = agg["rows"][0] if agg["rows"] else None
        if row is None:
            return {"entries": 0, "voided_count": int(agg.get("voided_count", 0)), "total_liters": 0.0, "total_amount": 0.0}
        return {
            "entries": int(row["entries"]),
            "voided_count": int(agg.get("voided_count", 0)),
            "total_liters": float(round_currency(Decimal(str(row["total_liters"])))),
            "total_amount": float(round_currency(Decimal(str(row["total_amount"])))),
        }

    def list_collections_paginated(
        self,
        actor: ActorContext | None,
        *,
        farmer_id: str | None = None,
        farmer_code: str | None = None,
        milk_type: str | None = None,
        shift: str | None = None,
        status: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
        query_text: str | None = None,
        limit: int = 200,
        skip: int = 0,
    ) -> dict[str, Any]:
        """Paginated milk collection listing with exact total_count metadata (DEC-07)."""
        bounded_limit = max(1, min(int(limit), 500))
        bounded_skip = max(0, int(skip))
        items = self.list_collections(
            actor,
            farmer_id=farmer_id,
            farmer_code=farmer_code,
            milk_type=milk_type,
            shift=shift,
            status=status,
            start_date=start_date,
            end_date=end_date,
            query_text=query_text,
            limit=bounded_limit,
            skip=bounded_skip,
        )
        farmer_obj_id = validate_object_id(farmer_id, "farmer_id") if farmer_id else None
        clean_milk = validate_milk_type(milk_type) if milk_type else None
        clean_shift = validate_shift(shift) if shift else None
        clean_status = require_non_empty_str(status, "status").upper() if status else None
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        total = self._collections.count(
            farmer_id=farmer_obj_id,
            farmer_code=farmer_code,
            milk_type=clean_milk,
            shift=clean_shift,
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

    def correct_collection(
        self,
        actor: ActorContext | None,
        collection_id: str,
        *,
        reason: str,
        milk_type: str | None = None,
        quantity_liters: Any = None,
        fat_percent: Any = None,
        snf_percent: Any = None,
        shift: str | None = None,
        manual_rate: Any = None,
        use_active_rate: bool = False,
        void_record: bool = False,
    ) -> dict[str, Any]:
        """Correct or void an existing milk collection record with full history & audit."""
        obj_id = validate_object_id(collection_id, "collection_id")
        verified_actor = authorize(
            actor,
            Permission.MILK_COLLECTION_CORRECT,
            audit_service=self._audit,
            module="milk_collections",
            resource_id=str(obj_id),
        )
        clean_reason = require_non_empty_str(reason, "reason", min_len=5, max_len=300)

        existing = self._collections.find_by_id(obj_id)
        if existing is None:
            raise NotFoundError("Milk collection record not found.")
        if existing.get("status") == "VOIDED":
            raise ValidationError("Voided milk collection records cannot be modified.")

        new_milk = validate_milk_type(milk_type) if milk_type is not None else existing["milk_type"]
        new_shift = validate_shift(shift) if shift is not None else existing["shift"]
        new_qty = (
            validate_quantity_liters(quantity_liters)
            if quantity_liters is not None
            else Decimal(str(existing["quantity_liters"]))
        )
        new_fat = (
            validate_fat_percent(fat_percent)
            if fat_percent is not None
            else Decimal(str(existing["fat_percent"]))
        )
        new_snf = (
            validate_snf_percent(snf_percent)
            if snf_percent is not None
            else Decimal(str(existing["snf_percent"]))
        )

        if manual_rate is not None and str(manual_rate).strip() != "":
            new_rate = validate_rate_per_liter(manual_rate)
            new_rate_source = "MANUAL"
            new_rate_code = None
        elif use_active_rate:
            new_rate, new_rate_source, new_rate_code = self._rates.resolve_applicable_rate(
                milk_type=new_milk,
                fat_percent=new_fat,
                snf_percent=new_snf,
                manual_rate=None,
            )
        else:
            new_rate = Decimal(str(existing["rate_per_liter"]))
            new_rate_source = existing["rate_source"]
            new_rate_code = existing.get("rate_config_code")

        new_amount = self._rates.calculate_amount(new_qty, new_rate)
        new_status = "VOIDED" if void_record else "CORRECTED"
        old_amount = round_currency(Decimal(str(existing["total_amount"])))
        effective_new_amount = Decimal("0.00") if void_record else round_currency(new_amount)

        def _execute_correction(session: Any) -> dict[str, Any]:
            current = self._collections.find_by_id(obj_id, session=session)
            if current is None:
                raise NotFoundError("Milk collection record not found.")
            if current.get("status") == "VOIDED":
                raise ValidationError("Voided milk collection records cannot be modified.")

            curr_old_amt = round_currency(Decimal(str(current["total_amount"])))
            # DEC-04 (BUG-03): block void/downward correction if settled payouts would leave net payable < 0
            if effective_new_amount < curr_old_amt and self._payments is not None:
                farmer_oid = current["farmer_id"]
                if session is not None:
                    self._farmers.touch_balance_lock(farmer_oid, session=session)
                gross_milk = round_currency(Decimal(str(self._collections.sum_by_farmer(farmer_oid, session=session))))
                feed_dues = (
                    round_currency(Decimal(str(self._feed_sales.sum_credit_due_by_farmer(farmer_oid, session=session))))
                    if self._feed_sales is not None
                    else Decimal("0.00")
                )
                total_paid = round_currency(Decimal(str(self._payments.sum_paid_by_farmer(farmer_oid, session=session))))
                projected_net = round_currency(gross_milk - curr_old_amt + effective_new_amount - feed_dues - total_paid)
                if projected_net < Decimal("0.00"):
                    raise ConflictError(
                        f"Cannot {'void' if void_record else 'reduce'} this milk collection because "
                        f"the farmer's net payable balance would become negative (₹{projected_net}). "
                        "Reverse or adjust the recorded farmer payment first."
                    )

            prior_snapshot = {
                "milk_type": current["milk_type"],
                "shift": current["shift"],
                "quantity_liters": current["quantity_liters"],
                "fat_percent": current["fat_percent"],
                "snf_percent": current["snf_percent"],
                "rate_per_liter": current["rate_per_liter"],
                "total_amount": current["total_amount"],
                "status": current["status"],
                "reason": clean_reason,
                "corrected_by_id": verified_actor.user_id,
                "corrected_by_username": verified_actor.username,
                "corrected_at": utc_now(),
            }
            history = list(current.get("correction_history", []))
            history.append(prior_snapshot)

            updated_doc = self._collections.update_fields(
                obj_id,
                {
                    "milk_type": new_milk,
                    "shift": new_shift,
                    "quantity_liters": float(new_qty),
                    "fat_percent": float(new_fat),
                    "snf_percent": float(new_snf),
                    "rate_per_liter": float(new_rate),
                    "total_amount": float(new_amount),
                    "rate_source": new_rate_source,
                    "rate_config_code": new_rate_code,
                    "status": new_status,
                    "correction_history": history,
                },
                session=session,
            )
            if updated_doc is None:
                raise NotFoundError("Milk collection record not found.")
            return updated_doc

        try:
            updated = run_in_transaction(self._db_manager, _execute_correction)
        except ConflictError:
            self._audit.safe_log_event(
                actor_id=verified_actor.user_id,
                actor_username=verified_actor.username,
                actor_role=verified_actor.role.value,
                action="void_milk_collection" if void_record else "correct_milk_collection",
                module="milk_collections",
                resource_id=str(obj_id),
                outcome=AuditOutcome.FAILURE,
                metadata={
                    "collection_ref": existing["collection_ref"],
                    "reason": "post_payout_negative_balance_blocked",
                    "old_amount": float(old_amount),
                    "new_amount": float(effective_new_amount),
                },
            )
            raise

        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="void_milk_collection" if void_record else "correct_milk_collection",
            module="milk_collections",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "collection_ref": existing["collection_ref"],
                "reason": clean_reason,
                "old_amount": existing["total_amount"],
                "new_amount": float(new_amount),
                "new_status": new_status,
            },
        )
        return to_public_collection(updated)
