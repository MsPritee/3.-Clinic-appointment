# CF-O12 V-03 / V-02 Architecture Contract

| Field | Value |
|---|---|
| Document ID | CF-O12-V03-V02-CONTRACT-01 |
| Date | 2026-12-14 |
| Status | DESIGN CONTRACT / PROPOSAL ONLY — NOT APPROVED, NOT IMPLEMENTED |
| Scope | Resolve V-03 and V-02 together (architecture contract only) |
| Implementation authorization | NOT GRANTED |
| O12 / G1 / G2 status | UNRESOLVED / NOT CLOSED (unchanged) |
| Runtime / deployed / Docker verification | NOT VERIFIED (Docker not running; no DB connection; no tests/migrations/POCs) |

> **Gate statement.** This document is a documentation-only architecture analysis and design-correction proposal. It does **not** implement or authorize any code, SQL, migration, schema, function, trigger, policy, role, grant, privilege, config, deployment, or runtime change. It does **not** close O12, G1, or G2. It does **not** claim production verification, deployed-state equivalence, D7, I1-B, or I1-C. Runtime-dependent claims are labeled **NOT VERIFIED**.

---

## 1. Executive conclusion

V-03 and V-02 are the same contract gap seen from two sides.

- **V-03 (root cause, CONFIRMED in source):** `app.begin_clinic_context()` validates an existing proof-bound `kind='user'` ledger row, then **deletes all request_context rows for the current backend and inserts a replacement row with `kind='clinic'`** (`backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py:182-256`). `app.trusted_user_id()` returns `user_id` only when `kind='user'` (`backend/alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py:254-267`). Therefore the trusted authenticated-actor getter becomes NULL after successful clinic binding, by design.
- **V-02 (contract gap, CONFIRMED):** Stage 2 proposes `TRUSTED_USER()` as an R-01 fix but provides no implementation contract. A naive `TRUSTED_USER()` that returns `user_id` for any kind would collapse the user/clinic context boundary and can weaken tenant isolation; a naive version that keeps `kind='user'` only preserves the V-03 breakage.

**Security-preserving direction (PROPOSED, NOT DECIDED/IMPLEMENTED):** preserve the **authenticated actor identity** as a distinct, explicit concept from the **active clinic/tenant context**. The contract must not overload “clinic context” to mean “user context,” and must not reintroduce caller-controlled GUC identity. The safest shape is a dedicated trusted actor-identity getter over the existing proof-bound ledger row (which already carries `user_id` and `session_id` for both `user` and `clinic` rows), with explicit kind/NULL/ambiguity/freshness rules, plus policy-specific usage rules. A single overloaded `TRUSTED_USER()` is acceptable only if its exact semantics are specified and reviewed against every consumer.

**No owner decision is made here.** Implementation remains blocked until the owner selects the actor-identity model and the V-04/A-01/V-11/F15/B-02 decisions that affect identity provenance/freshness.

---

## 2. Exact source evidence and file/line references

### 2.1 Trusted context establishment / transition

| Evidence | Source | Lines | Status |
|---|---|---:|---|
| `begin_request_context` validates session/context hash/expiry/active user; inserts ledger row with `kind='user'`, `user_id`, `session_id`, `clinic_id NULL`, nonce, backend pid/start, bounded expiry. | `backend/alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py` | 85-178 | CONFIRMED (migration source) |
| A2 redefines `begin_request_context` with same user-kind insertion / bounded expiry shape. | `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py` | 45-152 | CONFIRMED |
| `begin_clinic_context` requires existing backend-bound, unexpired `kind='user'` row for same nonce; revalidates session/user/context hash/active clinic/membership; then **DELETEs backend rows** and **INSERTs kind='clinic'** row carrying same `user_id`, `session_id`, selected `clinic_id`, same nonce, bounded expiry. Returns clinic_id. | `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py` | 155-261 | CONFIRMED (V-03 source) |
| `begin_clinic_context` grants: REVOKE PUBLIC; GRANT EXECUTE to `clinicflow_app, clinicflow_rls_runtime`. | `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py` | 257-260 | CONFIRMED |
| `begin_public_context` exists (public kind). | `backend/alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py` | 192-247 | CONFIRMED |
| `invalidate_request_contexts(p_token_hash)` deletes rows by session token hash. | `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py` | 262-289 | CONFIRMED |

