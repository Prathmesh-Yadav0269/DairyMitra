# DairyMitra — Phase 1 Revision Summary & Master Index (Rev 2.1)

- **Owner and sole author:** Prathmesh Yadav
- **Phase 1 Status:** **CLOSED — OWNER APPROVED (Rev 2.1, 2026-12-18).** Official approval record: [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md).
- **Architecture Approval:** **COMPLETE** · **New Development Prompts Consumed:** **0 / 18** (`15 planned + 3 contingency`) · **Production / Deployment Readiness:** **NOT APPROVED** (gated by `G-B`, `G-C`, `G-C-HW`, and `G-D`).
- **Evidence labels:** **VERIFIED** (directly observed in repo, GitHub, pytest, or official documentation retrieved 2026-12-18) · **APPROVED** (recorded owner decisions `D1–D7`, `DR-01`, `DR-08`, `DR-09`, `DR-22`, `DR-27`, `DR-29`, `DR-30`, and Rev 2.1 baseline) · **ESTIMATE** (unverified capacity/workload projection pending pilot telemetry) · **SUPERSEDED** (legacy Python/Streamlit/MongoDB technical decisions) · **OPEN** (unresolved business, legal, or hardware prerequisite).

---

## 1. Executive Summary

This corrected Phase 1 Revision (`Rev 2.1`) establishes an internally consistent, zero-cost architecture on the owner's non-negotiable fixed stack while preserving Phase 0 business/legal research, approved product decisions (`D1–D7`), canonical 3-role RBAC (`DR-22`), tenant-ready `society_id` isolation (`DR-01`, `DR-09`), conservative blocker gates (`DR-29`, `G-B`, `G-C`, `G-D`), and the **18-prompt ceiling**.

**Non-Negotiable Fixed Technology Stack (`DR-30`, Verified Versions Retrieved 2026-12-18):**

| Layer | Owner Mandate | Verified Target Selection |
|---|---|---|
| Frontend | React + TypeScript | **React 19 (`v19.3.1`)** + TypeScript + **Vite 8 (`v8.4.x`)** + React Router + TanStack Query + React Hook Form + Zod + `react-i18next` + Tailwind CSS |
| Backend | Node.js + TypeScript | **Node.js 24/26 LTS** + TypeScript + **Fastify v5** (`@fastify/static`, `cookie`, `cors`, `helmet`, `rate-limit`, `multipart`) + Zod + Pino + `decimal.js` |
| ORM | Prisma | **Prisma 7** (`@prisma/adapter-pg` + `pg` + Prisma Migrate) |
| Database | Exactly ONE PostgreSQL DB | Single **PostgreSQL 17–19** database (no MongoDB, no second DB, no Redis) |
| File / Document Storage | Inside the same PostgreSQL DB | Separated `document_blobs` (`BYTEA` + TOAST `STORAGE EXTENDED`) + `documents` metadata table (zero external object storage) |
| Budget | **₹0 permanently** | **Zero paid services anywhere.** Production target: **Self-hosted single-node local deployment on already-owned hardware** (`Fastify static + Caddy tls internal + local PostgreSQL` + daily encrypted `pg_dump` to local + existing removable USB) gated by **`G-C-HW`** |

**Fresh Development-Prompt Allocation (`Concern A`):**
- Previous Python prompts (`PR #9`, `PR #11`) count as **0** against the new React/TypeScript cycle.
- Phase 1 planning consumes **0** prompts.
- Fresh allocation across 5 releases / 13 milestones: **15 Planned + 3 Contingency = 18 / 18 Prompts**.

