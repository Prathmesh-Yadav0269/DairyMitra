# 01 — Indian Dairy Industry Research

- Project: DairyMitra · Owner and sole author: Prathmesh
- Phase 0 (research only) · Date accessed for all sources: 2026-12-18
- Status: DRAFT for Prathmesh's review. No product or architecture decision is made here.

## How to read this document set

Every claim carries an **evidence grade**:

| Grade | Meaning |
|---|---|
| **A** | The page or document was retrieved and read during this research session. It establishes only what the "Establishes" column of the register says. |
| **B** | Taken from an AI-synthesised web-search summary. The underlying pages were NOT opened, and the links returned were redirect URLs. Treat as a lead, not a fact. |
| **C** | General domain knowledge or practitioner convention with no source retrieved. Treat as a hypothesis that needs validation. |
| **R** | Recommendation or inference by the researcher. Needs Prathmesh's approval. |
| **V** | A question for real society users, an official rate chart, or a professional (CA, lawyer). |

> [!IMPORTANT]
> Grade B and C material is deliberately kept separate from Grade A. Where a B-grade summary conflicted with an A-grade page, the A-grade page was preferred and the conflict is recorded (see doc 09).

## 1. Structure of the Indian cooperative dairy sector

### 1.1 Three-tier "Anand pattern" (B; widely documented, primary NDDB page not retrieved)

| Tier | Body | Typical functions |
|---|---|---|
| 1 | Village Dairy Cooperative Society (DCS), also called a primary milk producers' society | Farmers are members and buy a share. Twice-daily milk collection, testing, payment, and supply of inputs such as cattle feed and veterinary first-aid. Run by an elected managing committee with a paid secretary or operator. |
| 2 | District Cooperative Milk Producers' Union | Collects milk from the DCSs, processes it, converts the surplus, issues the rate chart, and supplies bulk feed and technical support. |
| 3 | State cooperative milk federation | Bulk marketing and branding. |

Primary source to retrieve: NDDB pages on the Anand pattern and on cooperative services. The URL guesses `nddb.coop/about/genesis/anand-pattern` and `nddb.coop/services/technology/dis` returned HTTP 404, so the correct paths are unknown.

What an A-grade source shows: the NDDB homepage (S15) lists "Cooperative Services", including "Strengthening of milk procurement infrastructure", "Institution Building" and "Cooperative Training". It confirms NDDB has a cooperative-support role. It does not describe the tiers.

### 1.2 Scale (B, conflicting, unverified)

A web-search summary quoted "2.02 to 2.36 lakh" DCS and about "1.72 crore" farmer members. The spread between the two DCS figures is itself a sign that sources and years differ.
- Do not use these numbers in any DairyMitra material until a single dated figure is taken from NDDB, DAHD or the Ministry of Cooperation.
- Maharashtra: the same summary says Gokul (Kolhapur union) has "7,000–8,400" societies and about 5 lakh members. It also says Maharashtra produces "over 16 million tonnes" a year. All of this is B-grade and unverified.

### 1.3 Other collection models (C, validate)

- **Cooperative DCS.** Members, a managing committee and a union-issued rate chart. Surplus is shared through a patronage bonus or dividend. The bye-laws govern the details.
- **Private dairy collection centre or agent.** The dairy owns the rates and the contract terms. The farmer is a supplier, not a member. A bulk milk cooler (BMC) is often at village level.
- **Chilling centre.** Aggregates milk from several DCSs and does bulk testing, chilling and dispatch. This is a different business from a DCS.
- **Independent milk vendor or small dairy.** Collects milk, sells directly and keeps a simple ledger.
- **Producer company or FPO dairy.** Governed by company law, not cooperative law (B/C; confirm).

> [!NOTE]
> DairyMitra's baseline calls itself a "Society Admin" app (`docs/DEPLOYMENT_AND_OPERATIONS.md`). Phase 1 must decide which of the above operating models it serves first. They differ in membership, share capital, profit sharing and legal obligations.

## 2. How a village society works day to day (C unless stated)

1. **Morning and evening sessions.** Farmers bring milk. The operator records quantity, FAT and SNF (or CLR) per farmer per session.
2. **Measurement.** Weighing scale or can-measure for quantity. Electronic milk analyser (EMT) or manual Gerber and lactometer for FAT/SNF. Many societies enter results by hand into software.
3. **Price.** The rate comes from the union's chart or the owner's formula, chosen by milk type (cow or buffalo).
4. **Slip and ledger.** The farmer gets a receipt (printed, SMS or WhatsApp in some products). The society keeps a daily collection register.
5. **Dispatch.** Milk goes to the union or chilling centre, where it is tested again. Differences between society and union readings are a known dispute area (V).
6. **Billing.** Farmer payments run on a fixed cycle (daily, weekly, 10-day, 15-day or monthly, all V). Deductions for feed, advances and share capital are applied. Payment is by cash, bank transfer or UPI.
7. **Year-end.** Audit, the general body meeting, and distribution of surplus.

