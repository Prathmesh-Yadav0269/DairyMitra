# DairyMitra — Decision Register (Phase 1 Planning)

- Owner and sole author: Prathmesh Yadav · **8 G-A decisions are DECIDED by the owner; remaining 21 decisions are OPEN.** No answer for an OPEN item is a fact about any society or law. No field validation or professional confirmation has occurred ([CLOSURE](../../research/phase-0/PHASE_0_CLOSURE.md)).
- Owner of every decision: **Prathmesh Yadav** (final). "Input from" names who must supply evidence.
- Blocks: **ARCH** architecture · **DEV** development start of the affected milestone · **FIN** financial correctness · **REL** release. Phase = roadmap phase where it must be decided ([roadmap](DEVELOPMENT_ROADMAP.md)).

## 1. Register

| ID | Status | Question | Impact | Options | Decision / Proposal | Input from | Needed by | Blocks |
|---|---|---|---|---|---|---|---|---|
| DR-01 | **DECIDED** | Single-society or multi-society? | Schema, auth, hosting, support | A single, no `society_id`; B single deployment, `society_id` everywhere; C full multi-tenant operation | **Owner decision (Option B):** one society initially, tenant-ready architecture using `society_id`. | Prathmesh | G-A | ARCH |
| DR-02 | OPEN | May operators see farmer balances? (also: the amount of the entry just saved) | Privacy, trust, UI | A never; B only the just-saved entry's amount; C full balance | **UNRESOLVED, no recommendation recorded as a decision.** Interim: `farmer_balance:read` is not granted to OPERATOR in any plan until you decide. Note: legacy `OPERATOR_STAFF` currently holds `farmer_payments:read` (static) | Society secretary, Prathmesh | Before R2-M2 | DEV |
| DR-03 | OPEN | Actual rate chart and pricing rules (method, units, rounding, repeat pours, rejection) | Every amount | A linear formula (existing); B 2-D grid; C per-kg price; D union-supplied chart import | **Decide only from the real chart**; build `rate_engine` method-pluggable; start with A as synthetic-labelled | Real society documents | Phase 0 blocker (DR-29) / Before R2-M1 | FIN, DEV |
| DR-04 | OPEN | Cow/buffalo specific rules | Charts, validation ranges | A separate charts and ranges per type; B one chart | *Proposed:* **A**; no FSSAI constants hardcoded | Society, FSSAI text | R2-M1 | FIN |
| DR-05 | OPEN | Bye-laws, payment practices, approval authority (advances, deductions, large payments) | Approval workflow, limits | A secretary only; B secretary + committee approval record; C configurable | *Proposed:* **A until bye-laws seen**; schema holds approval fields | Bye-laws, secretary | Phase 0 blocker (DR-29) / R3-M2 | FIN |
| DR-06 | OPEN | Maharashtra cooperative legal requirements (registers, electronic books, audit, retention) | Report formats, legal claims | A build to statute after professional advice; B generic reports labelled "management" | *Proposed:* **B now, A later** | Cooperative-law professional / registrar docs | G-D | REL |
| DR-07 | OPEN | Hosting, DB persistence, backup/recovery | Data loss risk, cost | A Streamlit Cloud + Atlas Free (prototype only); B paid Atlas with backups; C self-managed replica set on VPS/society PC with off-site backups | *Proposed:* **A for demos with synthetic data only; B or C for any real data**; restore drill gate | Prathmesh (cost), quotes | Phase 0 blocker (DR-29) / Before real data (G-C) | REL |
| DR-08 | **DECIDED** | Business model and data role: hosted by Prathmesh or run by society | Legal role, support | A hosted service; B society-run; C both | **Owner decision:** hosted pilot as the initial operating model. Legal data-controller/processor responsibilities remain subject to professional review (DR-12). | Prathmesh, professional | G-A | ARCH, REL |
| DR-09 | **DECIDED** | Tenant isolation mechanism | Leak risk | Shared database (`shared collections + society_id`) vs DB per society vs none | **Owner decision (Option B in owner approval):** shared database with strict tenant isolation through authorization, repository queries and indexes. | Prathmesh | G-A | ARCH |
| DR-10 | **DECIDED** | Money storage type and rounding mechanism (society's rounding values are DR-03) | Every balance | Decimal128 vs integer paise vs float | **Owner decision (Option B in owner approval):** MongoDB Decimal128 and decimal arithmetic. Exact rounding policy remains subject to society rules (DR-03). | Prathmesh | G-A | FIN |
| DR-11 | **DECIDED** | Transaction approach | Consistency | Replica set + transactions vs single-document + compensating entries | **Owner decision (Option B in owner approval):** MongoDB replica set supporting multi-document transactions. | Prathmesh | G-A | FIN, ARCH |
| DR-12 | OPEN | DPDP role and processor contract | Legal duties from about May 2027 | A society fiduciary, DairyMitra processor with contract; B other | *Proposed:* **A**, to be confirmed by a lawyer | Lawyer | Phase 0 blocker (DR-29) / G-C | REL |
| DR-13 | OPEN | Counter entry surface / offline | Operator speed | A tuned Streamlit; B lightweight separate entry client; C offline-capable | *Proposed:* **A first; decide after observing two sessions** | Observation | R2-M2 | DEV |
| DR-14 | OPEN | FSSAI minimum FAT/SNF; society acceptance limits | Validation | A configurable limits; B hardcode | *Proposed:* **A** (C3 sources conflict) | FSSAI text | R2-M1 | FIN |
| DR-15 | OPEN | GST/tax/cash flags for feed and payments | Invoices, reports | A configurable fields only; B computed tax | *Proposed:* **A** | CA | R3-M3 / G-D | REL |
| DR-16 | OPEN | Bank payment file format | Payment export | A none; B format after bank/union sample | *Proposed:* **A** until sample | Society/bank | R3-M3 | — |
| DR-17 | OPEN | Analyser and scale integration | Scope | Defer | *Proposed:* **Defer** | — | after R5 | — |
| DR-18 | OPEN | AI and forecasting position | Scope, dependency weight | A freeze existing, review R4; B expand; C remove | *Proposed:* **A** | Prathmesh | R4 | — |
| DR-19 | OPEN | Farmer portal or app | Scope, privacy | Defer | *Proposed:* **Defer** | — | after R5 | — |
| DR-20 | OPEN | Documentation phase wording and authorship line in `docs/ARCHITECTURE.md` (shows "Sakshi and Prathmesh") | Attribution accuracy | A leave; B correct to Prathmesh only; C other | **Prathmesh decides**; this pack does not edit it | Prathmesh | Any time (B3, may stay open) | — |
| DR-21 | OPEN | WCAG/accessibility references | Accessibility claims | A adopt WCAG 2.2 AA as target, read the text; B none | *Proposed:* **A** as target, not as a compliance claim | WCAG text | R5-M1 | — |
| DR-22 | **DECIDED** | Role model and legacy-role mapping (ADMIN, MANAGER, ACCOUNTANT, OPERATOR_STAFF, VIEWER → SECRETARY, OPERATOR, AUDITOR); see [BUSINESS_RULES §1](BUSINESS_RULES.md#1-roles-and-authority-rules-br-role) for the ambiguities | RBAC, migration | A new SECRETARY+OPERATOR+AUDITOR, retire/migrate others; B map Secretary=ADMIN, Operator=OPERATOR_STAFF, keep rest | **Owner decision:** three canonical roles: `SECRETARY`, `OPERATOR` and `AUDITOR`. Legacy-role migration must be explicit. (ADMIN fate and AUDITOR PII scope remain to be specified in R1-M3.) | Prathmesh | G-A | ARCH |
| DR-23 | OPEN | Billing cycle, deduction order/cap, negative balances | Statements, payments | Society-configurable | **Configurable; no default assumed** | Secretary | R3-M2 | FIN |
| DR-24 | OPEN | SNF-from-CLR formula | Pricing | Use society/union formula only | **Do not derive unless named** (C6) | Society/union | R2-M1 | FIN |
| DR-25 | OPEN | Corrections in CLOSED/PAID periods | Recalc | A adjustment in current period; B reopen with reason | *Proposed:* **A default, B secretary-only exception** | Secretary | R2-M3 | FIN |
| DR-26 | OPEN | Marathi/Hindi terminology review | UX | Review by society user | **Required before release** | Society user | R5-M1 | REL |
| DR-27 | **DECIDED** | Availability of the audit reports you referred to (absent from the repo, verified), and whether real data exists | Defect evidence, migration | A add sanitized artifacts (§4); B state R1-M1 proceeds without them and re-discovers defects | **Owner decision:** add sanitized audit report, test results and defect remediation roadmap. Exclude secrets, `.env`, database files, credentials and real farmer data. R1-M1 may proceed without artifacts only if their absence is explicitly documented. | Prathmesh | G-A | DEV |
| DR-28 | OPEN | Data retention and deletion | Privacy, audit | Per statute/professional | *Proposed:* **Keep financial history; retention periods after DR-06/12** | Professional | G-C | REL |
| DR-29 | **DECIDED** | Reading of the Phase 0 "must resolve before development" gate (items 1–9) | When R1 may start | A relax gate to R1 technical foundations; B preserve stricter Phase 0 blockers | **Owner decision:** preserve the stricter Phase 0 pre-development blockers unless individually reviewed and explicitly reclassified with documented reasoning. | Prathmesh | G-A | DEV |

## 2. All 20 Phase 0 unresolved items

Classifications are those in P0-SUM "Unresolved items" and in the [closure document](../../research/phase-0/PHASE_0_CLOSURE.md) §6 (unchanged).

| P0 # | Item | Existing classification | Register ID | Current status (verified against DR-29) |
|---|---|---|---|---|
| 1 | First customer type, state, single vs multi | Must resolve before development | DR-01 | **RESOLVED** (D1 + DR-01 Option B) |
| 2 | One real society's rate chart, bye-laws, slip, books | Must resolve before development | DR-03, DR-05 | **OPEN — blocks development under DR-29** |
| 3 | Operator and data-role model | Must resolve before development | DR-08, DR-22 | **RESOLVED** (DR-08 hosted pilot, DR-22 3 roles; legal role details under DR-12 remain OPEN) |
| 4 | Tenancy model | Must resolve before development | DR-09 | **RESOLVED** (DR-09 shared DB + `society_id`) |
| 5 | Money storage and rounding | Must resolve before development | DR-10 (+ DR-03 for rounding) | **PARTIAL** (Decimal128 decided; exact rounding policy **OPEN** under DR-03, blocks under DR-29) |
| 6 | Effective-dated rate model and override rule | Must resolve before development | DR-03 (+ BR-RATE, BR-MILK-12) | **OPEN — blocks development under DR-29** |
| 7 | Transaction approach | Must resolve before development | DR-11 | **RESOLVED** (DR-11 replica set + transactions) |
| 8 | Backup target and restore drill | Must resolve before development (before real data) | DR-07 | **OPEN — blocks development under DR-29** |
| 9 | DPDP role and processor contract | Must resolve before development of production use | DR-12 | **OPEN — blocks development under DR-29** |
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

Phase 1 planning does not reclassify these. Under **DR-29**, items 2, 5 (rounding), 6, 8 and 9 remain pre-development blockers unless individually reviewed and explicitly reclassified with documented reasoning. See [PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS](PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md) for the per-blocker readiness assessment. Note: DR-07 covers items 8 and 15, DR-03 covers items 2, 5 (rounding), 6.

## 3. Blocking summary

- **G-A (all 8 decisions recorded):** DR-01, 08, 09, 10, 11, 22, 27, 29 are **DECIDED**.
- **Remaining blockers before R1 authorization / coding (DR-29):**
  - Open Phase 0 items 2, 5 (rounding), 6, 8, 9 (**DR-03, DR-05, DR-07, DR-12**) remain pre-development blockers unless individually reviewed and explicitly reclassified with documented reasoning.
  - **DR-27:** sanitized audit report, test results and defect remediation roadmap must be added, or their absence explicitly documented for R1-M1.
  - Formal R1 authorization sign-off by Prathmesh Yadav.
- **Block financial correctness:** DR-03, DR-04, DR-05, DR-14, DR-23, DR-24, DR-25 (DR-10, DR-11 decided).
- **Block release:** DR-06, DR-07, DR-12, DR-15, DR-26, DR-28.

## 4. DR-27 audit artifacts

**Verified:** no audit report, audit-index or archive file exists in `origin/main` (file listing checked) or in the other remote branches. **Owner context:** your Phase 1 instruction refers to existing audit reports, so they are stated to exist outside the repository. Their contents have not been seen here. Every defect in [SYSTEM_ARCHITECTURE §9](SYSTEM_ARCHITECTURE.md#9-known-defect-register) is therefore **reported** and/or **statically observed**; **none is independently reproduced** until R1-M1 produces evidence.

**Owner decision (DR-27):** add sanitized audit report, test results and defect remediation roadmap under `docs/audits/` (a separate owner-approved PR). R1-M1 may proceed without artifacts only if their absence is explicitly documented.

Add later, as reviewed and sanitized text files under a new `docs/audits/` folder (a separate owner-approved PR):

1. `AUDIT_INDEX.md`: each report, date, who or what produced it, repository commit audited, environment (OS, Python, MongoDB version).
2. One sanitized findings document per report: finding ID, title, severity, affected files, evidence, reproduction steps, reported status.
3. Sanitized command or test output summaries (pass/fail counts, no connection strings, no data rows).
4. Defect remediation roadmap and dependency/vulnerability scan output, if any.

Never add: `.env` or any secret, database files or dumps, credentials or tokens, real farmer or society records, private backups, or raw ZIP archives that have not been inspected and sanitized.
