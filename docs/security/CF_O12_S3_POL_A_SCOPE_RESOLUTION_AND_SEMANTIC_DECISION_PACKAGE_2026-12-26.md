# CF-O12 S3-POL-A Scope Resolution and Semantic Decision Package

Date: 2026-12-26
Project: ClinicFlow
Branch (before): feature/clinicflow-security-architecture-preservation-1
HEAD (before): 541d8a7b239d28306f770fb52113f7b5b5425ec9
Status: PROPOSAL / DECISION-SUPPORT ONLY - NOT AN OWNER APPROVAL, NOT IMPLEMENTATION AUTHORIZATION, NOT A GATE-CLOSURE RECORD

## 1. Document identity, status and scope

This document resolves the proposed S3-POL-A policy scope at the policy level as a decision-support package. It is documentation-only.

It does not:
- grant owner approval;
- grant implementation authorization;
- authorize rehearsal, migration, downgrade, test, deployment, or database/catalog access;
- close any gate;
- modify any authoritative owner-decision record, consolidated register, previous assessment, or earlier report.

S3-POL-A policy scope: RESOLVED AS A PROPOSAL only to the extent that all 33 previously inventoried policies are individually classified in this document (see Sections 4, 5, 6, and 8). The proposal requires owner review and does not authorize implementation.
Owner approval: NOT GRANTED by this document.
Implementation authorization: NOT GRANTED.
Database/catalog verification: NOT PERFORMED.
Rehearsal: NOT PERFORMED.
G2 execution or closure: NOT AUTHORIZED by this document.
O12 status: UNRESOLVED.
G1 status: OPEN.
G2 status: OPEN.
Production readiness: NOT ESTABLISHED.

## 2. Executive decision summary

- The five policies previously marked indeterminate are individually assessed. None is evidence-safe to include in the first narrow S3-POL-A replacement slice without expanding scope or changing security semantics.
- Proposed actions (proposal only): clinic_isolation = RETAIN UNCHANGED / EXCLUDE FROM S3-POL-A (separate redesign or decision); patient_isolation = RETAIN UNCHANGED / EXCLUDE FROM S3-POL-A (separate decision, patient boundary / G2-11); notification_isolation = RETAIN UNCHANGED / EXCLUDE FROM S3-POL-A (separate redesign); notification_read_isolation = RETAIN UNCHANGED / EXCLUDE FROM S3-POL-A (separate redesign); idempotency_scope = RETAIN UNCHANGED / EXCLUDE FROM S3-POL-A (separate transaction/idempotency workstream decision).
- The 17 previously proposed pure clinic-getter tenant ALL policies remain the only candidate REPLACE set for S3-POL-A, but this remains a proposal only. No semantic-equivalence claim is made; owner decision is required for the helper semantic change.
- The helper change removes caller-controlled GUC authority (security improvement) but also changes authorization semantics (ledger-bound context, public-kind exclusion, backend/session binding, expiry, fail-closed on missing ledger row). Deployed effective privileges are NOT VERIFIED.
- D4 owner approval remains outstanding for any membership-touching work. The proposed slice does not touch membership policies/helpers/callers by source evidence, but that is not D4 approval.
- CL-01 broad gate impact remains BLOCKS across all eight Rev3.7 gate dimensions; S3-POL-A activity-level applicability remains CONDITIONAL (cleanup identity not in selected scope by source evidence).
- CL-12 broad owner disposition remains UNRESOLVED - OWNER DISPOSITION REQUIRED. Policy-to-helper dependency verification for selected S3-POL-A policies is still required before implementation review.
- S3-POL-A implementation authorization remains NOT GRANTED. The package resolves scope as a proposal for owner review; it does not authorize implementation.

## 3. Sources inspected and evidence limitations

### 3.1 Sources inspected (actual current repository versions)

Required documents inspected:
- docs/security/CF_O12_S3_POL_A_READ_ONLY_EVIDENCE_AND_SCOPE_ASSESSMENT_2026-12-26.md
- docs/security/CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md
- docs/security/CF_O12_DECISION_PACKAGE_APPLICABILITY_CORRECTION_2026-12-26.md
- docs/security/CF_O12_DECISION_PACKAGE_INDEPENDENT_CONSISTENCY_AUDIT_2026-12-26.md
- docs/security/CF_O12_S1_DESIGN_EXIT_ASSESSMENT_AND_IMPLEMENTATION_DEPENDENCY_PLAN_2026-12-26.md
- docs/security/CF_O12_S1_DESIGN_REV3_7_CL21_PRODUCTION_READINESS_FINAL_RECONCILIATION_2026-12-25.md
- docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md
- docs/security/CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md
- docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md (authoritative consolidated decision register)
- docs/security/CF_OWNER_DECISION_2026-12-25_01.md (2026-12-25 owner-decision addendum record)

Migration/policy source files inspected (actual repository source):
- backend/alembic/versions/ec102d445fbc_enable_rls_policies.py (clinic_isolation 168-178, patient_isolation 255-268, notification_isolation 450-463, idempotency_scope 539-557; also selected 17 tenant policy definitions)
- backend/alembic/versions/f0a7c3b91e4c_m4_availability_operations.py (_enable_tenant_rls 55-67, _CLINIC_PREDICATE 70-72, _CLINIC_OR_USER_PREDICATE 73-76, impact_isolation 173, notification_read_isolation 192-194)
- backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py (app.current_user_id 26-30, app.current_clinic_id 33-38)
- backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py (trusted_staff_clinic_id 291-315; bounded expiry / begin_clinic_context context in file header and body)
- backend/alembic/versions/a22g10000001_a22_group1_trusted_user_identity_policy_cutover.py (users/session/token trusted_user_id policies; cited from prior assessment and source inspection)
- backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py (membership policies/helpers; cited from prior assessment and source inspection)
- backend/alembic/versions/b5c100000001_b5_trusted_clinic_staff_identity.py (trusted_clinic_user_id, is_active_clinic_admin_for_clinic_context; cited from prior assessment and source inspection)
- backend/alembic/versions/f0a7c3b91e49_sr02_phase1_af14_central_auth_outbox.py (auth worker outbox policies; cited from prior assessment)

