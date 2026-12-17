# DairyMitra — Phase 0 Closure

- Project: DairyMitra · Owner and sole author: Prathmesh
- Date: 2026-12-18
- Basis: existing documents 01–09 and `PHASE_0_EXECUTIVE_SUMMARY.md` in `research/phase-0/` (merged to `main` via PR #1). No new research was done for this closure. Existing documents are unchanged.

## Official status

**DESK RESEARCH COMPLETED — FIELD VALIDATION PENDING**

> [!IMPORTANT]
> No field validation has occurred: no society documents were obtained and no users were interviewed or observed. No professional (legal, CA) confirmation has been obtained. Everything marked REQUIRES SOCIETY VALIDATION or REQUIRES PROFESSIONAL CONFIRMATION in docs 01–09 remains so.

## 1. Confirmed product decisions

| # | Decision |
|---|---|
| D1 | First customer: village-level dairy cooperative society in Maharashtra. |
| D2 | Primary user: society secretary. |
| D3 | Supporting users: operators working under the secretary. |
| D4 | Operators perform assigned daily milk and feed entries. |
| D5 | Secretary supervises, reviews, corrects and cancels operator entries. |
| D6 | Every correction or cancellation preserves an immutable audit trail: original value, updated value, actor, timestamp and reason. |
| D7 | Financially consequential changes trigger appropriate recalculation. |

These decisions are owner decisions. They resolve the scope part of unresolved item 1 (first customer type and state). Single versus multi-society is not recorded here and stays open under item 1.

## 2. Research completed (desk only)

| Doc | Topic |
|---|---|
| 01 | Indian dairy industry; evidence grading; source register S1–S20 |
| 02 | Dairy cooperative workflows |
| 03 | Business rules and calculations |
| 04 | Existing dairy ERP comparison |
| 05 | Legal, regulatory and compliance |
| 06 | Technical stack feasibility (static read of repo, nothing executed) |
| 07 | User experience and accessibility |
| 08 | Hosting and deployment |
| 09 | Research gaps, conflicts and validation questions |
| Summary | `PHASE_0_EXECUTIVE_SUMMARY.md` with final decision report |

## 3. Primary sources verified (as recorded in doc 01 and the summary)

Read in full or in part and graded A. Vendor pages are vendor claims only.

- DPDP Act 2023 (S18) and DPDP Rules 2025, G.S.R. 846(E) (S19); PIB release (S1).
- NDDB "The Anand Pattern" (S17); NDDB home and procurement-infrastructure pages (S15, S20; weak evidence).
- Streamlit Community Cloud docs (S2–S5).
- MongoDB docs: Atlas Free limits, transactions, pricing, monetary data, backups, multi-tenancy (S6–S11).
- Vendor and aggregator pages: EasyDairyERP, Amul AMCS, Techjockey (S12–S14; claims and listings only).
- DairyMitra repo, commit 8bb57d6, static read (S16).

Not retrieved as primary text: FSSAI Regulations, Maharashtra Co-operative Societies Act and Rules, CBIC GST notifications, Income Tax Act sections, NDDB/Ministry statistics, CERT-In directions, WCAG 2.2 (doc 09 §2).

## 4. Remaining legal and technical uncertainties

Legal / regulatory (REQUIRES PROFESSIONAL CONFIRMATION unless noted):
- DPDP role of the society (fiduciary) versus DairyMitra (processor); processor contract.
- GST on cattle feed (secondary sources only: nil under Notification 10/2025-CT(Rate)); CA must confirm.
- FSSAI minimum FAT/SNF for cow and buffalo milk (C3, open; sources conflict).
- Maharashtra statutory register formats, bye-laws and registrar circulars on electronic books.
- Record retention periods; income-tax cash-payment flags.
- Number of societies and members (C4, open).

Technical:
- Tenancy model; no tenant concept in current code.
- Money stored as floats; type and rounding policy undecided.
- Rate lookup takes no date; backdated entries may be mispriced (ASSUMPTION, needs targeted check).
- No database transactions; approach undecided.
- Audit logs not immutable in current code (relevant to D6).
- Backup and restore undefined and untested.
- Tests run on an in-memory fake; application and tests were not run.
- Streamlit resource limits (C2) and Atlas ops-per-second limits unverified.
- CLR-to-SNF formula (C6): society or union must name it.
- Counter-entry UX under Streamlit unproven; offline behaviour unknown.
- Documentation inconsistencies C8 (phases complete) and C9 (authorship line in `docs/ARCHITECTURE.md`); both for Prathmesh, untouched.

## 5. Society documents and interviews still required

Documents (from one real Maharashtra village society; anonymised acceptable):
- Rate chart or formula, and rate-change history.
- Bye-laws and union-issued forms.
- Milk slip, registers, books of account, bill and deduction formats.
- Last audit observations and statutory reports required by registrar or union.
- Bank payment file format, if any.

Interviews and observation (doc 09 §3, 36 questions; priority: 6, 12–14, 17–18, 24–25, 27, 30–34):
- Secretary: pricing, rounding, billing cycle, deductions, advances, audit, corrections.
- Operators: counter workflow, measuring method, errors, connectivity, devices, language.
- Observation of at least two collection sessions.
- Professionals: CA and lawyer questions in doc 05 §10.

## 6. The 20 unresolved items and existing classifications

Source: Final Decision Report in `PHASE_0_EXECUTIVE_SUMMARY.md`. Classifications unchanged.

| # | Item | Class |
|---|---|---|
| 1 | First customer type, state, single versus multi-society | Must resolve before development |
| 2 | One real society's rate chart, bye-laws, slip and books | Must resolve before development |
| 3 | Operator and data-role model (hosted service versus society-run) | Must resolve before development |
| 4 | Tenancy model | Must resolve before development |
| 5 | Money storage type and rounding policy | Must resolve before development |
| 6 | Effective-dated rate model and manual-override rule | Must resolve before development |
| 7 | Transaction approach (replica set or compensating entries) | Must resolve before development |
| 8 | Backup target and restore drill | Must resolve before development (before any real data) |
| 9 | DPDP role and processor contract | Must resolve before development of production use |
| 10 | Offline or connectivity strategy and entry UI | Can resolve during development (after observation) |
| 11 | FSSAI minimum values and the society's acceptance limits | Can resolve during development (do not hardcode) |
| 12 | Maharashtra statutory register formats and electronic books | Can resolve during development |
| 13 | GST code and rates for feed, income-tax cash flags | Can resolve during development (configurable fields) |
| 14 | Bank payment file format | Can resolve during development |
| 15 | Production hosting vendor and quotes | Can defer to a later milestone |
| 16 | Analyser and scale integration | Can defer to a later milestone |
| 17 | AI and forecasting position | Can defer to a later milestone |
| 18 | Farmer portal or app | Can defer to a later milestone |
| 19 | Documentation phase and authorship line in `docs/ARCHITECTURE.md` | Can resolve during development (Prathmesh's decision; untouched) |
| 20 | WCAG and accessibility references | Can defer to a later milestone |

Item 1 note: D1 fixes customer type and state. Single versus multi-society remains open.

## 7. Closure statement

Desk research is complete and published. Field validation and professional confirmation are pending. Per the existing summary, feature development should not begin until items 1–9 are resolved. This document does not start Phase 1.

## 8. Phase 0 Blocker Closure Addendum (2026-12-18)

- **Owner G-A decisions recorded:** items 1 (`DR-01`), 3 (`DR-08`, `DR-22`; legal role details under item 9), 4 (`DR-09`), and 7 (`DR-11`) are resolved. Item 5 technical storage (`DR-10` Decimal128) is resolved.
- **Conservative milestone-gate reclassification (owner-authorized under `DR-29`):**
  - Items 2 (`DR-03`, `DR-05`), 5-rounding (`DR-03`), and 6 (`DR-03`) are reclassified from global pre-development blockers to mandatory gate **G-B** before R2 pricing / R3 billing implementation.
  - Items 8 (`DR-07`) and 9 (`DR-12`) are reclassified to mandatory gate **G-C** before any real farmer data or production use.
  - Historical findings and original Phase 0 classifications remain preserved above; no external validation has occurred.
- **Full readiness assessment:** [PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS](../../docs/phase-1/PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md) — **BLOCKER RECLASSIFICATION DOCUMENTED — R1 READY FOR EXPLICIT OWNER AUTHORIZATION.**
