# CF-O12 Independent Audit - Focused Applicability Correction Pass

**Task ID:** CF-O12-APPLICABILITY-CORRECTION-2026-12-26
**Date:** 2026-12-26
**Mode:** READ-ONLY INSPECTION + ONE NEW REPORT DOCUMENT
**Status:** CORRECTION PASS REPORT - PROPOSAL ONLY
**Implementation authorization:** NOT GRANTED
**Database rehearsal authorization:** NOT GRANTED
**Gate closure:** NOT AUTHORIZED

---

## 1. Document status and non-authorization statement

- Target under review: `docs/security/CF_O12_DECISION_PACKAGE_INDEPENDENT_CONSISTENCY_AUDIT_2026-12-26.md`
- Status: this is a focused, source-backed correction and clarification pass on that audit. The original audit is preserved unchanged.
- The original Decision Package, the consolidated decision register and its addendum, the standalone owner decision record, Revision-3.4 through Revision-3.7, the exit assessment, the slice prerequisite reconciliation, and all other existing documents are not modified.
- Non-authorization statement: no implementation, runtime verification, database/catalog access, rehearsal execution, test execution, gate closure, deployment, migration, policy, grant, role, function, RLS change, or owner decision is granted by this pass or by the documents it summarizes.

Classification vocabulary used in this pass:

- SOURCE-CONFIRMED: supported by the cited authoritative source.
- PROPOSAL: a proposal, not an approved fact.
- UNRESOLVED: not settled in any authoritative source.
- NOT VERIFIED: could not be verified from permitted read-only sources.

---

## 2. Stage-2 conditions O12-S2-V-01 through O12-S2-V-11: applicability to S3-POL-A, S4-GRANT, and S2-REH / later G2 verification

Source: `docs/security/CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` (Stage 2 findings register, lines 260-272). The governing Stage-2 design artifact is `docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md` (proposal; not approved).

Applicability legend for the columns "S3-POL-A", "S4-GRANT", and "S2-REH / later G2 verification": "Yes (required)" means the condition is mandatory for that scope; "No (not required)" means the condition does not apply to that scope; "Conditional (scope-dependent)" means the condition applies only if the named scope's slice touches the affected path; "Unresolved" means no source basis exists to decide.

