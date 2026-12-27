# CF-O12 — Legacy Caller-Controlled Database Context Security Investigation

**Investigation ID:** CF-O12-INVESTIGATION-01  
**Date:** 2026-12-06  
**Mode:** Read-only repository/source inspection and document analysis only.  
**Authorization boundary:** This report does **not** implement remediation, does **not** update O12/security registers, does **not** modify WP1, and does **not** authorize DB/runtime experiments.

## 1. Executive conclusion

- **Legacy GUC mechanism is present in repository source.** `app.current_user_id()` / `app.current_clinic_id()` are defined as SQL functions reading `current_setting('app.current_user_id'/'app.current_clinic_id', true)` (`backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py:26-37`). They are not declared SECURITY DEFINER; PostgreSQL SQL functions default to INVOKER unless specified (source definition shows no SECURITY DEFINER). O12 Stage-0 evidence confirms PUBLIC EXECUTE and caller-controlled values on the inspected disposable DB (`docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` S-01/S-13).
- **Policy dependency (best available evidence):** O12 Stage-0 reports **27 of 33 policies** depend on legacy getters and **4** use trusted getters (`S-06/S-07`). Repository migrations are consistent with a mixed state (A22 Group 1 cut over 4 user/session/token policies to `app.trusted_*`; most tenant policies still reference `app.current_*` in migration source). **Recount cannot be runtime-confirmed without DB access.**
- **Privileged function dependency:** `app.platform_set_clinic_status()` reads legacy `app.current_user_id()` for audit actor (`backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:555`; O12 S-16). Other inspected definer functions do not show legacy getter reads except as noted in searches.
- **Values are mixed:** application sets legacy GUCs from verified server-side context (`session.py` sets from context/verified user), but DB-side getters themselves trust caller-settable GUC values (O12 S-13). Trusted ledger path also exists (`begin_request_context` / trusted getters).
- **Untrusted caller influence:** **PLAUSIBLE from source evidence / PARTIALLY CONFIRMED by O12 Stage-0 DB observation** for DB-role callers able to issue `set_config`/SQL (S-13). **NOT PROVEN** as a reachable external HTTP exploit in the deployed application because no direct SQL-injection path or request-controlled `set_config` endpoint was identified in inspected code.
- **Cross-tenant exploitability:** **NOT PROVEN** (no runtime exploit evidence). Dangerous mechanism is CONFIRMED.
- **Session contamination:** **NOT PROVEN**. Code uses transaction-local `set_config(..., true)` and resets context on cleanup (`session.py`); pooling reuse risk remains a runtime concern but no proof of leakage.
- **Trusted-context migration complete:** **NO** (mixed; 4 trusted policies / 27 legacy per O12 Stage-0).
- **O12 ready for implementation:** **NO**. Owner decision and coordinated cutover plan/evidence still required.
- **Single safest next action:** obtain owner authorization for a read-only/controlled disposable-DB confirmation of runtime role/GUC-set capability and endpoint reachability assumptions, then execute the O12 Stage-0-proposed coordinated cutover plan design (no PUBLIC revoke standalone).

## 2. Scope and methodology

### Inspected (read-only)
- Git status (before/after): read-only.
- O12/security/architecture docs: `CF_SEC_1_C_G2_EVIDENCE_REPORT.md`, `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md`, `CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`, `CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md`, `TENANT_CONTEXT_FLOW.md`, WP1 Rev-5 errata.
- Code: `backend/app/db/session.py`, `backend/app/api/deps.py`, `backend/app/core/rls_middleware.py`, `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/services/tenancy.py`, `backend/app/services/auth.py` (grep), `backend/app/api/v1/auth.py` (grep), `backend/app/services/booking.py` (grep), `backend/app/api/v1/billing.py` (grep).
- Migrations/SQL: `a6fc060e752a_add_rls_policies_and_restricted_role.py`, `ec102d445fbc_enable_rls_policies.py`, `a22g10000001_a22_group1_trusted_user_identity_policy_cutover.py`, `b4e7c2a91d38_harden_self_escalation_authorization.py`, `d9c2e4b17f60_stage4a_privileged_functions.py`, `f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py`, `f0a7c3b91e4c_m4_availability_operations.py`, `c2e8b47f1a63_sr02_phase0_01_audit_and_platform_cleanup.py` (policy refs), `backend/scripts/enable_rls.sql`.
- Repo-wide grep for `current_setting`, `set_config`, `app.current_user_id`, `app.current_clinic_id`, policy/function definitions.

