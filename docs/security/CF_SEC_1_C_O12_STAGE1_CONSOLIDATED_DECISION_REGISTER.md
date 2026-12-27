# ClinicFlow O12 — Stage-1 Consolidated Design and Owner Decision Register

**Document:** `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`  
**Date:** 2026-11-26  
**Status:** AUTHORITATIVE DESIGN CONSOLIDATION — STATE 1 ONLY  
**O12 status:** UNRESOLVED  
**G2 status:** OPEN  
**Implementation status:** NOT AUTHORIZED  
**Operation performed:** Documentation-only consolidation of owner-confirmed decisions into the authoritative register. No implementation, database access, migration, schema, role, grant, RLS policy, SECURITY DEFINER function, application, test execution, commit, push or deployment action was performed.

> **Gate statement.** This register completes **state 1: design documentation consolidated**. It does **not** reach **state 2: architecture and owner decisions resolved**, and it does **not** reach **state 3: explicit implementation authorization granted**. State 1 does not imply state 2 or state 3. O12 implementation remains unauthorized.

---

## 1. Executive status summary

| Topic | Consolidated status | Source trace |
|---|---|---|
| Latest overall design validation | `VA01V:5-9` verdict **READY FOR CONSOLIDATION**, with the explicit caveat that it does **not** mean A-01 is closed, scenario 72c is executable, any scenario was run, or implementation is authorized. | `VA01V:5-9`, `VA01V:239`, `VA01V:280`, `VA01V:290`, `VA01V:292` |
| Original Stage-1 design | Rejected as not ready: **NOT READY — CRITICAL CORRECTIONS REQUIRED**. Original counts were 3 Critical, 2 High, 7 Medium, 2 Low; F-11 severity was later authoritatively corrected to High, giving 3 Critical, 3 High, 6 Medium, 2 Low. | `IR:8-19`, `REREV:151-153` |
| F-01–F-14 | All have design corrections in the review chain. Several remain dependent on D3, D4, N-02, T-series, V-series, F-09/F-11 risk acceptance, or separate implementation authorization. F-10 was resolved in the F-review chain, but platform actor provenance was later refined and remains constrained by V-06/A-01. | `FINREV:23-54`, `PCFR:41-54`, `V510V:92-165`, `VA01V:43`, `VA01V:53`, `VA01V:235` |
| IR-01–IR-13 | Preserved from the owner-decision record and independent verification. None is closed by G2 evidence or by this consolidation. IR-08 remains `Partially` with design incomplete; IR-13 remains not closed because the evidence phase is blocked. | `BREC:85-97`, `BVER:34-53` |
| R-01–R-05 and N-01–N-04 | Design corrections progressed through re-review, addenda, final review and post-correction review. R-03/N-02 remain unresolved deployment infrastructure. R-05/N-04 remain design-resolved with owner A/B selection pending. | `RADD:14-183`, `FADD:14-203`, `FINREV:42-81`, `PCFR:56-78` |
| T-01–T-03 and B-01–B-03 | T-01, T-02 and T-03 are design-corrected with authorization or owner decisions pending. B-01 logical-expiry-only and B-03 transaction atomicity are validated in design. B-02 required V-01 reserved-key correction; snapshot adoption remains an owner decision. | `T13:14-16`, `BCOR:14-16`, `BVAL:5`, `BVAL:11`, `BVAL:31`, `BVAL:49`, `VA01V:38` |
| V-01–V-10 | V-01, V-03, V-05, V-07, V-08 and V-09 are verified corrected in design, with caveats where noted. V-02, V-06 and V-10 remain partially corrected. V-04 remains unselected pending owner choice. The V-05–V-10 validation verdict was **NEEDS CORRECTIONS**. | `V01V:11-13`, `V24V:15-17`, `V510V:5-7`, `V510V:40-46`, `V510V:253-254` |
| V-11–V-13 and A-01 | V-11 owner policy is confirmed: strict operation-level freshness, PostgreSQL 16 XID binding as an additional transaction-bound layer only, legacy compatibility-helper removal/strict isolation, and the four V11-R1 selections. V-11 technical closure remains open. V-12 is a verified but deferred source-docstring defect; the stale `get_platform_admin` docstring correction is a dependent implementation item under F15-1 and is not separately authorized. V-13 scenario corrections are validated as design artifacts only. A-01 four-identity policy is approved; enforcement form, mismatch mapping and rejection audit remain pending. | `V1113V:5-7`, `VA01V:5-9`, `OWD`, `VA01V:48-53`, `VA01V:95`, `VA01V:133`, `VA01V:290` |
| Architecture prerequisites | V-11 current-operation freshness enforcement and technical validation, A-01 identity-binding enforcement, V-06/F15 trusted-actor cutover, and scenario 72c harness execution remain open. Owner policy and harness design confirmations do not close these prerequisites or authorize implementation. | `V1113C:143-160`, `V1113V:82-86`, `VA01C:66-137`, `VA01C:225-282`, `VA01V:48-53`, `VA01V:95`, `VA01V:133`, `OWD` |
| Owner decisions | Confirmed owner decisions: `V11-G1` strict freshness, `V11-T1` conditional XID-as-additional-layer policy, `V11-C1` compatibility-helper removal/strict isolation, `V11-R1` four policy selections, `A01-1` four-identity provenance policy, `F15-1` trusted-context actor policy with migration unauthorized, and `72C-1` harness design approval with execution blocked. D3 final O12 authorization, D4 suspended-clinic semantics, V-04 Option A/B, B-02 snapshot decisions, T-02/T-03, N-02/N-04, F-09/F-11, ANCHOR-1/3–7, O10, G2 scope, A-01 enforcement form/mismatch mapping/rejection audit, and V-11 technical closure remain open. ANCHOR-2 is approved but narrow and is not implementation authorization. | `BREC:48-60`, `BREC:103`, `FINREV:152-166`, `V510V:333-341`, `VA01V:262-280`, `OWD` |
| D1, D2, D5, D7 and OD-5 | D1, D2, D5 and D7 are approved/executed for documentation or evidence only. OD-5 is approved for local disposable DB evidence collection only; later G2 evidence supersedes older owner-record wording that OD-5 was blocked. None authorizes O12 implementation. | `RES:173-179`, `S0:4`, `G2R:4`, `G2R:9`, `G2IDX:3`, `PER:259-261`, `PER:273` |
| Corrected baseline facts | Current head `b5c100000001`; historical checkpoint `d2e4f7a1b903`; 29 public relations listed, 28 RLS-enabled, 0 forced, 33 policies; no `alembic_version` anomaly and no `alembic_version` change required. | `RES:130`, `RES:140-146`, `G2R:9`, `G2R:56`, `PER:8`, `PER:93-97`, `PER:248`, `PER:259-261` |
| Audit inventory | Rejected earlier “27 call sites”. Authoritative inventory is 22 direct `write_audit` calls plus 3 `_write_audit` wrapper invocations = 25 application audit operations; 2 function definitions (`write_audit`, `_write_audit`) were miscounted; 0 direct `AuditLog(...)` outside the central writer; 2 test-only SQL INSERT helpers remain separately scoped; 5 database functions insert into `audit_logs`. | `V24V:56-64`, `V510C:171-187`, `V510V:191-205`, `V1113C:307-317`, `VA01V:45`, `VA01V:237` |
| Evidence status | Stage-0 S-00–S-16 and G2 E-00–E-12 are read-only catalog/function baselines. No O12 implementation scenario has been executed. No scenario may be claimed green. Scenario 72c harness design is approved; execution remains blocked pending separate authorization. | `S0:46-66`, `G2R:6`, `G2R:29-47`, `VA01V:290`, `OWD` |
| G2 status | **OPEN**. Cumulative dispositions: 0 PASS, 3 FAIL, 3 PARTIAL, 1 BLOCKED, 13 NOT RUN. | `G2R:100`, `G2R:75-98` |
| Authorization | No owner signature or explicit O12 implementation authorization exists in the sources. Phase 1 implementation remains NOT AUTHORIZED. | `BREC:103`, `BREC:105`, `BVER:70-77`, `VA01V:7`, `VA01V:292` |

### 1.1 Status vocabulary

| Term | Meaning in this register |
|---|---|
| `VALIDATED IN DESIGN` | An independent document review found the design artifact adequate. It does **not** mean implemented, executable, runtime-tested or production-ready. |
| `PARTIALLY CORRECTED` | Some corrections were accepted, but a named precision, architecture or owner-decision gap remains. |
| `OPEN` | The invariant, decision or implementation dependency remains unresolved. |
| `BLOCKED` | The scenario, role or gate cannot be executed or approved under current head without a prior architecture/harness/owner decision. |
| `STATIC ONLY` | Derived from source documents, source inspection, catalog evidence or read-only baseline evidence. No implementation scenario was executed. |
| `RUNTIME VERIFIED` | Reserved for executed evidence. Only the read-only Stage-0/G2 catalog probes were executed; no O12 cutover, HTTP, service harness or application security scenario is runtime-verified. |
| `OWNER PENDING` | Requires explicit owner decision, risk acceptance or authorization. Engineering recommendations are not approvals. |

### 1.2 Reference aliases

| Alias | Source document |
|---|---|
| `G2RUN` | `docs/security/CF_SEC_1_C_G2_EVIDENCE_RUNBOOK.md` |
| `G2R` | `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md` |
| `G2IDX` | `var/evidence/g2-baseline-2026-11-25/INDEX.md` |
| `PER` | `docs/security/CF_SEC_1_C_POST_EVIDENCE_RECONCILIATION.md` |
| `RES` | `docs/security/CF_SEC_1_C_O12_AND_METADATA_RESOLUTION.md` |
| `S0` | `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` |
| `S0F` | `var/evidence/o12-stage0-2026-11-25/` files S-00–S-16 |
| `PLAN` | `docs/security/CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md` |
| `IR` | `docs/security/CF_SEC_1_C_O12_STAGE1_INDEPENDENT_REVIEW.md` |
| `COR` | `docs/security/CF_SEC_1_C_O12_STAGE1_CORRECTIONS.md` |
| `REREV` | `docs/security/CF_SEC_1_C_O12_STAGE1_INDEPENDENT_REREVIEW.md` |
| `RADD` | `docs/security/CF_SEC_1_C_O12_STAGE1_REREVIEW_ADDENDUM.md` |
| `FRR` | `docs/security/CF_SEC_1_C_O12_STAGE1_FOCUSED_REREVIEW.md` |
| `FADD` | `docs/security/CF_SEC_1_C_O12_STAGE1_FINAL_ADDENDUM.md` |
| `FINREV` | `docs/security/CF_SEC_1_C_O12_STAGE1_FINAL_INDEPENDENT_REVIEW.md` |
| `PCFR` | `docs/security/CF_SEC_1_C_O12_STAGE1_POST_CORRECTIONS_FINAL_REVIEW.md` |
| `T13` | `docs/security/CF_SEC_1_C_O12_STAGE1_T01_T03_CORRECTIONS.md` |
| `BCOR` | `docs/security/CF_SEC_1_C_O12_STAGE1_B01_B03_CORRECTIONS.md` |
| `BVAL` | `docs/security/CF_SEC_1_C_O12_STAGE1_B01_B03_FINAL_VALIDATION.md` |
| `V01C` / `V01V` | `docs/security/CF_SEC_1_C_O12_STAGE1_V01_CORRECTION.md` / `..._V01_FINAL_VALIDATION.md` |
| `V24C` / `V24V` | `docs/security/CF_SEC_1_C_O12_STAGE1_V02_V04_CORRECTIONS.md` / `..._V02_V04_FINAL_VALIDATION.md` |
| `V510C` / `V510V` | `docs/security/CF_SEC_1_C_O12_STAGE1_V05_V10_CORRECTIONS.md` / `..._V05_V10_FINAL_VALIDATION.md` |
| `V1113C` / `V1113V` | `docs/security/CF_SEC_1_C_O12_STAGE1_V11_V13_CORRECTIONS.md` / `..._V11_V13_FINAL_VALIDATION.md` |
| `VA01C` / `VA01V` | `docs/security/CF_SEC_1_C_O12_STAGE1_V13_A01_CORRECTIONS.md` / `..._V13_A01_FINAL_VALIDATION.md` |
| `BREC` | `docs/security/CF_SEC_1_B_OWNER_DECISION_RECORD.md` |
| `BVER` | `docs/security/CF_SEC_1_B_INDEPENDENT_VERIFICATION.md` |
| `U09U` | `docs/security/CLINICFLOW_PHASE0_9U_OWNER_DECISION_REGISTER_AND_AUTHORIZATION_PREPARATION.md` |
| `O9O` | `docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9O.md` |
| `P9P` | `docs/security/SR02_FULL_INDEPENDENT_TECHNICAL_SECURITY_AUDIT_0_9P.md` |
| `P9PA` | `docs/security/SR02_FULL_INDEPENDENT_TECHNICAL_SECURITY_AUDIT_COMPLETION_0_9P_A.md` |
| `P9J` | `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_0_9J.md` |
| `OWD` | Owner-confirmed decision wording supplied 2026-11-26 for `V11-G1`, `V11-T1`, `V11-C1`, `V11-R1`, `A01-1`, `F15-1` and `72C-1`; no standalone project file was located. |

---

## 2. Consolidated finding register

This master register preserves original severities and historical dispositions. “Latest disposition” is the latest authoritative document that addresses the finding, not a statement that implementation or runtime evidence exists. Every row is static/design evidence unless explicitly identified as an executed read-only catalog baseline.

### 2.1 Original F-01–F-14 findings

