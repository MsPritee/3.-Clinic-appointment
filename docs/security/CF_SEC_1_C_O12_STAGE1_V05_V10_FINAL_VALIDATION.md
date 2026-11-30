# CF-SEC-1-C — O12 Stage-1 V-05 / V-06 / V-07 / V-08 / V-09 / V-10 Final Independent Validation

**Date:** 2026-11-25
**Scope:** Strictly read-only independent review of `docs/security/CF_SEC_1_C_O12_STAGE1_V05_V10_CORRECTIONS.md` against the earlier V-01–V-04 correction/validation chain, the migration graph at the current head, application audit-writing code, role/grant evidence and O12 Stage-1 design documents.
**Overall verdict:** **NEEDS CORRECTIONS**

This verdict means the correction document is materially accurate for V-05, V-07, V-08 and V-09, but V-06 is not fully resolved and V-10 scenario 72 needs correction. The document must not be consolidated as a fully validated design correction until those items are addressed. It does not authorize implementation.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**

---

## 1. Review method and evidence boundary

This review was static only. No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions or security configuration were modified. No DDL/DML, migration, test, commit, push, deployment or production access occurred. No scenario was executed. All earlier O12 documents remain unchanged.

Evidence used but **not re-executed** in this review:

- `var/evidence/g2-baseline-2026-11-25/E-01_head.txt`: `b5c100000001 (head)`.
- `E-05_roles.txt`, `E-06_memberships.txt`: role attributes and role inheritance observations collected under OD-5.
- `E-07_privileges.txt`: `audit_logs|t|t|f|f` for runtime SELECT/INSERT/UPDATE/DELETE.
- `E-09_functions.txt`: function owner, SECURITY DEFINER flag and PUBLIC EXECUTE flag.
- `E-10_function_exec.txt`: auth/runtime/platform EXECUTE matrix for the listed functions.
- `INDEX.md`: OD-5 authorization and disposition; evidence is catalog-level, not a contract acceptance.

Static inspection performed in this review:

- Migration-wide searches for `CREATE OR REPLACE FUNCTION`, `ALTER FUNCTION`, `SET search_path`, `GRANT/REVOKE EXECUTE`, and `INSERT INTO ... audit_logs`.
- Application-wide searches for `write_audit(`, `_write_audit(`, `AuditLog(` and SQL `INSERT INTO audit_logs`.
- Direct reads of the relevant migration bodies, dependency/session code, platform route, booking/service paths and test fixtures.

No runtime `proconfig`, live grant or executed-scenario claim is made.

---

## 2. Finding-by-finding disposition

| ID | Original severity | Correction-document claim | Independent disposition | Basis |
|---|---|---|---|---|
| **V-05** | Medium | `CORRECTED IN DESIGN` | **VERIFIED CORRECTED IN DESIGN** with a design-only caveat | Actual metadata and merge rules match source; reserved-key enforcement remains unimplemented. §3. |
| **V-06** | Medium | `CORRECTED IN DESIGN` | **PARTIALLY CORRECTED / NOT FULLY RESOLVED** | Trusted getter exists and proof-bound platform path exists, but current F15 actor is still legacy GUC; compatibility/stale-ledger gap and scenario 72 reachability remain unresolved. §4, §7. |
| **V-07** | Medium | `CORRECTED IN DESIGN` | **VERIFIED CORRECTED IN DESIGN** | All five `search_path` values verified at head; no later superseding definitions found. §5. |
| **V-08** | Low | `CORRECTED IN DESIGN` | **VERIFIED CORRECTED IN DESIGN** | Independent enumeration confirms 22 direct + 3 wrapper = 25 application operations; no omitted application writer. §6. |
| **V-09** | Low | `CORRECTED IN DESIGN — OWNER SELECTION PENDING` | **VERIFIED CORRECTED IN DESIGN — OWNER SELECTION PENDING** | Privilege model accurate; Option B remains unselected. §8. |
| **V-10** | Low | `CORRECTED IN DESIGN` | **PARTIALLY CORRECTED** | Scenarios 70 and 71 are adequately revised; scenario 72 conflates HTTP and compatibility paths and omits stale-ledger behavior. §9. |
| **V-11** | Medium (new) | Not present | **OPEN** | GUC-only compatibility sessions do not clear ledger context; a surviving unexpired ledger row could authorize a platform action without a new proof. §4.5. |
| **V-12** | Low (new) | Not present | **OPEN** | `get_platform_admin` docstring still states the legacy GUC source after `a21b00000001` changed the implementation. §4.4. |
| **V-13** | Low (new) | Not present | **OPEN** | Scenario 72 step 1 is not reachable as written through the current HTTP route. §9.4. |

