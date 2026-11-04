# SR-02 Phase 0, Slice 0.8A — Trusted Identity Design Decisions and Implementation Specification

**Status:** **COMPLETE** (design specification phase — documentation and design validation only).
**Date:** 2026-11-03
**Authorisation:** Phase 0.8A mission (owner-approved execution brief).
**Type:** Design specification. **No implementation, migration, schema, role, grant, policy, function,
application-behaviour, test, database or deployment change was performed in this slice.**
**Gate:** G2 remains **`PARTIAL`**.
**Predecessor:** `docs/security/SR02_PHASE0_SLICE_0_08.md` — final readiness verdict
`READY AFTER SPECIFIED DESIGN DECISIONS`.

---

## §1 Executive summary

Phase 0.8 concluded that the approved trusted-context architecture is **fundamentally viable and
design-supported** and selected the verdict **`READY AFTER SPECIFIED DESIGN DECISIONS`**.

Phase 0.8A formalises that decision into a precise, implementation-ready technical specification for
Phase 1 by resolving, as far as the approved sources allow, the pending design decisions and performing
the mandatory technical analyses.

### 1.1 Design decisions formalised in this specification

| Ref | Decision under formalisation | Phase 0.8 position | Phase 0.8A specification |
|---|---|---|---|
| Q1 | Protected schema and context ledger (`app_private`) | Design approved in principle; owner decision required for implementation | **Proposed** in §3: `app_private`, owner `clinicflow_definer`, `app_private.request_context` keyed by `(pg_backend_pid(), nonce)`, TTL, definer setters/getters/cleanup. |
| Q3 | Trusted proof and token lifecycle | Owner decision required (recommend dedicated 256-bit hashed context token; `sid` interim) | **Proposed** in §4: dedicated token generated at login, stored as SHA-256 hash, carried in access token as proof, validated by definer against live session; rotation/revocation semantics specified. |
| Q6 | Connection pooling | Confirm session/transaction pooling; reject statement pooling | **Proposed** in §5: transaction pooling; full lifecycle specified; statement pooling rejected. |
| Q7 | Authentication cutover | Owner decision required (force re-login within 15-min TTL; no permanent fallback) | **Proposed** in §9: staged cutover; never fall back to caller-settable identity GUCs. |
| Q8 | Legacy GUC removal | Architecture delegated the decision; design direction: keep names, stop reading/writing GUCs | **Proposed** in §10: classify uses; Phase 1 design must ensure no RLS authorisation decision depends on caller-settable identity GUC. |
| Q9 | SECURITY DEFINER ownership | Owner decision required (Phase 0.6 implemented the auth half) | **Proposed** in §11: normalise existing identity/clinic getters to `clinicflow_definer`; full function matrix. |
| Q10 | FORCE RLS | Defer to Stage 5 | **Decided** in §12: defer; no change now. |

### 1.2 Mandatory technical analyses formalised

- §6 — backend PID reuse: mitigated by fresh per-transaction nonce + `(backend_pid, nonce)` PK + TTL.
- §7 — proof replay: governed by session state; nonce governs context freshness; bearer theft residual.
- §8 — transaction cleanup: rollback + TTL + explicit cleanup; not reliant solely on application cleanup.

### 1.3 Phase 1 implementation sequence (proposed)

Dependency-ordered, small, independently testable slices (§14).

### 1.4 Acceptance-test expansion (proposed)

AC-01–AC-20 / N1–N20 / P1–P15 mapping expanded with Phase 1 cases (§15).

---

## §2 Source documents inspected

| Document | Role | Classification |
|---|---|---|
| `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md` | Primary design source (target boundary, mechanisms, invariants, AC) | Design: `PROPOSED` (Phase 1 objects); DB-state facts: `DOCUMENTED ONLY` (captured at head `d9c2e4b17f60`) |
| `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` | Q1–Q10 answers, Phase 0 breakdown, B1–B10, AC mapping | Design decisions: `VERIFIED IN SOURCE`; Phase 0 scope: `VERIFIED IN SOURCE` |
| `docs/security/SR02_PHASE0_SLICE_0_08.md` | Phase 0.8 readiness verdict and design assessment | `VERIFIED IN SOURCE` (this phase) |
| `docs/security/SR02_PHASE0_SLICE_0_06.md` | Phase 0.6 session-creation implementation | `VERIFIED IN SOURCE` |
| `docs/security/SR02_PHASE0_SLICE_0_07.md` | Phase 0.7 negative-test programme | `VERIFIED IN SOURCE` |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Live status, G2, head | `VERIFIED IN SOURCE` |