### 3.2 Evidence limitations

- No database connection, SQL execution, catalog query, migration run, downgrade, test, rehearsal, or deployment was performed.
- Deployed effective privileges, role memberships, ownership, RLS state, policy catalog state, function catalog state, and grants are NOT VERIFIED. Source migration definitions are source facts; deployed state may drift.
- The environment is not established as an isolated disposable rehearsal environment by evidence in this task (N-02 environment-boundary evidence remains unestablished).
- The Stage 2 design contains proposed target mappings (Section H.3) that are PROPOSED design inputs, not approved implementation targets and not runtime-verified.
- This document does not claim semantic equivalence where only structural similarity exists.

## 4. Existing 33-policy inventory reconciliation

Policy inventory is reconciled to the 33 live head policies identified in the existing S3-POL-A assessment (Section 4.2 / inventory count) and cross-checked against migration source files named in Section 3.

| # | Relation | Policy | Command | Current identity dependency (source) | Current action category (proposal) |
|---:|---|---|---|---|---|
| 1 | public.users | users_read_self | SELECT | app.trusted_user_id() (a22g10000001:53-57) | RETAIN UNCHANGED / EXCLUDE |
| 2 | public.users | users_update_self | UPDATE | app.trusted_user_id() (a22g10000001:64-69) | RETAIN UNCHANGED / EXCLUDE |
| 3 | public.auth_sessions | session_isolation | ALL | app.trusted_user_id() (a22g10000001:76-81) | RETAIN UNCHANGED / EXCLUDE |
| 4 | public.auth_tokens | token_isolation | ALL | app.trusted_user_id() (a22g10000001:88-93) | RETAIN UNCHANGED / EXCLUDE |
| 5 | public.clinics | clinic_isolation | SELECT | app.current_user_id() in membership subquery (ec102d445fbc:168-178) | RETAIN UNCHANGED / EXCLUDE (separate redesign/decision) |
| 6 | public.clinic_branches | branch_isolation | ALL | app.current_clinic_id() (ec102d445fbc:182-193) | REPLACE (candidate) |
| 7 | public.clinic_counters | counter_isolation | ALL | app.current_clinic_id() (ec102d445fbc:197-208) | REPLACE (candidate) |
| 8 | public.clinic_settings | settings_isolation | ALL | app.current_clinic_id() (ec102d445fbc:227-238) | REPLACE (candidate) |
| 9 | public.doctors | doctor_isolation | ALL | app.current_clinic_id() (ec102d445fbc:242-253) | REPLACE (candidate) |
| 10 | public.patients | patient_isolation | ALL | app.current_clinic_id() (ec102d445fbc:257-268) | RETAIN UNCHANGED / EXCLUDE (separate decision, patient boundary) |
| 11 | public.services | service_isolation | ALL | app.current_clinic_id() (ec102d445fbc:272-283) | REPLACE (candidate) |
| 12 | public.doctor_schedules | schedule_isolation | ALL | app.current_clinic_id() (ec102d445fbc:287-298) | REPLACE (candidate) |
| 13 | public.doctor_services | doctor_service_isolation | ALL | app.current_clinic_id() (ec102d445fbc:302-313) | REPLACE (candidate) |
| 14 | public.schedule_exceptions | exception_isolation | ALL | app.current_clinic_id() (ec102d445fbc:317-328) | REPLACE (candidate) |
| 15 | public.appointments | appointment_isolation | ALL | app.current_clinic_id() (ec102d445fbc:332-343) | REPLACE (candidate) |
| 16 | public.appointment_status_history | history_isolation | ALL | app.current_clinic_id() (ec102d445fbc:347-358) | REPLACE (candidate) |
| 17 | public.invoices | invoice_isolation | ALL | app.current_clinic_id() (ec102d445fbc:362-373) | REPLACE (candidate) |
| 18 | public.invoice_items | invoice_item_isolation | ALL | app.current_clinic_id() (ec102d445fbc:377-388) | REPLACE (candidate) |
| 19 | public.payments | payment_isolation | ALL | app.current_clinic_id() (ec102d445fbc:392-403) | REPLACE (candidate) |
| 20 | public.refunds | refund_isolation | ALL | app.current_clinic_id() (ec102d445fbc:407-418) | REPLACE (candidate) |
| 21 | public.queue_entries | queue_isolation | ALL | app.current_clinic_id() (ec102d445fbc:422-433) | REPLACE (candidate) |
| 22 | public.notification_outbox | outbox_isolation | ALL | app.current_clinic_id() (ec102d445fbc:437-448) | REPLACE (candidate) |
| 23 | public.notifications | notification_isolation | ALL | app.current_user_id() OR app.current_clinic_id() (ec102d445fbc:452-463) | RETAIN UNCHANGED / EXCLUDE (separate redesign) |
| 24 | public.clinic_memberships | membership_select | SELECT | app.current_user_id(), app.current_clinic_id() (b4e7c2a91d38:82-89) | RETAIN UNCHANGED / EXCLUDE (membership boundary) |
| 25 | public.clinic_memberships | membership_insert | INSERT | app.current_user_id(), app.current_clinic_id(), app.is_active_clinic_admin() (b4e7c2a91d38:92-108) | RETAIN UNCHANGED / EXCLUDE (membership boundary) |
| 26 | public.clinic_memberships | membership_update | UPDATE | app.current_clinic_id(), app.is_active_clinic_admin() (b4e7c2a91d38:111-124) | RETAIN UNCHANGED / EXCLUDE (membership boundary) |
| 27 | public.clinic_memberships | membership_delete | DELETE | app.current_clinic_id(), app.is_active_clinic_admin() (b4e7c2a91d38:127-135) | RETAIN UNCHANGED / EXCLUDE (membership boundary) |
| 28 | public.audit_logs | audit_isolation | ALL | app.current_clinic_id() (c2e8b47f1a63:84-95) | RETAIN UNCHANGED / EXCLUDE (platform/audit boundary) |
| 29 | public.idempotency_keys | idempotency_scope | ALL | app.current_user_id(), app.current_clinic_id() (ec102d445fbc:541-557) | RETAIN UNCHANGED / EXCLUDE (separate transaction/idempotency decision) |
| 30 | public.availability_impacts | impact_isolation | ALL | app.current_clinic_id() (f0a7c3b91e4c:70-76,173) | REPLACE (candidate) |
| 31 | public.notification_reads | notification_read_isolation | ALL | app.current_clinic_id(), app.current_user_id() (f0a7c3b91e4c:73-76,192-194) | RETAIN UNCHANGED / EXCLUDE (separate redesign) |
| 32 | public.notification_outbox | auth_worker_outbox_select | SELECT | none (worker predicate only) (f0a7c3b91e49:436-441) | RETAIN UNCHANGED / EXCLUDE (worker boundary) |
| 33 | public.notification_outbox | auth_worker_outbox_update | UPDATE | none (worker predicate only) (f0a7c3b91e49:444-450) | RETAIN UNCHANGED / EXCLUDE (worker boundary) |

