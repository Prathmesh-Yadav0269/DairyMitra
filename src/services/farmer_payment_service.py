"""Farmer Payments & Dues service integrated with real milk collections & feed credits."""

from decimal import Decimal
import secrets
from typing import Any

from bson import ObjectId

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.core.validators import (
    require_non_empty_str,
    validate_date_str,
    validate_object_id,
    validate_optional_idempotency_key,
    validate_payment_method,
    validate_positive_amount,
    validate_utc_datetime,
)
from src.db.repositories.base import utc_now
from src.db.repositories.farmer_payment_repo import FarmerPaymentRepository
from src.db.repositories.farmer_repo import FarmerRepository
from src.db.repositories.feed_sale_repo import FeedSaleRepository
from src.db.repositories.milk_collection_repo import MilkCollectionRepository
from src.domain.money import (
    add_money,
    format_money_str,
    from_decimal128,
    subtract_money,
    sum_money,
    to_decimal128,
)
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditOutcome, AuditService
from src.services.finance_service import FinanceService, payment_method_to_account_type

_ALLOWED_PAYMENT_STATUSES = {"RECORDED", "CORRECTED", "CANCELLED"}


def to_public_payment(doc: dict[str, Any]) -> dict[str, Any]:
    history = [
        {
            **h,
            "amount": from_decimal128(h["amount"], field_name="amount"),
            "outstanding_after": from_decimal128(h["outstanding_after"], field_name="outstanding_after"),
        }
        for h in doc.get("correction_history", [])
    ]
    return {
        "id": str(doc["_id"]),
        "payment_ref": doc["payment_ref"],
        "farmer_id": str(doc["farmer_id"]),
        "farmer_code": doc["farmer_code"],
        "farmer_name": doc["farmer_name"],
        "amount": from_decimal128(doc["amount"], field_name="amount"),
        "outstanding_before": from_decimal128(doc["outstanding_before"], field_name="outstanding_before"),
        "outstanding_after": from_decimal128(doc["outstanding_after"], field_name="outstanding_after"),
        "payment_scope": doc["payment_scope"],
        "payment_method": doc["payment_method"],
        "payment_datetime": doc["payment_datetime"],
        "payment_date": doc["payment_date"],
        "external_reference": doc.get("external_reference"),
        "status": doc["status"],
        "recorded_by_username": doc["recorded_by_username"],
        "notes": doc.get("notes") or "",
        "correction_history": history,
    }


