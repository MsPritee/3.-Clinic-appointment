# CF-SEC-1-C — O12 Stage-1 V-02 / V-03 / V-04 Final Independent Validation

**Date:** 2026-11-25
**Scope:** Strictly read-only independent review of `CF_SEC_1_C_O12_STAGE1_V02_V04_CORRECTIONS.md` against the source, migrations, function definitions, grants, evidence, O12 design chain and acceptance scenarios 68a–68e, 70 and 71.
**Overall verdict:** **NEEDS CORRECTIONS**

This verdict means the correction addendum is not yet acceptable for consolidation into the owner decision package. It does not authorize implementation. No tests were executed and no database was contacted; scenario coverage was assessed statically only.

---

## 1. Executive verdict and finding dispositions

| Finding | Disposition | Basis |
|---|---|---|
| **V-02** — complete definer audit-writer inventory | **PARTIALLY CORRECTED** | All five actual definer audit writers are now enumerated and no sixth writer was found. However, the inventory contains factual errors about `meta`, `search_path`, platform audit-actor provenance and EXECUTE state. See V-05, V-06, V-07 and V-09. |
| **V-03** — `actor_user_id` prohibited as snapshot identity | **CORRECTED IN DESIGN** | The contract correctly separates event attribution from authoritative snapshot identity. The negative scenario needs a reachable-path/precondition clarification. See V-10. |
| **V-04** — explicit database trust boundary | **CORRECTED IN DESIGN, OWNER CHOICE PENDING** | Current runtime INSERT privilege and absence of DB reserved-key enforcement are accurately described; Option A/B are not implicitly selected. Option B needs caller-impact, privilege and ownership precision. See V-08, V-09 and V-10. |

The core V-01 integrity rule remains sound: `actor_snapshot` is reserved, caller-supplied values must be stripped, and snapshots must come only from verified context and authoritative records. The remaining issues are completeness and accuracy corrections, not approval of implementation.

---

## 2. Evidence basis

### 2.1 Evidence files reviewed
- `var/evidence/g2-baseline-2026-11-25/E-01_head.txt`: Alembic head `b5c100000001`.
- `E-07_privileges.txt`: `audit_logs|t|t|f|f` for runtime SELECT/INSERT/UPDATE/DELETE.
- `E-09_functions.txt`: `clinicflow_definer` ownership, `SECURITY DEFINER = true`, PUBLIC EXECUTE false for all five audit-writing functions; legacy getters retain PUBLIC EXECUTE.
- `E-10_function_exec.txt`: auth-role EXECUTE true and runtime/platform EXECUTE false for the listed auth functions.
- No production system was accessed. Evidence remains catalog-level and the G2 disposition is unchanged.

### 2.2 Source and migration references
- `backend/app/services/audit.py:10-30`
- `backend/app/models/platform.py:110-127`
- `backend/app/api/v1/platform.py:54-79`
- `backend/app/api/deps.py:169-239`, `271-339`
- `backend/alembic/versions/f0a7c3b91e47_sr02_phase1_od10_f25_full_auth_lifecycle_surface.py:104-157,165-200,207-270,281-395`
- `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:14-15,64-77,471-581,586-590,668-670`
- `backend/alembic/versions/d3a7f1c9b205_sr02_phase0_02_platform_credential.py:56-62,170-188,281-308`
- `backend/alembic/versions/a21b00000001_a21b_trusted_platform_admin_helper.py:26-43`
- `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py:24-38`
- `backend/alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py:250-274`
- `backend/alembic/versions/f0a7c3b91e4b_sr02_phase1_stage4a_definer_contract_remediation.py:60-72,86-87,91-100`
- `backend/alembic/versions/c2e8b47f1a63_sr02_phase0_01_audit_and_platform_cleanup.py:83-95`
- `backend/tests/test_sr02_phase0_01.py:45-64`; `backend/tests/conftest.py:384-388`
- `backend/tests/test_a22_group2_no_context_rls.py:164-171`

---

## 3. All audit-writing paths reviewed

### 3.1 Application-level central writer

`write_audit` accepts `meta` at `app/services/audit.py:18` and assigns it directly at `:26`; `db.add(log)` at `:29` does not commit. `AuditLog.meta` is a non-null JSONB column at `app/models/platform.py:123`, and `created_at` has a server default at `:125-127`.

**Corrected call-site inventory:** the earlier “27 call sites” figure includes two function definitions. The actual application audit operations are:

| Path | Count | Evidence |
|---|---:|---|
| Direct calls to central `write_audit` | **22** | `clinic.py:145,178,304,383`; `catalog.py:292,326,393,499,555,608,637,698,727`; `billing.py:381,457`; `booking.py:401,497,572,663,756`; `queue.py:170`; `availability_ops.py:351` |
| Indirect calls through `_write_audit` wrapper | **3** | `availability_ops.py:343-359` defines the wrapper, which calls central `write_audit`; invocations at `:448,552,635` |
| **Total application audit operations** | **25** | All funnel through `app/services/audit.py:write_audit` |
| Direct `AuditLog(...)` constructor outside `write_audit` | **0** | Only `audit.py:20` constructs the model; `platform.py:110` is the model declaration |
| Test-only direct SQL INSERTs into `audit_logs` | **2 helpers** | `test_sr02_phase0_01.py:45-64` uses the restricted runtime `db` fixture (`conftest.py:384-388`); `test_a22_group2_no_context_rls.py:164-171` uses `admin_db` |

Meta dicts at the 25 application operations use fixed server-defined keys (`reference`, `invoice_id`, `amount_minor`, `fields`, `email`, `role`, `patient_number`, `delay_minutes`, etc.). No request body is passed as an arbitrary JSON object. Request-derived values appear only as values under those fixed keys. This supports the V-01 design premise but does not implement reserved-key filtering today.

### 3.2 Database / SECURITY DEFINER audit writers

All five functions are owned by `clinicflow_definer`, are `SECURITY DEFINER`, have PUBLIC EXECUTE revoked, and write audit rows in the caller transaction. E-09 confirms owner/SECDEF/PUBLIC state; migrations confirm signatures and grants.

| # | Function | Corrected current facts | Actor source | `meta` | Snapshot rule | Transaction / notes |
|---:|---|---|---|---|---|---|
| 1 | `app.auth_register_user(text,text,text,text)` | `f0a7c3b91e47:104-157`; `SECURITY DEFINER` `:112`; `search_path = pg_catalog, public` `:113`; owner/revoke/grant `:154-157` | `v_user_id` generated inside function; no authenticated clinic actor | `'{}'::jsonb` at `:146` | **No snapshot**; no clinic context | Caller transaction; no COMMIT |
| 2 | `app.platform_set_clinic_status(uuid,text,text)` | `d9c2e4b17f60:471-581`; `SECURITY DEFINER` `:490`; `search_path = pg_catalog, public` `:491`; owner/revoke/app-grant `:586-590`; platform grant and app revoke `d3a7f1c9b205:307-308` | **Current code:** `app.current_user_id()` at `:555`, a legacy GUC getter (`a6fc:26-29`). Authorization uses `app.is_platform_admin()` at `:499`, which uses `app.trusted_user_id()` after `a21b:29-41`. | **Server-built JSONB**, not `{}`: `jsonb_build_object('status', p_status, 'reason', v_reason)` at `:559`; reason is caller-supplied but trimmed/limited at `:507`. No caller JSONB parameter. | **No clinic-user snapshot.** Platform role only if owner-approved and independently verified; no clinic membership implied. | Caller transaction; route commits at `platform.py:78`; writes `clinic_id = p_clinic_id` (target clinic), not an actor clinic context |
| 3 | `app.auth_revoke_all_sessions(uuid)` | `f0a7c3b91e47:165-200`; original `search_path` at `:169` included `app_private`; **current** path is `pg_catalog, public` after `f0a7c3b91e4b:60-72,86-87`; owner/revoke/grant `:198-200` | `p_user_id` target argument; no clinic actor | `'{}'::jsonb` at `:191` | **No snapshot** | Caller transaction; also invoked by `auth_consume_reset_token` at `:380` |
| 4 | `app.auth_consume_verify_token(text)` | `f0a7c3b91e47:207-270`; `search_path = pg_catalog, public` `:211`; owner/revoke/grant `:268-270` | Token-derived `v_user_id`; no clinic context | `'{}'::jsonb` at `:260` | **No snapshot** | Caller transaction |
| 5 | `app.auth_consume_reset_token(text,text)` | `f0a7c3b91e47:281-395`; original `search_path` at `:288` included `app_private`; **current** path is `pg_catalog, public` after `f0a7c3b91e4b:60-72,86-87`; owner/revoke/grant `:392-395` | Token-derived `v_user_id`; no clinic context | `'{}'::jsonb` at `:384` | **No snapshot** | Caller transaction; nested `auth_revoke_all_sessions` produces a second `sessions.revoked_all` audit row |

**No omitted definer audit writer was found.** The migration-wide search found exactly five `INSERT INTO ... audit_logs` statements in `f0a7c3b91e47` (four auth functions) and `d9c2e4b17f60` (platform function). Proposed `app.create_clinic_user` does not exist in the backend source or migrations; it remains a future design item.

