# DairyMitra — Zero-Budget Hosting, Workload Estimates & Hardware Prerequisites (Rev 2.1)

- **Owner and sole author:** Prathmesh Yadav
- **Phase 1 Status:** **CLOSED — OWNER APPROVED (Rev 2.1, 2026-12-18).** Architecture approval: **COMPLETE** · **Production deployment is NOT approved** and remains explicitly blocked by `G-C`, `G-C-HW`, and `DR-32`. Official record: [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md). Governs `DR-07` and `DR-32` under the owner's **permanent ₹0 budget mandate**.
- **Strict Budget Rule:** **₹0 permanently** — no paid hosting, no paid database plans, no paid storage, no paid backup services, no paid APIs, no paid subscriptions, and **no assumption that DairyMitra will pay later**. Free cloud tiers are **NOT** treated as guaranteed production infrastructure.

---

## 1. Concern C — Monthly Workload & Operation Estimates (Rebuilt from First Principles)

> [!IMPORTANT]
> **All numbers in §1 are CONSERVATIVE ESTIMATES — UNVERIFIED until measured by pilot telemetry.** HTTP requests, Prisma ORM calls, and SQL statements are strictly separated and never equated.

### 1.1 Operation Definition (If Evaluating a Metered Provider Like Prisma Postgres)

Per official Prisma Postgres documentation (`prisma.io`, retrieved 2026-12-18):
- **1 operation = 1 SQL statement** counted at the proxy layer (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `SET`, `SELECT 1`), regardless of ORM abstraction.
- Transaction lifecycle commands **`BEGIN`, `COMMIT`, and `ROLLBACK` each count as 1 operation** (e.g., 1 transaction with 4 SQL statements = **6 operations**).
- `pg_dump` backups and Prisma migrations also execute SQL statements counted against any provider cap.
- By contrast, **self-hosted local PostgreSQL on already-owned hardware has ZERO monthly operation quota**.

### 1.2 Representative Per-Workflow Breakdown (8 Separated Layers)

*Assumed session optimization:* Auth middleware combines session + user + society verification into **1 SQL JOIN** (`sessions JOIN users JOIN societies`) instead of 3 separate queries; TanStack Query caches farmer lists & active rate charts client-side (`staleTime: 10 min`) to prevent redundant reads during a shift.

| Workflow | Human Actions | HTTP Requests | API Handlers | Prisma Queries | **SQL Statements** (incl. `BEGIN`/`COMMIT` + `SET LOCAL` if RLS) |
|---|---:|---:|---:|---:|---:|
| **Login** (`POST /auth/login`) | 1 | 2 (`login` + `me`) | 2 | 4 (`user`, `update fail/ok`, `session`, `audit`) | **6** (`BEGIN`, `SELECT user`, `INSERT session`, `INSERT audit`, `COMMIT` + `me` `SELECT`) |
| **Shift Start / Cache Warm** (`farmers`, `rate-charts`, `assignments`) | 1 | 3 | 3 | 3 | **4** (3 `SELECT`s + 1 `auth` JOIN cached or shared) |
| **Milk Collection Entry** (`POST /milk-collections`) | 1 | 1 | 1 | 6 (`auth`, `idem`, `rate_chart`, `collection`, `ledger`, `audit`) | **9** (`auth SELECT` + `BEGIN`, `idem INSERT`, `rate SELECT`, `coll INSERT`, `ledger INSERT`, `audit INSERT`, `COMMIT`, `idem UPDATE` combined) — *conservative unbundled: **11–12*** |
| **Correction / Cancel** (`POST /milk-collections/:id/correct`) | 1 | 1 | 1 | 7 | **11** (`auth` + `BEGIN`, `lock/update coll`, `period check`, `revision`, `rev/rep ledger`, `stale bills`, `audit`, `COMMIT`) |
| **Feed Sale (Credit/Cash)** (`POST /feed-sales`) | 1 | 1 | 1 | 7–8 | **11–12** (`auth` + `BEGIN`, `idem`, `FOR UPDATE item`, `update stock`, `movement`, `sale`, `ledger/fin`, `audit`, `COMMIT`) |
| **Farmer Payment** (`POST /payments`) | 1 | 1 | 1 | 7–8 | **11–12** (`auth` + `BEGIN`, `idem`, `FOR UPDATE farmer`, `SUM ledger`, `payment`, `ledger`, `finance`, `audit`, `COMMIT`) |
| **Operational / Financial Report** (`GET /reports/...`) | 1 | 1 | 1 | 2–3 | **4–5** (`auth` + SQL `GROUP BY` / ledger `SUM` + optional `audit`) |
| **Document Upload** (`POST /documents`) | 1 | 1 | 1 | 5 | **8–9** (`auth` + `BEGIN`, `FOR UPDATE society`, `SUM quota`, `INSERT doc`, `INSERT blob`, `audit`, `COMMIT`) |
| **Document Download** (`GET /documents/:id/download`) | 1 | 1 | 1 | 2–3 (or **0** on `ETag` `304`) | **3–4** (`auth` + `doc` + `blob` + `audit`) |

