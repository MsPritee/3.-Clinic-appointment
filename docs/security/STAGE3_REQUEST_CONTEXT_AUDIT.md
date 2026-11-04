# Stage 3 — Request-Scoped RLS Context Audit & Implementation Record

**Status:** IMPLEMENTED / VERIFIED at the request-session and context level
**Date:** 2026-10-28
**Gate:** G2 remains **PARTIAL** (authentication, platform admin, and full E2E HTTP isolation are later stages)
**Scope:** disposable PostgreSQL cluster `clinicflow-rls-test` (`127.0.0.1:55432`), DB
`clinicflow_rls_test`; `backend/` working tree only.
**Non-scope:** production/shared databases, port 5432, deployments, commits, pushes,
weakening any RLS policy, removing negative tests, using a superuser/table-owner session
for ordinary requests, broad `BYPASSRLS` for application requests.

---

## 1. Defects addressed

| # | Defect | Fix |
|---|---|---|
| D1 | `get_db_with_rls_context` returned a generator object instead of a `Session`. | The old name is now an alias of the generator dependency `get_request_db`; every route receives the yielded `Session`. |
| D2 | Identity/membership validation used independent no-context sessions, so `users`/`clinic_memberships` were invisible under RLS. | One request session; the user GUC is set from the verified token before the user lookup, and membership validation runs on the same session. |
| D3 | `get_current_user` read a `user_id` from token but did not establish any DB context. | `get_token_identity` decodes the token; `create_request_session` sets `app.current_user_id` with `set_config(..., true)` before the first query. |
| D4 | The URL `clinic_id` was stored in `request.state` and trusted by the DB dependency. | `resolve_clinic` validates active membership and clinic status, and only then sets `app.current_clinic_id`; the DB dependency no longer reads a clinic id from request state. |
| D5 | `resolve_clinic` performed doctor/patient lookups before clinic context existed. | Clinic context is set after membership + clinic-status validation and before profile lookups. |
| D7 | `SET LOCAL ... = :param` in `app/db/rls.py` is invalid PostgreSQL syntax. | Rewritten to `SELECT set_config(:name, :value, true)`; a regression test rejects the old pattern in both `session.py` and `rls.py`. |
| D10 | `set_config(..., true)` is cleared by mid-request commits, so later queries silently lost context. | `RLSSession.after_begin` replays `session.info["rls_context"]` for every new transaction, including nested transactions. |

## 2. Request lifecycle

```text
HTTP Bearer JWT
  -> get_token_identity        decode/validate token, return subject UUID only
  -> get_request_db            SessionLocal() -> set_config('app.current_user_id', sub, true)
       |                       yield the single Session for the request
       +-> get_current_user    SELECT users WHERE id = sub        (users_read_self)
       +-> get_clinic_context  validate active membership/clinic status
       |                       THEN set_config('app.current_clinic_id', validated id, true)
       |                       THEN doctor/patient profile lookups
       +-> route               tenant queries on the same Session
  finally: rollback() + close()
```

- **Route/service layer owns commits.** Existing `db.commit()` calls are unchanged.
- **Dependency owns rollback and close.** Uncommitted work is discarded; the physical
  connection cannot retain `is_local=true` GUCs when returned to the pool.
- **No privileged validation session.** Auth and membership checks use the same restricted
  runtime session as the route.
- **Fail closed.** Missing/invalid token, unknown/disabled user, missing/invalid membership,
  unknown clinic, and suspended clinic all stop before tenant data is returned.

## 3. Context replay semantics

`RLSSession` stores `{"user_id": ..., "clinic_id": ...}` in `session.info`. The
`after_begin` listener writes both values with `set_config(name, value, true)`:

| Boundary | Behavior |
|---|---|
| First query | Listener applies empty context, then the helpers apply the request context. |
| `COMMIT` | LOCAL values are cleared; the next query begins a transaction and the listener replays the request context. |
| `ROLLBACK` | Same as commit: replay uses the validated context stored on the session. |
| `SAVEPOINT` failure | Subtransaction rollback does not change `session.info`; the original validated clinic context remains. |
| Session close | `rollback()` + `close()`; the next request gets a clean session and empty context. |
| Pool reuse | A session with no context replays empty GUCs and sees `0` tenant rows. |

Multi-clinic switching is not used by tenant endpoints: each request accepts exactly one
validated clinic. `/auth/me` sets context per active membership only for its own
doctor/patient profile lookup.

## 4. Files changed

1. `backend/app/db/session.py`
   - `RLSSession`, `after_begin` replay, `set_user_context`, `set_clinic_context`,
     `clear_rls_context`, `create_request_session`.
   - `SessionLocal` uses `RLSSession`.
   - `get_db_with_rls` and `RLSContext` now delegate to the bind-safe helpers.
2. `backend/app/db/rls.py`
   - Removed parameterised `SET LOCAL`; uses `set_config(...)`.
   - Removed the broken `before_execute` listener; `set_rls_on_session` delegates to the
     supported helpers.
