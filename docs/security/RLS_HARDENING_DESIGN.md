# RLS Hardening — Phase A Audit & Design

**Status:** DESIGN ONLY — awaiting direction/approval before any security-behaviour change
**Date:** 2026-10-28
**Gate:** G2 remains **PARTIAL**
**Scope:** `backend/`, disposable PostgreSQL cluster `clinicflow-rls-test` (`127.0.0.1:55432`)
**Non-scope:** production/shared databases, port 5432, schema changes outside the disposable DBs,
commits/pushes/deploys, weakening any tenant policy.

This document records what the code actually does today, what is broken, and the design options
for each blocker. No application, policy, grant, role or middleware code was changed to produce it.
The only edit in this phase is documentation.

---

## 1. Environment snapshot

| Component | Version / value |
|---|---|
| Python | 3.13 (venv at `backend/.venv`) |
| FastAPI | 0.161.1 |
| Starlette | 1.9.0 |
| SQLAlchemy | 2.1.6 |
| Alembic | 1.20.1 |
| Pydantic | 2.14.1 |
| httpx | 0.28.1 |
| PostgreSQL | 16.15 (`clinicflow-rls-test`) |
| Runtime DB (tests) | `postgresql+psycopg://clinicflow_test_admin:test@127.0.0.1:55432/clinicflow_rls_pytest` |
| Evidence DB | `clinicflow_rls_test` (2 clinics, 2 patients, 2 appointments) |
| Fresh-DB evidence | `clinicflow_rls_fresh` |

`backend/pyproject.toml` (lines 6–18) declares only lower bounds (`fastapi>=0.115.0`,
`starlette` is transitive, etc.). The startup failure is **not** caused by a version regression:
`CorrelationMiddleware` has never implemented Starlette's ASGI middleware constructor contract.
The unbounded dependencies only mean the failure is discovered late and can change shape.

Reproduction (current tree):

```text
TypeError: CorrelationMiddleware() takes no arguments
  starlette/applications.py:95  build_middleware_stack()
  fastapi/applications.py:1082 app = cls(app, *args, **kwargs)
```

---

## 2. Current request/data flows

### 2.1 Pre-login (register / login / refresh / forgot / reset / verify)

```text
HTTP  ->  auth.py route  ->  get_db()
                               |
                               +-> SessionLocal()  (single DATABASE_URL, currently the
                                   migration/superuser role in tests)
                               |
                               +-> services/auth.py: authenticate()
                                     SELECT users WHERE email = :email
```

There is **no** user/clinic context on this session and no DB identity yet. Under the restricted
runtime role this query is filtered by `users_read_self`:

```sql
USING (id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
```

Evidence: `SELECT count(*) FROM users` with no context returns `0` (recorded in
`P0A_P0B_EXECUTION_REPORT.md`). Therefore **login can never succeed** when the app runs as the
RLS-subject role. Registration inserts into `users`, but there is no `users` INSERT policy.
Refresh/reset/verify look up `auth_sessions`/`auth_tokens` by token hash with no context, so they
also see zero rows.

### 2.2 Post-login tenant request

```text
HTTP Bearer JWT
  -> get_clinic_context_with_rls
       -> get_current_user_with_request  -> get_db() session #1
            decode JWT -> user_by_id()  (no context set)
       -> resolve_clinic(db#1, user, clinic_id)
            SELECT clinic_memberships ...   (no context set)
            SELECT doctors/patients ...      (no context set)
       -> request.state.user_id / clinic_id = ...
  -> get_db_with_rls_context
       -> get_db_with_rls(user_id, clinic_id)  -> session #2
            set_config('app.current_user_id', ..., true)
            set_config('app.current_clinic_id', ..., true)
  -> endpoint uses db#2
```

Two independent sessions are created. The first session does the identity/membership checks with
**no RLS context**, so under the runtime role `user_by_id` returns `None` (→ 401) and
`resolve_clinic` returns no membership (→ 403). The second session is never reached in practice.

Additional defect: `get_db_with_rls_context` is a normal function that **returns the generator**
from `get_db_with_rls()`. FastAPI only treats a dependency as a generator dependency when the
dependency function itself is a generator function. Evidence:

```text
get_db_with_rls is generator function: True
get_db_with_rls_context is generator function: False
get_db_with_rls() type: generator
```

So even if auth worked, endpoints would receive a `generator` object and call `db.execute(...)`
on it → 500. This was not caught because the API never starts (see §2.6).

### 2.3 Platform-admin request

```text
GET/PATCH /api/v1/platform/*
  -> get_platform_admin
       -> get_current_user      (session #1, no context)  -> fails first
       -> is_platform_admin(db) SELECT platform_admins ... (no context)
  -> endpoint uses get_db()      (no context)
       SELECT clinics / counts / payments / ...
       UPDATE clinics
       INSERT notifications / audit_logs
```

`clinics.clinic_isolation` has no platform-admin branch, and every tenant table policy is
clinic/user-scoped. Even with a valid admin identity, the console would see zero rows. The
`audit_isolation` policy does contain a platform-admin `EXISTS` branch, but it is only reachable
when `app.current_user_id` is set and the `platform_admins` subquery itself is visible.

### 2.4 Public request

```text
GET  /api/v1/public/clinics              -> get_db(), no context
GET  /api/v1/public/clinics/{slug}       -> get_public_clinic() by slug, no context
GET  /api/v1/public/clinics/{slug}/availability -> no context
POST /api/v1/public/clinics/{slug}/book  -> no context; writes patients/appointments
```

Public reads return zero rows and public booking cannot insert under the runtime role. Public
endpoints need an explicit, narrow pre-auth/public path (same class of problem as §2.1).

### 2.5 Background worker / CLI

```text
worker.run_once() -> engine.connect() (advisory lock) -> SessionLocal() (no context)
                     schedule_reminders(db), process_outbox(db)
cli.seed()        -> SessionLocal()
```

