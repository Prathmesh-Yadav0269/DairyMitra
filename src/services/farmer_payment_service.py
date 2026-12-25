"""Farmer Payments & Dues service integrated with real milk collections & feed credits."""

from decimal import Decimal
import secrets
from typing import Any

from bson import ObjectId

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.core.idempotency import compute_request_fingerprint
from src.core.validators import (
    require_non_empty_str,
    validate_date_str,
    validate_object_id,
    validate_optional_idempotency_key,
    validate_payment_method,
    validate_positive_amount,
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
from src.services.finance_service import FinanceService, payment_method_to_account_type
from src.services.milk_rate_service import round_currency

_ALLOWED_PAYMENT_STATUSES = {"RECORDED", "CORRECTED", "CANCELLED"}


def to_public_payment(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "payment_ref": doc["payment_ref"],
        "farmer_id": str(doc["farmer_id"]),
        "farmer_code": doc["farmer_code"],
        "farmer_name": doc["farmer_name"],
        "amount": doc["amount"],
        "outstanding_before": doc["outstanding_before"],
        "outstanding_after": doc["outstanding_after"],
        "payment_scope": doc["payment_scope"],
        "payment_method": doc["payment_method"],
        "payment_datetime": doc["payment_datetime"],
        "payment_date": doc["payment_date"],
        "external_reference": doc.get("external_reference"),
        "status": doc["status"],
        "recorded_by_username": doc["recorded_by_username"],
        "notes": doc.get("notes") or "",
        "correction_history": list(doc.get("correction_history", [])),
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
        db_manager: MongoDatabaseManager | None = None,
    ) -> None:
        self._payments = payment_repo
        self._farmers = farmer_repo
        self._collections = collection_repo
        self._feed_sales = feed_sale_repo
        self._finance = finance_service
        self._audit = audit_service
        self._db_manager = db_manager

    def _compute_balance_for_doc(
        self,
        farmer_doc: dict[str, Any],
        *,
        session: Any = None,
    ) -> dict[str, Any]:
        farmer_oid: ObjectId = farmer_doc["_id"]

        gross_milk = round_currency(
            Decimal(str(self._collections.sum_by_farmer(farmer_oid, session=session)))
        )
        feed_credit_dues = round_currency(
            Decimal(str(self._feed_sales.sum_credit_due_by_farmer(farmer_oid, session=session)))
        )
        total_paid = round_currency(
            Decimal(str(self._payments.sum_paid_by_farmer(farmer_oid, session=session)))
        )
        net_payable = round_currency(gross_milk - feed_credit_dues - total_paid)
        return {
            "farmer_id": str(farmer_oid),
            "farmer_code": farmer_doc["farmer_code"],
            "farmer_name": farmer_doc["full_name"],
            "is_active": bool(farmer_doc.get("is_active", False)),
            "gross_milk_earnings": float(gross_milk),
            "feed_credit_dues": float(feed_credit_dues),
            "total_payments_made": float(total_paid),
            "net_payable_balance": float(net_payable),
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
        """List computed payable balances across ALL registered farmers via aggregations."""
        authorize(
            actor,
            Permission.FARMER_PAYMENTS_READ,
            audit_service=self._audit,
            module="farmer_payments",
        )
        milk_map = self._collections.sum_by_all_farmers()
        due_map = self._feed_sales.sum_credit_due_by_all_farmers()
        paid_map = self._payments.sum_paid_by_all_farmers()

        balances: list[dict[str, Any]] = []
        for batch in self._farmers.iter_batched(batch_size=500):
            for farmer_doc in batch:
                foid = farmer_doc["_id"]
                gross_milk = round_currency(Decimal(str(milk_map.get(foid, 0.0))))
                feed_dues = round_currency(Decimal(str(due_map.get(foid, 0.0))))
                total_paid = round_currency(Decimal(str(paid_map.get(foid, 0.0))))
                net_payable = round_currency(gross_milk - feed_dues - total_paid)
                if only_with_dues and net_payable <= 0:
                    continue
                balances.append(
                    {
                        "farmer_id": str(foid),
                        "farmer_code": farmer_doc["farmer_code"],
                        "farmer_name": farmer_doc["full_name"],
                        "is_active": bool(farmer_doc.get("is_active", False)),
                        "gross_milk_earnings": float(gross_milk),
                        "feed_credit_dues": float(feed_dues),
                        "total_payments_made": float(total_paid),
                        "net_payable_balance": float(net_payable),
                    }
                )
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
        fingerprint: str | None = None
        if clean_idem is not None:
            fingerprint = compute_request_fingerprint(
                "farmer_payments",
                {
                    "farmer_id": str(farmer_oid),
                    "amount": clean_amt,
                    "payment_method": clean_method,
                    "payment_datetime": clean_dt if payment_datetime is not None else None,
                    "external_reference": clean_ext,
                    "notes": clean_notes,
                },
            )
            existing = self._payments.find_by_idempotency_key(clean_idem)
            if existing is not None:
                if existing.get("request_fingerprint") == fingerprint:
                    return to_public_payment(existing)
                raise ConflictError("Idempotency key already used with different farmer payment details.")

        payment_ref = f"FPY-{clean_date.replace('-', '')}-{secrets.token_hex(3).upper()}"

        def _execute(session: Any) -> tuple[dict[str, Any], dict[str, Any], str]:
            # Acquire per-farmer write lock inside transaction so concurrent payouts cannot write-skew
            if session is not None:
                self._farmers.touch_balance_lock(farmer_oid, session=session)
            balance = self._compute_balance_for_doc(farmer_doc, session=session)
            net_due = Decimal(str(balance["net_payable_balance"]))
            if net_due <= 0:
                raise ValidationError("Farmer has no outstanding payable balance.", field="amount")
            if clean_amt > net_due:
                raise ValidationError(
                    f"Payment amount ({clean_amt}) exceeds net payable balance ({net_due}).",
                    field="amount",
                )

            outstanding_after = round_currency(net_due - clean_amt)
            payment_scope = "FULL" if outstanding_after == 0 else "PARTIAL"
            payload: dict[str, Any] = {
                "payment_ref": payment_ref,
                "farmer_id": farmer_oid,
                "farmer_code": farmer_doc["farmer_code"],
                "farmer_name": farmer_doc["full_name"],
                "amount": float(clean_amt),
                "outstanding_before": float(net_due),
                "outstanding_after": float(outstanding_after),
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
                payload["request_fingerprint"] = fingerprint

            created_pay: dict[str, Any] | None = None
            try:
                created_pay = self._payments.create(dict(payload), session=session)
                fin_pub = self._finance.record_linked_entry(
                    verified,
                    tx_type="EXPENSE",
                    category="FARMER_PAYMENT",
                    account_type=payment_method_to_account_type(clean_method),
                    amount=clean_amt,
                    description=f"Farmer payment {payment_ref} to {farmer_doc['farmer_code']} ({farmer_doc['full_name']})",
                    source_module="farmer_payments",
                    source_id=str(created_pay["_id"]),
                    transaction_datetime=clean_dt,
                    external_reference=clean_ext or payment_ref,
                    session=session,
                    emit_audit=False,
                )
                return created_pay, fin_pub, payment_scope
            except Exception:
                if session is None and created_pay is not None:
                    self._payments.delete_by_id(created_pay["_id"])
                raise

        try:
            created, fin_pub, payment_scope = run_in_transaction(self._db_manager, _execute)
        except ConflictError:
            if clean_idem is not None:
                existing = self._payments.find_by_idempotency_key(clean_idem)
                if existing is not None and existing.get("request_fingerprint") == fingerprint:
                    return to_public_payment(existing)
            self._audit.safe_log_event(
                actor_id=verified.user_id,
                actor_username=verified.username,
                actor_role=verified.role.value,
                action="record_farmer_payment",
                module="farmer_payments",
                outcome=AuditOutcome.FAILURE,
                metadata={"payment_ref": payment_ref, "reason": "ConflictError"},
            )
            raise
        except Exception as exc:
            self._audit.safe_log_event(
                actor_id=verified.user_id,
                actor_username=verified.username,
                actor_role=verified.role.value,
                action="record_farmer_payment",
                module="farmer_payments",
                outcome=AuditOutcome.FAILURE,
                metadata={"payment_ref": payment_ref, "error_type": type(exc).__name__},
            )
            raise

        self._finance.log_entry_audit(verified, fin_pub)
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
                "amount": float(clean_amt),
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

        old_amt = Decimal(str(existing["amount"]))
        if cancel_payment:
            new_amt = old_amt
            new_method = existing["payment_method"]
            new_status = "CANCELLED"
            new_scope = existing["payment_scope"]
            new_after = existing["outstanding_after"]
        else:
            new_amt = validate_positive_amount(amount, "amount") if amount is not None else old_amt
            new_method = (
                validate_payment_method(payment_method, allow_credit=False)
                if payment_method is not None
                else existing["payment_method"]
            )
            current_bal = Decimal(str(self._compute_balance_for_doc(farmer_doc)["net_payable_balance"]))
            max_allowed = round_currency(current_bal + old_amt)
            if new_amt > max_allowed:
                raise ValidationError(
                    f"Corrected amount ({new_amt}) exceeds available payable balance ({max_allowed}).",
                    field="amount",
                )
            new_after = float(round_currency(max_allowed - new_amt))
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
                "amount": float(new_amt),
                "payment_method": new_method,
                "outstanding_after": new_after,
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
                "old_amount": existing["amount"],
                "new_amount": float(new_amt),
                "new_status": new_status,
            },
        )
        return to_public_payment(updated)
