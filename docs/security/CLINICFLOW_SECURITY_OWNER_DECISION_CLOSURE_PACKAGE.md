# ClinicFlow — Security Owner Decision Closure Package

**Date:** 2026-12-25  
**Mode:** Read-only / documentation only. No code, DB object, migration, role, grant, RLS, config, or security-control change. No gate closed.  
**Purpose:** Prepare exact owner approvals required before any security remediation implementation begins.  
**Inputs:** `docs/security/CLINICFLOW_POST_COMPETITOR_SECURITY_CONSOLIDATION.md`, `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`, `docs/security/CLINICFLOW_PHASE0_9U_OWNER_DECISION_REGISTER_AND_AUTHORIZATION_PREPARATION.md`, `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md`, `docs/security/CF_O12_STAGE0_EVIDENCE.md`, `docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md`, `docs/security/CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md`, `docs/security/CLINICFLOW_OVERALL_PROJECT_STATUS_AND_READINESS_AUDIT.md`, `docs/architecture-evolution/WP1_REVISION5_ERRATA_SIX_NARROW_POSTGRESQL_CORRECTNESS_CLARIFICATIONS.md`.

## 1. Executive summary

ClinicFlow is **NOT production-safe**. The competitor research did not reveal a security model to copy; it confirmed that ClinicFlow must win by provable isolation/correctness.

The minimum safe remediation path is blocked by owner decisions, not by missing feature ideas. The first implementation must be **O12 trusted-context cutover rehearsal + evidence** on a disposable DB — but only after explicit owner decisions below.

**Decision rule:** "Approved" means owner accepted a documented direction. "Implementation authorized" means a specific bounded change may be executed. "Verified" means evidence was captured and independently reviewed. These are separate states.

## 2. Existing approvals (already recorded)

| ID | Recorded decision | Scope of approval | What it does NOT authorize |
|---|---|---|---|
| D1 (O12 metadata) | Current head `b5c100000001`; `d2e4f7a1b903` historical checkpoint (per O12 register) | Documentation/baseline interpretation | No schema/migration/runtime change |
| D2 (O12 metadata) | 28 RLS-enabled relations / 33 policies / 0 forced accepted as current baseline fact (per O12 register) | Documentation/baseline interpretation | No RLS/policy change |
| D5 (O12 evidence scope) | Read-only evidence collection scope recorded | Evidence-only | No implementation |
| D7 (O12 metadata/reporting) | Reporting correction approved (per register) | Documentation | No implementation |
| OD-5 (Phase 0.9) | Local disposable DB evidence collection only (2026-11-25) | Evidence collection on disposable DB | No production DB, no implementation, no gate closure |
| ANCHOR-2 | Narrow approval (key identity/custody direction) recorded; not implementation authorization | Decision direction only | No key deployment, no code/config change |
| V11-G1/T1/C1/R1, A01-1, F15-1, 72C-1 | Owner-confirmed wording recorded in O12 register | Policy/design direction | No implementation, no scenario execution, no gate closure |
| O1-O9/O11 (Phase 0.9) | Recorded in Phase 0.9 decision record (historical) | Directional/conditional | No Phase 1 implementation authorization |

## 3. Pending decisions (must be resolved before implementation)

| Decision ID | Area | Pending decision | Why needed | Blocks |
|---|---|---|---|---|
| OWN-01 | O12 | D3: final O12 resolution/implementation authorization boundary for Stage-2 trusted-context cutover | O12 register states implementation NOT AUTHORIZED | O12 cutover |
| OWN-02 | G2 | Accept G2 expected-set reconciliation (head `b5c100000001`, 33 policies, 28 RLS-enabled, 0 forced; criteria update) | G2-01/02/03 fail on old expected set | G2 closure |
| OWN-03 | G2 | G2 evidence scope and environment (disposable DB only; which suites required) | OD-5 was narrow; G2-05..20 still NOT RUN | G2 execution |
| OWN-04 | O12 rollout | N-02 readiness infrastructure minimum (manifest/registry/heartbeat/cutover tool) or explicit limited-scope alternative for disposable rehearsal only | Register marks unresolved | Any non-rehearsal rollout |
| OWN-05 | O12 semantics | D4 suspended-clinic membership semantics | Affects policy/helper behavior | Policy/helper cutover |
| OWN-06 | O12 actor | V-06/F15 trusted actor cutover + A-01 enforcement form/mismatch mapping/rejection audit | Platform actor provenance open | Platform/admin path closure |
| OWN-07 | O12 public path | N-04/R-05 Option A/B for public write enforcement | Public surface policy choice | Public policy hardening |
| OWN-08 | WP1/D5 | Minimal booking idempotency contract for pilot (scope key, payload hash, TTL, conflict response, unknown outcome) | Prevent double-booking/ambiguous retries | Booking correctness slice |
| OWN-09 | WP1/D7 | D7 durability/HA target fact capture + minimum acceptable pilot durability (single-instance, backup/restore, no HA claim) | D7 unknown; production claims unsafe | Pilot/production claims |
| OWN-10 | WP1/I1 | Defer full I1 binding protocol for pilot? allow minimal slice (O12+RLS+uniqueness+idempotency) with explicit residual risk | Full I1 not implemented | Scope control |
| OWN-11 | Evidence | Accept "no gate closure" until evidence pack reviewed | Prevent premature closure | Governance |

