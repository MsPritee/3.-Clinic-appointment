# CF-O12 S3-POL-A Read-Only Evidence and Scope Assessment

Date: 2026-12-26
Project: ClinicFlow
Expected branch: feature/clinicflow-security-architecture-preservation-1
Expected HEAD: 541d8a7b239d28306f770fb52113f7b5b5425ec9

## 1. Purpose and proposal-only statement

This is a source-backed, read-only assessment of the proposed first narrow O12 policy slice, S3-POL-A.

It establishes which database policies, relations, helper functions, and application paths are candidates for S3-POL-A; which identity getters and helper functions those policies currently depend on; which trusted-context helpers are proposed as replacements; whether the proposed replacement preserves existing authorization semantics; whether membership, public, platform-admin, patient, worker, and cleanup paths are genuinely outside the proposed slice; and whether the slice has sufficient technical scope precision to be submitted for a separate implementation-authorization decision.

This is an evidence assessment, NOT an implementation task. It authorizes documentation and source-file inspection only. It does not grant implementation authorization, owner approval, or gate closure.

## 2. Baseline and git state

Branch: feature/clinicflow-security-architecture-preservation-1
HEAD: 541d8a7b239d28306f770fb52113f7b5b5425ec9

Git status before (porcelain):

 M frontend/tsconfig.app.tsbuildinfo
?? Rustbeam/
?? backend/_err.txt
?? backend/_probe_n7o.out
?? backend/_probe_n7o.py
?? backend/_probe_stage4.out
?? backend/_rc3.txt
?? backend/_rc4.txt
?? backend/_tmp_checkport.py
?? docs/architecture-evolution/WP1_REVISION5_ERRATA_SIX_NARROW_POSTGRESQL_CORRECTNESS_CLARIFICATIONS.md
?? docs/research/
?? docs/security/CF_O12_DECISION_PACKAGE_APPLICABILITY_CORRECTION_2026-12-26.md
?? docs/security/CF_O12_DECISION_PACKAGE_INDEPENDENT_CONSISTENCY_AUDIT_2026-12-26.md
?? docs/security/CF_O12_DECISION_RECONCILIATION_2026-12-25.md
?? docs/security/CF_O12_DESIGN_CLOSURE_2026-12-25.md
?? docs/security/CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md
?? docs/security/CF_O12_LEGACY_CONTEXT_SECURITY_INVESTIGATION.md
?? docs/security/CF_O12_MANDATORY_PREREQUISITE_DECISION_PACKAGE_2026-12-26.md
?? docs/security/CF_O12_S1_DESIGN_EXIT_ASSESSMENT_AND_IMPLEMENTATION_DEPENDENCY_PLAN_2026-12-26.md
?? docs/security/CF_O12_S1_DESIGN_REV2_SECURITY_PRECISION_2026-12-25.md
?? docs/security/CF_O12_S1_DESIGN_REV3_1_FINAL_CONSISTENCY_CORRECTIONS_2026-12-25.md
?? docs/security/CF_O12_S1_DESIGN_REV3_2_ADDITIONAL_SECURITY_PRECISION_REVIEW_2026-12-25.md
?? docs/security/CF_O12_S1_DESIGN_REV3_3_SECURITY_BOUNDARY_AND_FRESHNESS_REVIEW_2026-12-25.md
?? docs/security/CF_O12_S1_DESIGN_REV3_4_FINAL_ACCEPTANCE_MATRIX_AND_DECISION_RECONCILIATION_2026-12-25.md
?? docs/security/CF_O12_S1_DESIGN_REV3_5_FINAL_AUTHORIZATION_AND_GATE_MATRIX_CORRECTIONS_2026-12-25.md
?? docs/security/CF_O12_S1_DESIGN_REV3_6_GATE_IMPACT_AND_PRODUCTION_READINESS_RECONCILIATION_2026-12-25.md
?? docs/security/CF_O12_S1_DESIGN_REV3_7_CL21_PRODUCTION_READINESS_FINAL_RECONCILIATION_2026-12-25.md
?? docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md
?? docs/security/CF_O12_S1_DESIGN_REV3_INDEPENDENT_REVIEW_CORRECTIONS_2026-12-25.md
?? docs/security/CF_O12_SLICE_PREREQUISITE_RECONCILIATION_2026-12-25.md
?? docs/security/CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md
?? docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md
?? docs/security/CF_O12_V03_V02_ARCHITECTURE_CONTRACT.md
?? docs/security/CF_OWNER_DECISION_2026-12-25_01.md
?? docs/security/CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md
?? docs/security/CLINICFLOW_PHASE0_9U_OWNER_DECISION_REGISTER_AND_AUTHORIZATION_PREPARATION.md
?? docs/security/CLINICFLOW_POST_COMPETITOR_SECURITY_CONSOLIDATION.md
?? docs/security/CLINICFLOW_SECURITY_OWNER_DECISION_CLOSURE_PACKAGE.md
?? frontend/axe-out.txt
?? frontend/flows-out.txt
?? frontend/lighthouse-report.json

## 3. Source documents and files inspected

Required source documents (latest versions):

- docs/security/CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md
- docs/security/CF_O12_DECISION_PACKAGE_APPLICABILITY_CORRECTION_2026-12-26.md
- docs/security/CF_O12_DECISION_PACKAGE_INDEPENDENT_CONSISTENCY_AUDIT_2026-12-26.md
- docs/security/CF_O12_S1_DESIGN_EXIT_ASSESSMENT_AND_IMPLEMENTATION_DEPENDENCY_PLAN_2026-12-26.md
- docs/security/CF_O12_S1_DESIGN_REV3_7_CL21_PRODUCTION_READINESS_FINAL_RECONCILIATION_2026-12-25.md
- docs/security/CF_O12_SLICE_PREREQUISITE_RECONCILIATION_2026-12-25.md
- docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md
- docs/security/CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md

