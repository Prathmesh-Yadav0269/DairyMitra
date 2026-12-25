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
        amt = Decimal(str(rec["total_amount"]))
        fat = Decimal(str(rec["fat_percent"]))
        snf = Decimal(str(rec["snf_percent"]))
        total_qty += qty
        total_amt += amt
        weighted_fat += qty * fat
        weighted_snf += qty * snf

    avg_fat = float(round_currency(weighted_fat / total_qty)) if total_qty > 0 else 0.0
    avg_snf = float(round_currency(weighted_snf / total_qty)) if total_qty > 0 else 0.0
    return {
        "entries": len(records),
        "total_quantity_liters": float(round_currency(total_qty)),
        "total_amount": float(round_currency(total_amt)),
        "weighted_avg_fat": avg_fat,
        "weighted_avg_snf": avg_snf,
    }


def _aggregate_sales_group(records: list[dict[str, Any]]) -> dict[str, Any]:
    total_qty = Decimal("0.00")
    total_amt = Decimal("0.00")
    for rec in records:
        total_qty += Decimal(str(rec["quantity_liters"]))
        total_amt += Decimal(str(rec["total_amount"]))
    avg_rate = float(round_currency(total_amt / total_qty)) if total_qty > 0 else 0.0
    return {
        "entries": len(records),
        "total_quantity_liters": float(round_currency(total_qty)),
        "total_amount": float(round_currency(total_amt)),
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

        agg_date = self._collections.aggregate_grouped(
            group_id="$collection_date",
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
            include_voided_count=True,
        )
        agg_type = self._collections.aggregate_grouped(
            group_id="$milk_type",
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
        )
        agg_farmer = self._collections.aggregate_grouped(
            group_id={
                "farmer_id": "$farmer_id",
                "farmer_code": "$farmer_code",
                "farmer_name": "$farmer_name",
            },
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
        )

        def _row_to_coll_metrics(r: dict[str, Any]) -> dict[str, Any]:
            liters = Decimal(str(r["total_liters"]))
            amt = Decimal(str(r["total_amount"]))
            w_fat = Decimal(str(r["w_fat"]))
            w_snf = Decimal(str(r["w_snf"]))
            return {
                "entries": int(r["entries"]),
                "total_quantity_liters": float(round_currency(liters)),
                "total_amount": float(round_currency(amt)),
                "weighted_avg_fat": float(round_currency(w_fat / liters)) if liters > 0 else 0.0,
                "weighted_avg_snf": float(round_currency(w_snf / liters)) if liters > 0 else 0.0,
            }

        tot_entries = sum(int(r["entries"]) for r in agg_date["rows"])
        tot_liters = sum((Decimal(str(r["total_liters"])) for r in agg_date["rows"]), Decimal("0.00"))
        tot_amount = sum((Decimal(str(r["total_amount"])) for r in agg_date["rows"]), Decimal("0.00"))
        tot_w_fat = sum((Decimal(str(r["w_fat"])) for r in agg_date["rows"]), Decimal("0.00"))
        tot_w_snf = sum((Decimal(str(r["w_snf"])) for r in agg_date["rows"]), Decimal("0.00"))

        overall = {
            "entries": tot_entries,
            "total_quantity_liters": float(round_currency(tot_liters)),
            "total_amount": float(round_currency(tot_amount)),
            "weighted_avg_fat": float(round_currency(tot_w_fat / tot_liters)) if tot_liters > 0 else 0.0,
            "weighted_avg_snf": float(round_currency(tot_w_snf / tot_liters)) if tot_liters > 0 else 0.0,
        }

        return {
            "overall": overall,
            "voided_count": int(agg_date.get("voided_count", 0)),
            "daily": [
                {"collection_date": r["_id"], **_row_to_coll_metrics(r)}
                for r in sorted(agg_date["rows"], key=lambda x: x["_id"], reverse=True)
            ],
            "by_milk_type": [
                {"milk_type": r["_id"], **_row_to_coll_metrics(r)}
                for r in sorted(agg_type["rows"], key=lambda x: x["_id"])
            ],
            "by_farmer": [
                {
                    "farmer_id": str(r["_id"]["farmer_id"]),
                    "farmer_code": r["_id"]["farmer_code"],
                    "farmer_name": r["_id"]["farmer_name"],
                    **_row_to_coll_metrics(r),
                }
                for r in sorted(agg_farmer["rows"], key=lambda x: x["_id"]["farmer_code"])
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

        agg_date = self._sales.aggregate_grouped(
            group_id="$sale_date",
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
            include_cancelled_count=True,
        )
        agg_type = self._sales.aggregate_grouped(
            group_id="$milk_type",
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
        )

        def _row_to_sale_metrics(r: dict[str, Any]) -> dict[str, Any]:
            liters = Decimal(str(r["total_liters"]))
            amt = Decimal(str(r["total_amount"]))
            return {
                "entries": int(r["entries"]),
                "total_quantity_liters": float(round_currency(liters)),
                "total_amount": float(round_currency(amt)),
                "weighted_avg_rate": float(round_currency(amt / liters)) if liters > 0 else 0.0,
            }

        tot_entries = sum(int(r["entries"]) for r in agg_date["rows"])
        tot_liters = sum((Decimal(str(r["total_liters"])) for r in agg_date["rows"]), Decimal("0.00"))
        tot_amount = sum((Decimal(str(r["total_amount"])) for r in agg_date["rows"]), Decimal("0.00"))

        return {
            "overall": {
                "entries": tot_entries,
                "total_quantity_liters": float(round_currency(tot_liters)),
                "total_amount": float(round_currency(tot_amount)),
                "weighted_avg_rate": float(round_currency(tot_amount / tot_liters)) if tot_liters > 0 else 0.0,
            },
            "cancelled_count": int(agg_date.get("cancelled_count", 0)),
            "daily": [
                {"sale_date": r["_id"], **_row_to_sale_metrics(r)}
                for r in sorted(agg_date["rows"], key=lambda x: x["_id"], reverse=True)
            ],
            "by_milk_type": [
                {"milk_type": r["_id"], **_row_to_sale_metrics(r)}
                for r in sorted(agg_type["rows"], key=lambda x: x["_id"])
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
        summary = self._inventory.aggregate_summary(category=clean_cat)
        items = [to_public_item(doc) for batch in self._inventory.iter_batched(category=clean_cat, batch_size=500) for doc in batch]
        low_stock_items = [item for item in items if item["is_low_stock"]]
        return {
            "total_items": summary["total_items"],
            "active_items": summary["active_items"],
            "low_stock_count": summary["low_stock_count"],
            "total_valuation": float(round_currency(Decimal(str(summary["total_valuation"])))),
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
        agg = self._feed_purchases.aggregate_summary(start_date=clean_start, end_date=clean_end)
        docs = self._feed_purchases.search(start_date=clean_start, end_date=clean_end, limit=2000)
        return {
            "entries": agg["entries"],
            "total_quantity": float(round_currency(Decimal(str(agg["total_quantity"])))),
            "total_amount": float(round_currency(Decimal(str(agg["total_amount"])))),
            "paid_amount": float(round_currency(Decimal(str(agg["paid_amount"])))),
            "credit_amount": float(round_currency(Decimal(str(agg["credit_amount"])))),
            "records": [to_public_purchase(d) for d in docs],
            "records_displayed": len(docs),
            "records_truncated": len(docs) < agg["entries"],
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
        agg = self._feed_sales.aggregate_summary(start_date=clean_start, end_date=clean_end)
        raw_docs = self._feed_sales.search(start_date=clean_start, end_date=clean_end, limit=2000)
        active = [d for d in raw_docs if d.get("status") != "CANCELLED"]
        return {
            "entries": agg["entries"],
            "cancelled_count": agg["cancelled_count"],
            "total_quantity": float(round_currency(Decimal(str(agg["total_quantity"])))),
            "total_amount": float(round_currency(Decimal(str(agg["total_amount"])))),
            "total_collected": float(round_currency(Decimal(str(agg["total_collected"])))),
            "total_credit_due": float(round_currency(Decimal(str(agg["total_credit_due"])))),
            "records": [to_public_feed_sale(d) for d in active],
            "records_displayed": len(active),
            "records_truncated": len(active) < agg["entries"],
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
        agg = self._payments.aggregate_summary(start_date=clean_start, end_date=clean_end)
        raw_docs = self._payments.search(start_date=clean_start, end_date=clean_end, limit=2000)
        active = [d for d in raw_docs if d.get("status") != "CANCELLED"]
        balances = self._farmer_payment_service.list_outstanding_balances(actor)
        total_outstanding = sum(
            (Decimal(str(b["net_payable_balance"])) for b in balances if b["net_payable_balance"] > 0),
            Decimal("0.00"),
        )
        return {
            "entries": agg["entries"],
            "cancelled_count": agg["cancelled_count"],
            "total_paid": float(round_currency(Decimal(str(agg["total_paid"])))),
            "total_outstanding_payables": float(round_currency(total_outstanding)),
            "outstanding_farmers": [b for b in balances if b["net_payable_balance"] > 0],
            "records": [to_public_payment(d) for d in active],
            "records_displayed": len(active),
            "records_truncated": len(active) < agg["entries"],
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
