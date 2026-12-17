# 08 — Hosting and Deployment Research

- Project: DairyMitra · Owner and sole author: Prathmesh
- Sources: Streamlit Community Cloud docs (S2–S5), MongoDB Atlas docs and pricing (S6, S8, S10), all retrieved 2026-12-18. Other hosts were **not researched** (listed as a gap).
- No free lifetime hosting is promised or implied. Free tiers can change or end without notice (R).

> [!IMPORTANT]
> Prototype hosting and production hosting are different things. A free tier that sleeps, has no backups and shares resources is acceptable for a demo with **fake data**. It is not acceptable for real farmer, payment or accounting data.

## 1. Streamlit Community Cloud

| Topic | Finding | Grade |
|---|---|---|
| Sleep behaviour | "All apps without traffic for 12 hours go to sleep." Anyone with view access can wake it with a button. | **A (S2)** |
| Conflicting evidence | An AI search summary said 24 hours (Tue–Fri) and 72 hours (Sat–Mon). It conflicts with the official page. The official page was preferred. The conflict may reflect an older or newer policy, so re-check at deploy time. | B vs A |
| Always-on option | No such option on the page read. A search summary says there is none. | B |
| Private apps | Apps inherit the repo visibility. "You are only allowed one private app at a time." | **A (S3)** |
| Source | Deploys from a GitHub repository. Updates deploy when you push. Private repos need an extra GitHub OAuth scope and a read-only deploy key. | **A (S2, S5)** |
| Secrets | Secrets are set in the platform settings, not committed to git. | A (S4, intro only) |
| CPU, RAM, storage | Search summaries gave roughly 0.078–2 CPU cores, about 690 MB–2.7 GB RAM and up to 50 GB storage. The official status page read (S5) lists **no such numbers**. | B, unverified |
| Persistent storage | Community Cloud containers are rebuilt on wake. A search summary says the container is deleted on sleep. Treat local disk as **ephemeral**. Do not store models (`models_store/`) or uploads there. | B/C |
| Support or SLA | Not found. Community support only (forums). | C |
| Cost | Not retrieved. | n/a |

Fit with DairyMitra (R):
- The app's data lives in MongoDB (a separate service), which suits an ephemeral container.
- scikit-learn and SHAP (T14 in doc 06) may push memory. Measure before relying on it.
- **Real farmer data would flow through a third-party shared platform** without a processing contract. Not suitable for production (doc 05).
- Wake-up delay hurts a counter that must work at 6 a.m. and 5 p.m. every day.
- Verdict: **prototype and demo only.**

## 2. MongoDB connectivity and MongoDB Atlas

| Topic | Finding | Grade |
|---|---|---|
| Free storage | 512 MB. | A (S8) |
| Connections | Max 500. | A (S6) |
| Backups | Free-cluster backups are only a **private preview** feature (daily snapshot, up to four retained). | A (S6) |
| Private network | No private endpoints. No network peering. | A (S6) |
| Access tracking | Database access history is unavailable on Free. | A (S6) |
| Throttling | Throughput throttling by operations per second exists. A search summary says 100 ops/sec. Number unverified. | A (existence), B (number) |
| Inactivity | A search summary says a cluster idle for 30 days is paused. Unverified. | B |
| Paid | Flex: up to \$30/month, 5 GB. Dedicated: from \$56.94/month, 10 GB–4 TB. USD list prices. Tax, currency and region effects not checked. | A (S8) |
| Transactions | Supported on replica sets (Atlas clusters are replica sets). | A (S7) |
| Connecting from Streamlit | Use `mongodb+srv://` with an IP allow-list. Streamlit Community Cloud has no fixed outbound IP list on the pages read. **Unknown** (V). The wide-open `0.0.0.0/0` allow-list is a security risk. | C |
| Data location and legal | Atlas region choice, a data processing agreement and cross-border data flows are **not researched** (doc 05). | gap |

## 3. Other options (not researched, listed for Phase 1)

