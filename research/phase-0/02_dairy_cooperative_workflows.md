# 02 — Dairy Cooperative and Private-Dairy Workflows

- Project: DairyMitra · Owner and sole author: Prathmesh
- Evidence grade: nearly all content is **C (practitioner convention, unverified) or R (recommendation)**. No official procedure manual was retrievable in this session. Every workflow needs validation with a real society (doc 09, section V).
- "Baseline" notes describe what the DairyMitra source code appears to do, read statically (S16). Nothing was run or tested, so none of it counts as verified working.

> [!WARNING]
> Do not assume every cooperative follows these steps. Treat them as a hypothesis checklist for interviews.

## 1. Farmer registration and membership

| Aspect | Detail |
|---|---|
| Who | Secretary or manager. Committee approval for cooperative members (C). |
| Records | Name, village, contact, bank account, ID documents (Aadhaar use is regulated, see doc 05), member number, share amount, nominee, admission date, milk-supplier type (member or non-member), photo (optional). |
| Calculations | Share capital paid versus due. Entrance fee (if any). |
| Business rules | Eligibility and share price come from the bye-laws (V). Some societies allow non-member suppliers (V). One farmer should have one code. |
| What can go wrong | Duplicate farmers. Wrong bank details, so payments fail. Members who have died or left but stay active. |
| Controls | Unique code and contact checks. Approval step. Bank detail verification (penny-drop or passbook copy). Inactive status, never deletion. |
| Reports | Member register, new and exited members, KYC-incomplete list. |
| Baseline | `farmers` collection with a unique farmer code (`uq_*` indexes) and contact validators. No membership or share-capital fields were found in the file listing (V). |

## 2. Animal and farmer records

| Aspect | Detail |
|---|---|
| Who | Secretary, plus veterinary or artificial insemination (AI) worker if the society offers those services. |
| Records | Number and type of animals (cow, buffalo, crossbred), breed, calving and AI dates, ear-tag ID (Bharat Pashudhan / NDLM tags exist, V), health and vaccination. |
| Rules | Optional for a basic society. Important for unions' productivity programmes. |
| Risks | Over-scoping. Stale data. |
| Controls | Make it optional. Keep it separate from the billing path. |
| Baseline | No animal module in the file listing. Cattle and animal records are an open scope question. |

## 3. Daily milk collection

| Aspect | Detail |
|---|---|
| Who | Collection operator, often one to three people per society. |
| Records | Date, session, farmer, milk type, quantity (litres or kg), FAT, SNF or CLR, rate, amount, operator, time, device (if any). |
| Calculations | Rate from chart or formula. Amount = quantity × rate, or the kg-FAT/kg-SNF method (doc 03). |
| Rules | One entry per farmer per session per day (V: some farmers pour twice or from several animals). Min/max plausible FAT and SNF. Sour or adulterated milk is rejected (V). |
| Risks | Wrong farmer code. Fat-finger FAT/SNF. Wrong milk type, so the wrong rate is applied. Duplicate entry on retry. Backdated edits. Operator collusion. |
| Controls | Farmer lookup by code and name. Range validation. Duplicate warning. Confirm screen. Locked edit after billing. Correction by new entry, not overwrite. Audit log. |
| Reports | Daily collection sheet, session totals, farmer-wise list. |
| Baseline | Service validates shift, FAT (0.50–15.00), SNF (4.00–15.00) and quantity (0.01–100000 L). Status values RECORDED / CORRECTED / VOIDED, and voided records cannot be modified (read in `milk_collection_service.py`). Whether it blocks duplicate session entries was not confirmed. |

## 4. Morning and evening sessions

- Two sessions per day is the norm (B, W1). Some centres run a third or a different timing (V).
- Session cut-off times decide which "business day" a late entry belongs to (V).
- The session total at the society must reconcile with the milk dispatched to the union or chilling centre. Shrinkage or gain is tracked (C).
- Baseline: shift validator exists. Allowed values are not confirmed beyond "MORNING" as default.

## 5. Milk quantity, FAT and SNF measurement

| Aspect | Detail |
|---|---|
| Who | Operator. |
| Method | Electronic scale or measuring can. FAT by Gerber or electronic analyser. SNF via analyser or via CLR with a formula (formula variants conflict, doc 03). |
| Rules | Measurement unit (litres versus kg, with density about 1.03, C) must be decided and stated on the slip. |
| Risks | Uncalibrated scale or analyser. Manual-entry tampering. Temperature errors on CLR. |
| Controls | Calibration log. Device-to-software capture rather than typing. A sample-retest dispute process. |
| Reports | Calibration and dispute log. |

