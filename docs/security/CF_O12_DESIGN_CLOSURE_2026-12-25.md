# CF-O12 Design Closure (S1-DESIGN)

**Task:** CF-O12-PREREQ-RECON-2026-12-25-01 follow-on — S0-DEC + S1-DESIGN  
**Date:** 2026-12-25  
**Mode:** Documentation/design-closure only. No code, DB, migration, policy, role, grant, function, test, or infrastructure changes.  
**Implementation/rehearsal authorization:** NOT GRANTED.  
**Depends on:** `docs/security/CF_O12_DECISION_RECONCILIATION_2026-12-25.md` (S0-DEC), authoritative OWN-01..03/OWN-11 record and register addendum.

## 1. Executive status

- **S1-DESIGN status:** COMPLETE as a design-closure artifact (documentation only). It consolidates required invariants and unresolved design decisions; it does **not** approve implementation, rehearse migrations, or close gates.
- **Baseline truth:** O12 UNRESOLVED, G2 OPEN, G1 not closed, WP1/D7 not production-proven. OWN-01/03 authorize bounded disposable rehearsal/G2 verification in principle only; mandatory prerequisites remain unreconciled.
- **Design-closure verdict:** No slice may move to implementation/execution until its prerequisite rows in S0-DEC are satisfied and separately authorized.

## 2. A. Trust and identity boundary

### A1. Authoritative actor provenance (target design)

| Context | Authoritative identity source (target) | Current confirmed state | Required closure |
|---|---|---|---|
| Authenticated tenant request | Proof-bound ledger row created by `begin_request_context` (session/user/context hash/expiry validated), then trusted getters (`trusted_user_id`, clinic binding via `begin_clinic_context`). | Implemented partially as dual-write: request/platform deps validate cf_ctx proof and begin request context; GUCs still dual-written (`backend/app/db/session.py`, `backend/app/api/deps.py`, `backend/app/services/tenancy.py`). | Remove legacy GUC authority from policies/functions after cutover; prove no caller-set GUC path authorizes. |
| Platform action | Same validated trusted identity used for platform-admin authorization; audit actor must equal that identity (F15/A-01). | `is_platform_admin()` head body is trusted (`trusted_user_id()`), but `platform_set_clinic_status` writes `app.current_user_id()` as `actor_user_id` (legacy attribution path). | V-06/F15 implementation spec + A-01 enforcement/mismatch/rejection audit. |
| Public booking/request | `begin_public_context` binds active clinic for public kind; no user identity. | Public context function exists in design/source history; public-write policy decision unresolved (N-04/R-05). | N-04/R-05 decision; explicit public allowlist; no staff/user privilege inheritance. |
| Worker/background job | No tenant worker trusted context enabled; fail-closed. | Tenant worker disabled/fail-closed by design intent; auth-worker outbox policies are separate/no identity getter. | F-11 owner boundary acceptance/deferral; no GUC workaround. |

### A2. Tenant/clinic identity binding

- **Invariant:** Clinic scope is authoritative only from trusted clinic binding (`begin_clinic_context`) that revalidates existing user context + active membership + active clinic.
- **Current risk:** 27/33 policies still depend on legacy getters (Stage 0 S-03/S-06); clinic/user GUCs still dual-written.
- **Design rule:** Policies/functions must use trusted getters/helpers only (`trusted_staff_clinic_id()`, trusted user helper, trusted context kind). No policy may accept caller-set `current_setting('app.current_*')` as authority.

### A3. `TRUSTED_USER()` kind continuity (C.7)

- **Confirmed fact:** `begin_clinic_context` deletes `kind='user'` row and inserts `kind='clinic'`; `trusted_user_id()` returns only for `kind='user'`. Therefore user-only predicates become NULL after clinic binding (derived fail-closed/continuity risk). 
- **Design closure requirement:** define one explicit identity expression/helper for user-scoped predicates that is valid where required across `user` and `clinic` trusted contexts, but never for `public`.
- **PROPOSAL — NOT APPROVED:** `TRUSTED_USER()` (or equivalent inline expression) returns `user_id` for unexpired backend-bound row where `kind IN ('user','clinic') AND user_id IS NOT NULL`; else NULL. `trusted_user_id()` may remain user-kind-only for session/token isolation if required.
- **Fail-closed rules:** missing/expired/ambiguous row => NULL/no match; public kind => NULL; never fallback to GUC.

