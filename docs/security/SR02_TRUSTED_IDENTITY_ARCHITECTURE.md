# SR-02 — Trusted Identity and Tenant Context Architecture

**Status:** Investigation and design only. **PROPOSED — NOT IMPLEMENTED.**
**Date:** 2026-10-31
**Alembic head at inspection:** `d9c2e4b17f60`
**Gate:** G2 remains **`PARTIAL`**.
**Review record for:** the unresolved direct-SQL identity/tenant-context forgery
(`SR-02`). Related prior records: `STAGE4B_READINESS_REVIEW.md` §5,
`STAGE4_SECURITY_REMEDIATION_DESIGN.md` §4.2, `RLS_HARDENING_DESIGN.md` §5,
`STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md` §§3–7.

---

## 0. Scope, method and constraints

This document answers one question:

> Can the database tell an application-established identity from an attacker-established one,
> and if not, what architecture would let it?

It is **investigation and design only**. No application file, migration, RLS policy, role,
membership, grant, ownership or `SECURITY DEFINER` function was changed. No test that drops or
recreates a database was run. No production or shared database was touched.

Evidence was collected from:

1. the migration source and the application source (read-only);
2. the disposable PostgreSQL container `clinicflow-rls-test` at `127.0.0.1:55432`
   (read-only catalog queries and `BEGIN READ ONLY ... ROLLBACK` probes as
   `clinicflow_rls_runtime`);
3. the existing security review documents listed above.

The probes used `set_config(..., true)` (transaction-local) and always ended in `ROLLBACK`.
A final state check after the probes showed the head still `d9c2e4b17f60`, 30 policies, and
both `app.current_*` GUCs unset. The Docker daemon became unavailable after the final
rolled-back probe; the captured outputs below are the exact results.

**Nothing in this document is authorised for implementation.** Every proposed object, role,
grant or policy change is a separate approval gate.

---

## 1. Executive summary

The application authenticates users correctly **at the HTTP boundary**, but the database does
not authenticate them at all. It derives identity and tenant scope from two ordinary custom
PostgreSQL settings:

```text
app.current_user_id
app.current_clinic_id
```

Any role that can execute SQL can set those settings. `clinicflow_rls_runtime` can execute SQL.
Therefore `clinicflow_rls_runtime` is effectively every user, every clinic, and — after setting
one UUID — a platform administrator.

`SECURITY DEFINER` does not help. `app.is_platform_admin()` is correctly `SECURITY DEFINER`, but
it reads `app.current_user_id()`; the definer privilege only lets it read `platform_admins`
past RLS, not decide whether the caller is who the caller claims to be. The same is true of
`app.assert_platform_admin()`, the platform functions, and every tenant policy.

The consequence is not limited to read exposure:

| Impact | Mechanism | Evidence |
|---|---|---|
| Read any clinic's patients, appointments, invoices, doctors, services, etc. | Set only `app.current_clinic_id`; no user context is required for clinic-scoped tables | **EXECUTED** (24 Sunrise patients / 160 appointments / 160 invoices with no user id) |
| Read a specific user's profile, sessions, tokens, notifications, idempotency rows | Set `app.current_user_id` to that user | **EXECUTED** for self-scoped reads; policy text for the rest |
| Become a platform administrator | Set `app.current_user_id` to a known platform-admin UUID | **EXECUTED** (`is_platform_admin() = true`, `assert_platform_admin()` passes, F13/F14 return data) |
| Take over an account | Forge the victim's user id, then either (a) insert an `auth_sessions` row with a chosen refresh-token hash and call `/auth/refresh`, or (b) set `app.allow_user_security_update='on'` and update `password_hash` | **CODE-READ** (write paths not executed in this review) |
| Become a clinic administrator | Forge a clinic admin's user id + the clinic id, then insert/update a membership for the attacker's own user; the admin branch of `membership_insert` does not constrain `user_id` | **CODE-READ** (write path not executed) |
| Confirm/enumerate a platform admin UUID | `platform_admin_read_self` plus the R14 `SELECT` grant | **EXECUTED** (1 admin row visible under a forged identity) |
| Insert audit rows into an arbitrary clinic | Forge a clinic id (or an admin + arbitrary clinic id in the `WITH CHECK` branch) | **CODE-READ** |
| Bypass the Stage 2 self-escalation guard | `app.allow_user_security_update` is another caller-settable GUC | **EXECUTED** (flag settable); trigger body read |

The app path is not the problem. `get_token_identity()` uses only the verified JWT `sub`
(`api/deps.py:26-45`), `resolve_clinic()` validates an active membership before setting the
clinic (`tenancy.py:128-160`), and the request session is transaction-local
(`db/session.py:58-79,134-158`). **No HTTP request parameter was found that reaches
`set_config`.** The problem is that the database's authority does not depend on the app path.

**Recommendation:** replace the database's trust in GUCs with a **DB-verified request context**
(a protected context row written by narrowly scoped `SECURITY DEFINER` functions after the
database validates a session proof and a membership), and split the single runtime credential
into function-class credentials (`auth`, `runtime`, `platform`, `worker`). The context store
closes GUC forgery; the credential split closes the platform and password-hash blast radius.
The migration is incremental, preserves the existing 30 policy texts, and is compatible with
the existing FastAPI/SQLAlchemy request-session design.

Do **not** describe `app.is_platform_admin()` / `app.assert_platform_admin()` as an
authorization boundary until this work lands. They are policy helpers that trust a caller-set
value.

---

## 2. Current state at inspection

### 2.1 Database and roles

| Item | Value |
|---|---|
| Container | `clinicflow-rls-test` (`postgres:16`), `127.0.0.1:55432 -> 5432/tcp` |
| Database | `clinicflow_rls_test` |
| Alembic head | `d9c2e4b17f60` |
| RLS-enabled tables | 26 |
| RLS-forced tables | 0 |
| Policies | 30 |
| Migration/admin role | `clinicflow_test_admin` (SUPERUSER) |
| Privilege role | `clinicflow_app` (NOLOGIN, NOSUPERUSER, NOBYPASSRLS, NOCREATEROLE, NOCREATEDB, INHERIT) |
| Runtime login | `clinicflow_rls_runtime` (LOGIN, NOSUPERUSER, NOBYPASSRLS, **CREATEROLE**, **CREATEDB**, NOINHERIT) |
| Definer | `clinicflow_definer` (NOLOGIN, NOSUPERUSER, **BYPASSRLS**, NOCREATEROLE, NOCREATEDB, NOINHERIT, member of nothing) |
| Runtime membership | member of `clinicflow_app` with `inherit_option = true`, `admin_option = false` |
| Runtime schema CREATE | `public`: false; `app`: false |

Two role facts are contrary to the stated least-privilege principle:
`clinicflow_rls_runtime` has `CREATEROLE` and `CREATEDB`, and its role-level `INHERIT` is
false even though the membership-level `inherit_option` is true. Neither is needed for normal
traffic. `CREATEROLE` is not a path to `clinicflow_definer` (no `ADMIN OPTION`), but it
unnecessarily widens the blast radius.

### 2.2 App and data

| Item | Value |
|---|---|
| Platform admin user | `008c5a9b-10fe-4cc7-bcfe-803c1aadd09a` (`platform@clinicflow.dev`) |
| Sunrise clinic / owner | `4dc00340-b5b0-487a-ad6e-1afca4f66371` / `05b10287-5df2-4c31-84b4-1a8971ebf5b7` |
| Lakeside clinic / owner | `7b845d64-0476-4d9e-95c8-02f557fad955` / `c8126f81-15b2-47e6-8602-46e5460866e3` |
| Sunrise rows | 24 patients, 160 appointments, 160 invoices, 2 doctors |
| Lakeside rows | 7 patients, 59 appointments, 59 invoices, 2 doctors |
| `platform_admins` | 1 row |
| `audit_logs` | 39 rows (4 `actor_user_id =` platform admin) |

The UUIDs are not secrets in this model. They appear in URLs, staff lists, audit rows and seed
data. A forgery attack only needs one known victim UUID.

### 2.3 Function ownership and execution

Fifteen `app.*` functions are executable by the runtime role. The important ones:

| Function | Owner | Security | Reads | Gate |
|---|---|---|---|---|
| `app.current_user_id()` | `clinicflow_test_admin` | INVOKER | `current_setting('app.current_user_id')` | none |
| `app.current_clinic_id()` | `clinicflow_test_admin` | INVOKER | `current_setting('app.current_clinic_id')` | none |
| `app.is_active_clinic_admin(uuid)` | `clinicflow_test_admin` | DEFINER | `app.current_user_id()` + `clinic_memberships` | none |
| `app.is_platform_admin()` | `clinicflow_definer` | DEFINER | `app.current_user_id()` + `platform_admins` | none |
| `app.assert_platform_admin()` | `clinicflow_definer` | DEFINER | `app.is_platform_admin()` | none (raises `42501` if false) |
| `app.platform_clinic_overview(timestamptz)` | `clinicflow_definer` | DEFINER | `app.is_platform_admin()` | `42501`/empty |
| `app.platform_stats(timestamptz)` | `clinicflow_definer` | DEFINER | `app.is_platform_admin()` | `42501`/empty |
| `app.platform_set_clinic_status(...)` | `clinicflow_definer` | DEFINER | `app.is_platform_admin()` | `42501`/silent |
| `app.auth_credential_for_login(text)` | `clinicflow_definer` | DEFINER | `users` by email | **none; returns `password_hash`** |
| `app.auth_record_login(uuid)` | `clinicflow_definer` | DEFINER | `users` by id | none |
| `app.auth_rotate_session(...)` | `clinicflow_definer` | DEFINER | `auth_sessions` by hash | proof = token hash |
| `app.auth_revoke_session(text)` | `clinicflow_definer` | DEFINER | `auth_sessions` by hash | proof = token hash |
| `app.public_*` (three functions) | `clinicflow_definer` | DEFINER | public clinic projections | slug only |

