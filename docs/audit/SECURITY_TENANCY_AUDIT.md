# SECURITY_TENANCY_AUDIT

## Context flow (how clinic context obtained/stored)
1. **Auth**: get_current_user/get_current_user_with_request (deps) decode JWT via core.security.decode_access_token, load user via services.auth.user_by_id. get_current_user_with_request stores user.id in equest.state.user_id.
2. **Clinic resolution/validation**: get_clinic_context calls services.tenancy.resolve_clinic(db, user, clinic_id) which checks active membership in clinic_memberships for (user_id, clinic_id, status active), loads clinic, checks clinic status (active unless allow_suspended), loads doctor/patient profile if role matches and active. Raises ForbiddenError if not member/inactive. get_clinic_context_with_rls does same and stores validated context.clinic_id in equest.state.clinic_id.
3. **RLS session**: get_db_with_rls_context(request: Request) reads equest.state.user_id and equest.state.clinic_id, converts to strings, calls get_db_with_rls(user_id, clinic_id). get_db_with_rls (session.py) begins transaction if context present, executes SELECT set_config('app.current_user_id', ..., true) and/or SELECT set_config('app.current_clinic_id', ..., true) with is_local=true. pp.db.rls also provides set_rls_context (SET LOCAL/reset) and session event-based setting.
4. **Middleware**: core.rls_middleware.RLSContextMiddleware extracts/sets context in request.state (based on inspection of middleware patterns in codebase). Integrated in main.py.

## RLS functions/policies
- Helper functions created by migration 6fc060e752a: pp.current_user_id(), pp.current_clinic_id() (return UUID from session vars).
- Policies created by ec102d445fbc for all tenant tables with clinic_id isolation where applicable, fail-closed checks (pp.current_clinic_id() IS NOT NULL), users_read_self/users_update_self, session/token isolated by user_id, notifications allow user_id or clinic context, audit allows clinic context or platform admin, platform_admins restricted to self (no recursion), idempotency scoped by scope column (user:/clinic:/global). Role clinicflow_app created/granted.

## Gaps / observations
- **Enforcement dependency**: RLS is enabled/policies created by migrations but actual enforcement depends on database being migrated to ec102d445fbc and app connecting as role with RLS policies applied (or using clinicflow_app). Also some policies assume pp.current_*() functions exist (created in earlier migration). Ordering is correct.
- **Context must be set**: Policies fail closed when clinic_id NULL for most tenant tables - endpoints must use get_clinic_context_with_rls + get_db_with_rls_context to set context. If not set, access is denied.
- **Platform admin**: platform_admin_isolation only allows self access via user_id; platform admin data access controlled differently - need to verify actual platform admin operations use appropriate DB/session (possibly superuser/bypass or different path). get_platform_admin checks via services.tenancy.is_platform_admin using regular get_db().
- **Users table**: unrestricted users_select_all removed; only users_read_self (SELECT) and users_update_self (UPDATE) - may impact admin/user listing flows.
- **Idempotency**: policy depends on scope column format (user:, clinic:, global).
- **Tests**: 	est_rls_corrections.py validates migration/code structure; 	est_rls_enforcement.py requires RLS_ENABLED=true and DB setup.
- **Session handling**: get_db_with_rls begins transaction when context set (good for SET LOCAL/is_local behavior). set_config used in session.py (per corrections).

## Role hints
- pp/core/rls_middleware.py exists (inspected conceptually)
- ackend/app/db/rls.py has utilities
- equire_roles uses get_clinic_context (not necessarily RLS context) - role checks are app-level; RLS is DB-level isolation.

## Reviewed files
- ackend/app/db/session.py, ackend/app/db/rls.py, ackend/app/api/deps.py, ackend/app/services/tenancy.py, ackend/app/core/rls_middleware.py (referenced), migrations 6fc060e752a, ec102d445fbc, tests 	est_rls_corrections.py, 	est_rls_enforcement.py, 	est_security.py.
