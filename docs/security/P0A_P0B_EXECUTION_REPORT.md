# P0-A + P0-B EXECUTION REPORT

**Date:** 2026-10-28
**Scope:** Finish PHASE P0-A (readiness) and execute PHASE P0-B (RLS & tenant isolation verification) against a disposable PostgreSQL instance.
**Gate:** G2 — `PARTIAL` (DB-level enforcement verified; application-level integration blocked)
**Verdict legend:** `IMPLEMENTED` = change exists; `VERIFIED` = demonstrated on a real DB with evidence.

---

## 1. Environment (P0-A1)

| Item | Finding |
|---|---|
| Docker | Installed, daemon running (`Docker Desktop 4.91.0`, engine 29.8.0) |
| Disposable container | `clinicflow-rls-test`, image `postgres:16`, `127.0.0.1:55432 -> 5432/tcp` |
| Disposable DB | `clinicflow_rls_test` (PostgreSQL 16.15) |
| Separate local PostgreSQL | PID 6516 on `0.0.0.0:5432` — **never contacted**; all commands used port `55432` |
| Other DBs on the same container | `clinicflow_rls_pytest` (created by pytest `conftest.py` for the automated run) |
| `psql` on host PATH | Not installed; all SQL run through `docker exec … psql` |
| App `.env` | Points at `localhost:5432` (not used for these tests); no secrets printed |

Identity check performed **before** applying any schema change:

```
SELECT current_database(), version();
-- clinicflow_rls_test | PostgreSQL 16.15 (Debian 16.15-1.pgdg13+2)
```

Test-only setup performed on the disposable DB (documented deviation, not a production posture):
`btree_gist` extension created as admin, `CREATE` on database/schema granted, `CREATEROLE`
granted to the migration role, passwords set for the test roles, and
`clinicflow_app` granted to `clinicflow_rls_runtime` so the runtime role is actually subject
to the policies.

---

## 2. RLS wiring (P0-A2)

**Decision: `Depends enforced` (primary). `RLSContextMiddleware` is not wired and must not be relied on.**

Evidence:

* `backend/app/main.py` — imports `CorrelationMiddleware`, `GZipMiddleware`, `RateLimitMiddleware`; **no** `RLSContextMiddleware`.
* `backend/app/api/deps.py`
  * `get_clinic_context_with_rls()` validates membership via `resolve_clinic()` and only then writes `request.state.clinic_id`.
  * `get_db_with_rls_context()` reads `request.state.user_id/clinic_id` and calls `get_db_with_rls()`.
  * Every clinic-scoped route inspected declares `context: … Depends(get_clinic_context_with_rls | staff_only | admin_only_rls | billing_roles_rls | clinical_staff_rls | queue_roles | report_roles)` **before** `db: Session = Depends(get_db_with_rls_context)`, so the validated context is available when the session is created. All the `*_rls` helpers themselves depend on `get_clinic_context_with_rls`.
* `backend/app/db/session.py` — `get_db_with_rls()` opens a transaction and uses `SELECT set_config('app.current_user_id', :v, true)` / `('app.current_clinic_id', :v, true)` (`is_local = true`).
* `backend/app/db/rls.py` — `set_rls_context()` / `set_rls_on_session()` use `SET LOCAL … = :param`, which is **invalid** for bind parameters in PostgreSQL. These helpers are currently unused (no call sites in `app/`), so they are latent dead code, not the request path.

Risk: correctness depends on parameter ordering and on every tenant route using the RLS dependency pair. Static review shows consistent use, but this is a convention, not an enforced invariant.

---

## 3. Code changes (smallest correct fix)

### 3.1 `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`

**Defect 1 — `op.execute()` result chaining (the reported failure).**
`op.execute()` returns `None`, so `.scalar_one_or_none()` raised
`AttributeError: 'NoneType' object has no attribute 'scalar_one_or_none'`.

Before (table existence check, Step 4):

```python
for table in tenant_tables:
    result = op.execute(f"""
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name = '{table}'
    """).scalar_one_or_none()
```

After:

```python
conn = op.get_bind()
for table in tenant_tables:
    result = conn.execute(
        sa.text(
            """
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name = :table_name
            """
        ),
        {"table_name": table},
    ).scalar_one_or_none()
```

This preserves the fail-fast schema check, removes the string interpolation of table names
(now bound parameter) and does not alter transaction semantics or privileges.

**Defect 2 — non-existent column pulled in by the first fix.**
Once the check ran, the migration failed with
`column "user_id" does not exist` while creating `audit_isolation`: `audit_logs` has
`actor_user_id`, not `user_id`.

```diff
-                    user_id = app.current_user_id()
+                    actor_user_id = app.current_user_id()
```
(applied to both `USING` and `WITH CHECK`; the `platform_admins pa.user_id` subquery is unchanged)

No policy was weakened: the branch still requires a matching actor and platform-admin
membership; it simply referenced a column that exists.

### 3.2 `backend/tests/test_rls_migration.py`

Added `TestMigrationRegressionGuards`:

