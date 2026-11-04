# Stage 4 Security Remediation — Slices A1/A2

**Date:** 2026-10-30 (Slice A1 dated 2026-10-29; Slice A2 appended in §12; SR-02
Phase 0 slices 0A/0.1/0.2/0.3 appended in §13–§16; slice 0.5 appended in §17; slice
0.6 appended in §18; concise slice 0.7 status entry in §19; concise slice 0.8 status
entry in §20)
**Scope authorised:** SR-01 (production `SECRET_KEY` startup validation), B3 partial
(digest authentication tokens in outbox `dedupe_key`), Slice A2 (patient creation
`Idempotency-Key` and the `/api/v1/ready` readiness probe), and SR-02 Phase 0 slices
0A (runtime-role hardening), 0.1 (audit/platform cleanup), 0.2 (dedicated platform
credential), 0.3 (dedicated authentication credential), and 0.5 (the legacy
security-update GUC is no longer authorization), each separately approved,
plus tests and documentation.
**Gate:** G2 remains **`PARTIAL`**.
**Migration head:** `d2e4f7a1b903` (SR-02 Phase 0.6). Earlier state: `f7a1c9d2e480`
for Phase 0.5, `e4b7c1d9a206` for Phase 0.3, `d9c2e4b17f60` for A1/A2, `b1d4f6a90c72`
for 0A, `c2e8b47f1a63` for 0.1, `d3a7f1c9b205` for 0.2.
Each slice used one reversible migration; no unrelated migration was created,
applied, or rolled back.

## 0. Status summary

| Ref | Item | Status |
|---|---|---|
| SR-01 | Production/staging signing-secret validation | **IMPLEMENTED** and **VERIFIED** at unit/process level and in the DB-backed harness |
| B3 (partial) | Raw auth token removed from `notification_outbox.dedupe_key` | **IMPLEMENTED** and **VERIFIED** at unit level and in the DB-backed harness; **PARTIALLY REMEDIATED** overall |
| B3 (remaining) | Raw token in `body`, expiry gate, claim, scrub, worker visibility, cleanup | **BLOCKED** (needs schema/role/grant or approved worker path) |
| SR-02a | Caller-side audit/platform read oracle | **IMPLEMENTED** and **VERIFIED** in Phase 0.1 — see `docs/security/SR02_PHASE0_SLICE_0_1.md` |
| SR-02b | Platform authorization trust boundary (platform credential split) | **IMPLEMENTED** and **VERIFIED** in Phase 0.2 — see `docs/security/SR02_PHASE0_SLICE_0_2.md`; platform authorization still `PARTIAL` because F11/GUC identity is unauthenticated until Phase 1 |
| R9–R13 | Per-grant privilege reduction | **DEFERRED** (unchanged) |
| R14 | `SELECT ON platform_admins` | **IMPLEMENTED** and **VERIFIED** in Phase 0.1 (grant revoked, `platform_admin_read_self` dropped) |
| Stage 2/3 regression suites | DB-backed disposable run completed | **PARTIAL** — targeted security/regression subset 147 passed, 35 skipped, 1 xfailed; full suite has 11 previously documented unrelated failures |
| Platform/HTTP tests | DB-backed disposable run completed | **PASS** — `test_stage4_http.py` and `test_stage4_functions.py` are in the 147-passed subset |
| Worker tests | Require the unapproved worker path | **NOT RUN / BLOCKED** |
| Slice A2 — patient creation `Idempotency-Key` | DB-backed replay/conflict/isolation/concurrency | **IMPLEMENTED** and **VERIFIED** |
| Slice A2 — `/api/v1/ready` readiness | DB + initialised-schema probe, failure paths | **IMPLEMENTED** and **VERIFIED** |
| Slice A2 — rate-limit middleware wiring | Starlette contract + health/readiness bypass | **FIXED** and **VERIFIED** |
| SR-02 Phase 0 / 0.4 | Runtime login role de-privileging (`clinicflow_rls_runtime`) | **IMPLEMENTED** and **VERIFIED** on the disposable DB (migration round-trip; 218 passed, 49 skipped, 1 xfailed) — see `docs/security/SR02_PHASE0_SLICE_0A.md` |
| SR-02 Phase 0 / 0.1 | Audit clinic-only + `platform_admins` read cleanup | **IMPLEMENTED** and **VERIFIED** on the disposable DB (29 policies; 227 passed, 49 skipped, 1 xfailed) — see `docs/security/SR02_PHASE0_SLICE_0_1.md` |
| SR-02 Phase 0 / 0.2 | Dedicated `clinicflow_platform` credential; F12–F15 moved off `clinicflow_app` | **IMPLEMENTED** and **VERIFIED** on the disposable DB (29 policies; 244 passed, 49 skipped, 1 xfailed) — see `docs/security/SR02_PHASE0_SLICE_0_2.md` |
| SR-02 Phase 0 / 0.3 | Dedicated `clinicflow_auth` credential; F1 moved off `clinicflow_app` | **IMPLEMENTED** and **VERIFIED** on the disposable DB (29 policies; 260 passed, 49 skipped, 1 xfailed) — see `docs/security/SR02_PHASE0_SLICE_0_3.md` |
| SR-02 Phase 0 / 0.5 | Caller-settable `app.allow_user_security_update` is no longer an authorization proof; guard requires the auth login principal | **IMPLEMENTED** and **VERIFIED** on the disposable DB (29 policies; 19 focused tests) — see `docs/security/SR02_PHASE0_SLICE_0_5.md` |
| SR-02 Phase 0 / 0.6 | Auth session creation via `app.auth_create_session` + runtime `auth_sessions` `INSERT`/`UPDATE` revoke | **IMPLEMENTED** and **VERIFIED** on the disposable DB (29 policies; 13 focused tests; full suite **294 passed**, 49 skipped, 1 xfailed; migration round-trip) — see `docs/security/SR02_PHASE0_SLICE_0_6.md` |
| SR-02 Phase 0 / 0.7 | Negative security-test programme (N20 added; N1–N10/N17/N8–N10 executed) | **IMPLEMENTED** and **VERIFIED** (testing/documentation phase; full suite **297 passed**, 49 skipped, 1 xfailed; head unchanged `d2e4f7a1b903`) — see `docs/security/SR02_PHASE0_SLICE_0_07.md` |
| SR-02 Phase 0 / 0.8 | Trusted identity architecture readiness review (Phase 1 design assessment) | **ASSESSED** — verdict `READY AFTER SPECIFIED DESIGN DECISIONS`; Phase 1 not started — see `docs/security/SR02_PHASE0_SLICE_0_08.md` |
| SR-02 Phase 0 / other items | 0.9–1.0 | **NOT STARTED** (require separate owner approval) |

Database commands were limited to the standard pytest harness against the disposable
`127.0.0.1:55432` target (see §6.3). The harness recreated the disposable database and applied
the existing migrations to head; no new migration, role, grant, or policy change was made.

## 1. Findings confirmed from the actual tree

### 1.1 Priority A — platform authorization (confirmed, not remediated)

The request path is:

1. `backend/app/api/deps.py:26-45` — `get_token_identity()` verifies the HS256 JWT and takes
   `sub` as the only request identity. URL/header identity is not used.
2. `backend/app/api/deps.py:48-61` — `get_request_db()` calls
   `create_request_session(identity)`.
3. `backend/app/db/session.py:91-99` — `set_user_context()` stores the id in
   `session.info["rls_context"]` and calls `set_config('app.current_user_id', …, true)`.
4. `backend/app/api/deps.py:74-79` — `get_current_user()` loads the user row.
5. `backend/app/api/deps.py:126-141` — `get_platform_admin()` executes
   `app.assert_platform_admin()` and maps SQLSTATE `42501` to 403.
6. `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:330-366` —
   `app.is_platform_admin()` is `SECURITY DEFINER` but derives identity from
   `app.current_user_id()`; `app.assert_platform_admin()` only calls it.
7. `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:437-448, 501-536` —
   `outbox_isolation`, `audit_isolation`, and `platform_admin_isolation` trust the same GUCs.
   `audit_isolation`'s `WITH CHECK` also lacks the `current_clinic_id() IS NOT NULL` guard.

**Trust-boundary failure:** a principal that can execute SQL as the runtime role can issue
`SELECT set_config('app.current_user_id', '<platform-admin-uuid>', false)` and pass F12, or set
`app.current_clinic_id` and cross tenants. The signed JWT protects the HTTP path only; it does
not make the database setting trustworthy.

**Selected remediation:** none applied in this slice. The candidate architecture remains a
separate least-privileged platform credential/DSN plus revocation of platform function
`EXECUTE` from the ordinary runtime role (SR-02b), optionally preceded by decoupling
`audit_isolation` from `platform_admins` (SR-02a, unblocks R14). A trusted
identity-authority alternative (a privileged function that does not accept caller-settable
identity) must be compared before a final choice. Both require new roles/grants/policies and
therefore explicit approval.

**What HTTP tests can and cannot prove:** `backend/tests/test_stage4_http.py:46-62` proves the
legitimate admin route works and a non-admin gets 403 through the application. It cannot prove
that direct SQL under the runtime role is denied; that requires database-level negative tests
against the real runtime role.

### 1.2 Priority B — signing secret (confirmed and fixed)

- `backend/app/core/config.py:50` — development default placeholder.
- `backend/app/core/config.py:96-97` — `is_production` is true for `production` and `staging`.
- `backend/.env.example` — public placeholder `change-me-in-production-…`.
- `backend/app/main.py` — no startup validation before this slice.
- `backend/app/core/security.py:46,52` — JWT signing/verification uses `settings.secret_key`.

