# DairyMitra — Phases 1–4 (Foundation, Dairy Ops, Inventory & Finance, Analytics & AI)

DairyMitra is a centralized operations management platform for small and medium dairy cooperative societies in India.

## Approved Technology Stack
- **Language:** Python 3.11+
- **UI Framework:** Streamlit (`1.53.0`)
- **Database:** MongoDB (`dairymitra_db`) via `pymongo` (`4.17.0`)
- **ML & Explainability:** `pandas`, `numpy`, `scikit-learn`, `shap`, `plotly`, `joblib`
- **Authentication & Security:** Application-managed auth, `bcrypt` password hashing, HMAC-SHA256 hashed server-side sessions, service-layer 5-role RBAC
- **Auditability:** Append-only centralized `audit_logs` with automatic credential redaction
- **Languages:** English (`en`), Hindi (`hi`), Marathi (`mr`)

## Implemented Capabilities
- **Phase 1:** Auth, server-side sessions, 5-role RBAC (`ADMIN`, `MANAGER`, `ACCOUNTANT`, `OPERATOR_STAFF`, `VIEWER`), user management, append-only audit logs, EN/HI/MR i18n.
- **Phase 2:** Farmer registration/search/profile/deactivation, configurable milk rate rules (linear formula & slab chart + explicit rate), farmer-linked milk collections with corrections & void trail, independent milk sales management, and operational summaries.
- **Phase 3:** Feed inventory & stock adjustments, supplier management & feed purchases, farmer-linked feed sales with atomic stock deduction & cancellation restoration, farmer payments against real net dues, cash/bank income & expense ledger, and financial/inventory reports.
- **Phase 4:** Historical analytics & operational dashboards, time-aware ML forecasting vs baselines, SHAP global & local explainability, immutable ML model registry & version control, read-only what-if simulations, and grounded advisory AI recommendations.

---

## Local Setup & Execution

### 1. Create and activate virtual environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure environment variables
Copy `.env.example` to `.env` and set a strong `APP_SECRET_KEY` (at least 32 characters) and your `MONGODB_URI`:
```powershell
Copy-Item .env.example .env
```
> Never commit `.env` or plaintext secrets to version control.

### 3. Ensure MongoDB is running
Start your local MongoDB service (`mongod` listening on `127.0.0.1:27017` by default):
```powershell
Start-Service MongoDB
```

### 4. Bootstrap initial `ADMIN` account
Run once to create the first `ADMIN` user and initialize `dairymitra_db` collections and indexes:
```powershell
.\.venv\Scripts\python.exe -m src.scripts.bootstrap_admin --username admin --full-name "Society Admin"
```
You will be prompted securely for the password (or supply `BOOTSTRAP_ADMIN_PASSWORD` in the environment for automated provisioning).

### 5. Run the Streamlit application
```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

- **Local Login URL:** `http://localhost:8501`
- **Admin Username:** `admin` *(never store or commit plaintext passwords in `README.md` or version control)*
- **Changing the Admin Password:** DairyMitra does not currently expose a self-service password-change form in the UI. To rotate the `admin` password locally, run an interactive one-off Python command using the virtual environment's `hash_password()` helper (`src/security/password.py`) to update `password_hash`, reset `failed_login_attempts`/`locked_until`, and call `SessionRepository.revoke_all_for_user()` on `dairymitra_db`.

### 6. Run automated tests
```powershell
.\.venv\Scripts\python.exe -m pytest
```

---

## Architecture Overview
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the layered architecture, five-role RBAC matrix, provisional future-phase permissions, and MongoDB schema/index design.
