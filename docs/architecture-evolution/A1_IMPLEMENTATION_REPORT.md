# A1.0 + A1.1 — Implementation and Evidence Report

**Scope authorised:** A1.0 (baseline/threat-model) and A1.1 (public database privilege boundary) only.
**Date:** 2026-11-19
**Status:** A1.1 database privilege foundation **implemented and DB-tested**; public HTTP route integration **not implemented** (belongs to A1.2, not authorised).

---

## 1. A1.0 — Baseline and threat-model confirmation

- Baseline documentation: `docs/architecture-evolution/A1.0_BASELINE_AND_THREAT_MODEL.md`.
- Git baseline: `main` / `6bb269f` / 145 dirty / 0 staged. All pre-existing work preserved.
- Disposable DB identity confirmed read-only before any write: `127.0.0.1:55432/clinicflow_rls_test`, PostgreSQL 16.15, roles `clinicflow_app`, `clinicflow_definer`, `clinicflow_rls_runtime`, **no `clinicflow_public`**. Port 5432 untouched.
- Architecture reconfirmed against source (public routes, shared `public_bookings.py`/`booking.py`, anonymous DB dependency, definer clinic resolution, GUC-based RLS, trusted getters unused, `begin_public_context` unused, production-only in-process rate limiting, always-503 readiness, context-free worker tick).
- **Baseline test run:** 11 suites (103 tests) on the disposable DB → **exit 0, 103 passed, 0 failed, 0 skipped, 0 errors** (12 pre-existing Starlette cookie deprecation warnings). Log: `%LOCALAPPDATA%\Temp\opencode\a10_baseline.log`.
- Threat boundaries for A1.1: anonymous client input, definer slug resolution, caller-settable GUC context (A2), idempotency/concurrency, abuse protection (A1.3), worker (deferred).
- A1.1 acceptance criteria were recorded in the A1.0 document before implementation. No existing test was weakened, skipped, xfailed or removed to obtain a passing result (one existing ACL assertion was **tightened**, see §8).

## 2. A1.1 — Changes implemented

1. **New Alembic migration** `a1c0d1000001_a1_public_role_privilege_boundary.py` (head; down_revision `f0a7c3b91e4c`):
   - creates `clinicflow_public` (LOGIN, `NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS`, no memberships; password from validated `DATABASE_PUBLIC_PASSWORD`, 16–128 URL-safe characters, never logged);
   - revokes all direct table/sequence/function privileges and CREATE on schemas, sets restrictive default privileges so future objects are not granted;
   - grants only `USAGE ON SCHEMA app` plus EXECUTE on `app.public_clinic_profile(text)`, `app.public_clinic_directory()` and the new `app.begin_public_session(text,text)`;
   - revokes built-in `PUBLIC` EXECUTE on `app.begin_public_context(uuid,text)` and `app.trusted_context_kind()`;
   - creates `app.begin_public_session(text,text)` — SECURITY DEFINER, owner `clinicflow_definer`, pinned `search_path=pg_catalog, public`, validates slug/nonce, resolves the active clinic through the existing definer `app.public_clinic_profile`, then calls `app.begin_public_context`; no dynamic SQL, all calls schema-qualified.
2. **Configuration:** `backend/app/core/config.py` gained `database_public_url` / `database_public_password` (no fallback to `database_url`); `backend/.env.example` documents the dedicated DSN.
3. **Test wiring:** `backend/tests/conftest.py` validates `TEST_PUBLIC_DATABASE_URL` with the same disposable-host/port/DB guard, asserts distinct role and password, and exports `DATABASE_PUBLIC_URL` / `DATABASE_PUBLIC_PASSWORD` for the migration and tests.
4. **New security tests:** `backend/tests/test_a1_public_privileges.py` (10 DB-backed tests).
5. **Existing test tightened:** `tests/test_n7i_a_request_context.py::test_public_does_not_have_unintended_execute` now asserts the two legacy functions are no longer executable by built-in PUBLIC (stronger assertion; see §8).

**Explicitly not implemented:** public HTTP routes remain on the runtime credential (A1.2), no RLS policy change (A2), no rate limits (A1.3), no readiness changes (A1.4), no worker changes (deferred), no tracking/payment work.

## 3. Exact files changed by this task

