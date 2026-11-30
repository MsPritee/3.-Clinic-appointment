# CF-SEC-1-C — O12 Stage-1 Independent Re-Review

**Date:** 2026-11-25
**Review target:** corrected O12 Stage-1 design set:
1. `CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md`
2. `CF_SEC_1_C_O12_STAGE1_INDEPENDENT_REVIEW.md`
3. `CF_SEC_1_C_O12_STAGE1_CORRECTIONS.md`
**Posture:** strictly read-only independent re-review before implementation authorization. No code, migration, test, grant, policy, function or database change was made; original documents were not modified.

## 1. Executive verdict

**NEEDS CORRECTIONS — specific remediable issues remain.**

The three original Critical findings are technically resolved: user identity continuity is now grounded in verified ledger semantics, public cleanup has a concrete concurrency-safe function design, and deployment safety has an explicit all-instances gate and DB-first rollback. The two original High findings are substantially resolved, with F-04 requiring an owner grant decision and F-05 now correctly treated as an atomic transaction.

However, the re-review found five remediable issues that must be corrected before the design can be approved for owner implementation-authorization review:
- **R-01 (Medium):** the four pre-existing trusted-context policies (`users_read_self`, `users_update_self`, `session_isolation`, `token_isolation`) are **not** kind-aware and are not covered by the new `TRUSTED_USER()` correction; `users_read_self` will return no rows after clinic binding.
- **R-02 (Medium):** TTL claim is imprecise — clinic-context rows expire in ≤5 minutes (`a20000000001`), not 15 minutes; public/user rows are 15 minutes. Test scenario 7 uses the wrong threshold.
- **R-03 (Medium):** the readiness gate is described but not mechanically specified, and the required inventory of all application processes/database callers is absent.
- **R-04 (Medium):** `end_public_contexts` design grants and cleanup retry behavior need explicit owner authorization and application finalization; currently design-only with no evidence.
- **R-05 (Low):** the public write allowlist is application-enforced only; owner decision pending for DB enforcement.

No fundamental architectural flaw remains; none of these issues is an authorization bypass by itself. After correction, another short re-review should be sufficient.

---

## 2. Finding-by-finding verification (F-01 … F-14)

