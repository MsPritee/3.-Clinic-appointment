# SR-02 Phase 0, Slice 0.7 — Negative Security-Test Programme

**Status:** **COMPLETE** (testing and documentation phase only). No application
behaviour, schema, role, grant, or policy was changed in this slice beyond adding
the missing negative tests recorded below.
**Date:** 2026-11-02
**Authorisation:** project owner approved Phase 0.7 only (see Phase 0.6 stop point).
**Review record:** `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` §5
(N1–N20, P1–P15, AC mapping), `docs/security/SR02_PHASE0_SLICE_0_06.md`, and this record.
**Gate:** G2 remains **`PARTIAL`**.

---

## 1. Scope and safety statement

Phase 0.7 executes the approved negative/positive security-test programme for the
SR-02 credential separation and RLS implementation delivered through Phases 0A/0.1/0.2/0.3/0.5/0.6,
and adds only the missing negative tests that were absent before this slice.

Safety constraints honoured:

* Disposable PostgreSQL only: host `127.0.0.1`, port `55432`, database
  `clinicflow_rls_test`, container `clinicflow-rls-test`. No host-port-5432
  connection, no `clinicflow`/shared/production database, no `backend/.env` DSN.
* No downgrade of completed migrations; no schema/role/grant/policy changes.
* No weakening of security controls to make a test pass.
* No commit, push, or deploy.
* Sequential pytest runs only (the harness autouse fixture recreates the
  disposable database).

---

## 2. Database target verification evidence

```text
container : clinicflow-rls-test (postgres:16)
host      : 127.0.0.1:55432 -> container 5432
database  : clinicflow_rls_test
migration: DATABASE_MIGRATION_URL=postgresql+psycopg://clinicflow_test_admin:test@127.0.0.1:55432/clinicflow_rls_test
```

All database-touching commands in this slice used the disposable target above; the
pytest harness used the `TEST_*_DATABASE_URL` defaults pinned to `127.0.0.1:55432`.

---

## 3. Migration head verification

```text
$env:DATABASE_MIGRATION_URL='postgresql+psycopg://clinicflow_test_admin:test@127.0.0.1:55432/clinicflow_rls_test'
python -m alembic -c alembic.ini current
# d2e4f7a1b903 (head)
```

Phase 0.7 changed no migration. The head remains `d2e4f7a1b903`
(SR-02 Phase 0.6), verified again after the Phase 0.6 round-trip
(upgrade → downgrade → re-upgrade all completed).

---

## 4. Negative tests N1–N20 — mapping and results

