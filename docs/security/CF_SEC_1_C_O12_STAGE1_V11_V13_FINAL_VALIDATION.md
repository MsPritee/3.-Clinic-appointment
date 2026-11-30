# CF-SEC-1-C — O12 Stage-1 V-11 / V-12 / V-13 Final Independent Validation

**Date:** 2026-11-26
**Scope:** Strictly read-only independent review of `docs/security/CF_SEC_1_C_O12_STAGE1_V11_V13_CORRECTIONS.md` against `CF_SEC_1_C_O12_STAGE1_V05_V10_FINAL_VALIDATION.md`, earlier O12 correction/validation documents, current migration head evidence, migration definitions, database functions, request-context lifecycle and application source.
**Overall verdict:** **NEEDS CORRECTIONS**

This verdict means the V-11/V-12/V-13 correction document is materially accurate on the current-state facts: there is no reliable compatibility-mode transition signal, the `get_platform_admin` docstring is stale, and scenario 72 must be split by execution layer. It also correctly improves the V-06 actor contract. It is not yet acceptable for consolidation because the remaining stale-context invariant is not fully expressed as an evidence gate: scenario 72c does not yet require the exact same-backend/committed-row proof needed to establish the stale-ledger condition, scenario 72d permits an HTTP-only run that cannot prove caller-controlled GUCs are non-authoritative, and scenario 72e overstates what a post-establishment context-hash change proves at the trusted getter. No implementation is authorized by this validation.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**

---

## 1. Review method and evidence boundary

This review was static only. No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration or production systems were modified. No DDL/DML, migration, test, scenario, commit, push or deployment was performed. No runtime state is claimed as observed by this document.

Evidence used but **not re-executed**:

- `var/evidence/g2-baseline-2026-11-25/E-01_head.txt:9`: `b5c100000001 (head)`.
- OD-5 catalog evidence referenced by earlier validation documents was read for continuity, not recollected.

Static inspection performed:

- `docs/security/CF_SEC_1_C_O12_STAGE1_V11_V13_CORRECTIONS.md` in full.
- `CF_SEC_1_C_O12_STAGE1_V05_V10_FINAL_VALIDATION.md`, `CF_SEC_1_C_O12_STAGE1_V05_V10_CORRECTIONS.md`, `CF_SEC_1_C_O12_STAGE1_V02_V04_FINAL_VALIDATION.md` and the implementation plan.
- Migration-wide searches and direct reads for the ledger, trusted getters, admin helpers, cleanup functions and F15.
- Application-wide searches and direct reads for trusted-context establishment, compatibility session helpers, cleanup calls, platform route/dependencies and audit-writing paths.

---

## 2. Finding-by-finding disposition

| Finding | Disposition in this validation | Basis |
|---|---|---|
| **V-01** | **PRESERVED; NOT REOPENED** | Reserved `actor_snapshot` ownership and authoritative construction remain as previously recorded. No new evidence contradicts them. |
| **V-02** | **PRESERVED; NOT REOPENED** | Five-definer-writer inventory remains; its detailed inaccuracies were superseded by V-05–V-09 and are not re-litigated here. |
| **V-03** | **PRESERVED; NOT REOPENED** | `actor_user_id` remains non-authoritative as snapshot identity. Scenario 70 is not reopened. |
| **V-04** | **PRESERVED; OWNER CHOICE PENDING** | Option A/B remains unselected. Option B is an engineering recommendation only. |
| **V-05** | **VERIFIED CORRECTED IN DESIGN** | Preserved from `V05_V10_FINAL_VALIDATION:40,88`. Server-built `status`/`reason` and reserved-key merge rules remain design-only. |
| **V-06** | **PARTIALLY CORRECTED / NOT FULLY RESOLVED** | Current head still writes the audit actor from legacy GUC; the proposed same-identity contract is sound but needs an explicit one-binding proof and freshness dependency. See §4. |
| **V-07** | **VERIFIED CORRECTED IN DESIGN** | Preserved from `V05_V10_FINAL_VALIDATION:42,183`; `pg_catalog, public` remains the current reported `search_path`. |
| **V-08** | **VERIFIED CORRECTED IN DESIGN** | Preserved 22 direct `write_audit` calls + 3 wrapper invocations = 25 application audit operations. See §7.2. |
| **V-09** | **VERIFIED CORRECTED IN DESIGN — OWNER SELECTION PENDING** | Preserved from `V05_V10_FINAL_VALIDATION:44,246`; Option B details and selection remain open. |
| **V-10** | **PARTIALLY CORRECTED** | Scenarios 70 and 71 remain adequate and are not reopened. Revised scenario 72 still needs evidence precision for 72c/72d/72e. See §6. |
| **V-11** | **CONFIRMED OPEN ARCHITECTURE PREREQUISITE** | The claimed absence of a reliable compatibility transition signal is accurate. No existing mechanism provides current-operation freshness. See §3. |
| **V-12** | **VERIFIED DOCUMENTATION DEFECT** | Exact stale docstring confirmed. Future source correction is correctly recorded and not falsely described as implemented. See §5. |
| **V-13** | **PARTIALLY CORRECTED** | Reachability split is correct, but scenario evidence gates are not yet sufficient to prove the claimed properties. See §6. |
| **A-01 (new prerequisite)** | **OPEN ARCHITECTURAL PREREQUISITE** | Define and fail closed on the relationship among verified token subject, proof-bound ledger identity, platform-admin identity and audit actor. This refines V-06; it does not reopen scenario 70 or 71. See §7.3. |

