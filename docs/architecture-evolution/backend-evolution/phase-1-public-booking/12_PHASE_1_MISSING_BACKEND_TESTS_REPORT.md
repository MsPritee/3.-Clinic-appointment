# 12 — Phase 1 Missing Backend Tests Report

**Task:** close the two remaining Phase 1 backend test-coverage gaps:

1. Genuine concurrent same-key v2 public booking.
2. Post-commit projection failure followed by safe idempotent recovery.

**Type:** verification-only task. No production code, API, schema, migration, role, grant, RLS or frontend changes were made.

**Date:** 2026-11-19

---

## 1. Git state before and after

| Check | Before task | After task |
|---|---|---|
| Branch | `main` | `main` |
| HEAD | `6bb269f first commit` | `6bb269f first commit` |
| Dirty entries | 145 | 145 |
| Staged entries | 0 | 0 |

The only file touched in this task is `backend/tests/test_phase1_public_booking_v2.py`
(an already-dirty tracked file, modified additively: new imports, two module-level
helpers and three new test cases). No reset/clean/stash/checkout/commit/push/deploy
was performed.

## 2. Database identity and target

- Host / port: `127.0.0.1:55432` (disposable container `clinicflow-rls-test`, `postgres:16`)
- Database: `clinicflow_rls_test` (prefix `clinicflow_rls`)
- Runtime role: `clinicflow_rls_runtime`
- PostgreSQL version: 16.15
- The test session fixture recreates only this disposable database (`clinicflow_rls_test`)
  via the approved admin role, runs Alembic and seeds before tests.
- The separate host-local PostgreSQL on port `5432` was never used or modified.

## 3. Test files added or modified

**Modified:** `backend/tests/test_phase1_public_booking_v2.py`

- Added imports: `threading`, `concurrent.futures.ThreadPoolExecutor`, `datetime`,
  `fastapi.testclient.TestClient`, `sqlalchemy.text`, `app.main.app`,
  `app.services.booking._booking_idempotency_key`.
- Added module helpers: `_stored_appointment_id(...)` (resolves persisted appointment id
  from the booking idempotency row) and `_appointment_count(...)` (counts appointments for
  clinic/doctor/start_at).
- Added three new test cases (existing cases untouched).

## 4. Concurrent test synchronization design

- `threading.Barrier(2, timeout=30)` synchronisation barrier inside each worker thread.
- Two independent `TestClient` instances (one per thread, each with its own ASGI portal /
  request-scoped DB session), both posting to
  `POST /api/v2/public/clinics/sunrise/book` with the same clinic slug, idempotency key and
  booking payload, so the requests genuinely overlap at the database transaction boundary.
- No arbitrary sleeps; synchronization is deterministic via the barrier.

## 5. Concurrent same-key test results

`test_v2_concurrent_same_key_bookings_create_single_appointment`

- Both overlapping responses returned HTTP **201**.
- Both responses carried the **same booking reference**.
- Exactly **one** appointment persisted for the (clinic, doctor, slot).
- Persisted appointment status: `confirmed`.
- Invoice for the appointment: **1**.
- Appointment status history rows: **1** (creation only; replay adds none).
- Audit log rows for `appointment.created`: **1**.
- Notification outbox row (`appointment-confirmed:<appointment_id>`): **1**.

**Result: PASS** — genuine concurrent same-key v2 bookings do not duplicate.

## 6. Concurrent mismatch test results

`test_v2_concurrent_same_key_mismatch_is_rejected_once`

- Concurrent submissions with the same idempotency key but different payloads:
  - winner → HTTP **201** (booking created),
  - loser → HTTP **409** with error code **`IDEMPOTENCY_MISMATCH`**.
- Exactly **one** appointment persisted.

**Result: PASS** — concurrent mismatch handling stays consistent with the existing contract.

## 7. Projection failure injection method

`test_v2_post_commit_projection_failure_then_idempotent_retry_recovers`

- `monkeypatch.setattr("app.api.v2.public.public_booking_confirmation", <raising fn>)`
  forces the v2 minimal-response projection builder to raise a controlled
  `RuntimeError("TEST_ONLY_PROJECTION_FAILURE")` after the real booking service has run.
- The request is sent through the actual v2 HTTP endpoint using
  `TestClient(app, raise_server_exceptions=False)`, so the unhandled-exception handler
  returns the real HTTP **500** response (`error.code = INTERNAL_ERROR`).
- The booking transaction itself was not mocked; only the projection boundary was injected.

## 8. Proof that the first booking committed before projection failure

Immediately after the HTTP 500:

- Idempotency row present (**1**).
- Appointment persisted with status `confirmed` (**1**).
- Invoice present (**1**).
- Status history present (**1**).
- Audit row present (**1**).
- Notification outbox row present (**1**).

Because the idempotency row, invoice, history and audit side effects exist only after a
successful commit path, the post-500 persistence proves the failure occurred **after**
`db.commit()` and that the booking was durably committed.