| ID | Original severity | Original concern | Correction section | Technical assessment | Evidence examined | Remaining risk / missing proof | Disposition |
|---|---|---|---|---|---|---|---|
| **F-01** | Critical | `trusted_user_id()` NULL after clinic binding | §1.2, §3, §10 | `COALESCE(trusted_user_id(), trusted_clinic_user_id())` selects the single valid ledger row. PK `(backend_pid, backend_start, nonce)` plus delete-before-insert in every `begin_*` proves at most one row per backend; both getters filter backend binding and expiry. Correct. | `f0a7c3b91e46:54-79,254-273`; `a20000000001:155-253`; `b5c100000001:36-53`; S-15 | None for the five corrected policies; see R-01 for the four unchanged trusted policies | **RESOLVED** |
| **F-02** | Critical | Public cleanup impossible (NULL session_id) | §4 | `end_public_contexts(nonces,pids)` with `kind='public'` filter is definer-owned, pinned, nonce/pid-scoped; cannot delete user/clinic rows. Application lifecycle/failure policy specified. | `a23b00000001:38-95`; `a20000000001` PK; correction §4 | Function is design-only; requires owner authorization and implementation evidence (R-04) | **PARTIALLY RESOLVED** |
| **F-03** | Critical | Rolling deployment fail-closed for public booking | §5 | All-instances gate + DB-first rollback is correct in principle and removes the informal "app first" assumption. | correction §5; `worker.py`; `deps.py`; `session.py` | Gate mechanism/evidence and full DB-caller inventory missing (R-03) | **PARTIALLY RESOLVED** |
| **F-04** | High | `begin_public_context` PUBLIC EXECUTE / arbitrary clinic ID | §6 | Current grant to SQL PUBLIC verified (`f0a7c3b91e46`). Correction restricts to runtime, documents definer/search_path/validation, and requires slug-derived clinic id. | `f0a7c3b91e46:192-247`; `services/tenancy.py:get_public_clinic`; `api/v2/public.py` | Grant change needs owner implementation authorization; no test yet for direct forged clinic UUID | **PARTIALLY RESOLVED** |
| **F-05** | High | DB-M1 mischaracterized as benign | §7 | Correctly reclassified as one atomic transaction with M2/M3; no intermediate state; rehearsal defined. PostgreSQL DDL is transactional. | correction §7; migration chain | Rollback rehearsal evidence not yet produced (expected pre-implementation) | **RESOLVED (design)** |
| **F-06** | Medium | Membership admin semantics changed by b5 helper | §8.1 | Two owner options documented; no silent semantic change. | `a21a00000001`; `b5c100000001`; S-03 rows 20/21/23 | D4 unresolved; suspended-clinic behavior undecided | **PARTIALLY RESOLVED — owner decision** |
| **F-07** | Medium | Idempotency scope expression | §8.2, §10 | Exact expression given; `global` preserved; NULL guards explicit and semantically neutral. | S-03 idempotency_scope; correction §8.2 | Test scenario 24 not yet executed | **RESOLVED (design)** |
| **F-08** | Low | Notifications WITH CHECK NULL-gap | §8.3 | Correctly identified as hardening, not fail-open (`NULL OR NULL` denies). | S-03 notification_isolation | Test scenario with both identities absent not yet executed | **RESOLVED (design)** |
| **F-09** | Medium | Partial downgrade reintroduces GUC trust | §8.4, §12 | Strict reverse order and explicit owner acceptance documented; no traffic during partial downgrade. | correction §8.4 | Rehearsal evidence pending | **RESOLVED (design)** |
| **F-10** | Medium | Platform audit identity | §8.5 | Assertion added; compatibility session prohibited; `is_platform_admin()` already trusted via `a21b`. | `deps.py:get_platform_db`; `platform_set_clinic_status` S-16 | Test not executed | **RESOLVED (design)** |
| **F-11** | High* | Worker tenant context not established | §8.6 | Fail-closed boundary documented; auth worker remains RLS-scoped; no GUC workaround. | `worker.py:31-56,94-111`; `f0a7c3b91e49` | Owner decision to accept disabled tenant worker; see severity discrepancy §9 | **PARTIALLY RESOLVED — owner decision** |
| **F-12** | Medium | Tests must use real PostgreSQL RLS | §8.7, §13 | All 26 scenarios marked `REAL PG=YES`; no mocks allowed. | correction §13 | CI evidence pending | **RESOLVED (design)** |
| **F-13** | Medium | Concurrent nonce isolation | §8.8, §13 tests 20,25 | Added public and same-session nonce isolation tests. | correction §8.8 | Test execution pending | **RESOLVED (design)** |
| **F-14** | Low | Public write allowlist | §9 | Application allowlist + negative DB tests specified. | service inspection (`booking.py`, `patients.py`, `counters.py`) | DB enforcement undecided (R-05) | **PARTIALLY RESOLVED — owner decision** |

\* See §9 for authoritative severity and the original review's summary-count discrepancy.

---

## 3. Evidence-to-claim traceability

| Claim in correction | Source evidence | Independent check |
|---|---|---|
| Ledger has PK `(backend_pid, backend_start, nonce)` and kind check | `f0a7c3b91e46:54-70` | Verified in migration source |
| Every `begin_*` deletes all rows for backend before insert | `f0a7c3b91e46:154-170,211-225`; `a20000000001:225-253,407-418` | Verified; supports single-row invariant |
| `trusted_user_id()` is kind='user' only | S-15 / `f0a7c3b91e46:254-273` | Verified |
| `trusted_clinic_user_id()` is kind='clinic' with user+clinic not null | `b5c100000001:36-53` | Verified |
| `begin_clinic_context` validates session/user/membership/clinic and sets expiry ≤5 min | `a20000000001:155-253` | Verified; reveals R-02 |
| `begin_public_context` grants include SQL PUBLIC | `f0a7c3b91e46:243-247` | Verified; supports F-04 |
| `end_request_contexts` rejects NULL session_id | `a23b00000001:38-57` | Verified; supports F-02 |
| 27 policies depend on legacy getters; 4 already trusted | S-03, S-06, S-07 | Verified |
| Worker fails closed without context | `worker.py:31-56` | Verified |
| Staff lookup queries `users` under clinic context | `clinic.py:263`; S-07 `users_read_self` = trusted_user_id | Verified; reveals R-01 |

---

## 4. Corrected identity and context lifecycle assessment

