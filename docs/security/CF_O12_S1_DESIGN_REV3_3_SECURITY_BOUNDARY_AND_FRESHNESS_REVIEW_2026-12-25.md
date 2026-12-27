# CF-O12 S1-DESIGN Revision-3.3 - Security Boundary and Freshness Review

**Task ID:** CF-O12-S1-DESIGN-REV3-2026-12-25
**Date:** 2026-12-25
**Mode:** Read-only source inspection + creation of one new documentation file only
**Status:** TECHNICAL PRECISION REVIEW RECORD - NOT APPROVED, NOT IMPLEMENTED
**Implementation authorization:** NOT GRANTED
**Database rehearsal authorization:** NOT GRANTED (S2-REH remains NO-GO)
**Gate closure:** NOT AUTHORIZED (O12/G1/G2 remain not closed)

---

## 0. Evidence and status classification legend

- SOURCE CONFIRMED - a fact directly established from inspected source or migration files.
- SOURCE NOT FOUND IN INSPECTED PATH - searched the inspected scope; no explicit statement found.
- PARTIALLY VERIFIED - a fact is supported only by some inspected evidence; the rest is unverified.
- NOT VERIFIED - source or permitted evidence is insufficient; no assumption is made.
- OWNER DECISION REQUIRED - requires explicit owner approval before implementation.
- RUNTIME VERIFICATION REQUIRED - the fact needs runtime execution evidence, which this task does not perform.
- DEPLOYED-STATE VERIFICATION REQUIRED - the fact needs a live database/catalog, which this task does not access.

## 1. Document identity and status

- Target: `docs/security/CF_O12_S1_DESIGN_REV3_3_SECURITY_BOUNDARY_AND_FRESHNESS_REVIEW_2026-12-25.md`
- Purpose: independent precision review of the five areas from the Revision-3.2 follow-up:
  1. Public-role privilege inventory completeness.
  2. Cleanup function EXECUTE permissions and caller boundary.
  3. Complete session/context invalidation call coverage.
  4. PostgreSQL transaction timestamp behavior and context expiry.
  5. Backend PID and server-start identity binding, including PID reuse.
- Revision-3.2 reference: `docs/security/CF_O12_S1_DESIGN_REV3_2_ADDITIONAL_SECURITY_PRECISION_REVIEW_2026-12-25.md`

## 2. Scope and explicit exclusions

In scope: read-only inspection of the exact migration definitions, application code call paths, and related source files.

Explicit exclusions: no DB/catalog connection, no runtime tests, no migrations/DB/roles/grants/policies/functions/config changes, no modification of Revision-3.2 or earlier documents, no owner-approval creation, no gate closure.

## 3. Sources inspected (read-only)

Migrations:
- `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py`
- `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py`
- `backend/alembic/versions/f0a7c3b91e45_sr02_phase1_n7i_version2_session_context_contracts.py`
- `backend/alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py`
- `backend/alembic/versions/f0a7c3b91e4b_sr02_phase1_stage4a_definer_contract_remediation.py`
- `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py`
- `backend/alembic/versions/b5c100000001_b5_trusted_clinic_staff_identity.py`
- `backend/alembic/versions/a21a00000001_a21a_trusted_clinic_admin_helper.py`
- `backend/alembic/versions/a21b00000001_a21b_trusted_platform_admin_helper.py`
- `backend/alembic/versions/a22g10000001_a22_group1_trusted_user_identity_policy_cutover.py`
- `backend/alembic/versions/a23b00000001_a23b_caller_bound_context_cleanup.py`
- `backend/alembic/versions/a23c00000001_a23c_retire_legacy_session_cleanup.py`
- `backend/alembic/versions/a23p00000001_a23_trusted_context_lifecycle.py`
- `backend/alembic/versions/a1c0d1000001_a1_public_role_privilege_boundary.py`
- `backend/alembic/versions/a39c3680c0c7_initial_schema.py`

Code:
- `backend/app/db/session.py`
- `backend/app/api/deps.py`
- `backend/app/core/security.py`
- `backend/app/services/auth.py`

Searches performed: repository-wide search over `backend/alembic/versions` for `OWNER TO clinicflow_public`, `REASSIGN OWNED`, `GRANT ROLE`, `transaction_timestamp()`, `statement_timestamp()`, `clock_timestamp()`.

