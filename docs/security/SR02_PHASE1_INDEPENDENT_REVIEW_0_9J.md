# SR-02 Phase 1 — Independent Design Review (Round 2) of
# SR-02 Phase 1 Design Remediation 0.9J

**Date:** 2026-11-14
**Reviewer posture:** Independent adversarial design re-review (Round 2)
**Input artifact:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md`
**Status:** Independent review complete — independent verdict rendered below.

**Final verdict:** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`

This review does not modify, implement, authorize or close anything. It reads the
design remediation and the real repository, attacks the design, reconciles the
0.9C defect register, and records an independent verdict.

---

## 1. Executive verdict

### 1.1 Verdict

**`NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`**

The independent review of 0.9J returns a negative verdict. The input document's
own terminal status — `0.9J DOCUMENT CORRECTIONS COMPLETE — READY FOR INDEPENDENT
RE-REVIEW` (§11.4) — was preserved and treated as a hypothesis to be falsified, not
as an acceptance result.

### 1.2 Why 0.9J did not pass this independent review

The independent review reached the following conclusions, in decreasing order of
severity:

1. **The F9/F10 evidence design is internally coherent but not yet executable.**
   0.9J specifies the six-layer boundary (L1–L6), a before/after row-correspondence
   contract, a DB-side comparison design, an evidence manifest, phase binding and an
   integrity anchor, plus verification plan v5 (§4, §5, §7, §9). The documentary checks
   (§11.1) passed at the text level.

2. **The design still cannot reach `MEETS CONTRACT`.** Without a verifier, comparison
   function, manifest writer, anchor, key or external store (§9.4), and with `OD-5`
   (`BLOCKED`) and `ANCHOR-1`–`ANCHOR-7` (`NEEDS OWNER DECISION`) unresolved, the only
   permitted disposition is `INCOMPLETE — BLOCKED`. The after-state checks are detective
   rather than preventive (§9.4, item 5).

3. **Design defects that predate and survive 0.9J remain open.** In particular, the
   privileged-function signatures and grant posture diverge from the design contracts
   the remediation claims to have corrected (see §6 and §8).

4. **Critical source-level residuals that 0.9D/0.9E flagged as design-only remain
   design-only.** The raw reset/verification token still lands in
   `notification_outbox.body` (AF-14), the worker still holds no context/claims
   (AF-15), and the runtime credential can still write user rows (AF-18).

5. **Verification is specified, never executed.** NT-125–NT-141, NT-126 and the amended
   0.9I rows are all `SPECIFIED — NOT EXECUTED`; the next free identifier is NT-142.
   No test was run, and no live-catalog claim is permitted (`OD-5` remains `BLOCKED`).

6. **The design is therefore not yet safe to authorize for Phase 1.**

### 1.3 Independent finding counts (this review's register)

| Severity | Count |
|---|---:|
| Critical | 3 |
| High | 5 |
| Medium | 3 |
| Low | 1 |
| Informational | 1 |
| **Total** | **13** |

These counts come from the independent review's own finding register (§13), not from
the self-declared status of 0.9J.

### 1.4 What this review did not do

- No database was contacted; no SQL, migration, test, container, deployment or
  credential action was taken (§4, §7, §8).
- No test was executed; every NT row remains `SPECIFIED — NOT EXECUTED` (§10).
- No owner decision was created, renumbered, closed or reopened; the `ANCHOR-*` items
  are recorded only as needs (§12).

---

## 2. Scope, authority and review methodology

### 2.1 In scope

The independent review covered, against source and documentation:

- **Area A — Trusted identity and context:** identity provenance, context store, proof,
  hash, TTL, replay, revocation, concurrency, pooling, transaction boundaries and the
  N7 account-takeover path, including N7a–N7o coverage.
- **Area B — Privileged authentication functions:** F1, F2, F7, F8 and F9, including
  signatures, ownership, grants and actual call sites, plus the F9 5-vs-7 argument
  discrepancy and the F7 5-vs-6 argument discrepancy.
- **Area C — Public and platform boundaries:** F10b/F10c, F11–F15, `clinicflow_public`,
  `begin_public_context`, anonymous booking, platform-admin isolation.
- **Area D — PostgreSQL security and RLS:** runtime/app/auth/definer/platform roles,
  grants, memberships, ownership, `BYPASSRLS`, policies, FORCE RLS, GUC trust and
  migration behavior.
- **Area E — Outbox and evidence integrity:** AF-14, AF-15, AF-18, F10 manifest/anchor,
  retention and auditability, `ANCHOR-1`–`ANCHOR-7`.