The core V-01 reserved-key contract remains sound and is not contradicted. The V-02/V-03/V-04 findings that remain valid are preserved; no earlier finding is treated as resolved beyond what the source supports.

---

## 3. V-05 — platform metadata: verified

### 3.1 Verified fact

The correction document correctly rejects the earlier “all five write `meta='{}'`” statement.

`app.platform_set_clinic_status(uuid,text,text)` at `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py`:

- validates status against `('active','suspended')` at `:503-505`;
- sanitizes reason with `NULLIF(left(btrim(coalesce(p_reason,'')),500),'')` at `:507`;
- audits at `:548-562` with:
  - `actor_user_id = app.current_user_id()` at `:555`;
  - `meta = pg_catalog.jsonb_build_object('status', p_status, 'reason', v_reason)` at `:559`.

The four auth writers write literal `{}` at `f0a7c3b91e47:146,191,260,384`. `p_reason` originates in the HTTP payload (`backend/app/api/v1/platform.py:57,70`) but is a scalar value under a server-defined key. No definer function accepts a JSONB `meta` parameter.

### 3.2 Reserved-key coexistence and merge contract

The proposed contract in the correction document (`§3.2`) is acceptable **as design**:

1. server-owned base metadata is built first;
2. no caller JSONB is accepted by the five definer functions;
3. `write_audit` must strip `meta["actor_snapshot"]` before merge;
4. a trusted authoritative snapshot, if adopted, is appended last;
5. non-reserved keys such as `status`, `reason`, `reference`, `invoice_id` and `fields` are preserved;
6. missing context produces no snapshot;
7. historical snapshots remain display-only.

This is not implemented today. `backend/app/services/audit.py:18-27` assigns caller `meta` directly with no reserved-key filtering, and no migration contains `actor_snapshot`, a JSONB key constraint or an `audit_logs` trigger.

### 3.3 Scenario 68b

The revised scenario at `CF_SEC_1_C_O12_STAGE1_V05_V10_CORRECTIONS.md:92-107` accurately covers server-built `status`/`reason`, JSON-like reason text, absence of caller-controlled `actor_snapshot`, and target-clinic-only semantics. Its actor assertion is valid only for the post-cutover target state; under current head the actor would be the legacy GUC value. See §4.

**Disposition:** V-05 verified corrected in design.

---

## 4. V-06 — trusted platform actor identity: priority review

### 4.1 Existence and properties of `app.trusted_user_id()` at head

`app.trusted_user_id()` exists at head `b5c100000001`.

| Property | Verified value | Evidence |
|---|---|---|
| Definition | `CREATE OR REPLACE FUNCTION app.trusted_user_id()` | `f0a7c3b91e46:252-269` |
| Owner | `clinicflow_definer` | `f0a7c3b91e46:270`; E-09 row `app|trusted_user_id||clinicflow_definer|t|f` |
| Security mode | `SECURITY DEFINER`, `STABLE` | `f0a7c3b91e46:256-258`; E-09 secdef flag `t` |
| Current `search_path` | `pg_catalog, public` | originally `pg_catalog, public, app_private` at `f0a7c3b91e46:259`; pinned by `f0a7c3b91e4b:60-72,86-87` |
| PUBLIC EXECUTE | Revoked | `f0a7c3b91e46:271`; E-09 public flag `f` |
| Explicit EXECUTE | `clinicflow_app`, `clinicflow_rls_runtime`, `clinicflow_auth`, `clinicflow_platform` | `f0a7c3b91e46:272-274`; no later change found |
| Identity source | `app_private.request_context`, backend PID/start, `kind='user'`, `expires_at > now()` | `f0a7c3b91e46:261-267` |
| GUC fallback | None | `a21b00000001:8-13` explicitly states no fallback for platform admin helper |

