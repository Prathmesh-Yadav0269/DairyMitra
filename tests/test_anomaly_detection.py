"""Tests for Phase 4 Hybrid Statistical + Isolation Forest Anomaly Detection."""

from datetime import date, timedelta
import math
from pathlib import Path

import numpy as np
import pytest

from src.core.exceptions import AuthenticationError
from src.services.anomaly_service import (
    _classify_severity,
    _modified_z_score,
    _rolling_z_score,
)
from src.services.system_service import AppContainer


def test_statistical_z_scores_and_severity_thresholds() -> None:
    baseline = np.array([100.0, 102.0, 98.0, 101.0, 99.0, 100.5, 99.5, 101.0])
    assert abs(_modified_z_score(100.0, baseline)) < 1.0
    assert _modified_z_score(150.0, baseline) > 10.0
    assert _rolling_z_score(150.0, baseline) > 10.0

    assert _classify_severity(90.0, 7.0) == "CRITICAL"
    assert _classify_severity(70.0, 4.8) == "HIGH"
    assert _classify_severity(50.0, 3.6) == "MEDIUM"
    assert _classify_severity(30.0, 2.6) == "LOW"


def test_anomaly_service_requires_auth_and_handles_insufficient_history(
    container: AppContainer,
    admin_actor,
) -> None:
    with pytest.raises(AuthenticationError):
        container.anomaly_service.detect_live_anomalies(None)

    res = container.anomaly_service.detect_live_anomalies(admin_actor)
    assert res["status"] == "INSUFFICIENT_DATA"
    assert res["total_anomalies"] == 0


def test_normal_observations_and_missing_values_handled_safely(
    container: AppContainer,
    admin_actor,
) -> None:
    svc = container.anomaly_service
    dates = [(date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(35)]
    # Steady normal series with one NaN observation
    values = [100.0 + (i % 3) * 0.5 for i in range(35)]
    values[20] = math.nan

    anoms, tline, if_pipe, _ = svc._detect_on_series(
        metric="MILK_COLLECTION_VOLUME",
        dates=dates,
        values=values,
        data_source="LIVE_MONGODB",
    )
    assert if_pipe is not None
    assert len(anoms) == 0
    assert len(tline) == 27  # 35 - 7 warmup - 1 NaN skipped


def test_hybrid_iforest_and_model_registry_artifact_safety(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="ANOM-F1",
        full_name="Anomaly Test Farmer",
        contact_number="9876543210",
        village="Pune",
        address="Road 9",
    )
    start = date(2026, 1, 1)
    for i in range(32):
        qty = 100.0 + (i % 4) * 1.5
        if i == 29:
            qty = 25.0  # sudden drop
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters=f"{qty:.2f}",
            fat_percent="4.2",
            snf_percent="8.5",
            manual_rate="45.0",
            collection_datetime=(start + timedelta(days=i)).isoformat(),
        )

    res = container.anomaly_service.detect_live_anomalies(
        admin_actor,
        persist_iforest_models=True,
    )
    assert res["status"] == "COMPLETED"
    assert res["total_anomalies"] >= 1
    first = res["anomalies"][0]
    assert first["observation_date"] == (start + timedelta(days=29)).isoformat()
    assert first["severity"] in ("MEDIUM", "HIGH", "CRITICAL")
    assert "Verify original collection entries" in first["recommended_action"]

    loaded = container.anomaly_service.load_or_validate_iforest_artifact(
        admin_actor,
        "MILK_COLLECTION_VOLUME",
    )
    assert loaded is not None and "estimator" in loaded["bundle"]

    # Missing/deleted artifact handled safely (returns None instead of crashing)
    Path(loaded["model_meta"]["artifact_path"]).unlink()
    assert (
        container.anomaly_service.load_or_validate_iforest_artifact(
            admin_actor,
            "MILK_COLLECTION_VOLUME",
        )
        is None
    )


def test_synthetic_anomaly_benchmark_isolated_from_database(
    container: AppContainer,
    admin_actor,
    fake_db,
) -> None:
    bench = container.anomaly_service.evaluate_synthetic_benchmark(admin_actor)
    assert bench["is_synthetic_demo"] is True
    assert "SYNTHETIC DEMO ONLY" in bench["synthetic_warning"]
    assert bench["total_labelled"] == 5
    assert bench["true_positives"] == 5
    assert bench["recall"] == 1.0
    assert bench["precision"] > 0.4
    assert "per_metric" in bench
    assert bench["per_metric"]["FEED_DEMAND"]["unlabelled_alerts"] <= 2

    # Must NEVER insert synthetic data or models into database
    assert fake_db["milk_collections"].count_documents({}) == 0
    assert fake_db["ml_models"].count_documents({}) == 0


def test_weekday_conditioned_baseline_distinguishes_normal_restocking_from_spike(
    container: AppContainer,
    admin_actor,
) -> None:
    svc = container.anomaly_service
    # 70 days where Tue & Sat are normally 2x higher than other days, plus 1 genuine Tue spike
    start = date(2026, 1, 5)  # Monday
    dates = [(start + timedelta(days=i)).isoformat() for i in range(70)]
    values = [25.0 if (start + timedelta(days=i)).weekday() in (1, 5) else 10.0 for i in range(70)]
    # Inject genuine spike on day 64 (Tuesday)
    values[64] = 85.0

    anoms, _, _, _ = svc._detect_on_series(
        metric="FEED_DEMAND",
        dates=dates,
        values=values,
        data_source="SYNTHETIC_CSV_DEMO",
    )
    flagged_dates = [a["observation_date"] for a in anoms]
    assert dates[64] in flagged_dates
    # Normal recurring Tue/Sat restocking after weekday warmup (>= 4 occurrences) should NOT be flagged
    late_normal = [d for d in flagged_dates if d != dates[64] and d >= dates[35]]
    assert late_normal == []


def test_insufficient_weekday_history_falls_back_and_no_future_leakage(
    container: AppContainer,
    admin_actor,
) -> None:
    svc = container.anomaly_service
    dates = [(date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(20)]
    vals_a = [50.0 + (i % 2) for i in range(20)]
    vals_b = list(vals_a)
    vals_b[-1] = 500.0  # Extreme future spike on final day

    anoms_a, tline_a, _, _ = svc._detect_on_series(
        metric="MILK_COLLECTION_VOLUME",
        dates=dates,
        values=vals_a,
        data_source="LIVE_MONGODB",
    )
    anoms_b, tline_b, _, _ = svc._detect_on_series(
        metric="MILK_COLLECTION_VOLUME",
        dates=dates,
        values=vals_b,
        data_source="LIVE_MONGODB",
    )
    assert tline_a[0]["baseline_type"] == "rolling_28d_fallback"
    # Strictly causal: altering final day must not change any prior day's expected baseline or flags
    assert tline_a[:-1] == tline_b[:-1]
    assert len(anoms_a) == 0
    assert [a["observation_date"] for a in anoms_b] == [dates[-1]]