- **F-01:** technically sound. The single-row-per-backend invariant is enforced by function discipline, not a database constraint; this is acceptable but must be regression-tested (test 19/25). `TRUSTED_USER()` is deterministic and fail-closed; it does not merge two simultaneous identities because they cannot coexist.
- **F-02:** design is sound but incomplete until `end_public_contexts` is authorized and implemented. The cleanup function cannot touch user/clinic rows because of the `kind='public'` predicate; nonce+pid scoping prevents cross-request deletion. Exception/cancellation handling mirrors the existing proof-context pattern. TTL fallback must distinguish 15-minute public/user rows from ≤5-minute clinic rows (R-02).
- **Backend binding:** both trusted getters filter `backend_pid` and `backend_start`; `end_*` uses nonce+pid; pool re-establishment in `RLSSession.after_begin` generates new nonces. No stale-context inheritance path found.
- **R-01 (new):** `users_read_self` / `users_update_self`, `session_isolation`, `token_isolation` still use `trusted_user_id()` only. After clinic binding, `trusted_user_id()` is NULL. `get_current_user` runs before binding so login/me works, but `clinic.py:263` staff creation queries `User` by email after binding and would return no row. This is pre-existing (introduced by a22g), not caused by O12, but the corrected design claims identity continuity and must address it: either extend those four policies to `TRUSTED_USER()` (requires owner-approved migration) or document a different trusted path and test it.

---

## 5. Deployment/cutover and rollback assessment

- M1/M2/M3 atomic transaction is appropriate; PostgreSQL DDL is transactional and no `CONCURRENTLY` operations are proposed.
- Intermediate states: none exposed during transaction; after commit, all policies switch atomically. Application rollback after DB commit breaks public booking — correctly handled by DB-first rollback rule.
- Readiness gate: described as a health field plus migration-tooling refusal, but no concrete implementation, owner, or evidence is specified. It does not currently make cutover *impossible*; it only says it should. Requires mechanical enforcement (R-03).
- DB caller inventory: the correction says "other DB callers inventoried" but provides no list. At minimum the repository contains API/uvicorn, `worker.py` (tenant + auth modes), `app/cli.py`, `backend/scripts`, Alembic migrations, pytest harness, and the standalone clinic website integration (external). Each must be classified as trusted-context-aware or excluded from tenant tables.
- Rollback: strict reverse order is correct. Downgrade restoring GUC trust is a deliberate recovery path; owner acceptance required.

---

## 6. Function and policy security assessment

### SECURITY DEFINER functions (affected)
| Function | Owner/login | SecDef | Search path | Grants target | Validation | Identity | Tenant boundary | Caller input |
|---|---|---|---|---|---|---|---|---|
| legacy getters | test_admin / no login | Invoker | pinned | explicit; PUBLIC revoked | none | delegates to trusted | none | GUC read removed |
| trusted getters | definer / no login | Definer | pinned | app/runtime/auth/platform | null/expiry/backend | ledger | user or clinic | none |
| `begin_request_context` | definer | Definer | pinned | app/runtime/auth/platform | proof hash, regex, session | session proof | session | sid/raw/nonce |
| `begin_clinic_context` | definer | Definer | pinned | app/runtime | regex, session, membership, clinic active | ledger | clinic | clinic_id/nonce |
| `begin_public_context` | definer | Definer | pinned | runtime only (target) | regex, clinic active | clinic row | clinic | clinic_id/nonce |
| `end_request_contexts` | definer | Definer | pinned | runtime/platform | nonce/pid/session | capability | proof contexts | session/nonces/pids |
| `end_public_contexts` (new) | definer | Definer | pinned | runtime only (target) | nonce/pid/kind | capability | public contexts | nonces/pids |
| `is_active_clinic_admin*` | D4 pending | Definer | pinned | app | dependent on option | principal | membership | clinic_id |
| `platform_set_clinic_status` | definer | Definer | pinned | platform | status/reason/lock | trusted user | any clinic (BYPASSRLS) | clinic_id/status/reason |

No function found to return raw tenant rows to an unauthorized principal at catalog level. Runtime cross-tenant tests remain NOT RUN.

