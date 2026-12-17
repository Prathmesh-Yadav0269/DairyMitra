# DairyMitra — Development Roadmap (Phase 1 Planning)

- Owner and sole author: Prathmesh Yadav · Status: **R1 EXPLICITLY AUTHORIZED (OWNER KICKOFF DIRECTIVE) — R1-M1 SUBMITTED FOR OWNER REVIEW (PR #7).** **No dates or completion promises.** Progress is gated by exit conditions only.
- Naming: **R1–R5** are delivery phases. Not to be confused with Phase 0/Phase 1 planning.
- Totals: **5 phases, 13 milestones.** Issue groups use the label `R<n>-M<m>`; no issues exist yet (PR #7 submits `R1-M1` baseline for owner review).
- Phase 0 status: **DESK RESEARCH COMPLETED — FIELD VALIDATION PENDING** ([closure](../../research/phase-0/PHASE_0_CLOSURE.md)).

## 0. Sequencing changes from the original five phases

| Change | Evidence |
|---|---|
| R1 starts with baseline verification and defect reproduction | Audit reports are not in the repository (DR-27); code was never run in Phase 0 (P0-09 §2.7) |
| Money, `society_id`, transactions and idempotency come in R1, before more modules | P0-06 §2.1, T3–T7 |
| Real society artefacts gate R2 pricing work | P0-SUM unresolved item 2 |
| Existing AI/forecast code frozen until finance is correct; R4 only reviews it | P0-SUM scope-creep risk |

## 1. Approval gates (authoritative)

[PHASE_1_APPROVAL_CHECKLIST §B](PHASE_1_APPROVAL_CHECKLIST.md) mirrors this section. If they differ, this section is wrong and must be fixed in the same PR.

### G-A — before any R1 coding

All 8 G-A decisions are **RECORDED**; R1 development is **AUTHORIZED (OWNER KICKOFF DIRECTIVE)** per [checklist §F](PHASE_1_APPROVAL_CHECKLIST.md#f-sign-off):

| # | Prerequisite | Status | Recorded decision / remaining requirement |
|---|---|---|---|
| A1 | Owner approves Phase 1 planning baseline | **DONE** | Baseline approved by Prathmesh Yadav |
| A2 | DR-01 single vs multi-society | **DECIDED** | Option B: one society initially, tenant-ready architecture using `society_id` |
| A3 | DR-08 business and data role | **DECIDED** | Hosted pilot as initial operating model; legal controller/processor duties subject to professional review (DR-12) |
| A4 | DR-09 tenant isolation mechanism | **DECIDED** | Shared database with strict tenant isolation through authorization, repository queries and indexes |
| A5 | DR-10 money storage type and rounding mechanism | **DECIDED** | MongoDB Decimal128 and decimal arithmetic; exact rounding policy remains subject to society rules (DR-03) |
| A6 | DR-11 transaction approach | **DECIDED** | MongoDB replica set supporting multi-document transactions |
| A7 | DR-22 role model and legacy-role mapping | **DECIDED** | Three canonical roles: `SECRETARY`, `OPERATOR`, `AUDITOR`; legacy-role migration must be explicit |
| A8 | DR-27 audit artifacts | **DECIDED** | Add sanitized audit report, test results and defect remediation roadmap (no secrets, `.env`, DB files, credentials, real farmer data); R1-M1 may proceed without artifacts only if absence is explicitly documented |
| A9 | DR-29 Phase 0 pre-development blockers | **DECIDED** | Preserve stricter Phase 0 pre-development blockers unless individually reviewed and explicitly reclassified with documented reasoning |
| A10 | Reclassified Phase 0 gates + formal R1 authorization | **AUTHORIZED (OWNER KICKOFF)** | Items 2, 5 (rounding), 6 reclassified to **G-B**; items 8, 9 reclassified to **G-C** ([readiness assessment](PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md)). Explicitly authorized by owner kickoff directive in [checklist §F](PHASE_1_APPROVAL_CHECKLIST.md#f-sign-off); no separate written date or signature invented |

### Later gates

- **G-B (before R2-M1 real rules, pricing and anything that encodes a society rule):** one real society's rate chart, bye-laws, slip and books (DR-03, DR-05); observation of two collection sessions. Until then only labelled-synthetic fixtures.
- **G-C (before any real farmer data):** DR-07 backup target and passed restore drill; DR-12 role position taken; DR-28 retention default recorded.
- **G-D (release):** DR-06, DR-15 professional confirmations obtained, or deferral recorded in writing by Prathmesh; DR-26 language review done.

### Decision timing matrix

| When | Decisions |
|---|---|
| Recorded in G-A (DECIDED) | DR-01, 08, 09, 10, 11, 22, 27, 29 |
| Reclassified to G-B under DR-29 (blocks R2-M1/R3-M2) | DR-03, DR-05, commercial rounding policy (item 5), effective-dated rate rules (item 6) |
| Reclassified to G-C under DR-29 (blocks real data / production) | DR-07 (item 8), DR-12 (item 9) |
| Before a named milestone | R2-M1: DR-03, 04, 14, 24 · R2-M2: DR-02, 13 · R2-M3: DR-25 · R3-M2: DR-05, 23 · R3-M3: DR-15, 16 (if bank file wanted) · R4-M2: DR-18 · R5-M1: DR-21, 26 |
| Before real data / release (G-C, G-D) | DR-06, 07, 12, 15, 28 |
| May stay open (no current milestone depends on them) | DR-17, 19 (deferred past R5), DR-20 (any time; owner choice) |

The operator-balance decision (R2-M2 row) is **not** a G-A item. It stays unresolved, and no screen or permission exposes farmer balances to operators until it is decided (BR-ROLE-04).

## 2. Reclassified Phase 0 "must resolve before development" blockers (DR-29)

P0-SUM classifies items 1–9 "must resolve before development". **Owner decision (DR-29):** preserve stricter Phase 0 blockers unless individually reviewed and explicitly reclassified with documented reasoning. Under owner authorization of conservative milestone gates ([PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS](PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md)):

| P0 item | Original class | Linked DR | Reclassified gate / status |
|---|---|---|---|
| 1 scope (customer, state, single vs multi) | Must resolve before development | DR-01 | **RESOLVED** (D1 + DR-01 Option B) |
| 2 one real society's rate chart, bye-laws, slip, books | Must resolve before development | DR-03, DR-05 | **G-B** — blocks R2-M1/R3-M2; R1 builds configurable schema on synthetic fixtures only |
| 3 operator and data-role model | Must resolve before development | DR-08, DR-22 | **RESOLVED** (DR-08 hosted pilot, DR-22 3 roles; legal role details under item 9; AUDITOR PII OPEN) |
| 4 tenancy model | Must resolve before development | DR-09 | **RESOLVED** (DR-09 shared DB + `society_id`) |
| 5 money storage and rounding | Must resolve before development | DR-10, DR-03 | **PARTIAL / G-B** — Decimal128 **RESOLVED** for R1; commercial rounding policy **G-B** before R2/R3 |
| 6 effective-dated rate model and override rule | Must resolve before development | DR-03 | **G-B** — R1 builds schema/date-lookup plumbing; pricing rules blocked until R2-M1 |
| 7 transaction approach | Must resolve before development | DR-11 | **RESOLVED** (DR-11 replica set + transactions) |
| 8 backup target and restore drill | Must resolve before development (before real data) | DR-07 | **G-C** — blocks real data / production; R1 uses synthetic data only |
| 9 DPDP role and processor contract | Must resolve before development of production use | DR-12 | **G-C** — blocks real data / production; R1 implements privacy-by-design on synthetic data |

Consequently, **R1 is EXPLICITLY AUTHORIZED (OWNER KICKOFF DIRECTIVE)** for technical foundations on synthetic data only (no real farmer data, no production pricing, no production deployment), as recorded in [checklist §F](PHASE_1_APPROVAL_CHECKLIST.md#f-sign-off). `R1-M1` baseline and defect reproduction findings are submitted in PR #7 for owner review.

## 3. R1 — Foundation, Architecture and Security

Objective: make the base correct and safe before features.

| M | Milestone | Depends on | Deliverables | Acceptance criteria |
|---|---|---|---|---|
| R1-M1 | Baseline and defect reproduction | G-A | Clean Windows install from README; run existing tests; failing tests on real MongoDB for DEF-01..DEF-10 where reproducible; baseline report recording the absence of external audit artifacts (DR-27) and classifying each DEF as *reported*, *statically observed*, *reproduced*, or *independently verified* | Audit-artifact absence documented; each DEF has a recorded status with evidence (none claimed reproduced without test evidence); baseline test results published as run |
| R1-M2 | Platform foundations | R1-M1 | `src/domain/money.py`; Decimal128 schema validators; `society_id` plumbing; replica-set dev setup and transaction helper; `idempotency_keys`; `entry_revisions`; `ledger_entries`; lockfile and Python pin; migration framework; real-MongoDB CI job | Schema rejects non-decimal money; cross-society access test passes; atomicity fault-injection test leaves no partial writes; duplicate-submit test returns one record; clean install from lockfile passes |
| R1-M3 | Security and roles | R1-M2 | Role model per DR-22 (`SECRETARY`, `OPERATOR`, deny-by-default `AUDITOR` with masked synthetic views; actual PII access disabled until owner approves scope); assignments; session revocation; step-up auth; secret scan; append-only DB role; backup script and synthetic restore drill | RBAC matrix tests pass at service level; `AUDITOR` PII access disabled by default; revoked sessions fail; synthetic restore drill passes on a copy; no secret found by scan |

Tests: unit (money, domain), integration (real MongoDB), security (RBAC matrix, `$`-key injection), concurrency (payments, cancels), regression (existing 20 test files adapted); manual: restore drill, clean-venv install. Exit: PRs approved by Prathmesh; no float in money schema; every money write goes through the transaction helper. Risks: replica-set hosting; legacy-role mapping (DR-22); unknown existing data (assumed none, unconfirmed).

## 4. R2 — Farmer and Milk Operations

| M | Milestone | Depends on | Deliverables | Acceptance criteria |
|---|---|---|---|---|
| R2-M1 | Farmers and effective-dated rates | R1 exit; G-B for real rules; DR-03, 04, 14, 24 | Farmer register with revisions; `rate_charts`; `rate_engine`; rate snapshot on collection | FR-FARM-01/02, FR-RATE-01..04 pass; golden values from the real chart (or marked synthetic if G-B unmet, in which case no real-rule claim is made) |
| R2-M2 | Operator collection workflow | R2-M1; DR-02, 13 | Operator entry screen, assignments, idempotent save with persistent key, flag-for-review | FR-ROLE-02, FR-MILK-01..03 pass; browser E2E of operator entry incl. forced reruns and double click yields one record |
| R2-M3 | Secretary review, correction, cancellation | R2-M2; DR-25 | Review screen, revisions, reversal ledger, recalculation, closed-period policy | FR-MILK-04/05, FR-AUD-01, FR-CALC-01 pass; every case in [BUSINESS_RULES §7](BUSINESS_RULES.md#7-recalculation-d7) tested |

Tests: golden-value unit; integration; RBAC; concurrency (correct vs cancel); browser E2E (tool proposed in [workflow §5](GITHUB_ENGINEERING_WORKFLOW.md#5-ci-quality-gates)); manual Marathi review with a society user. Exit: owner approval; observation feedback recorded. Risks: real chart unlike linear formula; Streamlit entry speed (DR-13).

## 5. R3 — Inventory, Payments and Financial Management

| M | Milestone | Depends on | Deliverables | Acceptance criteria |
|---|---|---|---|---|
| R3-M1 | Feed inventory and sales | R2 exit | Stock movements, purchases, operator feed issue, correction with reversal | FR-FEED-01..03 pass; stock never negative under 20-way concurrent sales |
| R3-M2 | Payments, advances, deductions | R3-M1; G-B; DR-05, 23 | Ledger balances without truncation; capped atomic payments; advance/deduction rules | FR-ACC-01/02, FR-PAY-01..03 pass; concurrent double payment: one succeeds; double cancel: one reversal |
| R3-M3 | Billing periods and reports | R3-M2; DR-15; DR-16 only if bank file wanted | Periods, statements, stale handling, reconciliation, exports, slips | FR-BILL-01/02, FR-RPT-01/02 pass; ledger = records = report totals on a 10,000-record fixture |

Tests: unit; integration; 20-way concurrency; fault injection mid-transaction; browser E2E month-end; manual month-end rehearsal on a society copy. Exit: independent financial review recorded and approved by Prathmesh. Risks: deduction order, tax rules, bank file unknown.

## 6. R4 — Data Intelligence, Analytics and Advanced AI

Proposal: review and harden only (DR-18). Existing forecast math may use floats for estimates; results never write back to money fields.

| M | Milestone | Depends on | Deliverables | Acceptance criteria |
|---|---|---|---|---|
| R4-M1 | Analytics on ledger | R3 exit | Analytics re-pointed to ledger/active records, no hidden limits | Totals reconcile with ledger; operators cannot see analytics |
| R4-M2 | Forecast/AI review | R4-M1; DR-18; real data volume | Keep, narrow or retire forecasts and advice; labels advisory | No auto-execution; 14-day minimum history gate retained (EXISTING); owner decision recorded |

Tests: unit; integration; regression; manual review.

## 7. R5 — Integration, QA and Release Preparation

| M | Milestone | Depends on | Deliverables | Acceptance criteria |
|---|---|---|---|---|
| R5-M1 | Integration and QA | R4 exit; DR-21, 26 | Full browser E2E, security review, performance check, accessibility checklist, localization audit | No open critical/high defects; en/hi/mr keys complete; NFR-PERF-01 measured |
| R5-M2 | Release preparation | R5-M1; G-C; G-D | Production hosting per DR-07, backup monitoring, runbook, pilot under written agreement, release checklist | Restore drill within the last 30 days; professional confirmations recorded or deferral signed; owner signs release checklist |

Tests: full regression, E2E, security, load at society scale (about 400 entries/day, P0-06 estimate), manual pilot checklist.

## 8. Roadmap-wide rules

- A milestone starts only when its dependencies are met and listed decisions are resolved, or the owner has accepted a stated safe default in writing.
- Changes to rules or schema update [BUSINESS_RULES](BUSINESS_RULES.md) and [SYSTEM_ARCHITECTURE](SYSTEM_ARCHITECTURE.md) in the same PR.
- Process: [GITHUB_ENGINEERING_WORKFLOW](GITHUB_ENGINEERING_WORKFLOW.md). Decisions: [DECISION_REGISTER](DECISION_REGISTER.md).
