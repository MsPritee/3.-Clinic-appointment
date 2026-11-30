# ClinicFlow Documentation Index

This file is a navigation aid only. It does not create, replace, narrow or expand
any owner decision. The authoritative source for O12/V-11/A-01/F15/72c/G2
governance is
`docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`.

## Authority boundary

- State 1 only; States 2 and 3 are not reached.
- O12 implementation is not authorized.
- V-11 technical closure remains open.
- A-01 enforcement remains open.
- F15 implementation is not authorized.
- Scenario 72c execution is blocked pending separate authorization.
- G2 remains OPEN: 0 PASS, 3 FAIL, 3 PARTIAL, 1 BLOCKED, 13 NOT RUN.

Do not use a historical review, archived draft or engineering recommendation as
an owner decision.

## Start here by topic

| Topic | Current starting point |
|---|---|
| O12 / V-11 / A-01 / F15 / 72c / G2 decisions | `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` |
| G2 evidence status | `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md` |
| Trusted identity and RLS security design | `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md`, `docs/security/RLS_HARDENING_DESIGN.md` |
| Stage 4 privileged-function review | `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md` |
| Stage 4 remediation record | `docs/security/STAGE4_SECURITY_REMEDIATION.md` |
| Architecture evolution and F-5 feasibility | `docs/architecture-evolution/F5D_CONSOLIDATED_ARCHITECTURE_FEASIBILITY_REVIEW.md` |
| Backend evolution roadmap | `docs/architecture-evolution/backend-evolution/12_FINAL_BACKEND_EVOLUTION_SUMMARY.md` |
| Phase 1 public booking acceptance | `docs/architecture-evolution/backend-evolution/phase-1-public-booking/13_PHASE_1_FORMAL_ACCEPTANCE_RECORD.md` |
| Production-level plan | `docs/PLAN/CLINICFLOW_PRODUCTION_LEVEL_PLAN.md` |
| Manual testing | `docs/testing/CLINICFLOW_MANUAL_TESTING_HANDBOOK.md` and `docs/qa/` |
| Repository audits | `docs/audit/` and `docs/audits/` |
| Archived and superseded working documents | `Rustbeam/ARCHIVE_INDEX.md` |

## Active versus archived

Documents that remain active may include historical review language where the
authoritative register explicitly references them as evidence. Do not move them
merely because they describe earlier findings.

Superseded working documents that were moved during this housekeeping action are
listed in `Rustbeam/ARCHIVE_INDEX.md`. Every move is recorded in
`Rustbeam/HOUSEKEEPING_LOG.md`.

## Link and reference convention

Many documents cite paths in backticks rather than Markdown links. When using a
path from this index, verify that the target still exists. If a cited historical
path is absent, check `Rustbeam/ARCHIVE_INDEX.md` before assuming the evidence is
lost.
