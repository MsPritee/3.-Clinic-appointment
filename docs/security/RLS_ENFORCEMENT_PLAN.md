# RLS_ENFORCEMENT_PLAN

**Status:** decision confirmed against a real PostgreSQL instance (2026-10-28).
Evidence: `docs/security/P0A_P0B_EXECUTION_REPORT.md`, `docs/security/NEGATIVE_CROSS_TENANT_RESULTS.md`.

> **Phase A correction (2026-10-28):** the `get_clinic_context_with_rls` +
> `get_db_with_rls_context` path described below is **not functional as written**. Phase A found
> that `get_db_with_rls_context` returns the *generator* from `get_db_with_rls()` rather than a
> `Session`, and that `resolve_clinic`/`user_by_id` run on a separate no-context session. Under the
> runtime role those checks see zero rows. See
> `docs/security/RLS_HARDENING_DESIGN.md` §B1 for the corrected single-session design. The rest of
> this document remains valid as the record of the DB-level evidence.


## P0-A2: Wiring decision — `Depends enforced` (primary)

| Option | Verdict |
|---|---|
| `RLSContextMiddleware` in `backend/app/main.py` | **Not used.** The middleware exists (`backend/app/core/rls_middleware.py`) but is not registered in `app/main.py`. It extracts `clinic_id` from the path *without* membership validation, so it must not be the only mechanism. |
| `get_clinic_context_with_rls` + `get_db_with_rls_context` | **Intended path, currently non-functional** (see Phase A correction above). Once fixed, this is the enforcement path for clinic-scoped routes. |

How the context flows:

1. JWT is validated; `get_current_user_with_request` stores `request.state.user_id`.
2. `get_clinic_context_with_rls` runs `resolve_clinic(db, user, clinic_id)` (membership, status and role checks) and only then sets `request.state.clinic_id`.
3. `get_db_with_rls_context` reads `request.state.user_id/clinic_id` and calls `get_db_with_rls()`.
4. `get_db_with_rls()` opens a transaction and runs `SELECT set_config('app.current_user_id'|'app.current_clinic_id', :v, true)` (`is_local = true`, transaction-scoped).
5. RLS policies read `app.current_user_id()` / `app.current_clinic_id()`.

Ordering requirement: every route must declare the `context` dependency **before** the
`db` dependency. Static review of all clinic-scoped routes shows this holds (the `*_rls`
role helpers themselves depend on `get_clinic_context_with_rls`).

Risks of this choice (verified, not theoretical):

* **Convention, not invariant.** A future route that uses `get_db_with_rls_context` without
  the context dependency, or declares the parameters in the wrong order, fails closed
  (0 rows) rather than leaking — but it breaks the feature.
* **Forged context is trusted by the DB.** With `app.current_clinic_id` set to another clinic,
  RLS returns that clinic's rows (verified). Membership validation in `resolve_clinic` is
  therefore load-bearing; DB policies alone do not prove application isolation.
* **Auth and platform-admin paths do not set context.** Verified that `SELECT count(*) FROM
  users` with no context returns `0`, and a platform admin sees `0` clinics. These paths need
  an explicit, reviewed privileged design before RLS can be enabled in production.
* **Connection pool safety:** verified that `set_config(..., true)` is cleared after both
  `COMMIT` and `ROLLBACK`; no cross-request leakage observed.

## P0-A3: FORCE ROW LEVEL SECURITY — recommended, not applied

Observed on the disposable DB: `ENABLE ROW LEVEL SECURITY` is applied to all 26 tenant tables;
`relforcerowsecurity = false` on every table, and all tables are owned by the migration role.

Consequence: any role that owns the tables bypasses all policies. A single-role deployment
(same role for migrations and runtime) would silently disable tenant isolation.

Recommendation (requires approval; not done here):

1. Run the app as a non-owner role, then add a reviewed migration setting
   `ALTER TABLE <t> FORCE ROW LEVEL SECURITY` for every tenant table.
2. Verify with the P0-B suite before/after, including a table-owner control query.
3. Keep the downgrade note: dropping RLS in production is a destructive operation.

## P0-A4: Role separation — verified with one important caveat

| Role | Attributes observed | Purpose |
|---|---|---|
| `clinicflow_app` | NOLOGIN, NOSUPERUSER, NOBYPASSRLS, NOCREATEROLE | policy target (27 policies) |
| `clinicflow_test_admin` | SUPERUSER, BYPASSRLS | migrations/seed (test only) |
| `clinicflow_rls_runtime` | NOSUPERUSER, NOBYPASSRLS, member of `clinicflow_app` | runtime (test only) |

**Caveat:** the migration grants `clinicflow_app` to the role derived from `DATABASE_URL`
(or `DATABASE_RUNTIME_ROLE`, default `clinicflow`). Running migrations as the admin role
granted the restricted role to the admin; the runtime role received no membership and got
`permission denied for table …` until granted manually for testing. In production,
`DATABASE_RUNTIME_ROLE` must be set explicitly and membership verified; otherwise RLS is
either not applied (no membership) or bypassed (owner role).

Test-only deviation: the runtime role was temporarily granted `CREATEROLE`/`CREATEDB` while
preparing the disposable DB. Production runtime must have neither, and must not own tables.

## Verification status

| Item | Status |
|---|---|
| Disposable DB + migration to `ec102d445fbc` | VERIFIED |
| RLS enabled / policies target restricted role | VERIFIED |
| Cross-tenant read/write/delete/insert | VERIFIED (DB level) |
| NULL / malformed context fail-closed | VERIFIED |
| Transaction scope / no pool leakage | VERIFIED |
| Application session helper (`get_db_with_rls`) | VERIFIED |
| End-to-end API isolation | BLOCKED (app startup error + auth/platform context gap) |
| FORCE RLS | NOT APPLIED |
