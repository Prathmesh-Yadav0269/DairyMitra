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
    # DEC-06 A: 24-day LOW-confidence / non-qualifying models remain REGISTERED until explicit manual activation.
    assert v1["is_active"] is False and v1["status"] == "REGISTERED"
    assert v2["is_active"] is False and v2["status"] == "REGISTERED"
    assert Path(v1["artifact_path"]).exists()
    assert Path(v2["artifact_path"]).exists()

    # Controlled explicit activation & rollback between versions
    container.model_registry_service.activate_version(admin_actor, v2["id"])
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


def test_small_history_confidence_warning_and_missing_date_handling(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="GAP-F-01",
        full_name="Gap Farmer",
        contact_number="9899000099",
        village="Satara",
        address="Lane 2",
    )
    start = date(2026, 11, 1)
    # 18-day span with intentional missing days (every 5th day skipped)
    for i in range(18):
        if i in (4, 9, 13):
            continue
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters=f"{30.0 + i:.2f}",
            fat_percent="4.10",
            snf_percent="8.40",
            manual_rate="44.00",
            collection_datetime=(start + timedelta(days=i)).isoformat(),
        )

    fc = container.forecasting_service.train_and_forecast(
        admin_actor,
        target_domain="MILK_COLLECTION_VOLUME",
        horizon_days=5,
        register_model=True,
    )
    assert fc["status"] == "COMPLETED"
    assert fc["confidence_level"] == "LOW"
    assert fc["confidence_warning"] is not None
    assert fc["interval_warning"] is not None
    assert fc["missing_date_handling"]["missing_days_count"] == 3
    assert fc["missing_date_handling"]["strategy"] == "causal_forward_fill"

    # DEC-06 A: 15-observed-day LOW-confidence model registers as REGISTERED (not auto-activated).
    reg_models = container.model_registry_service.list_models(
        admin_actor, model_name="MILK_COLLECTION_VOLUME"
    )
    assert len(reg_models) == 1
    assert reg_models[0]["is_active"] is False and reg_models[0]["status"] == "REGISTERED"
    container.model_registry_service.activate_version(admin_actor, reg_models[0]["id"])

    # Active model scoring loads from registry and falls back safely if artifact missing
    scored = container.forecasting_service.predict_with_active_model(
        admin_actor,
        target_domain="MILK_COLLECTION_VOLUME",
        horizon_days=4,
    )
    assert scored["status"] == "COMPLETED"
    assert scored["loaded_from_registry"] is True
    assert len(scored["predictions"]) == 4

    active = container.model_registry_service.get_active_model(admin_actor, "MILK_COLLECTION_VOLUME")
    Path(active["artifact_path"]).unlink()
    retrained = container.forecasting_service.predict_with_active_model(
        admin_actor,
        target_domain="MILK_COLLECTION_VOLUME",
        horizon_days=4,
    )
    assert retrained["status"] == "COMPLETED"
    assert retrained["model_version"] == 2