## 4. Decision-by-decision approval text (copy/paste)

### OWN-01 — O12 cutover implementation authorization (disposable rehearsal only)
**Approval text:** "I approve O12 Stage-2 trusted-context cutover implementation **only** as a disposable-DB rehearsal/migration-development task. Scope is limited to: new migration(s) and minimal app wiring needed to make trusted context the sole RLS authority for the inventoried policies/functions; no production DB; no FORCE RLS; no unrelated refactor; no gate closure. Implementation may proceed only after OWN-02/03 are recorded. G2 remains OPEN until evidence passes."  
**Consequence:** Enables bounded code/migration work in a later task.  
**Prohibited:** Production rollout, feature work, legacy getter removal without safe sequence, gate closure.

### OWN-02 — G2 expected-set reconciliation
**Approval text:** "I accept the corrected G2 baseline expected set for evidence comparison: migration head `b5c100000001` (historical checkpoint `d2e4f7a1b903`), 29 public relations, 28 RLS-enabled, 0 forced RLS, 33 policies, `alembic_version` RLS off. This is a criteria correction only; it does not close G2."  
**Consequence:** Unblocks G2-01/02/03 re-evaluation.  
**Prohibited:** Treating this as G2 PASS.

### OWN-03 — G2 evidence execution scope
**Approval text:** "I authorize execution of G2 evidence suites G2-05..G2-20 (as applicable) on a local disposable PostgreSQL test environment only, with read-only catalog capture and test transcripts retained under `var/evidence/`. No production data, no production DB, no schema changes except applying existing migrations to the disposable DB."  
**Consequence:** Allows evidence run.  
**Prohibited:** Production access, destructive cleanup of evidence.

### OWN-04 — Rollout readiness minimum
**Approval text:** "For disposable rehearsal only, N-02 full production readiness infrastructure is NOT required. For any staging/production rollout, N-02 manifest/registry/heartbeat/cutover tool and signatories are required before cutover."  
**Consequence:** Rehearsal can proceed; rollout cannot.  

### OWN-05 — Suspended-clinic semantics (D4)
**Approval text (choose one):**  
A) "Suspended clinic blocks all clinic-scoped access including membership/admin reads except platform-admin support paths explicitly approved."  
B) "Suspended clinic blocks patient/public/staff operations but allows active clinic-admin membership reads for recovery/support."  
**Consequence:** Determines helper/policy behavior. Needs tests.

### OWN-06 — Platform actor provenance (V-06/F15/A-01)
**Approval text:** "Platform-admin actions must use a trusted platform context with explicit actor identity bound to verified session; compatibility fallback is disallowed after cutover. A-01 enforcement: deny on mismatch, audit denial with request id and actor/session ids (no secrets)."  
**Consequence:** Enables platform path cutover design/implementation slice.

### OWN-07 — Public write enforcement (N-04/R-05)
**Approval text (choose one):**  
A) "Option A: DB-enforced union predicate (`STAFF(c) OR PUBLIC(c)`) for public write surfaces." (preferred)  
B) "Option B: application-only allowlist with signed risk acceptance and negative DB tests."  

### OWN-08 — Booking idempotency/unknown-commit contract
**Approval text:** "For pilot, every booking mutation requires an idempotency key; server stores scope+key+payload_hash+status+response digest; same key+same payload returns same result; same key+different payload returns 409 conflict; unknown commit/timeout returns `UNRESOLVED_UNKNOWN` and requires reconciliation before retry success claim."  
**Consequence:** Bounds D5 slice.

### OWN-09 — D7 pilot durability boundary
**Approval text:** "Pilot may run only as single-instance PostgreSQL with verified backups/restore and no HA/failover claim. D7 is NOT satisfied for production multi-node/HA; any unknown replication/commit outcome is treated as unresolved."  
**Consequence:** Prevents unsafe HA claims.

### OWN-10 — WP1 scope for pilot
**Approval text:** "Full WP1 I1-A/B/C binding protocol is deferred post-pilot. Pilot minimum is: O12 trusted context + G2 evidence + DB uniqueness constraints + idempotency contract + object-level authz + audit. Residual risk accepted only for pilot scope and documented."  
**Consequence:** Controls complexity; requires explicit residual-risk sign-off.

