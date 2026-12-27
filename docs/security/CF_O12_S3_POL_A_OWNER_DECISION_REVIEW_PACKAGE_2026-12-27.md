# CF-O12 S3-POL-A Owner Decision Review Package - D-S3A-01 to D-S3A-07

Date: 2026-12-27
Project: ClinicFlow
Branch (before): feature/clinicflow-security-architecture-preservation-1
HEAD (before): 541d8a7b239d28306f770fb52113f7b5b5425ec9
Status: DECISION-SUPPORT DOCUMENT ONLY - NOT AN APPROVAL RECORD, NOT IMPLEMENTATION AUTHORIZATION

## 1. Document identity and scope

This package makes the seven proposed semantic decisions D-S3A-01 through D-S3A-07 understandable and actionable for the project owner before any S3-POL-A implementation authorization is considered.

It is a decision-support document, NOT an approval record. All seven decisions remain PENDING. Recommendations in this document are advisory only and are not owner decisions.

This document does not authorize implementation, PostgreSQL rehearsal, database/catalog access, policy/function/role/grant/RLS changes, or gate closure. It does not close O12, G1 or G2. It does not change policy classifications or gate statuses. It does not edit any existing document.

## 2. Source inspection and line references

Actual current repository versions inspected (read-only):

- `docs/security/CF_O12_S3_POL_A_SCOPE_RESOLUTION_AND_SEMANTIC_DECISION_PACKAGE_2026-12-26.md`: D-S3A-01..07 definitions at lines 304-366; 33-policy reconciliation at lines 76-102; five indeterminate assessments at lines 104-161; 17-policy reassessment at lines 163-199; helper comparison at lines 201-230; proposed boundary at lines 232-302; prerequisites at lines 368-394; gate matrix at lines 396-416.
- `docs/security/CF_O12_S3_POL_A_POSTGRES_BACKEND_IDENTITY_TERMINOLOGY_CORRECTION_2026-12-26.md`: terminology correction at lines 13-90; exact replacement wording at lines 143-154; preservation statements at lines 156-168.
- `docs/security/CF_O12_MANDATORY_PREREQUISITE_DECISION_PACKAGE_2026-12-26.md`: OWN status lines 36-53; first-slice prerequisites lines 126-143; owner decisions requiring user input lines 146-160; technical contracts lines 164-177; source conflicts note line 255.
- `docs/security/CF_O12_DECISION_PACKAGE_INDEPENDENT_CONSISTENCY_AUDIT_2026-12-26.md`: findings F-01..F-12 at lines 203-322; corrected dependency matrix lines 325-356; OWN-01/02/03/11 reconciliation lines 80-93; CL-01/CL-12/N-02 analysis lines 119-161.
- `docs/security/CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md`: N-02 correction lines 29-52; D4 correction lines 56-76; CL-01 Rev3.7 broad gate impact and activity matrix lines 80-106; CL-12 split lines 110-130; corrected activity matrix lines 134-164; final status lines 180-193.
- `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`: O12/G2 status lines 6-33; D4 pending line 271; N-02 pending line 279; F-09 pending lines 281,384; OWN-11/02/01/03 addendum lines 601-608; implementation prerequisite note line 619.
- `docs/security/CF_OWNER_DECISION_2026-12-25_01.md` (2026-12-25 authoritative owner decision addendum): OWN-11, OWN-02, OWN-01, OWN-03, combined authorization boundary and remaining mandatory prerequisites (full file).
- `docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md`: head-state facts C.1/C.2/C.7 at lines 126-155, 212-225; 33-policy inventory D.2/D.3 at lines 241-303; proposed H.2/H.3/H.4 at lines 487-527.
- `docs/security/CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md`: context/binding note at line 153; pool/start reuse note at lines 248,301.

Migration source inspected where necessary:
- `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py`: legacy getters lines 26-38.
- `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py`: trusted_staff_clinic_id definition/owner/grants lines 291-315; binding comparisons at 116-117,179-180,229-230,302-303,409-410; expiry check at 307.
- `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`: clinic_isolation 168-178; patient_isolation 255-268; notification_isolation 450-463; idempotency_scope 539-557.
- `backend/alembic/versions/f0a7c3b91e4c_m4_availability_operations.py`: _enable_tenant_rls 55-67; _CLINIC_PREDICATE 70-72; _CLINIC_OR_USER_PREDICATE 73-76; impact_isolation 173; notification_read_isolation 192-194.

No database connection, catalog query, migration, test, rehearsal, downgrade, deployment, or Git write operation was performed.

## 3. Decision D-S3A-01 - Accept the proposed S3-POL-A policy boundary (proposal)