Reconciliation check: 33 rows total. Every previously inventoried policy appears exactly once. Counts by proposed category: REPLACE (candidate) = 17; RETAIN UNCHANGED / EXCLUDE = 16. No policy is silently added or removed. Superseded/dropped names are not live head policies and are not counted (membership_isolation dropped by b4e7c2a91d38; platform_admin_isolation dropped by b4e7c2a91d38; platform_admin_read_self dropped by c2e8b47f1a63; original ec102d445fbc versions of users_read_self/users_update_self/session_isolation/token_isolation/audit_isolation superseded by later migrations).

## 5. Individual assessment of the five indeterminate policies

### 5.1 clinic_isolation (public.clinics, SELECT)

- Exact current USING expression (source: ec102d445fbc_enable_rls_policies.py:168-178):
  `id IN (SELECT clinic_id FROM clinic_memberships WHERE user_id = app.current_user_id() AND status = 'active')`
- Exact current WITH CHECK expression: NOT APPLICABLE (SELECT policy; no WITH CHECK in source).
- Existing helper dependencies: `app.current_user_id()` (legacy caller-set GUC getter; a6fc060e752a:26-30). Also depends on clinic_memberships row data (user_id, clinic_id, status='active') as the authorization source.
- Existing access boundary: user-scoped clinic visibility. A user sees clinic rows for clinics where they have an active membership. This is a membership-list/read boundary, not a "current clinic context equals clinic row" boundary. It operates before/independent of a selected clinic context in the normal flow (clinic selection/listing use case).
- Proposed action: RETAIN UNCHANGED and EXCLUDE FROM S3-POL-A (separate redesign or decision).
- Technical evidence: The predicate uses `current_user_id()` (not `current_clinic_id()`) and a membership subquery. S3-POL-A is defined as "Staff-tenant policy cutover rehearsal (appointments/clinic-scoped tables, no membership/public/platform actor)" rewriting selected tenant ALL policies from legacy clinic getter to `trusted_staff_clinic_id()` (S3-POL-A assessment Section 4.1; final correction Section 5 checklist item 3). Replacing with `trusted_staff_clinic_id()` would change semantics from "all clinics where user is active member" to "only the clinic equal to trusted staff clinic context" (if rewritten as `id = app.trusted_staff_clinic_id()`), which is a material visibility/authorization boundary change. Stage 2 design proposes a different target (`TRUSTED_USER()` membership subquery) as PROPOSED, not approved (Stage 2 design Section H.3, line 503-504).
- Semantic changes/risks if forced into S3-POL-A: would alter clinic visibility semantics; could break clinic listing/selection; would mix a user-identity/membership predicate into a clinic-context-only helper; would expand slice beyond pure clinic-getter tenant ALL replacement.
- Owner approval required: YES for any semantic redesign/replacement of this policy (and separate from S3-POL-A). Also membership-adjacent visibility semantics require careful review; D4 remains outstanding for membership-touching work.
- Safe in first narrow slice without expanding scope: NO.

### 5.2 patient_isolation (public.patients, ALL)

- Exact current USING expression (source: ec102d445fbc_enable_rls_policies.py:255-268):
  `(clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)`
- Exact current WITH CHECK expression (same source):
  `(clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)`
- Existing helper dependencies: `app.current_clinic_id()` only (a6fc060e752a:33-38).
- Existing access boundary: clinic-scope boundary only. The policy allows any row in `patients` whose `clinic_id` matches the current clinic getter value; it contains no patient-user ownership predicate, no patient_id/user_id condition, and no membership-role condition. The table is patient data (sensitive domain), but the current RLS predicate is clinic-level, not patient-level ownership.
- Proposed action: RETAIN UNCHANGED and EXCLUDE FROM S3-POL-A (separate decision).
- Technical evidence: Predicate shape is structurally identical to the 17 replace-candidate policies. However, the task requires explicit assessment of the patient-level boundary and prohibits assuming clinic-level isolation is equivalent to patient-level authorization. G2-11 (patient-level isolation) is a later G2 acceptance matter and remains unresolved/open in gate tracking (Final Activity/Gate Consistency Correction Section 6 row G2-11: DOES NOT BLOCK S3-POL-A but BLOCKS G2 execution/closure/production readiness). The S3-POL-A slice boundary also states "no ... patient ..." in the applicability correction/activity framing and the patient boundary is listed as an exclusion to be proven (S3-POL-A assessment Section 7). Including `patients` would pull a patient-domain table into the first narrow slice and create ambiguity with G2-11/patient-level isolation expectations.
- Semantic changes/risks if forced into S3-POL-A: helper-semantic change would apply to patient data (caller-set GUC to ledger-bound trusted context; public-kind exclusion; backend/session binding/expiry). Even if structurally similar, this is a sensitive-domain expansion without an explicit owner decision that clinic-scope replacement is sufficient for the patient table in this slice.
- Owner approval required: YES (separate decision) before including patient table in any S3-POL-A replacement scope; also requires confirmation that patient-level boundary/G2-11 is not being implicitly redefined.
- Safe in first narrow slice without expanding scope: NO (expands into patient boundary).

