# DairyMitra — UX and Workflows (Phase 1 Planning)

- Owner and sole author: Prathmesh · Status: **PROPOSED — not approved.** Screens below are planned unless marked EXISTING (page file present in `src/ui/pages`, not run). Needs: P0-07 (UX research; hypotheses only, no user observation yet).

## 1. Navigation (PROPOSED)

Roles: SECRETARY, OPERATOR, read-only AUDITOR (proposed, DR-22; AUDITOR sees Reports and Audit history only). Role-filtered sidebar; default language chosen per user (en/hi/mr, EXISTING catalogue `src/core/i18n.py`).

| Group | Secretary | Operator |
|---|---|---|
| Today | Dashboard (pending flags, today's totals) | Today's Entry (no farmer balances; DR-02 unresolved) |
| Entry | Milk entry, Feed issue (same screens as operator) | Milk entry, Feed issue (only if assigned) |
| Review | Entry Review (flagged, today, search), Corrections | My entries today (read-only; amount column pending DR-02) |
| Farmers | Farmer register, Farmer account/statement | — |
| Money | Payments, Advances, Deductions, Bills/Periods | — |
| Stock | Items, Purchases, Adjustments, Suppliers | — |
| Rates | Rate charts | — |
| Reports | Reports and exports | — |
| Admin | Users and assignments, Audit history, Settings, Backup status | — |
| Insights | Analytics, forecasts, AI advice (EXISTING, advisory) | hidden |

## 2. Screen inventory

| ID | Screen | Role | Status | Requirements |
|---|---|---|---|---|
| S01 | Login | all | EXISTING `login_page.py` | FR-AUTH-01 |
| S02 | Dashboard | secretary | EXISTING `home_page.py`, extend | FR-RPT-01 |
| S03 | Milk entry | operator, secretary | EXISTING `milk_collection_page.py`, redesign | FR-MILK-01..03 |
| S04 | Feed issue | operator, secretary | EXISTING `feed_sales_page.py`, redesign | FR-FEED-01 |
| S05 | Entry review and correction | secretary | PLANNED (partial in existing pages) | FR-MILK-04, FR-AUD-01, FR-CALC-01 |
| S06 | Farmer register | secretary | EXISTING `farmers_page.py` | FR-FARM-01 |
| S07 | Farmer account and statement | secretary | PLANNED (existing `farmer_payments_page.py`) | FR-ACC-01 |
| S08 | Payments / advances / deductions | secretary | EXISTING `farmer_payments_page.py` | FR-PAY-01..03 |
| S09 | Bills and periods | secretary | PLANNED | FR-BILL-01/02 |
| S10 | Rate charts | secretary | PLANNED dedicated screen (no separate rate page file exists; any rate UI inside `milk_collection_page.py` is unverified) | FR-RATE-01..04 |
| S11 | Inventory, purchases, suppliers | secretary | EXISTING | FR-FEED-02 |
| S12 | Reports and exports | secretary | EXISTING `reports_page.py` | FR-RPT-01/02 |
| S13 | Users and assignments | secretary | EXISTING `users_page.py`, extend | FR-ROLE-01/02 |
| S14 | Audit history | secretary | EXISTING `audit_page.py`, extend with revisions | FR-AUD-01/02 |
| S15 | Settings (society, cycle, rounding, backdate window) | secretary | PLANNED | DR-03, DR-23 |
| S16 | Analytics, forecasting, AI, models, simulations | secretary | EXISTING, frozen | FR-AI-01 |

## 3. Role workflows

### 3.1 Operator: milk entry (target ≤ 5 keystroke groups per entry, PROPOSED, to validate by observation)
1. Open S03 (session and date prefilled; backdating locked).
2. Type member code or name → farmer confirmed on screen.
3. Enter quantity, FAT, SNF (milk type from farmer default, editable).
4. Review preview: rate, amount, "Save".
5. Save once. The form's idempotency key lives in session state across reruns; the button locks while saving. On success (or a replayed result) the key rotates and the next entry starts. On an error or timeout the key is kept so retrying is safe ([architecture §6.3](SYSTEM_ARCHITECTURE.md#63-idempotency-single-mechanism)). Confirmation shows farmer and quantity; whether the entry's amount is shown to operators is pending DR-02. Next entry focuses the farmer field.
6. Errors: out-of-range, inactive farmer, unassigned entry type, duplicate (shows original) — message in user's language.
7. Mistake after save: operator taps "Flag for review" with note; cannot edit.

### 3.2 Operator: feed issue
Same pattern: farmer → item → quantity → CASH/CREDIT → save. Stock shortfall blocks save.

### 3.3 Secretary: review and correct
S05 lists entries filterable by date, operator, flagged, status. Select → edit form shows current vs proposed values and **requires reason**. Confirm dialog states financial effect ("farmer balance changes by −₹X; 1 open bill will be marked stale"). Save runs the recalculation in [BUSINESS_RULES §7](BUSINESS_RULES.md#7-recalculation-d7). Closed-period case shows adjustment option or reopen (DR-25).

### 3.4 Secretary: cancel
Same screen, action Cancel, reason mandatory, confirm. Repeat attempt shows "already cancelled".

### 3.5 Secretary: payment, advance, deduction
Choose farmer → statement shown → enter type, amount, mode, note → system shows payable cap → confirm → ledger line. Failed transfer: "Reverse and re-enter".

### 3.6 Secretary: bill period
Choose cycle → preview per-farmer totals and reconciliation → close period → statements print/export. Stale bills show a banner and regenerate.

### 3.7 Secretary: rates
Create new chart version with effective date → preview using sample inputs → re-auth → activate.

### 3.8 Secretary: setup, backup, audit
Users and assignments; view revision history per entry; confirm last verified backup date (FR-OPS-01).

## 4. Responsive and accessibility (PROPOSED; DR-21)

Single-column forms on narrow widths; touch targets large; large-font toggle; high-contrast colours; no meaning conveyed by colour alone; keyboard-only entry on S03/S04. Streamlit limits (full rerun, no offline) are known (P0-06 §3). **If observation shows operators need faster entry, DR-13 decides** between tuned Streamlit forms and a separate lightweight entry surface; that decision is not made here.

## 5. Localization

- EN/HI/MR catalogue EXISTING; Marathi-first recommendation (P0-07 §2, hypothesis).
- Rules: every new string via catalogue key; CI check for missing keys in all three languages; numerals and ₹ format consistent; dates `DD/MM/YYYY`.
- Marathi/Hindi dairy terms (for example FAT, SNF, slip, advance) must be **reviewed by a Marathi-speaking society user** before release (DR-26). Machine-style translations are not accepted as final.
- Printed slips and statements follow the user's language setting; society letterhead optional.