The getter reads the ledger rather than `current_setting('app.current_user_id')`. The legacy `app.current_user_id()` remains a separate invoker function reading the caller-settable GUC (`a6fc060e752a:24-30`), with no later redefinition or PUBLIC revoke found; E-09 shows owner `clinicflow_test_admin`, `SECURITY DEFINER=false`, `PUBLIC EXECUTE=true`.

### 4.2 Platform identity establishment and authentication

A legitimate HTTP platform action obtains trusted identity through a proof-bound chain:

- `get_token_identity` verifies the JWT and takes `sub` only from the verified token (`backend/app/api/deps.py:53-79`).
- Access tokens carry version 2 `sid` and hashed context `ctx`; the raw proof is not in the JWT (`backend/app/core/security.py:42-72`).
- Login/refresh establish and cache proof via `establish_response_context` (`backend/app/services/auth.py:129-151`), which calls `app.begin_request_context`, asserts `app.trusted_user_id()` is non-NULL and only then dual-writes the legacy GUC.
- `get_platform_db` (`backend/app/api/deps.py:169-239`) opens the dedicated platform session, calls `app.begin_request_context(:sid, :raw, :nonce)`, caches proof artifacts with `set_trusted_user_context(...)`, and only after success dual-writes the user GUC.
- The current `begin_request_context` definition at head is `a20000000001:43-149`: it validates session existence/revocation/expiry, active user, stored context hash and bounded expiry, deletes any prior ledger row for the backend, then inserts a `kind='user'` row with a short TTL. Its EXECUTE grants are at `:142-149`.
- The `RLSSession.after_begin` hook revalidates and re-establishes context on new backends (`backend/app/db/session.py:274-306`) using cached memory-only proof artifacts (`session.py:120-137`).

This is a real proof-bound identity lifecycle for the HTTP platform path, not merely a trusted-sounding function name.

### 4.3 Platform authorization vs clinic membership

Platform authorization is derived from `public.platform_admins`, not clinic membership:

- `app.assert_platform_admin()` raises `42501` when `app.is_platform_admin()` is false (`d9c2e4b17f60:349-365`).
- `app.is_platform_admin()` was changed by `a21b00000001:26-43` from `app.current_user_id()` to `app.trusted_user_id()` with no GUC fallback.
- `app.platform_set_clinic_status` calls `app.is_platform_admin()` at `d9c2e4b17f60:499`.
- `clinicflow_platform` has EXECUTE on F12–F15 (`d3a7f1c9b205:56-62,305-308`) but must not have EXECUTE on F11 (`d3a7f1c9b205:190-213`); the definer function executes F11 under definer ownership.
- The `clinic_id` written to `audit_logs` is the operation target (`d9c2e4b17f60:554`), not proof of actor clinic membership.

No arbitrary caller-supplied user id or clinic membership is accepted by F15.

### 4.4 Current actor source and impersonation boundary

The current audit actor is still legacy:

- `d9c2e4b17f60:555` writes `actor_user_id = app.current_user_id()`.
- `get_platform_db` sets that GUC from the verified token identity after trusted context succeeds (`deps.py:233-237`), so the normal HTTP route is not attacker-selectable through the request body.
- However, the GUC itself remains caller-settable at the database/session layer. A GUC-only or direct-SQL caller can forge the stored **audit actor** today even though authorization still uses trusted identity. That is the residual issue V-06 was raised to address.
- The correction document correctly requires `app.trusted_user_id()` or an owner-approved trusted equivalent, fail-closed assertion, and prohibition of legacy GUCs for authoritative actor identity (`corrections §4.2:126-132`). This is a design requirement only; no function body was changed.

**New low finding V-12:** `backend/app/api/deps.py:326-331` still says `get_platform_admin` derives identity from `app.current_user_id`. The executed call at `:334` uses `app.assert_platform_admin()`, which reaches `trusted_user_id()` through `a21b00000001`. The stale docstring should be corrected before consolidation; it does not change the code path.

### 4.5 Missing, expired, invalid and compatibility behavior