## 9. Idempotent retry results

After restoring the real projection builder (`monkeypatch.undo()`):

- Retry with the same idempotency key and identical payload → HTTP **201**.
- Response followed the exact **10-field** `PublicBookingConfirmation` schema
  (`reference, status, start_at, end_at, timezone, fee_minor, currency, doctor_name,
  service_name, clinic_name`).
- Returned reference matched the persisted appointment; status `confirmed`.
- No second appointment created (still **1** for clinic/doctor/slot).
- Retry with same key + different payload → HTTP **409 `IDEMPOTENCY_MISMATCH`; no second
  booking created.

**Result: PASS** — post-commit projection failure recovers safely through idempotent replay.

## 10. Appointment / invoice / history / audit / outbox duplicate checks

All duplicate-count assertions passed:

- Concurrent same-key: 1 appointment, 1 invoice, 1 history row, 1 audit row, 1 outbox row.
- Post-commit failure + recovery: after retry, still exactly 1 appointment / 1 invoice /
  no additional history/audit/outbox side effects.

## 11. Exact commands executed

```bash
cd <repo>\backend
python -m py_compile tests/test_phase1_public_booking_v2.py
python -m ruff check tests/test_phase1_public_booking_v2.py
python -m pytest tests/test_phase1_public_booking_v2.py --collect-only -q
python -m pytest tests/test_phase1_public_booking_v2.py -v --tb=short
python -m pytest \
  tests/test_phase1_public_booking_v2.py \
  tests/test_public_booking_workflow.py \
  tests/test_api.py \
  tests/test_booking_idempotency.py \
  tests/test_req9_clinic_context_resolution.py \
  tests/test_req10_multiclinic_isolation.py \
  tests/test_billing_workflow.py \
  tests/test_billing_auth.py \
  tests/test_queue_workflow.py \
  tests/test_af14_central_outbox.py \
  tests/test_patient_idempotency.py \
  -q --tb=short
python -m pytest tests/test_phase1_public_booking_v2.py -v --tb=short
```

## 12. Passed / failed / skipped / blocked counts

| Run | Collected | Executed | Passed | Failed | Skipped | Errors |
|---|---:|---:|---:|---:|---:|---:|
| `tests/test_phase1_public_booking_v2.py` (final) | 9 | 9 | **9** | 0 | 0 | 0 |
| Regression set (11 files, incl. new tests) | 103 | 103 | **103** | 0 | 0 | 0 |

- First execution of the new file: `8 passed, 1 failed` — the failure was in the *new*
  mismatch-retry assertion and was traced to a test-design issue (see section 15).
- After correcting the mismatch payload to a genuinely different booking (changed slot), the
  final execution passed: **9 passed in ~11.3s**.

No tests were skipped, modified (semantically) or weakened; no failing test was forced to pass.

## 13. Regression suite results

The regression set (Phase 1 v2 public booking, public booking workflow, API, booking
idempotency, Req 9 clinic context, Req 10 multiclinic isolation, billing workflow, billing
auth, queue workflow, AF-14 central outbox, patient idempotency) executed **103/103 passed**
against the disposable DB with exit code 0.

## 14. Production defects discovered

**None.** The post-commit projection failure/recovery behaviour was verified end-to-end and
the concurrency guarantees held under genuine overlapping requests.

Design-semantics observation (no defect declared, no code change made):
- The booking idempotency request hash covers resolved patient fields (name/phone/email) in
  addition to clinic/doctor/service/slot. Because patient resolution is keyed by phone/email,
  a payload change limited to `patient_name` with an unchanged phone/email resolves to the same
  patient row and therefore does not produce a hash mismatch. A genuine mismatch requires a
  change in booking-defining fields (doctor/service/slot) or resolved patient identity.

This behaviour was accounted for in the mismatch test design; the corrected mismatch case
(changed slot time) returned `409 IDEMPOTENCY_MISMATCH` as required.

## 15. Confirmation

- Production booking logic, v1/v2 contracts, idempotency implementation, transaction
  boundaries, response schemas, API routes and database schema/RLS were **not** modified.
- Only the Phase 1 v2 test file was extended.
- No production or non-disposable database was touched; no migrations or roles/grants/RLS
  changes; no frontend or Phase 2 work.

## 16. Final status

**PASS — BOTH MISSING TESTS VERIFIED.**

Both previously open backend coverage gaps are now implemented as real tests and verified
against the recovered disposable PostgreSQL environment:

1. Genuine concurrent same-key v2 public booking → single appointment + single side-effect
   set, identical references, mismatch rejected once.
2. Post-commit projection failure → committed booking persists, idempotent retry recovers,
   mismatch protection intact, no duplicates.

Phase 1 is **not** declared fully accepted here (browser E2E, v1-deprecation decision and
final owner sign-off remain), and no Phase 2 work was started.
