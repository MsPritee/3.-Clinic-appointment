# CF-O12 S1-DESIGN Revision-3.2 — Additional Security Precision Review

**Task ID:** CF-O12-S1-DESIGN-REV3-2026-12-25  
**Date:** 2026-12-25  
**Mode:** Read-only source inspection + creation of one new documentation file only  
**Status:** TECHNICAL PRECISION REVIEW RECORD — NOT APPROVED, NOT IMPLEMENTED  
**Implementation authorization:** NOT GRANTED  
**Database rehearsal authorization:** NOT GRANTED (S2-REH remains NO-GO)  
**Gate closure:** NOT AUTHORIZED (O12/G1/G2 remain not closed)

---

## 0. Evidence and status classification legend

- **SOURCE CONFIRMED** — a fact directly established from inspected source/migration files.
- **SOURCE NOT FOUND IN INSPECTED PATH** — searched the inspected scope; no explicit statement found.
- **PARTIALLY VERIFIED** — a fact is supported only by some inspected evidence; the rest is unverified.
- **NOT VERIFIED** — source or permitted evidence is insufficient; no assumption is made.
- **OWNER DECISION REQUIRED** — requires explicit owner approval before implementation.
- **RUNTIME VERIFICATION REQUIRED** — the fact needs runtime execution evidence, which this task does not perform.
- **DEPLOYED-STATE VERIFICATION REQUIRED** — the fact needs a live database/catalog, which this task does not access.

## 1. Document identity and status

- Target: `docs/security/CF_O12_S1_DESIGN_REV3_2_ADDITIONAL_SECURITY_PRECISION_REVIEW_2026-12-25.md`
- Purpose: independent precision review of the five open items from Revision-3.1:
  A. Cleanup identity matching (`backend_pid` + `nonce` pairing),
  B. `clinicflow_public` ownership versus object privileges and role membership,
  C. JWT `sub` binding to `auth_sessions.user_id`,
  D. Revocation and freshness semantics of the trusted context getters,
  E. Consolidated unresolved decisions and prerequisites.

## 2. Scope and explicit exclusions

In scope: read-only inspection of the exact source/migration definitions and application call paths listed in the task.

Explicit exclusions: no DB/catalog connection, no runtime tests, no migrations/DB/roles/grants/policies/functions/config changes, no modification of Revision-3.1 or earlier documents, no owner-approval creation, no gate closure.

## 3. Sources inspected (read-only)

Migrations:
- `backend/alembic/versions/a23b00000001_a23b_caller_bound_context_cleanup.py`
- `backend/alembic/versions/a23p00000001_a23_trusted_context_lifecycle.py`
- `backend/alembic/versions/a23c00000001_a23c_retire_legacy_session_cleanup.py`
- `backend/alembic/versions/a1c0d1000001_a1_public_role_privilege_boundary.py`
- `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py`
- `backend/alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py`
- `backend/alembic/versions/f0a7c3b91e45_sr02_phase1_n7i_version2_session_context_contracts.py`
- `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py`
- `backend/alembic/versions/b5c100000001_b5_trusted_clinic_staff_identity.py`
- `backend/alembic/versions/a39c3680c0c7_initial_schema.py`

Code:
- `backend/app/db/session.py`
- `backend/app/api/deps.py`
- `backend/app/core/security.py`
- `backend/app/services/auth.py` (call sites of `invalidate_request_contexts`)

Search scope for `OWNER TO clinicflow_public`, `REASSIGN OWNED`, `GRANT ROLE` to `clinicflow_public`: all `backend/alembic/versions/*.py`.

## 4. Review A — Cleanup PID/nonce identity matching

### 4.1 SQL predicate semantics (SOURCE CONFIRMED)

`app.end_request_contexts(p_session_id uuid, p_nonces text[], p_backend_pids integer[] DEFAULT NULL)` body (`a23b00000001:74-83`):

```sql
DELETE FROM app_private.request_context rc
WHERE rc.session_id = p_session_id
  AND rc.nonce = ANY (p_nonces)
  AND (
      p_backend_pids IS NULL
      OR rc.backend_pid = ANY (p_backend_pids)
  );
```

This is a **conjunction of independent membership tests**, not a pairwise `(backend_pid, nonce)` equality test:
- row matches if `rc.session_id = p_session_id`,
- row matches if `rc.nonce` is any element of `p_nonces`,
- row matches if `p_backend_pids IS NULL` OR `rc.backend_pid` is any element of `p_backend_pids`.

**Therefore the SQL predicate does NOT enforce that a given row's `(backend_pid, nonce)` pair was supplied.** A row is deleted if its nonce happens to be in `p_nonces` and its pid happens to be in `p_backend_pids`, even if that exact pair was not supplied.

