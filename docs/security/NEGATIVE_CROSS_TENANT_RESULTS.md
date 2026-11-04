# NEGATIVE_CROSS_TENANT_RESULTS

**Status:** P0-B executed on a real PostgreSQL instance. DB-level tenant isolation **VERIFIED**.
Application-level enforcement **NOT FULLY VERIFIED** (blockers listed at the end).
**Gate G2 verdict:** `PARTIAL` (see `P0A_P0B_EXECUTION_REPORT.md`).

**Executed:** 2026-10-28
**Plan followed:** `docs/security/NEGATIVE_CROSS_TENANT_TEST_PLAN.md`

## Environment / identity (confirmed before any schema change)

| Item | Value |
|---|---|
| Container | `clinicflow-rls-test` (`postgres:16`), port mapping `127.0.0.1:55432 -> 5432/tcp` |
| Host / port used | `127.0.0.1` / `55432` (port `5432` never contacted) |
| Database | `clinicflow_rls_test` |
| Server version | PostgreSQL 16.15 (Debian 16.15-1.pgdg13+2) |
| Migration role | `clinicflow_test_admin` (SUPERUSER, used for schema/seed only) |
| Restricted role | `clinicflow_app` (NOLOGIN, NOSUPERUSER, NOBYPASSRLS, NOCREATEROLE) |
| Runtime role | `clinicflow_rls_runtime` (NOSUPERUSER, NOBYPASSRLS, member of `clinicflow_app` WITH INHERIT) |

Verification query used before migrating:

```
SELECT current_database(), version();
```

## P0-B1 — Migration on disposable DB

| Check | Result | Evidence |
|---|---|---|
| `alembic upgrade head` | **PASS** | `INFO [alembic.runtime.migration] Running upgrade a6fc060e752a -> ec102d445fbc, enable_rls_policies` then no error; exit code 0 |
| Final revision | **PASS** | `alembic current` → `ec102d445fbc (head)` |
| Re-run idempotency | **PASS** | second `alembic upgrade head` produced no upgrade steps |
| RLS enabled on tenant tables | **PASS** | `pg_class.relrowsecurity = true` on all 26 tenant tables; `alembic_version` = false |
| Policies present | **PASS** | 27 policies in `pg_policy`, every one `polroles = {clinicflow_app}` |
| Restricted role restricted | **PASS** | `rolsuper=f`, `rolbypassrls=f`, `rolcreaterole=f`, `rolcanlogin=f` for `clinicflow_app` |
| Tables owned by restricted role | **PASS (none)** | all 26 tables owned by `clinicflow_test_admin` |
| FORCE ROW LEVEL SECURITY | **NOT APPLIED** | `relforcerowsecurity = f` on all 26 tables (see P0-A3 in `RLS_ENFORCEMENT_PLAN.md`) |

Commands (credentials redacted):

```
# from backend/
DATABASE_URL=postgresql+psycopg://clinicflow_test_admin:***@127.0.0.1:55432/clinicflow_rls_test alembic upgrade head
DATABASE_URL=postgresql+psycopg://clinicflow_test_admin:***@127.0.0.1:55432/clinicflow_rls_test alembic current
```

## P0-B2 — Cross-tenant isolation (restricted runtime role)

All cases run as `clinicflow_rls_runtime` (member of `clinicflow_app`, so the policies apply).
Context set per transaction with `set_config(..., is_local => true)`.
Seeded data: Clinic A (`1111…`) and Clinic B (`2222…`), one patient/appointment/invoice/payment/queue row each.

