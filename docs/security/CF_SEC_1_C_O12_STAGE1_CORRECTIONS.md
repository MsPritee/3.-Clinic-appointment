# CF-SEC-1-C — O12 Stage-1 Design Corrections

**Date:** 2026-11-25
**Status:** CORRECTED DESIGN — READY FOR ANOTHER INDEPENDENT REVIEW. NOT IMPLEMENTATION AUTHORIZATION.
**Review addressed:** `docs/security/CF_SEC_1_C_O12_STAGE1_INDEPENDENT_REVIEW.md` — verdict `NOT READY — CRITICAL CORRECTIONS REQUIRED` (3 Critical, 2 High, 7 Medium, 2 Low).
**Boundary:** Design/documentation only. No application code, tests, migrations, schema, roles, grants, privileges, policies or functions were modified. No DB was contacted. Original Stage-1 design and independent review remain unchanged.

---

## 0. Finding-to-correction traceability

| ID | Severity | Disposition | Correction section |
|---|---|---|---|
| F-01 | Critical | Corrected — kind-aware user identity | §3 |
| F-02 | Critical | Corrected — public cleanup | §4 |
| F-03 | Critical | Corrected — enforced deployment gate | §5 |
| F-04 | High | Corrected — public context authority | §6 |
| F-05 | High | Corrected — atomic cutover | §7 |
| F-06 | Medium | Corrected with unresolved owner decision D4 | §8.1 |
| F-07 | Medium | Corrected — exact idempotency expression | §8.2 |
| F-08 | Low | Corrected — WITH CHECK clarified | §8.3 |
| F-09 | Medium | Corrected — strict reverse downgrade | §8.4 |
| F-10 | Medium | Corrected — platform audit assertion | §8.5 |
| F-11 | High→still High in review | Corrected — worker boundary decision | §8.6 |
| F-12 | Medium | Corrected — real-PostgreSQL test mandate | §8.7 |
| F-13 | Medium | Corrected — nonce isolation tests | §8.8 |
| F-14 | Low | Corrected — public write allowlist | §8.9 |

> Note: the review classified F-11 as High; the summary table in §1 of that review reports 2 High findings (F-04, F-05) and places F-11 among Medium findings, an internal inconsistency. This correction treats F-11 as **High** because it affects background execution safety, and records the inconsistency as an unresolved review-record defect requiring no implementation action.

---

## 1. Corrected context lifecycle

### 1.1 Sequence (text)

```
Anonymous public booking:
  slug → app.public_clinic_profile(:slug) [definer, active clinic only]
       → clinic_id (server-resolved)
       → app.begin_public_context(clinic_id, nonce) [definer]
       → ledger row kind='public', user_id=NULL, session_id=NULL, clinic_id set
       → trusted_clinic_id() returns clinic; trusted_user_id()/trusted_clinic_user_id() NULL
       → public write allowlist applies (§9)
       → on exit: end_trusted_public_context (§4) → deterministic cleanup

Authenticated request:
  verified v2 token (sid/ctx) → app.begin_request_context(sid, raw, nonce)
       → ledger row kind='user', user_id set, clinic_id NULL
       → COALESCE(trusted_user_id(), trusted_clinic_user_id()) = user identity
       → resolve_clinic → app.begin_clinic_context(clinic_id, nonce)
       → deletes user row, inserts kind='clinic' with user_id + clinic_id
       → COALESCE(...) still = same user identity; trusted_clinic_id() = selected clinic
       → on exit: end_trusted_context → end_request_contexts(session_id, nonces, pids)

Pooled/new backend:
  RLSSession.after_begin revalidates via begin_request_context; if clinic bound,
  rebinds via begin_clinic_context; new nonce recorded for cleanup.

Platform:
  proof-bound platform session → kind='user' context; user identity available;
  platform audit writes assert trusted identity before mutation.

Worker:
  no trusted context by design; tenant worker fails closed. See §8.6.
```

### 1.2 Ledger semantics proved from source (F-01 support)

