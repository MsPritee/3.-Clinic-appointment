# CF-SEC-1-C — O12 Stage-1 Remediation Design (Implementation Plan)

**Date:** 2026-11-25
**Status:** DESIGN AND PLANNING ONLY — NOT IMPLEMENTED. Do not mark O12 resolved or G2 closed.
**Objective:** Eliminate caller-controlled GUC trust from tenant-isolation model by making every authorization predicate derive identity from the trusted request-context ledger.
**Inputs:** `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` (S-00…S-16), `docs/security/CF_SEC_1_C_O12_AND_METADATA_RESOLUTION.md`, migration chain through `b5c100000001`, current application source and test inventory.
**Boundary:** No DDL/DML, migration, ownership/grant change, PUBLIC revoke, code/test modification, production access, commit, push or deployment. Separate owner authorization is required before implementation.

---

## 1. Executive summary

**Facts from Stage-0:** both legacy getters are SECURITY INVOKER functions whose only EXECUTE grant is via PUBLIC; they return exactly a caller-supplied UUID when the GUC is set. 27 of 33 policies still use them; 4 policies already use trusted getters. One definer-owned function (`app.platform_set_clinic_status`) writes the legacy getter result into audit rows. Trusted getters are definer-owned, PUBLIC-restricted, backend-bound (`backend_pid` + `backend_start`), expiring (15 min), and read `app_private.request_context`.

**Design decision:** Stage-1 makes the ledger the **only authorization source**. Legacy getter names are retained as compatibility shims that delegate to trusted getters (so any missed caller fails closed). All 27 policies are rewritten with getter semantics chosen per policy (not a blanket substitution). PUBLIC EXECUTE is revoked only after explicit role grants and after all callers are cut over. GUC writes are retained temporarily as non-authoritative compatibility data and targeted for removal in a later, separately approved stage.

**Risk posture:** high during cutover — a missing trusted context becomes fail-closed (deny) rather than fail-open. Deployment is application-first, migration-second, with rehearsed downgrade.

---

## 2. Source evidence and investigated objects

### 2.1 Evidence
- Stage-0: `var/evidence/o12-stage0-2026-11-25/` S-00…S-16 with SHA-256 hashes.
- Prior evidence: `var/evidence/g2-baseline-2026-11-25/` E-00…E-12.
- Migration sources inspected: `a6fc060e752a`, `ec102d445fbc`, `b4e7c2a91d38`, `c2e8b47f1a63`, `d9c2e4b17f60`, `f7a1c9d2e480`, `a20000000001`, `a21a00000001`, `a21b00000001`, `a22g10000001`, `a23b00000001`, `a23c00000001`, `a23p00000001`, `b5c100000001`, `f0a7c3b91e45`, `f0a7c3b91e46`, `f0a7c3b91e49`, `f0a7c3b91e4c`.
- Application call paths inspected: `app/api/deps.py`, `app/db/session.py`, `app/services/auth.py`, `app/services/tenancy.py`, `app/services/public_bookings.py`, `app/api/v1/public.py`, `app/api/v2/public.py`, `app/worker.py`.
- Tests inspected/inventoried: 58 backend test modules (full list in `docs/PROGRESS.md` baseline); key modules below in §8.

### 2.2 Trusted-context lifecycle facts (application, current working tree)
- `get_request_db` (`deps.py:82-166`) validates v2 proof (`sid`, `ctx`, `cf_ctx` cookie), calls `app.begin_request_context`, caches proof in memory via `set_trusted_user_context`, dual-writes user GUC, and calls `end_trusted_context` in `finally` after rollback.
- `get_platform_db` (`deps.py:169-258`) does the same on the dedicated platform credential.
- `RLSSession.after_begin` (`session.py:275-310`) re-validates/re-establishes context on each new backend, skips nested transactions, and tracks `(backend_pid, nonce)` for scoped cleanup.
- `end_trusted_context` (`session.py:157-230`) uses nonce-bound `app.end_request_contexts`, autocommit cleanup connection, key-cap/TTL fallback, and never logs identifiers.
- `establish_response_context` (`services/auth.py:130-150`) establishes context at login/refresh before any protected user read.
- `resolve_clinic` (`services/tenancy.py:128-210`) calls `app.begin_clinic_context` only after membership/status/profile checks, then `set_trusted_clinic_context`.
- **Gap:** `get_anonymous_request_db` / public routes (`api/v1/public.py`, `api/v2/public.py`, `services/tenancy.py:get_public_clinic`) set only the clinic GUC; they do **not** call `app.begin_public_context`. Public booking therefore has no trusted clinic identity today.
- **Gap:** `create_platform_request_session` sets user GUC only; `get_platform_db` is the proof-bound path used by routes.
- **Worker:** `run_once` calls `SessionLocal()` directly and fails closed via `_require_valid_context` on `session.info["rls_context"]` (no tenant context is established by the worker itself). `run_auth_once` uses `clinicflow_auth_worker` with RLS policies keyed on `clinic_id IS NULL` and `kind IN ('password_reset','email_verification')`; it does not use legacy getters. Worker is out of the getter cutover scope but must be regression-tested.

