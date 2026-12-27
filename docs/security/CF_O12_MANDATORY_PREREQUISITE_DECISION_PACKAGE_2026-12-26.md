# CF-O12 Mandatory-Prerequisite Decision Package

**Task ID:** CF-O12-MANDATORY-PREREQUISITE-DECISION-PACKAGE-2026-12-26
**Date:** 2026-12-26
**Mode:** READ-ONLY REPOSITORY INSPECTION + ONE NEW PROPOSED DOCUMENT
**Status:** DECISION PACKAGE PROPOSAL - NOT APPROVED
**Implementation authorization:** NOT GRANTED
**Database rehearsal authorization:** NOT GRANTED (S2-REH remains NO-GO)
**Gate closure:** NOT AUTHORIZED (O12/G1/G2 remain not closed)

---

## 1. Document status and authorization disclaimer

- Target: `docs/security/CF_O12_MANDATORY_PREREQUISITE_DECISION_PACKAGE_2026-12-26.md`
- Status: decision package proposal only.
- This task is documentation-only. It does not modify Revision-3.4, Revision-3.5, Revision-3.6, Revision-3.7, the exit assessment, the consolidated decision register, the owner decision record, or any earlier document.
- Non-authorization statement: no implementation, runtime verification, database/catalog access, rehearsal, test execution, gate closure or owner decision is granted by this document.

Required state vocabulary used in this document:

- **APPROVED** - an owner-approved decision exists in the authoritative record.
- **UNRESOLVED** - the decision, design or evidence is not settled in the authoritative record.
- **BLOCKED** - the item cannot be satisfied until another unresolved item or owner action is done.
- **NOT VERIFIED** - source or permitted evidence is insufficient; no assumption is made.
- **NOT AUTHORIZED** - no authorization exists for the described action.

---

## 2. Executive conclusion

The smallest mandatory prerequisite set for a future narrowly scoped first O12 implementation/rehearsal slice is: (1) record the D3 rehearsal boundary (exact "approved O12 migration changes" inventory for the disposable rehearsal); (2) record F-09 rollback-risk acceptance for the disposable rehearsal window; (3) record the N-02 rehearsal exception (or confirm not applicable); (4) resolve the kind-aware `TRUSTED_USER()` contract only if the first slice touches user/self/membership policies; (5) produce an explicit owner-approved post-revoke EXECUTE grant matrix if the first slice revokes legacy getter grants; and (6) confirm the "reconciled disposable PostgreSQL environment" definition for any execution. The numeric expected-set precision for G2-01/02/03 and the corrected G2-01/02/03 wording with owner acceptance do NOT block the first narrow O12 implementation/rehearsal slice; they block only G2 verification, acceptance and closure. Baseline preparation (read-only inspection/documentation) is GO with no new prerequisites beyond recording the facts already source-confirmed.

---

## 3. Current authoritative approval and gate status