### 5.3 notification_isolation (public.notifications, ALL)

- Exact current USING expression (source: ec102d445fbc_enable_rls_policies.py:450-463):
  `(user_id = app.current_user_id() OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL))`
- Exact current WITH CHECK expression (same source):
  `(user_id = app.current_user_id() OR clinic_id = app.current_clinic_id())`
- Existing helper dependencies: `app.current_user_id()` and `app.current_clinic_id()` (legacy getters; a6fc060e752a:26-38).
- Existing access boundary: mixed user OR clinic boundary. A row is accessible when it belongs to the current user OR when it belongs to the current clinic context (non-null clinic context). The WITH CHECK side is weaker/asymmetric for the clinic branch (no `current_clinic_id() IS NOT NULL` guard) compared to USING; this is a source-observed fact, not a runtime finding.
- Proposed action: RETAIN UNCHANGED and EXCLUDE FROM S3-POL-A (separate redesign or decision).
- Technical evidence: Not a pure clinic-getter policy. It contains a user-level OR branch. S3-POL-A candidate replacement is defined around `trusted_staff_clinic_id()` for selected tenant ALL policies with pure clinic-getter dependency (S3-POL-A assessment Section 4.1; final correction Section 5 item 3). Replacing only the clinic getter would leave legacy `current_user_id()` in place and would not satisfy a clean "legacy clinic getter removal" objective for this policy; replacing both branches would expand scope into user-identity semantics and kind-continuity questions (Stage 2 F-01/R-01). Stage 2 design classifies this as "TRULY MIXED (user OR clinic) -> split policy or dedicated predicate; do not collapse to clinic-only" (Stage 2 design Section H.3, line 511-512; PROPOSED).
- Semantic changes/risks if forced into S3-POL-A: could remove or weaken user-level access if collapsed to clinic-only; could preserve legacy user getter unexpectedly if only clinic side changed; WITH CHECK asymmetry would need explicit handling; mixed-scope redesign is outside narrow S3-POL-A.
- Owner approval required: YES for any redesign/split/replacement.
- Safe in first narrow slice without expanding scope: NO.

### 5.4 notification_read_isolation (public.notification_reads, ALL)

- Exact current USING expression (source: f0a7c3b91e4c_m4_availability_operations.py:73-76,192-194; predicate passed to _enable_tenant_rls which applies same predicate to USING and WITH CHECK at 55-67):
  `((clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL) OR (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL))`
- Exact current WITH CHECK expression: same predicate as USING (f0a7c3b91e4c:63-65 applies `predicate` to both USING and WITH CHECK).
- Existing helper dependencies: `app.current_clinic_id()` and `app.current_user_id()` (legacy getters).
- Existing access boundary: mixed clinic OR user read/write boundary. Rows are accessible when clinic context matches non-null current clinic OR when user context matches non-null current user. Unlike notification_isolation, both sides include non-null guards and USING/WITH CHECK are symmetric by construction.
- Proposed action: RETAIN UNCHANGED and EXCLUDE FROM S3-POL-A (separate redesign or decision).
- Technical evidence: Mixed user/clinic policy, not pure clinic-getter. Same S3-POL-A scope issue as notification_isolation: replacing only clinic getter leaves legacy `current_user_id()`; replacing user branch requires kind-aware user identity decision (R-01/F-01 continuity). Stage 2 design classifies as "Mixed clinic OR user reads -> split policies or explicit OR of trusted clinic and TRUSTED_USER(); preserve self-read" (Stage 2 design Section H.3, line 512; PROPOSED).
- Semantic changes/risks if forced into S3-POL-A: user-self read path may be altered if clinic-only replacement is chosen; legacy user getter would remain if only clinic getter replaced; kind-continuity risk if trusted_user_id() used after clinic binding (derived risk, not runtime-verified; Stage 2 Section C.7).
- Owner approval required: YES for any redesign/split/replacement.
- Safe in first narrow slice without expanding scope: NO.

### 5.5 idempotency_scope (public.idempotency_keys, ALL)

- Exact current USING expression (source: ec102d445fbc_enable_rls_policies.py:539-557):
  `((scope LIKE 'user:%' AND scope = 'user:' || app.current_user_id()::text) OR (scope LIKE 'clinic:%' AND scope = 'clinic:' || app.current_clinic_id()::text) OR scope = 'global')`
- Exact current WITH CHECK expression (same source, 552-556):
  `((scope LIKE 'user:%' AND scope = 'user:' || app.current_user_id()::text) OR (scope LIKE 'clinic:%' AND scope = 'clinic:' || app.current_clinic_id()::text) OR scope = 'global')`
- Existing helper dependencies: `app.current_user_id()` and `app.current_clinic_id()` (legacy getters).
- Existing access boundary: three-scope model. User-scoped keys require exact user scope match; clinic-scoped keys require exact clinic scope match; global keys are visible/insertable when `scope = 'global'` (no identity predicate). This is a mixed identity + global access boundary.
- Proposed action: RETAIN UNCHANGED and EXCLUDE FROM S3-POL-A (separate transaction/idempotency workstream decision).
- Technical evidence: Mixed user/clinic/global policy. Not a pure clinic-getter tenant ALL policy. Replacing only clinic branch leaves legacy user getter. Global branch has no identity getter but is a security-sensitive behavior choice. Stage 2 design proposes `TRUSTED_USER()` for user scope, `trusted_staff_clinic_id()` for clinic scope, and "owner decision on `global`" while preserving exact scope-string semantics (Stage 2 design Section H.3, line 509; PROPOSED). That confirms this is not a no-decision mechanical replacement.
- Semantic changes/risks if forced into S3-POL-A: changing clinic branch only leaves mixed legacy/trusted state; changing global behavior without owner decision changes replay/idempotency access semantics; kind-continuity applies to user-scope branch; transaction/idempotency workstream boundary is broader than S3-POL-A.
- Owner approval required: YES (separate decision) including explicit decision on global scope behavior.
- Safe in first narrow slice without expanding scope: NO.

