# CLINICFLOW_STATUS � Live Tracker

**Phase:** P0-A / P0-B + Phase B RLS hardening (Stages 1–3 complete; Stage 4a implemented)
**Priority:** P0
**Gate:** G2 — `PARTIAL`
**Last updated:** 2026-10-30
**Phase A hardening design:** `DONE` — `docs/security/RLS_HARDENING_DESIGN.md`
**Stage 2 review record:** `docs/security/STAGE2_SELF_ESCALATION_AUDIT.md`
**Stage 3 review record:** `docs/security/STAGE3_REQUEST_CONTEXT_AUDIT.md`
**Stage 4 design + 4a record:** `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md` (B1/B2/B4 approved with conditions, B3/B5 open; Stage 4a implementation and verification in §19)
**Stage 4b/4c readiness review:** `docs/security/STAGE4B_READINESS_REVIEW.md` (B3 = O1 amended but BLOCKED; R9-R13 = DEFER; platform authorization BLOCKED at the DB trust boundary)
**Stage 4 remediation design:** `docs/security/STAGE4_SECURITY_REMEDIATION_DESIGN.md` (P0/P1 design + bounded A-F slice plan; proposal only, no implementation authorised; G2 stays `PARTIAL`)
**Stage 4 remediation Slices A1/A2 record:** `docs/security/STAGE4_SECURITY_REMEDIATION.md` (A1: SR-01 + B3 dedupe-key digest; A2: patient `Idempotency-Key` + `/api/v1/ready`; platform/worker work still blocked; G2 stays `PARTIAL`)

## Current state

