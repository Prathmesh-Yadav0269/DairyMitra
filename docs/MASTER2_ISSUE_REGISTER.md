# DairyMitra — Master Prompt 2 & Final GitHub Issue Register

**Repository:** `https://github.com/Prathmesh-Yadav0269/DairyMitra`  
**Default Branch:** `main` · **Preserved Release Branch:** `release/v2.0-verified`  
**Final Totals:** **5 CLOSED · 1 OPEN**

| Issue | Problem | Fix | Tests | Commits | Status |
|---|---|---|---|---|---|
| [#1](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/1) | Test isolation & `.env` leakage | Added `GEMINI_ENABLED` toggle + `_env_file=None` in test `Settings` | `pytest 115/115 PASS`, Playwright PASS | `dbbc337` | **CLOSED** |
| [#2](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/2) | `MongoClient` tuning + host MongoDB auth & `rs0` | Hardened `MongoClient`, added `docker-compose.mongodb.yml` + `scripts/mongo-init-rs.sh`, verified isolated `--auth` & `rs0` `13/13` | `test_database.py 10/10`, isolated `--auth` `PASS`, `rs0` `13/13` | `d4e0a1a`, `86109eb` | **OPEN** (Host Windows Admin elevation / Docker Desktop start required) |
| [#3](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/3) | Missing `change_password`, `reset_password`, `unlock_user` | Implemented in `UserService` + `UserRepository.clear_lockout()` w/ session revocation & audit logs | `pytest 115/115 PASS` | `dbbc337` | **CLOSED** |
| [#4](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/4) | Hardcoded local paths, default branch, missing `LICENSE` | Added conservative **All Rights Reserved** `LICENSE`, cleaned docs, pushed `main` & set default branch (`release/v2.0-verified` kept), preserved Sakshi Pawar attribution | Fresh GitHub clone `115/115 PASS`, `0` secrets, `0` local paths | `63df77d`, `13837d9` | **CLOSED** |
| [#5](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/5) | `pip-audit`, `bandit`, `ruff` & dependency advisories | Upgraded `streamlit 1.69.0`, `pillow 13.0.0`, `pyarrow 23.0.1`, `pymongo 4.18.3`, `dnspython 2.9.2`, `python-dotenv 1.2.2`, `pytest 9.0.3` (`82/83` advisories fixed); documented unpatched upstream `CVE-2026-137940` (`fix_versions=[]`, unused `ImageMath`) | `pip check PASS`, `bandit 0 HIGH/MED`, `pytest 115/115 PASS`, `rs0 13/13 PASS` | `ba23cfa`, `92f2b97`, `1bbbcf3` | **CLOSED** |
| [#6](https://github.com/Prathmesh-Yadav0269/DairyMitra/issues/6) | `55` deprecated `use_container_width=True` calls + full responsive QA | Migrated `55/55` to `width="stretch"` (`0` remaining); verified `63/63` page-viewport checks + `9/9` EN/HI/MR cells + `5/5` RBAC on `streamlit 1.69.0` | `test_ui_redesign_pages.py 5/5`, Playwright `63/63` + `9/9` PASS | `fa4811c` | **CLOSED** |
