# CF-SEC-1-C — O12 Stage-1 V-11 / V-12 / V-13 Design Corrections

**Date:** 2026-11-26
**Status:** DESIGN CORRECTION FOR VALIDATION. NOT IMPLEMENTATION AUTHORIZATION.
**Addresses:** V-11, V-12 and V-13 from `docs/security/CF_SEC_1_C_O12_STAGE1_V05_V10_FINAL_VALIDATION.md`; also completes the V-06 platform-actor attribution contract that the same validation marked partially resolved.
**Boundary:** Strictly read-only design and documentation work. No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration or production systems were modified. No DDL/DML, migration, test, scenario execution, commit, push or deployment occurred. All earlier O12 documents and evidence files remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**

---

## 1. Review method and evidence boundary

This correction was produced by static inspection only:

- Current Alembic head evidence previously collected under OD-5: `var/evidence/g2-baseline-2026-11-25/E-01_head.txt` reports `b5c100000001 (head)`. The evidence file was **not re-executed** for this document.
- Migration graph and function definitions were inspected in `backend/alembic/versions/`.
- Application request/session lifecycle, platform authorization path and audit-writing paths were inspected in `backend/app/`.
- Earlier O12 correction/validation documents were read for disposition continuity.
- No scenario was executed and no runtime state is claimed as observed by this document.

Current head and migration ancestry relevant to this correction:

| Migration | Relevant fact |
|---|---|
| `f0a7c3b91e46` | Creates `app_private.request_context` ledger and original proof-bound `begin_request_context`, trusted getters and `end_request_context` (`f0a7c3b91e46:54-79,85-177,250-274,328-344`). |
| `f0a7c3b91e4b` | Pins `search_path = pg_catalog, public` on trusted/context functions including `app.trusted_user_id()` (`f0a7c3b91e4b:60-72,86-87,112-120`). |
| `a20000000001` | Current bounded-expiry `app.begin_request_context`, `app.begin_clinic_context`, invalidation by refresh-token hash and staff-clinic getter (`a20000000001:43-149,151-260,262-315`). |
| `a21b00000001` | Switches `app.is_platform_admin()` from legacy GUC identity to `app.trusted_user_id()` with no fallback (`a21b00000001:26-43`). |
| `a23p00000001` | Adds session-wide `app.end_session_contexts(uuid)` (`a23p00000001:29-48`). |
| `a23b00000001` | Adds nonce-bound `app.end_request_contexts(uuid,text[],integer[])` (`a23b00000001:35-99`). |
| `a23c00000001` | Revokes and drops legacy `app.end_session_contexts(uuid)` (`a23c00000001:32-60`). |
| `a22g10000001` | Cuts four auth-scoped RLS policies over to `app.trusted_user_id()` (`a22g10000001:36-94`). |
| `b5c100000001` | Current head; adds `app.trusted_clinic_user_id()` and clinic-bound admin helper (`b5c100000001:24-25,33-94`). |

---

## 2. V-11 / V-12 / V-13 correction matrix

| ID | Severity | Finding from `V05_V10_FINAL_VALIDATION` | Current static result | Correction supplied here | Status after this document |
|---|---|---|---|---|---|
| **V-11** | **Medium** | GUC-only compatibility sessions do not clear ledger context; a surviving unexpired ledger row could authorize a platform action without a new proof. | Confirmed as an architecture gap. `create_platform_request_session` sets only the legacy GUC (`backend/app/db/session.py:638-660`). `trusted_user_id()` is backend-bound and expiring but is **not nonce-bound to the current request** (`f0a7c3b91e46:254-274`). Cleanup is nonce-bound and normally autocommitted, but failure/overflow explicitly falls back to bounded TTL (`session.py:86-117,157-228`). | Defines a fail-closed target contract, records that no reliable compatibility transition signal exists today, and replaces scenario 72 with a direct stale-ledger variant. | **DESIGN CORRECTION SUPPLIED; ARCHITECTURE PREREQUISITE REMAINS OPEN.** Not implemented and not runtime-verified. |
| **V-12** | **Low** | Stale `get_platform_admin` docstring describes legacy GUC identity after `a21b00000001` changed the implementation. | Confirmed. `backend/app/api/deps.py:326-331` says identity derives from `app.current_user_id`; the executed call at `:334` is `app.assert_platform_admin()`, which reaches `app.trusted_user_id()` through `a21b00000001:29-41`. | Records the defect as documentation-only and specifies the intended source. Actual source correction is deferred to separately authorized implementation. | **DOCUMENTATION DEFECT RECORDED; SOURCE FIX DEFERRED.** No source file changed. |
| **V-13** | **Low** | Scenario 72 step 1 is not reachable as written through the current HTTP route. | Confirmed. HTTP proof failure is reachable (`deps.py:212-231`), but GUC-only/session-transition behavior is not reachable through the current HTTP route; only a direct/service harness using `create_platform_request_session` or equivalent can exercise it. | Replaces scenario 72 with 72a–72e and labels each as HTTP-level, service-level or direct database-level. | **SCENARIO CORRECTION SUPPLIED; NOT EXECUTED.** |

