"""Tests for Phase 4 Time-Aware ML Forecasting, SHAP Explainability, and Model Registry."""

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from src.services.forecasting_service import (
    MIN_HISTORY_DAYS,
    SHAP_CAUSATION_LIMITATION,
    _prepare_supervised_frame,
)
from src.services.system_service import AppContainer


def _seed_daily_operations(container: AppContainer, admin_actor, days: int = 24) -> dict:
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="ML-F-01",
        full_name="ML Farmer",
        contact_number="9899000001",
        village="Baramati",
        address="Road 1",
    )
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="ML-FEED-01",
        name="ML Feed",
        category="CATTLE_FEED",
        unit="BAG",
        initial_stock="500",
        unit_cost="1000",
    )
    start = date(2026, 11, 1)
    for i in range(days):
        d_str = (start + timedelta(days=i)).isoformat()
        qty = 40.0 + (i % 7) * 2.5 + i * 0.4
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters=f"{qty:.2f}",
            fat_percent="4.20",
            snf_percent="8.50",
            manual_rate="45.00",
            collection_datetime=d_str,
        )
        container.feed_sale_service.record_feed_sale(
            admin_actor,
            farmer_id=farmer["id"],
            item_id=item["id"],
            quantity=f"{5.0 + (i % 4):.2f}",
            unit_price="1100.00",
            payment_method="CASH",
            sale_datetime=d_str,
        )
    return farmer


def test_forecast_rejects_insufficient_historical_data(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="SHORT-F1",
        full_name="Short History",
        contact_number="9800112233",
        village="Pune",
        address="Lane 1",
    )
    for day in range(5):
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters="10.00",
            fat_percent="4.0",
            snf_percent="8.5",
            manual_rate="40",
            collection_datetime=(date(2026, 12, 1) + timedelta(days=day)).isoformat(),
        )

    res = container.forecasting_service.train_and_forecast(
        admin_actor,
        target_domain="MILK_COLLECTION_VOLUME",
        horizon_days=5,
    )
    assert res["status"] == "INSUFFICIENT_DATA"
    assert res["available_days"] == 5
    assert res["required_days"] == MIN_HISTORY_DAYS
    assert res["is_forecast"] is False


def test_feature_engineering_is_strictly_causal_without_leakage() -> None:
    dates = [date(2026, 11, 1) + timedelta(days=i) for i in range(18)]
    values_a = [float(10 + i) for i in range(18)]
    values_b = list(values_a)
    values_b[15:] = [9999.0, 8888.0, 7777.0]

    X_a, y_a, _ = _prepare_supervised_frame(dates, values_a)
    X_b, y_b, _ = _prepare_supervised_frame(dates, values_b)

    # All feature rows strictly before index 15 (7..14 -> rows 0..7) must be byte-identical
    assert np.allclose(X_a.iloc[:8].to_numpy(), X_b.iloc[:8].to_numpy())
    assert np.allclose(y_a[:8], y_b[:8])


def test_ml_forecast_shap_and_model_registry_versioning(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = _seed_daily_operations(container, admin_actor, days=24)

    fc1 = container.forecasting_service.train_and_forecast(
        admin_actor,
        target_domain="MILK_COLLECTION_VOLUME",
        horizon_days=7,
        register_model=True,
    )
    assert fc1["status"] == "COMPLETED"
    assert fc1["is_forecast"] is True
    assert fc1["model_version"] == 1
    assert len(fc1["predictions"]) == 7
    assert "NaiveLastValue" in fc1["evaluation"]["baselines"]
    assert "MovingAvg7" in fc1["evaluation"]["baselines"]
    assert fc1["limitations"] == SHAP_CAUSATION_LIMITATION

    # SHAP global & per-prediction explanations verified
    assert len(fc1["shap_global_importance"]) == 12
    assert abs(sum(x["importance_percent"] for x in fc1["shap_global_importance"]) - 100.0) < 0.5
    first_pred = fc1["predictions"][0]
    assert "lower_95" in first_pred and "upper_95" in first_pred
    assert len(first_pred["explanation"]["top_factors"]) == 4

    # Train second version -> v2 created, v1 preserved in history & retired
    fc2 = container.forecasting_service.train_and_forecast(
        admin_actor,
        target_domain="MILK_COLLECTION_VOLUME",
        horizon_days=5,
        register_model=True,
    )
    assert fc2["model_version"] == 2

    versions = container.model_registry_service.list_models(
        admin_actor,
        model_name="MILK_COLLECTION_VOLUME",
    )
    assert len(versions) == 2
    v1 = next(v for v in versions if v["version"] == 1)
    v2 = next(v for v in versions if v["version"] == 2)
    assert v1["is_active"] is False and v1["status"] == "RETIRED"
    assert v2["is_active"] is True and v2["status"] == "ACTIVE"
    assert Path(v1["artifact_path"]).exists()
    assert Path(v2["artifact_path"]).exists()

    # Controlled rollback/activation back to v1
    reactivated = container.model_registry_service.activate_version(admin_actor, v1["id"])
    assert reactivated["is_active"] is True
    active_model = container.model_registry_service.get_active_model(admin_actor, "MILK_COLLECTION_VOLUME")
    assert active_model["version"] == 1
    loaded = container.model_registry_service.load_artifact(active_model)
    assert "estimator" in loaded

    # Additional domains work: FARMER_MILK_SUPPLY, FEED_DEMAND, NET_CASHFLOW
    fc_farmer = container.forecasting_service.train_and_forecast(
        admin_actor,
        target_domain="FARMER_MILK_SUPPLY",
        farmer_id=farmer["id"],
        horizon_days=3,
    )
    assert fc_farmer["status"] == "COMPLETED"

    fc_feed = container.forecasting_service.train_and_forecast(
        admin_actor,
        target_domain="FEED_DEMAND",
        horizon_days=3,
    )
    assert fc_feed["status"] == "COMPLETED"

    fc_cash = container.forecasting_service.train_and_forecast(
        admin_actor,
        target_domain="NET_CASHFLOW",
        horizon_days=3,
    )
    assert fc_cash["status"] == "COMPLETED"
