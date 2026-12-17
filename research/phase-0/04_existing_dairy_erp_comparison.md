# 04 — Existing Dairy ERP / Software Comparison

- Project: DairyMitra · Owner and sole author: Prathmesh
- Method: product home pages and an aggregator listing were retrieved on 2026-12-18 (S12, S13, S14). Product documentation, demo videos, app-store listings and customer reviews were **not** reviewed.
- Vendor statements are marketing claims. They are recorded as "vendor states", never as verified capability.
- An empty cell means "not found in the retrieved evidence", not "feature absent".

> [!WARNING]
> This is a thin evidence base. It supports a landscape sketch, not a purchase or positioning decision. Phase 1 needs hands-on demos and 3–5 interviews with users of these products.

## 1. Products with direct evidence

### 1.1 EasyDairyERP (EasyBIS) — S12, vendor-stated

| Item | Vendor statement on the home page |
|---|---|
| Positioning | Dairy ERP for Indian dairies. Compares itself with SAP. |
| Modules | Milk procurement, mobile app for the automatic milk collection centre, farmer app ("Farmer Connect"), chilling-centre application, sales and marketing, production and quality, HR, inventory, assets, vehicles, CRM, financial reporting, BI dashboards. |
| Scale claim | "5 lakh+ litres daily, for 80,000+ farmers", "40+ years of dairy domain expertise". |
| Pricing | "From ₹20,000 a month + 18% GST", cloud plans based on litres and data stored. Unlimited users. Customisation "at no extra price while monthly charges are paid in full". |
| Devices | Mentions Bluetooth or DPS (data processor) upload. |
| Not found | Security model, audit trail, offline behaviour, languages, backup commitments. |

Reading: aimed at mid- to large dairies and unions, not village societies.

### 1.2 Amul AMCS — S13, vendor-stated

- States it connects "3.6 Million Farmers of Gujarat", is a "centralized" software, and supports "Make in Rural India".
- The retrieved page gave no feature list, pricing or access terms. Availability for non-Amul organisations is unknown (V).

### 1.3 Aggregator listing — S14 (Techjockey)

Fifteen products were listed. Prices shown are the vendors' listed prices on the aggregator, not independently checked.

| Product (vendor) | Listed price | Note |
|---|---|---|
| LoopSys "Liter Milk Collection Software" | ₹960 / year | Unit as listed. |
| Meri Dairy (B2Infosoft) | ₹2,000 / year | Milk collection centre software. |
| Samudra Technologies | ₹3,500 / year | |
| Shweta Softwares | ₹4,000 "/Quantity" | Unit ambiguous, so perpetual versus per-seat is unclear. |
| Modern Webz Milk Dairy Software | ₹5,000 "/Quantity" | Same ambiguity. |
| Quick Software | ₹12,000 / year | |

Not read: remaining nine products, feature sets and reviews (only 0–1 reviews each in what was seen).

### 1.4 Names that appeared only in AI search summaries (B) — NOT evaluated

DairyPro, DairyKhata, Hamari Dairy, Ekatra/EasyDairy, Dairy Kisan apps. `dairypro.in` did not resolve in a direct fetch. These names, and any capability or price attributed to them, are **unverified and must not be quoted**.

## 2. Comparison matrix (evidence-limited)

