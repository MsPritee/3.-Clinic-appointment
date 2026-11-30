# CF-SEC-1-C — O12 Stage-1 Final Consolidated Independent Review

**Date:** 2026-11-25
**Scope:** Complete O12 Stage-1 document chain (seven documents) plus repository source, migrations, policies, functions, tests and preserved evidence.
**Posture:** Strictly read-only. No implementation, database change, commit, push or deployment. This review does not authorize implementation.

## 1. Executive verdict

**NEEDS CORRECTIONS.**

All original Critical and High findings are substantially resolved across the document chain, and the remaining owner decisions are appropriately separated from technical design. However, three remediable technical gaps remain in the final addendum:

- **T-01 (Medium):** the proposed `end_public_contexts` delete predicate uses three independent `ANY(...)` conditions for nonce, PID and `backend_start`. This is a cross-product match, not an element-wise tuple match, and is imprecise for multi-key cleanup.
- **T-02 (Medium):** `lookup_clinic_user_names` claims receptionist eligibility but the cited clinic-bound helper pattern (`is_active_clinic_admin_for_clinic_context`) checks only `clinic_admin`; the receptionist role check is unspecified.
- **T-03 (Medium):** admin-created `User` rows have no `users` INSERT policy (verified in E-03), so new-user staff onboarding is broken today; the final addendum records this as an owner decision but provides no workflow design.

These are remediable design gaps, not fundamental architectural failures. After correction, the design can enter owner implementation-authorization review. It is not yet ready for that step.

---

## 2. Original findings F-01 … F-14 disposition

| ID | Severity | Concern | Final disposition | Basis |
|---|---|---|---|---|
| F-01 | Critical | User identity NULL after clinic binding | **RESOLVED** | `TRUSTED_USER()` continuity proved from ledger PK, delete-before-insert, kind-aware getters, backend binding and expiry; mapped to five policies. |
| F-02 | Critical | Public cleanup impossible | **RESOLVED IN DESIGN** | `end_public_contexts` contract specified; T-01 precision gap remains (see §9). Requires authorization. |
| F-03 | Critical | Rolling deployment fail-closed | **RESOLVED IN DESIGN** | All-instances gate and DB-first rollback; N-02 infrastructure prerequisite remains explicit. |
| F-04 | High | `begin_public_context` PUBLIC EXECUTE / arbitrary clinic id | **RESOLVED IN DESIGN** | Runtime-only grant, slug-derived clinic id, definer/search_path/validation documented. Requires authorization. |
| F-05 | High | DB-M1 mischaracterized as benign | **RESOLVED** | M1/M2/M3 reclassified as atomic transaction; intermediate states analyzed. |
| F-06 | Medium | Membership admin semantics change | **PARTIALLY RESOLVED — owner D4** | Two options documented; suspended-clinic behavior undecided. |
| F-07 | Medium | Idempotency scope expression | **RESOLVED** | Exact expression preserves `global` and adds explicit guards. |
| F-08 | Low | `notifications` WITH CHECK gap | **RESOLVED** | Correctly identified as hardening, not fail-open. |
| F-09 | Medium | Downgrade could restore GUC trust | **RESOLVED IN DESIGN — owner acceptance pending** | Strict reverse order; rollback acceptance is a risk decision. |
| F-10 | Medium | Platform audit identity | **RESOLVED** | Proof-bound assertion added; compatibility session prohibited. |
| F-11 | High (authoritative) | Worker context not established | **RESOLVED IN DESIGN — owner decision pending** | Disabled-worker boundary with fail-closed evidence; future enablement needs approval. |
| F-12 | Medium | Real-PostgreSQL test mandate | **RESOLVED** | All 48 scenarios marked real PG; no mock-only claims. |
| F-13 | Medium | Concurrent nonce isolation | **RESOLVED** | Tests 20/25/32 cover nonce isolation. |
| F-14 | Low | Public write allowlist | **RESOLVED IN DESIGN — owner A/B pending** | DB-enforced union and application-only alternatives documented. |

---

## 3. Re-review findings R-01 … R-05 disposition

| ID | Concern | Final disposition | Notes |
|---|---|---|---|
| R-01 | Four trusted policies not kind-aware | **RESOLVED** | Only `users_read_self` / `users_update_self` change to `TRUSTED_USER()`; auth-table policies retain `trusted_user_id()`. Other-user lookup paths addressed by N-01 helpers. |
| R-02 | Clinic TTL actually ≤5 min | **RESOLVED** | Verified from `a20000000001`; boundary tests corrected. Add one shortened-auth-context test (§8). |
| R-03 | Mechanical readiness gate absent | **CORRECTLY CLASSIFIED AS PREREQUISITE** | Manifest/registry/tool designed but not implemented; deployment blocker. |
| R-04 | Public cleanup design-only | **RESOLVED IN DESIGN** | Full contract; T-01 precision gap remains. |
| R-05 | Public write not DB-enforced | **RESOLVED IN DESIGN — owner selection pending** | Union predicate model specified; Alternative B retained. |

