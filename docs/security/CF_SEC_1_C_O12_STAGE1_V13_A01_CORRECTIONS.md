# CF-SEC-1-C — O12 Stage-1 V-13 Evidence and A-01 Architecture Corrections

**Date:** 2026-11-26
**Status:** DESIGN CORRECTION FOR VALIDATION. NOT IMPLEMENTATION AUTHORIZATION.
**Primary input:** `docs/security/CF_SEC_1_C_O12_STAGE1_V11_V13_FINAL_VALIDATION.md`.
**Addresses:** Scenario 72c stale-ledger evidence, scenario 72d identity-binding evidence, scenario 72e separated invalid-context conditions, and A-01 identity-binding architecture prerequisite.
**Boundary:** Strictly read-only design and documentation work. No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration or production systems were modified. No DDL/DML, migration, test execution, scenario execution, production access, commit, push or deployment occurred. All earlier O12 documents and evidence files remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**

---

## 1. Review method and evidence boundary

This correction is based on static inspection only. No scenario was executed and no runtime state is claimed as observed by this document.

Evidence used but **not re-executed**:

- `var/evidence/g2-baseline-2026-11-25/E-01_head.txt:9`: `b5c100000001 (head)`.
- Earlier O12 correction, validation, evidence and implementation-plan documents were read for continuity.

Source and migration evidence inspected:

| Area | Evidence |
|---|---|
| Ledger table and original trusted functions | `f0a7c3b91e46:54-79,85-177,250-274,328-344` |
| `search_path` hardening | `f0a7c3b91e4b:60-72,86-87,112-121` |
| Bounded-expiry trusted primitives | `a20000000001:43-149,151-260,262-315` |
| Trusted platform-admin helper | `a21b00000001:26-43` |
| Nonce-bound cleanup | `a23b00000001:35-99`; legacy cleanup retirement `a23c00000001:32-60` |
| Current trusted clinic helper | `b5c100000001:33-56` |
| Legacy GUC getters | `a6fc060e752a:24-38` |
| F12/F15 definitions and actor expression | `d9c2e4b17f60:349-365,471-581,586-590` |
| Platform EXECUTE boundary | `d3a7f1c9b205:170-213,281-308` |
| Signed access-token claims | `backend/app/core/security.py:42-75` |
| Token verification | `backend/app/api/deps.py:53-79` |
| Proof-bound request/platform sessions | `backend/app/api/deps.py:82-166,169-258` |
| Compatibility session helpers | `backend/app/db/session.py:638-660,663-688,725-753` |
| Context cache, cleanup and re-establishment | `backend/app/db/session.py:86-137,157-228,274-306` |
| Login/refresh proof handling and invalidation | `backend/app/services/auth.py:129-152,350-434` |
| F15 HTTP route | `backend/app/api/v1/platform.py:54-79` |
| Platform admin dependency | `backend/app/api/deps.py:323-339` |
| Application audit writer | `backend/app/services/audit.py:10-30` |

Design evidence in this document is not executed runtime evidence. Any future transcript must identify whether it exercises current head, an application-only compatibility policy, or an approved post-cutover contract.

---

## 2. Correction matrix

| Item | Disposition from `V11_V13_FINAL_VALIDATION` | Correction supplied here | Status after this document |
|---|---|---|---|
| **V-13 / 72c** | `NEEDS CORRECTION`: committed-row, same-backend, unchanged-nonce and no-fresh-proof evidence missing. | Defines a strict evidence procedure and classifies application-reachable transition as blocked because no existing mechanism establishes a trusted-to-compatibility transition. | **BLOCKED DESIGN SCENARIO** pending an approved architecture/harness mechanism. Conditional failure-injection procedure recorded as an acceptance specification only. |
| **V-13 / 72d** | `NEEDS CORRECTION`: four equal values are insufficient; forged-GUC differential was optional. | Defines the four-identity provenance chain, mandatory comparisons, fail-closed mismatches, and mandatory forged-GUC/caller-parameter exclusions. | **CORRECTED IN DESIGN; NOT EXECUTABLE UNTIL A-01/F15 CUTOVER.** |
| **V-13 / 72e** | `NEEDS CORRECTION`: invalid proof and post-establishment invalidity were conflated. | Separates six conditions with expected authorization, audit behavior and authoritative evidence. | **CORRECTED IN DESIGN; NOT EXECUTED.** |
| **A-01** | New open architecture prerequisite: bind token subject, ledger identity, platform-admin identity and audit actor. | Defines required contract, separates verified capabilities from proposed mechanisms, and records dependencies. | **ARCHITECTURE PREREQUISITE DEFINED; REMAINS OPEN.** |
| **V-11** | Confirmed open architecture prerequisite. | No source evidence resolves it. Preserved. | **OPEN; UNCHANGED.** |
| **V-12** | Verified deferred documentation correction. | No source change made. Preserved. | **DEFERRED; UNCHANGED.** |
| **V-05 / V-07 / V-08 / V-09** | Verified in design; V-09 owner selection pending. | Preserved without re-rating. | **PRESERVED.** |
| **V-04** | Option A/B unselected. | No option selected here. | **UNCHANGED.** |
| **Scenarios 70 / 71** | Adequate and preserved. | Not reopened. | **PRESERVED.** |
| **Audit inventory** | 22 direct + 3 wrapper = 25 application operations. | Preserved unchanged. | **PRESERVED.** |

