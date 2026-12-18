# DairyMitra — Single PostgreSQL Database, Capacity Model & Backup Design (Rev 2.1)

- **Owner and sole author:** Prathmesh Yadav
- **Phase 1 Status:** **CLOSED — OWNER APPROVED (Rev 2.1, 2026-12-18).** Architecture approval: **COMPLETE** · Provisional file quotas (`DR-31`) require `R5-M1` pilot telemetry before production · Deployment/production readiness: **NOT APPROVED** (gated by `G-C` and `G-C-HW`). Official record: [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md). Supersedes Rev 1 MongoDB collections, BSON `Decimal128` (`DR-10`), and replica-set (`DR-11`) design.
- **Database count:** **Exactly ONE persistent application PostgreSQL database** (PostgreSQL 17–19; PostgreSQL 19 stable announced Nov 19, 2026; exact major pinned in `R1-M1` across local host and CI). Used with **Prisma 7** (`@prisma/adapter-pg` + `pg`). No MongoDB, no second application DB, no external object storage, and no paid backup service.

---

## 1. Precision, Numeric Types & Financial Calculation Boundaries

### 1.1 Exact Numeric Column Policy (`NFR-REL-01`)

Binary floating-point types (`REAL`, `DOUBLE PRECISION`, `FLOAT`, Prisma `Float`) are **strictly forbidden** on all monetary, rate, quantity, stock, and milk-quality columns. Every financial and physical measurement column uses PostgreSQL arbitrary-precision `NUMERIC(p, s)`:

| Data Category | PostgreSQL Type | Prisma Schema Type | Examples |
|---|---|---|---|
| Monetary amounts & balances | `NUMERIC(18, 4)` | `Decimal @db.Decimal(18, 4)` | `total_amount`, `amount`, `balance_due`, `signed_amount` |
| Milk rates & rate factors | `NUMERIC(14, 4)` | `Decimal @db.Decimal(14, 4)` | `rate_per_liter`, `base_rate`, `fat_factor`, `snf_factor`, `min_rate` |
| Quantities & stock balances | `NUMERIC(14, 3)` | `Decimal @db.Decimal(14, 3)` | `quantity_liters`, `quantity`, `current_stock`, `quantity_delta` |
| Milk quality percentages / CLR | `NUMERIC(6, 3)` | `Decimal @db.Decimal(6, 3)` | `fat_percent`, `snf_percent`, `clr_reading` |
| Tax rate percentages (optional) | `NUMERIC(5, 2)` | `Decimal @db.Decimal(5, 2)` | `tax_rate_percent` (configurable field only, `DR-15`) |

### 1.2 Financial Calculation Boundary (`packages/shared/src/money.ts`)

1. **API & Wire Boundary:** Monetary values are transmitted over JSON exclusively as **canonical decimal strings** (e.g., `"480.0000"` or `"480.00"`), never JSON `number`, preventing IEEE-754 precision loss.
2. **Domain Arithmetic:** All calculations run in TypeScript using **`decimal.js`** configured to 34 significant digits (IEEE 754 `decimal128`-equivalent precision), preserving legacy `src/domain/money.py` validation invariants:
   - Reject JS `number`, `boolean`, `null`, `undefined`, `NaN`, `Infinity`, `-Infinity`, empty strings, and malformed strings with typed `ValidationError`.
   - Trap/reject unapproved inexact divisions unless an explicit `RoundingPolicy` is supplied.
3. **Commercial Rounding (`DR-03` OPEN):** `RoundingPolicy` (`rateScale`, `entryAmountScale`, `dayTotalScale`, `billScale`, `mode`) is loaded per society from `societies.settings_json` (validated via Zod). No universal Indian dairy rounding rule is invented; R1/synthetic tests use an explicit labelled synthetic test fixture gated by **G-B** before R2/R3 production billing.
4. **Advisory Estimates (`BR-MONEY-02`):** Any R4 statistical/advisory estimate never writes to `milk_collections`, `farmer_ledger_entries`, `farmer_payments`, `bills`, or `financial_transactions`.

---

## 2. Entity-Relationship Overview

```mermaid
erDiagram
    societies ||--o{ users : employs
    societies ||--o{ farmers : registers
    societies ||--o{ rate_charts : configures
    societies ||--o{ milk_collections : records
    societies ||--o{ farmer_ledger_entries : posts
    societies ||--o{ farmer_payments : disburses
    societies ||--o{ bill_periods : opens
    societies ||--o{ documents : stores
    farmers ||--o{ milk_collections : delivers
    farmers ||--o{ feed_sales : purchases
    farmers ||--o{ farmer_ledger_entries : holds_account
    farmers ||--o{ farmer_payments : receives
    farmers ||--o{ bills : billed_in
    rate_charts ||--o{ rate_chart_slabs : defines
    rate_charts ||--o{ milk_collections : prices
    bill_periods ||--o{ bills : generates
    suppliers ||--o{ feed_purchases : supplies
    inventory_items ||--o{ stock_movements : tracks
    documents ||--|| document_blobs : contains_bytea
```

---

## 3. Complete Relational Schema (24 Tables)

All tables use `UUID` primary keys (`gen_random_uuid()` or application UUIDv7). All tenant-scoped tables carry `society_id UUID NOT NULL` and enforce **composite foreign keys** `FOREIGN KEY (society_id, <parent_id>) REFERENCES <parent_table>(society_id, id)` so cross-tenant links are physically impossible.

