# RECEPTION_QUEUE_REVIEW

## Calendar
- Appointments API: routes under /api/v1/clinics/{clinic_id}/appointments with get_clinic_context_with_rls + get_db_with_rls_context; role checks via staff_only/_require_roles_with_rls for sensitive actions. Listing supports filters (date/doctor/patient/status/search). Clinic-scoped by context + RLS.
- Frontend: appointments/diary pages exist (app/appointments) with clinic context.

## Queue
- Backend: GET /api/v1/clinics/{clinic_id}/queue (roles admin/receptionist/doctor), POST /api/v1/clinics/{clinic_id}/queue/{entry_id}/{action} (call/start/done/skip). States enforced by QUEUE_TRANSITIONS; doctor can only act on their own entries. Updates appointment status/history/audit/notifications as appropriate. Clinic-scoped by context + RLS.
- Frontend: Queue page shows waiting/called/in_progress, actions call/start/done/skip, auto-refresh 20s, filters by doctor/date.

## Public queue view
- No public queue endpoint found. Queue is under clinic-scoped authenticated routes only. No PII leakage on public displays.

## Consistency / isolation
- All queue operations use get_queue_entry filtered by clinic_id and context validation; doctor restricted to own entries. RLS policies apply to queue_entries. Refresh handled by refetch intervals/query invalidation.
