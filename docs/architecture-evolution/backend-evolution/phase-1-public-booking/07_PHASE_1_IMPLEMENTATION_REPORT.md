# 07 — Phase 1 Implementation Report

## What changed and why
- `backend/app/schemas/appointment.py` — added `PublicBookingConfirmation` (minimal projection).
- `backend/app/services/public_bookings.py` (new) — shared public-booking orchestration + projection builder; prevents a second booking engine.
- `backend/app/api/v1/public.py` — legacy booking now delegates to the shared helper; response semantics unchanged.
- `backend/app/api/v2/public.py`, `backend/app/api/v2/__init__.py` (new) — additive minimal-confirmation route.
- `backend/app/api/router.py`, `backend/app/main.py` — register `api_v2_router`.
- `backend/tests/test_phase1_public_booking_v2.py` (new) — contract/behaviour tests (not executed; DB blocked).
- Sunrise: `publicApi.ts`, `ClinicBookingFlow.tsx`, `utils/date.ts` — consume v2 minimal contract and render clinic-timezone time.

## Request-to-response flow
Sunrise → `POST /api/v2/public/clinics/{slug}/book` → anonymous DB session → definer clinic resolution → shared `create_public_booking` (phone validation, patient find/create, `create_booking`) → authoritative DB commit (appointment, invoice, history, audit, notifications) → projection from persisted `AppointmentOut` + server clinic → minimal JSON.

## Existing functionality preserved (source-verified)
Public profile/availability unchanged; v1 booking unchanged; staff booking unchanged; receptionist list/notification path unchanged; validation rules and idempotency unchanged; invoice/queue behaviour unchanged; tenant isolation unchanged.

## Remaining risks / limitations
- DB-backed verification BLOCKED (no disposable DB).
- Legacy v1 still exposes PII/invoice/queue; deprecation needs owner decision.
- Public DB boundary, trusted getters, rate limiting and worker/readiness remain as documented — out of scope for Phase 1.
- No tracking, payments, lifecycle, migrations, RLS or role changes were made.

## Next step
Owner to make DB available and run the full sequential regression, then decide on deprecating v1 and on Phase 2 security work.