---

## 3. Exact affected object inventory

### 3.1 Policies dependent on legacy getters (27 of 33 — evidence S-03, S-06)

| # | Table / policy | Command | Predicate semantics (current) | Correct trusted replacement | Source migration |
|---:|---|---|---|---|---|
| 1 | `appointment_status_history` / `history_isolation` | ALL | `clinic_id = current_clinic_id()` + NOT NULL | `trusted_clinic_id()` + NOT NULL | `ec102d445fbc` |
| 2 | `appointments` / `appointment_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 3 | `audit_logs` / `audit_isolation` | ALL | same | `trusted_clinic_id()` | `c2e8b47f1a63` |
| 4 | `availability_impacts` / `impact_isolation` | ALL | same | `trusted_clinic_id()` | `f0a7c3b91e4c` |
| 5 | `clinic_branches` / `branch_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 6 | `clinic_counters` / `counter_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 7 | `clinic_settings` / `settings_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 8 | `doctor_schedules` / `schedule_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 9 | `doctor_services` / `doctor_service_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 10 | `doctors` / `doctor_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 11 | `invoice_items` / `invoice_item_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 12 | `invoices` / `invoice_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 13 | `notification_outbox` / `outbox_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 14 | `patients` / `patient_isolation` | ALL | same | `trusted_clinic_id()` (O10 residual unchanged) | `ec102d445fbc` |
| 15 | `payments` / `payment_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 16 | `queue_entries` / `queue_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 17 | `refunds` / `refund_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 18 | `schedule_exceptions` / `exception_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 19 | `services` / `service_isolation` | ALL | same | `trusted_clinic_id()` | `ec102d445fbc` |
| 20 | `clinic_memberships` / `membership_delete` | DELETE | clinic + `is_active_clinic_admin(current_clinic_id())` | `trusted_staff_clinic_id()` + `is_active_clinic_admin_for_clinic_context(trusted_staff_clinic_id())` | `b4e7c2a91d38` |
| 21 | `clinic_memberships` / `membership_insert` | INSERT | self patient (`user_id = current_user_id()`, role patient, active) OR clinic + admin | `trusted_user_id()` self branch; `trusted_staff_clinic_id()` + b5 admin helper for staff branch | `b4e7c2a91d38` |
| 22 | `clinic_memberships` / `membership_select` | SELECT | `user_id = current_user_id()` OR `clinic_id = current_clinic_id()` | `trusted_user_id()` OR `trusted_staff_clinic_id()` (public-context users intentionally see no memberships) | `b4e7c2a91d38` |
| 23 | `clinic_memberships` / `membership_update` | UPDATE | clinic + admin | same as #20 | `b4e7c2a91d38` |
| 24 | `clinics` / `clinic_isolation` | SELECT | `id IN (SELECT clinic_id FROM clinic_memberships WHERE user_id = current_user_id() AND status active)` | `trusted_user_id()` in subquery; no clinic GUC dependency | `ec102d445fbc` |
| 25 | `idempotency_keys` / `idempotency_scope` | ALL | `scope = 'user:'||current_user_id()` OR `'clinic:'||current_clinic_id()` OR `global` | `trusted_user_id()` / `trusted_staff_clinic_id()`; add explicit NOT NULL guards; preserve `global` | `a39c3680c0c7` / `ec102d445fbc` |
| 26 | `notification_reads` / `notification_read_isolation` | ALL | clinic OR user | `trusted_clinic_id()` OR `trusted_user_id()` + guards | `f0a7c3b91e4c` |
| 27 | `notifications` / `notification_isolation` | ALL | USING: user OR clinic+NOT NULL; WITH CHECK: user OR clinic **without** NOT NULL | `trusted_user_id()` OR `trusted_clinic_id()`; **add** NOT NULL guards in both USING and WITH CHECK | `ec102d445fbc` |

