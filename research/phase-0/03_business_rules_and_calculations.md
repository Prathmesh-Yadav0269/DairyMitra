# 03 — Business Rules and Calculations

- Project: DairyMitra · Owner and sole author: Prathmesh
- All rates, charts and amounts below are **illustrative numbers chosen by the researcher to show the arithmetic. They are NOT real society rates.** Real values must come from the society's official rate chart (V).
- Arithmetic in every worked example was recomputed by hand; the Phase 0 rules forbid running code, so nothing was executed.

## 1. FAT/SNF-based pricing methods

Several methods exist. Which one a society uses is a **V** item.

| Method | Idea | Evidence |
|---|---|---|
| A. Per-kg FAT and per-kg SNF ("two-axis") | Pay for the weight of fat and SNF delivered. | B (W1, W9). Described as the NDDB-inspired cooperative method. Primary NDDB document not retrieved. |
| B. 2-D rate chart (FAT rows × SNF columns) | The union publishes a grid with the price per litre (or per kg) for each combination. The operator looks up the price. | B (W9). |
| C. Linear formula: rate = base + a·FAT + b·SNF | A simplification of A or B. Often a union formula in practice (C). | **A for what DairyMitra does** (`milk_rate_service.py` line 327), C for how common it is in real societies. |
| D. FAT-only (or FAT and CLR) pricing | Older or smaller private setups. | C. |
| E. Total-solids (TS) pricing | Price on FAT+SNF together. | B (W9 mentions TS). |

### 1.1 Method A worked example (illustrative rates)

Assume ₹500 per kg FAT and ₹300 per kg SNF. A farmer delivers 10 L at 6.0% FAT and 9.0% SNF.

- kg FAT = 10 × 6.0 / 100 = 0.60 kg
- kg SNF = 10 × 9.0 / 100 = 0.90 kg
- FAT value = 0.60 × 500 = ₹300.00
- SNF value = 0.90 × 300 = ₹270.00
- Amount = ₹570.00. Effective rate = 570 / 10 = ₹57.00 per litre.

Unresolved (V): whether quantity is in litres or kg. If kg, the 10 L above would be about 10.3 kg (density ≈ 1.03, C) and kg FAT would change accordingly. A society must state this on the slip.

### 1.2 Method C worked example (the formula DairyMitra implements)

Code reading: `computed = round(base + FAT·fat_factor + SNF·snf_factor)`, then `rate = max(min_rate, computed)`, then `amount = round(quantity × rate)`. Rounding is `ROUND_HALF_UP` to 2 decimals.

Assume base 5.00, fat_factor 6.00, snf_factor 3.00, FAT 4.0, SNF 8.5:

- rate = 5.00 + 4.0×6.00 + 8.5×3.00 = 5.00 + 24.00 + 25.50 = **₹54.50 per L**
- Quantity 12.50 L → amount = 12.50 × 54.50 = **₹681.25**

### 1.3 Rounding is a business rule, not a detail

Quantity 10.25 L × ₹54.50 = 558.625 exactly.

| Rule | Result |
|---|---|
| ROUND_HALF_UP (DairyMitra today) | ₹558.63 |
| ROUND_HALF_EVEN ("banker's") | ₹558.62 |

Three identical sessions in a bill:
- Round each entry then add: 3 × 558.63 = ₹1,675.89
- Add then round once: 1,675.875 → ₹1,675.88

A one-paisa gap per bill matters when thousands of slips are summed or when two systems (society and union) disagree. **V:** Where does the society round (per slip, per day, per bill)? Does it round to a paisa, a rupee or 50 paise?

## 2. Cow versus buffalo

| Point | Evidence and status |
|---|---|
| Buffalo milk typically has higher FAT than cow milk. | B (W1, W9). General dairy knowledge (C). |
| Separate rate charts per milk type are standard. | B/C. DairyMitra keeps one active rule per milk type (A, code). |
| Mixed milk and crossbred cows may need their own chart or a declared rule. | C, V. |
| Minimum quality for acceptance, such as the lowest FAT or SNF a society will take. | V. Society or union rule. **Not the same as the FSSAI standard** (see doc 05). |

## 3. Rate-chart validity and history

- A chart is valid from an effective date (and sometimes until a stop date). New collections use the chart in force on the **collection date**, not on the entry date. (R, standard sound practice)
- **Finding in the baseline (A, static read):** `resolve_applicable_rate` takes no date. It picks the single currently active rule for the milk type. A backdated entry made after a rate change would be priced at the **new** rate, and a rate change does not stop edits from re-pricing old records if recalculation is run (the correction path was not fully read). This is a design question for Phase 1, not a proven bug.
- Rules to confirm (V): how often rates change (daily, 10-day, monthly), who announces them, whether the union backdates rates, and how bonus or incentive per litre is handled.

## 4. Backdated entries and corrections

| Case | Recommended rule (R) | Validate (V) |
|---|---|---|
| Entry forgotten for yesterday | Allow within N days. Require a reason. Log it. | What is N? |
| Entry after the bill is paid | Block. Raise a supplementary adjustment in the next bill. | Do societies reopen paid bills? |
| Wrong FAT or SNF found | Correct with a new version, the old kept, difference carried to the next payment. | Who approves? |
| Wrong farmer | Void and re-enter, with approver. | |
| Milk rejected (sour, adulterated) | Record the rejection with the reason, quantity and test result and zero or reduced amount. | Rejection price rules (V). |

Baseline: statuses RECORDED, CORRECTED and VOIDED exist and voided records cannot be modified (A, static).