NDDB's automation components, per a B-grade summary: AMCU (automatic milk collection unit, with scale, analyser and computer), DPMCU (data-processor milk collection unit) and cloud portals. Official NDDB documentation was not retrievable in this session (V: confirm the names and scope).

## 3. Implications for DairyMitra (R)

| Finding | Implication |
|---|---|
| Practices vary by union, state and society. | Do not hardcode one workflow. Keep rates, cycles and deductions configurable, as the baseline already does for rates. |
| Hardware (analysers, scales) feeds data into society software. | Decide in Phase 1 whether device integration is in scope or manual entry first. |
| Cooperatives sit under a union's rate chart and reporting. | Import of union rate charts and union-format reports may matter more than novel analytics. |
| Private dairies run on contracts, not bye-laws. | A single "society" concept may be too narrow. A "dairy organisation" concept with a type attribute is safer (R). |

## Appendix A — Source register (used across docs 01–09)

| ID | Title / publisher | URL | Published / updated | Accessed | Grade | What it actually establishes |
|---|---|---|---|---|---|---|
| S1 | "Government notifies DPDP Rules to empower citizens and protect privacy", PIB (MeitY) | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2190014 | Posted 14 Nov 2025 | 2026-12-18 | A | DPDP Rules 2025 notified. 18-month phased timeline. Standalone consent notices. Breach notification to affected people. Rights of access, correction and erasure. Verifiable consent for children. Requests answered within a stated maximum (text read as 90 days, see doc 05). |
| S2 | "Manage your app", Streamlit Docs (Snowflake Inc.) | https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app | Page footer © 2026, no revision date | 2026-12-18 | A | "All apps without traffic for 12 hours go to sleep." Anyone with view access can wake the app. Updates deploy from the GitHub repo. |
| S3 | "Share your app", Streamlit Docs | https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app | Undated | 2026-12-18 | A | Apps inherit GitHub repo visibility. "You are only allowed one private app at a time." |
| S4 | "Secrets management for your Community Cloud app", Streamlit Docs | https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management | Undated | 2026-12-18 | A | Secrets should not be stored unencrypted in git. Community Cloud has a secrets setting. Only the page introduction was reviewed. |
| S5 | "Status and limitations of Community Cloud", Streamlit Docs | https://docs.streamlit.io/deploy/streamlit-community-cloud/status | Undated | 2026-12-18 | A | Status page link. GitHub OAuth scope and deploy-key model for private repos. Contains NO CPU/RAM numbers. |
| S6 | "Atlas Free Cluster Limitations", MongoDB Docs | https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/ | Undated | 2026-12-18 | A | Max 500 connections. Free-cluster backups are "only available as a private preview feature" (daily snapshot, up to 4 kept). No private endpoints. No network peering. No access-history view. No failover testing. Throughput throttling (operations per second) exists. |
| S7 | "Transactions", MongoDB Manual | https://www.mongodb.com/docs/manual/core/transactions/ | Undated | 2026-12-18 | A | Multi-document ACID transactions are supported on replica sets and sharded clusters. |
| S8 | "Pricing", MongoDB | https://www.mongodb.com/pricing | Live page | 2026-12-18 | A | Free: 512 MB. Flex: from \$0.01/hour, up to \$30/month, 5 GB. Dedicated: from \$56.94/month, 10 GB–4 TB. USD, list price, tax and region effects not checked. |
| S9 | "Model Monetary Data", MongoDB Manual | https://www.mongodb.com/docs/manual/tutorial/model-monetary-data/ | Undated | 2026-12-18 | A | MongoDB documents the `Decimal128` type for exact monetary values. |
| S10 | "MongoDB Backup Methods", MongoDB Manual | https://www.mongodb.com/docs/manual/core/backups/ | Undated | 2026-12-18 | A | Lists backup methods, including Cloud Manager snapshots and point-in-time recovery, and the self-managed alternatives. |
| S11 | "Build a Multi-Tenant Architecture", MongoDB Atlas Docs | https://www.mongodb.com/docs/atlas/build-multi-tenant-arch/ | Undated | 2026-12-18 | A (partly read) | MongoDB publishes guidance on multi-tenant design. Details were not analysed. Re-read in Phase 1. |
| S12 | EasyDairyERP home page (EasyBIS) | https://www.easydairyerp.com/ | Live | 2026-12-18 | A (vendor claims) | Vendor states: modules, 4 mobile apps, "from ₹20,000 a month + 18% GST", cloud plans by litres and data, unlimited users, and "5 lakh+ litres daily, 80,000+ farmers". Claims are unaudited. |
| S13 | Amul AMCS home page | https://www.amulamcs.in/ | Live | 2026-12-18 | A (vendor claims) | States "Connecting 3.6 Million Farmers of Gujarat" and a "centralized" single software. No feature list or pricing. |
| S14 | "Best Dairy Management Software in 2026", Techjockey (aggregator) | https://www.techjockey.com/category/dairy-management-software | 2026 listing | 2026-12-18 | A (listing only) | Vendor-listed prices for 15 products. Examples: Meri Dairy ₹2,000/year, LoopSys ₹960/year, Samudra ₹3,500/year, Quick Software ₹12,000/year. "Quantity" units are ambiguous. |
| S15 | NDDB home page | https://www.nddb.coop/ | Live | 2026-12-18 | A (weak) | NDDB lists cooperative services, including milk procurement infrastructure strengthening and training. |
| S16 | DairyMitra repository (local, read-only inspection) | `E:\dairymitra` | Commit 8bb57d6 | 2026-12-18 | A (static read) | See doc 06. Code was read, not executed. |
| W1–W9 | AI-synthesised web-search summaries (W1 Anand pattern and FAT/SNF; W2 NDDB automation and DCS counts; W3 Maharashtra dairy; W4 FSSAI milk standards; W5 GST on milk and feed; W6 Maharashtra Co-operative Societies Act; W7 tax cash limits; W8 software comparison; W9 per-kg FAT/SNF pricing formulas) | Redirect URLs only | n/a | 2026-12-18 | B | Leads only. Sources named inside (nddb.coop, pib.gov.in, fssai.gov.in, cbic-gst.gov.in, incometax.gov.in and others) must be retrieved directly before any claim is relied on. |

