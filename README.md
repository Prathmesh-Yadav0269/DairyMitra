# DairyMitra AI 2.0 — Intelligent Dairy Cooperative Operations Platform

**Developer & Owner:** Sakshi Pawar  
**Stack:** Python 3.11.9 · Streamlit · MongoDB · Scikit-learn · SHAP · Plotly · Google Gemini (`google-genai`)

---

## 1. Project Overview & Problem Statement
Small and medium dairy cooperative societies in India often manage farmer milk collections, fat/SNF pricing, cattle feed inventory, member payouts, and cash/bank ledgers across disconnected spreadsheets or paper registers. **DairyMitra AI 2.0** centralizes cooperative operations into a single auditable, role-protected platform augmented with time-aware ML forecasting, hybrid operational anomaly detection, and a multilingual (`en` / `hi` / `mr`) dairy knowledge assistant.

## 2. Main Features
- **Operations & Finance (Phases 1–3):**
  - Application-managed `bcrypt` authentication, HMAC-SHA256 server-side sessions, 5-role default-deny RBAC (`ADMIN`, `MANAGER`, `ACCOUNTANT`, `OPERATOR_STAFF`, `VIEWER`), append-only redacted `audit_logs`.
  - Farmer registration/profiles, configurable linear/slab/manual milk rate rules, shift-wise milk collections with correction/void trails, and independent milk sales.
  - Feed inventory & stock movements, supplier purchases, farmer-linked feed sales with atomic stock updates, net-dues farmer payments, and cash/bank financial ledger.
- **Predictive Intelligence & Risk Monitoring (Phases 3–4.1):**
  - Historical operational & financial analytics (`daily`, `weekly`, `monthly`, `yearly` + Plotly charts).
  - Time-aware ML forecasting (`MILK_COLLECTION_VOLUME`, `FARMER_MILK_SUPPLY`, `FEED_DEMAND`, `NET_CASHFLOW`) with fair walk-forward CV selection across `NaiveLastValue`, `MovingAvg7`, `StandardScaler + Ridge`, `RandomForestRegressor`, and `GradientBoostingRegressor`, plus SHAP global/local explanations and immutable `.joblib` Model Registry.
  - Hybrid weekday-aware Anomaly Detection (`Modified Z-Score`, `Rolling Z-Score`, and chronologically fitted `IsolationForest`) with severity (`LOW`/`MEDIUM`/`HIGH`/`CRITICAL`), certainty levels, and non-causal investigation actions.
  - Read-only What-If Simulations and advisory AI Decision Support.
- **Multilingual Dairy Knowledge Assistant & AI Summaries (Phase 5):**
  - Lightweight in-memory `TfidfVectorizer` (`char_wb` 3–5 n-grams) + keyword overlap FAQ retrieval over curated English, Hindi, and Marathi documents (`knowledge_base/`).
  - Grounded `google-genai` responses clearly distinguishing **FAQ-Supported Answers** (with citations) from **General Explanations** (`citations=[]`), plus offline fallback without `GEMINI_API_KEY` and plain-language summaries for forecasts, anomalies, and analytics.

## 3. Architecture & Technologies
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/INTERVIEW_GUIDE.md](docs/INTERVIEW_GUIDE.md).
- **UI:** Streamlit `1.69.0` (`app.py`, `src/ui/*`) with `@st.cache_resource` container caching.
- **Services:** `src/services/*` (enforces Auth, RBAC, Audit, Domain, ML, Anomaly, and FAQ/Gemini logic).
- **Persistence:** `src/db/repositories/*` (16 domain repository classes + `BaseRepository`) + MongoDB `dairymitra_db` (or isolated `dairymitra_demo_db` in Demo Mode; `pymongo 4.18.3`, 16 active collections).
- **Branding Assets:** `assets/branding/dairymitra-logo.png`, `dairymitra-mark.png`, `dairymitra-favicon.png` (derived from owner-supplied transparent RGBA `DairyMitra Smart Dairy Logo.png`).
- **ML & AI:** `numpy 1.26.4`, `pandas 2.3.3`, `pyarrow 23.0.1`, `pillow 13.0.0`, `scikit-learn 1.6.1`, `shap 0.49.1`, `joblib 1.3.2`, `google-genai 1.75.0` (pinned lockfile: `requirements-lock.txt`).