---

## 3. V-11 — compatibility-mode context isolation

### 3.1 Lifecycle verification

**Ledger and proof binding.** `app_private.request_context` is created at `f0a7c3b91e46:54-79` with primary key `(backend_pid, backend_start, nonce)`. The inserted `backend_start` is `pg_catalog.pg_postmaster_start_time()` (`f0a7c3b91e46:160-174`), i.e. postmaster start, not a per-connection start time. The current `app.begin_request_context(uuid,text,text)` at `a20000000001:43-149` validates non-null inputs, proof/nonce format, session existence, non-revocation/non-expiry, active user, context row expiry and the domain-separated SHA-256 hash (`a20000000001:62-113`), then deletes prior rows for the backend and inserts a `kind='user'` row (`a20000000001:115-137`).

**Backend binding.** `app.trusted_user_id()` reads `app_private.request_context` only when `backend_pid = pg_backend_pid()`, `backend_start = pg_postmaster_start_time()`, `kind='user'` and `expires_at > now()` (`f0a7c3b91e46:254-274`). Its `search_path` was later pinned to `pg_catalog, public` (`f0a7c3b91e4b:60-72,86-87`). The getter does **not** check the current operation's nonce or any flag indicating that the caller entered through a proof-bound path.

**Expiry.** Current ledger TTL is `LEAST(session.expires_at, context.expires_at, now() + interval '5 minutes')` (`a20000000001:132-136`). This is logical expiry enforced by getter predicates. B-01 remains accepted: there is no physical sweeper. Logical expiry alone is not transition isolation.

**Cleanup and TTL fallback.** `record_cleanup_identity` tracks exact `(backend_pid, nonce)` pairs and caps tracking at 64 keys (`backend/app/db/session.py:86-117`). `end_trusted_context` clears cached proof artifacts before cleanup, rolls back the request transaction first in dependency teardown, then calls `app.end_request_contexts` on an independent autocommit connection (`deps.py:156-166,250-258`; `session.py:157-228`). `app.end_request_contexts(uuid,text[],integer[])` deletes only rows matching session id, nonce and optional backend PID; `backend_start` is deliberately not used as the isolation boundary (`a23b00000001:74-83`). Cleanup failure retains retryable identifiers and documents TTL fallback (`session.py:229-247`). Overflow leaves additional rows to TTL with a sanitized warning (`session.py:98-116,223-227`). The older session-wide cleanup function was retired (`a23c00000001:32-60`).

**Connection reuse and transaction boundaries.** `RLSSession.after_begin` re-establishes trusted context only when memory-only proof artifacts are cached (`session.py:274-306`; cache definition at `:120-137`). After `end_trusted_context` clears the cache, a reused backend is not revalidated. Dependency teardown rolls back before independent cleanup so cleanup does not commit business writes (`deps.py:156-166,250-258`). A committed ledger row from a previous transaction can therefore remain visible until explicit cleanup or expiry.