- Table `app_private.request_context`: `PRIMARY KEY (backend_pid, backend_start, nonce)`, `kind CHECK IN ('user','clinic','public')`, `expires_at > created_at`, index on `expires_at`, owner `clinicflow_definer`, RLS enabled, revoked from app/runtime/auth/platform/PUBLIC (`f0a7c3b91e46:54-79`).
- Every `begin_*` function first **deletes all rows for the current `(backend_pid, backend_start)`** then inserts exactly one row (`f0a7c3b91e46:154-170`, `a20000000001:225-253`, `f0a7c3b91e46:211-225`). Therefore at most one identity row exists per backend at any time; `kind='user'` and `kind='clinic'` rows cannot coexist for the same backend.
- `trusted_user_id()` filters `kind='user'`, `user_id NOT NULL`, `expires_at > now()`, and backend binding (`f0a7c3b91e46:254-273`).
- `trusted_clinic_user_id()` filters `kind='clinic'`, `user_id NOT NULL`, `clinic_id NOT NULL`, expiry and backend binding (`b5c100000001:36-53`).
- `begin_clinic_context` revalidates session, user active, context expiry, active membership and active clinic before replacing the row (`a20000000001:155-253`).
- Cleanup is nonce-bound and backend-pid-bound (`a23b00000001`), so concurrent requests with different nonces cannot delete each other's rows.

**Conclusion:** a `COALESCE(trusted_user_id(), trusted_clinic_user_id())` cannot merge two simultaneous identities because only one row can exist per backend. It is deterministic, fail-closed on expiry, and backend-bound. It does **not** invent proof; it selects the single valid row. This is the Stage-1 correction; a dedicated named getter may be added later with owner approval.

---

## 2. Identity-source matrix

| Context | `trusted_user_id()` | `trusted_clinic_user_id()` | `trusted_clinic_id()` | `trusted_staff_clinic_id()` | Correct user source | Correct clinic source |
|---|---|---|---|---|---|---|
| `user` (after login, no clinic) | user_id | NULL | NULL | NULL | `trusted_user_id()` | none |
| `clinic` (after clinic selection) | NULL | user_id | clinic_id | clinic_id | `trusted_clinic_user_id()` | `trusted_clinic_id()` / `trusted_staff_clinic_id()` |
| `public` (anonymous booking) | NULL | NULL | clinic_id | NULL (user_id NULL) | none | `trusted_clinic_id()` |
| `platform` (proof-bound) | user_id | NULL | NULL | NULL | `trusted_user_id()` | none |
| worker (no designed context) | NULL | NULL | NULL | NULL | none | none |

Canonical user expression used in policies:
`COALESCE(app.trusted_user_id(), app.trusted_clinic_user_id())` — abbreviated below as `TRUSTED_USER()`.

---

## 3. F-01 — CRITICAL — User identity continuity (corrected)

**Finding:** design used `trusted_user_id()` for all user branches; it returns NULL after `begin_clinic_context` replaces the ledger row with `kind='clinic'`.

**Correction:**
- Replace every authorization-path user identity with `TRUSTED_USER()` as defined above.
- Preserve separation: `TRUSTED_USER()` answers "who is the caller"; `trusted_clinic_id()` / `trusted_staff_clinic_id()` answer "which clinic is selected". Public context has clinic identity but no user identity.
- Affected policies corrected: `clinic_memberships.membership_insert` self branch, `clinic_memberships.membership_select` user branch, `clinics.clinic_isolation` subquery, `notification_reads` user branch, `notifications` user branch (USING and WITH CHECK).
- No new DB object is required for Stage-1; the expression is inline in policy bodies. A named definer getter is an optional later hardening requiring separate approval.

**Acceptance evidence:** tests must show identical results before and after clinic binding for: clinic listing, own membership visibility, patient self-membership insert, notification reads, user-scoped notifications. Tests must run on real PostgreSQL RLS.

---

## 4. F-02 — CRITICAL — Public context cleanup (corrected)

**Finding:** `end_request_contexts` rejects NULL `session_id`; public rows have `session_id=NULL`, so designed cleanup cannot remove them.

