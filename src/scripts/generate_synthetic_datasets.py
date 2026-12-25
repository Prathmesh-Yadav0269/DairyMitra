"""Deterministic generator for isolated DairyMitra AI 2.0 synthetic datasets.

CRITICAL: Synthetic demonstration data ONLY. Never insert into MongoDB or mix
with real cooperative records.
"""

from __future__ import annotations

import csv
from datetime import date, timedelta
import json
import math
from pathlib import Path
import random
from typing import Any

DEFAULT_SEED = 42
START_DATE = date(2025, 12, 1)
NUM_DAYS = 365  # 2025-12-01 through 2026-11-30

SYNTHETIC_ANOMALIES: list[dict[str, Any]] = [
    {
        "anomaly_id": "SYN-ANOM-01",
        "date": "2026-03-15",
        "dataset": "milk_collections_synthetic.csv",
        "label": "SUDDEN_MILK_INTAKE_DROP",
        "severity": "HIGH",
        "reason": "Simulated 55% drop in daily milk collection volume due to transport disruption.",
    },
    {
        "anomaly_id": "SYN-ANOM-02",
        "date": "2026-05-10",
        "dataset": "feed_sales_synthetic.csv",
        "label": "FEED_DEMAND_SURGE",
        "severity": "MEDIUM",
        "reason": "Simulated 3.5x bulk cattle feed demand spike during peak summer fodder shortage.",
    },
    {
        "anomaly_id": "SYN-ANOM-03",
        "date": "2026-07-22",
        "dataset": "milk_collections_synthetic.csv",
        "label": "MILK_QUALITY_FAT_SNF_DROP",
        "severity": "HIGH",
        "reason": "Simulated sharp drop in fat_percent (-1.4) and snf_percent (-1.1) indicating quality alert.",
    },
    {
        "anomaly_id": "SYN-ANOM-04",
        "date": "2026-08-18",
        "dataset": "financial_tx_synthetic.csv",
        "label": "ABNORMAL_EXPENSE_SPIKE",
        "severity": "HIGH",
        "reason": "Simulated 4.0x operating expense spike for emergency chilling-plant repair.",
    },
    {
        "anomaly_id": "SYN-ANOM-05",
        "date": "2026-10-05",
        "dataset": "financial_tx_synthetic.csv",
        "label": "SHARP_REVENUE_DROP",
        "severity": "MEDIUM",
        "reason": "Simulated 65% drop in daily milk-sale income causing negative net cashflow shock.",
    },
]


def _seasonal_milk_factor(day_of_year: int) -> float:
    """Higher production in cooler winter months (Dec-Feb), lower in summer (Apr-Jun)."""
    # Peak around day ~15 (mid-Jan), trough around day ~195 (mid-Jul/summer-monsoon transition)
    return 1.0 + 0.16 * math.cos(2.0 * math.pi * (day_of_year - 15) / 365.0)


