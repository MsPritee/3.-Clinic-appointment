# SR-02 Phase 0, Slice 0.3 — Dedicated Authentication Credential

**Status:** **IMPLEMENTED** and **VERIFIED** on the disposable database only.
**Date:** 2026-11-02
**Authorisation:** project owner approved Phase 0.3 only: establish a dedicated,
least-privilege authentication credential, move F1
`app.auth_credential_for_login(text)` off the clinic runtime role, and route that
lookup through a dedicated session. No other Phase 0 item was started.
**Review record:** `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` §3.4.4
and blockers B1/B2/B4.
**Gate:** G2 remains **`PARTIAL`**.

---

## 1. Scope and authorisation

| Authorised (this slice) | Not authorised / not done |
|---|---|
| Create `clinicflow_auth` with least-privilege attributes | Phases 0.5–0.8 or Phase 1 |
| `USAGE` on schema `app`; `EXECUTE` on F1 only | Any table/column privilege for the auth role |
| Revoke `EXECUTE` on F1 from `clinicflow_app` | Moving F2/F7/F8 or `build_auth_response()` |
| Dedicated auth engine/session for the F1 lookup | Trusted tenant-context verification |
| Fail closed (503 `AUTH_UNAVAILABLE`) when the auth DSN is absent | Any policy, RLS flag, ownership, or unrelated grant change |
| One reversible Alembic migration + focused tests | Registration/password-reset RLS repair (Phase 4b) |
| Tracker + this record | Commit, push, deploy |

Previous slices are preserved as parent revisions and were not downgraded by this
implementation: 0A `b1d4f6a90c72`, 0.1 `c2e8b47f1a63`, 0.2 `d3a7f1c9b205`.

---

## 2. Environment

| Item | Value |
|---|---|
| Container | `clinicflow-rls-test` (`postgres:16`), host `127.0.0.1:55432` → container `5432` |
| Database | `clinicflow_rls_test` |
| Admin / migration login | `clinicflow_test_admin` (SUPERUSER, test-only) |
| Runtime login | `clinicflow_rls_runtime` (member of `clinicflow_app`) |
| Policy role | `clinicflow_app` (NOLOGIN) |
| Definer | `clinicflow_definer` (NOLOGIN, BYPASSRLS) |
| Platform login | `clinicflow_platform` (LOGIN, least-privilege, no memberships) |
| Authentication login | `clinicflow_auth` (LOGIN, least-privilege, no memberships) |

All DB commands targeted `127.0.0.1:55432` only. Host `5432`, `clinicflow`,
`chalkmate-postgres`, and any shared/production database were **not** contacted.
No credential, password, hash, token, or connection string was printed.

Test credentials (disposable only):

| Variable | Role | Purpose |
|---|---|---|
| `TEST_DATABASE_URL` | `clinicflow_test_admin` | Migration/admin |
| `TEST_RUNTIME_DATABASE_URL` | `clinicflow_rls_runtime` | Clinic runtime |
| `TEST_PLATFORM_DATABASE_URL` | `clinicflow_platform` | Platform routes |
| `TEST_AUTH_DATABASE_URL` | `clinicflow_auth` | F1 lookup only |
| `DATABASE_AUTH_PASSWORD` | — | Migration-time role secret; never logged |

---

## 3. Baseline (captured before any change)

**Alembic head:** `d3a7f1c9b205`. **Policies:** 29. **Auth role:** **absent**.
**Tenant table grants for `clinicflow_app`:** 94.

| Function | Explicit ACL before | App | Runtime |
|---|---|---|---|
| F1 `app.auth_credential_for_login(text)` | `{definer=X, clinicflow_app=X}` | true | true |
| F2 `app.auth_record_login(uuid)` | `{definer=X, clinicflow_app=X}` | true | true |
| F7 `app.auth_rotate_session(text,text,timestamptz,text,text)` | `{definer=X, clinicflow_app=X}` | true | true |
| F8 `app.auth_revoke_session(text)` | `{definer=X, clinicflow_app=X}` | true | true |
| F11 `app.is_platform_admin()` | `{definer=X, clinicflow_app=X}` | true | true |
| F12–F15 platform functions | `{definer=X, clinicflow_platform=X}` | false | false |

