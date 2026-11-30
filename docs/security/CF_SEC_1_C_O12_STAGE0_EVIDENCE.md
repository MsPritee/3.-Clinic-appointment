# CF-SEC-1-C — O12 Stage-0 Read-Only Evidence Report

**Date:** 2026-11-25
**Authorization:** Owner-approved D5 (Stage-0 probe) plus D1/D2/D7 documentation corrections.
**Scope:** Local disposable database `clinicflow_rls_test` on `127.0.0.1:55432` only. Read-only catalog queries and read-only function calls. No DDL, DML, migration, grant, revoke, `SET ROLE`, configuration change, code/test change, production access, commit, push or deployment.
**Evidence directory:** `var/evidence/o12-stage0-2026-11-25/`

---

## 1. Database identity and read-only verification

| Check | Result | Evidence |
|---|---|---|
| Database | `clinicflow_rls_test` | S-00 |
| Role | `clinicflow_test_admin` (test-only credential supplied via `PGPASSWORD`, never written to output) | S-00 |
| Port | 55432 (local disposable cluster) | S-00 |
| Read-only session | `current_setting('default_transaction_read_only') = on` | S-00 |
| Identity confirmed before any capture | Yes — S-00 was the first command | S-00 |

All commands used `PGOPTIONS='-c default_transaction_read_only=on'`. No stop condition triggered.

---

## 2. Exact queries executed (read-only)

1. **S-00 identity:** `SELECT current_database(), current_user, inet_server_port(), current_setting('default_transaction_read_only');`
2. **S-01 legacy ACLs:** `pg_proc`/`pg_namespace` for `app.current_clinic_id()`, `app.current_user_id()` — `proowner`, `prosecdef`, `proacl`, `has_function_privilege` for public, app, runtime, auth, auth_worker, platform, public role, definer.
3. **S-02 trusted ACLs:** same projection for `trusted_user_id`, `trusted_clinic_id`, `trusted_context_kind`, `begin_request_context`, `end_request_context`.
4. **S-03 policy dependencies:** `pg_policies` where `qual`/`with_check` LIKE `%current_user_id%` or `%current_clinic_id%`.
5. **S-04 function dependencies:** `pg_proc` in `app`/`app_private` where `prosrc` contains legacy getter calls.
6. **S-05 definer dependencies:** same as S-04 restricted to `prosecdef = true`.
7. **S-06 policy counts:** counts of legacy-dependent, trusted-dependent, total policies.
8. **S-07 policy sources:** per-policy label `trusted` vs `legacy-or-other`.
9. **S-08 absent GUC:** `SELECT app.current_user_id() IS NULL, app.current_clinic_id() IS NULL;` (fresh session).
10. **S-09/S-10 empty GUC:** `SELECT set_config('<name>','',true), <getter>() IS NULL;` (transaction-local session variable only).
11. **S-11/S-12 malformed GUC:** `set_config(name,'not-a-uuid',true)` + getter call.
12. **S-13 caller-set valid GUC:** `set_config` to synthetic UUIDs + getter values.
13. **S-14 trusted vs GUC:** caller-set GUC + `trusted_user_id()`, `trusted_clinic_id()`, `trusted_context_kind()`.
14. **S-15 trusted definitions:** `pg_get_functiondef` for the three trusted getters.
15. **S-16 definer definition:** `pg_get_functiondef` for `app.platform_set_clinic_status`.

No command selected patient data, tokens, secrets, credentials or unrelated records. `set_config(..., true)` is transaction-local session state, not a database configuration change; no server/file configuration was altered.

---

## 3. Evidence inventory and SHA-256