| Item | Status | Evidence |
|---|---|---|
| Disposable PostgreSQL | DONE | `clinicflow-rls-test`, `postgres:16`, `127.0.0.1:55432`; DBs `clinicflow_rls_test`, `clinicflow_rls_pytest`, `clinicflow_rls_fresh` |
| Migration to head | DONE | head `d9c2e4b17f60` (Stage 4a); `b4e7c2a91d38` is the previous Stage 2/3 head |
| RLS enabled on tenant tables | DONE | 26 tables `relrowsecurity = true`; policies all `TO clinicflow_app` |
| Privileged function role (Stage 4a) | VERIFIED | `clinicflow_definer` NOLOGIN/NOINHERIT/BYPASSRLS, zero members, zero owned tables; 12 functions owned by it, `PUBLIC` revoked, `EXECUTE` only to `clinicflow_app`; FORCE-RLS scratch probe passes |
| Safe-now revokes R1–R8 | VERIFIED | `users` DELETE, `clinics` INSERT/DELETE, `platform_admins` INSERT/UPDATE/DELETE, session/token/outbox DELETE, `notifications` UPDATE/DELETE, `audit_logs` UPDATE/DELETE all removed; direct SQL denied |
| R14 (`SELECT ON platform_admins`) | DEFERRED | `audit_isolation` references `platform_admins`, so the revoke breaks every `audit_logs` read/write; needs a reviewed policy decoupling |
| Cross-tenant isolation (DB level) | VERIFIED | read 0 rows, `UPDATE 0`, `DELETE 0`, cross-tenant insert rejected |
| NULL / malformed context | VERIFIED | fail-closed, no rows |
| Transaction scope | VERIFIED | context cleared at transaction end and replayed on the next `BEGIN` from `session.info` |
| Restricted vs privileged role | VERIFIED | `clinicflow_app` enforced, superuser control sees all |
| ASGI middleware / startup | VERIFIED | strict ASGI `CorrelationMiddleware`, bounded deps; `tests/test_startup.py` |
| Role-separated test harness | VERIFIED | admin migration engine vs restricted runtime engine; disposable-DB guard |
| Request-scoped session | VERIFIED | one `Session` per request; generator-return bug removed (`tests/test_request_context.py`) |
| Identity from verified token | VERIFIED | `get_token_identity` + user GUC before user lookup; missing/malformed/unknown token fails closed |
| Clinic context after membership validation | VERIFIED | `resolve_clinic` validates active membership/clinic, then sets clinic GUC; URL swap ? 403 |
| Context across commits / savepoints | VERIFIED | `RLSSession.after_begin` replay; pooled connection reuse sees empty context and 0 rows |
| Self-escalation via `users` columns | VERIFIED (DB level) | `users_guard_security_columns` trigger rejects `is_active`/`is_verified`/`password_hash`/`email`/`last_login_at`/`id` changes unless migrator or flagged auth path |
| Self-granting clinic staff role | VERIFIED (DB level) | split `clinic_memberships` policies; self-service limited to `patient`; staff writes require active clinic admin |
| Cross-clinic membership writes | VERIFIED (DB level) | admin of clinic A cannot insert/update clinic B memberships |
| Self-granting platform admin | VERIFIED (DB level) | `platform_admins` is read-self only; no app-role write policy |
| End-to-end API isolation | PARTIAL | tenant HTTP flows verified with directly minted tokens; login-dependent E2E suite still blocked |
| Auth under RLS | VERIFIED for 4a | login / refresh / logout / `/auth/me` run through F1/F2/F7/F8 with the restricted runtime role; registration/reset remain Stage 4b |
| Production `SECRET_KEY` guard (SR-01) | IMPLEMENTED / VERIFIED (unit) | `Settings` construction + `create_app()` reject missing, whitespace, placeholder, and <32-char secrets in `production`/`staging`; secret-free `RuntimeError`; `tests/test_startup_secret.py` (23 cases) |
| Auth-token outbox dedupe keys (B3 partial) | PARTIALLY REMEDIATED | password-reset/verification `dedupe_key` is now `<purpose>:sha256(purpose:user_id:token)`; raw token still in `body`; expiry/claim/scrub/worker visibility remain BLOCKED; `tests/test_auth_dedupe.py` (22 cases) |
| Platform GUC trust boundary | BLOCKED | forged `app.current_user_id`/`app.current_clinic_id` still passes F11/F12 and crosses tenants under the runtime role; needs separate platform credential/identity authority (approval required) |
| Platform admin under RLS | VERIFIED for 4a (HTTP only) | `/platform/*` reads and status changes run through F11–F15; the old `clinics` platform branch stays a strict xfail. This does **not** prove direct-SQL GUC forgery is rejected (see the BLOCKED row above) |
| Public read paths under RLS | VERIFIED for 4a | directory/profile/availability use F10b/F10c anonymous sessions; anonymous booking now writes the clinic-scoped idempotency row permitted by `idempotency_scope` (application-only fix, no policy change) |
| Patient creation idempotency | IMPLEMENTED / VERIFIED | `POST /clinics/{id}/patients` validates `Idempotency-Key`, reserves `user:<user-id>` + `patient:<clinic-id>:<sha256>` (109 chars), replays `201`, returns `409 IDEMPOTENCY_MISMATCH`/`IDEMPOTENCY_IN_PROGRESS`, and commits reservation + patient + audit + response atomically; no schema/policy change. `tests/test_patient_idempotency.py` (11) + `tests/test_idempotency.py` (4) |
| Readiness endpoint | IMPLEMENTED / VERIFIED | `/api/v1/ready` returns `200` only when `SELECT 1` succeeds and `alembic_version` is populated, otherwise `503` with no version/DSN/SQL/exception leakage; `/api/v1/health` remains the liveness probe. `tests/test_readiness.py` (4) |
| Rate-limit middleware wiring | FIXED / VERIFIED | `RateLimitMiddleware` now follows the `BaseHTTPMiddleware` (`app`, `dispatch`) contract; `/api/v1/health` and `/api/v1/ready` are exempt; `tests/test_rate_limit_middleware.py` proves bypass + `429`/`Retry-After` |
| FORCE RLS | NOT APPLIED | `relforcerowsecurity = false` on all tenant tables; Stage 5 (scratch-DB probe only in 4a) |
| Runtime role de-privileging | NOT DONE | `clinicflow_rls_runtime` still has test-only `CREATEROLE`/`CREATEDB`; Stage 5 |