## 4. Review A - Public-role privilege inventory completeness

### 4.1 Inventory (source-defined, migration `a1c0d1000001`)

| Privilege class | Object / scope | Source action | Migration and line | Conclusion limited to inspected source? |
|---|---|---|---|---|
| Role attribute | `clinicflow_public` | Created with `LOGIN PASSWORD ... NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS` | `a1c0d1000001` (CREATE ROLE statement) | SOURCE CONFIRMED |
| Schema CREATE | schemas `public`, `app`, `app_private` | `REVOKE CREATE ON SCHEMA ... FROM clinicflow_public` | `a1c0d1000001:77` | SOURCE CONFIRMED |
| Schema USAGE | schema `app` | `GRANT USAGE ON SCHEMA app TO clinicflow_public` | `a1c0d1000001:89` | SOURCE CONFIRMED |
| Table privileges | all tables in schema `public` | `REVOKE ALL ON ALL TABLES IN SCHEMA public FROM clinicflow_public` | `a1c0d1000001:73` | SOURCE CONFIRMED |
| Sequence privileges | all sequences in schema `public` | `REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM clinicflow_public` | `a1c0d1000001:74` | SOURCE CONFIRMED |
| Function privileges (public schema) | all functions in schema `public` | `REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM clinicflow_public` | `a1c0d1000001:75` | SOURCE CONFIRMED |
| Function privileges (app schema) | all functions in schema `app` | `REVOKE ALL ON ALL FUNCTIONS IN SCHEMA app FROM clinicflow_public` | `a1c0d1000001:76` | SOURCE CONFIRMED |
| Default privileges (tables, sequences, functions in schema `public`; tables and functions in schema `app`) | `ALTER DEFAULT PRIVILEGES ... REVOKE ALL ... FROM clinicflow_public` | `a1c0d1000001:78-82` | SOURCE CONFIRMED |
| PUBLIC EXECUTE revocation on `app.begin_public_context(uuid, text)` | `REVOKE ALL ON FUNCTION app.begin_public_context(uuid, text) FROM PUBLIC` | `a1c0d1000001:83` | SOURCE CONFIRMED |
| PUBLIC EXECUTE revocation on `app.trusted_context_kind()` | `REVOKE ALL ON FUNCTION app.trusted_context_kind() FROM PUBLIC` | `a1c0d1000001:84` | SOURCE CONFIRMED |
| EXECUTE on `app.public_clinic_profile(text)` | `REVOKE ALL ... FROM PUBLIC`, then `GRANT EXECUTE ... TO clinicflow_public` | `a1c0d1000001:92-95` | SOURCE CONFIRMED |
| EXECUTE on `app.public_clinic_directory()` | same allowlist pattern | `a1c0d1000001:92-95` | SOURCE CONFIRMED |
| EXECUTE on `app.begin_public_session(text, text)` | `REVOKE ALL ... FROM PUBLIC` (`a1c0d1000001:135`), then `GRANT EXECUTE ... TO clinicflow_public` (`a1c0d1000001:137`) | SOURCE CONFIRMED |
| EXECUTE on `app.begin_public_context(uuid, text)` to pseudo-role `PUBLIC` (intermediate) | `f0a7c3b91e46:244-246` (grant to `{APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, public`) | Superseded: revoked by `a1c0d1000001:83` | SOURCE CONFIRMED (intermediate state) |
| EXECUTE on `app.trusted_context_kind()` to pseudo-role `PUBLIC` (intermediate) | `f0a7c3b91e46:318-320` (grant to `{APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, clinicflow_platform, public`) | Superseded: revoked by `a1c0d1000001:84` | SOURCE CONFIRMED (intermediate state) |

Additional source-established facts:

- The `clinicflow_public` allowlist consists of `app.public_clinic_profile(text)`, `app.public_clinic_directory()`, and `app.begin_public_session(text, text)`; each receives EXECUTE only from `clinicflow_public`.
- No `OWNER TO clinicflow_public`, no `REASSIGN OWNED`, and no `GRANT ROLE` to `clinicflow_public` was found in the inspected migrations.
- Object ownership by `clinicflow_public` is NOT VERIFIED (requires catalog access).
- `clinicflow_public` role memberships: none found in inspected source (search found no `GRANT ROLE` to it).
- Downgrade of `a1c0d1000001` restores PUBLIC EXECUTE on `app.begin_public_context(uuid, text)` and `app.trusted_context_kind()`, revokes EXECUTE on the allowlist and `app.begin_public_session(text, text)` from `clinicflow_public`, revokes USAGE on schema `app`, and drops the role.

