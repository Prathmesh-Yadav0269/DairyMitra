# DairyMitra — Phase 1 Approval Checklist (Rev 2.1)

- **Owner and sole approver:** Prathmesh Yadav
- **Phase 1 Status:** **CLOSED — OWNER APPROVED (Rev 2.1, 2026-12-18).** Official approval record: [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md).
- **Architecture Approval:** **COMPLETE** · **New Development Prompts Consumed:** **0 / 18** (`15 planned + 3 contingency`) · **Deployment & Production Readiness:** **NOT APPROVED** (gated by `G-B`, `G-C`, `G-C-HW`, and `G-D`).
- Section B mirrors the authoritative gates in [DEVELOPMENT_ROADMAP §1](DEVELOPMENT_ROADMAP.md#1-approval-gates-authoritative).

---

## Historical Record (Rev 1 — Preserved Legacy Reference Only)

- Rev 1 planning baseline (`PR #1–#6`) and `R1` kickoff on the legacy Python 3.11 + Streamlit + MongoDB stack (`PR #7` `R1-M1` baseline report; `PR #9` & `PR #11` `R1-M2` money domain/`Decimal128`, `133/133` tests passing on `main` at `bb3e92b`) are preserved as legacy reference history.
- Per Owner Mandate (`DR-30`), the new React/TypeScript development cycle **starts fresh at 0/18 consumed prompts** (previous Python prompts are neither counted nor deducted; planning consumes 0 prompts).

---

## A. Approved Phase 1 Document Pack (Rev 2.1)

- [x] [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md) — Formal Phase 1 closure & owner approval record (`2026-12-18`)
- [x] [PHASE_1_REVISION_SUMMARY.md](PHASE_1_REVISION_SUMMARY.md) — Executive summary, Part 1 sync report, superseded decisions, disposition matrix, consolidated risks
- [x] [PRODUCT_REQUIREMENTS.md](PRODUCT_REQUIREMENTS.md) — Functional & non-functional requirements (incl. `FR-DOC-01` provisional quotas)
- [x] [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) — TypeScript monorepo, verified official versions, Fastify API, security & ops, `DEF-01`..`DEF-10`
- [x] [POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md](POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md) — 24-table PostgreSQL schema, `NUMERIC`, ACID/locks, triggers, bottom-up capacity model (`DR-31`), daily encrypted backup & monthly ephemeral restore drill
- [x] [HOSTING_AND_ZERO_BUDGET_FEASIBILITY.md](HOSTING_AND_ZERO_BUDGET_FEASIBILITY.md) — Low/Expected/High monthly SQL estimates, single recommended ₹0 local-host architecture (`DR-32`), `G-C-HW` prerequisites
- [x] [BUSINESS_RULES.md](BUSINESS_RULES.md) — Preserved cooperative rules (`DR-02`, `DR-03`, `DR-05` kept OPEN)
- [x] [UX_WORKFLOWS.md](UX_WORKFLOWS.md) — 16 screens, React SPA idempotency UX, Marathi-first localization & accessibility
- [x] [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) — 5-release / 13-milestone roadmap & fresh 18-prompt allocation (`15 planned + 3 contingency`)
- [x] [DECISION_REGISTER.md](DECISION_REGISTER.md) — `DR-01`..`DR-32` (`DR-30` fixed stack & permanent ₹0, `DR-31` provisional quotas, `DR-32` local host custody)
- [x] [GITHUB_ENGINEERING_WORKFLOW.md](GITHUB_ENGINEERING_WORKFLOW.md) — Controlled GitHub flow, TypeScript/Prisma/Playwright/PostgreSQL CI gates & restore safeguards
- [x] [R1_M1_BASELINE_REPORT.md](R1_M1_BASELINE_REPORT.md) — Historical Rev 1 baseline verification & defect evidence (`DEF-01`..`DEF-10`) preserved
- [x] [PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md](PHASE_0_BLOCKER_CLOSURE_AND_R1_READINESS.md) — Historical DR-29 blocker reclassification preserved with Rev 2.1 notice

---

## B. Decisions & Gate Prerequisites

### B1. Gate G-A (Rev 2) — Phase 1 Baseline Closure

| Gate Item | Decision | Status | Recorded Owner Decision / Action |
|---|---|---|---|
| A1 | Approve corrected Phase 1 Rev 2.1 blueprint | **DONE (2026-12-18)** | Approved by Prathmesh Yadav ([PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md)) |
| A2 | `DR-01` single vs multi-society | **DECIDED** | Option B: one society initially, tenant-ready `society_id` |
| A3 | `DR-08` operating model | **DECIDED (Clarify host at `G-C`)** | Hosted pilot initially; confirm society PC vs owner PC under `DR-32` before real data |
| A4 | `DR-09` isolation mechanism | **DECIDED** | Shared single DB with strict `society_id` isolation (auth, Prisma extension, composite FKs, indexes) |
| A5 | `DR-10` money type (Rev 2) | **DECIDED (`DR-30`)** | PostgreSQL `NUMERIC(p,s)` + `decimal.js` + JSON strings (supersedes MongoDB `Decimal128`); `DR-03` rounding stays **OPEN (`G-B`)** |
| A6 | `DR-11` transactions (Rev 2) | **DECIDED (`DR-30`)** | PostgreSQL native ACID transactions + `SELECT ... FOR UPDATE` + `version` (supersedes MongoDB replica set) |
| A7 | `DR-22` role model | **DECIDED** | Three canonical roles: `SECRETARY`, `OPERATOR`, `AUDITOR` (masked default; PII scope OPEN) |
| A8 | `DR-27` audit artifacts | **DECIDED** | Absence recorded in `R1_M1_BASELINE_REPORT.md` |
| A9 | `DR-29` Phase 0 blockers | **DECIDED** | Conservative `G-B` and `G-C` gates preserved |
| A10 | `DR-30` fixed stack & ₹0 mandate | **DECIDED** | React+TS, Node+TS, Fastify, Prisma, ONE PostgreSQL DB (`BYTEA` files), **permanent ₹0 budget (zero paid services)** |
| A11 | `DR-31` provisional file quotas | **APPROVED (PROVISIONAL)** | Capacity-derived caps (`≤ 256 MiB` raw on 2 GiB test DB; `≤ 1 GiB` raw on ≥ 50 GiB local host) approved provisionally; **pilot telemetry in `R5-M1` required before production** |

### B2. Preserved Later Gates & Hardware Gate (`G-C-HW` — NOT WAIVED)

| Gate / Milestone | Required Decisions / Evidence |
|---|---|
| **G-B** (`R2-M1` / `R3-M2`) | Real society rate chart, bye-laws, slip/books; `DR-03` rounding rules, `DR-04`, `DR-05`, `DR-14`, `DR-24`, `DR-23` |
| `R2-M2` | `DR-02` (operator balance/amount visibility; default withheld), `DR-13` (observation of 2 sessions) |
| `R2-M3` | `DR-25` (closed-period correction policy) |
| `R3-M3` | `DR-15` (tax/cash fields), `DR-16` (only if bank export wanted) |
| `R4-M2` | `DR-18` (lightweight TS advisory scope; zero Python ML) |
| `R5-M1` | `DR-21` (WCAG 2.2 AA target), `DR-26` (Marathi/Hindi society-user review), pilot `pg_stat_statements` & storage telemetry |
| **G-C & `G-C-HW`** (before real data) | `DR-07` & `DR-32` local host custody (`DR-08`), passed monthly ephemeral `pg_restore` drill, `DR-12` DPDP processor contract, `DR-28` retention, `AUDITOR` PII approval, **`G-C-HW`** (existing PC ≥ 4 GB RAM, ≥ 50 GiB free disk, UPS/inverter, ≥ 64 GiB existing USB/HDD, supported OS) |
| **G-D** (release) | `DR-06` Maharashtra cooperative legal formats, `DR-15` CA sign-off (or written owner deferral) |

---

## C. Approved Architecture & Baseline Commitments

- [x] **Fresh 18-prompt allocation** approved (`15 planned + 3 contingency = 18`, `0/18` consumed, 0 carried over from Python)
- [x] **Provisional `DR-31` file quotas** approved (`≤ 256 MiB` raw on 2 GiB test DB; `≤ 1 GiB` raw on ≥ 50 GiB local host; magic-byte allowlist `pdf/jpg/png/webp/csv`; **subject to `R5-M1` pilot telemetry before production**)
- [x] **Single recommended ₹0 architecture (`DR-32`)** approved: self-hosted single-node local deployment (`Fastify static + Caddy tls internal + local PostgreSQL`) on already-owned hardware, with zero paid services
- [x] **`crypto.scrypt` + `HttpOnly; Secure` HMAC cookies + CSRF synchronizer token** approved, keeping legacy Python files strictly as read-only reference until `R1-M3` archival PR
- [ ] **Open operational confirmation (`MR-01` — `BLOCKED / OPEN 2026-12-18`):** Zero real farmer/production data is **not yet established** (`U-03` `E:\postgre storage` **RESOLVED** as untouched default PostgreSQL 19 `initdb` cluster; `U-01` `19` legacy docs in local `dairymitra_db`, `U-02` `E:\dairymitra\.mongodb_data`, and `U-04` external scope remain **BLOCKED** pending owner confirmation); see [MR01_ZERO_PRODUCTION_DATA_VERIFICATION.md](MR01_ZERO_PRODUCTION_DATA_VERIFICATION.md). R1 data operations remain blocked until owner resolves `U-01`, `U-02`, and `U-04`.

---

## D. Permanent ₹0 Budget, Hardware & Non-Waived Gate Conditions

- [x] **Zero real farmer data** is permitted during R1–R5 synthetic development and until **Gate `G-C`** and **Gate `G-C-HW`** are verified without spending money
- [x] **Hardware deployment gate (`G-C-HW`)** acknowledged: if already-owned hardware lacks ≥ 4 GB RAM, ≥ 50 GiB free disk, UPS/inverter, ≥ 64 GiB removable USB/HDD, or supported OS, **production deployment remains BLOCKED**
- [x] **Local-hosting operational duties** acknowledged: offline host availability during shutdown, LAN-only access unless zero-cost static WAN exists, daily encrypted `pg_dump` + integrity check, off-device USB custody, separate key storage, and monthly **ephemeral isolated restore drills**
- [x] **No legal, DPDP, GST, or statutory compliance claim** is made without professional confirmation (`G-C` / `G-D`)
- [x] **Owner merge control:** Only **Prathmesh Yadav** approves and merges PRs (zero auto-merge on financial, authentication, authorization, tenancy, or database changes)

---

## E. Rev 2.1 Implementation Authorization Sign-Off

Phase 1 architecture approval is **COMPLETE** (`0/18` new development prompts consumed). Deployment and production readiness remain **NOT APPROVED** until `G-B`, `G-C`, `G-C-HW`, and `G-D` are satisfied.

- Decision: ☑ Yes (Approved as written — Rev 2.1) · ☐ Yes with changes · ☐ No (Hold)
- Date: `2026-12-18`
- Signature / Approval Record: `Prathmesh Yadav` *(Phase 1 Rev 2.1 approved by owner on 2026-12-18; formal record in [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md))*