---

## 3. Revised scenario 72c — stale-ledger compatibility session

### 3.1 Blocked classification

**Scenario 72c is a blocked design scenario for current head.** No existing application mechanism transitions an established proof-bound trusted session into a GUC-only compatibility session while preserving a committed ledger row and reusing the same backend. The only compatibility helper, `create_platform_request_session`, sets a legacy GUC, yields a new platform session, rolls back and closes it (`backend/app/db/session.py:638-660`). It does not call `begin_request_context`, does not cache proof artifacts, does not call `end_trusted_context`, and does not read or clear ledger state. A repository search found no route using it for F12–F15; the F15 route uses `get_platform_db` (`backend/app/api/v1/platform.py:54-79`).

There is no `compatibility_mode` flag, no transition function, no request-level freshness marker checked by `trusted_user_id()`, and no supported way to pin the pool to a previously used backend. Therefore the stale-ledger condition is statically possible under cleanup failure/overflow and pool reuse, but an application-reachable transition is **unproven**. It must not be presented as an executable HTTP or service transition.

### 3.2 Conditional evidence procedure for an approved harness

The following is an acceptance specification for a separately authorized harness or future approved architecture. It is not a claim that the harness exists or that the scenario was run.

#### Phase A — establish the earlier trusted context

1. Use a real proof-bound platform path: `get_platform_db` with a signed version-2 token (`sid`, hashed `ctx`) and the `cf_ctx` raw proof cookie (`deps.py:169-239`; `core/security.py:42-75`), or a direct call to `app.begin_request_context(:sid, :raw, :nonce)` in a controlled harness.
2. Generate the nonce in-process; never accept it from HTTP input (`session.py:86-96`).
3. Commit the establishment transaction so the ledger row is visible to a later transaction. Under the normal dependency lifecycle, context is established before the route call and the route commits at `platform.py:78`; cleanup then deletes the row. To test staleness, the harness must deliberately prevent/simulate failure of that cleanup. This is fault injection, not a supported application transition.
4. Record, without logging raw proof values:
   - current `pg_backend_pid()` and `pg_postmaster_start_time()` on the establishing backend;
   - ledger row `(backend_pid, backend_start, nonce, kind, user_id, session_id, created_at, expires_at)` from `app_private.request_context`;
   - `auth_sessions.id` and `auth_sessions.user_id`;
   - stored `context_hash` and the hash of the raw proof (hash only, never raw proof);
   - `app.trusted_user_id()` result;
   - `app.current_user_id()` legacy GUC value;
   - platform-admin row matched for the trusted identity, if any;
   - cleanup outcome, including sanitized failure/overflow diagnostic where applicable.

Authoritative evidence references: `f0a7c3b91e46:54-79,160-174`; `a20000000001:62-137`; `f0a7c3b91e46:254-274`; `session.py:120-137,157-247`.

#### Phase B — enter the compatibility state on the same backend