**Limit:** this inventory is source-defined only; effective deployed privileges are **DEPLOYED-STATE VERIFICATION REQUIRED**.

## 5. Review B - Cleanup function EXECUTE permissions and caller boundary

### 5.1 `app.end_request_context()` (no-arg)

- Defined: `f0a7c3b91e46:328-338`; `LANGUAGE sql`; `SECURITY DEFINER`; `SET search_path = pg_catalog, public, app_private` (line 332).
- Search path later pinned to `pg_catalog, public` by `f0a7c3b91e4b` (its `SEARCH_PATH_FUNCTIONS` list includes `app.end_request_context()`).
- Owner: `clinicflow_definer` (`f0a7c3b91e46:340`).
- `REVOKE ALL ... FROM PUBLIC` at `f0a7c3b91e46:341`.
- Grants EXECUTE to `{APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, clinicflow_platform` at `f0a7c3b91e46:343`.

### 5.2 `app.end_request_contexts(uuid, text[], integer[])`

- Defined: `a23b00000001:38-117`; `LANGUAGE plpgsql`; `SECURITY DEFINER`; `SET search_path = pg_catalog, public` (line 46).
- Input validation: `a23b00000001:52-71` (session id and nonce array required; nonce count between 1 and 64; nonce format check; `p_backend_pids` cardinality must equal nonce cardinality only when not NULL).
- Delete predicate: `a23b00000001:77-83`:
  `DELETE FROM app_private.request_context rc WHERE rc.session_id = p_session_id AND rc.nonce = ANY (p_nonces) AND (p_backend_pids IS NULL OR rc.backend_pid = ANY (p_backend_pids))`.
  This predicate is NOT pairwise: session, nonce and pid conditions are independent membership tests.
- Owner: `clinicflow_definer` (`a23b00000001:93`).
- `REVOKE ALL ... FROM PUBLIC` at `a23b00000001:95`.
- Grants EXECUTE to `clinicflow_rls_runtime` and `clinicflow_platform` at `a23b00000001:97-98`.
- No grant to `clinicflow_app`.

### 5.3 `app.end_session_contexts(uuid)`

- Created in `a23p00000001` (upgrade body); `LANGUAGE sql`; `SECURITY DEFINER`; `SET search_path = pg_catalog, public`.
- Grants EXECUTE to `clinicflow_app`, `clinicflow_rls_runtime`, `clinicflow_platform`, `clinicflow_auth`.
- Dropped by `a23c00000001` (revokes EXECUTE from those roles and drops the function).

### 5.4 Application call sites

- Only production call site: `backend/app/db/session.py:209` executes `SELECT app.end_request_contexts(:s, :n, :p)`, called from `end_trusted_context` (`backend/app/db/session.py:157-247`).
- Other matches are tests and documentation.

### 5.5 Effective caller role

The application engine uses `settings.database_url` (`backend/app/core/config.py:44`, default `postgresql+psycopg://clinicflow:clinicflow@localhost:5432/clinicflow`), so the effective connecting role is UNKNOWN from source; it is not established to be `clinicflow_rls_runtime` or `clinicflow_platform`.
The migration source grants EXECUTE on `app.end_request_contexts(uuid, text[], integer[])` only to RUNTIME (`clinicflow_rls_runtime`) and PLATFORM (`clinicflow_platform`).
Therefore the application call path's role is NOT ESTABLISHED; the effective deployed caller role requires catalog/runtime evidence.

### 5.6 `p_backend_pids = NULL`

The SQL allows it: when NULL, the pid condition is skipped (`a23b00000001:80-82`).
Whether any source-level caller passes NULL is not established: the only production caller (`session.py:209`) always supplies `pids` (built from the tracked key set). No other production caller was found.

### 5.7 Identity validation by the function

The function does NOT validate that the supplied session, pid and nonce belong to the invoking backend. It only checks array cardinalities/nonce formats and deletes rows matching `session_id = p_session_id AND nonce = ANY (p_nonces) AND (p_backend_pids IS NULL OR rc.backend_pid = ANY (p_backend_pids))`.
SECURITY DEFINER ownership does not itself enforce the trust boundary.