With RLS active for the worker role, the outbox and reminder queries see zero rows. Global rows
(`clinic_id IS NULL`, e.g. password-reset email) cannot be selected with a clinic context alone.
The worker and CLI therefore currently require the owner/superuser role, which is exactly what the
gate forbids for ordinary app work.

### 2.6 Middleware stack / startup

`backend/app/main.py` registers `CorrelationMiddleware` (line 48) and defines a custom HTTP
middleware. `backend/app/core/correlation.py` implements only `async def __call__(self, request,
call_next)` — no `__init__(self, app)`. Starlette instantiates middleware as `cls(app)`, so the
first request raises `TypeError`. `RLSContextMiddleware` (`app/core/rls_middleware.py`) has the
same defect but is **not registered**. Wiring it would also be unsafe: it reads `clinic_id` from
the URL path without membership validation, so it must not become the source of trust.

### 2.7 Commit boundaries

Every endpoint commits inside the request (51 `db.commit()` call sites; e.g.
`catalog.py:189` then `db.refresh(service)` / `_service_out`, `clinic.py:225` then
`db.refresh(branch)`, `clinic.py:312` then `_membership_out`). `set_config(..., is_local=true)`
is cleared at `COMMIT`. Therefore any post-commit query in the same request runs with **no**
context and fails closed (0 rows) or fails on write. A one-time context set at dependency time is
not sufficient.

---

## 3. Live database inventory (evidence)

### 3.1 Roles

| Role | SUPERUSER | BYPASSRLS | CREATEROLE | CREATEDB | LOGIN | Meaning |
|---|---|---|---|---|---|---|
| `clinicflow_test_admin` | yes | yes | yes | yes | yes | migration/seed (test only) |
| `clinicflow_rls_runtime` | no | no | **yes** | **yes** | yes | runtime (test only; CREATEROLE/CREATEDB are test deviations) |
| `clinicflow_app` | no | no | no | no | no | policy target, owns no tables |

`clinicflow_app` is granted to both `clinicflow_test_admin` and `clinicflow_rls_runtime`. Runtime
has no direct table grants in the live evidence DB; it inherits through `clinicflow_app`.

### 3.2 Tables

- 27 tables in `public`; 26 have `relrowsecurity = true`.
- `alembic_version` is intentionally not RLS-protected.
- **All 27 tables are owned by `clinicflow_test_admin`.**
- **`relforcerowsecurity = false` on all 26 RLS tables.**
- 27 policies, all `TO clinicflow_app`.

### 3.3 Policy families (live)

| Family | Tables | Predicate |
|---|---|---|
| Clinic-scoped `FOR ALL` | branches, counters, settings, doctors, patients, services, schedules, doctor_services, exceptions, appointments, history, invoices, invoice_items, payments, refunds, queue, outbox | `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL` (USING + WITH CHECK) |
| Membership | `clinic_memberships` | `user_id = current_user_id OR (clinic_id = current_clinic_id AND current_clinic_id IS NOT NULL)`; CHECK omits the `IS NOT NULL` guard |
| Notifications | `notifications` | `user_id = current_user_id OR clinic_id = current_clinic_id`; CHECK omits the `IS NOT NULL` guard |
| Clinics | `clinics` | `SELECT` only: `id IN (SELECT clinic_id FROM clinic_memberships WHERE user_id = current_user_id AND status='active')`; **no UPDATE/INSERT/DELETE policy** |
| Users | `users` | `SELECT`/`UPDATE` self only: `id = current_user_id AND current_user_id IS NOT NULL`; **no INSERT policy** |
| Auth sessions/tokens | `auth_sessions`, `auth_tokens` | self only |
| Platform admins | `platform_admins` | `FOR ALL` self only (`user_id = current_user_id`) — a self-write hazard |
| Audit | `audit_logs` | clinic context OR platform-admin branch on `actor_user_id` |
| Idempotency | `idempotency_keys` | `scope = 'user:<uid>' OR 'clinic:<cid>' OR scope = 'global'` |

### 3.4 Grants

- `GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO clinicflow_app` — includes
  `alembic_version` and `audit_logs` (DELETE/UPDATE on audit is unnecessary and weakens tamper
  resistance).
- `ALTER DEFAULT PRIVILEGES` grants the same to every future table.
- `GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public` (not the `app` schema).
- `app` schema ACL is `NULL` (owner-only); `has_schema_privilege(runtime,'app','USAGE') = false`,
  yet policy calls to `app.current_*()` work because the functions are `EXECUTE`-granted to
  `PUBLIC` by default and are resolved by OID inside the policy. This is fragile and should be made
  explicit.
- `clinicflow_app` owns no tables (verified).

---

## 4. Defect register

Severity is relative to enabling RLS for real traffic.

