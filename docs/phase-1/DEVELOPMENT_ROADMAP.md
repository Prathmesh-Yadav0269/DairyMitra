# DairyMitra — Development Roadmap (Phase 1 Planning)

- Owner and sole author: Prathmesh · Status: **PROPOSED — not approved.** **No dates or completion promises.** Progress is gated by exit conditions only.
- Naming: **R1–R5** are delivery phases (the original five-phase direction, refined). Not to be confused with Phase 0/Phase 1 planning.
- Totals: **5 phases, 13 milestones.** Issues are grouped by milestone label (`R1-M1` …); none are created yet.

## 0. Sequencing changes from the original five phases (evidence-based)

| Change | Evidence |
|---|---|
| R1 begins with baseline verification and defect reproduction | Audit reports absent from repo; code never run during Phase 0 (P0-09 §2.7) |
| Money, tenancy field, transactions and idempotency move into R1, before more modules | P0-06 §2.1, T3–T7: retrofit cost grows per module |
| Maharashtra society artefacts gate R2 rule work | P0-SUM item 2, [CLOSURE](../../research/phase-0/PHASE_0_CLOSURE.md) |
| Existing AI/forecast code (Phase 4 in README) frozen until finance is correct; R4 only hardens it | P0-SUM scope-creep risk |

## 1. Global dependencies and gates

- **G-A (before any R1 coding):** owner approves this pack ([checklist](PHASE_1_APPROVAL_CHECKLIST.md)); DR-01, DR-09, DR-10, DR-11, DR-22 decided.
- **G-B (before R2 rate/pricing implementation):** one real society's rate chart, bye-laws, slip and books (DR-03, DR-05); observation of two sessions.
- **G-C (before any real farmer data):** DR-07 backup target and restore drill passed; DR-12 position taken.
- **G-D (release):** DR-06, DR-15 professional confirmations obtained or consciously deferred in writing by Prathmesh.

## 2. R1 — Foundation, Architecture and Security

Objective: make the base correct and safe before features. Scope: baseline, money, tenancy, transactions, idempotency, RBAC, audit, reproducible build.

| M | Milestone | Deliverables | Issue group |
|---|---|---|---|
| R1-M1 | Baseline and defect reproduction | Clean install on Windows from README; run existing tests; reproduce DEF-01..10 with failing tests on real MongoDB; written baseline report | `R1-M1` |
| R1-M2 | Platform foundations | `src/domain/money.py` (Decimal128); `society_id` everywhere; replica-set dev setup and transaction helper; idempotency; `entry_revisions`, `ledger_entries`; lockfile and Python pin; migrations framework; real-MongoDB CI job | `R1-M2` |
| R1-M3 | Security and roles | Secretary/Operator roles and assignments; session revocation; step-up auth; secret scan; audit append-only DB role; backup/restore script and drill | `R1-M3` |

Dependencies: G-A; R1-M2 after R1-M1. Acceptance (milestone level): all DEF tests either fixed or recorded as not-reproducible with evidence; integration suite green on real MongoDB; schema validators reject floats; cross-society access test green; restore drill passes on test data. Required tests: unit (money, domain), integration (real MongoDB), security (RBAC matrix, injection), concurrency (payments, cancels), regression (existing 20 test files adapted). Manual: restore drill, clean-venv install. Exit: R1 PR set approved by Prathmesh; no float in money schema; transaction path used by all money writes. Risks: replica-set hosting (DR-11/DR-07); migration of any existing data (DR-27/assumption none). Decisions: DR-01, 09, 10, 11, 22, 07.

## 3. R2 — Farmer and Milk Operations

| M | Milestone | Deliverables | Issue group |
|---|---|---|---|
| R2-M1 | Farmers and effective-dated rates | Farmer register with revisions; `rate_charts` versions; `rate_engine`; snapshot on collection; chart per real society method | `R2-M1` |
| R2-M2 | Operator collection workflow | Operator Today's Entry (milk), assignments, idempotent save, flag-for-review, session rules | `R2-M2` |
| R2-M3 | Secretary review, correction, cancellation | Review screen, revisions, reversal ledger, recalculation, closed-period policy | `R2-M3` |