| EvID | File | SHA-256 | Captured UTC |
|---|---|---|---|
| S-00 | `S-00_identity.txt` | `5453AD4CAD8F51C9525128549B6DB4410E7F7567AC733918ECA477C7205C62FD` | 16:55:09Z |
| S-01 | `S-01_legacy_acl.txt` | `7C813963194699AE9080A02B3F67B479F1DF46EAFF86337FD09C69BBDAEE6BCE` | 16:55:09Z |
| S-02 | `S-02_trusted_acl.txt` | `00B5F34B3F7AABC8ED8EA74D5D5569937E08D2F833C2C2BB68A5E8FE3FF0F699` | 16:55:10Z |
| S-03 | `S-03_policy_deps.txt` | `101E6DD454604AD3C210D4567482DD579A74BC6957896B31D645A17CEBADE256` | 16:55:34Z |
| S-04 | `S-04_function_deps.txt` | `2D7405BB8E120A74F147D4567F2C00F45880226DF4EB4BCE2BC940BA6305FAC6` | 16:55:34Z |
| S-05 | `S-05_definer_deps.txt` | `2D7405BB8E120A74F147D4567F2C00F45880226DF4EB4BCE2BC940BA6305FAC6` | 16:55:34Z |
| S-06 | `S-06_policy_counts.txt` | `9EC1D70AF54CD1810DD83F47274ACFE136D18552376A00345D40D7DCEF1019A6` | 16:55:56Z |
| S-07 | `S-07_policy_sources.txt` | `52C5958A77105C597BE2E6AFF4069195E523F0E9BB6263031D21EA9C7E8CBB87` | 16:55:57Z |
| S-08 | `S-08_guc_absent.txt` | `467B63E058304E1A0AF064CA1EF1654D5576919F68773C66E7BE919EED947095` | 16:56:12Z |
| S-09 | `S-09_guc_empty_user.txt` | `079B12844D68112E7A6ED795DFC76362B16FF7DFCA9072479C82C86E181F47A2` | 16:56:12Z |
| S-10 | `S-10_guc_empty_clinic.txt` | `079B12844D68112E7A6ED795DFC76362B16FF7DFCA9072479C82C86E181F47A2` | 16:56:13Z |
| S-11 | `S-11_guc_malformed_user.txt` | `90AD7F529E71E3EF72EC084BA33CADC0EA76A63F5E8B8BD64941490719AE789F` | 16:56:13Z |
| S-12 | `S-12_guc_malformed_clinic.txt` | `890816CDF1E383D61FB35ED666D9E25D38E38C64F79BDF2BC43426E820818640` | 16:56:14Z |
| S-13 | `S-13_guc_callerset.txt` | `A9D16C9432C1D879454ABF68EC5D11F4C41D73FA3CDEC8E9E7D0EB8C3375EAA0` | 16:56:14Z |
| S-14 | `S-14_trusted_vs_guc.txt` | `1FB2DE197491A05F1A939FE5AEA3099EDE4C0BC557DBA02D524D5EF8905D2038` | 16:56:15Z |
| S-15 | `S-15_trusted_defs.txt` | `41FEF9C76E8BBCDE53318AB7E857AB767E92B8E068C93DB2A1E942CFB1CBA487` | 16:56:37Z |
| S-16 | `S-16_definer_legacy_def.txt` | `5FFDFA8C3A24AD1288903889CE7AAD1D046CAD697A33B0627842E9E738828C0B` | 16:56:56Z |

---

## 4. ACL and effective-privilege matrix (facts)

### 4.1 Legacy getters (S-01)

| Function | Owner | SECURITY DEFINER | `proacl` | public | app | runtime | auth | worker | platform | public role | definer |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `app.current_clinic_id()` | `clinicflow_test_admin` | **false** (invoker) | `{=X/owner, owner=X/owner}` | **true** | true | true | true | true | true | true | true |
| `app.current_user_id()` | `clinicflow_test_admin` | **false** (invoker) | `{=X/owner, owner=X/owner}` | **true** | true | true | true | true | true | true | true |