- Exact decision ID and original title: `D-S3A-01 - Accept the proposed S3-POL-A policy boundary (proposal)` (scope-resolution package lines 308-316).
- Original proposal and source location: Option A recommended: accept 17-policy REPLACE candidate set and 16-policy RETAIN/EXCLUDE set; Option B narrower; Option C include one or more of 5 formerly indeterminate policies (scope-resolution package lines 308-316; boundary lists lines 232-302).
- Affects 17 proposed replacement policies: YES (defines the 17 candidate set).
- Affects 16 retained/excluded policies: YES (defines the 16 retain/exclude set).
- Changes S3-POL-A implementation boundary: YES.
- Requires separate scope or owner approval: YES (advisory recommendation only; owner decision PENDING).

**Question requiring owner decision**
Should the owner accept the proposed 17-policy REPLACE candidate boundary and 16-policy RETAIN/EXCLUDE boundary as the reviewed S3-POL-A policy boundary for a later separate implementation-authorization review?

**Current source-backed behavior**
At head, 33 live policies exist: 17 pure clinic-getter tenant ALL policies using `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL`; 16 other policies with user-self/trusted, membership, audit, worker, or mixed/global predicates (scope-resolution package Section 4 lines 76-102; Stage-2 design D.2/D.3 lines 241-303). Legacy getters read caller-set GUCs (`a6fc060e752a:26-38`).

**Available options**
- Option A: Accept boundary as proposed (17 replace, 16 retain/exclude, no additions).
- Option B: Accept boundary but remove one or more of the 17 from REPLACE (narrower).
- Option C: Attempt to include one or more of the 5 formerly indeterminate policies (`clinic_isolation`, `patient_isolation`, `notification_isolation`, `notification_read_isolation`, `idempotency_scope`).

**Security implications**
- Option A: keeps slice narrow; excludes mixed/patient/membership/worker/audit/global semantics; does not grant implementation authorization; still leaves caller-GUC dependence on non-S3-POL-A policies.
- Option B: lower blast radius; requires updated candidate list and reconciliation of 33-policy classification.
- Option C: expands scope and reopens semantic/owner-decision issues; each of the 5 requires separate treatment (see D-S3A-03..06).

**Authorization, tenant-isolation, operational and compatibility consequences**
- Option A: preserves clinic-level tenant scope for 17 tables while changing identity source (see D-S3A-02). Operational prerequisite: callers covered by those 17 policies must establish trusted ledger context. Compatibility risk: callers relying solely on legacy GUC without ledger context fail closed.
- Option B: narrower operational impact; remaining policies keep GUC dependence.
- Option C: uncertain tenant/patient/membership/idempotency consequences; not technically clean for a narrow slice; compatibility risk higher.

**Recommended option, if evidence supports one**
Option A (recommendation only, requires owner approval).

**Why that option is preferable**
It preserves the 33-policy reconciliation and the exact 17/16 split already source-supported, avoids conflating mixed boundaries, and provides a defined basis for D-S3A-02..07 review. It is not implementation authorization.

**Risks and trade-offs**
16 policies remain on legacy or mixed semantics; D-S3A-02 semantic change remains required; CL-12 dependency verification, N-02 environment-boundary evidence, F-09 acceptance, Stage-2 approval conditions remain open.

**Dependencies**
Depends on D-S3A-02 (helper semantics for the 17) and is logically dependent on D-S3A-03, D-S3A-04, D-S3A-05, D-S3A-06 (exclusions for the 5 formerly indeterminate policies). D-S3A-07 acknowledges unchanged prerequisites.

**Evidence required**
Before implementation authorization: current policy expression capture for 17 (source-reconciled), deployed catalog policy inventory (NOT VERIFIED), CL-12 selected-policy dependency verification, N-02 environment-boundary evidence, F-09 acceptance, Stage-2 design approval/conditions, D4 scope confirmation (not approval), and separate implementation authorization.

**Owner decision: PENDING**

## 4. Decision D-S3A-02 - Helper semantic change acceptance (current_clinic_id -> trusted_staff_clinic_id)

- Exact decision ID and original title: `D-S3A-02 - Helper semantic change acceptance (current_clinic_id -> trusted_staff_clinic_id)` (scope-resolution package lines 318-326).
- Original proposal and source location: Option A recommended: accept semantic change for the 17 candidate policies with explicit acknowledgement of non-equivalence; Option B require redesign; Option C reject replacement (lines 318-326; helper comparison lines 201-230).
- Affects 17 proposed replacement policies: YES (all 17).
- Affects 16 retained/excluded policies: NO.
- Changes S3-POL-A implementation boundary: NO boundary size change, but changes authorization semantics within existing 17-policy boundary.
- Requires separate scope or owner approval: YES (owner decision PENDING).

**Question requiring owner decision**
Does the owner explicitly accept the semantic differences between `app.current_clinic_id()` and `app.trusted_staff_clinic_id()` for the 17 candidate policies, acknowledging that the replacement is a security improvement but not a semantic-equivalence rewrite?