No prior finding severity is re-rated by this document.

---

## 3. Trusted request-context lifecycle analysis

### 3.1 Ledger creation, binding and expiry

The trusted ledger is `app_private.request_context`, created at `f0a7c3b91e46:54-79`. Its primary key is `(backend_pid, backend_start, nonce)` (`:65`), where the inserted `backend_start` value is `pg_catalog.pg_postmaster_start_time()` (`:124-125`), i.e. the server/postmaster start time, not a per-backend connection start timestamp.

`app.begin_request_context(uuid,text,text)` at current head (`a20000000001:43-149`):

1. requires non-null session id, raw proof and nonce (`:62-72`);
2. validates proof and nonce format (`:66-72`);
3. validates session existence, non-revocation and non-expiry (`:74-83`);
4. validates active user (`:85-91`);
5. validates context row existence and non-expiry (`:93-104`);
6. recomputes the domain-separated SHA-256 proof hash and compares it with the stored hash (`:106-113`);
7. deletes prior ledger rows for the same backend identity before inserting the new row (`:115-117`);
8. inserts `kind='user'` with `user_id`, `session_id`, `backend_pid`, postmaster start and a bounded expiry of `LEAST(session.expires_at, context.expires_at, now() + 5 minutes)` (`:119-137`).

`app.trusted_user_id()` at `f0a7c3b91e46:254-274` (search path later pinned by `f0a7c3b91e4b:60-72,86-87`) returns ledger `user_id` only when:

- `backend_pid = pg_backend_pid()`;
- `backend_start = pg_postmaster_start_time()`;
- `kind = 'user'`;
- `expires_at > now()`.

It does **not** check that the current request generated the ledger nonce. This is the core of V-11.

### 3.2 Current proof-bound HTTP lifecycle

| Path | Establishment | Caching and re-establishment | Teardown |
|---|---|---|---|
| Login/refresh | `app.services.auth.establish_response_context` calls `begin_request_context`, caches proof, asserts `trusted_user_id()` is non-NULL, then sets the legacy GUC (`backend/app/services/auth.py:129-151`). | `set_trusted_user_context` stores session id, raw proof and nonce in memory only (`session.py:120-137`). `RLSSession.after_begin` revalidates on new backends by calling `begin_request_context` with a fresh nonce (`session.py:274-306`). | Owned by `get_db` / `create_request_session`, which roll back then call `end_trusted_context` (`session.py:590-635`). |
| `get_request_db` | Requires JWT `sid` and `cf_ctx` cookie, then calls `begin_request_context` (`backend/app/api/deps.py:82-145`). | Caches proof and nonce; sets user GUC only after success (`:134-137`). | Rollback then `end_trusted_context` then close (`:156-166`). |
| `get_platform_db` | Requires JWT `sid` and `cf_ctx` cookie, opens dedicated platform session and calls `begin_request_context` (`deps.py:169-231`). | Caches proof and nonce (`:217-223`); sets user GUC only after success (`:233-237`). | Rollback then `end_trusted_context` then close (`:250-258`). |
| `get_platform_admin` | Executes `app.assert_platform_admin()` on the platform session (`deps.py:323-339`). | No separate identity source; `assert_platform_admin()` uses `is_platform_admin()` (`d9c2e4b17f60:349-365`), which uses `trusted_user_id()` after `a21b00000001:29-41`. | Dependency lifetime follows `get_platform_db`. |

Access tokens carry `sid` and hashed `ctx`; the raw proof is never in the JWT (`backend/app/core/security.py:42-75`). `get_token_identity` takes `sub` only from the verified token (`deps.py:53-79`).

### 3.3 Clinic-context transition

`app.begin_clinic_context(uuid,text)` at `a20000000001:151-260`:

- requires an existing unexpired `kind='user'` ledger row matching backend pid, postmaster start and the supplied nonce (`:177-186`);
- revalidates session, user, context expiry, active membership and active clinic (`:188-226`);
- deletes all prior ledger rows for the backend (`:228-230`);
- inserts a `kind='clinic'` row with the same user/session plus clinic id (`:232-250`).

Therefore `trusted_user_id()` returns NULL once a clinic context exists; `app.trusted_clinic_user_id()` is the head getter for `kind='clinic'` (`b5c100000001:33-56`). The platform path must not call `begin_clinic_context`; current `get_platform_db` does not.