Authoritative consolidated O12 decision register and owner-decision addendum (CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md and CF_SEC_1_C_O12_STAGE0_EVIDENCE.md).

Migration and application source files inspected (read-only):

- backend/alembic/versions/ec102d445fbc_enable_rls_policies.py
- backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py
- backend/alembic/versions/c2e8b47f1a63_sr02_phase0_01_audit_and_platform_cleanup.py
- backend/alembic/versions/a22g10000001_a22_group1_trusted_user_identity_policy_cutover.py
- backend/alembic/versions/f0a7c3b91e49_sr02_phase1_af14_central_auth_outbox.py
- backend/alembic/versions/f0a7c3b91e4c_m4_availability_operations.py
- backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py
- backend/alembic/versions/a21a00000001_a21a_trusted_clinic_admin_helper.py
- backend/alembic/versions/a21b00000001_a21b_trusted_platform_admin_helper.py
- backend/alembic/versions/b5c100000001_b5_trusted_clinic_staff_identity.py
- backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py
- backend/alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py
- backend/alembic/versions/a23b00000001_a23b_caller_bound_context_cleanup.py
- backend/alembic/versions/a23c00000001_a23c_retire_legacy_session_cleanup.py
- backend/alembic/versions/a1c0d1000001_a1_public_role_privilege_boundary.py
- backend/scripts/enable_rls.sql (contains 28 CREATE POLICY statements with definitions that differ from the alembic migration definitions; outside the alembic chain)

No database connection, catalog query, code execution, test execution, migration execution, rehearsal, deployment, or Git write operation was performed.

## 4. Exact S3-POL-A scope inventory

### 4.1 Scope determination

The slice prerequisite reconciliation row for S3-POL-A (docs/security/CF_O12_SLICE_PREREQUISITION_RECONCILIATION_2026-12-25.md line 156) describes the slice as: "Staff-tenant policy cutover rehearsal (appointments/clinic-scoped tables, no membership/public/platform actor)" and "Rewrite selected tenant ALL policies from legacy clinic getter to trusted_staff_clinic_id() in disposable rehearsal; keep auth-worker policies untouched".

The applicability correction states (docs/security/CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md line 125): "for the S3-POL-A staff-tenant policy rewrite, the replacement is trusted_staff_clinic_id()".

Source-backed reading of the migration source: the selected policies are the tenant ALL policies on clinic-scoped tables whose USING and WITH CHECK depend solely on the legacy clinic getter, that is on expressions of the form (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL):

- branch_isolation (clinic_branches)
- counter_isolation (clinic_counters)
- settings_isolation (clinic_settings)
- doctor_isolation (doctors)
- service_isolation (services)
- schedule_isolation (doctor_schedules)
- doctor_service_isolation (doctor_services)
- exception_isolation (schedule_exceptions)
- appointment_isolation (appointments)
- history_isolation (appointment_status_history)
- invoice_isolation (invoices)
- invoice_item_isolation (invoice_items)
- payment_isolation (payments)
- refund_isolation (refunds)
- queue_isolation (queue_entries)
- outbox_isolation (notification_outbox)
- impact_isolation (availability_impacts)

Policies that are excluded by boundary (membership, public access, platform admin, patient, worker, cleanup, grants, application) or have indeterminate action:

- Excluded: users_read_self, users_update_self, session_isolation, token_isolation (user-context cutover policies), membership_select, membership_insert, membership_update, membership_delete (membership boundary), audit_isolation (platform/audit path), auth_worker_outbox_select, auth_worker_outbox_update (worker boundary).
- Indeterminate (action not source-exactly resolved by the slice wording and boundary rules): clinic_isolation (clinics; membership subquery), patient_isolation (patients), notification_isolation (notifications; mixed user/clinic scope), notification_read_isolation (notification_reads; mixed user/clinic scope), idempotency_scope (idempotency_keys; mixed user/clinic/global scope).

Because the exact selected policy/table set is not source-proven (the slice row does not enumerate the policy set, and the indeterminate policies cannot be resolved from permitted sources), the overall S3-POL-A scope is marked UNRESOLVED.

### 4.2 Policy inventory table

Columns: Schema and relation; Policy name; Policy command; Existing USING expression; Existing WITH CHECK expression; Existing identity getter/helper dependencies; Migration that creates or last changes the policy; Proposed S3-POL-A action; Proposed trusted helper/replacement; Authorization semantic impact; Evidence reference; Confidence

Expression text is shown in normalized single-line form; the referenced source lines contain the original formatting. "NOT APPLICABLE" is used where the policy command has no WITH CHECK (SELECT policies).