### A4. Forged/missing/mismatched/stale/revoked context behavior

| Condition | Required behavior | Evidence needed |
|---|---|---|
| Missing context/proof | Deny before protected data access | 401/403/42501 mapping tests; no rows returned/mutated |
| Forged GUC value | Ignored; no authorization effect | N3/N4/G2-06/07/08/09 negative tests |
| Mismatched JWT subject / ledger identity / platform-admin identity / audit actor | Deny fail-closed; no state change; rejection audit | A-01 mapping/tests |
| Stale/revoked/expired context | Deny on next operation; no reuse | V-11 tests, revocation tests G2-12 |
| Ambiguous ledger row | Reject as ambiguous | V-11 technical closure/tests |
| Cleanup failure | Bounded TTL fallback; no leak across request/backend | fault-injection test |

### A5. V-06/F15/A-01/V-11/ANCHOR dependencies

- V-06/F15: actor provenance cutover blocked until A-01 enforcement and V-11 technical closure are specified/validated for affected paths.
- A-01: policy approved; enforcement/mismatch mapping/rejection audit unresolved.
- V-11: policy confirmed; technical closure unresolved (freshness/invalidation/ambiguity handling evidence missing).
- ANCHOR: ANCHOR-2 narrow approval only; ANCHOR-1/3/4/5/6/7 unresolved/blocked for evidence/closure chain.

## 3. B. PostgreSQL authorization boundary

### B1. Trusted context as sole intended RLS authority

- **Target:** every protected RLS policy/function decision derives from trusted ledger context primitives only; no caller-controlled GUC. 
- **Current:** 27 legacy-dependent policies + 1 definer function body (`platform_set_clinic_status` audit actor) use legacy getter/GUC path (Stage 0). 4 policies already trusted. 2 auth-worker policies are worker-scope.

### B2. Legacy GUC retirement boundary

- **In scope for O12 cutover (candidate):** legacy getter dependence in inventoried 27 policies and `platform_set_clinic_status` actor expression (subject to A-01/F15), plus PUBLIC EXECUTE revoke/grant alignment per approved matrix.
- **Out of scope unless separately decided:** FORCE RLS, unrelated schema, worker enablement, public path redesign beyond decision, T-02/T-03, B-02 snapshots, V-04 Option B audit writer migration.
- **Retirement rule:** do not revoke PUBLIC/legacy grants until dependent policies/functions/callers are migrated and grant matrix approved.

### B3. Function ownership / SECURITY DEFINER implications

| Function area | Design requirement | Status |
|---|---|---|
| Legacy getters (`current_user_id/current_clinic_id`) | Invoker/legacy; remove as authority; revoke PUBLIC only after approved replacement. | Confirmed caller-settable; PUBLIC EXECUTE observed (Stage 0 S-01/S-13). |
| Trusted getters/begin/end context | SECURITY DEFINER, pinned search_path, least-privilege explicit grants, no PUBLIC. | Confirmed (Stage 0 S-02/S-15). |
| `is_active_clinic_admin`/`is_platform_admin` | Trusted identity source in head upgrade bodies; ownership/definer alignment must be verified before cutover. | Head trusted bodies confirmed; ownership exceptions noted in G2/Stage 2. |
| `platform_set_clinic_status` | Definer function; authorization trusted but audit actor currently legacy GUC - must be redesigned under V-06/F15/A-01. | Unresolved. |
| `guard_user_security_columns` | Separate transaction-local guard GUC; not identity getter. | Not O12 identity source. |

### B4. Intended post-revocation EXECUTE grant matrix (PROPOSAL — NOT APPROVED)