| Condition ID | Exact requirement or unresolved question | Source reference | S3-POL-A | S4-GRANT | S2-REH / later G2 verification | Required evidence | Owner approval / technical verification / unresolved | Consequence if unmet |
|---|---|---|---|---|---|---|---|---|
| O12-S2-V-01 | The policy inventory (33 policies) must be reconcilable from migrations and labeled as migration-source reconciled; a read-only deployed catalog snapshot is needed. Also: membership policies are legacy clinic-getter dependent while their admin helper body is trusted-but-kind-user-scoped. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 262; `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` S-01..S-07; migration grep of CREATE/DROP POLICY; Stage 2 D.1-D.4 | Conditional (policy inventory for the selected tables is needed to define the S3-POL-A rewrite scope; the full deployed head inventory is not required unless deployed-state proof is claimed) | No | Yes (baseline capture and G2 inventory evidence require the reconciled counts) | Migration-source reconciliation plus read-only deployed `pg_policies`/hash capture for S2-REH and G2; policy/label mapping | Technical verification for the migration-source reconciliation; deployed snapshot capture is evidence, not owner approval | False confidence about deployed state or helper safety |
| O12-S2-V-02 | The `TRUSTED_USER()` contract must be defined: exact signature, accepted kinds, NULL/ambiguity behavior, search_path, owner, grants, and test contract. Currently undefined. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 263; Stage 2 C.7/H.3/I.1 | No (not required for S3-POL-A; clinic-only predicates do not need the kind-aware user helper) | Conditional (only if user/self/membership/idempotency/notification paths are in S4 scope via the completed S3 slices) | No | Exact SQL contract plus positive/negative tests on disposable DB | Technical verification (contract definition is a design task; owner approval only if the contract changes policy behavior) | Wrong helper can widen access, break continuity, or fail closed unpredictably |
| O12-S2-V-03 | Kind transition makes `trusted_user_id()` NULL after clinic binding; paths relying on the trusted user-kind helper or A22 self policies must be proven on disposable DB before cutover; Stage 2 did not elevate this to a hard pre-cutover workflow gate. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 264; refs `a20000000001:228-249`, `f0a7c3b91d38:91-135`, `b4e7c2a91d38:91-135` | Conditional (kind continuity review is required for touched paths; the NULL-after-clinic-bind issue affects user/membership flows, not clinic-only staff policies unless those flows are exercised) | No (unless membership/user paths are in S4 scope) | Yes (S2-REH and G2 scopes require the continuity proof for affected flows) | Runtime positive/negative tests of user self-read/update, membership admin writes, clinic list before and after clinic binding | Technical verification (design resolution of the kind-aware helper is a design task; owner approval only if policy behavior changes) | Legitimate admin/membership/self-profile flows may fail closed; implementers may add unsafe fallback |
| O12-S2-V-04 | F15 actor replacement must specify the exact actor source (function), freshness requirement, and fail-closed behavior when trusted identity is missing. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 265; refs `d9c2e4b17f60:471-476,548-562,582-587`, `a21b00000001:29-41` | No (platform status/audit actor path is not touched by S3-POL-A) | No | Yes (F15 cutover in G2 scope requires the exact actor contract) | Source evidence plus negative tests (forged-GUC differential) | Technical verification (specification is a design task; owner approval only if the replacement changes authorization behavior) | Audit attribution remains forgeable/misleading or breaks attribution |
| O12-S2-V-05 | Legacy getter retirement plan must specify exact security contract: invoker/definer, owner, search_path, grants, argument-less signature behavior, and downgrade. "Delegate or retire" is too vague. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 266; refs `a6fc060e752a:26-38`, Stage 0 S-01, G2 ownership/ACL facts | No (S3-POL-A has no legacy getter grant revoke unless explicitly approved) | Yes (S4-GRANT revokes legacy getter grants) | No | Exact DDL for compatibility shim (or removal), ownership, search_path, ACL, and rollback; negative probes | Technical verification (grant matrix is separate; owner approval required for the revoke itself) | Bypass, privilege error, or production breakage |
| O12-S2-V-06 | Request-path coverage must be inventoried: raw `get_db()` and anonymous sessions are used by pre-auth/health/public paths; `create_platform_request_session` exists unused; explicit exception inventory required. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 267; refs `backend/app/api/deps.py:261-268`, `backend/app/db/session.py:590-605,638-660`, `backend/app/api/v1/auth.py:58,74,98,116,155,161`, `backend/app/api/v1/public.py:96,127,140,170`, `backend/app/api/v1/health.py:59,325,339` | No (S3-POL-A does not change request paths) | No | Yes (G2 scope requires the exception inventory) | Route inventory (trusted-required vs raw/anonymous/public); traces proving no tenant access before context | Technical verification | Context bypass, fail-closed outages, or accidental unaudited path |
| O12-S2-V-07 | Exact coexistence/migration for old helper `is_active_clinic_admin()` vs new `is_active_clinic_admin_for_clinic_context()`: ownership normalization and which policies/callers still reference the old helper; include D4 decision. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 268; refs `b5c100000001:60-81`, `b4e7c2a91d38:91-135`, `a21a00000001:32-47` | No (admin helper coexistence is not in S3-POL-A scope; D4 is a separate unresolved decision) | Conditional (only if admin paths are in S4 scope via completed S3 slices) | No | Helper migration matrix and deprecation condition; D4 decision record | Technical verification (migration matrix) + owner decision for D4 | Admin policy denial or inconsistent authorization semantics |
| O12-S2-V-08 | Trust boundary assumption: proof material remains unavailable to untrusted callers. Design caveat; must be documented. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 269; refs `f0a7c3b91d46:85-178`, `a20000000001:45-145` | No | No | No | Documentation of threat model (proof secrecy); no-logging and credential compartmentalization tests if rollout is authorized | Documentation (no owner approval needed for the caveat itself) | Attacker with valid proof can establish legitimate session context; boundary is not magic |
| O12-S2-V-09 | Pool/session reuse and cleanup-failure behavior are unproven; bounded TTL is fallback only; no runtime test/gate exists. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 270; refs `session.py:265-306`, `a23b00000001:38-99` | No (S3-POL-A does not change cleanup behavior) | No (unless cleanup in S4 scope) | No | Pooler-mode verification, cleanup-failure fault injection, stale-row negative tests on target topology | Technical verification (for later scopes) | Stale context authorization window or denial-of-service/fail-closed behavior |
| O12-S2-V-10 | Rollback plan must loudly state that strict reverse downgrade is a security regression to the legacy trust model; mark downgrade as owner-accepted security regression with explicit trigger/expiry/monitoring. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 271; refs `c2e8b47f1a63:157-195`, `a21a00000001:52-74`, `a21b00000001:46-65` | Conditional (strict reverse downgrade is required for any migration rehearsal; the security-regression aspect requires F-09 owner acceptance for the rehearsal window) | Yes (rollback for grant changes) | No | Rollback transcript; downgrade replay/hash comparison to baseline; explicit trigger/expiry/monitoring per F-09 acceptance | Owner acceptance (F-09) for the rehearsal window; technical verification for the rollback evidence | Silent restoration of known-weak model |
| O12-S2-V-11 | Policy inventory reconstruction is easy to miscount because migrations contain downgrade recreations and historical swaps; keep a generated head-catalog snapshot artifact in the future evidence phase. | `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md` line 272; refs migration grep; `a6fc060e752a:50` comment; Stage 2 D/B.2 | No (head-catalog snapshot artifact is a later evidence requirement) | No | Yes (S2-REH baseline capture and G2 evidence should use the generated snapshot) | Generated head-catalog snapshot artifact (SHA-256, timestamped) | Technical verification (artifact generation is evidence work) | Inventory drift |

