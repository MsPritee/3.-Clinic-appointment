# B-5 Post-Implementation — Regression Failure Investigation

**Mode: STRICTLY READ-ONLY.** No code, test, migration, database state, Git state or
existing documentation was modified. No tests were re-run and no migrations were
executed: the test suite's autouse fixture recreates and re-migrates the database,
which this task forbids. Evidence is therefore source, migration, report and
read-only live-catalog based. Where a traceback/SQLSTATE could not be captured
without running tests, that limitation is stated explicitly rather than guessed.

## 1. Verification and scope

| Item | Verified value |
|---|---|
| Repository | `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1` |
| Branch / HEAD | `main` / `6bb269f89923868b0564595c143c7f6b0c731d8d` (unchanged) |
| Working tree | 60 dirty tracked, 181 untracked, no staged changes — preserved |
| Live Alembic head | **`b5c100000001`** (single head) |
| Disposable DB | `127.0.0.1:55432/clinicflow_rls_test`, PostgreSQL 16.15; port 5432 never contacted |

Migration graph verified programmatically: 31 revisions, one root (`a39c3680c0c7`),
one head (`b5c100000001`), no multi-child nodes, no dangling references. Tail:
`a23p → a23b → a23c → a22g10000001 → b5c100000001`. Note `a22g` (A2.2 Group 1) is a
**child of `a23c`** — revision IDs are not chronological; `down_revision` is authoritative.

---

## 2. Failure 1 — A2.3 migration-state test

**Test:** `backend/tests/test_a23b_nonce_cleanup.py::test_legacy_function_state_across_phase_a_and_b`

**Exact failing assertion (line 474):**
```python
original = _current_revision(admin_db)
assert original in {"a23b00000001", "a23c00000001"}
```
Traceback shape (from the B-5 regression run): `AssertionError` at line 474 —
`original` is `"b5c100000001"` because the fixture migrates the disposable DB to the
current head. The failure occurs **before** the `try:` at line 510, so no
downgrade/upgrade is attempted and the `finally` restoration (522-531) never runs.

**Why it expects a23b/a23c:** the test was created at head `a23c00000001` specifically
to verify the A2.3 B-3 migration states a23b (legacy function preserved) and a23c
(legacy retired) with catalog-level assertions. Evidence:
`A2.3_POST_PHASE_B_REGRESSION_ALIGNMENT_REPORT.md:25,92,120-121` (scope: head a23c;
test passed 1/1; final head a23c) and `A2.3_FORMAL_ACCEPTANCE_RECORD.md:44-45,70-71`.
B-5 then added `b5c100000001` on top (`B5_..._IMPLEMENTATION_REPORT.md:20-21,30,75-77,123-124`).

**Classification: stale test expectation, NOT a migration-graph defect.** The graph is
linear and single-head; the test's two-value whitelist is head-specific.

**Correct future expectation (not applied):** make the test head-agnostic — read
`original` without constraining it to two values, downgrade from whatever the current
head is to `a23b00000001` for Phase A assertions, upgrade to `a23c00000001` for Phase B
assertions, and restore `original` in `finally` (the existing restoration logic at
523-529 already handles arbitrary revisions). This is the follow-up named in
`B5_..._IMPLEMENTATION_REPORT.md:108`; it requires owner authorization.

---

## 3. Failures 2-10 — nine authorization-escalation failures

### Common mechanism (all nine)
All nine tests use `_set_context(db, user_id=...)`
(`test_authorization_escalation.py:50-60`), which only executes:
```sql
SELECT set_config('app.current_user_id', :value, true)
SELECT set_config('app.current_clinic_id', :value, true)
```
It creates **no** `app_private.request_context` row. The file's own stronger helper
`_establish_trusted_context()` (68-108) calls `app.auth_create_session(...)` and
`app.begin_request_context(...)`, and its docstring (71-75) states GUC-only setup
"cannot exercise" the trusted helpers. Every test that uses the ledger-backed helper
(lines 291-515) is **not** in the failure list.

