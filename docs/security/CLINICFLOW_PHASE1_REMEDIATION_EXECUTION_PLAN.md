# ClinicFlow — Phase 1 Security Remediation Execution Plan

**Date:** 2026-11-14
**Task type:** Remediation planning only; no implementation authorized.

**Preserved verdict:** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`

---

## 1. Establish current repository state

- Branch `main`; HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`.
- Migration head: `d2e4f7a1b903`.
- Source, migration, test and design inspection performed for known findings.
- No production access or database connection performed.
- Preserve existing modifications and untracked files.

## 2. Consolidated known findings

| Finding | Severity | Source | Affected source location | Status | Proposed remediation |
|---|---|---|---|---|---|
| AF-14 | Critical | AF-14 / 0.9D | `backend/app/api/v1/auth.py:124-137, :132, :137`; `backend/app/services/notifications.py:23-48, :41, :44` | Open | Redact token before enqueue; hash-only outbox |
| AF-15 | Critical | AF-15 / 0.9D | `backend/app/worker.py:16, :20-22, :35, :45` | Open | Worker context/credential isolation; OD-17 |
| AF-18 | High | AF-18 / 0.9D | `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:90-105` | Open | Revoke runtime user DML; IR-07 |
| IR-01 | Critical | F9 / 0.9J | `d2e4f7a1b903:33-38, :73-83, :238-242` | Open | Implement F9 seven-arg v2; revoke full privilege set |
| IR-03 | Critical | F10 / 0.9J | anchors; OD-5 | Open | Complete evidence chain; OD-5 closure; anchors |
| IR-04 | High | F7 / 0.9J | `d9c2e4b17f60:65-68, :129-215; auth.py:194-209` | Open | Implement F7 six-arg v2 |
| IR-05 | High | O2 / 0.9C | `d9c2e4b17f60:586-590; e4b7c1d9a206:220-230` | Open | Move F2/F7/F8 to auth-only; revoke runtime auth |
| IR-06 | High | Reset / 0.9C | `auth.py:277-297, :293` | Open | Move reset to auth-only lifecycle |
| IR-07 | High | AF-18 / 0.9D | `ec102d445fbc:90-105` | Open | Revoke runtime user DML |
| IR-08 | High | F22 / D-05 | `d9c2e4b17f60:612-676` | Open | Specify F22 write algebra; definer grants |
| N7 | Critical design | S11 / D-01 | design + source posture | Open design | Close O2; runtime-principal tests N7a–N7o |
| D-05 | High | F22 / 0.9C | design | Open | Specify F22 algebra |
| D-08 | Medium | Public boundary / 0.9C | design | Open | Resolve policy scope |
| D-10 | Medium | Notification / 0.9C | design | Open | Notification delivery |
| D-11 | Medium | Readiness / 0.9C | `health.py:29-69` | Open | Probe all engines |
| RLS/worker gaps | Medium/High | design | source | Open | Per-stage handling |

## 3. Remediation sequencing

### Stage 0 — Authorization and prerequisites

1. Findings addressed: IR-03, OD-5 prerequisite chain, ANCHOR decisions.
2. Components: evidence stack, owner decisions.
3. Design decisions: owner.
4. Owner approvals: OD-5, ANCHOR-1..7, OD-16, O10/O12.
5. Implementation changes: none anticipated (authorization only).
6. Tests: none (authorization).
7. Negative/adversarial: none.
8. Rollback: none.
9. Evidence for closure: owner decisions + live DB.
10. Exit criteria: owner approvals.

### Stage 1 — Critical authentication and token-exposure defects

1. Findings addressed: AF-14, AF-15, IR-01, IR-03.
2. Components: auth API/outbox, F9, worker gate, evidence.
3. Design decisions: F9 v2, redaction, worker gate.
4. Owner approvals: OD-10, OD-17, OD-5/anchors.
5. Implementation changes: F9 migration/function, token redaction, worker context.
6. Tests: redaction, F9 v2, worker fail-closed.
7. Negative/adversarial: token replay, raw-token read.
8. Rollback: migration reversible; token redaction additive.
9. Evidence for closure: executed tests + live DB.
10. Exit criteria.

### Stage 2 — Privilege and SECURITY DEFINER corrections

