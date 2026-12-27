# CF-O12 S3-POL-A Owner Decision Review Package Correction - AR-01 to AR-07

Date: 2026-12-27
Project: ClinicFlow
Branch (before): feature/clinicflow-security-architecture-preservation-1
HEAD (before): 541d8a7b239d28306f770fb52113f7b5b5425ec9
Status: DOCUMENTATION-ONLY APPEND-ONLY CORRECTION RECORD - NOT AN APPROVAL RECORD, NOT IMPLEMENTATION AUTHORIZATION, NOT GATE CLOSURE

## 1. Document identity, purpose and supplement status

This document supplements:

`docs/security/CF_O12_S3_POL_A_OWNER_DECISION_REVIEW_PACKAGE_2026-12-27.md` (the "original package").

It addresses independent adversarial review findings AR-01 through AR-07, which resulted in the original package being rated NOT READY FOR OWNER REVIEW. Its purpose is to make the owner decision record internally consistent, accurately reflect controlling source documents, and improve audit traceability.

This document **supplements the original package and does not replace, overwrite, rewrite, delete, rename, reorganize, or modify it**. No source document, decision register, approval addendum, prior assessment, migration, application code, test, database object, role, grant, policy, RLS definition, or configuration is modified.

All seven decisions D-S3A-01 through D-S3A-07 remain **PENDING**. This document creates no owner decision, approval, approval date, owner rationale, implementation authorization, rehearsal authorization, or gate closure. Recommendations quoted from source documents remain advisory proposals only.

Where a statement in the original package is corrected here, the original line remains preserved unchanged; readers should apply this correction record alongside the original package.

## 2. Source references and verified line ranges

All line ranges below were checked against the actual current repository files during this task (read-only). No unverified line number is copied forward.

