# DairyMitra — Development Roadmap (Phase 1 Planning — Rev 2.1)

- **Owner and sole author:** Prathmesh Yadav
- **Phase 1 Status:** **CLOSED — OWNER APPROVED (Rev 2.1, 2026-12-18).** Official approval record: [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md).
- **Architecture Approval:** **COMPLETE** · **New Development Prompts Consumed:** **0 / 18** (`15 planned + 3 contingency`) · **Deployment / Production Readiness:** **NOT APPROVED** (gated by `G-B`, `G-C`, `G-C-HW`, and `G-D`).
- **Fresh Development Cycle (`Concern A`):** Development on the React + Node.js + Fastify + TypeScript + Prisma + PostgreSQL stack **starts from ZERO consumed prompts**. Previous Python/MongoDB prompts (`PR #9`, `PR #11`) are legacy reference history and are **NOT** deducted or carried forward. Planning consumes **0 prompts**.
- **Totals:** **5 releases (`R1–R5`), 13 milestones (`R1-M1`..`R5-M2`).** Prompt ceiling remains fixed at **18 prompts** (**15 planned + 3 contingency = 18**).
- **Phase 0 status:** **DESK RESEARCH COMPLETED — FIELD VALIDATION PENDING** ([CLOSURE](../../research/phase-0/PHASE_0_CLOSURE.md)). **No dates or completion promises.**

---

## 1. Approval Gates (Authoritative)