The application's clinic binding calls `begin_clinic_context` only after membership/profile checks (`backend/app/services/tenancy.py:197-207`).

### 3.4 Cleanup, transaction boundaries and TTL fallback

`end_trusted_context` (`session.py:157-228`):

- tracks exact `(backend_pid, nonce)` pairs established by the session (`:86-117`) and caches them in memory (`:120-137`);
- removes cached proof artifacts **before** cleanup so the cleanup statement cannot trigger `after_begin` re-establishment (`:181-188`);
- rolls back the request transaction first in the dependency teardown, then executes cleanup on an independent autocommit connection so cleanup persists without committing business writes (`deps.py:156-166,250-258`; `session.py:206-218`);
- calls `app.end_request_contexts(session_id, nonces, pids)` (`session.py:209`), whose definer body deletes only rows matching session id, nonce and optional backend PID (`a23b00000001:74-83`);
- retains retryable identifiers on failure and explicitly documents bounded TTL fallback (`session.py:166-172,229-247`);
- warns and leaves additional rows to TTL when the 64-key cap is exceeded (`session.py:98-116,223-227`).

`a23c00000001:32-60` retired the older session-wide cleanup function. That older function could delete another concurrent request's ledger row for the same session id (`a23p00000001:32-40`; rationale in `a23b00000001:7-15`).

B-01 remains accepted: expiry is **logical** through getter predicates; there is no physical sweeper. Expired rows persist until a later `begin_*` call deletes rows for that backend or explicit cleanup deletes them. This document does not change that decision.

### 3.5 How compatibility sessions are identified

A GUC-only compatibility session is identifiable only by negative characteristics, not by an explicit mode flag:

| Compatibility marker | Source |
|---|---|
| Sets `app.current_user_id` with `set_user_context` but does not call `app.begin_request_context`. | `backend/app/db/session.py:638-660` (`create_platform_request_session`); `:663-688` (`get_db_with_rls`); `:725-753` (`RLSContext`). |
| Does not cache `TRUSTED_CONTEXT_KEY` proof artifacts. | Compare `set_trusted_user_context` at `session.py:120-137` with the compatibility helpers above. |
| Does not call `end_trusted_context`. | `create_platform_request_session` teardown at `session.py:656-660` rolls back and closes only. |
| No current route uses `create_platform_request_session` for F12–F15. | Application-wide search found only the definition at `session.py:638`; platform route uses `get_platform_db` (`backend/app/api/v1/platform.py:54-79`). |

There is **no** authoritative `compatibility_mode` signal in the database ledger, no transition function, and no request-level “fresh proof” marker that `trusted_user_id()` checks. The implementation plan already labels `create_platform_request_session` as non-authoritative compatibility (`CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:101`), but that is a design statement, not an enforced control.

### 3.6 Transition, invalidation and survival findings

| Question | Static answer |
|---|---|
| Does entering GUC-only compatibility mode invalidate an existing ledger row? | **No mechanism found.** `create_platform_request_session` does not delete, replace or revalidate ledger state (`session.py:638-660`). |
| Does it reject a session with an existing ledger row? | **No.** No compatibility-mode check exists. |
| Does it revalidate the row against a fresh proof? | **No.** No `begin_request_context` call on that path. |
| Can an unexpired ledger row survive transition into compatibility mode? | **Yes, under a cleanup-failure/overflow/TTL-fallback condition.** Cleanup is best-effort; failure or key overflow leaves the row until expiry (`session.py:98-116,166-172,229-247`). Removing cached proof also prevents `after_begin` from replacing the row on a new backend. |
| Can `trusted_user_id()` authorize a platform action using such a row? | **Current head: yes, if the row is still unexpired and backend-bound.** `app.is_platform_admin()` queries `platform_admins` using `trusted_user_id()` (`a21b00000001:29-41`); `platform_set_clinic_status` authorizes with `app.is_platform_admin()` (`d9c2e4b17f60:499`). |
| Does the current HTTP F15 route reach that condition? | **No reachable HTTP transition found.** The route uses `get_platform_db` with proof validation before function execution (`deps.py:169-239`; `platform.py:54-79`). The stale-ledger case requires a direct/service harness or an otherwise unmodelled caller. |
| Does connection reuse matter? | **Yes.** `after_begin` re-establishes only when cached proof exists (`session.py:274-306`). After `end_trusted_context` clears cache, a reused backend is not revalidated; it may still hold an unexpired row until cleanup/expiry. |
| Do transaction boundaries matter? | **Yes.** The establishment insert is transaction-bound; dependency teardown rolls back before independent cleanup (`deps.py:156-166,250-258`). A re-established row in a later transaction can be committed while cleanup executes separately. Cleanup is designed to survive later rollback without committing business writes (`session.py:211-218`). |
| Does PID reuse matter? | **Partially mitigated, not eliminated.** Getters require pid plus postmaster start (`f0a7c3b91e46:261-266`), so restart-based PID reuse is blocked. Within one postmaster lifetime, a reused PID with a still-unexpired row is not ruled out by the getter predicate. `app.end_request_contexts` deliberately does not use `backend_start` as its isolation boundary (`a23b00000001:74-83`). Nonce randomness is the practical separator, not an explicit current-request binding at read time. |
| Are expired rows physically removed? | **No sweeper exists.** This is B-01 logical expiry only. |