## 5. Farmer payment cycles

- Common cycles named in a B-grade source: 10-day (1–10, 11–20, 21–end of month). Others (daily, weekly, 15-day, monthly) are plausible (C). Which applies is **V**.
- Cut-off timing: payment date versus period end (V).
- Payment mode: cash, bank transfer or UPI. Tax-linked limits are in doc 05.

## 6. Advances and deductions

Net payable formula (R, structure only):

```text
Net payable = Σ milk amounts in period
            − feed or goods credit recovered
            − cash advance recovered
            − other deductions (loan instalment, share, welfare, etc.)
            + incentives or bonus (if any)
```

Worked example (illustrative):

| Item | ₹ |
|---|---|
| Milk earnings, 1–10 of month | 12,000.00 |
| Feed credit recovered | −2,500.00 |
| Advance instalment | −1,000.00 |
| **Net payable** | **8,500.00** |

Rules to confirm (V): deduction order, whether deductions are capped at earnings, negative-balance carry-forward, advance interest (if any), and written approval limits.

Weighted average FAT (do not simple-average): 10 L at 4.0% and 20 L at 5.0% gives (10×4.0 + 20×5.0)/30 = 140/30 = **4.67%**, not 4.50%.

Baseline (A, static): balance is computed on demand from collections, feed sales and payments (`farmer_payment_service.py`, `_compute_balance_for_doc`) rather than from a stored ledger. This gives a clean single source of truth but needs period-lock and performance design (doc 06).

## 7. Milk rejection and cancellation

- Separate **rejection** (milk was refused at the counter, so no purchase), **void** (entry was a data error) and **correction** (data fixed). Each needs its own reason code and report (R).
- Rejected milk should be recorded for quality statistics even with ₹0 value (R).
- V: Is rejected milk returned, bought at a discount, or used locally?

## 8. Stock valuation (feed and inventory)

| Method | Note |
|---|---|
| Weighted average cost | Simple. Common for bulk commodities (C). |
| FIFO | Needs batch tracking. |
| Specific lot | For items with expiry. |

Which method the society's auditor accepts is **V** (accountant). Mixed methods inside one society are an error source.

Example (weighted average): buy 100 bags at ₹1,200, then 50 bags at ₹1,260. Cost = (100×1,200 + 50×1,260) / 150 = (120,000 + 63,000)/150 = **₹1,220 per bag**. Sell 40 bags: cost of goods sold = ₹48,800. Closing stock 110 bags at ₹1,220 = ₹134,200.

## 9. Feed purchase and sale

- Purchase: supplier invoice, GST status (doc 05), landed cost, stock-in.
- Sale: to farmer, cash or credit. Credit becomes a deduction in the next milk bill. A sale margin can be fixed or percentage-based (V).
- Price control: some union-supplied feed has a union-fixed retail price (V).

## 10. Financial reconciliation (R)

Identities a reviewer can test in Phase 1:

1. Σ session quantities = Σ farmer quantities = dispatch to union + local sales + loss or gain (documented).
2. Σ milk amounts on farmer statements = milk purchase expense in the ledger.
3. For each farmer: opening balance + earnings − deductions − payments = closing balance.
4. Bank-file total = Σ individual payment lines = bank statement debit.
5. Feed: opening stock + purchases − sales ± adjustments = counted stock.
6. Cash book closing = physical cash count.

## 11. Rules that look settled but are not (V)

- Whether SNF is measured or derived from CLR. A B-grade summary gave `SNF% = CLR/4 + 0.25×FAT + 0.44`. Other published forms exist (for example `CLR/4 + 0.2×FAT + 0.14`, from general knowledge, grade C). **Do not implement any CLR formula until the society or union names the one it uses.**
- Whether a minimum FAT or SNF cut-off applies and what the penalty is.
- Whether incentives (per-litre bonus, can-cleaning, cooling) exist.
- Whether the patronage bonus is on litres, on amount or on FAT/SNF.
- Share capital contribution and deduction schedule.


---

## Final validation addendum (2026-12-18)

- **VERIFIED (S17, NDDB):** Anand-pattern societies pay on **fat and SNF percentages**, and the patronage bonus is on **quantity of milk poured**. This narrows §11's open question: bonus basis is quantity for Anand-pattern DCS, but a given society's bye-laws may differ. REQUIRES SOCIETY VALIDATION.
- **No universal formula exists in any source read.** NDDB's page does not publish a formula or chart. The per-kg FAT/SNF method (§1.1), the 2-D grid and the CLR→SNF formula all remain ASSUMPTION from secondary summaries. Nothing here should be hardcoded.
- **VERIFIED (code, static, `milk_rate_service.py`):** `rate = max(min_rate, round(base + fat×fat_factor + snf×snf_factor))`, `amount = round(qty × rate)`, `ROUND_HALF_UP` 2 dp; rate lookup has no date parameter (uses the active rule); a manual rate bypasses the rule; stored rule values are written with `float(...)`.
- **ASSUMPTION:** the effect on backdated entries (priced at the then-active rule). The correction/recalculation path was not read. Needs a targeted read or test in Phase 1.
- **REQUIRES SOCIETY VALIDATION:** rounding point, rate change frequency and backdating, rejection treatment, payment cycle, deduction order, stock valuation method.
- **REQUIRES PROFESSIONAL CONFIRMATION:** stock valuation method acceptable to the society's auditor.
- Worked examples remain illustrative and hand-checked, not real rates.