`PUBLIC` had no `EXECUTE` on any of these. `clinicflow_rls_runtime` inherits
`clinicflow_app` (`inherit_option=true`), so every app grant was effectively a
runtime grant too.

**Login lifecycle inspection.** `authenticate()` (`backend/app/services/auth.py`)
performs the F1 lookup, Argon2 verification in Python, `set_user_context`, F2, and
`user_by_id`. The `/auth/login` route (`backend/app/api/v1/auth.py`) then calls
`create_session` (inserts `auth_sessions`), commits, and builds the response via
`build_auth_response()` → `accesses_for_user()` (memberships, clinics, doctors,
patients) and F11. Refresh uses F7, logout F8, `/auth/me` uses the runtime session,
and `/platform/*` uses the platform credential.

**Decision: the F1-only split is safe.** Only F1 returns password hashes. F2, F7,
F8, session creation, identity/membership loading, and response construction need
the tenant policies and therefore stay on the runtime credential. Moving them
would require broad table grants or policy changes outside this slice. No stop
condition was encountered.

---

## 4. Design

### 4.1 Trust boundary

1. `/auth/login` starts on the ordinary **runtime** session
   (`get_anonymous_request_db`, built from `DATABASE_URL`).
2. `authenticate()` opens a **short-lived auth session** from
   `DATABASE_AUTH_URL`, executes F1 once, materializes the returned row, and closes
   the session **before** password verification and before the rest of the request.
3. Argon2 verification runs in Python on the returned hash. An unknown email uses
   the dummy hash so the missing-account and wrong-password paths are equivalent.
4. After a successful check, the runtime session receives `app.current_user_id`,
   executes F2, and loads the identity with `user_by_id`.
5. The route creates the refresh session, commits, and builds the response on the
   runtime session. F7 (refresh), F8 (logout), `/auth/me`, and clinic routes also
   remain on the runtime credential.
6. Platform routes remain on the **platform** credential. The three credentials
   are separate engines, separate DSNs, and separate database roles.
7. If `DATABASE_AUTH_URL` is missing, `AuthDatabaseNotConfigured` is converted to
   `503 AUTH_UNAVAILABLE`. There is **no fallback** to the runtime engine.

### 4.2 Why only F1

F1 is the only login function that exposes password hashes. It is
`SECURITY DEFINER` and reads `users` as `clinicflow_definer`, so no policy change
or table grant is needed. F2/F7/F8 contain no hashes, and the response builder
reads tenant tables that are protected by policies targeting `clinicflow_app`.
Keeping those operations on the runtime credential preserves the approved
F1-only split and avoids widening the auth role.

The auth credential receives **no table or column privileges**. “F1 only” is
scoped to the 12 privileged Stage 4a functions. The pre-existing `PUBLIC`
`EXECUTE` on the trivial GUC helpers (`app.current_user_id()`,
`app.current_clinic_id()`) is unchanged and out of scope.

### 4.3 Secret handling

The auth DSN is a high-value secret because F1 returns password hashes. It is read
only by the auth session factory. It is never exposed to browser/client code,
never logged, and never included in an exception message. The role password is
read only from `DATABASE_AUTH_PASSWORD` at migration time and applied through a
transaction-local GUC plus server-side `format('%L', ...)`.

### 4.4 Deploy order

1. Provision the `clinicflow_auth` secret and `DATABASE_AUTH_URL` in the
   deployment secret store.
2. Deploy the application build that opens the auth session for F1.
3. Apply the migration so the revoke and the routing switch land together. An old
   build without auth routing would fail sign-in closed (503) after the revoke.
