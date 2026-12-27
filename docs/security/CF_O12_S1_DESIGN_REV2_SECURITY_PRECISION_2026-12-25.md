# CF-O12 S1-DESIGN Revision-2 — Security Architecture Precision

**Task ID:** CF-O12-S1-DESIGN-REV2-2026-12-25  
**Date:** 2026-12-25  
**Mode:** Read-only inspection + new documentation artifact only  
**Status:** TECHNICAL PROPOSAL / CORRECTION — NOT APPROVED, NOT IMPLEMENTED  
**Implementation authorization:** NOT GRANTED  
**Database rehearsal authorization:** NOT GRANTED (S2-REH remains NO-GO)  
**Gate closure:** NOT AUTHORIZED (O12/G1/G2 remain not closed)

## 0. Mandatory pre-check

| Check | Result |
|---|---|
| Branch / HEAD | `feature/clinicflow-security-architecture-preservation-1` / `541d8a7b239d28306f770fb52113f7b5b5425ec9` |
| Working tree (pre) | Dirty; existing modified/untracked files preserved (see §13). No reset/stash/clean/checkout/restore. |
| Target file | `docs/security/CF_O12_S1_DESIGN_REV2_SECURITY_PRECISION_2026-12-25.md` was MISSING before creation. |
| Authoritative sources read | `CF_OWNER_DECISION_2026-12-25_01.md` (OWN-11/02/01/03), `CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` (incl. 2026-12-25 addendum), 3 prior O12 docs listed in task. |
| Evidence/design docs read | `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md`, `CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md`, `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md`, `CF_SEC_1_C_G2_EVIDENCE_REPORT.md`, `CF_SEC_1_C_G2_EVIDENCE_RUNBOOK.md`. |
| Source/migrations inspected (read-only) | `backend/app/db/session.py`, `backend/app/api/deps.py`, `backend/app/services/tenancy.py`, `backend/app/services/idempotency.py`; migrations `a6fc060e752a` (legacy getters), `f0a7c3b91e46` (request_context/trusted getters/begin_request/public/end_request), `a20000000001` (bounded expiry/begin_clinic_context/trusted_staff_clinic_id), `a23b00000001` (nonce-bound cleanup), `a23c00000001` (retire end_session_contexts), `a21a00000001` (trusted is_active_clinic_admin), `a21b00000001` (trusted is_platform_admin), `b5c100000001` (trusted_clinic_user_id/helper), `d9c2e4b17f60` (platform_set_clinic_status/definer functions), `a1c0d1000001` (clinicflow_public), `b1d4f6a90c72` (runtime role hardening), `ec102d445fbc`, `b4e7c2a91d38`. |

**Limitations:** No DB/catalog connection. No runtime tests. No production/deployed evidence. Some function bodies not fully enumerated line-by-line beyond inspected sections; where not confirmed, marked UNKNOWN. G2 runbook N7 case definitions (a-o) not found in inspected docs.

---

## 1. Deliverable A — Trusted context lifecycle contract (TECHNICAL PROPOSAL — NOT APPROVED)

### A1. Confirmed current behavior (source evidence)

| Claim | Confirmed? | Evidence |
|---|---|---|
| `begin_clinic_context` deletes backend-bound request_context rows then inserts `kind='clinic'` row | **CONFIRMED** | `a20000000001:228-249` (`DELETE ... WHERE backend_pid=pg_backend_pid() AND backend_start=pg_postmaster_start_time()` then `INSERT ... kind 'clinic' ... user_id v_user_id, clinic_id p_clinic_id`) |
| `begin_request_context` inserts `kind='user'` row after deleting backend rows | **CONFIRMED** | `f0a7c3b91e46:155-177` |
| `begin_public_context` deletes backend rows then inserts `kind='public'` row with `user_id NULL, session_id NULL, clinic_id p_clinic_id` | **CONFIRMED** | `f0a7c3b91e46:220-241` |
| `trusted_user_id()` returns user_id only where `kind='user'` and unexpired backend-bound row | **CONFIRMED** | `f0a7c3b91e46:254-267` |
| `trusted_clinic_id()` returns clinic_id for kind in (`user`,`clinic`,`public`) unexpired backend-bound row | **CONFIRMED** | `f0a7c3b91e46:278-291` |
| `trusted_staff_clinic_id()` returns clinic_id for kind in (`user`,`clinic`) with non-null user/session binding | **CONFIRMED** | `a20000000001:293-308` |
| `begin_clinic_context` requires existing `kind='user'` row with matching nonce, validates session/user/context/membership/active clinic before insert | **CONFIRMED** | `a20000000001:170-227` |
| C.7 continuity risk: after clinic binding, `trusted_user_id()` becomes NULL by definition | **CONFIRMED (derived from confirmed facts)** | Combination of above; runtime not executed. |

### A2. State machine (proposed)

