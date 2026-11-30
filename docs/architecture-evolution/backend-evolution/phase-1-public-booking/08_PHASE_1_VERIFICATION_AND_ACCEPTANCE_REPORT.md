# 08 — Phase 1 Verification and Acceptance Report

**Task:** verification only — no new implementation, no Phase 2 work.
**Date:** 2026-11-19
**Status key (used per finding):** PASS (actual execution), FAIL, BLOCKED (identified blocker), NOT TESTED, SOURCE VERIFIED (code inspection only).

---

## 1. Environment and baseline

| Item | At start | At end |
|---|---|---|
| ClinicFlow branch | `main` | `main` |
| ClinicFlow HEAD | `6bb269f first commit` | `6bb269f first commit` |
| Dirty entries | 145 | 145 |
| Staged entries | 0 | 0 |
| Sunrise repo | not a Git repository (verified again) | unchanged |

Phase 1 files present and unchanged by this verification: `backend/app/api/v2/`, `backend/app/services/public_bookings.py`, `backend/tests/test_phase1_public_booking_v2.py`, `docs/architecture-evolution/backend-evolution/phase-1-public-booking/`. The only edits made in this verification were **documentation corrections** to field counts (§3). No source, config, migration, role, grant or RLS change was made.

## 2. Database restoration findings (Stage A) — BLOCKED

- `127.0.0.1:55432`: **no listener** before and after.
- Docker: `docker ps -a` failed — daemon socket `npipe:////./pipe/dockerDesktopLinuxEngine` unavailable. No existing ClinicFlow container could be identified or started.
- An embedded PostgreSQL was listening on **127.0.0.1:5432**, not the approved port. A read-only identity probe with the disposable test credentials failed password authentication. Per the task restriction, port 5432 was **not** used for tests or modified.
- `backend/tests/conftest.py` defaults and guards are correct: host `127.0.0.1`/`localhost`, port `55432`, database prefix `clinicflow_rls`, with separate admin/runtime/platform/auth/auth-worker URLs (lines 19-67). Runtime role separation is enforced at import (lines 69+).
- **Conclusion:** the intended disposable test environment could not be safely restored. All DB-backed stages are BLOCKED. No new database, volume or role was created; no schema/data was altered.

## 3. v1/v2 API contract verification (Stage B)

- Route registration was executed against the actual FastAPI app:
  - `POST /api/v1/public/clinics/{slug}/book` → `AppointmentOut` — registered **once**, legacy contract preserved.
  - `POST /api/v2/public/clinics/{slug}/book` → `PublicBookingConfirmation` — registered **once**, additive, no shadowing (both paths differ only by version prefix).
  There is no route-order conflict: v1 path is `/api/v1/...`, v2 is `/api/v2/...`.
- **Field-count discrepancy resolved by documentation-only correction:** `PublicBookingConfirmation` has **10** fields (`reference, status, start_at, end_at, timezone, fee_minor, currency, doctor_name, service_name, clinic_name`), not 11. `AppointmentOut` has **19** top-level model fields (earlier audit text quoted 20/46 including nested fields). Documentation files `00_...` and `01_...` were corrected; application code was not changed.
- [SOURCE VERIFIED] v2 values are derived from `create_booking`'s persisted result: `public_bookings.py:46-62` maps `result.reference/status/start_at/end_at/timezone/fee_minor/currency/doctor.display_name/service.name` and `clinic.name` from the server-resolved `PublicClinic`. No browser-supplied value enters the confirmation.
- [SOURCE VERIFIED] v2 contains no patient profile/PII, patient UUID, clinic UUID, doctor/service/branch UUID, invoice object, queue object, staff metadata or DB metadata — the schema has no such fields.
- [SOURCE VERIFIED] `instructions` intentionally omitted: no existing supported source provides it; inventing copy would violate the "do not invent values" rule.
- Status: **PASS** (route/schema execution + source verification), **BLOCKED** for runtime response values (no DB).