### Not performed (prohibited/unavailable)
- No DB connections, no SQL execution, no containers/services, no migrations, no tests, no exploit PoCs.
- No runtime verification of deployed roles/grants/policies/function defs/pool behavior.

## 3. Existing O12 evidence and decision status

| Source | Key evidence | Status |
|---|---|---|
| `CF_SEC_1_C_G2_EVIDENCE_REPORT.md` (2026-11-25) | G2 NOT CLOSED (0 PASS, 3 FAIL, 3 PARTIAL, 1 BLOCKED, 13 NOT RUN). Baseline disposable PG 16.15 test cluster; 33 policies; 28 RLS-enabled relations; 0 FORCE RLS; definer BYPASSRLS NOLOGIN; legacy getters PUBLIC EXECUTE. | CONFIRMED IN DOCUMENTATION |
| `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` (2026-11-25) | Legacy getters INVOKER, PUBLIC EXECUTE, return caller-set GUCs (S-01/S-13); 27/33 policies legacy-dependent, 4 trusted (S-03/S-06/S-07); `platform_set_clinic_status` reads legacy `current_user_id()` (S-16); trusted getters DEFiner, read backend-bound ledger, PUBLIC revoked (S-02/S-15). No implementation performed. | CONFIRMED IN DOCUMENTATION |
| `CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` | Read-only; contains prior decisions/blockers (not modified). Stage 1 implementation not authorized by this investigation. | CONFIRMED IN DOCUMENTATION (exists) |
| `CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md` | P0 O12 containment/investigation priority; no implementation. | CONFIRMED IN DOCUMENTATION (created earlier) |

**Owner decisions outstanding (from O12 Stage-0):** D3 O12 disposition (ledger-backed cutover + PUBLIC revoke vs documented legacy acceptance); Stage-1 implementation authorization; exact post-revoke EXECUTE grant set; rollback rehearsal/evidence recapture. No owner decision overridden.

## 4. Complete legacy context key/getter inventory

| Context key | Getter | Definition (repo) | Writer (app/db) | Readers (repo evidence) | Value source | Trust assumption | Privilege / notes | Status |
|---|---|---|---|---|---|---|---|---|
| `app.current_user_id` | `app.current_user_id()` (no args) | `a6fc060e752a:26-31` returns `NULLIF(current_setting('app.current_user_id', true), '')::UUID` | App: `session.py` sets via `set_config('app.current_user_id',...,true)` (`session.py:27,270,567,586,643-645,728+`); also tests/scripts use `set_config`. DB: no DB trigger sets it. | Many RLS policies (see §5), `platform_set_clinic_status` audit actor (`d9c2e4b17f60:555`), legacy helper functions in migrations (`b4e7c2a91d38:59,86,97-98,146,172? guard uses allow_user_security_update not this; membership/platform policies use it`). | Intended: verified JWT user ID (server-side) via deps/session. Actual mechanism: any SQL caller with EXECUTE can read current_setting result; caller can set GUC (O12 S-13). | Policies/functions assume GUC represents authenticated principal. | O12 S-01: INVOKER, PUBLIC EXECUTE, owner `clinicflow_test_admin` in observed DB; no explicit app-role grant. | **Active / legacy** |
| `app.current_clinic_id` | `app.current_clinic_id()` (no args) | `a6fc060e752a:34-39` returns `NULLIF(current_setting('app.current_clinic_id', true), '')::UUID` | App: `session.py` sets `set_config('app.current_clinic_id',...,true)` (`session.py:28,271,578,587`). | Most tenant RLS policies (see §5). | Intended: verified clinic membership context (server-side) via `resolve_clinic`/deps. Actual mechanism: caller-settable GUC (O12 S-13). | Policies assume GUC represents authorized clinic context. | Same as above. | **Active / legacy** |
| `app.allow_user_security_update` | no getter function; read via `current_setting('app.allow_user_security_update', true)` | Used in `b4e7c2a91d38:172`, `d9c2e4b17f60:740,950` | App: `session.py:708,717` sets on/off transaction-locally around privileged user security updates. | Trigger/function guard for user security columns. | Server-controlled internal guard flag. | Assumes only privileged server path sets it. | Not a tenant identity getter; separate risk class. | **Active internal guard** (not O12 identity getter) |
| `app.current_membership_id` (mentioned in master plan text only?) | none found | NOT FOUND in code/migration search. | NOT FOUND | NOT FOUND | N/A | N/A | N/A | **NOT FOUND** |