| ID | Orig. severity | Description | Latest disposition | Historical / superseded disposition | Source ref | Independently validated? | Static or runtime | Remaining technical work | Owner decision required | Implementation dependency | Current status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F-01 | Critical | User identity getter returned NULL after clinic binding because `begin_clinic_context` replaces `kind='user'` with `kind='clinic'`. | **RESOLVED** in design using `COALESCE(trusted_user_id(), trusted_clinic_user_id())` on user-authorization policies. | Original review required correction; later re-review and post-correction review resolved it. | `IR:35-42`, `COR:68-77`, `FINREV:25`, `PCFR:41` | Yes — `REREV`, `FINREV`, `PCFR`. | Static; real-PG tests mandated, unexecuted. | Prove identical identity before and after clinic binding for clinic listing, memberships, notifications. | D3 O12 resolution; D6/CP-0 separate implementation authorization. | Atomic policy cutover under separate authorization. | Design resolved; implementation pending. |
| F-02 | Critical | Public-context cleanup impossible because public rows have NULL `session_id` and `end_request_contexts` rejects NULL. | **RESOLVED IN DESIGN** with `end_public_contexts` and all-instance lifecycle. Precision later refined by N-03, T-01 and B-01. | R-04 resolved design contract; T-01 fixed tuple matching; B-01 corrected physical-removal wording. | `IR:44-50`, `COR:110-151`, `RADD:123-147`, `T13:33-85`, `BCOR:20-45`, `BVAL:11`, `FINREV:26`, `PCFR:42`, `VA01V:273` | Yes — `REREV`, `FINREV`, `PCFR`, `BVAL`. | Static; cleanup scenarios unexecuted. | Implement function and app lifecycle; test cleanup isolation, no cross-kind deletion, logical expiry only. | Authorize `end_public_contexts` and app changes. | Authorized migration and application changes. | Design resolved; authorization pending. |
| F-03 | Critical | Rolling deployment would fail closed for public booking because “application first” was not an enforced gate. | **RESOLVED IN DESIGN** with all-instances health gate and DB-first rollback. | Original unenforced claim superseded by enforced gate design; R-03/N-02 infrastructure remains absent. | `IR:52-58`, `COR:155-173`, `FINREV:27`, `PCFR:43` | Yes — `REREV`, `FINREV`, `PCFR`. | Static; staging evidence required. | Build manifest/registry/heartbeat/cutover tool; verify gate on every instance. | N-02 authorization and signatories; G2 scope. | N-02 infrastructure before cutover. | Design resolved; infrastructure unresolved. |
| F-04 | High | `begin_public_context` had PUBLIC EXECUTE and could bind arbitrary active clinic IDs. | **RESOLVED IN DESIGN** with runtime-only grant, definer/search_path controls, and slug-derived server-side clinic ID. | Residual compromised-runtime risk preserved; stricter public credential is an owner choice. | `IR:62-68`, `COR:177-185`, `FINREV:28`, `PCFR:44` | Yes — `FINREV`, `PCFR`. | Static; negative DB tests unexecuted. | Revoke PUBLIC; grant runtime only; negative tests for forged UUID/slug. | Accept residual runtime trust or require dedicated public credential. | Authorized grant change and public path changes. | Design resolved; authorization pending. |
| F-05 | High | DB-M1 was mischaracterized as a benign compatibility step. | **RESOLVED** by reclassifying M1/M2/M3 as one atomic authorization transaction. | Original “no ACL change” characterization superseded. | `IR:70-76`, `COR:189-200`, `FINREV:29`, `PCFR:45` | Yes — `REREV`, `FINREV`, `PCFR`. | Static; rehearsal unexecuted. | Rehearse atomic upgrade/downgrade on disposable DB; capture hashes. | D6/CP-0 separate implementation authorization; D3 only resolves O12. | Separate implementation authorization. | Design resolved; implementation pending. |
| F-06 | Medium | Membership admin semantics changed by using the b5 clinic-bound helper. | **PARTIALLY RESOLVED**; D4 suspended-clinic semantics remain open. | Correction offered preserve-semantics and accept-restriction options; neither owner-selected. | `IR:80-85`, `COR:206-210`, `FINREV:30`, `PCFR:46`, `VA01V:277` | Yes — `FINREV`, `PCFR`. | Static; suspended-clinic test unexecuted. | Decide helper ownership/caller migration and suspended-clinic membership behavior; test decision result. | D4 explicit owner decision. | D4 before policy/helper cutover. | Open owner decision. |
| F-07 | Medium | Idempotency scope expression needed exact specification. | **RESOLVED** with explicit user/clinic/global expression and non-NULL guards. | Original imprecise expression superseded. | `IR:87-91`, `COR:212-222`, `FINREV:31`, `PCFR:47` | Yes — `FINREV`, `PCFR`. | Static; tests unexecuted. | Test user, clinic, global and cross-tenant replay. | None unique. | Atomic policy cutover. | Design resolved; implementation pending. |
| F-08 | Low | `notification_isolation` WITH CHECK NULL gap was suspected fail-open. | **RESOLVED**; `NULL OR NULL` is not true in PostgreSQL, and guards are documented as hardening. | Original concern closed by explanation and added guards. | `IR:93-97`, `COR:224-225`, `FINREV:32`, `PCFR:48` | Yes — `FINREV`, `PCFR`. | Static; insert-denial test unexecuted. | Test insert with both identities absent fails. | None unique. | Atomic policy cutover. | Design resolved; implementation pending. |
| F-09 | Medium | Partial downgrade could reintroduce GUC-based authorization. | **RESOLVED IN DESIGN** with strict reverse downgrade order and DB-first rollback. | Owner acceptance remains explicitly pending; do not treat design resolution as risk acceptance. | `IR:99-103`, `COR:227-228`, `FINREV:33`, `PCFR:49`, `VA01V:277` | Yes — `FINREV`, `PCFR`. | Static; rehearsal unexecuted. | Rehearse downgrade; catalog hashes must equal S-01/S-03/S-06/S-07. | Explicit rollback risk acceptance. | Separately authorized rehearsal and rollback plan. | Design resolved; risk acceptance pending. |
| F-10 | Medium | Platform audit identity depended on proof-bound platform context. | **RESOLVED** in the F chain by asserting trusted identity before platform status change. Later V-06/A-01 refine actor provenance and remain open. | Historical resolution preserved; A-01 is a refinement, not a closure of the original finding. | `IR:105-110`, `COR:230-231`, `FINREV:34`, `PCFR:50`, `V510V:92-165`, `VA01V:43`, `VA01V:53`, `VA01V:235` | Yes — `FINREV`, `PCFR`, `V510V`, `VA01V`. | Static; platform scenarios unexecuted. | Complete V-06/F15 actor cutover and A-01 identity binding. | Compatibility-session policy and A-01 enforcement form. | V-11/F15/A-01 architecture decisions. | Historical design resolution; dependent architecture open. |
| F-11 | High | Worker tenant context was not established; design deferred without resolution. Authoritative severity corrected from summary error to High. | **RESOLVED IN DESIGN** by keeping tenant worker disabled and fail-closed; owner boundary decision/risk acceptance pending. | Original summary miscounted severity as Medium; re-review corrected to High. | `IR:112-117`, `REREV:151-153`, `COR:233-234`, `FINREV:35`, `PCFR:51`, `VA01V:277` | Yes — `REREV`, `FINREV`, `PCFR`. | Static; worker denial test unexecuted. | Evidence `WorkerContextUnavailable`; no GUC workaround; decide future trusted worker context. | Worker boundary decision and risk acceptance. | Separate worker design if enabling. | Open owner decision. |
| F-12 | Medium | Tests did not explicitly require real PostgreSQL RLS. | **RESOLVED** as design mandate for real role-separated PostgreSQL, no mocks or SQLite substitution. | Design mandate accepted; no tests executed by consolidation. | `IR:119-123`, `COR:236-237`, `FINREV:36`, `PCFR:52` | Yes — `FINREV`, `PCFR`. | Static; execution pending. | Produce CI artifacts with role-separated DSNs and no skip/xfail. | G2 evidence scope. | Separate test authorization. | Design resolved; runtime evidence pending. |
| F-13 | Medium | Missing nonce-isolation and other-backend public tests. | **RESOLVED** as design test requirements. | Test design accepted; execution pending; later T-01 refined tuple matching. | `IR:125-129`, `COR:239-240`, `FINREV:37`, `PCFR:53`, `T13:97-103` | Yes — `FINREV`, `PCFR`. | Static; tests unexecuted. | Execute same-backend, different-nonce, backend-start and PID-reuse tests. | None unique. | Separate test authorization. | Design resolved; runtime evidence pending. |
| F-14 | Low | Public-context write scope needed a table matrix. | **RESOLVED IN DESIGN** with allowlist/denylist matrix; R-05/N-04 A/B choice remains pending. | Application allowlist plus negative DB tests accepted as design; DB enforcement remains owner choice. | `IR:131-135`, `COR:242-255`, `FINREV:38`, `PCFR:54`, `VA01V:274` | Yes — `FINREV`, `PCFR`. | Static; tests unexecuted. | Choose A/B; implement relevant controls; negative tests for denied tables. | N-04/R-05 public-write alternative. | Policy migration if A; application controls if B. | Open owner choice. |

### 2.2 Owner-record findings IR-01–IR-13

| ID | Orig. severity | Description | Latest disposition | Historical / superseded disposition | Source ref | Independently validated? | Static or runtime | Remaining technical work | Owner decision required | Implementation dependency | Current status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| IR-01 | Critical | F9 signature/privilege divergence blocks implementation. | **NOT IMPLEMENTED**; blocks implementation. | Owner mapping lists O3 as source and O2/OD-5 as inferred only; inferred mapping is not approval. | `BREC:85`, `BVER:34-36`, `P9P:60` | Yes — `BVER`. | Static/source audit. | Implement and independently verify signature/privilege correction. | O3; inferred O2/OD-5 not decisions. | Phase 1 authorization. | Open blocker. |
| IR-02 | Critical | AF-14 raw token in outbox body/dedupe. | **NOT IMPLEMENTED**; blocks implementation. | OD-4/ANCHOR-6 mapping is inferred. | `BREC:86`, `P9P:61`, `P9PA:58` | Yes — `BVER`. | Static/source audit. | Remove raw token exposure; execute evidence. | OD-4; ANCHOR-6 inferred. | Phase 1 authorization. | Open blocker. |
| IR-03 | Critical | Evidence chain incomplete/blocked. | **BLOCKED**; not closed. | ANCHOR-2 approved, ANCHOR-1 wording outstanding, ANCHOR-6 blocked by OD-5 at owner-record time. | `BREC:87`, `P9P:62` | Yes — `BVER`. | Static/source audit. | Complete anchor path and evidence chain; accept evidence. | ANCHOR-1–7 and evidence scope. | Evidence acceptance. | Blocked. |
| IR-04 | High | F7 signature divergence. | **NOT IMPLEMENTED**; blocks implementation. | O3 source mapping. | `BREC:88`, `P9P:63`, `P9PA:48` | Yes — `BVER`. | Static/source audit. | Implement/verify corrected signature. | O3. | Phase 1 authorization. | Open blocker. |
| IR-05 | High | O2 design corrected but source unchanged. | **NOT IMPLEMENTED**; source unchanged. | O2 source mapping. | `BREC:89`, `P9P:64`, `P9PA:47`, `P9PA:49` | Yes — `BVER`. | Static/source audit. | Apply source change and verify. | O2 conditions. | Phase 1 authorization. | Open blocker. |
| IR-06 | High | Reset path runtime session write. | **NOT IMPLEMENTED**; blocks implementation. | U3/O2 source mapping. | `BREC:90`, `P9P:65` | Yes — `BVER`. | Static/source audit. | Correct reset session handling and test. | U3/O2. | Phase 1 authorization. | Open blocker. |
| IR-07 | High | AF-18 runtime user insert. | **NOT IMPLEMENTED**; blocks implementation. | AF-18 source; Stage 5 inferred. | `BREC:91`, `P9P:66`, `P9PA:60` | Yes — `BVER`. | Static/source audit. | Remove runtime INSERT surface and test. | AF-18; Stage 5 inferred. | Phase 1 authorization. | Open blocker. |
| IR-08 | High | F22 write algebra/definer grant plan incomplete. | **DESIGN INCOMPLETE; FINDING NOT CLOSED**. Source blocker status `Partially` preserved. | Earlier downgrade attempt corrected by independent verification. | `BREC:92`, `BVER:42-48`, `P9P:67`, `P9PA:52` | Yes — `BVER`. | Static/source audit. | Complete write algebra and definer grant plan; verify. | D-04/D-05 source; Stage 5 inferred. | Phase 1 authorization. | Open blocker. |
| IR-09 | Medium | Readiness probe covers runtime only; public/auth/platform engines not probed (D-11). | **NOT IMPLEMENTED**; blocks implementation: No. | D-11 source mapping. | `BREC:93`, `P9J:498` | Yes — `BVER`. | Static/source audit. | Probe all engines and verify multi-engine readiness tests. | D-11 (source). | No implementation blocker; separate authorization if work is performed. | Open; Blocks implementation: No. |
| IR-10 | Medium | `hide_parameters`/log redaction mitigation design-open (D-12). | **NOT IMPLEMENTED**; blocks implementation: No. | D-12 source; O7 inferred. | `BREC:94`, `P9J:499` | Yes — `BVER`. | Static/source audit. | Implement engine filter and log redaction tests. | D-12 (source); O7 (inferred). | No implementation blocker; separate authorization if work is performed. | Open; Blocks implementation: No. |
| IR-11 | Medium | O8/D-13 maintenance-window cutover and mixed-version token acceptance design-open. | **NOT IMPLEMENTED**; blocks implementation: No. | O8/D-13 source mapping. | `BREC:95`, `P9J:500` | Yes — `BVER`. | Static/source audit. | Add cutover plan; run rollback/mixed-version tests. | O8/D-13 (source). | No implementation blocker; separate authorization if work is performed. | Open; Blocks implementation: No. |
| IR-12 | Low | N7a–N7o/NT coverage not started; D-15 source, OD-5 inferred for evidence. | **NOT STARTED**; blocks implementation: No. | OD-5 mapping inferred; no implementation authorization inferred. | `BREC:96`, `P9J:501`, `P9P:59`, `P9PA:64` | Yes — `BVER`. | Static/source audit. | Execute N7a–N7o and NT coverage under evidence authorization. | D-15 (source); OD-5 (inferred for evidence). | Evidence-only authorization; not an implementation blocker. | Open; Blocks implementation: No. |
| IR-13 | Informational | Evidence-chain recording deficiency; blocks evidence phase. | **FINDING NOT CLOSED**. Decision recording advanced, but evidence phase remains blocked. | Earlier downgrade attempt corrected by independent verification. | `BREC:97`, `BVER:42-49` | Yes — `BVER`. | Static/source audit. | Complete evidence chain and acceptance. | ANCHOR-1–7, O10, O12, OD items. | Evidence acceptance. | Open blocker for evidence phase. |

### 2.3 R-01–R-05 and N-01–N-04