### 2.2 Trusted getters (current source contract)

| Function | Actual contract | Source | Lines | Status |
|---|---|---:|---:|---|
| `app.trusted_user_id()` | Returns `rc.user_id` where backend pid/start match, `rc.kind='user'`, `expires_at > now()`; STABLE SQL SECURITY DEFINER `search_path=pg_catalog,public,app_private`; owner definer; PUBLIC revoked; granted to app/runtime/auth/platform. | `f0a7c3b91e46...py` | 254-274 | CONFIRMED |
| `app.trusted_clinic_id()` | Returns `rc.clinic_id` where kind IN (`user`,`clinic`,`public`) and unexpired backend match. | `f0a7c3b91e46...py` | 279-298 | CONFIRMED |
| `app.trusted_context_kind()` | Returns `rc.kind` for unexpired backend match (no kind filter). | `f0a7c3b91e46...py` | 305-323 | CONFIRMED |
| `app.trusted_staff_clinic_id()` | Returns `rc.clinic_id` only for kind IN (`user`,`clinic`) with non-null `user_id` and `clinic_id`, unexpired backend match. | `a20000000001...py` | 291-317 | CONFIRMED |
| `app.trusted_clinic_user_id()` | Returns `rc.user_id` only for `kind='clinic'` with non-null `user_id` and `clinic_id`, unexpired backend match. | `b5c100000001...py` | 24-45 | CONFIRMED |
| `app.is_active_clinic_admin_for_clinic_context(p_clinic_id uuid)` | Uses `trusted_clinic_user_id()` and `trusted_staff_clinic_id()`; checks active membership/clinic. | `b5c100000001...py` | 49-89 | CONFIRMED |
| `TRUSTED_USER()` | No definition found in migrations/source. | repo migration grep (no matches) | n/a | CONFIRMED ABSENT |

### 2.3 Legacy identity getters / affected policies

| Evidence | Source | Lines | Status |
|---|---|---:|---|
| `app.current_user_id()` / `app.current_clinic_id()` read caller-set GUCs (`current_setting(..., true)`), SQL invoker, no pinned search_path. | `a6fc060e752a...py` | 26-37 | CONFIRMED |
| A22 `users_read_self` / `users_update_self` / `session_isolation` / `token_isolation` use `app.trusted_user_id()` (kind=`user` only). | `a22g10000001...py` | 50-95 | CONFIRMED |
| `membership_select` uses `app.current_user_id()` and `app.current_clinic_id()`. | `b4e7c2a91d38...py` | 82-90 | CONFIRMED |
| `membership_insert/update/delete` use `app.current_clinic_id()` and `app.is_active_clinic_admin(app.current_clinic_id())`. | `b4e7c2a91d38...py` | 92-135 | CONFIRMED |
| `app.is_active_clinic_admin()` head body uses `app.trusted_user_id()` (A21A upgrade). | `a21a00000001...py` | 32-47 | CONFIRMED |
| `clinic_isolation` SELECT uses membership subquery on `app.current_user_id()`. | `ec102d445fbc...py` | 167-178 | CONFIRMED (migration source) |

### 2.4 Application path evidence

| Evidence | Source | Lines | Status |
|---|---|---:|---|
| Request DB sets proof-bound trusted user context then binds tenant; GUC dual-write retained. | `backend/app/api/deps.py` | 123-145 | CONFIRMED |
| Tenancy resolves membership/profile, then calls `app.begin_clinic_context(:c,:n)` only after checks succeed; then caches trusted clinic context; also sets GUC clinic context. | `backend/app/services/tenancy.py` | 166-212 | CONFIRMED |
| `set_trusted_clinic_context` requires existing trusted user context in session info. | `backend/app/db/session.py` | 140-150 | CONFIRMED |
| `end_trusted_context` is nonce/PID-bound cleanup. | `backend/app/db/session.py` | 157-188 | CONFIRMED |
| Raw `get_db()` has no RLS/trusted context; public endpoints use `get_anonymous_request_db`; some auth routes use raw `get_db()`. | `backend/app/db/session.py` 590-605; `backend/app/api/v1/auth.py` 58/74/98/116/155/161; `backend/app/api/v1/public.py` 96/127/140/170 | CONFIRMED |