**Correction — new definer function (design level; requires authorized migration):**
```sql
CREATE OR REPLACE FUNCTION app.end_public_contexts(
    p_nonces text[],
    p_backend_pids integer[] DEFAULT NULL
) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
BEGIN
    IF p_nonces IS NULL OR cardinality(p_nonces) = 0 OR cardinality(p_nonces) > 64 THEN
        RAISE EXCEPTION 'invalid cleanup keys' USING ERRCODE = '22023';
    END IF;
    IF EXISTS (SELECT 1 FROM unnest(p_nonces) n
               WHERE n IS NULL OR n !~ '^[A-Za-z0-9_-]{16,64}$') THEN
        RAISE EXCEPTION 'malformed context nonce' USING ERRCODE = '22023';
    END IF;
    DELETE FROM app_private.request_context rc
     WHERE rc.kind = 'public'
       AND rc.nonce = ANY (p_nonces)
       AND (p_backend_pids IS NULL OR rc.backend_pid = ANY (p_backend_pids));
    GET DIAGNOSTICS ...;
    RETURN ...;
END;
$$;
ALTER FUNCTION app.end_public_contexts(text[], integer[]) OWNER TO clinicflow_definer;
REVOKE ALL ON FUNCTION app.end_public_contexts(text[], integer[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.end_public_contexts(text[], integer[]) TO clinicflow_rls_runtime;
```
- Function is definer-owned, pinned search_path, no client input other than server-generated nonces/pids, tenant boundary `kind='public'` only.
- It cannot delete user/clinic rows (kind filter), so one request cannot remove another request's context; combined with nonce+pid bearer capability, concurrent public requests are isolated.
- Application: add `TRUSTED_PUBLIC_CONTEXT_KEY` in `session.info` storing `clinic_id`, `nonce`, tracked `(pid, nonce)`; `set_trusted_public_context()` caches after `begin_public_context` succeeds; `end_trusted_public_context()` rolls back first, then calls the new function on an independent autocommit connection (mirroring `end_trusted_context` failure policy).
- Normal completion: cleanup in `finally` of `create_request_session` / anonymous dependency.
- Exceptions/cancellation: `finally` always runs; cleanup failure retained as retryable pending record with sanitized logging; bounded 15-minute TTL is the documented fallback, never a silent success.
- Connection reuse: `RLSSession.after_begin` re-establishes public context on a new backend by calling `begin_public_context(cached_clinic_id, new_nonce)` (which revalidates clinic active status), records new cleanup identity, and never copies old ledger state.
- Expiry: if a request exceeds 15 minutes, getters return NULL and tenant operations fail closed; no automatic extension.

**Acceptance evidence:** ledger count returns to zero after public requests; two concurrent public requests with different nonces survive each other's cleanup; cleanup does not affect user/clinic rows; pooled-backend re-establishment evidenced.

---

## 5. F-03 — CRITICAL — Rolling deployment safety (corrected)

**Enforceable prerequisites before DB-M1/M2:**
1. **APP-1** deployed to **every** application instance, including any secondary worker/API process:
   - public context establishment + cleanup (§4),
   - `TRUSTED_USER()` used by application-side assertions,
   - platform audit identity assertion (§8.5),
   - non-blocking CI grep gate enabled.
2. A deployment gate check verifies on every instance an endpoint/health field `o12_public_context=ready` and `o12_identity_assertions=ready`; migration tooling refuses to start if any instance reports not-ready.
3. Public booking HTTP evidence captured from every instance (at least one successful v1 and v2 booking per instance on disposable/staging).
4. Background workers verified to be fail-closed (§8.6) and not to depend on legacy GUC authorization.
5. Other DB callers (scripts, admin jobs, test harness) inventoried and either trusted-context-aware or explicitly excluded from tenant tables.
6. CI grep gate made blocking **before** DB cutover.

**Rollback order (explicit):**
- If failure occurs after DB cutover: **DB rollback first** (strict reverse §8.4), then application rollback. Rolling the app back first leaves public routes without trusted context against trusted policies and breaks public booking.
- If failure before DB cutover: application rollback only; DB unchanged.

**Compatibility proof:** during DB cutover, old application code still establishes trusted user/clinic context for authenticated paths (verified in current `deps.py`/`session.py`); only public paths are newly dependent, hence the all-instances gate. No informal "deploy first" statement is relied upon.

---

## 6. F-04 — HIGH — Public context authority (corrected)

