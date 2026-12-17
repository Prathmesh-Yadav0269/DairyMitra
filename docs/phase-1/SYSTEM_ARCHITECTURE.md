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
  S->>D: price(chart for collection_date, inputs) using Decimal only
  S->>R: BEGIN transaction: insert idempotency_keys row, collection + rate_snapshot, ledger credit, audit; COMMIT
  Note over S,R: duplicate key violation means replay, so return the stored result
  S-->>U: result (saved, amount); UI then rotates the form key
```

Correction/cancel (secretary): load entry with `version` → check period state → in one transaction: append `entry_revisions`, mark entry (`CANCELLED` or new `revision`), append **reversal** ledger entry (+ replacement entry if corrected), mark affected open bills `STALE` → recalc → audit.

## 4. Tenant isolation (DECIDED: DR-01, DR-09; **not implemented**: code has no `society_id`, P0-06 T3)

**Owner decision (DR-01, DR-09):** one society initially, tenant-ready architecture using `society_id`, with a shared database and strict tenant isolation through authorization, repository queries and indexes. Every document carries `society_id` so a later shared deployment needs no schema retrofit (P0-06 §2.1).

Isolation is enforced at four points and nowhere else (to keep complexity low):

| Point | Rule |
|---|---|
| Session and `ActorContext` | `society_id` is stored on the server-side session record at login. It is never read from UI input, query strings or form fields. |
| Service authorization | Every service method loads entities through repositories scoped to `ActorContext.society_id`; an entity from another society is reported as not found. |
| Repository queries | The base repository adds `society_id` to every `find`, `update`, `delete`-type and aggregation (`$match` first). Raw collection handles are not exposed outside repositories (grep/CI check). |
| Indexes | Every business index leads with `society_id`; business uniqueness includes it (for example unique `(society_id, member_code)`). Exception: `users.username` is unique platform-wide. Audit, revision, ledger and idempotency documents also carry `society_id`. |

Test gate (all modes): a cross-society read/write/aggregate test must fail closed. A platform-level cross-society administrator role is out of scope.

## 5. MongoDB collections (PROPOSED additions in bold; EXISTING otherwise)

| Collection | Purpose | Key indexes (shown without the leading `society_id` for brevity; see §4 rules) |
|---|---|---|
| `societies` **new** | Society profile, settings, period config | unique `code` |
| `users`, `sessions` | Accounts, sessions (TTL) | unique `username`; TTL `expires_at` |
| `assignments` **new** | Operator ↔ entry types/session/point | `(operator_id, active)` |
| `farmers` | Member register | unique `(society_id, member_code)` |
| `rate_charts` (replaces `milk_rate_configs`) | Versioned, effective-dated | `(milk_type, effective_from)`; no-overlap check in service |
| `milk_collections` | Entries with `rate_snapshot`, `status`, `version` | `(farmer_id, collection_date)`; `(collection_date, session)` |
| `milk_sales` | Society milk sales | `(sale_date)` |
| `inventory_items`, `stock_movements`, `suppliers`, `feed_purchases`, `feed_sales` | Feed stock and sales | unique refs (EXISTING; business references, not request dedupe) |
| `farmer_payments` | Payments, advances | unique ref (EXISTING) |
| `ledger_entries` **new** | Append-only farmer account lines: type, amount, `effective_date`, `source_ref`, `reverses` | `(farmer_id, effective_date)`; unique `(source_ref, kind)` (structural invariant: one reversal per source; not request dedupe) |
| `entry_revisions` **new** | D6 record: collection, entity_id, revision, original, updated, actor, role, at, reason, correlation_id | `(entity, entity_id, revision)` unique |
| `bill_periods`, `bills` **new** | Period state OPEN/CLOSED/PAID, generated statements | unique `(period_key)`; `(farmer_id, period_key)` |
| `financial_transactions` | Society cash/bank book | unique ref |
| `audit_logs` | Security/admin event log | `(at)`, `(actor)` |
| `idempotency_keys` **new** | The single idempotency mechanism (§6): `scope`, `key`, `payload_hash`, `result_ref`, `created_at`; TTL 30 days | unique `(society_id, scope, key)` |
| `ml_*` | Forecast models and runs | EXISTING |

Validation: MongoDB `$jsonSchema` validators per collection: money fields (amounts, rates, quantities, FAT/SNF) `bsonType: decimal` (Decimal128), required fields, enum statuses, `reason` min length on revisions. Restricted DB role: application user has insert/find only on `entry_revisions`, `ledger_entries`, `audit_logs` (no update/delete). This enforcement is PROPOSED (DR-07 confirms it can be applied on the chosen host).

## 6. Consistency, money, transactions, idempotency (PROPOSED; none of this is implemented or tested)

### 6.1 Money and rounding (DR-10 DECIDED; rounding policy DR-03 OPEN)

- **Persistence:** every monetary value, rate, quantity, FAT and SNF is stored as MongoDB **Decimal128** (documented, P0-S9). `$jsonSchema` rejects doubles in those fields.
- **Calculation:** Python `decimal.Decimal` with an explicit context in `src/domain/money.py`. Convert at the boundary only: `Decimal(str(user_input))` (never from a float) in; `Decimal128(Decimal)` to the database; `Decimal` back out. No `float()` on money in services, repositories or reports. Existing `float(...)` persistence is DEF-07.
- **Aggregation and reports:** sum in MongoDB aggregation on Decimal128 or in Python `Decimal`; confirm decimal `$sum` behaviour on MongoDB 8.2.3 in R1-M1. Display formatting happens last. Exports write decimal strings, not floats.
- **Not money:** analytics/forecasting may use numpy/pandas floats for *estimates*. Their output is advisory and never written into ledger, bill or payment fields.
- **Rounding & precision:** an explicit `rounding_policy` object (rounding points: rate, entry amount, day, bill; mode; scale) must distinguish **internal precision**, **calculation precision**, **persisted precision** (`Decimal128`), and **displayed rounding**. The existing code uses `ROUND_HALF_UP` to 2 places (P0-06 T6), which is **not** assumed to be the approved commercial rule. Actual commercial rounding values require society confirmation (**G-B**, DR-03) before R2/R3 billing and payment calculations are enabled; R1 uses labelled synthetic fixtures. One policy object is read by services, persistence and reports so all three agree.

### 6.2 Transactions (DR-11 DECIDED; **not implemented or tested**)

- **Requirement (DR-11):** MongoDB replica set supporting multi-document ACID transactions (P0-S7). A standalone `mongod` does not support them (widely documented; confirm in R1-M1, ASSUMPTION). Local development therefore needs a **single-node replica set** (start `mongod` with `--replSet` and run `rs.initiate()` once). Existing README setup (`Start-Service MongoDB`, plain `mongodb://localhost:27017`) is a standalone setup and would need a documented change. Version note: local 8.2.3 differs from Atlas Free 8.0 (P0-S6); integration tests run on the production major version.
- **Operations that need one atomic transaction** (all in one `with_transaction`):

