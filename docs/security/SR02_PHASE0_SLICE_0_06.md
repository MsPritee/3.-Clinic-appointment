# SR-02 Phase 0, Slice 0.6 — Auth Session Creation Is Function-Gated

**Status:** **IMPLEMENTED** and **VERIFIED** on the disposable database only.
**Date:** 2026-11-02
**Authorisation:** project owner approved Phase 0.6 only (decision brief §3.4.7,
blocker B4, acceptance tests N8 / P4 / P5): add the `app.auth_create_session(...)`
definer function, move login's refresh-session creation onto it, and revoke the
runtime credential's direct `INSERT`/`UPDATE` on `auth_sessions`. No other Phase 0
item was started.
**Review record:** `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` §3.4.7,
§3.5 rollback summary, acceptance tests N8 / P4 / P5, and blocker B4.
**Gate:** G2 remains **`PARTIAL`**.

---

## 1. Scope and authorisation

| Authorised (this slice) | Not authorised / not done |
|---|---|
| `CREATE OR REPLACE FUNCTION app.auth_create_session(...)` (`SECURITY DEFINER`, owner `clinicflow_definer`, pinned `search_path`) | Phase 1 identity-ledger work |
| `REVOKE ALL ON FUNCTION ... FROM PUBLIC`, `GRANT EXECUTE ... TO clinicflow_auth`, `REVOKE EXECUTE ... FROM clinicflow_app` | Any `auth_tokens` grant change (deferred to Stage 4b, blocker B4) |
| `REVOKE INSERT, UPDATE ON public.auth_sessions FROM clinicflow_app` (runtime inherits the app membership, so the effective runtime DML is removed) | New `auth`/`platform` credential split beyond the approved pieces |
| Login routing: `create_session()` executes `app.auth_create_session` on the dedicated auth engine | Worker credential / outbox claim functions (Phase 3) |
| Focused negative and positive tests for session creation, refresh reuse, logout | Broad `UPDATE` on `users`, broad table grants, policy changes |
| Update the stage tracker + this record | Commit, push, deploy; production secret rotation |

Preserved parent revisions: 0A `b1d4f6a90c72`, 0.1 `c2e8b47f1a63`, 0.2
`d3a7f1c9b205`, 0.3 `e4b7c1d9a206`, 0.5 `f7a1c9d2e480`. None was downgraded during
implementation.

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

All DB commands targeted `127.0.0.1:55432`. Host `5432`, `clinicflow`,
`chalkmate-postgres`, and every shared/production database were **not** contacted.
No credential, password, hash, token, or connection string was printed.

---

## 3. Baseline and investigation

**Alembic head before:** `f7a1c9d2e480`. **Policies:** 29. **RLS tables:** 26,
**forced:** 0. **`clinicflow_app` table grants:** 94.

### 3.1 The actual surface before the change

The baseline held `INSERT, SELECT, UPDATE` on `public.auth_sessions` (and
`INSERT, SELECT, UPDATE` on `public.auth_tokens`) for the ordinary
`clinicflow_app` role, which the runtime login inherits. Login inserted refresh
sessions through the ORM on the runtime session; the runtime credential could
therefore create or overwrite session rows, and the dedicated auth credential
executed no session function at all.

The approved proposal in the decision brief (§3.4.7) defined
`app.auth_create_session(p_user_id uuid, p_token_hash text, p_expires_at timestamptz,
p_user_agent text, p_ip text) RETURNS uuid` as `LANGUAGE sql
SECURITY DEFINER SET search_path = pg_catalog, public`, with the user-bound insert
behind the exclusive `EXECUTE` grant and a deploy order of function → login switch →
revoke.

### 3.2 Deviation from the proposed SQL, and why it was accepted

The shipped implementation keeps the approved parameter list and semantics but uses
a **PL/pgSQL body** (fail-closed validation, row-count check) in line with the already
approved `app.auth_rotate_session` (F7) style, instead of the brief's plain
`LANGUAGE sql` insert. The `INSERT ... SELECT ... WHERE u.id = p_user_id AND
u.is_active AND p_token_hash IS NOT NULL AND p_expires_at > now() AND
p_expires_at <= now() + interval '90 days' RETURNING id;` predicate is preserved
inside the PL/pgSQL `IF` guard, and the function additionally verifies that exactly
one row landed before returning its id.

---

## 4. Design

### 4.1 Shipped function

`backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py`

