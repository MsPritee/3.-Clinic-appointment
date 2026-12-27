# ClinicFlow — Post-Competitor Security Consolidation

**Date:** 2026-12-25  
**Mode:** Read-only assessment + documentation only. No code/schema/migration/RLS/grant/role/config changed. No tests run. No security gate closed. No commit/push.  
**Inputs read (required):** 8 docs under `docs/research/` (competitor + roadmap + final report); latest security decision registers/docs including `CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`, `CLINICFLOW_PHASE0_9U_OWNER_DECISION_REGISTER_AND_AUTHORIZATION_PREPARATION.md`, `CF_O12_STAGE0_EVIDENCE.md`, `CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md`, `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md`, `CF_SEC_1_C_G2_EVIDENCE_REPORT.md`, `CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md`, `CLINICFLOW_OVERALL_PROJECT_STATUS_AND_READINESS_AUDIT.md`, `WP1_REVISION5_ERRATA_SIX_NARROW_POSTGRESQL_CORRECTNESS_CLARIFICATIONS.md`.  
**Repo baseline (observed):** branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d` (git status dirty with pre-existing untracked/modified work preserved; `docs/research/` added by prior research task).

## 1. Executive summary

The competitor (Docterz) is commercially stronger but its security/isolation/correctness controls are publicly unverifiable. ClinicFlow must not copy it. ClinicFlow's blocker is **proof of security and transaction correctness**, not features.

**Current verified reality:** ClinicFlow has meaningful groundwork (RLS policies, role separation history, trusted-context ledger primitives, idempotency service, audit/rate-limit pieces) but remains **NOT PRODUCTION-SAFE / NOT READY**. G2 is OPEN (0 PASS / 3 FAIL / 3 PARTIAL / 1 BLOCKED / 13 NOT RUN). O12 is UNRESOLVED. WP1 D1-D7 / I1-A/B/C are not implemented/proven as an enforceable protected-write protocol. No owner authorization for O12/Phase 1 implementation is recorded.

**Shortest safe path:** owner decisions -> O12 trusted-context cutover (design-approved migration) -> G2 evidence closure -> WP1-protected booking/write invariants + idempotency/unknown-commit proof -> auth/abuse/object-level hardening -> staging/DR evidence -> limited pilot. Feature work is secondary.

## 2. Current verified security status (evidence snapshot)

| Area | Status | Evidence |
|---|---|---|
| G2 baseline evidence | OPEN / NOT CLOSED | `CF_SEC_1_C_G2_EVIDENCE_REPORT.md`: head `b5c100000001`, 29 public relations, 28 RLS-enabled, 0 forced, 33 policies, 0 PASS/3 FAIL/3 PARTIAL/1 BLOCKED/13 NOT RUN. |
| O12 legacy context trust | UNRESOLVED (design consolidation state 1 only) | O12 Stage-0: legacy getters caller-settable GUCs, PUBLIC EXECUTE risk/coordination constraint; 27 policies depended on legacy getters (historical stage-0 finding). Stage-2 design exists but not approved/implemented. |
| O12 implementation authorization | NOT AUTHORIZED | Stage-1 register: "Implementation status: NOT AUTHORIZED", D3/G2 scope/other decisions pending. |
| Trusted-context primitives in code | PARTIALLY IMPLEMENTED (dual-write) | `backend/app/db/session.py`: `begin_request_context`/`end_request_contexts` nonce-bound cleanup, trusted context cache, but also sets GUCs (`set_config` local). `backend/app/api/deps.py`: validates `cf_ctx` proof + `app.begin_request_context` before setting user context; dual-write. `backend/app/services/tenancy.py`: validates membership then sets clinic GUC and calls `app.begin_clinic_context` when trusted context exists. |
| RLS force | NOT ENABLED | G2 report: 0 forced RLS relations. |
| WP1 D1-D7/I1 | NOT PROVEN / PARTIAL | Master plan + WP1 errata: D1 partial, D2-D4/I1-A/B/C not proven, D5 partial, D6 not proven, D7 not found/unknown. |
| Idempotency | PARTIAL | `backend/app/services/idempotency.py` has scoped reservation/hash/replay for patient flow; `backend/app/services/booking.py` has booking idempotency scope/lock/store/mismatch handling. No full unknown-commit reconciliation model. |
| Appointment concurrency | PARTIAL / UNPROVEN | Booking code contains idempotency/advisory-lock patterns; no race/unknown-commit evidence run in this audit. |
| AuthN/AuthZ | PARTIAL | `get_token_identity` verifies v2 token, rejects missing/invalid; request/platform deps require context proof cookie and begin_request_context. Object-level/cross-tenant negative proof not run. |
| Rate limiting/abuse | PARTIAL | `RateLimitMiddleware` in codebase (master plan evidence), process-local; no distributed/per-sensitive-endpoint proof. |
| Production readiness | NO-GO | Overall status audit and master plan: not ready for Phase 1 implementation/G2 closure/production. |

## 3. Proposed vs approved vs implemented vs verified (control reality)

| Control | Proposed | Approved | Implemented in repo | Independently/runtime verified |
|---|---|---|---|---|
| O12 trusted-context cutover (remove legacy getter dependence) | Yes (Stage 0/1/2 docs) | No (D3 and related decisions pending) | Partial primitives only (ledger/begin/end/dual-write GUC) | No |
| G2 isolation closure | Yes (criteria in G2 report/runbook) | Criteria reconciliation pending owner acceptance | Evidence baseline captured only | No (0 PASS, 13 NOT RUN) |
| WP1 protected-write protocol (I1-A/B/C, D2-D4) | Yes (WP1/errata/master plan) | No | No binding/claim/consumption enforcement found | No |
| D5 idempotency/reconciliation | Partial design exists | No full owner decision set | Partial (patient/booking idempotency code) | No race/unknown-commit proof |
| D7 durability/HA/fencing | Conceptual only | No (provider/target unknown) | No | No |
| Auth context proof gate | Yes | Part of SR-02/O12 chain (not final closure) | Yes in deps (`AUTH_CONTEXT_REQUIRED`, begin_request_context) | Partial/static only |
| Legacy GUC removal | Proposed | No | No (dual-write remains) | No |
| FORCE RLS | Proposed | No | No (0 forced) | No |

## 4. Consolidated matrix (required)

Status vocabulary: `VERIFIED` (code/doc evidence seen), `PARTIAL`, `NOT PROVEN`, `BLOCKED`, `UNKNOWN`.

| Finding area | Existing authoritative finding ID(s) | Current status | Actual implementation evidence | Missing evidence | Dependencies | Severity | Recommended resolution | Verification method | Acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|---|
| O12 trusted-context boundary | CF-O12-001/002/003/004; O12 S-01..S-16; Stage-1 F-01..F-14/R/N/T/B/V/A-01; WP-02 | NOT PROVEN / PARTIAL (UNRESOLVED) | `session.py` implements ledger context begin/end + nonce cleanup + GUC dual-write; `deps.py` requires `cf_ctx` + `begin_request_context` before user GUC; `tenancy.py` calls `begin_clinic_context` after membership checks. Legacy GUC setters still present by design (dual-write). | No proof legacy getters/policies are fully cut over; no negative forged-GUC runtime proof; no deployed DB catalog proof. | D3 O12 resolution, G2 scope, N-02 readiness infra, V-06/F15, A-01 enforcement, owner decisions. | Critical | Complete owner decisions; implement approved Stage-2 cutover: trusted-only policy/function path, explicit grants, safe legacy getter retirement sequence, no dual-write ambiguity. | Disposable DB migration rehearsal + G2-05/06/07/08/09/16 + policy/function catalog diff + HTTP authz tests. | All tenant policies/functions use trusted context; caller-set GUC cannot authorize data; legacy getter risk removed or provably harmless; evidence archived. |
| G1 authorization correctness | CF-WP1-003/004/008/009/010; WP1 G1; SR-02/Phase1 register items | NOT PROVEN / OPEN | Role-aware deps and membership checks in `deps.py`/`tenancy.py`; definer/RLS groundwork exists in migrations (per docs). No WP1 binding/claim enforcement in app path. | No end-to-end proof every protected write is authorized by trustworthy DB-enforced gate. | O12, WP1 design, D2-D4. | Critical | Define authoritative protected-write gate: trusted identity + membership/policy + atomic claim/binding where required. | Negative authz tests (role/object/tenant), DB-role bypass tests. | No protected write commits without authorized gate; failures fail closed. |
| G2 database isolation | CF-G2-001/002/003/004; G2-01..20 | OPEN / NOT PROVEN | G2 baseline evidence exists; RLS enabled 28 relations, 33 policies, 0 forced. | G2-05..20 not run; criteria reconciliation (head/count set) owner acceptance pending; no live deployed proof. | O12, disposable env, owner criteria acceptance. | Critical | Reconcile criteria, run full G2 suite, fix failures with approved migrations only. | G2 runbook execution, catalog snapshots, negative cross-tenant transcripts. | G2 criteria pass/accepted with evidence; no unresolved tenant leak. |
| WP1 protected-write protocol | CF-WP1-001..010; WP1 E1-E6 | NOT PROVEN | No `authz` binding/grant/mark_done mechanism in inspected app code; normal service writes/ORM flows. | No binding authority, atomic claim, consumption enforcement, or complete write-path inventory. | O12, D1-D5 decisions, schema design approval. | Critical | Approve minimal WP1 design for high-risk writes (booking/billing/membership/admin) first; implement after authorization. | Design review + migration rehearsal + race/replay tests. | Protected writes require valid binding/claim and consume once atomically. |
| D1 trusted transaction identity | CF-CTX-001, CF-WP1-001, O12 S-07 | PARTIAL | Trusted ledger/context functions used; but dual-write to GUCs remains; legacy getters still part of historical surface. | Proof all policies/functions use trusted getters only. | O12 cutover. | High | Finish trusted-only migration. | Catalog/function/policy grep + forgery tests. | Trusted identity sole source for RLS decisions. |
| D2 authoritative business write path | CF-WP1-002 | NOT PROVEN | Mixed routes/services/ORM/definer patterns (e.g. booking service, appointments API). | Inventory and enforcement of allowed write paths. | WP1 design. | High | Map and constrain protected writes to approved services/definers. | Privilege matrix + static audit. | No unauthorized direct write path. |
| D3 authoritative allow/deny gate | CF-WP1-003, G1 | NOT PROVEN | RLS + service checks exist. | Completeness proof. | D1/D2/O12. | Critical | DB-enforced gate + service checks. | Deny tests. | All protected actions have authoritative gate. |
| D4 atomic claim-before-write | CF-WP1-004 | NOT PROVEN | No claim primitive. | Design/implementation evidence. | D1-D3/D5. | Critical | Add claim-before-write for protected operations. | Concurrency tests. | No write without atomic claim. |
| D5 idempotency/duplicate prevention | CF-WP1-005, CF-TXN-001 | PARTIAL | `idempotency.py` (reserve/hash/replay/conflict) for patient; `booking.py` has scope/key/lock/store/mismatch. | Coverage across all protected writes; payload-hash rules everywhere; unknown-commit reconciliation. | D2/D4. | High | Standardize idempotency contract (scope/key/hash/TTL/response) for all mutating endpoints. | Retry/race/timeout tests. | Same key+same payload replays; different payload conflicts; no duplicate commit. |
| D6 audit completeness | CF-WP1-006, CF-LOG-001 | NOT PROVEN | Audit table/writer and some audit logging exist (master plan). | Coverage/tamper/actor integrity proof. | D1. | Medium | Audit sensitive actions with trusted actor/tenant/request id. | Audit assertions. | Required events recorded and attributable. |
| D7 durability acknowledgement | CF-WP1-007, CF-TXN-001/002/003, G1/G2 WP1 gaps | NOT FOUND / UNKNOWN | No D7 ack mechanism/HA/fencing/recovery code. Dev compose uses `postgres:17-alpine`; production unknown. | Provider/PG target/topology/HA/fencing/backup-restore evidence. | Owner/ops evidence. | Critical | Obtain deployment facts; define D7 contract/fencing/failover/restore. | DR/failover drills. | Authoritative durability/fencing proven. |
| I1 authorization & transaction binding | CF-WP1-008/009/010; WP1 I1-A/B/C | NOT PROVEN | No binding table/trigger/consume path observed. | All I1 invariants. | WP1 approval. | Critical | Minimal binding model for protected writes; fail closed. | DB invariant tests. | Invalid/stale/replayed binding cannot commit write. |
| Appointment concurrency | CF-WP1-004/005/007; booking flow | PARTIAL / UNPROVEN | Booking service has advisory lock/idempotency row store; appointments pass idempotency key. | Parallel race proof; DB uniqueness constraints for slots/appointments; timeout behavior. | D4/D5/O12. | Critical | Add/verify DB uniqueness constraints + tx-safe claim; define conflict response. | Concurrent booking tests (same slot/doctor/time). | Exactly one successful commit for conflicting slot claims. |
| Idempotency (system-wide) | CF-WP1-005 | PARTIAL | Present in patient/booking paths. | Endpoint coverage matrix; public/booking/payment/webhook paths. | D5. | High | Apply to all mutating business endpoints. | Integration tests. | No duplicate side effects on retries. |
| Unknown-commit reconciliation | CF-TXN-001, WP1 E1/E3/E4 | NOT FOUND | No reconciliation worker/state machine found. | Defined unresolved states, operator/API reconciliation flow. | D5/D7. | High | Introduce explicit `UNRESOLVED_UNKNOWN` outcome + reconciliation by idempotency key/transaction record. | Failure-injection tests. | Unknown outcomes never treated as success or silent failure. |
| Cross-tenant access prevention | CF-O12-001/002, CF-G2-001, CF-RLS-001 | NOT PROVEN | RLS policies exist (33) and trusted context partially wired. Legacy getter dependency historically broad. | G2 negative matrix, forged context tests, object-level tests. | O12/G2. | Critical | Trusted-context-only + RLS + object checks + tests. | G2 matrix, IDOR tests. | Tenant A cannot read/write Tenant B by any path. |
| Authentication & object-level authorization | CF-AUTH-001/002, CF-AUTHZ-001 | PARTIAL | Token verification, context proof required, role/membership resolution in deps/tenancy. | Full endpoint IDOR/object ownership matrix; reset/verify abuse tests. | O12. | High | Centralize object authz; deny by default; strengthen auth endpoint controls. | Role/IDOR test suite. | Every object access verified for tenant/role/ownership. |
| Security regression testing | CF-TEST-001, G2-05..20 | PARTIAL / NOT RUN | Many test files exist (60 backend test files), G2/runbook docs exist. | Executed evidence for critical suites and CI gating. | Env/owner approval. | High | Run approved security suites and retain evidence. | CI + disposable DB evidence capture. | Critical regressions blocked by passing evidence. |

## 5. Answers to key questions

1. **Which existing architecture decisions are already sufficient?**  
   - Trusted-context ledger model direction (nonce-bound begin/end, proof-gated request context) is sufficient as a direction.  
   - "No PUBLIC legacy getter execute / no caller-controlled context" as target is sufficient and correct.  
   - G2 must not close without evidence is sufficient.  
   - Idempotency key + payload hash + unique scope is sufficient as D5 core pattern.  
   - RLS as defense-in-depth is sufficient only when trusted context is the sole source.

2. **Which decisions require clarification or approval?**  
   - O12 D3 final resolution/implementation authorization; G2 expected-set reconciliation (head/policy count acceptance); D4 suspended-clinic semantics; V-06/F15 actor cutover; A-01 enforcement form; V-11 technical closure; N-02 readiness infrastructure signatories; N-04/R-05 option; F-09/F-11 risk acceptance; D7 provider/HA/fencing contract; WP1 I1 mechanism approval.

3. **Which problems require implementation?**  
   O12 trusted-only cutover completion (policies/functions/grants/cleanup), WP1 protected-write invariants for high-risk flows, booking concurrency constraints/idempotency coverage, unknown-commit reconciliation, auth/abuse hardening, audit completeness, and test harness/CI evidence wiring (after authorization).

4. **Which problems only require stronger evidence?**  
   G2-05..20 execution, policy/catalog/runtime proof on disposable DB, existing auth/context behavior tests, idempotency/race tests for already implemented paths, deployment/PG target fact capture.

5. **Which problems can be solved independently?**  
   Documentation reconciliation (G2 expected set), deployment fact capture, test plan/scripts for disposable DB, endpoint inventory/object-authz matrix, booking constraint design review, and evidence-pack template. These do not require risky production changes.

6. **What is the critical dependency chain?**  
   `Owner decisions (O12/WP1/D7/G2 criteria) -> O12 trusted-context cutover -> G2 isolation evidence -> WP1 protected-write invariants -> D5/idempotency + unknown-commit + concurrency proof -> auth/abuse/object-level hardening -> DR/fencing evidence -> limited pilot`.

7. **Are we unnecessarily complicating any security mechanism?**  
   Yes. The program carries many overlapping doc layers (SR-02/O12/WP1/G2 phases). Complexity is justified for high-risk invariants, but implementation should be sliced to the minimum enforceable path: (a) trusted context only, (b) tenant RLS/object checks, (c) booking uniqueness+idempotency, (d) evidence. Avoid adding new abstraction layers before these close.

8. **Can we simplify without weakening security?**  
   Yes. Use one trusted context source (remove dual-write after cutover), one idempotency contract for all mutations, one booking uniqueness constraint set, one G2 evidence runbook, and one owner decision register. Simplicity here strengthens security by reducing ambiguity.

9. **What must be completed before a limited clinic pilot?**  
   P0-1 O12 trusted-context cutover approved+implemented+evidenced; P0-2 G2 closure evidence; P0-3/P0-4 booking atomicity/idempotency/unknown-commit protections; auth abuse controls; backup/restore runbook and tested rollback; audit logging for sensitive actions; explicit pilot scope (single clinic/limited users), monitoring, and incident rollback plan.

## 6. Remaining critical blockers

1. **O12 unresolved / legacy context trust not closed** (Critical).  
2. **G2 OPEN with 13 NOT RUN** (Critical).  
3. **WP1 I1/D2-D4/D5/D7 not proven** (Critical).  
4. **Appointment race/unknown-commit proof missing** (Critical).  
5. **No owner implementation authorization / decision closure** (Blocker).  
6. **Deployment/HA/DR/D7 facts unknown** (Critical for production). 

## 7. Architecture decision dependencies

| Decision | Needed for | Blocker type |
|---|---|---|
| O12 D3 + cutover authorization | Any trusted-context implementation | Owner |
| G2 expected-set reconciliation | G2 closure criteria | Owner/evidence |
| V-06/F15/A-01/V-11 | Platform/admin actor provenance & freshness closure | Design/owner |
| N-02 readiness infra | Safe rollout/cutover | Ops/owner |
| WP1 I1/D4/D5/D7 choices | Protected-write protocol | Design/owner |
| D7 provider/HA/fencing | Production durability claim | Ops/owner |

## 8. Implementation gaps

- Remove dual-write GUC dependence after trusted cutover (approved sequence only).
- Enforce trusted-only policy/function context.
- Add/confirm DB constraints for appointment slot uniqueness/conflict.
- Standardize idempotency across all mutating endpoints.
- Add unknown-commit reconciliation state machine.
- Harden auth endpoints (rate limit/reset revocation/CSRF as applicable).
- Object-level authorization checks everywhere.
- Audit completeness for sensitive actions.

## 9. Evidence gaps

- G2-05..G2-20 execution artifacts.
- Forged-context negative tests.
- Cross-tenant CRUD matrix by role/table.
- Race-condition booking tests.
- Failure-injection (timeout after commit/unknown outcome) tests.
- Deployment PG version/topology/HA/settings evidence.
- Backup/restore/failover drill evidence.
- CI artifact showing security suites run (no skip/xfail for required gates).

## 10. Prioritized remediation roadmap

### P0 (before any pilot/production)
1. Owner decision closure pack (O12/WP1/G2 criteria/D7 scope).
2. O12 trusted-context cutover (authorized, rehearsed migration).
3. G2 full evidence run and closure.
4. Booking invariants: uniqueness + idempotency + unknown-commit model.
5. Minimal DR/rollback runbook.

### P1 (before multi-clinic pilot)
1. Object-level authz matrix complete.
2. Auth abuse controls and session hardening.
3. Audit completeness.
4. CI-gated security regression.

### P2 (after pilot safety)
1. UX/ops improvements.
2. Onboarding/branding.
3. WhatsApp/payments automation.

## 11. Production readiness acceptance criteria

Production/pilot Go requires all of the following (no exceptions):
- O12 trusted-context cutover implemented and evidenced; no caller-controlled context authority.
- G2 closed with accepted criteria and archived evidence (including negative cross-tenant/forgery tests).
- Protected booking writes proven race-safe (DB constraint + tx-safe claim) and idempotent.
- Unknown-commit outcomes explicitly detectable and reconcilable; no silent double-booking.
- Role/object-level authorization tests pass for critical endpoints.
- Auth/session abuse controls verified.
- Backup/restore drill completed; rollback path documented.
- Deployment PG/HA/fencing facts known and D7-appropriate controls evidenced.
- Owner sign-off recorded with evidence bundle.

## 12. Final answer — exact shortest safe path

**Shortest safe path (security-first):**

1. **Decision closure (docs only, owner sign-off):** approve O12 cutover scope, G2 acceptance criteria, and minimal WP1 booking invariants. *Evidence:* signed decision record.
2. **O12 cutover on disposable DB first:** trusted-only context, remove legacy GUC authority, reconcile grants/policies/functions. *Evidence:* migration rehearsal, catalog diff, forged-context negative tests.
3. **G2 closure:** run full G2 matrix on disposable DB and reconcile policy/head expectations. *Evidence:* G2-01..20 artifacts, hashes/timestamps, pass/fail ledger.
4. **Booking correctness hardening:** DB uniqueness + atomic claim + idempotency + unknown-commit state. *Evidence:* concurrent race tests, retry tests, failure-injection transcript.
5. **AuthZ/abuse hardening:** object-level matrix, auth rate limits, session/reset/CSRF controls. *Evidence:* endpoint IDOR matrix, abuse tests.
6. **Ops readiness:** capture PG/HA settings, backup/restore drill, monitoring/rollback. *Evidence:* DR drill report, runbook, alert checks.
7. **Limited pilot (single clinic, controlled users):** only after steps 1-6 pass. *Evidence:* pilot checklist, incident/rollback log, zero cross-tenant/double-booking findings.

**Do not** expand features, do not claim production readiness, and do not close G1/G2/O12/WP1 gates before the evidence for that stage exists.