---

## 4. Final findings N-01 … N-04 disposition

### N-01 — Other-user lookup helpers
**Disposition: PARTIALLY RESOLVED — T-02 and T-03 remain.**

Verified facts:
- `catalog.py:252` and `clinic.py:263` query `User` by email after clinic binding; `billing.py:86` and `:585` query `User.full_name` for arbitrary actor ids.
- E-03 shows `users` has only `users_read_self` (SELECT) and `users_update_self` (UPDATE); no INSERT policy.
- Proposed helpers are definer-owned, SECURITY DEFINER, pinned search_path, runtime-only grants, minimize returned columns, and bind `p_clinic_id = app.trusted_staff_clinic_id()`.

Gaps:
- **T-02:** `lookup_clinic_user_names` role check for receptionist is unspecified; the cited b5 helper checks only `clinic_admin`.
- **T-03:** no `users` INSERT policy exists; admin-created user workflow is undefined.

### N-02 — Deployment manifest and readiness infrastructure
**Disposition: VALID FUTURE DESIGN; UNRESOLVED FOR IMPLEMENTATION READINESS.**

Verified: `deploy/` does not exist; no `o12_caller_manifest.yaml`; no `application_name` configuration in `app/db/session.py`; no registry or cutover enforcement tool in repository. The manifest/registry/heartbeat/gate architecture is coherent but not implementable today. It is an explicit implementation prerequisite and deployment blocker, not a hidden design assumption.

### N-03 — Public context cleanup
**Disposition: RESOLVED IN DESIGN EXCEPT T-01.**

Verified contract: owner `clinicflow_definer`, SECURITY DEFINER, pinned search_path, runtime-only grants, nonce validation, kind='public' isolation, establishment-captured PID/backend_start, idempotency, TTL fallback, exception/finally and pool reuse. T-01 tuple-matching precision remains.

### N-04 — Public-write policy union
**Disposition: RESOLVED IN DESIGN — owner A/B selection pending.**

The `STAFF(c) OR PUBLIC(c)` model correctly preserves staff access for `kind <> 'public'` and restricts public callers to `trusted_public_clinic_id()`. Ten tables covered with USING/WITH CHECK symmetry; cross-clinic and missing-context denial follow from backend-bound getters. Staff role enforcement remains application-level (pre-existing architecture), which is acceptable for O12 but must not be represented as DB role authorization.

---

## 5. Evidence-to-claim traceability

| Claim | Evidence | Independent check |
|---|---|---|
| Ledger PK and kind check | `f0a7c3b91e46:54-70` | Verified |
| Delete-before-insert in begin functions | `f0a7c3b91e46`, `a20000000001` | Verified |
| `trusted_user_id()` kind='user' | S-15 | Verified |
| `trusted_clinic_user_id()` kind='clinic' | `b5c100000001:36-53` | Verified |
| Clinic TTL ≤5 min | `a20000000001:240-253` | Verified |
| Public/user TTL 15 min | `f0a7c3b91e46`, `a20000000001` | Verified |
| `begin_public_context` grants to PUBLIC today | `f0a7c3b91e46:243-247` | Verified |
| `end_request_contexts` NULL session rejection | `a23b00000001:38-57` | Verified |
| Four trusted policies expressions | S-07, `a22g10000001` | Verified |
| 27 legacy policy dependencies | S-03/S-06 | Verified |
| No users INSERT policy | E-03 / S-07 | Verified |
| No manifest / application_name / registry | repository inspection | Verified |
| Worker fail-closed | `worker.py:31-56` | Verified |
| Platform audit uses legacy getter today | S-16 | Verified |

---

## 6. Function and policy security assessment

- Legacy getters: invoker, PUBLIC-executable today; target state delegates to trusted getters with explicit grants.
- Trusted getters: definer-owned, PUBLIC revoked, backend-bound, expiring, least-privilege grants.
- `begin_request_context` / `begin_clinic_context`: definer, pinned, validated proof/membership/clinic; sound.
- `begin_public_context`: definer, pinned, active-clinic validation; grant restriction required.
- `end_request_contexts`: definer, nonce/pid/session-bound; sound.
- `end_public_contexts`: proposed; T-01 must be fixed to element-wise tuple matching.
- N-01 helpers: sound intent; T-02 role gap.
- `platform_set_clinic_status`: definer, BYPASSRLS, platform-only, audit identity assertion added.
- Guard trigger: invoker, unchanged correctly.
- 27 policies plus 2 users policies: consistent mapping; no new cross-tenant predicate found.
- Worker: no trusted context; disabled boundary recorded.