`current_user_id()` and `current_clinic_id()` are owned by the migration superuser and are
`SECURITY INVOKER`; `is_active_clinic_admin()` is a definer function owned by the migration
superuser rather than `clinicflow_definer`. Ownership should be normalised before relying on
any of them.

**Additional finding (SR-02-F1):** `app.auth_credential_for_login(text)` is executable by
`clinicflow_rls_runtime` and returns `(user_id, password_hash, is_active, is_verified)` for any
email. A direct SQL caller therefore has an offline password-cracking oracle for every account,
including the platform administrator. This is not a GUC-forgery bug, but it is the same
root cause: one runtime credential holds `EXECUTE` across auth, tenant and platform function
classes. It must be fixed by credential separation (or by not returning the hash), not merely
by hiding the route.

---

## 3. Exact vulnerability

### 3.1 The trust inversion

The intended chain is:

```text
verified JWT  ->  application code  ->  app.current_user_id  ->  RLS policy  ->  data
```

The actual chain is:

```text
verified JWT  ->  application code  ->  app.current_user_id  ->  RLS policy  ->  data
                                 ^
any SQL caller  ----------------/
```

The database has no way to distinguish the two arrows into the GUC. PostgreSQL custom GUCs
(any name containing a dot) are ordinary session settings. `set_config(name, value, true)` and
`SET name = value` require no privilege on the setting. A role does not need to own a table, a
schema, or a function to set one.

### 3.2 The getters

`backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py:26-38`:

```sql
CREATE OR REPLACE FUNCTION app.current_user_id()
RETURNS UUID AS $$
    SELECT NULLIF(current_setting('app.current_user_id', true), '')::UUID;
$$ LANGUAGE SQL STABLE;

CREATE OR REPLACE FUNCTION app.current_clinic_id()
RETURNS UUID AS $$
    SELECT NULLIF(current_setting('app.current_clinic_id', true), '')::UUID;
$$ LANGUAGE SQL STABLE;
```

Both are `SECURITY INVOKER`, have no pinned `search_path`, and are executable by the runtime
role. They are pure decoders of a caller-controlled string. A malformed value raises `22P02`
rather than failing closed; that is an error/DoS surface, not a bypass, but the replacement
should validate and return `NULL` (or raise a controlled `42501`).

### 3.3 The policies

All 30 policies are in `public` and all are `TO clinicflow_app`; the runtime role inherits
`clinicflow_app`, so RLS applies to it (it is not the table owner). No policy independently
checks a session, a membership row, or a trusted principal. The predicate classes are:

| Class | Meaning | Count |
|---|---|---|
| **C** | `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL` | 17 |
| **U** | `user_id/id = app.current_user_id()` (self) | 6 |
| **U/C** | either self-user or current-clinic branch | 7 (memberships ×4, notifications, audit, idempotency) |
| **P** | `EXISTS (SELECT 1 FROM platform_admins ...)` in `audit_isolation` | part of audit |

#### Complete policy inventory

| Table | Policy | Command | Predicate class | Notes |
|---|---|---|---|---|
| `appointment_status_history` | `history_isolation` | ALL | C | clinic only |
| `appointments` | `appointment_isolation` | ALL | C | clinic only |
| `audit_logs` | `audit_isolation` | ALL | U/C + P | self-as-platform-admin branch; `WITH CHECK` second branch does not constrain `clinic_id` |
| `auth_sessions` | `session_isolation` | ALL | U | `WITH CHECK user_id = current_user_id()` |
| `auth_tokens` | `token_isolation` | ALL | U | `WITH CHECK user_id = current_user_id()` |
| `clinic_branches` | `branch_isolation` | ALL | C | clinic only |
| `clinic_counters` | `counter_isolation` | ALL | C | clinic only |
| `clinic_memberships` | `membership_select` | SELECT | U/C | self or current clinic |
| `clinic_memberships` | `membership_insert` | INSERT | U/C | patient self-enrolment **or** admin branch; admin branch does not constrain `user_id` |
| `clinic_memberships` | `membership_update` | UPDATE | C | requires `is_active_clinic_admin(current_clinic)` |
| `clinic_memberships` | `membership_delete` | DELETE | C | requires `is_active_clinic_admin(current_clinic)` |
| `clinic_settings` | `settings_isolation` | ALL | C | clinic only |
| `clinics` | `clinic_isolation` | SELECT | U | membership subquery by current user |
| `doctor_schedules` | `schedule_isolation` | ALL | C | clinic only |
| `doctor_services` | `doctor_service_isolation` | ALL | C | clinic only |
| `doctors` | `doctor_isolation` | ALL | C | clinic only |
| `idempotency_keys` | `idempotency_scope` | ALL | U/C | scope prefix `user:` or `clinic:` |
| `invoice_items` | `invoice_item_isolation` | ALL | C | clinic only |
| `invoices` | `invoice_isolation` | ALL | C | clinic only |
| `notification_outbox` | `outbox_isolation` | ALL | C | clinic only |
| `notifications` | `notification_isolation` | ALL | U/C | self or current clinic |
| `patients` | `patient_isolation` | ALL | C | clinic only |
| `payments` | `payment_isolation` | ALL | C | clinic only |
| `platform_admins` | `platform_admin_read_self` | SELECT | U | own row only |
| `queue_entries` | `queue_isolation` | ALL | C | clinic only |
| `refunds` | `refund_isolation` | ALL | C | clinic only |
| `schedule_exceptions` | `exception_isolation` | ALL | C | clinic only |
| `services` | `service_isolation` | ALL | C | clinic only |
| `users` | `users_read_self` | SELECT | U | own row only |
| `users` | `users_update_self` | UPDATE | U | own row only; guard trigger |

**The critical observation:** 17 of 30 policies require **only the clinic GUC**. No user id, no
JWT, no membership. Setting `app.current_clinic_id` is sufficient to read or write every
clinic-scoped table for that clinic. The remaining policies require a user id, which is equally
caller-settable.

### 3.4 The platform predicate

`d9c2e4b17f60:330-343`:

```sql
CREATE OR REPLACE FUNCTION app.is_platform_admin()
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.platform_admins pa
        WHERE pa.user_id = app.current_user_id()
    );
$$;
```

`SECURITY DEFINER` here means "read `platform_admins` with the definer's `BYPASSRLS`", which is
correct for avoiding RLS recursion. It does **not** mean "authenticate the caller". The
identity input is still the GUC.

`app.assert_platform_admin()` (`d9c2e4b17f60:351-365`) raises `42501` only when F11 is false.
F11 is true for any caller who sets the GUC to a real platform-admin UUID. F13/F14/F15 repeat
the same check (`d9c2e4b17f60:395,443,499`). The platform surface therefore inherits the
forgery.

### 3.5 The guard trigger is another GUC

`d9c2e4b17f60:693-739` (`app.guard_user_security_columns`):

```sql
IF coalesce(current_setting('app.allow_user_security_update', true), '') = 'on' THEN
    RETURN NEW;
END IF;
```

This is a second caller-settable flag. It bypasses the trigger's protection of `email`,
`password_hash`, `is_active`, `is_verified` and `last_login_at`. The application sets it only
around the reviewed auth writes (`db/session.py:189-216`), but the database cannot tell the
application's `set_config` from anyone else's. The trigger also has a `current_user =
'clinicflow_definer'` branch with different rules, and it checks `rolsuper OR rolbypassrls`
using `current_user`; both are role facts, not identity.

### 3.6 The runtime credential is over-broad

A single runtime credential can:

- read/write tenant tables (via `clinicflow_app` grants);
- execute the auth functions, including the password-hash oracle (F1);
- execute the platform functions (F11-F15);
- execute `app.current_*` and `is_active_clinic_admin`;
- set any custom GUC.

This is the "one credential for everything" problem. The Stage 4 design already identified the
platform split (SR-02b); this review extends the same logic to auth.

### 3.7 Why `SECURITY DEFINER` cannot fix it by itself

A `SECURITY DEFINER` function that accepts a user id or clinic id from the caller is not an
authenticator. It can validate a **proof** (a password, a token, a session row), but it cannot
turn a caller-supplied UUID into a trusted identity. `app.is_platform_admin()` accepts no
parameter, but it reads a caller-settable GUC; that is equivalent to accepting one. Any
"context establishment function" that takes `(user_id, clinic_id)` without a proof is the same
vulnerability with a different syntax.

This is the design rule for every alternative below:

> **A trusted context function may accept a proof, never an identity.**

---

## 4. Identity lifecycle trace

### 4.1 Login