### Primary sources still to be retrieved (V/R)

1. NDDB: official description of the Anand pattern, rate-chart and pricing guidance, and DCS/member statistics.
2. Ministry of Cooperation and DAHD: Parliament answers or annual reports for society and member counts.
3. FSSAI: *Food Safety and Standards (Food Products Standards and Food Additives) Regulations, 2011*, milk provisions (see doc 05).
4. Maharashtra Co-operative Societies Act 1960 and Rules 1961, from the state legal portal.
5. The target union's current rate chart and the target society's bye-laws.

---

## Final validation addendum (2026-12-18)

### Labels used in this document set
VERIFIED = read in a primary source this phase · RECOMMENDATION · ASSUMPTION · REQUIRES SOCIETY VALIDATION · REQUIRES PROFESSIONAL CONFIRMATION. Older grades A/B/C/R/V map to: A→VERIFIED, B/C→ASSUMPTION (until checked), R→RECOMMENDATION, V→REQUIRES SOCIETY VALIDATION.

### New primary sources (all accessed 2026-12-18)
| ID | Title, publisher | URL | Date | Establishes (VERIFIED) |
|---|---|---|---|---|
| S17 | "The Anand Pattern", NDDB | https://www.nddb.coop/about/genesis/pattern | © 2017 site, undated page | Three tiers (village DCS, district union, state federation). A DCS is formed by producers who buy a share and commit to sell milk to the society. Each member's milk is tested, **with payment based on percentage of fat and SNF**. Year-end **patronage bonus based on the quantity of milk poured**. Unions buy all societies' milk and supply feed, vet care, AI, training. |
| S20 | "Strengthening of milk procurement infrastructure", NDDB | https://www.nddb.coop/services/cooperative/strengthening-of-milk-procurement-infrastructure | Undated | NDDB's objectives: new dairy cooperative societies or milk producer companies, training, village-level collection, chilling and bulking infrastructure, fair and transparent collection. |
| S18 | DPDP Act 2023, MeitY | https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf | 2023 | See doc 05 §11.1. |
| S19 | DPDP Rules 2025, G.S.R. 846(E), MeitY | https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf | 13 Nov 2025 | See doc 05 §11.1. |
| S6b | Atlas Free limitations (re-read) | S6 URL | Undated | Free clusters run MongoDB 8.0, 3-node replica set, auto-pause after 30 days with zero connections, ops/sec throttling exists. |

### Validation outcomes for this document
- §1.1 three-tier structure: now **VERIFIED** from S17. The earlier B-grade claims about DCS functions (feed, vet, testing, twice-daily collection centre) are VERIFIED only for: daily collection at a centre, quality testing with fat/SNF payment, patronage bonus, input and training services from unions. "Twice daily" remains ASSUMPTION.
- §1.2 scale figures: a second search again quoted about 2.36 lakh DCS, 1.72 crore members, 241–245 unions and 22 federations. NDDB's stats pages found (`/information/stats/*`) cover production and population, **not** society counts. **Still NOT VERIFIED.** Do not cite.
- §2 NDDB automation (AMCU, DPMCU): NDDB's automation page (https://www.nddb.coop/services/ppd/automation) describes product-manufacturing mechanisation and the NDDB-developed **Milkotester** fat tester (with Foss, used for over three decades). It does **not** mention AMCU or DPMCU. Those terms remain ASSUMPTION. REQUIRES SOCIETY VALIDATION.
- Non-cooperative models (§1.3): ASSUMPTION. S20 confirms "milk producer companies" as an NDDB-supported form.
- Maharashtra figures (Gokul, 16 million tonnes): ASSUMPTION, unverified.
