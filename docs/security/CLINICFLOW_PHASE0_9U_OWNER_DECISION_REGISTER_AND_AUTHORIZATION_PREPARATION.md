# ClinicFlow — Phase 0.9U: Consolidated Owner Decision Register & Authorization Preparation

**Phase type:** Documentation-only; owner decision preparation  
**Previous phase:** 0.9T  
**Date:** 2026-11-14

**Preserved product/security posture:** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`

---

## 1. Executive summary

Phase 0.9U prepares one consolidated, evidence-backed owner decision register covering all 24 unresolved
decisions identified in the corrected Phase 0.9R-A security decision package.

The register consolidates the corrected Phase 0.9R-A package, the Phase 0.9S independent review, and the Phase 0.9T
documentation corrections and revalidation.

Purpose: enable the project owner to make informed decisions before security remediation begins.

This phase does NOT authorize implementation, database changes, security remediation, or production activity.

## 2. Repository baseline

- Branch: `main`.
- HEAD: `6bb269f89923868b0564595c143c7f6b0c731d8d`.
- Migration head from read-only evidence: `d2e4f7a1b903`.
- Corrected Phase 0.9R-A package: `docs/security/CLINICFLOW_PHASE0_9R_A_COMPLETED_SECURITY_DECISION_PACKAGE.md`.
- Phase 0.9S report: `docs/security/CLINICFLOW_PHASE0_9S_INDEPENDENT_CONSOLIDATED_PACKAGE_REVIEW.md`.
- Phase 0.9T report: `docs/security/CLINICFLOW_PHASE0_9T_DOCUMENTATION_CORRECTIONS_AND_REVALIDATION.md`.

## 3. Scope and authorization boundary

### 3.1 Authorized

- Inspect the current repository and Git state.
- Read the Phase 0.9R-A corrected package, Phase 0.9S review, Phase 0.9T report and referenced source evidence.
- Create one new Phase 0.9U owner decision register and authorization preparation document.

### 3.2 Not authorized

- Modifying application source code.
- Modifying migrations, tests, configuration or environment files.
- Performing database operations.
- Enabling or changing RLS/FORCE RLS.
- Executing security remediation.
- Performing controlled evidence exercises.
- Authorizing OD-5.
- Recording owner approvals.
- Starting Phase 1.
- Modifying any existing document.
- Performing Git add, commit, push, reset, checkout, stash or cleanup.

## 4. All 24 detailed decisions

### 4.1 Security anchors

#### ANCHOR-1 — Integrity anchor mechanism

1. Decision ID: ANCHOR-1.
2. Decision title: Integrity anchor mechanism.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Section 4.1, Section 5.1, Section 7, Section 8.1, Section 9.1, Section 10; Phase 0.9J design remediation §5.4; Phase 0.9J independent review §5.
5. Security or business problem being addressed: tamper evidence for the audit/evidence chain.
6. Why the decision is necessary: critical findings (AF-14, IR-01, IR-03) keep the evidence chain open.
7. Recommended option: hybrid (D) with append-only fallback (A); owner selection required.
8. Alternative options: A append-only store; B detached signature; C timestamp log; D hybrid.
9. Advantages and disadvantages of each option: A tamper-evidence by construction; B external non-repudiation; C limited per-record evidence; D strongest, higher complexity.
10. Security consequences: weakened tamper evidence if mis-selected.
11. Operational and maintenance consequences: store/signer/retention operational burden.
12. Dependencies on other decisions: ANCHOR-2 through ANCHOR-7.
13. Technical evidence currently available: design remediation §5.4; source evidence; no live verification.
14. Missing technical evidence: anchor mechanism selection, key custody, store, retention, verifier identity.
15. Implementation implications: evidence phase, OD-5, F10 verifier.
16. Verification requirements: independent verification evidence.
17. What could go wrong if deferred: evidence chain cannot close soundly.
18. Exact owner question: Which integrity anchor mechanism should ClinicFlow adopt?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: written owner selection with rationale.

#### ANCHOR-2 — Signing key identity and custody

1. Decision ID: ANCHOR-2.
2. Decision title: Signing key identity and custody.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.1, 5.1, 7, 8.1, 9.1, 10; Phase 0.9J design remediation §5.4.
5. Security or business problem being addressed: authenticity of signed evidence artifacts.
6. Why the decision is necessary: prerequisite for tamper evidence beyond append-only store.
7. Recommended option: defer; prefer external signer or HSM-backed owner key.
8. Alternative options: owner-managed key; external signer; multi-party custody.
9. Advantages and disadvantages: authenticity vs. custody tradeoffs.
10. Security consequences: authenticity risk if custody is weak.
11. Operational and maintenance consequences: key rotation/custody operations.
12. Dependencies: ANCHOR-1, ANCHOR-3, ANCHOR-4.
13. Technical evidence currently available: design remediation §5.4; missing key custody details.
14. Missing technical evidence: key custody details.
15. Implementation implications: signing workflow.
16. Verification requirements: independent verification.
17. What could go wrong if deferred: authenticity risk.
18. Exact owner question: How should the signing key be held?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: key custody decision record.

#### ANCHOR-3 — External service or controlled store

1. Decision ID: ANCHOR-3.
2. Decision title: External service or controlled store.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.1, 5.1, 7, 8.1, 9.1, 10; Phase 0.9J design remediation §5.4.
5. Security or business problem being addressed: tamper-evidence store control.
6. Why the decision is necessary: evidence integrity source.
7. Recommended option: defer; prefer owner-controlled or hybrid.
8. Alternative options: owner store; third-party service; hybrid.
9. Advantages and disadvantages: control vs. third-party reliance.
10. Security consequences: tamper-evidence source risk.
11. Operational and maintenance consequences: service dependency.
12. Dependencies: ANCHOR-1, ANCHOR-2, ANCHOR-4.
13. Technical evidence currently available: design remediation §5.4; missing service selection.
14. Missing technical evidence: service selection.
15. Implementation implications: store integration.
16. Verification requirements: independent verification.
17. What could go wrong if deferred: tamper source risk.
18. Exact owner question: Which tamper-evidence store should be used?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: service selection decision.

#### ANCHOR-4 — Retention period

1. Decision ID: ANCHOR-4.
2. Decision title: Retention period.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.1, 5.1, 7, 8.1, 9.1, 10; Phase 0.9J design remediation §5.4.
5. Security or business problem being addressed: evidence lifecycle.
6. Why the decision is necessary: retention policy.
7. Recommended option: defer; owner policy required.
8. Alternative options: owner range; fixed policy.
9. Advantages and disadvantages: policy flexibility vs. rigidity.
10. Security consequences: lifecycle risk.
11. Operational and maintenance consequences: retention operations.
12. Dependencies: ANCHOR-1 through ANCHOR-3.
13. Technical evidence currently available: design remediation §5.4; missing retention policy.
14. Missing technical evidence: retention policy.
15. Implementation implications: retention implementation.
16. Verification requirements: independent verification.
17. What could go wrong if deferred: lifecycle risk.
18. Exact owner question: What retention period applies?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: retention policy decision.

#### ANCHOR-5 — Verifier identity and independence acceptance

1. Decision ID: ANCHOR-5.
2. Decision title: Verifier identity and independence acceptance.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.1, 5.1, 7, 8.1, 9.1, 10; Phase 0.9J design remediation §5.2–5.3.
5. Security or business problem being addressed: verifier independence for critical evidence.
6. Why the decision is necessary: independence acceptance.
7. Recommended option: defer; independent verifier posture preferred.
8. Alternative options: internal; external.
9. Advantages and disadvantages: independence vs. operational capability.
10. Security consequences: credibility risk.
11. Operational and maintenance consequences: verifier operations.
12. Dependencies: ANCHOR-2, ANCHOR-6.
13. Technical evidence currently available: design remediation §5.2–5.3; missing verifier acceptance record.
14. Missing technical evidence: verifier acceptance record.
15. Implementation implications: verifier integration.
16. Verification requirements: independent verification.
17. What could go wrong if deferred: credibility risk.
18. Exact owner question: Which verifier identity is accepted?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: verifier acceptance record.

#### ANCHOR-6 — Read-only verification role and comparison grant

1. Decision ID: ANCHOR-6.
2. Decision title: Read-only verification role and comparison grant.
3. Current status: `NEEDS OWNER DECISION`; controlled exercise BLOCKED by OD-5.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.1, 5.1, 7, 8.1, 9.1, 10; Phase 0.9J design remediation §5.2–5.3; Phase 0.9J independent review §5; OD-5.
5. Security or business problem being addressed: least-privilege evidence verification.
6. Why the decision is necessary: read-only grant requires authorized controlled exercise.
7. Recommended option: defer pending OD-5 closure; dedicated read-only role preferred where approved.
8. Alternative options: dedicated role; reuse runtime role with comparison grant.
9. Advantages and disadvantages: least privilege vs. operational simplicity.
10. Security consequences: least-privilege risk.
11. Operational and maintenance consequences: grant operations.
12. Dependencies: OD-5, ANCHOR-1.
13. Technical evidence currently available: design remediation §5.2–5.3; OD-5 blocked.
14. Missing technical evidence: controlled evidence exercise outcome.
15. Implementation implications: verification role grant.
16. Verification requirements: independent verification.
17. What could go wrong if deferred: least-privilege risk.
18. Exact owner question: Approve the read-only verification grant?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: read-only grant acceptance.

#### ANCHOR-7 — Keyed fingerprint mode

1. Decision ID: ANCHOR-7.
2. Decision title: Keyed fingerprint mode.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.1, 5.1, 7, 8.1, 9.1, 10; Phase 0.9J design remediation §5.2.
5. Security or business problem being addressed: fingerprint capability protection.
6. Why the decision is necessary: evidence fingerprint security.
7. Recommended option: defer; prefer keyed hash where key custody permits.
8. Alternative options: plain hash; keyed hash (HMAC).
9. Advantages and disadvantages: capability protection vs. complexity.
10. Security consequences: capability risk.
11. Operational and maintenance consequences: key management.
12. Dependencies: ANCHOR-2, ANCHOR-5.
13. Technical evidence currently available: design remediation §5.2; missing keyed-mode decision.
14. Missing technical evidence: keyed-mode decision.
15. Implementation implications: fingerprint implementation.
16. Verification requirements: independent verification.
17. What could go wrong if deferred: capability risk.
18. Exact owner question: Which keyed fingerprint mode should be used?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: keyed-mode decision record.

### 4.2 Owner decisions

#### OD-1 — Public principal and database public URL scope

1. Decision ID: OD-1.
2. Decision title: Public principal and database public URL scope.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §4.4; Phase 0.9J independent review §5.
5. Security or business problem being addressed: public booking boundary.
6. Why the decision is necessary: public data exposure risk.
7. Recommended option: zero-grant public principal with separate DSN.
8. Alternative options: zero-grant; broad grant; broker.
9. Advantages and disadvantages: least exposure vs. complexity.
10. Security consequences: public boundary risk.
11. Operational and maintenance consequences: secret-store/ops.
12. Dependencies: design remediation §4.4; OD-9; OD-16.
13. Technical evidence currently available: design remediation §4.4; missing public principal approval.
14. Missing technical evidence: public principal approval; DSN/secret-store decision.
15. Implementation implications: public principal migration.
16. Verification requirements: acceptance tests.
17. What could go wrong if deferred: public risk.
18. Exact owner question: Approve the zero-grant public principal and separate DSN?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: public principal approval.

#### OD-4 — Notification delivery path

1. Decision ID: OD-4.
2. Decision title: Notification delivery path.
3. Current status: Open — owner decision required.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §18; Phase 0.9P audit AF-14.
5. Security or business problem being addressed: delivery without raw token exposure.
6. Why the decision is necessary: AF-14 open.
7. Recommended option: defer pending AF-14 redaction.
8. Alternative options: retain; redesign; redact.
9. Advantages and disadvantages: delivery vs. redaction priority.
10. Security consequences: token exposure risk.
11. Operational and maintenance consequences: delivery ops.
12. Dependencies: AF-14.
13. Technical evidence currently available: AF-14 source findings.
14. Missing technical evidence: delivery decision.
15. Implementation implications: notification delivery design.
16. Verification requirements: acceptance tests.
17. What could go wrong if deferred: token exposure persists.
18. Exact owner question: How should notification delivery be handled?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: delivery decision.

#### OD-5 — Controlled evidence-exercise authorization

1. Decision ID: OD-5.
2. Decision title: Controlled evidence-exercise authorization.
3. Current status: `BLOCKED`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7, 8.1, 9.2; Phase 0.9J design remediation; Phase 0.9P audit; Phase 0.9S review.
5. Security or business problem being addressed: controlled live evidence exercise.
6. Why the decision is necessary: OD-5 prerequisite for ANCHOR-6 and evidence closure.
7. Recommended option: do not authorize while design defects open.
8. Alternative options: authorize; decline.
9. Advantages and disadvantages: evidence closure vs. premature authorization.
10. Security consequences: evidence risk.
11. Operational and maintenance consequences: exercise ops.
12. Dependencies: ANCHOR-6.
13. Technical evidence currently available: critical findings open.
14. Missing technical evidence: design defect closure, OD-5 authorization.
15. Implementation implications: exercise execution.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: evidence cannot close.
18. Exact owner question: Should the controlled evidence exercise be authorized?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER); warning: response does not override blocking prerequisites or authorize exercise.
20. Required approval evidence: formal OD-5 authorization, execution, collection, verification, acceptance.

#### OD-7 — Supplemental controls

1. Decision ID: OD-7.
2. Decision title: Supplemental controls (rate limits / shared store / CAPTCHA).
3. Current status: Open — owner decision required.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §18.
5. Security or business problem being addressed: abuse mitigation.
6. Why the decision is necessary: abuse risk.
7. Recommended option: defer; design posture required.
8. Alternative options: rate limit; shared store; CAPTCHA.
9. Advantages and disadvantages: abuse control vs. design dependency.
10. Security consequences: abuse risk.
11. Operational and maintenance consequences: ops.
12. Dependencies: design remediation §18.
13. Technical evidence currently available: design remediation §18; missing supplemental design.
14. Missing technical evidence: supplemental design posture.
15. Implementation implications: supplemental controls.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: abuse risk.
18. Exact owner question: Which supplemental controls apply?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: decision record.

#### OD-8 — Pooling mode

1. Decision ID: OD-8.
2. Decision title: Pooling mode.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation; independent gate OP-1.
5. Security or business problem being addressed: transaction/isolation safety.
6. Why the decision is necessary: pooling posture.
7. Recommended option: defer; direct pooling preferred.
8. Alternative options: direct; session.
9. Advantages and disadvantages: isolation vs. ops.
10. Security consequences: transaction risk.
11. Operational and maintenance consequences: pooling ops.
12. Dependencies: design remediation; gate OP-1.
13. Technical evidence currently available: design remediation; missing probe evidence.
14. Missing technical evidence: pooling decision/probe.
15. Implementation implications: pooling change.
16. Verification requirements: probe.
17. What could go wrong if deferred: transaction risk.
18. Exact owner question: Which pooling mode?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: pooling decision.

#### OD-9 — Per-role DSNs / no fallback

1. Decision ID: OD-9.
2. Decision title: Per-role DSNs and secret-store entries; no fallback.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation; independent gate OP-3.
5. Security or business problem being addressed: credential separation.
6. Why the decision is necessary: credential risk.
7. Recommended option: per-role DSNs with no fallback.
8. Alternative options: per-role; fallback.
9. Advantages and disadvantages: separation vs. fallback convenience.
10. Security consequences: credential risk.
11. Operational and maintenance consequences: secret-store ops.
12. Dependencies: design remediation; gate OP-3.
13. Technical evidence currently available: design remediation; missing credential approval.
14. Missing technical evidence: per-role credential approval.
15. Implementation implications: credential topology.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: credential risk.
18. Exact owner question: Approve per-role credential topology?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: credential approval.

#### OD-10 — Auth-lifecycle scope: full surface

1. Decision ID: OD-10.
2. Decision title: Auth-lifecycle scope: full surface.
3. Current status: Open — owner decision required; design remediation supersedes OD-3.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §18; Phase 0.9J independent review.
5. Security or business problem being addressed: proof coverage for reset/verify/F7/F9.
6. Why the decision is necessary: critical open IR-01, IR-04, IR-05, IR-06.
7. Recommended option: defer; full surface recommended.
8. Alternative options: full; partial.
9. Advantages and disadvantages: coverage vs. scope.
10. Security consequences: proof coverage risk.
11. Operational and maintenance consequences: auth ops.
12. Dependencies: design remediation §18; superseded OD-3.
13. Technical evidence currently available: design remediation §18; source divergence.
14. Missing technical evidence: auth surface approval; design implementation.
15. Implementation implications: F2/F7/F8/F9 lifecycle.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: proof coverage gaps.
18. Exact owner question: Decide the full auth surface?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: auth surface approval.

#### OD-11 — Branch ambiguity

1. Decision ID: OD-11.
2. Decision title: Branch ambiguity.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §1880–1885; AF-19.
5. Security or business problem being addressed: branch attribution for public bookings.
6. Why the decision is necessary: booking risk.
7. Recommended option: constrain branch handling.
8. Alternative options: add branch_id; constrain branch.
9. Advantages and disadvantages: attribution vs. design change.
10. Security consequences: booking risk.
11. Operational and maintenance consequences: booking ops.
12. Dependencies: design remediation §1880–1885; AF-19.
13. Technical evidence currently available: design remediation §1880–1885; missing branch decision.
14. Missing technical evidence: branch decision.
15. Implementation implications: branch handling.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: ambiguity risk.
18. Exact owner question: How should branch ambiguity be handled?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: branch decision.

#### OD-12 — Automatic patient verification / attachment

1. Decision ID: OD-12.
2. Decision title: Automatic patient verification / attachment.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §655; AF-20.
5. Security or business problem being addressed: unverified context attachment.
6. Why the decision is necessary: privacy risk.
7. Recommended option: defer; verify-before-attach preferred.
8. Alternative options: verify-before-attach; attach+audit.
9. Advantages and disadvantages: privacy vs. audit.
10. Security consequences: privacy risk.
11. Operational and maintenance consequences: attach ops.
12. Dependencies: design remediation §655; AF-20.
13. Technical evidence currently available: design remediation §655; missing attach-or-verify decision.
14. Missing technical evidence: attach-or-verify decision.
15. Implementation implications: F22 write algebra interaction.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: pollution risk.
18. Exact owner question: Decide verification-before-attach policy?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: attach-or-verify decision.

#### OD-13 — Legacy token invalidation at cutover

1. Decision ID: OD-13.
2. Decision title: Legacy reset/verification token invalidation at cutover.
3. Current status: `NEEDS OWNER DECISION`; O8 recorded APPROVE + REVOKE ALL.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §1189; AF-22; O8.
5. Security or business problem being addressed: legacy token risk.
6. Why the decision is necessary: token invalidation.
7. Recommended option: invalidate at cutover.
8. Alternative options: invalidate; retain.
9. Advantages and disadvantages: invalidation vs. compatibility.
10. Security consequences: token risk.
11. Operational and maintenance consequences: cutover ops.
12. Dependencies: design remediation §1189; AF-22; O8.
13. Technical evidence currently available: O8 approval recorded APPROVE + REVOKE ALL; design remediation §1189.
14. Missing technical evidence: token invalidation decision.
15. Implementation implications: legacy token revocation.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: token risk.
18. Exact owner question: Decide legacy token invalidation?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: token invalidation decision.

#### OD-14 — F7 old-context-proof hardening

1. Decision ID: OD-14.
2. Decision title: F7 old-context-proof hardening.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §512; AF-24; IR-04.
5. Security or business problem being addressed: session-theft risk.
6. Why the decision is necessary: F7 hardening.
7. Recommended option: defer; require old proof preferred.
8. Alternative options: require; opt-in.
9. Advantages and disadvantages: hardening vs. compatibility.
10. Security consequences: session-theft risk.
11. Operational and maintenance consequences: auth ops.
12. Dependencies: design remediation §512; AF-24; IR-04.
13. Technical evidence currently available: design remediation §512; source divergence.
14. Missing technical evidence: proof-hardening decision.
15. Implementation implications: F7 contract.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: session-theft risk.
18. Exact owner question: Should F7 require the old context proof?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: proof-hardening decision.

#### OD-15 — Registration verification and anti-enumeration policy

1. Decision ID: OD-15.
2. Decision title: Registration verification and anti-enumeration policy.
3. Current status: `NEEDS OWNER DECISION`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §1408–1445; AF-23.
5. Security or business problem being addressed: account integrity / enumeration.
6. Why the decision is necessary: account risk.
7. Recommended option: defer; verify-before-login preferred.
8. Alternative options: verify-before-login; retain.
9. Advantages and disadvantages: verification vs. current posture.
10. Security consequences: account-integrity risk.
11. Operational and maintenance consequences: verification ops.
12. Dependencies: design remediation §1408–1445; AF-23.
13. Technical evidence currently available: design remediation §1408–1445; missing verification decision.
14. Missing technical evidence: verification/anti-enumeration decision.
15. Implementation implications: registration/login.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: account risk.
18. Exact owner question: Decide verification and anti-enumeration posture?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: verification decision.

#### OD-16 — FORCE RLS adoption / G2-Stage-5 equivalence

1. Decision ID: OD-16.
2. Decision title: FORCE RLS adoption / G2-Stage-5 equivalence.
3. Current status: `NEEDS OWNER DECISION`; O11 approved deferral.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §1885; Phase 0.9S review; independent gate.
5. Security or business problem being addressed: owner-bypass / isolation posture.
6. Why the decision is necessary: RLS posture decision.
7. Recommended option: defer FORCE RLS; adopt after equivalence.
8. Alternative options: defer; adopt later; immediate conditional.
9. Advantages and disadvantages: isolation vs. adoption risk.
10. Security consequences: owner-bypass risk.
11. Operational and maintenance consequences: RLS ops.
12. Dependencies: O11; design remediation §1885; independent gate.
13. Technical evidence currently available: O11 deferral; design remediation §1885; G2-Stage-5 equivalence pending.
14. Missing technical evidence: equivalence evidence.
15. Implementation implications: FORCE RLS adoption.
16. Verification requirements: equivalence evidence.
17. What could go wrong if deferred: owner-bypass risk.
18. Exact owner question: Decide FORCE RLS adoption?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: equivalence decision.

#### OD-17 — Worker credential topology

1. Decision ID: OD-17.
2. Decision title: Worker credential topology.
3. Current status: Open — owner decision required; AF-15 open.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §1594–1606; AF-15.
5. Security or business problem being addressed: worker context/credential boundary.
6. Why the decision is necessary: worker security risk.
7. Recommended option: defer; dedicated worker credential preferred.
8. Alternative options: dedicated; reuse.
9. Advantages and disadvantages: isolation vs. ops.
10. Security consequences: worker risk.
11. Operational and maintenance consequences: worker ops.
12. Dependencies: design remediation §1594–1606; AF-15.
13. Technical evidence currently available: design remediation §1594–1606; AF-15 open.
14. Missing technical evidence: worker decision.
15. Implementation implications: worker context.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: worker risk.
18. Exact owner question: Decide worker credential topology?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: worker decision.

#### OD-18 — Auth-email delivery

1. Decision ID: OD-18.
2. Decision title: Auth-email delivery.
3. Current status: Open — owner decision required; AF-14/OD-4 dependencies.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.2, 5.2, 7; Phase 0.9J design remediation §18; AF-14.
5. Security or business problem being addressed: auth-email delivery without token exposure.
6. Why the decision is necessary: delivery risk.
7. Recommended option: defer pending redaction redesign.
8. Alternative options: retain; redesign.
9. Advantages and disadvantages: delivery vs. redesign.
10. Security consequences: delivery risk.
11. Operational and maintenance consequences: delivery ops.
12. Dependencies: design remediation §18; AF-14.
13. Technical evidence currently available: AF-14 findings.
14. Missing technical evidence: delivery decision.
15. Implementation implications: auth-email delivery.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: delivery risk.
18. Exact owner question: How should auth-email delivery be handled?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: delivery decision.

### 4.3 Conditional decisions

#### O10 — Supplemental gate condition

1. Decision ID: O10.
2. Decision title: Supplemental gate condition.
3. Current status: `PENDING`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.3, 5.3, 7; Phase 0.9J design remediation §18.
5. Security or business problem being addressed: abuse/gate posture.
6. Why the decision is necessary: pending evidence.
7. Recommended option: defer pending technical evidence.
8. Alternative options: rate limit; shared store; CAPTCHA; owner-directed.
9. Advantages and disadvantages: gate control vs. evidence dependency.
10. Security consequences: abuse risk.
11. Operational and maintenance consequences: gate ops.
12. Dependencies: design remediation §18; owner decisions.
13. Technical evidence currently available: design remediation; missing evidence.
14. Missing technical evidence: gate evidence.
15. Implementation implications: gate condition.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: gate risk.
18. Exact owner question: Which supplemental gate condition applies?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: decision record.

#### O12 — Remaining gate condition

1. Decision ID: O12.
2. Decision title: Remaining gate condition.
3. Current status: `PENDING`.
4. Exact source-document reference: Phase 0.9R-A package Sections 4.3, 5.3, 7; Phase 0.9J design remediation.
5. Security or business problem being addressed: release gate posture.
6. Why the decision is necessary: pending evidence.
7. Recommended option: defer pending technical evidence.
8. Alternative options: owner-directed condition.
9. Advantages and disadvantages: gate control vs. evidence dependency.
10. Security consequences: gate risk.
11. Operational and maintenance consequences: gate ops.
12. Dependencies: design remediation; owner decisions.
13. Technical evidence currently available: design remediation; missing evidence.
14. Missing technical evidence: gate evidence.
15. Implementation implications: gate condition.
16. Verification requirements: acceptance.
17. What could go wrong if deferred: gate risk.
18. Exact owner question: Which remaining gate condition applies?
19. Explicit owner response field: blank (APPROVE / REJECT / MODIFY / DEFER).
20. Required approval evidence: decision record.

## 5. Decision classification

| Decision ID | Classification |
|---|---|
| ANCHOR-1 | Owner decision required |
| ANCHOR-2 | Owner decision required |
| ANCHOR-3 | Owner decision required |
| ANCHOR-4 | Owner decision required |
| ANCHOR-5 | Owner decision required |
| ANCHOR-6 | Blocked pending prerequisite |
| ANCHOR-7 | Owner decision required |
| OD-1 | Owner decision required |
| OD-4 | Owner decision required |
| OD-5 | Blocked pending prerequisite |
| OD-7 | Owner decision required |
| OD-8 | Owner decision required |
| OD-9 | Owner decision required |
| OD-10 | Owner decision required |
| OD-11 | Owner decision required |
| OD-12 | Owner decision required |
| OD-13 | Owner decision required |
| OD-14 | Owner decision required |
| OD-15 | Owner decision required |
| OD-16 | Owner decision required |
| OD-17 | Owner decision required |
| OD-18 | Owner decision required |
| O10 | Conditional release gate |
| O12 | Conditional release gate |

## 6. Consolidated owner response sheet

Response fields remain blank; no owner decision is recorded.

| Decision ID | APPROVE | REJECT | MODIFY | DEFER | Rationale | Conditions | Date | Evidence/Reference | Authorization scope |
|---|---|---|---|---|---|---|---|---|---|
| ANCHOR-1 |  |  |  |  |  |  |  |  |  |
| ANCHOR-2 |  |  |  |  |  |  |  |  |  |
| ANCHOR-3 |  |  |  |  |  |  |  |  |  |
| ANCHOR-4 |  |  |  |  |  |  |  |  |  |
| ANCHOR-5 |  |  |  |  |  |  |  |  |  |
| ANCHOR-6 |  |  |  |  |  |  |  |  |  |
| ANCHOR-7 |  |  |  |  |  |  |  |  |  |
| OD-1 |  |  |  |  |  |  |  |  |  |
| OD-4 |  |  |  |  |  |  |  |  |  |
| OD-5 |  |  |  |  |  |  |  |  |  |
| OD-7 |  |  |  |  |  |  |  |  |  |
| OD-8 |  |  |  |  |  |  |  |  |  |
| OD-9 |  |  |  |  |  |  |  |  |  |
| OD-10 |  |  |  |  |  |  |  |  |  |
| OD-11 |  |  |  |  |  |  |  |  |  |
| OD-12 |  |  |  |  |  |  |  |  |  |
| OD-13 |  |  |  |  |  |  |  |  |  |
| OD-14 |  |  |  |  |  |  |  |  |  |
| OD-15 |  |  |  |  |  |  |  |  |  |
| OD-16 |  |  |  |  |  |  |  |  |  |
| OD-17 |  |  |  |  |  |  |  |  |  |
| OD-18 |  |  |  |  |  |  |  |  |  |
| O10 |  |  |  |  |  |  |  |  |  |
| O12 |  |  |  |  |  |  |  |  |  |

**OD-5 warning:** Recording a response for OD-5 does not override its blocking prerequisites or authorize the controlled evidence exercise.

## 7. Cross-decision dependency analysis

- OD-5 → ANCHOR-6; ANCHOR-6 → verifier independence capability; ANCHOR-5 → ANCHOR-2/ANCHOR-6.
- O11 → OD-16 (O11 FORCE RLS deferral; OD-16 adoption/equivalence).
- O2/O3 conditional approvals → design corrections verified but not implemented (D-03, D-06, D-07, D-09, D-12, D-13, D-14, D-15, D-16) and source posture checks (IR-05).
- O8 APPROVE + REVOKE ALL → OD-13 legacy token invalidation.
- OD-10 → F2/F7/F8 auth lifecycle design.
- OD-17 → AF-15 worker context.
- OD-18 → authentication-email delivery dependencies (AF-14/OD-4).
- F22, D-05, IR-08 → F22 write algebra and definer grants.
- AF-14 → notification outbox redaction.
- IR-01 → F9 contract.
- IR-04 → F7 contract.

Circular dependencies and unresolved prerequisite chains: OD-5/ANCHOR-6 chain blocked; design gaps D-05/D-08/D-10/D-11 unresolved constrain owner postures.

## 8. Explicitly preserve unresolved findings

- D-05, D-08, D-10, D-11.
- AF-14, AF-15, AF-18.
- IR-01 and IR-03.
- IR-04 through IR-08.
- N7 and N7a–N7o status.
- F-3 from Phase 0.9S/0.9T.
- Outstanding evidence requirements.

Do not mark any finding resolved merely because an owner decision is recorded.

## 9. Deliverables

Created exactly one new file:

`docs/security/CLINICFLOW_PHASE0_9U_OWNER_DECISION_REGISTER_AND_AUTHORIZATION_PREPARATION.md`

## 10. Strict authorization restrictions

Documentation only.

DO NOT:
- Modify application source code.
- Modify migrations, tests, configuration or environment files.
- Perform database operations.
- Enable or change RLS/FORCE RLS.
- Execute security remediation.
- Perform controlled evidence exercises.
- Authorize OD-5.
- Record owner approvals.
- Start Phase 1.
- Modify any existing document.
- Perform Git add, commit, push, reset, checkout, stash or cleanup.

## 11. Final validation

- Exactly 24 decisions represented.
- No resolved decisions incorrectly reopened.
- All recommendations supported by existing evidence.
- Owner response fields remain blank.
- Dependencies internally consistent.
- Existing documents unchanged.
- Pre-existing Git changes preserved.
- New report byte count, line count and SHA-256.
- Final Git status.

## 12. Final response

*See Phase 0.9U final response below.*

---

## Final response

- **Phase status:** COMPLETE (owner decision register and authorization preparation delivered; documentation only).
- **New document path:** `docs/security/CLINICFLOW_PHASE0_9U_OWNER_DECISION_REGISTER_AND_AUTHORIZATION_PREPARATION.md`.
- **Decision count:** 24 unresolved decisions covered (ANCHOR-1–7; OD-1, OD-4, OD-5, OD-7, OD-8, OD-9, OD-10, OD-11, OD-12, OD-13, OD-14, OD-15, OD-16, OD-17, OD-18; O10, O12).
- **Number ready for owner consideration:** 18 (decisions with owner-decision status/classification, excluding blocked OD-5 and pending gates O10/O12 which are conditional/pending).
- **Number blocked by missing evidence or prerequisites:** 2 (OD-5 blocked; ANCHOR-6 via OD-5).
- **Critical dependencies:** OD-5 → ANCHOR-6; O11 → OD-16; design gaps → owner postures.
- **Outstanding security findings:** D-05, D-08, D-10, D-11; AF-14, AF-15, AF-18; IR-01, IR-03; IR-04–IR-08; N7/N7a–N7o.
- **Integrity measurements:** new report byte count and line count and SHA-256: **39,907 bytes**; **760 lines**; SHA-256 **`7EA0FB11C09D03BE74B86C318CC412D6036635A940C610B0A7839FA2CC801E73`**.
- **Git state:** pre-existing STAGE4 modification preserved; new untracked deliverables preserved.
- **Actions not performed:** no source/migration/test/DB/prod/RLS/worker/deploy/Git actions; no owner approvals/OD-5/implementation/Phase 1.

---

*End of Phase 0.9U consolidated owner decision register and authorization preparation.*