**Current source-backed behavior**
`app.current_clinic_id()` returns `NULLIF(current_setting('app.current_clinic_id', true), '')::UUID` (a6fc060e752a:33-38): caller-set GUC, no context-kind gate, no expiry, no backend binding, no membership/active-clinic check.

**Proposed behavior and difference from existing behavior**
`app.trusted_staff_clinic_id()` (a20000000001:291-315) reads `app_private.request_context`, requires `rc.kind IN ('user','clinic')`, `rc.user_id IS NOT NULL`, `rc.clinic_id IS NOT NULL`, `rc.backend_pid = pg_catalog.pg_backend_pid()`, `rc.backend_start = pg_catalog.pg_postmaster_start_time()` (302-303), and `rc.expires_at > pg_catalog.now()` (307). It is SECURITY DEFINER, owned by `clinicflow_definer`, pinned `search_path = pg_catalog, public`, PUBLIC revoked, EXECUTE granted to `clinicflow_app` and `clinicflow_rls_runtime` (311-315). Per the terminology correction report, the binding is **backend PID plus PostgreSQL postmaster-start identity binding**, not a per-backend process-start timestamp, and does not establish PID-reuse impossibility within the same server lifetime; expiry remains an independent freshness control. Public-kind ledger contexts are excluded; `user`-kind contexts are accepted. No membership/active-clinic recheck is added.

**Available options**
- Option A: Accept semantic change for the 17 candidate policies only, with explicit acknowledgement of non-equivalence.
- Option B: Require redesign to preserve specific legacy behaviors before review.
- Option C: Reject replacement.

**Security implications**
- Option A: removes caller-controlled GUC authority for 17 tenant policies (security improvement), adds postmaster-restart-distinguishing PID binding and expiry fail-closed behavior; may deny access to callers without a valid ledger row; does not add membership/active-clinic recheck.
- Option B: could preserve legacy access compatibility but may keep weaker caller-GUC trust or require different helper design.
- Option C: leaves 17 policies unchanged; caller-GUC authority remains.

**Authorization, tenant-isolation, operational and compatibility consequences**
All options preserve clinic_id equality tenant-scope shape on the 17 tables if replacement uses `(clinic_id = app.trusted_staff_clinic_id() AND app.trusted_staff_clinic_id() IS NOT NULL)`. Option A changes authorization identity source and fail-closed conditions; operational requirement is that tenant request paths establish trusted ledger context before queries. Deployed effective privileges are NOT VERIFIED; deployed ownership/grants could break evaluation if drifted.

**Recommended option, if evidence supports one**
Option A for review-scope only (recommendation only, requires owner approval).

**Why that option is preferable**
It explicitly acknowledges the non-equivalence while keeping the narrow 17-policy security improvement and avoiding unproven semantic-equivalence claims. It does not authorize implementation.

**Risks and trade-offs**
No per-backend process-start timestamp; no proof PID reuse impossible in same server lifetime; transaction-time `now()` expiry semantics (V-11/CL-09 freshness concerns remain separate); no membership/active-clinic recheck; deployed privileges unknown; caller paths without ledger context fail closed.

**Dependencies**
Depends on D-S3A-01 boundary acceptance. Related to terminology correction report (must use "backend PID plus PostgreSQL postmaster-start identity binding") and N-02/Stage-2 prerequisites.

**Evidence required**
Deployed catalog ownership/grants/effective privileges for both helpers; positive/negative disposable-DB tests for user and clinic ledger kinds, public exclusion, NULL/expired/mismatched binding, and forged GUC; semantic acceptance decision recorded by owner.

**Owner decision: PENDING**

## 5. Decision D-S3A-03 - Patient table handling (patient_isolation)

- Exact decision ID and original title: `D-S3A-03 - Patient table handling (patient_isolation)` (scope-resolution package lines 328-334).
- Original proposal and source location: Option A recommended: keep excluded/retain unchanged; handle under separate decision with G2-11/patient-boundary context; Option B include after explicit owner decision (lines 328-334; patient analysis lines 115-122).
- Affects 17 proposed replacement policies: NO.
- Affects 16 retained/excluded policies: YES (`patient_isolation`).
- Changes S3-POL-A implementation boundary: YES if Option B; NO if Option A.
- Requires separate scope or owner approval: YES if Option B; Option A defers to separate decision.

**Question requiring owner decision**
Should `patient_isolation` on `public.patients` remain excluded/unchanged in S3-POL-A and be handled in a separate decision track, or be included in S3-POL-A?

**Current source-backed behavior**
`patient_isolation` is ALL with USING and WITH CHECK `(clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)` (ec102d445fbc:255-268). It is clinic-level isolation only; no patient-user ownership predicate, no patient_id/user_id condition, and no membership-role condition appear in the policy expression.