## 4. Forecasting & Anomaly Detection Methodology
- **Forecasting (`src/services/forecasting_service.py`):** Chronological holdout split + strictly inner `TimeSeriesSplit` CV on `(X_train, y_train)` across all 5 candidates (baselines can win); causal lag/rolling/cyclical features; causal forward-fill for missing collection/feed dates; confidence warnings below `28` days (`MIN_HISTORY_DAYS = 14`).
- **Anomaly Detection (`src/services/anomaly_service.py`):** Weekday-conditioned Median/MAD baseline (`>= 4` prior same-weekday points, else 28-day fallback) + metric-specific thresholds + chronologically fitted `IsolationForest` (`>= 28` days).
- **Isolated Synthetic Benchmarks (`data/synthetic/`):** `365`-day synthetic CSVs (`milk_collections_synthetic.csv`, `feed_sales_synthetic.csv`, `financial_tx_synthetic.csv`) with `5` labelled anomalies (`anomalies_metadata.json`). **Never inserted into MongoDB.**

## 5. Security & RBAC
- Secrets stored in `.env` (gitignored; `.env.example` holds placeholders only).
- Retrieved FAQ excerpts wrapped in `<untrusted_reference_context>` to defend against prompt injection; veterinary diagnosis/dosages prohibited; API errors/timeouts never leak keys or stack traces.

## 6. Local Setup, Demo vs Real Mode & Gemini Fallback
```powershell
# 1. Open project directory (repository root)
cd path\to\DairyMitra

# 2. Create/activate Python 3.11 virtual environment (pinned lock: requirements-lock.txt)
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-lock.txt

# 3. Configure .env from .env.example (set APP_SECRET_KEY, MONGODB_URI; keep secrets untracked)
Copy-Item .env.example .env

# 4. Ensure MongoDB is running (replica set rs0 required for multi-document ACID transactions)
Start-Service MongoDB

# 5. Run automated test suite
.\.venv\Scripts\python.exe -m pytest -q
```

### Safe Demo Mode (`dairymitra_demo_db` — keeps `dairymitra_db` untouched)
```powershell
# Seed deterministic 10 farmers x 10 milk collections = 100 entries (idempotent)
$env:DEMO_MODE="true"
python -m src.scripts.seed_demo_data

# Bootstrap a demo ADMIN account inside dairymitra_demo_db (first time only)
python -m src.scripts.bootstrap_admin --username demo_admin --full-name "Demo Admin"

# Launch in Demo Mode (amber DEMO DATA banner visible)
streamlit run app.py

# Remove ONLY the DM_DEMO_V1 batch from dairymitra_demo_db (refuses dairymitra_db)
python -m src.scripts.seed_demo_data --reset
```

### Real Cooperative Mode (`dairymitra_db`)
```powershell
$env:DEMO_MODE="false"
streamlit run app.py
```

### Google Gemini Sequential Fallback (Optional, Offline-Safe)
Configure in `.env` (never commit keys):
- `GEMINI_API_KEY` — blank = offline FAQ mode.
- `GEMINI_PRIMARY_MODEL` (or legacy `GEMINI_MODEL`) -> `GEMINI_SECONDARY_MODEL` -> `GEMINI_TERTIARY_MODEL`.
- Cascades strictly sequentially on transient/quota/timeout/5xx errors; stops immediately on `400`, `401`/`403`, `404` invalid model, or safety/policy refusal.
- `GEMINI_MAX_RETRIES`, `GEMINI_TIMEOUT_SECONDS`, `GEMINI_MAX_OUTPUT_TOKENS`, `GEMINI_MAX_PROMPT_CHARS`.

- **Local URL:** `http://localhost:8501` *(never commit plaintext passwords or API keys)*.
- **Note:** MongoDB `rs0` replica set is recommended for full ACID rollback across linked stock/finance writes. Standalone MongoDB runs single-document operations without multi-document transactions.
- **Note:** Existing Streamlit `use_container_width` deprecation warnings (`1.53.0`) are tracked non-blocking technical debt.

## 7. Testing, Limitations & Future Improvements
- **Tests:** Automated `pytest` suite covers auth, RBAC, all operational modules, forecasting, anomaly detection, synthetic isolation, and mocked Gemini/FAQ reliability without requiring a live `GEMINI_API_KEY`.
- **Current Limitations:** Live `dairymitra_db` starts empty of operational records (analytics/ML/anomaly pages show insufficient-data notices until real records are entered); synthetic benchmarks demonstrate pipeline mechanics only; live Gemini responses require setting `GEMINI_API_KEY`.
- **Future Improvements:** Real cooperative pilot data onboarding, scheduled background model retraining, PDF ingestion support when needed, and optional multi-agent tool routing.

## 8. License & Attribution
See [LICENSE](LICENSE). All rights are reserved by the original and subsequent contributors; no open-source license or undocumented transfer of intellectual property is implied. Original authorship attribution (Sakshi Pawar) and third-party dependency licenses are preserved intact.
