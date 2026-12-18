"""Operational history and Phase 2/3 summary reporting service from real MongoDB records."""

from collections import defaultdict
from decimal import Decimal
from typing import Any

from src.core.exceptions import NotFoundError, ValidationError
from src.core.validators import (
    validate_date_str,
    validate_inventory_category,
    validate_milk_type,
    validate_object_id,
)
from src.db.repositories.farmer_payment_repo import FarmerPaymentRepository
from src.db.repositories.farmer_repo import FarmerRepository
from src.db.repositories.feed_purchase_repo import FeedPurchaseRepository
from src.db.repositories.feed_sale_repo import FeedSaleRepository
from src.db.repositories.inventory_repo import InventoryItemRepository
from src.db.repositories.milk_collection_repo import MilkCollectionRepository
from src.db.repositories.milk_sale_repo import MilkSaleRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditService
from src.services.farmer_payment_service import FarmerPaymentService, to_public_payment
from src.services.farmer_service import to_public_farmer
from src.services.feed_purchase_service import to_public_purchase
from src.services.feed_sale_service import to_public_feed_sale
from src.services.finance_service import FinanceService
from src.services.inventory_service import to_public_item
from src.services.milk_collection_service import to_public_collection
from src.domain.money import add_money, from_decimal128, sum_money
from src.services.milk_rate_service import round_currency


def _validate_date_range(start_date: Any, end_date: Any) -> tuple[str | None, str | None]:
    clean_start = validate_date_str(start_date, "start_date") if start_date else None
    clean_end = validate_date_str(end_date, "end_date") if end_date else None
    if clean_start and clean_end and clean_start > clean_end:
        raise ValidationError("Start date cannot be after end date.", field="start_date")
    return clean_start, clean_end


def _aggregate_collection_group(records: list[dict[str, Any]]) -> dict[str, Any]:
    total_qty = Decimal("0.00")
    total_amt = Decimal("0.00")
    weighted_fat = Decimal("0.00")
    weighted_snf = Decimal("0.00")

    for rec in records:
        qty = Decimal(str(rec["quantity_liters"]))
        amt = from_decimal128(rec["total_amount"], field_name="total_amount")
        fat = Decimal(str(rec["fat_percent"]))
        snf = Decimal(str(rec["snf_percent"]))
        total_qty += qty
        total_amt = add_money(total_amt, amt)
        weighted_fat += qty * fat
        weighted_snf += qty * snf

    avg_fat = float(round_currency(weighted_fat / total_qty)) if total_qty > 0 else 0.0
    avg_snf = float(round_currency(weighted_snf / total_qty)) if total_qty > 0 else 0.0
    return {
        "entries": len(records),
        "total_quantity_liters": float(round_currency(total_qty)),
        "total_amount": total_amt,
        "weighted_avg_fat": avg_fat,
        "weighted_avg_snf": avg_snf,
    }


def _aggregate_sales_group(records: list[dict[str, Any]]) -> dict[str, Any]:
    total_qty = Decimal("0.00")
    total_amt = Decimal("0.00")
    for rec in records:
        total_qty += Decimal(str(rec["quantity_liters"]))
        total_amt = add_money(total_amt, from_decimal128(rec["total_amount"], field_name="total_amount"))
    # LEGACY_DR03_ROUNDING: weighted average rate division pending DR-03 decision.
    avg_rate = round_currency(total_amt / total_qty) if total_qty > 0 else Decimal("0.00")
    return {
        "entries": len(records),
        "total_quantity_liters": float(round_currency(total_qty)),
        "total_amount": total_amt,
        "weighted_avg_rate": avg_rate,
    }