**Already cut over (do not change, use as reference):** `auth_sessions/session_isolation`, `auth_tokens/token_isolation`, `users/users_read_self`, `users/users_update_self` — all use `trusted_user_id()` (`a22g10000001`, evidence S-07).

### 3.2 Functions

| Object | Current state | Stage-1 action |
|---|---|---|
| `app.current_clinic_id()` | invoker, owner test_admin, PUBLIC EXECUTE, reads GUC | Redefine to `SELECT app.trusted_clinic_id()`; keep name/signature |
| `app.current_user_id()` | invoker, owner test_admin, PUBLIC EXECUTE, reads GUC | Redefine to `SELECT app.trusted_user_id()` |
| `app.platform_set_clinic_status(uuid,text,text)` | definer, owner definer, PUBLIC revoked; audit actor uses `current_user_id()` | Replace audit actor with `app.trusted_user_id()`; keep `app.is_platform_admin()` (already trusted via `a21b`) |
| `app.is_active_clinic_admin(uuid)` | definer, owner test_admin, PUBLIC revoked; body uses `trusted_user_id()` | Prefer migrating callers to `is_active_clinic_admin_for_clinic_context(uuid)`; retire later (owner D4 pending) |
| `app.is_active_clinic_admin_for_clinic_context(uuid)` | definer, owner definer, PUBLIC revoked, clinic-bound | Use for membership admin predicates |
| `app.guard_user_security_columns()` | invoker, owner test_admin, PUBLIC revoked; trigger on users | No change (ownership does not affect invoker enforcement) |
| `app.trusted_user_id()`, `trusted_clinic_id()`, `trusted_staff_clinic_id()`, `trusted_clinic_user_id()`, `trusted_context_kind()` | definer, owner definer, PUBLIC revoked, explicit grants | No change; become sole authorization source |
| `app.begin_request_context(uuid,text,text)`, `begin_clinic_context(uuid,text)`, `begin_public_context(uuid,text)`, `end_request_contexts(uuid,text[],integer[])` | definer, owner definer, PUBLIC revoked, scoped grants | No DB change; application must call them on every path (public gap) |

### 3.3 Application call paths to change (design level)

| Path | Current | Required Stage-1 change |
|---|---|---|
| `deps.get_request_db` | proof-bound context + dual GUC write + cleanup | Keep; stop treating GUC as authoritative; add assertion that `trusted_user_id()` matches token identity before first query |
| `deps.get_platform_db` | proof-bound context + dual GUC | Keep; assert trusted identity for platform audit writes |
| `services.auth.establish_response_context` | proof-bound context at login/refresh | Keep; ensure cleanup via request session |
| `services.tenancy.resolve_clinic` | `begin_clinic_context` + dual GUC + cleanup on failure | Keep; use `trusted_staff_clinic_id()` semantics for clinic-bound checks |
| **Public paths** (`get_anonymous_request_db`, `get_public_clinic`, v1/v2 book) | only clinic GUC | Add `begin_public_context(clinic_id, nonce)` + in-memory proof caching + `end_request_contexts` cleanup on every exit; never set user GUC |
| `create_platform_request_session` | user GUC only | Mark as non-authoritative compatibility; routes must use `get_platform_db` |
| `db.session` `set_user_context`/`set_clinic_context` | GUC dual-write | Retain but document as non-authoritative; remove in later stage; add comment + CI grep guard |
| Worker `run_once` | direct `SessionLocal()`, fail-closed on GUC context | Regression only; worker is not a legacy-getter caller |

---

## 4. Before / after security architecture

