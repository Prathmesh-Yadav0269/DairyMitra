# DairyMitra — Product Requirements (Phase 1 Planning)

- Owner and sole author: Prathmesh Yadav · Status: **Planning baseline approved; G-A decisions recorded — R1 AUTHORIZED (OWNER KICKOFF DIRECTIVE).** Phase 0: **DESK RESEARCH COMPLETED — FIELD VALIDATION PENDING** (no field validation or professional legal confirmation has occurred).
- Pack index: [PRODUCT_REQUIREMENTS](PRODUCT_REQUIREMENTS.md) · [SYSTEM_ARCHITECTURE](SYSTEM_ARCHITECTURE.md) · [BUSINESS_RULES](BUSINESS_RULES.md) · [UX_WORKFLOWS](UX_WORKFLOWS.md) · [DEVELOPMENT_ROADMAP](DEVELOPMENT_ROADMAP.md) · [DECISION_REGISTER](DECISION_REGISTER.md) · [GITHUB_ENGINEERING_WORKFLOW](GITHUB_ENGINEERING_WORKFLOW.md) · [PHASE_1_APPROVAL_CHECKLIST](PHASE_1_APPROVAL_CHECKLIST.md)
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

## 2. Verified existing baseline (EXISTING, static)

Python 3.11+, Streamlit 1.53.0, pymongo 4.17.0, MongoDB 8.2.3 (owner statement; repo docs say 7.0+/8.x, P0-06 §1). Layered UI → services → repositories (P0-06 T1). 16+ collections, five roles `ADMIN, MANAGER, ACCOUNTANT, OPERATOR_STAFF, VIEWER`, bcrypt, HMAC-hashed server-side sessions, append-only `audit_logs`, EN/HI/MR catalogue, forecasting/SHAP/AI-advice modules, 20 test files on an in-memory fake DB (`tests/fakes.py`). Known gaps are in [SYSTEM_ARCHITECTURE §9](SYSTEM_ARCHITECTURE.md#9-known-defect-register). **Stack decision: preserve Python + Streamlit + MongoDB.** No evidence in P0-06 justifies a rewrite. Streamlit's weakness for fast counter entry is flagged and deferred to observation (DR-13), not used to justify migration.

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
| FR-MILK-02 | M | PL | Duplicate-submit protection via the single idempotency mechanism ([architecture §6.3](SYSTEM_ARCHITECTURE.md#63-idempotency-single-mechanism)); form key persists in session state across reruns until success or explicit cancel | Same key twice → one record and replayed result; forced Streamlit rerun and double click → one record; same key with different payload → rejected; failed attempt leaves key reusable |
| FR-MILK-03 | M | PL | Policy for repeat pours per farmer/session (DR-03) | Per chosen rule |
| FR-MILK-04 | M | EX | Secretary corrects or cancels entries (reason mandatory) | See FR-AUD-01, FR-CALC-01 |
| FR-MILK-05 | S | PL | Backdated entry allowed within secretary-set window; priced by entry date | Priced with chart of that date |
| FR-FEED-01 | M | EX | Operator records feed issue/sale to farmer (cash or credit) | Stock decreases atomically; credit adds to farmer account |
| FR-FEED-02 | M | EX | Secretary manages items, suppliers, purchases, stock adjustments | Negative stock rejected |
| FR-FEED-03 | M | EX | Secretary corrects/cancels feed sale with stock reversal | Stock and account return to pre-sale values via reversal entries |
| FR-ACC-01 | M | PL | Append-only farmer ledger is the source of balances | Sum of ledger = balance at any as-of date |
| FR-ACC-02 | M | EX | Balance view per farmer and list of dues, no silent truncation | 10,000-record fixture gives full total |
| FR-PAY-01 | M | EX | Record payment inside a transaction; cannot exceed payable | Concurrent double payment: second rejected (real MongoDB) |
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
| FR-OPS-01 | M | PL | Backup and verified restore procedure | Restore drill passes on test data |
| FR-OPS-02 | M | PL | Secure initial admin/secretary bootstrap | No default password; documented |
| FR-AI-01 | C | EX | Forecast/analytics/advice remain advisory-only, hidden from operators | `auto_execution_enabled=False`; role-gated |

## 6. Non-functional requirements

| ID | Pri | Requirement | Acceptance criteria |
|---|---|---|---|
| NFR-SEC-01 | M | Default-deny RBAC enforced in services, not only UI | Service-level tests call services directly per role |
| NFR-SEC-02 | M | Secrets never in repo; DB auth + TLS beyond localhost | Secret scan CI green; connection test |
| NFR-SEC-03 | M | Input validation on all service inputs; no query injection | Fuzz/negative tests, operator-injection `$` keys rejected |
| NFR-SEC-04 | M | Access/audit logs retained ≥ 1 year (P0-05 §11.3, DPDP Rule 6) | Retention config + test |
| NFR-PRIV-01 | M | Farmer data minimised; role/purpose documented before real data (DR-12) | Data inventory exists |
| NFR-REL-01 | M | Money is Decimal128 in storage and `Decimal` in calculation end to end; one rounding policy used by services, persistence and reports | Schema validation rejects double in money fields; grep/AST gate finds no `float(` on money; report totals equal ledger totals |
| NFR-REL-02 | M | Multi-document money moves atomic or compensated, with idempotency | Fault-injection test leaves no partial state |
| NFR-REL-03 | M | No silent truncation: every list is paginated or explicit | Lint/grep gate + test |
| NFR-REL-04 | M | Concurrent operations safe | 20-thread payment/cancel tests pass on real MongoDB |
| NFR-PERF-01 | S | Entry save p95 ≤ 2 s at 400 entries/day on target host | Measured, report in PR (target is PROPOSED, no field basis) |
| NFR-USA-01 | M | Counter entry completable by keyboard without leaving screen | Browser E2E |
| NFR-USA-02 | S | Usable on phone/tablet widths; large-font option | Manual checklist |
| NFR-OPS-01 | M | Reproducible install from lockfile; pinned Python | Clean-venv CI install passes |
| NFR-OPS-02 | M | Structured error handling; no stack traces to users | Test + review |
| NFR-TST-01 | M | Integration tests on real MongoDB (replica set) | CI job green |
| NFR-DOC-01 | M | Attribution identifies Prathmesh only; legacy line tracked DR-20 | Review check |