| Condition | Static result |
|---|---|
| No proof/cookie on HTTP platform route | `get_platform_db` fails with `AUTH_CONTEXT_REQUIRED` before function execution (`deps.py:212-215`). |
| Expired/invalid proof or session | `begin_request_context` raises `42501` (`a200:78-113`); dependency maps DBAPIError to `AUTH_CONTEXT_REQUIRED` (`deps.py:224-231`). |
| Trusted context missing/expired but legacy GUC set | `trusted_user_id()` returns NULL; `is_platform_admin()` false; `assert_platform_admin()` raises `42501` and route returns 403 (`deps.py:333-338`). Direct F15 call returns no rows before UPDATE/INSERT (`d9c:499-501`). |
| Authenticated non-platform user | `platform_admins` lookup false; same fail-closed state/audit behavior. |
| `create_platform_request_session` compatibility helper | Sets only legacy GUC (`session.py:638-660`); no `set_trusted_user_context`, no `begin_request_context`, and no current route uses it for F15 state changes (application-wide search found only the definition). |

**New medium finding V-11 — stale-ledger compatibility gap.** `create_platform_request_session` does not clear or revalidate the request-context ledger. If a pooled backend still has an unexpired ledger row from a previous request whose cleanup failed, `app.trusted_user_id()` could resolve that stale identity on a later GUC-only compatibility session. Cleanup is nonce-bound and normally autocommitted (`session.py:157-228`), but the code explicitly documents a bounded TTL fallback when cleanup fails. Because `trusted_user_id()` is backend-bound rather than request-nonce-bound at read time, scenario 72's “compatibility/GUC-only session fails closed” assertion is not guaranteed without either (a) an explicit assertion that a fresh proof-bound context exists for the current request, or (b) clearing/replacing ledger state on every platform entry path. This must be resolved in the design, not assumed away.

### 4.6 Compatibility with O12 context architecture

The correction document is compatible with the established architecture in one important respect: platform proof context uses `kind='user'`, which `trusted_user_id()` reads. Clinic request context uses `kind='clinic'`; `begin_clinic_context` deletes the prior user ledger row and inserts a clinic row (`a20000000001:228-250`). Consequently `trusted_user_id()` is NULL in an established clinic context and `app.trusted_clinic_user_id()` is the staff identity getter at head (`b5c100000001:33-56`). The platform path must not call `begin_clinic_context`; current `get_platform_db` does not.

The O12 implementation plan already requires replacing F15's actor with `trusted_user_id()` and asserting trusted identity (`CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:85,97`), but no such migration exists at head.

**Disposition:** V-06 is **partially corrected, not fully resolved**. The trusted getter and proof-bound HTTP lifecycle are verified; the current actor remains legacy, and the compatibility/stale-ledger contract is missing.

---

## 5. V-07 — current function definitions at head

Current head is `b5c100000001` (E-01). Migration graph and migration-wide searches found no later `CREATE OR REPLACE` or `ALTER FUNCTION SET search_path` for these five functions beyond the items listed below.

| Function | Owner / mode (E-09 + migrations) | Current `search_path` | Actor source | Meta | EXECUTE at head |
|---|---|---|---|---|---|
| `app.auth_register_user(text,text,text,text)` | `clinicflow_definer`, SECURITY DEFINER (`f0a7c3b91e47:104-113,154`; E-09) | `pg_catalog, public` (`:113`) | generated `v_user_id` (`:139,145`) | `{}` (`:146`) | `clinicflow_auth` only; PUBLIC revoked (`:155-157`; E-10) |
| `app.auth_revoke_all_sessions(uuid)` | definer, SECDEF (`:165-169,198`; E-09) | **`pg_catalog, public`** — original `app_private` at `:169` superseded by `f0a7c3b91e4b:60-72,86-87` | `p_user_id` target (`:191`) | `{}` (`:191`) | auth only; PUBLIC revoked (`:199-200`; E-10) |
| `app.auth_consume_verify_token(text)` | definer, SECDEF (`:207-211,268`; E-09) | `pg_catalog, public` (`:211`) | token-derived `v_user_id` (`:256,260`) | `{}` (`:260`) | auth only; PUBLIC revoked (`:269-270`; E-10) |
| `app.auth_consume_reset_token(text,text)` | definer, SECDEF (`:281-288,392`; E-09) | **`pg_catalog, public`** — original `app_private` at `:288` superseded by `f0a7c3b91e4b:60-72,86-87` | token-derived `v_user_id` (`:316,384`) | `{}` (`:384`) | auth only; PUBLIC revoked (`:393-395`; E-10) |
| `app.platform_set_clinic_status(uuid,text,text)` | definer, SECDEF (`d9c:471-491,586-590`; E-09) | `pg_catalog, public` (`:491`) | **legacy `app.current_user_id()`** (`:555`) | server-built `status`/`reason` (`:559`) | platform only at head: PUBLIC revoked and app grant at `d9c:586-590`, then platform grant + app revoke at `d3a7:305-308` |