**Before (current):**
```
Client token -> app sets app.current_user_id / app.current_clinic_id GUCs (transaction-local)
             -> policies/functions read legacy getters -> GUC is caller-settable by any runtime-SQL holder
Trusted ledger exists but only 4 policies use it; public paths have no trusted context
```

**After (Stage-1 target):**
```
Client token/proof -> definer functions validate session + proof -> app_private.request_context
                   -> trusted_* getters (backend-bound, expiring, definer-owned) -> ALL 33 policies
Legacy getters      -> delegate to trusted_* (compatibility shims; fail closed)
GUCs                -> written only as non-authoritative compatibility data; no policy reads them
PUBLIC EXECUTE      -> revoked; explicit grants only to proven roles
CI grep gate        -> prevents new current_setting('app.current_*') in authorization paths
```

---

## 5. Migration sequence and dependencies (design level; NOT executed)

**Preconditions (all must be recorded):**
- CP-0: owner approves Stage-1 scope and separate implementation authorization.
- CP-1: owner resolves O12 (D3) and D4 (`is_active_clinic_admin` disposition).
- CP-2: evidence baseline S-00…S-16 preserved with hashes; DB at `b5c100000001`.
- CP-3: application changes deployed and verified first (trusted context on public paths, identity assertions, cleanup).
- CP-4: downgrade rehearsal completed on disposable DB.

**Deployment order (application first, DB second):**

1. **APP-1 (deploy):** public-context lifecycle; remove reliance on GUC for authorization; add identity assertion; add CI grep gate (non-blocking initially).
2. **DB-M1:** redefine legacy getters to delegate to trusted getters (no ACL change). Representative SQL:
   ```sql
   CREATE OR REPLACE FUNCTION app.current_clinic_id() RETURNS uuid
   LANGUAGE sql STABLE SECURITY INVOKER SET search_path = pg_catalog, public AS $$
       SELECT app.trusted_clinic_id();
   $$;
   -- current_user_id() -> app.trusted_user_id()
   ```
   Risk: any path without trusted context now sees NULL (fail closed) — mitigated by APP-1.
3. **DB-M2:** rewrite the 27 policies. Templates (apply per inventory §3.1):
   ```sql
   -- pure clinic predicate
   DROP POLICY appointment_isolation ON public.appointments;
   CREATE POLICY appointment_isolation ON public.appointments FOR ALL TO clinicflow_app
     USING (clinic_id = app.trusted_clinic_id() AND app.trusted_clinic_id() IS NOT NULL)
     WITH CHECK (clinic_id = app.trusted_clinic_id() AND app.trusted_clinic_id() IS NOT NULL);

   -- membership admin predicate
   ... USING (clinic_id = app.trusted_staff_clinic_id()
              AND app.is_active_clinic_admin_for_clinic_context(app.trusted_staff_clinic_id()))
   ```
   Preserve role (`clinicflow_app`), command (ALL/SELECT/INSERT/UPDATE/DELETE), and add fail-closed NULL guards; fix `notification_isolation` WITH CHECK gap.
4. **DB-M3:** `app.platform_set_clinic_status` audit actor `app.trusted_user_id()`; preserve `app.is_platform_admin()` and BYPASSRLS behavior.
5. **DB-M4:** explicit grants first:
   ```sql
   GRANT EXECUTE ON FUNCTION app.current_clinic_id() TO clinicflow_app, clinicflow_rls_runtime,
       clinicflow_auth, clinicflow_platform, clinicflow_auth_worker;
   -- same for current_user_id(); role set must be confirmed by Stage-0/Stage-1 evidence
   REVOKE EXECUTE ON FUNCTION app.current_clinic_id() FROM PUBLIC;
   REVOKE EXECUTE ON FUNCTION app.current_user_id() FROM PUBLIC;
   ```
   **Never revoke before grants.** Keep owner EXECUTE.
6. **DB-M5 / CI:** make grep gate blocking; add regression tests; capture ACL/policy evidence with hashes; update status docs.
7. **Later stage (not Stage-1):** remove GUC writes and retire legacy getters / `is_active_clinic_admin`.

**Dependencies:** APP-1 before DB-M1; DB-M1 before DB-M4; CP-4 before any production consideration; O12/D4 decisions before DB-M1/M3.

---

## 6. Role-by-role privilege matrix (target state)