**Compatibility sessions.** `create_platform_request_session` opens a dedicated platform session, sets only the legacy GUC through `set_user_context`, yields, then rolls back and closes (`session.py:638-660`). It does not call `begin_request_context`, does not cache proof artifacts, does not call `end_trusted_context`, and does not inspect or clear ledger state. A repository-wide search found only the definition; `backend/app/api/v1/platform.py:54-79` uses `get_platform_db`, not this helper. `get_db_with_rls` (`session.py:663-688`) and `RLSContext` (`session.py:725-753`) are likewise GUC-only compatibility helpers.

### 3.2 Challenge of possible existing controls

| Existing mechanism question | Static answer |
|---|---|
| Does compatibility entry invalidate trusted context? | **No.** `create_platform_request_session` has no ledger read, delete or revalidation (`session.py:638-660`). |
| Does compatibility entry require fresh proof before trusted authorization? | **No.** No `begin_request_context` call exists on that path. |
| Does compatibility mode reject an existing ledger row? | **No.** There is no authoritative `compatibility_mode` signal in the ledger or application state to test. |
| Does `trusted_user_id()` reject a stale unexpired row? | **No.** It is backend- and time-bound but not nonce-bound to the current operation (`f0a7c3b91e46:261-266`). |
| Does cleanup prevent stale-row authorization? | **Only as defense in depth.** Cleanup is best-effort with documented failure and 64-key overflow fallbacks (`session.py:98-116,166-172,229-247`). |
| Does `is_platform_admin()` add freshness? | **No.** It queries `platform_admins` using `app.trusted_user_id()` (`a21b00000001:29-41`). |
| Is the current HTTP F15 route itself the vulnerable transition? | **No HTTP transition was found.** `get_platform_db` validates proof before authorization (`deps.py:169-239`). The stale-ledger case requires a direct/service harness or an unmodelled caller. |

The claimed absence of a reliable compatibility transition signal is **accurate**. The implementation plan labels `create_platform_request_session` non-authoritative (`CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:101`), but that is documentation, not an enforced control.

### 3.3 Exact unresolved security invariant

**Unproven invariant:** For every platform state-changing operation, authorization and audit attribution must be derived from a trusted context whose proof was validated for that same operation. No unexpired ledger row created in an earlier request/context—surviving cleanup failure, 64-key overflow, pool reuse, or PID reuse inside one postmaster lifetime—and no caller-settable GUC may satisfy platform authorization or determine the audit actor.

Logical expiry reduces the window; it does not prove transition isolation. Cleanup failure or overflow makes the stale row observable. The getter binding to `backend_pid` plus postmaster start blocks restart-based PID reuse but does not prove current-operation freshness. `app.end_request_contexts` deliberately omits `backend_start` as an isolation boundary (`a23b00000001:74-83`). V-11 therefore remains an open architecture prerequisite.

---

## 4. V-06 — platform actor attribution

### 4.1 Current head

`app.platform_set_clinic_status(uuid,text,text)` authorizes with `app.is_platform_admin()` at `d9c2e4b17f60:499`. `app.assert_platform_admin()` raises `42501` through `app.is_platform_admin()` (`d9c2e4b17f60:349-365`). Since `a21b00000001:29-41`, `app.is_platform_admin()` uses `app.trusted_user_id()` with no GUC fallback. The audit actor, however, is still `app.current_user_id()` at `d9c2e4b17f60:555`. `app.current_user_id()` is the legacy invoker getter reading the caller-settable GUC (`a6fc060e752a:24-30`).

On the normal HTTP route, `get_platform_db` sets that GUC from the verified token identity only after `begin_request_context` succeeds (`deps.py:217-237`). At the database/session layer the GUC remains caller-settable, so it is not authoritative for actor attribution. Authorization and audit attribution therefore do **not** use one verified identity at current head.

### 4.2 Proposed post-cutover contract

The contract in `V11_V13_CORRECTIONS.md:178-191` is sound as design:

1. Resolve one actor value from the trusted identity source.
2. Require it non-NULL and valid before any write.
3. Verify platform-admin status for that same actor; `app.is_platform_admin()` / `app.assert_platform_admin()` must not consult `app.current_user_id()` or any GUC fallback.
4. Write `audit_logs.actor_user_id` from that same resolved actor, replacing `d9c2e4b17f60:555` only in a separately authorized migration.
5. Reject actor ids from parameters, request body, headers, JWT `sub` alone, GUCs and the returned `admin` object as authority sources.
6. Treat `clinic_id` as the operation target, not actor membership (`d9c2e4b17f60:554`).
7. Fail closed before `UPDATE clinics`, notification insert and audit insert if identity is absent, expired, invalid, inconsistent or not fresh under the V-11 contract.

This satisfies the requirements that legacy GUC is non-authoritative, caller-controlled GUCs cannot establish the actor, and missing/expired/invalid/inconsistent identity fails closed. It remains design-only. It depends on V-11 freshness and on A-01 below for complete same-operation identity binding.

---

## 5. V-12 — `get_platform_admin` docstring

The exact stale text is at `backend/app/api/deps.py:326-331`: it states that `app.assert_platform_admin` “derives identity from `app.current_user_id` (set from the verified token).” The executed statement is `SELECT app.assert_platform_admin()` at `deps.py:334`. The call chain is:

- `app.assert_platform_admin()` → `app.is_platform_admin()` (`d9c2e4b17f60:349-365`);
- `app.is_platform_admin()` → `app.trusted_user_id()` after `a21b00000001:29-41`;
- platform proof is established by `get_platform_db` before authorization (`deps.py:169-239`).

The correction document records this as a documentation-only defect and defers the source change (`V11_V13_CORRECTIONS.md:195-205`). That treatment is correct: no source file was modified, and the docstring is not falsely described as fixed. The future correction must state that identity comes from the proof-bound trusted ledger via `app.trusted_user_id()` and that `app.current_user_id()` is non-authoritative compatibility state.

---

## 6. Scenario coverage assessment

All scenarios below remain design acceptance specifications. None was executed.

| Scenario | Execution layer / reachability | Evidence adequacy | Disposition |
|---|---|---|---|
| **68b** | HTTP-level; reachable through `PATCH /api/v1/platform/clinics/{clinic_id}/status` (`platform.py:54-79`) with `get_platform_db` proof and dedicated `clinicflow_platform` session. Current-head and post-cutover phases must be labeled. | Metadata assertions are adequate: server-built `status`/`reason` (`d9c2e4b17f60:507,559`), no caller JSONB snapshot, audit atomicity and route commit (`platform.py:78`). Current-head actor assertion is explicitly non-authoritative; post-cutover actor assertion depends on §4 and V-11. | **ADEQUATE AS DESIGN** with phase labeling; no runtime claim. |
| **72a** | HTTP-level proof failure. Reachable: `get_platform_db` fails with `AUTH_CONTEXT_REQUIRED` before route entry and before F15 (`deps.py:200-231`). | Adequate if evidence includes HTTP status/body, dependency exception mapping, no `assert_platform_admin()`, no F15 call, unchanged `clinics`/`notifications`/`audit_logs` row counts, absent `platform.clinic_status_changed` audit row, and sanitized logs with no proof value. | **ADEQUATE AS DESIGN**. |
| **72b** | Direct/service harness only; not an HTTP transition. Uses `create_platform_request_session(admin_id)` or equivalent (`session.py:638-660`). Clean backend with no unexpired ledger row. | Reachable only if the harness proves backend cleanliness, not merely absence in one query: capture current `pg_backend_pid()` and `pg_postmaster_start_time()`, assert no matching unexpired ledger row, and observe `trusted_user_id()` NULL. `current_user_id()` may be forged. Expected `42501` follows from `a21b00000001`. Does not prove post-cutover actor attribution. | **ADEQUATE WITH PRECISION NOTE**. |
| **72c** | Direct/service harness only. The current HTTP route cannot transition an established trusted session into a GUC-only compatibility session; no route uses `create_platform_request_session` for F12–F15. A harness can establish the condition only by controlling the ledger row and backend reuse, not by relying on a compatibility-mode signal. | The document correctly labels the layer and says the target-contract failure is not a current-head claim (`V11_V13_CORRECTIONS.md:258-265`). However, the evidence gate is incomplete. It must require: (a) the establishment transaction committed and the ledger row visible to the later operation; (b) row snapshot including `backend_pid`, `backend_start`, `nonce`, `kind`, `user_id`, `session_id`, `expires_at`; (c) the compatibility session's current `pg_backend_pid()` and `pg_postmaster_start_time()` captured and shown to match the row; (d) proof that no fresh `begin_request_context` or `after_begin` re-establishment occurred, including unchanged nonce and no new row; (e) the legacy GUC set to a different identity; and (f) authorization/audit result under both current head and target contract. Without (a)–(d), the evidence does not prove that the stale row was readable or that it was stale for the current operation. | **NEEDS CORRECTION**. |
| **72d** | HTTP proof-bound path plus a service-level forged-GUC differential. Not testable as an authoritative-actor assertion until the cutover exists. | The HTTP-only variant cannot distinguish a trusted actor from a correctly dual-written GUC actor; both can return the same expected id. To prove the claimed property, the scenario must require: one server-resolved identity binding used for both admin authorization and `actor_user_id`; captured trusted id from the same transaction; an audit row joined to `platform_admins`/`auth_sessions`; source evidence with no post-cutover `app.current_user_id()` actor expression; and a **mandatory** forged-GUC differential showing the GUC value differs from the resolved actor while authorization and audit actor do not change. The current “optional service-level GUC-forgery variant” and “forged GUC value if used” wording are insufficient for the GUC-non-authority claim. | **NEEDS CORRECTION**. |
| **72e** | Split: service/direct for controlled expiry; HTTP for invalid proof at establishment. Splitting is correct. | The wording that a “context hash no longer valid” row makes `trusted_user_id()` return NULL is overbroad. The getter checks ledger kind, backend identity and expiry only (`f0a7c3b91e46:261-266`); it does not revalidate the hash after establishment. Hash mismatch is an establishment-time failure (`a20000000001:106-113`). A post-establishment hash/session change must be represented as an explicit invalidation/freshness case, not assumed to be getter-observable. Evidence should record `expires_at`/revocation/invalidation state, NULL getter, non-authoritative GUC value, SQLSTATE/HTTP mapping, unchanged row counts and no audit row. | **NEEDS CORRECTION**. |

