# DairyMitra — GitHub Release Guide

**Target Repository:** `https://github.com/Prathmesh-Yadav0269/DairyMitra`  
**Release & Current Default Branch:** `release/v2.0-verified`  
**Preserved Upstream Reference:** `origin` (`https://github.com/Sakshii0204/Dairymitra.git`) — never pushed to.

## Remote History Reconciliation Note
- During the initial Prompt 1 audit, `Prathmesh-Yadav0269/DairyMitra` contained prior Phase 0–1 documentation commits (`14` branches).
- Before Master Prompt 2 began, the owner emptied/recreated the target repository (`0` commits, `0` branches, `0` issues).
- Pushing `release/v2.0-verified` initialized the repository cleanly without overwriting or force-pushing any remote history; GitHub automatically set `release/v2.0-verified` as the repository's default branch.
- Because no `main` branch existed at push time, no PR into `main` could be opened automatically. The owner may rename `release/v2.0-verified` to `main` or create `main` and merge via GitHub UI.

## Pre-Push Verification Checklist
- [x] Timestamped pre-change backups saved outside repository.
- [x] `.env`, `.venv/`, `.venv_old/`, `models_store/`, `*.joblib`, `logs/`, `*.log` verified ignored by `.gitignore`.
- [x] Zero hardcoded local Windows paths across public Markdown documentation (`README.md`, `docs/*.md`, `knowledge_base/*.md`, `data/synthetic/*.md`).
- [x] Zero real secrets across working tree, staged changes, and Git history.
- [x] Existing Sakshi Pawar attribution notices preserved verbatim; no invented ownership transfer.
- [x] Duplicate `1.1 MB` raw root logo PNG excluded from Git commits (optimized RGBA assets live in `assets/branding/`).
- [x] Zero destructive Git commands (`--force`, `reset --hard`, `clean -fd`) used.

## Pending Owner Decision — Repository LICENSE (Issue #4)
No `LICENSE` file has been added because license selection (e.g., MIT, Apache-2.0, Proprietary / All Rights Reserved) requires explicit copyright-holder authorization. Existing attribution notices are preserved intact; Issue #4 remains OPEN until the owner commits an approved `LICENSE`.
