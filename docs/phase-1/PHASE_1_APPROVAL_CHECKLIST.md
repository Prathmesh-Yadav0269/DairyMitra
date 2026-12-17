# DairyMitra — Phase 1 Approval Checklist

- Owner and sole approver: **Prathmesh Yadav.** Status: **R1 EXPLICITLY AUTHORIZED BY OWNER (KICKOFF DIRECTIVE) — R1-M1 SUBMITTED FOR OWNER REVIEW.**
- Planning baseline and all 8 G-A decisions are recorded from Prathmesh Yadav. Under owner-authorized conservative reclassification ([readiness assessment](PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md)), items 2, 5-rounding, and 6 gate **G-B** (R2/R3), while items 8 and 9 gate **G-C** (real data/production). `DR-27` permits `R1-M1` to proceed without audit artifacts if their absence is explicitly documented in the `R1-M1` baseline. Owner Prathmesh Yadav explicitly authorized R1 development at kickoff (§F); no separate written date or signature was executed.
- No application code change, GitHub issue, or deployment exists; PRs #1–#6 are merged, and PR #7 submits the `R1-M1` baseline report for owner review (not merged). Phase 0 status: **DESK RESEARCH COMPLETED — FIELD VALIDATION PENDING**; no field validation or professional legal/CA confirmation has occurred.
- Section B mirrors the gates in [DEVELOPMENT_ROADMAP §1](DEVELOPMENT_ROADMAP.md#1-approval-gates-authoritative), which is authoritative.

## A. Planning baseline (approved by Prathmesh Yadav)

- [x] [PRODUCT_REQUIREMENTS](PRODUCT_REQUIREMENTS.md)
- [x] [SYSTEM_ARCHITECTURE](SYSTEM_ARCHITECTURE.md)
- [x] [BUSINESS_RULES](BUSINESS_RULES.md)
- [x] [UX_WORKFLOWS](UX_WORKFLOWS.md)
- [x] [DEVELOPMENT_ROADMAP](DEVELOPMENT_ROADMAP.md): 5 phases, 13 milestones
- [x] [DECISION_REGISTER](DECISION_REGISTER.md): 29 decisions (8 DECIDED, 21 OPEN), all 20 Phase 0 items mapped
- [x] [GITHUB_ENGINEERING_WORKFLOW](GITHUB_ENGINEERING_WORKFLOW.md)

## B. Decisions and prerequisites

### B1. G-A prerequisites and recorded decisions

| Gate item | Decision | Status | Recorded owner decision / pending action |
|---|---|---|---|
| A1 | Approve Phase 1 planning baseline | **DONE** | Approved by Prathmesh Yadav |
| A2 | DR-01 single vs multi-society | **DECIDED** | Option B — one society initially, tenant-ready architecture using `society_id` |
| A3 | DR-08 business and data role | **DECIDED** | Hosted pilot as initial operating model; legal data-controller/processor responsibilities subject to professional review (DR-12) |
| A4 | DR-09 isolation mechanism | **DECIDED** | Shared database with strict tenant isolation through authorization, repository queries and indexes |
| A5 | DR-10 money type and rounding | **DECIDED** | MongoDB Decimal128 and decimal arithmetic; exact rounding policy remains subject to society rules (DR-03) |
| A6 | DR-11 transactions | **DECIDED** | MongoDB replica set supporting multi-document transactions |
| A7 | DR-22 role model and legacy-role mapping | **DECIDED** | Three canonical roles: `SECRETARY`, `OPERATOR`, `AUDITOR`; legacy-role migration must be explicit ([BUSINESS_RULES §1](BUSINESS_RULES.md#1-roles-and-authority-rules-br-role)) |
| A8 | DR-27 audit artifacts | **DECIDED** | Add sanitized audit report, test results and defect remediation roadmap (exclude secrets, `.env`, DB files, credentials, real farmer data); R1-M1 may proceed without artifacts only if absence is explicitly documented |
| A9 | DR-29 Phase 0 pre-development blockers | **DECIDED** | Preserve stricter Phase 0 pre-development blockers unless individually reviewed and explicitly reclassified with documented reasoning |
| A10 | Reclassified Phase 0 gates + formal R1 authorization | **AUTHORIZED (OWNER KICKOFF)** | Items 2, 5-rounding, 6 reclassified to **G-B**; items 8, 9 reclassified to **G-C** ([readiness assessment](PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md)); `DR-27` `R1-M1` baseline condition documented in [R1_M1_BASELINE_REPORT](R1_M1_BASELINE_REPORT.md); R1 explicitly authorized by owner kickoff directive (§F) |

### B2. Required before a named later milestone (not before R1)

| Milestone or gate | Decisions |
|---|---|
| R2-M1 / G-B | DR-03 (real rate chart, rounding values), DR-04, DR-14, DR-24, DR-05 documents seen |
| R2-M2 | **DR-02 operator visibility of farmer balances (UNRESOLVED, no decision recorded)**, DR-13 |
| R2-M3 | DR-25 |
| R3-M2 | DR-05, DR-23 |
| R3-M3 | DR-15; DR-16 only if bank file is wanted |
| R4-M2 | DR-18 |
| R5-M1 | DR-21, DR-26 |
| G-C before real data | DR-07 (hosting, backup, restore drill), DR-12, DR-28 |
| G-D release | DR-06, DR-15 |

### B3. May remain open

DR-17 (analyser/scale), DR-19 (farmer portal), DR-20 (authorship line in `docs/ARCHITECTURE.md`, your choice).

## C. Facts, assumptions and proposals

### C1. Confirmed owner statements and recorded decisions

- You are the sole owner, decision-maker and author.
- Decisions D1–D7 in the [closure document](../../research/phase-0/PHASE_0_CLOSURE.md).
- Existing application is Python 3.11 + Streamlit + MongoDB 8.2.3; preserve unless evidence demands change.
- Audit reports exist and list defects (your instruction). **Their content has not been seen by this planning work.**
- Phase 1 planning baseline approved; G-A decisions DR-01, DR-08, DR-09, DR-10, DR-11, DR-22, DR-27 and DR-29 recorded in [DECISION_REGISTER](DECISION_REGISTER.md).

### C2. Unverified assumptions (tick only when you confirm)

- [ ] No production or real farmer data exists today
- [ ] A friendly society can provide documents and two observation sessions
- [ ] Hosting budget for real data is available (otherwise real data waits)
- [ ] Local MongoDB is a standalone server, not a replica set (inferred from layout, P0-06)
- [x] R1-M1 independently reproduced DEF-01, DEF-02, DEF-04 rate lookup, DEF-05, DEF-06 compensating-write failure, DEF-07, and DEF-08 under the exact evidence and limitations in [R1_M1_BASELINE_REPORT](R1_M1_BASELINE_REPORT.md); DEF-03 reproduced a concurrent service/audit/history race but **not** a duplicate financial reversal; DEF-04 as-of balance and DEF-06 failed-compensation orphan remain statically observed; DEF-09 is statically observed; DEF-10's fake-database test gap is statically observed and standalone transaction limitation reproduced. These findings do not claim the defects are fixed.

### C3. Proposed (awaiting your decision, not decided)

Persistent idempotency key; ledger-based balances; adjustment-in-current-period for closed-period corrections (DR-25); Streamlit first for counter entry (DR-13); `OPERATOR` balance visibility withheld (`DR-02`); `AUDITOR` masked synthetic-data default (`DR-22`/`DR-12`) with actual PII disabled until approved; legacy migration plan.

### C4. Pending owner decisions

See [DECISION_REGISTER](DECISION_REGISTER.md): 8 G-A decisions are **DECIDED**; 21 decisions remain **OPEN** (including DR-02, DR-03, DR-05, DR-07, DR-12).

## D. Conditions you accept

- [ ] Real data is not entered until G-C is met
- [ ] No legal or regulatory compliance claim until professional confirmation
- [x] R1-M1 baseline verification has been run and reported; this does **not** mean existing application features are fully verified. The 72-test suite passed against `FakeDatabase` / `FakeMongoClient`; real-MongoDB reproduction evidence and all environment limitations are recorded in [R1_M1_BASELINE_REPORT](R1_M1_BASELINE_REPORT.md). Clean Windows installation remains pending / unverified.
- [ ] CI tools are proposals; each installation needs your approval
- [ ] You alone approve and merge financial, security, authorization and database PRs

## E. Audit artifacts to add later (DR-27)

Sanitized only; list in [DECISION_REGISTER §4](DECISION_REGISTER.md#4-dr-27-audit-artifacts). Never add `.env`, database files, credentials, real farmer records, backups or unreviewed raw ZIPs.

## F. Sign-off

R1 Authorization: **AUTHORIZED (OWNER KICKOFF DIRECTIVE)** — Owner Prathmesh Yadav explicitly authorized R1 development in the official R1 kickoff instruction. No separate written date or signature was provided; none is invented here.

Authorized for R1 start: ☑ Yes ☐ With changes ☐ No · Date: (not separately dated) · Signature: (authorized via owner kickoff directive; no separate written signature)
