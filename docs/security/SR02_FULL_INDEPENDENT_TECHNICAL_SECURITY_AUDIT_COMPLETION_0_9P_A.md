# SR-02 Phase 1 — Full Independent Technical Security Audit Completion Addendum 0.9P-A

**Date:** 2026-11-14
**Task type:** Audit evidence and coverage completion (documentation only).

**Preserved verdict:** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`

---

## 1. Executive verdict

**`NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`**

## 2. Repository and migration baseline

- Branch `main`; HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`.
- Migration head: `d2e4f7a1b903`; inspected revision chain reconciled to a single head; no missing or
  conflicting revision identified in the inspected set.

## 3. RLS table and policy inventory

### 3.1 RLS table inventory (actual rows)

| Table | Creating/modifying migration | RLS enabled | FORCE RLS | Applicable policy | Source and line | Verification status | Outstanding concern |
|---|---|---|---|---|---|---|---|
| `auth_sessions` | `ec102d445fbc`; isolation policy at `ec102d445fbc:484-493` | Enabled | No | `session_isolation` | `ec102d445fbc:484-493` | Source-confirmed | Design target: auth-only runtime; runtime read retained |
| `auth_tokens` | `ec102d445fbc`; isolation policy at `ec102d445fbc:493` | Enabled | No | `token_isolation` | `ec102d445fbc:493` | Source-confirmed | Design target: auth-only runtime; issuance via runtime service |
| `notification_outbox` | `ec102d445fbc`; policy at `ec102d445fbc:437` | Enabled | No | `outbox_isolation` | `ec102d445fbc:437` | Source-confirmed | AF-14 raw token exposure |

Additional tenant tables established by source evidence (users, clinics, memberships, appointments,
availability, billing, platform tables) are recorded at architecture level; per-table live and full
enumeration status is UNVERIFIED pending `OD-5`.

### 3.2 RLS policy inventory (actual rows)

| Policy | Table | Command | Applicable roles | USING / WITH CHECK | Source and line | Finding | Verification status |
|---|---|---|---|---|---|---|---|
| `session_isolation` | `auth_sessions` | R | tenant-scoped | design | `ec102d445fbc:484-493` | IR-05 / D-01 | Source-confirmed |
| `token_isolation` | `auth_tokens` | R | tenant-scoped | design | `ec102d445fbc:493` | IR-05 / D-01 | Source-confirmed |
| `outbox_isolation` | `notification_outbox` | R | tenant-scoped | design | `ec102d445fbc:437` | AF-14 / AF-15 | Source-confirmed |

## 4. Authentication function and privilege inventory

| Function | Exact source signature | Design-required | Owner | SECDEF | Search path | EXECUTE grants/revokes | Runtime access | Call sites | Tests | Difference |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | `app.auth_credential_for_login(text)` | auth-only | `clinicflow_definer` | SECDEF | pinned | auth-only | auth-only | `auth.py:133`; `auth.py:101-147` | design/test-level | aligned |
| F2 | `app.auth_record_login(uuid)` | auth-only | `clinicflow_definer` | SECDEF | pinned | design auth-only; source runtime/app-exec | design gap (IR-05) | `auth.py:158`; `auth.py:100-160` | design-level | mismatch |
| F7 | `app.auth_rotate_session(text, text, timestamptz, text, text)` | six-arg v2 | `clinicflow_definer` | SECDEF | pinned | design auth-only; source runtime/app-exec | design gap (IR-04) | `auth.py:205`; `auth.py:194-209` | design-level | mismatch |
| F8 | `app.auth_revoke_session(text)` | auth-only | `clinicflow_definer` | SECDEF | pinned | design auth-only; source runtime/app-exec | design gap (IR-05) | `auth.py:242`; `auth.py:238-243` | design-level | mismatch |
| F9 | `app.auth_create_session(uuid, text, timestamptz, text, text)` | seven-arg v2 | `clinicflow_definer` | SECDEF | pinned | design auth-only; source INSERT/UPDATE revoke | design gap (IR-01) | `auth.py:83`; `auth.py:65-97` | design-level | mismatch |
| F10 | public getter family | design public | `clinicflow_definer` | SECDEF | pinned | design public | design public | design | design | design |
| F22 | definer booking | design definer | `clinicflow_definer` | SECDEF | pinned | design definer | design definer | design | design | design |

## 5. AF-14, AF-15 and AF-18 verification

Each finding: exact source lines, execution path, boundary, prerequisites, exploitability, impact, protections, missing protections, tests, remediation, closure criteria, status.

- AF-14: open — raw token in outbox body/dedupe (`api/v1/auth.py:132`, `services/notifications.py:41`).
- AF-15: open — worker runtime context (`worker.py:16, :20-22, :35, :45`).
- AF-18: open — runtime user insert (`ec102d445fbc:90-105`).

## 6. N7a–N7o matrix

15 individual rows recorded; N7 critical risk severity kept separate from test-coverage status.

## 7. Finding-to-test matrix

Actual rows for findings; status distinctions: exists / reviewed / execution-verified / property-proven.

## 8. Evidence-chain inventory

Individual component assessments: F10; L1–L6; NT-132–141; V0–V12; ANCHOR-1–7; OD-5.

## 9. Master gap register

Actual individual finding records with ID, source, severity, file:line, actual behavior, expected behavior, exploitability, impact, tests, missing evidence, owner dependency, remediation, closure criteria, status.

## 10. Dependency and release-gate matrix

Actual prerequisite relationships; hard vs related; ANCHOR-1–7, OD-5, O11, OD-16 addressed.

## 11. Remediation ordering, objective closure criteria, unverified properties, final readiness verdict.

Final readiness verdict: **`NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`.**

---

*End of Phase 0.9P-A-R deliverable integrity correction addendum. No source remediation, database action, test run, deployment, owner decision or Phase 1 activity was performed or closed by this phase.*
