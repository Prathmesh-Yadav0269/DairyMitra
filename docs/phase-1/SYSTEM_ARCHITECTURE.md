# DairyMitra — System Architecture (Phase 1 Planning)

- Owner and sole author: Prathmesh · Status: **PROPOSED — not approved.** Labels as in [PRODUCT_REQUIREMENTS §0](PRODUCT_REQUIREMENTS.md#0-evidence-labels-used-across-the-pack).
- Evidence: static reading of `main`, P0-06 (technical), P0-08 (hosting), P0-05 §11.3 (controls). Nothing was executed.

## 1. Principles

1. Preserve Python 3.11 + Streamlit + MongoDB; change how they are used, not which are used.
2. History is append-only. Corrections add records; they never overwrite or delete.
3. Balances derive from an append-only ledger, not from mutable statuses.
4. Money is exact (Decimal128). Rates are looked up by date and snapshotted.
5. Authorization lives in services. UI never talks to repositories.

## 2. Layers and module boundaries

| Layer | Responsibility | Status |
|---|---|---|
| UI `app.py`, `src/ui/pages` | Render, collect input, call services only; holds opaque session token | EXISTING |
| Services `src/services` | Auth, RBAC, validation, orchestration, audit, transaction boundary | EXISTING |
| Domain `src/domain` (new) | Pure functions: `money`, `rate_engine`, `ledger_rules`, `period_rules`; no I/O | PROPOSED |
| Repositories `src/db/repositories` | Only place with MongoDB calls; inject `society_id`; accept session | EXISTING (extend) |
| Security `src/security` | Roles, permissions, password | EXISTING (extend, DR-22) |
| Intelligence (analytics, forecasting, AI, registry, simulations) | Read-only on finance data | EXISTING, frozen until R4 |

Rules: services call domain functions for money and rate maths; repositories never compute money; one service method = one use case = one transaction boundary.

## 3. Data flow (milk entry example, PROPOSED)

```mermaid
sequenceDiagram
  participant U as Operator UI
  participant S as MilkCollectionService
  participant D as Domain rate_engine
  participant R as Repos (in one transaction)
  U->>S: submit(entry, idempotency_key)
  S->>S: authn, active user, permission, assignment, validation
  S->>R: idempotency lookup (replay returns original result)
  S->>D: price(chart for collection_date, inputs)
  S->>R: insert collection + rate_snapshot + ledger credit + audit
  S-->>U: result (saved, amount)
```

Correction/cancel (secretary): load entry with `version` → check period state → in one transaction: append `entry_revisions`, mark entry (`CANCELLED` or new `revision`), append **reversal** ledger entry (+ replacement entry if corrected), mark affected open bills `STALE` → recalc → audit.

## 4. Tenant isolation (PROPOSED; DR-01, DR-09)

Single society per deployment for R1–R3, but **every document carries `society_id`**, every index leads with it, and base repository adds it from `ActorContext` (never from UI input). Rationale: P0-06 §2.1 shows retrofit cost grows per module; full multi-tenant operation is deferred. Alternatives (database-per-society, no `society_id`) in DR-09. Cross-society access test is a release gate even with one society.

## 5. MongoDB collections (PROPOSED additions in bold; EXISTING otherwise)

| Collection | Purpose | Key indexes (all lead with `society_id`) |
|---|---|---|
| `societies` **new** | Society profile, settings, period config | unique `code` |
| `users`, `sessions` | Accounts, sessions (TTL) | unique `username`; TTL `expires_at` |
| `assignments` **new** | Operator ↔ entry types/session/point | `(operator_id, active)` |
| `farmers` | Member register | unique `member_code` |
| `rate_charts` (replaces `milk_rate_configs`) | Versioned, effective-dated | `(milk_type, effective_from)`; no-overlap check in service |
| `milk_collections` | Entries with `rate_snapshot`, `status`, `version`, `idempotency_key` | unique `idempotency_key`; `(farmer_id, collection_date)`; `(collection_date, session)` |
| `milk_sales` | Society milk sales | `(sale_date)` |
| `inventory_items`, `stock_movements`, `suppliers`, `feed_purchases`, `feed_sales` | Feed stock and sales | unique refs (EXISTING), plus `idempotency_key` |
| `farmer_payments` | Payments, advances | unique ref, `idempotency_key` |
| `ledger_entries` **new** | Append-only farmer account lines: type, amount, `effective_date`, `source_ref`, `reverses` | `(farmer_id, effective_date)`; unique `(source_ref, kind)` |
| `entry_revisions` **new** | D6 record: collection, entity_id, revision, original, updated, actor, role, at, reason, correlation_id | `(entity, entity_id, revision)` unique |
| `bill_periods`, `bills` **new** | Period state OPEN/CLOSED/PAID, generated statements | unique `(period_key)`; `(farmer_id, period_key)` |
| `financial_transactions` | Society cash/bank book | unique ref |
| `audit_logs` | Security/admin event log | `(at)`, `(actor)` |
| `idempotency_keys` **new** | Key → result digest, TTL 7 days | unique `(scope, key)` |
| `ml_*` | Forecast models and runs | EXISTING |

Validation: MongoDB `$jsonSchema` validators per collection: money fields `bsonType: decimal`, required fields, enum statuses, `reason` min length on revisions. Restricted DB role: application user has insert/find only on `entry_revisions`, `ledger_entries`, `audit_logs` (no update/delete). This enforcement is PROPOSED (DR-07 confirms it can be applied on the chosen host).

## 6. Consistency, concurrency, idempotency (PROPOSED)

- **Transactions:** run MongoDB as a replica set (a single-node replica set suffices) and wrap each use case in `with_transaction`. Multi-document ACID on replica sets is documented (P0-S7). Atlas Free runs 8.0 and has no verified production backups (P0-S6); local 8.2.3 differs, so tests must run on the same version as production. Fallback if replica sets are impossible: DR-11 option B (single-document design plus compensating entries) with explicit risk acceptance.
- **Idempotency:** client generates a UUID per form render; consumed on first submit; replay returns the first result; unique index enforces it. Submit button disabled after click as a UX aid only.
- **Optimistic concurrency:** `version` integer on mutable docs; correction requires the version the secretary saw; mismatch → "changed by someone else, reload".
- **Atomic guards:** payment cap check and insert inside one transaction with balance read on the ledger; stock decrement uses conditional `$inc` (`qty >= n`).
- **Cancellation idempotent:** conditional update `status: ACTIVE → CANCELLED`; zero modified → reject, no second reversal; unique `(source_ref, kind='REVERSAL')`.
- **Errors:** typed exceptions (EXISTING `src/core/exceptions.py`) mapped to translated messages; unexpected errors logged with correlation id and shown generically.

## 7. Security design

| Area | Design | Status |
|---|---|---|
| Authentication | bcrypt (rounds config), lockout, HMAC-hashed session token, TTL | EXISTING (unverified) |
| Sessions | Revoke on password/role/status change; idle timeout; one token per login | PROPOSED |
| Authorization | Default deny; permission per service method; operator limited by `assignments`; society scope from actor | EXISTING base + PROPOSED |
| Validation | Central validators (EXISTING); reject `$`/`.` keys; length and range limits | EXISTING/PROPOSED |
| Secrets | Env or Streamlit secrets; none in git; `.env` ignored (EXISTING); secret-scan in CI | PROPOSED |
| Transport | TLS to DB and app beyond localhost | PROPOSED |
| Audit | Append-only, redacted; export to external storage periodically | EXISTING + PROPOSED |
| Backup/restore | Scheduled `mongodump` or Atlas snapshot to separate storage; monthly restore drill on a copy; not inside project folder | PROPOSED; target DR-07 |
| Privacy | Society likely fiduciary and DairyMitra processor (P0-05 §2.3, **needs professional confirmation**, DR-12); DPDP main duties from about 13 May 2027 (P0-SUM); breach-report ≤ 72 h (Rule 7, verified P0-S19) | OPEN |
| Dependencies | Lockfile with hashes, Dependabot/pip-audit | PROPOSED |

## 8. Migration approach (PROPOSED)

Existing data, if any real data exists, is **unknown (ASSUMPTION: none in production)**. Plan: (1) backup and restore-verify; (2) migration scripts under `src/migrations/` numbered, idempotent, with `--dry-run`; (3) add `society_id`, convert floats to Decimal128 via `Decimal(str(x))`, backfill `rate_snapshot` from current rule flagged `BACKFILLED`, create opening `ledger_entries` from existing records; (4) reconciliation report old vs new balance per farmer must match to the paisa or be listed; (5) `schema_version` on docs; (6) rollback = restore backup. No migration runs without owner approval of PR.

## 9. Known defect register

User supplied "known audit defects"; **the audit reports themselves are not present in `main` or in the two remote branches** (DR-27). Entries below are therefore *reported* (by owner prompt) and *statically observed* by this planning work. **None are reproduced at runtime, and none are tested on the target Windows environment.** R1-M1 reproduces each before fixing.

| ID | Defect | Evidence (as of `main`) | Verification | Fix design | Req |
|---|---|---|---|---|---|
| DEF-01 | Duplicate submissions | Unique refs exist on some collections (P0-06 T9); no idempotency token; Streamlit reruns (P0-06 §3) | Reported; partly static | Idempotency keys §6 | FR-MILK-02 |
| DEF-02 | Concurrent payments | `farmer_payment_service.py` computes balance then inserts (lines ~231→258), no transaction | Static; not reproduced | Transaction + ledger balance read | FR-PAY-01, NFR-REL-04 |
| DEF-03 | Repeated cancellations | Status guard read-then-update (`farmer_payment_service.py` ~368→376); other services not traced | Static partial | Conditional update, unique reversal | FR-PAY-03 |
| DEF-04 | Incorrect historical balances | Balance has no as-of date, uses current statuses; rate lookup has no date (P0-06 T7, T8) | Static | Ledger with `effective_date`; rate by date | FR-ACC-01, FR-RATE-01 |
| DEF-05 | Truncated queries | Balance sums use `limit=5000` and `limit=20000` (`farmer_payment_service.py` 78–158); repo defaults 100–1000 | Static; confirmed in code, impact not reproduced | Aggregation pipeline or ledger sum, no hidden limits | FR-ACC-02, NFR-REL-03 |
| DEF-06 | Missing financial records | Payment create followed by compensating `CANCELLED` update (~line 281) suggests non-atomic multi-step writes; other flows not traced | Reported; unverified | Transactions; ledger entry per money event | NFR-REL-02 |
| DEF-07 | Float money persistence | `float(clean_base)` etc. (P0-06 T5 and addendum) | **Verified static** (amounts partly ASSUMPTION) | Decimal128 + migration | NFR-REL-01 |
| DEF-08 | Rate effective dates | Lookup takes no date (P0-06 T7) | **Verified static** | FR-RATE-01/02 | FR-RATE-01 |
| DEF-09 | Dependency reproducibility | `requirements.txt` pins top-level only, no lockfile or hashes, no pinned Python file; heavy ML stack | Static | Lockfile, `.python-version`, split ML extras | NFR-OPS-01 |
| DEF-10 | Tests prove little about DB behaviour | Tests use in-memory fake (P0-06 T11) | Static | Real-MongoDB integration suite | NFR-TST-01 |

## 10. Deployment feasibility (summary; detail P0-08)

- **Streamlit Community Cloud:** sleeps after 12 h without traffic (P0-S2); one private app (P0-S3). Suitable for demos only. Real farmer data requires the DR-12 position first.
- **Atlas Free:** 512 MB, no production backups (private preview only), no private endpoints, auto-pause after 30 days idle (P0-S6/S8). Prototype only.
- **Production** needs a paid or self-managed MongoDB replica set with backups. Host, cost and support owner are OPEN (DR-07). No permanent free production hosting is promised.
- Local Windows PC at the society is an option with its own risks (power, disk, no off-site backup); not evaluated in Phase 0.