| Case | Action | Expected | Actual | Status |
|---|---|---|---|---|
| Own-tenant read | clinic A context, `SELECT count(*) FROM patients` | 1 | `1` | **PASS** |
| Cross-tenant read (patient B) | clinic A context, select patient B by id | 0 | `0` | **PASS** |
| Cross-tenant read (total visible) | clinic A context, all patients | 1 | `1` | **PASS** |
| Cross-tenant update (patient B) | clinic A context, `UPDATE patients SET full_name='HACKED' WHERE id=<patient B>` | 0 rows | `UPDATE 0`; re-query of `HACKED` = `0` | **PASS** |
| Cross-tenant delete (appointment B) | clinic A context, `DELETE … WHERE id=<appointment B>` | 0 rows | `DELETE 0` | **PASS** |
| Cross-tenant insert | clinic A context, `INSERT … clinic_id = <clinic B>` | policy violation | `ERROR: new row violates row-level security policy for table "patients"` | **PASS** |
| Cross-tenant invoice read | clinic A context | only A | `invoices_visible = 1` | **PASS** |
| Cross-tenant payment read | clinic A context | only A | `payments_visible = 1` | **PASS** |
| Cross-tenant payment aggregate (report) | clinic A context, `payments WHERE clinic_id = <clinic B>` | 0 | `0` | **PASS** |
| Cross-tenant queue access | clinic A context | only A | `queue_visible = 1` | **PASS** |

## P0-B3 — NULL / malformed context (fail-closed)

Run as `clinicflow_rls_runtime`, no `app.current_clinic_id` / `app.current_user_id` set.

| Case | Expected | Actual | Status |
|---|---|---|---|
| `SELECT count(*) FROM patients` | 0 | `0` | **PASS** |
| `SELECT count(*) FROM appointments` | 0 | `0` | **PASS** |
| `SELECT count(*) FROM invoices` | 0 | `0` | **PASS** |
| `SELECT count(*) FROM payments` | 0 | `0` | **PASS** |
| `SELECT count(*) FROM queue_entries` | 0 | `0` | **PASS** |
| `INSERT INTO patients (clinic_id=A)` with no context | blocked | `ERROR: new row violates row-level security policy for table "patients"` | **PASS** |
| `SELECT count(*) FROM users` with no user context | 0 | `0` | **PASS** |
| Malformed clinic id (`'not-a-uuid'`) | error / no rows | `ERROR: invalid input syntax for type uuid: "not-a-uuid"` | **PASS (fail-closed)** |
| `users`: user A context, `SELECT count(*)` | 1 | `1` | **PASS** |
| `users`: user A context, `UPDATE` user B | 0 rows | `UPDATE 0` | **PASS** |
| `users`: no context, `SELECT count(*)` | 0 | `0` | **PASS** |

## P0-B4 — Role enforcement (restricted vs privileged)

| Case | Role | Expected | Actual | Status |
|---|---|---|---|---|
| Privileged read | `clinicflow_test_admin` (SUPERUSER, BYPASSRLS) | sees all (policies not applicable) | patients `2`, appointments `2` | **PASS (control)** |
| Restricted, no context | `clinicflow_app` (`SET ROLE`) | 0 | `0` | **PASS** |
| Restricted, clinic A context | `clinicflow_app` (`SET ROLE`) | only A | patients `1`, clinics `1` | **PASS** |
| Runtime role inherits restricted role | `clinicflow_rls_runtime` | policies apply | identical to `clinicflow_app` results above | **PASS** |
| No BYPASSRLS on restricted role | `clinicflow_app` | false | `rolbypassrls = f`, `rolsuper = f` | **PASS** |

**Finding (role grants):** the migration grants `clinicflow_app` to the role that runs the
migration (derived from `DATABASE_URL`, or `DATABASE_RUNTIME_ROLE`). On the fresh DB the
only member was the migration/superuser role `clinicflow_test_admin`; the runtime role
`clinicflow_rls_runtime` had **no** membership and received `permission denied for table …`
until `GRANT clinicflow_app TO clinicflow_rls_runtime WITH INHERIT TRUE` was applied for the
test. In production this means: either set `DATABASE_RUNTIME_ROLE` explicitly, or the runtime
role will not be subject to RLS (fail-open at the DB layer, via missing membership) — or, if
the runtime role is the migration role, it owns the tables and bypasses RLS because
`FORCE ROW LEVEL SECURITY` is not set.

## P0-B5 — Transaction scope / context leakage

Run as `clinicflow_rls_runtime` on one connection.