### 1.3 Priority C — outbox worker (confirmed, not remediated)

- `backend/app/worker.py:20-30` — worker uses the runtime session with no RLS context.
- `backend/app/services/notifications.py:232-264` — selects `pending` rows directly, no claim,
  no `SKIP LOCKED`, no expiry gate, no scrub, one commit at the end.
- `backend/app/api/v1/auth.py` — before this slice, the raw token was interpolated into
  `dedupe_key` for password-reset (L136) and email-verification (L173) messages.
- `backend/app/models/platform.py` — no expiry/claim/scrub columns.
- `backend/app/models/enums.py` — `OutboxStatus` only `pending/sent/failed`.
- `outbox_isolation` requires non-null clinic context, so auth rows (`clinic_id IS NULL`) are
  invisible to the request role and the worker.
- `backend/app/tasks/email.py:39-40` — always returns `FileEmailSender`; dev sinks can persist
  or log the message body.

## 2. JWT-secret guard — implemented behaviour

### 2.1 Implementation

`backend/app/core/config.py`:

- `_MIN_SECRET_LENGTH = 32` characters (at least as strict as the design's 32-byte floor for
  ASCII secrets).
- `_KNOWN_PLACEHOLDER_SECRETS` contains both public repository placeholders.
- `_PLACEHOLDER_MARKERS` covers `change-me`, `changeme`, `change_me`, `development-only`,
  `placeholder`, `insecure`, `example-secret`, `test-secret`, `replace-me`, `your-secret`.
- `Settings.__init__()` calls `self.validate_startup_secret()` after Pydantic construction, so
  every process that loads configuration fails closed (API, worker, CLI, Alembic) without
  depending on the FastAPI lifespan.
