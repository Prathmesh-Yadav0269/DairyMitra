"""Tests for isolated DairyMitra AI 2.0 synthetic datasets and benchmark isolation."""

import csv
import json
from pathlib import Path

from src.scripts.generate_synthetic_datasets import (
    NUM_DAYS,
    SYNTHETIC_ANOMALIES,
    generate_synthetic_datasets,
)
from src.services.system_service import AppContainer


def test_synthetic_datasets_generated_with_exact_schemas_and_anomalies(tmp_path: Path) -> None:
    meta = generate_synthetic_datasets(tmp_path, seed=42)
    assert meta["synthetic_only"] is True
    assert meta["date_range"] == {
        "start_date": "2025-12-01",
        "end_date": "2026-11-30",
        "days": NUM_DAYS,
    }
    assert len(SYNTHETIC_ANOMALIES) == 5
    assert (tmp_path / "README.md").exists()
    assert (tmp_path / "anomalies_metadata.json").exists()

    expected_cols = {
        "milk_collections_synthetic.csv": [
            "collection_date", "farmer_id", "shift", "milk_type",
            "quantity_liters", "fat_percent", "snf_percent",
        ],
        "feed_sales_synthetic.csv": ["sale_date", "item_code", "quantity", "unit_price"],
        "financial_tx_synthetic.csv": ["transaction_date", "tx_type", "category", "amount"],
    }
    for fname, cols in expected_cols.items():
        with (tmp_path / fname).open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            assert reader.fieldnames == cols
            rows = list(reader)
            assert len(rows) > 0

    saved_meta = json.loads((tmp_path / "anomalies_metadata.json").read_text(encoding="utf-8"))
    assert len(saved_meta["anomalies"]) == 5


def test_synthetic_benchmark_is_isolated_from_database(
    tmp_path: Path,
    container: AppContainer,
    admin_actor,
    fake_db,
) -> None:
    generate_synthetic_datasets(tmp_path, seed=42)
    bench = container.forecasting_service.benchmark_synthetic_csv(
        admin_actor,
        csv_path=tmp_path / "milk_collections_synthetic.csv",
        target_domain="MILK_COLLECTION_VOLUME",
        horizon_days=7,
    )
    assert bench["status"] == "COMPLETED"
    assert bench["is_synthetic_demo"] is True
    assert bench["available_days"] == 365
    assert bench["confidence_level"] == "HIGH"
    assert bench["validation_method"] == "walk_forward_cv"
    assert bench["cv_folds"] == 3
    assert "dow_sin" in bench["feature_names"]
    assert "lag_14" in bench["feature_names"]
    assert "lag_30" in bench["feature_names"]

    # Synthetic benchmark MUST NOT write models or forecasts into database
    assert fake_db["ml_models"].count_documents({}) == 0
    assert fake_db["ml_forecasts"].count_documents({}) == 0
    assert fake_db["milk_collections"].count_documents({}) == 0