---

## 3. V-03 root cause and impact

### 3.1 Root cause (CONFIRMED)

1. Request authentication establishes a ledger row with `kind='user'` (`begin_request_context`, f0a7:156-177; A2:115-139).
2. Clinic selection calls `begin_clinic_context` (`tenancy.py:197-207`) after membership/profile checks.
3. `begin_clinic_context` requires a valid `kind='user'` row (`a20000000001:182-195`) and validates session/user/membership/clinic.
4. It then deletes all backend request_context rows and inserts a **single** replacement row with `kind='clinic'` carrying the same `user_id/session_id` plus `clinic_id` (`a20000000001:228-256`).
5. `trusted_user_id()` filters `kind='user'` only (`f0a7:262-266`). Therefore it returns NULL whenever the only valid row is the clinic-kind row.

This is not a runtime race finding; it is a direct consequence of the current source contract. Runtime effect is **NOT VERIFIED** on a live DB in this task.

### 3.2 Security property preserved by current design (CONFIRMED)

The kind split prevents a clinic-scoped row from being treated as a plain user-auth row by `trusted_user_id()`, and prevents public rows from satisfying staff-clinic getters (`trusted_staff_clinic_id()` excludes `public`; `a20000000001:305-312`). The clinic row also revalidates membership/active clinic before insertion (`a20000000001:215-227`).

### 3.3 Impact (DERIVED from source, NOT RUNTIME-VERIFIED)

| Area | Impact | Why |
|---|---|---|
| A22 `users_read_self` / `users_update_self` | Fail closed after clinic bind | Policies require `id = trusted_user_id()` (`a22g10000001:53-70`), but `trusted_user_id()` is NULL under clinic kind. |
| `auth_sessions` / `auth_tokens` isolation policies | Fail closed after clinic bind for user-scoped RLS paths | Same dependency (`a22g10000001:76-95`). |
| `is_active_clinic_admin()` (head) | Returns false after clinic bind | Body uses `trusted_user_id()` (`a21a00000001:39-45`). |
| Membership insert/update/delete policies | Fail closed after clinic bind (even for active clinic admin) | Policies call `is_active_clinic_admin(app.current_clinic_id())` (`b4e7c2a91d38:105-134`). |
| Clinic selection / `clinic_isolation` | Legacy/GUC dependent today | `clinic_isolation` currently uses `current_user_id()` membership subquery (`ec102d445fbc:167-178`); moving it to `trusted_user_id()` without a kind-aware rule would break post-bind clinic visibility. |
| `platform_set_clinic_status` audit actor | Unrelated but adjacent (V-04/F15) | Actor uses `app.current_user_id()` (`d9c2e4b17f60:555`), not `trusted_user_id()`. |

**Net effect:** V-03 creates a correctness/availability fail-closed hazard that can pressure an unsafe fix (fallback to GUC, widening trusted_user_id, or dual-write reliance). The contract must prevent that.

---

## 4. V-02 complete proposed contract (for `TRUSTED_USER()` / actor identity)

### 4.1 Contract decision boundary (OWNER DECISION REQUIRED)

The name `TRUSTED_USER()` is ambiguous. Before implementation, owner/architecture must choose one:

- **Option U1 (recommended direction, PROPOSED):** define `TRUSTED_USER()` as a narrow **authenticated actor identity** getter that accepts only user-bearing trusted kinds (`user`, `clinic`) and explicitly excludes `public`; do **not** use it as clinic/tenant authorization.
- **Option U2:** do not introduce `TRUSTED_USER()`; instead introduce an explicitly named getter (e.g. `trusted_actor_user_id()` / `trusted_authenticated_user_id()`) and keep `trusted_user_id()` unchanged for legacy transition. This avoids semantic overloading.

This document defines the minimum contract either symbol must satisfy. If the symbol remains `TRUSTED_USER()`, U1 semantics are mandatory.

### 4.2 Required SQL contract (PROPOSED)