Dependencies: R1 exit; G-B for R2-M1 real chart (use anonymised sample or clearly synthetic golden data until then, labelled). Acceptance: all FR-RATE, FR-MILK, FR-AUD-01, FR-CALC-01 criteria; recalculation tests from [BUSINESS_RULES §7](BUSINESS_RULES.md#7-recalculation-d7) all pass. Tests: unit golden values; integration; RBAC; concurrency (correct vs cancel); browser E2E of operator entry and secretary correction (tool proposed in [workflow §5](GITHUB_ENGINEERING_WORKFLOW.md#5-ci-quality-gates)); manual: Marathi review with a society user. Exit: owner approval; observed-session feedback recorded. Risks: real chart unlike linear formula; Streamlit entry speed (DR-13). Decisions: DR-02, 03, 04, 13, 24, 25.

## 4. R3 — Inventory, Payments and Financial Management

| M | Milestone | Deliverables | Issue group |
|---|---|---|---|
| R3-M1 | Feed inventory and sales | Stock movements, purchases, operator feed issue, correction with reversal | `R3-M1` |
| R3-M2 | Payments, advances, deductions | Ledger-based balances (no truncation), capped atomic payments, advance/deduction rules per society | `R3-M2` |
| R3-M3 | Billing periods and reports | Periods, statements, stale handling, reconciliation reports, exports and slips | `R3-M3` |

Dependencies: R2 exit; G-B bye-law/payment practice inputs (DR-05, DR-23). Acceptance: FR-FEED, FR-ACC, FR-PAY, FR-BILL, FR-RPT-01/02; reconciliation: ledger = records = report totals on a 10,000-record fixture. Tests: unit, integration, concurrency (20-way payment), fault injection mid-transaction, E2E secretary month-end, manual month-end rehearsal with a society copy. Exit: financial-code review done by independent reviewer and approved by Prathmesh. Risks: unknown deduction order, tax rules (DR-15), bank file (DR-16). Decisions: DR-05, 15, 16, 23, 25.

## 5. R4 — Data Intelligence, Analytics and Advanced AI

Position: **proposal — hardening, not expansion** (DR-18, DR-19 deferred).

| M | Milestone | Deliverables | Issue group |
|---|---|---|---|
| R4-M1 | Analytics on ledger | Re-point analytics to ledger/active records; no truncation; operator exclusion | `R4-M1` |
| R4-M2 | Forecast/AI review | Keep forecasts advisory; minimum-history gate (EXISTING 14 days); evaluation on real data only; decide keep/retire | `R4-M2` |

Dependencies: R3 exit and real data volume. Acceptance: analytics totals reconcile with ledger; no auto-execution; forecasts labelled advisory. Tests: unit, integration, regression; manual review. Exit: owner decision on AI scope. Risks: insufficient data; heavy dependencies (DEF-09). Decisions: DR-18, 19.

## 6. R5 — Integration, QA and Release Preparation

| M | Milestone | Deliverables | Issue group |
|---|---|---|---|
| R5-M1 | Integration and QA | Full browser E2E suite, security review, performance check, accessibility checklist, localization audit | `R5-M1` |
| R5-M2 | Release preparation | Production hosting setup per DR-07, backup monitoring, runbook, pilot with one society under written agreement, release checklist | `R5-M2` |

Dependencies: R4 exit; G-C, G-D. Acceptance: all M requirements pass; no open critical/high defects; restore drill within last 30 days; professional confirmations recorded. Tests: full regression, E2E, security, load at society scale (≈400 entries/day, P0-06 estimate), manual pilot checklist. Exit: owner signs release checklist. Risks: hosting cost, legal items, adoption (P0-04). Decisions: DR-06, 07, 12, 15, 17, 21.

## 7. Roadmap-wide rules

- Milestone starts only when dependencies and listed decisions are RESOLVED or the milestone states a safe default and owner accepts it.
- Any change to rules in [BUSINESS_RULES](BUSINESS_RULES.md) or schema in [SYSTEM_ARCHITECTURE](SYSTEM_ARCHITECTURE.md) updates those documents in the same PR.
- Process: [GITHUB_ENGINEERING_WORKFLOW](GITHUB_ENGINEERING_WORKFLOW.md).