| Step | Code | What happens | Trusted input |
|---|---|---|---|
| 1 | `api/v1/auth.py:65-83` | `POST /auth/login` uses `get_anonymous_request_db` (no identity) | email/password (untrusted, verified) |
| 2 | `services/auth.py:69-104` | `authenticate()` calls `app.auth_credential_for_login(email)` (F1) | email |
| 3 | `services/auth.py:88-95` | Python `pwdlib` verifies the Argon2 hash; dummy hash for missing users | password |
| 4 | `services/auth.py:100` | `set_user_context(db, credential["user_id"])` sets the user GUC | F1 result |
| 5 | `services/auth.py:101-103` | `app.auth_record_login(user_id)` (F2) updates `last_login_at` as definer | F1 result |
| 6 | `services/auth.py:104` | `user_by_id()` reads `users` under `users_read_self` | GUC |
| 7 | `services/auth.py:54-66` | `create_session()` inserts `auth_sessions` with a random refresh-token hash | GUC (RLS `WITH CHECK`) |
| 8 | `services/auth.py:34-43` | `build_auth_response()` calls F11 for `is_platform_admin` | GUC |
| 9 | `services/auth.py:268-269` | `access_token_for()` creates an HS256 JWT with `sub`, `type`, `iat`, `exp`, `jti` — **no session id** | user id |
| 10 | `api/v1/auth.py:73-83` | Refresh token in `HttpOnly` cookie; access token in body | — |

The access token is not tied to the `auth_sessions` row. `decode_access_token()`
(`core/security.py:51-60`) verifies the signature and `type`, not the session. `jti` is
generated but never checked. A revoked session therefore does not revoke an unexpired access
token.

### 4.2 Authenticated request

| Step | Code | What happens | Trusted input |
|---|---|---|---|
| 1 | `api/deps.py:26-45` | `get_token_identity()` decodes the JWT and parses `sub` as UUID | JWT signature |
| 2 | `api/deps.py:48-61` -> `db/session.py:134-158` | `get_request_db` -> `create_request_session(identity)` | JWT `sub` |
| 3 | `db/session.py:91-99` | `set_user_context` stores the id in `session.info` and calls `set_config(..., true)` | JWT `sub` |
| 4 | `api/deps.py:74-79` | `get_current_user()` -> `user_by_id()`; inactive/missing -> 401 | GUC |
| 5 | `api/deps.py:86-102` | `get_clinic_context()` calls `resolve_clinic()` | URL clinic id (untrusted) |
| 6 | `services/tenancy.py:131-149` | `resolve_clinic()` queries `clinic_memberships` for the JWT user + clinic + active status; then `set_clinic_context(clinic.id)` | JWT `sub`, membership row |
| 7 | `db/session.py:73-79` | `RLSSession.after_begin` replays both GUCs on every transaction | `session.info` |
| 8 | policies | `app.current_user_id()` / `app.current_clinic_id()` decode the GUCs | **no further check** |

The application-side validation is sound. The failure is step 8: the policy cannot tell that
steps 1–6 happened.

### 4.3 Connection pool reuse

`create_request_session()` rolls back and closes on exit (`db/session.py:149-158`).
`set_config(..., true)` is transaction-local, so the two known GUCs do not survive the
transaction. `RLSSession.after_begin` re-applies them for each new transaction, which is
correct for the app.

Two pool-related caveats:

1. `after_begin` re-applies only `app.current_user_id` and `app.current_clinic_id`. A
   **session-level** GUC set by another statement (e.g. `set_config(..., false)` or
   `SET app.allow_user_security_update = 'on'`) survives commit and is **not** cleared by
   `after_begin`. The guard flag is in this category. Direct external SQL has its own session,
   but SQL injection inside an app connection could poison the pooled connection for later
   requests.
2. `current_user_id()` / `current_clinic_id()` are read fresh on every policy evaluation, so a
   mid-transaction change to the GUC affects later statements in the same transaction. The app
   never changes it mid-request; an SQL-capable caller can.

### 4.4 What each layer controls

| Value | Controlled by | Notes |
|---|---|---|
| HTTP path `clinic_id` | HTTP client | Untrusted until `resolve_clinic` |
| JSON body fields | HTTP client | Pydantic validation only |
| JWT `sub` | Client (signed by app) | Trusted only if the secret is secret; `SR-01` guard is implemented |
| JWT `sid`/`ctx` | **Does not exist today** | Cannot be used as a DB proof |
| `app.current_user_id` | App code **and any SQL caller** | The vulnerability |
| `app.current_clinic_id` | App code **and any SQL caller** | The vulnerability |
| `app.allow_user_security_update` | App code **and any SQL caller** | The guard bypass |
| `app.is_platform_admin()` result | `app.current_user_id` | Forgeable |
| `clinicflow_app` grants | DBA | Broad: tenant + auth + platform |
| `clinicflow_rls_runtime` | DBA | LOGIN + CREATEROLE + CREATEDB |
| `clinicflow_definer` | DBA | NOLOGIN, BYPASSRLS, owns the privileged functions |

---

## 5. Trust-boundary diagrams

### 5.1 Current (broken) boundary

```text
        UNTRUSTED                         TRUSTED BY THE APP                TRUSTED BY THE DB
  ┌──────────────────┐   HTTP    ┌──────────────────────────┐   GUC    ┌─────────────────────┐
  │ Browser / client │ ────────> │ FastAPI                  │ ───────> │ PostgreSQL          │
  │                  │           │ 1. verify JWT (HS256)    │          │  app.current_user_id│
  │                  │           │ 2. user_by_id()          │          │  app.current_clinic │
  │                  │           │ 3. resolve_clinic()      │          │                     │
  │                  │           │ 4. set_config(..., true) │          │  RLS policies        │
  └──────────────────┘           └──────────────────────────┘          │  SECURITY DEFINER   │
                                                                        │  functions          │
  ┌──────────────────┐   direct SQL (runtime DSN)                        └─────────┬───────────┘
  │ Attacker with    │ ───────────────────────────────────────────────────────────┘
  │ runtime creds    │   set_config('app.current_user_id', <victim>)
  │                  │   set_config('app.current_clinic_id', <victim clinic>)
  └──────────────────┘   -> policies/functions accept the forged context
```

The dashed line is the real boundary. The app's JWT and membership checks are **above** it;
the database never sees them. Any SQL caller can enter at the same layer as the app.

### 5.2 Target boundary (DB-verified context)

```text
  Browser ── JWT(sub, ctx) ──> FastAPI
                                 │ 1. verify JWT
                                 │ 2. extract ctx (session proof)
                                 │ 3. open one request session
                                 │ 4. set app.context_nonce = random(128-bit)
                                 ▼
                    app.begin_request_context(ctx, nonce)
                                 │ SECURITY DEFINER, owned by clinicflow_definer
                                 │ - validate auth_sessions(ctx) active, not revoked, not expired
                                 │ - validate users(user_id) active
                                 │ - INSERT app_private.request_context(pid, nonce, user_id, ...)
                                 ▼
                    app.begin_clinic_context(clinic_id, nonce)
                                 │ - read the context row for (pid, nonce)
                                 │ - validate active membership + active clinic
                                 │ - set clinic_id, membership_role, patient_id/doctor_id
                                 ▼
                    RLS policies
                                 │ app.current_user_id() / current_clinic_id()
                                 │   -> SECURITY DEFINER getter reads app_private.request_context
                                 │      by (pg_backend_pid(), current_setting('app.context_nonce'))
                                 ▼
                    Tenant data

  Attacker ── direct SQL (runtime DSN) ──> set_config('app.current_user_id', <victim>)
                                            -> getter ignores it -> NULL -> 0 rows
                                         -> no GRANT on app_private -> cannot insert/read context
                                         -> cannot call begin_request_context without a valid ctx
```

The nonce is a lookup key, not an authority. The authority is the row written by the definer
after it validated the session proof and membership. An attacker who sets the nonce to a
random value gets `NULL` (fail closed). An attacker who does not know the app's nonce cannot
use the app's row. An attacker who has a valid session proof is the session's legitimate
holder (or has stolen it).

---

## 6. Attack scenarios

All executed probes were read-only and rolled back. Write-path scenarios are marked
**CODE-READ** and were **not executed**.

### 6.1 A1 — Platform-admin identity forgery (EXECUTED)

```sql
BEGIN READ ONLY;
SELECT set_config('app.current_user_id',
                  '008c5a9b-10fe-4cc7-bcfe-803c1aadd09a', true);
SELECT app.is_platform_admin();          -- true
SELECT app.assert_platform_admin();      -- no exception
SELECT count(*) FROM platform_admins;    -- 1
SELECT count(*) FROM app.platform_clinic_overview(now() - interval '30 days'); -- 2
SELECT count(*) FROM app.platform_stats(now() - interval '30 days');           -- 1
ROLLBACK;
```

Observed: `before=false`, `after=true`, `assert_passed`, `admin_rows=1`,
`overview_clinics=2`, `stats_row=1`, `clinics_table_rows=0`. The forged admin is not a member
of any clinic, so the `clinics` table is still 0; the platform data comes through the
`SECURITY DEFINER` functions. Audit visibility under the forged admin is only the rows where
`actor_user_id` equals the forged id (`audit_rows=4` of 39), not a global audit read. The prior
review's "platform-level audit visibility" claim is therefore narrower than stated; the
platform aggregates and the admin-row confirmation are the confirmed impact.

### 6.2 A2 — Clinic context forgery with no user at all (EXECUTED)

```sql
BEGIN READ ONLY;
SELECT set_config('app.current_clinic_id',
                  '4dc00340-b5b0-487a-ad6e-1afca4f66371', true);
SELECT count(*) FROM patients;      -- 24
SELECT count(*) FROM appointments;  -- 160
SELECT count(*) FROM invoices;      -- 160
SELECT count(*) FROM doctors;       -- 2
SELECT count(*) FROM clinics;       -- 0 (needs a user membership)
ROLLBACK;
```

This is the cleanest demonstration that the clinic GUC is the tenant boundary. No user id, no
JWT, no membership.

### 6.3 A3 — Cross-tenant read with a valid low-privilege identity (EXECUTED)

Sunrise owner + Lakeside clinic:

```text
sunrise_user_lakeside_patients=7
sunrise_user_lakeside_appointments=59
sunrise_user_lakeside_invoices=59
sunrise_user_lakeside_doctors=2
```

Lakeside owner + Sunrise clinic:

```text
lakeside_user_sunrise_ctx_patients=24
distinct_clinics_visible=1
clinic_isolation_rows=1   -- the clinics table still shows only the user's own clinic
```

This is the exact "forged clinic context exposes Lakeside records to a Sunrise identity"
scenario, plus the inverse. The `clinics` table remains scoped by the user id; every
clinic-scoped child table is not.

### 6.4 A4 — Account takeover via refresh-session injection (CODE-READ)

The `auth_sessions` table has `INSERT, SELECT, UPDATE` granted to `clinicflow_app`
(`information_schema.role_table_grants`). Its policy is `FOR ALL` with
`WITH CHECK (user_id = app.current_user_id())`. The runtime role can forge the user id.

Traced path:

1. The attacker knows a victim UUID (staff list, audit row, seed, URL) and chooses a raw
   refresh token `R`; computes `H = sha256(R)` (the app uses `hashlib.sha256(...).hexdigest()`,
   `core/security.py:67-68`).
2. As runtime:
   ```sql
   BEGIN;
   SELECT set_config('app.current_user_id', '<victim-uuid>', true);
   INSERT INTO auth_sessions
       (id, user_id, token_hash, expires_at, created_at)
   VALUES
       (gen_random_uuid(), '<victim-uuid>', '<H>', now() + interval '1 day', now());
   COMMIT;
   ```
   The `session_isolation` `WITH CHECK` passes because `user_id = current_user_id()`.
3. `POST /auth/refresh` with `Cookie: clinicflow_refresh=R`. The route uses
   `get_anonymous_request_db` and `app.auth_rotate_session` (F7), a definer function that
   looks up the row by `H`, finds it active, rotates it, and returns the victim's `user_id`
   (`api/v1/auth.py:86-99`, `services/auth.py:138-179`).
4. The app issues a victim access token and a new refresh cookie. Full account takeover.

This path was not executed (it writes), but every step is present in the current grants,
policy, and F7 body. It is the most severe consequence of the user-GUC forgery because it
converts a database read into an application session.

The same pattern applies to `auth_tokens` (password reset / email verification). The public
reset route is currently non-functional under RLS because it uses `get_db` with no context, so
that specific path is blocked today; it becomes exploitable when F5/F6 are implemented unless
the grants are revoked in the same slice.

### 6.5 A5 — Password takeover via the guard flag (CODE-READ + flag EXECUTED)

The flag was proven settable:

```text
allow_flag_before=unset
set_config('app.allow_user_security_update','on',true)
allow_flag_after=on
```

Traced path:

```sql
BEGIN;
SELECT set_config('app.current_user_id', '<victim-uuid>', true);
SELECT set_config('app.allow_user_security_update', 'on', true);
UPDATE users SET password_hash = '<attacker-known-argon2-hash>'
WHERE id = '<victim-uuid>';
COMMIT;
```

`users_update_self` allows the row (`id = current_user_id()`), and the guard trigger returns
`NEW` before checking the sensitive columns because the flag is `'on'`. The attacker can copy
their own valid Argon2 hash, then log in as the victim with their own password. This is a full
account takeover and requires no session injection.

### 6.6 A6 — Clinic-admin self-escalation via membership write (CODE-READ)

`membership_insert` (`b4e7c2a91d38:91-108`) has two branches:

```sql
WITH CHECK (
  (user_id = app.current_user_id() AND ... AND role = 'patient' AND status = 'active')
  OR
  (clinic_id = app.current_clinic_id() AND ... AND app.is_active_clinic_admin(app.current_clinic_id()))
)
```

The admin branch validates the **current** user is an admin, but does not constrain the
**inserted** `user_id`. With a forged admin UUID + the clinic id, an attacker can insert a
`clinic_admin` membership for their own real user id:

```sql
BEGIN;
SELECT set_config('app.current_user_id', '<clinic-admin-uuid>', true);
SELECT set_config('app.current_clinic_id', '<clinic-uuid>', true);
INSERT INTO clinic_memberships (id, user_id, clinic_id, role, status, ...)
VALUES (gen_random_uuid(), '<attacker-real-user-uuid>', '<clinic-uuid>', 'clinic_admin', 'active', ...);
COMMIT;
```

`membership_update` has the same shape: the target row is the attacker's own membership in the
clinic, the `USING` check uses the forged admin, and the update sets `role='clinic_admin'`.
This defeats the Stage 2 self-escalation fix at the database boundary. The attacker can then
log in normally and use the clinic-admin HTTP routes.

### 6.7 A7 — Audit-row injection into an arbitrary clinic (CODE-READ)

`audit_isolation`'s `WITH CHECK` second branch is:

```sql
clinic_id = app.current_clinic_id()
OR (
  actor_user_id = app.current_user_id()
  AND EXISTS (SELECT 1 FROM platform_admins pa WHERE pa.user_id = app.current_user_id())
)
```

The second branch does not constrain `clinic_id`, so a forged platform admin can insert an
audit row with any clinic id while `actor_user_id` is the forged id. The `audit_logs` table has
`INSERT` granted. The prior review flagged the missing `IS NOT NULL` guard; the real gap is the
unconstrained second branch. This is a data-integrity and false-attribution risk, not a read
escalation.

### 6.8 A8 — Platform-admin UUID confirmation (EXECUTED)

With `clinicflow_app`'s `SELECT` on `platform_admins` (R14) and
`platform_admin_read_self`, a caller can set `app.current_user_id` to a guessed UUID and read
one row. That is an oracle: 1 row = the UUID is a platform admin. The same grant is why
`audit_isolation` can evaluate `EXISTS (platform_admins)` as the caller. SR-02a's decoupling
plus `REVOKE SELECT` removes both.

### 6.9 A9 — Pooled-connection poisoning (CODE-READ)

`after_begin` replays only the two identity GUCs. A session-level
`SET app.allow_user_security_update = 'on'` (or any future GUC) survives commit and is not
cleared. If an attacker can execute SQL inside an app-owned connection (SQL injection), the
flag persists on that pooled connection into later requests. Direct external SQL has its own
session, so this is an app-compromise/SQL-injection scenario, not a remote one. It is still a
reason to stop using GUCs for authority and to reset session state on check-in.

### 6.10 What the HTTP path does not allow

No route was found that passes request-controlled text into `set_config`, `set_user_context`,
or `set_clinic_context`:

- `get_token_identity()` derives identity only from the signed JWT (`deps.py:26-45`).
- `resolve_clinic()` derives the clinic only after an active membership query
  (`tenancy.py:128-160`).
- `get_public_clinic()` derives the clinic from F10's active-slug lookup (`tenancy.py:87-125`).
- No `X-User-Id` / custom header is read as identity.
- The register/staff/doctor bodies cannot write `platform_admins` (no write policy, no grant).

The remaining remote path is a **stolen/forged JWT**, which SR-01's production secret guard
addresses at the app layer. The database forgery is a separate, local/credential-level threat.

---

## 7. Architecture alternatives

The alternatives are evaluated against this threat model:

**Adversary:** a principal with `clinicflow_rls_runtime` credentials, or arbitrary SQL execution
in a session authenticated as that role. They know UUIDs; they can call every granted function;
they can set every GUC. They do **not** have `clinicflow_definer` LOGIN, superuser, or the app's
JWT signing secret (SR-01 is implemented for production/staging).

**Goal:** read/write another tenant's data, obtain platform authority, or take over an account.

### 7.1 Option A — Status quo + separate platform role/DSN (SR-02b only)

| Dimension | Assessment |
|---|---|
| **Mechanism** | Create `clinicflow_platform` (LOGIN, not a member of `clinicflow_app`); grant only `USAGE` on `app` + `EXECUTE` on F11-F15; platform routes use `DATABASE_PLATFORM_URL`; derive platform authority from the DB principal (`pg_has_role(current_user, 'clinicflow_platform', 'member')` or a principal table), not the GUC. Revoke F11-F15 from runtime. |
| **Threat model** | Same as above, but the attacker only has the tenant runtime credential. |
| **Guarantees** | A forged GUC in a tenant session cannot reach platform functions: no `EXECUTE`, no grants. Platform data requires the platform credential. |
| **Remaining weaknesses** | Tenant clinic forgery is untouched. The app holds both DSNs; app compromise still reaches platform. The platform role's credential is high-value. |
| **Operational complexity** | **Medium**: one role, one DSN, config, pool, rotation, tests. |
| **Pooling** | Separate engine/pool; works with PgBouncer in session/transaction mode. |
| **FastAPI/SQLAlchemy** | Separate dependency/engine; straightforward. |
| **Policy impact** | `audit_isolation` must stop reading `platform_admins` as the caller; then revoke R14. No tenant policy changes. |
| **Verdict** | **Required containment, not a complete fix.** It closes the platform blast radius cheaply. It does not make tenant data safe against a runtime credential. |

### 7.2 Option B — DB-verified request context (recommended)