| Function | PUBLIC | clinicflow_app/runtime | clinicflow_auth | clinicflow_platform | clinicflow_auth_worker | clinicflow_public | definer/owner |
|---|---:|---:|---:|---:|---:|---:|---:|
| `app.current_user_id()` | NO | NO (after full cutover) | NO | NO | NO | NO | owner only if retained |
| `app.current_clinic_id()` | NO | NO | NO | NO | NO | NO | owner only if retained |
| `trusted_user_id()` / `trusted_clinic_id()` / `trusted_context_kind()` / `trusted_staff_clinic_id()` | NO | YES (as needed) | YES (as needed) | YES (as needed) | NO unless proven needed | NO | definer/owner |
| `begin_request_context` / `end_request_context(s)` | NO | YES (runtime path) | YES if auth path requires | YES if platform path requires | NO | NO | definer/owner |
| `begin_clinic_context` | NO | YES | NO | NO | NO | NO | definer/owner |
| `begin_public_context` / public cleanup | NO | as needed | NO | NO | NO | only if explicitly required and approved | definer/owner |
| `is_platform_admin` / `is_active_clinic_admin*` | NO | YES as needed | NO | YES as needed | NO | NO | definer/owner |

*This matrix is a design proposal only. Actual grants/revokes require owner approval and disposable-DB rehearsal evidence.*

### B5. `authz_issuer` mint-only / `app_runtime` execute-only boundary

- **Design target:** authorization issuance (context mint/bind) separated from runtime policy consumption; runtime roles execute only explicitly granted functions and cannot mint arbitrary trusted context.
- **Current repo reality:** request/platform services call begin_* context functions through app DB roles; no separate deployed `authz_issuer` role model is evidenced in this reconciliation. Therefore this boundary is **UNRESOLVED design target**, not implemented fact.
- **Closure needed:** role model decision + migration + grant matrix + tests proving runtime cannot self-mint unauthorized context.

## 4. C. Tenant and clinic lifecycle

### C1. Cross-clinic isolation
- Every tenant-scoped table policy must bind to trusted clinic identity (staff clinic context) and deny missing/NULL context.
- Cross-clinic matrix required for all tenant tables/roles before closure.

### C2. Suspended-clinic behavior (D4 unresolved)
- Must be explicitly decided. **PROPOSAL — NOT APPROVED:** suspended clinic blocks staff/public/patient operational access; admin recovery read/write only if owner explicitly approves. Default deny.

### C3. Public booking / public-write decisions
- N-04/R-05 unresolved. Candidate boundary: public routes may only use public context + explicitly enumerated operations; no staff-level policy reuse without DB-enforced union predicate decision.
- Public kind must never satisfy staff/user identity helpers.

### C4. Worker/background-job identity boundaries
- Tenant worker remains disabled/fail-closed until separate trusted-worker design approved (F-11). No GUC workaround.
- Auth-worker outbox policies remain separate and unchanged.

### C5. Audit-event boundaries
- Audit events for protected actions must record trusted actor identity, clinic/tenant scope, operation, timestamp/request id, and denial reason class where applicable.
- No raw proof/token/secret logging. A-01 mismatch/rejection audit semantics pending.

## 5. D. Transaction and booking correctness

### D1. Idempotency
- Scope key + idempotency key + payload hash required for mutating booking/payment/public flows.
- Same key + same payload => replay same outcome/response.
- Same key + different payload => 409 conflict (or explicit contract), no side effects.

### D2. Unknown-commit reconciliation
- Any timeout/ambiguous commit path returns/records `UNRESOLVED_UNKNOWN` (or equivalent) and requires reconciliation lookup by idempotency key/transaction record before success claim.
- No silent double-booking.

### D3. Lease/fencing through COMMIT
- **Design target only:** any future claim/lease/fencing token must be validated at write/commit boundary and invalidated atomically. WP1 I1/D4/D7 are not proven/implemented.
- For current rehearsal scope, do not claim fencing/HA durability.

### D4. Required outcomes
- `CONFIRMED_COMMITTED` — DB commit verified.
- `CONFIRMED_ABORTED` — transaction rolled back/no durable side effect.
- `UNRESOLVED_UNKNOWN` — commit/outcome ambiguous; reconciliation required.

### D5. Rollback behavior / insecure-model restoration
- Rehearsal rollback uses strict reverse downgrade on disposable DB only.
- F-09 owner risk acceptance pending: reverse downgrade may restore GUC-based authorization as controlled recovery path. This is acceptable only if explicitly accepted for disposable rehearsal and never used as production steady state.
- Rollback must be DB-first, snapshot/reset capable, and evidenced.