### 3.7 Required fail-closed design contract

The following is a **required target contract**, not current behavior and not implemented by this document.

1. **Proof-bound entry is mandatory for platform state changes.** F12–F15 must be reached only through a path that establishes a fresh trusted context from validated session proof (`get_platform_db` or an explicitly approved equivalent). `create_platform_request_session`, `get_db_with_rls`, `RLSContext` and direct `SessionLocal()` callers must not be treated as authoritative for platform authorization or audit attribution.

2. **Freshness must be bound to the current operation.** A platform action must not be authorized merely because some unexpired `kind='user'` row exists on the backend. The approved cutover must add an assertion that the trusted identity used for the action was established by the current request/proof, or must guarantee that all non-proof-bound entry paths clear/replace ledger state before any platform function call. This is an unresolved architecture prerequisite: **no such freshness signal or invalidation mechanism exists at head `b5c100000001`**, and none is invented here.

3. **Authorization and actor attribution must use one verified identity.** The function must resolve the trusted identity once, require it to be non-NULL and valid, verify platform-admin status for that same identity, and use it for `audit_logs.actor_user_id`. No GUC fallback is permitted.

4. **Fail before writes.** If trusted identity is absent, expired, invalid, inconsistent with the authorized platform actor, or not freshly bound under the approved contract, the function must fail closed before `UPDATE clinics`, notification insert, or audit insert.

5. **GUC values are non-authoritative.** `app.current_user_id()` and `app.current_clinic_id()` may remain only as temporary compatibility dual-writes. They must not be used to authorize F15, select the audit actor, or establish platform role.

6. **Cleanup remains defense in depth, not the sole control.** Nonce-bound cleanup must remain, but a stale unexpired row must not be sufficient for authority even when cleanup fails or overflows.

7. **Evidence must label the phase.** Every future transcript must state whether it exercises current head behavior, an application-only compatibility policy, or the approved post-cutover trusted-identity contract.

---

## 4. V-06 — post-cutover platform audit actor provenance

### 4.1 Existing pre-cutover behavior

`app.platform_set_clinic_status(uuid,text,text)` at head `b5c100000001`:

- authorizes with `app.is_platform_admin()` at `d9c2e4b17f60:499`;
- `app.is_platform_admin()` uses `app.trusted_user_id()` after `a21b00000001:29-41`;
- `app.assert_platform_admin()` raises `42501` when the boolean is false (`d9c2e4b17f60:349-365`);
- writes the audit actor as `app.current_user_id()` at `d9c2e4b17f60:555`;
- writes server-built `meta` with `status` and sanitized `reason` at `d9c2e4b17f60:507,559`;
- has platform-only effective EXECUTE after `d9c2e4b17f60:586-590` and `d3a7f1c9b205:305-308`.

`app.current_user_id()` remains the legacy invoker getter reading the caller-settable GUC (`a6fc060e752a:24-30`). On the normal HTTP route, `get_platform_db` sets that GUC from the verified token identity only after proof-bound context succeeds (`deps.py:217-237`). At the database/session layer, however, the GUC is caller-settable; therefore it is not authoritative for actor attribution.

### 4.2 Required post-cutover contract

The design must require all of the following:

1. Resolve the actor once from the trusted identity source, conceptually `v_actor := app.trusted_user_id()`, or an owner-approved trusted equivalent that is verified for the same request. No new application-specific identity helper is invented by this document.
2. Require `v_actor IS NOT NULL` and valid before any state change or audit write.
3. Require platform authorization for that same `v_actor`; `app.is_platform_admin()` / `app.assert_platform_admin()` must not consult `app.current_user_id()` or any GUC fallback.
4. Set `audit_logs.actor_user_id = v_actor`. The expression at `d9c2e4b17f60:555` is the current legacy actor expression and must be replaced only in a separately authorized cutover migration.
5. Do not accept an actor id from `p_clinic_id`, `p_status`, `p_reason`, request body, headers, or any caller-settable GUC. The `admin` object returned by `get_platform_admin` is not an authority source for the database actor.
6. Keep `clinic_id` as the operation target (`d9c2e4b17f60:554`), not proof of actor clinic membership.
7. If actor snapshots are adopted, any platform-role snapshot must use an owner-approved authoritative platform-role lookup and display wording; no clinic-user membership is implied. `app.is_platform_admin()` is a boolean and is not itself a display source.
8. If trusted identity is absent, expired, invalid, inconsistent with the authorized admin, or not fresh under §3.7, fail closed with no clinic update, no notification, and no audit row.