**Slice A1 verification (2026-10-29):** DB-backed disposable run completed with the confirmed
Docker mapping `127.0.0.1:55432 -> 5432/tcp`. Full suite: **166 passed, 11 failed, 49 skipped,
1 xfailed**. The 11 failures are pre-existing/unrelated to A1: `idempotency_keys` booking-scope
RLS insert ×4, missing `ForbiddenError` import in `app/api/v1/billing.py` ×1, idempotency
201-vs-409 ×2, rate-limit health-path 404 ×1, and Lakeside fixture assumptions ×3. Targeted
security/regression subset (A1 tests + startup + Stage 4a HTTP/functions + RLS migration +
request context + authorization escalation): **147 passed, 35 skipped, 1 xfailed**. Head
before/after `d9c2e4b17f60`; roles, memberships, and policy count unchanged.

**Follow-up verification (2026-10-29):** the missing `ForbiddenError` import in
`app/api/v1/billing.py` was confirmed and fixed, with `tests/test_billing_auth.py` (4 cases) passing
and `ruff` clean. Full suite after the fix: **170 passed, 11 failed, 49 skipped, 1 xfailed**. The
11 failures keep the same categories; `test_roles_and_tenant_isolation` now reaches an identical
unimported `ForbiddenError` in `app/api/v1/clinic.py` (and `app/api/v1/queue.py` has the same
latent defect). Booking idempotency is diagnosed as `booking:<clinic>` not matching the
`idempotency_scope` policy (`user:`/`clinic:`/`global`); the recommended application-only fix is
to reuse `clinic:<clinic>` scope with a `booking:<key>` key, but it was **not implemented**.
The two unwired `Idempotency-Key` tests, the missing `/api/v1/ready` route, and the Lakeside
fixture assumptions are unchanged. Head stayed `d9c2e4b17f60`; policies stayed 30; G2 remains
`PARTIAL`. See `docs/security/STAGE4_SECURITY_REMEDIATION.md` §10.

**Follow-up verification (2026-10-30):** the two remaining unimported `ForbiddenError` guards
(`app/api/v1/clinic.py`, `app/api/v1/queue.py`) were fixed with focused tests; booking idempotency
now uses `scope = clinic:<clinic-id>` plus a hashed `booking:` key (application-only, no policy
change), and both authenticated and public booking are covered by regression tests; the three
Lakeside tests now use an explicit active Lakeside membership fixture. Full suite: **194 passed,
3 failed, 49 skipped, 1 xfailed**. The only remaining failures are the two unwired patient
`Idempotency-Key` cases and the absent `/api/v1/ready` route (both diagnosed, not implemented).
Migration head stayed `d9c2e4b17f60`; policies stayed 30; `booking:%` rows stayed 0. G2 remains
`PARTIAL`. See `docs/security/STAGE4_SECURITY_REMEDIATION.md` §11.

**Slice A2 verification (2026-10-30):** patient creation now honours `Idempotency-Key` using the
existing `IdempotencyKey` table and `idempotency_scope` policy (`user:<user-id>` scope,
`patient:<clinic-id>:<sha256>` key) with a single-transaction reservation so retries replay, payload
changes return `409`, clinics/users stay isolated, and concurrent duplicates serialise on the
database. `/api/v1/ready` was added as a dependency probe (database + initialised schema, `503` on
failure, no leakage) while `/health` remains liveness. `RateLimitMiddleware` was repaired to the
Starlette `BaseHTTPMiddleware` contract and its health/readiness bypass was verified. No migration,
policy, role, grant, or definer change was made. Focused results: patient idempotency **15 passed**;
readiness/rate-limit **5 passed**; API/security regression subset **55 passed, 21 skipped**; full
suite **213 passed, 49 skipped, 1 xfailed**; `ruff` clean. Head before/after `d9c2e4b17f60`;
policies `30`; `runtime_member_of_app=true`; `definer_members=0`; invalid patient scopes `0`.
See `docs/security/STAGE4_SECURITY_REMEDIATION.md` §12. G2 remains `PARTIAL`.