## 6. E. G2 acceptance mapping (G2-01..G2-20)

No item is marked passed. Execution is authorized in principle only by OWN-03 on reconciled disposable PostgreSQL env after prerequisite reconciliation; this task executes none.

| G2 | Security property | Preconditions / env | Positive / negative expectations | Evidence artifact | Dependencies/blockers | Objective pass/fail criteria | Execution currently authorized? |
|---|---|---|---|---|---|---|---|
| G2-01 | Migration head matches approved expected set | Disposable PG; migrations applied; OWN-02 numeric precision recorded | Positive: alembic head == `b5c100000001` (historical checkpoint `d2e4f7a1b903` noted). Negative: unexpected head/divergence fails. | `alembic current` transcript, SHA-256/timestamp | OWN-02 precision, env spec | PASS only on exact approved expected head; else FAIL. Missing evidence != PASS. | No (reconciliation incomplete). |
| G2-02 | Policy inventory/count matches approved set | Disposable PG | Positive: 33 policies and expected names/roles/cmds match approved inventory. Negative: missing/extra policy fails. | `pg_policies` query output + hash | OWN-02 precision, S3 policy scope | PASS on exact approved set; FAIL/PARTIAL otherwise. | No. |
| G2-03 | RLS enabled/forced flags match approved set | Disposable PG | Positive: 28 RLS-enabled relations, 0 forced, `alembic_version` RLS off. Negative: unexpected flag/object fails. | `pg_class` output + hash | OWN-02 precision | PASS on exact expected flags; FAIL otherwise. | No. |
| G2-04 | Roles/grants/EXECUTE boundaries least-privilege; no unsafe PUBLIC | Disposable PG, grant matrix approved | Positive: intended roles/grants only. Negative: PUBLIC/unauthorized EXECUTE or missing required grant fails. | role/ACL/EXECUTE matrix outputs | Grant matrix, ANCHOR-6 constraints | PASS when catalog matches approved matrix; else FAIL/PARTIAL. | No. |
| G2-05 | Proof/context validation enforces authentic context | Disposable PG + app harness | Positive: valid proof binds context. Negative: missing/invalid proof denied. | test transcript/logs | S2 env, app wiring | PASS all required cases; FAIL on any accept-invalid; NOT RUN if not executed. | No. |
| G2-06 | No caller-set GUC used as authority | Disposable+source/test | Positive: trusted context drives access. Negative: forged GUC has no effect. | code grep + runtime transcript | S3 cutover | PASS only with static+runtime proof. | No. |
| G2-07 | Forged clinic GUC cannot read/write cross-tenant | Disposable PG | Positive: own-tenant allowed where authorized. Negative: forged clinic GUC denied/no rows. | DB transcript | S3-POL-A/B | PASS no cross-tenant access; FAIL any leak. | No. |
| G2-08 | Forged clinic GUC denied for session-sensitive paths | Disposable PG | Negative: forged GUC/session mismatch denied. | DB transcript | S3 | PASS/FAIL. | No. |
| G2-09 | N7 forgery matrix (a-o) / actor provenance | Disposable PG/app | Negative: forged/missing/stale context denied; actor provenance correct. | DB+HTTP transcript | A-01/V-06/F15/V-11 | PASS all required cases; PARTIAL if incomplete. | No. |
| G2-10 | Cross-tenant table-by-table isolation | Disposable PG | Positive: same-tenant authorized access. Negative: other-tenant denied for all tenant tables. | CRUD matrix | S3 complete | PASS all tables/roles; FAIL any leak. | No. |
| G2-11 | Patient-level isolation | Disposable PG/app | Positive: authorized clinic/patient access. Negative: other clinic/patient denied. | PT-HTTP/PT-DB transcript | D4/O10 semantics | PASS/FAIL/BLOCKED per decision. | No. |
| G2-12 | Revocation/stale-context invalidation | Disposable PG/app | Positive: fresh context works. Negative: revoked/stale context denied. | N7l/N7m/HTTP transcript | V-11 technical closure | PASS only with fail-closed revocation evidence. | No. |
| G2-13 | Pool reuse/session reset safety | Disposable PG/pool test | Positive: clean context per request. Negative: no context bleed across reuse. | N7n/pool transcript | env spec, cleanup | PASS no bleed; FAIL any bleed. | No. |
| G2-14 | Concurrency/race safety | Disposable PG | Positive: one winner for conflicting mutation. Negative: no double commit. | race test transcript | D5/WP1 slice | PASS single durable winner; FAIL duplicates. | No. |
| G2-15 | Error mapping / no sensitive leakage | Disposable PG/app | Positive: safe errors. Negative: no token/proof/SQL/secret leak. | error/log capture | app behavior | PASS no leakage; FAIL any leak. | No. |
| G2-16 | Restricted runtime role boundaries | Disposable PG | Positive: allowed minimal ops succeed. Negative: forbidden DDL/admin/privilege escalation blocked. | ACL matrix + negative probes | grant matrix | PASS with matrix+probes; PARTIAL without probes. | No. |
| G2-17 | HTTP suite on cutover config | Disposable PG+app | Positive: authorized flows pass. Negative: unauthorized/forged denied. | CI/local artifact | S2/S3 wiring | PASS required suite; FAIL any security case. | No. |
| G2-18 | CI mandatory suites role-separated, no skip/xfail | CI/disposable | Positive: required suites run and pass. Negative: skip/xfail/missing suite fails gate. | CI artifact/log | test harness | PASS with complete mandatory evidence. | No. |
| G2-19 | Evidence retention/indexing/traceability | evidence store | Positive: hashes/timestamps/index present. Negative: missing artifact/tamper chain gap blocks closure. | `INDEX.md`, hashes, manifest | ANCHOR decisions, OWN-11 | PASS/PARTIAL/BLOCKED; missing evidence != PASS. | No. |
| G2-20 | Patient residual risk disposition | owner decision | Positive: accepted/mitigated with evidence. Negative: unresolved blocks closure. | owner decision + tests | O10/ANCHOR | BLOCKED until owner decision/evidence. | No. |