**Proposed behavior and difference from existing behavior**
Option A: no change. Option B: replace clinic getter with `app.trusted_staff_clinic_id()` per S3-POL-A pattern, changing identity source and fail-closed conditions on patient table without adding patient-level authorization.

**Available options**
- Option A: Keep excluded/retain unchanged; handle separately with G2-11/patient-boundary context.
- Option B: Include in S3-POL-A after explicit owner decision.

**Security implications**
Clinic-scope getter swap on patients does not establish patient-level authorization. G2-11 patient-level isolation remains a later G2 acceptance matter and blocks G2 execution/closure/production readiness (Final Activity Gate Consistency Correction Section 6 line 154). Option A avoids implicitly redefining patient boundary.

**Authorization, tenant-isolation, operational and compatibility consequences**
Option A preserves current behavior. Option B applies the D-S3A-02 semantic change to patient data and may affect G2-11 evidence expectations; compatibility depends on ledger context coverage (uncertain without runtime tests).

**Recommended option, if evidence supports one**
Option A (recommendation only, requires owner approval).

**Why that option is preferable**
It avoids conflating a clinic-getter replacement with the unresolved patient-level isolation boundary and keeps G2-11 in its recorded later-G2 position.

**Risks and trade-offs**
Option A leaves patient table on caller-set GUC authority until a separate decision/implementation. Option B risks appearing to resolve patient isolation without addressing patient-level ownership.

**Dependencies**
D-S3A-01 boundary; D-S3A-02 helper semantics if Option B chosen; G2-11 later G2 acceptance matter.

**Evidence required**
Separate owner decision on patient-level isolation expectations; G2-11 execution evidence in later G2 phase; deployed catalog/policy evidence if included.

**Owner decision: PENDING**

## 6. Decision D-S3A-04 - Mixed user/clinic policies (notification_isolation, notification_read_isolation)

- Exact decision ID and original title: `D-S3A-04 - Mixed user/clinic policies (notification_isolation, notification_read_isolation)` (scope-resolution package lines 336-342).
- Original proposal and source location: Option A recommended: exclude from S3-POL-A; require dedicated redesign (split policies or explicit OR with kind-aware trusted user identity) per Stage 2 H.3; Option B include with clinic-side-only replacement (lines 336-342; individual analyses lines 123-140).
- Affects 17 proposed replacement policies: NO.
- Affects 16 retained/excluded policies: YES (`notification_isolation`, `notification_read_isolation`).
- Changes S3-POL-A implementation boundary: YES if Option B; NO if Option A.
- Requires separate scope or owner approval: YES if Option B; Option A defers to separate redesign/decision.

**Question requiring owner decision**
Should the two mixed user/clinic notification policies remain excluded from S3-POL-A for a dedicated redesign, or be included with a clinic-side-only replacement?

**Current source-backed behavior**
`notification_isolation` (ec102d445fbc:450-463): ALL; USING `(user_id = app.current_user_id() OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL))`; WITH CHECK `(user_id = app.current_user_id() OR clinic_id = app.current_clinic_id())` (asymmetric clinic non-null guard). `notification_read_isolation` (f0a7c3b91e4c:73-76,192-194; _enable_tenant_rls applies same predicate to USING/WITH CHECK at 55-67): `((clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL) OR (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL))`. Both depend on legacy `current_user_id()` and `current_clinic_id()`.

**Proposed behavior and difference from existing behavior**
Option A: no change. Option B: replace only clinic getter with `app.trusted_staff_clinic_id()`, leaving legacy `current_user_id()` in place; or collapse to clinic-only (not technically supported without losing user-level access). Stage 2 H.3 proposes dedicated trusted redesign: `trusted_staff_clinic_id()` OR `TRUSTED_USER()` (both non-null) for notification_read_isolation (Stage 2 design line 511); `TRUSTED_USER()` kind-aware helper is NOT IMPLEMENTED (Stage 2 C.7 lines 216-225).

**Available options**
- Option A: Exclude from S3-POL-A; dedicated redesign track.
- Option B: Include with clinic-side-only replacement (mixed legacy/trusted semantics; no user-self redesign).

**Security implications**
Option A preserves current user-level and clinic-level access including WITH CHECK asymmetry until redesigned. Option B leaves legacy user getter authority; risks mixed trust boundary and does not resolve kind continuity (`trusted_user_id()` is kind='user' only; after clinic binding returns NULL per Stage 2 C.7 derived risk, not runtime-verified).

**Authorization, tenant-isolation, operational and compatibility consequences**
Option A: zero operational/compatibility change in S3-POL-A. Option B: clinic-side behavior changes to ledger-bound while user-side remains caller-GUC; compatibility uncertain; user-level access preserved only if OR branch kept intact; collapsing to clinic-only would be a material access reduction (not recommended/unsupported).

**Recommended option, if evidence supports one**
Option A (recommendation only, requires owner approval).

