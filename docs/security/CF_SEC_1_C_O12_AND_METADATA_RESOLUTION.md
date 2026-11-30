# CF-SEC-1-C — O12, Function Ownership and Metadata Resolution Package

**Date:** 2026-11-25
**Status:** INVESTIGATION / PREPARATION ONLY — NOT IMPLEMENTED. Do not mark G2 closed or CF-SEC-1-C DONE.
**Authorization:** OD-5 (local disposable evidence collection) and owner authorization for repository inspection and read-only analysis. Section C used only the explicitly approved local disposable database with read-only catalog queries under `default_transaction_read_only=on`.
**Restrictions honoured:** no database modification, migration, role/grant/function/RLS change, application/test change, production access, commit, push or deployment.

---

## 0. Evidence references and evidence discipline

| Ref | Source | Fact used |
|---|---|---|
| E-00 | `var/evidence/g2-baseline-2026-11-25/E-00_identity.txt` | DB `clinicflow_rls_test`, user `clinicflow_test_admin`, read-only `on` |
| E-02 | `E-02_rls_flags.txt` | 29 public relations listed; **28** with RLS enabled; **0** forced; `alembic_version` = `f|f` |
| E-03/E-04 | `E-03_policies.txt`, `E-04_policy_count.txt` | 33 policies; none on `alembic_version` |
| E-09 | `E-09_functions.txt` | 4 functions owned by `clinicflow_test_admin`; two legacy getters PUBLIC EXECUTE true; `guard_user_security_columns()` is **SECURITY INVOKER** |
| E-10/E-11 | EXECUTE and `app_private` privilege matrices | runtime restrictions |
| SRC | migration/test/app source inspection | call sites, definitions, intended semantics |

**Correction to prior reports (important):** `CF_SEC_1_C_G2_EVIDENCE_REPORT.md` and `CF_SEC_1_C_POST_EVIDENCE_RECONCILIATION.md` state "29 RLS-enabled relations" and an "unexplained alembic_version RLS anomaly". Re-reading E-02 shows `alembic_version|f|f` — RLS is **not** enabled on `alembic_version`; the correct count is **28 RLS-enabled relations** out of 29 public relations listed. The anomaly does not exist as described. A proposed documentation correction is in §6; this package does not edit those reports.

**Fact / Assumption / Recommendation labels** are used throughout. No assumption is presented as evidence.

---

## 1. Investigation A — O12 legacy GUC getters

### 1.1 Definitions (fact)

| Function | Definition | Security model | Owner (E-09) | PUBLIC EXECUTE (E-09) |
|---|---|---|---|---|
| `app.current_clinic_id()` | `SELECT NULLIF(current_setting('app.current_clinic_id', true), '')::UUID` — `a6fc060e752a:34-36` | SQL, SECURITY INVOKER | `clinicflow_test_admin` | **true** |
| `app.current_user_id()` | `SELECT NULLIF(current_setting('app.current_user_id', true), '')::UUID` — `a6fc060e752a:26-28` | SQL, SECURITY INVOKER | `clinicflow_test_admin` | **true** |

Neither function has been redefined by any later migration (repository-wide search found only the initial definition and downgrade `DROP`).

### 1.2 Call-site inventory

**A. Application writes (fact).** `backend/app/db/session.py` sets the GUCs via `set_config(..., true)`:
- constants `USER_CONTEXT_GUC = "app.current_user_id"`, `CLINIC_CONTEXT_GUC = "app.current_clinic_id"` (`:27-28`)
- `set_user_context` (`:559`), `set_clinic_context` (`:570`), `clear_rls_context` (`:582`), `RLSSession` replay (`:740-753`)
- callers: `app/api/deps.py:137,237`, `app/tasks/email.py` / worker contexts, `app/services/auth.py:148`.
No application code calls the getter functions directly; the app writes GUCs and PostgreSQL policies/functions read them.

**B. RLS policies in migrations (fact).** Direct references are extensive:
- `ec102d445fbc`: tenant policies (appointments, patients, invoices, payments, queue, notifications, audit, idempotency, users/sessions/tokens) — lines ~174–554.
- `b4e7c2a91d38`: membership policies and `app.is_active_clinic_admin(app.current_clinic_id())` — lines 86–146, 226–242.
- `c2e8b47f1a63`: audit/platform policies — lines 54–93.
- `f0a7c3b91e4c`: newly created `availability_impacts` and `notification_reads` policies — lines 71–75.
- `a22g10000001`: replaces four auth-scoped policies with `app.trusted_user_id()`; its **downgrade** restores legacy expressions (lines 105–138).
- `f0a7c3b91e4a`, `f7a1c9d2e480`, `d9c2e4b17f60`: function bodies / downgrade paths reference legacy getters.

