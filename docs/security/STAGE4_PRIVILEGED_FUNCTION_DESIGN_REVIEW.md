# STAGE4 — Privileged Function Design Review (Audit Only)

**Status:** Design review complete; **no implementation performed**
**Date:** 2026-10-28
**Gate:** G2 remains `PARTIAL`
**Scope:** Pre-login authentication and platform-admin reads under RLS
**Change class:** Documentation only. No code, migration, schema, role, grant, policy, or test change.

---

## 1. Executive verdict

> ### **PARTIALLY APPROVED — Stage 4a may start; 4b and 4c remain blocked.**
>
> The decision record in §16 resolves **B1** (conditional), **B2** (conditional) and **B4**
> (approved as a narrow creation path). **B3** rejected the recommended mechanism and its
> replacement is still undecided. **B5** was not approved as a blanket reduction and is
> answered by the per-grant analysis in §17, which needs per-row sign-off.

| # | Decision | Status | Consequence |
|---|---|---|---|
| B1 | Dedicated `NOLOGIN` definer role | **Approved with conditions** | Conditions are now hard requirements in §7.1a; role membership must be empty and asserted |
| B2 | App-side Argon2id, minimal hash egress | **Approved with conditions, subject to review** | F1 returns only the four credential fields; enumeration/timing controls are mandatory (§5.2) |
| B3 | Raw token in `dedupe_key` | **Rejected** — replacement undecided | Reset/verification e-mail cannot be implemented until §18 option is chosen; `dedupe_key` must never hold a token |
| B4 | Missing `users` INSERT path | **Approved — narrow creation required** | Three separate creation functions (F3/F16/F17), privileged attributes hard-coded (§6.6, §17.3) |
| B5 | Runtime-role privilege reduction | **Not approved as a blanket** | §17 classifies every grant as safe-now / needs-function-first / keep; each revoke needs its own sign-off |

**Split of work implied by the decisions:**

| Slice | Contents | Status |
|---|---|---|
| **4a** | F1, F2, F7, F8, F10–F15; login / refresh / logout / platform wiring; safe-now revokes | **Unblocked** |
| **4b** | F3, F5, F6, F9, F16, F17, F18; registration, reset/verify, staff/doctor creation, clinic profile, outbox scrubbing | **Blocked on B3** |
| **4c** | Remaining revokes from §17 | **Blocked on per-grant sign-off (B5)** |

**What is not blocking:** the function inventory, signatures, ownership model, and test matrix
are fully specified and implementable. The pre-login problem is solvable without weakening any
policy: no `BYPASSRLS` grant is needed for end-user requests, and no policy needs a public
branch.

---

## 2. Actual state inspected

### 2.1 Repository / migration state

| Item | Observed value | How observed |
|---|---|---|
| Git repository | **None** (`NO_GIT_REPO`) | `Test-Path .git` |
| Migration files | 4: `a39c3680c0c7`, `a6fc060e752a`, `ec102d445fbc`, `b4e7c2a91d38` | directory listing |
| Live migration head | **`b4e7c2a91d38`** | `SELECT version_num FROM alembic_version` |
| Working tree | uncommitted edits from Stages 1–3; no diff available | no VCS |

`git diff` could not be inspected because the workspace is not a Git repository. The
Stage 1–3 change set is instead recorded in `docs/roadmap/CLINICFLOW_STATUS.md` §"Code changes"
and in `docs/security/STAGE3_REQUEST_CONTEXT_AUDIT.md`.

### 2.2 Live database state (read-only, disposable instance)

Host `127.0.0.1:55432` → container `clinicflow-rls-test` (`postgres:16`), database
`clinicflow_rls_test`. **Port 5432 was never contacted.** All statements were `SELECT` /
catalog reads; no DDL, DML, `SET ROLE`, or grant change was executed.

**Roles**

| Role | SUPERUSER | BYPASSRLS | CREATEROLE | CREATEDB | LOGIN |
|---|---|---|---|---|---|
| `clinicflow_app` | f | f | f | f | **f** |
| `clinicflow_rls_runtime` | f | f | t (test-only) | t (test-only) | t |
| `clinicflow_test_admin` | t | t | t | t | t |

There is **no** dedicated function-owner role today. `clinicflow_app` is the policy target and
holds no login.

**Schema / ownership**

| Schema | Owner | ACL |
|---|---|---|
| `app` | `clinicflow_test_admin` | owner `UC`; `clinicflow_app=U` only |
| `public` | `pg_database_owner` | `PUBLIC=U`, `clinicflow_app=U` |

All 26 tenant tables are owned by `clinicflow_test_admin`, `relrowsecurity = true`,
**`relforcerowsecurity = false`** on every one. `alembic_version` is unowned by RLS
(`relrowsecurity = false`) and must stay that way.

**Functions in `app`**

| Function | Owner | SECURITY | `search_path` | ACL |
|---|---|---|---|---|
| `current_user_id()` | `clinicflow_test_admin` | INVOKER | default | **PUBLIC EXECUTE (default)** |
| `current_clinic_id()` | `clinicflow_test_admin` | INVOKER | default | **PUBLIC EXECUTE (default)** |
| `guard_user_security_columns()` | `clinicflow_test_admin` | INVOKER | `pg_catalog, public` | owner only |
| `is_active_clinic_admin(uuid)` | `clinicflow_test_admin` | DEFINER | `pg_catalog, public` | owner + `clinicflow_app` |

**Direct table grants held by `clinicflow_app`** (the containment gap):

`SELECT/INSERT/UPDATE/DELETE` on every `public` table, including `users`, `clinics`,
`auth_sessions`, `auth_tokens`, `platform_admins`, `notification_outbox`, `notifications`,
`audit_logs`. Row access is limited **only** by RLS policies. There is no table-level or
column-level restriction to back up the policy.

Default privileges exist **only in `public`**:

```
clinicflow_test_admin | public | r | {clinicflow_app=arwd/...}
clinicflow_test_admin | public | S | {clinicflow_app=rU/...}
clinicflow_test_admin | public | f | {clinicflow_app=X/...}
```

There is no `ALTER DEFAULT PRIVILEGES ... IN SCHEMA app`. Any function created without an
explicit `REVOKE`/`GRANT` is executable by `PUBLIC` (subject only to schema `USAGE`).

**Effective policies that decide this design**

| Table | Command | Policy | Effect |
|---|---|---|---|
| `users` | SELECT | `users_read_self` | `id = current_user_id()` |
| `users` | UPDATE | `users_update_self` | `id = current_user_id()` + guard trigger |
| `users` | **INSERT** | **none** | **no insert path for the app role** |
| `auth_sessions` | ALL | `session_isolation` | `user_id = current_user_id()` |
| `auth_tokens` | ALL | `token_isolation` | `user_id = current_user_id()` |
| `platform_admins` | SELECT | `platform_admin_read_self` | own row only; no write policy |
| `clinics` | SELECT | `clinic_isolation` | membership only; **no UPDATE policy** |
| `notification_outbox` | ALL | `outbox_isolation` | `clinic_id = current_clinic_id() AND current_clinic_id() IS NOT NULL` |
| `notifications` | ALL | `notification_isolation` | own user OR current clinic |
| `audit_logs` | ALL | `audit_isolation` | clinic context OR self-as-platform-admin |

**Live note:** `app.is_active_clinic_admin` is owned by a **superuser** today. It must keep an
owner that bypasses RLS until Stage 5 introduces the dedicated migrator. Stage 4 must not
change that owner.

### 2.3 Documents reviewed

* `docs/security/RLS_HARDENING_DESIGN.md` (§2.1 pre-login, §B3/D5 platform, §B4 FORCE, §7 sequencing)
* `docs/security/RLS_ENFORCEMENT_PLAN.md`
* `docs/security/STAGE2_SELF_ESCALATION_AUDIT.md`
* `docs/security/STAGE3_REQUEST_CONTEXT_AUDIT.md`
* `docs/security/ROLE_GRANTS_AUDIT.md`
* `docs/roadmap/CLINICFLOW_STATUS.md`
* `docs/security/RLS_POLICY_MATRIX.csv`, `NEGATIVE_CROSS_TENANT_RESULTS.md`

### 2.4 Code paths reviewed

`backend/app/db/session.py`, `db/rls.py`, `db/base.py`, `api/deps.py`, `api/v1/auth.py`,
`api/v1/platform.py`, `api/v1/public.py`, `api/v1/clinic.py` (staff creation),
`services/auth.py`, `services/tenancy.py`, `services/notifications.py`, `services/audit.py`,
`core/security.py`, `core/config.py`, `models/identity.py`, `models/clinic.py`,
`models/platform.py`, `api/v1/catalog.py` (doctor creation), `api/v1/clinic.py` (clinic update,
staff creation), `worker.py`, `schemas/clinic.py`, `tests/conftest.py`, `test_api.py`,
`test_security.py`, `test_rls_migration.py`, `test_rls_enforcement.py`,
`test_request_context.py`, `test_authorization_escalation.py`.

### 2.5 Confirmed defects that Stage 4 must resolve

| ID | Defect | Evidence |
|---|---|---|
| D1 | Login/register/refresh/reset/verify all run on `get_db()` with **no** RLS context | `api/v1/auth.py` — 5 handlers `Depends(get_db)`; `users` SELECT returns 0 rows |
| D2 | `get_platform_admin` reads `platform_admins` via `get_db()` (no context) and takes a **client-derived** `user.id` argument | `deps.py:115-125`, `tenancy.py:46-52` |
| D3 | Every `/platform/*` handler uses `get_db()`; they fail closed under the runtime role | `platform.py:36,45,84` |
| D4 | `users` has no INSERT policy → registration and staff creation cannot insert | policy list §2.2 |
| D5 | `notification_outbox` requires non-NULL clinic context → all auth e-mails are denied | `outbox_isolation` |
| D6 | Raw reset/verification tokens are stored in `notification_outbox.dedupe_key` (`password-reset:{token}`) and in `body` | `auth.py:131,168`; `notifications.enqueue_email` |
| D7 | `clinicflow_app` holds broad DML on security tables; RLS is the only barrier | live ACL read |
| D8 | `clinicflow_app` can be relied on to call `allow_user_security_updates` — an application assertion, not an authorization boundary | `session.py:189-216` |
| D9 | `/public/*` cannot resolve a clinic without membership → public directory/booking broken under RLS | `public.py`, `tenancy.get_public_clinic` |
| D10 | `POST /clinic/staff` cannot insert a user (D4) and hashes a password in the route | `clinic.py:252-307` |
| D11 | `PATCH /clinic` cannot persist: `clinics` has **no UPDATE policy**, so the row is silently filtered | `clinic.py:131-155`; `pg_policies` |
| D12 | `POST /catalog/doctors` creates its `User` with `is_verified=True`, i.e. a caller-controlled privileged attribute | `catalog.py:245-251` |
| D13 | The worker (`worker.py` → `SessionLocal`) runs as the runtime role with **no** RLS context, so `process_outbox` and `schedule_reminders` see zero rows and silently do nothing | `worker.py:28-31`; `notifications.py:232-264` |

---

## 3. Design principles applied

1. **The verifier, not the caller, supplies identity.** No function accepts an "actor" or
   "user id" from the request body, query, header, or path. Identity arrives either from a
   verified JWT (`app.current_user_id`, set by the app) or from proof material the caller
   already possesses (a token hash).
2. **GUCs are scoping, not authorization.** `app.current_user_id` / `app.current_clinic_id`
   decide *which rows a query can see*. They never decide *whether an operation is allowed*.
   Every privileged function re-derives its own authorization from the database.
3. **One flow, one function, minimum return.** Separate functions per flow so a route cannot
   borrow another flow's capability. Return shapes are narrow and contain no secrets beyond
   the one reviewed exception (§5.2).
4. **Definer privilege is bounded by `GRANT`, not by trust.** A `SECURITY DEFINER` function
   owned by a `BYPASSRLS` role can still only touch tables that role has privileges on.
   Column-level grants are used wherever the flow does not need the whole row.
5. **Fail closed.** Missing context, NULL context, unknown token, unknown e-mail, and
   non-admin callers all produce "no result" or a generic error. No branch of any function
   succeeds because a value was absent.
6. **No policy is widened.** Stage 4 adds no `OR EXISTS (platform_admins ...)` branch, no
   `USING (true)`, and no `TO PUBLIC` policy.

---

## 4. Trust boundaries and threat model

### 4.1 Assets

| Asset | Sensitivity | Must never reach |
|---|---|---|
| `users.password_hash` | Critical | HTTP responses, logs, queue bodies |
| Refresh-token hashes | High | HTTP responses (raw token only in the cookie) |
| Reset / verification token hashes and raw tokens | High | responses, audit meta, `dedupe_key` |
| Cross-tenant clinic/patient/appointment rows | High | non-members, non-platform-admins |
| `platform_admins` membership | High | self-grant by any runtime role |
| Audit trail | Medium | mutation by non-migrator |

### 4.2 Actors

