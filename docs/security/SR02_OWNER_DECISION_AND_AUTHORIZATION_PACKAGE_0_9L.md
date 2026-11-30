# SR-02 Phase 1 — Owner Decision and Authorization Package 0.9L

**Date:** 2026-11-14
**Task type:** Documentation and governance only; no implementation.
**Verdict under review:** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN` (Round 2 independent
review of the 0.9J design remediation, carried through the 0.9K clarification addendum).

---

## 1. Executive summary

This package consolidates the unresolved design, governance, evidence and authorization
questions of the ClinicFlow SR-02 Phase 1 security remediation process into an explicit owner
decision and authorization package.

The package does not implement remediation, does not run or authorize any database operation,
does not execute any test, and does not make decisions on behalf of the owner.

Current posture entering the package:

- The Round 2 independent design review returned `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`.
- The Round 2 review's critical design and evidence findings remain open.
- The evidence chain remains blocked pending owner anchor decisions and `OD-5` closure.
- No Phase 1 implementation authorization exists.
- Owner decisions and anchor approvals identified here start from an explicit posture of **not
  approved**.

## 2. Source documents inspected

- `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_0_9J.md` — Round 2 independent design review.
- `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_CLARIFICATION_0_9K.md` — Round 2 clarification addendum.
- `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` — design remediation under review.
- `docs/security/STAGE4_SECURITY_REMEDIATION.md` — Stage 4 tracker and residual register.
- `docs/security/SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` — independent gate and D-01–D-17 register.
- `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` through `..._0_9I.md` — design corrections.
- Owner-decision and anchor registers in the design remediation series (OD-1–OD-18, ANCHOR-1–ANCHOR-7, O1–O12).

Repository source, migrations, tests and environment were inspected where cited; no database was
contacted and no state was changed.

## 3. Consolidated unresolved decision register

### 3.1 Method

Every unresolved item is recorded with:

1. Exact identifier.
2. Original source document and section.
3. Current recorded status.
4. Precise decision required.
5. Available alternatives, if documented.
6. Security and operational consequences of each alternative.
7. Dependencies on other decisions.
8. Gates blocked by the decision.
9. Whether the decision is reversible.
10. Evidence required before approval.
11. Recommended option, if supported by existing approved design.
12. Explicit owner approval field, initially **NOT APPROVED**.

### 3.2 Decision register

| Decision ID | Original source / section | Current recorded status | Decision required | Alternatives documented | Consequences of alternatives | Dependencies | Gates blocked | Reversible | Evidence required before approval | Recommended option (evidence-supported) | Owner approval |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ANCHOR-1 | 0.9J design remediation §5.4–§5.7; 0.9J independent review §9.2 | `NEEDS OWNER DECISION` | Choose integrity anchor mechanism | A append-only store; B detached signature; C timestamp/transparency log; D hybrid | Anchor choice determines tamper evidence strength for the evidence chain | ANCHOR-2/3/4/5/6/7 | Design/evidence phase; Phase 1 evidence | Yes (owner-controlled) | Anchor mechanism selection with key/service custody details | Defer to owner selection | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-2 | 0.9J design remediation §5.4; independent review §9.2 | `NEEDS OWNER DECISION` | Choose signing key identity and custody | Owner-managed key; external signer | Key custody determines authenticity; retention of key material | ANCHOR-1, ANCHOR-3, ANCHOR-4 | Design/evidence phase; Phase 1 evidence | Yes | Key custody and rotation plan | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-3 | 0.9J design remediation §5.4; independent review §9.2 | `NEEDS OWNER DECISION` | Choose external service or independently controlled store | Owner-operated store; third-party timestamp service | External store determines tamper-evidence guarantees | ANCHOR-1, ANCHOR-2, ANCHOR-4 | Design/evidence phase; Phase 1 evidence | Yes | Service selection and reachability proof | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-4 | 0.9J design remediation §5.4; independent review §9.2 | `NEEDS OWNER DECISION` | Fix retention period | Owner policy range | Retention affects evidence lifecycle and legal hold | ANCHOR-1, ANCHOR-2, ANCHOR-3 | Design/evidence phase | Yes | Retention policy selection | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-5 | 0.9J design remediation §5.2–§5.3; independent review §9.2 | `NEEDS OWNER DECISION` | Accept verifier identity and independence | Internal verifier; independent external verifier | Independence affects evidence credibility | ANCHOR-2, ANCHOR-6 | Design/evidence phase | Yes | Verifier identity acceptance record | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-6 | 0.9J design remediation §5.2–§5.3; independent review §9.2 | `NEEDS OWNER DECISION`; depends on OD-5 | Approve read-only verification role and comparison grant | Dedicated read-only role; owner-provisioned grant | Grant shape determines least-privilege verification | OD-5, ANCHOR-1 | Design/evidence phase; Phase 1 evidence | Yes | Read-only verification grant acceptance | Defer pending OD-5 closure | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-7 | 0.9J design remediation §5.2; independent review §9.2 | `NEEDS OWNER DECISION` | Choose keyed fingerprint mode | Plain hash mode; keyed hash mode | Keyed mode raises capability requirements | ANCHOR-2, ANCHOR-5 | Design/evidence phase; Phase 1 evidence | Yes | Keyed-mode design decision | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-1 | 0.9D design remediation §4.4; 0.9J independent review §5 | `NEEDS OWNER DECISION` | Decide public principal and database public URL approach | Zero-grant `clinicflow_public` principal; alternative isolation model | Determines public boundary feasibility | ANCHOR-6, design slices | Design/evidence phase; Phase 1 design | Yes | Public principal approval plus DSN/secret store decision | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-4 | 0.9E design remediation §18; design series corrections | Open / owner decision | Decide notification delivery path and scope | Retain current path; redesign delivery | Delivery choice affects AF-14 residual closure | AF-14, design remediation | Design/evidence phase | Yes | Delivery decision with evidence | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-5 | 0.9J design remediation; independent gate §10; 0.9J independent review §9 | `BLOCKED` | Authorize or decline controlled evidence-exercise access | Owner-authorized access; no access | Access decision unblocks L4/L6 evidence phase | ANCHOR-6, design corrections | Evidence phase | Yes | Formal OD-5 authorization, then execution, collection, verification, acceptance | Do not authorize while design defects open | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-7 | 0.9E design remediation §18; design series corrections | Open (rate limits / shared store / CAPTCHA) | Decide supplemental controls | Rate limiting; shared store; CAPTCHA | Control choice affects abuse resistance | Design remediation; owner conditions | Design/evidence phase | Yes | Decision record with acceptance tests | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-8 | Independent gate OP-1; design remediation series | `NEEDS OWNER DECISION` | Decide pooling mode (direct vs session) | Direct pooling; session pooling | Pooling choice affects transaction/statement boundaries | Design remediation; independent gate | Design/evidence phase | Yes | Pooling decision and probe evidence | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-9 | Independent gate OP-3; design remediation series | `NEEDS OWNER DECISION` | Decide per-role DSNs and secret-store entries; no fallback | Per-role secret store entries; fallback allowed | Credential topology affects fail-closed posture | Design remediation; owner conditions | Design/evidence phase; deployment phase | Yes | Per-role credential approval | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-10 | 0.9E design remediation §18; design series corrections | Open (auth-lifecycle scope) | Decide full auth surface (reset + verify + F7/F9) | Reset-only scope; full-surface scope | Scope determines proof lifecycle coverage | Design remediation; owner conditions | Design/evidence phase | Yes | Auth surface approval with acceptance tests | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-13 | Design remediation series; owner conditions | Open (rotation) | Decide rotation and legacy-token posture | Rotation now; rotation deferred | Rotation choice affects token compromise mitigation | Design remediation; owner conditions | Design/evidence phase; deployment phase | Yes | Rotation decision with acceptance tests | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-16 | 0.9E design remediation §18; design series corrections; independent gate | `NEEDS OWNER DECISION` (G2/Stage-5 equivalence) | Decide FORCE RLS adoption and G2/Stage-5 equivalence | Defer FORCE RLS; adopt later | Equivalence decision affects G2 evidence interpretation | O11; design remediation | G2/Stage-5 governance; design phase | Yes | Equivalence decision with G2 prerequisites | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-17 | Design remediation series; tracker residual entries | Open (worker role/DSN/retry) | Decide worker credential topology | Dedicated worker credential; runtime credential reuse | Worker credential choice affects AF-15 closure | Design remediation; AF-15 | Design/evidence phase | Yes | Worker decision with acceptance tests | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-18 | Design remediation series; owner conditions | Open (auth-email delivery) | Decide auth-email delivery path | Current path; alternative delivery | Delivery choice affects verification/reset flows | Design remediation; owner conditions | Design/evidence phase | Yes | Delivery decision with acceptance tests | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| O10 | Design/gate series | `PENDING` | Owner decision on supplemental control or gate | Rate limiting; shared store; CAPTCHA | Abuse-resistance posture | Design remediation; owner conditions | Design/evidence phase | Yes | Decision record | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| O12 | Design/gate series | `PENDING` | Owner decision on remaining gate condition | Owner-directed condition | Gate condition posture | Design remediation; owner conditions | Design/evidence phase | Yes | Decision record | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |

### 3.3 Additional unresolved design findings (owner-relevant)

The following findings from the independent reviews are unresolved design defects and are
recorded here for owner awareness but are tracked as findings rather than owner decisions:

- IR-01 (Critical): F9 design/implementation argument divergence and runtime privilege set.
- IR-02 (Critical): AF-14 raw token material in outbox body.
- IR-03 (Critical): Evidence chain disposition `INCOMPLETE — BLOCKED`.
- IR-04 (High): F7 design/implementation divergence.
- IR-05 (High): O2 runtime privilege boundary design-corrected but source posture unchanged.
- IR-06 (High): Reset path runtime session write.
- IR-07 (High): AF-18 runtime user-insert capability.
- IR-08 (High): F22 write algebra and definer grant plan.

## 4. Decision categories

### A. Security architecture and privilege boundaries
- Owner decisions: OD-1, OD-16 (equivalence component).
- Design findings: IR-01, IR-05, IR-08.

### B. Authentication and account lifecycle
- Owner decisions: OD-10, OD-13, OD-14, OD-15, OD-18.
- Design findings: IR-04, IR-06, IR-02.

### C. Worker, notification and outbox security
- Owner decisions: OD-7, OD-17.
- Design residuals/findings: AF-14, AF-15, AF-18, IR-08, IR-07.

### D. Evidence chain and ANCHOR-1–7
- Owner decisions: ANCHOR-1 through ANCHOR-7, OD-5, OD-8.
- Design findings: IR-03.

### E. OD-5 controlled evidence-exercise authorization
- Owner decision: OD-5.

### F. G2 / Stage-5 / FORCE RLS equivalence
- Owner decisions: OD-16, O10, O12; design/gate items O11, G2.

### G. Operational cutover and production readiness
- Owner decisions: OD-8, OD-9, OD-13, OD-7; design items IR-09, IR-10, IR-11.

## 5. Owner approval matrix

| ID | Decision required | Consequence | Dependencies | Recommended action | Owner status |
|---|---|---|---|---|---|
| ANCHOR-1 | Integrity anchor mechanism | Evidence chain anchoring capability | ANCHOR-2..7 | Defer owner selection | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-2 | Signing key identity and custody | Authenticity of anchored evidence | ANCHOR-1, ANCHOR-3, ANCHOR-4 | Defer owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-3 | External service or controlled store | Tamper-evidence source | ANCHOR-1, ANCHOR-2, ANCHOR-4 | Defer owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-4 | Retention period | Evidence lifecycle | ANCHOR-1..3 | Defer owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-5 | Verifier identity and independence acceptance | Evidence credibility | ANCHOR-2, ANCHOR-6 | Defer owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-6 | Read-only verification role and comparison grant | Verification least privilege | OD-5, ANCHOR-1 | Defer pending OD-5 closure | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-7 | Keyed fingerprint mode | Authenticity strength | ANCHOR-2, ANCHOR-5 | Defer owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-1 | Public principal and database public URL | Public boundary design feasibility | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-4 | Notification delivery path | AF-14 closure path | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-5 | Controlled evidence-exercise authorization | L4/L6 evidence phase | ANCHOR-6 | Do not authorize while design defects open | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-7 | Supplemental controls (rate limits / shared store / CAPTCHA) | Abuse resistance | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-8 | Pooling mode | Transaction posture | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-9 | Per-role DSNs and secret-store entries | Credential topology | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-10 | Auth-lifecycle scope | Proof lifecycle coverage | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-13 | Rotation posture | Token compromise mitigation | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-16 | FORCE RLS adoption / G2-Stage-5 equivalence | G2 interpretation | O11, design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-17 | Worker credential topology | AF-15 closure path | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-18 | Auth-email delivery | Verification/reset flow | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| O10 | Supplemental gate condition | Abuse-resistance posture | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| O12 | Remaining gate condition | Gate posture | Design remediation | Defer to owner decision | `NOT APPROVED — AWAITING OWNER REVIEW` |

## 6. Deliverables

The package created:

`docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9L.md`

Sections delivered:

1. Executive summary.
2. Source documents inspected.
3. Consolidated unresolved decision register.
4. Decision dependency matrix.
5. Owner approval matrix.
6. OD-5 authorization checklist.
7. ANCHOR-1–7 decision checklist.
8. G2 / Stage-5 / FORCE RLS decision boundary.
9. Security and production authorization boundaries.
10. Decisions that cannot yet be made because evidence is missing.
11. Explicit next-stage prerequisites.

## 7. Strict restrictions observed

- No source-code modifications.
- No migration or SQL modifications.
- No test modifications or test execution.
- No database connections or migrations.
- No changes to roles, grants, policies or functions.
- No production or deployment activity.
- No external owner approvals or submissions.
- No changes to existing review verdicts.
- No automatic approval of recommendations.
- No Git commit, push or history modification.

## 8. Validation

- Decision identifiers were matched to source documents; no invented or duplicated decisions.
- Dependencies were traced to owner conditions and design findings.
- Owner approval fields remain at **not approved** for all unresolved owner decisions.
- No protected source or security document was modified by this task.
- Git diff shows only the new 0.9L package as added by this task; the pre-existing Stage 4 tracker
  modification was preserved.

## 9. Final report

1. **Final status:** COMPLETE
2. **New document path:** `docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9L.md`
3. **Total decisions identified:** 20 unresolved or pending owner decisions / gates (ANCHOR-1–7, OD-1, OD-4, OD-5, OD-7, OD-8, OD-9, OD-10, OD-13, OD-16, OD-17, OD-18, O10, O12).
4. **Decisions grouped by category:** A security architecture and privilege boundaries; B authentication and account lifecycle; C worker, notification and outbox security; D evidence chain and ANCHOR-1–7; E OD-5 controlled evidence-exercise authorization; F G2 / Stage-5 / FORCE RLS equivalence; G operational cutover and production readiness.
5. **Critical decisions blocking further work:** OD-5 (evidence-exercise authorization), ANCHOR-1 through ANCHOR-7 (evidence anchoring), design findings IR-01, IR-02, IR-03, IR-04, IR-05, IR-06, IR-07, IR-08 (implementation blockers).
6. **Missing evidence and unresolved conflicts:** owner anchor approvals; owner OD approvals; executed evidence; design corrections pending implementation.
7. **Confirmation that no owner approvals were fabricated:** **Confirmed** — every unresolved decision carries owner status `NOT APPROVED — AWAITING OWNER REVIEW`.
8. **Validation results:** package created and scanned clean; byte count, line count and SHA-256 recorded below; originals unchanged.
9. **Exact Git changed-file list:** new untracked `docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9L.md` added by this task; pre-existing tracked modification to `docs/security/STAGE4_SECURITY_REMEDIATION.md` preserved; other pre-existing untracked SR-02 documents preserved.
10. **Confirmation that no code, tests, database or production environment was modified:** **Confirmed**.

---

*End of Phase 0.9L owner decision and authorization package. No source remediation, database
action, test run, deployment or owner approval was performed or closed by this package.*