1. Acquire a new `clinicflow_platform` session from the same engine pool and call `create_platform_request_session(other_user_id)` or an equivalent GUC-only setup (`session.py:638-660`). The setup must use a different legacy GUC identity from the stale ledger identity.
2. Capture the new session's `pg_backend_pid()` and `pg_postmaster_start_time()` and require equality with the Phase A values. If they differ, the scenario is inconclusive and must not be scored; a mechanism to pin or deterministically reuse the backend is a prerequisite.
3. Assert the new session has no cached `TRUSTED_CONTEXT_KEY` proof artifacts. This prevents `after_begin` from re-establishing a fresh row (`session.py:274-306`).
4. Assert no `begin_request_context` call occurred for the later operation. Evidence: unchanged Phase A nonce, no additional unexpired row for the same backend identity, no new proof-derived nonce, no new `set_trusted_user_context` call trace.
5. Assert the Phase A row remains present and unexpired:
   - same `backend_pid`, `backend_start`, `nonce`, `kind='user'`, `user_id`, `session_id`;
   - `expires_at > now()`;
   - `app.trusted_user_id()` returns the Phase A identity;
   - `app.current_user_id()` returns the different GUC identity.

Authoritative evidence references: `session.py:120-137,274-306,638-660`; `a23b00000001:74-83`; `f0a7c3b91e46:261-266`.

#### Phase C — attempted platform operation

1. Attempt `app.assert_platform_admin()` and then `app.platform_set_clinic_status(:clinic_id, 'suspended', :reason)` from the compatibility session.
2. Record SQLSTATE/message, HTTP mapping if a route is used, and row counts for `clinics`, `notifications` and `audit_logs`.
3. Under **current head**, static analysis says the stale trusted identity can satisfy `app.is_platform_admin()` because `a21b00000001:29-41` uses `app.trusted_user_id()` with no freshness check. The legacy audit actor can be the different GUC identity (`d9c2e4b17f60:555`). A success here is a defect demonstration, not a pass.
4. Under the **approved target contract**, the operation must fail closed before any write because the trusted identity was not established for the current operation. There must be no clinic update, no notification, no audit row, and no trusted actor snapshot. If a rejection audit is adopted, it must use only an independently verified identity or carry no actor identity.

#### Phase D — evidence that the earlier context did not authorize the later operation

The transcript must contain all of the following:

- Phase A and Phase B ledger snapshots with identical backend identity and unchanged nonce.
- Current backend identity captured in Phase B matching the Phase A row.
- Explicit absence of a fresh `begin_request_context` and absent cached proof artifacts for Phase B.
- `app.trusted_user_id()` value shown to equal the Phase A ledger row, not the Phase B GUC.
- `app.current_user_id()` value shown to be different and non-authoritative.
- Platform-admin lookup evidence for the Phase A identity.
- Definer/source evidence for the contract under test, including whether the actor expression is legacy or post-cutover.
- Outcome evidence: SQLSTATE/HTTP response, unchanged row counts, and absence or provenance of any audit row.

### 3.3 Explicit blocked conditions

- No supported application transition establishes the Phase B state.
- Same-backend reuse cannot be guaranteed by existing pool behavior without harness control.
- No existing database flag distinguishes compatibility mode from proof-bound mode.
- No existing getter or helper proves current-operation freshness.
- No rejection audit contract exists at current head.

Therefore 72c must remain labelled **BLOCKED — DESIGN ACCEPTANCE SPECIFICATION ONLY** until an owner-approved architecture or harness mechanism is defined and separately authorized.

---

## 4. Revised scenario 72d — four-identity binding

### 4.1 Identity provenance chain

| # | Identity | Origin | Validating component | Trusted provenance |
|---:|---|---|---|---|
| 1 | Authentication token subject | `sub` claim in signed access token issued by `create_access_token` (`core/security.py:42-75`) | `decode_access_token` via `get_token_identity` (`deps.py:53-79`) | Signature verification; version-2 token requires `sid` and hashed `ctx`; raw proof is not in JWT. |
| 2 | Trusted request-context ledger identity | `auth_sessions.user_id` selected by validated `sid` and inserted into `app_private.request_context` by `begin_request_context` (`a20000000001:74-137`) | PostgreSQL definer function `app.begin_request_context` (`a20000000001:43-149`) | Raw `cf_ctx` proof is hashed as `sha256('ctx:' || proof)` and compared to `auth_session_context.context_hash` (`a20000000001:106-113`); session active/expiry/revocation and user active are checked. |
| 3 | Platform-admin authorization identity | `public.platform_admins.user_id` matched to `app.trusted_user_id()` (`a21b00000001:29-41`) | `app.is_platform_admin()` / `app.assert_platform_admin()` (`d9c2e4b17f60:349-365`) | Authorization consults the ledger-backed trusted getter, not the legacy GUC, after `a21b00000001`. |
| 4 | Audit actor identity | Current head: `app.current_user_id()` at `d9c2e4b17f60:555`. Post-cutover target: the same server-resolved trusted identity that passed platform authorization. | Post-cutover F15 definer contract; exact enforcement point remains a separate design/implementation decision. | Must be derived from identity #2 after it is shown equivalent to #1 and #3. It must not be independently supplied. |

