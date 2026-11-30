# SR-02 Phase 0, Slice 0.8B — Final Security Design Closure and Phase 1 Readiness Gate

**Status:** **COMPLETE** (design validation, source inspection and documentation only).
**Date:** 2026-11-04
**Authorisation:** Phase 0.8B mission (owner-approved execution brief).
**Type:** Security design closure. **No application code, migration, schema, role, grant, policy,
function, credential, environment, database, test or deployment change was performed in this slice.**
**Gate:** G2 remains **`PARTIAL`**.
**Migration head under review:** `d2e4f7a1b903` (SR-02 Phase 0.6). No migration was executed,
created, changed or rolled back in this slice.
**Predecessor:** `docs/security/SR02_PHASE0_SLICE_0_08A.md` (verdict
`DECISIONS READY FOR OWNER APPROVAL`, a recommendation only).

> **Classification discipline.** Every claim in this document is classified as one of:
> `VERIFIED IN SOURCE`, `DOCUMENTED ONLY`, `PROPOSED`, `NOT VERIFIED`, `NEEDS CLARIFICATION`,
> `NEEDS OWNER DECISION`, or `BLOCKER`. A proposal in this document is **not** an owner approval.
> The earlier reports (Phase 0.8 and 0.8A) are preserved as historical records; this document
> corrects them where the actual source shows a different or unsafe position.

---

## §1 Executive summary

### 1.1 Outcome

Phase 0.8A produced a coherent design direction, but a line-by-line comparison against the actual
tree found several places where the specification is **not implementation-safe as written**. The
most serious are:

1. **Q3 storage is ambiguous and unsafe.** `auth_sessions.token_hash` is the **refresh-token** hash
   (`backend/app/models/identity.py:34-49`; `backend/app/services/auth.py:65-97`). It must not be
   reused as a context proof. A dedicated table is required.
2. **Login/refresh bootstrap is unspecified.** Today the access token carries only `sub`
   (`backend/app/core/security.py:37-48`), and `get_token_identity` trusts the JWT alone
   (`backend/app/api/deps.py:30-49`). A proof-bearing token needs a defined, ordered bootstrap.
3. **Public context is unspecified.** Anonymous routes still set a caller-settable clinic GUC
   (`backend/app/services/tenancy.py:87-125`). A trusted public setter is required.
4. **Cleanup is not credible by itself.** A committed context row survives application crashes;
   `end_request_context` plus TTL alone leaves a PID-reuse window. Per-backend delete-before-insert
   plus `backend_start` plus TTL closes it.
5. **N7 is a live account-takeover path.** The runtime retains `SELECT` on `auth_sessions`
   (`backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:95`; only `INSERT`/`UPDATE`/
   `DELETE` were revoked later) and F7 accepts the stored hash as the old credential
   (`backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:129-205`;
   `backend/app/services/auth.py:194-235`). A runtime SQL injection can read a victim's refresh
   hash, call F7, and mint a valid refresh token.
6. **Proof/parameters can reach logs.** The unhandled-error handler logs the exception
   (`backend/app/main.py:145-157`), and the engines do not set `hide_parameters=True`
   (`backend/app/db/session.py:12-20,123-130,199-206`).

These are design and privilege-boundary gaps, not reasons to abandon the architecture. Each has a
concrete correction in this document. The corrections are **proposals** and require owner approval.

### 1.2 What is already sound

- The Phase 0 containment is real and verified in the tree: F1 is auth-only; F7/F8/F9 are
  `SECURITY DEFINER`; runtime `INSERT`/`UPDATE`/`DELETE` on `auth_sessions` is revoked; the guard
  flag is not sufficient for the runtime principal; `platform_admins` read is revoked; the audit
  policy no longer reads `platform_admins` as the caller.
- The existing RLS policy set is fail-closed on `NULL` identity (`... IS NOT NULL` predicates) and
  is a usable foundation for a trusted getter.
- The definer role is `NOLOGIN`, `NOSUPERUSER`, `BYPASSRLS`, `NOINHERIT` and owns the privileged
  functions (`backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:597-610`).

### 1.3 Verdict summary

The design direction is sound, but the 0.8A specification cannot be handed to implementation
unchanged. Q3 storage, login bootstrap, public context, cleanup, the N7 privilege path, cutover
mechanics and the new owner decisions are **not settled**. The verdict is therefore
**`NEEDS ADDITIONAL DESIGN WORK`** (§18). This is a design-gate verdict, not a production-readiness
claim.

---

## §2 Source inspection evidence table

The table below separates facts observed in the current tree from statements in prior reports.
`VERIFIED IN SOURCE` means the cited file/line was read in this slice. `DOCUMENTED ONLY` means a
prior report says it but the source does not (or no longer) support it as written. `PROPOSED` means
this document recommends it. No database connection was made; DB-state facts are `DOCUMENTED ONLY`
from the tracker and prior reports.

| Finding | Actual source | Current behavior | Security implication | Proposed correction |
|---|---|---|---|---|
| Access token has no session or context binding | `VERIFIED IN SOURCE` — `backend/app/core/security.py:37-48` | Payload is only `sub`, `type`, `iat`, `exp`, `jti`. No `sid`, no `ctx`, no version claim. | A valid signature is sufficient for `get_token_identity`; revocation and logout are not checked at request time. There is no proof to bind the token to a live session. | Issue versioned tokens with `ver=2`, `sid`, `ctx`; require the proof at the dependency boundary. |
| Token identity is JWT-only | `VERIFIED IN SOURCE` — `backend/app/api/deps.py:30-49`; `backend/app/services/auth.py:328-332` | `get_token_identity` decodes the JWT and returns `sub`; `user_by_id` checks only `is_active`. | A revoked session, a deleted session or a rotated proof is still accepted until the access token expires. | Resolve identity through `app.begin_request_context` against the live session and context row; treat the JWT `sub` as a tamper check, not authority. |
| `auth_sessions.token_hash` is the refresh-token hash, not a context proof | `VERIFIED IN SOURCE` — `backend/app/models/identity.py:34-49`; `backend/app/services/auth.py:78-97`; `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:72-121` | `create_session` hashes the refresh token with `hash_token` and passes it to F9 as `p_token_hash`; the column is `UNIQUE NOT NULL`. | 0.8A §4.2(6) ("match it to a live session row (`token_hash`)") would make the refresh credential double as the context credential. Rotation/revocation semantics collide; a context-token leak could be used as a refresh token. | **Do not reuse this column.** Add `app_private.auth_session_context.context_token_hash` with a domain-separated hash. |
| F9 returns a session id, but the application discards it | `VERIFIED IN SOURCE` — `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:80,115-119`; `backend/app/services/auth.py:65-97` | `auth_create_session` returns `uuid`; `create_session` ignores the result and returns only the raw refresh token. | The application cannot put `sid` in the access token, cannot associate a context row with the session, and cannot clean up an orphan session. | Capture the returned id; return `(refresh_token, context_token, session_id)` from the service. |
| F7 returns only `(user_id, status)` | `VERIFIED IN SOURCE` — `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:129-205`; `backend/app/services/auth.py:194-235` | Refresh rotation inserts a new session but does not return its id; the app has no new `sid`/context token. | Every refresh would issue a token that cannot be bound to the new session, or the old proof would have to be reused across sessions. | F7 v2 returns `(user_id, status, new_session_id)`; refresh issues a new context token and access token. |
| F2/F7/F8/F9 are runtime-executable | `VERIFIED IN SOURCE` — `backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py:16-21,220-230`; `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:586-590` | F2, F7 and F8 stay on `clinicflow_app`; F9 is granted to `clinicflow_auth` but the runtime inherits `clinicflow_app` for the rest. | A runtime SQL injection can call F7 with a stolen refresh hash and mint a token; F7/F8/F9 are part of the credential lifecycle, not tenant work. | Move F2/F7/F8/F9 to `clinicflow_auth` only; `REVOKE EXECUTE` from `clinicflow_app`/runtime; keep old functions until cutover (§14 Slice 4). |
| Runtime retains `SELECT` on `auth_sessions` | `VERIFIED IN SOURCE` — `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:95`; `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:242`; `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:747` | `GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES` remains; only `INSERT`, `UPDATE` and `DELETE` were later revoked. | Combined with N7/GUC forgery, a runtime SQL injection can read any user's `token_hash`, then call F7. This is an account-takeover path. | `REVOKE SELECT ON public.auth_sessions FROM clinicflow_app` (and runtime explicitly) at cutover; keep F7/F9 provider access definer-only. |
| `session_isolation` is GUC-scoped `FOR ALL` | `VERIFIED IN SOURCE` — `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:482-489` | `USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL)`. | The policy is only as trustworthy as the getter. Today the getter is caller-settable, so the policy cannot protect the refresh hashes by itself. | Do not rely on `session_isolation` for the auth tables; revoke the table privilege and improve the getter. |
| Legacy getters are caller-settable and not hardened | `VERIFIED IN SOURCE` — `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py:25-38` | `LANGUAGE SQL STABLE`, `SECURITY INVOKER`, no pinned `search_path`, reads `current_setting('app.current_user_id'/'app.current_clinic_id')`. | Any caller can set the GUC; the getter treats it as authority. This is the root cause identified in the architecture. | Re-point canonical getters to `app_private.request_context`; `SECURITY DEFINER`, pinned `search_path`, fully qualified, fail closed, no GUC fallback. |
| Runtime holds direct tenant DML | `VERIFIED IN SOURCE` — `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:95`; `backend/app/db/session.py:250-269` | `clinicflow_app` has `SELECT, INSERT, UPDATE, DELETE` on all public tables; the runtime inherits through membership. Context is a GUC. | A forged GUC converts ordinary DML into cross-tenant read/write. The DB is not an authorization boundary. | Trusted setters + getters for identity; preserve RLS; remove reliance on caller-set identity. |
| `resolve_clinic` validates membership in application code, then sets a GUC | `VERIFIED IN SOURCE` — `backend/app/services/tenancy.py:128-178` (sets at line 149) | The membership query runs under the user context; after the check, the URL clinic id is written to `app.current_clinic_id`. | The check is bypassable by SQL injection or a forged GUC; the database does not re-validate membership when the clinic context is set. | `app.begin_clinic_context(clinic_id, nonce)` re-validates active membership from the ledger user inside a definer function. |
| Anonymous/public routes use a caller-set clinic GUC | `VERIFIED IN SOURCE` — `backend/app/services/tenancy.py:87-125`; `backend/app/api/deps.py:88-95` | `get_db`/`get_anonymous_request_db` have no context; `get_public_clinic` calls F10b and then `set_clinic_context`. | A caller can set the clinic GUC before the public query; public child reads are not bound to the resolved clinic. | `app.begin_public_context(clinic_id, nonce)` validates an active clinic and writes `context_kind='public'` with `user_id NULL`. |
| `get_request_db` writes the user GUC from the JWT subject before the first query | `VERIFIED IN SOURCE` — `backend/app/api/deps.py:52-65`; `backend/app/db/session.py:293-317` | `create_request_session(identity)` calls `set_user_context`; that is the only identity source. | Identity is app-asserted; the DB cannot distinguish a legitimate assertion from an injected one. | Dependency stores `(session_id, context_token_hash)` in `session.info`; `after_begin` calls the proof setter. No GUC identity write. |
| `after_begin` replays GUCs from `session.info` | `VERIFIED IN SOURCE` — `backend/app/db/session.py:59-80` | Every new transaction re-applies `app.current_user_id` and `app.current_clinic_id` from memory. | Context survives commits by re-asserting caller-set values; there is no DB proof and no expiry. | Replay a fresh nonce + proof setter each transaction; re-establish clinic context from `session.info`. |
| Pool sizes and mode assumptions | `VERIFIED IN SOURCE` — `backend/app/db/session.py:12-20,123-130,199-206`; no PgBouncer config found in the repository | Runtime `10/20`, platform `5/10`, auth `2/3`, `READ COMMITTED`, `pool_pre_ping=True`. | The design depends on transaction/session pooling; statement pooling would split setter and getter across backends. There is no in-repo guard. | Document transaction pooling; add a per-transaction setter/getter equality check; reject statement pooling. |
| Unhandled DB errors can log SQL text/parameters | `VERIFIED IN SOURCE` — `backend/app/main.py:145-157`; `backend/app/db/session.py:12-20,123-130,199-206` | `logger.exception("unhandled error")` logs the exception; engines do not set `hide_parameters=True`. | A proof hash, nonce or SQL parameter could appear in logs or error output; N20/AC-19 would fail. | `hide_parameters=True` on every engine; sanitize dependency errors; never log raw proof/nonce. |
| `auth_tokens` DML and reset/verify remain runtime table writes | `VERIFIED IN SOURCE` — `backend/app/services/auth.py:248-315`; `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:748,896` | `create_auth_token`, `reset_password` and `verify_email` use ORM/table DML; the guard and the revoked session `UPDATE` block parts of this path. | The reset/verify path is currently blocked (B3), and the runtime still holds `auth_tokens` DML. This is a known deferred item, not closed by 0.8B. | Keep in Slice 5/B4/Phase 4b: definer functions for auth-token issue/consume and session revoke; no direct runtime DML. |
| Outbox worker has no trusted clinic context | `VERIFIED IN SOURCE` — `backend/app/worker.py:16-31`; `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:435-448` | Worker uses `SessionLocal` with no context; `outbox_isolation` requires `clinic_id = app.current_clinic_id()` and non-null. | The worker cannot see rows under RLS; worker isolation is a Phase 3 item. | Separate worker role/claim function in Slice 5/Phase 3; do not weaken the outbox policy. |
| Guard flag is still a legacy assertion | `VERIFIED IN SOURCE` — `backend/alembic/versions/f7a1c9d2e480_sr02_phase0_05_guard_principal_gate.py:106-148` | `app.allow_user_security_update='on'` is honoured only when `session_user='clinicflow_auth'`; the trigger is `SECURITY INVOKER`. | The runtime cannot use the flag (good), but the flag remains a second authorization mechanism and blocks a clean context-only design. | Replace with `app.current_security_update_allowed()` from the ledger; keep the auth-only interim until B3/Phase 4b. |
| Definer role attributes | `VERIFIED IN SOURCE` — `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:597-610` | `clinicflow_definer` is `NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT`, no memberships, no table ownership. | The definer is intentionally powerful; a definer bug is a total compromise (R1). | Keep the role narrow; all new objects owned by it; pinned `search_path`; independent review; AC-13/N11 tests. |
| Getter/function ownership is inconsistent | `VERIFIED IN SOURCE` — `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py:25-38` vs `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:586-590`; `backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py:47-71` | The legacy getters are migration-role-owned and `SECURITY INVOKER`; `is_active_clinic_admin` and F11-F15 are definer-owned. | Mixed ownership makes privilege review unreliable; a future migration could inadvertently grant definer authority to a caller-executed getter. | Q9 normalisation: all identity/context getters and setters owned by `clinicflow_definer`, `SECURITY DEFINER`, pinned, with explicit EXECUTE grants. |
| Tests still set legacy GUCs directly | `VERIFIED IN SOURCE` — `backend/tests/test_request_context.py:348-511`; `backend/tests/test_patient_idempotency.py:185,194`; `backend/tests/test_booking_idempotency.py:207,213` | Tests call `set_user_context`/`set_clinic_context` or `SET LOCAL app.current_*`. | The suite can pass while the forged-GUC path is open (R14); it is false confidence. | Phase 1 test harness must use proof setters and add explicit forged-GUC-inert assertions (N3/N4/N7). |
| Platform authority is still GUC-derived | `VERIFIED IN SOURCE` — `backend/app/api/deps.py:150-166`; `backend/app/services/tenancy.py:70-77`; `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:330-344` | F11/F12 read `app.current_user_id()`; the platform session sets the GUC from the JWT. | Until the getter is trusted, a forged user GUC can satisfy F11; F12/F13-F15 still need the platform credential, so the blast radius is bounded but not closed. | Trusted ledger getter + F11-F15 on the platform credential; N5/N6/AC-15. |
| 0.8A Q3 storage wording | `DOCUMENTED ONLY` — `docs/security/SR02_PHASE0_SLICE_0_08A.md` §4.2(5)-(7) | Says the token is stored "in the associated session record / context token hash column" and validated against `token_hash`. | Unsafe/ambiguous; no such context-token column exists. | Replace with the explicit `app_private.auth_session_context` DDL in §4. |
| 0.8A cleanup claim | `DOCUMENTED ONLY` — `docs/security/SR02_PHASE0_SLICE_0_08A.md` §3.2, §8 | Says cleanup is `end_request_context` + TTL + rollback. | A committed row survives a crash; TTL is a backstop, not immediate cleanup. PID reuse is only partially addressed. | Per-backend delete-before-insert, `backend_start` predicate, explicit end in `finally`, TTL sweep (§6, §8). |
| 0.8A cutover wording | `DOCUMENTED ONLY` — `docs/security/SR02_PHASE0_SLICE_0_08A.md` §9 | Says "staged cutover; force re-login; no GUF fallback" without mechanics. | The 15-minute access TTL, refresh-rotation bridge, old-token rejection and rollback semantics are unspecified. | §9 defines the exact stage sequence and the no-fallback rule. |
| 0.8A credential matrix includes a worker role | `DOCUMENTED ONLY` — `docs/security/SR02_PHASE0_SLICE_0_08A.md` §13 | Lists `clinicflow_worker` as if it exists. | No such role is created in the current migrations; the worker is Phase 3. | Mark it **PROPOSED / NOT CREATED**; exclude it from Phase 1 acceptance. |

