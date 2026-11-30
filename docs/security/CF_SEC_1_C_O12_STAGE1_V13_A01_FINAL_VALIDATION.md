# CF-SEC-1-C — O12 Stage-1 V-13 / A-01 Final Independent Validation

**Date:** 2026-11-26
**Scope:** Strictly read-only independent review of `docs/security/CF_SEC_1_C_O12_STAGE1_V13_A01_CORRECTIONS.md` against `CF_SEC_1_C_O12_STAGE1_V11_V13_FINAL_VALIDATION.md`, the V-01–V-12 correction/validation chain, current head evidence, migration definitions, trusted-context lifecycle source, authentication and proof-validation code, platform-admin authorization code, platform audit-writing paths and O12 Stage-1 design/decision documents.
**Overall verdict:** **READY FOR CONSOLIDATION**

This verdict means the V-13/A-01 correction document is suitable to be carried forward into the owner decision package as a validated design artifact. It resolves the three evidence-gate defects that caused the prior `NEEDS CORRECTIONS` verdict, defines A-01 as an architecture prerequisite without claiming implementation, and preserves every earlier finding, decision boundary and authorization boundary. It does **not** mean A-01 is closed, scenario 72c is executable, any scenario was run, or implementation is authorized.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**

---

## 1. Review method and evidence boundary

This review was static and read-only. No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration or production systems were modified. No DDL/DML, migration, test, scenario, commit, push or deployment was performed. No runtime state is claimed as observed by this document.

Evidence used but **not re-executed**:

- `var/evidence/g2-baseline-2026-11-25/E-01_head.txt:9`: `b5c100000001 (head)`.
- OD-5 evidence catalogue and earlier O12 evidence references were read for continuity only.

Static inspection performed:

- `CF_SEC_1_C_O12_STAGE1_V13_A01_CORRECTIONS.md` in full.
- `CF_SEC_1_C_O12_STAGE1_V11_V13_FINAL_VALIDATION.md`, `V11_V13_CORRECTIONS.md`, `V05_V10_FINAL_VALIDATION.md`, `V05_V10_CORRECTIONS.md`, `V02_V04_FINAL_VALIDATION.md`, `V01_FINAL_VALIDATION.md` and `CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md`.
- Migration graph and current function definitions for the ledger, trusted getters, bounded-expiry primitives, invalidation, cleanup, platform admin helpers and F15.
- Application source for token issuance/verification, proof-bound request/platform sessions, compatibility helpers, cleanup, platform route/dependencies and audit writers.
- Independent enumeration of application `write_audit` / `_write_audit` call sites.

No scenario was executed or simulated. No evidence hash was changed. All earlier O12 documents remain unchanged. The only new document produced by this validation is `docs/security/CF_SEC_1_C_O12_STAGE1_V13_A01_FINAL_VALIDATION.md`.

---

## 2. Finding-by-finding disposition