### 4.2 Required comparisons and proof bindings

A test showing four equal UUIDs is insufficient. The transcript must establish the following chain:

1. **Signed-token binding:** token `sub`, `sid` and `ctx` hash are covered by the JWT signature (`core/security.py:64-75`; `deps.py:67-79`).
2. **Proof/session binding:** the raw proof from `cf_ctx` is bound to `auth_session_context.context_hash` for the token's `sid` by `begin_request_context` (`a20000000001:93-113`). The raw proof must never appear in logs or evidence.
3. **Ledger binding:** the ledger `user_id` comes from the validated session row, with backend PID/start, nonce, kind and expiry recorded (`a20000000001:115-137`; `f0a7c3b91e46:54-79`).
4. **A-01 equality binding:** the approved platform path must require equivalence of token `sub`, ledger identity and `auth_sessions.user_id`, and fail closed if any is missing, expired, stale or mismatched. Current source does not show an explicit platform-path equality assertion; the implementation plan requires one for `get_request_db` (`CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:96`), not for `get_platform_db`.
5. **Authorization binding:** the platform-admin row used by `app.is_platform_admin()` must be keyed by the same resolved trusted identity. The post-cutover F15 contract must authorize that exact identity, not a separately read value that merely happens to match.
6. **Audit binding:** `audit_logs.actor_user_id` must be assigned from the same resolved identity that passed authorization. Current `d9c2e4b17f60:555` does not satisfy this.

### 4.3 Mandatory evidence steps

1. Use the proof-bound HTTP path with a valid platform-admin token and `cf_ctx` proof (`deps.py:169-239`; `platform.py:54-79`).
2. Capture in the same request/transaction:
   - decoded token `sub`, `sid`, `ctx` hash;
   - ledger row identity, `session_id`, nonce, backend PID/start, expiry;
   - `app.trusted_user_id()` result;
   - `platform_admins` row matched for authorization;
   - audit row `actor_user_id`, action, `meta`, `clinic_id`.
3. Assert one server-resolved identity is used for both authorization and audit actor. Source evidence must show no post-cutover `app.current_user_id()` actor expression.
4. **Mandatory forged-GUC differential:** repeat with `app.current_user_id` set to a different value (preferably another real platform-admin id, otherwise an arbitrary UUID). The operation must still authorize and audit the same proof-bound identity. If actor changes or authorization follows the GUC, A-01 fails.
5. **Mandatory caller-parameter exclusion:** F15 has no actor parameter (`d9c2e4b17f60:471-475`) and the HTTP payload supplies only `status` and `reason` (`platform.py:57,70`). Evidence must show no request body, header, path parameter or ORM field can supply the audit actor for this route.
6. **Mandatory mismatch cases:** repeat with token-subject/ledger mismatch, ledger/platform-admin mismatch, and expired/stale ledger. Each must fail closed with no state change and no audit row.
7. If snapshots are adopted, assert `actor_snapshot` is server-derived from the verified identity and never from GUC, request body or `actor_user_id`; if snapshots are not adopted, assert no snapshot key appears. Snapshot adoption remains an owner decision.

### 4.4 Fail-closed outcomes

Any missing or inconsistent identity must stop the operation before `UPDATE clinics`, notification insert and audit insert:

- invalid/missing proof or session → `AUTH_CONTEXT_REQUIRED` before route entry (`deps.py:212-231`);
- no/expired/stale trusted identity → no admin authorization, `42501`/403 (`d9c2e4b17f60:349-365`; `deps.py:333-338`);
- token/ledger mismatch → explicit A-01 rejection; exact mapping is an implementation decision;
- platform-admin mismatch → no writes, no audit row;
- forged GUC or caller-supplied actor → ignored as authority; no actor substitution.

This scenario remains a design acceptance specification until the A-01/F15 cutover exists. It is not executable as a trusted-actor proof at current head because current audit actor is still the legacy GUC.

---

## 5. Revised scenario 72e — expired or invalid context

