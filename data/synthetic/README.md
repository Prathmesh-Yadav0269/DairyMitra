# DairyMitra AI 2.0 — Isolated Synthetic Datasets

> **CRITICAL NOTICE:** These files contain **100% synthetic demonstration data** generated with a fixed seed (`seed=42`). They must **never** be inserted into production MongoDB (`dairymitra_db`), mixed with real farmer records, or used to claim real-world model accuracy.

## Purpose
Created for Phase 3 ML benchmarking, pipeline validation, walk-forward backtesting, and anomaly-detection verification while live operational collections are empty.

## Date Coverage & Record Counts
- **Date Range:** `2025-12-01` through `2026-11-30` (`365` calendar days)
- **`milk_collections_synthetic.csv`:** `2190` rows (`3` synthetic farmers x `2` shifts/day)
- **`feed_sales_synthetic.csv`:** `730` rows (`2` synthetic feed items/day)
- **`financial_tx_synthetic.csv`:** `730` rows (`INCOME` + `EXPENSE` entries/day)

## Schemas
1. `milk_collections_synthetic.csv`: `collection_date`, `farmer_id`, `shift`, `milk_type`, `quantity_liters`, `fat_percent`, `snf_percent`
2. `feed_sales_synthetic.csv`: `sale_date`, `item_code`, `quantity`, `unit_price`
3. `financial_tx_synthetic.csv`: `transaction_date`, `tx_type`, `category`, `amount`

## Patterns Generated
- **Seasonal:** Cosine curve peaking in cooler winter months (Dec–Feb) and dipping in summer (Apr–Jun); feed demand rises in summer when green fodder is scarce.
- **Weekly:** Mon/Wed/Fri higher milk intake, Sunday dip; Tue/Sat feed restocking peaks.
- **Noise:** Controlled Gaussian noise (`seed=42`).

## Labelled Synthetic Anomalies (`anomalies_metadata.json`)
1. `2026-03-15` — `SUDDEN_MILK_INTAKE_DROP` (`milk_collections_synthetic.csv`)
2. `2026-05-10` — `FEED_DEMAND_SURGE` (`feed_sales_synthetic.csv`)
3. `2026-07-22` — `MILK_QUALITY_FAT_SNF_DROP` (`milk_collections_synthetic.csv`)
4. `2026-08-18` — `ABNORMAL_EXPENSE_SPIKE` (`financial_tx_synthetic.csv`)
5. `2026-10-05` — `SHARP_REVENUE_DROP` (`financial_tx_synthetic.csv`)

## Regeneration
```powershell
.\.venv\Scripts\python.exe -m src.scripts.generate_synthetic_datasets
```