| Operation | Writes in the transaction |
|---|---|
| Milk entry | idempotency key, collection with rate snapshot, ledger credit, audit |
| Milk correction / cancellation | revision, entry update, ledger reversal and replacement, bill-stale marks, audit |
| Feed sale (cash/credit) | idempotency key, sale, stock movement and stock decrement, ledger debit (credit sales), audit |
| Feed sale correction / cancellation | revision, sale update, stock reversal, ledger reversal, audit |
| Feed purchase and stock adjustment | purchase/adjustment, stock movement and quantity, finance transaction, audit |
| Payment, advance, deduction | idempotency key, balance check from ledger, payment, ledger debit, finance transaction, audit |
| Payment correction / cancellation | revision, payment update, ledger reversal, finance reversal, audit |
| Period close / reopen | period state, bill generation, audit |
| Role change / deactivation | user update, session revocation, audit |

- **Transactions do not replace** the other controls. Idempotency still prevents the same logical submission being applied twice across retries and reruns. Conditional updates (`status: ACTIVE → CANCELLED`, `qty >= n`, `version == v`) still prevent lost updates and double effects. Revision and audit records are still required by D6; a transaction only makes them commit together with the change.
- **Rules inside a transaction:** callbacks may be retried by the driver, so they must have no external side effects (no file or network I/O) and must be safe to re-run.
- If a replica set is not available in an environment, any deviation from DR-11 requires explicit owner approval.

### 6.3 Idempotency (single mechanism)

**Authoritative design:** one collection, `idempotency_keys`, unique on `(society_id, scope, key)`, written **inside the same transaction as the business write**. There are no per-document unique `idempotency_key` indexes. Existing unique business references (for example `uq_feed_sales_ref`) remain as business identifiers and are not the dedupe mechanism.