| ID | Sev | Defect | Evidence |
|---|---|---|---|
| D1 | Critical | `get_db_with_rls_context` returns a generator, not a `Session` | §2.2; `inspect.isgeneratorfunction` false |
| D2 | Critical | Pre-login auth cannot read `users`/`auth_sessions`/`auth_tokens` under RLS | §2.1; no-context `users` count = 0 |
| D3 | Critical | Authenticated user lookup uses a no-context session; `user_by_id` → 401 | `deps.py:25–50`; `auth.py:222–226` |
| D4 | Critical | Membership/role validation uses a no-context session; `resolve_clinic` → 403 | `deps.py:102–126`; `tenancy.py:68–113` |
| D5 | Critical | Platform-admin check and data path have no RLS design; console sees zero rows | §2.3; live evidence |
| D6 | High | No `FORCE ROW LEVEL SECURITY`; a non-superuser table owner bypasses every policy | §3.2 |
| D7 | High | Context set once, but commits clear it; post-commit reads/writes run with no context | §2.7 |
| D8 | High | Duplicate auth dependencies (`get_current_user` vs `..._with_request`); only one sets request state | `deps.py:25–84` |
| D9 | High | API startup crash from middleware ASGI contract; dependencies unbounded | §2.6 |
| D10 | High | `app/db/rls.py` uses `SET LOCAL ... = :param` (invalid SQL) and is unused | `rls.py:25–33` |
| D11 | High | Policy gaps: no `clinics` UPDATE, no `users` INSERT, self-write on `platform_admins`/`clinic_memberships` | §3.3 |
| D12 | High | `users_update_self` allows changing `email`, `is_active`, `is_verified`, `password_hash` (row policy is not column policy) | §3.3 |
| D13 | Medium | Invalid `pg_policies.policydef` assertions; count-only policy tests; fixture runs as superuser | 13 passed / 5 failed baseline |
| D14 | Medium | Invalid catalog assertions hide the real platform-admin gap | `test_rls_migration.py:210–256` |
| D15 | Medium | One URL/engine for migration, seed, runtime; runtime role derived from `DATABASE_URL`; no startup validation; test runtime has CREATEROLE/CREATEDB | migration 72–106; §3.1 |
| D16 | Medium | Public endpoints have no context; directory/availability/booking fail under RLS | §2.4 |
| D17 | Medium | Worker/CLI have no context; outbox/reminders/global mail fail under RLS | §2.5 |
| D18 | Low | Over-broad grants/default privileges; `audit_logs` DELETE/UPDATE; `app` schema USAGE not explicit | §3.4 |
| D19 | Low | `idempotency_keys` `scope='global'` is shared across tenants; module is unused and commits inside a decorator | §3.3; `core/idempotency.py` |
| D20 | Low | `notifications`/`clinic_memberships` `WITH CHECK` omit the `IS NOT NULL` fail-closed guard | §3.3 |

Baseline (`tests/test_rls_migration.py`, evidence DB):

```text
18 tests: 13 passed, 5 failed
failed:
  test_fail_closed_behavior_without_context   (fixture is SUPERUSER)
  test_context_isolation                      (SET LOCAL with a bind parameter)
  test_platform_admin_exception_in_policies   (policydef column; and real gap)
  test_fail_closed_null_checks                (policydef column)
  test_user_scoped_policies                   (policydef column)
```

---

## 5. Threat model and design principles

1. **RLS is a backstop, not the tenant boundary by itself.** The DB trusts `app.current_*` GUCs.
   Any code path that can run SQL can forge them. App-level membership/role checks
   (`resolve_clinic`, `require_roles`) remain load-bearing. RLS limits the blast radius of a
   missing WHERE clause, not of an arbitrary-SQL vulnerability.
2. **Only a validated principal may set context.** `user_id` comes from a verified JWT; `clinic_id`
   comes from a membership row validated in the same session. URL path, headers, body and
   caller-set session settings are never trusted.
3. **Fail closed.** Missing/NULL/malformed context returns zero rows or raises; it never falls back
   to an owner role or to a broad policy.
4. **One principal per request session.** The session that validates identity/membership is the
   session that serves tenant data, so the checks and the queries see the same view.
5. **No privileged role for ordinary traffic.** Runtime: `NOSUPERUSER`, `NOBYPASSRLS`,
   `NOCREATEROLE`, `NOCREATEDB`, owns nothing, not `PUBLIC`-granted. Migration, platform,
   background and public paths get their own explicitly-scoped mechanisms.
6. **Context must survive every transaction boundary.** Re-apply on `after_begin`; never rely on a
   single `set_config` at dependency entry.
7. **Small, reviewable changes.** Each item below is a separate change with its own tests and
   rollback.

---

## 6. Per-blocker designs

### B1 / D1–D4, D8 — Request session + auth + clinic context

**Problem.** Two sessions, no context during validation, and a generator returned as a `Session`.

**Options**

| Option | Summary | Pros | Cons |
|---|---|---|---|
| A. Minimal fix | Make `get_db_with_rls_context` a generator and keep two sessions | Tiny diff | Does not fix D2–D4; validation still sees nothing under RLS |
| B. Single request session (recommended) | One `Session` per request; set `current_user_id` from the JWT immediately, validate user/membership on it, then set `current_clinic_id` | One transaction/view, no privilege escalation, works with existing policies | Mechanical rewrite of tenant routes; longer transaction |
| C. Privileged validation session | Keep `get_db()` for auth/validation on a dedicated privileged role, restricted session for data | Minimal policy changes | Reintroduces a privileged ordinary-request connection; two transactions can diverge |

**Recommended design (B).**

```text
get_request_db(credentials):
    session = SessionLocal()                 # runtime role only
    set_config('app.current_user_id', NULL)  # defensive reset
    if bearer present:
        payload = decode_access_token(...)   # no DB
        user_id = UUID(payload['sub'])
        set_config('app.current_user_id', user_id, true)
    yield session
    finally: session.rollback(); session.close()

get_current_user(request_db, credentials):
    if no token -> AuthError
    user = SELECT users WHERE id = user_id    # users_read_self applies
    if not user or not user.is_active -> AuthError

get_clinic_context(request_db, user, clinic_id):
    membership = SELECT clinic_memberships
                 WHERE user_id=user.id AND clinic_id=:clinic_id AND status='active'
    if none -> Forbidden
    clinic = membership.clinic (visible via clinic_isolation)
    if clinic inactive -> Forbidden
    set_config('app.current_clinic_id', clinic.id, true)   # only after validation
    doctor/patient profile lookups (now clinic-scoped)
    return ClinicContext
```

Routes change from `Depends(get_db_with_rls_context)` + `Depends(get_clinic_context_with_rls)` to
`Depends(get_request_db)` + `Depends(get_clinic_context)` (or a combined
`get_tenant_context` that returns `(context, db)`). `get_db_with_rls_context`,
`get_current_user_with_request` and the `_with_rls` role helpers are removed/aliased. FastAPI
dependency caching guarantees the same `Session` is injected into both dependencies.

