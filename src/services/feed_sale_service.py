"""Feed Sales service with atomic stock deduction, credit tracking, and cancellation."""

from decimal import Decimal
import secrets
from typing import Any

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.core.idempotency import compute_request_fingerprint
from src.core.validators import (
    require_non_empty_str,
    validate_date_str,
    validate_non_negative_decimal,
    validate_object_id,
    validate_optional_idempotency_key,
    validate_payment_method,
    validate_positive_amount,
    validate_utc_datetime,
)
from src.db.connection import MongoDatabaseManager
from src.db.repositories.base import utc_now
from src.db.repositories.farmer_repo import FarmerRepository
from src.db.repositories.feed_sale_repo import FeedSaleRepository
from src.db.repositories.inventory_repo import InventoryItemRepository, StockMovementRepository
from src.db.transactions import run_in_transaction
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditOutcome, AuditService
from src.services.finance_service import FinanceService, payment_method_to_account_type
from src.services.milk_rate_service import round_currency

_ALLOWED_FEED_SALE_STATUSES = {"RECORDED", "CORRECTED", "CANCELLED"}
_ALLOWED_PAY_STATUSES = {"PAID", "PARTIAL", "CREDIT"}


def to_public_feed_sale(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "sale_ref": doc["sale_ref"],
        "farmer_id": str(doc["farmer_id"]),
        "farmer_code": doc["farmer_code"],
        "farmer_name": doc["farmer_name"],
        "item_id": str(doc["item_id"]),
        "item_code": doc["item_code"],
        "item_name": doc["item_name"],
        "unit": doc["unit"],
        "quantity": doc["quantity"],
        "unit_price": doc["unit_price"],
        "total_amount": doc["total_amount"],
        "amount_paid": doc["amount_paid"],
        "balance_due": doc["balance_due"],
        "payment_status": doc["payment_status"],
        "payment_method": doc["payment_method"],
        "sale_datetime": doc["sale_datetime"],
        "sale_date": doc["sale_date"],
        "status": doc["status"],
        "recorded_by_username": doc["recorded_by_username"],
        "notes": doc.get("notes") or "",
        "correction_history": list(doc.get("correction_history", [])),
    }