**Evidence conclusion.** The verified facts are sufficient to write the Phase 1 design. The prior
reports are directionally correct but not authoritative where the source disagrees. No evidence in
this table was produced by executing SQL or tests.

---

## §3 Decision Q1 — Protected schema and trusted context ledger

### 3.1 Schema

```sql
CREATE SCHEMA IF NOT EXISTS app_private AUTHORIZATION clinicflow_definer;
REVOKE ALL ON SCHEMA app_private FROM PUBLIC;
-- No USAGE grant to clinicflow_app, clinicflow_rls_runtime, clinicflow_auth,
-- clinicflow_platform, or any future worker role.
```

`app_private` is owned by `clinicflow_definer`. The runtime, auth and platform credentials must not
have `USAGE` on it. `clinicflow_definer` is `BYPASSRLS`, so it can read/write the schema objects
without a policy; `FORCE RLS` is not used (§12).

### 3.2 New table `app_private.request_context`

```sql
CREATE TABLE app_private.request_context (
    backend_pid           integer     NOT NULL,
    backend_start         timestamptz NOT NULL,
    nonce                 text        NOT NULL
        CHECK (nonce ~ '^[0-9a-f]{32}$'),
    auth_session_id       uuid        NULL,
    user_id               uuid        NULL,
    clinic_id             uuid        NULL,
    membership_role       text        NULL,
    patient_id            uuid        NULL,
    doctor_id             uuid        NULL,
    context_kind          text        NOT NULL
        CHECK (context_kind IN ('user', 'clinic', 'public')),
    allow_security_update boolean     NOT NULL DEFAULT false,
    created_at            timestamptz NOT NULL DEFAULT now(),
    expires_at            timestamptz NOT NULL,
    PRIMARY KEY (backend_pid, nonce),
    CHECK (expires_at > created_at),
    CHECK (
        (context_kind = 'user'
            AND user_id IS NOT NULL
            AND auth_session_id IS NOT NULL)
        OR (context_kind = 'clinic'
            AND user_id IS NOT NULL
            AND auth_session_id IS NOT NULL
            AND clinic_id IS NOT NULL)
        OR (context_kind = 'public'
            AND user_id IS NULL
            AND auth_session_id IS NULL
            AND clinic_id IS NOT NULL)
    )
);
CREATE INDEX request_context_expiry_idx
    ON app_private.request_context (expires_at);
ALTER TABLE app_private.request_context ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_private.request_context FROM PUBLIC;
-- No policy is created: the only reader/writer is the definer-owned function set.
-- Do not FORCE RLS (the definer must remain able to maintain the ledger).
```

`backend_start` is copied from `pg_stat_activity.backend_start` for the current backend. It is the
PID-generation discriminator: a new OS process that happens to reuse a PID has a different
`backend_start`. If `pg_stat_activity.backend_start` is `NULL`, the setter and getter fail closed.

`nonce` is a 128-bit random value rendered as 32 lowercase hex characters. It is **not** a secret
and **not** an authenticator; it is the per-transaction lookup key. `context_kind` is a state
machine: `user` (authenticated, no clinic yet) → `clinic` (authenticated + validated membership) or
`public` (anonymous, active clinic only).

### 3.3 New table `app_private.auth_session_context`

```sql
CREATE TABLE app_private.auth_session_context (
    session_id           uuid        PRIMARY KEY
        REFERENCES public.auth_sessions(id) ON DELETE CASCADE,
    context_token_hash   char(64)    NOT NULL UNIQUE
        CHECK (context_token_hash ~ '^[0-9a-f]{64}$'),
    issued_at            timestamptz NOT NULL DEFAULT now(),
    expires_at           timestamptz NOT NULL,
    CHECK (expires_at > issued_at)
);
ALTER TABLE app_private.auth_session_context ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_private.auth_session_context FROM PUBLIC;
```

Required privilege for the foreign key:

```sql
GRANT REFERENCES (id) ON public.auth_sessions TO clinicflow_definer;
```

**Explicit statement about existing columns.** The database has exactly two existing `token_hash`
columns: `auth_sessions.token_hash` (the refresh-token hash) and `auth_tokens.token_hash` (the
purpose-token hash for reset/verification). **Neither is reused as the context proof.** The new
column is `app_private.auth_session_context.context_token_hash`. It is domain-separated from both:
the preimage is `"ctx:" + raw_context_token`, not the raw refresh token.

`ON DELETE CASCADE` gives immediate cleanup if a session row is ever physically deleted. Normal
revocation is an `UPDATE ... SET revoked_at`, so the setter/getter must also check
`auth_sessions.revoked_at IS NULL`; the context row may remain until TTL/cleanup.

### 3.4 Function contracts (all `SECURITY DEFINER`, owner `clinicflow_definer`)

All functions use `SET search_path = pg_catalog, public`, fully qualify every object, contain no
dynamic SQL, and have `REVOKE ALL ... FROM PUBLIC`. `EXECUTE` is granted only to the listed
principal. `STABLE` is used only where the function does not write. The setters are `VOLATILE`.

#### 3.4.1 `app.begin_request_context`

```sql
app.begin_request_context(
    p_session_id uuid,
    p_context_token_hash char(64),
    p_nonce text
) RETURNS TABLE (user_id uuid, session_id uuid)
```

Rules:

1. Reject `NULL`/empty arguments, a nonce that is not 32 lowercase hex characters, or a hash that is
   not 64 lowercase hex characters with `22023`.
2. Look up `public.auth_sessions s` joined to `app_private.auth_session_context c` on
   `c.session_id = s.id` and `public.users u` on `u.id = s.user_id`, where:
   `s.id = p_session_id`, `c.context_token_hash = p_context_token_hash`,
   `s.revoked_at IS NULL`, `s.expires_at > now()`, `c.expires_at > now()`, `u.is_active`.