`f0a7c3b91e4b:14-21` documents why `app_private` was removed for the two reset/session functions: references are schema-qualified. This review did not query live `pg_proc.proconfig`; the current values are derived from migration order and prior E-09/E-10 evidence.

**Disposition:** V-07 verified corrected in design.

---

## 6. V-08 — application audit-operation inventory

### 6.1 Method and result

Independent search of `backend/app/**/*.py` for `write_audit\s*\(` produced 27 textual matches. Classification:

- 2 are definitions: `app/services/audit.py:10` and `app/services/availability_ops.py:343` (`_write_audit`).
- 3 are wrapper invocations: `availability_ops.py:448,552,635`.
- The remaining 22 are direct calls to central `write_audit`.

| Category | Count | Locations |
|---|---:|---|
| Direct `write_audit` calls | **22** | `api/v1/catalog.py:292,326,393,499,555,608,637,698,727` (9); `api/v1/clinic.py:145,178,304,383` (4); `services/billing.py:381,457` (2); `services/booking.py:401,497,572,663,756` (5); `services/queue.py:170` (1); `services/availability_ops.py:351` (1) |
| `_write_audit` wrapper invocations | **3** | `services/availability_ops.py:448,552,635`; wrapper definition at `:343-359` calls central writer at `:351` |
| **Application audit operations** | **25** | all persist through `app/services/audit.py:10-30` |
| Direct `AuditLog(...)` outside central writer | **0** | only `audit.py:20`; `models/platform.py:110` is the model declaration |
| Test-only SQL INSERT helpers | **2** | `tests/test_sr02_phase0_01.py:45-67` using restricted runtime `db` fixture (`tests/conftest.py:33-36,384-388`); `tests/test_a22_group2_no_context_rls.py:158-171` using `admin_db` |

No additional application writer, ORM constructor or SQL INSERT into `audit_logs` was found. The earlier “27 call sites” figure is explained by counting the two function definitions as calls. No duplicate counting was found in the corrected 22 + 3 inventory.

### 6.2 Caller-impact meaning

A direct call supplies `meta` to `write_audit`; a wrapper invocation supplies fixed keys through `_write_audit`. Both are application audit operations but only one persistence path exists. The two test helpers bypass `write_audit`; they are not application paths but are Option B privilege-revocation impact.

**Disposition:** V-08 verified corrected in design.

---

## 7. V-09 — Option B privilege model

### 7.1 Verified current privilege model

| Object / role | Verified fact | Evidence |
|---|---|---|
| `clinicflow_definer` role | `NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT`; owns no tables; member of nothing | `d9c:14-15,597-610`; `f0a7c3b91e4b:91-110`; E-05/E-06 |
| `audit_logs` INSERT for definer | Column-scoped: `id, clinic_id, actor_user_id, action, resource_type, resource_id, meta, request_id, created_at` | `d9c:668-670` |
| `audit_logs` ownership | Definer does **not** own the table; migration invariant fails if definer owns any application table | `d9c:14-15`; `f0a7c3b91e4b:91-100` |
| Runtime effective privileges | SELECT/INSERT true, UPDATE/DELETE false | E-07 `audit_logs|t|t|f|f` |
| Role relationship | `clinicflow_app` is member of `clinicflow_rls_runtime` | E-06; `tests/conftest.py:33-36,180-184` |
| Definer membership | None | E-06; `f0a7c3b91e4b:102-110` |
| Auth writers EXECUTE | `clinicflow_auth` true; runtime/platform false; PUBLIC revoked | `f0a7c3b91e47:154-157,198-200,268-270,392-395`; E-10 |
| Platform writer EXECUTE | platform true, app false at head; PUBLIC revoked | `d9c:586-590`; `d3a7:305-308`; `_verify_upgrade` at `d3a7:180-213` |