| State | Authoritative identity | User identity available? | Clinic identity available? | Permitted operations | Prohibited operations | Transition prerequisites | Failure behavior | Cleanup behavior |
|---|---|---|---|---|---|---|---|---|
| NO_CONTEXT | None | No | No | Only operations explicitly designed without tenant/user context (none for protected paths) | Any protected tenant/user/platform read/write | Initial/no row/cleaned/expired/invalid | Fail closed (NULL getters / 401/403/42501 as mapped) | `end_request_contexts` nonce-bound delete; TTL expiry fallback |
| AUTHENTICATED_USER | Ledger row `kind='user'`, session/user validated, proof hash matched | Yes (`trusted_user_id()`) | No (clinic_id NULL) | User self routes; session/token self policies; clinic listing by membership subquery (if policy uses trusted user); begin clinic binding | Clinic-scoped tenant data access except explicitly allowed pre-bind flows; public-only operations; platform admin mutation without platform context | Valid session, active user, valid context hash, valid nonce, unexpired context | Deny; no row inserted on validation failure | Delete backend rows before insert; nonce-bound cleanup on teardown |
| CLINIC_BOUND | Ledger row `kind='clinic'`, user+session+clinic validated | **Design gap today:** `trusted_user_id()` NULL because kind!=user. **Proposal required** (A3). | Yes (`trusted_clinic_id()`, `trusted_staff_clinic_id()`) | Clinic-scoped staff operations for bound active clinic/membership; permitted self ops only if trusted-user continuity helper is approved/implemented | Cross-clinic access; other-clinic bind without fresh validation; public ops; platform-only ops unless separately bound | Existing valid user-context row (same nonce), active session/user/context, active membership, active clinic | Deny with 42501; no new row | Delete backend rows before insert; nonce-bound cleanup |
| PUBLIC_CONTEXT | Ledger row `kind='public'`, active clinic validated | No (must be NULL) | Yes (public clinic_id only) | Only explicitly allowlisted public operations for that clinic | Any authenticated user/staff/platform operation; any non-allowlisted table/write | Valid active clinic, valid nonce | Deny 42501/403 | Delete backend rows before insert; nonce-bound cleanup |
| EXPIRED | Prior row exists but `expires_at <= now()` (or treated as absent) | No (getter filters out) | No | None protected | All protected | Time passes / expiry | Fail closed as NO_CONTEXT | TTL/cleanup job not authorized (B-01 logical expiry only); row may persist physically |
| REVOKED | Session revoked/user inactive/context invalidated (or row deleted) | No | No | None protected | All protected | Revocation/invalidation/deletion | Fail closed | Delete row where applicable; revocation checks on begin_* |
| INVALID_OR_AMBIGUOUS | Missing/malformed proof, nonce mismatch, hash mismatch, duplicate/ambiguous row, backend mismatch | No | No | None | All protected | Validation failure or invariant violation | Fail closed; reject ambiguous rows (V-11 policy) | Do not mint/bind; may delete backend-bound rows before safe rebind |

### A3. `TRUSTED_USER()` evaluation (PROPOSAL — NOT APPROVED)

| Option | Semantics | Safety assessment |
|---|---|---|
| Keep `trusted_user_id()` kind='user' only | Works before clinic bind; NULL after clinic bind | **Unsafe for continuity**: breaks user-scoped policies after bind (C.7). |
| Accept both `user` and `clinic` kinds in one getter | Returns user_id when kind in ('user','clinic') and row valid | **Conditionally viable** if and only if: row is backend-bound/unexpired, user_id is non-null, clinic-bind path already revalidated session/user/membership/active clinic, and public kind is excluded. **Not automatically safe** without exact SQL/ACL/search_path/ambiguity rules. |
| New helper `trusted_request_user_id()` / `TRUSTED_USER()` | Same as above but explicit name/contract | **Preferred proposal** to avoid silently widening existing `trusted_user_id()` semantics used by session/token isolation. |

**PROPOSAL — NOT APPROVED (contract):**
- User identity is immutable during clinic binding: `begin_clinic_context` copies `v_user_id`/`v_session_id` from the validated existing `kind='user'` row into the new `kind='clinic'` row; it must not accept caller-supplied user identity.
- Clinic rebinding requires fresh validation (new `begin_clinic_context` call validates current row, session, user, context hash/expiry, membership, active clinic, then replaces row).
- Expiry/revocation: getters return NULL when expired; begin_* deny revoked/expired sessions/contexts.
- Ambiguous/duplicate rows: fail closed. (Schema currently has no unique constraint shown in inspected insert path except operational assumptions; V-11 requires ambiguity rejection.)
- Public context can never return authenticated user identity (`user_id NULL`, kind public excluded from user helper).
- `session_isolation`/`token_isolation` may remain kind='user' only unless a separate decision says otherwise.

### A4. Transition table (proposed)

