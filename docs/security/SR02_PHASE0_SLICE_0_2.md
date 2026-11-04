# SR-02 Phase 0, Slice 0.2 — Dedicated Platform Credential (SR-02b)

**Status:** **IMPLEMENTED** and **VERIFIED** on the disposable database only.
**Date:** 2026-11-01
**Authorisation:** project owner approved Phase 0.2 only: create the dedicated
`clinicflow_platform` role, grant it F12–F15, and revoke F12–F15 from the clinic
runtime credential. No other Phase 0 item was started.
**Review record:** `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` §3.4.3,
`docs/security/STAGE4_SECURITY_REMEDIATION.md` §15.
**Gate:** G2 remains **`PARTIAL`**.

---

## 1. Scope and authorisation

| Authorised (this slice) | Not authorised / not done |
|---|---|
| Create `clinicflow_platform` with least-privilege attributes | Phase 0.3 auth-role split |
| `USAGE` on schema `app`; `EXECUTE` on F12–F15 only | Phase 0.5 guard-GUC removal |
| Revoke `EXECUTE` on F12–F15 from `clinicflow_app` | Phase 0.6 auth-session DML revocation |
| Route `/platform/*` through a dedicated DSN/session | Phase 0.7/0.8, Phase 1 trusted context |
| Fail closed (503) when the platform DSN is absent | Any table/column privilege for the platform role |
| One reversible Alembic migration + focused tests | Any other policy, grant, role, function, or ownership change |
| Tracker + this record | Commit, push, deploy |

Slice 0A (`b1d4f6a90c72`) and slice 0.1 (`c2e8b47f1a63`) are preserved as parent
revisions and were not downgraded by this implementation.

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

All implementation and verification DB commands targeted `127.0.0.1:55432` only.
Host `5432`, `clinicflow`, `chalkmate-postgres`, and any shared/production database
were **not** contacted. No credential or connection string was printed.

---

## 3. Baseline (captured before any change)

**Alembic head:** `c2e8b47f1a63`. **Policies:** 29. **RLS tables:** 26. **Forced:** 0.
**Platform role:** **absent**.

| Function | Owner | SECURITY DEFINER | Explicit ACL before |
|---|---|---|---|
| F11 `app.is_platform_admin()` | `clinicflow_definer` | true | `clinicflow_definer=X, clinicflow_app=X` |
| F12 `app.assert_platform_admin()` | `clinicflow_definer` | true | `clinicflow_definer=X, clinicflow_app=X` |
| F13 `app.platform_clinic_overview(timestamptz)` | `clinicflow_definer` | true | `clinicflow_definer=X, clinicflow_app=X` |
| F14 `app.platform_stats(timestamptz)` | `clinicflow_definer` | true | `clinicflow_definer=X, clinicflow_app=X` |
| F15 `app.platform_set_clinic_status(uuid, text, text)` | `clinicflow_definer` | true | `clinicflow_definer=X, clinicflow_app=X` |

No `PUBLIC` grant existed on any of them. `clinicflow_rls_runtime` inherited
`clinicflow_app` (`inherit_option=true`), so it was effectively executable too.
Memberships: `clinicflow_rls_runtime → clinicflow_app` and
`clinicflow_test_admin → clinicflow_app` only.

**Dependency check:** the platform HTTP routes execute only F12–F15 plus
`SELECT` on the function result set; they never read platform tables directly.
F11 is called on the runtime path for the `/auth/me` `is_platform_admin` flag.
**Decision: separating the platform routes requires no identity-model change and no
broad table privilege for the new role.**

---

## 4. Design

### 4.1 Trust boundary

1. Authentication still happens on the **runtime** session: the access token is
   verified server-side and the user row is loaded there
   (`get_current_user` / `get_request_db`).
2. The `/platform/*` dependency (`get_platform_admin`) and the route handlers run
   on a **separate platform engine/session** built from `DATABASE_PLATFORM_URL`.
   Only `app.current_user_id` is applied; the clinic GUC stays empty.
3. F12 re-derives platform-admin authority from the `platform_admins` row inside a
   `SECURITY DEFINER` function. The platform credential itself has **no** table or
   column grants, so it cannot read tenant data even if a route is miswritten.
