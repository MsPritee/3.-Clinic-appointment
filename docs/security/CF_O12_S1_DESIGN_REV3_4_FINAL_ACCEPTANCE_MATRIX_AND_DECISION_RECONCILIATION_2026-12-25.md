# CF-O12 S1-DESIGN Revision-3.4 - Final Acceptance Matrix and Decision Reconciliation

**Task ID:** CF-O12-S1-DESIGN-REV3.4-2026-12-25
**Date:** 2026-12-25
**Mode:** Read-only source inspection + creation of one new documentation file only
**Status:** TECHNICAL PRECISION REVIEW RECORD - NOT APPROVED, NOT IMPLEMENTED
**Implementation authorization:** NOT GRANTED
**Database rehearsal authorization:** NOT GRANTED (S2-REH remains NO-GO)
**Gate closure:** NOT AUTHORIZED (O12/G1/G2 remain not closed)

---

## A. Document status and evidence classification

This section defines the classification vocabulary used throughout this document. No classification implies that a design proposal is an approved decision or an implemented control.

- **SOURCE CONFIRMED** - a fact directly established from inspected source or migration files.
- **SOURCE NOT FOUND IN INSPECTED PATH** - searched the inspected scope; no explicit statement found.
- **PARTIALLY VERIFIED** - a fact is supported only by some inspected evidence; the rest is unverified.
- **NOT VERIFIED** - source or permitted evidence is insufficient; no assumption is made.
- **OWNER DECISION REQUIRED** - requires explicit owner approval before implementation.
- **IMPLEMENTATION REQUIRED** - an implementation artifact is required before the property can be exercised; implementation authorization is not granted by this document.
- **RUNTIME VERIFICATION REQUIRED** - the fact needs runtime execution evidence, which this task does not perform.
- **DEPLOYED-STATE VERIFICATION REQUIRED** - the fact needs a live database/catalog, which this task does not access.
- **ACCEPTED** - an owner-approved decision or accepted design state exists (for example OWN-02, ANCHOR-2, the V11-*, A01-1 and F15-1 policy selections, 72C-1 harness design).
- **NOT ACCEPTED** - no owner approval exists for the item (for example O10, N-04/R-05 Alternative A/B, D3, D4, F-09 rollback acceptance, F-11 worker boundary).

Document identity:
- Target: `docs/security/CF_O12_S1_DESIGN_REV3_4_FINAL_ACCEPTANCE_MATRIX_AND_DECISION_RECONCILIATION_2026-12-25.md`
- Purpose: reconcile the outstanding O12 security-design blockers across Revision-2, Revision-3, Revision-3.1, Revision-3.2, Revision-3.3, the authoritative owner decision record and the consolidated decision register, into a traceable acceptance matrix.
- Base documents: `docs/security/CF_O12_S1_DESIGN_REV2_SECURITY_PRECISION_2026-12-25.md`, `docs/security/CF_O12_S1_DESIGN_REV3_INDEPENDENT_REVIEW_CORRECTIONS_2026-12-25.md`, `docs/security/CF_O12_S1_DESIGN_REV3_1_FINAL_CONSISTENCY_CORRECTIONS_2026-12-25.md`, `docs/security/CF_O12_S1_DESIGN_REV3_2_ADDITIONAL_SECURITY_PRECISION_REVIEW_2026-12-25.md`, `docs/security/CF_O12_S1_DESIGN_REV3_3_SECURITY_BOUNDARY_AND_FRESHNESS_REVIEW_2026-12-25.md`.
- Authoritative records: `docs/security/CF_OWNER_DECISION_2026-12-25_01.md`, `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`.

## B. Authoritative decision reconciliation

### B.1 OWN-11 - Security gate closure rules

- **Decision: APPROVED** (recorded in `CF_OWNER_DECISION_2026-12-25_01.md`, addendum in the consolidated register).
- **Approved:** A security gate may only be marked CLOSED after (1) the approved implementation is complete, (2) required security tests have been executed, (3) acceptance criteria have passed, (4) supporting evidence has been recorded and reviewed, and (5) no unresolved blocking finding remains within the gate's scope.
- **Not approved:** Implementation completion alone is not verification.
- **Conditional:** G2 closure additionally requires separate evidence review under OWN-11.
- **Additional decision/evidence needed:** None for OWN-11 itself; it changes no other decision.

