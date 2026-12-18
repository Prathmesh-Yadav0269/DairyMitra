# DairyMitra — System Architecture (Phase 1 Planning — Rev 2.1)

- **Owner and sole author:** Prathmesh Yadav
- **Phase 1 Status:** **CLOSED — OWNER APPROVED (Rev 2.1, 2026-12-18).** Architecture approval: **COMPLETE** · New development prompts consumed: **0 / 18** · Production/deployment readiness: **NOT APPROVED** (gated by `G-B`, `G-C`, `G-C-HW`, `G-D`). Official record: [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md).
- **Supersession Notice:** Rev 1 preserved Python 3.11 + Streamlit + MongoDB. Per Owner Mandate (`DR-30`), Rev 2.1 supersedes that stack with **React + TypeScript**, **Node.js + TypeScript**, **Fastify**, **Prisma**, and **exactly ONE PostgreSQL database** (including in-DB file/document storage) at a **permanent ₹0 budget**. See [PHASE_1_REVISION_SUMMARY.md](PHASE_1_REVISION_SUMMARY.md) for disposition and [POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md](POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md) for schema, capacity, and backup/restore design.

---

## 1. Architecture Principles (Rev 2)

1. **Fixed Stack Only (`DR-30`):** React + TypeScript SPA frontend; Node.js (24/26 LTS) + TypeScript API backend; Prisma 7 ORM; single PostgreSQL 17–19 database (no MongoDB, no second DB, no external object storage, no paid services).
2. **History Is Append-Only (`D6`):** Corrections and cancellations append `entry_revisions`, `farmer_ledger_entries`, and `stock_movements`; database triggers reject `UPDATE`/`DELETE` on append-only tables.
3. **Ledger-Derived Balances:** Farmer balances derive strictly from `SUM(signed_amount)` on `farmer_ledger_entries`, never mutable statuses.
4. **Exact Decimal End-to-End (`NFR-REL-01`):** JSON strings over HTTP (`"480.00"`), `decimal.js` (34-digit precision, rejecting JS `number`) in TypeScript domain logic, `NUMERIC(p, s)` in PostgreSQL. Rate charts are looked up by `collection_date` and snapshotted.
5. **Service-Layer Authorization:** All auth, RBAC, tenant scoping, validation, and transaction boundaries live in backend services. The React SPA never accesses Prisma or PostgreSQL directly.
6. **Stateless API Runtime & Self-Hosted Packaging:** API writes zero user uploads or ML artifacts to local disk (`document_blobs` lives inside PostgreSQL). Vite builds static assets served locally by `@fastify/static` behind Caddy (`tls internal`) on already-owned hardware (`DR-32`), with zero paid cloud dependencies.

---

## 2. Monorepo Structure, Module Boundaries & Selected Libraries

```text
apps/
  web/      # React 19 (v19.3.1) + TypeScript + Vite 8 (v8.4.x) SPA
  api/      # Node.js 24/26 LTS + TypeScript + Fastify v5 REST API + @fastify/static
packages/
  shared/   # Pure TypeScript: money.ts (decimal.js), Zod schemas, roles/permissions, i18n keys
prisma/
  schema.prisma, migrations/, seed.ts
```

### 2.1 Supporting Library & Verified Version Selection (Retrieved 2026-12-18)

