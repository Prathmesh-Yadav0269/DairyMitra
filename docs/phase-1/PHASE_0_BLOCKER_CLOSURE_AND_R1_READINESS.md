# DairyMitra — Phase 0 Blocker Reclassification & R1 Readiness Assessment

> [!NOTE]
> **Rev 2.1 Notice (CLOSED — OWNER APPROVED, 2026-12-18):** All Phase 0 blocker reclassifications (`G-B`, `G-C`, `DR-29`) and unresolved permission defaults (`DR-02`, `AUDITOR` PII) in this historical assessment remain **intact and preserved** in Phase 1 Rev 2.1 ([PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md)). Only legacy technical stack references (MongoDB `Decimal128`, replica set, Atlas Free, Streamlit Cloud) are superseded by `DR-30` (React + TS, Node.js + TS, Fastify, Prisma, single PostgreSQL DB, permanent ₹0 budget via already-owned local hardware and `G-C-HW` prerequisites); see [PHASE_1_REVISION_SUMMARY.md](PHASE_1_REVISION_SUMMARY.md) and [HOSTING_AND_ZERO_BUDGET_FEASIBILITY.md](HOSTING_AND_ZERO_BUDGET_FEASIBILITY.md).

- Owner and sole author: Prathmesh Yadav · Date: 2026-12-18 · Status: **Historical Rev 1 record preserved; superseded stack items tracked in Rev 2.**
- Basis: `origin/main` (`ef19a1b`), [PHASE_0_CLOSURE](../../research/phase-0/PHASE_0_CLOSURE.md), Phase 0 docs 01–09, Phase 1 pack (`docs/phase-1/`).
- Owner authorization basis: Prathmesh Yadav explicitly authorized proceeding with conservative milestone-gate recommendations where a documented later gate can safely replace a global pre-development gate, without supplying real society documents, rate charts, bye-laws, interviews, or external evidence for this planning exercise. **DR-29 remains active** as a safeguard against silently bypassing unresolved blockers.
- **No external validation claimed:** actual society practices, legal requirements, hosting safeguards, and commercial policies have **not** been externally validated. Readiness documentation is **not** authorization to implement.

## 1. Preserved G-A owner decisions (unchanged)

- `DR-01`: Option B — one society initially, tenant-ready architecture using `society_id`.
- `DR-08`: Hosted pilot operating model; legal controller/processor responsibilities require professional review.
- `DR-09`: Shared database with strict tenant isolation through authorization, repository queries and indexes.
- `DR-10`: `Decimal128` persistence and decimal arithmetic; exact rounding policy must follow validated society rules.
- `DR-11`: Replica-set-backed multi-document transactions, combined with idempotency, conditional updates and audit.
- `DR-22`: Canonical roles `SECRETARY`, `OPERATOR` and `AUDITOR`; legacy-role migration must be explicit.
- `DR-27`: Sanitized audit artifacts in scope (exclude secrets, `.env`, DB files, credentials, real farmer data); R1-M1 may proceed without artifacts only if absence is explicitly documented.
- `DR-29`: Preserve stricter Phase 0 pre-development blockers unless individually reviewed and explicitly reclassified with documented rationale.

## 2. Reclassified Phase 0 blockers (under DR-29)

### Item 2 — One real society's rate chart, bye-laws, slip and books (`DR-03`, `DR-05`)
- **Original classification:** Must resolve before development.
- **New milestone gate:** Mandatory gate **G-B** before **R2** pricing (`R2-M1`) and **R3** billing/deduction/approval (`R3-M2`) implementation.
- **Owner authorization basis:** Conservative reclassification authorized under DR-29.
- **Rationale:** R1 builds technical foundations only (tenancy, Decimal128, transactions, idempotency, audit, RBAC) using synthetic fixtures; no society-specific pricing or bye-law rule is encoded in R1.
- **R1 allowed:** Configurable pricing and society-policy structures (`rate_engine` interfaces, configurable `rounding_policy`, `societies` settings schema) tested with clearly labelled synthetic fixtures.
- **Prohibited:** Inventing a universal Indian dairy rate chart or society bye-laws; activating production pricing based on invented sample values.
- **Acceptance criteria & evidence for G-B:** Validated society configuration (rate chart/formula, bye-laws, slip/register formats, deduction/approval authority) and explicit owner acceptance before R2-M1/R3-M2 coding.