### B.2 OWN-02 - G2 expected evidence and acceptance criteria

- **Decision: APPROVED** (authoritative G2 expected evidence set and explicit acceptance criteria; objective PASS, FAIL, PARTIAL, BLOCKED; cross-tenant isolation; unauthorized read/write prevention; logs, timestamps and evidence artifacts preserved; missing evidence is not PASS).
- **Approved:** The authoritative G2 evidence set and acceptance criteria.
- **Not approved:** G2 closure. G2 dispositions remain `0 PASS, 3 FAIL, 3 PARTIAL, 1 BLOCKED, 13 NOT RUN` (`G2R:100`); G2-01/02/03 remain FAIL pending criterion text updates; G2-20 remains BLOCKED pending O10 owner risk acceptance.
- **Conditional:** G2 closure requires separate evidence review under OWN-11.
- **Additional decision/evidence needed:** Updated G2 criterion text (G2-01/02/03) and owner acceptance of the criterion corrections.

### B.3 OWN-01 - O12 Trusted-Context Cutover Authorization

- **Decision: APPROVED - BOUNDED SCOPE** (local disposable PostgreSQL database rehearsal for the approved O12 trusted-context cutover only).
- **Permitted scope:** approved O12 migration changes; minimal application wiring required for trusted-context authority; removal of legacy GUC-based policy dependence within the approved inventory; explicitly approved EXECUTE grants and revocations; migration, rollback and security verification.
- **Restrictions:** No production database changes; no FORCE RLS changes unless separately authorized; no unrelated refactoring or feature development; no unauthorized schema, role, grant or policy changes; no security gate closure.
- **Not approved:** Unresolved O12 semantic, actor and public-path decisions must be reconciled before the corresponding implementation is performed.
- **Conditional:** Implementation must not begin until remaining mandatory O12 prerequisites are reconciled against the authoritative decision register (D3 final resolution boundaries for non-rehearsal scope, D4 suspended-clinic semantics, V-06/F15 trusted-actor cutover, A-01 enforcement form/mismatch mapping/rejection audit, V-11 technical closure, N-02/N-04/R-05 rollout/public-path decisions as applicable, F-09/F-11 risk acceptance).
- **Additional decision/evidence needed:** Reconciliation of the listed prerequisites.

### B.4 OWN-03 - G2 Execution Authorization

- **Decision: APPROVED - DISPOSABLE ENVIRONMENT ONLY** (complete approved G2 verification scope against the reconciled disposable PostgreSQL environment).
- **Approved:** Execute the approved G2 evidence inventory; preserve all test results and failure evidence; include negative cross-tenant and forged-context testing; record deviations and unresolved findings.
- **Not approved:** Production data or control modification; G2 closure (requires separate evidence review under OWN-11).
- **Conditional:** G2 closure requires separate evidence review under OWN-11.
- **Additional decision/evidence needed:** Satisfied G2 evidence inventory and unresolved-finding recording.

### B.5 Combined authorization boundary

The four decisions jointly authorize preparation for and execution of the bounded O12 rehearsal and associated authorized G2 verification. They do NOT authorize: production deployment; production database migrations; full WP1 implementation; D7 production/HA implementation; unapproved O12 architectural changes; automatic closure of O12, G1 or G2; feature expansion; commit or push without separate instruction.

This reconciliation document does not change any of these boundaries. In particular, the Rev3.4 document is documentation-only.

## C. Final blocker acceptance matrix

All existing CL-01 through CL-28 findings from Revision-3.3 are preserved; none is deleted, merged or downgraded.