---

## 3. CL-02 and CL-12: owner disposition versus slice prerequisites

Controlling sources: `docs/security/CF_O12_S1_DESIGN_REV3_6_GATE_IMPACT_AND_PRODUCTION_READINESS_RECONCILIATION_2026-12-25.md` (lines 36-60), Rev3.7 final matrix (lines 130-163), the Exit Assessment, and the Independent Consistency Audit (this pass's source).

For each finding, the eight requested items are answered.

### 3.1 CL-02

1. Why owner disposition remains unresolved: the SQL function `app.end_request_contexts(uuid, text[], integer[])` permits `p_backend_pids IS NULL`; when NULL, the pid predicate is skipped (`a23b00000001:68-72,80-82`). Input validation still requires `p_session_id` and `p_nonces` non-null and nonce count 1..64 with valid nonce format; `p_backend_pids` cardinality must equal nonce cardinality only when not NULL. The only inspected production caller (`backend/app/db/session.py:209`) always supplies a PID array. Whether any source-level caller may pass NULL, and the intended contract for the nullable PID-array input, are unverified. The consolidated register contains no explicit disposition for CL-02.
2. Blocks read-only baseline preparation: DOES NOT BLOCK (baseline preparation is source-level; no deployed access is required).
3. Blocks S2-REH: UNRESOLVED (Rev3.7 matrix records CL-02 as UNRESOLVED - OWNER DISPOSITION REQUIRED for the S2-REH gate dimension).
4. Independently blocks S3-POL-A: DOES NOT BLOCK (the first narrow O12 slice, candidate S3-POL-A, does not touch the cleanup function/caller; the slice prerequisite list does not include a CL-02 disposition requirement).
5. Blocks S4-GRANT: UNRESOLVED (Rev3.7 matrix records CL-02 as UNRESOLVED - OWNER DISPOSITION REQUIRED for the S4-GRANT gate dimension).
6. Blocks G2 execution: UNRESOLVED (Rev3.7 matrix records CL-02 as UNRESOLVED - OWNER DISPOSITION REQUIRED for the G2 execution dimension).
7. Blocks G2 closure and production readiness: UNRESOLVED (Rev3.7 matrix records CL-02 as UNRESOLVED - OWNER DISPOSITION REQUIRED for the G2 closure and production readiness dimensions).
8. What exact evidence or owner decision resolves it: a complete source review of all callers (are there callers that may pass NULL?) plus, if any caller can, a runtime test and an explicit owner disposition recorded in the consolidated register.

### 3.2 CL-12

1. Why owner disposition remains unresolved: policy-usage completeness is unverified (do the RLS policies actually use `trusted_clinic_user_id()` and `is_active_clinic_admin_for_clinic_context()`?), and deployed-state verification of helper semantics is not available from the permitted read-only sources. The consolidated register contains no explicit disposition for CL-12.
2. Blocks read-only baseline preparation: DOES NOT BLOCK (baseline preparation is source-level; the policy-usage question requires catalog/policy review).
3. Blocks S2-REH: UNRESOLVED (Rev3.7 matrix records CL-12 as UNRESOLVED - OWNER DISPOSITION REQUIRED for the S2-REH gate dimension).
4. Independently blocks S3-POL-A: DOES NOT BLOCK (the S3-POL-A scope does not require the CL-12 disposition; however, policy usage completeness for the selected tables is a verification item for that slice, not a proven blocker).
5. Blocks S4-GRANT: UNRESOLVED (Rev3.7 matrix records CL-12 as UNRESOLVED - OWNER DISPOSITION REQUIRED for the S4-GRANT gate dimension).
6. Blocks G2 execution: UNRESOLVED (Rev3.7 matrix records CL-12 as UNRESOLVED - OWNER DISPOSITION REQUIRED for the G2 execution dimension).
7. Blocks G2 closure and production readiness: UNRESOLVED (Rev3.7 matrix records CL-12 as UNRESOLVED - OWNER DISPOSITION REQUIRED for the G2 closure and production readiness dimensions).
8. What exact evidence or owner decision resolves it: a policy inventory mapping (which policies use which trusted helpers) from repo migrations and/or a read-only deployed catalog/policy query, plus an explicit owner disposition recorded in the consolidated register.

Note: the broad gate-level impact of CL-02 and CL-12 (Rev3.7 final matrix) is UNRESOLVED - OWNER DISPOSITION REQUIRED across all eight gate dimensions. This pass does not downgrade that classification; it only records that the first narrow O12 slice (candidate S3-POL-A) does not independently require these dispositions.

---

## 4. D4: membership semantics and approval boundary

D4 (authoritative source: `docs/security/CF_SEC_1_C_O12_AND_METADATA_RESOLUTION.md` section 7 "Exact owner decisions required", and `CF_O12_SLICE_PREREQUISITE_RECONCILIATION_2026-12-25.md` prerequisite matrix row D4):

"Decide `is_active_clinic_admin(uuid)` disposition - migrate callers to the b5 definer helper and retire it, or re-own it to `clinicflow_definer`; confirm `guard_user_security_columns()` stays SECURITY INVOKER with current owner."

D4 is UNRESOLVED (no decision recorded in OWN-01..OWN-03 or the register).

Does S3-POL-A change membership semantics?

- No. The S3-POL-A candidate scope (slice prerequisite reconciliation, S3-POL-A row) is a staff tenant policy rewrite (appointments/clinic-scoped tables, no membership/public/platform actor changes). Membership policies and the `is_active_clinic_admin` helper/callers are outside that slice scope.
- Does S3-POL-A merely change policy identity/getter dependencies while preserving existing membership semantics? That is the position to be demonstrated, not assumed: a source-backed technical scope confirmation is required (inventory showing that no membership policy, membership helper, or `is_active_clinic_admin` caller is modified by the slice).

Therefore: for S3-POL-A, a source-backed technical scope confirmation is the sufficient standard; a formal owner decision is NOT required for S3-POL-A itself. However, because D4 is unresolved and the membership behavior must remain unchanged, the slice must demonstrate (via policy/caller inventory and design closure) that the existing membership semantics are preserved: `is_active_clinic_admin(current_clinic_id())` semantics, suspended-clinic membership rules, membership_select/insert/update/delete behavior, and `guard_user_security_columns()` staying SECURITY INVOKER with current owner. If any membership policy or `is_active_clinic_admin` caller is in slice scope, D4 becomes a mandatory prerequisite (owner decision) for that slice.

---

## 5. N-02: isolated disposable environment versus shared environments

Controlling sources: `CF_O12_SLICE_PREREQUISITE_RECONCILIATION_2026-12-25.md` prerequisite matrix row N-02 ("BLOCKED for rollout; NOT APPLICABLE to isolated disposable rehearsal" with caveat "OWN-04 not formally recorded in authoritative register/addendum") and the Independent Consistency Audit Section 7.

| Environment | N-02 treatment |
|---|---|
| Isolated local disposable PostgreSQL rehearsal | N-02 is NOT APPLICABLE within scope (caveat: the isolated disposable environment is defined by the rehearsal plan; no manifest/registry/heartbeat/`application_name` enforcement/cutover tool is required for a single local disposable DB). The absence of an OWN-04 record does not prove an exception mandatory or unnecessary. |
| Shared local or multi-instance environment | N-02 IS APPLICABLE: manifest, registry, heartbeat, `application_name` enforcement, cutover tool and signatories are required. |
| Shared development/staging | N-02 IS APPLICABLE (same requirements as shared local or multi-instance). |
| Production or production-like deployment | N-02 IS APPLICABLE; rollout/cutover orchestration requirements apply. |

Any owner decision for N-02 is still needed for environments outside the isolated local disposable scope.

---

## 6. Reconciliation of the remaining audit findings

### CL-01

Preserved: the broad gate-level classification (Rev3.4 gate matrix line 209; Rev3.7 recheck table) records CL-01 as blocking all eight gate dimensions (YES - BLOCKS). This pass does not downgrade that classification. The scope question is separate: pairwise cleanup identity matching (the safe-design property) is required only if cleanup identity changes are in the slice scope. For the first narrow O12 slice (candidate S3-POL-A, staff tenant policy rewrite), cleanup identity changes are not in scope, so the pairwise matching design approval is not a prerequisite of that slice; if cleanup identity changes enter the slice, the additional prerequisite is "design change approval (pairwise matching)" plus a runtime mixed-tuple/cross-pair test on disposable PostgreSQL.

### G2-01 / G2-02 / G2-03

Kept separate:

- Numeric expected-set precision (head `b5c100000001`; 29 public relations; 28 RLS-enabled; 0 forced; 33 policies; `alembic_version` RLS-off; historical checkpoint `d2e4f7a1b903`): BLOCKS the S2-REH baseline capture and later G2 execution/closure; DOES NOT BLOCK the read-only baseline preparation and the first narrow S3-POL-A slice.
- Corrected criterion wording with owner acceptance (register line 367: "Revised criterion text and owner acceptance | G2 remains open"): BLOCKS G2 execution, G2 closure, and production readiness; DOES NOT BLOCK the read-only baseline preparation and the first narrow S3-POL-A slice.

### F-09

Strict reverse-downgrade evidence is mandatory for any migration rehearsal slice (rollback boundary: strict reverse downgrade to exact prior expressions/grants; disposable DB snapshot/reset; hash comparison to the S-01/S-03/S-06/S-07 baseline captures) and requires owner acceptance for the disposable rehearsal window (F-09 owner decision). Full runtime transaction/rollback evidence is only required if the slice changes transaction or migration behavior; for a policy-only slice such as S3-POL-A it is NOT required.

### F-11, A-01 and V-11

- F-11 (worker boundary/risk acceptance; design resolved as disabled/fail-closed but decision pending): NOT APPLICABLE to the first narrow O12 policy slice (candidate S3-POL-A, staff-policy-only, worker path untouched).
- A-01 (four-identity policy enforcement form, mismatch mapping, rejection audit): NOT APPLICABLE to S3-POL-A (platform/audit paths untouched); the A01-1 policy is approved but enforcement/mismatch mapping/rejection audit is pending (UNRESOLVED).
- V-11 (freshness/invalidation and compatibility-session isolation technical closure): NOT APPLICABLE to S3-POL-A (lifecycle paths untouched); policy selections (V11-G1/T1/C1/R1) are confirmed but technical closure remains open (UNRESOLVED).

### G2-11 and G2-20

G2-11 (patient-level isolation) is NOT RUN and requires PT-HTTP/PT-DB; it is later G2-only. G2-20 is BLOCKED; O10 remains a recommendation only, not an owner risk acceptance.

---

## 7. Final applicability matrix

Columns: Finding / prerequisite | Read-only baseline preparation | S2-REH | S3-POL-A | S4-GRANT | G2 execution | G2 closure | Production readiness | Evidence or owner action required

Allowed labels only: BLOCKS, DOES NOT BLOCK, CONDITIONAL, UNRESOLVED, NOT APPLICABLE.

| Finding / prerequisite | Read-only baseline preparation | S2-REH | S3-POL-A | S4-GRANT | G2 execution | G2 closure | Production readiness | Evidence or owner action required |
|---|---|---|---|---|---|---|---|---|---|
| Stage-2 design approval and O12-S2-V-01..11 acceptance conditions | DOES NOT BLOCK | DOES NOT BLOCK | BLOCKS | BLOCKS | BLOCKS | BLOCKS | BLOCKS | Stage-2 design approval (owner), O12-S2-V-01..11 conditions listed for S3-POL-A; V-01 for S2-REH/G2 inventory |
| CL-01 | DOES NOT BLOCK | DOES NOT BLOCK | CONDITIONAL - pairwise matching design approval required only if cleanup identity changes are in slice scope | DOES NOT BLOCK | BLOCKS | BLOCKS | BLOCKS | Runtime mixed-tuple/cross-pair test if cleanup identity changes are in slice scope; design change approval (pairwise matching) if so |
| CL-02 | DOES NOT BLOCK | UNRESOLVED - owner disposition required (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED) | DOES NOT BLOCK | UNRESOLVED - owner disposition required (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED) | UNRESOLVED - owner disposition required (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED) | UNRESOLVED - owner disposition required (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED) | UNRESOLVED - owner disposition required (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED) | Source review of all callers; explicit owner disposition in register |
| CL-12 | DOES NOT BLOCK | UNRESOLVED - owner disposition required (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED) | DOES NOT BLOCK | UNRESOLVED - owner disposition required (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED) | UNRESOLVED - owner disposition required (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED) | UNRESOLVED - owner disposition required (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED) | UNRESOLVED - owner disposition required (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED) | Policy inventory mapping; explicit owner disposition in register |
| D3 | DOES NOT BLOCK | DOES NOT BLOCK | BLOCKS | BLOCKS | BLOCKS | BLOCKS | BLOCKS | D3 boundary owner decision (exact approved O12 migration changes inventory) |
| D4 | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | UNRESOLVED - owner decision D4 required for membership-touching scopes | UNRESOLVED - owner decision D4 required for membership-touching scopes | UNRESOLVED - owner decision D4 required for membership-touching scopes | UNRESOLVED - owner decision D4 required for membership-touching scopes | Source-backed scope confirmation for S3-POL-A; owner decision D4 for membership-touching scopes |
| N-02 | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | BLOCKS | Explicit scope record for isolated disposable rehearsal; N-02 owner decision for rollout/production |
| F-09 | DOES NOT BLOCK | DOES NOT BLOCK | BLOCKS | BLOCKS | BLOCKS | BLOCKS | BLOCKS | F-09 rollback risk acceptance for disposable rehearsal window; strict reverse downgrade evidence |
| F-11 | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | UNRESOLVED - F-11 owner decision required for rollout/production scopes | UNRESOLVED - F-11 owner decision required for rollout/production scopes | UNRESOLVED - F-11 owner decision required for rollout/production scopes | F-11 owner decision for rollout/production scopes (disabled/fail-closed or separate design) |
| A-01 | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | UNRESOLVED - A-01 enforcement/mismatch mapping/rejection audit pending | UNRESOLVED - A-01 enforcement/mismatch mapping/rejection audit pending | UNRESOLVED - A-01 enforcement/mismatch mapping/rejection audit pending | A-01 enforcement/mismatch mapping/rejection audit for platform/audit scopes |
| V-11 | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | UNRESOLVED - V-11 technical closure open | UNRESOLVED - V-11 technical closure open | UNRESOLVED - V-11 technical closure open | V-11 technical closure implementation and evidence for lifecycle scopes |
| G2-01/02/03 numeric expected-set precision | DOES NOT BLOCK | BLOCKS | DOES NOT BLOCK | DOES NOT BLOCK | BLOCKS | BLOCKS | BLOCKS | Owner acceptance of expected set (head b5c100000001; 29 public relations; 28 RLS-enabled; 0 forced; 33 policies; alembic_version RLS-off) |
| G2-01/02/03 corrected wording with owner acceptance | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | BLOCKS | BLOCKS | BLOCKS | Owner acceptance of revised criterion text (register line 367) |
| CL-26 | DOES NOT BLOCK | DOES NOT BLOCK | CONDITIONAL - strict reverse downgrade evidence required regardless; full runtime rollback evidence only if transaction/migration changes are in slice scope | BLOCKS | BLOCKS | BLOCKS | BLOCKS | Runtime rollback evidence for transaction/migration changes in scope; strict reverse downgrade evidence generally |
| CL-27 | NOT APPLICABLE | DOES NOT BLOCK | CONDITIONAL - post-change catalog state for slice-changed objects | BLOCKS | BLOCKS | BLOCKS | BLOCKS | Post-change catalog hashes (SHA-256, timestamped) for changed objects |
| G2-11 | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | BLOCKS | BLOCKS | BLOCKS | G2-11 execution on disposable env plus PT-HTTP/PT-DB |
| G2-20 | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | DOES NOT BLOCK | BLOCKS | BLOCKS | O10 owner decision (O10 is a recommendation only, NOT ACCEPTED) |

Explanation of conditional/unresolved entries:

- CL-01 (S3-POL-A): CONDITIONAL because the S3-POL-A scope (staff tenant policy rewrite) does not include cleanup identity changes; the broad gate-level classification (Rev3.4 line 209, Rev3.7) records CL-01 as blocking all eight gate dimensions, preserved in the G2 execution/closure/production readiness columns.
- CL-02 and CL-12: UNRESOLVED for S2-REH onward (Rev3.7 all-eight UNRESOLVED - OWNER DISPOSITION REQUIRED); DOES NOT BLOCK for the read-only baseline preparation and for S3-POL-A (the first narrow O12 slice does not independently require these dispositions).
- D4 (S3-POL-A): DOES NOT BLOCK with the scope-confirmation requirement (no membership semantics change must be demonstrated); UNRESOLVED for S4-GRANT onward.
- N-02: NOT APPLICABLE within the isolated disposable scope (Read-only baseline, S2-REH, S3-POL-A, G2 execution, G2 closure); BLOCKS for Production readiness because the production scope requires N-02 infrastructure.
- F-09 (S3-POL-A): BLOCKS because strict reverse downgrade evidence is required for any migration rehearsal slice, and F-09 owner acceptance is required for the rehearsal window.
- F-11, A-01, V-11: UNRESOLVED for G2 execution/closure/production readiness (owner decisions / technical closure still required for later scopes).
- CL-26 (S3-POL-A): CONDITIONAL because strict reverse downgrade evidence is required regardless, while full runtime rollback evidence is required only if transaction/migration changes are in slice scope.

---

## 8. Conclusion and next action

Separate status statements:

- S1-DESIGN exit readiness: NOT ESTABLISHED (multiple mandatory prerequisites unresolved).
- Read-only baseline preparation: GO (docs-only) as previously determined; no new prerequisites from this pass.
- S2-REH: NO-GO (numeric expected-set precision and the reconciled disposable environment definition unresolved).
- S3-POL-A: NO-GO (D3 boundary, F-09 acceptance, N-02 explicit scope record, Stage-2 design approval/conditions, and the D4 scope confirmation for membership semantics are unresolved or required).
- S4-GRANT: NO-GO (depends on completed S3 slices plus approved grant matrix plus F-09 acceptance; post-revoke EXECUTE matrix (CL-14) and CL-02/CL-12 dispositions unresolved).
- G2 execution: NO-GO (requires completed O12 rehearsal evidence, G2-01/02/03 criterion wording owner acceptance, numeric expected-set owner acceptance, ANCHOR decisions, and resolved prerequisites).
- G2 closure: NO-GO (requires G2 evidence review under OWN-11 plus no unresolved blocking finding, including CL-02 and CL-12 owner dispositions).
- Production readiness: NOT ESTABLISHED (CL-21 blocks G2 closure and production readiness; G2 closure is a mandatory production-readiness prerequisite).

Eligibility for a separate implementation-authorization review: a narrow slice (such as S3-POL-A) can become eligible for a separate implementation-authorization review only after its demonstrated mandatory prerequisites are resolved: D3 boundary, F-09 acceptance, N-02 explicit scope record (NOT APPLICABLE within the isolated disposable scope), Stage-2 design approval/conditions (O12-S2-V-01..11 applicable to S3-POL-A), the D4 scope confirmation (no membership semantics change), and the scope-limited CL-01/CL-26/CL-27 evidence requirements. Eligibility is not implementation authorization.

Recommended next action (exactly one): record the still-open, slice-relevant owner decisions and prerequisite reconciliations as a documentation/decision-reconciliation task in the authoritative register: D3 boundary, F-09 acceptance, N-02 explicit scope record (NOT APPLICABLE within the isolated disposable scope), D4 scope confirmation for S3-POL-A (no membership semantics change), Stage-2 design approval/conditions for the S3-POL-A touched slice (O12-S2-V-01..11 applicable to that slice), G2-01/02/03 numeric expected-set owner acceptance, G2-01/02/03 corrected wording owner acceptance, and the CL-02 and CL-12 owner dispositions. No implementation, rehearsal, database/catalog access, test execution, deployment, gate closure, or owner decision record change is authorized.

---

## Completion report

1. Exact file created: `docs/security/CF_O12_DECISION_PACKAGE_APPLICABILITY_CORRECTION_2026-12-26.md`
2. Line count: 211 lines (including the 8 numbered sections); section count is 8.
3. Branch and HEAD: branch `feature/clinicflow-security-architecture-preservation-1`; HEAD `541d8a7b239d28306f770fb52113f7b5b5425ec9` (unchanged before and after).
4. Git status: unchanged except exactly one new untracked file (the audit correction file above). Pre-existing modified/untracked work preserved.
5. Sources inspected: Stage-2 independent verification findings register (O12-S2-V-01..11), Stage-2 trusted context cutover design, slice prerequisite reconciliation (S3-POL-A row, prerequisite matrix, N-02/F-09/F-11/D4/D3 rows), Rev3.4/Rev3.6/Rev3.7 (CL-02/CL-12 dispositions, CL-01 gate matrix), the consolidated register and addendum, G2 evidence report (G2-01/02/03, G2-11, G2-20), and cited source references (for example `a23b00000001:68-72,80-82`, `backend/app/db/session.py:209`, `backend/app/api/deps.py:261-268`).
6. Findings resolved: Stage-2 condition applicability (section 2), CL-02/CL-12 reconciliation (section 3), D4 boundary (section 4), N-02 environment boundary (section 5), reconciliations of CL-01, G2-01/02/03, F-09, F-11/A-01/V-11, G2-11/G2-20 (section 6), final applicability matrix (section 7).
7. Findings still unresolved (owner decisions, as listed in section 12 of the source records): D3, D4, N-02 for rollout/production, F-09 acceptance, F-11, A-01 enforcement, V-11 technical closure, CL-02 and CL-12 owner dispositions, G2-01/02/03 numeric expected set owner acceptance, G2-01/02/03 corrected wording owner acceptance, Stage-2 design approval for S3-POL-A.
8. Confirmation that no existing document or authoritative owner record was modified: yes.
9. Confirmation that no code, database, test, rehearsal, deployment, Git staging, commit, or push action occurred: yes.