class FeedSaleService:
    """Manages farmer-linked feed sales with atomic stock deduction and restoration."""

    def __init__(
        self,
        *,
        sale_repo: FeedSaleRepository,
        farmer_repo: FarmerRepository,
        item_repo: InventoryItemRepository,
        movement_repo: StockMovementRepository,
        finance_service: FinanceService,
        audit_service: AuditService,
        db_manager: MongoDatabaseManager | None = None,
    ) -> None:
        self._sales = sale_repo
        self._farmers = farmer_repo
        self._items = item_repo
        self._movements = movement_repo
        self._finance = finance_service
        self._audit = audit_service
        self._db_manager = db_manager

    def record_feed_sale(
        self,
        actor: ActorContext | None,
        *,
        farmer_id: str,
        item_id: str,
        quantity: Any,
        unit_price: Any,
        payment_method: str = "CASH",
        amount_paid: Any = None,
        sale_datetime: Any = None,
        notes: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Record a feed sale to an active farmer, deducting stock atomically."""
        verified = authorize(
            actor,
            Permission.FEED_SALES_CREATE,
            audit_service=self._audit,
            module="feed_sales",
        )
        farmer_obj_id = validate_object_id(farmer_id, "farmer_id")
        item_obj_id = validate_object_id(item_id, "item_id")

        farmer_doc = self._farmers.find_by_id(farmer_obj_id)
        if farmer_doc is None:
            raise NotFoundError("Farmer record not found.")
        if not farmer_doc.get("is_active", False):
            raise ValidationError("Cannot record feed sale for an inactive farmer.", field="farmer_id")

        item_doc = self._items.find_by_id(item_obj_id)
        if item_doc is None:
            raise NotFoundError("Inventory item not found.")
        if not item_doc.get("is_active", False):
            raise ValidationError("Cannot sell an inactive inventory item.", field="item_id")

        clean_qty = validate_positive_amount(quantity, "quantity", max_value=Decimal("100000.00"))
        clean_price = validate_positive_amount(unit_price, "unit_price", max_value=Decimal("1000000.00"))
        clean_total = round_currency(clean_qty * clean_price)

        clean_method = validate_payment_method(payment_method, allow_credit=True)
        if clean_method == "CREDIT":
            clean_paid = Decimal("0.00")
            if amount_paid is not None and str(amount_paid).strip() != "":
                supplied_paid = validate_non_negative_decimal(amount_paid, "amount_paid")
                if supplied_paid > 0:
                    raise ValidationError("CREDIT sales cannot have an immediate amount paid.", field="amount_paid")
        else:
            clean_paid = (
                clean_total
                if amount_paid is None or str(amount_paid).strip() == ""
                else validate_non_negative_decimal(amount_paid, "amount_paid")
            )
            if clean_paid > clean_total:
                raise ValidationError("Amount paid cannot exceed total sale amount.", field="amount_paid")

        balance_due = round_currency(clean_total - clean_paid)
        if balance_due == 0:
            pay_status = "PAID"
        elif clean_paid > 0:
            pay_status = "PARTIAL"
        else:
            pay_status = "CREDIT"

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
                "feed_sales",
                {
                    "farmer_id": str(farmer_obj_id),
                    "item_id": str(item_obj_id),
                    "quantity": clean_qty,
                    "unit_price": clean_price,
                    "payment_method": clean_method,
                    "amount_paid": clean_paid,
                    "sale_datetime": clean_dt if sale_datetime is not None else None,
                    "notes": clean_notes,
                },
            )
            existing = self._sales.find_by_idempotency_key(clean_idem)
            if existing is not None:
                if existing.get("request_fingerprint") == fingerprint:
                    return to_public_feed_sale(existing)
                raise ConflictError("Idempotency key already used with different feed sale details.")

        sale_ref = f"FS-{clean_date.replace('-', '')}-{secrets.token_hex(3).upper()}"
        payload: dict[str, Any] = {
            "sale_ref": sale_ref,
            "farmer_id": farmer_obj_id,
            "farmer_code": farmer_doc["farmer_code"],
            "farmer_name": farmer_doc["full_name"],
            "item_id": item_obj_id,
            "item_code": item_doc["item_code"],
            "item_name": item_doc["name"],
            "unit": item_doc["unit"],
            "quantity": float(clean_qty),
            "unit_price": float(clean_price),
            "total_amount": float(clean_total),
            "amount_paid": float(clean_paid),
            "balance_due": float(balance_due),
            "payment_status": pay_status,
            "payment_method": clean_method,
            "sale_datetime": clean_dt,
            "sale_date": clean_date,
            "status": "RECORDED",
            "recorded_by_id": verified.user_id,
            "recorded_by_username": verified.username,
            "notes": clean_notes,
        }
        if clean_idem is not None:
            payload["idempotency_key"] = clean_idem
            payload["request_fingerprint"] = fingerprint

        def _execute(session: Any) -> tuple[dict[str, Any], dict[str, Any] | None]:
            stock_updated = False
            created_sale: dict[str, Any] | None = None
            created_mov: dict[str, Any] | None = None
            fin_pub: dict[str, Any] | None = None
            try:
                updated_item = self._items.adjust_stock_atomic(
                    item_obj_id,
                    -float(clean_qty),
                    require_active=True,
                    min_stock_required=float(clean_qty),
                    session=session,
                )
                if updated_item is None:
                    raise ValidationError(
                        f"Insufficient stock for '{item_doc['name']}'. Available: {item_doc.get('current_stock', 0)} {item_doc['unit']}.",
                        field="quantity",
                    )
                stock_updated = True

                created_sale = self._sales.create(dict(payload), session=session)
                balance_after = float(round_currency(Decimal(str(updated_item["current_stock"]))))
                created_mov = self._movements.create(
                    {
                        "movement_ref": f"SOUT-{clean_date.replace('-', '')}-{secrets.token_hex(3).upper()}",
                        "item_id": item_obj_id,
                        "item_code": item_doc["item_code"],
                        "item_name": item_doc["name"],
                        "movement_type": "FEED_SALE_OUT",
                        "quantity_delta": -float(clean_qty),
                        "balance_after": balance_after,
                        "reason": f"Feed sale {sale_ref} to {farmer_doc['farmer_code']}",
                        "reference_id": str(created_sale["_id"]),
                        "movement_datetime": clean_dt,
                        "movement_date": clean_date,
                        "actor_id": verified.user_id,
                        "actor_username": verified.username,
                    },
                    session=session,
                )
                if clean_paid > 0:
                    fin_pub = self._finance.record_linked_entry(
                        verified,
                        tx_type="INCOME",
                        category="FEED_SALE",
                        account_type=payment_method_to_account_type(clean_method),
                        amount=clean_paid,
                        description=f"Feed sale {sale_ref} ({farmer_doc['farmer_code']}): {clean_qty} {item_doc['unit']} {item_doc['name']}",
                        source_module="feed_sales",
                        source_id=str(created_sale["_id"]),
                        transaction_datetime=clean_dt,
                        external_reference=sale_ref,
                        session=session,
                        emit_audit=False,
                    )
                return created_sale, fin_pub
            except Exception:
                # Non-transactional fallback (FakeDatabase / standalone): reverse every completed write
                if session is None:
                    if created_mov is not None:
                        self._movements.delete_by_id(created_mov["_id"])
                    if created_sale is not None:
                        self._sales.delete_by_id(created_sale["_id"])
                    if stock_updated:
                        self._items.adjust_stock_atomic(item_obj_id, float(clean_qty))
                raise

        try:
            created, fin_pub = run_in_transaction(self._db_manager, _execute)
        except ConflictError:
            if clean_idem is not None:
                existing = self._sales.find_by_idempotency_key(clean_idem)
                if existing is not None and existing.get("request_fingerprint") == fingerprint:
                    return to_public_feed_sale(existing)
            self._audit.safe_log_event(
                actor_id=verified.user_id,
                actor_username=verified.username,
                actor_role=verified.role.value,
                action="record_feed_sale",
                module="feed_sales",
                outcome=AuditOutcome.FAILURE,
                metadata={"sale_ref": sale_ref, "reason": "ConflictError"},
            )
            raise
        except Exception as exc:
            self._audit.safe_log_event(
                actor_id=verified.user_id,
                actor_username=verified.username,
                actor_role=verified.role.value,
                action="record_feed_sale",
                module="feed_sales",
                outcome=AuditOutcome.FAILURE,
                metadata={"sale_ref": sale_ref, "error_type": type(exc).__name__},
            )
            raise

        if fin_pub is not None:
            self._finance.log_entry_audit(verified, fin_pub)

        public = to_public_feed_sale(created)
        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="record_feed_sale",
            module="feed_sales",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "sale_ref": sale_ref,
                "farmer_code": farmer_doc["farmer_code"],
                "item_code": item_doc["item_code"],
                "quantity": float(clean_qty),
                "total_amount": float(clean_total),
                "payment_status": pay_status,
            },
        )
        return public

    def list_sales(
        self,
        actor: ActorContext | None,
        *,
        farmer_id: str | None = None,
        item_id: str | None = None,
        payment_status: str | None = None,
        status: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
        query_text: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        authorize(actor, Permission.FEED_SALES_READ, audit_service=self._audit, module="feed_sales")
        farmer_obj_id = validate_object_id(farmer_id, "farmer_id") if farmer_id else None
        item_obj_id = validate_object_id(item_id, "item_id") if item_id else None
        clean_pay = None
        if payment_status:
            clean_pay = require_non_empty_str(payment_status, "payment_status").upper()
            if clean_pay not in _ALLOWED_PAY_STATUSES:
                raise ValidationError("Invalid payment status filter.", field="payment_status")
        clean_status = None
        if status:
            clean_status = require_non_empty_str(status, "status").upper()
            if clean_status not in _ALLOWED_FEED_SALE_STATUSES:
                raise ValidationError("Invalid feed sale status filter.", field="status")
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")

        docs = self._sales.search(
            farmer_id=farmer_obj_id,
            item_id=item_obj_id,
            payment_status=clean_pay,
            status=clean_status,
            start_date=clean_start,
            end_date=clean_end,
            query_text=query_text,
            limit=max(1, min(int(limit), 500)),
        )
        return [to_public_feed_sale(doc) for doc in docs]

    def correct_or_cancel_sale(
        self,
        actor: ActorContext | None,
        sale_id: str,
        *,
        reason: str,
        quantity: Any = None,
        unit_price: Any = None,
        amount_paid: Any = None,
        cancel_sale: bool = False,
    ) -> dict[str, Any]:
        """Correct or cancel a feed sale, restoring/adjusting stock & financial ledger safely."""
        obj_id = validate_object_id(sale_id, "sale_id")
        verified = authorize(
            actor,
            Permission.FEED_SALES_CORRECT,
            audit_service=self._audit,
            module="feed_sales",
            resource_id=str(obj_id),
        )
        clean_reason = require_non_empty_str(reason, "reason", min_len=5, max_len=300)

        existing = self._sales.find_by_id(obj_id)
        if existing is None:
            raise NotFoundError("Feed sale record not found.")
        if existing.get("status") == "CANCELLED":
            raise ValidationError("Cancelled feed sales cannot be modified.")

        old_qty = Decimal(str(existing["quantity"]))
        item_obj_id = existing["item_id"]

        if cancel_sale:
            restored_item = self._items.adjust_stock_atomic(item_obj_id, float(old_qty))
            if restored_item is None:
                raise NotFoundError("Linked inventory item not found for stock restoration.")
            new_qty = old_qty
            new_price = Decimal(str(existing["unit_price"]))
            new_total = Decimal(str(existing["total_amount"]))
            new_paid = Decimal(str(existing["amount_paid"]))
            new_due = Decimal(str(existing["balance_due"]))
            new_pay_status = existing["payment_status"]
            new_status = "CANCELLED"
            stock_delta = old_qty
        else:
            new_qty = (
                validate_positive_amount(quantity, "quantity", max_value=Decimal("100000.00"))
                if quantity is not None
                else old_qty
            )
            new_price = (
                validate_positive_amount(unit_price, "unit_price", max_value=Decimal("1000000.00"))
                if unit_price is not None
                else Decimal(str(existing["unit_price"]))
            )
            new_total = round_currency(new_qty * new_price)
            new_paid = (
                validate_non_negative_decimal(amount_paid, "amount_paid")
                if amount_paid is not None
                else Decimal(str(existing["amount_paid"]))
            )
            if existing["payment_method"] == "CREDIT" and new_paid > 0:
                raise ValidationError("CREDIT sale cannot record cash amount_paid directly.", field="amount_paid")
            if new_paid > new_total:
                raise ValidationError("Amount paid cannot exceed corrected total.", field="amount_paid")
            new_due = round_currency(new_total - new_paid)
            new_pay_status = "PAID" if new_due == 0 else ("PARTIAL" if new_paid > 0 else "CREDIT")
            new_status = "CORRECTED"
            stock_delta = old_qty - new_qty  # positive -> return to stock; negative -> deduct extra

            if stock_delta > 0:
                restored_item = self._items.adjust_stock_atomic(item_obj_id, float(stock_delta))
            elif stock_delta < 0:
                need = abs(stock_delta)
                restored_item = self._items.adjust_stock_atomic(
                    item_obj_id,
                    -float(need),
                    require_active=True,
                    min_stock_required=float(need),
                )
                if restored_item is None:
                    raise ValidationError("Insufficient stock for increased feed sale quantity.", field="quantity")
            else:
                restored_item = self._items.find_by_id(item_obj_id)

        snapshot = {
            "quantity": existing["quantity"],
            "unit_price": existing["unit_price"],
            "total_amount": existing["total_amount"],
            "amount_paid": existing["amount_paid"],
            "balance_due": existing["balance_due"],
            "payment_status": existing["payment_status"],
            "status": existing["status"],
            "reason": clean_reason,
            "corrected_by_id": verified.user_id,
            "corrected_by_username": verified.username,
            "corrected_at": utc_now(),
        }
        history = list(existing.get("correction_history", []))
        history.append(snapshot)

        updated = self._sales.update_fields(
            obj_id,
            {
                "quantity": float(new_qty),
                "unit_price": float(new_price),
                "total_amount": float(new_total),
                "amount_paid": float(new_paid),
                "balance_due": float(new_due),
                "payment_status": new_pay_status,
                "status": new_status,
                "correction_history": history,
            },
        )
        if updated is None:
            raise NotFoundError("Feed sale record not found.")

        if stock_delta != 0 and restored_item is not None:
            now = utc_now()
            balance_after = float(round_currency(Decimal(str(restored_item["current_stock"]))))
            self._movements.create(
                {
                    "movement_ref": f"SREV-{now.strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}",
                    "item_id": item_obj_id,
                    "item_code": existing["item_code"],
                    "item_name": existing["item_name"],
                    "movement_type": "FEED_SALE_RETURN" if stock_delta > 0 else "FEED_SALE_CORRECTION",
                    "quantity_delta": float(stock_delta),
                    "balance_after": balance_after,
                    "reason": f"{existing['sale_ref']}: {clean_reason}",
                    "reference_id": str(obj_id),
                    "movement_datetime": now,
                    "movement_date": now.date().isoformat(),
                    "actor_id": verified.user_id,
                    "actor_username": verified.username,
                }
            )

        if cancel_sale:
            self._finance.sync_linked_entry(
                verified,
                source_module="feed_sales",
                source_id=str(obj_id),
                reason=clean_reason,
                cancel_tx=True,
            )
        elif new_paid > 0:
            if self._finance.has_linked_entry("feed_sales", str(obj_id)):
                self._finance.sync_linked_entry(
                    verified,
                    source_module="feed_sales",
                    source_id=str(obj_id),
                    reason=clean_reason,
                    new_amount=new_paid,
                )
            else:
                self._finance.record_linked_entry(
                    verified,
                    tx_type="INCOME",
                    category="FEED_SALE",
                    account_type=payment_method_to_account_type(existing["payment_method"]),
                    amount=new_paid,
                    description=f"Feed sale {existing['sale_ref']} correction receipt",
                    source_module="feed_sales",
                    source_id=str(obj_id),
                    external_reference=existing["sale_ref"],
                )
        else:
            self._finance.sync_linked_entry(
                verified,
                source_module="feed_sales",
                source_id=str(obj_id),
                reason=clean_reason,
                cancel_tx=True,
            )

        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="cancel_feed_sale" if cancel_sale else "correct_feed_sale",
            module="feed_sales",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "sale_ref": existing["sale_ref"],
                "reason": clean_reason,
                "stock_delta": float(stock_delta),
                "new_status": new_status,
            },
        )
        return to_public_feed_sale(updated)
