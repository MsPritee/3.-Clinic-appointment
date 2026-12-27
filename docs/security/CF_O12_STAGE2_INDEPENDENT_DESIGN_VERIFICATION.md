# CF-O12 Stage 2 — Independent Design Verification

| Field | Value |
|---|---|
| Document ID | CF-O12-STAGE2-VERIFICATION-01 |
| Date | 2026-12-14 |
| Status | READ-ONLY INDEPENDENT REVIEW — NOT AN IMPLEMENTATION AUTHORIZATION |
| Reviewed artifact | `docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md` (70086 bytes, inspected 2026-12-14) |
| Stage 1 investigation | `docs/security/CF_O12_LEGACY_CONTEXT_SECURITY_INVESTIGATION.md` |
| Stage 0 evidence | `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` |
| Stage 1 decision register | `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` (head excerpt inspected; full file not fully loaded due to size) |
| Master plan | `docs/security/CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md` (O12 sections inspected) |
| G2 baseline | `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md` (headings/facts inspected) |
| Mode | Documentation/source inspection only. No DB connection, no SQL execution, no container/service, no migration/test/POC, no code/config change. |

> **Gate statement.** This review does not authorize implementation. It does not close O12, G1, or G2. It does not prove production security, deployed-state equivalence, D7, I1-B, or I1-C. A successful document review is not a security proof.

---

## A. Executive verdict

**Verdict: VERIFIED WITH CONDITIONS**

### Rationale

The Stage 2 document is materially better than a naive cutover sketch: it preserves the no-implementation/no-closure boundary, correctly identifies key head-state corrections (trusted `is_active_clinic_admin()`/`is_platform_admin()` upgrade bodies, clinic-only `audit_isolation`, dropped `platform_admin_read_self`, kind transition at clinic binding), and the proposed hybrid phase sequence is directionally safer than a standalone PUBLIC revoke. The 33-policy count is independently reconcilable from migration source.

However, the design is **not implementation-ready** and has material conditions:

1. **No kind-aware `TRUSTED_USER()` helper exists in source.** The design depends on it for R-01 continuity but does not define exact signature, accepted kinds, NULL/ambiguity behavior, or public-kind handling.
2. **Clinic-binding kind transition is a real fail-closed workflow hazard.** After `begin_clinic_context` deletes the `kind='user'` row and inserts `kind='clinic'` (`a20000000001:228-249`), `trusted_user_id()` returns NULL by definition (`f0a7c3b91e46:254-267`). The four A22 trusted policies and `is_active_clinic_admin()` (used by membership write policies) are user-kind scoped. Stage 2 notes this but understates cutover breakage risk and does not make pre-cutover proof a hard gate.
3. **F15 actor replacement is under-specified.** `platform_set_clinic_status` still writes `app.current_user_id()` as `actor_user_id` (`d9c2e4b17f60:555`). Stage 2 names the problem but does not define the exact replacement identity expression, freshness proof, or mismatch/fail-closed behavior.
4. **Legacy getter retirement/delegation is under-specified.** In-place delegation is risky without exact INVOKER/DEFINER/owner/search_path/ACL semantics; PUBLIC revoke remains unsafe until every caller/policy is migrated.
5. **Request-path coverage is incomplete.** Raw `get_db()` and anonymous/public sessions bypass trusted-context establishment by design; Stage 2 does not enumerate these exceptions or prove every tenant-touching path is covered.
6. **Runtime/deployed evidence is absent.** No catalog/runtime proof confirms deployed roles, grants, policies, pooler behavior, or that production matches repository head.

### Distinction

| Dimension | Verdict | Why |
|---|---|---|
| Design correctness | Partially sound, not complete | Core direction is right; key helper/freshness/actor/grant details are missing. |
| Repository consistency | Mostly consistent | 33-policy count and main head-state facts reconcile; a few claims need tighter wording. |
| Runtime/deployment evidence | NOT VERIFIED / UNKNOWN | No DB/catalog/runtime evidence; repo is not deployed DB. |
| Implementation readiness | NOT READY | Owner decisions, missing specs, and verification gates remain open. |

Do not equate this verdict with production security.

---

## B. Independent 33-policy reconciliation

### B.1 Method

Independently enumerated `CREATE POLICY`/`DROP POLICY` statements across `backend/alembic/versions/*.py` (49 `CREATE POLICY` statements total, including downgrade/historical recreations) and reconstructed the live head set by migration supersession.

### B.2 Result

**The 33-policy total is independently reconcilable from migration source.** Breakdown: **27 legacy-dependent + 4 trusted-getter-dependent + 2 auth-worker = 33**. This matches Stage 0 S-06/S-07 and Stage 2 Section D.

**Confidence:** PARTIALLY CONFIRMED (repository migration-source reconstruction). NOT runtime-confirmed; deployed catalog is authoritative.

### B.3 Policy inventory (head-state)