## 6. Reassessment of the 17 proposed replacement policies

The 17 previously proposed replacement policies (S3-POL-A assessment Section 4.2, PROPOSED) are reproduced below. Existing expressions are preserved from source. No expression is silently changed and the candidate list is not broadened.

For all 17, the existing expression shape is identical:
- Existing USING: `(clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)`
- Existing WITH CHECK: `(clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)`
- Existing helper dependency: `app.current_clinic_id()` (a6fc060e752a:33-38)
- Proposed replacement expression (proposal only): `(clinic_id = app.trusted_staff_clinic_id() AND app.trusted_staff_clinic_id() IS NOT NULL)`

| # | Policy | Relation | USING (existing) | WITH CHECK (existing) | Legacy helper | Proposed replacement helper | Known semantic difference | Remains candidate for narrow slice? |
|---:|---|---|---|---|---|---|---|---|
| 1 | branch_isolation | clinic_branches | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | caller-set GUC -> ledger-bound trusted context; public kind excluded; backend/session binding + expiry required; missing ledger row fails closed; no membership/active-clinic recheck added | YES (proposal only) |
| 2 | counter_isolation | clinic_counters | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 3 | settings_isolation | clinic_settings | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 4 | doctor_isolation | doctors | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 5 | service_isolation | services | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 6 | schedule_isolation | doctor_schedules | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 7 | doctor_service_isolation | doctor_services | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 8 | exception_isolation | schedule_exceptions | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 9 | appointment_isolation | appointments | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 10 | history_isolation | appointment_status_history | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 11 | invoice_isolation | invoices | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 12 | invoice_item_isolation | invoice_items | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 13 | payment_isolation | payments | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 14 | refund_isolation | refunds | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 15 | queue_isolation | queue_entries | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |
| 16 | outbox_isolation | notification_outbox | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same; note auth_worker_outbox_select/update on same relation remain excluded | YES (proposal only) |
| 17 | impact_isolation | availability_impacts | same | same | app.current_clinic_id() | app.trusted_staff_clinic_id() | same | YES (proposal only) |

Source references: ec102d445fbc:182-448 for policies 1-16; f0a7c3b91e4c:70-76,173 for policy 17. Proposed replacement is PROPOSED only and not authorized.

## 7. Existing-versus-proposed helper semantic comparison

| Dimension | Existing: app.current_clinic_id() (source: a6fc060e752a:33-38) | Proposed: app.trusted_staff_clinic_id() (source: a20000000001:291-315) | Semantic impact / evidence status |
|---|---|---|---|
| Identity source | Reads caller-set GUC: `NULLIF(current_setting('app.current_clinic_id', true), '')::UUID` | Reads ledger row from `app_private.request_context` (`SELECT rc.clinic_id ...`) | Material change: removes caller-controlled GUC authority (security improvement) but also changes where authority comes from (authorization-semantic change). |
| Caller-controlled GUC vs ledger-bound | Caller-controlled session GUC (forgeable by any SQL principal able to SET LOCAL/SET in session context) | Ledger-bound; not read from GUC | Security improvement from removing caller-controlled GUC authority. Reachability/exploitability of GUC path remains NOT PROVEN (per Stage 1/Stage 2). |
| Accepted context kinds | No context-kind concept; returns whatever UUID is in GUC | Requires `rc.kind IN ('user', 'clinic')`; also requires `rc.user_id IS NOT NULL` and `rc.clinic_id IS NOT NULL` | `public` kind excluded by proposed helper. `user` kind is accepted by proposed helper (not excluded) when row has non-null user_id and clinic_id. Legacy getter had no kind gate. |
| Public context behavior | No explicit public-context concept. Public paths may or may not set GUC; source does not prove equivalence. | Public ledger context (`kind='public'`) cannot satisfy helper (excluded by kind filter). | NOT EQUIVALENT by construction for public-kind ledger contexts. Whether any existing protected path relied on public context with clinic GUC is NOT VERIFIED. |
| Backend PID / backend-start binding | None | Requires `rc.backend_pid = pg_catalog.pg_backend_pid() AND rc.backend_start = pg_catalog.pg_postmaster_start_time()` | Adds backend binding (security improvement / anti-reuse control). No equivalent in legacy getter. |
| Expiry / freshness | None | Requires `rc.expires_at > pg_catalog.now()` | Adds expiry/freshness fail-closed behavior. Bounded expiry is set by begin_request_context/begin_clinic_context (a20000000001 design; source-confirmed in migration). |
| NULL / missing-context behavior | Returns NULL when GUC unset/empty; policies also check IS NOT NULL | Returns NULL when no matching unexpired backend-bound ledger row exists; policies keep IS NOT NULL guard | Both fail closed on NULL, but failure conditions differ (missing GUC vs missing/expired/mismatched ledger row). |
| Membership/active-clinic recheck | None in getter; no membership/active-clinic check | None in getter; no membership/active-clinic check | No membership/active-clinic recheck added by this replacement. Is not equivalent to `is_active_clinic_admin_for_clinic_context()` which does recheck membership and active clinic status. |
| Transaction/session binding requirements | Transaction-local/session-local GUC semantics depend on set_config usage; no ledger proof | Requires a ledger row created by trusted context functions (begin_request_context/begin_clinic_context path) with nonce/proof semantics as designed | Operational prerequisite: request paths must establish trusted ledger context before policy evaluation. |
| SECURITY DEFINER / INVOKER | SQL function, no explicit SECURITY DEFINER in source shown (default INVOKER) | SECURITY DEFINER | Changes execution identity/privilege model. |
| Owner | Not ALTERed in inspected source (legacy) | `OWNER TO clinicflow_definer` (a20000000001:311) | Owner change is source-confirmed in migration. |
| search_path | No explicit SET search_path in source shown | `SET search_path = pg_catalog, public` | Hardened search_path in proposed helper. |
| Source-level EXECUTE grants/revokes | Stage 0/G2 evidence reported PUBLIC EXECUTE on legacy getters; source migration does not show explicit REVOKE in inspected definition file | `REVOKE ALL ... FROM PUBLIC; GRANT EXECUTE ... TO clinicflow_app, clinicflow_rls_runtime` (a20000000001:312-315) | Proposed helper is least-privilege by source. Legacy getter PUBLIC EXECUTE remains a separate S4-GRANT concern (not in S3-POL-A). |
| Deployed effective privileges | NOT VERIFIED | NOT VERIFIED | No catalog evidence. |
| Overall semantic equivalence claim | N/A | N/A | NOT PROVEN. The helper is not semantically equivalent merely because it returns a clinic UUID. |

