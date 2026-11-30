# 08 — Standalone Clinic Integration API Contract (current + proposed)

Status: current contract CONFIRMED from both repos; proposed changes PROPOSED only.

---

## 1. Current contract (CONFIRMED)

Base URL: `VITE_CLINICFLOW_API_URL` (Sunrise `integration.ts`/`publicApi.ts:95-114`; must end `/api/v1`, HTTPS in prod). Tenant slug: `VITE_CLINICFLOW_TENANT_SLUG` → legacy `/c/<slug>` → `'sunrise'` (`integration.ts:11-25`). No clinic UUID is sent by the browser.

| Operation | Method + route | Request | Response | Evidence |
|---|---|---|---|---|
| Directory | `GET /api/v1/public/clinics` | none | `list[ClinicDirectoryItem]` | `public.py:97-125` |
| Profile | `GET /api/v1/public/clinics/{slug}` | path slug | `ClinicPublic` (brand_color, opening_hours, branches, services, doctors) | `public.py:128-132` |
| Availability | `GET /api/v1/public/clinics/{slug}/availability` | `doctor_id`, `service_id` required; `from_date`, `to_date`, `branch_id` optional | `AvailabilityResponse{timezone,currency,slots[{start_at,end_at,local_label,doctor_id,service_id,branch_id}],days}` | `public.py:135-162`; `schemas/scheduling.py:9-22` |
| Booking | `POST /api/v1/public/clinics/{slug}/book` | `{doctor_id, service_id, start_at(ISO), patient_name, phone, email?, idempotency_key}` | `AppointmentOut` **201** (46 fields) | `public.py:165-198`; `schemas/appointment.py:45-64` |

Sunrise payload construction: `ClinicBookingFlow.tsx:170-178` → `submitPublicBooking` (`publicApi.ts:61-69,179-194`). Error envelope `{"error":{"code","message","details"}}` (`main.py:105-130` ↔ `publicApi.ts:132-142`). Reachable codes: `NOT_FOUND` 404, `VALIDATION_ERROR` 422, `SLOT_UNAVAILABLE` 409, `IDEMPOTENCY_MISMATCH`/`IDEMPOTENCY_CONFLICT` 409.

Sunrise consumes only 8 response fields (`publicApi.ts:72-82,184-194`): `reference`, `status`, `start_at`, `timezone`, `fee_minor`, `currency`, `doctor.display_name`, `service.name`. `clinicName` is taken from the profile call (`ClinicBookingFlow.tsx:179`), not from the booking response. Confirmation renders date only (`startAt.slice(0,10)` at 443); time-of-day and timezone are not displayed.

## 2. Alignment / mismatch register (CONFIRMED)

| Topic | Status | Detail |
|---|---|---|
| Tenant resolution | MATCH | slug in URL; server resolves via definer; no client clinic id |
| Slot exactness | MATCH | Sunrise sends `slot.start_at` verbatim; backend exact-instant matching (`availability.py:113-116,272-302`) |
| Idempotency transport | MATCH | body field (not header); Sunrise regenerates key on slot selection, resends on retry |
| Error envelope | MATCH | `code`/`message`/`details` keys aligned |
| Error semantics | PARTIAL | Sunrise special-cases only `SLOT_UNAVAILABLE`; `VALIDATION_ERROR`/`IDEMPOTENCY_MISMATCH` generic |
| Response breadth | MISMATCH | 46-field response vs 8 used; includes PII, invoice, queue, UUIDs |
| Phone validation | MISMATCH | Backend INR-only strict regex (`patients.py:27-37`); Sunrise applies Indian regex unconditionally (`ClinicBookingFlow.tsx:44-49,156`) → non-INR tenants would be rejected client-side |
| Availability window | PARTIAL | Sunrise hardcodes 30 days; backend `max_advance_days=60` default; `AvailabilityResponse.days` ignored |
| `allow_public_booking=false` UX | MISMATCH | Backend 422 flattened to 409 SLOT_UNAVAILABLE (`availability.py:133-134`, `booking.py:343-344`); Sunrise tells user "that time was just taken" |
| Confirmation completeness | PARTIAL | No time-of-day displayed; `timezone` mapped but unused |
| Docs consistency | PARTIAL | `ACTUAL_API_CONTRACT.md:82,97-101` and `integration.ts:4-5` still describe legacy redirect; manual PASS rows historical (NOT VERIFIED) |
| Tracking | NOT IMPLEMENTED | No public tracking endpoints; Sunrise has no tracking page and explicit "not available" copy |

