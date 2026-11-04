# SR-02 Phase 0, Slice 0.5 — Caller-Controlled Security Flag Is Not Authorization

**Status:** **IMPLEMENTED** and **VERIFIED** on the disposable database only.
**Date:** 2026-11-02
**Authorisation:** project owner approved Phase 0.5 only: remove
`app.allow_user_security_update` as an independent authorization proof for the
protected `public.users` columns, using the interim principal gate in
`docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` §3.4.6. No other Phase 0
item was started.
**Review record:** `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` §3.4.6
and acceptance test N9.
**Gate:** G2 remains **`PARTIAL`**.

---

## 1. Scope and authorisation

| Authorised (this slice) | Not authorised / not done |
|---|---|
| Gate the legacy flag on the authenticated login principal (`session_user`) | Phase 0.6–0.8 or Phase 1 |
| One reversible Alembic migration replacing the guard function | Policy, role, table-grant, or ownership changes |
| Focused negative and positive tests | Broad `UPDATE` on `users` or new runtime privileges |
| Update the helper's security documentation | Another caller-settable GUC as a replacement |
| Tracker + this record | Registration/reset/verify RLS repair (Phase 4b) |
| | Commit, push, deploy |

Preserved parent revisions: 0A `b1d4f6a90c72`, 0.1 `c2e8b47f1a63`, 0.2
`d3a7f1c9b205`, 0.3 `e4b7c1d9a206`. None was downgraded during implementation.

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
`chalkmate-postgres`, and every shared/production database were **not**
contacted. No credential, password, hash, token, or connection string was
printed.

---

## 3. Baseline and investigation

**Alembic head before:** `e4b7c1d9a206`. **Policies:** 29. **RLS tables:** 26,
**forced:** 0. **`clinicflow_app` table grants:** 94.

### 3.1 The actual trigger

The live `app.guard_user_security_columns()` was `SECURITY INVOKER`, pinned
`search_path=pg_catalog, public`, and enforced:

1. `current_user = 'clinicflow_definer'`: allow the reviewed definer columns,
   reject `id`, `email`, `is_active`.
2. superuser or `BYPASSRLS`: allow.
3. `app.allow_user_security_update='on'`: **allow any protected change**.
4. otherwise: reject changes to `id`, `email`, `password_hash`, `is_active`,
   `is_verified`, `last_login_at` with SQLSTATE `42501`.

The trigger `users_guard_security_columns` was enabled (`O`) and `BEFORE UPDATE
... FOR EACH ROW`.

### 3.2 The vulnerability, reproduced before the change

As `clinicflow_rls_runtime`, in a rolled-back transaction:

```sql
BEGIN;
SELECT set_config('app.current_user_id', '<owner-uuid>', true);
SELECT set_config('app.allow_user_security_update', 'on', true);
UPDATE users SET password_hash = '...' WHERE id = '<owner-uuid>';
-- UPDATE 1
ROLLBACK;
```

The flag is a caller-settable custom GUC, so it authorized the write. The value
was never an authorization boundary.

### 3.3 Legitimate protected-column writers

| Writer | Credential / context | Protected column | Resolution |
|---|---|---|---|
| F2 `app.auth_record_login(uuid)` | `SECURITY DEFINER`, owner `clinicflow_definer`, called by runtime | `last_login_at` | Unchanged; handled by the definer branch |
| `reset_password()` | runtime, currently no tenant context | `password_hash` | Already broken under RLS; Phase 4b |
| `verify_email()` | runtime, currently no tenant context | `is_verified` | Already broken under RLS; Phase 4b |
| `register()` / admin user creation | runtime / admin | `INSERT` (`users` INSERT policy is absent on runtime) | Insert path, not this trigger; Phase 4b |
| CLI seed, migrations, maintenance | `clinicflow_test_admin` superuser/BYPASSRLS | any | Unchanged superuser branch |

F2 is the only `UPDATE public.users` statement inside the privileged function
migrations (`d9c2e4b17f60`). No undocumented workflow depended on the flag.

### 3.4 Execution-context proof (disposable probe, then dropped)

A scratch table, a `BEFORE UPDATE` logging trigger, and a definer-owned update
function were created on the disposable DB, exercised as the runtime credential,
and dropped. Measured:

| Path | `session_user` | `current_user` |
|---|---|---|
| runtime → `SECURITY DEFINER` function → trigger | `clinicflow_rls_runtime` | `clinicflow_definer` |
| runtime → direct `UPDATE` → trigger | `clinicflow_rls_runtime` | `clinicflow_rls_runtime` |

Also measured as runtime: `pg_has_role(current_user, 'clinicflow_auth', 'MEMBER')
= false`; `SET ROLE clinicflow_auth` and `SET SESSION AUTHORIZATION
clinicflow_auth` both fail with `42501`.

**Conclusion:** `session_user` is the login role and does not change inside a
definer function. A runtime caller cannot satisfy
`session_user = 'clinicflow_auth'`, while F2 still takes the definer branch. The
decision brief's design matches the actual trigger; no stop condition applied.

---

## 4. Design

