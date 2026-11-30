# 01 — Public Booking API Assessment (current implementation)

Evidence statuses: CONFIRMED (current source), PARTIALLY VERIFIED (logic confirmed, not executed), NOT VERIFIED (historical claim not re-run), NOT IMPLEMENTED (absent).

Repos:
- **ClinicFlow:** `...\Samples\3. Clinic appointment\CA v1`
- **Sunrise standalone:** `...\Samples\3. Clinic appointment\Standalone clinic\Clinic 1` (not a Git repository; no branch/HEAD/status available)

---

## 1. Verified public API routes (CONFIRMED)

Router `public = APIRouter(prefix="/public")` at `backend/app/api/v1/public.py:28`, mounted under `/api/v1` (`api/router.py:18,21`).

| Route | Handler | Dependency | Request/Response | Evidence |
|---|---|---|---|---|
| `GET /api/v1/public/clinics` | `list_public_clinics` 97–125 | `get_anonymous_request_db` 99 | `list[ClinicDirectoryItem]`; definer `app.public_clinic_directory()` at 108 | CONFIRMED |
| `GET /api/v1/public/clinics/{slug}` | `get_clinic` 128–132 → `_clinic_public` 31–94 | anonymous DB 130; `get_public_clinic` definer `app.public_clinic_profile` | `ClinicPublic` (branding, branches, services, doctors) | CONFIRMED |
| `GET /api/v1/public/clinics/{slug}/availability` | `availability` 135–162 | anonymous DB 143 | query `doctor_id`, `service_id` required; `from_date`, `to_date`, `branch_id` optional; `generate_slots(public=True)` 146–155; response `AvailabilityResponse` | CONFIRMED |
| `POST /api/v1/public/clinics/{slug}/book` | `book` 165–198 | anonymous DB 173 | `PublicBookingRequest` body; response `AppointmentOut`, 201 | CONFIRMED |

Anonymous DB: `deps.py:244-251` → `create_request_session()` with no token/membership/identity context. Tenant resolved server-side via definer active-clinic lookup + `set_clinic_context` (`tenancy.py:90-128`). No `clinic_id` accepted from browser.

Booking chain: resolve clinic → `validate_phone_for_clinic` (INR-only strict regex, `patients.py:27-37`) → `find_or_create_patient` (no `user` arg → `user_id=NULL`) → `create_booking(source=online, actor_user_id=None, idempotency_key=body, public=True)` (`public.py:175-198`). Same backend `create_booking`/`bookable_slot` as staff bookings (`booking.py:304`, `availability.py:119-302`), so booking rules are shared, not duplicated.

## 2. Complete response field inventory — `AppointmentOut` (CONFIRMED)

`schemas/appointment.py:45-64`; built by `appointment_out()` in `services/serializers.py:41-95`. **46 named fields** (20 top-level + 26 nested).

| Field(s) | Line(s) | Classification |
|---|---|---|
| `reference` | appointment.py:47 | **REQUIRED** for patient confirmation |
| `start_at` | 49 | **REQUIRED** (ISO-8601 clinic-local aware) |
| `status` | 51 | **REQUIRED** (`"confirmed"`) |
| `fee_minor`, `currency` | 53–54 | **REQUIRED** (desk payment copy) |
| `timezone` | 58 | **REQUIRED** for correct date/time rendering |
| `doctor.display_name` | 10–13 | **REQUIRED** (Sunrise uses only this) |
| `service.name` | 16–21 | **REQUIRED** (Sunrise uses only this) |
| `end_at` | 50 | Useful but unnecessary (would enable time-of-day display) |
| `doctor.specialty`, `service.duration_minutes`, `service.price_minor`, `branch.name` | 13,19,20,24–26 | Useful but unnecessary |
| `source`, `rescheduled_count`, `cancelled_reason`, `created_at` | 52,55–57 | Internal/staff metadata — unnecessary |
| `id`, `clinic_id`, `doctor.id`, `service.id`, `branch.id` | 46,48,11,17,25 | Internal DB identifiers — exclude |
| `patient` (id, patient_number, full_name, phone, email, date_of_birth) | 59; `schemas/catalog.py:109-115` | **Sensitive PII** — exclude (6 fields) |
| `invoice` (id, invoice_number, total_minor, currency, status, paid_minor, balance_minor) | 63; appointment.py:29–36 | **Internal invoice/payment** — exclude (7 fields) |
| `queue` (id, queue_number, status) | 64; appointment.py:39–42 | **Internal queue/staff** — exclude (3 fields) |

On a fresh public booking `queue` is null; the other 43 values are populated. **Sunrise consumes only 8 fields** (`publicApi.ts:170-179,184-194`): `reference`, `status`, `start_at`, `timezone`, `fee_minor`, `currency`, `doctor.display_name`, `service.name`. The other 38 are discarded client-side — which does not remove backend exposure.

## 3. Minimal public confirmation schema (PROPOSED only)

`PublicBookingConfirmation`:

```
reference:        str            # "APT-000167"
status:           str            # "confirmed" (literal at creation, enums.py:29)
start_at:         datetime       # ISO-8601, clinic-local aware
end_at:           datetime|None  # optional; enables accurate time-of-day display
timezone:         str            # clinic timezone
fee_minor:        int
currency:         str
doctor_name:      str            # flattened from doctor.display_name
service_name:     str            # flattened from service.name
clinic_name:      str            # from resolved clinic (Sunrise currently takes it from profile)
instructions:     str|None       # optional static patient guidance
```

