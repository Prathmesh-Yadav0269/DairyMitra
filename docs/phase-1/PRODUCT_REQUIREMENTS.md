# DairyMitra — Product Requirements (Phase 1 Planning — Rev 2.1)

- Owner and sole author: Prathmesh Yadav · **Phase 1 Status: CLOSED — OWNER APPROVED (Rev 2.1, 2026-12-18).** Official record: [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md). Phase 0 status remains **DESK RESEARCH COMPLETED — FIELD VALIDATION PENDING** (`G-B`, `G-C`, `G-C-HW`, `G-D` active and unwaived).
- **Historical Record (Rev 1):** Rev 1 baseline was approved and R1 kickoff was authorized on the legacy Python/Streamlit/MongoDB stack (`PR #7` `R1-M1`, `PR #9` & `PR #11` `R1-M2`). That stack decision is now **SUPERSEDED** by Owner Fixed-Stack Mandate (`DR-30`); fresh React/TypeScript development starts at `0/18` prompts consumed.
- Pack index: [PHASE_1_OWNER_APPROVAL](PHASE_1_OWNER_APPROVAL.md) · [PHASE_1_REVISION_SUMMARY](PHASE_1_REVISION_SUMMARY.md) · [PRODUCT_REQUIREMENTS](PRODUCT_REQUIREMENTS.md) · [SYSTEM_ARCHITECTURE](SYSTEM_ARCHITECTURE.md) · [POSTGRESQL_DATABASE_AND_STORAGE_DESIGN](POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md) · [HOSTING_AND_ZERO_BUDGET_FEASIBILITY](HOSTING_AND_ZERO_BUDGET_FEASIBILITY.md) · [BUSINESS_RULES](BUSINESS_RULES.md) · [UX_WORKFLOWS](UX_WORKFLOWS.md) · [DEVELOPMENT_ROADMAP](DEVELOPMENT_ROADMAP.md) · [DECISION_REGISTER](DECISION_REGISTER.md) · [GITHUB_ENGINEERING_WORKFLOW](GITHUB_ENGINEERING_WORKFLOW.md) · [PHASE_1_APPROVAL_CHECKLIST](PHASE_1_APPROVAL_CHECKLIST.md)
- Sources: Phase 0 in `research/phase-0/` (cited as P0-01…P0-09, P0-SUM, [CLOSURE](../../research/phase-0/PHASE_0_CLOSURE.md)).

## 0. Evidence labels (used across the pack)

| Label | Meaning |
|---|---|
| **EXISTING** | Present in the repo at `main` (commit `bc49a29` + Phase 0 docs). Read statically; **not executed or tested by this planning work**. README/docs claims of "implemented" are claims, not verified behaviour. |
| **APPROVED** | Owner decision D1–D7 in the [closure document](../../research/phase-0/PHASE_0_CLOSURE.md). |
| **PROPOSED** | Design suggested here. Needs owner approval. |
| **ASSUMPTION** | Believed true, unverified. |
| **OPEN** | Unresolved; see [DECISION_REGISTER](DECISION_REGISTER.md). |

Planned functionality is never described as implemented. "Roadmap phase R1–R5" means the delivery phases in [DEVELOPMENT_ROADMAP](DEVELOPMENT_ROADMAP.md), not Phase 0/1 planning.

## 1. Approved decisions (APPROVED)

D1 first customer: village-level dairy cooperative society, Maharashtra · D2 primary user: society secretary · D3 supporting users: operators under the secretary · D4 operators do assigned daily milk and feed entries · D5 secretary supervises, reviews, corrects, cancels operator entries · D6 every correction/cancellation keeps original value, updated value, actor, timestamp, reason (immutable) · D7 financially consequential changes trigger appropriate recalculation.

## 2. Verified Legacy Baseline & Stack Supersession (Rev 2)

