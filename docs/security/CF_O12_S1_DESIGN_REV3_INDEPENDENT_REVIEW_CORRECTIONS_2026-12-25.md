# CF-O12 S1-DESIGN Revision-3 — Independent Review Corrections

**Task ID:** CF-O12-S1-DESIGN-REV3-2026-12-25  
**Date:** 2026-12-25  
**Mode:** Read-only source inspection + new documentation artifact only  
**Status:** TECHNICAL CORRECTION / REVIEW RECORD — NOT APPROVED, NOT IMPLEMENTED  
**Implementation authorization:** NOT GRANTED  
**Database rehearsal authorization:** NOT GRANTED (S2-REH remains NO-GO)  
**Gate closure:** NOT AUTHORIZED (O12/G1/G2 remain not closed)

## 1. Objective and scope

This Revision-3 resolves or explicitly classifies independent review findings **FND-11..FND-19** raised against `docs/security/CF_O12_S1_DESIGN_REV2_SECURITY_PRECISION_2026-12-25.md`. It is a documentation correction only. It does not modify prior docs/register/code/DB, does not create owner approvals, and does not authorize execution.

## 2. Pre-check results (mandatory)

| Check | Result |
|---|---|
| Branch | `feature/clinicflow-security-architecture-preservation-1` |
| HEAD | `541d8a7b239d28306f770fb52113f7b5b5425ec9` |
| Target file pre-check | `docs/security/CF_O12_S1_DESIGN_REV3_INDEPENDENT_REVIEW_CORRECTIONS_2026-12-25.md` did **not** exist before creation (MISSING). |
| Working tree (pre-task) | Dirty; preserved. ` M frontend/tsconfig.app.tsbuildinfo` plus pre-existing untracked: `Rustbeam/`, `backend/_err.txt`, `backend/_probe_n7o.out`, `backend/_probe_n7o.py`, `backend/_probe_stage4.out`, `backend/_rc3.txt`, `backend/_rc4.txt`, `backend/_tmp_checkport.py`, `docs/architecture-evolution/WP1_REVISION5_ERRATA_SIX_NARROW_POSTGRESQL_CORRECTNESS_CLARIFICATIONS.md`, `docs/research/` (8 files + comparison/roadmap/final report), `docs/security/CF_O12_DECISION_RECONCILIATION_2026-12-25.md`, `CF_O12_DESIGN_CLOSURE_2026-12-25.md`, `CF_O12_LEGACY_CONTEXT_SECURITY_INVESTIGATION.md`, `CF_O12_S1_DESIGN_REV2_SECURITY_PRECISION_2026-12-25.md`, `CF_O12_SLICE_PREREQUISITE_RECONCILIATION_2026-12-25.md`, `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md`, `CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md`, `CF_O12_V03_V02_ARCHITECTURE_CONTRACT.md`, `CF_OWNER_DECISION_2026-12-25_01.md`, `CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`, `CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md`, `CLINICFLOW_PHASE0_9U_OWNER_DECISION_REGISTER_AND_AUTHORIZATION_PREPARATION.md`, `CLINICFLOW_POST_COMPETITOR_SECURITY_CONSOLIDATION.md`, `CLINICFLOW_SECURITY_OWNER_DECISION_CLOSURE_PACKAGE.md`, `frontend/axe-out.txt`, `frontend/flows-out.json`, `frontend/screenshots/`, `frontend/src/output.css`, `frontend/test-results/.last-run.json`. |
| Preservation | No stash/reset/restore/clean/branch switch/amend/commit/push performed. |

## 3. Sources inspected (read-only)

**Authoritative docs:** `docs/security/CF_O12_S1_DESIGN_REV2_SECURITY_PRECISION_2026-12-25.md`; `docs/security/CF_OWNER_DECISION_2026-12-25_01.md`; `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`; `docs/security/CF_O12_DECISION_RECONCILIATION_2026-12-25.md`; `docs/security/CF_O12_DESIGN_CLOSURE_2026-12-25.md`; `docs/security/CF_O12_SLICE_PREREQUISITE_RECONCILIATION_2026-12-25.md`; `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md`; `docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md`; `docs/security/CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md`; `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md`; `docs/security/CF_SEC_1_C_G2_EVIDENCE_RUNBOOK.md`.

**Code:** `backend/app/api/deps.py`; `backend/app/db/session.py`; `backend/app/services/tenancy.py`; `backend/app/core/security.py`.