| Option | What to check |
|---|---|
| Low-cost VPS (any provider) running Streamlit and MongoDB with a reverse proxy | Quotes in ₹. Backups. Admin skill needed. Patching. |
| Managed container or PaaS | Persistent disk, sleep policy, region, price. |
| On-premises at the society (local PC or small server) | Power, hardware failure, no remote backup unless planned, no admin staff. Fits offline-first. |
| Hybrid (local counter app plus cloud sync) | Complexity. |
| Existing Atlas Dedicated or Flex for the database only | Cost. See §2. |

Prices for these were **not obtained**. Do not use any figure for them from this document.

## 4. Prototype versus production

| Concern | Prototype (fake data) | Production (real data) |
|---|---|---|
| Hosting | Streamlit Community Cloud may be acceptable. | A host with always-on, backups, HTTPS, access controls, monitoring and a named operator. |
| Database | Atlas Free for synthetic data. | Paid managed or self-managed replica set with tested backups and restore. |
| Data | **Synthetic only.** | Real data only after the DPDP and contract position is settled. |
| Secrets | Platform secrets. | Secret manager or restricted environment. Rotation policy. |
| Backup | None needed. | Automated, off-site, encrypted, restore-tested. |
| Availability | Sleep tolerated. | Agreed uptime for collection hours. A downtime fallback plan. |
| Cost | ≈ 0 | Real, recurring, recorded in the pricing plan. |

## 5. Expected cost growth (illustrative, only from sourced prices)

| Stage | Database tier (S8 list price) | App host | Note |
|---|---|---|---|
| Demo | Free | Free | No backup. Fake data only. |
| Pilot, one society, real data | Flex (≤ \$30/month) or Dedicated from \$56.94/month | Unknown, needs a quote | Backups, processor contract, support time. |
| Several societies | Dedicated, sized by data and traffic | Unknown | Tenancy design drives cost (doc 06). |

Also budget (R): the operator's time for support, backups and updates, which usually costs more than hosting.

## 6. Operational checklist for any production move (R)

1. Written DPDP position and processing contract (doc 05).
2. HTTPS, a restricted network path to the database, and a database user with least privilege.
3. Backups with a **tested restore**.
4. Uptime and error monitoring, with someone on call at collection hours.
5. Update and patching policy.
6. Offboarding: how a society gets all its data back (also a trust point).

---

## Final validation addendum (2026-12-18)

| Item | Status |
|---|---|
| Streamlit apps sleep after 12 hours without traffic; anyone with view access can wake it | **VERIFIED** (S2). Conflicting 24/72-hour claim rejected. |
| One private app at a time; visibility inherits repo | **VERIFIED** (S3). |
| Secrets through platform settings | **VERIFIED** (S4, intro only). |
| Community Cloud CPU/RAM/storage numbers | **NOT VERIFIED.** The official status page read has none. Treat as unknown. |
| Container disk is ephemeral | ASSUMPTION. |
| Atlas Free: 512 MB (S8), 500 connections, backups private preview only, no private endpoints, no peering, ops/sec throttling, **auto-pause after 30 days with zero connections**, MongoDB 8.0, 3-node replica set | **VERIFIED** (S6, S8). The "100 ops/sec" figure remains unverified. |
| Atlas paid: Flex up to \$30/month (5 GB); Dedicated from \$56.94/month | **VERIFIED** as list prices (S8, USD). |
| Outbound IP of Streamlit Cloud for Atlas allow-listing | Unknown. REQUIRES TESTING. |
| VPS, PaaS options and ₹ prices | Not researched. |

**Production suitability verdict (RECOMMENDATION):** Streamlit Community Cloud plus Atlas Free is **prototype-only with synthetic data**. Reasons grounded in VERIFIED facts: sleep behaviour, no production backups on Free, no private networking, and DPDP Rule 6 duties (backups, access control, logs) once real personal data is held. Real farmer data requires a paid or self-managed database with tested backups, a named operator and a processor contract. No free lifetime hosting is promised.
