# 10 — Phase 1 DB-Backed Runtime Test Report

**Task:** verification only. No source, config, migration, role, grant or RLS changes; no browser E2E; no Phase 2 work.
**Date:** 2026-11-19

---

## 1. Git state before and after

| Check | Before | After |
|---|---|---|
| Branch | `main` | `main` |
| HEAD | `6bb269f first commit` | `6bb269f first commit` |
| Dirty entries | 145 | 145 |
| Staged entries | 0 | 0 |

No files were overwritten; the only new artifact is this report (inside an already-untracked docs directory, so the short status count is unchanged).

## 2. Confirmed database target and identity

Effective URLs were read from the imported test configuration (no secrets printed):
- admin / runtime / platform / auth / auth-worker URLs all resolve to **host `127.0.0.1`, port `55432`, database `clinicflow_rls_test`**, with the expected distinct usernames.
- `backend/tests/conftest.py:19-67` validates host ∈ {127.0.0.1, localhost}, port == 55432, database prefix `clinicflow_rls` at import time; a wrong target would raise before any connection.
- Live identity check on `:55432`: PostgreSQL **16.15**, `current_database() = clinicflow_rls_test`, disposable admin user; roles `clinicflow_rls_runtime`, `clinicflow_app`, etc. present. The separate `:5432` instance was never contacted by tests or inspection in this task.

## 3. Test configuration and fixture safety review

- `database` is a **session-scoped autouse fixture** (`conftest.py:273-278`). It calls `_recreate_database()` which `DROP DATABASE IF EXISTS "clinicflow_rls_test" WITH (FORCE)` then `CREATE DATABASE`, then `alembic upgrade head` and `seed(db)`.
- This is destructive **only against the approved disposable database** on `:55432`; it was confirmed safe before execution. No teardown deletes other databases. Each pytest invocation recreates the same disposable DB, so suites were run **sequentially**, never in parallel.
- No test execution targeted `:5432`, production, or any other database.

## 4. Exact commands executed

```
cd ...\CA v1\backend
python -m py_compile app/api/v1/public.py app/api/v2/public.py app/api/router.py app/main.py app/schemas/appointment.py app/services/public_bookings.py tests/test_phase1_public_booking_v2.py
python -m ruff check <same files>
python -m pytest tests/test_phase1_public_booking_v2.py tests/test_public_booking_workflow.py tests/test_api.py tests/test_booking_idempotency.py tests/test_req9_clinic_context_resolution.py tests/test_req10_multiclinic_isolation.py tests/test_billing_workflow.py tests/test_billing_auth.py tests/test_queue_workflow.py tests/test_af14_central_outbox.py --collect-only -q
python -m pytest <same 10 files> -q --tb=short
python -m pytest tests/test_phase1_public_booking_v2.py -v --tb=short
python -m pytest tests/test_patient_idempotency.py -q --tb=short
```

## 5. Tests collected / executed / results

| Suite | Executed | Result |
|---|---|---|
| Combined relevant set (10 files) | **89 tests executed** | **89 passed, 0 failed, 0 skipped, 0 errors** |
| `test_phase1_public_booking_v2.py` (isolated run) | 6 | **6 passed in 13.40 s** |
| `test_patient_idempotency.py` (adjacent concurrency) | 11 | **11 passed** |
| Compilation | — | PASS (`PYCOMPILE=0`) |
| Ruff | — | PASS (`All checks passed!`) |
| Collection | 89 | PASS |

Warnings: 12 pre-existing Starlette `TestClient` cookie deprecation warnings in `test_api.py`; no test failure.

## 6. Detailed failures

None. No test was skipped, modified or weakened.

## 7. v1/v2 contract results

- v2 (6 tests, SOURCE + RUNTIME): HTTP 201; response had **exactly the 10 expected fields**; no PII, internal UUIDs, invoice or queue objects; values matched server-resolved clinic and persisted booking; replay preserved reference.
- Documentation field-count discrepancy corrected earlier (v2 = **10** fields, not 11; v1 = **19** top-level model fields) — no code change.
- v1 compatibility: `test_api.py`, `test_booking_idempotency.py`, `test_public_booking_workflow.py` and tenant suites all passed; v1 route remains registered with `AppointmentOut`.
- Shared engine: both versions call `create_public_booking` → `create_booking` (source verified), and all existing booking/behaviour suites passed.

## 8. Idempotency and concurrency

- Same key + same payload → one appointment, original reference returned (v2 test + existing public idempotency tests) — **PASS**.
- Same key + different payload → `409 IDEMPOTENCY_MISMATCH` (v2 test + existing tests) — **PASS**.
- Adjacent concurrency: patient-creation same-key concurrency suite passed (11 tests), supporting the shared lock/unique-key infrastructure — **PASS**.
- **Coverage gap:** no existing test performs **two genuinely concurrent v2 booking requests with the same key**. Source shows advisory xact lock + `ON CONFLICT DO NOTHING` + DB unique key (`booking.py:258-301`), but runtime concurrency for v2 is **NOT TESTED**.

## 9. Tenant isolation

Existing `test_req9_*` (9) and `test_req10_*` (15) suites passed, including cross-clinic public booking denial and generic 404; new v2 test for invalid slug and cross-tenant doctor id passed. Slug resolution remains server-side via definer. **PASS** for covered scenarios.

## 10. Invoice/history/audit/outbox

`test_billing_workflow.py` (15), `test_billing_auth.py`, `test_queue_workflow.py` (incl. concurrent check-ins) and `test_af14_central_outbox.py` passed. Booking-side invoice/history/audit/outbox side effects remain intact (source + runtime suites). **PASS**.

## 11. Post-commit projection concern — SOURCE VERIFIED, NOT TESTED

- `create_booking` commits at `booking.py:437`, then reloads/serializes at 438-439; v2 builds `PublicBookingConfirmation` **after** that (`public.py:33`).
- If validation of the minimal projection failed (e.g., missing relationship/name in the reloaded result), the patient would receive a generic 500 (`main.py:146-178`) while the appointment remains committed.
- Idempotent retry with the same key would replay the original appointment (`booking.py:231-255,417-436`) and should return the original reference; no duplicate is expected from replay.
- **No test simulates a projection failure** or a network interruption followed by replay. This is a documented coverage gap and a candidate for a future small fix (build/validate projection before commit, or safe fallback), subject to owner approval.

## 12. Remaining blockers / gaps

- No concurrent same-key v2 booking test.
- No post-commit projection-failure / simulated-interruption test.
- No browser E2E (explicitly out of scope for this task).
- No static frontend re-run in this task (Sunrise build had passed in the implementation phase; no frontend source changed since).

## 13. Final decision

**CONDITIONAL — PARTIAL TEST COVERAGE.**

All executed DB-backed tests passed (89 + 6 + 11), v1/v2 contracts and tenant isolation are verified at runtime for the covered scenarios, and no defect was found. However, two specific scenarios requested for investigation — concurrent same-key v2 bookings and post-commit projection failure / interrupted retry — have source-only coverage. Phase 1 is not declared fully accepted by this task alone; owner review and optional added tests are required before browser E2E sign-off.
