"""Read-only What-If Operational & Financial Simulation service."""

from decimal import Decimal
from typing import Any

from src.core.exceptions import ValidationError
from src.core.validators import validate_date_str, validate_decimal_range
from src.db.repositories.farmer_payment_repo import FarmerPaymentRepository
from src.db.repositories.feed_sale_repo import FeedSaleRepository
from src.db.repositories.finance_repo import FinancialTransactionRepository
from src.db.repositories.inventory_repo import InventoryItemRepository
from src.db.repositories.milk_collection_repo import MilkCollectionRepository
from src.db.repositories.milk_sale_repo import MilkSaleRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditService
from src.services.inventory_service import to_public_item
from src.services.milk_rate_service import round_currency


class SimulationService:
    """Runs non-persistent hypothetical simulations grounded in real baseline data."""

    def __init__(
        self,
        *,
        collection_repo: MilkCollectionRepository,
        milk_sale_repo: MilkSaleRepository,
        inventory_repo: InventoryItemRepository,
        feed_sale_repo: FeedSaleRepository,
        payment_repo: FarmerPaymentRepository,
        finance_repo: FinancialTransactionRepository,
        audit_service: AuditService,
    ) -> None:
        self._collections = collection_repo
        self._milk_sales = milk_sale_repo
        self._inventory = inventory_repo
        self._feed_sales = feed_sale_repo
        self._payments = payment_repo
        self._finance = finance_repo
        self._audit = audit_service

    def simulate_milk_economics(
        self,
        actor: ActorContext | None,
        *,
        volume_change_percent: Any = "0.0",
        collection_rate_change_percent: Any = "0.0",
        sale_rate_change_percent: Any = "0.0",
        start_date: Any = None,
        end_date: Any = None,
    ) -> dict[str, Any]:
        """Simulate impact of milk volume and rate changes on farmer payout & sales revenue."""
        authorize(actor, Permission.SIMULATIONS_RUN, audit_service=self._audit, module="simulations")
        vol_pct = validate_decimal_range(
            volume_change_percent, "volume_change_percent",
            min_value=Decimal("-90.00"), max_value=Decimal("500.00"), allow_zero=True,
        )
        coll_rate_pct = validate_decimal_range(
            collection_rate_change_percent, "collection_rate_change_percent",
            min_value=Decimal("-90.00"), max_value=Decimal("500.00"), allow_zero=True,
        )
        sale_rate_pct = validate_decimal_range(
            sale_rate_change_percent, "sale_rate_change_percent",
            min_value=Decimal("-90.00"), max_value=Decimal("500.00"), allow_zero=True,
        )
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")

        coll_agg = self._collections.aggregate_grouped(
            group_id=None,
            start_date=clean_start,
            end_date=clean_end,
        )
        sale_agg = self._milk_sales.aggregate_grouped(
            group_id=None,
            start_date=clean_start,
            end_date=clean_end,
        )
        coll_row = coll_agg["rows"][0] if coll_agg["rows"] else None
        sale_row = sale_agg["rows"][0] if sale_agg["rows"] else None

        base_coll_liters = Decimal(str(coll_row["total_liters"])) if coll_row else Decimal("0.00")
        base_farmer_payout = Decimal(str(coll_row["total_amount"])) if coll_row else Decimal("0.00")
        base_sale_liters = Decimal(str(sale_row["total_liters"])) if sale_row else Decimal("0.00")
        base_sale_rev = Decimal(str(sale_row["total_amount"])) if sale_row else Decimal("0.00")

        vol_mult = Decimal("1.00") + (vol_pct / Decimal("100.00"))
        coll_rate_mult = Decimal("1.00") + (coll_rate_pct / Decimal("100.00"))
        sale_rate_mult = Decimal("1.00") + (sale_rate_pct / Decimal("100.00"))

        sim_coll_liters = round_currency(base_coll_liters * vol_mult)
        sim_farmer_payout = round_currency(base_farmer_payout * vol_mult * coll_rate_mult)
        sim_sale_liters = round_currency(base_sale_liters * vol_mult)
        sim_sale_rev = round_currency(base_sale_rev * vol_mult * sale_rate_mult)

        return {
            "is_hypothetical": True,
            "simulation_type": "MILK_ECONOMICS",
            "production_data_modified": False,
            "assumptions": {
                "volume_change_percent": float(vol_pct),
                "collection_rate_change_percent": float(coll_rate_pct),
                "sale_rate_change_percent": float(sale_rate_pct),
                "period": {"start_date": clean_start, "end_date": clean_end},
            },
            "calculation_method": "Scales actual baseline milk collection payout and milk sales revenue multiplicatively by percentage shifts.",
            "baseline": {
                "collection_liters": float(round_currency(base_coll_liters)),
                "farmer_payout": float(round_currency(base_farmer_payout)),
                "milk_sale_liters": float(round_currency(base_sale_liters)),
                "milk_sale_revenue": float(round_currency(base_sale_rev)),
                "gross_milk_spread": float(round_currency(base_sale_rev - base_farmer_payout)),
            },
            "simulated": {
                "collection_liters": float(sim_coll_liters),
                "farmer_payout": float(sim_farmer_payout),
                "milk_sale_liters": float(sim_sale_liters),
                "milk_sale_revenue": float(sim_sale_rev),
                "gross_milk_spread": float(round_currency(sim_sale_rev - sim_farmer_payout)),
            },
        }

    def simulate_feed_inventory_impact(
        self,
        actor: ActorContext | None,
        *,
        demand_change_percent: Any = "0.0",
        purchase_price_change_percent: Any = "0.0",
        planning_days: int = 30,
    ) -> dict[str, Any]:
        """Simulate feed stock runway and inventory valuation under demand/price shifts."""
        authorize(actor, Permission.SIMULATIONS_RUN, audit_service=self._audit, module="simulations")
        demand_pct = validate_decimal_range(
            demand_change_percent, "demand_change_percent",
            min_value=Decimal("-90.00"), max_value=Decimal("500.00"), allow_zero=True,
        )
        price_pct = validate_decimal_range(
            purchase_price_change_percent, "purchase_price_change_percent",
            min_value=Decimal("-90.00"), max_value=Decimal("500.00"), allow_zero=True,
        )
        if not isinstance(planning_days, int) or isinstance(planning_days, bool) or not (1 <= planning_days <= 365):
            raise ValidationError("planning_days must be between 1 and 365.", field="planning_days")

        items = [to_public_item(d) for batch in self._inventory.iter_batched(is_active=True, batch_size=500) for d in batch]
        demand_agg = self._feed_sales.aggregate_demand_by_item()
        distinct_sale_days = int(demand_agg["distinct_sale_days"]) or 1
        demand_by_item: dict[str, Decimal] = {
            iid: Decimal(str(qty)) for iid, qty in demand_agg["by_item"].items()
        }

        demand_mult = Decimal("1.00") + (demand_pct / Decimal("100.00"))
        price_mult = Decimal("1.00") + (price_pct / Decimal("100.00"))

        base_val = Decimal("0.00")
        sim_val = Decimal("0.00")
        item_projections: list[dict[str, Any]] = []

        for item in items:
            stock = Decimal(str(item["current_stock"]))
            cost = Decimal(str(item["unit_cost"]))
            item_val = round_currency(stock * cost)
            sim_item_cost = round_currency(cost * price_mult)
            sim_item_val = round_currency(stock * sim_item_cost)
            base_val += item_val
            sim_val += sim_item_val

            total_sold = demand_by_item.get(item["id"], Decimal("0.00"))
            base_daily_demand = total_sold / Decimal(str(distinct_sale_days))
            sim_daily_demand = base_daily_demand * demand_mult
            projected_demand = round_currency(sim_daily_demand * Decimal(str(planning_days)))
            projected_end_stock = round_currency(stock - projected_demand)
            days_until_stockout = (
                float(round_currency(stock / sim_daily_demand)) if sim_daily_demand > 0 else None
            )

            item_projections.append(
                {
                    "item_code": item["item_code"],
                    "name": item["name"],
                    "current_stock": float(stock),
                    "baseline_daily_demand": float(round_currency(base_daily_demand)),
                    "simulated_daily_demand": float(round_currency(sim_daily_demand)),
                    "projected_horizon_demand": float(projected_demand),
                    "projected_shortfall": float(abs(projected_end_stock)) if projected_end_stock < 0 else 0.0,
                    "days_of_stock_remaining": days_until_stockout,
                    "simulated_unit_cost": float(sim_item_cost),
                    "simulated_valuation": float(sim_item_val),
                }
            )

        return {
            "is_hypothetical": True,
            "simulation_type": "FEED_INVENTORY",
            "production_data_modified": False,
            "assumptions": {
                "demand_change_percent": float(demand_pct),
                "purchase_price_change_percent": float(price_pct),
                "planning_days": planning_days,
                "historical_sale_days_observed": int(demand_agg["distinct_sale_days"]),
            },
            "calculation_method": "Estimates daily demand from actual feed sales per observed sale day and applies simulated demand & unit-cost multipliers.",
            "baseline_valuation": float(round_currency(base_val)),
            "simulated_valuation": float(round_currency(sim_val)),
            "item_projections": item_projections,
        }

    def simulate_financial_budget(
        self,
        actor: ActorContext | None,
        *,
        income_change_percent: Any = "0.0",
        expense_change_percent: Any = "0.0",
        start_date: Any = None,
        end_date: Any = None,
    ) -> dict[str, Any]:
        """Simulate income, operating expenses, and net surplus under percentage changes."""
        authorize(actor, Permission.SIMULATIONS_RUN, audit_service=self._audit, module="simulations")
        inc_pct = validate_decimal_range(
            income_change_percent, "income_change_percent",
            min_value=Decimal("-90.00"), max_value=Decimal("500.00"), allow_zero=True,
        )
        exp_pct = validate_decimal_range(
            expense_change_percent, "expense_change_percent",
            min_value=Decimal("-90.00"), max_value=Decimal("500.00"), allow_zero=True,
        )
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")

        fin_agg = self._finance.aggregate_grouped(start_date=clean_start, end_date=clean_end)
        base_inc = sum(
            (Decimal(str(r["total_amount"])) for r in fin_agg["rows"] if r["_id"]["tx_type"] == "INCOME"),
            Decimal("0.00"),
        )
        base_exp = sum(
            (Decimal(str(r["total_amount"])) for r in fin_agg["rows"] if r["_id"]["tx_type"] == "EXPENSE"),
            Decimal("0.00"),
        )

        sim_inc = round_currency(base_inc * (Decimal("1.00") + inc_pct / Decimal("100.00")))
        sim_exp = round_currency(base_exp * (Decimal("1.00") + exp_pct / Decimal("100.00")))

        return {
            "is_hypothetical": True,
            "simulation_type": "FINANCIAL_BUDGET",
            "production_data_modified": False,
            "assumptions": {
                "income_change_percent": float(inc_pct),
                "expense_change_percent": float(exp_pct),
                "period": {"start_date": clean_start, "end_date": clean_end},
            },
            "calculation_method": "Applies hypothetical percentage adjustments to actual recorded INCOME and EXPENSE totals.",
            "baseline": {
                "total_income": float(round_currency(base_inc)),
                "total_expense": float(round_currency(base_exp)),
                "net_balance": float(round_currency(base_inc - base_exp)),
            },
            "simulated": {
                "total_income": float(sim_inc),
                "total_expense": float(sim_exp),
                "net_balance": float(round_currency(sim_inc - sim_exp)),
            },
        }
