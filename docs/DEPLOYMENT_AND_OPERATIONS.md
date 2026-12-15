# DairyMitra — Release Operations, Manual Deployment & Troubleshooting Guide

- **Project:** DairyMitra (Phases 1–5 Complete)
- **Target Environment:** Windows / Linux Server running Python 3.11+ & MongoDB 7.0+ / 8.x
- **Database Name:** `dairymitra_db`

---

## 1. Environment Variables Reference

Copy `.env.example` to `.env` (never commit `.env` to Git):

| Variable | Required | Default / Example | Purpose |
|---|:---:|---|---|
| `APP_ENV` | Yes | `production` | `development`, `test`, or `production` (`BCRYPT_ROUNDS >= 10` enforced outside `test`) |
| `APP_NAME` | No | `DairyMitra` | Application title |
| `APP_SECRET_KEY` | Yes | >= 32 random chars | HMAC-SHA256 key for server-side session token hashing (cannot start with `CHANGE_ME`) |
| `DEFAULT_LANGUAGE` | No | `en` | `en`, `hi`, or `mr` |
| `MONGODB_URI` | Yes | `mongodb://localhost:27017` | MongoDB connection string (`mongodb://` or `mongodb+srv://`) |
| `MONGODB_DB_NAME` | Yes | `dairymitra_db` | Target MongoDB database |
| `MONGODB_CONNECT_TIMEOUT_MS` | No | `5000` | Socket connect timeout (ms) |
| `MONGODB_SERVER_SELECTION_TIMEOUT_MS` | No | `5000` | Server selection timeout (ms) |
| `SESSION_TTL_MINUTES` | No | `480` | Server-side session expiry (minutes) |
| `BCRYPT_ROUNDS` | No | `12` | Password hash work factor (`>= 10` in dev/prod) |
| `PASSWORD_MIN_LENGTH` | No | `8` | Minimum password length |
| `MAX_FAILED_LOGIN_ATTEMPTS` | No | `5` | Failed attempts before temporary lockout |
| `LOCKOUT_MINUTES` | No | `15` | Account lockout duration |
| `LOG_LEVEL` | No | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `MODEL_ARTIFACTS_DIR` | No | `models_store` | Local directory for `.joblib` ML artifacts (gitignored) |

---

## 2. Database Setup & Initialization

1. Ensure MongoDB Community Server (7.0+ or 8.x) is running and reachable at `MONGODB_URI`.
2. On Windows, start the MongoDB service from an Administrator PowerShell:
   ```powershell
   Start-Service MongoDB
   ```
3. All **16 collections** and indexes in `dairymitra_db` are initialized idempotently by `ensure_all_indexes()` during `bootstrap_admin` or first application startup:
   - Phase 1: `users`, `sessions`, `audit_logs`
   - Phase 2: `farmers`, `milk_rate_configs`, `milk_collections`, `milk_sales`
   - Phase 3: `inventory_items`, `stock_movements`, `suppliers`, `feed_purchases`, `feed_sales`, `farmer_payments`, `financial_transactions`
   - Phase 4: `ml_models`, `ml_forecasts`

---

## 3. Initial Administrator Setup

Run once against a fresh database:
```powershell
.\.venv\Scripts\python.exe -m src.scripts.bootstrap_admin --username admin --full-name "Society Admin"
```
This script rejects execution once any `ADMIN` account exists in `users`.

---

## 4. Manual Deployment Guide (Pre-Deployment Steps for Owner)

1. **Provision Host:** Install Python 3.11+ and MongoDB 8.x (enable MongoDB authentication & TLS if accessible beyond `127.0.0.1`).
2. **Deploy Code & Virtualenv:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. **Configure Secrets:** Create `.env` from `.env.example`, set `APP_ENV=production`, generate a 64-character random `APP_SECRET_KEY`, and set authenticated `MONGODB_URI`. Restrict `.env` file permissions to the service account only.
4. **Initialize Database & Admin:** Run `python -m src.scripts.bootstrap_admin`.
5. **Configure Official Cooperative Milk Rates:** Sign in as `ADMIN` or `MANAGER`, navigate to **Milk Collection -> Configurable Cooperative Rate Rules**, and enter your society's approved rate formula or FAT/SNF slab chart.
6. **Run Streamlit Behind Reverse Proxy (Production):**
   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app.py --server.headless true --server.address 127.0.0.1 --server.port 8501
   ```
   Terminate HTTPS via Nginx/Caddy/IIS reverse proxy forwarding to `127.0.0.1:8501` with WebSocket support enabled.

---

## 5. Backup & Recovery Recommendations

1. **Daily Automated MongoDB Backup (`mongodump`):**
   ```powershell
   mongodump --uri="mongodb://localhost:27017" --db=dairymitra_db --out="E:\backups\dairymitra\2026-12-15"
   ```
2. **Restore Procedure (`mongorestore`):**
   ```powershell
   mongorestore --uri="mongodb://localhost:27017" --db=dairymitra_db --drop "E:\backups\dairymitra\2026-12-15\dairymitra_db"
   ```
3. **Additional Backup Targets:**
   - Back up `.env` securely (losing `APP_SECRET_KEY` invalidates active sessions).
   - Back up `models_store/` alongside database dumps so registered `ml_models` rows continue resolving their `.joblib` artifacts.
4. **Audit Integrity:** Never manually edit or purge `audit_logs` or `stock_movements`; archive old snapshots offline if retention limits apply.

---

## 6. Troubleshooting Guide

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `Database connection check failed` on startup | MongoDB service stopped or `MONGODB_URI` unreachable | Start `MongoDB` service as Administrator; verify host/port `27017` |
| `Application configuration is missing or invalid` | Missing `.env`, placeholder `CHANGE_ME` key, or short `APP_SECRET_KEY` | Ensure `.env` exists with `APP_SECRET_KEY` >= 32 chars and valid `MONGODB_URI` |
| `No active cooperative rate chart is configured` | No rate rule saved for `COW`/`BUFFALO`/`MIXED` | Configure a rate rule under Milk Collection or supply explicit manual rate |
| `Insufficient stock` on Feed Sale | Requested quantity exceeds `current_stock` | Verify stock level or record a Feed Purchase first |
| `INSUFFICIENT_DATA` in ML Forecasting | Fewer than `14` historical days in target series | Continue recording daily operations until >= 14 days accumulate |
| `Start-Service MongoDB` fails with access denied | Non-elevated PowerShell | Run PowerShell **As Administrator** to manage Windows services |

---

## 7. Known Limitations

1. **Standalone MongoDB Transaction Scope:** Local standalone `mongod` does not support multi-document replica-set transactions. DairyMitra mitigates partial failures via single-document atomic conditional `$inc`/`$gte` stock updates, upfront unique index guards (`idempotency_key`, supplier invoice, source links), and compensating rollbacks. Enabling a MongoDB replica set is recommended for large multi-branch deployments.
2. **Forecast Horizon & Data Volume:** ML forecasting requires >= 14 calendar days with variance; empirical 95% residual intervals widen over longer horizons (`sqrt(step)`) and assume relatively stationary operations.
3. **Browser UI:** Automated UI verification used Streamlit `AppTest` + HTTP endpoint probing; interactive visual inspection in Chrome/Edge should be completed by the project owner during acceptance testing.
