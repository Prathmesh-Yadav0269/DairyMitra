"""Explainable Hybrid Anomaly Detection & Operational Risk Monitoring service."""

from collections import defaultdict
import csv
from datetime import date
import json
import math
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.core.exceptions import DairyMitraError, ValidationError
from src.db.repositories.feed_sale_repo import FeedSaleRepository
from src.db.repositories.finance_repo import FinancialTransactionRepository
from src.db.repositories.milk_collection_repo import MilkCollectionRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize, has_permission
from src.services.audit_service import AuditOutcome, AuditService
from src.services.model_registry_service import ModelRegistryService

MIN_ANOMALY_HISTORY_DAYS = 14
MIN_IFOREST_DAYS = 28
MIN_WEEKDAY_SAMPLES = 4

WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

ANOMALY_METRICS = (
    "MILK_COLLECTION_VOLUME",
    "MILK_QUALITY_FAT_SNF",
    "FEED_DEMAND",
    "OPERATING_EXPENSE",
    "OPERATING_INCOME",
)

# Metric-specific statistical thresholds (avoid blind uniform thresholding)
_METRIC_THRESHOLDS: dict[str, dict[str, float]] = {
    "MILK_COLLECTION_VOLUME": {"mod_z": 3.5, "roll_z": 3.0, "min_pct": 20.0, "hybrid_mz": 3.0},
    "MILK_QUALITY_FAT_SNF": {"mod_z": 4.0, "roll_z": 3.5, "min_pct": 10.0, "hybrid_mz": 3.5},
    "FEED_DEMAND": {"mod_z": 3.5, "roll_z": 3.0, "min_pct": 25.0, "hybrid_mz": 3.0},
    "OPERATING_EXPENSE": {"mod_z": 3.5, "roll_z": 3.0, "min_pct": 25.0, "hybrid_mz": 3.0},
    "OPERATING_INCOME": {"mod_z": 3.5, "roll_z": 3.0, "min_pct": 25.0, "hybrid_mz": 3.0},
}


class AnomalyRecord(BaseModel):
    """Structured explainable anomaly record."""

    anomaly_id: str
    metric: str
    observation_date: str
    weekday: str
    observed_value: float
    expected_value: float
    deviation: float
    deviation_percent: float | None
    anomaly_score: float
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    explanation_certainty: Literal["LOW", "MODERATE", "HIGH"]
    baseline_type: Literal["weekday_conditioned", "rolling_28d_fallback"]
    detection_method: str
    explanation: str
    recommended_action: str
    data_source: Literal["LIVE_MONGODB", "SYNTHETIC_CSV_DEMO"]


def _modified_z_score(value: float, baseline: np.ndarray) -> float:
    """Compute robust Modified Z-Score using median and MAD."""
    if len(baseline) < 4:
        return 0.0
    med = float(np.median(baseline))
    abs_dev = np.abs(baseline - med)
    mad = float(np.median(abs_dev))
    if mad > 1e-6:
        return 0.6745 * (value - med) / mad
    mean_ad = float(np.mean(abs_dev))
    if mean_ad > 1e-6:
        return (value - med) / (1.2533 * mean_ad)
    std = float(np.std(baseline))
    if std > 1e-6:
        return (value - float(np.mean(baseline))) / std
    if abs(value - med) > 1e-6:
        scale = max(abs(med) * 0.05, 1e-3)
        return (value - med) / scale
    return 0.0


def _rolling_z_score(value: float, baseline: np.ndarray) -> float:
    """Compute standard rolling Z-score."""
    if len(baseline) < 4:
        return 0.0
    mean = float(np.mean(baseline))
    std = float(np.std(baseline))
    if std <= 1e-6:
        return 0.0
    return (value - mean) / std


def _select_causal_baseline(
    arr: np.ndarray,
    weekdays: list[int],
    idx: int,
) -> tuple[np.ndarray, Literal["weekday_conditioned", "rolling_28d_fallback"]]:
    """Select strictly prior same-weekday baseline when >= MIN_WEEKDAY_SAMPLES exist, else 28d fallback."""
    target_wd = weekdays[idx]
    wd_vals = [
        float(arr[j])
        for j in range(max(0, idx - 84), idx)
        if weekdays[j] == target_wd and not math.isnan(float(arr[j]))
    ]
    if len(wd_vals) >= MIN_WEEKDAY_SAMPLES:
        return np.asarray(wd_vals[-12:], dtype=float), "weekday_conditioned"

    raw_base = arr[max(0, idx - 28) : idx]
    clean_base = raw_base[~np.isnan(raw_base)]
    return clean_base, "rolling_28d_fallback"


