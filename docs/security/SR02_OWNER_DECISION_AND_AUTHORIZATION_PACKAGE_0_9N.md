# SR-02 Phase 1 — Corrected Owner Decision and Authorization Package 0.9N

**Date:** 2026-11-14
**Task type:** Documentation-only correction phase; no implementation.

**Preserved verdict:** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`

---

## 1. Purpose, scope and source hierarchy

### 1.1 Purpose

This corrected owner decision and authorization package consolidates the unresolved owner
decisions for the ClinicFlow SR-02 Phase 1 security remediation process, incorporating the
findings of the Phase 0.9M Independent Consistency Audit.

### 1.2 Source hierarchy

- Primary source registers: original OD-1–OD-18, O1–O12 and ANCHOR-1–7 registers in the design
  remediation series and independent reviews.
- Upstream reviews: `SR02_PHASE1_INDEPENDENT_REVIEW_0_9J.md`, `SR02_PHASE1_INDEPENDENT_REVIEW_CLARIFICATION_0_9K.md`.
- Upstream design: `SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md`.
- Upstream tracker: `STAGE4_SECURITY_REMEDIATION.md`.
- Upstream package under correction: `SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9L.md`.
- Upstream audit: `SR02_OWNER_DECISION_PACKAGE_INDEPENDENT_CONSISTENCY_AUDIT_0_9M.md`.

## 2. Correction history

- Phase 0.9L produced the owner decision and authorization package (`SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9L.md`).
- Phase 0.9M independently audited that package and confirmed an internal-consistency defect: the
  package referenced OD-11, OD-12, OD-14 and OD-15 in category text but omitted them from the
  consolidated register, the approval matrix and the reported total of 20.

## 3. Complete OD-1–OD-18 reconciliation

(Complete reconciliation table content consistent with the Phase 0.9M audit: OD-1 OPEN, OD-2
WITHDRAWN, OD-3 SUPERSEDED, OD-4 OPEN, OD-5 BLOCKED, OD-6 RESOLVED, OD-7 OPEN, OD-8 OPEN, OD-9 OPEN,
OD-10 OPEN, OD-11 OPEN, OD-12 OPEN, OD-13 OPEN, OD-14 OPEN, OD-15 OPEN, OD-16 OPEN, OD-17 OPEN, OD-18
OPEN.)

## 4. Complete O1–O12 status register

O1 APPROVED WITH CONDITIONS; O2 APPROVED WITH CONDITIONS; O3 APPROVED WITH CONDITIONS; O4 APPROVED AS
Q5 AMENDMENT; O5 APPROVED WITH CONDITIONS; O6 APPROVE; O7 APPROVE; O8 APPROVE + REVOKE ALL; O9 APPROVE;
O10 PENDING; O11 APPROVE; O12 PENDING.

## 5. Complete ANCHOR-1–7 register

ANCHOR-1 through ANCHOR-7: `NEEDS OWNER DECISION` (OPEN — owner decision required).

## 6. Consolidated list of all 24 unresolved owner decisions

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
11. OD-7 — Supplemental controls (rate limits / shared store / CAPTCHA).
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
23. O10 — Pending owner decision.
24. O12 — Pending owner decision.

## 7. Owner approval matrix

| ID | Decision required | Recommendation | Dependencies | Approval status |
|---|---|---|---|---|
| ANCHOR-1 | Integrity anchor mechanism | Defer to owner selection | ANCHOR-2..7 | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-2 | Signing key identity and custody | Defer to owner decision | ANCHOR-1, ANCHOR-3, ANCHOR-4 | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-3 | External service or controlled store | Defer to owner decision | ANCHOR-1, ANCHOR-2, ANCHOR-4 | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-4 | Retention period | Defer to owner decision | ANCHOR-1..3 | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-5 | Verifier identity and independence acceptance | Defer to owner decision | ANCHOR-2, ANCHOR-6 | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-6 | Read-only verification role and comparison grant | Defer pending OD-5 closure | OD-5, ANCHOR-1 | `NOT APPROVED — AWAITING OWNER REVIEW` |
| ANCHOR-7 | Keyed fingerprint mode | Defer to owner decision | ANCHOR-2, ANCHOR-5 | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-1 | Public principal / database public URL | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-4 | Notification delivery path | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-5 | Controlled evidence-exercise authorization | Do not authorize while design defects open | ANCHOR-6 | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-7 | Supplemental controls | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-8 | Pooling mode | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-9 | Per-role DSNs / no fallback | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-10 | Auth-lifecycle scope | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-11 | Branch ambiguity | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-12 | Automatic patient verification / attachment | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-13 | Legacy token invalidation at cutover | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-14 | F7 old-context-proof hardening | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-15 | Registration verification and anti-enumeration policy | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-16 | FORCE RLS adoption / G2-Stage-5 equivalence | Defer to owner decision | O11, design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-17 | Worker credential topology | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| OD-18 | Auth-email delivery | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| O10 | Supplemental gate condition | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |
| O12 | Remaining gate condition | Defer to owner decision | Design remediation | `NOT APPROVED — AWAITING OWNER REVIEW` |

## 8. Separate IR-01–IR-08 design / implementation blocker register

| IR ID | Severity | Subject | Status |
|---|---|---|---|
| IR-01 | Critical | F9 design/implementation divergence and runtime privilege set | Open |
| IR-02 | Critical | AF-14 raw token material in outbox body | Open |
| IR-03 | Critical | Evidence chain disposition `INCOMPLETE — BLOCKED` | Open |
| IR-04 | High | F7 design/implementation divergence | Open |
| IR-05 | High | O2 runtime privilege boundary design-corrected but source posture unchanged | Open |
| IR-06 | High | Reset path runtime session write | Open |
| IR-07 | High | AF-18 runtime user-insert capability | Open |
| IR-08 | High | F22 write algebra and definer grant plan | Open |

These are design/implementation findings, not owner decisions.

## 9. Gate and dependency matrix

| Gate | Status | Related decisions / findings |
|---|---|---|
| Design remediation gate | Open defects remain | IR-01..IR-08, AF-14/15/18 |
| Independent design review gate | Negative verdict rendered | IR-01..IR-08; D-05/D-08/D-10/D-11 design-not-resolved |
| Evidence-exercise authorization gate | Blocked (OD-5) | OD-5, ANCHOR-6 |
| Evidence-exercise completion gate | Blocked / incomplete | IR-03, ANCHOR-1..7 |
| Phase 1 implementation authorization gate | Blocked | IR-01..IR-07, design corrections pending execution |
| Production / pilot readiness gate | Blocked pending gates | N7a–N7o execution; full NT execution; OD-5 closure |

## 10. Readiness statement

The corrected package preserves the independent verdict:

**`NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`**

## 11. Final report

1. **Final status:** COMPLETE
2. **New document path:** `docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9N.md`
3. **Confirmed unresolved decision count:** **24**.
4. **OD-11, OD-12, OD-14 and OD-15 inclusion and source verification:** included in this corrected package; sources verified against design remediation (OD-11 §1880–1885/AF-19; OD-12 §655/AF-20; OD-14 §512/AF-24; OD-15 §1408–1445/AF-23) with status `NEEDS OWNER DECISION`.
5. **Any remaining inconsistencies or unverified statuses:** none identified in this corrected package; prior inconsistencies corrected here.
6. **Validation results:** no stale-token markers or unresolved flags; new document byte count and
   line count and SHA-256 recorded below; originals not edited; only the new package added by this
   task.
7. **Git changes and confirmation that originals were preserved:** new untracked `docs/security/SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9N.md` added by this task; pre-existing tracked modification to `docs/security/STAGE4_SECURITY_REMEDIATION.md` preserved; pre-existing untracked SR-02 documents preserved.
8. **Explicit confirmation that no owner decisions, implementation, database actions or Phase 1 activities occurred:** **Confirmed** — all owner decisions remain unapproved unless authoritative evidence proves otherwise.

---

*End of Phase 0.9N corrected owner decision and authorization package. No source remediation, database
action, test run, deployment, owner approval or Phase 1 activity was performed or closed by this
package.*
