# DairyMitra — Decision Register (Phase 1 Planning)

- Owner and sole author: Prathmesh · **Every recommendation is a PROPOSAL awaiting owner approval. No answer here is a fact about any society or law.** No field validation or professional confirmation has occurred ([CLOSURE](../../research/phase-0/PHASE_0_CLOSURE.md)).
- Owner of every decision: **Prathmesh** (final). "Input from" names who must supply evidence.
- Blocks: **ARCH** architecture · **DEV** development start of the affected milestone · **FIN** financial correctness · **REL** release. Phase = roadmap phase where it must be decided ([roadmap](DEVELOPMENT_ROADMAP.md)). State of all rows: **OPEN**.

## 1. Register

| ID | Question | Impact | Options | Recommendation (proposal) | Input from | Needed by | Blocks |
|---|---|---|---|---|---|---|---|
| DR-01 | Single-society or multi-society? | Schema, auth, hosting, support | A single, no `society_id`; B single deployment, `society_id` everywhere; C full multi-tenant operation | **B** (tenant-ready, one society operated) | Prathmesh | Before R1 coding | ARCH |
| DR-02 | May operators see farmer balances? | Privacy, trust, UI | A never; B only after entry, own-entry amount; C full balance | **A/B**: no balance; show only the entry just saved; secretary can enable C per society | Society secretary | R2-M2 | DEV |
| DR-03 | Actual rate chart and pricing rules (method, units, rounding, repeat pours, rejection) | Every amount | A linear formula (existing); B 2-D grid; C per-kg price; D union-supplied chart import | **Decide only from the real chart**; build `rate_engine` method-pluggable; start with A as synthetic-labelled | Real society documents | Before R2-M1 real rules | FIN, DEV |
| DR-04 | Cow/buffalo specific rules | Charts, validation ranges | A separate charts and ranges per type; B one chart | **A**; no FSSAI constants hardcoded | Society, FSSAI text | R2-M1 | FIN |
| DR-05 | Bye-laws, payment practices, approval authority (advances, deductions, large payments) | Approval workflow, limits | A secretary only; B secretary + committee approval record; C configurable | **A until bye-laws seen**; schema holds approval fields | Bye-laws, secretary | R3-M2 | FIN |
| DR-06 | Maharashtra cooperative legal requirements (registers, electronic books, audit, retention) | Report formats, legal claims | A build to statute after professional advice; B generic reports labelled "management" | **B now, A later** | Cooperative-law professional / registrar docs | Before R5 | REL |
| DR-07 | Hosting, DB persistence, backup/recovery | Data loss risk, cost | A Streamlit Cloud + Atlas Free (prototype only); B paid Atlas with backups; C self-managed replica set on VPS/society PC with off-site backups | **A for demos with synthetic data only; B or C for any real data**; restore drill gate | Prathmesh (cost), quotes | Before real data (G-C) | REL |
| DR-08 | Business model and data role: hosted by Prathmesh or run by society | Legal role, support | A hosted service; B society-run; C both | **A for pilot** pending DR-12 | Prathmesh, professional | R1 | ARCH, REL |
| DR-09 | Tenant isolation mechanism | Leak risk | A shared collections + `society_id`; B DB per society; C none | **A** with enforced repository filter and test | Prathmesh | Before R1 coding | ARCH |
| DR-10 | Money type and rounding policy | Every balance | A Decimal128 end to end; B integer paise; C keep float | **A** (S9 documents Decimal128); rounding per DR-03 | Prathmesh | Before R1-M2 | FIN |
| DR-11 | Transaction approach | Consistency | A replica set + transactions; B single-document + compensating entries | **A** (single-node replica set locally); B only with risk acceptance | Prathmesh | Before R1-M2 | FIN, ARCH |
| DR-12 | DPDP role and processor contract | Legal duties from about May 2027 | A society fiduciary, DairyMitra processor with contract; B other | **A**, to be confirmed by a lawyer | Lawyer | Before real data | REL |
| DR-13 | Counter entry surface / offline | Operator speed | A tuned Streamlit; B lightweight separate entry client; C offline-capable | **A first; decide after observing two sessions** | Observation | R2-M2 | DEV |
| DR-14 | FSSAI minimum FAT/SNF; society acceptance limits | Validation | A configurable limits; B hardcode | **A** (C3 sources conflict) | FSSAI text | R2-M1 | FIN |
| DR-15 | GST/tax/cash flags for feed and payments | Invoices, reports | A configurable fields only; B computed tax | **A** | CA | R3 | REL |
| DR-16 | Bank payment file format | Payment export | A none; B format after bank/union sample | **A** until sample | Society/bank | R3-M3 | — |
| DR-17 | Analyser and scale integration | Scope | Defer | **Defer** | — | after R5 | — |
| DR-18 | AI and forecasting position | Scope, dependency weight | A freeze existing, review R4; B expand; C remove | **A** | Prathmesh | R4 | — |
| DR-19 | Farmer portal or app | Scope, privacy | Defer | **Defer** | — | after R5 | — |
| DR-20 | Documentation phase wording and authorship line in `docs/ARCHITECTURE.md` (shows "Sakshi and Prathmesh") | Attribution accuracy | A leave; B correct to Prathmesh only; C other | **Prathmesh decides**; this pack does not edit it | Prathmesh | R1-M1 docs PR | — |
| DR-21 | WCAG/accessibility references | Accessibility claims | A adopt WCAG 2.2 AA as target, read the text; B none | **A** as target, not as a compliance claim | WCAG text | R5-M1 | — |
| DR-22 | Role model: map to Secretary/Operator; fate of MANAGER, ACCOUNTANT, VIEWER, ADMIN | RBAC, migration | A new SECRETARY+OPERATOR(+AUDITOR), retire others; B map Secretary=ADMIN, Operator=OPERATOR_STAFF, keep rest | **A** with ADMIN reserved for technical owner | Prathmesh | Before R1-M3 | ARCH |
| DR-23 | Billing cycle, deduction order/cap, negative balances | Statements, payments | Society-configurable | **Configurable; no default assumed** | Secretary | R3-M2 | FIN |
| DR-24 | SNF-from-CLR formula | Pricing | Use society/union formula only | **Do not derive unless named** (C6) | Society/union | R2-M1 | FIN |
| DR-25 | Corrections in CLOSED/PAID periods | Recalc | A adjustment in current period; B reopen with reason | **A default, B secretary-only exception** | Secretary | R2-M3 | FIN |
| DR-26 | Marathi/Hindi terminology review | UX | Review by society user | **Required before release** | Society user | R5-M1 | REL |
| DR-27 | Location of existing audit reports; is real data present? | Defect evidence, migration | Provide reports or accept R1-M1 re-discovery | **Owner adds reports to repo or confirms none**; assume no production data | Prathmesh | R1-M1 | DEV |
| DR-28 | Data retention and deletion | Privacy, audit | Per statute/professional | **Keep financial history; retention periods after DR-06/12** | Professional | Before real data | REL |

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

Phase 1 planning does not reclassify these. Note: DR-07 covers items 8 and 15, DR-03 covers items 2, 5 (rounding), 6.

## 3. Blocking summary

- **Block architecture start:** DR-01, DR-08, DR-09, DR-11, DR-22.
- **Block development start (R1-M2):** DR-10, DR-11, DR-27, plus owner approval of this pack. P0-SUM requires items 1–9 resolved before *feature* development; this pack treats DR-03/DR-05 as blocking R2 rule implementation and DR-07/DR-12 as blocking real data.
- **Block financial correctness:** DR-03, DR-04, DR-05, DR-10, DR-11, DR-14, DR-23, DR-24, DR-25.
- **Block release:** DR-06, DR-07, DR-12, DR-15, DR-26, DR-28.