def test_fair_model_selection_uses_cv_only_and_allows_baselines_to_win(
    container: AppContainer,
    admin_actor,
) -> None:
    svc = container.forecasting_service
    dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(45)]

    # 1. Strong linear+weekly signal -> ML model wins over baselines
    linear_vals = [50.0 + 0.8 * i + (4.0 if (i % 7) in (0, 2, 4) else 0.0) for i in range(45)]
    res_ml = svc._run_ml_pipeline(
        clean_domain="MILK_COLLECTION_VOLUME",
        dates=dates,
        values=linear_vals,
        non_negative=True,
        missing_meta={"missing_days_count": 0, "missing_days_ratio": 0.0, "strategy": "none"},
        horizon_days=3,
    )
    ev_ml = res_ml["evaluation"]
    assert ev_ml["selection_metric"] == "cv_rmse_mean"
    assert set(ev_ml["all_candidates"].keys()) == {
        "NaiveLastValue", "MovingAvg7", "Ridge", "RandomForestRegressor", "GradientBoostingRegressor"
    }
    fold_lengths = {len(m["cv_fold_rmses"]) for m in ev_ml["all_candidates"].values()}
    assert len(fold_lengths) == 1
    assert ev_ml["selected_model"] not in ("NaiveLastValue", "MovingAvg7")
    assert ev_ml["beats_baseline"] is True

    # 2. Holdout isolation: corrupting final holdout points MUST NOT change CV RMSEs or selected_model
    corrupted_vals = list(linear_vals)
    corrupted_vals[-3:] = [9999.0, 9999.0, 9999.0]
    res_corr = svc._run_ml_pipeline(
        clean_domain="MILK_COLLECTION_VOLUME",
        dates=dates,
        values=corrupted_vals,
        non_negative=True,
        missing_meta={"missing_days_count": 0, "missing_days_ratio": 0.0, "strategy": "none"},
        horizon_days=3,
    )
    assert res_corr["selected_model"] == res_ml["selected_model"]
    for cname, m in res_ml["evaluation"]["all_candidates"].items():
        assert res_corr["evaluation"]["all_candidates"][cname]["cv_rmse_mean"] == m["cv_rmse_mean"]

    # 3. Step-constant / piecewise series -> NaiveLastValue can win
    step_vals = [20.0 if i < 20 else (60.0 if i < 35 else 90.0) for i in range(45)]
    res_naive = svc._run_ml_pipeline(
        clean_domain="MILK_COLLECTION_VOLUME",
        dates=dates,
        values=step_vals,
        non_negative=True,
        missing_meta={"missing_days_count": 0, "missing_days_ratio": 0.0, "strategy": "none"},
        horizon_days=3,
    )
    assert res_naive["selected_model"] == "NaiveLastValue"
    assert res_naive["evaluation"]["beats_baseline"] is False

    # 4. Zero-mean alternating / noisy stationary series -> MovingAvg7 can win
    rng = np.random.default_rng(7)
    noisy_vals = list(100.0 + rng.normal(0.0, 5.0, size=45))
    res_ma = svc._run_ml_pipeline(
        clean_domain="MILK_COLLECTION_VOLUME",
        dates=dates,
        values=noisy_vals,
        non_negative=True,
        missing_meta={"missing_days_count": 0, "missing_days_ratio": 0.0, "strategy": "none"},
        horizon_days=3,
    )
    assert res_ma["selected_model"] == "MovingAvg7"
    assert res_ma["evaluation"]["beats_baseline"] is False


def test_forecasting_page_shows_synthetic_demo_mode_when_live_db_is_empty() -> None:
    from streamlit.testing.v1 import AppTest

    script = """
from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container
from src.ui.pages.forecasting_page import render_forecasting_page
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    app_env="test",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://localhost:27017",
    mongodb_db_name="dairymitra_test_db",
    bcrypt_rounds=4,
)
c = build_container(settings=s, db_manager=MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("t"))), init_indexes=True)
actor = ActorContext(user_id="u1", username="admin", full_name="Admin", role=Role.ADMIN, is_active=True)
render_forecasting_page(c, actor, "en")
"""
    at = AppTest.from_string(script)
    at.run(timeout=20)
    assert len(at.exception) == 0
    assert len(at.radio) == 1
    syn_label = "Synthetic Demo Benchmark (Isolated CSVs — Never Touches MongoDB)"
    assert syn_label in at.radio[0].options

    # Switch to Synthetic Demo Benchmark and execute
    at.radio[0].set_value(syn_label).run(timeout=20)
    assert len(at.exception) == 0
    assert any("SYNTHETIC DEMO ONLY" in w.value for w in at.warning)

    run_btn = next(b for b in at.button if b.label == "Run Isolated Synthetic Benchmark")
    run_btn.click().run(timeout=25)
    assert len(at.exception) == 0
    assert any("SYNTHETIC DEMO | Domain:" in s.value for s in at.success)