| Finding / item | Disposition in this validation | Basis |
|---|---|---|
| **V-01** | **PRESERVED; NOT REOPENED** | Reserved `actor_snapshot` ownership and authoritative construction remain as previously recorded. No new evidence contradicts them. |
| **V-02** | **PRESERVED; NOT REOPENED** | Five-definer-writer inventory remains; detailed inaccuracies were superseded by V-05–V-09 and are not re-litigated. |
| **V-03** | **PRESERVED; NOT REOPENED** | `actor_user_id` remains non-authoritative as snapshot identity. Scenario 70 is unchanged. |
| **V-04** | **PRESERVED; OWNER CHOICE PENDING** | Option A/B remains unselected. Option B is an engineering recommendation only. |
| **V-05** | **VERIFIED CORRECTED IN DESIGN; PRESERVED** | Server-built `status`/`reason` and reserved-key merge rules remain design-only. `d9c2e4b17f60:503-507,548-562`. |
| **V-06** | **PARTIALLY CORRECTED; PRESERVED** | Current F15 actor is still legacy GUC (`d9c2e4b17f60:555`). A-01 refines the required one-identity contract but does not close V-06. |
| **V-07** | **VERIFIED CORRECTED IN DESIGN; PRESERVED** | `search_path = pg_catalog, public` remains the reported current value after `f0a7c3b91e4b:60-72,86-87`. |
| **V-08** | **VERIFIED CORRECTED IN DESIGN; PRESERVED** | Independent grep found 27 textual matches: 2 definitions, 22 direct calls, 3 wrapper invocations = 25 application audit operations. |
| **V-09** | **VERIFIED CORRECTED IN DESIGN — OWNER SELECTION PENDING** | Privilege model preserved; Option B details and selection remain open. |
| **V-10** | **PARTIALLY CORRECTED; PRESERVED** | Scenarios 70 and 71 remain adequate. Scenario 72 evidence gates are now adequately corrected at design level; no runtime claim results. |
| **V-11** | **CONFIRMED OPEN ARCHITECTURE PREREQUISITE** | No current-operation freshness control exists. Logical expiry and best-effort cleanup are not sufficient. Corrections §3 and §6.4 preserve this accurately. |
| **V-12** | **VERIFIED DOCUMENTATION DEFECT; SOURCE FIX DEFERRED** | `deps.py:326-331` remains stale; executed call at `:334` uses `app.assert_platform_admin()`. No source change was made. |
| **V-13 / 72c** | **CORRECTED AS BLOCKED DESIGN SCENARIO** | Current architecture lacks a reliable trusted-to-compatibility transition. Conditional evidence procedure is future/harness-only and explicitly not current reachability. |
| **V-13 / 72d** | **CORRECTED IN DESIGN; NOT EXECUTABLE UNTIL A-01/F15 CUTOVER** | Four-identity provenance chain, mandatory forged-GUC differential and caller-parameter exclusion are now specified. Current head still lacks the authoritative binding. |
| **V-13 / 72e** | **CORRECTED IN DESIGN; NOT EXECUTED** | Six invalid-context conditions are separated by execution layer and getter/establishment behavior. Invalid proof is establishment-time; stale/expired rows are getter-observable. |
| **A-01** | **ARCHITECTURE PREREQUISITE DEFINED; REMAINS OPEN** | Contract is complete enough for a future design and does not prescribe an unsupported implementation. It is not approved or implemented. |
| **Scenarios 68b / 72a / 72b** | **PRESERVED; NOT REOPENED** | Assessments at `V11_V13_FINAL_VALIDATION:132-134` remain valid with phase labeling. |
| **Scenarios 70 / 71** | **PRESERVED; NOT REOPENED** | Service-level mismatched-`actor_user_id` and direct-SQL runtime-credential tests remain unchanged. |
| **Audit inventory** | **VERIFIED PRESERVED** | 22 direct `write_audit` calls + 3 `_write_audit` wrapper invocations = 25 application operations. Earlier “27 call sites” remains rejected. |
| **Cross-document consistency** | **CONFIRMED** | No prior finding is closed, no V-04 option selected, no owner decision inferred, no implementation authorized. See §8 for one non-blocking wording precision. |

---

## 3. Scenario 72c — blocked transition

### 3.1 Architecture reality at current head

The corrections document's blocked classification is accurate.

