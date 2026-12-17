# DairyMitra — Phase 1 Approval Checklist

- Owner and sole approver: **Prathmesh.** Status: **awaiting owner review; not approved.** Nothing is approved until you tick and date it.
- No implementation, issue, PR or merge exists. Phase 0 status: **DESK RESEARCH COMPLETED — FIELD VALIDATION PENDING**; no field validation or professional legal/CA confirmation has occurred.
- Section B mirrors the gates in [DEVELOPMENT_ROADMAP §1](DEVELOPMENT_ROADMAP.md#1-approval-gates-authoritative), which is authoritative.

## A. Read and accept

- [ ] [PRODUCT_REQUIREMENTS](PRODUCT_REQUIREMENTS.md)
- [ ] [SYSTEM_ARCHITECTURE](SYSTEM_ARCHITECTURE.md)
- [ ] [BUSINESS_RULES](BUSINESS_RULES.md)
- [ ] [UX_WORKFLOWS](UX_WORKFLOWS.md)
- [ ] [DEVELOPMENT_ROADMAP](DEVELOPMENT_ROADMAP.md): 5 phases, 13 milestones
- [ ] [DECISION_REGISTER](DECISION_REGISTER.md): 29 decisions, all 20 Phase 0 items mapped
- [ ] [GITHUB_ENGINEERING_WORKFLOW](GITHUB_ENGINEERING_WORKFLOW.md)

## B. Decisions and prerequisites

### B1. Required before any R1 coding (gate G-A)

| Gate item | Decision | Proposal (not decided) | Your decision |
|---|---|---|---|
| A1 | Approve this pack (section F) | — | |
| A2 | DR-01 single vs multi-society | single society per deployment, tenant-ready | |
| A3 | DR-08 business and data role | hosted by you for a pilot | |
| A4 | DR-09 isolation mechanism | shared collections with `society_id` | |
| A5 | DR-10 money type and rounding mechanism | Decimal128; rounding as explicit policy object | |
| A6 | DR-11 transactions | replica set and transactions | |
| A7 | DR-22 role model and legacy-role mapping | SECRETARY, OPERATOR, AUDITOR; legacy mapping per [BUSINESS_RULES §1](BUSINESS_RULES.md#1-roles-and-authority-rules-br-role) | |
| A8 | DR-27 audit artifacts | add sanitized artifacts, or state R1-M1 proceeds without them | |
| A9 | DR-29 reading of the Phase 0 "before development" gate | R1 = technical foundations only | |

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

### C1. Confirmed owner statements (from your instructions in this project)

- You are the sole owner, decision-maker and author.
- Decisions D1–D7 in the [closure document](../../research/phase-0/PHASE_0_CLOSURE.md).
- Existing application is Python 3.11 + Streamlit + MongoDB 8.2.3; preserve unless evidence demands change.
- Audit reports exist and list defects (your instruction). **Their content has not been seen by this planning work.**

### C2. Unverified assumptions (tick only when you confirm)

- [ ] No production or real farmer data exists today
- [ ] A friendly society can provide documents and two observation sessions
- [ ] Hosting budget for real data is available (otherwise real data waits)
- [ ] Local MongoDB is a standalone server, not a replica set (inferred from layout, P0-06)
- [ ] Reported defects DEF-01..DEF-10 are as described in the audit reports (none independently reproduced)

### C3. Proposed (awaiting your decision, nothing is decided)

Single society with `society_id`; Decimal128; replica set and transactions; persistent idempotency key; ledger-based balances; role set SECRETARY/OPERATOR/AUDITOR; adjustment-in-current-period for closed-period corrections; Streamlit first for counter entry.

### C4. Pending owner decisions

See [DECISION_REGISTER](DECISION_REGISTER.md). All 29 are OPEN.

## D. Conditions you accept

- [ ] Real data is not entered until G-C is met
- [ ] No legal or regulatory compliance claim until professional confirmation
- [ ] Existing code is "claimed implemented, unverified" until R1-M1 runs it
- [ ] CI tools are proposals; each installation needs your approval
- [ ] You alone approve and merge financial, security, authorization and database PRs

## E. Audit artifacts to add later (DR-27)

Sanitized only; list in [DECISION_REGISTER §4](DECISION_REGISTER.md#4-dr-27-audit-artifacts). Never add `.env`, database files, credentials, real farmer records, backups or unreviewed raw ZIPs.

## F. Sign-off

Approved for R1 start: ☐ Yes ☐ With changes ☐ No · Date: ________ · Signature: Prathmesh