- **Legacy Baseline (`main` at `bb3e92b`, VERIFIED):** Python 3.11.0, Streamlit 1.53.0, PyMongo 4.17.0, MongoDB 8.2.3 standalone, 16 collections, 5 legacy roles (`ADMIN, MANAGER, ACCOUNTANT, OPERATOR_STAFF, VIEWER`), bcrypt, HMAC-SHA256 sessions, EN/HI/MR catalogue, Phase 4 ML/SHAP modules. PR #9 and PR #11 added `src/domain/money.py` (`Decimal`) and strict `Decimal128` `$jsonSchema` validators across 8 monetary collections (`133/133` tests pass on `main`: `125` FakeDB/unit + `8` real-MongoDB integration).
- **Rev 2 Stack Decision (**APPROVED OWNER MANDATE, `DR-30`**):** Supersede Python + Streamlit + MongoDB with **React + TypeScript**, **Node.js + TypeScript**, **Prisma ORM**, and **exactly ONE PostgreSQL database** (including in-DB file/document storage) at **₹0 budget**. See [PHASE_1_REVISION_SUMMARY §5](PHASE_1_REVISION_SUMMARY.md#5-existing-implementation-disposition-matrix-deliverable-10) for module reuse/rewrite/retirement disposition.

## 3. Goals and non-goals

**Goals (PROPOSED):** G1 correct, auditable milk-and-feed ledger for one society; G2 secretary-controlled operator entry; G3 per-farmer statements and payments that reconcile; G4 Marathi-first usable UI; G5 safe handling of real farmer data.

**Non-goals for first release (PROPOSED):** multi-society SaaS operations (architecture tenant-ready only, DR-01); farmer app/portal (DR-19); analyser/scale integration (DR-17); AI/forecast expansion (DR-18); offline-first client (DR-13); GST/tax filing; bank API integration; claims of legal compliance.

## 4. Personas

| Persona | Status | Goals | Constraints (ASSUMPTION until interviews) |
|---|---|---|---|
| **Secretary** (primary) | APPROVED | Run society, review/correct/cancel entries, rates, bills, payments, advances, deductions, feed stock, reports | Limited time; may have low digital literacy; Marathi preferred |
| **Operator** (supporting) | APPROVED | Fast, error-free assigned milk and feed entry | Counter speed matters; limited permissions |
| **Farmer** | indirect | Correct slip, statement, payment | Not a system user in R1–R5 (DR-19) |
| **Auditor / union / registrar** | indirect | Exports, history | Formats unknown (DR-06) |
| **System owner (Prathmesh)** | — | Final approval of changes | — |

## 5. Functional requirements

Priority: **M** must · **S** should · **C** could. Status: EX = exists (unverified), PL = planned. All FRs are testable at the stated acceptance (AC). Tests: see [roadmap](DEVELOPMENT_ROADMAP.md).

| ID | Pri | Status | Requirement | Acceptance criteria |
|---|---|---|---|---|
| FR-AUTH-01 | M | EX | Username/password login with lockout and server-side sessions | Valid login succeeds; 5 failures lock account for configured minutes; expired/revoked token rejected |
| FR-AUTH-02 | M | PL | Session revoked on password change, role change, deactivation | Old token fails after each event |
| FR-AUTH-03 | S | PL | Secretary account step-up (MFA or re-auth) for rate, close, reopen, role changes | Action blocked without fresh re-auth (DR-22 sets method) |
| FR-ROLE-01 | M | PL | Roles SECRETARY, OPERATOR and read-only AUDITOR (DECIDED, DR-22); legacy mapping per [BUSINESS_RULES §1](BUSINESS_RULES.md#1-roles-and-authority-rules-br-role); default deny | Per-role matrix tests pass; unknown permission denied; OPERATOR holds no balance permission while DR-02 is unresolved |
| FR-ROLE-02 | M | PL | Operator assigned to entry types (MILK, FEED) and session/point | Unassigned entry type rejected |
| FR-FARM-01 | M | EX | Register, edit, deactivate farmers (no delete) | Deactivated farmer keeps history; duplicate member code rejected |
| FR-FARM-02 | M | PL | Farmer edits keep revision history (D6 form) | Revision shows old/new/actor/time/reason |
| FR-RATE-01 | M | PL | Effective-dated, versioned rate charts per milk type; non-overlapping | Lookup by collection date returns chart in force; overlap rejected |
| FR-RATE-02 | M | PL | Each collection stores a rate snapshot (chart id/version, inputs, rounding) | Later chart change does not alter old amount |
| FR-RATE-03 | M | PL | Manual rate override needs reason; secretary only | Operator override rejected; override logged |
| FR-RATE-04 | S | PL | Rate chart formula types per DR-03 (linear formula exists; grid pending) | Per-type golden-value tests from a real society chart |
| FR-MILK-01 | M | EX | Operator records collection: farmer, date, session, milk type, qty, FAT, SNF | Valid entry saved with computed amount; invalid ranges rejected |
| FR-MILK-02 | M | PL | Duplicate-submit protection via the single idempotency mechanism ([architecture §3](SYSTEM_ARCHITECTURE.md#3-data-flow-milk-entry--correction-sequence)); React client generates and retains an `Idempotency-Key` header per logical form until success, replay, or explicit reset | Same key twice → one record and replayed result; rapid double-click and network retry → one record; same key with different payload → rejected (`409`); failed attempt leaves key reusable |
| FR-MILK-03 | M | PL | Policy for repeat pours per farmer/session (DR-03) | Per chosen rule |
| FR-MILK-04 | M | EX | Secretary corrects or cancels entries (reason mandatory) | See FR-AUD-01, FR-CALC-01 |
| FR-MILK-05 | S | PL | Backdated entry allowed within secretary-set window; priced by entry date | Priced with chart of that date |
| FR-FEED-01 | M | EX | Operator records feed issue/sale to farmer (cash or credit) | Stock decreases atomically; credit adds to farmer account |
| FR-FEED-02 | M | EX | Secretary manages items, suppliers, purchases, stock adjustments | Negative stock rejected |
| FR-FEED-03 | M | EX | Secretary corrects/cancels feed sale with stock reversal | Stock and account return to pre-sale values via reversal entries |
| FR-ACC-01 | M | PL | Append-only farmer ledger is the source of balances | Sum of ledger = balance at any as-of date |
| FR-ACC-02 | M | EX | Balance view per farmer and list of dues, no silent truncation | 10,000-record fixture gives full total |
| FR-PAY-01 | M | EX | Record payment inside an ACID transaction; cannot exceed payable | Concurrent double payment: second rejected (real PostgreSQL `FOR UPDATE` test) |
| FR-PAY-02 | M | PL | Advances and deductions with approval and recovery | Posted to ledger; limits per DR-05 |
| FR-PAY-03 | M | EX | Cancel/correct payment once only | Second cancel rejected, no second reversal |
| FR-BILL-01 | M | PL | Periodic bill/statement per farmer for cycle (DR-23) | Totals equal ledger over period |
| FR-BILL-02 | M | PL | Period states OPEN/CLOSED; reopen needs reason + secretary | Closed-period corrections follow DR-25 |
| FR-CALC-01 | M | PL | Correction/cancellation recalculates amount, ledger, stock, balance, open bills | Reconciliation test passes after each case in [BUSINESS_RULES §7](BUSINESS_RULES.md) |
| FR-AUD-01 | M | EX/PL | Immutable revision record: original, updated, actor, timestamp, reason (D6) | No update/delete path; reason empty → rejected |
| FR-AUD-02 | M | EX | Audit log of auth and admin events with secret redaction | Passwords/tokens absent in logs |
| FR-RPT-01 | M | EX | Daily collection, farmer statement, dues, stock, cash reports | Totals equal ledger/records |
| FR-RPT-02 | S | PL | CSV/PDF export, slips (format DR-02/society) | Matches on-screen totals |
| FR-I18N-01 | M | EX | English/Hindi/Marathi UI; Marathi default option | No missing key at runtime; fallback logged |
| FR-OPS-01 | M | PL | Backup (`pg_dump`) and verified restore (`pg_restore`) procedure | Restore drill passes on synthetic/test data |
| FR-OPS-02 | M | PL | Secure initial admin/secretary bootstrap | No default password; documented |
| FR-DOC-01 | M | PL | In-PostgreSQL file/document upload, download & provisional quota (`DR-31`) | Only allowed MIME magic-bytes accepted (`pdf/jpg/png/webp/csv`); per-file ≤ 2 MiB (5 MiB PDF ceiling) & provisional per-society quota (`≤ 256 MiB` on 2 GiB test DB; `≤ 1 GiB` on ≥ 50 GiB local host pending telemetry) enforced transactionally; cross-society download rejected |
| FR-AI-01 | C | EX | Forecast/analytics/advice remain advisory-only, hidden from operators | `auto_execution_enabled=False`; role-gated (frozen under `DR-18` until R4-M2) |

## 6. Non-functional requirements

| ID | Pri | Requirement | Acceptance criteria |
|---|---|---|---|
| NFR-SEC-01 | M | Default-deny RBAC enforced in services, not only UI | Service-level tests call services directly per role |
| NFR-SEC-02 | M | Secrets never in repo; DB auth + TLS beyond localhost | Secret scan CI green; connection test |
| NFR-SEC-03 | M | Input validation on all service inputs; no SQL/query injection | Zod negative/fuzz tests; Prisma parameterized queries; `$queryRawUnsafe` banned by ESLint |
| NFR-SEC-04 | M | Access/audit logs retained ≥ 1 year (P0-05 §11.3, DPDP Rule 6) | Retention config + test |
| NFR-PRIV-01 | M | Farmer data minimised; role/purpose documented before real data (DR-12) | Data inventory exists |
| NFR-REL-01 | M | Money/rates/quantities are PostgreSQL `NUMERIC(p,s)` in storage, `decimal.js` in TS calculation, and decimal strings over JSON; one rounding policy used by services, persistence and reports | DB schema & ESLint/AST gate forbid `Float`/`parseFloat`/JS `number` on money; report totals equal ledger totals |
| NFR-REL-02 | M | Multi-table money moves atomic (`prisma.$transaction`), with idempotency | Fault-injection test leaves no partial state |
| NFR-REL-03 | M | No silent truncation: every list is paginated or SQL-aggregated | Lint/grep gate + test |
| NFR-REL-04 | M | Concurrent operations safe | 20-thread/worker payment, stock & cancel tests pass on real PostgreSQL |
| NFR-PERF-01 | S | Entry save p95 ≤ 2 s at 400 entries/day on target local host hardware (`DR-32`) | Measured via `R5-M1` telemetry soak test, reported in PR (target is PROPOSED, no field basis) |
| NFR-USA-01 | M | Counter entry completable by keyboard without leaving screen | Playwright E2E |
| NFR-USA-02 | S | Usable on phone/tablet widths; large-font option | Manual checklist |
| NFR-OPS-01 | M | Reproducible install from `package-lock.json`; pinned Node.js 24/26 LTS | Clean `npm ci` CI install passes |
| NFR-OPS-02 | M | Structured error handling; no stack traces to users | Test + review |
| NFR-TST-01 | M | Integration tests on real PostgreSQL 17–19 | CI job green |
| NFR-DOC-01 | M | Attribution identifies Prathmesh only; legacy line tracked DR-20 | Review check |