4. If `DATABASE_PLATFORM_URL` is missing, the route raises a typed
   `PlatformDatabaseNotConfigured` and the API returns
   `503 PLATFORM_UNAVAILABLE`. It **never** falls back to the runtime engine.
5. The platform DSN is read only by the platform session factory. It is never
   included in a response, log line, exception message, or clinic-facing path.

### 4.2 Deploy order (from the decision brief)

1. Provision the `clinicflow_platform` secret and `DATABASE_PLATFORM_URL` in the
   deployment secret store (never in source).
2. Apply the migration **after** the application build that understands
   `DATABASE_PLATFORM_URL` is available, so the revoke and the routing switch
   happen together. A running old build would lose F12–F15.
3. Verify the platform health path, then retire the old runtime usage.

### 4.3 Why F11 is deliberately left on the runtime credential

F11 (`app.is_platform_admin()`) is read-only, returns a boolean, and feeds the
`/auth/me` UI flag. It is **not** an authorization boundary: F12 performs the
actual assertion, and the platform data functions independently return no rows for
non-admins. It is therefore kept executable by `clinicflow_app` so the clinic
session can display the flag without opening the platform DSN.

---

## 5. Change implemented

**New migration:**
`backend/alembic/versions/d3a7f1c9b205_sr02_phase0_02_platform_credential.py`

| Field | Value |
|---|---|
| Revision | `d3a7f1c9b205` |
| Down revision | `c2e8b47f1a63` |
| Revision slug | `sr02_phase0_02_platform_credential` |
| Head before | `c2e8b47f1a63` |
| Head after | `d3a7f1c9b205` |

Upgrade (executed text, password never in SQL text):

```sql
CREATE ROLE clinicflow_platform LOGIN
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
-- If the role already exists, ALTER ROLE re-asserts the same attributes.

-- Password (only when DATABASE_PLATFORM_PASSWORD is supplied):
SELECT set_config('app.sr02_platform_password', :password, true);
DO $$
DECLARE v_password text := current_setting('app.sr02_platform_password');
BEGIN
    IF v_password IS NOT NULL AND v_password <> '' THEN
        EXECUTE format('ALTER ROLE clinicflow_platform PASSWORD %L', v_password);
    END IF;
END $$;
SELECT set_config('app.sr02_platform_password', '', true);

GRANT USAGE ON SCHEMA app TO clinicflow_platform;

REVOKE ALL   ON FUNCTION app.assert_platform_admin() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.assert_platform_admin() TO clinicflow_platform;
REVOKE EXECUTE ON FUNCTION app.assert_platform_admin() FROM clinicflow_app;

-- Same three statements for:
--   app.platform_clinic_overview(timestamptz)
--   app.platform_stats(timestamptz)
--   app.platform_set_clinic_status(uuid, text, text)
```

The password is supplied through a **transaction-local GUC via a bind parameter**
and quoted server-side with `format('%L', ...)`. It never appears in the migration
text, in a SQL string, or in a failing statement's error detail. When the role
already exists and no password is supplied, the migration leaves the existing
password untouched.

The migration then fails loudly (`RuntimeError`) unless: role attributes are
`(LOGIN, NOSUPERUSER, NOINHERIT, NOCREATEROLE, NOCREATEDB, NOBYPASSRLS)`; the role
has zero memberships and is not a member of `clinicflow_app`; it has `USAGE` and no
`CREATE` on schema `app`; it can execute F12–F15 and cannot execute F11; the app
role can execute F11 and cannot execute F12–F15; the runtime role (when
`DATABASE_RUNTIME_ROLE` is set) cannot execute F12–F15; and the platform role has
zero table grants.

Downgrade:

```sql
-- For each of F12-F15:
REVOKE EXECUTE ON FUNCTION <fn> FROM clinicflow_platform;
GRANT  EXECUTE ON FUNCTION <fn> TO clinicflow_app;

REVOKE USAGE ON SCHEMA app FROM clinicflow_platform;
ALTER ROLE clinicflow_platform NOLOGIN NOSUPERUSER NOCREATEDB
    NOCREATEROLE NOINHERIT NOBYPASSRLS;
```