| ID | Orig. severity | Description | Latest disposition | Historical / superseded disposition | Source ref | Independently validated? | Static or runtime | Remaining technical work | Owner decision required | Implementation dependency | Current status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R-01 | Medium | Four pre-existing trusted policies were not kind-aware; `users_read_self` failed after clinic binding. | **RESOLVED**: only `users_read_self`/`users_update_self` change to `TRUSTED_USER()`; auth-table policies retain `trusted_user_id()`; other-user lookups addressed by N-01 helpers. | Initial re-review suggested changing all four; focused review narrowed scope to avoid privilege expansion; N-01 covered other-user lookups. | `REREV:17`, `RADD:37-44`, `FRR:21`, `FRR:48-62`, `FINREV:46`, `PCFR:59` | Yes — `FRR`, `FINREV`, `PCFR`. | Static; tests unexecuted. | Real-PG proof of self-row visibility and auth-table denial under clinic context. | Approve two users policy changes or accept clinic-context staff-lookup failure. | Atomic M1/M2/M3 cutover. | Design resolved; authorization pending. |
| R-02 | Medium | Blanket 15-minute TTL claim was imprecise. | **RESOLVED**: verified from `a20000000001`; user/public 15 minutes, clinic context at most 5 minutes; boundary tests corrected with one shortened-auth-context test. | All single “15-minute TTL” references superseded. B-01 corrected only physical-deletion wording, not TTL values. | `REREV:18`, `RADD:63-79`, `FRR:22`, `FRR:69-75`, `FINREV:47`, `PCFR:60` | Yes — `FRR`, `FINREV`, `PCFR`. | Static; boundary tests unexecuted. | Add auth-expiry shorter-than-5-minute boundary test. | Design sign-off only. | Real-PG tests after authorization. | Design resolved; tests pending. |
| R-03 | Medium | Readiness gate described but not mechanically enforceable; caller inventory absent. | **CORRECTLY CLASSIFIED AS PREREQUISITE / UNRESOLVED INFRASTRUCTURE**: manifest, registry, heartbeat and cutover tool designed but not implemented. | Correctly classified unresolved in focused review; N-02 added authoritative manifest requirement. | `REREV:19`, `RADD:88-117`, `FRR:23`, `FRR:79-95`, `FINREV:48`, `PCFR:61`, `VA01V:255` | Yes — classification validated. | Static repository check. | Build manifest, registry, heartbeat, `application_name` enforcement and cutover tool. | Authorize infrastructure and approve signatories. | Deployment blocker before DB cutover. | Open deployment blocker. |
| R-04 | Medium | `end_public_contexts` grants, retry behavior and lifecycle needed precision. | **RESOLVED IN DESIGN**: full contract specified; T-01 precision gap remained at final review and was later corrected in design. | Focused review produced N-03; final review resolved with T-01 gap; B-01 later corrected physical-removal claim. | `REREV:20`, `RADD:123-147`, `FRR:24`, `FRR:99-107`, `FINREV:49`, `PCFR:62`, `BVAL:11` | Yes — `FRR`, `FINREV`, `PCFR`, `BVAL`. | Static; tests unexecuted. | Implement function and app lifecycle; test cleanup failure and overflow monitoring. | Authorize `end_public_contexts` and app changes. | Authorized migration and app changes. | Design resolved; authorization pending. |
| R-05 | Low | Public write allowlist was application-enforced only; DB enforcement undecided. | **RESOLVED IN DESIGN — owner A/B selection pending**; union predicate specified, Alternative B retained. | Focused review found Alternative A would deny staff; N-04 union predicate superseded literal Alternative A. | `REREV:21`, `RADD:151-183`, `FRR:25`, `FRR:111-126`, `FINREV:50`, `PCFR:63`, `VA01V:274` | Yes — `FRR`, `FINREV`, `PCFR`. | Static; tests unexecuted. | Choose A/B; implement union/getter or application controls. | N-04/R-05 A/B decision; signed risk acceptance if B. | Policy migration if A; application controls if B. | Open owner choice. |
| N-01 | Medium | Other-user lookups (`catalog.py`, `billing.py` paths) break under `TRUSTED_USER()`. | **PARTIALLY RESOLVED — T-02 and T-03 remain at FINREV**; later design corrections recorded with owner decisions pending. | Emerged from focused re-review as additional affected paths beyond R-01; later T-02/T-03/B-02/V-01 refine it. | `FRR:21`, `FRR:57-62`, `FADD:34-64`, `FINREV:56-66`, `PCFR:68`, `VA01V:273` | Yes — `FINREV`, `PCFR`, `BVAL`, `V01V`. | Static; tests unexecuted. | Implement helpers; decide global-email eligibility and admin-created user path; handle snapshots if adopted. | Approve helpers, global-email eligibility and user-creation semantics. | Authorized definer functions and call-site changes. | Design corrected; owner decisions pending. |
| N-02 | Medium | Authoritative caller manifest, registry, heartbeat and cutover enforcement tool absent. | **VALID FUTURE DESIGN; UNRESOLVED FOR IMPLEMENTATION READINESS**; explicit prerequisite and deployment blocker, not a hidden design assumption. | R-03 gate design superseded by authoritative manifest requirement; latest chain confirms absence. | `FRR:23`, `FRR:94-95`, `FADD:72-94`, `FINREV:69`, `PCFR:69`, `VA01V:255`, `VA01V:274` | Yes — validated as unresolved. | Static repository check. | Create manifest, registry, heartbeat, `application_name` enforcement and fail-closed tool; approve signatories. | Authorize infrastructure and signatories. | Deployment blocker. | Open blocker. |
| N-03 | Low | Cleanup contract omitted `backend_start` and untracked nonce handling after successful establishment. | **RESOLVED IN DESIGN EXCEPT T-01 AT FINREV**; T-01 tuple matching and B-01 wording later corrected in design. | R-04 contract superseded by N-03 precision; T-01 added element-wise tuple match; B-01 corrected expiry wording. | `FRR:24`, `FRR:103-107`, `FADD:98-124`, `FINREV:74`, `PCFR:70`, `T13:33-85`, `BVAL:11` | Yes — `FINREV`, `PCFR`, `BVAL`. | Static; tests unexecuted. | Implement tuple matching and cleanup tracking; monitor failure/overflow without logging nonce values. | Authorize cleanup changes. | Authorized function and app changes. | Design resolved; authorization pending. |
| N-04 | Medium | Literal Alternative A public-write predicate would deny staff access. | **RESOLVED IN DESIGN — owner A/B selection pending** with `STAFF(c) OR PUBLIC(c)` union. | R-05 Alternative A wording superseded by union predicate. | `FRR:25`, `FRR:113-120`, `FADD:128-162`, `FINREV:79`, `PCFR:71`, `VA01V:274` | Yes — `FINREV`, `PCFR`. | Static; tests unexecuted. | Choose A/B; implement union/getter or application-only controls. | A/B decision and signed risk acceptance if B. | Policy migration if A; application controls if B. | Open owner choice. |

### 2.4 T-01–T-03 and B-01–B-03

| ID | Orig. severity | Description | Latest disposition | Historical / superseded disposition | Source ref | Independently validated? | Static or runtime | Remaining technical work | Owner decision required | Implementation dependency | Current status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T-01 | Medium | Cleanup used three independent `ANY()` predicates, allowing cross-product nonce/PID/start matching. | **RESOLVED IN DESIGN** via `unnest(...) WITH ORDINALITY` element-wise matching. | N-03 precision superseded by T-01; B-01 corrected TTL physical-removal wording. | `T13:14`, `T13:33-85`, `PCFR:76`, `PCFR:82-92`, `BVAL:11`, `VA01V:273` | Yes — `PCFR`, `BVAL`. | Static; tests unexecuted. | Implement cleanup function; test mixed tuples, PID reuse with different start, untracked nonce. | Authorize function and app cleanup changes. | Authorized migration and lifecycle code. | Design resolved; authorization pending. |
| T-02 | Medium | `lookup_clinic_user_names` did not explicitly authorize receptionist callers. | **RESOLVED IN DESIGN — owner approval pending**. | N-01 helper design refined by explicit admin/receptionist check. | `T13:15`, `T13:107-143`, `PCFR:77`, `PCFR:96-107`, `VA01V:273` | Yes — `PCFR`. | Static; tests unexecuted. | Test admin success, receptionist success, denial, cross-clinic no-row. | Approve receptionist eligibility and optional invocation audit. | Authorized helper and call-site changes. | Open owner approval. |
| T-03 | Medium | Admin-created user registration path was broken and required broad `users` INSERT. | **RESOLVED IN DESIGN** with definer `create_clinic_user`, clinic-bound admin check and caller-owned transaction. | N-01 and T-03 refined by B-02 historical display, B-03 atomicity and V-01 snapshot integrity. | `T13:16`, `T13:147-183`, `PCFR:78`, `PCFR:111-122`, `BVAL:49`, `V01C:31-56`, `VA01V:273` | Yes — `PCFR`, `BVAL`, `V01V`. | Static; tests unexecuted. | Implement helper; resolve global-email eligibility and `is_verified=true` semantics; B-02/V-01 snapshot rules. | Approve helper and admin-created-user semantics. | Authorized definer function and route changes. | Design resolved; owner decisions pending. |
| B-01 | Medium | Design claimed TTL removes abandoned rows; no physical sweeper exists. | **VALIDATED IN DESIGN**: logical-expiry-only; no automatic physical deletion; no sweeper authorized. | Earlier physical-removal claim superseded; scenario 43 must not assert removal. | `BCOR:14`, `BCOR:20-45`, `PCFR:92`, `BVAL:11-25`, `V1113C:113`, `V1113V:60`, `VA01V:70` | Yes — `BVAL`. | Static migration-wide search; test unexecuted. | Scenario 43 must assert logical denial and may observe physical persistence. | Decide whether a future physical sweeper is ever authorized. | Separate design and authorization for any sweeper. | Validated in design; no sweeper exists. |
| B-02 | Low | Historical actor whose membership was deleted had no display name; proposed `actor_snapshot`. | At B validation **NEEDS CORRECTION** via V-01 reserved-key collision; later V-01 design preserved and NOT REOPENED. Snapshot adoption remains owner decision. | Original B-02 “resolved in design” status superseded by V-01; V-05/V-10 and A-01 further refine display/labels. | `BCOR:15`, `BCOR:49-77`, `BVAL:31`, `BVAL:39-43`, `V01C:31-67`, `V01V:11`, `V510V:257`, `V1113V:35`, `VA01V:38`, `VA01V:267-268` | Yes — `BVAL`, `V01V`. | Static; scenarios 63–69 and 72d/A-01 actor-snapshot assertions unexecuted. | Implement reserved-key stripping, server-derived snapshot if adopted, forged-input test and no-PII field assertions. | Adopt/reject snapshots; fields, retention, display wording and labels. | Authorized trusted audit writer; V-04 enforcement choice. | Owner decision pending; design preserved. |
| B-03 | Low | `create_clinic_user` transaction boundary across helper, doctor profile and audit unspecified. | **VALIDATED IN DESIGN**: helper must not commit; caller owns one transaction; full rollback on failure. | Helper does not exist, so atomicity is a required contract, not verified runtime behavior. | `BCOR:16`, `BCOR:94-104`, `BVAL:49-64`, `PCFR:78` | Yes — `BVAL`. | Static; scenario 62 unexecuted. | Implement scenario 62; enforce no hidden commit or autonomous transaction; sanitized errors. | Approve helper and single-transaction contract. | Authorized helper implementation. | Validated in design; implementation pending. |

### 2.5 V-01–V-13 and A-01