| From | Event | Preconditions | To | On failure |
|---|---|---|---|---|
| NO_CONTEXT | `begin_request_context(sid, raw, nonce)` | valid session/user/context hash/nonce/unexpired | AUTHENTICATED_USER | NO_CONTEXT (no row) |
| AUTHENTICATED_USER | `begin_clinic_context(clinic_id, nonce)` | existing user row same nonce/backend/start; active session/user/context; active membership; active clinic | CLINIC_BOUND | NO_CONTEXT/deny (row deleted then insert not performed) |
| NO_CONTEXT | `begin_public_context(clinic_id, nonce)` | active clinic; valid nonce | PUBLIC_CONTEXT | NO_CONTEXT |
| AUTHENTICATED_USER/CLINIC_BOUND/PUBLIC_CONTEXT | end/cleanup/teardown | nonce-bound match | NO_CONTEXT | retry; TTL expiry fallback |
| Any | expiry/revocation/invalid proof/ambiguity | detected | EXPIRED/REVOKED/INVALID_OR_AMBIGUOUS (effective deny) | fail closed |

### A5. Negative test requirements (proposal)

- Forged GUC after begin_* has no effect.
- Missing/invalid/expired proof denied.
- Wrong nonce / wrong backend binding denied.
- Clinic bind without prior user context denied.
- Clinic bind for inactive membership/clinic denied.
- After clinic bind, user-scoped operation behavior matches approved TRUSTED_USER contract (no silent NULL break).
- Public context cannot access user/staff-only tables.
- Rebind to different clinic requires fresh validation and cannot reuse stale user row.
- Expired/revoked/ambiguous rows deny.
- Cleanup removes only matching nonce/backend-bound rows.

---

## 2. Deliverable B — Context-minting trust contract

### B1. Current request path (confirmed)

| Step | Component | Evidence |
|---|---|---|
| 1. Authentication | `get_token_identity` verifies v2 bearer JWT via `decode_access_token`; rejects missing/invalid/missing-sub/missing-sid | `backend/app/api/deps.py:50-79` |
| 2. Proof receipt | `get_request_db` reads `cf_ctx` cookie; missing => 401 | `deps.py:95-106` |
| 3. Context mint request | App calls `SELECT app.begin_request_context(:sid,:raw,:nonce)` with verified JWT `sid`, raw cookie proof, generated nonce | `deps.py:123-137` |
| 4. DB proof validation | `begin_request_context` validates session active/unexpired, user active, stored context hash exists/unexpired, hashes `ctx:`+raw and compares to stored hash; deletes backend rows; inserts ledger row | `f0a7c3b91e46:85-178` |
| 5. Local cache/dual-write | App caches trusted context in session.info and sets GUC user id (legacy dual-write) | `deps.py:136-137`, `session.py` trusted context + set_user_context |
| 6. Clinic binding | `resolve_clinic` validates membership/profile/clinic status; calls `begin_clinic_context(p_clinic_id, p_nonce)` when trusted context exists; then caches/sets clinic GUC | `tenancy.py:197-207` |
| 7. DB clinic binding validation | `begin_clinic_context` requires existing user ledger row same nonce/backend/start, revalidates session/user/context, validates active membership/clinic, replaces row with `kind='clinic'` | `a20000000001:155-251` |
| 8. Public context | Public routes use public request/session path; DB function `begin_public_context` validates active clinic and inserts public row (separate role/path). | `f0a7c3b91e46:192-246`, `session.py` public session factory (inspected earlier) |

### B2. Trust boundary assessment

| Question | Current answer | Residual trust assumption / gap |
|---|---|---|
| Where does authentication happen? | App JWT verification (app layer). | App is trusted to verify token correctly. |
| How is authenticated identity established? | JWT `sub`/`sid` parsed in app. | DB does not independently verify JWT; it verifies session/context proof row. |
| What proof is sent to PostgreSQL? | Raw `cf_ctx` cookie value + session id + nonce. | Raw proof transits to DB function call; must not be logged. |
| Who validates proof? | PostgreSQL `begin_request_context` compares hash of raw proof to stored hash and checks session/user/context expiry. | Stronger than GUC-only, but still depends on app calling correct sid/proof pair and on secure proof storage/issuance. |
| Who creates trusted ledger row? | DB definer function `begin_request_context` / `begin_clinic_context` / `begin_public_context`. | Callable by granted roles (currently includes app/runtime/auth/platform as per grants). |
| How is clinic binding validated? | DB validates existing user ledger row + membership + active clinic. | Depends on trusted user row integrity and nonce continuity. |
| How are runtime callers prevented from minting arbitrary identities? | Partially: cannot mint without valid session/context proof hash; but roles granted EXECUTE can call begin_* functions. | **No separate `authz_issuer` DB role is evidenced.** Runtime-capable roles can invoke mint functions if they possess valid proof inputs. |
| Is separation of authentication/proof verification/context issuance/binding/consumption/RLS actually enforced? | **Partially.** DB verifies proof hash and binds ledger; RLS consumes trusted getters (for 4 policies) but many policies still consume legacy GUC. | Current architecture is not full issuer/consumer separation; it is "DB-validated proof mint + app-orchestrated calls + legacy dual-write". |