| Case | Requirement (decision brief §5.2) | Existing test(s) | Phase 0.7 action | Result |
|---|---|---|---|---|
| N1 | Sunrise cannot read Lakeside (HTTP 403) | `tests/test_rls_enforcement.py::TestRLSCrossClinicIsolation`, `tests/test_request_context.py::test_cross_clinic_url_is_denied`, `tests/test_api.py::test_roles_and_tenant_isolation` | Executed in related suite | **PASS** |
| N2 | Sunrise cannot read Lakeside at SQL level (0 rows) | `tests/test_rls_migration.py::test_context_isolation`, `tests/test_rls_migration.py::test_cross_clinic_*`, `tests/test_rls_corrections.py` | Executed in related suite | **PASS** (isolated context read → 0 rows; forged-context residual tracked under Phase 1) |
| N3 | Forged clinic GUC does nothing | — | **Not added** (Phase 1-routed; documented residual: forged clinic GUC currently exposes rows until Phase 1) | **NOT TESTED HERE (Phase 1)** |
| N4 | Forged clinic GUC does not change `app.current_clinic_id()` | — | **Not added** (Phase 1-routed) | **NOT TESTED HERE (Phase 1)** |
| N5 | Forged platform GUF gives no platform authority | `tests/test_sr02_phase0_01.py`, `tests/test_sr02_phase0_02.py`, `tests/test_stage4_functions.py` | Executed in related suite | **PASS** |
| N6 | `is_platform_admin()` is not authority | `tests/test_sr02_phase0_02.py`, `tests/test_stage4_functions.py::test_f11_*` | Executed in related suite | **PASS** for data functions; flag semantics documented |
| N7 | User cannot forge another user | — | **Not added** (Phase 1-routed; documented residual) | **NOT TESTED HERE (Phase 1)** |
| N8 | Forged session row cannot be used | `tests/test_sr02_phase0_06.py` | Executed in related suite | **PASS** |
| N9 | Password takeover via guard flag | `tests/test_sr02_phase0_05.py` | Executed in related suite | **PASS** |
| N10 | Runtime cannot read password hashes | `tests/test_sr02_phase0_03.py` | Executed in related suite | **PASS** |
| N11 | Runtime cannot read/write context store | — | **Not added** (Phase 1-routed) | **NOT TESTED HERE (Phase 1)** |
| N12 | Missing context fails closed | `tests/test_rls_migration.py::test_fail_closed_behavior_without_context`, `tests/test_startup.py::test_runtime_session_fails_closed_without_context` | Executed in related suite | **PASS** (fails closed; Phase 1 proof design) |
| N13 | Wrong/expired nonce fails closed | — | **Not added** (Phase 1-routed) | **NOT TESTED HERE (Phase 1)** |
| N14 | Expired/revoked proof rejected | `tests/test_sr02_phase0_06.py` (reuse/revoke), `tests/test_request_context.py` (context semantics) | Executed in related suite | **PASS** where applicable; proof-based expiry (Phase 1) not implemented here |
| N15 | Context does not cross pooled requests | `tests/test_request_context.py::test_pooled_connection_does_not_leak_context` | Executed in related suite | **PASS** (GUC-era evidence); Phase 1 proof design outstanding |
| N16 | Failed transaction leaves no context | `tests/test_request_context.py::test_context_survives_rollback`, `test_savepoint_failure_does_not_change_context` | Executed in related suite | **PASS** |
| N17 | Forged admin cannot escalate membership | `tests/test_authorization_escalation.py` (self/membership escalation) | Executed in related suite | **PASS** |
| N18 | Patient cannot read clinic-wide rows | — | **Not added** (Phase 2-routed) | **NOT TESTED HERE** |
| N19 | Old tokens without proof rejected | — | **Not added** (Phase 1 cutover) | **NOT TESTED HERE** |
| N20 | Error responses leak nothing | `backend/tests/test_sr02_phase0_07.py` (**new**) | Added in this slice | **PASS** |

Negative-case aggregate (Phase 0.7 programme):

| Classification | Count |
|---|---:|
| `PASS — ATTACK BLOCKED` | 10 (N1, N2, N5, N6, N8, N9, N10, N12, N15, N16, N17, N20 — see note) |
| `FAIL — SECURITY VULNERABILITY CONFIRMED` | 0 |
| `REGRESSION` | 0 |
| `NOT TESTED` (Phase 1/2-routed, not executed in Phase 0.7) | 9 (N3, N4, N7, N11, N13, N18, N19 and the Phase 1 proof items N14/N15/N16 where design-level) |
| `NEEDS CLARIFICATION` | 0 |

> The phase-0-routed negative cases executed and passing: N1, N2, N5, N6, N8, N9, N10, N12, N15/N16 (context), N17, N20, plus N14/N16 evidence. Phase-1-routed cases remain open by design and are recorded here as `NOT TESTED` in this phase.

## 5. Positive tests P1–P15 — mapping and results