| ID | Security property | Current status | Established evidence | Outstanding question | Owner decision | Implementation prerequisite | Verification method | Acceptance evidence | Blocking impact |
|---|---|---|---|---|---|---|---|---|---|
| CL-01 | Cleanup exact PID/nonce pair matching (element-wise tuple match of session, nonce and backend identity) | PARTIALLY VERIFIED | `a23b00000001:77-83` predicate is not pairwise (independent membership tests); production caller passes arrays built from tracked (pid,nonce) pairs by construction (`backend/app/db/session.py:209`) | Whether cross-pair deletion is reachable; safe-design property (pairwise matching) | Design change approval (pairwise matching) | Cleanup function and call-site change under separate authorization | Runtime test on disposable PostgreSQL (mixed tuple / cross-pair test) | Executed test proving cross-pair rows are not deleted | S2-REH:Yes; O12 impl:Yes; O12 closure:Yes; G1:Yes; G2 exec:Yes; G2 closure:Yes; gate closure:Yes; production readiness:Yes |
| CL-02 | NULL PID-array contract vs production caller behavior | PARTIALLY VERIFIED | SQL allows `p_backend_pids IS NULL` (`a23b00000001:68-72,80-82`); only production caller known to pass arrays (`backend/app/db/session.py:209`) | Whether any source-level caller may pass NULL; intended contract | Clarification decision | None unless contract change required | Source review of all callers; runtime test if needed | Documented contract and caller behavior evidence | None |
| CL-03 | Cleanup function EXECUTE grants and caller identity | NOT VERIFIED | `end_request_contexts` granted EXECUTE to RUNTIME and PLATFORM only (`a23b00000001:97-98`); no-arg `end_request_context` granted EXECUTE to app/runtime/auth/platform (`f0a7c3b91e46:343`); app engine default role `clinicflow` (`backend/app/core/config.py:44`) | Effective deployed caller of the `session.py:209` call | None (deployed-state verification) | None | Catalog inspection | Catalog query showing invoking role | All Yes |
| CL-04 | Public-role privileges and ownership | NOT VERIFIED | Source-defined inventory (`a1c0d1000001:63,73-84,89,92-95,135,137`); no `OWNER TO clinicflow_public`, no `REASSIGN OWNED`, no `GRANT ROLE` to it found in inspected migrations | Deployed privileges and ownership of any object by `clinicflow_public` | None (deployed-state verification) | None | Catalog inspection | Catalog snapshot (ACL, ownership, role attributes, memberships) | All Yes |
| CL-05 | JWT `sub` to database session user binding | NOT VERIFIED | No explicit comparison between JWT `sub` and session user in inspected path | Binding enforcement design | Design decision | Design decision before implementation | Source review (complete) + design decision | Documented binding rule and tests | All Yes |
| CL-06 | Session revocation and user freshness | PARTIALLY VERIFIED | Revoke sets `revoked_at` (`f0a7c3b91e45:321-338`); trusted getters do not recheck; mint/bind check at creation | Revocation immediacy and user freshness contract (V-11-G1 confirmed policy; technical closure open) | V-11 policy selections confirmed; technical validation required | V-11 technical closure implementation (separate authorization) | Runtime tests on disposable PostgreSQL | Executed revocation/freshness tests | All Yes |
| CL-07 | Membership and clinic freshness | NOT VERIFIED (freshness contract) | Only admin helper rechecks membership/clinic status; mint/bind check at creation | Freshness contract for generic getters | V-11 policy selections confirmed; technical validation required | V-11 technical closure implementation (separate authorization) | Runtime tests on disposable PostgreSQL | Executed freshness tests | All Yes |
| CL-08 | Invalidation call coverage | PARTIALLY VERIFIED | Rotation/revoke/logout/user deletion cascade covered (`backend/app/services/auth.py:360-363,423-430`; `a20000000001:265-288`; `f0a7c3b91e45:321-338`); user deactivation/membership/clinic deactivation/password reset have no invalidation calls in inspected scope | Full lifecycle coverage | Design decision on missing invalidation calls | Design decision | Source review (complete) + runtime evidence | Lifecycle matrix with all events | All Yes |
| CL-09 | Transaction timestamp expiry semantics | PARTIALLY VERIFIED | All inspected expiry checks and TTL computations use `pg_catalog.now()` (transaction start time); V11-R1 confirms `clock_timestamp()` expiry as owner policy selection | Implementation of `clock_timestamp()` expiry | V11-R1 policy confirmed (clock_timestamp expiry); implementation separate authorization | V-11 technical closure implementation (separate authorization) | Runtime tests of expiry semantics | Executed expiry tests | All Yes |
| CL-10 | Backend PID and server-start identity and PID reuse | PARTIALLY VERIFIED | Captured via `pg_backend_pid()` and `pg_postmaster_start_time()` (`f0a7c3b91e46:165-166`; `a20000000001:124-125`); server-wide start; PID reuse within server lifetime theoretically possible; TTL (5/15 min) bounds staleness | Uniqueness per backend instance; PID reuse handling | Design decision | Design decision | Runtime/catalog evidence | Executed identity tests | All Yes |
| CL-11 | TRUSTED_USER continuity | PARTIALLY VERIFIED | R-01 refinement: only `users_read_self`/`users_update_self` change to `TRUSTED_USER()`; other paths remain clinic-context-only | TRUSTED_USER contract for remaining paths | Approve the two policy changes or accept clinic-context staff-lookup failure | Authorized policy cutover | Runtime tests | Executed self-row visibility and auth-table denial tests | All Yes |
| CL-12 | `trusted_clinic_user_id()` and `is_active_clinic_admin_for_clinic_context()` semantics | SOURCE CONFIRMED (semantics) / NOT VERIFIED (policy usage completeness) | `trusted_clinic_user_id()`: clinic-bound row, current backend pid/start match, `kind='clinic'`, unexpired (`b5c100000001:40-56`); admin helper rechecks membership/clinic status | Policy usage completeness (do policies use these helpers?) | None (catalog/policy review) | None | Source review + catalog inspection | Policy inventory mapping | None |
| CL-13 | `authz_issuer` / `app_runtime` separation | NOT VERIFIED | No evidenced `authz_issuer` role in inspected source | Role model decision | Design decision | Design decision before implementation | Source/catalog review | Documented role model | All Yes |
| CL-14 | Post-revoke EXECUTE matrix | NOT VERIFIED | Not established | Exact EXECUTE matrix after revocation | None (deployed-state verification) | None | Catalog inspection | Catalog query of EXECUTE matrix | All Yes |
| CL-15 | V-06/F15 audit actor provenance | PARTIALLY VERIFIED | Some paths use trusted admin gate; legacy GUC for audit actor; F15-1 policy approved (trusted-context actor attribution), cutover open | Migration/cutover; V-12 stale docstring | F15-1 policy confirmed; cutover separate authorization | F15 cutover implementation (separate authorization) | Source evidence + scenario 68b/72d | Post-cutover actor assertions | All Yes |
| CL-16 | D3/D4 rehearsal prerequisites | NOT VERIFIED | D3 final resolution boundaries for non-rehearsal scope pending; D4 suspended-clinic semantics pending | Owner decisions (D3, D4) | Explicit owner decision for D3 and D4 | D3/D4 resolution before implementation | Design review | Owner decision records | All Yes |
| CL-17 | V-11 freshness decision | PARTIALLY VERIFIED | V11-G1, V11-T1, V11-C1, V11-R1 selections confirmed in register C.1.1; technical closure open | Engineering validation and implementation evidence | Confirmed policy; technical validation required (no new owner selection pending) | V-11 technical closure implementation (separate authorization) | Runtime tests | Executed V-11 scenarios | All Yes |
| CL-18 | N-04/R-05/F-14 public-write alternative A/B | NOT VERIFIED (A/B unselected) | Union predicate design (`STAFF OR PUBLIC`) retained; Alternative B retained; A/B unselected | A/B decision | A/B decision required | Policy migration if A; application controls if B | Runtime tests | Executed public-write tests | All Yes |
| CL-19 | F-09/F-11 downgrade and lifecycle requirements | NOT VERIFIED | Design resolved; rollback risk acceptance pending (F-09); worker boundary risk acceptance pending (F-11) | Owner acceptance (F-09), owner decision (F-11) | Explicit owner acceptance for F-09; owner decision for F-11 | Separate rehearsal/rollback and separate worker design if enabling | Rehearsal on disposable DB | Hashed rollback rehearsal evidence | All Yes |
| CL-20 | V-04 clinic boundary precision | NOT VERIFIED | Not established | Boundary contract | Design decision | Design decision before implementation | Source review | Documented boundary contract | All Yes |
| CL-21 | OWN-02 numeric acceptance criteria | ACCEPTED (OWN-02) | OWN-02 approved authoritative G2 expected evidence set and explicit acceptance criteria | G2 criterion text updates (G2-01/02/03 FAIL pending criterion updates) | None (OWN-02 recorded) | None | Document review | Updated criterion text owner acceptance | All Yes |
| CL-22 | N-02 rehearsal exception | NOT VERIFIED | N-02 prerequisite designed (manifest, registry, heartbeat, `application_name` enforcement, cutover tool) but absent | Infrastructure creation | Authorize infrastructure and signatories | None (infrastructure prerequisite) | Repository check + runtime tests | Manifest/tool existence evidence | All Yes |
| CL-23 | ANCHOR-1/3/4/5/6/7 | PARTIALLY VERIFIED | ANCHOR-2 approved (narrow, nine conditions); ANCHOR-1 final wording outstanding; ANCHOR-3/4/5/7 NEED OWNER DECISION; ANCHOR-6 BLOCKED (later superseded for evidence scope only) | ANCHOR-1 wording; ANCHOR-3/4/5/7 | None for ANCHOR-2; decisions required for the others | None | Owner decision process | Owner decision records | All Yes |
| CL-24 | O10/G2-20 | NOT VERIFIED / NOT ACCEPTED | O10 engineering recommendation only; G2-20 BLOCKED | Owner decision | Explicit owner decision required | None | Owner decision | Owner decision | All Yes |
| CL-25 | G2-11 patient-level isolation | NOT VERIFIED | G2-11 NOT RUN; requires PT-HTTP/PT-DB | Execution | None | None | Runtime tests | Executed PT evidence | All Yes |
| CL-26 | Runtime transaction/rollback evidence | NOT VERIFIED | Source establishes statement/transaction semantics only | Runtime execution | None | None | Runtime tests | Executed rollback evidence | All Yes |
| CL-27 | Deployed database/catalog verification | PARTIALLY VERIFIED | Stage-0 S-00..S-16 and G2 E-00..E-12 executed read-only; required post-change DB evidence absent | Post-change catalog evidence | None | None | Catalog inspection | Post-change catalog hashes (SHA-256, timestamped) | All Yes |
| CL-28 | Any additional blockers found | NOT VERIFIED (bounded scope) | No additional blockers identified within the inspected scope; broader completeness not established | Broader completeness (repository-wide/deployed) | None | None | Complete repository review (not performed) | None within scope | Bounded scope only |


