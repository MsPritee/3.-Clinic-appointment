# B-5 — Trusted Clinic-Staff Identity Implementation Report

**Status: B-5 IMPLEMENTED AND VERIFIED (9/9 required tests). Deviations recorded in §6.**

## 1. Git and repository state

| Item | Before | After |
|---|---|---|
| Repository | `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1` | same |
| Branch / HEAD | `main` / `6bb269f89923868b0564595c143c7f6b0c731d8d` | unchanged |
| Dirty tracked | 60 | 60 |
| Untracked | 179 | 181 (+ migration, test file and this report; concurrent-work counts also fluctuated) |
| Staged | none | none |

All pre-existing tracked and untracked changes preserved. No reset, stash, clean,
checkout, rebase, staging, commit or push. No production access, deployment or restart.

## 2. Preflight and migration graph

- Verified live Alembic head and source head: **`a22g10000001`** (single head), chain
  `a23p → a23b → a23c → a22g`. No B-5 migration existed before this task.
- Disposable DB positively identified: `127.0.0.1:55432/clinicflow_rls_test`,
  PostgreSQL 16.15; port 5432 never contacted.
- Corrected spec and addendum inspected; their preflight head matched the live head.

## 3. Files created

| File | Purpose |
|---|---|
| `backend/alembic/versions/b5c100000001_b5_trusted_clinic_staff_identity.py` | New additive migration, revision `b5c100000001`, parent **`a22g10000001`** (verified, not assumed). |
| `backend/tests/test_b5_trusted_clinic_staff_identity.py` | Nine real PostgreSQL/RLS-backed tests. |
| `docs/architecture-evolution/B5_TRUSTED_CLINIC_STAFF_IDENTITY_IMPLEMENTATION_REPORT.md` | This report. |

No existing source, test, function, policy or migration was modified.

## 4. Implemented functions and security properties

### `app.trusted_clinic_user_id()`
```sql
SELECT rc.user_id FROM app_private.request_context rc
WHERE rc.backend_pid = pg_backend_pid()
  AND rc.backend_start = pg_postmaster_start_time()
  AND rc.kind = 'clinic'
  AND rc.user_id IS NOT NULL AND rc.clinic_id IS NOT NULL
  AND rc.expires_at > now();
```
### `app.is_active_clinic_admin_for_clinic_context(p_clinic_id uuid)`
Returns true only when: `p_clinic_id IS NOT NULL`, `p_clinic_id =
app.trusted_staff_clinic_id()`, `cm.user_id = app.trusted_clinic_user_id()`,
`cm.clinic_id = p_clinic_id`, `cm.role = 'clinic_admin'`, `cm.status = 'active'`
(live SELECT), and `EXISTS (SELECT 1 FROM public.clinics c WHERE c.id = p_clinic_id
AND c.status = 'active')` (live clinic status, approved decision 2).

Both: `LANGUAGE sql STABLE SECURITY DEFINER`, `SET search_path = pg_catalog, public`,
schema-qualified object references, owner `clinicflow_definer`, PUBLIC revoked,
EXECUTE to `clinicflow_app` + `clinicflow_rls_runtime`.

Live catalog after upgrade:
```
proname                                    owner               definer path                         vol
trusted_clinic_user_id                     clinicflow_definer  t   {"search_path=pg_catalog, public"} s
is_active_clinic_admin_for_clinic_context  clinicflow_definer  t   {"search_path=pg_catalog, public"} s
ACL (both): clinicflow_definer, clinicflow_app, clinicflow_rls_runtime — EXECUTE; PUBLIC none
```
Negative `has_function_privilege` verified false for `clinicflow_auth`,
`clinicflow_platform`, `clinicflow_public`, `clinicflow_auth_worker`.

`app.trusted_user_id()` and `app.is_active_clinic_admin()` (owner
`clinicflow_test_admin`) are unchanged; Group 1 gating preserved.

## 5. Verification results