```sql
CREATE OR REPLACE FUNCTION app.auth_create_session(
    p_user_id uuid,
    p_token_hash text,
    p_expires_at timestamptz,
    p_user_agent text,
    p_ip text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    v_session_id uuid;
    v_inserted integer;
BEGIN
    IF p_token_hash IS NULL
        OR p_expires_at IS NULL
        OR p_expires_at <= pg_catalog.now()
        OR p_expires_at > pg_catalog.now() + interval '90 days'
    THEN
        RAISE EXCEPTION 'invalid session creation request' USING ERRCODE = '22023';
    END IF;

    INSERT INTO public.auth_sessions (
        id, user_id, token_hash, expires_at, user_agent, ip_address, created_at
    )
    SELECT pg_catalog.gen_random_uuid(), u.id, p_token_hash, p_expires_at,
           NULLIF(pg_catalog.left(p_user_agent, 512), ''),
           NULLIF(pg_catalog.left(p_ip, 64), ''),
           pg_catalog.now()
    FROM public.users u
    WHERE u.id = p_user_id AND u.is_active;

    SELECT count(*) INTO v_inserted
    FROM public.auth_sessions s
    WHERE s.token_hash = p_token_hash;

    IF v_inserted <> 1 THEN
        RAISE EXCEPTION 'no session could be created for the given user';
    END IF;

    SELECT s.id INTO v_session_id
    FROM public.auth_sessions s
    WHERE s.token_hash = p_token_hash;

    RETURN v_session_id;
END;
$$;
```

- Owner: `clinicflow_definer`. `SECURITY DEFINER` with `SET search_path =
  pg_catalog, public`. `SECURITY INVOKER` is not used, so the pinned search path
  removes unqualified-name hijack from the definer body.
- Fail-closed validation: rejects a null token hash or an expiry outside
  `(now(), now() + 90 days]` with SQLSTATE `22023` before any insert; inserts only
  for an existing **active** user (`users.is_active`); verifies the insert landed
  exactly once before returning the new session id.

### 4.2 ACL matrix (function)

| Principal | `has_function_privilege(..., 'EXECUTE')` on
`app.auth_create_session(uuid, text, timestamptz, text, text)` |
|---|---|
| `clinicflow_definer` | **true** (owner) |
| `clinicflow_auth` | **true** (this slice) |
| `clinicflow_app` | **false** (revoked) |
| `clinicflow_rls_runtime` | **false** (inherited from the app membership, revoked) |
| `clinicflow_platform` | **false** |
| `PUBLIC` | **false** (`REVOKE ALL ... FROM PUBLIC`) |

### 4.3 ACL matrix (table)

| Principal | `auth_sessions` INSERT | UPDATE | SELECT |
|---|---|---|---|
| `clinicflow_app` | **false** (revoked this slice) | **false** (revoked this slice) | retained (pre-existing) |
| `clinicflow_rls_runtime` (member of app) | **false** (via inheritance, now effective) | **false** (via inheritance, now effective) | retained (via inheritance) |
| `clinicflow_auth` | **false** (never had it) | **false** | **false** |
| `clinicflow_definer` | true (owner) | true (owner) | true (owner) |
| `PUBLIC` | **false** (no grant) | **false** | false |

### 4.4 Session lifecycle

- **Login:** `authenticate()` (F1 via the auth engine) → `create_session()` generates
  the raw refresh token, opens a short-lived session on the auth DSN, executes
  `SELECT app.auth_create_session(:user_id, :token_hash, :expires_at, :user_agent, :ip)`,
  commits, closes the auth session, then mints the access token and sets the refresh
  cookie. The raw token is returned to the caller only as the cookie value; only its
  SHA-256 hash is persisted.
- **Refresh:** `rotate_session()` still calls `app.auth_rotate_session` (F7) on the
  runtime session; unchanged.
- **Logout:** `revoke_session()` still calls `app.auth_revoke_session` (F8) on the
  runtime session; unchanged.

The bounded window enforced by the function is `(now(), now() + 90 days]`; the login
path uses `settings.refresh_token_days` (7 days), which is inside the approved bound.

---

## 5. Migration

**New migration:** `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py`

| Field | Value |
|---|---|
| Revision | `d2e4f7a1b903` (`sr02_phase0_06_auth_session_creation`) |
| Down revision | `f7a1c9d2e480` |
| Head before | `f7a1c9d2e480` |
| Head after | `d2e4f7a1b903` |

Upgrade:

1. `CREATE OR REPLACE FUNCTION app.auth_create_session(uuid, text, timestamptz, text, text)`.
2. `ALTER FUNCTION ... OWNER TO clinicflow_definer`.
3. `REVOKE ALL ON FUNCTION ... FROM PUBLIC;`
4. `GRANT EXECUTE ON FUNCTION ... TO clinicflow_auth;`
5. `REVOKE EXECUTE ON FUNCTION ... FROM clinicflow_app;`
6. `REVOKE INSERT, UPDATE ON public.auth_sessions FROM clinicflow_app;`
7. Post-checks: owner, `prosecdef`, pinned `proconfig`, auth-only `EXECUTE`, runtime
   lack of both function and table privileges, definer retains table DML for F7.