- `docs/security/CF_O12_S3_POL_A_OWNER_DECISION_REVIEW_PACKAGE_2026-12-27.md` (original package under correction): Section 2 line 21, line 24; Section 3 line 79, line 82; Section 4 line 102, line 127; Section 9 line 321, line 327, lines 354-357; Section 10 matrix lines 361-369; Section 10.1 items 1-7 lines 371-379; Section 11 lines 381-394; Section 12 lines 396-408.
- `docs/security/CF_O12_S3_POL_A_SCOPE_RESOLUTION_AND_SEMANTIC_DECISION_PACKAGE_2026-12-26.md`: Section 4 lines 76-116 (table lines 80-116; reconciliation check line 116); Section 5 lines 118-186 (5.1 clinic_isolation lines 120-131; 5.2 patient_isolation lines 133-146; 5.3 notification_isolation lines 147-160; 5.4 notification_read_isolation lines 161-173; 5.5 idempotency_scope lines 174-186); Section 6 lines 188-218; Section 7 lines 220-238; Section 8 lines 240-302; Section 9 D-S3A-01..07 definitions lines 304-366 (D-S3A-01 308-316; D-S3A-02 318-326; D-S3A-03 328-334; D-S3A-04 336-342; D-S3A-05 344-350; D-S3A-06 352-358; D-S3A-07 360-365); Section 10 lines 367-390; Section 11 lines 391-416; Section 12 lines 418-429.
- `docs/security/CF_O12_S3_POL_A_POSTGRES_BACKEND_IDENTITY_TERMINOLOGY_CORRECTION_2026-12-26.md`: issue identification lines 16-26; PostgreSQL function semantics lines 28-64; corrected interpretation lines 66-79; expiry separation lines 99-113; original-package impact lines 115-136; exact recommended replacement wording at line 142; label at lines 144-148; status preservation lines 150-164.
- `docs/security/CF_O12_MANDATORY_PREREQUISITE_DECISION_PACKAGE_2026-12-26.md`: OWN/gate status lines 36-53; Activity 2 lines 64-66; Section 7 mandatory prerequisites lines 126-143 (CL-02/CL-12 wording at line 139; deferred list at line 142); owner decisions lines 146-160; source conflict note line 255; GO/NO-GO lines 259-267.
- `docs/security/CF_O12_DECISION_PACKAGE_INDEPENDENT_CONSISTENCY_AUDIT_2026-12-26.md`: OWN reconciliation lines 80-93; G2-01/02/03 lines 95-113; CL-01 lines 119-141; N-02 lines 144-161; Stage-2 approval conditions lines 165-195; findings F-01..F-12 lines 203-322; F-04 lines 233-240; F-05 lines 243-250; F-08 lines 273-281; corrected dependency matrix lines 325-359; exact replacement wordings lines 363-444; open owner decisions lines 447-466; final GO/NO-GO lines 470-480.
- `docs/security/CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md`: N-02 correction lines 29-52; D4 correction lines 56-76; CL-01 gate versus activity tables lines 80-106; CL-12 split lines 110-130; corrected final activity-level matrix lines 134-164; consistency audit lines 168-176; final status lines 180-193.
- `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`: O12/G2 status line 28; D4 pending line 271; N-02 pending line 279; F-09 pending lines 281, 384; G2 criterion correction line 367; change-control statement line 575; 2026-12-25 owner decision addendum lines 595-624 (decisions 601-608; combined boundary 610-613; narrow effect and implementation prerequisite 615-619).
- `docs/security/CF_OWNER_DECISION_2026-12-25_01.md`: OWN-11 lines 10-21; OWN-02 lines 23-35; OWN-01 lines 37-57; OWN-03 lines 59-72; combined boundary lines 74-86; remaining mandatory prerequisites line 94.
- `docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md`: head-state facts C.1/C.2 lines 126-155; C.6 correction line 207; C.7 lines 212-225; 33-policy reconciliation D.2/D.3 lines 251-303; H.2 lines 487-497; H.3 lines 499-514 (clinic_isolation 503; 18 simple clinic tables 504; idempotency_scope 509; impact_isolation 510; notification_read_isolation 511); H.4 lines 516-527.
- `docs/security/CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md`: verdict line 22; verification inventory row 25 notification_isolation line 90; row 33 notification_read_isolation line 98; reuse/context note line 153; pool/concurrency tests line 248; conditions O12-S2-V-01..V-11 lines 262-272; pooler/start reuse note line 301.
- `docs/security/CF_O12_S1_DESIGN_REV3_4_FINAL_ACCEPTANCE_MATRIX_AND_DECISION_RECONCILIATION_2026-12-25.md`: CL-02/CL-12 "block none of these gates" line 114; CL-02 gate row line 210.
- `docs/security/CF_O12_S1_DESIGN_REV3_7_CL21_PRODUCTION_READINESS_FINAL_RECONCILIATION_2026-12-25.md`: CL-02 disposition lines 77-98; CL-12 disposition lines 100-118; final matrix legend line 128; CL-02 row line 133; CL-12 row line 143; disposition explanation line 162.
- Migration source: `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py` lines 291-315 (`app.trusted_staff_clinic_id()` definition, binding comparisons 302-303, kind/non-null filters 304-306, expiry 307, owner/grants 311-315).

No database connection, catalog query, migration, test, rehearsal, downgrade, deployment, or Git write operation was performed.

## 3. AR-01 - Corrected decision dependency ordering (MAJOR)

### 3.1 Original defect (not silently overwritten)

Original package Section 3 line 79 states D-S3A-01 "Depends on D-S3A-02 ... and is logically dependent on D-S3A-03, D-S3A-04, D-S3A-05, D-S3A-06". Original Section 10 matrix line 363 states D-S3A-01 "Depends on D-S3A-02..06 logically inform boundary choice" and "No (boundary should follow 02..06)", while lines 364-368 state D-S3A-02 through D-S3A-06 each "Depend on D-S3A-01". That is a circular dependency.

Source basis: scope-resolution package lines 308-326 (D-S3A-02 decides semantic acceptance for "the 17 candidate policies", presupposing D-S3A-01; D-S3A-03..06 are separate exclusion/scope decisions) and lines 418-429 (recommended owner decision sequence without a circular prerequisite).

### 3.2 Corrected decision model

- **D-S3A-01:** Establishes the proposed 17 REPLACE / 16 RETAIN-EXCLUDE boundary.
- **D-S3A-02:** Evaluates and accepts or rejects the proposed helper semantic change for the 17-policy candidate set. It logically follows D-S3A-01.
- **D-S3A-03 through D-S3A-06:** Are independently decidable exclusion/scope questions. Their Option B outcomes, if selected, may require reopening D-S3A-01 and revising the proposed boundary.
- **D-S3A-07:** Is an independent acknowledgement of remaining prerequisites. It is not a technical prerequisite or independent gate condition.