| Test | Guards |
|---|---|
| `test_no_result_fetching_chained_on_op_execute` | scans all migration files; fails if any chains a result-fetching method on `op.execute(...)` |
| `test_table_existence_check_uses_connection` | asserts the RLS migration uses `op.get_bind()` and still checks `information_schema.tables` |
| `test_audit_policy_uses_existing_column` | asserts `audit_logs.actor_user_id` exists and the deployed `audit_isolation` policy references `actor_user_id` (not `user_id`) |

No production runtime code was changed. No policy, grant, role or middleware change was made.

---

## 4. Migration outcome (P0-B1)

Command (from `backend/`, credentials redacted):

```
DATABASE_URL=postgresql+psycopg://clinicflow_test_admin:***@127.0.0.1:55432/clinicflow_rls_test alembic upgrade head
```

Result: **success**, exit code 0, all three revisions applied:

```
Running upgrade  -> a39c3680c0c7, initial schema
Running upgrade a39c3680c0c7 -> a6fc060e752a, add_rls_policies_and_restricted_role
Running upgrade a6fc060e752a -> ec102d445fbc, enable_rls_policies
```

| Verification | Result |
|---|---|
| `alembic current` | `ec102d445fbc (head)` |
| Second `alembic upgrade head` | no-op (idempotent at head) |
| RLS enabled | `relrowsecurity = true` on all 26 tenant tables |
| Policies | 27 policies, all `TO clinicflow_app` |
| `clinicflow_app` attributes | `NOLOGIN`, `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEROLE` |
| Table ownership | all tables owned by `clinicflow_test_admin`, none by `clinicflow_app` |
| FORCE RLS | not set (`relforcerowsecurity = f`) — see §6 |
| Downgrade | **not executed** — `DROP ROLE clinicflow_app` is cluster-wide and would break the evidence DB; requires a dedicated container |

### Reproducibility check on a brand-new database

To prove the fix does not depend on the state of the first attempt, a second empty database
(`clinicflow_rls_fresh`, same container/port) was created and migrated from scratch with the
same command:

```
Running upgrade  -> a39c3680c0c7, initial schema
Running upgrade a39c3680c0c7 -> a6fc060e752a, add_rls_policies_and_restricted_role
Running upgrade a6fc060e752a -> ec102d445fbc, enable_rls_policies
alembic current → ec102d445fbc (head)
```

Note: the migration role must be able to create the `btree_gist` extension (admin/superuser
or a role with `CREATE` on the database). That is a deployment prerequisite, not a code defect.

---

## 5. Negative test results (P0-B2 … P0-B5)

Full case-by-case evidence: `docs/security/NEGATIVE_CROSS_TENANT_RESULTS.md`.

| Task | Result | Summary |
|---|---|---|
| P0-B2 cross-tenant read/write/delete (patient, appointment, invoice, payment, queue) | **VERIFIED** | Cross-tenant read `0` rows; `UPDATE 0`; `DELETE 0`; cross-tenant insert → `new row violates row-level security policy`; own-clinic rows visible (`1` each) |
| P0-B3 NULL context | **VERIFIED** | All tenant tables return `0`; insert blocked by policy; `users` hidden without user context |
| P0-B3 malformed context | **VERIFIED (fail-closed)** | `invalid input syntax for type uuid`, no rows leaked |
| P0-B4 role enforcement | **VERIFIED** | Restricted role (`SET ROLE clinicflow_app`) and runtime role both enforced; superuser control sees all rows |
| P0-B5 transaction scope | **VERIFIED** | `set_config(..., true)` cleared after `COMMIT` and `ROLLBACK`; no leak on the pooled connection |
| App session helper (`get_db_with_rls`) | **VERIFIED** | no context → `0`; clinic A → `1`; clinic B → `1` (B only) |
| End-to-end API isolation | **BLOCKED** | App fails to start in this environment: `TypeError: CorrelationMiddleware() takes no arguments` (Starlette 1.9.0 / FastAPI 0.161.1) |

---

## 6. Findings that affect readiness (P0-A3 / P0-A4)

1. **FORCE RLS is absent.** `relforcerowsecurity = f` on all 26 tables. RLS is bypassed by any
   table owner. The disposable runtime role is not an owner, so the tests above are valid —
   but a single-role deployment (migration role == runtime role) would silently bypass every
   policy. Recommendation: a reviewed migration that sets `FORCE ROW LEVEL SECURITY` on tenant
   tables, executed only after the application is confirmed to run on a non-owner role.
   **Not applied here** (security change; requires explicit approval).
2. **Role grant target is wrong for split roles.** The migration grants `clinicflow_app` to the
   role derived from `DATABASE_URL` (or `DATABASE_RUNTIME_ROLE`). Running migrations as the
   admin role therefore granted the restricted role to the admin, not to
   `clinicflow_rls_runtime`; the runtime role had no membership (and no table privileges) until
   it was granted manually for this test. Production must set `DATABASE_RUNTIME_ROLE`
   explicitly and verify membership.
