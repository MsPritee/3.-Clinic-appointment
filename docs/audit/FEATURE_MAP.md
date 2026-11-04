# FEATURE_MAP

This is a baseline mapping of features to files/routes/models/schemas based on inspection.

## Auth
- API: ackend/app/api/v1/auth.py (routes: login, refresh, logout, me, register/patient registration, verify-email, reset/password flows)
- Services: ackend/app/services/auth.py
- Models: ackend/app/models/identity.py (User, PlatformAdmin, AuthSession, AuthToken)
- Schemas: ackend/app/schemas/auth.py
- Security: ackend/app/core/security.py (JWT, password hashing)
- Status: **IMPLEMENTED** (with JWT + refresh cookie, role/clinic access)

## Tenancy / RLS
- Deps: ackend/app/api/deps.py (get_clinic_context, get_clinic_context_with_rls, get_db_with_rls_context, require_roles)
- Services: ackend/app/services/tenancy.py (resolve_clinic, accesses_for_user, is_platform_admin)
- DB: ackend/app/db/session.py (get_db_with_rls, RLSContext), ackend/app/db/rls.py (set_rls_context)
- Middleware: ackend/app/core/rls_middleware.py (stores user_id/clinic_id from path/token in request.state)
- Migrations: ackend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py (infrastructure), ackend/alembic/versions/ec102d445fbc_enable_rls_policies.py (policies + role)
- Tests: ackend/tests/test_rls_corrections.py, ackend/tests/test_rls_enforcement.py, ackend/tests/test_rls_migration.py, ackend/tests/test_security.py
- Status: **PARTIALLY IMPLEMENTED** - Infrastructure + policies exist in migrations and code; enforcement depends on DB (RLS enabled by migration/DBA), session context wiring present.

## Appointments
- API: ackend/app/api/v1/appointments.py
- Services: ackend/app/services/appointments.py (conflict detection, etc.)
- Models: ackend/app/models/appointment.py (Appointment, AppointmentStatusHistory)
- Schemas: ackend/app/schemas/appointment.py
- Status: **IMPLEMENTED**

## Queue
- API: ackend/app/api/v1/queue.py
- Services: ackend/app/services/queue.py
- Models: ackend/app/models/queue.py (QueueEntry)
- Schemas: ackend/app/schemas/queue.py
- Status: **IMPLEMENTED**

## Booking (Public)
- API: ackend/app/api/v1/public.py (public clinic/booking endpoints)
- Services: ackend/app/services/booking.py (if present) - see files; also ackend/app/services/appointments.py handles booking logic
- Frontend: rontend/app/routes/clinic-booking.*, public pages
- Status: **IMPLEMENTED**

## Payments / Billing
- API: ackend/app/api/v1/billing.py
- Services: ackend/app/services/billing.py
- Models: ackend/app/models/billing.py (Invoice, InvoiceItem, Payment, Refund)
- Schemas: ackend/app/schemas/billing.py
- Status: **IMPLEMENTED**

## Reports
- API: ackend/app/api/v1/reports.py
- Services: ackend/app/services/reports.py
- Status: **IMPLEMENTED**

## Catalog/Clinic/Availability
- API: ackend/app/api/v1/catalog.py, pi/v1/clinic.py, pi/v1/availability.py
- Models: ackend/app/models/catalog.py (Doctor, Patient, Service, DoctorSchedule, DoctorService, ScheduleException), ackend/app/models/clinic.py
- Status: **IMPLEMENTED**

## Platform/Admin
- API: ackend/app/api/v1/platform.py
- Services: ackend/app/services/platform.py
- Models: ackend/app/models/identity.py (PlatformAdmin)
- Status: **IMPLEMENTED**

Evidence links: see specific files above and migrations/tests as noted.
