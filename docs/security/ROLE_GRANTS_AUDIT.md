# ROLE_GRANTS_AUDIT

**Verified on:** disposable PostgreSQL 16.15 (`clinicflow-rls-test`, `127.0.0.1:55432`, DB `clinicflow_rls_test`) on 2026-10-28.
Evidence: `docs/security/P0A_P0B_EXECUTION_REPORT.md`, `docs/security/NEGATIVE_CROSS_TENANT_RESULTS.md`.

## Roles observed

```sql
SELECT rolname, rolsuper, rolbypassrls, rolcreaterole, rolcanlogin
FROM pg_roles WHERE rolname IN ('clinicflow_app','clinicflow_rls_runtime','clinicflow_test_admin');
```

| Role | SUPERUSER | BYPASSRLS | CREATEROLE | LOGIN | Purpose |
|---|---|---|---|---|---|
| `clinicflow_app` | f | f | f | f | policy target (27 policies) |
| `clinicflow_test_admin` | t | t | t | t | migrations/seed only (test) |
| `clinicflow_rls_runtime` | f | f | t (test-only) | t | runtime (test) |

`clinicflow_app` is `NOLOGIN`, owns no tables, and holds only DML/sequence/function grants on
`public` created by migration `ec102d445fbc`.

## Role separation

* Intended: privileged migration role creates schema/roles/policies; the application connects
  as a separate non-owner role that is a member of `clinicflow_app`.
* **Verified gap:** the migration grants `clinicflow_app` to the role derived from
  `DATABASE_URL` (or `DATABASE_RUNTIME_ROLE`, default `clinicflow`). After migrating as
  `clinicflow_test_admin`, `pg_auth_members` contained `clinicflow_test_admin` and **not**
  `clinicflow_rls_runtime`; the runtime role received `permission denied for table patients`
  until `GRANT clinicflow_app TO clinicflow_rls_runtime WITH INHERIT TRUE` was applied for the
  test.
* Consequence: in a split-role deployment the migration must be run with
  `DATABASE_RUNTIME_ROLE=<runtime role>` set, and membership must be verified afterwards.
  Otherwise RLS is inert (no membership) or bypassed (owner role).

## BYPASSRLS / ownership

* No `BYPASSRLS` on `clinicflow_app` or on the runtime test role.
* All 26 tenant tables are owned by the migration role; `relforcerowsecurity = false` on every
  table. Therefore a role that both migrates and runs the app bypasses every policy.
  `FORCE ROW LEVEL SECURITY` is recommended but **not applied** (security change requiring
  approval).

## Enforcement results (summary)

| Scenario | Result |
|---|---|
| Runtime role, no context | 0 rows on all tenant tables (fail-closed) |
| Runtime role, Clinic A context | 1 patient / 1 invoice / 1 payment / 1 queue row (Clinic A only) |
| Runtime role, cross-tenant read | 0 rows |
| Runtime role, cross-tenant update/delete | `UPDATE 0` / `DELETE 0` |
| Runtime role, cross-tenant insert | `new row violates row-level security policy` |
| Superuser control | sees all rows (policies not applicable) |
| Forged clinic id | **returns that clinic's rows** — DB does not verify membership |

## Production requirements

1. `DATABASE_RUNTIME_ROLE` must be set explicitly during migration.
2. Runtime role: `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEDB`, `NOCREATEROLE`, no table ownership.
3. Add `FORCE ROW LEVEL SECURITY` before declaring table ownership safe.
4. Auth (`users`, `auth_sessions`, `auth_tokens`) and platform-admin lookups need a documented
   privileged path or a reviewed policy design — both are currently incompatible with
   enforcement.
