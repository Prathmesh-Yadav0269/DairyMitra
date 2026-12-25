# DairyMitra — Architecture & Security Specification (Phases 1–4)

**Writer & Owner:** Sakshi Pawar  
**Active Phases:** Phase 1 (Foundation), Phase 2 (Dairy Ops), Phase 3 (Inventory & Finance), Phase 4 (Data Intelligence, Analytics & AI)

---

## 1. Layered Architecture

```text
Streamlit UI (app.py, src/ui/*)
   │  Only calls Application Services; stores only opaque session token
   ▼
Application Services (src/services/*)
   │  Enforces Auth + Active Account + Default-Deny RBAC + Audit Logging
   ▼
Security, Analytics, ML/SHAP & Domain Core (src/security/*, src/core/*)
   │  Roles, Permissions, Causal Feature Engineering, SHAP, Decimal Validators, i18n
   ▼
Persistence Repositories (src/db/repositories/*)
   │  Encapsulates MongoDB queries, atomic stock updates, immutable model registry
   ▼
Database, Artifacts & Config (dairymitra_db, models_store/, src/config/settings.py)
```

---

## 2. Five-Role RBAC & Phase 4 Permissions

- **`ADMIN`:** Full Phase 1–4 permissions.
- **`MANAGER`:** Full Phase 2–4 operational & intelligence governance (`analytics:read`, `forecasts:read/run`, `models:read/manage`, `simulations:run`, `ai:recommendations_read`) + `users:read`.
- **`ACCOUNTANT`:** Phase 3 finance/payments + `analytics:read`, `forecasts:read`, `models:read`, `simulations:run`, `ai:recommendations_read` (cannot train/replace ML models).
- **`OPERATOR_STAFF`:** Phase 2–3 floor ops + `analytics:read`, `forecasts:read`, `ai:recommendations_read` (cannot train/manage models or run financial simulations).
- **`VIEWER`:** Strict read-only (`analytics:read`, `forecasts:read`, `ai:recommendations_read` + Phase 2–3 reads).

---

## 3. Phase 4 Intelligence & ML Architecture

1. **Historical Analytics ([analytics_service.py](../src/services/analytics_service.py)):**
   - Aggregates real non-voided/non-cancelled records across `daily`, `weekly`, `monthly`, and `yearly` buckets (never fabricates records).
2. **Time-Aware ML Forecasting ([forecasting_service.py](../src/services/forecasting_service.py)):**
   - Domains: `MILK_COLLECTION_VOLUME`, `FARMER_MILK_SUPPLY`, `FEED_DEMAND`, `NET_CASHFLOW`.
   - Minimum history gate: `MIN_HISTORY_DAYS = 14` days (`MIN_RELIABLE_DAYS = 28` recommended; `< 28` days emits `LOW` confidence warning).
   - Strictly causal features: `12` core features (`day_of_week`, `day_of_month`, `is_weekend`, `month`, `day_index`, `lag_1`, `lag_2`, `lag_3`, `lag_7`, `rolling_mean_3`, `rolling_mean_7`, `rolling_std_7`), plus cyclical `dow_sin/cos`, `month_sin/cos`, `lag_14`, `rolling_mean_14` (`>= 28` days) and `lag_30` (`>= 60` days).
   - Missing-date handling: causal forward-fill (`causal_forward_fill`) for milk/feed volumes and `zero_cashflow` for financial net cashflow.
   - Evaluates `Pipeline(StandardScaler + Ridge)`, `RandomForestRegressor`, and `GradientBoostingRegressor` against `NaiveLastValue` and `MovingAvg7` baselines using chronological holdout + walk-forward `TimeSeriesSplit` CV (`>= 20` samples), MAE, RMSE, MAPE, R² (`>= 5` points), and empirical 95% residual intervals.
   - Paginated repository extraction (`list_all_for_forecasting()`) avoids silent `20,000`-record truncation.
   - Isolated synthetic benchmarking (`benchmark_synthetic_csv()`) reads `data/synthetic/*.csv` without writing to MongoDB.