| Dimension | Assessment |
|---|---|
| **Mechanism** | A protected `app_private.request_context` row keyed by `(pg_backend_pid(), nonce)`. A definer `app.begin_request_context(session_proof, nonce)` validates an active `auth_sessions` row (or a dedicated hashed context token) and writes the user. A definer `app.begin_clinic_context(clinic_id, nonce)` validates an active membership and writes the clinic/role. The existing `app.current_user_id()` / `current_clinic_id()` become definer getters that read the row by the nonce GUC and ignore `app.current_user_id` / `app.current_clinic_id` entirely. |
| **Threat model** | Runtime credential, direct SQL, no valid session proof. |
| **Guarantees** | Setting the old GUCs has no effect. A caller cannot write/read the context table. A caller cannot establish a context without a valid session proof and a valid membership. Platform authority follows the verified user. Session revocation can be enforced per request. |
| **Remaining weaknesses** | The session proof is a bearer credential; theft = impersonation. A compromised app process/SQL injection in the app session is still total. A patient membership is still a tenant membership: unless policies are role-aware, a patient session can establish clinic context and read clinic-wide rows via direct SQL. Public routes must not use tenant context for non-public columns. The context table is a new high-value object; a definer bug is total. |
| **Operational complexity** | **Medium–High**: one schema, one table, 4–6 functions, app changes, token cutover, sweep, monitoring. |
| **Pooling** | Works with session and transaction pooling: the setter and getter run in the same transaction, and `pg_backend_pid()` is the server backend. **Statement pooling is not supported.** The nonce is per request/transaction, so a reused connection cannot leak a previous request's context. |
| **FastAPI/SQLAlchemy** | Natural fit: `RLSSession.after_begin` already exists; call the setter there. One extra round trip per transaction. Sync and async variants are possible. |
| **Policy impact** | **No tenant policy text changes**: the getters keep their names and signatures, so all 30 policies keep working. `audit_isolation` should still be decoupled (SR-02a). Role-aware predicates are a separate Phase 2 policy change. |
| **Verdict** | **Recommended.** It fixes the root cause (the DB trusts a caller-set value) rather than narrowing one surface. |

### 7.3 Option C — HMAC-signed context assertion

| Dimension | Assessment |
|---|---|
| **Mechanism** | The app signs `(user_id, clinic_id, role, exp, nonce)`; a definer function verifies the HMAC with a key stored in a definer-only table, then writes the same protected context row. The getters read the row. |
| **Threat model** | Same as B, but the attacker may also read the signing key? No: the key table has no runtime grant. |
| **Guarantees** | Same as B; stateless verification (no `auth_sessions` lookup); can work across databases/services. |
| **Remaining weaknesses** | A shared secret exists in both the app and the DB; key provisioning and rotation; assertion replay within its TTL; crypto implementation risk; if the app is compromised, the key is stolen. |
| **Operational complexity** | **High**: key management, rotation, `kid`, replay cache, `pgcrypto` dependency. |
| **Pooling** | Same as B. |
| **FastAPI/SQLAlchemy** | Same as B, plus a signing step per request/transaction. |
| **Policy impact** | Same as B (getters). |
| **Verdict** | **Viable alternative** if a DB session lookup is unacceptable or the service is stateless across multiple databases. Not the first choice for this codebase, which already has `auth_sessions`. |

### 7.4 Option D — Database-authenticated per-user or per-tenant principals

| Dimension | Assessment |
|---|---|
| **Mechanism** | One LOGIN role per user or per clinic (or per tenant database); RLS policies compare `current_user`/`session_user` to a principal mapping; credentials are provisioned per principal and the app selects the DSN after authentication. |
| **Threat model** | Direct SQL with one principal's credential. |
| **Guarantees** | Strongest: a credential is bound to a principal; GUCs are irrelevant; a compromised tenant credential cannot reach another tenant. |
| **Remaining weaknesses** | The app holds all credentials, so app compromise is still total. Login/bootstrap needs a global credential before the tenant is known. Role/credential explosion; migrations and grants per tenant; connection pool per tenant; secret distribution and rotation. A `SET ROLE` variant fails because the runtime role would need membership in every tenant role (so a direct SQL caller could switch). |
| **Operational complexity** | **Very high** for a multi-tenant SaaS with many clinics. |
| **Pooling** | One pool per principal/tenant; PgBouncer complexity; not a single-DSN design. |
| **FastAPI/SQLAlchemy** | Requires a DSN router and per-tenant session factories; significant rewrite. |
| **Policy impact** | Policies change from GUC predicates to `current_user`/mapping predicates; all 30 policies must be rewritten and tested. |
| **Verdict** | **Reject for the current product.** Consider for a future dedicated-database/high-assurance tier, not as the general fix. |

### 7.5 Option E — Proxy-authenticated principal (PgBouncer/cert/auth proxy)

| Dimension | Assessment |
|---|---|
| **Mechanism** | A trusted proxy authenticates the user/tenant and establishes a DB principal (`session_user`) via certificate or per-user credentials; the DB derives identity from `session_user`. |
| **Threat model** | Direct SQL with the app credential. |
| **Guarantees** | Similar to D if each principal gets a distinct DB identity. |
| **Remaining weaknesses** | The proxy is a new trusted component; the app still holds credentials; per-user/per-tenant provisioning remains; the DB must trust the proxy's mapping. |
| **Operational complexity** | **Very high**. |
| **Pooling** | Depends on the proxy; transaction pooling with per-user auth is possible but complex. |
| **FastAPI/SQLAlchemy** | Transparent at the driver level, but the deployment changes. |
| **Policy impact** | Policies change to principal predicates. |
| **Verdict** | **Not now.** It is Option D with an extra component. |

### 7.6 Option F — Application-only enforcement plus DB hardening

| Dimension | Assessment |
|---|---|
| **Mechanism** | Keep the GUCs, but remove the dangerous grants/functions: separate platform/auth roles, revoke R14, remove the guard flag, restrict `auth_sessions`/`auth_tokens` writes, add monitoring/WAF/SAST. |
| **Threat model** | Runtime credential. |
| **Guarantees** | Reduces the platform and account-takeover blast radius; does not close tenant clinic forgery. |
| **Remaining weaknesses** | Any runtime SQL caller can still read any clinic's patients/appointments/invoices; the GUC remains the tenant boundary. |
| **Operational complexity** | **Low–Medium**. |
| **Pooling** | Unchanged. |
| **FastAPI/SQLAlchemy** | Unchanged (except multi-DSN). |
| **Policy impact** | SR-02a only. |
| **Verdict** | **Compensating control, not a fix.** It is the right Phase 0 while the context store is built. |

### 7.7 Option G — Delete or isolate the platform surface

| Dimension | Assessment |
|---|---|
| **Mechanism** | Remove platform-admin functionality, or move it to a separate service with its own database and no shared tenant tables. |
| **Threat model** | Platform escalation. |
| **Guarantees** | Removes the platform blast radius. |
| **Remaining weaknesses** | Does not fix tenant forgery or account takeover. |
| **Operational complexity** | Product-dependent. |
| **Verdict** | **Not a security fix for SR-02.** A possible product simplification; it does not address the root cause. |

### 7.8 Comparison

| Criterion | A (platform split) | B (context store) | C (HMAC) | D (per-principal) | E (proxy) | F (hardening) |
|---|---|---|---|---|---|---|
| Stops tenant GUC forgery | No | **Yes** | **Yes** | **Yes** | **Yes** | No |
| Stops platform GUC forgery | **Yes** (separate credential) | **Yes** | **Yes** | **Yes** | **Yes** | Partial |
| Stops account takeover via auth tables | No | Partial (needs grant revokes) | Partial | **Yes** | **Yes** | Partial |
| Preserves existing 30 policies | Yes | **Yes** | **Yes** | No (rewrite) | No (rewrite) | Yes |
| Single runtime pool | Yes | **Yes** | **Yes** | No | Maybe | Yes |
| Ops complexity | Medium | Medium–High | High | Very high | Very high | Low |
| App rewrite | Small | Medium | Medium | Large | Large | Small |
| Works with PgBouncer | Yes | Yes (session/transaction) | Yes | Per-tenant pools | Depends | Yes |
| Closes the root cause | No | **Yes** | **Yes** | **Yes** | **Yes** | No |

---

## 8. Recommended design

### 8.1 Recommendation

Adopt **Option B — DB-verified request context** as the target, delivered with **Option A
(platform credential split)** and an **auth credential split** as immediate containment.

The design has two independent trust anchors:

1. **The database verifies a session proof** (a row in `auth_sessions`, or a dedicated hashed
   context token) before it writes any identity/tenant context.
2. **The database verifies the membership** before it writes a clinic context, and (Phase 2)
   records the membership role so policies can distinguish staff-wide access from
   patient/doctor self-access.

The existing `app.current_user_id()` / `app.current_clinic_id()` names are preserved, so the
30 policies do not change. Only the function bodies and the application's context-setting path
change.

### 8.2 Components (proposed, not implemented)

#### 8.2.1 Protected schema and table

```sql
CREATE SCHEMA IF NOT EXISTS app_private AUTHORIZATION clinicflow_definer;
REVOKE ALL ON SCHEMA app_private FROM PUBLIC;
-- no USAGE grant to clinicflow_app / clinicflow_rls_runtime

CREATE TABLE app_private.request_context (
    backend_pid      integer     NOT NULL,
    nonce            text        NOT NULL,
    user_id          uuid        NULL,
    clinic_id        uuid        NULL,
    membership_role  text        NULL,
    patient_id       uuid        NULL,
    doctor_id        uuid        NULL,
    context_kind     text        NOT NULL
        CHECK (context_kind IN ('user', 'clinic', 'public')),
    allow_security_update boolean NOT NULL DEFAULT false,
    created_at       timestamptz NOT NULL DEFAULT now(),
    expires_at       timestamptz NOT NULL,
    PRIMARY KEY (backend_pid, nonce)
);

CREATE INDEX request_context_expiry_idx
    ON app_private.request_context (expires_at);

ALTER TABLE app_private.request_context ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_private.request_context FROM PUBLIC;
-- The owner (clinicflow_definer) bypasses RLS; no policy is needed.
-- Do not FORCE RLS: the definer-owned functions must read/write it.
```