1. Findings addressed: IR-04, IR-05, IR-06, IR-07, AF-18, IR-08.
2. Components: F2/F7/F8/F9 grants, definer, runtime roles, reset.
3. Design decisions: O2/O3, definer grants, reset.
4. Owner approvals: OD-1, OD-8, OD-9, OD-10, OD-16, O10/O12.
5. Implementation changes: grant migrations, definer grants, reset function.
6. Tests: privilege, function-signature, cross-tenant.
7. Negative/adversarial: runtime deny checks.
8. Rollback: reversible migrations.
9. Evidence for closure: migration post-checks + executed negative tests.
10. Exit criteria.

### Stage 3 — Worker context and credential isolation

1. Findings addressed: AF-15, IR-08, D-05.
2. Components: worker, outbox, definer.
3. Design decisions: AF-15 closure, OD-17.
4. Owner approvals: OD-17, OD-5.
5. Implementation changes: worker context.
6. Tests: fail-closed worker.
7. Negative/adversarial: no-context worker denial.
8. Rollback: worker disable.
9. Evidence for closure: worker gate tests.
10. Exit criteria.

### Stage 4 — Tenant isolation and RLS verification

1. Findings addressed: IR-05, D-08, D-05, RLS gaps.
2. Components: RLS policies, runtime roles, public boundary.
3. Design decisions: O2/O4, OD-1.
4. Owner approvals: OD-1, OD-16, O10/O12.
5. Implementation changes: policy verification, public role.
6. Tests: cross-tenant.
7. Negative/adversarial: cross-tenant.
8. Rollback: reversible.
9. Evidence for closure: executed tests.
10. Exit criteria.

### Stage 5 — Evidence chain, audit verification and owner-controlled release gates

1. Findings addressed: IR-03, F10, OD-5, ANCHOR.
2. Components: verifier, manifest, anchor, OD-5.
3. Design decisions: ANCHOR, owner.
4. Owner approvals: ANCHOR-1..7, OD-5.
5. Implementation changes: none anticipated.
6. Tests: V0–V12.
7. Negative/adversarial: disposition.
8. Rollback: none.
9. Evidence for closure: owner approvals + live DB.
10. Exit criteria.

## 4. Owner decisions

All 24 unresolved owner decisions reconciled from 0.9O: ANCHOR-1..7; OD-1, OD-4, OD-5, OD-7, OD-8, OD-9, OD-10, OD-11, OD-12, OD-13, OD-14, OD-15, OD-16, OD-17, OD-18; O10, O12.

## 5. Test strategy

Map every remediation to tests; no execution during planning; no weakening.

## 6. Risk and release gates

Critical closure; auth security; runtime privilege; tenant isolation; worker activation; OD-5; anchors; owner; production.

## 7. Deliverable

Created: `docs/security/CLINICFLOW_PHASE1_REMEDIATION_EXECUTION_PLAN.md`.

## 8. Strict restrictions

No source/migration/test/DB/production/RLS/worker/owner/Phase1/deploy/Git actions.

## 9. Final report

1. **Final status:** COMPLETE (planning deliverable created; no remediation performed).
2. **Findings independently source-verified:** AF-14, AF-15, AF-18, IR-01, IR-03, IR-04, IR-05, IR-06, IR-07, IR-08, N7, D-05, D-08, D-10, D-11.
3. **Findings requiring further investigation:** design gaps D-02/D-04/D-07/D-09/D-12/D-13/D-14/D-15/D-16/D-17, owner decisions.
4. **Consolidated unique vulnerability count by severity:** Critical — AF-14, AF-15, IR-01, IR-03; High — IR-04–IR-08, AF-18; Medium — D-05/D-08/D-10/D-11.
5. **Remediation stages and dependencies:** Stages 0–5 above.
6. **Owner decisions blocking implementation:** 24 unresolved.
7. **Test plan coverage:** per stage.
8. **Rollback strategy:** per stage.
9. **Production release gates:** per stage.
10. **Deliverable:** `docs/security/CLINICFLOW_PHASE1_REMEDIATION_EXECUTION_PLAN.md`.
11. **Deliverable bytes/lines/SHA:** to be recorded.
12. **Git preservation:** confirmed.
13. **No implementation/prohibited action:** Confirmed.

---

*End of Phase 0.9Q Phase 1 Remediation Execution Plan. No source remediation, database action, test run, deployment, owner decision or Phase 1 activity was performed or closed by this phase.*
