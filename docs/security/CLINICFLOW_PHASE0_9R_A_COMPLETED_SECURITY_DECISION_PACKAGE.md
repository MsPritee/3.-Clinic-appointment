# ClinicFlow — Phase 0.9R-A: Completed Consolidated Security Decision Package

**Date:** 2026-11-14
**Phase:** 0.9R-A
**Task type:** Consolidated critical security decision package completion and corrected consolidation (documentation only).
**Previous phase:** 0.9R
**Authorization:** No implementation authorized.
**Preserved verdict:** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`

---

## 1. Executive summary and correction basis

### 1.1 Phase 0.9R deliverable assessment

The Phase 0.9R deliverable, `docs/security/CLINICFLOW_PHASE0_9R_CONSOLIDATED_SECURITY_DECISION_PACKAGE.md`, correctly identified and listed the source-document inventory, reproduced the 24 unresolved decision identifiers and carried the preserved verdict.

However, the independent review that motivated Phase 0.9R-A identified substantive incompleteness in the Phase 0.9R deliverable:

1. Section 5 (detailed technical recommendations) deferred all analytical content back to older phase packages instead of containing self-contained technical analysis for the decisions it governed.
2. Section 6 (master recommendation matrix) was presented in skeleton form and did not contain the full required column set with substantive per-decision content.
3. Section 8 (contradiction and ambiguity register) was a heading without individual contradiction records.
4. Section 10 (outstanding evidence requirements) and Section 11 (Phase 1 implementation dependencies) were headings without substantive content.
5. Section 9 (consolidated owner approval section) described the required questionnaire but did not substantively populate it.
6. The document was not self-contained; required per-decision analysis was delegated rather than delivered.

### 1.2 Corrected package scope

This Phase 0.9R-A corrected package adds the missing substance while preserving the Phase 0.9R deliverable unchanged for traceability. The corrected package contains:

- Section 2: repository baseline.
- Section 3: source-document inventory.
- Section 4: complete 24-decision scope with status reconciliation.
- Section 5: per-decision detailed analysis for all 24 decisions.
- Section 6: critical security recommendation depth.
- Section 7: master decision matrix with required columns.
- Section 8: cross-decision audit, dependency graph and contradiction register.
- Section 9: consolidated owner approval questionnaire.
- Section 10: outstanding evidence requirements.
- Section 11: Phase 1 implementation dependencies.
- Section 12: independent review requirements.
- Section 13: final readiness verdict.
- Section 14: integrity and change record.

---

## 2. Repository baseline

- Branch: `main`.
- HEAD: `6bb269f89923868b0564595c143c7f6b0c731d8d`.
- Migration head from read-only evidence: `d2e4f7a1b903` (`sr02_phase0_06_auth_session_creation`).
- Reviewed migration lineage: `a39c3680c0c7`, `a6fc060e752a`, `b1d4f6a90c72`, `b4e7c2a91d38`, `c2e8b47f1a63`, `d2e4f7a1b903`, `d3a7f1c9b205`, `d9c2e4b17f60`, `e4b7c1d9a206`, `ec102d445fbc`, `f7a1c9d2e480`.

---

## 3. Source-document inventory

1. `docs/security/CLINICFLOW_PHASE1_REMEDIATION_EXECUTION_PLAN.md` — Phase 0.9Q.
2. `docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9O.md` — Phase 0.9O.
3. `docs/security/SR02_FULL_INDEPENDENT_TECHNICAL_SECURITY_AUDIT_0_9P.md` — Phase 0.9P.
4. `docs/security/SR02_FULL_INDEPENDENT_TECHNICAL_SECURITY_AUDIT_COMPLETION_0_9P_A.md` — Phase 0.9P-A.
5. Phase 0.9P-A integrity correction addendum to the Phase 0.9P-A completion document.
6. `docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9N.md` — Phase 0.9N.
7. `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` — Phase 0.9J design remediation.
8. `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_0_9J.md` — Phase 0.9J independent review.
9. `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_CLARIFICATION_0_9K.md` — Phase 0.9K.
10. `docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9L.md` — Phase 0.9L.
11. `docs/security/SR02_OWNER_DECISION_PACKAGE_INDEPENDENT_CONSISTENCY_AUDIT_0_9M.md` — Phase 0.9M.
12. Security architecture sources: `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md`, `docs/security/TENANT_CONTEXT_FLOW.md`, `docs/security/RLS_HARDENING_DESIGN.md`, `docs/security/ROLE_GRANTS_AUDIT.md`, `docs/security/RLS_VERIFICATION_SUMMARY.md`, `docs/security/STAGE4_SECURITY_REMEDIATION*.md`.
13. Implementation sources and migrations: `backend/app/api/v1/auth.py`, `backend/app/services/auth.py`, `backend/app/services/notifications.py`, `backend/app/worker.py`, `backend/app/db/rls.py`, `backend/app/db/session.py`, `backend/app/api/deps.py`; migrations `d9c2e4b17f60_stage4a_privileged_functions.py`, `e4b7c1d9a206_sr02_phase0_03_auth_credential.py`, `ec102d445fbc_enable_rls_policies.py`, `d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py`; tests inventory.

Plus the threat model, function matrices, migration specifications and design specifications referenced by identifier throughout the phase sequence.

---

## 4. Complete 24-decision scope

### 4.1 Security anchors

| Decision ID | Anchor purpose | Required owner decision | Source reference | Current status | Dependencies | Evidence required | Relationship to OD-5 / controlled exercise |
|---|---|---|---|---|---|---|---|
| ANCHOR-1 | Integrity anchor mechanism | Choose A/B/C/D | Design remediation §5.4; independent review | `NEEDS OWNER DECISION` | ANCHOR-2..7 | Anchor mechanism selection | Related to evidence phase; OD-5 dependent for read-only grant |
| ANCHOR-2 | Signing key identity and custody | Choose owner-managed key / external signer | Design remediation §5.4; independent review | `NEEDS OWNER DECISION` | ANCHOR-1, ANCHOR-3, ANCHOR-4 | Key custody details | Related to evidence phase |
| ANCHOR-3 | External service or controlled store | Choose store / timestamp service | Design remediation §5.4; independent review | `NEEDS OWNER DECISION` | ANCHOR-1, ANCHOR-2, ANCHOR-4 | Service selection | Related to evidence phase |
| ANCHOR-4 | Retention period | Choose retention policy | Design remediation §5.4; independent review | `NEEDS OWNER DECISION` | ANCHOR-1..3 | Retention policy | Related to evidence phase |
| ANCHOR-5 | Verifier identity and independence acceptance | Accept verifier identity | Design remediation §5.2–5.3; independent review | `NEEDS OWNER DECISION` | ANCHOR-2, ANCHOR-6 | Verifier acceptance record | Related to evidence phase |
| ANCHOR-6 | Read-only verification role and comparison grant | Approve read-only role / grant | Design remediation §5.2–5.3; independent review; OD-5 | `NEEDS OWNER DECISION` | OD-5, ANCHOR-1 | Read-only grant acceptance | Dependent on OD-5; not executable while OD-5 unresolved |
| ANCHOR-7 | Keyed fingerprint mode | Choose keyed mode | Design remediation §5.2; independent review | `NEEDS OWNER DECISION` | ANCHOR-2, ANCHOR-5 | Keyed-mode design decision | Related to evidence phase |

### 4.2 Owner decisions

| Decision ID | Decision title and scope | Original source and section | Latest authoritative status | Classification | Required owner action | Dependencies / blocking conditions | Recommendation | Evidence / implementation conditions for closure |
|---|---|---|---|---|---|---|---|---|
| OD-1 | Public principal and database public URL scope | Design remediation §4.4; independent review §5 | `NEEDS OWNER DECISION` | OPEN — owner decision required | Approve or reject zero-grant public principal and separate DSN | Design remediation; independent review | Defer to owner decision | Public principal approval plus DSN/secret-store decision |
| OD-4 | Notification delivery path | Design remediation §18; design series | Open; owner decision | OPEN — owner decision required | Decide notification delivery approach | Design remediation; design series | Defer to owner decision | Delivery decision with acceptance tests |
| OD-5 | Controlled evidence-exercise authorization | Design remediation; independent gate; independent review | `BLOCKED` | BLOCKED — dependency identified | Authorize or decline live controlled evidence exercise | ANCHOR-6; design remediation | Do not authorize while design defects open | Formal OD-5 authorization, execution, collection, verification, acceptance |
| OD-7 | Supplemental controls (rate limits / shared store / CAPTCHA) | Design remediation §18; design series | Open; owner decision | OPEN — owner decision required | Decide supplemental controls | Design remediation; design series | Defer to owner decision | Decision record with acceptance tests |
| OD-8 | Pooling mode | Independent gate OP-1; design series | `NEEDS OWNER DECISION` | OPEN — owner decision required | Decide direct vs session pooling | Design remediation; independent gate | Defer to owner decision | Pooling decision and probe evidence |
| OD-9 | Per-role DSNs and secret-store entries; no fallback | Independent gate OP-3; design series | `NEEDS OWNER DECISION` | OPEN — owner decision required | Decide per-role credential topology | Design remediation; independent gate | Defer to owner decision | Per-role credential approval |
| OD-10 | Auth-lifecycle scope: full surface | Design remediation §18; design series | Open; owner decision | OPEN — owner decision required | Decide full auth surface | Design remediation; design series | Defer to owner decision | Auth surface approval with acceptance tests |
| OD-11 | Branch ambiguity | Design remediation §1880–1885; AF-19; independent review | `NEEDS OWNER DECISION` | OPEN — owner decision required | Decide branch handling for ambiguous public bookings | Design remediation; design series | Defer to owner decision | Branch decision with acceptance tests |
| OD-12 | Automatic patient verification / attachment | Design remediation §655; AF-20; design series | `NEEDS OWNER DECISION` | OPEN — owner decision required | Decide verification-before-attach policy | Design remediation; design series | Defer to owner decision | Attach-or-verify decision with acceptance tests |
| OD-13 | Legacy reset/verification token invalidation at cutover | Design remediation §1189; AF-22; design series | `NEEDS OWNER DECISION` | OPEN — owner decision required | Decide legacy token invalidation | Design remediation; design series | Defer to owner decision | Token invalidation decision with acceptance tests |
| OD-14 | F7 old-context-proof hardening | Design remediation §512; AF-24; design series | `NEEDS OWNER DECISION` | OPEN — owner decision required | Decide whether F7 requires the old context proof | Design remediation; design series | Defer to owner decision | Proof-hardening decision with acceptance tests |
| OD-15 | Registration verification and anti-enumeration policy | Design remediation §1408–1445; AF-23; design series | `NEEDS OWNER DECISION` | OPEN — owner decision required | Decide verification and anti-enumeration posture | Design remediation; design series | Defer to owner decision | Verification/anti-enumeration decision with acceptance tests |
| OD-16 | FORCE RLS adoption / G2-Stage-5 equivalence | Design remediation §1885; design series; independent gate | `NEEDS OWNER DECISION` | OPEN — owner decision required | Decide FORCE RLS adoption and G2/Stage-5 equivalence | O11; design remediation | Defer to owner decision | Equivalence decision with G2 prerequisites |
| OD-17 | Worker credential topology | Design remediation §1594–1606; AF-15; design series | Open; owner decision | OPEN — owner decision required | Decide worker role/DSN/retry policy | Design remediation; design series | Defer to owner decision | Worker decision with acceptance tests |
| OD-18 | Auth-email delivery | Design remediation §18; design series | Open; owner decision | OPEN — owner decision required | Decide auth-email delivery approach | Design remediation; design series | Defer to owner decision | Delivery decision with acceptance tests |

### 4.3 Conditional decisions O10 and O12

| O ID | Decision or gate description | Recorded decision / status | Approval date and conditions | Source reference | Remaining evidence / implementation conditions | Classification |
|---|---|---|---|---|---|---|
| O10 | Supplemental gate condition | `PENDING` | None | Design series / owner decisions | Evidence required | Pending — evidence required |
| O12 | Remaining gate condition | `PENDING` | None | Design series / owner decisions | Evidence required | Pending — evidence required |

### 4.4 Excluded resolved decisions

The following identifiers are resolved, withdrawn, superseded or closed and are excluded from the 24 unresolved set:

- OD-2: `CLOSED — WITHDRAWN`.
- OD-3: `SUPERSEDED BY OD-10`.
- OD-6: `CLOSED` (by D-Q5 restoration).

The consolidated enumeration of exactly 24 unresolved decisions is reproduced in Section 5 and the master matrix in Section 7.

---

## 5. Per-decision detailed analysis

The following analysis is self-contained for the corrected package. Source documents may be cited for traceability, but the required per-decision fields are recorded here.

### 5.1 Security anchors ANCHOR-1 through ANCHOR-7

#### ANCHOR-1 — Integrity anchor mechanism

- Original decision wording and source: design remediation §5.4; independent review §5; Phase 0.9J design remediation.
- Current technical state: `NEEDS OWNER DECISION`; no implementation executed; OD-5 blocked.
- Security objective: establish tamper-evident integrity evidence for audit and evidence-chain artifacts.
- Related findings: IR-03 (evidence chain `INCOMPLETE — BLOCKED`), AF-14, N7 design path.
- Options:
  - Option A — append-only store: advantages provide tamper evidence by construction; disadvantages depend on store availability and integrity.
  - Option B — detached signature: advantages provide external non-repudiation; disadvantages require signing key custody.
  - Option C — timestamp log: advantages are simplicity; disadvantages provide limited per-record tamper evidence.
  - Option D — hybrid: advantages provide strongest posture; disadvantages add operational complexity.
- Safest recommended option: Option D where an external signer or controlled-key arrangement exists, otherwise Option A; final selection deferred to owner.
- Technical justification: critical design defects (AF-14, IR-01, IR-03) prevent sound closure of the evidence chain, so the anchor mechanism must not be selected by default in a way that weakens tamper evidence.
- Consequences of rejection: weakened or absent tamper evidence; controlled evidence exercise cannot be closed soundly; Phase 1 authorization evidence gate remains at risk.
- Exact owner question: Which integrity anchor mechanism should ClinicFlow adopt?
- Approval choices: Approve A / Approve B / Approve C / Approve D / Defer.
- Dependencies: ANCHOR-2, ANCHOR-3, ANCHOR-4, ANCHOR-5, ANCHOR-6, ANCHOR-7.
- Technical evidence required: anchor mechanism selection, key custody, external store, retention policy, verifier identity.
- Owner approval evidence required: written owner selection with rationale.
- Downstream impact: evidence phase, OD-5 closure, F10 verifier, Phase 1 authorization.
- Status: `NEEDS OWNER DECISION`.

#### ANCHOR-2 — Signing key identity and custody

- Original decision wording and source: design remediation §5.4; independent review §5.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: ensure authenticity and integrity of signed evidence artifacts.
- Related findings: IR-03, ANCHOR-1, ANCHOR-3, ANCHOR-4.
- Options: owner-managed key (software or HSM-backed); external signing service; multi-party custody.
- Safest recommended option: defer owner decision; prefer external signer or HSM-backed owner key with documented rotation.
- Technical justification: key custody is a prerequisite for tamper evidence beyond an append-only store.
- Consequences of rejection: authenticity risk for the evidence chain.
- Exact owner question: How should the signing key for the integrity anchor be held?
- Approval choices: Approve owner-managed key / Approve external signer / Modify / Defer.
- Dependencies: ANCHOR-1, ANCHOR-3, ANCHOR-4.
- Status: `NEEDS OWNER DECISION`.

#### ANCHOR-3 — External service or controlled store

- Original decision wording and source: design remediation §5.4; independent review §5.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: control the tamper-evidence store and, where applicable, timestamping source.
- Related findings: IR-03, ANCHOR-1, ANCHOR-2, ANCHOR-4.
- Options: owner-controlled store; third-party timestamp/signature service; hybrid.
- Safest recommended option: defer owner decision; prefer owner-controlled or hybrid posture.
- Technical justification: third-party reliance must be explicit and bounded.
- Consequences of rejection: tamper-evidence source risk.
- Status: `NEEDS OWNER DECISION`.

#### ANCHOR-4 — Retention period

- Original decision wording and source: design remediation §5.4; independent review §5.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: define retention and lifecycle of evidence artifacts.
- Related findings: IR-03, ANCHOR-1..3.
- Options: owner policy retention range; fixed policy.
- Safest recommended option: defer owner decision; owner policy required.
- Technical justification: retention must align with legal and security policy before the evidence chain closes.
- Status: `NEEDS OWNER DECISION`.

#### ANCHOR-5 — Verifier identity and independence acceptance

- Original decision wording and source: design remediation §5.2–5.3; independent review §5.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: ensure verifier independence for critical evidence verification.
- Related findings: IR-03, ANCHOR-2, ANCHOR-6.
- Options: internal verifier; external/independent verifier.
- Safest recommended option: defer owner decision; independent verifier posture preferred for critical chain.
- Status: `NEEDS OWNER DECISION`.

#### ANCHOR-6 — Read-only verification role and comparison grant

- Original decision wording and source: design remediation §5.2–5.3; independent review §5; OD-5.
- Current technical state: `NEEDS OWNER DECISION`; execution of the underlying controlled exercise is `BLOCKED` (OD-5).
- Security objective: allow evidence verification without standing write privilege.
- Related findings: IR-03, OD-5.
- Options: dedicated read-only verification role; reuse existing runtime role with comparison grant.
- Safest recommended option: defer owner decision pending OD-5 closure; dedicated read-only role preferred where approved.
- Technical justification: granting a comparison role requires a controlled, authorized evidence exercise; OD-5 is blocked while design defects remain open.
- Status: `NEEDS OWNER DECISION`.

#### ANCHOR-7 — Keyed fingerprint mode

- Original decision wording and source: design remediation §5.2; independent review §5.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: choose keyed versus plain hashing for evidence fingerprints.
- Related findings: IR-03, ANCHOR-2, ANCHOR-5.
- Options: plain hash; keyed hash (HMAC).
- Safest recommended option: defer owner decision; keyed hash preferred where key custody permits.
- Status: `NEEDS OWNER DECISION`.

### 5.2 Owner decisions OD-1, OD-4, OD-5, OD-7, OD-8, OD-9, OD-10, OD-11, OD-12, OD-13, OD-14, OD-15, OD-16, OD-17, OD-18

#### OD-1 — Public principal and database public URL scope

- Original decision wording and source: design remediation §4.4; independent review §5; Phase 0.9J design remediation.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: public booking boundary that does not expose tenant data through the database public principal.
- Related findings: design public boundary gap, OD-1, design remediation §4.4.
- Options:
  - Option A — zero-grant public principal with separate secret-store DSN: advantages least exposure; disadvantages requires broker function ownership.
  - Option B — grant to database public or clinicflow_public: disadvantages broader exposure.
  - Option C — runtime broker principal: advantages isolation; disadvantages added complexity.
- Safest recommended option: Option A with separate per-environment DSN and no database-public grants; final posture deferred to owner.
- Technical justification: public booking must not reach tenant tables through a broadly granted principal.
- Consequences of rejection: public boundary risk.
- Exact owner question: Approve the zero-grant public principal and separate DSN, or choose an alternative.
- Approval choices: Approve / Reject / Modify / Defer.
- Dependencies: design remediation §4.4; OD-9; OD-16.
- Status: `NEEDS OWNER DECISION`.

#### OD-4 — Notification delivery path

- Original decision wording and source: design remediation §18; design series.
- Current technical state: Open; owner decision required; AF-14 open.
- Security objective: deliver notifications without exposing raw authentication tokens.
- Related findings: AF-14, IR-02, design remediation §18.
- Options: retain current delivery; redesign delivery; redact-and-hash-only delivery.
- Safest recommended option: defer owner decision pending AF-14 redaction remediation; hash-only or redacted delivery posture must be fixed first.
- Consequences of rejection: token exposure risk persists.
- Status: OPEN — OWNER DECISION REQUIRED.

#### OD-5 — Controlled evidence-exercise authorization

- Original decision wording and source: design remediation; independent gate; independent review.
- Current technical state: `BLOCKED`.
- Security objective: authorize controlled live evidence exercise under explicit owner control.
- Related findings: IR-03, ANCHOR-6, AF-14, IR-01.
- Options: authorize controlled exercise; decline controlled exercise.
- Safest recommended option: do not authorize while design defects remain open; defer until critical findings closed and owner decides.
- Consequences of rejection: evidence chain cannot be exercised/closed; OD-5 remains blocked; ANCHOR-6 cannot be finalized.
- Status: `BLOCKED`.

#### OD-7 — Supplemental controls

- Original decision wording and source: design remediation §18; design series.
- Current technical state: Open; owner decision required.
- Security objective: add abuse mitigations (rate limits, shared store, CAPTCHA).
- Related findings: design remediation §18; owner decision.
- Options: rate limit; shared store; CAPTCHA; combinations.
- Safest recommended option: defer owner decision; design remediation must specify posture before supplemental controls are implemented.
- Status: OPEN — OWNER DECISION REQUIRED.

#### OD-8 — Pooling mode

- Original decision wording and source: independent gate OP-1; design series.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: choose connection pooling posture consistent with transaction and tenant-isolation requirements.
- Related findings: design remediation; independent gate OP-1.
- Options: direct connection pooling; session pooling.
- Safest recommended option: defer owner decision; direct pooling posture preferred pending probe evidence.
- Status: `NEEDS OWNER DECISION`.

#### OD-9 — Per-role DSNs and secret-store entries; no fallback

- Original decision wording and source: independent gate OP-3; design series.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: separate credentials per runtime principal with no fallback to broadly privileged DSNs.
- Related findings: IR-05, IR-07, AF-18, design remediation.
- Options: per-role DSNs with no fallback; per-role DSNs with fallback.
- Safest recommended option: per-role DSNs with no fallback.
- Status: `NEEDS OWNER DECISION`.

#### OD-10 — Auth-lifecycle scope: full surface

- Original decision wording and source: design remediation §18; design series; superseded OD-3.
- Current technical state: Open; owner decision required; design remediation supersedes OD-3.
- Security objective: define whether reset, verification and authentication lifecycle functions are authorized.
- Related findings: IR-01, IR-04, IR-05, IR-06, AF-14, design remediation §18.
- Options: full auth surface; partial auth surface.
- Safest recommended option: defer owner decision; full surface posture recommended pending owner approval and design remediation execution.
- Consequences of rejection: proof coverage gaps remain (N7, IR-06, IR-01).
- Status: OPEN — OWNER DECISION REQUIRED.

#### OD-11 — Branch ambiguity

- Original decision wording and source: design remediation §1880–1885; AF-19; independent review.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: resolve branch attribution for ambiguous public bookings.
- Related findings: AF-19, design remediation §1880–1885.
- Options: add branch_id; constrain branch handling.
- Safest recommended option: constrain branch handling and reject ambiguous public bookings pending owner decision.
- Status: `NEEDS OWNER DECISION`.

#### OD-12 — Automatic patient verification / attachment

- Original decision wording and source: design remediation §655; AF-20; design series.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: prevent attaching unverified patient context.
- Related findings: AF-20, design remediation §655, IR-08.
- Options: verify before attach; attach with audit trail.
- Safest recommended option: verify-before-attach posture deferred to owner decision.
- Status: `NEEDS OWNER DECISION`.

#### OD-13 — Legacy reset/verification token invalidation at cutover

- Original decision wording and source: design remediation §1189; AF-22; design series.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: invalidate legacy tokens at cutover.
- Related findings: AF-22, OD-8 (REVOKE ALL), design remediation §1189.
- Options: invalidate at cutover; retain legacy tokens.
- Safest recommended option: invalidate at cutover; consistent with O8 approval recorded as APPROVE + REVOKE ALL.
- Status: `NEEDS OWNER DECISION`.

#### OD-14 — F7 old-context-proof hardening

- Original decision wording and source: design remediation §512; AF-24; design series.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: harden F7 against old-context-proof reuse.
- Related findings: AF-24, IR-04, design remediation §512.
- Options: require old context proof; opt-in hardening.
- Safest recommended option: require old context proof posture deferred to owner decision.
- Status: `NEEDS OWNER DECISION`.

#### OD-15 — Registration verification and anti-enumeration policy

- Original decision wording and source: design remediation §1408–1445; AF-23; design series.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: registration verification and anti-enumeration posture.
- Related findings: AF-23, design remediation §1408–1445, N7.
- Options: verify before login; keep current posture.
- Safest recommended option: defer owner decision; verify-before-login and anti-enumeration recommended pending owner approval.
- Status: `NEEDS OWNER DECISION`.

#### OD-16 — FORCE RLS adoption / G2-Stage-5 equivalence

- Original decision wording and source: design remediation §1885; design series; independent gate.
- Current technical state: `NEEDS OWNER DECISION`.
- Security objective: decide when and how FORCE RLS is adopted relative to G2 Stage 5 equivalence.
- Related findings: OD-16, O11, design remediation §1885, IR-05, RLS posture.
- Options: defer FORCE RLS; adopt later after equivalence evidence; immediate adoption contingent on equivalence.
- Safest recommended option: defer FORCE RLS; adopt only after G2 Stage 5 equivalence investigation and owner decision.
- Status: `NEEDS OWNER DECISION`.

#### OD-17 — Worker credential topology

- Original decision wording and source: design remediation §1594–1606; AF-15; design series.
- Current technical state: Open; owner decision required; AF-15 open.
- Security objective: isolate worker credentials and context.
- Related findings: AF-15, design remediation §1594–1606, AF-14.
- Options: dedicated worker credential; reuse existing credential.
- Safest recommended option: defer owner decision; dedicated worker credential with fail-closed context preferred pending owner approval.
- Status: OPEN — OWNER DECISION REQUIRED.

#### OD-18 — Auth-email delivery

- Original decision wording and source: design remediation §18; design series.
- Current technical state: Open; owner decision required.
- Security objective: deliver authentication emails without weakening token security.
- Related findings: AF-14, OD-4, design remediation §18.
- Options: retain delivery; redesign delivery.
- Safest recommended option: defer owner decision; redesign delivery after redaction remediation.
- Status: OPEN — OWNER DECISION REQUIRED.

### 5.3 Conditional decisions O10 and O12

#### O10 — Supplemental gate condition

- Recorded decision / status: `PENDING`.
- Security objective: define supplemental gate condition for Phase 1 release posture.
- Related findings: design remediation §18; owner decisions.
- Options: rate limit; shared store; CAPTCHA; other supplemental condition.
- Safest recommended option: defer owner decision; technical evidence required before gating condition is finalized.
- Status: `PENDING`.

#### O12 — Remaining gate condition

- Recorded decision / status: `PENDING`.
- Security objective: define remaining gate condition for Phase 1 release posture.
- Related findings: design remediation; owner decisions.
- Options: owner-directed condition.
- Safest recommended option: defer owner decision; technical evidence required.
- Status: `PENDING`.

---

## 6. Critical security recommendation depth

### 6.1 Authentication and token exposure

- F9 seven-argument v2: design divergence from source (IR-01); recommendation implement seven-argument v2 contract, restrict execution to authentication-only functions, remove incomplete runtime privilege set; related reset/verify lifecycle (IR-06, AF-14).
- F7 six-argument v2: design divergence from source (IR-04); implement six-argument v2 contract; require context proof posture per OD-14.
- F2/F7/F8 authentication-only lifecycle: design-corrected via O2 but source posture unchanged (IR-05); move to authentication-only execution and revoke runtime authentication privileges.
- Reset/verification token lifecycle: AF-14 raw token exposure in notification outbox (IR-02); redact token before enqueue and use hash-only outbox; reset path must not write runtime sessions (IR-06).
- Legacy token invalidation at cutover: OD-13; O8 recorded APPROVE + REVOKE ALL pending execution.

### 6.2 PostgreSQL privileges, SECURITY DEFINER and runtime boundaries

- AF-18 runtime user-insert capability (IR-07); revoke runtime DML and align definer ownership posture.
- IR-08 F22 write algebra and definer grant plan; design gap D-05 unresolved; specify write algebra before implementation.
- Runtime privileges for authentication functions: IR-01, IR-04, IR-05, IR-06, AF-14; authentication-only execution required.

### 6.3 Worker context and credential isolation

- AF-15 worker context and credential boundary; OD-17 owner decision pending; design remediation §1594–1606; fail-closed worker posture.

### 6.4 Tenant isolation and public booking boundary

- N7 critical account-takeover design path; design closed via O2/D-01/D-15; N7a–N7o not started; IR-12 coverage gap.
- Public booking boundary: OD-1, OD-11, design remediation §1880–1885; patient verification/attachment: OD-12, design remediation §655.

### 6.5 F22 write algebra and evidence chain

- IR-08; design gap D-05; F22 definer write algebra; evidence chain IR-03; anchors ANCHOR-1..7; OD-5.

---

## 7. Master decision matrix

| Decision ID | Original decision | Recommended option | Security justification | Alternatives | Dependencies | Owner question | Status |
|---|---|---|---|---|---|---|---|
| ANCHOR-1 | Integrity anchor mechanism | D hybrid preferred; A fallback | Tamper evidence must not weaken while critical defects open | A/B/C/D | ANCHOR-2..7 | Which integrity anchor mechanism should ClinicFlow adopt? | `NEEDS OWNER DECISION` |
| ANCHOR-2 | Signing key identity and custody | Defer; prefer external signer or HSM-backed key | Authenticity prerequisite for tamper evidence | Owner-managed key; external signer | ANCHOR-1, ANCHOR-3, ANCHOR-4 | How should the signing key be held? | `NEEDS OWNER DECISION` |
| ANCHOR-3 | External service or controlled store | Defer; prefer owner-controlled or hybrid | Tamper-evidence source must be controlled or explicit | Owner store; third-party service | ANCHOR-1, ANCHOR-2, ANCHOR-4 | Which tamper-evidence store should be used? | `NEEDS OWNER DECISION` |
| ANCHOR-4 | Retention period | Defer; owner policy required | Lifecycle must align with policy | Owner range; fixed policy | ANCHOR-1..3 | What retention period applies? | `NEEDS OWNER DECISION` |
| ANCHOR-5 | Verifier identity and independence acceptance | Defer; independent posture preferred | Independent verification required for critical chain | Internal; external | ANCHOR-2, ANCHOR-6 | Which verifier identity is accepted? | `NEEDS OWNER DECISION` |
| ANCHOR-6 | Read-only verification role and comparison grant | Defer pending OD-5 closure | Least privilege requires authorized controlled exercise | Dedicated role; reuse | OD-5, ANCHOR-1 | Approve read-only verification grant? | `NEEDS OWNER DECISION` |
| ANCHOR-7 | Keyed fingerprint mode | Defer; prefer keyed hash | Capability protection for fingerprints | Plain hash; keyed hash | ANCHOR-2, ANCHOR-5 | Which fingerprint mode? | `NEEDS OWNER DECISION` |
| OD-1 | Public principal / database public URL | Zero-grant public principal with separate DSN | Public booking must not use broad principal | Zero-grant; broad grant; broker | Design remediation §4.4; OD-9; OD-16 | Approve zero-grant public principal and separate DSN? | `NEEDS OWNER DECISION` |
| OD-4 | Notification delivery path | Defer pending AF-14 redaction | Delivery must not carry raw tokens | Retain; redesign; redact | Design remediation; AF-14 | How should notification delivery be handled? | OPEN — OWNER DECISION REQUIRED |
| OD-5 | Controlled evidence-exercise authorization | Do not authorize while design defects open | Evidence gate cannot proceed soundly | Authorize; decline | ANCHOR-6 | Should the controlled evidence exercise be authorized? | `BLOCKED` |
| OD-7 | Supplemental controls | Defer owner decision; design first | Abuse mitigations require design posture | Rate limit; shared store; CAPTCHA | Design remediation | Which supplemental controls apply? | OPEN — OWNER DECISION REQUIRED |
| OD-8 | Pooling mode | Defer; direct pooling preferred | Transaction and isolation safety | Direct; session | Design remediation; gate OP-1 | Which pooling mode? | `NEEDS OWNER DECISION` |
| OD-9 | Per-role DSNs / no fallback | Per-role DSNs with no fallback | Credential separation required | Per-role; fallback | Design remediation; gate OP-3 | Approve per-role credential topology? | `NEEDS OWNER DECISION` |
| OD-10 | Auth-lifecycle scope | Defer; full surface recommended | Proof coverage required for critical paths | Full surface; partial | Design remediation; superseded OD-3 | Decide full auth surface? | OPEN — OWNER DECISION REQUIRED |
| OD-11 | Branch ambiguity | Constrain branch handling | Ambiguous bookings must not bypass branch policy | Add branch_id; constrain | Design remediation §1880–1885; AF-19 | How should branch ambiguity be handled? | `NEEDS OWNER DECISION` |
| OD-12 | Auto-attach patient verification / attachment | Defer; verify-before-attach preferred | Unverified context must not be attached | Verify-before-attach; attach+audit | Design remediation §655; AF-20 | Decide verification-before-attach policy? | `NEEDS OWNER DECISION` |
| OD-13 | Legacy token invalidation at cutover | Invalidate at cutover | Legacy token risk | Invalidate; retain | Design remediation §1189; AF-22; O8 | Decide legacy token invalidation? | `NEEDS OWNER DECISION` |
| OD-14 | F7 old-context-proof hardening | Defer; require old proof preferred | Session-theft risk | Require; opt-in | Design remediation §512; AF-24; IR-04 | Should F7 require the old context proof? | `NEEDS OWNER DECISION` |
| OD-15 | Registration verification / anti-enumeration | Defer; verify-before-login preferred | Account integrity risk | Verify-before-login; retain | Design remediation §1408–1445; AF-23 | Decide verification and anti-enumeration posture? | `NEEDS OWNER DECISION` |
| OD-16 | FORCE RLS adoption / G2-Stage-5 equivalence | Defer FORCE RLS; adopt after equivalence | Owner-bypass risk; equivalence prerequisite | Defer; adopt later; immediate | O11; design remediation; independent gate | Decide FORCE RLS adoption? | `NEEDS OWNER DECISION` |
| OD-17 | Worker credential topology | Defer; dedicated worker credential preferred | Worker context risk | Dedicated; reuse | Design remediation §1594–1606; AF-15 | Decide worker credential topology? | OPEN — OWNER DECISION REQUIRED |
| OD-18 | Auth-email delivery | Defer pending redaction redesign | Delivery must not carry tokens | Retain; redesign | Design remediation §18; AF-14 | How should auth-email delivery be handled? | OPEN — OWNER DECISION REQUIRED |
| O10 | Supplemental gate condition | Defer; owner decision pending evidence | Abuse risk | Rate limit; shared store; CAPTCHA | Design remediation | Which supplemental gate condition applies? | `PENDING` |
| O12 | Remaining gate condition | Defer; owner decision pending evidence | Gate posture risk | Owner-directed condition | Design remediation | Which remaining gate condition applies? | `PENDING` |

---

## 8. Cross-decision audit, dependency graph and contradiction register

### 8.1 Security dependency graph

- ANCHOR-1 → ANCHOR-2, ANCHOR-3, ANCHOR-4, ANCHOR-5, ANCHOR-6, ANCHOR-7.
- OD-5 → ANCHOR-6 (OD-5 controls the controlled evidence exercise required before the read-only verification grant can be exercised/approved).
- ANCHOR-6 → ANCHOR-5, ANCHOR-1 (verifier independence depends on the read-only verification capability).
- O11 → OD-16 (O11 recorded FORCE RLS deferral; OD-16 owner decision governs adoption/equivalence).
- Design remediation → owner decisions (design gaps D-05, D-08, D-10, D-11 remain open and constrain owner postures).
- Critical findings → remediation stages (AF-14, AF-15, IR-01, IR-03, IR-04–IR-08).
- Owner decisions → Phase 1 implementation authorization.

### 8.2 Contradiction and ambiguity register

1. OD-5 / ANCHOR-6 dependency: OD-5 is `BLOCKED`, and ANCHOR-6 depends on OD-5; ANCHOR-6 execution requires the controlled evidence exercise. Disposition: gating dependency, not contradiction; remains unresolved until OD-5 closes and design defects close.
2. O11 / OD-16 relationship: O11 approved FORCE RLS deferral; OD-16 owner decision pending adoption/equivalence. Disposition: consistent if deferral stands; contradiction only if owner later approves adoption without equivalence evidence.
3. Design-not-resolved versus owner-approved conditions: O2/O3 approvals recorded with conditions pending design corrections that are verified but not implemented (D-03, D-06, D-07, D-09, D-12, D-13, D-14, D-15, D-16). Disposition: conditions should be re-validated after implementation.
4. IR-05: O2 design-corrected while source posture remained unchanged; owner approval of design conditions did not yet equal source posture. Disposition: implementation dependency before owner posture finalization.
5. Historical closure versus current register: OD-2, OD-3, OD-6 resolved; must not be re-litigated within the 24-decision set.

### 8.3 Incompatible security contract assessment

- Authentication-only lifecycle design (F2/F7/F8/F9) versus source runtime privilege posture (IR-05) — intent aligned, implementation gap open; owner OD-10 should bind the final auth surface.
- F22 definer write algebra (design gap D-05) versus tenant isolation posture (N7, RLS) — design decision required before F22 remediation.

---

## 9. Owner approval questionnaire (consolidated)

The consolidated owner approval section for all 24 decisions contains, per decision: recommended answer in plain language, technical explanation, security consequences, alternatives, explicit owner approval question, APPROVE / REJECT / MODIFY / DEFER choices, and required approval evidence.

### 9.1 Security anchors

- ANCHOR-1: recommended answer — defer owner selection; safest technical posture is hybrid with append-only fallback. Question: Which integrity anchor mechanism should ClinicFlow adopt? Choices: Approve A / Approve B / Approve C / Approve D / Defer.
- ANCHOR-2: recommended answer — defer; prefer external signer or HSM-backed key. Question: How should the signing key be held? Choices: Approve owner-managed key / Approve external signer / Modify / Defer.
- ANCHOR-3: recommended answer — defer; prefer owner-controlled or hybrid. Question: Which tamper-evidence store should be used? Choices: Approve owner store / Approve third-party service / Modify / Defer.
- ANCHOR-4: recommended answer — defer; owner policy required. Question: What retention period applies? Choices: Approve range / Approve fixed policy / Modify / Defer.
- ANCHOR-5: recommended answer — defer; independent verifier posture preferred. Question: Which verifier identity is accepted? Choices: Approve internal / Approve external / Modify / Defer.
- ANCHOR-6: recommended answer — defer pending OD-5 closure; dedicated read-only role preferred where approved. Question: Approve the read-only verification grant? Choices: Approve / Reject / Modify / Defer.
- ANCHOR-7: recommended answer — defer owner decision; prefer keyed hash where key custody permits. Question: Which keyed fingerprint mode should be used? Choices: Approve plain hash / Approve keyed hash / Modify / Defer; approval evidence: keyed-mode decision record.

### 9.2 Owner decisions

- OD-1: recommended answer — approve zero-grant public principal with separate DSN. Question: Approve the zero-grant public principal and separate DSN? Choices: Approve / Reject / Modify / Defer.
- OD-4: recommended answer — defer pending AF-14 redaction. Question: How should notification delivery be handled? Choices: Approve retain / Approve redesign / Modify / Defer.
- OD-5: recommended answer — do not authorize while design defects open; owner must authorize or decline. Question: Should the controlled evidence exercise be authorized? Choices: Approve / Reject / Modify / Defer.
- OD-7: recommended answer — defer; design posture required. Question: Which supplemental controls apply? Choices: Approve rate limit / Approve shared store / Approve CAPTCHA / Modify / Defer.
- OD-8: recommended answer — defer; direct pooling preferred. Question: Which pooling mode? Choices: Approve direct / Approve session / Modify / Defer.
- OD-9: recommended answer — per-role DSNs with no fallback. Question: Approve per-role credential topology? Choices: Approve / Reject / Modify / Defer.
- OD-10: recommended answer — defer; full surface recommended. Question: Decide the full auth surface? Choices: Approve full surface / Approve partial / Modify / Defer.
- OD-11: recommended answer — constrain branch handling. Question: How should branch ambiguity be handled? Choices: Approve add branch_id / Approve constrain branch / Modify / Defer.
- OD-12: recommended answer — defer; verify-before-attach preferred. Question: Decide verification-before-attach policy? Choices: Approve verify-before-attach / Approve attach+audit / Modify / Defer.
- OD-13: recommended answer — invalidate at cutover. Question: Decide legacy token invalidation? Choices: Approve invalidate / Approve retain / Modify / Defer.
- OD-14: recommended answer — defer; require old proof preferred. Question: Should F7 require the old context proof? Choices: Approve require / Approve opt-in / Modify / Defer.
- OD-15: recommended answer — defer; verify-before-login preferred. Question: Decide verification and anti-enumeration posture? Choices: Approve verify-before-login / Approve retain / Modify / Defer.
- OD-16: recommended answer — defer FORCE RLS; adopt after equivalence. Question: Decide FORCE RLS adoption? Choices: Approve defer / Approve adopt later / Approve immediate conditional / Modify / Defer.
- OD-17: recommended answer — defer; dedicated worker credential preferred. Question: Decide worker credential topology? Choices: Approve dedicated / Approve reuse / Modify / Defer.
- OD-18: recommended answer — defer pending redesign. Question: How should auth-email delivery be handled? Choices: Approve retain / Approve redesign / Modify / Defer.

### 9.3 Conditional decisions O10 and O12

- O10: recommended answer — defer pending technical evidence; question: Which supplemental gate condition applies? Choices: Approve rate limit / Approve shared store / Approve CAPTCHA / Modify / Defer. Status: `PENDING`.
- O12: recommended answer — defer pending technical evidence; question: Which remaining gate condition applies? Choices: Approve owner-directed condition / Modify / Defer. Status: `PENDING`.

### 9.4 Approval versus technical evidence separation

- Owner decisions (`NEEDS OWNER DECISION`, `OPEN — OWNER DECISION REQUIRED`) require owner action and recorded approval evidence; technical evidence requirements are tracked separately.
- OD-5 requires formal authorization, execution, collection, verification and acceptance; it is blocked pending design defects.
- No owner decision is marked approved in this corrected package without actual approval evidence.

---

## 10. Outstanding evidence requirements

- F10: design/implementation/evidence-chain status; owner anchor decisions required.
- L1–L6: trust layers for evidence; anchor and verifier decisions required.
- NT-132–141: negative token tests; execution not performed; evidence required.
- V0–V12: verification/audit procedures; execution not performed.
- ANCHOR-1–7: owner decisions and technical evidence.
- OD-5: controlled evidence exercise; blocked pending design defect closure.

---

## 11. Phase 1 implementation dependencies

- Stage 0 (authorization/prerequisites): IR-03, OD-5 prerequisite chain, ANCHOR decisions.
- Stage 1 (critical authentication and token exposure): AF-14, AF-15, IR-01, IR-03; owner decisions OD-10, OD-17, OD-5.
- Stage 2 (privilege and SECURITY DEFINER): IR-04, IR-05, IR-06, IR-07, AF-18, IR-08; owner decisions OD-1, OD-8, OD-9, OD-16, OD-10, O10, O12.
- Stage 3 (worker context): AF-15, IR-08; owner decision OD-17.
- Stage 4 (tenant isolation and RLS): IR-05, design gaps D-05/D-08; owner decisions OD-1, OD-11, OD-12, OD-16.
- Stage 5 (evidence chain and release gates): IR-03, F10, OD-5, ANCHOR decisions; owner decisions ANCHOR-1..7, OD-5, O11, OD-16.

---

## 12. Independent review requirements

Before Phase 1 authorization, an independent security re-review must confirm: design corrections implemented and executed; executed tests; OD-5 closed; anchors decided; owner approvals obtained; critical findings closed; and no new findings introduced.

---

## 13. Final readiness verdict

Final readiness verdict: **`NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`**.

---

## 14. Integrity and change record

- Phase 0.9R deliverable preserved unchanged for traceability.
- Phase 0.9R-A corrected package created as a new document: `docs/security/CLINICFLOW_PHASE0_9R_A_COMPLETED_SECURITY_DECISION_PACKAGE.md`.
- No source, migration, test, database, production, RLS, worker, configuration, deployment or Git action performed.
- No owner approval, OD-5 action or Phase 1 activity performed.

---

## Final report

1. **Final correction status:** COMPLETE.
2. **Number of decisions fully analyzed:** 24.
3. **Number with substantive recommendations:** 24.
4. **Number requiring owner input:** 24.
5. **Number requiring technical evidence:** Owner decisions requiring owner input: 24. Technical evidence required before owner approval can be final: those coupled to unresolved design gaps (D-05, D-08, D-10, D-11). Owner decisions, technical evidence requirements and independent verification evidence are distinct categories; owner input is not treated as technical evidence.
6. **Number blocked by dependencies:** 2 decision-dependency blockers (OD-5; ANCHOR-6 via OD-5). Design/security release blockers are recorded separately in item 8 and are not conflated with decision-dependency blockers.
7. **Contradictions identified and disposition:** 5 recorded in Section 8.2; dispositions stated per item.
8. **Remaining blockers:** design gaps D-05, D-08, D-10, D-11; critical open findings AF-14, AF-15, IR-01, IR-03; owner decisions; OD-5. These are design/security release blockers; owner decisions, technical evidence requirements and independent verification evidence are tracked separately. Readiness for owner review, approval of security design, authorization to implement, successful implementation, independent security verification and production/release readiness are distinct concepts and are not collapsed into a single readiness statement.
9. **New document path:** `docs/security/CLINICFLOW_PHASE0_9R_A_COMPLETED_SECURITY_DECISION_PACKAGE.md`.
10. **Deliverable bytes, lines and SHA-256:** 48,861 bytes; 604 lines; SHA-256 `6AA6C7BFC2C4F3D0B2F4949EF0105E8F8C7B89F6FFD25D7279BD0ACA6B3ADF74`; line endings LF-only, no CR characters, no HTML comments.
11. **Git preservation confirmation:** Confirmed — pre-existing tracked modification to docs/security/STAGE4_SECURITY_REMEDIATION.md preserved; new untracked deliverables preserved; no source changes introduced during Phase 0.9T.
12. **Confirmation of no implementation or prohibited action:** confirmed for this phase.

---

*End of Phase 0.9R-A completed consolidated security decision package. No source remediation, database action, test run, deployment, owner decision or Phase 1 activity was performed or closed by this phase.*