**Why that option is preferable**
It avoids mixed legacy/trusted semantics and does not collapse user-level access. Dedicated redesign requires kind-aware trusted user identity that is not yet implemented.

**Risks and trade-offs**
Option A leaves two policies legacy-dependent. Option B creates an inconsistent trust boundary and defers the core kind-continuity problem.

**Dependencies**
D-S3A-01 boundary; separate redesign decision; Stage-2 kind-aware `TRUSTED_USER()` implementation (not done); D4 not directly implicated but membership/user-context work remains separate.

**Evidence required**
Dedicated design/owner decision for mixed user/clinic predicates; positive/negative tests for user-kind and clinic-kind contexts; runtime confirmation of kind transition from user to clinic; deployed catalog evidence.

**Owner decision: PENDING**

## 7. Decision D-S3A-05 - clinic_isolation redesign track

- Exact decision ID and original title: `D-S3A-05 - clinic_isolation redesign track` (scope-resolution package lines 344-350).
- Original proposal and source location: Option A recommended: exclude; treat as membership-adjacent clinic-visibility redesign (Stage 2 H.3 target PROPOSED, not approved); Option B replace with clinic-context equality predicate (lines 344-350; clinic_isolation analysis lines 104-111).
- Affects 17 proposed replacement policies: NO.
- Affects 16 retained/excluded policies: YES (`clinic_isolation`).
- Changes S3-POL-A implementation boundary: YES if Option B; NO if Option A.
- Requires separate scope or owner approval: YES for any redesign; membership-adjacent semantics also require care with D4 (not approved).

**Question requiring owner decision**
Should `clinic_isolation` stay excluded from S3-POL-A for a separate membership-adjacent clinic-visibility redesign, or be replaced with a clinic-context equality predicate?

**Current source-backed behavior**
`clinic_isolation` is SELECT on `public.clinics`: `id IN (SELECT clinic_id FROM clinic_memberships WHERE user_id = app.current_user_id() AND status = 'active')` (ec102d445fbc:168-178). It returns all clinics where the user has active membership; it is not a "current clinic equals row id" predicate. Stage 2 C.6 line 207 confirms this head-state correction.

**Proposed behavior and difference from existing behavior**
Option A: no change. Option B: replace with `id = app.trusted_staff_clinic_id()` (or similar clinic-context equality), changing from active-membership clinic list to only current clinic context. Stage 2 H.3 line 503 PROPOSES `TRUSTED_USER()` membership subquery with active status (not approved, not implemented); that is a different target than Option B.

**Available options**
- Option A: Exclude; separate membership-adjacent redesign.
- Option B: Replace with clinic-context equality predicate (explicitly recorded as material visibility semantic change).

**Security implications**
Option A preserves membership-driven clinic visibility. Option B could break clinic listing/selection and restrict visibility to one clinic context; not semantically equivalent. Option B also mixes membership-adjacent visibility into a clinic-context-only helper slice.

**Authorization, tenant-isolation, operational and compatibility consequences**
Option A: zero change. Option B: material compatibility risk for flows listing available clinics; authorization semantics change from active membership to current context; requires separate policy/UX review.

**Recommended option, if evidence supports one**
Option A (recommendation only, requires owner approval).

**Why that option is preferable**
It preserves current clinic-visibility semantics and avoids an unapproved material semantic change in the first narrow slice.

**Risks and trade-offs**
Option A leaves `current_user_id()` legacy dependence in clinic listing. Option B risks functional breakage and membership-semantic disputes; D4 remains outstanding for membership-touching work.

**Dependencies**
D-S3A-01 boundary; separate clinic-visibility redesign decision; D4 not directly in S3-POL-A but any membership-touching redesign requires D4 owner approval; Stage-2 H.3 target is only PROPOSED.

**Evidence required**
Separate design/owner decision on clinic-visibility target; enumeration of callers/flows that rely on clinic listing before clinic selection; deployed catalog/policy evidence.

**Owner decision: PENDING**

## 8. Decision D-S3A-06 - idempotency_scope separate decision

- Exact decision ID and original title: `D-S3A-06 - idempotency_scope separate decision` (scope-resolution package lines 352-358).
- Original proposal and source location: Option A recommended: exclude; require explicit owner decision on global scope and kind-aware user/clinic replacements in separate workstream; Option B include with partial replacement (lines 352-358; idempotency analysis lines 141-148).
- Affects 17 proposed replacement policies: NO.
- Affects 16 retained/excluded policies: YES (`idempotency_scope`).
- Changes S3-POL-A implementation boundary: YES if Option B; NO if Option A.
- Requires separate scope or owner approval: YES for any replacement/global-scope decision.

**Question requiring owner decision**
Should `idempotency_scope` stay excluded from S3-POL-A and be decided in a separate transaction/idempotency workstream, or be included with a partial replacement?