class FarmerPaymentService:
    """Computes real farmer balances and processes partial/full settlements."""

    def __init__(
        self,
        *,
        payment_repo: FarmerPaymentRepository,
        farmer_repo: FarmerRepository,
        collection_repo: MilkCollectionRepository,
        feed_sale_repo: FeedSaleRepository,
        finance_service: FinanceService,
        audit_service: AuditService,
    ) -> None:
        self._payments = payment_repo
        self._farmers = farmer_repo
        self._collections = collection_repo
        self._feed_sales = feed_sale_repo
        self._finance = finance_service
        self._audit = audit_service

    def _compute_balance_for_doc(self, farmer_doc: dict[str, Any]) -> dict[str, Any]:
        farmer_oid: ObjectId = farmer_doc["_id"]

        collections = self._collections.search(farmer_id=farmer_oid, limit=5000)
        gross_milk = sum_money(
            (from_decimal128(c["total_amount"], field_name="total_amount") for c in collections if c.get("status") != "VOIDED"),
            field_name="gross_milk_earnings",
        )

        feed_sales = self._feed_sales.search(farmer_id=farmer_oid, limit=5000)
        feed_credit_dues = sum_money(
            (from_decimal128(s["balance_due"], field_name="balance_due") for s in feed_sales if s.get("status") != "CANCELLED"),
            field_name="feed_credit_dues",
        )

        payments = self._payments.search(farmer_id=farmer_oid, limit=5000)
        total_paid = sum_money(
            (from_decimal128(p["amount"], field_name="amount") for p in payments if p.get("status") != "CANCELLED"),
            field_name="total_payments_made",
        )

        net_payable = subtract_money(subtract_money(gross_milk, feed_credit_dues), total_paid)
        return {
            "farmer_id": str(farmer_oid),
            "farmer_code": farmer_doc["farmer_code"],
            "farmer_name": farmer_doc["full_name"],
            "is_active": bool(farmer_doc.get("is_active", False)),
            "gross_milk_earnings": gross_milk,
            "feed_credit_dues": feed_credit_dues,
            "total_payments_made": total_paid,
            "net_payable_balance": net_payable,
        }

    def get_farmer_balance(self, actor: ActorContext | None, farmer_id: str) -> dict[str, Any]:
        """Compute current payable summary for a single farmer from actual records."""
        obj_id = validate_object_id(farmer_id, "farmer_id")
        authorize(
            actor,
            Permission.FARMER_PAYMENTS_READ,
            audit_service=self._audit,
            module="farmer_payments",
            resource_id=str(obj_id),
        )
        farmer_doc = self._farmers.find_by_id(obj_id)
        if farmer_doc is None:
            raise NotFoundError("Farmer record not found.")
        return self._compute_balance_for_doc(farmer_doc)

    def list_outstanding_balances(
        self,
        actor: ActorContext | None,
        *,
        only_with_dues: bool = False,
    ) -> list[dict[str, Any]]:
        """List computed payable balances across registered farmers in O(1) queries."""
        authorize(
            actor,
            Permission.FARMER_PAYMENTS_READ,
            audit_service=self._audit,
            module="farmer_payments",
        )
        farmers = self._farmers.search(limit=5000)
        if not farmers:
            return []

        gross_by_farmer: dict[str, Decimal] = {}
        for c in self._collections.search(limit=20000):
            if c.get("status") != "VOIDED":
                fid = str(c["farmer_id"])
                amt = from_decimal128(c["total_amount"], field_name="total_amount")
                gross_by_farmer[fid] = add_money(gross_by_farmer.get(fid, Decimal("0.00")), amt)

        credit_by_farmer: dict[str, Decimal] = {}
        for s in self._feed_sales.search(limit=20000):
            if s.get("status") != "CANCELLED":
                fid = str(s["farmer_id"])
                due = from_decimal128(s["balance_due"], field_name="balance_due")
                credit_by_farmer[fid] = add_money(credit_by_farmer.get(fid, Decimal("0.00")), due)

        paid_by_farmer: dict[str, Decimal] = {}
        for p in self._payments.search(limit=20000):
            if p.get("status") != "CANCELLED":
                fid = str(p["farmer_id"])
                amt = from_decimal128(p["amount"], field_name="amount")
                paid_by_farmer[fid] = add_money(paid_by_farmer.get(fid, Decimal("0.00")), amt)

        balances: list[dict[str, Any]] = []
        for f in farmers:
            fid = str(f["_id"])
            gross_milk = gross_by_farmer.get(fid, Decimal("0.00"))
            feed_credit = credit_by_farmer.get(fid, Decimal("0.00"))
            total_paid = paid_by_farmer.get(fid, Decimal("0.00"))
            net_payable = subtract_money(subtract_money(gross_milk, feed_credit), total_paid)
            row = {
                "farmer_id": fid,
                "farmer_code": f["farmer_code"],
                "farmer_name": f["full_name"],
                "is_active": bool(f.get("is_active", False)),
                "gross_milk_earnings": gross_milk,
                "feed_credit_dues": feed_credit,
                "total_payments_made": total_paid,
                "net_payable_balance": net_payable,
            }
            if not only_with_dues or row["net_payable_balance"] > 0:
                balances.append(row)
        return balances

    def record_payment(
        self,
        actor: ActorContext | None,
        *,
        farmer_id: str,
        amount: Any,
        payment_method: str = "CASH",
        payment_datetime: Any = None,
        external_reference: str | None = None,
        notes: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Disburse partial or full payment against actual farmer dues and post expense."""
        verified = authorize(
            actor,
            Permission.FARMER_PAYMENTS_CREATE,
            audit_service=self._audit,
            module="farmer_payments",
        )
        farmer_oid = validate_object_id(farmer_id, "farmer_id")
        farmer_doc = self._farmers.find_by_id(farmer_oid)
        if farmer_doc is None:
            raise NotFoundError("Farmer record not found.")

        clean_amt = validate_positive_amount(amount, "amount")
        clean_method = validate_payment_method(payment_method, allow_credit=False)
        clean_dt = (
            validate_utc_datetime(payment_datetime, "payment_datetime")
            if payment_datetime is not None
            else utc_now()
        )
        clean_date = clean_dt.date().isoformat()
        clean_ext = (
            require_non_empty_str(external_reference, "external_reference", min_len=1, max_len=100)
            if isinstance(external_reference, str) and external_reference.strip()
            else None
        )
        clean_notes = (
            require_non_empty_str(notes, "notes", min_len=1, max_len=300)
            if isinstance(notes, str) and notes.strip()
            else ""
        )
        clean_idem = validate_optional_idempotency_key(idempotency_key)
        if clean_idem and self._payments.find_by_idempotency_key(clean_idem) is not None:
            raise ConflictError("Duplicate farmer payment submission rejected.")

        balance = self._compute_balance_for_doc(farmer_doc)
        net_due = balance["net_payable_balance"]
        if net_due <= 0:
            raise ValidationError("Farmer has no outstanding payable balance.", field="amount")
        if clean_amt > net_due:
            raise ValidationError(
                f"Payment amount ({clean_amt}) exceeds net payable balance ({net_due}).",
                field="amount",
            )

        outstanding_after = subtract_money(net_due, clean_amt)
        payment_scope = "FULL" if outstanding_after == 0 else "PARTIAL"
        payment_ref = f"FPY-{clean_date.replace('-', '')}-{secrets.token_hex(3).upper()}"

        payload: dict[str, Any] = {
            "payment_ref": payment_ref,
            "farmer_id": farmer_oid,
            "farmer_code": farmer_doc["farmer_code"],
            "farmer_name": farmer_doc["full_name"],
            "amount": to_decimal128(clean_amt, field_name="amount"),
            "outstanding_before": to_decimal128(net_due, field_name="outstanding_before"),
            "outstanding_after": to_decimal128(outstanding_after, field_name="outstanding_after"),
            "payment_scope": payment_scope,
            "payment_method": clean_method,
            "payment_datetime": clean_dt,
            "payment_date": clean_date,
            "external_reference": clean_ext,
            "status": "RECORDED",
            "recorded_by_id": verified.user_id,
            "recorded_by_username": verified.username,
            "notes": clean_notes,
        }
        if clean_idem is not None:
            payload["idempotency_key"] = clean_idem

        created = self._payments.create(payload)
        try:
            self._finance.record_linked_entry(
                verified,
                tx_type="EXPENSE",
                category="FARMER_PAYMENT",
                account_type=payment_method_to_account_type(clean_method),
                amount=clean_amt,
                description=f"Farmer payment {payment_ref} to {farmer_doc['farmer_code']} ({farmer_doc['full_name']})",
                source_module="farmer_payments",
                source_id=str(created["_id"]),
                transaction_datetime=clean_dt,
                external_reference=clean_ext or payment_ref,
            )
        except Exception:
            self._payments.update_fields(created["_id"], {"status": "CANCELLED"})
            raise

        public = to_public_payment(created)
        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="record_farmer_payment",
            module="farmer_payments",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "payment_ref": payment_ref,
                "farmer_code": farmer_doc["farmer_code"],
                "amount": format_money_str(clean_amt),
                "payment_scope": payment_scope,
                "payment_method": clean_method,
            },
        )
        return public

    def list_payments(
        self,
        actor: ActorContext | None,
        *,
        farmer_id: str | None = None,
        payment_method: str | None = None,
        status: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
        query_text: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        authorize(
            actor,
            Permission.FARMER_PAYMENTS_READ,
            audit_service=self._audit,
            module="farmer_payments",
        )
        farmer_oid = validate_object_id(farmer_id, "farmer_id") if farmer_id else None
        clean_method = validate_payment_method(payment_method, allow_credit=False) if payment_method else None
        clean_status = None
        if status:
            clean_status = require_non_empty_str(status, "status").upper()
            if clean_status not in _ALLOWED_PAYMENT_STATUSES:
                raise ValidationError("Invalid payment status filter.", field="status")
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")

        docs = self._payments.search(
            farmer_id=farmer_oid,
            payment_method=clean_method,
            status=clean_status,
            start_date=clean_start,
            end_date=clean_end,
            query_text=query_text,
            limit=max(1, min(int(limit), 500)),
        )
        return [to_public_payment(doc) for doc in docs]

    def correct_or_cancel_payment(
        self,
        actor: ActorContext | None,
        payment_id: str,
        *,
        reason: str,
        amount: Any = None,
        payment_method: str | None = None,
        cancel_payment: bool = False,
    ) -> dict[str, Any]:
        """Correct or cancel a farmer payment while keeping ledger & balances consistent."""
        obj_id = validate_object_id(payment_id, "payment_id")
        verified = authorize(
            actor,
            Permission.FARMER_PAYMENTS_CORRECT,
            audit_service=self._audit,
            module="farmer_payments",
            resource_id=str(obj_id),
        )
        clean_reason = require_non_empty_str(reason, "reason", min_len=5, max_len=300)

        existing = self._payments.find_by_id(obj_id)
        if existing is None:
            raise NotFoundError("Farmer payment record not found.")
        if existing.get("status") == "CANCELLED":
            raise ValidationError("Cancelled farmer payments cannot be modified.")

        farmer_doc = self._farmers.find_by_id(existing["farmer_id"])
        if farmer_doc is None:
            raise NotFoundError("Linked farmer record not found.")

        old_amt = from_decimal128(existing["amount"], field_name="amount")
        if cancel_payment:
            new_amt = old_amt
            new_method = existing["payment_method"]
            new_status = "CANCELLED"
            new_scope = existing["payment_scope"]
            new_after_d128 = existing["outstanding_after"]
        else:
            new_amt = validate_positive_amount(amount, "amount") if amount is not None else old_amt
            new_method = (
                validate_payment_method(payment_method, allow_credit=False)
                if payment_method is not None
                else existing["payment_method"]
            )
            current_bal = self._compute_balance_for_doc(farmer_doc)["net_payable_balance"]
            max_allowed = add_money(current_bal, old_amt)
            if new_amt > max_allowed:
                raise ValidationError(
                    f"Corrected amount ({new_amt}) exceeds available payable balance ({max_allowed}).",
                    field="amount",
                )
            new_after = subtract_money(max_allowed, new_amt)
            new_after_d128 = to_decimal128(new_after, field_name="outstanding_after")
            new_scope = "FULL" if new_after == 0 else "PARTIAL"
            new_status = "CORRECTED"

        snapshot = {
            "amount": existing["amount"],
            "payment_method": existing["payment_method"],
            "outstanding_after": existing["outstanding_after"],
            "status": existing["status"],
            "reason": clean_reason,
            "corrected_by_id": verified.user_id,
            "corrected_by_username": verified.username,
            "corrected_at": utc_now(),
        }
        history = list(existing.get("correction_history", []))
        history.append(snapshot)

        updated = self._payments.update_fields(
            obj_id,
            {
                "amount": to_decimal128(new_amt, field_name="amount"),
                "payment_method": new_method,
                "outstanding_after": new_after_d128,
                "payment_scope": new_scope,
                "status": new_status,
                "correction_history": history,
            },
        )
        if updated is None:
            raise NotFoundError("Farmer payment record not found.")

        self._finance.sync_linked_entry(
            verified,
            source_module="farmer_payments",
            source_id=str(obj_id),
            reason=clean_reason,
            new_amount=None if cancel_payment else new_amt,
            new_account_type=None if cancel_payment else payment_method_to_account_type(new_method),
            cancel_tx=cancel_payment,
        )

        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="cancel_farmer_payment" if cancel_payment else "correct_farmer_payment",
            module="farmer_payments",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "payment_ref": existing["payment_ref"],
                "reason": clean_reason,
                "old_amount": format_money_str(old_amt),
                "new_amount": format_money_str(new_amt),
                "new_status": new_status,
            },
        )
        return to_public_payment(updated)