| Schema and relation | Policy name | Policy command | Existing USING expression | Existing WITH CHECK expression | Existing identity getter/helper dependencies | Migration that creates or last changes the policy | Proposed S3-POL-A action | Proposed trusted helper/replacement | Authorization semantic impact | Evidence reference | Confidence |
|---|---|---|---|---|---|---|---|---|---|---|---|
| public.users | users_read_self | SELECT | id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL | NOT APPLICABLE | app.trusted_user_id() | a22g10000001:53-57 | exclude | none | User self read only; outside staff tenant scope | a22g10000001:53-57 | SOURCE-CONFIRMED |
| public.users | users_update_self | UPDATE | id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL | id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL | app.trusted_user_id() | a22g10000001:64-69 | exclude | none | User self update; security guard trigger applies; outside staff tenant scope | a22g10000001:64-69 | SOURCE-CONFIRMED |
| public.auth_sessions | session_isolation | ALL | user_id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL | user_id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL | app.trusted_user_id() | a22g10000001:76-81 | exclude | none | User-scoped session rows only; outside staff tenant scope | a22g10000001:76-81 | SOURCE-CONFIRMED |
| public.auth_tokens | token_isolation | ALL | user_id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL | user_id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL | app.trusted_user_id() | a22g10000001:88-93 | exclude | none | User-scoped token rows only; outside staff tenant scope | a22g10000001:88-93 | SOURCE-CONFIRMED |
| clinics | clinic_isolation | SELECT | id IN (SELECT clinic_id FROM clinic_memberships WHERE user_id = app.current_user_id() AND status = 'active') | NOT APPLICABLE | app.current_user_id() | ec102d445fbc:168-178 | UNRESOLVED | none | Clinic list driven by membership subquery; action not source-exactly resolved | ec102d445fbc:168-178 | UNRESOLVED |
| clinic_branches | branch_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:182-193 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:182-193 | PROPOSED |
| clinic_counters | counter_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:197-208 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:197-208 | PROPOSED |
| clinic_settings | settings_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:227-238 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:227-238 | PROPOSED |
| doctors | doctor_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:242-253 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:242-253 | PROPOSED |
| patients | patient_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:257-268 | UNRESOLVED | none | Pure clinic-getter policy on a patient relation; patient boundary and slice wording do not source-exactly resolve the action | ec102d445fbc:257-268 | UNRESOLVED |
| services | service_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:272-283 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:272-283 | PROPOSED |
| doctor_schedules | schedule_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:287-298 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:287-298 | PROPOSED |
| doctor_services | doctor_service_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:302-313 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:302-313 | PROPOSED |
| schedule_exceptions | exception_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:317-328 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:317-328 | PROPOSED |
| appointments | appointment_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:332-343 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:332-343 | PROPOSED |
| appointment_status_history | history_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:347-358 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:347-358 | PROPOSED |
| invoices | invoice_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:362-373 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:362-373 | PROPOSED |
| invoice_items | invoice_item_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:377-388 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:377-388 | PROPOSED |
| payments | payment_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:392-403 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:392-403 | PROPOSED |
| refunds | refund_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:407-418 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:407-418 | PROPOSED |
| queue_entries | queue_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:422-433 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind | ec102d445fbc:422-433 | PROPOSED |
| notification_outbox | outbox_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | ec102d445fbc:437-448 | replace | app.trusted_staff_clinic_id() | Identity source changes from caller-set GUC to ledger-bound trusted getter; tenant scoping preserved; trusted_staff_clinic_id() excludes the 'public' ledger kind; auth_worker_outbox_select/update on the same relation are excluded (worker boundary) | ec102d445fbc:437-448 | PROPOSED |
| notifications | notification_isolation | ALL | user_id = app.current_user_id() OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL) | user_id = app.current_user_id() OR clinic_id = app.current_clinic_id() | app.current_user_id(), app.current_clinic_id() | ec102d445fbc:452-463 | UNRESOLVED | none | Mixed user/clinic scope; not a pure staff-clinic policy | ec102d445fbc:452-463 | UNRESOLVED |
| clinic_memberships | membership_select | SELECT | (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL) OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL) | NOT APPLICABLE | app.current_user_id(), app.current_clinic_id() | b4e7c2a91d38:82-89 | exclude | none | Membership self/clinic visibility; membership boundary | b4e7c2a91d38:82-89 | SOURCE-CONFIRMED |
| clinic_memberships | membership_insert | INSERT | NOT APPLICABLE | (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL AND role = 'patient' AND status = 'active') OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL AND app.is_active_clinic_admin(app.current_clinic_id())) | app.current_user_id(), app.current_clinic_id(), app.is_active_clinic_admin(app.current_clinic_id()) | b4e7c2a91d38:92-108 | exclude | none | Membership insert rules (self patient or clinic admin); membership boundary | b4e7c2a91d38:92-108 | SOURCE-CONFIRMED |
| clinic_memberships | membership_update | UPDATE | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL AND app.is_active_clinic_admin(app.current_clinic_id()) | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL AND app.is_active_clinic_admin(app.current_clinic_id()) | app.current_clinic_id(), app.is_active_clinic_admin(app.current_clinic_id()) | b4e7c2a91d38:111-124 | exclude | none | Membership update requires clinic admin check; membership boundary | b4e7c2a91d38:111-124 | SOURCE-CONFIRMED |
| clinic_memberships | membership_delete | DELETE | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL AND app.is_active_clinic_admin(app.current_clinic_id()) | NOT APPLICABLE | app.current_clinic_id(), app.is_active_clinic_admin(app.current_clinic_id()) | b4e7c2a91d38:127-135 | exclude | none | Membership delete requires clinic admin check; membership boundary | b4e7c2a91d38:127-135 | SOURCE-CONFIRMED |
| audit_logs | audit_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | c2e8b47f1a63:84-95 | exclude | none | Audit path excluded (platform/audit boundary); head version is clinic-only | c2e8b47f1a63:84-95 | SOURCE-CONFIRMED |
| idempotency_keys | idempotency_scope | ALL | (scope LIKE 'user:%' AND scope = 'user:' || app.current_user_id()::text) OR (scope LIKE 'clinic:%' AND scope = 'clinic:' || app.current_clinic_id()::text) OR scope = 'global' | (scope LIKE 'user:%' AND scope = 'user:' || app.current_user_id()::text) OR (scope LIKE 'clinic:%' AND scope = 'clinic:' || app.current_clinic_id()::text) OR scope = 'global' | app.current_user_id(), app.current_clinic_id() | ec102d445fbc:541-557 | UNRESOLVED | none | Mixed user/clinic/global scope; action not source-exactly resolved | ec102d445fbc:541-557 | UNRESOLVED |
| availability_impacts | impact_isolation | ALL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL | app.current_clinic_id() | f0a7c3b91e4c:173 | replace | app.trusted_staff_clinic_id() | Same semantic impact as other selected tenant ALL policies | f0a7c3b91e4c:173 | PROPOSED |
| notification_reads | notification_read_isolation | ALL | (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL) OR (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL) | (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL) OR (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL) | app.current_user_id(), app.current_clinic_id() | f0a7c3b91e4c:193 | UNRESOLVED | none | Mixed user/clinic scope; not a pure staff-clinic policy | f0a7c3b91e4c:193 | UNRESOLVED |
| notification_outbox | auth_worker_outbox_select | SELECT | clinic_id IS NULL AND kind IN ('password_reset', 'email_verification') | NOT APPLICABLE | none | f0a7c3b91e49:436-441 | exclude | none | Worker-only central outbox predicate; no identity getter; untouched per slice row | f0a7c3b91e49:436-441 | SOURCE-CONFIRMED |
| notification_outbox | auth_worker_outbox_update | UPDATE | clinic_id IS NULL AND kind IN ('password_reset', 'email_verification') | clinic_id IS NULL AND kind IN ('password_reset', 'email_verification') | none | f0a7c3b91e49:444-450 | exclude | none | Worker-only central outbox predicate; no identity getter; untouched per slice row | f0a7c3b91e49:444-450 | SOURCE-CONFIRMED |

