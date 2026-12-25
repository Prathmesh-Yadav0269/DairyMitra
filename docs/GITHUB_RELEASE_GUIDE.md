# DairyMitra — GitHub Release Guide

**Target Repository:** `https://github.com/Prathmesh-Yadav0269/DairyMitra`  
**Release Branch:** `release/v2.0-verified`  
**Preserved Upstream Reference:** `origin` (`https://github.com/Sakshii0204/Dairymitra.git`) — never pushed to.

## Pre-Push Verification Checklist
- [x] Timestamped pre-change backup saved outside repo (`E:\dairymitra_qa\backups\pre_master2_20261225`).
- [x] `.env`, `.venv/`, `.venv_old/`, `models_store/`, `*.joblib`, `logs/`, `*.log` verified ignored by `.gitignore`.
- [x] `0` real secrets across tracked/staged files and Git history (`139` files scanned).
- [x] `114/114` `pytest` PASS, `13/13` isolated `rs0`+standalone DB/ML/finance PASS, `15/15` Playwright E2E PASS (`0` console errors).
- [x] Existing Sakshi Pawar attribution notices preserved verbatim.
- [x] Zero destructive Git commands (`--force`, `reset --hard`, `clean -fd`) used.

## Owner Post-Push Steps
1. Review `release/v2.0-verified` on `https://github.com/Prathmesh-Yadav0269/DairyMitra`.
2. Promote `release/v2.0-verified` to `main` via GitHub UI (or merge PR once `main` is initialized).
3. Resolve open GitHub issues before production deployment:
   - **#2**: Enable MongoDB auth + replica set (`rs0`) in Administrator PowerShell (or MongoDB Atlas).
   - **#4**: Add explicit owner-approved `LICENSE` file.
   - **#5**: Plan compatibility-tested upgrades for `9` `pip-audit` packages (`pillow`, `streamlit`, `pymongo`, `pyarrow`, `dnspython`, `python-dotenv`, `pytest`, `pip`, `setuptools`).
   - **#6**: Schedule `use_container_width=True` -> `width="stretch"` migration across `55` UI call sites.