**C. Function bodies (fact).** `d9c2e4b17f60:340` (`is_platform_admin` legacy body) and `:555` (audit insert in platform status change) use `app.current_user_id()`; `a21a00000001`/`a21b00000001` change identity source to `app.trusted_user_id()` in upgrade and restore legacy in downgrade. Current effective bodies should be re-read from the disposable DB before any change (proposed read-only probe, not executed).

**D. Triggers (fact).** `app.guard_user_security_columns()` (`b4e7c2a91d38`, `f7a1c9d2e480`) reads `app.allow_user_security_update`, not the two getters.

**E. Tests (fact).** Direct getter assertions: `test_a22_group2_no_context_rls.py:308-309`, `test_k07_recovery_lookup.py:242`, `test_rls_corrections.py:266`, `test_sr02_phase0_01.py:106-107`. Additional GUC-name occurrences across tests: **71** total matches for `app.current_user_id` / `app.current_clinic_id`.

### 1.3 Determination of the six questions

1. **Still required?** Fact: yes, currently — tenant RLS predicates and several helper functions reference them; removing them today would break policy evaluation. Trusted replacements exist (`app.trusted_user_id()`, `app.trusted_clinic_id()`, `app.begin_request_context` from `f0a7c3b91e46`) but are only wired into four auth-scoped policies (`a22g`).
2. **Caller-controlled GUC trusted by security-sensitive operations?** Fact: yes at the DB layer — the getters read `current_setting(...)`, which any session holding the runtime credential can set. Fact: the application sets them from verified token identity (`session.py` docstrings). **Assumption:** no in-database guard prevents a direct `set_config` by a compromised runtime credential; N7 negatives are NOT RUN, so this remains the open trust boundary.
3. **Can trusted getters replace them?** Fact: technically yes — `app.trusted_user_id()`/`app.trusted_clinic_id()` are definer-owned, read `app_private` ledger tables, have PUBLIC EXECUTE revoked, and are already used by `a22g`. Dependency: application must establish and tear down trusted request context on every request; that is Phase 1 work and not currently implemented app-wide.
4. **Can PUBLIC EXECUTE be safely revoked today?** Fact: no — not without first confirming which roles execute the getters inside policies. Policies are defined `TO clinicflow_app`, but function EXECUTE is checked for the policy owner/definer context; a blind revoke risks `42501` failures. Recommendation: revoke only after an authorized read-only ACL/role-execution probe and after trusted-context cutover.
5. **Which callers break after revocation?** Likely: tenant RLS policies still using legacy getters (`ec102`, `b4e7`, `c2e8`, `f0a7c3b91e4c`), helper function bodies in downgrade paths, and tests asserting getter values. Fact: exact current predicate text was **not** re-read from the DB in this package (not authorized); the list is from migration source.
6. **Exact tests needed:** grep gate for `current_setting('app.current_*')` in authorization paths; N3/N4/N7 forgery negatives; policy-expression assertions after cutover; `test_a22_group2_no_context_rls.py`, `test_k07_recovery_lookup.py`, `test_rls_corrections.py`, `test_sr02_phase0_01.py` updated for trusted getters; full RLS suite on role-separated disposable DB; ACL re-capture evidence.

### 1.4 Proposed migration and implementation plan (NOT EXECUTED)

**Stage 0 — evidence (separate authorization):** read-only capture of current `pg_policies.qual`/`with_check` and `has_function_privilege` for each role on the two getters; record in a new evidence set with hash/timestamp.

**Stage 1 — cutover (requires O12 owner decision + Phase 1 authorization):**
1. Ensure every request path calls `app.begin_request_context(...)` and `app.end_request_context()`; verify via HTTP traces.
2. Rewrite each policy currently using `app.current_clinic_id()`/`app.current_user_id()` to the corresponding trusted getter using `CREATE OR REPLACE POLICY` equivalents (`DROP POLICY` + `CREATE POLICY`) — explicit fail-closed `IS NOT NULL` guards, identical role/command scope.
3. Redefine both legacy functions in place (same names/signatures) to delegate to the trusted getters, so any missed caller fails closed against the ledger rather than a caller-set GUC:
   ```sql
   CREATE OR REPLACE FUNCTION app.current_clinic_id() RETURNS uuid
   LANGUAGE sql STABLE SECURITY INVOKER SET search_path = pg_catalog, public AS $$
       SELECT app.trusted_clinic_id();
   $$;
   -- analogous for app.current_user_id() -> app.trusted_user_id()
   ```
   (Illustrative only; must be reviewed against ledger contract and fail-closed semantics before implementation.)