def _classify_severity(score: float, abs_mod_z: float) -> Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]:
    """Documented severity thresholds separating magnitude from causal certainty."""
    if score >= 85.0 or abs_mod_z >= 6.0:
        return "CRITICAL"
    if score >= 65.0 or abs_mod_z >= 4.5:
        return "HIGH"
    if score >= 45.0 or abs_mod_z >= 3.5:
        return "MEDIUM"
    return "LOW"


def _build_explanation_and_action(
    metric: str,
    observed: float,
    expected: float,
    pct_dev: float | None,
    weekday_name: str,
    baseline_type: str,
) -> tuple[str, str]:
    direction = "above" if observed >= expected else "below"
    pct_txt = f" ({pct_dev:+.1f}% vs {weekday_name} baseline)" if pct_dev is not None else ""
    base_desc = f"historical {weekday_name}s" if baseline_type == "weekday_conditioned" else "recent historical baseline"
    if metric == "MILK_COLLECTION_VOLUME":
        if observed < expected:
            return (
                f"Milk collection ({observed:.2f} L) is significantly below {base_desc} ({expected:.2f} L){pct_txt}.",
                "Verify original collection entries, review farmer delivery logs, and check for transport or chilling disruptions.",
            )
        return (
            f"Milk collection ({observed:.2f} L) is unusually above {base_desc} ({expected:.2f} L){pct_txt}.",
            "Verify collection entries for duplicate recording or unexpected bulk intake.",
        )
    if metric == "MILK_QUALITY_FAT_SNF":
        return (
            f"Fat and SNF measurements (combined quality index {observed:.2f}) show an unusual deviation from {base_desc} ({expected:.2f}){pct_txt}.",
            "Recheck milk analyzer calibration, review sample testing logs, and inspect affected shift collections.",
        )
    if metric == "FEED_DEMAND":
        return (
            f"Feed demand ({observed:.2f} units) is unusually {direction} {base_desc} ({expected:.2f} units){pct_txt}.",
            "Check feed sales entries, verify inventory stock movements, and confirm whether unusual bulk orders occurred outside normal restocking.",
        )
    if metric == "OPERATING_EXPENSE":
        return (
            f"Operating expenses ({observed:.2f}) are significantly {direction} {base_desc} ({expected:.2f}){pct_txt}.",
            "Review financial expense vouchers, verify transaction amounts, and confirm emergency or one-off payouts.",
        )
    return (
        f"Recorded operating income ({observed:.2f}) is considerably {direction} {base_desc} ({expected:.2f}){pct_txt}.",
        "Review milk and feed sales receipts, check settlement delays, and verify recorded income entries.",
    )