## 8. Exact proposed S3-POL-A candidate boundary

This section states the proposed boundary only. It does not authorize implementation.

### 8.1 Exact proposed REPLACE list (candidate only, 17 policies)

1. public.clinic_branches / branch_isolation / ALL
2. public.clinic_counters / counter_isolation / ALL
3. public.clinic_settings / settings_isolation / ALL
4. public.doctors / doctor_isolation / ALL
5. public.services / service_isolation / ALL
6. public.doctor_schedules / schedule_isolation / ALL
7. public.doctor_services / doctor_service_isolation / ALL
8. public.schedule_exceptions / exception_isolation / ALL
9. public.appointments / appointment_isolation / ALL
10. public.appointment_status_history / history_isolation / ALL
11. public.invoices / invoice_isolation / ALL
12. public.invoice_items / invoice_item_isolation / ALL
13. public.payments / payment_isolation / ALL
14. public.refunds / refund_isolation / ALL
15. public.queue_entries / queue_isolation / ALL
16. public.notification_outbox / outbox_isolation / ALL
17. public.availability_impacts / impact_isolation / ALL

### 8.2 Exact proposed RETAIN-UNCHANGED list (16 policies)

1. public.users / users_read_self / SELECT
2. public.users / users_update_self / UPDATE
3. public.auth_sessions / session_isolation / ALL
4. public.auth_tokens / token_isolation / ALL
5. public.clinics / clinic_isolation / SELECT
6. public.patients / patient_isolation / ALL
7. public.notifications / notification_isolation / ALL
8. public.clinic_memberships / membership_select / SELECT
9. public.clinic_memberships / membership_insert / INSERT
10. public.clinic_memberships / membership_update / UPDATE
11. public.clinic_memberships / membership_delete / DELETE
12. public.audit_logs / audit_isolation / ALL
13. public.idempotency_keys / idempotency_scope / ALL
14. public.notification_reads / notification_read_isolation / ALL
15. public.notification_outbox / auth_worker_outbox_select / SELECT
16. public.notification_outbox / auth_worker_outbox_update / UPDATE

### 8.3 Exact proposed EXCLUDE / SEPARATE-DECISION list (same 16, by reason)

- Separate user-context trusted identity slice/already-cutover policies: users_read_self, users_update_self, session_isolation, token_isolation.
- Separate redesign/decision (membership-adjacent clinic visibility): clinic_isolation.
- Separate decision (patient boundary / G2-11 sensitivity): patient_isolation.
- Separate redesign (mixed user/clinic notification semantics): notification_isolation, notification_read_isolation.
- Membership boundary (D4 owner approval required for any membership-touching work): membership_select, membership_insert, membership_update, membership_delete.
- Platform/audit boundary: audit_isolation.
- Separate transaction/idempotency workstream decision (mixed user/clinic/global): idempotency_scope.
- Worker boundary: auth_worker_outbox_select, auth_worker_outbox_update.

### 8.4 Counts and reconciliation

- REPLACE (candidate): 17
- RETAIN-UNCHANGED: 16
- EXCLUDE/SEPARATE-DECISION: 16 (same objects as retain-unchanged; listed with reasons)
- Total live head policies reconciled: 33
- Reconciliation: every one of the 33 previously inventoried policies appears exactly once in Section 4 and exactly once in REPLACE or RETAIN-UNCHANGED. No previously excluded policy is silently added. No candidate is silently broadened.

The previously proposed 17-policy set remains the candidate replace set (not broadened, not reduced). The 5 formerly indeterminate policies are resolved as proposal classifications (RETAIN/EXCLUDE), not as replacements.

## 9. Owner decisions required, with explicit options and consequences

All recommendations below are PROPOSALS requiring owner approval. No owner decision is recorded by this document.

### D-S3A-01 - Accept the proposed S3-POL-A policy boundary (proposal)
- Decision needed: whether the 17-policy REPLACE candidate set and 16-policy RETAIN/EXCLUDE set are accepted as the proposed S3-POL-A boundary for a later separate implementation-authorization review.
- Option A (recommended proposal): Accept the boundary as proposed (17 replace, 16 retain/exclude) with no additions.
  - Consequence: keeps slice narrow; excludes all mixed/patient/membership/worker/audit/idempotency-global semantics. Still not implementation authorization.
- Option B: Accept boundary but remove one or more of the 17 from REPLACE (narrower).
  - Consequence: lower risk, smaller blast radius; requires updated candidate list.
- Option C: Attempt to include one or more of the 5 formerly indeterminate policies.
  - Consequence: expands scope and reopens semantic/owner-decision issues (membership visibility, patient boundary/G2-11, mixed user/clinic predicates, global idempotency). Not recommended on current evidence.
- Recommended option: A. Label: PROPOSAL requiring owner approval.

### D-S3A-02 - Helper semantic change acceptance (current_clinic_id -> trusted_staff_clinic_id)
- Decision needed: whether the semantic differences in Section 7 are explicitly accepted for the 17 candidate policies.
- Option A (recommended proposal): Accept semantic change for the 17 candidate policies only, with explicit acknowledgement that this is not semantic equivalence (ledger-bound, public-kind excluded, backend/session/expiry bound, fail-closed on missing ledger row).
  - Consequence: allows later implementation review to proceed if other prerequisites satisfied.