### OWN-11 — Gate closure rule
**Approval text:** "No O12/G1/G2/WP1/D7 gate may be marked closed without an evidence pack reviewed by owner/independent reviewer."  

## 5. Dependencies (graph)

```text
OWN-02 + OWN-03 + OWN-11
  -> OWN-01 (O12 rehearsal implementation authorization)
    -> O12 cutover rehearsal (disposable DB)
      -> G2 evidence run (G2-05..20)
        -> OWN-05/06/07 resolved for full cutover scope
          -> O12 cutover complete (still not production)
            -> OWN-08 + OWN-10 (booking/WP1 pilot slice)
              -> booking invariants + tests
                -> OWN-09 + OWN-04(prod) + DR evidence
                  -> limited pilot decision
```

## 6. Permitted implementation scope after approvals

| After approval | Permitted | Not permitted |
|---|---|---|
| OWN-02/03/11 | Run G2 evidence on disposable DB; produce reports | Code/schema changes; gate closure |
| OWN-01 (+02/03/11) | Bounded O12 migration/app wiring for trusted-context cutover on disposable DB | Production rollout, unrelated refactor, FORCE RLS, feature work |
| OWN-05/06/07 | Complete O12 policy/helper/actor/public-path decisions in same bounded slice | New features |
| OWN-08/10 | Booking uniqueness/idempotency/unknown-commit slice | Full I1 binding system unless separately approved |
| OWN-09/04(prod) | Staging/prod rollout planning with DR evidence | HA/failover claim without D7 evidence |

## 7. Prohibited changes (until separately authorized)

- No production DB changes.
- No FORCE RLS enablement.
- No role/grant broadening.
- No closure of O12/G1/G2/WP1/D7.
- No feature expansion (WhatsApp/payments/AI/onboarding) before P0 evidence.
- No deletion of audit/idempotency evidence within retention window.

## 8. Verification requirements and acceptance criteria

| Phase | Verification | Acceptance |
|---|---|---|
| Decision closure | Signed owner responses for OWN-01..11 | All required decisions recorded; no ambiguity |
| O12 rehearsal | Migration up/down on disposable DB; policy/function catalog diff; forged-context tests | No caller-controlled GUC authority; app tests pass |
| G2 evidence | G2-01..20 run; artifacts hashed/indexed | Criteria met or explicitly deferred with owner sign-off; no cross-tenant leak |
| Booking slice | Concurrency/race/retry/timeout injection | One commit for conflicting slot; safe replay; unknown outcome surfaced |
| Pilot readiness | Object-authz matrix, auth abuse tests, backup/restore drill | All P0 criteria pass; rollback tested |

## 9. Decisions requiring further technical investigation before approval

- OWN-04 production readiness infra (N-02) — exact tooling/signatory model.
- OWN-06 A-01 enforcement details and V-11 technical closure.
- OWN-09 real deployment PG/HA/topology/fencing facts (D7).
- OWN-10 whether minimal slice is acceptable residual risk for pilot.
- Booking slot uniqueness model for all appointment types/branches/timezones (needs schema review).

## 10. Recommended approval sequence

1. OWN-11 (governance)  
2. OWN-02, OWN-03 (G2 criteria/scope)  
3. OWN-01 (O12 rehearsal authorization)  
4. OWN-05, OWN-06, OWN-07 (O12 semantics)  
5. OWN-08, OWN-10 (pilot booking/WP1 scope)  
6. OWN-09 (D7 pilot boundary)  
7. OWN-04 (production rollout readiness, later)

## 11. Final question

**Once the owner approves the package, what is the exact first implementation task, its bounded scope, and its rollback criteria?**

**First implementation task (after OWN-11, OWN-02, OWN-03, OWN-01):** O12 trusted-context cutover **rehearsal** on a disposable PostgreSQL DB only.

- **Bounded scope:** create a new migration/set of migrations that (a) rewrite inventoried legacy-getter-dependent policies/functions to trusted context primitives, (b) align grants so required runtime roles have explicit EXECUTE where needed and PUBLIC has no unsafe legacy getter execute, (c) keep/retire dual-write only per approved sequence; update minimal app context wiring only if required for the same cutover; add/adjust tests for forged-context denial. No production DB, no FORCE RLS, no unrelated tables/features, no new product behavior.
- **Rollback criteria:** rollback immediately if any of these occur: migration up/down fails; legitimate auth/booking/clinic read paths fail; any cross-tenant access succeeds; any forged GUC/context test passes; policy/function/grant diff deviates from approved inventory; performance/lock timeout blocks rehearsal beyond agreed window. Rollback action = revert rehearsal DB to pre-migration snapshot/dispose container; do not apply to production; keep evidence.
- **Exit evidence:** migration apply/rollback transcript, catalog diff, G2-05/06/07/08/09/16 results, no-regression smoke on core flows. Only then request next authorization (G2 full run / further O12 scope). 