The role object is **not dropped**. This avoids invalidating live sessions and stale
role OIDs, and leaves a clean roll-forward path. Downgrade re-verifies that the app
regained F12–F15, the platform role lost them and its schema `USAGE`, and the role is
`NOLOGIN`.

---

## 6. Application changes

| File | Change |
|---|---|
| `backend/app/core/config.py` | New `database_platform_url` setting (empty by default) |
| `backend/app/db/session.py` | Lazy platform engine/session factory, `PlatformDatabaseNotConfigured`, `get_platform_engine`, `reset_platform_engine`, `create_platform_session`, `create_platform_request_session` |
| `backend/app/api/deps.py` | New `get_platform_db` (503 fail-closed); `get_platform_admin` moved to the platform session |
| `backend/app/api/v1/platform.py` | `/platform/*` routes depend on `get_platform_db` |
| `backend/.env.example` | `DATABASE_PLATFORM_URL` placeholder with a fail-closed note |

The platform engine is created lazily and keyed by the configured URL, so a missing
or changed DSN never reuses a stale engine. It uses the same `RLSSession` class but
only receives `app.current_user_id`; no clinic context is set.

---

## 7. Verification results

### 7.1 Final state (measured after the full suite and probe round-trip)

| Check | Expected | Observed |
|---|---|---|
| Head | `d3a7f1c9b205` | **`d3a7f1c9b205`** (`alembic current` and `heads`) |
| Policy count | 29 (unchanged from 0.1) | **29** |
| RLS tables / forced | 26 / 0 | **26 / 0** |
| `clinicflow_platform` attributes | `LOGIN`, all privileged attributes false | `(True, False, False, False, False, False)` |
| Platform memberships | 0 | **0** |
| Platform → `clinicflow_app` | not a member | **not a member** |
| Platform schema privileges | `USAGE app=true`, `CREATE app=false` | **`(true, false)`** |
| Platform table grants | 0 | **0** |
| Platform column grants | 0 | **0** |
| Runtime schema `CREATE` (`public`/`app`) | false / false | **false / false** |
| Runtime membership | `clinicflow_app`, `inherit_option=true` | unchanged |
| 0.1 audit policy | clinic-only, no `platform_admins` | unchanged |
| `platform_admins` policies | 0 | **0** |
| `clinicflow_app` SELECT on `platform_admins` | false | **false** |

### 7.2 Effective function ACL matrix

| Function | Explicit ACL after upgrade | `clinicflow_app` | Runtime | `clinicflow_platform` |
|---|---|---|---|---|
| F11 `is_platform_admin()` | `{definer=X, clinicflow_app=X}` | **true** | **true** | **false** |
| F12 `assert_platform_admin()` | `{definer=X, clinicflow_platform=X}` | **false** | **false** | **true** |
| F13 `platform_clinic_overview(timestamptz)` | `{definer=X, clinicflow_platform=X}` | **false** | **false** | **true** |
| F14 `platform_stats(timestamptz)` | `{definer=X, clinicflow_platform=X}` | **false** | **false** | **true** |
| F15 `platform_set_clinic_status(uuid,text,text)` | `{definer=X, clinicflow_platform=X}` | **false** | **false** | **true** |

All five remain `SECURITY DEFINER`, owned by `clinicflow_definer`.

### 7.3 Behaviour under the real credentials

| Scenario | Expected | Observed |
|---|---|---|
| Platform session `current_user` | `clinicflow_platform` | `clinicflow_platform` |
| F12 as platform admin | void | void |
| F12 as clinic owner | `42501` | `42501` |
| F13/F14 as platform admin | 2 clinics / `clinics_total=2` | 2 / 2 |
| F13/F14 as non-admin | empty | empty |
| F15 as non-admin | empty, no status change | empty, `active` unchanged |
| Platform role direct table read (`public.users`) | `42501` | `42501` |
| Platform role F11 | `42501` | `42501` |
| Runtime F11 as platform admin | true | true |
| Runtime F12/F13/F14/F15 as platform admin | `42501` each | `42501` each |
| Runtime `clinicflow_app` SELECT on `platform_admins` | denied | denied |