| Actor | Capability assumed | Goal in an attack |
|---|---|---|
| Anonymous HTTP client | can call `/auth/*`, `/public/*`; holds no token | enumerate accounts, brute-force, replay a token, inject SQL |
| Authenticated patient | valid JWT, one clinic | read another clinic, become staff/admin |
| Authenticated staff | valid JWT, clinic context | escalate to clinic admin or platform admin |
| Clinic admin | valid JWT + admin membership | read platform-wide data, mutate clinics |
| Platform admin | valid JWT + `platform_admins` row | legitimate cross-tenant read/status update |
| Runtime role `clinicflow_rls_runtime` | can run arbitrary SQL as the app | call any granted function, forge GUCs, read tables |
| Compromised app process | holds runtime credentials | sign arbitrary users in, mint sessions |
| Migration role | superuser in test | everything (out of threat model by definition) |

The **runtime role** boundary is the load-bearing one: an SQL-injection bug in the app is
equivalent to runtime-role access. Therefore every argument that reaches SQL must be a bind
parameter, and every function must enforce its own precondition. Stage 4 does **not** claim to
survive a fully compromised app process (that process can mint tokens by design); it claims
that the *database* cannot be made to return cross-tenant rows or elevate a user through any
function argument.

### 4.3 Boundaries

```text
client ──(untrusted HTTP)──> FastAPI ──(runtime role, one session)──> PostgreSQL
                                  │                                    │
                                  │                                    ├─ definer fns (BYPASSRLS owner)
                                  │                                    │     └─ only the tables/columns granted
                                  │                                    └─ RLS policies (tenant rows)
                                  └─ worker ──(runtime role)──> outbox read
```

| Boundary | Control |
|---|---|
| client → app | JWT signature, `require_trusted_origin`, Pydantic validation, rate limits |
| app → DB | runtime role: NOLOGIN policy target, no `BYPASSRLS`, no superuser |
| app → definer fn | explicit `EXECUTE` grant, narrow signature, no free-form SQL |
| definer fn → tables | owner `BYPASSRLS` *plus* explicit column/table privileges |
| GUC → policy | transaction-local `set_config`, replayed by `RLSSession.after_begin` |

### 4.4 Abuse cases carried into the test matrix

1. Anonymous caller invokes every auth function directly with a valid e-mail and a guessed
   password.
2. Runtime role calls a function for which it has no `EXECUTE` grant.
3. Caller supplies a user id / clinic id that is not theirs.
4. Patient or staff calls a platform function.
5. Clinic admin calls a platform function (`403`, not empty list).
6. Replayed refresh token after rotation.
7. Expired / already-used / revoked reset and verification tokens.
8. Concurrent refresh of the same token; concurrent reset with the same token.
9. SQL injection in `email`, `slug`, `status`, `reason`, `user_agent`, `ip`, `token_hash`.
10. Function executed while `FORCE ROW LEVEL SECURITY` is on (Stage 5 simulation).
11. `set_config` forged by the caller to impersonate another user before calling a function.
12. Return-shape inspection: no hash, no token, no unrelated columns.

---

## 5. Pre-login authentication design

### 5.1 The core problem

Before login the app has no identity, so no GUC is set, so `users`, `auth_sessions` and
`auth_tokens` are invisible. The wrong fixes are: a public SELECT policy on `users`
(defeats tenant isolation), a `BYPASSRLS` runtime role (defeats the whole model), or a
superuser connection for auth (defeats role separation).

The correct fix is a **small set of `SECURITY DEFINER` functions that each answer exactly one
question**, owned by a role that bypasses RLS and is never used for ordinary requests.

### 5.2 Where password verification happens — decision

| Option | How it works | Pros | Cons | Verdict |
|---|---|---|---|---|
| **A. App-side Argon2id, function returns minimum credential material** | `app.auth_credential_for_login(email)` returns `(user_id, password_hash, is_active, is_verified)`; Python `pwdlib` verifies | keeps Argon2id unchanged; keeps rate limiting, lockout, logging and hash-upgrade policy in one place; no new crypto dependency | the hash crosses the DB→app boundary for one row | **Chosen** |
| B. In-DB verification (`app.auth_verify_password(email, password)`) | function calls `crypt()` | password never leaves the DB | PostgreSQL 16 has no Argon2 in core or in `pgcrypto`; would force a downgrade to bcrypt/md5, require re-hashing every user, and turn the DB into a credential oracle executable by anything holding runtime credentials | Rejected — weakens the KDF |
| C. Oracle via app-supplied hash | function returns a salted challenge and the app proves knowledge | no hash egress | requires a challenge protocol with no security gain over A for a single trusted process | Rejected — complexity without benefit |

**Chosen: A.** The hash is the *minimum* material needed to preserve the current Argon2id
policy. It is returned only by a function executable by exactly one role, consumed in-process
by `verify_password`, never serialised to `AuthResponse`, never logged, and never stored in
`session.info`.

**B2 decision:** approved with conditions, subject to review. The binding conditions are:

| # | Condition | Enforced by |
|---|---|---|
| C1 | F1 returns **only** `user_id, password_hash, is_active, is_verified` — no e-mail, name, phone, membership, or timestamps | return-type assertion test |
| C2 | Exactly **one** row per exact normalised e-mail; no prefix/`ILIKE`/wildcard matching | function body + test |
| C3 | The hash never leaves the Python process: not in `AuthResponse`, `MeResponse`, logs, `session.info`, error bodies, or telemetry | serialisation test + log assertion |
| C4 | Unknown e-mail performs a dummy Argon2id verification against a fixed `DUMMY_HASH` so timing does not distinguish it | route test with timing tolerance |
| C5 | The response body and status are identical for unknown e-mail, wrong password, and disabled account until the password is correct | HTTP test |
| C6 | `EXECUTE` is granted only to `clinicflow_app`; no convenience wrapper or debug endpoint exposes F1 | catalog + route inventory |
| C7 | Login rate limiting stays in front of `authenticate`; moving the lookup into SQL must not bypass it | `test_rate_limit.py` extended |

The review sign-off for B2 is checklist C1–C7 against the implementation, not a further design
round. If the reviewer later requires **zero** hash egress, the only alternative is option B and
its KDF downgrade; that would be a new decision.

**Anti-enumeration.** The app performs a dummy Argon2 verification against a fixed
`DUMMY_HASH` when the function returns no row, so the response time does not reveal account
existence. Unknown e-mail, wrong password, and disabled account all return the same
`INVALID_CREDENTIALS` body. `ACCOUNT_DISABLED` is raised only *after* a correct password,
matching today's behaviour.

### 5.3 Function inventory — pre-login and public

All functions: schema `app`, owner `clinicflow_definer`, `SECURITY DEFINER`,
`SET search_path = pg_catalog, public`, **`REVOKE ALL ON FUNCTION ... FROM PUBLIC`**,
`GRANT EXECUTE ... TO clinicflow_app`, fully qualified table names inside the body.
`CALLED ON NULL INPUT` unless stated `STRICT`. No dynamic SQL anywhere.

---

#### F1. `app.auth_credential_for_login(p_email text)`

* **Purpose.** Return the minimum material needed to verify one password.
* **Signature.** `(p_email text) RETURNS TABLE (user_id uuid, password_hash text, is_active boolean, is_verified boolean)`
  `LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `public.users`: `id`, `password_hash`, `is_active`, `is_verified` filtered by
  `email = pg_catalog.lower(pg_catalog.btrim(p_email))`.
* **Writes.** none.
* **Returns.** 0 or 1 row. Never more.
* **No trusted IDs accepted.** The only parameter is an e-mail; there is no user id, clinic id,
  SQL, or identifier parameter. It cannot be used to read another flow's data.
* **Secret handling.** Returns `password_hash` by design (see §5.2). Never returns e-mail,
  name, phone, memberships, or timestamps.
* **Enumeration.** Returns no row for unknown e-mail; the app applies constant-time dummy
  verification. No error distinguishes "missing" from "inactive".
* **Owner / ACL.** `clinicflow_definer`; owner + `clinicflow_app` only; `PUBLIC` revoked.
* **Transaction / concurrency / error.** `STABLE`, single `SELECT`, no locks. Read-only, so
  replay is harmless. Errors are PG errors; the app maps them to `503`, never to a message
  that includes SQL.
* **Runtime test.** Execute as `clinicflow_rls_runtime` with no GUC; expect exactly one row
  for a seeded user and zero rows for unknown e-mail; assert no `clinic_memberships` data is
  reachable.

---

#### F2. `app.auth_record_login(p_user_id uuid)`

* **Purpose.** Set `last_login_at` after a *successful* password check, without exposing the
  guard-trigger GUC to request code.
* **Signature.** `(p_user_id uuid) RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `public.users` (`id`, `is_active`).
* **Writes.** `public.users.last_login_at = pg_catalog.now()` where `id = p_user_id AND is_active`.
* **Returns.** `void`. A non-existent or disabled id is a no-op, not an error.
* **No trusted IDs.** `p_user_id` is only a row filter; the worst abuse is falsifying a login
  timestamp (integrity, low severity). No column that affects authorization is written.
* **Secrets.** none read, none returned.
* **Owner / ACL.** as above; column `UPDATE (last_login_at)` only.
* **Transaction.** Autocommit under the caller's transaction; idempotent.
* **Runtime test.** Call with a seeded id → row updated; call with a random UUID → no row
  changed, no error; call as unprivileged role → `42501`.

---

#### F3. `app.auth_register_user(p_email text, p_password_hash text, p_full_name text, p_phone text)`

* **Purpose.** Create the `users` row when there is no identity and no INSERT policy.
* **Signature.** `(p_email text, p_password_hash text, p_full_name text, p_phone text) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `public.users.email` (uniqueness).
* **Writes.** `public.users`: `id` (`gen_random_uuid()`), `email`, `password_hash`, `full_name`,
  `phone`, `is_active = true`, `is_verified = false`, `created_at`, `updated_at`.
* **Returns.** the new `user_id`. On duplicate e-mail, the unique violation propagates
  (`SQLSTATE 23505`) and the app maps it to `409 EMAIL_TAKEN`.
* **No trusted IDs.** No id parameter. `is_active`, `is_verified` are **hard-coded**, so a
  caller cannot self-verify or create an admin. No role, membership, or clinic is created here.
* **Secrets.** Receives an Argon2id hash (never a plaintext password). Returns no hash.
* **Owner / ACL.** as above; `INSERT (id,email,password_hash,full_name,phone,is_active,is_verified,created_at,updated_at)`.
* **Transaction / concurrency.** Single `INSERT`; the unique index is the concurrency control.
  No `ON CONFLICT DO NOTHING` (that would hide the conflict and could be used to probe).
* **Runtime test.** Insert succeeds; duplicate returns 23505; an attempt to set
  `is_verified` through any other path still hits `users_guard_security_columns`.

---

#### F4. `app.auth_user_id_by_email(p_email text)`

* **Purpose.** Look up a user id for forgot-password / verification without exposing the hash.
* **Signature.** `(p_email text) RETURNS uuid LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `public.users`: `id`, `email`, `is_active`.
* **Writes.** none.
* **Returns.** `NULL` for unknown **or inactive** users.
* **No trusted IDs.** e-mail only. Least privilege: this function deliberately cannot return a
  hash, so the reset path never touches credential material.
* **Enumeration.** `NULL` is returned for both "missing" and "disabled"; the route always
  responds with the same message and a 202.
* **Runtime test.** Known → uuid; unknown → NULL; disabled → NULL; no other columns reachable.

---

#### F5. `app.auth_consume_password_reset(p_token_hash text, p_new_password_hash text)`

