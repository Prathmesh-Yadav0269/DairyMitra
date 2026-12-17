"""Historical data analytics and operational dashboard aggregation service."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

from src.core.exceptions import ValidationError
from src.core.validators import require_non_empty_str, validate_date_str, validate_milk_type
from src.db.repositories.farmer_payment_repo import FarmerPaymentRepository
from src.db.repositories.farmer_repo import FarmerRepository
from src.db.repositories.feed_purchase_repo import FeedPurchaseRepository
from src.db.repositories.feed_sale_repo import FeedSaleRepository
from src.db.repositories.finance_repo import FinancialTransactionRepository
from src.db.repositories.inventory_repo import InventoryItemRepository, StockMovementRepository
from src.db.repositories.milk_collection_repo import MilkCollectionRepository
from src.db.repositories.milk_sale_repo import MilkSaleRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditService
from src.services.farmer_payment_service import FarmerPaymentService
from src.services.inventory_service import to_public_item
from src.services.milk_rate_service import round_currency

_GRANULARITIES = {"daily", "weekly", "monthly", "yearly"}


def _bucket_date(date_str: str, granularity: str) -> str:
    dt = date.fromisoformat(date_str)
    if granularity == "daily":
        return date_str
    if granularity == "weekly":
        iso_year, iso_week, _ = dt.isocalendar()
        return f"{iso_year}-W{iso_week:02d}"
    if granularity == "monthly":
        return f"{dt.year:04d}-{dt.month:02d}"
    return f"{dt.year:04d}"


def _validate_filters(
    start_date: Any,
    end_date: Any,
    granularity: str,
    milk_type: str | None,
) -> tuple[str | None, str | None, str, str | None]:
    clean_start = validate_date_str(start_date, "start_date") if start_date else None
    clean_end = validate_date_str(end_date, "end_date") if end_date else None
    if clean_start and clean_end and clean_start > clean_end:
        raise ValidationError("Start date cannot be after end date.", field="start_date")
    clean_gran = require_non_empty_str(granularity, "granularity").lower()
    if clean_gran not in _GRANULARITIES:
        raise ValidationError("Granularity must be daily, weekly, monthly, or yearly.", field="granularity")
    clean_milk = validate_milk_type(milk_type) if milk_type else None
    return clean_start, clean_end, clean_gran, clean_milk


class AnalyticsService:
    """Computes real historical trends, comparisons, and dashboard KPIs."""

    def __init__(
        self,
        *,
        farmer_repo: FarmerRepository,
        collection_repo: MilkCollectionRepository,
        milk_sale_repo: MilkSaleRepository,
        inventory_repo: InventoryItemRepository,
        movement_repo: StockMovementRepository,
        feed_purchase_repo: FeedPurchaseRepository,
        feed_sale_repo: FeedSaleRepository,
        payment_repo: FarmerPaymentRepository,
        finance_repo: FinancialTransactionRepository,
        farmer_payment_service: FarmerPaymentService,
        audit_service: AuditService,
    ) -> None:
        self._farmers = farmer_repo
        self._collections = collection_repo
        self._milk_sales = milk_sale_repo
        self._inventory = inventory_repo
        self._movements = movement_repo
        self._purchases = feed_purchase_repo
        self._feed_sales = feed_sale_repo
        self._payments = payment_repo
        self._finance = finance_repo
        self._payment_service = farmer_payment_service
        self._audit = audit_service

    def get_dashboard_analytics(
        self,
        actor: ActorContext | None,
        *,
        start_date: Any = None,
        end_date: Any = None,
        granularity: str = "daily",
        milk_type: str | None = None,
    ) -> dict[str, Any]:
        """Compute comprehensive multi-module analytics from actual stored records."""
        authorize(actor, Permission.ANALYTICS_READ, audit_service=self._audit, module="analytics")
        clean_start, clean_end, clean_gran, clean_milk = _validate_filters(
            start_date, end_date, granularity, milk_type
        )

        # 1. Farmers
        all_farmers = self._farmers.search(limit=5000)
        active_farmers = sum(1 for f in all_farmers if f.get("is_active", False))

        # 2. Milk Collections
        raw_coll = self._collections.search(
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
            limit=10000,
        )
        collections = [c for c in raw_coll if c.get("status") != "VOIDED"]

        coll_by_period: dict[str, dict[str, Decimal | int]] = defaultdict(
            lambda: {
                "entries": 0,
                "liters": Decimal("0.00"),
                "amount": Decimal("0.00"),
                "w_fat": Decimal("0.00"),
                "w_snf": Decimal("0.00"),
            }
        )
        coll_by_shift: dict[str, dict[str, Decimal | int]] = defaultdict(
            lambda: {
                "entries": 0,
                "liters": Decimal("0.00"),
                "amount": Decimal("0.00"),
                "w_fat": Decimal("0.00"),
                "w_snf": Decimal("0.00"),
            }
        )
        coll_by_type: dict[str, dict[str, Decimal | int]] = defaultdict(
            lambda: {
                "entries": 0,
                "liters": Decimal("0.00"),
                "amount": Decimal("0.00"),
                "w_fat": Decimal("0.00"),
                "w_snf": Decimal("0.00"),
            }
        )
        coll_by_farmer: dict[tuple[str, str, str], dict[str, Decimal | int]] = defaultdict(
            lambda: {
                "entries": 0,
                "liters": Decimal("0.00"),
                "amount": Decimal("0.00"),
                "w_fat": Decimal("0.00"),
                "w_snf": Decimal("0.00"),
            }
        )

        total_coll_liters = Decimal("0.00")
        total_coll_amount = Decimal("0.00")
        total_w_fat = Decimal("0.00")
        total_w_snf = Decimal("0.00")

        for c in collections:
            qty = Decimal(str(c["quantity_liters"]))
            amt = Decimal(str(c["total_amount"]))
            fat = Decimal(str(c["fat_percent"]))
            snf = Decimal(str(c["snf_percent"]))
            bucket = _bucket_date(c["collection_date"], clean_gran)

            total_coll_liters += qty
            total_coll_amount += amt
            total_w_fat += qty * fat
            total_w_snf += qty * snf

            for grp in (
                coll_by_period[bucket],
                coll_by_shift[c["shift"]],
                coll_by_type[c["milk_type"]],
                coll_by_farmer[(str(c["farmer_id"]), c["farmer_code"], c["farmer_name"])],
            ):
                grp["entries"] = int(grp["entries"]) + 1
                grp["liters"] = Decimal(grp["liters"]) + qty
                grp["amount"] = Decimal(grp["amount"]) + amt
                grp["w_fat"] = Decimal(grp["w_fat"]) + (qty * fat)
                grp["w_snf"] = Decimal(grp["w_snf"]) + (qty * snf)

        def _finalize_coll(grp: dict[str, Any]) -> dict[str, Any]:
            liters = Decimal(grp["liters"])
            return {
                "entries": int(grp["entries"]),
                "liters": float(round_currency(liters)),
                "amount": float(round_currency(Decimal(grp["amount"]))),
                "avg_fat": float(round_currency(Decimal(grp["w_fat"]) / liters)) if liters > 0 else 0.0,
                "avg_snf": float(round_currency(Decimal(grp["w_snf"]) / liters)) if liters > 0 else 0.0,
            }

        collection_trends = [
            {"period": p, **_finalize_coll(g)} for p, g in sorted(coll_by_period.items())
        ]
        shift_comparison = [
            {"shift": s, **_finalize_coll(g)} for s, g in sorted(coll_by_shift.items())
        ]
        milk_type_analysis = [
            {"milk_type": m, **_finalize_coll(g)} for m, g in sorted(coll_by_type.items())
        ]
        farmer_production = []
        for (fid, fcode, fname), g in sorted(
            coll_by_farmer.items(), key=lambda x: Decimal(x[1]["liters"]), reverse=True
        ):
            fin = _finalize_coll(g)
            share = (
                float(round_currency((Decimal(str(fin["liters"])) / total_coll_liters) * Decimal("100")))
                if total_coll_liters > 0
                else 0.0
            )
            farmer_production.append(
                {
                    "farmer_id": fid,
                    "farmer_code": fcode,
                    "farmer_name": fname,
                    "share_percent": share,
                    **fin,
                }
            )

        # 3. Milk Sales Trends
        raw_msales = self._milk_sales.search(
            milk_type=clean_milk,
            start_date=clean_start,
            end_date=clean_end,
            limit=10000,
        )
        milk_sales = [s for s in raw_msales if s.get("status") != "CANCELLED"]
        msales_by_period: dict[str, dict[str, Decimal | int]] = defaultdict(
            lambda: {"entries": 0, "liters": Decimal("0.00"), "amount": Decimal("0.00")}
        )
        total_msale_liters = Decimal("0.00")
        total_msale_amount = Decimal("0.00")
        for s in milk_sales:
            qty = Decimal(str(s["quantity_liters"]))
            amt = Decimal(str(s["total_amount"]))
            total_msale_liters += qty
            total_msale_amount += amt
            b = _bucket_date(s["sale_date"], clean_gran)
            msales_by_period[b]["entries"] = int(msales_by_period[b]["entries"]) + 1
            msales_by_period[b]["liters"] = Decimal(msales_by_period[b]["liters"]) + qty
            msales_by_period[b]["amount"] = Decimal(msales_by_period[b]["amount"]) + amt

        milk_sales_trends = [
            {
                "period": p,
                "entries": int(g["entries"]),
                "liters": float(round_currency(Decimal(g["liters"]))),
                "amount": float(round_currency(Decimal(g["amount"]))),
            }
            for p, g in sorted(msales_by_period.items())
        ]

        # 4. Inventory, Movements, Feed Purchases & Feed Sales
        inv_docs = self._inventory.search(limit=2000)
        inv_items = [to_public_item(d) for d in inv_docs]
        low_stock_items = [i for i in inv_items if i["is_low_stock"]]
        total_inv_val = sum((Decimal(str(i["stock_value"])) for i in inv_items if i["is_active"]), Decimal("0.00"))

        movements = self._movements.list_movements(start_date=clean_start, end_date=clean_end, limit=5000)
        feed_consumption_by_period: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for mv in movements:
            if mv.get("movement_type") == "FEED_SALE_OUT":
                b = _bucket_date(mv["movement_date"], clean_gran)
                feed_consumption_by_period[b] += abs(Decimal(str(mv["quantity_delta"])))

        purchases = self._purchases.search(start_date=clean_start, end_date=clean_end, limit=5000)
        pur_by_period: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        total_purchase_amt = Decimal("0.00")
        for p in purchases:
            amt = Decimal(str(p["total_amount"]))
            total_purchase_amt += amt
            pur_by_period[_bucket_date(p["purchase_date"], clean_gran)] += amt

        raw_fsales = self._feed_sales.search(start_date=clean_start, end_date=clean_end, limit=5000)
        feed_sales = [fs for fs in raw_fsales if fs.get("status") != "CANCELLED"]
        fsale_by_period: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        total_fsale_amt = Decimal("0.00")
        for fs in feed_sales:
            amt = Decimal(str(fs["total_amount"]))
            total_fsale_amt += amt
            fsale_by_period[_bucket_date(fs["sale_date"], clean_gran)] += amt

        all_feed_periods = sorted(
            set(feed_consumption_by_period) | set(pur_by_period) | set(fsale_by_period)
        )
        feed_trends = [
            {
                "period": p,
                "feed_consumed_qty": float(round_currency(feed_consumption_by_period[p])),
                "feed_purchases_amount": float(round_currency(pur_by_period[p])),
                "feed_sales_amount": float(round_currency(fsale_by_period[p])),
            }
            for p in all_feed_periods
        ]

        # 5. Farmer Payments & Financial Trends
        raw_payments = self._payments.search(start_date=clean_start, end_date=clean_end, limit=5000)
        payments = [py for py in raw_payments if py.get("status") != "CANCELLED"]
        pay_by_period: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        total_payments_amt = Decimal("0.00")
        for py in payments:
            amt = Decimal(str(py["amount"]))
            total_payments_amt += amt
            pay_by_period[_bucket_date(py["payment_date"], clean_gran)] += amt

        payment_trends = [
            {"period": p, "amount_paid": float(round_currency(v))}
            for p, v in sorted(pay_by_period.items())
        ]

        balances = self._payment_service.list_outstanding_balances(actor)
        total_outstanding = sum(
            (Decimal(str(b["net_payable_balance"])) for b in balances if b["net_payable_balance"] > 0),
            Decimal("0.00"),
        )

        raw_fin = self._finance.search(start_date=clean_start, end_date=clean_end, limit=10000)
        fin_active = [tx for tx in raw_fin if tx.get("status") != "CANCELLED"]
        fin_by_period: dict[str, dict[str, Decimal]] = defaultdict(
            lambda: {"income": Decimal("0.00"), "expense": Decimal("0.00")}
        )
        total_income = Decimal("0.00")
        total_expense = Decimal("0.00")
        for tx in fin_active:
            amt = Decimal(str(tx["amount"]))
            b = _bucket_date(tx["transaction_date"], clean_gran)
            if tx["tx_type"] == "INCOME":
                total_income += amt
                fin_by_period[b]["income"] += amt
            else:
                total_expense += amt
                fin_by_period[b]["expense"] += amt

        financial_trends = [
            {
                "period": p,
                "income": float(round_currency(vals["income"])),
                "expense": float(round_currency(vals["expense"])),
                "net": float(round_currency(vals["income"] - vals["expense"])),
            }
            for p, vals in sorted(fin_by_period.items())
        ]

        # 6. Period Comparison (first half vs second half of collection trends)
        comparison: dict[str, Any] = {"has_sufficient_data": False}
        if len(collection_trends) >= 2:
            mid = len(collection_trends) // 2
            first_half = collection_trends[:mid]
            second_half = collection_trends[mid:]
            first_avg = sum(x["liters"] for x in first_half) / len(first_half)
            second_avg = sum(x["liters"] for x in second_half) / len(second_half)
            pct_change = ((second_avg - first_avg) / first_avg * 100.0) if first_avg > 0 else 0.0
            comparison = {
                "has_sufficient_data": True,
                "early_window_avg_liters": round(first_avg, 2),
                "recent_window_avg_liters": round(second_avg, 2),
                "change_percent": round(pct_change, 2),
            }

        distinct_collection_days = len({c["collection_date"] for c in collections})
        return {
            "has_sufficient_data": len(collections) > 0 or len(milk_sales) > 0 or len(fin_active) > 0,
            "data_coverage": {
                "distinct_collection_days": distinct_collection_days,
                "collection_records": len(collections),
                "milk_sale_records": len(milk_sales),
                "financial_records": len(fin_active),
            },
            "kpis": {
                "total_farmers": len(all_farmers),
                "active_farmers": active_farmers,
                "total_milk_collected_liters": float(round_currency(total_coll_liters)),
                "total_milk_collection_value": float(round_currency(total_coll_amount)),
                "avg_fat": float(round_currency(total_w_fat / total_coll_liters)) if total_coll_liters > 0 else 0.0,
                "avg_snf": float(round_currency(total_w_snf / total_coll_liters)) if total_coll_liters > 0 else 0.0,
                "total_milk_sold_liters": float(round_currency(total_msale_liters)),
                "total_milk_sales_revenue": float(round_currency(total_msale_amount)),
                "inventory_valuation": float(round_currency(total_inv_val)),
                "low_stock_count": len(low_stock_items),
                "total_feed_purchases": float(round_currency(total_purchase_amt)),
                "total_feed_sales": float(round_currency(total_fsale_amt)),
                "total_farmer_payments": float(round_currency(total_payments_amt)),
                "outstanding_farmer_dues": float(round_currency(total_outstanding)),
                "total_income": float(round_currency(total_income)),
                "total_expense": float(round_currency(total_expense)),
                "net_surplus": float(round_currency(total_income - total_expense)),
            },
            "collection_trends": collection_trends,
            "shift_comparison": shift_comparison,
            "milk_type_analysis": milk_type_analysis,
            "farmer_production": farmer_production,
            "milk_sales_trends": milk_sales_trends,
            "feed_trends": feed_trends,
            "low_stock_items": low_stock_items,
            "payment_trends": payment_trends,
            "financial_trends": financial_trends,
            "period_comparison": comparison,
        }