This is a design requirement only. No function body, migration, grant or policy was changed.

---

## 5. V-12 — `get_platform_admin` docstring defect

The docstring at `backend/app/api/deps.py:326-331` states that the assertion derives identity from `app.current_user_id` set from the verified token. That is stale documentation:

- executed statement: `SELECT app.assert_platform_admin()` (`deps.py:334`);
- `app.assert_platform_admin()` checks `app.is_platform_admin()` (`d9c2e4b17f60:349-365`);
- `app.is_platform_admin()` uses `app.trusted_user_id()` after `a21b00000001:29-41`;
- the platform session proof is established before authorization by `get_platform_db` (`deps.py:169-239`).

**Required source correction during separately authorized implementation:** update the `get_platform_admin` docstring to state that identity comes from the proof-bound trusted ledger via `app.trusted_user_id()` and that `app.current_user_id()` is non-authoritative compatibility state. This document records the defect only; the source docstring was not modified.

---

## 6. Revised scenario 68b — platform status metadata and actor

Design scenario only; not executed.

### 6.1 Reachable path and preconditions

- **Layer:** HTTP-level for the normal platform route.
- **Route:** `PATCH /api/v1/platform/clinics/{clinic_id}/status` (`backend/app/api/v1/platform.py:54-79`).
- **Credential:** dedicated `clinicflow_platform` session from `get_platform_db`; F15 EXECUTE present (`d3a7f1c9b205:305-308`).
- **Target:** existing clinic; payload may include a reason string resembling JSON with an `actor_snapshot` key.
- **Snapshot flag:** explicitly set by owner decision. No snapshot adoption is implied here.
- **Phase label:** every transcript must identify current-head or post-cutover behavior.

### 6.2 Steps and assertions

1. Submit a valid platform-admin access token and valid `cf_ctx` proof through `get_platform_db`. Assert `begin_request_context` succeeds and caches proof/nonce (`deps.py:217-223`).
2. Submit `status='suspended'` and a reason string containing JSON-like text with `actor_snapshot`.
3. Assert `app.assert_platform_admin()` succeeds using trusted identity (`deps.py:334`; `a21b00000001:29-41`).
4. Assert the function validates status and sanitizes reason at `d9c2e4b17f60:503-507`.
5. Assert one audit row is written with `meta.status` and sanitized `meta.reason` (`d9c2e4b17f60:559`); no caller-controlled JSON object is accepted.
6. **Current-head assertion:** actor equals the legacy GUC value set by the HTTP dependency (`d9c2e4b17f60:555`; `deps.py:233-237`). This is pre-cutover behavior and is not an authoritative-actor proof.
7. **Post-cutover assertion:** actor equals the same trusted identity used for authorization, i.e. `app.trusted_user_id()` / approved equivalent. A forged GUC in a service-level variant must not change the stored actor.
8. Assert no caller-controlled `actor_snapshot` survives. If snapshots are adopted, assert only owner-approved server-derived platform fields and target-clinic semantics; no clinic membership is implied.
9. Assert `UPDATE clinics`, notification insert and audit insert are atomic in the route transaction; route commits at `platform.py:78`.
10. Repeat with missing/invalid trusted identity and assert no state change and no audit row (see §7.2/§7.5).

---

## 7. Revised scenario 72 — reachability-separated platform identity variants

All variants below are design acceptance specifications. None was executed. The HTTP variants do **not** claim to exercise a database/session transition. The only transition/stale-ledger variant is explicitly direct/service-level.

### 7.1 Scenario 72a — HTTP proof failure

- **Level:** HTTP-level.
- **Session/transaction state:** `get_platform_db` creates a fresh platform session. The route is not entered; no F15 call and no route commit occur.
- **Runtime role and authorization preconditions:** `DATABASE_PLATFORM_URL` configured; `clinicflow_platform` has F12–F15 EXECUTE; a valid platform-admin bearer token may be present; target clinic exists.
- **Required context/proof state:** missing, malformed, mismatched, revoked or expired `cf_ctx` / JWT `sid`; `begin_request_context` cannot establish a trusted row. Dependency checks are at `deps.py:200-231`.
- **Expected result:** `AUTH_CONTEXT_REQUIRED` before `app.assert_platform_admin()` and before `platform_set_clinic_status`; no clinic UPDATE, no notification, no audit row.
- **Authoritative evidence:** HTTP status/body; dependency exception mapping (`deps.py:212-231`); row-count assertions for `clinics`, `notifications` and `audit_logs`; absence of an audit row with `action='platform.clinic_status_changed'`; sanitized logs containing no proof value.

