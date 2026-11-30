# 01 — Public API Contract Changes

## Old contract (legacy, preserved)
`POST /api/v1/public/clinics/{slug}/book` — request `PublicBookingRequest` (`doctor_id`, `service_id`, `start_at`, `patient_name`, `phone`, `email?`, `idempotency_key?`), response **201 `AppointmentOut`** — 19 top-level model fields (earlier audit counted 20/46 including nested objects), including `patient` (PII), `invoice`, `queue`, `id`, `clinic_id`, doctor/service/branch ids, `source`, `rescheduled_count`, `created_at`.

## New contract (additive)
`POST /api/v2/public/clinics/{slug}/book` — same request schema and status code, response **201 `PublicBookingConfirmation`**:

```json
{
  "reference": "APT-000167",
  "status": "confirmed",
  "start_at": "2026-11-19T10:30:00+05:30",
  "end_at": "2026-11-19T11:00:00+05:30",
  "timezone": "Asia/Kolkata",
  "fee_minor": 50000,
  "currency": "INR",
  "doctor_name": "Dr. Meera Rao",
  "service_name": "General Consultation",
  "clinic_name": "Sunrise Family Clinic"
}
```

Excluded: patient profile/PII, all internal UUIDs, invoice object, queue object, branch metadata, staff metadata, source/history fields. `instructions` was intentionally omitted — no existing supported source provides it, and inventing copy is out of scope.

## Values sourced from
- `reference/status/start_at/end_at/timezone/fee_minor/currency/doctor_name/service_name` — from the `AppointmentOut` returned by the persisted `create_booking` result (post-commit reload).
- `clinic_name` — from the server-resolved `PublicClinic` (never from request input).

## Verification
- New backend tests in `backend/tests/test_phase1_public_booking_v2.py` assert the exact field set, absence of forbidden fields, correct values, replay stability, mismatch handling, v1 compatibility and receptionist visibility.
- DB execution BLOCKED; collection only (6 tests).