The claim that D-S3A-01 depends on D-S3A-02 through D-S3A-06 is removed from the corrected dependency model. No option is selected for the owner; all seven remain PENDING.

### 3.3 Corrected ordering and conditional-reopening matrix

| Decision | Correct logical dependency | Independently decidable? | Position in corrected ordering | Conditional reopening / effect | Owner status |
|---|---|---|---|---|---|
| D-S3A-01 | None for proposing the 17 REPLACE / 16 RETAIN-EXCLUDE boundary; informed by D-S3A-03..06 outcomes | YES as the baseline boundary proposal (Option A); must be revisited if any of D-S3A-03..06 Option B is selected | First for the baseline boundary, then re-check after 03..06 | Option C or any Option B of 03..06 changes the boundary and requires updated candidate reconciliation | PENDING |
| D-S3A-02 | D-S3A-01 (semantics accepted/rejected for the resulting 17-policy candidate set); terminology correction report | NO for semantic acceptance itself; depends on the prior boundary | Follows D-S3A-01 (and any resulting boundary revision) | Changes semantics within the boundary; does not by itself change boundary size | PENDING |
| D-S3A-03 | None (independent patient exclusion/scope question) | YES | Independent of 01/02 ordering | Option B may require reopening D-S3A-01 and revising the 17/16 split | PENDING |
| D-S3A-04 | None (independent mixed notification exclusion/scope question) | YES | Independent of 01/02 ordering | Option B may require reopening D-S3A-01 and revising the 17/16 split | PENDING |
| D-S3A-05 | None for the S3-POL-A exclusion decision; D4 owner approval if membership-touching redesign is pursued | YES for exclusion/scope; membership redesign is a separate track | Independent of 01/02 ordering | Option B may require reopening D-S3A-01 and revising the 17/16 split | PENDING |
| D-S3A-06 | None (independent idempotency exclusion/scope question) | YES | Independent of 01/02 ordering | Option B may require reopening D-S3A-01 and revising the 17/16 split | PENDING |
| D-S3A-07 | None (independent acknowledgement only; see AR-05) | YES | Independent acknowledgement; not a sequencing gate | No boundary change; does not resolve external prerequisites | PENDING |

### 3.4 Conditional-reopening explanation

D-S3A-03 through D-S3A-06 each have an Option A (retain/exclude unchanged, preserving the proposed 17/16 boundary) and an Option B (include in or expand S3-POL-A scope). Because the original package's D-S3A-01 Option C covers attempting to include one or more of the five formerly indeterminate policies (scope-resolution package lines 314-315), any owner selection of Option B under D-S3A-03, D-S3A-04, D-S3A-05 or D-S3A-06 is inconsistent with the unchanged 17/16 boundary and requires reopening D-S3A-01, updating the exact candidate list, and re-checking D-S3A-02's applicability. Conversely, D-S3A-02 cannot be finally evaluated until the boundary it applies to is settled. D-S3A-07 adds no ordering constraint.

## 4. AR-02 - Corrected CL-12 and N-02 classification (MAJOR)

### 4.1 Controlling source

`docs/security/CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md` is the controlling source for the activity-level interpretation in Sections 4.2-4.4 (lines 29-52, 110-130, 134-164, 168-176). Earlier documents are preserved as historical scope statements, not treated as unresolved contradictions once the later correction has resolved the applicability split.

### 4.2 CL-12 corrected distinction

- Broad CL-12 owner disposition remains **UNRESOLVED - OWNER DISPOSITION REQUIRED** across the eight Rev3.7 gate dimensions (final correction lines 117, 146, 161, 173, 176; Rev3.7 lines 118, 128, 143, 162).
- That broad owner disposition **does not independently block S3-POL-A** (final correction lines 117, 146, 161, 172, 176; scope-resolution package lines 39, 403).
- Technical verification of selected-policy/helper dependencies **BLOCKS S3-POL-A implementation review until completed** (final correction lines 119, 121-129, 147, 162, 176; scope-resolution package lines 39, 376, 383-389, 404). This includes the exact selected policy/relation/command/predicate inventory, current helper dependency per policy, intended `app.trusted_staff_clinic_id()` replacement, source-level trusted helper semantics/kinds/NULL/ownership/grants/search_path, and confirmation that no membership or cleanup identity behavior changes.