- `app_private.request_context` is keyed by `(backend_pid, backend_start, nonce)` (`f0a7c3b91e46:54-79`). The stored `backend_start` is `pg_catalog.pg_postmaster_start_time()`, i.e. postmaster start, not a per-connection start timestamp (`f0a7c3b91e46:160-174`).
- `app.trusted_user_id()` reads only `backend_pid`, postmaster start, `kind='user'` and `expires_at > now()` (`f0a7c3b91e46:254-274`, search path pinned by `f0a7c3b91e4b:60-72,86-87`). It is not nonce-bound to the current operation.
- Current `begin_request_context` validates proof/session state and inserts a bounded-expiry row using `LEAST(session.expires_at, context.expires_at, now() + interval '5 minutes')` (`a20000000001:43-149`, especially `:62-137`).
- Cleanup is nonce-bound via `app.end_request_contexts` (`a23b00000001:35-99`) and deliberately omits `backend_start` as an isolation boundary (`a23b00000001:74-83`). Application cleanup clears cached proof before cleanup, retries on failure and documents a bounded TTL fallback (`backend/app/db/session.py:86-117,157-247`). The 64-key overflow fallback leaves additional rows to TTL. There is no physical sweeper; B-01 logical-expiry-only remains accepted.
- `RLSSession.after_begin` re-establishes context only when memory-only proof artifacts are cached (`backend/app/db/session.py:274-306`). After `end_trusted_context` clears the cache, a reused backend is not revalidated.
- `create_platform_request_session` sets only the legacy GUC, yields, rolls back and closes (`backend/app/db/session.py:638-660`). It does not call `begin_request_context`, does not cache proof artifacts, does not call `end_trusted_context`, and does not read or clear ledger state. No current platform route uses it for F12–F15; `backend/app/api/v1/platform.py:54-79` uses `get_platform_db`.
- There is no `compatibility_mode` flag, no transition function, and no request-level freshness marker checked by `trusted_user_id()`.

Therefore no existing cleanup, expiry, transaction or pool behavior establishes the required invariant. The stale-ledger condition is statically possible under cleanup failure/overflow and backend reuse, but an application-reachable transition is unproven.

### 3.2 Conditional evidence procedure

Corrections §3.2 is correctly framed as an acceptance specification for a separately authorized harness or future approved architecture, not as a claim of current reachability. It requires:

- a real proof-bound Phase A establishment with server-generated nonce (`deps.py:169-239`; `session.py:86-96`);
- committed establishment transaction and visible ledger row;
- deliberately injected cleanup failure/simulation, explicitly labelled fault injection rather than a supported transition;
- ledger snapshot including backend identity, nonce, kind, user/session, created/expiry and stored proof hash only;
- Phase B GUC-only setup with a different identity and captured backend identity equality;
- absence of cached `TRUSTED_CONTEXT_KEY` proof artifacts and absence of any fresh `begin_request_context`/`after_begin` re-establishment;
- unchanged Phase A nonce and row;
- Phase C outcome under both current head and the target contract, with current-head success recorded as a defect demonstration, not a pass;
- Phase D evidence that the earlier context did not authorize the later operation, including no state change and no audit row under the target contract.

This does not imply that the harness exists or that scenario 72c was run. The blocked status and architecture prerequisite are explicit at corrections §3.3 and §8.2.

### 3.3 Assessment

**72c disposition: BLOCKED DESIGN SCENARIO; ADEQUATE AS A FUTURE ACCEPTANCE SPECIFICATION.** It must not be recorded as reachable, executed, passed or failed green under current head.

---

## 4. Scenario 72d — four-identity provenance

### 4.1 Identity chain

| # | Identity | Actual source | Validation / trust boundary | Current-head status |
|---:|---|---|---|---|
| 1 | Authentication token subject | `sub` claim in signed access token (`backend/app/core/security.py:42-75`) | `decode_access_token` verifies signature, type, `ver`, `sid`, `ctx`, `jti`, `iat`/`exp`; `get_token_identity` extracts `sub` only from verified claims (`backend/app/api/deps.py:53-79`) | Verified in source |
| 2 | Trusted request-context ledger identity | `auth_sessions.user_id` selected by validated `sid`, inserted by `app.begin_request_context` (`a20000000001:43-149`) | Raw `cf_ctx` proof is hashed as `sha256('ctx:' || proof)` and compared with `app_private.auth_session_context.context_hash`; session revocation/expiry, active user and context expiry are checked (`a20000000001:74-113`) | Verified in source/migration |
| 3 | Platform-admin authorization identity | `public.platform_admins.user_id` matched to `app.trusted_user_id()` (`a21b00000001:26-43`) | `app.is_platform_admin()` uses the trusted getter with no GUC fallback; `app.assert_platform_admin()` raises `42501` (`d9c2e4b17f60:349-365`) | Verified in migration |
| 4 | Audit actor identity | Current head: `app.current_user_id()` legacy GUC (`d9c2e4b17f60:555`; `a6fc060e752a:24-30`). Target: same server-resolved trusted identity that passed platform authorization. | Current head: caller-settable at DB/session layer; on normal HTTP route `get_platform_db` dual-writes it from token `sub` after proof success (`deps.py:233-237`). Target must be server-resolved only. | Verified defect; A-01 target unimplemented |