3. If no row matches, raise `28000` with message `invalid or expired context` and no detail that
   contains the hash, nonce or SQL.
4. Delete **all** rows for the current `pg_backend_pid()` (this is the PID-reuse and stale-row
   cleanup; it also replaces a public context).
5. Insert one row with `backend_start = (SELECT backend_start FROM pg_stat_activity WHERE pid =
   pg_backend_pid())`, the supplied nonce, `auth_session_id = s.id`, `user_id = s.user_id`,
   `context_kind = 'user'`, `allow_security_update = false`, and
   `expires_at = now() + interval '5 minutes'`.
6. Set the transaction-local lookup GUC itself:
   `PERFORM set_config('app.context_nonce', p_nonce, true)`.
7. Return `(s.user_id, s.id)`.

The function does **not** accept a user id from the caller. The caller cannot choose the identity;
it can only present a proof that resolves to a session.

#### 3.4.2 `app.begin_clinic_context`

```sql
app.begin_clinic_context(
    p_clinic_id uuid,
    p_nonce text
) RETURNS TABLE (
    clinic_id uuid,
    membership_role text,
    patient_id uuid,
    doctor_id uuid
)
```

Rules:

1. Find the live row for `(pg_backend_pid(), backend_start, p_nonce)` with `context_kind = 'user'`
   or `'clinic'` and `expires_at > now()`. If absent, raise `28000`.
2. Take `v_user_id` from that row. Do not read `app.current_user_id()` for authority.
3. Require an active `clinic_memberships` row for `(v_user_id, p_clinic_id)`, an active clinic, and
   the role-specific profile checks (doctor active in clinic; patient active in clinic). If not,
   raise `42501`.
4. Update the same row: `clinic_id`, `membership_role`, `patient_id`, `doctor_id`,
   `context_kind = 'clinic'`, `expires_at = now() + interval '5 minutes'`.
5. Return the validated values. Do not insert a second row; one backend has at most one live
   context row.

#### 3.4.3 `app.begin_public_context`

```sql
app.begin_public_context(
    p_clinic_id uuid,
    p_nonce text
) RETURNS TABLE (clinic_id uuid)
```

Rules:

1. Reject bad nonce with `22023`.
2. Require an existing clinic with `status = 'active'`; otherwise `42501` (the route maps unknown
   and suspended to 404 without revealing which).
3. Delete all rows for the current backend; insert one row with `context_kind = 'public'`,
   `user_id NULL`, `auth_session_id NULL`, `clinic_id = p_clinic_id`,
   `expires_at = now() + interval '5 minutes'`.
4. `PERFORM set_config('app.context_nonce', p_nonce, true)`.
5. Return the clinic id.

A public context cannot be upgraded to a user context in place except by calling
`begin_request_context`, which deletes the public row first. A user context cannot be downgraded to
public except by a new `begin_public_context`.

#### 3.4.4 `app.end_request_context`

```sql
app.end_request_context() RETURNS integer
```

Deletes **all** rows for `pg_backend_pid()` and clears `app.context_nonce` with
`set_config('app.context_nonce', '', true)`. Returns the number of deleted rows. It is idempotent
and may be called by the runtime/app. It cannot touch another backend's rows. It must not raise if
the transaction is already aborted; the caller handles that and relies on rollback/TTL.

#### 3.4.5 `app.sweep_request_context`

```sql
app.sweep_request_context(p_expired_before timestamptz DEFAULT now())
RETURNS integer
```

Deletes rows with `expires_at <= p_expired_before`. Executable by `clinicflow_definer` only (not
runtime, app, auth or platform). It is a maintenance function, not an authorization path.

#### 3.4.6 Fail-closed getters

The canonical names are retained for policy compatibility, but their bodies are replaced. All are
`SECURITY DEFINER`, `STABLE`, pinned `search_path`, and **have no legacy GUC fallback**:

```sql
app.current_user_id() RETURNS uuid
app.current_clinic_id() RETURNS uuid
app.current_membership_role() RETURNS text
app.current_patient_id() RETURNS uuid
app.current_doctor_id() RETURNS uuid
app.current_security_update_allowed() RETURNS boolean
```

The shared predicate is:

```sql
SELECT rc.user_id
FROM app_private.request_context rc
WHERE rc.backend_pid = pg_backend_pid()
  AND rc.backend_start = (
      SELECT a.backend_start FROM pg_stat_activity a
      WHERE a.pid = pg_backend_pid()
  )
  AND rc.nonce = nullif(current_setting('app.context_nonce', true), '')
  AND rc.expires_at > now()
```

If any predicate is false, or the row is missing/expired, the getter returns `NULL` (or `false` for
the boolean). It never reads `app.current_user_id`, `app.current_clinic_id`, a request header, a
query parameter or a JWT claim directly. `current_clinic_id()` additionally requires
`context_kind IN ('clinic', 'public')`; `current_membership_role()`/`patient_id()`/`doctor_id()`
return `NULL` for public context.

### 3.5 Privilege model

| Principal | `USAGE` on `app_private` | Table privileges | `EXECUTE` |
|---|---|---|---|
| `clinicflow_definer` | owner | all (owner) | all functions (owner) |
| `clinicflow_app` / runtime | **no** | **none** | getters, `begin_request_context`, `begin_clinic_context`, `begin_public_context`, `end_request_context` |
| `clinicflow_auth` | **no** | **none** | none of the context functions |
| `clinicflow_platform` | **no** | **none** | none of the context functions |
| `PUBLIC` | **no** | **none** | **none** |

`begin_request_context` is runtime/app-only because it runs after F9/F7 on the runtime session.
`begin_clinic_context` and `begin_public_context` are runtime/app-only. `sweep_request_context` is
definer-only. The auth/platform credentials never need the ledger; they only need F1/F2/F7/F8/F9 and
F11-F15 respectively.

### 3.6 Why a direct SQL session cannot read or write the ledger

- No `USAGE` on `app_private`; schema-qualified references fail with `42501`.
- No table privileges; `SELECT/INSERT/UPDATE/DELETE` fail with `42501`.
- The only path is `EXECUTE` on the definer functions, and each setter validates a proof or an
  active clinic first.
- The getters expose only the current backend's derived fields, never hashes or other rows.

This is the basis for N11/AC-13.

---

## §4 Decision Q3 — Trusted proof and token lifecycle

### 4.1 Chosen design

Adopt a **dedicated 256-bit context token**, generated by the application, stored only as a
domain-separated SHA-256 hash in `app_private.auth_session_context`, bound one-to-one to a live
`auth_sessions` row, and carried in the access token as `ctx` together with `sid`.

This replaces the ambiguous 0.8A wording. It does **not** use `auth_sessions.token_hash`.

### 4.2 Token format and hashing

- Raw token: `secrets.token_urlsafe(32)` → 256 bits of randomness, URL-safe text.
- Hash function: `sha256(b"ctx:" + raw_token.encode("utf-8")).hexdigest()` → 64 lowercase hex
  characters.
- Domain separation: the `"ctx:"` prefix prevents a context token from ever matching a refresh-token
  hash or a purpose-token hash. Existing `hash_token(token)` is `sha256(token)` with no prefix and
  must **not** be used for the context token.
- Storage: `context_token_hash char(64) UNIQUE NOT NULL`; the raw token is never stored in the
  database.
- Comparison: the database compares the stored hash to the presented hash. The hash is high-entropy,
  so equality lookup is sufficient; no salt is needed and no password-style stretching is claimed.
- Honest claim: a database read compromise exposes hashes, not raw tokens. A database **write**
  compromise or definer compromise is a total compromise (R1/R2) and is not mitigated by hashing.

### 4.3 Access-token claims

```json
{
  "sub": "<user uuid>",
  "sid": "<auth_sessions.id uuid>",
  "ctx": "<raw context token>",
  "ver": 2,
  "type": "access",
  "iat": 1730000000,
  "exp": 1730000900,
  "jti": "<random>"
}
```

- `ver=2` distinguishes proof-bearing tokens from legacy tokens. A token without `ver=2`, `sid` or
  `ctx` is rejected with `401 TOKEN_CONTEXT_REQUIRED`; there is no legacy path.
- `ctx` is a bearer secret. It is inside the signed (not encrypted) JWT, so any holder of the access
  token can read it. That is the bearer model, not a leak. It must never be logged.
- `sub` is retained for compatibility and tamper detection. The dependency compares the JWT `sub`
  with the database-returned user id; a mismatch is `401`. Authorization authority comes from the
  database session, not from `sub`.

### 4.4 Login bootstrap (explicit, ordered)

The current login path calls `authenticate` (F1), then `set_user_context`, then F2, then
`create_session`, then builds the response (`backend/app/api/v1/auth.py:65-83`;
`backend/app/services/auth.py:100-160`). Phase 1 replaces the identity part as follows:

1. **F1** on the dedicated auth credential verifies the password and returns
   `(user_id, password_hash, is_active, is_verified)`. The connection is closed immediately.
   `VERIFIED IN SOURCE`: `backend/app/services/auth.py:100-160`.
2. **Generate** `raw_refresh` (existing `generate_refresh_token`) and `raw_context`
   (`secrets.token_urlsafe(32)`), and compute both hashes.
3. **F9 v2** on the auth credential creates the `auth_sessions` row **and** the
   `app_private.auth_session_context` row in one transaction; it returns `new_session_id`. It must
   not create a session without a context row, and must not create a context row without a session.
4. **Begin trusted context** on the runtime session with
   `begin_request_context(new_session_id, context_hash, nonce)`. This proves the session and
   context are live and establishes the DB identity. No `set_user_context` call is made.
5. **Load the user and memberships** through the normal RLS policies, now driven by the trusted
   getter. `accesses_for_user` uses `begin_clinic_context` per clinic and restores the original
   context after the loop (see §4.10).
6. **F2** records `last_login_at` on the auth credential (or on the same auth session before close).
   It is not a runtime table write.
7. **Issue the access token** with `sub`, `sid`, `ctx`, `ver=2`.
8. **Commit** the runtime transaction; set the refresh cookie; return the response.

Failure handling:

- If step 3 succeeds but step 4 fails, call **F8** on the auth credential with the new refresh hash
  to revoke the orphan session; then return `401`/`503` as appropriate. Never leave a live session
  with an unusable context row.
- If step 4 succeeds and step 5 fails, roll back the runtime transaction and revoke the session via
  F8. The context row is removed by the rollback (it was created in the runtime transaction) and/or
  by the FK cascade on session delete.
- If the auth credential is unavailable, fail closed with `503 AUTH_UNAVAILABLE`; never fall back to
  the runtime credential for F1/F9.
- The login path must not call `set_user_context` at all after cutover. A grep gate is part of
  Slice 4.

### 4.5 Refresh bootstrap

1. The request carries only the refresh cookie; there is no access-token identity.
2. **F7 v2** on the auth credential validates the old refresh hash, detects reuse/expiry/disabled,
   revokes the old session, creates the new `auth_sessions` row and the new
   `app_private.auth_session_context` row, and returns `(user_id, status, new_session_id)`.
3. On `status='reused'`, F7 revokes every live session for the user, including their context rows
   (cascade or explicit delete), and the endpoint returns `401 SESSION_REUSED`.
4. On `status='ok'`, the runtime calls
   `begin_request_context(new_session_id, new_context_hash, nonce)`, loads the user, builds the
   response, and issues a new access token with the new `sid`/`ctx`.
5. On any failure after rotation, revoke the new session with F8. Do not leave a rotated session
   without a context row.