## 7. F. O12 slice dependency matrix

| Prerequisite | S0-DOC | S0-DEC | S1-DESIGN | S2-REH | S3-POL-A | S3-POL-B | S3-POL-C | S4-GRANT | S5-G2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OWN-11/02/01/03 recorded | Done | Required | Required | Required | Required | Required | Required | Required | Required |
| D3 rehearsal boundary precision | Ref | Must resolve | Must map | Blocks | Blocks | Blocks | Blocks | Blocks | Blocks |
| D4 suspended-clinic semantics | Ref | Must resolve | Must map | NA | NA/Review | Blocks | NA/Review | NA | Blocks cases |
| V-06/F15 actor cutover | Ref | Must resolve | Must map | NA | NA | NA | Blocks | Review | Blocks provenance cases |
| A-01 enforcement/mismatch/rejection audit | Ref | Must resolve | Must map | NA | NA | NA | Blocks | NA | Blocks provenance cases |
| V-11 technical closure | Ref | Must resolve | Must map | NA | Review | Review | Blocks | NA | Blocks freshness/revocation cases |
| N-04/R-05/F-14 public-write decision | Ref | Must resolve | Must map | NA | NA | NA | Blocks public path | NA | Blocks public cases |
| F-09 rollback risk acceptance (rehearsal) | Ref | Must resolve | Must map | Blocks | Blocks | Blocks | Blocks | Blocks | NA |
| F-11 worker boundary acceptance/deferral | Ref | Must resolve | Must map | NA | NA | NA | NA (exclude) | NA | Blocks worker-scope claims |
| V-04 audit boundary selection/deferral | Ref | Must resolve | Must map | NA | NA | NA | Blocks if audit writer touched | NA | Review |
| Post-revoke EXECUTE grant matrix | Ref | Must resolve | Must map | Review | Blocks revoke phase | Blocks revoke phase | Blocks revoke phase | Blocks | Blocks G2-04/16 |
| TRUSTED_USER() kind continuity spec | Ref | Must resolve | Must map | NA | Review | Blocks | Review | NA | Blocks continuity cases |
| Stage-2 condition closure | Ref | Must resolve | Must map | Blocks | Blocks | Blocks | Blocks | Blocks | Blocks |
| OWN-02 numeric G2 precision | Ref | Must resolve | Must map | Blocks baseline criteria | NA | NA | NA | NA | Blocks G2-01..04 criteria |
| Reconciled disposable env definition | Ref | Must resolve | Must map | Blocks | Blocks | Blocks | Blocks | Blocks | Blocks |
| ANCHOR-1/3/4/5/6/7 | Ref | Must resolve/defer | Must map | NA | NA | NA | NA | NA | Blocks G2-19/closure |
| N-02 rehearsal exception recorded | Ref | Must resolve | Must map | Blocks if not recorded | Blocks if not recorded | Blocks if not recorded | Blocks if not recorded | Blocks rollout | NA |
| O10/G2-20 residual | Ref | Must resolve/defer | Must map | NA | NA | NA | NA | NA | Blocks G2-20 |