- Option B: Require redesign to preserve specific legacy behaviors before review.
  - Consequence: blocks review until design is revised; may require different helper/predicate.
- Option C: Reject replacement.
  - Consequence: S3-POL-A remains unresolved.
- Recommended option: A for review-scope only (not implementation). Label: PROPOSAL requiring owner approval.

### D-S3A-03 - Patient table handling (patient_isolation)
- Decision needed: whether `patient_isolation` remains excluded from S3-POL-A and handled separately.
- Option A (recommended proposal): Keep excluded/retain unchanged; handle under separate decision with G2-11/patient-boundary context.
  - Consequence: avoids conflating clinic-scope getter swap with patient-level isolation concerns.
- Option B: Include in S3-POL-A after explicit owner decision.
  - Consequence: requires explicit patient-boundary acceptance and may affect G2-11 evidence expectations.
- Recommended option: A. Label: PROPOSAL requiring owner approval.

### D-S3A-04 - Mixed user/clinic policies (notification_isolation, notification_read_isolation)
- Decision needed: separate redesign/decision track.
- Option A (recommended proposal): Exclude from S3-POL-A; require dedicated redesign (split policies or explicit OR with kind-aware trusted user identity) per Stage 2 H.3.
  - Consequence: preserves current behavior; defers complexity.
- Option B: Include with clinic-side-only replacement.
  - Consequence: leaves legacy current_user_id() in place and creates mixed legacy/trusted semantics; not clean.
- Recommended option: A. Label: PROPOSAL requiring owner approval.

### D-S3A-05 - clinic_isolation redesign track
- Decision needed: keep excluded from S3-POL-A; decide separate target.
- Option A (recommended proposal): Exclude; treat as membership-adjacent clinic-visibility redesign (Stage 2 H.3 target is PROPOSED, not approved).
  - Consequence: no change to clinic listing semantics.
- Option B: Replace with clinic-context equality predicate.
  - Consequence: material visibility semantic change; likely breaks intended clinic list behavior.
- Recommended option: A. Label: PROPOSAL requiring owner approval.

### D-S3A-06 - idempotency_scope separate decision
- Decision needed: exclude from S3-POL-A and decide global-scope semantics separately.
- Option A (recommended proposal): Exclude; require explicit owner decision on global scope and kind-aware user/clinic replacements in a separate workstream.
  - Consequence: avoids accidental replay/idempotency behavior change.
- Option B: Include with partial replacement.
  - Consequence: mixed legacy/trusted and unresolved global-scope decision.
- Recommended option: A. Label: PROPOSAL requiring owner approval.

### D-S3A-07 - Acknowledge remaining gate/owner prerequisites unchanged
- Decision needed: confirm that this package does not satisfy or bypass D3, D4, CL-01, CL-02, CL-12, F-09, N-02, G2-01/02/03 owner acceptance, Stage-2 approval conditions, or OWN-11 closure rules.
- Option A (recommended proposal): Acknowledge unchanged.
- Option B: Treat package as satisfying any of the above.
  - Consequence: invalid; contradicts authoritative records.
- Recommended option: A. Label: PROPOSAL requiring owner approval (acknowledgement record only).

## 10. Technical prerequisites and evidence still outstanding

- Exact policy/relation inventory is source-reconciled for the 33 live head policies (this document and S3-POL-A assessment), but deployed catalog inventory remains NOT VERIFIED.
- Selected 17-policy replacement expressions are proposed only; no migration draft authorized/created.
- Trusted helper replacement contract is source-confirmed for definition but deployed ownership/grants/effective privileges are NOT VERIFIED.
- Semantic-equivalence/acceptance decision for helper change (D-S3A-02) is required.
- Membership/public/platform/patient/worker/cleanup exclusions are source-reconciled for selected scope; D4 owner approval remains outstanding for any membership-touching work (and is not granted by source inspection).
- Function ownership/privilege implications for deployed environment remain unverified.
- Stage-2 design approval and O12-S2-V-01..11 acceptance conditions remain outstanding as recorded.
- CL-12 policy-to-helper dependency verification checklist for the selected 17 policies must be completed as a review artifact before implementation review (Section 10 checklist below). Broad CL-12 owner disposition remains UNRESOLVED.
- N-02 environment-boundary evidence for isolated disposable rehearsal remains unestablished.
- F-09 owner rollback-risk acceptance remains pending (design resolved, acceptance pending per register). CL-26 strict reverse-downgrade evidence required for later migration rehearsal.
- CL-27 post-change catalog/hash evidence remains required for later changed objects.
- G2-01/02/03 numeric expected-set precision and corrected wording owner acceptance remain outstanding.
- G2-11, G2-20/O10 remain later G2 matters.

S3-POL-A policy dependency checklist (must be satisfied before implementation review; proposal only):
- [ ] Inventory selected policies (17) with exact names, relations, commands, predicates.
- [ ] Record current helper dependency for each selected policy (`app.current_clinic_id()`).
- [ ] Identify intended trusted replacement for each (`app.trusted_staff_clinic_id()`).
- [ ] Verify trusted helper semantics from authoritative source evidence (done at source level; deployed not verified).
- [ ] Confirm no membership policy/helper/`is_active_clinic_admin` caller modified.
- [ ] Confirm no cleanup identity behavior changes.

## 11. Gate and authorization impact matrix