4. Verify login, `/auth/me`, refresh, logout, and clinic routes before retiring
   any old credential.

---

## 5. Migration

**New migration:**
`backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py`

| Field | Value |
|---|---|
| Revision | `e4b7c1d9a206` (`sr02_phase0_03_auth_credential`) |
| Down revision | `d3a7f1c9b205` |
| Head before | `d3a7f1c9b205` |
| Head after | `e4b7c1d9a206` |

Upgrade (executed text; the password never appears in SQL text):

```sql
CREATE ROLE clinicflow_auth LOGIN
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
-- If the role already exists, ALTER ROLE re-asserts the same attributes.

-- Password (only when DATABASE_AUTH_PASSWORD is supplied):
SELECT set_config('app.sr02_auth_password', :password, true);
DO $$
DECLARE v_password text := current_setting('app.sr02_auth_password');
BEGIN
    IF v_password IS NOT NULL AND v_password <> '' THEN
        EXECUTE format('ALTER ROLE clinicflow_auth PASSWORD %L', v_password);
    END IF;
END $$;
SELECT set_config('app.sr02_auth_password', '', true);

GRANT USAGE ON SCHEMA app TO clinicflow_auth;

REVOKE ALL   ON FUNCTION app.auth_credential_for_login(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.auth_credential_for_login(text) TO clinicflow_auth;
REVOKE EXECUTE ON FUNCTION app.auth_credential_for_login(text) FROM clinicflow_app;
```

The migration fails loudly (`RuntimeError`) unless: role attributes are
`(LOGIN, NOSUPERUSER, NOINHERIT, NOCREATEROLE, NOCREATEDB, NOBYPASSRLS)`; the role
has zero memberships and is not a member of `clinicflow_app`; it has `USAGE` and no
`CREATE` on schema `app`; it can execute F1 and no other privileged Stage 4a
function; `clinicflow_app` cannot execute F1 but still can execute F2/F7/F8; the
runtime role (when `DATABASE_RUNTIME_ROLE` is set) cannot execute F1; `PUBLIC`
cannot execute F1; and the auth role has zero table and column grants.

Downgrade:

```sql
REVOKE EXECUTE ON FUNCTION app.auth_credential_for_login(text) FROM clinicflow_auth;
GRANT  EXECUTE ON FUNCTION app.auth_credential_for_login(text) TO clinicflow_app;
REVOKE USAGE ON SCHEMA app FROM clinicflow_auth;
ALTER ROLE clinicflow_auth NOLOGIN NOSUPERUSER NOCREATEDB
    NOCREATEROLE NOINHERIT NOBYPASSRLS;
```

The role object is **not dropped**. This avoids invalidating live auth sessions
and leaves a clean roll-forward path. Downgrade re-verifies that the app regained
F1, the auth role lost F1 and schema `USAGE`, and the role is `NOLOGIN`.

---

## 6. Application changes

| File | Change |
|---|---|
| `backend/app/core/config.py` | New `database_auth_url` setting (empty by default) |
| `backend/app/db/session.py` | Lazy auth engine/session factory, `AuthDatabaseNotConfigured`, `get_auth_engine`, `reset_auth_engine`, `create_auth_session` |
| `backend/app/services/auth.py` | `authenticate()` runs F1 on a short-lived auth session; missing DSN → 503 `AUTH_UNAVAILABLE`; F2/`user_by_id` remain on the runtime session |
| `backend/.env.example` | `DATABASE_AUTH_URL` placeholder with a fail-closed note |

The auth engine is created lazily and keyed by the configured URL, so a missing or
changed DSN never reuses a stale engine. It uses a small pool (2 + 3 overflow)
because the session lives only for the F1 call.

No route handler, response schema, refresh/revocation function, policy, or table
grant changed.

---

## 7. Verification results

### 7.1 Final state (measured after the full suite and force-probe round-trip)

