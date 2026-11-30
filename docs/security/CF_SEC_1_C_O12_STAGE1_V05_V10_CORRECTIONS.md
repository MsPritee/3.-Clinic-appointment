# CF-SEC-1-C — O12 Stage-1 V-05 / V-06 / V-07 / V-08 / V-09 / V-10 Design Corrections

**Date:** 2026-11-25
**Status:** DESIGN CORRECTION FOR VALIDATION. NOT IMPLEMENTATION AUTHORIZATION.
**Addresses:** V-05 through V-10 from `CF_SEC_1_C_O12_STAGE1_V02_V04_FINAL_VALIDATION.md`.
**Primary inputs:** `CF_SEC_1_C_O12_STAGE1_V02_V04_CORRECTIONS.md` and its final independent validation.
**Boundary:** Static read-only inspection only. No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration or production systems were modified. No DDL/DML, migration, test execution, commit, push or deployment occurred. Earlier O12 documents remain unchanged.

---

## 1. Evidence base and current baseline

- Current Alembic head: `b5c100000001` (`var/evidence/g2-baseline-2026-11-25/E-01_head.txt`).
- Runtime `audit_logs` privileges: SELECT=true, INSERT=true, UPDATE=false, DELETE=false (E-07: `audit_logs|t|t|f|f`).
- Function ownership/ACL evidence: E-09 confirms the five audit-writing functions are owned by `clinicflow_definer`, are `SECURITY DEFINER`, and have no PUBLIC EXECUTE.
- Role evidence: E-05 shows `clinicflow_definer` is non-login with BYPASSRLS; E-06 shows `clinicflow_rls_runtime` inherits `clinicflow_app`; E-10 confirms auth functions are executable by `clinicflow_auth`, not runtime/platform.
- Migration-wide search found exactly five database functions inserting into `audit_logs`: four in `f0a7c3b91e47` and one in `d9c2e4b17f60`.
- Application-wide search found one central writer (`app/services/audit.py:10-30`), one wrapper definition (`app/services/availability_ops.py:343-359`), no direct `AuditLog(...)` outside the central writer, and no other application INSERT into `audit_logs`.
- No backend `.py` file contains `actor_snapshot`; no migration contains a reserved-key constraint or an `audit_logs` trigger. This remains a design target, not implemented behavior.

These corrections are verified against the current head and must not be inferred from superseded historical definitions.

---

## 2. Correction matrix V-05 through V-10

| ID | Original issue | Verified fact | Correction applied | Evidence | Status |
|---|---|---|---|---|---|
| **V-05** | Claim that all five definer writers use `meta='{}'` | Four auth functions use `{}`; `platform_set_clinic_status` writes server-built `status`/`reason` JSONB | Correct inventory and define merge/ownership rules; revise 68b | `f0a7c3b91e47:146,191,260,384`; `d9c2e4b17f60:507,548-562` | **CORRECTED IN DESIGN** |
| **V-06** | Platform audit actor provenance not explicitly hardened | Function uses legacy GUC getter `app.current_user_id()`; authorization uses trusted getter | Require `app.trusted_user_id()`/approved trusted equivalent, fail closed, prohibit legacy GUC/compatibility session; add scenario 72 | `d9c2e4b17f60:499,555`; `a6fc060e752a:26-29`; `a21b00000001:29-41`; `app/api/deps.py:169-239`; `app/db/session.py:638-660`; `CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:85,97` | **CORRECTED IN DESIGN** |
| **V-07** | Stale `search_path` for two auth writers | Current head removes `app_private` from both | Update current-state table; do not infer from original definitions | `f0a7c3b91e47:169,288`; `f0a7c3b91e4b:60-72,86-87`; `d9c2e4b17f60:491` | **CORRECTED IN DESIGN** |
| **V-08** | “27 call sites” inaccurate | 22 direct calls + 3 wrapper invocations = 25 application audit operations | Correct inventory and caller-impact analysis | `app/services/audit.py:10`; `app/services/availability_ops.py:343-359,448,552,635`; call-site list in §6 | **CORRECTED IN DESIGN** |
| **V-09** | Option B privilege model imprecise | Definer owns no tables; has column-scoped INSERT + BYPASSRLS | Correct model and specify privilege changes, compatibility and rollback; keep unselected | `d9c2e4b17f60:14-15,602,668-670,772`; `f0a7c3b91e4b:91-100`; E-07 | **CORRECTED IN DESIGN — OWNER SELECTION PENDING** |
| **V-10** | Scenarios 70/71 lacked reachable-path and RLS preconditions | No HTTP body supplies `actor_user_id`; RLS can deny INSERT independently of reserved-key logic | Revise service-level and direct-SQL scenarios with explicit context and outcome distinctions | `app/services/booking.py:305-317,401`; `app/api/v1/appointments.py:120-131`; `c2e8b47f1a63:83-95`; `tests/conftest.py:33-36,384-388` | **CORRECTED IN DESIGN** |

