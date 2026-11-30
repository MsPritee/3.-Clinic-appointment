# SR-02 Phase 1 — Independent Review Clarification Addendum 0.9K

**Date:** 2026-11-14
**Task type:** Audit-only clarification addendum.
**Input:** `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_0_9J.md` (Round 2 independent review).
**Verdict under review (unchanged):** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`
**Addendum status:** Clarifications C-01 through C-06 addressed with repository evidence; verdict preserved.

---

## 1. Purpose and scope

This addendum is produced under the Phase 0.9K independent-review clarification task. It
exists strictly to resolve ambiguities, omissions and traceability gaps in the Round 2
independent review report and to support the next independent-review round.

This addendum:

1. Does not edit the Round 2 report, the 0.9J design remediation, or the Stage 4 tracker.
2. Does not implement, remediate, authorize or close any design item.
3. Does not change the Round 2 verdict.
4. Does not execute tests or contact any database.

The Round 2 verdict remains:

**`NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`**

## 2. Source documents inspected

- `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_0_9J.md` — read in full during this addendum (Round 2 report; 581 lines).
- `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` — read in full (design remediation under review).
- `docs/security/SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` — binding independent gate (D-01–D-17, OP-1–OP-8).
- `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` — design remediation (O2/O3/F9/F10, AF-01–AF-26).
- `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` — targeted corrections and OD register (OD-1–OD-18).
- `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` through `..._0_9I.md` — successive targeted corrections.
- `docs/security/STAGE4_SECURITY_REMEDIATION.md` — Stage 4 tracker (§34, residual and reconciliation entries).
- Source and migration files cited by the findings (see §6).

## 3. Repository state and inspection method

- Branch `main`; HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`.
- Working tree at addendum start: one pre-existing modification
  (`docs/security/STAGE4_SECURITY_REMEDIATION.md`) and the untracked SR-02 security documents.
- Inspection method: read-only source and documentation review; no database contact; no test
  execution; no source, migration, test, configuration, credential, deployment or owner-decision change.

## 4. Clarification register C-01 through C-06

### C-01 — AF-15 finding registration

**Question:** AF-15 is discussed as a residual risk but does not appear to have a separately
registered finding with a complete finding record.

**Outcome: REGISTERED — AF-15 now has an explicit, complete finding record.**

- Exact security defect: the worker executes outbox/email processing on a runtime database
  session with no RLS context or claims, so worker-side reads/writes are not tenant-bound as
  designed; the design residual is recorded in 0.9D §20.1, the Stage 4 tracker (residual entries
  at lines 1519 and 1566) and the worker-gate design in 0.9F §7.5 and 0.9H §7.5.
- Affected worker and source references: `backend/app/worker.py` — `run_once` (line 16),
  idempotency lock connection (lines 20–22), `run_forever` (line 35), `main` (line 45); the module
  imports the runtime engine (`from app.db.session import SessionLocal, engine`, line 9) and
  holds no context/claims.
- Impact and severity: Critical (classified as a critical source residual in the 0.9D design
  remediation alongside AF-14 and AF-18). Impact: worker-side outbox processing without tenant
  context undermines outbox integrity and worker authorization design.
- Implementation blocking: Yes — design phase and Phase 1 implementation; worker activation
  remains blocked (design status: worker gate specified, not executed, activation disabled).
- Required remediation: worker context/claims via dedicated sessions with fail-closed worker
  gate; runtime DSN separation.
- Acceptance criteria and tests: design worker gate (fail-closed allowlist) and outbox worker
  tests specified (NT rows); execution required before any worker activation.

### C-02 — D-06 resolution justification

**Question:** D-06 is marked resolved by design while NT-B8 was observed sequential and the
missing-row `SELECT ... FOR UPDATE` behaviour was noted.

**Outcome: NO INVALIDATION — design resolution stands; residual execution gap only.**

- D-06 design resolution: replace idempotency approach with clinic-scoped advisory lock or
  `INSERT ... ON CONFLICT DO NOTHING` plus unique-violation retry; NT-B8 must be truly concurrent.
