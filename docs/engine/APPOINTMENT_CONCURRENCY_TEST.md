# APPOINTMENT_CONCURRENCY_TEST

## Goal
Verify two parallel requests for the same slot -> exactly one success (concurrency control).

## Mechanisms in place
- Application validation via generate_slots/bookable_slot (reads schedules/exceptions/occupied) - not sufficient alone under concurrency.
- DB constraint: EXCLUDE USING gist on (clinic_id, doctor_id, tstzrange(occupied_start_at,occupied_end_at,'[)')) WHERE status IN ('confirmed','checked_in','in_progress') AND source <> 'walk_in' (from initial schema). Walk-ins excluded.
- Service handles IntegrityError with sqlstate 23P01 and maps to ConflictError SLOT_UNAVAILABLE.
- Idempotency for booking prevents duplicates with same key/hash.
- Transactions: booking does flush then commit; constraint checked at commit/insert time.

## Test plan (real Postgres required)
1. Setup: clinic, doctor, service, patient, working hours. Ensure slot free.
2. Open two parallel transactions/requests (e.g., httpx.AsyncClient with asyncio.gather or two psql sessions) calling create_booking for same (doctor_id, service_id, start_at, patient).
3. Expect exactly one 201/AppointmentOut, other gets ConflictError SLOT_UNAVAILABLE (or 409) with message about slot taken.
4. Verify only one appointment exists for that slot/occupied range.
5. Test reschedule concurrency similarly (exclude current appointment).
6. Test with buffers (occupied ranges overlap).
7. Verify walk-in not affected by this EXCLUDE (as per WHERE clause).

## Execution
- Blocked in current environment (no running Postgres). Plan documented for execution on disposable Postgres with RLS enabled and app using RLS context.