Inventory count: 33 policies (live head set, excluding downgrade-only and superseded recreations). Selected for replace (source-backed reading): 17 policies (branch_isolation, counter_isolation, settings_isolation, doctor_isolation, service_isolation, schedule_isolation, doctor_service_isolation, exception_isolation, appointment_isolation, history_isolation, invoice_isolation, invoice_item_isolation, payment_isolation, refund_isolation, queue_isolation, outbox_isolation, impact_isolation). Excluded: 11 policies (users_read_self, users_update_self, session_isolation, token_isolation, membership_select, membership_insert, membership_update, membership_delete, audit_isolation, auth_worker_outbox_select, auth_worker_outbox_update). Indeterminate action: 5 policies (clinic_isolation, patient_isolation, notification_isolation, notification_read_isolation, idempotency_scope). Overall S3-POL-A scope: UNRESOLVED (exact policy/table set not source-proven).

Superseded or dropped policy names (present in migration source but not in the live head set): membership_isolation (created ec102d445fbc:212, dropped by b4e7c2a91d38:79), platform_admin_isolation (created ec102d445fbc:531, dropped by b4e7c2a91d38:140), platform_admin_read_self (created b4e7c2a91d38:143, dropped by c2e8b47f1a63:135), and the original ec102d445fbc versions of users_read_self, users_update_self, session_isolation, token_isolation, and audit_isolation (superseded by the a22g cutover versions and the c2e8b47f1a63 clinic-only audit version). Additionally, backend/scripts/enable_rls.sql contains 28 CREATE POLICY statements with definitions that differ from the alembic migration definitions (for example users_select_all with USING (true) and idempotency_all with USING (true)); that script is outside the alembic chain and is not part of the live head inventory.

## 5. Helper dependency and replacement analysis

### 5.1 Selected policy dependency trace

Each selected policy (the 17 above) has USING and WITH CHECK expressions that reference only the legacy clinic getter:

(clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)

Current identity getter dependency: app.current_clinic_id().

Definition of app.current_clinic_id() (backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py lines 34-38):

CREATE OR REPLACE FUNCTION app.current_clinic_id()
RETURNS UUID AS $$
    SELECT NULLIF(current_setting('app.current_clinic_id', true), '')::UUID;
$$ LANGUAGE SQL STABLE;

It reads the caller-set session GUC app.current_clinic_id. It has no backend/session binding, no expiry, and is caller-controlled (forgeable). It is NULL when the GUC is unset or empty, and the policy expressions already include the IS NOT NULL fail-closed guard, so a NULL clinic id fails closed.

Intended replacement for each selected policy: app.trusted_staff_clinic_id(), per the applicability correction (docs/security/CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md line 125).

Cross-check of policy expressions: no policy USING/WITH CHECK expression references app.trusted_clinic_id(), app.trusted_staff_clinic_id(), app.trusted_clinic_user_id(), app.trusted_context_kind(), or is_active_clinic_admin_for_clinic_context(). The only helper function calls appearing in policy expressions are app.current_user_id(), app.current_clinic_id(), app.trusted_user_id() (users_read_self, users_update_self, session_isolation, token_isolation after the a22 cutover), and app.is_active_clinic_admin() (membership_insert, membership_update, membership_delete).

### 5.2 Replacement helper contract: app.trusted_staff_clinic_id()

Source: backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py lines 293-308.