### B3. Safe alternatives (PROPOSAL — NOT APPROVED)

1. **Minimal (preferred for bounded rehearsal):** keep DB proof-validation model; restrict EXECUTE on mint/bind functions to minimal roles; remove app/runtime ability to call mint functions not needed; ensure runtime cannot call legacy setters; prove via grant matrix tests.
2. **Stronger:** introduce dedicated `authz_issuer` login/role used only by auth/context-mint service path; `app_runtime` gets consume-only (trusted getters) and not begin_* mint functions where feasible. Requires deployment/secret/role model change (owner decision).
3. **Do not accept:** app-provided user_id/GUC as authority. DB must validate proof/context or independently verifiable signed token (not currently implemented).

**Residual trust assumption (current):** application runtime that knows a valid session id + raw context proof can request context minting; PostgreSQL validates proof but does not independently authenticate the HTTP caller as "issuer service" beyond role grants.

---

## 3. Deliverable C — PostgreSQL privilege matrix (observed + proposed)

### C1. Confirmed function inventory (inspected)

| Schema | Signature | Owner | Definer/Invoker | search_path (confirmed) | PUBLIC EXECUTE (observed) | EXECUTE grants (observed) | Purpose | Mints/Binds/Consumes/Other | Post-cutover intended (PROPOSAL — NOT APPROVED) | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| app | `current_user_id()` | clinicflow_test_admin (G2 S-01) | Invoker SQL | not set | YES | PUBLIC only effective | Legacy user GUC getter | Consumes caller-set GUC | Revoke PUBLIC; no runtime EXECUTE after cutover; retire/delegate only by approved migration | `a6fc060e752a`, S-01 |
| app | `current_clinic_id()` | clinicflow_test_admin (S-01) | Invoker SQL | not set | YES | PUBLIC only effective | Legacy clinic GUC getter | Consumes caller-set GUC | Same as above | `a6fc060e752a`, S-01 |
| app | `trusted_user_id()` | clinicflow_definer | SECURITY DEFINER SQL STABLE | `pg_catalog, public, app_private` | NO | app,runtime,auth,platform | Trusted user getter (kind=user) | Consumes ledger | Keep; explicit least-privilege grants only | `f0a7c3b91e46`, S-02 |
| app | `trusted_clinic_id()` | clinicflow_definer | SECURITY DEFINER SQL STABLE | `pg_catalog, public, app_private` | NO | app,runtime,auth,platform | Trusted clinic getter | Consumes ledger | Keep | `f0a7c3b91e46`, S-02 |
| app | `trusted_context_kind()` | clinicflow_definer | SECURITY DEFINER SQL STABLE | `pg_catalog, public, app_private` | NO | app,runtime,auth,platform,public | Trusted kind getter | Consumes ledger | Review public grant; keep minimal | `f0a7c3b91e46`, S-02 |
| app | `begin_request_context(uuid,text,text)` | clinicflow_definer | SECURITY DEFINER PLpgSQL | `pg_catalog, public, app_private` | NO | app,runtime,auth,platform | Proof-validated user-context mint | Mints | Restrict to minimal minting role(s) per approved model | `f0a7c3b91e46` |
| app | `begin_public_context(uuid,text)` | clinicflow_definer | SECURITY DEFINER PLpgSQL | `pg_catalog, public, app_private` | NO | app,runtime,auth,public | Public clinic context mint | Mints | Restrict; keep public only if required and safe | `f0a7c3b91e46` |
| app | `end_request_context()` | clinicflow_definer | SECURITY DEFINER SQL | `pg_catalog, public, app_private` | NO | app,runtime,auth,platform | Cleanup current backend row | Other/cleanup | Review; prefer nonce-bound cleanup path | `f0a7c3b91e46` |
| app | `begin_clinic_context(uuid,text)` | clinicflow_definer | SECURITY DEFINER PLpgSQL | `pg_catalog, public, app_private` | NO | app,runtime | Clinic bind | Binds | Restrict to runtime path needing clinic bind | `a20000000001` |
| app | `trusted_staff_clinic_id()` | clinicflow_definer | SECURITY DEFINER SQL STABLE | `pg_catalog, public` | NO | app,runtime | Staff clinic getter | Consumes ledger | Keep | `a20000000001` |
| app | `is_platform_admin()` | clinicflow_definer (head) | SECURITY DEFINER SQL STABLE | `pg_catalog, public` | not fully inspected here | not fully inspected here | Platform admin predicate | Consumes trusted_user_id | Keep definer/search_path; verify grants | `a21b00000001` |
| app | `is_active_clinic_admin(uuid)` | non-definer owner exception noted in G2 | SECURITY DEFINER SQL STABLE | `pg_catalog, public` | not fully inspected | not fully inspected | Clinic admin predicate | Consumes trusted_user_id | Align ownership/grants per decision | `a21a00000001`, G2 |
| app | `trusted_clinic_user_id()` | clinicflow_definer | SECURITY DEFINER SQL STABLE | `pg_catalog, public` | NO | GRANTEES (see migration) | Clinic-context user getter | Consumes ledger | Review use; depends on A3 decision | `b5c100000001` |
| app | `is_active_clinic_admin_for_clinic_context(uuid)` | clinicflow_definer (expected) | SECURITY DEFINER SQL STABLE | `pg_catalog, public` | not fully inspected | GRANTEES | Clinic admin in clinic context | Consumes trusted_clinic_user_id/staff_clinic | Review; not used by policies at head (Stage 2) | `b5c100000001` |
| app | `platform_set_clinic_status(uuid,text,text)` | definer (per Stage 4a) | SECURITY DEFINER PLpgSQL | `pg_catalog, public` | not fully inspected | not fully inspected | Platform clinic status mutation | Other privileged mutation; audit actor currently legacy | Replace actor source with trusted identity (A-01/F15) before cutover | `d9c2e4b17f60` |
| app | `end_public_contexts(...)` | N/A | N/A | N/A | N/A | N/A | Proposed cleanup | N/A | Not present/authorized (T-01 pending) | register T-01 |

