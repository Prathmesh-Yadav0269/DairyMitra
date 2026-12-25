"""Time-aware ML forecasting, walk-forward validation, and SHAP explainability service."""

from collections import defaultdict
import csv
from datetime import date, timedelta
import math
from pathlib import Path
import secrets
from typing import Any

import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.core.exceptions import DairyMitraError, ValidationError
from src.core.validators import require_non_empty_str, validate_object_id
from src.db.repositories.base import utc_now
from src.db.repositories.feed_sale_repo import FeedSaleRepository
from src.db.repositories.finance_repo import FinancialTransactionRepository
from src.db.repositories.milk_collection_repo import MilkCollectionRepository
from src.db.repositories.ml_repo import ForecastRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize, has_permission
from src.services.audit_service import AuditOutcome, AuditService
from src.services.model_registry_service import ModelRegistryService

MIN_HISTORY_DAYS = 14
MIN_RELIABLE_DAYS = 28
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
    "dow_sin": "Cyclical Weekday (sin)",
    "dow_cos": "Cyclical Weekday (cos)",
    "month_sin": "Cyclical Month (sin)",
    "month_cos": "Cyclical Month (cos)",
    "lag_14": "Two Weeks Prior Value (t-14)",
    "rolling_mean_14": "Trailing 14-Day Mean",
    "lag_30": "One Month Prior Value (t-30)",
}

SHAP_CAUSATION_LIMITATION = (
    "SHAP values attribute model prediction variance to input features based on statistical "
    "associations in historical records. They do NOT prove real-world causation and degrade "
    "when historical data is sparse or operational regimes shift."
)


def _compute_regression_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    *,
    min_r2_samples: int = 5,
) -> dict[str, float | None]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(math.sqrt(mean_squared_error(y_true, y_pred)))
    non_zero = np.abs(y_true) >= 0.5
    mape = (
        float(np.mean(np.abs((y_true[non_zero] - y_pred[non_zero]) / y_true[non_zero])) * 100.0)
        if np.any(non_zero)
        else None
    )
    r2 = (
        float(r2_score(y_true, y_pred))
        if len(y_true) >= min_r2_samples and np.std(y_true) > 1e-9
        else None
    )
    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "mape_percent": round(mape, 2) if mape is not None else None,
        "r2": round(r2, 4) if r2 is not None else None,
    }


def _select_feature_tier(total_days: int) -> tuple[int, bool, bool, bool]:
    """Choose strictly causal feature tier based on available history length."""
    use_extended_calendar = total_days >= MIN_RELIABLE_DAYS
    use_lag_14 = total_days >= 28
    use_lag_30 = total_days >= 60
    min_lags = 30 if use_lag_30 else (14 if use_lag_14 else MIN_LAGS)
    return min_lags, use_extended_calendar, use_lag_14, use_lag_30


