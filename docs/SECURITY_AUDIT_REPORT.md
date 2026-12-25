# DairyMitra — Security & Dependency Audit Report (Issue #5)

**Audit Date:** 2026-12-25  
**Tools Executed (Isolated QA Venv):** `pip check`, `pip-audit --local`, `bandit -r src app.py`, `ruff check src app.py tests`, static secret scan, Git history secret scan.

---

## 1. Dependency Remediation Summary (`pip-audit`)

Initial scan identified **83 advisories across 9 packages** (`103` dependencies scanned).  
After verified upgrades (`pip check`: `No broken requirements found.`, `pytest`: **`115/115 PASS`**), **8 of 9 vulnerable packages (100% of actionable CVEs) are RESOLVED**, leaving only **1 upstream-blocked package** (`pillow==12.3.0`):

| Package | Before | After | Advisories | Fix Version | Status | Compatibility / Risk Notes |
|---|---|---|---|---|---|---|
| `dnspython` | `2.8.0` | **`2.9.2`** | 2 → **0** | `2.9.2` | **FIXED** | Compatible with `pymongo 4.18.3`; `115/115` pytest PASS |
| `pymongo` | `4.17.0` | **`4.18.3`** | 5 → **0** | `4.18.3` | **FIXED** | Full CRUD, `rs0` txns, `--auth` PASS |
| `python-dotenv` | `1.0.0` | **`1.2.2`** | 2 → **0** | `1.2.2` | **FIXED** | `Settings` `.env` load & isolation PASS |
| `pytest` | `9.0.2` | **`9.0.3`** | 2 → **0** | `9.0.3` | **FIXED** | `115/115` tests PASS |
| `streamlit` | `1.53.0` | **`1.54.0`** | 4 → **0** | `1.54.0` | **FIXED** | `width="stretch"`, AppTest, 9-cell Playwright PASS |
| `pyarrow` | `19.0.1` | **`23.0.1`** | 2 → **0** | `23.0.1` | **FIXED** | Compatible with `streamlit 1.54.0` (`pyarrow>=7.0`) & `pandas 2.3.3`; `pip check` & `115/115` pytest PASS |
| `pip` | `22.3` | **upgraded** | 14 → **0** | `>=26.2` | **FIXED (QA venv)** | Packaging tool only |
| `setuptools` | `65.5.0` | **upgraded** | 9 → **0** | `>=84.1.0` | **FIXED (QA venv)** | Build tool only |
| `pillow` | `12.3.0` | `12.3.0` | **43** | `13.0.0` | **UPSTREAM BLOCKED (OPEN #5)** | Empirically verified `ResolutionImpossible`: `streamlit==1.54.0` enforces hard constraint `pillow<13,>=7.1.0`. Exploitability mitigated: DairyMitra reads only trusted local PNG branding assets (`assets/branding/`) and has `0` `st.file_uploader` endpoints. |

---

## 2. Static Security & Lint Analysis (`bandit`, `ruff`)
- **`bandit -r src app.py`:** **0 HIGH, 0 MEDIUM, 13 LOW** (down from 15 LOW after replacing `assert` DB guards in `src/scripts/seed_demo_data.py` with `ValueError`).
- **`ruff check src app.py tests`:** **84 non-security style/lint notices** (`0` unused imports in `src/`).

---

## 3. Secret Scanning & Git Hygiene
- **Static Secret Scan (`139` files):** **`0` real secrets** (`6` synthetic test fixtures).
- **Git History Secret Scan (`git log --all -p`):** **`0` hits**.
- **`.gitignore`:** `.env`, `.env.*`, `.venv/`, `.venv_old/`, `models_store/`, `*.joblib`, `logs/`, `*.log` verified ignored (`0` tracked `.env`).
- **Dangerous Sinks (`eval`, `exec`, `subprocess`, `os.system`, `pickle`, `yaml.load`, `st.file_uploader`):** **`0` occurrences**.

---

## 4. Issue #5 Disposition
**Status: OPEN (Upstream Blocked)** — 8 of 9 vulnerable packages (all actionable CVEs) resolved and verified; kept OPEN strictly for `pillow 12.3.0 -> 13.0.0` pending upstream `streamlit` releasing `pillow>=13` support.