Function input validation (`a23b00000001:52-71`):
- `p_session_id` and `p_nonces` must be non-null;
- `p_nonces` cardinality must be between 1 and 64;
- every nonce must match `^[A-Za-z0-9_-]{16,64}$`;
- if `p_backend_pids` is supplied, its cardinality must equal `cardinality(p_nonces)`.

Duplicates in `p_nonces`/`p_backend_pids` are not rejected; missing `p_backend_pids` (NULL) bypasses the pid condition entirely.

### 4.2 Application caller behaviour (SOURCE CONFIRMED)

- `record_cleanup_identity` (`backend/app/db/session.py:86-117`) records exact `(backend_pid, nonce)` pairs in a set; duplicates are ignored (`if key in keys: return`) and the set is capped at 64 keys (`MAX_CLEANUP_KEYS`).
- `end_trusted_context` (`backend/app/db/session.py:157-247`) builds, from the sorted key set, `nonces = [nonce for _, nonce in ordered]` and `pids = [pid for pid, _ in ordered]` (`:202-204`) and calls `SELECT app.end_request_contexts(:s, :n, :p)` (`:209`).
- The caller therefore passes arrays that are positionally parallel by construction (same sorted key list split into two arrays), but the SQL does not use positional pairing; it uses `ANY` membership.
- Only application call site found: `backend/app/db/session.py:209`. Other matches are tests (`backend/tests/test_a23_nonce_cleanup.py`, `backend/tests/test_a23_b6_helper_rollback.py`) and documentation; they are not production callers.

### 4.3 Minimal illustrative example (fictional values)

Suppose the app recorded identities:
- (pid=1001, nonce='n1'), (pid=1002, nonce='n2')

The app calls with `p_session_id = S`, `p_nonces = ['n1','n2']`, `p_backend_pids = [1001,1002]`.

A row with `nonce='n1'` and `backend_pid=1002` (pair (1002,'n1') was never supplied) would still be deleted, because:
- `rc.nonce = 'n1'` matches `ANY (p_nonces)`,
- `rc.backend_pid = 1002` matches `ANY (p_backend_pids)`.

So the predicate can delete a row whose exact `(backend_pid, nonce)` pair was not supplied.

If `p_backend_pids IS NULL`, the pid condition is skipped: any row with a matching `session_id` and nonce is deleted.

### 4.4 Actual reachable security impact

- Over-deletion: the cleanup can delete ledger rows that were not recorded as identities of the calling request, if such rows exist (for example rows created by a different backend/request that happen to share a nonce or pid combination).
- Under-deletion: rows belonging to identities not supplied are not deleted (the predicate is not "pairwise exact").
- Because nonces are generated per request (`secrets.token_urlsafe(16)` in `deps.py:128`), cross-pair rows require either duplicate nonces across backends or unrecorded identities (e.g., beyond the 64-key cap). Source does not establish that such rows cannot exist.
- Runtime/deployed-state verification required to confirm reachability.

### 4.5 Required property a safe design would need (DESIGN PROPOSAL — NOT APPROVED)

A safe design would need the SQL predicate to constrain each row to a supplied `(backend_pid, nonce)` pair (e.g., `rc.backend_pid = ANY (p_backend_pids) AND rc.nonce = ANY (p_nonces) AND (pid,nonce) IN (SELECT unnest...)` style pairwise join), or pass a set of pairs.

## 5. Review B — `clinicflow_public`: ownership, privileges and membership

### 5.1 What the migrations source-establish

Role creation (`a1c0d1000001:55-69`):
- role `clinicflow_public` created idempotently with `LOGIN PASSWORD ... NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS`.

Privilege changes (`a1c0d1000001:71-86`):
- `REVOKE ALL ON ALL TABLES IN SCHEMA public FROM clinicflow_public`
- `REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM clinicflow_public`
- `REVOKE ALL ON FUNCTIONS IN SCHEMA public FROM clinicflow_public`
- `REVOKE ALL ON FUNCTIONS IN SCHEMA app FROM clinicflow_public`
- `REVOKE CREATE ON SCHEMA public, app, app_private FROM clinicflow_public`
- `ALTER DEFAULT PRIVILEGES ... REVOKE ALL ON TABLES/SEQUENCES/FUNCTIONS ...`
- `REVOKE ALL ON FUNCTION app.begin_public_context(uuid, text) FROM PUBLIC` (pseudo-role)
- `REVOKE ALL ON FUNCTION app.trusted_context_kind() FROM PUBLIC` (pseudo-role)