```sql
-- PROPOSED ONLY — NOT IMPLEMENTED
CREATE OR REPLACE FUNCTION app.trusted_user_id_compat() -- or app.TRUSTED_USER()
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
  SELECT rc.user_id
  FROM app_private.request_context rc
  WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
    AND rc.backend_start = pg_catalog.pg_postmaster_start_time()
    AND rc.kind IN ('user', 'clinic')      -- actor-bearing only; public excluded
    AND rc.user_id IS NOT NULL
    AND rc.expires_at > pg_catalog.now()
  ORDER BY rc.created_at DESC
  LIMIT 1;
$$;
```

**Contract fields (required):**

| Item | Required contract |
|---|---|
| Signature | No arguments. Name must be explicit and final before implementation (`TRUSTED_USER()` or explicit alternative; do not create both ambiguously). |
| Return type | `uuid` (actor user id) or NULL on no valid context. No composite return unless separately designed. |
| Accepted context kinds | `user` and `clinic` only for authenticated actor identity. `public` MUST be excluded. Unknown kinds excluded. |
| Identity source | Only `app_private.request_context.user_id` for a row that passed trusted establishment/validation. Never `current_setting(...)`, never session GUC, never JWT claim directly, never request parameter. |
| Missing identity behavior | Return NULL (fail closed for RLS predicates). For privileged definer functions that require actor identity, caller must explicitly reject NULL with a fixed SQLSTATE (see below). |
| Multiple/ambiguous identity behavior | Must be impossible by invariant; if observed, fail closed. Preferred enforcement: uniqueness invariant per backend_pid+backend_start (+ optional nonce) and/or defensive `COUNT(*) > 1` check in plpgsql wrapper raising `P0001/42501` (owner decision). Plain `LIMIT 1` without ambiguity detection is **NOT sufficient** as a security contract. |
| Expiry/freshness checks | `expires_at > pg_catalog.now()` required. Must remain bound to backend PID + `pg_postmaster_start_time()`. Bounded TTL is necessary but not sufficient for V11 freshness; A-01/V-11 closure still required. |
| Transaction/backend/epoch binding | Must filter `backend_pid = pg_backend_pid()` and `backend_start = pg_postmaster_start_time()`. Must not read rows from other backends/epochs. |
| RLS suitability | Suitable for RLS only as a fail-closed predicate input (`= trusted_actor() AND trusted_actor() IS NOT NULL`). Must not grant tenant access by itself; tenant access still requires trusted clinic context/membership predicates. |
| Privileged-function suitability | Suitable only for reading authenticated actor identity; not sufficient for tenant authorization. Platform/clinic actions must still check role/membership/scope and V11/A-01 freshness rules. |
| Function owner | `clinicflow_definer` (or documented equivalent owner) — OWNER DECISION / must match definer model. |
| SECURITY mode | `SECURITY DEFINER` only if needed to read `app_private.request_context` under existing table privileges; if DEFINER, must have pinned `search_path` and minimal privileges. `SECURITY INVOKER` is unacceptable if it breaks controlled access to ledger table. (Decision required.) |
| `search_path` | Pinned to `pg_catalog, public` (and `app_private` only if schema-qualification is not used consistently). No caller-controlled search path. |
| EXECUTE grants | REVOKE ALL FROM PUBLIC. Explicit GRANT only to roles that legitimately need it (minimum candidate: `clinicflow_app`, `clinicflow_rls_runtime`; include `clinicflow_auth`/`clinicflow_platform` only with evidence). Owner decision required. |
| PUBLIC privileges | None. |
| Fail-closed SQLSTATE / error | RLS getter form: return NULL, no error. Privileged guard form: raise fixed non-leaking SQLSTATE (e.g. `42501`) when actor identity is required but absent/ambiguous; do not leak row details. |
| No fallback | MUST NOT call/read `app.current_user_id()`, `current_setting('app.current_*')`, JWT claims, headers, or any caller-controlled GUC. |

### 4.3 Mandatory negative/positive tests (SPEC ONLY — NOT EXECUTED)

Positive (disposable DB): valid user-kind row => returns actor id; valid clinic-kind row => returns same actor id; backend pid/start match required; expiry in future accepted.