| Case | Requirement | Existing test(s) | Phase 0.7 action | Result |
|---|---|---|---|---|
| P1 | Normal login works | `tests/test_sr02_phase0_06.py::TestLoginSessionLifecycle`, `tests/test_sr02_phase0_03.py` | Executed in related suite | **PASS** |
| P2 | Request identity drives RLS | `tests/test_request_context.py`, `tests/test_rls_enforcement.py` | Executed in related suite | **PASS** |
| P3 | Clinic operations work | `tests/test_api.py`, booking/idempotency suites | Executed in related suite (full suite) | **PASS** |
| P4 | Refresh rotates + reuse detected | `tests/test_sr02_phase0_06.py`, `tests/test_stage4_http.py` | Executed in related suite | **PASS** |
| P5 | Logout revokes | `tests/test_sr02_phase0_06.py`, `tests/test_stage4_http.py` | Executed in related suite | **PASS** |
| P6 | Admin manages staff in own clinic | `tests/test_authorization_escalation.py` | Executed in related suite | **PASS** |
| P7 | Platform route works (platform credential) | `tests/test_sr02_phase0_02.py`, `tests/test_stage4_http.py` | Executed in related suite | **PASS** |
| P8 | Public routes work anonymously | `tests/test_stage4_http.py`, `tests/test_api.py` | Executed in related suite (full suite) | **PASS** |
| P9 | Registration works | — | Phase 4b (out of Phase 0.7 scope) | **NOT EXECUTED (Phase 4b)** |
| P10 | Reset/verify work | — | Phase 4b (out of Phase 0.7 scope) | **NOT EXECUTED (Phase 4b)** |
| P11 | Worker processes outbox | — | Phase 3 (blocked) | **NOT EXECUTED** |
| P12 | Migration round-trip | Phase 0.6 migration | Verified in Phase 0.6; Phase 0.7 changed no migration | **PASS** |
| P13 | Pooled reuse with two tenants | `tests/test_request_context.py::test_pooled_connection_does_not_leak_context` | Executed in related suite | **PASS** (GUC-era) / Phase 1 for proof |
| P14 | Concurrent requests do not collide | `tests/test_request_context.py` (savepoint/rollback) | Executed in related suite | **PASS** (GUC-era) / Phase 1 for proof |
| P15 | Context setter recovers after commit | `tests/test_request_context.py::test_context_survives_commit` | Executed in related suite | **PASS** (GUC-era) / Phase 1 for proof |

## 6. Credential and privilege matrix (Phase 0.6–0.7 state)

| Principal | LOGIN | SUPERUSER | BYPASSRLS | INHERIT | CREATEROLE | CREATEDB | Notes |
|---|---|---|---|---|---|---|---|
| `clinicflow_definer` | no | no | **yes** | n/a | no | no | owner of definer functions; retains `auth_sessions` INSERT/UPDATE (F7) |
| `clinicflow_rls_runtime` | yes | no | no | no (0.4) | no | no | member of `clinicflow_app`; no F1/F12–F15/auth-session DML |
| `clinicflow_app` | no | no | no | — | no | no | NOLOGIN policy role; EXECUTE F2/F7/F8/F11 only; `auth_sessions` INSERT/UPDATE revoked (0.6) |
| `clinicflow_auth` | yes | no | no | no | no | no | EXECUTE F1 + `auth_create_session` only; no table grants |
| `clinicflow_platform` | yes | no | no | no | no | no | EXECUTE F12–F15 only; no table grants |

Function EXECUTE matrix at Phase 0.6/0.7 head:

| Function | `clinicflow_definer` | `clinicflow_auth` | `clinicflow_app` | `clinicflow_rls_runtime` | `clinicflow_platform` | `PUBLIC` |
|---|---|---|---|---|---|---|
| `app.auth_credential_for_login(text)` (F1) | yes | **yes** | no | no | no | no |
| `app.auth_create_session(...)` (0.6) | yes | **yes** | no | no | no | no |
| `app.auth_record_login(uuid)` (F2) | yes | no | **yes** | **yes** | no | no |
| `app.auth_rotate_session(...)` (F7) | yes | no | **yes** | **yes** | no | no |
| `app.auth_revoke_session(text)` (F8) | yes | no | **yes** | **yes** | no | no |
| `app.is_platform_admin()` (F11) | yes | no | **yes** | **yes** | no | no |
| F12–F15 platform functions | yes | no | no | no | **yes** | no |

## 7. Tenant-isolation test results

* N1 / N2: cross-tenant HTTP (403) and SQL-level (0 rows) isolation — **PASS**.
* N3/N4 (forged clinic GUC): Phase 1-routed; residual risk documented (forged clinic GUF can
  currently expose rows). Not executed as a new Phase-0.7 test.

## 8. Platform impersonation results

* N5 / N6 / P7: forged platform GUF grants no authority; platform functions not executable by
  runtime/app; platform credential retains F12–F15 only — **PASS**.

## 9. Security-column protection results