def _fit_isolation_forest_scores(
    values: np.ndarray,
    dates: list[str],
    *,
    extra_cols: list[np.ndarray] | None = None,
) -> tuple[np.ndarray, np.ndarray, Pipeline | None, list[str]]:
    """Chronologically fit weekday-aware IsolationForest on initial baseline slice without leakage."""
    n = len(values)
    if n < MIN_IFOREST_DAYS:
        return np.zeros(n, dtype=bool), np.zeros(n, dtype=float), None, []

    weekdays = [date.fromisoformat(d).weekday() for d in dates]
    rows: list[dict[str, float]] = []
    feature_names = [
        "value",
        "lag_1",
        "rolling_median_7",
        "rolling_std_7",
        "pct_diff_weekday_baseline",
        "dow_sin",
        "dow_cos",
    ]
    if extra_cols:
        for idx_c in range(len(extra_cols)):
            feature_names.append(f"extra_{idx_c}")

    for i in range(7, n):
        if math.isnan(float(values[i])):
            continue
        hist_7 = values[i - 7 : i]
        hist_7_clean = hist_7[~np.isnan(hist_7)]
        if len(hist_7_clean) == 0:
            continue
        med7 = float(np.median(hist_7_clean))
        std7 = float(np.std(hist_7_clean))
        wd_base, _ = _select_causal_baseline(values, weekdays, i)
        ref_val = float(np.median(wd_base)) if len(wd_base) > 0 else med7
        pct_diff = ((values[i] - ref_val) / abs(ref_val) * 100.0) if abs(ref_val) > 1e-6 else 0.0
        wd = weekdays[i]
        row = {
            "value": float(values[i]),
            "lag_1": float(values[i - 1]) if not math.isnan(float(values[i - 1])) else med7,
            "rolling_median_7": med7,
            "rolling_std_7": std7,
            "pct_diff_weekday_baseline": float(pct_diff),
            "dow_sin": math.sin(2.0 * math.pi * wd / 7.0),
            "dow_cos": math.cos(2.0 * math.pi * wd / 7.0),
        }
        if extra_cols:
            for idx_c, arr in enumerate(extra_cols):
                row[f"extra_{idx_c}"] = float(arr[i]) if not math.isnan(float(arr[i])) else 0.0
        row["_orig_idx"] = float(i)
        rows.append(row)

    if len(rows) < 14:
        return np.zeros(n, dtype=bool), np.zeros(n, dtype=float), None, []

    df_all = pd.DataFrame(rows)
    orig_indices = df_all["_orig_idx"].astype(int).to_numpy()
    X = df_all[feature_names]
    fit_end = max(14, int(round(len(X) * 0.5)))
    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("iforest", IsolationForest(contamination=0.015, random_state=42)),
        ]
    )
    pipe.fit(X.iloc[:fit_end])
    preds = pipe.predict(X)
    raw_scores = -pipe.named_steps["iforest"].decision_function(pipe.named_steps["scaler"].transform(X))

    flags = np.zeros(n, dtype=bool)
    scores = np.zeros(n, dtype=float)
    flags[orig_indices] = preds == -1
    scores[orig_indices] = np.clip((raw_scores + 0.15) * 150.0, 0.0, 100.0)
    return flags, scores, pipe, feature_names