### 1.3 Low / Expected / High 30-Day Scenarios (1 Society)

*Maintenance & Backup baseline (30 days):* 30 daily `sessions`/`idempotency_keys` prune runs (~4 SQL/day = **120**), local health checks (~60/day = **1,800**), and 30 daily `pg_dump` backups (~150–250 SQL statements per schema/table dump = **~6,000**). Subtotal maintenance = **~8,000 SQL/month**.

| Metric (30-Day Month, 1 Society) | **Low** (100 milk/day, ~50 farmers) | **Expected** (300 milk/day, ~150 farmers) | **High** (500 milk/day, ~250+ farmers) |
|---|---:|---:|---:|
| **Human User Actions** *(milk + feed + pay + corrections + reports + docs)* | ~3,850 | ~11,550 | ~19,400 |
| **HTTP Requests** *(incl. login, shift warm, assets cached)* | ~4,600 | ~13,200 | ~22,500 |
| **API Handler Executions** | ~4,600 | ~13,200 | ~22,500 |
| **Prisma Queries** *(mean ~5.2–5.5 per API call)* | ~24,000 | ~71,000 | ~120,000 |
| **Background / Maintenance Jobs** *(prune + health)* | ~1,920 SQL | ~1,920 SQL | ~1,920 SQL |
| **File Upload / Download SQL** *(30–120 ops/mo)* | ~300 SQL | ~600 SQL | ~1,200 SQL |
| **Daily `pg_dump` Backup SQL** *(30 runs/mo)* | ~6,000 SQL | ~6,000 SQL | ~6,000 SQL |
| **Total Estimated SQL Statements / Month** *(incl. `BEGIN`/`COMMIT`)* | **~52,000** | **~145,000** | **~238,000** |
| **Avg / Peak SQL Throughput** | ~0.02/s avg · ~1/s peak | ~0.06/s avg · ~2–3/s peak | ~0.09/s avg · ~4–5/s peak |

**Key Finding:** Under a **High** single-society month (**~238,000 SQL statements**), Prisma Postgres Free's **200,000 operations/month hard cap** is **exceeded** and would block live milk-collection writes mid-month. Conversely, on **self-hosted local PostgreSQL on already-owned hardware**, 238,000 SQL/month (< 0.1 queries/sec average) is trivial.

### 1.4 Pilot Telemetry Verification Plan (`R5-M1`)

Before any production approval, enable PostgreSQL `pg_stat_statements` + Fastify request/Prisma query middleware counters during a 14-day synthetic & pilot soak test to measure:
1. Actual `calls` in `pg_stat_statements` per 100 milk collections, feed sales, payments, and reports.
2. Actual HTTP-to-Prisma-to-SQL amplification ratio (verifying zero N+1 loops).
3. Actual `document_blobs` upload/download frequency and cache hit rate (`304 Not Modified`).

---

## 2. Concern D — ONE Recommended Zero-Additional-Cost Production Architecture (`DR-32`)

Because paid hosting is permanently prohibited and no free cloud tier guarantees permanent uptime, daily backups, or DPDP processing contracts, the **single recommended ₹0 production architecture** is:

> **Self-Hosted Single-Node Local Deployment on Already-Owned Hardware (Society PC or Prathmesh's Existing Hardware)**

### 2.1 Component Architecture on Already-Owned Hardware

| Layer | Component & Runtime | How It Runs at ₹0 |
|---|---|---|
| **React Frontend** | React 19 (`v19.3.1`) + Vite 8 static bundle (`apps/web/dist`) | Built once at release; served locally over HTTPS by Fastify (`@fastify/static`) — zero external CDN needed |
| **Node.js Backend** | Node.js 24/26 LTS + Fastify v5 (`apps/api`) | Managed OS background service (Windows Task Scheduler/`nssm` or Linux `systemd`) bound to `127.0.0.1:3000` |
| **ORM & Single DB** | Prisma 7 (`@prisma/adapter-pg`) + **PostgreSQL 17–19** | Local PostgreSQL OS service bound strictly to `127.0.0.1:5432` (never exposed to LAN/WAN); stores all ERP + `document_blobs` |
| **HTTPS & Domain** | **Caddy** local reverse proxy (`tls internal`) | Automatic internal Certificate Authority (`caddyserver.com`); serves `https://dairymitra.local` (or LAN IP) over HTTPS with **zero paid domain or public DNS**. Root CA cert installed once on counter devices so `HttpOnly; Secure` cookies work cleanly on LAN |

### 2.2 Operational Reality, Connectivity & Limitations

1. **LAN / Counter Access (Works 100% Offline):** Counter operator PC/phone/tablet connects over existing society Wi-Fi/Ethernet LAN to the host PC. Zero internet required for morning/evening milk collection, printing slips, feed sales, or payments.
2. **Remote WAN Access Limitation:** Rural/residential broadband commonly uses dynamic IPs and Carrier-Grade NAT (CGNAT), which block inbound port-forwarding; free third-party tunnels/VPNs are not guaranteed free forever. **Remote internet access is therefore out of scope at ₹0** unless existing owner/society connectivity provides a static public IPv4/IPv6 without cost.
3. **Host Offline Availability:** When the host PC is shut down, sleeping, or loses power, **DairyMitra is unavailable**. This fits daily shift-hours operation at the society if the PC runs during counter + secretary hours, **not** 24/7 always-on remote access.
4. **Power, Security Updates & Monitoring:**
   - Host PC requires an existing **UPS / inverter** (or healthy laptop battery) so sudden village power cuts do not interrupt active shifts or corrupt disk caches (PostgreSQL WAL protects committed transactions on crash, but unbacked power loss causes shift downtime).
   - Host OS firewall blocks all inbound ports except Caddy `443` on LAN; OS & PostgreSQL security updates applied monthly by owner/operator.
   - Secretary Dashboard (`S02`) surfaces local health, last verified encrypted backup timestamp, integrity status, and free disk warning (`< 20%`).

### 2.3 Explicit Missing-Prerequisite Deployment Gate (`G-C-HW`)

Real-data production deployment is **BLOCKED** under `G-C` / `G-C-HW` until the owner verifies that already-owned hardware satisfies **all** prerequisites without spending money:

| Prerequisite | Minimum Requirement (Zero-Spend Check) | Status |
|---|---|---|
| **H1: Host Computer** | Existing 64-bit dual-core+ PC/laptop with **≥ 4 GB RAM** (8 GB recommended) | **UNVERIFIED (Blocks `G-C`)** |
| **H2: Internal Disk** | **≥ 50 GiB free SSD/HDD** (live PG ~5 GiB + 14-copy encrypted backup ring ~35 GiB + temp restore headroom) | **UNVERIFIED (Blocks `G-C`)** |
| **H3: Power Backup** | Existing working UPS/inverter or healthy laptop battery covering shift + shutdown | **UNVERIFIED (Blocks `G-C`)** |
| **H4: Offline Backup Media** | Existing **≥ 64 GiB** removable USB drive / external HDD (or second existing PC) for off-device encrypted copies | **UNVERIFIED (Blocks `G-C`)** |
| **H5: Supported OS** | Windows 10/11 or supported Linux still receiving security patches | **UNVERIFIED (Blocks `G-C`)** |
| **H6: Host Custody (`DR-08`)** | Written confirmation whether host PC sits at the society (society-run) or with Prathmesh | **OPEN (`DR-08`/`DR-32`)** |

*If any of H1–H5 is missing on already-owned hardware, deployment remains **BLOCKED** until suitable existing hardware is made available at ₹0.*

---

## 3. Non-Production Cloud Tiers (Dev, CI & Synthetic Demos Only)

No free cloud provider is recommended for real-data production. Official verified limits (retrieved 2026-12-18) are recorded strictly for non-production developer testing/CI:

- **GitHub Actions + PostgreSQL 17–19 service container:** Automated CI unit/integration/Playwright tests on synthetic data.
- **Non-production synthetic demo options (NOT production):** Cloudflare Pages Free (unlimited static bandwidth, 500 builds/mo, commercial allowed; Vercel Hobby disqualified by non-commercial ToS), Render Free (15-min idle sleep → 30–60 s cold start, 512 MB RAM, 750 hrs/mo), Prisma Postgres Free (200k SQL ops/mo hard cap, 2 GB storage, 12-hr PITR, no daily backups), Neon Free (1 GB storage, 100 CU-hrs/mo, 6-hr PITR). **Paid plans are never recommended.**