Application sources inspected (read-only): `app/db/session.py`, `app/api/deps.py`, `app/api/v1/auth.py`,
`app/api/v1/platform.py`, `app/services/auth.py`, `app/services/tenancy.py`, `app/core/security.py`,
`app/db/rls.py`, `app/core/rls_middleware.py`, `app/worker.py`.

Migration sources inspected (read-only): the SR-02 migrations through head `d2e4f7a1b903`.

---

## §3 Decision Q1 — Protected schema and context ledger (proposal)

### 3.1 Proposed schema

```sql
CREATE SCHEMA IF NOT EXISTS app_private AUTHORIZATION clinicflow_definer;
REVOKE ALL ON SCHEMA app_private FROM PUBLIC;
-- no USAGE grant to clinicflow_app / clinicflow_rls_runtime / clinicflow_auth / clinicflow_platform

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
CREATE INDEX request_context_expiry_idx ON app_private.request_context (expires_at);
ALTER TABLE app_private.request_context ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_private.request_context FROM PUBLIC;
-- owner (clinicflow_definer) bypasses RLS; no policy required; do not FORCE RLS
```

### 3.2 Design properties

- Backend connection identification: `pg_backend_pid()` at the time the definer setter writes the row.
- Nonce storage: random transaction-local value (`app.context_nonce` via `set_config(..., true)`); not
  secret; lookup key only.
- Context expiry: `expires_at` (proposed TTL 5 minutes), refreshed per transaction via `after_begin`.
- Session/proof association: proof validated against the live auth session before the ledger row is
  written; the raw proof is not stored in the ledger, only the verified user/clinic/kind fields.
- Cleanup: `app.end_request_context(nonce)` deletes the row; TTL sweep removes expired rows; transaction
  rollback removes the row.
- Runtime access restrictions: no schema USAGE / table grants for runtime, app, auth, platform; setters
  are `SECURITY DEFINER` and reachable only through approved EXECUTE grants.

### 3.3 Why credentials cannot read/write the ledger

- Runtime/app/auth/platform hold no `USAGE` on `app_private`, no table privileges, and no write path to
  the table; direct DML fails `42501`.
- Only definer-owned functions (`clinicflow_definer`) read/write through definer authority, and those
  functions validate a proof first.

### 3.4 Proposed SECURITY DEFINER functions accessing the ledger

- `app.begin_request_context(p_session_proof text, p_nonce text) RETURNS TABLE (user_id uuid)`
- `app.begin_clinic_context(p_clinic_id uuid, p_nonce text) RETURNS TABLE (clinic_id uuid, role text, patient_id uuid, doctor_id uuid)`
- `app.end_request_context(p_nonce text) RETURNS void`
- `app.current_user_id() / app.current_clinic_id()` (existing names, re-pointed at the ledger)
- `app.current_membership_role() / current_patient_id() / current_doctor_id()`
- `app.current_security_update_allowed()`

Proposed rules for each: owner `clinicflow_definer`; `SECURITY DEFINER`; pinned `search_path`;
fully qualified references; no dynamic SQL; `REVOKE ALL FROM PUBLIC`; intended grantees only; definer
bypasses RLS; minimum privileges.

---

## §4 Decision Q3 — Trusted proof and token lifecycle (proposal)

### 4.1 Recommendation

**Adopt the dedicated 256-bit random context token, stored as a SHA-256 hash, associated with a valid
authentication session.** Use `sid` (session id) only as an interim mechanism if a phased rollout requires
it; the final design is the dedicated token.

### 4.2 Specification

1. **When the raw context token is generated:** at successful login, in the auth path after password
   verification, alongside the refresh session.
2. **Which component generates it:** the application (`backend/app/services/auth.py` login flow), using
   a cryptographically secure random generator.
3. **Where the raw token is stored or transmitted:** in the access-token proof claim (`ctx`) and/or the
   refresh-rotation path; never in URLs, logs, or DB rows in raw form.
4. **Whether it is included in the access token or supplied separately:** included as a proof claim in
   the access token (Phase 1); refresh rotation issues a successor proof.