**Current source-backed behavior**
`idempotency_scope` is ALL on `public.idempotency_keys` (ec102d445fbc:539-557); USING and WITH CHECK: `((scope LIKE 'user:%' AND scope = 'user:' || app.current_user_id()::text) OR (scope LIKE 'clinic:%' AND scope = 'clinic:' || app.current_clinic_id()::text) OR scope = 'global')`. Three-scope model: user-specific, clinic-specific, and global visible to all matching `scope = 'global'` (no identity getter).

**Proposed behavior and difference from existing behavior**
Option A: no change. Option B: partial replacement (e.g., clinic branch to `app.trusted_staff_clinic_id()`), leaving legacy `current_user_id()` and unresolved global scope; Stage 2 H.3 line 509 PROPOSES `TRUSTED_USER()` for user scope, `trusted_staff_clinic_id()` for clinic scope, and owner decision on `global` (PROPOSED, not approved).

**Available options**
- Option A: Exclude; separate workstream with explicit owner decision on global scope and kind-aware user/clinic replacements.
- Option B: Include with partial replacement.

**Security implications**
Global branch has no identity predicate and is a security-sensitive behavior choice. Option A avoids accidental replay/idempotency behavior change. Option B risks mixed legacy/trusted semantics and unapproved global-scope behavior.

**Authorization, tenant-isolation, operational and compatibility consequences**
Option A: zero change in S3-POL-A. Option B: user/clinic scope semantics may diverge; global visibility/insertion remains unresolved; operational impact on idempotency/replay handling uncertain.

**Recommended option, if evidence supports one**
Option A (recommendation only, requires owner approval).

**Why that option is preferable**
It keeps a three-scope authorization model out of a narrow tenant-getter slice until the global-scope decision and kind-aware user identity are resolved.

**Risks and trade-offs**
Option A leaves mixed legacy user/clinic/global policy unchanged. Option B expands slice and leaves unresolved global semantics.

**Dependencies**
D-S3A-01 boundary; separate transaction/idempotency workstream decision; kind-aware `TRUSTED_USER()` design not implemented.

**Evidence required**
Owner decision on global scope; separate design for user/clinic trusted scope matching; deployed catalog/policy evidence; idempotency behavior tests in later authorized phase.

**Owner decision: PENDING**

## 9. Decision D-S3A-07 - Acknowledge remaining gate/owner prerequisites unchanged

- Exact decision ID and original title: `D-S3A-07 - Acknowledge remaining gate/owner prerequisites unchanged` (scope-resolution package lines 360-365).
- Original proposal and source location: Option A recommended: acknowledge unchanged; Option B treat package as satisfying prerequisites (invalid, contradicts authoritative records) (lines 360-365).
- Affects 17 proposed replacement policies: NO direct technical change.
- Affects 16 retained/excluded policies: NO direct technical change.
- Changes S3-POL-A implementation boundary: NO.
- Requires separate scope or owner approval: YES (acknowledgement record only; no gate closure or authorization).

**Question requiring owner decision**
Does the owner acknowledge that the scope-resolution package does not satisfy or bypass D3, D4, CL-01, CL-02, CL-12, F-09, N-02, G2-01/02/03 owner acceptance, Stage-2 approval conditions, or OWN-11 closure rules?

**Current source-backed behavior**
Authoritative records show D3 final O12 authorization pending (register line 28,575; mandatory prerequisite package Section 4/7); D4 pending (register line 271); CL-01 broad Rev3.7 all-eight BLOCKS (final correction Section 4 Table 1 lines 84-92); CL-02/CL-12 broad UNRESOLVED - OWNER DISPOSITION REQUIRED (Rev3.7 via final correction Section 5/6); CL-12 selected-policy dependency verification BLOCKS S3-POL-A (final correction lines 119,147); F-09 owner risk acceptance pending (register lines 281,384); N-02 environment-boundary evidence unestablished (final correction Section 2 lines 38-52, Section 6 line 143); G2-01/02/03 high-level OWN-02 approved but numeric precision and corrected wording owner acceptance outstanding (audit F-02 lines 95-113; mandatory prerequisite package lines 41,75-80); Stage-2 design approval and O12-S2-V-01..11 conditions outstanding (audit F-05 lines 243-250; final correction line 148); OWN-11 closure requires evidence review (owner addendum OWN-11). OWN-01/02/03/11 retain existing recorded statuses and are not blanket authorization (audit Section 4 lines 80-93; owner addendum).

**Proposed behavior and difference from existing behavior**
Option A: no change to gate/owner status; acknowledgement only. Option B: treat package as satisfying prerequisites, which contradicts authoritative records and is invalid on current evidence.

**Available options**
- Option A: Acknowledge unchanged.
- Option B: Treat package as satisfying any of the above (invalid on current evidence; not technically supported).

**Security implications**
Option A preserves gate discipline and prevents premature implementation or gate closure. Option B would weaken controls without evidence.

