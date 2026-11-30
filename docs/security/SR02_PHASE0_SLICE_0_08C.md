# SR-02 Phase 0, Slice 0.8C — Final Security Blocker Resolution and Phase 1 Authorization Readiness

**Status:** **COMPLETE** (design resolution, independent source inspection and documentation only).
**Date:** 2026-11-04
**Authorisation:** Phase 0.8C mission (owner-approved execution brief).
**Type:** Final design-gate review. **No application code, migration, schema, role, grant, policy,
function, credential, environment file, database, test, deployment, commit or push was performed in
this slice.**
**Gate:** G2 remains **`PARTIAL`**.
**Migration head under review:** `d2e4f7a1b903` (SR-02 Phase 0.6). No migration was created,
executed, changed or rolled back in this slice.
**Predecessors:** `docs/security/SR02_PHASE0_SLICE_0_08.md`,
`docs/security/SR02_PHASE0_SLICE_0_08A.md`,
`docs/security/SR02_PHASE0_SLICE_0_08B.md`.
**Final verdict:** **`READY FOR OWNER APPROVAL — PHASE 1`** (recommendation only; see §14).

> **Classification discipline.** Every material claim is classified as one of:
> `VERIFIED IN SOURCE`, `DOCUMENTED ONLY`, `PROPOSED`, `NOT VERIFIED`, `NEEDS CLARIFICATION`,
> `NEEDS OWNER DECISION`, or `BLOCKER`. A proposal in this document is **not** an owner approval.
> The earlier Phase 0.8 / 0.8A / 0.8B reports are preserved as historical records. This document
> corrects them only where the actual source or the 0.8C brief requires it.
>
> **Scope discipline.** Phase 0.8C resolves **design** blockers. It does not execute the design.
> No AC-01–AC-20, N1–N20 or P1–P15 test has been run. Every matrix row below remains `NOT RUN`
> unless explicitly marked otherwise. G2 is not passed. Phase 1 is not started.

---

## §1 Executive summary

### 1.1 Mission outcome

Phase 0.8B identified six design/privilege gaps and left ten implementation decisions
(`D1`–`D10`) and seven programme decisions (`D-Q1`, `D-Q3`, `D-Q6`–`D-Q10`) open. Phase 0.8C
independently re-read the relevant source and resolves every Phase 1 design blocker. The remaining
open items are **owner approvals**, not unresolved engineering questions. The final verdict is
therefore `READY FOR OWNER APPROVAL — PHASE 1`; it is **not** an approval, an authorisation to
implement, or a G2 pass.

### 1.2 What Phase 0.8C adds beyond 0.8B

| # | 0.8B gap / finding | 0.8C resolution | Status |
|---|---|---|---|
| X1 | 0.8A/0.8B did not decide whether the context proof lives on `auth_sessions` or in a separate table. | Separate `app_private.auth_session_context` table (PK/FK `session_id`, unique domain-separated hash, expiry). The refresh hash is never reused as a context proof. | `PROPOSED` — D1/D-Q3 approval required |
| X2 | After the getter flip, platform routes break: `get_platform_db` sets only `app.current_user_id`, while F12–F15 would read the trusted getter and see `NULL`. | Platform dependency must establish the **same** trusted context (`begin_request_context` with `sid` + `ctx`) before F12–F15. Platform receives the setter/end/getter set, **not** the ledger and **not** the auth functions. | `PROPOSED` — D2 approval required |
| X3 | `RLSSession.after_begin` replays only the two legacy GUCs. | It must replay the user proof and the stored clinic/public context on every transaction; `accesses_for_user` must restore the original context after its per-user probe. | `PROPOSED` — D3 approval required |
| X4 | Cleanup/sweep could run inside the request transaction and deadlock or erase live context. | Cleanup is a separate, definer-only, bounded `DELETE`; it is suppressed while a request transaction is active and never runs through the runtime credential. | `PROPOSED` — D5 approval required |
| X5 | The credential/revoke scope was not fully closed. | Revoke runtime `SELECT` on `auth_sessions`; move F2/F7/F8/F9 execution to `clinicflow_auth` only; keep tenant work on runtime; platform gets context only; auth gets no ledger. | `PROPOSED` — D2 approval required |
| X6 | The patient residual was recorded but not classified. | **B — defer to Phase 2 with a narrow restriction + compensating control.** Current HTTP paths are role-gated/self-scoped; the DB policy is still clinic-wide. G2 stays `PARTIAL` until Phase 2 or explicit owner acceptance. | `PROPOSED` — D10 approval required |
| X7 | Cutover was described but not chosen. | **Maintenance window**, strict `ver=2`, immediate rejection of proof-less access tokens, legacy refresh rotates once through F7 v2, no caller-set identity fallback. | `PROPOSED` — D8/D-Q7 approval required |
| X8 | G2 acceptance was not written as an executable gate. | §11 defines the head/schema/role/grant/proof/N3/N4/N7/cross-tenant/patient/revocation/pool/concurrency/error/HTTP/AC/CI/evidence gate and failure handling. | `DOCUMENTED ONLY` — G2 remains `PARTIAL` |

### 1.3 Key independent corrections to the predecessor record

1. `patient_isolation` is a **clinic-only `FOR ALL`** policy (`ec102d445fbc_enable_rls_policies.py:255-268`).
   No later migration changes it. The 0.8B statement that patient isolation was unresolved is
   correct in substance, but the policy is clinic-wide, not self-scoped.
2. The patient HTTP surface is narrower than the policy: `/patients` list/create/update are gated to
   clinical staff, `/patients/{id}` performs a self-check for the patient role, and
   `/patients/{id}/appointments` uses `patient_for_context`. Reports, queue and billing exclude the
   patient role. The DB-level clinic-wide read is therefore a **defence-in-depth gap**, not a
   currently demonstrated HTTP disclosure.
3. `auth_sessions.token_hash` is the **refresh-token** verifier (`models/identity.py:34-49`); it is
   not, and must not become, the request-context proof. This is the central D-Q3 correction.
4. F7 returns only `(user_id, status)` (`d9c2e4b17f60_stage4a_privileged_functions.py:127-205`);
   F9 returns a `uuid` that `create_session` discards (`services/auth.py:65-97`;
   `d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:72-121`). Neither can bootstrap a
   context proof today without a signature/row-contract change.
5. F2/F7/F8 remain runtime-executable (`e4b7c1d9a206_sr02_phase0_03_auth_credential.py:220-230`),
   while runtime `SELECT` on `auth_sessions` was never revoked (only `INSERT, UPDATE` in
   `d2e4f7a1b903:242`, and `DELETE` in `d9c2e4b17f60:747`). That combination is the N7 path.
6. `is_active_clinic_admin` is `SECURITY DEFINER` but owned by the migration role
   (`b4e7c2a91d38_harden_self_escalation_authorization.py:47-71`), so Q9 normalization applies to it
   as well as to the F2/F7/F8/F9 set.
7. The legacy `app.current_user_id()` / `app.current_clinic_id()` functions are migration-owned,
   `SECURITY INVOKER`, and have no pinned `search_path`
   (`a6fc060e752a_add_rls_policies_and_restricted_role.py:25-38`). They read caller-settable GUCs
   and are the root of the forgery class.

### 1.4 Readiness statement

The Phase 1 design is internally consistent, fail-closed, and implementable without weakening any
existing control. It does not rely on a caller-set identity GUC at any point after cutover. It
requires owner approval of `D1`–`D10` and `D-Q1/D-Q3/D-Q6–D-Q10`, and it leaves G2 `PARTIAL` until
the implementation, the full AC/N/P evidence, and the patient decision are complete.

---

## §2 Independent source verification

### 2.1 Method and boundaries

- **Method:** read-only inspection of the repository at the current working tree. No database was
  contacted, no SQL was executed, and no test was run.
- **Sources:** `backend/app/core/security.py`, `backend/app/api/deps.py`,
  `backend/app/models/identity.py`, `backend/app/services/auth.py`,
  `backend/app/services/tenancy.py`, `backend/app/db/session.py`, `backend/app/main.py`,
  `backend/app/worker.py`, the API routers, and migrations
  `a6fc060e752a`, `ec102d445fbc`, `b4e7c2a91d38`, `d9c2e4b17f60`, `e4b7c1d9a206`,
  `f7a1c9d2e480`, `d3a7f1c9b205`, `d2e4f7a1b903`.
- **Independence:** this slice did not assume 0.8B's conclusions. Each load-bearing claim below was
  re-read at its cited location. Where 0.8B was imprecise, the correction is stated explicitly.

### 2.2 Verification register

| # | Claim | Classification | Evidence |
|---|---|---|---|
| V1 | Access tokens carry only `sub`, `type`, `iat`, `exp`, `jti`; there is no session id and no context proof. | `VERIFIED IN SOURCE` | `backend/app/core/security.py:37-48` |
| V2 | `get_token_identity` validates the JWT and returns only the user UUID; it does not check session liveness or context. | `VERIFIED IN SOURCE` | `backend/app/api/deps.py:30-49` |
| V3 | `auth_sessions.token_hash` is `String(64)`, unique, and is the refresh-token verifier. | `VERIFIED IN SOURCE` | `backend/app/models/identity.py:34-49` |
| V4 | `create_session` generates the refresh token, calls F9 on the auth credential, and discards the returned session UUID. | `VERIFIED IN SOURCE` | `backend/app/services/auth.py:65-97` |
| V5 | F9 inserts the session, checks exactly one insert, and returns the session id. | `VERIFIED IN SOURCE` | `d2e4f7a1b903:72-121` |
| V6 | F7 returns `(user_id, status)` only and has no context-row contract. | `VERIFIED IN SOURCE` | `d9c2e4b17f60:127-205` |
| V7 | F2, F7 and F8 remain executable by the runtime role. | `VERIFIED IN SOURCE` | `e4b7c1d9a206:220-230` |
| V8 | Runtime `INSERT, UPDATE` on `auth_sessions` are revoked; `DELETE` is revoked; `SELECT` is not. | `VERIFIED IN SOURCE` | `d2e4f7a1b903:242`; `d9c2e4b17f60:747` |
| V9 | `session_isolation` is `FOR ALL` and predicates on `user_id = app.current_user_id()`. | `VERIFIED IN SOURCE` | `ec102d445fbc:482-489` |
| V10 | Legacy getters read caller-set GUCs, are `SECURITY INVOKER`, and have no pinned `search_path`. | `VERIFIED IN SOURCE` | `a6fc060e752a:25-38` |
| V11 | `patient_isolation` is clinic-only `FOR ALL`; it has no patient self-predicate. | `VERIFIED IN SOURCE` | `ec102d445fbc:255-268` |
| V12 | `is_active_clinic_admin` is `SECURITY DEFINER` but migration-role-owned. | `VERIFIED IN SOURCE` | `b4e7c2a91d38:47-71` |
| V13 | The guard trigger permits security-column changes only when `app.allow_user_security_update='on'` **and** `session_user='clinicflow_auth'`. | `VERIFIED IN SOURCE` | `f7a1c9d2e480:129-132` |
| V14 | F12–F15 are platform-only; F11 is runtime/app. | `VERIFIED IN SOURCE` | `d3a7f1c9b205:170-188` |
| V15 | `resolve_clinic`/`get_public_clinic` set clinic GUCs only after application checks. | `VERIFIED IN SOURCE` | `backend/app/services/tenancy.py:87-178` |
| V16 | `after_begin` replays the two GUCs after every transaction begin. | `VERIFIED IN SOURCE` | `backend/app/db/session.py:59-80` |
| V17 | The unhandled-exception handler logs the exception and returns a generic 500. | `VERIFIED IN SOURCE` | `backend/app/main.py:145-157` |
| V18 | The worker opens a runtime session with no clinic/public context. | `VERIFIED IN SOURCE` | `backend/app/worker.py:16-31` |
| V19 | `/patients` list/create/update are staff-gated; `/patients/{id}` self-checks the patient id; patient appointments use `patient_for_context`. | `VERIFIED IN SOURCE` | `backend/app/api/v1/catalog.py:56-74`; `backend/app/services/patients.py`; `backend/app/services/booking.py:76-110` |
| V20 | Reports, queue and billing route access excludes the patient role. | `VERIFIED IN SOURCE` | API routers under `backend/app/api/v1/` |
| V21 | There is no PgBouncer configuration in the repository. | `VERIFIED IN SOURCE` | repository search |
| V22 | The tracker records 29 policies / 26 RLS tables / 0 forced; the architecture text says 30 policies. | `NEEDS CLARIFICATION` | `STAGE4_SECURITY_REMEDIATION.md` §18.4; `SR02_TRUSTED_IDENTITY_ARCHITECTURE.md:34,217,263` |