The correction document's statement that BYPASSRLS bypasses RLS but not privileges is consistent with `d9c:616-621`.

### 7.2 Option B coverage

The correction document (`§7.2`) accounts for:

- definer-owned/SECURITY DEFINER trusted writer with pinned `search_path`;
- no transfer of `audit_logs` ownership;
- INSERT revocation from both `clinicflow_app` and `clinicflow_rls_runtime`;
- explicit EXECUTE matrix;
- explicit decision on the five existing definer writers;
- rehearsal and rollback ordering;
- static evidence for 22 direct calls, 3 wrapper invocations, 2 test helpers and 5 definer functions.

This is acceptable as design. Open items remain the writer signature, authoritative context source, EXECUTE matrix, treatment of the five definer functions, definer-writer migration decision and rollback rehearsal. Option A and Option B remain unselected.

**Disposition:** V-09 verified corrected in design with owner selection pending.

---

## 8. Cross-document consistency

- V-01 reserved-key ownership, authoritative snapshot construction, display-only historical use, B-01 logical expiry and B-03 transaction atomicity are not contradicted.
- V-02's five-function inventory is preserved; inaccurate metadata, `search_path` and actor details are corrected without inventing a sixth writer.
- V-03's prohibition on `actor_user_id` as snapshot identity is preserved and made testable through scenario 70.
- V-04's Option A/B comparison is preserved; no option is selected.
- Earlier inaccuracies are corrected rather than silently repeated: “all five `{}`”, “27 call sites”, `app_private` search paths, definer table ownership and app EXECUTE on F15.
- Snapshot adoption, field set, retention, display wording, platform-role display lookup and system/actor labels remain owner decisions.
- No design correction is described as implemented or runtime-verified by the correction document.

---

## 9. Scenario coverage assessment

All scenarios below are design-only. None was executed.

### 9.1 Scenario 68b — platform metadata and actor

| Item | Assessment |
|---|---|
| Actor/auth state | Verified platform admin through `get_platform_admin` and proof-bound `get_platform_db` (`platform.py:54-60`; `deps.py:169-239,323-339`). |
| Request-context state | Proof-bound `kind='user'` ledger row required; no clinic context. |
| Runtime credential | Dedicated `clinicflow_platform` session; F15 EXECUTE present (`d3a7:305-308`). |
| RLS/privileges | Definer bypasses RLS and has column-scoped INSERT; platform role has no table INSERT need. |
| Reachable via HTTP | Yes. |
| Expected outcome | Current head stores server-built `status`/`reason`; actor is legacy GUC. Post-cutover actor must be trusted identity. |
| Correction status | Metadata assertions correct; actor assertion requires explicit “post-O12 cutover” labeling. |

### 9.2 Scenario 70 — mismatched `actor_user_id`

| Item | Assessment |
|---|---|
| Actor/auth state | Trusted clinic context A/clinic X; B is mismatched attribution target. |
| Request-context state | Current baseline `kind='clinic'`; intended O12 approved trusted clinic/staff getter context. |
| Runtime credential | Restricted runtime session via `db` fixture (`conftest.py:384-388`). |
| Service path | `create_booking` accepts `actor_user_id` (`booking.py:304-317`) and writes it at `:401-405`. Current callers pass `context.user_id` (`appointments.py:120-131`) or `None` (`public_bookings.py:34-45`). No HTTP schema accepts `actor_user_id`. |
| Reachability | Reachable as a service-level/controlled-harness test, not as an HTTP payload test. Correction correctly states this. |
| Expected outcome | Snapshot, if adopted, follows verified A/clinic X and never B; missing context yields no snapshot. Not implemented today. |
| Correction status | Adequately revised. |