| Check | Expected | Observed |
|---|---|---|
| Head | `e4b7c1d9a206` | **`e4b7c1d9a206`** (`alembic_version`) |
| Policy count | 29 (unchanged from 0.2) | **29** |
| `clinicflow_auth` attributes | `LOGIN`, all privileged attributes false | `(True, False, False, False, False, False)` |
| Auth memberships | 0 | **0** |
| Auth → `clinicflow_app` | not a member | **not a member** |
| Auth schema privileges | `USAGE app=true`, `CREATE app=false` | **`(true, false)`** |
| Auth table grants | 0 | **0** |
| Auth column grants | 0 | **0** |
| `clinicflow_app` tenant table grants | 94 (unchanged) | **94** |
| 0A runtime-role attributes | preserved | **preserved** |
| 0.1 audit/platform state | preserved | **preserved** |
| 0.2 platform role and F12–F15 | preserved | **preserved** |

### 7.2 Exact function privilege matrix after upgrade

Effective `EXECUTE` (via `has_function_privilege` on the real roles):

| Function | `clinicflow_auth` | `clinicflow_app` | Runtime | Platform | `PUBLIC` |
|---|---|---|---|---|---|
| F1 `auth_credential_for_login(text)` | **true** | **false** | **false** | **false** | **false** |
| F2 `auth_record_login(uuid)` | false | **true** | **true** | false | false |
| F7 `auth_rotate_session(...)` | false | **true** | **true** | false | false |
| F8 `auth_revoke_session(text)` | false | **true** | **true** | false | false |
| F3 `public_active_clinic_by_slug(text)` | false | **true** | **true** | false | false |
| F4 `public_clinic_directory()` | false | **true** | **true** | false | false |
| F5 `public_clinic_profile(text)` | false | **true** | **true** | false | false |
| F11 `is_platform_admin()` | false | **true** | **true** | false | false |
| F12 `assert_platform_admin()` | false | false | false | **true** | false |
| F13 `platform_clinic_overview(timestamptz)` | false | false | false | **true** | false |
| F14 `platform_stats(timestamptz)` | false | false | false | **true** | false |
| F15 `platform_set_clinic_status(uuid,text,text)` | false | false | false | **true** | false |

Explicit ACL for F1 after upgrade:
`{clinicflow_definer=X/clinicflow_definer,clinicflow_auth=X/clinicflow_definer}`.
All functions remain `SECURITY DEFINER`, owned by `clinicflow_definer`, with
`search_path=pg_catalog, public`.

### 7.3 Behaviour under the real credentials

| Scenario | Expected | Observed |
|---|---|---|
| Auth session `current_user` | `clinicflow_auth` | `clinicflow_auth` |
| F1 as auth | one approved credential row | one row |
| F1 as runtime | `42501` | `42501` |
| F2/F7/F8 as auth | `42501` each | `42501` each |
| F11/F12–F15 as auth | `42501` each | `42501` each |
| Auth direct table read (`users`, `clinics`, memberships, doctors, patients, `auth_sessions`) | `42501` each | `42501` each |
| Platform F13 as platform admin | `>= 2` clinics | `>= 2` |
| Platform F13 as auth | `42501` | `42501` |
| Login with valid credentials | 200 + user/clinics | 200 |
| Login with wrong password | 401 `INVALID_CREDENTIALS` | 401 |
| Login with unknown email | 401 `INVALID_CREDENTIALS` | 401 |
| Login without `DATABASE_AUTH_URL` | 503 `AUTH_UNAVAILABLE` | 503 |
| `/auth/me` / clinic routes | 200 on runtime | 200 |
| Refresh / logout | rotate / revoke on runtime | works |
| Existing session with auth DSN unset | still works | 200 |

### 7.4 HTTP and lifecycle

