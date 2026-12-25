# DairyMitra — Database Setup, Credentials & Hardening Guide

**Important:** Never confuse these three completely separate credentials:

| Credential | Purpose | Storage Location | Active Deployment Status |
|---|---|---|---|
| **1. MongoDB Database Credentials** | Authenticates `MongoClient` to MongoDB server | `.env` (`MONGODB_URI`, `MONGO_ROOT_*`, `MONGO_APP_*`, gitignored) | **ACTIVE & VERIFIED** via Docker Compose `mongo:8.2` (`rs0` + `--auth` + `--keyFile` on `127.0.0.1:27017`) |
| **2. DairyMitra Application Admin Login** | Authenticates human operator into Streamlit UI (`users` collection, `bcrypt` hashed) | MongoDB `users` collection (`dairymitra_db` / `dairymitra_demo_db`) | Bootstrapped (`prathmesh`, role `ADMIN`) |
| **3. Google Gemini API Key** | Authenticates backend RAG/summaries to Google Gemini API | `.env` (`GEMINI_API_KEY`, gitignored) | Configured (`PRESENT`); `GEMINI_ENABLED=false` forces offline mode |

---

## 1. Active Hardened Docker MongoDB Deployment (Verified 2026-12-25)
- **Container:** `dairymitra-mongo-rs0` (`mongo:8.2`, Docker Engine `29.10.1`, Linux containers)
- **Endpoint:** `127.0.0.1:27017`
- **Replica Set:** `rs0` (`isWritablePrimary=true`, multi-document ACID transactions enabled)
- **Authentication:** **ENABLED** (`--auth` + persistent auto-generated `--keyFile /etc/mongo-keyfile/rs.key` with mode `400`, owned by `mongodb:mongodb`)
- **Persistent Volumes:** `dairymitra_dairymitra_mongo_data` (`/data/db`) and `dairymitra_dairymitra_mongo_keyfile` (`/etc/mongo-keyfile`)
- **Least-Privilege Application User:** `dairymitra_app` (`readWrite` scoped ONLY to `dairymitra_db` and `dairymitra_demo_db`)
- **Verified Live Checks (`artifacts/final_database_integrity.json`):**
  1. Container healthy + persistent volumes attached (`PASS`).
  2. Unauthenticated access rejected (`OperationFailure`, `PASS`).
  3. Replica set `rs0` PRIMARY + `supports_transactions()=True` (`PASS`).
  4. Least-privilege verified: unauthorized DB write denied (`OTHER_DB_DENIED=True`), `admin` user management denied (`ADMIN_PRIV_DENIED=True`), authorized DB access succeeds (`PASS`).
  5. DairyMitra app connectivity + `72` indexes + deterministic demo seed (`10` farmers, `100` milk collections) (`PASS`).
  6. Multi-document ACID commit/rollback + 4-way concurrent farmer payout guard (`1/4` succeeded, `3/4` rejected with `ValidationError`, `0.00` remaining balance) (`PASS`).
  7. Database container restart persistence verified (`PASS`).
  8. Streamlit app start & restart `/_stcore/health` verified (`PASS`).
  9. `mongodump` + isolated `mongorestore` verified 100% document count match across all `16` collections (`226` documents) and temporary restore DB dropped cleanly (`PASS`).

---

## 2. Database Isolation: Live vs Demo
- **Live Database:** `dairymitra_db` (`DEMO_MODE=false`) — preserved untouched.
- **Demo Database:** `dairymitra_demo_db` (`DEMO_MODE=true`) — isolated `10` farmers × `10` milk collections = `100` entries (`DM_DEMO_V1`).
- `src/scripts/seed_demo_data.py` refuses to seed or reset `dairymitra_db`.

---

## 3. Reproducible Docker Compose Deployment (`docker-compose.mongodb.yml`)
1. Set strong random credentials in local gitignored `.env` (never commit):
   ```env
   MONGO_ROOT_USER=dairymitra_root
   MONGO_ROOT_PASS=<STRONG_RANDOM_PASSWORD>
   MONGO_APP_USER=dairymitra_app
   MONGO_APP_PASS=<STRONG_RANDOM_PASSWORD>
   MONGODB_URI=mongodb://dairymitra_app:<URL_ENCODED_APP_PASSWORD>@127.0.0.1:27017/?authSource=admin&replicaSet=rs0
   MONGODB_DB_NAME=dairymitra_db
   DEMO_MODE=false
   DEMO_DB_NAME=dairymitra_demo_db
   ```
2. Start the hardened replica set and one-shot initializer:
   ```bash
   docker compose -f docker-compose.mongodb.yml up -d
   docker compose -f docker-compose.mongodb.yml ps -a
   ```
3. `dairymitra-mongo-init` automatically initiates `rs0`, waits for `PRIMARY`, and idempotently creates the least-privilege `MONGO_APP_USER`.

---

## 4. Optional Host Windows Service / Hosted Production Notes
- The legacy host Windows `MongoDB` service (`StartType: Manual`, `Stopped`) was left untouched so existing host data files remain completely safe.
- For hosted production deployments, use **MongoDB Atlas** (TLS + SCRAM auth + 3-node replica set + VPC/IP allowlist + automated point-in-time backups).
