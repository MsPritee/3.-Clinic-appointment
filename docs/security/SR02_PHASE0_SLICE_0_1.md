# SR-02 Phase 0, Slice 0.1 — Audit and Platform Access Cleanup (SR-02a + R14)

**Status:** **IMPLEMENTED** and **VERIFIED** on the disposable database only.
**Date:** 2026-10-31
**Authorisation:** project owner approved Phase 0.1 only: narrow `audit_isolation`, remove
`platform_admin_read_self`, and revoke `SELECT` on `platform_admins` from `clinicflow_app`.
**Review record:** `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` §3.4.2,
`docs/security/STAGE4_SECURITY_REMEDIATION.md` §14.
**Gate:** G2 remains **`PARTIAL`**.

---

## 1. Scope and authorisation

| Authorised (this slice) | Not authorised / not done |
|---|---|
| Make `audit_isolation` clinic-only (`USING` + `WITH CHECK`) | Phase 0.2 platform credential split |
| Drop `platform_admin_read_self` | Phase 0.3 auth-role split |
| `REVOKE SELECT ON platform_admins FROM clinicflow_app` | Phase 0.5 guard-GUC removal |
| One reversible Alembic migration | Phase 0.6 auth-session DML revocation |
| Focused tests and disposable-DB verification | Phase 0.7/0.8, Phase 1 trusted context |
| Tracker + this record | Any other policy, grant, role, function, ownership change |

Slice 0A (`b1d4f6a90c72`) is preserved as the parent revision and was not downgraded as part of the
implemented change. The runtime login role remains hardened throughout.

---

## 2. Environment

| Item | Value |
|---|---|
| Container | `clinicflow-rls-test` (`postgres:16`), host `127.0.0.1:55432` → container `5432` |
| Database | `clinicflow_rls_test` |
| Admin / migration login | `clinicflow_test_admin` (SUPERUSER, test-only) |
| Runtime login | `clinicflow_rls_runtime` |
| Policy role | `clinicflow_app` (NOLOGIN) |
| Definer | `clinicflow_definer` (NOLOGIN, BYPASSRLS) |
| Host `5432` | **Not used for implementation or verification.** One accidental read-only `alembic current` was run without the test environment variables; it used `backend/.env` (`localhost:5432/clinicflow`) and only read `alembic_version` (reported `a6fc060e752a`). It performed no writes and no further command used 5432. `chalkmate-postgres` was not started or touched. |

Docker Desktop and the existing `clinicflow-rls-test` container were already running at the start of
this slice. All implementation and verification DB commands targeted `127.0.0.1:55432` only, with
the single read-only exception noted in the table above. No production or shared database was
accessed or modified.

---

## 3. Baseline (captured before any change)

**Alembic head:** `b1d4f6a90c72`. **Policies:** 30. **RLS tables:** 26. **Forced:** 0.
**Runtime role:** `SUPERUSER=false`, `CREATEROLE=false`, `CREATEDB=false`, `BYPASSRLS=false`.

### 3.1 Exact policy definitions before

`audit_isolation` on `public.audit_logs` (`FOR ALL`, `TO clinicflow_app`):

```text
USING (
  ((clinic_id = app.current_clinic_id()) AND (app.current_clinic_id() IS NOT NULL))
  OR (
    (actor_user_id = app.current_user_id())
    AND (app.current_user_id() IS NOT NULL)
    AND (EXISTS (
      SELECT 1 FROM platform_admins pa
      WHERE pa.user_id = app.current_user_id()
    ))
  )
)
WITH CHECK (
  (clinic_id = app.current_clinic_id())
  OR (
    (actor_user_id = app.current_user_id())
    AND (EXISTS (
      SELECT 1 FROM platform_admins pa
      WHERE pa.user_id = app.current_user_id()
    ))
  )
)
```

`platform_admin_read_self` on `public.platform_admins` (`FOR SELECT`, `TO clinicflow_app`):

```text
USING ((user_id = app.current_user_id()) AND (app.current_user_id() IS NOT NULL))
```

### 3.2 Effective privileges on `platform_admins` before

| Grantee | Privileges |
|---|---|
| `clinicflow_app` | `SELECT` only (`relacl: clinicflow_app=r/...`) |
| `clinicflow_test_admin` | full owner privileges (test-only SUPERUSER) |