| Scenario | Expected | Observed |
|---|---|---|
| `POST /auth/login` (owner) | 200; `user`, `clinics`, `is_platform_admin`, refresh cookie | 200; sunrise `clinic_admin` membership present |
| `GET /auth/me` | 200; same identity and clinics | 200 |
| `POST /auth/refresh` | 200; rotated cookie, same user | 200 |
| `POST /auth/logout` | 200; cookie cleared; replay rejected | 200; replay 401 `SESSION_REUSED` |
| Clinic patients route | 200; tenant rows visible | 200 |
| Platform routes | 200 for admin; 403 for owner | unchanged |
| Login with auth DSN unset | 503, clinic routes still 200 | 503 / 200 |

A successful login is only possible through the auth credential, because the
runtime credential cannot execute F1.

### 7.5 Tests (sequential, one process at a time)

| Run | Result |
|---|---|
| Focused 0.3: `tests/test_sr02_phase0_03.py` | **16 passed in 21.30s** |
| Related subset: `test_sr02_phase0_0a.py`, `test_sr02_phase0_01.py`, `test_sr02_phase0_02.py`, `test_sr02_phase0_03.py`, `test_rls_migration.py`, `test_stage4_functions.py`, `test_stage4_http.py`, `test_authorization_escalation.py`, `test_api.py` | **148 passed, 1 xfailed in 62.94s** |
| Full suite (single process) | **260 passed, 49 skipped, 1 xfailed in 88.59s** |
| Ruff `check` on changed Python files | **All checks passed** |

Skips and the xfail are the pre-existing platform/worker/Stage 4b–4c set.
`ruff format --check` still reports pre-existing formatting differences across
many unrelated files; no wholesale formatting was applied.

Focused coverage:

1. auth role attributes are least privilege;
2. zero memberships in either direction;
3. schema `USAGE` only, no `CREATE`;
4. F1 executable, no other privileged function executable;
5. runtime and platform cannot execute F1;
6. F2/F7/F8 remain executable on the runtime credential;
7. zero table and column grants;
8. auth session runs as `clinicflow_auth`;
9. auth can execute F1 only and is denied F2/F7/F8/F11/F13;
10. auth cannot read clinic tables directly (`42501`);
11. platform credential still executes F13 and remains separate;
12. login returns the required user, membership, and clinic data;
13. unknown email and wrong password fail safely without a session cookie;
14. refresh, rotation, logout, and replay rejection work on the runtime credential;
15. `/auth/me` and clinic routes still work;
16. missing auth DSN returns 503 while existing sessions and clinic routes continue.

### 7.6 Migration round-trip

1. Upgrade `d3a7f1c9b205 → e4b7c1d9a206` succeeded; post-checks passed.
2. `downgrade d3a7f1c9b205` succeeded: head `d3a7f1c9b205`, role `NOLOGIN`, no
   schema `USAGE`, F1 back on `clinicflow_app` and the runtime, absent from the
   auth role; the other functions, 29 policies, and 94 app table grants were
   unchanged.
3. Re-upgrade succeeded: head `e4b7c1d9a206`, role `LOGIN`, the approved ACL matrix
   restored exactly.
4. The Stage 4a force probe also downgrades below this revision and re-upgrades;
   the final state after the full suite was re-measured and matches §7.1.

Because downgrade only sets the role `NOLOGIN` (it does not drop it), pooled auth
connections are not invalidated and roll-forward stays clean.

---

## 8. Files changed

| File | Change |
|---|---|
| `backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py` | **New** — reversible 0.3 migration |
| `backend/app/core/config.py` | `database_auth_url` setting |
| `backend/app/db/session.py` | Auth engine/session and fail-closed guard |
| `backend/app/services/auth.py` | F1 on the auth session; F2/`user_by_id` on runtime |
| `backend/.env.example` | `DATABASE_AUTH_URL` placeholder |
| `backend/tests/conftest.py` | Auth URL/role validation, env wiring, engine-role checks, `auth_role`/`auth_db` fixtures |
| `backend/tests/test_sr02_phase0_03.py` | **New** — 16 focused Phase 0.3 tests |
| `backend/tests/test_sr02_phase0_0a.py` | Runtime now asserts it cannot execute F1 |
| `backend/tests/test_rls_migration.py` | F1 auth-only ACL expectation; auth role excluded from other functions |
| `backend/tests/test_stage4_functions.py` | F1 tests use the auth session; force probe uses the auth engine and confirms runtime denial |
| `docs/security/SR02_PHASE0_SLICE_0_3.md` | **New** — this record |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Status summary and new §16 |

