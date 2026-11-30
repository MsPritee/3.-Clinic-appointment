# 00 — Phase 1 Scope and Baseline

**Status:** implementation completed for the scoped API projection; verification partially blocked by unavailable disposable DB.
**Date:** 2026-11-19

## Mandatory repository checks (before changes)
- ClinicFlow: branch `main`, HEAD `6bb269f first commit`, 141 dirty entries, 0 staged. All pre-existing modified/untracked files preserved.
- Sunrise standalone (`...\Standalone clinic\Clinic 1`): confirmed **not a Git repository**; treated as unversioned source, edited only the two required files plus a date helper.
- Disposable DB `127.0.0.1:55432`: no listener. An embedded Postgres was found listening on **5432** (not the approved port) and was NOT used or modified.
- Existing working behaviour before changes: v1 public booking returned `AppointmentOut` (19 top-level model fields, more with nested objects — earlier audit text counted 20/46 including nested fields); four public API routes under `/api/v1/public`; one shared booking engine; Sunrise used 8 response fields; legacy v1 callers = backend tests, ClinicFlow frontend public booking page, Sunrise site.

## Scope actually implemented
- Additive `POST /api/v2/public/clinics/{slug}/book` returning a minimal patient-facing confirmation.
- Shared public-booking orchestration extracted so v1 and v2 call the same `create_booking` service (no second engine).
- Sunrise frontend switched its booking call to the v2 contract, with confirmation field mapping and timezone-aware time display.

## Explicitly not done (out of scope or blocked)
Tracking, OTP, payment/refund changes, lifecycle changes, zero-grant public role, definer booking, RLS/policy/role/grant/migration changes, rate-limiter redesign, worker/readiness changes, second clinic site.

## Baseline verification
- `python -m py_compile` on all changed backend files: OK.
- Sunrise `npm run build` (`tsc --noEmit && vite build`): PASS after changes.
- ClinicFlow frontend `npm run lint` and `npm run build`: PASS (unchanged files; regression baseline).
- Backend ruff on changed files: PASS.
- DB-backed tests: BLOCKED (see `06_TEST_RESULTS_AND_REGRESSION_REPORT.md`).