### 4.3 N-02 corrected distinction

- N-02 infrastructure-specific requirements (manifest, registry, heartbeat, `application_name` enforcement, cutover tool and signatories) **may be NOT APPLICABLE** for a demonstrably isolated disposable local PostgreSQL environment (final correction lines 35-41, 47, 164, 174; audit F-04 lines 233-240).
- Evidence establishing that the actual rehearsal environment is isolated and disposable remains **mandatory** (final correction lines 36, 41, 52, 142, 164, 174).
- Until that environment boundary is evidenced, **S2-REH and S3-POL-A remain BLOCKED** as specified by the controlling correction (final correction lines 41, 142-143, 164, 170, 174, 186-187; scope-resolution package line 405; mandatory prerequisite package line 255). No local DB is assumed isolated. The absence of an OWN-04 record does not prove an exception mandatory or unnecessary (final correction line 52; audit line 158).

### 4.4 Corrected classification of original Section 10.1 items 2 and 3

Original Section 10.1 item 2 (line 374) and item 3 (line 375) are reclassified as **differences in applicability/scope already resolved by the later authoritative correction**, not as unreconciled contradictions. The controlling document is `CF_O12_FINAL_ACTIVITY_GATE_CONSISTENCY_CORRECTION_2026-12-26.md`. The operative statements in original package Section 9 line 327 and Section 11 lines 390-391 are consistent with this controlling source and are preserved.

### 4.5 Citation correction

Original Section 10.1 item 2 cites "Mandatory prerequisite package lines 139,142" for the CL-02/CL-12 "NOT required for S3-POL-A" statement. Only **line 139** contains that wording ("Reconciliation of CL-02 and CL-12 owner dispositions is NOT required for S3-POL-A (they remain UNRESOLVED but do not block this slice)"). **Line 142** lists other deferred items and must not be cited for that statement. Corrected citation: `CF_O12_MANDATORY_PREREQUISITE_DECISION_PACKAGE_2026-12-26.md:139` only.

### 4.6 Separate genuine conflict - Rev3.4 versus Rev3.6/Rev3.7 CL-02/CL-12

Using independent consistency audit F-08 (lines 273-281), a separate, broader historical conflict is recorded and **not claimed to be resolved**:

- `CF_O12_S1_DESIGN_REV3_4_FINAL_ACCEPTANCE_MATRIX_AND_DECISION_RECONCILIATION_2026-12-25.md:114` states "CL-02 and CL-12 block none of these gates"; line 210 records CL-02 as "No" across all eight gate columns; audit F-08 line 277 also cites Rev3.4 CL-02 row ("None unless contract change required").
- `CF_O12_S1_DESIGN_REV3_6_GATE_IMPACT_AND_PRODUCTION_READINESS_RECONCILIATION_2026-12-25.md` and `CF_O12_S1_DESIGN_REV3_7_CL21_PRODUCTION_READINESS_FINAL_RECONCILIATION_2026-12-25.md` (lines 98, 118, 128, 133, 143, 162) record CL-02 and CL-12 as **UNRESOLVED - OWNER DISPOSITION REQUIRED** across all eight gate dimensions.
- The consolidated decision register contains no explicit disposition for CL-02 or CL-12 (audit F-08 lines 277-280; mandatory prerequisite package line 255).
- Audit F-08 classification: **UNRESOLVED**; owner action required: **Yes (CL-02 and CL-12 owner dispositions)** (lines 279-281). This broader gate-level conflict is distinct from the S3-POL-A activity-level scope split resolved by the final correction and remains unresolved.

## 5. AR-03 - Corrected source index and citations (MINOR)

### 5.1 Corrected source index record for the original package Section 2 line 21

Verified ranges in `docs/security/CF_O12_S3_POL_A_SCOPE_RESOLUTION_AND_SEMANTIC_DECISION_PACKAGE_2026-12-26.md`:

