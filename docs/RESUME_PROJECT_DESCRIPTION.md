# DairyMitra — Resume Project Description (Evidence-Backed & ATS-Friendly)

> **Attribution Note:** DairyMitra was originally authored by Sakshi Pawar; the bullets below accurately describe engineering, QA remediation, hardening, and feature enhancements performed on the existing Python/Streamlit/MongoDB codebase without claiming sole original ownership or unverified production adoption.

---

## Project Title (Resume Header)
**DairyMitra – Smart Dairy Cooperative Operations & Analytics Platform**  
*Tech Stack:* Python 3.11 · Streamlit · MongoDB (PyMongo) · Scikit-learn · SHAP · Plotly · Google Gemini API (`google-genai`) · Pytest · Playwright

## Short Project Summary (2–3 Lines)
A role-protected dairy cooperative management and decision-support web application built with Python, Streamlit, and MongoDB that unifies farmer management, shift-wise milk collection, fat/SNF pricing, feed inventory, member payouts, cash/bank ledgers, time-aware ML forecasting with SHAP explainability, anomaly detection, and a multilingual (English/Hindi/Marathi) FAQ & Gemini AI assistant.

---

## ATS-Friendly Resume Bullets (Strictly Evidence-Backed)

- **Financial & Database Integrity:** Engineered MongoDB replica-set (`rs0`) multi-document transaction support with standalone compensating rollback, partial unique idempotency indexes, and Decimal-precision reconciliation across milk collection, milk sales, feed purchases/sales, and concurrent farmer payouts (eliminating partial-write orphans and payout write-skew).
- **Authentication & Role-Based Access Control (RBAC):** Hardened `bcrypt` authentication, HMAC-SHA256 server-side sessions, 5-role default-deny RBAC (`ADMIN`, `MANAGER`, `ACCOUNTANT`, `OPERATOR_STAFF`, `VIEWER`; 45 permissions), account lockout, audit logging, and self-service/admin password & account-unlock workflows.
- **Explainable ML & Anomaly Detection:** Validated and safeguarded a chronological `TimeSeriesSplit` forecasting pipeline (`Ridge`, `RandomForest`, `GradientBoosting` vs. `NaiveLastValue`/`MovingAvg7` baselines) with SHAP global/local attributions, minimum observed-history & missing-data gates, near-zero MAPE guards, and weekday-conditioned Modified Z-Score + `IsolationForest` anomaly detection.
- **Multilingual AI Assistant & Offline Resilience:** Built a strictly sequential Google Gemini fallback provider (`gemini-3.5-flash-lite` → `gemini-3.6-flash` → `gemini-3.8-flash` → offline TF-IDF curated FAQ) with bounded exponential backoff, non-retryable error stops (`400`/`401`/`403`/`404`/policy), PII payload sanitization, prompt-injection isolation, and deterministic offline toggling (`GEMINI_ENABLED=false`).
- **Multilingual UX & Full-Stack QA Automation:** Implemented a 1-tap English/Hindi/Marathi switcher, migrated 55 deprecated Streamlit layout calls to `width="stretch"`, built an isolated deterministic demo dataset (`10` farmers × `10` collections = `100` records), and verified **115/115** `pytest` tests, **13/13** real-MongoDB `rs0`/standalone integration checks, isolated `--auth` least-privilege access, **17/17** 3-viewport (`1366×1150`, `768×1024`, `360×800`) Playwright E2E checks, and `bandit`/`pip-audit`/`ruff` security scans.