**Pre-login identity lookups.** Authenticated routes never need an email lookup. Only
login/forgot/reset/verify/register need to find a user/token *before* a user context exists. Design
options are in B2.

**Security implications.** The user context is derived from a verified token, not from a header.
Membership is validated before the clinic GUC is set. A forged clinic id in the path cannot set
the GUC because validation happens first. A forged `app.current_clinic_id` at the DB level still
returns that clinic's rows (documented RLS limitation).

**Required tests.**
- Login success/failure/disabled account; no user enumeration.
- `/auth/me` works; cross-clinic `403`; nonexistent clinic `403/404`.
- Forged `clinic_id` path with valid token → `403`, and no rows from the forged clinic.
- Token for a deleted/disabled user → `401`.
- Dependency identity: the session used for `resolve_clinic` is the same object as the route `db`.
- No-context query under runtime role → `0` rows.

**Rollback.** Restore previous dependencies behind a flag; route diff is mechanical.

---

### B2 / D2 — Pre-login auth path

**Problem.** `authenticate` selects `users` by email with no context. `rotate_session`,
`reset_password`, `verify_email` select by token hash with no context. `register` and `staff`
creation insert `users` with no INSERT policy.

**Options**

| Option | Summary | Pros | Cons |
|---|---|---|---|
| A. `SECURITY DEFINER` functions (recommended) | `app.auth_user_by_email`, `app.auth_session_by_hash`, `app.auth_token_by_hash`, `app.register_user`, `app.user_by_email_for_staff`; fixed `search_path`, owner executes, only `EXECUTE` granted to the app role | Least privilege; no BYPASSRLS role; exact operation allowlist; SQL injection in one function cannot read arbitrary tables | SQL code in migrations; must harden search_path and function ACLs; owner/FORCE interaction (see B4) |
| B. Dedicated `clinicflow_auth` role | LOGIN role with `BYPASSRLS`, grants only on `users`, `auth_sessions`, `auth_tokens`; separate engine | Simple app code | BYPASSRLS role defeats the "no bypass for ordinary requests" goal; full-column read if auth code is injected |
| C. Pre-auth policy flag | Policy `TO clinicflow_app USING (app.auth_phase='login')` | No privileged SQL | The flag is caller-set and forgeable; effectively disables `users` protection during auth |

**Recommended design (A).** Functions:

```sql
-- owner = migrator; SECURITY DEFINER; SET search_path = pg_catalog, public, pg_temp
app.auth_user_by_email(email text) RETURNS TABLE(id uuid, password_hash text, is_active bool)
app.auth_session_by_hash(token_hash text) RETURNS TABLE(user_id uuid, revoked_at timestamptz, expires_at timestamptz)
app.auth_token_by_hash(token_hash text, purpose text) RETURNS TABLE(user_id uuid, used_at timestamptz, expires_at timestamptz)
app.register_user(email text, password_hash text, full_name text, phone text) RETURNS uuid
app.user_by_email_for_staff(email text) RETURNS uuid
```

- `REVOKE ALL ON FUNCTION ... FROM PUBLIC`; `GRANT EXECUTE ... TO clinicflow_app`.
- Functions return only the columns the caller needs (no `SELECT *`).
- After `register_user` returns an id, the route sets `app.current_user_id` to that id and creates
  the session/patient/membership under normal policies.
- Staff creation uses `user_by_email_for_staff` or `register_user`; it never gets a generic
  `SELECT users` grant.
- If a function owner is subject to FORCE RLS, give the function owner a dedicated
  `clinicflow_auth_owner` with `BYPASSRLS` (not superuser, no LOGIN) — see B4. This is the only
  BYPASSRLS role in the design and it owns no tables.

**Security implications.** The app role still cannot `SELECT users WHERE email=...`; it can only
call parameterized functions that return the minimum fields. Password verification stays in Python.
Function result caching/planning is stable (`STABLE`). `search_path` is fixed to prevent shadowing.

**Required tests.**
- Direct `SELECT ... FROM users` as runtime → `0` rows / permission denied.
- Login works; wrong password/unknown email → same 401 shape.
- Refresh rotation + reuse detection; reset/verify one-time tokens.
- Registration creates user + optional patient/membership + session.
- Function ACLs: `PUBLIC` has no `EXECUTE`; runtime has only allowlisted functions.
- `search_path` hardening test (create a hostile `public.users`? not in schema; assert function
  definition contains `SET search_path`).

**Rollback.** Drop functions in a new migration; revert auth service to owner session only in the
disposable environment.

---

### B3 / D5 — Platform-admin authorization and data path

**Problem.** The platform console needs cross-tenant data, but every tenant policy is clinic-scoped
and the admin check itself runs without context.

**Options**

| Option | Summary | Pros | Cons |
|---|---|---|---|
| A. Aggregate/status functions (recommended) | `app.platform_clinic_overview()`, `app.platform_stats()`, `app.set_clinic_status(clinic_id,status,reason,actor)` as `SECURITY DEFINER`; endpoints call them after `get_platform_admin` | No BYPASSRLS; no raw cross-tenant rows in the app; minimal new policy surface; admin check remains app-level + DB-backed | Platform features must fit the function contract; SQL changes for new fields |
| B. Dedicated `clinicflow_platform` login role | Separate engine with SELECT on clinics/memberships/users and write grants; no BYPASSRLS; explicit `TO clinicflow_platform` policies | Flexible future console queries; role-separated | More policies; role can read raw tenant rows; two credentials/engines; app-level check must gate session creation |
| C. Platform branch in every tenant policy | `OR EXISTS (SELECT 1 FROM platform_admins WHERE user_id=current_user_id())` | One runtime role; simple queries | Widens every policy; platform/admin clinic access no longer separate; harder to audit |