| Section | Subject | Verified line range |
|---|---|---|
| Section 4 | Existing 33-policy inventory reconciliation (table lines 80-116; reconciliation check line 116) | lines 76-116 |
| Section 5 | Individual assessment of the five indeterminate policies, including `idempotency_scope` at lines 174-186 | lines 118-186 |
| Section 6 | Reassessment of the 17 proposed replacement policies | lines 188-218 |
| Section 7 | Existing-versus-proposed helper semantic comparison | lines 220-238 |
| Section 8 | Exact proposed S3-POL-A candidate boundary | lines 240-302 |
| Section 9 | D-S3A-01..07 definitions (308-316, 318-326, 328-334, 336-342, 344-350, 352-358, 360-365) | lines 304-366 |
| Section 10 | Technical prerequisites and evidence still outstanding | lines 367-390 |
| Section 11 | Gate and authorization impact matrix | lines 391-416 |

The original package's line 21 ranges (76-102, 104-161, 163-199, 201-230, 232-302, 368-394, 396-416) are superseded by the verified table above. In particular, the original ranges truncated the 33-policy reconciliation table and omitted Section 5.5 `idempotency_scope` (lines 174-186).

### 5.2 Extended independent consistency audit citation

Original package Section 2 line 24 cites audit "CL-01/CL-12/N-02 analysis lines 119-161". Verified corrections:

- CL-01 impact reconciliation: lines 119-141.
- N-02 applicability determination: lines 144-161.
- CL-12/CL-02 historical conflict F-08: **lines 273-281** (add to source index).
- Stage-2 approval/S3-POL-A prerequisites: lines 165-195.
- Corrected dependency matrix: lines 325-359.

### 5.3 Other verified source ranges used by this correction

See Section 2 above. Every line range in this correction was checked against the current file before recording.

## 6. AR-04 - Expanded Stage-2 design discrepancy description (MINOR)

Original package Section 10.1 item 4 (line 376) mentioned only `notification_isolation` in Stage-2 H.3 line 504. The verified discrepancy is broader:

1. Stage-2 design `CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md:504` groups "18 simple clinic tables (`branch` ... `notification`)" for proposed `trusted_staff_clinic_id()` with `IS NOT NULL`, citing `ec102d445fbc:182-463`. That contiguous group includes both **`patient_isolation`** (scope-resolution package Section 5.2 lines 133-146, excluded pending separate patient-boundary/G2-11 decision) and **`notification_isolation`** (Section 5.3 lines 147-160, excluded as mixed user/clinic).
2. **`impact_isolation`** is not in that 18-table group; it is treated separately at Stage-2 design line 510 (`f0a7c3b91e4c:70-76, :173`) and is one of the 17 proposed REPLACE candidates (scope-resolution package lines 216, 262).
3. Stage-2 independent verification `CF_O12_STAGE2_INDEPENDENT_DESIGN_VERIFICATION.md:90` maps policy row 25 `notification_isolation` to proposed `trusted_staff_clinic_id()` with "Same.", while `CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md:511` states that `notification_read_isolation` is mixed clinic OR user and should be handled by `trusted_staff_clinic_id()` OR `TRUSTED_USER()`; scope-resolution package lines 156-157, 169-171 explicitly call notification policies "TRULY MIXED (user OR clinic) -> split policy or dedicated predicate; do not collapse to clinic-only" (Stage-2 design line 511-512 notes) and exclude both `notification_isolation` and `notification_read_isolation` from S3-POL-A (lines 104, 112, 272, 279, 338-342). Verification line 98 maps `notification_read_isolation` to "staff clinic OR `TRUSTED_USER()`" with self-read preservation required.
4. The tension is between the verification's clinic-only mapping for `notification_isolation` (line 90) and the H.3 / scope-resolution statement that truly mixed user/clinic policies must not be collapsed to clinic-only behavior (Stage-2 design line 511 and surrounding notes; scope-resolution package lines 149-159).

These are **design-source inconsistencies requiring explicit treatment**; they are not resolved by this correction and do not silently change the proposed 17-policy candidate set (scope-resolution package lines 244-262) or the 16-policy retain/exclude set (lines 264-281). All seven owner decisions remain PENDING.

## 7. AR-05 - Corrected D-S3A-07 blocking status (MINOR)

Original package Section 10 matrix line 369 marks D-S3A-07 "YES" under "Must be resolved before implementation review?" That is corrected to:

**NO — acknowledgement only; no independent blocking prerequisite in the authoritative prerequisite matrices.**