class ReportService:
    """Computes operational, inventory, payment, and financial summaries."""

    def __init__(
        self,
        *,
        farmer_repo: FarmerRepository,
        collection_repo: MilkCollectionRepository,
        sale_repo: MilkSaleRepository,
        audit_service: AuditService,
        inventory_repo: InventoryItemRepository | None = None,
        feed_purchase_repo: FeedPurchaseRepository | None = None,
        feed_sale_repo: FeedSaleRepository | None = None,
        payment_repo: FarmerPaymentRepository | None = None,
        farmer_payment_service: FarmerPaymentService | None = None,
        finance_service: FinanceService | None = None,
    ) -> None:
        self._farmers = farmer_repo
        self._collections = collection_repo
        self._sales = sale_repo
        self._audit = audit_service
        self._inventory = inventory_repo
        self._feed_purchases = feed_purchase_repo
        self._feed_sales = feed_sale_repo
        self._payments = payment_repo
        self._farmer_payment_service = farmer_payment_service
        self._finance_service = finance_service

    def get_farmer_history(
        self,
        actor: ActorContext | None,
        farmer_id: str,
        *,
        start_date: Any = None,
        end_date: Any = None,
        limit: int = 500,
    ) -> dict[str, Any]:
        obj_id = validate_object_id(farmer_id, "farmer_id")
        authorize(actor, Permission.FARMERS_READ, audit_service=self._audit, module="reports")
        authorize(actor, Permission.MILK_COLLECTION_READ, audit_service=self._audit, module="reports")

        farmer_doc = self._farmers.find_by_id(obj_id)
        if farmer_doc is None:
            raise NotFoundError("Farmer record not found.")

        clean_start, clean_end = _validate_date_range(start_date, end_date)
        raw_records = self._collections.search(
            farmer_id=obj_id,
            start_date=clean_start,
            end_date=clean_end,
            limit=max(1, min(int(limit), 1000)),
        )
        active_records = [r for r in raw_records if r.get("status") != "VOIDED"]

        by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for rec in active_records:
            by_type[rec["milk_type"]].append(rec)

        return {
            "farmer": to_public_farmer(farmer_doc),
            "collections": [to_public_collection(r) for r in raw_records],
            "summary": _aggregate_collection_group(active_records),
            "by_milk_type": [
                {"milk_type": m_type, **_aggregate_collection_group(items)}
                for m_type, items in sorted(by_type.items())
            ],
            "voided_count": len(raw_records) - len(active_records),
        }

    def get_collection_summaries(
        self,
        actor: ActorContext | None,
        *,
        start_date: Any = None,
        end_date: Any = None,
        milk_type: str | None = None,
    ) -> dict[str, Any]:
        authorize(actor, Permission.REPORTS_READ, audit_service=self._audit, module="reports")
        authorize(actor, Permission.MILK_COLLECTION_READ, audit_service=self._audit, module="reports")

        clean_start, clean_end = _validate_date_range(start_date, end_date)
        clean_milk = validate_milk_type(milk_type) if milk_type else None

        raw_records = self._collections.search(
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
            limit=5000,
        )
        active = [r for r in raw_records if r.get("status") != "VOIDED"]

        by_date: dict[str, list[dict[str, Any]]] = defaultdict(list)
        by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
        by_farmer: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)

        for rec in active:
            by_date[rec["collection_date"]].append(rec)
            by_type[rec["milk_type"]].append(rec)
            by_farmer[(str(rec["farmer_id"]), rec["farmer_code"], rec["farmer_name"])].append(rec)

        return {
            "overall": _aggregate_collection_group(active),
            "voided_count": len(raw_records) - len(active),
            "daily": [
                {"collection_date": dt, **_aggregate_collection_group(items)}
                for dt, items in sorted(by_date.items(), reverse=True)
            ],
            "by_milk_type": [
                {"milk_type": m_type, **_aggregate_collection_group(items)}
                for m_type, items in sorted(by_type.items())
            ],
            "by_farmer": [
                {
                    "farmer_id": fid,
                    "farmer_code": fcode,
                    "farmer_name": fname,
                    **_aggregate_collection_group(items),
                }
                for (fid, fcode, fname), items in sorted(
                    by_farmer.items(), key=lambda entry: entry[0][1]
                )
            ],
        }

    def get_sales_summaries(
        self,
        actor: ActorContext | None,
        *,
        start_date: Any = None,
        end_date: Any = None,
        milk_type: str | None = None,
    ) -> dict[str, Any]:
        authorize(actor, Permission.REPORTS_READ, audit_service=self._audit, module="reports")
        authorize(actor, Permission.MILK_SALES_READ, audit_service=self._audit, module="reports")

        clean_start, clean_end = _validate_date_range(start_date, end_date)
        clean_milk = validate_milk_type(milk_type) if milk_type else None

        raw_sales = self._sales.search(
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
            limit=5000,
        )
        active = [r for r in raw_sales if r.get("status") != "CANCELLED"]

        by_date: dict[str, list[dict[str, Any]]] = defaultdict(list)
        by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for rec in active:
            by_date[rec["sale_date"]].append(rec)
            by_type[rec["milk_type"]].append(rec)

        return {
            "overall": _aggregate_sales_group(active),
            "cancelled_count": len(raw_sales) - len(active),
            "daily": [
                {"sale_date": dt, **_aggregate_sales_group(items)}
                for dt, items in sorted(by_date.items(), reverse=True)
            ],
            "by_milk_type": [
                {"milk_type": m_type, **_aggregate_sales_group(items)}
                for m_type, items in sorted(by_type.items())
            ],
        }

    def get_operations_overview(
        self,
        actor: ActorContext | None,
        *,
        start_date: Any = None,
        end_date: Any = None,
    ) -> dict[str, Any]:
        collection_summary = self.get_collection_summaries(
            actor,
            start_date=start_date,
            end_date=end_date,
        )
        sales_summary = self.get_sales_summaries(
            actor,
            start_date=start_date,
            end_date=end_date,
        )
        return {
            "collections": collection_summary,
            "sales": sales_summary,
        }

    def get_inventory_report(
        self,
        actor: ActorContext | None,
        *,
        category: str | None = None,
        low_stock_only: bool = False,
    ) -> dict[str, Any]:
        """Return inventory valuation, stock status, and low-stock item list."""
        authorize(actor, Permission.REPORTS_READ, audit_service=self._audit, module="reports")
        authorize(actor, Permission.INVENTORY_READ, audit_service=self._audit, module="reports")
        assert self._inventory is not None

        clean_cat = validate_inventory_category(category) if category else None
        docs = self._inventory.search(category=clean_cat, limit=1000)
        items = [to_public_item(doc) for doc in docs]
        low_stock_items = [item for item in items if item["is_low_stock"]]
        total_val = sum_money(
            (i["stock_value"] for i in items if i["is_active"]),
            field_name="total_valuation",
        )
        return {
            "total_items": len(items),
            "active_items": sum(1 for i in items if i["is_active"]),
            "low_stock_count": len(low_stock_items),
            "total_valuation": total_val,
            "low_stock_items": low_stock_items,
            "items": low_stock_items if low_stock_only else items,
        }

    def get_feed_purchases_report(
        self,
        actor: ActorContext | None,
        *,
        start_date: Any = None,
        end_date: Any = None,
    ) -> dict[str, Any]:
        authorize(actor, Permission.REPORTS_READ, audit_service=self._audit, module="reports")
        authorize(actor, Permission.FEED_PURCHASES_READ, audit_service=self._audit, module="reports")
        assert self._feed_purchases is not None

        clean_start, clean_end = _validate_date_range(start_date, end_date)
        docs = self._feed_purchases.search(start_date=clean_start, end_date=clean_end, limit=2000)
        total_qty = sum((Decimal(str(d["quantity"])) for d in docs), Decimal("0.00"))
        total_amt = sum_money(
            (from_decimal128(d["total_amount"], field_name="total_amount") for d in docs),
            field_name="total_amount",
        )
        paid_amt = sum_money(
            (
                from_decimal128(d["total_amount"], field_name="total_amount")
                for d in docs
                if d.get("payment_status") == "PAID"
            ),
            field_name="paid_amount",
        )
        credit_amt = sum_money(
            (
                from_decimal128(d["total_amount"], field_name="total_amount")
                for d in docs
                if d.get("payment_status") == "CREDIT"
            ),
            field_name="credit_amount",
        )
        return {
            "entries": len(docs),
            "total_quantity": float(round_currency(total_qty)),
            "total_amount": total_amt,
            "paid_amount": paid_amt,
            "credit_amount": credit_amt,
            "records": [to_public_purchase(d) for d in docs],
        }

    def get_feed_sales_report(
        self,
        actor: ActorContext | None,
        *,
        start_date: Any = None,
        end_date: Any = None,
    ) -> dict[str, Any]:
        authorize(actor, Permission.REPORTS_READ, audit_service=self._audit, module="reports")
        authorize(actor, Permission.FEED_SALES_READ, audit_service=self._audit, module="reports")
        assert self._feed_sales is not None

        clean_start, clean_end = _validate_date_range(start_date, end_date)
        raw_docs = self._feed_sales.search(start_date=clean_start, end_date=clean_end, limit=2000)
        active = [d for d in raw_docs if d.get("status") != "CANCELLED"]
        total_qty = sum((Decimal(str(d["quantity"])) for d in active), Decimal("0.00"))
        total_amt = sum_money(
            (from_decimal128(d["total_amount"], field_name="total_amount") for d in active),
            field_name="total_amount",
        )
        total_paid = sum_money(
            (from_decimal128(d["amount_paid"], field_name="amount_paid") for d in active),
            field_name="total_collected",
        )
        total_due = sum_money(
            (from_decimal128(d["balance_due"], field_name="balance_due") for d in active),
            field_name="total_credit_due",
        )
        return {
            "entries": len(active),
            "cancelled_count": len(raw_docs) - len(active),
            "total_quantity": float(round_currency(total_qty)),
            "total_amount": total_amt,
            "total_collected": total_paid,
            "total_credit_due": total_due,
            "records": [to_public_feed_sale(d) for d in active],
        }

    def get_farmer_payments_report(
        self,
        actor: ActorContext | None,
        *,
        start_date: Any = None,
        end_date: Any = None,
    ) -> dict[str, Any]:
        authorize(actor, Permission.REPORTS_READ, audit_service=self._audit, module="reports")
        authorize(actor, Permission.FARMER_PAYMENTS_READ, audit_service=self._audit, module="reports")
        assert self._payments is not None and self._farmer_payment_service is not None

        clean_start, clean_end = _validate_date_range(start_date, end_date)
        raw_docs = self._payments.search(start_date=clean_start, end_date=clean_end, limit=2000)
        active = [d for d in raw_docs if d.get("status") != "CANCELLED"]
        total_paid = sum_money(
            (from_decimal128(d["amount"], field_name="amount") for d in active),
            field_name="total_paid",
        )
        balances = self._farmer_payment_service.list_outstanding_balances(actor)
        total_outstanding = sum_money(
            (b["net_payable_balance"] for b in balances if b["net_payable_balance"] > 0),
            field_name="total_outstanding_payables",
        )
        return {
            "entries": len(active),
            "cancelled_count": len(raw_docs) - len(active),
            "total_paid": total_paid,
            "total_outstanding_payables": total_outstanding,
            "outstanding_farmers": [b for b in balances if b["net_payable_balance"] > 0],
            "records": [to_public_payment(d) for d in active],
        }

    def get_financial_report(
        self,
        actor: ActorContext | None,
        *,
        start_date: Any = None,
        end_date: Any = None,
    ) -> dict[str, Any]:
        """Combined Phase 3 financial, inventory valuation, and dues summary."""
        authorize(actor, Permission.REPORTS_READ, audit_service=self._audit, module="reports")
        assert self._finance_service is not None

        finance_summary = self._finance_service.get_financial_summary(
            actor,
            start_date=start_date,
            end_date=end_date,
        )
        inv_report = self.get_inventory_report(actor)
        purchase_report = self.get_feed_purchases_report(actor, start_date=start_date, end_date=end_date)
        feed_sales_report = self.get_feed_sales_report(actor, start_date=start_date, end_date=end_date)
        payments_report = self.get_farmer_payments_report(actor, start_date=start_date, end_date=end_date)

        return {
            "finance": finance_summary,
            "inventory": inv_report,
            "feed_purchases": purchase_report,
            "feed_sales": feed_sales_report,
            "farmer_payments": payments_report,
        }
