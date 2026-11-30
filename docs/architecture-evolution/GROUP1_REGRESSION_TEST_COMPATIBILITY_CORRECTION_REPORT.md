# Group 1 Regression Test Compatibility Correction — Report

**Scope: TEST-ONLY. No application source, SQL function, migration, policy, role,
grant or privilege was changed.**

## 1. Git state

| Item | Before | After |
|---|---|---|
| Repository | `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1` | same |
| Branch / HEAD | `main` / `6bb269f89923868b0564595c143c7f6b0c731d8d` | unchanged |
| Dirty tracked / untracked / staged | 60 / 182 / none | 60 / 183 / none (+this report) |

No Git history operation, deployment, restart or production access.

## 2. Files modified (test-only)

| File | Correction |
|---|---|
| `backend/tests/test_authorization_escalation.py` | Nine failing tests now use the existing ledger-backed `_establish_trusted_context()` helper instead of GUC-only `_set_context()`: the six `test_self_cannot_change_sensitive_user_columns` parametrizations, `test_self_can_update_profile_fields`, `test_flagged_auth_update_is_denied`, and `test_security_update_flag_is_not_left_on`. Added the `auth_db` fixture parameter where required, cleanup via `_cleanup_session(admin_db, sid)` in `finally`, and rollback before/after assertions. All original security assertions and expected SQLSTATE `42501` remain unchanged. |
| `backend/tests/test_a23b_nonce_cleanup.py` | `test_legacy_function_state_across_phase_a_and_b` no longer whitelists `a23b/a23c`: it derives the current revision from `alembic_version`, downgrades to `a23b00000001` for the Phase A catalog assertions, upgrades to `a23c00000001` for the Phase B assertions, and restores the original revision in `finally` (including on assertion failure). All catalog assertions preserved. |
| `docs/architecture-evolution/GROUP1_REGRESSION_TEST_COMPATIBILITY_CORRECTION_REPORT.md` | New — this report. |

No production code, migration, function or policy was touched. `_set_context()` remains
in place for tests that legitimately exercise forged-GUC negatives.

## 3. Why the corrections are valid

- `users_read_self` / `users_update_self` at head `b5c100000001` use
  `app.trusted_user_id()` (`a22g10000001:49-70`), which reads the ledger, not the
  caller-settable GUC. GUC-only setup made RLS filter the row to zero, so the row-level
  guard trigger never fired. Using `_establish_trusted_context()` creates a real
  `auth_sessions` row and a `kind='user'` ledger row via `app.begin_request_context`,
  so the tests now genuinely exercise both the policy and the trigger.
- The migration-state test previously asserted a two-value head whitelist that became
  stale when B-5 added `b5c100000001`. Deriving the head from the catalog and
  transitioning explicitly preserves both Phase A/Phase B catalog checks for any
  starting head.

## 4. Verification (disposable DB `127.0.0.1:55432/clinicflow_rls_test`, PG 16.15)

| Command | Result |
|---|---|
| `python -m py_compile tests\test_authorization_escalation.py tests\test_a23b_nonce_cleanup.py` | exit **0** |
| `python -m ruff check` (same two files) | `All checks passed!`, exit **0** |
| `python -u -m pytest tests/test_authorization_escalation.py::TestSensitiveUserColumns tests/test_authorization_escalation.py::TestStage2Catalog::test_security_update_flag_is_not_left_on tests/test_a23b_nonce_cleanup.py::test_legacy_function_state_across_phase_a_and_b -v --tb=short -rf` | **12 passed in 13.96 s**, exit **0** |
| Full 133-test authorized regression set (B-5, A2.1 identity/auth, A2.2 Group 1, A2.0 primitives, n7i, A2.3 lifecycle incl. B-3, authorization escalation, Req9) | **133 passed**, exit **0** (38 s), no failures/skips/xfails |

Post-run catalog check: Alembic head **`b5c100000001`** restored; legacy
`end_session_contexts` ABSENT; B-5 helpers present — confirming the migration-state
test's `finally` restoration worked from original head `b5c100000001`.

## 5. Final state and exclusions

Final DB head: `b5c100000001`; final Git: `main`, HEAD `6bb269f`, 60 dirty tracked,
183 untracked, no staged changes. A2.2 Group 2 and B-2 were not started; no production,
deployment or Git-history operation occurred. No test was skipped, xfailed or weakened.
