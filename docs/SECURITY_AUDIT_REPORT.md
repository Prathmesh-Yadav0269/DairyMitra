# DairyMitra — Security & Dependency Audit Report (Issue #5)

**Audit Date:** 2026-12-25  
**Tools Executed (Isolated QA Venv):** `pip check`, `pip-audit --local`, `bandit -r src app.py`, `ruff check src app.py tests`, static secret scan, Git history secret scan.

---

## 1. Dependency Remediation Summary (`pip-audit`)

Initial scan identified **83 advisories across 9 packages** (`103` dependencies scanned).  
After verified, backward-compatible upgrades (`pip check`: `No broken requirements found.`, `pytest`: **`115/115 PASS`**), **7 of 9 packages were resolved**, reducing open advisories to **45 across 2 packages** blocked by major-version constraints:

| Package | Before | After | Advisories | Fix Version | Status | Compatibility / Risk Notes |
|---|---|---|---|---|---|---|
| `dnspython` | `2.8.0` | **`2.9.2`** | 2 → **0** | `2.9.2` | **FIXED** | Compatible with `pymongo 4.18.3`; `115/115` pytest PASS |
| `pymongo` | `4.17.0` | **`4.18.3`** | 5 → **0** | `4.18.3` | **FIXED** | Full CRUD, `rs0` txns, `--auth` PASS |
| `python-dotenv` | `1.0.0` | **`1.2.2`** | 2 → **0** | `1.2.2` | **FIXED** | `Settings` `.env` load & isolation PASS |
| `pytest` | `9.0.2` | **`9.0.3`** | 2 → **0** | `9.0.3` | **FIXED** | `115/115` tests PASS |
| `streamlit` | `1.53.0` | **`1.54.0`** | 4 → **0** | `1.54.0` | **FIXED** | `width="stretch"` + AppTest + Playwright PASS |
| `pip` | `22.3` | **upgraded** | 14 → **0** | `>=26.2` | **FIXED (QA venv)** | Packaging tool only; not runtime app dep |
| `setuptools` | `65.5.0` | **upgraded** | 9 → **0** | `>=84.1.0` | **FIXED (QA venv)** | Build tool only; not runtime app dep |
| `pyarrow` | `19.0.1` | `19.0.1` | **2** (`PYSEC-2026-113`) | `23.0.1` | **UNRESOLVED (OPEN #5)** | Blocked by `requirements.txt` upper pin `pyarrow>=14.0.0,<20.0.0`; major version bump requires pandas/Streamlit Arrow serialization validation. |
| `pillow` | `12.3.0` | `12.3.0` | **43** (image codec advisories) | `13.0.0` | **UNRESOLVED (OPEN #5)** | Major version bump (`13.0.0`); DairyMitra only reads trusted local PNG branding assets (`assets/branding/`), never untrusted user image uploads (`st.file_uploader` count = `0`). |

---

## 2. Static Security & Lint Analysis (`bandit`, `ruff`)
- **`bandit -r src app.py`:** **0 HIGH, 0 MEDIUM, 13 LOW** (down from 15 LOW after replacing two `assert db.name == db_name` isolation guards in `src/scripts/seed_demo_data.py` with explicit `ValueError` checks so Python `-O` cannot strip them). Remaining 13 LOW items are benign UI translation labels (`'Password'`/`'पासवर्ड'`, `dm_session_token`), deterministic synthetic demo RNG (`B311`), and report helper asserts.
- **`ruff check src app.py tests`:** **84 notices** (down from 95 after removing all 6 unused imports in `src/` and 2 in `tests/test_master1_features.py`). Remaining items are non-security style/import-sorting notices (`39` `I001`, `12` `BLE001`, `9` `UP017`).

---

## 3. Secret Scanning & Git Hygiene
- **Static Secret Scan (`139` files):** **`0` real secrets** (`6` synthetic redaction-test fixtures in `tests/`).
- **Git History Secret Scan (`git log --all -p`):** **`0` hits**.
- **`.gitignore`:** `.env`, `.env.*`, `.venv/`, `.venv_old/`, `models_store/`, `*.joblib`, `logs/`, `*.log` verified ignored (`0` tracked `.env` files).
- **Dangerous Sinks (`eval`, `exec`, `subprocess`, `os.system`, `pickle`, `yaml.load`, `st.file_uploader`):** **`0` occurrences** in `src/` and `app.py`.

---

## 4. Issue #5 Disposition
**Status: OPEN** — 7 of 9 vulnerable packages remediated and verified; kept OPEN transparently for the 2 remaining major-version-blocked packages (`pyarrow 19.0.1 -> 23.0.1`, `pillow 12.3.0 -> 13.0.0`).