`app.current_user_id()` is a legacy invoker function reading the caller-settable GUC (`a6fc:26-29`) and retains PUBLIC EXECUTE (E-09). The O12 implementation plan already requires replacing the platform audit actor with `app.trusted_user_id()` and adding a NOT NULL assertion; the V-02/V-04 correction does not state that requirement explicitly.

### 3.3 Direct runtime SQL path and database enforcement

- E-07 proves the runtime role has `INSERT` on `audit_logs`.
- No migration contains `actor_snapshot`, no `CHECK` constraint reserves a JSONB key, and no trigger exists on `audit_logs`.
- Therefore V-04’s statement that application-level protection is not a DB-level guarantee is correct.
- Current `audit_isolation` is clinic-only (`c2e8b47f1a63:83-95`); a direct-INSERT bypass test must use an RLS-compliant clinic context to isolate the metadata-forgery behavior from an ordinary RLS denial.

---

## 4. V-02 assessment

The addendum correctly enumerates the five functions and correctly forbids clinic-user snapshots for auth, public, self-registration, platform and system actors. Scenario 68a–68e maps to the five functions. Three corrections are required before this finding can be considered fully resolved:

1. Four auth functions write `{}`; `platform_set_clinic_status` writes a server-built `status`/`reason` object. The blanket “all five write `meta='{}'`” statement is false (V-05).
2. The platform audit actor must be explicitly bound to trusted identity and fail closed, not merely described as “legacy getter; delegates to trusted after cutover” (V-06).
3. The `search_path` values for `auth_revoke_all_sessions` and `auth_consume_reset_token` are stale; current head removed `app_private` (V-07).

`platform_set_clinic_status` is platform-authorized but must not imply clinic membership. Its `clinic_id` is the operation target, not proof of an actor’s clinic context. Any platform snapshot requires owner approval and a verified authoritative platform-role source; `app.is_platform_admin()` currently returns only a boolean.

---

## 5. V-03 assessment

The corrected contract at `CF_SEC_1_C_O12_STAGE1_V02_V04_CORRECTIONS.md:52-72` is sound:

- `write_audit.actor_user_id` is event attribution only.
- Snapshot identity, `full_name`, `role`, `clinic_id` and `captured_at` must come from verified request context, authoritative records and a server timestamp.
- The argument must not override or establish snapshot identity.
- Missing or unverifiable context produces no snapshot.

Current application code passes `context.user_id`, `clinic.id`/`context.clinic_id`, or `None`; no HTTP schema accepts `actor_user_id`. Scenario 70 therefore needs an explicit service-level or controlled-harness invocation rather than implying a request payload path (V-10).

No alternate application writer bypasses this rule today: all 25 application audit operations funnel through `write_audit`, and the only direct SQL writers are the five definer functions and test helpers listed above.

---

## 6. V-04 assessment

The addendum accurately states:

- runtime has INSERT on `audit_logs` (E-07);
- no database reserved-key constraint exists;
- application-only protection does not prevent direct SQL INSERT by a runtime credential;
- Option A and Option B are both presented without owner selection;
- scenario 71 distinguishes current/Option A behavior from Option B.

Remaining precision issues:

- The caller-impact list must correct the call-site count and include the `_write_audit` wrapper and test-only direct INSERT helpers (V-08).
- Option B must not claim definer table ownership; the definer has column-scoped INSERT privileges and BYPASSRLS, and owns no application tables (V-09).
- EXECUTE grants must be specified for definer, runtime, auth and platform roles; current effective platform grants supersede the earlier app grant (V-09).
- Scenario 71 must define RLS-compliant context and assert the privilege distinction, not rely on a generic SQLSTATE (V-10).

Option B does not silently assume all existing writers can be moved without analysis: the addendum says “may continue” for the five definer functions and requires an explicit decision and caller-impact analysis. That is acceptable, but the analysis must be expanded as above.

---

## 7. Actor-type matrix

