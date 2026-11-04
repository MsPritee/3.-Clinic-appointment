# Stage 2 — Self-Escalation Authorization Audit & Design

**Status:** IMPLEMENTED (see test results in the Stage 2 report; G2 remains **PARTIAL**)
**Date:** 2026-10-28
**Gate:** G2 remains **PARTIAL**
**Scope:** disposable PostgreSQL cluster `clinicflow-rls-test` (`127.0.0.1:55432`), DB
`clinicflow_rls_test`; `backend/` working tree only.
**Non-scope:** production/shared databases, port 5432, deployments, commits, pushes,
weakening any policy, changing tests to manufacture a pass.

This document is the required review record for the Stage 2 privileged database objects.
It was written **before** the migration was applied to the disposable database.

---

## 1. Objective

Block an ordinary authenticated user from escalating their own privileges through the
database, while preserving the legitimate admin and account-management flows.

Escalation paths in scope:

1. self-updating security-sensitive `users` columns (`is_active`, `is_verified`,
   `password_hash`, `email`, identifiers/timestamps);
2. self-inserting or self-updating a `clinic_memberships` row with a staff role
   (especially `clinic_admin`);
3. self-granting `platform_admins`;
4. cross-clinic membership writes using a forged/unvalidated clinic context.

## 2. Audit result (API surface)

No application endpoint accepts a user-controlled update to `role`, `is_active`,
`is_verified`, `password_hash`, `email`, or platform-admin membership:

| Surface | Finding |
|---|---|
| `POST /auth/register` | Accepts only `full_name`, `email`, `password`, `phone`, `clinic_slug`; always creates `is_verified=false`, no role input. Patient membership is derived server-side. |
| `POST /auth/login` | Updates only `last_login_at`. |
| `POST /auth/reset-password` | Updates only `password_hash` after a single-use token check; revokes sessions. |
| `POST /auth/verify-email` | Updates only `is_verified` after a single-use token check. |
| `POST /clinics/{id}/staff` | Admin-only (`admin_only_rls`); creates staff membership through the validated clinic context. Legitimate flow. |
| `PATCH /clinics/{id}/memberships/{id}` | Admin-only; status changes only, with last-admin and self-deactivation guards. Legitimate flow. |
| `/platform/*` | Platform-admin-only; no route grants platform-admin status or changes clinic memberships' roles. |

Therefore the remaining escalation risk is **database-level**: application code has a
`users_update_self` row policy plus a `membership_isolation FOR ALL` policy that permit
row-scoped writes without column/role constraints. If a future endpoint, an ORM mistake,
or SQL injection reuses the runtime session, a user can escalate. The fix belongs in the
database.

### RLS limits (explicit)

- A clinic-scoped context (`app.current_clinic_id`) is only trustworthy after the API has
  validated a membership for the JWT subject. RLS cannot tell a validated context from a
  forged one; a caller able to run arbitrary SQL on the runtime connection can set the
  GUCs. The runtime role must therefore never be reachable without the API/connection
  controls (this is covered by the role/network items in later stages).
- `users_update_self` is a row policy. Postgres row policies cannot express
  "column X may not change"; a trigger (or column privileges) is required.
- `app.allow_user_security_update` is a custom GUC and is therefore settable by anyone
  who can execute SQL on the runtime connection. It is an **application-assertion flag**,
  not an authorization boundary. Stage 4 must replace these in-place hashed/timestamp
  updates with narrowly scoped `SECURITY DEFINER` functions and remove direct table
  `UPDATE` from the runtime role. Until then the flag keeps the existing auth flows
  working without granting row-level escalation.

## 3. Proposed changes (privileged objects)

All objects are created by the migration role. In the disposable test cluster this is
`clinicflow_test_admin` (superuser + `BYPASSRLS`). In a split-role deployment the migration
role is the separate `BYPASSRLS` migrator mandated by Stage 5; the function owner must keep
`BYPASSRLS`, otherwise the function's own read of `clinic_memberships` is subject to RLS
and recurses.