| ID | Orig. severity | Description | Latest disposition | Historical / superseded disposition | Source ref | Independently validated? | Static or runtime | Remaining technical work | Owner decision required | Implementation dependency | Current status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V-01 | Medium | Caller-supplied `audit_logs.meta` could collide with reserved `actor_snapshot`. | **RESERVED-KEY DESIGN PRESERVED; NOT REOPENED** in latest chain; owner adoption still pending. | V-01 validation initially resolved in design with gaps, producing V-02/V-03/V-04. | `BVAL:39-43`, `V01C:31-67`, `V01V:11-13`, `VA01V:38` | Yes — `V01V`, later chain. | Static; no implementation. | Implement `RESERVED_META_KEYS` stripping, authoritative snapshot, scenario 63 forged-input test. | Snapshot adoption, field set, retention, display and labels. | Authorized trusted audit writer. | Design preserved; owner decision pending. |
| V-02 | Medium | Definer audit-path enumeration omitted three functions. | **PARTIALLY CORRECTED**; five-function inventory preserved, details superseded by V-05/V-07/V-09. | Initial “resolved in design” status superseded by validation. | `V01V:45-48`, `V24C:20-46`, `V24V:15`, `V510V:253` | Yes — `V24V`, `V510V`. | Static; scenario 68a–e unexecuted. | Maintain complete inventory; implement metadata/search_path/privilege corrections. | None unique. | Authorized definer changes if selected. | Partially corrected; implementation pending. |
| V-03 | Low | `actor_user_id` was not explicitly excluded as a snapshot source. | **CORRECTED IN DESIGN** and preserved. | Original V-01 gap resolved by V-02/V-04 corrections. | `V01V:50-53`, `V24C:50-72`, `V24V:16`, `V510V:254`, `V1113V:37`, `VA01V:40` | Yes — `V24V`, `V510V`. | Static; scenario 70 unexecuted. | Service-level scenario 70 must prove snapshot follows verified context, not attribution argument. | None unique. | Separate test authorization. | Design corrected; implementation pending. |
| V-04 | Low | Runtime direct INSERT into `audit_logs` bypasses application-only reserved-key enforcement. | **VERIFIED CORRECTED IN DESIGN — OWNER SELECTION PENDING**; no DB-level guarantee today. | Option A/B both unselected; “27 call sites” count corrected to 25 operations. | `V01V:55-58`, `V24C:76-106`, `V24V:17`, `V510C:191-218`, `V510V:44`, `V510V:215-246`, `VA01V:41` | Yes — `V24V`, `V510V`. | Static; scenario 71 unexecuted. | If B: writer signature, EXECUTE matrix, definer-writer decision, privilege removal and rollback rehearsal. If A: explicit risk acceptance and controls. | Select Option A or Option B; risk acceptance if A. | Authorized privilege migration if B. | Open owner choice. |
| V-05 | Medium | Platform definer audit metadata was misdescribed as always empty JSON. | **VERIFIED CORRECTED IN DESIGN**, with design-only caveat for reserved-key merge rules. | Blanket “all five write `{}`” statement superseded: four auth writers write `{}`, platform writes server-built status/reason. | `V24V:97`, `V24V:173-175`, `V510C:38-107`, `V510V:40`, `V510V:72-88` | Yes — `V510V`. | Static; reserved-key filtering unimplemented. | Keep merge rules design-only until implemented; scenario 68b actor assertion valid only post-cutover. | Platform-role display wording if snapshots adopted. | Authorized reserved-key writer and cutover. | Design corrected; implementation pending. |
| V-06 | Medium | Platform audit actor used legacy GUC getter and relied on an insufficient cutover statement. | **PARTIALLY CORRECTED / NOT FULLY RESOLVED**; refined by V-11 and A-01. | Initial “corrected in design” status superseded; F-10 historical resolution not reopened but actor provenance remains open. | `V24V:98`, `V24V:177-179`, `V510C:111-145`, `V510V:41`, `V510V:92-165`, `VA01V:43`, `VA01V:235` | Yes — `V510V`, `V1113V`, `VA01V`. | Static; no live proconfig or scenario claim. | Define current-operation freshness, F15 actor cutover and one authoritative actor identity. | Compatibility-session policy and A-01 enforcement form. | V-11/F15/A-01 architecture decisions. | Open architecture dependency. |
| V-07 | Medium | Two auth writers had stale `app_private` search_path documentation. | **VERIFIED CORRECTED IN DESIGN** for current head: all five audit writers use `pg_catalog, public`. | Earlier `app_private` values superseded by `f0a7c3b91e4b`; no live proconfig was queried. | `V24V:99`, `V24V:181-183`, `V510C:149-163`, `V510V:42`, `V510V:169-183` | Yes — `V510V`. | Static source/migration evidence; live proconfig not claimed. | Preserve migration-order reasoning; optionally capture live proconfig under separate evidence authorization. | None. | Documentation correction only. | Design corrected. |
| V-08 | Low | Audit call-site count was wrong and caller impact incomplete. | **VERIFIED CORRECTED IN DESIGN**: 22 direct calls plus 3 wrapper invocations = 25 application operations. | “27 call sites” rejected; two function definitions were miscounted. | `V24V:132`, `V24V:185-187`, `V510C:167-187`, `V510V:43`, `V510V:191-205`, `VA01V:45` | Yes — `V510V`. | Static. | Include wrapper and two test helpers in Option B impact analysis. | None. | Option B caller-impact analysis only. | Design corrected. |
| V-09 | Low | Option B privilege model and EXECUTE matrix imprecise. | **VERIFIED CORRECTED IN DESIGN — OWNER SELECTION PENDING**. | Definer ownership claim superseded: definer owns no tables; has column-scoped INSERT plus BYPASSRLS. | `V24V:133-137`, `V24V:189-191`, `V510C:191-218`, `V510V:44`, `V510V:215-246` | Yes — `V510V`. | Static catalog evidence, not re-executed. | Writer signature, authoritative context source, EXECUTE matrix, five definer functions, rehearsal. | Option A/B and definer-writer changes. | Authorized privilege migration if B. | Open owner choice. |
| V-10 | Low | Scenarios 70, 71 and 72 lacked reachable paths and RLS preconditions. | **PARTIALLY CORRECTED**; 70/71 adequate, 72 required correction now addressed as design artifacts in V-13/A-01 chain. | Scenario 72 single-case language superseded by 72a–72e; 72c remains blocked. | `V24V:114`, `V24V:193-195`, `V510C:222-268`, `V510V:45`, `V510V:278-310`, `VA01V:47`, `VA01V:232-236` | Yes — `V510V`, `V1113V`, `VA01V`. | Static; no scenario executed. | Phase-label every transcript; execute only under separate authorization. | Phase labeling/G2 scope. | Approved role-separated test environment. | Partial finding; scenario artifacts corrected, no scenario green. |
| V-11 | Medium | GUC-only compatibility sessions do not clear ledger context; stale unexpired row could authorize platform action without fresh proof. | **OWNER POLICY SELECTIONS CONFIRMED; ARCHITECTURE PREREQUISITE REMAINS OPEN.** `V11-G1` preserves strict operation-level freshness: an earlier unexpired context must not authorize or attribute a later protected operation, and the invariant is not narrowed. `V11-T1` approves PG16 XID binding only as an additional layer using `pg_current_xact_id_if_assigned()`, with fail-closed absence handling and ambiguous-row rejection; XID does not replace operation-level freshness. `V11-C1` requires legacy helpers removed from protected authorization paths or strictly isolated, with no caller-controlled GUC authority or fallback. `V11-R1` approves READ COMMITTED, next-operation revocation with already-authorized in-flight operations allowed to complete, `clock_timestamp()` expiry, and old-generation invalidation requiring fresh proof; additional conditions: none. | New finding from V-05/V-10 validation; earlier target contract was design-only. Owner policy approvals do not establish implementation or runtime closure. | `V510V:46`, `V510V:155-157`, `V1113C:42`, `V1113C:143-160`, `V1113V:45`, `V1113V:82-86`, `VA01V:48`, `VA01V:229`, `VA01V:248`, `OWD` | Yes — `V1113V`, `VA01V` for prior design; owner confirmation recorded 2026-11-26. | Static; no runtime scenario. | Engineer and validate the approved freshness assertion; transaction-bound XID defense; fail-closed ambiguity handling; PG16 compatibility; recovery/PITR/clone invalidation; compatibility-path isolation; concurrency, expiry, rotation and pool-reuse behavior. | No further owner selection is pending for the seven confirmed decision labels or the four V11-R1 parameters. Any new policy change requires a new explicit owner decision. | Blocks A-01, F15 cutover and 72c execution until technical evidence closes the prerequisite. | Owner policy confirmed; technical blocker open. |
| V-12 | Low | `get_platform_admin` docstring still described legacy GUC after implementation changed. | **VERIFIED DOCUMENTATION DEFECT; SOURCE FIX DEFERRED**. `F15-1` approves the trusted-context actor policy; the stale `get_platform_admin` docstring correction is a dependent implementation item under F15-1 and is not separately authorized. | Documentation-only defect; source remains unchanged. | `V510V:47`, `V510V:145`, `V1113C:43`, `V1113C:197-205`, `V1113V:46`, `VA01V:49`, `VA01V:219`, `VA01V:231`, `OWD` | Yes — `V1113V`, `VA01V`. | Static; no runtime claim. | Correct `deps.py:326-331` under separate authorization as the dependent F15-1 documentation item. | None unique; implementation authorization required. | Separate source change. | Deferred defect; dependent F15 implementation item not authorized. |
| V-13 | Low | Scenario 72 step 1 was not reachable as written through HTTP route. | Scenario corrections validated as design artifact only; no scenario green. 72c harness design approved; execution blocked pending separate authorization; 72d not executable until A-01/F15 cutover; 72e corrected but not executed. | Original single scenario superseded by 72a–72e; first correction found 72c/72d/72e insufficient; second correction validated. | `V510V:48`, `V510V:300-310`, `V1113C:236-284`, `V1113V:47`, `V1113V:126-139`, `VA01C:66-219`, `VA01V:5-7`, `VA01V:50-52`, `VA01V:61-174`, `VA01V:95`, `VA01V:133`, `VA01V:290`, `OWD` | Yes — `V1113V`, `VA01V`. | Static; none executed. | Implement and validate approved V-11 policy; complete A-01 enforcement form; execute 72c only under separate authorization. | No further owner selection is pending for the confirmed policy/design decisions; implementation and execution require separate authorization. | Separate implementation/test authorization. | Corrected in design; approved design only; blocked/unexecuted scenarios preserved. |
| A-01 | Not rated — architecture prerequisite | Define relation among verified JWT `sub`, proof-bound `trusted_user_id()`, `platform_admins` identity used by `is_platform_admin()`, and post-cutover `audit_logs.actor_user_id`. | **FOUR-IDENTITY POLICY APPROVED; ENFORCEMENT FORM, MISMATCH MAPPING AND REJECTION AUDIT PENDING.** A-01 remains open and is not implemented. | Refines V-06; does not close V-06 or V-11. | `V1113V:48`, `V1113V:168-177`, `VA01C:225-282`, `VA01V:53`, `VA01V:176-224`, `VA01V:235`, `VA01V:270`, `OWD` | Yes — `VA01V` as design artifact; owner policy confirmation recorded 2026-11-26. | Static; no execution. | Implement the approved four-identity policy; prove token subject, trusted ledger identity, platform-admin identity and audit actor provenance; forged-GUC differential; mismatch cases; rejection-audit provenance. | Enforcement form, mismatch mapping and rejection-audit semantics remain pending; no further policy approval is pending under `A01-1`. | V-11, V-06/F15 cutover, V-12, V-04/B-02/N-02 and separate test authorization. | Four-identity policy approved; enforcement open. |

---

## A. Design corrections validated

The following findings have design corrections that passed independent review. This is **design validation only** and must not be read as implementation, runtime verification, owner acceptance, or G2 closure.

| Finding | Validated design correction | Validation source | Boundary preserved |
|---|---|---|---|
| F-01 | Kind-aware `TRUSTED_USER()` continuity across clinic binding. | `FINREV:25`, `PCFR:41` | Real-PG identity continuity tests still required. |
| F-02, R-04, N-03, T-01 | Public-context cleanup contract with nonce, PID and `backend_start` tuple matching; B-01 later corrected expiry wording. | `FINREV:26`, `BVAL:11`, `PCFR:62`, `PCFR:76` | Function and app lifecycle not implemented; no physical sweeper. |
| F-03 | All-instances gate and DB-first rollback. | `FINREV:27`, `PCFR:43` | N-02 infrastructure absent. |
| F-05 | Atomic M1/M2/M3 authorization cutover; no benign M1. | `FINREV:29`, `PCFR:45` | Rehearsal unexecuted. |
| F-07 | Exact idempotency scope expression. | `FINREV:31`, `PCFR:47` | Tests unexecuted. |
| F-08 | WITH CHECK NULL gap documented as non-fail-open with explicit guards. | `FINREV:32`, `PCFR:48` | Tests unexecuted. |
| F-12, F-13 | Real PostgreSQL and nonce-isolation test mandates. | `FINREV:36-37`, `PCFR:52-53` | Test design only; no runs claimed. |
| B-01 | Logical-expiry-only contract; no physical sweeper. | `BVAL:11-25`, `VA01V:70` | Physical row persistence may occur; no sweeper authorized. |
| B-03 | Single caller-owned transaction for helper, doctor profile and audit; helper must not commit. | `BVAL:49-64` | Helper does not exist; atomicity not runtime-verified. |
| V-01 reserved-key design | `actor_snapshot` reserved server-controlled key; caller value stripped; authoritative snapshot appended last; no fabricated identity. | `V01V:11-13`, `VA01V:38` | Adoption, fields, retention and display remain owner decisions. |
| V-03 | `actor_user_id` excluded as snapshot source. | `V24V:16`, `V510V:254` | Scenario 70 unexecuted. |
| V-05 | Correct platform metadata inventory: four auth writers use `{}`, platform writer builds status/reason. | `V510V:40`, `V510V:72-88` | Merge rules design-only until implemented. |
| V-07 | Correct current-head search_path inventory. | `V510V:42`, `V510V:169-183` | No live `proconfig` claim. |
| V-08 | Correct audit inventory: 22 direct plus 3 wrapper calls = 25 operations. | `V510V:43`, `V510V:191-205` | Static inventory only. |
| V-09 | Correct definer privilege model and Option B impact surface. | `V510V:44`, `V510V:215-246` | Option A/B unselected. |

### A.1 Corrections explicitly not fully validated

| Finding | Partial status | Reason |
|---|---|---|
| F-06 | Partially resolved | D4 suspended-clinic semantics unresolved. |
| F-09 | Design resolved, acceptance pending | Owner rollback risk acceptance not recorded. |
| F-10 / V-06 | Historical F resolution, later actor provenance open | A-01 and V-11 remain open. |
| F-11 | Design resolved, owner decision pending | Worker boundary/risk acceptance unresolved. |
| F-14 / R-05 / N-04 | Design resolved, owner choice pending | Public-write A/B unresolved. |
| R-03 / N-02 | Unresolved infrastructure | No manifest, registry, heartbeat, application_name enforcement or cutover tool. |
| B-02 | Reserved-key correction preserved, owner decision pending | Snapshot adoption and display wording unresolved. |
| V-02 | Partially corrected | Five-function inventory preserved; details superseded. |
| V-06 | Partially corrected | Platform actor and freshness unresolved. |
| V-10 | Partially corrected | 70/71 adequate; 72 required later correction. |
| V-11 | Owner policy selections confirmed; open architecture prerequisite | Approved freshness/invalidation mechanism still requires engineering validation and evidence; no implementation authorized. |
| V-12 | Verified defect, source fix deferred | No source change authorized; F15-1 dependent documentation item remains unauthorized. |
| V-13 / A-01 | Design artifacts ready for consolidation only; F15-1 trusted-actor policy and 72C-1 harness design confirmed | No scenario executed; 72c execution blocked; A-01 four-identity policy approved with enforcement pending. |

---

## B. Open architecture prerequisites

### B-01 — V-11 compatibility-session trusted-context isolation

| Field | Consolidated statement |
|---|---|
| Status | **OWNER POLICY SELECTIONS CONFIRMED; ARCHITECTURE PREREQUISITE REMAINS OPEN.** The approved policy does not itself implement or technically close the invariant. |
| Unresolved security invariant | For every platform state-changing operation, authorization and audit attribution must be derived from a trusted context whose proof was validated for **that same operation**. A GUC-only compatibility session must not inherit an unexpired ledger row from a prior proof-bound operation. |
| Static facts | `create_platform_request_session` sets only legacy GUC; it does not establish proof-bound context, bind a current-operation nonce, or clear ledger state. `trusted_user_id()` is backend, postmaster-start and expiry bound, but not current-request nonce bound. Cleanup is best-effort with overflow and TTL fallback; no physical sweeper exists. |
| Source | `V510V:46`, `V510V:155-157`, `V1113C:42`, `V1113C:67-74`, `V1113C:100-160`, `V1113V:45`, `V1113V:58-86`, `VA01V:48`, `VA01V:68`, `VA01V:70`, `VA01V:248` |
| Evidence that would close it | Engineering implementation and validation of the owner-approved strict same-operation freshness contract; XID as an additional transaction-bound layer only using `pg_current_xact_id_if_assigned()`, with fail-closed absence handling and ambiguous-row rejection; removal or strict isolation of legacy compatibility helpers with no caller-controlled GUC authority or fallback; backend PID/start evidence; PG16 compatibility; recovery/PITR/clone invalidation; READ COMMITTED concurrency/revocation visibility; `clock_timestamp()` expiry; generation rotation; cleanup-failure/overflow monitoring without raw proof/token logging; pool-reuse evidence; executed scenario 72c only under separately authorized harness execution. |
| Current closure state | Not closed. Owner policy is confirmed, but no validated implementation mechanism exists at head `b5c100000001`; no runtime evidence is claimed. |