| Actor category | Trusted identity source | Snapshot permitted | Fields | Missing / invalid identity | Historical display |
|---|---|---|---|---|---|
| Clinic staff | Verified request context: `context.user_id` plus trusted clinic binding; active membership | Yes, only if owner adopts snapshots | `full_name`, `role`, `clinic_id`, `captured_at` only | No snapshot; no fabricated identity | Display-only; cannot grant current membership or authorization |
| Public / unauthenticated booking | No user identity; `public_bookings.py:42` passes `actor_user_id=None`; clinic comes from trusted public slug | No | Server-side label such as “public”; no clinic-user fields | No snapshot | Display-only label |
| Self-registration | Definer-verified new user id; no clinic context | No clinic snapshot | Attribution only; `meta={}` | No snapshot; “system/registration” label | Display-only; not proof of clinic membership |
| Platform administration | `get_platform_db` proof-bound context; `app.is_platform_admin()` via `app.trusted_user_id()` after A2.1b. Audit attribution must be changed to trusted identity per O12 design | Platform role snapshot only if owner approves and a verified authoritative lookup is defined; no clinic-user snapshot | Verified platform role; target clinic only as operation target if approved | No snapshot and fail closed before status change/audit | Display-only; not clinic rights |
| Future worker / system job | Owner-defined service identity; F-11 boundary unresolved | No clinic snapshot unless a designed trusted worker context is approved | Explicit service/system label only | No snapshot | Display-only; no current authorization |

No actor category was found where a platform or system identity could legitimately fabricate clinic-user membership under the design contract.

---

## 8. Scenario 68a–68e, 70 and 71 coverage assessment

| Scenario | Coverage | Assessment |
|---|---|---|
| **68a** `auth_register_user` | Covered | Assert no clinic snapshot, `meta={}`, no caller override, attribution to new user only. Accurate. |
| **68b** `platform_set_clinic_status` | Partially covered | Must assert trusted actor attribution (not legacy GUC), no clinic-user snapshot, server-built `status`/`reason`, no `actor_snapshot`, and target clinic treated only as operation target. See V-05/V-06. |
| **68c** `auth_revoke_all_sessions` | Covered | Assert no clinic snapshot, `meta={}`, target-user attribution only. Also account for nested call from reset path. |
| **68d** `auth_consume_verify_token` | Covered | Assert no clinic snapshot and token-derived attribution only. |
| **68e** `auth_consume_reset_token` | Covered with note | Assert no clinic snapshot, `meta={}`, and two audit rows when nested session revocation occurs. |
| **70** mismatched `actor_user_id` | Conceptually covered; path under-specified | Must be a service-level/controlled negative test because no HTTP path accepts `actor_user_id`. Assert snapshot follows verified context A or is absent, never B; event attribution may follow its own contract. See V-10. |
| **71** direct INSERT bypass | Conceptually covered; preconditions under-specified | Must use RLS-compliant clinic context under current/Option A; assert forged metadata succeeds there, and under Option B assert INSERT privilege is gone and only definer writer succeeds. See V-10. |

No test was executed. These are scenario-design assessments only.

---

## 9. New findings

### V-05 (Medium) — Platform definer audit metadata misdescribed
**Evidence:** Correction addendum `:27` says “Fixed audit meta”; `:32` says “All five write `meta='{}'::jsonb`”. Actual `d9c2e4b17f60:548-562` writes `jsonb_build_object('status', p_status, 'reason', v_reason)`; `p_reason` comes from `platform.py:57,70` and is trimmed/limited at `d9c:507`. The four auth functions write `{}` at `f0a7c3b91e47:146,191,260,384`.
**Required correction:** State that four auth writers use `{}` and the platform writer uses a server-built JSONB object with caller-supplied-but-sanitized `reason`; no caller JSONB or `actor_snapshot` is accepted. Update scenario 68b accordingly.

### V-06 (Medium) — Platform audit actor provenance not explicitly hardened
**Evidence:** `d9c2e4b17f60:555` uses `app.current_user_id()`, a legacy GUC getter (`a6fc:26-29`) with PUBLIC EXECUTE (E-09). Authorization uses `app.is_platform_admin()` (`d9c:499`), which was changed to `app.trusted_user_id()` at `a21b:29-41`. The O12 implementation plan (`CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:85`) and independent review F-10 require replacing the audit actor with `app.trusted_user_id()` and asserting it is non-NULL. The addendum only says “delegates to trusted after cutover”.
**Required correction:** Define the platform audit-actor contract explicitly: use `app.trusted_user_id()` or an owner-approved equivalent; fail closed if NULL before status update and audit; prohibit compatibility-session paths for state-changing platform operations; assert the stored actor equals the authenticated platform user and is unaffected by a forged GUC.

### V-07 (Medium) — Stale `search_path` for two auth definer functions
**Evidence:** Addendum `:28` and `:30` report `pg_catalog, public, app_private` for `auth_revoke_all_sessions` and `auth_consume_reset_token`. Original definitions used that path (`f0a7c3b91e47:169,288`), but `f0a7c3b91e4b:60-72,86-87` altered both to `pg_catalog, public` at the current head.
**Required correction:** Update the current-state inventory to `pg_catalog, public`; note the original value and the remediation migration; confirm schema-qualified `app_private` references remain explicit.