**Capacity, Workload & ₹0 Production Summary (`Concerns B–E`):**
- **Capacity & Provisional Quotas (`DR-31`, ESTIMATE):** 1-society relational + 30% MVCC/index bloat ≈ **~468 MB/yr** (~2.29 GiB/5 yr). Because a 1 GiB file quota inside a 2 GiB DB leaves insufficient WAL/temp/bloat headroom, provisional raw file caps are **≤ 256 MiB** on constrained 2 GiB test DBs and **≤ 1,024 MiB (1 GiB)** on ≥ 50 GiB local hardware (assuming **0% compression** on binary files + **5–8% TOAST overhead**).
- **Monthly Usage (ESTIMATE):** **Low** (~52,000 SQL/mo), **Expected** (~145,000 SQL/mo), **High** (~238,000 SQL/mo). Local PostgreSQL has **zero operation caps**, whereas metered free cloud plans (e.g., Prisma Postgres Free 200k SQL/mo hard cap) fail under High single-society load.
- **Zero-Cost Hosting (`DR-32`) & Backup/Restore:** Self-hosted single-node local PC (`Fastify static + Caddy tls internal + local PG`) with daily encrypted `pg_dump` (`age`/`gpg` + `.sha256` + `pg_restore --list` integrity check) + offline USB copy + monthly **ephemeral isolated restore-test drill**. Blocked until `G-C-HW` verifies already-owned PC, ≥ 50 GiB disk, UPS/inverter, ≥ 64 GiB USB, supported OS, and `DR-08` host custody.

---

## 2. Master Document Index

| Document | Status | Purpose |
|---|---|---|
| [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md) | **APPROVED (2026-12-18)** | Formal Phase 1 closure & owner approval record (`Rev 2.1`) |
| [PHASE_1_REVISION_SUMMARY.md](PHASE_1_REVISION_SUMMARY.md) | **APPROVED (Rev 2.1)** | Executive summary, Part 1 sync report, superseded decisions, disposition matrix, consolidated risks |
| [PRODUCT_REQUIREMENTS.md](PRODUCT_REQUIREMENTS.md) | **APPROVED (Rev 2.1)** | Preserved D1–D7, goals/non-goals, personas, FRs (incl. `FR-DOC-01`), NFRs |
| [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) | **APPROVED (Rev 2.1)** | TypeScript monorepo, verified versions, Fastify API, security & ops, `DEF-01`..`DEF-10` |
| [POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md](POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md) | **APPROVED (Rev 2.1)** | 24-table relational schema, `NUMERIC`, ACID/locks, triggers, capacity model (`DR-31` provisional), daily backup & monthly ephemeral restore drill |
| [HOSTING_AND_ZERO_BUDGET_FEASIBILITY.md](HOSTING_AND_ZERO_BUDGET_FEASIBILITY.md) | **APPROVED (Rev 2.1)** | Low/Expected/High SQL workload math, single recommended ₹0 local-host architecture (`DR-32`), `G-C-HW` prerequisites |
| [BUSINESS_RULES.md](BUSINESS_RULES.md) | **APPROVED (Rev 2.1)** | Preserved cooperative rules, RBAC matrix, recalculation, reporting (`DR-02`/`DR-03`/`DR-05` OPEN) |
| [UX_WORKFLOWS.md](UX_WORKFLOWS.md) | **APPROVED (Rev 2.1)** | 16 screens (`S01–S16`), role workflows, React SPA idempotency UX, Marathi-first localization & accessibility |
| [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) | **APPROVED (Rev 2.1)** | 5-release / 13-milestone plan, full specs, fresh 18-prompt allocation (15 + 3 contingency; `0/18` consumed) |
| [DECISION_REGISTER.md](DECISION_REGISTER.md) | **APPROVED (Rev 2.1)** | `DR-01`..`DR-32` (`DR-30` fixed stack/₹0, `DR-31` provisional quotas, `DR-32` local host custody) |
| [GITHUB_ENGINEERING_WORKFLOW.md](GITHUB_ENGINEERING_WORKFLOW.md) | **APPROVED (Rev 2.1)** | Controlled GitHub flow, PR evidence, TypeScript/Prisma/Playwright/PostgreSQL CI gates & restore safeguards |
| [PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md](PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md) | **Historical (Rev 1) + Notice** | Original DR-29 milestone-gate reclassification record (preserved intact) |
| [R1_M1_BASELINE_REPORT.md](R1_M1_BASELINE_REPORT.md) | **Historical (Rev 1 Evidence)** | Verified defect reproduction (`DEF-01`..`DEF-10`) on legacy Python/MongoDB 8.2.3 (preserved intact) |
| [PHASE_1_APPROVAL_CHECKLIST.md](PHASE_1_APPROVAL_CHECKLIST.md) | **SIGNED (2026-12-18)** | Historical Rev 1 record + signed Rev 2.1 owner approval checklist |