| Dimension | EasyDairyERP (S12) | Amul AMCS (S13) | Low-cost collection apps (S14) | DairyMitra baseline (S16, static read only) |
|---|---|---|---|---|
| Target | Dairies and unions, 5 lakh+ L/day claim | Amul network | Collection centres, small dairies (inferred from names) | Single society (no tenant field found) |
| Farmer/member management | Farmer app (claimed) | Farmers on one platform (claimed) | Not verified | Farmers collection with code and contact |
| Collection and FAT/SNF | Yes (claimed) | Implied | Names suggest it | Entry plus validation. Linear rate rule |
| 2-D rate chart | Not found | Not found | Not verified | Linear formula and slab shape. Grid import not confirmed |
| Accounting | Financial reporting (claimed) | Not found | Not verified | Finance transactions and reports (depth unverified) |
| Payments | Not found | Not found | Not verified | Farmer payment records. No bank-file export seen |
| Feed and inventory | Inventory module (claimed) | Not found | Not verified | Inventory, feed purchase and sale |
| Reports | BI dashboards and report creator (claimed) | Not found | Not verified | Reports, analytics and forecasts |
| Mobile | 4 apps (claimed) | Not found | Not verified | Streamlit in a browser. No native app |
| Languages | Not found | Not found | Not verified | English, Hindi, Marathi catalogue (`i18n.py`, quality not verified) |
| Security and permissions | Not found | Not found | Not verified | 5 roles, default-deny RBAC (claimed in docs, tested in unit tests that use an in-memory fake) |
| Deployment and price | Cloud, from ₹20,000/month + GST | Not found | ₹960–₹12,000 per year (listed) | Self-hosted, cost not modelled |

## 3. What the evidence supports

1. **Wide price spread (A as listed).** Listed prices run from about ₹960 per year to about ₹20,000 per month, which is roughly two orders of magnitude. The low end is what a village society may compare DairyMitra with (V: ask what societies pay now).
2. **Large vendors target unions and large dairies.** EasyDairyERP's own claims centre on unions and 80,000-farmer scale.
3. **Integration with analysers, scales, printers and SMS/WhatsApp** features are what the vendors emphasise (S12 mentions Bluetooth and data-processor uploads).

## 4. Hypotheses about gaps (R, to validate)

These are **hypotheses from absence of evidence**, not findings.

| Hypothesis | How to test |
|---|---|
| Marathi-first UX with clear financial statements is weak in existing low-cost tools. | Demo 3–4 tools in Marathi. Interview users. |
| Transparent audit trail and rate-chart history is a trust differentiator. | Ask accountants and auditors what they check. |
| Society-level (not union-level) tools do not handle both feed credit and milk bills well. | Interview a secretary. |
| Multi-society management by one operator is under-served. | Ask whether federations or consultants run several societies. |
| AI forecasting is a "nice-to-have" far below core billing for small societies. | Ask what decisions managers actually make with data. |

## 5. Evidence gaps for Phase 1

- Hands-on trials or demo videos of at least four products (collection, billing, farmer statement, rate chart import).
- Union-mandated software in Maharashtra (which unions require specific software or report formats) (V).
- Hardware integration standards (RS-232/USB/Bluetooth protocols of common analysers) (V).
- Real offline and low-bandwidth behaviour of competitors.

---

## Final validation addendum (2026-12-18)

Retained only claims backed by a retrieved page. Labels: VERIFIED = vendor page read (still a *vendor claim*, not independent evidence).

| Claim | Status |
|---|---|
| EasyDairyERP modules, "from ₹20,000 a month + 18% GST", scale claims | VERIFIED that the **vendor states** it (S12). Not independently verified. |
| Amul AMCS "3.6 million farmers of Gujarat" | VERIFIED that the **vendor states** it (S13). No features or price. |
| Techjockey listed prices (₹960–₹12,000/year; units ambiguous for two products) | VERIFIED as **listings** (S14). Not verified against vendors. |
| DairyPro, DairyKhata, Hamari Dairy, Ekatra, "Dairy Kisan" and all their features, WhatsApp billing, 10-day billing, offline-first | **REMOVED from evidence.** From AI summaries only. One domain did not resolve. Do not cite. |
| Section 4 "gap" hypotheses | ASSUMPTION. REQUIRES SOCIETY VALIDATION (interviews and demos). |
| Union-supplied software "often nominal cost" | ASSUMPTION, unverified. |

The comparison matrix cells for DairyMitra are VERIFIED only as "present in code" (static reading), not as working features. Overall evidence strength for this document: **low**. It is sufficient only to say that vendor pricing is widely spread and that no hands-on comparison has been done.
