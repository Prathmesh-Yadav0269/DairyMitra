"""Time-aware ML forecasting and SHAP explainability service."""

from collections import defaultdict
from datetime import date, timedelta
import math
import secrets
from typing import Any

import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from src.core.exceptions import ValidationError
from src.core.validators import require_non_empty_str, validate_object_id
from src.db.repositories.base import utc_now
from src.db.repositories.feed_sale_repo import FeedSaleRepository
from src.db.repositories.finance_repo import FinancialTransactionRepository
from src.db.repositories.milk_collection_repo import MilkCollectionRepository
from src.db.repositories.ml_repo import ForecastRepository
from src.domain.money import from_decimal128
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize, has_permission
from src.services.audit_service import AuditOutcome, AuditService
from src.services.model_registry_service import ModelRegistryService

MIN_HISTORY_DAYS = 14
MIN_LAGS = 7

FORECAST_DOMAINS = (
    "MILK_COLLECTION_VOLUME",
    "FARMER_MILK_SUPPLY",
    "FEED_DEMAND",
    "NET_CASHFLOW",
)

FEATURE_LABELS: dict[str, str] = {
    "day_of_week": "Day of Week (0=Mon..6=Sun)",
    "day_of_month": "Day of Month (1..31)",
    "is_weekend": "Weekend Indicator",
    "month": "Calendar Month",
    "day_index": "Time Trend Index",
    "lag_1": "Previous Day Value (t-1)",
    "lag_2": "Two Days Prior Value (t-2)",
    "lag_3": "Three Days Prior Value (t-3)",
    "lag_7": "Same Weekday Prior Week (t-7)",
    "rolling_mean_3": "Trailing 3-Day Mean",
    "rolling_mean_7": "Trailing 7-Day Mean",
    "rolling_std_7": "Trailing 7-Day Volatility",
}

SHAP_CAUSATION_LIMITATION = (
    "SHAP values attribute model prediction variance to input features based on statistical "
    "associations in historical records. They do NOT prove real-world causation and degrade "
    "when historical data is sparse or operational regimes shift."
)


def _compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float | None]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(math.sqrt(mean_squared_error(y_true, y_pred)))
    non_zero = np.abs(y_true) > 1e-6
    mape = (
        float(np.mean(np.abs((y_true[non_zero] - y_pred[non_zero]) / y_true[non_zero])) * 100.0)
        if np.any(non_zero)
        else None
    )
    r2 = float(r2_score(y_true, y_pred)) if len(y_true) >= 2 and np.std(y_true) > 1e-9 else None
    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "mape_percent": round(mape, 2) if mape is not None else None,
        "r2": round(r2, 4) if r2 is not None else None,
    }


def _build_feature_row(
    target_date: date,
    day_index: int,
    history_values: list[float],
) -> dict[str, float]:
    """Build strictly causal features at target_date using ONLY history_values before target_date."""
    recent_3 = history_values[-3:]
    recent_7 = history_values[-7:]
    return {
        "day_of_week": float(target_date.weekday()),
        "day_of_month": float(target_date.day),
        "is_weekend": 1.0 if target_date.weekday() >= 5 else 0.0,
        "month": float(target_date.month),
        "day_index": float(day_index),
        "lag_1": float(history_values[-1]),
        "lag_2": float(history_values[-2]),
        "lag_3": float(history_values[-3]),
        "lag_7": float(history_values[-7]),
        "rolling_mean_3": float(np.mean(recent_3)),
        "rolling_mean_7": float(np.mean(recent_7)),
        "rolling_std_7": float(np.std(recent_7)),
    }


def _prepare_supervised_frame(
    dates: list[date],
    values: list[float],
) -> tuple[pd.DataFrame, np.ndarray, list[date]]:
    rows: list[dict[str, float]] = []
    targets: list[float] = []
    target_dates: list[date] = []
    for idx in range(MIN_LAGS, len(dates)):
        rows.append(_build_feature_row(dates[idx], idx, values[:idx]))
        targets.append(float(values[idx]))
        target_dates.append(dates[idx])
    return pd.DataFrame(rows), np.asarray(targets, dtype=float), target_dates