- Signature: app.trusted_staff_clinic_id() (no arguments).
- Return type: uuid.
- Accepted context kinds: 'user' and 'clinic' (kind IN ('user','clinic')); 'public' is excluded.
- Backend/session binding requirements: rc.backend_pid = pg_catalog.pg_backend_pid() and rc.backend_start = pg_catalog.pg_postmaster_start_time().
- Expiry/freshness checks: rc.expires_at > pg_catalog.now().
- NULL and missing-context behavior: returns NULL when no unexpired backend-bound ledger row matches.
- Membership/active-clinic checks: none in this getter. It does not check clinic membership or clinic status. (Contrast with app.is_active_clinic_admin_for_clinic_context, which does recheck membership and active clinic status.)
- SECURITY INVOKER or SECURITY DEFINER: SECURITY DEFINER.
- Owner and search path: owner clinicflow_definer (ALTER FUNCTION ... OWNER TO clinicflow_definer, line 311); SET search_path = pg_catalog, public.
- EXECUTE grants and revocations: REVOKE ALL ON FUNCTION app.trusted_staff_clinic_id() FROM PUBLIC; GRANT EXECUTE ON FUNCTION app.trusted_staff_clinic_id() TO clinicflow_app, clinicflow_rls_runtime.
- Deployed ownership/grants verification: NOT VERIFIED (no database or catalog access was performed).

Semantic impact of the replacement in the selected policies: the policy expressions become (for example) (clinic_id = app.trusted_staff_clinic_id() AND app.trusted_staff_clinic_id() IS NOT NULL) with the same IS NOT NULL fail-closed guard retained. Tenant scoping (clinic_id equality) is preserved. The replacement getter excludes the 'public' ledger kind (kind IN ('user','clinic')); whether the legacy GUC getter already excluded the public context cannot be proven from source, so this is a source-confirmed difference to be owner-decided. A user-kind ledger context also satisfies the getter (kind IN ('user','clinic')). Callers that set the legacy GUC without a ledger-bound context lose access. The rewrite does not add membership or active-clinic rechecks; any such requirement would need the separate is_active_clinic_admin_for_clinic_context helper.

### 5.3 Other helper contracts (source-confirmed where noted)

- app.current_user_id() (a6fc060e752a:26-30): no arguments, returns uuid, LANGUAGE SQL, STABLE, no explicit security clause (SECURITY INVOKER default), no search_path pin. Reads GUC app.current_user_id; NULL when unset/empty; caller-controlled.
- app.current_clinic_id() (a6fc060e752a:33-38): no arguments, returns uuid, LANGUAGE SQL, STABLE, no explicit security clause (SECURITY INVOKER default), no search_path pin. Reads GUC app.current_clinic_id; NULL when unset/empty; caller-controlled.
- app.is_active_clinic_admin(p_clinic_id uuid) (head version a21a00000001:32-47; first version b4e7c2a91d38:48-64): returns boolean, LANGUAGE sql, STABLE, SECURITY DEFINER, SET search_path = pg_catalog, public. Head body matches an active clinic_admin membership row for p_clinic_id with user_id = app.trusted_user_id() (kind='user' only). Owner is preserved by CREATE OR REPLACE (source does not confirm the owner; initial owner not ALTERed in the inspected sources). EXECUTE was granted to clinicflow_app (b4e7c2a91d38:70); REVOKE ALL FROM PUBLIC was issued. No backend binding or expiry in the helper itself.
- app.trusted_user_id() (f0a7c3b91e46:254-267): no arguments, returns uuid, LANGUAGE sql, STABLE, SECURITY DEFINER, SET search_path = pg_catalog, public, app_private. Requires kind='user' and unexpired backend-bound row. Owner clinicflow_definer. Grants EXECUTE to clinicflow_app, clinicflow_rls_runtime, clinicflow_auth, clinicflow_platform. Revoke ALL FROM PUBLIC.
- app.trusted_clinic_id() (f0a7c3b91e46:278-291): no arguments, returns uuid, LANGUAGE sql, STABLE, SECURITY DEFINER, SET search_path = pg_catalog, public, app_private. Accepts kind IN ('user','clinic','public'). No user_id non-null requirement (unlike app.trusted_clinic_user_id()). Owner clinicflow_definer. Grants EXECUTE to clinicflow_app, clinicflow_rls_runtime, clinicflow_auth, clinicflow_platform.
- app.trusted_context_kind() (f0a7c3b91e46:302-314): no arguments, returns text, LANGUAGE sql, STABLE, SECURITY DEFINER, SET search_path = pg_catalog, public, app_private. Returns the kind of an unexpired backend-bound row. Grants include public in addition to the other roles.
- app.trusted_clinic_user_id() (b5c100000001:36-51): no arguments, returns uuid, LANGUAGE sql, STABLE, SECURITY DEFINER, SET search_path = pg_catalog, public. Requires kind='clinic', user_id IS NOT NULL, clinic_id IS NOT NULL, unexpired backend-bound row. Owner clinicflow_definer. Grants EXECUTE to clinicflow_app, clinicflow_rls_runtime.
- app.is_active_clinic_admin_for_clinic_context(p_clinic_id uuid) (b5c100000001:60-81): parameter p_clinic_id uuid, returns boolean, LANGUAGE sql, STABLE, SECURITY DEFINER, SET search_path = pg_catalog, public. Requires p_clinic_id IS NOT NULL, an active clinic_admin membership row for p_clinic_id with user_id = app.trusted_clinic_user_id(), p_clinic_id = app.trusted_staff_clinic_id(), and an active clinic row for p_clinic_id. Owner clinicflow_definer. Grants EXECUTE to clinicflow_app, clinicflow_rls_runtime.
- app.end_request_contexts(p_session_id uuid, p_nonces text[], p_backend_pids integer[] DEFAULT NULL) (a23b00000001:38-...): returns integer, LANGUAGE plpgsql, SECURITY DEFINER, SET search_path = pg_catalog, public. Validates nonce shape and cardinality (1..64, pattern 16-64 chars) and that backend pid cardinality matches when provided; deletes ledger rows by session_id and nonce set, optionally restricted to backend pids. Owner clinicflow_definer. Grants EXECUTE to clinicflow_rls_runtime, clinicflow_platform.
- app.end_request_context() (f0a7c3b91e46:328-338): returns void, LANGUAGE sql, SECURITY DEFINER, SET search_path = pg_catalog, public, app_private. Deletes ledger rows for the current backend. Cleanup path, out of S3-POL-A scope.
- app.guard_user_security_columns() (head version f7a1c9d2e480, first version b4e7c2a91d38:158-190; trigger created at b4e7c2a91d38:199-203): returns trigger, LANGUAGE plpgsql, no explicit security clause (SECURITY INVOKER default), SET search_path = pg_catalog, public. Trigger users_guard_security_columns BEFORE UPDATE ON users. Head body: changes to security-sensitive columns (id, email, password_hash, is_active, is_verified, last_login_at) are blocked unless the caller is superuser/bypassrls, or (app.allow_user_security_update = 'on' AND session_user = 'clinicflow_auth'), or current_user = 'clinicflow_definer' (which still blocks password_hash, is_verified, last_login_at changes). Owner not ALTERed in the inspected sources.