**Migrations (inspected):** `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py` (legacy getters); `f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py` (request_context table, begin_request_context, begin_public_context, trusted_user_id/clinic_id/context_kind, end_request_context); `a20000000001_a2_trusted_context_primitives.py` (bounded expiry, begin_clinic_context, trusted_staff_clinic_id, invalidate_request_contexts); `a23b00000001_a23b_caller_bound_context_cleanup.py` (end_request_contexts); `a23c00000001_a23c_retire_legacy_session_cleanup.py` (drops end_session_contexts); `a21a00000001_a21a_trusted_clinic_admin_helper.py`; `a21b00000001_a21b_trusted_platform_admin_helper.py`; `b5c100000001_b5_trusted_clinic_staff_identity.py` (trusted_clinic_user_id, is_active_clinic_admin_for_clinic_context); `d9c2e4b17f60_stage4a_privileged_functions.py` (platform_set_clinic_status); `a1c0d1000001_a1_public_role_privilege_boundary.py` (clinicflow_public role, begin_public_session wrapper, PUBLIC revokes).

**Limits:** No DB/catalog/runtime connection. No tests. No production/deployed evidence. Function bodies/policies not fully catalog-extracted; deployed grants/role attributes/memberships beyond source DDL are UNKNOWN.

## 4. FND-11..FND-19 findings and corrections

### FND-11 — Existing trusted user continuity functions (do not propose new helper before evaluation)

| Item | Evidence (VERIFIED SOURCE FACT unless noted) |
|---|---|
| `trusted_clinic_user_id()` SQL | `b5c100000001:36-57`: SECURITY DEFINER, STABLE, `SET search_path = pg_catalog, public`; returns `rc.user_id` from `app_private.request_context rc` where `backend_pid=pg_backend_pid()`, `backend_start=pg_postmaster_start_time()`, `kind='clinic'`, `user_id IS NOT NULL`, `clinic_id IS NOT NULL`, `expires_at > pg_catalog.now()`. Owner `clinicflow_definer`; REVOKE ALL FROM PUBLIC; GRANT EXECUTE TO `clinicflow_app, clinicflow_rls_runtime`. |
| `is_active_clinic_admin_for_clinic_context(uuid)` SQL | `b5c100000001:60-99`: SECURITY DEFINER, STABLE, same search_path/owner/grant pattern. Returns EXISTS where `p_clinic_id IS NOT NULL`, active `clinic_memberships` row matches `p_clinic_id` and `user_id = app.trusted_clinic_user_id()` and role `clinic_admin` status `active`, and `p_clinic_id = app.trusted_staff_clinic_id()`, and clinic is active. |
| `begin_clinic_context` behavior | `a20000000001:170-251`: requires existing `kind='user'` ledger row for same backend/start/nonce, validates session/user/context/membership/active clinic, then `DELETE`s backend-bound rows and `INSERT`s `kind='clinic'` row carrying copied `v_ledger.user_id`/`session_id` and `p_clinic_id` with bounded expiry. |
| Preserves authenticated user identity after bind? | **Yes, for clinic-context rows only.** `trusted_clinic_user_id()` reads `user_id` from the inserted `kind='clinic'` row (copied from validated user row). **VERIFIED SOURCE FACT.** |
| Validates active clinic context? | `trusted_clinic_user_id()` itself checks `kind='clinic'`, non-null clinic_id/user_id, backend binding, expiry only. `is_active_clinic_admin_for_clinic_context()` additionally requires `p_clinic_id = app.trusted_staff_clinic_id()` (active staff clinic context) and rechecks live active membership and active clinic. **VERIFIED SOURCE FACT.** |
| Validates user/session identity and expiry? | Getters validate backend-bound row + expiry + kind + non-null fields; they do **not** re-query `auth_sessions`/users/session-context hash on every getter call. `begin_clinic_context` validated session/user/context/membership at bind time. **VERIFIED SOURCE FACT.** |
| Excludes public contexts? | Yes. Both functions require `kind='clinic'` (and admin helper requires trusted_clinic_user_id/staff clinic context). Public rows have `kind='public'` and NULL user/session. **VERIFIED SOURCE FACT.** |
| Suitable for generic user-scoped policies or only clinic-admin auth? | **Clinic-admin / clinic-bound use only as written.** `trusted_clinic_user_id()` returns NULL unless kind='clinic'; it is not a generic replacement for `trusted_user_id()` across pre-bind user routes or session/token isolation. `is_active_clinic_admin_for_clinic_context()` is explicitly clinic-admin authorization. **VERIFIED SOURCE FACT (semantic scope).** |
| Current grants/policy usage support proposed design? | Grants are narrow (`clinicflow_app, clinicflow_rls_runtime`) and appropriate for definer helpers. Policy usage was **not fully re-inspected in this pass**; Stage 2/Rev2 state that no policy currently depends on `trusted_clinic_user_id()` / that helper was not used by policies at head. **DEPLOYED STATE UNVERIFIED / policy-usage completeness UNKNOWN without catalog.** |
| Comparison to proposed `TRUSTED_USER()` | Existing `trusted_clinic_user_id()` solves clinic-context user continuity but only for `kind='clinic'`. Rev2's proposed generic `TRUSTED_USER()`/`trusted_request_user_id()` would need to cover `kind='user'` and `kind='clinic'` (excluding public) for generic continuity; that is a different contract. **DESIGN PROPOSAL / OWNER DECISION REQUIRED.** A new helper must not be added before deciding whether existing helpers + policy rewrites are sufficient. |