### 3.1 `app.is_active_clinic_admin(p_clinic_id uuid) RETURNS boolean`

- `LANGUAGE sql STABLE SECURITY DEFINER`
- `SET search_path = pg_catalog, public`
- Returns `EXISTS (SELECT 1 FROM public.clinic_memberships ... WHERE clinic_id =
  p_clinic_id AND user_id = app.current_user_id() AND role = 'clinic_admin' AND
  status = 'active')`.
- `REVOKE ALL ON FUNCTION ... FROM PUBLIC`; `GRANT EXECUTE ... TO clinicflow_app`;
  `GRANT USAGE ON SCHEMA app TO clinicflow_app`.

**Security implications.** The function answers only "is *the current context user* an
active admin of *this* clinic". It takes no user id, so it cannot be used to probe another
user's role. It is `STABLE` and used only inside `WITH CHECK`/`USING`. Because it is
`SECURITY DEFINER`, it must remain owned by a role that bypasses RLS (documented above);
that is a deployment invariant, asserted by a test (`owner is superuser or rolbypassrls`).
It does not grant write capability by itself.

### 3.2 Split `clinic_memberships` policies

Drop `membership_isolation (FOR ALL)` and replace with:

| Policy | Command | Rule |
|---|---|---|
| `membership_select` | SELECT | self rows **or** current clinic rows (with non-NULL clinic guard) |
| `membership_insert` | INSERT | (a) self + `role='patient'` + `status='active'` (self-enrollment), **or** (b) current clinic context + `app.is_active_clinic_admin(current_clinic_id)` (admin-managed staff) |
| `membership_update` | UPDATE | current clinic context + active clinic admin |
| `membership_delete` | DELETE | current clinic context + active clinic admin |

**Security implications.** The old `WITH CHECK (user_id = current_user OR clinic_id =
current_clinic_id)` let any user with clinic context insert/update any membership in that
clinic, including their own `clinic_admin` row. The split policies remove self-role
writes; self-enrollment is limited to the non-privileged `patient` role. Existing admin
flows (`create_staff`, membership status PATCH) still satisfy branch (b). Cross-clinic
writes fail because `clinic_id` must equal the validated context. A patient whose row is
deactivated cannot reactivate themselves; admins retain that ability.

### 3.3 `platform_admins` read-only for the app role

Drop `platform_admin_isolation (FOR ALL)` and add `platform_admin_read_self (FOR SELECT)`
using `user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL`.
No app-role INSERT/UPDATE/DELETE policy exists, so those commands are denied by RLS even
though the table grant is broad.

**Security implications.** Platform-admin provisioning must run as the migrator (seed or
future reviewed admin function), never from a request session. Reading your own row is
required by `is_platform_admin`; reads of other admins are denied.

### 3.4 `app.guard_user_security_columns()` trigger on `users`

`BEFORE UPDATE FOR EACH ROW`, **SECURITY INVOKER**. If the caller is superuser or has
`rolbypassrls`, or `current_setting('app.allow_user_security_update', true) = 'on'`, the
update is allowed. Otherwise it raises SQLSTATE `42501` when any of `id`, `email`,
`password_hash`, `is_active`, `is_verified`, `last_login_at` changes (`IS DISTINCT FROM`).
`full_name`, `phone`, `updated_at`, and `created_at` remain freely updatable by the owner
row.

**Security implications.** The trigger blocks self-deactivation/verification/password
overwrite through the generic users policy while keeping profile edits working. The GUC
escape hatch is an application assertion (see §2 limits); Stage 4 replaces it with
`SECURITY DEFINER` auth functions and removes the direct `UPDATE` grant. Migration and
seed run as the superuser/BYPASSRLS role, so they are unaffected.

## 4. Application changes

- `backend/app/db/session.py`: context manager `allow_user_security_updates(db)` that sets
  `app.allow_user_security_update='on'` transaction-locally (`set_config(..., true)`),
  flushes inside the block, and restores `'off'` in `finally`.