| File | Change |
|---|---|
| `backend/alembic/versions/a1c0d1000001_a1_public_role_privilege_boundary.py` | added migration |
| `backend/app/core/config.py` | added two public DSN/password settings |
| `backend/.env.example` | documented public DSN design |
| `backend/tests/conftest.py` | public DSN guard/env wiring |
| `backend/tests/test_a1_public_privileges.py` | added 10 A1.1 tests |
| `backend/tests/test_n7i_a_request_context.py` | tightened PUBLIC EXECUTE assertion (ACL only) |
| `docs/architecture-evolution/A1.0_BASELINE_AND_THREAT_MODEL.md` | added A1.0 record |
| `docs/architecture-evolution/backend-evolution/phase-1-public-booking/13_PHASE_1_FORMAL_ACCEPTANCE_RECORD.md` | owner-approved location-only evidence correction |
| `docs/architecture-evolution/A1_IMPLEMENTATION_REPORT.md` | this report |

No other file was touched by this task; all other dirty/untracked entries are pre-existing.

## 4. Database role and privilege evidence

Observed via read-only `psycopg` queries on `:55432` after migration:

| Check | Observed value |
|---|---|
| Role tuple (login, superuser, createdb, createrole, inherit, bypassrls) | `(True, False, False, False, False, False)` |
| Role memberships | `0` (cannot `SET ROLE` into runtime/definer; DB-tested) |
| SELECT on `appointments`, `patients`, `invoices`, `audit_logs`, `notification_outbox` | all `False` (plus INSERT/UPDATE/DELETE for 19 tables in tests) |
| EXECUTE `public_clinic_profile(text)` / `public_clinic_directory()` / `begin_public_session(text,text)` by `clinicflow_public` | `True / True / True` |
| EXECUTE `begin_public_context(uuid,text)` / `trusted_context_kind()` / `auth_credential_for_login(text)` by `clinicflow_public` | `False / False / False` |
| Built-in `PUBLIC` EXECUTE on the two legacy context functions | `False / False` |
| Wrapper metadata | owner `clinicflow_definer`, `SECURITY DEFINER=True`, `search_path=pg_catalog, public` |

The public wrapper resolves the tenant from the definer profile and writes a `kind='public'` ledger row; DB tests assert the returned id matches the server-resolved clinic and that the ledger row is committed and tenant-correct.

## 5. SECURITY DEFINER review

| Property | `app.begin_public_session(text,text)` |
|---|---|
| Owner | `clinicflow_definer` (NOLOGIN, NOINHERIT, BYPASSRLS, no memberships) |
| SECURITY DEFINER | Yes |
| Search path | pinned `pg_catalog, public`; all `app.*` calls schema-qualified |
| EXECUTE grants | only `clinicflow_public`; REVOKE from PUBLIC and all other roles |
| Input validation | non-empty slug ≤120 chars; nonce regex `^[A-Za-z0-9_-]{16,64}$`; invalid/unknown clinic → exception |
| Tenant resolution | exclusively via existing definer `app.public_clinic_profile(btrim(slug))` (active clinics only) |
| Accessible data | only the definer profile output and the existing public ledger context insert; no direct table DML |
| Cross-tenant abuse | slug is the only caller input; server resolves id through definer; no client UUID accepted; tests cover unknown slug and bad nonce |
| Escalation | no dynamic SQL; no SET ROLE; public role has no memberships and no direct grants |
| Tests | metadata, allowlist, permitted call, rejected inputs, ledger assertion (10 tests) |

Existing `begin_public_context` was reviewed, not rewritten: it validates an active clinic id and nonce, writes the ledger, but accepts a caller-supplied clinic id. It is therefore **not** an authority boundary on its own; the new wrapper supplies server-resolved input. Its built-in PUBLIC grant was revoked after dependency analysis (no application call sites; runtime grants retained).

## 6. Tests and observed results

| Command / suite | Result |
|---|---|
| `py_compile` (migration, config, conftest, new + modified tests) | PASS (exit 0) |
| `ruff check` (same files) | PASS — All checks passed! |
| `alembic heads` | `a1c0d1000001 (head)` |
| `pytest tests/test_a1_public_privileges.py` | **10 passed** (exit 0) |
| Baseline 11-suite regression (A1.0) | **103 passed** (exit 0) |
| A1.1 clean regression (new 10 + baseline 103) | **113 passed, 0 failed, 0 skipped, 0 errors** (exit 0) |
| Modified n7i ACL test (isolated) | **1 passed** |
| `pytest tests/test_n7i_a_request_context.py` (isolated) | 1 **pre-existing** failure (`search_path` expectation `pg_catalog, public, app_private` vs actual `pg_catalog, public` from earlier remediation) |
| Same file in combined order, with or without the new test file | 4–6 order-dependent ledger failures + the search_path failure; reproduced **without** the new test file, so not introduced by A1.1 |