## 6. Rate charts and pricing

| Aspect | Detail |
|---|---|
| Who | The union sets the chart for cooperatives (B). The owner sets it for private dairies. The society manager loads it. |
| Records | Effective-from date, milk type, FAT×SNF grid or per-kg values, slab rules, minimum and maximum limits, source document reference. |
| Rules | A chart applies from a date. Old collections keep the old rate. Mid-period changes happen (V). |
| Risks | Wrong chart loaded. Overlap or gap in effective dates. Retroactive change that silently re-prices old bills. |
| Controls | Versioned charts. Two-person approval. Preview of the price at test points. Lock charts once used in a bill. |
| Reports | Rate-chart history and "rate used" on each slip. |
| Baseline | Supports a configured linear formula (`base_rate`, `fat_factor`, `snf_factor`, `min_rate`) with one active rule per milk type and an `effective_from` field. Rule-level slabs exist in the data shape (`slabs`). The service docstring says no prices are hardcoded. A full 2-D FAT×SNF grid import was not confirmed. |

## 7. Farmer-wise milk statements

- Who: manager or accountant. Read by the farmer (printed, WhatsApp or app).
- Content: a per-day or per-session list, with quantity, FAT, SNF, rate and amount. Total litres and total amount. Average FAT and SNF (weighted by quantity, V). Deductions and net payable.
- Risks: A statement that does not match the slip. Rounding differences.
- Controls: Generate statements from locked data. Show the rate-chart version. State the rounding rule.
- Language: Marathi is likely the main need for Maharashtra (see doc 07).

## 8. Advances, deductions and payments

| Aspect | Detail |
|---|---|
| Who | Accountant or manager. Committee approves large advances. |
| Records | Cash and kind advances, feed credit sales, loan instalments, share-capital contributions, other deductions, payment mode and reference, payer and date. |
| Calculations | Net payable = milk earnings − deductions − advances recovered. Instalment schedules. Interest if the bye-laws allow it (V). |
| Rules | Deduction priority and caps (for example, never go below zero) vary (V). Carry-forward of negative balances (V). Payment cycle is society-specific. |
| Risks | Over-recovery. Payment to the wrong account. Duplicate payment. Cash payment above tax-linked limits (doc 05). |
| Controls | Payment batch with maker–checker. Unique payment reference. Bank-file export reconciled to bank statement. Receipts. |
| Reports | Payment register, outstanding balances, advance ageing, payment-failure list. |
| Baseline | `farmer_payment_service.py` computes a farmer's balance on demand from collections, feed sales and payments (not stored as a running ledger), and supports partial or full settlements. Unique `payment_ref` index. Balances are converted with `float()` for output (doc 06). |

## 9. Cattle feed and inventory

- Who: storekeeper or secretary.
- Records: item, unit, supplier, purchase invoice, batch or lot, expiry (feed does expire, C), price, stock movements, farmer sales (cash or credit).
- Calculations: stock on hand = opening + purchases − sales ± adjustments. Valuation by weighted average or FIFO (V, the accountant decides). Margin = sale price − cost.
- Risks: Negative stock. Wrong unit conversion (bag versus kg). Unrecorded losses. Credit sold to defaulters.
- Controls: Every change is a stock movement with a reference. Physical stock-count reconciliation. Reorder alerts.
- Reports: Stock ledger, valuation, fast and slow movers, feed-credit ageing.
- Baseline: `inventory_items`, `stock_movements`, `feed_purchases`, `feed_sales`, with unique reference indexes. The architecture doc claims "atomic stock updates" (not verified here).

## 10. Purchase and sales

- Purchases: milk from farmers (workflow 3), feed and supplies from suppliers.
- Sales: milk to the union (cooperative) or to customers and buyers (private). Local milk sales, retail or institutional.
- Records: buyer or supplier, quantity, FAT and SNF (milk sales to the union are priced on union-side tests, V), rate, invoice or challan, payment received or due.
- Risks: Union test differs from society test, so the society bears a loss. Unpaid receivables.
- Controls: Dispatch challan reconciled to collections. Receivable ageing.
- Baseline: `milk_sales` exists (buyer types validated). Union-side reconciliation was not seen.

