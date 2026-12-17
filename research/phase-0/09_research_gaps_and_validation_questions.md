# 09 — Research Gaps and Validation Questions

- Project: DairyMitra · Owner and sole author: Prathmesh
- Purpose: list what Phase 0 could **not** establish, where sources conflict, and the questions that only real dairy-society users, official documents or professionals can answer.

## 1. Conflicting or uncertain findings

| # | Topic | Conflict | Resolution used | Next step |
|---|---|---|---|---|
| C1 | Streamlit sleep policy | Official docs (S2): 12 hours of no traffic. A search summary: 24 h on Tue–Fri, 72 h on Sat–Mon. | Official page preferred (A over B). | Re-check at deploy time. |
| C2 | Streamlit resource limits | Search summaries give CPU, RAM and storage figures. The official status page read (S5) lists none. | Figures marked unverified. | Find the current official limits page or test empirically. |
| C3 | FSSAI cow and buffalo minimum FAT/SNF | Sources conflict: 3.2/8.3 versus 3.5/8.5 (cow), 5.0/9.0 versus 6.0/9.0 (buffalo), plus state variation. | No value adopted. | Read the Regulations' milk section directly. |
| C4 | Number of DCS and members | Range of 2.02–2.36 lakh societies and about 1.72 crore members from one summary. | Not used. | Take one dated figure from NDDB or the Ministry. |
| C5 | Cattle feed GST | Summary says nil-rated. The researcher recalls classification and rate changes. | Marked unknown. | CA confirmation with the current notification. |
| C6 | SNF from CLR formula | One summary: `CLR/4 + 0.25F + 0.44`. Other published forms differ. | None adopted. | Ask the society or union which formula they use. |
| C7 | Atlas Free ops limit and inactivity pause | Numbers from summaries only. | Existence only (S6). | Read the current Atlas limits page in full. |
| C8 | Phases complete | `ARCHITECTURE.md` says phases 1–4, `DEPLOYMENT_AND_OPERATIONS.md` says 1–5 complete. | Neither is accepted as proof. | Prathmesh to confirm. |
| C9 | Authorship line | `docs/ARCHITECTURE.md` line 3 lists "Sakshi and Prathmesh" as writers, while the project owner instruction says Prathmesh only. | Left unchanged (Phase 0 prohibits edits). | Prathmesh to decide and approve any correction. |

## 2. What Phase 0 did not cover

1. **No primary NDDB or Ministry source** was retrieved. Several NDDB URLs returned 404, and the search tool returned redirect links. Industry structure rests on B-grade summaries.
2. **No real society's rate chart, bye-laws, slip or register** was seen.
3. **No user interviews or observation.**
4. **Statutes and rules were not read** (MCS Act, FSSAI Regulations, GST notifications, Income Tax Act sections, DPDP Rules text).
5. **Competitor products were not trialled.** Only home pages and an aggregator listing were read.
6. **Other hosting platforms** (VPS, PaaS) and their ₹ prices were not researched.
7. **The DairyMitra application was not run, and its tests were not run.** Code was read statically, so no feature is verified as working.
8. **Hardware** (analyser and scale protocols, thermal printers) not researched.
9. **Other states'** cooperative laws and union practices not researched.
10. **Peer-reviewed literature** on dairy cooperatives and rural digital adoption was not searched.
11. **Accessibility standards text** (WCAG 2.2) not retrieved.
12. **CERT-In directions** and the IT Act security rules not retrieved.

## 3. Validation questions for real dairy societies

Mark each answer with the society name, role, date and whether a document supports it.

### 3.1 Organisation
1. Is the society cooperative, private, producer company or an agent of a union? Which union? Which state?
2. How many members and non-member suppliers? How many deliver twice daily? Daily litres, cow versus buffalo share?
3. Who works there, and what is each person's title and daily job? Who may approve what?
4. Which bye-laws, rate chart and forms were issued by the union? May we see blank copies?

### 3.2 Collection
5. How is quantity measured (litres or kg)? With what scale or can?
6. How are FAT and SNF measured? By hand, analyser, or CLR? If CLR, which formula?
7. What are the session times and the cut-off for a late farmer?
8. How often does a farmer pour more than once per session?
9. Which mistakes happen most often? How are they found?
10. What happens when the internet or electricity fails?
11. Is there a printed slip? SMS? WhatsApp? App?