Scenario 70 remains the service-level mismatched-`actor_user_id` test and scenario 71 remains the direct-SQL runtime-credential test. They are preserved from `V05_V10_FINAL_VALIDATION:278-298` and are not reopened.

---

## 7. Cross-document consistency

### 7.1 Preserved findings

- V-05, V-07, V-08 and V-09 verified dispositions are preserved without re-rating.
- V-06 remains partially corrected; the improved actor contract does not change current head behavior.
- V-10 remains partially corrected because scenario 72 evidence gates are still insufficient.
- No prior finding is declared green without the evidence required by its earlier validation.
- The V-01 reserved-key contract, B-01 logical-expiry-only decision, B-03 atomicity, STAFF OR PUBLIC union, tuple cleanup, worker fail-closed boundary and DB-first rollback ordering are not contradicted.

### 7.2 Preserved 25-operation audit inventory

Independent search of `backend/app/**/*.py` found 27 textual `write_audit(` matches: two are definitions (`services/audit.py:10`; `services/availability_ops.py:343`) and the remaining 25 are operations. Classification:

| Category | Count | Locations |
|---|---:|---|
| Direct `write_audit` calls | **22** | `api/v1/catalog.py:292,326,393,499,555,608,637,698,727`; `api/v1/clinic.py:145,178,304,383`; `services/billing.py:381,457`; `services/booking.py:401,497,572,663,756`; `services/queue.py:170`; `services/availability_ops.py:351` |
| `_write_audit` wrapper invocations | **3** | `services/availability_ops.py:448,552,635`; wrapper definition `:343-359` |
| **Application audit operations** | **25** | All persist through `services/audit.py:10-30` |
| Direct `AuditLog(...)` outside central writer | **0** | Only `audit.py:20`; `models/platform.py:110` is the model declaration |

This matches the preserved inventory at `V11_V13_CORRECTIONS.md:307-317`. The earlier “27 call sites” figure remains rejected. V-04 Option A/B remains unselected.

### 7.3 Additional architectural prerequisite — A-01