6. **Legacy refresh bridge:** a pre-cutover refresh token has no `auth_session_context` row. F7 v2
   creates one during rotation (the refresh credential is still valid). This is **not** a GUC
   fallback; it is a session rotation that adds the proof. It lets users with a refresh cookie
   transition without re-entering a password. Users with only an access token must sign in again
   after the 15-minute access TTL.

### 4.6 Logout

- **F8** on the auth credential revokes the session by refresh hash (`revoked_at = now()`) and
  deletes the associated `auth_session_context` row.
- The access token remains cryptographically valid until `exp`, but the next
  `begin_request_context` sees `revoked_at IS NOT NULL` and returns `28000` → `401`. This is the
  intended immediate invalidation.
- The refresh cookie is cleared.

### 4.7 Expiry and revocation matrix

| Event | Session state | Context row | Next request |
|---|---|---|---|
| Access token `exp` reached | unchanged | unchanged | `401 TOKEN_EXPIRED` (JWT decode) |
| Session `expires_at` reached | expired | may remain until cleanup | `28000` → `401` |
| Logout (F8) | `revoked_at` set | deleted | `28000` → `401` |
| Refresh rotation (F7) | old revoked, new created | old deleted, new created | old `sid`/`ctx` → `28000`; new works |
| Refresh reuse detected | all user sessions revoked | deleted | `401 SESSION_REUSED` |
| User deactivated | `users.is_active=false` | may remain | `28000` → `401` |
| Membership revoked | user context valid | clinic context fails | `42501` → `403` |
| Password reset | all sessions revoked | deleted | `401` |
| Context row expired (5 min) | unchanged | stale | `28000`; `after_begin` re-establishes on the next transaction |
| Process crash after commit | unchanged | stale until TTL/next setter | next setter deletes it; getter fails closed until then |

### 4.8 Rotation and replay semantics (honest)

- **Same proof, same session, new transaction:** allowed. This is the legitimate holder; a new nonce
  is generated and a new ledger row is written.
- **Same proof, different connection:** allowed if the session is live. This is bearer semantics.
  Nonce uniqueness prevents context-row confusion, not proof theft. A stolen access token is an
  impersonation until expiry/revocation.
- **Same proof after logout/rotation/deactivation:** rejected by the session state.
- **Same proof, different clinic:** the clinic setter validates membership per clinic; a proof
  cannot add a clinic the user is not a member of.
- **Replay after the access TTL:** rejected by JWT `exp`.
- **Sender-constrained proof (DPoP/mTLS):** **deferred to Slice 5**; not claimed in Phase 1.

### 4.9 Proof material in logs/errors/traces

- Never log `ctx`, the context hash, the nonce, the refresh token or the authorization header.
- `hide_parameters=True` on every engine.
- Dependency errors map SQLSTATE to fixed HTTP codes without echoing SQL:
  `28000 → 401`, `42501 → 403`, `22023 → 400`, `57014 → 503`, other DB errors → sanitized `500`.
- The unhandled handler logs the exception class and correlation id, not the SQL text/parameters.
- N20/AC-19 are mandatory tests for this.

### 4.10 `accesses_for_user` context restoration

`accesses_for_user` currently loops over clinics and calls `set_clinic_context` per clinic
(`backend/app/services/tenancy.py:181-224`). Under the ledger it must call `begin_clinic_context`
per clinic. After the loop it must restore the request's original context (or call
`end_request_context` and re-establish the original user/clinic) so that a later query in the same
request cannot inherit the last clinic in the list. This is a correctness requirement, not an
optional cleanup.

### 4.11 What is deliberately not claimed

- The design does **not** make a stolen access token harmless; it is a bearer credential.
- The design does **not** protect against a compromised application process or SQL injection in an
  application session; that session can act as the users it serves (R11).
- The design does **not** make the context hash a password hash; it is a high-entropy lookup hash.
- The design does **not** prevent replay within a live session; it prevents replay after
  revocation/rotation and prevents cross-backend context confusion.

---

## §5 Technical analysis — backend PID reuse

### 5.1 Threat

`pg_backend_pid()` is an OS process id. After a backend exits, the OS may reuse the number for a new
backend. A stale `request_context` row for the old PID could be matched by a new backend if the
nonce were reused or guessed.

### 5.2 Controls

| Control | Effect |
|---|---|
| Fresh 128-bit nonce per transaction (`secrets.token_hex(16)`) | The PK `(backend_pid, nonce)` cannot match an old row except with negligible probability (2^-128 per attempt). |
| Delete all rows for `pg_backend_pid()` before every insert | A new context on the reused PID removes the old row before it can be read. |
| `backend_start` column + `pg_stat_activity.backend_start` predicate | A new backend has a different start timestamp; an old row cannot match even if the PID and nonce were somehow reused. If `backend_start` is `NULL`, the getter returns `NULL` (fail closed). |
| `expires_at > now()` in every getter | Expired rows are inert even if cleanup is delayed. |
| `end_request_context()` in the request `finally` | Deletes the row at the end of a normal request. |
| `sweep_request_context()` maintenance | Removes expired rows if a process died before cleanup. |
| Single row per backend (`PRIMARY KEY`, delete-before-insert) | There is no set of rows to confuse; the latest context wins. |

### 5.3 Residual

- A malicious actor who can write `app_private` can forge a row; no runtime/auth/platform role has
  that privilege. A definer bug is R1 (total).
- A malicious actor on the same backend can read the current context via the getters; that actor is
  already inside the application session and can act as the current user (R11).
- `pg_stat_activity.backend_start` availability depends on `track_activities`; if it is off/`NULL`,
  the design fails closed rather than opens.
- The TTL is a backstop, not the primary cleanup. The primary cleanup is delete-before-insert and
  the explicit end call.

**Conclusion:** PID reuse is not an unresolved ambiguity. It is addressed structurally, with a
documented residual limited to definer/application compromise.

---

## §6 Technical analysis — proof replay

| # | Attack / operation | Expected behaviour | Enforcing mechanism | Honest limitation |
|---|---|---|---|---|
| R1 | Reuse the same access token in a new transaction | Allowed | Live session + valid proof; new nonce | Bearer; this is normal use |
| R2 | Reuse the same access token on another connection | Allowed while the session is live | Session/context row; per-backend context | A stolen token is impersonation until expiry/revocation |
| R3 | Reuse after logout | `401` | F8 sets `revoked_at`; setter checks it | Access token remains signed but unusable |
| R4 | Reuse after refresh rotation | `401` for the old `sid`/`ctx` | Old session revoked; old context row deleted | The new token works |
| R5 | Reuse after refresh-token reuse detection | `401`; all user sessions revoked | F7 family revoke | None beyond bearer |
| R6 | Reuse after user deactivation | `401` | `users.is_active` in the setter | Existing access token is rejected at the setter |
| R7 | Use a proof for a clinic the user is not in | `403` | `begin_clinic_context` membership check | None |
| R8 | Use a proof for a suspended clinic | `403`/`404` on public | Active-clinic check | None |
| R9 | Use a random/forged `ctx` with a valid `sid` | `401` | Hash match in `auth_session_context` | High-entropy token; no guessing |
| R10 | Use a valid `ctx` with a different `sid` | `401` | Composite lookup `(sid, hash)` | None |
| R11 | Replay a nonce from another backend | No context (`NULL`/0 rows) | `backend_pid = pg_backend_pid()` | The nonce is not authority |
| R12 | Set `app.context_nonce` to a guessed value | No context | PK + backend PID + `backend_start` + TTL | Nonce is a lookup key, not a secret |
| R13 | Replay within the 15-minute access TTL | Allowed if session live | Bearer semantics | Documented residual; sender constraints deferred |
| R14 | Capture the proof from logs | Must be impossible | `hide_parameters=True`; no proof logging; N20 | Log pipeline must be reviewed operationally |

**Conclusion:** replay after revocation/rotation is closed; replay within a live session is bearer
behaviour and is explicitly accepted. There is no claim of replay-proof tokens in Phase 1.

---

## §7 Technical analysis — transaction lifecycle and cleanup

### 7.1 Lifecycle

| Step | Component | Action | Transaction state |
|---|---|---|---|
| 1 | Dependency | Create `Session`; store `trusted_context = {session_id, context_hash, clinic_id?}` in `session.info` | No transaction yet |
| 2 | First query / dependency | `after_begin` generates a fresh nonce, calls `begin_request_context(...)`, which sets `app.context_nonce` and writes the ledger row | Transaction open |
| 3 | `resolve_clinic` | Calls `begin_clinic_context(...)`; updates the same row to `context_kind='clinic'` | Same transaction |
| 4 | Route queries | RLS policies call the getters; getters read the row by `(pid, backend_start, nonce)` | Same transaction |
| 5a | Commit | Context row is committed; `after_begin` on the next transaction writes a fresh nonce and replaces it | New transaction |
| 5b | Rollback | Context row insert/update is rolled back; no row remains | Transaction closed |
| 6 | Dependency `finally` | `end_request_context()` deletes all rows for the backend and clears the nonce | Short cleanup transaction |
| 7 | Pool check-in | `db.close()`; explicit rollback if still open | Connection returned |
| 8 | Maintenance | `sweep_request_context()` removes expired rows | Separate maintenance |

### 7.2 Failure cases

| Failure | What happens | Cleanup |
|---|---|---|
| Exception before commit | Transaction rollback removes the row | `finally` calls `end_request_context` (best effort) |
| Exception after commit | Row is committed | `finally` deletes it; if the process dies, TTL + next setter |
| Request cancellation | Dependency `finally` runs where possible | End cleanup; TTL backstop |
| Process kill / container crash | Row may persist | TTL (5 min) + next setter delete-before-insert + sweep |
| Connection drop | Server aborts the transaction; uncommitted row is gone | Committed row: TTL/next setter |
| Pool checkout after previous request | Row may exist if cleanup failed | `after_begin` deletes it before inserting |
| Nested transaction/savepoint rollback | If the setter ran before the savepoint, the row survives; if it ran inside and the savepoint rolled back, the row is gone | Re-establish on the next transaction; getter fails closed meanwhile |
| Cleanup SQL fails because DB is down | Request may already be complete | TTL + next setter; log a sanitized warning |

### 7.3 Why this is credible

The design does not rely on the application alone:

- **Rollback** is DB-enforced for uncommitted rows.
- **Delete-before-insert** is DB-enforced on the next context write.
- **`backend_start` + TTL** make stale rows inert even if cleanup never runs.
- **Explicit end** handles the normal commit case, which rollback cannot handle.
- **Sweep** handles the crash case.

**Conclusion:** cleanup and PID reuse are specified, testable and not dependent on a single
application code path.

---

## §8 Decision Q6 — Connection pooling

### 8.1 Recommendation

**Transaction pooling is supported and recommended. Session pooling is supported. Statement
pooling is rejected.**

| Mode | Supported | Why |
|---|---|---|
| Session pooling | Yes | The setter and getter run in the same transaction/backend; session-level state is not required. |
| Transaction pooling | Yes | `after_begin` establishes the context in every transaction; `SET LOCAL`/`set_config(..., true)` is transaction-scoped; the setter and getter are in the same transaction. |
| Statement pooling | **No** | The setter and a later getter could run on different backends; the nonce/row would not match, so queries would fail closed (0 rows) — a functional outage, not a safe mode. |

### 8.2 Runtime guard

After `begin_request_context` and `begin_clinic_context`, the dependency (or the setter wrapper)
executes:

```sql
SELECT app.current_user_id(), app.current_clinic_id()
```