| Area | Selected Library / Version | Rationale & Official Source Basis |
|---|---|---|
| **Web Build & Routing** | React 19 (`v19.3.1`), Vite 8 (`v8.4.x`), React Router | Verified current stable releases (`react.dev`, `vite.dev`); static `dist/` served cleanly by `@fastify/static` or CI preview |
| **Server State & Caching** | `@tanstack/react-query` | Caches farmer lists & rate charts client-side (`staleTime`), cutting redundant SQL reads on low-spec hardware |
| **Forms & Validation** | `react-hook-form` + `zod` | Shares Zod schemas directly with `apps/api` via `packages/shared`; accessible keyboard error focus |
| **UI Styling & i18n** | Tailwind CSS + `react-i18next` | Responsive counter/mobile layouts without heavy UI-kit bloat; runtime `en`/`hi`/`mr` switching |
| **Backend Runtime & API** | Node.js 24/26 LTS (`nodejs.org`), Fastify v5 (`v5.x`, `fastify.dev`), `@fastify/cookie`, `@fastify/cors`, `@fastify/helmet`, `@fastify/rate-limit`, `@fastify/multipart`, `@fastify/static` | Active/Maintenance LTS tested with Prisma; low memory/CPU footprint (~4 GB RAM host friendly) |
| **ORM & Database** | Prisma 7 (`@prisma/adapter-pg` + `pg`) + PostgreSQL 17–19 (`postgresql.org`) | Current stable Prisma line (`prisma.io`); TypeScript client, parameterized SQL, ACID `$transaction`, versioned migrations |
| **Local HTTPS Proxy** | Caddy (`tls internal`) | Official local internal CA (`caddyserver.com`) providing LAN HTTPS with zero paid domains or external certs |
| **Exact Decimal Math** | `decimal.js` | 34-digit precision matching IEEE 754 `decimal128`; replaces Python `decimal.Decimal` (`src/domain/money.py`) |
| **Structured Logging** | `pino` (Fastify built-in) | Fast JSON logs with key redaction (`password`, `token`, `cookie`, `bankAccount`) |
| **Testing** | Vitest 5 (`v5.1.x`, `vitest.dev`) + `@playwright/test` | Fast TypeScript unit + real-PostgreSQL integration tests + keyboard/double-click browser E2E |

*Rejected bloat:* No Redis (violates single-DB mandate), no GraphQL, no heavy headless Chromium inside the API server for PDFs (stream CSV/lightweight print).

### 2.2 Layer Responsibilities

| Layer | Location | Responsibility |
|---|---|---|
| **React SPA** | `apps/web/src` | Render Marathi/Hindi/English screens, keyboard-first counter forms, client `Idempotency-Key` management, API client |
| **HTTP Routes** | `apps/api/src/routes` | Parse/validate request via Zod, extract cookie session + CSRF + `Idempotency-Key`, call service, map `AppError` to HTTP status |
| **Services** | `apps/api/src/services` | Enforce auth, active account, default-deny RBAC, `operator_assignments`, `society_id` scoping, ACID `prisma.$transaction`, audit logging |
| **Domain Core** | `packages/shared/src` | Pure functions: `money.ts`, `rateEngine.ts`, `ledgerRules.ts`, `periodRules.ts`, `roundingPolicy.ts` (zero I/O) |
| **Persistence** | `apps/api/src/db` | Tenant-scoped Prisma client extension, `SELECT ... FOR UPDATE` helpers, `BYTEA` blob accessors |

---

## 3. Data Flow (Milk Entry & Correction Sequence)

```mermaid
sequenceDiagram
  participant UI as Operator React SPA
  participant API as Fastify Route + Auth Middleware
  participant SVC as MilkCollectionService
  participant DOM as Domain (rateEngine + money.ts)
  participant DB as PostgreSQL (prisma.$transaction)

  UI->>API: POST /api/v1/milk-collections (Cookie + X-CSRF-Token + Idempotency-Key)
  API->>SVC: submitCollection(actor, payload, idemKey)
  SVC->>SVC: Check RBAC (OPERATOR/SECRETARY), assignment, Zod bounds
  SVC->>DOM: resolveRateAndAmount(chartForDate, qty, fat, snf, roundingPolicy) using decimal.js
  SVC->>DB: BEGIN -> INSERT idempotency_keys -> SELECT rate_chart -> INSERT milk_collections + rate_snapshot -> INSERT farmer_ledger_entries -> INSERT audit_logs -> COMMIT
  Note over SVC,DB: Unique violation on (society_id, scope, idem_key) -> replay stored result if payload_hash matches, else 409 CONFLICT
  DB-->>SVC: Committed record + receipt
  SVC-->>API: 201 Created (or 200 Replay) with decimal strings
  API-->>UI: Rotate Idempotency-Key in form state & focus Farmer field
```