**Recommended design (A).** The platform UI currently only needs: clinic metadata + per-clinic
counts, global stats, status update, notifications to clinic admins, audit write. A function
contract covers all of it:

```text
app.is_platform_admin(user_id uuid) -> bool          -- used by get_platform_admin
app.platform_clinic_overview() -> setof (clinic metadata, counts, last_appointment_at)
app.platform_stats(since timestamptz) -> (totals, collections)
app.set_clinic_status(actor uuid, clinic uuid, status text, reason text) -> void
```

- `app.is_platform_admin` is `STABLE`, `SECURITY DEFINER`, returns only a boolean.
- `get_platform_admin` uses the authenticated user id (JWT) and calls the function on the runtime
  session. It does not read `platform_admins` directly and does not trust any GUC other than the
  validated user id.
- `set_clinic_status` writes the clinic row, per-admin notifications, and the audit row atomically;
  the app role gets no direct `UPDATE clinics`, `INSERT notifications`, or `UPDATE/DELETE audit`.
- If the console later needs raw rows, add option B rather than widening every policy.

**Security implications.** A non-admin cannot obtain cross-tenant results even with a valid token.
A SQL-injection bug in platform endpoint SQL calls only the allowlisted functions. The function
owner must bypass RLS only for these aggregates (B4).

**Required tests.**
- Non-admin `GET /platform/clinics` and `/platform/stats` → `403` before any query.
- Admin sees both seeded clinics; counts match seeded data.
- Status update persists, writes exactly one audit row and one notification per active clinic admin.
- Runtime role cannot `SELECT` all clinics/patients directly.
- Function ACLs and `search_path`.

**Rollback.** Revert endpoints to a disabled feature flag; drop functions.

---

### B4 / D6 — FORCE ROW LEVEL SECURITY

**Problem.** All 26 tenant tables are owned by the migration role and `relforcerowsecurity=false`.
A non-superuser owner (a likely production migration role) bypasses every policy.

**Options**

| Option | Summary | Pros | Cons |
|---|---|---|---|
| A. FORCE + migrator BYPASSRLS (recommended) | `ALTER TABLE ... FORCE ROW LEVEL SECURITY` for 26 tables; migration/seed role is a non-superuser with `BYPASSRLS` and no table ownership? (it must own tables to migrate) | Owner is forced for ordinary roles; explicit migration exception; testable | Migrator needs BYPASSRLS; superusers always bypass (documented) |
| B. FORCE + temporary `NO FORCE` in data migrations | Every seed/data migration toggles NO FORCE/FORCE | Migrator needs no BYPASSRLS | Easy to leave a table unprotected on error; DDL locks; error-prone |
| C. No FORCE, startup assertion only | Assert runtime != owner and runtime has no BYPASSRLS | No migrator BYPASSRLS | An accidental owner connection still bypasses silently; weaker than the gate asks for |

**Recommended design (A).**

- New migration: `ALTER TABLE <t> FORCE ROW LEVEL SECURITY` for the 26 tenant tables; keep
  `alembic_version` unforced.
- Introduce a dedicated `clinicflow_migrator` (test: `clinicflow_test_admin`) with `BYPASSRLS`,
  `NOSUPERUSER`, no `CREATEROLE` after bootstrap. It owns the schema and runs Alembic/seed.
- Runtime remains `NOBYPASSRLS` and owns nothing. Startup assertion (B5) rejects a runtime role
  that owns tables or has `BYPASSRLS`.
- Owner-control test: `SET ROLE` to a non-superuser owner with no context must return 0 rows; with
  a clinic context, only that clinic's rows. (Superuser bypass is expected and is why runtime must
  not be superuser.)
- Document that `BYPASSRLS` on the migrator is a deliberate, narrow exception and that it has no
  LOGIN path in the app.

**Security implications.** FORCE closes the "owner silently bypasses" hole. The migrator
credential becomes high-value; it must never be in the app environment. `BYPASSRLS` is still an
attribute; keep it out of the runtime/worker/platform/public roles.

**Required tests.**
- `relforcerowsecurity = true` on all 26.
- Non-superuser owner no-context → 0; context A → only A.
- Migrator can seed; runtime cannot.
- App role policies unchanged before/after; full negative suite.
- `alembic_version` remains accessible to the migrator only.

**Rollback.** A new migration `NO FORCE` + restore grants; explicitly documented as destructive
for tenant isolation.

---

### B5 / D7, D10 — `SET LOCAL` and transaction-scoped context

**Problem.** Context is set once, but requests commit mid-flight. `app/db/rls.py` also uses
`SET LOCAL ... = :param`, which PostgreSQL does not accept as a bind parameter.

**Options**

| Option | Summary | Pros | Cons |
|---|---|---|---|
| A. `after_begin` replay (recommended) | Store `{user_id, clinic_id}` in `session.info`; SQLAlchemy `after_begin` listener runs `SELECT set_config(..., true)` for each new transaction | Survives commits/rollbacks/savepoints; no pool leak; works with existing `is_local=true` | Listener must be installed once per session factory; context object lifetime must be clear |
| B. `is_local=false` + reset on checkin | Session-level GUC, reset in `get_db` finally / pool `checkin` | Simple | Any missed reset leaks cross-request; rejected |
| C. One transaction per request (no mid-request commits) | Remove all `db.commit()` until end | Strongest atomicity | Large refactor; changes API semantics; not required for isolation |

**Recommended design (A).**

```python
def _apply_rls(session, transaction):
    ctx = session.info.get("rls_context", {})
    session.execute(text("SELECT set_config('app.current_user_id', :v, true)"), {"v": ctx.get("user_id") or ""})
    session.execute(text("SELECT set_config('app.current_clinic_id', :v, true)"), {"v": ctx.get("clinic_id") or ""})

event.listen(Session, "after_begin", _apply_rls)   # or on the sessionmaker's Session class
```