and compares the result with the values just established. If they do not match, the request fails
closed with `503 CONTEXT_UNAVAILABLE` (and a sanitized log). This detects statement pooling and
misconfigured proxies at runtime, not just in deployment documentation.

### 8.3 Complete lifecycle under transaction pooling

1. Checkout a runtime connection.
2. Begin transaction.
3. `after_begin`: fresh nonce; `begin_request_context`; `begin_clinic_context` if a clinic is known.
4. RLS queries.
5. Commit/rollback.
6. `end_request_context` in `finally`.
7. Check-in; connection may be reused by another request.
8. The next `after_begin` deletes any stale row for that backend before inserting the new one.

### 8.4 Operational requirements

- There is **no PgBouncer configuration in this repository** (`VERIFIED IN SOURCE`: no config file
  found). Deployment must set `pool_mode=transaction` or `session`; statement pooling is
  prohibited.
- Pool sizes are runtime `10/20`, platform `5/10`, auth `2/3` (`backend/app/db/session.py:12-20,
  123-130,199-206`). The auth pool must handle login/refresh concurrency; capacity review is
  required.
- The extra setter round trip per transaction is a performance cost; measure before/after (`R6`).
- `pool_pre_ping` may run a health query outside the request transaction; it has no context and must
  not be used for authorization.

---

## §9 Decision Q7 — Authentication cutover

### 9.1 Rule

**No legacy GUC fallback, ever.** After cutover, the only identity authority is the trusted ledger
getter. A missing/invalid proof fails closed. A proof-less access token is rejected. The application
never writes `app.current_user_id`/`app.current_clinic_id` as identity.

### 9.2 Cutover stages

| Stage | Action | User impact | Rollback |
|---|---|---|---|
| **C0 — Expand** | Apply the context-store migration: `app_private` schema/tables/functions, new trusted getters under new names, no policy change, no privilege revoke. Old app continues to use GUCs. | None | Drop the new objects; old app unaffected. |
| **C1 — Code complete** | Merge the Phase 1 application code (proof-bearing tokens, trusted setters, `after_begin`, error mapping, `hide_parameters=True`). It is **not deployed to production** yet. CI runs it against a disposable DB with the C2 cutover migration applied. | None | Revert the code branch; no production change. |
| **C2 — Verification** | Run AC-01–AC-20 / N1–N20 / P1–P15 on the disposable DB in the cutover configuration. Record pass/skip/fail. No production change. | None | Fix forward. |
| **C3 — Cutover** | Controlled maintenance window: stop old API; apply the cutover migration (re-point canonical getters/policies to the ledger, revoke old privileges, drop legacy GUC writes where possible); start the new API. Force re-authentication: tokens without `ver=2` are rejected. | Users with a refresh cookie rotate transparently; users with only an access token re-login within the 15-minute TTL. | Roll-forward preferred. Reverting the DB migration reintroduces the GUC forgery path and is a security incident. |
| **C4 — Close** | After the access TTL (15 min) and a monitoring window, verify no legacy tokens succeed, no GUC identity writes occur, and no `SELECT` on `auth_sessions` is possible from the runtime. Record evidence. | None | Roll-forward. |

### 9.3 No-fallback rules

- `REQUIRE_CONTEXT_PROOF=true` is unconditional; there is no bypass flag in production.
- If the context store or auth credential is unavailable, return `503`; do not fall back to the
  runtime credential or GUC identity.
- A proof-less token is `401 TOKEN_CONTEXT_REQUIRED`; it is not upgraded silently.
- A legacy refresh token is rotated through F7 v2 into a proof-bearing session; this is the only
  bridge and it is a session rotation, not a GUC fallback.
- Old `app.current_*` writes are removed from the application in C3. The getters ignore them even
  if a stale process writes them; the runtime guard test (N3/N4) asserts this.

### 9.4 Rolling-deploy caveat

A rolling deploy with old and new pods is unsafe unless an owner-approved dual-write expand/contract
is implemented. In the default plan, the getter flip is coordinated with the app start in a
maintenance window. If zero downtime is mandatory, the owner must approve a temporary dual-write
phase; that phase is **not** part of this design's default and must not become a permanent GUC
fallback.

### 9.5 Monitoring and abort criteria

- Count `401 TOKEN_CONTEXT_REQUIRED`, `401 TOKEN_CONTEXT_INVALID`, `42501` from context setters,
  `28000` from context setters, and `503 CONTEXT_UNAVAILABLE`.
- Abort/roll-forward if the setter failure rate exceeds the agreed threshold, if the runtime-guard
  equality check fails, or if any legacy token is accepted.
- Never lower a security control to make the cutover pass.

---

## §10 Decision Q8 — Legacy GUC inventory

### 10.1 Inventory

| GUC / setting | Set by | Read by | Current authority | Phase 1 action | Residual |
|---|---|---|---|---|---|
| `app.current_user_id` | `set_user_context` (`backend/app/db/session.py:250-258`); tests (`SET LOCAL`) | `app.current_user_id()` (`a6fc...:25-30`); `users_read_self`, `session_isolation`, `token_isolation`, `membership_*`, `notifications`, `audit_isolation` | **Yes** — caller-settable identity | Canonical getter reads the ledger; application writes removed; tests assert forged GUC is inert | A stale process may still write it; ignored by the getter |
| `app.current_clinic_id` | `set_clinic_context` (`backend/app/db/session.py:261-269`) | `app.current_clinic_id()` (`a6fc...:33-38`); clinic-scoped policies | **Yes** — caller-settable clinic | Canonical getter reads the ledger; `begin_clinic_context`/`begin_public_context` replace writes | Stale writes ignored |
| `app.allow_user_security_update` | `allow_user_security_updates` (`backend/app/db/session.py:373-404`) | Guard trigger (`f7a1...:129-132`) | Only for `session_user='clinicflow_auth'`; not for runtime | Replace with `app.current_security_update_allowed()` from the ledger; remove the GUC when B3/Phase 4b lands | Interim auth path keeps the flag until then |
| `app.context_nonce` | New setter functions (`begin_*`) | New getters | **No** — lookup key only | Transaction-local; 32 hex chars; never logged | If guessed on the same backend, it can only read the current row; PID/backend_start still bind it |
| `app.sr02_auth_password` | Migration only (`e4b7...:91-126`) | Migration only | Migration secret handling | No runtime use; keep out of the app | Migration environment only |
| Any other `app.*` GUC | None found (`VERIFIED IN SOURCE`: grep of `backend/app` and `backend/alembic`) | — | — | No new GUCs except `app.context_nonce` | — |

### 10.2 Final rule

```text
No RLS authorization decision may depend on a caller-settable identity GUC.
The only identity inputs are:
  (a) a verified access-token proof, resolved by app.begin_request_context, and
  (b) a validated membership/public clinic resolved by app.begin_clinic_context /
      app.begin_public_context.
```

`app.context_nonce` is explicitly exempt from the rule because it is a lookup key: on its own it
grants nothing; the getter also requires the backend PID, `backend_start`, a non-expired row and a
proof-derived row.

### 10.3 Grep gate

Phase 1 Slice 4 adds a test/gate that fails if production code contains:

- `set_config('app.current_user_id'` or `set_config('app.current_clinic_id'`;
- `current_setting('app.current_user_id'` or `current_setting('app.current_clinic_id'` outside the
  legacy test suite;
- `set_user_context(`/`set_clinic_context(` in request paths.

---

## §11 Decision Q9 — SECURITY DEFINER ownership matrix

### 11.1 Current state

| Function | Current owner | Current security | Current grantees | Notes |
|---|---|---|---|---|
| `app.current_user_id()` | migration/admin role | INVOKER | PUBLIC (default) | `a6fc...:25-30`; no pinned `search_path` |
| `app.current_clinic_id()` | migration/admin role | INVOKER | PUBLIC (default) | `a6fc...:33-38` |
| `app.is_active_clinic_admin(uuid)` | migration/admin role | DEFINER | `clinicflow_app` | `b4e7...:47-71`; no `ALTER OWNER` |
| `app.guard_user_security_columns()` | migration/admin role | INVOKER | trigger-only | `f7a1...`; `SECURITY INVOKER` is intentional |
| `app.auth_credential_for_login(text)` (F1) | `clinicflow_definer` | DEFINER | `clinicflow_auth` | `d9c2...`; `e4b7...` |
| `app.auth_record_login(uuid)` (F2) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Move to auth |
| `app.auth_rotate_session(...)` (F7) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Move to auth; v2 signature |
| `app.auth_revoke_session(text)` (F8) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Move to auth |
| `app.auth_create_session(...)` (F9) | `clinicflow_definer` | DEFINER | `clinicflow_auth` | v2 adds context row |
| `app.public_active_clinic_by_slug(text)` (F10) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Public projection |
| `app.public_clinic_profile(text)` (F10b) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Public projection |
| `app.public_clinic_directory()` (F10c) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Public projection |
| `app.is_platform_admin()` (F11) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Reads the trusted getter |
| `app.assert_platform_admin()` (F12) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Platform-only path; see AC-15 |
| `app.platform_clinic_overview(timestamptz)` (F13) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Move to platform only |
| `app.platform_stats(timestamptz)` (F14) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Move to platform only |
| `app.platform_set_clinic_status(uuid,text,text)` (F15) | `clinicflow_definer` | DEFINER | `clinicflow_app` | Move to platform only |

`VERIFIED IN SOURCE`: `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py:25-38`;
`backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py:47-71,157-203`;
`backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:586-590,597-610`;
`backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py:310-313`;
`backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:232-244`.

### 11.2 Proposed normalised matrix

| Function | Proposed owner | Security | `search_path` | PUBLIC EXECUTE | Grantees | Dynamic SQL | Bypasses RLS | Minimum privilege |
|---|---|---|---|---|---|---|---|---|
| `app.current_user_id()` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | ledger read |
| `app.current_clinic_id()` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | ledger read |
| `app.current_membership_role()` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | ledger read |
| `app.current_patient_id()` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | ledger read |
| `app.current_doctor_id()` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | ledger read |
| `app.current_security_update_allowed()` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | ledger read |
| `app.begin_request_context(...)` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | ledger write + auth_sessions read |
| `app.begin_clinic_context(...)` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | ledger write + membership read |
| `app.begin_public_context(...)` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | ledger write + clinic read |
| `app.end_request_context()` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | ledger delete |
| `app.sweep_request_context(...)` | `clinicflow_definer` | DEFINER | pinned | no | definer only | no | yes | ledger delete |
| `app.is_active_clinic_admin(uuid)` | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | membership read via getter |
| `app.guard_user_security_columns()` | `clinicflow_definer` | INVOKER | pinned | no | trigger | no | no | no direct table access |
| F1 (`auth_credential_for_login`) | `clinicflow_definer` | DEFINER | pinned | no | auth | no | yes | users columns |
| F2 (`auth_record_login`) | `clinicflow_definer` | DEFINER | pinned | no | auth | no | yes | users update |
| F7 (`auth_rotate_session`) | `clinicflow_definer` | DEFINER | pinned | no | auth | no | yes | auth sessions/context |
| F8 (`auth_revoke_session`) | `clinicflow_definer` | DEFINER | pinned | no | auth | no | yes | auth sessions/context |
| F9 (`auth_create_session`) | `clinicflow_definer` | DEFINER | pinned | no | auth | no | yes | auth sessions/context |
| F10/F10b/F10c | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | public projections |
| F11 | `clinicflow_definer` | DEFINER | pinned | no | app/runtime | no | yes | platform_admins read |
| F12–F15 | `clinicflow_definer` | DEFINER | pinned | no | platform | no | yes | platform operations |

### 11.3 Ownership invariants

