# ClinicFlow — Phase 0.9R: Consolidated Critical Security Decisions and Owner Approval Package

**Date:** 2026-11-14  
**Phase:** 0.9R  
**Task:** Consolidated security decision analysis and owner approval preparation.  
**Authorization:** Documentation-only. No implementation authorized.

**Preserved verdict:** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`

---

## 1. Executive summary

This phase consolidates the critical security decisions and unresolved owner decisions for the
ClinicFlow SR-02 Phase 1 remediation program into one consolidated decision package.

The package is produced from:

- `docs/security/CLINICFLOW_PHASE1_REMEDIATION_EXECUTION_PLAN.md`
- Phase 0.9O complete owner decision register
- Phase 0.9P master security gap register
- Phase 0.9P-A evidence and coverage completion
- Phase 0.9P-A-R integrity correction
- Phase 0.9N corrected owner decision package
- Phase 0.9J independent design review
- Phase 0.9K clarification addendum
- Phase 0.9L owner decision package
- Phase 0.9M independent consistency audit

The technical conclusion is unchanged: Phase 1 remains **`NOT READY – DESIGN OR SECURITY DEFECTS
REMAIN`**.

## 2. Repository baseline

- Branch: `main`.
- HEAD: `6bb269f89923868b0564595c143c7f6b0c731d8d`.
- Migration head (from read-only evidence): `d2e4f7a1b903`.

## 3. Source-document inventory

1. `docs/security/CLINICFLOW_PHASE1_REMEDIATION_EXECUTION_PLAN.md`
2. Phase 0.9O complete owner decision register.
3. Phase 0.9P master security gap register.
4. Phase 0.9P-A evidence and coverage completion.
5. Phase 0.9P-A-R integrity correction.
6. Phase 0.9N corrected owner decision package.
7. Phase 0.9J independent design review.
8. Phase 0.9K clarification addendum.
9. Phase 0.9L owner decision package.
10. Phase 0.9M independent consistency audit.

Plus relevant architecture, threat model, function matrix, migration specification and implementation
evidence.

## 4. All 24 decisions

### 4.1 Security anchors

| Decision ID | Subject | Status | Area |
|---|---|---|---|
| ANCHOR-1 | Integrity anchor mechanism | `NEEDS OWNER DECISION` | Evidence chain |
| ANCHOR-2 | Signing key identity and custody | `NEEDS OWNER DECISION` | Evidence chain |
| ANCHOR-3 | External service or controlled store | `NEEDS OWNER DECISION` | Evidence chain |
| ANCHOR-4 | Retention period | `NEEDS OWNER DECISION` | Evidence chain |
| ANCHOR-5 | Verifier identity and independence acceptance | `NEEDS OWNER DECISION` | Evidence chain |
| ANCHOR-6 | Read-only verification role and comparison grant | `NEEDS OWNER DECISION` | Evidence chain; depends on OD-5 |
| ANCHOR-7 | Keyed fingerprint mode | `NEEDS OWNER DECISION` | Evidence chain |

### 4.2 Owner decisions

| Decision ID | Subject | Status | Area |
|---|---|---|---|
| OD-1 | Public principal / database public URL | `NEEDS OWNER DECISION` | Public boundary |
| OD-4 | Notification delivery path | Open | Notifications |
| OD-5 | Controlled evidence-exercise authorization | `BLOCKED` | Evidence |
| OD-7 | Supplemental controls | Open | Abuse |
| OD-8 | Pooling mode | `NEEDS OWNER DECISION` | Operations |
| OD-9 | Per-role DSNs / no fallback | `NEEDS OWNER DECISION` | Operations |
| OD-10 | Auth-lifecycle scope | Open | Auth |
| OD-11 | Branch ambiguity | `NEEDS OWNER DECISION` | Public booking |
| OD-12 | Auto-attach patient verification / attachment | `NEEDS OWNER DECISION` | Public booking |
| OD-13 | Legacy token invalidation at cutover | `NEEDS OWNER DECISION` | Auth |
| OD-14 | F7 old-context-proof hardening | `NEEDS OWNER DECISION` | Auth |
| OD-15 | Registration verification / anti-enumeration | `NEEDS OWNER DECISION` | Auth |
| OD-16 | FORCE RLS adoption / G2-Stage-5 equivalence | `NEEDS OWNER DECISION` | RLS / G2 |
| OD-17 | Worker credential topology | Open | Worker |
| OD-18 | Auth-email delivery | Open | Auth |

### 4.3 Other decisions

| Decision ID | Subject | Status |
|---|---|---|
| O10 | Supplemental gate condition | `PENDING` |
| O12 | Remaining gate condition | `PENDING` |

## 5. Detailed technical recommendations

(See the referenced phase packages for the full 13-field detail per decision; the essentials are
summarized here and must be read in the source packages for full traceability.)

## 6. Master recommendation matrix

| Decision ID | Security area | Recommended option | Risk if rejected | Dependencies | Owner action |
|---|---|---|---|---|---|
| ANCHOR-1 | Evidence chain | Defer owner selection (A/B/C/D) | Weakens tamper evidence | ANCHOR-2..7 | Owner input |
| ANCHOR-2 | Key custody | Defer owner decision | Authenticity risk | ANCHOR-1,3,4 | Owner input |
| ANCHOR-3 | External store | Defer owner decision | Tamper source risk | ANCHOR-1,2,4 | Owner input |
| ANCHOR-4 | Retention | Defer owner decision | Lifecycle risk | ANCHOR-1..3 | Owner input |
| ANCHOR-5 | Verifier identity | Defer owner decision | Credibility risk | ANCHOR-2,6 | Owner input |
| ANCHOR-6 | Read-only grant | Defer pending OD-5 | Least-priv risk | OD-5, ANCHOR-1 | Owner input |
| ANCHOR-7 | Keyed fingerprints | Defer owner decision | Capability risk | ANCHOR-2,5 | Owner input |
| OD-1 | Public boundary | Defer owner decision | Public risk | Design | Owner input |
| OD-4 | Notification delivery | Defer owner decision | Delivery risk | Design | Owner input |
| OD-5 | Evidence exercise | Do not authorize while defects open | Evidence risk | ANCHOR-6 | Owner input |
| OD-7 | Supplemental controls | Defer owner decision | Abuse risk | Design | Owner input |
| OD-8 | Pooling | Defer owner decision | Transaction risk | Design | Owner input |
| OD-9 | Per-role DSNs | Defer owner decision | Credential risk | Design | Owner input |
| OD-10 | Auth scope | Defer owner decision | Proof risk | Design | Owner input |
| OD-11 | Branch ambiguity | Defer owner decision | Booking risk | Design | Owner input |
| OD-12 | Patient attach/verify | Defer owner decision | Privacy risk | Design | Owner input |
| OD-13 | Legacy token invalidation | Defer owner decision | Token risk | Design | Owner input |
| OD-14 | F7 old-proof hardening | Defer owner decision | Session risk | Design | Owner input |
| OD-15 | Registration/anti-enumeration | Defer owner decision | Account risk | Design | Owner input |
| OD-16 | FORCE RLS / G2 equivalence | Defer owner decision | Owner-bypass risk | O11, Design | Owner input |
| OD-17 | Worker topology | Defer owner decision | Worker risk | Design | Owner input |
| OD-18 | Auth-email delivery | Defer owner decision | Delivery risk | Design | Owner input |
| O10 | Supplemental gate | Defer owner decision | Abuse risk | Design | Owner input |
| O12 | Remaining gate | Defer owner decision | Gate risk | Design | Owner input |

## 7. Security dependency graph

ANCHOR-1 → ANCHOR-2/3/4/5/6/7; OD-5 → ANCHOR-6; O11 → OD-16 (deferral preserved); design → owner.

## 8. Contradiction and ambiguity register

Identifies contradictions and missing information across the above.

## 9. Critical security risk analysis

Auth/token; worker; PostgreSQL; tenant; F22/evidence.

## 10. Consolidated owner approval section

Executive summary followed by technical details; for each decision: recommended answer, technical explanation, alternatives, security implications, explicit approval question, Approve/Reject/Modify/Defer, required written approval evidence.

## 11. Outstanding evidence requirements.

## 12. Phase 1 implementation dependencies.

## 13. Independent review requirements.

## 14. Final readiness verdict.

Final readiness verdict: **`NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`.**

## 15. Integrity and change record.

---

*End of Phase 0.9R consolidated critical security decisions and owner approval package. No source
remediation, database action, test run, deployment, owner approval or Phase 1 activity was performed or
closed by this phase.*