### B-02 — A-01 identity binding

| Field | Consolidated statement |
|---|---|
| Status | **FOUR-IDENTITY POLICY APPROVED; ENFORCEMENT FORM, MISMATCH MAPPING AND REJECTION AUDIT PENDING.** A-01 remains open and is not implemented. |
| Unresolved security invariant | For protected platform operations, verified JWT `sub`, proof-bound ledger `trusted_user_id()`, the `platform_admins` identity used by `is_platform_admin()`, and post-cutover `audit_logs.actor_user_id` must resolve to one server-verified identity. Legacy GUC values and caller-supplied parameters must not establish identity. Any mismatch must fail closed before state change or audit write. |
| Source | `V1113V:168-177`, `VA01C:225-240`, `VA01C:242-282`, `VA01V:53`, `VA01V:176-224`, `VA01V:235`, `VA01V:249-253`, `VA01V:270`, `OWD` |
| Evidence that would close it | Implemented enforcement form and mismatch mapping for the approved four-identity policy; same-transaction capture of token subject, trusted ledger identity, platform-admin identity and audit actor with server-verified provenance; mandatory forged-GUC differential; caller-parameter exclusion; mismatch cases; rejection-audit provenance; no post-cutover `current_user_id()` actor expression; executed 72d under A-01/F15 cutover. |
| Dependencies | V-11 freshness/invalidation; V-06/F15 cutover; V-12 source correction; V-04/B-02 decisions; N-02; separate test authorization. |
| Current closure state | Not closed. Four-identity policy is approved, but enforcement form, mismatch mapping and rejection audit remain pending. A-01 refines V-06; it does not close V-06 or V-11. |

### B-03 — V-06/F15 platform actor cutover and dependent lifecycle

| Field | Consolidated statement |
|---|---|
| Status | **OWNER TRUSTED-ACTOR POLICY APPROVED; MIGRATION AND IMPLEMENTATION UNAUTHORIZED; CUTOVER OPEN.** |
| Unresolved security invariant | `F15-1` approves that the platform audit actor must be derived from the same validated trusted identity used for platform-admin authorization. Caller-controlled GUC identity and frontend-supplied actor identity must not determine authoritative audit attribution; authorization identity and audit actor must remain consistently linked. `app.current_user_id()` and `create_platform_request_session` must not be authoritative for state-changing platform operations. |
| Source | `V24V:177-179`, `V510C:111-145`, `V510V:92-165`, `V1113V:40`, `VA01V:43`, `VA01V:53`, `VA01V:223`, `VA01V:235`, `VA01V:108`, `OWD` |
| Evidence that would close it | Source evidence that post-cutover `platform_set_clinic_status` actor expression uses the approved trusted identity; proof-bound `get_platform_db` lifecycle; current-operation freshness; forged-GUC differential; dependent V-12 stale `get_platform_admin` docstring correction; 72d executable and executed after cutover. |
| Current closure state | F15 actor remains legacy at the reviewed head; no migration exists implementing the cutover, and no implementation is authorized by `F15-1`. |

### B-04 — Scenario 72c blocked status

| Field | Consolidated statement |
|---|---|
| Status | **DESIGN APPROVED; EXECUTION BLOCKED PENDING SEPARATE AUTHORIZATION.** |
| Why blocked | No HTTP path transitions an established trusted session into a GUC-only compatibility session. The approved design requires same-backend backend pinning, stale-ledger preservation, cleanup fault injection, unchanged nonce/digest evidence, omission of a fresh `begin_request_context`, and fail-closed evidence under the approved target contract. Execution remains blocked pending separate authorization. |
| Source | `V1113C:66-137`, `V1113V:135`, `VA01C:66-137`, `VA01V:95`, `VA01V:257`, `VA01V:276`, `OWD` |
| Evidence that would close it | Separately authorized harness execution; committed unexpired ledger row; same `backend_pid` and `backend_start`; unchanged nonce or sanitized stable digest; no fresh establishment; different legacy GUC; row-count and audit provenance; executed attempt proving fail-closed under target contract; no raw proof or token material in logs or evidence artifacts. |
| Current closure state | Harness design is approved only. Execution is blocked and must not be recorded as reachable, executed, passed or failed green under current head. |

---

## C. Owner decisions pending

No engineering recommendation, inferred mapping, import, prior narrow authorization, or documentation correction is treated as owner approval. Source rule: “Engineering recommendations are not owner approvals.” (`BREC:6`)

### C.1 O12 Stage-1 decision register

| Decision ID | Subject | Current status | Required owner action / closure evidence | Source |
|---|---|---|---|---|
| D3 | Final O12 resolution and implementation authorization | **PENDING / UNRESOLVED** | Choose ledger-backed getter replacement with PUBLIC revoke, or formally accept legacy GUC dependency with compensating controls and review date. D3 itself is not the implementation authorization unless explicitly granted. | `RES:175`, `S0:177`, `PLAN:132`, `FINREV:164`, `PCFR:164`, `PCFR:184` |
| D4 | `is_active_clinic_admin(uuid)` disposition and suspended-clinic semantics | **PENDING** | Migrate callers and retire helper, or re-own to definer; decide membership-write behavior on suspended clinics; confirm `guard_user_security_columns()` remains invoker. | `RES:176`, `PLAN:86`, `PLAN:266`, `FINREV:159`, `PCFR:159` |
| D6 / CP-0 | Separate O12 implementation authorization | **NO APPROVAL RECORDED** | Explicit owner authorization after state 2 is reached; this register is not that authorization. | `RES:178`, `PLAN:131`, `PLAN:265`, `BREC:103`, `BREC:105` |
| V-04 | Audit boundary Option A versus Option B | **UNSELECTED** | Select application trust with explicit risk acceptance and controls, or DB enforcement with privilege migration and rehearsal. | `V24C:111`, `V24V:214`, `V510C:299`, `V510V:333`, `VA01V:41` |
| B-02 / V-01 / V-05 | Actor snapshot adoption, fields, retention, display wording and labels | **PENDING** | Adopt/reject snapshots; exact field set; retention alignment; display as snapshot versus former user; labels for public/system/platform/registration; privacy sign-off. | `BCOR:72-77`, `BVAL:94`, `V01C:108-110`, `V510V:334-335`, `VA01V:267-268` |
| T-01 / R-04 / N-03 | `end_public_contexts` and public-context lifecycle authorization | **PENDING** | Authorize function migration and application cleanup changes; accept rollback/retry behavior. | `T13:204`, `RADD:236`, `FADD:202`, `PCFR:152` |
| T-02 | Receptionist lookup permission | **PENDING** | Approve receptionist eligibility for `lookup_clinic_user_names`; decide optional invocation audit. | `T13:113`, `T13:205`, `PCFR:96-107`, `PCFR:153` |
| T-03 | Helper authorization and admin-created-user semantics | **PENDING** | Approve `create_clinic_user`, admin-created user flow, global-email lookup eligibility and `is_verified=true` semantics. | `T13:147-183`, `T13:206`, `PCFR:111-122`, `PCFR:154` |
| N-01 | Narrow staff lookup helpers | **PENDING** | Approve `lookup_user_for_clinic_staff` and `lookup_clinic_user_names`, with minimal-field boundaries. | `FADD:34-64`, `FADD:200`, `PCFR:68`, `PCFR:155` |
| N-02 | Manifest, registry, heartbeat, `application_name` enforcement and cutover tool | **PENDING; DEPLOYMENT BLOCKER** | Authorize infrastructure build; approve signatories and fail-closed deployment enforcement. | `FADD:94`, `FADD:201`, `PCFR:69`, `PCFR:156`, `VA01V:255` |
| N-04 / R-05 / F-14 | Public-write alternative A or B | **UNSELECTED** | Choose DB-enforced `STAFF OR PUBLIC` union or application-only allowlist with signed risk acceptance and compensating controls. | `RADD:151-183`, `FADD:128-162`, `FADD:203`, `PCFR:158` |
| F-09 | Rollback acceptance | **PENDING** | Explicitly accept that strict reverse downgrade intentionally restores GUC-based authorization as a controlled recovery path. | `COR:227-228`, `IR:99-103`, `PCFR:161` |
| F-11 | Worker boundary | **PENDING** | Accept tenant worker disabled/fail-closed or authorize separate trusted worker-context design. | `COR:233-234`, `PCFR:160`, `VA01V:277` |
| F-04 residual | Dedicated public credential | **PENDING** | Accept restricted-runtime trust boundary or require a stricter dedicated public credential. | `COR:185`, `PCFR:44` |
| F-06 | Suspended-clinic admin semantics | **PENDING** | Same as D4; do not treat design options as selection. | `COR:206-210`, `PCFR:46` |
| CP-3 | Public-context write compensating control | **PENDING** | Accept application compensating control or require kind-specific booking getter. | `PLAN:268`, `PER:212-222` |
| G2 scope | G2 evidence scope and acceptance requirements | **PENDING** | Confirm CP-5 scope and ANCHOR path before any G2 disposition; owner acceptance required. | `PLAN:270`, `G2RUN:139`, `G2R:97`, `PCFR:163` |
| V-11 | Compatibility-session policy and freshness/invalidation mechanism | **OWNER POLICY SELECTIONS CONFIRMED — TECHNICAL CLOSURE OPEN** | Owner-confirmed policy: strict operation-level freshness under `V11-G1`; PG16 XID as an additional transaction-bound layer only under `V11-T1`; legacy compatibility helpers removed from protected authorization paths or strictly isolated under `V11-C1`; and the four `V11-R1` selections — READ COMMITTED, next-operation revocation with already-authorized in-flight operations allowed to complete, `clock_timestamp()` expiry, and old-generation invalidation requiring fresh proof. Additional conditions: none. Engineering must validate and evidence the approved behavior; no implementation is authorized. | `V1113C:358`, `V1113V:208`, `VA01C:309`, `VA01V:248`, `VA01V:269`, `VA01V:275`, `OWD` |
| A-01 | Enforcement form, mismatch mapping and rejection-audit semantics | **FOUR-IDENTITY POLICY APPROVED; ENFORCEMENT FORM, MISMATCH MAPPING AND REJECTION AUDIT PENDING.** | Effective owner policy is recorded under `A01-1`: token subject, trusted ledger identity, platform-admin identity and audit actor. Complete enforcement form, mismatch mapping and rejection-audit semantics; prove the four-identity chain and fail closed on mismatch. Do not close A-01. | `VA01C:225-240`, `VA01C:309`, `VA01C:310-311`, `VA01V:270-271`, `OWD` |
| 72c harness | Direct stale-ledger scenario mechanism and backend pinning | **DESIGN APPROVED; EXECUTION BLOCKED PENDING SEPARATE AUTHORIZATION.** | Harness design is approved under `72C-1`. Preserve backend pinning, unchanged nonce/digest, no-fresh-proof rejection, fresh-context success, ambiguity, expiry/revocation, rotation, savepoints, legacy GUC manipulation, cleanup failure/recovery and audit-attribution evidence requirements. Raw proof and raw tokens must never be logged. Execution requires separate authorization. | `VA01C:66-137`, `VA01C:324`, `VA01V:95`, `VA01V:257`, `VA01V:276`, `OWD` |
| B-01 sweeper | Future physical sweeper | **PENDING / NOT AUTHORIZED** | If desired, separate design, least-privilege model, operational review, batching, audit and explicit owner authorization. | `BCOR:33`, `BCOR:116`, `VA01V:70` |
| O10 | Patient DB policy residual deferral | **OPTION B ENGINEERING RECOMMENDATION ONLY; NOT APPROVED** | Explicit owner decision, signed risk acceptance and compensating controls; G2-20 remains blocked. Silence is not acceptance. | `BREC:55`, `BVER:63`, `PER:206-222`, `G2R:98` |
| O12 | Q8 acknowledgment / O12 resolution | **UNRESOLVED** | Explicit owner resolution; no approval inferred from D1/D2/D5/D7/OD-5 or ANCHOR-2. | `BREC:56`, `BVER:64`, `PCFR:184` |

**Confirmed owner-decision disposition (2026-11-26):** The confirmed decision labels are exactly `V11-G1`, `V11-T1`, `V11-C1`, `V11-R1`, `A01-1`, `F15-1`, `72C-1`. These labels are decision-session packaging labels only; they do not create new consolidated-register decision IDs and do not close V-11, A-01, V-06/F15 or 72c execution. `V11-R1` has four complete policy selections with additional conditions: none. `A01-1` approves the four-identity policy only; `F15-1` approves trusted-context actor policy only; `72C-1` approves harness design only. No implementation authorization is granted.

#### C.1.1 Confirmed owner decision wording

Source note: no standalone formal owner decision record file was located in the repository. The wording below is limited to the owner-confirmed decision wording supplied in the 2026-11-26 session and the updated V11-R1 source; it is not inferred from engineering recommendations.