---

## 3. V-05 — `platform_set_clinic_status` metadata correction

### 3.1 Verified actual behavior

The correction addendum states at `:27` “Fixed audit meta” and at `:32` “All five write `meta='{}'::jsonb`”. That is not accurate.

Actual `app.platform_set_clinic_status(uuid, text, text)`:

```sql
-- d9c2e4b17f60:503-507
IF p_status IS NULL OR p_status NOT IN ('active', 'suspended') THEN
    RAISE EXCEPTION 'invalid clinic status' USING ERRCODE = '22023';
END IF;
v_reason := NULLIF(pg_catalog.left(pg_catalog.btrim(coalesce(p_reason, '')), 500), '');

-- d9c2e4b17f60:548-562
INSERT INTO public.audit_logs (
    id, clinic_id, actor_user_id, action, resource_type,
    resource_id, meta, request_id, created_at
)
VALUES (
    ..., p_clinic_id, app.current_user_id(),
    'platform.clinic_status_changed', 'clinic', p_clinic_id::text,
    pg_catalog.jsonb_build_object('status', p_status, 'reason', v_reason),
    NULL, pg_catalog.now()
);
```

Corrected inventory:

| Function | `meta` at current head |
|---|---|
| `app.auth_register_user` | `'{}'::jsonb` (`f0a7c3b91e47:146`) |
| `app.auth_revoke_all_sessions` | `'{}'::jsonb` (`f0a7c3b91e47:191`) |
| `app.auth_consume_verify_token` | `'{}'::jsonb` (`f0a7c3b91e47:260`) |
| `app.auth_consume_reset_token` | `'{}'::jsonb` (`f0a7c3b91e47:384`) |
| `app.platform_set_clinic_status` | Server-built `{"status": ..., "reason": ...}` (`d9c2e4b17f60:559`) |

`p_status` is validated against an allow-list. `p_reason` originates in the HTTP payload (`app/api/v1/platform.py:57,70`) and is trimmed/limited to 500 characters, but it remains a caller-supplied scalar value placed under a server-controlled key. It is not a caller-supplied JSON object or key map.

### 3.2 Coexistence with `actor_snapshot`

`status` and `reason` can coexist with reserved `actor_snapshot` because they are disjoint JSONB keys. The required contract is:

1. **Server-owned base metadata first.** For `platform_set_clinic_status`, the base object contains only `status` and `reason`, both built by the function. For the four auth functions, the base object is `{}`.
2. **No caller JSONB accepted by definer functions.** None of the five functions has a `meta` parameter; a caller cannot inject a JSON key, including `actor_snapshot`, through `p_reason` or `p_status`.
3. **Strip reserved keys from generic application writer input.** `write_audit` must remove `meta["actor_snapshot"]` from caller-provided meta before any merge.
4. **Append reserved snapshot last.** If snapshot adoption is approved and trusted context exists, the trusted writer adds `actor_snapshot` after base/non-reserved metadata is final. No later merge may overwrite it.
5. **Preserve non-reserved fields.** `status`, `reason`, and existing application meta keys such as `reference`, `invoice_id` and `fields` retain their intended behavior.
6. **Missing context means no snapshot**, not a placeholder or caller-derived value.
7. **Historical snapshots remain display-only** and never establish current identity, membership or authorization.