### 3.1 Tenancy, Identity & Authorization

1. **`societies`**: `id UUID PK`, `code TEXT UNIQUE NOT NULL`, `name TEXT NOT NULL`, `state TEXT NOT NULL DEFAULT 'Maharashtra'`, `is_active BOOLEAN NOT NULL DEFAULT true`, `storage_quota_bytes BIGINT NOT NULL DEFAULT 1073741824` (provisional per host tier, `DR-31`), `settings_json JSONB NOT NULL DEFAULT '{}'`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
2. **`users`**: `id UUID PK`, `society_id UUID NOT NULL FK -> societies(id)`, `username TEXT UNIQUE NOT NULL`, `email TEXT NULL`, `full_name TEXT NOT NULL`, `role TEXT NOT NULL CHECK (role IN ('SECRETARY','OPERATOR','AUDITOR'))`, `password_hash TEXT NOT NULL`, `preferred_language TEXT NOT NULL DEFAULT 'mr' CHECK (preferred_language IN ('en','hi','mr'))`, `is_active BOOLEAN NOT NULL DEFAULT true`, `failed_login_attempts INT NOT NULL DEFAULT 0`, `locked_until TIMESTAMPTZ NULL`, `password_changed_at TIMESTAMPTZ NOT NULL DEFAULT now()`, `version INT NOT NULL DEFAULT 1`, `created_at`, `updated_at`. Constraints: `UNIQUE (society_id, id)`, `UNIQUE (email) WHERE email IS NOT NULL`. Index: `(society_id, role, is_active)`.
3. **`sessions`**: `id UUID PK`, `society_id UUID NOT NULL`, `user_id UUID NOT NULL`, `token_hash CHAR(64) UNIQUE NOT NULL`, `csrf_token_hash CHAR(64) NOT NULL`, `is_active BOOLEAN NOT NULL DEFAULT true`, `revoked_reason TEXT NULL`, `last_seen_at TIMESTAMPTZ NOT NULL`, `last_reauth_at TIMESTAMPTZ NULL`, `expires_at TIMESTAMPTZ NOT NULL`, `created_at`. FK: `(society_id, user_id) -> users`. Indexes: `(society_id, user_id, is_active)`, `(expires_at)`.
4. **`operator_assignments`**: `id UUID PK`, `society_id UUID NOT NULL`, `operator_user_id UUID NOT NULL`, `entry_type TEXT NOT NULL CHECK (entry_type IN ('MILK','FEED'))`, `session_scope TEXT NOT NULL CHECK (session_scope IN ('MORNING','EVENING','ALL'))`, `collection_point TEXT NULL`, `is_active BOOLEAN NOT NULL DEFAULT true`, `created_by UUID NOT NULL`, `created_at`, `updated_at`. Index: `(society_id, operator_user_id, is_active, entry_type)`.

### 3.2 Farmers & Effective-Dated Rate Configuration

5. **`farmers`**: `id UUID PK`, `society_id UUID NOT NULL`, `member_code TEXT NOT NULL`, `full_name TEXT NOT NULL`, `contact_number TEXT NOT NULL`, `village TEXT NOT NULL`, `address TEXT NOT NULL`, `default_milk_type TEXT NOT NULL DEFAULT 'COW' CHECK (default_milk_type IN ('COW','BUFFALO'))`, `bank_account_masked TEXT NULL`, `bank_account_enc BYTEA NULL`, `bank_ifsc TEXT NULL`, `is_active BOOLEAN NOT NULL DEFAULT true`, `registration_date DATE NOT NULL`, `notes TEXT NULL`, `version INT NOT NULL DEFAULT 1`, `created_at`, `updated_at`. Unique: `(society_id, member_code)`, `(society_id, id)`. Indexes: `(society_id, is_active, village)`, `(society_id, full_name)`, `(society_id, contact_number)`.
6. **`rate_charts`**: `id UUID PK`, `society_id UUID NOT NULL`, `config_code TEXT NOT NULL`, `version INT NOT NULL DEFAULT 1`, `milk_type TEXT NOT NULL CHECK (milk_type IN ('COW','BUFFALO','MIXED'))`, `strategy TEXT NOT NULL CHECK (strategy IN ('LINEAR','SLAB','GRID_2D'))`, `effective_from DATE NOT NULL`, `effective_to DATE NULL`, `base_rate NUMERIC(14,4) NULL`, `fat_factor NUMERIC(14,4) NULL`, `snf_factor NUMERIC(14,4) NULL`, `min_rate NUMERIC(14,4) NOT NULL CHECK (min_rate >= 0)`, `is_active BOOLEAN NOT NULL DEFAULT true`, `created_by UUID NOT NULL`, `created_at`. Unique: `(society_id, config_code, version)`, `(society_id, id)`. Non-overlap: `EXCLUDE USING gist (society_id WITH =, milk_type WITH =, daterange(effective_from, COALESCE(effective_to, 'infinity'::date), '[]') WITH &&) WHERE (is_active = true)` (requires `btree_gist`; fallback = `Serializable` transaction + `pg_advisory_xact_lock`). Index: `(society_id, milk_type, is_active, effective_from DESC)`.
7. **`rate_chart_slabs`**: `id UUID PK`, `society_id UUID NOT NULL`, `rate_chart_id UUID NOT NULL`, `fat_min NUMERIC(6,3) NOT NULL`, `fat_max NUMERIC(6,3) NOT NULL`, `snf_min NUMERIC(6,3) NOT NULL`, `snf_max NUMERIC(6,3) NOT NULL`, `rate_per_liter NUMERIC(14,4) NOT NULL CHECK (rate_per_liter >= 0)`. FK: `(society_id, rate_chart_id) -> rate_charts ON DELETE CASCADE`. Check: `fat_min <= fat_max AND snf_min <= snf_max`. Index: `(society_id, rate_chart_id, fat_min, snf_min)`.