def generate_synthetic_datasets(
    output_dir: Path | str = Path("data/synthetic"),
    *,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Generate 3 isolated CSVs, anomaly metadata JSON, and dataset README."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    milk_rows: list[dict[str, Any]] = []
    feed_rows: list[dict[str, Any]] = []
    finance_rows: list[dict[str, Any]] = []

    farmers = [
        ("SYN-F-001", "COW", 58.0, 4.3, 8.6),
        ("SYN-F-002", "BUFFALO", 42.0, 6.9, 8.9),
        ("SYN-F-003", "COW", 50.0, 4.1, 8.5),
    ]
    shifts = [("MORNING", 0.54), ("EVENING", 0.46)]
    feed_items = [
        ("SYN-FEED-CONC", 14.0, 1250.0),
        ("SYN-FEED-MIN", 4.5, 420.0),
    ]

    for idx in range(NUM_DAYS):
        cur_date = START_DATE + timedelta(days=idx)
        d_str = cur_date.isoformat()
        doy = cur_date.timetuple().tm_yday
        weekday = cur_date.weekday()

        season_factor = _seasonal_milk_factor(doy)
        weekly_milk_factor = 1.05 if weekday in (0, 2, 4) else (0.94 if weekday == 6 else 1.0)
        trend_factor = 1.0 + 0.00025 * idx

        daily_milk_liters = 0.0
        for farmer_id, milk_type, base_qty, base_fat, base_snf in farmers:
            for shift_name, shift_share in shifts:
                qty = base_qty * shift_share * season_factor * weekly_milk_factor * trend_factor
                qty += rng.gauss(0.0, 1.4)
                fat = base_fat + rng.gauss(0.0, 0.12)
                snf = base_snf + rng.gauss(0.0, 0.09)

                if d_str == "2026-03-15":
                    qty *= 0.45
                if d_str == "2026-07-22":
                    fat -= 1.4
                    snf -= 1.1

                qty = round(max(4.0, qty), 2)
                fat = round(max(2.5, min(9.5, fat)), 2)
                snf = round(max(6.8, min(10.0, snf)), 2)
                daily_milk_liters += qty
                milk_rows.append(
                    {
                        "collection_date": d_str,
                        "farmer_id": farmer_id,
                        "shift": shift_name,
                        "milk_type": milk_type,
                        "quantity_liters": qty,
                        "fat_percent": fat,
                        "snf_percent": snf,
                    }
                )

        # Feed demand inversely tracks green fodder availability (higher in summer)
        summer_feed_factor = 1.0 + 0.22 * (1.0 - (season_factor - 0.84) / 0.32)
        weekly_feed_factor = 1.25 if weekday in (1, 5) else 0.92
        daily_feed_revenue = 0.0
        for item_code, base_feed_qty, unit_price in feed_items:
            f_qty = base_feed_qty * summer_feed_factor * weekly_feed_factor + rng.gauss(0.0, 0.8)
            if d_str == "2026-05-10":
                f_qty *= 3.5
            f_qty = round(max(1.0, f_qty), 2)
            daily_feed_revenue += f_qty * unit_price
            feed_rows.append(
                {
                    "sale_date": d_str,
                    "item_code": item_code,
                    "quantity": f_qty,
                    "unit_price": round(unit_price, 2),
                }
            )

        # Financial transactions linked to milk & feed operations
        milk_sale_income = daily_milk_liters * 54.0 + daily_feed_revenue * 0.15 + rng.gauss(0.0, 250.0)
        if d_str == "2026-10-05":
            milk_sale_income *= 0.35
        milk_sale_income = round(max(500.0, milk_sale_income), 2)

        operating_expense = daily_milk_liters * 44.5 + 1400.0 + rng.gauss(0.0, 180.0)
        if d_str == "2026-08-18":
            operating_expense *= 4.0
        operating_expense = round(max(400.0, operating_expense), 2)

        finance_rows.append(
            {
                "transaction_date": d_str,
                "tx_type": "INCOME",
                "category": "MILK_AND_FEED_SALES",
                "amount": milk_sale_income,
            }
        )
        finance_rows.append(
            {
                "transaction_date": d_str,
                "tx_type": "EXPENSE",
                "category": "FARMER_PAYOUT_AND_OPS",
                "amount": operating_expense,
            }
        )

    _write_csv(
        out_path / "milk_collections_synthetic.csv",
        ["collection_date", "farmer_id", "shift", "milk_type", "quantity_liters", "fat_percent", "snf_percent"],
        milk_rows,
    )
    _write_csv(
        out_path / "feed_sales_synthetic.csv",
        ["sale_date", "item_code", "quantity", "unit_price"],
        feed_rows,
    )
    _write_csv(
        out_path / "financial_tx_synthetic.csv",
        ["transaction_date", "tx_type", "category", "amount"],
        finance_rows,
    )

    end_date = (START_DATE + timedelta(days=NUM_DAYS - 1)).isoformat()
    metadata = {
        "synthetic_only": True,
        "seed": seed,
        "date_range": {"start_date": START_DATE.isoformat(), "end_date": end_date, "days": NUM_DAYS},
        "record_counts": {
            "milk_collections_synthetic.csv": len(milk_rows),
            "feed_sales_synthetic.csv": len(feed_rows),
            "financial_tx_synthetic.csv": len(finance_rows),
        },
        "anomalies": SYNTHETIC_ANOMALIES,
    }
    (out_path / "anomalies_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    (out_path / "README.md").write_text(_build_readme(metadata), encoding="utf-8")
    return metadata


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _build_readme(meta: dict[str, Any]) -> str:
    counts = meta["record_counts"]
    return f"""# DairyMitra AI 2.0 — Isolated Synthetic Datasets

> **CRITICAL NOTICE:** These files contain **100% synthetic demonstration data** generated with a fixed seed (`seed={meta['seed']}`). They must **never** be inserted into production MongoDB (`dairymitra_db`), mixed with real farmer records, or used to claim real-world model accuracy.

## Purpose
Created for Phase 3 ML benchmarking, pipeline validation, walk-forward backtesting, and anomaly-detection verification while live operational collections are empty.

## Date Coverage & Record Counts
- **Date Range:** `{meta['date_range']['start_date']}` through `{meta['date_range']['end_date']}` (`{meta['date_range']['days']}` calendar days)
- **`milk_collections_synthetic.csv`:** `{counts['milk_collections_synthetic.csv']}` rows (`3` synthetic farmers x `2` shifts/day)
- **`feed_sales_synthetic.csv`:** `{counts['feed_sales_synthetic.csv']}` rows (`2` synthetic feed items/day)
- **`financial_tx_synthetic.csv`:** `{counts['financial_tx_synthetic.csv']}` rows (`INCOME` + `EXPENSE` entries/day)

## Schemas
1. `milk_collections_synthetic.csv`: `collection_date`, `farmer_id`, `shift`, `milk_type`, `quantity_liters`, `fat_percent`, `snf_percent`
2. `feed_sales_synthetic.csv`: `sale_date`, `item_code`, `quantity`, `unit_price`
3. `financial_tx_synthetic.csv`: `transaction_date`, `tx_type`, `category`, `amount`

## Patterns Generated
- **Seasonal:** Cosine curve peaking in cooler winter months (Dec–Feb) and dipping in summer (Apr–Jun); feed demand rises in summer when green fodder is scarce.
- **Weekly:** Mon/Wed/Fri higher milk intake, Sunday dip; Tue/Sat feed restocking peaks.
- **Noise:** Controlled Gaussian noise (`seed={meta['seed']}`).

## Labelled Synthetic Anomalies (`anomalies_metadata.json`)
1. `2026-03-15` — `SUDDEN_MILK_INTAKE_DROP` (`milk_collections_synthetic.csv`)
2. `2026-05-10` — `FEED_DEMAND_SURGE` (`feed_sales_synthetic.csv`)
3. `2026-07-22` — `MILK_QUALITY_FAT_SNF_DROP` (`milk_collections_synthetic.csv`)
4. `2026-08-18` — `ABNORMAL_EXPENSE_SPIKE` (`financial_tx_synthetic.csv`)
5. `2026-10-05` — `SHARP_REVENUE_DROP` (`financial_tx_synthetic.csv`)

## Regeneration
```powershell
.\\.venv\\Scripts\\python.exe -m src.scripts.generate_synthetic_datasets
```
"""


if __name__ == "__main__":
    summary = generate_synthetic_datasets()
    print(json.dumps(summary["record_counts"], indent=2))