- `set_user_context(db, user_id)` / `set_clinic_context(db, clinic_id)` update `session.info` and
  execute `set_config` immediately for the current transaction.
- `set_config(..., true)` still clears on transaction end; the listener restores it at the next
  `BEGIN`, so post-commit queries keep the same principal.
- `get_request_db` always `rollback()` + `close()`; `is_local=true` guarantees no pool leak even if
  cleanup fails.
- Delete `app/db/rls.py` (or rewrite it to `select set_config(...)` and add a regression test that
  no `SET LOCAL ... :param` exists).
- Never set `current_clinic_id` before membership validation; never accept it from a request.

**Security implications.** Eliminates the "post-commit query silently returns zero / writes with
no context" class of bugs. It also means a transaction restart cannot accidentally drop back to
an owner/blank context.

**Required tests.**
- Create → commit → `refresh`/read in the same request sees the row.
- Commit → query another clinic's row → 0.
- Rollback → next transaction still has the context.
- Savepoint error → context intact; no leak after close.
- Pooled connection reuse: request A with clinic A, then request B with no context → 0.
- Malformed UUID in context → error, connection returned clean.
- Static guard: `SET LOCAL .* :` absent.

**Rollback.** Remove listener and restore one-shot setting (only in disposable DB).

---

### B6 / D9 — Middleware and startup

**Problem.** `CorrelationMiddleware` violates Starlette's ASGI constructor contract; the app cannot
serve a request. `RLSContextMiddleware` has the same defect and an unsafe path-derived clinic id.

**Options**

| Option | Summary | Pros | Cons |
|---|---|---|---|
| A. Pure ASGI middleware (recommended) | `__init__(self, app)`, `async __call__(scope, receive, send)` | Correct, cheap, no `BaseHTTPMiddleware` task/contextvar issues | More verbose than `dispatch` |
| B. `BaseHTTPMiddleware` | `__init__` inherited; implement `dispatch` | Familiar | Extra task boundaries; known contextvar/streaming caveats |

**Recommended design (A).**

- Rewrite `CorrelationMiddleware` as pure ASGI; keep `X-Correlation-ID` header behavior and
  `request.state.correlation_id`.
- Rewrite `RLSContextMiddleware` as pure ASGI **or delete it**. It must not be registered; if kept,
  its docstring must say it is not a trust boundary and it must never set a clinic id from the URL.
- Add a smoke test: `TestClient(app).get("/api/v1/health")` → 200, `X-Correlation-ID` present,
  `X-Request-ID` present.
- Add a factory test that imports `app.main:create_app` and asserts the middleware stack builds.
- Add upper bounds/constraints for `fastapi`/`starlette` (and keep `pip check` in CI). The
  contract bug is independent of versions, but pinning prevents silent shape changes.

**Security implications.** Removing the unsafe RLS middleware prevents a future wiring from
trusting an unvalidated path id. Correlation IDs are not authorization inputs.

**Required tests.**
- App startup + health request.
- Correlation header round-trip; generated vs supplied id.
- `app.user_middleware` does not contain `RLSContextMiddleware`.
- A request that raises still returns the correlation id (if feasible).

---

### B7 / D13, D14 — Test harness and catalog assertions

**Problem.** `pg_policies.policydef` does not exist; several tests only count policies; the
`db` fixture is a superuser, so the fail-closed test cannot observe RLS.

**Design.**

- Use `pg_policies.qual`, `with_check`, `roles`, `cmd`, `permissive`. Assert:
  - every policy targets `clinicflow_app` (not `PUBLIC`, not the owner);
  - clinic-scoped policies contain `app.current_clinic_id()` and `IS NOT NULL`;
  - user-scoped policies contain `app.current_user_id()` and `IS NOT NULL`;
  - platform/audit policies match the B3 design (or are `xfail` with a precise reason until B3
    lands);
  - no policy is `FOR ALL TO PUBLIC`.
- Split the test DB roles:
  - `TEST_DATABASE_URL` = migration/owner URL (recreate + Alembic + seed);
  - `TEST_RUNTIME_DATABASE_URL` = runtime URL (used by the app and DB-level RLS tests);
  - `alembic/env.py`/conftest must use the migration URL explicitly, never the runtime URL.
- `test_fail_closed_behavior_without_context`: run on a runtime-role session in its own
  transaction; assert `count(*) = 0`.
- `test_context_isolation`: use `SELECT set_config('app.current_user_id', :v, true)` inside a
  transaction; reset by rollback; assert only the clinic's rows.
- Add a test that the runtime role is not the owner and has no `BYPASSRLS`/`SUPERUSER`.
- Add a test that the app engine's `current_user` equals the runtime role (no accidental owner
  connection).
- Keep the existing migration regression guards; add a guard that no `policydef` query exists.

**Security implications.** Tests now exercise the same role as production and cannot pass by
accident on a superuser connection. No policy is weakened to make a test pass.

**Required tests.** The full matrix in §8.

---

### B8 / D16 — Public endpoints

**Problem.** Public directory/availability/booking run with no context.

**Options**

| Option | Summary | Pros | Cons |
|---|---|---|---|
| A. Public resolve functions + clinic context (recommended) | `app.public_clinic_directory()`, `app.public_clinic_by_slug(slug)` (active only) as `SECURITY DEFINER`; after resolve, set `current_clinic_id` for reads/writes | Same runtime role; no new login role; only public columns/functions exposed | Function contract; public writes need clinic context before insert |
| B. `clinicflow_public` role + policies | Separate role/engine; `clinics` policy `status='active'`, etc. | Flexible | New credentials/engine; policy surface; booking still needs clinic context |
| C. Add public policies to runtime role | `clinics` SELECT `status='active'` for everyone | Small diff | Widens tenant policy for all authenticated requests; directory becomes a side effect |

