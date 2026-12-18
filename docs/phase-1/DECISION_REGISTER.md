# DairyMitra — Decision Register (Phase 1 Planning — Rev 2.1)

- Owner and sole author: Prathmesh Yadav · **Phase 1 Status: CLOSED — OWNER APPROVED (Rev 2.1, 2026-12-18).** Official record: [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md). Architecture approval does **not** waive `G-B`, `G-C`, `G-C-HW`, `G-D`, or any OPEN decision below.
- **Decision summary:** `DR-30` is a binding **Owner Fixed-Stack & Permanent ₹0 Mandate**. Of the original 29 decisions, **8 Rev 1 G-A decisions** (`DR-01, 08, 09, 10, 11, 22, 27, 29`) were recorded; **2 technical decisions (`DR-10`, `DR-11`) are SUPERSEDED by `DR-30`**; `DR-31` is **APPROVED (PROVISIONAL)** pending `R5-M1` telemetry; **21 original decisions + `DR-32` remain OPEN**. No answer for an OPEN item is a fact about any society or law. No field validation or professional confirmation has occurred ([CLOSURE](../../research/phase-0/PHASE_0_CLOSURE.md)).
- Owner of every decision: **Prathmesh Yadav** (final). "Input from" names who must supply evidence.
- Blocks: **ARCH** architecture · **DEV** development start of the affected milestone · **FIN** financial correctness · **REL** release. Phase = roadmap phase where it must be decided ([roadmap](DEVELOPMENT_ROADMAP.md)).

## 1. Register