### C2. Privilege observations / gaps

- `current_user_id/current_clinic_id`: PUBLIC EXECUTE confirmed (S-01). No explicit runtime grant; effective access via PUBLIC.
- Trusted functions: PUBLIC revoked, explicit grants confirmed in migrations/S-02.
- `begin_public_context` grants include `public` role — high-risk by design and must be reviewed with N-04/R-05.
- `trusted_context_kind()` grants include `public`.
- **UNKNOWN / needs catalog proof:** actual deployed grants/role memberships/default privileges; all overloaded signatures beyond inspected names; schema USAGE for all relevant roles; whether `authz_issuer` role exists (no evidence seen in inspected migrations).
- **Do not recommend blanket grants/revokes.** Any change requires exact matrix + owner approval + rehearsal.

---

## 4. Deliverable D — Safe rollback contract

### D1. Mandatory invariant

**Rollback must never establish or restore legacy caller-controlled GUC authorization as an accepted secure operating state.**

### D2. Existing downgrade risk (confirmed direction)

- Stage 2/Stage 1 register: reverse downgrade can restore prior policy/function definitions and GUC-based authorization (F-09). F-09 acceptance is pending.
- `a21a00000001` and `a21b00000001` contain downgrade bodies restoring legacy `current_user_id()` usage for helper functions (confirmed in migration text).
- Therefore **existing downgrade paths are unsafe as secure steady-state recovery** and must be treated as emergency-only historical behavior, not accepted secure rollback target.

### D3. Disposable-environment recovery contract (PROPOSAL — NOT APPROVED)

| Scenario | Required action | Forbidden action |
|---|---|---|
| Before rehearsal | Take reproducible baseline: migration head, schema/catalog snapshot, seed snapshot or deterministic recreate script | Starting without baseline identity |
| Migration failure | Stop; preserve logs/catalog; destroy/recreate disposable DB from baseline; do not continue on partial state | "Fix forward" ad hoc in dirty DB |
| Partial migration | Treat DB as tainted; recreate from baseline | Assuming partial is safe |
| Failed verification | Mark slice FAIL/BLOCKED; preserve evidence; recreate baseline | Waiving failures |
| Reverse migration requested | Only on disposable DB if owner accepted F-09 rehearsal risk; otherwise recreate baseline | Using downgrade as production-like safe state |
| Database destruction/recreation | Preferred recovery for disposable rehearsal | Manual hotfix on unknown state |
| Evidence preservation | Copy logs, catalog dumps, hashes, test outputs before destroy/recreate | Destroying evidence |
| Verification before next rehearsal | Reconfirm identity, head, roles, RLS/policy counts, clean baseline | Reusing tainted environment |
| Production rollback | Separate plan: forward-fix or controlled restore to known-good secure baseline; never restore insecure GUC authority as accepted steady state | Applying disposable downgrade assumptions to production |

### D4. Owner decision required

Owner must explicitly accept (or reject) a **disposable-only** recovery procedure: "If rehearsal fails, disposable DB is destroyed/recreated from known baseline; reverse downgrade that restores GUC authority is not an accepted secure steady state and is not used except optionally in isolated disposable forensics with explicit F-09 risk acceptance." 

---

## 5. Deliverable E — Object-level G2 baseline

### E1. Observed baseline (evidence)

| Item | Observed | Evidence |
|---|---|---|
| Migration head | `b5c100000001` | G2 E-01 |
| Historical checkpoint | `d2e4f7a1b903` | G2 report / D1 correction note |
| Public relations listed | 29 | G2 E-02 |
| RLS enabled | 28 (`alembic_version` off) | G2 E-02 |
| FORCE RLS | 0 | G2 E-02 |
| Policies | 33 | G2 E-03/E-04 |
| `alembic_version` RLS disabled | Yes | G2 E-02 |