def _build_feature_row(
    target_date: date,
    day_index: int,
    history_values: list[float],
    *,
    use_extended_calendar: bool = False,
    use_lag_14: bool = False,
    use_lag_30: bool = False,
) -> dict[str, float]:
    """Build strictly causal features at target_date using ONLY history_values before target_date."""
    recent_3 = history_values[-3:]
    recent_7 = history_values[-7:]
    row: dict[str, float] = {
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
    if use_extended_calendar:
        row["dow_sin"] = math.sin(2.0 * math.pi * target_date.weekday() / 7.0)
        row["dow_cos"] = math.cos(2.0 * math.pi * target_date.weekday() / 7.0)
        row["month_sin"] = math.sin(2.0 * math.pi * (target_date.month - 1) / 12.0)
        row["month_cos"] = math.cos(2.0 * math.pi * (target_date.month - 1) / 12.0)
    if use_lag_14:
        row["lag_14"] = float(history_values[-14])
        row["rolling_mean_14"] = float(np.mean(history_values[-14:]))
    if use_lag_30:
        row["lag_30"] = float(history_values[-30])
    return row


def _prepare_supervised_frame(
    dates: list[date],
    values: list[float],
    *,
    use_extended_calendar: bool = False,
    use_lag_14: bool = False,
    use_lag_30: bool = False,
) -> tuple[pd.DataFrame, np.ndarray, list[date]]:
    start_idx = 30 if use_lag_30 else (14 if use_lag_14 else MIN_LAGS)
    rows: list[dict[str, float]] = []
    targets: list[float] = []
    target_dates: list[date] = []
    for idx in range(start_idx, len(dates)):
        rows.append(
            _build_feature_row(
                dates[idx],
                idx,
                values[:idx],
                use_extended_calendar=use_extended_calendar,
                use_lag_14=use_lag_14,
                use_lag_30=use_lag_30,
            )
        )
        targets.append(float(values[idx]))
        target_dates.append(dates[idx])
    return pd.DataFrame(rows), np.asarray(targets, dtype=float), target_dates


def _make_candidate(name: str) -> Any:
    if name == "Ridge":
        return Pipeline([("scaler", StandardScaler()), ("model", Ridge(alpha=1.0))])
    if name == "RandomForestRegressor":
        return RandomForestRegressor(
            n_estimators=60,
            max_depth=5,
            min_samples_leaf=2,
            random_state=42,
        )
    if name == "GradientBoostingRegressor":
        return GradientBoostingRegressor(
            n_estimators=60,
            max_depth=3,
            learning_rate=0.08,
            random_state=42,
        )
    if name == "NaiveLastValue":
        return BaselineColumnEstimator(feature_col="lag_1")
    if name == "MovingAvg7":
        return BaselineColumnEstimator(feature_col="rolling_mean_7")
    raise ValueError(f"Unknown candidate estimator: {name}")


class BaselineColumnEstimator:
    """Picklable deterministic baseline estimator reading a causal lag/rolling column."""

    def __init__(self, feature_col: str) -> None:
        self.feature_col = feature_col
        self.base_value_: float = 0.0

    def fit(self, X: pd.DataFrame, y: np.ndarray | None = None) -> "BaselineColumnEstimator":
        if y is not None and len(y) > 0:
            self.base_value_ = float(np.mean(y))
        elif self.feature_col in X.columns and len(X) > 0:
            self.base_value_ = float(np.mean(X[self.feature_col]))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return X[self.feature_col].to_numpy(dtype=float)


def _compute_shap_explanations(
    model_type: str,
    model: Any,
    X_train: pd.DataFrame,
    X_future: pd.DataFrame,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Compute global feature importances and per-day SHAP local attributions."""
    feature_names = list(X_train.columns)
    if isinstance(model, BaselineColumnEstimator):
        col = model.feature_col
        base_val = float(np.mean(X_train[col])) if len(X_train) > 0 else 0.0
        col_idx = feature_names.index(col)
        eval_shap = np.zeros((len(X_train), len(feature_names)), dtype=float)
        eval_shap[:, col_idx] = X_train[col].to_numpy(dtype=float) - base_val
        future_shap = np.zeros((len(X_future), len(feature_names)), dtype=float)
        future_shap[:, col_idx] = X_future[col].to_numpy(dtype=float) - base_val
    elif model_type in ("RandomForestRegressor", "GradientBoostingRegressor"):
        explainer = shap.TreeExplainer(model)
        eval_shap = np.asarray(explainer.shap_values(X_train))
        future_shap = np.asarray(explainer.shap_values(X_future))
        expected_val = explainer.expected_value
        base_val = (
            float(np.asarray(expected_val).ravel()[0])
            if isinstance(expected_val, (list, np.ndarray))
            else float(expected_val)
        )
    else:
        if isinstance(model, Pipeline):
            scaler = model.named_steps["scaler"]
            linear_est = model.named_steps["model"]
            X_train_scaled = scaler.transform(X_train)
            X_future_scaled = scaler.transform(X_future)
            explainer = shap.LinearExplainer(linear_est, X_train_scaled)
            eval_shap = np.asarray(explainer.shap_values(X_train_scaled))
            future_shap = np.asarray(explainer.shap_values(X_future_scaled))
        else:
            explainer = shap.LinearExplainer(model, X_train)
            eval_shap = np.asarray(explainer.shap_values(X_train))
            future_shap = np.asarray(explainer.shap_values(X_future))
        expected_val = explainer.expected_value
        base_val = (
            float(np.asarray(expected_val).ravel()[0])
            if isinstance(expected_val, (list, np.ndarray))
            else float(expected_val)
        )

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


def build_causal_daily_series(
    daily_map: dict[str, float],
    *,
    non_negative: bool,
) -> tuple[list[date], list[float], dict[str, Any]]:
    """Build dense daily grid distinguishing missing dates from true zero values."""
    if not daily_map:
        return [], [], {"missing_days_count": 0, "missing_days_ratio": 0.0, "strategy": "none"}

    parsed_dates = sorted(date.fromisoformat(d) for d in daily_map)
    start_d, end_d = parsed_dates[0], parsed_dates[-1]
    full_dates: list[date] = []
    full_values: list[float] = []
    missing_count = 0
    last_observed: float | None = None
    strategy = "causal_forward_fill" if non_negative else "zero_cashflow"

    cur = start_d
    while cur <= end_d:
        iso = cur.isoformat()
        if iso in daily_map:
            val = round(float(daily_map[iso]), 3)
            last_observed = val
        else:
            missing_count += 1
            if non_negative and last_observed is not None:
                val = last_observed
            else:
                val = 0.0
        full_dates.append(cur)
        full_values.append(val)
        cur += timedelta(days=1)

    total = len(full_dates)
    observed_days = len(daily_map)
    meta = {
        "observed_days_count": observed_days,
        "total_span_days": total,
        "missing_days_count": missing_count,
        "missing_days_ratio": round(missing_count / total, 4) if total else 0.0,
        "strategy": strategy,
    }
    return full_dates, full_values, meta


def _validate_horizon_days(horizon_days: Any) -> int:
    if not isinstance(horizon_days, int) or isinstance(horizon_days, bool) or not (1 <= horizon_days <= 30):
        raise ValidationError("horizon_days must be an integer between 1 and 30.", field="horizon_days")
    return horizon_days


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
        min_observed_days: int = MIN_HISTORY_DAYS,
        max_missing_ratio: float = 0.30,
    ) -> None:
        self._collections = collection_repo
        self._feed_sales = feed_sale_repo
        self._finance = finance_repo
        self._forecasts = forecast_repo
        self._registry = model_registry
        self._audit = audit_service
        self._min_observed_days = int(min_observed_days)
        self._max_missing_ratio = float(max_missing_ratio)

    def _extract_daily_series(
        self,
        domain: str,
        *,
        farmer_id: str | None = None,
    ) -> tuple[list[date], list[float], bool, dict[str, Any]]:
        """Aggregate actual non-voided/non-cancelled records via paginated queries."""
        daily_map: dict[str, float] = defaultdict(float)
        non_negative = True

        if domain == "MILK_COLLECTION_VOLUME":
            records = self._collections.list_all_for_forecasting()
            for r in records:
                if r.get("status") != "VOIDED":
                    daily_map[r["collection_date"]] += float(r["quantity_liters"])
        elif domain == "FARMER_MILK_SUPPLY":
            if not farmer_id:
                raise ValidationError("farmer_id is required for FARMER_MILK_SUPPLY.", field="farmer_id")
            f_oid = validate_object_id(farmer_id, "farmer_id")
            records = self._collections.list_all_for_forecasting(farmer_id=f_oid)
            for r in records:
                if r.get("status") != "VOIDED":
                    daily_map[r["collection_date"]] += float(r["quantity_liters"])
        elif domain == "FEED_DEMAND":
            records = self._feed_sales.list_all_for_forecasting()
            for r in records:
                if r.get("status") != "CANCELLED":
                    daily_map[r["sale_date"]] += float(r["quantity"])
        elif domain == "NET_CASHFLOW":
            non_negative = False
            records = self._finance.list_all_for_forecasting()
            for r in records:
                if r.get("status") != "CANCELLED":
                    amt = float(r["amount"])
                    sign = 1.0 if r["tx_type"] == "INCOME" else -1.0
                    daily_map[r["transaction_date"]] += sign * amt
        else:
            raise ValidationError(f"Unsupported forecast domain '{domain}'.", field="target_domain")

        full_dates, full_values, missing_meta = build_causal_daily_series(
            daily_map,
            non_negative=non_negative,
        )
        return full_dates, full_values, non_negative, missing_meta

    def _run_ml_pipeline(
        self,
        *,
        clean_domain: str,
        dates: list[date],
        values: list[float],
        non_negative: bool,
        missing_meta: dict[str, Any],
        horizon_days: int,
    ) -> dict[str, Any]:
        """Core chronological / walk-forward ML pipeline (no DB writes)."""
        observed_days = int(missing_meta.get("observed_days_count", len(dates)))
        missing_ratio = float(missing_meta.get("missing_days_ratio", 0.0))

        # DEC-05 (BUG-04): gate on REAL observed dates & missing-data ratio, not forward-filled span
        if observed_days < self._min_observed_days:
            return {
                "status": "INSUFFICIENT_DATA",
                "target_domain": clean_domain,
                "available_days": observed_days,
                "observed_days": observed_days,
                "total_span_days": len(dates),
                "missing_days_ratio": missing_ratio,
                "missing_date_handling": missing_meta,
                "required_days": self._min_observed_days,
                "recommended_days": MIN_RELIABLE_DAYS,
                "confidence_level": "NONE",
                "message": (
                    f"Only {observed_days} real observed day(s) available for {clean_domain} "
                    f"(span {len(dates)} day(s), missing ratio {missing_ratio:.1%}); "
                    f"at least {self._min_observed_days} observed days are required "
                    f"({MIN_RELIABLE_DAYS}+ recommended)."
                ),
                "descriptive_mean": round(float(np.mean(values)), 2) if len(values) >= 3 else None,
                "is_forecast": False,
            }
        if missing_ratio > self._max_missing_ratio:
            return {
                "status": "INSUFFICIENT_DATA",
                "target_domain": clean_domain,
                "available_days": observed_days,
                "observed_days": observed_days,
                "total_span_days": len(dates),
                "missing_days_ratio": missing_ratio,
                "missing_date_handling": missing_meta,
                "required_days": self._min_observed_days,
                "recommended_days": MIN_RELIABLE_DAYS,
                "confidence_level": "NONE",
                "message": (
                    f"Missing-date ratio ({missing_ratio:.1%}) exceeds maximum allowed threshold "
                    f"({self._max_missing_ratio:.1%}) across {len(dates)} calendar day(s) "
                    f"({observed_days} observed). Collect denser history before forecasting."
                ),
                "descriptive_mean": round(float(np.mean(values)), 2) if len(values) >= 3 else None,
                "is_forecast": False,
            }

        _, use_ext_cal, use_lag_14, use_lag_30 = _select_feature_tier(len(dates))
        X_all, y_all, _ = _prepare_supervised_frame(
            dates,
            values,
            use_extended_calendar=use_ext_cal,
            use_lag_14=use_lag_14,
            use_lag_30=use_lag_30,
        )
        if len(X_all) < 7 or float(np.std(y_all)) < 1e-9:
            return {
                "status": "INSUFFICIENT_DATA",
                "target_domain": clean_domain,
                "available_days": len(dates),
                "required_days": MIN_HISTORY_DAYS,
                "recommended_days": MIN_RELIABLE_DAYS,
                "confidence_level": "NONE",
                "message": "Historical series lacks enough variation or samples for ML forecasting.",
                "descriptive_mean": round(float(np.mean(values)), 2),
                "is_forecast": False,
            }

        # Chronological holdout split FIRST (holdout is NEVER used for model selection)
        test_size = max(3, int(round(len(X_all) * 0.25)))
        split_idx = len(X_all) - test_size
        if split_idx < 4:
            split_idx = len(X_all) - 2
            test_size = 2

        X_train, X_test = X_all.iloc[:split_idx], X_all.iloc[split_idx:]
        y_train, y_test = y_all[:split_idx], y_all[split_idx:]

        # Walk-forward CV strictly inside (X_train, y_train)
        if len(X_train) >= 10:
            n_splits = min(3, max(2, len(X_train) // 10))
            cv_splits = list(TimeSeriesSplit(n_splits=n_splits).split(X_train))
            validation_method = "walk_forward_cv"
        else:
            val_size = max(2, min(3, len(X_train) // 3))
            n_splits = 1
            cv_splits = [(np.arange(0, len(X_train) - val_size), np.arange(len(X_train) - val_size, len(X_train)))]
            validation_method = "inner_chronological_split"

        all_candidate_names = (
            "NaiveLastValue",
            "MovingAvg7",
            "Ridge",
            "RandomForestRegressor",
            "GradientBoostingRegressor",
        )
        baseline_names = ("NaiveLastValue", "MovingAvg7")

        eval_board: dict[str, dict[str, Any]] = {}
        best_name = "MovingAvg7"
        best_score = float("inf")
        best_residuals = np.zeros(0, dtype=float)

        for name in all_candidate_names:
            cv_rmses: list[float] = []
            cv_maes: list[float] = []
            cv_resids: list[np.ndarray] = []

            for tr_idx, va_idx in cv_splits:
                cv_est = _make_candidate(name)
                cv_est.fit(X_train.iloc[tr_idx], y_train[tr_idx])
                cv_pred = cv_est.predict(X_train.iloc[va_idx])
                if non_negative:
                    cv_pred = np.clip(cv_pred, 0.0, None)
                cv_m = _compute_regression_metrics(y_train[va_idx], cv_pred)
                cv_rmses.append(float(cv_m["rmse"]))
                cv_maes.append(float(cv_m["mae"]))
                cv_resids.append(y_train[va_idx] - cv_pred)

            cv_rmse_mean = round(float(np.mean(cv_rmses)), 3) if cv_rmses else float("inf")
            cv_mae_mean = round(float(np.mean(cv_maes)), 3) if cv_maes else float("inf")

            # Post-selection holdout evaluation on untouched (X_test, y_test)
            holdout_est = _make_candidate(name)
            holdout_est.fit(X_train, y_train)
            holdout_pred = holdout_est.predict(X_test)
            if non_negative:
                holdout_pred = np.clip(holdout_pred, 0.0, None)
            metrics = _compute_regression_metrics(y_test, holdout_pred)
            metrics["holdout_rmse"] = metrics["rmse"]
            metrics["cv_rmse_mean"] = cv_rmse_mean
            metrics["cv_mae_mean"] = cv_mae_mean
            metrics["cv_fold_rmses"] = [round(v, 3) for v in cv_rmses]
            metrics["selected"] = False

            eval_board[name] = metrics
            if math.isfinite(cv_rmse_mean) and cv_rmse_mean < best_score:
                best_score = cv_rmse_mean
                best_name = name
                best_residuals = np.concatenate(cv_resids) if cv_resids else (y_test - holdout_pred)

        eval_board[best_name]["selected"] = True
        baseline_results = {b: dict(eval_board[b]) for b in baseline_names}
        best_baseline_name = min(baseline_names, key=lambda b: eval_board[b]["cv_rmse_mean"])
        best_baseline_cv_rmse = eval_board[best_baseline_name]["cv_rmse_mean"]
        beats_baseline = (
            best_name not in baseline_names
            and eval_board[best_name]["cv_rmse_mean"] < best_baseline_cv_rmse
        )
        if best_name in baseline_names:
            selection_reason = (
                f"Selected baseline {best_name} because it achieved the lowest mean CV RMSE "
                f"({eval_board[best_name]['cv_rmse_mean']:.3f} across {n_splits} fold(s)), "
                "outperforming or matching all ML candidates."
            )
        else:
            selection_reason = (
                f"Selected {best_name} with lowest mean CV RMSE "
                f"({eval_board[best_name]['cv_rmse_mean']:.3f} across {n_splits} fold(s)), "
                f"beating best baseline {best_baseline_name} ({best_baseline_cv_rmse:.3f})."
            )

        final_model = _make_candidate(best_name)
        final_model.fit(X_all, y_all)

        resid_std = float(np.std(best_residuals)) if len(best_residuals) > 0 else 0.0
        if len(best_residuals) >= 10:
            interval_margin = max(1.96 * resid_std, float(np.quantile(np.abs(best_residuals), 0.95)))
            interval_method = "empirical_95_quantile"
            interval_warning = None
        else:
            interval_margin = 1.96 * resid_std
            interval_method = "small_sample_normal_approx"
            interval_warning = (
                f"Uncertainty interval estimated from only {len(best_residuals)} validation point(s); "
                "collect 28+ days for reliable interval calibration."
            )

        # DEC-06 (BUG-04): tiered confidence anchored to real observed history, gap ratio,
        # baseline victory, and residual count.
        confidence_reasons: list[str] = []
        if (
            observed_days >= 60
            and missing_ratio <= 0.10
            and beats_baseline
            and len(best_residuals) >= 10
        ):
            confidence_level = "HIGH"
        elif observed_days >= MIN_RELIABLE_DAYS and missing_ratio <= 0.25:
            confidence_level = "MODERATE"
            if observed_days < 60:
                confidence_reasons.append(f"observed_days={observed_days} (<60 for HIGH)")
            if missing_ratio > 0.10:
                confidence_reasons.append(f"missing_days_ratio={missing_ratio:.1%} (>10% for HIGH)")
            if not beats_baseline:
                confidence_reasons.append("model did not beat baseline")
            if len(best_residuals) < 10:
                confidence_reasons.append(f"only {len(best_residuals)} validation residual(s) (<10 for HIGH)")
        else:
            confidence_level = "LOW"
            if observed_days < MIN_RELIABLE_DAYS:
                confidence_reasons.append(f"observed_days={observed_days} (<{MIN_RELIABLE_DAYS} recommended)")
            if missing_ratio > 0.25:
                confidence_reasons.append(f"missing_days_ratio={missing_ratio:.1%} (>25%)")
            if not beats_baseline:
                confidence_reasons.append("model did not beat baseline")
        confidence_warning = (
            f"Confidence capped at {confidence_level}: " + "; ".join(confidence_reasons) + "."
            if confidence_reasons
            else None
        )

        extended_values = list(values)
        last_date = dates[-1]
        base_idx = len(dates)
        future_rows: list[dict[str, float]] = []
        forecast_points: list[dict[str, Any]] = []

        for step in range(1, horizon_days + 1):
            f_date = last_date + timedelta(days=step)
            feat_row = _build_feature_row(
                f_date,
                base_idx + step - 1,
                extended_values,
                use_extended_calendar=use_ext_cal,
                use_lag_14=use_lag_14,
                use_lag_30=use_lag_30,
            )
            feat_df = pd.DataFrame([feat_row])[list(X_all.columns)]
            raw_pred = float(final_model.predict(feat_df)[0])
            pred_val = max(0.0, raw_pred) if non_negative else raw_pred
            step_margin = interval_margin * math.sqrt(step)
            lower = max(0.0, pred_val - step_margin) if non_negative else (pred_val - step_margin)
            upper = pred_val + step_margin

            extended_values.append(pred_val)
            future_rows.append(feat_row)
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

        date_range = {"start_date": dates[0].isoformat(), "end_date": dates[-1].isoformat()}
        return {
            "status": "COMPLETED",
            "is_forecast": True,
            "target_domain": clean_domain,
            "available_days": observed_days,
            "observed_days": observed_days,
            "total_span_days": len(dates),
            "missing_days_ratio": missing_ratio,
            "training_date_range": date_range,
            "feature_names": list(X_all.columns),
            "feature_tier": {
                "extended_calendar": use_ext_cal,
                "lag_14": use_lag_14,
                "lag_30": use_lag_30,
            },
            "missing_date_handling": missing_meta,
            "confidence_level": confidence_level,
            "confidence_warning": confidence_warning,
            "interval_method": interval_method,
            "interval_warning": interval_warning,
            "validation_method": validation_method,
            "cv_folds": n_splits,
            "selected_model": best_name,
            "selection_metric": "cv_rmse_mean",
            "selection_reason": selection_reason,
            "final_estimator": final_model,
            "resid_std": resid_std,
            "interval_margin": interval_margin,
            "evaluation": {
                "selected_model": best_name,
                "selection_metric": "cv_rmse_mean",
                "selection_reason": selection_reason,
                "selected_metrics": eval_board[best_name],
                "all_candidates": eval_board,
                "baselines": baseline_results,
                "beats_baseline": beats_baseline,
                "holdout_days": test_size,
                "validation_method": validation_method,
                "cv_folds": n_splits,
            },
            "predictions": forecast_points,
            "shap_global_importance": global_shap,
            "limitations": SHAP_CAUSATION_LIMITATION,
        }

    def train_and_forecast(
        self,
        actor: ActorContext | None,
        *,
        target_domain: str,
        horizon_days: int = 7,
        farmer_id: str | None = None,
        register_model: bool = True,
    ) -> dict[str, Any]:
        """Train time-aware models vs baselines, explain via SHAP, and persist forecast."""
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
        _validate_horizon_days(horizon_days)

        dates, values, non_negative, missing_meta = self._extract_daily_series(
            clean_domain,
            farmer_id=farmer_id,
        )
        pipeline_out = self._run_ml_pipeline(
            clean_domain=clean_domain,
            dates=dates,
            values=values,
            non_negative=non_negative,
            missing_meta=missing_meta,
            horizon_days=horizon_days,
        )
        if pipeline_out["status"] != "COMPLETED":
            return pipeline_out

        best_name = pipeline_out["selected_model"]
        final_model = pipeline_out.pop("final_estimator")
        resid_std = pipeline_out.pop("resid_std")
        interval_margin = pipeline_out.pop("interval_margin")
        eval_info = pipeline_out["evaluation"]
        date_range = pipeline_out["training_date_range"]

        model_name = (
            f"FARMER_SUPPLY_{farmer_id}" if clean_domain == "FARMER_MILK_SUPPLY" and farmer_id else clean_domain
        )

        # DEC-06 (BUG-04): block auto-activation when model fails to beat baseline or confidence is LOW
        should_activate = bool(eval_info["beats_baseline"]) and pipeline_out["confidence_level"] != "LOW"
        activation_blocked_reason: str | None = None
        if register_model and not should_activate:
            reasons: list[str] = []
            if not eval_info["beats_baseline"]:
                reasons.append("did not beat baseline")
            if pipeline_out["confidence_level"] == "LOW":
                reasons.append("confidence level is LOW")
            activation_blocked_reason = "Auto-activation blocked: " + ", ".join(reasons) + "."

        registered_model: dict[str, Any] | None = None
        if register_model and has_permission(verified, Permission.MODELS_MANAGE):
            registered_model = self._registry.register_model_version(
                verified,
                model_name=model_name,
                model_type=best_name,
                target_domain=clean_domain,
                model_object={
                    "estimator": final_model,
                    "feature_names": pipeline_out["feature_names"],
                    "feature_tier": pipeline_out["feature_tier"],
                    "non_negative": non_negative,
                    "resid_std": resid_std,
                    "interval_margin": interval_margin,
                },
                training_date_range=date_range,
                feature_names=pipeline_out["feature_names"],
                metrics=eval_info["selected_metrics"],
                baseline_metrics=eval_info["baselines"],
                beats_baseline=eval_info["beats_baseline"],
                config={
                    "horizon_days": horizon_days,
                    "test_size": eval_info["holdout_days"],
                    "validation_method": eval_info["validation_method"],
                    "cv_folds": eval_info["cv_folds"],
                    "candidates_evaluated": list(eval_info["all_candidates"].keys()),
                },
                metadata={
                    "candidate_metrics": eval_info["all_candidates"],
                    "global_shap": pipeline_out["shap_global_importance"],
                    "confidence_level": pipeline_out["confidence_level"],
                    "observed_days": pipeline_out["observed_days"],
                    "total_span_days": pipeline_out["total_span_days"],
                    "missing_days_ratio": pipeline_out["missing_days_ratio"],
                    "activation_blocked_reason": activation_blocked_reason,
                },
                activate=should_activate,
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
                "available_days": pipeline_out["available_days"],
                "observed_days": pipeline_out["observed_days"],
                "total_span_days": pipeline_out["total_span_days"],
                "missing_days_ratio": pipeline_out["missing_days_ratio"],
                "activation_blocked_reason": activation_blocked_reason,
                "training_date_range": date_range,
                "missing_date_handling": missing_meta,
                "confidence_level": pipeline_out["confidence_level"],
                "confidence_warning": pipeline_out["confidence_warning"],
                "interval_method": pipeline_out["interval_method"],
                "interval_warning": pipeline_out["interval_warning"],
                "evaluation": eval_info,
                "predictions": pipeline_out["predictions"],
                "shap_global_importance": pipeline_out["shap_global_importance"],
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
                "beats_baseline": eval_info["beats_baseline"],
                "confidence_level": pipeline_out["confidence_level"],
            },
        )
        return stored_forecast

    def predict_with_active_model(
        self,
        actor: ActorContext | None,
        *,
        target_domain: str,
        horizon_days: int = 7,
        farmer_id: str | None = None,
    ) -> dict[str, Any]:
        """Score using active persisted model when valid/compatible; safely fall back to retrain."""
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
        _validate_horizon_days(horizon_days)

        active_model = (
            self._registry.get_active_model(verified, clean_domain)
            if has_permission(verified, Permission.MODELS_READ)
            else None
        )
        if active_model is None or clean_domain == "FARMER_MILK_SUPPLY":
            return self.train_and_forecast(
                verified,
                target_domain=clean_domain,
                horizon_days=horizon_days,
                farmer_id=farmer_id,
                register_model=has_permission(verified, Permission.MODELS_MANAGE),
            )

        try:
            bundle = self._registry.load_artifact(active_model)
            estimator = bundle["estimator"]
            expected_features = list(bundle["feature_names"])
            tier = dict(bundle.get("feature_tier", {}))
            non_negative = bool(bundle.get("non_negative", clean_domain != "NET_CASHFLOW"))
            margin = float(bundle.get("interval_margin", 1.96 * float(bundle.get("resid_std", 0.0))))
        except (DairyMitraError, KeyError, TypeError, ValueError):
            return self.train_and_forecast(
                verified,
                target_domain=clean_domain,
                horizon_days=horizon_days,
                register_model=has_permission(verified, Permission.MODELS_MANAGE),
            )

        dates, values, _, missing_meta = self._extract_daily_series(clean_domain)
        min_req = 30 if tier.get("lag_30") else (14 if tier.get("lag_14") else MIN_LAGS)
        if len(dates) < max(MIN_HISTORY_DAYS, min_req):
            return self.train_and_forecast(
                verified,
                target_domain=clean_domain,
                horizon_days=horizon_days,
                register_model=has_permission(verified, Permission.MODELS_MANAGE),
            )

        extended_values = list(values)
        last_date = dates[-1]
        base_idx = len(dates)
        forecast_points: list[dict[str, Any]] = []
        future_rows: list[dict[str, float]] = []

        for step in range(1, horizon_days + 1):
            f_date = last_date + timedelta(days=step)
            feat_row = _build_feature_row(
                f_date,
                base_idx + step - 1,
                extended_values,
                use_extended_calendar=bool(tier.get("extended_calendar", False)),
                use_lag_14=bool(tier.get("lag_14", False)),
                use_lag_30=bool(tier.get("lag_30", False)),
            )
            if list(feat_row.keys()) != expected_features:
                return self.train_and_forecast(
                    verified,
                    target_domain=clean_domain,
                    horizon_days=horizon_days,
                    register_model=has_permission(verified, Permission.MODELS_MANAGE),
                )
            feat_df = pd.DataFrame([feat_row])[expected_features]
            raw_pred = float(estimator.predict(feat_df)[0])
            pred_val = max(0.0, raw_pred) if non_negative else raw_pred
            step_margin = margin * math.sqrt(step)
            lower = max(0.0, pred_val - step_margin) if non_negative else (pred_val - step_margin)
            upper = pred_val + step_margin
            extended_values.append(pred_val)
            future_rows.append(feat_row)
            forecast_points.append(
                {
                    "date": f_date.isoformat(),
                    "predicted_value": round(pred_val, 2),
                    "lower_95": round(lower, 2),
                    "upper_95": round(upper, 2),
                }
            )

        X_hist, _, _ = _prepare_supervised_frame(
            dates,
            values,
            use_extended_calendar=bool(tier.get("extended_calendar", False)),
            use_lag_14=bool(tier.get("lag_14", False)),
            use_lag_30=bool(tier.get("lag_30", False)),
        )
        X_future = pd.DataFrame(future_rows)[expected_features]
        global_shap, local_shap = _compute_shap_explanations(
            active_model["model_type"],
            estimator,
            X_hist,
            X_future,
        )
        for idx, pt in enumerate(forecast_points):
            pt["explanation"] = local_shap[idx]

        forecast_ref = f"FC-{utc_now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        stored_forecast = self._forecasts.create(
            {
                "forecast_ref": forecast_ref,
                "target_domain": clean_domain,
                "farmer_id": None,
                "model_id": active_model["id"],
                "model_name": active_model["model_name"],
                "model_type": active_model["model_type"],
                "model_version": active_model["version"],
                "loaded_from_registry": True,
                "is_forecast": True,
                "status": "COMPLETED",
                "available_days": len(dates),
                "training_date_range": {"start_date": dates[0].isoformat(), "end_date": dates[-1].isoformat()},
                "missing_date_handling": missing_meta,
                "confidence_level": "HIGH" if len(dates) >= 60 else ("MODERATE" if len(dates) >= MIN_RELIABLE_DAYS else "LOW"),
                "evaluation": {
                    "selected_model": active_model["model_type"],
                    "selected_metrics": active_model.get("metrics", {}),
                    "baselines": active_model.get("baseline_metrics", {}),
                    "beats_baseline": active_model.get("beats_baseline", False),
                },
                "predictions": forecast_points,
                "shap_global_importance": global_shap,
                "limitations": SHAP_CAUSATION_LIMITATION,
                "generated_by_username": verified.username,
            }
        )
        stored_forecast["id"] = str(stored_forecast.pop("_id"))
        return stored_forecast

    def benchmark_synthetic_csv(
        self,
        actor: ActorContext | None,
        *,
        csv_path: str | Path,
        target_domain: str,
        horizon_days: int = 7,
    ) -> dict[str, Any]:
        """Run isolated ML benchmark on synthetic CSV without touching MongoDB."""
        authorize(
            actor,
            Permission.FORECASTS_RUN,
            audit_service=self._audit,
            module="ml_forecasts",
        )
        clean_domain = require_non_empty_str(target_domain, "target_domain").upper()
        _validate_horizon_days(horizon_days)
        if clean_domain not in ("MILK_COLLECTION_VOLUME", "FEED_DEMAND", "NET_CASHFLOW"):
            raise ValidationError(
                "Synthetic benchmark supports MILK_COLLECTION_VOLUME, FEED_DEMAND, or NET_CASHFLOW.",
                field="target_domain",
            )
        raw_path = str(csv_path)
        if "\x00" in raw_path:
            raise ValidationError("Invalid synthetic dataset path.", field="csv_path")
        path = Path(csv_path).resolve()
        if path.suffix.lower() != ".csv":
            raise ValidationError("Synthetic benchmark dataset must be a .csv file.", field="csv_path")
        if not path.exists() or not path.is_file():
            raise ValidationError(f"Synthetic dataset file not found: {path.name}", field="csv_path")

        daily_map: dict[str, float] = defaultdict(float)
        non_negative = clean_domain != "NET_CASHFLOW"
        with path.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if clean_domain == "MILK_COLLECTION_VOLUME":
                    daily_map[row["collection_date"]] += float(row["quantity_liters"])
                elif clean_domain == "FEED_DEMAND":
                    daily_map[row["sale_date"]] += float(row["quantity"])
                else:
                    amt = float(row["amount"])
                    sign = 1.0 if row["tx_type"] == "INCOME" else -1.0
                    daily_map[row["transaction_date"]] += sign * amt

        dates, values, missing_meta = build_causal_daily_series(daily_map, non_negative=non_negative)
        res = self._run_ml_pipeline(
            clean_domain=clean_domain,
            dates=dates,
            values=values,
            non_negative=non_negative,
            missing_meta=missing_meta,
            horizon_days=horizon_days,
        )
        res.pop("final_estimator", None)
        res["is_synthetic_demo"] = True
        res["synthetic_warning"] = "SYNTHETIC DEMO ONLY — NOT REAL COOPERATIVE DATA OR REAL-WORLD ACCURACY"
        return res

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