Group 1 (`a22g10000001:49-70`) replaced the identity source in the `users` policies:
```sql
users_read_self : USING (id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL)
users_update_self : USING (...) WITH CHECK (...)  -- same trusted predicate
```
Live catalog at head `b5c100000001` confirms exactly these definitions.
`app.trusted_user_id()` (`f0a7c3b91e46:252-274`) reads only the ledger keyed by
`backend_pid`, `backend_start`, `kind='user'` and expiry — a GUC-only session returns
NULL. Therefore `id = NULL AND NULL IS NOT NULL` is false, RLS filters the row to
**zero rows**, and PostgreSQL reports success. The `BEFORE UPDATE` guard trigger
(`app.guard_user_security_columns`, current body `f7a1c9d2e480:107-148`) is row-level,
so with zero candidate rows it never fires — the expected `42501` is never raised.
This is the designed fail-closed semantics documented at
`A2.2_GROUP1_PRE_IMPLEMENTATION_GATE_REPORT.md:195-196`.

### Individual failures (exact source, expected SQLSTATE, root cause)

| # | Test (lines) | SQL / assertion | Expected SQLSTATE | Root cause | Classification |
|---|---|---|---|---|---|
| 2 | `TestSensitiveUserColumns::test_self_cannot_change_sensitive_user_columns[is_active = false]` (133-148, param 125) | `UPDATE users SET is_active = false WHERE id = :uid`; expects `DBAPIError`, `_sqlstate == "42501"` (145-147) | 42501 | RLS filters row → guard trigger at `f7a1c9d2e480:134-144` never runs | (a) outdated GUC setup + (b) expected Group 1 change |
| 3 | same param `is_verified = false` (126) | `UPDATE users SET is_verified = false …` | 42501 | same | (a)+(b) |
| 4 | same param `password_hash = 'not-a-real-hash'` (127) | `UPDATE users SET password_hash = …` | 42501 | same | (a)+(b) |
| 5 | same param `email = 'escalated@example.com'` (128) | `UPDATE users SET email = …` | 42501 | same | (a)+(b) |
| 6 | same param `last_login_at = now()` (129) | `UPDATE users SET last_login_at = now() …` | 42501 | same | (a)+(b) |
| 7 | same param `id = gen_random_uuid()` (130) | `UPDATE users SET id = gen_random_uuid() …` | 42501 | same | (a)+(b) |
| 8 | `test_self_can_update_profile_fields` (150-167) | `UPDATE users SET full_name=…, phone=… WHERE id=:uid RETURNING id`; `assert len(updated)==1` (166) | n/a (row count) | same filter → `RETURNING` yields 0 rows | (a)+(b) |
| 9 | `test_flagged_auth_update_is_denied` (169-184) | `with allow_user_security_updates(db): UPDATE users SET last_login_at = now() …`; expects 42501 (174,181-183) | 42501 | same filter; additionally the flag cannot authorize this runtime role because `f7a1c9d2e480:129-131` requires `session_user='clinicflow_auth'` | (a)+(b) |
| 10 | `TestStage2Catalog::test_security_update_flag_is_not_left_on` (635-652) | same flagged update inside `pytest.raises(DBAPIError)` (639); then `SELECT current_setting('app.allow_user_security_update', true)` (647-649) | 42501 (expected exception) | the outer `pytest.raises` fails first; the flag-reset assertion at 650-651 is never reached. `allow_user_security_updates` restores `'off'` in `finally` (`session.py:714-718`) and the GUC is transaction-local, so the invariant is untested, not violated | (a)+(b) |

**Evidence limitation:** exact SQLSTATE strings could not be captured from a fresh run
because running pytest executes migrations (forbidden). The expected SQLSTATE `42501`
is taken directly from the test source and the guard function body; the observed
failure mode (`DID NOT RAISE`, `0 == 1`) is taken from the B-5 regression output quoted
in `B5_..._IMPLEMENTATION_REPORT.md:100-116`.

### Classification against the four options
- **(a) outdated test setup — YES (all nine).** GUC-only `_set_context` no longer
  establishes an identity recognised by `users_update_self`.
- **(b) expected behavior change introduced by Group 1 — YES (all nine).** The cutover
  intentionally moved user-self authorization from a caller-settable GUC to the ledger.