### 3.3 Milk Collection & Sales

8. **`milk_collections`**: `id UUID PK`, `society_id UUID NOT NULL`, `collection_ref TEXT NOT NULL`, `farmer_id UUID NOT NULL`, `collection_date DATE NOT NULL`, `shift TEXT NOT NULL CHECK (shift IN ('MORNING','EVENING'))`, `milk_type TEXT NOT NULL CHECK (milk_type IN ('COW','BUFFALO','MIXED'))`, `quantity_unit TEXT NOT NULL DEFAULT 'LITER' CHECK (quantity_unit IN ('LITER','KG'))`, `quantity NUMERIC(14,3) NOT NULL CHECK (quantity > 0)`, `fat_percent NUMERIC(6,3) NOT NULL CHECK (fat_percent >= 0 AND fat_percent <= 15)`, `snf_percent NUMERIC(6,3) NOT NULL CHECK (snf_percent >= 0 AND snf_percent <= 15)`, `clr_reading NUMERIC(6,3) NULL`, `rate_chart_id UUID NULL`, `rate_per_liter NUMERIC(14,4) NOT NULL CHECK (rate_per_liter >= 0)`, `total_amount NUMERIC(18,4) NOT NULL CHECK (total_amount >= 0)`, `rate_snapshot_json JSONB NOT NULL`, `is_rejected BOOLEAN NOT NULL DEFAULT false`, `rejection_reason TEXT NULL`, `is_manual_override BOOLEAN NOT NULL DEFAULT false`, `override_reason TEXT NULL`, `flagged_for_review BOOLEAN NOT NULL DEFAULT false`, `flag_note TEXT NULL`, `status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','CANCELLED'))`, `version INT NOT NULL DEFAULT 1`, `recorded_by UUID NOT NULL`, `recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`. Unique: `(society_id, collection_ref)`, `(society_id, id)`. Indexes: `(society_id, farmer_id, collection_date DESC)`, `(society_id, collection_date DESC, shift, status)`, `(society_id, flagged_for_review, status)`.
9. **`milk_sales`**: `id UUID PK`, `society_id UUID NOT NULL`, `sale_ref TEXT NOT NULL`, `sale_date DATE NOT NULL`, `milk_type TEXT NOT NULL CHECK (milk_type IN ('COW','BUFFALO','MIXED'))`, `quantity_liters NUMERIC(14,3) NOT NULL CHECK (quantity_liters > 0)`, `sale_rate_per_liter NUMERIC(14,4) NOT NULL CHECK (sale_rate_per_liter >= 0)`, `total_amount NUMERIC(18,4) NOT NULL CHECK (total_amount >= 0)`, `buyer_name TEXT NOT NULL`, `buyer_type TEXT NOT NULL`, `buyer_contact TEXT NULL`, `status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','CANCELLED'))`, `version INT NOT NULL DEFAULT 1`, `recorded_by UUID NOT NULL`, `created_at`, `updated_at`. Unique: `(society_id, sale_ref)`, `(society_id, id)`. Index: `(society_id, sale_date DESC, status)`.

### 3.4 Feed Inventory, Purchases & Sales