- `Settings.validate_startup_secret()` returns immediately when `is_production` is false.
  Otherwise it rejects, in order:
  1. missing/empty/whitespace-only (`RuntimeError`, "SECRET_KEY is not set");
  2. exact known placeholders or any placeholder marker (`RuntimeError`, "known public example
     or placeholder value");
  3. fewer than 32 characters (`RuntimeError`, "too short").

`backend/app/main.py`:

- `create_app()` calls `settings.validate_startup_secret()` as its first statement, before
  logging, middleware, routes, or listeners. This is redundancy on top of the constructor so
  the startup contract is explicit and independently testable.

### 2.2 Non-leakage properties

- The guard raises plain `RuntimeError`; it deliberately does **not** use a Pydantic validator.
  Pydantic v2 `ValidationError` includes the offending input in its structured errors, which
  would echo the secret into logs/test output.
- Messages are fixed strings. They contain no secret value, length, prefix, suffix, or hash.
- The guard does not log anything.

### 2.3 Compatibility

- `development`, `test`, `local`, and any non-production environment keep the placeholder and
  start normally; explicitly configured test secrets are unaffected.
- `production` and `staging` are treated the same, matching the existing `is_production`
  contract.
- `backend/.env.example` now documents generating a 32+ character secret with
  `python -c "import secrets; print(secrets.token_urlsafe(48))"` and warns that the checked-in
  value is a development-only placeholder. `backend/.env` was not modified and no real secret
  was added anywhere.

## 3. B3 partial — auth-token dedupe keys

### 3.1 Format

`backend/app/core/security.py` adds:

```text
auth_token_dedupe_key(purpose, user_id, token)
    -> "<purpose>:<sha256(purpose:user_id:token)>"
```

- `purpose` must match `^[a-z][a-z0-9_]*$`, so it cannot contain the `:` separator and the
  preimage is unambiguous.
- `user_id` is normalised with `uuid.UUID(...)` to its canonical lowercase string; string and
  UUID inputs produce the same key.
- `token` must be a non-empty string with no leading/trailing whitespace.
- Invalid input raises `ValueError` with a value-free message.
- The digest is plain SHA-256 over the UTF-8 preimage. Authentication tokens are generated by
  `secrets.token_urlsafe(48)` and therefore have high entropy; the digest is not reversible and
  is not a password hash.

### 3.2 Call sites updated

| File | Line | Purpose |
|---|---|---|
| `backend/app/api/v1/auth.py` | forgotten-password flow | `auth_token_dedupe_key("password_reset", user.id, token)` |
| `backend/app/api/v1/auth.py` | resend-verification flow | `auth_token_dedupe_key("email_verification", user.id, token)` |

The message bodies, token generation, token hashing, 30-minute expiry, and delivery behaviour
are unchanged. The two purposes include the purpose slug in both the prefix and the digest, so
the same token/user produces different keys.

### 3.3 What is still exposed / unfixed

- The raw token remains in `notification_outbox.body` because the email link must contain it.
  This slice does not change delivery, so any principal that can read the outbox row can still
  read the token until the row is scrubbed.
- Existing outbox rows written before this slice still have raw tokens in `dedupe_key`. There
  is no migration or backfill in this slice.
- No expiry gate at delivery, no claim/`SKIP LOCKED`, no body scrub, no sanitized-error review,
  no restart-safe cleanup, and no worker visibility path.
- Therefore **B3 is `PARTIALLY REMEDIATED`**, not fixed. Do not describe auth-email handling as
  secure.

## 4. Platform and worker work — documented, not implemented

### 4.1 Platform authorization (blocked)

Required before any implementation:

1. Compare (a) a separate `clinicflow_platform` LOGIN role + `PLATFORM_DATABASE_URL` used only
   by platform dependencies, with (b) a privileged identity-authority function that does not
   accept caller-settable identity. Document ownership, grants, RLS interaction, and abuse
   cases for the selected option.
2. Revoke platform-function `EXECUTE` from `clinicflow_rls_runtime`/`clinicflow_app` only after
   the replacement path exists and is verified under the restricted runtime role.
3. Add direct-SQL negative tests (no context, forged user GUC, forged clinic GUC, ordinary
   roles, legitimate admin) and catalog assertions. These are **blocked acceptance criteria**,
   not passing tests. They are deliberately not added as strict `xfail` in this slice.

### 4.2 Worker/outbox (blocked)

Future work requires explicit approval for a schema migration, a dedicated least-privileged
worker role, and definer claim/complete/expire functions:

- `payload_expires_at` populated from `auth_tokens.expires_at`; deliveries must refuse tokens
  after their actual 30-minute expiry.
- A 45-minute cleanup backstop may delete/expire abandoned rows; it must never extend delivery
  permission beyond 30 minutes.
- Concurrency-safe claim (`FOR UPDATE SKIP LOCKED` + `claim_id`/`claimed_at`), `sending` and
  `expired` states, sanitized errors, same-transaction body scrub on terminal success/failure,
  restart-safe sweep, and worker DSN with zero table grants.
- Tests for expiry, duplicate enqueue, concurrent claims, worker restart, retry, cleanup, and
  transaction rollback. All are currently **BLOCKED**.

## 5. Changed files

| File | Change |
|---|---|
| `backend/app/core/config.py` | Secret constants, constructor guard, `validate_startup_secret()` |
| `backend/app/main.py` | Guard call first in `create_app()`; import/line-length formatting only |
| `backend/app/core/security.py` | `_PURPOSE_PATTERN`, `auth_token_dedupe_key()` |
| `backend/app/api/v1/auth.py` | Import helper; two dedupe-key call sites |
| `backend/.env.example` | Production secret guidance comments; placeholder unchanged |
| `backend/tests/test_startup_secret.py` | New 23-case SR-01 suite (unit + process smoke) |
| `backend/tests/test_auth_dedupe.py` | New 22-case dedupe-helper suite |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | This record |
| `docs/roadmap/CLINICFLOW_STATUS.md` | Slice A1 status, next action, artifact |

No migration, schema, role, grant, revoke, or RLS policy was created or modified. R9–R14 are
untouched.

## 6. Commands and actual outcomes

### 6.1 Lint

```powershell
cd backend
python -m ruff check app/core/config.py app/core/security.py app/main.py app/api/v1/auth.py tests/test_startup_secret.py tests/test_auth_dedupe.py
```

Result: `All checks passed!`

### 6.2 New unit tests (no DB fixture)

These tests do not need the database, so they were first executed standalone with
`--noconftest`, pinned to the disposable host/port, and with `DATABASE_URL` set to the
restricted role. The same 45 tests also passed inside the full DB-backed run (§6.3).

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://clinicflow_test_admin:test@127.0.0.1:55432/clinicflow_rls_test'
$env:TEST_RUNTIME_DATABASE_URL='postgresql+psycopg://clinicflow_rls_runtime:test@127.0.0.1:55432/clinicflow_rls_test'
$env:DATABASE_URL='postgresql+psycopg://clinicflow_rls_runtime:test@127.0.0.1:55432/clinicflow_rls_test'
$env:ENVIRONMENT='test'
$env:SECRET_KEY='test-secret-key-not-used-in-production'
python -m pytest --noconftest tests/test_startup_secret.py tests/test_auth_dedupe.py -p no:cacheprovider
```

Result: `45 passed in 3.66s`. Re-run under the standard DB-backed harness
(`python -m pytest tests/test_startup_secret.py tests/test_auth_dedupe.py -p no:cacheprovider`):
`45 passed in 19.33s`.

Coverage includes: production/staging placeholder, missing, empty, whitespace, 31-character
and 32+ character secrets; non-production compatibility; exception text free of the supplied
secret; `create_app()` calling the guard; a subprocess `import app.main` failing non-zero with
an unsafe secret and not printing it; deterministic/different-token/different-purpose/
different-user keys; raw-token absence; documented format; UUID normalisation; invalid input.

### 6.3 Standard DB-backed harness — completed

Docker was started after the initial unit-only run. The target was confirmed from the Docker
mapping, not from `inet_server_port()` alone:

```text
docker port clinicflow-rls-test
5432/tcp -> 127.0.0.1:55432
```

Inside the container `inet_server_port()` reports `5432` (the container port); the host target
used by every command is the mapped `127.0.0.1:55432`. The pre-run head was `d9c2e4b17f60`.

Full suite:

```powershell
python -m pytest tests -p no:cacheprovider --tb=short -rf
```

Result: **166 passed, 11 failed, 49 skipped, 1 xfailed in 33.61s**.

Targeted security/regression subset:

```powershell
python -m pytest tests/test_startup_secret.py tests/test_auth_dedupe.py tests/test_startup.py `
  tests/test_stage4_http.py tests/test_stage4_functions.py tests/test_rls_migration.py `
  tests/test_request_context.py tests/test_authorization_escalation.py `
  tests/test_rls_corrections.py -p no:cacheprovider --tb=short -rf
```

Result: **147 passed, 35 skipped, 1 xfailed in 46.41s**. The two new files alone, under the
same harness, produced **45 passed in 19.33s**.

The 11 full-suite failures are all outside this slice's changed code and were already known:

| Count | Test(s) | Cause | Disposition |
|---|---|---|---|
| 4 | `test_api.py` booking/payment/queue/reschedule/public-booking | `idempotency_keys` rejects the `booking:<clinic>` scope under RLS (`InsufficientPrivilege`) | Deferred: reviewed policy/function change required |
| 1 | `test_api.py::test_roles_and_tenant_isolation` | `NameError: name 'ForbiddenError' is not defined` at `backend/app/api/v1/billing.py:40` | Separately tracked defect; not authorised in A1 |
| 2 | `test_idempotency.py` duplicate/conflict cases | 201 instead of 409; idempotency behaviour under the current RLS/scope path | Pre-existing; unrelated to A1 |
| 1 | `test_rate_limit.py::test_health_check_bypasses_rate_limit` | 404 for the test's health path | Pre-existing harness/path mismatch |
| 3 | `test_security.py` clinic-switching/cross-clinic/patient-filter | `StopIteration` on the Lakeside fixture data assumptions | Stage 6 data-assumption fixes |

The harness session fixture dropped/recreated `clinicflow_rls_test` and applied the existing
migrations to head. That is the suite's normal baseline; no migration file was added or changed
and the head remained `d9c2e4b17f60` before and after. Post-run catalog check:

```text
head=d9c2e4b17f60
clinicflow_app|login=false|super=false|bypass=false|inherit=true
clinicflow_definer|login=false|super=false|bypass=true|inherit=false
clinicflow_rls_runtime|login=true|super=false|bypass=false|inherit=false
runtime_member_of_app=true
definer_members=0
policies=30
```

No host connection to port 5432 was made; only the mapped `127.0.0.1:55432` target was used.
Direct-SQL forged-GUC negative tests remain **BLOCKED** acceptance criteria and were not added
as `xfail`. Migration upgrade/rollback/re-upgrade remains **NOT RUN** because no migration was
implemented.

## 7. Implemented vs verified

| Item | Implemented | Verified |
|---|---|---|
| SR-01 validator + startup call | Yes | Unit/process tests; lint; passed in the DB-backed harness |
| B3 digest helper + two call sites | Yes | Unit tests; lint; passed in the DB-backed harness |
| B3 end-to-end email/outbox behaviour | No | Not attempted |
| Platform authorization fix | No (docs only) | No; direct-SQL forged-GUC tests remain blocked |
| Worker visibility/claim/scrub | No (docs only) | No |
| Stage 2/3 regressions | No code change | **PARTIAL**: targeted subset 147 passed; 11 pre-existing full-suite failures documented in §6.3 |
| Stage 4a HTTP/function tests | No code change | **PASS** in the targeted subset |
| Migration/role/grant/policy changes | None | Head re-queried before/after: `d9c2e4b17f60`; roles, memberships, and policy count unchanged |

## 8. Remaining risks and deferred grants

1. **Platform GUC forgery (OPEN, P0):** direct SQL as `clinicflow_rls_runtime` can set
   `app.current_user_id`/`app.current_clinic_id`, pass `assert_platform_admin()`, and read
   across tenants. Platform functions and RLS are not safe against this until SR-02 is approved
   and implemented.
2. **`audit_isolation` coupling (OPEN):** it reads `platform_admins` directly and its
   `WITH CHECK` lacks the null-clinic guard. R14 stays deferred.
3. **R9–R13 (DEFERRED):** no replacement path implemented/verified under the runtime role.
4. **R14 (DEFERRED):** unchanged.
5. **Outbox body (OPEN):** raw authentication tokens still live in `body`; old rows also keep
   raw tokens in `dedupe_key`.
6. **Worker (OPEN):** zero visibility, no expiry gate, no concurrency-safe claim, no scrub, no
   cleanup, development-only email sink.
7. **Registration/reset/verification (BLOCKED):** registration fails beyond F3; reset/verification
   need the outbox/auth remediation. The forgot-password path also runs without user context,
   so the user lookup is expected to return no row; do not describe these flows as working.
8. **Anonymous booking (BLOCKED):** `idempotency_keys` rejects the application's `booking:<clinic>`
   scope because the Stage 3 policy accepts only `user:`, `clinic:`, and `global`. The smallest
   safe application-only design is to reuse the audited `clinic:<clinic>` scope with a namespaced
   `booking:<key>` key; both authenticated and public booking already set the clinic GUC after
   validating membership/public clinic. No policy change is required, but this was not
   implemented in the Slice A1 task.
9. **`ForbiddenError` imports (CONFIRMED, PARTIALLY FIXED):** the original report was accurate.
   `app/api/v1/billing.py` raised `ForbiddenError` without importing it; a one-line import fix and
   a focused regression test were added on 2026-10-29 (see §10). The same missing import remains
   in `app/api/v1/clinic.py` and `app/api/v1/queue.py`; those were left unchanged because they
   were outside the authorised billing fix.
10. **`FileEmailSender` (OPEN):** still the only sender, and it writes message bodies to disk.

## 9. Approval boundaries

This slice stops here. Not applied, not authorised by this slice:

- Any `clinicflow_platform` role, alternate platform DSN, function signature change, or
  `EXECUTE` revoke.
- Any `audit_isolation`/R14 change, or any R9–R13 revoke.
- Any outbox schema migration, status enum change, worker role, table grant, or claim function.
- Any worker rewrite, expiry/scrub implementation, or cleanup job.
- Any deployment, secret rotation, commit, or push.

Before any of the above: obtain explicit approval, then implement with catalog assertions and
runtime-role negative tests, and only then update the gate. **G2 remains `PARTIAL`.**

## 10. Follow-up: billing `NameError` and booking-scope diagnosis (2026-10-29)

This follow-up did **not** change any migration, role, grant, revoke, RLS policy, definer
function, or ownership. Migration head stayed `d9c2e4b17f60`; the policy count stayed `30`; no
`booking:%` rows exist because every attempted insert was rejected.

### 10.1 Task A — billing authorization fix (IMPLEMENTED / VERIFIED)

- Root cause: `backend/app/api/v1/billing.py:40` raised `ForbiddenError` while the module imported
  only `ConflictError`-family classes through other modules. Any caller that reached the billing
  role guard with a disallowed role got `NameError` instead of `403 FORBIDDEN`.
- Fix: added `from app.core.errors import ForbiddenError`; no logic change. The pre-existing
  101-character assignment at the guard construction site was wrapped only to keep `ruff` clean.
- Focused regression test: `backend/tests/test_billing_auth.py` (4 cases) asserts the guard raises
  the project `ForbiddenError` with status 403/code `FORBIDDEN`, allows admin/receptionist, and
  resolves `billing.ForbiddenError` to the project class.
- Result: `4 passed in 17.81s` under the standard DB-backed harness; `ruff check` clean.
- Adjacent latent defects found, **not changed**: `app/api/v1/clinic.py:50,62` and
  `app/api/v1/queue.py:27` raise the same unimported name. After the billing fix,
  `test_api.py::test_roles_and_tenant_isolation` progresses past the billing 403 and now fails at
  `clinic.py:50`.

### 10.2 Task B — booking idempotency under RLS (DIAGNOSED; IMPLEMENTED IN §11.2)

`create_booking` reads and writes `IdempotencyKey` with `scope = f"booking:{clinic.id}"`
(`app/services/booking.py:191-195,320-330`). The Stage 3 `idempotency_scope` policy
(`alembic/versions/ec102d445fbc_enable_rls_policies.py:541-557`) permits only
`user:<current_user_id>`, `clinic:<current_clinic_id>`, and `global`. `booking:<clinic>` matches no
branch, so the INSERT fails `WITH CHECK` with SQLSTATE `42501`:
`new row violates row-level security policy for table "idempotency_keys"`.

Authenticated booking already has both GUCs (`resolve_clinic` validates membership and sets the
clinic); public booking also sets `app.current_clinic_id` in `get_public_clinic` after resolving an
active clinic. The prefix, not missing context, is the defect.

Smallest safe design (proposal only): reuse the audited clinic scope — read/write with
`scope = f"clinic:{clinic.id}"` and `key = f"booking:{caller_key}"`. The policy then enforces
`scope = 'clinic:' || current_clinic_id`, so a caller can only use the clinic validated for that
transaction; the key prefix avoids collisions with other clinic-scoped idempotency records.
No migration/function/grant change is needed. A `booking:` policy branch would also work but is a
DB change and is not recommended while the application-only option exists. Direct-SQL GUC forgery
remains the separate platform trust-boundary issue documented in §4.1. The implemented version in
§11.2 keeps the clinic scope but hashes the caller key (`booking:<sha256>`) so the stored key stays
within `String(120)`.

### 10.3 Task C — remaining failure classification

| Failure | Classification | Evidence |
|---|---|---|
| `test_idempotency_key_prevents_duplicate_creation` (201 vs 409) | Implementation gap | `/clinics/{id}/patients` never applies `idempotent_operation`; the `Idempotency-Key` header is ignored. First create returns 201, second identical create is rejected by duplicate handling as 409. |
| `test_idempotency_key_conflict_with_different_params` (201 vs 409) | Implementation gap | Same unused middleware; different payload creates a second patient (201) instead of a cached-key conflict (409). |
| `test_health_check_bypasses_rate_limit` (404) | Endpoint mismatch | `/api/v1/health` exists; the test also calls `/api/v1/ready`, which is not routed (the rate limiter exempts it, but no handler exists). |
| Three Lakeside `StopIteration` failures | Fixture assumption | `db_owner` is built from `owner@sunrise.demo`, whose only active membership is Sunrise; the Lakeside clinic belongs to `owner@lakeside.demo`. `next(...)` without a default raises before the later `if not lakeside_id: skip`. |

### 10.4 Commands and actual results

```powershell
python -m pytest tests/test_billing_auth.py -p no:cacheprovider --tb=short -v
# 4 passed in 17.81s

python -m ruff check app/api/v1/billing.py tests/test_billing_auth.py
# All checks passed!

python -m pytest tests -p no:cacheprovider --tb=no -rf
# 11 failed, 170 passed, 49 skipped, 1 xfailed in 59.90s
```

The 11 failures are the four booking-family RLS failures, the `clinic.py` `NameError`, the two
unwired-idempotency failures, the missing `/ready` route, and the three Lakeside fixture failures.
Post-run: `head=d9c2e4b17f60`, `policies=30`, `runtime_member_of_app=true`, `definer_members=0`,
`booking_keys=0`. No host connection to port 5432 was made.

## 11. Follow-up: guard imports, booking idempotency, Lakeside fixtures (2026-10-30)

This follow-up changed application code and tests only. **No** migration, schema, role, grant,
revoke, RLS policy, `SECURITY DEFINER`, ownership, or platform-authorization change was made.
Migration head stayed `d9c2e4b17f60`; the policy count stayed `30`;
`runtime_member_of_app=true`; `definer_members=0`; `booking:%` rows stayed `0`.

### 11.1 Task 1 — remaining `ForbiddenError` imports (IMPLEMENTED / VERIFIED)

- Root cause: `backend/app/api/v1/clinic.py:50,62` and `backend/app/api/v1/queue.py:27` raised
  `ForbiddenError` without importing it. A disallowed role produced `NameError`/500 instead of
  `403 FORBIDDEN`.
- Fix: added `from app.core.errors import ForbiddenError` to both modules. In `queue.py` the
  now-unused `require_roles` import was removed; in `clinic.py` one pre-existing over-long
  `list_branches` signature was wrapped to keep `ruff` clean. No guard logic or allowed-role set
  changed.
- Regression coverage: `backend/tests/test_authorization_guards.py` (12 cases) asserts:
  both modules resolve the project `ForbiddenError`; the clinic admin/staff-view/queue guards reject
  a patient with `403 FORBIDDEN`; the clinic staff-view guard allows admin/receptionist/doctor; a
  patient receives HTTP 403 (not 500/`NameError`) from `PATCH /clinics/{id}` and
  `GET /clinics/{id}/queue`; an owner can still `PATCH /clinics/{id}` and a receptionist can still
  read the queue.
- Result: part of `16 passed in 9.55s` together with the Task 2 tests; `ruff check` clean.

### 11.2 Task 2 — booking idempotency application-only fix (IMPLEMENTED / VERIFIED)

- Before: `create_booking` read/wrote `scope = f"booking:{clinic.id}"`, which the
  `idempotency_scope` policy rejects (`42501 new row violates row-level security policy`).
- After: two small helpers in `app/services/booking.py`:
  - `_booking_idempotency_scope(clinic)` → `clinic:<clinic-id>` (43 chars, fits `String(80)`);
  - `_booking_idempotency_key(key)` → `booking:<sha256(caller-key)>` (72 chars, fits
    `String(120)` even when the caller supplies the schema maximum of 120 characters).
  Lookup and insert both use the same helpers, so replay semantics are unchanged. The existing
  `UniqueConstraint("scope", "key")` still provides the final duplicate guard. No migration,
  policy, grant, role, or definer change is needed: authenticated booking already sets the clinic
  GUC in `resolve_clinic`, and public booking sets it in `get_public_clinic` after resolving an
  active clinic.
- Regression coverage: `backend/tests/test_booking_idempotency.py` (4 cases):
  1. authenticated replay with a 120-character key returns the same appointment and leaves one row;
  2. reusing a key with a different patient payload returns `409`/`IDEMPOTENCY_MISMATCH`;
  3. public booking replay returns the same appointment and leaves one row;
  4. the same caller key in Sunrise and Lakeside creates two appointments in different clinics,
     stores two rows (`clinic:<sunrise>`/`clinic:<lakeside>`) with the same hashed key, and the
     runtime role sees only the row matching its clinic GUC.
- Result: part of `16 passed in 9.55s`; `ruff check` clean.
- Production rollout note: any pre-existing `booking:%` rows (none in the disposable database)
  would no longer be found by the new lookup, so a deploy that must preserve historical replay
  behaviour would need a separately approved backfill. `booking:%` keys are not created by the new
  code. A concurrent same-key race can still reach the unique constraint (pre-existing behaviour)
  and is not addressed in this slice.

### 11.3 Task 3 — Lakeside isolation fixtures (IMPLEMENTED / VERIFIED)

- Root cause: `db_owner` is built from `owner@sunrise.demo`, whose only active membership is
  Sunrise; the Lakeside clinic belongs to `owner@lakeside.demo`. The old `next(...)` calls raised
  `StopIteration` before the later `if not lakeside_id: pytest.skip(...)` could run.
- Fix: added a `db_lakeside_owner` fixture in `backend/tests/conftest.py` that resolves
  `owner@lakeside.demo` and its active memberships. The three tests now inject that fixture and
  obtain the Lakeside clinic/user explicitly. No test is skipped and the negative cross-clinic
  checks are preserved and strengthened:
  - clinic switching asserts the two tenant ids differ and both contexts see seeded patients;
  - cross-clinic update still asserts zero rows changed;
  - application filtering asserts the current clinic's patients are visible and the other
    clinic's are not.
- The duplicated `TestAppointmentConflictPrevention` class was removed and the blind
  `pytest.raises(Exception)` was narrowed to `pytest.raises(IntegrityError)` for `ruff` cleanliness
  without changing the exclusion-constraint assertion.
- Results: each test individually `1 passed` (7.12s / 7.07s / 7.97s); the three together
  `3 passed in 7.08s`; the whole `tests/test_security.py` file `12 passed`.

### 11.4 Task 4 — diagnosis only (NO CHANGES)

- **Patient `Idempotency-Key` (2 failures):** `/clinics/{id}/patients` never reads the
  `Idempotency-Key` header and `app/core/idempotency.py::idempotent_operation` is not applied to
  any route. The first test's second identical create is rejected by `PATIENT_EXISTS` (409), so the
  two status codes differ; the second test's different payload creates a second patient (201)
  because no key is consulted. This is an implementation gap relative to the tests' intent.
  Proposal (not approved, not implemented): add an explicit idempotency dependency/service for
  patient creation using the existing `IdempotencyKey` model with an audited `user:` or `clinic:`
  scope, or intentionally change the tests to match the product decision.
- **`/api/v1/ready` (1 failure):** `app/api/v1/health.py` registers only `/health`; no `/ready`
  handler exists. The rate limiter is not the cause, and it is disabled outside production
  (`app/main.py:61`). Proposal: add a readiness endpoint that checks the database/migration state,
  or update the test if readiness is out of scope. Not implemented.
- No middleware, route, or unrelated behaviour was changed.

### 11.5 Commands and actual results

```powershell
# Baseline reproduced before changes
python -m pytest
# 11 failed, 170 passed, 49 skipped, 1 xfailed in 59.90s

# New focused tests (guard imports + booking idempotency)
python -m pytest tests/test_authorization_guards.py tests/test_booking_idempotency.py
# 16 passed in 9.55s

# Lakeside tests individually, then together
python -m pytest "tests/test_security.py::TestRealRLSEnforcement::test_rls_clinic_switching"
# 1 passed in 7.12s
python -m pytest "tests/test_security.py::TestRealRLSEnforcement::test_rls_prevents_cross_clinic_updates"
# 1 passed in 7.07s
python -m pytest "tests/test_security.py::TestApplicationLevelIsolation::test_app_filters_patients_by_clinic"
# 1 passed in 7.97s
python -m pytest <the three test ids>
# 3 passed in 7.08s
python -m pytest tests/test_security.py
# 12 passed in 7.27s

# Existing regression subset (booking/API, patient idempotency, rate-limit)
python -m pytest tests/test_api.py tests/test_idempotency.py tests/test_rate_limit.py
# 3 failed, 15 passed in 13.24s
# only the two unwired patient-key cases and the absent /ready route remain

# Lint
python -m ruff check app/api/v1/clinic.py app/api/v1/queue.py app/services/booking.py `
  tests/conftest.py tests/test_security.py tests/test_authorization_guards.py `
  tests/test_booking_idempotency.py
# All checks passed!

# Full suite, once at the end
python -m pytest
# 3 failed, 194 passed, 49 skipped, 1 xfailed in 27.84s
```

The pytest session fixture dropped/recreated `clinicflow_rls_test` and applied the existing
migrations before each run; no migration file was added or changed. Post-run catalog check:

```text
head=d9c2e4b17f60
policies=30
runtime_member_of_app=true
definer_members=0
booking_scope_rows=0
```

No host connection to port 5432 was made; only the mapped `127.0.0.1:55432` target was used.
The remaining three failures are diagnosed in §11.4 and were deliberately not modified. Direct-SQL
forged-GUC negative tests, platform authorization, B3/outbox, R9–R14, and Stage 4b/4c remain
blocked/deferred. **G2 remains `PARTIAL`.**

## 12. Slice A2 — patient idempotency + readiness (IMPLEMENTED / VERIFIED)

**Date:** 2026-10-30
**Authorised scope:** wire the existing `Idempotency-Key` header on patient creation and add
`/api/v1/ready`; tests and documentation only. No schema, migration, policy, role, grant/revoke,
`SECURITY DEFINER`, deployment, commit, or push was performed. **G2 remains `PARTIAL`.**

### 12.1 Root causes

- `backend/app/api/v1/catalog.py::create_patient_record` never read `Idempotency-Key`. The
  first retry with the same payload reached `find_patient` and returned `409 PATIENT_EXISTS`
  instead of replaying the original `201`; a retry with a different payload created a second
  patient. This is why the two baseline patient-idempotency tests failed.
- `backend/app/core/idempotency.py::idempotent_operation` is not applied to any route and is not
  safe to apply: it wraps a synchronous callable, derives scope from request data instead of the
  verified RLS context, and decodes JSONB responses itself. It was left untouched and unused.
- `backend/app/api/v1/health.py` registered only `/health`; `/api/v1/ready` returned `404`.
- `RateLimitMiddleware` did not match either Starlette middleware contract
  (`__init__(default_limits)` plus `async __call__(request, call_next)` instead of
  `__init__(app, ...)` plus `dispatch(request, call_next)`). It is only registered in production,
  so the test suite never instantiated it. It was fixed while verifying the intended
  health/readiness bypass.

### 12.2 Patient creation idempotency

New module `backend/app/services/idempotency.py`, used only by
`POST /api/v1/clinics/{clinic_id}/patients`:

- **Key validation:** absent header → existing behaviour; otherwise the value is stripped and must
  be 1–120 characters with no control characters. Blank, over-long, and malformed values raise the
  project's `422 VALIDATION_ERROR` shape without touching the database.
- **Scope:** `user:<user-id>` (41 characters), derived from the token-backed `ClinicContext`, so the
  existing `idempotency_scope` RLS policy is satisfied without change.
- **Storage key:** `patient:<clinic-id>:<sha256(caller-key)>` (109 characters). The clinic id is
  part of the key, so the same caller key cannot address another clinic's cached response.
- **Request fingerprint:** SHA-256 of a canonical JSON object containing the normalised persisted
  fields (`full_name`, `phone`, `email`, `date_of_birth`, `gender`, `address`).
- **Reservation:** expired rows for the same slot are deleted, then
  `INSERT ... ON CONFLICT (scope, key) DO NOTHING RETURNING id` is executed.
  - reservation acquired → execute the business write;
  - existing row with the same fingerprint and a cached response → return the cached `201` body
    (verified against the stored `clinic_id` before returning);
  - existing row with a different fingerprint → `409 IDEMPOTENCY_MISMATCH`;
  - existing row with no cached response → `409 IDEMPOTENCY_IN_PROGRESS`;
  - a conflicting row that is not visible under RLS → `409 IDEMPOTENCY_CONFLICT` (fail closed).
- **Atomicity:** reservation, patient row, audit row, response update, and commit all occur in the
  request transaction. Any exception rolls back the reservation, so this path cannot leave a stale
  in-progress row. A duplicate `PATIENT_EXISTS` also rolls back the reservation, leaving the key
  reusable for another payload.
- **Replay ordering:** replay is checked before the duplicate scan so a retry succeeds even though
  the first attempt's patient now exists.
- **Missing header:** unchanged (`201`, and a second identical request still returns
  `409 PATIENT_EXISTS`).

**Concurrency:** the unique `(scope, key)` constraint is the serialisation point. A second request
with the same slot blocks on the insert until the first commits, then reads the committed row and
replays it (or returns `409`). If the first transaction rolls back, the second acquires the
reservation itself. The DB-backed two-thread test in §12.4 exercises this path.

**No new policy or schema:** the design reuses the existing table, `String(80)`/`String(120)`
columns, unique constraint, TTL convention (24 hours, matching booking), and the
`user:`/`clinic:`/`global` policy. Nothing in the RLS surface was weakened.

### 12.3 Readiness endpoint and rate limiting

- `/api/v1/health` is unchanged: process liveness plus a database ping, with `database` and
  `environment` fields.
- `/api/v1/ready` is new and is deliberately separate:
  - requires `SELECT 1` **and** a populated `alembic_version` row;
  - `200 {"status":"ready","checks":{"database":"ok","schema":"ok"}}` on success;
  - `503 {"status":"not_ready","checks":{...}}` when the database is unavailable or the schema is
    not initialised;
  - the response contains no migration identifier, DSN, SQL, exception text, or configuration.
    Failures are logged server-side with only the exception type.
- The readiness query runs on the request-scoped session without RLS context; the runtime role
  already has `SELECT` on `alembic_version` (verified). No grant was changed.
- Deployment fit: the project runs one API container and one PostgreSQL container with a
  `pg_isready` healthcheck. Readiness is safe for an orchestrator or reverse proxy to consume and
  does not change the compose/deployment files. It intentionally does **not** compare against a
  hard-coded Alembic head, so a future migration does not require an application code change.
- `RateLimitMiddleware` now subclasses `BaseHTTPMiddleware`, accepts the wrapped `app`, and
  implements `dispatch`. `/api/v1/health` and `/api/v1/ready` remain exempt, as intended; other
  paths still receive the configured limit. A sub-application test proves construction, bypass,
  `X-RateLimit-*` headers, and `429`/`Retry-After` behaviour.

### 12.4 Tests and actual commands

All runs were sequential against the disposable PostgreSQL at `127.0.0.1:55432`; the session
fixture dropped/recreated `clinicflow_rls_test` and applied the existing migrations. No mocked
database path is used for the idempotency or readiness success/failure assertions; only the
simulated DB/schema outage uses a dependency override.

```powershell
# Focused patient idempotency (new file + strengthened baseline file)
python -m pytest tests/test_patient_idempotency.py tests/test_idempotency.py
# 15 passed in 10.19s

# Focused readiness and rate-limit middleware wiring
python -m pytest tests/test_readiness.py tests/test_rate_limit_middleware.py
# 5 passed in 7.47s

# Relevant API/security regressions
python -m pytest tests/test_api.py tests/test_idempotency.py tests/test_rate_limit.py `
  tests/test_booking_idempotency.py tests/test_security.py `
  tests/test_authorization_guards.py tests/test_request_context.py tests/test_stage4_http.py
# 55 passed, 21 skipped in 16.65s

# Lint on every changed Python file
python -m ruff check app/services/idempotency.py app/api/v1/catalog.py `
  app/api/v1/health.py app/schemas/common.py app/core/rate_limit.py `
  tests/test_patient_idempotency.py tests/test_readiness.py `
  tests/test_rate_limit_middleware.py tests/test_idempotency.py tests/test_stage4_http.py
# All checks passed!

# Full suite, once at the end, sequentially
python -m pytest
# 213 passed, 49 skipped, 1 xfailed in 31.79s
```

The previous baseline was `194 passed, 3 failed, 49 skipped, 1 xfailed`; the three baseline
failures (two patient-key cases and the absent `/ready`) now pass, and the new focused coverage
adds 16 passing cases. Skips remain the pre-existing platform/worker/Stage 4b/4c set; the xfail is
the pre-existing strict `clinics` platform-branch expectation.

Post-run database/catalog state:

```text
head=d9c2e4b17f60            # identical before and after every run; no migration added
policies=30                  # unchanged
runtime_member_of_app=true   # unchanged
definer_members=0            # unchanged
max_scope_len=43             # clinic:<uuid>; user:<uuid> is 41
max_key_len=109              # patient:<uuid>:<sha256>
patient_rows_without_response=0
patient_scopes_invalid=0
```

### 12.5 Remaining risks / deferred work

1. `backend/app/core/idempotency.py` is still present, unused, and unsafe (synchronous wrapper,
   request-derived scope, JSONB decoding). It should be deleted or formally deprecated under a
   separate approval; no route uses it after this slice.
2. The in-memory rate limiter is per process. Multi-instance deployments do not share counters, and
   the bypass is path-based. Moving to Redis/distributed limiting remains deferred.
3. Readiness proves connectivity plus a non-empty `alembic_version`, not equality with the expected
   head. A partially applied migration with a non-empty version row could still report ready.
4. Expired idempotency rows are only removed when the same `(scope, key)` slot is retried; there is
   no sweep job. Storage growth and worker-based cleanup remain deferred/blocked.
5. Replay returns the cached `201` for up to 24 hours even if the patient was later deactivated or
   deleted. This is standard idempotency behaviour but should be documented for API consumers.
6. Per-user scope isolates staff members from each other: two users may reuse the same key to create
   two patients. This is a deliberate isolation property, not a global dedupe guarantee.
7. Direct-SQL GUC forgery, platform authorization, B3/outbox, R9–R14, FORCE RLS, and Stage 4b/4c
   remain blocked/deferred. Runtime-role de-privileging is now **partially** addressed: Phase 0
   item 0.4 removed `CREATEROLE`/`CREATEDB` from `clinicflow_rls_runtime` (§13), but the full
   runtime/trusted-context programme is not complete. **G2 remains `PARTIAL`.**

---

## 13. SR-02 Phase 0, slice 0A — runtime login role hardening (0.4)

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0A.md`.

### 13.1 Scope

Authorised change: `clinicflow_rls_runtime` becomes `NOSUPERUSER`, `NOCREATEROLE`,
`NOCREATEDB`, `NOBYPASSRLS`. Nothing else in Phase 0 was touched.

Explicitly unchanged: `rolinherit`, the `clinicflow_rls_runtime -> clinicflow_app` membership
(including its `INHERIT` option), table/function grants, schema/database privileges, ownership,
all 30 RLS policies, `audit_isolation`, `platform_admin_read_self`, `platform_admins` grants,
F1/F12–F15 grants, `auth_sessions` grants, the guard trigger, and `SECURITY DEFINER` ownership.

### 13.2 Why the attributes were removable

Baseline inspection confirmed that the test bootstrap (`tests/conftest.py`) and Alembic both
connect with `clinicflow_test_admin` (SUPERUSER) via `TEST_DATABASE_URL` /
`DATABASE_MIGRATION_URL`. The runtime role performs no DDL at application runtime and owns no
relations. `CREATE DATABASE`/`DROP DATABASE` in the harness and the Stage 4a probe all run as the
admin role. No dependency on runtime `CREATEROLE`/`CREATEDB` exists.

### 13.3 Migration

| Field | Value |
|---|---|
| Revision | `b1d4f6a90c72` (`sr02_phase0_0a_harden_runtime_role`) |
| Down revision | `d9c2e4b17f60` |
| Head before | `d9c2e4b17f60` |
| Head after | `b1d4f6a90c72` |
| Upgrade | `ALTER ROLE <runtime> NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS` plus a post-check |
| Downgrade | `ALTER ROLE <runtime> NOSUPERUSER CREATEROLE CREATEDB NOBYPASSRLS` (only the two changed attributes are restored) |

The role is resolved from `DATABASE_RUNTIME_ROLE` (falling back to `clinicflow_rls_runtime`) and
validated; the migration raises rather than guessing if the role does not exist.

### 13.4 Verification summary

| Check | Result |
|---|---|
| Runtime `rolsuper` / `rolcreaterole` / `rolcreatedb` / `rolbypassrls` | all `false` |
| Runtime `rolcanlogin` / `rolinherit` | `true` / `false` (unchanged) |
| Runtime `CREATE ROLE` / `CREATE DATABASE` | both denied, SQLSTATE `42501` |
| Membership `clinicflow_rls_runtime -> clinicflow_app` | unchanged (`inherit_option=true`) |
| Table-grant counts | unchanged: DELETE 19, INSERT 25, SELECT 27, UPDATE 24 |
| Policies / RLS tables / forced | 30 / 26 / 0 (unchanged) |
| Effective tenant read (Sunrise owner context) | 24 patients, unchanged |
| Downgrade | restores `CREATEROLE`/`CREATEDB`; `SUPERUSER`/`BYPASSRLS` stay false |
| Focused tests | `test_sr02_phase0_0a.py`: 5 passed |
| Related subset | 68 passed, 21 skipped, 1 xfailed in 43.57s |
| Full suite | **218 passed, 49 skipped, 1 xfailed in 33.89s** |
| Ruff | clean on the changed Python files |

The full suite includes the Stage 4a probe, which downgrades to `b4e7c2a91d38` and re-upgrades to
head. Because role attributes are cluster-global, that probe temporarily restores
`CREATEROLE`/`CREATEDB`; it ends at head with the runtime role hardened again. Final state was
re-checked after the run.

### 13.5 Residual

This slice removes cluster-level DDL capability from the runtime login. It does **not** make the
database an authorization boundary for tenant data: a runtime SQL caller can still set
`app.current_clinic_id` and read that tenant's rows (SR-02 root cause). Phase 0 items 0.2–0.3 and
0.5–0.8 remain unimplemented and require separate approval (0.1 is addressed in §14). **G2 remains
`PARTIAL`.**

---

## 14. SR-02 Phase 0, slice 0.1 — audit and platform access cleanup (SR-02a + R14)

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0_1.md`.

### 14.1 Scope

Authorised change (decision brief §3.4.2): make `audit_isolation` clinic-only in both
`USING` and `WITH CHECK`, drop `platform_admin_read_self`, and revoke
`SELECT ON public.platform_admins` from `clinicflow_app`.

Explicitly unchanged: all other 29 policies, every other grant, all roles and memberships, F1/F11–F15
and their ownership, `auth_sessions`/`auth_tokens` grants, the guard trigger, RLS enable/force flags,
and the slice 0A runtime-role attributes.

### 14.2 Why this is safe

- Only `audit_isolation` referenced `platform_admins`; after the rewrite no policy does.
- `app.is_platform_admin()` (F11) and `app.assert_platform_admin()` (F12) are `SECURITY DEFINER`
  owned by `clinicflow_definer`, so revoking the caller's table grant does not affect them.
- Every runtime `write_audit()` call site passes a non-null clinic id (`billing.py`, `booking.py`,
  `queue.py`); F15 writes `audit_logs` as the definer. No runtime audit read endpoint exists.
- No runtime code selects `platform_admins` directly; the only references are the seed TRUNCATE
  list (`app/cli.py`, admin-only) and the ORM model. No application change was needed.

### 14.3 Migration

| Field | Value |
|---|---|
| Revision | `c2e8b47f1a63` (`sr02_phase0_01_audit_and_platform_cleanup`) |
| Down revision | `b1d4f6a90c72` |
| Head before | `b1d4f6a90c72` |
| Head after | `c2e8b47f1a63` |
| Upgrade | drop/recreate `audit_isolation` clinic-only; `REVOKE SELECT`; drop `platform_admin_read_self`; post-checks |
| Downgrade | restore the two original policy texts verbatim and `GRANT SELECT` |

### 14.4 Verification summary

| Check | Result |
|---|---|
| Policy count | 30 → **29** (measured, matching the approved change) |
| `audit_isolation` `USING` / `WITH CHECK` | identical clinic-only predicates with `IS NOT NULL` |
| `platform_admins` policies | none |
| `clinicflow_app` privileges on `platform_admins` | none (SELECT removed) |
| `clinicflow_app` SELECT-grant count | 27 → **26** (only `platform_admins` removed) |
| Legitimate clinic audit write/read | works under the runtime login |
| Null-clinic audit write | denied by RLS, including for a platform admin |
| Direct `platform_admins` read as runtime | denied, including with a platform GUC |
| F11/F12 | still behave (true/void for platform, false/42501 for owner) |
| Runtime role (slice 0A) | `SUPERUSER/CREATEROLE/CREATEDB/BYPASSRLS` all false |
| Focused 0.1 tests | 9 passed |
| Related subset | 116 passed, 1 xfailed in 47.41s |
| Full suite | **227 passed, 49 skipped, 1 xfailed in 81.42s** |
| Downgrade → re-upgrade | exact original state → hardened 0.1 state; 0A intact |

### 14.5 Residual

This closes the caller-side `platform_admins` UUID oracle and the platform branch of the audit
policy. It does **not** fix tenant-context forgery: a runtime SQL caller can still set
`app.current_clinic_id` and read that tenant's audit rows. That remains a Phase 1 objective.
Phase 0 items 0.2–0.3 were subsequently implemented in §15–§16; 0.5–0.8 remain
unimplemented and require separate approval.
**G2 remains `PARTIAL`.**

## 15. SR-02 Phase 0, slice 0.2 — dedicated platform credential (SR-02b)

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0_2.md`.

### 15.1 Scope

Authorised change (decision brief §3.4.3): create `clinicflow_platform` as a dedicated LOGIN
role, grant it `USAGE` on schema `app` and `EXECUTE` on F12–F15 only, revoke F12–F15 from
`clinicflow_app`, and route `/platform/*` through a separate engine built from
`DATABASE_PLATFORM_URL`. A missing DSN fails closed with `503 PLATFORM_UNAVAILABLE`; it never
falls back to the runtime credential.

Explicitly unchanged: all 29 policies, RLS enable/force flags (26 / 0), F11, F12–F15 definitions
and ownership, slice 0.1 audit/platform state, slice 0A runtime-role attributes,
`auth_sessions`/`auth_tokens`, the guard trigger, and every other role/grant/ownership.

### 15.2 Why this is safe

- `clinicflow_platform` receives no table, column, or sequence privileges. F12–F15 are
  `SECURITY DEFINER` owned by `clinicflow_definer`, so platform reporting works without giving the
  new credential direct data access.
- The runtime credential loses F12–F15 but keeps F11 (`app.is_platform_admin()`) because it is
  read-only and feeds the `/auth/me` UI flag. F11 is not an authorization boundary; F12 performs
  the assertion and F13–F15 independently return nothing for non-admins.
- Authentication remains on the runtime session; only the verified token identity is copied to
  `app.current_user_id` on the platform session. No client-supplied identity or clinic id is
  trusted.
- The role password is read only from `DATABASE_PLATFORM_PASSWORD` at migration time and applied
  through a transaction-local GUC plus server-side `format('%L')`; it never appears in the
  migration text, SQL string, logs, or error messages.
- Downgrade restores F12–F15 to `clinicflow_app` and sets the platform role `NOLOGIN` without
  dropping it, so live sessions are not invalidated and roll-forward stays clean.

### 15.3 Migration

| Field | Value |
|---|---|
| Revision | `d3a7f1c9b205` (`sr02_phase0_02_platform_credential`) |
| Down revision | `c2e8b47f1a63` |
| Head before | `c2e8b47f1a63` |
| Head after | `d3a7f1c9b205` |
| Upgrade | create/alter least-privilege role; optional password via GUC; `GRANT USAGE ON SCHEMA app`; `REVOKE ALL FROM PUBLIC` + grant F12–F15 to platform + revoke from app; post-checks |
| Downgrade | revoke platform F12–F15, grant them back to `clinicflow_app`, revoke schema `USAGE`, set `NOLOGIN`; post-checks |

### 15.4 Verification summary

| Check | Result |
|---|---|
| Head | `d3a7f1c9b205` (`alembic current` and `heads`) |
| Policies / RLS tables / forced | **29 / 26 / 0** (unchanged) |
| Platform role attributes | `(LOGIN, NOSUPERUSER, NOINHERIT, NOCREATEROLE, NOCREATEDB, NOBYPASSRLS)` |
| Platform memberships / `clinicflow_app` membership | **0 / none** |
| Platform schema privileges | `USAGE app=true`, `CREATE app=false` |
| Platform table / column grants | **0 / 0** |
| F11 effective ACL | app **true**, runtime **true**, platform **false** |
| F12–F15 effective ACL | app **false**, runtime **false**, platform **true** |
| Platform session `current_user` | `clinicflow_platform` |
| F12/F13–F15 as non-admin | denied / empty rows |
| Platform direct table read | denied (`42501`) |
| Runtime F12–F15 | denied (`42501` each) |
| `/platform/*` over HTTP | 200 for admin; 403 for non-admin; **503** without the platform DSN |
| Clinic routes / `/auth/me` | 200 on runtime credential, including with the platform DSN unset |
| Slice 0A / 0.1 state | intact; 0.1 audit policy clinic-only; no app `SELECT` on `platform_admins` |
| Focused 0.2 tests | **16 passed** |
| Related subset | **92 passed, 21 skipped, 1 xfailed** |
| Full suite | **244 passed, 49 skipped, 1 xfailed in 102.67s** |
| Downgrade → re-upgrade | exact pre-0.2 ACLs → approved 0.2 ACLs; identity stability preserved |
| Ruff `check` on changed files | **All checks passed** |

### 15.5 Residual

The credential split removes F12–F15 from the clinic runtime login, but it does **not**
authenticate the GUC identity. F11 still reads `app.current_user_id`, and any SQL caller on the
runtime connection can set that GUC (and `app.current_clinic_id`). F12–F15 re-check the
`platform_admins` row as the definer and therefore still deny a non-admin, but the context itself
is not trusted. Closing this is Phase 1 work. The platform DSN is a high-value secret and must
remain only in the deployment secret store; the revoke and the application routing switch must
deploy together. Treat downgrade as a security event. Phase 0 item 0.3 was subsequently
implemented in §16 and 0.5 in §17; 0.6–0.8 remain unimplemented and require separate
approval. **G2 remains `PARTIAL`.**

## 16. SR-02 Phase 0, slice 0.3 — dedicated authentication credential

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0_3.md`.

### 16.1 Scope

Authorised change (decision brief §3.4.4, blockers B1/B2/B4): create `clinicflow_auth` as a
dedicated LOGIN role, grant it `USAGE` on schema `app` and `EXECUTE` on F1
`app.auth_credential_for_login(text)` only, revoke F1 from `clinicflow_app`, and run the F1
lookup on a short-lived session built from `DATABASE_AUTH_URL`. A missing DSN fails closed with
`503 AUTH_UNAVAILABLE`; it never falls back to the runtime credential.

The complete login lifecycle was inspected before implementation. Only F1 returns password
hashes. F2 (login recording), F7 (refresh rotation), F8 (revocation), `user_by_id`, session
creation, `build_auth_response()` (memberships/clinics/doctors/patients), F11, `/auth/me`, and
clinic routes continue on the runtime credential because they need the tenant policies. Platform
routes continue on the platform credential. Moving more than F1 would require broad table grants
or policy changes outside this slice.

Explicitly unchanged: all 29 policies, RLS enable/force flags (26 / 0), F2/F7/F8 definitions and
grants, F11, F12–F15, slice 0.1 audit/platform state, slice 0A runtime-role attributes,
`auth_sessions`/`auth_tokens`, the guard trigger, the 94 `clinicflow_app` tenant table grants,
and every other role/grant/ownership.

### 16.2 Why this is safe

- `clinicflow_auth` receives no table, column, or sequence privileges. F1 is `SECURITY DEFINER`
  owned by `clinicflow_definer`, so the hash lookup works without giving the new credential
  direct data access.
- The role has `LOGIN`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOINHERIT`, `NOBYPASSRLS`,
  zero memberships, and is not a member of `clinicflow_app`.
- The auth session executes F1 once and is closed **before** Argon2 verification and before the
  rest of the request, so the high-value password-hash connection is not held.
- The runtime credential loses F1 but keeps F2/F7/F8 and all tenant operations, so login,
  refresh, logout, `/auth/me`, and clinic routes keep their approved path.
- The role password is read only from `DATABASE_AUTH_PASSWORD` at migration time and applied
  through a transaction-local GUC plus server-side `format('%L')`; it never appears in the
  migration text, SQL string, logs, or error messages. The auth DSN is never exposed to client
  code or logs.
- Downgrade restores F1 to `clinicflow_app` and sets the auth role `NOLOGIN` without dropping it,
  so live sessions are not invalidated and roll-forward stays clean.

### 16.3 Migration

| Field | Value |
|---|---|
| Revision | `e4b7c1d9a206` (`sr02_phase0_03_auth_credential`) |
| Down revision | `d3a7f1c9b205` |
| Head before | `d3a7f1c9b205` |
| Head after | `e4b7c1d9a206` |
| Upgrade | create/alter least-privilege role; optional password via GUC; `GRANT USAGE ON SCHEMA app`; `REVOKE ALL FROM PUBLIC` + grant F1 to auth + revoke from app; post-checks |
| Downgrade | revoke auth F1, grant it back to `clinicflow_app`, revoke schema `USAGE`, set `NOLOGIN`; post-checks |

### 16.4 Verification summary

| Check | Result |
|---|---|
| Head | `e4b7c1d9a206` |
| Policies / RLS tables / forced | **29 / 26 / 0** (unchanged) |
| Auth role attributes | `(LOGIN, NOSUPERUSER, NOINHERIT, NOCREATEROLE, NOCREATEDB, NOBYPASSRLS)` |
| Auth memberships / `clinicflow_app` membership | **0 / none** |
| Auth schema privileges | `USAGE app=true`, `CREATE app=false` |
| Auth table / column grants | **0 / 0** |
| F1 effective ACL | auth **true**, app **false**, runtime **false**, platform **false**, `PUBLIC` **false** |
| F2/F7/F8 effective ACL | auth **false**, app **true**, runtime **true** |
| F12–F15 effective ACL | auth **false**, platform **true** |
| Auth direct table read | denied (`42501`) |
| Runtime F1 | denied (`42501`) |
| Auth F2/F7/F8/F11/F13 | denied (`42501` each) |
| Login (valid) | 200 with user, membership, clinic, token, refresh cookie |
| Login (wrong password / unknown email) | 401 `INVALID_CREDENTIALS`, no session cookie |
| Login without the auth DSN | **503** `AUTH_UNAVAILABLE`; existing sessions/clinic routes still 200 |
| Refresh / logout / `/auth/me` / clinic routes | 200 on runtime credential |
| Platform routes / platform credential | unchanged |
| Slice 0A / 0.1 / 0.2 state | intact; `clinicflow_app` table grants **94 → 94** |
| Focused 0.3 tests | **16 passed in 21.30s** |
| Related subset | **148 passed, 1 xfailed in 62.94s** |
| Full suite | **260 passed, 49 skipped, 1 xfailed in 88.59s** |
| Downgrade → re-upgrade | F1 and schema grants restored; role `NOLOGIN` → `LOGIN`; approved matrix restored |
| Ruff `check` on changed files | **All checks passed** |

### 16.5 Residual

The credential split removes the password-hash oracle from the clinic runtime login, but it does
**not** authenticate the GUC identity. F2, `user_by_id`, F11, and the tenant policies still read
`app.current_user_id` / `app.current_clinic_id`, and any SQL caller on the runtime connection can
set those GUCs. F11/GUC impersonation and tenant-context forgery remain until Phase 1. The auth
DSN is a high-value secret because F1 returns password hashes; it must remain only in the
deployment secret store, never in client code or logs. The revoke and the application routing
switch must deploy together. Registration and password-reset flows remain pre-existing broken
under RLS and are deferred to Phase 4b. Treat downgrade as a security event. Phase 0 item 0.5
was subsequently implemented in §17 and item 0.6 in §18; 0.7–0.8 remain unimplemented and
require separate approval. **G2 remains `PARTIAL`.**

## 17. SR-02 Phase 0, slice 0.5 — caller flag is not authorization

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0_5.md`.

### 17.1 Scope and baseline

Authorised change (decision brief §3.4.6, acceptance test N9): stop treating
`app.allow_user_security_update` as an independent authorization proof for the protected
`public.users` columns. No policy, role attribute, table grant, F1/F2/F7/F8/F11–F15 definition,
or credential routing changed.

Baseline before the change, measured on the disposable DB:

- the guard trigger accepted a bare `app.allow_user_security_update='on'` from a runtime
  connection; with a forged `app.current_user_id` and that flag, the runtime credential changed
  `owner@sunrise.demo.password_hash` (along with every other protected column);
- `current_setting` is caller-settable, so the flag was never an authorization boundary.

### 17.2 Design and execution-context proof

The interim gate keeps the flag but requires the database login identity to be the dedicated
authentication role:

```sql
IF coalesce(current_setting('app.allow_user_security_update', true), '') = 'on'
   AND session_user = 'clinicflow_auth' THEN
    RETURN NEW;
END IF;
```

A disposable probe (a definer-owned function updating a scratch table with a logging trigger,
then dropped) measured:

| Path | `session_user` | `current_user` |
|---|---|---|
| runtime → `SECURITY DEFINER` function → trigger | `clinicflow_rls_runtime` | `clinicflow_definer` |
| runtime → direct `UPDATE` → trigger | `clinicflow_rls_runtime` | `clinicflow_rls_runtime` |

`session_user` therefore stays the login role inside a definer function, so the flag cannot be
satisfied by a runtime caller, while F2 still takes the reviewed definer branch and writes only
`last_login_at`. The runtime role cannot `SET ROLE clinicflow_auth` or
`SET SESSION AUTHORIZATION clinicflow_auth`. The auth role has no `users` table or column
privileges, so the gated branch is additionally unreachable without a future reviewed grant.

### 17.3 Migration

| Field | Value |
|---|---|
| Revision | `f7a1c9d2e480` (`sr02_phase0_05_guard_principal_gate`) |
| Down revision | `e4b7c1d9a206` |
| Head before | `e4b7c1d9a206` |
| Head after | `f7a1c9d2e480` |
| Upgrade | `CREATE OR REPLACE FUNCTION app.guard_user_security_columns()` with the `session_user` gate; post-checks |
| Downgrade | restore the exact `d9c2e4b17f60` body (flag-only branch); post-checks |

The function remains `SECURITY INVOKER`, owned as before, with
`search_path=pg_catalog, public`. `CREATE OR REPLACE` preserves the owner, ACL, and trigger.

### 17.4 Verification summary

| Check | Result |
|---|---|
| Head | `f7a1c9d2e480` |
| Policies / RLS tables / forced | **29 / 26 / 0** (unchanged) |
| `clinicflow_app` table grants | **94** (unchanged) |
| Guard trigger | enabled (`O`) |
| Guard function | `SECURITY INVOKER`, pinned `search_path`, principal gate present |
| Runtime forged context + flag → `password_hash`/`email`/`is_active`/`is_verified`/`last_login_at`/`id` | **42501 each** |
| Runtime `allow_user_security_updates()` → protected update | **42501** |
| Auth role → `UPDATE users` (flag set) | **42501** |
| Runtime → `SET ROLE`/`SET SESSION AUTHORIZATION clinicflow_auth` | **42501 each** |
| F2 `auth_record_login` → `last_login_at` | **succeeds** (definer branch) |
| Full `authenticate()` login | **succeeds**; `last_login_at` set |
| Ordinary profile update (`full_name`, `phone`) | **succeeds** |
| Migration/admin `UPDATE` without the flag | **succeeds** |
| Auth / platform `UPDATE` on `public.users` | **false / false** |
| Downgrade → re-upgrade | gate removed → restored; head `f7a1c9d2e480` |
| Focused 0.5 tests | **19 passed** |
| Related subset | **167 passed, 1 xfailed in 51.71s** |
| Full suite | **279 passed, 49 skipped, 1 xfailed in 68.81s** |
| Ruff `check` on changed Python files | **All checks passed** |

### 17.5 Residual

This closes the caller-flag authorization hole but does **not** authenticate the tenant identity:
`app.current_user_id` / `app.current_clinic_id` remain forgeable, so the runtime caller can still
reach another user's row through the tenant policy. Phase 0.5 stops the flag from authorizing the
protected write; Phase 1 must replace the identity GUC and the interim flag with a
database-verified context proof. The gated flag remains an interim mechanism and must not be
treated as a long-term boundary. Registration, reset, and verify remain pre-existing broken under
RLS (Phase 4b). Downgrade re-opens the flag bypass and is a security event. **G2 remains
`PARTIAL`.**

---

## 18. SR-02 Phase 0, slice 0.6 — auth session creation function and revoke

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0_06.md`.

### 18.1 Scope

Authorised change (decision brief §3.4.7, blocker B4, acceptance tests N8 / P4 / P5): create
`app.auth_create_session(uuid, text, timestamptz, text, text)` as `SECURITY DEFINER` owned by
`clinicflow_definer` with pinned `search_path`, `REVOKE ALL ... FROM PUBLIC`, `GRANT EXECUTE ...
TO clinicflow_auth`, `REVOKE EXECUTE ... FROM clinicflow_app`, and
`REVOKE INSERT, UPDATE ON public.auth_sessions FROM clinicflow_app`; move login's session creation
onto the function through the dedicated auth engine; add focused session-creation tests.

Explicitly unchanged: all 29 policies, RLS enable/force flags (26 / 0), F1/F2/F7/F8/F11 and
F12–F15 definitions and grants, the slice 0.1/0.2/0.3/0.5 state, the guard trigger, the
`auth_tokens` grants (their revoke stays deferred to Stage 4b, blocker B4), credential routing,
and the runtime role attributes.

### 18.2 Design and shipped function

The shipped function keeps the approved brief parameter list and semantics but uses a
`LANGUAGE plpgsql` body with fail-closed validation (null token hash, expiry outside
`(now(), now() + 90 days]` → `22023`, insert only for an existing active user, row-count check)
in line with the approved F7 style.

| Check | Result |
|---|---|
| Function owner / `SECURITY DEFINER` / pinned `search_path` | **`clinicflow_definer` / definer / pinned** |
| Function `EXECUTE` | auth **true**, app/runtime/platform/PUBLIC **false** |
| Runtime / app `auth_sessions` INSERT + UPDATE | **false / false** (revoked; effective via app membership) |
| Definer retains `auth_sessions` INSERT + UPDATE (required by F7) | true |
| Auth credential direct read/write on `auth_sessions` | false / false (`42501`) |
| Auth credential function execution (valid request) | session created; invalid request → `22023` |

### 18.3 Migration

| Field | Value |
|---|---|
| Revision | `d2e4f7a1b903` (`sr02_phase0_06_auth_session_creation`) |
| Down revision | `f7a1c9d2e480` |
| Head before | `f7a1c9d2e480` |
| Head after | `d2e4f7a1b903` |
| Upgrade | create/replace `app.auth_create_session`; owner `clinicflow_definer`; function ACLs; revoke runtime `INSERT, UPDATE` on `auth_sessions`; post-checks |
| Downgrade | revoke/drop function; re-grant `INSERT, UPDATE` on `auth_sessions` |

### 18.4 Verification summary

| Check | Result |
|---|---|
| Head | `d2e4f7a1b903` |
| Policies / RLS tables / forced | **29 / 26 / 0** (unchanged) |
| Auth function behaviour | **pass** (create / `22023` / fail-closed user checks) |
| Runtime `auth_sessions` write | **denied** (`42501`) |
| Login / refresh / logout over HTTP | **pass** (login via function; refresh rotation + reuse `401 SESSION_REUSED`; logout clear + replay `401`) |
| Focused 0.6 tests | **13 passed** |
| Related subset | **169 passed, 1 xfailed in 39.06s** |
| Full suite | **294 passed, 49 skipped, 1 xfailed in 45.13s** |
| Downgrade → re-upgrade | **pass** (head back to `d2e4f7a1b903`) |
| Ruff `check` on changed Python files | **All checks passed** |

### 18.5 Residual

Phase 0.6 closes the session-creation half of the session-injection threat: the runtime
credential can no longer create or update `auth_sessions` rows, and session creation now runs
only through the `SECURITY DEFINER` function executable by the dedicated auth login. It does **not**
authenticate the tenant identity (Phase 1), does not revoke `auth_tokens` yet (Stage 4b / blocker
B4), and does not change the worker/outbox programme. **G2 remains `PARTIAL`.**

---

## 19. Phase 0.7 status entry — negative security-test programme

**Status:** Phase 0.7 complete (testing and documentation phase only). No application behaviour,
schema, role, grant, or policy was changed beyond adding the missing negative tests.

- Full record: `docs/security/SR02_PHASE0_SLICE_0_07.md`.
- Added missing negative coverage: **N20** — error responses must not leak internals (failed login /
  denied-context). Added `backend/tests/test_sr02_phase0_07.py` (**3 passed**).
- Negative/positive regression programme executed: related set **197 passed, 49 skipped, 1 xfailed**
  in 36.03s; full suite **297 passed, 49 skipped, 1 xfailed in 50.02s**; ruff clean on changed files.
- Migration head unchanged: **`d2e4f7a1b903`** (SR-02 Phase 0.6).
- Phase 0.7 added no new confirmed vulnerabilities.

Open GUF-forgery / context-proof items remain Phase 1 work. **G2 remains `PARTIAL`.**

---

## 20. Phase 0.8 status entry — trusted identity architecture readiness review

**Status:** Phase 0.8 complete (architecture readiness review phase; documentation only). No application
behaviour, schema, migration, role, grant, policy, or privilege was changed.

- Full record: `docs/security/SR02_PHASE0_SLICE_0_08.md`.
- Final readiness verdict: **`READY AFTER SPECIFIED DESIGN DECISIONS`** — the approved trusted-context
  architecture is fundamentally viable and design-supported, with outstanding design decisions
  (Q1, Q3, Q6, Q7, Q8, Q9, Q10) requiring owner approval before Phase 1 implementation.
- Phase 0.8 changed no database or application state; no migration, test or runtime command was run.
- Phase 1 was not started.
- Open GUF-forgery / context-proof items remain Phase 1 work. **G2 remains `PARTIAL`.**