4. `REVOKE ALL ON FUNCTION ... FROM PUBLIC;` then grant EXECUTE only to roles proven to need it (expected: `clinicflow_app`, `clinicflow_auth`, `clinicflow_platform`, runtime — to be confirmed by Stage 0).
5. Add grep gate in CI: no authorization-path call to `current_setting('app.current_*')`.
6. Only after all policy references are migrated, consider dropping the legacy functions in a later, separately approved migration.

**Risks:** high — policy rewrites can silently widen access if a predicate is mistyped; request-context omission causes fail-closed outages; revoking PUBLIC too early breaks policy evaluation. **Dependencies:** O12 decision, Phase 1 context implementation, new evidence authorization, CI change authorization.

---

## 2. Investigation B — other function ownership

### 2.1 `app.guard_user_security_columns()` (fact)

- E-09: owner `clinicflow_test_admin`, **SECURITY INVOKER** (`prosecdef=f`), PUBLIC EXECUTE false.
- Definition (`b4e7c2a91d38`, amended `f7a1c9d2e480`): BEFORE UPDATE trigger on `users`; checks superuser/BYPASSRLS, then `current_user='clinicflow_definer'`, then `app.allow_user_security_update='on'`, then rejects changes to id/email/password_hash/is_active/is_verified/last_login_at.
- **Fact:** because it is SECURITY INVOKER, owner privileges are not used; ownership has no bearing on its enforcement. Migrating ownership to `clinicflow_definer` would add no security benefit and could confuse attribution.
- **Recommendation:** keep owner as the schema/migration owner (`clinicflow_test_admin` in this disposable environment; in production the designated migrator owner), keep SECURITY INVOKER, keep PUBLIC EXECUTE revoked. Document this explicitly in the ownership matrix. Tests: `test_authorization_escalation.py`, `test_sr02_phase0_05.py`, plus a re-capture of `prosecdef` and ACL.

### 2.2 `app.is_active_clinic_admin(uuid)` (fact)

- E-09: owner `clinicflow_test_admin`, **SECURITY DEFINER** (`prosecdef=t`), PUBLIC EXECUTE false; granted to `clinicflow_app` by `b4e7c2a91d38`.
- Body upgraded by `a21a00000001` to use `app.trusted_user_id()`; migration comment explicitly notes `CREATE OR REPLACE` preserved the existing owner.
- Referenced by membership policies in `b4e7c2a91d38` and tests `test_authorization_escalation.py`, `test_b5_trusted_clinic_staff_identity.py`.
- A newer definer-owned replacement exists: `app.is_active_clinic_admin_for_clinic_context(uuid)` (`b5c100000001`, owner `clinicflow_definer`, PUBLIC revoked, granted to specified roles).

**Recommendation (not blind transfer):**
- Preferred: migrate remaining policy callers to `app.is_active_clinic_admin_for_clinic_context(uuid)` and retire `app.is_active_clinic_admin(uuid)` in a later authorized migration. This removes the ambiguous owner and consolidates on the clinic-bound, definer-owned helper.
- If retention is required, re-own to `clinicflow_definer` via an authorized migration that preserves `SECURITY DEFINER`, `search_path`, STABLE, and exact ACLs; then re-capture evidence.
- **Risk:** both `clinicflow_test_admin` and `clinicflow_definer` have BYPASSRLS (E-05), so BYPASSRLS alone does not distinguish them; the benefit is attribution and a single definer contract, not a privilege reduction. Tests: membership self-escalation negatives, `test_authorization_escalation.py`, `test_b5_trusted_clinic_staff_identity.py`, ACL evidence re-capture.

---

## 3. Investigation C — `alembic_version` metadata (read-only, disposable DB)

**Commands executed (read-only, `PGOPTIONS='-c default_transaction_read_only=on'`, disposable `clinicflow_rls_test`):** identity preflight; `pg_class` owner/flags for `public.alembic_version`; `pg_policies` filtered to that table; `has_table_privilege` for runtime/auth/platform/public; `SELECT version_num FROM alembic_version`.

| Property | Observed fact |
|---|---|
| Owner | `clinicflow_test_admin` |
| RLS flag | **`false`** |
| FORCE RLS flag | `false` |
| Policies | **none** |
| Runtime privileges | SELECT/INSERT/UPDATE/DELETE = **true** |
| auth/platform/PUBLIC privileges | all false |
| Row | `b5c100000001` |