Basis: scope-resolution package lines 360-365 label D-S3A-07 "PROPOSAL requiring owner approval (acknowledgement record only)"; mandatory prerequisite package Section 7 lines 126-143, independent consistency audit corrected dependency matrix lines 333-350, and final activity-level matrix lines 140-155 do not list D-S3A-07 as a blocking prerequisite. D-S3A-07's owner decision remains **PENDING**, and the owner is not required to approve this acknowledgement before implementation review solely because it has not been recorded.

The actual mandatory prerequisites continue to be listed separately and remain applicable, including D3 boundary, F-09 acceptance, Stage-2 design approval/O12-S2-V-01..11 conditions, CL-12 selected-policy/helper dependency verification, CL-26 strict reverse-downgrade evidence, CL-27 post-change catalog evidence, N-02 environment-boundary evidence, D4 technical scope confirmation (see AR-06), and separate implementation authorization.

## 8. AR-06 - Clarified D4 technical scope confirmation (MINOR)

The following distinction is explicit for D-S3A-07 (original Section 9 lines 327, 354-355) and governance (original Section 11 line 393), supplementing the correct D-S3A-01 evidence line 82:

- **D4 owner approval remains PENDING / NOT GRANTED** (consolidated register line 271; scope-resolution package line 400; final correction lines 64, 144, 159, 172, 175, 193). D4 decides `is_active_clinic_admin(uuid)` disposition, suspended-clinic membership/admin semantics, and `guard_user_security_columns()` invoker status.
- **A separate, source-backed D4 technical scope confirmation is CONDITIONAL and mandatory before S3-POL-A implementation review** (final correction lines 65-69, 144, 159, 170, 175; audit F-11 lines 303-311; scope-resolution package line 400). It must establish that the selected S3-POL-A scope does **not** modify:
  - membership policies (`membership_select`, `membership_insert`, `membership_update`, `membership_delete`);
  - membership helpers; or
  - `is_active_clinic_admin` callers (and suspended-clinic membership rules / `guard_user_security_columns()` status per final correction lines 71-76, 127).
- **If that condition is not met**, the relevant D4 owner decision and additional scope review are required, and S3-POL-A remains NO-GO (final correction lines 68-69, 144, 159).
- **D4 technical scope confirmation is not owner approval** and does not close D4.

## 9. AR-07 - Tightened helper-context qualification and citation (MINOR)

1. **Terminology correction citation:** the exact replacement wording is at `docs/security/CF_O12_S3_POL_A_POSTGRES_BACKEND_IDENTITY_TERMINOLOGY_CORRECTION_2026-12-26.md:142`, with label at lines 144-148 and original wording defect at lines 16-26. Original package Section 10.1 item 1 line 373 cites "lines 17-28,143-154"; the exact-phrase citation is line 142.
2. **Accepted `user`-kind contexts qualification:** in describing `app.trusted_staff_clinic_id()` (`backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py:291-315`), "`user`-kind contexts are accepted" must be read together with the helper's non-null identifier conditions: `rc.kind IN ('user', 'clinic')` (line 304), **`rc.user_id IS NOT NULL`** (line 305), **`rc.clinic_id IS NOT NULL`** (line 306), plus `rc.backend_pid = pg_catalog.pg_backend_pid()` and `rc.backend_start = pg_catalog.pg_postmaster_start_time()` (lines 302-303) and `rc.expires_at > pg_catalog.now()` (line 307). A `user`-kind row with a NULL `user_id` or `clinic_id` does not satisfy the helper; public-kind contexts are excluded.
3. **Required exact phrase:** **backend PID plus PostgreSQL postmaster-start identity binding**. `pg_postmaster_start_time()` is the PostgreSQL server/postmaster start time, **not** an individual backend process-start timestamp (terminology correction report lines 42-52, 64, 70, 142). The comparison distinguishes contexts across PostgreSQL server restarts but **does not establish that PID reuse within the same PostgreSQL server lifetime is impossible** (lines 38-40, 50-52, 88-93, 97, 142). The ledger expiry check `rc.expires_at > pg_catalog.now()` remains an independent freshness control (lines 99-113).
4. No membership/active-clinic recheck is added by `app.trusted_staff_clinic_id()`; semantic equivalence remains NOT PROVEN and deployed ownership/grants/effective privileges remain NOT VERIFIED (scope-resolution package lines 231, 237-238, 371).

## 10. Corrected contradiction classification (all seven original Section 10.1 items)