All deployed ownership/grants/privileges listed above are source definitions only; effective deployed privileges were not inspected (no catalog access).

## 6. Membership and authorization semantic preservation

Membership behavior is preserved only if no membership policy, membership helper, or is_active_clinic_admin caller is modified by S3-POL-A. The policy inventory (Section 4.2) shows that none of the selected replace policies touches clinic_memberships.

Membership policies on clinic_memberships (head versions, b4e7c2a91d38:82-135):

- membership_select (SELECT): USING ((user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL) OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)).
- membership_insert (INSERT): WITH CHECK ((user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL AND role = 'patient' AND status = 'active') OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL AND app.is_active_clinic_admin(app.current_clinic_id()))).
- membership_update (UPDATE): USING and WITH CHECK (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL AND app.is_active_clinic_admin(app.current_clinic_id())).
- membership_delete (DELETE): USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL AND app.is_active_clinic_admin(app.current_clinic_id())).

Membership helpers and callers:

- app.is_active_clinic_admin(uuid): callers are membership_insert, membership_update, and membership_delete (b4e7c2a91d38:92-135). It checks for an active clinic_admin membership row (cm.clinic_id = p_clinic_id, cm.user_id = the user id source, cm.role = 'clinic_admin', cm.status = 'active').
- User self read/update: users_read_self and users_update_self use app.trusted_user_id() (a22g10000001). The users security trigger guard (app.guard_user_security_columns()) remains in place.
- Suspended-clinic behavior: membership requires status = 'active' in the membership rows checked by is_active_clinic_admin and by is_active_clinic_admin_for_clinic_context.
- trusted_clinic_user_id() and is_active_clinic_admin_for_clinic_context(p_clinic_id uuid) exist as trusted clinic-context variants (b5c100000001:36-81) but are not used by any policy at head.

Explicit membership exclusion list (all outside S3-POL-A scope):

- Relations: clinic_memberships.
- Policies: membership_select, membership_insert, membership_update, membership_delete.
- Helpers: app.is_active_clinic_admin (head version uses app.trusted_user_id(); original used app.current_user_id()), app.trusted_clinic_user_id(), app.is_active_clinic_admin_for_clinic_context().
- Callers: membership_insert, membership_update, membership_delete policies.
- guard_user_security_columns() trigger on users (head version f7a1c9d2e480; user security columns, not membership).
- app.current_user_id() and app.current_clinic_id() legacy getters remain in use by the membership policies.

D4 classification: CONDITIONAL. Source-backed inspection demonstrates that the membership semantics (membership_select/insert/update/delete behavior, is_active_clinic_admin semantics, suspended-clinic membership rules, and the user security column guard) are outside the S3-POL-A selected policy set and are unchanged by the proposed slice. D4 owner approval remains necessary for any membership-touching slice; D4 has not been approved.

## 7. Boundary exclusion verification

| Boundary | Source evidence | Exclusion proven? |
|---|---|---|
| Membership | membership_select, membership_insert, membership_update, membership_delete on clinic_memberships (b4e7c2a91d38:82-135); is_active_clinic_admin callers; no membership policy appears in the selected replace set (Section 4.2) | YES (membership policies excluded from selected set; unchanged) |
| Public access | begin_public_context, begin_public_session, clinicflow_public role, public revoke (a1c0d1000001, a20000000001); no public relation appears in the selected replace set | YES (no public relation in selected set) |
| Platform admin | platform_admin policies dropped at head (platform_admin_isolation created ec102d445fbc:531, dropped by b4e7c2a91d38:140; platform_admin_read_self created b4e7c2a91d38:143, dropped by c2e8b47f1a63:135); audit_isolation head version is clinic-only (c2e8b47f1a63:84-95) | YES (platform/audit policies excluded from selected set) |
| Patient | patient_isolation on patients (ec102d445fbc:257-268); not in the selected replace set | NOT PROVEN (action indeterminate; see Section 4.1) |
| Worker | auth_worker_outbox_select, auth_worker_outbox_update on notification_outbox (f0a7c3b91e49:436-450); worker role grants; no worker policy in the selected replace set | YES (worker policies excluded from selected set) |
| Cleanup | app.end_request_contexts (a23b00000001:38-...), app.end_request_context (f0a7c3b91e46:328-338), end_session_contexts retired (a23c00000001) | YES (no cleanup identity function or policy is in the selected replace set) |
| Grants | No grant, revoke, role, or schema statement is part of the proposed S3-POL-A action (the action is a policy expression rewrite only) | YES (proposed action includes no grant changes) |
| Application | No application source file is in scope; application request-context or JWT behavior is not modified | YES (no application change in the proposed action) |

