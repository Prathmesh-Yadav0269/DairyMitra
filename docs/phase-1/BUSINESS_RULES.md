# DairyMitra — Business Rules (Phase 1 Planning — Rev 2.1)

- Owner and sole author: Prathmesh Yadav · **Phase 1 Status: CLOSED — OWNER APPROVED (Rev 2.1, 2026-12-18).** Official record: [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md). Unresolved society/legal rules (`DR-02`, `DR-03`, `DR-05`, `DR-23`, `DR-24`, `DR-25`) remain **OPEN** under `G-B` / `G-C` / `G-D`.
- **Rev 2 Note:** All dairy cooperative business rules (`BR-ROLE`, `BR-MILK`, `BR-RATE`, `BR-FEED`, `BR-ACC`, `BR-COR`, recalculation, reporting) are **preserved intact** from Rev 1. Only persistence references to MongoDB `Decimal128` are updated to **PostgreSQL `NUMERIC(p,s)` + TypeScript `decimal.js`** (`DR-10` Rev 2 / `DR-30`). All unresolved society/legal items (`DR-02`, `DR-03`, `DR-05`, `DR-23`, `DR-24`, `DR-25`) remain **OPEN**.
- Principle: no universal dairy pricing rule is invented. Where a society-specific rule is unknown, the rule is **configurable** and marked OPEN. Sources: P0-03 (rules), P0-02 (workflows), P0-SUM, [CLOSURE](../../research/phase-0/PHASE_0_CLOSURE.md). Labels: see [PRODUCT_REQUIREMENTS §0](PRODUCT_REQUIREMENTS.md#0-evidence-labels-used-across-the-pack).

## 1. Roles and authority (rules BR-ROLE)

Target role set (**DECIDED, DR-22**): `SECRETARY`, `OPERATOR`, `AUDITOR`, with explicit legacy-role migration. Approved facts (D2–D5): the secretary is the primary user and supervises, reviews, corrects and cancels; operators do assigned daily milk and feed entries. `AUDITOR` is the canonical read-only role.

| Rule | Statement | Status |
|---|---|---|
| BR-ROLE-01 | Secretary supervises, reviews, corrects and cancels operator entries and manages rates, bills, payments, advances, deductions, stock, users and reports | APPROVED (D2, D5); breadth of the list PROPOSED |
| BR-ROLE-02 | Operator creates assigned milk and feed entries only | APPROVED (D3, D4) |
| BR-ROLE-03 | Operator cannot correct, cancel, edit rates, post payments/advances/deductions, adjust stock, create or edit farmers, manage suppliers or purchases, or see reports and analytics | PROPOSED (narrower than legacy `OPERATOR_STAFF`, see mapping) |
| BR-ROLE-04 | **Operator visibility of farmer balances: UNRESOLVED (DR-02).** No decision is recorded. Until the owner decides, the permission `farmer_balance:read` is not granted to OPERATOR and no operator screen shows balances; whether the just-saved entry's amount is shown is part of DR-02 | UNRESOLVED |
| BR-ROLE-05 | Operator may **flag** a just-saved own entry for review with a note; cannot change it | PROPOSED |
| BR-ROLE-06 | Approval authority for advances, large payments and deductions follows society bye-laws; until known, secretary only | OPEN (DR-05) |
| BR-ROLE-07 | AUDITOR: read-only on entries, ledger, revisions and audit history; cannot create, correct, cancel or see credentials. Conservative default (**PROPOSED, not approved**): `R1-M3` implements deny-by-default `AUDITOR` with masked synthetic-data views; actual sensitive PII access stays disabled until owner explicitly approves scope | OPEN (DR-12, DR-22) |
| BR-ROLE-08 | Every secretary correction or cancellation writes the D6 revision record (original, updated, actor, timestamp, reason) whatever the role mapping | APPROVED (D6) |
| BR-ROLE-09 | Authorization is enforced in services, default deny, scoped by `society_id` ([architecture §5](SYSTEM_ARCHITECTURE.md#5-tenant-isolation-summary-dr-01-dr-09)) | DECIDED (DR-01, DR-09); unimplemented in legacy Python |

### Legacy role mapping (EXISTING roles, static reading of `src/security/permissions.py`; none of the behaviour was run)

| Legacy role | Description in code | Proposed mapping | Ambiguity for the owner (DR-22) |
|---|---|---|---|
| `ADMIN` | Full system administration, user governance, audit access | Not a society role. Either retire, or keep as a technical/bootstrap role without financial entry | Today's bootstrap creates a "Society Admin" (`src/scripts/bootstrap_admin.py`); is the first user the secretary or a technician? |
| `MANAGER` | Operations supervision and staff oversight, `users:read`, analytics/model management | SECRETARY (supervision) | Not confirmed that a separate manager exists in a village society |
| `ACCOUNTANT` | Ledger, billing, settlement, payments | SECRETARY (finance duties) | Secretary may delegate bookkeeping to a person who is not the secretary; unknown |
| `OPERATOR_STAFF` | Floor ops. Holds `farmers:create/update`, `milk_collection:create`, `milk_sales:create`, `inventory:create/update`, `suppliers:manage`, `feed_purchases:create`, `feed_sales:create`, `farmer_payments:read`, `reports:read` | OPERATOR, **narrowed** to assigned milk and feed entry | Legacy role is broader than BR-ROLE-03. It also holds `farmer_payments:read`, which may expose balances; this touches DR-02 and is unverified at runtime |
| `VIEWER` | Read-only on farmers, collections, rates, sales and more | AUDITOR | Read scope and personal-data exposure undecided |

Migration of existing users (if any exist; unknown, DR-27) is a manual owner-approved step. A legacy user is never auto-promoted.

### Permission matrix (PROPOSED)

| Capability | SECRETARY | OPERATOR | AUDITOR |
|---|---|---|---|
| Create milk entry | yes | assigned only | no |
| Create feed issue | yes | assigned only | no |
| Flag own entry | n/a | yes | no |
| Correct / cancel entry (D5, D6) | yes, with reason | no | no |
| Rates, payments, advances, deductions, stock, purchases | yes | no | no |
| Farmer register edit | yes | no | no |
| View farmer balance | yes | **unresolved (DR-02)** | read, scope OPEN |
| Reports, revisions, audit history | yes | no | read |
| Users, assignments, settings | yes | no | no |
## 2. Milk collection and pricing

| Rule | Statement | Status |
|---|---|---|
| BR-MILK-01 | Entry fields: farmer, collection date, session, milk type (cow/buffalo), quantity, FAT %, SNF % (if used by rate method), operator, entered-at | EXISTING (fields) / PROPOSED (session) |
| BR-MILK-02 | Quantity unit (litre or kg) and scale/precision | OPEN (DR-03); stored as PostgreSQL `NUMERIC(14,3)` with unit field |
| BR-MILK-03 | Rate is chosen by **collection date**, milk type and chart in force; later chart changes never alter saved amounts | PROPOSED; fixes DEF-08 |
| BR-MILK-04 | Amount = domain `rate_engine(chart, inputs)`; the engine stores a `rate_snapshot` (chart id, version, inputs, rate, rounding rule, result) | PROPOSED |
| BR-MILK-05 | Implemented formula today: linear, `base_rate`, `fat_factor`, `snf_factor`, `min_rate` (`milk_rate_service.py`; P0-03 §1.2). It is **one candidate method**, adopted only if the real society chart matches | EXISTING / OPEN (DR-03) |
| BR-MILK-06 | Rounding points (rate, entry, day, bill), mode and scale are held in one configurable `rounding_policy` distinguishing internal, calculation, persisted, and displayed precision. Existing `ROUND_HALF_UP` 2 dp (P0-06 T6) is **not** silently assumed as the approved commercial rule | OPEN (DR-03, DR-10); mandatory gate **G-B** before R2/R3 billing/payment |
| BR-MONEY-01 | All persisted money, rates, quantities, FAT and SNF are PostgreSQL `NUMERIC(p,s)` (`Decimal128` in legacy MongoDB PR #11); calculations use `decimal.js`, never binary float ([database design §1](POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md#1-precision-numeric-types--financial-calculation-boundaries)) | DECIDED (DR-10 Rev 2, DR-30); fixes DEF-07 |
| BR-MONEY-02 | Forecast/analytics floats are estimates only and never feed ledger, bill or payment fields | PROPOSED |
| BR-MILK-07 | Cow and buffalo have separate charts and validation ranges. FSSAI minima are **not hardcoded**; any acceptance limit is a society setting | PROPOSED (DR-04, DR-14; P0-03 §2, C3) |
| BR-MILK-08 | SNF derived from CLR only if the society names its formula | OPEN (DR-24, C6) |
| BR-MILK-09 | Below-minimum or rejected milk: recorded as rejected with reason, amount zero, visible in reports | PROPOSED (P0-03 §7; rule OPEN, DR-03) |
| BR-MILK-10 | Repeat pours in the same session per farmer: allowed as separate entries; policy for combining is OPEN | OPEN (DR-03) |
| BR-MILK-11 | Backdated entry allowed to the secretary freely and to operator only for today (+ window set by secretary, default 0 days). Priced by its own date. Backdating into a CLOSED period is blocked (see §7) | PROPOSED |
| BR-MILK-12 | Manual rate override: secretary only, reason mandatory, flagged in reports | PROPOSED (EXISTING has override) |

## 3. Rate charts

- BR-RATE-01 Charts are versioned: new version = new document. Old versions are never edited.
- BR-RATE-02 `effective_from` is a date. Charts for one milk type may not overlap; a new chart closes the previous at `effective_from − 1 day`.
- BR-RATE-03 A chart effective in the past (backdated rate change) is **not allowed by default**. If the society needs it, the secretary must run an explicit "reprice period" action that appends corrections (see §7), never silently.
- BR-RATE-04 Chart changes require secretary role and fresh re-auth (FR-AUTH-03); audit logged.
- BR-RATE-05 Grid (2-D) charts supported only if the real chart is a grid (OPEN, DR-03).

## 4. Feed inventory and sales

- BR-FEED-01 Stock changes only through `stock_movements` (purchase in, sale out, adjustment, reversal). Stock = sum of movements; negative stock is rejected.
- BR-FEED-02 Feed sale: item, quantity, price, payment mode (CASH or CREDIT). CREDIT posts a debit line to the farmer ledger. Price source (union-set, society-set) OPEN (P0-03 §9, DR-03).
- BR-FEED-03 Purchases and adjustments are secretary only. Valuation method (average cost vs FIFO) OPEN (P0-03 §8); default PROPOSED: weighted average.
- BR-FEED-04 Feed GST/tax treatment is configurable fields, not computed by hard-coded rate (DR-15; needs CA).
- BR-FEED-05 Cancelling a feed sale restores stock and reverses the ledger line via new movement/entry.

## 5. Farmer account, advances, deductions, payments

- BR-ACC-01 Farmer account = append-only `ledger_entries`. Credit: milk amount. Debit: credit feed sale, advance, deduction, payment. Reversals are new entries with `reverses` link.
- BR-ACC-02 Balance as of date *d* = sum of lines with `effective_date ≤ d`. Same date always gives same answer except after a recorded correction.
- BR-ACC-03 Net payable = milk credits − feed credit − advances recovered − deductions − payments. Order of deductions and cap per cycle are society rules (OPEN, DR-23). Negative balance handling (carry forward, recover next cycle) OPEN.
- BR-ACC-04 Payment may not exceed net payable at the time of posting, checked in the same transaction (DEF-02). Override needs secretary and reason.
- BR-ACC-05 Advance: amount, date, purpose, approval record (BR-ROLE-06), recovery rule (OPEN, DR-05). Interest: not modelled until the society confirms.
- BR-ACC-06 Payment cycle (daily, weekly, 10-day, 15-day, monthly) is a society setting (DR-23, P0-03 §5). Failed bank transfers recorded as a reversal plus new attempt.
- BR-ACC-07 Bank payment file: not built until a format is known (DR-16).
- BR-ACC-08 Cash payment limits and tax flags: configurable fields only (DR-15; P0-05 §6 needs CA).

## 6. Corrections and cancellations (D5, D6)

| Rule | Statement |
|---|---|
| BR-COR-01 | Only secretary corrects or cancels. Reason is mandatory (min length configurable, default 5 characters). |
| BR-COR-02 | Every action writes an `entry_revisions` record in the same transaction: original value, updated value, actor id and role, timestamp (server), reason, correlation id. Revision records have no update or delete path. |
| BR-COR-03 | A cancelled entry stays visible with status `CANCELLED`; cancelling twice is rejected (no second reversal). |
| BR-COR-04 | A correction changes the entry's current state and increments `version`; the prior state exists only through the revision record and the ledger reversal. |
| BR-COR-05 | Corrections use optimistic concurrency (`version`). |
| BR-COR-06 | Operators' entries remain attributed to the operator; the corrector is recorded separately. |
| BR-COR-07 | A correction that does not change financial fields (for example, a note) is audited but triggers no recalculation. |

## 7. Recalculation (D7)

Financially consequential fields: quantity, FAT, SNF, milk type, farmer, date, rate override, feed item/quantity/price/mode, payment amount/farmer/date.

On a consequential correction or cancellation, in one transaction:
1. Compute new amount from the **rate snapshot's chart** (same chart as originally priced) unless the date changed, in which case use the chart for the new date.
2. Append reversal of the old ledger/stock effect; append replacement effect (corrections only).
3. Update derived fields on the entry; bump `version`.
4. Mark each affected **OPEN** bill `STALE` and regenerate on request; recompute farmer balance from the ledger.
5. If the entry belongs to a **CLOSED** period: default behaviour is to post the net effect as an **adjustment line in the current open period** and link it to the original (PROPOSED). Alternative: secretary reopens the period with reason (DR-25).
6. A **PAID** bill is never rewritten; the difference appears as an adjustment (receivable or payable) in the next period.

Acceptance tests (one per row, all must pass): quantity up/down; FAT/SNF change; cancel milk; cancel feed sale with stock; cancel payment; farmer change; date change across chart boundary; correction in closed period; correction in paid period; double cancel; concurrent correct vs payment.

## 8. Reporting rules

- Reports read the ledger or records with explicit date ranges and status filters; no hidden limits (NFR-REL-03).
- Cancelled and corrected entries appear in audit views, are excluded from totals only through an explicit `status=ACTIVE` filter that the report states.
- Report totals must reconcile to the ledger (daily and monthly reconciliation per P0-03 §10, a recommendation).

## 9. Maharashtra and statutory items

Registers, bye-law constraints, audit formats and electronic-book rules are **not verified** (P0-05 §3 B-grade; closure doc). Until a Maharashtra cooperative-law professional or the society's documents confirm them (DR-05, DR-06): no statutory report is labelled "compliant"; exports are labelled "management report".