**Correction / Cancellation (Secretary Only):** Load entry with `version` → verify `bill_periods` state (`OPEN`/`CLOSED`/`PAID` per `DR-25`) → inside `prisma.$transaction`: conditional update `WHERE id=$id AND society_id=$s AND status='ACTIVE' AND version=$v` → insert `entry_revisions` (with mandatory `reason`) → insert reversal + optional replacement `farmer_ledger_entries` → mark affected OPEN `bills` `is_stale=true` → insert `audit_logs` → COMMIT.

---

## 4. API Contracts, Validation & Error Handling

- **Base Path & Versioning:** `/api/v1/*` JSON REST API (`Content-Type: application/json`), plus `multipart/form-data` for `POST /api/v1/documents` and binary stream for `GET /api/v1/documents/:id/download`.
- **Canonical Endpoints:**
  - `/api/v1/auth` (`login`, `logout`, `me`, `reauth` step-up)
  - `/api/v1/users` & `/api/v1/assignments` (`SECRETARY` only)
  - `/api/v1/farmers` (`GET/POST/PATCH`, `/:id/ledger`, `/:id/balance`)
  - `/api/v1/rate-charts` (`GET/POST`, `/:id/preview`, `/:id/activate`)
  - `/api/v1/milk-collections` (`GET/POST`, `/:id/flag`, `/:id/correct`, `/:id/cancel`, `/:id/revisions`)
  - `/api/v1/milk-sales`, `/api/v1/suppliers`, `/api/v1/inventory`, `/api/v1/feed-purchases`, `/api/v1/feed-sales`
  - `/api/v1/payments`, `/api/v1/bill-periods`, `/api/v1/bills`, `/api/v1/finance`, `/api/v1/reports`
  - `/api/v1/documents` (`POST` upload, `GET` metadata list, `GET /:id/download`, `DELETE /:id` soft-delete)
  - `/api/v1/audit-logs`, `/api/v1/health`
- **Validation:** Every request body, path param, and query param validated at the Fastify boundary using shared Zod schemas. Money/rate/quantity inputs must match `/^-?\d+(\.\d{1,4})?$/` string regex; JS `number` rejected with `400 VALIDATION_ERROR`.
- **Standard Error Envelope:**
  ```json
  {
    "error": {
      "code": "INSUFFICIENT_STOCK",
      "messageKey": "errors.insufficient_stock",
      "message": "Requested quantity exceeds available stock.",
      "details": { "field": "quantity" },
      "correlationId": "uuid"
    }
  }
  ```
  Unexpected 500 errors log full context server-side with `correlationId` and return a generic translated message (never stack traces or SQL details, `NFR-OPS-02`).

---

## 5. Tenant Isolation Summary (`DR-01`, `DR-09`)

