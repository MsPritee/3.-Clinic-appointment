# 04 — Sunrise Integration Changes

Files changed (Sunrise repo has no Git metadata; all other files untouched):
1. `src/services/clinicflow/publicApi.ts`
   - Added `clinicflowBookingV2Base` derived from the validated v1 API base by replacing trailing `/api/v1` with `/api/v2` (no new secret/env).
   - Replaced the raw `AppointmentOut` typing with the flat `PublicBookingConfirmation` interface; `submitPublicBooking` now uses the v2 route and maps minimal fields.
   - Added `end_at` to `ConfirmedBooking` and its mapping.
   - Added a v2 request wrapper preserving existing network/error-envelope handling.
2. `src/components/booking/ClinicBookingFlow.tsx`
   - Confirmation uses `result.clinicName || clinic.name` (response is authoritative, profile is fallback).
   - Confirmation "When" line now shows date plus clinic-timezone-aware time via `formatDisplayTime`.
   - Added explicit recovery for `IDEMPOTENCY_MISMATCH` (fresh key, clear message) and friendly `RATE_LIMITED` message; existing `SLOT_UNAVAILABLE` flow unchanged.
3. `src/utils/date.ts`
   - Added `formatDisplayTime(iso, timeZone)` using `Intl.DateTimeFormat` with the clinic timezone; safe fallback on invalid values.

Preserved: independent branding/domain, in-site booking (no redirect to ClinicFlow generic page), double-submit guard, key regeneration on slot selection, error envelope handling, no tracking link/feature.

Verification: `npm run build` (`tsc --noEmit && vite build`) PASS after changes.