5. **Whether the database stores only a hash:** yes — SHA-256 of the raw token, in the associated session
   record / context token hash column.
6. **How the database validates the token:** definer hashes the presented proof and matches it to a live
   session row (`token_hash`), then checks `revoked_at`, `expires_at`, `users.is_active`.
7. **How the token is associated with the user and session:** via the token hash → session row → user id.
8. **How expiry and revocation work:** session `expires_at` / `revoked_at`; context TTL; definer fail-closed.
9. **How refresh rotation affects the context proof:** F7 revokes the old session and issues a new token
   hash/proof; reuse of the old proof triggers family revocation.
10. **How logout invalidates it:** F8 revokes the session; proof becomes invalid.
11. **How stolen proof is handled:** bearer semantics; theft = impersonation; mitigated by short access
    TTL, rotation, revocation; sender-constrained tokens deferred (Phase 2).
12. **Whether proof reuse is allowed within the intended session:** yes for the legitimate holder
    (proof ↔ session); governed by session state.
13. **Whether proof reuse from another connection is allowed:** allowed if the session is valid — bearer,
    session-bound semantics; nonce prevents context confusion, not proof theft.
14. **How token replacement and rotation work:** on refresh, new proof/token; old proof rejected.
15. **How proof material is prevented from appearing in logs, errors, traces:** never log raw token/proof;
    controlled error messages; redaction.

### 4.3 Comparison

| Option | Assessment |
|---|---|
| Dedicated random context token | Recommended (Phase 0.8A); hash-at-rest; revocation by hash; better theft resistance. |
| Session-bound proof from refresh/session secret | Interim; simpler; sid as interim. |
| Access-token-signed proof | Viable alternative; shared secret; replay within TTL; more complex. |

### 4.4 Distinctions

- **Proof authentication:** definer verifies proof → session → user.
- **Proof replay:** session-state governed; nonce governs context freshness.
- **Request nonce uniqueness:** enforced per transaction (PK + fresh random).
- **Session revocation:** session row `revoked_at`; F7/F8.

### 4.5 Residual risk

Sender-constrained tokens deferred → stolen proof remains a session-level risk.

---

## §5 Decision Q6 — Connection pooling (proposal)

### 5.1 Recommendation

Transaction pooling; reject statement pooling.

### 5.2 Complete lifecycle

1. Checkout: app session from runtime pool; `after_begin` on first transaction.
2. Transaction start.
3. Proof validation: definer `begin_request_context`.
4. Nonce creation: app random 128-bit nonce; `set_config('app.context_nonce', nonce, true)`.
5. Trusted context established: definer writes ledger row.
6. Clinic membership validation: definer `begin_clinic_context` (after app-level `resolve_clinic`).
7. RLS queries: policies → definer getters → ledger by `(pg_backend_pid(), nonce)`.
8. Commit or rollback.
9. Cleanup: `end_request_context` on success; rollback on failure; TTL sweep.
10. Connection return: rollback/close; no nonce/row retained.

### 5.3 Guarantees and incompatibilities

- Same backend PID during transaction: yes (single backend executing the transaction).
- Nonce transaction-local: yes (`set_config(..., true)`), cleared at transaction end; `after_begin`
  re-applies per new transaction.
- Exception/cancellation/error: rollback; context row removed.
- Connection drop: rollback on close; TTL.
- Stale context: none retained after transaction end.
- PgBouncer transaction pooling: supported (setter/getter same transaction).
- Statement pooling: incompatible (setter/getter split across backends).

---

## §6 Technical analysis — backend PID reuse

- Old row can match a new connection only if the nonce were reused; design generates a fresh random
  nonce per transaction → PK `(backend_pid, nonce)` cannot collide with an old row for a new context.
- Fresh nonce generation: cryptographically random per transaction.
- Nonce uniqueness: DB PK `(backend_pid, nonce)` + fresh generation.
- Old rows invalidated by: transaction rollback, explicit cleanup, TTL.
- TTL: cleanup + authorization (fail closed on expiry).
- Connection-generation identifier: not required under this design; recommend retaining fresh-nonce + PK.

---

## §7 Technical analysis — proof replay