**Disposition FND-11:** **Resolved as documentation correction (partially).** Existing functions are evaluated; they are clinic-context-specific, not generic. New-helper proposal remains **NOT APPROVED** and must be reconciled with existing helpers.

### FND-12 — Clinic-bind failure and transaction/state semantics

**SQL execution order (VERIFIED SOURCE FACT, `a20000000001:170-251`):** validate inputs -> select existing `kind='user'` ledger row for same backend/start/nonce and unexpired -> validate auth_session active/unexpired -> validate user active -> validate session context hash exists/unexpired -> validate active clinic membership -> validate active clinic -> `DELETE FROM app_private.request_context` for current backend/start (all kinds) -> `INSERT` new `kind='clinic'` row -> `RETURN`. No explicit exception handler.

| Scenario | Expected outcome from source semantics | Classification |
|---|---|---|
| 1. Validation failure before DELETE | Function raises EXCEPTION before DELETE executes. No row mutation performed by this function. Prior `kind='user'` row remains (subject to normal transaction semantics). | VERIFIED SOURCE FACT (code order) / runtime transaction outcome DEPLOYED STATE UNVERIFIED |
| 2. Successful replacement | DELETE removes backend-bound rows; INSERT adds `kind='clinic'` row; function returns clinic id. | VERIFIED SOURCE FACT |
| 3. Insertion failure after DELETE attempted | Both DELETE and INSERT are in same SQL function/transaction context; an INSERT error would abort the statement/transaction. PostgreSQL statement atomicity means effects of failed statement are rolled back. | VERIFIED SOURCE FACT (PostgreSQL/PLpgSQL semantics) / not runtime-proven here |
| 4. Transaction rollback | Any uncommitted changes in the aborted transaction roll back, including DELETE/INSERT from failed statement. | VERIFIED SOURCE FACT (general SQL semantics) / runtime not executed |
| 5. Application-level exception | App catches DBAPIError/Exception (`tenancy.py:204-214` context), rolls back session, closes/cleans up per deps lifecycle. DB transaction rollback applies. | VERIFIED SOURCE FACT (code path) |
| 6. Ambiguous outcome where evidence cannot establish final state | If connection/session lifecycle is abnormal (crash mid-commit boundary, pool misuse, manual autocommit misuse), final state cannot be proven from source alone. | UNKNOWN / NOT VERIFIED |

**Correction to Rev2:** Rev2 A4 said "Clinic bind ... On failure ... NO_CONTEXT/deny (row deleted then insert not performed)". This is **imprecise/risky as written**. Source shows DELETE happens only after validations pass (so validation-failure case does not delete). For post-validation insert failure, transaction rollback would prevent durable loss, but the document must not claim "no row" / "NO_CONTEXT" without qualifying transaction rollback. **Rev2 statement requires correction.**

**Corrected transition (PROPOSAL — NOT APPROVED):** validation failure before DELETE => remain AUTHENTICATED_USER (row still present) but request fails closed; successful replace => CLINIC_BOUND; post-DELETE failure => transaction abort/rollback => prior state restored if rollback completes; cleanup/teardown/expiry/revocation => NO_CONTEXT/effective deny.

**Disposition FND-12:** **Resolved as documentation correction.** Rev2 over-simplified failure state.

### FND-13 — Revocation semantics