### 2.3 Corrections and limitations

1. **0.8B correction (patient).** 0.8B described the patient residual as a possible HTTP exposure.
   The source shows staff gating and self-scoping on the current routes. The residual is the
   DB-level policy, and it must be recorded as such. The classification remains a real
   defence-in-depth defect; it is not evidence that the current HTTP surface leaks patient rows.
2. **0.8B correction (platform).** 0.8B did not carry the platform dependency through the getter
   flip. Without X2, platform administration would fail closed after cutover. X2 is a required part
   of the Phase 1 design, not an optional hardening.
3. **0.8A correction (Q3).** The earlier wording could be read as storing the context proof in
   `auth_sessions.token_hash`. That is unsafe and is rejected. D-Q3 is resolved by a separate table
   and a domain-separated hash.
4. **No runtime proof.** No claim here is based on executing a query. The schema/ACL facts are
   static migration facts; actual catalog state must be re-verified at G2.
5. **Policy count.** 29 vs 30 is not a security conclusion either way, but G2 cannot assert a
   count until the catalog is read. It is carried as `NEEDS CLARIFICATION` and is a G2 evidence
   item, not a Phase 1 design blocker.

### 2.4 What was deliberately not verified

- Actual `pg_policies`, `pg_class.relrowsecurity`, `pg_roles`, `pg_auth_members`, `has_table_privilege`
  and `has_function_privilege` values (no DB contact).
- Actual migration head in the disposable database (repository head is `d2e4f7a1b903`).
- Runtime behaviour of F2/F7/F8/F9 under the auth credential (tests not run).
- PgBouncer deployment topology (not in repository; owner/infra confirmation required).

---

## §3 Context-proof architecture

### 3.1 Design invariant

After cutover, **every** trusted identity decision is derived from a per-session proof that the
caller possesses a high-entropy secret issued at login/refresh and stored only as a
domain-separated hash. No request path may fall back to a caller-set identity GUC, a legacy
`app.current_*` value, a JWT `sub` alone, or the refresh token hash. If the proof or its ledger row
is missing, stale, revoked, or malformed, the identity getters return `NULL` and RLS/authorization
fails closed.

This is a **containment and identity-binding** design. It does not make a stolen access token
unusable (the token carries the proof), it does not make a stolen refresh token harmless (rotation
and reuse detection limit it), and it is **not** a replay-proof protocol. No such claim is made.

### 3.2 `app_private.auth_session_context` (D1/D-Q3)

```sql
CREATE SCHEMA IF NOT EXISTS app_private;

CREATE TABLE app_private.auth_session_context (
    session_id          uuid PRIMARY KEY
                        REFERENCES public.auth_sessions(id) ON DELETE CASCADE,
    context_token_hash  text NOT NULL UNIQUE
                        CHECK (context_token_hash ~ '^[0-9a-f]{64}$'),
    issued_at           timestamptz NOT NULL DEFAULT pg_catalog.now(),
    expires_at          timestamptz NOT NULL,
    CHECK (expires_at > issued_at)
);
CREATE INDEX auth_session_context_expiry_idx
    ON app_private.auth_session_context (expires_at);
ALTER TABLE app_private.auth_session_context ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_private.auth_session_context FROM PUBLIC;
-- No policy and no runtime/platform/auth grants: only the definer-owned function set touches it.
```

| Property | Decision | Rationale |
|---|---|---|
| Storage | Separate table, one row per session | Keeps the refresh verifier and the context verifier independent; allows the context row to be deleted without touching refresh semantics. |
| Link | `session_id` only | The session is the single lifecycle anchor. There is no second lookup key and no user/clinic ambiguity. |
| Uniqueness | PK on `session_id`; `UNIQUE` on the 64-hex hash | One live proof per session; a hash collision or duplicate insert is a hard error. |
| Entropy | `secrets.token_urlsafe(32)` = 32 random bytes (256 bits), generated by the application CSPRNG and passed to F9/F7 | Exceeds the 128-bit floor; URL-safe for the JWT claim and cookies. |
| Hash | `encode(sha256(convert_to('ctx:' || raw, 'UTF8')), 'hex')` | Domain-separated from the refresh hash. The `ctx:` prefix means the same raw bytes can never produce the same stored verifier in both tables. |
| Hashing location | Database, inside F9/F7 and the setter; raw proof never stored | The app passes the raw proof to F9/F7 and the setter; the table stores only the hash. |
| Issuance | F9 v2 and F7 v2 create the row in the **same transaction** as the session | A live session can never exist without a context row after cutover. |
| Expiry | `expires_at = session.expires_at` for refresh-created rows; ledger rows have a shorter TTL (§3.4) | Session proof expires with the refresh session; the request ledger expires independently. |
| Deletion | FK cascade on session delete; F8 deletes it on logout; family revocation deletes all family rows | No orphan proof survives a revoked session. |
| Read/write grants | `PUBLIC`: none. Runtime: none. Platform: none. Auth: none. Definer functions only. | A credential with table access cannot read or mint proofs. |
| Migration/backfill | No backfill. Existing sessions have no context row. | Cutover forces a refresh or re-login; a context row is created only by F7 v2/F9 v2. |

**Why not a column on `auth_sessions`?** A column would couple two secrets with different
lifetimes and readers, would be visible to any credential that can `SELECT` the session row, and
would make the refresh verifier and the context verifier easy to confuse. The separate table is the
only option that permits "revoke runtime `SELECT` on `auth_sessions` while still validating a
context proof" without granting runtime access to either hash.

**Refresh hash vs context hash.** The refresh hash is computed from the refresh token by the
existing `hash_token` path and matched by F7 against `auth_sessions.token_hash`. The context hash is
computed by the database from the raw proof in F9/F7 and the setter, and compared there against
`auth_session_context.context_token_hash`. The getter does not need the raw proof: it validates the
ledger row's session linkage, the context row's existence/expiry, and the session/user state. The
two hashes are never compared, copied, derived from each other, or accepted in each other's place.
F7 never reads the context table; the context setter never reads `auth_sessions.token_hash`.

### 3.3 Proof lifecycle

| Event | Actor / credential | Behaviour | Failure behaviour |
|---|---|---|---|
| **Login** | Auth credential: F1 (`auth_credential_for_login`) verifies the password; F9 v2 accepts the app-generated `context_raw` and creates the session and context row. | F9 hashes the raw value, inserts the context row, and returns `(session_id, context_raw)` once (echo). The runtime session calls `begin_request_context(session_id, context_raw)` and loads the user/memberships. The auth credential then calls F2 (`auth_record_login`); the app signs an access token with `sub`, `sid`, `ctx`, `ver=2`. | If F9 succeeds and runtime context bootstrap fails, F8 on the auth credential revokes the new session (family) and the endpoint returns `503 AUTH_CONTEXT_UNAVAILABLE`; no half-live session. If the auth credential is unavailable, fail closed with `503 AUTH_UNAVAILABLE`; never use runtime for F1/F9/F2. |
| **Refresh** | Auth credential: F7 v2 accepts the app-generated `new_context_raw` and validates the old refresh hash. | F7 locks the old session row, distinguishes expiry/reuse/disabled, revokes the old session on rotation (whole family on reuse), hashes the new raw value, creates the new session and context row, deletes old context rows, and returns `(user_id, status, new_session_id, new_context_raw)` (echo). Runtime bootstraps the new context and signs a `ver=2` access token. | Missing/expired/revoked/reused token → `401 AUTH_INVALID`; family revoked on reuse. Auth unavailable → `503 AUTH_UNAVAILABLE`. No runtime fallback. |
| **Logout** | Auth credential: F8 (`auth_revoke_session`) sets `revoked_at` and deletes the context row(s) for that session. | Runtime calls `end_request_context()` before returning and clears the cookie. | If F8 fails, the cookie is still cleared and `end_request_context` still runs; the session expires at its `expires_at`. The endpoint returns success only after F8 commits; a hard failure returns `503` and is logged without secrets. |
| **Revocation (admin/reset/reuse)** | Auth credential: F8/family revoke. | Revoke the session or family, delete all matching context rows. Any in-flight ledger row then fails the getter's session/context join. | Revocation is idempotent. If the auth credential is unavailable, the caller fails closed; the old session still expires. |
| **Expiry** | Database time. | Refresh/session expiry: F7 rejects; getter rejects. Ledger TTL: 15 minutes; getter rejects an expired row. Access token: 15 minutes. | Fail closed; no refresh fallback for an expired access token. |
| **Deactivation** | `users.is_active=false` (auth/admin flow). | `begin_request_context` rejects an inactive user; the getter joins `users` and returns `NULL` for an inactive user, so existing ledger rows stop authorizing immediately. | Fail closed; all tenant queries return zero rows. |
| **Reuse** | F7 v2 sees a hash whose session is already revoked/rotated. | Revoke the family and all its context rows; return `401`. | Fail closed; a legitimate concurrent refresh can also trip reuse (documented, accepted: stricter than silent dual-use). |
| **Concurrency** | Two refreshes with the same old token. | Row lock serializes them; the second observes `revoked_at` and triggers family revocation. | Both clients must re-authenticate. Tested in N7j; no silent dual-issue. |
| **Leakage** | Proof appears in the access-token claim and the refresh cookie only. | Never log tokens, cookies, `ctx`, hashes, or `sid`; engines use `hide_parameters=True`; error handlers return static codes. | A leaked access token is a bearer compromise until `exp`; a leaked refresh token is limited by rotation/reuse. Neither is claimed to be replay-proof. |

### 3.4 `app_private.request_context` ledger (D5)

The ledger maps the **current database backend** to the authenticated context established for the
current request/transaction. It is not a session table and not a cache of user data.

```sql
CREATE TABLE app_private.request_context (
    backend_pid    integer PRIMARY KEY,
    backend_start  timestamptz NOT NULL,
    nonce          text NOT NULL UNIQUE CHECK (nonce ~ '^[0-9a-f]{32}$'),
    user_id        uuid,
    auth_session_id uuid,
    clinic_id      uuid,
    role           text,
    patient_id     uuid,
    doctor_id      uuid,
    context_kind   text NOT NULL CHECK (context_kind IN ('user','clinic','public')),
    created_at     timestamptz NOT NULL DEFAULT pg_catalog.now(),
    expires_at     timestamptz NOT NULL,
    CHECK (expires_at > created_at),
    CHECK (
        (context_kind = 'user'
            AND user_id IS NOT NULL AND auth_session_id IS NOT NULL)
        OR (context_kind = 'clinic'
            AND user_id IS NOT NULL AND auth_session_id IS NOT NULL AND clinic_id IS NOT NULL)
        OR (context_kind = 'public'
            AND user_id IS NULL AND auth_session_id IS NULL AND clinic_id IS NOT NULL)
    )
);
CREATE INDEX request_context_expiry_idx ON app_private.request_context (expires_at);
ALTER TABLE app_private.request_context ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_private.request_context FROM PUBLIC;
-- No policy: only definer-owned setters/getters/sweep use it. Do not FORCE RLS.
```