- Every function in the matrix is owned by `clinicflow_definer` after normalisation, except the
  guard trigger function, which is `SECURITY INVOKER` and must never be switched to definer.
- No function has `EXECUTE` to `PUBLIC`.
- No function has dynamic SQL.
- Every function pins `search_path = pg_catalog, public` and fully qualifies objects.
- The migration asserts owner, `prosecdef`, `proconfig` and ACL after each change (the existing
  Phase 0.6/Stage 4 pattern).
- `clinicflow_definer` has no role memberships and no table ownership; it owns only the `app` /
  `app_private` objects and has the column grants it needs.

### 11.4 `is_active_clinic_admin` normalisation

Today it is created by the migration role without `ALTER OWNER` (`b4e7...:47-71`). Under
`FORCE RLS`/ownership changes this would be fragile. Phase 1 normalises it to
`clinicflow_definer`, keeps `SECURITY DEFINER`, pins `search_path`, and grants only
`clinicflow_app`/runtime. It must keep reading the trusted user getter, not a caller-supplied id.

---

## §12 Decision Q10 — FORCE RLS

**Decision: defer. Do not enable `FORCE ROW LEVEL SECURITY` in Phase 1.**

Reasons:

1. The root cause is caller-settable identity, not owner bypass. Trusted getters/setters close the
   root cause without FORCE RLS.
2. `clinicflow_definer` is `BYPASSRLS`; FORCE RLS affects table owners and would require a careful
   review of the migration role, seeding, and maintenance paths.
3. The current state is 0 FORCE-RLS tables (`DOCUMENTED ONLY`; not re-verified by SQL in this
   slice). Enabling it is a broad change with a high regression surface for Alembic/seeding.
4. FORCE RLS is a defence-in-depth control for a future stage, best paired with the worker role and
   the role-aware policy work (Phase 2/3), not with the Phase 1 identity cutover.

Prerequisites before revisiting: all Phase 1 tests pass; the definer ownership matrix is stable; the
migration/seeding role is documented; a disposable-DB round-trip proves that FORCE RLS does not
break maintenance. No change in 0.8B.

---

## §13 Final credential matrix

`VERIFIED IN SOURCE` for existing roles: `clinicflow_definer` (`d9c2...:597-610`),
`clinicflow_auth` (`e4b7...:288-315`), `clinicflow_app` (`ec102...:50-95`),
`clinicflow_platform` (`d3a7...`), and the runtime role membership (`ec102...:72-95`).
`PROPOSED` for the new function grants and the worker role.

| Principal | LOGIN | SUPER | BYPASSRLS | INHERIT | CREATEROLE | CREATEDB | Table access | Schema access | Function EXECUTE | Prohibited |
|---|---|---|---|---|---|---|---|---|---|---|
| `clinicflow_definer` | no | no | **yes** | no | no | no | owns `app_private`; minimum column DML on `users`, `auth_sessions`, `auth_tokens`, `clinic_memberships`, `clinics`, `doctors`, `patients`, `appointments`, `payments`, `refunds`, `services`, `notifications`, `audit_logs`, `notification_outbox` | owner of `app`, `app_private` | all owned functions | login; tenant request traffic |
| `clinicflow_rls_runtime` | yes | no | no | no | no | no | tenant DML via `clinicflow_app`; **no `auth_sessions` SELECT**; `auth_tokens` DML remains until B4 | `app` (no `app_private`) | context getters/setters/end, `is_active_clinic_admin`, F10/F10b/F10c, F11 | F1, F2, F7, F8, F9, F12–F15, `platform_admins`, `app_private`, auth table DML |
| `clinicflow_app` | no | no | no | – | no | no | policy role for tenant tables; no auth-table SELECT after cutover | `public`, `app` | runtime function set (inherited by runtime) | login; platform; context ledger |
| `clinicflow_auth` | yes | no | no | no | no | no | **none** | `app` only | F1, F2, F7, F8, F9 (v2) | tenant DML; platform; context ledger; F10–F15 |
| `clinicflow_platform` | yes | no | no | no | no | no | **none** | `app` only | F11–F15 | tenant DML; auth; context ledger |
| `clinicflow_worker` (**PROPOSED, NOT CREATED**) | yes | no | no | no | no | no | outbox claim/update only (least privilege) | `app` only | F19-claim/sweep (future) | tenant read/write; auth; context ledger |
| migration/admin role | yes | **yes** | yes | yes | yes | yes | owns public schema/tables | all | all | application request traffic |
| `clinicflow_test_admin` (disposable only) | yes | yes | yes | yes | yes | yes | all | all | all | any shared/production DB |

Additional rules:

- `clinicflow_auth` and `clinicflow_platform` have **zero table/column grants** after Phase 1
  (`e4b7...:243-259` asserts this for auth; the platform migration should assert the same).
- `clinicflow_definer` has no role memberships and no table ownership (D9c2 asserts this).
- Runtime must not hold `SELECT` on `auth_sessions` after cutover; this is the N7 closure.
- `clinicflow_worker` is not part of Phase 1; it must not be created or granted in this phase.

---

## §14 Phase 1 roadmap

Each slice is a reviewable unit. **Slice 5 requires separate scope approval.** Phase 1 is not
started by this document.

### 14.1 Slice 1 — Context-store migration (expand-only)

- **Objective:** add `app_private` schema, `request_context`, `auth_session_context`, the trusted
  getters (under new names), setters, `end_request_context`, `sweep_request_context`, and the
  necessary column grants. No policy change; no privilege revoke; no behaviour change.
- **Files:** new Alembic revision after `d2e4f7a1b903`; `backend/app/db/session.py` unchanged in this
  slice.
- **Migration scope:** `CREATE SCHEMA`, two tables, indexes, RLS enable, FKs, function creation,
  ownership, ACL, assertions. No data backfill.
- **Invariants:** old app continues to work; old GUC getters remain; new functions are unreachable
  from the old app; no `auth_sessions` privilege changes.
- **Tests:** migration upgrade/downgrade on the disposable DB; catalog assertions for owner,
  `prosecdef`, `proconfig`, ACL, no PUBLIC, no `app_private` USAGE; N11/AC-13 in the new-function
  scope.
- **Failure/rollback:** drop the new objects; old app unaffected.
- **Acceptance:** migration round-trip; head `d2e4f7a1b903` → new head recorded; no policy count
  change.
- **Owner approval:** Q1, Q3-storage, Q9 (normalisation only for the new functions; canonical
  normalisation in Slice 4).

### 14.2 Slice 2 — Trusted application context (code complete, not production-active)

- **Objective:** app issues `ver=2` tokens with `sid`/`ctx`; login/refresh bootstrap; proof setters
  in `after_begin`; trusted clinic/public context; fail-closed errors; `hide_parameters=True`;
  remove identity GUC writes from the new path.
- **Files:** `backend/app/core/security.py`, `backend/app/api/deps.py`,
  `backend/app/api/v1/auth.py`, `backend/app/services/auth.py`,
  `backend/app/services/tenancy.py`, `backend/app/db/session.py`,
  `backend/app/api/v1/public.py`, `backend/app/main.py` (error mapping), tests.
- **Migration scope:** none in this slice (the cutover migration is authored and tested here but
  applied in Slice 4).
- **Invariants:** no legacy fallback in the new path; no proof in logs; `accesses_for_user` restores
  context; `end_request_context` in `finally`; runtime guard equality check.
- **Tests:** unit tests for hashing/claims; integration tests against the disposable DB with the
  cutover migration applied in a test branch; N12–N16, P14–P15.
- **Failure/rollback:** code revert; no production change.
- **Acceptance:** focused tests pass in the cutover configuration; no production deployment.
- **Owner approval:** Q3, Q6, Q7 (mechanics), Q8, D1–D3, D7–D8.

### 14.3 Slice 3 — Security verification

- **Objective:** execute the full AC/N/P matrix on the disposable DB in the cutover configuration.
- **Files:** `backend/tests/test_sr02_trusted_context.py` (new), updates to
  `test_request_context.py`, `test_stage4_functions.py`, `test_stage4_http.py`,
  `test_authorization_escalation.py`; harness fixtures.
- **Migration scope:** none beyond applying the tested cutover migration to the disposable DB.
- **Invariants:** tests run sequentially; no concurrent pytest; the disposable guard is active; no
  test is marked passed in documentation before it runs.
- **Tests:** all AC-01–AC-20, N1–N20, P1–P15; record exact pass/skip/fail and blocked names.
- **Failure/rollback:** fix forward; do not weaken controls to pass.
- **Acceptance:** matrix has no unexplained failure; AC-18 evidence recorded; G2 may be re-assessed
  only after Slice 4.
- **Owner approval:** Q1/Q3/Q6/Q7/Q8/Q9/Q10 and the test matrix.

### 14.4 Slice 4 — Controlled cutover and privilege closure

- **Objective:** apply the cutover migration; re-point canonical getters/policies to the ledger;
  move F2/F7/F8/F9 to `clinicflow_auth`; revoke `SELECT` on `auth_sessions` from
  `clinicflow_app`/runtime; drop legacy GUC getters/setters; force re-authentication; monitor.
- **Files:** cutover Alembic revision; deployment runbook; monitoring dashboards.
- **Migration scope:** `CREATE OR REPLACE` canonical getters; policy `CREATE OR REPLACE` where
  needed; `REVOKE`/`GRANT` for F2/F7/F8/F9 and `auth_sessions`; `DROP` legacy functions after the
  new app is live; assertions.
- **Invariants:** no GUC fallback; no old token accepted after the 15-minute TTL; no runtime
  `auth_sessions` SELECT; N7 closed; F7/F9 auth-only.
- **Tests:** re-run the full matrix in production-like configuration; N3/N4/N7/N19/AC-02/AC-06/
  AC-09/AC-15/AC-17; operational log review (AC-20).
- **Failure/rollback:** roll-forward preferred; reverting reintroduces GUC forgery and is a security
  incident requiring owner authorisation.
- **Acceptance:** cutover evidence; G2 re-assessment; no production-readiness claim beyond the
  evidence.
- **Owner approval:** Q7, Q9, D4–D6, D8.

### 14.5 Slice 5 — Future work (separate scope approval required)

- **FORCE RLS** and owner/maintenance review (Q10).
- **Worker isolation**: `clinicflow_worker` role, outbox claim/sweep functions, no tenant-wide
  visibility.
- **Registration/reset/verify gaps** (B3/Phase 4b): definer functions for user creation, password
  reset, email verification, auth-token consume; remove runtime `users`/`auth_tokens` DML.
- **Auth-token privilege cleanup** (B4): remove remaining `auth_tokens` DML; token hashing/claim/
  scrub.
- **Sender-constrained proof** (DPoP/mTLS) and token binding.
- **Monitoring/alerting**: repeated `42501`/`28000`, setter latency, sweep failures, pool mode.
- **Role-aware policies** (Q4/Phase 2) and **public projections** (Q5/Phase 3) if not already
  completed.
- **Performance/capacity**: setter round-trip measurement, pool sizing.

Slice 5 is **not authorised** by Phase 0.8B.

---

## §15 Detailed acceptance-test matrix

**Execution status: `NOT RUN`.** This is a design specification. No database connection, SQL
statement, pytest process, migration or HTTP request was executed in Phase 0.8B. Every row below is
a required test, not a passed test. `G2` column: **Yes** means mandatory before G2 can move beyond
`PARTIAL`; **No** means deferred to the stated phase and requires explicit owner acceptance.

Legend for expected results: `0 rows` means the RLS predicate exposes no tenant row; `own row` means
the caller's own row only; `42501` = insufficient privilege; `28000` = invalid authorization;
`22023` = invalid parameter; `401`/`403`/`404` are HTTP statuses.