### 4.1 Interim principal gate

```sql
IF current_user = 'clinicflow_definer' THEN
    -- unchanged: only the reviewed auth columns, never identity/activation
END IF;

IF (SELECT r.rolsuper OR r.rolbypassrls
    FROM pg_catalog.pg_roles r WHERE r.rolname = current_user) THEN
    RETURN NEW;
END IF;

IF coalesce(current_setting('app.allow_user_security_update', true), '') = 'on'
   AND session_user = 'clinicflow_auth' THEN
    RETURN NEW;
END IF;

-- reject protected changes (42501)
```

The flag is no longer sufficient on its own. Authorization now depends on the
database-authenticated login identity, not caller input. The check is not a
replacement GUC.

### 4.2 Why the auth role cannot turn the gate into a bypass

- `clinicflow_auth` has zero table and column grants; in particular no `UPDATE`
  or `SELECT` on `public.users`.
- It has zero memberships and is not a member of `clinicflow_app`.
- It can execute only F1 `app.auth_credential_for_login(text)` among the
  privileged functions.

The gated branch is therefore unreachable today. If a future reviewed slice
grants the auth role a table privilege, the gate would still require that
specific login identity; it would never trust the runtime caller.

### 4.3 F2 interaction

F2 is `SECURITY DEFINER`, owned by `clinicflow_definer`, and updates only
`last_login_at`. The trigger's first branch accepts `last_login_at`,
`password_hash`, and `is_verified` from the definer and rejects `id`, `email`, and
`is_active`. Login therefore continues to record `last_login_at` without the
legacy flag.

---

## 5. Migration

**New migration:**
`backend/alembic/versions/f7a1c9d2e480_sr02_phase0_05_guard_principal_gate.py`

| Field | Value |
|---|---|
| Revision | `f7a1c9d2e480` (`sr02_phase0_05_guard_principal_gate`) |
| Down revision | `e4b7c1d9a206` |
| Head before | `e4b7c1d9a206` |
| Head after | `f7a1c9d2e480` |

Upgrade: `CREATE OR REPLACE FUNCTION app.guard_user_security_columns()` with the
`session_user` gate, then fail loudly unless the function is still `SECURITY
INVOKER`, keeps `search_path=pg_catalog, public`, contains the gate, the trigger
is enabled, and the auth role has not gained `UPDATE` on `public.users`.

Downgrade: restore the exact pre-0.5 body from `d9c2e4b17f60` and verify that the
gate is absent. This intentionally re-opens the caller-flag bypass and must be
treated as a security event.

`CREATE OR REPLACE` preserves the function owner, ACL, and the existing trigger.
No policy, role, table grant, ownership, RLS flag, or other function changed.

---

## 6. Application changes

| File | Change |
|---|---|
| `backend/app/db/session.py` | `allow_user_security_updates()` docstring now states that the flag alone is not authorization, that the runtime credential cannot use it for protected updates, and that Phase 1 replaces it |
| `backend/tests/test_authorization_escalation.py` | The former positive flag test is now a denial test; the flag-reset test asserts the flag does not survive the failed transaction |

The helper is retained only for the interim auth-principal path. No route,
schema, policy, credential, or grant changed. Registration/reset/verify remain
pre-existing broken under RLS and are unchanged by this slice.

---

## 7. Verification results

### 7.1 Final state

| Check | Expected | Observed |
|---|---|---|
| Head | `f7a1c9d2e480` | **`f7a1c9d2e480`** |
| Policies | 29 (unchanged) | **29** |
| RLS-enabled / forced | 26 / 0 (unchanged) | **26 / 0** |
| `clinicflow_app` table grants | 94 (unchanged) | **94** |
| Guard trigger | enabled | **`O`** |
| Guard function | invoker, pinned `search_path`, gate | **verified** |
| Auth `UPDATE` / `SELECT` on `public.users` | false / false | **false / false** |
| Platform `UPDATE` on `public.users` | false | **false** |

### 7.2 Behaviour under the real credentials

| Scenario | Expected | Observed |
|---|---|---|
| Runtime forged context + `app.allow_user_security_update='on'` → `password_hash` | `42501` | **`42501`** |
| Same → `email`, `is_active`, `is_verified`, `last_login_at`, `id` | `42501` each | **`42501` each** |
| Runtime `allow_user_security_updates()` → protected update | `42501` | **`42501`** |
| Auth role with the flag set → `UPDATE users` | `42501` | **`42501`** |
| Runtime `SET ROLE` / `SET SESSION AUTHORIZATION clinicflow_auth` | `42501` | **`42501` each** |
| F2 `auth_record_login` → `last_login_at` | succeeds | **succeeds** |
| `authenticate()` full login flow | succeeds | **succeeds; `last_login_at` set** |
| Ordinary profile update | succeeds | **succeeds** |
| Migration/admin `UPDATE` without the flag | succeeds | **succeeds** |
| Attempted password takeover via the flag, then login with the attacker password | `42501`, then `401` | **`42501`, then `401`** |
| Login with the original password after the attempt | `200` | **`200`** |