---

## 7. Deployment and rollback assessment

- Atomic M1/M2/M3 transaction is appropriate; no intermediate authorization state during DDL transaction.
- Readiness gate design is sound but absent; cutover cannot be mechanically refused today.
- DB-first rollback rule is correct; application rollback after DB commit breaks public booking and is explicitly prohibited.
- Strict reverse downgrade order restores Stage-0 catalog state; owner acceptance required.
- No undocumented authorization bypass found in the proposed sequence.

---

## 8. Test coverage assessment

48 proposed scenarios all require real PostgreSQL RLS; no security claim relies solely on mocks.

**Already executed as preserved evidence (not new tests in this review):**
- Stage-0 identity/ACL/policy/GUC probes S-00…S-16.
- OD-5 catalog baseline E-00…E-12.

**Executable against current code as negative baseline (expected current behavior, not post-fix):**
- forged/missing/malformed GUC (tests 1–5), cross-backend (8), worker denial (14), missing context (6), expired context (7 with corrected thresholds).

**Require implementation or future infrastructure:**
- public cleanup and nonce isolation (20, 21, 29, 30, 32, 42, 43) — T-01 fix needed;
- policy unions and public write matrix (17, 22, 26, 33, 44–48);
- N-01 helpers (35–39) — T-02/T-03 decisions needed;
- readiness gate (31, 40, 41) — infrastructure absent;
- admin-created User INSERT semantics — owner requirements undefined.

**Additional test needed:** shortened clinic TTL when `auth_session_context.expires_at < now()+5m` (clinic expiry is `LEAST(session, auth_context, now+5m)`).

---

## 9. Unresolved technical blockers

- **T-01 (Medium):** `end_public_contexts` must match `(nonce, backend_pid, backend_start)` element-wise, e.g. via `unnest(...) WITH ORDINALITY` or a composite-key array, not three independent `ANY()` predicates.
- **T-02 (Medium):** specify receptionist role verification for `lookup_clinic_user_names` without relying on the admin-only b5 helper.
- **T-03 (Medium):** define the admin-created User registration/INSERT workflow and authorization; no `users` INSERT policy exists today.
- N-02 infrastructure absent (deployment blocker, not design defect).
- R-05 Alternative A/B selection pending.
- D4, F-11, F-09, ANCHOR-1–7 and G2 evidence scope pending.

---

## 10. Owner decision register

| Item | Classification | Status |
|---|---|---|
| N-01 helper function authorization | Implementation authorization | Pending |
| Global-email lookup eligibility | Owner design decision | Pending |
| Admin-created User registration / INSERT authorization | Owner design decision + technical prerequisite | Pending (T-03) |
| N-02 manifest/registry/cutover tool authorization | Implementation authorization | Pending; deployment blocker |
| Manifest signatories / approval policy | Owner governance decision | Pending |
| N-03 `end_public_contexts` authorization | Implementation authorization | Pending; T-01 first |
| N-04 Alternative A vs B | Owner design decision / risk acceptance | Pending |
| D4 suspended-clinic admin semantics | Owner design decision | Pending |
| F-11 worker boundary | Owner design decision / risk acceptance | Pending |
| F-09 rollback acceptance | Risk acceptance | Pending |
| ANCHOR-1–7 | Evidence requirement / owner decisions | Pending |
| G2 evidence scope | Evidence requirement | Pending |
| D3 final O12 authorization | Implementation authorization | Pending |

Prior approvals (OD-5 evidence exercise, D1/D2/D7 documentation corrections, D5 Stage-0 probe) are **not** implementation authorization for O12.

---

## 11. Recommended next step

Produce a short final correction set for T-01, T-02 and T-03, then return for a final validation review. After that, if no further technical blockers remain, the owner may consider a separate scoped implementation authorization. Do not implement before that authorization.

---

## 12. Confirmations

- Only this new final review report was created in this task.
- All earlier O12 design and review documents remain unchanged.
- No code, tests, database objects, roles, grants, privileges, policies or functions were modified.
- No production access, DDL/DML, commit, push or deployment occurred.
- O12 remains **unresolved**; G2 remains **open**; implementation remains **unauthorized**. This verdict is not implementation approval.