3. **SHAP Explainability:**
   - `TreeExplainer` for tree ensembles and `LinearExplainer` for `Ridge`, yielding global feature attribution and per-prediction local explanations, accompanied by explicit non-causation disclaimer.
4. **Model Registry ([model_registry_service.py](../src/services/model_registry_service.py)):**
   - Immutable versioning (`1, 2, 3...`) stored in `ml_models` with `.joblib` artifacts under `MODEL_ARTIFACTS_DIR` (`models_store/`, gitignored). Supports controlled activation/retirement without overwriting prior versions.
5. **What-If Simulations ([simulation_service.py](../src/services/simulation_service.py)):**
   - Strictly read-only (`production_data_modified=False`) scenarios for milk economics, feed runway/valuation, and financial budgets.
6. **AI Decision Support ([ai_decision_service.py](../src/services/ai_decision_service.py)) & Hybrid Anomaly Detection ([anomaly_service.py](../src/services/anomaly_service.py)):**
   - Evidence-backed alerts (`INVENTORY_REPLENISHMENT`, `MILK_COLLECTION_TREND`, `MILK_QUALITY_ALERT`, `FARMER_SUPPLY_DROP`, `FINANCIAL_ANOMALY`, `PAYABLES_COVERAGE`, `FORECAST_PLANNING`), strictly advisory (`requires_human_approval=True`, `auto_execution_enabled=False`).
   - Hybrid anomaly detection combines causal Modified Z-Score (Median/MAD), Rolling Z-Score, and chronologically fitted `IsolationForest` (`Pipeline(StandardScaler + IsolationForest)`) across milk volume, fat/SNF quality, feed demand, expense, and income; assigns `LOW`/`MEDIUM`/`HIGH`/`CRITICAL` severity + `explanation_certainty`, persists optional IsolationForest artifacts via `ModelRegistryService`, and keeps live MongoDB strictly isolated from synthetic benchmarks.
7. **Phase 5 Lightweight Multilingual Dairy Chatbot & AI Summaries ([rag_service.py](../src/services/rag_service.py)) & Sequential Gemini Provider ([gemini_provider.py](../src/services/gemini_provider.py)):**
   - Loads curated `.txt` FAQs from `knowledge_base/` with SHA-256 deduplication, scores via in-memory `TfidfVectorizer(analyzer="char_wb")` + keyword overlap, separates `FAQ_SUPPORTED` from `GENERAL_EXPLANATION`, wraps FAQ context in `<untrusted_reference_context>`, sanitizes PII/IDs before LLM summaries, and executes Google Gemini sequentially (`GEMINI_PRIMARY_MODEL` -> `GEMINI_SECONDARY_MODEL` -> `GEMINI_TERTIARY_MODEL` -> offline FAQ fallback).
8. **Data Integrity & Isolation (Remediation Layer):**
   - Multi-document MongoDB transaction wrapper (`src/db/transactions.py`) for replica-set deployments (`rs0`), with safe single-node compatibility notes.
   - Idempotency key registry (`src/core/idempotency.py`) + partial unique indexes preventing duplicate submissions across milk collection, milk sales, feed purchases, feed sales, and farmer payments.
   - Isolated Demo Mode (`DEMO_MODE=true` -> `dairymitra_demo_db`) keeps demo data strictly separate from `dairymitra_db`.

---

## 4. MongoDB Collections & Indexes (`dairymitra_db`)

- **Phase 1:** `users`, `sessions`, `audit_logs`
- **Phase 2:** `farmers`, `milk_rate_configs`, `milk_collections`, `milk_sales`
- **Phase 3:** `inventory_items`, `stock_movements`, `suppliers`, `feed_purchases`, `feed_sales`, `farmer_payments`, `financial_transactions`
- **Phase 4 (`ensure_phase4_indexes`):**
  - `ml_models`: `uq_ml_model_name_version` (unique `(model_name, version)`), `idx_ml_model_active`, `idx_ml_model_domain_status`
  - `ml_forecasts`: `uq_ml_forecast_ref` (unique `forecast_ref`), `idx_ml_forecast_domain_dt`, `idx_ml_forecast_model_dt`