### 5.8 Reconciliation with Revision-3.2

Revision-3.2 found the predicate is not pairwise.
Review B adds: the only production caller passes arrays built from tracked `(pid, nonce)` pairs (positionally parallel by construction), but the SQL still does not enforce pairwise equality; and the function is not granted to the default app role.

## 6. Review C - Session/context invalidation call coverage

### 6.1 Lifecycle matrix

| Lifecycle event | Database state changed | Context invalidation called? | Exact call path | Evidence status |
|---|---|---|---|---|
| Session creation (`create_session` / `app.auth_create_session`) | Inserts `auth_sessions` row (user_id, token_hash, expires_at, revoked_at NULL) | No | `backend/app/services/auth.py` `create_session` -> `app.auth_create_session` (`d2e4f7a1b903`); no `invalidate_request_contexts` call | SOURCE CONFIRMED (creation only) |
| Context mint (`begin_request_context`) | Inserts `kind='user'` row in `app_private.request_context` | No (mint creates it) | `backend/app/api/deps.py` request path -> `app.begin_request_context(:sid,:raw,:nonce)` | SOURCE CONFIRMED |
| Token rotation (`rotate_session`) | Revokes old session, creates new session + new context | Yes | `backend/app/services/auth.py:360-363` -> `SELECT app.invalidate_request_contexts(:token_hash)` with old token hash | SOURCE CONFIRMED |
| Session revocation / logout (`revoke_session`) | `auth_sessions.revoked_at = now()`; deletes `auth_session_context` rows | Yes (both) | `backend/app/services/auth.py:423-430` -> `app.invalidate_request_contexts(:token_hash)` then `app.auth_revoke_session(:token_hash)` | SOURCE CONFIRMED |
| Password reset (`reset_password`) | Consumes reset token; does not revoke sessions | No | `backend/app/services/auth.py:471-498` -> `app.auth_consume_reset_token(:token_hash, :new_password_hash)` | SOURCE CONFIRMED (no invalidation call found) |
| User deactivation | Updates user row | No | No application-level path found in inspected scope | SOURCE NOT FOUND IN INSPECTED PATH |
| User deletion | `auth_sessions` rows deleted (FK `auth_sessions.user_id` -> `users.id ON DELETE CASCADE`); `request_context.session_id` -> `auth_sessions.id ON DELETE CASCADE` | Indirect (cascade) | DB FK cascades | SOURCE CONFIRMED (cascade) |
| Clinic membership deactivation | Updates membership row | No | No application-level path found in inspected scope | SOURCE NOT FOUND IN INSPECTED PATH |
| Clinic deactivation | Updates clinic row | No | No application-level path found in inspected scope | SOURCE NOT FOUND IN INSPECTED PATH |
| Context replacement (clinic bind / public context) | Deletes backend rows, inserts new `kind='clinic'` or `kind='public'` row | No (replacement happens at bind) | `app.begin_clinic_context` / `app.begin_public_context` | SOURCE CONFIRMED |
| Request completion / cleanup | Deletes tracked ledger rows via `app.end_request_contexts` | No (cleanup only) | `end_trusted_context` -> `backend/app/db/session.py:209` | SOURCE CONFIRMED |
| Failed request cleanup | Deletes tracked ledger rows if context was recorded; otherwise TTL fallback | Same as above | `backend/app/api/deps.py` `finally` path -> `end_trusted_context` | SOURCE CONFIRMED (partial: only if `set_trusted_user_context` was called) |

### 6.2 Invalidation function definitions

- `app.invalidate_request_contexts(p_token_hash text)` (`a20000000001:265-288`): deletes `request_context` rows whose `session_id` is in sessions with matching `token_hash`.
- `app.auth_revoke_session(p_token_hash text)` (`f0a7c3b91e45:321-338`, redefined at line 359): sets `revoked_at = now()` on matching sessions and deletes their `auth_session_context` rows.

**Limit:** coverage is established only for the inspected paths (rotation, revoke/logout, user deletion cascade). No repository-wide guarantee can be claimed.

## 7. Review D - PostgreSQL transaction timestamp and context expiry

### 7.1 Which timestamp expression is used

All inspected expiry checks and TTL computations use `pg_catalog.now()`:

- Getter expiry checks: `rc.expires_at > pg_catalog.now()` (`f0a7c3b91e46:266,290,313`; `a20000000001:183,307`; `b5c100000001:50`).
- Session/context validity checks: `v_session.expires_at <= pg_catalog.now()`, `v_context_expires <= pg_catalog.now()` (`f0a7c3b91e46:120,142`).
- `begin_request_context`: `expires_at = pg_catalog.now() + interval '15 minutes'` (`f0a7c3b91e46:173`).
- `begin_public_context`: `expires_at = pg_catalog.now() + interval '15 minutes'` (`f0a7c3b91e46:237`).
- `begin_clinic_context`: `expires_at = LEAST(v_session.expires_at, v_context_expires, pg_catalog.now() + interval '5 minutes')` (`a20000000001:132-136`).
- No occurrence of `transaction_timestamp()`, `statement_timestamp()`, or `clock_timestamp()` exists in the inspected migrations.

### 7.2 PostgreSQL semantics (general knowledge, not runtime-tested)

`now()` returns the start time of the current transaction, not the current time. Within a transaction, `now()` is constant.
Therefore, if a transaction begins before a context expires and the context expires while the transaction remains open, a getter called later in that same transaction still evaluates `expires_at > now()` using the transaction-start time, so the row still appears unexpired.

### 7.3 Hypothetical example

- Transaction begins at T0.
- A context row has `expires_at = T0 + 5 minutes`.
- At wall-clock T0 + 10 minutes, a getter runs inside the still-open transaction.
- The getter's predicate `rc.expires_at > pg_catalog.now()` evaluates `T0 + 5 minutes > T0`, which is TRUE because `now()` = T0 (the transaction start time).
- The row is therefore still considered unexpired, even though wall-clock time has passed the expiry. Only after the transaction ends (a new transaction with `now()` = current wall-clock time) would the predicate evaluate FALSE.

So the inspected expression does not enforce wall-clock expiry for statements executed within the same transaction that began before the expiry.

### 7.4 TTL values and refresh

- user/public context rows: 15 minutes (`f0a7c3b91e46:173,237`).
- clinic-bound rows: min(session expires_at, context expires_at, now() + 5 minutes) (`a20000000001:132-136`).
- Context replacement (begin_clinic_context/begin_public_context) deletes backend rows and inserts a new row with a fresh expiry (bounded by the same rules).

### 7.5 Application transaction behavior

The app uses SQLAlchemy sessions with explicit commit/rollback control; request dependencies roll back on exception.
However, a long-lived transaction could span the expiry boundary; source does not establish a rule preventing that.
Runtime behavior not tested.

### 7.6 Required security design decision (OWNER DECISION REQUIRED)

Whether expiry checks should use `clock_timestamp()` instead of `now()`, or whether transaction boundaries must be short, is a design decision not made in source.

## 8. Review E - Backend PID and server-start identity binding

### 8.1 How `backend_pid` and `backend_start` are captured

At insert time, the ledger row is populated with:

- `backend_pid = pg_catalog.pg_backend_pid()` (`f0a7c3b91e46:165`; `a20000000001:124`)
- `backend_start = pg_catalog.pg_postmaster_start_time()` (`f0a7c3b91e46:166`; `a20000000001:125`)

### 8.2 What the getters check

All trusted getters filter rows by the same two expressions:

`rc.backend_pid = pg_backend_pid() AND rc.backend_start = pg_postmaster_start_time()`

Examples: `app.trusted_user_id()`, `app.trusted_clinic_id()`, `app.trusted_context_kind()`, and `app.trusted_clinic_user_id()` (`b5c100000001:45-46`).

### 8.3 What `pg_postmaster_start_time()` represents

`pg_postmaster_start_time()` returns the time at which the current PostgreSQL server process (postmaster) started.
It is constant for the lifetime of the PostgreSQL server.
It is NOT an individual backend process start time.

### 8.4 PID reuse

Within one PostgreSQL server lifetime, the OS may reuse a PID after a backend exits.
Because `backend_start` is server-wide (not per-backend), a stale ledger row whose `backend_pid` matches a reused PID would still satisfy the backend identity predicate.
TTL (5 or 15 minutes) bounds how long such a stale row can authorize.

### 8.5 Threat-analysis table