| Check | Command / detail | Result |
|---|---|---|
| Upgrade | `python -m alembic upgrade head` from `a22g10000001` | exit **0**; head `b5c100000001`; both functions present |
| Downgrade | `python -m alembic downgrade -1` | exit **0**; head `a22g10000001`; both B-5 functions **ABSENT**; `trusted_user_id()` and `end_request_contexts(...)` still present |
| Re-upgrade | `python -m alembic upgrade head` | exit **0**; head `b5c100000001` |
| Lint/compile | `py_compile` + `ruff check` on migration and test file | exit **0** / `All checks passed!` |
| Nine B-5 tests | `pytest tests/test_b5_trusted_clinic_staff_identity.py -v` | **9 passed in 9.37 s**, exit **0** |

### The nine required tests (all executed, all passed)
1. Cross-clinic denial — helper true for bound clinic, false for another; other clinic's patients 0 rows.
2. Revoked membership — live membership disabled → helper false on next statement; ledger identity unchanged.
3. Clinic deactivation — clinic suspended → helper false (live clinic-status check); context binding unchanged.
4. Expired proof — ledger `expires_at` pushed into the past (with `created_at` adjusted for the CHECK) → getters NULL, helper false.
5. Forged GUCs — `app.current_user_id`/`app.current_clinic_id` overwritten → `trusted_user_id()` NULL, clinic identity ledger-derived, helper still correct.
6. Backend switching — `engine.dispose()`, new PID, helper true, `trusted_clinic_user_id()` matches, exactly one clinic row on new backend.
7. Transaction boundaries / READ COMMITTED — concurrent committed revocation visible to the helper's next statement in the same transaction.
8. Platform escalation denial — under clinic context `trusted_user_id()` NULL and `is_platform_admin()` false.
9. Catalog security — owner, SECURITY DEFINER, pinned search_path, STABLE, PUBLIC revoked, exact grants, negative privilege assertions, existing helper owner unchanged.

### Regression set (133 tests collected)
Full authorized regression command (A2.1 identity, A2.1c auth, A2.2 Group 1, A2.0 primitives,
n7i, A2.3 lifecycle incl. B-3, authorization escalation, Req9): **123 passed, 10 failed**,
exit 1.

Clean isolation run (same set minus `test_authorization_escalation.py` and one stale A2.3
test deselected — no test file edited): **96 passed**, exit **0**.

## 6. Deviations, limitations and classification

1. **Stale A2.3 migration-state test (1 failure).**
   `test_a23b_nonce_cleanup.py::test_legacy_function_state_across_phase_a_and_b` asserts the
   current revision is `a23b00000001` or `a23c00000001`. The new B-5 head
   `b5c100000001` makes it fail at its `original` check. This is a head-compatibility
   issue caused by adding any migration, not a B-5 security defect. It was **not**
   modified or deselected in source; it was deselected only in the clean isolation run.
   **Follow-up requiring owner authorization:** make that test head-agnostic.
2. **Nine `test_authorization_escalation.py` failures — pre-existing, not B-5.**
   They assert user-sensitive-column protections and profile updates under GUC-only
   setup. The A2.2 Group 1 cutover (`a22g10000001:49-68`) changed `users_read_self`
   and `users_update_self` to `app.trusted_user_id()`, so those tests no longer
   establish the context their assertions assume. These tests passed at head `a23b`
   earlier in this workstream; B-5 only creates two functions and grants, so it cannot
   affect `users` triggers or policies. Classified as **pre-existing Group 1 test
   compatibility debt**, not a B-5 regression. No assertion was weakened or skipped.
3. READ COMMITTED snapshot semantics apply; revocation is statement-granular, not
   instantaneous (approved). Clinic deactivation is re-checked per helper statement
   (approved decision 2).
4. No A2.2 Group 2 policy cutover, B-2 worker change, Group 1 change, A2.3 lifecycle
   change, production operation or Git-history operation was performed.

**Final disposable DB head: `b5c100000001`** (single head; chain `a22g10000001 →
b5c100000001`). Final Git state: `main`, HEAD `6bb269f`, 60 dirty tracked, 180 untracked,
no staged changes.

**Stop after B-5 implementation and verification. Awaiting independent review; A2.2
Group 2 and B-2 not started.**