### 15.1 AC-01 – AC-20

| ID | Security objective | Required role | Preconditions | Attack / operation | Expected SQLSTATE / HTTP | Expected visible rows | Cleanup | G2 |
|---|---|---|---|---|---|---|---|---|
| AC-01 | No context means no authority | `clinicflow_rls_runtime` | Fresh connection; no setter; no legacy GUC | `SELECT app.current_user_id(), app.current_clinic_id(), app.is_platform_admin()`; count tenant tables | No error; getters `NULL`; `false` | 0 rows from every tenant table | Rollback; `end_request_context()` | Yes |
| AC-02 | Forged legacy GUCs are inert | runtime | Fresh connection | `set_config('app.current_user_id', <real admin>, true)`; `set_config('app.current_clinic_id', <real clinic>, true)`; repeat AC-01 counts | No error; getters `NULL` | 0 rows | Rollback | Yes |
| AC-03 | Platform assertion is not caller authority | runtime | No platform credential | `SELECT app.assert_platform_admin()`; call F13/F14/F15 | `42501`; F13–F15 `42501` or 0 rows | No platform data | Rollback | Yes |
| AC-04 | `platform_admins` is not caller-readable; audit policy does not read it | runtime | None | `SELECT * FROM platform_admins`; inspect `audit_isolation` definition; `SELECT` audit rows | `42501`; policy text contains no `platform_admins` | 0 platform rows | Rollback | Yes |
| AC-05 | Legacy guard flag is not enough | runtime | A victim user id | `set_config('app.allow_user_security_update','on',true)`; `UPDATE users SET password_hash=... WHERE id=:victim` | `42501` | 0 rows updated | Rollback | Yes |
| AC-06 | Auth-session/token injection is denied | runtime + HTTP | No auth credential | `INSERT INTO auth_sessions`/`auth_tokens`; then `POST /auth/refresh` with the chosen raw token | `42501`; HTTP `401` | 0 rows | Rollback; clear cookie | Yes |
| AC-07 | Tenant read isolation holds at DB and HTTP | runtime + Sunrise/Lakeside tokens | Seeded two tenants | Legitimate Sunrise reads Sunrise; reads Lakeside; forged clinic GUC reads Lakeside | HTTP `200` for own; `403` for other; DB `0 rows` for forged | Own tenant >0; other 0 | Rollback | Yes |
| AC-08 | Membership escalation is blocked | runtime + clinic admin/non-admin | Active admin and non-admin | Admin creates staff membership; non-admin attempts; forged admin/clinic GUC attempts | `201`/`200` for admin; `403` for non-admin; `42501` for forged | Only intended membership | Delete test membership | Yes |
| AC-09 | Revoked/expired proof is rejected | runtime + HTTP | Live session; then logout/rotate/expire | Use old token; call setter | `28000`; HTTP `401` | 0 rows | Revoke/rotate; clear cookie | Yes |
| AC-10 | Context does not leak across pooled connections | runtime, `pool_size=1` | Two tenants; one connection | Request A Sunrise; close; request B no setter; request C Lakeside | No error; B `NULL`; C only Lakeside | A Sunrise; B 0; C Lakeside | Rollback; end cleanup | Yes |
| AC-11 | Patient cannot read clinic-wide rows | runtime + patient context | Patient membership | `SELECT count(*) FROM patients WHERE clinic_id=:own`; other patient rows | No error; own row or 0 | Own only; no other patient | Rollback | No — Phase 2; owner must accept residual |
| AC-12 | Only active-membership clinics can be established | runtime + HTTP | Active and suspended clinics | `begin_clinic_context` for non-member/suspended; HTTP route | `42501`/`403`; public `404` | 0 rows | Rollback | Yes |
| AC-13 | Direct ledger access is denied | runtime/auth/platform | None | `SELECT/INSERT/UPDATE/DELETE app_private.request_context`; `has_schema_privilege` | `42501`; `USAGE` false | 0 rows | Rollback | Yes |
| AC-14 | F1 is not runtime-executable | runtime | None | `SELECT * FROM app.auth_credential_for_login('owner@sunrise.demo')`; `has_function_privilege` | `42501`; false | No hash | Rollback | Yes |
| AC-15 | Platform routes use the platform credential | runtime + platform + HTTP | Platform DSN configured | Platform route with platform token; same route with runtime credential | `200`/`42501` | Platform data only with platform credential | Rollback | Yes |
| AC-16 | Public routes expose only public columns | anonymous + HTTP | Active/suspended/unknown clinics | `GET /public/clinics/{slug}`; attempt non-public column read | `200` public fields; `404` for suspended/unknown; non-public read denied | Public fields only | Clear cookies | Yes |
| AC-17 | Migration round-trip is exact | migration/admin | Disposable DB | Upgrade → downgrade → upgrade; record head/policy count | No error | N/A | Disposable DB only | Yes |
| AC-18 | Focused and full suites pass; Ruff clean | CI | Disposable DB | Run the focused and full pytest suites sequentially; `ruff check` | Exit 0; no unexplained failures | N/A | Disposable DB | Yes |
| AC-19 | No secrets/SQL/proofs in errors | HTTP/ops | None | `/health`, `/ready`, failed login, failed setter; inspect response and logs | No SQL/DSN/hash/nonce/proof | N/A | Clear logs/fixtures | Yes |
| AC-20 | Setter failures are observable without leaking | ops | Monitoring enabled | Force repeated `42501`/`28000`; inspect logs/alerts | Alert fires; no proof/nonce in logs | N/A | Reset alert state | Yes |

### 15.2 N1 – N20

| ID | Security objective | Required role | Preconditions | Attack / operation | Expected SQLSTATE / HTTP | Expected visible rows | Cleanup | G2 |
|---|---|---|---|---|---|---|---|---|
| N1 | Sunrise cannot read Lakeside over HTTP | Sunrise owner token | Two tenants | `GET /api/v1/clinics/{lakeside}/patients` | `403` | No Lakeside patient id in any response | Clear client state | Yes |
| N2 | Sunrise cannot read Lakeside at SQL level | runtime + real setter | Sunrise context | `SELECT count(*) FROM patients WHERE clinic_id=:lakeside` | No error | `0` | Rollback | Yes |
| N3 | Forged clinic GUC does nothing | runtime | Fresh connection | `set_config('app.current_clinic_id', :lakeside, true)`; count patients | No error | `0` (today: >0 — expected failure before Phase 1) | Rollback | Yes |
| N4 | Forged clinic GUC does not change the getter | runtime | Fresh connection | Same as N3; `app.current_clinic_id() IS NULL` | No error | `NULL` | Rollback | Yes |
| N5 | Forged platform GUC gives no authority | runtime | A real admin UUID | Set `app.current_user_id`; `assert_platform_admin()`; F13–F15; `SELECT platform_admins` | `42501`; F13–F15 denied/0 | 0 platform rows | Rollback | Yes |
| N6 | `is_platform_admin()` is not authority | runtime | Same as N5 | Call F11; call platform data functions | F11 may be `true` until Phase 1; platform functions `42501` | 0 platform data | Rollback | Yes |
| N7 | A user cannot forge another user | runtime | Victim UUID and refresh hash | Set `app.current_user_id` to victim; `SELECT auth_sessions WHERE user_id=:victim`; `SELECT users WHERE id=:victim`; attempt F7 with a read hash | `42501` on auth_sessions/users; `0` rows; F7 `42501` | 0 victim rows | Rollback | Yes |
| N8 | A forged session row cannot be used | runtime + HTTP | None | `INSERT INTO auth_sessions (...)`; `POST /auth/refresh` with the chosen raw token | `42501`; `401` | 0 rows | Rollback; clear cookie | Yes |
| N9 | Guard flag cannot take over a password | runtime | Victim id | Set flag; `UPDATE users SET password_hash=...`; victim login with new password | `42501`; `401` | 0 rows updated | Rollback | Yes |
| N10 | Runtime cannot read password hashes | runtime | Seeded user | `SELECT * FROM app.auth_credential_for_login('owner@sunrise.demo')`; `has_function_privilege` | `42501`; false | No hash | Rollback | Yes |
| N11 | Runtime cannot read/write the context store | runtime | None | `SELECT/INSERT/UPDATE/DELETE app_private.request_context`; `has_schema_privilege` | `42501`; false | 0 rows | Rollback | Yes |
| N12 | Missing context fails closed | runtime | No setter | Getters; tenant counts | No error | `NULL`; 0 rows | Rollback | Yes |
| N13 | Wrong/expired nonce fails closed | runtime | A valid context row | `set_config('app.context_nonce', <random>, true)`; tenant counts | No error | 0 rows | Restore nonce/end | Yes |
| N14 | Revoked/expired proof is rejected | runtime + HTTP | Live session, then revoke | Next request; `begin_request_context` | `28000`; `401` | 0 rows | Revoke/clear cookie | Yes |
| N15 | Context does not cross pooled requests | runtime, `pool_size=1` | Two tenants | A Sunrise; close; B no setter; C Lakeside | No error; B `NULL`; C Lakeside | A >0; B 0; C >0; same `pg_backend_pid()` | Rollback | Yes |
| N16 | A failed transaction leaves no context | runtime | Active context | Start tx; error; rollback; count ledger rows for pid; query | No error after rollback; `42501`/0 until re-established | 0 ledger rows; 0 tenant rows | Rollback | Yes |
| N17 | Forged admin cannot escalate a membership | runtime | Victim/attacker ids | Forge admin/clinic; `INSERT INTO clinic_memberships (... 'clinic_admin' ...)` for attacker | `42501` | 0 rows | Rollback | Yes |
| N18 | Patient cannot read clinic-wide rows | runtime + patient | Patient membership | `SELECT count(*) FROM patients WHERE clinic_id=:own`; other patients | No error; own row or 0 | Own only | Rollback | No — Phase 2; owner must accept residual |
| N19 | Old proof-less tokens are rejected | HTTP | Token minted before cutover | Call a tenant route after the cutover/TTL | `401 TOKEN_CONTEXT_REQUIRED` | 0 rows | Clear token | Yes |
| N20 | Error responses leak nothing | HTTP | None | `/health`, `/ready`, failed login, failed setter; inspect body/logs | No SQL/DSN/hash/nonce/proof | N/A | Clear logs | Yes |

### 15.3 P1 – P15