### 4.2 Binding checks

The corrections document now distinguishes trusted provenance from simple value equality:

- signed-token binding covers `sub`, `sid` and hashed `ctx` (`core/security.py:64-75`; `deps.py:67-79`);
- raw proof is bound to `auth_session_context.context_hash` for the token's `sid` by `begin_request_context` (`a20000000001:93-113`);
- ledger row provenance is the validated session row, not a caller-supplied user id (`a20000000001:115-137`);
- platform authorization is keyed to the trusted getter identity (`a21b00000001:29-41`);
- audit actor must be assigned from the same resolved identity that passed authorization (target contract);

Current head has no explicit platform-path assertion that token `sub`, ledger identity and session row identity agree. Corrections §4.2 item 4 records this correctly. The implementation plan requires an explicit match assertion for `get_request_db` (`CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:96`) and a trusted-identity assertion for platform audit writes at `:97`; corrections §4.2:159 should be read narrowly as “not the same explicit token-sub equality form for `get_platform_db`”, not as “no platform assertion is planned”. This is a wording precision only and does not change the A-01 contract.

An additional current-head observation, recorded here but not treated as A-01 compliance: on the HTTP route, `get_platform_admin` depends on `get_current_user` (`deps.py:323-339`), which calls `user_by_id(db, identity)` (`deps.py:271-276`; `auth.py:539-543`) on the proof-bound runtime session. `users_read_self` permits only `id = app.trusted_user_id()` (`a22g10000001:49-58`). Consequently a token-subject/ledger mismatch is likely to fail before the route through RLS user lookup. That is an implicit HTTP-layer fail-closed effect, not an explicit platform authorization/audit binding, and it does not cover direct/service paths, the GUC audit actor, or stale ledger context. It must not be promoted to an A-01 guarantee.

### 4.3 Forged-GUC and caller-parameter exclusion

- The mandatory forged-GUC differential at corrections §4.3:4 is the correct test for GUC non-authority. Under current head it would expose the legacy actor defect at `d9c2e4b17f60:555`; under the target contract authorization and actor must not change.
- F15 has no actor parameter (`d9c2e4b17f60:471-475`); the HTTP payload supplies only `status` and `reason` (`platform.py:54-79`; `PlatformClinicStatusUpdate`). There is no request body, header, path parameter or ORM field that supplies the F15 audit actor.
- `get_platform_admin` returns a `User` resolved from token identity (`deps.py:323-339`), but the executed authorization is `SELECT app.assert_platform_admin()` on the platform session. The returned object is not the database authority source.
- Snapshot adoption remains an owner decision; if adopted, the snapshot must be server-derived from the verified identity and never from GUC, request body or `actor_user_id`.

### 4.4 Assessment

**72d disposition: CORRECTED IN DESIGN; NOT EXECUTABLE AS AN AUTHORITATIVE TRUSTED-ACTOR PROOF UNTIL A-01/F15 CUTOVER.** The required proof chain is specified without inventing guarantees absent from source. Missing guarantees are recorded in §9.

---

## 5. Scenario 72e — separated failure matrix