**Authorization, tenant-isolation, operational and compatibility consequences**
No technical change. Option A preserves NO-GO for implementation without separate authorization; no rehearsal/database change authorized.

**Recommended option, if evidence supports one**
Option A (recommendation only, requires owner approval as acknowledgement record).

**Why that option is preferable**
It is consistent with authoritative records and avoids implying gate closure or implementation authorization.

**Risks and trade-offs**
None for Option A. Option B creates unsupported authorization/gate status claims.

**Dependencies**
References D-S3A-01..06 and all listed external prerequisites; does not resolve them.

**Evidence required**
Owner acknowledgement recorded separately in an authoritative owner-record location (not this package); no gate closure evidence created here.

**Owner decision: PENDING**

## 10. Cross-decision analysis and dependency matrix

| Decision | Depends on | Can be decided independently? | Must be resolved before implementation review? | Affects 17-policy REPLACE boundary? | Requires separate scope or owner approval? |
|---|---|---|---|---|---|
| D-S3A-01 | D-S3A-02..06 logically inform boundary choice | No (boundary should follow 02..06) | YES | YES | YES |
| D-S3A-02 | D-S3A-01 (applies to its 17); terminology correction | No for semantic acceptance itself | YES | NO (changes semantics within 17, not boundary size) | YES |
| D-S3A-03 | D-S3A-01 | YES (separate patient decision) | YES (only if Option B; otherwise record exclusion) | YES if Option B; NO if Option A | YES |
| D-S3A-04 | D-S3A-01 | YES (separate notification decision) | YES (only if Option B; otherwise record exclusion) | YES if Option B; NO if Option A | YES |
| D-S3A-05 | D-S3A-01; D4 if membership-touching redesign | YES | YES (only if Option B; otherwise record exclusion) | YES if Option B; NO if Option A | YES |
| D-S3A-06 | D-S3A-01 | YES (separate idempotency decision) | YES (only if Option B; otherwise record exclusion) | YES if Option B; NO if Option A | YES |
| D-S3A-07 | None (acknowledgement only) | YES | YES (acknowledgement of unchanged prerequisites) | NO | YES (acknowledgement record only) |

### 10.1 Contradictions and missing definitions found (not silently reconciled)

1. Terminology shorthand: D-S3A-02 original Option A text says "backend/session/expiry bound" (scope-resolution package line 320), while the terminology correction report requires "backend PID plus PostgreSQL postmaster-start identity binding" and explicitly warns that "backend-start binding" is inaccurate shorthand (correction report lines 17-28,143-154). The original wording must be read with that correction; it is not a per-backend process-start timestamp and does not prove PID-reuse impossibility.
2. CL-12 owner disposition applicability: Mandatory prerequisite package lines 139,142 state CL-02/CL-12 owner dispositions are "NOT required for S3-POL-A", while Independent Consistency Audit Section 10 line 345 marks CL-12 owner disposition as UNRESOLVED for S3-POL-A, and Final Activity Gate Consistency Correction Section 6 lines 146-147,161-162 separates broad CL-12 owner disposition (DOES NOT BLOCK S3-POL-A) from CL-12 policy dependency verification (BLOCKS S3-POL-A). This package preserves all three statements without reconciling them into a single gate status.
3. N-02 applicability: Independent Consistency Audit F-04 (lines 233-240) states N-02 infrastructure is NOT APPLICABLE for an isolated local disposable rehearsal; Final Activity Gate Consistency Correction Section 6 line 143 marks N-02 environment-boundary verification as BLOCKS S3-POL-A until isolated disposable evidence is established. Both statements are preserved; no local DB is assumed isolated.
4. Stage-2 H.3 "18 simple clinic tables (branch ... notification)" (Stage-2 design line 504) includes `notification_isolation` in a simple clinic-table group, while the scope-resolution package classifies `notification_isolation` as mixed user/clinic and excludes it from S3-POL-A (lines 129-132,166,236,247,338-342). This package records the mismatch rather than silently adopting Stage-2 line 504.
5. D-S3A-05 original Option B (clinic-context equality predicate) differs from Stage-2 H.3 proposed target `TRUSTED_USER()` membership subquery (Stage-2 design line 503). Both are PROPOSED/unapproved and are not reconciled here.
6. D3 final O12 resolution boundary and OWN-04 (N-02 rehearsal exception) remain absent from the authoritative register/addendum; this package does not infer either.
7. G2-01/02/03 numeric expected-set precision and corrected wording owner acceptance remain outstanding despite OWN-02 high-level approval; this package does not treat them as accepted.

## 11. Governance and prerequisite controls

