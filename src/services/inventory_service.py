"""Feed Inventory and Stock Movement management service."""

from decimal import Decimal
import secrets
from typing import Any

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.core.validators import (
    require_non_empty_str,
    validate_bool,
    validate_code,
    validate_date_str,
    validate_decimal_range,
    validate_inventory_category,
    validate_inventory_unit,
    validate_non_negative_decimal,
    validate_object_id,
)
from src.db.repositories.base import utc_now
from src.db.repositories.inventory_repo import InventoryItemRepository, StockMovementRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditOutcome, AuditService
from src.services.milk_rate_service import round_currency

_UNSET = object()


def to_public_item(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert raw inventory item document into public dict with valuation & low-stock flag."""
    stock_dec = round_currency(Decimal(str(doc.get("current_stock", 0))))
    min_dec = round_currency(Decimal(str(doc.get("min_stock_level", 0))))
    cost_dec = round_currency(Decimal(str(doc.get("unit_cost", 0))))
    stock_value = round_currency(stock_dec * cost_dec)
    return {
        "id": str(doc["_id"]),
        "item_code": doc["item_code"],
        "name": doc["name"],
        "category": doc["category"],
        "unit": doc["unit"],
        "description": doc.get("description") or "",
        "current_stock": float(stock_dec),
        "min_stock_level": float(min_dec),
        "unit_cost": float(cost_dec),
        "stock_value": float(stock_value),
        "is_low_stock": bool(doc.get("is_active", False) and stock_dec <= min_dec),
        "is_active": bool(doc.get("is_active", False)),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
    }


def to_public_movement(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "movement_ref": doc["movement_ref"],
        "item_id": str(doc["item_id"]),
        "item_code": doc["item_code"],
        "item_name": doc["item_name"],
        "movement_type": doc["movement_type"],
        "quantity_delta": doc["quantity_delta"],
        "balance_after": doc["balance_after"],
        "reason": doc.get("reason") or "",
        "reference_id": doc.get("reference_id"),
        "movement_datetime": doc["movement_datetime"],
        "movement_date": doc["movement_date"],
        "actor_username": doc["actor_username"],
    }


class InventoryService:
    """Manages feed inventory items, atomic stock adjustments, and movement logs."""

    def __init__(
        self,
        *,
        item_repo: InventoryItemRepository,
        movement_repo: StockMovementRepository,
        audit_service: AuditService,
    ) -> None:
        self._items = item_repo
        self._movements = movement_repo
        self._audit = audit_service

    def register_item(
        self,
        actor: ActorContext | None,
        *,
        item_code: str,
        name: str,
        category: str,
        unit: str,
        description: str | None = None,
        min_stock_level: Any = "0.00",
        initial_stock: Any = "0.00",
        unit_cost: Any = "0.00",
    ) -> dict[str, Any]:
        """Register a new feed/inventory item."""
        verified_actor = authorize(
            actor,
            Permission.INVENTORY_CREATE,
            audit_service=self._audit,
            module="inventory",
        )
        clean_code = validate_code(item_code, "item_code")
        clean_name = require_non_empty_str(name, "name", min_len=2, max_len=120)
        clean_cat = validate_inventory_category(category)
        clean_unit = validate_inventory_unit(unit)
        clean_desc = (
            require_non_empty_str(description, "description", min_len=1, max_len=300)
            if isinstance(description, str) and description.strip()
            else ""
        )
        clean_min = validate_non_negative_decimal(min_stock_level, "min_stock_level")
        clean_stock = validate_non_negative_decimal(initial_stock, "initial_stock")
        clean_cost = validate_non_negative_decimal(unit_cost, "unit_cost")

        if self._items.find_by_code(clean_code) is not None:
            raise ConflictError(f"Inventory item code '{clean_code}' already exists.")

        created = self._items.create(
            {
                "item_code": clean_code,
                "name": clean_name,
                "category": clean_cat,
                "unit": clean_unit,
                "description": clean_desc,
                "min_stock_level": float(clean_min),
                "current_stock": float(clean_stock),
                "unit_cost": float(clean_cost),
                "is_active": True,
                "created_by": verified_actor.user_id,
            }
        )
        if clean_stock > 0:
            now = utc_now()
            self._movements.create(
                {
                    "movement_ref": f"STK-{now.strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}",
                    "item_id": created["_id"],
                    "item_code": clean_code,
                    "item_name": clean_name,
                    "movement_type": "OPENING_STOCK",
                    "quantity_delta": float(clean_stock),
                    "balance_after": float(clean_stock),
                    "reason": "Opening balance at item registration",
                    "reference_id": str(created["_id"]),
                    "movement_datetime": now,
                    "movement_date": now.date().isoformat(),
                    "actor_id": verified_actor.user_id,
                    "actor_username": verified_actor.username,
                }
            )

        public = to_public_item(created)
        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="register_inventory_item",
            module="inventory",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={"item_code": clean_code, "category": clean_cat, "initial_stock": float(clean_stock)},
        )
        return public

    def get_item(self, actor: ActorContext | None, item_id: str) -> dict[str, Any]:
        obj_id = validate_object_id(item_id, "item_id")
        authorize(
            actor,
            Permission.INVENTORY_READ,
            audit_service=self._audit,
            module="inventory",
            resource_id=str(obj_id),
        )
        doc = self._items.find_by_id(obj_id)
        if doc is None:
            raise NotFoundError("Inventory item not found.")
        return to_public_item(doc)

    def get_inventory_summary(
        self,
        actor: ActorContext | None,
        *,
        category: str | None = None,
        is_active: bool | None = None,
    ) -> dict[str, Any]:
        """Exact inventory counts and valuation via MongoDB aggregation (DEC-07)."""
        authorize(actor, Permission.INVENTORY_READ, audit_service=self._audit, module="inventory")
        clean_cat = validate_inventory_category(category) if category else None
        clean_active = validate_bool(is_active, "is_active") if is_active is not None else None
        raw = self._items.aggregate_summary(category=clean_cat, is_active=clean_active)
        return {
            "total_items": raw["total_items"],
            "active_items": raw["active_items"],
            "low_stock_count": raw["low_stock_count"],
            "total_valuation": float(round_currency(Decimal(str(raw["total_valuation"])))),
        }

    def search_items(
        self,
        actor: ActorContext | None,
        *,
        query_text: str | None = None,
        category: str | None = None,
        is_active: bool | None = None,
        low_stock_only: bool = False,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        authorize(actor, Permission.INVENTORY_READ, audit_service=self._audit, module="inventory")
        clean_cat = validate_inventory_category(category) if category else None
        clean_active = validate_bool(is_active, "is_active") if is_active is not None else None
        docs = self._items.search(
            query_text=query_text,
            category=clean_cat,
            is_active=clean_active,
            limit=max(1, min(int(limit), 500)),
        )
        items = [to_public_item(doc) for doc in docs]
        if low_stock_only:
            items = [item for item in items if item["is_low_stock"]]
        return items

    def update_item(
        self,
        actor: ActorContext | None,
        item_id: str,
        *,
        name: str | None = None,
        category: str | None = None,
        unit: str | None = None,
        description: Any = _UNSET,
        min_stock_level: Any = None,
        unit_cost: Any = None,
        is_active: bool | None = None,
    ) -> dict[str, Any]:
        obj_id = validate_object_id(item_id, "item_id")
        verified_actor = authorize(
            actor,
            Permission.INVENTORY_UPDATE,
            audit_service=self._audit,
            module="inventory",
            resource_id=str(obj_id),
        )
        existing = self._items.find_by_id(obj_id)
        if existing is None:
            raise NotFoundError("Inventory item not found.")

        updates: dict[str, Any] = {}
        if name is not None:
            updates["name"] = require_non_empty_str(name, "name", min_len=2, max_len=120)
        if category is not None:
            updates["category"] = validate_inventory_category(category)
        if unit is not None:
            updates["unit"] = validate_inventory_unit(unit)
        if description is not _UNSET:
            updates["description"] = (
                require_non_empty_str(description, "description", min_len=1, max_len=300)
                if isinstance(description, str) and description.strip()
                else ""
            )
        if min_stock_level is not None:
            updates["min_stock_level"] = float(
                validate_non_negative_decimal(min_stock_level, "min_stock_level")
            )
        if unit_cost is not None:
            updates["unit_cost"] = float(validate_non_negative_decimal(unit_cost, "unit_cost"))
        if is_active is not None:
            updates["is_active"] = validate_bool(is_active, "is_active")

        if not updates:
            return to_public_item(existing)

        updated = self._items.update_fields(obj_id, updates)
        if updated is None:
            raise NotFoundError("Inventory item not found.")

        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="update_inventory_item",
            module="inventory",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={"item_code": updated["item_code"], "updated_fields": sorted(updates.keys())},
        )
        return to_public_item(updated)

    def adjust_stock(
        self,
        actor: ActorContext | None,
        item_id: str,
        *,
        quantity_delta: Any,
        reason: str,
    ) -> dict[str, Any]:
        """Perform an audited manual stock adjustment (+/-) preventing negative stock."""
        obj_id = validate_object_id(item_id, "item_id")
        verified_actor = authorize(
            actor,
            Permission.INVENTORY_ADJUST,
            audit_service=self._audit,
            module="inventory",
            resource_id=str(obj_id),
        )
        clean_reason = require_non_empty_str(reason, "reason", min_len=5, max_len=300)
        delta_dec = validate_decimal_range(
            quantity_delta,
            "quantity_delta",
            min_value=Decimal("-100000.00"),
            max_value=Decimal("100000.00"),
            allow_zero=True,
        )
        if delta_dec == 0:
            raise ValidationError("Adjustment quantity cannot be zero.", field="quantity_delta")

        existing = self._items.find_by_id(obj_id)
        if existing is None:
            raise NotFoundError("Inventory item not found.")

        min_req = float(abs(delta_dec)) if delta_dec < 0 else None
        updated = self._items.adjust_stock_atomic(
            obj_id,
            float(delta_dec),
            require_active=False,
            min_stock_required=min_req,
        )
        if updated is None:
            raise ValidationError(
                "Insufficient stock for negative adjustment; stock cannot become negative.",
                field="quantity_delta",
            )

        now = utc_now()
        balance_after = float(round_currency(Decimal(str(updated["current_stock"]))))
        self._movements.create(
            {
                "movement_ref": f"ADJ-{now.strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}",
                "item_id": obj_id,
                "item_code": updated["item_code"],
                "item_name": updated["name"],
                "movement_type": "MANUAL_ADJUSTMENT",
                "quantity_delta": float(delta_dec),
                "balance_after": balance_after,
                "reason": clean_reason,
                "reference_id": str(obj_id),
                "movement_datetime": now,
                "movement_date": now.date().isoformat(),
                "actor_id": verified_actor.user_id,
                "actor_username": verified_actor.username,
            }
        )
        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="adjust_inventory_stock",
            module="inventory",
            resource_id=str(obj_id),
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "item_code": updated["item_code"],
                "quantity_delta": float(delta_dec),
                "balance_after": balance_after,
                "reason": clean_reason,
            },
        )
        return to_public_item(updated)

    def list_stock_movements(
        self,
        actor: ActorContext | None,
        *,
        item_id: str | None = None,
        movement_type: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        authorize(actor, Permission.INVENTORY_READ, audit_service=self._audit, module="inventory")
        obj_id = validate_object_id(item_id, "item_id") if item_id else None
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        docs = self._movements.list_movements(
            item_id=obj_id,
            movement_type=movement_type,
            start_date=clean_start,
            end_date=clean_end,
            limit=max(1, min(int(limit), 500)),
        )
        return [to_public_movement(doc) for doc in docs]