### 5.1 Separated conditions

| Condition | Layer / setup | Expected authorization result | Expected audit behavior | Authoritative evidence |
|---|---|---|---|---|
| **Expired ledger row** | Service/direct; row exists but `expires_at <= now()`. Getter predicate `expires_at > now()` fails (`f0a7c3b91e46:261-266`). | `trusted_user_id()` NULL; `is_platform_admin()` false; `assert_platform_admin()` raises `42501`; no F15 writes. | No audit row. No trusted actor snapshot. Any future rejection audit must use independently verified identity or no actor. | Ledger snapshot with `expires_at`, current time, backend PID/start; `trusted_user_id()` NULL; GUC value shown non-authoritative; SQLSTATE/HTTP mapping; unchanged row counts. |
| **Missing ledger row** | Service/direct; no unexpired `kind='user'` row matching current backend PID/start. | Same fail-closed result as expired row. | No audit row; no snapshot. | Backend PID/start captured; ledger query shows no matching row; `trusted_user_id()` NULL; no state change. |
| **Invalid or mismatched proof** | HTTP establishment-time failure; raw `cf_ctx` proof absent, malformed or hash mismatch in `begin_request_context` (`a20000000001:62-113`). Start from a clean backend or explicitly account for V-11 stale-row fault injection. | `get_platform_db` maps DBAPIError to `AUTH_CONTEXT_REQUIRED` before F15 (`deps.py:224-231`). | No audit row; no snapshot. | HTTP status/body; stored `context_hash` vs computed hash (hash only, no raw proof); proof-presence check; no new ledger row; unchanged business row counts; sanitized logs. |
| **Backend PID/start mismatch** | Direct harness; ledger row has different `backend_pid` or `backend_start` from current session. | Getter predicate fails (`f0a7c3b91e46:263-264`); `trusted_user_id()` NULL; authorization fails. | No audit row; no snapshot. | Ledger row values; current `pg_backend_pid()` and `pg_postmaster_start_time()`; getter result; SQLSTATE/HTTP; unchanged row counts. |
| **Token subject and ledger identity mismatch** | A-01 condition. Signed token `sub` differs from ledger `user_id` / `auth_sessions.user_id`. Current platform path does not show an explicit equality assertion; treat as unproven at head. | Target contract: fail closed before any write. Current head: static analysis does not prove fail-closed behavior. | Target: no audit row; no snapshot. Current head must be recorded as an unproven condition, not a pass. | Decoded token claims; ledger row; `auth_sessions.user_id`; A-01 source assertion or its absence; HTTP/SQLSTATE outcome; row counts. |
| **Platform-admin authorization mismatch** | Trusted identity is valid but has no `platform_admins` row, or GUC names a platform admin while trusted identity does not. | `app.is_platform_admin()` false; `assert_platform_admin()` raises `42501` (`a21b00000001:36-40`; `d9c2e4b17f60:359-361`). | No audit row; no snapshot; GUC value shown non-authoritative. | Trusted id; platform_admins lookup; GUC value; SQLSTATE/message; unchanged `clinics`/`notifications`/`audit_logs` counts. |

### 5.2 outcome distinctions

- **No platform action occurs:** either dependency fails before route entry (`deps.py:212-231`) or F15 returns/raises before `UPDATE clinics` (`d9c2e4b17f60:499-501`). Evidence must show unchanged clinic state, no notification insert and no audit insert.
- **No trusted actor snapshot is produced:** no `actor_snapshot` key appears in any audit row; no placeholder identity is synthesized from token `sub`, GUC or `actor_user_id`. Snapshot adoption and field set remain owner decisions.
- **Rejection audit:** current F15 writes no rejection audit. If a future rejection audit is adopted, it must be separately authorized and must use only an independently verified identity; where no identity can be verified, it must contain no actor identity.

### 5.3 Invalidity boundaries

`trusted_user_id()` checks only backend PID/start, `kind='user'` and expiry (`f0a7c3b91e46:261-266`). It does not revalidate the context hash after a row has been inserted. Therefore:

- proof mismatch is an establishment-time failure (`a20000000001:106-113`);
- post-establishment proof/session changes require explicit invalidation or freshness enforcement (V-11/A-01);
- a stale row with an otherwise valid backend binding is not made safe by logical expiry alone.

This separation corrects the overbroad “context hash no longer valid” wording in the prior scenario.

---

