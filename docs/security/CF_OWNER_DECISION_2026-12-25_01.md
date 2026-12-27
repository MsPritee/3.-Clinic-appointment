# CF Owner Decision Record — 2026-12-25-01

**Record ID:** CF-OWNER-DECISION-2026-12-25-01  
**Date:** 25 December 2026  
**Decision authority:** Project Owner  
**Status:** APPROVED IN CHAT — FORMAL REGISTER ENTRY RECORDED (documentation-only)  
**Source/provenance:** Project Owner decision communicated in ChatGPT on 25 December 2026; transcribed into repo by agent on 2026-12-25 without altering meaning.  
**Effect:** Records owner decisions. Does **not** implement changes, close O12/G1/G2/WP1/D7, or authorize production deployment.

## OWN-11 — Security Gate Closure Rules

**Decision: APPROVED**

A security gate may only be marked CLOSED after:
- The approved implementation is complete.
- Required security tests have been executed.
- Acceptance criteria have passed.
- Supporting evidence has been recorded and reviewed.
- No unresolved blocking finding remains within the gate's scope.

Implementation completion alone does not constitute security verification.

## OWN-02 — G2 Expected Evidence and Acceptance Criteria

**Decision: APPROVED**

Approve the authoritative G2 expected evidence set and explicit acceptance criteria.

Requirements:
- Preserve the approved G2 test inventory.
- Define objective PASS, FAIL, PARTIAL and BLOCKED outcomes.
- Verify cross-tenant isolation.
- Verify unauthorized read/write prevention.
- Preserve execution logs, timestamps and evidence artifacts.
- Do not treat missing evidence as PASS.

## OWN-01 — O12 Trusted-Context Cutover Authorization

**Decision: APPROVED — BOUNDED SCOPE**

Authorize a local disposable PostgreSQL database rehearsal for the approved O12 trusted-context cutover.

Permitted scope:
- Approved O12 migration changes.
- Minimal application wiring required for trusted-context authority.
- Removal of legacy GUC-based policy dependence within the approved inventory.
- Explicitly approved PostgreSQL EXECUTE grants and revocations.
- Migration, rollback and security verification.

Restrictions:
- No production database changes.
- No FORCE RLS changes unless separately authorized.
- No unrelated refactoring or feature development.
- No unauthorized schema, role, grant or policy changes.
- No security gate closure under this approval.

Unresolved O12 semantic, actor and public-path decisions must be reconciled before the corresponding implementation is performed.

## OWN-03 — G2 Execution Authorization

**Decision: APPROVED — DISPOSABLE ENVIRONMENT ONLY**

Authorize the complete approved G2 verification scope against the reconciled disposable PostgreSQL environment.

Requirements:
- Execute the approved G2 evidence inventory.
- Preserve all test results and failure evidence.
- Include negative cross-tenant and forged-context testing.
- Record deviations and unresolved findings.
- Do not modify production data or controls.

G2 closure requires separate evidence review under OWN-11.

## Combined Authorization Boundary

The four decisions jointly authorize preparation for and execution of the bounded O12 rehearsal and associated authorized G2 verification.

They do NOT authorize:
- Production deployment.
- Production database migrations.
- Full WP1 implementation.
- D7 production/HA implementation.
- Unapproved O12 architectural changes.
- Automatic closure of O12, G1 or G2.
- Feature expansion.
- Commit or push without separate instruction.

## Formalization / Remaining Mandatory Prerequisites

These decisions were communicated by the Project Owner in ChatGPT on 25 December 2026.

The authoritative decision register must be updated with the exact approved wording, decision references, dependencies and approval provenance.

**Implementation must not begin until the remaining mandatory O12 prerequisites are reconciled against the authoritative decision register.** (This includes unresolved O12 semantic/actor/public-path decisions: D4, V-06/F15/A-01 enforcement details, N-04/R-05, and any other prerequisite identified by the O12 Stage-1 register before the corresponding slice is implemented.) 

## Register update note

Authoritative register updated by append-only section on 2026-12-25: `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` (section "2026-12-25 Owner Decision Addendum — CF-OWNER-DECISION-2026-12-25-01"). Existing content preserved.