Service contract: `submit(payload, idempotency_key)` where `scope` names the operation (for example `milk_entry`).
1. Validate; compute `payload_hash`.
2. In the transaction insert the key row, perform the business writes, set `result_ref`.
3. Duplicate-key error on the key means the submission already committed: read the row. Same `payload_hash` → return the original result (replay). Different hash → reject as key conflict and show the original entry.
4. Because the key row commits atomically with the business write, a key exists if and only if the write committed. Failed validations and rolled-back attempts leave no key, so the same key can be retried safely.

**Streamlit reruns (UI contract):**
- Each logical form owns a key in `st.session_state` (for example `idem:milk_entry`). It is created once, when absent, and survives every rerun.
- The key is **retained** on validation errors, exceptions, timeouts and ambiguous failures, so a retry is protected.
- The key is **rotated only** (a) after the service returns success or a replay of a completed submission, or (b) on an explicit Cancel/Reset action that the UI handles. Rotation happens at that point, not at render time.
- The submit button is disabled while a submission is in flight (convenience only; the server-side key is what protects).
- Residual risk: `st.session_state` is lost on browser refresh or a new tab, which creates a new key. Mitigation is a non-authoritative **soft warning** on a probable duplicate (same farmer, date, session, quantity within a short window). It does not replace the key mechanism.
- Cancellation idempotency is separate: conditional status update plus the unique `(source_ref, kind)` reversal index.

### 6.4 Other consistency controls

- **Optimistic concurrency:** `version` on mutable documents; corrections must present the version seen; mismatch shows "changed, reload".
- **Atomic guards:** payment cap check reads the ledger inside the transaction; stock uses conditional `$inc`.
- **Errors:** typed exceptions (EXISTING `src/core/exceptions.py`) mapped to translated messages; unexpected errors logged with a correlation id and shown generically.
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
| Backup/restore | Scheduled off-site encrypted backup (managed Atlas Flex/Dedicated or self-managed replica set), retention & RPO/RTO defined, monthly restore drill on a copy; not inside project folder | PROPOSED; mandatory gate **G-C** (DR-07) before real data |
| Privacy | Society likely fiduciary and DairyMitra processor (P0-05 §2.3, **needs professional confirmation**, DR-12); DPDP main duties from about 13 May 2027 (P0-SUM); breach-report ≤ 72 h (Rule 7, verified P0-S19) | OPEN |
| Dependencies | Lockfile with hashes, Dependabot/pip-audit | PROPOSED |

## 8. Migration approach (PROPOSED)

Existing data, if any real data exists, is **unknown (ASSUMPTION: none in production)**. Plan: (1) backup and restore-verify; (2) migration scripts under `src/migrations/` numbered, idempotent, with `--dry-run`; (3) add `society_id`, convert floats to Decimal128 via `Decimal(str(x))`, backfill `rate_snapshot` from current rule flagged `BACKFILLED`, create opening `ledger_entries` from existing records; (4) reconciliation report old vs new balance per farmer must match to the paisa or be listed; (5) `schema_version` on docs; (6) rollback = restore backup. No migration runs without owner approval of PR.

## 9. Known defect register

User supplied "known audit defects"; **the audit reports themselves are not present in `main` or in any other remote branch (verified by file listing); the owner states they exist outside the repo, content unseen (DR-27, [artifact list](DECISION_REGISTER.md#4-dr-27-audit-artifacts)).** Under **DR-27**, sanitized audit report, test results and defect remediation roadmap will be added (excluding secrets, `.env`, DB files, credentials and real farmer data); R1-M1 may proceed without artifacts only if their absence is explicitly documented. Entries below are *reported* (owner's list) and/or *statically observed* by this planning work. Status vocabulary: **reported**, **statically observed**, **independently reproduced** (none yet). **None is reproduced at runtime, and none is tested on the target Windows environment.** R1-M1 reproduces each before fixing.

| ID | Defect | Evidence (as of `main`) | Verification | Fix design | Req |
|---|---|---|---|---|---|
| DEF-01 | Duplicate submissions | Unique refs exist on some collections (P0-06 T9); no idempotency token; Streamlit reruns (P0-06 §3) | Reported; partly static | Idempotency §6.3 | FR-MILK-02 |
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