---

## 3. Part 1 Synchronization Report (VERIFIED)

- **Git / GitHub (`origin` = `https://github.com/Prathmesh-Yadav0269/DairyMitra.git`):** `main` at `bb3e92b349fe0a1b9d7e1699d7ed0481ec292551` (`bb3e92b`), synced with `origin/main`. **9 PRs merged, 0 open** (`PR #1–#7`, `PR #9` merge `86145db` closing Issue `#8`, `PR #11` merge `bb3e92b` closing Issue `#10`), **2 issues closed, 0 open**.
- **Legacy Test Evidence (`main` `bb3e92b`):** `pytest -m "not integration"` = **125 passed** (unit + `FakeDatabase`); `pytest -m integration` = **8 passed** (real local MongoDB 8.2.3 standalone `setName: None`); **133/133 passed** total.
- **Remaining Legacy Gaps (`main` `bb3e92b`):** Non-monetary quantities/FAT/SNF still `float(...)` in 5 services; `0` `society_id` occurrences; `0` transaction calls (standalone MongoDB); hardcoded `limit=1000..20000` in 7 services (`DEF-05`); legacy 5-role RBAC active (`DR-22` unimplemented); `resolve_applicable_rate` ignores date (`DEF-08`); missing `entry_revisions` / `ledger_entries` / `milk_collections` idempotency (`DEF-01`, `DEF-03`, `DEF-04`, `DEF-06`); `DR-27` audit artifacts absent from repo.

---

## 4. Superseded Technical Decisions Register

| Item / ID | Original Rev 1 Technical Decision | Rev 2.1 Superseding Decision (Fixed Stack + ₹0) | Preserved Non-Technical Core |
|---|---|---|---|
| Stack (`SYSTEM_ARCHITECTURE`, `PRODUCT_REQUIREMENTS`) | Python 3.11 + Streamlit 1.53 + PyMongo 4.17 + MongoDB 8.2.3 | **SUPERSEDED (`DR-30`):** React 19 + TypeScript, Node.js 24/26 LTS + Fastify v5 + TypeScript, Prisma 7, ONE PostgreSQL 17–19 DB | Product workflows (`D1–D7`), service-layer authz, zero UI-to-DB bypass |
| `DR-10` Money persistence | MongoDB `Decimal128` + Python `Decimal` | **SUPERSEDED (`DR-30`):** PostgreSQL `NUMERIC(p,s)` + `decimal.js` + JSON decimal strings | Exact decimal arithmetic invariant, zero floats, `DR-03` commercial rounding stays **OPEN (`G-B`)** |
| `DR-11` Transactions | MongoDB replica set (`with_transaction`) | **SUPERSEDED (`DR-30`):** PostgreSQL native ACID (`prisma.$transaction`) + `SELECT ... FOR UPDATE` + `version` | Atomic multi-record writes, idempotency keys, conditional updates |
| Schema validation (`src/db/schemas.py`) | MongoDB `$jsonSchema` | **SUPERSEDED:** PostgreSQL `NUMERIC`, `NOT NULL`, `CHECK`, composite FKs, exclusion constraints + Zod | Strict DB-level rejection of malformed/non-decimal/negative values |
| UI rerun idempotency | Streamlit `st.session_state` | **SUPERSEDED:** React form state UUIDv4 `Idempotency-Key` header + `idempotency_keys` table | Same logical submit yields 1 record across retries/double-clicks |
| File / ML disk storage | Local `models_store/` disk | **SUPERSEDED:** All app files inside PostgreSQL (`document_blobs` `BYTEA`); R4 lightweight TS advisories (`DR-18`) | Zero unapproved local disk state; advisory-only intelligence |
| Hosting (`DR-07`) | Streamlit Cloud + Atlas Free / paid replica set | **SUPERSEDED (`DR-30`, `DR-32`):** Self-hosted local PC (`Fastify static + Caddy tls internal + local PG`) on already-owned hardware (zero paid services) | `G-C` (`DR-07`, `DR-12`, `DR-28`) + `G-C-HW` block real data until verified |

