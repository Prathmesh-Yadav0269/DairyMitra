"""Supplier management and Feed Purchase (Stock-In) services."""

from decimal import Decimal
import secrets
from typing import Any

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.core.idempotency import compute_request_fingerprint
from src.core.validators import (
    require_non_empty_str,
    validate_bool,
    validate_code,
    validate_date_str,
    validate_object_id,
    validate_optional_idempotency_key,
    validate_payment_method,
    validate_positive_amount,
    validate_utc_datetime,
    validate_contact_number,
)
from src.db.connection import MongoDatabaseManager
from src.db.repositories.base import utc_now
from src.db.repositories.feed_purchase_repo import FeedPurchaseRepository
from src.db.repositories.inventory_repo import InventoryItemRepository, StockMovementRepository
from src.db.repositories.supplier_repo import SupplierRepository
from src.db.transactions import run_in_transaction
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditOutcome, AuditService
from src.services.finance_service import FinanceService, payment_method_to_account_type
from src.services.milk_rate_service import round_currency


def to_public_supplier(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "supplier_code": doc["supplier_code"],
        "name": doc["name"],
        "contact_number": doc["contact_number"],
        "address": doc["address"],
        "is_active": bool(doc.get("is_active", False)),
        "created_at": doc.get("created_at"),
    }


def to_public_purchase(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "purchase_ref": doc["purchase_ref"],
        "supplier_id": str(doc["supplier_id"]),
        "supplier_code": doc["supplier_code"],
        "supplier_name": doc["supplier_name"],
        "item_id": str(doc["item_id"]),
        "item_code": doc["item_code"],
        "item_name": doc["item_name"],
        "quantity": doc["quantity"],
        "unit_price": doc["unit_price"],
        "total_amount": doc["total_amount"],
        "invoice_number": doc.get("invoice_number"),
        "payment_status": doc["payment_status"],
        "payment_method": doc["payment_method"],
        "purchase_datetime": doc["purchase_datetime"],
        "purchase_date": doc["purchase_date"],
        "recorded_by_username": doc["recorded_by_username"],
        "notes": doc.get("notes") or "",
    }


class SupplierService:
    """Manages feed suppliers."""

    def __init__(self, *, supplier_repo: SupplierRepository, audit_service: AuditService) -> None:
        self._suppliers = supplier_repo
        self._audit = audit_service

    def register_supplier(
        self,
        actor: ActorContext | None,
        *,
        supplier_code: str,
        name: str,
        contact_number: str,
        address: str,
    ) -> dict[str, Any]:
        verified = authorize(actor, Permission.SUPPLIERS_MANAGE, audit_service=self._audit, module="suppliers")
        clean_code = validate_code(supplier_code, "supplier_code")
        clean_name = require_non_empty_str(name, "name", min_len=2, max_len=120)
        clean_contact = validate_contact_number(contact_number)
        clean_addr = require_non_empty_str(address, "address", min_len=2, max_len=250)

        if self._suppliers.find_by_code(clean_code) is not None:
            raise ConflictError(f"Supplier code '{clean_code}' already exists.")

        created = self._suppliers.create(
            {
                "supplier_code": clean_code,
                "name": clean_name,
                "contact_number": clean_contact,
                "address": clean_addr,
                "is_active": True,
                "created_by": verified.user_id,
            }
        )
        public = to_public_supplier(created)
        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="register_supplier",
            module="suppliers",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={"supplier_code": clean_code, "name": clean_name},
        )
        return public

    def search_suppliers(
        self,
        actor: ActorContext | None,
        *,
        query_text: str | None = None,
        is_active: bool | None = None,
    ) -> list[dict[str, Any]]:
        authorize(actor, Permission.SUPPLIERS_READ, audit_service=self._audit, module="suppliers")
        clean_active = validate_bool(is_active, "is_active") if is_active is not None else None
        return [
            to_public_supplier(doc)
            for doc in self._suppliers.search(query_text=query_text, is_active=clean_active)
        ]

    def set_supplier_active_status(
        self,
        actor: ActorContext | None,
        supplier_id: str,
        is_active: bool,
    ) -> dict[str, Any]:
        obj_id = validate_object_id(supplier_id, "supplier_id")
        verified = authorize(
            actor,
            Permission.SUPPLIERS_MANAGE,
            audit_service=self._audit,
            module="suppliers",
            resource_id=str(obj_id),
        )
        clean_active = validate_bool(is_active, "is_active")
        updated = self._suppliers.update_fields(obj_id, {"is_active": clean_active})
        if updated is None:
            raise NotFoundError("Supplier not found.")
        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="activate_supplier" if clean_active else "deactivate_supplier",
            module="suppliers",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={"supplier_code": updated["supplier_code"], "is_active": clean_active},
        )
        return to_public_supplier(updated)


