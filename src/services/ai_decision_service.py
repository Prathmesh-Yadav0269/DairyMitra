"""Grounded AI Decision Support service (advisory only; never auto-executes)."""

from collections import defaultdict
from decimal import Decimal
from typing import Any

from src.db.repositories.farmer_repo import FarmerRepository
from src.db.repositories.finance_repo import FinancialTransactionRepository
from src.db.repositories.inventory_repo import InventoryItemRepository
from src.db.repositories.milk_collection_repo import MilkCollectionRepository
from src.db.repositories.ml_repo import ForecastRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditService
from src.services.farmer_payment_service import FarmerPaymentService
from src.services.inventory_service import to_public_item
from src.services.milk_rate_service import round_currency


class AIDecisionService:
    """Generates evidence-backed operational recommendations requiring human approval."""

    def __init__(
        self,
        *,
        inventory_repo: InventoryItemRepository,
        collection_repo: MilkCollectionRepository,
        farmer_repo: FarmerRepository,
        finance_repo: FinancialTransactionRepository,
        forecast_repo: ForecastRepository,
        farmer_payment_service: FarmerPaymentService,
        audit_service: AuditService,
    ) -> None:
        self._inventory = inventory_repo
        self._collections = collection_repo
        self._farmers = farmer_repo
        self._finance = finance_repo
        self._forecasts = forecast_repo
        self._payment_service = farmer_payment_service
        self._audit = audit_service

    def get_recommendations(self, actor: ActorContext | None) -> dict[str, Any]:
        """Analyze real records & latest forecasts to emit traceable recommendations."""
        authorize(
            actor,
            Permission.AI_RECOMMENDATIONS_READ,
            audit_service=self._audit,
            module="ai_recommendations",
        )
        recommendations: list[dict[str, Any]] = []

        # 1. Inventory Replenishment (Low stock + optional Feed Demand forecast)
        inv_items = [to_public_item(d) for d in self._inventory.search(is_active=True, limit=1000)]
        low_items = [i for i in inv_items if i["is_low_stock"]]
        for item in low_items:
            shortfall = max(0.0, round(item["min_stock_level"] - item["current_stock"], 2))
            recommendations.append(
                {
                    "category": "INVENTORY_REPLENISHMENT",
                    "priority": "HIGH" if item["current_stock"] <= 0 else "MEDIUM",
                    "title": f"Replenish {item['name']} ({item['item_code']})",
                    "kind": "RECOMMENDATION",
                    "requires_human_approval": True,
                    "fact_evidence": {
                        "current_stock": item["current_stock"],
                        "min_stock_level": item["min_stock_level"],
                        "unit": item["unit"],
                    },
                    "why": (
                        f"Current stock ({item['current_stock']} {item['unit']}) is at or below "
                        f"configured minimum threshold ({item['min_stock_level']} {item['unit']})."
                    ),
                    "suggested_action": (
                        f"Review supplier quotes and approve a purchase order of at least "
                        f"{max(shortfall, item['min_stock_level'])} {item['unit']}."
                    ),
                }
            )

        # 2. Milk Collection Pattern & Quality Shifts (recent vs prior chronological half)
        colls = [
            c for c in self._collections.search(limit=5000)
            if c.get("status") != "VOIDED"
        ]
        if len(colls) >= 4:
            daily_liters: dict[str, float] = defaultdict(float)
            daily_fat_num: dict[str, float] = defaultdict(float)
            for c in colls:
                qty = float(c["quantity_liters"])
                daily_liters[c["collection_date"]] += qty
                daily_fat_num[c["collection_date"]] += qty * float(c["fat_percent"])

            sorted_days = sorted(daily_liters.keys())
            if len(sorted_days) >= 4:
                mid = len(sorted_days) // 2
                early_days, recent_days = sorted_days[:mid], sorted_days[mid:]
                early_avg = sum(daily_liters[d] for d in early_days) / len(early_days)
                recent_avg = sum(daily_liters[d] for d in recent_days) / len(recent_days)
                if early_avg > 0:
                    pct = (recent_avg - early_avg) / early_avg * 100.0
                    if abs(pct) >= 15.0:
                        direction = "increase" if pct > 0 else "drop"
                        recommendations.append(
                            {
                                "category": "MILK_COLLECTION_TREND",
                                "priority": "HIGH" if pct <= -20.0 else "MEDIUM",
                                "title": f"Significant Milk Collection {direction.title()} ({pct:+.1f}%)",
                                "kind": "FACT_AND_RECOMMENDATION",
                                "requires_human_approval": True,
                                "fact_evidence": {
                                    "early_period": f"{early_days[0]}..{early_days[-1]}",
                                    "early_avg_liters_per_day": round(early_avg, 2),
                                    "recent_period": f"{recent_days[0]}..{recent_days[-1]}",
                                    "recent_avg_liters_per_day": round(recent_avg, 2),
                                    "change_percent": round(pct, 2),
                                },
                                "why": (
                                    f"Daily average milk intake shifted from {early_avg:.2f} L to "
                                    f"{recent_avg:.2f} L ({pct:+.1f}%)."
                                ),
                                "suggested_action": (
                                    "Investigate route/seasonal supply changes and adjust chilling & sales capacity."
                                ),
                            }
                        )

                early_fat_avg = sum(daily_fat_num[d] for d in early_days) / max(1e-6, sum(daily_liters[d] for d in early_days))
                recent_fat_avg = sum(daily_fat_num[d] for d in recent_days) / max(1e-6, sum(daily_liters[d] for d in recent_days))
                if early_fat_avg - recent_fat_avg >= 0.3:
                    recommendations.append(
                        {
                            "category": "MILK_QUALITY_ALERT",
                            "priority": "MEDIUM",
                            "title": "Weighted Average FAT% Declined",
                            "kind": "FACT_AND_RECOMMENDATION",
                            "requires_human_approval": True,
                            "fact_evidence": {
                                "early_avg_fat_percent": round(early_fat_avg, 2),
                                "recent_avg_fat_percent": round(recent_fat_avg, 2),
                            },
                            "why": (
                                f"Weighted FAT% dropped from {early_fat_avg:.2f}% to {recent_fat_avg:.2f}%."
                            ),
                            "suggested_action": "Verify milk testing calibration and review feed nutrition availability.",
                        }
                    )

        # 3. Farmer-level Supply Drop Alerts (>= 25% drop when farmer has >= 4 days)
        farmer_daily: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        farmer_meta: dict[str, tuple[str, str]] = {}
        for c in colls:
            fid = str(c["farmer_id"])
            farmer_daily[fid][c["collection_date"]] += float(c["quantity_liters"])
            farmer_meta[fid] = (c["farmer_code"], c["farmer_name"])

        for fid, dmap in farmer_daily.items():
            fdays = sorted(dmap.keys())
            if len(fdays) >= 4:
                mid = len(fdays) // 2
                early_a = sum(dmap[d] for d in fdays[:mid]) / mid
                recent_a = sum(dmap[d] for d in fdays[mid:]) / (len(fdays) - mid)
                if early_a > 0 and ((recent_a - early_a) / early_a * 100.0) <= -25.0:
                    drop_pct = (recent_a - early_a) / early_a * 100.0
                    fcode, fname = farmer_meta[fid]
                    recommendations.append(
                        {
                            "category": "FARMER_SUPPLY_DROP",
                            "priority": "MEDIUM",
                            "title": f"Supply Drop for {fname} ({fcode})",
                            "kind": "FACT_AND_RECOMMENDATION",
                            "requires_human_approval": True,
                            "fact_evidence": {
                                "farmer_code": fcode,
                                "early_avg_liters": round(early_a, 2),
                                "recent_avg_liters": round(recent_a, 2),
                                "change_percent": round(drop_pct, 2),
                            },
                            "why": f"Farmer {fcode} average daily supply fell {drop_pct:.1f}%.",
                            "suggested_action": "Assign field staff to check cattle health, feed supply, or delivery issues.",
                        }
                    )

        # 4. Financial Anomaly / Liquidity Check
        fin_txs = [t for t in self._finance.search(limit=5000) if t.get("status") != "CANCELLED"]
        total_inc = sum((Decimal(str(t["amount"])) for t in fin_txs if t["tx_type"] == "INCOME"), Decimal("0.00"))
        total_exp = sum((Decimal(str(t["amount"])) for t in fin_txs if t["tx_type"] == "EXPENSE"), Decimal("0.00"))
        net_bal = round_currency(total_inc - total_exp)

        balances = self._payment_service.list_outstanding_balances(actor, only_with_dues=True)
        total_dues = sum((Decimal(str(b["net_payable_balance"])) for b in balances), Decimal("0.00"))

        if fin_txs and net_bal < 0:
            recommendations.append(
                {
                    "category": "FINANCIAL_ANOMALY",
                    "priority": "HIGH",
                    "title": "Negative Net Financial Balance",
                    "kind": "FACT_AND_RECOMMENDATION",
                    "requires_human_approval": True,
                    "fact_evidence": {
                        "total_income": float(round_currency(total_inc)),
                        "total_expense": float(round_currency(total_exp)),
                        "net_balance": float(net_bal),
                    },
                    "why": f"Recorded expenses ({total_exp}) exceed recorded income ({total_inc}).",
                    "suggested_action": "Review expense categories and outstanding milk/feed receivables before new disbursements.",
                }
            )
        if total_dues > 0 and net_bal < total_dues:
            recommendations.append(
                {
                    "category": "PAYABLES_COVERAGE",
                    "priority": "MEDIUM",
                    "title": "Farmer Payables Exceed Current Net Cash/Bank Balance",
                    "kind": "FACT_AND_RECOMMENDATION",
                    "requires_human_approval": True,
                    "fact_evidence": {
                        "net_balance": float(net_bal),
                        "outstanding_farmer_dues": float(round_currency(total_dues)),
                    },
                    "why": f"Outstanding farmer dues ({total_dues}) exceed current net recorded balance ({net_bal}).",
                    "suggested_action": "Schedule milk sale receivable collections prior to full settlement runs.",
                }
            )

        # 5. Forecast-Based Planning Summary (clearly labeled PREDICTION)
        latest_milk_fc = self._forecasts.list_forecasts(target_domain="MILK_COLLECTION_VOLUME", limit=1)
        if latest_milk_fc:
            fc = latest_milk_fc[0]
            preds = fc.get("predictions", [])
            if preds:
                avg_pred = round(sum(p["predicted_value"] for p in preds) / len(preds), 2)
                recommendations.append(
                    {
                        "category": "FORECAST_PLANNING",
                        "priority": "INFO",
                        "title": f"Milk Intake Forecast ({len(preds)}-Day Horizon)",
                        "kind": "PREDICTION",
                        "requires_human_approval": True,
                        "fact_evidence": {
                            "forecast_ref": fc["forecast_ref"],
                            "model_type": fc["model_type"],
                            "avg_predicted_daily_liters": avg_pred,
                            "training_range": fc.get("training_date_range"),
                        },
                        "why": f"Active forecast model predicts ~{avg_pred} L/day over the next {len(preds)} days.",
                        "suggested_action": "Plan cold-chain storage and dispatch contracts around forecasted intake.",
                    }
                )

        return {
            "advisory_only": True,
            "auto_execution_enabled": False,
            "data_status": "SUFFICIENT" if (colls or inv_items or fin_txs) else "INSUFFICIENT_DATA",
            "recommendation_count": len(recommendations),
            "recommendations": recommendations,
        }