### C.1 Blocking impact encoding
- Yes = the item blocks that gate; None = the item does not block that gate.
- For every CL row except CL-02 and CL-12, S2-REH, O12 implementation, O12 closure, G1, G2 execution, G2 closure and production readiness are all blocked (Yes).
- CL-02 and CL-12 block none of these gates.
- CL-28 is bounded by the inspected scope only.
## D. Required Revision-3.3 classification corrections

### D.1 CL-02 - NULL PID-array behaviour

- The SQL function's permitted input behaviour is that `p_backend_pids` is nullable: when NULL, the pid condition is skipped (`a23b00000001:68-72,80-82`). This broader nullable SQL contract is NOT removed by the fact that the only production caller (`backend/app/db/session.py:209`) always supplies a PID array.
- The production caller supplying a PID array does not remove the broader nullable SQL contract.
- Outstanding: whether any source-level caller may pass NULL, and what evidence is needed to accept the function's intended contract.
- No exploitability is claimed without evidence.

### D.2 CL-12 - Trusted helper semantics

- Source-confirmed semantics preserved: `trusted_clinic_user_id()` reads a `kind='clinic'` ledger row bound to the current backend (`pg_backend_pid()`, `pg_postmaster_start_time()`), unexpired (`b5c100000001:40-56`); `is_active_clinic_admin_for_clinic_context(uuid)` rechecks membership and clinic active status.
- Policy-usage completeness is a separate unresolved question: do the RLS policies actually use these helpers?
- Source-confirmed helper semantics do NOT establish complete RLS policy coverage.