10. **`suppliers`**: `id UUID PK`, `society_id UUID NOT NULL`, `supplier_code TEXT NOT NULL`, `name TEXT NOT NULL`, `contact_number TEXT NULL`, `gstin TEXT NULL`, `address TEXT NULL`, `is_active BOOLEAN NOT NULL DEFAULT true`, `version INT NOT NULL DEFAULT 1`, `created_at`, `updated_at`. Unique: `(society_id, supplier_code)`, `(society_id, id)`.
11. **`inventory_items`**: `id UUID PK`, `society_id UUID NOT NULL`, `item_code TEXT NOT NULL`, `name TEXT NOT NULL`, `category TEXT NOT NULL`, `unit TEXT NOT NULL`, `unit_cost NUMERIC(14,4) NOT NULL CHECK (unit_cost >= 0)`, `selling_price NUMERIC(14,4) NULL CHECK (selling_price >= 0)`, `tax_code TEXT NULL`, `tax_rate_percent NUMERIC(5,2) NULL`, `current_stock NUMERIC(14,3) NOT NULL DEFAULT 0 CHECK (current_stock >= 0)`, `min_stock_level NUMERIC(14,3) NOT NULL DEFAULT 0 CHECK (min_stock_level >= 0)`, `is_active BOOLEAN NOT NULL DEFAULT true`, `version INT NOT NULL DEFAULT 1`, `created_at`, `updated_at`. Unique: `(society_id, item_code)`, `(society_id, id)`. Index: `(society_id, category, is_active)`.
12. **`stock_movements`** *(Append-only — DB trigger forbids UPDATE/DELETE)*: `id UUID PK`, `society_id UUID NOT NULL`, `movement_ref TEXT NOT NULL`, `item_id UUID NOT NULL`, `movement_type TEXT NOT NULL CHECK (movement_type IN ('OPENING','PURCHASE_IN','SALE_OUT','ADJUSTMENT','REVERSAL'))`, `quantity_delta NUMERIC(14,3) NOT NULL CHECK (quantity_delta <> 0)`, `balance_after NUMERIC(14,3) NOT NULL CHECK (balance_after >= 0)`, `source_module TEXT NOT NULL`, `source_id UUID NULL`, `reverses_movement_id UUID NULL`, `reason TEXT NULL`, `actor_id UUID NOT NULL`, `movement_at TIMESTAMPTZ NOT NULL DEFAULT now()`. Unique: `(society_id, movement_ref)`, `(society_id, id)`. Index: `(society_id, item_id, movement_at DESC)`.
13. **`feed_purchases`**: `id UUID PK`, `society_id UUID NOT NULL`, `purchase_ref TEXT NOT NULL`, `supplier_id UUID NOT NULL`, `item_id UUID NOT NULL`, `purchase_date DATE NOT NULL`, `invoice_number TEXT NULL`, `quantity NUMERIC(14,3) NOT NULL CHECK (quantity > 0)`, `unit_price NUMERIC(14,4) NOT NULL CHECK (unit_price >= 0)`, `tax_amount NUMERIC(18,4) NOT NULL DEFAULT 0`, `total_amount NUMERIC(18,4) NOT NULL CHECK (total_amount >= 0)`, `payment_mode TEXT NOT NULL`, `status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','CANCELLED'))`, `version INT NOT NULL DEFAULT 1`, `recorded_by UUID NOT NULL`, `created_at`, `updated_at`. Unique: `(society_id, purchase_ref)`, partial `(society_id, supplier_id, invoice_number) WHERE invoice_number IS NOT NULL`, `(society_id, id)`.
14. **`feed_sales`**: `id UUID PK`, `society_id UUID NOT NULL`, `sale_ref TEXT NOT NULL`, `farmer_id UUID NOT NULL`, `item_id UUID NOT NULL`, `sale_date DATE NOT NULL`, `quantity NUMERIC(14,3) NOT NULL CHECK (quantity > 0)`, `unit_price NUMERIC(14,4) NOT NULL CHECK (unit_price >= 0)`, `tax_amount NUMERIC(18,4) NOT NULL DEFAULT 0`, `total_amount NUMERIC(18,4) NOT NULL CHECK (total_amount >= 0)`, `payment_mode TEXT NOT NULL CHECK (payment_mode IN ('CASH','CREDIT','PARTIAL'))`, `amount_paid NUMERIC(18,4) NOT NULL CHECK (amount_paid >= 0)`, `balance_due NUMERIC(18,4) NOT NULL CHECK (balance_due >= 0)`, `status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','CANCELLED'))`, `version INT NOT NULL DEFAULT 1`, `recorded_by UUID NOT NULL`, `created_at`, `updated_at`. Check: `amount_paid + balance_due = total_amount`. Unique: `(society_id, sale_ref)`, `(society_id, id)`. Indexes: `(society_id, farmer_id, sale_date DESC)`, `(society_id, sale_date DESC, status)`.

### 3.5 Farmer Ledger, Payments, Billing & Cashbook