| Case | Expected | Actual | Status |
|---|---|---|---|
| Context inside txn | 1 row | `1` | **PASS** |
| After `COMMIT`, `current_setting('app.current_clinic_id', true)` | empty | empty | **PASS** |
| After `COMMIT`, `SELECT count(*) FROM patients` | 0 | `0` | **PASS** |
| After `ROLLBACK`, setting | empty | empty | **PASS** |
| After `ROLLBACK`, patients | 0 | `0` | **PASS** |
| After statement error + savepoint rollback + commit, setting | empty | empty | **PASS** |
| After that commit, patients | 0 | `0` | **PASS** |
| App session helper `get_db_with_rls()` no context | 0 | `0` (`in_transaction = true`) | **PASS** |
| App session helper with clinic A context | 1 | `1` | **PASS** |
| App session helper with clinic B context | 1 (B only) | `1` | **PASS** |

## Additional findings (recorded, not used to weaken any result)

| # | Finding | Evidence |
|---|---|---|
| 1 | **RLS trusts the app-supplied clinic id.** User A with a forged `app.current_clinic_id = B` sees Clinic B's patient. Membership enforcement therefore remains an application-layer requirement (`resolve_clinic`), not a DB guarantee. | `clinic_b_patients_via_forged_context = 1`; `clinics` row for B = `0` (the `clinics` policy does check membership) |
| 2 | **Auth path is incompatible with enforcement.** `users`, `auth_sessions`, `auth_tokens` are RLS-protected, but auth uses `get_db()` without context. As runtime role, `SELECT count(*) FROM users` with no context returns `0`, so login/user lookup cannot work while the runtime role is subject to the policies. | `auth_lookup_without_ctx = 0`; `users_visible_null = 0` |
| 3 | **Platform admin console is incompatible with enforcement.** `platform_admins` policy restricts to self; `clinics.clinic_isolation` has no platform-admin branch, so a platform admin sees `0` clinics. Platform routes also use `get_db()` with no RLS context. | platform admin user context: `platform_admins = 1`, `clinics = 0`; `tests/test_rls_migration.py::test_platform_admin_exception_in_policies` fails |
| 4 | **`FORCE ROW LEVEL SECURITY` is not set.** Any role that owns the tables (e.g. a monolithic deploy role) bypasses every policy. | `relforcerowsecurity = f` on all 26 tables |
| 5 | **API-level verification blocked by app startup error** (unrelated to RLS): `app.add_middleware(CorrelationMiddleware)` raises `TypeError: CorrelationMiddleware() takes no arguments` with installed Starlette 1.9.0 / FastAPI 0.161.1 (`pyproject.toml` has no upper bounds). TestClient cannot start the app, so `tests/test_rls_enforcement.py` (API-level cases) could not be executed. | traceback during `TestClient(app)` startup |
| 6 | **Latent bug in `backend/app/db/rls.py`:** `SET LOCAL app.current_user_id = :user_id` is invalid SQL for a bind parameter; it fails with `syntax error at or near "$1"`. Currently unused (request paths use `set_config()` in `db/session.py`), so no runtime impact today. | pytest `test_context_isolation` reproduces it |

## Automated tests

Command (separate disposable database `clinicflow_rls_pytest` on the same container/port):

```
$env:TEST_DATABASE_URL="postgresql+psycopg://clinicflow_test_admin:***@127.0.0.1:55432/clinicflow_rls_pytest"
$env:RLS_ENABLED="true"
python -m pytest tests/test_rls_migration.py -q
```

Result: **13 passed, 5 failed** (failures are pre-existing test defects / expected-environment
mismatches, detailed in the execution report; all three new regression guards pass).

## Verdict

| Gate item | Verdict |
|---|---|
| P0-B1 migration + RLS enablement | **VERIFIED** |
| P0-B2 cross-tenant read/write/delete | **VERIFIED** (DB level, restricted role) |
| P0-B3 NULL / malformed context | **VERIFIED** (fail-closed) |
| P0-B4 role enforcement | **VERIFIED** (with role-grant caveat above) |
| P0-B5 transaction scope | **VERIFIED** |
| End-to-end application isolation under RLS | **NOT VERIFIED — BLOCKED** (auth/platform paths and app startup, findings 2, 3, 5) |