### E2. Inventory limitations (cannot be fully exact from inspected files)

- Full relation-by-relation list with tenant scope was not reconstructed in this pass (would require reading migrations/models and/or catalog). G2 report gives counts and key names (`availability_impacts`, `notification_reads`, `alembic_version`).
- Full policy USING/WITH CHECK inventory exists partially in Stage 0 S-03/S-07 and Stage 2 reconstruction; this task did not re-extract every expression text from DB.
- Role attributes/memberships/privileges were observed at high level in G2 report (E-05..E-12), not fully re-tabulated per function signature.

### E3. Minimum expected-object inventory (proposal for reconciliation — NOT APPROVED)

**Relations (minimum known set):** 29 public relations total; 28 tenant/app relations RLS enabled; `alembic_version` RLS off. Known RLS-on tenant relations include those in Stage 2 inventory (clinics, branches, settings, counters, doctors, patients, services, schedules, doctor_services, schedule_exceptions, appointments, appointment_status_history, invoices, invoice_items, payments, refunds, queue_entries, notification_outbox, notifications, clinic_memberships, audit_logs, idempotency_keys, availability_impacts, notification_reads, users/auth_sessions/auth_tokens as applicable) — **exact full list requires catalog extraction**.

**Policies (33):** 26 base tenant policies + split membership (4) + availability_impacts + notification_reads + 2 auth-worker outbox policies = 33 (G2 reconciliation). Full name/command/role/USING/WITH CHECK inventory must be extracted from reconciled disposable DB catalog for OWN-02 numeric precision.

**Roles/privileges:** `clinicflow_app` NOLOGIN; `clinicflow_rls_runtime` NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS LOGIN; `clinicflow_definer` NOLOGIN BYPASSRLS (per Stage 2/G2); `clinicflow_public` NOLOGIN/login? (migration states role for public) with schema USAGE and limited function grants; auth/platform/worker roles as observed. Exact attributes/EXECUTE matrix requires catalog.

### E4. State distinctions

| State | Meaning |
|---|---|
| Current observed state | G2 baseline evidence on disposable test DB: head b5c100000001, 33 policies, 28 RLS-on/0 forced. |
| Historical checkpoint | `d2e4f7a1b903` (G2-01 comparison used old expected). |
| Proposed expected baseline | **PROPOSAL — NOT APPROVED:** use observed numeric baseline above as expected-set candidate for OWN-02 precision. |
| Owner-approved expected baseline | Only what OWN-02 actually states: "authoritative G2 expected evidence set..." approved at high level; numeric list not explicitly recorded. **Not fully approved as numbers.** |

---

## 6. Deliverable F — G2 test specification (G2-01..G2-20)

N7 a-o case definitions: **NOT FOUND** in inspected G2 report/runbook/Stage 2/Stage 0 excerpts. They must be sourced from the original N7 test spec before execution; do not invent.