### 3.3 Rates and pricing
12. Who sets the rate, how often does it change, and is it ever backdated?
13. Is the rate a 2-D chart, a per-kg price or a formula? May we see the real chart?
14. Where does the society round (slip, day, bill, rupee)?
15. What is the minimum FAT or SNF for acceptance and what happens below it?
16. Are there incentives or penalties (cooling, hygiene, quality, volume)?

### 3.4 Billing and payment
17. Payment cycle (daily, weekly, 10-day, 15-day, monthly)? Payment mode and share paid by cash?
18. Deduction types and order? Is there a cap? What happens to negative balances?
19. Advance rules, limits, approvals, interest?
20. How are failed bank transfers or wrong accounts handled?
21. How is a bank payment file prepared today?

### 3.5 Inventory and accounts
22. Which items do you sell, on credit or cash? Is the price set by the union?
23. How do you value stock? Who counts it and how often?
24. Which books do you keep, in what format? Who audits and when?
25. Which statutory reports does the registrar or union need from the society?
26. What do you reconcile daily and monthly?

### 3.6 Controls and trust
27. Who may change a past entry? Has anyone disputed a slip? How was it settled?
28. What does the auditor ask for? What went wrong in the last audit?
29. Do farmers have a login or app? Do they want one?

### 3.7 Technology and cost
30. What software, if any, is used now? Cost per year? What do you like and dislike?
31. Devices owned (PC, tablet, phone, printer, analyser, scale)? Who maintains them?
32. Connectivity quality and cost. Who pays for it?
33. What would you pay per month for software that does everything above?
34. Who owns the society's data when you stop using a vendor?

### 3.8 Language and ability
35. Which language does each user prefer on-screen, on paper, and by message?
36. Who has trouble reading? Who needs large fonts?

## 4. Questions for professionals (CA or lawyer)

See doc 05 §10.

## 5. Questions for Prathmesh (Phase 1 inputs)

1. Who is the first customer: a village cooperative, a private collection centre, or a union? In which state?
2. Single society or multi-society from the start?
3. Is DairyMitra a hosted service run by you (processor), software the society runs itself, or both?
4. Is the AI and forecasting module part of the first product or deferred?
5. How much time and money can you commit to hosting, support and compliance?
6. Do you have access to one friendly society for observation and sample (anonymised) data?

---

## Final validation addendum (2026-12-18)

### Conflict register: status after validation
| # | Status |
|---|---|
| C1 Streamlit sleep | **RESOLVED**: 12 hours (S2). |
| C2 Streamlit resources | Still open. Not in official page read. |
| C3 FSSAI FAT/SNF | **OPEN.** Primary regulation not retrievable this phase. Buffalo FAT still 5.0 vs 6.0 in sources. Cow 3.2/8.3 appears consistently in secondary sources only. |
| C4 DCS/member counts | **OPEN.** NDDB pages found do not carry them. |
| C5 Feed GST | Improved (secondary: nil under Notification 10/2025-CT(Rate)). **Needs CA.** |
| C6 CLR→SNF formula | OPEN. Society or union must name it. |
| C7 Atlas limits | **RESOLVED** for pause (30 days, zero connections), version (8.0), existence of throttling. Number of ops/sec unverified. |
| C8, C9 Doc phase and authorship inconsistencies | OPEN. For Prathmesh. Attribution untouched. |
| New: DPDP "90 days" | **RESOLVED**: it is the grievance response limit (Rules text). Breach report to Board within 72 hours. |

### Evidence still missing (no further search will fix these)
1. Real society artefacts: rate chart, bye-laws, slip, registers. **Critical.**
2. Primary FSSAI regulation text.
3. Maharashtra Co-operative Societies Act and Rules text, and registrar circulars on electronic books.
4. CBIC notification text for GST; CA opinion.
5. User observation and interviews. **Critical.**
6. Competitor hands-on trials.
7. Production hosting quotes.

### Validation questions
The 36 questions in §3 above stand unchanged. Priority ones: 6, 12–14, 17–18, 24–25, 27, 30–34.