15. **`farmer_ledger_entries`** *(Append-only source of truth — DB trigger forbids UPDATE/DELETE)*: `id UUID PK`, `society_id UUID NOT NULL`, `farmer_id UUID NOT NULL`, `effective_date DATE NOT NULL`, `entry_type TEXT NOT NULL CHECK (entry_type IN ('MILK_CREDIT','FEED_DEBIT','ADVANCE_DEBIT','DEDUCTION_DEBIT','PAYMENT_DEBIT','ADJUSTMENT','REVERSAL'))`, `signed_amount NUMERIC(18,4) NOT NULL CHECK (signed_amount <> 0)`, `source_module TEXT NOT NULL`, `source_id UUID NOT NULL`, `reverses_entry_id UUID NULL FK -> farmer_ledger_entries(id)`, `bill_period_id UUID NULL`, `notes TEXT NULL`, `created_by UUID NOT NULL`, `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`. Unique: `(society_id, id)`, `(society_id, source_module, source_id, entry_type)`. Indexes: `(society_id, farmer_id, effective_date, created_at)`, `(society_id, bill_period_id)`.
16. **`farmer_payments`**: `id UUID PK`, `society_id UUID NOT NULL`, `payment_ref TEXT NOT NULL`, `farmer_id UUID NOT NULL`, `payment_kind TEXT NOT NULL CHECK (payment_kind IN ('SETTLEMENT','ADVANCE','DEDUCTION'))`, `payment_date DATE NOT NULL`, `amount NUMERIC(18,4) NOT NULL CHECK (amount > 0)`, `outstanding_before NUMERIC(18,4) NOT NULL`, `outstanding_after NUMERIC(18,4) NOT NULL`, `payment_mode TEXT NOT NULL CHECK (payment_mode IN ('CASH','BANK_TRANSFER','UPI','ADJUSTMENT'))`, `external_ref TEXT NULL`, `is_cash_threshold_flagged BOOLEAN NOT NULL DEFAULT false`, `approval_record_json JSONB NULL`, `status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','CANCELLED'))`, `version INT NOT NULL DEFAULT 1`, `recorded_by UUID NOT NULL`, `created_at`, `updated_at`. Unique: `(society_id, payment_ref)`, `(society_id, id)`. Indexes: `(society_id, farmer_id, payment_date DESC)`, `(society_id, payment_date DESC, status)`.
17. **`bill_periods`**: `id UUID PK`, `society_id UUID NOT NULL`, `period_key TEXT NOT NULL`, `start_date DATE NOT NULL`, `end_date DATE NOT NULL`, `status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','CLOSED','PAID'))`, `closed_by UUID NULL`, `closed_at TIMESTAMPTZ NULL`, `reopen_reason TEXT NULL`, `version INT NOT NULL DEFAULT 1`, `created_at`, `updated_at`. Unique: `(society_id, period_key)`, `(society_id, id)`. Check: `start_date <= end_date`.
18. **`bills`**: `id UUID PK`, `society_id UUID NOT NULL`, `bill_period_id UUID NOT NULL`, `farmer_id UUID NOT NULL`, `bill_number TEXT NOT NULL`, `opening_balance NUMERIC(18,4) NOT NULL`, `milk_credits NUMERIC(18,4) NOT NULL`, `feed_debits NUMERIC(18,4) NOT NULL`, `advances_recovered NUMERIC(18,4) NOT NULL`, `other_deductions NUMERIC(18,4) NOT NULL`, `payments_made NUMERIC(18,4) NOT NULL`, `net_payable NUMERIC(18,4) NOT NULL`, `is_stale BOOLEAN NOT NULL DEFAULT false`, `status TEXT NOT NULL DEFAULT 'GENERATED' CHECK (status IN ('GENERATED','FINALIZED','PAID','STALE'))`, `generated_at`, `version INT NOT NULL DEFAULT 1`. Unique: `(society_id, bill_period_id, farmer_id)`, `(society_id, bill_number)`, `(society_id, id)`.
19. **`financial_transactions`**: `id UUID PK`, `society_id UUID NOT NULL`, `transaction_ref TEXT NOT NULL`, `tx_type TEXT NOT NULL CHECK (tx_type IN ('INCOME','EXPENSE'))`, `account_type TEXT NOT NULL CHECK (account_type IN ('CASH','BANK','UPI'))`, `category TEXT NOT NULL`, `transaction_date DATE NOT NULL`, `amount NUMERIC(18,4) NOT NULL CHECK (amount > 0)`, `source_module TEXT NULL`, `source_id UUID NULL`, `description TEXT NOT NULL`, `status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','CANCELLED'))`, `version INT NOT NULL DEFAULT 1`, `recorded_by UUID NOT NULL`, `created_at`, `updated_at`. Unique: `(society_id, transaction_ref)`, partial `(society_id, source_module, source_id) WHERE source_id IS NOT NULL`, `(society_id, id)`. Indexes: `(society_id, tx_type, transaction_date DESC)`, `(society_id, account_type, transaction_date DESC)`.

### 3.6 Revisions, Audit, Idempotency & In-DB Document Storage

20. **`entry_revisions`** *(Append-only — DB trigger forbids UPDATE/DELETE, D6)*: `id UUID PK`, `society_id UUID NOT NULL`, `entity_type TEXT NOT NULL`, `entity_id UUID NOT NULL`, `revision_number INT NOT NULL`, `action TEXT NOT NULL CHECK (action IN ('CORRECT','CANCEL','REOPEN','STATUS_CHANGE'))`, `before_json JSONB NOT NULL`, `after_json JSONB NOT NULL`, `reason TEXT NOT NULL CHECK (char_length(trim(reason)) >= 5)`, `actor_id UUID NOT NULL`, `actor_role TEXT NOT NULL`, `correlation_id UUID NOT NULL`, `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`. Unique: `(society_id, entity_type, entity_id, revision_number)`. Indexes: `(society_id, entity_type, entity_id, revision_number DESC)`, `(society_id, created_at DESC)`.
21. **`audit_logs`** *(Append-only — DB trigger forbids UPDATE/DELETE)*: `id UUID PK`, `society_id UUID NOT NULL`, `actor_id UUID NULL`, `actor_username TEXT NULL`, `actor_role TEXT NULL`, `module TEXT NOT NULL`, `action TEXT NOT NULL`, `outcome TEXT NOT NULL CHECK (outcome IN ('SUCCESS','DENIED','FAILED'))`, `resource_id TEXT NULL`, `metadata_json JSONB NOT NULL DEFAULT '{}'`, `correlation_id UUID NOT NULL`, `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`. Indexes: `(society_id, created_at DESC)`, `(society_id, actor_id, created_at DESC)`, `(society_id, module, action, created_at DESC)`.
22. **`idempotency_keys`**: `id UUID PK`, `society_id UUID NOT NULL`, `scope TEXT NOT NULL`, `idem_key TEXT NOT NULL`, `payload_hash CHAR(64) NOT NULL`, `result_status INT NOT NULL`, `result_ref_id UUID NULL`, `result_json JSONB NOT NULL`, `expires_at TIMESTAMPTZ NOT NULL`, `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`. Unique: `(society_id, scope, idem_key)`. Index: `(expires_at)`.
23. **`documents`**: `id UUID PK`, `society_id UUID NOT NULL`, `entity_type TEXT NOT NULL CHECK (entity_type IN ('SOCIETY','FARMER','RATE_CHART','MILK_COLLECTION','FEED_PURCHASE','FARMER_PAYMENT','BILL_PERIOD','AUDIT_EXPORT'))`, `entity_id UUID NOT NULL`, `document_kind TEXT NOT NULL`, `original_filename TEXT NOT NULL`, `mime_type TEXT NOT NULL CHECK (mime_type IN ('application/pdf','image/jpeg','image/png','image/webp','text/csv'))`, `byte_size INT NOT NULL CHECK (byte_size > 0 AND byte_size <= 5242880)`, `sha256_hash CHAR(64) NOT NULL`, `uploaded_by UUID NOT NULL`, `retention_until DATE NULL`, `is_deleted BOOLEAN NOT NULL DEFAULT false`, `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`. Unique: `(society_id, id)`. Indexes: `(society_id, entity_type, entity_id, is_deleted)`, `(society_id, created_at DESC)`.
24. **`document_blobs`** *(Separated 1:1 binary payload table — NEVER joined in list queries)*: `document_id UUID PK`, `society_id UUID NOT NULL`, `content BYTEA NOT NULL` (`SET STORAGE EXTENDED`), `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`. FK: `(society_id, document_id) -> documents(society_id, id) ON DELETE CASCADE`.