Grants (`a1c0d1000001:88-95`):
- `GRANT USAGE ON SCHEMA app TO clinicflow_public`
- for `app.public_clinic_profile(text)` and `app.public_clinic_directory()`: revoke from pseudo-role `public`, grant EXECUTE to `clinicflow_public`.

`begin_public_session` (`a1c0d1000001:97-138`):
- created, owner set to `clinicflow_definer`, `REVOKE ALL ... FROM PUBLIC`, `GRANT EXECUTE ... TO clinicflow_public` (lines 132-137).

### 5.2 Ownership

Search across all inspected migrations found:
- No `ALTER ... OWNER TO clinicflow_public`.
- No `REASSIGN OWNED` targeting `clinicflow_public`.
- No statement that would transfer ownership of any table, sequence, function, or schema to `clinicflow_public`.

**Correction to Revision-3.1:** `REVOKE ALL PRIVILEGES` on tables/sequences/functions does **not** revoke ownership. The source does not show any ownership operation for `clinicflow_public`; therefore the Revision-3.1 statement that the role has "no table/sequence/function/table-ownership/create privileges" is **not supported** by the inspected source. What is supported: the source revokes privileges and CREATE on schemas for the role; ownership is not addressed by these statements.

### 5.3 Role attributes and membership

- Attributes (source-defined): LOGIN, NOSUPERUSER, NOCREATEDB, NOCREATEROLE, NOINHERIT, NOBYPASSRLS.
- Membership: no `GRANT ROLE` / `ALTER ROLE ... ADD MEMBER` statements for `clinicflow_public` in the inspected migrations.
- Object privileges for the role (source-defined): none on tables/sequences/functions (revoked), `USAGE` on schema `app`, EXECUTE on `app.public_clinic_profile(text)`, `app.public_clinic_directory()`, `app.begin_public_session(text,text)`.

### 5.4 What remains unknown

Effective deployed role attributes, memberships, object ownership, and effective grants require catalog inspection; this task did not connect to a database. **DEPLOYED-STATE VERIFICATION REQUIRED.**

## 6. Review C — JWT `sub` to database session identity binding

### 6.1 Issuance path (SOURCE CONFIRMED)

`create_access_token(user_id, session_id, context_raw, ...)` sets the JWT payload with `"sub": str(user_id)`, `"sid": str(session_id)`, `"ctx": context_hash` (`backend/app/core/security.py:42-75`, specifically `:64-72`).

### 6.2 JWT validation (SOURCE CONFIRMED)

`decode_access_token` validates the token signature/type/version, then checks `sub` is a canonical UUID string, `sid` is a canonical UUID string, `ctx` is a 64-hex SHA-256 string, and `iat`/`exp` ordering (`backend/app/core/security.py:78-140`).

### 6.3 Application extraction

- `get_token_identity` (`backend/app/api/deps.py:53-79`) extracts `user_id` from `payload["sub"]` (UUID-validated at `:73-76`).
- `get_request_db` (`backend/app/api/deps.py:112-137`) extracts `session_id` from `payload["sid"]` (UUID-validated at `:115-119`), requires the `cf_ctx` cookie, calls `app.begin_request_context(:sid, :raw, :nonce)` (`:130-133`), and on success calls `set_user_context(db, identity)` using the JWT-derived `identity` (from `sub`) (`:136-137`).

### 6.4 Database side

`app.begin_request_context(p_sid uuid, p_context_raw text, p_nonce text)` (`f0a7c3b91e46:85-93`) receives only `p_sid`; it looks up `public.auth_sessions` by `s.id = p_sid` and uses `v_session.user_id` for the ledger row (`:114-123`, `:248-249`). The function's signature has no JWT `sub` parameter.

`auth_sessions.user_id` is `NOT NULL` with a FK to `users.id` (`a39c3680c0c7:142-165`).

### 6.5 Explicit comparison?

No explicit comparison between JWT `sub` and `auth_sessions.user_id` exists in the inspected path:
- The app never compares `identity` (JWT sub) with `v_session.user_id` before or after `begin_request_context`.
- The DB function never receives or compares the JWT subject.
- The app sets the legacy user GUC from the JWT `sub` (`set_user_context(db, identity)`), while the trusted ledger row's `user_id` comes from the DB session (`v_session.user_id`).

**Classification:** PARTIALLY VERIFIED / SOURCE NOT FOUND IN INSPECTED PATH (for the comparison). Issuance pairs `sub` and `sid` from the same `user_id`/`session_id` inputs (`core/security.py:42-75`), so legitimate issuance normally produces matching values, but the verification path does not re-check the equality. This remains **NOT VERIFIED** for mismatch rejection.