* **Purpose.** Atomically consume a reset token and replace the password.
* **Signature.** `(p_token_hash text, p_new_password_hash text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `public.auth_tokens`: `id`, `user_id`, `purpose`, `used_at`, `expires_at`;
  `public.users`: `id`, `is_active`.
* **Writes.** `auth_tokens.used_at = now()`; `users.password_hash = p_new_password_hash`;
  `auth_sessions.revoked_at = now()` for every non-revoked session of that user.
* **Returns.** `true` on success; `false` for unknown, wrong-purpose, already-used, expired, or
  disabled-account tokens. **One boolean for every failure** so the caller cannot learn which.
* **No trusted IDs.** The token hash is proof material; the user id is derived from the token
  row. No caller-supplied user id.
* **Secrets.** Never returns the token, the hash, or the user row.
* **Owner / ACL.** `SELECT/UPDATE auth_tokens`, `UPDATE users(password_hash)`, `UPDATE auth_sessions(revoked_at)`.
* **Transaction / concurrency / replay.** `SELECT ... FOR UPDATE` on the token row, then all
  updates in one transaction. Two concurrent redemptions serialise; the second sees
  `used_at IS NOT NULL` and returns `false`. There is no window in which the token is marked
  used without the password changing, or vice versa.
* **Error behavior.** Only the boolean leaves the function. Any raised exception aborts the
  whole transaction, so a partial reset is impossible.
* **Runtime test.** Valid → `true` + password verified with the new hash + all sessions
  revoked; reuse → `false`; expired → `false`; wrong purpose → `false`; concurrent calls →
  exactly one `true`; token from another user cannot affect the first user.

---

#### F6. `app.auth_consume_email_verification(p_token_hash text)`

* **Purpose.** Atomically consume a verification token and set `is_verified`.
* **Signature.** `(p_token_hash text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `auth_tokens` (`purpose`, `used_at`, `expires_at`, `user_id`), `users` (`id`).
* **Writes.** `auth_tokens.used_at`, `users.is_verified = true`.
* **Returns.** `true` / `false` (single boolean for all failures).
* **No trusted IDs / secrets.** same pattern as F5; nothing else returned.
* **Concurrency.** `FOR UPDATE`; second concurrent call returns `false`.
* **Runtime test.** valid → `true` and `is_verified` true; reuse → `false`; expired → `false`;
  `password_reset` token presented here → `false`.

---

#### F7. `app.auth_rotate_session(p_token_hash text, p_new_token_hash text, p_new_expires_at timestamptz, p_user_agent text, p_ip text)`

* **Purpose.** Refresh-token rotation with reuse detection.
* **Signature.** `(p_token_hash text, p_new_token_hash text, p_new_expires_at timestamptz, p_user_agent text, p_ip text) RETURNS TABLE (user_id uuid, status text) LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `auth_sessions` (`id`, `user_id`, `revoked_at`, `expires_at`), `users` (`is_active`).
* **Writes.** old session `revoked_at = now()`; new `auth_sessions` row (`user_id`, `token_hash`,
  `expires_at`, `user_agent` truncated to 512, `ip_address` truncated to 64);
  on reuse: `revoked_at = now()` for **all** live sessions of that user.
* **Returns.** `status ∈ {ok, invalid, expired, reused, disabled}` plus `user_id`
  (NULL for `invalid`). The caller already holds the raw token, so the id is not new
  information.
* **No trusted IDs.** The user id is derived from the token row. `p_new_expires_at` is
  validated: must be `> now()` and `<= now() + interval '90 days'`.
* **Secrets.** Only hashes are accepted and stored; the raw token never enters the function.
* **Concurrency / replay.** `SELECT ... FOR UPDATE`. Reuse → revoke the whole family and
  return `reused`. A double-submit race therefore logs the user out rather than issuing two
  valid chains — security over availability, accepted.
* **Errors.** Unknown token and revoked token are distinguished in the *status*, not in an
  exception message, so the route can log `SESSION_REUSED` without leaking row data.
* **Runtime test.** happy path rotates and invalidates the old hash; reuse → old chain revoked;
  expired → `expired`; disabled user → `disabled`; two concurrent refreshes → one `ok`, one
  `reused`; cross-user token cannot rotate another user's session.

---

#### F8. `app.auth_revoke_session(p_token_hash text)`

* **Purpose.** Logout without identity context.
* **Signature.** `(p_token_hash text) RETURNS boolean LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `auth_sessions.id`, `revoked_at`.
* **Writes.** `auth_sessions.revoked_at = now()` where `token_hash = p_token_hash AND revoked_at IS NULL`.
* **Returns.** `true` if a row was revoked, else `false` (the route ignores it).
* **No trusted IDs / secrets.** hash only; nothing returned but a boolean.
* **Runtime test.** revoke once → `true`; revoke again → `false`; unknown hash → `false`; user B
  cannot revoke user A's *other* sessions (only the exact token supplied is affected).

---

#### F9. `app.auth_enqueue_email(p_recipient_email text, p_subject text, p_body text, p_kind text, p_dedupe_key text)`

* **Purpose.** Enqueue auth e-mail that has **no clinic** (the outbox policy forbids this for
  the app role).
* **Signature.** `(p_recipient_email text, p_subject text, p_body text, p_kind text, p_dedupe_key text) RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** none.
* **Writes.** `public.notification_outbox`: `id`, `clinic_id = NULL`, `kind`, `recipient_email`,
  `subject`, `body`, `dedupe_key`, `scheduled_at = now()`, `status = 'pending'`,
  `attempts = 0`.
* **Returns.** `void`.
* **No trusted IDs.** There is no `clinic_id` parameter at all — the function can only create
  global (NULL-clinic) mail. Length caps enforced in SQL: recipient ≤ 320, subject ≤ 200,
  kind ≤ 60, dedupe ≤ 160, body ≤ 20 000. `p_kind` is restricted to an allowlist
  (`password_reset`, `email_verification`).
* **Secrets.** The body may contain the raw link (unavoidable for e-mail delivery), but the
  **dedupe key must not** — see §5.4.
* **Abuse.** Any holder of runtime credentials can send arbitrary mail to any address. That is
  inherent to having a mail path; the containment is that it cannot touch clinic mail, other
  tables, or SQL. Documented, not hidden.
* **Runtime test.** Insert succeeds with `clinic_id IS NULL`; a `kind` outside the allowlist is
  rejected; `dedupe_key` collision is a no-op only if explicitly chosen (default: raise);
  the row is visible to the worker and not to tenant sessions.

---

#### F10. `app.public_active_clinic_by_slug(p_slug text)`

* **Purpose.** Resolve a clinic for public directory, public booking, and registration
  `clinic_slug` — all of which currently fail closed because `clinics` SELECT requires
  membership (D9).
* **Signature.** `(p_slug text) RETURNS TABLE (id uuid, name text, slug text, timezone text, currency text, status text) LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `clinics`: `id`, `name`, `slug`, `timezone`, `currency`, `status`.
* **Writes.** none.
* **Returns.** 0 or 1 row, **only when `status = 'active'`**. Suspended/inactive clinics are
  indistinguishable from missing.
* **No trusted IDs / secrets.** slug only; no patient, membership, or admin columns.
* **Runtime test.** active slug → 1 row; suspended slug → 0 rows; SQL-injection slug →
  0 rows, no error; returned columns exactly the six listed.

---

### 5.4 Reset / verification token handling

Current state (D6): `dedupe_key = "password-reset:{raw_token}"` and the raw token is in the
outbox `body`. Two problems:

1. `dedupe_key` is an indexable, queryable plaintext column; storing the raw token there
   duplicates the secret outside `auth_tokens` (which stores only a SHA-256 hash).
2. The outbox is read by a worker with broad table access; the secret has a longer tail than
   the token's 30-minute life (rows are retained until sent, and possibly longer).

**Stage 4 required change (code, not schema):** `dedupe_key` becomes
`"{kind}:{user_id}:{token_hash}"` (or `"{kind}:{token_hash}"`), which is unique per token,
non-reversible, and safe to index. The raw token remains only inside `body`, which the worker
needs in order to send the link.

**Recorded residual risk:** the outbox `body` is a plaintext secret store for ≤ 30 minutes.
The clean fix is a schema change (`notification_outbox` stores a `token_id` and the worker
renders the link from a short-lived secret), which is **out of Stage 4 scope** and is listed
as an unresolved question in §10 (Q3).

**Token hygiene already in place and preserved:** SHA-256 at rest, 30-minute expiry, single
use, and "new token revokes all outstanding tokens of the same purpose" in
`create_auth_token`. F5/F6 make the consumption atomic, which the current ORM code does not.

---

## 6. Platform-admin design

### 6.1 The core problem

`get_platform_admin` currently calls `is_platform_admin(db, user.id)` on a no-context session.
Under the runtime role the `platform_admins` read returns nothing, so the check always fails
(D2). Simply setting the user GUC would make it work, but the current signature accepts a
`user_id` argument — a pattern that becomes dangerous the moment a caller passes anything other
than the verified token subject.

### 6.2 Identity rule

**Platform-admin status is derived, never supplied.** Every platform function:

1. takes **no** user id and **no** actor id;
2. reads `app.current_user_id()` (set by `get_request_user` from the verified JWT);
3. re-checks `platform_admins` inside the function;
4. returns no rows or raises `42501` if the check fails.

`app.is_platform_admin()` with zero arguments replaces `is_platform_admin(db, user_id)`. The
old Python helper stays only as a thin wrapper that calls the function, so there is exactly one
implementation of "is this user a platform admin".

### 6.3 Function inventory — platform

---

#### F11. `app.is_platform_admin()`

* **Purpose.** Answer only "is the *current context* user an active platform admin".
* **Signature.** `() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `app.current_user_id()`; `public.platform_admins.user_id`.
* **Writes.** none.
* **Returns.** `false` when the GUC is NULL or empty (fail closed).
* **No trusted IDs.** No parameters at all — structurally impossible to ask about another user.
* **Definer requirement.** Owner `clinicflow_definer` (`BYPASSRLS`) so the answer does not
  depend on `platform_admin_read_self`. Under `FORCE RLS` this still works, because FORCE
  applies to the table owner, not to a `BYPASSRLS` role.
* **Runtime test.** platform admin token → `true`; clinic admin / staff / patient → `false`;
  no token (GUC cleared) → `false`; forged GUC for a non-admin → `false`; forged GUC for an
  admin → `true` (**expected**: the GUC is set only from a verified JWT, and this is documented
  as a scoping mechanism, not an authorization boundary).

---

#### F12. `app.assert_platform_admin()`

* **Purpose.** Make the dependency fail with `403` *before* any data query runs.
* **Signature.** `() RETURNS void LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, public`
* **Body.** `IF NOT app.is_platform_admin() THEN RAISE EXCEPTION USING ERRCODE = '42501'; END IF;`
* **Returns.** nothing. Raises `insufficient_privilege` otherwise.
* **Use.** `get_platform_admin` calls this on the request session, so no `/platform/*` handler
  reaches its data call for a non-admin. F13–F15 also self-check (defence in depth) and return
  zero rows rather than raising, so a code path that forgets the dependency still cannot leak.
* **Runtime test.** non-admin → `42501`; admin → no error; NULL context → `42501`.

---

#### F13. `app.platform_clinic_overview(p_since timestamptz)`

* **Purpose.** The `/platform/clinics` payload: clinic metadata + per-clinic counts.
* **Signature.** `(p_since timestamptz) RETURNS TABLE (id uuid, name text, slug text, status text, timezone text, currency text, created_at timestamptz, doctors_count bigint, patients_count bigint, appointments_30d bigint, last_appointment_at timestamptz) LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `clinics` (`id,name,slug,status,timezone,currency,created_at`); aggregate
  `count(*)` on `doctors`, `patients`; `count(*)` on `appointments` filtered by `created_at >= p_since`;
  `max(created_at)` on `appointments`.
* **Writes.** none.
* **Returns.** one row per clinic — **no patient names, no appointment rows, no user rows**.
  Aggregates only.
* **Self-check.** First statement: `IF NOT app.is_platform_admin() THEN RETURN; END IF;`.
* **No trusted IDs.** `p_since` is a time bound only; if `NULL`, the function substitutes
  `now() - interval '30 days'` (never "all time").
* **Definer / FORCE.** Owner `BYPASSRLS`; required because per-clinic aggregates must cross
  every tenant boundary. It is the *only* way the console sees cross-tenant counts.
* **Runtime test.** admin → both seeded clinics, counts match seed; non-admin → 0 rows;
  NULL `p_since` → 30-day semantics; call as a role without `EXECUTE` → `42501`;
  `FORCE RLS` simulation → same result; returned column set asserted exactly.

---

#### F14. `app.platform_stats(p_since timestamptz)`

* **Purpose.** The `/platform/stats` payload.
* **Signature.** `(p_since timestamptz) RETURNS TABLE (clinics_total bigint, clinics_active bigint, clinics_suspended bigint, doctors_total bigint, patients_total bigint, appointments_30d bigint, collections_30d_minor bigint) LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** aggregate `count(*)` / `sum()` on `clinics`, `doctors`, `patients`, `appointments`,
  `payments`, `refunds`. **No row-level return.**
* **Writes.** none.
* **Self-check.** same as F13. Non-admin → zero rows.
* **Numeric safety.** `coalesce(sum(...), 0)` and `::bigint`; payments − refunds may be negative
  and is returned as-is (matches current behaviour).
* **Runtime test.** admin → matches the ORM-computed seed values; non-admin → 0 rows; no
  per-clinic breakdown is returned.

---

#### F15. `app.platform_set_clinic_status(p_clinic_id uuid, p_status text, p_reason text)`

* **Purpose.** The `/platform/clinics/{id}/status` write path, atomically: update clinic,
  notify active clinic admins, write the audit record.
* **Signature.** `(p_clinic_id uuid, p_status text, p_reason text) RETURNS TABLE (id uuid, name text, slug text, status text, timezone text, currency text, created_at timestamptz, doctors_count bigint, patients_count bigint, appointments_30d bigint, last_appointment_at timestamptz) LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public`
* **Reads.** `clinics` (existence + current status); `clinic_memberships`
  (`user_id`, `role`, `status`) where `role = 'clinic_admin' AND status = 'active'`.
* **Writes.** `clinics.status`; one `notifications` row per active clinic admin
  (`user_id`, `clinic_id`, `type = 'system'`, title, body); one `audit_logs` row
  (`clinic_id`, `actor_user_id = app.current_user_id()`, `action = 'platform.clinic_status_changed'`,
  `resource_type = 'clinic'`, `resource_id`, `meta = {status, reason}`).
* **Returns.** the same shape as F13 for the updated clinic (so the route does not re-read).
* **Validation inside the function.**
  * `p_status` must be exactly `'active'` or `'suspended'` (string literal check), else
    `RAISE EXCEPTION ERRCODE='22023'` → `400`.
  * `p_reason` is trimmed and truncated to 500 characters, stored as data.
  * Unknown `p_clinic_id` → no rows returned → `404` (not an exception, to avoid
    distinguishing "not found" from "not permitted").
* **Self-check.** `IF NOT app.is_platform_admin() THEN RETURN; END IF;` — before any write.
  **No actor parameter:** the audit actor is the GUC user id, so a caller cannot attribute the
  change to someone else.
* **Transaction.** Entire body runs in the caller's transaction. `FOR UPDATE` on the clinic row
  serialises concurrent status changes; notifications and audit commit or roll back together.
* **Definer / FORCE.** Owner `BYPASSRLS`; needed to `UPDATE clinics` (no policy exists), to
  insert notifications for *other* users, and to insert an audit row for this clinic.
* **Runtime / HTTP tests.** admin → status persists, exactly one audit row, one notification
  per active clinic admin; clinic admin / staff / patient → 403 before any write; forged
  `actor_user_id` in the request body is ignored (there is no such field); `p_status` injection
  attempt → 400, no row changed; concurrent updates → last writer wins, one audit row each;
  rollback on notification failure leaves the clinic unchanged.

### 6.4 What is deliberately **not** built

* No `app.platform_query(sql)` / `app.get_table(name)` / generic admin reader.
* No platform function that returns `users`, `patients`, `appointments`, `invoices` rows.
  The console's current contract (`PlatformClinicOut`, `PlatformStatsOut`) needs only
  aggregates and clinic metadata; anything larger should be a new, separately reviewed
  function.
* No platform branch added to any tenant policy.
* No `BYPASSRLS` grant to `clinicflow_app` or `clinicflow_rls_runtime`.

### 6.5 Endpoints and data requirements (confirmed, no clarification needed)

| Endpoint | Required data | Provided by |
|---|---|---|
| `GET /api/v1/platform/clinics` | clinic metadata + doctor/patient/appointment counts + `last_appointment_at` | F13 |
| `GET /api/v1/platform/stats` | totals + 30-day appointments + collections | F14 |
| `PATCH /api/v1/platform/clinics/{id}/status` | status update + admin notifications + audit + updated row | F15 |
| dependency `get_platform_admin` | boolean admin status for the current user | F11 + F12 |

These match `backend/app/schemas/platform.py` and `backend/app/api/v1/platform.py` exactly.
**No platform endpoint needs raw tenant rows,** so no broader bypass is justified. If a future
console feature does, it must be a new review (option B in `RLS_HARDENING_DESIGN.md` §B3).

### 6.6 B4 — user creation paths (approved, narrow)

The decision requires a narrowly scoped, authorised creation path for **all three** request
paths that create a `users` row. Each is a separate function so an unauthenticated caller can
never reach an admin variant, and no caller can assign privileged attributes.

| Caller class | Endpoint | Function | Authorisation asserted inside the function |
|---|---|---|---|
| Anonymous | `POST /auth/register` | **F3** `app.auth_register_user` | none needed — public registration |
| Active clinic admin | `POST /clinic/staff` | **F16** `app.clinic_create_staff_user` | `app.is_active_clinic_admin(app.current_clinic_id())`, else `42501` |
| Active clinic admin | `POST /catalog/doctors` | **F17** `app.clinic_create_doctor_user` | `app.is_active_clinic_admin(app.current_clinic_id())`, else `42501` |

**F16.** `(p_email text, p_password_hash text, p_full_name text, p_phone text) RETURNS uuid`

* No clinic-id parameter: derives the clinic from `app.current_clinic_id()`.
* Writes only the `users` row. The membership and doctor rows stay in the app, where the
  Stage 2 policies already authorise an active clinic admin.
* Hard-codes `is_active = true`, `is_verified = false`.

**F17.** `(p_email text, p_password_hash text, p_full_name text, p_phone text) RETURNS uuid`

* Same authorisation and shape as F16.
* **Replaces a live privilege bug:** `catalog.py:245-251` creates the user with
  `is_verified=True`. Under B4 that attribute is no longer caller-controllable. The function
  hard-codes `is_verified = false`; the doctor still verifies their own e-mail. If the product
  genuinely wants admin-created doctors pre-verified, that is a **separate explicit flag in
  the function signature** with its own review — not a side effect of identity creation.

**Binding B4 conditions.**

| # | Condition | Enforced by |
|---|---|---|
| D1 | No function accepts `is_active`, `is_verified`, `role`, `clinic_id`, or `id` as a parameter | signature assertion test |
| D2 | `is_active` / `is_verified` are literals inside the function body | body review + insert test |
| D3 | Duplicate e-mail → `23505`, mapped to `409`; never a silent upsert | test |
| D4 | The public variant (F3) cannot be made to create a membership, doctor, or admin row | return-type + row-count test |
| D5 | The admin variants fail closed when `current_clinic_id()` is NULL or the caller is not an active clinic admin | `42501` test matrix |
| D6 | An admin of clinic A cannot create a user *and* a membership for clinic B through this path | cross-clinic test |

This is recorded so the implementer does not widen `auth_register_user` into a staff-creation
function, and does not "fix" the doctor auto-verify by adding a parameter.

---

## 7. Ownership, grants, and PostgreSQL semantics

### 7.1 The definer role

| Property | Value | Reason |
|---|---|---|
| Name | `clinicflow_definer` | dedicated, greppable |
| `LOGIN` | `NOLOGIN` | cannot be used as a connection identity |
| `SUPERUSER` | `NOSUPERUSER` | no DDL, no `pg_read_all_data` shortcuts |
| `BYPASSRLS` | **`BYPASSRLS`** | required: `FORCE RLS` would otherwise block the owner; and policies are the thing being bypassed |
| `CREATEROLE` / `CREATEDB` | `NOCREATEROLE` / `NOCREATEDB` | least privilege |
| Owns tables | **no** | if it owned tables, `FORCE RLS` semantics and ownership drift would be harder to reason about |
| Member of | nothing | not granted to `clinicflow_app`; membership would make it an escalation path |
| `clinicflow_app` / runtime membership in it | **no** | the runtime must not be able to `SET ROLE` into the owner |

**Why not the migration role:** the test migration role is a superuser; in production a
superuser-owned definer function is effectively a full bypass with no accountability and no
ability to de-privilege later. **Why not `clinicflow_app`:** the app role is a policy target;
making it a definer owner would let it bypass its own policies.

**Why `BYPASSRLS` is unavoidable here and still bounded:** `FORCE ROW LEVEL SECURITY` applies
to the table owner but **not** to a role with `BYPASSRLS`. A function that must return
cross-tenant aggregates or write an audit row for an arbitrary clinic cannot do so through any
policy. The containment is that the role is `NOLOGIN`, is not a member of anything, owns no
tables, and the functions give it a fixed, audited query surface. It is *not* a general
bypass: it cannot be reached from a request except through one of the nineteen functions defined
in this review (fifteen in Stage 4a; F16–F18 in 4b; F19 deferred with the worker role).

> **Stage 5 interaction.** When `FORCE ROW LEVEL SECURITY` is enabled and table ownership moves
> to a dedicated `clinicflow_migrator`, `clinicflow_definer` must remain **separate** and
> unmodified. `app.is_active_clinic_admin` keeps its current RLS-bypassing owner until Stage 5
> explicitly reassigns it; Stage 4 must not change that owner.

### 7.1a Conditions attached to B1 approval (binding)

The decision approves a `NOLOGIN` definer role **only** with these restrictions. Each is an
assertion in the implementation, not a guideline.

| Condition | Requirement | Assertion |
|---|---|---|
| Ownership is exclusive | Only `clinicflow_definer` may own F1–F19. No `CREATE OR REPLACE` may leave another owner | catalog: `proowner = 'clinicflow_definer'::regrole` for every listed signature |
| Execution grants are minimal | `PUBLIC` revoked on every function; `EXECUTE` granted **only** to `clinicflow_app`; no grant to `clinicflow_rls_runtime`, `clinicflow_test_admin`, or any human role | catalog: `proacl` contains exactly `clinicflow_definer=X/...` and `clinicflow_app=X/...` |
| Role membership is empty | **No role is a member of `clinicflow_definer`.** The migration role uses superuser `ALTER ... OWNER TO`; nothing can `SET ROLE clinicflow_definer` | catalog: `NOT EXISTS (SELECT 1 FROM pg_auth_members WHERE roleid = 'clinicflow_definer'::regrole)` |
| Not a login identity | `rolcanlogin = false`; the role must never appear in a DSN | catalog: `rolcanlogin = false` |
| No inheritance of power | Role owns no tables and is a member of nothing | catalog: 0 rows in `pg_class.relowner`, 0 rows in `pg_auth_members.member` |
| Schema surface | `USAGE` on `public` and `app`; `CREATE` on `app` only for object ownership | catalog: `nspacl` |
| Verified under `FORCE ROW LEVEL SECURITY` | The whole matrix (§9) is re-run with `FORCE` enabled on a scratch copy; results must be identical | `stage4_force_rls_probe` test, marked skip-if-not-forced |

**Runtime test for the conditions themselves** (not only for the functions):

```text
1. As clinicflow_test_admin: attempt SET ROLE clinicflow_definer -> must fail (no membership).
2. As clinicflow_rls_runtime: execute each function -> succeeds only via clinicflow_app.
3. As a freshly created NOLOGIN role with schema USAGE: execute each function -> 42501.
4. Search pg_proc for any app function with prosecdef = false among F1-F19 -> none.
5. Search pg_proc for any app function whose proacl is NULL (default PUBLIC) -> none.
```

### 7.2 Function owner / ACL matrix

| Function | Owner | `SECURITY` | `search_path` | `PUBLIC` | `clinicflow_app` | Other |
|---|---|---|---|---|---|---|
| F1 `auth_credential_for_login` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F2 `auth_record_login` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F3 `auth_register_user` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F4 `auth_user_id_by_email` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F5 `auth_consume_password_reset` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F6 `auth_consume_email_verification` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F7 `auth_rotate_session` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F8 `auth_revoke_session` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F9 `auth_enqueue_email` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | worker uses same grant |
| F10 `public_active_clinic_by_slug` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F11 `is_platform_admin` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F12 `assert_platform_admin` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F13 `platform_clinic_overview` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F14 `platform_stats` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |
| F15 `platform_set_clinic_status` | `clinicflow_definer` | DEFINER | `pg_catalog, public` | revoked | EXECUTE | — |

`schema app` `USAGE`: `clinicflow_app` only (already true). `clinicflow_rls_runtime` reaches
`app` **through membership in `clinicflow_app`**, not through a direct grant.

The 4b functions (F16, F17, F18) and the deferred F19 follow exactly the same owner,
`SECURITY DEFINER`, `search_path`, `PUBLIC`-revocation and `EXECUTE` rules. They are omitted from
the table above only because they are not in slice 4a; they must be added to the catalog
assertions in the same change that introduces them.

### 7.3 Table privileges granted to the definer role

`BYPASSRLS` bypasses **policies**, not **privileges**. The definer role therefore needs
explicit, column-scoped grants:

| Table | Privilege | Columns |
|---|---|---|
| `users` | SELECT | `id, email, password_hash, full_name, phone, is_active, is_verified` |
| `users` | INSERT | `id, email, password_hash, full_name, phone, is_active, is_verified, created_at, updated_at` |
| `users` | UPDATE | `last_login_at, password_hash, is_verified` |
| `auth_sessions` | SELECT, INSERT, UPDATE | `id, user_id, token_hash, expires_at, revoked_at, user_agent, ip_address, created_at` |
| `auth_tokens` | SELECT, INSERT, UPDATE | `id, user_id, purpose, token_hash, expires_at, used_at, created_at` |
| `clinics` | SELECT | `id, name, slug, status, timezone, currency, created_at` |
| `clinics` | UPDATE | `status` |
| `clinic_memberships` | SELECT | `user_id, clinic_id, role, status` |
| `doctors` | SELECT | `id, clinic_id` |
| `patients` | SELECT | `id, clinic_id` |
| `appointments` | SELECT | `id, clinic_id, created_at` |
| `payments` | SELECT | `amount_minor, paid_at` |
| `refunds` | SELECT | `amount_minor, refunded_at` |
| `notifications` | INSERT | `id, user_id, clinic_id, type, title, body, read_at, created_at` |
| `audit_logs` | INSERT | `id, clinic_id, actor_user_id, action, resource_type, resource_id, meta, request_id, created_at` |
| `notification_outbox` | INSERT | `id, clinic_id, kind, recipient_email, subject, body, scheduled_at, status, attempts, last_error, dedupe_key, sent_at, created_at` |

No `DELETE`, no `TRUNCATE`, no DDL, no sequence grants (UUIDs are generated in SQL or Python).

### 7.4 What the runtime role must **stop** being able to do

> **Superseded by §17.** This subsection records the original intent. §17 is the authoritative,
> per-grant analysis after B5: it separates revokes that are safe now (§17.4) from those that
> need a replacement function first (§17.5). Where the two differ, **§17 governs**.

Without this step the functions are an alternative path, not a containment boundary (D7/B5).

| Grant to revoke from `clinicflow_app` | Replaced by | Risk if kept |
|---|---|---|
| `INSERT users` | F3 / F16 / F17 | arbitrary user rows, bypassing the guard trigger's insert-time assumptions |
| `UPDATE users` on `password_hash, is_verified, is_active, email, last_login_at` | F2, F3, F5, F6 | the `app.allow_user_security_update` GUC remains a sufficient condition |
| `INSERT/UPDATE/DELETE notification_outbox` | F9 + worker path | raw tokens written by any code path |
| `INSERT/UPDATE/DELETE clinics` | F15 | clinic status changed without audit |
| `INSERT/UPDATE/DELETE platform_admins` | none (no legitimate app write) | self-grant already blocked by policy; grant removal is defence in depth |
| `DELETE audit_logs` | none | audit tampering |

**Must be verified before each revoke** (these routes keep working through narrow column grants
rather than whole-table grants):

* clinic settings/profile updates — check whether they write `clinics` or `clinic_settings`;
* doctor/patient profile updates — must not depend on the `users` security columns;
* the notification worker — needs `SELECT`/`UPDATE` on `notification_outbox`; keep those, remove
  `INSERT` from the *request* role only if the worker runs as a distinct role (Stage 5/6).
  Until then, F9 plus a retained `UPDATE` for the worker is the minimum safe split.

Recommendation: land the revokes in the same migration as the functions, but gate each one on a
test that exercises the corresponding route. A revoke that breaks a legitimate flow is a
regression, not a hardening.

### 7.5 `search_path`, qualification, and `SECURITY DEFINER` hazards

* Every function body uses `pg_catalog.` for built-ins (`lower`, `btrim`, `now`,
  `gen_random_uuid`) and `public.` for tables.
* `SET search_path = pg_catalog, public` is set **inside the function definition**, not via a
  role default, so it survives `SET ROLE`.
* `SET search_path` on the function does not remove `pg_temp` from resolution in older
  PostgreSQL; PG 16 always searches `pg_temp` last for relations but *first* for operators when
  `search_path` includes it implicitly. Fix: the explicit two-entry `search_path` excludes
  `pg_temp`, which is the recommended mitigation.
* No function accepts a table name, column name, or SQL fragment.
* No `SECURITY DEFINER` function calls another `SECURITY DEFINER` function that is owned by a
  *different*, more-privileged role. F12 calls F11, F15 calls F11 — same owner, same privilege
  level, so no escalation chain exists.
* Triggers: `users_guard_security_columns` is `SECURITY INVOKER` and checks
  `current_user IN (table owner, ...)` / the GUC flag. When a definer function updates
  `users`, the trigger sees `current_user = clinicflow_definer`. During implementation the
  trigger must be updated to treat the definer role as an authorised writer **by role name**,
  or (preferred) F2/F5/F6 must be the only writers and the trigger must allow exactly those
  columns. This is a **migration-visible dependency** and is listed in §8.
* Transaction-local GUCs are never treated as proof of identity in a function. F11 uses the GUC
  only to *select a row*, and the row's existence is the authorization.

### 7.6 Ownership and grants across migrations

* `CREATE OR REPLACE FUNCTION` preserves owner and ACL.
* `DROP FUNCTION` loses both. `downgrade()` must therefore re-create nothing and simply drop,
  because the upgrade re-applies owner/ACL on the way back up.
* The migration must end with an **idempotent assertion block** (or a catalog test) that fails
  the migration if, for any of F1–F15: `proowner <> 'clinicflow_definer'`,
  `proconfig <> {search_path=pg_catalog, public}`, or `proacl` contains `=X/` (PUBLIC).
  This is the only reliable way to catch a future `CREATE OR REPLACE` that forgets the ACL.
* There are no `ALTER DEFAULT PRIVILEGES ... IN SCHEMA app` entries today. The migration should
  **not** add a schema-wide default that grants EXECUTE to `clinicflow_app`; it must grant per
  function, so a future accidental function is not silently exposed.

### 7.7 GUC vs authorization boundary

The single most important clarification for reviewers:

> `app.current_user_id` is **not** an authentication factor. It is a row-scoping hint that the
> application sets after it has authenticated the caller. Any SQL-injection vulnerability that
> can run `set_config('app.current_user_id', '<uuid>', true)` can impersonate that user for
> tenant reads — this is true today and is unchanged by Stage 4.

Stage 4 reduces the blast radius in two ways: (a) the runtime role loses direct DML on security
tables, so impersonation cannot mint platform-admin rows or change passwords; (b) the platform
functions ignore any caller-supplied identity and re-derive admin status from
`platform_admins`. It does **not** claim to survive arbitrary SQL execution inside the app
process, and no design at this layer can.

---

## 8. Migration and rollback

### 8.1 Shape

Single revision, `down_revision = 'b4e7c2a91d38'`.

```text
upgrade():
  1. CREATE ROLE clinicflow_definer NOLOGIN NOSUPERUSER BYPASSRLS
       NOCREATEROLE NOCREATEDB NOINHERIT;        (guarded by IF NOT EXISTS via DO block)
  2. GRANT USAGE, CREATE ON SCHEMA app TO clinicflow_definer;  -- CREATE is required for the
                                                     new owner to hold objects in the schema
  3. column-scoped GRANTs to clinicflow_definer   (table §7.3)
  4. CREATE FUNCTION F1..F15                       (SET search_path, fully qualified)
  5. ALTER FUNCTION ... OWNER TO clinicflow_definer  (explicit; do not rely on the creator)
  6. REVOKE ALL ON FUNCTION ... FROM PUBLIC
  7. GRANT EXECUTE ON FUNCTION ... TO clinicflow_app
  8. revoke the runtime DML grants in §7.4          (only those covered by a route test)
  9. assertion block: owner / search_path / ACL for all 15
```

`downgrade()`:

```text
  1. GRANT back the DML revoked in step 8        (exact inverse, so the app is functional again)
  2. DROP FUNCTION F15 .. F1                     (in dependency order: F12/F15 before F11)
  3. REVOKE the definer's table privileges
  4. leave the role in place                     (dropping it would fail if any dependency
                                                  remains and is not needed for rollback)
```

Leaving the role is deliberate: role creation/drop is the riskiest part to automate, and a
dangling `NOLOGIN`, no-membership, table-less role is inert.

**Slice split.** 4a ships the shape above with F1, F2, F7, F8, F10–F15 and revokes R1–R8/R14.
4b is a *separate* revision (`down_revision` = the 4a migration) adding F3, F5, F6, F9, F16, F17,
F18 and R9–R12. 4c/Stage 6 adds F19 and R13 with the worker role. Do not merge 4b into 4a to
"finish auth in one go" — that is exactly the sequencing the decisions rejected.

### 8.2 Risks

| Risk | Mitigation |
|---|---|
| Migration runs as a role without `CREATEROLE` in production | documented precondition; test migration role is superuser; production migrator must be granted `CREATEROLE` **or** the role is created out-of-band and the migration asserts its attributes |
| `BYPASSRLS` cannot be granted by a non-superuser | `CREATEROLE` + `BYPASSRLS` grant requires superuser or `CREATEROLE` with admin option; document as a deployment prerequisite |
| A revoke in step 8 breaks a route | one revoke per route test; land revokes only for flows exercised by F1–F15 |
| `ALTER FUNCTION ... OWNER TO clinicflow_definer` requires the executor to be a member of that role (or superuser) | the migration role is already `BYPASSRLS`/superuser in test, so membership adds no privilege; in production prefer a superuser DDL role that holds the role **without** `INHERIT`, and document it. Never grant `clinicflow_definer` to `clinicflow_app` or the runtime role |
| The `users` guard trigger rejects definer updates | update the trigger in the same migration; test F2/F5/F6 explicitly |
| `FORCE RLS` (Stage 5) changes behavior | F1–F15 are owner-`BYPASSRLS`; add a test that simulates FORCE on a copy |
| `CREATE OR REPLACE` in a later migration silently resets ACL | assertion block in the current migration + a permanent catalog test in `test_rls_migration.py` |
| Downgrade re-grants too much | the downgrade inverse is written from the exact `REVOKE` list, not from a template |

### 8.3 Out of scope for this migration

* `FORCE ROW LEVEL SECURITY` (Stage 5).
* Removing `CREATEROLE`/`CREATEDB` from `clinicflow_rls_runtime` (Stage 5).
* A worker role (Stage 6).
* Schema changes to `notification_outbox` (Q3).
* Any change to `app.is_active_clinic_admin` ownership (Stage 5).

---

## 9. Per-function abuse-case test matrix

Legend — **R** = restricted runtime role (`clinicflow_rls_runtime`), **O** = isolated
definer/owner inspection (`clinicflow_definer` attributes and catalog), **M** = migration role
(superuser in test), **H** = HTTP-level integration.

### 9.1 Cross-cutting (applies to every function)

| # | Test | Level | Expected |
|---|---|---|---|
| X1 | Anonymous / no GUC calls the function directly | R | flow-specific: `NULL`/0 rows/`false`/`42501`; never data |
| X2 | Role without `EXECUTE` (e.g. a fresh role) calls it | M | `42501 permission denied for function` |
| X3 | `proacl` contains `=X/` (PUBLIC) | O | assertion fails the build |
| X4 | `proowner` ≠ `clinicflow_definer` | O | assertion fails |
| X5 | `proconfig` ≠ `{search_path=pg_catalog, public}` | O | assertion fails |
| X6 | Function has no `SECURITY DEFINER` | O | assertion fails |
| X7 | SQL injection in every `text` parameter (`'; DROP TABLE`, `' OR 1=1--`, Unicode, 10 KB payloads) | R + H | parameterized; no extra rows, no error detail leakage |
| X8 | Call inside a transaction, then `ROLLBACK`, then reuse the pooled connection | R | no state, no locks, no GUC leak (`after_begin` replay) |
| X9 | `FORCE ROW LEVEL SECURITY` enabled on a scratch copy | R | identical results (owner is `BYPASSRLS`) |
| X10 | Return-shape assertion: exact column set, no hash/token/unrelated columns | R | schema matches §5/§6 exactly |
| X11 | `current_user` inside the definer body is `clinicflow_definer`, not the caller | M | asserted via a temporary logging wrapper or `RAISE NOTICE` in a test-only clone |
| X12 | Nested call graph: F12→F11, F15→F11 | O | same owner; no cross-owner chain |

### 9.2 Per-function

| Function | Positive | Negative / abuse | Level |
|---|---|---|---|
| **F1** `auth_credential_for_login` | seeded user → 1 row, hash verifies | unknown e-mail → 0 rows; disabled user → row but `is_active=false`; injection e-mail → 0 rows; patient cannot obtain another user's row (only the exact e-mail matches) | R, H |
| **F2** `auth_record_login` | `last_login_at` advances | random UUID → 0 rows changed; disabled user → 0 rows changed; no other column changes (assert `password_hash`, `is_verified`, `is_active` unchanged) | R |
| **F3** `auth_register_user` | new user, `is_verified=false`, `is_active=true` | duplicate e-mail → 23505; attempt to inject `is_verified=true` (no such parameter) → impossible; `PUBLIC` cannot execute; e-mail length > 320 → `22001` | R, H |
| **F4** `auth_user_id_by_email` | known → uuid | unknown → NULL; disabled → NULL; no hash in return type | R |
| **F5** `auth_consume_password_reset` | `true`, new hash verifies, all sessions revoked | reuse → `false`; expired → `false`; verification-purpose token → `false`; unknown hash → `false`; two concurrent calls → exactly one `true`; token of user A cannot change user B; old password no longer verifies | R, H |
| **F6** `auth_consume_email_verification` | `true`, `is_verified=true` | reuse → `false`; expired → `false`; reset token → `false`; concurrent → one `true`; `is_verified` not settable by any other runtime path | R, H |
| **F7** `auth_rotate_session` | `ok` + new hash; old hash revoked | reuse → `reused` + whole family revoked; expired → `expired`; disabled user → `disabled`; unknown → `invalid`; `p_new_expires_at` in the past → `22023`; > 90 days → `22023`; concurrent → one `ok`, one `reused` | R, H |
| **F8** `auth_revoke_session` | `true`, session no longer rotates | second call → `false`; unknown → `false`; does not revoke other sessions of the same user | R, H |
| **F9** `auth_enqueue_email` | row with `clinic_id NULL`, status pending | `kind` outside allowlist → `22023`; recipient > 320 → `22001`; dedupe collision → error (not silent); cannot write a non-NULL `clinic_id` (no parameter); tenant session cannot read the row | R, H |
| **F10** `public_active_clinic_by_slug` | active slug → 1 row, exactly 6 columns | suspended → 0 rows; unknown → 0 rows; injection → 0 rows; no membership/user columns | R, H |
| **F11** `is_platform_admin` | admin → `true` | clinic admin → `false`; staff → `false`; patient → `false`; NULL GUC → `false`; forged GUC non-admin → `false` | R, H |
| **F12** `assert_platform_admin` | admin → no error | clinic admin → `42501`; staff → `42501`; patient → `42501`; anonymous → `42501` | R, H |
| **F13** `platform_clinic_overview` | admin → all clinics + correct counts | non-admin → 0 rows; no patient/appointment/user rows; `p_since` NULL → 30 days; column set exact | R, H |
| **F14** `platform_stats` | admin → totals match seed | non-admin → 0 rows; no per-clinic breakdown; negative collections handled | R, H |
| **F15** `platform_set_clinic_status` | status persisted; 1 audit row; N notifications | clinic admin/staff/patient/anonymous → 403/0 rows, **no write**; invalid status → 22023; unknown clinic → 0 rows; injection in `reason` → stored as text only; concurrent updates → serialised; notification failure → clinic unchanged; audit actor = token subject (not a body field) | R, H |
| **F16** `clinic_create_staff_user` (Stage 4b) | admin → user created | staff → `42501`; patient → `42501`; anonymous → `42501`; admin of clinic A with clinic B context → `42501`; cannot set `is_verified` | R, H |
| **F17** `clinic_create_doctor_user` (Stage 4b) | admin → user created, `is_verified = false` | staff/patient/anonymous → `42501`; cannot request `is_verified = true` (no parameter); cross-clinic context → `42501`; duplicate e-mail → 23505 | R, H |
| **F18** `clinic_update_profile` (Stage 4b) | clinic admin → eight profile columns updated, one audit row | staff/patient → `42501`; no `status`/`slug` parameter exists; `status` cannot change through this path; non-admin of the clinic → `42501`; NULL keeps the existing value | R, H |

### 9.3 Which level is mandatory

| Claim | Must be proven at |
|---|---|
| Grants, owner, `search_path`, `PUBLIC` revocation, `SECURITY DEFINER` | **O** (catalog, isolated) |
| RLS / `FORCE RLS` bypass by the definer role and *only* the definer role | **R** + a `FORCE` scratch copy |
| No cross-tenant rows reachable by the runtime role | **R** |
| Concurrency, replay, rollback, connection reuse | **R** (two sessions, explicit transactions) |
| Anti-enumeration, status codes, cookie behaviour, no secret in the response body | **H** (TestClient / httpx) |
| Route wiring: no handler uses `get_db()` for auth or platform data | **H** + a static test that greps `api/v1/{auth,platform}.py` for `get_db` |

### 9.4 Existing suites to extend (do not rewrite)

* `test_rls_migration.py` — add the catalog assertions of X3–X6 for F1–F15.
* `test_authorization_escalation.py` — add F11/F12/F15 negative cases; keep every existing
  Stage 2 assertion.
* `test_request_context.py` — add F7/F8 lifecycle and pooled-connection reuse.
* `test_security.py` — add F1/F5/F6 password and token replay cases; fix the three known
  seed-data failures separately (they are pre-existing and unrelated).
* `test_rls_enforcement.py` — remains blocked until Stage 4 lands; then becomes the **H**
  layer for the matrix above.
* New `test_stage4_functions.py` — the **R** and **O** layers, so the DB-level matrix can run
  without HTTP fixtures.

---

## 10. Dependencies and unresolved questions

### Decision status (recorded in §16)

| ID | Question | Status after §16 |
|---|---|---|
| **B1/Q1** | Dedicated `NOLOGIN BYPASSRLS` owner | **Resolved — approved with conditions.** §7.1a is binding; production creation must be a documented `CREATEROLE`/`BYPASSRLS` deployment step |
| **B2/Q2** | App-side Argon2id with minimal hash egress | **Resolved — approved with conditions**, subject to a C1–C7 review of the implementation |
| **B3/Q3** | `auth_enqueue_email` + `dedupe_key` | **Open.** `dedupe_key` must never hold a raw token (decided). The body/outbox design is §18; choose O1/O2/O3 and the retention window |
| **B4/Q4** | Narrow `users` INSERT path | **Resolved — approved.** Three separate functions, D1–D6 |
| **B5/Q5** | Runtime de-privileging | **Open.** §17 classifies every grant; R1–R14 need individual sign-off |

### Product / API questions

| ID | Question | Impact if unresolved |
|---|---|---|
| Q6 | Does any current or near-term console screen need raw tenant rows (patient lists, appointment detail)? | If yes, the aggregate-only design must be extended in a **new** review (option B), not by widening F13 |
| Q7 | Should `p_reason` from the status-update payload be shown to clinic admins verbatim, or normalised? | Currently copied into the notification body and audit `meta`; unbounded text was the only concern, now capped at 500 |
| Q8 | Is `POST /clinic/staff` (F16) in Stage 4 or Stage 4b? | **Resolved:** Stage 4b, with `POST /catalog/doctors` (F17) and `PATCH /clinic` (F18) |
| Q9 | Are `/public/*` endpoints (F10) in scope for Gate G2, or a separate functional gate? | Public booking stays broken under RLS; F10 is cheap but expands the test surface |
| Q10 | Where does login throttling live today, and does it survive the move to functions? | `test_rate_limit.py` exists; the design assumes the limiter stays in front of `authenticate`, not in the DB |

### Technical follow-ups already identified

| ID | Item | Stage |
|---|---|---|
| T1 | `users_guard_security_columns` must recognise `clinicflow_definer` as an authorised writer for exactly `last_login_at`, `password_hash`, `is_verified` | Stage 4 |
| T2 | `app.current_user_id()` / `app.current_clinic_id()` still have default `PUBLIC EXECUTE` and no fixed `search_path` | Stage 4 hygiene (low risk: they are invoker, read a GUC) |
| T3 | Three `test_security.py` seed-data failures (`owner@sunrise.demo` has no `lakeside` membership) | Stage 6 |
| T4 | `notification_outbox.body` plaintext token retention | post-Stage 4 |
| T5 | Worker role split so request code never needs outbox `UPDATE` | Stage 6 |

---

## 11. Ordered, minimal implementation plan

Each step is independently reviewable and testable. No step may be skipped to "make login work".

| # | Step | Slice | Exit criterion |
|---|---|---|---|
| 1 | Record the decisions (§16) and approve 4a | — | this document updated; 4a authorised |
| 2 | Migration: `clinicflow_definer` + schema grants + §7.1a assertion block (no functions) | 4a | catalog assertions pass |
| 3 | Migration: F1, F2, F7, F8, F10 — explicit owner/`REVOKE`/`GRANT` | 4a | R-layer green for auth/public |
| 4 | Migration: F11–F15 + platform assertion | 4a | O-layer green; platform R-layer green |
| 5 | Guard trigger: allow `clinicflow_definer` for exactly `last_login_at`, `password_hash`, `is_verified` | 4a | F2 R-layer green; all Stage 2 trigger tests still green |
| 6 | Wire login/refresh/logout/`/auth/me`: F1 + F2 + F7 + F8; set the user GUC after authentication so `build_auth_response` and F11 work | 4a | H-layer login/refresh/logout green; no `get_db` in those handlers |
| 7 | Wire `deps.get_platform_admin` → F12; `tenancy.is_platform_admin` → F11; `platform.py` → F13–F15 | 4a | H-layer platform green; non-admin → 403 before query |
| 8 | Wire `/public/*` → F10 | 4a | public read works; suspended clinic → 404 |
| 9 | Apply revokes **R1–R8 + R14** only | 4a | every existing route test green; catalog shows the grants gone |
| 10 | Decide B3 (§18) and sign off R9–R13 | — | 4b unblocked |
| 11 | F3, F5, F6, F9, F16, F17, F18 + registration/reset/verify/staff/doctor/clinic routes | 4b | H-layer + replay/concurrency green |
| 12 | Apply revokes R9–R12 | 4b | route tests green; no direct security-table writes remain |
| 13 | Worker role + R13 (Stage 6) | 4c/6 | outbox worker sends with a bounded role |
| 14 | Full regression + evidence record (§12) | — | 0 failures; G2 re-assessed |

Steps 2–9 are one migration for 4a (a partial privilege set is worse than none), reviewed as
three logical units. Step 11 is a separate migration so 4b cannot be merged accidentally.

**Do not** in 4a: add a policy, enable FORCE, change `is_active_clinic_admin` ownership, remove
`CREATEROLE` from the runtime role, touch `test_rls_enforcement.py` fixtures, or land any revoke
outside §17.4.

---

## 12. Evidence still required before G2 can be `VERIFIED`

G2 is "RLS enforced for every application path". Stage 4 alone does not close it.

| # | Evidence | Produced by | Gate |
|---|---|---|---|
| E1 | Live catalog proof for F1–F15: owner = `clinicflow_definer`, `prosecdef = true`, `proconfig = {search_path=pg_catalog, public}`, `proacl` has no `PUBLIC` | `test_rls_migration.py` (O layer) | Stage 4 |
| E2 | Runtime-role proof that anonymous/unknown/forged calls return no data for every function | `test_stage4_functions.py` (R layer) | Stage 4 |
| E3 | Replay/concurrency proof: F7 in 4a; F5 and F6 in 4b (two connections, real transactions) | same | 4a / 4b |
| E4 | HTTP proof that no auth or platform handler uses a no-context session; non-admins get `403` before any data call | `test_api.py` / `test_security.py` (H layer) | Stage 4 |
| E5 | Proof that a clinic admin cannot reach platform data and a patient cannot reach staff data | H layer | Stage 4 |
| E6 | Proof that `clinicflow_app` no longer holds R1–R8/R14 and that every legitimate route still passes | catalog + full suite | 4a |
| E6b | B1 conditions proven: no member of `clinicflow_definer`, `NOLOGIN`, owns no tables, `PUBLIC` revoked on every function | catalog assertions (§7.1a) | 4a |
| E6c | B5 per-revoke sign-off record: for each R-row, the route test that proves the flow still works | §17.7 checklist + CI | 4a–4c |
| E7 | `FORCE ROW LEVEL SECURITY` on all 26 tenant tables, with the runtime role still isolated and the definer functions unchanged | Stage 5 migration + tests | **Stage 5 (mandatory for G2)** |
| E8 | Runtime role has no `CREATEROLE`/`CREATEDB`; startup validation rejects a `BYPASSRLS` or owner connection | Stage 5 | **Stage 5 (mandatory for G2)** |
| E9 | Full E2E HTTP isolation suite (`test_rls_enforcement.py`) with real login, real cookies, cross-tenant attempts | Stage 6 | **Stage 6 (mandatory for G2)** |
| E10 | The three known `test_security.py` seed failures fixed or explicitly re-scoped | Stage 6 | Stage 6 |
| E11 | A recorded command/output transcript (not a summary) for every suite above, run sequentially on the disposable instance | evidence doc | G2 |

**G2 cannot move from `PARTIAL` to `VERIFIED` on Stage 4 alone.** The minimum chain is
**Stage 4 (E1–E6) → Stage 5 (E7–E8) → Stage 6 (E9–E10) → E11**.

---

## 13. Files changed by this review

| File | Change |
|---|---|
| `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md` | **new** — this document (revised after the B1–B5 decision record; §7.1a, §16–§18 added) |
| `docs/roadmap/CLINICFLOW_STATUS.md` | documentation-only: Stage 4 record, artifact, next action |

No other file was created, edited, or deleted. No migration was run. No role, grant, policy, or
schema was changed. No test was modified. Nothing was committed, pushed, or deployed.

## 14. Commands executed for this review

Read-only inspection:

```text
Get-ChildItem backend/alembic/versions
Get-ChildItem backend/tests
Get-ChildItem docs/security
Test-Path .git                                  -> NO_GIT_REPO
Get-ChildItem backend/app -Recurse -Filter *.py | Select-String
    'db\.add\(|db\.delete\(|__table__\.update'
    'Clinic\(|User\(|PlatformAdmin\(|NotificationOutbox\(|AuditLog\(|AuthSession\(|AuthToken\('
    'setattr\(|enqueue_email\(|write_audit\('
Get-ChildItem backend/app/api/v1 -Filter *.py | Select-String '^@router\.(get|post|put|patch|delete)\("'
Select-String backend/app/schemas/clinic.py 'class ClinicUpdate' -Context 0,20
docker inspect clinicflow-rls-test --format ...  (POSTGRES_USER=clinicflow_test_admin)
docker exec clinicflow-rls-test psql -U clinicflow_test_admin -d clinicflow_rls_test -A -F "|" -c
    "SELECT version_num FROM alembic_version"
    "SELECT rolname, rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolcanlogin FROM pg_roles ..."
    "SELECT proname, owner, prosecdef, proconfig, proacl, args FROM pg_proc WHERE nspname='app'"
    "SELECT nspname, owner, nspacl FROM pg_namespace WHERE nspname IN ('public','app')"
    "SELECT relname, owner, relrowsecurity, relforcerowsecurity FROM pg_class ..."
    "SELECT table_name, privilege_type, grantee FROM information_schema.table_privileges ..."
    "SELECT tablename, policyname, roles, cmd, qual, with_check FROM pg_policies ..."
    "SELECT owner, schema, objtype, acl FROM pg_default_acl"
    "SELECT member, granted_role FROM pg_auth_members ..."
```

Every statement was a catalog/`SELECT` read. No `INSERT`, `UPDATE`, `DELETE`, `CREATE`, `ALTER`,
`DROP`, `GRANT`, `REVOKE`, `SET ROLE`, or `VACUUM` was executed. Port 5432 was never contacted.
No application test suite was run for this review (it is documentation-only), so no test result
is claimed here.

---

## 15. Decision status and exact next approval

**Recorded:** 2026-10-28. Full mapping in §16.

| Decision | Status |
|---|---|
| B1 definer role | Approved with conditions (§7.1a) |
| B2 Argon2id / hash egress | Approved with conditions, subject to review (§5.2 C1–C7) |
| B3 auth-email tokens | **Rejected as proposed**; replacement undecided (§18) |
| B4 user creation | Approved as three narrow functions (§6.6 D1–D6) |
| B5 privilege reduction | **Not approved as a blanket**; per-grant analysis in §17 |

### What may start now — Stage 4a

> **Authorised scope:** one migration adding `clinicflow_definer` (§7.1a assertions included)
> and the functions **F1, F2, F7, F8, F10, F11, F12, F13, F14, F15**; the route rewiring for
> login / refresh / logout / `/auth/me` / `/platform/*` / `/public/*`; the **safe-now** revokes
> in §17.4; and the R/O/H test layers in §9.
>
> `FORCE ROW LEVEL SECURITY` is **not** in 4a; §9's FORCE probe runs on a scratch copy only.

### What is still blocked

| Slice | Blocked by | Specific open item |
|---|---|---|
| 4b | B3 | Choose §18 option (O1/O2/O3) and confirm the retention window |
| 4b | B4 implementation | F3/F16/F17/F18 + the staff/doctor/clinic routes |
| 4c | B5 | Sign off each row of §17.5 individually |

### Exact next approval required

1. **Stage 4a** — **authorised and implemented** (record in §19). The authorisation covers only
   the scope in §15 above; the exclusions still hold.
2. **Choose a B3 option** from §18 (recommendation: **O1**, with **O2** as the follow-up) and
   state the maximum retention window for an unsent auth-email row.
3. **Sign off §17.5** row by row; no revoke outside §17.4 may be included in 4a.

G2 still remains `PARTIAL` until 4b/4c and the Stage 5/6 items land.

---

## 16. Decision record

Recorded verbatim intent from the approver, with the resulting design obligation.

| Area | Approver position | Resulting obligation in this design |
|---|---|---|
| **B1** — Dedicated definer role | Conditional approval. `NOLOGIN` may own narrowly scoped privileged functions, but `BYPASSRLS` is powerful. Restrict ownership, execution grants and role membership; test under `FORCE RLS`. | §7.1a becomes binding: exclusive ownership, `PUBLIC` revoked, `EXECUTE` only to `clinicflow_app`, **zero members**, `NOLOGIN`, owns no tables, FORCE probe mandatory. |
| **B2** — Argon2id verification | Prefer app-side verification with minimal hash egress, subject to review. Never return hashes in ordinary API responses. Return only the minimum credential material for one account lookup; address enumeration and timing. | F1's return type is frozen at four fields; C1–C7 (§5.2) are acceptance criteria; the review is a checklist against code. |
| **B3** — Auth email tokens | Reject storing raw tokens in `dedupe_key`. Email must still work securely. Decide whether the body needs a short-lived plaintext token or a safer outbox design is required. | `dedupe_key` becomes `{kind}:{sha256(purpose:user_id:token)}`; the body/outbox question is §18 and remains open. No implementation of F9 until decided. |
| **B4** — Missing `users` INSERT | Require a narrowly scoped, authorised creation path. No unrestricted insert; no caller-assigned privileged attributes. | Three functions (F3/F16/F17), no privileged parameters, `is_active`/`is_verified` literals, D1–D6 (§6.6). |
| **B5** — Runtime privileges | Do not approve an unqualified reduction. Determine what can be removed safely and what needs a replacement function first. | §17 classifies every relevant grant and lists the endpoints that must move first; each revoke is a separate sign-off. |

**Consequence for the verdict:** the review moves from *BLOCKED* to *PARTIALLY APPROVED*. The
pre-login **login/refresh/logout** path and the **platform-admin** path are unblocked. The
**registration**, **reset/verify email**, **staff/doctor creation** and **full privilege
reduction** paths are not.

---

## 17. B5 — per-endpoint privilege removal analysis

### 17.1 Method

Every `db.add`, `db.delete`, `__table__.update`, `setattr(...)`, `enqueue_email`, `write_audit`
and model instantiation under `backend/app` was enumerated, then classified by caller:

| Caller | Role | RLS context | In scope for request-path grants? |
|---|---|---|---|
| `backend/app/api/**`, `backend/app/services/**` | runtime | yes / partial | **yes** |
| `backend/app/worker.py` → `services.notifications.process_outbox` | runtime (`SessionLocal`), **no context** | **no** | yes, but it is a worker, not a request |
| `backend/app/cli.py` | admin/migration | none | **no** — CLI is not granted through `clinicflow_app` |
| Alembic migrations | migration | forced later | no |

### 17.2 Request-path write inventory (relevant security tables)

| Table | Privilege | Request-path writer(s) | Notes |
|---|---|---|---|
| `users` | SELECT | `get_current_user`, `accesses_for_user`, login lookup | self-policy; F1 replaces the pre-login lookup |
| `users` | INSERT | `/auth/register`, `/clinic/staff`, `/catalog/doctors` | three call sites, one privilege |
| `users` | UPDATE | `services/auth.py` only (`last_login_at`, `password_hash`, `is_verified`) | **no profile-edit endpoint exists** |
| `users` | DELETE | none | — |
| `clinics` | SELECT | tenant reads, `/public/*` | F10 replaces the public read |
| `clinics` | INSERT | none | CLI only |
| `clinics` | UPDATE | `PATCH /clinic` (`clinic.py:143-144`) | **already broken**: `clinics` has no UPDATE policy |
| `clinics` | DELETE | none | — |
| `platform_admins` | SELECT | `get_platform_admin` | F11 replaces it |
| `platform_admins` | INSERT/UPDATE/DELETE | none | CLI only |
| `auth_sessions` | SELECT/INSERT/UPDATE | `create_session`, `rotate_session`, `revoke_session` | self-policy bounds it to the claimed identity |
| `auth_sessions` | DELETE | none | — |
| `auth_tokens` | SELECT/INSERT/UPDATE | `create_auth_token`, `request_password_reset`, `reset_password`, `verify_email` | self-policy |
| `auth_tokens` | DELETE | none | — |
| `notification_outbox` | SELECT/UPDATE | **worker only** | worker has no context → see 17.3 |
| `notification_outbox` | INSERT | clinic mail (`notifications.py:122,153,181,217`) + auth mail | auth mail needs F9 |
| `notification_outbox` | DELETE | none | — |
| `notifications` | INSERT | `notify_user` (booking, billing, queue, platform status) | RLS-bounded by clinic or self |
| `notifications` | UPDATE/DELETE | none | no "mark read" endpoint exists |
| `audit_logs` | INSERT | `write_audit` everywhere | legitimate |
| `audit_logs` | UPDATE/DELETE | none | — |
| `audit_logs` | SELECT | no request-path reader found | CLI/reports only |

### 17.3 New findings from this inventory

1. **`PATCH /clinic` cannot work under RLS.** `clinics` has a SELECT policy only. The route
   loads the clinic (allowed), then issues an UPDATE that RLS filters to zero rows. SQLAlchemy
   has no version column here, so the request appears to succeed while changing nothing.
   Either F18 is implemented, or the endpoint is documented as non-functional. This is a
   functional bug, not only a privilege question.
2. **`POST /catalog/doctors` creates a pre-verified user** (`is_verified=True`). Under B4 this
   must become an explicit, reviewed flag or default to `false`.
3. **The worker runs as the runtime role with no RLS context.** `process_outbox` selects
   `notification_outbox` under `outbox_isolation`, which requires
   `app.current_clinic_id() IS NOT NULL`. With no context it sees **zero rows**, so the worker
   silently sends nothing. `schedule_reminders` is similarly clinic-scoped. This is a Stage 6
   blocker (worker role or a dedicated claim function) and is *not* fixed by Stage 4a.
4. **`notification_outbox.body` is retained after send.** `process_outbox` sets `status` and
   `sent_at` but does not clear `body`, so an auth token in the body would persist indefinitely
   — which is exactly why B3 must be decided before F9.
5. **No legitimate request path writes `platform_admins`, `users` DELETE, `clinics`
   INSERT/DELETE, `auth_*` DELETE, `notifications` UPDATE/DELETE, `audit_logs`
   UPDATE/DELETE.** These are pure attack surface.

### 17.4 Safe-now revokes (no replacement function required)

These can land in Stage 4a. Each must be accompanied by the full suite still passing.

| # | Revoke from `clinicflow_app` | Why it is safe | Residual risk if kept |
|---|---|---|---|
| R1 | `DELETE ON users` | no request path deletes a user; account deletion is not implemented | destructive insider action |
| R2 | `INSERT, DELETE ON clinics` | clinic creation is CLI-only | fabricated clinics; destructive action |
| R3 | `INSERT, UPDATE, DELETE ON platform_admins` | no request path writes it; policy already blocks writes | grant-level self-grant if a policy is ever loosened |
| R4 | `DELETE ON auth_sessions` | revocation is `UPDATE revoked_at` | session destruction / DoS |
| R5 | `DELETE ON auth_tokens` | tokens are marked `used_at` | token destruction / audit loss |
| R6 | `DELETE ON notification_outbox` | no request or worker path deletes | mail loss |
| R7 | `UPDATE, DELETE ON notifications` | no mark-read or delete endpoint | notification tampering |
| R8 | `UPDATE, DELETE ON audit_logs` | audit is append-only by design | **audit tampering** (highest value) |

`R1`–`R8` are 13 privileges on 8 tables. None of them is needed by any current route.

> **Caveat for `R2`:** `INSERT clinics` is only used by `cli.py`, which connects as the admin
> role, so revoking it from `clinicflow_app` cannot break seeding. Verify the CLI DSN before
> landing.

### 17.5 Revokes that need a replacement function first

| # | Revoke | Replacement | Blocking slice | Behaviour after replacement |
|---|---|---|---|---|
| R9 | `INSERT ON users` | F3 (register), F16 (staff), F17 (doctor) | 4b | creation only through three narrow functions |
| R10 | `UPDATE ON users` | F2 (`last_login_at`), F5 (`password_hash`), F6 (`is_verified`) | 4b | **no** direct user-row writes remain; `allow_user_security_updates` can be deleted |
| R11 | `UPDATE ON clinics` | **F18** `app.clinic_update_profile(...)` | 4b | clinic admins edit only the eight profile columns; `status` is platform-only via F15 |
| R12 | `INSERT ON notification_outbox` | F9 (auth mail) **and** F19 (clinic mail) | 4b + Stage 6 | the app role can no longer compose arbitrary outbox rows |
| R13 | `SELECT, UPDATE ON notification_outbox` | worker role / claim function | Stage 6 | request role sees no outbox rows at all |
| R14 | `SELECT ON platform_admins` | F11 | 4a | the app role cannot enumerate admin identities |

**F18 specification** (new, required by R11):

```text
app.clinic_update_profile(
    p_name text, p_timezone text, p_currency text,
    p_phone text, p_email text, p_address text, p_about text, p_brand_color text
) RETURNS TABLE (id uuid, name text, slug text, timezone text, currency text,
                 status text, phone text, email text, address text, about text, brand_color text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public
```

* Asserts `app.is_active_clinic_admin(app.current_clinic_id())`, else `42501`.
* Updates `clinics WHERE id = app.current_clinic_id()`.
* **No `status`, `slug`, `created_at`, or `id` parameter** — so a clinic admin cannot un-suspend
  their own clinic or change their public URL.
* `NULL` means "leave unchanged" (matches `exclude_unset=True`); the body uses `coalesce`.
* Writes exactly one `audit_logs` row (`clinic.updated`, actor = GUC user).
* This function also **fixes** the currently broken `PATCH /clinic` (finding 17.3.1) rather than
  merely removing its grant.

**F19 (deferred, for R12/R13):** a clinic-scoped enqueue function is only worth adding once the
worker has a role. Until then, keep `INSERT notification_outbox` on the app role and accept that
the outbox is the remaining broad write path. That is a documented, bounded exception — **not a
claim of least privilege**.

### 17.6 Grants that should stay

| Grant | Reason |
|---|---|
| `SELECT/UPDATE ON auth_sessions` | self-policy bounds every row to `current_user_id`; F7/F8 make the transitions atomic but the app still inserts the registration session |
| `SELECT/UPDATE ON auth_tokens` | same; F5/F6 replace the check-then-write race, but `create_auth_token` still needs self-scoped writes |
| `SELECT ON users` | `/auth/me`, membership display; self-policy |
| `SELECT ON clinics` | tenant and public reads; F10 only replaces the no-context case |
| `INSERT ON notifications` | `notify_user` for legitimate clinic events; bounded by policy |
| `INSERT ON audit_logs` | append-only audit; bounded by policy |
| `SELECT/UPDATE ON notification_outbox` | worker, until Stage 6 |

### 17.7 Sign-off checklist for B5

For each of R1–R14, the reviewer records: **approve / defer / reject**, the slice (4a/4b/6), and
the route test that proves the legitimate flow still works. R1–R8 are proposed for 4a; R9–R11
for 4b; R12–R13 for 4b + Stage 6; R14 for 4a (it depends on F11, which is in 4a).

---

## 18. B3 — auth-email secret handling (open decision)

### 18.1 Constraints

1. `dedupe_key` must not contain a raw token (decided).
2. The worker must be able to send the link, so it needs the raw token **at send time**.
3. `auth_tokens` stores only `sha256(token)`; the raw value cannot be recovered from it.
4. `notification_outbox` currently retains `body` after send (finding 17.3.4).
5. No key-management service exists in this repository today.

### 18.2 Options

| Option | Mechanism | Secret at rest | Pros | Cons |
|---|---|---|---|---|
| **O1 — hash key + body scrub** | `dedupe_key = "{kind}:{sha256(purpose:user_id:token)}"`; raw token only in `body`; worker sets `body = ''` in the same transaction as `status='sent'`; a sweep deletes unsent auth rows after the retention window | plaintext in `body` for ≤ retention window | no schema change; small change to `enqueue_email` + `process_outbox`; removes the indefinite tail | plaintext at rest for the TTL; a DB read during the window still yields the token |
| **O2 — encrypted payload** | add `notification_outbox.payload_cipher bytea`; app seals `{token}` with AES-GCM under an env key; worker decrypts, renders, overwrites the column with `NULL` on send | ciphertext only | no plaintext at rest; survives a DB-only compromise | schema migration + key management + rotation; more moving parts |
| **O3 — synchronous auth mail** | auth e-mail is sent inline, no outbox row | none | removes the secret at rest entirely | couples login/reset latency and availability to SMTP; loses retry/backoff; divergent from every other mail path |
| **O4 — one-time secret table** | `auth_email_secrets(token_id, ciphertext, expires_at)`; worker joins and deletes | ciphertext | clean separation and TTL | new table + key management; essentially O2 with more surface |

### 18.3 Recommendation

**O1 for Stage 4b, O2 as the immediate follow-up if the reviewer requires no plaintext secret at
rest.** Rationale:

* It removes the two things the decision explicitly rejected: the token in `dedupe_key`, and an
  indefinitely retained secret.
* It needs no schema change, so 4b is not gated on a key-management project.
* The residual window is the same 30 minutes the token is valid for anyway; after that the
  token is useless even if recovered.
* O3 is rejected because it degrades availability of the authentication path for a marginal
  gain; O4 duplicates O2.

### 18.4 Acceptance criteria for whichever option is chosen

| # | Criterion |
|---|---|
| E1 | `SELECT dedupe_key FROM notification_outbox` never matches the raw token for any row |
| E2 | After `process_outbox` marks a row sent, the raw token is absent from the row (O1) or the row is ciphertext-free/deleted (O2) |
| E3 | An unsent auth row older than the retention window is deleted or hard-failed by a sweep |
| E4 | The token never appears in `audit_logs`, `notifications`, application logs, or error bodies |
| E5 | A failed send increments `attempts` without extending the token's `expires_at` in `auth_tokens` |
| E6 | The worker test proves the row is scrubbed **in the same transaction** as `sent_at` |
| E7 | A DB dump taken after the retention window contains no usable reset/verification token |

### 18.5 Decision needed

> Choose **O1 / O2 / O3** and state the maximum retention for an unsent auth-email row
> (proposed: **45 minutes**, i.e. the 30-minute token TTL plus one delivery window).

Until this is answered, F9 and the `/auth/register`, `/auth/forgot-password` and
`/auth/resend-verification` routes stay in slice 4b.


---

## 19. Stage 4a implementation and verification record

**Recorded:** 2026-10-28. This section records what was actually built for the authorised
Stage 4a slice and what the evidence proves. It does **not** promote G2; G2 remains `PARTIAL`.

### 19.1 Head and scope

| Item | Value |
|---|---|
| Previous head (Stage 2/3) | `b4e7c2a91d38` |
| New head | `d9c2e4b17f60` (`stage4a_privileged_functions`) |
| Migration file | `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py` |
| Role | `clinicflow_definer` |
| Functions | F1, F2, F7, F8, F10, F10b, F10c, F11, F12, F13, F14, F15 |
| Revokes | R1�R8 only |
| Not built | F3, F5, F6, F9, F16, F17, F18; `FORCE RLS`; worker role; outbox schema changes |

### 19.2 Function signatures (as deployed)

All twelve functions are `SECURITY DEFINER`, owned by `clinicflow_definer`, and pin
`search_path = pg_catalog, public`.

| Function | Signature |
|---|---|
| F1 | `app.auth_credential_for_login(p_email text) RETURNS TABLE(user_id uuid, password_hash text, is_active boolean, is_verified boolean)` |
| F2 | `app.auth_record_login(p_user_id uuid) RETURNS void` |
| F7 | `app.auth_rotate_session(p_token_hash text, p_new_token_hash text, p_new_expires_at timestamptz, p_user_agent text, p_ip text) RETURNS TABLE(user_id uuid, status text)` |
| F8 | `app.auth_revoke_session(p_token_hash text) RETURNS boolean` |
| F10 | `app.public_active_clinic_by_slug(p_slug text) RETURNS TABLE(id uuid, name text, slug text, timezone text, currency text, status text)` |
| F10b | `app.public_clinic_profile(p_slug text) RETURNS TABLE(id uuid, name text, slug text, timezone text, currency text, phone text, email text, address text, about text, brand_color text)` |
| F10c | `app.public_clinic_directory() RETURNS TABLE(id uuid, name text, slug text, timezone text, currency text, phone text, address text, about text, brand_color text, doctors_count bigint, services_count bigint)` |
| F11 | `app.is_platform_admin() RETURNS boolean` |
| F12 | `app.assert_platform_admin() RETURNS void` |
| F13 | `app.platform_clinic_overview(p_since timestamptz) RETURNS TABLE(id uuid, name text, slug text, status text, timezone text, currency text, created_at timestamptz, doctors_count bigint, patients_count bigint, appointments_30d bigint, last_appointment_at timestamptz)` |
| F14 | `app.platform_stats(p_since timestamptz) RETURNS TABLE(clinics_total bigint, clinics_active bigint, clinics_suspended bigint, doctors_total bigint, patients_total bigint, appointments_30d bigint, collections_30d_minor bigint)` |
| F15 | `app.platform_set_clinic_status(p_clinic_id uuid, p_status text, p_reason text) RETURNS TABLE(id uuid, name text, slug text, status text, timezone text, currency text, created_at timestamptz, doctors_count bigint, patients_count bigint, appointments_30d bigint, last_appointment_at timestamptz)` |

### 19.3 Deviations requiring sign-off

1. **F10b/F10c added in-review.** F10 was approved as a six-column active-clinic lookup, but
   `/public/*` also needs phone/email/address/about/brand_color and the directory counts. Rather
   than widen F10, two read-only functions were added. They are owned, revoked, granted and
   `search_path`-pinned exactly like the approved functions.
2. **Extra definer column grants** (all read-only unless noted):
   * `clinics.phone, email, address, about, brand_color` (F10b/F10c);
   * `doctors.is_active`, `services.is_active` (F10c counts);
   * `platform_admins.user_id` (F11�F15 identity check).
   Table-level `INSERT, UPDATE` remains only on `auth_sessions`/`auth_tokens` for F7/F8; every
   other definer privilege is column-scoped and there is no `DELETE`.
3. **R14 deferred.** `audit_isolation` evaluates `EXISTS (SELECT 1 FROM platform_admins ...)`
   with the caller's privileges. Revoking `SELECT ON platform_admins` from `clinicflow_app`
   produced `ERROR: permission denied for table platform_admins` on every `audit_logs` access.
   The revoke was therefore **not** applied; R14 stays open pending a reviewed policy
   decoupling (for example a `app.is_platform_admin()` predicate inside `audit_isolation`).

Implementation note: after F10b resolves an *active* clinic from the slug, the public handler
sets `app.current_clinic_id` for the rest of that anonymous request. This is what lets the
existing tenant policies serve public branches/services/doctors; the id comes from the function,
never from the client. A suspended or unknown slug returns no row and therefore no context.

### 19.4 Catalog evidence (disposable DB, `127.0.0.1:55432`, user `clinicflow_test_admin`)

```text
-- role
rolname=clinicflow_definer | rolcanlogin=f | rolsuper=f | rolbypassrls=t
rolcreaterole=f | rolcreatedb=f | rolinherit=f

-- membership in either direction
SELECT count(*) FROM pg_auth_members
 WHERE roleid='clinicflow_definer'::regrole OR member='clinicflow_definer'::regrole;
0

-- owned tables
SELECT count(*) FROM pg_class
 WHERE relowner='clinicflow_definer'::regrole AND relkind IN ('r','p','v','m','f');
0

-- all 12 functions
owner=clinicflow_definer, prosecdef=t, proconfig={"search_path=pg_catalog, public"}

-- EXECUTE grantees (per function): clinicflow_app + clinicflow_definer (owner); PUBLIC = none
```

Schema ACLs: `public` = `USAGE`; `app` = `USAGE, CREATE`; nothing else.

`clinicflow_app` table grants after R1�R8 (column list is the full grant set):

```text
users                 INSERT,SELECT,UPDATE        (DELETE revoked)
clinics               SELECT,UPDATE               (INSERT,DELETE revoked)
platform_admins       SELECT                      (INSERT,UPDATE,DELETE revoked)
auth_sessions         INSERT,SELECT,UPDATE        (DELETE revoked)
auth_tokens           INSERT,SELECT,UPDATE        (DELETE revoked)
notification_outbox   INSERT,SELECT,UPDATE        (DELETE revoked)
notifications         INSERT,SELECT               (UPDATE,DELETE revoked)
audit_logs            INSERT,SELECT               (UPDATE,DELETE revoked)
```

R14 deliberately leaves `platform_admins = SELECT` in place.

### 19.5 Runtime probes

* `clinicflow_rls_runtime` (member of `clinicflow_app`) cannot `SET ROLE clinicflow_definer`
  (`permission denied to set role`).
* A fresh `NOLOGIN` role with only schema `USAGE` is denied `app.is_platform_admin()`
  (`permission denied for function is_platform_admin`).
* F10b/F10c/F10 return data with **no** session context; F11 returns `false`; F11/F12 return
  `true` only for a platform-admin GUC.
* `FORCE ROW LEVEL SECURITY` was enabled **only** on the scratch database
  `clinicflow_rls_force_probe`; the same function calls still work, while direct `patients`
  reads fail closed without context and stay scoped with context. The probe database is
  dropped at the end of the test.

### 19.6 IMPLEMENTED vs VERIFIED

| Requirement | Status | Evidence |
|---|---|---|
| One migration; new head `d9c2e4b17f60` | IMPLEMENTED + VERIFIED | `alembic upgrade head`, `downgrade b4e7c2a91d38`, re-`upgrade head` on the disposable DB |
| `clinicflow_definer` under B1 conditions | IMPLEMENTED + VERIFIED | role attributes, zero members, zero tables, schema ACLs, `PUBLIC` revoke, explicit grants |
| F1/F2/F7/F8 auth functions and rewiring | IMPLEMENTED + VERIFIED | function tests + `test_stage4_http.py` login/refresh/logout/me under runtime role |
| F10/F10b/F10c public functions and rewiring | IMPLEMENTED + VERIFIED | function tests + anonymous directory/profile/availability HTTP |
| F11�F15 platform functions and rewiring | IMPLEMENTED + VERIFIED | function tests + platform HTTP reads/status for admin, 403 for non-admin |
| R1�R8 | IMPLEMENTED + VERIFIED | catalog grants + direct-SQL denial matrix |
| R14 | DEFERRED (not implemented) | `audit_isolation` dependency proven; documented above |
| R/O/H test layers | IMPLEMENTED + VERIFIED | `test_stage4_functions.py` (32), `test_stage4_http.py` (9), `TestStage4aDefinerContract` |
| Stage 2/3 regressions preserved | VERIFIED | 82 passed, 1 xfailed; combined run 123 passed, 1 xfailed |
| `FORCE RLS` probe | VERIFIED (scratch DB only) | lifecycle/probe test; main DB untouched |
| G2 gate | stays `PARTIAL` | 4b/4c and Stage 5/6 remain |

### 19.7 Known gaps / deferred cases

1. **Anonymous public booking.** `create_booking` writes `idempotency_keys` with scope
   `booking:<clinic_id>`, but the Stage 3 `idempotency_scope` policy accepts only
   `user:`/`clinic:`/`global`. Anonymous booking therefore raises an RLS error. This predates
   Stage 4a (the route previously used the same context-free session) and was not changed;
   fixing it needs a policy change or a new privileged function, both outside 4a. The 4a HTTP
   suite verifies directory/profile/availability instead.
2. **R14** needs a policy decoupling before `SELECT ON platform_admins` can be revoked.
3. **R9�R13** remain unrevoked (4b/4c, per-grant sign-off).
4. **4b/4c** remain blocked on B3 and on the �17.5 sign-off.
5. **Runtime role attributes.** The disposable harness role `clinicflow_rls_runtime` still has
   `CREATEROLE`/`CREATEDB`; de-privileging is Stage 5 and was not touched here.
6. `tests/test_rls_enforcement.py` and the three `test_security.py` seed assumptions remain
   Stage 6 items.

### 19.8 Reproduced commands

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://clinicflow_test_admin:test@127.0.0.1:55432/clinicflow_rls_test'
$env:TEST_RUNTIME_DATABASE_URL='postgresql+psycopg://clinicflow_rls_runtime:test@127.0.0.1:55432/clinicflow_rls_test'
$env:RLS_ENABLED='true'

python -m pytest -o addopts= tests/test_stage4_functions.py -q           # 32 passed
python -m pytest -o addopts= tests/test_stage4_http.py -q                # 9 passed
python -m pytest -o addopts= tests/test_startup.py tests/test_rls_migration.py `
  tests/test_authorization_escalation.py tests/test_request_context.py -q # 82 passed, 1 xfailed
python -m pytest -o addopts= tests/test_stage4_functions.py tests/test_stage4_http.py `
  tests/test_startup.py tests/test_rls_migration.py `
  tests/test_authorization_escalation.py tests/test_request_context.py -q # 123 passed, 1 xfailed
```

`ruff check` passes on every changed application, test and migration file.