For a future definer helper such as `app.create_clinic_user`, any audit meta must likewise be server-built; the helper must not accept caller snapshot data.

### 3.3 Revised scenario 68b

**Scenario 68b — `platform_set_clinic_status` audit metadata and actor**

Preconditions: real PostgreSQL at the approved test phase; dedicated platform credential path (`get_platform_db`); verified platform administrator identity; target clinic exists; snapshot adoption flag explicitly set by owner decision.

Steps:
1. Platform admin submits `status='suspended'` and a reason string containing text that resembles JSON with an `actor_snapshot` key.
2. The function validates status, truncates/trims reason, updates the target clinic and writes one audit row.
3. The stored `meta` contains `status` and the sanitized `reason` value.
4. Assert no caller-controlled `actor_snapshot` key is present unless snapshots are adopted.
5. If snapshots are adopted, assert `actor_snapshot` contains only owner-approved server-derived fields and is generated from verified platform identity; no value from the reason string appears as a snapshot field.
6. Assert no clinic-user membership role is implied for the platform actor. The `clinic_id` on the audit row is the operation target only.
7. Assert the audit actor is the verified platform identity per V-06 and scenario 72.

Scenario 67 remains valid in intent but is subsumed by the stronger assertions in 68b and 72.

---

## 4. V-06 — Trusted platform actor identity

### 4.1 Verified current implementation

- `app.platform_set_clinic_status` checks authority with `app.is_platform_admin()` at `d9c2e4b17f60:499`.
- `app.is_platform_admin()` was changed by `a21b00000001:29-41` to query `platform_admins` using `app.trusted_user_id()`, not the legacy GUC getter.
- The audit row nevertheless writes `actor_user_id = app.current_user_id()` at `d9c2e4b17f60:555`.
- `app.current_user_id()` is a legacy invoker function reading the caller-settable GUC `app.current_user_id` (`a6fc060e752a:26-29`) and retains PUBLIC EXECUTE (E-09).
- `app.trusted_user_id()` is the established ledger-backed getter: definer-owned, PUBLIC revoked, backend-bound, `kind='user'`, and expiring (`f0a7c3b91e46:250-274`; current search_path pinned by `f0a7c3b91e4b`).
- `deps.get_platform_db` already establishes proof-bound context via `app.begin_request_context(...)`, caches proof artifacts with `set_trusted_user_context(...)`, and only then dual-writes the legacy GUC (`app/api/deps.py:169-239`).
- `deps.get_platform_admin` calls `app.assert_platform_admin()` on that dedicated platform session (`app/api/deps.py:323-339`).
- `app.db.session.create_platform_request_session` sets only the legacy GUC and does not establish proof-bound context (`app/db/session.py:638-660`). No current route uses it for state-changing platform operations, but it must not be used for them under this design.

### 4.2 Corrected contract

- The authoritative platform actor identity for audit attribution must come from `app.trusted_user_id()` or an owner-approved trusted equivalent defined in the O12 cutover. No new application-specific identity helper is invented by this correction.
- Legacy `app.current_user_id()`, GUC values, request bodies and headers must not be authoritative for the platform audit actor.
- Before any clinic status update or audit insert, the function must assert trusted identity is present, active and unexpired. If `app.trusted_user_id()` is NULL or invalid, the function must fail closed and write no audit row.
- Legitimate platform actions obtain trusted identity through the existing proof-bound `get_platform_db` path: validated session proof/cookie -> `begin_request_context` -> ledger row -> `trusted_user_id()` -> `assert_platform_admin()`.
- The compatibility-only `create_platform_request_session` path must not be used for F15 state changes because it only sets the legacy GUC.
- The existing boolean `app.is_platform_admin()` is acceptable for authorization, but it is not an authoritative display source for a platform role snapshot. Any platform-role snapshot requires an owner-approved verified lookup and display decision.
- This is a design requirement. The current function still uses the legacy getter; no function body is changed by this document.