The table is deliberately small. It contains no secrets (the nonce is a lookup key, not a
credential). The session proof is never stored here.

#### 8.2.2 Setters and getters (all owned by `clinicflow_definer`)

```text
app.begin_request_context(p_session_proof text, p_nonce text)
    RETURNS TABLE (user_id uuid)
    SECURITY DEFINER, SET search_path = pg_catalog, public, app_private
    - validate p_nonce (length/charset) and p_session_proof
    - resolve the proof:
        * Phase 1: auth_sessions.id = p_session_proof::uuid
          AND revoked_at IS NULL AND expires_at > now()
        * Phase 2: auth_sessions.context_token_hash = sha256(p_session_proof)
          AND revoked_at IS NULL AND expires_at > now()
    - join users; require is_active
    - upsert (pg_backend_pid(), p_nonce) with user_id, kind='user',
      expires_at = now() + interval '5 minutes'
    - return user_id (raise 42501 on failure)

app.begin_clinic_context(p_clinic_id uuid, p_nonce text)
    RETURNS TABLE (clinic_id uuid, role text, patient_id uuid, doctor_id uuid)
    SECURITY DEFINER
    - read the context row for (pg_backend_pid(), p_nonce); require user_id, not expired
    - validate an active clinic_memberships row for (user_id, p_clinic_id)
      and an active clinics row
    - resolve doctor/patient profile ids for the role
    - update the row with clinic_id, membership_role, patient_id/doctor_id
    - Phase 2: for role='patient', either set a patient-scoped context
      (and refuse clinic-wide tables) or require a separate patient context kind
    - raise 42501 on failure

app.end_request_context(p_nonce text)
    RETURNS void
    SECURITY DEFINER
    - delete the row for (pg_backend_pid(), p_nonce)
    - also opportunistically delete expired rows

app.current_user_id() / app.current_clinic_id()
    RETURNS uuid
    SECURITY DEFINER, SET search_path = pg_catalog, public, app_private
    - SELECT user_id / clinic_id
      FROM app_private.request_context
      WHERE backend_pid = pg_backend_pid()
        AND nonce = current_setting('app.context_nonce', true)
        AND expires_at > now()
    - return NULL if absent/expired; never read app.current_user_id / app.current_clinic_id

app.current_membership_role() / current_patient_id() / current_doctor_id()
    RETURNS text/uuid
    SECURITY DEFINER
    - same lookup; used by Phase 2 role-aware policies

app.current_security_update_allowed()
    RETURNS boolean
    SECURITY DEFINER
    - same lookup; returns allow_security_update
    - the guard trigger uses this instead of app.allow_user_security_update
```

**Invariants:**

- The setters accept a **proof**, never an identity.
- The getters never read the legacy GUCs.
- The context table has no runtime grants.
- The nonce is transaction-local (`set_config(..., true)`), random per request/transaction,
  and never logged.
- All SQL is parameterised; no dynamic SQL; `search_path` is pinned; table references are
  schema-qualified.
- `p_session_proof` is compared by equality/hash; it is never echoed in errors or logs.

#### 8.2.3 Application changes

| Area | Change |
|---|---|
| Access token | Add a `ctx` claim (Phase 2) or `sid` claim (Phase 1). `sub` remains a hint and must match the DB-returned user. |
| `get_token_identity` | Return `(sub, proof)`; reject tokens without a proof after the cutover (force re-login). |
| `create_request_session` | Generate a 128-bit nonce, `set_config('app.context_nonce', nonce, true)`, call `app.begin_request_context(proof, nonce)`, store the nonce in `session.info`. Use the returned user id as authoritative. |
| `RLSSession.after_begin` | Re-apply the nonce and call `begin_request_context` (and `begin_clinic_context` if a clinic is in `session.info`). Do **not** call the old `set_user_context`/`set_clinic_context`. |
| `resolve_clinic` | Keep the app-level validation for error semantics, then call `app.begin_clinic_context(clinic_id, nonce)`; use the DB-returned role/patient/doctor for the `ClinicContext`. |
| `get_current_user` | Compare the JWT `sub` with the DB-returned user id; mismatch -> 401. |
| `create_request_session` cleanup | Call `app.end_request_context(nonce)` in `finally` (best effort); clear `session.info`; rollback/close. |
| `allow_user_security_updates` | Remove from the request path; replace with a definer function that sets `allow_security_update` on the context row for a specific, reviewed flow; the trigger reads `app.current_security_update_allowed()`. |
| Public routes | Do not use tenant context for anonymous reads; use F10b/F10c-style definer projections, or a dedicated public role with column grants. |
| Worker | Use the worker role/claim path; do not reuse the request context. |
| Tests | Replace `_set_context` GUC helpers with a test-only definer helper or real sessions. `tests/test_request_context.py` must assert the DB-verified getters, not `current_setting`. |

#### 8.2.4 Credential segmentation (containment)

| Credential | Used by | Grants |
|---|---|---|
| `clinicflow_auth` (new LOGIN) | login/refresh/logout/reset/verify routes | `USAGE` on `app`; `EXECUTE` on F1/F2/F5/F6/F7/F8 + session/token creation functions; no tenant-table grants; no platform functions |
| `clinicflow_runtime` (existing) | tenant CRUD routes | `USAGE` on `app`; tenant table grants; `EXECUTE` on `current_*`, `is_active_clinic_admin`, context setters/getters; **no** F1-F15 auth/platform functions; **no** `platform_admins`; **no** `auth_sessions`/`auth_tokens` DML after replacement |
| `clinicflow_platform` (new LOGIN) | `/platform/*` routes | `USAGE` on `app`; `EXECUTE` on F11-F15; no tenant-table grants; not a member of `clinicflow_app` |
| `clinicflow_worker` (new LOGIN) | outbox worker | claim/sweep functions only; no request-role grants |
| `clinicflow_definer` | no login | owns the context table/functions; `BYPASSRLS`; no memberships |

This is the only way to stop the F1 password-hash oracle and the platform-function reach from
the same credential that serves ordinary tenant traffic. `SET ROLE` is **not** a substitute:
the runtime role would need membership in every role, so a direct SQL caller could switch.

### 8.3 Why this works

The attacker's primitive is "set a string that the database reads as identity". The design
removes every read of that string from the authorization path:

- the getters no longer call `current_setting('app.current_user_id')` or
  `current_setting('app.current_clinic_id')`;
- the only GUC still read is `app.context_nonce`, which is a lookup key into a table the
  attacker cannot write or read;
- the context row can only be created by a definer function that validated a session proof and
  a membership;
- the proof is issued at login and stored (hashed) in the database, so a forged JWT or a
  guessed UUID is not enough;
- platform authority is derived from the verified user, and platform functions are not
  executable by the tenant credential at all.

### 8.4 What it does not fix

- A compromised **application process** (or SQL injection inside the app session) can call the
  setters with the current session's proof and act as that user, and can read the nonce. This
  is inherent; it is not a DB trust-boundary fix. Keep parameterised SQL, SAST/DAST, WAF,
  least-privilege DSNs and monitoring.
- A stolen **session proof** is a session. Use short access-token lifetimes, rotation,
  `HttpOnly`/`Secure` cookies, TLS, and consider sender-constrained tokens later.
- A **patient membership is still a tenant membership**. Until Phase 2 adds role-aware
  predicates, a patient can establish clinic context for their clinic and (via direct SQL)
  read clinic-wide rows. The app-level `require_roles` is not a DB boundary.
- The **public** routes still need a projection design; setting clinic context for an
  anonymous slug lookup exposes non-public columns to any runtime SQL caller.
- **Superuser / migration role / definer compromise** is out of scope; these roles can do
  anything by definition.
- **`FORCE RLS`** is still off; table owners bypass policies. Stage 5.
- **JWT forgery** with a leaked secret is sr-01's problem; the context proof makes DB access
  require a valid session as well, which is defense in depth, not a replacement.

---

## 9. Implementation phases

Each phase is a separate approval gate. No phase is authorised by this document.

### Phase 0 — Containment (no context-store migration)

**Goal:** reduce the blast radius while the trusted context is built.

| # | Change | Type | Why |
|---|---|---|---|
| 0.1 | SR-02a: replace the `platform_admins` subquery in `audit_isolation` with `app.is_platform_admin()`; add the null guard to both branches; `REVOKE SELECT ON platform_admins FROM clinicflow_app`; drop `platform_admin_read_self` | Policy/grant migration | Removes the admin-UUID oracle and the caller-privilege read; unblocks R14 |
| 0.2 | Create `clinicflow_platform`; grant only `USAGE` on `app` + `EXECUTE` on F11-F15; add `DATABASE_PLATFORM_URL`; move `/platform/*`; revoke F11-F15 from runtime | Role/DSN/config | Platform authority no longer reachable from the tenant credential |
| 0.3 | Create `clinicflow_auth`; grant only the auth functions; add `DATABASE_AUTH_URL`; move login/refresh/reset/verify; revoke F1/F2/F7/F8 from runtime | Role/DSN/config | Closes the F1 password-hash oracle and the auth-table injection from the tenant credential |
| 0.4 | Revoke `CREATEROLE`, `CREATEDB` from `clinicflow_rls_runtime`; confirm no `CREATE` on `public`/`app`; normalise `INHERIT` | Role attributes | Least privilege |
| 0.5 | Remove `app.allow_user_security_update` from request-reachable code. Interim: move the flag into the context row and have the trigger read `app.current_security_update_allowed()`. Target: F5/F6/F16/F17 and `REVOKE UPDATE ON users` | App + function + grant | Closes the password-takeover path |
| 0.6 | Revoke `INSERT, UPDATE` on `auth_sessions` / `auth_tokens` from runtime; add session/token creation functions (or extend F2/F7) | Function/grant | Closes A4/A5 account takeover |
| 0.7 | Add negative tests: forged GUC, session injection, membership self-escalation, platform function, guard flag | Tests | Prove containment; record residual tenant forgery |
| 0.8 | Document the residual: tenant clinic forgery remains until Phase 1 | Docs | Do not overclaim |