- **(c) genuine authorization regression — NO.** In every case the protected write is
  denied by RLS with zero rows affected — stricter than the old trigger-only denial.
  Sensitive columns remain protected; the only change is *which layer* denies.
- **(d) interaction introduced by B-5 — NO.** Migration `b5c100000001` contains only
  two `CREATE OR REPLACE FUNCTION` statements, two `ALTER FUNCTION ... OWNER`, two
  `REVOKE ... FROM PUBLIC` and two `GRANT EXECUTE` statements for the new clinic
  helpers. No policy, trigger, `users` table, `trusted_user_id()` or other grant is
  touched (migration lines 34-94; docstring 15-16). Ruled out by construction.

---

## 4. Baseline comparison (reports only; no DB state recreated)

| Stage | Head | Evidence for `test_authorization_escalation.py` |
|---|---|---|
| Before Group 1 | `b4e7c2a91d38` | `STAGE2_SELF_ESCALATION_AUDIT.md:192-195` — 25 passed |
| Before Group 1 | `a23p00000001` | `A2.3_FULL_TRUSTED_CONTEXT_LIFECYCLE_COMPLETION.md:347,359` — 105 passed batch; `A2.3_B3_B6_OWNER_DECISION_IMPLEMENTATION_REPORT.md:211,220` — 27 passed, exit 0 |
| Before Group 1 | `a23b00000001` | `A2.3_B3_CALLER_BOUND_CLEANUP_IMPLEMENTATION_REPORT.md:143,149` — 142 passed, 2 unrelated known failures |
| Group 1 cutover | `a22g10000001` | `a22g...py:7-21,49-70` flipped the four policies; gate report `A2.2_GROUP1_PRE_IMPLEMENTATION_GATE_REPORT.md:262-283` did **not** run this suite and did **not** predict its breakage |
| After B-5 | `b5c100000001` | `B5_..._IMPLEMENTATION_REPORT.md:92-98` — 123 passed / 10 failed of 133; clean isolation run 96 passed, exit 0 |

The nine failures first appear after `a22g10000001`, exactly where the policy predicate
changed. No baseline evidence attributes them to B-5. A separate, older order-dependent
fragility of the file's local helper is documented at
`A2.3_B3_B6_OWNER_DECISION_IMPLEMENTATION_REPORT.md:222-234` — a different issue from
these nine.

---

## 5. Genuine security risks

- **No A2.3/B-5 authorization regression found.** B-5's two helpers are backend-bound,
  kind-gated, unexpired and fail closed; their catalog security properties were
  verified at implementation. The nine failures are test-setup debt, not weakened
  controls.
- **The Group 1 change is security-positive**: caller-settable GUCs can no longer
  authorize user-self access (`A2.2_GROUP1_PRE_IMPLEMENTATION_GATE_REPORT.md:195-196`).
- **Process risk:** because these tests no longer exercise the intended guard-trigger
  denial path, a future regression in `app.guard_user_security_columns()` could go
  unnoticed until the tests are updated. This is a coverage gap, not a current
  vulnerability.
- The known unrelated failures (FORCE RLS gap, policy-count history, platform DSN
  401/503, four log-redaction failures, n7i ordering) are unchanged and not classified
  here as B-5 issues.

---

## 6. Decisions

- **Can B-5 be accepted independently? YES.** All nine required B-5 tests passed
  (9/9), the migration upgraded/downgraded/re-upgraded cleanly, catalog security
  properties are exact, and none of the 10 failures is attributable to B-5. B-5 may be
  accepted on its own evidence, with the stale A2.3 test noted as a separate follow-up.
- **Is A2.2 Group 2 safe to begin? NOT YET — with a specific prerequisite.** Group 2
  policy cutover is not authorized by this task in any case. Additionally, the
  `test_authorization_escalation.py` suite no longer validates the user-self denial
  path; before Group 2, those nine tests should be updated to use the ledger-backed
  `_establish_trusted_context()` setup (or an equivalent real-context helper) and
  re-verified, and the A2.3 migration-state test should be made head-agnostic. Both are
  test-only changes requiring owner authorization. No policy or function change is
  implied.

**Stop after this investigation. No fixes or implementation authorized.**