No other policy, grant, role, function, ownership, RLS flag, or migration changed.

---

## 9. Confirmation that no other security boundary changed

- All 29 policies: **untouched** (no policy was created, altered, or dropped).
- RLS-enabled tables / `FORCE RLS`: **untouched** (26 / 0).
- F2/F7/F8 definitions, ownership, and grants: **untouched**.
- F11 and F12–F15 definitions, ownership, and grants: **untouched**.
- 0.1 audit isolation and `platform_admins` cleanup: **preserved**.
- 0.2 platform credential separation: **preserved**.
- 0A runtime-role attributes: **preserved**.
- `auth_sessions` / `auth_tokens`, the guard trigger, and ownership: **untouched**.
- `clinicflow_app` tenant table grants: **94 → 94**.
- No production or shared database was accessed or modified; all DB work used
  `127.0.0.1:55432`.
- No credential or connection string was printed. The role password is read only
  from `DATABASE_AUTH_PASSWORD` at migration time and is never stored in the
  migration.
- No commit, push, or deployment.

---

## 10. Residual risks

1. **This does not authenticate the GUC identity.** F1 now runs on the auth
   credential, but F2, `user_by_id`, F11, and the tenant policies still read
   `app.current_user_id` / `app.current_clinic_id`. Any SQL caller on the runtime
   connection can set those GUCs. F11/GUC impersonation and tenant-context
   forgery remain until Phase 1.
2. **The auth DSN is a high-value secret.** It grants access to password hashes
   through F1. It must live only in the deployment secret store, never in source,
   client code, logs, or error responses. Treat any exposure as a credential
   compromise.
3. **Deployment ordering matters.** The revoke and the application routing switch
   must ship together. An old build without auth routing will fail sign-in closed
   (503) after the revoke rather than silently using the runtime credential.
4. **Downgrade re-widens the credential surface.** It restores F1 to
   `clinicflow_app` and leaves `clinicflow_auth` present but inert (`NOLOGIN`).
   Treat any downgrade as a security event requiring a named approver.
5. **Registration and password-reset flows remain pre-existing broken under RLS.**
   They were not in scope for 0.3 and remain a Phase 4b item.
6. **Role password rotation is operational.** The migration sets the password only
   when `DATABASE_AUTH_PASSWORD` is supplied; rotating it is a deployment action,
   not an application feature.
7. **The auth role is cluster-wide.** Downgrade sets it `NOLOGIN` rather than
   dropping it, so another database in the same cluster could see the inert role.
   No privileges remain on it after downgrade.

**G2 remains `PARTIAL`.** This slice removes the password-hash oracle from the
clinic runtime credential and gives it a dedicated least-privilege identity. It
does not make the database an authorization boundary for tenant identity; that is
Phase 1.

---

## 11. Is Phase 0.3 safe to approve?

**Yes, with these conditions:**

1. Treat any downgrade as a security event: it restores F1 to `clinicflow_app` and
   must be followed by the approved re-upgrade.
2. Deploy the credential and the application routing together; never fall back to
   the runtime DSN.
3. Keep the auth DSN out of client code, logs, and error responses.
4. Do not overstate the result: F11/GUC impersonation and tenant-context forgery
   remain until Phase 1, so G2 stays `PARTIAL` and Phase 0.5–0.8 still require
   separate approval.

**Phase 0.3: complete and safe to approve. Stopping before Phase 0.5 as instructed.**