---

## 4. Transactions, Concurrency & Append-Only Guarantees

| Operation | Writes & Locks inside `prisma.$transaction` |
|---|---|
| **Milk Entry** | Insert `idempotency_keys` → lookup active `rate_charts` for `collection_date` → insert `milk_collections` (`rate_snapshot_json`) → insert `farmer_ledger_entries` (`MILK_CREDIT`) → insert `audit_logs`. |
| **Milk Correction / Cancel** | Lock `milk_collections` (`status='ACTIVE' AND version=$v`) → check `bill_periods` state → insert `entry_revisions` → update `milk_collections` (`version+1`) → insert reversal + optional replacement `farmer_ledger_entries` → mark OPEN `bills` `is_stale=true` → insert `audit_logs`. |
| **Feed Sale** | Insert `idempotency_keys` → `SELECT ... FROM inventory_items ... FOR UPDATE` → check `current_stock >= qty` → update `inventory_items` → insert `stock_movements` → insert `feed_sales` → optional `farmer_ledger_entries` (`FEED_DEBIT`) & `financial_transactions` → insert `audit_logs`. |
| **Farmer Payment** | Insert `idempotency_keys` → `SELECT id FROM farmers ... FOR UPDATE` (serializes concurrent payments per farmer, fixing `DEF-02`) → `SUM(signed_amount)` from `farmer_ledger_entries` → enforce `amount <= net_payable` → insert `farmer_payments` → insert `farmer_ledger_entries` → insert `financial_transactions` → insert `audit_logs`. |
| **Payment Cancel** | Lock `farmer_payments` (`status='ACTIVE' AND version=$v`) → insert `entry_revisions` → update `farmer_payments` (`status='CANCELLED'`, `version+1`) → insert reversal `farmer_ledger_entries` (unique `(society_id, source_module, source_id, entry_type)` prevents `DEF-03`) → update/reverse `financial_transactions` → insert `audit_logs`. |
| **File Upload** | Lock `societies` row (`FOR UPDATE`) → `SUM(byte_size)` active `documents` → verify `used + byte_size <= storage_quota_bytes` → insert `documents` → insert `document_blobs` → insert `audit_logs`. |

Database-level `BEFORE UPDATE OR DELETE` trigger `prevent_append_only_mutation()` protects `farmer_ledger_entries`, `entry_revisions`, `stock_movements`, and `audit_logs`.

---

## 5. Tenant Isolation (`society_id`) & Retention

1. `society_id` resolved strictly from verified server `sessions` row; never read from request params/body.
2. Tenant-scoped Prisma client extension injects `society_id` on every query/mutation (unscoped `prisma` banned outside auth bootstrap by ESLint).
3. Physical composite `(society_id, id)` FKs and leading `society_id` indexes.
4. Optional defense-in-depth PostgreSQL RLS (`SET LOCAL app.current_society_id`).
5. Retention (`DR-28` OPEN): `audit_logs` ≥ 1 year (DPDP Rule 6); financial/ledger/revision rows retained per statutory law; expired `sessions` & `idempotency_keys` (> 30 days) purged by daily maintenance.

---

## 6. Concern B — PostgreSQL Capacity Model & Provisional File Quotas (`DR-31`)

> [!IMPORTANT]
> **All capacity numbers below are CONSERVATIVE ENGINEERING ESTIMATES — NOT measured production telemetry.** Before production approval, measurements must be captured during the `R5-M1` pilot/soak test.

### 6.1 Single-DB File Storage Mechanism Trade-Offs