## 7. Review D — Revocation and freshness semantics

### 7.1 Getter freshness checks

Each trusted getter checks only:
- backend binding: `rc.backend_pid = pg_backend_pid()` and `rc.backend_start = pg_postmaster_start_time()`,
- the row's kind (or non-null user/clinic_id where applicable),
- `rc.expires_at > pg_catalog.now()`.

Getter SQL:
- `trusted_user_id()`: `f0a7c3b91e46:254-267` (kind='user', backend binding, expiry).
- `trusted_clinic_id()`: `f0a7c3b91e46:278-291` (kind IN ('user','clinic','public'), backend binding, expiry).
- `trusted_context_kind()`: `f0a7c3b91e46:302-313` (backend binding, expiry).
- `trusted_staff_clinic_id()`: `a20000000001:293-308` (kind IN ('user','clinic'), `user_id IS NOT NULL`, `clinic_id IS NOT NULL`, backend binding, expiry).
- `trusted_clinic_user_id()`: `b5c100000001:36-57` (kind='clinic', `user_id IS NOT NULL`, `clinic_id IS NOT NULL`, backend binding, expiry).
- None of these getters joins `auth_sessions`, `users`, `clinic_memberships`, or `clinics`.

### 7.2 What is rechecked at creation/binding

- `begin_request_context` validates (at mint): session exists, not revoked, not expired; user active; auth session context row exists, not expired; proof hash matches; then inserts the user row (`f0a7c3b91e46:101-174`).
- `begin_clinic_context` revalidates (at bind): existing user ledger row for the same nonce/backend, session valid, user active, context hash row valid, active clinic membership, active clinic; then deletes backend rows and inserts a `kind='clinic'` row copying user/session (`a20000000001:170-251`).
- `begin_public_session` validates slug/nonce and resolves an **active** clinic via `app.public_clinic_profile` (which filters `c.status = 'active'`; `d9c2e4b17f60:261-284`), then calls `app.begin_public_context` (`a1c0d1000001:112-127`).

### 7.3 Helpers that recheck live membership/clinic

- `is_active_clinic_admin_for_clinic_context(p_clinic_id uuid)` (`b5c100000001:60-99`) rechecks: `p_clinic_id IS NOT NULL`, active `clinic_memberships` row matching `p_clinic_id` and `user_id = app.trusted_clinic_user_id()`, and `p_clinic_id = app.trusted_staff_clinic_id()` plus an active clinic row.

### 7.4 Explicit invalidation paths

- `app.invalidate_request_contexts(p_token_hash text)` (`a20000000001:265-288`) deletes ledger rows whose session id belongs to a session with that token hash.
- Call sites in application code: `backend/app/services/auth.py:361` and `:424` (rotate/revoke paths).
- `app.auth_revoke_session(p_token_hash text)` (`f0a7c3b91e45:321-338`) sets `revoked_at = now()` on matching sessions and deletes their `auth_session_context` rows.

### 7.5 Guaranteed vs not guaranteed

Guaranteed by inspected source:
- Getter readability requires backend pid/start binding, correct kind, and unexpired row.
- Mint/bind paths validate session revocation/expiry, user active, context hash/expiry, membership and clinic active at the time of mint/bind.

Not established (no source evidence):
- Immediate revocation of already-minted ledger rows when a session is revoked, a user is deactivated, or membership/clinic status changes. The generic getters do not join `auth_sessions`/`users`/`clinic_memberships`/`clinics`, so they do not recheck those conditions on every call. Only explicit invalidation (`invalidate_request_contexts`) or TTL expiry removes rows.
- User deactivation (`users.is_active = false`) is only checked at `begin_request_context`/`begin_clinic_context` time.

**Classification:** SOURCE CONFIRMED for the checks listed; NOT VERIFIED for immediacy; RUNTIME VERIFICATION REQUIRED for behavior under live revocation/deactivation.

## 8. Review E — Consolidated unresolved decisions and prerequisites