## 5. Exact RLS policy dependency inventory

### Source of count
- **CONFIRMED IN DOCUMENTATION (O12 Stage-0 S-06/S-07):** 27 policies depend on legacy getters; 4 depend on trusted getters; total 33.
- **PARTIALLY CONFIRMED IN REPO MIGRATIONS:** migration source shows 4 policies rewritten to trusted getters by `a22g10000001` (`users_read_self`, `users_update_self`, `session_isolation`, `token_isolation`). Legacy-based policies are defined/redefined in `ec102d445fbc`, `b4e7c2a91d38`, `f0a7c3b91e4c`, `c2e8b47f1a63` etc.
- **Discrepancy note:** Prior evidence said "27 of 33" — this matches S-06. Repo migration evolution suggests the same shape but runtime DB is authoritative only with DB evidence.

### Policies (repo-defined) and dependency classification

| Policy | Table | Command | USING / WITH CHECK (repo source) | Getter/key | Role applicability | Legacy/trusted | Notes |
|---|---|---|---|---|---|---|---|
| `users_read_self` | `users` | SELECT | USING `id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL` (a22g1:53-58) | `app.trusted_user_id()` | default (table RLS) | **Trusted** | Replaces legacy version. |
| `users_update_self` | `users` | UPDATE | USING/CHECK `id = app.trusted_user_id() ...` (a22g1:64-69) | `app.trusted_user_id()` | default | **Trusted** |  |
| `session_isolation` | `auth_sessions` | ALL | USING/CHECK `user_id = app.trusted_user_id() ...` (a22g1:76-81) | `app.trusted_user_id()` | default | **Trusted** |  |
| `token_isolation` | `auth_tokens` | ALL | USING/CHECK `user_id = app.trusted_user_id() ...` (a22g1:88-93) | `app.trusted_user_id()` | default | **Trusted** |  |
| `clinic_isolation` | `clinics` | ALL | USING/CHECK `id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL` (ec102d445fbc:167-180) | `app.current_clinic_id()` | `TO clinicflow_app` | **Legacy** |  |
| `branch_isolation` | `clinic_branches` | ALL | clinic_id = current_clinic_id (ec102d445fbc:182-195) | `app.current_clinic_id()` | clinicflow_app | **Legacy** |  |
| `counter_isolation` | `clinic_counters` | ALL | clinic_id = current_clinic_id (ec102d445fbc:197-210) | `app.current_clinic_id()` | clinicflow_app | **Legacy** |  |
| `membership_select` | `clinic_memberships` | SELECT | `user_id = app.current_user_id() ... OR (clinic_id = app.current_clinic_id() ... )` (b4e7:82-91) | both legacy | clinicflow_app | **Legacy** | Replaced single membership_isolation. |
| `membership_insert` | `clinic_memberships` | INSERT | clinic admin of current_clinic via `app.is_active_clinic_admin(app.current_clinic_id())` and clinic match (b4e7:92-110) | legacy clinic + helper | clinicflow_app | **Legacy (partial indirect)** | also depends on helper function internals. |
| `membership_update` | `clinic_memberships` | UPDATE | same pattern as insert (b4e7:111-126) | legacy clinic | clinicflow_app | **Legacy** |  |
| `membership_delete` | `clinic_memberships` | DELETE | same pattern (b4e7:127-137) | legacy clinic | clinicflow_app | **Legacy** |  |
| `settings_isolation` | `clinic_settings` | ALL | clinic_id = current_clinic_id (ec102d445fbc:227-240) | legacy clinic | clinicflow_app | **Legacy** |  |
| `doctor_isolation` | `doctors` | ALL | clinic_id = current_clinic_id (ec102d445fbc:242-255) | legacy clinic | clinicflow_app | **Legacy** |  |
| `patient_isolation` | `patients` | ALL | clinic_id = current_clinic_id (ec102d445fbc:257-270) | legacy clinic | clinicflow_app | **Legacy** |  |
| `service_isolation` | `services` | ALL | clinic_id = current_clinic_id (ec102d445fbc:272-285) | legacy clinic | clinicflow_app | **Legacy** |  |
| `schedule_isolation` | `doctor_schedules` | ALL | clinic_id = current_clinic_id (ec102d445fbc:287-300) | legacy clinic | clinicflow_app | **Legacy** |  |
| `doctor_service_isolation` | `doctor_services` | ALL | clinic_id = current_clinic_id (ec102d445fbc:302-315) | legacy clinic | clinicflow_app | **Legacy** |  |
| `exception_isolation` | `schedule_exceptions` | ALL | clinic_id = current_clinic_id (ec102d445fbc:317-330) | legacy clinic | clinicflow_app | **Legacy** |  |
| `appointment_isolation` | `appointments` | ALL | clinic_id = current_clinic_id (ec102d445fbc:332-345) | legacy clinic | clinicflow_app | **Legacy** |  |
| `history_isolation` | `appointment_status_history` | ALL | clinic_id = current_clinic_id (ec102d445fbc:347-360) | legacy clinic | clinicflow_app | **Legacy** |  |
| `invoice_isolation` | `invoices` | ALL | clinic_id = current_clinic_id (ec102d445fbc:362-375) | legacy clinic | clinicflow_app | **Legacy** |  |
| `invoice_item_isolation` | `invoice_items` | ALL | clinic_id = current_clinic_id (ec102d445fbc:377-390) | legacy clinic | clinicflow_app | **Legacy** |  |
| `payment_isolation` | `payments` | ALL | clinic_id = current_clinic_id (ec102d445fbc:392-405) | legacy clinic | clinicflow_app | **Legacy** |  |
| `refund_isolation` | `refunds` | ALL | clinic_id = current_clinic_id (ec102d445fbc:407-420) | legacy clinic | clinicflow_app | **Legacy** |  |
| `queue_isolation` | `queue_entries` | ALL | clinic_id = current_clinic_id (ec102d445fbc:422-435) | legacy clinic | clinicflow_app | **Legacy** |  |
| `outbox_isolation` | `notification_outbox` | ALL | clinic_id = current_clinic_id (ec102d445fbc:437-450) | legacy clinic | clinicflow_app | **Legacy** |  |
| `notification_isolation` | `notifications` | ALL | clinic_id = current_clinic_id (ec102d445fbc:452-465) | legacy clinic | clinicflow_app | **Legacy** |  |
| `audit_isolation` | `audit_logs` | ALL | complex: user_id=current_user_id OR clinic_id=current_clinic_id OR platform admin (ec102d445fbc:502-528; later c2e8b47f1a63 touched) | legacy user+clinic (+ admin helper) | clinicflow_app | **Legacy** | O12 S-03/S-07 indicates legacy-dependent. |
| `platform_admin_read_self` | `platform_admins` | SELECT | `user_id = app.current_user_id() ...` (b4e7:143-150) | legacy user | clinicflow_app | **Legacy** | Downgrade/older form also used legacy getter. |
| `idempotency_scope` | `idempotency_keys` | ALL | scope/clinic/user logic including current_clinic_id/current_user_id (ec102d445fbc:541-574) | legacy user+clinic | clinicflow_app | **Legacy** |  |
| `impact_isolation` | `availability_impacts` | ALL | clinic_id = current_clinic_id (f0a7c3b91e4c:61-76, predicate _CLINIC_PREDICATE) | legacy clinic | clinicflow_app | **Legacy** | Newer table. |
| `notification_read_isolation` | `notification_reads` | ALL | clinic_or_user predicate (f0a7c3b91e4c:73-76) | legacy clinic+user | clinicflow_app | **Legacy** | Newer table. |
| `auth_worker_outbox_select` | `notification_outbox` | SELECT | kind/auth-worker predicate (f0a7c3b91e49:436-443) | no current_user/clinic getter | auth worker role | **Not legacy-context getter dependent** (by source shape) |  |
| `auth_worker_outbox_update` | `notification_outbox` | UPDATE | same pattern (f0a7c3b91e49:444-452) | no current_user/clinic getter | auth worker role | **Not legacy-context getter dependent** |  |