### Slice readiness (current)

| Slice | Status | Exact conditions to change status |
|---|---|---|
| S0-DOC | **DONE** | None. |
| S0-DEC | **DONE (this doc set)** | Owner answers/decisions recorded for unresolved items. |
| S1-DESIGN | **DONE (this doc set)** | Owner approval of slice-specific design packets + condition closure. |
| S2-REH | **NO-GO** | D3 boundary precision, F-09 rehearsal acceptance, env spec, OWN-02 numeric precision, N-02 exception recorded, Stage-2 condition closure, separate execution authorization. |
| S3-POL-A | **NO-GO** | S2 ready + grant matrix + D3 inventory + rollback acceptance + continuity review + separate authorization. |
| S3-POL-B | **NO-GO** | S3-A prerequisites + D4 + TRUSTED_USER() spec/approval + continuity tests plan. |
| S3-POL-C | **NO-GO** | A-01/V-06/F15/V-11/N-04/R-05/V-04 decisions + actor contract + separate authorization. |
| S4-GRANT | **NO-GO** | S3 slices complete + approved grant matrix + rollback rehearsal + evidence. |
| S5-G2 | **NO-GO** | Reconciled env + approved criteria precision + executable slice deployed on disposable DB + evidence plan + separate execution run authorization/review. |

## 8. Security invariants (must remain explicit)

1. **No cross-clinic data access.** Enforced by trusted clinic binding + RLS + negative matrix. Conflict => BLOCKED.
2. **No forged user/clinic/actor/platform identity.** Caller GUCs not authority; A-01/F15 required. Conflict => BLOCKED.
3. **No reuse of stale/revoked authorization.** V-11 freshness/revocation required. Conflict => BLOCKED.
4. **Only explicitly intended DB functions executable by runtime roles.** Grant matrix required; no PUBLIC unsafe EXECUTE. Conflict => BLOCKED.
5. **No duplicate/inconsistent booking from retries/ambiguous outcomes.** Idempotency + unknown-commit reconciliation required. Conflict => BLOCKED.
6. **Rollback cannot restore insecure authorization model as steady state.** F-09 acceptance only for controlled disposable rehearsal; production requires safe rollback plan. Conflict => BLOCKED.
7. **Public/worker paths cannot bypass identity/authorization requirements.** N-04/R-05 and F-11 required. Conflict => BLOCKED.
8. **Audit evidence must reliably identify actor/operation.** A-01/V-06/F15 and log discipline required. Conflict => BLOCKED.

## 9. Stop conditions / conflicts

- No implementation may begin while D3 boundary, grant matrix, TRUSTED_USER() continuity, or A-01/F15 actor contract remain unresolved for the affected slice.
- Any request to treat OWN-01/03 as production or gate-closure approval conflicts with OWN-11 and register addendum: **BLOCKED**.
- Any doc/source conflict must be reported; no guessing.

## 10. Recommended next action

Documentation/owner-decision only: obtain owner answers for S0-DEC questions (especially D3 boundary, F-09 rehearsal acceptance, OWN-02 numeric precision, env spec, N-02 rehearsal exception, D4, N-04/R-05, grant matrix, TRUSTED_USER(), V-04 deferral/choice, A-01/V-11/F15 path). After decisions are recorded, prepare a separately reviewed S2-REH execution packet. **Do not start S2/S3/S4/S5.**

*End of S1-DESIGN.*