### Policy semantics
- 19 pure clinic predicates: correct and semantics preserved.
- Membership insert/select/delete/update: corrected with `TRUSTED_USER()` and staff clinic; F-06 owner decision pending; suspended-clinic behavior undecided.
- Clinics listing: corrected; subquery on `clinic_memberships` remains subject to RLS but membership_select corrected allows self visibility.
- Idempotency: exact expression preserves `global`.
- Notification reads/notifications: user branch corrected; WITH CHECK guard is hardening only.
- Existing four trusted policies: see R-01 — not fully compatible after clinic binding.
- Platform audit: assertion added.
- Public write allowlist: application-level only; owner decision pending.

---

## 7. Acceptance-test coverage assessment

All 26 scenarios are marked real PostgreSQL RLS, satisfying F-12. Coverage mapping:
- Forged/missing/malformed GUC: tests 1–5.
- Expired context: test 7, but threshold must change from `>15m` to `>5m` for clinic contexts (R-02).
- `kind='clinic'` identity: test 19 (must also cover users/staff lookup — R-01).
- Cross-backend: tests 8, 25.
- Concurrent nonce isolation: tests 20, 25.
- Public cleanup: tests 20, 21; missing explicit assertion that public cleanup cannot delete user/clinic rows.
- Forged clinic ID: tests 17, 22.
- Suspended-clinic admin: test 23 (outcome depends on D4).
- Pooled connections: test 9.
- Worker denial: test 14.
- Public write restrictions: test 26.
- Rollback: test 16.

**Insufficiently specified tests:**
- Test 7 TTL threshold (R-02).
- Test 19 must include staff creation / `users` query after clinic binding (R-01).
- Test 20 must assert `end_public_contexts` cannot delete user/clinic ledger rows.
- Test 22 must include direct DB call to `begin_public_context` by a non-runtime role expecting 42501.
- Test 23 outcome cannot be fixed until D4 is decided.

---

## 8. Remaining technical blockers

1. **R-01 (Medium):** existing four trusted policies are not kind-aware; staff lookup under clinic context fails. Requires owner-approved policy change or documented alternative plus test.
2. **R-02 (Medium):** TTL precision — clinic context ≤5 minutes; correction and tests must state this.
3. **R-03 (Medium):** enforceable readiness gate mechanism and full DB-caller inventory missing.
4. **R-04 (Medium):** `end_public_contexts` function and application cleanup code remain design-only; owner authorization needed before implementation.
5. **R-05 (Low):** public write allowlist not DB-enforced; owner decision needed.
6. F-06/D4, F-09 rollback acceptance, F-11 worker boundary, F-14 DB restriction remain owner decisions.

---

## 9. Severity discrepancy (F-11)

The original review's finding register labels **F-11 as High** ("Worker tenant context is not established; design defers without resolution"), while its summary table reports High=2 (F-04, F-05) and Medium=7. Counting the original findings yields Critical=3, High=3 (F-04, F-05, F-11), Medium=6, Low=2 = 14. The authoritative severity is **High** from the finding register; the summary table contains a counting error. The correction document correctly treats F-11 as High and records the discrepancy. This re-review does not silently alter the finding; it records the inconsistency for owner/reviewer reconciliation. It does not change the technical disposition.

---

## 10. Outstanding owner decisions

- **D3** — final O12 approval after this re-review and correction of R-01…R-05.
- **D4** — `is_active_clinic_admin` disposition and suspended-clinic membership behavior.
- Authorization for new `end_public_contexts` function and restricted `begin_public_context` grants.
- Rollback acceptance that downgrade restores GUC-based trust.
- Worker boundary (tenant worker disabled vs designed trusted context).
- Public write allowlist DB enforcement.
- ANCHOR-1–7 and G2 evidence scope unchanged.

Prior OD-5 evidence-exercise approval is **not** implementation authorization for O12.

---

## 11. Recommended next action

Produce a short correction addendum addressing R-01 through R-05 (exact policy changes for the four trusted policies, TTL correction, concrete readiness gate + caller inventory, public cleanup authorization request, and public-write enforcement decision), then return for a focused re-review. Do not authorize implementation before that re-review and explicit owner approval.

---

## 12. Statement of no implementation

This re-review was read-only. No implementation, migration, DDL/DML, role/grant/privilege change, policy/function/application/test change, production access, commit, push or deployment occurred. The original design, original review and correction document were not modified. O12 is **not resolved**, G2 is **not closed**, and implementation is **not authorized**.