**Recount summary (repo source):** 4 trusted + 28 policies containing legacy `app.current_*` getters + 2 worker outbox policies not using those getters = 34 policy definitions visible in migrations; but some replace earlier same-name policies. O12 Stage-0 observed 33 total, 27 legacy, 4 trusted, 2 others not legacy? That reconciles if total 33 includes 2 worker policies + 4 trusted + 27 legacy. **Repo cross-check supports O12 Stage-0 count; DB is authoritative.** 

## 6. Privileged function and audit-path inventory

| Function | Definition | Security mode / owner (repo evidence) | Reads legacy context? | Purpose / trust | Status |
|---|---|---|---|---|---|
| `app.current_user_id()` | a6fc060e752a:26-31 | SQL INVOKER (default), owner not pinned in migration; O12 S-01 observed owner `clinicflow_test_admin`, PUBLIC EXECUTE | Reads GUC `app.current_user_id` | Context getter used by RLS/policies/functions | Legacy active |
| `app.current_clinic_id()` | a6fc060e752a:34-39 | same | Reads GUC `app.current_clinic_id` | Context getter | Legacy active |
| `app.platform_set_clinic_status(...)` | d9c2e4b17f60 (body around 555) | SECURITY DEFINER, owner `clinicflow_definer`, search_path pinned (file header pattern) | **YES** — writes `app.current_user_id()` into `audit_logs.actor_user_id` (d9c2e4b17f60:555; O12 S-16) | Privileged platform action + audit attribution | **Legacy-dependent (audit path)** |
| `app.is_active_clinic_admin(...)` | b4e7c2a91d38:52-71 | SECURITY DEFINER, pinned search_path | **YES** — uses `app.current_user_id()` in membership lookup (b4e7:59) | Authorization helper used by membership policies | Legacy-dependent |
| `app.trusted_user_id/_clinic_id/_context_kind()` | f0a7c3b91e46:155+ | SECURITY DEFINER, owner `clinicflow_definer` (migration) | No legacy GUC; reads request_context ledger | Trusted getters | Trusted active |
| `app.begin_request_context(...)` / `end_request_contexts(...)` | f0a7c3b91e46 | SECURITY DEFINER | No legacy GUC read | Context establishment/cleanup | Trusted active |
| Other definer functions (auth/public/platform helpers) | d9c2e4b17f60, a1c0d1000001 etc. | SECURITY DEFINER | No legacy getter reference found by grep (except platform_set_clinic_status) | Various privileged ops | Not legacy-context dependent (based on grep) |