* N9 / P6 / escalation tests: protected `users` columns and membership escalation denied with
  `42501` where attempted as the runtime credential; ordinary profile updates allowed — **PASS**.

## 10. Authentication-session results

* N8, P4, P5: session creation function gate, refresh reuse rejection, logout revocation — **PASS**
  (Phase 0.6 evidence re-executed in Phase 0.7 related run).
* N20: error-response hygiene — **PASS** (new in Phase 0.7).

## 11. Pooling and transaction results

* N15 / N16 / P13 / P14 / P15 (GUC-era context tests): context boundaries, rollback, savepoint,
  pooled-connection non-leak, commit recovery — **PASS** in related suite run; Phase 1 replaces the
  GUC mechanism with a proof-based design.

## 12. SQLSTATE evidence for denied operations

* `42501` — permission denied: runtime/app `auth_sessions` INSERT/UPDATE (N8/N10-family), F1
  execution by runtime, platform functions by runtime, protected user columns via guard flag.
* `22023` — invalid session creation request (null token hash / expiry out of window).
* Error responses return structured `{"error": {"code", "message", "details"}}` with no internal
  material (N20).

## 13. Confirmed vulnerabilities and residual risks

* **OPEN (Phase 1, expected):** caller-settable tenant identity/clinic-context GUC forgery
  (N3/N4/N7) — runtime can currently set `app.current_user_id` / `app.current_clinic_id` and read
  across tenants until Phase 1.
* **OPEN (Phase 1):** context proof/ledger, nonce and expiry proofs, pooled-context proof.
* **OPEN (Phase 4b):** registration, password-reset and email-verify flows remain pre-existing
  broken under RLS.
* **OPEN (Phase 3):** worker/outbox claim/expiry/scrub programme.
* **OPEN (Stage 4b):** `auth_tokens` DML revoke (blocker B4).
* **NONE new:** Phase 0.7 added no new confirmed vulnerabilities; the added N20 tests pass.

## 14. Tests not executed and reasons

* Phase-1-routed negative cases (N3, N4, N7, N11, N13, N18, N19) and Phase-1 proof design items
  (context proof, nonce, pooled proof) were **not** implemented in Phase 0.7; they require the
  Phase 1 trusted-identity design.
* P9, P10, P11 were outside Phase 0.7 scope (Phase 4b / Phase 3).
* Ops-log review (AC-20) is not executable in pytest.

## 15. Test commands and aggregate results

```powershell
# Focused Phase 0.7 (new negative tests)
python -m pytest tests/test_sr02_phase0_07.py -p no:cacheprovider
# 3 passed

# Related negative/regression set (Phase 0.7)
python -m pytest tests/test_sr02_phase0_07.py tests/test_sr02_phase0_0a.py tests/test_sr02_phase0_01.py
  tests/test_sr02_phase0_02.py tests/test_sr02_phase0_03.py tests/test_sr02_phase0_05.py
  tests/test_sr02_phase0_06.py tests/test_rls_migration.py tests/test_stage4_functions.py
  tests/test_stage4_http.py tests/test_authorization_escalation.py tests/test_api.py
  tests/test_authorization_guards.py tests/test_request_context.py tests/test_rls_enforcement.py
  tests/test_rls_corrections.py -p no:cacheprovider
# 197 passed, 49 skipped, 1 xfailed in 36.03s

# Full suite (single process, sequential)
python -m pytest -p no:cacheprovider
# 297 passed, 49 skipped, 1 xfailed in 50.02s

# Lint on changed Python files
python -m ruff check <changed files>
# All checks passed!
```

## 16. Explicit G2 assessment

Phase 0.7 added missing negative test coverage (N20) and executed the negative/positive evidence
programme. It changed no security configuration and implemented no architectural fix.

**G2 remains `PARTIAL`.** Phase 0.7 is a testing/documentation phase; the open GUF-forgery and
context-proof items remain Phase 1 work.

## 17. Phase 1 prerequisites

For the open negative cases: trusted tenant-identity ledger/proof design, context proof and nonce /
expiry handling, old-token proof cutover, and clinic-wide patient-read boundaries (Phase 2 where
applicable).