**Fact:** the only EXECUTE grant is via PUBLIC (`=X`); there is no explicit grant to `clinicflow_app` or any runtime role. Therefore a bare `REVOKE EXECUTE ... FROM PUBLIC` would leave **only the owner** able to call these functions.

### 4.2 Trusted getters (S-02)

| Function | Owner | SECURITY DEFINER | public | app | runtime | auth | platform |
|---|---|---|---|---|---|---|---|
| `trusted_user_id()` | `clinicflow_definer` | true | false | true | true | true | true |
| `trusted_clinic_id()` | `clinicflow_definer` | true | false | true | true | true | true |
| `trusted_context_kind()` | `clinicflow_definer` | true | false | true | true | true | true |
| `begin_request_context(uuid,text,text)` | `clinicflow_definer` | true | false | true | true | true | true |
| `end_request_context()` | `clinicflow_definer` | true | false | true | true | true | true |

Worker and `clinicflow_public` have no direct grant on these functions (fact from `proacl`).

---

## 5. Function and policy dependency map (facts)

| Dependency | Count / detail | Evidence |
|---|---|---|
| Policies depending on legacy getters | **27 of 33** | S-06, S-03 |
| Policies using trusted getters | **4 of 33**: `session_isolation`, `token_isolation`, `users_read_self`, `users_update_self` | S-06, S-07 |
| Current policy definitions containing legacy getters | All tenant/isolation policies including `patient_isolation`, `appointment_isolation`, `membership_*`, `audit_isolation`, `idempotency_scope`, `impact_isolation`, `notification_read_isolation` | S-03 |
| Functions whose bodies reference legacy getters | **1**: `app.platform_set_clinic_status(p_clinic_id uuid, p_status text, p_reason text)`, SECURITY DEFINER, owner `clinicflow_definer` | S-04, S-05, S-16 |
| Nature of that reference | Writes `app.current_user_id()` into `audit_logs.actor_user_id` for `platform.clinic_status_changed` | S-16:69 |
| Guard trigger dependency | `guard_user_security_columns()` reads `app.allow_user_security_update`, **not** the legacy getters | migration `f7a1c9d2e480`; not in S-04 |

---

## 6. GUC behavior results (facts)

| Case | Result | Evidence |
|---|---|---|
| Absent GUC (fresh session) | both getters return NULL (`t|t` for IS NULL) | S-08 |
| Empty string GUC | both getters return NULL (`|t`) | S-09, S-10 |
| Malformed value (`not-a-uuid`) | `ERROR: invalid input syntax for type uuid` — fails closed by error, no row returned | S-11, S-12 |
| Caller-set valid UUID | getters return **exactly the caller-supplied value** | S-13 |
| Caller-set GUC + trusted getters | trusted getters return NULL / NULL / NULL — they ignore caller GUCs | S-14 |

**Conclusion (fact):** legacy getters are caller-controlled; trusted getters are not. **Assumption:** a principal with runtime DB credentials can set these GUCs; no in-database guard was observed in this probe (N7 negatives remain NOT RUN).

---

## 7. Trusted getter security analysis (facts)

`pg_get_functiondef` (S-15) shows all three trusted getters are `SECURITY DEFINER`, `STABLE`, `SET search_path = pg_catalog, public`, and read `app_private.request_context` filtered by:
- `backend_pid = pg_backend_pid()`
- `backend_start = pg_postmaster_start_time()`
- `kind` constraints (`'user'` for `trusted_user_id`; `('user','clinic','public')` for `trusted_clinic_id`)
- `expires_at > now()`

They therefore derive identity from a backend-bound, expiring ledger row rather than caller-set GUC values. PUBLIC EXECUTE is revoked and grants are explicit (S-02). **Limitation:** this probe did not create a request-context row (that would be DML); lifecycle correctness is evidenced by design/docs, not by this probe.

---

## 8. Breakage analysis (facts + reasoned impact)

