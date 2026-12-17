# DairyMitra — Business Rules (Phase 1 Planning)

- Owner and sole author: Prathmesh · Status: **PROPOSED — not approved.**
- Principle: no universal dairy pricing rule is invented. Where a society-specific rule is unknown, the rule is **configurable** and marked OPEN. Sources: P0-03 (rules), P0-02 (workflows), P0-SUM, [CLOSURE](../../research/phase-0/PHASE_0_CLOSURE.md). Labels: see [PRODUCT_REQUIREMENTS §0](PRODUCT_REQUIREMENTS.md#0-evidence-labels-used-across-the-pack).

## 1. Roles and authority (rules BR-ROLE)

| Rule | Statement | Status |
|---|---|---|
| BR-ROLE-01 | Secretary can do everything below, including supervise, review, correct, cancel (D2, D5) | APPROVED |
| BR-ROLE-02 | Operator can create assigned milk and feed entries only (D3, D4) | APPROVED |
| BR-ROLE-03 | Operator cannot correct, cancel, edit rates, post payments/advances, adjust stock, see reports | PROPOSED (DR-22) |
| BR-ROLE-04 | Operator sees farmer balance? **Default: no.** Sees only entry confirmation (name, quantity, amount of that entry) | PROPOSED, DR-02 |
| BR-ROLE-05 | Operator may **flag** own just-saved entry for secretary review; cannot change it | PROPOSED |
| BR-ROLE-06 | Approval authority for advances, large payments, deductions follows society bye-laws | OPEN (DR-05); until known, secretary only |
| BR-ROLE-07 | Existing roles MANAGER, ACCOUNTANT, VIEWER are not in the confirmed model; disabled by default, VIEWER may become AUDITOR | PROPOSED, DR-22 |

## 2. Milk collection and pricing

| Rule | Statement | Status |
|---|---|---|
| BR-MILK-01 | Entry fields: farmer, collection date, session, milk type (cow/buffalo), quantity, FAT %, SNF % (if used by rate method), operator, entered-at | EXISTING (fields) / PROPOSED (session) |
| BR-MILK-02 | Quantity unit (litre or kg) and scale/precision | OPEN (DR-03); stored as Decimal128 with unit field |
| BR-MILK-03 | Rate is chosen by **collection date**, milk type and chart in force; later chart changes never alter saved amounts | PROPOSED; fixes DEF-08 |
| BR-MILK-04 | Amount = domain `rate_engine(chart, inputs)`; the engine stores a `rate_snapshot` (chart id, version, inputs, rate, rounding rule, result) | PROPOSED |
| BR-MILK-05 | Implemented formula today: linear, `base_rate`, `fat_factor`, `snf_factor`, `min_rate` (`milk_rate_service.py`; P0-03 §1.2). It is **one candidate method**, adopted only if the real society chart matches | EXISTING / OPEN (DR-03) |
| BR-MILK-06 | Rounding: ROUND_HALF_UP exists (P0-06 T6). Where rounding happens (rate, entry, day, bill) is a society rule | OPEN (DR-03); configurable `rounding_policy` |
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