| ID | Status | Question | Impact | Options | Decision / Proposal | Input from | Needed by | Blocks |
|---|---|---|---|---|---|---|---|---|
| DR-01 | **DECIDED** | Single-society or multi-society? | Schema, auth, hosting, support | A single, no `society_id`; B single deployment, `society_id` everywhere; C full multi-tenant operation | **Owner decision (Option B):** one society initially, tenant-ready architecture using `society_id`. | Prathmesh | G-A | ARCH |
| DR-02 | OPEN | May operators see farmer balances? (also: the amount of the entry just saved) | Privacy, trust, UI | A never; B only the just-saved entry's amount; C full balance | *Proposed conservative default (NOT approved):* `OPERATOR` cannot view farmer financial balances unless explicitly authorized (`farmer_balance:read` withheld). Must be finalized before R2-M2. Note: legacy `OPERATOR_STAFF` currently holds `farmer_payments:read` (static) | Society secretary, Prathmesh | Before R2-M2 | DEV |
| DR-03 | OPEN | Actual rate chart and pricing rules (method, units, rounding, repeat pours, rejection) | Every amount | A linear formula (existing); B 2-D grid; C per-kg price; D union-supplied chart import | **Reclassified under DR-29 to mandatory gate G-B (before R2-M1/R3-M2).** R1 builds configurable `rate_engine` and `rounding_policy` interfaces with synthetic fixtures only; no invented commercial rules or production pricing | Real society documents | G-B (before R2-M1) | FIN, DEV |
| DR-04 | OPEN | Cow/buffalo specific rules | Charts, validation ranges | A separate charts and ranges per type; B one chart | *Proposed:* **A**; no FSSAI constants hardcoded | Society, FSSAI text | R2-M1 | FIN |
| DR-05 | OPEN | Bye-laws, payment practices, approval authority (advances, deductions, large payments) | Approval workflow, limits | A secretary only; B secretary + committee approval record; C configurable | **Reclassified under DR-29 to mandatory gate G-B (before R3-M2).** R1 builds configurable policy schema only | Bye-laws, secretary | G-B (before R3-M2) | FIN |
| DR-06 | OPEN | Maharashtra cooperative legal requirements (registers, electronic books, audit, retention) | Report formats, legal claims | A build to statute after professional advice; B generic reports labelled "management" | *Proposed:* **B now, A later** | Cooperative-law professional / registrar docs | G-D | REL |
| DR-07 | OPEN | Hosting, DB persistence, backup/recovery under **permanent ₹0 budget** | Data loss risk, availability, hardware | Self-hosted single-node local deployment on already-owned hardware (society PC or owner PC) + daily encrypted `pg_dump` + offline USB + monthly ephemeral restore drill *(zero paid services)* | **Reclassified under DR-29 to mandatory gate G-C (+ `G-C-HW`).** Paid services are prohibited (`DR-30`). See [HOSTING_AND_ZERO_BUDGET_FEASIBILITY.md](HOSTING_AND_ZERO_BUDGET_FEASIBILITY.md), [POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md §7](POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md#7-concern-e--daily-encrypted-backup--monthly-restore-strategy-0-zero-external-object-store), and `DR-32`. | Prathmesh + Society | G-C / G-C-HW (before real data) | REL |
| DR-08 | **DECIDED (Clarify host at `G-C`)** | Business model and data role: hosted by Prathmesh or run by society | Legal role, support, hardware custody | A hosted service; B society-run; C both | **Owner decision:** hosted pilot as initial operating model. Under permanent ₹0 budget (`DR-30`), confirm at `G-C` whether the zero-cost host PC sits with Prathmesh or at the society (`DR-32`), plus legal controller/processor terms (`DR-12`). | Prathmesh, professional | G-A / G-C (`DR-32`) | ARCH, REL |
| DR-09 | **DECIDED** | Tenant isolation mechanism | Leak risk | Shared database (`shared collections + society_id`) vs DB per society vs none | **Owner decision (Option B in owner approval):** shared database with strict tenant isolation through authorization, repository queries and indexes. | Prathmesh | G-A | ARCH |
| DR-10 | **DECIDED (Rev 2 SUPERSEDES Rev 1)** | Money storage type and rounding mechanism (society's rounding values are DR-03) | Every balance | PostgreSQL `NUMERIC(p,s)` + TypeScript `decimal.js` vs integer paise vs float *(Rev 1: MongoDB Decimal128)* | **Rev 1 (`Decimal128`) SUPERSEDED by `DR-30`:** PostgreSQL `NUMERIC(18,4)` / `NUMERIC(14,4)` + TypeScript `decimal.js` (34-digit precision, JSON decimal strings). Exact commercial rounding (`DR-03`) remains **OPEN / G-B**. | Prathmesh | G-A (Rev 2) | FIN |
| DR-11 | **DECIDED (Rev 2 SUPERSEDES Rev 1)** | Transaction approach | Consistency | PostgreSQL native ACID (`prisma.$transaction`) + `FOR UPDATE` row locks *(Rev 1: MongoDB replica set)* | **Rev 1 (MongoDB replica set) SUPERSEDED by `DR-30`:** PostgreSQL native ACID transactions (`prisma.$transaction`), `SELECT ... FOR UPDATE` row locks, and `version` optimistic concurrency. | Prathmesh | G-A (Rev 2) | FIN, ARCH |
| DR-12 | OPEN | DPDP role and processor contract | Legal duties from about May 2027 | A society fiduciary, DairyMitra processor with contract; B other | **Reclassified under DR-29 to mandatory gate G-C (before real data / production).** R1 implements privacy-by-design on synthetic data; lawyer review + processor agreement required before real personal data | Lawyer | G-C (before real data) | REL |
| DR-13 | OPEN | Counter entry surface / offline | Operator speed | A React SPA keyboard-first counter UI; B offline-capable queue / PWA | *Proposed:* **A first** (eliminates Streamlit reruns); observe two real sessions before deciding offline queue | Observation | R2-M2 | DEV |
| DR-14 | OPEN | FSSAI minimum FAT/SNF; society acceptance limits | Validation | A configurable limits; B hardcode | *Proposed:* **A** (C3 sources conflict) | FSSAI text | R2-M1 | FIN |
| DR-15 | OPEN | GST/tax/cash flags for feed and payments | Invoices, reports | A configurable fields only; B computed tax | *Proposed:* **A** | CA | R3-M3 / G-D | REL |
| DR-16 | OPEN | Bank payment file format | Payment export | A none; B format after bank/union sample | *Proposed:* **A** until sample | Society/bank | R3-M3 | — |
| DR-17 | OPEN | Analyser and scale integration | Scope | Defer | *Proposed:* **Defer** | — | after R5 | — |
| DR-18 | OPEN | AI and forecasting position | Scope, dependency weight | A freeze existing, review R4; B expand; C remove | *Proposed:* **A** | Prathmesh | R4 | — |
| DR-19 | OPEN | Farmer portal or app | Scope, privacy | Defer | *Proposed:* **Defer** | — | after R5 | — |
| DR-20 | OPEN | Documentation phase wording and authorship line in `docs/ARCHITECTURE.md` (shows "Sakshi and Prathmesh") | Attribution accuracy | A leave; B correct to Prathmesh only; C other | **Prathmesh decides**; this pack does not edit it | Prathmesh | Any time (B3, may stay open) | — |
| DR-21 | OPEN | WCAG/accessibility references | Accessibility claims | A adopt WCAG 2.2 AA as target, read the text; B none | *Proposed:* **A** as target, not as a compliance claim | WCAG text | R5-M1 | — |
| DR-22 | **DECIDED** | Role model and legacy-role mapping (ADMIN, MANAGER, ACCOUNTANT, OPERATOR_STAFF, VIEWER → SECRETARY, OPERATOR, AUDITOR); see [BUSINESS_RULES §1](BUSINESS_RULES.md#1-roles-and-authority-rules-br-role) for the ambiguities | RBAC, migration | A new SECRETARY+OPERATOR+AUDITOR, retire/migrate others; B map Secretary=ADMIN, Operator=OPERATOR_STAFF, keep rest | **Owner decision:** three canonical roles: `SECRETARY`, `OPERATOR` and `AUDITOR`. Legacy-role migration must be explicit. (ADMIN fate remains to be specified; `R1-M3` implements deny-by-default `AUDITOR` with masked synthetic views, while actual PII access stays disabled until owner approves its scope.) | Prathmesh | G-A (role set) / before PII access (AUDITOR PII) | ARCH |
| DR-23 | OPEN | Billing cycle, deduction order/cap, negative balances | Statements, payments | Society-configurable | **Configurable; no default assumed** | Secretary | R3-M2 | FIN |
| DR-24 | OPEN | SNF-from-CLR formula | Pricing | Use society/union formula only | **Do not derive unless named** (C6) | Society/union | R2-M1 | FIN |
| DR-25 | OPEN | Corrections in CLOSED/PAID periods | Recalc | A adjustment in current period; B reopen with reason | *Proposed:* **A default, B secretary-only exception** | Secretary | R2-M3 | FIN |
| DR-26 | OPEN | Marathi/Hindi terminology review | UX | Review by society user | **Required before release** | Society user | R5-M1 | REL |
| DR-27 | **DECIDED** | Availability of the audit reports you referred to (absent from the repo, verified), and whether real data exists | Defect evidence, migration | A add sanitized artifacts (§4); B state R1-M1 proceeds without them and re-discovers defects | **Owner decision:** add sanitized audit report, test results and defect remediation roadmap. Exclude secrets, `.env`, database files, credentials and real farmer data. R1-M1 may proceed without artifacts only if their absence is explicitly documented. | Prathmesh | G-A | DEV |
| DR-28 | OPEN | Data retention and deletion | Privacy, audit | Per statute/professional | *Proposed:* **Keep financial history; retention periods after DR-06/12** | Professional | G-C | REL |
| DR-29 | **DECIDED** | Reading of the Phase 0 "must resolve before development" gate (items 1–9) | When R1 may start | A relax gate to R1 technical foundations; B preserve stricter Phase 0 blockers | **Owner decision:** preserve the stricter Phase 0 pre-development blockers unless individually reviewed and explicitly reclassified with documented reasoning. | Prathmesh | G-A | DEV |
| DR-30 | **DECIDED (Owner Mandate)** | Target technology stack & budget | Full stack, hosting, DB count | Fixed stack: React + TS, Node.js + TS, Prisma ORM, ONE PostgreSQL DB (including file storage), **permanent ₹0 budget** | **Non-negotiable Owner Mandate:** No Python app, no Streamlit, no MongoDB, no second DB, no external object store, no paid hosting/DB/backups/APIs/subscriptions. | Prathmesh | G-A (Rev 2) | ARCH, DEV |
| DR-31 | **APPROVED (PROVISIONAL)** | In-PostgreSQL file/document storage provisional quotas (`BYTEA`) | DB growth, TOAST/bloat, `pg_dump` size | Provisional quotas pending pilot telemetry: **≤ 256 MiB** raw on 2 GiB constrained test DB; **≤ 1,024 MiB (1 GiB)** raw on ≥ 50 GiB local hardware (2 MiB default / 5 MiB PDF ceiling) | **Approved provisionally (`2026-12-18`)** ([database design §6](POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md#6-concern-b--postgresql-capacity-model--provisional-file-quotas-dr-31)). Must be re-verified with `R5-M1` pilot measurements before production approval. | Prathmesh | G-A (Rev 2) / `R5-M1` telemetry | ARCH, OPS |
| DR-32 | OPEN | Zero-additional-cost local hosting custody & hardware verification | Uptime, backups, LAN HTTPS, hardware readiness | Single recommended ₹0 architecture: **Self-hosted local single-node (`Fastify static + Caddy tls internal + local PostgreSQL`)** on (A) society-owned PC or (B) owner-owned hardware | **OPEN — Mandatory before real data (`G-C` + `G-C-HW`).** Zero paid options. Deployment blocked until `G-C-HW` verifies ≥ 4 GB RAM, ≥ 50 GiB free disk, UPS/inverter, ≥ 64 GiB existing USB/HDD, supported OS, and `DR-08` custody. | Prathmesh + Society | G-C / G-C-HW (before real data) | REL, OPS |

## 2. All 20 Phase 0 unresolved items

Classifications are those in P0-SUM "Unresolved items" and in the [closure document](../../research/phase-0/PHASE_0_CLOSURE.md) §6 (unchanged).

| P0 # | Item | Existing classification | Register ID | Current status (verified against DR-29) |
|---|---|---|---|---|
| 1 | First customer type, state, single vs multi | Must resolve before development | DR-01 | **RESOLVED** (D1 + DR-01 Option B) |
| 2 | One real society's rate chart, bye-laws, slip, books | Must resolve before development | DR-03, DR-05 | **RECLASSIFIED (DR-29) → G-B** (blocks R2-M1/R3-M2; R1 synthetic-only) |
| 3 | Operator and data-role model | Must resolve before development | DR-08, DR-22 | **RESOLVED** (DR-08 hosted pilot, DR-22 3 roles; legal role details under item 9; AUDITOR PII OPEN) |
| 4 | Tenancy model | Must resolve before development | DR-09 | **RESOLVED** (DR-09 shared DB + `society_id`) |
| 5 | Money storage and rounding | Must resolve before development | DR-10, DR-03 | **PARTIAL / RECLASSIFIED** (PostgreSQL `NUMERIC` + `decimal.js` **RESOLVED** via `DR-30`, superseding Rev 1 `Decimal128`; commercial rounding **RECLASSIFIED → G-B** before R2/R3) |
| 6 | Effective-dated rate model and override rule | Must resolve before development | DR-03 (+ BR-RATE, BR-MILK-12) | **RECLASSIFIED (DR-29) → G-B** (R1 builds schema/plumbing; pricing rules blocked until R2-M1) |
| 7 | Transaction approach | Must resolve before development | DR-11 | **RESOLVED (Rev 2 SUPERSEDES Rev 1)** (`DR-30`: PostgreSQL ACID transactions + `FOR UPDATE`, superseding MongoDB replica set) |
| 8 | Backup target and restore drill | Must resolve before development (before real data) | DR-07 | **RECLASSIFIED (DR-29) → G-C** (blocks real data / production; R1 synthetic-only) |
| 9 | DPDP role and processor contract | Must resolve before development of production use | DR-12 | **RECLASSIFIED (DR-29) → G-C** (blocks real data / production; R1 privacy-by-design only) |
| 10 | Offline/connectivity strategy and entry UI | Can resolve during development (after observation) | DR-13 | OPEN |
| 11 | FSSAI minima and society acceptance limits | Can resolve during development (do not hardcode) | DR-14 | OPEN |
| 12 | Maharashtra register formats and electronic books | Can resolve during development | DR-06 | OPEN |
| 13 | GST code/rates for feed, income-tax cash flags | Can resolve during development (configurable fields) | DR-15 | OPEN |
| 14 | Bank payment file format | Can resolve during development | DR-16 | OPEN |
| 15 | Production hosting vendor and quotes | Can defer to a later milestone | DR-07 | OPEN |
| 16 | Analyser and scale integration | Can defer to a later milestone | DR-17 | OPEN |
| 17 | AI and forecasting position | Can defer to a later milestone | DR-18 | OPEN |
| 18 | Farmer portal or app | Can defer to a later milestone | DR-19 | OPEN |
| 19 | Documentation phase and authorship line | Can resolve during development | DR-20 | OPEN |
| 20 | WCAG and accessibility references | Can defer to a later milestone | DR-21 | OPEN |

*Historical position (original Phase 1 pack, preserved for record):* Phase 1 planning originally did not reclassify these items, so items 2, 5 (rounding), 6, 8 and 9 remained global pre-development blockers under **DR-29** unless individually reviewed and explicitly reclassified with documented reasoning.

*Current status (PR #5, owner-authorized):* Prathmesh Yadav authorized conservative milestone-gate reclassification under **DR-29**:
- Items 2, 5 (commercial rounding), and 6 are **G-B** gates before their relevant R2/R3 pricing and billing work.
- Items 8 and 9 are **G-C** gates before real personal data or production use.
- **DR-29** remains active and prevents silent bypass of these gates. See [PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS](PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md). Note: DR-07 covers items 8 and 15, DR-03 covers items 2, 5 (rounding), 6.

## 3. Blocking summary

- **G-A (Rev 2 — COMPLETE `2026-12-18`):** `DR-01, 08, 09, 22, 27, 29, 30`, Rev 2 `DR-10, DR-11`, provisional `DR-31`, and Rev 2.1 baseline approved by Prathmesh Yadav ([PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md)); `0/18` new development prompts consumed.
- **Reclassified under DR-29 (preserved — NOT WAIVED):**
  - **G-B (blocks R2-M1/R3-M2):** DR-03, DR-05, commercial rounding policy (item 5), effective-dated rate rules (item 6).
  - **G-C & `G-C-HW` (blocks real farmer data / production):** `DR-07` / `DR-32` local host + passed monthly ephemeral `pg_restore` drill, `DR-12` (item 9), `DR-28`, `G-C-HW` existing-hardware prerequisites (≥ 4 GB RAM, ≥ 50 GiB free disk, UPS, ≥ 64 GiB USB, supported OS).
- **Pre-Prompt 1 record:**
  - Explicit owner approval recorded in [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md) and [checklist §E](PHASE_1_APPROVAL_CHECKLIST.md#e-rev-21-implementation-authorization-sign-off).
  - **DR-27:** absence of external audit artifacts already documented in [R1_M1_BASELINE_REPORT.md](R1_M1_BASELINE_REPORT.md).
- **Before `R2-M2`:** `DR-02` operator visibility of farmer balances (OPEN; conservative default: withheld).
- **Before enabling sensitive PII access (`AUDITOR`):** explicit owner approval of `AUDITOR` PII scope (`R1-M3` implements deny-by-default `AUDITOR` with masked synthetic views only).
- **Block financial correctness:** DR-03, DR-04, DR-05, DR-14, DR-23, DR-24, DR-25 (`DR-10`, `DR-11` Rev 2 decided).
- **Block release:** DR-06, DR-07, DR-12, DR-15, DR-26, DR-28, DR-32.

## 4. DR-27 audit artifacts

**Verified:** no audit report, audit-index or archive file exists in `origin/main` (file listing checked) or in the other remote branches. **Owner context:** your Phase 1 instruction refers to existing audit reports, so they are stated to exist outside the repository. Their contents have not been seen here. Every defect in [SYSTEM_ARCHITECTURE §9](SYSTEM_ARCHITECTURE.md#9-known-defect-register) is therefore **reported** and/or **statically observed**; **none is independently reproduced** until R1-M1 produces evidence.

**Owner decision (DR-27):** add sanitized audit report, test results and defect remediation roadmap under `docs/audits/` (a separate owner-approved PR). Existing owner authorization permits `R1-M1` to proceed without these artifacts provided their absence is explicitly documented in the `R1-M1` baseline report (no new owner upload is required to start `R1-M1`). `R1-M1` must classify each finding as *reported*, *statically observed*, *reproduced*, or *independently verified*, and never claim a finding is reproduced without actual test evidence.

Add later, as reviewed and sanitized text files under a new `docs/audits/` folder (a separate owner-approved PR):

1. `AUDIT_INDEX.md`: each report, date, who or what produced it, repository commit audited, environment (OS, Python, MongoDB version).
2. One sanitized findings document per report: finding ID, title, severity, affected files, evidence, reproduction steps, reported status.
3. Sanitized command or test output summaries (pass/fail counts, no connection strings, no data rows).
4. Defect remediation roadmap and dependency/vulnerability scan output, if any.

Never add: `.env` or any secret, database files or dumps, credentials or tokens, real farmer or society records, private backups, or raw ZIP archives that have not been inspected and sanitized.