| Role / principal | Legacy getters (target) | Trusted getters | begin_* helpers | Tenant policies | Worker outbox | Notes |
|---|---|---|---|---|---|---|
| `clinicflow_app` (grant container) | explicit EXECUTE | EXECUTE | request/clinic/public EXECUTE | policy target | outbox_isolation only | no direct login |
| `clinicflow_rls_runtime` (login) | explicit EXECUTE | EXECUTE | request/clinic/public EXECUTE | inherits app policies | no worker grants | NOSUPERUSER/NOBYPASSRLS |
| `clinicflow_auth` | explicit EXECUTE (if needed by auth flows) | EXECUTE | request/public EXECUTE | auth-scoped policies | enqueue function | no table grants |
| `clinicflow_platform` | explicit EXECUTE | EXECUTE | request EXECUTE | no tenant table grants | none | platform helpers only |
| `clinicflow_auth_worker` | explicit EXECUTE **only if proven needed**; default deny | none (Stage-0 shows none) | none | none | SELECT + narrow UPDATE via RLS | central outbox rows only |
| `clinicflow_public` | no need; default deny | none | `begin_public_context` EXECUTE | via app/runtime policies | none | anonymous booking |
| `clinicflow_definer` | owner/EXECUTE | owner/EXECUTE | owner/EXECUTE | BYPASSRLS inside definer functions only | — | PUBLIC revoked on all |
| PUBLIC / anon role | **REVOKE** | already revoked | already revoked | no policy grants to PUBLIC | none | fail closed |

---

## 7. Security regression and tenant-isolation tests (expected results)

| # | Scenario | Test module (existing/new) | Expected result |
|---:|---|---|---|
| 1 | Forged clinic UUID in caller GUC | new `test_o12_stage1_forgery` + `test_ir12_n7_account_takeover.py` | Trusted getter unchanged; foreign tenant rows = 0; no writes |
| 2 | Forged user UUID in caller GUC | same | `trusted_user_id()` unchanged; self-policies return 0; 403/404 where applicable |
| 3 | Missing GUC | `test_a22_group2_no_context_rls.py` | Secrets: no rows; trusted getters NULL; `AUTH_CONTEXT_REQUIRED` on protected routes |
| 4 | Empty GUC | Stage-0 S-09/S-10 replicated as test | Getter NULL; fail closed |
| 5 | Malformed GUC | Stage-0 S-11/S-12 replicated | UUID cast error / 400-ish fail closed; no row exposure |
| 6 | Missing trusted context | new test with no `begin_*` call | 27 policies evaluate deny; definer functions reject |
| 7 | Expired trusted context | `test_a23_full_lifecycle.py`, `test_n7i_a_request_context.py` | Getter NULL after expiry; queries deny |
| 8 | Context from another backend | new test with two engine connections/backend PIDs | Getter NULL for other backend; no cross-context leakage |
| 9 | Reused pooled connection | `test_request_context.py`, `test_a23p_context_lifecycle.py` | No context bleed; new backend revalidates; cleanup before return |
| 10 | Exception + rollback cleanup | `test_a23b_nonce_cleanup.py`, `test_a23_full_lifecycle.py` | Ledger rows removed or TTL-bounded; no nonce/identifier in logs |
| 11 | Cross-tenant SELECT/INSERT/UPDATE/DELETE | `test_rls_enforcement.py`, `test_req10_multiclinic_isolation.py`, `test_public_booking_workflow.py` | 0 rows / 42501 / constraint denial for foreign clinic |
| 12 | SECURITY DEFINER execution | `test_stage4_functions.py`, `test_af15_worker_context.py` | Only granted roles execute; audit actor = trusted identity |
| 13 | Platform administration + audit identity | `test_a21b_platform_admin_security.py`, `test_stage4_http.py` | Non-admin 403; audit `actor_user_id` = trusted platform user |
| 14 | Worker / background jobs | `test_af15_worker_context.py`, `test_af14_central_outbox.py` | Worker fails closed without context; auth worker sees only central rows |
| 15 | Least-privilege grants | `test_a2_trusted_context_primitives.py`, `test_a1_public_privileges.py` | PUBLIC cannot execute; explicit matrix from §6 holds |
| 16 | Compatibility + rollback | new `test_o12_stage1_rollback` | Downgrade restores exact Stage-0 predicates, bodies and ACLs; all suites green |
| 17 | Public booking with trusted clinic context | `test_phase1_public_booking_v2.py`, `test_public_booking_workflow.py` | Booking succeeds; minimal projection; correct clinic dashboard visibility |
| 18 | Membership self-registration | `test_authorization_escalation.py`, `test_f25_registration_http.py` | Patient self-membership only via trusted_user_id; cannot create staff roles |