3. `backend/app/api/deps.py`
   - `get_token_identity`, single-session `get_request_db`.
   - Aliases: `get_db_with_rls_context = get_request_db`,
     `get_clinic_context_with_rls = get_clinic_context`,
     `get_current_user_with_request = get_current_user`.
   - `get_clinic_context` validates membership via `resolve_clinic`; no URL-derived trust.
4. `backend/app/services/tenancy.py`
   - `resolve_clinic` sets clinic context after validation and before profile lookups.
   - `accesses_for_user` scopes each active membership's clinic before doctor/patient id
     lookups.
5. `backend/app/api/v1/auth.py`
   - `/auth/me` and `/auth/resend-verification` use the request session.
6. `backend/tests/test_request_context.py`
   - 21 Stage 3 tests (session injection, identity, membership, URL swap, commits,
     rollbacks, savepoints, pool reuse, static `SET LOCAL` guard).

No migration was added or changed; the migration head remains `b4e7c2a91d38`.

## 5. Verification

Environment:

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://clinicflow_test_admin:test@127.0.0.1:55432/clinicflow_rls_test'
$env:TEST_RUNTIME_DATABASE_URL='postgresql+psycopg://clinicflow_rls_runtime:test@127.0.0.1:55432/clinicflow_rls_test'
$env:RLS_ENABLED='true'
```

Run pytest invocations **sequentially**, not concurrently: the `conftest.py` `database`
fixture drops and recreates `clinicflow_rls_test` for each pytest process, so two
simultaneous runs race on `CREATE DATABASE` (an environment artifact, not a product
defect).

Commands and results:

```text
python -m pytest tests/test_request_context.py -q
21 passed

python -m pytest tests/test_startup.py tests/test_rls_migration.py \
       tests/test_authorization_escalation.py tests/test_request_context.py -q
74 passed, 1 xfailed   (the strict xfail is the deferred platform-admin clinics branch)

python -m pytest tests/test_rls_corrections.py::TestSessionContextSetting -q
3 passed               (with TEST_ENV=true)

python -m ruff check app/db/session.py app/db/rls.py app/api/deps.py \
       app/services/tenancy.py app/api/v1/auth.py tests/test_request_context.py
All checks passed.
```

Evidence:

- Tests run through the `clinicflow_rls_runtime` role (conftest fails if the app engine is
  not the restricted role).
- `test_tenant_dependencies_receive_real_session` asserts `isinstance(db, Session)` and that
  the clinic GUC/info is the validated path clinic.
- `test_pooled_connection_does_not_leak_context` uses `pool_size=1` and asserts the same
  `pg_backend_pid()` across three sessions on one physical connection: session 1 sees only
  Sunrise rows; session 2 sees empty identity, empty clinic setting, and `0` patients;
  session 3 sets a Lakeside context and sees Lakeside rows but `0` Sunrise rows. This
  proves both directions — no leak out of a request and no stale Sunrise scope surviving
  into a different tenant.
- Cross-clinic URL, unknown clinic, platform-admin-without-membership, missing token,
  malformed token, and unknown-user token all fail closed with `401`/`403`.
- Sunrise owner reads sunrise patients/services; the same token is denied on the lakeside
  URL.
- `/auth/me` works on the request session and returns the doctor profile id inside its
  validated clinic context.

## 6. Unresolved risks / later stages

1. **Pre-login auth remains blocked.** `login`, `register`, refresh, password reset, and
   email verification still use no-context `get_db()`. Narrow `SECURITY DEFINER` auth
   functions are Stage 4. Tests here mint tokens directly.
2. **Platform-admin paths remain blocked.** `get_platform_admin` still reads
   `platform_admins` on a no-context session and fails closed; `/platform/*` data paths
   still need aggregate/status functions (Stage 4).
3. **Full E2E HTTP isolation** (`tests/test_rls_enforcement.py`) still depends on login and
   is not claimed here.
4. **RLS GUCs remain settable by arbitrary SQL on the runtime connection.** Membership
   validation is an API guarantee; RLS cannot distinguish a validated clinic id from a
   forged one. Runtime connection/credential controls remain a later-stage requirement.
5. **Route commits are still per-route.** The replay makes them safe for context, but
   partial request writes remain possible; changing that is outside Stage 3.
6. **Pre-existing test data assumptions** in `tests/test_security.py` (owner has no
   lakeside membership) are unchanged and still fail three tests.
7. **Pre-existing static migration checks** in `tests/test_rls_corrections.py` still flag
   comments/legacy policy text; they are not Stage 3 behavior tests.
8. **Missing `ForbiddenError` imports** in some route-local role helpers (`clinic.py`,
   `billing.py`, `queue.py`) can turn a role denial into a `500`. This is fail-closed and
   pre-dates Stage 3; it should be fixed with the Stage 4 route cleanup.
9. **Runtime role still has test-only `CREATEROLE`/`CREATEDB`.** Removal remains Stage 5.

## 7. Rollback

Revert the six application/test files above. No schema or policy change was made, so no
database downgrade is required for Stage 3.