## 8. CL-01, CL-12, F-09, N-02 and other prerequisites

### 8.1 CL-01

The broad Rev3.7 gate-level impact of CL-01 is preserved: CL-01 blocks all eight gate dimensions. For S3-POL-A, cleanup identity changes are absent from the exact S3-POL-A file/object scope (no cleanup function is referenced by the selected policies; see Section 7 Cleanup). Per the final activity gate correction (docs/security/CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md), CL-01 for S3-POL-A is CONDITIONAL: pairwise matching design approval is required only if cleanup identity changes are in slice scope. For this assessment, cleanup identity changes are not in the selected scope, so no pairwise matching prerequisite is claimed.

### 8.2 CL-12

CL-12 is separated into two questions:

1. Broad unresolved owner disposition: CL-12 remains UNRESOLVED - OWNER DISPOSITION REQUIRED across all eight gate dimensions. This status is preserved and is not downgraded.
2. Technical policy-to-helper dependency verification for the selected policies: BLOCKS the S3-POL-A slice. Required checklist (from docs/security/CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md section 5):

1. Inventory the selected policies (exact policy names, table, command, and current predicate).
2. For each selected policy, record its current helper dependency (legacy clinic getter vs trusted helper).
3. Identify the intended trusted-helper replacement for each selected policy (for the S3-POL-A staff-tenant policy rewrite, the replacement is app.trusted_staff_clinic_id()).
4. Verify each involved trusted helper's semantics from authoritative source evidence: accepted context kinds, NULL behavior, grants/ownership, search path.
5. Confirm no membership policy, membership helper, or is_active_clinic_admin caller is modified (D4 scope confirmation).
6. Confirm no cleanup identity behavior changes (CL-01 scope).

### 8.3 F-09 / CL-26

Strict reverse-downgrade evidence is mandatory for any migration rehearsal slice (rollback boundary: strict reverse downgrade to exact prior expressions/grants; disposable DB snapshot/reset; hash comparison to the S-01/S-03/S-06/S-07 baseline captures) and requires owner acceptance for the disposable rehearsal window (F-09 owner decision). Full runtime transaction/rollback evidence is only required if the slice changes transaction or migration behavior; for a policy-only slice such as S3-POL-A it is NOT required. No migration, rehearsal, downgrade, or rollback was executed.

### 8.4 N-02

The local environment must not be assumed to meet the isolated disposable definition. This task did not connect to a database or run catalog queries. Environment-boundary evidence (isolated local disposable definition) is still required and remains open.

### 8.5 Other prerequisites classification

- Directly relevant to S3-POL-A: D4 scope confirmation (no membership semantics change), CL-12 policy-to-helper dependency verification checklist, Stage-2 design approval and O12-S2-V-01..11 applicability to the selected slice, F-09 acceptance for the later rehearsal window.
- Relevant only to S4-GRANT or later G2: legacy getter grant revokes (O12-S2-V-05), full deployed catalog snapshot/baseline capture (O12-S2-V-01 for S2-REH/G2), numeric expected-set owner acceptance (G2-01/02/03), G2 execution/closure/production readiness prerequisites.
- Broad gate-level blockers but not direct S3-POL-A technical dependencies: CL-01 broad Rev3.7 impact (preserved), CL-02 owner disposition, N-02 for rollout/production, G2 execution/closure/production readiness, G2-11, G2-20.
- Unresolved due insufficient evidence: the exact S3-POL-A policy/table set (marked UNRESOLVED in Section 4.1), deployed ownership/grants/privileges of the trusted helpers (Section 5.2), and the environment-boundary evidence (N-02).

## 9. Proposed S3-POL-A acceptance criteria

Proposed, non-approved acceptance checklist. Classifications use: DESIGN DEFINITION REQUIRED, SOURCE VERIFICATION REQUIRED, OWNER DECISION REQUIRED, LATER IMPLEMENTATION EVIDENCE, NOT APPLICABLE TO S3-POL-A.

| # | Criterion | Classification |
|---|---|---|
| 1 | Exact policy/relation inventory | SOURCE VERIFICATION REQUIRED |
| 2 | Exact migration scope | SOURCE VERIFICATION REQUIRED |
| 3 | Existing policy expression capture | SOURCE VERIFICATION REQUIRED |
| 4 | Existing helper dependency verification | SOURCE VERIFICATION REQUIRED |
| 5 | Trusted replacement helper contract | DESIGN DEFINITION REQUIRED |
| 6 | Authorization semantic equivalence or explicitly approved change | OWNER DECISION REQUIRED |
| 7 | Membership/public/platform/patient/worker/cleanup exclusions | SOURCE VERIFICATION REQUIRED |
| 8 | Function ownership and privilege implications | SOURCE VERIFICATION REQUIRED |
| 9 | No unapproved grants, revokes, role, schema, or application changes | SOURCE VERIFICATION REQUIRED |
| 10 | Required positive and negative disposable-database tests for the later authorized implementation phase | LATER IMPLEMENTATION EVIDENCE |
| 11 | Strict reverse-downgrade evidence for a later migration rehearsal | LATER IMPLEMENTATION EVIDENCE |
| 12 | Post-change catalog/hash evidence for changed objects | LATER IMPLEMENTATION EVIDENCE |
| 13 | Review and separate implementation authorization | OWNER DECISION REQUIRED |