### 7.4 HTTP routing

| Scenario | Expected | Observed |
|---|---|---|
| `GET /platform/clinics` as platform admin | 200, `sunrise` + `lakeside` | 200 |
| `GET /platform/stats` as platform admin | 200, `clinics_total >= 2` | 200 |
| `PATCH /platform/clinics/{id}/status` | 200, status applied and restorable | 200 |
| Platform route as non-admin | 403 `FORBIDDEN` | 403 |
| Platform route with `DATABASE_PLATFORM_URL` unset | 503 `PLATFORM_UNAVAILABLE` | 503 |
| Clinic route / `/auth/me` with platform DSN unset | still 200 (runtime only) | 200 |
| Engine bound to platform role | yes, distinct from runtime | yes |

A 200 on `/platform/*` is only possible on the new credential, because the runtime
credential can no longer execute F12–F15.

### 7.5 Tests (sequential, one process at a time)

| Run | Result |
|---|---|
| Focused 0.2: `tests/test_sr02_phase0_02.py` | **16 passed in 22.66s** |
| Related subset: `test_sr02_phase0_0a.py`, `test_sr02_phase0_01.py`, `test_rls_migration.py`, `test_stage4_functions.py`, `test_stage4_http.py`, `test_startup.py`, `test_request_context.py` | **92 passed, 21 skipped, 1 xfailed** |
| Full suite (single process) | **244 passed, 49 skipped, 1 xfailed in 102.67s** |
| Ruff `check` on changed Python files | **All checks passed** |

Previous full-suite baseline was `227 passed, 49 skipped, 1 xfailed`; this slice adds
16 focused tests plus the updated Stage 4 platform assertions. Skips and the xfail are
the pre-existing platform/worker/Stage 4b–4c set. `ruff format --check` still reports
pre-existing formatting differences across many unrelated files; no wholesale
formatting was applied.

Focused coverage:

1. platform role attributes are least privilege;
2. zero memberships in either direction;
3. schema `USAGE` only, no `CREATE`;
4. only F12–F15 executable, F11 not;
5. zero table and column grants;
6. platform session runs as `clinicflow_platform`;
7. runtime cannot execute any of F12–F15 (`42501`);
8. platform cannot execute F11;
9. platform cannot read tables directly;
10. F12 accepts an admin and rejects a non-admin;
11. F13/F14 return aggregates for an admin;
12. `/platform/clinics`, `/stats`, and PATCH work through the platform credential;
13. non-admin gets 403 on platform routes;
14. clinic routes and `/auth/me` still use the runtime credential;
15. missing platform DSN returns 503 while clinic routes keep working;
16. the platform engine is bound to the platform role and the same database.

### 7.6 Migration round-trip

1. Upgrade `c2e8b47f1a63 → d3a7f1c9b205` succeeded; post-checks passed.
2. `downgrade c2e8b47f1a63` succeeded: head `c2e8b47f1a63`, role `NOLOGIN`, no schema
   `USAGE`, F12–F15 back on `clinicflow_app` and absent from the platform role.
3. Re-upgrade succeeded: head `d3a7f1c9b205`, role `LOGIN`, the approved ACL matrix
   restored exactly.
4. The Stage 4a force probe also downgrades below this revision and re-upgrades; the
   final state after the full suite was re-measured and matches §7.1.

Because downgrade only sets the role `NOLOGIN` (it does not drop it), pooled platform
connections survive the round-trip and HTTP tests after the probe continue to pass.

---

## 8. Files changed