## Code changes (Stages 1�2)

Stage 1 (VERIFIED):

1. `backend/app/core/correlation.py` � pure ASGI middleware, header validation.
2. `backend/pyproject.toml` � upper-bounded dependencies.
3. `backend/app/core/config.py` � `database_migration_url`, `database_runtime_role`,
   `migration_database_url`.
4. `backend/alembic/env.py` � migration URL + runtime-role propagation.
5. `backend/tests/conftest.py` � split admin/runtime URLs, disposable guard,
   role fixtures, seed.
6. `backend/tests/test_rls_migration.py` � corrected catalog assertions, real context
   test, strict xfail for the platform-admin `clinics` branch.
7. `backend/tests/test_startup.py` � startup/health/correlation/role/fail-closed/guard
   tests.
8. `backend/tests/test_security.py` � `SET LOCAL` wrapped in `text(...)`; assertions
   unchanged.

Stage 2 (VERIFIED at DB level):

1. `backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py`
   - `app.is_active_clinic_admin(uuid)` (`SECURITY DEFINER`, owner must bypass RLS).
   - split `clinic_memberships` policies; `platform_admins` read-self only.
   - `app.guard_user_security_columns()` BEFORE UPDATE trigger on `users`.
2. `backend/app/db/session.py` � `allow_user_security_updates(db)` transaction-local
   flag helper (explicit flush while active).
3. `backend/app/services/auth.py` � flag around `last_login_at`, `password_hash`,
   `is_verified` updates for `authenticate`, `reset_password`, `verify_email`.
4. `backend/tests/test_authorization_escalation.py` � 25 negative/positive tests.
5. `docs/security/STAGE2_SELF_ESCALATION_AUDIT.md` � audit + privileged-object review.

Stage 3 (VERIFIED at request-session/context level):

1. `backend/app/db/session.py` � `RLSSession` with `after_begin` context replay;
   `set_user_context` / `set_clinic_context` / `clear_rls_context`;
   `create_request_session` owns rollback + close.
2. `backend/app/db/rls.py` � removed invalid parameterised `SET LOCAL` and the broken
   `before_execute` listener; uses `set_config(...)`.
3. `backend/app/api/deps.py` � verified-token identity, one request session, and aliases
   for the previous tenant dependency names.
4. `backend/app/services/tenancy.py` � clinic context set only after membership/clinic
   validation, before profile lookups; `/auth/me` profile ids are clinic-scoped.
5. `backend/app/api/v1/auth.py` � `/auth/me` and `/auth/resend-verification` use the
   request session.
6. `backend/tests/test_request_context.py` � 21 Stage 3 request/context tests.
7. `docs/security/STAGE3_REQUEST_CONTEXT_AUDIT.md` � implementation + evidence record.

Stage 4a (IMPLEMENTED; VERIFIED at the DB + HTTP levels for the authorised slice):

1. `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py` — new head.
   - role `clinicflow_definer` (`NOLOGIN`, `NOSUPERUSER`, `BYPASSRLS`, `NOCREATEROLE`,
     `NOCREATEDB`, `NOINHERIT`; zero members; owns no tables).
   - F1 `auth_credential_for_login`, F2 `auth_record_login`, F7 `auth_rotate_session`,
     F8 `auth_revoke_session`, F10 `public_active_clinic_by_slug`,
     F10b `public_clinic_profile`, F10c `public_clinic_directory`,
     F11 `is_platform_admin`, F12 `assert_platform_admin`,
     F13 `platform_clinic_overview`, F14 `platform_stats`,
     F15 `platform_set_clinic_status`.
   - safe-now revokes R1–R8; R14 deferred (see §19 of the design record).
   - catalog self-assertions for owner, `SECURITY DEFINER`, pinned `search_path`,
     `PUBLIC` revoke, `EXECUTE` grantee, role attributes, memberships, table ownership.