[PHASE_1_APPROVAL_CHECKLIST §B](PHASE_1_APPROVAL_CHECKLIST.md#b-decisions-and-prerequisites) mirrors this section.

### 1.1 Gate G-A (Rev 2) — Before Prompt 1 Begins

| # | Prerequisite | Status | Recorded Decision / Pending Action |
|---|---|---|---|
| A1 | Owner approves corrected Rev 2.1 Phase 1 blueprint | **DONE (2026-12-18)** | Approved by Prathmesh Yadav ([PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md)); `0/18` new prompts consumed |
| A2 | `DR-01` single vs multi-society | **DECIDED** | Option B: one society initially, tenant-ready `society_id` |
| A3 | `DR-08` operating model | **DECIDED (Clarify at `G-C`)** | Hosted pilot initially; confirm society PC vs owner PC under `DR-32` before real data |
| A4 | `DR-09` tenant isolation | **DECIDED** | Shared single DB + strict `society_id` isolation (auth, Prisma, composite FKs, indexes) |
| A5 | `DR-10` money storage (Rev 2) | **DECIDED (`DR-30`)** | PostgreSQL `NUMERIC(p,s)` + `decimal.js` + JSON strings (supersedes MongoDB `Decimal128`) |
| A6 | `DR-11` transactions (Rev 2) | **DECIDED (`DR-30`)** | PostgreSQL native ACID transactions + `SELECT ... FOR UPDATE` + `version` (supersedes MongoDB replica set) |
| A7 | `DR-22` role model | **DECIDED** | Canonical roles: `SECRETARY`, `OPERATOR`, deny-by-default `AUDITOR` |
| A8 | `DR-27` audit artifacts | **DECIDED** | Absence recorded in `R1_M1_BASELINE_REPORT.md` |
| A9 | `DR-29` Phase 0 blockers | **DECIDED** | Conservative `G-B` and `G-C` gates preserved |
| A10 | `DR-30` fixed stack & ₹0 mandate | **DECIDED** | React+TS, Node+TS, Prisma, 1 PostgreSQL DB (`BYTEA` files), permanent ₹0 budget |
| A11 | `DR-31` provisional file quotas | **APPROVED (PROVISIONAL)** | Capacity-derived provisional quotas (≤ 256 MiB on 2 GiB test DB; ≤ 1 GiB on ≥ 50 GiB local host) — re-verify via `R5-M1` telemetry before production |

### 1.2 Later Gates (Preserved under DR-29 + Hardware Gate `G-C-HW`)

- **G-B (before `R2-M1` / `R3-M2`):** Real Maharashtra society rate chart, bye-laws, slip/books (`DR-03`, `DR-05`), commercial rounding policy, `DR-04`, `DR-14`, `DR-24`, two observed sessions (`DR-13`). Until met: synthetic fixtures only.
- **G-C & `G-C-HW` (before real farmer data / production):**
  - `G-C` legal/backup: `DR-07` & `DR-32` local-host decision, passed monthly ephemeral `pg_restore` drill, `DR-12` DPDP role & processor contract, `DR-28` retention periods, `AUDITOR` PII scope approval, pilot telemetry confirming storage/SQL rates.
  - `G-C-HW` zero-spend hardware prerequisites: ≥ 4 GB RAM PC, ≥ 50 GiB free SSD/HDD, working UPS/inverter, ≥ 64 GiB existing removable USB/HDD, supported OS, `DR-08` host custody confirmation.
- **G-D (release):** `DR-06` Maharashtra cooperative legal formats, `DR-15` CA tax/GST confirmation, `DR-26` Marathi/Hindi user review.

---

## 2. Controlled Engineering Workflow (Unchanged)

Every prompt/issue follows:
`GitHub Issue → branch → implementation → tests → evidence → PR → independent review → owner approval → merge → issue closure`

**No auto-merge.** Financial, authentication, authorization, tenancy, and database changes require explicit owner review and merge by **Prathmesh Yadav** ([GITHUB_ENGINEERING_WORKFLOW.md](GITHUB_ENGINEERING_WORKFLOW.md)).

---

## 3. Release R1 — Foundation, Architecture & Security (Prompts 1–5)

### `R1-M1` — Fixed-Stack Monorepo Bootstrap, CI & Legacy Isolation *(Prompt 1)*
- **Objective:** Initialize reproducible TypeScript monorepo (`apps/web`, `apps/api`, `packages/shared`, `prisma/`) with verified official versions and real-PostgreSQL CI while keeping legacy Python reference untouched.
- **React Frontend Deliverables:** Vite 8 + React 19 (`v19.3.1`) + Tailwind + React Router shell + `/health` status view.
- **Node.js Backend Deliverables:** Node.js 24/26 LTS pin (`.nvmrc`), Fastify v5 app, Zod env config, Pino redacted logger, `/api/v1/health` probe, static CI gates setup.
- **Prisma / PostgreSQL Deliverables:** Prisma 7 (`@prisma/adapter-pg` + `pg`) setup targeting PostgreSQL 17–19 + baseline `societies` migration.
- **Security & Business-Rule Gates:** `G-A (Rev 2)` signed; secrets validated at boot; `gitleaks` + `npm audit` CI; zero Python/MongoDB runtime coupling.
- **Automated Tests:** `npm ci` clean install; `tsc --noEmit`; `eslint`; Fastify `/api/v1/health` integration test against PostgreSQL CI container.
- **Acceptance Criteria:** Clean `npm ci` & CI green on real PostgreSQL; legacy `src/`/`tests/` preserved as read-only reference.
- **Dependencies:** `G-A (Rev 2)`.
- **Prompt Allocation:** **Prompt 1**.
- **Owner Approval Requirements:** Owner approves `R1-M1` PR.

### `R1-M2` — Core Domain, 24-Table Schema, Tenancy, ACID/Locks, Idempotency & In-DB File Boundary *(Prompts 2–3)*
- **Objective:** Build exact decimal math, full single-PostgreSQL schema, 4-layer `society_id` isolation, ACID transaction/lock helpers, idempotency, and `BYTEA` file storage before feature work.
- **React Frontend Deliverables:** Shared `packages/shared` decimal-string formatting/input helper + React `Idempotency-Key` hook + client-side image pre-compression utility (`WebP/JPEG ≤ 1600 px`).
- **Node.js Backend Deliverables:**
  - *Prompt 2:* `packages/shared/src/money.ts` (`decimal.js`, 34-digit precision, rejecting JS `number`/`NaN`/`Infinity`/inexact division), `RoundingPolicy` interface (`DR-03` OPEN), typed `AppError` hierarchy.
  - *Prompt 3:* Tenant-scoped Prisma client extension, `withTransaction` + `SELECT ... FOR UPDATE` helpers, `IdempotencyService`, `DocumentStorageService` (magic-byte allowlist, image re-encoding, transactional quota check, sandboxed download headers).
- **Prisma / PostgreSQL Deliverables:** Full 24-table Prisma schema & SQL migration (`NUMERIC(18,4)/(14,4)/(14,3)/(6,3)`, composite `(society_id, id)` FKs, `CHECK` constraints, `rate_charts` non-overlap constraint, `BEFORE UPDATE OR DELETE` append-only triggers on `farmer_ledger_entries`, `entry_revisions`, `stock_movements`, `audit_logs`, separated `document_blobs` `BYTEA` with `SET STORAGE EXTENDED`).
- **Security & Business-Rule Gates:** `DR-31` provisional quota (`≤ 256 MiB` constrained / `≤ 1 GiB` local host); `DR-03` rounding remains **OPEN**; static ESLint gates banning Prisma `Float`, `parseFloat` on money, `$queryRawUnsafe`, and unscoped `prisma`.
- **Automated Tests:** 47+ unit tests on `money.ts`; real-PostgreSQL integration tests proving `NUMERIC` precision, append-only trigger rejection, composite FK cross-tenant denial, transaction rollback on fault injection, concurrent `Idempotency-Key` replay/conflict, and `BYTEA` SVG-rejection & quota enforcement.
- **Acceptance Criteria:** Cross-society reads/writes fail closed; zero float money; duplicate submit yields 1 row; rollback leaves zero partial writes; invalid files rejected.
- **Dependencies:** `R1-M1`, `DR-31`.
- **Prompt Allocation:** **Prompts 2–3** (`Prompt 2` = money domain + 24-table schema/triggers; `Prompt 3` = tenancy + ACID/locks + idempotency + `BYTEA` storage + real-PG tests).
- **Owner Approval Requirements:** Owner explicit review & merge on both database/financial PRs.

### `R1-M3` — Auth, Sessions, 3-Role RBAC (`DR-22`), i18n & Backup/Restore Scripts *(Prompts 4–5)*
- **Objective:** Implement canonical 3-role security, sessions, step-up auth, EN/HI/MR localization, and daily encrypted `pg_dump` + ephemeral `pg_restore` drill scripts.
- **React Frontend Deliverables:** `S01` Login, `S02` Shell/Dashboard (with backup/disk status banner), `S13` Users & Assignments, `S14` Audit Logs, `react-i18next` (`en`/`hi`/`mr` JSON migrated from legacy `i18n.py`).
- **Node.js Backend Deliverables:** `crypto.scrypt` hashing, `HttpOnly; Secure; SameSite=Lax` cookie + HMAC-SHA256 `sessions` + CSRF synchronizer token, lockout (`5`/`15 min`), immediate session revocation (`FR-AUTH-02`), step-up re-auth (`FR-AUTH-03`), `SECRETARY`/`OPERATOR`/`AUDITOR` RBAC (`DR-22`) + `operator_assignments`, masked `AUDITOR` synthetic views, `SECRETARY` bootstrap CLI, `pg_dump` + `age`/`gpg` + `pg_restore --list` verification & ephemeral restore-drill scripts.
- **Prisma / PostgreSQL Deliverables:** Synthetic dev seed + verification of `users`, `sessions`, `operator_assignments`, `audit_logs` triggers/indexes.
- **Security & Business-Rule Gates:** Default-deny RBAC in services; `OPERATOR` denied `farmer_balance:read` (`DR-02`); `AUDITOR` PII disabled until owner approves scope; secret redaction in Pino & `audit_logs`.
- **Automated Tests:** Service-level RBAC matrix tests for all 3 roles + assignments; CSRF/CORS negative tests; revoked-session & step-up tests; i18n `en`/`hi`/`mr` parity test; executed `pg_dump` → ephemeral `pg_restore` drill on synthetic DB.
- **Acceptance Criteria:** 100% RBAC matrix green; revoked tokens fail immediately; i18n parity green; ephemeral restore drill passes & reconciles.
- **Dependencies:** `R1-M2`.
- **Prompt Allocation:** **Prompts 4–5** (`Prompt 4` = backend auth/sessions/CSRF/RBAC/bootstrap + tests; `Prompt 5` = React auth/admin/i18n UI + backup/ephemeral-restore scripts).
- **Owner Approval Requirements:** Owner explicit security review & merge.

---

## 4. Release R2 — Farmer & Milk Operations (Prompts 6–8)

### `R2-M1` — Farmer Register & Effective-Dated Rate Charts *(Prompt 6)*
- **Objective:** Deliver versioned farmer register (with attachments) and effective-dated rate engine (`LINEAR` / `SLAB` / `GRID_2D`).
- **React Frontend Deliverables:** `S06` Farmer Register + attachment upload/download; `S10` Rate Charts + source chart attachment + preview calculator.
- **Node.js Backend Deliverables:** `FarmerService` (D6 `entry_revisions` on edits, masked `AUDITOR` projection), `RateChartService`, pure `rateEngine.ts` + `rate_snapshot_json`.
- **Prisma / PostgreSQL Deliverables:** Verify `farmers` & `rate_charts` non-overlap constraint (`btree_gist` or `Serializable` + advisory lock).
- **Security & Business-Rule Gates:** **Gate G-B** (`DR-03`, `DR-04`, `DR-14`, `DR-24`) before real society rules; `SECRETARY` only + `FR-AUTH-03` step-up on chart activation.
- **Automated Tests:** Historical effective-date lookups across chart boundaries, overlap rejection, golden-value `rateEngine` tests, RBAC negative tests.
- **Acceptance Criteria:** `FR-FARM-01/02`, `FR-RATE-01..04` pass; rate edits never mutate older entries.
- **Dependencies:** `R1-M3`; **G-B** for real society charts.
- **Prompt Allocation:** **Prompt 6**.
- **Owner Approval Requirements:** Owner review & merge.

### `R2-M2` — Operator Keyboard-First Milk Collection Counter *(Prompt 7)*
- **Objective:** Deliver fast, keyboard-only, idempotent operator milk entry with assignments and flag-for-review.
- **React Frontend Deliverables:** `S03` Milk Entry keyboard-first form (Tab/Enter flow, TanStack Query farmer/chart cache, persistent `Idempotency-Key` across retries/double-clicks, `DR-02` balance/amount guard).
- **Node.js Backend Deliverables:** `MilkCollectionService` (assignment check, backdate window, `rateEngine` snapshot, `MILK_CREDIT` ledger post, `flagForReview`).
- **Prisma / PostgreSQL Deliverables:** Verify `milk_collections` + `farmer_ledger_entries` + `idempotency_keys` single-transaction latency & query count.
- **Security & Business-Rule Gates:** `DR-02` (operator balance/amount visibility), `DR-13` (two session observations), operator cannot edit/cancel (`BR-ROLE-03`).
- **Automated Tests:** Real-PG integration test; Playwright keyboard-only counter flow & rapid double-click idempotency test; `DR-02` negative test.
- **Acceptance Criteria:** `FR-ROLE-02`, `FR-MILK-01..03` pass; double click/retry yields 1 record.
- **Dependencies:** `R2-M1`, `DR-02`, `DR-13`.
- **Prompt Allocation:** **Prompt 7**.
- **Owner Approval Requirements:** Owner review & merge + session observation notes.

### `R2-M3` — Secretary Review, Correction, Cancellation & Milk Sales *(Prompt 8)*
- **Objective:** Implement D5/D6/D7 secretary corrections/cancellations with ledger reversals, stale bills, and independent milk sales.
- **React Frontend Deliverables:** `S05` Entry Review & Correction (diff + ₹ impact confirmation + mandatory reason) + Milk Sales screen.
- **Node.js Backend Deliverables:** `MilkCorrectionService` (recalculation per `BUSINESS_RULES §7`, `DR-25` closed-period adjustment), `MilkSaleService`.
- **Prisma / PostgreSQL Deliverables:** Verify `version` optimistic locking, `entry_revisions` append-only trigger, unique reversal constraint.
- **Security & Business-Rule Gates:** `DR-25`; `SECRETARY` only; `reason` ≥ 5 chars; `OPERATOR`/`AUDITOR` denied (`403`).
- **Automated Tests:** Every case in `BUSINESS_RULES §7` tested on real PostgreSQL; 20-way concurrent double-cancel & correct-vs-cancel tests; `version` conflict test.
- **Acceptance Criteria:** `FR-MILK-04/05`, `FR-AUD-01`, `FR-CALC-01` pass; double cancel produces at most 1 reversal.
- **Dependencies:** `R2-M2`, `DR-25`.
- **Prompt Allocation:** **Prompt 8**.
- **Owner Approval Requirements:** Owner financial review & merge.

---

## 5. Release R3 — Inventory, Payments & Financial Management (Prompts 9–11)

### `R3-M1` — Feed Inventory, Suppliers, Purchases & Feed Sales *(Prompt 9)*
- **Objective:** Implement append-only stock movements, supplier purchases (with invoice `BYTEA`), and cash/credit feed sales.
- **React Frontend Deliverables:** `S04` Feed Issue + `S11` Inventory, Suppliers & Purchases (with invoice upload/download).
- **Node.js Backend Deliverables:** `InventoryService`, `SupplierService`, `FeedPurchaseService`, `FeedSaleService` (credit mode posts `FEED_DEBIT`).
- **Prisma / PostgreSQL Deliverables:** `SELECT ... FOR UPDATE` on `inventory_items` + `stock_movements` immutability trigger + `current_stock >= 0` check.
- **Security & Business-Rule Gates:** `SECRETARY` only for purchases/adjustments/cancellations; `OPERATOR` limited to assigned `FEED` issue; `DR-15` tax fields configurable only.
- **Automated Tests:** 20-way concurrent feed-sale test proving stock never drops below 0; cancel reversal test; invoice `BYTEA` upload test.
- **Acceptance Criteria:** `FR-FEED-01..03` pass; zero negative stock under concurrency.
- **Dependencies:** `R2-M3`.
- **Prompt Allocation:** **Prompt 9**.
- **Owner Approval Requirements:** Owner review & merge.

### `R3-M2` — Farmer Payments, Advances, Deductions & Cashbook *(Prompt 10)*
- **Objective:** Implement atomic ledger-backed payments, advances, deductions, and society cash/bank book (`financial_transactions`).
- **React Frontend Deliverables:** `S07` Farmer Account/Statement + `S08` Payments, Advances & Deductions + Finance Cashbook screen.
- **Node.js Backend Deliverables:** `FarmerPaymentService` (`FOR UPDATE` farmer lock + `SUM(signed_amount)` cap check, configurable `DR-23` waterfall & `DR-05` approval metadata), `FinanceService`.
- **Prisma / PostgreSQL Deliverables:** Verify `farmer_payments` + `farmer_ledger_entries` + `financial_transactions` atomicity & unique source links.
- **Security & Business-Rule Gates:** **Gate G-B** (`DR-05`, `DR-23`); `SECRETARY` only; masked bank accounts; cash threshold flags (`DR-15`).
- **Automated Tests:** 20-way concurrent double-payment (1 succeeds); 20-way concurrent double-cancel (1 reversal); fault-injection rollback test.
- **Acceptance Criteria:** `FR-ACC-01/02`, `FR-PAY-01..03` pass; ledger = payment + cashbook totals.
- **Dependencies:** `R3-M1`, **G-B** (`DR-05`, `DR-23`).
- **Prompt Allocation:** **Prompt 10**.
- **Owner Approval Requirements:** Owner financial review & merge.

### `R3-M3` — Billing Periods, Statements, Reconciliation & Exports *(Prompt 11)*
- **Objective:** Implement periodic billing cycles (`OPEN`/`CLOSED`/`PAID`), stale-bill regeneration, 10,000-record reconciliation, and on-demand exports.
- **React Frontend Deliverables:** `S09` Bills & Periods, `S12` Reports & Exports, `S15` Society Settings (`RoundingPolicy`, cycle, backdate window).
- **Node.js Backend Deliverables:** `BillingService`, `ReportService` (SQL aggregations, zero hidden limits, streaming CSV/PDF labelled "management report", optional bank export if `DR-16`), signed-period archive upload (`document_blobs`).
- **Prisma / PostgreSQL Deliverables:** Verify `bill_periods`/`bills` constraints and index performance on 10,000+ rows.
- **Security & Business-Rule Gates:** `SECRETARY` + step-up auth (`FR-AUTH-03`) for close/reopen; `DR-06` blocks statutory compliance labels; `DR-15` configurable tax only.
- **Automated Tests:** 10,000-record synthetic reconciliation proving ledger = records = bills = exports to the paisa; closed/paid period adjustment test.
- **Acceptance Criteria:** `FR-BILL-01/02`, `FR-RPT-01/02` pass; SQL statement count per report profiled.
- **Dependencies:** `R3-M2`, `DR-15`, `DR-16` (if bank export needed).
- **Prompt Allocation:** **Prompt 11**.
- **Owner Approval Requirements:** Independent reconciliation audit & owner merge.

---

## 6. Release R4 — Data Intelligence, Analytics & AI Review (Prompts 12–13)

### `R4-M1` — SQL-Backed Operational Analytics *(Prompt 12)*
- **Objective:** Deliver ledger-reconciled operational analytics dashboards for `SECRETARY` (and masked `AUDITOR` if permitted).
- **React Frontend Deliverables:** `S16a` Analytics Dashboard (lightweight SVG/chart UI).
- **Node.js Backend Deliverables:** `AnalyticsService` using SQL `GROUP BY` aggregations with zero hidden limits.
- **Prisma / PostgreSQL Deliverables:** Reporting composite indexes if `EXPLAIN ANALYZE` shows sequential scans.
- **Security & Business-Rule Gates:** `OPERATOR` denied (`403`); read-only queries.
- **Automated Tests:** Analytics totals reconcile 100% with ledger & cashbook; `OPERATOR` 403 test.
- **Acceptance Criteria:** Zero reconciliation drift; SQL query profile logged.
- **Dependencies:** `R3-M3`.
- **Prompt Allocation:** **Prompt 12**.
- **Owner Approval Requirements:** Owner review & merge.

### `R4-M2` — Advisory Forecasting / Rule Review (`DR-18`) *(Prompt 13)*
- **Objective:** Execute `DR-18` review and implement owner-approved lightweight TypeScript statistical/rule advisories (zero Python ML dependencies, zero money writes).
- **React Frontend Deliverables:** `S16` Advisory Insights view with explicit non-causation / advisory-only label.
- **Node.js Backend Deliverables:** Lightweight TS statistical trend/alert checks retaining 14-day minimum history gate and `auto_execution_enabled=false`.
- **Prisma / PostgreSQL Deliverables:** Optional `advisory_alerts` table only if `DR-18` retains persisted alerts.
- **Security & Business-Rule Gates:** `DR-18` owner decision; `BR-MONEY-02` (never writes to money tables); `OPERATOR` denied.
- **Automated Tests:** 14-day minimum history gate; `auto_execution_enabled=false`; read-only isolation test.
- **Acceptance Criteria:** `FR-AI-01` passes; zero Python runtime dependencies introduced.
- **Dependencies:** `R4-M1`, `DR-18`.
- **Prompt Allocation:** **Prompt 13**.
- **Owner Approval Requirements:** Owner review & merge.

---

## 7. Release R5 — Integration, QA & Zero-Budget Local Release Prep (Prompts 14–15)

### `R5-M1` — Full QA, Security Audit, Telemetry Benchmark & Localization *(Prompt 14)*
- **Objective:** Execute full E2E, OWASP security review, 14-day `pg_stat_statements` + storage telemetry soak test, WCAG 2.2 AA (`DR-21`), and Marathi/Hindi (`DR-26`) review.
- **React Frontend Deliverables:** Full 16-screen responsiveness/keyboard/contrast/i18n fixes; zero missing `en`/`hi`/`mr` keys.
- **Node.js Backend Deliverables:** `pg_stat_statements` + Fastify/Prisma telemetry script generating measured ops/storage report replacing Phase 1 estimates.
- **Prisma / PostgreSQL Deliverables:** `EXPLAIN ANALYZE` index tuning & `pg_total_relation_size()` baseline measurements.
- **Security & Business-Rule Gates:** `DR-21`, `DR-26`; zero open Critical/High security defects; `npm audit` & `gitleaks` clean.
- **Automated Tests:** Full regression (`vitest` unit + real-PG integration + 20-way concurrency + 16-screen Playwright E2E) + 400 entries/day load benchmark.
- **Acceptance Criteria:** Telemetry report replaces estimates; `NFR-PERF-01` measured; `DR-26` glossary reviewed by native speaker.
- **Dependencies:** `R4-M2`, `DR-21`, `DR-26`.
- **Prompt Allocation:** **Prompt 14**.
- **Owner Approval Requirements:** Owner QA sign-off & merge.

### `R5-M2` — Zero-Budget Local Deployment Packaging, Backup/Restore Drill & Go-Live Gates *(Prompt 15)*
- **Objective:** Package the single-node local deployment (`Fastify static + Caddy tls internal + local PostgreSQL`) on already-owned hardware and complete all `G-C` / `G-C-HW` / `G-D` gates before real data.
- **React Frontend Deliverables:** Production Vite static bundle served via Fastify + Secretary Dashboard (`S02`) backup/integrity/low-disk alert UI.
- **Node.js Backend Deliverables:** Windows (`nssm`/Task Scheduler) & Linux (`systemd`) service scripts, Caddy `Caddyfile` (`tls internal` + LAN CA export instructions), daily encrypted `pg_dump` + `age`/`gpg` + `pg_restore --list` verification + USB copy helper + `backup_status.json` monitor.
- **Prisma / PostgreSQL Deliverables:** Clean production DB initialization (`prisma migrate deploy` + `SECRETARY` bootstrap, zero test data) + monthly ephemeral restore-drill automation script.
- **Security & Business-Rule Gates:** **Gate G-C** (`DR-07`, `DR-12` DPDP processor contract, `DR-28` retention, `AUDITOR` PII confirmation, `DR-32`), **Gate `G-C-HW`** (verified ≥ 4 GB RAM, ≥ 50 GiB free disk, UPS/inverter, ≥ 64 GiB USB, supported OS, `DR-08` host custody), **Gate G-D** (`DR-06`, `DR-15` or written owner deferral), 72-hr DPDP breach SOP.
- **Automated Tests:** Live local-host smoke test + full ephemeral `pg_restore` drill parity verification within 30 days prior to go-live.
- **Acceptance Criteria:** Zero paid dependencies; `G-C`, `G-C-HW`, and `G-D` evidence filed; hardware-failure runbook verified; owner signs go-live.
- **Dependencies:** `R5-M1`, `G-C`, `G-C-HW`, `G-D`.
- **Prompt Allocation:** **Prompt 15**.
- **Owner Approval Requirements:** Owner release sign-off & tagged release.

---

## 8. Fresh 18-Prompt Allocation Table (`Concern A` — Zero Carried Over from Python)

| Prompt # | Milestone / Category | Purpose & Expected Output |
|---|---|---|
| **0 (Planning)** | Phase 1 Rev 2.1 | Architecture & roadmap correction — **0 prompts consumed** |
| **1** | `R1-M1` | Monorepo bootstrap, verified LTS/Vite 8/Fastify 5/Prisma 7/PG 17–19 setup, PostgreSQL CI, legacy isolation |
| **2** | `R1-M2` (Part A) | `packages/shared/money.ts` (`decimal.js` + 47+ tests), `RoundingPolicy` interface, full 24-table Prisma schema & append-only triggers |
| **3** | `R1-M2` (Part B) | Tenant-scoped Prisma extension, ACID `$transaction` + `FOR UPDATE`, `idempotency_keys` + React hook, `BYTEA` file storage/quotas + real-PG tests |
| **4** | `R1-M3` (Part A) | `crypto.scrypt` auth, HMAC cookie/CSRF sessions, lockout, revocation, step-up, 3-role RBAC (`DR-22`), `operator_assignments`, bootstrap CLI & tests |
| **5** | `R1-M3` (Part B) | React auth/admin/audit shell (`S01/S02/S13/S14`), EN/HI/MR `react-i18next` + parity gate, encrypted `pg_dump` + ephemeral `pg_restore` drill scripts |
| **6** | `R2-M1` | Farmer register (`S06`, revisions, attachments) & effective-dated `rate_charts`/`rateEngine` (`S10`) *(G-B gated)* |
| **7** | `R2-M2` | Operator keyboard-first milk collection (`S03`), assignments, persistent `Idempotency-Key`, flag-for-review, Playwright E2E *(DR-02, DR-13)* |
| **8** | `R2-M3` | Secretary review/correct/cancel (`S05`), D6/D7 reversals, stale bills, `DR-25`, milk sales, `BUSINESS_RULES §7` & 20-way concurrency tests |
| **9** | `R3-M1` | Feed inventory, suppliers, purchases (invoice `BYTEA`), `stock_movements`, `FOR UPDATE` stock lock, cash/credit sales (`S04`, `S11`) + concurrency tests |
| **10** | `R3-M2` | Ledger-backed balances, atomic capped payments (`FOR UPDATE` farmer lock), advances, deductions, cashbook (`S07`, `S08`) + 20-way concurrency tests *(G-B)* |
| **11** | `R3-M3` | Billing periods (`OPEN`/`CLOSED`/`PAID`), statements, streaming CSV/PDF exports, settings (`S09`, `S12`, `S15`), 10,000-record reconciliation |
| **12** | `R4-M1` | SQL `GROUP BY` operational analytics (`S16a`), ledger-reconciled, operator-blocked |
| **13** | `R4-M2` | `DR-18` review & lightweight TS statistical/rule advisories (`S16`, 14-day gate, zero Python ML, zero money write-back) |
| **14** | `R5-M1` | Full 16-screen Playwright E2E, OWASP audit, 14-day `pg_stat_statements`/storage telemetry benchmark, WCAG 2.2 AA & Marathi/Hindi audit |
| **15** | `R5-M2` | Zero-budget local-host packaging (Fastify static + Caddy `tls internal` + OS services), automated encrypted daily backup + alerts + monthly ephemeral restore drill, `G-C`/`G-C-HW`/`G-D` |
| **16** | **Contingency 1** | Complex `G-B` society rules (2-D FAT/SNF grid, `DR-24` CLR-to-SNF formula, `DR-23` deduction waterfall) |
| **17** | **Contingency 2** | Concurrency, security, or Playwright E2E defect remediation discovered during `R3`/`R5` |
| **18** | **Contingency 3** | Offline entry queue (`DR-13`) or Windows/Linux host packaging polish (`DR-32` / `G-C-HW`) |
| **TOTAL** | **18 / 18** | **15 Planned + 3 Contingency = 18 Prompts (0 carried over from Python; 0 spent in planning)** |