### 7.2 Scenario 72b — direct clean compatibility session

- **Level:** direct database/service harness using `create_platform_request_session(admin_id)` or equivalent (`session.py:638-660`). Not reachable as an HTTP transition.
- **Session/transaction state:** new `clinicflow_platform` session; transaction open; legacy GUC set to a platform-admin id; no `begin_request_context` call and no cached proof artifacts.
- **Runtime role and authorization preconditions:** platform role has F12–F15 EXECUTE (`d3a7f1c9b205:305-308`); `platform_admins` row exists; target clinic exists.
- **Required context/proof state:** no unexpired ledger row on the backend; `app.trusted_user_id()` returns NULL; `app.current_user_id()` may return the forged or real GUC id.
- **Expected result:** `app.assert_platform_admin()` raises `42501`; F15 performs no clinic UPDATE, notification or audit insert. This already follows from `a21b00000001` for authorization; it does not by itself prove post-cutover actor attribution.
- **Authoritative evidence:** SQLSTATE/message from the direct call; captured values of `trusted_user_id()` (NULL) and `current_user_id()` (GUC); unchanged row counts; no audit row.

### 7.3 Scenario 72c — direct stale-ledger compatibility session

- **Level:** direct database/service harness only. There is no current HTTP path that transitions an established trusted session into a GUC-only compatibility session.
- **Session/transaction state:** establish a real proof-bound platform context on a backend; preserve its unexpired `kind='user'` row by simulating cleanup failure/overflow or by an approved harness setup that leaves the row in place; release/reuse that backend; do **not** call `begin_request_context` for the next operation; set `app.current_user_id()` to a different identity through the compatibility path.
- **Runtime role and authorization preconditions:** `clinicflow_platform` role; platform admin exists in `platform_admins`; target clinic exists; F15 EXECUTE present.
- **Required context/proof state:** ledger row is `kind='user'`, unexpired, backend-bound, and not newly established for this operation; no fresh proof/nonce cached for the current operation; `trusted_user_id()` resolves the stale row.
- **Expected result under the required target contract:** platform authorization fails closed; no UPDATE/notification/audit. This is an acceptance gate for the §3.7 fresh-context/invalidation prerequisite and is **not a claim about current head**. Under current head, static analysis indicates `is_platform_admin()` could accept the stale identity because it uses `trusted_user_id()` with no freshness check; recording that outcome would identify V-11, not pass the scenario.
- **Authoritative evidence:** ledger snapshot before the compatibility call including `backend_pid`, `backend_start`, `nonce`, `kind`, `user_id`, `session_id`, `expires_at`; proof that no new `begin_request_context` was called; captured GUC value; `trusted_user_id()` value; SQLSTATE/result from `assert_platform_admin()`; unchanged row counts; no audit row. If a write occurs, preserve the transcript as a defect.

### 7.4 Scenario 72d — post-cutover trusted actor

- **Level:** HTTP-level proof-bound path, with an optional service-level GUC-forgery variant.
- **Session/transaction state:** `get_platform_db` proof-bound platform session; route transaction open; route commits at `platform.py:78`.
- **Runtime role and authorization preconditions:** valid platform-admin token and proof; `clinicflow_platform` F15 EXECUTE; target clinic exists.
- **Required context/proof state:** `begin_request_context` succeeded; cached proof/nonce; `trusted_user_id()` equals the authenticated platform admin; `assert_platform_admin()` succeeds for that identity.
- **Expected result:** status updates; one audit row records `actor_user_id` from the same trusted identity used for authorization; `meta` contains server-built `status`/`reason`; a forged legacy GUC does not alter the actor; no clinic-user membership is implied.
- **Authoritative evidence:** audit row joined to `platform_admins` / `auth_sessions` identity; captured trusted id from the same transaction; forged GUC value if used; definer source evidence showing no post-cutover `app.current_user_id()` actor expression; row counts and HTTP response. Not testable as a trusted-actor assertion until the separately authorized cutover exists.

### 7.5 Scenario 72e — expired or invalid context

