# DairyMitra — Final Regression & QA Test Report

**Date:** 2026-12-25  
**Environment:** Python `3.11.0`, Streamlit `1.54.0`, PyMongo `4.18.3`, MongoDB `8.2.3`, Scikit-learn `1.6.1`, SHAP `0.49.1`, Google GenAI `1.75.0` (deterministic offline mode `GEMINI_ENABLED=false` for repeatable E2E).

## 1. Test Execution Summary

| Suite | Scope | Passed | Failed | Skipped | Duration | Status |
|---|---|---:|---:|---:|---:|---|
| `pytest` (Unit + AppTest) | Auth, RBAC, DB, 5 workflows, analytics, ML, SHAP, anomaly, RAG, Gemini sequential fallback, 1-tap i18n, Demo seed, UI smoke | **115** | **0** | **0** | `29.56 s` | **PASS** |
| Isolated `rs0` + Standalone MongoDB | ACID rollback, standalone compensation (`0` orphans), 50-entry Decimal precision (`21264.50`), payout write-skew, ML 28d (`513.0 ms`), BSON backup/restore (`16` cols), reconnect | **13** | **0** | **0** | `24 s` | **PASS** |
| Isolated `--auth` Least-Privilege MongoDB | `UNAUTH_REJECTED`, `dairymitra_app` `readWrite` ping/index/login, `OTHER_DB_DENIED` | **1** | **0** | **0** | `29 s` | **PASS** |
| Playwright Chrome E2E (3 Viewports × 3 Languages) | `1366×1150`, `768×1024`, `360×800`; EN/HI/MR; `21/21` pages `0` exceptions; `5/5` RBAC (`20/19/18/14/16`); Marathi offline FAQ E2E; `0` console errors | **17** | **0** | **0** | `142 s` | **PASS** |

## 2. E2E Matrix by Viewport & Language

| Viewport | Languages Verified | Overflow Check | Result |
|---|---|---|---|
| Desktop `1366 × 1150` | EN, HI, MR (`21/21` pages, `5/5` RBAC, offline MR FAQ) | Zero horizontal overflow | **PASS** |
| Tablet `768 × 1024` | EN, HI (`240px` sidebar) | Zero horizontal overflow | **PASS** |
| Mobile `360 × 800` | EN, HI, MR (Login + Home) | Zero horizontal overflow | **PASS** |

## 3. Financial, ML & Gemini Verification
- **Financial Determinism:** `50 × 10.33 L × ₹41.17 = ₹21,264.50` reconciled to the paisa; concurrent 2-thread payout write-skew blocked cleanly (`['OK', 'ValidationError']`, `36.8 ms`). Gemini & ML never alter accounting collections.
- **ML Pipeline:** 28-day forecast completed in `513.0 ms` (`MODERATE` confidence); sparse history returns `INSUFFICIENT_DATA`; `LOW`-confidence/baseline-losing models never auto-activate; `csv_path` traversal blocked.
- **Gemini & Offline Fallback:** `GEMINI_ENABLED=false` deterministically forces offline FAQ mode; sequential fallback (`primary -> secondary -> tertiary -> offline`), bounded exponential backoff, non-eligible `400/401/403/404`/policy stops, and PII sanitization verified in `pytest`.