| Event | What source shows | Immediate revocation of existing ledger row? |
|---|---|---|
| Session revoked (`auth_sessions.revoked_at` set) | `begin_request_context` and `begin_clinic_context` check `revoked_at IS NULL` at context (re)creation. Getters (`trusted_user_id/clinic_id/context_kind/staff_clinic_id/trusted_clinic_user_id`) do **not** join `auth_sessions`; they check only ledger row backend binding/kind/expiry. | **Not immediate by getter read.** Existing unexpired ledger row may remain readable until expiry/cleanup/rebind. **VERIFIED SOURCE FACT.** |
| User disabled/deactivated | begin_* checks users.is_active at creation/bind. Getters do not recheck user active state. | **Not immediate by getter read.** **VERIFIED SOURCE FACT.** |
| Clinic membership revoked | begin_clinic_context checks active membership at bind. `is_active_clinic_admin_for_clinic_context` rechecks active membership live (and active clinic) on call. Generic trusted getters do not. | **Partially immediate only for that admin helper's path; not generally immediate.** **VERIFIED SOURCE FACT.** |
| Clinic deactivated | begin_clinic_context checks clinic active. Admin helper rechecks clinic active. Generic getters do not. | **Partial / not general.** **VERIFIED SOURCE FACT.** |
| Context expires | All getters require `expires_at > pg_catalog.now()`; begin_* require unexpired. | **Effective on next getter/begin evaluation after expiry time.** **VERIFIED SOURCE FACT.** |
| Underlying auth session invalidated | Same as session revoked/user inactive; also context hash row expiry checked at begin_*. `invalidate_request_contexts(p_token_hash)` deletes ledger rows for sessions matching token hash (`a20000000001:293-313`) when called. | **Immediate only if invalidation/deletion path is executed and affects matching rows; getter-level automatic revocation is not proven.** **VERIFIED SOURCE FACT for function existence; invocation coverage UNKNOWN.** |

**Gap:** The architecture currently relies on bounded expiry + validation at mint/bind + explicit cleanup, not universal real-time revocation checks in every getter. B5 migration note states "READ COMMITTED snapshot semantics apply: revocation is statement-granular, not instantaneous." **OWNER DECISION REQUIRED** for acceptable revocation/freshness contract (align with V-11).

**Disposition FND-13:** **Resolved as gap documented.** No immediate-revocation claim may be made without evidence.

### FND-14 — JWT subject and database session identity binding

| Step | Evidence | Classification |
|---|---|---|
| JWT `sub` extracted/validated | `core/security.py:90-94` requires `sub` string UUID pattern; else TOKEN_INVALID. `deps.get_token_identity` parses `payload['sub']` as UUID (`deps.py:50-79`). | VERIFIED SOURCE FACT |
| JWT `sid` extracted/validated | `core/security.py:99-102` requires `sid` UUID string. `deps.get_request_db` parses `payload.get('sid')` as UUID (`deps.py:118-127`). | VERIFIED SOURCE FACT |
| App verifies relationship between `sub` and `sid`? | No source evidence found. `get_request_db` obtains `identity` from JWT sub dependency and `session_id` from payload sid, but does not compare `identity` to `auth_sessions.user_id` or to DB session row before/after `begin_request_context`. | VERIFIED SOURCE FACT (absence in inspected code) |
| DB session record binds session to user | `begin_request_context` selects `public.auth_sessions s WHERE s.id = p_sid` and later inserts ledger row with `user_id = v_session.user_id, session_id = p_sid` (`f0a7c3b91e46:120-177`). | VERIFIED SOURCE FACT |
| `begin_request_context` independently validates `sub`==session.user_id? | No. Function signature is `(p_sid uuid, p_context_raw text, p_nonce text)`; it receives no JWT sub and performs no user-id comparison. | VERIFIED SOURCE FACT |
| Raw proof/session/user consistently bound? | Proof hash is bound to session context row (`auth_session_context.session_id` + stored hash compared to hash of raw proof). Session row binds `id` to `user_id`. Ledger row stores session.user_id. But app-set GUC user (`set_user_context(db, identity)`) uses JWT `sub` after begin_request_context succeeds; no cross-check between JWT sub and session.user_id is performed. | VERIFIED SOURCE FACT |
| Exact comparison/location | Hash compare: `f0a7c3b91e46:147-152` (`v_context_hash := encode(digest(convert_to('ctx:' || p_context_raw, 'UTF8'),'sha256'),'hex')`; mismatch => invalid context). Session lookup by sid only: `f0a7c3b91e46:120-133`. App GUC set: `deps.py:136-137` uses JWT-derived identity. | VERIFIED SOURCE FACT |

**Conclusion:** **UNVERIFIED / NOT PROVEN** that JWT `sub` is independently bound to DB session user in the inspected request path. The DB binds proof to `sid` and uses `session.user_id`; the app binds GUC to JWT `sub`. These should match for legitimately issued tokens, but the mismatch case is not explicitly rejected in inspected code/SQL. **OWNER DECISION REQUIRED / design hardening needed** (either pass/compare sub in DB function or compare in app before GUC set).

**Disposition FND-14:** **Resolved as documented gap.**

### FND-15 — Policy inventory arithmetic