| Label | Confirmed decision recorded in this authoritative register | Boundary preserved |
|---|---|---|
| `V11-G1` | Strict operation-level freshness is approved. Every protected operation must have fresh, server-controlled, proof-bound operation context. The operation context must be non-reusable. An earlier operation's context must not authorize or attribute a later protected operation merely because it remains unexpired. Transaction freshness alone is insufficient. This decision does not redefine the original same-operation V-11 invariant and does not accept a narrowing residual risk. | No weakening or narrowing of the invariant; V-11 technical closure remains open. |
| `V11-T1` | PostgreSQL 16 XID-based transaction binding is approved only as an additional security layer, not the complete V-11 freshness mechanism. Assertions must use `pg_current_xact_id_if_assigned()` and must not allocate an XID merely to manufacture a valid assertion. Missing or invalid transaction binding must fail closed. Multiple matching ledger rows must be rejected as ambiguous. Savepoint behavior and multiple transactions within one HTTP request must be explicitly addressed. Individual protected-operation freshness must remain independently enforced. PG16 behavior is the compatibility baseline, and recovery/PITR/clone invalidation must be validated before protected traffic relies on XID binding. | XID does not replace operation-level freshness; technical validation and implementation remain unauthorized. |
| `V11-C1` | Legacy compatibility helpers must be removed from protected authorization paths or strictly isolated. Any compatibility functionality retained for unrelated purposes must not authorize operations through caller-controlled GUC identity, must not provide fallback to legacy identity getters, must not permit mixed trusted and legacy authorization paths, and must be supported by an explicit caller inventory and security justification. | No indiscriminate deletion of unrelated compatibility code is required; caller-controlled GUCs must never provide protected authorization or fallback authority. |
| `V11-R1` | Four owner-approved selections: (1) READ COMMITTED is the protected-operation isolation baseline; (2) revocation applies to subsequent protected operations, and already-authorized in-flight operations may complete; (3) expiry is checked against actual wall-clock time using `clock_timestamp()`; (4) rotation invalidates old-generation contexts, and fresh proof is required. Additional conditions: none. | Does not redefine the same-operation V-11 invariant, accept narrowing residual risk, or allow XID binding to substitute for operation-level freshness. Engineering validation remains required. |
| `A01-1` | The four-identity provenance policy is approved: token subject, trusted ledger identity, platform-admin identity and audit actor. `auth_sessions.user_id` is provenance for the trusted ledger identity, not a fifth independent authority. The application authentication layer remains responsible for JWT signature verification; passing a token subject to PostgreSQL does not independently establish token authenticity. | Enforcement form, mismatch mapping and rejection audit remain pending. A-01 is not closed. |
| `F15-1` | Trusted-context actor attribution policy is approved: F15 must derive its audit actor from the same validated trusted identity used for platform-admin authorization. Caller-controlled GUC identity and frontend-supplied actor identity must not determine authoritative audit attribution; authorization identity and audit actor must remain consistently linked. | Migration and implementation remain unauthorized. The V-12 stale `get_platform_admin` docstring correction is a dependent implementation item and is not separately authorized. |
| `72C-1` | Comprehensive disposable-database validation harness design is approved, covering same-backend reuse, stale trusted context with unchanged nonce, rejection without fresh proof-bound context, success with fresh valid context, multiple ledger rows and ambiguity, expiry and revocation, context rotation, savepoints and transaction boundaries, legacy GUC manipulation, cleanup failure and recovery, and audit attribution. Raw authentication proof and raw tokens must never be logged; sanitized evidence may capture a nonce or stable digest. | Design approval only. Backend pinning and fail-closed evidence requirements are preserved. Execution remains blocked pending separate authorization; no source, test, database or implementation change is authorized. |

### C.2 ANCHOR decisions

| ANCHOR | Status | Evidence / boundary | Source |
|---|---|---|---|
| ANCHOR-1 | **Option D SELECTED; final wording confirmation OUTSTANDING.** Not a closed decision. | Written owner confirmation of final wording required. | `BREC:48`, `BVER:62` |
| ANCHOR-2 | **APPROVED — Option D, hybrid signing-key custody with owner-controlled authority.** | Nine mandatory conditions preserved: protected private-key storage; restricted signing access; auditable signing operations; rotation/revocation procedures; independent recovery; owner retains authority; no mandatory paid external service/HSM/KMS initially; external-service adoption requires separate evaluation and explicit owner approval; historical verification after rotation/revocation. **Not yet implemented and not implementation authorization.** | `BREC:14-38`, `BREC:49`, `BREC:30-34`, `BVER:12-28`, `BVER:61` |
| ANCHOR-3 | `NEEDS OWNER DECISION` | Constrained by ANCHOR-2 conditions 7 and 8. | `BREC:50`, `BVER:65` |
| ANCHOR-4 | `NEEDS OWNER DECISION` | No approval recorded. | `BREC:51`, `BVER:65` |
| ANCHOR-5 | `NEEDS OWNER DECISION` | No approval recorded. | `BREC:52`, `BVER:65` |
| ANCHOR-6 | **BLOCKED** in owner record; no grant may be approved/provisioned until evidence prerequisites are satisfied. | OD-5 evidence approval supersedes only the “evidence exercise blocked” wording; it does not grant read-only verification role access. | `BREC:53`, `BVER:64-65`, `G2R:4`, `G2IDX:3` |
| ANCHOR-7 | `NEEDS OWNER DECISION` | No approval recorded. | `BREC:54`, `BVER:65` |
| ANCHOR-1–7 group | Still required for G2 evidence scope and CP-5. | Group language must not be read as closure of ANCHOR-2. | `PLAN:257`, `PLAN:270`, `PCFR:162`, `G2R:97` |

### C.3 Legacy owner-decision carry-forward

| ID group | Status preserved | Source |
|---|---|---|
| OD-1, OD-4, OD-7, OD-8, OD-9, OD-13, OD-17, OD-18 | Preserved unresolved in `BREC`; OD-1/4/7/8/9/13/17/18 also require action in 0.9U/0.9O registers. | `BREC:59`, `U09U:225-564`, `O9O:26-43` |
| OD-10, OD-11, OD-12, OD-14, OD-15, OD-16 | Preserved `NEEDS OWNER DECISION` / open in 0.9U and 0.9O; not reopened or approved by this register. | `U09U:363-518`, `O9O:35-41` |
| OD-2 | `CLOSED — WITHDRAWN`; preserved closed. | `O9O:27` |
| OD-3 | `SUPERSEDED BY OD-10`; preserved superseded. | `O9O:28` |
| OD-6 | `CLOSED` by D-Q5 restoration; preserved closed. | `O9O:31` |
| OD-5 | Superseded conflict: `BREC` says BLOCKED; later `G2R` and `G2IDX` record owner approval on 2026-11-25 for local disposable evidence collection only. Authoritative for OD-5 evidence scope is the later approval; it does not authorize implementation or ANCHOR-6 provisioning. | `BREC:57`, `BREC:64-75`, `G2R:4`, `G2IDX:3` |
| O1–O9, O11 | Previously recorded owner decisions preserved with conditions; not reopened by this register. | `BREC:60`, `O9O:49-59` |
| O10 | `PENDING`; engineering recommendation only; not approved. | `BREC:55`, `O9O:58` |
| O12 | `PENDING` / unresolved. | `BREC:56`, `O9O:60` |
| 0.9U 24-decision package | Response fields blank; no owner decision recorded; 24 unresolved decisions, 18 ready for owner consideration, 2 blocked; no implementation authorized. | `U09U:643-645`, `U09U:675`, `U09U:745-756` |

### C.4 Acknowledged process conflicts

| Conflict | Resolution in this register |
|---|---|
| `BREC` OD-5 “BLOCKED” versus `G2R`/`G2IDX` OD-5 approved. | Later evidence approval is authoritative for evidence collection only. Older wording is preserved historically. No implementation approval is inferred. |
| `O9O`/`U09U` list ANCHOR-2 as needing decision, while `BREC`/`BVER` import explicit approval. | Latest owner record `BREC` plus `BVER` is authoritative for ANCHOR-2 approval. ANCHOR-1 wording, ANCHOR-3–7, ANCHOR-6 and implementation authorization remain open. |
| Stage-1 plan reuses CP-2, CP-3 and CP-4 with different meanings in §5 and §11. | Preserve both definitions; always cite section context. Do not merge them into one decision. |
| `PER` called `guard_user_security_columns()` SECURITY DEFINER and recommended re-owning; later resolution says SECURITY INVOKER and no re-own benefit. | Later `RES`/`PLAN` treatment is authoritative: remain SECURITY INVOKER, PUBLIC EXECUTE revoked. |

---

## D. Technical and infrastructure prerequisites

These are engineering or infrastructure prerequisites. Listing them does **not** grant owner approval and does **not** authorize any work.

| Prerequisite | Required work | Validation / evidence needed | Blocking effect | Source |
|---|---|---|---|---|
| Caller manifest and registry | Create authoritative `deploy/o12_caller_manifest.yaml`, registration/discovery, `pg_stat_activity` reconciliation, heartbeat, `application_name` enforcement and fail-closed cutover tool. | Manifest, signatories, negative gate test for unregistered caller. | Blocks F-03 and any cutover. | `RADD:88-117`, `FADD:72-94`, `FINREV:71`, `PCFR:61`, `VA01V:255` |
| Public-context cleanup implementation | Implement `end_public_contexts`, element-wise nonce/PID/start matching, application tracking and retry/pending logic. | Tests 20, 21, 29, 30, 32, 42, 43, 49–51 on real PostgreSQL. | Blocks F-02/R-04/N-03/T-01 implementation. | `T13:33-85`, `BVAL:11`, `VA01V:273` |
| Reserved-key audit writer | If snapshots adopted, implement `RESERVED_META_KEYS` stripping and authoritative server-side snapshot; decide dedicated column/table versus `meta` approach. | Scenario 63 forged input; scenario 64 no email/phone/hash; scenarios 66–69. | Blocks B-02/V-01 implementation. | `V01C:31-67`, `V01V:76-82`, `VA01V:267-268` |
| V-04 Option B privilege migration | If B selected, implement definer writer, authoritative context source, EXECUTE matrix, caller migration for 25 operations and two test helpers, revoke INSERT after writer deployment, rehearse rollback. | Writer signature, ACL evidence, scenario 71, rollback rehearsal. | Blocks audit-boundary cutover. | `V24C:90-100`, `V510C:191-218`, `V510V:215-246` |
| Narrow lookup helpers and user creation | Implement `lookup_user_for_clinic_staff`, `lookup_clinic_user_names`, `create_clinic_user` with no commit and single-caller transaction. | Scenarios 38/39, 52–61, 62; no hidden commit; sanitized errors. | Blocks N-01/T-02/T-03/B-03. | `FADD:34-64`, `T13:107-183`, `BVAL:49-64` |
| V-11 freshness/invalidation | Engineer and validate the owner-approved strict same-operation freshness contract, with PG16 XID only as an additional transaction-bound layer and legacy compatibility paths removed from protected authorization or strictly isolated. | Prove operation freshness, ambiguity rejection, PG16 XID behavior with `pg_current_xact_id_if_assigned()`, READ COMMITTED concurrency/revocation visibility, `clock_timestamp()` expiry, generation rotation, pool reuse, savepoints/multi-transaction requests and recovery/PITR/clone invalidation; execute 72c only after separate harness authorization. | Blocks A-01, F15 cutover and 72c until technical evidence closes the prerequisite. | `V1113C:143-160`, `V1113V:82-86`, `VA01V:248`, `OWD` |
| A-01 identity-binding enforcement | Complete enforcement form and mismatch mapping for the approved four-identity policy covering JWT `sub`, trusted ledger identity, platform-admin identity and audit actor; rejection audit remains pending. | 72d provenance chain; forged-GUC differential; mismatch cases; rejection-audit provenance. | Blocks platform cutover; policy is approved but A-01 remains open. | `VA01C:225-282`, `VA01V:176-224`, `OWD` |
| V-06/F15 actor cutover | Implement the approved `F15-1` trusted-context actor policy: derive platform audit actor from the same validated trusted identity used for platform-admin authorization; prohibit caller-controlled GUC and frontend actor authority for state changes. Migration and implementation remain unauthorized. | Source evidence, scenario 68b post-cutover actor, 72d, forged-GUC and frontend-actor differentials. | Blocks platform actor closure; policy is approved but cutover is unauthorized. | `V510C:111-145`, `V510V:92-165`, `VA01V:223`, `OWD` |
| V-12 source correction | Correct stale `get_platform_admin` docstring at `deps.py:326-331` as the dependent implementation item under `F15-1`. | Source diff under separate authorization. | Deferred documentation fix, not a security gate; not separately authorized. | `V1113C:197-205`, `VA01V:219`, `VA01V:231`, `OWD` |
| Real PostgreSQL test environment | Role-separated disposable PostgreSQL, no mocks, no SQLite substitution, no skip/xfail for security suites. | CI artifact showing DSNs and test results. | Blocks every runtime security claim. | `COR:236-237`, `FINREV:134`, `V510V:325` |
| Rollback rehearsal | Upgrade, full suite, downgrade, full suite, upgrade, full suite; compare catalog/policy/ACL hashes to Stage-0 baselines. | Hashed evidence record and owner acceptance. | Blocks authorization and CP-4. | `COR:198`, `PLAN:135`, `T13:212`, `BCOR:127` |
| CI source gates | Blocking grep gate for authorization-path GUC reads; no direct `AuditLog(...)` outside writer; review enforcement. | CI evidence and source inventory. | Blocks cutover. | `COR:162-167`, `S0:160-162`, `V24C:86` |
| G2 criterion correction | Update G2-01/02/03 criteria to current head and corrected counts before dispositions can be revisited. | Revised criterion text and owner acceptance. | G2 remains open. | `G2R:79-81`, `RES:140-146` |
| Evidence retention and independent review | Record independent reviewer, retain before/after catalog, cutover record, owner approvals and residual acceptance with hashes/timestamps. | Evidence index with reviewer field closed. | G2-19 remains PARTIAL. | `G2IDX:5`, `G2R:97` |
| Scenario phase labeling/harness | Label current baseline versus post-cutover phase in every transcript. The 72c harness design and backend-pinning requirement are approved under `72C-1`; execution is not. | Phase-labeled templates; backend pinning and fail-closed evidence; no raw proof or token logging; sanitized nonce or stable digest only. | 72c execution and post-cutover scenarios remain blocked pending separate authorization. | `V510V:320`, `VA01C:324-326`, `VA01V:257`, `OWD` |

---

## E. Risk acceptances

ANCHOR-2 remains the only explicit owner approval imported from the legacy owner record, and it is narrow and not implementation authorization. The seven decisions in section C.1.1 are separately recorded owner approvals for their stated policy or design scope only; they do not accept residual implementation risk or authorize work. All items below require explicit owner acceptance unless marked otherwise.

