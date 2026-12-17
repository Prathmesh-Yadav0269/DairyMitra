# 07 — User Experience and Accessibility

- Project: DairyMitra · Owner and sole author: Prathmesh
- Evidence base: **thin.** No user interviews, field observation or published usability study for Indian dairy societies was retrieved. Most content is C (practitioner reasoning) or R (recommendation). It is a **hypothesis set to test with real users**, not a design spec.
- Baseline notes (static read, S16): a 42 KB translation catalogue `src/core/i18n.py` supports English, Hindi and Marathi. Translation quality and coverage were **not reviewed** by a native speaker.

## 1. Users and their needs (hypotheses to validate)

| User | Main tasks | Needs | Risks if the UI is wrong |
|---|---|---|---|
| Society administrator | Set up users, rates, society details. | Few, safe, well-explained settings. | A wrong rate or role setting silently harms everyone. |
| Manager or secretary | Approvals, farmer dues, dispatch, committee reports. | Clear summaries, exceptions first. | Decisions on wrong numbers. |
| Accountant | Payment batches, ledgers, reconciliations, statutory books. | Exact figures, filters, exports, audit trail. | Rounding disputes, missing vouchers. |
| Collection operator | Enter 50–300 farmer entries in a rush at fixed hours. | Speed, big targets, forgiving but safe entry, instant slip. | Wrong farmer, wrong FAT/SNF, double entry, queue delays. |
| Read-only user (committee member, auditor) | View and download. | Plain reports, no edit buttons. | Accidental edits if view and edit look alike. |
| Farmer (not in the baseline, V) | Check slips and balance. | Marathi, simple, print or WhatsApp. | Disputes if statements are unclear. |

Time pressure is the key design driver for the operator: sessions are short and the line is waiting (C, V: observe it).

## 2. Language (R, V)

- Marathi, Hindi and English are all required by the brief. **Marathi-first** for farmer-facing slips and statements and operator screens, in a Maharashtra context (V: confirm target region).
- Use real terms societies already say ("दूध संकलन", "फॅट", "एसएनएफ", "बिल", "उचल"). Take them from society documents and the union's forms, not from machine translation (V).
- Numerals: Devanagari or Western digits is a user preference (V). Rupee and decimal formats must be consistent.
- Fonts and printing: Devanagari must render correctly on the server, in PDFs and on thermal slips (printer language support is V).
- Language is per-user, not global, so an accountant can work in English while an operator uses Marathi (R).

## 3. Low digital literacy (R)

1. One screen per task, with the most frequent action first.
2. Large, high-contrast controls and large numerals for quantity, FAT, SNF and amount.
3. Never rely on colour alone. Pair it with text or icons.
4. Confirmation screen that repeats farmer name and amount in large type before saving.
5. Plain-language errors with a next step ("FAT must be between 0.5 and 15"), not codes.
6. Photos of the farmer or a number plate are not needed, but a **farmer search by code, name or village** is.
7. Short training mode with sample data (never real farmer data).

## 4. Data-entry accuracy (R)

- Keyboard-first flow: farmer code, quantity, FAT, SNF, Enter to save, the cursor returns to the farmer code field.
- Range and plausibility warnings (for example SNF below FAT-implied norms) that require a tick to override.
- Duplicate warning (same farmer, date, session).
- Show the computed rate and amount live so the operator and farmer can see the result.
- Day-open and day-close with a count check (litres and entries) before the day is locked.
- Corrections require a reason, and the original stays visible.

Streamlit note (C): the full-script rerun model and form focus handling make true rapid-entry UX hard. Test an operator on the real screen before accepting it (doc 06 §3).

## 5. Slow or unreliable internet (R, V)

- Rural connectivity is uneven (C). Measure it at the target society.
- Options, in order of complexity: (a) run the collection app on a local machine at the society (local database) and sync later, (b) a lightweight offline-first client with a queue, (c) online-only with graceful error messages.
- Online-only has the failure mode that an operator cannot record milk while the link is down. That needs an agreed paper fallback and a later bulk-entry screen with date and session control.
- Offline brings conflict and duplicate problems, so it must be designed with unique entry IDs (doc 06 §2.4).
- Decision: Phase 1, after measuring connectivity.

## 6. Devices (R, V)

| Device | Likely use |
|---|---|
| Desktop or laptop | Operator counter, accountant. |
| Tablet | Manager, field use. |
| Mobile | Farmer statement viewing, manager dashboard. |
| Thermal printer (58/80 mm) | Receipts. |

Confirm what devices societies actually own and whether analysers connect by serial, USB or Bluetooth (V).

## 7. Financial statements and reports (R)

- Every statement shows: period, farmer, each line, totals, the rate-chart version used, deductions with reasons, and net payable.
- Number format and rounding stated.
- Print-friendly layout and PDF. WhatsApp sharing of PDF is a common expectation in the market (B, W8) but carries privacy considerations (doc 05).
- Reports start with exceptions (negative balances, unpaid, mismatches).

## 8. Accessibility standards

- Use WCAG 2.2 (W3C) as a reference for contrast, focus order, target size and labels. **The standard was not retrieved in this phase**, so cite it from the source in Phase 1.
- Indian government accessibility guidelines (GIGW 3.0) may be relevant only if the system is offered to government bodies (C, V).
- Test with real users using screen magnification and a larger font. Accessibility for visually impaired users is likely a secondary need, but is cheap to start with good labels.

## 9. Research to run (R)

1. Observe two or three collection sessions, with permission, and time each entry.
2. Interview one secretary, one accountant and one operator at two different societies and one private collection centre.
3. Test paper prototypes of the entry screen and the farmer statement in Marathi.
4. Ask farmers what they want on a slip.


---

## Final validation addendum (2026-12-18)

- Entire document remains ASSUMPTION / RECOMMENDATION / REQUIRES SOCIETY VALIDATION. No usability evidence was gathered. Only fact: translation catalogue file exists (VERIFIED, static). Its quality is NOT verified.
- DPDP Rule 6 (VERIFIED, S19) requires access control and logging. Farmer-facing statements shared over WhatsApp or print therefore need a consent and data-minimisation decision (REQUIRES PROFESSIONAL CONFIRMATION).
- WCAG 2.2 and Indian accessibility guidelines: not retrieved. Cite from W3C and the government source in Phase 1.
- Highest-value next step (RECOMMENDATION): observe a real collection session before choosing the entry UI.