Negative: no row => NULL; expired row => NULL; public-kind row => NULL; wrong backend_pid/start => NULL; ambiguous/multiple rows => NULL or fixed error per contract (must be deterministic); caller-set GUCs present but no ledger row => NULL; revoked session context absent/expired => NULL; GUC spoof attempt does not affect result.

Runtime-dependent claims remain **NOT VERIFIED**.

---

## 5. Alternatives considered and trade-offs

| Alternative | Description | Security properties | Workflow impact | Trade-offs / risks | Decision |
|---|---|---|---|---|---|
| A0 (status quo) | Keep `trusted_user_id()` kind=`user` only; keep begin_clinic_context kind switch. | Preserves strict kind separation; no new surface. | Breaks actor-dependent workflows after clinic bind (V-03). | Forces unsafe workaround or leaves workflows broken. | Reject. |
| A1 (naive widen) | Redefine `trusted_user_id()`/`TRUSTED_USER()` to return user_id for any kind including public. | **Bad:** collapses context boundary; public row could satisfy actor predicates. | Easy for app. | Tenant/authz confusion; possible privilege broadening. | Reject. |
| A2 (narrow widen, same name) | Redefine getter to accept `kind IN ('user','clinic')` and exclude public, with ambiguity guard. | Preserves actor identity; keeps public excluded; still one getter name. | Fixes A22/membership-admin continuity if used carefully. | Name remains semantically overloaded; reviewers may confuse with old semantics; still needs explicit tenant guard in policies. | Viable only with full contract + migration/rename discipline. Owner decision. |
| A3 (new explicit actor getter) | Add `trusted_actor_user_id()` (or equivalent) for kinds `user`+`clinic`; keep `trusted_user_id()` as user-kind only during transition. | Clearest separation: actor identity vs legacy user-kind getter. | Requires deliberate policy/function rewrites. | More migration churn; dual getters during transition. | **Recommended direction (PROPOSED)**. |
| A4 (dual-row ledger) | `begin_clinic_context` inserts/retains both a user-kind and clinic-kind row for same nonce/backend. | Can preserve existing `trusted_user_id()` behavior. | Minimal getter change. | Ambiguity risk (`trusted_context_kind()`, `trusted_clinic_id()`), cleanup complexity, uniqueness invariants break; larger attack/confusion surface. | Reject unless a full ambiguity model is designed (none exists). |
| A5 (do not delete user row, only add clinic row) | Keep user row and add clinic row. | Similar to A4. | Similar. | Same ambiguity/invariant problems; worse. | Reject. |
| A6 (rely on legacy GUC `current_user_id()`) | Fallback to GUC when trusted actor missing. | **Forbidden:** reintroduces caller-controlled identity (O12 root cause). | Appears to "work". | Security regression. | Forbidden. |
| A7 (carry actor in app only) | Keep DB getter NULL under clinic context; app passes user id as SQL arg. | Moves trust to caller. | Breaks RLS/definer trust model. | Caller-controlled identity injection; not acceptable. | Reject. |

**Not silently selected.** Owner must choose A2 naming/compatibility or A3 explicit getter (or reject both).

---

## 6. Recommended architecture and rationale (PROPOSED)

### 6.1 Recommendation

Adopt **A3 (explicit authenticated-actor getter) + strict usage rules**.

1. **Add a new trusted getter** (name owner-selected): returns authenticated actor `user_id` for backend-bound, unexpired rows where `kind IN ('user','clinic')` and `user_id IS NOT NULL`; excludes `public`.
2. **Keep `trusted_user_id()` semantics explicit** during transition (user-kind only) unless/until all consumers are migrated and renamed; avoid silent semantic change.
3. **Keep tenant context separate:** `trusted_staff_clinic_id()` / `trusted_clinic_id()` / `trusted_context_kind()` remain the clinic/tenant context sources.
4. **Never derive tenant authority from actor identity alone.** Actor identity answers “who is authenticated?”; clinic context/membership answers “which tenant scope is active and authorized?”.
5. **Re-point affected policies/functions deliberately:**
   - User self-read/self-update (`users_read_self/update_self`) and user-owned session/token policies: use actor getter (A2/A3) because they are actor-scoped, not clinic-tenant-scoped. They must also assert row ownership by actor id; no clinic fallback.
   - Membership select: use actor getter for “self” branch; use trusted clinic context for “same clinic admin/staff visibility” branch as designed.
   - Membership insert/update/delete and `is_active_clinic_admin*`: use clinic-context-aware admin check (`is_active_clinic_admin_for_clinic_context(trusted_staff_clinic_id())`) for clinic-bound admin operations; do not depend on user-kind-only getter after clinic bind.
   - Clinic list/selection (`clinic_isolation`): use actor getter for membership subquery (actor must remain visible before and after clinic bind as required), but do not grant clinic-row access without membership.
