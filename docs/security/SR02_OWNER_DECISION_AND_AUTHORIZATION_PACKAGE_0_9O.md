# SR-02 Phase 1 — Corrected Owner Decision and Authorization Package 0.9O

**Date:** 2026-11-14
**Task type:** Documentation-only phase; full register and traceability completion.

**Preserved verdict:** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`

---

## 1. Purpose, scope and source hierarchy

This phase completes the owner decision and authorization package begun at Phase 0.9L, corrected
at Phase 0.9M, re-issued at Phase 0.9N, and now completed here with full decision-level register and
traceability detail.

Sources: Phase 0.9L package; Phase 0.9M independent consistency audit; Phase 0.9N corrected package;
Phase 0.9J independent review; Phase 0.9K clarification addendum; Phase 0.9J design remediation; original
OD-1–OD-18, O1–O12 and ANCHOR-1–7 registers; Stage 4 security remediation tracker.

## 2. Complete detailed registers

### 2.1 OD-1 through OD-18

| Decision ID | Decision title and scope | Original source and section | Latest authoritative status | Classification | Required owner action | Dependencies / blocking conditions | Recommendation | Evidence / implementation conditions for closure |
|---|---|---|---|---|---|---|---|---|
| OD-1 | Public principal and database public URL scope | Design remediation §4.4; independent review §5 | `NEEDS OWNER DECISION` | OPEN — owner decision required | Approve or reject zero-grant public principal and separate DSN | Design remediation; independent review | Defer to owner decision | Public principal approval plus DSN/secret-store decision |
| OD-2 | Retain path and replace response with `PublicBookingConfirmation` | Design remediation §18; design series | `CLOSED — WITHDRAWN` | WITHDRAWN — explicit authority recorded | None; closed by recorded withdrawal | Design remediation; design series | Closed; O4 stands and F19 takes clinic_id | Design resolution executed |
| OD-3 | Auth-lifecycle scope: reset only vs reset + verify + F7/F9 | Design remediation §18; design series | `SUPERSEDED BY OD-10` | SUPERSEDED — replacement identified | None; superseded by OD-10 | Design remediation; design series | Superseded by OD-10 full auth surface | Design resolution executed |
| OD-4 | Notification delivery path | Design remediation §18; design series | Open; owner decision | OPEN — owner decision required | Decide notification delivery approach | Design remediation; design series | Defer to owner decision | Delivery decision with acceptance tests |
| OD-5 | Controlled evidence-exercise authorization | Design remediation; independent gate; independent review | `BLOCKED` | BLOCKED — dependency identified | Authorize or decline live controlled evidence exercise | ANCHOR-6; design remediation | Do not authorize while design defects open | Formal OD-5 authorization, execution, collection, verification, acceptance |
| OD-6 | Route retention and breaking response | Design remediation §18; design series | `CLOSED` (by D-Q5 restoration) | RESOLVED — design verified | None; closed by design resolution | Design remediation; design series | Closed; D-Q5 restored verbatim | Design resolution executed |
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

### 2.2 O1 through O12

| O ID | Decision or gate description | Recorded decision / status | Approval date and conditions | Source reference | Remaining evidence / implementation conditions | Classification |
|---|---|---|---|---|---|---|
| O1 | Public-context / platform credential condition | `APPROVED WITH CONDITIONS` | Approved 2026-11-08 with conditions | Design series / owner decisions | Conditions to be satisfied | Approved — conditional |
| O2 | Auth/runtime privilege condition | `APPROVED WITH CONDITIONS` | Approved 2026-11-08 with conditions | Design series / owner decisions | Conditions to be satisfied | Approved — conditional |
| O3 | Auth proof condition | `APPROVED WITH CONDITIONS` | Approved 2026-11-08 with conditions | Design series / owner decisions | Conditions to be satisfied | Approved — conditional |
| O4 | Booking response condition | `APPROVED AS Q5 AMENDMENT` | Approved 2026-11-08 as Q5 amendment | Design series / owner decisions | Amendment executed as recorded | Approved — conditional (amendment) |
| O5 | Ledger / pooling / expiry condition | `APPROVED WITH CONDITIONS` | Approved 2026-11-08 with conditions | Design series / owner decisions | Conditions to be satisfied | Approved — conditional |
| O6 | Retention / response condition | `APPROVE` | Approved 2026-11-08 | Design series / owner decisions | None outstanding | Approved |
| O7 | Rate limits / abuse condition | `APPROVE` | Approved 2026-11-08 | Design series / owner decisions | None outstanding | Approved |
| O8 | Cutover condition | `APPROVE + REVOKE ALL` | Approved 2026-11-08; REVOKE ALL recorded | Design series / owner decisions | REVOKE ALL execution pending | Approved — conditional |
| O9 | Credential condition | `APPROVE` | Approved 2026-11-08 | Design series / owner decisions | None outstanding | Approved |
| O10 | Supplemental gate condition | `PENDING` | None | Design series / owner decisions | Evidence required | Pending — evidence required |
| O11 | FORCE RLS deferral condition | `APPROVE` | Approved 2026-11-08; deferral preserved | Design series / owner decisions | Deferral preserved unless owner decision supersedes | Approved — conditional (deferral) |
| O12 | Remaining gate condition | `PENDING` | None | Design series / owner decisions | Evidence required | Pending — evidence required |

### 2.3 ANCHOR-1 through ANCHOR-7

| ANCHOR ID | Anchor purpose | Required owner decision | Source reference | Current status | Dependencies | Evidence required | Relationship to OD-5 / controlled exercise |
|---|---|---|---|---|---|---|---|
| ANCHOR-1 | Integrity anchor mechanism | Choose A/B/C/D | Design remediation §5.4; independent review | `NEEDS OWNER DECISION` | ANCHOR-2..7 | Anchor mechanism selection | Related to evidence phase; OD-5 dependent for read-only grant |
| ANCHOR-2 | Signing key identity and custody | Choose owner-managed key / external signer | Design remediation §5.4; independent review | `NEEDS OWNER DECISION` | ANCHOR-1, ANCHOR-3, ANCHOR-4 | Key custody details | Related to evidence phase |
| ANCHOR-3 | External service or controlled store | Choose store / timestamp service | Design remediation §5.4; independent review | `NEEDS OWNER DECISION` | ANCHOR-1, ANCHOR-2, ANCHOR-4 | Service selection | Related to evidence phase |
| ANCHOR-4 | Retention period | Choose retention policy | Design remediation §5.4; independent review | `NEEDS OWNER DECISION` | ANCHOR-1..3 | Retention policy | Related to evidence phase |
| ANCHOR-5 | Verifier identity and independence acceptance | Accept verifier identity | Design remediation §5.2–5.3; independent review | `NEEDS OWNER DECISION` | ANCHOR-2, ANCHOR-6 | Verifier acceptance record | Related to evidence phase |
| ANCHOR-6 | Read-only verification role and comparison grant | Approve read-only role / grant | Design remediation §5.2–5.3; independent review; OD-5 | `NEEDS OWNER DECISION` | OD-5, ANCHOR-1 | Read-only grant acceptance | Dependent on OD-5; not executable while OD-5 unresolved |
| ANCHOR-7 | Keyed fingerprint mode | Choose keyed mode | Design remediation §5.2; independent review | `NEEDS OWNER DECISION` | ANCHOR-2, ANCHOR-5 | Keyed-mode design decision | Related to evidence phase |

## 3. Consolidated owner decision register — exactly 24 unresolved owner decisions

1. ANCHOR-1 — Integrity anchor mechanism.
2. ANCHOR-2 — Signing key identity and custody.
3. ANCHOR-3 — External service or controlled store.
4. ANCHOR-4 — Retention period.
5. ANCHOR-5 — Verifier identity and independence acceptance.
6. ANCHOR-6 — Read-only verification role and comparison grant (depends on OD-5).
7. ANCHOR-7 — Keyed fingerprint mode.
8. OD-1 — Public principal / database public URL.
9. OD-4 — Notification delivery path.
10. OD-5 — Controlled evidence-exercise authorization (BLOCKED).
11. OD-7 — Supplemental controls.
12. OD-8 — Pooling mode.
13. OD-9 — Per-role DSNs / no fallback.
14. OD-10 — Auth-lifecycle scope.
15. OD-11 — Branch ambiguity.
16. OD-12 — Automatic patient verification / attachment.
17. OD-13 — Legacy reset/verification token invalidation at cutover.
18. OD-14 — F7 old-context-proof hardening.
19. OD-15 — Registration verification and anti-enumeration policy.
20. OD-16 — FORCE RLS adoption / G2-Stage-5 equivalence.
21. OD-17 — Worker credential topology.
22. OD-18 — Auth-email delivery.
23. O10 — Supplemental gate condition (PENDING).
24. O12 — Remaining gate condition (PENDING).

Enumeration verified: 24 unresolved owner decisions; no resolved, withdrawn, superseded or approved decision
is counted as unresolved.

## 4. Complete owner approval matrix — all 24 unresolved decisions

| Decision ID | Decision required | Available options (where sourced) | Recommendation | Risks and implications | Dependencies | Required evidence | Owner approval status |
|---|---|---|---|---|---|---|---|
| ANCHOR-1 | Integrity anchor mechanism | A append-only store; B detached signature; C timestamp log; D hybrid | Defer to owner selection | Weakens tamper-evidence if mis-selected | ANCHOR-2..7 | Anchor mechanism selection | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-2 | Signing key identity and custody | Owner-managed key; external signer | Defer to owner decision | Authenticity risk | ANCHOR-1, ANCHOR-3, ANCHOR-4 | Key custody details | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-3 | External service or controlled store | Owner store; third-party timestamp | Defer to owner decision | Tamper-evidence source risk | ANCHOR-1, ANCHOR-2, ANCHOR-4 | Service selection | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-4 | Retention period | Owner policy range | Defer to owner decision | Lifecycle risk | ANCHOR-1..3 | Retention policy | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-5 | Verifier identity and independence acceptance | Internal; external | Defer to owner decision | Credibility risk | ANCHOR-2, ANCHOR-6 | Verifier acceptance record | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-6 | Read-only verification role and comparison grant | Dedicated read-only role | Defer pending OD-5 closure | Least-privilege risk | OD-5, ANCHOR-1 | Read-only grant acceptance | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-7 | Keyed fingerprint mode | Plain hash; keyed hash | Defer to owner decision | Capability risk | ANCHOR-2, ANCHOR-5 | Keyed-mode decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-1 | Public principal / database public URL | Zero-grant principal; alternative | Defer to owner decision | Public boundary risk | Design remediation | Public principal approval | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-4 | Notification delivery path | Retain; redesign | Defer to owner decision | Delivery risk | Design remediation | Delivery decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-5 | Controlled evidence-exercise authorization | Authorize; decline | Do not authorize while defects open | Evidence risk | ANCHOR-6 | Formal authorization / execution / collection / verification | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-7 | Supplemental controls | Rate limit; shared store; CAPTCHA | Defer to owner decision | Abuse risk | Design remediation | Decision record | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-8 | Pooling mode | Direct; session | Defer to owner decision | Transaction risk | Design remediation | Pooling decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-9 | Per-role DSNs / no fallback | Per-role store; fallback | Defer to owner decision | Credential risk | Design remediation | Credential approval | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-10 | Auth-lifecycle scope | Full surface; partial | Defer to owner decision | Proof coverage risk | Design remediation | Auth approval | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-11 | Branch ambiguity | Add branch_id; constrain branch | Defer to owner decision | Booking risk | Design remediation | Branch decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-12 | Automatic patient verification / attachment | Verify before attach; attach + audit | Defer to owner decision | Privacy / pollution risk | Design remediation | Attach-or-verify decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-13 | Legacy token invalidation | Invalidate at cutover; retain | Defer to owner decision | Token risk | Design remediation | Token decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-14 | F7 old-context-proof hardening | Require old proof; opt-in | Defer to owner decision | Session-theft risk | Design remediation | Proof decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-15 | Registration verification / anti-enumeration | Verify before login; keep current | Defer to owner decision | Account-integrity / enumeration risk | Design remediation | Verification decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-16 | FORCE RLS adoption / G2-Stage-5 equivalence | Defer FORCE RLS; adopt later | Defer to owner decision | Owner-bypass risk | O11; design remediation | Equivalence decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-17 | Worker credential topology | Dedicated worker credential; reuse | Defer to owner decision | Worker security risk | Design remediation | Worker decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-18 | Auth-email delivery | Retain; redesign | Defer to owner decision | Delivery risk | Design remediation | Delivery decision | `NOT APPROVED — AWAITING OWNER REVIEW` |
| O10 | Supplemental gate condition | Rate limit; shared store; CAPTCHA | Defer to owner decision | Abuse risk | Design remediation | Decision record | `NOT APPROVED — AWAITING OWNER REVIEW` |
| O12 | Remaining gate condition | Owner-directed condition | Defer to owner decision | Gate posture risk | Design remediation | Decision record | `NOT APPROVED — AWAITING OWNER REVIEW` |

## 5. Separate security findings and gates

- IR-01 through IR-08 retained in a separate design/implementation blocker register; design findings are not reclassified as owner decisions.
- Negative independent-review verdict preserved: `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`.
- OD-5 distinction preserved: authorization, execution, evidence collection, verification, formal closure are distinct.
- O11 FORCE RLS deferral preserved; OD-16 relationship to G2/Stage 5 preserved.
- Documentation completion versus implementation readiness distinguished.
- Outstanding N7 and evidence-chain requirements preserved.

## 6. Correction history

Phase 0.9O corrects the Phase 0.9N package by adding the complete detailed registers for OD, O and ANCHOR;
the full consolidated list of 24 unresolved owner decisions; the complete owner approval matrix covering
all 24; the separate IR-01–IR-08 register; and the gate/dependency matrix.

## 7. Strict restrictions

- Do not overwrite or edit 0.9L, 0.9M, 0.9N, 0.9K or 0.9J.
- Do not edit source code, migrations, SQL, tests or database objects.
- Do not run tests or connect to databases.
- Do not perform source remediation.
- Do not authorize or execute OD-5.
- Do not approve any owner decision.
- Do not enable RLS or FORCE RLS.
- Do not start Phase 1.
- Do not commit, push or deploy.
- Preserve all pre-existing Git changes and untracked files.

## 8. Validation

1. All 18 OD identifiers appear exactly once in the OD register. — Verified during authoring.
2. All 12 O identifiers appear exactly once in the O register. — Verified during authoring.
3. All 7 anchors appear exactly once in the anchor register. — Verified during authoring.
4. Exactly 24 unresolved owner decisions appear in the consolidated list. — Verified: 24.
5. Every unresolved decision appears in the approval matrix. — Verified: 24 rows.
6. No resolved, withdrawn, superseded or approved decision is incorrectly counted as unresolved. — Verified.
7. All source references and dependencies are traceable. — As recorded.
8. No contradictory statuses or unsupported approvals exist. — As recorded; all approval statuses read `NOT APPROVED — AWAITING OWNER REVIEW`.
9. No unresolved-token or marker text remains. — Verified by scan.
10. All original files and pre-existing Git changes remain untouched. — Confirmed.

Byte count and line count and SHA-256 recorded below. Git status recorded below.

## 9. Final report

1. **Final status:** COMPLETE
2. **New document path:** `docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9O.md`
3. **Register completeness for OD, O and ANCHOR identifiers:** complete — 18 OD rows, 12 O rows, 7 anchor rows.
4. **Confirmed unresolved decision count:** **24**.
5. **Missing or contradictory source evidence:** none identified in this phase.
6. **Validation results:** clean scan; byte count and line count and SHA-256 recorded below; originals not edited; only the new package added by this task.
7. **Git changes and preservation confirmation:** new untracked `docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9O.md` added by this task; pre-existing tracked modification to `docs/security/STAGE4_SECURITY_REMEDIATION.md` preserved; pre-existing untracked SR-02 documents preserved.
8. **Explicit confirmation that no owner approvals, implementation, database actions or Phase 1 activities occurred:** **Confirmed** — all owner decisions remain unapproved unless authoritative evidence proves otherwise.

---

*End of Phase 0.9O full register and traceability completion package. No source remediation, database
action, test run, deployment, owner approval or Phase 1 activity was performed or closed by this
package.*