**Conclusion:** the premise of an "`alembic_version` RLS anomaly" is **not supported**. E-02 already recorded `alembic_version|f|f`; RLS is disabled, no policy applies, and no repository migration enables it. The earlier report's claim was a misreading of E-02 (counting all 29 listed relations as RLS-enabled). **Fact:** correct RLS-enabled count is 28 (29 relations listed, 0 forced). No security risk from `alembic_version` RLS; the runtime DML grant is the expected Alembic bookkeeping surface and is not tenant data.

**Limitation:** catalog queries do not retain DDL history; no evidence exists about "when/how" because nothing was changed. **Assumption:** none required.

---

## 4. Recommended changes (summary, none applied)

| # | Change | Owner decision needed | Risk |
|---|---|---|---|
| R1 | Correct prior reports: 28 RLS-enabled relations, no `alembic_version` anomaly | Awareness only | Low |
| R2 | Record expected head `b5c100000001`, checkpoint `d2e4f7a1b903` | Yes (D1) | Low |
| R3 | Record expected policy count 33 with §4 breakdown of reconciliation report | Yes (D2) | Low |
| R4 | O12 getter cutover (§1.4) | Yes (D3) + Phase 1 | High |
| R5 | Keep `guard_user_security_columns()` invoker and owner; document | Awareness | Low |
| R6 | Migrate/retire or re-own `is_active_clinic_admin(uuid)` | Yes (D4) | Medium |
| R7 | Stage-0 read-only probe of current policy predicates and function ACLs | Yes (D5) | Low |

---

## 5. Acceptance tests (required before any change is accepted)

1. Grep gate: zero authorization-path reads of `current_setting('app.current_*')`.
2. N3/N4/N7 forgery negatives: forged clinic/user context yields zero rows and unchanged trusted getters.
3. Policy-expression assertions for every rewritten policy (USING and WITH CHECK, fail-closed `IS NOT NULL`).
4. Full RLS cross-tenant suite on role-separated disposable DB.
5. `test_authorization_escalation.py`, `test_sr02_phase0_05.py`, `test_b5_trusted_clinic_staff_identity.py`, `test_sr02_phase0_01.py`, `test_rls_corrections.py`, `test_k07_recovery_lookup.py`, `test_a22_group2_no_context_rls.py`.
6. ACL re-capture (E-09/E-10 style) showing PUBLIC revoked and intended grants.
7. Request-context lifecycle HTTP traces (begin/end on every authenticated path).
8. Evidence re-capture with SHA-256 and timestamp for all changed DB objects.

---

## 6. Proposed documentation corrections (prepared, not applied)

- `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md` §3/§4: replace "29 RLS-enabled relations" with "29 public relations listed, 28 RLS-enabled, 0 forced"; remove the `alembic_version` RLS anomaly statement; G2-03 disposition remains FAIL (28 vs documented 26, forced 0 correct).
- `docs/security/CF_SEC_1_C_POST_EVIDENCE_RECONCILIATION.md` §1/§4: same correction; remove `alembic_version` row from "additional relations" and the associated proposed migration probe; retain the 33-policy breakdown.
- `CLINICFLOW_STATUS.md`: head `b5c100000001`, checkpoint `d2e4f7a1b903`, RLS 28/29, policies 33.

---

## 7. Exact owner decisions required

- **D1:** Confirm `b5c100000001` as current expected Alembic head and `d2e4f7a1b903` as historical checkpoint.
- **D2:** Accept corrected catalog numbers (28 RLS-enabled of 29 relations, 0 forced, 33 policies) or provide corrected values.
- **D3:** Resolve O12 — choose ledger-backed replacement of legacy getters with PUBLIC revoke, or formally accept legacy GUC dependency with scoped compensating controls and a review date.
- **D4:** Decide `is_active_clinic_admin(uuid)` disposition — migrate callers to the b5 definer helper and retire it, or re-own it to `clinicflow_definer`; confirm `guard_user_security_columns()` stays SECURITY INVOKER with current owner.
- **D5:** Authorize the Stage-0 read-only predicate/ACL evidence probe on the disposable DB.
- **D6:** Authorize (separately) the O12 implementation migration and associated CI/test changes.
- **D7:** Confirm that no `alembic_version` change is required (recommended) or authorize a corrective migration if later evidence contradicts this package.

---

## 8. Statement of no implementation

No database modification, migration, role/grant change, function or ownership change, RLS change, application or test change, production access, commit, push or deployment was performed. G2 is not closed; CF-SEC-1-C remains PARTIAL / IN REVIEW. ANCHOR-2 approval and ANCHOR-1 Option D selection are unchanged. No additional authorization is inferred.
