# DairyMitra AI 2.0 — Portfolio & Interview Guide

## 1. Project Introduction
**DairyMitra AI 2.0** is an end-to-end dairy cooperative operations, predictive analytics, anomaly monitoring, and multilingual AI assistant platform built in Python. It solves real operational tracking for small/medium dairy cooperatives while adding explainable ML forecasting, weekday-aware anomaly detection, and a lightweight Gemini-powered FAQ assistant in English, Hindi, and Marathi.

## 2. Architecture Explanation
DairyMitra follows a strict 4-layer monolith:
1. **Presentation (`app.py`, `src/ui/*`):** Streamlit pages + `@st.cache_resource` container initialization. Holds only an opaque session token in `st.session_state`.
2. **Application Services (`src/services/*`):** Business logic, default-deny RBAC (`authorize()`), audit logging, ML forecasting, anomaly detection, and FAQ/Gemini chatbot.
3. **Security & Core (`src/security/*`, `src/core/*`):** `bcrypt` password hashing, HMAC-SHA256 session tokens, 5-role permission matrix, Decimal validators, EN/HI/MR localization.
4. **Persistence (`src/db/*`):** 16 domain repository classes (+ `BaseRepository`, 17 classes across 15 files) encapsulating MongoDB (`dairymitra_db` / isolated `dairymitra_demo_db`) queries, replica-set multi-document transactions (`src/db/transactions.py`), idempotency registry (`src/core/idempotency.py`), and `.joblib` Model Registry storage (`models_store/`).

## 3. Key Technology Choices & Design Decisions
- **Why Streamlit + Service Layer (instead of React + FastAPI)?** Rapid full-stack iteration in pure Python with clean separation of concerns; business logic lives in `src/services/` so a REST API could be added later without rewriting domain code.
- **Why MongoDB?** Flexible document storage fits variable cooperative records (rate slabs, correction trails, model metadata, audit logs) with atomic updates and TTL session indexes.
- **Why `TfidfVectorizer` (`char_wb`) + Keyword Retrieval instead of FAISS + PyTorch?** Zero heavyweight GPU/PyTorch downloads (~hundreds of MB saved), instant startup, works cleanly across English and Devanagari (`hi`/`mr`) scripts, and keeps RAM usage low on modest laptops.
- **Why `google-genai`?** Official, maintained Google Gemini SDK with strictly sequential fallback (`GEMINI_PRIMARY_MODEL` -> `GEMINI_SECONDARY_MODEL` -> `GEMINI_TERTIARY_MODEL` -> offline FAQ fallback), bounded retries, sanitized telemetry, and clean zero-key offline operation.

## 4. AI & ML Components
- **Forecasting (`src/services/forecasting_service.py`):**
  - Splits `(X_train, y_train)` vs `(X_test, y_test)` chronologically first (zero holdout leakage).
  - Runs `TimeSeriesSplit` walk-forward CV inside `X_train` across **all 5 candidates**: `NaiveLastValue`, `MovingAvg7`, `Pipeline(StandardScaler + Ridge)`, `RandomForestRegressor`, `GradientBoostingRegressor`. Baselines can win if ML doesn't beat them.
  - Uses strictly causal lag/rolling/cyclical features, causal forward-fill for missing operational dates, SHAP `TreeExplainer`/`LinearExplainer`, and confidence warnings below 28 days.
- **Anomaly Detection (`src/services/anomaly_service.py`):**
  - Combines **weekday-conditioned Median/MAD Modified Z-Score** (`>= 4` prior same-weekday points, else 28-day fallback), **Rolling Z-Score**, and chronologically fitted **`IsolationForest`** (`>= 28` days).
  - Separating weekday baselines eliminated Tue/Sat feed restocking false positives (reducing unlabelled synthetic alerts from `45` to `3` while keeping `5/5` recall).
  - Distinguishes `severity` (`LOW`/`MEDIUM`/`HIGH`/`CRITICAL`) from `explanation_certainty` and outputs investigation steps rather than unproven causal claims.
- **Multilingual FAQ Chatbot (`src/services/rag_service.py`):**
  - Clearly distinguishes `FAQ_SUPPORTED` (with citations) from `GENERAL_EXPLANATION` (`citations=[]`) and `INSUFFICIENT_CONTEXT` / `FAQ_FALLBACK_NO_LLM`.
  - Defends against prompt injection using `<untrusted_reference_context>` delimiters and enforces a veterinary consultation boundary.

## 5. Limitations & Future Scope
- Live `dairymitra_db` currently has no operational cooperative records; ML/anomaly modules were benchmarked on isolated 365-day synthetic datasets (`data/synthetic/`).
- Live Gemini API requires a user-supplied `GEMINI_API_KEY` in `.env`.
- Future scope: pilot cooperative data onboarding, automated drift monitoring, and optional LangGraph workflow if multi-step tool execution is needed.

## 6. Likely Interviewer Questions & Answers
- **Q: How did you prevent data leakage in time-series forecasting?**
  *A: We split the final chronological holdout before any CV or scaling, compute lag/rolling features strictly from `values[:idx]`, wrap `Ridge` in a `Pipeline` so `StandardScaler` fits only on training folds, and run `TimeSeriesSplit` strictly inside `X_train`.*
- **Q: Why did you include baselines in model selection?**
  *A: On short or noisy time series, `MovingAvg7` or `NaiveLastValue` can outperform complex models. Evaluating all 5 candidates on identical CV folds ensures we never deploy an ML model that loses to a simple baseline.*
- **Q: How did you reduce false positives in feed demand anomaly detection?**
  *A: Normal Tue/Sat restocking spikes looked anomalous against a global 28-day median. Conditioning the Median/MAD baseline on the same weekday (with 28-day fallback when `< 4` weekday samples exist) and adding weekday features to `IsolationForest` eliminated recurring restocking false alarms.*
- **Q: How does your chatbot handle missing API keys or prompt injection?**
  *A: Without `GEMINI_API_KEY`, it degrades gracefully to direct FAQ excerpts and deterministic summaries. Retrieved text is isolated inside `<untrusted_reference_context>` tags with system instructions to ignore embedded commands and never fabricate citations.*
