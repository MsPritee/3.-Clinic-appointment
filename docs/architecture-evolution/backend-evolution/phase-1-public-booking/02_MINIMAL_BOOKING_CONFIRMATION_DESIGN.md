# 02 — Minimal Booking Confirmation Design

Schema: `backend/app/schemas/appointment.py::PublicBookingConfirmation` (Pydantic `BaseModel`). Builder: `backend/app/services/public_bookings.py::public_booking_confirmation(result, clinic)`.

| Field | Source | Why included |
|---|---|---|
| reference | result.reference | patient quotes it at reception |
| status | result.status | confirmed at creation |
| start_at / end_at | result.start_at / end_at | date and time display |
| timezone | result.timezone | correct local rendering |
| fee_minor / currency | result.fee_minor / currency | "pay at clinic" amount |
| doctor_name | result.doctor.display_name | human-readable doctor |
| service_name | result.service.name | human-readable service |
| clinic_name | server-resolved clinic.name | branded confirmation |

Design rules applied:
- No frontend-supplied value is echoed into the confirmation.
- No nested objects that could grow to include PII or financial/queue detail.
- No UUIDs exposed.
- Reuses existing booking result rather than re-querying or re-deriving values.
- v1 `AppointmentOut` remains available and unchanged for existing consumers.

Mermaid: `diagrams/phase1_public_booking_flow.mmd`.
