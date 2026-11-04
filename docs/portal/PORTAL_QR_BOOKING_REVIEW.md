# PORTAL_QR_BOOKING_REVIEW

## Public route /book/{clinic-slug}
- Backend: GET /api/v1/public/clinics/{slug} returns clinic details (only active clinics via get_public_clinic). POST /api/v1/public/clinics/{slug}/book creates booking. No staff data leaked (queries filtered to active doctors/services/branches).
- Frontend: ClinicBooking page at /src/pages/public/ClinicBooking.tsx loads clinic by slug, shows booking flow. Route registered in frontend router (implied by file location).
- Scoped to clinic only - all queries in public endpoints use clinic from get_public_clinic and pass clinic to services.

## Slots
- Pulled via generate_slots with public=True; checks allow_public_booking in clinic settings. Respects working hours (schedules), exceptions (leave/closed/extra), buffers, min_notice, max_advance_days, granularity. Blocks expired (min_start = now + min_notice) and claimed (occupied by active appointments, buffers applied). Uses exclude_appointment_id not needed for new booking. Timezone handled.

## Minimal PII
- PublicBookingRequest collects patient_name, phone, email (optional). find_or_create_patient creates/finds patient with minimal fields. No sensitive medical history collected in public booking flow.

## Anti-abuse
- Idempotency key generated client-side (crypto.randomUUID()) passed as idempotency_key; backend stores in IdempotencyKey with scope booking:{clinic.id} and request hash, prevents duplicates with same key different request or returns existing. Double-submit protected by idempotency + DB constraint.
- Rate limiting exists in app (RateLimitMiddleware in production) but public endpoints use get_db() (not RLS context) - rate limiting is global/middleware level.
- Validation on client and server.

## QR
- Stable slug used in URLs (/public/clinics/{slug}, frontend route by slug). QR codes would point to /{slug}/book or similar frontend route - slug is stable identifier. Resolution correct via get_public_clinic (active only).

## Mobile UX
- Frontend is responsive (Tailwind), multi-step flow, validation/errors shown via toast/formError. Basic validation present.

## Gaps/notes
- Public booking uses get_db() (no RLS context) - acceptable for public endpoints as per deps notes.
- Email optional; phone required. 
- No explicit CAPTCHA visible in codebase - not implemented, noted as consideration.
- No per-IP/sliding window throttling specific to booking visible in code reviewed (middleware is general).