6. **F15/A-01:** privileged mutations record actor from trusted actor getter (or equivalent trusted ledger identity) at the same validated context used for authorization; missing/mismatched actor => fail closed.
7. **V11:** freshness/epoch/XID binding remains unresolved; bounded TTL + backend pid/start are necessary but insufficient.

### 6.2 Rationale

- Preserves the existing proof-bound ledger and the A2 revalidation on clinic bind.
- Removes the V-03 fail-closed pressure without widening to public or to GUCs.
- Makes the trust boundary reviewable: actor identity != tenant context != public context.
- Aligns with existing `trusted_clinic_user_id()` (clinic-kind actor) and `trusted_staff_clinic_id()` (staff clinic) primitives.

### 6.3 Invariants (PROPOSED contract)

1. No caller-controlled GUC is an identity or tenant authorization source.
2. Public context never satisfies authenticated actor or staff-clinic predicates.
3. Authenticated actor identity may exist in `user` or `clinic` kind rows only when row was created by trusted begin_* flow.
4. Clinic context may be established only from a valid authenticated user context and active membership/clinic (already enforced by `begin_clinic_context`).
5. Tenant data access requires a valid trusted clinic/staff context AND policy-specific authorization; actor identity alone is insufficient.
6. Actor identity alone is insufficient for clinic-admin mutation; active admin membership in the bound clinic is required.
7. Missing/expired/ambiguous context => NULL/fail closed.
8. One backend-bound context identity set is authoritative; ambiguity is a defect.
9. Cleanup/revocation must invalidate stale rows (nonce/PID-bound cleanup exists; runtime effectiveness NOT VERIFIED).
10. Any migration from legacy getters requires role-by-role grant evidence and workflow regression proof.

---

## 7. Workflow compatibility analysis