| Property | Decision | Rationale |
|---|---|---|
| Key | `backend_pid` PK; `backend_start` + random `nonce` | One live context per backend. `backend_start` defeats PID reuse; `nonce` makes accidental reuse detectable. |
| Write model | `DELETE` this backend's row, then `INSERT` | No stale context can survive a re-bind; no update race. |
| TTL | 15 minutes, aligned with the access token | A leaked/abandoned ledger row cannot outlive the token that justified it. |
| Cleanup | Definer-only sweep: bounded `DELETE ... WHERE expires_at < now()` | Runs outside the request transaction; never from runtime/auth/platform. Because no application credential executes it, it is run by a database scheduler or an administrator. If neither exists, expired rows are ignored and cleanup is deferred; there is no authorization impact. |
| Context kinds | `user`, `clinic`, `public` | `user` = identity only; `clinic` = identity + validated clinic; `public` = active clinic, no user. |
| Reserved fields | `role`, `patient_id`, `doctor_id` are stored but **not exposed** by Phase 1 getters | Keeps the ledger shape stable for Phase 2 without adding authorization semantics now. |
| Grants | None to runtime/platform/auth; definer functions only | A caller cannot read or forge another backend's row. |

### 3.5 Setter/getter contract

| Function | Kind | Contract | Failure |
|---|---|---|---|
| `app.begin_request_context(p_session_id uuid, p_context text)` | `SECURITY DEFINER`, pinned `search_path`, no dynamic SQL | Hashes `'ctx:'||p_context`; must match the unique row for `p_session_id`; session not revoked/expired; user active; writes a `user` ledger row (identity only). Deletes this backend's old row first. | Raises `42501` for invalid proof/state. No fallback. |
| `app.begin_clinic_context(p_session_id uuid, p_context text, p_clinic_id uuid)` | Definer | Re-validates the proof and an **active membership** for the user in that clinic; writes `clinic` context. Cannot elevate role beyond the membership row. | Raises `42501`/`22023`; no context is left behind. |
| `app.begin_public_context(p_clinic_id uuid)` | Definer | Accepts only an **active** clinic; no user/session; writes `public` context. | Raises `42501`; no context. |
| `app.end_request_context()` | Definer | Deletes the current backend's row. Idempotent. | No-op. |
| `app.current_user_id()` | Definer (replaced in place) | Returns the `user_id` from the current backend's live row **only if** `backend_start` matches, the row is unexpired, the session/context row exists and is unexpired, the session is not revoked, and the user is active. Else `NULL`. | `NULL`. |
| `app.current_clinic_id()` | Definer (replaced in place) | Returns `clinic_id` from a live `clinic`/`public` row under the same validation; for `user` context with no clinic it returns `NULL`. | `NULL`. |
| `app.sweep_request_context()` | Definer only | Deletes expired rows, bounded batch; never granted to runtime/platform/auth. | Exception is logged by the scheduler; expired rows are ignored anyway. |

The getters keep their **names and signatures** so all existing policies continue to work. Only the
function **bodies** and ownership/ACLs change. This is Q8's "keep the names, stop reading/writing
the GUCs" position, made concrete.

Setters use delete-before-insert: if validation fails, the backend is left with **no** ledger row,
not the previous request's context. Any bootstrap failure calls `end_request_context` in a
`finally` block before the request returns an error. A failed re-bind can therefore deny service to
that request, but it cannot preserve a stale identity.

### 3.6 Application binding

1. `get_token_identity` requires `ver=2`, a valid signature, `sub`, `sid`, and `ctx`; it returns a
   typed identity object. A token without `ctx`/`sid`/`ver=2` is `401` even if otherwise valid.
2. `get_request_db` yields the runtime session and, before the first query, calls
   `begin_request_context(sid, ctx)`. It does **not** call `set_user_context`.
3. `get_clinic_context_with_rls` resolves the clinic from the route/membership, then calls
   `begin_clinic_context(sid, ctx, clinic_id)`; application role checks remain in place.
4. `get_platform_db` also calls `begin_request_context(sid, ctx)` before F12–F15. Platform is
   authorized by F12 (which reads the trusted getter), not by the presence of a DSN alone.
5. `get_public_clinic` resolves the slug through F10b, then calls `begin_public_context(clinic_id)`
   before reading public child rows. No anonymous user identity is fabricated.
6. `RLSSession.after_begin` replays the stored proof + context using the same setters. It never
   writes a GUC. `accesses_for_user` saves the current proof/context, performs its per-user probe,
   and restores the original context in a `finally` block.
7. `end_request_context` runs on session close/rollback. The cleanup transaction is separate and
   is suppressed while a request transaction is active.
8. Engines are created with `hide_parameters=True`; exception handlers log only a correlation id,
   route, status code, and static error code. No token, cookie, proof, hash, `sid`, or nonce is
   logged. PostgreSQL bind-parameter logging must be disabled or bounded for the auth/setter
   functions (`log_parameter_max_length_on_error=0`, no `log_statement=all` with parameters), because
   the raw proof is passed as a bind value.

### 3.7 Database-side validation summary

The setter validates, in order: non-null/format, hash match, session existence, session
`revoked_at IS NULL`, session `expires_at > now()`, context row `expires_at > now()`, user
`is_active`, and (for clinic) active membership. The getter re-validates the ledger row's
`backend_pid`/`backend_start`/`expires_at` and the same session/user/context state. Any failed check
returns `NULL`; a failed setter raises. There is no "best effort" identity.

---

## §4 N7 end-to-end analysis

### 4.1 The path as it exists today

N7 is an **account-takeover path through the runtime credential**, not a hypothetical policy
nuance. The chain is:

1. The runtime credential is the credential used by every clinic-facing request. A SQL injection,
   a compromised application host, a leaked runtime DSN, or any code path that executes
   caller-influenced SQL yields a runtime database session.
2. The legacy getters read `current_setting('app.current_user_id', true)`
   (`a6fc060e752a:25-38`) and are `SECURITY INVOKER`. The runtime caller can set that GUC.
3. Runtime still holds `SELECT` on `auth_sessions`: only `INSERT, UPDATE`
   (`d2e4f7a1b903:242`) and `DELETE` (`d9c2e4b17f60:747`) were revoked.
4. `session_isolation` is `FOR ALL TO clinicflow_app USING (user_id = app.current_user_id())`
   (`ec102d445fbc:482-489`). With the GUC forged to a victim's UUID, the runtime session can read
   the victim's `auth_sessions` row, including `token_hash` — the **refresh-token verifier**.
5. F7 (`app.auth_rotate_session`) is still executable by the runtime role
   (`e4b7c1d9a206:220-230`) and accepts an old `token_hash` plus an attacker-chosen
   `p_new_token_hash`. It rotates the session to the attacker's chosen refresh token and returns
   the user id/status.
6. The attacker now possesses a valid refresh token for the victim and can mint access tokens
   through the normal refresh path.

#### 4.1.1 End-to-end trace (HTTP → FastAPI → SQLAlchemy → PG role → definer)

| Hop | What happens today | Why it matters |
|---|---|---|
| HTTP | A clinic-facing request presents a `ver=1` access token. | The token proves only `sub`; it carries no `sid`/`ctx` and is not tied to a live session. |
| FastAPI | `get_token_identity` verifies the JWT and returns the user UUID (`deps.py:30-49`). | No session lookup, no revocation check, no context proof. |
| Dependency / SQLAlchemy | `get_request_db` → `create_request_session(identity)` → `set_user_context` writes `app.current_user_id` as a transaction-local GUC (`session.py`). | The GUC, not the token/session, is the identity authority for every policy. |
| PG role | The pooled connection logs in as `clinicflow_rls_runtime`, which inherits `clinicflow_app`. | The runtime credential has the privileges that N7 abuses; `session_user` is the runtime login. |
| RLS | Policies call `app.current_user_id()`, an invoker function that reads the caller-set GUC (`a6fc060e752a:25-38`). | A forged GUC changes the policy result; `session_isolation` then exposes the victim's row. |
| Definer | A service call such as `rotate_session` executes `SELECT app.auth_rotate_session(...)` through the same runtime session (`services/auth.py:194-219`). | The function runs as `clinicflow_definer` with `BYPASSRLS`; the caller needs only `EXECUTE`, which runtime still has. |
| Result | The definer rotates the victim session to an attacker-chosen hash and returns `(user_id, status)`. | The attacker holds a valid refresh token without ever knowing the victim password. |

The HTTP hop alone does **not** let an ordinary client set the GUC; the escalation requires a
runtime SQL capability (SQL injection, compromised application host, leaked runtime DSN, or an
endpoint that executes caller-influenced SQL). The trace shows why the HTTP layer cannot compensate:
it contributes only `sub`, while the database authorizes on a caller-controlled value. The fix
therefore has to bind the HTTP identity to a proof that the runtime SQL caller cannot mint, and
remove the runtime's ability to read the verifier or execute the auth definer functions.

The same forged GUC also exposes other `app.current_user_id()`-scoped rows (for example
`users.password_hash` via the self policy), which makes the primitive worse than a single-table
read. The path is classified **`BLOCKER`** for G2 until the fix is implemented and tested.

### 4.2 Why partial revokes are insufficient

- Revoking `INSERT/UPDATE` stops direct session creation, but not **rotation** through F7.
- Revoking `DELETE` stops direct deletion, but not **takeover** through F7/F8.
- The `FOR ALL` policy does not distinguish `SELECT` from write; without a table-level `SELECT`
  revoke, the policy still grants read when the GUC matches.
- Function `EXECUTE` is independent of table privileges. F7/F8 are definer functions: the caller
  needs only `EXECUTE`, not table rights.
- Flipping the getters alone without revoking `SELECT` would stop the GUC forgery, but would leave
  any future getter regression or definer bug able to re-open the read. Defence in depth requires
  both.

### 4.3 The fix (Phase 1, Slice 4)

| # | Control | Exact change | Failure if omitted |
|---|---|---|---|
| N7-1 | Trusted getters | Replace `app.current_user_id()`/`app.current_clinic_id()` bodies with the ledger-bound implementations (§3.5); no GUC read. | Forged GUC remains authoritative. |
| N7-2 | Revoke runtime read | `REVOKE SELECT ON public.auth_sessions FROM clinicflow_app;` (effective for the inheriting runtime role). Verify with `has_table_privilege`. | Victim refresh hashes remain readable. |
| N7-3 | Credential move | Revoke `EXECUTE` on F2/F7/F8/F9 from `clinicflow_app`; grant only to `clinicflow_auth`. Revoke F2/F7/F8/F9 from `PUBLIC`. | Runtime can still rotate/revoke/create sessions. |
| N7-4 | F9/F7 v2 contracts | F9 accepts `context_raw`, returns `(session_id, context_raw)`; F7 accepts `new_context_raw`, returns `(user_id, status, session_id, new_context_raw)`. The raw value is generated by the application CSPRNG, hashed by the definer with the built-in `sha256`, and returned once (echo); it is never stored. | Context cannot be bootstrapped; a workaround might reintroduce a weak proof. |
| N7-5 | Context store | Separate `auth_session_context` + ledger, definer-only (§3). | No trustworthy binding between token and session. |
| N7-6 | Application proof enforcement | `ver=2`, `sid`, `ctx` required; proof-less tokens rejected; no `set_user_context` call on any authenticated/login path. | A fallback path silently restores N7. |
| N7-7 | Platform bootstrap | Platform dependency establishes the same trusted context before F12–F15. | Platform either breaks after the flip or is exempted from identity proof. |
| N7-8 | Tests | N7a–N7o (§4.4) and AC-02/AC-03/AC-17/AC-18/N3/N4 as applicable. | The fix is unproven. |