| Mechanism | Pros | Cons | Verdict |
|---|---|---|---|
| **Inline `BYTEA` on business tables** | Single row insert | Bloats `milk_collections`/`farmers` heap/toast access patterns and slows backups | Rejected |
| **Separated `document_blobs` (`BYTEA` + TOAST `STORAGE EXTENDED`)** | Native Prisma `Bytes`; ACID `ON DELETE CASCADE` with `documents`; full `society_id` FK & RLS support; TOAST stores >2 KiB out-of-line so ERP & metadata queries stay fast | Node buffers up to max file cap (2–5 MiB) in memory during upload/download | **SELECTED** |
| **`pg_largeobject` (`lo_*`)** | Streaming chunks via `lo_read`/`lo_write` | Unsupported natively by Prisma; global `pg_largeobject` system catalog breaks `society_id` composite FKs & RLS; requires `vacuumlo` to avoid orphan blobs | Rejected |

### 6.2 Bottom-Up 1-Society Storage Model (Conservative Workload Assumptions)

Assumptions for **1 Maharashtra society** at **400 milk collections/day** (`146,000/yr`), ~150 active farmers, ~20 feed sales/day (`7,300/yr`), ~300 payments/mo (`3,600/yr`):

| Storage Component | Year 1 (Est.) | Year 3 (Est.) | Year 5 (Est.) | Basis / Conservative Assumption |
|---|---:|---:|---:|---|
| `milk_collections` (heap ~750 B incl. `rate_snapshot_json` + 4 indexes) | ~170 MB | ~510 MB | ~850 MB | 146,000 rows/yr; ~1.15 KB/row total |
| `farmer_ledger_entries` (~160k rows/yr + 3 indexes) | ~40 MB | ~120 MB | ~200 MB | ~250 B/row incl. unique & range indexes |
| `entry_revisions` + `audit_logs` (~255k rows/yr + indexes) | ~115 MB | ~345 MB | ~575 MB | ~450 B/row incl. JSONB & 3 indexes |
| Other relational tables (`feed_sales`, `stock_movements`, `payments`, `bills`, `farmers`, `rate_charts`, `sessions`, `idempotency_keys`) | ~35 MB | ~105 MB | ~175 MB | ~20k–30k active rows/yr (expired tokens pruned) |
| **Relational + Index Subtotal** | **~360 MB** | **~1,080 MB** | **~1,800 MB** | Linear growth |
| **PostgreSQL MVCC & B-tree Index Bloat (30% conservative)** | **+108 MB** | **+324 MB** | **+540 MB** | Routine `VACUUM` headroom & index page fillfactor |
| **Relational + Bloat Total** | **~468 MB** | **~1.37 GiB** | **~2.29 GiB** | — |
| **WAL (`max_wal_size`) + Temp Sort/Hash (`pgsql_tmp`) + `REINDEX` Reserve** | **512 MiB** (min constrained) / **1.5 GiB** (local host) | **512 MiB / 1.5 GiB** | **512 MiB / 1.5 GiB** | Always reserved; never filled by user data |

### 6.3 Why a 1 GiB File Quota Inside a 2 GiB Total DB Limit Is Unsafe

- Inside a **2,048 MiB (2 GiB)** total database ceiling (e.g., constrained dev/staging free tier):
  - Mandatory **WAL + temp sort + `REINDEX`/vacuum reserve**: **512 MiB** (leaving **1,536 MiB** usable for tables + blobs).
  - By **Year 2–3**, relational tables + 30% MVCC bloat consume **~936–1,404 MiB**, leaving only **132–600 MiB** for files.
  - Therefore, a **1 GiB (1,024 MiB) file quota inside a 2 GiB database overflows Year 2**, breaks `VACUUM FULL`/`REINDEX`, and rejects shift writes.

### 6.4 TOAST Overhead & Zero-Compression Rule

- Uploaded JPEG, WebP, PNG, and compressed PDF files are already entropy-compressed. **This design assumes 0% compression savings from TOAST LZ4/pglz.**
- PostgreSQL TOAST chunks values > ~2 KiB into `pg_toast` rows + `pg_toast_<oid>_index`, adding **+5% to +8% storage overhead** on raw binary size (plus MVCC overhead if deleted/replaced).

### 6.5 Derived Provisional Quotas (`DR-31` — Pending Pilot Telemetry)

| Deployment Envelope | Total DB Budget | Reserved (WAL/Temp/Safety) | Relational + Bloat Headroom | **Derived Provisional File Quota (Raw Bytes)** | With ~8% TOAST |
|---|---:|---:|---:|---:|---:|
| **Constrained 2 GiB Test/Staging DB** | 2,048 MiB | 512 MiB | 1,260 MiB | **≤ 256 MiB** | ~276 MiB |
| **Recommended ₹0 Local Host (≥ 50 GiB free SSD/HDD)** | ≥ 20 GiB DB budget (5-yr footprint ~5.0 GiB) | 1.5 GiB | 2.3 GiB (5 yr) | **≤ 1,024 MiB (1 GiB)** | ~1.10 GiB |

- **Per-file caps:** **2 MiB** default (farmer KYC, invoices, rate photos — browser canvas pre-compresses photos to WebP/JPEG ≤ 1600 px); **5 MiB** hard ceiling (`CHECK (byte_size <= 5242880)`) for multi-page statutory PDFs.
- **On-demand streaming:** Routine receipts, slips, and CSV/PDF reports stream dynamically and are **never** stored in `document_blobs`.
- **Upload security:** Magic-byte inspection, allowlist `pdf/jpg/png/webp/csv` ONLY (**ban SVG/HTML/executables/ZIP**), image re-encoding stripping EXIF/polyglots, `Content-Disposition: attachment` + `X-Content-Type-Options: nosniff` + `sandbox` CSP, restricted to `SECRETARY`.
- **Required Pilot Measurements Before Production Sign-Off:** (1) avg uploaded file byte size & monthly upload count, (2) actual `pg_total_relation_size()` per 10,000 collections, (3) observed `pg_toast` overhead & bloat %, (4) actual `pg_dump` archive size & run duration.