- **Owner:** `clinicflow_definer` (already set by `f0a7c3b91e46`).
- **Security:** `SECURITY DEFINER`, `SET search_path = pg_catalog, public, app_private`.
- **Input validation:** `p_clinic_id IS NOT NULL`, `p_nonce IS NOT NULL`, nonce regex `^[A-Za-z0-9_-]{16,64}$`, clinic must exist and be `status='active'`; otherwise `22023`/`42501`.
- **Current grants:** app, runtime, auth and **PUBLIC** (`f0a7c3b91e46`). Correction: `REVOKE EXECUTE ... FROM PUBLIC` and grant only `clinicflow_rls_runtime` (the credential used by `SessionLocal` for anonymous routes). No grant to `clinicflow_public` or other roles.
- **Server-side clinic derivation:** API accepts only `slug`; `get_public_clinic` calls `app.public_clinic_profile(:slug)` (definer, returns only active clinics/public columns) and passes the returned `row["id"]` to `begin_public_context`. No client-supplied clinic UUID, header or GUC is used. Add negative tests for forged clinic UUID in request body/query and forged slug.
- **Tenant boundary:** public ledger row binds exactly one clinic and no user; trusted getters expose only that clinic id and no user identity.
- **Residual risk:** a compromised runtime credential can still call `begin_public_context` with any active clinic UUID; this is accepted as the same application trust boundary and mitigated by the restricted grant set and application-level slug resolution. Owner decision required if a stricter dedicated public credential is desired.

---

## 7. F-05 — HIGH — Atomic authorization cutover (corrected)

- DB-M1 and DB-M2 are reclassified as **one authorization transition** executed in a **single transaction**: redefine the two legacy getters and rewrite all 27 policies together. Do not describe M1 as benign.
- Preconditions: §5 gate passed; rehearsal completed; downgrade ready.
- Intermediate states:
  - During the transaction: no external visibility (DDL transaction).
  - After commit: all 27 policies and shims switched atomically; no mixed policy state.
  - Application rollback after commit (without DB rollback): public paths fail closed (F-03 gate prevents this in approved flow).
  - No state exists in which unauthorized requests may succeed through a partially rewritten policy set, because the transaction is atomic.
- Rehearsal sequence on disposable DB: capture baseline (S-01/S-03/S-06/S-07), upgrade, full suite, downgrade, full suite, upgrade, full suite, evidence hashes.
- DB-M3 (platform audit getter replacement) is included in the same transaction to avoid a brief audit-identity mismatch.
- DB-M4 (grants then PUBLIC revoke) is a **separate, later, separately authorized** transaction after cutover verification; it does not change authorization semantics because getters already delegate to trusted sources.

---

## 8. Remaining findings corrected individually

### 8.1 F-06 (Medium) — Membership admin semantics
Current `is_active_clinic_admin(uuid)` checks only membership/role/status; the design's b5 helper adds an active-clinic requirement. Correction options:
- **Option A (preferred, preserves semantics):** replace the getter inside a definer-owned helper with `TRUSTED_USER()` and keep the original membership-only predicate; requires owner decision D4 to change/re-own the helper.
- **Option B (accept restriction):** use `is_active_clinic_admin_for_clinic_context(trusted_staff_clinic_id())` and record that membership writes on suspended clinics are denied; requires owner decision and test.
**Un resolved:** D4. Required evidence: owner decision plus test on suspended clinic.

### 8.2 F-07 (Medium) — Idempotency scope
Exact target expression:
```
(
  (scope LIKE 'user:%' AND scope = 'user:' || TRUSTED_USER()::text AND TRUSTED_USER() IS NOT NULL)
  OR
  (scope LIKE 'clinic:%' AND scope = 'clinic:' || trusted_clinic_id()::text AND trusted_clinic_id() IS NOT NULL)
  OR scope = 'global'
)
```
`global` preserved; NULL concatenation already yielded no match, guards make it explicit. Tests: user scope, clinic scope, global replay, cross-tenant scoped replay denial.

### 8.3 F-08 (Low) — Notifications WITH CHECK
`NULL OR NULL` evaluates to NULL, which PostgreSQL treats as not-true; current WITH CHECK is not fail-open. Correction: document the added `IS NOT NULL` guards as hardening/clarity only. Test: insert with both identities absent must fail.

### 8.4 F-09 (Medium) — Downgrade safety
Strict reverse order: M5 (CI gate) → M4 (re-grant PUBLIC, drop explicit grants) → M3 → M2/M1 (atomic downgrade restoring original getter bodies and all 27 predicates) → APP rollback only after DB rollback. No traffic during partial downgrade. Record owner acceptance that rollback intentionally restores GUC-based authorization and is a controlled recovery path, not a security improvement. Test: downgrade-produced catalog hashes equal S-01/S-03/S-06/S-07 baselines.

### 8.5 F-10 (Medium) — Platform audit identity
Before `UPDATE clinics` / audit insert in `app.platform_set_clinic_status`, assert `app.trusted_user_id() IS NOT NULL` (platform context is always `kind='user'`). Prohibit `create_platform_request_session` for state-changing platform operations; routes must use `get_platform_db`. Test: platform status change audit actor equals authenticated platform user; compatibility-session path rejected.