## 6. A-01 — identity-binding architecture prerequisite

### 6.1 Required contract

A-01 requires one authoritative identity provenance chain for protected platform operations:

1. **Issued identity:** a signed access token carries `sub`, `sid` and hashed `ctx` (`core/security.py:42-75`).
2. **Verified token identity:** `get_token_identity` verifies the token and extracts `sub` only from verified claims (`deps.py:53-79`).
3. **Proof-bound ledger identity:** `begin_request_context` validates `sid`, raw proof hash, session state and user state, then inserts the validated `auth_sessions.user_id` into the ledger (`a20000000001:43-149`).
4. **Fresh operation binding:** the protected operation must use a ledger row established for that operation, or an explicitly justified equivalent approved by the owner. V-11 remains open because no such binding exists at current head.
5. **Platform authorization identity:** `app.is_platform_admin()` / `app.assert_platform_admin()` must authorize the same resolved trusted identity (`a21b00000001:29-41`; `d9c2e4b17f60:349-365`).
6. **Audit actor identity:** the audit row must record the same resolved identity that passed authorization. No separate GUC, token-subject-only value, request field, header, `actor_user_id` parameter or returned `admin` object may select it.
7. **Fail closed:** missing, expired, stale, backend-mismatched, proof-mismatched, token/ledger-mismatched or admin-mismatched identity stops the operation before any write.
8. **No caller-selected platform identity:** the caller cannot choose the platform identity via GUC, request body, header or compatibility session.
9. **No legacy compatibility authority:** `app.current_user_id()`, `create_platform_request_session`, `get_db_with_rls` and `RLSContext` are non-authoritative for platform authorization and audit attribution.
10. **Audit attribution follows authorization:** if an operation succeeds, its audit actor is the identity that actually passed the platform-admin check.

The exact enforcement point—application dependency, F15 definer body, or an approved definer helper—is not specified by this document. It is a separate implementation decision requiring authorization.

### 6.2 Existing verified capabilities

| Capability | Evidence | Status |
|---|---|---|
| Signed version-2 access tokens carry `sub`, `sid`, hashed `ctx`; raw proof excluded | `core/security.py:42-75` | Verified in source |
| Token signature verification and `sub` extraction | `deps.py:53-79` | Verified in source |
| `begin_request_context` proof/session validation and ledger insert | `a20000000001:43-149` | Verified in migration |
| Backend- and expiry-bound trusted getter | `f0a7c3b91e46:254-274`; `f0a7c3b91e4b:60-72,86-87` | Verified in migration |
| Platform admin check uses trusted getter, no GUC fallback | `a21b00000001:26-43` | Verified in migration |
| `assert_platform_admin()` fails with `42501` | `d9c2e4b17f60:349-365` | Verified in migration |
| Platform credential has F12–F15 EXECUTE; app role does not | `d3a7f1c9b205:170-213,281-308` | Verified in migration |
| Proof-bound `get_platform_db` setup and cleanup | `deps.py:169-258` | Verified in source |
| Nonce-bound cleanup | `session.py:86-117,157-228`; `a23b00000001:35-99` | Verified in source/migration |
| Current F15 audit actor is legacy GUC | `d9c2e4b17f60:555`; `a6fc060e752a:24-30` | Verified defect, not compliant with A-01 |

### 6.3 Proposed mechanisms — not implemented or approved

The following are required by the A-01 contract but are **not** present at head:

- explicit platform-path assertion that token `sub`, ledger identity and session row identity agree;
- current-operation freshness proof bound to the platform action (V-11);
- one server-resolved identity used for both platform-admin authorization and audit actor;
- replacement of the `d9c2e4b17f60:555` legacy GUC actor expression;
- mandatory forged-GUC differential evidence;
- fail-closed token/ledger and ledger/admin mismatch handling;
- defined rejection-audit semantics where no verified identity exists;
- compatibility-session policy that removes, renames or hard-blocks `create_platform_request_session` for F12–F15;
- source correction of the stale `get_platform_admin` docstring (V-12).

No migration, function definition, grant or application change is made by this document.

### 6.4 Dependencies