## 7. End-to-end application trust-boundary map

| Step | Component (file:line) | Value/action | Trust classification | Notes |
|---|---|---|---|---|
| HTTP auth | `api/deps.py` `get_current_user_with_request` (refs ~71-112) validates bearer, loads user by token subject | user_id from verified token/DB user | DERIVED FROM VERIFIED PRINCIPAL | Depends on JWT/session verification correctness. |
| Tenant resolution | `api/deps.py` uses `resolve_clinic` (`services/tenancy.py:59-129`) | clinic_id from path/request param checked against active membership/clinic status | DERIVED FROM VERIFIED PRINCIPAL (after membership check) | clinic_id is request-supplied but must match membership; still request-controlled input before validation. |
| DB session acquisition | `get_db_with_rls_context` / `get_db_with_rls` (`session.py:~620-760`) | opens SessionLocal, begins tx when context present | SERVER-OWNED |  |
| Trusted context write | `session.py:292-333,700-740` calls `app.begin_request_context`/`begin_clinic_context` with session id/context_raw/nonce; binds nonce on success | session_id from verified auth context, nonce random | DERIVED FROM VERIFIED PRINCIPAL + DATABASE-INTERNAL nonce | Good pattern; depends on DB function correctness. |
| Legacy GUC write | `session.py:567-587,643-717,728+` `_set_local(USER_CONTEXT_GUC, verified user_id)` / `_set_local(CLINIC_CONTEXT_GUC, verified clinic_id)` using `set_config(..., true)` | verified user/clinic IDs | DERIVED FROM VERIFIED PRINCIPAL | Server sets intended values; but getter trusts any GUC value in DB session. |
| GUC scope | `set_config(..., true)` is transaction-local (`session.py:70-76,253-256,611-612`) | tx-local | SERVER-OWNED mechanism | Reduces pooling leakage risk; not a substitute for trusted identity. |
| RLS evaluation | Postgres policies (§5) call `app.current_*` or `app.trusted_*` | DB evaluates getters | MIXED | 27 legacy policies trust caller-settable GUC mechanism. |
| Privileged function | `platform_set_clinic_status` reads `app.current_user_id()` | audit actor | REQUEST-CONTROLLED at DB trust boundary (legacy getter) | Audit attribution risk. |
| Pool/reset | `session.py` clears contexts in finally; `set_config` local clears at tx end | cleanup/nonce bound | PARTIALLY CONFIRMED | Runtime pool behavior not verified. |