### 8.6 F-11 (High) — Worker context
Current `worker.run_once()` opens `SessionLocal()` and `_require_valid_context` checks an empty `session.info["rls_context"]`, so tenant ticks fail closed. Correction: keep tenant worker **disabled by design** with recorded evidence (`WorkerContextEnavailable` on tick) and do not set GUCs to "fix" it. Any future enablement requires a separately approved trusted worker context (definer-issued, clinic-bound, expiring). Auth worker (`clinicflow_auth_worker`) remains on RLS-scoped central outbox rows with no legacy getter dependency. Tests: worker fail-closed without context; no legacy getter use in worker path.

### 8.7 F-12 (Medium) — Real PostgreSQL RLS tests
Every DB/RLS scenario in §10 is marked `REAL PG = YES`: disposable PostgreSQL 17/16 role-separated database, no mocked policy evaluation, no SQLite substitution. CI evidence must show role-separated DSNs and no skip/xfail for these tests.

### 8.8 F-13 (Medium) — Concurrent nonce isolation
Additional tests: (a) two public requests with different nonces on same backend; cleanup of one leaves the other; (b) cleanup of one user/clinic request leaves concurrent same-session-id request with different nonce; (c) context from another backend PID returns NULL; (d) backend_start binding prevents stale rows after postmaster restart. All real PG.

### 8.9 F-14 (Low) — Public write allowlist
See §9. Application-level allowlist with negative DB tests for non-allowlisted tables. A DB-enforced kind-specific public getter is optional hardening requiring a new function and owner decision.

---

## 9. Public booking allowlist and context requirements

**Context:** `kind='public'`, `user_id=NULL`, `clinic_id` from slug-resolved active clinic, 15-minute expiry, deterministic cleanup (§4).

**Allowlisted writes** (from service inspection): `patients`, `appointments`, `appointment_status_history`, `invoices`, `invoice_items`, `clinic_counters`, `notification_outbox`, `audit_logs`, `idempotency_keys`; `notifications` only when an existing patient carries a `user_id` (conditional; negative test required).

**Denied writes to test:** `clinic_settings`, `clinics`, `users`, `clinic_memberships`, `doctors`, `services`, `payments`, `refunds`, `queue_entries`, `schedule_exceptions`, `availability_impacts`, `auth_sessions`, `auth_tokens`.

This is enforced by application service scope plus tests; DB policies currently permit any clinic-scoped `ALL` write under public context. Owner decision needed if DB-level restriction is required.

---

## 10. Corrected per-policy mapping (all 27)

| # | Table / policy | Corrected authorization expression (summary) | Semantics preserved |
|---:|---|---|---|
| 1 | appointment_status_history / history_isolation | `clinic_id = trusted_clinic_id()` + NOT NULL | ALL |
| 2 | appointments / appointment_isolation | same | ALL |
| 3 | audit_logs / audit_isolation | same | ALL |
| 4 | availability_impacts / impact_isolation | same | ALL |
| 5 | clinic_branches / branch_isolation | same | ALL |
| 6 | clinic_counters / counter_isolation | same | ALL |
| 7 | clinic_settings / settings_isolation | same | ALL |
| 8 | doctor_schedules / schedule_isolation | same | ALL |
| 9 | doctor_services / doctor_service_isolation | same | ALL |
| 10 | doctors / doctor_isolation | same | ALL |
| 11 | invoice_items / invoice_item_isolation | same | ALL |
| 12 | invoices / invoice_isolation | same | ALL |
| 13 | notification_outbox / outbox_isolation | same | ALL |
| 14 | patients / patient_isolation | same (O10 residual unchanged) | ALL |
| 15 | payments / payment_isolation | same | ALL |
| 16 | queue_entries / queue_isolation | same | ALL |
| 17 | refunds / refund_isolation | same | ALL |
| 18 | schedule_exceptions / exception_isolation | same | ALL |
| 19 | services / service_isolation | same | ALL |
| 20 | clinic_memberships / membership_delete | `clinic = trusted_staff_clinic_id()` + admin helper (F-06 decision) | DELETE |
| 21 | clinic_memberships / membership_insert | self: `user_id = TRUSTED_USER()` + patient/active; staff: clinic + admin helper | INSERT |
| 22 | clinic_memberships / membership_select | `user_id = TRUSTED_USER()` OR `clinic_id = trusted_staff_clinic_id()` | SELECT |
| 23 | clinic_memberships / membership_update | same as #20 | UPDATE |
| 24 | clinics / clinic_isolation | `id IN (SELECT clinic_id FROM clinic_memberships WHERE user_id = TRUSTED_USER() AND status='active')` | SELECT |
| 25 | idempotency_keys / idempotency_scope | §8.2 expression | ALL |
| 26 | notification_reads / notification_read_isolation | clinic branch `trusted_clinic_id()`; user branch `TRUSTED_USER()`; both guarded | ALL |
| 27 | notifications / notification_isolation | user branch `TRUSTED_USER()`; clinic branch `trusted_clinic_id()`; guarded in USING **and** WITH CHECK | ALL |