**Rollback:** each migration is independently reversible. The role/DSN changes can be
feature-flagged by config; the old runtime grants are restored on rollback.

### Phase 1 — Trusted context core

**Goal:** stop GUC forgery for identity and tenant context.

1. Migration `app_private` schema/table, setters/getters, cleanup function.
2. App: add `sid` (interim) to the access token; call the setters in
   `create_request_session`/`after_begin`; resolve the user from the DB result; call
   `begin_clinic_context` after `resolve_clinic`.
3. Tests:
   - DB: forged GUC -> `NULL`/0 rows; no context row -> 0 rows; context row cannot be
     written/read by runtime; setter rejects a missing/expired/revoked session; setter rejects
     a non-member clinic; setter accepts a valid member.
   - HTTP: login -> request -> tenant data; refresh -> new proof; revoked session -> 401;
     cross-tenant -> 403; platform -> 403/200 via the platform credential.
   - Pooling: two requests on the same connection with different nonces; no leakage.
   - Concurrency: parallel requests with the same user, different nonces.
   - Failure: context table unavailable -> fail closed (503/500, no fallback).
4. Cutover: tokens without `sid` are rejected after a short window; force re-login. A feature
   flag can switch the setter on per environment, but **do not** leave a fallback to the GUC
   path in production.
5. Acceptance: all Phase 1 ACs (below), full suite, Ruff, migration head before/after.

**Rollback:** restore the old getters and app path only as an emergency; it reintroduces the
vulnerability. Prefer roll-forward.

### Phase 2 — Role-aware context and auth hardening

**Goal:** make the DB boundary match the app's role model.

1. Record `membership_role`, `patient_id`, `doctor_id` in the context (already in the table).
2. Add role-aware predicates:
   - clinic-wide tables require a staff role (`clinic_admin`, `staff`, `doctor` as appropriate);
   - patient/doctor self-access policies use `current_patient_id()` / `current_doctor_id()`;
   - `begin_clinic_context` refuses clinic-wide context for a patient role, or sets a
     patient-scoped context.
3. Replace `sid` with a dedicated 256-bit context token: add `context_token_hash` (or a
   separate table), issue it at login, rotate on refresh, store only the hash, never log it.
4. Remove the legacy GUC setters from production code; keep them only in test/admin helpers.
   Remove `app/db/rls.py`/`RLSContextMiddleware` or mark them test-only.
5. Replace auth writes with F5/F6/F16/F17/F18; revoke `UPDATE users`, `UPDATE clinics`,
   R9-R13 as the replacements land.
6. Add a context-row sweep (expired rows) and monitoring:
   - setter failures (`42501`) rate;
   - context rows without a matching backend;
   - `begin_clinic_context` denials;
   - pooled-connection context misses.
7. Add an incident runbook: rotate the runtime/auth/platform credentials, revoke sessions,
   invalidate context rows.

### Phase 3 — Worker, public and platform boundaries

1. Worker role + claim/sweep functions; no request-role visibility of the outbox.
2. Public routes: definer projections (F10b/F10c style) or a public role with column grants;
   do not set tenant context for anonymous reads.
3. Platform: keep the separate credential/service; derive authority from the DB principal or
   the verified context with a platform role; do not re-use F11's GUC.
4. Optional: per-tenant roles/DSNs for a high-assurance tier (Option D), not the default.

### Phase 4 — Defense in depth

1. `FORCE ROW LEVEL SECURITY` on tenant tables (Stage 5), with owner/definer exceptions
   reviewed.
2. Per-tenant credential isolation for high-assurance tenants.
3. Penetration test: direct SQL, SQL injection, stolen session, pooled connection, migration
   role, public routes, worker, platform.
4. Threat-model review and update this document.

---

## 10. Security acceptance criteria

These are the tests that must pass before G2 can move beyond `PARTIAL`. They are written to be
executable at the DB, HTTP and migration levels.

| ID | Criterion | Level |
|---|---|---|
| AC-01 | As runtime with no context: `app.current_user_id()` and `app.current_clinic_id()` are `NULL`; all tenant tables return 0 rows; `app.is_platform_admin()` is false | DB |
| AC-02 | As runtime, setting `app.current_user_id` to a real admin/user UUID does not change AC-01; setting `app.current_clinic_id` to a real clinic UUID does not expose any tenant row | DB |
| AC-03 | As runtime, `app.assert_platform_admin()` raises `42501`; F13/F14/F15 are not executable (or return no data) | DB |
| AC-04 | As runtime, `SELECT` on `platform_admins` is denied (`42501`); `audit_isolation` does not read `platform_admins` as the caller | DB |
| AC-05 | As runtime, `app.allow_user_security_update='on'` has no effect on the guard trigger; another user's `password_hash` cannot be changed | DB |
| AC-06 | As runtime, `INSERT` into `auth_sessions`/`auth_tokens` is denied; a forged session/token cannot be used at `/auth/refresh` or `/auth/reset-password` | DB + HTTP |
| AC-07 | A legitimate Lakeside session reads Lakeside rows and is denied Sunrise rows; a legitimate Sunrise session is denied Lakeside rows; a forged clinic GUC does not change either | DB + HTTP |
| AC-08 | A legitimate clinic admin can create a staff membership; a non-admin cannot; a forged admin GUC + clinic GUC cannot create/update a membership for the attacker | DB + HTTP |
| AC-09 | A revoked/expired session proof is rejected on the next request (`401` or `42501`); an access token without a proof is rejected after the cutover | HTTP |
| AC-10 | Context does not leak across pooled connections: request A's context is not visible to request B on the same connection; a direct SQL session with a random nonce sees nothing | DB + pool |
| AC-11 | A patient session cannot read clinic-wide rows via direct SQL (`role-aware`), or the design explicitly documents and accepts the patient-role residual | DB |
| AC-12 | A valid session can establish only clinics where it has an active membership; a suspended clinic is rejected | DB |
| AC-13 | A direct SQL session cannot `INSERT`, `UPDATE`, `DELETE` or `SELECT` `app_private.request_context` (`42501`) | DB |
| AC-14 | `F1` is not executable by the tenant runtime credential; no password hash is returned to it | DB |
| AC-15 | Platform routes use the platform credential; the tenant credential cannot call F11-F15 | DB + HTTP |
| AC-16 | Public routes expose only public columns; anonymous context cannot read non-public columns | DB + HTTP |
| AC-17 | Migration upgrade/downgrade on the disposable DB restores the exact prior state; head before/after recorded; policy count 30 (or the approved change) | Migration |
| AC-18 | Focused and full test suites pass; Ruff clean on changed Python files; skipped/blocked tests recorded | CI |
| AC-19 | No credentials, SQL, exception text or session proofs leak in `/health`, `/ready` or error responses | HTTP |
| AC-20 | Context setter failures are logged without the proof/nonce; alerting exists for repeated `42501` | Ops |

**Evidence rule:** a mocked test is not evidence for a DB trust boundary. AC-01–AC-16 require
the real runtime role against the disposable PostgreSQL instance. AC-17–AC-20 can be
unit/integration.

---

## 11. Open questions and risks

### 11.1 Decisions required

| # | Question | Owner | Impact |
|---|---|---|---|
| Q1 | Approve a new `app_private` schema/table and definer functions (schema change) | Security + Architecture | Blocks Phase 1 |
| Q2 | Approve new LOGIN roles/DSNs (`clinicflow_auth`, `clinicflow_platform`, `clinicflow_worker`) | Security + Platform | Blocks Phase 0.2–0.3 |
| Q3 | Phase 1 proof: `auth_sessions.id` (no schema change) or a dedicated 256-bit `context_token_hash` (schema change)? | Security + Architecture | Recommend dedicated token; `sid` is an interim |
| Q4 | Role-aware policies: which roles may use clinic-wide context? Which tables need patient/doctor self-access? | Product + Security | Blocks Phase 2 |
| Q5 | Public routes: definer projections vs a public role/context? | Product + Security | Blocks Phase 3 |
| Q6 | PgBouncer mode: confirm session/transaction pooling; statement pooling is unsupported | Platform | Blocks deployment |
| Q7 | Access-token cutover: force re-login, or dual-accept for a window? | Product | Rollout |
| Q8 | Do we keep the legacy `app.current_*` GUC names for monitoring/compatibility, or remove the writes entirely? | Architecture | Cleanup |
| Q9 | How are auth-session/token creation functions owned and granted (auth role only)? | Security | Phase 0.6 |
| Q10 | Is `FORCE RLS` (Stage 5) in scope for the same release? | Architecture | Phase 4 |

