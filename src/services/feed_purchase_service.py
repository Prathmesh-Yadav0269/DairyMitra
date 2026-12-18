"""Supplier management and Feed Purchase (Stock-In) services."""

from decimal import Decimal
import secrets
from typing import Any

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.core.validators import (
    require_non_empty_str,
    validate_bool,
    validate_code,
    validate_contact_number,
    validate_date_str,
    validate_decimal_range,
    validate_object_id,
    validate_optional_idempotency_key,
    validate_payment_method,
    validate_positive_amount,
    validate_utc_datetime,
)
from src.db.repositories.base import utc_now
from src.db.repositories.feed_purchase_repo import FeedPurchaseRepository
from src.db.repositories.inventory_repo import InventoryItemRepository, StockMovementRepository
from src.db.repositories.supplier_repo import SupplierRepository
from src.domain.money import (
    format_money_str,
    from_decimal128,
    multiply_money,
    to_decimal128,
)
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
        "unit_price": from_decimal128(doc["unit_price"], field_name="unit_price"),
        "total_amount": from_decimal128(doc["total_amount"], field_name="total_amount"),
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
    ) -> None:
        self._purchases = purchase_repo
        self._suppliers = supplier_repo
        self._items = item_repo
        self._movements = movement_repo
        self._finance = finance_service
        self._audit = audit_service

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

        clean_qty = validate_decimal_range(
            quantity,
            "quantity",
            min_value=Decimal("0.01"),
            max_value=Decimal("100000.00"),
        )
        clean_price = validate_positive_amount(unit_price, "unit_price", max_value=Decimal("1000000.00"))
        # LEGACY_DR03_ROUNDING: existing 2-dp rounding preserved pending DR-03 decision.
        clean_total = round_currency(multiply_money(clean_qty, clean_price))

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
        if clean_idem and self._purchases.find_by_idempotency_key(clean_idem) is not None:
            raise ConflictError("Duplicate feed purchase submission rejected.")

        # Compute new weighted-average unit cost
        old_stock = Decimal(str(item_doc.get("current_stock", 0)))
        old_cost = from_decimal128(item_doc["unit_cost"], field_name="unit_cost")
        new_total_stock = old_stock + clean_qty
        # LEGACY_DR03_ROUNDING: weighted-average division requires explicit rounding pending DR-03.
        weighted_cost = (
            round_currency(((old_stock * old_cost) + clean_total) / new_total_stock)
            if new_total_stock > 0
            else clean_price
        )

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
            "unit_price": to_decimal128(clean_price, field_name="unit_price"),
            "total_amount": to_decimal128(clean_total, field_name="total_amount"),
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

        # Insert purchase first so unique constraints (invoice/idempotency) reject duplicates before stock changes
        created = self._purchases.create(payload)
        stock_updated = False
        try:
            updated_item = self._items.adjust_stock_atomic(
                item_obj_id,
                float(clean_qty),
                require_active=True,
                new_unit_cost=to_decimal128(weighted_cost, field_name="unit_cost"),
            )
            if updated_item is None:
                raise ValidationError("Inventory item is inactive or unavailable for stock-in.")
            stock_updated = True

            balance_after = float(round_currency(Decimal(str(updated_item["current_stock"]))))
            self._movements.create(
                {
                    "movement_ref": f"PIN-{clean_date.replace('-', '')}-{secrets.token_hex(3).upper()}",
                    "item_id": item_obj_id,
                    "item_code": item_doc["item_code"],
                    "item_name": item_doc["name"],
                    "movement_type": "PURCHASE_IN",
                    "quantity_delta": float(clean_qty),
                    "balance_after": balance_after,
                    "reason": f"Feed purchase {purchase_ref} from {sup_doc['name']}",
                    "reference_id": str(created["_id"]),
                    "movement_datetime": clean_dt,
                    "movement_date": clean_date,
                    "actor_id": verified.user_id,
                    "actor_username": verified.username,
                }
            )

            if clean_pay_status == "PAID":
                self._finance.record_linked_entry(
                    verified,
                    tx_type="EXPENSE",
                    category="FEED_PURCHASE",
                    account_type=payment_method_to_account_type(clean_method),
                    amount=clean_total,
                    description=f"Feed purchase {purchase_ref}: {clean_qty} {item_doc['unit']} {item_doc['name']}",
                    source_module="feed_purchases",
                    source_id=str(created["_id"]),
                    transaction_datetime=clean_dt,
                    external_reference=clean_invoice or purchase_ref,
                )
        except Exception:
            if stock_updated:
                self._items.adjust_stock_atomic(
                    item_obj_id,
                    -float(clean_qty),
                    new_unit_cost=to_decimal128(old_cost, field_name="unit_cost"),
                )
            self._purchases.delete_by_id(created["_id"])
            raise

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
                "total_amount": format_money_str(clean_total),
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