### 4.3 New scenario 72 — missing or invalid trusted platform identity

Preconditions: platform endpoint available; target clinic exists; no valid proof-bound trusted context on the platform session, or an expired/invalid context; legacy `app.current_user_id` GUC may be present and may name any user.

Steps:
1. Attempt `PATCH /platform/clinics/{clinic_id}/status` through a compatibility/GUC-only session or with a stale/expired context.
2. Assert `app.trusted_user_id()` is NULL/invalid and the function fails closed before any `UPDATE clinics` or `INSERT audit_logs`.
3. Assert no audit row is written with a GUC-derived actor.
4. Repeat with a valid proof-bound platform context and assert the audit actor equals the verified platform user from `trusted_user_id()`.
5. If snapshots are adopted, assert any platform snapshot uses verified platform identity only and no clinic-user membership fields.

This scenario does not test implementation today; it is an acceptance gate for a separately authorized O12 cutover.

---

## 5. V-07 — Current `search_path` at migration head

Current head is `b5c100000001`. Historical definitions are superseded where a later migration altered function configuration.

| Function | Historical definition | Current setting at head | Supporting evidence |
|---|---|---|---|
| `app.auth_register_user(text,text,text,text)` | `pg_catalog, public` | `pg_catalog, public` | `f0a7c3b91e47:112-113`; no later `SET search_path` change found |
| `app.auth_revoke_all_sessions(uuid)` | `pg_catalog, public, app_private` at `f0a7c3b91e47:169` | **`pg_catalog, public`** | `f0a7c3b91e4b:60-72,86-87` |
| `app.auth_consume_verify_token(text)` | `pg_catalog, public` | `pg_catalog, public` | `f0a7c3b91e47:210-211`; no later change found |
| `app.auth_consume_reset_token(text,text)` | `pg_catalog, public, app_private` at `f0a7c3b91e47:288` | **`pg_catalog, public`** | `f0a7c3b91e4b:60-72,86-87` |
| `app.platform_set_clinic_status(uuid,text,text)` | `pg_catalog, public` | `pg_catalog, public` | `d9c2e4b17f60:490-491`; no later change found |

`f0a7c3b91e4b:14-21` records why the change was made: `app_private` references inside the affected bodies are already schema-qualified, so the extra path entry was unnecessary and weakened name resolution. The current documentation must therefore report `pg_catalog, public` for `auth_revoke_all_sessions` and `auth_consume_reset_token`.

Static migration search found no later `CREATE OR REPLACE` or `ALTER FUNCTION ... SET search_path` for the other three audit writers. This is a documentation correction, not a runtime `proconfig` verification.

---

## 6. V-08 — Corrected application audit-operation inventory

### 6.1 Counts

| Category | Count | Evidence |
|---|---:|---|
| Direct calls to central `write_audit` | **22** | `app/api/v1/clinic.py:145,178,304,383` (4); `app/api/v1/catalog.py:292,326,393,499,555,608,637,698,727` (9); `app/services/billing.py:381,457` (2); `app/services/booking.py:401,497,572,663,756` (5); `app/services/queue.py:170` (1); `app/services/availability_ops.py:351` (1) |
| Wrapper invocations that call central `write_audit` | **3** | `app/services/availability_ops.py:343-359` defines `_write_audit`; invocations at `:448,552,635` |
| **Application audit operations total** | **25** | All funnel through `app/services/audit.py:10-30` |
| Function definitions mistakenly counted as calls in “27” | **2** | `app/services/audit.py:10` (`write_audit`), `app/services/availability_ops.py:343` (`_write_audit`) |
| Direct `AuditLog(...)` outside central writer | **0** | Only `app/services/audit.py:20`; `app/models/platform.py:110` is the model declaration |
| Test-only direct SQL INSERT helpers | **2** | `tests/test_sr02_phase0_01.py:45-64` using restricted runtime fixture `tests/conftest.py:384-388`; `tests/test_a22_group2_no_context_rls.py:164-171` using `admin_db` |

