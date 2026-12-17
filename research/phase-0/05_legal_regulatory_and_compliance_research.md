# 05 — Legal, Regulatory and Compliance Research

- Project: DairyMitra · Owner and sole author: Prathmesh
- **This is research, not legal or tax advice.** Items marked **[PRO]** need confirmation from a qualified lawyer, chartered accountant or the cooperative registrar's office before any product decision relies on them.
- Evidence grades follow doc 01. Only the DPDP item has a directly retrieved A-grade source. Everything else rests on B-grade search summaries or C-grade knowledge and **has not been checked against the statute text**.

## 1. Summary table

| # | Area | Obligation (as currently understood) | Mandatory or good practice | Grade | Needs |
|---|---|---|---|---|---|
| 1 | DPDP Act 2023 and Rules 2025 | Notice and consent, purpose limitation, security safeguards, breach notification, data-principal rights, erasure when purpose is served. Main duties start 18 months after Nov 2025 (about 13 May 2027). | Mandatory once in force, for the data fiduciary | A (press release) plus B | [PRO] |
| 2 | Maharashtra Co-operative Societies Act 1960 and Rules 1961 | Statutory books, annual audit by a panel auditor, general-body meeting, member register. | Mandatory for registered societies | B | [PRO] and registrar circulars |
| 3 | Society bye-laws | Membership, share capital, surplus distribution, payment practices. | Mandatory (society-specific) | C | Read the actual bye-laws |
| 4 | FSSAI | Milk composition standards. Licence or registration for milk handling and dairy businesses. | Mandatory for food business operators | B/C | [PRO], primary regulation |
| 5 | GST | Fresh milk reported as nil-rated. Feed treatment uncertain. | Mandatory where applicable | B, conflicting | [PRO] CA |
| 6 | Income tax: cash limits | Section 269ST, 40A(3), 194N. Possible special treatment of cooperatives (80P). | Mandatory | B | [PRO] CA |
| 7 | Digital payments and records | UPI and bank transfer are legal and encouraged. Software does not itself require a licence. Operating as a payment aggregator would. | Mixed | C | [PRO] |
| 8 | IT Act and CERT-In | Reasonable security practices. Incident reporting obligations. | Mandatory for covered entities | C | [PRO] |
| 9 | Aadhaar-related | Collecting or storing Aadhaar numbers is restricted. | Mandatory where applicable | C | [PRO] |
| 10 | Record retention | Retention periods for accounts and registers. | Mixed | B/C | [PRO] |

## 2. Personal data protection (DPDP)

### 2.1 What was verified (A, S1)

The PIB release (14 Nov 2025, MeitY) states:
- The DPDP Rules, 2025 are notified, with an **18-month phased compliance timeline**.
- Data fiduciaries must give **standalone, clear and simple consent notices** that state the specific purpose.
- Data fiduciaries must **promptly inform affected people of a personal data breach** in plain language, with contact details for help.
- **Verifiable consent** is needed to process a child's data, with limited exemptions.
- Data fiduciaries must publish contact information for a designated officer or Data Protection Officer.
- Data principals have rights to **access, correct, update or erase** their data and to nominate another person to exercise those rights. **CORRECTION (final validation):** the "90" in the press release is the maximum time for responding to **grievances** under the fiduciary's grievance-redressal system. This is VERIFIED from Rules text (S19, wording "within a reasonable period not exceeding ninety days" in the grievance-redressal rule). It is not a general deadline for every data-principal request.
- Significant Data Fiduciaries have heavier duties (audits, impact assessments).

### 2.2 Commencement dates (**VERIFIED, A: Rules text S19 Rule 1(2)–(4)**; dates computed)

| Date | What comes into force |
|---|---|
| 13 Nov 2025 | Definitions, Board establishment, Rules 1, 2 and 17–21. |
| 13 Nov 2026 | Consent-manager provisions (Rule 4, First Schedule). |
| 13 May 2027 | Substantive duties and rights (notice, consent, security safeguards, breach notification, data-principal rights, penalties). |

VERIFIED text of G.S.R. 846(E) dated 13 Nov 2025: Rules 1, 2, 17–21 in force on publication; Rule 4 one year after; Rules 3, 5–16, 22, 23 eighteen months after. The Act's own s.1(2) (S18) lets the Centre appoint different dates by notification. The G.S.R. 843(E) commencement notification for the Act was **not** read directly (REQUIRES PROFESSIONAL CONFIRMATION of exact Act-section dates). Today is 2026-12-18, so **the main duties are not yet in force, but the build window overlaps with the commencement date**.

### 2.3 What it means for DairyMitra (R, [PRO] to confirm)

- Farmer details (name, phone, bank account, village, milk volumes and payments) are personal data. Bank accounts and payment history are sensitive in practice, though the Act does not define a "sensitive" class (C).
- The **society** (or private dairy) is most likely the **data fiduciary**. DairyMitra's operator, if a separate party hosting the data, is likely a **data processor** needing a written contract. Who that is, is a business-model decision that has legal consequences (V and [PRO]).
- Design implications: purpose-based notice and consent record, minimal fields, role-based access, encryption in transit and at rest, breach runbook, export and erase workflow, and retention rules that reconcile with accounting duties to keep records (a legal conflict to resolve with a CA).