- OWN-01: APPROVED - BOUNDED SCOPE (not blanket implementation permission).
- OWN-02: APPROVED (high-level); numeric expected-set precision and corrected G2-01/02/03 wording with owner acceptance remain outstanding.
- OWN-03: APPROVED - DISPOSABLE ENVIRONMENT ONLY (subject to prerequisites).
- OWN-11: APPROVED (gate closure rules; closure requires evidence review).
- Existing owner approvals must not be reinterpreted as blanket authorization.
- This review package does not authorize implementation, PostgreSQL rehearsal, or database changes.
- This review package does not close O12, G1 or G2.
- N-02 environment-boundary prerequisite remains applicable.
- CL-12 technical selected-policy/helper dependency verification remains a prerequisite to implementation review.
- CL-01 broad gate-level status remains unchanged (Rev3.7 all-eight BLOCKS); S3-POL-A activity-level CONDITIONAL remains scope-qualified.
- D4, CL-02, F-09, CL-26, CL-27, G2-11 and G2-20 remain subject to their existing recorded decisions and prerequisites.
- G2-01/02/03 wording and numeric precision requirements are NOT treated as accepted.

## 12. Owner decision worksheet (all decisions PENDING)

| Decision ID | Short decision question | Available options | Selected option | Owner rationale | Approval date | Follow-up evidence required |
|---|---|---|---|---|---|---|
| D-S3A-01 | Accept proposed 17 REPLACE / 16 RETAIN-EXCLUDE boundary? | A accept proposed; B narrower; C include formerly indeterminate | PENDING | PENDING | PENDING | Deployed catalog reconciliation; CL-12 verification; separate implementation authorization |
| D-S3A-02 | Accept helper semantic change to trusted_staff_clinic_id? | A accept non-equivalence; B redesign; C reject | PENDING | PENDING | PENDING | Deployed ownership/grants; positive/negative disposable-DB tests; terminology-corrected contract |
| D-S3A-03 | Keep patient_isolation excluded/unchanged? | A exclude/retain; B include after explicit decision | PENDING | PENDING | PENDING | Separate patient-boundary decision; G2-11 later evidence; deployed policy evidence |
| D-S3A-04 | Keep mixed notification policies excluded for redesign? | A exclude/redesign; B include clinic-side-only | PENDING | PENDING | PENDING | Kind-aware redesign; positive/negative kind-context tests; deployed policy evidence |
| D-S3A-05 | Keep clinic_isolation excluded for separate redesign? | A exclude/redesign; B clinic-context equality | PENDING | PENDING | PENDING | Clinic-listing caller inventory; separate redesign decision; D4 if membership touched |
| D-S3A-06 | Keep idempotency_scope excluded for separate workstream? | A exclude/decide global; B partial replacement | PENDING | PENDING | PENDING | Owner global-scope decision; idempotency design/tests; deployed policy evidence |
| D-S3A-07 | Acknowledge remaining gate/owner prerequisites unchanged? | A acknowledge unchanged; B treat as satisfied (invalid) | PENDING | PENDING | PENDING | Owner acknowledgement record in authoritative location only |

All seven owner decisions remain PENDING. No approval, approval date, or owner rationale is pre-filled.

## 13. Completion and Git-state report

- Exact new file path: `docs/security/CF_O12_S3_POL_A_OWNER_DECISION_REVIEW_PACKAGE_2026-12-27.md`
- Line count and section count: 424 lines, 13 sections (`##` headings).
- Confirmation that all seven original decision definitions were inspected: YES (D-S3A-01..07 at scope-resolution package lines 304-366; each reproduced in Sections 3-9 of this package).
- Source references and line ranges used: listed in Section 2 above.
- Source contradictions or missing information found: listed in Section 10.1 above.
- Branch and HEAD before/after: `feature/clinicflow-security-architecture-preservation-1` / `541d8a7b239d28306f770fb52113f7b5b5425ec9` (unchanged).
- Git status before: pre-existing modified `frontend/tsconfig.app.tsbuildinfo` plus pre-existing untracked files; prior S3-POL-A assessment, scope-resolution package, and terminology correction already present as untracked.
- Git status after: unchanged except the single new untracked review package file above.
- Confirmation that all pre-existing work was preserved: YES.
- Confirmation that no prohibited operation occurred: YES (documentation-only inspection and one new file; no code/migration/DB/catalog/policy/function/role/grant/RLS/config/test change; no DB connection or SQL execution; no rehearsal/downgrade/deployment; no Git staging/commit/push/stash/reset/clean/branch switch; no owner approval or implementation authorization).
- Confirmation that all seven owner decisions remain PENDING: YES (Section 12 worksheet).

Final status preservation: S3-POL-A policy scope RESOLVED AS A PROPOSAL; Owner approval NOT GRANTED; Implementation authorization NOT GRANTED; Database/catalog verification NOT PERFORMED; Rehearsal NOT PERFORMED; O12 UNRESOLVED; G1 OPEN; G2 OPEN; Production readiness NOT ESTABLISHED.