| File | Change |
|---|---|
| `backend/alembic/versions/d3a7f1c9b205_sr02_phase0_02_platform_credential.py` | **New** — reversible 0.2 migration |
| `backend/app/core/config.py` | `database_platform_url` setting |
| `backend/app/db/session.py` | Platform engine/session and fail-closed guard |
| `backend/app/api/deps.py` | `get_platform_db`; `get_platform_admin` on the platform session |
| `backend/app/api/v1/platform.py` | `/platform/*` uses `get_platform_db` |
| `backend/.env.example` | `DATABASE_PLATFORM_URL` placeholder |
| `backend/tests/test_sr02_phase0_02.py` | **New** — 16 focused Phase 0.2 tests |
| `backend/tests/conftest.py` | Platform URL validation, env wiring, engine-role checks, fixtures |
| `backend/tests/test_stage4_functions.py` | Platform-session function tests and force probe |
| `backend/tests/test_rls_migration.py` | F11 vs F12–F15 ACL expectations |
| `backend/tests/test_sr02_phase0_01.py` | F11-only runtime assertion after 0.2 |
| `docs/security/SR02_PHASE0_SLICE_0_2.md` | **New** — this record |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Status summary and new §15 |

No other policy, grant, role, function, ownership, RLS flag, or migration changed.

---

## 9. Confirmation that no other security boundary changed

- All 29 policies: **untouched** (no policy was created, altered, or dropped).
- RLS-enabled tables / `FORCE RLS`: **untouched** (26 / 0).
- F11 definition, ownership, and grants: **untouched**.
- F12–F15 definitions and ownership: **untouched**; only their `EXECUTE` grantees
  changed.
- Slice 0.1 state (`audit_isolation` clinic-only, no `platform_admins` policy, no
  app `SELECT` on `platform_admins`): **preserved and re-verified**.
- Slice 0A runtime-role attributes: **preserved** (all privileged flags false).
- `auth_sessions` / `auth_tokens`, the guard trigger, and ownership: **untouched**.
- No production or shared database was accessed or modified; all DB work used
  `127.0.0.1:55432`.
- No credential or connection string was printed. The role password is read only
  from `DATABASE_PLATFORM_PASSWORD` at migration time and is never stored in the
  migration.
- No commit, push, or deployment.

---

## 10. Residual risks

1. **Dedicated credentials do not solve platform authorization by themselves.**
   F11 still reads `app.current_user_id`, and that GUC can be set by any SQL caller
   on the runtime connection. A caller who can execute SQL can impersonate a
   platform admin for F11 (returning `true`) and, more importantly, can set the
   clinic GUC. F12–F15 re-check the `platform_admins` row as the definer, so they
   still deny a non-admin, but the context itself is not authenticated. Closing this
   requires the Phase 1 trusted-context work.
2. **Tenant-context forgery remains.** A runtime SQL caller can still set
   `app.current_clinic_id` and read that clinic's rows. Unchanged by this slice.
3. **The platform DSN is a high-value secret.** It must live only in the deployment
   secret store, never in the clinic-facing runtime environment, source, logs, or
   error responses. `get_platform_db` returns 503 without leaking configuration.
4. **Deployment ordering matters.** The revoke and the application routing switch
   must ship together. If an old build without `DATABASE_PLATFORM_URL` handling
   serves traffic after the migration, `/platform/*` will fail closed (503) rather
   than silently using the runtime credential — a safe but visible outage.
5. **Downgrade re-widens the platform surface.** It restores F12–F15 to the clinic
   credential and leaves the platform role object present but inert (`NOLOGIN`).
   Treat any downgrade as a security event requiring a named approver.
6. **F11 is still an advisory flag on the clinic credential.** It must not be used
   as an authorization check anywhere; F12 and the per-function non-admin checks
   are the boundary.

**G2 remains `PARTIAL`.** This slice separates the platform database credential and
removes F12–F15 from the clinic runtime credential. It does not make the database an
authorization boundary for tenant or platform identity; that is Phase 1.

---

## 11. Is Phase 0.2 safe to approve?

**Yes, with these conditions:**

1. Treat any downgrade as a security event: it restores F12–F15 to `clinicflow_app`
   and must be followed by the approved re-upgrade.
2. Deploy the credential and the application routing together; never fall back to
   the runtime DSN.
3. Do not overstate the result: F11/GUC impersonation and tenant-context forgery
   remain until Phase 1, so G2 stays `PARTIAL` and Phase 0.3/0.5–0.8 still require
   separate approval.

**Phase 0.2: complete and safe to approve. Stopping before Phase 0.3 as instructed.**