### D.3 CL-28 - Additional blockers

- Replaced any implication of exhaustive review with: "No additional blockers identified within the inspected scope; broader completeness not established."
- Limitation preserved: this is not a complete repository-wide or deployed-state security certification.

## E. Cross-cutting security properties

### E.1 Identity integrity

- JWT `sub` versus database session user: no explicit comparison exists in the inspected path (CL-05, NOT VERIFIED).
- Session ID and token binding: issuance pairs sub/session; verification does not re-check.
- Trusted context identity: ledger rows are bound to backend pid/server-start and nonce (CL-10).
- Legacy GUC actor identity: caller-controlled; must not be authoritative (V11-C1 confirmed policy; legacy compatibility helpers must be removed from protected authorization paths or strictly isolated).
- V-06/F15 and A-01: F15-1 policy approved (trusted-context actor attribution); cutover open; A-01 four-identity policy approved; enforcement form, mismatch mapping and rejection audit pending.

### E.2 Context isolation and cleanup

- CL-01: predicate is not pairwise.
- CL-02: nullable PID-array contract vs production caller.
- CL-03: EXECUTE grants only to RUNTIME/PLATFORM for `end_request_contexts`; effective app caller role unknown.
- Caller identity and SECURITY DEFINER boundary: not established.
- Exact cleanup identity and safe deletion property: not established (requires runtime evidence).