### 9.3 Scenario 71 — direct-SQL INSERT boundary

| Item | Assessment |
|---|---|
| Credential | Must use `clinicflow_rls_runtime` via restricted `db` fixture (`conftest.py:33-36,384-388`), not `admin_db`. |
| RLS policy | Current `audit_isolation` is clinic-only and requires `clinic_id = app.current_clinic_id()` non-null (`c2e8b47f1a63:83-95`); no later audit policy change found. |
| Distinguished outcomes | Correction matrix at `corrections §8.2:254-264` distinguishes privilege denial, RLS denial, successful forged INSERT, Option A and Option B. |
| Reachability | Reachable as direct SQL under runtime. Must label phase and assert `has_table_privilege` plus message/row behavior, not SQLSTATE alone. |
| Correction status | Adequately revised. |

### 9.4 Scenario 72 — missing/invalid trusted platform identity

| Item | Assessment |
|---|---|
| HTTP missing/invalid proof | Reachable: `get_platform_db` fails before F15 (`deps.py:212-231`). |
| GUC-only compatibility session | Not reachable through a current HTTP route; would require a direct/service harness using `create_platform_request_session` or equivalent (`session.py:638-660`). |
| Clean backend with no ledger row | `trusted_user_id()` NULL; authorization fails closed; no UPDATE/INSERT. |
| Stale unexpired ledger row | Not covered by the correction; could permit stale identity authorization. See V-11. |
| Valid proof-bound context | Reachable today, but current audit actor remains legacy GUC; post-cutover assertion is not testable until implemented. |
| Expected outcome | No state/audit change on missing/invalid/unauthorized identity; trusted actor only after cutover. |
| Correction status | **Needs correction.** Split into HTTP proof-missing, direct compatibility clean-backend, direct compatibility stale-ledger, and post-cutover trusted-actor variants. |

---

## 10. Remaining technical prerequisites

Before any consolidation into an owner decision package:

1. Correct V-06 disposition from fully resolved to partially resolved and document the missing platform-actor cutover contract.
2. Define and resolve the stale-ledger/compatibility-session requirement (V-11): either explicit fresh-context assertion at every platform entry path or ledger state replacement/clearing for non-proof-bound sessions.
3. Revise scenario 72 into reachable variants (HTTP proof failure, direct GUC-only clean backend, direct GUC-only stale ledger, post-cutover trusted actor).
4. Correct the stale `get_platform_admin` docstring (V-12) before it is treated as architecture evidence.
5. Keep the V-05 merge rules explicitly design-only until reserved-key filtering is implemented.
6. Complete Option B writer signature, EXECUTE matrix, definer-writer decision, caller-impact analysis and rollback rehearsal if Option B is selected.
7. Preserve phase labeling in every future test transcript: current baseline vs approved O12 policy version.
8. No scenario may be claimed green until executed on the approved role-separated PostgreSQL environment under separate implementation/test authorization.

---

## 11. Outstanding owner decisions

Still required and unchanged:

- V-04 Option A (application-trust + explicit risk acceptance) vs Option B (database enforcement).
- Snapshot adoption, exact field set, retention alignment and historical display wording.
- System/platform/public/registration/former-user display labels and authoritative platform-role lookup for any snapshot.
- Definer audit-writer changes under Option B.
- Compatibility-session policy for platform actions.
- T-01 cleanup authorization, T-02 receptionist permission, T-03 user-creation/global-email semantics.
- N-02 manifest/registry/heartbeat/`application_name` enforcement; N-04 public-write enforcement Alternative A/B.
- D3 final O12 authorization; D4 suspended-clinic semantics; F-11 worker boundary; F-09 rollback acceptance.
- ANCHOR-1 final wording; ANCHOR-3–7; G2 scope.

---

## 12. Implementation and production authorization boundary

This document is a read-only independent validation. It does not authorize implementation, application/test changes, migrations, DDL/DML, role/grant/policy/function changes, production access, commit, push or deployment. Prior OD-5, D1, D2, D5, D7 or ANCHOR approvals do not authorize O12 implementation.

No application code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions, security configuration or production systems were modified. No DDL/DML was executed. No tests or scenarios were run. Earlier O12 documents remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