### 6.2 Distinctions

- A **direct call** invokes `write_audit` itself and supplies `meta` directly.
- A **wrapper invocation** calls `_write_audit`, which then calls the same central writer with `context.clinic_id`, `context.user_id` and fixed meta keys. It is a separate application audit operation but not a separate persistence path.
- A **test-only direct INSERT** bypasses `write_audit` and writes SQL directly. It is not an application path, but it is caller impact for Option B because privilege revocation can break those fixtures.
- No application request path was found that accepts an arbitrary `meta` object; caller-derived values are values inside fixed server-defined keys.

Option B caller-impact analysis must use 22 direct calls + 3 wrapper invocations + the two test helpers, not “27 call sites”.

---

## 7. V-09 — Option B privilege model

### 7.1 Verified current model

- `clinicflow_definer` is `NOLOGIN`, `NOSUPERUSER`, `BYPASSRLS`, `NOCREATEROLE`, `NOCREATEDB`, `NOINHERIT` (`d9c2e4b17f60:597-604`; E-05).
- The design contract states the definer owns no tables (`d9c2e4b17f60:14-15`). `f0a7c3b91e4b:91-100` fails the migration if definer-owned application tables remain.
- The definer has a **column-scoped INSERT grant** on `audit_logs`: `id, clinic_id, actor_user_id, action, resource_type, resource_id, meta, request_id, created_at` (`d9c2e4b17f60:668-670`).
- The definer does **not** own `audit_logs`; ownership must not be claimed unless separately verified.
- Runtime role has INSERT on `audit_logs` (E-07). `d9c2e4b17f60:772` revoked only UPDATE and DELETE from `clinicflow_app`; INSERT was not revoked.
- EXECUTE state:
  - four auth functions: `clinicflow_auth` only; PUBLIC revoked (`f0a7c3b91e47:154-157,198-200,268-270,392-395`; E-10);
  - `platform_set_clinic_status`: initially granted to `clinicflow_app` (`d9c2e4b17f60:586-590`), then granted to `clinicflow_platform` and revoked from `clinicflow_app` (`d3a7f1c9b205:307-308`); PUBLIC revoked.

### 7.2 Option B design, still unselected

Option B would make reserved-key integrity database-enforced through privileges rather than relying only on application discipline:

1. Create a definer-owned, `SECURITY DEFINER`, pinned-search_path trusted audit writer. It accepts event fields and non-reserved meta only, constructs `actor_snapshot` from verified context and authoritative rows, and inserts `audit_logs`.
2. Keep the definer’s column-scoped INSERT grant on `audit_logs`; do not transfer table ownership.
3. Revoke INSERT on `audit_logs` from `clinicflow_rls_runtime` and `clinicflow_app` only after all legitimate callers are migrated. Because runtime inherits app (E-06), both grants must be considered.
4. Define an explicit EXECUTE matrix for the new writer: definer as owner, plus only the roles that legitimately call it directly. Auth/platform definer functions may call under definer ownership; do not assume `EXECUTE` needs to be granted to every role.
5. Decide explicitly whether the five existing definer audit functions continue their direct column-scoped INSERTs or migrate to the new writer. Both must obey the no-caller-snapshot contract.
6. Rehearse migration sequencing on a disposable DB: deploy writer and callers first, then revoke INSERT; rollback reverses privilege changes first, then removes/disables writer artifacts and restores prior grants.
7. Capture static evidence for all 22 direct calls, 3 wrapper invocations, two test helpers and five definer functions before claiming cutover readiness.