Already trusted reference policies unchanged: `session_isolation`, `token_isolation`, `users_read_self`, `users_update_self`.

---

## 11. Function privilege and trust-boundary matrix

| Function | Owner | SecDef | Search path | Grants (target) | Identity source | Boundary |
|---|---|---|---|---|---|---|
| legacy getters | test_admin (unchanged) | false | pinned | explicit to runtime/app/auth/platform; PUBLIC revoked | delegate to trusted | compatibility shim |
| `TRUSTED_USER()` components | definer | true | pinned | app/runtime/auth/platform | ledger user/clinic kind | user identity |
| `trusted_clinic_id()` | definer | true | pinned | app/runtime/auth/platform | ledger clinic | clinic identity |
| `trusted_staff_clinic_id()` | definer | true | pinned | app/runtime | ledger clinic + user | staff clinic |
| `begin_request_context` | definer | true | pg_catalog, public, app_private | app/runtime/auth/platform | session proof | session |
| `begin_clinic_context` | definer | true | pinned | app/runtime | ledger + membership + clinic | clinic |
| `begin_public_context` | definer | true | pinned | **runtime only** after F-04 | active clinic check | public clinic |
| `end_request_contexts` | definer | true | pinned | runtime/platform | session+nonce+pid | proof contexts |
| `end_public_contexts` (new) | definer | true | pinned | runtime only | nonce+pid+kind='public' | public contexts |
| `is_active_clinic_admin*` | D4 pending | true | pinned | app | principal identity | membership |
| `platform_set_clinic_status` | definer | true | pinned | platform | `is_platform_admin()` → trusted user | any clinic via BYPASSRLS |
| guard trigger | test_admin | false | pinned | no PUBLIC | current_user/GUC flag | users trigger |

---

## 12. Deployment and rollback sequence (consolidated)

1. Gate §5 satisfied; evidence captured.
2. Deploy APP-1 to all instances (public context, cleanup, identity assertions, platform assertion, non-blocking grep gate).
3. Verify health gate on every instance; capture public booking evidence per instance.
4. Make grep gate blocking.
5. Execute DB atomic cutover (§7) in one transaction; run full suite; capture evidence.
6. Execute grant/revoke transaction (M4) separately; re-capture ACL evidence.
7. Capture G2 evidence under separate authorization; no G2 claim from this design.
8. On failure: DB rollback first in strict reverse order (§8.4), then app rollback; no traffic during partial downgrade.

---

## 13. PostgreSQL RLS acceptance-test matrix (18 + additions)