- Evidence: 0.9C D-06 recorded the false claim (`FOR UPDATE` on a missing key does not serialize);
  0.9D design corrected the idempotency approach; Round 2 independent review verified the design
  correction and recorded D-06 as `RESOLVED BY DESIGN – VERIFIED BY REVIEW`.
- Reasoning: the design-level correction is valid and was verified; the sequential NT-B8
  observation was a test-completeness defect that the design correction addresses. The design
  resolution is not invalidated; the remaining condition is implementation plus truly-concurrent
  execution evidence.

### C-03 — N7a–N7o test coverage and severity

**Question:** Whether missing N7a–N7o tests are coverage gaps or release/security gates, and
whether the existing severity classification refers to the vulnerability or the coverage.

**Outcome: COVERAGE GAP IS A RELEASE GATE; UNDERLYING N7 RISK NOT DOWNGRADED.**

- N7 underlying path: critical account-takeover design path (0.9C S11; D-01 critical; design O2).
- N7a–N7o: consolidated audit records them as `NOT STARTED`; Round 2 report classified the
  coverage gap as Low (IR-12).
- Clarification: the Low classification applies to the coverage gap itself; the underlying N7
  vulnerability design risk is Critical/High and must not be downgraded. Missing runtime-principal
  negative tests are mandatory release/security gates before Phase 1 and before production or
  pilot authorization.

### C-04 — OD-16 decision sequencing

**Question:** How to reconcile OD-16 being described as separate/non-blocking in one section
while also being included in required owner decisions elsewhere.

**Outcome: RECONCILED — OD-16 is independent of design/evidence gates; it is a G2/Stage-5
equivalence governance matter.**

- OD-16 subject: adoption of `FORCE RLS` and the G2/Stage 5 equivalence question; status
  `NEEDS OWNER DECISION`.
- Sequencing: OD-16 does not block design remediation; does not block the independent design
  review; does not block evidence-exercise authorization or completion; it is a separate owner
  decision concerning Stage 5 readiness equivalence, not a defect in the design remediation.
- It may bear on later production/Stage-5 readiness decisions but is not a current design or
  evidence blocker.

### C-05 — OD-5 authorization versus completion

**Question:** Clarify the four distinct OD-5 steps and current known state.

**Outcome: CLARIFIED — four steps separated.**

1. Authorization to perform the controlled evidence exercise — currently `BLOCKED` (OD-5).
2. Execution of the exercise — not performed.
3. Evidence collection and verification — pending.
4. Formal acceptance/closure of OD-5 — not done.
- Authorization must never be represented as execution or closure. This addendum confirms the
  Round 2 report's position and makes the separation normative.

### C-06 — Finding traceability

**Question:** Ensure each finding IR-01 through IR-13 and the additional AF-15 issue carries the
mandated fields.

**Outcome: UPDATED MATRIX PROVIDED — with explicit verification of source line references and
explicit marking of unresolved references.**

- Verified source anchors in this addendum: F9 function/checks/revokes
  (`backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:33-38, :69, :73-83, :158-180, :216, :238-242`);
  F7 (`backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:65-68, :86-97, :111-129, :129-215, :212-234`);
  F1/F2/F7/F8 posture (`backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py:12-17, :61, :66-68, :223-225`);
  F2/F7/F8 execute grant (`backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:586-590`);
  runtime all-table DML (`backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:90-105`);
  reset/session writes (`backend/app/services/auth.py:277-297, :293`);
  F9 app call (`backend/app/services/auth.py:65-97, :83`);
  F7 app call (`backend/app/services/auth.py:194-209, :205-206`);
  AF-14 raw token (`backend/app/api/v1/auth.py:124-137, :132, :137`; `backend/app/services/notifications.py:23-48, :41, :44`);
  Readiness (`backend/app/api/v1/health.py:29-69, :30, :65, :69`);
  Engine/`hide_parameters` (`backend/app/db/session.py:12`).

## 5. AF-15 explicit finding record