- **V-11:** current-operation freshness / stale-row isolation is unresolved. A-01 cannot be completed without it.
- **V-06 / F15 cutover:** legacy GUC actor must be replaced and bound to the authorized identity.
- **V-12:** stale docstring must be corrected as a future source change.
- **V-04 / Option B:** database-enforced audit-writer choice remains unselected; Option B details remain open.
- **B-02 / snapshots:** adoption, field set, retention and display wording remain owner decisions.
- **Compatibility policy:** owner must decide what happens to `create_platform_request_session` and other GUC-only helpers.
- **N-02:** no manifest, registry, heartbeat, `application_name` enforcement or cutover enforcement tool exists.
- **Test authorization:** no scenario may be executed or claimed green without separate implementation/test authorization.

---

## 7. Cross-document consistency

- V-11 remains an open architecture prerequisite. No source evidence in this review resolves it.
- V-12 remains a deferred documentation correction; the source docstring was not changed.
- Scenario 68b remains as assessed in `V11_V13_FINAL_VALIDATION:132`; it is not reopened.
- Scenarios 72a and 72b remain as assessed at `V11_V13_FINAL_VALIDATION:133-134`; they are not re-rated.
- Scenarios 70 and 71 remain accepted and preserved from the earlier validation chain; they are not reopened.
- V-05, V-07, V-08 and V-09 dispositions are preserved without re-rating.
- V-04 Option A/B remains unselected. Option B is an engineering recommendation only.
- The 22 direct `write_audit` calls + 3 `_write_audit` wrapper invocations = 25 application audit operations inventory remains unchanged (`V11_V13_FINAL_VALIDATION:153-164`).
- The earlier “27 call sites” figure remains rejected.
- No prior finding is declared closed by this document.
- No design statement here is implemented or runtime-verified.

---

## 8. Owner decisions and implementation prerequisites

### 8.1 Owner decisions still required

- V-04 Option A vs Option B.
- Snapshot adoption, exact field set, retention alignment, historical display wording.
- System/platform/public/registration/former-user labels and authoritative platform-role lookup.
- Compatibility-session policy for F12–F15, including the fate of `create_platform_request_session`.
- Exact A-01 enforcement form and mismatch mapping.
- Rejection-audit semantics where no verified identity exists.
- Option B writer signature, EXECUTE matrix and treatment of the five existing definer audit writers if selected.
- T-01 cleanup authorization; T-02 receptionist permission; T-03 user-creation/global-email semantics.
- N-02 manifest/registry/heartbeat/`application_name` enforcement; N-04 public-write enforcement Alternative A/B.
- D3 final O12 authorization; D4 suspended-clinic semantics; F-11 worker boundary; F-09 rollback acceptance.
- ANCHOR-1 final wording; ANCHOR-3–7; G2 scope.

### 8.2 Technical prerequisites before execution

1. Approve the V-11 freshness/invalidation mechanism.
2. Approve the A-01 identity-binding enforcement form.
3. Implement the F15 actor cutover under separate authorization.
4. Correct the V-12 `get_platform_admin` docstring under separate authorization.
5. Define and approve the 72c harness/backend-pinning mechanism or keep 72c blocked.
6. Define phase-labeled evidence templates for current head, application-only policy and post-cutover policy.
7. Ensure test transcripts never log raw proofs, nonces or token values.
8. Complete Option B details if Option B is selected.
9. Address public-path `begin_public_context` gap (`CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:100`; `deps.py:261-268`).
10. Obtain separate implementation/test authorization for any scenario execution.

---

## 9. Design evidence versus executed runtime evidence

| Classification | Meaning | This document |
|---|---|---|
| **Design evidence** | Static source/migration facts that define intended or current behavior. | All references in this document are design/static evidence. |
| **Blocked design scenario** | Acceptance condition cannot be established with existing mechanisms. | Scenario 72c. |
| **Unproven condition** | Current source does not demonstrate the required control. | V-11 freshness; A-01 platform-path equality; post-establishment invalidation. |
| **Executed runtime evidence** | Transcript from an approved environment under separate authorization. | None exists for this document. No scenario was run. |

No scenario in this document may be recorded as passing, failing green, or runtime-verified until executed under a separately approved test authorization using the approved role-separated PostgreSQL environment.

---

## 10. Implementation and production authorization boundary

This document is a read-only design correction. It does not authorize implementation, application/test changes, migrations, DDL/DML, role/grant/policy/function changes, production access, commit, push or deployment. Prior OD-5, D1, D2, D5, D7 or ANCHOR approvals do not authorize O12 implementation.

No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration, evidence file or earlier O12 document was modified. No evidence hash was changed.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