**Recommended design (A).** Resolve the slug through a function that returns only active clinics
and public fields. Set `app.current_clinic_id` from the resolved clinic id (not from the request
body), then run availability/booking under the normal clinic policies. Public booking can read
doctors/services/schedules and insert patients/appointments for exactly that clinic. Rate limiting
and the existing `allow_public_booking` check remain.

**Security implications.** A public request cannot choose an arbitrary clinic id; it can only
resolve an active slug to that clinic. Suspended clinics are invisible. The public path cannot read
other clinics' data because the clinic GUC is set only after resolution.

**Required tests.**
- Directory returns only active clinics; suspended hidden.
- Availability/booking for an active slug works.
- Slug injection / unknown slug → 404.
- Booking body cannot override `clinic_id`.
- Cross-clinic read after public resolve → 0/403.

---

### B9 / D17 — Worker and CLI

**Problem.** Worker/CLI use `SessionLocal()` with no context. Outbox, reminders and global
(`clinic_id IS NULL`) mail are invisible under RLS.

**Options**

| Option | Summary | Pros | Cons |
|---|---|---|---|
| A. Per-clinic iteration + narrow functions (recommended) | Worker lists active clinics via a function; for each clinic sets clinic context and processes outbox/reminders; global rows via `app.claim_global_outbox(limit)` | No BYPASSRLS; least privilege; auditable | More app code; one transaction per clinic; global rows still need a function |
| B. `clinicflow_worker` role with BYPASSRLS | Separate engine; worker queries all rows | Simple | BYPASSRLS role; any worker SQL bug sees all tenants |
| C. `clinicflow_worker` + explicit `TO clinicflow_worker` policies | Policies for outbox/reminders/notifications | No BYPASSRLS | New policy family; must constrain writes |

**Recommended design (A).** Worker uses the runtime role + a `clinicflow_worker` login that is a
member of `clinicflow_app` (same policies). Functions:
`app.active_clinic_ids()`, `app.claim_global_outbox(limit)`. Per-clinic processing sets
`app.current_clinic_id`; the advisory lock remains cluster-wide. CLI seed/repair continues to use
the migrator role and is never part of the app process.

**Security implications.** No worker role can read arbitrary tenants; a bug in per-clinic
processing is bounded by the clinic context.

**Required tests.**
- Outbox rows for clinic A are processed only with A's context; B's rows untouched.
- Global password-reset mail is claimed exactly once.
- Reminder scheduling per clinic; no cross-tenant rows.
- Worker role attributes; advisory lock still prevents double processing.

---

### B10 / D11, D12, D18–D20 — Policy and grant gaps

**Recommended policy changes (new migration):**

1. `clinics`: add `UPDATE` policy for active `clinic_admin` members:
   `id IN (SELECT clinic_id FROM clinic_memberships WHERE user_id=current_user_id() AND role='clinic_admin' AND status='active')`
   with a matching `WITH CHECK`. No app `INSERT`/`DELETE` on `clinics` (platform function owns
   creation/deletion).
2. `users`: no `INSERT` policy for the app role (use B2 functions). Replace table-level `UPDATE`
   with column-level `GRANT UPDATE (full_name, phone) ON users TO clinicflow_app`; keep
   `users_update_self` row policy. Password/email/verification changes go through auth functions.
3. `clinic_memberships`: split `SELECT` (self or clinic) from writes. Writes only via a
   staff-scoped `WITH CHECK` that proves the caller is an active clinic admin in the same clinic,
   or via a `SECURITY DEFINER` function. Never allow `user_id=current_user_id()` alone to insert a
   membership.
4. `platform_admins`: `SELECT` self only; no app `INSERT/UPDATE/DELETE`. Provisioning is an
   ops/migrator action.
5. `notifications`: add `AND app.current_clinic_id() IS NOT NULL` to the clinic branch of
   `WITH CHECK`; keep self notifications.
6. `audit_logs`: app role gets `SELECT, INSERT` only; revoke `UPDATE, DELETE` (tamper resistance).
7. `idempotency_keys`: remove `scope='global'` from the app policy, or scope global keys to a
   dedicated system role; the module is currently unused, so prefer removal/disable until it is
   wired to the request context.
8. `app` schema: `GRANT USAGE ON SCHEMA app TO clinicflow_app`; revoke default `EXECUTE` on the
   `app` functions from `PUBLIC`; grant only the allowlisted functions.
9. Replace `GRANT ... ON ALL TABLES` / default privileges with an explicit table list, and exclude
   `alembic_version`, `audit_logs` write privileges, and future unknown tables. Add a review step
   for new tables.

**Security implications.** Closes self-escalation paths, protects audit integrity, and makes
grants reviewable. Column-level grants are enforced by PostgreSQL and cannot be bypassed by the
app role.

**Required tests.**
- Non-admin `PATCH /clinics/{id}` → 403/0 rows.
- User cannot change `is_active`, `is_verified`, `email`, `password_hash` via a profile update.
- User cannot insert a membership for themselves into another clinic; admin can add staff.
- User cannot insert into `platform_admins`.
- App role cannot `DELETE`/`UPDATE` `audit_logs`.
- `scope='global'` idempotency row is not readable by an arbitrary tenant.
- `PUBLIC` cannot execute `app` functions; runtime can execute only the allowlist.

---

### B11 / D15 — Runtime role configuration and startup validation

**Design.**

- Settings (`app/core/config.py`):
  - `database_url` — migration/owner URL, used by Alembic/seed only.
  - `database_runtime_url` — required in `production`/`staging`; app engine uses it.
  - `database_platform_url`/`database_worker_url` only if B3/B9 choose separate roles.
  - `database_runtime_role` — explicit; no derivation from the URL in production.