Logs: `a10_baseline.log`, `a11_privileges2.log`, `a11_clean_regression.log`, `a11_acl.log`, `a11_n7i_alone.log`, `a11_without_new.log` in `%LOCALAPPDATA%\Temp\opencode`.

## 7. Existing behavior preserved

- v1/v2 public booking routes, 10-field v2 schema, shared authoritative booking engine, advisory-lock idempotency and replay/mismatch, concurrent same-key safety, invoice/history/audit/outbox side effects, Req9/Req10 tenant isolation, billing/queue/outbox suites — all in the 113-test clean regression, **all passed**.
- No booking logic, RLS policy, response schema, role grant to runtime/app, or data row was changed.

## 8. Deviations from the plan

1. **Public routes not switched to the new credential.** A zero-table-privilege role cannot execute current public reads/writes (direct ORM access) and has no RLS policies (`TO clinicflow_app`). Per owner instruction §3.4, only the independent DB boundary was implemented; A1.2 wiring remains a hard dependency.
2. **One existing test assertion tightened** (`PUBLIC` EXECUTE True → False) to reflect the owner-approved removal of implicit PUBLIC rights. This strengthens, not weakens, the assertion; the rest of that file is unchanged.
3. No rate-limit/readiness/worker changes; outbox worker reliability explicitly deferred by owner decision.

## 9. Known residual risks

- Anonymous HTTP still uses the runtime credential; the role exists but is not yet used by routes — **the public boundary is not yet effective at runtime**.
- GUC forgery remains possible until A2 flips policies to trusted getters.
- Public-route abuse protection, honest readiness and worker reliability remain outstanding (A1.3, A1.4, deferred milestone).
- `clinicflow_public` is a cluster-level role on the disposable Postgres instance; the migration is idempotent, but role lifecycle outside this DB needs operational ownership.
- n7i test failures (§6) are pre-existing and order-dependent; they must be triaged separately, not by weakening assertions.

## 10. Rollback instructions (reviewed, not executed)

`downgrade()` of `a1c0d1000001`:
1. re-grants built-in PUBLIC EXECUTE on the two legacy context functions (restores the prior state);
2. revokes EXECUTE on the three allowlisted functions from `clinicflow_public`;
3. drops `app.begin_public_session(text,text)`;
4. revokes `USAGE ON SCHEMA app` and drops `clinicflow_public`.
No table, policy, application data or runtime/app grant is modified, so rollback cannot broaden privileges. If a migration stops halfway, re-running `downgrade()` or the idempotent `upgrade()` is safe; no database or volume is dropped. Downgrade was **not executed** against the shared disposable DB (no destructive rollback experiments).

## 11. A2 dependency and residual GUC/RLS risk

A2 (trusted-getter RLS cutover) is **not implemented** and remains a separate approval gate. Until it passes: policies still trust caller-set GUCs; a future application flaw could set a different tenant GUC. Per owner decision 7, public booking must not be exposed to real patients before A2. A1.2 depends on the new role (done) plus a safe context-wiring design; A1.1 deliberately does not pre-empt A2.

## 12. Git state before and after

| Item | Before | After |
|---|---|---|
| Branch | `main` | `main` |
| HEAD | `6bb269f` | `6bb269f` |
| Dirty entries | 145 | **147** (new migration + new test file; docs live inside an already-untracked docs directory) |
| Staged | 0 | 0 |

No reset/checkout/stash/clean/restore/rebase; no commits/pushes/deployments. All pre-existing modifications and untracked files preserved.

## 13. Production untouched

All database work used only the disposable `127.0.0.1:55432/clinicflow_rls_test`. No production database/service/credential was contacted; the host-local `:5432` instance was not used; no external service, deployment, DNS or infrastructure was changed.

## 14. Recommendation

**A1.1 should be ACCEPTED as a completed database privilege foundation, with explicit acknowledgement that it does not yet harden the running public API.** Evidence: zero-grant role with verified actual privileges, narrow definer wrapper with verified ownership/search path/guards, 10 new DB-backed tests passed, 113-test clean regression passed, compile/lint/head checks passed, v1/v2 behavior preserved.

Do **not** treat A1 as complete: A1.2 (public context establishment/route credential switch), A1.3, A1.4 and A2 remain unauthorised. The Phase 1 browser-evidence location correction was applied as a documentation-only change.

**MANDATORY STOP: A1.2 and all later milestones are not implemented and require fresh owner approval.**
