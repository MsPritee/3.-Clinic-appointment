# PHASE01_FINDINGS

## Confirmed (from inspection)
- **AuthN/Z**: Passwords hashed via pwdlib (argon2 recommended). JWT access tokens with HS256, jti/exp/iat; refresh tokens stored as hash in DB (auth_sessions), httpOnly cookie set via set_refresh_cookie (HttpOnly, Secure from settings, SameSite from settings, path /api/v1/auth). Trusted origin check on refresh/logout. Server-side authZ via deps (get_current_user, get_clinic_context/resolve_clinic, require_roles). UI hiding not relied on.
- **Tenancy**: All tenant-scoped routes use get_clinic_context_with_rls + get_db_with_rls_context pattern (appointments/queue/billing/catalog/availability etc.). resolve_clinic validates active membership, clinic status, role profiles - no default to first clinic. request.state set after validation.
- **RLS**: Functions app.current_user_id()/app.current_clinic_id() created. Policies cover all 26 tables listed, mostly fail-closed (clinic_id NOT NULL checks). Users restricted to self. Role clinicflow_app created/granted with least privilege. set_config used with is_local/transaction begin in session.py.
- **Separation**: Runtime role separated from migration (role granted to runtime). No BYPASSRLS found.

## Defects / gaps (minimal fix ideas, evidence)
1. **RLS not enforced by default / middleware not wired** (Medium) - RLSContextMiddleware exists but not added to app middleware stack in main.py; enforcement relies on using get_db_with_rls_context and DB having RLS enabled. Evidence: main.py has no RLSContextMiddleware import/add_middleware; rls_middleware.py present. Fix: add middleware or ensure all tenant paths use deps (deps are used) - document requirement.
2. **FORCE RLS missing** (Medium) - Migration enables RLS but doesn't FORCE; table owners can bypass RLS. Script comment mentions FORCE but SQL not shown as FORCE. Evidence: ec102d445fbc_enable_rls_policies.py does ALTER TABLE ... ENABLE ROW LEVEL SECURITY; without FORCE; scripts/enable_rls.sql comment says FORCE but actual statements same. Fix: add FORCE ROW LEVEL SECURITY in migration and script.
3. **Platform admin policy asymmetry** (Low/Medium) - platform_admin_isolation only allows self (user_id = app.current_user_id()); platform admin operations may need to access all clinics. Evidence: migration policy restricts to self; get_platform_admin uses regular get_db() and checks platform_admins table separately. Need to confirm platform admin endpoints don't rely on RLS bypass - if they need cross-tenant access, they must use privileged role or specific policies. Fix: clarify/document or add policy if needed.
4. **Audit logs policy** (Low) - has platform admin branch querying platform_admins inside policy; could be expensive/recursive concerns noted in tests? tests say fixed to avoid recursion for platform_admins table itself; audit policy does EXISTS platform_admins - acceptable if careful. Evidence: ec102d445fbc line ~502-520.
5. **Idempotency scope format** (Low) - depends on scope column format; must be enforced by app. Evidence: policy checks string prefixes.
6. **Environment-dependent tests** (Info) - many RLS tests skip without flags/DB; full suite timed out. Evidence: TEST_BASELINE.

## Static vs DB-dependent (re-read test_rls_corrections.py)
Static checks: verify source contains set_config (not parameterized SET LOCAL), db.begin() present, _validate_role_name exists, role validation regex/ValueError, downgrade warnings, all policies target clinicflow_app, WITH CHECK present for tenant policies (except users_read_self), no users_select_all, platform_admin policy uses direct user_id check (no FROM platform_admins in policy text), idempotency uses scope/user:/clinic:/global, migration checks information_schema.tables and lists all tables. These are static string checks. DB-dependent: actual RLS enforcement, role grants, transaction behavior in real Postgres - require running DB.

## Verification status
- Negative cross-tenant tests: **NOT RUN** (no running Postgres/daemon in environment). Plan created in NEGATIVE_CROSS_TENANT_TEST_PLAN.md.
- Role test (clinicflow_app vs privileged): **NOT RUN** (blocked).
- NULL context test: **NOT RUN** (blocked).

## Exit
Only defects/fixes proposed, no changes made.