Downgrade:

1. `REVOKE EXECUTE ON FUNCTION ... FROM clinicflow_auth;`
2. `DROP FUNCTION IF EXISTS ...;`
3. `GRANT INSERT, UPDATE ON public.auth_sessions TO clinicflow_app;`
4. Post-checks: function absent, runtime re-granted.

The downgrade intentionally re-opens the session-injection surface and must be
treated as a security event (decision brief §3.5 rollback table, item 0.6).

---

## 6. Application changes

| File | Change |
|---|---|
| `backend/app/services/auth.py` | `create_session()` now generates the raw refresh token, opens a short-lived auth-engine session, executes `SELECT app.auth_create_session(:user_id, :token_hash, :expires_at, :user_agent, :ip)`, commits, closes the session, and returns the raw token. No ORM insert on the runtime session. |

No credential routing change was required (login already used the auth DSN since
Phase 0.3); refresh and logout were already function-based and are unchanged.

---

## 7. Verification results

### 7.1 Final state

| Check | Expected | Observed |
|---|---|---|
| Head | `d2e4f7a1b903` | **`d2e4f7a1b903`** |
| Policies / RLS tables / forced | 29 / 26 / 0 (unchanged) | **29 / 26 / 0** |
| `auth_create_session` owner / `SECURITY DEFINER` / `search_path` | `clinicflow_definer` / definer / pinned | **verified** |
| Function `EXECUTE` | auth **true**, app/runtime/platform/PUBLIC **false** | **verified** |
| Runtime / app `auth_sessions` INSERT + UPDATE | false / false | **verified** |
| Auth `auth_sessions` INSERT/UPDATE/SELECT | false / false / false | **verified** |
| Definer retains `auth_sessions` INSERT + UPDATE (F7) | true / true | **verified** |
| `auth_tokens` INSERT/UPDATE | retained on app (deferred revoke) | **unchanged** |

### 7.2 Behaviour under the real credentials

| Scenario | Expected | Observed |
|---|---|---|
| Auth credential executes `app.auth_create_session` (active user) | session created, id returned | **pass** |
| Auth credential executes with null token hash / expired / unbounded expiry | `22023`, no row | **pass** |
| Auth credential executes for unknown / inactive user | no row, fail-closed | **pass** |
| Runtime credential direct `INSERT INTO auth_sessions` | `42501` | **pass** |
| Runtime credential direct `UPDATE auth_sessions` | `42501` | **pass** |
| Auth credential direct read / insert on `auth_sessions` | `42501` | **pass** |
| Real login → refresh → rotation → reuse → logout (HTTP) | 200 / rotate / `401 SESSION_REUSED` / clear | **pass** |

### 7.3 Acceptance tests

| Acceptance | Result |
|---|---|
| N8 — forged session row cannot be used | **verified** (runtime `INSERT INTO auth_sessions` → `42501`; real login issues the session via the function) |
| P4 — refresh rotates and reuse is detected | **verified** (refresh → new cookie; replay → `401 SESSION_REUSED`, family revoked) |
| P5 — logout revokes | **verified** (logout → cookie cleared; replay → `401`) |

### 7.4 Tests (sequential, one process at a time)

| Run | Result |
|---|---|
| Focused 0.6: `tests/test_sr02_phase0_06.py` | **13 passed** |
| Focused auth security: `tests/test_sr02_phase0_06.py tests/test_authorization_escalation.py` | **43 passed** (see SR-02 Phase 0.5 record §7.3 for the pattern) |
| Related subset: `test_sr02_phase0_0a.py`, `test_sr02_phase0_01.py`, `test_sr02_phase0_02.py`, `test_sr02_phase0_03.py`, `test_sr02_phase0_05.py`, `test_rls_migration.py`, `test_stage4_functions.py`, `test_stage4_http.py`, `test_authorization_escalation.py`, `test_api.py` | **169 passed, 1 xfailed in 39.06s** |
| Full suite (single process) | **294 passed, 49 skipped, 1 xfailed in 45.13s** |
| Ruff `check` on changed Python files | **All checks passed** |

Focused coverage added in `backend/tests/test_sr02_phase0_06.py`:

1. function owner / `SECURITY DEFINER` / pinned `search_path`;
2. function `EXECUTE` exclusive to `clinicflow_auth` (never app/runtime/platform/`PUBLIC`);
3. auth credential cannot read or insert `auth_sessions` directly;
4. runtime and app cannot `INSERT`/`UPDATE` `auth_sessions`; runtime direct write denied;
5. function creates a session for an active user and returns its id;
6. function rejects unknown users, inactive users, null token hashes, expired and
   unbounded expiries;
7. login issues the refresh session through `app.auth_create_session`; refresh
   rotation and reuse; logout revocation.

### 7.5 Migration round-trip

1. `upgrade f7a1c9d2e480 → d2e4f7a1b903` succeeded; head `d2e4f7a1b903`, function and
   revokes in place.
2. `downgrade d2e4f7a1b903 → f7a1c9d2e480` succeeded: head `f7a1c9d2e480`, function
   absent, `INSERT, UPDATE` re-granted to `clinicflow_app`.
3. Re-upgrade succeeded: head `d2e4f7a1b903`, function and revokes restored.

---

## 8. Files changed

| File | Change |
|---|---|
| `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py` | **New** — reversible 0.6 migration (function + ACLs + revokes + post-checks) |
| `backend/app/services/auth.py` | `create_session()` executes `app.auth_create_session` on the auth engine |
| `backend/tests/test_sr02_phase0_06.py` | **New** — 13 focused Phase 0.6 tests |
| `backend/tests/test_stage4_functions.py` | Session fixtures seed via the privileged admin session; direct-write deny list extended (INSERT/UPDATE on `auth_sessions`) |
| `backend/tests/test_rls_migration.py` | Expected `auth_sessions` revoke set updated to include `INSERT`, `UPDATE` (DELETE came from R4) |
| `docs/security/SR02_PHASE0_SLICE_0_06.md` | **New** — this record |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Status summary, migration head, new §18 |

No other policy, RLS policy, role attribute, ownership, F1/F2/F7/F8/F11/F12–F15
definition, `auth_tokens` grant, or credential routing changed.

---

## 9. Confirmation that no other security boundary changed

- All 29 RLS policies: **untouched**.
- RLS-enabled tables / `FORCE RLS`: **untouched** (26 / 0).
- F1, F2, F7, F8, F11, and F12–F15 definitions, ownership, and grants: **untouched**.
- `clinicflow_auth` / `clinicflow_platform` / runtime role attributes and
  memberships: **untouched**.
- `auth_tokens` grants: **untouched** (the `auth_tokens` revoke remains deferred to
  Stage 4b, blocker B4).
- Credential routing (`DATABASE_URL`, `DATABASE_AUTH_URL`, `DATABASE_PLATFORM_URL`):
  **untouched**.
- No production or shared database was accessed or modified; all DB work used
  `127.0.0.1:55432`.
- No credential or connection string was printed.
- No commit, push, or deployment.

---

## 10. Residual risks

1. **Tenant identity is still forgeable.** `app.current_user_id` /
   `app.current_clinic_id` remain caller-settable; Phase 1 replaces the GUC identity
   with a database-verified context proof.
2. **`app.auth_create_session` accepts a user id.** It is not an authenticator; it is
   safe only because `EXECUTE` is exclusive to the auth login role and the tenant
   runtime role cannot call it. Any future grant to another principal re-opens the
   session-injection surface and must be reviewed against this gate.
3. **`auth_tokens` is not yet revoked.** The `auth_tokens` DML revoke belongs with
   F5/F6/F9 in Stage 4b (blocker B4); it was deliberately out of scope here.
4. **Login depends on the auth DSN and the function.** A missing or degraded auth DSN
   fails closed through the existing `503 AUTH_UNAVAILABLE` path; the runtime credential
   can no longer create sessions at all, so a broken auth path means no new sessions
   rather than an open injection surface.
5. **Downgrade re-opens the session injection.** Treat any downgrade as a security
   event requiring a named approver and a prompt re-upgrade.

**G2 remains `PARTIAL`.** Phase 0.6 closes the session-creation half of the
session-injection threat; tenant-context forgery, F11/GUC impersonation, the
`auth_tokens` revoke, and the worker/outbox programme remain open.

---

## 11. Is Phase 0.6 safe to approve?

**Yes, with these conditions:**

1. Keep the auth role free of `auth_sessions` table privileges; the function is the
   only sanctioned session-creation path.
2. Do not expose or rely on `app.auth_create_session` outside the reviewed auth path.
3. Treat downgrade as a security event.
4. Do not overstate the result: the runtime credential can no longer create or update
   sessions, but the tenant identity remains unauthenticated until Phase 1.

**Phase 0.6: complete and safe to approve. Stopping before Phase 0.7 as instructed.**