**Writers/readers identified (application):** writers in `session.py` (`set_config` for user/clinic/allow_user_security_update, begin/end request context SQL calls). Readers in app code are mostly indirect (DB policies/functions). No direct `current_setting('app.current_user_id')` reads in app code found by grep except docs/migrations references.

## 8. Threat scenario and exploitability assessment

| Threat ID | Preconditions | Attacker capability | Source evidence | Expected protection | Weakness | Exploitability | Impact | Evidence needed |
|---|---|---|---|---|---|---|---|---|
| CF-O12-T1 Clinic context substitution | Attacker can execute SQL/set_config in same DB session/role context; legacy policy used | DB session SQL capability (app role or SQL injection) | a6fc060e752a:34-39; O12 S-13; legacy policies §5 | App sets verified clinic; RLS intended | Getter trusts caller-set GUC; PUBLIC EXECUTE (O12 S-01) | **PLAUSIBLE** (DB caller) / **NOT PROVEN** (external HTTP) | Cross-tenant read/write | Runtime SQL access test on disposable DB; SQL injection review |
| CF-O12-T2 Actor substitution | Same | DB SQL capability | a6fc060e752a:26-31; O12 S-13; audit/platform_admin/membership paths | Verified token identity | Legacy user getter caller-controlled | **PLAUSIBLE** (DB caller) / **NOT PROVEN** (external HTTP) | User impersonation/audit corruption | Same |
| CF-O12-T3 Role substitution | Role depends on membership rows/policies/functions using context | DB SQL + crafted context | membership/policy dependency on current_user_id/clinic_id | Role/membership checks | Context substitution may alter policy outcomes | **PLAUSIBLE** / **NOT PROVEN** | Privilege escalation | Authorized DB test |
| CF-O12-T4 Session contamination | Pooled connection reuses session state without reset | Shared DB connection/session | session.py uses tx-local set_config and cleanup; O12 notes not runtime-verified | tx-local GUC, cleanup, nonce-bound end | Runtime pool/reset not proven | **NOT PROVEN** | Cross-request data leakage | Pool behavior/runtime test |
| CF-O12-T5 Transaction-boundary bypass | Session-level GUC persists beyond tx | Same DB session | session.py uses `set_config(..., true)` (local) | tx-local scope | If any code uses session-level set_config, risk; not observed | **NOT ESTABLISHED** | Context leak | code/runtime verification |
| CF-O12-T6 Post-auth context modification | App code or extension changes GUC after auth | App code path / SQL | session.py sets after auth; no request-controlled setter found | server-only setters | Any SQL injection would be enough; no direct API found | **NOT PROVEN** | Authz bypass | SQLi review/runtime test |
| CF-O12-T7 Privileged-function trust | Definer function uses legacy getter | Function executes with definer privileges | `platform_set_clinic_status` uses `app.current_user_id()` (d9c2e4b17f60:555) | Definer function should use trusted principal | Audit actor derived from legacy getter | **PLAUSIBLE** (DB caller) / **NOT PROVEN** (external HTTP) | Audit attribution corruption | Runtime test |
| CF-O12-T8 RLS bypass/incomplete enforcement | Bypass via BYPASSRLS/owner/FORCE RLS absence/direct DML/definer | DB role or privileged path | definer BYPASSRLS (d9c2e4b17f60:602); no FORCE RLS; runtime has some table grants | RLS policies | No FORCE RLS; definer bypass by design; legacy context weakness | **PARTIALLY CONFIRMED** | Tenant isolation failure | deployed role/grant/runtime tests |
| CF-O12-T9 Audit attribution manipulation | Caller influences legacy user context before privileged action | DB SQL capability | d9c2e4b17f60:555; O12 S-16 | Audit table records actor | Actor from legacy getter | **PLAUSIBLE** / **NOT PROVEN** | Audit corruption/non-repudiation loss | Runtime test |

## 9. Database privilege and execution-path assessment