### Item 5 — Money storage type and rounding policy (`DR-10`, `DR-03`)
- **Original classification:** Must resolve before development.
- **New milestone gate:** Technical storage (`Decimal128` + `Decimal`) is **RESOLVED for R1** (`DR-10`). Commercial rounding policy is reclassified to mandatory gate **G-B** before **R2** pricing (`R2-M1`) and **R3** billing/payment calculations (`R3-M2`/`R3-M3`).
- **Owner authorization basis:** `DR-10` + conservative reclassification under DR-29.
- **Rationale:** Exact decimal storage and arithmetic are architectural invariants independent of society rounding choices, whereas rounding points (rate, entry, day, bill), mode, and scale are society commercial rules (P0-03 §1.3).
- **R1 allowed:** Implement `Decimal128` persistence, `decimal.Decimal` arithmetic (`src/domain/money.py`), and a configurable `rounding_policy` object explicitly distinguishing **internal precision**, **calculation precision**, **persisted precision**, and **displayed rounding**.
- **Prohibited:** Silently assuming existing `ROUND_HALF_UP` (2 dp) behavior is the approved commercial rule; enabling production billing or payment calculations without society-specific rounding confirmation.
- **Acceptance criteria & evidence for G-B:** Confirmed commercial `rounding_policy` (points, mode, scale) and golden-value reconciliation tests before R2/R3 billing and payment enablement.

### Item 6 — Effective-dated rate model and manual-override rule (`DR-03`)
- **Original classification:** Must resolve before development.
- **New milestone gate:** Mandatory gate **G-B** before **R2** pricing (`R2-M1`) and correction (`R2-M3`) implementation.
- **Owner authorization basis:** Conservative reclassification authorized under DR-29.
- **Rationale:** Schema and date-lookup plumbing can be designed in R1 without hardcoding unvalidated pricing methods or override rules.
- **R1 allowed:** Architecture and data model for effective-dated, versioned `rate_charts` and `rate_snapshot`.
- **Prohibited:** Implementing or activating final society pricing rules without validated society inputs; applying today's rate retroactively without an explicit approved rule.
- **Acceptance criteria & evidence for G-B:** Rate effective dates, historical calculation behavior, override authority, mandatory reasons, and audit history specified and accepted before R2 pricing implementation.