| ID | Item | Current evidence | Unresolved | Required owner decision? |
|---|---|---|---|---|
| D3/D4 | Rehearsal boundary; disposable env definition; rollback/recreate rule | Revision-3.1 D | Not established | Yes |
| V-06/F15/A-01 | F15 audit actor provenance; A-01 boundaries | Rev3 FND-02/FND-19 | Not established | Yes |
| V-11 | Freshness/revocation contract | §7 above | Not established | Yes |
| N-04/R-05/F-14 | Public privilege boundaries; runtime role separation | §5 | Not established | Yes |
| F-09/F-11 | Downgrade unsafe as secure steady state; F-11 boundary | Revision-3.1 D | Not established | Yes |
| V-04 | Clinic boundary precision | Revision-3.1 | Not established | Yes |
| TRUSTED_USER continuity semantics | Generic user identity continuity across clinic bind | Rev3 FND-11 | Not established | Yes |
| Existing `trusted_clinic_user_id()` / `is_active_clinic_admin_for_clinic_context(uuid)` semantics | SOURCE CONFIRMED for clinic-context-only semantics | SOURCE CONFIRMED | Ownership/policy usage of these helpers | Yes (policy usage completeness needs catalog) |
| Post-revoke EXECUTE matrix | Exact role-by-role EXECUTE allow/deny | Partially source-defined | Not established | Yes |
| `authz_issuer` / `app_runtime` separation | No evidenced `authz_issuer` role | SOURCE NOT FOUND | Design proposal | Yes |
| OWN-02 numeric acceptance precision | Numeric expected set not explicitly owner-accepted | HISTORICAL EVIDENCE | Not established | Yes |
| N-02 rehearsal exception | Scope ambiguity | Not established | Not established | Yes |
| ANCHOR-1/3/4/5/6/7 | Evidence chain requirements | Not established | Not established | Yes |
| O10 / G2-20 | Patient-level isolation; residual risk disposition | Not established | Not established | Yes |
| Cleanup PID/nonce pairwise matching | Cross-pair deletion logically possible | SOURCE CONFIRMED (predicate is not pairwise) | Runtime reachability and safe-design decision | Yes (design change required; not approved) |
| `clinicflow_public` ownership claim | REVOKE ALL PRIVILEGES does not revoke ownership | SOURCE NOT FOUND (no ownership statement) | Ownership state unverified | Yes (correction + catalog verification) |
| JWT sub ↔ session user binding | No explicit comparison in inspected path | SOURCE NOT FOUND IN INSPECTED PATH | Not established | Yes (binding enforcement required) |
| Revocation immediacy for existing rows | Getters do not recheck session/user/membership/clinic | SOURCE CONFIRMED (no recheck) | Not established | Yes (V-11 decision) |

## 9. Evidence versus inference distinction

- **SOURCE CONFIRMED:** SQL/PLpgSQL bodies, grants/revokes, call-order facts, function signatures.
- **SOURCE NOT FOUND IN INSPECTED PATH:** explicit `sub == auth_sessions.user_id` comparison; ownership transfer to `clinicflow_public`; pairwise cleanup predicate; runtime immediacy of revocation.
- **INFERRED (not claimed as fact):** "legitimate issuance produces matching sub/sid" is an inference from issuance pairing; it is not a verification.
- **HISTORICAL EVIDENCE:** used only where cited (e.g., G2/Stage-0 policy counts).

## 10. Source-level limitations

- No DB/catalog access: deployed role attributes, memberships, object ownership, effective grants, and full policy inventory remain unverified.
- No runtime execution: reachability of cross-pair cleanup deletion and revocation immediacy are not proven.
- The exact set of production callers of `app.end_request_contexts` is limited to `backend/app/db/session.py:209` (other matches are tests/docs).

## 11. Git preservation and completion report

- Branch: `feature/clinicflow-security-architecture-preservation-1`
- HEAD: `541d8a7b239d28306f770fb52113f7b5b5425ec9`
- Pre-task Git status: dirty; preserved. Only new file after this task: `docs/security/CF_O12_S1_DESIGN_REV3_2_ADDITIONAL_SECURITY_PRECISION_REVIEW_2026-12-25.md`
- No code, database, migration, role, grant, policy, test, configuration, or deployment changes; no commit/push/stash/reset/clean/branch switch.

## 12. Final status distinction

- Revision-3.2 documentation: COMPLETE
- Source-level inspection: COMPLETE (for the inspected scope)
- Runtime verification: NOT PERFORMED
- Live database/catalog verification: NOT PERFORMED
- Deployed role/grant/ownership verification: NOT PERFORMED
- S2-REH authorization: NOT GRANTED BY THIS TASK
- O12: UNRESOLVED
- G1: OPEN
- G2: OPEN
- Production readiness: NOT ESTABLISHED

**Corrections recorded to Revision-3.1 (documentation only):**
1. The cleanup predicate is not pairwise `(backend_pid, nonce)`; it is independent membership.
2. `REVOKE ALL PRIVILEGES` does not establish loss of ownership for `clinicflow_public`.
3. No explicit `JWT sub == auth_sessions.user_id` comparison exists in the inspected path.
4. Generic trusted getters do not recheck session revocation, user active status, membership or clinic active status; only creation/binding paths and the clinic-admin helper do.