### E.3 Freshness and revocation

- CL-06: session revocation; getters do not recheck.
- CL-07: membership and clinic freshness; only admin helper rechecks.
- CL-08: invalidation call coverage partial.
- CL-09: expiry uses transaction-start `now()`; V11-R1 selects `clock_timestamp()` expiry as policy.
- CL-10: backend PID/server-start identity; PID reuse theoretically possible.
- V-11 freshness contract: policy selections confirmed; technical closure open.

### E.4 Database privilege boundary

- CL-04: source-defined public-role inventory; deployed state unverified.
- CL-13: no evidenced authz_issuer role.
- CL-14: post-revoke EXECUTE matrix not established.
- CL-18: N-04/R-05/F-14 A/B unselected.
- Source-defined grants versus effective deployed grants: source-defined only.

### E.5 Lifecycle and rollback

- CL-19: downgrade/lifecycle requirements; rollback risk acceptance pending.
- Context replacement and failed-bind behaviour: design facts recorded; runtime evidence absent.
- Cleanup failure and TTL fallback: logical-expiry-only; no physical sweeper authorized.
- Runtime rollback evidence: not executed (CL-26).

## F. O12 versus WP1 separation

**O12 security acceptance** (not established as passed):
- Tenant isolation.
- Trusted context authenticity.
- Invalid/forged context rejection.
- RLS and grant enforcement.
- Public versus authenticated operation boundaries.
- Identity integrity.
- Revocation/freshness.
- Cleanup isolation.
- Unauthorized cross-tenant read/write prevention.

**WP1 transaction-correctness acceptance** (not established as passed):
- Idempotency races.
- Payload-hash consistency.
- Lease/fencing correctness.
- Commit-boundary behaviour.
- Unknown-commit reconciliation.
- `CONFIRMED_COMMITTED`, `CONFIRMED_ABORTED`, and `UNRESOLVED_UNKNOWN` outcomes.

WP1 transaction correctness cannot be treated as proof of O12 tenant isolation, and O12 passing does not establish WP1 transaction correctness.

The existing G2-14 distinction is preserved: G2-14 (Concurrency) is NOT RUN; it requires N7j. It is not subsumed by O12 security acceptance.

## G. Gate dependency and authorization matrix

Blocking impact legend: S2-REH = S2-REH authorization; O12 impl = O12 implementation; O12 closure = O12 closure; G1 = G1 closure; G2 exec = G2 execution; G2 closure = G2 closure; gate closure = gate closure; production readiness = production readiness.