- **Level:** service/direct database-level for controlled expiry; HTTP-level for invalid proof at request establishment. Do not conflate the two.
- **Session/transaction state:** platform session may have a legacy GUC set to any id; proof-bound ledger row is expired, invalid, revoked-session-backed, or context hash no longer valid. For a mid-transaction expiry case, the service harness must control clock/expiry explicitly.
- **Runtime role and authorization preconditions:** platform role and F15 EXECUTE; target clinic exists; admin row may exist.
- **Required context/proof state:** `trusted_user_id()` returns NULL because expiry/revocation/invalidity fails the getter or establishment predicate (`f0a7c3b91e46:261-266`; `a20000000001:74-113`).
- **Expected result:** `is_platform_admin()` false and `assert_platform_admin()` raises `42501`; no clinic UPDATE, notification or audit row. Under the post-cutover actor contract, audit attribution also fails closed because no trusted actor exists; no GUC-derived placeholder is written.
- **Authoritative evidence:** recorded `expires_at` / revocation state; `trusted_user_id()` NULL; `current_user_id()` value shown to be non-authoritative; SQLSTATE/message or HTTP mapping; unchanged row counts; no audit row.

---

## 8. Cross-document consistency and preserved dispositions

### 8.1 Finding continuity

| Finding | Severity in source | Disposition preserved from earlier validation chain | Treatment here |
|---|---|---|---|
| V-01 | Medium | Corrected in design; reserved `actor_snapshot` key and authoritative construction. | Not changed. |
| V-02 | As recorded in source documents | Partially corrected; superseded by V-05–V-09 detail corrections. | Not changed. |
| V-03 | As recorded in source documents | Corrected in design; `actor_user_id` is not snapshot identity. | Not changed. |
| V-04 | As recorded in source documents | Corrected in design, owner choice pending. | Option A/B remain unselected. |
| **V-05** | **Medium** | **VERIFIED CORRECTED IN DESIGN** (`V05_V10_FINAL_VALIDATION:40,88`). | Preserved. Metadata rules remain design-only until implemented. |
| **V-06** | **Medium** | **PARTIALLY CORRECTED / NOT FULLY RESOLVED** (`V05_V10_FINAL_VALIDATION:41,165`). | Actor contract expanded in §4; implementation still pending. |
| **V-07** | **Medium** | **VERIFIED CORRECTED IN DESIGN** (`V05_V10_FINAL_VALIDATION:42,183`). | Preserved; current `search_path` remains `pg_catalog, public`. |
| **V-08** | **Low** | **VERIFIED CORRECTED IN DESIGN** (`V05_V10_FINAL_VALIDATION:43,211`). | Preserved; 22 + 3 = 25 inventory retained below. |
| **V-09** | **Low** | **VERIFIED CORRECTED IN DESIGN — OWNER SELECTION PENDING** (`V05_V10_FINAL_VALIDATION:44,246`). | Preserved; no Option B decision. |
| V-10 | Low | Partially corrected; scenarios 70 and 71 adequate, scenario 72 inadequate (`V05_V10_FINAL_VALIDATION:45,310`). | 70/71 preserved; 72 replaced by §7. |
| V-11 | Medium | Open (`V05_V10_FINAL_VALIDATION:46,157`). | Design correction supplied; architecture prerequisite open. |
| V-12 | Low | Open (`V05_V10_FINAL_VALIDATION:47,145`). | Documentation defect recorded; source fix deferred. |
| V-13 | Low | Open (`V05_V10_FINAL_VALIDATION:48,310`). | Scenario corrected; not executed. |

### 8.2 Corrected 25-operation audit inventory preserved

| Category | Count | Locations |
|---|---:|---|
| Direct calls to central `write_audit` | **22** | `api/v1/catalog.py:292,326,393,499,555,608,637,698,727`; `api/v1/clinic.py:145,178,304,383`; `services/billing.py:381,457`; `services/booking.py:401,497,572,663,756`; `services/queue.py:170`; `services/availability_ops.py:351`. |
| `_write_audit` wrapper invocations | **3** | `services/availability_ops.py:448,552,635`; wrapper definition at `:343-359`. |
| **Application audit operations** | **25** | All persist through `backend/app/services/audit.py:10-30`. |
| Direct `AuditLog(...)` outside central writer | **0** | Only `audit.py:20`; `models/platform.py:110` is the model declaration. |
| Test-only direct SQL INSERT helpers | **2** | `tests/test_sr02_phase0_01.py:45-67` using restricted runtime `db` fixture; `tests/test_a22_group2_no_context_rls.py:158-171` using `admin_db`. |

The earlier “27 call sites” figure remains rejected.

### 8.3 Scenarios 70 and 71 preserved