| Attack | Expected behaviour | Enforcing mechanism |
|---|---|---|
| Same proof, same connection, new transaction | Legitimate holder flow; new nonce/context | Nonce uniqueness; proof ↔ session validity |
| Same proof, different connection | Allowed if session valid (bearer) | Session state (revoked_at/expires_at); theft residual |
| Same proof, different clinic | Membership check per clinic | `begin_clinic_context` |
| Same proof after logout | Rejected | F8 revocation |
| Same proof after refresh rotation | Old proof rejected; family revoke | F7 |
| Same proof after user deactivation | Rejected | `is_active` check |
| Same proof after membership revocation | Rejected | membership check |
| Captured proof replayed before expiry | Treated as holder activity if session valid; otherwise theft | Session state; sender constraints deferred |

---

## §8 Technical analysis — transaction cleanup

- Context row written in same transaction as proof validation and queries; rollback removes it.
- Successful commit: nonce cleared (tx-local); explicit cleanup via `end_request_context`.
- Explicit rollback / exception / DB error / cancellation / connection termination: rollback; row removed.
- Pool checkout after previous request: nonce cleared; no stale context.
- Pool return after failed request: rollback.
- Design does not rely solely on application cleanup: rollback + TTL are DB-enforced.

---

## §9 Decision Q7 — Authentication cutover (proposal)

- Staged rollout: Phase 0 (current) → Phase 1 DB context store + app proof tokens → cutover.
- Cutover: force re-login (within 15-min access TTL); proof-less tokens rejected after window; no GUF fallback.
- Rollback: reverting to prior app version reintroduces GUF identity path → treat as security event.

---

## §10 Decision Q8 — Legacy GUC removal (proposal)

- `app.current_user_id` / `app.current_clinic_id`: production identity authority → replace in Phase 1.
- `app.allow_user_security_update`: interim security guard → replace with context field.
- `app.context_nonce`: lookup key (Phase 1), not authority.
- Final Phase 1 design: no RLS authorisation decision depends on a caller-settable identity GUC.

---

## §11 Decision Q9 — SECURITY DEFINER ownership (proposal)

Function matrix rows (owner / SEI / search_path / fully-qualified / PUBLIC EXECUTE / grantees / dynamic SQL / bypasses RLS / min privileges):

| Function | Owner | SEI | search_path | PUBLIC EXECUTE | Grantees | Dynamic SQL | Bypasses RLS | Min privileges |
|---|---|---|---|---|---|---|---|---|
| `app.current_user_id()` | `clinicflow_definer` (proposed) | DEF DEFINER (proposed) | pinned (proposed) | no | runtime (app) | no | yes | ledger read via definer |
| `app.current_clinic_id()` | `clinicflow_definer` (proposed) | DEF DEFINER (proposed) | pinned (proposed) | no | runtime (app) | no | yes | ledger read via definer |
| `app.is_active_clinic_admin(uuid)` | `clinicflow_definer` (proposed) | DEF DEFINER | pinned | no | runtime | no | yes | memberships via definer |
| `app.begin_request_context(...)` | `clinicflow_definer` | DEF DEFINER | pinned | no | runtime (app) | no | yes | ledger write via definer |
| `app.begin_clinic_context(...)` | `clinicflow_definer` | DEF DEFINER | pinned | no | runtime (app) | no | yes | ledger write via definer |
| `app.end_request_context(...)` | `clinicflow_definer` | DEF DEFINER | pinned | no | runtime (app) | no | yes | ledger delete via definer |
| `app.auth_credential_for_login(text)` | `clinicflow_definer` (0.3) | DEF DEFINER | pinned | no | auth | no | yes | users via definer |
| `app.auth_create_session(...)` | `clinicflow_definer` (0.6) | DEF DEFINER | pinned | no | auth | no | yes | auth_sessions via definer |
| F7/F8, F11–F15 | `clinicflow_definer` | DEF DEFINER | pinned | no | app/runtime/auth/platform per function | no | yes | per design |

- Normalising existing getters from migration-superuser ownership to `clinicflow_definer` is the design
  prerequisite (B7); no change made in Phase 0.8A.

---

## §12 Decision Q10 — FORCE RLS (decision)

Defer to Stage 5; do not enable in Phase 1. Rationale: definer holds `BYPASSRLS`; `FORCE RLS` affects
owners/migration role and is a broad change not required to close the GUF root cause.

---

## §13 Credential matrix (final proposed)