| Workflow | Current source behavior | V-03/V-02 risk | Required context semantics | Contract requirement (PROPOSED) |
|---|---|---|---|---|
| User self-read/update (`users_read_self/update_self`) | Depends on `trusted_user_id()` user-kind only (`a22g10000001:53-70`). | Fails closed after clinic bind. | Actor identity; no clinic scope needed. | Use authenticated-actor getter (user+clinic kinds), exclude public; row owner = actor. |
| Session/token self isolation | Depends on `trusted_user_id()` (`a22g10000001:76-95`). | Fails closed after clinic bind. | Actor identity. | Same as above; keep owner binding to actor id. |
| Clinic selection / list | `clinic_isolation` uses `current_user_id()` membership subquery (`ec102d445fbc:167-178`); tenancy sets GUC and calls `begin_clinic_context` after checks (`tenancy.py:166-207`). | Moving to user-kind-only trusted getter breaks post-bind visibility. | Actor identity for membership; clinic binding after selection. | Actor getter for membership; do not require clinic-kind-only getter before bind. |
| Clinic binding | `begin_clinic_context` requires user-kind row then switches to clinic-kind row (`a20000000001:182-256`). | Source of V-03. | Transition from authenticated user context to clinic-bound context while preserving actor identity. | Preserve actor identity getter across transition; keep clinic-kind row as tenant context. |
| Clinic membership read (`membership_select`) | `current_user_id()` self branch OR `current_clinic_id()` clinic branch (`b4e7c2a91d38:82-90`). | Legacy dependency; naive migration breaks self branch post-bind. | Self branch = actor identity; clinic branch = trusted clinic scope. | Self branch uses actor getter; clinic branch uses `trusted_staff_clinic_id()`; no GUC. |
| Clinic membership admin (insert/update/delete) | Uses `current_clinic_id()` + `is_active_clinic_admin(current_clinic_id())` (`b4e7c2a91d38:92-135`); admin helper head uses `trusted_user_id()` (`a21a00000001:39-45`). | Post-bind fail closed / inconsistent. | Bound clinic context + active clinic-admin membership for authenticated actor. | Use `is_active_clinic_admin_for_clinic_context(trusted_staff_clinic_id())` or equivalent; actor getter must be valid under clinic kind. |
| Appointment booking / availability / reception / billing tables (tenant RLS) | Most tenant policies use `current_clinic_id()` (Stage 2 inventory). | Not directly V-03, but cutover depends on clinic context getter. | Trusted staff clinic context only. | Use `trusted_staff_clinic_id()`; do not use actor getter as tenant scope. |
| Public booking | Public routes use anonymous session; public context primitive exists (`begin_public_context`), but path coverage is not fully traced. | Public context must not satisfy actor/staff policies. | Public clinic context (kind public) only where designed. | Exclude public from actor/staff getters; verify route-to-context mapping before cutover. |
| Platform administration | Platform routes use `get_platform_db` proof-bound request context (`deps.py:212-237`); `platform_set_clinic_status` gate uses trusted platform admin but actor field uses `current_user_id()` (`d9c2e4b17f60:471-476,555`). | Actor provenance defect (V-04/F15) and GUC residue. | Authenticated actor + platform-admin authorization; some actions global (no clinic tenant). | Use trusted actor getter for audit actor; do not use clinic context as substitute; resolve V11/A01/F15. |
| Auth login/refresh/logout/register/reset/verify | Mixed anonymous/raw DB paths (`auth.py:58,74,98,116,155,161`). | Pre-auth paths cannot require clinic context; must not expose tenant data. | No tenant context / carefully scoped anon context. | Keep explicit exception inventory; fail closed for tenant tables. |

---

## 8. Security invariants

The following invariants are required for any future implementation proposal (PROPOSED, not enforced by this doc):

- **I-01:** Actor identity comes only from trusted request_context ledger row; never from GUC/HTTP/app parameter.
- **I-02:** Tenant identity comes only from trusted clinic context (`trusted_staff_clinic_id()` / equivalent) and is validated against active membership/clinic.
- **I-03:** `public` kind is never an authenticated actor and never satisfies staff-clinic predicates.
- **I-04:** `clinic` kind may carry actor identity but is not a user-authentication context; it cannot authorize user-auth flows except where explicitly actor-scoped.
- **I-05:** Missing/expired/ambiguous/stale context fails closed.
- **I-06:** No policy grants tenant access on actor identity alone.
- **I-07:** No admin mutation is authorized on actor identity alone; active clinic-admin membership in bound clinic is required.
- **I-08:** No legacy getter/GUC fallback is introduced.
- **I-09:** Context rows are backend-pid/start bound and nonce-bound; cleanup invalidates owned rows.
- **I-10:** A-01/V-11/F15 remain unresolved until proven: freshness, four-identity binding, and durable audit actor provenance.

---

## 9. Required future tests and disposable-DB verification

**Not executed (Docker not running / no DB connection / no tests).** The following must be run later on a disposable PostgreSQL test instance only, with explicit authorization:

### 9.1 Contract/catalog checks (read-only)

1. Confirm deployed function bodies/signatures/owners/search_path/proacl for `begin_request_context`, `begin_clinic_context`, `trusted_user_id`, `trusted_clinic_user_id`, `trusted_staff_clinic_id`, `trusted_clinic_id`, `trusted_context_kind`, and any new actor getter.
2. Confirm RLS enabled/FORCE RLS state and `pg_policies` rows for users/auth_sessions/auth_tokens/clinic_memberships/clinics and one representative tenant table.
3. Confirm role grants (`has_function_privilege`) for PUBLIC/app/runtime/auth/platform/worker roles.
4. Confirm no unexpected function/policy depends on `current_setting('app.current_user_id'...)` after cutover.

