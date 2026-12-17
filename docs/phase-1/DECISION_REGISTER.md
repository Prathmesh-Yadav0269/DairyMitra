# DairyMitra — Decision Register (Phase 1 Planning)

- Owner and sole author: Prathmesh · **Every recommendation is a PROPOSAL awaiting owner approval. No answer here is a fact about any society or law.** No field validation or professional confirmation has occurred ([CLOSURE](../../research/phase-0/PHASE_0_CLOSURE.md)).
- Owner of every decision: **Prathmesh** (final). "Input from" names who must supply evidence.
- Blocks: **ARCH** architecture · **DEV** development start of the affected milestone · **FIN** financial correctness · **REL** release. Phase = roadmap phase where it must be decided ([roadmap](DEVELOPMENT_ROADMAP.md)). State of all rows: **OPEN**.

## 1. Register

| ID | Question | Impact | Options | Recommendation (proposal) | Input from | Needed by | Blocks |
|---|---|---|---|---|---|---|---|
| DR-01 | Single-society or multi-society? | Schema, auth, hosting, support | A single, no `society_id`; B single deployment, `society_id` everywhere; C full multi-tenant operation | **B** (tenant-ready, one society operated) | Prathmesh | G-A | ARCH |
| DR-02 | May operators see farmer balances? (also: the amount of the entry just saved) | Privacy, trust, UI | A never; B only the just-saved entry's amount; C full balance | **UNRESOLVED, no recommendation recorded as a decision.** Interim: `farmer_balance:read` is not granted to OPERATOR in any plan until you decide. Note: legacy `OPERATOR_STAFF` currently holds `farmer_payments:read` (static) | Society secretary, Prathmesh | Before R2-M2 | DEV |
| DR-03 | Actual rate chart and pricing rules (method, units, rounding, repeat pours, rejection) | Every amount | A linear formula (existing); B 2-D grid; C per-kg price; D union-supplied chart import | **Decide only from the real chart**; build `rate_engine` method-pluggable; start with A as synthetic-labelled | Real society documents | Before R2-M1 real rules | FIN, DEV |
| DR-04 | Cow/buffalo specific rules | Charts, validation ranges | A separate charts and ranges per type; B one chart | **A**; no FSSAI constants hardcoded | Society, FSSAI text | R2-M1 | FIN |
| DR-05 | Bye-laws, payment practices, approval authority (advances, deductions, large payments) | Approval workflow, limits | A secretary only; B secretary + committee approval record; C configurable | **A until bye-laws seen**; schema holds approval fields | Bye-laws, secretary | R3-M2 | FIN |
| DR-06 | Maharashtra cooperative legal requirements (registers, electronic books, audit, retention) | Report formats, legal claims | A build to statute after professional advice; B generic reports labelled "management" | **B now, A later** | Cooperative-law professional / registrar docs | G-D | REL |
| DR-07 | Hosting, DB persistence, backup/recovery | Data loss risk, cost | A Streamlit Cloud + Atlas Free (prototype only); B paid Atlas with backups; C self-managed replica set on VPS/society PC with off-site backups | **A for demos with synthetic data only; B or C for any real data**; restore drill gate | Prathmesh (cost), quotes | Before real data (G-C) | REL |
| DR-08 | Business model and data role: hosted by Prathmesh or run by society | Legal role, support | A hosted service; B society-run; C both | **A for pilot** pending DR-12 | Prathmesh, professional | G-A | ARCH, REL |
| DR-09 | Tenant isolation mechanism | Leak risk | A shared collections + `society_id`; B DB per society; C none | **A** with enforced repository filter and test | Prathmesh | G-A | ARCH |
| DR-10 | Money storage type and rounding mechanism (society's rounding values are DR-03) | Every balance | A Decimal128 end to end; B integer paise; C keep float | **A** (S9 documents Decimal128). Rounding is an explicit policy object (points, mode, scale) with **no default assumed for real money** | Prathmesh | G-A | FIN |
| DR-11 | Transaction approach | Consistency | A replica set + transactions; B single-document + compensating entries | **A** (single-node replica set locally); B only with risk acceptance | Prathmesh | G-A | FIN, ARCH |
| DR-12 | DPDP role and processor contract | Legal duties from about May 2027 | A society fiduciary, DairyMitra processor with contract; B other | **A**, to be confirmed by a lawyer | Lawyer | G-C | REL |
| DR-13 | Counter entry surface / offline | Operator speed | A tuned Streamlit; B lightweight separate entry client; C offline-capable | **A first; decide after observing two sessions** | Observation | R2-M2 | DEV |
| DR-14 | FSSAI minimum FAT/SNF; society acceptance limits | Validation | A configurable limits; B hardcode | **A** (C3 sources conflict) | FSSAI text | R2-M1 | FIN |
| DR-15 | GST/tax/cash flags for feed and payments | Invoices, reports | A configurable fields only; B computed tax | **A** | CA | R3-M3 / G-D | REL |
| DR-16 | Bank payment file format | Payment export | A none; B format after bank/union sample | **A** until sample | Society/bank | R3-M3 | — |
| DR-17 | Analyser and scale integration | Scope | Defer | **Defer** | — | after R5 | — |
| DR-18 | AI and forecasting position | Scope, dependency weight | A freeze existing, review R4; B expand; C remove | **A** | Prathmesh | R4 | — |
| DR-19 | Farmer portal or app | Scope, privacy | Defer | **Defer** | — | after R5 | — |
| DR-20 | Documentation phase wording and authorship line in `docs/ARCHITECTURE.md` (shows "Sakshi and Prathmesh") | Attribution accuracy | A leave; B correct to Prathmesh only; C other | **Prathmesh decides**; this pack does not edit it | Prathmesh | Any time (B3, may stay open) | — |
| DR-21 | WCAG/accessibility references | Accessibility claims | A adopt WCAG 2.2 AA as target, read the text; B none | **A** as target, not as a compliance claim | WCAG text | R5-M1 | — |
| DR-22 | Role model and legacy-role mapping (ADMIN, MANAGER, ACCOUNTANT, OPERATOR_STAFF, VIEWER → SECRETARY, OPERATOR, AUDITOR); see [BUSINESS_RULES §1](BUSINESS_RULES.md#1-roles-and-authority-rules-br-role) for the ambiguities | RBAC, migration | A new SECRETARY+OPERATOR+AUDITOR, retire others; B map Secretary=ADMIN, Operator=OPERATOR_STAFF, keep rest | **A**; ADMIN's fate (technical role or retired) is the owner's call | Prathmesh | G-A | ARCH |
| DR-23 | Billing cycle, deduction order/cap, negative balances | Statements, payments | Society-configurable | **Configurable; no default assumed** | Secretary | R3-M2 | FIN |
| DR-24 | SNF-from-CLR formula | Pricing | Use society/union formula only | **Do not derive unless named** (C6) | Society/union | R2-M1 | FIN |
| DR-25 | Corrections in CLOSED/PAID periods | Recalc | A adjustment in current period; B reopen with reason | **A default, B secretary-only exception** | Secretary | R2-M3 | FIN |
| DR-26 | Marathi/Hindi terminology review | UX | Review by society user | **Required before release** | Society user | R5-M1 | REL |
| DR-27 | Availability of the audit reports you referred to (absent from the repo, verified), and whether real data exists | Defect evidence, migration | A add sanitized artifacts (§4); B state R1-M1 proceeds without them and re-discovers defects | **Either A or B must be stated before R1 coding (G-A item A8).** Defects stay "reported" until reproduced | Prathmesh | G-A | DEV |
| DR-28 | Data retention and deletion | Privacy, audit | Per statute/professional | **Keep financial history; retention periods after DR-06/12** | Professional | G-C | REL |
| DR-29 | Reading of the Phase 0 "must resolve before development" gate (items 1–9) | When R1 may start | A R1 = technical foundations only; items 2, 6 gate pricing work, items 8, 9 gate real data ([roadmap §2](DEVELOPMENT_ROADMAP.md#2-reconciling-phase-0-must-resolve-before-development-items-19)); B all of items 1–9 resolved before any R1 coding | **A** | Prathmesh | G-A | DEV |

## 2. All 20 Phase 0 unresolved items

Classifications are those in P0-SUM "Unresolved items" and in the [closure document](../../research/phase-0/PHASE_0_CLOSURE.md) §6 (unchanged).

| P0 # | Item | Existing classification | Register ID | Blocks |
|---|---|---|---|---|
| 1 | First customer type, state, single vs multi | Must resolve before development | DR-01 (type/state approved by D1; single vs multi open) | ARCH |
| 2 | One real society's rate chart, bye-laws, slip, books | Must resolve before development | DR-03, DR-05 | FIN, DEV |
| 3 | Operator and data-role model | Must resolve before development | DR-08, DR-22 | ARCH |
| 4 | Tenancy model | Must resolve before development | DR-09 | ARCH |
| 5 | Money storage and rounding | Must resolve before development | DR-10 (+ DR-03 for rounding) | FIN |
| 6 | Effective-dated rate model and override rule | Must resolve before development | DR-03 (+ BR-RATE, BR-MILK-12) | FIN |
| 7 | Transaction approach | Must resolve before development | DR-11 | FIN, ARCH |
| 8 | Backup target and restore drill | Must resolve before development (before real data) | DR-07 | REL |
| 9 | DPDP role and processor contract | Must resolve before development of production use | DR-12 | REL |
| 10 | Offline/connectivity strategy and entry UI | Can resolve during development (after observation) | DR-13 | DEV |
| 11 | FSSAI minima and society acceptance limits | Can resolve during development (do not hardcode) | DR-14 | FIN |
| 12 | Maharashtra register formats and electronic books | Can resolve during development | DR-06 | REL |
| 13 | GST code/rates for feed, income-tax cash flags | Can resolve during development (configurable fields) | DR-15 | REL |
| 14 | Bank payment file format | Can resolve during development | DR-16 | — |
| 15 | Production hosting vendor and quotes | Can defer to a later milestone | DR-07 | REL |
| 16 | Analyser and scale integration | Can defer to a later milestone | DR-17 | — |
| 17 | AI and forecasting position | Can defer to a later milestone | DR-18 | — |
| 18 | Farmer portal or app | Can defer to a later milestone | DR-19 | — |
| 19 | Documentation phase and authorship line | Can resolve during development | DR-20 | — |
| 20 | WCAG and accessibility references | Can defer to a later milestone | DR-21 | — |

Phase 1 planning does not reclassify these; DR-29 only proposes when each gate applies. Note: DR-07 covers items 8 and 15, DR-03 covers items 2, 5 (rounding), 6.

## 3. Blocking summary

- **Block architecture start:** DR-01, DR-08, DR-09, DR-11, DR-22.
- **Block R1 coding (G-A):** DR-01, 08, 09, 10, 11, 22, 27, 29 plus owner approval of this pack. P0-SUM says items 1–9 must be resolved before *development*; DR-29 proposes how that applies (DR-03/DR-05 block pricing work, DR-07/DR-12 block real data). Until you accept DR-29, treat all of items 1–9 as blocking.
- **Block financial correctness:** DR-03, DR-04, DR-05, DR-10, DR-11, DR-14, DR-23, DR-24, DR-25.
- **Block release:** DR-06, DR-07, DR-12, DR-15, DR-26, DR-28.

## 4. DR-27 audit artifacts

**Verified:** no audit report, audit-index or archive file exists in `origin/main` (file listing checked) or in the other remote branches. **Owner context:** your Phase 1 instruction refers to existing audit reports, so they are stated to exist outside the repository. Their contents have not been seen here. Every defect in [SYSTEM_ARCHITECTURE §9](SYSTEM_ARCHITECTURE.md#9-known-defect-register) is therefore **reported** and/or **statically observed**; **none is independently reproduced** until R1-M1 produces evidence.

Add later, as reviewed and sanitized text files under a new `docs/audits/` folder (a separate owner-approved PR):

1. `AUDIT_INDEX.md`: each report, date, who or what produced it, repository commit audited, environment (OS, Python, MongoDB version).
2. One sanitized findings document per report: finding ID, title, severity, affected files, evidence, reproduction steps, reported status.
3. Sanitized command or test output summaries (pass/fail counts, no connection strings, no data rows).
4. Dependency and vulnerability scan output, if any.

Never add: `.env` or any secret, database files or dumps, credentials or tokens, real farmer or society records, private backups, or raw ZIP archives that have not been inspected and sanitized.