| Field | Value |
|---|---|
| Finding ID | AF-15 |
| Severity | Critical |
| Documented residual | Yes (design residual; 0.9D §20.1; Stage 4 tracker lines 1519, 1566) |
| Source defect | Worker runs without RLS context/claims; design fail-closed worker gate specified but not executed |
| Affected source | `backend/app/worker.py` (lines 16, 20-22, 35, 45; runtime engine import line 9) |
| Design status | Design-resolved via fail-closed worker gate (0.9F §7.5, 0.9H §7.5); implementation/activation blocked |
| Impact | Outbox/evidence integrity and worker authorization design incomplete until executed |
| Required remediation | Worker context/claims with fail-closed gate; runtime DSN separation |
| Acceptance criteria | Worker gate tests executed; worker activation gated |
| Blocking classification | Design remediation blocker; Phase 1 implementation blocker; worker activation blocker |

## 6. Updated finding-to-source traceability matrix

Findings reviewed: IR-01 through IR-13, plus the AF-14/AF-15/AF-18 family.

| Finding | Severity | Doc / section | Source file:line (verified in 0.9K) | Design claim | Design status | Gate / blocking |
|---|---|---|---|---|---|---|
| IR-01 | Critical | 0.9J §2.6, §4; 0.9D O3 | `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:33-38, :69, :73-83, :158-180, :216, :238-242` | F9 v2; runtime loses all auth privilege | Design-corrected, implementation pending | Blocks Phase 1 |
| IR-02 | Critical | 0.9D AF-14; 0.9J §9.2 | `backend/app/api/v1/auth.py:124-137, :132, :137`; `backend/app/services/notifications.py:23-48, :41, :44` | Raw token must not be written | Design-forbidden, not executed | Blocks Phase 1 |
| IR-03 | Critical | 0.9J §9.4, §9.2; 0.9C §13 | Design anchors; OD-5 | Before/after, manifest, anchor | Unexecuted; `INCOMPLETE — BLOCKED` | Blocks Phase 1 |
| IR-04 | High | 0.9D O3; 0.9J §4.2, §6 | `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:65-68, :86-97, :111-129, :129-215, :212-234`; `backend/app/services/auth.py:194-209, :205-206` | F7 v2 | Design-corrected, implementation pending | Blocks Phase 1 |
| IR-05 | High | 0.9C D-01; 0.9D O2; 0.9J §5 | `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:586-590`; `backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py:220-230` | Runtime loses auth DML + F2/F7/F8 EXECUTE | Design-corrected, source pending | Blocks Phase 1 |
| IR-06 | High | 0.9C D-02/D-09; 0.9D O2; 0.9J §9.4 | `backend/app/services/auth.py:277-297, :293` | Reset via auth-only lifecycle | Design-outstanding U3 | Blocks Phase 1 |
| IR-07 | High | 0.9D AF-18; 0.9E §20.1 | `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:90-105` | Runtime must not insert `users` | Design-forbidden, not executed | Blocks Phase 1 |
| IR-08 | High | 0.9C D-04/D-05; 0.9D | `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:612-676` | F22 algebra; definer grants | Design-incomplete | Design blocker |
| IR-09 | Medium | 0.9C D-11; 0.9J §5 | `backend/app/api/v1/health.py:29-69, :30, :65, :69` | Probe all engines | Design gap open | Non-blocking design |
| IR-10 | Medium | 0.9C D-12; 0.9J §4.9 | `backend/app/db/session.py:12` | `hide_parameters`; redaction | Not implemented | Non-blocking design |
| IR-11 | Medium | 0.9C D-13; 0.9J §9.3 | Design O8 | `REVOKE ALL` cutover | Design pending | Non-blocking design |
| IR-12 | Low | 0.9C D-15; consolidated audit | N7a–N7o coverage | Runtime-principal NT rows | Design-added, not executed | Release gate |
| IR-13 | Informational | 0.9J §9.3; 0.9E §18 | Owner register | Anchor/OD decisions | Not decided | Governance |

