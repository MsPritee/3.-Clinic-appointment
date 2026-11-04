# SCHEDULING_RULES

## Models/schemas
- DoctorSchedule, ScheduleException in models/scheduling.py/catalog? (models/scheduling.py exists). Appointment has occupied_start_at/occupied_end_at, clinic_id/doctor_id/patient_id/service_id/branch_id with composite FKs enforcing same clinic. Status enum has booked/confirmed/checked_in/in_progress/completed/cancelled/no_show (see enums). 
- Timezone: clinic.timezone used; availability uses combine_local/to_local/local_date/utcnow; slots stored as UTC in DB (DateTime(timezone=True)).
- Working hours/breaks/leaves: DoctorSchedule defines working windows per weekday with effective dates; ScheduleException with types leave/closed/extra handled in generate_slots (blocked for leave/closed, extra added as windows).
- Buffers: ClinicSettings buffer_before_minutes/buffer_after_minutes applied to occupied range; slots filtered against occupied (candidate_start = slot_start - buffer_before, candidate_end = slot_end + buffer_after).
- Rules: slot_granularity >=5, min_notice_minutes, max_advance_days, allow_public_booking, booking windows enforced server-side.

## Overlap prevention
- Service-level: generate_slots checks occupied/blocked against candidate with buffers; excludes appointment being rescheduled.
- DB-level: EXCLUDE constraint on appointments (clinic_id, doctor_id, tstzrange(occupied_start_at,occupied_end_at,'[)')) WITH && WHERE status IN ('confirmed','checked_in','in_progress') AND source <> 'walk_in' (created in initial schema). Walk-ins excluded from constraint (handled differently).
- IntegrityError (sqlstate 23P01) caught in create_booking and reschedule_appointment and converted to ConflictError SLOT_UNAVAILABLE.
- Check constraints: end_at > start_at, occupied_end_at > occupied_start_at, fee_minor >= 0.

## Concurrency
- Bookable slot validated via generate_slots (read-modify under transaction) but final protection is DB EXCLUDE constraint + IntegrityError handling. Transaction commit happens after flush/constraints; concurrent requests can both pass validation then one fails on constraint -> mapped to ConflictError. This is standard for this setup.
- Idempotency keys for booking prevent duplicate creation with same request hash.
- Counters use next_counter/next_reference (separate mechanism).

## State machine
- bookable actions/statuses: confirmed (initial), checked_in, in_progress, completed, cancelled, no_show. 
- Allowed transitions (change_status): check_in (confirmed -> checked_in, roles admin/receptionist), start (checked_in -> in_progress, admin/receptionist/doctor), complete (in_progress -> completed, admin/doctor), no_show (confirmed/checked_in -> no_show, admin/receptionist/doctor). Reschedule only confirmed. Cancel allowed for confirmed/checked_in with role/window rules (patients blocked if checked_in). Walk-in creates checked_in directly.
- History recorded via _add_history for all transitions; audit logs written.

## Reschedule/cancel
- Reschedule: only confirmed, patient has cutoff, validates new slot (excluding current appointment), updates times/occupied/branch/rescheduled_count, history entry, commit with IntegrityError handling. Availability freed implicitly by removing old slot from occupied check (exclude_appointment_id) and new slot validated.
- Cancel: confirmed/checked_in; patient cutoff and cannot cancel checked_in; sets cancelled_reason, voids unpaid/partial invoice, skips waiting/called queue entry, history/audit/notifications.

## Multi-clinic doctors
- Doctor/Patient/Service scoped by clinic_id; composite FKs enforce same clinic; resolve_service filters by clinic_id; appointments filtered by clinic_id; RLS also enforces tenant isolation. No cross-tenant bleed.