### V-08 (Low) — Application call-site count and caller-impact list inaccurate
**Evidence:** “27 call sites” counts two function definitions. Actual inventory is 22 direct central calls plus 3 wrapper invocations (`availability_ops.py:343-359,448,552,635`) = 25 application audit operations. Option B §4.3 item 2 says “all 27 application call sites must be migrated”. Test-only direct INSERTs at `test_sr02_phase0_01.py:45-64` (restricted runtime fixture) and `test_a22_group2_no_context_rls.py:164-171` (admin fixture) are also affected by privilege revocation.
**Required correction:** Replace “27” with the corrected counts; add wrapper and test-fixture impact to the migration/rollback analysis.

### V-09 (Low) — Option B definer access and EXECUTE matrix imprecise
**Evidence:** Addendum `:96` says “definer owns table access via ownership/BYPASSRLS”. The definer owns no application tables (`d9c:14-15`; `f0a7c3b91e4b:91-100`) and uses a column-scoped INSERT grant on `audit_logs` (`d9c:668-670`) plus BYPASSRLS (`d9c:602`). Addendum `:27` leaves `clinicflow_app` grant at `d9c2` ambiguous; `d3a7f1c9b205:307-308` grants platform execution and revokes the app grant.
**Required correction:** Describe definer access as column-scoped INSERT grant + BYPASSRLS; state the current effective EXECUTE matrix for app, runtime, auth, platform and definer roles; include schema-qualified calls in the new writer design.

### V-10 (Low) — Acceptance scenarios 70 and 71 need reachable-path and RLS preconditions
**Evidence:** No HTTP schema accepts `actor_user_id`; current callers pass `context.user_id` or `None`. Scenario 70 says the “caller supplies” another `actor_user_id` without naming a service-level path. Scenario 71 does not state that current `audit_isolation` requires a non-null clinic context (`c2e8:83-95`).
**Required correction:** Define scenario 70 as a service-level/controlled negative test with verified context A and mismatched attribution B; assert snapshot provenance and absence of B fields. Define scenario 71 with RLS-compliant context and assert both privilege state (`has_table_privilege`) and resulting row behavior under Option A/B.

---

## 10. Cross-document consistency

The addendum does not directly contradict V-01’s reserved-key contract, B-01 logical expiry, B-03 transaction atomicity, the STAFF OR PUBLIC union, tuple cleanup, worker fail-closed boundary or platform audit assertion. Its problems are inherited/inaccurate details:

- The V-01 final validation requirement that all five functions write `{}` was itself inaccurate; the correction repeats it instead of correcting it.
- The platform actor handling must incorporate the earlier F-10 requirement rather than defer it to an unspecified cutover.
- Snapshot adoption, field set, retention and display wording remain owner decisions; no correction document may be read as adopting them.
- Option A/B remain unselected; no owner approval is implied.

---

## 11. Remaining owner decisions

Technical corrections V-05–V-10 are required first. Owner decisions still pending include:

- V-04 Option A (application-trust + risk acceptance) vs Option B (database enforcement).
- Snapshot adoption, exact field set, retention alignment and historical display wording.
- System/platform actor display labels and authoritative platform-role lookup for any snapshot.
- Definer audit-writer changes under Option B.
- T-01 cleanup authorization, T-02 receptionist permission, T-03 user-creation/global-email semantics.
- N-02 manifest/registry/heartbeat/application_name enforcement, N-04 public-write enforcement choice.
- D3 final O12 authorization; D4 suspended-clinic semantics; F-11 worker boundary; F-09 rollback acceptance.
- ANCHOR-1 final wording, ANCHOR-3–7 and G2 scope.

---

## 12. Residual risks

- Application-only reserved-key enforcement remains dependent on code discipline and monitoring; no DB-level guarantee exists today.
- Platform audit attribution remains on a legacy GUC getter until the explicitly approved cutover is implemented.
- Option B carries privilege migration, test-fixture and definer-surface complexity.
- Snapshot metadata, if adopted, increases retained personal data and requires privacy/display sign-off.
- No runtime verification of scenarios 68a–68e, 70 or 71 was performed in this review.

---

## 13. Explicit implementation authorization boundary

This document is a read-only independent validation. It does not authorize implementation, application/test changes, migrations, DDL/DML, role/grant/policy/function changes, production access, commit, push or deployment. Previous OD-5, D1, D2, D5, D7 or ANCHOR approvals do not authorize O12 implementation.

## 14. Confirmation

No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration or production systems were modified. No DDL/DML was executed. No tests were run. Earlier O12 documents remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
