# DairyMitra — Phase 0 Executive Summary

- Owner and sole author: Prathmesh · Date: 2026-12-18 · Status: **research complete in draft, validation incomplete. Not approved.**
- Evidence grades (A retrieved and read · B search-summary lead · C domain knowledge · R recommendation · V needs validation) are defined in doc 01.

## 1. What was researched

Indian dairy structure; fourteen operational workflows; pricing and accounting rules; existing dairy software; legal and compliance; the current stack (Python 3.11, Streamlit, MongoDB); user experience; and hosting. Method: 30+ web queries and page fetches, 14 official or vendor pages read in full or in part, and a **read-only static inspection** of the DairyMitra repository. Nothing was run or changed.

## 2. What was discovered

1. **Pricing is a society-specific business rule, not a constant.** FAT/SNF pricing exists as a per-kg method, a 2-D chart or a linear formula. Rounding choice alone changes a bill by a paisa or more (doc 03 §1.3). DairyMitra implements one linear formula.
2. **Backdated entries are a real design gap.** The rate lookup in the code takes no date. It uses the one currently active rule, so a rate change could mis-price older entries (doc 06 T7).
3. **The code has no tenant concept, no database transactions, and stores money as floats** (computed in `Decimal`). These are design gaps, not stack limits: MongoDB documents multi-document transactions on replica sets and a `Decimal128` type (S7, S9).
4. **Tests run on an in-memory fake**, so database behaviour is unproven. They were not run here.
5. **Streamlit Community Cloud sleeps apps after 12 hours without traffic (official, S2)** and allows one private app. Atlas Free has no production backups (private preview only, S6). Both are **prototype-only**.
6. **Vendors span about ₹960 a year to ₹20,000 a month in listed prices** (S12, S14, vendor claims). A village society's willingness to pay is unknown.
7. **DPDP Rules 2025 were notified on 13–14 Nov 2025 and main duties start about 13 May 2027** (VERIFIED from the Rules text, S19: Rules 1, 2, 17–21 on publication; Rule 4 after one year; Rules 3, 5–16, 22, 23 after 18 months). The society is probably the data fiduciary and DairyMitra's operator a processor ([PRO]).

## 3. What matters most for DairyMitra

- Get **one real society's rate chart, bye-laws, slip and books** before any design work. Everything else is hypothesis until then.
- Decide the **scope and first customer** (cooperative, private collection centre or union, which state).
- Settle **tenancy, money storage, transactions and rate-by-date** before more modules are built on today's schema.
- Prove the **counter workflow** (operator speed, Marathi, slips, offline behaviour) before polishing analytics and ML.

## 4. Risks and opportunities

| Risks | Opportunities (hypotheses, V) |
|---|---|
| Building on unverified rules (rate formula, rounding, SNF from CLR, deduction order). | Marathi-first UX and clear statements may be under-served at the low-cost end. |
| Float money and no transactions risk silent reconciliation errors. | Auditable history and rate-chart versions as a trust feature. |
| Real farmer data on a free or shared host without backup or contract. | Multi-society management for federations or consultants. |
| Legal uncertainty: DPDP role, GST on feed, record retention. | Clean exports and statutory-format reports for auditors. |
| Competing against low-priced or union-supplied tools. | |
| Scope creep: AI and forecasting before billing correctness. | |

## 5. What remains uncertain

No primary NDDB, statute, regulation or competitor-demo evidence was obtained, and no users were consulted. Conflicts C1–C9 are listed in doc 09. Do **not** treat Phase 0 as complete until the validation work in doc 09 §3 and the professional questions in doc 05 §10 are answered or consciously deferred by Prathmesh.

## 6. Decisions for Phase 1 (for Prathmesh to approve)

1. First customer type and state, and single versus multi-society.
2. Business model and data role (hosted service versus software the society runs).
3. Tenancy model (doc 06 §2.2).
4. Money storage type and rounding policy (docs 03 and 06).
5. Rate model: effective-dated charts, 2-D grid support, manual-override rules.
6. Transaction and idempotency approach.
7. Offline and connectivity strategy and the operator-entry surface.
8. Production hosting target and backup and restore standard.
9. Position of AI and forecasting features.
10. How to correct the documentation inconsistencies, including the authorship line in `docs/ARCHITECTURE.md` (doc 06 T15, T16).

## Document index