## 3. Proposed v1 integration contract (PROPOSED)

```
GET  /api/v1/public/clinics                         -> ClinicDirectoryItem[]
GET  /api/v1/public/clinics/{slug}                  -> ClinicPublic
GET  /api/v1/public/clinics/{slug}/availability     -> AvailabilityResponse
POST /api/v1/public/clinics/{slug}/book             -> PublicBookingConfirmation (201)
POST /api/v1/public/appointments/verification/start -> generic 202 acknowledgment
POST /api/v1/public/appointments/verification/confirm -> tracking token + TTL
GET  /api/v1/public/appointments/track              -> TrackingOut (Bearer tracking token)
POST /api/v1/public/appointments/tracking/revoke    -> {revoked:true}
```

`PublicBookingConfirmation` (proposed; see `01_...`): `reference`, `status`, `start_at`, `end_at?`, `timezone`, `fee_minor`, `currency`, `doctor_name`, `service_name`, `clinic_name`, `instructions?`. No ids, patient object, invoice object or queue object.

`TrackingOut` (proposed; see `03_...`): `reference`, `clinic_name`, `doctor_name`, `service_name`, `start_at`, `timezone`, `appointment_status`, `queue_status`, `payment_status` (small enum), `instructions`. Queue number optional pending owner decision.

**Error contract:** keep `{"error":{"code","message","details"}}`; add explicit documented codes `RATE_LIMITED` (429 + `Retry-After`), `IDEMPOTENCY_MISMATCH`, `SLOT_UNAVAILABLE`, `VALIDATION_ERROR`, `NOT_FOUND`. Do not put raw phone/code/token in details.

## 4. Required Sunrise changes for proposed contract

- `publicApi.ts`: DTOs for `PublicBookingConfirmation` and tracking; map flat `doctor_name`/`service_name`; remove nested response typing; handle 429 and `IDEMPOTENCY_MISMATCH` with recovery (regenerate key after detail edit); keep narrow in-memory mapping.
- `ClinicBookingFlow.tsx`: update confirmation field names; display time-of-day in clinic timezone; optionally use `clinic_name` from response; keep caption "pay at clinic".
- New tracking page only after backend exists: Bearer token in memory only (never localStorage), no reference-only lookup UI, generic errors.
- `integration.ts`/`ACTUAL_API_CONTRACT.md`: remove stale redirect wording and unused exports.

## 5. Reuse contract for future clinics (CONFIRMED capability + PROPOSED guardrails)

Another clinic website can integrate by setting `VITE_CLINICFLOW_API_URL` and its own slug; no backend logic duplication is needed because all rules are server-side. To keep it safe: publish this contract as a versioned document; require HTTPS; require an idempotency key on writes; never expose full `AppointmentOut`; treat rate limits/tracking as shared backend services. **Do not make any endpoint Sunrise-specific** — grep confirms no Sunrise literals in backend app source outside seed data (`cli.py`).

## 6. Acceptance criteria for multi-clinic integration

- Two independently branded sites can book against distinct slugs with no cross-clinic visibility.
- Sunrise and the second site use the same backend contract with no per-site backend branch.
- Minimal projection contains no PII/invoice/queue/ids.
- Tracking works for a synthetic booking on each clinic with enumeration/brute-force tests passing.
- All error codes documented and consumed consistently by both frontends.
