# 06 — Technical Stack Feasibility

- Project: DairyMitra · Owner and sole author: Prathmesh
- Scope: evaluate the **current** stack (Python 3.11, Streamlit, MongoDB 8.2.3) before proposing any change.
- Method: read-only static inspection of `E:\dairymitra` (commit `8bb57d6`, working tree clean) plus official MongoDB documentation (S7, S9, S10, S11). **No code, tests or database were run or modified**, so no feature below is claimed as working.

> [!IMPORTANT]
> Conclusion first (R): the evidence found does **not** justify migrating off Python, Streamlit or MongoDB. It does show **design gaps** (tenancy, transactions, money storage, history by date, backup) that exist in the code regardless of stack. Re-evaluate the stack only after the Phase 1 decisions on scope and scale.

## 1. Baseline facts from static inspection (A for what the code contains, not for runtime behaviour)

| # | Observation | How found |
|---|---|---|
| T1 | Layered design: Streamlit UI calls services. Services call repositories. Repositories call MongoDB. Services enforce auth, RBAC and audit. | `docs/ARCHITECTURE.md`, file layout. Enforcement not tested here. |
| T2 | 16 collections, including `users`, `sessions`, `audit_logs`, `farmers`, `milk_collections`, `farmer_payments`, `financial_transactions`, `ml_models`. | `docs/DEPLOYMENT_AND_OPERATIONS.md` |
| T3 | **No tenant or society identifier** in any source file. A search for `society_id` or `tenant` across `src` found 0 matches. | grep |
| T4 | **No MongoDB sessions or transactions** are used. Search for `start_session` or `with_transaction` found 0 matches. | grep |
| T5 | **No `Decimal128` usage** (0 matches). `float(` appears 246 times in `src`. Calculations convert stored values with `Decimal(str(x))`, but stored amounts and rates, and returned balances, are floats (for example rate-config `base_rate`, collection `fat_percent`, `net_payable_balance`). | grep, `milk_rate_service.py`, `farmer_payment_service.py` |
| T6 | Rounding is `ROUND_HALF_UP` to 2 decimals. | `milk_rate_service.py` line 26–31 |
| T7 | Rate lookup takes **no date**. It uses the single active rule per milk type. A manual rate can override it. | `milk_rate_service.py` lines 301–329 |
| T8 | Farmer balance is derived on demand from collections, feed sales and payments. No stored running ledger. | `farmer_payment_service.py` |
| T9 | 22 `unique=True` index definitions, for example `uq_feed_sales_ref`, `uq_farmer_payments_ref`, `uq_finance_tx_ref`. | `src/db/indexes.py` |
| T10 | Authentication: bcrypt hashing, lockout (5 failures, 15 minutes), a session token hashed with an HMAC secret and stored server-side (480-minute TTL), five roles. | `docs/DEPLOYMENT_AND_OPERATIONS.md`, `src/security/*` (config only, behaviour not tested here) |
| T11 | Tests: 20 test files, run against an **in-memory fake** of MongoDB (`tests/fakes.py`). | file listing, `fakes.py` header |
| T12 | The local MongoDB data directory `.mongodb_data/` sits **inside the project folder** (gitignored). `backups/` and `dump/` are gitignored. **No backup script** was found in the listing. | file listing, `.gitignore` |
| T13 | The repo has a `.env` file with real settings (gitignored). Its contents were **not read or recorded**. `.env.example` was read with values masked. | |
| T14 | Heavy dependencies: scikit-learn, shap, numpy, pandas, plotly. | `requirements.txt` |
| T15 | **Documentation inconsistency:** `ARCHITECTURE.md` says "Phases 1–4", `DEPLOYMENT_AND_OPERATIONS.md` says "Phases 1–5 Complete". | docs |
| T16 | **Attribution inconsistency:** `docs/ARCHITECTURE.md` line 3 reads "Writers: Sakshi and Prathmesh". The only git author is Prathmesh. Phase 0 rules forbid changing attribution, so it was **left untouched** and is flagged for Prathmesh's decision. | `docs/ARCHITECTURE.md`, `git log` |

## 2. Evaluation by topic

### 2.1 Scalability for multiple societies

- A single MongoDB can serve many small tenants. The question is design, not engine capacity (C). The real sizing numbers (entries per society per day) are unknown (V). A rough check: a society with 200 farmers and two sessions makes about 400 collection records a day, about 146,000 a year. Even 1,000 societies would be about 146 million rows a year, which is a large but manageable MongoDB size if indexed on tenant and date (R, arithmetic only, not a benchmark).
- Today the code has **no tenant concept (T3)**. Adding one touches every collection, index, query and audit record. It is far cheaper to decide before more modules are built.