---

## 8. Rollback and recovery

- Each DB migration must have a verified downgrade restoring **exact** Stage-0 predicate text, function bodies, owners and ACLs (S-01/S-03/S-06/S-07 are the baseline).
- Rehearse `upgrade → full suite → downgrade → full suite → upgrade` on disposable DB before production.
- Application rollback: keep compatibility GUC writes during Stage-1 so an application-only rollback restores legacy behavior while DB is still cut over; if DB rollback is needed, roll DB back first, then app.
- Never "roll back" by weakening tests, skipping checks, or granting PUBLIC EXECUTE.
- Recovery evidence: re-capture catalog + ACL + policy predicates with SHA-256/timestamps; compare to Stage-0.

---

## 9. Deployment ordering and operational risks

1. Deploy APP-1 (public context + assertions + non-blocking grep gate). Verify public booking and login/refresh HTTP traces.
2. Make grep gate blocking; fix any new legacy dependency before DB work.
3. Apply DB-M1…M5 in one controlled window; monitor 42501/AUTH_CONTEXT_REQUIRED rates.
4. Capture evidence; run full suite; then consider promotion.
5. Stage-2 (separate authorization): remove GUC writes, retire legacy getters and `is_active_clinic_admin`.

**Operational risks:** fail-closed outages if any path lacks trusted context; public-context writes permitted by clinic-scoped policies (booking-only compensating control — unresolved risk); platform audit identity mismatch if platform context absent; worker misconfiguration; connection-pool backend changes; ledger cleanup overflow/TTL reliance.

---

## 10. Evidence required for G2 criteria

| Criterion | Evidence Stage-1 must produce |
|---|---|
| G2-05 | Proof validation transcripts (valid/wrong/blank/legacy), grep gate result |
| G2-06 | Grep gate + AC-02/N3/N4 source and DB transcripts showing zero authorization-path GUC reads |
| G2-07/08 | Forged clinic/user GUC DB transcripts |
| G2-09 | N7a–N7o execution with runtime privilege matrix |
| G2-10 | Table-by-table cross-tenant SELECT/INSERT/UPDATE/DELETE matrix |
| G2-11 | PT-HTTP/PT-DB plus O10 owner decision (still pending) |
| G2-12 | Revocation/reuse transcripts |
| G2-13 | Pool reuse transcript |
| G2-14 | Concurrent refresh transcript |
| G2-15 | Error mapping + log capture (hide_parameters=True, no token/proof/nonce) |
| G2-16 | ACL re-capture + negative runtime probes |
| G2-17/18 | Full HTTP suite + role-separated CI evidence |
| G2-19 | Evidence index, hashes, cutover record, owner approvals, anchor (ANCHOR-1–7 still open) |

Capturing these does not itself close G2; dispositions require owner acceptance.

---

## 11. Owner approval checkpoints

- **CP-0** — Approve Stage-1 implementation as a separate authorization (this document is not it).
- **CP-1** — Resolve O12 (D3) and `is_active_clinic_admin` disposition (D4).
- **CP-2** — Confirm role grant set for post-revoke EXECUTE (§6).
- **CP-3** — Accept public-context write compensating control or require a kind-specific booking getter.
- **CP-4** — Accept rollback rehearsal and deployment window.
- **CP-5** — Confirm G2 evidence scope and ANCHOR-1–7 path before any G2 disposition.

---

## 12. Explicit status statement

No implementation was performed. No migration, DDL/DML, ownership, grant, privilege, policy, function, application/test change; no PUBLIC revoke; no production access; no commit, push or deployment. O12 is **not resolved**. G2 is **not closed**. ANCHOR-2 approval and ANCHOR-1 Option D selection remain unchanged. Wait for separate owner authorization before implementation.