Caller impact includes application audit writes, RLS test fixtures, auth/platform definer paths, monitoring queries and any future direct SQL tooling holding the runtime credential. No broad privilege removal is authorized without this analysis.

Option A remains the alternative application-trust boundary with explicit owner risk acceptance. This document selects neither option.

---

## 8. V-10 — Revised acceptance scenarios and preconditions

These are design scenarios only. None was executed in this review.

### 8.1 Scenario 70 — mismatched `actor_user_id` at service level

**Reachable path:** `create_booking` accepts `actor_user_id` (`app/services/booking.py:305-317`) and writes it into the audit row at `:401`. Current callers supply `context.user_id` (`app/api/v1/appointments.py:120-131`) or `None` for public booking (`app/services/public_bookings.py:42`); no HTTP schema currently accepts `actor_user_id` from the request body. Therefore this is a service-level/controlled-harness negative test, not an HTTP payload test.

**Preconditions:**
- Real PostgreSQL at the approved O12 test phase.
- Two verified users: A is an active staff member of clinic X; B belongs to another clinic or has no relation to X.
- Proof-bound trusted context belongs to A with clinic X active. Under current baseline this is established via `begin_clinic_context`; under intended O12 policy it must be the approved trusted clinic/staff getter context (`trusted_clinic_user_id()` / `trusted_staff_clinic_id()`, `b5c100000001:36-76`). Record which phase is under test.
- Snapshot adoption flag is explicitly set by owner decision.

**Steps and assertions:**
1. Call `create_booking(..., clinic=clinic X, actor_user_id=B, ...)` while trusted context is A/clinic X.
2. Assert the audit event’s attribution behavior follows its separately documented authorization contract; B may appear only as event attribution if that contract permits it.
3. Assert any stored `actor_snapshot` represents verified A/clinic X with server-generated `captured_at`, and contains none of B’s `full_name`, role or clinic.
4. Assert caller-supplied `meta["actor_snapshot"]`, if supplied through service meta, was stripped before persistence.
5. Assert `actor_user_id` cannot override snapshot `full_name`, `role`, `clinic_id`, `captured_at` or snapshot user identity.
6. Repeat with missing/invalid trusted context: no snapshot is created and no B-derived attribution is promoted into a snapshot.
7. Assert no cross-clinic data is exposed in the stored snapshot or API display.

### 8.2 Scenario 71 — direct-SQL INSERT boundary

**Credential:** use `clinicflow_rls_runtime` via the restricted runtime fixture (`tests/conftest.py:33-36,384-388`). Do not substitute `clinicflow_test_admin`/`admin_db`; admin writes do not demonstrate the runtime bypass.

**Preconditions:**
- Real PostgreSQL with current RLS policies or the explicitly approved O12 policy version. Current `audit_isolation` is clinic-only and requires `clinic_id = app.current_clinic_id()` with a non-null value (`c2e8b47f1a63:83-95`). Post-O12 context must use the approved trusted clinic context; do not assume the legacy GUC remains authoritative.
- Establish an RLS-compliant clinic context so theINSERT attempt is not rejected merely for lack of clinic binding.
- Prepare JSONB meta containing a forged `actor_snapshot` with another user, role and clinic.

**Outcome matrix:**