| Original item / line | Classification | Controlling evidence and correction |
|---|---|---|
| 1. Terminology shorthand (line 373) | Already resolved by later authoritative correction | Terminology correction report lines 16-26, 66-79, 142-148; AR-09/AR-07 qualification in Section 9 |
| 2. CL-12 owner disposition applicability (line 374) | Difference in applicability/scope, already resolved by later authoritative correction | Final correction lines 110-130, 146-147, 161-162, 176; corrected citation mandatory package line 139 only; AR-02 Section 4 |
| 3. N-02 applicability (line 375) | Difference in applicability/scope, already resolved by later authoritative correction | Final correction lines 29-52, 142-143, 164, 174; audit F-04 lines 233-240; AR-02 Section 4 |
| 4. Stage-2 H.3 "18 simple clinic tables" (line 376) | Difference in applicability/scope between design-source documents; expanded discrepancy (not silently resolved) | Stage-2 design lines 503-511; verification lines 90, 98; scope-resolution lines 133-159, 244-281; AR-04 Section 6 |
| 5. D-S3A-05 Option B vs Stage-2 H.3 target (line 377) | Difference between two unapproved proposals; no contradiction requiring reconciliation | Scope-resolution lines 344-350; Stage-2 design line 503; AR-08 Section 11 |
| 6. D3 boundary / OWN-04 absence (line 378) | Genuine unresolved missing definition | Register lines 28, 270, 575, 619; audit line 158; final correction line 52; AR-08 Section 11 |
| 7. G2-01/02/03 wording and numeric precision (line 379) | Genuine unresolved owner acceptance | Register line 367; audit lines 95-113, 460-461; mandatory package lines 41, 75-83; AR-08 Section 11 |

Separate genuine historical conflict (not in the original seven-item list): Rev3.4 lines 114, 210 versus Rev3.6/Rev3.7 lines 98, 118, 128, 133, 143, 162 on CL-02/CL-12 gate blocking, classified UNRESOLVED in audit F-08 lines 273-281; recorded in Section 4.6 and not claimed resolved.

## 11. AR-08 and AR-09 preservation confirmation

- **AR-08 preserved:** genuine differences between unapproved proposals (Section 10.1 item 5) are kept distinct from genuinely unresolved missing definitions/owner acceptances (items 6 and 7). No owner decision, approval, or acceptance is inferred from recommendations, prior approvals, or this correction.
- **AR-09 preserved:** the verified technical and governance accuracy of the seven decision entries D-S3A-01 through D-S3A-07 in the original package is preserved. Their options are not changed, and all seven owner decisions remain **PENDING** with no pre-filled rationale or approval date.

## 12. Governance and approval boundary

Preserved statuses (2026-12-25 owner decision addendum and consolidated register addendum lines 595-624; standalone owner record lines 10-94):

- **OWN-01: APPROVED - BOUNDED SCOPE** (local disposable PostgreSQL rehearsal for approved O12 trusted-context cutover only; no production DB, no FORCE RLS unless separately authorized, no unrelated refactor, no unauthorized schema/role/grant/policy changes, no gate closure).
- **OWN-02: APPROVED - high-level** G2 expected evidence set and acceptance criteria; numeric expected-set precision and corrected G2-01/02/03 wording acceptance remain outstanding where identified.
- **OWN-03: APPROVED - DISPOSABLE ENVIRONMENT ONLY**, subject to mandatory prerequisites; G2 closure requires separate evidence review under OWN-11.
- **OWN-11: APPROVED** - security gate closure rules (approved implementation complete + required tests executed + acceptance criteria passed + evidence recorded/reviewed + no unresolved blocking finding).

These approvals do **not** grant blanket implementation authorization and do **not** close any gate. `Implementation must not begin until remaining mandatory O12 prerequisites are reconciled against the authoritative decision register` (owner addendum line 94; register line 619).

