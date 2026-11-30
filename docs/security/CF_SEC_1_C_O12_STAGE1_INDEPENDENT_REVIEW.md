# CF-SEC-1-C — O12 Stage-1 Independent Design Review

**Date:** 2026-11-25
**Review target:** `docs/security/CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md`
**Posture:** Independent adversarial read-only review before implementation authorization.
**Evidence used:** Stage-0 evidence `var/evidence/o12-stage0-2026-11-25/` (S-00…S-16), G2 baseline `var/evidence/g2-baseline-2026-11-25/` (E-00…E-12), original migrations, current application source, and the Stage-1 design document. No new database command was executed; the current policy inventory was taken from preserved evidence S-03/S-06/S-07.

## Overall verdict

**NOT READY — CRITICAL CORRECTIONS REQUIRED.** Implementation must not be authorized on this version of the design. Three Critical findings affect correctness of tenant authorization and public-booking context lifecycle; two High findings affect deployment safety and public-context privilege surface. The design is otherwise well-structured, but the identified defects would break authorization semantics or fail closed in production paths.

### Finding counts
| Severity | Count |
|---|---:|
| Critical | 3 |
| High | 2 |
| Medium | 7 |
| Low | 2 |
| **Total** | **14** |

---

## 1. Verification of all 27 policy replacements

I compared each of the 27 rows in design §3.1 with (a) the original policy definitions in `ec102d445fbc`, `b4e7c2a91d38`, `c2e8b47f1a63`, `f0a7c3b91e4c`, `a39c3680c0c7`, (b) current evidence S-03, (c) proposed predicates in the design, and (d) trusted getter definitions from `a20000000001`, `f0a7c3b91e46`, `b5c100000001` and evidence S-15.