| Principal | LOGIN | SUPER | BYPASSRLS | INHERIT | CREATEROLE | CREATEDB | Table access | Schema access | Function EXECUTE | Prohibited |
|---|---|---|---|---|---|---|---|---|---|---|
| `clinicflow_definer` | no | no | yes | no | no | no | owns ledger + auth tables DML needed | `app_private` | context/auth/platform setters via definer | n/a (owner) |
| `clinicflow_rls_runtime` | yes | no | no | no | no | no | tenant DML via `clinicflow_app`; no ledger write | `app` (no `app_private`) | context getters/setters, `is_active_clinic_admin`, F2/F7/F8/F11 | F1, F12–F15, auth-session DML, ledger write |
| `clinicflow_app` | no | no | no | – | no | no | tenant DML | `public`, `app` | F2/F7/F8/F11 | F1, F12–F15, auth-session DML, ledger |
| `clinicflow_auth` | yes | no | no | no | no | no | none | `app` | F1, `auth_create_session` | tenant DML, platform, ledger |
| `clinicflow_platform` | yes | no | no | no | no | no | none | `app` | F11–F15 | tenant DML, auth, ledger |
| `clinicflow_worker` (proposed) | yes | no | no | no | no | no | outbox claims only | `app` | F19-claim/sweep | tenant DML, auth, ledger |

---

## §14 Phase 1 implementation plan (proposed)

1. **Slice 0 — design approvals:** owner approval of Q1/Q3/Q6/Q7/Q8/Q9/Q10 (this specification).
2. **Slice 1 — context store migration:** `app_private` schema/table + cleanup + setters/getters.
3. **Slice 2 — application changes:** proof-bearing tokens; nonce + setter in `after_begin`;
   `begin_request_context` / `begin_clinic_context`; DB-authoritative user; cleanup; guard.
4. **Slice 3 — tests:** `test_sr02_trusted_context.py` + AC/N/P execution.
5. **Slice 4 — cutover:** force re-login; reject proof-less tokens; no GUF fallback.

Each slice: objective, files/functions, migration scope, invariants, negative/positive tests, failure
conditions, rollback, acceptance, owner approval.

---

## §15 Acceptance-test expansion (proposed)

AC-01–AC-20 ↔ N/P mapping is retained; Phase 1 adds design-driven cases:

- Forged user GUC (N3/N7), forged clinic GUC (N3/N4), forged platform identity (N5/N6), invalid/expired/
  replayed proof, cross-connection proof reuse, backend PID reuse, stale ledger entry, transaction
  rollback, commit cleanup, request cancellation, membership revocation, user deactivation, connection
  pool reuse, concurrent tenant requests, direct protected-ledger access (N11), SEI misuse, proof leakage
  in logs (N20/AC-19).

Per case: test identity, preconditions, attack, expected SQLSTATE/HTTP, expected data visibility, cleanup.
This is a design specification; tests are not executed here.

---

## §16 Remaining owner decisions, residual risks, final recommendation

- **Remaining owner decisions:** Q1, Q3, Q6, Q7, Q8, Q9, Q10 approvals; Q4/Q5 deferred to Phases 2/3.
- **Residual risks:** definer bug = total; context table high-value; nonce leakage; pooling; PID reuse;
  app/DB skew; rollback; credential totality; F1 oracle; patient residual; test harness; legacy GUF writes.
- **Final recommendation:** proceed to Phase 1 implementation only after owner approval of the above
  decisions, under the `READY AFTER SPECIFIED DESIGN DECISIONS` verdict.

---

## §17 Final verdict

**Chosen verdict (exactly one): `DECISIONS READY FOR OWNER APPROVAL`.**

Rationale: the Phase 0.8A specification resolves the pending design decisions and mandatory technical
analyses with concrete, source-grounded proposals; the design does not leave proof replay, PID reuse or
transaction cleanup unresolved in a way that blocks implementation-readiness; the outstanding items are
owner approvals and planned Phase 2/3/4b work.

---

## §18 Final stop point

Stop after completing the Phase 0.8A specification and documentation update.

No database connections. No application code changes. No migrations. No role or privilege changes. No
tests. No Phase 1. No commit, push or deployment.

**Final stop point: Phase 0.8A complete. Do not start Phase 1, Phase 0.9, or any implementation work
without separate owner authorization.**