| Scenario | Source evidence | Protection identified | Remaining uncertainty |
|---|---|---|---|
| Normal backend reuse | Getters match `backend_pid = pg_backend_pid()` and `backend_start = pg_postmaster_start_time()` | Row is tied to the current server's start time and current pid | PID reuse within server lifetime not excluded |
| Backend PID reuse | `backend_start` is server-start, not backend-start | TTL bounds staleness (5/15 min) | No source evidence that pid reuse is handled explicitly |
| PostgreSQL restart | `backend_start` is server-start; changes on restart | New server start time mismatches old rows | Requires runtime/catalog evidence |
| Stale context row | Getters require unexpired row (`expires_at > now()`) | TTL expiry makes row ineffective | Transaction `now()` semantics may delay expiry detection within a long transaction |
| Long-running transaction | All expiry checks use `now()` (transaction start time) | No wall-clock expiry enforcement within the transaction | Design decision needed (clock_timestamp or transaction boundary rules) |

A safe design property would need to be established: the identity binding must be unique per backend instance, or staleness must be enforced independently of `now()`.

## 9. Review F - Consolidated security acceptance checklist

Legend: PASS = established by source; PARTIAL = source supports part; BLOCKED = unresolved (owner decision or runtime/catalog evidence required).

| ID | Security property | Current evidence | Missing evidence or decision | Required owner approval? | Required verification type | Blocks S2-REH? | Blocks implementation? | Blocks G2? | Blocks gate closure? |
|---|---|---|---|---|---|---|---|---|---|
| CL-01 | Cleanup exact PID/nonce pair matching | Predicate is not pairwise (`session_id`, `nonce = ANY`, `backend_pid = ANY` are independent membership tests) | Reachability of cross-pair rows; safe-design property | Yes (design change) | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-02 | NULL PID-array behavior | SQL allows `p_backend_pids IS NULL` (pid condition skipped); only production caller is known to pass arrays | Caller behavior | Yes (clarify) | RUNTIME VERIFICATION REQUIRED | No | No | No | No |
| CL-03 | Cleanup function EXECUTE grants and caller identity | `end_request_contexts`: EXECUTE granted to RUNTIME and PLATFORM only; `end_request_context` (no-arg): EXECUTE granted to app/runtime/auth/platform; effective app caller role unknown | Effective app caller role; deployed catalog state | Yes | DEPLOYED-STATE VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-04 | Public-role privileges and ownership | Source-defined inventory in section 4; no ownership transfer statements found in inspected migrations | Deployed catalog state; whether `clinicflow_public` owns any object | Yes | DEPLOYED-STATE VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-05 | JWT sub to database session user binding | No explicit comparison between JWT `sub` and session user in inspected path | Binding enforcement | Yes | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-06 | Session revocation and user freshness | Getters do not recheck; mint/bind check at creation | Revocation immediacy; freshness contract | Yes (V-11) | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-07 | Membership and clinic freshness | Only admin helper rechecks; mint/bind check at creation | Freshness contract | Yes (V-11) | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-08 | Invalidation call coverage | Covered for rotation/revoke/logout/user deletion cascade; not for user deactivation/membership/clinic changes | Lifecycle matrix completeness | Yes | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-09 | Transaction timestamp expiry semantics | All expiry checks use `now()` (transaction start time) | Design choice (clock_timestamp) or transaction boundary rules | Yes | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-10 | Backend PID and server-start identity | Captured via `pg_backend_pid()` and `pg_postmaster_start_time()`; server-wide start; PID reuse within server lifetime theoretically possible | Uniqueness per backend instance; PID reuse handling | Yes (design decision) | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-11 | TRUSTED_USER continuity | Existing helpers are clinic-context-only; generic continuity unresolved | TRUSTED_USER contract | Yes | DEPLOYED-STATE VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-12 | `trusted_clinic_user_id()` / clinic-admin helper semantics | SOURCE CONFIRMED (clinic-context-only; admin helper rechecks membership/clinic) | Policy usage completeness | Yes (catalog) | DEPLOYED-STATE VERIFICATION REQUIRED | No | No | No | No |
| CL-13 | `authz_issuer` / `app_runtime` separation | No evidenced `authz_issuer` role | Role model decision | Yes | DEPLOYED-STATE VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-14 | Post-revoke EXECUTE matrix | Not established | Exact EXECUTE matrix after revocation | Yes | DEPLOYED-STATE VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-15 | V-06 / F15 audit actor provenance | Some paths use trusted admin gate; legacy GUC for audit actor | Actor contract | Yes (A-01/F15) | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-16 | D3 / D4 rehearsal prerequisites | Unresolved per Revision-3.1 | Not established | Yes | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-17 | V-11 freshness decision | Not established | Freshness contract | Yes | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-18 | N-04 / R-05 / F-14 public and runtime privilege boundaries | Public role privileges source-defined; runtime separation weak | Deployed state | Yes | DEPLOYED-STATE VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-19 | F-09 / F-11 downgrade and lifecycle requirements | Downgrade unsafe as secure steady state (Revision-3.1 D) | Not established | Yes | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-20 | V-04 clinic boundary precision | Not established | Boundary contract | Yes | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-21 | OWN-02 numeric acceptance criteria | Numeric set not explicitly owner-accepted | Numeric precision record | Yes | DEPLOYED-STATE VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-22 | N-02 rehearsal exception | Scope ambiguity | Not established | Yes | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-23 | ANCHOR-1 / 3 / 4 / 5 / 6 / 7 | Not established | Evidence chain | Yes | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-24 | O10 / G2-20 | Not established | O10/G2-20 criteria | Yes | DEPLOYED-STATE VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-25 | G2-11 patient-level isolation | Not established | O10 semantics | Yes | DEPLOYED-STATE VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-26 | Runtime transaction/rollback evidence | Source establishes statement/transaction semantics only | Runtime execution | No | RUNTIME VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-27 | Deployed database/catalog verification | Not accessed | Catalog evidence | No | DEPLOYED-STATE VERIFICATION REQUIRED | Yes | Yes | Yes | Yes |
| CL-28 | Any additional blockers found | None identified beyond CL-01 to CL-27 | Not established | Yes | NOT PERFORMED | Yes | Yes | Yes | Yes |