---

## 7. Concern E — Daily Encrypted Backup & Monthly Restore Strategy (₹0, Zero External Object Store)

Backup files are **flat encrypted OS archive files** stored on already-owned hardware and removable media — **not** a second application database or cloud object-storage bucket.

### 7.1 Daily Automated Encrypted Backup Design

1. **Tooling & Format:** Daily automated script (Windows Task Scheduler / Linux `systemd` timer, triggered after evening milk collection + cleanup) runs:
   - `pg_dump --format=custom --compress=6 --no-owner --no-privileges --dbname="$DATABASE_URL"` piped directly into **`age` (`-r` public key or `-p`) or `gpg --symmetric --cipher-algo AES256`** → writes `dairymitra_YYYY-MM-DD.dump.age` + `.sha256` checksum. **Plaintext `.dump` files never touch disk.**
2. **Backup Archive Size & Destination Capacity:**
   - Assuming **0% compression on `document_blobs`** and **~40% compression on relational data**: Year 1 single backup ≈ **0.5–0.7 GiB**; Year 5 ≈ **~2.5 GiB**.
   - **GFS Rotation (14 active archives):** 7 daily + 4 weekly + 3 monthly = **~7–10 GiB (Year 1)** growing to **~35 GiB (Year 5)**.
   - **Hardware Prerequisite (`G-C-HW`):** Primary host must have **≥ 50 GiB free SSD/HDD** (live PG ~5 GiB + local backup ring ~35 GiB + ~5 GiB temporary restore space), plus an **already-owned ≥ 64 GiB removable USB drive / external HDD** (or second owner PC) holding off-device copies.
3. **Encryption Key Protection:**
   - Encryption passphrase/key is stored **separately from backup media**: never in `.env`, never in PostgreSQL, never in Git, and never on the same USB stick as backups. Stored in owner's password vault + sealed paper copy held by the society secretary (`DR-08`).
4. **Integrity Verification (Mandatory on Every Run):**
   - Script never marks success on `pg_dump` exit code `0` alone. Every daily run must: (a) assert file size > 0, (b) verify `sha256sum -c`, and (c) pipe decrypt in memory into `pg_restore --list > /dev/null` to confirm archive header & TOC readability.
5. **Failure Alerts:**
   - Backup script writes `backup_status.json` (`lastAttemptAt`, `lastSuccessAt`, `archiveBytes`, `integrityOk`, `freeDiskPercent`, `usbSyncAt`). Fastify reads it for the **Secretary Dashboard (`S02`)**: if `lastSuccessAt > 26h`, `integrityOk=false`, `usbSyncAt > 7 days`, or `freeDiskPercent < 20%`, UI displays a persistent red warning banner on login.

### 7.2 Monthly Restore Drill & Single-DB Distinction

- **Single Production DB vs Ephemeral Restore-Test Target:** DairyMitra operates **exactly ONE persistent PostgreSQL production database**. A monthly restore drill launches a **temporary, isolated ephemeral PostgreSQL target** (e.g., temporary `initdb` cluster on localhost port `5439` in a scratch directory or owner's existing dev PC), restores the latest encrypted USB archive via `age -d | pg_restore`, executes automated parity assertions:
  1. Row counts match recorded pre-backup manifest (`farmers`, `milk_collections`, `farmer_ledger_entries`, `documents`).
  2. Ledger checksum `SUM(signed_amount)` equals expected balance total to the paisa.
  3. Spot-check `sha256_hash` parity on restored `document_blobs`.
  4. Verify append-only triggers reject `UPDATE`/`DELETE` on restored DB.
  5. **Immediately stop and delete** the temporary restore cluster (`rm -rf` / `Remove-Item`) and log the drill result in the operations logbook.
- **Equipment Constraint Limitation:** If the society's single host PC has < 10 GiB free headroom or insufficient RAM while serving shifts, run the restore drill off-shift or on the owner's existing development PC using the USB archive. **If no restore drill can be executed on existing equipment, recoverability is UNVERIFIED and Gate `G-C` blocks real-data go-live.**

### 7.3 Recovery Objectives & Primary Hardware Failure Runbook

- **RPO:** **≤ 24 hours** with daily post-evening-shift backup (optional post-morning + post-evening run reduces RPO to **≤ 12 hours**).
- **RTO:** **1–4 hours** on same repaired OS/disk; **24–48 hours** if primary PC motherboard/SSD fails and requires restoring onto replacement/owner hardware from the offline USB copy.
- **Hardware Failure Procedure:** (1) Boot replacement/owner PC with matching PostgreSQL major version + Node LTS + Caddy; (2) insert latest offline USB drive & verify `.sha256`; (3) decrypt using offline key & run `pg_restore` into fresh single DB; (4) verify ledger sum & last shift entries; (5) re-issue Caddy `tls internal` LAN cert if IP changed and resume counter entry.