### Item 8 — Backup target and restore drill (`DR-07`)
- **Original classification:** Must resolve before development (before any real data).
- **New milestone gate:** Mandatory gate **G-C** before **any real farmer data or production use** (not a blocker to isolated R1 development on synthetic data).
- **Owner authorization basis:** Conservative reclassification authorized under DR-29 (matches Phase 0's own "before any real data" scope).
- **Rationale:** Synthetic/test R1 development carries no real farmer data risk; production hosting and restore drills require target environment provisioning.
- **Hosting & backup assessment:** Permanent free production hosting is **not** feasible: Streamlit Community Cloud sleeps after 12 h idle (P0-S2) and Atlas Free has private-preview-only backups, no private endpoints, and 30-day idle pause (P0-S6). Recommended production target: managed paid MongoDB replica set (e.g., Atlas Flex/Dedicated) or self-managed replica set with off-site encrypted backups.
- **R1 allowed:** Isolated R1 development on synthetic/test data; backup/restore script tooling and dry-run testing on synthetic data (`R1-M3`).
- **Prohibited:** Storing real farmer/society data; claiming a backup or restore drill has passed unless actually executed.
- **Acceptance criteria & evidence for G-C:** Hosting target selected; backup frequency (e.g., daily automated + pre-migration), retention, encryption at rest/in transit, access control, and RPO/RTO recovery objectives documented; and a **documented restore drill actually executed and passed** before real data is used.

### Item 9 — DPDP role and processor contract (`DR-12`)
- **Original classification:** Must resolve before development of production use.
- **New milestone gate:** Mandatory gate **G-C** before **production use or real personal-data processing**.
- **Owner authorization basis:** Conservative reclassification authorized under DR-29 (matches Phase 0's "before development of production use" scope).
- **Rationale:** Security and privacy-by-design controls can be built in R1 on synthetic data; legal agreements and Data Fiduciary/Processor confirmation are needed before processing real personal data.
- **R1 allowed:** Privacy-by-design, data minimization, access control, auditability, and secure secret handling on synthetic/test data.
- **Prohibited:** Processing real personal data; providing legal certification or claiming DPDP compliance solely from reading the Act and Rules.
- **Acceptance criteria & evidence for G-C:** Professional legal review of Data Fiduciary/Processor relationship under DR-08, signed processor agreement, retention schedule (`DR-28`), and DPDP Rule 6/7 safeguards verified before real personal data or production use.

## 3. Unresolved permission decisions (`DR-02` and `AUDITOR` PII)

Both remain **OPEN (proposed defaults only — not owner-approved decisions)**:
- `OPERATOR` (`DR-02`): cannot view farmer financial balances unless explicitly authorized (`farmer_balance:read` withheld by default). Must be finalized before `R2-M2`.
- `AUDITOR` PII access (`DR-22` / `DR-12`): `R1-M3` may implement a **deny-by-default** `AUDITOR` role, read-only authorization framework, and masked synthetic-data views. Actual sensitive PII access must remain **disabled** until its scope is explicitly approved by Prathmesh Yadav (and no real farmer data is exposed during R1).
- `SECRETARY`: retains authorized operational oversight (`D2`, `D5`).

## 4. R1 scope, exclusions & readiness verdict

**R1 Scope (if authorized by owner):**
1. Baseline verification and defect reproduction (`R1-M1`) using synthetic/test data (and `DR-27` artifact handling or explicit written absence record).
2. Tenant-isolation foundation (`society_id` in session/context, service auth, repo queries, indexes).
3. `Decimal128` and `decimal.Decimal` arithmetic foundation (distinguishing internal, calculation, persisted, and displayed precision).
4. Replica-set transaction foundation (`with_transaction`).
5. Idempotency (`idempotency_keys` + persistent session key) and conditional financial updates.
6. Audit integrity (`entry_revisions`, `ledger_entries`, append-only `audit_logs`).
7. `SECRETARY`, `OPERATOR`, and deny-by-default `AUDITOR` role implementation (masked synthetic-data views only; actual PII access disabled until explicitly approved; `DR-02` withheld until `R2-M2`).
8. Automated tests for security, concurrency, tenant isolation, and financial integrity on a real MongoDB replica set.

**Explicitly excluded from R1:**
- Final society-specific milk pricing.
- Production billing based on invented rates.
- Real farmer data.
- Production deployment.
- Claims of legal compliance.
- Any unverified backup/restore guarantee.

**Audit artifacts (`DR-27`):** Verified absent from `origin/main` (`1fd5583`). Under existing owner authorization, `R1-M1` may proceed without these files provided their absence is explicitly documented in the `R1-M1` baseline report, and each finding is classified as *reported*, *statically observed*, *reproduced*, or *independently verified* (never claimed reproduced without actual test evidence).

**Verdict:** `DOCUMENTATION CONSISTENCY VERIFIED — R1 READY FOR EXPLICIT OWNER AUTHORIZATION.`
R1 implementation is **not** authorized until Prathmesh Yadav reviews this PR and explicitly signs off `PHASE_1_APPROVAL_CHECKLIST.md` §F.