RLS was enabled and **not** forced. `clinicflow_rls_runtime` held no direct table grant; it
inherited `clinicflow_app` through its membership.

### 3.3 Dependency inspection

| Question | Finding |
|---|---|
| Which policies reference `platform_admins`? | Only `audit_isolation` and `platform_admin_read_self` (catalog scan of `pg_policy`). |
| Does any other policy need caller `SELECT` on the table? | No. The `clinics` policy uses `clinic_memberships`, not `platform_admins` (the old test expectation was the pre-existing xfail). |
| Does the app select `platform_admins` directly? | No. Only `backend/app/cli.py` (admin-run seed TRUNCATE list) and the ORM model. |
| How does the app check platform-admin status? | `app.is_platform_admin()` (F11) and `app.assert_platform_admin()` (F12), both `SECURITY DEFINER` owned by `clinicflow_definer`; no caller table privilege needed. |
| Do legitimate audit writes need the removed branch? | No. Every `write_audit()` call site passes a non-null clinic id (`billing.py` ×2, `booking.py` ×6, `queue.py` ×1); F15 inserts as the definer with `p_clinic_id`. |
| Is there a runtime audit-log read endpoint? | No. `AuditLog` is write-only in application code. |

**Decision: implementing 0.1 requires no application-code change and does not break a legitimate
runtime path.**

---

## 4. Change implemented

**New migration:** `backend/alembic/versions/c2e8b47f1a63_sr02_phase0_01_audit_and_platform_cleanup.py`

| Field | Value |
|---|---|
| Revision | `c2e8b47f1a63` |
| Down revision | `b1d4f6a90c72` |
| Revision slug | `sr02_phase0_01_audit_and_platform_cleanup` |
| Head before | `b1d4f6a90c72` |
| Head after | `c2e8b47f1a63` |

Upgrade (executed text):

```sql
DROP POLICY IF EXISTS audit_isolation ON public.audit_logs;

CREATE POLICY audit_isolation ON public.audit_logs
    FOR ALL
    TO clinicflow_app
    USING (
        clinic_id = app.current_clinic_id()
        AND app.current_clinic_id() IS NOT NULL
    )
    WITH CHECK (
        clinic_id = app.current_clinic_id()
        AND app.current_clinic_id() IS NOT NULL
    );

REVOKE SELECT ON public.platform_admins FROM clinicflow_app;

DROP POLICY IF EXISTS platform_admin_read_self ON public.platform_admins;
```

The migration then fails loudly (`RuntimeError`) unless: `audit_isolation` exists and does not
reference `platform_admins`; `platform_admin_read_self` is absent; `clinicflow_app` has no `SELECT`
on `platform_admins`.

Downgrade restores **only** the two original policy texts (verbatim from `ec102d445fbc` and
`b4e7c2a91d38`) and `GRANT SELECT ON public.platform_admins TO clinicflow_app`. It does not touch
any other object.

---

## 5. Verification results

### 5.1 Upgrade — exact resulting state

| Check | Expected | Observed |
|---|---|---|
| Head | `c2e8b47f1a63` | `c2e8b47f1a63` |
| Policy count (measured) | 29 | **29** |
| `audit_isolation` `USING` | `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL` | exact |
| `audit_isolation` `WITH CHECK` | same clinic-only predicate | exact |
| `audit_isolation` references `platform_admins` | no | no |
| `platform_admins` policies | none | none |
| `clinicflow_app` privileges on `platform_admins` | none | none |
| `relacl` on `platform_admins` | only `clinicflow_test_admin` | only `clinicflow_test_admin` |
| `clinicflow_app` SELECT-grant count | 26 (was 27) | **26** (only `platform_admins` removed) |
| Other grant counts (DELETE/INSERT/UPDATE) | 19 / 25 / 24 | unchanged |
| RLS tables / forced | 26 / 0 | unchanged |
| Runtime role attributes | all false | all false |
| Runtime membership in `clinicflow_app` | `inherit_option=true` | unchanged |
| F11/F12 owner and definer flag | `clinicflow_definer`, `prosecdef=true` | unchanged |
| F11/F12 executable by runtime | true | true |

### 5.2 Behaviour under the real runtime login

