# CF-O12 S1-DESIGN Exit Assessment and Implementation Dependency Plan

**Task ID:** CF-O12-S1-DESIGN-EXIT-ASSESSMENT-2026-12-26
**Date:** 2026-12-26
**Mode:** Read-only inspection + creation of one new documentation file only
**Status:** ASSESSMENT RECORD - NOT APPROVED, NOT IMPLEMENTED
**Implementation authorization:** NOT GRANTED
**Database rehearsal authorization:** NOT GRANTED (S2-REH remains NO-GO)
**Gate closure:** NOT AUTHORIZED (O12/G1/G2 remain not closed)

---

## 1. Document status and authorization disclaimer

- Target: `docs/security/CF_O12_S1_DESIGN_EXIT_ASSESSMENT_AND_IMPLEMENTATION_DEPENDENCY_PLAN_2026-12-26.md`
- Status: assessment and planning record only.
- This task is documentation-only. It does not modify Revision-3.4, Revision-3.5, Revision-3.6, Revision-3.7 or any earlier document.
- Non-authorization statement: no implementation, runtime verification, database/catalog access, rehearsal, test execution, gate closure or owner decision is granted by this document.

Required state vocabulary used in this document:

- **APPROVED** - an owner-approved decision exists in the authoritative record.
- **UNRESOLVED** - the decision, design or evidence is not settled in the authoritative record.
- **BLOCKED** - the item cannot be satisfied until another unresolved item or owner action is done.
- **NOT VERIFIED** - source or permitted evidence is insufficient; no assumption is made.
- **NOT AUTHORIZED** - no authorization exists for the described action.

---

## 2. Scope and methodology

Scope: reconcile the authoritative owner decision records, the consolidated decision register, the Revision-3.4/3.5/3.6/3.7 reconciliation reports, the slice prerequisite reconciliation, and the directly referenced evidence/design documents. The deliverable answers: is S1-DESIGN complete enough to exit; which owner decisions are approved; which remain unresolved; what prevents S2-REH from GO; what implementation prerequisites and verification evidence are required for each unresolved security finding; the smallest safe dependency-ordered sequence for O12 implementation, rehearsal and subsequent G2 verification; and what must remain outside the current authorization boundary.

Methodology rules (carried from the task and prior reconciliation records):

- Distinguish source-confirmed facts, source-not-found findings, partial evidence, and unverified deployed/runtime behavior.
- Do not treat a design report as overriding an owner decision unless the authoritative record supports that interpretation.
- Do not invent owner decisions, approvals, acceptance criteria or security findings.
- Do not claim that an unexecuted verification has passed.
- Do not modify any existing document to make this report internally consistent; contradictions are recorded and the controlling authoritative source is named.

---

## 3. Source-of-truth hierarchy

1. `docs/security/CF_OWNER_DECISION_2026-12-25_01.md` and its register addendum in `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` (appendix at line 595) - authoritative owner decisions (OWN-11, OWN-02, OWN-01, OWN-03) and their boundaries.
2. `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` - authoritative gate verdicts, prerequisite rows (D3, D4, V-06/F15, A-01, V-11, N-02, N-04/R-05, F-09, F-11, V-04, T-01/T-02/T-03, B-01/B-02/B-03, ANCHOR items, G2 criterion correction prerequisite at line 367, gate verdict at line 519, state disclaimer at line 517).
3. `docs/security/CF_O12_SLICE_PREREQUISITE_RECONCILIATION_2026-12-25.md` - slice-level prerequisite reconciliation and GO/NO-GO assessment.
4. Revision-3.4, Revision-3.5, Revision-3.6 and Revision-3.7 - consistency reconciliation records (derived; they record cross-reference corrections but are not authoritative for facts).
5. Evidence/design records: `docs/security/CF_SEC_1_C_STAGE0_EVIDENCE.md`, `docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md`, `docs/security/CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md`, `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md`, `docs/security/CLINICFLOW_POST_COMPETITOR_SECURITY_CONSOLIDATION.md` (production readiness acceptance criteria, Section 11).
6. Source code and migration files - source-confirmed technical facts only (e.g. `backend/app/db/session.py:209`, `backend/alembic/versions/a23b00000001...py:68,81`, `backend/alembic/versions/b5c100000001...py:36-51,60-81`).

---

## 4. Current gate-status snapshot

Unless authoritative evidence proves otherwise:

- O12: **UNRESOLVED** (register gate verdict: "O12 is NOT IMPLEMENTATION-READY").
- G1: **OPEN** (not closed).
- G2: **OPEN** (G2 dispositions remain 0 PASS / 3 FAIL / 3 PARTIAL / 1 BLOCKED / 13 NOT RUN per the G2 evidence report; G2-01/02/03 remain FAIL pending criterion text updates).
- S2-REH: **NO-GO** (mandatory O12 prerequisites unreconciled; no execution slice is authorized).
- Production readiness: **NOT ESTABLISHED** (authoritative production readiness criteria exist and are not met; CL-21's production-readiness impact is YES - BLOCKS per Revision-3.7, but overall production readiness remains NOT ESTABLISHED).

---

## 5. Owner decision reconciliation

| Decision | Status | Scope / boundary | What it allows | What it does NOT allow | Prerequisite effect |
|---|---|---|---|---|---|
| OWN-11 | **APPROVED** | Security gate closure rules: gate CLOSED only after approved implementation complete + required tests executed + acceptance criteria passed + evidence recorded/reviewed + no unresolved blocking finding in scope. | Governs closure conditions only. | Does not close any gate now; implementation completion alone is not verification. | Governs closure; blocks premature G2/O12 closure. |
| OWN-02 | **APPROVED** | Authoritative G2 expected evidence set and explicit acceptance criteria approved (objective PASS/FAIL/PARTIAL/BLOCKED; cross-tenant isolation; unauthorized read/write prevention; logs/timestamps/artifacts preserved; missing evidence is not PASS). | G2 evidence set and acceptance criteria. | Does not close G2; does not by itself provide the numeric reconciled expected-set text (G2-01/02/03 wording update + owner acceptance still required). | Criteria-meaning approved at high level; specific numeric precision still outstanding. |
| OWN-01 | **APPROVED - BOUNDED SCOPE** | Local disposable PostgreSQL DB rehearsal for approved O12 trusted-context cutover only: approved O12 migration changes; minimal app wiring for trusted-context authority; removal of legacy GUC-based policy dependence within approved inventory; explicitly approved EXECUTE grants and revocations; migration, rollback and security verification. | Bounded disposable O12 rehearsal scope only. | No production DB, no FORCE RLS unless separately authorized, no unrelated refactor/feature, no unauthorized schema/role/grant/policy changes, no gate closure. Unresolved O12 semantic/actor/public-path decisions must be reconciled before implementation. | Authorizes bounded rehearsal scope only after mandatory prerequisite reconciliation. |
| OWN-03 | **APPROVED - DISPOSABLE ENVIRONMENT ONLY** | Complete approved G2 verification scope against reconciled disposable PostgreSQL environment; preserve results/failure evidence; include negative cross-tenant and forged-context testing; record deviations/unresolved findings; no production data or control modification. | Bounded disposable G2 verification execution scope. | No production data/controls; G2 closure requires separate evidence review under OWN-11. | Execution-scope approval exists, but environment must be "reconciled disposable PostgreSQL environment" and prerequisite/criteria reconciliation still required. |

Combined boundary (recorded in both the standalone record and the register addendum): the four decisions jointly authorize preparation for and execution of the bounded O12 rehearsal and associated authorized G2 verification. They do NOT authorize: production deployment; production database migrations; full WP1 implementation; D7 production/HA implementation; unapproved O12 architectural changes; automatic closure of O12/G1/G2; feature expansion; commit or push without separate instruction.

Additional mandatory prerequisite (register addendum, line 619): "Implementation must not begin until remaining mandatory O12 prerequisites are reconciled against the authoritative decision register."

---

## 6. CL-01 through CL-28 consolidated dependency matrix

Legend for gate impact: S2-REH = S2-REH authorization; O12 impl = O12 implementation; O12 closure = O12 closure; G1 = G1 closure; G2 exec = G2 execution; G2 closure = G2 closure; overall closure = gate closure; production readiness = production readiness. "Yes" = blocks; "No" = does not block; "UNRESOLVED" = owner disposition required; "NOT APPLICABLE" = bounded by inspected scope only.

| Finding ID | Current disposition | Technical issue | Evidence basis | Required decision | Implementation prerequisite | Verification evidence | Gate impact | Dependency |
|---|---|---|---|---|---|---|---|---|
| CL-01 | Blocked (design approval required for pairwise matching) | Cleanup predicate is not pairwise (independent membership tests); cross-pair deletion logically possible; safe-design property (pairwise matching) unestablished. | `a23b00000001:77-83` (predicate not pairwise); production caller passes arrays built from tracked (pid,nonce) pairs by construction (`backend/app/db/session.py:209`). | Design change approval (pairwise matching). | Cleanup function and call-site change under separate authorization. | Runtime test on disposable PostgreSQL (mixed tuple / cross-pair test) proving cross-pair rows are not deleted. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | None (independent) |
| CL-02 | UNRESOLVED - OWNER DISPOSITION REQUIRED | SQL permits `p_backend_pids IS NULL` (pid predicate skipped); only production caller known to pass arrays. | `a23b00000001:68-72,80-82`; `backend/app/db/session.py:209`. | Clarification decision (owner disposition). | None unless contract change required. | Source review of all callers; runtime test if needed; documented contract and caller behavior evidence. | All eight: UNRESOLVED - OWNER DISPOSITION REQUIRED | None (owner disposition required) |
| CL-03 | Not verified (deployed-state verification required) | Effective deployed caller of the `session.py:209` cleanup call unknown. | `end_request_contexts` granted EXECUTE to RUNTIME and PLATFORM only (`a23b00000001:97-98`); no-arg `end_request_context` granted EXECUTE to app/runtime/auth/platform (`f0a7c3b91e46:343`); app engine default role `clinicflow` (`backend/app/core/config.py:44`). | None (deployed-state verification). | None (deployed-state verification). | Catalog inspection; catalog query showing invoking role. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | Deployed catalog state |
| CL-04 | Not verified (deployed-state verification required) | Deployed public-role privileges and ownership unverified (source-defined inventory only). | Source-defined inventory (`a1c0d1000001:63,73-84,89,92-95,135,137`); no `OWNER TO clinicflow_public`, no `REASSIGN OWNED`, no `GRANT ROLE` to it found in inspected migrations. | None (deployed-state verification). | None (deployed-state verification). | Catalog snapshot (ACL, ownership, role attributes, memberships). | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | Deployed catalog state |
| CL-05 | Not verified | JWT `sub` vs database session user binding not established. | No explicit comparison between JWT `sub` and session user in inspected path. | Design decision. | Design decision before implementation. | Documented binding rule and tests. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | None |
| CL-06 | Partially verified (technical validation required) | Revocation immediacy and user freshness contract open (trusted getters do not recheck). | Revoke sets `revoked_at` (`f0a7c3b91e45:321-338`); mint/bind check at creation; V-11-G1 confirmed policy; technical closure open. | V-11 policy selections confirmed; technical validation required (no new owner selection pending). | V-11 technical closure implementation (separate authorization). | Runtime tests on disposable PostgreSQL (revocation/freshness). | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | V-11 technical closure |
| CL-07 | Not verified (freshness contract) | Membership and clinic freshness contract open (only admin helper rechecks membership/clinic status). | Only admin helper rechecks membership/clinic status; mint/bind check at creation; V-11 policy selections confirmed; technical closure open. | V-11 policy selections confirmed; technical validation required. | V-11 technical closure implementation (separate authorization). | Runtime tests on disposable PostgreSQL (freshness). | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | V-11 technical closure |
| CL-08 | Partially verified | Full invalidation call coverage not established (user deactivation/membership/clinic deactivation/password reset have no invalidation calls in inspected scope). | Rotation/revoke/logout/user deletion cascade covered (`backend/app/services/auth.py:360-363,423-430`; `a20000000001:265-288`; `f0a7c3b91e45:321-338`). | Design decision on missing invalidation calls. | Design decision. | Source review (complete) + runtime evidence; lifecycle matrix with all events. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | None |
| CL-09 | Partially verified | Implementation of `clock_timestamp()` expiry not established (inspected checks use transaction-start `now()`). | All inspected expiry checks use `pg_catalog.now()`; V11-R1 confirms `clock_timestamp()` expiry as owner policy selection. | V11-R1 policy confirmed (clock_timestamp expiry); implementation separate authorization. | V-11 technical closure implementation (separate authorization). | Runtime tests of expiry semantics. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | V-11 technical closure |
| CL-10 | Partially verified | Uniqueness per backend instance and PID reuse handling unestablished. | Captured via `pg_backend_pid()` and `pg_postmaster_start_time()` (`f0a7c3b91e46:165-166`; `a20000000001:124-125`); server-wide start; PID reuse within server lifetime theoretically possible; TTL (5/15 min) bounds staleness. | Design decision. | Design decision. | Runtime/catalog evidence; executed identity tests. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | None |
| CL-11 | Partially verified | TRUSTED_USER contract for remaining paths open (only `users_read_self`/`users_update_self` change to `TRUSTED_USER()`; other paths remain clinic-context-only). | R-01 refinement: only `users_read_self`/`users_update_self` change to `TRUSTED_USER()`. | Approve the two policy changes or accept clinic-context staff-lookup failure. | Authorized policy cutover. | Runtime tests (self-row visibility and auth-table denial tests executed). | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | None |
| CL-12 | UNRESOLVED - OWNER DISPOSITION REQUIRED | Policy-usage completeness (do the RLS policies actually use the trusted helpers?) and deployed-state verification unverified; source-confirmed helper semantics only. | Helper semantics source-confirmed (`b5c100000001:36-51,60-81`); policy usage completeness not established. | None recorded (owner disposition required). | None (catalog/policy review). | Source review + catalog inspection; policy inventory mapping. | All eight: UNRESOLVED - OWNER DISPOSITION REQUIRED | None (owner disposition required) |
| CL-13 | Not verified | `authz_issuer` / `app_runtime` separation not established. | No evidenced `authz_issuer` role in inspected source. | Design decision. | Design decision before implementation. | Source/catalog review; documented role model. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | None |
| CL-14 | Not verified | Post-revoke EXECUTE matrix not established. | Not established. | None (deployed-state verification). | None (deployed-state verification). | Catalog inspection; catalog query of EXECUTE matrix. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | Deployed catalog state |
| CL-15 | Partially verified (cutover open) | V-06/F15 audit actor provenance cutover open; V-12 stale docstring correction deferred. | Some paths use trusted admin gate; legacy GUC for audit actor; F15-1 policy approved (trusted-context actor attribution). | F15-1 policy confirmed; cutover separate authorization; V-12 stale docstring correction deferred (design decision). | F15 cutover implementation (separate authorization). | Source evidence + scenario 68b/72d; post-cutover actor assertions. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | V-06/F15 cutover |
| CL-16 | Not verified | D3 final resolution boundaries (non-rehearsal scope) and D4 suspended-clinic semantics pending. | Register D3/D4 pending. | Explicit owner decision for D3 and D4. | D3/D4 resolution before implementation. | Owner decision records. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | D3, D4 |
| CL-17 | Partially verified (technical closure open) | V-11 technical closure open (policy selections confirmed; engineering validation and implementation evidence absent). | V11-G1, V11-T1, V11-C1, V11-R1 selections confirmed in register C.1.1. | Confirmed policy; technical validation required (no new owner selection pending). | V-11 technical closure implementation (separate authorization). | Runtime tests. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | V-11 technical closure |
| CL-18 | Not verified (A/B unselected) | N-04/R-05/F-14 public-write selection (Option A DB-enforced union vs Option B app-only allowlist) unselected; union predicate design (`STAFF OR PUBLIC`) retained; Alternative B retained. | Register N-04/R-05/F-14 rows; A/B unselected. | A/B decision. | A/B decision. | Runtime tests (public-write tests). | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | N-04/R-05/F-14 |
| CL-19 | Not verified (risk acceptances pending) | F-09 rollback risk acceptance pending; F-11 worker boundary decision pending. | Design resolved; register F-09 pending acceptance; F-11 pending. | Explicit owner acceptance for F-09; owner decision for F-11. | Separate rehearsal/rollback and separate worker design if enabling. | Rehearsal on disposable DB (hashed rollback rehearsal evidence). | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | F-09, F-11 |
| CL-20 | Not verified | V-04 clinic boundary precision not established. | Not established. | Design decision. | Design decision before implementation. | Documented boundary contract. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | None |
| CL-21 | Accepted (OWN-02) with G2 criterion text update pending | OWN-02 numeric acceptance criteria accepted at high level; G2-01/02/03 criterion text updates remain FAIL pending criterion updates and require owner acceptance per register prerequisite. | OWN-02 approved authoritative G2 expected evidence set and explicit acceptance criteria; register line 367 (G2 criterion correction prerequisite: "Revised criterion text and owner acceptance | G2 remains open"). | Updated criterion text and owner acceptance. | None (documentation reconciliation). | Document review; updated criterion text owner acceptance. | S2-REH:No; O12 impl:No; O12 closure:No; G1:No; G2 exec:No; G2 closure:Yes; overall closure:Yes; production readiness:Yes | G2-01/02/03 wording update + owner acceptance |
| CL-22 | Not verified | N-02 rehearsal exception / infrastructure (manifest, registry, heartbeat, `application_name` enforcement, cutover tool) absent. | Register N-02 deployment blocker; OWN-04 not formally recorded in the 2026-12-25 register addendum. | Authorize infrastructure and signatories; record rehearsal exception (OWN-04 equivalent) if applicable. | Infrastructure creation (for rollout); rehearsal exception record for rehearsal. | Manifest/tool existence evidence. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | N-02 |
| CL-23 | Partially verified (several decisions outstanding) | ANCHOR-1 final wording outstanding; ANCHOR-3/4/5/7 NEED OWNER DECISION; ANCHOR-6 BLOCKED (later superseded for evidence scope only); ANCHOR-2 approved (narrow). | ANCHOR-2 approved (narrow, nine conditions). | Decisions required for ANCHOR-1, ANCHOR-3/4/5/7; ANCHOR-6 grant not granted. | Owner decision process. | Owner decision records. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | ANCHOR-1/3/4/5/7, ANCHOR-6 |
| CL-24 | Not verified / NOT ACCEPTED | O10 engineering recommendation only (NOT ACCEPTED); G2-20 BLOCKED. | Register (engineering recommendation only). | Explicit owner decision required. | None (owner decision). | Owner decision. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | O10, G2-20 |
| CL-25 | Not verified (G2-11 NOT RUN) | G2-11 patient-level isolation NOT RUN (requires PT-HTTP/PT-DB). | G2 evidence report (13 NOT RUN). | None (execution). | None (test execution on disposable env). | Executed PT evidence. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | None (execution prerequisite) |
| CL-26 | Not verified | Runtime transaction/rollback evidence not executed (source establishes statement/transaction semantics only). | Source review. | None (runtime evidence required). | None (verification). | Executed rollback evidence. | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | None (verification) |
| CL-27 | Partially verified (post-change catalog evidence absent) | Required post-change catalog evidence absent (read-only Stage-0 S-00..S-16 and G2 E-00..E-12 executed only). | Rev3.4 row. | None (catalog inspection). | None (verification). | Post-change catalog hashes (SHA-256, timestamped). | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; overall closure:Yes; production readiness:Yes | None (verification) |
| CL-28 | NOT APPLICABLE (bounded scope only) | Any additional blockers found: bounded by inspected scope only; broader completeness not established. | Rev3.4 CL-28 row (line 108); C.1 note (line 115); G gate matrix row (line 236). | None. | None (complete repository review not required within scope). | None within scope (broader completeness not established). | All eight: NOT APPLICABLE | None |

Note on CL-02 and CL-12: the consolidated register contains no explicit disposition for CL-02 or CL-12 (searched authoritative records). Their "Unresolved" status in this matrix is therefore recorded as UNRESOLVED - OWNER DISPOSITION REQUIRED rather than silently retaining Revision-3.5's all-No classification.

---

## 7. Outstanding decision register

Decisions still required (UNRESOLVED unless noted):

| Decision | Status | Why unresolved | Blocks |
|---|---|---|---|---|
| D3 final O12 resolution / non-rehearsal boundaries (and precise "approved O12 migration changes" inventory for rehearsal) | UNRESOLVED | OWN-01 authorizes a bounded rehearsal direction only; full D3 not closed. | S3/S4/S5 start criteria. |
| D4 suspended-clinic/membership semantics | UNRESOLVED | No owner selection. | Membership policy/helper cutover.
| V-04 audit boundary Option A/B | UNRESOLVED | No selection. | Audit write hardening/privilege changes.
| B-02 actor snapshot adoption/fields/retention/display/labels | UNRESOLVED | No decision. | Any snapshot implementation.
| T-02 receptionist lookup permission | UNRESOLVED | No approval. | Lookup helper changes.
| T-03 admin-created-user helper semantics | UNRESOLVED | No approval. | create_clinic_user flow.
| N-02 readiness infrastructure/signatories; rehearsal exception recording (OWN-04 equivalent not formally recorded) | UNRESOLVED / not formally recorded | N-02 blocker in register; OWN-04 not in the 2026-12-25 register addendum. | Rollout; rehearsal exemption clarity.
| N-04/R-05/F-14 public-write A/B | UNRESOLVED | No selection. | Public path cutover.
| F-09 rollback risk acceptance | UNRESOLVED | No explicit acceptance. | Any migration rehearsal.
| F-11 worker boundary/risk acceptance | UNRESOLVED | No explicit acceptance. | Worker-related scope.
| A-01 enforcement form/mismatch mapping/rejection audit | UNRESOLVED | Policy approved only. | F15/platform provenance closure.
| V-11 technical closure | UNRESOLVED | Policy approved only; technical validation and implementation evidence absent. | Freshness-dependent scenarios/closure.
| G2 scope numeric expected-set precision / G2-01/02/03 re-evaluation rule | UNRESOLVED (documentation precision) | OWN-02 is high-level; exact numeric expected set must be explicitly reconciled. | G2 criteria agreement.
| Post-revoke EXECUTE grant set (role-by-role) | UNRESOLVED | No owner decision recorded. | Any revoke/grant migration.
| ANCHOR-1 final wording; ANCHOR-3/4/5/7 | UNRESOLVED | Pending. | Evidence anchoring/signing.
| ANCHOR-6 read-only verification role grant | BLOCKED | Grant may not be provisioned until prerequisites satisfied. | G2 evidence DB access model.
| O10 / G2-20 patient residual | UNRESOLVED/BLOCKED | Recommendation only; G2-20 BLOCKED until owner decision. | G2-20 closure.
| CL-02 owner disposition | UNRESOLVED | Consolidated register contains no explicit disposition. | All eight gate dimensions for CL-02.
| CL-12 owner disposition | UNRESOLVED | Consolidated register contains no explicit disposition. | All eight gate dimensions for CL-12.

Technical prerequisites still open (from the slice prerequisite reconciliation, each blocking the corresponding slice start):

- Kind-aware `TRUSTED_USER()` helper spec (exact semantics/signature/kinds/NULL behavior).
- Exact role-by-role post-revoke EXECUTE grant matrix.
- F15/A-01 platform actor identity contract (exact replacement expression for `platform_set_clinic_status` actor attribution and mismatch/fail-closed behavior).
- "Reconciled disposable PostgreSQL environment" definition (local container/image/version, migration head apply, seed/role setup, evidence capture path).
- Stage-2 cutover design approval (conditions remain: TRUSTED_USER spec, grant matrix, F15 actor spec, continuity proof, request-path coverage inventory).

---

## 8. Technical prerequisite register

| Prerequisite | Required invariant | Status | Required next action |
|---|---|---|---|
| D3 | O12 final architecture resolution and implementation boundaries (ledger-backed cutover vs legacy acceptance; rehearsal vs non-rehearsal boundary). | UNRESOLVED (partially bounded for rehearsal only) | Owner/design reconciliation doc: define exact D3 boundary for "approved O12 migration changes" in disposable rehearsal; explicit owner confirmation required if beyond that boundary. |
| D4 | Suspended-clinic and active-membership semantics for membership/admin access and helper behavior. | UNRESOLVED | Owner decision D4 (Option A/B semantics) + design mapping to affected policies/helpers. |
| V-06 | Platform audit actor must derive from trusted identity used for platform-admin authorization; no caller-controlled GUC/frontend actor authority. | UNRESOLVED | Owner-approved F15 implementation slice spec + code/migration/test plan (separately authorized) before touching platform actor path. |
| F15 | Trusted-context actor cutover implementation (follows V-06/A-01). | UNRESOLVED | Separate authorized implementation task after A-01/V-11 prerequisites satisfied. |
| A-01 | Four-identity policy enforcement form, mismatch mapping, rejection-audit semantics (token subject, trusted ledger identity, platform-admin identity, audit actor). | UNRESOLVED | Owner/design decision on enforcement form + mismatch mapping + rejection audit schema/behavior; then separate implementation authorization. |
| V-11 | Operation-level freshness/invalidation and compatibility-session isolation technical closure (V11-G1/T1/C1/R1 policy confirmed). | UNRESOLVED | Technical design+validation plan under separate authorization; do not claim closure. |
| N-04/R-05/F-14 | Public-write path decision (Option A DB-enforced `STAFF(c) OR PUBLIC(c)` union vs Option B app-only allowlist with signed risk acceptance). | UNRESOLVED | Owner selects A or B; if B, signed risk acceptance + compensating controls required. |
| F-09 | Rollback risk acceptance (strict reverse downgrade intentionally restores GUC-based authorization as controlled recovery path). | UNRESOLVED | Owner explicit rollback risk acceptance for disposable rehearsal window; record in register. |
| F-11 | Worker boundary/risk acceptance (tenant worker disabled/fail-closed or separate trusted worker-context design). | UNRESOLVED (NOT APPLICABLE to staff-policy-only rehearsal slice if unchanged) | Owner accepts disabled/fail-closed boundary for rehearsal or defers worker entirely. |
| V-04 | Audit boundary Option A vs Option B. | UNRESOLVED (NOT APPLICABLE to minimal policy-expression rehearsal unless audit privileges/writer changed) | Owner selects A/B; if rehearsal touches audit writer/privileges, decision required first. |
| N-02 | Manifest/registry/heartbeat/application_name enforcement/cutover tool and signatories; rehearsal exception recording. | BLOCKED for rollout; NOT APPLICABLE to isolated disposable rehearsal (with caveat) | Record explicit owner decision for rehearsal exception (OWN-04 equivalent) in authoritative register before relying on exemption. |
| T-01 | `end_public_contexts` cleanup tuple matching/authorization. | UNRESOLVED / NOT APPLICABLE to staff-only slice | If touched, obtain explicit authorization and implement/test. |
| T-02 | Receptionist lookup permission for `lookup_clinic_user_names`. | UNRESOLVED / NOT APPLICABLE unless lookup helper touched | Owner approval before implementing helper. |
| T-03 | `create_clinic_user` helper and admin-created-user semantics. | UNRESOLVED / NOT APPLICABLE unless that flow touched | Owner approval + semantics decisions before implementation. |
| B-01 | Logical-expiry-only contract; no physical sweeper authorized. | SATISFIED for design constraint | Keep tests/design consistent with logical expiry only; do not add sweeper or claim physical deletion. |
| B-02 | Actor snapshot adoption/fields/retention/display/labels. | UNRESOLVED / NOT APPLICABLE unless audit snapshot changed | Owner decision before any snapshot implementation. |
| B-03 | `create_clinic_user` single caller-owned transaction atomicity. | NOT APPLICABLE unless T-03 implemented | If T-03 authorized, enforce B-03 contract in tests. |
| ANCHOR-1 | Option D wording final confirmation. | UNRESOLVED | Owner confirms ANCHOR-1 wording. |
| ANCHOR-2 | Hybrid signing-key custody approved (narrow), not implementation authorization. | SATISFIED as narrow decision / BLOCKED for implementation | No implementation; only evidence planning. |
| ANCHOR-3/4/5/7 | Owner decisions pending. | UNRESOLVED | Owner decisions required before evidence anchoring/closure claims. |
| ANCHOR-6 | Read-only verification role grant. | BLOCKED | Use only approved disposable/local evidence scope per OWN-03/OD-5 constraints. |
| Grant boundaries (post-revoke EXECUTE set) | Explicit role-by-role EXECUTE grant/revoke set for legacy/trusted helpers after cutover; no PUBLIC unsafe execute. | UNRESOLVED | Produce exact grant matrix per role/function; owner approval before migration. |
| Kind-aware `TRUSTED_USER()` helper spec | Exact semantics/signature/kinds/NULL behavior for user identity across `user`/`clinic` contexts. | UNRESOLVED | Design+approve exact helper/inline expression; prove with disposable-DB tests before policy migration. |
| F15/A-01 platform actor identity contract | Exact replacement expression for `platform_set_clinic_status` actor attribution and mismatch/fail-closed behavior. | UNRESOLVED | Specify and approve actor source + fail-closed rules; test before cutover. |
| G2 criteria precision (numeric expected set) | Explicit accepted expected set values for G2-01..04/overall (head/policy count/RLS counts/relations). | UNRESOLVED (documentation precision) | Owner/register addendum confirming numeric expected set (head `b5c100000001`, 29 public relations, 28 RLS-enabled, 0 forced, 33 policies, `alembic_version` RLS off) and G2-01..04 re-evaluation rule. |
| "Reconciled disposable PostgreSQL environment" definition | Environment/build/provenance for G2/rehearsal runs. | UNRESOLVED | Define disposable env spec (local container/image/version, migration head apply, seed/role setup, evidence capture path) in docs; owner ack. |
| Stage-2 design approval | Stage 2 cutover design accepted as implementation input. | UNRESOLVED | Resolve conditions and obtain explicit owner approval for specific slice design. |

---

## 9. Dependency-ordered implementation and verification plan

Stage A - Design and owner-decision closure (GO, docs-only)
- Entry: none (this task).
- Required activities: reconcile OWN-02 numeric expected set (G2-01..04 re-evaluation rule); define "reconciled disposable PostgreSQL environment"; record rehearsal exception for N-02 (or confirm not applicable); clarify D3 rehearsal boundary; record F-09 rollback-risk acceptance for disposable rehearsal only; record F-11 disabled/fail-closed for rehearsal; resolve kind-aware `TRUSTED_USER()` spec; produce exact role-by-role post-revoke EXECUTE grant matrix; produce F15/A-01 platform actor identity contract; resolve D4, N-04/R-05, V-04, B-02, T-02, T-03, ANCHOR-1/3/4/5/7 (ANCHOR-6 stays BLOCKED), O10/G2-20 as required; confirm G2-01/02/03 criterion text update + owner acceptance.
- Required outputs: reconciled decision/register addendum entries; design artifacts for each proposed slice.
- Exit criteria: all Stage-A documentation actions recorded in the authoritative register; no runtime change.
- Blocking dependencies: none for docs-only; all listed decisions remain owner decisions.

Stage B - Slice-level implementation authorization (docs-only GO for design closure)
- Entry: Stage A completed.
- Required activities: produce slice S1-DESIGN artifact resolving `TRUSTED_USER()` spec, kind-continuity contract, role-by-role grant matrix, request-path coverage inventory, and F15 actor replacement contract (or explicitly defer F15/public/membership slices).
- Required outputs: per-slice scope, exclusions, dependencies, expected changes, rollback constraints, required review.
- Exit criteria: each slice's mandatory prerequisites satisfied and separately reviewed.
- Blocking dependencies: Stage-A resolutions; explicit slice authorization (not granted by this report).

Stage C/D - Bounded O12 implementation and disposable rehearsal (NO-GO now)
- Entry: Stage B completed with explicit slice authorizations.
- Required activities (per candidate slices, conservatively): S2-REH baseline capture only (disposable PG, apply existing migrations to head, capture catalog baseline, no schema/policy changes); S3-POL-A staff tenant policy rewrite rehearsal (selected tables, no membership/public/platform actor); S3-POL-B user/self/membership/idempotency/notification-read policy cutover rehearsal (requires D4 + kind-aware `TRUSTED_USER()` spec + V-11 continuity); S3-POL-C audit/platform/public-path cutover rehearsal (requires V-06/F15/A-01/N-04/R-05/V-04 decisions); S4-GRANT legacy getter grant/revoke rehearsal (after S3 complete + grant matrix approved + F-09 acceptance).
- Required outputs: migration/rollback transcripts, catalog diffs, policy/function/grant state on disposable DB, negative security scenarios (forged GUC, cross-tenant, role boundaries), kind-continuity tests.
- Exit criteria: all negative scenarios pass on disposable DB; rollback verified; evidence captured.
- Blocking dependencies: D3 boundary, D4, V-06/F15, A-01, V-11, N-04/R-05, F-09, F-11 (as applicable), grant matrix, TRUSTED_USER spec, F15 actor contract, N-02 rehearsal exception (if needed).
- Exclusions: production changes, FORCE RLS changes, full WP1, D7 production/HA, unapproved O12 architectural changes.

Stage E - G2 verification (NO-GO now)
- Entry: Stage C/D slices complete on a reconciled disposable environment; G2-01/02/03 criterion text updated and owner-accepted; numeric G2 expected set reconciled; N-02 infrastructure/rehearsal exception resolved for the environment scope.
- Required activities: run the approved G2-01..20 inventory against the reconciled disposable environment; preserve logs, timestamps and evidence artifacts; include negative cross-tenant and forged-context testing.
- Required outputs: G2 evidence artifacts for G2-01..20 (G2-11 requires PT-HTTP/PT-DB; G2-20 requires O10 owner decision).
- Exit criteria: each executed check PASS with recorded evidence; missing evidence is not PASS.
- Blocking dependencies: OWN-03 (disposable environment execution authorization), OWN-02 numeric precision, all O12 rehearsal evidence, ANCHOR decisions (ANCHOR-1/3/4/5/7; ANCHOR-6 grant blocked), D4/V-04 for G2-11.

Stage F - Gate review (OWN-11)
- Entry: completed approved implementation, executed required security tests, passing acceptance criteria, archived and reviewed evidence, no unresolved blocking finding in scope.
- Required activities: apply OWN-11 closure rules; no gate closure by this report.
- Required outputs: closure evidence package.
- Exit criteria: gates may be marked CLOSED only under OWN-11.
- Blocking dependencies: all unresolved findings resolved (CL-02/CL-12 owner dispositions, CL-21 resolved per Revision-3.7, CL-28 bounded NOT APPLICABLE).

Slice GO/NO-GO summary (from the slice prerequisite reconciliation):

| Slice | Decision | Rationale |
|---|---|---|
| S0-DOC | GO (docs-only) | Docs-only, read-only inspection completed. |
| S0-DEC | GO (docs-only) | Required before any execution; no runtime change. |
| S1-DESIGN | GO (docs-only) | Needed to resolve TRUSTED_USER/grant/F15/continuity conditions; no implementation. |
| S2-REH baseline capture | NO-GO | Reconciled env spec + numeric G2 criteria precision + evidence authorization details not reconciled. |
| S3-POL-A | NO-GO | D3 boundary/grant matrix/F-09/Stage2 approval unresolved. |
| S3-POL-B | NO-GO | D4 + TRUSTED_USER spec + V-11 continuity + grant matrix unresolved; highest continuity risk (C.7 kind transition). |
| S3-POL-C | NO-GO | V-06/F15/A-01/V-11/N-04/R-05/V-04 unresolved. |
| S4-GRANT | NO-GO | Depends on completed S3 + approved grant matrix + F-09 acceptance. |
| S5-G2 | NO-GO | Reconciled env/criteria/slice readiness/anchor constraints unresolved; execution not in this task. |

---

## 10. S1-DESIGN exit assessment

S1-DESIGN is **NOT complete enough to exit** in the sense of authorizing any implementation slice or rehearsal.

Precise remaining design blockers (all recorded in Section 7/8):

- Owner decisions required: D3, D4, V-04, B-02, T-02, T-03, N-02 (rehearsal exception/rollout), N-04/R-05/F-14, F-09, F-11, A-01 enforcement/mismatch/rejection audit, V-11 technical closure, G2 scope numeric expected-set precision (G2-01/02/03 wording + owner acceptance), post-revoke EXECUTE grant set, ANCHOR-1/3/4/5/7 (ANCHOR-2 narrow approved; ANCHOR-6 BLOCKED), O10/G2-20.
- Unresolved owner dispositions for CL-02 and CL-12 (recorded as UNRESOLVED - OWNER DISPOSITION REQUIRED).
- Unresolved technical prerequisite specs: kind-aware `TRUSTED_USER()` helper, exact post-revoke EXECUTE grant matrix, F15/A-01 platform actor identity contract, reconciled disposable environment definition.
- CL-21's production-readiness impact is YES - BLOCKS (correct per Revision-3.7) because G2-closed is a mandatory production-readiness prerequisite and CL-21 blocks G2 closure; overall production readiness remains NOT ESTABLISHED.

---

## 11. S2-REH GO/NO-GO assessment

S2-REH is **NO-GO**. Exact conditions that prevent GO:

1. Remaining mandatory O12 prerequisites must be reconciled against the authoritative decision register (register addendum line 619; slice prerequisite reconciliation section 1).
2. Required unresolved decisions include at minimum: D3 rehearsal boundary, D4, V-06/F15 cutover, A-01 enforcement/mismatch/rejection audit, V-11 technical closure, N-04/R-05, F-09 rollback acceptance, N-02 rehearsal exception recording (if the rehearsal scope depends on it), and the G2-01/02/03 criterion text update + owner acceptance prerequisite (recorded in Section 7).
3. The "reconciled disposable PostgreSQL environment" definition is unresolved (needed for OWN-03 and for any G2 execution).
4. No slice-level implementation authorization exists; OWN-01/OWN-03 are bounded in principle only and do not authorize any execution slice.

---

## 12. G2 execution and closure prerequisites

G2 execution prerequisites:

- OWN-03 execution scope against a reconciled disposable PostgreSQL environment (OWN-03 approved; environment definition still unresolved).
- OWN-02 numeric expected-set precision reconciled; G2-01/02/03 criterion text updated and owner-accepted (register line 367).
- S2-REH baseline capture and applicable O12 cutover rehearsal slices (S3-POL-A/B/C, S4-GRANT) completed on the disposable environment with evidence.
- All unresolved owner decisions affecting tested paths resolved (D4, N-04/R-05, V-04, V-06/F15, A-01, V-11 technical closure, F-09, F-11 as applicable).
- ANCHOR decisions (ANCHOR-1/3/4/5/7; ANCHOR-6 grant blocked until prerequisites satisfied).
- Evidence storage/indexing and ANCHOR-2 (narrow) custody planning.

G2 closure prerequisites (OWN-11):

- Completed approved implementation.
- Required security tests executed.
- Acceptance criteria passed (including G2-01..04 numeric agreement with the reconciled expected set).
- Supporting evidence recorded and reviewed.
- No unresolved blocking finding remains within G2 scope (CL-02/CL-12 owner dispositions required; CL-21 resolved per Revision-3.7 but G2 criterion wording must be owner-accepted).

---

## 13. Production-readiness conclusion

ClinicFlow is **not** production-ready and not suitable for a production pilot.

Authoritative basis: `docs/security/CLINICFLOW_POST_COMPETITOR_SECURITY_CONSOLIDATION.md` Section 11 (lines 165-176) "Production readiness acceptance criteria" states "Production/pilot Go requires all of the following (no exceptions):" and lists, among others, "G2 closed with accepted criteria and archived evidence (including negative cross-tenant/forgery tests)". Line 190 prohibits claiming production readiness and closing G1/G2/O12/WP1 gates before the evidence for that stage exists. `ClinicFlow_Evolution_Blueprint.md:105` states "Production readiness requires evidence, not merely implemented."

CL-21's production-readiness impact is YES - BLOCKS (per Revision-3.7) because CL-21 blocks G2 closure and G2 closure is a mandatory production-readiness prerequisite.

---

## 14. Recommended next action

The single next action is a documentation/decision reconciliation task (S0-DEC / S1-DESIGN), specifically:

1. Record in the authoritative register: OWN-02 numeric expected set precision (head `b5c100000001`, 29 public relations, 28 RLS-enabled, 0 forced, 33 policies, `alembic_version` RLS off) and the G2-01..04 re-evaluation rule; record the rehearsal exception for N-02 (or confirm not applicable); clarify the D3 rehearsal boundary; record F-09 rollback-risk acceptance for disposable rehearsal only; confirm F-11 disabled/fail-closed for rehearsal; and capture the remaining owner decisions (D4, N-04/R-05, V-04, B-02, T-02, T-03, A-01 enforcement/mismatch/rejection audit, V-11 technical closure plan, post-revoke EXECUTE grant matrix, kind-aware `TRUSTED_USER()` spec, F15/A-01 platform actor contract, reconciled disposable environment definition, ANCHOR-1/3/4/5/7, O10/G2-20, and owner dispositions for CL-02 and CL-12).
2. Then produce the S1-DESIGN design closure artifact (docs-only).
3. No implementation, rehearsal, G2 verification or gate closure action may be taken in this task.

---

## 15. Limitations and unverified claims

- Read-only inspection only; no DB connections, no SQL, no migrations, no tests, no evidence commands, no production/staging access.
- No runtime/catalog verification performed; repository state is not deployed-state proof.
- No owner decision was created or inferred; all approvals listed are those recorded in the authoritative records.
- Contradictions (e.g. Revision-3.5's CL-21 production-readiness "No" classification, corrected by Revision-3.7; Rev3.4's CL-02/CL-12 "None" blocking impact, superseded by Revision-3.6/3.7 "UNRESOLVED - OWNER DISPOSITION REQUIRED") are recorded in the cited sections.