| Source | Statement |
|---|---|
| Stage 0 S-06 / S-03 (`CF_SEC_1_C_O12_STAGE0_EVIDENCE.md`) | "Policies depending on legacy getters **27 of 33**" (S-06/S-03). "Policies using trusted getters **4 of 33**: `session_isolation`, `token_isolation`, `users_read_self`, `users_update_self`" (S-06/S-07). Total 33. |
| G2 report (`CF_SEC_1_C_G2_EVIDENCE_REPORT.md`) | Actual 33. Reconciliation: "26 base tenant policies + 3 net from splitting `clinic_memberships` into 4 = 29; + 2 new tenant tables (`availability_impacts`, `notification_reads`) = 31; + 2 `clinicflow_auth_worker` outbox policies = 33". |
| Rev2 E3 | "26 base tenant policies + split membership (4) + availability_impacts + notification_reads + 2 auth-worker outbox policies = 33" — ambiguous; can be read as 34. |

**Correction (VERIFIED SOURCE FACT for cited report text; arithmetic reconciliation is documentation analysis):** The G2 reconciliation means the 26 base count already includes 1 original membership policy; splitting into 4 yields net +3 (total 29), not +4. Therefore: `26 base (includes 1 membership) + 3 net split = 29 + 2 new tenant tables = 31 + 2 outbox policies = 33`. Rev2's phrasing is misleading and should not be used as authoritative arithmetic.

| Category | Count | Status |
|---|---:|---|
| Base tenant policies including original 1 membership policy | 26 | HISTORICAL EVIDENCE (G2 reconciliation text) |
| Net increase from membership split (1 -> 4) | +3 | HISTORICAL EVIDENCE |
| Subtotal after split | 29 | Derived |
| `availability_impacts` + `notification_reads` | +2 | HISTORICAL EVIDENCE |
| auth worker outbox policies | +2 | HISTORICAL EVIDENCE |
| **Total** | **33** | HISTORICAL EVIDENCE / G2 observed |

**Limitation:** Complete per-policy name/command/role/USING/WITH CHECK inventory cannot be established without DB catalog or exhaustive migration replay. **DEPLOYED STATE UNVERIFIED.**

**Disposition FND-15:** **Resolved as documentation correction.** Arithmetic reconciled; inventory remains catalog-dependent.

### FND-16 — Context cleanup function identity

| Function | Signature | Definition source | Grants/owner (source) | App invocation | Notes |
|---|---|---|---|---|---|
| `app.end_request_context()` | no args | `f0a7c3b91e46:324-345` creates; downgrade drops. | Owner clinicflow_definer; REVOKE ALL FROM PUBLIC; GRANT EXECUTE TO app,runtime,auth,platform. | **No app call-site found** in inspected `backend/app/db/session.py` or `backend/app/api/deps.py` (grep showed only `end_request_contexts`). | Singular legacy/no-arg cleanup still defined by f0a7c3b91e46 unless later migration dropped it; no drop found in inspected a23b/a23c. **DEPLOYED STATE UNVERIFIED.** |
| `app.end_request_contexts(uuid,text[],integer[])` | `(p_session_id uuid, p_nonces text[], p_backend_pids integer[])` | `a23b00000001:38-99` (upgrade); downgrade revokes/drops this function. | Owner clinicflow_definer; REVOKE ALL FROM PUBLIC; GRANT EXECUTE TO `clinicflow_app, clinicflow_rls_runtime, clinicflow_auth`. | `session.py:209` executes `SELECT app.end_request_contexts(:s, :n, :p)` via independent autocommit connection when Engine-bound; `end_trusted_context()` called by deps finally blocks (`deps.py` request/platform cleanup). | Caller-bound nonce+backend_pid capability; keys recorded by `record_cleanup_identity()`. |
| `app.end_session_contexts(uuid)` | `(p_session_id uuid)` | Created earlier (a23p00000001 per a23c comment); **dropped by a23c00000001** upgrade after precondition check. | a23c recreates in downgrade with grants to app/runtime/platform/auth. | session.py comment: "legacy session-wide `app.end_session_contexts` is intentionally not called here" (`session.py:164`). No call-site found. | Retired by a23c. |

**Cleanup behavior (VERIFIED SOURCE FACT):** `end_trusted_context()` removes cached context first, then attempts nonce-bound DB cleanup on independent autocommit connection; on success clears tracking; on failure retains pending keys and logs sanitized warning; no identifiers logged. It runs in `finally` after rollback in deps. Cleanup errors do not mask original request outcome.

**Disposition FND-16:** **Resolved.** Names/signatures/call paths separated.

### FND-17 — `clinicflow_public` role attributes