2. `backend/app/core/security.py` — `DUMMY_PASSWORD_HASH` for the F1 no-row path.
3. `backend/app/services/auth.py` — login/refresh/logout/me use F1/F2/F7/F8.
4. `backend/app/services/tenancy.py` — `PublicClinic` read model and F10b/F11 wrappers.
5. `backend/app/api/deps.py` — `get_anonymous_request_db`, F12 platform gate.
6. `backend/app/api/v1/{auth,platform,public}.py` — route rewiring to the functions and
   anonymous dependencies.
7. `backend/tests/test_stage4_functions.py` — R/X matrix, revoked-grant matrix, migration
   lifecycle and the isolated `FORCE RLS` probe.
8. `backend/tests/test_stage4_http.py` — auth/platform/public HTTP flows under the runtime role.
9. `backend/tests/test_rls_migration.py` — `TestStage4aDefinerContract` catalog assertions.
10. `backend/tests/test_authorization_escalation.py` — platform-write denials now accept the
    grant-level `permission denied` introduced by R3.

Deviations recorded for review: F10b/F10c were added in-review to keep `/public/*` read-only
(column grants for `clinics.phone/email/address/about/brand_color`, `doctors.is_active`,
`services.is_active`); F11 needs `platform_admins.user_id`. See design record §19.3.

No `FORCE ROW LEVEL SECURITY` was enabled in the main database, no policy was weakened, no
R9–R13 grant was revoked, and no worker role or outbox schema change was made.

The Stage 2/3 head `b4e7c2a91d38` is superseded by `d9c2e4b17f60`.

No policy was weakened; no test assertion was changed to obtain a pass; nothing was
committed, pushed, or deployed; port 5432 was never used.

## Test results

```text
# Stage 2/3 regression suites (after Stage 4a)
pytest tests/test_startup.py tests/test_rls_migration.py \
       tests/test_authorization_escalation.py tests/test_request_context.py -q
82 passed, 1 xfailed

# Stage 4a DB/function layer (includes upgrade/downgrade/reapply + FORCE probe)
pytest tests/test_stage4_functions.py -q
32 passed

# Stage 4a HTTP layer (restricted runtime role)
pytest tests/test_stage4_http.py -q
9 passed

# Combined new + regression, one sequential run
pytest tests/test_stage4_functions.py tests/test_stage4_http.py \
       tests/test_startup.py tests/test_rls_migration.py \
       tests/test_authorization_escalation.py tests/test_request_context.py -q
123 passed, 1 xfailed

pytest tests/test_security.py -q
# before 2026-10-30: 9 passed, 3 failed (Sunrise-only db_owner fixture)
# after 2026-10-30: 12 passed (explicit Lakeside membership fixture)

# Follow-up focused suites (2026-10-30)
pytest tests/test_authorization_guards.py tests/test_booking_idempotency.py
16 passed in 9.55s

pytest tests/test_security.py::TestRealRLSEnforcement::test_rls_clinic_switching
1 passed in 7.12s

pytest tests/test_security.py::TestRealRLSEnforcement::test_rls_prevents_cross_clinic_updates
1 passed in 7.07s

pytest tests/test_security.py::TestApplicationLevelIsolation::test_app_filters_patients_by_clinic
1 passed in 7.97s

# the three Lakeside tests together, sequential
pytest <the three test ids above>
3 passed in 7.08s

# full suite after the follow-up
pytest
3 failed, 194 passed, 49 skipped, 1 xfailed in 27.84s
```

`ruff check` is clean on every changed file.

**Resolved by application-only change (2026-10-30):** booking idempotency previously wrote
`idempotency_keys` with a `booking:<clinic>` scope that the Stage 3 `idempotency_scope` policy
rejects. It now writes `scope = clinic:<clinic-id>` and `key = booking:<sha256(caller-key)>`, which
fits the existing `String(80)`/`String(120)` columns and the audited policy. No migration, policy,
grant, role, or definer-function change was made. Existing production `booking:%` rows, if any,
would not be found by the new lookup; the disposable database had none.