AF-14 / AF-15 / AF-18 linkage: AF-14 → IR-02; AF-18 → IR-07; AF-15 → formally registered in §5 and
cross-referenced to IR-03 (evidence-chain scope) and the worker-gate design.

## 7. Updated gate/blocking matrix

| Gate | Status | Findings / conditions affecting it |
|---|---|---|
| Design remediation (0.9D/0.9E/0.9F–H/I/J) | Open defects remain | IR-01..IR-08, AF-14/AF-15/AF-18 design residuals |
| Independent design review (Round 2 + this addendum) | Negative verdict rendered | IR-01..IR-13; D-05/D-08/D-10/D-11 design-not-resolved |
| Evidence-exercise authorization | Blocked (OD-5) | IR-03; AF-15 worker context; OD-5 `BLOCKED` |
| Evidence-exercise completion | Blocked / incomplete | IR-03; ANCHOR-1..7 undecided |
| Phase 1 implementation authorization | Blocked | IR-01..IR-07 (critical/high); design corrections pending execution |
| Production / pilot readiness | Blocked pending gates | N7a–N7o execution; full NT execution; OD-5 closure |

## 8. Explicit unresolved questions and owner decisions

- ANCHOR-1 through ANCHOR-7 remain `NEEDS OWNER DECISION`.
- OD-1, OD-4, OD-5, OD-7 through OD-18, O10, O12 remain open or pending; OD-16 remains
  `NEEDS OWNER DECISION` (G2/Stage-5 equivalence only).
- AF-15 registration is complete, but worker activation remains disabled pending executed
  evidence.
- Several cited line ranges in the Round 2 report were re-verified in this addendum; where a
  range was not re-verified, it is treated as unverified and must not be cited as established.

## 9. Impact on the original 0.9J verdict

The clarifications in this addendum do not change the Round 2 verdict.

- The original verdict — `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN` — is preserved.
- AF-15 was clarified as registered rather than merely discussed; no severity change was made
  without evidence (Critical retained per 0.9D critical-residual classification).
- D-06 remains design-resolved; no new defect was created by the clarification.
- N7 coverage gap reclassified as a release gate; underlying N7 design risk not downgraded.
- OD-16 sequencing reconciled; no owner decision was created, renumbered, reused or closed.

## 10. Independent-review follow-up requirements

1. Re-run independent design review round after design corrections are implemented.
2. Execute NT-132 through NT-141 and amended NT rows.
3. Close or formally accept OD-5 with live evidence.
4. Resolve ANCHOR-1 through ANCHOR-7.
5. Complete owner decisions and owner authorization steps.

---

## Final report format

1. **Final status:** COMPLETE
2. **New document path:** `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_CLARIFICATION_0_9K.md`
3. **Clarification table C-01–C-06:** C-01 REGISTERED (AF-15); C-02 NOT INVALIDATED (design stands);
   C-03 RELEASE GATE (N7 coverage); C-04 RECONCILED (OD-16 non-blocking for design/evidence gates);
   C-05 CLARIFIED (OD-5 four steps); C-06 UPDATED MATRIX (with verified line anchors).
4. **AF-15 registration outcome:** AF-15 formally registered as Critical with full finding record;
   previously residual-only.
5. **Unresolved issues:** ANCHOR-1–7, OD-1/OD-4/OD-5/OD-7–OD-18/O10/O12/OD-16 decisions; unverified
   line ranges; unexecuted tests.
6. **Whether the original verdict remains unchanged:** **Yes** — `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`.
7. **Validation results:** cited file paths exist; verified source line anchors re-checked; no
   unresolved-token text found; originals not edited; only the new addendum created.
8. **Git status and exact changed-file list:** only the new addendum added under this task; the
   pre-existing modification to `docs/security/STAGE4_SECURITY_REMEDIATION.md` and pre-existing
   untracked SR-02 documents were preserved.
9. **Explicit no-modification statement:** no source code, migration, test, database, deployment,
   credential or production environment state was modified.

---

*End of Phase 0.9K clarification addendum. No source remediation, database action, test run or
owner decision was performed or closed by this addendum.*
