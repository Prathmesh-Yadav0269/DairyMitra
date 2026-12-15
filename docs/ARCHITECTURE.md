# DairyMitra — Architecture & Security Specification (Phases 1–4)

- **Writers:** Sakshi and Prathmesh
- **Active Phases:** Phase 1 (Foundation), Phase 2 (Dairy Ops), Phase 3 (Inventory & Finance), Phase 4 (Data Intelligence, Analytics & AI)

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

1. **Historical Analytics ([analytics_service.py](file:///e:/dairymitra/src/services/analytics_service.py)):**
   - Aggregates real non-voided/non-cancelled records across `daily`, `weekly`, `monthly`, and `yearly` buckets (never fabricates records).
2. **Time-Aware ML Forecasting ([forecasting_service.py](file:///e:/dairymitra/src/services/forecasting_service.py)):**
   - Domains: `MILK_COLLECTION_VOLUME`, `FARMER_MILK_SUPPLY`, `FEED_DEMAND`, `NET_CASHFLOW`.
   - Minimum history gate: `MIN_HISTORY_DAYS = 14` days; returns `INSUFFICIENT_DATA` otherwise.
   - Strictly causal features (`day_of_week`, `day_of_month`, `is_weekend`, `month`, `day_index`, `lag_1`, `lag_2`, `lag_3`, `lag_7`, `rolling_mean_3`, `rolling_mean_7`, `rolling_std_7`) evaluated on chronological holdout (no random shuffling).
   - Evaluates `Ridge`, `RandomForestRegressor`, and `GradientBoostingRegressor` against `NaiveLastValue` and `MovingAvg7` baselines using MAE, RMSE, MAPE, and R2, plus empirical 95% residual intervals.
3. **SHAP Explainability:**
   - `TreeExplainer` for tree ensembles and `LinearExplainer` for `Ridge`, yielding global feature attribution and per-prediction local explanations, accompanied by explicit non-causation disclaimer.
4. **Model Registry ([model_registry_service.py](file:///e:/dairymitra/src/services/model_registry_service.py)):**
   - Immutable versioning (`1, 2, 3...`) stored in `ml_models` with `.joblib` artifacts under `MODEL_ARTIFACTS_DIR` (`models_store/`, gitignored). Supports controlled activation/retirement without overwriting prior versions.
5. **What-If Simulations ([simulation_service.py](file:///e:/dairymitra/src/services/simulation_service.py)):**
   - Strictly read-only (`production_data_modified=False`) scenarios for milk economics, feed runway/valuation, and financial budgets.
6. **AI Decision Support ([ai_decision_service.py](file:///e:/dairymitra/src/services/ai_decision_service.py)):**
   - Evidence-backed alerts (`INVENTORY_REPLENISHMENT`, `MILK_COLLECTION_TREND`, `MILK_QUALITY_ALERT`, `FARMER_SUPPLY_DROP`, `FINANCIAL_ANOMALY`, `PAYABLES_COVERAGE`, `FORECAST_PLANNING`), strictly advisory (`requires_human_approval=True`, `auto_execution_enabled=False`).

---

## 4. MongoDB Collections & Indexes (`dairymitra_db`)

- **Phase 1:** `users`, `sessions`, `audit_logs`
- **Phase 2:** `farmers`, `milk_rate_configs`, `milk_collections`, `milk_sales`
- **Phase 3:** `inventory_items`, `stock_movements`, `suppliers`, `feed_purchases`, `feed_sales`, `farmer_payments`, `financial_transactions`
- **Phase 4 (`ensure_phase4_indexes`):**
  - `ml_models`: `uq_ml_model_name_version` (unique `(model_name, version)`), `idx_ml_model_active`, `idx_ml_model_domain_status`
  - `ml_forecasts`: `uq_ml_forecast_ref` (unique `forecast_ref`), `idx_ml_forecast_domain_dt`, `idx_ml_forecast_model_dt`