## 3. Cooperative law (B, unverified)

A B-grade summary states, for Maharashtra (MCS Act 1960, MCS Rules 1961):
- Every society must keep up-to-date books and registers, including member registers, cash book, ledgers, personal ledgers, stock registers, minutes, share and nomination registers, and an audit rectification register.
- Annual audit by an auditor from the government-approved panel (stated as Section 81).
- A general-body meeting within a statutory period after year end (the summary says "typically within 6 months", which is vague and unverified).
- Retention tiers (permanent, 10 years, 5 years) were given by a **non-government site** and must not be treated as law.

Implications (R): reports must be producible in the **statutory register formats** (names of forms such as "I" and "J" came from a secondary source, V). DairyMitra must be able to give an auditor read-only access and a complete export.

Other states have their own cooperative acts, and **multi-state cooperative societies** follow the central act (C). Phase 1 should fix the state scope.

## 4. FSSAI (B/C, conflicting)

- Milk standards are in the *Food Safety and Standards (Food Products Standards and Food Additives) Regulations, 2011* (A for the regulation's existence from general knowledge, not retrieved here).
- Minimum FAT and SNF values quoted by secondary sources **conflict**. One gave cow 3.2% / 8.3% and buffalo 5.0% / 9.0%. Another gave cow 3.5% / 8.5% and buffalo 6.0% / 9.0%, and noted state variations. **Do not hardcode any figure.**
- These are **food-sale standards**, not a payment or acceptance rule for a society. A society's rate chart and acceptance limits are separate (V).
- Whether a village collection point needs an FSSAI licence or registration depends on turnover and activity (C). [PRO]

## 5. GST (B, conflicting) [PRO]

- A search summary says fresh milk (HSN 0401) is nil-rated or exempt. Treat as probable, not verified.
- The same summary says cattle feed (HSN 2309) is nil-rated. The researcher's recollection is that feed classifications and rates have changed and been disputed, including recent GST rate rationalisation. **Treat the cattle-feed rate as unknown** until a CA checks the current notification.
- A society's GST registration, turnover thresholds, treatment of feed sold on credit to members, and invoice formats need a CA.
- Design implication (R): keep tax code and rate as a configurable field with an effective date. Do not hardcode rates.

## 6. Income-tax and cash-handling points (B) [PRO]

A search summary reported the following, which must be confirmed:
- Section **269ST**: ₹2 lakh cash receipt limit, with penalty equal to the amount received (Section 271DA). A CBDT clarification (summary cites Circular 25/2022) on milk cooperatives' dealership receipts.
- Section **40A(3)**: disallowance of cash expenses above ₹10,000 per person per day, with exceptions (Rule 6DD). Whether this limit applies as stated to each type of payment, such as payments to farmers, needs a CA.
- Section **194N**: TDS on large cash withdrawals, with a higher threshold for cooperatives (summary says ₹3 crore).
- Section **80P** deduction for cooperative societies is a known topic (C), and recent regime changes may affect it.

Implication (R): payment-mode capture (cash, bank, UPI) with reference numbers and daily per-person cash totals gives a basis for compliance reports. A CA decides what thresholds to flag.

## 7. Digital payments and financial-record requirements (C) [PRO]

- Recording UPI or bank transfers made outside the software is bookkeeping. It does not need a payment licence.
- If DairyMitra were to **initiate or hold** funds (collect or disburse money on behalf of a society), RBI payment rules (payment aggregator or payment system operator) may apply. Phase 1 should treat in-app money movement as **out of scope** unless a legal review says otherwise (R).
- Bank bulk-payment file formats (NEFT/CSV) are bank-specific, so a bank must be named (V).

## 8. Security and breach duties (C/B) [PRO]

- The DPDP Rules require reasonable security safeguards (B/A from S1, details not read) and breach notification to affected people and to the Data Protection Board.
- CERT-In has directions on incident reporting for service providers and bodies corporate (C). The text and timeline were **not retrieved**. [PRO]
- The IT Act Section 43A and SPDI Rules are reported (B) to be replaced when the DPDP substantive provisions start. Verify.

## 9. Retention and deletion (R/V)

| Data | Direction |
|---|---|
| Accounting and statutory registers | Keep per cooperative and tax law (periods V). Do **not** delete on a farmer's erasure request if law requires retention. |
| Farmer personal data after membership ends | Keep the minimum needed, then erase or anonymise (DPDP erasure when the purpose is served). |
| Audit logs | Keep long enough to support audits and investigations. Minimise the personal data inside them. |
| Backups | Define how long backups live, since an erased record can persist in them. |

## 10. Questions for professionals

1. Is the society the data fiduciary and DairyMitra's operator a processor? What contract is needed?
2. What is the current legal retention period for milk collection slips, ledgers and registers?
3. Current GST status of fresh milk and cattle feed, and invoice rules for a society's supply to members.
4. Does a payment-file feature or a payment link change the licensing position?
5. Can electronic records and digital signatures replace the statutory register formats for the Maharashtra registrar?
6. What does the registrar or union require for software approval or data export?

---

## 11. Final validation addendum (2026-12-18)

Labels: VERIFIED · RECOMMENDATION · ASSUMPTION · REQUIRES PROFESSIONAL CONFIRMATION.

### 11.1 DPDP: VERIFIED from primary text
Sources: **S18** Digital Personal Data Protection Act, 2023 (Gazette PDF, MeitY, https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf, accessed 2026-12-18). **S19** Digital Personal Data Protection Rules, 2025, G.S.R. 846(E), 13 Nov 2025 (MeitY Gazette PDF, https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf, accessed 2026-12-18; text extracted and read).

| Point | VERIFIED text |
|---|---|
| Commencement | Rule 1: Rules 1, 2, 17–21 on publication. Rule 4 after one year. Rules 3, 5–16, 22, 23 after eighteen months. Act s.1(2): dates appointed by Gazette notification, possibly different per provision. |
| Security (Rule 6) | Minimum safeguards: encryption, obfuscation, masking or virtual tokens. Access control. Logs, monitoring and review to detect unauthorised access. Data backups for continued processing. **Retain such logs and personal data for one year** unless other law requires otherwise. Processor contracts must provide for security safeguards. |
| Act s.8(5), 8(6), 8(7) | Reasonable security safeguards (including for processors). Breach intimation to the Board and each affected person. Erase personal data when consent is withdrawn or the purpose is no longer served, **unless retention is necessary for compliance with law**. Processor must also erase. |
| Breach (Rule 7) | Affected persons informed without delay with a defined content list. The Board informed without delay, and a detailed report **within 72 hours** (extendable on written request). |
| Grievance | Response within a period not exceeding ninety days. |

ASSUMPTION: the society is the Data Fiduciary and DairyMitra's operator a Data Processor. REQUIRES PROFESSIONAL CONFIRMATION.
RECOMMENDATION: treat Rule 6 as the **minimum control baseline** from Phase 1 (see doc 06 §5), even before 13 May 2027.

### 11.2 Items still NOT verified from a primary source
| Item | Status |
|---|---|
| FSSAI cow and buffalo minimum FAT/SNF | **NOT VERIFIED.** Direct FSSAI PDF URLs returned 404 and the FSSAI portal pages are script-rendered. A fresh search again returned secondary sites (cow 3.2/8.3; buffalo "5.0 to 6.0" / 9.0). The disagreement on buffalo FAT remains. Do not hardcode. REQUIRES PROFESSIONAL CONFIRMATION, or the printed Regulation obtained from FSSAI. Also, FSSAI standards govern milk sold as food, not what a society pays or accepts. |
| Maharashtra Co-operative Societies Act 1960 and Rules 1961 | Applicable official source = the Act and Rules as published by the Government of Maharashtra (Co-operation, Marketing and Textiles Department / Commissioner for Co-operation) and India Code. **Not retrieved.** Secondary summaries (B) say s.79 covers books of account and may mandate any form **including electronic**, and s.81 mandates annual audit by a panel auditor. These must be read from the Act. Retention periods from non-government sites are NOT law. REQUIRES PROFESSIONAL CONFIRMATION. |
| GST on milk and cattle feed | Summary (B) says milk (HSN 0401) is nil-rated. For feed it now says nil via exemption Notification 10/2025-CT(Rate) (S.No. 105), superseding 2/2017 after the 22 Sep 2025 restructuring. Earlier summary was unsure. This is an improvement but **still B, from non-official sites**. REQUIRES PROFESSIONAL CONFIRMATION against the CBIC notification text. Keep tax code and rate configurable. |
| Income-tax cash limits (269ST, 40A(3), 194N) | B. REQUIRES PROFESSIONAL CONFIRMATION. |

### 11.3 Essential controls for real farmer and financial data (RECOMMENDATION, derived from VERIFIED Rule 6/7)
1. Encryption in transit and at rest. Mask bank account numbers on screen and in logs.
2. Per-user accounts, least-privilege roles, per-society scoping, session timeout. No shared logins.
3. Access logging of who viewed or exported personal data. Retain logs one year minimum, with personal data inside logs minimised.
4. Tested backups, with a defined backup retention and erasure position.
5. Processor contract template between society and operator.
6. Breach runbook: detection, affected-person notice, 72-hour Board report.
7. Retention and erasure schedule that respects accounting retention (law-required) over erasure requests.
8. Aadhaar numbers not collected unless a legal basis is confirmed. REQUIRES PROFESSIONAL CONFIRMATION.
9. No real farmer data in dev, test, demo or free-tier hosting.