### 2.2 Multi-tenant isolation options (R; MongoDB publishes guidance, S11)

| Option | Isolation | Cost and ops | Fit |
|---|---|---|---|
| Shared collections with `society_id` on every document and in every index and query | Logical only. A missed filter leaks data. | Cheapest. Easy cross-tenant reporting for the operator. | Many small societies. Needs a mandatory repository-level tenant filter and tests. |
| Database per society | Stronger. Easy per-society backup, export, erase. | Many databases, connection and index management. | Tens to low hundreds of societies, or high isolation needs. |
| Separate deployment per society | Strongest. | Highest cost. | A few large customers. |

Decision belongs to Prathmesh in Phase 1, with the DPDP processor question (doc 05) in view.

### 2.3 Authentication and RBAC

- A reasonable base exists (T10). Review items for Phase 1 (R): password-reset flow, MFA for ADMIN, session fixation and logout behaviour in Streamlit, rate limiting by IP as well as by account, per-society role scoping, maker–checker for payments and rate changes, and segregation of duties (doc 02 §13).
- Streamlit runs the script per user session, and anyone who can reach the server reaches the login page. Production should sit behind HTTPS and ideally an IP, VPN or reverse-proxy restriction (C).

### 2.4 Transaction safety and concurrency

- MongoDB supports multi-document ACID transactions on **replica sets and sharded clusters** (A, S7). A standalone `mongod` does not support them (C, standard MongoDB behaviour, not read on the fetched page). The local data directory suggests a standalone deployment (T12, inference).
- No transactions are used (T4). Operations that touch several documents, such as a feed sale that reduces stock and creates a finance record and a farmer deduction, can end half-done after a crash. Single-document atomic updates (`$inc`, `findOneAndUpdate`) help, and the docs claim they are used for stock, but cross-collection atomicity is absent (R, verify per operation).
- Idempotency: unique reference indexes (T9) help prevent duplicates on retry. Streamlit reruns the script on each interaction, so double-click and rerun duplicates are a realistic risk. Duplicate detection for collection entries was not confirmed (doc 02 §3).

### 2.5 Financial precision and reconciliation

- MongoDB documents a `Decimal128` type for monetary values (A, S9). The code computes in `Decimal` but stores `float` (T5). Float storage makes database-side sums (aggregation pipelines) inexact, and makes exact penny reconciliation harder. Safer options (R, choose in Phase 1): `Decimal128`; or integers in paise; or strings plus Python-side sums.
- Stored derived balances versus on-demand derivation (T8): on-demand is correct and simple, but period close, audit snapshots and performance (O(farmers × transactions)) need explicit design, such as immutable monthly statements.
- Add automated reconciliation checks (doc 03 §10).

### 2.6 Audit logging

- An audit collection exists (T2). MongoDB does not make it immutable by default. Options (R): application-level append-only with hash chaining, restricted DB user (insert-only) for the app's audit writes, and periodic export to external storage. Also record the **before and after values** for corrections.

### 2.7 Backup and restore

- Methods are documented (A, S10): the self-managed `mongodump`/file-system snapshots, and Atlas or Cloud Manager snapshots with point-in-time restore.
- Atlas **Free** backups are only a private-preview feature (A, S6), so a free Atlas tier is not a backup plan.
- No backup or restore procedure or test was found in the repo (T12). **An untested backup is not a backup**: Phase 1 should require a documented restore drill (R).

### 2.8 Performance and query design

- Indexes exist (T9). Review for date-range reports, farmer-statement queries, and any tenant prefix (R). Check for unbounded `find()` without pagination and Python-side aggregation over large result sets (not checked).
- Streamlit reruns the script per interaction. Caching the Mongo client (one per process) and query results needs checking (not verified).

### 2.9 Testing strategy

- Existing: 20 test files on a fake DB (T11). **They were not run in this phase**, so their pass state is unknown.
- Gaps (R): a fake cannot prove unique-index, transaction, aggregation or concurrency behaviour. Add a small integration suite against a real MongoDB replica set (for example a disposable local instance). Add property tests for money arithmetic, golden-file tests for rate charts and statements using the society's real sample data (anonymised), and UI smoke tests (Streamlit has a testing API, C).

### 2.10 Deployment feasibility

See doc 08. Short version: the app needs a reachable MongoDB, secrets, HTTPS and backups. Streamlit Community Cloud is a prototype venue only (doc 08).

### 2.11 Security and monitoring

- Items to review (R): secret handling (env or secrets manager only), MongoDB authentication and TLS, dependency scanning (pinned versions help), input validation on bulk imports, error pages that do not leak, log redaction of personal data, uptime monitoring, error alerting, failed-login and anomaly reports.