3. **Authentication cannot work under enforcement as written.** `users`, `auth_sessions`,
   `auth_tokens` are policy-protected, while the auth routes use `get_db()` with no RLS
   context. As the runtime role, `SELECT count(*) FROM users` without context returns `0`.
   Either auth needs a documented privileged/system path or those tables need a reviewed policy
   design. This is a hard blocker for enabling enforcement in production.
4. **Platform admin cannot work under enforcement as written.** `clinics.clinic_isolation` has
   no platform-admin branch (the migration comment says it was "simplified"), and platform
   routes use `get_db()` without context. Verified: platform admin context sees
   `platform_admins = 1`, `clinics = 0`.
5. **RLS trusts the app-provided clinic id.** With a forged `app.current_clinic_id`, a user of
   Clinic A can read Clinic B rows at the DB layer. Application-level membership validation
   (`resolve_clinic`) is therefore load-bearing and must not be removed. Do not claim DB-level
   isolation covers forged context.
6. **Latent SQL bug** in `backend/app/db/rls.py` (`SET LOCAL … = :param`); currently unused.
7. **Environment defect blocking E2E tests:** `CorrelationMiddleware` has no `__init__` but is
   registered via `add_middleware`, which fails with Starlette 1.9.0 (dependencies are not
   upper-bounded in `pyproject.toml`).

### P0-A4 role separation summary

| Role | Attributes | Use |
|---|---|---|
| `clinicflow_test_admin` | SUPERUSER, BYPASSRLS, CREATEROLE | migrations/seed only (test) |
| `clinicflow_app` | NOLOGIN, NOSUPERUSER, NOBYPASSRLS, NOCREATEROLE | policy target |
| `clinicflow_rls_runtime` | NOSUPERUSER, NOBYPASSRLS; member of `clinicflow_app` | runtime (test) |

Test-only deviation: `clinicflow_rls_runtime` was granted `CREATEROLE`/`CREATEDB` while
preparing the disposable DB. Production runtime must **not** have `CREATEROLE`, `CREATEDB`,
table ownership, `SUPERUSER` or `BYPASSRLS`.

---

## 7. Automated tests

| Command | Result |
|---|---|
| `python -m pytest tests/test_rls_migration.py -q` (TEST_DATABASE_URL → `clinicflow_rls_pytest`, `RLS_ENABLED=true`) | **13 passed, 5 failed** |
| `python -m ruff check alembic/versions/ec102d445fbc_enable_rls_policies.py tests/test_rls_migration.py` | 2 pre-existing findings (import order in the migration; unused `pytest` import in the test file) |
| App session probe (`get_db_with_rls` against the disposable DB) | fail-closed `0`, clinic A `1`, clinic B `1` |

Passing: role creation, role grant, no-superuser, no-BYPASSRLS, no table ownership, RLS enabled
on all tenant tables, ≥26 policies, migration at head, policies reachable, **and all three new
regression guards**.

Failing (pre-existing, not introduced by this change):

| Test | Reason |
|---|---|
| `test_fail_closed_behavior_without_context` | session runs as SUPERUSER → sees 14 rows; the test assumes a restricted role |
| `test_context_isolation` | test itself issues `SET LOCAL … = :param` (invalid SQL; same class as finding 6) |
| `test_platform_admin_exception_in_policies` | real gap: `clinics` policy has no platform-admin branch (finding 4) |
| `test_fail_closed_null_checks` | test queries `pg_policies.policydef`, which does not exist (should be `qual`/`with_check`) |
| `test_user_scoped_policies` | same `policydef` test defect |

These test defects were left in place rather than silently rewritten; fixing them is a
follow-up decision (one of them encodes a real product gap).

---

## 8. Gate G2 verdict

**`PARTIAL`**

Verified on a real PostgreSQL 16 instance with the restricted role subject to the policies:

* migration completes,
* RLS is enabled on all 26 tenant tables with 27 policies targeting `clinicflow_app`,
* cross-tenant read/write/delete/insert are isolated or rejected,
* NULL and malformed context fail closed,
* context does not leak across transactions on a pooled connection,
* the application's own `get_db_with_rls()` path sets and scopes context correctly.

Not verified / blocking a `VERIFIED` verdict:

* end-to-end HTTP isolation (app cannot start in this environment),
* authentication and platform-admin paths are incompatible with enforcement (findings 3–4),
* `FORCE ROW LEVEL SECURITY` not applied (finding 1),
* role-grant target for split roles is fragile (finding 2).

Do **not** proceed to P1 features claiming tenant isolation is production-ready.

---

## 9. Single next action

Write and review a follow-up migration/ops change that (a) sets `FORCE ROW LEVEL SECURITY` on
tenant tables, (b) makes `DATABASE_RUNTIME_ROLE` mandatory instead of deriving it from
`DATABASE_URL`, and (c) defines an explicit, minimal privileged path for auth and platform-admin
lookups — then re-run this P0-B suite plus the API-level `tests/test_rls_enforcement.py`.