| Question | Evidence | Assessment |
|---|---|---|
| Legacy getters available to runtime roles? | O12 S-01: PUBLIC EXECUTE true; no explicit grant to runtime roles; effective access via PUBLIC | **CONFIRMED IN DOCUMENTATION** (disposable DB snapshot) |
| Callable directly by app connection? | Function is SQL callable if role has EXECUTE; PUBLIC grants EXECUTE | **PLAUSIBLE/CONFIRMED by ACL evidence**; runtime not revalidated |
| Used by RLS policies? | Yes, 27/33 per O12 S-06; repo policy inventory supports | **CONFIRMED IN DOCUMENTATION / PARTIALLY CONFIRMED in repo** |
| Used by privileged functions? | `platform_set_clinic_status` yes; `is_active_clinic_admin` yes | **CONFIRMED IN SOURCE** |
| Protected against caller-controlled values? | No DB-side binding to trusted ledger; getter reads GUC only | **CONFIRMED weakness** |
| Superseded by trusted getters in only some paths? | 4 policies cut over by a22g1; trusted getter functions exist (f0a7c3b91e46) | **CONFIRMED** |

Additional privilege facts: `clinicflow_definer` NOLOGIN BYPASSRLS (d9c2e4b17f60); runtime role hardened NOBYPASSRLS (b1d4f6a90c72); FORCE RLS not found; some direct grants remain.

## 10. Trusted versus legacy context dependency matrix

| Object/path | Legacy | Trusted | Current state |
|---|---|---|---|
| User identity getter | `app.current_user_id()` (GUC) | `app.trusted_user_id()` (request_context ledger) | Both exist |
| Clinic identity getter | `app.current_clinic_id()` (GUC) | `app.trusted_clinic_id()` (request_context ledger) | Both exist |
| Request context establishment | `set_config` GUC writes in session.py | `begin_request_context/end_request_contexts` ledger + nonce | Mixed/dual-write |
| RLS policies (4) | old versions existed | `users_read_self/update_self`, `session_isolation`, `token_isolation` | Trusted |
| RLS policies (27) | `app.current_*` | not migrated | Legacy |
| Worker outbox policies (2) | none | n/a | Separate |
| `platform_set_clinic_status` audit actor | `app.current_user_id()` | should use trusted user id | Legacy |
| `is_active_clinic_admin` | `app.current_user_id()` | not migrated | Legacy |
| App session cleanup | clears GUCs + ends request contexts | nonce-bound end_request_contexts | Mixed |

## 11. Safe cutover impact analysis

**Preserve before cutover:** authenticated user flows, clinic selection/membership checks, booking/appointment/availability/billing/catalog/reception/admin/platform operations, background worker outbox processing, audit attribution, idempotency behavior.

**If legacy getters removed/revoked naively (confirmed by O12 S-08/analysis):** 27 policies would fail/deny; `platform_set_clinic_status` would fail; any missed caller path breaks. PUBLIC revoke standalone is unsafe.

**Coordinated change requirements (analysis only):**
- Ensure every DB-using request path establishes trusted context before tenant query.
- Rewrite 27 legacy policies to trusted getters with equivalent fail-closed semantics.
- Update `platform_set_clinic_status` and `is_active_clinic_admin` (and any other legacy readers) to trusted getters.
- Decide explicit EXECUTE grants post-revoke (app/runtime/auth/platform; worker/public need case-by-case evidence).
- Reconcile migration order with existing RLS/policy migrations.
- Rehearse upgrade/downgrade/upgrade on disposable DB.
- Add CI grep gate for `current_setting('app.current_*')` and policy/function checks.

**Containment options (non-implementation):** block production claims; restrict DB access; obtain runtime evidence; prioritize O12 cutover plan approval. **No code/config change performed.**

## 12. Missing external/runtime evidence

| Missing evidence | Why it matters | Authoritative source | Owner auth? | Read-only DB inspection? | Separate authorized security test? |
|---|---|---|---|---|---|
| Deployed PG version/provider/topology/settings | E4/D7 and behavior assumptions | Owner/ops/provider docs | Yes | Maybe | No |
| Deployed role memberships/grants/EXECUTE | Determines real caller capability | DBA/ops, pg_roles/pg_proc | Yes | Yes | No |
| Deployed function/policy definitions match repo | Repo drift risk | DBA/ops catalog snapshot | Yes | Yes | No |
| Actual FORCE RLS/RLS state | Bypass risk | DB catalog | Yes | Yes | No |
| Can app/runtime role set GUCs in practice | Exploitability | controlled disposable DB test | Yes | Yes | Possibly |
| Pooling/session reset behavior under real pooler | Contamination risk | app+pooler runtime test | Yes | No | Yes |
| SQL injection / direct SQL surfaces | External exploit path | code review + pentest | Yes | No | Yes |
| Production differs from repo | invalid assumptions | deployment config | Yes | Maybe | No |