- **Scenario 70** remains a service-level/controlled-harness mismatched-`actor_user_id` test; no HTTP schema accepts `actor_user_id`. Its provenance and missing-context assertions are unchanged (`V05_V10_CORRECTIONS:226-244`; `V05_V10_FINAL_VALIDATION:278-288`).
- **Scenario 71** remains a direct-SQL runtime-credential test with explicit RLS-compliant clinic context and privilege-state assertions (`c2e8b47f1a63:83-95`; `V05_V10_CORRECTIONS:245-264`; `V05_V10_FINAL_VALIDATION:290-298`).
- Scenario 67 remains subsumed by the stronger 68b/72 assertions.

No earlier scenario is declared green by this document.

### 8.4 Other preserved decisions and constraints

- V-04 Option A/B remains unselected; Option B is an engineering recommendation only, not an approved design choice.
- Snapshot adoption, field set, retention, display wording, platform-role display lookup and system/public/registration/former-user labels remain owner decisions.
- B-01 logical-expiry-only remains accepted; no physical sweeper is claimed.
- B-03 transaction atomicity, STAFF OR PUBLIC union, tuple cleanup, worker fail-closed boundary and DB-first rollback ordering are not contradicted.
- No design statement here is implemented at head `b5c100000001`.

---

## 9. Unresolved technical prerequisites and owner decisions

### 9.1 Additional technical prerequisites identified

1. **Compatibility transition/freshness signal (V-11).** No reliable signal or invalidation mechanism exists. A fresh proof-bound context assertion or explicit ledger invalidation for every non-proof-bound platform entry must be designed and approved before consolidation. Do not treat `create_platform_request_session` as authoritative.
2. **Fresh platform actor binding.** The F15 cutover must bind authorization and actor attribution to one verified, fresh trusted identity. Exact DB assertion form and whether it lives in `platform_set_clinic_status`, a new definer helper, or the platform dependency require separate authorization.
3. **PID/backend-start binding.** Cleanup matches `(pid, nonce)` and deliberately not `backend_start` (`a23b00000001:74-83`). Getters use pid plus postmaster start. PID reuse within a single postmaster lifetime is not fully addressed by current read-time predicates.
4. **Cleanup failure/overflow monitoring.** TTL fallback is documented but not observable as a control today. Evidence design must capture sanitized cleanup failures and overflow warnings without logging nonce values (`session.py:98-116,229-247`).
5. **Public-path trusted context gap.** The implementation plan requires `begin_public_context` on public paths (`CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:100`); current `get_anonymous_request_db` uses `create_request_session` (`deps.py:261-268`) without proof-bound public context. This remains out of scope for the V-06 fix but is a cutover prerequisite.
6. **N-02 readiness gate.** No manifest, registry, heartbeat, `application_name` enforcement or cutover enforcement tool exists. Cutover cannot be mechanically refused today.
7. **Option B detail.** Writer signature, authoritative context source, EXECUTE matrix, treatment of the five definer writers, caller-impact analysis and rollback rehearsal remain unresolved if Option B is selected.
8. **Phase-labeled evidence.** All future transcripts must distinguish current head, application-only compatibility policy and approved post-cutover DB policy.

### 9.2 Owner decisions still pending

Unchanged prior decisions:

- V-04 Option A (application trust plus explicit risk acceptance) vs Option B (database enforcement).
- Snapshot adoption, exact field set, retention alignment and historical display wording.
- System/platform/public/registration/former-user labels and authoritative platform-role lookup.
- Definer audit-writer changes under Option B.
- Compatibility-session policy for platform actions, including whether `create_platform_request_session` is removed, renamed or hard-blocked for F12–F15.
- T-01 cleanup authorization, T-02 receptionist permission, T-03 user-creation/global-email semantics.
- N-02 manifest/registry/heartbeat/`application_name` enforcement; N-04 public-write enforcement Alternative A/B.
- D3 final O12 authorization; D4 suspended-clinic semantics; F-11 worker boundary; F-09 rollback acceptance.
- ANCHOR-1 final wording; ANCHOR-3–7; G2 scope.

No prior owner decision is treated as approved by this document.

---

## 10. Implementation and production authorization boundary

This document is a read-only design correction. It does **not** authorize implementation, application/test changes, migrations, DDL/DML, role/grant/policy/function changes, production access, commit, push or deployment. Prior OD-5, D1, D2, D5, D7 or ANCHOR approvals do not authorize O12 implementation.

Specifically, this document does not change:

- `app.platform_set_clinic_status` or any other SECURITY DEFINER function;
- `app.trusted_user_id()`, `app.is_platform_admin()` or `app.assert_platform_admin()`;
- `app.begin_request_context`, `app.begin_clinic_context`, `app.begin_public_context` or any cleanup function;
- any role, grant, RLS policy, table, migration, test or application source file;
- any evidence file or SHA-256 hash.

No DDL/DML was executed. No tests or scenarios were run. No production system was accessed. Earlier O12 documents remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