## 4. Transaction and idempotency findings (Stage C) — SOURCE VERIFIED

1. **Committed before response?** Yes — `create_booking` does `db.commit()` at `booking.py:437`, then reloads and serializes at 438-439; v2 projection is built after `create_public_booking` returns (`public.py:33`).
2. **Can projection fail after commit?** Yes, in principle. If the reloaded appointment lacks `doctor`/`service` relationships or the resolved clinic lacks `name`, `PublicBookingConfirmation.model_validate` would raise after the appointment is committed. The required relationships are normally loaded by `_load_appointment`; this is a theoretical 500-after-commit path, not an observed defect. Recommendation for later approval: build/validate the minimal projection before commit (from slot/doctor/service/clinic objects already in scope), or add a safe post-commit fallback.
3. **What patient receives if projection fails:** HTTP 500 with a generic error (`main.py:146-178` — no exception text), while the appointment persists. Retry with the same key returns the original booking via idempotency replay.
4. **Retry after network timeout:** yes — idempotency record stores `appointment_id` (`booking.py:417-425`); `_idempotent_existing` loads the original appointment (`booking.py:231-255`); replay returns the same reference.
5. **Concurrent same key → two appointments?** No — transaction-scoped advisory lock (`booking.py:258-272`) + `ON CONFLICT DO NOTHING` (275-301) + DB unique key. SOURCE VERIFIED; runtime concurrency test BLOCKED (DB).
6. **Idempotency mismatch creates another appointment?** No — hash check at `booking.py:247-251` raises before creation.
7. **Side effects preserved:** invoice (`booking.py:123-152,387-389`), history (379-386), audit (401-416), notifications/outbox (390-400 via `confirm_booking_messages`) — all in the shared path, unmodified.
8. **Reference stable across retries:** yes — replay loads the same appointment row.

No transaction behaviour was changed in this verification.

## 5. Automated test results (Stage D) — BLOCKED / static PASS

| Command | Status | Result |
|---|---|---|
| `python -m py_compile` changed backend files | PASS | exit 0 |
| `python -m ruff check` changed backend files | PASS | "All checks passed!" |
| `pytest backend/tests/test_phase1_public_booking_v2.py --collect-only -q` | PASS | 6 tests collected |
| `pytest .../test_v2_booking_returns_minimal_confirmation_only -q` (disposable env) | BLOCKED | timed out connecting to `127.0.0.1:55432`; no listener; test body did not run |
| Existing public booking / idempotency / tenant / queue / billing suites | NOT TESTED | require the unavailable disposable DB |
| ClinicFlow `npm run lint` / `npm run build` | PASS | exit 0 (pre-existing chunk warning) |

No test result is claimed on the basis of collection alone. No failing test was skipped or modified.

## 6. Sunrise frontend verification (Stage E) — SOURCE VERIFIED + build PASS

- [SOURCE VERIFIED] API base validation: `publicApi.ts` requires absolute URL, HTTPS in production, no credentials/query/fragment, path ending `/api/v1`.
- [SOURCE VERIFIED] v2 derivation: `clinicflowBookingV2Base = clinicflowApiBase.replace(/\/api\/v1$/, '/api/v2')`; v1 calls (profile/availability) unchanged.
- [SOURCE VERIFIED] slug from `integration.ts` (`VITE_CLINICFLOW_TENANT_SLUG` → legacy `/c/<slug>` → `sunrise`), URL-encoded; no clinic UUID sent.
- [SOURCE VERIFIED] request body matches `PublicBookingRequest`; idempotency key generated at mount, regenerated on slot selection, reused on retry; double-submit guard (`ClinicBookingFlow.tsx:74-78,144-150,164-195`).
- [SOURCE VERIFIED] minimal parsing: flat v2 fields mapped into deliberately narrow `ConfirmedBooking`; clinic name from response with profile fallback; time rendered via `Intl.DateTimeFormat` with `confirmation.timezone`.
- [SOURCE VERIFIED] error handling: `SLOT_UNAVAILABLE` flow preserved; `IDEMPOTENCY_MISMATCH` regenerates key with clear message; `RATE_LIMITED` friendly message; network failure generic message.
- **Executed:** Sunrise `npm run build` (`tsc --noEmit && vite build`) → **PASS**.
- No test runner is configured in Sunrise; no frontend runtime tests were executed. **NOT TESTED:** actual network failure, duplicate-click, invalid-slot and rate-limit UI behaviour at runtime.