| Gate / prerequisite | Status / impact (this package) | Notes |
|---|---|---|
| OWN-01 (bounded rehearsal approval in principle) | PRESERVED - APPROVED BOUNDED SCOPE | Not blanket implementation permission. This package does not expand it. |
| OWN-02 (G2 evidence/acceptance approval, high-level) | PRESERVED - APPROVED | Numeric expected-set precision and corrected G2-01/02/03 wording with owner acceptance remain outstanding. |
| OWN-03 (bounded G2 verification approval in principle) | PRESERVED - APPROVED DISPOSABLE ENVIRONMENT ONLY | Subject to prerequisites; this package does not execute G2. |
| OWN-11 (gate-closure acceptance rules) | PRESERVED - APPROVED | Closure still requires evidence review; not satisfied. |
| D3 | UNRESOLVED (per register) | Final O12 authorization boundaries for non-rehearsal scope remain pending. |
| D4 | OUTSTANDING / CONDITIONAL scope confirmation | Source evidence shows proposed 17-policy slice does not touch membership policies/helpers/callers. That is not D4 approval. Any membership-touching slice requires D4 owner approval. |
| CL-01 (Rev3.7 broad gate impact) | BLOCKS all eight gate dimensions (UNCHANGED) | Do not downgrade. Activity-level for S3-POL-A: CONDITIONAL because cleanup identity not in selected scope by source evidence; if cleanup identity enters scope, pairwise matching design approval + runtime mixed-tuple/cross-pair test on disposable PostgreSQL required. |
| CL-02 | UNRESOLVED (broad) | Owner disposition remains unresolved; not silently closed. |
| CL-12 (broad) | UNRESOLVED - OWNER DISPOSITION REQUIRED (UNCHANGED) | All eight gate dimensions remain per Rev3.7/final correction. |
| CL-12 (S3-POL-A dependency verification) | BLOCKS implementation review until checklist completed | Technical verification of selected policy helper dependencies/replacements required. |
| N-02 | UNRESOLVED / BLOCKS S2-REH and S3-POL-A until environment-boundary evidence established | No local DB assumed isolated. No DB/catalog access performed. |
| F-09 | PENDING owner risk acceptance | Design resolved; acceptance pending. |
| CL-26 | APPLICABLE | Strict reverse-downgrade evidence required for later migration rehearsal. |
| CL-27 | APPLICABLE LATER | Deployed post-change catalog evidence required for changed objects. |
| G2-11 | OPEN / later G2 acceptance matter | Not made to disappear by narrow scope document. |
| G2-20 / O10 | OPEN / later G2 acceptance matter | O10 is recommendation only, NOT ACCEPTED. |
| Stage-2 design approval | REQUIRED | Separate prerequisite. |
| S1-DESIGN exit readiness | NOT ESTABLISHED | Per final correction. |
| S3-POL-A | NO-GO for implementation | Scope resolved as proposal only; owner review/decisions and prerequisites still required. |
| G2 execution | NO-GO | Unchanged. |
| G2 closure | NO-GO | Unchanged. |
| Production readiness | NOT ESTABLISHED | Unchanged. |

## 12. Recommended next decision sequence

Recommended sequence (proposal only; requires owner approval at each decision point):

1. Owner reviews this package and records decisions for D-S3A-01 through D-S3A-07 (no implementation authorization).
2. Owner confirms D4 remains outstanding and is not being implicitly approved by S3-POL-A scope exclusion.
3. Owner/staff completes CL-12 selected-policy dependency checklist as a source-backed review artifact for the 17 candidate policies only.
4. Owner resolves/records required Stage-2 design approval and O12-S2-V-01..11 applicability for the touched slice (documentation/decision task).
5. Owner records F-09 rollback-risk acceptance (if willing) and confirms CL-26 strict reverse-downgrade requirement for later rehearsal.
6. Establish N-02 environment-boundary evidence for an isolated disposable rehearsal environment (separate evidence task; no production).
7. Only after 1-6 are satisfied, submit S3-POL-A candidate for a separate implementation-authorization review (review is not authorization).
8. Any implementation, rehearsal, migration, or G2 execution requires separate explicit authorization and OWN-11 evidence rules.

## 13. Explicit non-authorization and prohibited-scope statement

This document is a proposal and decision-support package only.

It does NOT grant owner approval, implementation authorization, rehearsal authorization, migration authorization, database/catalog access, test execution, deployment authorization, or gate closure.

It does NOT authorize code changes, migration creation/modification, policy/function/role/grant/schema/RLS changes, application behavior changes, configuration changes, production access, or Git staging/commit/push/cleanup/branch switching.

It does NOT modify authoritative owner-decision records, the consolidated register, previous assessments, or earlier reports.

The S3-POL-A 17-policy replace list is a candidate proposal only. The 16-policy retain/exclude list is a candidate proposal only. No proposed criterion or decision is approved.

## 14. Completion and Git-state report

- Exact file path: `docs/security/CF_O12_S3_POL_A_SCOPE_RESOLUTION_AND_SEMANTIC_DECISION_PACKAGE_2026-12-26.md`
- Line count and section count: 464 lines, 14 sections (`##` headings).
- Branch and HEAD before: `feature/clinicflow-security-architecture-preservation-1` / `541d8a7b239d28306f770fb52113f7b5b5425ec9`
- Branch and HEAD after: unchanged (`feature/clinicflow-security-architecture-preservation-1` / `541d8a7b239d28306f770fb52113f7b5b5425ec9`)
- Git status before: one modified `frontend/tsconfig.app.tsbuildinfo` plus pre-existing untracked files (including the pre-existing S3-POL-A assessment report and other pre-existing docs/artifacts).
- Git status after: unchanged except the single new report file created by this task (`docs/security/CF_O12_S3_POL_A_SCOPE_RESOLUTION_AND_SEMANTIC_DECISION_PACKAGE_2026-12-26.md`) added as untracked.
- Confirmation that all prior modified/untracked work was preserved: YES.
- Confirmation that no code, database, catalog, migration, test, rehearsal, deployment or Git write operation was performed: YES (documentation-only inspection and one new report file creation).

Final status statements (required):
- S3-POL-A policy scope: RESOLVED AS A PROPOSAL only because all 33 policies are individually classified in this document; this is not owner approval and not implementation authorization.
- Owner approval: NOT GRANTED by this document.
- Implementation authorization: NOT GRANTED.
- Database/catalog verification: NOT PERFORMED.
- Rehearsal: NOT PERFORMED.
- G2 execution or closure: NOT AUTHORIZED by this document.
- O12 status: UNRESOLVED.
- G1 status: OPEN.
- G2 status: OPEN.
- Production readiness: NOT ESTABLISHED.