| Item | Status | Basis |
|---|---|---|
| OWN-11 | **APPROVED** | Security gate closure rules: gate CLOSED only after approved implementation complete + required tests executed + acceptance criteria passed + evidence recorded/reviewed + no unresolved blocking finding in scope. (CF_OWNER_DECISION_2026-12-25_01.md; register addendum lines 601-608.) |
| OWN-02 | **APPROVED** (high-level) | Authoritative G2 expected evidence set and explicit acceptance criteria approved. Does not close G2; does not provide numeric precision (G2-01/02/03 wording update + owner acceptance still required). |
| OWN-01 | **APPROVED - BOUNDED SCOPE** | Local disposable PostgreSQL DB rehearsal for approved O12 trusted-context cutover only (approved O12 migration changes; minimal app wiring; removal of legacy GUC-based policy dependence within approved inventory; explicitly approved EXECUTE grants/revokes; migration, rollback and security verification; no production DB, no FORCE RLS unless separately authorized, no gate closure). |
| OWN-03 | **APPROVED - DISPOSABLE ENVIRONMENT ONLY** | Complete approved G2 verification scope against reconciled disposable PostgreSQL environment; no production data/control modification; G2 closure requires separate evidence review under OWN-11. |
| Combined boundary | Recorded in both the standalone record and the register addendum (lines 610-613): the four decisions jointly authorize preparation and execution of the bounded O12 rehearsal and associated authorized G2 verification; they do NOT authorize production deployment, production DB migrations, full WP1, D7 production/HA, unapproved O12 architectural changes, automatic closure of O12/G1/G2, feature expansion, or commit/push without separate instruction. |
| S1-DESIGN | NOT ESTABLISHED (exit assessment: NOT complete enough to exit) | Multiple mandatory prerequisites unresolved. |
| S2-REH | **NO-GO** | Mandatory O12 prerequisites unreconciled; no execution slice authorized. |
| S3-POL-A / S3-POL-B / S3-POL-C | NO-GO (candidate slices; no authorization) | Design/slice prerequisites unresolved. |
| S4-GRANT | NO-GO | Depends on completed S3 slices + approved grant matrix + F-09 acceptance. |
| S5-G2 | NO-GO | Reconciled env/criteria/slice readiness/anchor constraints unresolved. |
| O12 | **UNRESOLVED** (register gate verdict: "O12 is NOT IMPLEMENTATION-READY"). |
| G1 | **OPEN** (not closed). |
| G2 | **OPEN** (0 PASS / 3 FAIL / 3 PARTIAL / 1 BLOCKED / 13 NOT RUN per G2 evidence report; G2-01/02/03 remain FAIL pending criterion text updates). |
| Production readiness | **NOT ESTABLISHED** (authoritative production readiness criteria require G2 closed etc.; CL-21's production-readiness impact is YES - BLOCKS per Revision-3.7). |

---

## 4. Three-activity dependency separation

Activity 1 - O12 baseline preparation (read-only inspection/documentation; no DB connection, no rehearsal execution):
- What can be inspected or documented without changing the database or executing a rehearsal: source/migration review, existing evidence records (Stage-0 read-only evidence, G2 evidence report correction note), reconciliation docs.
- Baseline impact by CL: only source-confirmed facts (CL-01 non-pairwise predicate; CL-02 nullable PID-array contract; CL-12 helper semantics) are established; CL-03, CL-04, CL-14, CL-27 require deployed catalog access (NOT APPLICABLE for baseline); CL-02/CL-12 remain UNRESOLVED pending owner disposition; CL-21's G2-01/02/03 precision is a baseline prerequisite (see Section 5).
- Baseline prep GO with no new owner decisions required, except recording the numeric expected-set precision for G2-01/02/03 if the baseline capture is used to establish the reconciled env.

Activity 2 - First narrow O12 implementation/rehearsal slice:
- Candidate (conservatively): S3-POL-A staff tenant policy rewrite rehearsal (selected tables; no membership/public/platform actor) per the slice prerequisite reconciliation.
- Minimum mandatory prerequisites: D3 rehearsal boundary; F-09 rollback-risk acceptance for disposable rehearsal; N-02 rehearsal exception recording (or confirmation not applicable); Stage-2 design approval/conditions for the touched slice (including kind continuity review for touched paths); explicit grant matrix if the slice revokes legacy getter grants; V-11/A-01 not worsened but not required unless lifecycle paths are touched; TRUSTED_USER contract only if user/self/membership policies are touched (CL-11, CL-16/D4).

Activity 3 - G2 verification and closure:
- Additional prerequisites beyond Activity 2: G2-01/02/03 criterion text update + owner acceptance (numeric expected-set precision: head `b5c100000001`, 29 public relations, 28 RLS-enabled, 0 forced, 33 policies, `alembic_version` RLS-off; historical checkpoint `d2e4f7a1b903`); complete O12 rehearsal evidence (S2-REH baseline, S3-POL-A/B/C, S4-GRANT as applicable); ANCHOR decisions (ANCHOR-1/3/4/5/7; ANCHOR-6 grant BLOCKED until prerequisites); D4/V-04 for G2-11; O10 owner decision for G2-20; CL-02/CL-12 owner dispositions; all other unresolved owner decisions for tested paths.

---

## 5. G2-01/02/03 dependency determination

Controlling source: `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md` line 9 (correction note: expected head is `b5c100000001`, historical checkpoint `d2e4f7a1b903`; counts: 29 public relations, 28 RLS-enabled, 0 forced, 33 policies) and `docs/security/CF_O12_SLICE_PREREQUISITE_RECONCILIATION_2026-12-25.md` (S2-REH row: mandatory prerequisites include "OWN-02 numeric precision").

Findings:

- The numeric expected-set precision (head, relation/policy/RLS counts) is a mandatory prerequisite for the S2-REH baseline capture (Activity 1) per the slice prerequisite reconciliation.
- It does NOT block the first narrow O12 implementation/rehearsal slice (Activity 2) in the slice prerequisite analysis (S3-POL-A prerequisites do not include G2-01/02/03 precision).
- The corrected G2-01/02/03 wording with owner acceptance ("Revised criterion text and owner acceptance | G2 remains open", register line 367) blocks only G2 verification, acceptance and closure (Activity 3).

Conclusion: the G2-01/02/03 precision and wording/owner-acceptance prerequisite is split: it blocks Activity 1 (baseline capture prerequisites) and Activity 3 (G2), but not Activity 2 (first narrow O12 slice). No authoritative decision makes it a prerequisite for Activity 2.

---

## 6. CL-01 through CL-28 slice-impact matrix

Columns: Finding | Core issue | Baseline preparation impact | First O12 slice impact | G2 execution/closure impact | Required action | Decision owner

Impact labels: BLOCKS / DOES NOT BLOCK / CONDITIONAL / UNRESOLVED / NOT APPLICABLE.

| Finding | Core issue | Baseline prep impact | First O12 slice impact | G2 exec/closure impact | Required action | Decision owner |
|---|---|---|---|---|---|---|---|
| CL-01 | Cleanup predicate is not pairwise; cross-pair deletion logically possible; safe-design property (pairwise matching) unestablished. | DOES NOT BLOCK | CONDITIONAL (design change approval (pairwise matching) required if pairwise matching is required) | BLOCKS (all eight gates Yes) | Design change approval (pairwise matching) if pairwise matching is required. | Design owner (no recorded decision) |
| CL-02 | SQL permits `p_backend_pids IS NULL` (pid predicate skipped); only production caller known to pass arrays. | DOES NOT BLOCK | UNRESOLVED | UNRESOLVED (all eight dimensions) | Owner disposition for CL-02. | Project Owner (owner disposition) |
| CL-03 | Effective deployed caller of the `session.py:209` cleanup call unknown. | NOT APPLICABLE (requires deployed catalog inspection) | DOES NOT BLOCK (deployed-state verification only; not a slice prerequisite) | BLOCKS (Rev3.4: All Yes) | Deployed catalog inspection (catalog query showing invoking role). | None (deployed-state verification) |
| CL-04 | `clinicflow_public` ownership, membership and effective privileges unverified (source-defined inventory only). | NOT APPLICABLE (requires deployed catalog) | DOES NOT BLOCK | BLOCKS (Rev3.4: All Yes) | Catalog snapshot (ACL, ownership, role attributes, memberships). | None (deployed-state verification) |
| CL-05 | JWT `sub` vs database session-user binding not established. | DOES NOT BLOCK | DOES NOT BLOCK (design decision; not a slice prerequisite unless request paths change) | BLOCKS (Rev3.4: All Yes) | Design decision on binding rule; documented binding rule and tests. | Design owner |
| CL-06 | Revocation immediacy and user freshness contract open (trusted getters do not recheck). | DOES NOT BLOCK | CONDITIONAL (V-11 technical closure implementation required if lifecycle paths are touched) | BLOCKS (Rev3.4: All Yes) | V-11 technical closure implementation (separate authorization) if lifecycle paths touched. | V-11 technical closure owner (technical validation) |
| CL-07 | Membership and clinic freshness contract open (only admin helper rechecks membership/clinic status). | DOES NOT BLOCK | CONDITIONAL (V-11 technical closure implementation required if freshness contracts touched) | BLOCKS (Rev3.4: All Yes) | V-11 technical closure implementation (separate authorization) if freshness contracts touched. | V-11 technical closure owner (technical validation) |
| CL-08 | Full invalidation call coverage not established (user deactivation/membership/clinic deactivation/password reset have no invalidation calls in inspected scope). | DOES NOT BLOCK | CONDITIONAL (design decision on missing invalidation calls) | BLOCKS (Rev3.4: All Yes) | Design decision on missing invalidation calls. | Design owner |
| CL-09 | Implementation of `clock_timestamp()` expiry not established (inspected checks use transaction-start `now()`). | DOES NOT BLOCK | CONDITIONAL (V-11 technical closure implementation required if expiry semantics changed) | BLOCKS (Rev3.4: All Yes) | V-11 technical closure implementation (separate authorization) if expiry semantics changed. | V-11 technical closure owner (technical validation) |
| CL-10 | Uniqueness per backend instance and PID reuse handling unestablished. | DOES NOT BLOCK | CONDITIONAL (design decision on PID reuse handling) | BLOCKS (Rev3.4: All Yes) | Design decision. | Design owner |
| CL-11 | TRUSTED_USER contract for remaining paths open (only `users_read_self`/`users_update_self` change to `TRUSTED_USER()`; other paths remain clinic-context-only). | DOES NOT BLOCK | CONDITIONAL (owner approval required for the two policy changes; not required for staff-policy-only slice S3-POL-A) | BLOCKS (Rev3.4: All Yes) | Approve the two policy changes or accept clinic-context staff-lookup failure. | Project Owner (owner approval for policy changes) |
| CL-12 | Policy-usage completeness (do the RLS policies actually use the trusted helpers?) and deployed-state verification unverified; source-confirmed helper semantics only. | DOES NOT BLOCK | UNRESOLVED | UNRESOLVED (all eight dimensions) | Owner disposition for CL-12. | Project Owner (owner disposition) |
| CL-13 | `authz_issuer` / `app_runtime` separation not established. | DOES NOT BLOCK | DOES NOT BLOCK (role model decision; not a slice prerequisite unless platform/public paths touched) | BLOCKS (Rev3.4: All Yes) | Design decision on role model. | Design owner |
| CL-14 | Post-revoke EXECUTE matrix not established. | NOT APPLICABLE (requires catalog) | DOES NOT BLOCK (grant matrix needed for S4-GRANT later) | BLOCKS (Rev3.4: All Yes) | Catalog inspection; catalog query of EXECUTE matrix; exact role-by-role grant matrix. | None (deployed-state verification); grant matrix owner approval for S4-GRANT |
| CL-15 | V-06/F15 audit actor provenance cutover open; V-12 stale docstring correction deferred. | DOES NOT BLOCK | CONDITIONAL (F15 cutover not required for staff-policy-only slice, but must not be worsened) | BLOCKS (Rev3.4: All Yes) | F15 cutover implementation (separate authorization) if platform/audit paths touched; V-12 stale docstring correction deferred (design decision). | F15 cutover owner; V-12 correction owner (design decision) |
| CL-16 | D3 final resolution boundaries (non-rehearsal scope) and D4 suspended-clinic semantics pending. | DOES NOT BLOCK | CONDITIONAL (D3 boundary mandatory for first slice; D4 not directly required for S3-POL-A but must confirm no membership semantics change) | BLOCKS (Rev3.4: All Yes) | D3 rehearsal boundary recording; D4 owner decision (if membership paths touched). | Project Owner (D3, D4) |
| CL-17 | V-11 technical closure open (policy selections confirmed; engineering validation and implementation evidence absent). | DOES NOT BLOCK | CONDITIONAL (V-11 technical closure not required for S3-POL-A but must not be worsened) | BLOCKS (Rev3.4: All Yes) | V-11 technical closure implementation (separate authorization) if freshness/invalidation paths touched. | V-11 technical closure owner (technical validation) |
| CL-18 | N-04/R-05/F-14 public-write selection (Option A DB-enforced union vs Option B app-only allowlist) unselected; union predicate design (`STAFF OR PUBLIC`) retained; Alternative B retained. | DOES NOT BLOCK | DOES NOT BLOCK (public-write selection not required for staff-policy-only slice) | BLOCKS (Rev3.4: All Yes) | A/B decision. | Project Owner (A/B selection) |
| CL-19 | F-09 rollback risk acceptance pending; F-11 worker boundary decision pending. | DOES NOT BLOCK | CONDITIONAL (F-09 rollback acceptance required for any migration rehearsal; F-11 not applicable to staff-policy-only slice if unchanged) | BLOCKS (Rev3.4: All Yes) | Owner explicit rollback risk acceptance for disposable rehearsal window; F-11 owner decision if worker path touched. | Project Owner (F-09 acceptance, F-11 decision) |
| CL-20 | V-04 clinic boundary precision not established. | DOES NOT BLOCK | DOES NOT BLOCK (V-04 audit boundary; not a slice prerequisite unless audit privileges/writer changed) | BLOCKS (Rev3.4: All Yes) | Owner selects A/B if audit boundary changed. | Project Owner (V-04) |
| CL-21 | OWN-02 numeric acceptance criteria accepted at high level; G2-01/02/03 criterion text updates remain FAIL pending criterion updates and require owner acceptance per register prerequisite. | DOES NOT BLOCK | DOES NOT BLOCK (G2 criterion precision/wording is G2-only; does not block the first narrow O12 slice) | BLOCKS (CL-21 blocks G2 closure, overall closure, production readiness per Revision-3.7) | G2-01/02/03 criterion text update + owner acceptance; numeric expected-set reconciliation. | Project Owner (owner acceptance for criterion text; numeric precision owner decision) |
| CL-22 | N-02 rehearsal exception / infrastructure (manifest, registry, heartbeat, `application_name` enforcement, cutover tool) absent; OWN-04 not formally recorded in the 2026-12-25 register addendum. | DOES NOT BLOCK | NOT APPLICABLE to isolated disposable rehearsal (with caveat); rehearsal exception recording recommended | BLOCKS (Rev3.4: All Yes) | Record explicit owner decision for rehearsal exception (OWN-04 equivalent) in authoritative register; infrastructure creation for rollout. | Project Owner (rehearsal exception record; infrastructure signatories) |
| CL-23 | ANCHOR-1 final wording outstanding; ANCHOR-3/4/5/7 NEED OWNER DECISION; ANCHOR-6 BLOCKED (later superseded for evidence scope only); ANCHOR-2 approved (narrow). | DOES NOT BLOCK | DOES NOT BLOCK (unless slice evidence anchoring requires it) | BLOCKS (Rev3.4: All Yes) | Owner decisions for ANCHOR-1, ANCHOR-3/4/5/7; ANCHOR-6 grant remains blocked until prerequisites. | Project Owner (ANCHOR decisions; ANCHOR-6 blocked) |
| CL-24 | O10 engineering recommendation only (NOT ACCEPTED); G2-20 BLOCKED. | DOES NOT BLOCK | DOES NOT BLOCK | BLOCKS (Rev3.4: All Yes; G2-20 BLOCKED) | Explicit owner decision for O10; G2-20 owner decision. | Project Owner (O10, G2-20) |
| CL-25 | G2-11 patient-level isolation NOT RUN (requires PT-HTTP/PT-DB). | DOES NOT BLOCK | DOES NOT BLOCK (G2-11 requires PT-HTTP/PT-DB; later) | BLOCKS (Rev3.4: All Yes) | Execute G2-11 on disposable env + PT-HTTP/PT-DB. | None (execution) |
| CL-26 | Runtime transaction/rollback evidence not executed (source establishes statement/transaction semantics only). | DOES NOT BLOCK | CONDITIONAL (rollback evidence required for the first O12 rehearsal slice, per OWN-01 permitted scope "migration, rollback and security verification") | BLOCKS (Rev3.4: All Yes) | Runtime rollback evidence on disposable DB; rollback transcript. | None (verification) |
| CL-27 | Required post-change catalog evidence absent (read-only Stage-0 S-00..S-16 and G2 E-00..E-12 executed only). | NOT APPLICABLE (requires catalog) | CONDITIONAL (post-change catalog evidence required for slice verification) | BLOCKS (Rev3.4: All Yes) | Post-change catalog hashes (SHA-256, timestamped). | None (catalog inspection) |
| CL-28 | Any additional blockers found: bounded by inspected scope only; broader completeness not established. | NOT APPLICABLE | NOT APPLICABLE | NOT APPLICABLE (all eight) | None within scope (broader completeness not established). | None |

---

## 7. Minimum mandatory prerequisites for the first narrow O12 slice

Candidate first slice (conservatively): S3-POL-A staff tenant policy rewrite rehearsal (selected tables; no membership/public/platform actor changes).

Mandatory prerequisites (all must be satisfied before any slice implementation/execution):

1. D3 rehearsal boundary recorded: exact "approved O12 migration changes" inventory for the disposable rehearsal (owner decision).
2. F-09 rollback risk acceptance recorded for the disposable rehearsal window (owner decision).
3. N-02 rehearsal exception recorded (or explicit confirmation that N-02 is not applicable to the isolated disposable rehearsal).
4. Stage-2 design approval/conditions for the touched slice (policy groups, expected changes, rollback constraints, required review).
5. Grant boundary: explicit role-by-role EXECUTE grant matrix for the touched slice (needed if any revoke/grant migration is part of the slice).
6. Kind continuity review for touched paths (for S3-POL-A, clinic-only predicates; TRUSTED_USER contract not required unless user/self/membership policies are touched).
7. V-11/A-01 not worsened; if lifecycle paths (CL-06/07/08/09) are touched, V-11 technical closure prerequisites apply.
8. Reconciliation of CL-02 and CL-12 owner dispositions is NOT required for S3-POL-A (they remain UNRESOLVED but do not block this slice).
9. CL-01 pairwise matching design approval is CONDITIONAL (only if cleanup identity changes are part of the slice).

Not required for S3-POL-A (deferred): D4 (unless membership policies touched), V-04 (unless audit paths touched), N-04/R-05 (unless public paths touched), V-06/F15/A-01 (unless platform/audit paths touched), O10/G2-20, G2-11, CL-26 runtime rollback evidence is required (rollback verification is in OWN-01 permitted scope for any migration slice).

---

## 8. Owner decisions requiring user input

Only decisions that genuinely require the user's decision are listed. Recommendations are proposals only.

| Decision ID | Exact unresolved question | Why it matters | Technically defensible options | Security and operational consequences | Recommended option (proposal) | Exact approval wording (proposal) |
|---|---|---|---|---|---|---|
| D3 | What are the final O12 resolution boundaries (ledger-backed cutover vs legacy acceptance) and the exact "approved O12 migration changes" inventory for the disposable rehearsal? | Sets the legal boundary of the first slice. | (A) Narrower rehearsal inventory; (B) full cutover inventory. | Narrower limits blast radius; broader increases risk. | Narrower rehearsal inventory. | "I approve the D3 boundary as: [narrow inventory], for the isolated disposable PostgreSQL rehearsal only, with no production changes." |
| D4 | What are the suspended-clinic and active-membership semantics for membership/admin access and helper behavior? | Affects membership policy/helper cutover correctness. | (A) Suspended-clinic membership/admin access revoked; (B) suspended-clinic semantics per current helper behavior. | (A) stricter; (B) preserves current behavior. | (A) if membership paths are touched. | "I approve the D4 semantics as: [choice], to be recorded in the authoritative register." |
| CL-02 owner disposition | Does any source-level caller may pass NULL for `p_backend_pids`? Is the nullable SQL contract the intended contract? | Determines whether CL-02 is a real contract gap. | (A) NULL allowed and intended; (B) NULL must be rejected by contract change. | (A) preserves current SQL; (B) removes the gap. | (A) if no caller needs NULL. | "I record the CL-02 disposition as: [choice]." |
| CL-12 owner disposition | Do the RLS policies actually use `trusted_clinic_user_id()` and `is_active_clinic_admin_for_clinic_context()`? Is policy-usage completeness established? | Determines whether CL-12 is a real policy gap. | (A) all required policies use the helpers; (B) some do not and need design. | (A) closes the gap; (B) requires policy design. | (A) if evidenced. | "I record the CL-12 disposition as: [choice]." |
| F-09 | Is the strict reverse downgrade (restoring GUC-based authorization) an accepted rollback risk for the disposable rehearsal window? | Required for any migration rehearsal. | (A) accepted for the rehearsal window; (B) not accepted. | (A) permits emergency rollback; (B) restricts rollback. | (A) for the rehearsal window with explicit trigger/expiry/monitoring. | "I accept the F-09 rollback risk for the disposable rehearsal window as: [choice]." |
| F-11 | What is the worker boundary/risk acceptance (tenant worker disabled/fail-closed or separate trusted worker design)? | Affects worker-path scope. | (A) disabled/fail-closed; (B) separate trusted worker design. | (A) safest; (B) enables worker. | (A) (deferred if worker path untouched). | "I approve the F-11 worker boundary as: disabled/fail-closed." |
| N-02 rehearsal exception | Is the N-02 rehearsal exception (OWN-04 equivalent) recorded for the isolated disposable rehearsal? | Determines whether N-02 blocks the rehearsal. | (A) recorded as exception for isolated disposable rehearsal; (B) not applicable. | (A) allows rehearsal; (B) blocks if required. | (A) if required by the rehearsal design. | "I record the N-02 rehearsal exception as: [choice]." |

Other decisions (D4, N-04/R-05, V-04, B-02, T-02, T-03, A-01 details, V-11 technical closure plan, post-revoke EXECUTE grant matrix, ANCHOR-1/3/4/5/7, O10/G2-20) are listed in the outstanding decision register of the exit assessment; they are not mandatory for the first narrow O12 slice unless the slice touches the corresponding paths.

---

## 9. Technical contracts requiring review

Separate technical design questions from owner decisions. None is approved by this document.

| Contract | Existing source-confirmed behavior | Unverified assumptions | Proposed technical contract (proposal) | Required evidence | Mandatory for first narrow O12 slice? |
|---|---|---|---|---|---|
| Kind-aware `TRUSTED_USER()` semantics | Current `trusted_user_id()` is kind='user' only (`b5c100000001:36-51`); Stage 2 design resolves kind-aware continuity (R-01/F-01) but it is NOT IMPLEMENTED; users self policies deny in clinic context unless a kind-aware helper is used (Stage-2 design). | Exact signature, accepted kinds, NULL/ambiguity behavior, search_path, owner, grants. | Define exact SQL contract for a kind-aware user identity helper (e.g. `TRUSTED_USER()` semantics across user/clinic contexts) with fail-closed NULL behavior. | Positive/negative tests on disposable DB (user self-read/update before and after clinic binding). | CONDITIONAL (required if user/self/membership policies are touched; not required for S3-POL-A). |
| JWT subject vs database session user binding | No explicit comparison between JWT `sub` and session user in inspected path. | Binding enforcement design. | Define the binding rule and mismatch rejection behavior. | Source review (complete) + design decision + tests. | DOES NOT BLOCK (design decision; not slice prerequisite unless binding paths touched). |
| F15/A-01 platform actor provenance | `platform_set_clinic_status` still writes `app.current_user_id()` for the audit actor (Stage-2 design requires using the same trusted identity as the authorization gate). | Exact replacement expression, freshness requirement, fail-closed behavior when trusted identity missing. | Specify exact actor source, fail-closed rule, and same-operation freshness/A01 linkage. | Source evidence + negative tests (forged-GUC differential). | DOES NOT BLOCK for S3-POL-A (platform/audit paths not touched). |
| Effective EXECUTE privilege matrix after revocation | Legacy getters are PUBLIC-executable (Stage-0 facts); trusted getters are definer-owned with explicit grants; post-revoke EXECUTE set PENDING. | Exact role-by-role grant/revoke set. | Specify DDL for compatibility shim (or removal), ownership, search_path, ACL, and rollback. | ACL re-capture; negative probes (unauthorized role cannot call; authorized roles can). | DOES NOT BLOCK for S3-POL-A unless revoke/grant migration is in scope; BLOCKED for S4-GRANT. |
| `authz_issuer` / `app_runtime` separation | No evidenced `authz_issuer` role in inspected source. | Role model decision. | Documented role model. | Source/catalog review. | DOES NOT BLOCK (not slice prerequisite unless platform paths touched). |
| V-11 freshness and revocation semantics | Policy selections confirmed (V11-G1/T1/C1/R1); technical closure open; revocation sets `revoked_at`; trusted getters do not recheck. | Engineering validation and implementation evidence. | Define runtime tests for freshness/invalidation/revocation immediacy. | Runtime tests on disposable DB. | CONDITIONAL (required if lifecycle paths touched). |
| CL-01 pairwise cleanup behavior | Predicate is not pairwise (independent membership tests); cross-pair deletion logically possible. | Safe-design property (pairwise matching) unestablished. | Define whether pairwise matching is required (design change approval). | Runtime test (mixed tuple / cross-pair test) on disposable DB. | CONDITIONAL (only if cleanup identity changes are in scope). |
| Public-path and worker-path scope | N-04/R-05 (public-write A/B), F-11 (worker boundary), V-04 (audit boundary) unselected. | Selection decisions. | Owner selections. | Runtime tests. | DOES NOT BLOCK for S3-POL-A (staff-policy-only). |

---

## 10. Rehearsal environment and evidence prerequisites

Minimum requirements for a future bounded local disposable PostgreSQL rehearsal (per OWN-01/OWN-03 boundaries; no execution in this task):

- Exact disposable environment identity and isolation: local container/image/version, migration head apply (current expected head `b5c100000001`; historical checkpoint `d2e4f7a1b903` retained as documented), seed/role setup, evidence capture path. (Reconciled env definition currently UNRESOLVED.)
- Baseline migration head and object/policy/role/grant inventory: 29 public relations, 28 RLS-enabled, 0 forced, 33 policies, `alembic_version` RLS-off (from G2 evidence report correction note and Stage-0 facts: 4 trusted policies already cut over; 27 legacy-dependent policies to rewrite).
- Required pre-change evidence: read-only Stage-0 baseline capture (S-00..S-16), ACL/policy/function inventory, legacy vs trusted getter facts (caller-settable legacy getters; trusted getters ignore caller GUCs).
- Approved change boundary: only the slice-approved changes (e.g., S3-POL-A selected table policy rewrites); no production DB, no FORCE RLS changes unless separately authorized.
- Rollback and recovery boundary: strict reverse downgrade to exact prior expressions/grants; F-09 rollback acceptance recorded; rollback transcript required.
- Required post-change catalog and runtime evidence: post-change catalog hashes (SHA-256, timestamped); policy/function/grant state; negative tests for the slice (forged GUC, cross-tenant, NULL/fail-closed cases); cleanup behavior evidence.
- Evidence preservation and independent review requirements: logs, timestamps, evidence artifacts preserved; independent review under OWN-11 for any gate closure.

---

## 11. G2-only and later-gate prerequisites

Additional (beyond the first narrow O12 slice) prerequisites for G2 execution, G2 closure and production readiness:

- G2-01/02/03 numeric expected-set precision owner acceptance (head `b5c100000001`, 29 public relations, 28 RLS-enabled, 0 forced, 33 policies) and corrected G2-01/02/03 wording with owner acceptance (register line 367).
- Complete O12 rehearsal evidence (S2-REH baseline, S3-POL-A/B/C, S4-GRANT as applicable).
- D4, N-04/R-05, V-04, V-06/F15, A-01, V-11 technical closure, F-09, F-11, N-02 rollout, CL-02/CL-12 owner dispositions, as required by the tested paths.
- ANCHOR decisions (ANCHOR-1/3/4/5/7; ANCHOR-6 grant BLOCKED until prerequisites satisfied).
- O10 owner decision for G2-20.
- G2-11 patient-level isolation (PT-HTTP/PT-DB) execution.
- Runtime transaction/rollback evidence (CL-26) and post-change catalog evidence (CL-27).
- Production-readiness criteria: G2 closed with accepted criteria and archived evidence (including negative cross-tenant/forgery tests) is mandatory for production readiness (CLINICFLOW_POST_COMPETITOR_SECURITY_CONSOLIDATION.md Section 11, line 169).

---

## 12. Explicitly deferred / non-applicable issues

The following are recorded as deferred or not applicable to the first narrow O12 slice (candidate S3-POL-A), unless the slice touches the corresponding paths:

- D4 (unless membership policies touched).
- V-04 (unless audit privileges/writer changed).
- N-04/R-05/F-14 (unless public paths touched).
- F-11 (if worker path unchanged; staff-policy-only rehearsal slice).
- V-06/F15/A-01 (unless platform/audit paths touched).
- O10/G2-20 (G2-only).
- G2-11 (G2-only; requires PT-HTTP/PT-DB).
- CL-26 runtime rollback evidence is required for the first slice (rollback verification is in OWN-01 permitted scope), but full transaction/rollback evidence for G2-26 is G2-only.
- CL-27 post-change catalog evidence is required for the first slice verification, but the "broader completeness" claim of CL-28 remains bounded NOT APPLICABLE.
- CL-05 binding design, CL-13 role model, CL-18 A/B selection, T-02, T-03, B-02: deferred (design decisions; not slice prerequisites for S3-POL-A).

---

## 13. Recommended dependency sequence

1. Record D3 rehearsal boundary (owner decision).
2. Record F-09 rollback-risk acceptance for disposable rehearsal (owner decision).
3. Record N-02 rehearsal exception (or confirm not applicable) (owner decision).
4. Produce the S1-DESIGN design closure artifact for the candidate slice (docs-only): policy group inventory, change boundary, rollback constraints, required review; resolve CL-01 pairwise design approval if cleanup identity changes are in scope.
5. Owner decisions still required for deferred matters (D4, N-04/R-05, V-04, B-02, T-02, T-03, A-01 details, V-11 technical closure plan, post-revoke EXECUTE grant matrix, ANCHOR-1/3/4/5/7, O10/G2-20) - record when the corresponding paths are in scope.
6. Only after 1-5 are reconciled and separately reviewed: propose a single bounded disposable-DB rehearsal slice (candidate S3-POL-A) with explicit migration/test/rollback/evidence checklist for owner authorization.
7. No G2 execution/closure action may be taken in this task.

---

## 14. Open questions and source limitations

Open questions:

- Exact D3 rehearsal boundary wording.
- F-09 rollback acceptance scope.
- N-02 rehearsal exception recording.
- Kind-aware `TRUSTED_USER()` contract (if user/self/membership policies touched).
- CL-02 and CL-12 owner dispositions (no explicit register disposition exists).
- G2-01/02/03 numeric expected set owner acceptance and corrected wording.

Source limitations:

- The Stage-0 evidence file path is `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` (not `CF_SEC_1_C_STAGE0_EVIDENCE.md`).
- Stage-0 evidence establishes source/migration-level facts only; it is not deployed-state proof.
- No database connection was made; no deployed catalog state was inspected in this task.
- Where documents conflict (e.g., Rev3.4's CL-02/CL-12 "None" blocking impact vs Rev3.6/Rev3.7 "UNRESOLVED - OWNER DISPOSITION REQUIRED"), both are recorded; the controlling authoritative source for owner dispositions is the consolidated register (which contains none for CL-02/CL-12).

---

## 15. Final GO/NO-GO determination for each activity

| Activity | Determination | Rationale |
|---|---|---|
| Baseline preparation (read-only inspection/documentation) | **GO (docs-only)** | Source-confirmed facts available; no new prerequisites except recording G2 numeric precision for the baseline record (if used) and the bounded CL-28 statement. |
| First narrow O12 implementation/rehearsal slice (candidate S3-POL-A) | **NO-GO** | Mandatory prerequisites (D3 boundary, F-09 acceptance, N-02 exception, Stage-2 design approval) unresolved; no slice authorization exists. |
| G2 verification | **NO-GO** | Requires completed O12 rehearsal evidence, G2-01/02/03 wording update + owner acceptance, numeric expected-set owner acceptance, ANCHOR decisions, and resolved prerequisites for tested paths. |
| G2 closure | **NO-GO** | Requires G2 evidence review under OWN-11 plus no unresolved blocking finding (CL-02/CL-12 owner dispositions still required). |
| Production readiness | **NOT ESTABLISHED** | Authoritative production readiness criteria require G2 closed with accepted criteria and archived evidence; none of that is established. |