| G2 | Security property | Preconditions | Required role/env | Positive test | Negative test | Forgery/cross-tenant case | Expected DB behavior | Expected HTTP/app behavior | Evidence artifact | PASS | FAIL | BLOCKED/NOT RUN | Dependencies | Execution authorized? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G2-01 | Migration head matches approved baseline | Disposable DB, migrations applied | DB admin/read-only catalog | `alembic current` shows approved head | head differs | N/A | catalog/version row matches | N/A | command output + hash | exact head match | mismatch/missing | env/spec unresolved | OWN-02 precision, env | No |
| G2-02 | Policy inventory matches approved baseline | Disposable DB | catalog role | policy list/count equals approved | extra/missing/mismatched policy | N/A | pg_policies exact match | N/A | pg_policies dump/hash | exact approved set | mismatch | unresolved expected set | OWN-02 precision | No |
| G2-03 | RLS/FORCE flags match baseline | Disposable DB | catalog role | 28 RLS on, 0 force, alembic_version off | wrong flags | N/A | pg_class flags match | N/A | pg_class dump | exact match | mismatch | unresolved expected set | OWN-02 | No |
| G2-04 | Role/grant/EXECUTE least privilege | Disposable DB | catalog role | allowed grants exist | PUBLIC/extra EXECUTE present or required grant missing | unauthorized role EXECUTE attempt | has_function_privilege denies unauthorized | N/A | ACL matrix | matches approved matrix | unsafe/missing grant | grant matrix unresolved | grant matrix, ANCHOR-6 | No |
| G2-05 | Context proof validation | Disposable DB + app | runtime/app test role | valid proof/context binds row | missing/invalid/expired proof rejected | forged proof hash/raw | no valid ledger row minted | 401/deny | test transcript | valid accepted; invalid rejected | invalid accepted | env/app wiring unresolved | S2 env | No |
| G2-06 | No caller-set GUC authority | Disposable DB + app | runtime | trusted context only works | set_config GUC alone does not authorize | forged GUC | RLS denies with GUC only | 403/empty/deny | SQL+app transcript | GUC-only denied | GUC-only grants access | cutover incomplete | S3 | No |
| G2-07 | Forged clinic GUC cross-tenant deny | Disposable DB | runtime | own clinic visible with valid context | forged clinic GUC cannot read other clinic | cross-tenant by GUC | 0 rows/no write | 404/empty/403 | DB transcript | no cross-tenant access | any leak | cutover incomplete | S3-POL-A/B | No |
| G2-08 | Forged clinic/session mismatch deny | Disposable DB | runtime | valid context works | mismatch denied | stale/wrong session+clinic | deny | deny | transcript | denied | accepted | cutover incomplete | S3 | No |
| G2-09 | N7 forgery matrix / actor provenance | Disposable DB/app | runtime/platform | authorized case passes | forgery cases denied | N7 a-o (definitions missing - must source) | deny/no mutation | 401/403/42501 | DB+HTTP transcript | all defined cases pass | any forgery passes | N7 defs missing / A-01/F15 unresolved | A-01,V-06/F15,V-11 | No |
| G2-10 | Cross-tenant table matrix | Disposable DB | runtime per tenant | same-tenant CRUD allowed by role | cross-tenant CRUD denied | tenant A vs B for every table | 0 rows/denied | 404/403 | matrix transcript | all tables pass | any leak | cutover incomplete | S3 | No |
| G2-11 | Patient-level isolation | Disposable DB/app | clinic/patient roles | same patient/clinic allowed | other patient/clinic denied | cross-patient within/Across clinic as defined | deny/no leak | deny | PT-HTTP/PT-DB transcript | defined invariants pass | any leak | O10/D4 semantics unresolved | D4,O10 | No |
| G2-12 | Revocation/stale invalidation | Disposable DB/app | runtime | fresh context works | revoked/stale denied | reuse revoked context | no row/use | 401/403 | transcript | stale denied | stale accepted | V-11 unresolved | V-11 | No |
| G2-13 | Pool/session reuse safety | Disposable DB/app | runtime pool | new request clean | no prior context bleed | reused backend/connection | no leaked ledger/GUC effect | no cross-user data | pool test transcript | no bleed | bleed | env/pool test missing | env spec | No |
| G2-14 | Concurrency/idempotency race | Disposable DB | runtime | one conflicting mutation wins | duplicate/replay conflict handled | concurrent same slot/idempotency key | one committed row | 200/201 + 409/replay | race transcript | single winner/no dup | duplicate | D5/WP1 unknown-commit unresolved | D5 | No |
| G2-15 | Error mapping/no leakage | Disposable DB/app | runtime/unauth | safe error returned | no secrets/SQL/proof leaked | forged input | no sensitive detail | sanitized response | logs/responses | no leakage | leakage | test harness | app | No |
| G2-16 | Restricted runtime boundaries | Disposable DB | runtime | allowed DML works | DDL/admin/role escalation blocked | CREATE ROLE/GRANT/BYPASSRLS attempts | permission denied | N/A/500 mapped safely | SQL transcript | blocked | succeeds | grant matrix unresolved | grant matrix | No |
| G2-17 | HTTP suite on cutover config | Disposable DB/app | app runtime | authorized flows pass | unauthorized flows fail | cross-tenant/forged context HTTP | deny | expected status codes | test artifact | required cases pass | security case fails | app/env not ready | S2/S3 | No |
| G2-18 | CI mandatory suites | CI/disposable | CI runner | all mandatory suites run/pass | skip/xfail/missing fails gate | N/A | N/A | CI fail on gap | CI logs | complete pass | missing/skip/fail | CI not configured for gate | CI harness | No |
| G2-19 | Evidence integrity/retention | evidence store | operator/reviewer | index+hash+timestamps complete | missing/tampered artifact | N/A | N/A | N/A | INDEX.md + hashes | complete verifiable chain | missing evidence | ANCHOR unresolved | ANCHOR/OWN-11 | No |
| G2-20 | Patient residual risk disposition | owner decision | owner/reviewer | risk accepted/mitigated with evidence | unresolved | cross-patient scenario per O10 | N/A | N/A | decision+tests | explicit closure evidence | unresolved | O10 blocked | O10 | No |

---

## 7. Consistency review (OWN/D/V/F/ANCHOR/Stage-2)