| # | Scenario | Actor/tenant | Attack/operation | Expected HTTP/DB result | Audit evidence | Real PG |
|---:|---|---|---|---|---|---|
| 1 | Forged clinic GUC | staff A, clinic B | set GUC to B | 0 rows / 42501 | denial log | Yes |
| 2 | Forged user GUC | user A as B | set GUC to B | self-policies 0 rows | denial log | Yes |
| 3 | Missing context | anonymous | protected route | 401/403 AUTH_CONTEXT_REQUIRED | auth log | Yes |
| 4 | Empty GUC | staff | set '' | getter NULL; deny | fail-closed log | Yes |
| 5 | Malformed GUC | staff | set 'not-a-uuid' | cast error; deny | error log | Yes |
| 6 | No begin_* | staff | tenant query | deny | policy log | Yes |
| 7 | Expired ledger | staff | wait >15m | NULL; deny | expiry log | Yes |
| 8 | Other backend | staff A on backend B | read ledger A | NULL; no leak | backend log | Yes |
| 9 | Pool reuse | two requests | reuse connection | no bleed; revalidate | lifecycle trace | Yes |
| 10 | Exception cleanup | staff | raise error | ledger removed/TTL logged | cleanup log | Yes |
| 11 | Cross-tenant CRUD | staff A vs B | SELECT/INSERT/UPDATE/DELETE | 0 rows / constraint denial | negative matrix | Yes |
| 12 | Definer EXECUTE | non-granted role | call getter | 42501 | ACL evidence | Yes |
| 13 | Platform admin | non-admin/admin | status change | 403 or audited success | audit actor | Yes |
| 14 | Worker | no context | tenant tick | WorkerContextUnavailable | worker log | Yes |
| 15 | Least privilege | PUBLIC | call getter | 42501 | ACL evidence | Yes |
| 16 | Rollback | rehearsal | upgrade/downgrade | hashes equal baseline | evidence hashes | Yes |
| 17 | Public booking | anon | valid slug + forged clinic id | booking only resolved clinic | appointment audit | Yes |
| 18 | Patient self-reg | patient | forged role/user | no staff membership | membership audit | Yes |
| 19 | F-01 continuity | staff after clinic bind | clinic listing + notif reads | same identity, correct rows | policy evidence | Yes |
| 20 | F-02 cleanup | two public reqs | different nonces | isolated cleanup | ledger count | Yes |
| 21 | F-02 expiry | public | >15m request | fail closed | expiry log | Yes |
| 22 | F-04 forged id | anon/DB caller | arbitrary clinic UUID | denied/404 | forged-tenant log | Yes |
| 23 | F-06 suspended admin | clinic admin | membership write on suspended clinic | documented decision result | audit | Yes |
| 24 | F-07 idempotency | two tenants | global/user/clinic replay | scoped isolation | idempotency log | Yes |
| 25 | F-13 nonce isolation | concurrent same session | nonce-bound cleanup | no cross-delete | cleanup log | Yes |
| 26 | F-14 write matrix | public | write denied table | 42501/deny | denial log | Yes |

---

## 14. Remaining assumptions, risks and owner decisions

**Assumptions requiring evidence before implementation:**
- All application instances can be gated for `o12_*_ready` (F-03) — verify in staging.
- Single-row-per-backend ledger invariant relies on begin-function delete-before-insert discipline, not a DB unique constraint on `(pid,start)` — evidence from source; add runtime test.
- Public booking allowlist is application-enforced only — owner decision if DB enforcement required.
- Tenant worker remains disabled — owner decision.

**Owner decisions required:**
- D3 O12 final approval after re-review.
- D4 `is_active_clinic_admin` disposition (F-06).
- F-02 new `end_public_contexts` function authorization.
- F-04 grant restriction and optional dedicated public credential.
- F-06 suspended-clinic membership behavior.
- F-09 rollback acceptance.
- F-11 worker boundary.
- F-14 DB-level public write restriction.
- ANCHOR-1–7 and G2 evidence scope unchanged.

**Unresolved design question:** the independent review's finding-count table omits F-11 from High; this correction treats it as High and records the discrepancy for reviewer reconciliation.

---

## 15. Mandatory acceptance criteria status

| Criterion | Status |
|---|---|
| User identity trustworthy after clinic binding | Proved from ledger semantics (§1.2), pending test |
| Clinic identity cannot be forged via GUC | Designed (§6, §10), pending test |
| Public contexts deterministic/concurrency-safe cleanup | Designed (§4), pending new function authorization |
| Expired/missing/malformed/cross-backend contexts fail safely | Designed (§1, §13), pending test |
| Pooled connections cannot inherit identity | Designed via after_begin revalidation (§1), pending test |
| Public booking functional during transition | Gated (§5), pending staging evidence |
| No intermediate authorization bypass | Atomic cutover (§7), pending rehearsal |
| Workers cannot operate without designed context | Boundary set (§8.6), pending owner decision |
| All 27 policies preserve semantics | Mapped (§10), F-06/D4 unresolved for admin helper |
| Real PostgreSQL RLS tests | Mandated (§8.7, §13) |
| Rollback cannot silently restore GUC trust | Strict reverse order + owner acceptance (§8.4) |

---

## 16. Statement of no implementation

No implementation, migration, DDL/DML, role/grant/privilege change, policy/function/application/test change, production access, commit, push or deployment occurred. The original Stage-1 design and independent review were not modified. O12 is **not resolved**, G2 is **not closed**, and implementation is **not approved**. This corrected design is ready for another independent review.
