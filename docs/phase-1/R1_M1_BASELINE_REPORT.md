# DairyMitra — R1-M1 Baseline Verification & Defect Reproduction Report

- Milestone: `R1-M1` (Baseline verification and defect reproduction) — **SUBMITTED FOR OWNER REVIEW (PR #7)**
- Branch base inspected: `origin/main` at `9cc8cb9` (PR #6 merged: `docs/post-pr5-consistency`)
- Authoritative roadmap: [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) (5 phases, 13 milestones)
- Data used: Synthetic test fixtures only (`dairymitra_r1m1_repro` and `dairymitra_r1m1_def03` temporary DBs, dropped after run; no real farmer data, no production pricing, no production deployment)

## 1. DR-27 Audit-Artifact Absence Record

External audit reports, prior test results, and defect remediation roadmaps referenced in Phase 0/Phase 1 are **not present** in the repository. Per `DR-27` and [DEVELOPMENT_ROADMAP.md §3](DEVELOPMENT_ROADMAP.md#3-r1--foundation-architecture-and-security), `R1-M1` proceeds with this explicit record of their absence; no defect is claimed reproduced without direct test or code evidence from this session.

## 2. Environment & Clean-Install Verification

- **Clean Windows Installation (`README.md`):** **Pending / Unverified.** A fresh `.venv` creation and `pip install -r requirements.txt` from `README.md` was **not** performed in this session; commands below used the pre-existing `.venv`.
- **OS / Shell:** Windows (`win32`), PowerShell 5.1
- **Python:** `.\.venv\Scripts\python.exe` -> `Python 3.11.0` (`python` not on global PATH)
- **MongoDB:** Windows service `MongoDB` (`MongoDB Server (MongoDB)`) running on `127.0.0.1:27017`
  - Server version: `8.2.3`
  - Topology (`hello` command): `isWritablePrimary: True`, `setName: None`, `msg: None` (**standalone server, not a replica set**)
  - Transaction probe (`client.start_session()` -> `session.start_transaction()`): failed with `OperationFailure: Transaction numbers are only allowed on a replica set member or mongos`
- **Dependencies (`requirements.txt`):** 14 top-level exact pins (`streamlit==1.53.0`, `pymongo==4.17.0`, `pytest==9.0.2`, plus ML stack `pandas`, `numpy`, `scikit-learn`, `shap`, `plotly`, `joblib`). No transitive lockfile, no hashes, no `.python-version`.
- **GitHub CLI (`gh`):** Not installed on PATH.

## 3. Baseline Test Suite Execution

Command:
```powershell
.\.venv\Scripts\python.exe -m pytest
```
Result:
- **72 passed in 5.49s** (`pytest-9.0.2`, 20 test files, pre-existing `.venv`).
- **Scope limitation:** All 72 tests run against `FakeDatabase` / `FakeMongoClient` (`tests/conftest.py`), **not** real MongoDB.

## 4. Defect Classification & Evidence (`DEF-01`..`DEF-10`)

Classification vocabulary: *reported*, *statically observed*, *reproduced*, *not reproduced*, *inconclusive*, *independently verified*.

| ID | Defect | Classification | Evidence Observed in R1-M1 (Real MongoDB 8.2.3 Standalone / Static Inspection) |
|---|---|---|---|
| DEF-01 | Duplicate submissions | **Reproduced** | `MilkCollectionService.record_collection` (`src/services/milk_collection_service.py`) has no `idempotency_key` parameter. Two identical calls on real MongoDB created 2 distinct records (`MC-20261217-73AA1D`, `MC-20261217-4C9F30`). |
| DEF-02 | Concurrent payments | **Reproduced** | `FarmerPaymentService.record_payment` (`src/services/farmer_payment_service.py` ~231–266) computes balance then inserts without a transaction or lock. Two threads synchronized at `_compute_balance_for_doc` both read `net_payable_balance=800.0`, both paid `800.0`, leaving `net_payable_balance=-800.0`. |
| DEF-03 | Repeated cancellations | **Reproduced (service/audit/history race); Not reproduced (duplicate financial reversal)** | `FarmerPaymentService.correct_or_cancel_payment` (`src/services/farmer_payment_service.py` ~365–435) uses read-then-update without conditional status filter. Deterministic 2-thread test synchronized at `find_by_id` and `find_by_source`: both calls returned `CANCELLED`; `audit_pay_cancels=2`, `audit_fin_cancels=2`; `correction_history` lost update (`len=1`, `['Cancel reason A']`, overwriting `'Cancel reason B'`). However, `FinanceService.sync_linked_entry` mutates the single `financial_transactions` doc in-place (`linked_finance_docs_count=1`, `status=CANCELLED`), and farmer balance remained `400.0` (`total_paid=0.0`), so no duplicate financial reversal occurred in current code. |
| DEF-04 | Incorrect historical balances | **Reproduced** (rate lookup) / **Statically observed** (as-of balance) | `get_farmer_balance` has no `as_of_date` parameter (static). `MilkRateService.resolve_applicable_rate` takes no `collection_date`, so backdated `2026-02-15` collection used `COW-NEW` (`rate=58.0`) instead of `COW-OLD` (reproduced). |
| DEF-05 | Truncated queries | **Reproduced** | `FarmerPaymentService._compute_balance_for_doc` (`src/services/farmer_payment_service.py:78,84,90`) uses `limit=5000`; `list_outstanding_balances` uses `limit=5000`/`20000`. With 5,005 synthetic collections at `10.0` each (`50050.00` expected), `get_farmer_balance` returned `gross_milk_earnings=50000.0`. |
| DEF-06 | Missing financial records / non-atomic writes | **Reproduced** (non-atomic compensating `CANCELLED` write) / **Statically observed** (orphan `RECORDED` payment if compensation fails) | `FarmerPaymentService.record_payment` (~266–282) inserts payment then calls `finance_service.record_linked_entry` and compensates with `status="CANCELLED"` on exception. Injecting a failure in `record_linked_entry` left a persisted `CANCELLED` payment row (`count 2->3`) with 0 linked finance rows (`CANCELLED` rows are excluded from balance sums; orphan `RECORDED` payment would occur only if compensation/process also failed). |
| DEF-07 | Float money persistence | **Reproduced** | `milk_collections`, `milk_rate_configs`, and `farmer_payments` persist `float(...)`. On real MongoDB, `raw_mc["total_amount"]` has `type=float`, `is_decimal128=False`, `value=400.0`. |
| DEF-08 | Rate effective dates | **Reproduced** | `MilkRateService.resolve_applicable_rate` (`src/services/milk_rate_service.py:301–314`) queries `find_active_for_milk_type(milk_type)` ignoring `effective_from` and collection date. Backdated `2026-02-15` collection resolved `COW-NEW` (`effective_from=2026-06-01`) instead of `COW-OLD` (`effective_from=2026-01-01`). |
| DEF-09 | Dependency reproducibility | **Statically observed** | `requirements.txt` pins 14 top-level packages only; no transitive lockfile, no hashes, no `.python-version`; ML stack bundled in core requirements. |
| DEF-10 | Tests prove little about DB behaviour | **Statically observed** & **Reproduced** (standalone tx gap) | `tests/conftest.py` wires `FakeDatabase`; 0 tests in `pytest` run against real MongoDB. Standalone local MongoDB (`setName=None`) rejects transactions with `OperationFailure`. |

## 5. Proposed First Implementation Issue (`R1-M2`)

**Issue Title:** `[R1-M2] Establish Decimal128 money domain, MongoDB replica-set transaction helper, and real-MongoDB integration harness`

Scope (one reviewable foundation step before tenant/ledger rollout):
1. Add `src/domain/money.py` with explicit `Decimal` context, boundary conversion, and `Decimal128` codec/helpers (no `float` money).
2. Configure local dev single-node MongoDB replica-set initialization docs/script and add `src/db/transactions.py` transaction helper.
3. Add `pytest -m integration` real-MongoDB fixture/harness (using isolated test DB) and regression tests proving `Decimal128` persistence and atomic transaction rollback on fault injection.