If `PUBLIC EXECUTE` were revoked today without compensating grants:
- **27 policies** would lose the function calls in their predicates → queries under `clinicflow_app`/runtime would fail or evaluate fail-closed (`42501` permission denied), breaking normal staff/patient operations.
- `app.platform_set_clinic_status()` (SECURITY DEFINER, definer-owned) would fail when writing audit rows.
- All roles except the function owner would lose access, because `proacl` contains no explicit non-owner grants (S-01).
- Tests asserting getter values or policy expressions would fail (`test_a22_group2_no_context_rls.py`, `test_sr02_phase0_01.py`, `test_rls_corrections.py`, `test_k07_recovery_lookup.py`).

**Conclusion:** PUBLIC revocation is **not safe as a standalone change**. It must be paired with policy/function cutover and explicit role grants.

---

## 9. Recommended Stage-1 cutover sequence (not executed)

1. Owner resolves O12 and authorizes Stage-1 (separate approval).
2. Extend evidence runbook/authorization to capture any further read-only predicates needed; keep this evidence as baseline.
3. Ensure every authenticated request path establishes and tears down trusted context (`begin_request_context` / `end_request_context`) before any tenant query; verify with HTTP traces.
4. Rewrite the 27 legacy-dependent policies to trusted getters with identical roles/commands and explicit fail-closed `IS NOT NULL` guards; keep the 4 already-cut-over policies as reference.
5. Update `app.platform_set_clinic_status()` to use `app.trusted_user_id()` for the audit actor.
6. Redefine legacy getters in place to delegate to trusted getters (preserving names/signatures) so any missed caller fails closed against the ledger.
7. Only then apply explicit `GRANT EXECUTE` to the roles proven to need them (expected: app, runtime, auth, platform; worker/public to be confirmed), and `REVOKE EXECUTE ... FROM PUBLIC`.
8. Add CI grep gate: no authorization-path read of `current_setting('app.current_*')`.
9. Re-capture ACL/policy evidence with hashes; compare to S-01/S-06/S-07 baseline.

---

## 10. Acceptance tests and rollback strategy

**Acceptance tests:** grep gate; N3/N4/N7 forgery negatives; policy-expression assertions for all 27 rewritten policies; full RLS cross-tenant suite on role-separated disposable DB; `test_authorization_escalation.py`, `test_sr02_phase0_05.py`, `test_b5_trusted_clinic_staff_identity.py`, `test_sr02_phase0_01.py`, `test_rls_corrections.py`, `test_k07_recovery_lookup.py`, `test_a22_group2_no_context_rls.py`; ACL re-capture; HTTP request-context traces.

**Rollback strategy (proposed):** Stage-1 changes must be a single reviewed migration with a verified downgrade that restores exact prior policy expressions, function bodies (including the legacy getter bodies), and the original PUBLIC/owner ACLs. Rehearse upgrade → downgrade → upgrade on the disposable DB before production consideration; retain S-01…S-16 as the pre-change baseline for comparison. Do not roll back by weakening tests or grants.

---

## 11. Unresolved risks and owner decisions

**Unresolved risks (facts/assumptions):**
- Caller-set GUC trust boundary (N7 / O12) remains open; forgery negatives NOT RUN.
- Application-wide trusted-context lifecycle is not evidenced by this probe.
- `clinicflow_auth_worker` has no trusted-getter grant; whether it needs one is unverified.
- G2 remains open; G2-05–18 evidence gaps unchanged.

**Owner decisions required:**
- **D3 (O12):** ledger-backed replacement + PUBLIC revoke, or documented legacy acceptance with compensating controls and review date.
- Authorize Stage-1 implementation/migration and associated CI/test changes (new approval, not granted here).
- Confirm the exact role grant set for post-revoke EXECUTE.
- Confirm rollback rehearsal and evidence re-capture requirements.

**Statement:** This probe performed no implementation, no privilege/ownership/policy/function change, and no production access. Phase 1 remains unauthorized. Stop after delivery pending owner review.