| Condition | Reachable layer | Static result / expected result | Audit behavior | Assessment |
|---|---|---|---|---|
| Expired ledger row | Direct/service or controlled harness; row exists with `expires_at <= now()` | Getter predicate `expires_at > now()` fails (`f0a7c3b91e46:261-266`); `trusted_user_id()` NULL; admin check false; `assert_platform_admin()` raises `42501` | No F15 writes; no audit row; no snapshot | Correctly specified |
| Missing ledger row | Direct/service or controlled harness; no matching unexpired `kind='user'` row | Same fail-closed getter result | Same as expired row | Correctly specified; overlaps with expired at getter observation |
| Invalid or mismatched proof | HTTP establishment via `get_platform_db` | Missing/invalid `cf_ctx` or hash mismatch fails in `begin_request_context` (`a20000000001:62-113`); dependency maps DBAPIError/generic failure to `AUTH_CONTEXT_REQUIRED` (`deps.py:212-231`) | No route entry, no F15 call, no audit row | Correctly separated as establishment-time failure; must not be conflated with post-establishment invalidity |
| Backend PID/postmaster-start mismatch | Direct harness | Getter predicates at `f0a7c3b91e46:263-264` fail; no trusted identity | No audit row; no snapshot | Correctly specified; overlaps with missing row at getter result |
| Token subject / ledger identity mismatch | HTTP may fail implicitly via RLS user lookup; explicit A-01 platform assertion absent at head | Target contract: fail closed before writes. Current head: no explicit platform-path equality proof; HTTP implicit behavior is not a platform binding | Target: no audit row; no snapshot. Current head must not be scored green | Correctly treated as unproven A-01 condition; see §4.2 |
| Platform-admin authorization mismatch | Direct/service or HTTP | Trusted identity valid but no `platform_admins` row; `is_platform_admin()` false (`a21b00000001:29-41`); `assert_platform_admin()` raises `42501` (`d9c2e4b17f60:349-365`); direct F15 returns before UPDATE (`d9c2e4b17f60:499-501`) | No clinic update, notification or audit row; GUC shown non-authoritative | Correctly specified |

### 5.1 Outcome distinctions

- `deps.py:212-231` fails before route entry for proof problems; `d9c2e4b17f60:499-501` returns before `UPDATE clinics` for authorization failure. Evidence must show unchanged `clinics`, `notifications` and `audit_logs` counts.
- No rejection audit exists at current head. Corrections §5.2 correctly requires any future rejection audit to be separately authorized and to use only an independently verified identity or no actor identity.
- No invalid identity may produce an actor snapshot under the target contract. Snapshot adoption and field set remain owner decisions.
- Corrections §5.3 correctly states that `trusted_user_id()` does not revalidate the proof hash after insertion; proof mismatch is establishment-time, and post-establishment proof/session changes require explicit invalidation or freshness enforcement (V-11/A-01).

### 5.2 Overlaps and missing negative tests

Overlaps:

- expired row and backend mismatch both present as NULL getter;
- missing row and expired row are distinguishable only by ledger query evidence, not by getter output;
- platform-admin mismatch and stale-ledger authorization failure can produce the same no-write outcome but have different provenance;
- invalid proof and token/ledger mismatch both prevent the route at current head through different layers.

Additional negative tests to include in any future approved test plan, not required to alter this design validation:

- token `ctx` claim diverging from the raw proof hash, if a future contract elects to bind that claim explicitly;
- session revoked, refresh token rotated, or user deactivated after establishment without explicit invalidation (V-11 stale-row case);
- nonce replay/duplicate row for the same backend;
- cleanup failure or 64-key overflow followed by pool reuse (72c, currently blocked);
- forged GUC naming a platform admin while the trusted identity is not an admin;
- attempted caller-supplied `actor_user_id` or `actor_snapshot` key on the F15 HTTP payload, asserting schema rejection;
- platform-admin row removed or changed between authorization and audit write under the target contract.

---

## 6. A-01 architecture-contract assessment

### 6.1 Completeness

Corrections §6 defines one authoritative identity provenance chain and is complete enough to guide a future design:

1. signed token carries `sub`, `sid`, hashed `ctx` (`core/security.py:42-75`);
2. verified token identity is extracted from verified claims (`deps.py:53-79`);
3. proof-bound `begin_request_context` validates session/proof/user state and inserts the validated session user (`a20000000001:43-149`);
4. fresh operation binding is required for protected operations, with V-11 explicitly unresolved (`V11_V13_FINAL_VALIDATION:82-86`; corrections §6.4);
5. platform authorization uses the same resolved trusted identity (`a21b00000001:26-43`; `d9c2e4b17f60:349-365`);
6. audit actor must be the same resolved identity that passed authorization, replacing `d9c2e4b17f60:555` only under a separate cutover;
7. missing, expired, stale, backend-mismatched, proof-mismatched, token/ledger-mismatched or admin-mismatched identity fails closed before writes;
8. caller-selected identity via GUC, body, header or compatibility session is non-authoritative;
9. `app.current_user_id()`, `create_platform_request_session`, `get_db_with_rls` and `RLSContext` are non-authoritative for platform authorization and actor attribution;
10. successful audit attribution follows the identity that actually passed the platform-admin check.

The exact enforcement point—application dependency, F15 definer body, or approved definer helper—is deliberately left to a separate authorized decision. This is appropriate: the document does not prescribe an unsupported implementation.

### 6.2 Verified capabilities versus proposed mechanisms

Verified at current head:

- signed v2 token structure and verification (`core/security.py:42-75`; `deps.py:53-79`; `decode_access_token` at `core/security.py:78-112`);
- proof/session validation and ledger insert (`a20000000001:43-149`);
- backend/expiry-bound trusted getter (`f0a7c3b91e46:254-274`; `f0a7c3b91e4b:60-72,86-87`);
- trusted platform-admin check with no GUC fallback (`a21b00000001:26-43`);
- `42501` assertion failure (`d9c2e4b17f60:349-365`);
- platform F12–F15 EXECUTE boundary (`d3a7f1c9b205:170-213,281-308`);
- proof-bound `get_platform_db` setup/cleanup (`deps.py:169-258`);
- nonce-bound cleanup with bounded TTL fallback (`session.py:86-117,157-247`; `a23b00000001:35-99`);
- current F15 legacy GUC actor as a verified defect (`d9c2e4b17f60:555`).

Proposed but not implemented or approved:

- explicit platform-path token/ledger/session equality assertion;
- current-operation freshness proof (V-11);
- one server-resolved identity for authorization and audit actor;
- replacement of `d9c2e4b17f60:555`;
- mandatory forged-GUC differential evidence;
- fail-closed token/ledger and ledger/admin mismatch handling;
- rejection-audit semantics where no verified identity exists;
- compatibility-session policy for `create_platform_request_session`;
- V-12 source docstring fix.

### 6.3 Dependencies and authorization boundary

A-01 depends on V-11 freshness/invalidation, the V-06/F15 cutover, V-12 source correction, V-04/B-02/N-02 decisions, compatibility policy and separate test authorization. Corrections §6.4 and §8.2 record these dependencies. No migration, grant, policy, function body, application change or runtime test is authorized by this validation.

---

## 7. Cross-document consistency

- V-11 remains open. No source evidence at head `b5c100000001` provides current-operation freshness.
- Scenario 72c remains blocked. No current HTTP transition was found; no harness was executed.
- V-12 remains deferred. `deps.py:326-331` is unchanged.
- Scenarios 70 and 71 remain unchanged from `V05_V10_FINAL_VALIDATION:278-298`.
- Scenario 68b remains as assessed at `V11_V13_FINAL_VALIDATION:132`; 72a and 72b remain at `:133-134`.
- V-05, V-07, V-08 and V-09 dispositions are preserved without re-rating.
- V-06 remains partially corrected; A-01 is a refinement, not a closure.
- V-10 remains partially corrected at finding level, with scenario 72 evidence gates now adequately expressed as design acceptance specifications.
- Audit inventory remains 22 direct `write_audit` calls + 3 `_write_audit` wrapper invocations = 25 application operations. Independent grep found 27 textual matches: 2 definitions (`services/audit.py:10`; `services/availability_ops.py:343`), 22 direct calls and 3 wrapper invocations. The earlier “27 call sites” figure remains rejected.
- V-04 Option A/B remains unselected; Option B is an engineering recommendation only.
- No prior finding is declared closed; no owner decision or implementation authorization is inferred.
- One non-blocking wording precision is noted in §4.2: corrections §4.2:159 should not be read as denying the platform assertion requirement at implementation plan `:97`; it denies only the same explicit token-sub equality form specified for `get_request_db` at `:96`.