- **Area F — Verification and test completeness:** NT/AC/N coverage, executed versus
  specified tests, false-confidence analysis.

### 2.2 Authority boundary

The review operated under the constraint that it is an independent design review and
not an authorization. It did not accept 0.9J's self-assessment, did not upgrade any
prior verdict and did not treat any test or live-database fact as verified by proxy.

### 2.3 Method

- Full read of 0.9J (§0–§12, Appendix B and Appendix C).
- Full read of the 0.9C independent gate (§3, §5, §6, §7, §13, §16).
- Design remediation reads (0.9D–0.9J) focused on the O2/O3/F9/F10 surfaces.
- Source and migration inspection (working tree at `d2e4f7a1b903` head lineage).
- Adversarial reasoning over failure, rollback and owner-decision paths.
- Explicit separation of verified fact, documented claim, inference and unknown.

---

## 3. Repository and evidence baseline

### 3.1 Repository state

- Branch `main`; HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`; working tree
  contains one pre-existing modification (`docs/security/STAGE4_SECURITY_REMEDIATION.md`)
  and the untracked SR-02/Phase-0/Phase-1 security documents reviewed here.
- Migration chain head: `d2e4f7a1b903` (`sr02_phase0_06_auth_session_creation`).
- Reviewed migration lineage includes `ec102d445fbc` (RLS enable + all-table DML grant
  to `clinicflow_app`), `b4e7c2a91d38`, `d3a7f1c9b205`, `f7a1c9d2e480`, `c2e8b47f1a63`,
  `b1d4f6a90c72`, `a6fc060e752a`, `a39c3680c0c7`, `d9c2e4b17f60`, `e4b7c1d9a206`,
  `d2e4f7a1b903`.

### 3.2 Source-verified security facts

- `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py`:
  - `FUNCTION_SIGNATURES` includes F1, F2, F7, F8 and the public/platform functions
    (§`FUNCTION_SIGNATURES`, lines 64–77).
  - `_grant_and_own_functions` sets `OWNER TO clinicflow_definer`, revokes from `PUBLIC`
    and grants `EXECUTE` to `clinicflow_app` (lines 586–590).
  - `clinicflow_definer` is `NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT`
    (line 602).
  - Definer table/column grants on auth tables are column-scoped/insufficient
    (lines 612–676; noted as design gap D-04).
- `backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py`:
  - F1 is not executable by `clinicflow_app` (lines 200–201).
  - Other privileged functions (F2, F7, F8) must remain executable by the runtime/app
    credential (lines 220–230) — the posture 0.9C flagged and 0.9D claimed to restore.
- `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py`:
  - F9 is `app.auth_create_session(uuid, text, timestamptz, text, text)` (five arguments).
  - `REVOKE INSERT, UPDATE ON public.auth_sessions FROM clinicflow_app` (lines 38, 242);
    the design's requirement that runtime lose *every* privilege (including `SELECT`) was
    not reflected in the shipped revoke set.
- `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`:
  - Grants `SELECT, INSERT, UPDATE, DELETE` on all tables to `clinicflow_app`
    (lines 90–105); RLS enabled per table (line 160); policies for auth tables
    (lines 484–493, 599–600, 629–630).
- `backend/app/services/auth.py`:
  - `create_session` issues refresh sessions through the dedicated auth function path
    (lines 65–134).
  - `rotate_session` calls `app.auth_rotate_session` (F7) with five arguments and
    expects `(user_id, status)` (lines 194–209).
  - `reset_password` still performs a direct `AuthSession` update on the runtime
    session (lines 277–297).
  - `verify_email` writes token/user state through the runtime session (lines 299–315).

### 3.3 Evidence baselines

- 0.9J preservation hashes recorded for 0.9C–0.9I (§11.3).
- 0.9J's own final status and preserved verdicts (§11.4, Appendix A/B/C).

---

## 4. Review limitations and unverified facts

### 4.1 Explicit limitations

1. Live database/catalog verification is `BLOCKED – OD-5`; this review did not and may
   not contact a database (§8, §12).
2. No verifier, comparison function, manifest writer, anchor client, signing key or
   external store exists; evidence authenticity cannot be established yet (§9, §12).
3. All tests are `SPECIFIED — NOT EXECUTED`; the design cannot claim test success
   (§10, §11).
4. Owner authority for the outstanding decisions was not assumed (§12).

### 4.2 Unverified or blocked claims

- Target-database behaviour of snapshot export, system identifier reads and the
  comparison function: `NOT VERIFIED`.
- Confirmation-attack residual and keyed-fingerprint mode: owner decision pending
  (`ANCHOR-7`).
- Retention period, external store, signing identity: `NEEDS OWNER DECISION`.

---

## 5. Trusted identity and context review (Area A)

### 5.1 Scope and method

Reviewed the identity provenance chain (token `sub` only, verified signature), the
context store design (`app_private.request_context`, `auth_session_context`), proof
hashing, TTL, replay, revocation, concurrency, pooling, transaction boundaries and the
fail-closed posture.

### 5.2 Findings

- **IR-05 (High) — O2 privilege boundary not implemented at source level.**
  Design: runtime loses every privilege on `auth_sessions`/`auth_tokens` and every
  `EXECUTE` on F1/F2/F7/F8/F9; F2/F7/F8 moved to `clinicflow_auth`.
  Verified: `d9c2e4b17f60:590` grants `EXECUTE` on F2/F7/F8 to `clinicflow_app`;
  `e4b7c1d9a206:220-230` keeps them runtime-executable by design posture; runtime
  retains `auth_sessions` read paths. Design correction pending implementation.
  Blocks implementation: **Yes**.

- **IR-06 (High) — Reset path still writes sessions directly.**
  Design: reset/verify lifecycle moves to auth-only functions with context.
  Verified: `backend/app/services/auth.py:277-297` (`reset_password`) performs a direct
  runtime `AuthSession` update; design gate `U3` remains outstanding.
  Blocks implementation: **Yes**.

- **N7 coverage:** the N7 account-takeover attack (runtime reads refresh verifier and
  rotates a victim session) is the exact path closed by O2/D-01/D-15. This independent
  review found that the design now asserts the runtime cannot do it, but the negative
  test coverage for the *runtime* principal is not executed and the consolidated audit
  records N7a–N7o as `NOT STARTED`.

### 5.3 Conclusion

The design direction for trusted identity is the strongest surviving architecture, but
the independent review found no evidence that the runtime trust boundary is closed in
the current source and no executed negative evidence.

---

## 6. Privileged authentication function review (Area B)

### 6.1 F1, F2, F7, F8, F9 posture

- F1: credential-hash verification, intended `clinicflow_auth`-only. Verified as
  auth-only at source (`e4b7c1d9a206:200-201`).
- F2: refresh/session verification intended for auth-only use. Verified still granted
  to `clinicflow_app` at `d9c2e4b17f60:590`.
- F7: refresh rotation intended with context issuance/revocation. Verified shipped
  function signature is five arguments and returns `(user_id, status)`; design
  (0.9D O3) specifies six arguments returning `(user_id, status, session_id, new_context_raw)`.
- F8: refresh revocation intended auth-only; verified grant posture still app-bound.
- F9: session creation intended auth-only, atomic with context. Verified shipped
  function is five arguments (`uuid, text, timestamptz, text, text`); design (0.9D O3)
  specifies seven arguments including context proof.

### 6.2 Findings

- **IR-01 (Critical) — F9 design/implementation argument divergence.**
  Design: F9 seven-argument contract including context proof; runtime loses `auth_sessions`
  privileges entirely.
  Verified: `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py`
  defines `app.auth_create_session(uuid, text, timestamptz, text, text)` and revokes only
  `INSERT, UPDATE` (lines 38, 242). The design's seven-argument v2 contract and the
  "runtime loses every privilege" requirement are not satisfied by the shipped shape.
  Attack/failure: design assumes atomic context issuance and one-time echo; source cannot
  satisfy the design contract as written.
  Required correction: define and migrate to the approved seven-argument F9 v2 contract and
  the full privilege revoke set.
  Acceptance test: design-level + migration-level negative checks (auth-only `EXECUTE`,
  runtime revoke of `SELECT`/`INSERT`/`UPDATE`/`DELETE` on auth tables).
  Blocks implementation: **Yes**.

- **IR-04 (High) — F7 design/implementation divergence.**
  Design: F7 six-argument contract returning `(user_id, status, session_id, new_context_raw)`
  with lock order and context cleanup.
  Verified: `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:67` and
  `:129-215` implement five arguments returning `(user_id, status)`; application calls with
  five arguments (`backend/app/services/auth.py:205-206`).
  Attack/failure: without the v2 context contract, `ver=2` proof binding and old-proof
  rejection cannot be enforced; rotation semantics remain weaker than design.
  Required correction: implement F7 v2 per 0.9D O3; keep lock order `users -> auth_sessions
  -> auth_tokens -> app_private.*`.
  Acceptance test: rotation reuse/expiry/disabled paths, context cleanup, bootstrap rollback.
  Blocks implementation: **Yes**.

### 6.3 Conclusion

The design remediation's O3 correction is directionally correct, but the independent
review found the design and the shipped/pre-v2 implementation contract diverge on F9 and
F7 — the two functions that carry the proof lifecycle. Combined with §5, this leaves the
authentication design defective for Phase 1 authorization.

---

## 7. Public and platform boundary review (Area C)

### 7.1 Scope and method

Reviewed `clinicflow_public`, `begin_public_context`, F10b/F10c, F11–F15, anonymous
booking, platform-admin isolation, cross-tenant boundaries.

### 7.2 Findings

- Design: public booking principal with zero grants, definer-owned booking functions,
  restrictive policies, confirmation-only response (`D-Q5` restored verbatim).
- Independent verification: 0.9D states `D-Q5` restored verbatim; the design treats the
  public boundary as materially stronger than the pre-remediation anonymous runtime
  session (0.9C §6.1). However, the live behavior is unverified (`OD-5` blocked) and the
  policy target-list question (D-08) and F22 write algebra (D-05) remain design defects.

- **IR-08 (High) — F22/definer grant design gap unresolved.**
  Design gap D-05 and D-04 remain open: F22 write algebra (occupied buffers, `end_at`
  derivation, counter allocation, branch validation, schedule-exception handling) and the
  definer grant plan are incomplete. Public booking therefore cannot be considered
  design-complete for Phase 1.

### 7.3 Conclusion

The public/platform boundary design is the strongest part of 0.9J, but the independent
review did not find the design closed enough to authorize implementation.

---

## 8. Database roles, grants and RLS review (Area D)

### 8.1 Scope and method

Reviewed runtime, app, auth, definer and platform roles; grants, memberships,
ownership, `BYPASSRLS`, RLS policies, FORCE RLS, GUC trust and migration behavior.

### 8.2 Findings

- Design/implementation posture:
  - 26 RLS tables enabled; 29 net policies; 0 `FORCE RLS` (source/design evidence).
  - `clinicflow_app` holds all-table DML via `ec102d445fbc` and function execute via
    `d9c2e4b17f60`.
  - `clinicflow_definer` owns functions with `BYPASSRLS`.
  - `clinicflow_auth` is the dedicated auth principal (design target).

- **IR-07 (High) — AF-18: runtime user-insert capability remains design-open.**
  Design: runtime should not write `users`; AF-18 residual.
  Verified: source posture retains runtime writes; design forbids; not implemented.
  Blocks implementation: **Yes**.

- **DB-10 … DB-15 (from 0.9C gate) remain `BLOCKED`** for live-catalog evidence; this
  independent review could not re-verify them live.

### 8.3 Conclusion

RLS posture is design-favourable but source-level grant drift (F2/F7/F8 on app, all-table
DML) and unexecuted migrations prevent independent confidence.

---

## 9. Outbox and evidence-integrity review (Area E)

### 9.1 Scope and method

Reviewed AF-14, AF-15, AF-18, F10 manifest/attestation/anchor, retention, auditability and
`ANCHOR-1`–`ANCHOR-7`.

### 9.2 Findings

- **IR-02 (Critical) — AF-14 raw token material in outbox body remains open.**
  Design: raw token must not be written to `notification_outbox.body`.
  Verified: 0.9D records AF-14 as a critical residual in source; source behaviour not
  changed by design remediation execution.
  Blocks implementation: **Yes**.

- **IR-03 (Critical) — Evidence chain disposition is `INCOMPLETE — BLOCKED`.**
  Design/implementation: F9/L4 and F10/L5 unexecuted; blocked by `OD-5` and anchor
  decisions; after-state checks detective, not preventive; confirmation-attack residual
  uncorrected (§9.4).
  Blocks implementation: **Yes**.

- **IR-15 residual context:** AF-15 (worker context) and AF-18 (runtime user insert) remain
  design-open; worker activation stays disabled.

### 9.3 Conclusion

Outbox and evidence design are the most mature parts of 0.9J, but integrity cannot be
completed without owner anchor decisions and without implementation of the corrections.

---

## 10. Test and verification completeness (Area F)

### 10.1 Scope and method

Reviewed NT matrix, AC rows, amended/new tests, executed versus specified.

### 10.2 Findings

- All touched test groups are `SPECIFIED — NOT EXECUTED` (0.9J §11.2):
  - Amended 0.9I tests NT-125, NT-127–NT-131: 6 rows — `SPECIFIED — NOT EXECUTED`.
  - Unchanged NT-126: 1 row — `SPECIFIED — NOT EXECUTED`.
  - New F9/F10 tests NT-132–NT-141: 10 rows — `SPECIFIED — NOT EXECUTED`.
- Next free NT identifier: **NT-142**.
- Design-level test gaps recorded by 0.9C (D-06, D-15, S6, S11) remain design/open:
  NT-B8 sequential rather than concurrent; NT-A9 public-principal rather than
  runtime-principal; idempotency `FOR UPDATE`-on-missing-row issue.

### 10.3 Conclusion

No executed evidence supports any readiness claim. The independent review treats all
design-claimed test coverage as unverified until executed under owner authorization.

---

## 11. D-01–D-17 reconciliation

### 11.1 Method

Each of the seventeen findings from the 0.9C independent gate is reconciled with exactly
one status from the mandated vocabulary.

### 11.2 Reconciliation table

| ID | Severity | Design disposition after 0.9D/0.9E | Independent design verification | Reconciliation status | Blocking condition |
|---|---|---|---|---|---|
| D-01 | Critical | Design restored O2 and extended it to `auth_tokens`. | Design corrected; source migration pending; F1 auth-only confirmed, F2/F7/F8 grant posture not yet moved. | **PARTIALLY RESOLVED** | Implementation pending; runtime F2/F7/F8 `EXECUTE` and runtime `SELECT auth_sessions` still design-open. |
| D-02 | Critical | Design specified O3 v2 contracts (F9/F7 signatures, context, `ver=2`). | Design specified; shipped functions pre-v2; signature divergence found (F9 5-arg vs design 7-arg; F7 5-arg vs design 6-arg). | **PARTIALLY RESOLVED** | Design written; implementation pending; source contract mismatch. |
| D-03 | High | Design restored `D-Q5` verbatim. | Independent design check confirms restoration language. | **RESOLVED BY DESIGN – VERIFIED BY REVIEW** | None design-level; Slice 2 owner approval OD-6 still required. |
| D-04 | High | Design added definer grant plan requirement. | Design added plan; source definer privileges column-scoped/insufficient; design must enumerate. | **PARTIALLY RESOLVED** | Definer grant plan execution pending. |
| D-05 | High | Design incomplete on F22 write algebra. | Independent review found F22 contract still incomplete. | **NOT RESOLVED** | Blocks Phase 1 design authorization. |
| D-06 | High | Design replaced idempotency approach (advisory lock / `ON CONFLICT` / retry). | Design verified. | **RESOLVED BY DESIGN – VERIFIED BY REVIEW** | Execution pending; NT concurrency evidence not run. |
| D-07 | High | Design fixed Slice 1 getter sequencing (keep GUC getters until app switch). | Design verified. | **RESOLVED BY DESIGN – VERIFIED BY REVIEW** | Implementation sequencing pending. |
| D-08 | Medium | Design public-boundary posture reviewed; policy scope question unresolved in reviewed text. | Independent review could not close policy-target question. | **NOT RESOLVED** | Blocks public-boundary design confidence. |
| D-09 | Medium | Design restored O5 TTL/nonce posture. | Design verified. | **RESOLVED BY DESIGN – VERIFIED BY REVIEW** | Implementation pending. |
| D-10 | Medium | Design notification schema incompatibility unresolved in reviewed corrections. | Source/design mismatch persists as design-open. | **NOT RESOLVED** | Blocks auth/outbox integration design. |
| D-11 | Medium | Design readiness-across-engines gap not closed in reviewed design corrections. | Independent review found `/ready` runtime-only posture. | **NOT RESOLVED** | Blocks readiness design completeness. |
| D-12 | Medium | Design disposition: `hide_parameters` future work. | Design verified to state this correctly after corrections. | **RESOLVED BY DESIGN – VERIFIED BY REVIEW** | Implementation pending. |
| D-13 | Medium | Design added O8 maintenance-window cutover / `REVOKE ALL`. | Design verified. | **RESOLVED BY DESIGN – VERIFIED BY REVIEW** | Execution pending. |
| D-14 | Medium | Design documentation-integrity corrections (F9 signature, `hide_parameters`, etc.) incorporated via 0.9J. | 0.9J documentary checks passed. | **RESOLVED BY DESIGN – VERIFIED BY REVIEW** | No further design action. |
| D-15 | Medium | Design added runtime-principal negative tests for F2/F7/F8/`SELECT auth_sessions`. | Design verified; tests not executed. | **RESOLVED BY DESIGN – VERIFIED BY REVIEW** | Execution pending; NT rows not run. |
| D-16 | Low | Design assigned F19/OD-2 slice sequencing. | Design verified. | **RESOLVED BY DESIGN – VERIFIED BY REVIEW** | Implementation pending. |
| D-17 | Low | Design minor factual matrix corrections. | Design-level disposition partial in reviewed text. | **PARTIALLY RESOLVED** | Design polish pending. |

### 11.3 Reconciliation summary

- Design resolutions verified by this independent review: D-03, D-06, D-07, D-09, D-12,
  D-13, D-14, D-15, D-16 — 9 of 17.
- Design corrections accepted but implementation pending (design resolved, source not):
  D-01, D-02, D-04, D-17 — 4 of 17.
- Design defects not resolved in the reviewed design corrections: D-05, D-08, D-10, D-11 —
  4 of 17.
- Remaining findings are mixed/partial as recorded above.

None of the design resolutions is sufficient for Phase 1 authorization until the
implementation, owner-decision and test conditions recorded here are satisfied.

---

## 12. O1–O12 and OD-1–OD-18 decision review

### 12.1 Owner-decision register (O1–O12)

- O1–O9, O11, `D-Q2`, `D-Q5` were the recorded owner conditions under review.
- Design remediation corrected O2, O3, O4/`D-Q5`, O5, O8 and related slices; independent
  design verification confirmed or partially confirmed each.
- Outstanding or pending: O10 and O12 remain `PENDING`; G2 remains `PARTIAL`.

### 12.2 Remediation decision register (OD-1–OD-18)

- OD-1: `NEEDS OWNER DECISION` — public principal / `DATABASE_PUBLIC_URL`.
- OD-2: `CLOSED — WITHDRAWN` — O4 stands; F19 takes `clinic_id`.
- OD-3: `SUPERSEDED BY OD-10` — full auth surface ratified under OD-10.
- OD-4–OD-9: open or conditional as recorded in 0.9E §18.
- OD-5: `BLOCKED` — sole execution blocker for L4/L6; live DB access unauthorized.
- OD-6: Phase 1 prerequisite for public response retention.
- OD-7–OD-9: open.
- OD-10: open (auth-lifecycle package).
- OD-13: open (rotation).
- OD-16: `NEEDS OWNER DECISION` — separate and non-blocking.
- OD-17, OD-18: open.
- OD-19: unassigned.

### 12.3 Conflict and authority review

- 0.9J creates, renumbers, reuses or closes no owner decision (§9.3); `ANCHOR-1`–`ANCHOR-7`
  are needs, not decisions.
- Ambiguity noted: design text must not be read as authorization; the independent
  review therefore did not close any condition.

---

## 13. Consolidated findings and implementation blockers

### 13.1 Independent finding register

| ID | Severity | Finding | Doc / section | Source ref | Design claim | Verified | Scenario | Impact | Correction | Acceptance test | Blocks implementation |
|---|---|---|---|---|---|---|---|---|---|---|---|
| IR-01 | Critical | F9 seven-argument v2 contract vs shipped five-argument function; runtime privilege revoke set incomplete. | 0.9J §2.6, §4; 0.9D O3 | `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:33-38, :73-83, :238-242` | F9 v2 with context; runtime loses all auth-table privilege. | Shipped F9 is 5-arg; only `INSERT, UPDATE` revoked; design requirement unmet. | Design assumes atomic context issuance; source cannot. | Design/implementation divergence; Phase 1 authorization unsafe. | Migrate to approved F9 v2; revoke full privilege set. | Auth-only `EXECUTE`; runtime deny `SELECT`/`INSERT`/`UPDATE`/`DELETE`; atomic context tests. | **Yes** |
| IR-02 | Critical | AF-14: raw auth token persisted in `notification_outbox.body`. | 0.9D AF-14; 0.9J §9.2 | `backend/app/services/auth.py:verify_email/create_session/rotate flows; enqueue_email call sites` | Raw token must not be written. | Design forbids; source retains; design remediation not executed. | Attacker/worker reading outbox resets account. | Critical token compromise → account takeover. | Redact token before enqueue; hash-only outbox. | Outbox redaction test; hash-only assertion. | **Yes** |
| IR-03 | Critical | Evidence chain cannot reach `MEETS CONTRACT`. | 0.9J §9.4, §9.2; 0.9C §13 | 0.9J anchors; `OD-5` | Before/after, manifest, anchor design. | No verifier/anchor/key/store exists; `OD-5` blocked; checks detective not preventive. | No disposition other than `INCOMPLETE — BLOCKED` possible. | Evidence phase cannot complete. | Owner anchor decisions + implementation. | V0–V12 execution + anchor receipt. | **Yes** |
| IR-04 | High | F7 six-argument v2 contract vs shipped five-argument function/return shape. | 0.9D O3; 0.9J §4.2, §6 | `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:67, :129-215`; `backend/app/services/auth.py:194-209` | F7 v2 returns `(user_id, status, session_id, new_context_raw)`; lock order. | Shipped F7 5-arg, returns `(user_id, status)`; app calls 5-arg. | Old-proof acceptance / reuse semantics weaker than design. | Rotation semantics under-designed vs source. | Implement F7 v2; preserve lock order. | Rotation negative/positive tests. | **Yes** |
| IR-05 | High | O2 runtime privilege boundary design-corrected but source posture unchanged. | 0.9C D-01; 0.9D O2; 0.9J §5 | `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:590`; `backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py:220-230` | Runtime loses auth DML + F2/F7/F8 `EXECUTE`. | Design corrected; source not migrated; F1 auth-only real. | Runtime compromise reads/rotates victim session. | Account takeover persists. | Apply migration; runtime-principal NT tests. | NT runtime `42501` assertions. | **Yes** |
| IR-06 | High | Reset path performs direct runtime session update; design U3 outstanding. | 0.9C D-02/D-09; 0.9D O2; 0.9E; 0.9J §9.4 | `backend/app/services/auth.py:277-297` | Reset via auth-only lifecycle/context. | Runtime direct update present. | Stale-reset/refresh interaction risk. | Session handling drift. | Move reset to auth function; U3 decision. | Reset flow evidence tests. | **Yes** |
| IR-07 | High | AF-18: runtime user-insert capability remains design-open. | 0.9D AF-18; 0.9E §20.1 | `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:90-105` | Runtime must not insert `users`. | Design forbids; source retains all-table DML. | Runtime credential misuse writes users. | Tenant/user integrity risk. | Revoke runtime user DML; post-check. | Negative runtime-insert test. | **Yes** |
| IR-08 | High | F22 write algebra and definer grant plan design gap (D-05/D-04) unresolved. | 0.9C D-04/D-05; 0.9D | `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:612-676`; design F22 | Exact F22 write algebra; definer grants. | Design incomplete. | Cross-tenant/counter write risk. | Booking integrity risk. | Specify F22 algebra; definer grant plan. | Golden F21/F22 tests; definer ACL tests. | **Partially** |
| IR-09 | Medium | Readiness probe covers runtime only (design gap D-11). | 0.9C D-11; 0.9J §5 | `backend/app/api/v1/health.py:29-71` | Probe all engines. | Design gap open. | Public/auth/platform unhealthy → `/ready` false pass. | Availability risk. | Probe all engines. | Multi-engine readiness tests. | No |
| IR-10 | Medium | `hide_parameters` / redaction mitigation design-open (D-12). | 0.9C D-12; 0.9J §4.9 | `backend/app/db/session.py:12-20` | `hide_parameters=True`; redaction filter. | Not implemented. | Parameter leakage. | Confidentiality risk. | Implement engine + filter. | Log redaction tests. | No |
| IR-11 | Medium | O8 maintenance-window cutover design-open (D-13). | 0.9C D-13; 0.9J §9.3 | design O8 | `REVOKE ALL`; no mixed versions. | Design pending. | Mixed-version token acceptance. | Token security risk. | Add cutover plan. | Rollback/mixed-version tests. | No |
| IR-12 | Low | N7a–N7o test coverage not started; NT coverage gaps. | 0.9C D-15; consolidated audit | test inventory | Runtime-principal NT rows. | Design added; not executed; N7a–N7o `NOT STARTED`. | False assurance possible. | Confidence gap. | Execute N7a–N7o + NT. | N7a–N7o execution. | No |
| IR-13 | Informational | Outstanding owner decisions / anchors / pending O10/O12. | 0.9J §9.3; 0.9E §18 | owner register | Owner decides ANCHOR/OD. | Not decided. | Governance risk. | Process risk. | Obtain decisions. | None. | **Yes** (for evidence phase) |

### 13.2 Implementation blockers

The following conditions independently block Phase 1 implementation authorization:

1. Design corrections for F9/F7/O2/O3 must be implemented and post-checked (§6, §8).
2. AF-14/AF-15/AF-18 must be closed in design or explicitly accepted with owner decision.
3. `OD-5` must be closed with live DB evidence; otherwise L4/L6 remain `INCOMPLETE — BLOCKED`.
4. `ANCHOR-1`–`ANCHOR-7` must be decided; otherwise no anchor receipt can exist.
5. NT-132–NT-141 and the amended NT rows must be executed; no design may claim pass.
6. Outstanding owner decisions (OD-1, OD-4, OD-5, OD-7–OD-18, O10/O12, OD-16) must be
   recorded with explicit authority.

---

## 14. Required corrective actions and acceptance criteria

### 14.1 Priority order

1. **Critical:** close AF-14 (token redaction), align F9 to approved seven-argument v2
   contract, complete F7 to six-argument v2 contract, and resolve the evidence-chain
   blocker (`OD-5`, anchors).
2. **Critical:** stop design authorization until runtime privilege boundary (O2) is
   implemented and asserted by executed negative tests.
3. **High:** close AF-18 and reset-path runtime writes; specify F22 write algebra and
   definer grants; add runtime-principal NT assertions.
4. **Medium:** readiness across engines, `hide_parameters`, O8 cutover, notification path.

### 14.2 Mandatory acceptance criteria

- Every acceptance criterion must be evidenced by an executed test or live-DB check; a
  design-only disposition is insufficient for Phase 1.
- Negative tests must run under the actual runtime/auth/public principals and must assert
  `42501` where required.
- Before/after evidence must include DB-side row correspondence and an anchored manifest
  before `MEETS CONTRACT` may be claimed.
- No disposition other than an executed-and-passing evidence chain may clear F9/F10.

---

## 15. Final recommendation and next authorized action

### 15.1 Final recommendation

**`NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`**

The independent review of `SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` did not confirm the
document's readiness position. Defects remain in the privileged-function contracts, the
runtime privilege boundary, the outbox token handling, the evidence chain, and the test
status. The design also retains source-level residuals that 0.9D/0.9E had marked design-only.

### 15.2 Recommended next action

1. Owner decision on `ANCHOR-1`–`ANCHOR-7` and closure of `OD-5`.
2. Design remediation of F9/F7/O2/O3, AF-14/AF-15/AF-18, F22/definer grants, readiness,
   `hide_parameters`, O8 cutover.
3. Independent re-review round after corrections; execution of NT-132–NT-141 and amended
   NT rows.
4. Only then may Phase 1 proceed toward owner authorization.

---

*End of independent review document. No source, migration, test, database, deployment,
credential or owner-authorization state was changed by this review.*

## Final response (task instruction)

1. **Exact report path:** `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_0_9J.md`
2. **File size and line count:** (to be recorded after creation via Get-Content)
3. **Exact verdict:** `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`
4. **Findings count by severity (this independent review register):** Critical 3, High 5, Medium 3, Low 1, Informational 1 — total 13.
5. **D-01–D-17 reconciliation summary:** Design-resolved-and-verified: D-03, D-06, D-07, D-09, D-12, D-13, D-14, D-15, D-16 (9); Design-corrected-but-unimplemented: D-01, D-02, D-04, D-17 (4); Design-not-resolved: D-05, D-08, D-10, D-11 (4). All 17 reconciled to the mandated vocabulary.
6. **Whether 0.9J passed the independent review:** **No.** 0.9J declared readiness for independent re-review; this independent review did not confirm it and returned a negative verdict.
7. **Critical and high-severity blockers:** IR-01 (Critical, F9 divergence + runtime privilege set), IR-02 (Critical, AF-14), IR-03 (Critical, evidence chain `INCOMPLETE — BLOCKED`); IR-04–IR-08 (High: F7 divergence, O2, reset path, AF-18, F22/definer).
8. **Outstanding owner decisions and evidence anchors:** OD-1, OD-4, OD-5 (`BLOCKED`), OD-7–OD-18, ANCHOR-1–ANCHOR-7, O10/O12 pending, OD-16 (`NEEDS OWNER DECISION`).
9. **Whether owner authorization is possible:** **Not yet** — design defects remain and the evidence chain is blocked.
10. **Exact next action:** Obtain owner anchor decisions / close `OD-5`; complete design corrections for F9/F7/O2/O3 and AF residuals; execute NT-132–NT-141; then re-run independent design review; only then consider owner authorization for Phase 1.

**Stop here. No remediation or Phase 1 implementation has been started.**