**Explicit non-fix:** adding more GUC validation, renaming the GUC, or restricting F7 input is not
sufficient. The only acceptable end state is "runtime cannot read the verifier and cannot execute
the session functions; identity comes from the proof ledger."

### 4.4 Negative and positive test matrix

All rows are **`NOT RUN`**. They are the evidence required at G2.

| ID | Test | Expected result |
|---|---|---|
| N7a | Runtime `SELECT id, token_hash FROM auth_sessions` | `42501` permission denied |
| N7b | Runtime `EXECUTE app.auth_rotate_session(...)` | `42501` permission denied |
| N7c | Runtime `EXECUTE app.auth_revoke_session(...)` / `app.auth_create_session(...)` / `app.auth_record_login(...)` | `42501` for each |
| N7d | Runtime sets `app.current_user_id` to a real victim, then selects tenant rows and `auth_sessions` | Getters return `NULL`; zero tenant rows; `auth_sessions` denied by privilege |
| N7e | Runtime `SELECT` on `app_private.auth_session_context` / `request_context` | `42501` |
| N7f | Runtime calls `begin_request_context` with a valid `(sid, ctx)` pair | Succeeds only for the caller's own request; then tenant queries see only that context |
| N7g | Runtime calls `begin_request_context` with a wrong/blank/legacy proof | `42501`; no ledger row; subsequent queries return zero rows |
| N7h | Auth credential `SELECT`/`INSERT`/`UPDATE`/`DELETE` on `auth_sessions` or the context tables | `42501`; only definer functions work |
| N7i | Auth credential executes F2/F7/F8/F9 with valid inputs | Succeeds; returns the v2 contract |
| N7j | Two concurrent refreshes with the same old token | One rotation; the second detects reuse and revokes the family; both old context rows unusable |
| N7k | `ver=1`/proof-less access token on `/me` and a tenant route | `401 AUTH_CONTEXT_REQUIRED`; no DB identity |
| N7l | Logout, then reuse the old access token | `401`/zero rows; context row deleted and session revoked |
| N7m | Deactivated user or deleted session with an existing ledger row | Getters return `NULL`; zero rows |
| N7n | Pool reuse: backend serves request A, then request B with no bootstrap | No context from A survives; B returns zero rows until it bootstraps its own proof |
| N7o | Platform executes F12–F15 with a valid proof vs no proof | Valid: succeeds; none: `42501`/no rows |
| P-1 | Login → protected `/me` | `200`, correct identity, `ver=2` token |
| P-2 | Refresh → old refresh rejected, new access works | `200` then `401` on old token |
| P-3 | Logout → access/refresh rejected | `204` then `401` |
| P-4 | Clinic member reads own clinic data | `200`; no cross-clinic rows |
| P-5 | Public clinic route | `200` with public projection only; no user identity in ledger |

### 4.5 Residual N7 risk after the fix

- A compromised **runtime** credential can still read/write tenant data for clinics it can
  context itself into only if it also holds a valid `(sid, ctx)` proof. It cannot mint a context for
  an arbitrary user without the proof.
- A compromised **auth** credential can execute F1/F2/F7/F8/F9 for arbitrary users. It is the
  highest-value credential and must have a separate DSN, network policy, secret rotation, and
  alerting. It holds no table grants and no ledger access.
- A compromised **definer** owner is catastrophic; the mitigation is minimal function bodies,
  pinned `search_path`, no dynamic SQL, review, and migration assertions.
- A stolen access token is a bearer token until `exp`; N7 does not claim otherwise.
- A stolen refresh token is limited by rotation/reuse detection, not eliminated.

---

## §5 Function-to-credential matrix

### 5.1 Roles and effective privileges

| Role | Login | Inherits | Current table access | Phase 1 table access | Purpose |
|---|---|---|---|---|---|
| `clinicflow_rls_runtime` | yes | `clinicflow_app` | Tenant DML per grants | Same; **no** `auth_sessions` `SELECT`; no context tables | Clinic-facing runtime |
| `clinicflow_app` | no | — | Tenant DML; `auth_sessions` `SELECT` (the N7 gap) | Tenant DML; `auth_sessions` fully revoked | Grant container |
| `clinicflow_auth` | yes | — | No table grants | No table grants; F1/F2/F7/F8/F9 execute only | Authentication lifecycle |
| `clinicflow_platform` | yes | — | No table grants | No table grants; F12–F15 + context setter/getter/end | Platform administration |
| `clinicflow_definer` | no | — | Owns functions; `BYPASSRLS`; `NOINHERIT` | Same; owns context tables/functions | Definer owner |
| Migration role | admin | — | Owns schema/legacy getters | Owns migration; normalizes ownership where required | Migrations only |

`clinicflow_auth` and `clinicflow_platform` must have **zero** direct table grants on
`auth_sessions`, `auth_session_context`, `request_context`, `users`, and tenant tables. Their power
is function-scoped. The platform's ability to call a context setter is not a table grant.

### 5.2 Function matrix

`F*` labels are retained from the Stage 4 / 0.8 record for continuity. The function name is
authoritative.

| Label | Function | Class | Owner after Phase 1 | `SECURITY` | Current `EXECUTE` | Phase 1 `EXECUTE` | Change |
|---|---|---|---|---|---|---|---|
| F1 | `app.auth_credential_for_login(text)` | Auth read | `clinicflow_definer` | DEFINER | auth | **auth only** | Ownership normalized; no runtime |
| F2 | `app.auth_record_login(uuid)` | Auth write | `clinicflow_definer` | DEFINER | runtime/app | **auth only** | Remove runtime; verify runtime no longer needs it |
| F3 | `app.public_active_clinic_by_slug(text)` | Public projection | `clinicflow_definer` | DEFINER | runtime/app | runtime/app | No change |
| F4 | `app.public_clinic_profile(text)` | Public projection | `clinicflow_definer` | DEFINER | runtime/app | runtime/app | No change |
| F5 | `app.public_clinic_directory()` | Public projection | `clinicflow_definer` | DEFINER | runtime/app | runtime/app | No change |
| F7 | `app.auth_rotate_session(text,text,timestamptz,text,text)` | Auth write | `clinicflow_definer` | DEFINER | runtime/app | **auth only** | v2 return contract; runtime revoked |
| F8 | `app.auth_revoke_session(text)` | Auth write | `clinicflow_definer` | DEFINER | runtime/app | **auth only** | Deletes context rows; runtime revoked |
| F9 | `app.auth_create_session(uuid,text,timestamptz,text,text)` | Auth write | `clinicflow_definer` | DEFINER | auth | **auth only** | v2 return contract; context row creation |
| F11 | `app.is_platform_admin()` | Platform check | `clinicflow_definer` | DEFINER | runtime/app | runtime/app | Reads trusted getter; no grant change |
| F12 | `app.assert_platform_admin()` | Platform assert | `clinicflow_definer` | DEFINER | platform | platform | Reads trusted getter; still platform-only |
| F13 | `app.platform_clinic_overview(timestamptz)` | Platform read | `clinicflow_definer` | DEFINER | platform | platform | No grant change |
| F14 | `app.platform_stats(timestamptz)` | Platform read | `clinicflow_definer` | DEFINER | platform | platform | No grant change |
| F15 | `app.platform_set_clinic_status(...)` | Platform write | `clinicflow_definer` | DEFINER | platform | platform | No grant change |
| — | `app.is_active_clinic_admin(uuid)` | Membership check | **`clinicflow_definer`** | DEFINER | runtime/app | runtime/app | Ownership normalized (Q9); pinned `search_path` already present |
| — | `app.current_user_id()` | Identity getter | `clinicflow_definer` | DEFINER | runtime/app | runtime/app, platform | Body replaced: ledger-only; **not** auth |
| — | `app.current_clinic_id()` | Identity getter | `clinicflow_definer` | DEFINER | runtime/app | runtime/app, platform | Body replaced: ledger-only; **not** auth |
| — | `app.begin_request_context(uuid,text)` | Context setter | `clinicflow_definer` | DEFINER | n/a | runtime/app, platform | New |
| — | `app.begin_clinic_context(uuid,text,uuid)` | Context setter | `clinicflow_definer` | DEFINER | n/a | runtime/app, platform | New |
| — | `app.begin_public_context(uuid)` | Context setter | `clinicflow_definer` | DEFINER | n/a | runtime/app | New |
| — | `app.end_request_context()` | Context cleanup | `clinicflow_definer` | DEFINER | n/a | runtime/app, platform | New |
| — | `app.sweep_request_context()` | Maintenance | `clinicflow_definer` | DEFINER | n/a | definer/admin only | New; **never** runtime/platform/auth |

### 5.3 Grant rules

1. `PUBLIC` gets no `EXECUTE` on any new function and no `USAGE` on `app_private`.
2. `clinicflow_auth` gets `EXECUTE` only on F1/F2/F7/F8/F9 and `USAGE` on `app`/`public` as
   required; no `app_private` and no table grants.
3. `clinicflow_platform` gets `EXECUTE` on F12–F15 and the context setter/end/getter set; no
   ledger and no auth functions.
4. `clinicflow_app`/runtime gets `EXECUTE` on F3–F5, F11, `is_active_clinic_admin`, the getters, the
   setters/end; **not** F1/F2/F7/F8/F9, not the sweep.
5. The definer owner retains direct table access required by the function bodies; no `DELETE` on
   `auth_sessions` is required (F8 uses `UPDATE revoked_at` and deletes context rows).