class FeedPurchaseService:
    """Records feed purchases, updates weighted-average cost & stock atomically."""

    def __init__(
        self,
        *,
        purchase_repo: FeedPurchaseRepository,
        supplier_repo: SupplierRepository,
        item_repo: InventoryItemRepository,
        movement_repo: StockMovementRepository,
        finance_service: FinanceService,
        audit_service: AuditService,
        db_manager: MongoDatabaseManager | None = None,
    ) -> None:
        self._purchases = purchase_repo
        self._suppliers = supplier_repo
        self._items = item_repo
        self._movements = movement_repo
        self._finance = finance_service
        self._audit = audit_service
        self._db_manager = db_manager

    def record_purchase(
        self,
        actor: ActorContext | None,
        *,
        supplier_id: str,
        item_id: str,
        quantity: Any,
        unit_price: Any,
        invoice_number: str | None = None,
        payment_status: str = "PAID",
        payment_method: str = "CASH",
        purchase_datetime: Any = None,
        notes: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Record a feed purchase and atomically add stock + movement + optional finance expense."""
        verified = authorize(
            actor,
            Permission.FEED_PURCHASES_CREATE,
            audit_service=self._audit,
            module="feed_purchases",
        )
        sup_obj_id = validate_object_id(supplier_id, "supplier_id")
        item_obj_id = validate_object_id(item_id, "item_id")

        sup_doc = self._suppliers.find_by_id(sup_obj_id)
        if sup_doc is None:
            raise NotFoundError("Supplier not found.")
        if not sup_doc.get("is_active", False):
            raise ValidationError("Cannot record purchase for an inactive supplier.", field="supplier_id")

        item_doc = self._items.find_by_id(item_obj_id)
        if item_doc is None:
            raise NotFoundError("Inventory item not found.")
        if not item_doc.get("is_active", False):
            raise ValidationError("Cannot record purchase for an inactive inventory item.", field="item_id")

        clean_qty = validate_positive_amount(quantity, "quantity", max_value=Decimal("100000.00"))
        clean_price = validate_positive_amount(unit_price, "unit_price", max_value=Decimal("1000000.00"))
        clean_total = round_currency(clean_qty * clean_price)

        clean_pay_status = require_non_empty_str(payment_status, "payment_status").upper()
        if clean_pay_status not in {"PAID", "CREDIT"}:
            raise ValidationError("Payment status must be PAID or CREDIT.", field="payment_status")
        clean_method = (
            "CREDIT"
            if clean_pay_status == "CREDIT"
            else validate_payment_method(payment_method, allow_credit=False)
        )

        clean_dt = (
            validate_utc_datetime(purchase_datetime, "purchase_datetime")
            if purchase_datetime is not None
            else utc_now()
        )
        clean_date = clean_dt.date().isoformat()
        clean_invoice = (
            require_non_empty_str(invoice_number, "invoice_number", min_len=2, max_len=80).upper()
            if isinstance(invoice_number, str) and invoice_number.strip()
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
                "feed_purchases",
                {
                    "supplier_id": str(sup_obj_id),
                    "item_id": str(item_obj_id),
                    "quantity": clean_qty,
                    "unit_price": clean_price,
                    "invoice_number": clean_invoice,
                    "payment_status": clean_pay_status,
                    "payment_method": clean_method,
                    "purchase_datetime": clean_dt if purchase_datetime is not None else None,
                    "notes": clean_notes,
                },
            )
            existing = self._purchases.find_by_idempotency_key(clean_idem)
            if existing is not None:
                if existing.get("request_fingerprint") == fingerprint:
                    return to_public_purchase(existing)
                raise ConflictError("Idempotency key already used with different feed purchase details.")

        purchase_ref = f"FP-{clean_date.replace('-', '')}-{secrets.token_hex(3).upper()}"
        payload: dict[str, Any] = {
            "purchase_ref": purchase_ref,
            "supplier_id": sup_obj_id,
            "supplier_code": sup_doc["supplier_code"],
            "supplier_name": sup_doc["name"],
            "item_id": item_obj_id,
            "item_code": item_doc["item_code"],
            "item_name": item_doc["name"],
            "quantity": float(clean_qty),
            "unit_price": float(clean_price),
            "total_amount": float(clean_total),
            "payment_status": clean_pay_status,
            "payment_method": clean_method,
            "purchase_datetime": clean_dt,
            "purchase_date": clean_date,
            "recorded_by_id": verified.user_id,
            "recorded_by_username": verified.username,
            "notes": clean_notes,
        }
        if clean_invoice is not None:
            payload["invoice_number"] = clean_invoice
        if clean_idem is not None:
            payload["idempotency_key"] = clean_idem
            payload["request_fingerprint"] = fingerprint

        def _execute(session: Any) -> tuple[dict[str, Any], dict[str, Any] | None]:
            created_purchase: dict[str, Any] | None = None
            created_mov: dict[str, Any] | None = None
            fin_pub: dict[str, Any] | None = None
            stock_updated = False
            old_cost = Decimal(str(item_doc.get("unit_cost", 0)))
            try:
                fresh_item = self._items.find_by_id(item_obj_id, session=session)
                if fresh_item is None or not fresh_item.get("is_active", False):
                    raise ValidationError("Inventory item is inactive or unavailable for stock-in.")
                old_stock = Decimal(str(fresh_item.get("current_stock", 0)))
                old_cost = Decimal(str(fresh_item.get("unit_cost", 0)))
                new_total_stock = old_stock + clean_qty
                weighted_cost = (
                    round_currency(((old_stock * old_cost) + clean_total) / new_total_stock)
                    if new_total_stock > 0
                    else clean_price
                )

                # Insert purchase first so unique constraints (invoice/idempotency) reject duplicates before stock changes
                created_purchase = self._purchases.create(dict(payload), session=session)
                updated_item = self._items.adjust_stock_atomic(
                    item_obj_id,
                    float(clean_qty),
                    require_active=True,
                    new_unit_cost=float(weighted_cost),
                    session=session,
                )
                if updated_item is None:
                    raise ValidationError("Inventory item is inactive or unavailable for stock-in.")
                stock_updated = True

                balance_after = float(round_currency(Decimal(str(updated_item["current_stock"]))))
                created_mov = self._movements.create(
                    {
                        "movement_ref": f"PIN-{clean_date.replace('-', '')}-{secrets.token_hex(3).upper()}",
                        "item_id": item_obj_id,
                        "item_code": item_doc["item_code"],
                        "item_name": item_doc["name"],
                        "movement_type": "PURCHASE_IN",
                        "quantity_delta": float(clean_qty),
                        "balance_after": balance_after,
                        "reason": f"Feed purchase {purchase_ref} from {sup_doc['name']}",
                        "reference_id": str(created_purchase["_id"]),
                        "movement_datetime": clean_dt,
                        "movement_date": clean_date,
                        "actor_id": verified.user_id,
                        "actor_username": verified.username,
                    },
                    session=session,
                )

                if clean_pay_status == "PAID":
                    fin_pub = self._finance.record_linked_entry(
                        verified,
                        tx_type="EXPENSE",
                        category="FEED_PURCHASE",
                        account_type=payment_method_to_account_type(clean_method),
                        amount=clean_total,
                        description=f"Feed purchase {purchase_ref}: {clean_qty} {item_doc['unit']} {item_doc['name']}",
                        source_module="feed_purchases",
                        source_id=str(created_purchase["_id"]),
                        transaction_datetime=clean_dt,
                        external_reference=clean_invoice or purchase_ref,
                        session=session,
                        emit_audit=False,
                    )
                return created_purchase, fin_pub
            except Exception:
                # Non-transactional fallback (FakeDatabase / standalone): reverse every completed write
                if session is None:
                    if created_mov is not None:
                        self._movements.delete_by_id(created_mov["_id"])
                    if stock_updated:
                        self._items.adjust_stock_atomic(
                            item_obj_id,
                            -float(clean_qty),
                            new_unit_cost=float(old_cost),
                        )
                    if created_purchase is not None:
                        self._purchases.delete_by_id(created_purchase["_id"])
                raise

        try:
            created, fin_pub = run_in_transaction(self._db_manager, _execute)
        except ConflictError:
            if clean_idem is not None:
                existing = self._purchases.find_by_idempotency_key(clean_idem)
                if existing is not None and existing.get("request_fingerprint") == fingerprint:
                    return to_public_purchase(existing)
            self._audit.safe_log_event(
                actor_id=verified.user_id,
                actor_username=verified.username,
                actor_role=verified.role.value,
                action="record_feed_purchase",
                module="feed_purchases",
                outcome=AuditOutcome.FAILURE,
                metadata={"purchase_ref": purchase_ref, "reason": "ConflictError"},
            )
            raise
        except Exception as exc:
            self._audit.safe_log_event(
                actor_id=verified.user_id,
                actor_username=verified.username,
                actor_role=verified.role.value,
                action="record_feed_purchase",
                module="feed_purchases",
                outcome=AuditOutcome.FAILURE,
                metadata={"purchase_ref": purchase_ref, "error_type": type(exc).__name__},
            )
            raise

        if fin_pub is not None:
            self._finance.log_entry_audit(verified, fin_pub)

        public = to_public_purchase(created)
        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="record_feed_purchase",
            module="feed_purchases",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "purchase_ref": purchase_ref,
                "supplier_code": sup_doc["supplier_code"],
                "item_code": item_doc["item_code"],
                "quantity": float(clean_qty),
                "total_amount": float(clean_total),
                "payment_status": clean_pay_status,
            },
        )
        return public

    def list_purchases(
        self,
        actor: ActorContext | None,
        *,
        supplier_id: str | None = None,
        item_id: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
        query_text: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        authorize(actor, Permission.FEED_PURCHASES_READ, audit_service=self._audit, module="feed_purchases")
        sup_obj_id = validate_object_id(supplier_id, "supplier_id") if supplier_id else None
        item_obj_id = validate_object_id(item_id, "item_id") if item_id else None
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")

        docs = self._purchases.search(
            supplier_id=sup_obj_id,
            item_id=item_obj_id,
            start_date=clean_start,
            end_date=clean_end,
            query_text=query_text,
            limit=max(1, min(int(limit), 500)),
        )
        return [to_public_purchase(doc) for doc in docs]