`get_token_identity` takes `sub` only from the verified token (`deps.py:53-79`). Access tokens carry `sid` and hashed `ctx`; the raw proof is not in the JWT (`core/security.py:42-75`). `get_platform_db` establishes a trusted ledger row from `sid` plus the `cf_ctx` cookie and then sets the GUC from token `sub` (`deps.py:200-237`). `get_platform_admin` returns a `User` resolved from token identity (`deps.py:323-339`), while authorization uses trusted identity through `assert_platform_admin()`.

The design must explicitly define and enforce the relation among:

- verified JWT `sub`;
- proof-bound `trusted_user_id()`;
- `platform_admins` row used by `app.is_platform_admin()`;
- post-cutover `audit_logs.actor_user_id`.

The implementation plan already requires a trusted-identity match assertion on `get_request_db` (`CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:96`), but no equivalent platform-path assertion is shown. The post-cutover contract should fail closed if these identities are inconsistent, rather than relying on the accidental fact that separately read values usually match. This is an additional prerequisite, not a reopening of scenario 70/71.

---

## 8. Remaining technical prerequisites

Before consolidation into an owner decision package:

1. Correct scenario 72c to require committed-row visibility, same `backend_pid`/postmaster-start evidence, unchanged nonce, and no fresh `begin_request_context`/re-establishment for the current operation.
2. Correct scenario 72d to make the forged-GUC differential mandatory for the GUC-non-authority claim and to require one resolved identity binding for authorization and audit actor.
3. Correct scenario 72e to distinguish establishment-time invalid proof from post-establishment invalidity that the getter cannot observe.
4. Define the V-11 freshness control: either a current-operation assertion tied to the proof/nonce or explicit ledger replacement/clearing on every non-proof-bound platform entry. Do not treat logical expiry or cleanup as sufficient.
5. Define A-01 identity-consistency behavior for the platform path and fail closed on mismatch.
6. Specify the exact F15 cutover form: resolved actor variable or approved definer helper, admin check for that actor, actor audit write, and fail-before-write ordering.
7. Record the future `get_platform_admin` docstring source fix as implementation work under separate authorization.
8. Address PID/backend-start binding and cleanup failure/overflow monitoring without logging nonce values.
9. Address the public-path trusted-context gap: `get_anonymous_request_db` uses `create_request_session` (`deps.py:261-268`) without `begin_public_context` (`CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:100`).
10. Preserve N-02 readiness-gate prerequisites: no manifest, registry, heartbeat, `application_name` enforcement or cutover enforcement tool exists.
11. Complete Option B details if selected: writer signature, authoritative context source, EXECUTE matrix, treatment of the five existing definer writers, caller-impact analysis and rollback rehearsal.
12. Require phase-labeled evidence in every future transcript: current head, application-only compatibility policy, or approved post-cutover DB policy. No scenario may be claimed green without execution under separate implementation/test authorization.

---

## 9. Remaining owner decisions

Unchanged and still required:

- V-04 Option A (application trust plus explicit risk acceptance) vs Option B (database enforcement).
- Snapshot adoption, exact field set, retention alignment and historical display wording.
- System/platform/public/registration/former-user labels and authoritative platform-role lookup.
- Definer audit-writer changes under Option B.
- Compatibility-session policy for F12–F15, including whether `create_platform_request_session` is removed, renamed or hard-blocked.
- T-01 cleanup authorization; T-02 receptionist permission; T-03 user-creation/global-email semantics.
- N-02 manifest/registry/heartbeat/`application_name` enforcement; N-04 public-write enforcement Alternative A/B.
- D3 final O12 authorization; D4 suspended-clinic semantics; F-11 worker boundary; F-09 rollback acceptance.
- ANCHOR-1 final wording; ANCHOR-3–7; G2 scope.

No prior owner decision is treated as approved by this document.

---

## 10. Implementation and production authorization boundary

This document is a read-only independent validation. It does not authorize implementation, application/test changes, migrations, DDL/DML, role/grant/policy/function changes, production access, commit, push or deployment. Prior OD-5, D1, D2, D5, D7 or ANCHOR approvals do not authorize O12 implementation.

No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration or evidence files were modified by this review. No evidence hash was changed. All earlier O12 documents remain unchanged. The only new document is `docs/security/CF_SEC_1_C_O12_STAGE1_V11_V13_FINAL_VALIDATION.md`.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