## 3. Is Streamlit the right UI layer? (honest assessment)

| Strengths (C) | Weaknesses for this use (C/R) |
|---|---|
| Fast to build Python-only dashboards and forms. Good for reports and manager views. | Full-script rerun model makes high-speed keyboard data entry, instant search-as-you-type and multi-row editable grids clumsy. |
| One language for UI, services and analytics. | No native offline mode. A browser tab on a flaky link can lose in-flight work. |
| Good i18n via your own catalogue. | Limited control over mobile layouts and printing of slips and receipts. |
| | Per-user session state lives in server memory, so scaling means sticky sessions. |

Verdict (R): **keep Streamlit for the manager, accountant and reporting surfaces for now.** Treat the collection-counter workflow as the one place where a lighter, faster input surface, or an offline-capable client, may be needed. Decide **after** observing a real operator (doc 07). That is evidence-gathering, not a migration recommendation.

## 4. Decisions needed from Prathmesh (Phase 1)

1. Tenancy model (§2.2) and whether DairyMitra is single-society or multi-society first.
2. Money storage type (§2.5).
3. Transaction approach: replica set plus transactions, or redesign to single-document atomic writes plus compensating entries (§2.4).
4. Rate-by-date model and manual-override rules (T7).
5. Backup and restore target and drill (§2.7).
6. How to resolve the documentation and attribution inconsistencies (T15, T16).

---

## Final validation addendum (2026-12-18)

### A. Required concerns: documented and evidence status
| Concern | Documented in | Status |
|---|---|---|
| No tenant isolation | T3 | **VERIFIED (static):** grep for `society_id\|tenant` across `src` = 0 matches. |
| Money persisted as float | T5 | **VERIFIED (static) for** rate-rule fields (`float(clean_base)`, `float(clean_fat_factor)`, `float(clean_snf_factor)`, `float(clean_min)`) and collection `fat_percent`/`snf_percent` (`float(clean_fat)`), and returned `net_payable_balance`. `Decimal128` = 0 matches. **ASSUMPTION:** that stored collection *amounts* and payment amounts are also float, because those insert statements were not individually read. Confirm in Phase 1. |
| Rate lookup takes no effective date | T7 | **VERIFIED (static):** `resolve_applicable_rate(milk_type, fat_percent, snf_percent, manual_rate)` has no date parameter and calls `find_active_for_milk_type`. A rule stores `effective_from`, but lookup does not filter by it. |
| No transactions for critical financial operations | T4 | **VERIFIED (static):** 0 matches for `start_session\|with_transaction` in `src`. **ASSUMPTION:** which multi-document operations are affected, because individual services were not traced. |
| Tests use fake DB | T11 | **VERIFIED (static):** `tests/fakes.py` is "In-memory MongoDB test double". Tests were not run. |

### B. Platform facts (VERIFIED, official docs)
- Transactions: multi-document ACID on **replica sets and sharded clusters** (S7). That a *standalone* `mongod` cannot do this is not on the page read (ASSUMPTION, widely known; confirm). Local data layout suggests standalone (ASSUMPTION).
- Decimal128 exists for monetary values (S9).
- Multi-tenancy: MongoDB's guidance says the best approach depends on projected scale (tenants and data), security and isolation requirements, and uniformity of data needs; early design choices have lasting effects (S11, re-read). It supports the §2.2 options table as a decision framework, not as a prescription.
- Backup methods exist for self-managed and Atlas (S10). Atlas Free: backups private preview only, MongoDB 8.0, no private endpoints (S6).
- Version note: local MongoDB is stated as 8.2.3; Atlas Free runs 8.0. REQUIRES TESTING before relying on version-specific features.

### C. Concurrency and audit (RECOMMENDATION)
- Concurrency: unique business keys, idempotency tokens on every create, single-document atomic updates for stock, transactions (replica set) for multi-document money moves. Streamlit reruns make duplicate submits likely, so protect against double-clicks.
- Audit: append-only application writes, a restricted DB role, before/after values, reasons, periodic external export. Retention of access logs ≥ 1 year follows DPDP Rule 6 (S19).

### D. Security and privacy essential controls
See doc 05 §11.3 (derived from VERIFIED DPDP Rules 6 and 7). Technical baseline additions: TLS to the database, DB authentication, secrets outside the repo, dependency pinning and scanning, rate-limited login, MFA for admins.

### E. Stack verdict (unchanged, RECOMMENDATION)
The verified evidence shows MongoDB supports what the product needs (transactions on replica sets, Decimal128). The gaps are in how DairyMitra uses them. No migration is justified by evidence gathered.