All applicable unresolved prerequisites and distinctions remain in force: O12 semantic, actor and public-path decisions (D4, V-06/F15/A-01, N-04/R-05, T-series, V-11 technical closure, A-01 enforcement form); D4 owner approval versus D4 technical scope confirmation (Section 8); CL-01 broad gate impact versus activity-level CONDITIONAL; CL-02 owner disposition; CL-12 broad owner disposition versus selected-policy/helper dependency verification; N-02 environment-boundary evidence and unresolved OWN-04/N-02 exception question; F-09 rollback-risk acceptance; CL-26 strict reverse-downgrade evidence and CL-27 post-change catalog evidence; G2-01/02/03 wording and numeric precision acceptance; G2-11 and G2-20 (O10 engineering recommendation only, NOT ACCEPTED); D3 final O12 resolution boundary; Stage-2 design approval and O12-S2-V-01..11 conditions; grant matrix where applicable; and separate implementation authorization.

O12 remains UNRESOLVED; G1 OPEN; G2 OPEN; WP1/D7 unproven/not authorized for production; production readiness NOT ESTABLISHED. S3-POL-A policy scope RESOLVED AS A PROPOSAL only. Owner approval: NOT GRANTED. Implementation authorization: NOT GRANTED. Database/catalog verification: NOT PERFORMED. Rehearsal: NOT PERFORMED. This correction does not authorize S3-POL-A implementation, S2-REH, G2 execution, or production activity.

## 13. Completion and verification report

1. **Exact new file path and line count:** `docs/security/CF_O12_S3_POL_A_OWNER_DECISION_REVIEW_PACKAGE_CORRECTION_2026-12-27.md`; 242 lines (verified after final edit).
2. **Branch and HEAD before/after (both verified):** `feature/clinicflow-security-architecture-preservation-1` / `541d8a7b239d28306f770fb52113f7b5b5425ec9` (unchanged).
3. **Git status before/after (both verified):** identical except for the single new untracked correction file; all pre-existing modified and untracked work preserved (pre-existing ` M frontend/tsconfig.app.tsbuildinfo` and pre-existing untracked files/directories, including the original owner decision package and all prior S3-POL-A reports).
4. **AR-01 through AR-07 correction mapping:**
   - AR-01: Section 3.1 (defect), Section 3.2 (corrected decision model), Section 3.3 (corrected ordering and conditional-reopening matrix), Section 3.4 (conditional-reopening explanation).
   - AR-02: Section 4.1 (controlling source), Section 4.2 (CL-12), Section 4.3 (N-02), Section 4.4 (reclassification of items 2-3), Section 4.5 (line 139 vs 142 citation), Section 4.6 (separate Rev3.4 vs Rev3.6/Rev3.7 conflict), Section 10 table rows 2-3.
   - AR-03: Section 5.1 (verified scope-resolution ranges), Section 5.2 (extended audit citation incl. F-08 lines 273-281), Section 5.3 and Section 2 (verified ranges).
   - AR-04: Section 6 items 1-4 (notification_isolation, patient_isolation, impact_isolation, verification line 90, H.3 mixed-policy tension, no silent candidate-set change).
   - AR-05: Section 7 (exact classification `NO - acknowledgement only; no independent blocking prerequisite in the authoritative prerequisite matrices`), Section 3.3 matrix row D-S3A-07.
   - AR-06: Section 8 (D4 owner approval vs conditional mandatory technical scope confirmation), Section 12 (governance).
   - AR-07: Section 9 (exact phrase at line 142, `rc.user_id IS NOT NULL`, `rc.clinic_id IS NOT NULL`, no per-backend process-start timestamp, no PID-reuse impossibility claim).
5. **AR-08 and AR-09 preservation confirmation:** YES (Section 11).
6. **Source files and exact line ranges inspected:** listed in Section 2 above; all checked before recording.
7. **All seven owner decisions remain PENDING:** YES (D-S3A-01 through D-S3A-07; no approval, approval date, or owner rationale pre-filled).
8. **No source document or original package modified:** YES (append-only supplement only).
9. **No code, DB, migration, policy, grant, role, test, rehearsal or deployment operation performed:** YES.
10. **No Git write operation performed:** YES (no staging, commit, push, stash, reset, clean, or branch switch).

## 14. Readiness recommendation

**ACCEPTABLE FOR OWNER REVIEW**

Basis: this correction addresses AR-01 through AR-07 within its documented append-only scope, preserves AR-08 and AR-09, relies only on verified source line ranges, retains all seven owner decisions as PENDING, and preserves every authorization and gate boundary. This readiness recommendation is a statement about the correction's documented scope and verification only; it is **not owner approval**, **not implementation authorization**, and **not gate closure**.
