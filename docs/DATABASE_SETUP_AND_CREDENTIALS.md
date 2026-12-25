# DairyMitra — Database Setup, Credentials & Hardening Guide

**Important:** Never confuse these three completely separate credentials:

| Credential | Purpose | Storage Location | Current Local Status |
|---|---|---|---|
| **1. MongoDB Database Credentials** | Authenticates `MongoClient` to MongoDB server | `.env` (`MONGODB_URI`, gitignored) | **Not enabled** (`mongod.cfg` `#security:` commented out; requires Windows Administrator elevation to modify) |
| **2. DairyMitra Application Admin Login** | Authenticates human operator into Streamlit UI (`users` collection, `bcrypt` hashed) | MongoDB `users` collection (`dairymitra_db` / `dairymitra_demo_db`) | Bootstrapped (`prathmesh`, role `ADMIN`) |
| **3. Google Gemini API Key** | Authenticates backend RAG/summaries to Google Gemini API | `.env` (`GEMINI_API_KEY`, gitignored) | Configured (`PRESENT`); `GEMINI_ENABLED=false` forces offline mode |

---

## 1. Current Local MongoDB Status (Verified 2026-12-25)
- **Engine:** MongoDB Server `8.2.3` (`C:\Program Files\MongoDB\Server\8.2\bin\mongod.exe`)
- **Config File:** `C:\Program Files\MongoDB\Server\8.2\bin\mongod.cfg`
- **Service Status:** Windows service `MongoDB` (`StartType: Manual`, currently `Stopped`).
- **Authentication:** **Disabled** (`#security:` commented out). **No database username or password is currently configured.**
- **Replica Set:** **Disabled / Standalone** (`#replication:` commented out).
- **Elevation Blocker:** Master Prompt 2 ran in a non-Administrator shell (`IS_WINDOWS_ADMIN=False`), so modifying `C:\Program Files\MongoDB\Server\8.2\bin\mongod.cfg` or restarting the Windows `MongoDB` service was **blocked by OS permissions** (zero silent bypasses or unsafe workarounds attempted).
- **Application Driver Hardening Applied (`src/db/connection.py`):** Explicit `connectTimeoutMS=5000`, `serverSelectionTimeoutMS=5000`, `socketTimeoutMS=20000`, `maxPoolSize=50`, `retryWrites=True`, `tz_aware=True` (verified in `tests/test_database.py::test_mongo_client_hardened_options_and_reconnect`, `10/10 PASS`).
- **Isolated `--auth` Least-Privilege Verification (`127.0.0.1:27019`, disposable):** Verified `UNAUTH_REJECTED=True`, `dairymitra_app` (`readWrite` scoped to single DB) `ping=healthy`, index creation + app login `PASS`, and cross-DB write `OTHER_DB_DENIED=True`.

---

## 2. Database Isolation: Live vs Demo
- **Live Database:** `dairymitra_db` (`DEMO_MODE=false`) — preserved untouched.
- **Demo Database:** `dairymitra_demo_db` (`DEMO_MODE=true`) — isolated `10` farmers × `10` milk collections = `100` entries (`DM_DEMO_V1`).
- `src/scripts/seed_demo_data.py` refuses to seed or reset `dairymitra_db`.

---

## 3. Owner Procedure — Enable Least-Privilege MongoDB Auth & Single-Node `rs0` (Run in Administrator PowerShell)

### Step A — Start MongoDB & Create Least-Privilege Users (Before Enabling Auth)
1. Open **PowerShell as Administrator**:
   ```powershell
   Start-Service MongoDB
   ```
2. Create an administrative user (`mongo_admin` in `admin`) **first** so you never lock yourself out, then create a least-privilege application user (`dairymitra_app`) scoped ONLY to `dairymitra_db` and `dairymitra_demo_db`:
   ```python
   # Run locally with a strong random password generated via Python secrets.token_urlsafe(24)
   # Never paste passwords into Git, logs, or chat.
   from pymongo import MongoClient
   import secrets

   admin_pwd = secrets.token_urlsafe(24)
   app_pwd = secrets.token_urlsafe(24)
   c = MongoClient("mongodb://127.0.0.1:27017/?directConnection=true")
   c["admin"].command("createUser", "mongo_admin", pwd=admin_pwd, roles=[{"role": "userAdminAnyDatabase", "db": "admin"}, {"role": "clusterAdmin", "db": "admin"}])
   c["admin"].command("createUser", "dairymitra_app", pwd=app_pwd, roles=[{"role": "readWrite", "db": "dairymitra_db"}, {"role": "readWrite", "db": "dairymitra_demo_db"}])
   # Save app_pwd directly into your local gitignored .env (MONGODB_URI) and store admin_pwd in your password manager.
   ```

### Step B — Enable Auth & Single-Node Replica Set (`rs0`) in `mongod.cfg`
Edit `C:\Program Files\MongoDB\Server\8.2\bin\mongod.cfg` (as Administrator):
```yaml
security:
  authorization: enabled
replication:
  replSetName: rs0
```
Restart service and initiate `rs0`:
```powershell
Restart-Service MongoDB
# Then run rs.initiate({_id: "rs0", members: [{_id: 0, host: "127.0.0.1:27017"}]}) authenticated as mongo_admin.
```

### Step C — Update Local `.env` (Never Commit)
```env
MONGODB_URI=mongodb://dairymitra_app:<URL_ENCODED_APP_PASSWORD>@127.0.0.1:27017/?authSource=admin&replicaSet=rs0
MONGODB_DB_NAME=dairymitra_db
DEMO_MODE=false
DEMO_DB_NAME=dairymitra_demo_db
```
## 4. Reproducible Docker Compose Alternative (`docker-compose.mongodb.yml`)
For local/staging deployments where Docker Desktop is running, use the provided `docker-compose.mongodb.yml` and `scripts/mongo-init-rs.sh` (single-node `rs0` + `--auth` + persistent volume + healthcheck, reading `MONGO_ROOT_USER`, `MONGO_ROOT_PASS`, `MONGO_APP_USER`, `MONGO_APP_PASS` solely from local ignored `.env`).
*(Note: Docker CLI `29.10.1` is installed on this host, but the Docker Desktop Linux engine daemon was not running during execution, and `IS_WINDOWS_ADMIN=False` prevented modifying host `mongod.cfg`; therefore Issue #2 remains honestly OPEN until the owner starts Docker Desktop, runs the Administrator PowerShell steps above, or connects an authorized MongoDB Atlas cluster.)*

For hosted production, use **MongoDB Atlas** (TLS + SCRAM auth + 3-node replica set + automated point-in-time backups).