### 9.2 V-03/V-02 behavior checks (disposable DB, transaction-local / rollback)

5. Begin valid user context -> `trusted_actor_user_id()` (or chosen getter) returns actor; `trusted_user_id()` behavior recorded per contract.
6. Begin clinic context from valid user context -> actor getter still returns same actor; `trusted_staff_clinic_id()` returns clinic; `trusted_context_kind()` is `clinic`; public-excluded.
7. After clinic bind, `users_read_self`/`users_update_self` behavior matches contract (positive for same actor, negative for other user).
8. After clinic bind, membership admin insert/update/delete succeeds for active clinic admin and fails for non-admin/stale/wrong-clinic context.
9. Public context row does not satisfy actor getter or staff-clinic getter.
10. Expired/invalid/missing nonce/backend mismatch/wrong backend_start => fail closed.
11. Ambiguous-row simulation (if possible in controlled test schema) proves deterministic fail-closed behavior.
12. GUC spoof (`set_config('app.current_user_id', ...)`) has no effect on trusted actor/clinic getters.

### 9.3 Workflow regressions (disposable DB / harness)

13. Clinic list before bind, clinic bind, post-bind tenant read/write.
14. Appointment booking, availability, reception, billing/payment, public booking flows.
15. Platform admin flow and `platform_set_clinic_status` actor provenance.
16. Auth flows (register/login/refresh/logout/reset/verify/me/resend-verification) including raw/anonymous paths.
17. Cleanup/revoke/rotation invalidates context; stale row cannot authorize after expiry.
18. Pool reuse/PID recycle simulation and concurrent request isolation.

---

## 10. Unresolved owner decisions

1. **D-V02-NAME:** Use `TRUSTED_USER()` name or an explicit new name (`trusted_actor_user_id()` / equivalent)? (A2 vs A3 naming).
2. **D-V02-SEMANTICS:** Exact accepted-kind set and ambiguity behavior (NULL vs fixed SQLSTATE) for actor getter.
3. **D-V02-GRANTS:** Exact EXECUTE grant matrix for the new/changed getter (app/runtime/auth/platform/worker/public).
4. **D-V03-POLICY-MAP:** Which policies/functions consume actor getter vs clinic-context getter vs both (explicit mapping before migration).
5. **D4/F15:** Retire/migrate `is_active_clinic_admin()` and define platform actor source/freshness/fail-closed rule.
6. **V-11/A-01:** Freshness/epoch/XID binding and four-identity audit contract.
7. **D3/F-09:** Legacy-cutover + PUBLIC revoke sequence and rollback acceptance (security-regressing downgrade).
8. **V-04:** Audit writer / DB privilege model for actor-attribution path.
9. **N-02/N-04/F-11:** Caller manifest/registry, public-write decision, worker trust boundary.
10. **Production evidence access:** deployed catalog/runtime/pooler/topology evidence authorization.

No owner decision is made by this document.

---

## 11. Implementation approval checklist

Implementation must **not** start until all are satisfied:

- [ ] Owner selects A2/A3 naming+semantics and records D-V02-* decisions.
- [ ] Exact DDL contract for actor getter is reviewed (signature, kinds, ambiguity, expiry, pid/start, owner, definer/invoker, search_path, grants, SQLSTATE).
- [ ] Policy/function consumer map is complete (users, sessions, tokens, memberships, clinics, tenant tables, admin helpers, platform actor).
- [ ] No fallback to `app.current_user_id()` / GUC exists in proposed diff.
- [ ] F15 actor source/freshness contract approved (V-11/A-01 linkage).
- [ ] Legacy getter retirement/revoke plan includes role-by-role grant evidence.
- [ ] Public/anonymous/raw-DB path exception inventory completed.
- [ ] Disposable-DB read-only catalog baseline captured.
- [ ] Disposable-DB contract tests and workflow regressions pass (authorized separately).
- [ ] Rollback plan is explicit, rehearsed, and owner-accepted as security-regressing if it restores legacy GUC trust.
- [ ] G2/G1/O12 closure criteria remain separate and unmet until evidence exists.

**Final state:** PROPOSED CONTRACT ONLY. No implementation performed. No DB accessed. O12/G1/G2 not closed.