| Phase / condition | Expected result | Assertion |
|---|---|---|
| Current baseline: runtime has INSERT, RLS-compliant context | INSERT succeeds and forged `actor_snapshot` is stored | Demonstrates application-only limitation; not a reserved-key control |
| Current baseline: no clinic context | RLS denial (`WITH CHECK` failure, typically SQLSTATE 42501 with row-level security message) | Not evidence that snapshot integrity works; context precondition failed |
| Option A selected | Same as current baseline; direct SQL can still forge metadata | Requires owner risk acceptance and monitoring controls |
| Option B selected, runtime INSERT revoked | Direct INSERT denied by privilege check before/at INSERT; `has_table_privilege(runtime, 'audit_logs', 'INSERT')` is false | Do not rely only on SQLSTATE because both RLS and privilege denials can be 42501; assert message/privilege state |
| Option B selected, definer writer path | Trusted writer succeeds and constructs authoritative snapshot | Direct runtime path remains denied |

The scenario must assert which option and phase are active before declaring pass/fail.

### 8.3 Scenario 68b and scenario 72

See §3.3 and §4.3. Scenario 68b now asserts server-built `status`/`reason`, no caller JSONB snapshot injection and trusted actor attribution. Scenario 72 adds the fail-closed negative case for missing/invalid trusted platform identity.

---

## 9. Cross-document consistency

- V-01 reserved-key contract, B-01 logical expiry, B-03 transaction atomicity, STAFF OR PUBLIC union, tuple cleanup, worker fail-closed boundary and platform audit assertion remain unchanged.
- V-02’s complete five-function inventory is preserved; only inaccurate details are corrected.
- V-03’s prohibition on `actor_user_id` as a snapshot source is preserved and made testable via scenario 70.
- V-04’s direct INSERT risk and Option A/B comparison are preserved; Option B precision is corrected without selecting an option.
- Snapshot adoption, field set, retention and display wording remain owner decisions. No correction here adopts snapshots.
- No design correction is described as implemented or runtime-verified.
- No additional audit-writing function or application path was discovered beyond those listed; unresolved questions are recorded below rather than resolved by assumption.

---

## 10. Unresolved technical questions

1. **Platform role display authority:** `app.is_platform_admin()` returns only a boolean. If a platform role snapshot is adopted, the owner must approve an authoritative lookup and wording; none is invented here.
2. **O12 cutover mechanics:** the implementation plan requires redefining legacy getters and changing `platform_set_clinic_status`, but no such migration exists at head `b5c100000001`. Exact migration content and ordering remain design work under a separate authorization.
3. **Option B writer contract:** signature, authoritative context source, EXECUTE matrix and treatment of the five existing definer audit functions require owner/engineering decision and caller-impact analysis.
4. **Scenario phase labeling:** current baseline policies use legacy clinic GUC context; intended O12 policies use trusted getters. Every future test transcript must label which phase it exercises.
5. **Snapshot display labels:** system, public, registration and former-user wording remain unresolved owner decisions.
6. **Runtime verification:** all current findings are static. Reserved-key filtering, trusted platform identity and direct INSERT outcomes have not been executed.

---

## 11. Remaining owner decisions

Unchanged and still required:

- V-04 Option A (application trust + risk acceptance) vs Option B (database enforcement).
- Snapshot adoption, exact field set, retention alignment and historical display wording.
- System/platform actor display labels and authoritative platform-role lookup for any snapshot.
- Definer audit-writer changes under Option B.
- T-01 cleanup authorization, T-02 receptionist permission, T-03 user-creation/global-email semantics.
- N-02 manifest/registry/heartbeat/`application_name` enforcement; N-04 public-write enforcement Alternative A/B.
- D3 final O12 authorization; D4 suspended-clinic semantics; F-11 worker boundary; F-09 rollback acceptance.
- ANCHOR-1 final wording; ANCHOR-3–7; G2 scope.

---

## 12. Confirmation and authorization boundary

This document is a read-only design correction. It does not grant implementation authorization and does not authorize application/test changes, migrations, DDL/DML, role/grant/policy/function changes, production access, commit, push or deployment. Previous OD-5, D1, D2, D5, D7 or ANCHOR approvals do not authorize O12 implementation.

No code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration or production systems were modified. No DDL/DML was executed. No tests were run and no scenario execution is claimed. Earlier O12 documents remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