| Scenario | Expected | Observed |
|---|---|---|
| Clinic-context audit write + read (`INSERT`/`SELECT` as owner) | allowed | allowed |
| Null-clinic audit write as clinic owner | RLS denial | RLS denial |
| Null-clinic audit write as platform admin | RLS denial (platform branch removed) | RLS denial |
| `SELECT ... FROM platform_admins` as platform admin | permission denied | permission denied (`42501`) |
| `SELECT ... FROM platform_admins` as clinic owner | permission denied | permission denied |
| `app.is_platform_admin()` for platform admin / owner | true / false | true / false |
| `app.assert_platform_admin()` for platform admin / owner | void / raise | void / raise |
| Sunrise tenant patient read | allowed | allowed |

Platform HTTP tests continue to pass: a platform admin can reach `/api/v1/platform/clinics` and
`/stats` (F13/F14/F15 are definer functions), and a non-admin is forbidden. No platform operation
gained direct table access.

### 5.3 Tests (sequential, one process at a time)

| Run | Result |
|---|---|
| Focused Phase 0.1: `tests/test_sr02_phase0_01.py` | **9 passed** |
| Related subset: `test_startup.py`, `test_rls_migration.py`, `test_authorization_escalation.py`, `test_stage4_functions.py`, `test_stage4_http.py`, `test_sr02_phase0_0a.py`, `test_sr02_phase0_01.py` | **116 passed, 1 xfailed in 47.41s** |
| Full suite (single process) | **227 passed, 49 skipped, 1 xfailed in 81.42s** |
| Ruff on changed Python files | **All checks passed** |

Previous full-suite baseline was `218 passed, 49 skipped, 1 xfailed`; this slice adds 9 focused
tests. Skips and the xfail are the pre-existing platform/worker/Stage 4b–4c set.

Focused coverage:

1. measured policy count is 29 and `audit_isolation` is clinic-only in both directions;
2. `platform_admins` has no policy and `clinicflow_app` has no `SELECT`;
3. direct `platform_admins` reads are denied even with a platform GUC;
4. legitimate clinic audit write/read works;
5. a null-clinic audit write fails closed for a clinic owner;
6. a null-clinic audit write fails closed for a platform admin (the old branch is gone);
7. F11/F12 still behave correctly;
8. slice 0A runtime-role hardening is intact;
9. tenant HTTP reads remain green.

Three tests that encoded the old deferred state were updated to the new intended state, and one
stale regression guard was corrected:

- `test_rls_migration.py::test_r14_is_deferred_and_self_read_remains` →
  `test_r14_and_audit_policy_are_clinic_only`;
- `test_authorization_escalation.py::test_platform_admins_is_read_self_only` →
  `test_platform_admins_has_no_app_policy_or_select`;
- `test_stage4_functions.py::test_platform_admin_read_self_only` →
  `test_platform_admins_direct_read_is_denied`;
- `test_rls_migration.py::test_audit_policy_uses_existing_column` no longer requires
  `actor_user_id` in the policy (the original defect it guards — a reference to the nonexistent
  `audit_logs.user_id` — is still asserted).

No application code was modified.

Note: the Stage 4a probe inside `test_stage4_functions.py` downgrades to `b4e7c2a91d38` and
re-upgrades to head. That round-trips this migration (restoring then re-hardening the original
policy/grant) and the 0A role attributes. The final state after every run was re-checked.

### 5.4 Final state after all runs (before the explicit downgrade check)

```text
head = c2e8b47f1a63
policies = 29
audit_isolation = clinic-only (USING == WITH CHECK)
platform_admin_read_self = absent
clinicflow_app --> platform_admins privilege = none
clinicflow_app table grants = DELETE 19 / INSERT 25 / SELECT 26 / UPDATE 24
runtime role: SUPER=false CREATEROLE=false CREATEDB=false BYPASSRLS=false
membership runtime --> clinicflow_app: inherit_option=true
rls_tables = 26, forced = 0
leftover probe roles/databases = 0
```

---

## 6. Downgrade verification

1. `alembic downgrade b1d4f6a90c72` ran **only** this revision
   (`c2e8b47f1a63 -> b1d4f6a90c72`); no unrelated migration was downgraded.