## 7. Manual browser test results (Stage F) — BLOCKED

No browser session was used. A live booking requires the ClinicFlow backend bound to the disposable DB, which is unavailable (§2). Therefore the following were **NOT TESTED**: successful Sunrise booking flow, confirmation page, receptionist visibility of the created booking, invalid clinic slug, invalid doctor/service, unavailable slot, missing patient details, duplicate click, network interruption, rate-limit response, idempotency mismatch, and 390px mobile viewport behaviour. No manual claim is made.

## 8. Receptionist visibility (Stage F/G) — SOURCE VERIFIED, not runtime

[SOURCE VERIFIED] Public bookings write normal `Appointment` rows (`source=online`, `clinic_id` resolved server-side); receptionist list filters by `clinic_id` and supports reference search; `confirm_booking_messages` creates synchronous in-app notices for admins/receptionists. Existing test `test_public_booking_workflow.py:63-90` asserts this but was **not executed**.

## 9. Existing functionality regression (Stage G) — SOURCE VERIFIED, not runtime

The shared path is unchanged for: v1 public booking (`public.py` now delegates to `create_public_booking` with identical logic), ClinicFlow internal `/c/:slug` booking (v1 consumer, untouched), staff booking, doctor/service/branch validation, slot conflict protection (EXCLUDE + exact slot matching), idempotency, invoice creation, queue behaviour, audit/history, tenant isolation and Req9 generic 404. New tests were added, not substituted. Runtime regression evidence is BLOCKED by the DB.

## 10. Security observations

- [SOURCE VERIFIED] Tenant identity is resolved server-side by definer `app.public_clinic_profile`; no client UUID/price/availability trusted.
- [SOURCE VERIFIED] v2 projection removes PII, invoice, queue and internal identifiers from the new response.
- [SOURCE VERIFIED] v1 legacy endpoint still exposes the full `AppointmentOut` including patient PII/invoice/queue; retained deliberately for compatibility. Deprecation requires owner decision.
- Outstanding (out of Phase 1 scope): zero-grant public role/definer booking boundary, trusted-getter RLS flip, production-only in-process rate limiter with `X-API-Key` keying. Do not claim the public boundary is hardened.

## 11. Outstanding blockers

1. **BLOCKER:** disposable DB `127.0.0.1:55432` unavailable; Docker daemon unavailable; port 5432 instance is not the approved DB.
2. All DB-backed automated tests and all manual browser/receptionist checks unexecuted.
3. Legacy v1 PII exposure remains.
4. Owner decision needed on v1 deprecation and on later security phases.

## 12. Final acceptance recommendation

**Decision: B — CONDITIONALLY ACCEPTED.**

Rationale: route registration, schema contracts, shared-engine usage, transaction/idempotency flow, frontend contract mapping and builds are verified (execution for routes/builds, source verification for logic). No critical booking, compatibility, data-integrity or tenant-isolation defect was found. However, **runtime acceptance is not proven**: no DB-backed test and no browser E2E was executed. Conditions: owner to make the disposable DB available, run the full sequential regression suite (including the 6 new v2 tests), perform the Sunrise booking + receptionist visibility browser check, then decide on v1 deprecation. This is **not** an unconditional acceptance and **not** production approval.

No Phase 2 work was started; no source/config/schema/role/RLS change was made during verification.