| Risk / acceptance item | Residual risk | Required action | Current status | Source |
|---|---|---|---|---|
| V-04 Option A | Application-trust boundary only. A compromised runtime credential or future untrusted path can forge audit metadata because no DB constraint reserves `actor_snapshot`. | Explicit owner risk acceptance, monitoring controls, CI grep/code-owner review if chosen. | **NOT ACCEPTED**; Option A unselected. | `V24C:84-88`, `V24C:114`, `V510C:260`, `V510V:333` |
| V-04 Option B | Migration complexity across 25 application operations, two test helpers and five definer paths; high-privilege definer surface; privilege-removal sequencing. | Owner selection, rehearsal, rollback plan. | **NOT ACCEPTED/SELECTED**; engineering design only. | `V24V:115`, `V510V:229`, `V510V:244` |
| N-04/R-05/F-14 Alternative B | Public-write enforcement remains application-only; DB policies permit clinic-scoped writes under public context. | Signed risk acceptance, compensating controls, review date. | **NOT ACCEPTED**; A/B unselected. | `RADD:180-183`, `FADD:161-162`, `FADD:203` |
| O10 patient residual deferral | Deferral of patient-level DB policy hardening leaves residual cross-patient risk. | Explicit owner decision, signed risk acceptance, compensating controls; silence is not acceptance. | **NOT ACCEPTED**; G2-20 BLOCKED. | `BREC:55`, `PER:206-222`, `G2R:98` |
| D3 legacy alternative | Formal acceptance of legacy GUC dependency with scoped compensating controls and review date. | Explicit owner acceptance if legacy path retained. | **NOT ACCEPTED**; D3 unresolved. | `RES:175`, `S0:177` |
| F-09 rollback | Strict reverse downgrade intentionally restores GUC-based authorization as a controlled recovery path. | Owner acceptance of rollback semantics and deployment window. | **NOT ACCEPTED**. | `COR:228`, `PCFR:161`, `PLAN:269` |
| F-11 worker boundary | Tenant worker disabled/fail-closed leaves functionality unavailable; enabling without designed trusted context would be unsafe. | Accept disabled boundary or approve separate trusted worker design. | **NOT ACCEPTED**; owner decision pending. | `COR:233-234`, `PCFR:160`, `U09U:524-541` |
| F-04 restricted runtime | Compromised runtime credential can still call `begin_public_context` with an active clinic ID. | Accept application trust boundary or require dedicated public credential. | **NOT ACCEPTED**; residual preserved. | `COR:185` |
| B-02 actor snapshots | Snapshot fields increase retained PII/display surface and may mislead if treated as current authorization. | Privacy/display sign-off, retention decision, adoption decision. | **NOT ACCEPTED**; snapshot adoption pending. | `BCOR:72-77`, `BVAL:94`, `V01C:64-67` |
| B-01 logical expiry only | Expired ledger rows may persist physically; cleanup is logical, backend-specific and best-effort. | Accept design behavior; any sweeper requires separate authorization. | **ACCEPTED IN DESIGN** that no sweeper exists; no physical sweeper authorized. | `BVAL:11-25`, `V1113V:60`, `VA01V:70` |
| V-11 compatibility sessions | GUC-only sessions may inherit stale ledger context until a freshness/invalidation mechanism exists. | Implement and validate the approved policy; no implementation is authorized by the policy decisions. | **POLICY APPROVED; TECHNICAL VALIDATION/MIGRATION NOT ACCEPTED OR IMPLEMENTED; OPEN ARCHITECTURE PREREQUISITE.** | `V1113V:45`, `VA01V:48`, `VA01V:269`, `OWD` |
| ANCHOR-2 key custody | Hybrid signing-key custody with owner-controlled authority, subject to nine mandatory conditions. | Already explicitly approved by owner; conditions preserved. Implementation not authorized. | **APPROVED, NARROW**. | `BREC:14-38`, `BVER:12-28` |
| G2 residual acceptance | G2 evidence cannot be accepted while FAIL/PARTIAL/BLOCKED/NOT RUN dispositions remain. | Owner acceptance after evidence requirements are satisfied. | **NOT ACCEPTED**; G2 OPEN. | `G2R:100`, `G2R:112` |

---

## F. Evidence and validation requirements

### F.1 Static evidence

| Requirement | Current status | Source |
|---|---|---|
| Source inventory of `write_audit` and `_write_audit` paths | Completed in design: 22 direct plus 3 wrapper calls = 25 operations. Two definitions rejected as calls; two test-only SQL helpers separately scoped. | `V510C:171-187`, `V510V:191-205` |
| Definer audit-writer inventory | Five functions inserting into `audit_logs`; no sixth found. Details corrected by V-05/V-07/V-09. | `V24V:80`, `V510C:17`, `V24V:15` |
| Reserved-key implementation evidence | No backend `.py` contains `actor_snapshot`; no migration has a reserved-key constraint or `audit_logs` trigger. Design only. | `V510C:19`, `V510V:82` |
| No physical sweeper | Migration-wide search found no `DELETE ... WHERE expires_at < now()` sweeper or scheduled job. | `BCOR:25`, `BVAL:11-25` |
| GUC grep gate | Required blocking gate for authorization-path `current_setting('app.current_*')` reads; not evidenced as implemented/blocking. | `S0:160-162`, `RES:150-159`, `COR:162-167` |
| Policy-expression mapping | 27-policy corrected mapping documented; not implemented or executed. | `COR:259-291` |
| Search_path inventory | Current head `pg_catalog, public` for five audit writers; source/migration based, no live proconfig claim. | `V510C:149-163`, `V510V:169-183` |
| Stale docstring | `deps.py:326-331` remains stale; source fix deferred. | `VA01V:219`, `VA01V:231` |
| Manifest/registry/tool absence | No manifest, registry, heartbeat, `application_name` enforcement or cutover tool exists. | `FINREV:71`, `VA01V:255` |

### F.2 Database evidence

| Evidence set | Status / fact | Source |
|---|---|---|
| Stage-0 S-00–S-16 | Executed read-only catalog/function probes on local disposable DB; hashed/timestamped; no DDL/DML, SET ROLE, code change or production access. | `S0:4-6`, `S0:10-20`, `S0:46-66` |
| G2 E-00–E-12 | Executed read-only catalog baseline under OD-5 evidence-only approval; hashes/timestamps in index. | `G2R:4-6`, `G2R:29-47`, `G2IDX:10-30` |
| Current head | `b5c100000001 (head)`; historical checkpoint `d2e4f7a1b903`. | `G2R:9`, `G2R:79`, `E-01_head.txt` |
| RLS/count correction | 29 public relations listed, 28 RLS-enabled, 0 forced, 33 policies; no `alembic_version` anomaly; no change required. | `RES:130`, `RES:140-146`, `G2R:9`, `G2R:56`, `PER:93-97`, `PER:248` |
| Legacy getter exposure | Only PUBLIC EXECUTE at baseline; bare PUBLIC revoke would leave owner-only access and is not safe standalone. | `S0:74-79`, `S0:136-142` |
| Trusted getter ACLs | Definer-owned, SECURITY DEFINER, explicit grants, no worker or `clinicflow_public` direct grant. | `S0:81-91` |
| Policy dependencies | 27 of 33 policies depend on legacy getters; four use trusted getters; one function body references legacy getter. | `S0:99-103` |
| GUC behavior | Malformed GUC fails closed by cast error; caller-set valid GUC is returned by legacy getter; trusted getters ignore caller GUCs. | `S0:112-116` |
| Required post-change DB evidence | Re-capture ACLs, policy predicates, function definitions, `proconfig`, role grants, `has_table_privilege`, ledger snapshots and catalog hashes with SHA-256/timestamp. | `RES:150-159`, `PLAN:219-225`, `G2R:97`, `G2RUN:96-103`, `VA01V:84` |
| Runtime database status | Only read-only catalog evidence was executed. No cutover, policy migration, privilege change or DML scenario was executed. | `S0:5`, `G2R:31`, `VA01V:290` |

### F.3 HTTP evidence

| Requirement | Status | Source |
|---|---|---|
| Public booking per application instance, valid v1 and v2 | Required by F-03 all-instances gate; not executed in consolidation. | `COR:164` |
| Forged clinic UUID/slug negative tests for public context | Required by F-04; not executed. | `COR:183`, `PCFR:44` |
| Platform status change via proof-bound `get_platform_db` | Scenario 68b adequate as design; actor assertion post-cutover only; not executed. | `V510V:84-88`, `V1113V:132`, `VA01V:54` |
| HTTP proof failure (`cf_ctx` or JWT `sid` missing/malformed/mismatched/revoked/expired) | Scenario 72a adequate as design, reachable, not executed. | `V1113C:240-247`, `V1113V:133`, `VA01V:54` |
| Establishment-time invalid proof in scenario 72e | Correctly specified, not executed. | `VA01V:139-152` |
| Patient-level HTTP evidence PT-HTTP-1–7 | Required for G2-11/O10; not run. | `PER:193`, `PER:220`, `G2R:89` |
| No writes/no audit on failed platform identity | Required assertion in 72a/72e; no runtime transcript exists. | `V1113V:133`, `VA01V:148-153` |
| Phase labeling | Every HTTP transcript must label current baseline or post-cutover phase. | `V510V:324-325`, `VA01C:325` |

### F.4 Service-level and controlled-harness evidence

| Scenario / requirement | Reachability | Current status | Source |
|---|---|---|---|
| 63 forged `actor_snapshot` | Service/DB after snapshot implementation; not reachable as a client payload today. | Design adequate with `actor_user_id` exclusion; not executed. | `V01V:77`, `V01C:85-103` |
| 67 platform actor verification | Service/DB after platform identity implementation; not reachable as a client payload today. | Adequate in intent; subsumed by the stronger 68b/72 assertions; not executed. | `V01V:79`, `V510C:107`, `V1113C:323`, `VA01V:7` |
| 70 mismatched `actor_user_id` | Service-level via reachable `create_booking` path; no HTTP schema accepts `actor_user_id`. | Adequately revised; not executed. | `V510V:286-288` |
| 71 direct SQL INSERT boundary | Direct SQL under restricted runtime fixture, not admin fixture; RLS clinic context required. | Adequately revised; outcome depends on V-04 option; not executed. | `V510V:290-298` |
| 72b clean compatibility backend | Direct/service harness only; not an HTTP transition. | Adequate with backend-cleanliness precision note; not executed. | `V1113V:134` |
| 72c stale-ledger compatibility | Direct/service harness only; no HTTP path transitions trusted session to GUC-only compatibility. | **DESIGN APPROVED; EXECUTION BLOCKED PENDING SEPARATE AUTHORIZATION.** Backend pinning and fail-closed evidence are preserved; not reachable, executed, passed or failed green. | `VA01C:66-137`, `VA01V:95`, `OWD` |
| 72d post-cutover trusted actor | HTTP proof-bound path plus mandatory service-level forged-GUC differential. | Corrected in design; not executable until A-01/F15 cutover; not executed. | `VA01C:141-188`, `VA01V:133` |
| 72e expired/invalid context | Split service/direct and HTTP layers; six separated conditions. | Corrected in design; not executed. | `VA01C:192-219`, `VA01V:139-153` |
| B-03 scenario 62 | Service/DB integration with forced failure after user/membership/audit. | Release-gate design; helper absent; not executed. | `BVAL:64`, `BVAL:95` |
| Worker fail-closed | Service-level worker tick. | Required; not executed. | `COR:234`, `PCFR:51` |
| Deployment tool scenarios 40/41 | Tool-level, not database RLS. | Required for N-02; not executed. | `FADD:166-185` |

### F.5 Runtime test evidence

| Requirement | Current status | Source |
|---|---|---|
| Real PostgreSQL role-separated database for all DB/RLS security scenarios | Mandated. No scenario executed in this consolidation. | `COR:236-237`, `FINREV:134`, `V510V:325` |
| No skip or xfail for security suites | Required for G2-18; not evidenced. | `G2R:96`, `PER:199-200` |
| Full upgrade/downgrade/upgrade rehearsal | Required; not executed. | `COR:198`, `PLAN:135` |
| 48-scenario R/N/T/B matrix and additions | Designed only; scenarios unexecuted. | `FINREV:134`, `RADD:203-214`, `FADD:166-185`, `T13:97-103`, `BCOR:35-45` |
| Audit scenarios 63–71 and 68a–e | Designed only; no scenario green. | `V01C:85-103`, `V24C:39-46`, `V510V:325` |
| Platform scenarios 68b and 72a–e | Design specifications only; 72c harness design approved with execution blocked pending separate authorization; 72d not executable; 72e not executed. | `VA01V:50-52`, `VA01V:95`, `VA01V:133`, `VA01V:139`, `VA01V:290`, `OWD` |
| No raw proof, nonce or token logging | Required for all transcripts. | `VA01C:326`, `G2RUN:99-103` |

### F.6 Blocked or unexecuted scenarios preserved

| Scenario / gate | Preserved status |
|---|---|
| 72c | **DESIGN APPROVED; EXECUTION BLOCKED PENDING SEPARATE AUTHORIZATION.** Must not be recorded as reachable, executed, passed or failed green. |
| 72d | Corrected in design; not executable until A-01/F15 cutover; not executed. |
| 72e | Corrected in design; not executed. |
| G2-20 | **BLOCKED** pending O10 owner risk acceptance. |
| G2-05–G2-15, G2-17, G2-18 | **NOT RUN**. |
| G2-04, G2-16, G2-19 | **PARTIAL** only. |
| G2-01–G2-03 | **FAIL** pending criterion updates despite D1/D2 corrections. |
| All implementation-dependent scenarios | Unexecuted; no runtime claim is made. |

### F.7 G2-01–G2-20 evidence matrix

| ID | Criterion area | Disposition | Evidence / reason | Source |
|---|---|---|---|---|
| G2-01 | Migration head | **FAIL** | Actual head `b5c100000001`; criterion expected `d2e4f7a1b903`; D1 confirms new head/checkpoint but criterion text needs update; clean upgrade path not verified. | `G2R:79` |
| G2-02 | Policy count | **FAIL** | Actual 33; breakdown supplied; criterion/expected set not yet updated/accepted for closure. | `G2R:80` |
| G2-03 | RLS and forced counts | **FAIL** | 28 RLS-enabled versus documented 26; forced 0 matches; D2 approved but expected set update needed. | `G2R:81` |
| G2-04 | Roles, grants, no PUBLIC | **PARTIAL** | Four test-admin-owned functions; two legacy GUC getters retain PUBLIC EXECUTE. | `G2R:82` |
| G2-05 | Proof validation | **NOT RUN** | Requires AC/N7 proof tests. | `G2R:83` |
| G2-06 | No caller-set GUC read | **NOT RUN** | Requires source grep plus AC-02/N3/N4. | `G2R:84` |
| G2-07 | N3 forged clinic GUC | **NOT RUN** | Requires DB transcript. | `G2R:85` |
| G2-08 | N4 forged clinic GUC | **NOT RUN** | Requires DB transcript. | `G2R:86` |
| G2-09 | N7 forgery a–o | **NOT RUN** | Requires DB and HTTP transcripts; ACL evidence is not a substitute. | `G2R:87` |
| G2-10 | Cross-tenant | **NOT RUN** | Requires table-by-table AC matrix. | `G2R:88` |
| G2-11 | Patient-level | **NOT RUN** | Requires PT-HTTP/PT-DB; O10 recommendation only. | `G2R:89` |
| G2-12 | Revocation | **NOT RUN** | Requires N7l/N7m plus HTTP. | `G2R:90` |
| G2-13 | Pool reuse | **NOT RUN** | Requires N7n pool test. | `G2R:91` |
| G2-14 | Concurrency | **NOT RUN** | Requires N7j. | `G2R:92` |
| G2-15 | Error mapping/no leakage | **NOT RUN** | Requires error tests and log capture. | `G2R:93` |
| G2-16 | Restricted runtime | **PARTIAL** | ACL matrix supports restrictions; negative probes not executed. | `G2R:94` |
| G2-17 | HTTP suite | **NOT RUN** | Requires CI artifact on cutover configuration. | `G2R:95` |
| G2-18 | CI mandatory suites | **NOT RUN** | Requires role-separated CI run with no skip/xfail. | `G2R:96` |
| G2-19 | Evidence retention | **PARTIAL** | Baseline indexed; before/after catalog, cutover record, owner approvals and residual acceptance absent; without anchors remains incomplete/blocked. | `G2R:97` |
| G2-20 | Patient residual | **BLOCKED** | O10 Option B is engineering recommendation only, not owner risk acceptance. | `G2R:98` |

