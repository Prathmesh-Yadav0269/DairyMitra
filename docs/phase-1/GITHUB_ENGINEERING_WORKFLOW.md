# DairyMitra — GitHub Engineering Workflow (Phase 1 Planning)

- Owner and sole author: Prathmesh · Status: **PROPOSED — not approved.** No issues or PRs are created by this pack. Repository: `Prathmesh-Yadav0269/DairyMitra`.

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
- Test output (pytest summary) and the commands used; for DB logic, output from the real-MongoDB suite, not the fake.
- For bug fixes: a test that fails before and passes after.
- For financial code: reconciliation test output and the list of rules in [BUSINESS_RULES](BUSINESS_RULES.md) touched.
- For schema changes: migration dry-run output, rollback steps, index list, backup confirmation.
- For UI: screenshots in each affected language and a note on keyboard use.
- Statement of what was **not** tested.

## 5. CI quality gates

Required checks (PROPOSED; configured in a later implementation PR, not now):

| Gate | Tool (proposed) |
|---|---|
| Lint and format | `ruff` check + format |
| Types (new domain code) | `mypy` on `src/domain` |
| Unit tests | `pytest` |
| Integration tests on real MongoDB replica set (same major version as production) | `pytest -m integration` with MongoDB service container |
| Concurrency tests | `pytest -m concurrency` |
| Security | `pip-audit`, secret scan (`gitleaks`), `bandit` |
| Dependency reproducibility | clean install from lockfile |
| i18n | missing-key check for en/hi/mr |
| No-float-money and no-hidden-limit checks | custom grep/AST test |
| Browser E2E | Playwright against a test instance with seeded data |
| Coverage | no-decrease on changed files (threshold set after R1-M1 baseline) |

Tools are proposals; installing them is future implementation work and requires owner approval.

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

- Migrations: numbered, idempotent, `--dry-run` default, never run automatically at app start.
- Backup and verified restore before any production migration; migration PR states the backup location and time.
- Reversible by design, or flagged "one-way" with explicit owner approval.
- Feature flags for risky behaviour where practical.
- Release rollback = redeploy previous tag + restore backup if data changed.
- Releases tagged by owner; changelog lists migrations.

## 8. Issue closure

Issue closed only after merge by owner, acceptance criteria met, tests linked, docs updated in the same PR, and decision-register entries updated.