| ID | Blocks S2-REH | Blocks O12 impl | Blocks O12 closure | Blocks G1 | Blocks G2 exec | Blocks G2 closure | Blocks gate closure | Notes |
|---|---|---|---|---|---|---|---|---|
| CL-01 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Cleanup pairwise design pending |
| CL-02 | No | No | No | No | No | No | No | Nullable SQL contract already permissive; caller behavior open |
| CL-03 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Effective caller role unknown |
| CL-04 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Deployed state unverified |
| CL-05 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Binding enforcement design open |
| CL-06 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Freshness contract open (V-11 technical closure) |
| CL-07 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Freshness contract open |
| CL-08 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Full invalidation coverage open |
| CL-09 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | clock_timestamp expiry implementation open |
| CL-10 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | PID reuse/uniqueness design open |
| CL-11 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | TRUSTED_USER policy selection open |
| CL-12 | No | No | No | No | No | No | No | Source semantics confirmed; policy usage completeness open (not blocking) |
| CL-13 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Role model decision open |
| CL-14 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Post-revoke EXECUTE matrix open |
| CL-15 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | F15 cutover open |
| CL-16 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | D3/D4 decisions pending |
| CL-17 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | V-11 technical closure open |
| CL-18 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | A/B decision pending |
| CL-19 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Rollback acceptance / F-11 decision pending |
| CL-20 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Boundary contract open |
| CL-21 | No | No | No | No | No | Yes | Yes | OWN-02 accepted; G2 criterion text update pending |
| CL-22 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | N-02 infrastructure absent |
| CL-23 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | ANCHOR-1/3/4/5/7 open |
| CL-24 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | O10 not accepted |
| CL-25 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | G2-11 not run |
| CL-26 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Runtime rollback evidence required |
| CL-27 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Post-change catalog evidence required |
| CL-28 | Bounded | Bounded | Bounded | Bounded | Bounded | Bounded | Bounded | Bounded by inspected scope only |

Register-level open items and their blocking effects (from the consolidated register):

| Open item | Blocks S2-REH | Blocks O12 impl | Blocks O12 closure | Blocks G1 | Blocks G2 exec | Blocks G2 closure | Blocks gate closure | Basis |
|---|---|---|---|---|---|---|---|---|
| V-11 technical closure (strict same-operation freshness, clock_timestamp expiry, XID layer, compatibility isolation) | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register B-01, V11 selections |
| A-01 enforcement form/mismatch mapping/rejection audit | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register B-02 |
| V-06/F15 trusted-actor cutover | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register B-03, F15-1 policy approved, cutover open |
| N-02 (manifest/registry/heartbeat/cutover tool) | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register section D |
| N-04/R-05/F-14 A/B selection | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register section E (NOT ACCEPTED) |
| D3 final resolution boundaries (non-rehearsal scope) | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register |
| D4 suspended-clinic semantics | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register (F-06 partially resolved) |
| F-09 rollback risk acceptance | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register (PENDING) |
| F-11 worker boundary risk acceptance | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register (PENDING) |
| O10 patient residual deferral | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register (engineering recommendation only) |
| ANCHOR-1 final wording; ANCHOR-3/4/5/7 | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register C.2 |
| G2 scope and CP-5; ANCHOR group 1/3/4/5/6/7 for G2 evidence | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Register section D/plan |

Production readiness: blocked for every row in this register-level open items table (each row is an unresolved prerequisite).

OWN-02 accepted (CL-21) and ANCHOR-2 approved (narrow) do not remove the other open items above; ANCHOR-2 does not authorize implementation.

## H. Recommended sequencing

1. Close documentation inconsistencies (this Revision-3.4 reconciliation; confirm Rev3.1/3.2/3.3 cross-references are consistent).
2. Resolve outstanding owner decisions (D3, D4, N-04/R-05 A/B, F-09 rollback acceptance, F-11 worker boundary, ANCHOR-1/3/4/5/7, O10, G2 criterion text updates).
3. Reconcile Stage-2 design and prerequisite conditions (V-11 technical closure, A-01 enforcement, V-06/F15 cutover, 72c harness execution prerequisites).
4. Establish the approved disposable environment and N-02 scope (manifest, registry, heartbeat, `application_name` enforcement, cutover tool).
5. Obtain separate bounded authorization for the relevant implementation slice.
6. Implement only the approved slice.
7. Run its authorized verification.
8. Preserve evidence for independent review.
9. Evaluate gate closure under OWN-11.

No step is currently authorized.

## I. Final verdict

- Revision-3.4 is documentation-only.
- No implementation is authorized by this document.
- S2-REH remains NO-GO unless separately authorized after prerequisites are met.
- O12 remains UNRESOLVED.
- G1 remains OPEN.
- G2 remains OPEN.
- Production readiness is NOT ESTABLISHED.

A completed documentation reconciliation is not security approval, implementation authorization, rehearsal authorization, or production-readiness certification.