2. Observed after downgrade:
   - head `b1d4f6a90c72`, policy count **30**;
   - `audit_isolation` restored to the exact original `USING`/`WITH CHECK` text (including the
     self/platform branch and the original `WITH CHECK` null behaviour);
   - `platform_admin_read_self` restored exactly (`user_id = app.current_user_id() AND ...`);
   - `clinicflow_app` has `SELECT` on `platform_admins` again; SELECT-grant count **27**;
   - all other grant counts and the RLS flags unchanged;
   - runtime role still hardened (`SUPERUSER/CREATEROLE/CREATEDB/BYPASSRLS` all false).
3. `alembic upgrade head` was re-applied; `alembic current` reports `c2e8b47f1a63 (head)` and the
   hardened 0.1 state was re-verified.

Downgrade restores the platform UUID oracle and the platform audit branch. It is a **security
rollback** and should require a named approver, like the 0A downgrade.

---

## 7. Files changed

| File | Change |
|---|---|
| `backend/alembic/versions/c2e8b47f1a63_sr02_phase0_01_audit_and_platform_cleanup.py` | **New** — reversible 0.1 migration |
| `backend/tests/test_sr02_phase0_01.py` | **New** — 9 focused Phase 0.1 tests |
| `backend/tests/test_rls_migration.py` | Updated two stale assertions to the approved 0.1 state |
| `backend/tests/test_authorization_escalation.py` | Updated the `platform_admins` policy assertion |
| `backend/tests/test_stage4_functions.py` | Replaced the read-self test with a fail-closed denial test |
| `docs/security/SR02_PHASE0_SLICE_0_1.md` | **New** — this record |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Status summary and new §14 |

No application code, configuration, DSN, route, or unrelated migration changed.

---

## 8. Confirmation that no other security boundary changed

- All other 29 policies: **untouched** (the only deleted/recreated policy is `audit_isolation`;
  the only dropped policy is `platform_admin_read_self`).
- `platform_admins`: only the `clinicflow_app` `SELECT` grant was revoked; the table, RLS flag,
  owner, constraints, and admin privileges are unchanged.
- F1 and F11–F15 definitions, ownership, and grants: **untouched**.
- `auth_sessions` / `auth_tokens` grants: **untouched**.
- Guard trigger and `app.allow_user_security_update`: **untouched**.
- RLS-enabled tables and `FORCE RLS`: **untouched** (26 / 0).
- Roles, memberships, `rolinherit`, schema/database privileges, ownership: **untouched**.
- Slice 0A runtime-role attributes (revision `b1d4f6a90c72`): **preserved**.
- No production or shared database was accessed or modified. All implementation and verification
  work used `127.0.0.1:55432`; one accidental read-only `alembic current` connected to the local
  dev DSN on `localhost:5432` and only read `alembic_version` (no writes).
- No commit, push, or deployment.

---

## 9. Residual risks

1. **Tenant-context forgery is not fixed.** A runtime SQL caller can still set
   `app.current_clinic_id` and read that clinic's audit rows. The clinic-only policy preserves
   clinic isolation; it does not authenticate the caller's clinic. This remains a **Phase 1**
   objective (trusted context).
2. **Downgrade re-opens the oracle.** Restoring `SELECT` and the self policy lets a runtime caller
   probe platform-admin membership again. Treat downgrade as a security event.
3. **Platform role is still the runtime role.** Until 0.2, platform routes execute with
   `clinicflow_app` privileges and rely on definer functions; this slice does not split
   credentials.
4. **Audit read paths are untested at the HTTP layer because none exist.** If one is added later,
   it will be clinic-scoped by the new policy.
5. **Stage 4a probe round-trips this migration.** It temporarily restores the old policy/grant while
   downgraded, then re-hardens on re-upgrade; the harness checks the final state.

**G2 remains `PARTIAL`.** Phase 0.1 removes a caller-side platform UUID oracle and the platform
audit branch; it does not make the database an authorization boundary for tenant identity.

---

## 10. Is Phase 0.1 safe to approve?

**Yes, with the same two conditions as 0A:**

1. Treat any downgrade as a security event: it restores `SELECT ON platform_admins` and the
   `platform_admin_read_self` policy.
2. Do not overstate the result: tenant-context forgery still works until Phase 1, so G2 remains
   `PARTIAL` and Phase 0 items 0.2–0.3 and 0.5–0.8 still require separate approval.

**Phase 0.1: complete and safe to approve. Stopping before Phase 0.2 as instructed.**