| # | Policy | Table | Cmd | Actual dependency (head source) | Class | Stage 2 classification | Proposed action (Stage 2) | Missing condition / note |
|---:|---|---|---|---|---|---|---|---|
| 1 | `users_read_self` | `users` | SELECT | `id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL` (`a22g10000001:53-57`) | Trusted | Accurate | Replace with kind-aware `TRUSTED_USER()` (R-01) | `TRUSTED_USER()` undefined in source; must preserve fail-closed null guard. |
| 2 | `users_update_self` | `users` | UPDATE | `id = app.trusted_user_id() ...` USING+WITH CHECK (`a22g10000001:64-69`) | Trusted | Accurate | Replace with kind-aware `TRUSTED_USER()` | Same as #1. |
| 3 | `session_isolation` | `auth_sessions` | ALL | `user_id = app.trusted_user_id() ...` (`a22g10000001:76-81`) | Trusted | Accurate | Retain per R-01 | Correct to keep user-kind only for auth-session ops. |
| 4 | `token_isolation` | `auth_tokens` | ALL | `user_id = app.trusted_user_id() ...` (`a22g10000001:88-93`) | Trusted | Accurate | Retain per R-01 | Same. |
| 5 | `auth_worker_outbox_select` | `notification_outbox` | SELECT | `clinic_id IS NULL AND kind IN ('password_reset','email_verification')` (`f0a7c3b91e49:436-441`) | Worker/no identity getter | Accurate | No change proposed | Correct separation; role is `clinicflow_auth_worker`. |
| 6 | `auth_worker_outbox_update` | `notification_outbox` | UPDATE | same predicate (`f0a7c3b91e49:444-450`) | Worker/no identity getter | Accurate | No change proposed | Same. |
| 7 | `clinic_isolation` | `clinics` | SELECT | membership subquery uses `app.current_user_id()` (`ec102d445fbc:167-178`) | Legacy | Accurate (Stage 2 corrected this) | `TRUSTED_USER()` membership subquery | Must work pre-clinic-bind and post-bind; do not break clinic list. |
| 8 | `branch_isolation` | `clinic_branches` | ALL | `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL` (`ec102d445fbc:182-193`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Exclude public kind; keep NULL fail-closed. |
| 9 | `counter_isolation` | `clinic_counters` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:197-208`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 10 | `settings_isolation` | `clinic_settings` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:227-238`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 11 | `doctor_isolation` | `doctors` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:242-253`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 12 | `patient_isolation` | `patients` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:257-268`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 13 | `service_isolation` | `services` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:272-283`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 14 | `schedule_isolation` | `doctor_schedules` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:287-298`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 15 | `doctor_service_isolation` | `doctor_services` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:302-313`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 16 | `exception_isolation` | `schedule_exceptions` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:317-328`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 17 | `appointment_isolation` | `appointments` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:332-343`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 18 | `history_isolation` | `appointment_status_history` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:347-358`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 19 | `invoice_isolation` | `invoices` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:362-373`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 20 | `invoice_item_isolation` | `invoice_items` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:377-388`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 21 | `payment_isolation` | `payments` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:392-403`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 22 | `refund_isolation` | `refunds` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:407-418`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 23 | `queue_isolation` | `queue_entries` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:422-433`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 24 | `outbox_isolation` | `notification_outbox` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:437-448`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same; also note worker policies exist on same table. |
| 25 | `notification_isolation` | `notifications` | ALL | legacy `current_clinic_id()` (`ec102d445fbc:452-463`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Same. |
| 26 | `membership_select` | `clinic_memberships` | SELECT | `user_id = app.current_user_id() ... OR (clinic_id = app.current_clinic_id() ...)` (`b4e7c2a91d38:82-89`) | Legacy (direct) | Accurate | `TRUSTED_USER()` OR `trusted_staff_clinic_id()` | Must preserve self + clinic visibility semantics. |
| 27 | `membership_insert` | `clinic_memberships` | INSERT | clinic match on `current_clinic_id()` + `app.is_active_clinic_admin(app.current_clinic_id())` (`b4e7c2a91d38:92-108`) | Legacy (clinic getter) + helper | Mostly accurate but nuanced | Use `is_active_clinic_admin_for_clinic_context(trusted_staff_clinic_id())` | Helper's head body is trusted (`a21a00000001`) but kind-`user` scoped; combined with clinic-kind binding this is a fail-closed break risk. |
| 28 | `membership_update` | `clinic_memberships` | UPDATE | legacy clinic getter + `is_active_clinic_admin()` (`b4e7c2a91d38:111-124`) | Legacy + helper | Accurate | context-aware admin helper | Same break-risk as #27. |
| 29 | `membership_delete` | `clinic_memberships` | DELETE | legacy clinic getter + `is_active_clinic_admin()` (`b4e7c2a91d38:127-135`) | Legacy + helper | Accurate | context-aware admin helper | Same. |
| 30 | `audit_isolation` | `audit_logs` | ALL | clinic-only `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL` (`c2e8b47f1a63:84-95`) | Legacy | Accurate (corrected by Stage 2) | `trusted_staff_clinic_id()` | No platform branch at head; historical platform branch exists only in downgrade SQL. |
| 31 | `idempotency_scope` | `idempotency_keys` | ALL | mixed: `clinic_id = app.current_clinic_id()` or `user_id = app.current_user_id()` or global (`ec102d445fbc:541-557`) | Legacy | Accurate | kind-aware user/clinic + owner decision on global | Global scope semantics must be owner-confirmed; do not widen. |
| 32 | `impact_isolation` | `availability_impacts` | ALL | `clinic_id = app.current_clinic_id() ...` via `_CLINIC_PREDICATE` (`f0a7c3b91e4c:70-76,173`) | Legacy | Accurate | `trusted_staff_clinic_id()` | Created by helper; no force RLS (`:58`). |
| 33 | `notification_read_isolation` | `notification_reads` | ALL | `clinic_id = app.current_clinic_id() OR user_id = app.current_user_id()` (`f0a7c3b91e4c:73-76,192-194`) | Legacy | Accurate | staff clinic OR `TRUSTED_USER()` | Self-read behavior must be preserved across context kinds. |

### B.4 Superseded/dropped policies (not counted)

Confirmed superseded/dropped: `membership_isolation` (dropped by `b4e7c2a91d38:79`), `platform_admin_isolation` (dropped/replaced by `b4e7c2a91d38:140-150`), `platform_admin_read_self` (dropped by `c2e8b47f1a63:135-136`), the original four user/session/token/audit policies from `ec102d445fbc` (replaced by later migrations), and downgrade-only recreations. Stage 2's exclusion of `platform_admin_read_self` is correct.

### B.5 Inventory conclusion

- Independently reconciled from source? **Yes, by migration-source reconstruction.**
- Matches Stage 2 count? **Yes (27/4/2 = 33).**
- Runtime-confirmed? **No.** `pg_policies` catalog evidence is required for deployed/head confirmation.

---

## C. Privileged function verification

### C.1 Functions inspected

| Function | Head migration/body evidence | Security/owner/search_path (repo evidence) | Identity dependency | Stage 2 claim | Verification |
|---|---|---|---|---|---|
| `app.current_user_id()` | `a6fc060e752a:26-30` returns `NULLIF(current_setting('app.current_user_id',true),'')::UUID` | SQL, no SECURITY DEFINER declared (invoker default), no `SET search_path` shown; Stage 0 S-01: owner `clinicflow_test_admin`, PUBLIC EXECUTE | Caller GUC | Legacy, caller-controlled | **Confirmed.** |
| `app.current_clinic_id()` | `a6fc060e752a:33-38` | Same as above | Caller GUC | Legacy, caller-controlled | **Confirmed.** |
| `app.is_active_clinic_admin(uuid)` | Upgrade body uses `app.trusted_user_id()` (`a21a00000001:32-47`); downgrade restores legacy (`:57-74`) | `SECURITY DEFINER`, `SET search_path = pg_catalog, public`; ownership preserved by CREATE OR REPLACE (comment `:28-29`); G2 reports non-definer-owned exception | Trusted user id (`kind='user'` only) | Head trusted; not definer-owned; downgrade restores legacy | **Confirmed.** Stage 2 correction is right. |
| `app.is_platform_admin()` | Upgrade body uses `app.trusted_user_id()` (`a21b00000001:29-41`); downgrade restores legacy (`:51-63`) | `SECURITY DEFINER`, pinned search_path; CREATE OR REPLACE preserves owner/ACLs (`:47-48`) | Trusted user id (`kind='user'` only) | Head trusted | **Confirmed.** |
| `app.is_active_clinic_admin_for_clinic_context(uuid)` | Uses `trusted_clinic_user_id()` and `trusted_staff_clinic_id()` (`b5c100000001:60-81`) | `SECURITY DEFINER`, pinned search_path, owner `clinicflow_definer`, revoked PUBLIC, granted to `clinicflow_app, clinicflow_rls_runtime` (`:83-94`) | Trusted clinic context (`kind='clinic'`) | Exists; unused by policies at head | **Confirmed.** |
| `app.platform_set_clinic_status(uuid,text,text)` | Gate: `IF NOT app.is_platform_admin() ...` then actor is `v_actor_user_id := app.current_user_id()` (`d9c2e4b17f60:471-476,555-562`) | `SECURITY DEFINER`, `SET search_path = pg_catalog, public`, owner `clinicflow_definer` (`:460-464`), EXECUTE restricted to `clinicflow_platform` (`:582-587`) | Gate trusted; audit actor legacy GUC | Only remaining legacy-identity read in a function body; attribution issue, not gate bypass | **Confirmed.** |
| `app.guard_user_security_columns()` | Reads `current_setting('app.allow_user_security_update', true)` (`b4e7c2a91d38:172`; later `d9c2e4b17f60:740`) | Trigger function; INVOKER default (comment `b4e7c2a91d38:153-156`), `SET search_path = pg_catalog, public` | Guard GUC, not identity getter | Not an identity getter; keep INVOKER | **Confirmed.** |
| Trusted context primitives | `begin_request_context`, `begin_clinic_context`, `begin_public_context`, `end_request_context(s)`, `invalidate_request_contexts`, trusted getters | Definer, pinned search_path, owner `clinicflow_definer`, explicit grants (`f0a7c3b91e46`, `a20000000001`, `a23b00000001`, `a1c0d1000001`) | Ledger-bound | Trusted mechanism exists | **Confirmed in source.** |

### C.2 Additional privileged/definer functions (not fully enumerated by Stage 2)

Repository grep shows many other SECURITY DEFINER functions (auth session creation/rotation/lifecycle, auth outbox enqueue, recovery lookup, public context wrappers, cleanup). I did not inspect every body for identity-getter usage. A targeted grep found no `current_user_id()`/`current_clinic_id()` reads outside the legacy getter definitions, `is_active_clinic_admin`/`is_platform_admin` downgrade bodies, membership policies, and `platform_set_clinic_status` actor line; this supports Stage 2's statement but is still a static grep, not a proof.

**Assessment:** Stage 2 is directionally right that `platform_set_clinic_status` is the only remaining head function body reading a legacy identity getter for an authorization-adjacent output. But "all relevant privileged functions" were not exhaustively body-reviewed here. **Partially confirmed.**

### C.3 Function verification gaps

- Deployed function owners/ACLs/proconfig are UNKNOWN (catalog not inspected).
- `is_active_clinic_admin` and `is_platform_admin` owner/ACL preservation is claimed by comments and CREATE OR REPLACE semantics; not runtime-verified.
- Stage 2 does not list every definer function that may require review when changing identity semantics (e.g. any function assuming `trusted_user_id()` remains non-null after clinic bind).

---

## D. Trusted-context trust-boundary challenge

### D.1 Summary

The proposed trusted model is **stronger than raw caller-set GUCs** because `begin_request_context` validates a session/context hash and trusted getters read backend-bound, expiring ledger rows. It is **not a complete trust boundary** as designed/documented: it still relies on role grants, lifecycle correctness, cleanup, pool behavior, and the application not exposing privileged calls/secret material. The main residual risk is not "same as GUC rename" but "trusted primitive with unproven operational boundaries."

### D.2 Challenge results

| # | Challenge | Assessment | Evidence / precondition | Consequence |
|---|---|---|---|---|
| 1 | Can an ordinary runtime role directly set/alter trusted context? | **No direct table write path evidenced; function-call path is constrained but not harmless by definition.** | `app_private.request_context` is table-owned/privileged (definer functions manage it). `begin_request_context` is definer and granted to app/runtime/auth/platform (`f0a7c3b91e46:186-189`); it validates session/context hash/expiry. | Runtime role cannot `INSERT` ledger row directly absent table grant (not fully proven from catalog), but can call begin functions if it has required valid inputs. |
| 2 | Can it invoke a function that establishes trusted context with attacker-chosen identity? | **Not with arbitrary identity alone; possible only with valid proof material for an existing session.** | `begin_request_context` looks up session by `p_sid`, verifies `v_stored_hash == hash('ctx:'||p_context_raw)`, checks expiry/active user (`f0a7c3b91e46:104-153`; bounded in `a20000000001:119-144`). | A caller possessing valid `session_id + context_raw + nonce` for an active session can establish that session's context. Credential/proof compromise remains high impact. |
| 3 | Can it reuse a valid context from another request or transaction? | **Partially mitigated; not fully proven.** | Ledger rows are backend_pid/backend_start bound and nonce-bound; cleanup deletes by session+nonces (+pids) (`a23b00000001:38-99`). New begin deletes old backend rows (`f0a7c3b91e46:156-159`, `a20000000001:228-232`). | Stale-row reuse after cleanup failure depends on TTL/pool reuse; cross-backend reuse blocked by PID/start filter. Runtime pooler behavior UNKNOWN. |
| 4 | Pooling/transaction/savepoint/reuse issues? | **Real unresolved risk.** | `set_config(..., true)` is tx-local (`session.py:68-77`). Trusted ledger is backend-bound; cleanup runs after rollback in dependency (`deps.py:156-166`, session cleanup `157-237`). Savepoint/nested handling exists in re-establish path (`session.py:286-289`). | Session pooling or external pooler could violate assumptions; no runtime evidence. |
| 5 | SECURITY DEFINER abuse via search_path/ownership/privilege? | **Partially mitigated in source.** | Trusted primitives/definers use pinned `search_path = pg_catalog, public` and definer ownership in migrations. Legacy getters have no pinned search_path and are invoker. | Legacy getter delegation/redefinition could introduce risk if search_path/owner/privilege not specified. |
| 6 | Can a compromised application component obtain authority it should not possess? | **Yes, by design boundary.** | Runtime role can execute begin/end/getters as granted; app holds DB credentials and receives proofs. | App compromise is still privileged; design reduces caller-set GUC forgery, not total app compromise. |
| 7 | Can stale or partially initialized context be accepted? | **Possible failure mode.** | Getters require unexpired row; no row => NULL. But stale unexpired row can still authorize if freshness invariant not enforced (V11). | Stale but valid proof/context can authorize next operation unless V11 freshness is implemented. |
| 8 | Can context be confused across clinics/actors/request lifecycles? | **Partially mitigated; open.** | `begin_clinic_context` revalidates membership and replaces row with clinic kind. But kind split means user identity getter becomes NULL; no XID/op freshness binding. | Clinic confusion across wrong binding is constrained by membership check; actor/provenance confusion remains (A01/V11/F15). |
| 9 | Relies on untrusted application assertion rather than independently authenticated authority? | **Mixed.** | Proof is validated in DB function against stored session hash/expiry/user active state. But app supplies proof and chooses when to call; no independent DB-side request signature from HTTP stack. | Better than GUC assertion, still not an independent external authority boundary. |
| 10 | Real trust boundary or renamed GUCs? | **Real improvement over GUCs, but incomplete.** | GUCs are caller-settable (`set_config`); ledger requires valid session proof and is backend-bound/expiring. | Not merely renamed GUCs. Still not complete until grants, freshness, kind continuity, actor provenance, and deployment evidence are closed. |

### D.3 Highest trust-boundary concerns

- **TB-1 (HIGH):** V11 freshness is unresolved. A valid unexpired ledger row may authorize later operations if not bound to current operation/transaction as required.
- **TB-2 (HIGH):** Kind split (`user` -> `clinic`) breaks identity continuity and can fail closed or force unsafe workarounds.
- **TB-3 (HIGH):** Runtime-role callable begin functions mean proof secrecy/integrity is part of the boundary.
- **TB-4 (MEDIUM):** Pooler/reuse/cleanup-failure behavior is unproven in deployment.
- **TB-5 (MEDIUM):** Legacy getter revocation/delegation can recreate bypass or breakage if ACL/owner/search_path are wrong.

No external HTTP exploitability is claimed proven.

---

## E. PostgreSQL RLS and privilege correctness

| Area | Repo-confirmed fact | Unknown / not proven | Stage 2 assessment |
|---|---|---|---|
| PUBLIC EXECUTE | Legacy getters PUBLIC EXECUTE (Stage 0 S-01). Trusted getters PUBLIC revoked, explicit grants (S-02). | Deployed ACLs may drift. | Stage 2 correctly warns bare revoke is unsafe. |
| Role-specific EXECUTE | Migrations show explicit grants for trusted getters/helpers and definer functions; `platform_set_clinic_status` granted to `clinicflow_platform` only (`d9c2e4b17f60:582-587`). | Actual deployed grants unknown. | Stage 2's post-revoke matrix is a proposal, not evidence. |
| Role membership/inheritance | `clinicflow_rls_runtime` is login role; `clinicflow_app` is NOLOGIN group (`b1d4f6a90c72`, G2 E-05/E-06). | Actual memberships in deployment unknown. | Adequately noted as unknown. |
| Function owner vs table owner | Definer functions owned by `clinicflow_definer` in many migrations; legacy getters/test-admin ownership observed in Stage 0/G2. | Deployed owners unknown. | Stage 2 correctly flags ownership normalization as separate change. |
| SECURITY DEFINER/INVOKER | Trusted primitives and most privileged functions are definer with pinned search_path; legacy getters invoker; guard trigger invoker. | No live proconfig/catalog proof. | Mostly correct; delegation option needs explicit definer/invoker decision. |
| RLS / FORCE RLS | RLS enabled on tenant tables; no FORCE RLS (G2, `f0a7c3b91e4c:57-58`). | Deployed state unknown. | Stage 2 notes this; should treat as a blocker for "proven isolation" claims. |
| BYPASSRLS | Definer role BYPASSRLS (`d9c2e4b17f60:595-610`); runtime NOBYPASSRLS (`b1d4f6a90c72:78`). | Deployed role attrs unknown. | Correct. |
| Direct table privileges | Runtime retains direct DML grants; some revokes applied (`d9c2e4b17f60:765-772`, `f0a7c3b91e4c:67`). | Full effective privileges unknown. | Stage 2 mentions but does not resolve. |
| Triggers | `guard_user_security_columns` is INVOKER trigger function; relies on guard GUC set by app. | Trigger attachment/execution in deployed DB unknown. | Correctly excluded from identity-getter cutover. |
| Migration/downgrade | Downgrades for a21a/a21b restore legacy bodies; c2e8b47f1a63 downgrade restores old audit/platform policies. | Rollback rehearsal not run. | Stage 2 mentions reverse downgrade but should label as security-regressing rollback requiring acceptance. |

**Privilege correctness verdict:** Stage 2 is cautious but incomplete. The most dangerous omission is not stating an exact, reviewable grant/owner/search_path contract for the legacy-getter replacement and for any new `TRUSTED_USER()` helper.

---

## F. Application request-path coverage

| Path / area | Observed entrypoint (repo) | Context establishment observed | Assessment |
|---|---|---|---|
| Authenticated tenant routes (appointments/availability/billing/catalog/etc.) | Routers use `get_clinic_context_with_rls` / `get_db_with_rls_context` (`appointments.py:69-71`, `availability.py:60-62`, `billing.py:66-68`, etc.) | `get_request_db` establishes proof-bound request context (`deps.py:123-145`) then dual-writes GUC; clinic context established via `resolve_clinic` (`tenancy.py:197-207`) | **Partially confirmed good pattern.** Not every router exhaustively audited. |
| `/auth/me`, `/auth/resend-verification` | `Depends(get_current_user)` + `Depends(get_request_db)` (`auth.py:125,168`) | Request DB dependency does proof-bound context | **Consistent.** |
| `/auth/login`, `/auth/refresh`, `/auth/logout` | `get_anonymous_request_db` (`auth.py:74,98,116`) | No trusted ledger establishment in dependency; raw session from `create_request_session()` | **Bypass by design (pre-auth).** Stage 2 does not enumerate. |
| `/auth/register`, `/auth/reset-password`, `/auth/verify-email` | raw `get_db()` (`auth.py:58,155,161`) | No RLS/trusted context; raw `SessionLocal()` | **Bypass by design (pre-auth/public-ish).** Must remain non-tenant and fail closed on tenant data. |
| Public routes v1/v2 | `get_anonymous_request_db` (`public.py:96,127,140,170`; `v2/public.py:29`) | No trusted user/clinic ledger in dependency; public context likely established in service/SQL wrapper (not fully traced) | **Coverage gap in Stage 2 doc.** Needs route-to-context proof. |
| Platform routes | `get_platform_db` + `get_platform_admin` (`platform.py:27,42,59`) | `get_platform_db` establishes proof-bound request context (`deps.py:212-237`) | **Good for this path.** |
| Platform GUC-only session factory | `create_platform_request_session` (`session.py:638-660`) | GUC-only, no ledger row | **Unused in app code by grep; dangerous if reused.** |
| Health/readiness | raw `get_db()` (`health.py:59,325,339`) | No trusted context | Non-tenant operational path; should be explicitly excluded. |
| Workers/background | `create_auth_worker_session()` defined (`session.py:542`) | No request-context proof; worker boundary open (F-11) | **Not covered by design; unused by grep.** |
| Request-scoped cleanup | `get_request_db` / `get_platform_db` finally rollback + `end_trusted_context` + close (`deps.py:156-166,247-258`) | Yes | Confirmed pattern. |

**Coverage verdict:** Stage 2's "every tenant-touching route..." principle is right but unproven. The report should have included an explicit exception inventory for pre-auth/public/health/worker paths and a proof that no tenant table access occurs before context establishment.

---

## G. Migration and rollback safety

### G.1 Strengths

- Rejects standalone PUBLIC revoke (correct).
- Uses phased sequence and rollback rehearsal concept.
- Recognizes F-09 downgrade restores GUC trust and requires owner acceptance.
- Preserves no-implementation boundary.

### G.2 Gaps / blockers

| Concern | Assessment |
|---|---|
| Every legacy-dependent policy has a defined replacement | **Mostly yes in inventory**, but replacements depend on undefined `TRUSTED_USER()` and kind semantics. |
| All legitimate callers identified before revoke | **No.** No caller manifest/evidence; worker/public/platform/runtime callers not fully enumerated. |
| Grants sufficiently precise | **No.** Post-revoke grant set is pending and not evidence-backed. |
| Migration ordering valid | **Not proven.** Helper creation, policy rewrites, function rewrites, grants/revokes, and downgrade order need exact migration plan. |
| Partial migration failure detectable | **Insufficient.** No concrete SQLSTATE/health/catalog gates per phase. |
| Downgrade safe | **Only as controlled security regression.** It restores legacy authorization; this requires explicit owner acceptance and rehearsed evidence. |
| Rollback cannot silently restore insecure legacy authorization | **False as written.** Rollback necessarily restores insecure legacy behavior; the control must be explicit acceptance + procedure, not silence. |
| Trusted and legacy mechanisms unintentionally mixed | **High risk.** Dual-write period already mixes; in-place getter delegation and partial policy migration can create ambiguous authority. |
| Workflow preservation (appointments/availability/reception/billing/public booking) | **Not proven.** No workflow regression matrix tied to actual routes/services. |

**Stage whose exit criteria are insufficient:** Phase P0/P1 are too weak without a concrete caller/route inventory and catalog snapshot; P2 is insufficient without an exact `TRUSTED_USER()` spec and kind-continuity tests; P6 is unsafe without role-by-role grant evidence.

---

## H. Verification and test adequacy

Stage 2 includes a verification matrix but it is **not execution-ready**. Missing or under-specified tests:

- **Positive workflow regressions:** clinic list before clinic binding; users self-read/update before and after clinic bind; membership admin insert/update/delete after clinic bind; booking/availability/reception/billing/public booking happy paths.
- **Negative authz:** forged `app.current_user_id/current_clinic_id` GUC under runtime role; missing/expired/ambiguous ledger row; wrong `kind` row; wrong clinic membership; NULL nonce/context/session.
- **Privilege tests:** `has_function_privilege` matrix for public/app/runtime/auth/platform/worker/definer before and after; direct call to begin/end/getters by each role.
- **RLS tests under different roles:** runtime, auth, platform, public, worker, definer-owned maintenance role where relevant.
- **Transaction-boundary tests:** rollback after begin_request_context; savepoint rollback; commit/rollback of business tx does not leak GUC/context; cleanup on exception.
- **Pool/concurrency tests:** same backend PID reuse with different start; concurrent requests same user different clinics; connection pool reuse; stale row cleanup failure then next request.
- **Privileged function tests:** `platform_set_clinic_status` actor equals trusted identity; forged GUC does not affect actor; unauthorized caller denied.
- **Worker tests:** worker cannot read tenant outbox rows; no tenant context established; fail-closed on missing worker design.
- **Public context tests:** `begin_public_session` slug resolution, invalid slug, inactive clinic, public kind cannot satisfy staff tenant policy.
- **Recovery/unknown outcome tests:** cleanup failure with retained retry key; TTL expiry; duplicate nonce; invalid nonce array; partial migration failure.

All test items are specifications only. No tests executed.

---

## I. Findings register

| ID | Severity | Confidence | Source refs | Stage 2 section | Defect / gap | Preconditions / failure condition | Consequence | Required correction / evidence | Blocks implementation approval? |
|---|---|---|---|---|---|---|---|---|---|
| O12-S2-V-01 | MEDIUM | PARTIALLY CONFIRMED | `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` S-01..S-07; migration grep of `CREATE/DROP POLICY`; Stage 2 D.1-D.4 | D | The 33-policy count is reconcilable from migrations, but Stage 2 presents it as head inventory without a fresh deployed catalog snapshot. It also slightly understates nuance that membership policies are legacy clinic-getter dependent while their admin helper body is trusted-but-kind-user-scoped. | Repo differs from deployed DB; operator relies on doc as runtime truth. | False confidence about deployed state or about helper safety. | Label inventory as migration-source reconciled; capture read-only deployed `pg_policies`/hash before implementation planning. | Yes, for production/deployment planning. |
| O12-S2-V-02 | HIGH | CONFIRMED | `a20000000001:228-249`; `f0a7c3b91e46:254-267`; `b5c100000001:36-51`; `a22g10000001:49-70`; Stage 2 C.7/H.3/I.1 | C.7, H, I, J | `TRUSTED_USER()` is required by design but undefined. No signature, accepted kinds, NULL/ambiguity behavior, search_path, owner, grants, or test contract. | Implementer guesses semantics. | Wrong helper can widen access, break continuity, or fail closed unpredictably. | Define exact SQL contract and prove with positive/negative tests before policy rewrites. | Yes. |
| O12-S2-V-03 | CRITICAL | CONFIRMED (source), DERIVED impact | `a20000000001:228-249`; `f0a7c3b91e46:254-267`; `a22g10000001:72-94,49-70`; `a21a00000001:32-47`; `b4e7c2a91d38:91-135` | C.7, F, G, H, J | Kind transition makes `trusted_user_id()` NULL after clinic binding. Stage 2 identifies this but does not elevate it to a hard pre-cutover workflow gate. Membership admin policies still use `is_active_clinic_admin(current_clinic_id())` whose body reads `trusted_user_id()`. | Any post-clinic-bind path that relies on trusted user-kind helper or A22 self policies. | Legitimate admin/membership/self-profile flows may fail closed; implementers may add unsafe fallback. | Add blocking gate: prove affected flows on disposable DB; migrate to context-aware helper before cutover. | Yes. |
| O12-S2-V-04 | HIGH | CONFIRMED | `d9c2e4b17f60:471-476,548-562,582-587`; `a21b00000001:29-41`; Stage 2 C.5, J.2 | C.5, G, J, K | F15 actor replacement is under-specified. Stage 2 says "use same trusted identity as authorization" but does not specify function/source (`trusted_user_id()` vs `trusted_clinic_user_id()`), freshness requirement, or behavior when trusted identity missing. | Platform status mutation executes after context changes or under GUC-only session. | Audit attribution remains forgeable/misleading or breaks attribution. | Define exact actor source, fail-closed rule, and same-operation freshness/A01 linkage; add negative tests. | Yes. |
| O12-S2-V-05 | HIGH | CONFIRMED | `a6fc060e752a:26-38`; Stage 0 S-01; G2 ownership/ACL facts; Stage 2 G.1/G.3/I.1/I.3 | G, I | Legacy getter retirement plan lacks exact security contract. "Delegate or retire" is too vague: invoker/definer, owner, search_path, grants, argument-less signature behavior, and downgrade all matter. | Implementer redefines getter unsafely or revokes PUBLIC too early. | Bypass, privilege error, or production breakage. | Specify exact DDL for compatibility shim (or removal), ownership, search_path, ACL, and rollback. | Yes. |
| O12-S2-V-06 | MEDIUM | PARTIALLY CONFIRMED | `backend/app/api/deps.py:261-268`; `backend/app/db/session.py:590-605,638-660`; `backend/app/api/v1/auth.py:58,74,98,116,155,161`; `backend/app/api/v1/public.py:96,127,140,170`; `backend/app/api/v1/health.py:59,325,339` | F, J | Request-path coverage is incomplete. Raw `get_db()` and anonymous sessions are used by pre-auth/health/public paths; `create_platform_request_session` exists unused. Stage 2 does not inventory exceptions. | Tenant-touching code is added to raw/anonymous path or public flow assumes wrong context. | Context bypass, fail-closed outages, or accidental unaudited path. | Add explicit route inventory: trusted-required vs raw/anonymous/public; prove no tenant reads/writes before context. | Yes. |
| O12-S2-V-07 | MEDIUM | CONFIRMED | `b5c100000001:60-81`; `b4e7c2a91d38:91-135`; `a21a00000001:32-47`; Stage 2 H.3/I.1 | H, I | Stage 2 proposes using `is_active_clinic_admin_for_clinic_context()` but does not define coexistence/migration for old helper `is_active_clinic_admin()`, including ownership normalization and which policies/callers still reference it. | Mixed helper usage during rollout or partial migration. | Admin policy denial or inconsistent authorization semantics. | Provide exact helper migration matrix and deprecation condition; include D4 decision. | Yes. |
| O12-S2-V-08 | MEDIUM | PLAUSIBLE | `f0a7c3b91e46:85-178`; `a20000000001:45-145`; grants in `f0a7c3b91e46:186-189`; Stage 2 D/J | D, J | Trust boundary assumes proof material remains unavailable to untrusted callers. Begin functions are callable by app/runtime/auth (by design) and will bind context for any valid session proof. | DB credential compromise or proof leakage from app memory/logs. | Attacker with valid proof can establish legitimate session context; boundary is not magic. | Document threat model: proof secrecy required; add no-logging tests and credential compartmentalization. | No (design caveat), but must be documented. |
| O12-S2-V-09 | HIGH | PLAUSIBLE / NOT PROVEN | `session.py:265-306`; `a23b00000001:38-99`; G2 no FORCE RLS; Stage 2 J.5 | G, J, K | Pool/session reuse and cleanup-failure behavior are unproven. Bounded TTL is fallback, but no runtime test/gate exists. | External pooler, PID reuse, cleanup failures, long-lived backend. | Stale context authorization window or denial-of-service/fail-closed behavior. | Require pooler-mode verification, cleanup-failure fault injection, and stale-row negative tests on target topology. | Yes. |
| O12-S2-V-10 | LOW | CONFIRMED | `c2e8b47f1a63:157-195` downgrade restores legacy audit/platform policies; `a21a00000001:52-74`, `a21b00000001:46-65` downgrade restore legacy getters; Stage 2 K.1 | K | Rollback plan correctly mentions reverse downgrade but not loudly enough that downgrade is a security regression to legacy trust. | Emergency rollback executed under pressure. | Silent restoration of known-weak model. | Mark downgrade as owner-accepted security regression with explicit trigger/expiry/monitoring. | Yes for rollout approval. |
| O12-S2-V-11 | INFO | CONFIRMED | Migration grep; `a6fc060e752a:50` comment in create-policies script; Stage 2 D/B.2 | B | Policy inventory reconstruction is possible but easy to miscount because migrations contain downgrade recreations and historical swaps. | Reviewer counts CREATE POLICY lines naively. | Inventory drift. | Keep a generated head-catalog snapshot artifact in future evidence phase. | No. |

---

## J. Owner decisions and implementation blockers

### J.1 Owner decisions still required

- D3 (ledger cutover + PUBLIC revoke vs documented legacy acceptance).
- D4 (retire/migrate `is_active_clinic_admin`; suspended-clinic membership semantics).
- Post-revoke explicit EXECUTE grant set by role.
- V-04 Option A/B for audit writer/DB privilege model.
- B-02/V-01 actor snapshot adoption/fields/retention/display.
- T-02/T-03 receptionist eligibility and admin-created-user semantics (if affected by identity helpers).
- N-02/N-04 caller manifest/registry/heartbeat and public-write decision.
- F-09 rollback risk acceptance (security-regressing downgrade).
- F-11 worker trust boundary (remain disabled/fail-closed or separate design).
- G2 scope/acceptance.
- V-11 technical closure and A-01 enforcement/mismatch/rejection audit.
- F15 actor cutover authorization.
- 72c execution authorization.
- Production/deployed evidence access authorization.

### J.2 Missing production/runtime evidence

- Deployed PostgreSQL version/provider/topology/HA/pooler/settings.
- Deployed `pg_roles`, memberships, BYPASSRLS, role grants.
- Deployed `pg_proc`/`proacl`/owners/search_path for all relevant functions.
- Deployed `pg_policies`, RLS/FORCE RLS state, and drift diff from repo head.
- Pooler behavior (transaction/session pooling), reset semantics, backend PID/start reuse.
- Actual request-path SQL traces proving trusted context establishment on every tenant-touching route.
- D7 durability/ack/fencing evidence; I1-B/I1-C evidence.

### J.3 Design corrections required before implementation

- Define `TRUSTED_USER()` (or equivalent) precisely.
- Add a hard gate for kind-continuity workflow proof (users self-read/update, membership admin writes, clinic list) before any policy migration.
- Specify F15 actor replacement and fail-closed freshness rule.
- Specify legacy getter replacement DDL/ACL/owner/search_path/downgrade.
- Provide exact helper coexistence/deprecation plan for `is_active_clinic_admin` vs `is_active_clinic_admin_for_clinic_context`.
- Add explicit exception inventory for raw/anonymous/public/health/worker paths.
- Add concrete role-by-role grant matrix evidence requirements.

### J.4 Questions requiring PostgreSQL/security specialist

- Is a SECURITY INVOKER SQL shim over definer trusted getters safe under all role/search_path/ownership conditions here?
- Should FORCE RLS be used, and what breakage/ownership constraints apply?
- How should transaction-bound freshness be enforced on PG16 without false denials or stale-row reuse?
- What is the safest pattern for pooler-compatible backend-bound context (transaction pooling vs session pooling)?
- Can `PUBLIC` revoke be staged without breaking policy evaluation given function ownership and role inheritance?

### J.5 Questions that cannot be answered from repository evidence

- Is the deployed DB at the same head and policy/function state as repo?
- Which role actually connects in production for each path (runtime/auth/platform/public/worker)?
- Is there any external SQL access path or pooler mode that changes risk?
- Are there production-only policies/grants/triggers/functions?
- Is any HTTP path externally exploitable today?

---

## K. Final recommendation

**Recommendation: Request additional architecture decisions/evidence, then return Stage 2 for a targeted design correction.**

### What can safely happen next (documentation/governance only)

- Owner decisions on D3/D4/grant set/F-09/F-11/A01/V11/F15/72c/N-02/N-04.
- Read-only deployed catalog evidence capture (authorized separately) for roles/grants/policies/functions/RLS/FORCE RLS.
- A focused Stage 2 revision that defines `TRUSTED_USER()`, F15 actor replacement, legacy-getter DDL/ACL contract, and the raw/anonymous path inventory.
- Disposable-DB test design refinement (no execution without authorization).

### What cannot safely happen next

- No implementation, migration, grant/revoke, policy/function rewrite, or source change.
- No PUBLIC revoke or legacy-getter redefinition.
- No claim of O12/G1/G2 closure or production readiness.
- No assumption that repo head equals deployed state.

**Do not authorize implementation.** Only the user can do that through a separate explicit instruction.