## 11. Expenses and accounting

- Who: accountant. Auditor yearly.
- Records: cash book, bank book, vouchers, expense heads, salaries, rent, electricity, depreciation, share capital, reserves.
- Rules: Statutory books follow cooperative rules and bye-laws (doc 05). Financial year runs April–March (India standard, A for the tax year at the law level but not retrieved here, so treat as C).
- Risks: Cash and bank mismatches. Missing vouchers. Mixing member money with society money.
- Controls: Double-entry or at least a reconciled cash and bank book. Month-end close. Auditor access.
- Reports: Cash book, ledger, trial balance, trading and profit-and-loss, balance sheet, receipts and payments.
- Baseline: `financial_transactions` collection and finance service. Whether it is a double-entry ledger or a transaction log was not determined (V, review in Phase 1).

## 12. Reports and management dashboards

| Audience | Needs |
|---|---|
| Operator | Daily sheet, session totals, today's pending slips. |
| Manager | Collection trend, farmers' dues, stock, cash position, quality (average FAT and SNF), union dispatch reconciliation. |
| Accountant | Payment register, ledger, trial balance, statutory forms. |
| Committee and general body | Annual report, surplus distribution, member-wise milk and bonus. |
| Union (cooperative) | Union-specific formats (V). |

Baseline: analytics, forecasting (Ridge, RandomForest, GradientBoosting) and SHAP explanations exist in code. Their value to a village society is unproven (see doc 09). Core statutory and statement reports need to be shown to work before AI features matter (R).

## 13. Employee roles and permissions

| Role | Typical tasks | Baseline role |
|---|---|---|
| Administrator | Users, setup, rates. | ADMIN |
| Manager or secretary | Oversight, approvals. | MANAGER |
| Accountant | Payments, finance, reports. | ACCOUNTANT |
| Collection operator | Collection entry, slips. | OPERATOR_STAFF |
| Read-only (auditor, committee member) | View. | VIEWER |

- Risks: Shared logins. An operator editing past entries. An accountant who can also add farmers (a segregation-of-duties problem).
- Controls: Individual logins. Least-privilege permissions. Maker–checker for payments and rate changes. Session timeout.
- Open: Which roles map to real society posts (secretary, chairman, committee, auditor) (V). Whether farmers need a login (portal or app) (V).

## 14. Audit trails and operational controls

- What to log: who, when, what, old and new values, reason, source (screen or import) and result (success or denied).
- Controls: Append-only logs. No deletion of financial records (void or reverse instead). Day-end lock. Backdating limits. Exception reports (voids, edits after billing, large manual rate overrides, failed logins).
- Baseline: `audit_logs` collection and an audit service. Immutability is not enforced by the database (see doc 06).

## Cross-cutting rules the research suggests (R)

1. Never overwrite. Correct by new entry or void with a reason.
2. Lock a period once it is billed or paid, and reopen it only with approval.
3. Show on every slip which rate chart version and rounding rule produced the amount.
4. Keep every rule that varies by society (cycle, rounding, deduction order, session times) as a configuration with an effective date.

---

## Final validation addendum (2026-12-18)

- Labels: sections above use older grades. Mapping: A→VERIFIED, B/C→ASSUMPTION, R→RECOMMENDATION, V→REQUIRES SOCIETY VALIDATION.
- **VERIFIED (NDDB S17):** in the Anand-pattern DCS, members bring milk to a collection centre, milk is tested and payment is based on fat and SNF percentages. Year-end patronage bonus is based on the quantity poured. Unions supply feed, veterinary care and AI. So workflows 1, 3, 5, 6, 8 and 9 exist in the cooperative model at that level of generality.
- **ASSUMPTION / REQUIRES SOCIETY VALIDATION:** everything about operators, sessions, slips, cycles, deductions order, controls and reports. No primary document describes these steps. Do not treat the tables as an official procedure.
- **VERIFIED (code, static):** the baseline's collection statuses RECORDED/CORRECTED/VOIDED, validation ranges, derived farmer balance and unique payment reference are in the repository. Not executed, so working behaviour is **not verified**.
- Workflow 14 (audit): immutability is not enforced by the database. VERIFIED absence of any DB-level enforcement in the files read; RECOMMENDATION as in doc 06.