**G2 cumulative result:** `0 PASS, 3 FAIL, 3 PARTIAL, 1 BLOCKED, 13 NOT RUN. G2 is NOT CLOSED.` (`G2R:100`)

---

## G. Implementation-readiness gate

| State | Gate | Current result | Required to advance | Source |
|---|---|---|---|---|
| 1 | **Design documentation consolidated** | **REACHED** by this register. All F, IR, R, N, T, B, V and A findings are indexed, with historical dispositions and supersession notes preserved. | No further design work is required solely to produce the consolidation. | `VA01V:5-9`, this register |
| 2 | **Architecture and owner decisions resolved** | **NOT REACHED**. V-11 owner policies and the `A01-1`, `F15-1` and `72C-1` design decisions are confirmed, but V-11 technical closure, A-01 enforcement, F15 cutover and 72c execution remain open; D3, D4, V-04, B-02, T-02/T-03, N-02/N-04, F-09/F-11, ANCHOR-1/3–7, O10 and G2 scope remain unresolved. | Technical validation, implementation evidence and approved architecture mechanisms for every open item in sections B and C; no implementation is authorized by this register. | `BREC:103`, `FINREV:152-166`, `VA01V:262-280`, `OWD` |
| 3 | **Explicit implementation authorization granted** | **NOT REACHED**. There is no owner signature or explicit O12 implementation authorization. | Separate, scoped owner authorization after state 2; rollback acceptance and G2 evidence acceptance where applicable. | `BREC:103`, `BREC:105`, `BVER:70-77`, `VA01V:7`, `VA01V:292` |

> **State 1 does not imply state 2 or state 3.** This register must not be cited as owner approval, architecture closure, implementation authorization, G2 closure or production readiness.

**Gate verdict:** O12 is **NOT IMPLEMENTATION-READY**. It remains unresolved pending V-11/A-01 and the other prerequisites in sections B–D. G2 remains open. O12 implementation remains unauthorized.

---

## H. Conflict and supersession log

| Topic | Earlier or conflicting statement | Authoritative / latest statement | Effect |
|---|---|---|---|
| Overall V-13/A-01 chain | `V1113V` verdict **NEEDS CORRECTIONS**. | `VA01V` verdict **READY FOR CONSOLIDATION** with caveat that A-01, 72c execution, scenario execution and implementation authorization are not granted. | Consolidation may proceed; architecture and implementation gates remain closed. |
| V-11 | New medium finding with no correction at V-05–V-10 stage. | Owner policy selections subsequently confirmed on 2026-11-26; architecture prerequisite remains open pending technical validation and implementation evidence. | Policy decision is recorded; technical blocker remains open. |
| V-12 | New low documentation defect. | Verified defect, source fix deferred in `VA01V`. | Not closed in source. |
| V-13 / scenario 72 | Single scenario; then 72a–72e; then 72c/72d/72e insufficient. | Corrected in `VA01C`, validated in `VA01V` as design artifact only; `72C-1` approves the harness design only. | 72c design approved; execution blocked pending separate authorization; 72d not executable until cutover; 72e not executed. |
| A-01 versus V-06 | A-01 could be misread as closing V-06. | `VA01V:235`: A-01 is a refinement, not a closure. `A01-1` approves the four-identity policy; enforcement remains pending. | V-06 remains partially corrected; A-01 remains open. |
| F-10 | Resolved in F chain. | Later V-06/A-01 refine platform actor provenance. | Historical resolution preserved; architecture remains open. |
| Catalog counts | Earlier “29 RLS-enabled” and `alembic_version` anomaly. | 28 RLS-enabled of 29 public relations, 0 forced, 33 policies; no anomaly; D7 no change. | Earlier interpretation superseded; evidence unchanged. |
| Head / checkpoint | G2 criterion expected `d2e4f7a1b903`. | D1 confirms `b5c100000001` current head and `d2e4f7a1b903` historical checkpoint. | G2-01 remains FAIL until criterion updated. |
| D2 acceptance | G2 report text says expected policy set not owner-accepted; other lines say D2 approved. | Counts approved under D2, but G2-02/G2-03 dispositions remain FAIL pending expected-set text update. | No G2 closure inferred. |
| OD-5 | `BREC` says BLOCKED. | `G2R`/`G2IDX` record owner approval for evidence collection only. | Older wording preserved historically; implementation and ANCHOR-6 not authorized. |
| OD-16 subject conflict | `BREC:58` records OD-16 as an integrity anchor key/custody residual. | `O9O:41` records OD-16 as FORCE RLS adoption / G2-Stage-5 equivalence. | Both meanings are preserved as a subject conflict; neither is merged into the other and no decision is inferred. |
| ANCHOR-2 | `O9O`/`U09U` say needs owner decision. | `BREC`/`BVER` import explicit approval with nine conditions. | Approved narrow decision; no implementation authorization. |
| Audit inventory | “27 call sites”. | 22 direct plus 3 wrapper calls = 25 application operations. | Earlier count rejected. |
| TTL | Single 15-minute TTL. | User/public 15 minutes; clinic context at most 5 minutes. | Earlier references superseded. |
| Physical context cleanup | “TTL removes rows” / “TTL fallback removes abandoned contexts safely”. | Logical-expiry-only; no sweeper; physical persistence possible. | Scenario 43 must not assert physical removal. |
| Public-write Alternative A | Literal DB predicate would deny staff. | `STAFF OR PUBLIC` union in N-04. | Literal wording superseded; A/B still unselected. |
| `guard_user_security_columns()` | `PER` called it SECURITY DEFINER and suggested re-owning. | `RES`/`PLAN`: SECURITY INVOKER; owner change has no benefit; keep invoker and PUBLIC revoked. | Later resolution authoritative. |
| R-01 policy scope | Initial suggestion to change four trusted policies. | Change only two `users` policies; keep auth policies unchanged. | Privilege expansion avoided. |
| CP IDs | CP-2/3/4 have different meanings in plan §5 and §11. | Preserve both definitions with section context. | Ambiguity recorded, not silently merged. |
| F-11 severity | Summary table counted it as Medium. | Finding register and re-review establish High. | High severity preserved. |
| G2 runbook versus executed report | Runbook draft says not executed and OD-5 not satisfied. | G2 report records executed baseline under approved OD-5. | Executed report supersedes draft status only for evidence collection. |

---

## I. Source-document index

All documents below were inspected during this consolidation. The alias map in §1.2 is incorporated here by reference.

| Source set | Documents | Role / authority |
|---|---|---|
| Stage-0 and metadata baseline | `S0`, `S0F`, `RES`, `PER`, `G2RUN`, `G2R`, `G2IDX` | Read-only evidence and corrected facts. Authoritative for head/count/RLS corrections; `G2R` is authoritative for G2 dispositions. |
| Original Stage-1 plan and review chain | `PLAN`, `IR`, `COR`, `REREV`, `RADD`, `FRR`, `FADD`, `FINREV`, `PCFR` | Design evolution from original rejection through R/N/T/B findings. Later documents supersede earlier correction wording where noted. |
| V-series correction and validation chain | `V01C`, `V01V`, `V24C`, `V24V`, `V510C`, `V510V`, `V1113C`, `V1113V`, `VA01C`, `VA01V` | Authoritative for V-01–V-13/A-01. Latest overall validation is `VA01V` with explicit consolidation-only caveat. |
| Owner decision records | `BREC`, `BVER`, `U09U`, `O9O`, `P9J`, `P9P`, `P9PA`, `OWD` | Original independent IR-01–IR-13 register plus authoritative owner-record status and preserved legacy decisions. `BREC`/`BVER` are latest for ANCHOR and O10/O12 status. `OWD` records the owner-confirmed 2026-11-26 policy wording supplied in session; no standalone project file was located. |
| Evidence artifacts | `var/evidence/o12-stage0-2026-11-25/S-00_identity.txt` through `S-16_definer_legacy_def.txt`; `var/evidence/g2-baseline-2026-11-25/E-00_identity.txt` through `E-12_auth_platform_grants.txt`; `G2IDX` | Executed read-only catalog/function evidence with hashes and timestamps. Not implementation or scenario evidence. |

---

## J. Change-control and authorization statement

1. **Scope of this operation.** This revision consolidates the owner-confirmed decisions into `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` and retains the V11-R1 update copy only as historical reference material. No earlier O12 evidence file, application source, test, migration, database object, role, grant, RLS policy, SECURITY DEFINER function or security configuration was modified.

2. **Prohibited actions not performed.** No production database access; no DDL or DML; no migration or schema change; no role, grant, privilege, policy or SECURITY DEFINER change; no application or test change; no implementation or cutover; no test execution; no commit, push or deployment.

3. **No implied approval.** No approval is inferred from D1, D2, D5, D7, OD-5, ANCHOR-2, engineering recommendations, inferred owner mappings, imports, documentation corrections, read-only evidence collection, or any prior decision with narrower scope.

4. **G2 remains open.** The explicit evidence and acceptance requirements in section F are unsatisfied. G2 dispositions remain 0 PASS, 3 FAIL, 3 PARTIAL, 1 BLOCKED, 13 NOT RUN (`G2R:100`).

5. **O12 remains unresolved.** D3 final resolution and D4 suspended-clinic semantics remain pending. V-11 owner policy is confirmed, but V-11 technical closure, A-01 enforcement and dependent architecture work remain open. Scenario 72c harness design is approved; execution remains blocked pending separate authorization.

6. **Implementation remains unauthorized.** No state in this register grants implementation authority. A separate, explicit, scoped owner authorization is required after architecture and owner decisions are resolved.

7. **Final disposition.** This register is an authoritative **design-consolidation artifact only**. It records state 1. It does not record state 2 or state 3.

---

**End of register. V-11/A01-1/F15-1 policy and 72C-1 design decisions recorded; V-11 technical closure, A-01 enforcement and 72c execution remain open or blocked. O12 unresolved. G2 open. O12 implementation unauthorized.**









---

## 2026-12-25 Owner Decision Addendum — CF-OWNER-DECISION-2026-12-25-01

**Date recorded:** 2026-12-25
**Source/provenance:** Project Owner decision communicated in ChatGPT on 25 December 2026; transcribed into this register as an append-only addendum (existing register content preserved unchanged).
**Standalone record:** `docs/security/CF_OWNER_DECISION_2026-12-25_01.md`

### Decisions recorded

| Decision | Status | Scope / boundary |
|---|---|---|
| OWN-11 | APPROVED | Security gate closure rules: gate CLOSED only after approved implementation complete + required tests executed + acceptance criteria passed + evidence recorded/reviewed + no unresolved blocking finding in scope. Implementation completion alone is not verification. |
| OWN-02 | APPROVED | Authoritative G2 expected evidence set and explicit acceptance criteria approved (objective PASS/FAIL/PARTIAL/BLOCKED; cross-tenant isolation; unauthorized read/write prevention; logs/timestamps/artifacts preserved; missing evidence is not PASS). Does not close G2. |
| OWN-01 | APPROVED — BOUNDED SCOPE | Local disposable PostgreSQL DB rehearsal authorized for approved O12 trusted-context cutover only: approved O12 migration changes; minimal app wiring for trusted-context authority; removal of legacy GUC-based policy dependence within approved inventory; explicitly approved EXECUTE grants/revocations; migration/rollback/security verification. No production DB, no FORCE RLS unless separately authorized, no unrelated refactor/feature, no unauthorized schema/role/grant/policy changes, no gate closure. |
| OWN-03 | APPROVED — DISPOSABLE ENVIRONMENT ONLY | Complete approved G2 verification scope authorized against reconciled disposable PostgreSQL environment; preserve results/failure evidence; include negative cross-tenant and forged-context testing; record deviations/unresolved findings; no production data/control modification. G2 closure requires separate evidence review under OWN-11. |

### Combined boundary (recorded)

- Jointly authorize preparation for and execution of the bounded O12 rehearsal and associated authorized G2 verification.
- Do **NOT** authorize: production deployment; production DB migrations; full WP1 implementation; D7 production/HA implementation; unapproved O12 architectural changes; automatic closure of O12/G1/G2; feature expansion; commit/push without separate instruction.

### Authorization/status effect (narrow)

- This addendum **supersedes only** the prior blanket "no implementation authorization" statement for the **bounded disposable O12 rehearsal + disposable G2 verification** described above.
- **O12 remains UNRESOLVED. G2 remains OPEN. G1 remains not closed. WP1/D7 remain unproven/not authorized for production.**
- **Implementation must not begin until remaining mandatory O12 prerequisites are reconciled against the authoritative decision register.** Unresolved prerequisites before corresponding slice implementation include (non-exhaustive, per register): D3 final O12 resolution boundaries for non-rehearsal scope, D4 suspended-clinic semantics, V-06/F15 trusted-actor cutover, A-01 enforcement form/mismatch mapping/rejection audit, V-11 technical closure, N-02/N-04/R-05 rollout/public-path decisions as applicable, F-09/F-11 risk acceptance, and any slice-specific prerequisite in this register.

### Evidence/provenance

- Chat decision record: CF-OWNER-DECISION-2026-12-25-01 (25 December 2026, Project Owner, ChatGPT).
- This entry is documentation-only; no tests run; no DB accessed; no gate closed.