class AnomalyDetectionService:
    """Hybrid weekday-aware statistical + Isolation Forest anomaly detector."""

    def __init__(
        self,
        *,
        collection_repo: MilkCollectionRepository,
        feed_sale_repo: FeedSaleRepository,
        finance_repo: FinancialTransactionRepository,
        model_registry: ModelRegistryService,
        audit_service: AuditService,
    ) -> None:
        self._collections = collection_repo
        self._feed_sales = feed_sale_repo
        self._finance = finance_repo
        self._registry = model_registry
        self._audit = audit_service

    def _detect_on_series(
        self,
        *,
        metric: str,
        dates: list[str],
        values: list[float],
        data_source: Literal["LIVE_MONGODB", "SYNTHETIC_CSV_DEMO"],
        extra_cols: list[np.ndarray] | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], Pipeline | None, list[str]]:
        if len(dates) < MIN_ANOMALY_HISTORY_DAYS:
            return [], [], None, []

        arr = np.asarray(values, dtype=float)
        weekdays = [date.fromisoformat(d).weekday() for d in dates]
        if_flags, if_scores, if_pipe, if_features = _fit_isolation_forest_scores(
            arr, dates, extra_cols=extra_cols
        )
        thresh = _METRIC_THRESHOLDS.get(
            metric,
            {"mod_z": 3.5, "roll_z": 3.0, "min_pct": 20.0, "hybrid_mz": 3.0},
        )

        timeline: list[dict[str, Any]] = []
        anomalies: list[dict[str, Any]] = []
        seq = 1
        certainty: Literal["LOW", "MODERATE", "HIGH"] = (
            "HIGH" if len(dates) >= 60 else ("MODERATE" if len(dates) >= 28 else "LOW")
        )

        for i in range(7, len(dates)):
            obs = float(arr[i])
            if math.isnan(obs):
                continue
            baseline, baseline_type = _select_causal_baseline(arr, weekdays, i)
            if len(baseline) < 4:
                continue
            expected = float(np.median(baseline))
            if math.isnan(expected):
                continue

            mod_z = _modified_z_score(obs, baseline)
            roll_z = _rolling_z_score(obs, baseline)
            pct_dev = ((obs - expected) / abs(expected) * 100.0) if abs(expected) > 1e-6 else None

            extra_mod_z = 0.0
            if extra_cols:
                for col_arr in extra_cols:
                    col_base, _ = _select_causal_baseline(col_arr, weekdays, i)
                    if len(col_base) >= 4:
                        extra_mod_z = max(extra_mod_z, abs(_modified_z_score(float(col_arr[i]), col_base)))

            abs_mz = max(abs(mod_z), extra_mod_z)
            abs_rz = abs(roll_z)
            abs_pct = abs(pct_dev) if pct_dev is not None else 0.0
            if_hit = bool(if_flags[i])
            if_score = float(if_scores[i])

            stat_trigger = (
                abs_mz >= thresh["mod_z"] and abs_pct >= thresh["min_pct"]
            ) or (abs_rz >= thresh["roll_z"] and abs_pct >= thresh["min_pct"] * 1.2)
            hybrid_trigger = if_hit and abs_mz >= thresh["hybrid_mz"] and abs_pct >= thresh["min_pct"]

            wd_name = WEEKDAY_NAMES[weekdays[i]]
            timeline.append(
                {
                    "date": dates[i],
                    "weekday": wd_name,
                    "metric": metric,
                    "observed": round(obs, 2),
                    "expected": round(expected, 2),
                    "baseline_type": baseline_type,
                    "is_anomaly": bool(stat_trigger or hybrid_trigger),
                }
            )

            if not (stat_trigger or hybrid_trigger):
                continue

            stat_score = min(100.0, abs_mz * 14.0 + min(abs_pct, 100.0) * 0.25)
            score = round(
                (0.65 * stat_score + 0.35 * if_score) if if_pipe is not None else stat_score,
                2,
            )
            severity = _classify_severity(score, abs_mz)
            method = (
                "HYBRID_WEEKDAY_ISOLATION_FOREST"
                if (if_pipe is not None and if_hit)
                else "STATISTICAL_WEEKDAY_MODIFIED_Z"
            )
            explanation, action = _build_explanation_and_action(
                metric, obs, expected, pct_dev, wd_name, baseline_type
            )
            rec = AnomalyRecord(
                anomaly_id=f"ANOM-{metric[:4]}-{seq:03d}",
                metric=metric,
                observation_date=dates[i],
                weekday=wd_name,
                observed_value=round(obs, 2),
                expected_value=round(expected, 2),
                deviation=round(obs - expected, 2),
                deviation_percent=round(pct_dev, 2) if pct_dev is not None else None,
                anomaly_score=score,
                severity=severity,
                explanation_certainty=certainty,
                baseline_type=baseline_type,
                detection_method=method,
                explanation=explanation,
                recommended_action=action,
                data_source=data_source,
            )
            anomalies.append(rec.model_dump())
            seq += 1

        return anomalies, timeline, if_pipe, if_features

    def detect_live_anomalies(
        self,
        actor: ActorContext | None,
        *,
        persist_iforest_models: bool = False,
        log_audit: bool = True,
    ) -> dict[str, Any]:
        """Run anomaly detection on live MongoDB operational collections (read-only on ops)."""
        verified = authorize(
            actor,
            Permission.AI_RECOMMENDATIONS_READ,
            audit_service=self._audit,
            module="anomaly_detection",
        )
        try:
            colls = [c for c in self._collections.list_all_for_forecasting() if c.get("status") != "VOIDED"]
            sales = [s for s in self._feed_sales.list_all_for_forecasting() if s.get("status") != "CANCELLED"]
            fin_txs = [t for t in self._finance.list_all_for_forecasting() if t.get("status") != "CANCELLED"]

            series_bundle = self._aggregate_records(colls=colls, feed_sales=sales, finance_txs=fin_txs)
            return self._run_detection_bundle(
                actor=verified,
                series_bundle=series_bundle,
                data_source="LIVE_MONGODB",
                persist_iforest_models=persist_iforest_models,
                log_audit=log_audit,
            )
        except Exception as exc:
            if log_audit:
                self._audit.safe_log_event(
                    actor_id=verified.user_id,
                    actor_username=verified.username,
                    actor_role=verified.role.value,
                    action="detect_anomalies",
                    module="anomaly_detection",
                    outcome=AuditOutcome.FAILURE,
                    metadata={"data_source": "LIVE_MONGODB", "error_type": type(exc).__name__},
                )
            raise

    def detect_synthetic_anomalies(
        self,
        actor: ActorContext | None,
        *,
        milk_csv: str | Path = Path("data/synthetic/milk_collections_synthetic.csv"),
        feed_csv: str | Path = Path("data/synthetic/feed_sales_synthetic.csv"),
        finance_csv: str | Path = Path("data/synthetic/financial_tx_synthetic.csv"),
    ) -> dict[str, Any]:
        """Run isolated anomaly detection on synthetic CSVs (never touches MongoDB)."""
        verified = authorize(
            actor,
            Permission.AI_RECOMMENDATIONS_READ,
            audit_service=self._audit,
            module="anomaly_detection",
        )
        colls = self._read_csv_rows(Path(milk_csv))
        sales = self._read_csv_rows(Path(feed_csv))
        fin_txs = self._read_csv_rows(Path(finance_csv))

        series_bundle = self._aggregate_records(colls=colls, feed_sales=sales, finance_txs=fin_txs)
        out = self._run_detection_bundle(
            actor=verified,
            series_bundle=series_bundle,
            data_source="SYNTHETIC_CSV_DEMO",
            persist_iforest_models=False,
        )
        out["is_synthetic_demo"] = True
        out["synthetic_warning"] = "SYNTHETIC DEMO ONLY – NOT REAL DAIRY BUSINESS PERFORMANCE"
        return out

    def evaluate_synthetic_benchmark(
        self,
        actor: ActorContext | None,
        *,
        milk_csv: str | Path = Path("data/synthetic/milk_collections_synthetic.csv"),
        feed_csv: str | Path = Path("data/synthetic/feed_sales_synthetic.csv"),
        finance_csv: str | Path = Path("data/synthetic/financial_tx_synthetic.csv"),
        metadata_json: str | Path = Path("data/synthetic/anomalies_metadata.json"),
    ) -> dict[str, Any]:
        """Evaluate overall & per-metric precision/recall/F1 against 5 labelled anomalies."""
        detection = self.detect_synthetic_anomalies(
            actor,
            milk_csv=milk_csv,
            feed_csv=feed_csv,
            finance_csv=finance_csv,
        )
        meta_path = Path(metadata_json)
        if not meta_path.exists():
            raise ValidationError(f"Anomaly metadata file not found: {meta_path}", field="metadata_json")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        truth = meta.get("anomalies", [])

        def _truth_to_metric(dataset: str, label: str) -> str:
            if "QUALITY" in label:
                return "MILK_QUALITY_FAT_SNF"
            if "milk" in dataset.lower():
                return "MILK_COLLECTION_VOLUME"
            if "feed" in dataset.lower():
                return "FEED_DEMAND"
            if "EXPENSE" in label:
                return "OPERATING_EXPENSE"
            return "OPERATING_INCOME"

        truth_by_metric: dict[str, set[str]] = defaultdict(set)
        for t in truth:
            truth_by_metric[_truth_to_metric(t["dataset"], t["label"])].add(t["date"])

        pred_by_metric: dict[str, set[str]] = defaultdict(set)
        alerts_by_weekday: dict[str, int] = {wd: 0 for wd in WEEKDAY_NAMES}
        alerts_by_metric: dict[str, int] = {m: 0 for m in ANOMALY_METRICS}

        truth_pair_set = {(m, d) for m, ds in truth_by_metric.items() for d in ds}
        for a in detection["anomalies"]:
            m = a["metric"]
            d = a["observation_date"]
            pred_by_metric[m].add(d)
            alerts_by_metric[m] = alerts_by_metric.get(m, 0) + 1
            alerts_by_weekday[a["weekday"]] = alerts_by_weekday.get(a["weekday"], 0) + 1
            a["is_labelled_truth"] = (m, d) in truth_pair_set
            a["alert_classification"] = "CONFIRMED_LABELLED" if a["is_labelled_truth"] else "UNLABELLED_ALERT"

        per_metric: dict[str, dict[str, Any]] = {}
        total_tp = total_fp = total_fn = 0
        matched_keys: list[str] = []
        unlabelled_keys: list[str] = []
        missed_keys: list[str] = []

        for m in ANOMALY_METRICS:
            t_dates = truth_by_metric.get(m, set())
            p_dates = pred_by_metric.get(m, set())
            tp_set = sorted(t_dates & p_dates)
            fp_set = sorted(p_dates - t_dates)
            fn_set = sorted(t_dates - p_dates)
            tp, fp, fn = len(tp_set), len(fp_set), len(fn_set)
            total_tp += tp
            total_fp += fp
            total_fn += fn
            matched_keys.extend(f"{m}:{d}" for d in tp_set)
            unlabelled_keys.extend(f"{m}:{d}" for d in fp_set)
            missed_keys.extend(f"{m}:{d}" for d in fn_set)
            prec = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
            rec = round(tp / (tp + fn), 4) if (tp + fn) > 0 else None
            f1 = round(2 * prec * rec / (prec + rec), 4) if (rec is not None and (prec + rec) > 0) else 0.0
            per_metric[m] = {
                "labelled_count": len(t_dates),
                "detected_labelled": tp,
                "true_positives": tp,
                "unlabelled_alerts": fp,
                "false_negatives": fn,
                "total_alerts": len(p_dates),
                "precision": prec,
                "recall": rec,
                "f1_score": f1,
            }

        precision = round(total_tp / (total_tp + total_fp), 4) if (total_tp + total_fp) > 0 else 0.0
        recall = round(total_tp / (total_tp + total_fn), 4) if (total_tp + total_fn) > 0 else 0.0
        f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) > 0 else 0.0

        return {
            "is_synthetic_demo": True,
            "synthetic_warning": "SYNTHETIC DEMO ONLY – NOT REAL DAIRY BUSINESS PERFORMANCE",
            "total_labelled": len(truth_pair_set),
            "total_detected": total_tp + total_fp,
            "true_positives": total_tp,
            "false_positives": total_fp,
            "unlabelled_alerts": total_fp,
            "false_negatives": total_fn,
            "precision": precision,
            "recall": recall,
            "f1_score": f1,
            "per_metric": per_metric,
            "alerts_by_metric": alerts_by_metric,
            "alerts_by_weekday": alerts_by_weekday,
            "matched_keys": matched_keys,
            "false_positive_keys": unlabelled_keys,
            "unlabelled_alert_keys": unlabelled_keys,
            "missed_keys": missed_keys,
            "limitation_note": (
                "Evaluated against 5 injected synthetic anomalies; unlabelled alerts (e.g., linked downstream "
                "revenue/expense drops on anomaly dates) are not automatically confirmed false positives."
            ),
            "detection_result": detection,
        }

    def load_or_validate_iforest_artifact(
        self,
        actor: ActorContext | None,
        metric: str,
    ) -> dict[str, Any] | None:
        """Safely inspect/load persisted IsolationForest artifact from ModelRegistryService."""
        verified = authorize(
            actor,
            Permission.MODELS_READ,
            audit_service=self._audit,
            module="anomaly_detection",
        )
        model_name = f"ANOMALY_IFOREST_{metric.upper()}"
        models = self._registry.list_models(verified, model_name=model_name, is_active=True)
        if not models:
            return None
        doc = models[0]
        try:
            bundle = self._registry.load_artifact(doc)
            if not isinstance(bundle, dict) or "estimator" not in bundle or "feature_names" not in bundle:
                return None
            return {"model_meta": doc, "bundle": bundle}
        except DairyMitraError:
            return None

    def _read_csv_rows(self, path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            raise ValidationError(f"Dataset file not found: {path}", field="csv_path")
        with path.open("r", encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))

    def _aggregate_records(
        self,
        *,
        colls: list[dict[str, Any]],
        feed_sales: list[dict[str, Any]],
        finance_txs: list[dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        milk_vol: dict[str, float] = defaultdict(float)
        fat_sum: dict[str, float] = defaultdict(float)
        snf_sum: dict[str, float] = defaultdict(float)
        milk_cnt: dict[str, int] = defaultdict(int)
        for r in colls:
            d = r["collection_date"]
            milk_vol[d] += float(r["quantity_liters"])
            fat_sum[d] += float(r["fat_percent"])
            snf_sum[d] += float(r["snf_percent"])
            milk_cnt[d] += 1

        feed_qty: dict[str, float] = defaultdict(float)
        for r in feed_sales:
            feed_qty[r["sale_date"]] += float(r["quantity"])

        exp_amt: dict[str, float] = defaultdict(float)
        inc_amt: dict[str, float] = defaultdict(float)
        for r in finance_txs:
            d = r["transaction_date"]
            if r["tx_type"] == "EXPENSE":
                exp_amt[d] += float(r["amount"])
            else:
                inc_amt[d] += float(r["amount"])

        milk_dates = sorted(milk_vol)
        quality_vals = [
            (fat_sum[d] / milk_cnt[d]) + (snf_sum[d] / milk_cnt[d])
            for d in milk_dates
        ]
        fat_arr = np.asarray([fat_sum[d] / milk_cnt[d] for d in milk_dates], dtype=float)
        snf_arr = np.asarray([snf_sum[d] / milk_cnt[d] for d in milk_dates], dtype=float)

        feed_dates = sorted(feed_qty)
        exp_dates = sorted(exp_amt)
        inc_dates = sorted(inc_amt)
        return {
            "MILK_COLLECTION_VOLUME": {"dates": milk_dates, "values": [milk_vol[d] for d in milk_dates]},
            "MILK_QUALITY_FAT_SNF": {
                "dates": milk_dates,
                "values": quality_vals,
                "extra_cols": [fat_arr, snf_arr] if milk_dates else None,
            },
            "FEED_DEMAND": {"dates": feed_dates, "values": [feed_qty[d] for d in feed_dates]},
            "OPERATING_EXPENSE": {"dates": exp_dates, "values": [exp_amt[d] for d in exp_dates]},
            "OPERATING_INCOME": {"dates": inc_dates, "values": [inc_amt[d] for d in inc_dates]},
        }

    def _run_detection_bundle(
        self,
        *,
        actor: ActorContext,
        series_bundle: dict[str, dict[str, Any]],
        data_source: Literal["LIVE_MONGODB", "SYNTHETIC_CSV_DEMO"],
        persist_iforest_models: bool,
        log_audit: bool = True,
    ) -> dict[str, Any]:
        all_anomalies: list[dict[str, Any]] = []
        all_timelines: list[dict[str, Any]] = []
        insufficient_metrics: list[str] = []

        for metric, payload in series_bundle.items():
            dates = payload["dates"]
            values = payload["values"]
            if len(dates) < MIN_ANOMALY_HISTORY_DAYS:
                insufficient_metrics.append(metric)
                continue
            anoms, tline, if_pipe, if_features = self._detect_on_series(
                metric=metric,
                dates=dates,
                values=values,
                data_source=data_source,
                extra_cols=payload.get("extra_cols"),
            )
            all_anomalies.extend(anoms)
            all_timelines.extend(tline)

            if (
                persist_iforest_models
                and data_source == "LIVE_MONGODB"
                and if_pipe is not None
                and has_permission(actor, Permission.MODELS_MANAGE)
            ):
                self._registry.register_model_version(
                    actor,
                    model_name=f"ANOMALY_IFOREST_{metric}",
                    model_type="IsolationForest",
                    target_domain="ANOMALY_DETECTION",
                    model_object={
                        "estimator": if_pipe,
                        "feature_names": if_features,
                        "data_source": data_source,
                    },
                    training_date_range={"start_date": dates[0], "end_date": dates[-1]},
                    feature_names=if_features,
                    metrics={"days_fitted": len(dates), "anomalies_flagged": len(anoms)},
                    baseline_metrics={},
                    beats_baseline=True,
                    config={"contamination": 0.015, "min_days": MIN_IFOREST_DAYS},
                    metadata={"data_source": data_source},
                    activate=True,
                )

        all_anomalies.sort(key=lambda a: a["observation_date"], reverse=True)
        high_or_crit = sum(1 for a in all_anomalies if a["severity"] in ("HIGH", "CRITICAL"))
        metrics_affected = sorted({a["metric"] for a in all_anomalies})
        latest_date = all_anomalies[0]["observation_date"] if all_anomalies else None

        status = (
            "INSUFFICIENT_DATA"
            if len(insufficient_metrics) == len(series_bundle)
            else "COMPLETED"
        )
        if log_audit:
            self._audit.safe_log_event(
                actor_id=actor.user_id,
                actor_username=actor.username,
                actor_role=actor.role.value,
                action="detect_anomalies",
                module="anomaly_detection",
                outcome=AuditOutcome.SUCCESS,
                metadata={
                    "status": status,
                    "data_source": data_source,
                    "total_anomalies": len(all_anomalies),
                    "high_and_critical_count": high_or_crit,
                    "metrics_affected": metrics_affected,
                    "insufficient_count": len(insufficient_metrics),
                },
            )
        return {
            "status": status,
            "data_source": data_source,
            "total_anomalies": len(all_anomalies),
            "high_and_critical_count": high_or_crit,
            "metrics_affected": metrics_affected,
            "latest_anomaly_date": latest_date,
            "insufficient_metrics": insufficient_metrics,
            "anomalies": all_anomalies,
            "timelines": all_timelines,
            "disclaimer": (
                "Anomalies indicate statistical or multivariate deviations for operator investigation; "
                "they do not prove fraud, cattle disease, or equipment failure."
            ),
        }