6. Every function has `SET search_path = pg_catalog, public` (or `pg_catalog, public, app_private`
   only where it must name the private tables explicitly, never the caller's schema). No dynamic
   SQL. No `SECURITY INVOKER` on an identity-bearing function.
7. Migration post-checks assert ownership, `prosecdef`, `proconfig`, `EXECUTE` for each role, table
   grants, and the absence of `PUBLIC` grants. A drift fails the migration.

### 5.4 Ownership normalization (Q9)

The Q9 end state is "definer-owned, auth-only `EXECUTE`" for the authentication lifecycle. The
current state has F2/F7/F8/F9 definer-owned but runtime-executable, and `is_active_clinic_admin`
definer-executable but **migration-role-owned**. Phase 1 normalizes:

- F1/F2/F7/F8/F9 → owner `clinicflow_definer`, `EXECUTE` only `clinicflow_auth`.
- `is_active_clinic_admin` → owner `clinicflow_definer`, `EXECUTE` runtime/app (its callers are
  tenant policies).
- Getters/setters/sweep → owner `clinicflow_definer`.
- No function is owned by the migration login after the cutover migration commits.

---

## §6 Cutover plan

### 6.1 Maintenance window vs zero downtime

| Dimension | Maintenance window (recommended) | Zero downtime / dual-write |
|---|---|---|
| User impact | Short, declared outage (target ≤ 30 min; hard stop 60 min) | No planned outage, but a long mixed-version window |
| Security | Old and new code never serve traffic simultaneously; strict `ver=2`; no fallback | Requires dual token acceptance or a flag; a `ver=1` request must either be rejected (outage-like) or fall back to GUC identity (forbidden) |
| Complexity | One migration set, one deploy, one smoke suite | Expand/contract, dual-write, backfill, flag matrix, rollback of two schemas |
| Failure mode | Roll back before traffic; after traffic, roll forward | Silent partial migration; two identity authorities; hard to prove no fallback |
| Evidence | Clean before/after state | Must prove every request path used the trusted getter during the overlap |
| Recommendation | **Yes** | **No** |

Zero downtime is **not compatible** with the "no caller-set identity GUC fallback" invariant unless
100% of traffic is switched atomically. A dual-accept window would require either accepting
proof-less tokens (which reintroduces N7) or rejecting them (which is functionally an outage for
those clients). The maintenance window is the only design that keeps the invariant provable.

### 6.2 Recommended cutover sequence

| Step | Action | Gate / evidence |
|---|---|---|
| 0 | Freeze: announce window, stop writes, stop worker, scale API to zero | No in-flight requests; no worker tick |
| 1 | Record pre-state: Alembic head, policy count, RLS tables, forced count, role/grant snapshot, row counts | Snapshot stored with the change record |
| 2 | Backup: database backup/PITR marker; preserve secrets reference (no secrets in logs) | Restore point verified |
| 3 | Apply Slice 1 (context store) and Slice 4 (getter flip, F2/F7/F8/F9 v2, revokes, ownership) migrations | Each migration's post-checks pass; head advanced; no partial commit |
| 4 | Deploy the Phase 1 application image (proof-bearing tokens, trusted setters, `after_begin`, platform bootstrap, error mapping, `hide_parameters=True`) | Image digest recorded |
| 5 | Verify as roles: getters return `NULL` with no context; runtime cannot read `auth_sessions`/context tables; auth can execute F1/F2/F7/F8/F9 and nothing else; platform can execute F12–F15 and they fail closed without context | SQL evidence captured |
| 6 | Run the smoke suite: login, `/me`, refresh, logout, clinic list, cross-tenant denial, patient self-scope, public route, N7a–N7e | All mandatory checks pass; any failure → rollback path (§6.5) |
| 7 | Resume worker and API traffic | Error rate/401/403/503 dashboards normal |
| 8 | Post-cutover watch (≥ 60 min): auth failures, 5xx, RLS zero-row spikes, context sweep, pool reuse | Incident-free window recorded |

**Ordering rule:** DB first, then app, because the app requires the new getters/setters. The
reverse order would let new code write context rows before the schema exists. During the window
there is no traffic, so the brief period of "new schema + old code" is not externally reachable.

### 6.3 Token handling

- **Access tokens `ver=1`:** rejected immediately after cutover with `401 AUTH_CONTEXT_REQUIRED`.
  No dual-accept, no GUC fallback, no "legacy grace" path.
- **Refresh tokens issued before cutover:** F7 v2 accepts the old refresh hash once, rotates the
  session, creates the new context row, and returns a `ver=2` access token. This avoids a forced
  password login for users with a live refresh cookie while still eliminating proof-less access.
- **Refresh tokens expired/revoked before cutover:** normal `401`; user logs in again.
- **Forced re-login:** not mandatory for every user, because the refresh rotation is safe. If the
  owner prefers a hard reset (stronger incident hygiene), the same cutover can revoke all sessions
  (`UPDATE auth_sessions SET revoked_at=now() WHERE revoked_at IS NULL`) and delete all context
  rows before traffic. That is a **D-Q7 choice**, not a technical necessity.
- **Cookies:** refresh cookie remains `HttpOnly`, `Secure` in production, `SameSite` as today; the
  access token remains in the response/body per the current client contract.
- **No token in logs:** access tokens (which carry `ctx`), refresh cookies, `sid`, `ctx`, and hashes
  are redacted. `hide_parameters=True` is set on both engines.

### 6.4 Mixed-version and pooling

- **Mixed application versions:** not permitted. The maintenance window stops all old instances
  before the new image starts. A canary/rolling deploy is not allowed because old instances would
  either call the removed GUC setters (no identity) or be unable to read context.
- **Pooling:** session or transaction pooling only. With transaction pooling, `backend_pid` changes
  per transaction; `after_begin` re-establishes the ledger row, so this is safe. With session
  pooling, the PID is stable but `end_request_context`/close must delete the row; TTL 15 min is the
  backstop. **Statement pooling is unsupported and fails closed** — the setter and getter cannot be
  guaranteed to run on the same backend in one statement. No PgBouncer configuration exists in the
  repository (`VERIFIED IN SOURCE`); deployment must confirm the mode (`D-Q6`).
- **Multiple app instances:** each has distinct PIDs; the ledger is per backend, not global.
- **Worker:** runs on the runtime credential with **no** user context. It must not call the identity
  getters for tenant work. Outbox/reminder work is Phase 3 (P11/B6); until then it must not be
  pointed at tables whose policies require a user proof. This is a known pre-existing limitation,
  not introduced by 0.8C.

### 6.5 Rollback conditions (exact)

**Rollback is permitted only before the first production request after traffic resumes (step 7).**
Conditions:

1. Any migration post-check fails or the head is not the expected revision.
2. Any role/grant assertion fails (runtime still can read `auth_sessions`, auth can execute a
   non-auth function, `PUBLIC` has `EXECUTE`).
3. Any mandatory smoke test fails: login, `/me`, refresh, logout, cross-tenant denial, N7a–N7e.
4. The new image cannot start, or starts with a configuration error that cannot be fixed in the
   window.

Rollback action: stop the new image and restore the pre-cutover backup/PITR marker (which also
removes any sessions created by the smoke suite), redeploy the previous image, verify the old
head/grants, then resume. A migration downgrade is acceptable **only** if it is proven reversible,
all smoke-created sessions have been revoked/deleted first, and no production session exists.
Because the old image relies on GUC identity, rollback **reopens N7**. It is therefore an emergency
containment action, not a normal path, and must be recorded as a security incident.

**After traffic has started, do not downgrade the getter/revoke migration.** A downgrade would
restore the N7 attack surface while real sessions exist. If the new app fails after traffic:

- Keep the database in the new state and fix forward; or
- Roll back only the application image if that image can operate with the new DB (it cannot, if it
  uses the removed setters), which means the practical path is roll-forward; or
- Declare an incident, stop traffic, revoke all sessions, restore the pre-cutover backup **with
  owner/security approval**, rotate secrets, and re-cut over.

**Never** "temporarily" re-grant runtime `SELECT` on `auth_sessions` or re-enable GUC getters to
restore service. That is a security regression, not a rollback.

### 6.6 Emergency recovery

- **Break-glass:** definer-owned emergency function/runbook (owner-controlled, audited) to revoke
  all sessions and delete all context rows. No standing runtime/auth grant.
- **Credential compromise:** rotate `clinicflow_auth`/platform/runtime secrets, revoke all
  sessions, invalidate context rows, review logs (which contain no secrets).
- **Definer bug:** stop traffic, restore last known good function definitions from the migration,
  rotate all sessions, incident review. A definer bug is a total-compromise scenario.
- **Lost auth credential:** login/refresh unavailable. Fail closed with `503 AUTH_UNAVAILABLE`; do
  not route auth through runtime.

---

## §7 Patient isolation

### 7.1 Source facts

| Fact | Evidence | Consequence |
|---|---|---|
| `patient_isolation` is `FOR ALL TO clinicflow_app` with `clinic_id = app.current_clinic_id()` only. | `ec102d445fbc:255-268` | Any runtime session with a valid clinic context can read all patients in that clinic, including a patient-role user. |
| No later migration changes the policy. | Migration chain through `d2e4f7a1b903` | The gap is current, not historical. |
| `/patients` list/create/update are gated to clinic admin/receptionist/doctor. | `backend/app/api/v1/catalog.py:56-74`; `services/patients.py` | A patient cannot reach the clinic-wide list/create/update over HTTP. |
| `/patients/{id}` performs a patient self-check. | `services/patients.py` (get/find path) | A patient cannot read another patient's record over HTTP. |
| `/patients/{id}/appointments` uses `patient_for_context`. | `services/booking.py:76-110` | Appointment reads are self-scoped for the patient role. |
| Reports, queue and billing exclude the patient role. | API routers | No current patient-role path exposes clinic-wide clinical data. |
| RLS is the last line, not the only line. | Architecture §AC-11 | A DB-level clinic-wide read by a patient-context backend contradicts the defence-in-depth model. |

### 7.2 Patient-boundary and clinic-boundary evaluation

- **Patient boundary:** the current HTTP surface does **not** demonstrate a patient reading another
  patient's data. The self-check is application-level; the DB policy does not enforce it.
- **Clinic boundary:** the policy enforces the clinic boundary correctly (clinic-only, fail-closed
  on `NULL`). Cross-clinic reads remain denied.
- **Threat:** a runtime credential plus a valid **patient** context (for example a compromised
  patient session or an application bug that lets a patient invoke a staff service directly) can
  read every patient in the clinic at the DB level. This is a real elevation beyond the patient
  boundary, even if no current route exposes it.
- **Why this is not "C":** C requires strong evidence that the clinic-wide read is intended and
  cannot be reached by a patient context. The policy text and the architecture's AC-11 do not
  support that; the role model treats patient as self-scoped.

### 7.3 Options

| Option | Description | Security effect | Cost/risk | Recommendation |
|---|---|---|---|---|
| **A — Fix before G2** | Add a patient self-predicate (role-aware policy or separate patient SELECT policy) and tests before G2. | Closes the DB-level gap before any G2 claim. | Requires policy rewrite, policy-count change, Phase 2 role work pulled forward, full cross-tenant/patient test rerun; risk of policy recursion/perf. | Not recommended for Phase 1 |
| **B — Defer with narrow restriction + compensating control** | Keep Phase 1 scope; explicitly restrict patient-role paths to self-scoped services; add HTTP tests and monitoring; record the DB residual; G2 remains `PARTIAL` until Phase 2 or explicit owner acceptance. | Residual remains at DB level; no current HTTP exposure; residual is visible and owned. | Requires discipline: any new patient-role route must use self-scoped services; owner must accept a documented residual for G2. | **Recommended** |
| **C — Not a defect** | Argue clinic-wide read is intended for staff and unreachable for patients. | Would require strong evidence that a patient context cannot reach the policy. | Contradicted by the `FOR ALL` clinic predicate and the role model; no such evidence. | Not supportable |

### 7.4 Recommendation: B

Adopt **B** for Phase 1. The exact restriction and compensating controls are:

1. **HTTP restriction:** patient-role access is limited to self-scoped endpoints
   (`/me`, own appointments, own patient record via the self-check). No patient-role route may call
   a clinic-wide patient query. This is already true in source (`VERIFIED IN SOURCE`) and becomes an
   explicit regression gate.
2. **Code gate:** a route/test inventory asserts that every `/patients` handler either requires a
   staff role or filters by the authenticated patient id. New routes fail review without this.
3. **DB residual record:** the clinic-wide `patient_isolation` behaviour is recorded as an open
   residual, with the exact test that demonstrates it (`PT-DB-1`), and linked to Phase 2. It is not
   "accepted" until D10 is approved.
4. **Monitoring:** audit/alert on patient-role access to clinic-wide service functions (defence in
   depth; not a substitute for RLS).
5. **G2 condition:** G2 cannot be marked complete while this residual is open **unless** the owner
   explicitly accepts it in writing. The default is "G2 remains `PARTIAL` until Phase 2".
6. **Phase 2 exit:** role-aware policy (patient self; staff clinic-wide) with AC-11/N18 passing and
   the policy-count clarification resolved.

### 7.5 Exact tests

| ID | Test | Expected (Phase 1) | Status |
|---|---|---|---|
| PT-HTTP-1 | Patient token `GET /clinics/{id}/patients` | `403` | `NOT RUN` |
| PT-HTTP-2 | Patient token `POST /clinics/{id}/patients` | `403` | `NOT RUN` |
| PT-HTTP-3 | Patient token `PATCH /clinics/{id}/patients/{other}` | `403`/`404` | `NOT RUN` |
| PT-HTTP-4 | Patient token `GET /clinics/{id}/patients/{self}` | `200`, only self | `NOT RUN` |
| PT-HTTP-5 | Patient token `GET /clinics/{id}/patients/{other}` | `404` | `NOT RUN` |
| PT-HTTP-6 | Patient token `GET /clinics/{id}/appointments` | only own appointments | `NOT RUN` |
| PT-HTTP-7 | Patient token `GET /clinics/{id}/reports`, `/queue`, `/billing` | `403` | `NOT RUN` |
| PT-DB-1 | Runtime with patient context and clinic GUC selects `patients` | **currently returns clinic-wide rows** (documents the residual) | `NOT RUN` |
| PT-DB-2 | Runtime with patient context selects another clinic's patients | 0 rows | `NOT RUN` |
| PT-DB-3 | Staff context selects patients in own clinic | allowed | `NOT RUN` |
| PT-DB-4 | No context selects `patients` | 0 rows | `NOT RUN` |
| PT-DB-5 | Phase 2: patient context selects `patients` | only self (target) | `NOT RUN` |

`PT-DB-1` is deliberately expected to **fail** the target security property until Phase 2. It is
recorded as evidence of the residual, not as a passing control. G2 cannot cite it as a pass.

---

## §8 D1–D10 decision register

The IDs below are carried from Phase 0.8B §16. **No row is approved by Phase 0.8C.** Each row is a
recommendation for the owner. "Blocks" is the earliest gate that cannot proceed without the
decision.

| ID | Proposal | Evidence | Alternatives considered | Recommendation | Security impact | Operational impact | Dependencies | Owner approval | Blocks |
|---|---|---|---|---|---|---|---|---|---|
| **D1** | Create `app_private.auth_session_context` (one row per session; unique domain-separated hash; FK cascade; definer-only). | `models/identity.py:34-49`; V3/V6; §3.2 | Column on `auth_sessions`; reuse `auth_sessions.id`; reuse refresh hash | **Approve separate table** | Separates refresh/context secrets, removes hash reuse, allows runtime read revocation | New schema/table; no backfill; forced context issuance on refresh/login | D-Q1/D-Q3; Slice 1 | **Yes** | Phase 1 |
| **D2** | Revoke runtime `SELECT` on `auth_sessions`; move F2/F7/F8/F9 `EXECUTE` to `clinicflow_auth` only; keep tenant work on runtime. | `d2e4f7a1b903:242`; `d9c2e4b17f60:747`; `e4b7c1d9a206:220-230` | Revoke `SELECT` only; move functions only; keep both | **Approve both controls** | Closes N7 account takeover; restricts auth surface | Auth credential becomes mandatory for login/refresh/logout; separate DSN/availability; no runtime fallback | D-Q2, D-Q9, auth credential | **Yes** | G2 |
| **D3** | F9 v2 accepts `context_raw` and returns `(session_id, context_raw)`; F7 v2 accepts `new_context_raw` and returns `(user_id, status, session_id, new_context_raw)`; login/refresh bootstrap; orphan cleanup via F8. | `services/auth.py:65-97`; `d2e4f7a1b903:72-121`; `d9c2e4b17f60:127-205` | Reuse the refresh transaction; return hash; pass session id only | **Approve v2 contracts** | Deterministic proof issuance; no orphan live session | App/service contract change; refresh path code changes | D1, D2 | **Yes** | Phase 1 |
| **D4** | `begin_public_context` for anonymous public routes; no anonymous user identity; public projections remain definer-only. | `tenancy.py:87-178`; F3–F5 | Keep clinic GUC after F10; no public context (break child rows); expose only projections | **Approve setter + scope** | Removes caller-set clinic GUC from anonymous paths | Public route bootstrap change | D1, D-Q5 deferral | **Yes** | Phase 1 |
| **D5** | Per-backend `request_context` ledger with `backend_pid`/`backend_start`/`nonce`, delete-before-insert, 15-min TTL, definer-only sweep. | `session.py:59-80`; V18/V21 | GUC replay; session temp table; application cache | **Approve ledger** | Binds identity to backend generation; no cross-request bleed | Sweep job; transaction/session pooling only; no statement pooling | D1, D-Q6 | **Yes** | Phase 1 |
| **D6** | Enforce `REQUIRE_CONTEXT_PROOF`; `401` for missing/invalid proof, `403` for role denial, `503` for auth/ledger unavailability; no fallback. | `deps.py:30-49`; `main.py:145-157` | Fallback on auth outage; generic 401; retry with GUC | **Approve fail-closed mapping** | Prevents outage-driven fallback; no identity without proof | Client refresh behavior; 503 runbook; no graceful degradation | D3, D8 | **Yes** | Phase 1 |
| **D7** | `hide_parameters=True` on engines; sanitized error logging; no tokens/proofs/hashes/sids/nonces in logs. | `main.py:145-157`; V17; no `hide_parameters` today | App-level redaction only; debug logging in non-prod | **Approve** | Prevents proof/nonce leakage via SQL/logs | Log processing changes; incident forensics use correlation ids | D5 | **Yes** | G2 |
| **D8** | Maintenance-window cutover; strict `ver=2`; immediate rejection of proof-less access tokens; legacy refresh rotates once; no mixed app versions. | §6; `core/security.py:37-48` | Zero-downtime dual-write; dual token acceptance; rolling deploy | **Approve maintenance window** | Makes "no fallback" provable; avoids two identity authorities | Declared outage; worker stop; rollback window | D6, D-Q7 | **Yes** | Phase 1 |
| **D9** | Defer Q4 (role-aware policies) and Q5 (public projection rewrite) to Phase 2/3; no scope creep in Phase 1. | Architecture Phase 2/3; §7 | Pull role-aware patient policy forward (option A); rewrite public projections now | **Approve deferral** | Keeps Phase 1 minimal; patient residual remains (D10) | Phase 2 plan required; no Phase 1 role expansion | D10 | **Yes** | Phase 1 |
| **D10** | Decide whether the AC-11/N18 patient DB residual blocks G2. | `ec102d445fbc:255-268`; §7 | A (fix before G2); B (defer + restriction/compensating control); C (not a defect) | **B — defer, G2 `PARTIAL` until Phase 2 or written owner acceptance** | Residual remains at DB level; no current HTTP exposure | Regression gate/monitoring; Phase 2 policy work | D9, owner risk acceptance | **Yes** | G2 |

### 8.1 Register notes

- **D1 is the D-Q3 closure.** The proof is a dedicated 256-bit value, stored only as a
  domain-separated SHA-256 hash, in its own table. The session id (`sid`) is an identifier, not an
  authenticator.
- **D2 is the N7 closure.** It is not optional hardening. Without it, the design fails G2.
- **D3 is the contract that makes D1 usable.** Without it, no context row can be issued.
- **D4 and D5 are the "no GUC" enforcement.** Without them, anonymous or pooled paths can bypass
  the ledger.
- **D6 and D7 are failure/leakage controls.** They prevent an outage or a log from becoming an
  identity bypass.
- **D8 is operational.** It is not a security weakening; it is the only cutover that keeps the
  invariant.
- **D9/D10 are scope/risk decisions.** The engineering recommendation is B; the owner owns the
  residual acceptance.

### 8.2 Scope separation (no item silently moves phases)

| Phase | Included | Explicitly excluded |
|---|---|---|
| **Phase 1** | `app_private` context store; per-backend ledger; trusted setters/getters; `ver=2` tokens; platform bootstrap; F2/F7/F8/F9 auth-only + v2 contracts; N7 revokes; cutover; patient **HTTP** restriction and residual evidence | Role-aware DB policies, public projection rewrite, worker identity, registration/reset/verify, `auth_tokens` DML, `FORCE RLS` |
| **Phase 2** | Q4 role-aware policies; AC-11/N18 patient DB self-scope; D10 residual closure; policy-count reconciliation if the policy set changes | Auth lifecycle cutover (already Phase 1), worker (Phase 3) |
| **Phase 3** | Q5 public projection review; worker/outbox identity and P11; scheduled maintenance jobs that need context | Role-aware policies (Phase 2), registration/reset/verify (Phase 4b) |
| **Phase 4b** | Registration, forgot/reset/verify (B3); `auth_tokens` DML decision (B4) | `FORCE RLS` (Stage 5) |
| **Stage 5** | `FORCE RLS`; owner/definer bypass review; penetration test; per-tenant credential isolation | Phase 1 identity work |

An item in a later phase may be pulled forward only by a new owner decision that names the security
evidence and the schedule impact. It must not be smuggled into a Phase 1 slice as "hardening".

---

## §9 D-Q1, D-Q3, D-Q6–D-Q10 register

The IDs are carried from Phase 0.8B and the implementation decision brief. The wording below
supersedes 0.8A where it conflicts (notably Q3).

| ID | Decision | Proposal | Evidence | Alternatives | Recommendation | Security/operational impact | Dependencies | Owner approval | Blocks |
|---|---|---|---|---|---|---|---|---|---|
| **D-Q1** | New `app_private` schema/table + definer functions | Approve design now; implement Phase 1 | V1–V10; §3 | Column on `auth_sessions`; application-only context | **Approve** | New definer surface; total compromise if buggy; enables trusted identity | D-Q3; Slice 1 | **Yes** (schema) | Phase 1 |
| **D-Q3** | Phase 1 proof: `auth_sessions.id` or dedicated token | **Dedicated 256-bit hashed context token; `sid` is an identifier, not the proof** | `models/identity.py:34-49`; V3/V6 | Session id as proof; refresh hash; JWT `sub` only | **Approve dedicated token** | Stolen DB cannot mint proof; session id alone is not authority | D-Q1; D3 | **Yes** (schema/token semantics) | Phase 1 |
| **D-Q6** | Connection pooling mode | Session or transaction pooling; never statement pooling | V21; §6.4 | Statement pooling; no pooling | **Approve** | Statement pooling fails closed; PID/ledger re-bind required | D5; D8; infra confirmation | **Confirm** (platform/infra) | Deployment |
| **D-Q7** | Token cutover | **Stricter than 0.8A:** reject all `ver=1` access tokens immediately; legacy refresh rotates once through F7 v2; no dual-accept; optional full session revoke | `core/security.py:37-48`; §6.3 | 15-min dual-accept; full forced re-login; long grace | **Approve immediate rejection** (owner may choose full revoke) | Short re-auth wave; no proof-less window; support load | D6; D8 | **Yes** (product/comms) | Rollout |
| **D-Q8** | Legacy GUC names | Keep function names; replace bodies with ledger reads; stop reading/writing GUCs; grep gate in CI | `a6fc060e752a:25-38`; Q8 brief | Rename functions/rewrite policies; keep GUC compatibility | **Accept** (delegated to Architecture per Q8; owner acknowledgment recorded) | All policies keep working; test helpers must change | D1; Slice 2/4 | **Acknowledge** | Cleanup/CI |
| **D-Q9** | Auth session/token function ownership | `clinicflow_definer`-owned; `EXECUTE` only `clinicflow_auth` for F1/F2/F7/F8/F9; normalize `is_active_clinic_admin` ownership | V7/V8/V12; §5.4 | Keep runtime execute; split ownership | **Approve** | Auth credential is high-value; definer bug is total | D2; Slice 4 | **Yes** (new definer surface) | G2 |
| **D-Q10** | `FORCE RLS` in the same release | Defer to Stage 5 | Architecture Stage 5; 0 forced | Force now; force per-table | **Approve deferral** | Owners still bypass RLS; not a Phase 1 regression | Stage 5 plan | **Yes** (architecture) | Phase 4 |

### 9.1 Q-register notes

- **Q3 was the most dangerous wording in the predecessor set.** "Use the session id as the proof"
  and "store the proof in `auth_sessions.token_hash`" are both rejected. The session id is public
  metadata once it appears in a token; it is not an authenticator.
- **Q7 is deliberately stricter than the brief's earlier recommendation.** Immediate rejection of
  proof-less access tokens avoids a dual-accept window. The owner may instead mandate a full
  session reset at cutover; both are compatible with the design, but the latter is a larger
  support event.
- **Q8 is not an owner security decision** under the original brief; it is recorded here so the
  owner sees that policy function names are preserved and GUC reads/writes are removed.
- **Q10 deferral is not a claim that FORCE RLS is unnecessary.** It is a scope decision: table
  owners can still bypass RLS until Stage 5. G2 evidence must state this explicitly.

---

## §10 Phase 1 roadmap (four incremental slices)

Each slice is independently reviewable and reversible. No slice includes an unrelated feature
(role-aware policies, public projection rewrite, worker outbox, registration/reset/verify, or
`FORCE RLS`). All slices preserve the N1–N20 / P1–P15 IDs.

### Slice 1 — Context-store migration

| Field | Definition |
|---|---|
| Scope | `app_private` schema; `auth_session_context`; `request_context`; private validation functions; `begin_request_context`, `begin_clinic_context`, `begin_public_context`, `end_request_context`, `sweep_request_context`; indexes/RLS/ACLs; migration post-checks. |
| Files | New migration `backend/alembic/versions/<rev>_sr02_phase1_context_store.py`; DB tests `backend/tests/security/test_context_store.py`; no application code. |
| Functions | New private validators + the four setters/end + sweep. The public `app.current_*` getters are **not** replaced yet; policies are unchanged. |
| Migrations | One upgrade/downgrade pair. Downgrade drops the schema objects; no tenant data is touched. Never downgrade after Slice 4 has served traffic. |
| Prerequisites | Owner approval D1/D-Q1/D-Q3; disposable DB; migration role; no production traffic. |
| Credential | Migration role only. |
| Tests | Table/constraint/ACL assertions; setter happy path; wrong proof; expired proof; revoked session; inactive user; public clinic active/inactive; PID/`backend_start` mismatch; sweep bound. |
| Role verification | No runtime/platform/auth table grants; no `PUBLIC`; definer-only execute; `prosecdef` + `proconfig` asserted. |
| Rollback | Drop `app_private` objects. Safe while Slice 1 is the only deployed change (old app still uses GUCs). |
| Evidence | Catalog snapshot, migration log, test output, ACL matrix. |
| Next gate | Slice 2 code review. |

### Slice 2 — Trusted application context

| Field | Definition |
|---|---|
| Scope | `ver=2` access tokens (`sub`, `sid`, `ctx`, `iat`, `exp`, `jti`); typed identity; `get_request_db`/`get_platform_db` bootstrap; `after_begin` replay; `accesses_for_user` restore; `begin_clinic_context` in clinic resolution; `begin_public_context`; error mapping; `hide_parameters=True`; remove all `set_user_context` identity writes; F7/F9 v2 call sites. |
| Files | `backend/app/core/security.py`; `backend/app/api/deps.py`; `backend/app/db/session.py`; `backend/app/services/auth.py`; `backend/app/services/tenancy.py`; `backend/app/main.py`; `backend/app/config.py`; platform dependency/router wiring; `backend/app/worker.py` only to assert "no identity". Tests under `backend/tests/security/` and `backend/tests/api/`. |
| Functions | Getters/setters/end; F1/F2/F7/F8/F9 call contracts (v2); F12–F15 platform bootstrap (F11 remains runtime/app). |
| Migrations | None. The code is merged but **not deployed** until Slice 4. CI runs it against a disposable DB with the Slice 4 migration applied. |
| Prerequisites | Slice 1 merged; owner approvals D3/D4/D5/D6; auth/platform DSNs available in the test environment. |
| Credential | Runtime for tenant work; auth for the F1/F2/F7/F8/F9 lifecycle step; platform for F12–F15. Login/refresh explicitly switch auth → runtime to bootstrap context; no tenant query runs on the auth or platform credential. |
| Tests | Unit tests for token parsing/`ver` enforcement; session/context replay; `accesses_for_user` restore; error mapping; platform bootstrap; no `set_user_context` identity writes (grep gate); login/refresh/logout/me HTTP tests against the cutover DB. |
| Role verification | Runtime cannot execute auth functions; auth cannot table-read; platform has context setter/getter/end + F12–F15 only. |
| Rollback | Revert the code branch. No production state changed because it is not deployed. |
| Evidence | CI run, grep gate output, HTTP traces with secrets redacted. |
| Next gate | Slice 3 verification. |

### Slice 3 — Security verification

| Field | Definition |
|---|---|
| Scope | Execute AC-01–AC-20, N1–N20, P1–P15, N7a–N7o, PT-HTTP/DB tests, role/grant assertions, pool/concurrency/revocation/error tests, policy-count clarification. |
| Files | Test suites and `docs/security/evidence/` records; no production code. Test-only fixes are allowed only if they do not weaken an assertion; a mandatory test may not be skipped or `xfail`ed. |
| Functions | All functions under test; the full credential matrix. |
| Migrations | None (the disposable DB is built from the repository head plus the Slice 1/4 migrations). |
| Prerequisites | Slices 1–2; disposable `127.0.0.1:55432/clinicflow_rls_test`; sequential pytest; no host DB. |
| Credential | Test admin for setup; runtime/auth/platform/definer for probes. |
| Tests | Full AC/N/P matrix, N7 negative/positive, pool-reuse N7n, concurrency N7j, deactivation N7m, patient PT tests, error/no-leak tests. |
| Role verification | `has_table_privilege`/`has_function_privilege` for every role/function; `pg_policies` count; RLS table count; forced count; `pg_auth_members` for runtime→app. |
| Rollback | None; evidence is retained. A failed test blocks Slice 4. |
| Evidence | Test output, SQL transcripts, policy count, ACL matrix, CI artifact and commit/tree hash. |
| Next gate | G2 pre-cutover review. |

### Slice 4 — Controlled cutover

| Field | Definition |
|---|---|
| Scope | Replace `app.current_*` bodies with ledger reads; F2/F7/F8/F9 v2 contracts; revoke runtime `SELECT` on `auth_sessions`; move auth function `EXECUTE` to `clinicflow_auth`; ownership normalization; grant context setters/getters to runtime/platform; deploy the Phase 1 image; smoke; rollback readiness. |
| Files | Cutover migration `backend/alembic/versions/<rev>_sr02_phase1_cutover.py`; `docs/security/evidence/cutover_record.md`; deployment runbook; smoke script. No feature work. |
| Functions | `current_user_id`/`current_clinic_id`; F1/F2/F7/F8/F9; `is_active_clinic_admin` ownership; setters/end/getters; F11–F15 unchanged grants. |
| Migrations | One cutover migration with post-checks for ownership, `prosecdef`, `proconfig`, ACLs, and absence of `PUBLIC`. Downgrade exists for pre-traffic only; after traffic, roll forward only. |
| Prerequisites | Slices 1–3 green; all owner approvals; backup/PITR; worker stopped; no mixed app versions; pooling mode confirmed. |
| Credential | All four credentials; cutover performed by migration/admin, smoke by each role. |
| Tests | N7a–N7e, login/refresh/logout/me, cross-tenant, patient HTTP, public route, platform F12–F15, pool reuse, concurrency, error mapping. |
| Role verification | Catalog/ACL snapshot before and after; runtime `SELECT auth_sessions` denied; auth only F1/F2/F7/F8/F9; platform only F12–F15 + context; no `PUBLIC`. |
| Rollback | §6.5. Before traffic: restore backup/redeploy old. After traffic: no getter/revoke downgrade; roll forward or incident recovery. |
| Evidence | Cutover record, before/after catalog, smoke output, incident log, owner sign-off. |
| Next gate | G2 evaluation (still `PARTIAL` if D10 residual is open). |

---

## §11 G2 acceptance criteria

### 11.1 Gate definition

G2 may move from `PARTIAL` only when **every** mandatory row below is `PASS` with retained
evidence, or the owner has recorded a written, scoped acceptance for a documented residual (only
D10 is eligible for such acceptance in Phase 1). A recommendation, a design document, or a
green unit test does not satisfy a row.

| # | Criterion | Required evidence | Current status |
|---|---|---|---|
| G2-01 | Actual Alembic head equals the reviewed head, with a clean upgrade path from `d2e4f7a1b903`. | `alembic current`/`heads` output, migration log | `NOT RUN` (repo head `d2e4f7a1b903` is `VERIFIED IN SOURCE`) |
| G2-02 | Policy count is reconciled (29 tracker vs 30 architecture) and matches the intended set. | `pg_policies` count + names; written reconciliation | `NEEDS CLARIFICATION` / `NOT RUN` |
| G2-03 | RLS table count and forced-RLS count match the documented state (26 / 0 expected; re-verify). | `pg_class` query output | `NOT RUN` |
| G2-04 | Role membership and grants: runtime inherits app only; auth/platform have no table grants; definer owns auth/context functions; no `PUBLIC` execute. | `pg_auth_members`, `has_table_privilege`, `has_function_privilege` | `NOT RUN` |
| G2-05 | Proof validation: valid `(sid, ctx)` bootstraps; wrong/blank/legacy proof fails closed; no GUC fallback path exists in code or DB. | N7f/N7g + grep gate + setter tests | `NOT RUN` |
| G2-06 | No caller-set identity GUC is read by any authorization path; `app.current_*` are ledger-only. | Source grep + AC-02/N3/N4 | `NOT RUN` |
| G2-07 | N3: forged clinic GUC yields zero tenant rows and `current_clinic_id() IS NULL`. | DB transcript | `NOT RUN` (expected failure today) |
| G2-08 | N4: forged clinic GUC does not change `app.current_clinic_id()`. | DB transcript | `NOT RUN` |
| G2-09 | N7: runtime forged user GUC cannot read `auth_sessions` or victim `users` rows; full N7a–N7o. | DB transcript + HTTP tests | `NOT RUN` (current gap is a `BLOCKER`) |
| G2-10 | Cross-tenant: every tenant table returns 0 rows for a foreign clinic context; no write crosses the boundary. | AC matrix + table-by-table tests | `NOT RUN` |
| G2-11 | Patient-level: PT-HTTP-1–7 pass; PT-DB-1 records the residual; only self is visible over HTTP. | HTTP/DB transcripts | `NOT RUN`; residual under D10 |
| G2-12 | Revocation: logout, reset/reuse, admin revoke and deactivation invalidate access/refresh/context immediately (within the next request). | N7l/N7m + HTTP | `NOT RUN` |
| G2-13 | Pool reuse: a backend reused after request A does not carry A's context into request B. | N7n + pool test | `NOT RUN` |
| G2-14 | Concurrency: simultaneous refresh does not double-issue; the loser triggers reuse handling. | N7j | `NOT RUN` |
| G2-15 | Error mapping/no leakage: 401/403/503 semantics; no token/proof/hash/sid/nonce in logs or error bodies; `hide_parameters=True`. | Error tests + log capture | `NOT RUN` |
| G2-16 | Restricted runtime: runtime cannot execute F1/F2/F7/F8/F9, read `auth_sessions`/context tables, or alter security columns. | ACL matrix + negative probes | `NOT RUN` |
| G2-17 | HTTP suite: AC-01–AC-20, N1–N20, P1–P15 and the route-level tests pass on the cutover configuration. | CI artifact | `NOT RUN` |
| G2-18 | CI: mandatory suites run sequentially against the disposable DB; no skip/xfail; no host DB; evidence archived. | CI config + artifact | `NOT RUN` |
| G2-19 | Evidence retention: before/after catalog, test output, cutover record, owner approvals, residual acceptance. | Evidence index | `NOT RUN` |
| G2-20 | Patient residual decision (D10) is either Phase 2 complete or a written, scoped owner acceptance. | D10 record | `NEEDS OWNER DECISION` |

### 11.2 Mandatory-test rule

- No AC-01–AC-20, N1–N20, P1–P15, N7a–N7o or PT test may be marked `skip`, `xfail`, or
  "expected failure" to make G2 pass.
- `PT-DB-1` is the only test whose **target** property is knowingly unmet; it is recorded as
  residual evidence, never as a pass.
- A test that cannot run because of an environment defect is `BLOCKED`, not `PASS`.

### 11.3 Failure handling

1. Any mandatory `FAIL` blocks G2; the slice is not "conditionally complete".
2. Fix the defect, rerun the **full** affected suite on a clean disposable DB, and attach the new
   evidence. A partial rerun is not accepted for an authorization control.
3. A flaky test is a defect in the test or the control; it may not be quarantined. Rerun to
   distinguish flake from failure, then fix the root cause.
4. A migration post-check failure is a failed cutover: follow §6.5. Do not edit the migration to
   skip the check.
5. An owner acceptance can close only D10 (patient residual) and only in writing with scope,
   expiry/review date, and compensating controls. It cannot close N7, G2-04/05/06/09/16 or any
   `BLOCKER`.

---

## §12 Remaining owner decisions

Phase 0.8C resolves the engineering questions. The following decisions are **not** made by this
document and must be recorded before Phase 1 starts. "Approval" means a dated owner record that
names the decision and its conditions; a verbal "go ahead" is not sufficient for G2 evidence.

| # | Decision | Recommended resolution | Why the owner must decide | Blocks |
|---|---|---|---|---|
| O1 | D1/D-Q1/D-Q3: separate context table + dedicated 256-bit hashed proof | Approve §3.2 | New schema, new secret semantics, new definer surface | Phase 1 |
| O2 | D2/D-Q9: revoke runtime `auth_sessions` `SELECT`; move F2/F7/F8/F9 to auth; normalize ownership | Approve §4.3/§5.4 | Changes the credential model and auth availability | G2 |
| O3 | D3: F7/F9 v2 return contracts and orphan cleanup | Approve §3.3/§4.3 | API/service contract change | Phase 1 |
| O4 | D4/D-Q5: `begin_public_context`; no anonymous user identity; public projections stay definer-only | Approve §3.5 | Public-route behavior and scope | Phase 1 |
| O5 | D5/D-Q6: per-backend ledger, TTL, sweep; transaction/session pooling only | Approve §3.4; infra confirms pooling | Requires a sweep job and pooling discipline | Phase 1/deploy |
| O6 | D6: proof enforcement and 401/403/503 mapping; no fallback | Approve §3.6/§6.5 | Determines behavior during auth outages | Phase 1 |
| O7 | D7: `hide_parameters=True` and sanitized logging | Approve §3.6/§11 G2-15 | Changes logging/forensics | G2 |
| O8 | D8/D-Q7: maintenance window; strict `ver=2`; legacy refresh rotates once; optional full session revoke | Approve §6; choose "rotate" vs "revoke all" | User comms/support and outage window | Phase 1/rollout |
| O9 | D9: defer Q4/Q5 to Phase 2/3 | Approve §7/§10 | Scope control; patient residual remains | Phase 1 |
| O10 | D10: patient residual — B (defer with restriction + compensating control), A (fix before G2), or C (not a defect) | **B**, with G2 `PARTIAL` until Phase 2 or written acceptance | Risk acceptance and G2 claim | G2 |
| O11 | D-Q10: defer `FORCE RLS` to Stage 5 | Approve | Owners still bypass RLS until then | Phase 4 |
| O12 | Q8 acknowledgment: keep getter names, remove GUC reads/writes, add grep gate | Acknowledge (delegated) | CI/test-helper changes | Cleanup |

### 12.1 Approval conditions

1. **No approval is implied by this document.** The final verdict is a recommendation only.
2. O1–O9 and O11 are prerequisites for Phase 1. O10 and O12 may be recorded in parallel but must be
   closed before G2.
3. A deviation from a recommendation (for example, full session revocation at cutover, or option A
   for the patient residual) is allowed only if it is written down, scoped, and re-verified; it must
   not weaken N7, the no-GUC invariant, or the mandatory-test rule.
4. The owner must also confirm the operational prerequisites: disposable DB only, no host
   `5432`/`backend/.env`/`chalkmate-postgres`, sequential pytest, no downgrade of completed
   migrations, and no control weakened to make a test pass.

### 12.2 What is explicitly *not* being decided

- Phase 1 implementation start (this is the approval being requested, not granted).
- G2 pass (remains `PARTIAL`).
- Phase 2 role-aware policy work, public projection rewrite, worker outbox, registration/reset/verify,
  `auth_tokens` DML, or `FORCE RLS`.
- Any production-readiness claim or deployment date.

---

## §13 Residual risks

| ID | Risk | Likelihood | Impact | Mitigation in this design | Residual / owner |
|---|---|---|---|---|---|
| R1 | Definer bug in a setter/getter is a total identity compromise. | Low | Critical | Minimal bodies, pinned `search_path`, no dynamic SQL, no `PUBLIC`, migration assertions, independent review, N7 tests | Cannot be eliminated; definer is a trusted component |
| R2 | Compromise of `clinicflow_auth` allows arbitrary login/refresh/revoke. | Low–Medium | Critical | Separate DSN/secret, no table grants, function-only surface, rotation/alerting, no ledger | Auth credential is the highest-value secret; owner must fund controls |
| R3 | Access token carries the raw `ctx` proof, so a stolen token is a bearer compromise. | Medium | High | Short 15-min TTL, no replay claim, TLS, no logging, refresh rotation | Bearer-token risk remains until expiry |
| R4 | Statement pooling or an unexpected proxy breaks backend affinity. | Low | High | Fail closed; transaction/session pooling only; `backend_start` + TTL; deployment confirmation | Misconfiguration can cause 401/503, not impersonation |
| R5 | Sweep failure leaves expired ledger rows. | Medium | Low | Getters reject expired rows; bounded sweep; monitoring | Storage growth only; no authorization bypass |
| R6 | Platform context bootstrap is omitted or bypassed. | Low | High | X2 design, shared setter, F12 assert, N7o, platform role has no table grants | A bug would break platform (fail closed), not grant identity |
| R7 | Patient DB-level clinic-wide read remains. | Medium | Medium–High | B: HTTP role gate/self-scope, regression tests, monitoring; Phase 2 policy fix; G2 stays `PARTIAL` | Accepted residual only with written owner acceptance |
| R8 | Legacy refresh tokens/sessions during cutover. | Medium | Medium | F7 v2 rotates; expired/revoked rejected; optional full revoke; no `ver=1` access accepted | Users with no valid refresh must log in |
| R9 | `auth_tokens` DML remains runtime (B4). | Medium | Medium | Out of Phase 1 scope; token policy is self-scoped; no context proof added | Pre-existing residual; Phase 4b/Stage 5 |
| R10 | Registration/reset/verify remain blocked (B3). | High | Medium | Out of Phase 1; no weakening of RLS/guard to unblock | Pre-existing functional gap; Phase 4b |
| R11 | Worker has no user context (B6/P11). | High | Medium | Worker must not use identity getters; outbox work deferred | Pre-existing; Phase 3 |
| R12 | Policy count ambiguity (29 vs 30). | Medium | Low | G2-02 reconciliation; no count claim until catalog read | Evidence gap, not an exploit |
| R13 | `FORCE RLS` deferred; owners bypass RLS. | Medium | High | Q10 deferral; owner/definer review; Stage 5 | Table owners remain trusted; not a Phase 1 regression |
| R14 | Test harness cannot faithfully model pooling/roles. | Medium | Medium | Separate-role tests, disposable DB, sequential runs, evidence review | A green suite is necessary, not sufficient |
| R15 | "Proof" is misunderstood as replay-proof or as MFA. | Medium | Medium | Explicit non-claims; no sender constraint; TTL/rotation | Documentation/architecture risk |
| R16 | Mixed-version deploy or rollback reopens N7. | Low | Critical | Maintenance window, no mixed versions, rollback conditions §6.5, no getter downgrade after traffic | Operational discipline required |
| R17 | Proof/nonce/hash leakage via logs, traces or error bodies. | Medium | High | `hide_parameters=True`, sanitized handler, no secret logging, DB bind-parameter logging disabled/bounded, tests | Third-party APM and PostgreSQL logging must be configured not to capture bodies/headers/parameters |
| R18 | `is_active_clinic_admin` ownership normalization breaks policy execution. | Low | Medium | Ownership change + `EXECUTE` grant + recursion test; pinned `search_path` | Must be verified at cutover |

### 13.1 Residual-risk statement

The design reduces the N7 account-takeover path to a definer-only, proof-bound surface and removes
the caller-set identity GUC from authorization. It does **not** eliminate: bearer-token theft,
auth-credential compromise, definer compromise, the patient DB residual, owner `BYPASSRLS`, the
worker/registration gaps, or `auth_tokens` DML. Those are recorded, owned, and scheduled or
explicitly accepted; none is claimed as fixed.

---

## §14 Final verdict

**`READY FOR OWNER APPROVAL — PHASE 1`**

This verdict means: the Phase 0.8B design blockers are resolved at the design level, the source
evidence is consistent, and the remaining work is (a) owner approval of D1–D10 and
D-Q1/D-Q3/D-Q6–D-Q10 and (b) implementation and verification in Phase 1. It does **not** mean:

- Phase 1 is approved or started;
- G2 is passed (G2 remains **`PARTIAL`**);
- the patient DB residual is fixed or accepted (D10 is open; recommendation B);
- the system is production-ready;
- any AC/N/P test has passed (all are `NOT RUN`).

### 14.1 Conditions attached to the recommendation

1. Owner approvals O1–O9 and O11 are recorded before Slice 1/2 implementation; O10 before G2.
2. N7 is treated as a `BLOCKER` until N7a–N7o pass on the cutover configuration.
3. No caller-set identity GUC fallback is permitted at any point, including outages, rollback and
   emergency recovery.
4. The mandatory-test rule (§11.2) is enforced; no skip/xfail.
5. The disposable-DB safety rules are preserved; no host `5432`, `backend/.env`, or
   `chalkmate-postgres`; sequential pytest; no downgrade of completed migrations.
6. G2 cannot be marked complete while D10 is unresolved, unless the owner records a written,
   scoped acceptance.

### 14.2 What would change this verdict

- If the owner rejects D1, D2/D5 or D6, the design loses its proof binding, its N7 closure, or its
  fail-closed behavior → `NEEDS ADDITIONAL DESIGN WORK`.
- If the patient residual is treated as a release blocker for Phase 1 → `NEEDS ADDITIONAL DESIGN
  WORK` (option A would have to be pulled forward).
- If source inspection during implementation finds a further runtime path to `auth_sessions`,
  refresh hashes, or caller-set identity → `NOT READY — SECURITY BLOCKERS`.

### 14.3 Closing statement

Phase 0.8C is a documentation and design-resolution slice only. No database was contacted, no test
was run, and no code, migration, schema, role, grant, policy, function, credential, environment,
deployment, commit or push was performed. The predecessor reports remain historical. The next
action is the owner's decision record; Phase 1 must not start until it exists.