- `app/db/session.py` builds `runtime_engine` from `database_runtime_url`; `migration_engine` is
  never imported by request code.
- Startup validation (`app/db/validate.py`, called from `create_app` before serving):
  - `current_user` == configured runtime role;
  - `NOT rolsuper`, `NOT rolbypassrls`, `NOT rolcreaterole`, `NOT rolcreatedb`;
  - owns zero tables in `public`;
  - is a member of `clinicflow_app`;
  - all 26 tenant tables have `relrowsecurity` (and `relforcerowsecurity` once B4 lands);
  - every policy's `roles` includes `clinicflow_app` and none targets `PUBLIC`;
  - `app` functions exist and are executable;
  - fail closed with a precise error, not a warning.
- Health endpoint reports DB connectivity + role, without leaking credentials.
- `.env.example` documents the split; tests set both URLs.

**Security implications.** Prevents the two silent failure modes: running the app as the owner
(RLS bypassed) or as a role without the policy membership (all queries denied). Makes the role
contract testable.

**Required tests.**
- Startup fails for `SUPERUSER`, `BYPASSRLS`, owner, non-member, missing RLS, missing FORCE,
  policy targeting `PUBLIC`.
- Startup succeeds with the correct runtime role.
- App requests use `current_user = clinicflow_rls_runtime`.
- No code path imports the migration engine from request modules (static test).

---

## 7. Sequencing (small changes, each independently reviewable)

| # | Change | Fixes | Depends on | Gate impact |
|---|---|---|---|---|
| 1 | Middleware ASGI fix + smoke test + dependency upper bounds | D9 | — | API can start |
| 2 | Test harness split (migration vs runtime role) + catalog assertions (`qual`/`with_check`) + static guards | D13, D14 | 1 | Baseline becomes meaningful |
| 3 | Request-scoped session + `after_begin` context replay + remove `db/rls.py` misuse | D1, D7, D8, D10 | 2 | Tenant path works under RLS |
| 4 | Auth path (security-definer functions) | D2, D3 | 3 | Login/refresh/reset/verify pass |
| 5 | Clinic context validation on the same session | D4 | 3 | Cross-clinic API denial |
| 6 | Platform admin functions + `get_platform_admin` | D5 | 4 | Platform gate |
| 7 | Policy/grant hardening (clinics update, users columns, memberships, audit, app ACLs) | D11, D12, D18–D20 | 4,5 | No escalation paths |
| 8 | Public endpoints via resolve functions + clinic context | D16 | 3,5 | Public booking works |
| 9 | Worker/CLI role + per-clinic processing + global functions | D17 | 3 | Background works |
| 10 | Runtime role config + startup validation | D15 | 1–9 | Fail-fast, no owner fallback |
| 11 | FORCE RLS migration + migrator BYPASSRLS + owner-control test | D6 | 10 | G2 FORCE item |

Items 1–2 are non-security-behaviour changes (startup/tests). Item 3 onward changes security
behaviour and needs explicit approval for the design choices in §9.

Suggested checkpoint after each item: `ruff` on touched files, `tests/test_rls_migration.py`,
`tests/test_rls_enforcement.py` (once startup is fixed), DB-level negative suite, and a short
report (files, rationale, security implication, commands, results, unresolved risks).

---

## 8. Verification matrix for G2

| Gate | Test |
|---|---|
| Auth success/failure | login 200/401, disabled 401, refresh rotation/reuse, reset/verify one-time |
| Cross-clinic API denial | GET/POST/PATCH/DELETE on clinic B with clinic A token → 403/404; no data leak |
| Platform-admin minimal scope | non-admin 403; admin sees only aggregate/clinic metadata; no raw patient rows |
| Missing/invalid context fail-closed | runtime session no context → 0 rows; malformed UUID → error; no owner fallback |
| Cross-tenant insert/update/delete | DB-level `INSERT`/`UPDATE 0`/`DELETE 0` for A against B; API denial |
| Aggregates | `count/sum/max` under A context exclude B |
| Grants/ownership | runtime `NOSUPERUSER/NOBYPASSRLS/NOCREATEROLE/NOCREATEDB`; owns no tables; policies target `clinicflow_app` |
| FORCE RLS | `relforcerowsecurity=true` ×26; non-superuser owner control blocked |
| Transaction/savepoint | context survives commit/rollback; no pool leak; post-commit refresh works |
| Startup/suite | app builds and serves; `test_rls_migration.py` + `test_rls_enforcement.py` + full suite green |

G2 stays **PARTIAL** until the E2E HTTP tests (`tests/test_rls_enforcement.py`) and the DB-level
negative suite pass against the runtime role.

---

## 9. Decisions requested before Phase B

1. **Auth mechanism:** approve `SECURITY DEFINER` functions (recommended) or a dedicated
   `clinicflow_auth` role with `BYPASSRLS`?
2. **Platform path:** approve aggregate/status functions (recommended) or a dedicated
   `clinicflow_platform` role? If functions, are the current `/platform/*` response shapes
   sufficient (clinic metadata + counts + global totals)?
3. **FORCE RLS:** approve FORCE on all 26 tables plus a `BYPASSRLS` migrator role, or defer FORCE
   and keep only the startup assertion?
4. **Worker:** approve per-clinic iteration + narrow global functions (recommended) or a
   `BYPASSRLS` worker role?
5. **Phase B scope:** implement items 1–11, or only the minimum to unblock G2 (1–6, 10, 11)?
6. **Test data:** continue using the existing disposable DBs and seeded demo data (no real patient
   data), with the runtime URL split from the migration URL.

---

## 10. Explicit non-actions

- No production/shared database was contacted; port 5432 was never used.
- No policy was relaxed, no RLS disabled, no owner/superuser connection was introduced for app
  traffic.
- No commit/push/deploy.
- No schema/role changes were made in Phase A; only this document (and the tracker pointer) were
  written.