01 industry · 02 workflows · 03 rules and calculations · 04 ERP comparison · 05 legal · 06 technical · 07 UX · 08 hosting · 09 gaps and questions. All are in `E:\dairymitra\research\phase-0\`.

---

# Final Decision Report (2026-12-18)

Labels: VERIFIED · RECOMMENDATION · ASSUMPTION · REQUIRES SOCIETY VALIDATION · REQUIRES PROFESSIONAL CONFIRMATION.

## Research completion status
**Desk research: substantially done. Phase 0 overall: NOT fully complete.** No real society documents or user observation were obtained, and the FSSAI, Maharashtra cooperative and GST primary texts were not retrieved. Documents 01–09 carry final validation addenda.

## Most important VERIFIED findings
1. NDDB (S17): Anand-pattern societies pay on **fat and SNF percentages**, with a year-end patronage bonus on **quantity poured**. No universal price formula is published there.
2. DPDP Rules 2025 (S19, G.S.R. 846(E), 13 Nov 2025): substantive duties start 18 months after publication (about 13 May 2027). Rule 6 sets minimum safeguards (encryption or masking, access control, logs, backups, one-year log retention, processor contracts). Rule 7: breach report to the Board within 72 hours. Act s.8(7): erase when purpose served unless law requires retention (S18).
3. Streamlit Community Cloud: sleeps after 12 hours of no traffic; one private app (S2, S3). Atlas Free: no production backups (private preview), no private networking, auto-pause after 30 days idle (S6).
4. MongoDB supports multi-document transactions on replica sets and a Decimal128 type (S7, S9).
5. Code (static): no tenant field, no transactions, float persistence for rate-rule values and FAT/SNF, rate lookup without date, tests on a fake DB.

## Critical business risks
- Building on unvalidated pricing, rounding, cycle and deduction rules (REQUIRES SOCIETY VALIDATION).
- Unclear first customer, legal role (fiduciary versus processor) and business model (REQUIRES PROFESSIONAL CONFIRMATION).
- Competition from low-priced vendor tools and union-supplied systems (ASSUMPTION).
- Storing real data before the DPDP and contract position is settled.

## Critical technical risks
- Tenancy retrofit cost grows with every module.
- Float money and missing transactions risk silent reconciliation errors.
- Backdated entries could be priced at the current rate (ASSUMPTION, needs a targeted check).
- Backup and restore undefined and untested. Audit logs not immutable.
- Counter-entry UX under Streamlit unproven.

## Unresolved items and classification
| # | Item | Class |
|---|---|---|
| 1 | First customer type, state, single versus multi-society | **Must resolve before development** |
| 2 | One real society's rate chart, bye-laws, slip and books | **Must resolve before development** |
| 3 | Operator and data-role model (hosted service versus society-run) | **Must resolve before development** |
| 4 | Tenancy model | **Must resolve before development** |
| 5 | Money storage type and rounding policy | **Must resolve before development** |
| 6 | Effective-dated rate model and manual-override rule | **Must resolve before development** |
| 7 | Transaction approach (replica set or compensating entries) | **Must resolve before development** |
| 8 | Backup target and restore drill | **Must resolve before development** (before any real data) |
| 9 | DPDP role and processor contract | **Must resolve before development** of production use |
| 10 | Offline or connectivity strategy and entry UI | Can resolve during development (after observation) |
| 11 | FSSAI minimum values and the society's acceptance limits | Can resolve during development (do not hardcode) |
| 12 | Maharashtra statutory register formats and electronic books | Can resolve during development |
| 13 | GST code and rates for feed, income-tax cash flags | Can resolve during development (configurable fields) |
| 14 | Bank payment file format | Can resolve during development |
| 15 | Production hosting vendor and quotes | Can defer to a later milestone |
| 16 | Analyser and scale integration | Can defer to a later milestone |
| 17 | AI and forecasting position | Can defer to a later milestone |
| 18 | Farmer portal or app | Can defer to a later milestone |
| 19 | Documentation phase and authorship line in `docs/ARCHITECTURE.md` | Can resolve during development (Prathmesh's decision; untouched) |
| 20 | WCAG and accessibility references | Can defer to a later milestone |

## Decisions required before implementation
Items 1–9 above, approved by Prathmesh.

## Recommended Phase 1 scope (RECOMMENDATION)
1. Pick one first customer and state. Collect anonymised sample artefacts and observe two sessions.
2. Write the product scope and a rules specification from those artefacts.
3. Design foundations only: tenancy, money type, effective-dated rate chart, idempotency and transaction approach, audit and backup design. Include a short prototype or tests against a real MongoDB replica set.
4. Define the security and privacy baseline from DPDP Rule 6/7 and the processor-contract position with a professional.
5. Core workflows to specify first: farmer register, collection entry, rate chart, farmer statement, payment batch. Defer AI, forecasting, farmer app and device integration.

**Verdict:** Phase 1 (planning and design, no feature build) **can begin**. Feature development should not begin until items 1–9 are resolved.