| Attribute | Source evidence | Classification |
|---|---|---|
| Role creation | `a1c0d1000001:52-75` creates role if missing: `LOGIN PASSWORD ... NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS`. | VERIFIED SOURCE FACT (migration DDL) |
| LOGIN/NOLOGIN | LOGIN (source-defined). | VERIFIED SOURCE FACT |
| SUPERUSER/CREATEDB/CREATEROLE/INHERIT/BYPASSRLS | NOSUPERUSER, NOCREATEDB, NOCREATEROLE, NOINHERIT, NOBYPASSRLS (source-defined). | VERIFIED SOURCE FACT |
| Memberships in other roles | No GRANT role membership statements to/from clinicflow_public in inspected migration; only function/schema grants. | VERIFIED SOURCE FACT (absence in inspected migration) / DEPLOYED STATE UNVERIFIED |
| Table/sequence/function default privileges | Migration revokes ALL on tables/sequences/functions in public/app and alters default privileges in public/app for role; revokes CREATE on schemas public,app,app_private. | VERIFIED SOURCE FACT |
| Allowed grants | `GRANT USAGE ON SCHEMA app`; GRANT EXECUTE on `app.public_clinic_profile(text)`, `app.public_clinic_directory()`, `app.begin_public_session(text,text)`. | VERIFIED SOURCE FACT |
| Actual deployed role/catalog state | Not inspected. | DEPLOYED STATE UNVERIFIED |

**Disposition FND-17:** **Resolved for source-defined attributes; deployed state UNKNOWN.**

### FND-18 — Separate O12 security from WP1 transaction correctness

**O12 security verification (scope):** tenant isolation; unauthorized cross-tenant reads/writes denied; forged/invalid/missing/stale context rejected; trusted identity and clinic binding correctness; authorization/RLS/grant enforcement; no caller-controlled GUC authority.  
**Evidence expectation:** G2-01..G2-13/G2-15..G2-20 as applicable, with catalog/SQL/HTTP evidence on reconciled disposable DB under approved scope; exact negative forgery cases sourced (N7). No production claim.

**WP1 transaction correctness (separate scope):** concurrent idempotency races; payload-hash conflicts; lease/fencing behavior; unknown-commit reconciliation; confirmed commit/abort outcomes; single-winner/duplicate prevention under concurrency.  
**Evidence expectation:** WP1/D5-specific transaction/idempotency tests with deterministic concurrency harness, commit/abort/unknown-commit outcomes, and WP1 acceptance criteria. **Not satisfied by O12 G2 isolation tests.**

**G2-14 correction:** Rev2 listed G2-14 as "Concurrency/idempotency race" with D5/WP1 dependency. This is **WP1 correctness-oriented**, not pure O12 context-isolation proof. It may be related to security-adjacent denial behavior but **must not be used as O12-only closure proof**, and an O12 pass must not imply WP1 pass. Keep as separate track/gate dependency.

**Disposition FND-18:** **Resolved as documentation correction.** Scopes separated.

### FND-19 — Public context and privilege boundaries

| Item | Evidence | Classification |
|---|---|---|
| `begin_public_context` signature | `app.begin_public_context(p_clinic_id uuid, p_nonce text) RETURNS void` (`f0a7c3b91e46:192-246`). | VERIFIED SOURCE FACT |
| `begin_public_context` validation/behavior | Validates clinic_id/non-null, nonce regex `^[A-Za-z0-9_-]{16,64}$`; validates clinic exists and `status='active'`; deletes backend-bound rows; inserts `kind='public'` row with `user_id NULL`, `session_id NULL`, `clinic_id=p_clinic_id`, `expires_at now()+15 minutes`. | VERIFIED SOURCE FACT |
| `begin_public_context` grants (source) | f0a7c3b91e46: REVOKE ALL FROM PUBLIC; GRANT EXECUTE TO `{APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, public` (PostgreSQL PUBLIC). a1c0d1000001 revokes from PUBLIC again and downgrades restores to PUBLIC. No grant to clinicflow_public shown. | VERIFIED SOURCE FACT |
| `begin_public_session` wrapper | `app.begin_public_session(p_slug text, p_nonce text) RETURNS uuid`, SECURITY DEFINER, `SET search_path = pg_catalog, public`, owner altered to clinicflow_definer (`a1c0d1000001:100-170`). Validates slug/non-empty/max 120 and nonce format; resolves clinic via `app.public_clinic_profile(btrim(p_slug))`; rejects missing clinic; calls `app.begin_public_context(v_clinic_id, p_nonce)`; returns clinic_id. GRANT EXECUTE to clinicflow_public only (REVOKE PUBLIC). | VERIFIED SOURCE FACT |
| Who can invoke | Source-defined: clinicflow_public can invoke wrapper/profile/directory; begin_public_context was granted to app/runtime/auth and PostgreSQL PUBLIC in f0a7c3b91e46 then PUBLIC revoked by a1c0d1000001 (app/runtime/auth grants from f0a7c3b91e46 remain unless later changed — not fully traced). Deployed effective grants UNKNOWN. | VERIFIED SOURCE FACT (partial) / DEPLOYED STATE UNVERIFIED |
| Public operations intended | Public clinic profile/directory and public-context establishment by slug (wrapper). Exact route mapping not fully inspected in this pass. | PARTIAL / UNKNOWN |
| Can public context access clinic-private/user-private operations? | Public ledger row has NULL user/session and only clinic_id; `trusted_user_id()` excludes non-user kind; `trusted_staff_clinic_id()` excludes public kind. But actual table-policy behavior depends on each policy and grants; cannot be proven safe without full policy/grant/runtime tests. | VERIFIED SOURCE FACT for getter semantics; overall safety UNKNOWN / DEPLOYED STATE UNVERIFIED |
| Security boundaries required (PROPOSAL — NOT APPROVED) | PUBLIC role must not retain EXECUTE on public-context functions; only minimal role should execute wrapper; wrapper must validate slug/clinic active/nonce; begin_public_context must not accept arbitrary clinic without validation (wrapper provides slug validation); public context must never yield user identity; RLS policies must explicitly deny public kind except allowlisted public reads; rate limiting/abuse controls required (A1.3 noted historically). | DESIGN PROPOSAL / OWNER DECISION REQUIRED |