| Finding ID | Description | Source | Security impact | Required resolution | Owner decision required? | Affected slice | Status |
|---|---|---|---|---|---|---|---|
| FND-01 | `trusted_user_id()` is kind='user' only but clinic bind inserts kind='clinic' row, NULLing user identity after bind. | `f0a7c3b91e46:254-267`, `a20000000001:228-249`, Stage 2 C.7 | High: breaks user-scoped policies or forces unsafe workaround | Define/approve TRUSTED_USER continuity contract | Yes | S3-POL-B,S3-POL-A | Open |
| FND-02 | `platform_set_clinic_status` uses trusted admin gate but legacy GUC for audit actor. | `d9c2e4b17f60:555`, `a21b00000001` | High: actor provenance forgery/misattribution risk | A-01/F15 actor contract + function rewrite | Yes | S3-POL-C | Open |
| FND-03 | No evidenced `authz_issuer` DB role; begin_* EXECUTE grants include broad app/runtime/auth/platform roles. | `f0a7c3b91e46` grants | High: mint/consume separation weaker than target | Role model decision + grant matrix | Yes | S2-S4 | Open |
| FND-04 | Legacy getters PUBLIC EXECUTE and caller-settable. | `a6fc060e752a`, S-01/S-13 | Critical: caller-controlled GUC authority | Cutover + revoke per approved matrix | Yes | S3,S4 | Open |
| FND-05 | G2 expected numeric baseline not explicitly recorded in OWN-02 text. | OWN-02, G2 report | Medium: evidence dispute risk | Record numeric precision addendum | Yes | S2,S5 | Open |
| FND-06 | F-09 downgrade restores GUC-based authorization. | register F-09, downgrade bodies in migrations | High: unsafe recovery state | Disposable recreate-first rule; explicit F-09 acceptance | Yes | S2-S4 | Open |
| FND-07 | N7 a-o case definitions not found in inspected docs. | G2 report reference only | Medium: unverifiable test completeness | Source N7 spec | No (evidence gap) | S5 | Missing evidence |
| FND-08 | N-02 rehearsal exception not formally recorded in 2026-12-25 addendum. | register N-02, closure package OWN-04 | Medium: scope ambiguity | Owner addendum | Yes | S2-S4 | Open |
| FND-09 | D4/V-04/N-04-R-05/F-11 unresolved. | register/Stage 2 | High: policy semantics/public/worker/audit ambiguity | Owner decisions | Yes | S3,S5 | Open |
| FND-10 | V-11 technical closure open despite policy confirmation. | register V-11 | High: freshness/revocation not proven | Technical validation plan/evidence | Yes for policy change/no; design+evidence needed | S3-C,S5 | Open |

---

## 8. Stop-condition report

- **Source contradiction:** none found that invalidates the core claims; C.7 confirmed.
- **Exact signatures/privilege state:** partially established from migrations and Stage 0; deployed/catalog-complete privilege matrix remains incomplete.
- **Proof-validation boundary:** established (DB validates hash in `begin_request_context`).
- **N7 case definitions:** missing from inspected sources (gap reported).
- **Object inventory:** counts confirmed; full per-object/policy-text inventory not fully extracted.
- **New owner decisions required:** yes (see §7 and §13).

No assumptions were used to fill gaps.

---

## 9. Completion report

1. **Branch/HEAD/pre status:** `feature/clinicflow-security-architecture-preservation-1` / `541d8a7b239d28306f770fb52113f7b5b5425ec9`. Pre-status dirty with preserved pre-existing modified/untracked files; no cleanup.
2. **New document path:** `docs/security/CF_O12_S1_DESIGN_REV2_SECURITY_PRECISION_2026-12-25.md`
3. **Source files inspected:** owner decision/register/addendum; 3 prior O12 docs; Stage 0; Stage 2; Stage 2 verification; G2 report/runbook; `session.py`, `deps.py`, `tenancy.py`, `idempotency.py`; migrations listed in §0.
4. **Deliverables:** A-F completed as documentation proposals with evidence/gaps marked.
5. **Confirmed facts vs proposals:** Facts labeled CONFIRMED/DERIVED; new semantics labeled TECHNICAL PROPOSAL — NOT APPROVED.
6. **Contradictions/gaps:** see §7.
7. **Missing evidence:** N7 a-o definitions; deployed catalog; full policy text inventory; complete grant matrix from DB; `authz_issuer` role existence; production topology.
8. **Owner decisions required:** D3 boundary, D4, V-06/F15/A-01, V-11 closure path, N-04/R-05, F-09 acceptance, F-11, V-04, grant matrix, TRUSTED_USER semantics, OWN-02 numeric precision, env spec, N-02 rehearsal exception, ANCHORs, O10.
9. **G2 execution status:** NOT EXECUTED. NOT AUTHORIZED for this task.
10. **No implementation/DB/migration/grant/policy/role/function/test changes made.**

## 10. Final verdict

- **S1-DESIGN Revision-2 complete as documentation:** YES.
- **Architecture ready for implementation:** NO (mandatory prerequisites/owner decisions unresolved).
- **S2-REH authorized:** NO.
- **O12/G1/G2 closed:** NO (O12 UNRESOLVED, G1 NOT CLOSED, G2 OPEN).

**Completion of this task does not authorize any subsequent execution. Separate review and explicit authorization are mandatory.**