Excludes all UUIDs, whole `patient`/`invoice`/`queue` objects, `source`, `rescheduled_count`, `cancelled_reason`, `created_at`, `branch`, `specialty`, `duration_minutes`, duplicate `price_minor`/`currency`. This closes audit GAP-01/SC-03 and preserves everything Sunrise renders. `status="confirmed"` and ISO `start_at` keep the current UI logic intact.

## 4. Sunrise client contract (CONFIRMED)

- Request built at `ClinicBookingFlow.tsx:170-178` → `submitPublicBooking` (`publicApi.ts:61-69,179-194`): `doctor_id`, `service_id`, `start_at` verbatim from slot, `patient_name`, `phone`, `email|null`, `idempotency_key: idempotencyKey.current`. Body-field idempotency, no header — aligned with backend `PublicBookingRequest.idempotency_key` (`appointment.py:86`).
- Error envelope `{"error":{"code","message","details"}}` matches `main.py:105-130` ↔ `publicApi.ts:132-142`. Only `SLOT_UNAVAILABLE` is handled semantically (`ClinicBookingFlow.tsx:183-187`); all other codes fall back to generic text (line 189/463).
- Idempotency key generated once at mount (`ClinicBookingFlow.tsx:77`) and regenerated **only on slot selection** (146); resent unchanged on retry. Editing name/phone after slot selection keeps the key → backend `409 IDEMPOTENCY_MISMATCH` (`booking.py:247-251`) with no UI recovery — PARTIALLY VERIFIED by code logic.
- Tenant slug from `VITE_CLINICFLOW_TENANT_SLUG` → legacy URL `/c/<slug>` → `'sunrise'` default (`integration.ts:11-25`); no clinic UUID sent. Server-side definer resolution; unknown/suspended slug → generic 404 (`tenancy.py:106-107`).
- Confirmation is step 7 inside `ClinicBookingFlow.tsx:430-455`, not a separate route. Uses `startAt.slice(0,10)` only — **time of day not displayed**; `timezone` mapped but unused. Static copy at 448 says secure tracking is unavailable.
- Frontend assumptions: 30-day date horizon hardcoded (`ClinicBookingFlow.tsx:38-39`) while backend default `max_advance_days=60` (`availability.py:52`); Indian mobile regex applied unconditionally (44–49,156) while backend applies INR-only (`patients.py:29`). Both are stricter client assumptions.
- Stale docs: `ACTUAL_API_CONTRACT.md:82,97-101` says "will redirect, will not call API directly" — contradicted by current code; `integration.ts:4-5` still says "site never calls the API" with unused `clinicflowBookingUrl`/`isClinicFlowEnabled` (49–56). Historical manual PASS rows are NOT VERIFIED (not re-run).

## 5. Frontend changes required if the backend contract changes (PROPOSED)

All consumers confined to two files:
- `Clinic 1/src/services/clinicflow/publicApi.ts`: `ConfirmedBooking` interface 72–82; raw response typing 170–179; mapping 184–194 (flatten doctor/service; replace `clinicName: ''` at 193).
- `Clinic 1/src/components/booking/ClinicBookingFlow.tsx`: line 179 `setConfirmation({...result, clinicName: clinic.name})`; confirmation block 435–445 (field renames; consider showing time from `end_at`).

No other component reads these fields; demo wizard (`BookingWizard.tsx`, `appointmentService.ts`, `mockBookingAdapter.ts`) unaffected. Backend: `response_model` at `public.py:167` + a new schema/serializer mapping; staff `AppointmentOut` consumers unchanged. Breaking change for other callers → owner approval required.

## 6. Staff visibility (CONFIRMED)

Public bookings write normal `Appointment` rows with `clinic_id`, `status=confirmed`, `source=online`, `created_by_user_id=None` (`booking.py:350-366`, commit 437). Reception finds them via clinic-scoped `list_appointments` (`booking.py:770-846`; search over reference/patient name/phone at 806-814) — historical test `test_public_booking_workflow.py:63-90` (not re-run). In-app staff notification inserted synchronously by `notify_staff` (admins + receptionists only, `notifications.py:463-497,507-535`); **doctors are not notified** (NOT IMPLEMENTED). Patient email may be blocked by the worker defect (workstream G), but the staff in-app row is committed and unaffected.

## 7. Confirmed gaps specific to this workstream

| ID | Priority | Finding |
|---|---|---|
| PUB-01 | P1 | 46-field response vs 8 fields used; PII/invoice/queue/UUID exposure — GAP-01/SC-03 |
| PUB-02 | P2 | Frontend error handling covers only `SLOT_UNAVAILABLE`; `VALIDATION_ERROR`/`IDEMPOTENCY_MISMATCH` generic |
| PUB-03 | P2 | Frontend INR regex unconditional vs backend INR-only |
| PUB-04 | P3 | 30-day frontend horizon vs backend 60-day config; `AvailabilityResponse.days` ignored |
| PUB-05 | P3 | Confirmation omits time of day; status of stale docs/legacy redirect config |
| PUB-06 | P2 | Doctors not notified of new bookings |