## 10. Evidence limitations

- No DB/catalog access: effective deployed privileges, role memberships, object ownership, effective cleanup caller role, and full invalidation coverage are unverified.
- No runtime execution: cross-pair cleanup reachability, revocation immediacy, PID-reuse effects, and transaction timestamp expiry behavior are not proven.
- Lifecycle invalidation coverage is established only for the inspected source paths.
- Absence of evidence is not evidence of absence; claims above are limited to the inspected source/migration files.

## 11. Overall technical verdict

- Revision-3.3 documentation: COMPLETE (for the inspected scope).
- Source inspection: PARTIAL overall (limited to the inspected scope).
- Runtime verification: NOT PERFORMED.
- Database/catalog verification: NOT PERFORMED.
- Deployed role/grant/ownership verification: NOT PERFORMED.
- S2-REH: NOT AUTHORIZED.
- O12: UNRESOLVED.
- G1: OPEN.
- G2: OPEN.
- Production readiness: NOT ESTABLISHED.

A completed documentation review is not implementation approval.

## 12. Git preservation report

- Branch: `feature/clinicflow-security-architecture-preservation-1`
- HEAD: `541d8a7b239d28306f770fb52113f7b5b5425ec9`
- Pre-task Git status: dirty. Modified: `frontend/tsconfig.app.tsbuildinfo`. Untracked: `Rustbeam/`, `backend/_err.txt`, `backend/_probe_n7o.out`, `backend/_probe_n7o.py`, `backend/_probe_stage4.out`, `backend/_rc3.txt`, `backend/_rc4.txt`, `backend/_tmp_checkport.py`, `docs/architecture-evolution/WP1_REVISION5_ERRATA_SIX_NARROW_POSTGRESQL_CORRECTNESS_CLARIFICATIONS.md`, `docs/research/`, `docs/security/*` (Revision-2/3/3.1/3.2 review docs, decision records, owner decision records, stage docs), `docs/sec`.
- Post-task Git status: identical to pre-task plus exactly one new untracked file: `docs/security/CF_O12_S1_DESIGN_REV3_3_SECURITY_BOUNDARY_AND_FRESHNESS_REVIEW_2026-12-25.md`.
- All pre-existing modified/untracked files preserved; no file was removed, overwritten, stashed, reset, restored, committed or pushed.
- No code, database, migration, role, grant, policy, test, configuration, or deployment changes; no commit/push/stash/reset/clean/branch switch.