### 11.2 Risks

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | A definer bug in the context setter/getter is a total compromise | Low | Critical | Minimal function bodies; pinned `search_path`; parameterised SQL; independent review; negative tests; no dynamic SQL |
| R2 | The context table becomes a new high-value target | Medium | High | No runtime grants; owner-only; RLS enabled; audit DDL; monitor |
| R3 | Nonce leakage (logs, error messages) enables context-row reuse | Low | High | Never log the nonce/proof; short TTL; delete at request end; redact SQL errors |
| R4 | PgBouncer statement pooling splits setter/getter across backends | Medium | High | Require session/transaction pooling; startup check; document |
| R5 | `pg_backend_pid()` reuse + stale rows | Low | Medium | Nonce uniqueness; TTL; sweep; fail closed on expiration |
| R6 | Performance: one extra round trip per transaction | Medium | Medium | Measure; cache within a transaction; prepared statements; capacity plan |
| R7 | Role-aware policies break legitimate patient/doctor flows | Medium | High | Full endpoint matrix; staged rollout; feature flag |
| R8 | Public routes leak non-public columns | Medium | High | Projection functions; column grants; tests |
| R9 | App/DB version skew during cutover | Medium | Medium | Deploy DB first; dual-accept window; force re-login; rollback plan |
| R10 | Emergency rollback reintroduces GUC forgery | Medium | Critical | Prefer roll-forward; document the risk; restrict rollback authority |
| R11 | The app still holds all credentials; app compromise is total | Medium | Critical | Least privilege; secret manager; rotation; SAST/DAST; WAF; monitoring |
| R12 | F1 hash oracle remains if the auth split is deferred | High | High | Make 0.3 a Phase 0 gate; do not ship Phase 1 without it |
| R13 | A patient account can establish clinic context and read clinic-wide data | High | High | Phase 2 role-aware context; or explicitly accept/document |
| R14 | Test harness still sets GUCs, giving false confidence | High | Medium | Replace `_set_context` with the setter; add a test that a forged GUC is ignored |
| R15 | `clinicflow_definer` owns the context table and functions; a migration/ownership mistake breaks the boundary | Low | Critical | Migration pre-flight asserts owner/prosecdef/search_path; no `CREATE` for runtime; review |
| R16 | The context store is added but legacy GUC writes remain in code | Medium | High | Grep gate: no `current_setting('app.current_user_id')`/`set_user_context` in production paths; test |

### 11.3 Residual risks after the recommended design

Even if all phases land:

- A compromised app process or SQL injection in an app session can act as any user the app
  serves.
- A stolen session proof is a session; sender-constrained tokens are future work.
- A patient membership is a tenant membership unless Phase 2 role-aware policies land.
- Public routes need an independent projection design.
- Superuser/migration/definer compromise is out of scope.
- `FORCE RLS` and per-tenant credentials are defense-in-depth, not part of the core fix.

**G2 remains `PARTIAL` until the Phase 1/2 acceptance criteria are executed against the real
runtime role, not mocked.**

---

## 12. Appendix — evidence and inspection record

### 12.1 Executed read-only probes

All probes ran as `clinicflow_rls_runtime` against `clinicflow_rls_test` at
`127.0.0.1:55432`, inside `BEGIN READ ONLY` / `ROLLBACK`.

```text
-- Baseline
baseline_user=NULL
baseline_admin=false
baseline_patients=0

-- Platform identity forgery
forged_admin=true
assert_passed                 (app.assert_platform_admin() did not raise)
admin_rows=1
audit_rows=4                  (only rows where actor_user_id = forged id)
overview_clinics=2
stats_row=1
clinics_table_rows=0

-- Clinic-only tenant forgery (no user id)
patients_no_user=24
appointments_no_user=160
invoices_no_user=160
doctors_no_user=2
clinics_no_user=0

-- Cross-tenant with a valid identity
lakeside_user_sunrise_ctx_patients=24
distinct_clinics_visible=1
clinic_isolation_rows=1
sunrise_user_lakeside_patients=7
sunrise_user_lakeside_appointments=59
sunrise_user_lakeside_invoices=59
sunrise_user_lakeside_doctors=2

-- Guard flag
allow_flag_before=unset
allow_flag_after=on

-- Role attributes
has_createrole=true
has_createdb=true
inherit=false
can_set_role_app=true
can_set_role_definer=false
can_select_platform_admins=true

-- Final state
head=d9c2e4b17f60
policies=30
rls_tables=26
forced_rls=0
app.current_user_id unset, app.current_clinic_id unset
```

The Docker daemon became unavailable after the final rolled-back probe. The last successful
state check is the one above.

### 12.2 Catalog queries used

```sql
SELECT rolname, rolsuper, rolbypassrls, rolcanlogin, rolcreaterole, rolcreatedb, rolinherit
FROM pg_roles WHERE rolname IN (...);

SELECT r.rolname AS member, g.rolname AS granted_role,
       m.inherit_option, m.admin_option
FROM pg_auth_members m
JOIN pg_roles r ON r.oid = m.member
JOIN pg_roles g ON g.oid = m.roleid;

SELECT p.proname, r.rolname AS owner, p.prosecdef, p.proconfig
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
JOIN pg_roles r ON r.oid = p.proowner
WHERE n.nspname = 'app';

SELECT p.proname,
       has_function_privilege('clinicflow_rls_runtime', p.oid, 'EXECUTE') AS runtime_exec,
       has_function_privilege('clinicflow_app', p.oid, 'EXECUTE') AS app_exec
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'app';

SELECT tablename, policyname, cmd
FROM pg_policies WHERE schemaname = 'public'
ORDER BY tablename, policyname;

SELECT table_name,
       string_agg(privilege_type, ', ' ORDER BY privilege_type)
FROM information_schema.role_table_grants
WHERE grantee = 'clinicflow_app' AND table_schema = 'public'
GROUP BY table_name ORDER BY table_name;
```

### 12.3 Files inspected

Application:

- `backend/app/db/session.py`
- `backend/app/db/rls.py`
- `backend/app/api/deps.py`
- `backend/app/api/v1/auth.py`
- `backend/app/api/v1/platform.py`
- `backend/app/api/v1/clinic.py` (partial)
- `backend/app/core/security.py`
- `backend/app/core/config.py` (partial)
- `backend/app/core/rls_middleware.py`
- `backend/app/main.py`
- `backend/app/services/auth.py`
- `backend/app/services/tenancy.py`
- `backend/app/services/patients.py` (partial)
- `backend/app/worker.py`

Migrations:

- `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py`
- `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`
- `backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py`
- `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py`

Tests (inspected, **not run**):

- `backend/tests/test_authorization_escalation.py`
- `backend/tests/test_request_context.py`
- `backend/tests/test_stage4_functions.py`
- `backend/tests/test_stage4_http.py` (grep)
- `backend/tests/conftest.py` (partial)

Security/roadmap documents:

- `docs/security/STAGE4B_READINESS_REVIEW.md`
- `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md`
- `docs/security/STAGE4_SECURITY_REMEDIATION.md`
- `docs/security/STAGE4_SECURITY_REMEDIATION_DESIGN.md`
- `docs/security/RLS_HARDENING_DESIGN.md`
- `docs/security/NEGATIVE_CROSS_TENANT_RESULTS.md`
- `docs/security/STAGE2_SELF_ESCALATION_AUDIT.md`
- `docs/roadmap/CLINICFLOW_STATUS.md` (grep)
- `docs/PHASE1_SECURITY_FOUNDATION.md` (grep)
- `docs/PHASE2_1B_ENDPOINT_COVERAGE.md` (grep)
- `docs/PHASE2_1C_DATABASE_ROLES.md` (grep)
- `docs/audit/DB_MIGRATIONS_AUDIT.md` (grep)

### 12.4 Tests run

**No `pytest` tests were run.** The disposable DB was not dropped or recreated. The only
execution was the read-only SQL probes above. The write-path scenarios (A4–A7) are code-read
and were not executed.

### 12.5 State-change confirmation

- No application file was edited.
- No migration was created or applied.
- No RLS policy was altered.
- No role, membership, grant, ownership or `SECURITY DEFINER` function was modified.
- No database setting was changed.
- No production or shared database was accessed.
- No commit, push or deployment was made.
- The only file created by this task is this document.

---

## 13. References

- `docs/security/STAGE4B_READINESS_REVIEW.md` §5 — platform authorization trust boundary;
  the original C1–C9 findings and the "BLOCKED at the database trust boundary" verdict.
- `docs/security/STAGE4_SECURITY_REMEDIATION_DESIGN.md` §4.2 — SR-02a/SR-02b options.
- `docs/security/RLS_HARDENING_DESIGN.md` §5 — threat model and design principles
  ("RLS is a backstop", "only a validated principal may set context", "fail closed").
- `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md` §§3–7 — trust boundaries,
  definer rules, F1/F11/F12 design.
- `docs/security/STAGE2_SELF_ESCALATION_AUDIT.md` — the Stage 2 self-escalation fix that the
  forged GUC bypasses.
- `docs/security/NEGATIVE_CROSS_TENANT_RESULTS.md` — prior cross-tenant evidence.
- `docs/security/STAGE4_SECURITY_REMEDIATION.md` — SR-01/SR-02 status and the G2 `PARTIAL`
  record.
- `docs/roadmap/CLINICFLOW_STATUS.md` — live tracker; G2 remains `PARTIAL`.

---

**Bottom line:** the database is not currently an authorization boundary; it is a
GUC-interpreting data store. The fix is not a better GUC, a bigger `SECURITY DEFINER`
function, or a policy tweak. It is to give the database a proof it can verify, store the
verified context where the caller cannot write it, and stop giving one credential the keys to
auth, tenant and platform. Phase 0 can be done without the context store; Phase 1 is the
actual SR-02 fix; Phase 2 is required before claiming the database enforces roles as well as
tenants.