---

## 5. Existing Implementation Disposition Matrix

Previous Python code is **legacy reference material only** (untouched during planning; isolated/archived in R1 PRs after Rev 2.1 approval).

| Existing Module / Artifact | Classification | Rationale & Rev 2.1 Mapping |
|---|---|---|
| `research/phase-0/*`, `docs/phase-1/R1_M1_BASELINE_REPORT.md` | **Reuse directly** | Validated industry/workflow/legal desk research and verified `DEF-01`..`DEF-10` evidence. |
| `src/domain/money.py` (PR #9), `tests/test_money_domain.py` | **Reuse business logic / rewrite TS** | Port 34-digit precision, float/`NaN`/`Infinity`/inexact-division traps, and `DR-03` neutrality to `packages/shared/src/money.ts` (`decimal.js`) + Vitest. |
| `src/db/schemas.py`, `test_money_*integration.py` (PR #11) | **Redesign** | Replace `$jsonSchema`/`Decimal128` with PostgreSQL `NUMERIC` + `CHECK` + triggers + real-PostgreSQL tests extending exact decimals to quantities & FAT/SNF. |
| `src/core/validators.py`, `exceptions.py`, `i18n.py` | **Reuse business logic / rewrite TS** | Port bounds/sanitization to Zod & `AppError`; extract EN/HI/MR strings to JSON for `react-i18next` (`DR-26` review stays mandatory). |
| `src/security/*`, `auth_service.py`, `user_service.py`, `audit_service.py` | **Redesign** | Canonical 3 roles (`DR-22`), `operator_assignments`, `crypto.scrypt` + HMAC cookie/CSRF sessions, immediate revocation, step-up auth, append-only triggers. |
| Operational services (`farmer`, `milk_*`, `inventory`, `feed_*`, `payment`, `finance`, `report`) | **Redesign** | Rewrite in TS + Prisma with `society_id`, ACID + `FOR UPDATE`, `farmer_ledger_entries`, `entry_revisions`, effective-dated rates, zero `limit=` truncation. |
| `analytics_service.py` | **Redesign** | Rewrite in `R4-M1` using SQL `GROUP BY` aggregations over ledger/active rows. |
| `forecasting`, `model_registry`, `simulation`, `ai_decision` | **Requires further verification** | Frozen until `R4-M2` (`DR-18`); recommended lightweight TS advisories without Python ML dependencies or money write-back. |
| `app.py`, `src/ui/*`, `src/db/connection.py`, `indexes.py`, `repositories/*`, `tests/fakes.py`, `requirements.txt` | **Retire** | Superseded by React/Vite, Fastify, Prisma, PostgreSQL, and real-PG Vitest tests (retired only in approved R1 PRs). |
| 20 `tests/test_*.py` suites | **Reuse business logic / rewrite TS** | Port functional/RBAC/e2e/i18n scenarios to Vitest + real PostgreSQL + Playwright. |

---

## 6. Consolidated Risk & Blocker Registers

### 6.1 Technical & Storage Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| TR-01 | `DR-03` commercial rounding mismatch causes 1-paisa drift | High | High | Keep `decimal.js` 34-digit precision + trap inexact ops; gate `RoundingPolicy` behind `G-B` | Prathmesh |
| TR-02 | Accidental JS `number` coercion on money/rates | Medium | High | JSON decimal strings + `NUMERIC` + ESLint gate banning Prisma `Float`/`parseFloat` on money | Prathmesh |
| TR-03 | `btree_gist` unavailable on target PG instance | Low | Medium | Verify in `R1-M2`; fallback = `Serializable` transaction + `pg_advisory_xact_lock` | Prathmesh |
| TR-04 | Unbounded `BYTEA` blobs exhaust disk or slow `pg_dump` | Medium | High | Separate `document_blobs`; provisional quota (`DR-31`: `≤256 MiB` test / `≤1 GiB` local); telemetry check in `R5-M1` | Prathmesh |

### 6.2 Zero-Budget Local Hosting, Hardware & Backup Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| HR-01 | Host PC lacks RAM, 50 GiB disk, UPS, or 64 GiB USB | Medium | Critical | Hard gate **`G-C-HW`** blocks real-data deployment until existing equipment verified at ₹0 | Prathmesh + Society |
| HR-02 | Sudden power outage interrupts shift or corrupts unbacked OS cache | High (rural) | High | Existing UPS/inverter required (`G-C-HW`); PostgreSQL WAL protects committed rows; clean shutdown SOP | Society + Prathmesh |
| HR-03 | Host PC offline or CGNAT blocks remote access | High | Medium | LAN-first counter works offline; remote WAN deferred unless existing static IP/no-cost connectivity available | Prathmesh |
| HR-04 | Primary disk/hardware fails and backup was not copied off-device or never restore-tested | Medium | Critical | Daily encrypted `pg_dump` + `.sha256` + `pg_restore --list` verify + Secretary Dashboard red alert + weekly USB off-device copy + monthly ephemeral `pg_restore` drill | Prathmesh + Secretary |
| HR-05 | Encryption key lost or stored beside backup USB | Low | Critical | Separate custody: owner password vault + sealed paper sheet with society secretary | Prathmesh + Secretary |

### 6.3 Security, Privacy & Migration Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| SR-01 | Cross-society data leak via missing `society_id` | Medium | Critical | 4-layer isolation: server session `society_id`, Prisma extension, composite FKs, optional RLS, negative CI tests | Prathmesh |
| SR-02 | Real farmer PII entered before DPDP `DR-12` legal clearance | Medium | Critical | Hard gate **G-C (`DR-12`)**: synthetic data ONLY until processor contract, `DR-28` retention, and `G-C-HW` signed | Prathmesh + Lawyer |
| SR-03 | Malicious upload (`SVG` XSS, polyglot) in `document_blobs` | Medium | High | Magic-byte allowlist (`pdf/jpg/png/webp/csv` only), image re-encoding, `Content-Disposition: attachment` + `nosniff` + `sandbox` CSP | Prathmesh |
| SR-04 | `OPERATOR` views farmer balances (`DR-02`) or `AUDITOR` views unmasked PII | Low | Medium | Default deny: withhold `farmer_balance:read` until `DR-02` decided; masked `AUDITOR` views until PII scope approved | Prathmesh |
| MR-01 | Legacy Python `money.py` edge case missed in TS port or unverified external data exists (`DR-27`) | Low | Medium | Port all 47 unit tests to Vitest; confirm zero real data exists in [checklist §C](PHASE_1_APPROVAL_CHECKLIST.md#c-approved-architecture--baseline-commitments) | Prathmesh |

### 6.4 Remaining Blockers & Gate Summary

- **Gate `G-A (Rev 2)`:** **COMPLETE (2026-12-18)** — Rev 2.1 architecture & provisional `DR-31` quotas approved by Prathmesh Yadav ([PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md)). `0/18` new development prompts consumed.
- **Pre-`R2-M1` / `R3-M2` (`G-B` — NOT WAIVED):** Real society rate chart, bye-laws, slip/books, `DR-03` rounding, `DR-04`, `DR-05`, `DR-14`, `DR-24`, `DR-23`, `DR-25`; `DR-02` & `DR-13` before `R2-M2`.
- **Pre-Real Data (`G-C` + `G-C-HW` — NOT WAIVED):** `DR-07`/`DR-32` local host custody (`DR-08`), verified existing hardware (`G-C-HW`), passed monthly ephemeral `pg_restore` drill, pilot telemetry verification, `DR-12` DPDP legal contract, `DR-28` retention, `AUDITOR` PII scope. Deployment / production readiness is **NOT approved**.
- **Pre-Release (`G-D` — NOT WAIVED):** `DR-06` Maharashtra cooperative legal formats, `DR-15` CA tax/GST confirmation, `DR-26` Marathi/Hindi user review.