## Remaining blockers (Stage 4b+)

**Resolved in Slice A2 (2026-10-30):** patient creation `Idempotency-Key` wiring and the
`/api/v1/ready` readiness endpoint are implemented and DB-backed-verified; see §12 of
`docs/security/STAGE4_SECURITY_REMEDIATION.md`.

1. **Auth email / registration / reset** — B3 review complete: **O1 amended, BLOCKED**
   (`docs/security/STAGE4B_READINESS_REVIEW.md`). Slice A1 hashed the auth token in
   `dedupe_key`, but the raw token remains in `notification_outbox.body` and there is still no
   worker claim/visibility path, `payload_expires_at`, same-transaction body scrub, or
   restart-safe sweep. Full B3 remains blocked before 4b.
2. **Per-grant privilege reduction R9–R13** — reviewed individually; **all DEFER** because no
   replacement is implemented and verified under the restricted runtime role.
3. **R14 (`SELECT ON platform_admins`)** — deferred until `audit_isolation` is
   decoupled from a direct `platform_admins` read.
4. **FORCE RLS + separate `BYPASSRLS` migrator** — Stage 5; must preserve the
   `app.is_active_clinic_admin` owner invariant.
5. **Runtime role de-privileging** (`CREATEROLE`/`CREATEDB` removal) and worker role —
   Stage 5/6.
6. **E2E HTTP isolation tests** (`tests/test_rls_enforcement.py`) — Stage 6. The three
   `test_security.py` Lakeside data-assumption failures are now fixed with an explicit active
   Lakeside membership fixture.
7. **Legacy idempotency helper** — `app/core/idempotency.py` remains unused and unsafe (synchronous
   wrapper, request-derived scope, JSONB decoding); removal/deprecation needs a separate approval.
8. **Distributed rate limiting + idempotency cleanup** — the limiter is in-memory/per-process and
   expired idempotency rows are only cleaned when the same slot is retried; both need a worker or
   shared store outside this slice.

**Next action (single):** review the Slices A1/A2 record
(`docs/security/STAGE4_SECURITY_REMEDIATION.md`, including §12) and explicitly approve or reject
the next boundary: SR-02 platform authorization (separate platform credential/DSN vs trusted
identity authority) and/or the SR-03/SR-04 outbox schema + least-privileged worker path. Slice A2
did not authorise or perform any migration, role, grant/revoke, policy, outbox, or Stage 4b/4c
work. Stage 4a is implemented and verified for its authorised scope; Stage 4b implementation has
not started. G2 stays `PARTIAL`.

## Artifacts

- `docs/security/RLS_HARDENING_DESIGN.md` (Phase A audit + design)
- `docs/security/STAGE2_SELF_ESCALATION_AUDIT.md` (Stage 2 review + evidence)
- `docs/security/STAGE3_REQUEST_CONTEXT_AUDIT.md` (Stage 3 review + evidence)
- `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md` (Stage 4 design + Stage 4a implementation/verification record, §19)
- `docs/security/STAGE4B_READINESS_REVIEW.md` (B3 / R9–R13 / platform trust-boundary readiness review)
- `docs/security/STAGE4_SECURITY_REMEDIATION_DESIGN.md` (P0/P1 remediation design + bounded A–F slice plan; unexecuted proposals)
- `docs/security/STAGE4_SECURITY_REMEDIATION.md` (Slices A1/A2: §1–§9 SR-01 + B3 dedupe-key partial remediation; §10 billing fix; §11 guard imports + booking idempotency + Lakeside fixtures; §12 patient idempotency + readiness + rate-limit wiring; platform/worker blocked)
- `docs/security/P0A_P0B_EXECUTION_REPORT.md`
- `docs/security/NEGATIVE_CROSS_TENANT_RESULTS.md`
- `docs/security/RLS_ENFORCEMENT_PLAN.md`
- `docs/security/ROLE_GRANTS_AUDIT.md`
- `docs/security/NEGATIVE_CROSS_TENANT_TEST_PLAN.md`