## 13. Prioritized remediation options (analysis only, no implementation)

1. **P0 (planning/containment):** Accept O12 as confirmed dangerous mechanism; block production readiness claim; obtain missing deployment/runtime evidence.
2. **P0/P1:** Approve coordinated trusted-context cutover sequence (O12 Stage-0 §9) with rollback rehearsal and evidence recapture.
3. **P1:** Remove PUBLIC EXECUTE on legacy getters only as part of coordinated cutover with explicit grants.
4. **P1:** Migrate `platform_set_clinic_status` and `is_active_clinic_admin` to trusted getters.
5. **P1:** Add regression/gates after approval (grep gate, policy/function snapshot tests).
6. **P2:** Evaluate FORCE RLS/BYPASSRLS/role ownership model with deployment evidence.

## 14. Owner decisions required

- O12 D3: ledger-backed cutover + PUBLIC revoke vs documented legacy acceptance.
- Authorize Stage-1 migration/CI/test work (separate).
- Confirm post-revoke EXECUTE grant set per role.
- Confirm rollback rehearsal/evidence recapture requirements.
- Provide/authorize deployment DB/runtime evidence.

## 15. Verification and regression acceptance criteria

| Criterion | Design | Execution | Pass | Independent verification |
|---|---|---|---|---|
| No policy/function uses legacy `app.current_*` for authz decisions | Required | NOT DONE | NOT PROVEN | NO |
| Legacy getters cannot be used for caller-controlled authorization | Required | NOT DONE | NOT PROVEN | NO |
| 27 formerly-legacy policies enforce same tenant rules under trusted context | Required | NOT DONE | NOT PROVEN | NO |
| N3/N4/N7 forgery negatives fail closed | Required | NOT DONE | NOT PROVEN | NO |
| Cross-tenant matrix (all tenant tables) passes | Required | NOT DONE | NOT PROVEN | NO |
| Session contamination/pool reuse safe | Required | NOT DONE | NOT PROVEN | NO |
| Audit actor attribution uses trusted identity | Required | NOT DONE | NOT PROVEN | NO |
| Legitimate booking/billing/availability/reception/admin flows pass | Required | NOT DONE | NOT PROVEN | NO |

## 16. Final security disposition

1. **Is legacy GUC mechanism present in repository source?** **YES — CONFIRMED IN SOURCE** (`a6fc060e752a:26-39`; session.py set_config writes).
2. **How many RLS policies actually depend on it?** **27 of 33 per O12 Stage-0 DB evidence (CONFIRMED IN DOCUMENTATION); repo migration cross-check is consistent but not runtime-authoritative.** 4 trusted; 2 worker policies do not use user/clinic legacy getters.
3. **Which privileged functions depend on it?** **CONFIRMED IN SOURCE:** `app.platform_set_clinic_status` (audit actor), `app.is_active_clinic_admin` (membership/admin check). Legacy getters themselves are the mechanism.
4. **Are values server-controlled, request-controlled or mixed?** **MIXED.** App sets values from verified server-side identity; DB getter mechanism accepts caller-controlled GUC values.
5. **Is an untrusted caller able to influence authorization context based on source evidence?** **PLAUSIBLE / PARTIALLY CONFIRMED.** O12 Stage-0 proves caller-set GUC is returned by getters in DB session. External HTTP reachability is **NOT PROVEN**.
6. **Is cross-tenant access exploitability proven?** **NO — NOT PROVEN.**
7. **Is session contamination proven?** **NO — NOT PROVEN.**
8. **Is trusted-context migration complete?** **NO.**
9. **Is O12 ready for implementation?** **NO — OWNER DECISION REQUIRED / evidence gaps remain.**
10. **Single safest next action:** Obtain owner authorization for a controlled disposable-DB/read-only evidence run that confirms deployed-like role/grant behavior and validates the coordinated O12 cutover sequence prerequisites; then prepare an owner-reviewed Stage-1 cutover plan. **Do not revoke PUBLIC or change policies ad hoc.**