**Disposition FND-19:** **Resolved as boundary/gap analysis; privilege closure NOT proven.**

## 5. Corrected identity/context lifecycle

- **Confirmed:** `trusted_user_id()` = kind `user` only. `trusted_clinic_user_id()` = kind `clinic` only. `begin_clinic_context` copies user/session from validated user row into clinic row then deletes backend rows and inserts clinic row. This preserves user identity for clinic-context helper but breaks generic `trusted_user_id()` continuity (C.7). 
- **Correction:** Rev2 must not present a new `TRUSTED_USER()` as the first option before evaluating existing `trusted_clinic_user_id()`/`is_active_clinic_admin_for_clinic_context()`. Existing helpers are suitable for clinic-admin/clinic-context use, not generic pre-bind user identity.
- **Lifecycle invariant (PROPOSAL):** user identity is immutable during clinic bind (copied from validated row, not caller input). Public context never carries user identity. Any generic continuity helper must exclude public kind, require backend-bound unexpired row, and be owner-approved.

## 6. Corrected context failure and rollback state table

| Case | DB function behavior (source) | Transaction/app effect | Final state |
|---|---|---|---|
| begin_request_context validation failure | Raises before insert | No ledger row inserted by function | NO_CONTEXT (or prior state rolled back) |
| begin_request_context success | Deletes backend rows, inserts user row | Commit makes row visible for session use | AUTHENTICATED_USER |
| begin_clinic_context validation failure before DELETE | Raises before DELETE | Prior user row not deleted by function | AUTHENTICATED_USER (request denied) |
| begin_clinic_context success | DELETE backend rows then INSERT clinic row | Commit persists replacement | CLINIC_BOUND |
| begin_clinic_context DELETE done but INSERT fails | Exception; statement transaction aborts | Rollback restores pre-statement state | Prior committed state restored (likely AUTHENTICATED_USER) if rollback succeeds; **UNKNOWN on abnormal termination** |
| App exception after DB call | App rollback/close/cleanup paths run | DB rollback; cleanup attempts nonce-bound delete | NO_CONTEXT/effective deny |
| Cleanup failure | end_trusted_context retains pending keys, warns | Bounded TTL fallback | Row may expire later; no auth leak by itself (getters still expiry-bound) |

## 7. Revocation and freshness analysis

- Getter freshness: checks backend pid/start, kind, expiry. No session revoked/user active/clinic active/membership active recheck in generic getters.
- Bind freshness: begin_request_context/begin_clinic_context revalidate session/user/context/membership/clinic at mint/bind.
- Admin helper freshness: rechecks active membership and active clinic live.
- Invalidation function: `invalidate_request_contexts(token_hash)` exists; invocation coverage not fully inspected.
- **No immediate revocation guarantee** for already-minted contexts except expiry/explicit deletion/rebind paths. **OWNER DECISION REQUIRED** (V-11).

## 8. JWT-to-database identity binding analysis

- Verified: JWT signature/type/ver/sid/sub/ctx/jti/iat/exp validated by app; DB validates sid session + context proof hash + session/user active/expiry.
- Not proven: JWT `sub` equality to `auth_sessions.user_id` for that `sid`.
- Risk: app GUC set to JWT sub while DB ledger set to session.user_id; mismatch not explicitly blocked in inspected path.
- Required evidence/fix decision: add explicit comparison (app or DB) and negative test. **UNKNOWN until implemented/tested.**

## 9. Corrected policy inventory and arithmetic

