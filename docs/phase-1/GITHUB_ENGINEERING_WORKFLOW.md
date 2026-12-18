# DairyMitra — GitHub Engineering Workflow & Testing Strategy (Phase 1 Planning — Rev 2.1)

- Owner and sole author: Prathmesh Yadav · **Phase 1 Status: CLOSED — OWNER APPROVED (Rev 2.1, 2026-12-18).** Official record: [PHASE_1_OWNER_APPROVAL.md](PHASE_1_OWNER_APPROVAL.md). Repository: `Prathmesh-Yadav0269/DairyMitra`.

## 1. Flow

Issue → branch → implementation → tests → commit/push → pull request → independent review → **owner approval** → merge → issue closure.

- One issue = one reviewable change, labelled by milestone (`R1-M2`) and type.
- Nobody merges except Prathmesh. **No auto-merge, no auto-merge bots.** Financial, security, authorization and database PRs additionally need the review in §6.
- `main` is protected (PROPOSED setting, owner applies): PR required, status checks required, no force-push, no direct push.

## 2. Naming

| Item | Convention |
|---|---|
| Issue title | `[R2-M3] Short imperative description` ; labels: milestone, `financial`/`security`/`db`/`docs`/`bug`, priority |
| Branch | `feat/<issue>-slug`, `fix/<issue>-slug`, `docs/<slug>`, `chore/<slug>`, `migration/<issue>-slug` |
| Commit | Conventional Commits: `type(scope): subject` (≤ 72 chars, imperative); body explains why; `Refs #n` |
| PR title | same as the main commit; one issue per PR |

## 3. Attribution

Author and owner is Prathmesh only. Commits use Prathmesh's identity; no `Co-authored-by` lines, no tool or third-party author credits in commits, docs or headers. Legacy line in `docs/ARCHITECTURE.md` is DR-20, changed only if the owner approves.

## 4. PR standards and required evidence

PR template sections: Summary · Linked issue and requirement IDs · Type of change · Design/rule references (doc sections) · Test evidence · Migration/rollback · Security and privacy impact · Screenshots (UI) · Checklist.

Required evidence (PROPOSED):
- Test output (`vitest` summary) and exact commands used; for DB logic, output from the **real-PostgreSQL** integration & concurrency suite (never in-memory fakes).
- For bug fixes: a test that fails before and passes after.
- For financial code: reconciliation test output and the list of rules in [BUSINESS_RULES](BUSINESS_RULES.md) touched.
- For schema/migration changes: Prisma migration SQL diff, dry-run output on a copy, rollback steps, index/trigger list, and backup confirmation (`pg_dump`).
- For UI: Playwright screenshots in each affected language (`en`/`hi`/`mr`) and a note on keyboard navigation.
- Statement of what was **not** tested.

## 5. CI Quality Gates & Testing / Acceptance Strategy (Rev 2)

Required checks (PROPOSED; configured in `R1-M1` GitHub Actions workflow):

| Gate | Tool (Proposed — Fixed Stack) | Purpose |
|---|---|---|
| Lint and format | `eslint` + `prettier --check` | Code quality; forbids `$queryRawUnsafe` / unscoped `prisma` client |
| Strict TypeScript | `tsc --noEmit` across `apps/web`, `apps/api`, `packages/shared` | Zero type errors end-to-end |
| Unit & domain tests | `vitest` | `money.ts` precision, `rateEngine`, `RoundingPolicy`, RBAC matrix, Zod schemas |
| Real-PostgreSQL integration | `vitest` (v5.1.x) against PostgreSQL 17–19 service container | Migrations, `NUMERIC` checks, composite tenant FKs, append-only triggers, `BYTEA` quotas |
| Concurrency tests | `vitest` parallel worker pool against real PostgreSQL | 20-way concurrent payment cap, double cancel, stock decrement, `Idempotency-Key` |
| Prisma schema drift | `prisma validate` + `prisma migrate diff` | Confirms schema and SQL migrations are synchronized |
| Security & dependency | `npm audit --audit-level=high`, `gitleaks`, `npm ci` lockfile check | Zero high vulns, zero leaked secrets, reproducible Node.js 24/26 LTS build |
| i18n completeness | Custom script comparing `en.json`, `hi.json`, `mr.json` | Zero missing translation keys across all 3 languages |
| Static financial safety | Custom ESLint / AST check | Forbids Prisma `Float`, `parseFloat`/`Number()` on money fields, and silent `take:`/`limit` truncation |
| Browser E2E | `Playwright` against built React SPA + Fastify API + PostgreSQL | Keyboard-only milk entry, double-click idempotency, language switch, file upload/download |

### Release Acceptance Strategy (`R1–R5`)

- **R1 Acceptance:** Clean `npm ci` + PostgreSQL 17–19 CI green; `money.ts` 47+ unit tests green; cross-society read/write fails closed; append-only triggers & `BYTEA` security gates verified; daily encrypted `pg_dump` + ephemeral `pg_restore` drill passed.
- **R2 Acceptance:** Effective-dated rate chart lookups & `rate_snapshot_json` verified; Playwright keyboard-only & double-click idempotency passes; every row in [BUSINESS_RULES §7](BUSINESS_RULES.md#7-recalculation-d7) passes on real PostgreSQL.
- **R3 Acceptance:** 20-way concurrent stock & payment tests pass; 10,000-record synthetic fixture reconciles ledger = raw entries = bills = exports to the paisa.
- **R4 Acceptance:** Analytics totals match ledger; `DR-18` advisory-only invariants verified.
- **R5 Acceptance:** Zero open Critical/High defects; 14-day `pg_stat_statements` + storage telemetry benchmark replaces Phase 1 estimates; `G-C`, `G-C-HW` (existing hardware/UPS/disk/USB), and `G-D` sign-offs recorded before real data.

## 6. Review rules

| Change type | Required |
|---|---|
| Any | CI green; one independent reviewer; owner approval |
| **Financial** (ledger, rates, payments, billing, recalculation) | Reviewer checks every touched rule against BUSINESS_RULES, reads golden-value tests, confirms rounding and Decimal usage; reconciliation evidence |
| **Security/authz** (auth, sessions, roles, permissions, validation, secrets) | Reviewer uses a security checklist: default-deny, service-level enforcement, no secret in logs, negative tests |
| **Database** (schema, indexes, validators, migrations) | Migration dry-run, rollback verified on a copy, backup taken first |
| Dependencies | Lockfile diff reviewed, advisory scan |

"Independent reviewer" = a person or reviewer-agent that did not write the change; the owner still decides. Reviewer agents may be used for review but not for merging.

## 7. Rollback and migration safeguards

- Migrations: Prisma SQL migrations (`prisma/migrations/`) numbered, reviewed, never auto-run at API startup (`prisma migrate deploy` runs as an explicit release/ops step).
- Backup (`pg_dump --format=custom` piped to `age`/`gpg` encryption + `sha256` + `pg_restore --list` integrity check) and verified restore onto an **ephemeral isolated restore-test target** before any production migration; migration PR states the backup location and time.
- Reversible by design, or flagged "one-way" with explicit owner approval.
- Feature flags for risky behaviour where practical.
- Release rollback = redeploy previous Git tag + `pg_restore` backup if schema/data changed.
- Releases tagged by owner; changelog lists migrations.

## 8. Issue closure

Issue closed only after merge by owner, acceptance criteria met, tests linked, docs updated in the same PR, and decision-register entries updated.