def _compute_shap_explanations(
    model_type: str,
    model: Any,
    X_train: pd.DataFrame,
    X_future: pd.DataFrame,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Compute global feature importances and per-day SHAP local attributions."""
    feature_names = list(X_train.columns)
    if model_type in ("RandomForestRegressor", "GradientBoostingRegressor"):
        explainer = shap.TreeExplainer(model)
        eval_shap = np.asarray(explainer.shap_values(X_train))
        future_shap = np.asarray(explainer.shap_values(X_future))
        expected_val = explainer.expected_value
    else:
        explainer = shap.LinearExplainer(model, X_train)
        eval_shap = np.asarray(explainer.shap_values(X_train))
        future_shap = np.asarray(explainer.shap_values(X_future))
        expected_val = explainer.expected_value

    if isinstance(expected_val, (list, np.ndarray)):
        base_val = float(np.asarray(expected_val).ravel()[0])
    else:
        base_val = float(expected_val)

    mean_abs = np.mean(np.abs(eval_shap), axis=0)
    total_imp = float(np.sum(mean_abs)) or 1.0
    global_importance = sorted(
        [
            {
                "feature": fname,
                "label": FEATURE_LABELS.get(fname, fname),
                "mean_abs_shap": round(float(mean_abs[i]), 4),
                "importance_percent": round(float(mean_abs[i] / total_imp * 100.0), 2),
            }
            for i, fname in enumerate(feature_names)
        ],
        key=lambda item: item["mean_abs_shap"],
        reverse=True,
    )

    local_explanations: list[dict[str, Any]] = []
    for row_idx in range(len(X_future)):
        row_shap = future_shap[row_idx]
        contributions = sorted(
            [
                {
                    "feature": fname,
                    "label": FEATURE_LABELS.get(fname, fname),
                    "feature_value": round(float(X_future.iloc[row_idx][fname]), 3),
                    "shap_contribution": round(float(row_shap[i]), 3),
                }
                for i, fname in enumerate(feature_names)
            ],
            key=lambda item: abs(item["shap_contribution"]),
            reverse=True,
        )
        local_explanations.append(
            {
                "base_value": round(base_val, 3),
                "top_factors": contributions[:4],
            }
        )
    return global_importance, local_explanations


class ForecastingService:
    """Trains time-aware ML forecasting models, evaluates baselines, and explains predictions."""

    def __init__(
        self,
        *,
        collection_repo: MilkCollectionRepository,
        feed_sale_repo: FeedSaleRepository,
        finance_repo: FinancialTransactionRepository,
        forecast_repo: ForecastRepository,
        model_registry: ModelRegistryService,
        audit_service: AuditService,
    ) -> None:
        self._collections = collection_repo
        self._feed_sales = feed_sale_repo
        self._finance = finance_repo
        self._forecasts = forecast_repo
        self._registry = model_registry
        self._audit = audit_service

    def _extract_daily_series(
        self,
        domain: str,
        *,
        farmer_id: str | None = None,
    ) -> tuple[list[date], list[float], bool]:
        """Aggregate actual non-voided/non-cancelled records into a sorted daily series."""
        daily_map: dict[str, float] = defaultdict(float)
        non_negative = True

        if domain == "MILK_COLLECTION_VOLUME":
            records = self._collections.search(limit=20000)
            for r in records:
                if r.get("status") != "VOIDED":
                    daily_map[r["collection_date"]] += float(r["quantity_liters"])
        elif domain == "FARMER_MILK_SUPPLY":
            if not farmer_id:
                raise ValidationError("farmer_id is required for FARMER_MILK_SUPPLY.", field="farmer_id")
            f_oid = validate_object_id(farmer_id, "farmer_id")
            records = self._collections.search(farmer_id=f_oid, limit=20000)
            for r in records:
                if r.get("status") != "VOIDED":
                    daily_map[r["collection_date"]] += float(r["quantity_liters"])
        elif domain == "FEED_DEMAND":
            records = self._feed_sales.search(limit=20000)
            for r in records:
                if r.get("status") != "CANCELLED":
                    daily_map[r["sale_date"]] += float(r["quantity"])
        elif domain == "NET_CASHFLOW":
            non_negative = False
            records = self._finance.search(limit=20000)
            for r in records:
                if r.get("status") != "CANCELLED":
                    amt = float(from_decimal128(r["amount"], field_name="amount"))
                    sign = 1.0 if r["tx_type"] == "INCOME" else -1.0
                    daily_map[r["transaction_date"]] += sign * amt
        else:
            raise ValidationError(f"Unsupported forecast domain '{domain}'.", field="target_domain")

        if not daily_map:
            return [], [], non_negative

        parsed_dates = sorted(date.fromisoformat(d) for d in daily_map)
        start_d, end_d = parsed_dates[0], parsed_dates[-1]
        full_dates: list[date] = []
        full_values: list[float] = []
        cur = start_d
        while cur <= end_d:
            full_dates.append(cur)
            full_values.append(round(daily_map.get(cur.isoformat(), 0.0), 3))
            cur += timedelta(days=1)
        return full_dates, full_values, non_negative

    def train_and_forecast(
        self,
        actor: ActorContext | None,
        *,
        target_domain: str,
        horizon_days: int = 7,
        farmer_id: str | None = None,
        register_model: bool = True,
    ) -> dict[str, Any]:
        """Train time-aware models vs baselines, explain via SHAP, and produce forecasts."""
        verified = authorize(
            actor,
            Permission.FORECASTS_RUN,
            audit_service=self._audit,
            module="ml_forecasts",
        )
        clean_domain = require_non_empty_str(target_domain, "target_domain").upper()
        if clean_domain not in FORECAST_DOMAINS:
            raise ValidationError(
                f"target_domain must be one of: {', '.join(FORECAST_DOMAINS)}.",
                field="target_domain",
            )
        if not isinstance(horizon_days, int) or isinstance(horizon_days, bool) or not (1 <= horizon_days <= 30):
            raise ValidationError("horizon_days must be an integer between 1 and 30.", field="horizon_days")

        dates, values, non_negative = self._extract_daily_series(clean_domain, farmer_id=farmer_id)
        if len(dates) < MIN_HISTORY_DAYS:
            return {
                "status": "INSUFFICIENT_DATA",
                "target_domain": clean_domain,
                "available_days": len(dates),
                "required_days": MIN_HISTORY_DAYS,
                "message": (
                    f"Only {len(dates)} historical day(s) available for {clean_domain}; "
                    f"at least {MIN_HISTORY_DAYS} days are required for time-aware training and validation."
                ),
                "descriptive_mean": round(float(np.mean(values)), 2) if len(values) >= 3 else None,
                "is_forecast": False,
            }

        X_all, y_all, target_dates = _prepare_supervised_frame(dates, values)
        if len(X_all) < 7 or float(np.std(y_all)) < 1e-9:
            return {
                "status": "INSUFFICIENT_DATA",
                "target_domain": clean_domain,
                "available_days": len(dates),
                "required_days": MIN_HISTORY_DAYS,
                "message": "Historical series lacks enough variation or samples for ML forecasting.",
                "descriptive_mean": round(float(np.mean(values)), 2),
                "is_forecast": False,
            }

        # Strict chronological train / test holdout (no random shuffle!)
        test_size = max(3, int(round(len(X_all) * 0.25)))
        split_idx = len(X_all) - test_size
        if split_idx < 4:
            split_idx = len(X_all) - 2
            test_size = 2

        X_train, X_test = X_all.iloc[:split_idx], X_all.iloc[split_idx:]
        y_train, y_test = y_all[:split_idx], y_all[split_idx:]

        # Baselines on identical chronological holdout
        naive_pred = X_test["lag_1"].to_numpy(dtype=float)
        ma7_pred = X_test["rolling_mean_7"].to_numpy(dtype=float)
        baseline_results = {
            "NaiveLastValue": _compute_regression_metrics(y_test, naive_pred),
            "MovingAvg7": _compute_regression_metrics(y_test, ma7_pred),
        }
        best_baseline_rmse = min(m["rmse"] for m in baseline_results.values())

        candidates = {
            "Ridge": Ridge(alpha=1.0),
            "RandomForestRegressor": RandomForestRegressor(
                n_estimators=60,
                max_depth=5,
                min_samples_leaf=2,
                random_state=42,
            ),
            "GradientBoostingRegressor": GradientBoostingRegressor(
                n_estimators=60,
                max_depth=3,
                learning_rate=0.08,
                random_state=42,
            ),
        }

        eval_board: dict[str, dict[str, Any]] = {}
        best_name = ""
        best_rmse = float("inf")
        best_residuals = np.zeros_like(y_test)

        for name, estimator in candidates.items():
            estimator.fit(X_train, y_train)
            preds = estimator.predict(X_test)
            if non_negative:
                preds = np.clip(preds, 0.0, None)
            metrics = _compute_regression_metrics(y_test, preds)
            eval_board[name] = metrics
            if metrics["rmse"] < best_rmse:
                best_rmse = metrics["rmse"]
                best_name = name
                best_residuals = y_test - preds

        # Refit winning architecture on full available series for forward predictions
        final_model = candidates[best_name]
        final_model.fit(X_all, y_all)

        # Empirical 95% interval half-width from holdout residuals
        resid_std = float(np.std(best_residuals)) if len(best_residuals) > 0 else 0.0
        interval_margin = 1.96 * resid_std

        # Recursive causal future generation
        extended_values = list(values)
        last_date = dates[-1]
        base_idx = len(dates)
        future_rows: list[dict[str, float]] = []
        future_dates: list[date] = []
        forecast_points: list[dict[str, Any]] = []

        for step in range(1, horizon_days + 1):
            f_date = last_date + timedelta(days=step)
            feat_row = _build_feature_row(f_date, base_idx + step - 1, extended_values)
            feat_df = pd.DataFrame([feat_row])[list(X_all.columns)]
            raw_pred = float(final_model.predict(feat_df)[0])
            pred_val = max(0.0, raw_pred) if non_negative else raw_pred
            step_margin = interval_margin * math.sqrt(step)
            lower = max(0.0, pred_val - step_margin) if non_negative else (pred_val - step_margin)
            upper = pred_val + step_margin

            extended_values.append(pred_val)
            future_rows.append(feat_row)
            future_dates.append(f_date)
            forecast_points.append(
                {
                    "date": f_date.isoformat(),
                    "predicted_value": round(pred_val, 2),
                    "lower_95": round(lower, 2),
                    "upper_95": round(upper, 2),
                }
            )

        X_future = pd.DataFrame(future_rows)[list(X_all.columns)]
        global_shap, local_shap = _compute_shap_explanations(best_name, final_model, X_all, X_future)
        for idx, pt in enumerate(forecast_points):
            pt["explanation"] = local_shap[idx]

        beats_baseline = best_rmse <= best_baseline_rmse
        date_range = {"start_date": dates[0].isoformat(), "end_date": dates[-1].isoformat()}
        model_name = (
            f"FARMER_SUPPLY_{farmer_id}" if clean_domain == "FARMER_MILK_SUPPLY" and farmer_id else clean_domain
        )

        registered_model: dict[str, Any] | None = None
        if register_model and has_permission(verified, Permission.MODELS_MANAGE):
            registered_model = self._registry.register_model_version(
                verified,
                model_name=model_name,
                model_type=best_name,
                target_domain=clean_domain,
                model_object={
                    "estimator": final_model,
                    "feature_names": list(X_all.columns),
                    "non_negative": non_negative,
                    "resid_std": resid_std,
                },
                training_date_range=date_range,
                feature_names=list(X_all.columns),
                metrics=eval_board[best_name],
                baseline_metrics=baseline_results,
                beats_baseline=beats_baseline,
                config={"horizon_days": horizon_days, "test_size": test_size, "candidates_evaluated": list(candidates.keys())},
                metadata={"candidate_metrics": eval_board, "global_shap": global_shap},
                activate=True,
            )

        forecast_ref = f"FC-{utc_now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        stored_forecast = self._forecasts.create(
            {
                "forecast_ref": forecast_ref,
                "target_domain": clean_domain,
                "farmer_id": farmer_id,
                "model_id": registered_model["id"] if registered_model else None,
                "model_name": model_name,
                "model_type": best_name,
                "model_version": registered_model["version"] if registered_model else None,
                "is_forecast": True,
                "status": "COMPLETED",
                "training_date_range": date_range,
                "evaluation": {
                    "selected_model": best_name,
                    "selected_metrics": eval_board[best_name],
                    "all_candidates": eval_board,
                    "baselines": baseline_results,
                    "beats_baseline": beats_baseline,
                    "holdout_days": test_size,
                },
                "predictions": forecast_points,
                "shap_global_importance": global_shap,
                "limitations": SHAP_CAUSATION_LIMITATION,
                "generated_by_username": verified.username,
            }
        )
        stored_forecast["id"] = str(stored_forecast.pop("_id"))

        self._audit.safe_log_event(
            actor_id=verified.user_id,
            actor_username=verified.username,
            actor_role=verified.role.value,
            action="run_ml_forecast",
            module="ml_forecasts",
            resource_id=stored_forecast["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "forecast_ref": forecast_ref,
                "target_domain": clean_domain,
                "selected_model": best_name,
                "horizon_days": horizon_days,
                "beats_baseline": beats_baseline,
            },
        )
        return stored_forecast

    def _registry_can_manage(self, actor: ActorContext) -> set[str]:
        from src.security.permissions import get_role_permissions

        return set(get_role_permissions(actor.role))

    def list_forecasts(
        self,
        actor: ActorContext | None,
        *,
        target_domain: str | None = None,
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        authorize(actor, Permission.FORECASTS_READ, audit_service=self._audit, module="ml_forecasts")
        clean_domain = target_domain.strip().upper() if target_domain else None
        docs = self._forecasts.list_forecasts(target_domain=clean_domain, limit=max(1, min(int(limit), 100)))
        for d in docs:
            d["id"] = str(d.pop("_id"))
        return docs