---

## 8. Unproven security properties and technical prerequisites

The following remain unproven at head and must not be claimed by any future transcript without implementation and test authorization:

1. Current-operation freshness / stale-row isolation (V-11). Logical expiry, nonce-bound best-effort cleanup and postmaster-start binding do not prove that a protected platform action used a ledger row established for that action.
2. Explicit token-subject/ledger/session-row equality on the platform path (A-01). HTTP RLS user lookup may fail on mismatch, but that is not an explicit platform authorization/audit binding and does not cover direct/service paths.
3. One server-resolved identity for both platform authorization and `audit_logs.actor_user_id`. Current F15 uses the legacy GUC (`d9c2e4b17f60:555`).
4. Caller-controlled GUC non-authority under forged-GUC differential. The mandatory test is specified but not executed.
5. Rejection-audit provenance where no verified identity exists. No rejection audit exists at head.
6. Compatibility-session policy. `create_platform_request_session`, `get_db_with_rls` and `RLSContext` remain GUC-only helpers; documentation labels are not enforcement.
7. Public-path trusted context. `get_anonymous_request_db` uses `create_request_session` without `begin_public_context` (`deps.py:261-268`; implementation plan `:100`).
8. N-02 readiness gate. No manifest, registry, heartbeat, `application_name` enforcement or cutover enforcement tool exists.
9. Option B details if selected: writer signature, authoritative context source, EXECUTE matrix, treatment of five existing definer audit writers, caller-impact analysis and rollback rehearsal.
10. 72c harness/backend-pinning mechanism. Same-backend reuse cannot be guaranteed by existing pool behavior; no scenario may be run without separate approval.
11. Token `ctx` claim to raw-proof binding. Current source binds raw proof to DB `context_hash`; it does not add a separate platform-path comparison of the signed `ctx` claim to the proof hash. Any future contract that relies on that comparison must state and implement it.

---

## 9. Outstanding owner decisions

Unchanged and still required:

- V-04 Option A vs Option B.
- Snapshot adoption, exact field set, retention alignment and historical display wording.
- System/platform/public/registration/former-user labels and authoritative platform-role lookup.
- Compatibility-session policy for F12–F15, including the fate of `create_platform_request_session`.
- Exact A-01 enforcement form and mismatch mapping.
- Rejection-audit semantics where no verified identity exists.
- Option B writer signature, EXECUTE matrix and treatment of the five existing definer audit writers.
- T-01 cleanup authorization; T-02 receptionist permission; T-03 user-creation/global-email semantics.
- N-02 manifest/registry/heartbeat/`application_name` enforcement; N-04 public-write enforcement Alternative A/B.
- V-11 freshness/invalidation mechanism.
- 72c harness/backend-pinning mechanism or continued blocked status.
- D3 final O12 authorization; D4 suspended-clinic semantics; F-11 worker boundary; F-09 rollback acceptance.
- ANCHOR-1 final wording; ANCHOR-3–7; G2 scope.

No prior owner decision is treated as approved by this document.

---

## 10. Implementation and production authorization boundaries

This document is a read-only independent validation. It does not authorize implementation, application/test changes, migrations, DDL/DML, role/grant/policy/function changes, production access, commit, push or deployment. Prior OD-5, D1, D2, D5, D7 or ANCHOR approvals do not authorize O12 implementation.

No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration, evidence file or earlier O12 document was modified by this review. No evidence hash was changed.