- `backend/app/services/auth.py`: wraps the three legitimate sensitive updates:
  `authenticate` (`last_login_at`), `reset_password` (`password_hash`), `verify_email`
  (`is_verified`). Each performs an explicit `flush()` while the flag is on so the trigger
  sees it; commits stay where they are.

No API contract changes. No endpoint gains a sensitive-field input.

## 5. Test matrix (`backend/tests/test_authorization_escalation.py`)

| Test | Expectation |
|---|---|
| self `is_active` / `is_verified` / `password_hash` / `email` / `last_login_at` update without flag | rejected (`42501`) |
| self `full_name` / `phone` update | allowed (profile flow preserved) |
| flagged `last_login_at`/`password_hash` update | allowed (auth flows preserved) |
| self-insert `clinic_admin` membership with valid clinic context | rejected by RLS |
| self-update existing membership role to `clinic_admin` | rejected (0 rows / policy) |
| self-insert `platform_admins` row | rejected by RLS |
| admin inserts staff membership for another user in own clinic | allowed |
| admin updates staff membership status in own clinic | allowed |
| admin inserts/updates membership in another clinic | rejected |
| user self-enrolls as `patient` | allowed |
| superuser/BYPASSRLS can still perform sensitive updates without the flag | allowed |
| function owner is superuser or `BYPASSRLS` | asserted |
| `platform_admins` has SELECT-only policy; memberships are split | catalog asserted |

## 6. Rollback

Downgrade drops the trigger and both functions, restores
`membership_isolation` and `platform_admin_isolation` exactly as in
`ec102d445fbc`, and revokes the `app` schema grant added here. It is intended for the
disposable test cluster only; downgrading tenant authorization in production is
destructive.

## 7. Residual risks

1. The GUC flag is forgeable by anyone with runtime SQL access (documented; Stage 4).
2. `app.is_active_clinic_admin` depends on a `BYPASSRLS`/superuser owner; Stage 5 must
   preserve that invariant when it adds `FORCE RLS`.
3. Auth read paths still fail under RLS without a validated pre-login context (D2/D3);
   Stage 3 owns the request-scoped context. Stage 2 only guarantees that *when* those
   paths run, they cannot self-escalate.
4. API-level negative tests remain blocked until the auth/context work lands; Stage 2
   proves the database boundary directly.

## 8. Verification results (2026-10-28)

Environment: disposable `clinicflow-rls-test`, `127.0.0.1:55432`, DB
`clinicflow_rls_test`, runtime role `clinicflow_rls_runtime`, migration role
`clinicflow_test_admin`.

- `pytest tests/test_authorization_escalation.py -q` → **25 passed**.
- `pytest tests/test_startup.py tests/test_rls_migration.py
  tests/test_authorization_escalation.py -q` → **53 passed, 1 xfailed**
  (the strict xfail remains the platform-admin `clinics` branch owned by Stage 4).
- `pytest tests/test_security.py -q` → **9 passed, 3 failed**; the three failures are
  the pre-existing seed-data assumptions (`owner@sunrise.demo` has no `lakeside`
  membership, so `next(... "lakeside")` raises `StopIteration`). They are unrelated to
  Stage 2 and are tracked for the test-data fix; assertions were not changed.
- Alembic `upgrade head → downgrade -1 → upgrade head` on `clinicflow_rls_fresh`
  succeeded, validating rollback.
- Catalog evidence: head `b4e7c2a91d38`; policies `membership_select/insert/update/delete`
  and `platform_admin_read_self (SELECT)`; `app.is_active_clinic_admin` is
  `SECURITY DEFINER` owned by the admin/BYPASSRLS role; `users_guard_security_columns`
  trigger is enabled; runtime has `USAGE` on `app` and `EXECUTE` on the helper while
  `PUBLIC` has no `EXECUTE`.
- `ruff check` on all changed files → clean.

**Stage 2 verdict: VERIFIED at the database level. G2 remains PARTIAL** until the
Stage 3–6 items (request-scoped context, pre-login auth path, platform aggregation,
FORCE RLS, runtime role de-privileging, E2E HTTP isolation) are complete.