### 7.3 Tests (sequential, one process at a time)

| Run | Result |
|---|---|
| Focused 0.5: `tests/test_sr02_phase0_05.py` | **19 passed** |
| Focused security: `tests/test_sr02_phase0_05.py tests/test_authorization_escalation.py` | **43 passed** |
| Related subset: `test_sr02_phase0_0a.py`, `test_sr02_phase0_01.py`, `test_sr02_phase0_02.py`, `test_sr02_phase0_03.py`, `test_sr02_phase0_05.py`, `test_rls_migration.py`, `test_stage4_functions.py`, `test_stage4_http.py`, `test_authorization_escalation.py`, `test_api.py` | **167 passed, 1 xfailed in 51.71s** |
| Full suite (single process) | **279 passed, 49 skipped, 1 xfailed in 68.81s** |
| Ruff `check` on changed Python files | **All checks passed** |

Focused coverage:

1. the flag does not authorize any of the six protected columns from runtime;
2. the application helper does not authorize a protected update;
3. the auth login role cannot use the gated flag (no table privileges);
4. runtime cannot become the auth role by `SET ROLE` or `SET SESSION AUTHORIZATION`;
5. the flag does not survive a failed transaction;
6. F2 still records login through the definer branch;
7. `authenticate()` still records login;
8. ordinary profile updates still work;
9. the migration/admin bypass still works;
10. the guard is invoker with the gate and pinned `search_path`;
11. the trigger is enabled;
12. auth and platform roles keep no `users` UPDATE privilege;
13. auth keeps zero column grants;
14. an attempted password takeover fails and the original password still works.

### 7.4 Migration round-trip

1. `upgrade e4b7c1d9a206 → f7a1c9d2e480` succeeded; gate present.
2. `downgrade e4b7c1d9a206` succeeded: head `e4b7c1d9a206`, gate absent, exact
   pre-0.5 body restored.
3. Re-upgrade succeeded: head `f7a1c9d2e480`, gate restored.

---

## 8. Files changed

| File | Change |
|---|---|
| `backend/alembic/versions/f7a1c9d2e480_sr02_phase0_05_guard_principal_gate.py` | **New** — reversible 0.5 migration |
| `backend/app/db/session.py` | Security documentation for the legacy helper |
| `backend/tests/test_sr02_phase0_05.py` | **New** — 19 focused Phase 0.5 tests |
| `backend/tests/test_authorization_escalation.py` | Flag positive → denial; failed-transaction flag reset |
| `docs/security/SR02_PHASE0_SLICE_0_5.md` | **New** — this record |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Status summary and new §17 |

No other policy, grant, role, function, ownership, RLS flag, credential, or
migration changed.

---

## 9. Confirmation that no other security boundary changed

- All 29 policies: **untouched**.
- RLS-enabled tables / `FORCE RLS`: **untouched** (26 / 0).
- F1, F2, F7, F8, F11, and F12–F15 definitions, ownership, and grants:
  **untouched**.
- `clinicflow_auth` / `clinicflow_platform` / runtime role attributes and
  memberships: **untouched**.
- `auth_sessions` / `auth_tokens` and the 94 `clinicflow_app` tenant table
  grants: **untouched**.
- Credential routing (`DATABASE_URL`, `DATABASE_AUTH_URL`,
  `DATABASE_PLATFORM_URL`): **untouched**.
- No production or shared database was accessed or modified; all DB work used
  `127.0.0.1:55432`.
- No credential or connection string was printed.
- No commit, push, or deployment.

---

## 10. Residual risks

1. **Tenant identity is still forgeable.** `app.current_user_id` /
   `app.current_clinic_id` remain caller-settable. Phase 0.5 stops the flag from
   authorizing a protected write, but a runtime caller who can reach another
   user's row through the tenant policy can still try. Closing that is Phase 1.
2. **The gated flag is interim.** It must not be treated as a long-term
   boundary. Phase 1 replaces it with a database-verified context proof.
3. **Reset/verify remain pre-existing broken under RLS.** They are Phase 4b
   work; this slice does not regress a working flow and does not claim they work.
4. **Downgrade re-opens the bypass.** Treat any downgrade as a security event
   requiring a named approver and a prompt re-upgrade.
5. **The auth role is cluster-wide and inert for table access.** It has no
   `users` privileges today. Any future grant must be reviewed against this gate.

**G2 remains `PARTIAL`.** This slice removes the caller-settable flag as an
authorization proof; it does not make the database an authorization boundary for
tenant identity.

---

## 11. Is Phase 0.5 safe to approve?

**Yes, with these conditions:**

1. Keep the auth role free of `public.users` privileges; the gate is not a
   substitute for table grants.
2. Do not expose or rely on `app.allow_user_security_update` outside the
   reviewed auth path; the runtime credential cannot use it.
3. Treat downgrade as a security event.
4. Do not overstate the result: tenant-context forgery and F11/GUC impersonation
   remain until Phase 1. G2 stays `PARTIAL`.

**Phase 0.5: complete and safe to approve. Stopping before Phase 0.6 as
instructed.**
