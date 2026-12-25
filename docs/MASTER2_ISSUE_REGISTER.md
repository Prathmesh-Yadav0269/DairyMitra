# DairyMitra — Master Prompt 2 & Final GitHub Issue Register

**Repository:** `https://github.com/Prathmesh-Yadav0269/DairyMitra`  
**Release Branch (Current Default):** `release/v2.0-verified`

| Issue | Problem | Fix | Tests | Commit | Status |
|---|---|---|---|---|---|
| [#1](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/1) | Test isolation & `.env` leakage broke `test_home_page_system_health_states` & offline HI/MR Playwright | Added `GEMINI_ENABLED` toggle + `_env_file=None` in test `Settings` | `pytest 115/115 PASS`, Playwright `17/17 PASS` | `dbbc337` | **CLOSED** |
| [#2](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/2) | `MongoClient` tuning + host Windows MongoDB auth & `rs0` requirement | Hardened `MongoClient` (`socketTimeoutMS`, `maxPoolSize`, `retryWrites`) + verified isolated `--auth` least-privilege & `rs0` ACID rollback | `test_database.py 10/10 PASS`, isolated `--auth` `PASS`, `rs0` `13/13 PASS`; host service `BLOCKED` | `d4e0a1a` | **OPEN** (Host Windows Admin elevation required) |
| [#3](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/3) | Missing `change_password`, admin `reset_password`, admin `unlock_user` | Implemented all 3 in `UserService` + `UserRepository.clear_lockout()` w/ session revocation & audit logs | `pytest 115/115 PASS` | `dbbc337` | **CLOSED** |
| [#4](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/4) | Hardcoded local paths, remote history reconciliation, missing `LICENSE` | Removed all local paths (`0` hits across public `.md` docs), reconciled branch history, preserved Sakshi Pawar attribution | `0` local path hits, `0` secrets | `63df77d` | **OPEN** (Pending owner `LICENSE` decision) |
| [#5](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/5) | `pip-audit`, `bandit`, `ruff` & dependency advisories | Upgraded `7/9` vulnerable packages (`dnspython`, `pymongo`, `python-dotenv`, `pytest`, `streamlit`, `pip`, `setuptools`), removed all `src/` unused imports, replaced `seed_demo_data.py` asserts | `pip check PASS`, `bandit 0 HIGH/MED`, `pytest 115/115 PASS`, `pip-audit` `2` pkgs left | `ba23cfa` | **OPEN** (`pillow 12.3.0`, `pyarrow 19.0.1` major bumps deferred) |
| [#6](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/6) | `55` deprecated `use_container_width=True` calls + 3-viewport responsive E2E | Migrated all `55/55` calls across `20` UI files to `width="stretch"` (`0` remaining) & verified Desktop/Tablet/Mobile × EN/HI/MR | `test_ui_redesign_pages.py 5/5 PASS`, Playwright 3-viewport `17/17 PASS` | `fa4811c` | **CLOSED** |