No proposed acceptance criterion has been approved.

## 10. Final decision assessment

Conclusion A (scope precision): NOT ELIGIBLE - SCOPE UNRESOLVED

The exact S3-POL-A policy/table/helper set is not source-proven: the slice row does not enumerate the policy set, and the action for clinic_isolation, patient_isolation, notification_isolation, notification_read_isolation, and idempotency_scope is indeterminate from permitted sources. The source-backed reading selects 17 replace policies and excludes 11 policies, but the indeterminate set prevents a precise scope statement.

Conclusion B (technical evidence): NOT ELIGIBLE - EVIDENCE INCOMPLETE

Existing policy expressions and helper dependencies are source-reconciled for the 33-policy inventory, but the replacement helper semantics are only partially source-verified: app.trusted_staff_clinic_id() semantics (signature, context kinds, backend binding, expiry, owner, search path, grants) are source-confirmed for the helper definition, while effective deployed ownership/grants/privileges are NOT verified (no catalog access). The replacement's semantic equivalence to the legacy current_clinic_id() based predicates is not proven (identity source changes from caller-set GUC to ledger-bound trusted context; trusted_staff_clinic_id() excludes the 'public' ledger kind; no membership or active-clinic recheck added). Membership exclusion (D4) is CONDITIONAL and requires the source-backed scope confirmation recorded in Section 6.

Conclusion C (authorization eligibility): NOT ELIGIBLE - SCOPE UNRESOLVED

S3-POL-A cannot be submitted for a separate implementation-authorization review in this assessment because the exact scope is unresolved (Conclusion A). Remaining conditions: (1) source-exact resolution of the indeterminate policies clinic_isolation, patient_isolation, notification_isolation, notification_read_isolation, idempotency_scope; (2) deployed verification of trusted helper ownership/grants; (3) explicit owner decision on the semantic impact of replacing the legacy clinic getter with app.trusted_staff_clinic_id().

The allowed conclusion strings use "-" in place of the em dash shown in the task text because the deliverable must be pure ASCII.

## 11. Strict exclusions

This task authorizes documentation and source-file inspection only. It does NOT authorize:

- Code changes.
- Database connections or SQL execution.
- Catalog queries or database evidence generation.
- Migrations, tests, rehearsals, downgrades, or rollback execution.
- RLS, policy, function, role, grant, revoke, or schema changes.
- Application or configuration changes.
- Deployment or production access.
- Owner approvals, risk acceptance, or gate closure.
- Modifications to authoritative decision records or prior reports.
- Git staging, commit, push, cleanup, or branch switching.

If a fact cannot be proven from permitted sources, it is marked UNRESOLVED.

## 12. Completion report

1. Exact file path and line count: docs/security/CF_O12_S3_POL_A_READ_ONLY_EVIDENCE_AND_SCOPE_ASSESSMENT_2026-12-26.md (382 lines).
2. Branch and HEAD before: feature/clinicflow-security-architecture-preservation-1, 541d8a7b239d28306f770fb52113f7b5b5425ec9. Branch and HEAD after: unchanged (same branch, same HEAD).
3. Git status before: as recorded in Section 2 (one modified file frontend/tsconfig.app.tsbuildinfo; many pre-existing untracked files). Git status after: unchanged except the single new report file.
4. Source files inspected: listed in Section 3 (required source documents plus migration and application source files needed for policy/helper dependency verification).
5. Exact policy/relation/helper inventory count: 33 policies; 28 relations (public.users, public.auth_sessions, public.auth_tokens, clinics, clinic_branches, clinic_counters, clinic_settings, doctors, patients, services, doctor_schedules, doctor_services, schedule_exceptions, appointments, appointment_status_history, invoices, invoice_items, payments, refunds, queue_entries, notification_outbox, notifications, clinic_memberships, audit_logs, idempotency_keys, availability_impacts, notification_reads); 11 required helper functions (app.current_user_id(), app.current_clinic_id(), app.is_active_clinic_admin(uuid), app.trusted_clinic_id(), app.trusted_staff_clinic_id(), app.trusted_clinic_user_id(), app.is_active_clinic_admin_for_clinic_context(uuid), app.trusted_user_id(), app.trusted_context_kind(), app.end_request_contexts(uuid, text[], integer[]), app.guard_user_security_columns()) plus app.end_request_context() for the cleanup path.
6. Proven exclusions and unresolved exclusions: proven exclusions: membership (policies, helpers, callers), public access paths, platform admin paths, worker policies, cleanup identity, grants, application. Unresolved exclusion: patient_isolation (action indeterminate), clinic_isolation (action indeterminate), notification_isolation (action indeterminate), notification_read_isolation (action indeterminate), idempotency_scope (action indeterminate); deployed ownership/grants/privileges of helpers not verified.
7. Remaining S3-POL-A prerequisites: source-exact resolution of the indeterminate policies; deployed verification of trusted helper ownership/grants; explicit owner decision on the semantic impact of the legacy clinic getter to app.trusted_staff_clinic_id() replacement; N-02 environment-boundary evidence; D4 scope confirmation record; CL-12 policy-to-helper dependency verification; F-09 acceptance for the later rehearsal window.
8. Authorization eligibility conclusion: NOT ELIGIBLE - SCOPE UNRESOLVED (see Section 10).
9. Confirmation that no previous or authoritative document was modified: no existing file was modified; only the single new report file was created.
10. Confirmation that no database, catalog, code, test, migration, rehearsal, deployment, or Git write operation occurred: none performed.