No scenario was executed. No runtime transcript is claimed. No current-head or post-cutover control is declared green.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**

---

## 11. Exact reference index

### 11.1 Documents

- `docs/security/CF_SEC_1_C_O12_STAGE1_V13_A01_CORRECTIONS.md`: document under validation; §§2–10.
- `docs/security/CF_SEC_1_C_O12_STAGE1_V11_V13_FINAL_VALIDATION.md`: prior `NEEDS CORRECTIONS` basis; `:5-7,31-49,52-86,90-137,181-224`.
- `docs/security/CF_SEC_1_C_O12_STAGE1_V11_V13_CORRECTIONS.md`: prior corrections; `:38-48,50-141,163-205,236-284,287-340`.
- `docs/security/CF_SEC_1_C_O12_STAGE1_V05_V10_FINAL_VALIDATION.md`: preserved dispositions; `:36-50,54-165,187-246,250-320`.
- `docs/security/CF_SEC_1_C_O12_STAGE1_V02_V04_FINAL_VALIDATION.md`: preserved audit inventory and writer facts; `:32-74`.
- `docs/security/CF_SEC_1_C_O12_STAGE1_V01_FINAL_VALIDATION.md`: V-01–V-04 origins; `:28-58`.
- `docs/security/CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md`: cutover requirements; `:79-104,128-139`.
- `var/evidence/g2-baseline-2026-11-25/E-01_head.txt:9`: `b5c100000001 (head)`.

### 11.2 Migrations

- `f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py`: ledger `:54-79`; original establishment `:85-177`; trusted getter `:250-274`; legacy cleanup `:323-344`.
- `f0a7c3b91e4b_sr02_phase1_stage4a_definer_contract_remediation.py`: hardened functions list `:60-72`; `search_path` pin and verification `:86-87,112-121`.
- `a20000000001_a2_trusted_context_primitives.py`: current `begin_request_context` `:43-149`; invalidation `:262-288`.
- `a21b00000001_a21b_trusted_platform_admin_helper.py`: trusted `is_platform_admin()` `:26-43`.
- `a23b00000001_a23b_caller_bound_context_cleanup.py`: `end_request_contexts` `:35-99`.
- `a23c00000001_a23c_retire_legacy_session_cleanup.py`: legacy cleanup retirement `:32-60`.
- `d9c2e4b17f60_stage4a_privileged_functions.py`: `assert_platform_admin()` `:349-365`; F15 `:469-583`; grants `:586-590`.
- `d3a7f1c9b205_sr02_phase0_02_platform_credential.py`: EXECUTE verification `:170-213`; grants `:281-310`.
- `a6fc060e752a_add_rls_policies_and_restricted_role.py`: legacy `current_user_id()` `:24-38`.
- `a22g10000001_a22_group1_trusted_user_identity_policy_cutover.py`: `users_read_self` `:49-58`.
- `b5c100000001_b5_trusted_clinic_staff_identity.py`: head revision `:24-27`; `trusted_clinic_user_id()` `:33-56`.

### 11.3 Application source

- `backend/app/core/security.py:42-75` (token issuance), `:78-112` (verification/claim checks).
- `backend/app/api/deps.py:53-79` (token identity), `:82-166` (request context), `:169-258` (platform context), `:261-268` (anonymous gap), `:271-276` (current user), `:323-339` (platform admin dependency and stale docstring).
- `backend/app/db/session.py:86-137` (cleanup tracking/cache), `:157-247` (cleanup), `:274-306` (re-establishment), `:638-660` (compatibility platform session), `:663-688` and `:725-753` (GUC-only helpers).
- `backend/app/services/auth.py:129-152` (login/refresh context), `:340-411` (rotation/invalidation), `:414-433` (revoke/invalidation), `:539-543` (`user_by_id`).
- `backend/app/api/v1/platform.py:54-79` (F15 route and commit boundary).
- `backend/app/services/audit.py:10-30` (central application writer).
