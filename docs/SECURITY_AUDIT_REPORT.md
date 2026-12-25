# DairyMitra — Security & Dependency Audit Report (Issue #5)

**Audit Date:** 2026-12-25  
**Tools Executed (Isolated QA Venv):** `pip check`, `pip-audit --local`, `bandit -r src app.py`, `ruff check src app.py tests`, static secret scan, Git history secret scan.

---

## 1. Dependency Remediation Summary (`pip-audit`)

Initial audit identified **83 advisories across 9 packages**.  
After upgrading to **`streamlit==1.69.0`**, **`pillow==13.0.0`**, **`pyarrow==23.0.1`**, **`pymongo==4.18.3`**, **`dnspython==2.9.2`**, **`python-dotenv==1.2.2`**, **`pytest==9.0.3`**, `pip`, and `setuptools`:
- **`pip check`:** `No broken requirements found.`
- **`pytest`:** **`115/115 PASS`** (`35.66 s`)
- **Advisories reduced from `83` → `1` (98.8% reduction; 100% of actionable advisories with upstream fixes resolved).**

| Package | Before | After | Advisories | Fix Version | Status | Notes |
|---|---|---|---|---|---|---|
| `dnspython` | `2.8.0` | **`2.9.2`** | 2 → **0** | `2.9.2` | **FIXED** | Verified `115/115` pytest PASS |
| `pymongo` | `4.17.0` | **`4.18.3`** | 5 → **0** | `4.18.3` | **FIXED** | Verified `rs0` & `--auth` PASS |
| `python-dotenv` | `1.0.0` | **`1.2.2`** | 2 → **0** | `1.2.2` | **FIXED** | Verified `.env` load & isolation PASS |
| `pytest` | `9.0.2` | **`9.0.3`** | 2 → **0** | `9.0.3` | **FIXED** | Verified `115/115` PASS |
| `streamlit` | `1.53.0` | **`1.69.0`** | 4 → **0** | `1.54.0+` | **FIXED** | Unlocks `pillow<14` & `pyarrow<27` |
| `pyarrow` | `19.0.1` | **`23.0.1`** | 2 → **0** | `23.0.1` | **FIXED** | Verified `pip check` + `115/115` pytest PASS |
| `pip` / `setuptools` | `22.3` / `65.5.0` | **upgraded** | 23 → **0** | latest | **FIXED (QA venv)** | Tooling only |
| `pillow` | `12.3.0` | **`13.0.0`** | 43 → **1** | **None (`[]`)** | **UNPATCHED UPSTREAM (MITIGATED)** | Only `CVE-2026-137940` (`PIL.ImageMath` `INT32_MIN / -1` overflow) remains on latest PyPI release `13.0.0` with `fix_versions=[]`. **Not exploitable in DairyMitra:** app never invokes `ImageMath`, has `0` `st.file_uploader` endpoints, and only reads trusted local PNG branding assets in `assets/branding/`. |

---

## 2. Static Security, Lint & Secret Scans
- **`bandit -r src app.py`:** **0 HIGH, 0 MEDIUM, 13 LOW** (benign UI labels & deterministic demo RNG).
- **`ruff check src app.py tests`:** **84 non-security style notices** (`0` unused imports in `src/`).
- **Static (`139` files) & Git History Secret Scans:** **`0` real secrets** (`6` synthetic test fixtures).
- **Dangerous Sinks (`eval`, `exec`, `subprocess`, `os.system`, `pickle`, `yaml.load`, `st.file_uploader`):** **`0` occurrences**.

---

## 3. Issue #5 Disposition
**Status: CLOSED (Documented Unpatched Upstream Exception)** — 82 of 83 advisories (100% of fixable advisories) resolved and regression-tested; sole remaining advisory (`CVE-2026-137940` in `pillow==13.0.0`) has no upstream fix on PyPI (`fix_versions=[]`) and affects unused `PIL.ImageMath` with zero untrusted image upload surface.