- Observed/historical total: **33**.
- Corrected arithmetic: 26 base (includes 1 clinic_memberships) + 3 net split = 29 + 2 new tables = 31 + 2 auth_worker outbox = 33.
- Rev2 ambiguous phrasing corrected.
- Exact policy inventory still requires catalog extraction. **DEPLOYED STATE UNVERIFIED.**

## 10. Cleanup function and invocation analysis

- App uses `end_request_contexts(uuid,text[],integer[])` only (`session.py`).
- Legacy `end_session_contexts(uuid)` dropped by a23c. `end_request_context()` (no-arg) defined by f0a7c3b91e46; no app call found; retirement status UNKNOWN.
- Cleanup invoked in deps finally after rollback; independent autocommit connection used for engine-bound sessions.

## 11. Database role attribute evidence limitations

- Source-defined `clinicflow_public`: LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS; limited grants.
- Actual role attributes/memberships/effective grants in any deployed DB: **UNKNOWN / DEPLOYED STATE UNVERIFIED** (no catalog access).

## 12. Separated O12 and WP1 acceptance criteria

- **O12 acceptance (security):** context authenticity, no GUC authority, tenant isolation, role/grant boundaries, revocation/freshness as approved, public boundary, evidence integrity. G2-14 is not O12 closure proof.
- **WP1 acceptance (transaction correctness):** idempotency/concurrency single-winner, payload conflict, lease/fencing, unknown-commit reconciliation, commit/abort confirmation. Requires separate WP1 tests/evidence.
- O12 PASS must not imply WP1 PASS.

## 13. Public context privilege-boundary analysis

- Wrapper is slug-validated and definer-owned; direct begin_public_context had broad grants historically and PUBLIC revoke was applied by A1.1 migration. Effective deployed grants unknown.
- Public context carries no user/session identity and is excluded by user/staff getters.
- Remaining risks: PUBLIC/role execute drift, missing rate limiting, policy-level allowlist completeness, deployed grant state unknown. **OWNER DECISION REQUIRED / catalog proof required.**

## 14. Consolidated verified facts, proposals, owner decisions, unknowns

**Verified facts:** C.7 continuity gap; begin_clinic_context copy/delete/insert order; existing clinic-context helper semantics; cleanup uses `end_request_contexts` with nonce/pid binding; a23c drops `end_session_contexts`; clinicflow_public source DDL attributes; begin_public_session wrapper validates slug/nonce and resolves active clinic; begin_public_context creates public NULL-user/session row; JWT sub/sid validated by app but no sub-to-session DB compare in inspected path.

**Design proposals (NOT APPROVED):** any generic TRUSTED_USER helper; role/grant hardening; rollback/recreate rule; revocation freshness contract; sub/session binding hardening.

**Owner decisions required:** D3/D4/V-06/F15/A-01/V-11/N-04/R-05/F-09/F-11/V-04/grant matrix/TRUSTED_USER semantics/OWN-02 numeric precision/env spec/N-02/ANCHORs/O10.

**UNKNOWN / NOT VERIFIED / DEPLOYED STATE UNVERIFIED:** deployed catalog/grants/role memberships/policy text inventory; N7 a-o case definitions; runtime behavior; whether end_request_context() singular remains deployed; full public route coverage; production topology.

## 15. Remaining blockers and prerequisite dependencies

All Rev2 blockers remain: no S2-REH, no S3/S4/S5, no O12/G1/G2 closure. Additional Rev3-documented blockers: JWT sub-session binding not independently enforced; revocation not immediate in getters; Rev2 clinic-bind failure wording corrected; policy arithmetic corrected but catalog inventory missing.

## 16. Final readiness assessment

- Revision-3 documentation correction: complete for FND-11..FND-19 with evidence classification.
- Architecture ready for implementation: **NO**.
- S2-REH authorized: **NO**.
- O12/G1/G2 closed: **NO**.

## 17. Stop conditions and non-authorization statement

Stop conditions encountered/recorded: catalog/deployed-state evidence unavailable (no DB access); N7 a-o definitions missing; policy full inventory incomplete; some runtime semantics unproven. No gaps filled by assumption.

**Non-authorization statement:** This document is documentation only. It does **not** authorize implementation, migration, role/grant/policy/function changes, DB rehearsal, tests, gate closure, or S2/S3/S4/S5 execution. Separate review and explicit owner authorization are mandatory.

## 18. Final verification checklist

- Pre-existing dirty/untracked work preserved: YES (see §2 and post-task git status).
- New file created only: `docs/security/CF_O12_S1_DESIGN_REV3_INDEPENDENT_REVIEW_CORRECTIONS_2026-12-25.md`.
- No code/DB/migration/role/grant/policy/test/config changes: YES.
- FND-11..FND-19 each have explicit disposition: YES.
- No gate closure / no new implementation authorization: YES.
