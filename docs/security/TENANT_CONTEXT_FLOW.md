# TENANT_CONTEXT_FLOW

## Dependency order (FastAPI)
For tenant-scoped endpoints (typical pattern in appointments/queue/billing/catalog/availability):
1. Route depends on get_clinic_context_with_rls(clinic_id, user=Depends(get_current_user_with_request), db=Depends(get_db), request=Depends())
   - get_current_user_with_request validates JWT via decode_access_token, loads user via user_by_id(db, user_id), sets equest.state.user_id = user.id if request present.
   - get_clinic_context_with_rls calls esolve_clinic(db, user, clinic_id) which: loads active ClinicMembership for (user_id, clinic_id, status active) with clinic joined; if missing -> ForbiddenError; checks clinic.status active unless allow_suspended -> ForbiddenError; loads doctor/patient profile if role matches and active -> ForbiddenError if missing. Returns ClinicContext. Then sets equest.state.clinic_id = context.clinic_id.
2. Route depends on db: Session = Depends(get_db_with_rls_context(request))
   - Reads equest.state.user_id, equest.state.clinic_id (from above). Converts to strings. Calls get_db_with_rls(user_id=user_id_str, clinic_id=clinic_id_str).
3. get_db_with_rls (app/db/session.py): creates session via SessionLocal(); if user_id or clinic_id present, calls db.begin(), then db.execute(text(""SELECT set_config('app.current_user_id', :user_id, true)"")) and/or same for clinic_id with is_local=true. Yields session; finally closes.

## Validation
- Membership validated server-side in esolve_clinic (not trusting clinic_id from client without membership check).
- Clinic status checked.
- Role-specific profiles validated (doctor/patient).
- JWT validated in auth dependency; user loaded from DB.
- No default to "first clinic".

## DB binding / transaction scope
- Context set via set_config(..., true) which is equivalent to SET LOCAL (transaction-scoped). get_db_with_rls explicitly begins transaction when context is set.
- Alternative in pp/db/rls.py: set_rls_context uses SET LOCAL and RESET on exit (transaction-scoped). Also has event-based set_rls_on_session. The request path in deps uses session.get_db_with_rls + set_config with transaction begin.

## Middleware
- RLSContextMiddleware extracts clinic_id from path /api/v1/clinics/{clinic_id}/... if not in request.state (defensive). Not added to middleware stack in main.py currently? (checked main.py - no RLSContextMiddleware added). Context is primarily set by deps.

## Fail-closed
- Policies for most tenant tables require pp.current_clinic_id() IS NOT NULL AND match clinic_id -> queries return no rows if context missing. Users table restricted to self. Audit has platform admin branch but still requires context/conditions.