**Result:** the 19 pure clinic predicates (#1–#19) map correctly to `trusted_clinic_id()` for SELECT/INSERT/UPDATE/DELETE, provided a trusted context of kind `user`, `clinic` or `public` exists. `trusted_clinic_id()` allows all three kinds and returns the ledger `clinic_id`. No privilege expansion found in those 19.

The dual-identity and special policies require corrections documented in F-01, F-06, F-07 and F-08 below.

---

## 2. Findings

### F-01 — CRITICAL — User identity getter is wrong after clinic binding
**Sections:** §3.1 rows #21, #22, #24, #26, #27; §5 DB-M2 templates.
**Affected objects:** `clinic_memberships` (insert/select), `clinics` (listing), `notification_reads`, `notifications`.
**Fact:** `app.trusted_user_id()` reads ledger rows with `kind = 'user'` only (S-15 / `f0a7c3b91e46`). `app.begin_clinic_context` (`a20000000001`) **deletes** the user row and inserts a row with `kind = 'clinic'`. After clinic resolution, `trusted_user_id()` therefore returns NULL. The design replaces every `current_user_id()` reference with `trusted_user_id()`.
**Consequence:** clinic switcher (`clinics` policy), cross-clinic membership visibility, user-scoped notification reads and user-scoped notifications break once a clinic context is established. Current GUC dual-write masks this today; after cutover it does not.
**Silent downgrade?** No; it is a functional/authorization restriction not acknowledged by the design.
**Required correction:** use a user-identity source valid for both `kind='user'` and `kind='clinic'`, e.g. `COALESCE(app.trusted_user_id(), app.trusted_clinic_user_id())`, or introduce a definer-owned `app.trusted_principal_user_id()` returning `user_id` for `kind IN ('user','clinic')` with `user_id IS NOT NULL`. Update the design templates for all five policies.
**Acceptance criteria:** tests show user-scoped policies return correct rows both before and after `begin_clinic_context`; no NULL-identity gap in clinic listing, membership select, notification reads or notifications.

### F-02 — CRITICAL — Public-context cleanup is impossible with the existing cleanup function
**Sections:** §2.2 public gap, §5 APP-1, §7 scenarios 10 and 17, §8 rollback.
**Affected objects:** `app.end_request_contexts(uuid, text[], integer[])`, `app.begin_public_context(uuid, text)`, `app_private.request_context`.
**Fact:** `end_request_contexts` rejects `p_session_id IS NULL` (`a23b00000001`). `begin_public_context` inserts public rows with `session_id = NULL` (`f0a7c3b91e46`). The design says public context will be cleaned with `end_request_contexts`.
**Consequence:** public ledger rows cannot be deleted by the designed teardown; they rely on the 15-minute TTL, contradicting the design's cleanup claim and creating stale-context risk on pooled backends.
**Required correction:** design a public-specific bearer-capability cleanup, e.g. `app.end_public_contexts(p_nonces text[], p_backend_pids integer[])` matching `kind='public'` and `(backend_pid, nonce)`, with explicit grants, or authorize a change to `begin_public_context` to carry a synthetic session id (requires migration and owner approval). Update `set_trusted_user_context`/cleanup caching for public paths.
**Acceptance criteria:** after every public request, its ledger row is removed or explicitly recorded as TTL-fallback with sanitized logging; no stale public context is observable on a reused backend.

### F-03 — CRITICAL — Rolling deployment would fail closed for public booking
**Sections:** §5 APP-1 before DB-M1, §9 deployment ordering.
**Affected objects:** public v1/v2 booking, `get_public_clinic`, DB-M1.
**Fact:** DB-M1 makes legacy getters delegate to trusted getters, so all 27 policies immediately require trusted clinic identity. Current public routes set only the clinic GUC and never call `begin_public_context` (verified in `api/v1/public.py`, `api/v2/public.py`, `services/tenancy.py:get_public_clinic`).
**Consequence:** if any old application instance remains during or after DB-M1, public booking fails closed (no ledger row). The design's "application first" statement is not an enforced gate.
**Required correction:** make it an explicit checkpoint that APP-1 is deployed to **all** instances and public-context HTTP evidence is captured before DB-M1; add a deployment guard/feature flag so DB-M1 cannot run while old instances are live. Define rollback: DB rollback first, then app rollback.
**Acceptance criteria:** evidence of full app rollout; public booking succeeds on every instance after DB-M1; negative test shows fail-closed only when context is deliberately absent.

---

### F-04 — HIGH — `begin_public_context` can be invoked with arbitrary active clinic IDs
**Sections:** §3.2 definer table, §4, §7 tests 1/17.
**Affected objects:** `app.begin_public_context(uuid,text)`.
**Fact:** the migration grants EXECUTE to app, runtime, auth and `public` (SQL PUBLIC). The function accepts `p_clinic_id`, validates only that the clinic is active, and writes a trusted `kind='public'` ledger row.
**Consequence:** any principal with EXECUTE can create a trusted clinic context for any active clinic. The application currently resolves clinic from slug via `public_clinic_profile`, but the DB surface is broad. Caller-controlled clinic identity is not impossible at the DB layer.
**Required correction:** restrict EXECUTE to the minimal service role (e.g. `clinicflow_public` or runtime only; remove PUBLIC); document that API clinic IDs are never passed to this function; add negative test for forged clinic UUID and forged slug.
**Acceptance criteria:** audit of grants shows no PUBLIC EXECUTE; forged tenant identity yields 404/42501 and zero rows; public booking still works via trusted slug resolution.

### F-05 — HIGH — DB-M1 is not a benign compatibility step
**Sections:** §5 DB-M1 and DB-M2.
**Affected objects:** all 27 policies, both legacy getters.
**Fact:** redefining legacy getters to delegate to trusted getters changes effective authorization for all 27 policies at DB-M1, before DB-M2 "rewrites" them. DB-M2 is documentary/equivocation, not a separate safety boundary.
**Consequence:** a defect in M1 affects every tenant table at once; staged rollback granularity is illusory.
**Required correction:** combine M1+M2 into one atomic transaction with a single rehearsal, or reorder so explicit policy rewrites happen first and shims are changed afterwards under a verified equivalence proof. Do not present M1 as low-risk.
**Acceptance criteria:** single atomic cutover evidence; downgrade restores exact S-03 predicates and S-01 bodies in one transaction.

---

### F-06 — MEDIUM — Membership admin semantics changed by using the b5 clinic-bound helper
**Sections:** §3.1 rows #20, #21, #23.
**Fact:** current `app.is_active_clinic_admin(app.current_clinic_id())` checks membership/role/status only (`a21a00000001`). Proposed `app.is_active_clinic_admin_for_clinic_context(...)` additionally requires `p_clinic_id = trusted_staff_clinic_id()` and active clinic status (`b5c100000001`).
**Consequence:** staff can no longer perform membership writes on a suspended clinic; this may be intended but is a restriction not acknowledged.
**Required correction:** owner decision; document expected behavior; add test for admin action on suspended clinic.
**Acceptance criteria:** test shows either explicit denial with documented rationale or preserved behavior with alternate control.

### F-07 — MEDIUM — Idempotency scope expression needs exact specification
**Sections:** §3.1 row #25.
**Fact:** current expression uses `'user:' || current_user_id()::text`, `'clinic:' || current_clinic_id()::text` and `global`. With NULL, concatenation yields NULL; adding NOT NULL guards changes nothing for NULL cases but must not drop the `global` branch.
**Required correction:** write the full target boolean expression in the design, preserving `global` and both scoped branches with explicit guards.
**Acceptance criteria:** tests cover user-scoped, clinic-scoped and global keys; global behavior unchanged; cross-tenant scoped replay denied.

### F-08 — LOW — `notification_isolation` WITH CHECK NULL-gap is not fail-open
**Sections:** §3.1 row #27.
**Fact:** current `WITH CHECK (user_id = current_user_id()) OR (clinic_id = current_clinic_id())` evaluates to NULL when both getters are NULL; PostgreSQL treats NULL as not-true, so INSERT/UPDATE is denied. The proposed guard is clarity, not a vulnerability fix.
**Required correction:** label it as hardening/clarity; add a test with both identities absent to prove denial.
**Acceptance criteria:** insert with both identities NULL fails; no unauthorized row created.

### F-09 — MEDIUM — Partial downgrade can reintroduce GUC-based authorization
**Sections:** §8 rollback.
**Fact:** downgrading DB-M1 restores GUC-reading getters while other downgrades may leave trusted predicates; mixed states can either fail closed or re-enable caller-controlled GUC trust.
**Required correction:** mandate strict reverse order M5→M4→M3→M2→M1 in one controlled window, with evidence that no mixed state is exposed; explicitly record owner acceptance that rollback is a controlled return to legacy trust, not a security improvement.
**Acceptance criteria:** rehearsal shows full suites green at both complete states; no service traffic during partial downgrade.

### F-10 — MEDIUM — Platform audit identity depends on proof-bound platform context
**Sections:** §3.3, §4 `platform_set_clinic_status`.
**Fact:** the function writes `app.current_user_id()` into `audit_logs.actor_user_id`; after M1 this becomes `trusted_user_id()`, which requires `kind='user'`. `get_platform_db` establishes that context, but `create_platform_request_session` sets only the GUC.
**Consequence:** any platform path using the compatibility session would write NULL audit actor or fail.
**Required correction:** assert `trusted_user_id() IS NOT NULL` before audit write; prohibit compatibility session for platform operations.
**Acceptance criteria:** platform status change test shows audit actor equals authenticated platform user; non-proof path rejected.

### F-11 — HIGH — Worker tenant context is not established; design defers without resolution
**Sections:** §2.2 worker, §7 scenario 14.
**Fact:** `worker.run_once()` opens `SessionLocal()` and `_require_valid_context` checks `session.info['rls_context']`, which is empty. Tenant worker ticks therefore fail closed. The design calls worker "regression only" but lists worker scenarios.
**Consequence:** background tenant work (reminders/outbox) cannot run; after cutover a GUC-only worker would be useless and must not be "fixed" by setting GUCs.
**Required correction:** decide whether tenant worker stays disabled with recorded evidence, or design a service-level trusted context (e.g. a definer-issued worker context with explicit clinic scope and expiry). Do not reintroduce GUC authorization.
**Acceptance criteria:** documented owner decision; worker test shows fail-closed when unscoped and correct behavior only with designed trusted context.

### F-12 — MEDIUM — Tests do not explicitly require real PostgreSQL RLS
**Sections:** §7 all scenarios.
**Fact:** scenario table lists modules and expected results but does not state that tests must run against real PostgreSQL with RLS, not mocks.
**Required correction:** mark every DB/RLS scenario as "real disposable PostgreSQL, role-separated, no mocks"; keep HTTP tests on real DB-backed API.
**Acceptance criteria:** CI evidence shows role-separated DB and no mocked policy evaluation for these tests.

### F-13 — MEDIUM — Missing nonce-isolation and other-backend public tests
**Sections:** §7 scenarios 8, 10.
**Fact:** scenario 8 covers generic other-backend context; no explicit test for two concurrent public requests sharing a session/ledger key or for public nonce isolation after F-02 correction.
**Required correction:** add tests: (a) two public requests with different nonces on same backend/pool; (b) cleanup of one does not remove the other; (c) other backend cannot read public context.
**Acceptance criteria:** ledger rows isolated; no cross-request cleanup; no stale context on reuse.

### F-14 — LOW — Public-context write scope needs a table matrix
**Sections:** §3.1 clinic policies, §7 scenario 17.
**Fact:** `trusted_clinic_id()` permits kind='public', so public context can write every clinic-scoped table whose policy is ALL, not only booking-related tables. Compensating application control is assumed.
**Required correction:** list tables a public context may legitimately write and add negative tests for unintended tables (e.g. `clinic_settings`, `payments`, `users`).
**Acceptance criteria:** public booking writes only approved tables; other writes denied.

---

## 3. Public booking context — priority review findings

Entry points verified: v1 `GET/POST /api/v1/public/clinics/{slug}/...` and v2 `POST /api/v2/public/clinics/{slug}/book`; both use `get_anonymous_request_db` → `create_request_session`; clinic identity resolved in `get_public_clinic` via definer `app.public_clinic_profile(:slug)` then GUC set. No `begin_public_context`, no nonce, no trusted ledger row — matching Stage-0 evidence.

- Caller-supplied clinic IDs are not accepted by the API (slug only), but `begin_public_context` accepts a clinic UUID at DB level — see F-04.
- Expiry: ledger rows expire in 15 minutes; mid-request expiry yields NULL getters and fail-closed denies — design should test long-running booking requests (add to F-13).
- Cleanup: blocked by F-02.
- Partial deployment: blocked by F-03.
- Negative tests required: forged clinic UUID in GUC; forged slug; missing public context; expired public context; context from another backend; pooled reuse after public request.

---

## 4. Trusted context lifecycle review

- Request path: `deps.get_request_db` validates v2 proof, establishes context, dual-writes, cleans up — sound, but identity assertion vs token is not explicit (F-10 class issue; add test).
- Login/refresh: `establish_response_context` establishes before protected reads — sound.
- Platform: `get_platform_db` proof-bound; compatibility session gap (F-10).
- Public: F-02, F-03, F-04, F-13.
- Worker: F-11.
- Pool reuse: `RLSSession.after_begin` re-establishes for proof-bound contexts; public caching not designed (F-02).
- Exceptions/rollback/cleanup: nonce-bound cleanup with TTL fallback is sound for proof contexts; not for public contexts (F-02).
- Forgery/reuse: proof hash + backend binding + nonce prevent forgery for authenticated paths; public path lacks proof (expected) but needs bounded scope (F-04).

---

## 5. SECURITY DEFINER review (affected functions)

| Function | Owner | Search path | Grants | Identity source | Tenant boundary | Caller input | Risk / finding |
|---|---|---|---|---|---|---|---|
| `trusted_user_id()` | definer | pg_catalog, public | app/runtime/auth/platform | kind='user' ledger | user-scoped | none | F-01 (kind gap) |
| `trusted_clinic_id()` | definer | pg_catalog, public | app/runtime/auth/platform | kind user/clinic/public | clinic from ledger | none | public writes F-14 |
| `trusted_staff_clinic_id()` | definer | pg_catalog, public | app/runtime | kind user/clinic, user not null | clinic-bound | none | used by b5 helper; sound |
| `trusted_clinic_user_id()` | definer | pg_catalog, public | granted roles | kind='clinic' | clinic-bound | none | F-01 remedy |
| `begin_request_context` | definer | pg_catalog, public, app_private | app/runtime/auth/platform | session + proof hash | session-bound | sid/raw/nonce | validated; no fallback |
| `begin_clinic_context` | definer | pg_catalog, public | app/runtime | user ledger + membership + clinic active | clinic-bound | clinic id, nonce | F-01 interaction |
| `begin_public_context` | definer | pg_catalog, public, app_private | app/runtime/auth/**PUBLIC** | clinic active check | clinic from caller id | clinic id, nonce | F-02/F-04 |
| `end_request_contexts` | definer | pg_catalog, public | runtime/platform | nonce + pid + session id | scoped cleanup | session/nonces/pids | F-02 (public unusable) |
| `is_active_clinic_admin` | test_admin | pg_catalog, public | app | trusted_user_id | membership only | clinic id | F-01; owner residue |
| `is_active_clinic_admin_for_clinic_context` | definer | pg_catalog, public | granted roles | trusted_clinic_user_id + staff clinic | clinic-bound + active clinic | clinic id | F-06 semantics |
| `platform_set_clinic_status` | definer | pg_catalog, public | platform | is_platform_admin → trusted_user_id | any clinic (BYPASSRLS) | clinic id/status/reason | F-10 audit actor |
| `guard_user_security_columns` | test_admin | pg_catalog, public | revoked PUBLIC | current_user/GUC flag | users trigger | row values | no change needed |

No function was found to return raw tenant rows to an unauthorized principal at catalog level, but G2-09/G2-10 negatives remain NOT RUN, so runtime cross-tenant behavior is not yet proven.

---

## 6. Test-quality review (18 scenarios)

Each scenario needs: setup, actor/tenant, attack/operation, expected HTTP/DB result, audit evidence, and real-PostgreSQL flag. The design lists modules and expected results but not these fields (F-12). Condensed required additions:

| # | Setup / actor | Attack / operation | Expected result | Audit evidence | Real PG? |
|---:|---|---|---|---|---|
| 1 | Two clinics, staff of A | Forge clinic GUC to B | 0 rows / 42501 on B | denial log, no data | Yes |
| 2 | Two users, staff A | Forge user GUC | self-policies 0 rows; 403/404 | denial log | Yes |
| 3 | No context | Protected route | 401/403 AUTH_CONTEXT_REQUIRED | auth failure log | Yes |
| 4 | Empty GUC | Getter call | NULL; deny | fail-closed log | Yes |
| 5 | Malformed UUID GUC | Getter call | cast error; deny | error log | Yes |
| 6 | No begin_* | Tenant query | deny | policy denial | Yes |
| 7 | Expired ledger row | Tenant query | NULL; deny | expiry log | Yes |
| 8 | Two backends | Context A used on B | NULL; no leak | backend binding log | Yes |
| 9 | Pool reuse after commit | New request | no bleed; revalidate | lifecycle trace | Yes |
| 10 | Force exception | Rollback/cleanup | rows removed or TTL logged | cleanup log, no nonce | Yes |
| 11 | Cross-tenant CRUD | Foreign clinic | 0 rows / constraint denial | negative matrix | Yes |
| 12 | Definer function | Unauthorized EXECUTE | 42501 | ACL evidence | Yes |
| 13 | Platform admin/non-admin | Status change | 403 or audited success | audit actor | Yes |
| 14 | Worker no context | Tenant tick | fail closed | worker log | Yes |
| 15 | PUBLIC execute attempt | Getter call | 42501 | ACL evidence | Yes |
| 16 | Downgrade rehearsal | Upgrade/downgrade | exact restore | hashes | Yes |
| 17 | Public booking | Valid slug + forged clinic id | booking only for resolved clinic; minimal response | appointment audit | Yes |
| 18 | Patient self-registration | Forged role/user | cannot create staff membership | membership audit | Yes |

**Missing tests:** F-01 kind='clinic' user identity; F-02 public cleanup; F-04 forged clinic UUID at DB layer; F-06 suspended-clinic admin; F-07 global idempotency; F-09 partial downgrade; F-10 platform compatibility session; F-13 concurrent public nonce isolation; F-14 public write table matrix; long-request mid-expiry.

---

## 7. Unresolved owner decisions

- O12 final resolution (D3) and `is_active_clinic_admin` disposition (D4).
- Approval of a new public-context cleanup function / schema change (F-02).
- Restriction of `begin_public_context` grants (F-04).
- Whether membership writes on suspended clinics are allowed (F-06).
- Whether tenant worker remains disabled or receives a designed trusted context (F-11).
- Rollback acceptance that downgrade restores GUC-based trust (F-09).
- ANCHOR-1–7 and G2 evidence scope remain open.

---

## 8. Required corrections before re-review

1. Fix F-01 with a kind-aware user identity getter and update all five affected policies.
2. Fix F-02 with a public cleanup design and update application caching/lifecycle.
3. Fix F-03 with an enforced all-instances-first deployment gate and rollback rule.
4. Fix F-04 by restricting grants and adding forged-clinic negative tests.
5. Fix F-05 by making M1+M2 one atomic cutover.
6. Address F-06…F-14 with documented decisions, exact expressions, test fields and added scenarios.

Re-submit the design for independent re-review after corrections. Do not implement before that review and explicit owner authorization.

---

## 9. Statement of no implementation

This review was read-only. No implementation, migration, DDL/DML, ownership, grant or privilege change, PUBLIC revoke, policy/function/application/test change, production access, commit, push or deployment occurred. The Stage-1 design document was not modified. O12 is not resolved; G2 is not closed; ANCHOR-2 approval and ANCHOR-1 Option D selection are unchanged. Wait for owner review after delivering this report.