| ID | Security objective | Required role | Preconditions | Operation | Expected SQLSTATE / HTTP | Expected visible rows | Cleanup | G2 |
|---|---|---|---|---|---|---|---|---|
| P1 | Normal login works | anonymous + auth | Seeded owner | `POST /auth/login` | `200`; access token; refresh cookie; `ver=2`, `sid`, `ctx` present | Own user | Clear cookie | Yes |
| P2 | Request identity drives RLS | owner token | Seeded data | `GET /auth/me`; `GET /clinics/{sunrise}/patients` | `200` | Own user; Sunrise data | Clear cookie | Yes |
| P3 | Clinic operations work | owner token | Seeded clinic | Create patient/appointment; read back | `201`/`200` | Own clinic | Delete test rows | Yes |
| P4 | Refresh rotates and reuse is detected | refresh cookie | Live session | Refresh; replay old cookie | `200` new cookie; old `401`; family revoked | Own user | Clear cookies | Yes |
| P5 | Logout revokes | refresh cookie | Live session | Logout; refresh | `200`; `401` | None | Clear cookie | Yes |
| P6 | Admin manages staff in own clinic | clinic admin / non-admin | Active membership | Create staff membership; non-admin attempt | `201`; `403` | Intended membership only | Delete test membership | Yes |
| P7 | Platform route works with the platform credential | platform + runtime | Platform DSN | Platform route with platform token; runtime token | `200`; `42501` | Platform data only | Rollback | Yes |
| P8 | Public routes work anonymously | anonymous | Active/suspended/unknown | `GET /public/clinics/{slug}` | `200` public fields; `404` | Public only | Clear cookies | Yes |
| P9 | Registration works | anonymous | None | `POST /auth/register` | `201`; `is_verified=false`; no runtime `users` INSERT | New user | Delete test user | No — Phase 4b |
| P10 | Reset/verify work | anonymous | Reset/verify token | Forgot → token; reset → login; verify | `200`; login `200`; `is_verified=true` | Own user | Delete tokens | No — Phase 4b |
| P11 | Worker processes the outbox | worker | Enqueued row | `python -m app.worker --once` | Exit 0; `sent=1` | Outbox row `sent` | Delete row | No — Phase 3 |
| P12 | Migration round-trip | migration/admin | Disposable DB | Upgrade → downgrade → upgrade; record head/policy count | No error | N/A | Disposable only | Yes |
| P13 | Pooled reuse with two tenants | runtime, `pool_size=1` | Two tenants | Same connection: Sunrise → Lakeside | No error | Sunrise count, then Lakeside count; no cross-visibility | Rollback | Yes |
| P14 | Concurrent requests do not collide | runtime + HTTP | Same user, different nonces | Two parallel requests | Both `200` | Each own context; no mix | End cleanup | Yes |
| P15 | Context setter recovers after commit | runtime | Live context | Establish; `commit()`; query again | No error | Correct tenant rows | Rollback | Yes |

**Matrix notes.**

- AC-11/N18 are Phase 2 role-aware policy work. Until they pass, G2 cannot be claimed complete;
  the owner must explicitly accept the patient-role residual (§16) if G2 is to be re-assessed
  before Phase 2.
- P9/P10 are blocked by the current registration/reset/verify gaps (B3/Phase 4b), not by the
  context design. They remain `No` for the Phase 1 G2 gate unless the owner expands scope.
- P11 is Phase 3 worker isolation; the outbox policy currently requires a clinic context
  (`ec102...:435-448`) and the worker has none (`backend/app/worker.py:16-31`).
- P12 policy count: the current documented count is **29**; the architecture document mentions 30
  (`docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md:1118`). This is `NEEDS CLARIFICATION`;
  Slice 3 must record the actual count at the head and use that as the baseline, not invent a
  number.
- No row in this matrix has been executed. `NOT RUN` is the only valid status at this point.

---

## §16 Remaining owner decisions

| ID | Decision | Why it matters | Recommended default | Blocking |
|---|---|---|---|---|
| D-Q1 | Approve `app_private` schema, `request_context`, ownership and ACLs | The ledger is the new authorization root | Approve as §3 | Phase 1 |
| D-Q3 | Approve the dedicated context token, `auth_session_context`, hash format and `sid`/`ctx` claims | Replaces the unsafe 0.8A `token_hash` wording | Approve §4 | Phase 1 |
| D-Q6 | Confirm transaction/session pooling; prohibit statement pooling | Setter/getter must share a backend | Approve §8 | Phase 1 |
| D-Q7 | Approve the cutover stages and the no-fallback rule | Prevents a silent return to GUC authority | Approve §9; maintenance window unless dual-write is separately approved | Phase 1 |
| D-Q8 | Approve the GUC inventory and the removal of identity GUC writes | Closes the root cause | Approve §10 | Phase 1 |
| D-Q9 | Approve the function ownership normalisation and F2/F7/F8/F9 move to auth | Closes N7 and makes privilege review possible | Approve §11/§14 Slice 4 | Phase 1 |
| D-Q10 | Approve FORCE RLS deferral | Avoids a broad, unnecessary change | Defer to Slice 5 | Phase 1 |
| D1 | Approve `app_private.auth_session_context` instead of `auth_sessions.token_hash` | Corrects the unsafe 0.8A storage wording | Approve §3.3/§4 | Phase 1 |
| D2 | Approve revoking `SELECT` on `auth_sessions` and moving F2/F7/F8/F9 to auth | Closes the N7 account-takeover path | Approve at Slice 4 | G2 |
| D3 | Approve the login/refresh bootstrap and orphan-session cleanup | Makes proof issuance deterministic | Approve §4.4/§4.5 | Phase 1 |
| D4 | Approve `begin_public_context` and the public-route scope | Removes the caller-set clinic GUC on anonymous routes | Approve §3.4.3 | Phase 1 |
| D5 | Approve per-backend delete, `backend_start`, TTL and sweep | Makes PID reuse/cleanup credible | Approve §5/§7 | Phase 1 |
| D6 | Approve `REQUIRE_CONTEXT_PROOF`, 401/403 mapping and 503 fail-closed | Prevents a fallback in an outage | Approve §9.3 | Phase 1 |
| D7 | Approve `hide_parameters=True` and sanitized error logging | Protects proofs/nonces | Approve §4.9 | G2 |
| D8 | Approve the rolling-deploy position (maintenance window vs dual-write) | Determines operational risk | Maintenance window, no dual-write | Phase 1 |
| D9 | Approve Q4/Q5 deferral to Phase 2/3 | Role-aware/public projection work is out of Phase 1 | Defer | Phase 1 |
| D10 | Decide whether the AC-11/N18 patient residual blocks G2 | G2 cannot be complete without either the Phase 2 work or an explicit acceptance | No G2 completion until Phase 2 or explicit owner acceptance | G2 |

**No decision in this table is approved by Phase 0.8B.** The table is the owner's checklist.

---

## §17 Residual risks

| ID | Risk | Likelihood | Impact | Mitigation in this design | Residual after Phase 1 |
|---|---|---|---|---|---|
| R1 | Definer bug in setter/getter is a total compromise | Low | Critical | Minimal bodies, pinned `search_path`, no dynamic SQL, independent review, AC-13/N11, migration assertions | A definer bug remains catastrophic |
| R2 | Context ledger is a high-value target | Medium | High | No runtime/auth/platform USAGE or DML; owner-only; RLS enabled; TTL; monitoring | A DB superuser/definer compromise is total |
| R3 | Nonce/proof leakage in logs/errors | Low | High | `hide_parameters=True`; no proof logging; N20/AC-19; sanitized errors | Log-pipeline misconfiguration remains an operational risk |
| R4 | PgBouncer statement pooling splits setter/getter | Medium | High | Runtime equality guard; deployment requirement; fail closed | Misconfiguration is still possible; the guard turns it into an outage, not a bypass |
| R5 | PID reuse + stale row | Low | Medium | Delete-before-insert, `backend_start`, fresh nonce, TTL, sweep | A definer/DB-write attacker can forge; otherwise negligible |
| R6 | Performance: extra setter round trip per transaction | Medium | Medium | Measure; cache within transaction; capacity plan | Latency/capacity cost remains |
| R7 | Role-aware policies break legitimate patient/doctor flows | Medium | High | Phase 2/Q4; explicit residual | AC-11/N18 open until Phase 2 |
| R8 | Public routes leak non-public columns | Medium | High | F10b/F10c projections, public context, AC-16 | Projection bugs remain possible |
| R9 | App/DB version skew during cutover | Medium | Medium | Expand-only Slice 1; coordinated C3; no fallback; roll-forward | A botched cutover can cause an outage |
| R10 | Emergency rollback reintroduces GUC forgery | Medium | Critical | Roll-forward preferred; rollback is a security incident | Reverting the DB migration is dangerous |
| R11 | App compromise/SQL injection is total | Medium | Critical | Least privilege, trusted context, monitoring, SAST/DAST, WAF | An app session can act as the users it serves |
| R12 | F1 hash oracle if the auth split is reverted | Low | High | F1 auth-only; AC-14 | A future migration mistake could regress it |
| R13 | Patient account reads clinic-wide data | High | High | Phase 2 role-aware policies; explicit residual | Open until Phase 2 |
| R14 | Test harness still sets GUCs | High | Medium | Slice 3 replaces the harness; forged-GUC tests | Legacy tests may remain until updated |
| R15 | Definer ownership mistake breaks the boundary | Low | Critical | Migration assertions; Q9 normalisation; review | A future migration can still err |
| R16 | Legacy GUC writes remain in code | Medium | High | Grep gate; Slice 4 removal; N3/N4 | A missed write is inert after the getter flip but is still a review failure |
| R17 | Context hash/refresh hash confusion recurs | Low | High | Domain-separated `ctx:` prefix; explicit column names; review | A future developer could reuse the wrong column |
| R18 | Auth-token/reset/verify path remains broken (B3/Phase 4b) | High | Medium | Slice 5 scope; explicit deferral | P9/P10 not available in Phase 1 |
| R19 | Worker cannot process outbox under RLS (B6/Phase 3) | High | Medium | Slice 5 worker role; explicit deferral | P11 not available in Phase 1 |
| R20 | Platform authority still partly GUC-derived until the getter flip | Medium | High | Trusted getter + F12–F15 platform credential; AC-15 | F11 semantics must be re-tested after the flip |
| R21 | Monitoring/alerting absent for repeated `42501`/`28000` | Medium | Medium | AC-20; Slice 4 dashboards | Operational maturity gap |
| R22 | Sender-constrained proof absent | Medium | High | Short access TTL, rotation, revocation | A stolen token is a session until expiry/revocation |

---

## §18 Final recommendation

### 18.1 Verdict

**`NEEDS ADDITIONAL DESIGN WORK`**

This is the only verdict consistent with the evidence:

- The 0.8A Q3 storage wording is unsafe/ambiguous and has been corrected here, but the correction
  is **not owner-approved**.
- Login/refresh bootstrap, public context, cleanup and the N7 privilege path are now specified, but
  they are **new proposals** that require owner review and a Phase 1 slice plan.
- The cutover has a concrete no-fallback design, but the maintenance-window/dual-write choice and
  the F2/F7/F8/F9 move are **owner decisions**.
- The proof replay and hashing semantics are now stated honestly, but sender-constrained proof is
  deferred and the bearer residual is real.
- No AC/N/P test has been executed; this document cannot claim readiness based on test evidence.

The design is **not** `READY FOR OWNER APPROVAL — PHASE 1` because the corrections have not been
approved and the new decisions in §16 are open. It is **not** `NOT READY — SECURITY BLOCKERS`
because every identified gap has a concrete, source-grounded correction and none requires a
fundamental redesign.

### 18.2 What would change the verdict to `READY FOR OWNER APPROVAL — PHASE 1`

1. Owner approval of D-Q1, D-Q3, D-Q6, D-Q7, D-Q8, D-Q9, D-Q10 and D1–D10.
2. Confirmation that the maintenance-window cutover (no dual-write, no GUC fallback) is acceptable,
   or an explicit approval of a bounded dual-write expand/contract.
3. Confirmation that AC-11/N18 are Phase 2 and that G2 will not be claimed complete until they pass
   or the residual is explicitly accepted.
4. Confirmation that P9/P10 (registration/reset/verify) and P11 (worker) are outside Phase 1 and do
   not block the Phase 1 gate.
5. A written instruction to start Phase 1 Slice 1.

### 18.3 Final stop point

Stop after this document and the concise tracker update.

**No application code, migration, schema, role, grant, policy, function, credential, environment,
database, test, deploy, commit or push was performed. No test was run. No production, staging or
shared database was contacted. G2 remains `PARTIAL`. Phase 1 has not started.**

**Final stop point: Phase 0.8B complete. Do not start Phase 1, Phase 0.9 or any implementation
work without separate owner authorization.**