Enforced identically at 4 layers (schema details in [POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md §5](POSTGRESQL_DATABASE_AND_STORAGE_DESIGN.md#5-tenant-isolation-society_id--retention)):
1. **Server Session (`ActorContext`):** `society_id` resolved strictly from `sessions` row at request auth; never accepted from client payloads.
2. **Service Authorization:** All services operate solely on `actor.societyId`; cross-society resource IDs return `404 NOT_FOUND`.
3. **Tenant-Scoped Prisma Extension:** Automatically injects `society_id` on every query/mutation; unscoped `prisma` banned in service layer by ESLint.
4. **Physical Composite FKs & Indexes (+ optional RLS):** Every tenant table leads indexes with `society_id` and enforces composite `(society_id, id)` foreign keys.

---

## 6. Environment, Secrets, i18n, Accessibility & Build Workflow

- **Environment & Secrets:** `.env` validated on API startup via Zod (`DATABASE_URL`, `APP_SECRET_KEY` ≥ 64 random chars, `CORS_ORIGIN`, `APP_ENV`, `SCRYPT_COST_N`). Missing or default `CHANGE_ME` secrets fail boot immediately. `.env` permissions restricted to the host service user; never committed to Git.
- **Logging:** `pino` JSON logs with `redact: ['req.headers.cookie', '*.password', '*.token', '*.bankAccount']`; 1-year log retention alignment (`NFR-SEC-04`).
- **Internationalization (`FR-I18N-01`, `DR-26`):** JSON translation bundles (`en.json`, `hi.json`, `mr.json`) in `apps/web/src/i18n/`, defaulting to Marathi (`mr`) or user preference; numerals/dates formatted consistently (`DD/MM/YYYY`, `₹`); CI fails on missing keys across any language. Marathi/Hindi dairy terminology requires society user review before release (`DR-26`).
- **Responsive Design & Accessibility (`NFR-USA-01/02`, `DR-21`):** Tailwind mobile-first layouts usable on 360 px phones, tablets, and desktop counters; keyboard-only Tab/Enter flow on milk/feed entry; ≥ 44 px touch targets; high-contrast colorblind-safe status badges + text labels; optional large-font toggle; targeting WCAG 2.2 AA (target only, not a compliance claim).
- **Testing & Build Workflow:** `npm ci` deterministic lockfile install; `tsc --noEmit` + `eslint` + `vitest` (unit + real PostgreSQL 17–19 container) + `playwright` E2E; Vite builds `apps/web/dist` served by `@fastify/static` behind Caddy `tls internal` on already-owned host hardware (`DR-32`).
- **Telemetry & Local Monitoring:** `pg_stat_statements` + Fastify/Prisma counters measure pilot SQL/storage baselines (`R5-M1`); Secretary Dashboard (`S02`) reads `backup_status.json` to display last verified backup, integrity status, and low-disk (`< 20%`) warnings.

---

## 7. Security & Operational Architecture (Deliverable 9)

| Domain | Rev 2 Design & Controls |
|---|---|
| **Password Hashing** | Node native `crypto.scrypt` (`N=16384`, `r=8`, `p=1`, 64-byte key, 16-byte random salt, algorithm-tagged `$scrypt$v=1$...`) with `crypto.timingSafeEqual`. Configurable work factor; no native C++ `bcrypt` compilation issues on Windows/Linux. |
| **Session Management** | Opaque 32-byte random token stored in **`HttpOnly; Secure; SameSite=Lax; Path=/`** cookie; server stores HMAC-SHA256(`APP_SECRET_KEY`, token) in `sessions` table; idle + absolute TTL (`480 min`); immediate session revocation on password change, role change, or deactivation (`FR-AUTH-02`); `last_reauth_at` fresh-password check for rate/period/role changes (`FR-AUTH-03`). |
| **RBAC & Least Privilege** | Canonical 3 roles (`SECRETARY`, `OPERATOR`, `AUDITOR`) per `DR-22`; `OPERATOR` further constrained by `operator_assignments` (`MILK`/`FEED`, `MORNING`/`EVENING`); `farmer_balance:read` withheld from `OPERATOR` until `DR-02` decided; `AUDITOR` masked read-only until PII scope approved. |
| **API Authorization** | Every protected route requires Fastify preHandler auth + explicit `authorize(actor, permission)` inside the service layer (`NFR-SEC-01`, default deny). |
| **SQL Injection Protection** | Prisma parameterized queries everywhere; `$queryRawUnsafe` and `$executeRawUnsafe` banned by ESLint rule; only static SQL literals in migrations/triggers. |
| **CSRF / CORS / Browser Headers** | Strict allowlisted `CORS_ORIGIN` (`credentials: true`); synchronizer CSRF token bound to server session required via `X-CSRF-Token` on all mutating (`POST/PATCH/PUT/DELETE`) requests; `@fastify/helmet` CSP, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, HSTS in production. |
| **Rate Limiting & Abuse** | `@fastify/rate-limit` per-IP + per-username login throttling + DB-backed account lockout (`5` failures → `15 min` lock); strict body size limits (`100 KB` JSON, `5 MiB` file upload). |
| **Secret & Credential Rotation** | Dual-key or scheduled rotation runbook for `APP_SECRET_KEY` (invalidating active sessions cleanly) and PostgreSQL credentials; quarterly rotation reminder; zero secrets in repo (`gitleaks` CI gate). |
| **Audit & PII Handling** | Append-only `audit_logs` (DB trigger protected); mask farmer phone/bank numbers in UI/exports where unneeded (`AUDITOR` masked views); zero raw PII or credentials in application logs; DPDP Rule 6 safeguards as baseline. |
| **Backup, Monitoring & Incident Response** | Daily automated encrypted `pg_dump` (`age`/`gpg`) + `pg_restore --list` integrity verify + offline USB copy + monthly ephemeral `pg_restore` drill (before real data, `G-C` & `G-C-HW`); Secretary Dashboard backup/disk alerts; written 72-hour DPDP breach escalation runbook (`Rule 7`, `P0-05 §11.3`). *No legal compliance claimed without professional sign-off (`DR-12`).* |

---

## 8. Known Defect Register (`DEF-01`..`DEF-10` — Rev 2 Disposition)

Baseline reproduction evidence on legacy Python/MongoDB 8.2.3 is preserved verbatim in [R1_M1_BASELINE_REPORT.md](R1_M1_BASELINE_REPORT.md).

| ID | Defect | Legacy Status (`main` `bb3e92b`) | Rev 2 Architectural Elimination (PostgreSQL + Node + React) |
|---|---|---|---|
| **DEF-01** | Duplicate submissions | Reproduced on MongoDB `milk_collections` | Single `idempotency_keys` table committed inside `prisma.$transaction` + React `Idempotency-Key` state retained across retries/cold-starts |
| **DEF-02** | Concurrent payments | Reproduced (2 threads both read stale balance) | `SELECT id FROM farmers ... FOR UPDATE` inside ACID `prisma.$transaction` + ledger `SUM` cap check |
| **DEF-03** | Repeated cancellations | Reproduced race on `correction_history` & audit logs | Conditional `WHERE status='ACTIVE' AND version=$v` + `entry_revisions` + unique `(society_id, source_module, source_id, entry_type)` reversal index |
| **DEF-04** | Incorrect historical balances | Reproduced rate lookup; static as-of gap | Append-only `farmer_ledger_entries` queried by `effective_date <= d` + effective-dated `rate_charts` |
| **DEF-05** | Truncated queries | Reproduced (`limit=5000`/`20000` still in `main`) | SQL `SUM()` / `GROUP BY` aggregations + explicit cursor/page pagination + CI grep gate banning silent limits |
| **DEF-06** | Non-atomic writes | Reproduced compensating `CANCELLED` row | Single PostgreSQL ACID `prisma.$transaction` covering entry + ledger + finance + audit; zero compensating-write hacks |
| **DEF-07** | Float money persistence | Fixed on 8 legacy money collections (PR #11); **quantities/FAT/SNF still float** | PostgreSQL `NUMERIC(p,s)` on ALL money, rate, quantity, stock, FAT/SNF columns + `decimal.js` + JSON decimal strings |
| **DEF-08** | Rate effective dates | Reproduced (`resolve_applicable_rate` ignores date) | `rate_charts` lookup by `collection_date` + `btree_gist` / serialized non-overlap check + `rate_snapshot_json` |
| **DEF-09** | Dependency reproducibility | Static (`requirements.txt` lacks lockfile) | Pinned Node.js 24/26 LTS (`.nvmrc`/`engines`) + committed `package-lock.json` + `npm ci` CI verification |
| **DEF-10** | Fake-DB test gap | 125 `FakeDatabase` tests + 8 real-MongoDB money tests | Zero in-memory fake DB: real PostgreSQL 17–19 integration + 20-way concurrency tests mandatory in CI |
