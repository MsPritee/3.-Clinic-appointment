# DYNAMIC_AVAILABILITY_DELAYS_REVIEW

## Controls
- Schedule exceptions: create/delete via /clinics/{clinic_id}/schedule-exceptions (admin only), types leave/closed/extra. Stored in ScheduleException with clinic/doctor/branch/time range/reason. Audit logged (schedule_exception.created/deleted). Doctor can view own exceptions.
- Doctor schedules: CRUD by admin, filtered by clinic/doctor. 
- Availability recalculation: generate_slots reads DoctorSchedule and ScheduleException in real-time (filters by clinic/doctor/branch/date range), applies buffers/min_notice/max_advance/blocked (leave/closed) and adds extra windows. Public and staff availability both use generate_slots.
- Slot recalculation: Booking page uses availability API - changes to schedules/exceptions are reflected on next fetch (no caching noted). Blocked slots not generated.

## Impact analysis
- No explicit "impact analysis" endpoint found in codebase (no list of affected appointments shown before applying). Exceptions/schedules can be created/deleted directly; no automatic cancellation logic present.

## Policy-based action / notifications
- No auto-cancel of existing appointments on leave/closed found. Appointments remain in DB; booking for affected slots blocked by availability. Notifications not automatically sent on schedule changes (no code path observed). Failures wouldn't break core action as it's just CRUD + audit.

## Auditable
- All schedule/exception changes audited with actor, clinic, resource, meta.

## Gaps
- Missing impact analysis (list affected appointments) before applying leave/closed.
- No automatic notifications/policy for handling existing bookings.
- No explicit "mark unavailable/delayed" beyond leave/closed/extra - covered by exceptions.
