# STAGE 4 SECURITY REMEDIATION DESIGN + BOUNDED IMPLEMENTATION PROPOSAL

**Status:** `PROPOSAL FOR REVIEW` - this document does **not** authorise implementation.
**Recorded:** 2026-10-29
**Predecessor:** `docs/security/STAGE4B_READINESS_REVIEW.md`
**Governing design record:** `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md` (§5, §6, §7, §17, §18, §19)
**Gate:** G2 remains `PARTIAL`. Nothing in this document promotes it.
**Stage 4b / 4c:** not authorised, not started.

Every SQL statement in this document is a **proposal**. None has been executed. Every
`GRANT` / `REVOKE` below is unexecuted and requires the approval named in §5.

**Evidence labels used throughout**

| Label | Meaning |
|---|---|
| `EXECUTED` | Run in this session against `127.0.0.1:55432` / `clinicflow_rls_test`; output inspected |
| `READ` | Read from a repository file or the live catalog in this session |
| `DERIVED` | Logically implied by `READ`/`EXECUTED` evidence, not directly observed |
| `NOT RUN` | Not executed; the document states why |

No test was run for this design. Every acceptance test below is **NOT RUN**.

---

## 1. Executive decision summary

| ID | Item | Priority | Decision | One-line rationale | Slice | Gate |
|---|---|---|---|---|---|---|
| **SR-01** | JWT secret validation and deployment guard | P0 | **RECOMMEND (adopt as-is)** | The deployed secret is a published placeholder, HS256 is the only signature check, and no process validates it at startup | A | G-2 |
| **SR-02** | Platform-admin trust boundary | P0 | **RECOMMEND SR-02a now; DEFER SR-02b (P1)** | R14 cannot be revoked until `audit_isolation` stops evaluating `EXISTS (platform_admins)` as the caller; the GUC remains forgeable and must be recorded, not denied | B (a), later (b) | G-3 |
| **SR-03** | B3 outbox remediation | P0 | **RECOMMEND O1 amended** | Only O1 removes the raw token from `dedupe_key` and bounds the plaintext lifetime without a key-management project; amendment adds expiry/claim/scrub/sweep columns and statuses | C + D | G-5 |
| **SR-04** | Worker visibility and claim path | P0 (dependency) | **RECOMMEND dedicated worker role + definer claim functions** | Zero table grants, EXECUTE-only on five narrow functions; request role keeps zero visibility of auth rows | C | G-4 |
| **SR-05** | Pre-login identity/issuance restoration | P1 | **RECOMMEND F3/F4/F5/F6 + trusted-context reconstruction** | Register/reset/verify are currently non-functional under RLS for reasons beyond F3; each write gets one definer path | E | G-6 |
| **SR-06** | R9-R13 revocation readiness | P1/P2 | **DEFER all; R14 only, with SR-02a** | No replacement is implemented or verified under `clinicflow_rls_runtime`; each revoke must be its own reversible migration after evidence | B (R14), F (later) | G-7 |
| **SR-07** | Test architecture and evidence plan | Cross-cutting | **RECOMMEND (adopt)** | Existing tests do not prove downgrade, startup guard, worker claim, or rate limiting; each slice needs an explicit evidence level | all | G-1 |
| **SR-08** | Auth-route abuse controls | P2 | **DEFER (documented bypass; optional mini-slice)** | `AUTH_RATE_LIMIT` is dead code, the production limiter is bypassable via unbounded `X-API-Key`, and the existing test asserts nothing meaningful | none now | G-8 (if approved) |

**What the reviewer is being asked to approve:** this design and its order (G-1), plus
**Slice A (SR-01) only** (G-2). Nothing else. See §8 for the exact next approval.

---

## 2. Baseline re-verification

All database statements below were run against the disposable instance. Identity check:

```
SELECT current_database(), inet_server_port(), current_user;
 clinicflow_rls_test | 5432 | clinicflow_test_admin
```

**Identity caveat (new, see §9 D6):** the container maps `127.0.0.1:55432 -> 5432/tcp`, so
`inet_server_port()` reports `5432` even when connecting through the published host port. The
literal `port = 55432` check required by the prompt cannot be satisfied from inside the
session. The check used instead was: `docker port clinicflow-rls-test` shows
`127.0.0.1:55432 -> 5432/tcp`, `SHOW port` reports `5432`, and every command pinned
`DATABASE_URL` / `DATABASE_MIGRATION_URL` to `127.0.0.1:55432`. No command used
`backend/.env` or `localhost:5432`.

### 2.1 Claims re-checked

| # | Claim (predecessor / Stage 4a report) | Re-verified state | Label |
|---|---|---|---|
| B1 | Alembic head is `d9c2e4b17f60` | Confirmed (`alembic current` with pinned URL) | `EXECUTED` |
| B2 | R1-R8 revoked from `clinicflow_app` | Confirmed: no DELETE on `users`; no INSERT/DELETE on `clinics`; no INSERT/UPDATE/DELETE on `platform_admins`; no DELETE on `auth_sessions`, `auth_tokens`, `notification_outbox`; no UPDATE/DELETE on `notifications`; no UPDATE/DELETE on `audit_logs` | `EXECUTED` |
| B3 | R9-R13 still granted | Confirmed: `INSERT users`; `UPDATE users`; `UPDATE clinics`; `INSERT notification_outbox`; `SELECT, UPDATE notification_outbox` still present for `clinicflow_app` | `EXECUTED` |
| B4 | R14 not applied ("deliberately" per `d9c2e4b17f60:39-43`) | **Discrepancy:** `clinicflow_app` **does** hold `SELECT ON platform_admins`, inherited from the blanket grant at `ec102d445fbc:95`, not from a new 4a grant. The docstring is misleading, not the grant state | `READ` + `EXECUTED` |
| B5 | `audit_isolation` decoupled from `platform_admins` | Not done. `USING` and `WITH CHECK` both evaluate `EXISTS (SELECT 1 FROM platform_admins pa ...)` (`ec102d445fbc:510-513`, `:520-523`). `WITH CHECK` also lacks the `current_clinic_id() IS NOT NULL` guard present in `USING` | `READ` |
| B6 | `platform_admins` has a self-only policy | Confirmed: `platform_admin_isolation` uses `user_id = app.current_user_id() AND ... IS NOT NULL` (`ec102d445fbc:531-537`) | `READ` |
| B7 | `app.is_platform_admin()` is the only function reading `platform_admins` | Confirmed: `d9c2e4b17f60:330-344`, `SECURITY DEFINER`, owner `clinicflow_definer`, `SET search_path = pg_catalog, public` | `READ` |
| B8 | Role attributes | `clinicflow_app` NOLOGIN/NOINHERIT; `clinicflow_definer` NOLOGIN/BYPASSRLS/NOINHERIT, zero memberships; `clinicflow_rls_runtime` LOGIN/NOSUPER/NOBYPASSRLS, member of `clinicflow_app` (`inherit_option=t`); `clinicflow_test_admin` SUPERUSER | `EXECUTED` |
| B9 | Function ownership follows the definer pattern | **Discrepancy:** `app.is_active_clinic_admin` is owned by SUPERUSER `clinicflow_test_admin`, not `clinicflow_definer`. `app.current_user_id`, `app.current_clinic_id` and `app.guard_user_security_columns` are non-definer and test-admin-owned. `app.public_clinic_profile` exists and is not in the 15-function inventory | `EXECUTED` |
| B10 | Definer privileges are minimal on the outbox | Confirmed **no** SELECT/UPDATE/DELETE on `notification_outbox`; only column `INSERT` (plus 32 column `INSERT` privileges on `users`) | `EXECUTED` |
| B11 | Outbox schema | `status` CHECK allows only `pending/sent/failed` (`ck_notification_outbox_outbox_status`); `uq_outbox_dedupe`; `ix_outbox_status_schedule (status, scheduled_at)`; `clinic_id` nullable; `body` NOT NULL; `scheduled_at` exists | `READ` (catalog) |
| B12 | Worker has no identity/context | `app/worker.py:28-30` opens `SessionLocal` and calls `schedule_reminders` / `process_outbox` with no `set_user_context` / clinic context | `READ` |
| B13 | Worker sees no rows | No-context `users`, `auth_tokens`, `notification_outbox` counts = 0; no-context F13 `platform_clinic_overview` = 0 rows | `EXECUTED` |
| B14 | `outbox_isolation` requires non-null `clinic_id` | Confirmed: auth rows (`clinic_id NULL`) are neither visible nor insertable by the request role; `resend-verification` fails on insert | `READ` + `DERIVED` |
| B15 | Raw token in `dedupe_key` | Confirmed: `app/api/v1/auth.py:136` and `:173` use `f"password-reset:{token}"` / `f"email-verification:{token}"` | `READ` |
| B16 | Token TTL 30 minutes | Confirmed in `create_auth_token` (`app/services/auth.py:192-211`); 45 minutes appears only as an absolute backstop proposal | `READ` |
| B17 | No production email transport | `app/tasks/email.py:39-40` always returns `FileEmailSender`; only `FileEmailSender` and `ConsoleEmailSender` exist; both can persist/log the body | `READ` |
| B18 | Startup secret is unvalidated | `app/core/config.py:21` default; `.env` and `.env.example` set `SECRET_KEY=change-me-in-production-please-use-a-long-random-value`; no validator; secret used only at `app/core/security.py:46,52` | `READ` |
| B19 | Auth rate limits are dead code | `AUTH_RATE_LIMIT` defined at `app/core/rate_limit.py:232`, never bound; middleware added only in production; key derivation trusts `X-API-Key` (`:108-110`) | `READ` |

### 2.2 Behavioural probes (read-only)

| Probe | Result | Interpretation | Label |
|---|---|---|---|
| `app.is_platform_admin()` with no context | `false` | Fail-closed without a forged or real identity | `EXECUTED` |
| Forge `app.current_user_id = <platform admin UUID>`, then `is_platform_admin()` / `assert_platform_admin()` | `true`; no exception | The platform decision trusts a caller-settable GUC | `EXECUTED` |
| Same forged context, `platform_clinic_overview` | 2 clinics | Platform data is reachable with the forged GUC | `EXECUTED` |
| Same forged context, `SELECT ... FROM platform_admins` | 1 row (only the forged UUID) | R14 permits confirming a guessed platform admin UUID; policy prevents listing others | `EXECUTED` |
| Forge `app.current_user_id = <sunrise owner>` + `app.current_clinic_id = <lakeside clinic>`, `patients` | 6 rows | Clinic GUC forgery crosses tenants when the two GUCs are set independently | `EXECUTED` |
| `assert_platform_admin() IS NULL` | `false` while the call succeeded | **Invalid success assertion** for a `void` function; the predecessor probe reading was an artifact. Correct assertion: the call returns without raising | `EXECUTED` |
| No-context `users` / `auth_tokens` / `notification_outbox` | 0 / 0 / 0 | Worker and anonymous paths see nothing | `EXECUTED` |

### 2.3 What this baseline changes in the risk picture

1. R14 is real and is needed today **only** because `audit_isolation` evaluates a
   `platform_admins` subquery as the caller. Fixing the policy is a prerequisite to revoking
   it (§ SR-02).
2. The GUC trust boundary is the dominant residual risk: any runtime-credential holder can
   forge `app.current_user_id` / `app.current_clinic_id`. It is **not** an HTTP-level
   vulnerability: no route passes request data into `set_user_context` (`app/api/deps.py:100`
   uses the verified JWT subject). It is a DB-layer trust property that this design does not
   remove (§7 R-01).
3. The worker is not merely "missing a role": it cannot see any tenant row, so every mail
   path (including reminders) is silently dead. SR-04 is a hard dependency for SR-03.

---

## 3. Threat-model delta

| Threat | Before | After SR-01..SR-05 (if all approved and implemented) | Still possible |
|---|---|---|---|
| Token forgery from a known secret | Trivial: sign any `sub`/`role` with the published placeholder | Blocked in production by fail-closed startup; dev remains permissive | Forgery if the real secret leaks; no key rotation story |
| Tenant read via forged `app.current_clinic_id` | Possible for any runtime-DB holder | Unchanged | Same (documented residual R-01) |
| Platform authority via forged `app.current_user_id` | Possible; R14 also allows UUID confirmation | UUID confirmation removed by R14; authority still forgeable | Same (SR-02b not approved) |
| Auth token at rest in outbox | Indefinite in `dedupe_key` + `body` after send | Hashed dedupe key; body scrubbed in the send transaction; expiry gate; sweep bounds retention | Plaintext in `body` for up to the token TTL (~30 min) |
| Worker reading tenant data | N/A (worker sees 0 rows) | Worker can only read the claim function's narrow row shape | Worker DSN compromise can call claim functions and send queued mail |
| Cross-tenant write by worker | N/A | No table grants, no tenant parameters, definer functions scoped by row | Definer function bug could widen; covered by G-4 tests |
| Pre-login account enumeration | Route depends on a direct `users` SELECT that returns nothing | F4 returns a UUID only for an existing email; route response stays generic | Timing/response differences if implemented carelessly (test required) |
| Refresh/reset replay | Reset/verify are check-then-write in ORM | F5/F6 atomic single-use | Replay of a still-valid raw token from a DB read during the TTL window |
| Bulk auth abuse | No effective limit | Unchanged (SR-08 deferred) | Mail flooding, credential stuffing |
| Duplicate auth mail | `ON CONFLICT DO NOTHING` on a token-unique key never collides | Supersede by `(recipient_email, kind)` + per-token hashed key | At-least-once delivery after a crash between send and commit |

**Not changed by this design:** FORCE RLS (Stage 5), the GUC trust boundary (SR-02b),
production SMTP transport (separate runbook), secret rotation, and any production
configuration.
---

## 4. Per-item designs

### 4.1 SR-01 - JWT secret validation and deployment guard

**1. Problem**

| Ref | Defect | Label |
|---|---|---|
| `backend/app/core/config.py:21` | `secret_key` defaults to `development-only-change-me-please-use-a-long-random-value` | `READ` |
| `backend/.env`, `backend/.env.example` | `SECRET_KEY=change-me-in-production-please-use-a-long-random-value` (a *different* public placeholder) | `READ` |
| `backend/app/core/security.py:46,52` | HS256 `jwt.encode` / `jwt.decode` use `settings.secret_key`; no `aud`/`iss` check, no key version | `READ` |
| `backend/app/core/config.py` | No `field_validator`, no `model_validator`, no startup assertion; `is_production` exists (`:31`) but is not consulted for the secret | `READ` |
| Process startup | Neither the API (`app/main.py`) nor the worker (`app/worker.py`) validates the secret | `READ` |

**2. Threat and blast radius**

Anyone who can read the repository or the shipped `.env` template knows the signing key. They
can mint an HS256 token with any `sub`, including the platform-admin UUID observed in §2.2,
and the API will accept it. Blast radius is **every tenant plus the platform surface**: reads,
writes, and tenant escalation. After the fix, the only remaining forgery path is compromise of
the real secret (no rotation story yet), which is a different problem.

**3. Options**

| Option | Mechanism | Verdict |
|---|---|---|
| **O1 - validated settings (recommended)** | `model_validator(mode="after")` on `Settings`; reject in production when empty, `< 32` bytes, or a known placeholder / placeholder marker; every process that imports settings fails at construction | **Recommended** |
| O2 - lifespan check in `main.py` only | Raise `RuntimeError` in FastAPI startup | Rejected: the worker and Alembic never run the lifespan; a production worker would keep signing/verifying with the placeholder |
| O3 - random ephemeral secret in development | Generate on boot when not production | Rejected: invalidates every token on reload, hides misconfiguration, and does not help production |
| O4 - move to RS256 | Asymmetric keys, public key for verification | Rejected for this slice: key distribution/rotation is a project, and it does not detect a placeholder |
| O5 - reject only empty/default, allow the `.env` value | Narrow blocklist | Rejected: the `.env` value is also public and is the one actually deployed |

**4. Recommendation**

**O1.** Validate in `Settings`, so API, worker, CLI, and Alembic all fail closed with the same
error. Production-only gate preserves local development and the test suite (`conftest` sets
`ENVIRONMENT=test` and a 36-character test secret before import). Reuse `is_production` so the
definition of "production" stays in one place. Residual risk: an operator can still deploy a
long random secret that has leaked; rotation/`kid` support is out of scope.

**5. Exact proposed change set**

- `backend/app/core/config.py`
  - add module constants `_MIN_SECRET_KEY_BYTES = 32`,
    `_KNOWN_PLACEHOLDER_SECRETS = {...}` (both observed placeholder values),
    `_PLACEHOLDER_MARKERS = ("change-me", "development-only", "placeholder", "insecure", "example-secret", "test-secret")`.
  - add `@model_validator(mode="after")` `def _validate_production_secret(self) -> "Settings"`.
  - no new dependency; Pydantic v2 is already used.
- `backend/tests/test_startup.py` - new cases (see 7).
- **No migration. No new environment variable. No feature flag.**
- `backend/.env` / `.env.example` are **not** touched (constraint 9). The deployment runbook
  change ("generate a 32+ byte random secret") is an operational action, listed in §8.

Sketch (proposal only, not applied):

```python
@model_validator(mode="after")
def _validate_production_secret(self) -> "Settings":
    if not self.is_production:
        return self
    value = (self.secret_key or "").strip()
    lowered = value.lower()
    if len(value.encode("utf-8")) < _MIN_SECRET_KEY_BYTES:
        raise ValueError("SECRET_KEY must be at least 32 bytes in production")
    if value in _KNOWN_PLACEHOLDER_SECRETS or any(m in lowered for m in _PLACEHOLDER_MARKERS):
        raise ValueError("SECRET_KEY is a known or placeholder value; set a unique random secret in production")
    return self
```

**6. Failure modes and rollback**

| Failure | Detection | Reversal |
|---|---|---|
| A production deployment uses a short/placeholder secret | Process exits at import with `ValidationError`; container crash-loops before serving | Revert the commit; the previous build boots (with the old, insecure secret) |
| Too strict: a legitimate random secret contains `test-secret` | Startup failure with the explicit message | Remove that marker from the list; marker list is data, not logic |
| Tests break because they import settings before env setup | Collection error in CI | `conftest` already sets env before import; if not, fix `conftest`, **do not** weaken the guard |
| Worker keeps running across a deploy | `ps` shows worker from the old image; new image validation is per-process | Restart worker; the guard is per-process by design |

No data change; rollback is a code revert.

**7. Acceptance tests** (all `NOT RUN`)

| ID | Case | Level |
|---|---|---|
| A-01 | `ENVIRONMENT=production` + config default secret → `ValidationError` on `Settings()` | L0 unit |
| A-02 | `ENVIRONMENT=production` + `.env` placeholder → `ValidationError` | L0 |
| A-03 | `ENVIRONMENT=production` + 31-byte secret → `ValidationError` | L0 |
| A-04 | `ENVIRONMENT=production` + whitespace-only → `ValidationError` | L0 |
| A-05 | `ENVIRONMENT=production` + 32-byte random secret → constructs; token round-trip works | L0 |
| A-06 | `ENVIRONMENT=development` / `test` + default secret → constructs (dev must still run) | L0 |
| A-07 | Production app boot with a bad secret exits non-zero before binding the port | L3 process smoke |

**8. Dependencies:** none. This is the first slice.

**9. Effort and diff bound:** **S**. Exactly 2 files (`config.py`, `test_startup.py`),
0 migrations, 0 schema changes, ≤ 60 changed lines.

**10. Approval owner:** **Security** (Platform/DevOps notified because a production deploy
without a real secret will now fail).

---

### 4.2 SR-02 - Platform-admin trust boundary

**1. Problem**

| Ref | Defect | Label |
|---|---|---|
| `ec102d445fbc:510-513`, `:520-523` | `audit_isolation` evaluates `EXISTS (SELECT 1 FROM platform_admins pa WHERE pa.user_id = app.current_user_id())` **as the caller** | `READ` |
| `ec102d445fbc:95` + `d9c2e4b17f60:746` | Blanket `GRANT ... SELECT ... ON ALL TABLES` leaves `SELECT ON platform_admins` for `clinicflow_app`; the 4a docstring (`:39-43`) says R14 was "deliberately not applied" but the privilege is present | `READ` + `EXECUTED` |
| `ec102d445fbc:516-525` | `WITH CHECK` lacks the `current_clinic_id() IS NOT NULL` guard used in `USING`, so a forged admin can insert an audit row with an arbitrary `clinic_id` while `actor_user_id` equals the forged id | `READ` |
| `d9c2e4b17f60:330-344` | `app.is_platform_admin()` is `SECURITY DEFINER` and reads `platform_admins` with definer rights - the correct primitive already exists | `READ` |
| Forged GUC probes (§2.2) | `is_platform_admin() = true`; `assert_platform_admin()` does not raise; `platform_clinic_overview` returns 2 clinics; `platform_admins` returns the forged row | `EXECUTED` |

**2. Threat and blast radius**

Who can trigger it: any principal that can open a session as `clinicflow_rls_runtime` (or any
member of `clinicflow_app`) and call `set_config('app.current_user_id', <guessed admin UUID>)`.
What they gain: (a) confirmation that a UUID is a platform admin via R14, (b) platform
aggregates via F13/F14, (c) the ability to insert audit rows into **any** clinic by combining a
forged `actor_user_id` with an arbitrary `clinic_id` (the `WITH CHECK` null-guard gap). They do
**not** gain a global audit read: `USING` only exposes the rows they acted on plus their own
clinic. No HTTP path was found that lets a request set its own context; `app/api/deps.py:100`
derives the user from the verified JWT. This is a DB-layer trust boundary, not a remote auth
bypass.

**3. Options**

| Option | Mechanism | Verdict |
|---|---|---|
| **O1 - SR-02a: decouple the policy, then revoke R14** | Replace the `platform_admins` subquery with `app.is_platform_admin()`; add the missing null guard; `REVOKE SELECT ON platform_admins FROM clinicflow_app` in the same migration | **Recommended now** |
| O2 - SR-02b: platform role/DSN split | New `clinicflow_platform` LOGIN role, not a member of `clinicflow_app`; platform routes use `DATABASE_PLATFORM_URL`; platform authority derived from DB role membership (`pg_has_role`) instead of a GUC | **Recommended next (P1)**, deferred |
| O3 - revoke EXECUTE on F11/F12 and force a separate role | Remove `is_platform_admin` from the app role today | Rejected: breaks all platform routes with no replacement; this is O2's endpoint |
| O4 - sign the context | HMAC over `user_id/clinic_id` stored in a GUC, verified in every function | Rejected for now: key management plus every query change; note as a long-term alternative |
| O5 - delete the platform surface | Remove platform admin entirely | Rejected: product requirement, and it does not fix tenant GUC forgery |

**4. Recommendation**

**O1 now, O2 next, and explicitly accept the GUC forgery residual (R-01) until O2 lands.**
O1 is small, independently reversible, and removes the only reason R14 exists. It does **not**
stop a forged GUC from being treated as a platform admin - do not claim otherwise. O2 is the
first design that can make platform authority unforgeable by the request role, but it creates a
role and a DSN and is therefore a separate gate.

**5. Exact proposed change set**

- Migration `a1c4e7f90b21_stage4b_audit_decouple.py`, `down_revision = "d9c2e4b17f60"`.
- Upgrade (proposal, **NOT EXECUTED**):

```sql
-- Pre-flight: fail the migration if the definer primitive is not what the design assumes.
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_proc p
    JOIN pg_roles r ON r.oid = p.proowner
    WHERE p.oid = 'app.is_platform_admin()'::regprocedure
      AND p.prosecdef
      AND r.rolname = 'clinicflow_definer'
  ) THEN
    RAISE EXCEPTION 'app.is_platform_admin() is not SECURITY DEFINER owned by clinicflow_definer';
  END IF;
END $$;

DROP POLICY IF EXISTS audit_isolation ON public.audit_logs;

CREATE POLICY audit_isolation ON public.audit_logs
  FOR ALL
  TO clinicflow_app
  USING (
    (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
    OR (
      actor_user_id = app.current_user_id()
      AND app.current_user_id() IS NOT NULL
      AND app.is_platform_admin()
    )
  )
  WITH CHECK (
    (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
    OR (
      actor_user_id = app.current_user_id()
      AND app.current_user_id() IS NOT NULL
      AND app.is_platform_admin()
    )
  );

REVOKE SELECT ON TABLE public.platform_admins FROM clinicflow_app;
```

- Downgrade restores the exact original policy text from `ec102d445fbc:502-525` and
  `GRANT SELECT ON TABLE public.platform_admins TO clinicflow_app;`. Restoring the known-bad
  grant is deliberate: a downgrade must reproduce the prior state, and the grant's presence is
  the thing G-3 tests for.
- **No application code change.** The routes already call F11/F12/F13/F14.
- No feature flag. The policy swap is one transaction.

**6. Failure modes and rollback**

| Failure | Detection | Reversal |
|---|---|---|
| Policy text wrong → every audit write fails `42501` | L1 audit insert test; API 500 on audited routes | Run downgrade in the same migration window |
| Policy accidentally too permissive (missing `actor`/clinic clause) | Cross-tenant audit read test in L1 | Downgrade |
| `REVOKE` runs before the policy swap is committed | Same transaction, so it cannot; if split, audit writes fail | Re-grant in the same window, then fix ordering |
| Platform routes break because F11 is not definer-owned in some environment | Pre-flight `DO` block aborts the migration before changing anything | No change applied; fix ownership first |
| Downgrade leaves R14 granted | Expected; G-3 records it | Re-apply B after the next review |

**7. Acceptance tests** (all `NOT RUN`)

| ID | Case | Level |
|---|---|---|
| B-01 | Runtime role: `has_table_privilege('clinicflow_app','public.platform_admins','SELECT')` is false | L1 DB |
| B-02 | Runtime role: `SELECT user_id FROM platform_admins` → `42501` | L1 |
| B-03 | Runtime role with real clinic context: insert/read an audit row for that clinic works | L1 |
| B-04 | Runtime role, no clinic context, non-admin: insert audit row denied | L1 |
| B-05 | Runtime role, forged admin GUC: `is_platform_admin()` still true (documented residual), but `SELECT FROM platform_admins` denied | L1 |
| B-06 | `pg_policies` for `audit_isolation` contains no `platform_admins` and `pg_get_expr` shows `is_platform_admin()` | L1 |
| B-07 | Clinic A context cannot read a clinic B audit row | L1 cross-tenant |
| B-08 | Forged admin + arbitrary clinic id cannot insert an audit row (null-guard gap closed) | L1 |
| B-09 | Upgrade → downgrade → upgrade on `PROBE_DB` restores policy and grant each time | L2 isolated migration |
| B-10 | Real platform admin HTTP route still 200; non-admin 403 | L3 HTTP |

**8. Dependencies:** none for B. SR-02b depends on B and on the platform DSN decision (§8).

**9. Effort and diff bound:** **S**. 1 migration, ≤ 2 test files, ≤ 4 files total, 0 app files.

**10. Approval owner:** **Security + Architecture** (joint; the policy semantics are an
authorization decision).
---

### 4.3 SR-03 - B3 outbox remediation (O1 amended)

**1. Problem**

| Ref | Defect | Label |
|---|---|---|
| `backend/app/api/v1/auth.py:136`, `:173` | `dedupe_key=f"password-reset:{token}"` / `f"email-verification:{token}"` stores the **raw** token in a column that is never scrubbed | `READ` |
| `backend/app/services/notifications.py:34-48` | `ON CONFLICT (dedupe_key) DO NOTHING`; because the key contains the token, two requests for the same user never collide, so the "dedupe" is inert | `READ` |
| `backend/app/services/notifications.py:232-246` | `process_outbox` selects every `pending` row with `scheduled_at <= now()`; there is **no** token-expiry gate and no claim (`FOR UPDATE SKIP LOCKED`) | `READ` |
| `backend/app/services/notifications.py:248-263` | Sends, then sets `status='sent'`/`sent_at`; **never clears `body`**; commits once at the end. A failed row keeps `body` and `last_error` | `READ` |
| `backend/app/services/notifications.py:253` | `last_error = str(exc)[:1000]` can capture provider errors containing the message body or the reset URL | `READ` |
| `backend/app/models/enums.py:84-87` | Only `pending/sent/failed`; no `sending` (needed for claim) and no `expired` | `READ` |
| `backend/app/tasks/email.py:39-40`, body logging | `get_email_sender()` always returns `FileEmailSender`; both dev senders can persist/log the body | `READ` |
| No sweep | Nothing ever deletes or expires unsent auth rows; `failed` rows retain the body forever | `READ` |
| Worker visibility | `app/worker.py:28-30` has no context and therefore sees 0 outbox rows (§2.2) | `EXECUTED` |

**2. Threat and blast radius**

Who: anyone who can read the outbox table or a backup - a DBA, a support query, a leaked
read-only replica, a future SQL-injection bug, or an operator inspecting `dedupe_key`. What
they gain: a working password-reset or verification token, usable for the full 30-minute TTL,
for **any user**, including a clinic owner or platform admin. `dedupe_key` and `body` also
survive indefinitely, so an old dump remains dangerous long after the token expires (the
token's cryptographic value is lost, but the dedupe key proves the link and the body is the
link). The fix reduces the window to the token TTL and removes the indefinite tail, but a DB
read **during** the TTL still yields a working token - that is accepted, not hidden.

**3. Options** (must stay within the four documented B3 options in design §18.2)

| Option | Mechanism | Verdict |
|---|---|---|
| **O1 amended - hash key + body scrub + expiry + claim + sweep** | `dedupe_key = "{kind}:{sha256(purpose:user_id:token)}"`; raw token only in `body`; expiry column gates sending; `body=''` in the same statement that marks sent; sweep expires/purges | **Recommended** |
| O2 - encrypted payload | Add `payload_cipher bytea`, seal with AES-GCM under an env key, decrypt in worker, null on send | Rejected **now**: no KMS/rotation exists; a key in the same `.env` moves the secret rather than removing it. Fallback if the reviewer requires no plaintext at rest |
| O3 - synchronous auth mail | Send inline, no outbox row | Rejected: couples reset/verify availability to SMTP; loses retry/backoff; diverges from every other mail path. Fallback only if the worker path is refused |
| O4 - one-time secret table | Separate ciphertext table, worker deletes | Rejected: O2 with more surface and no key-management answer |

**Why "amended":** the original O1 said "no schema change". That is false for a correct
implementation. Restart-safe claiming, an expiry gate, and same-transaction scrubbing cannot
be implemented on `status/scheduled_at` alone. The amendment adds four columns and two status
values, and is the **minimum** schema needed to satisfy E1-E7. It does not add an encrypted
payload, a new table, or a key.

**4. Recommendation**

**O1 amended**, conditional on the exact acceptance criteria in 7 (E1-E12). The plaintext
window is bounded by the token TTL (30 minutes; 45 minutes is only an absolute backstop), and
non-sensitive metadata is retained for 30 days. Rejecting O2 is a conscious acceptance of
"plaintext at rest for ≤ TTL" - record it in the B3 decision, not in code comments.

Decisions fixed by this design:

| Parameter | Value | Rationale |
|---|---|---|
| Dedupe key | `{kind}:{sha256("{purpose}:{user_id}:{token}")}` | No secret; stable per token; kind kept for operational grouping |
| `payload_expires_at` | token `expires_at` (30 min) | Gate matches the credential, not an arbitrary timer |
| Function-enforced maximum | `now() + 45 minutes` | One delivery window beyond TTL; prevents a caller from creating a long-lived secret |
| Claim lease | 600 s | Longer than a healthy send; swept back to `pending` on restart |
| Permanent-failure threshold | 5 attempts | Matches the existing `attempts >= 5` rule |
| Body on permanent failure | scrubbed immediately | A failed token is likely still valid; don't keep a live secret for a mail that will never be sent |
| Retention (non-sensitive metadata) | 30 days after `sent_at` / scrub | Supports support/debugging without keeping secrets |
| Supersede | prior `pending` rows for `(recipient_email, kind, clinic_id NULL)` → `expired` + scrub | One live auth link per purpose/recipient |
| Token supersede | prior unconsumed `auth_tokens` for `(user_id, purpose)` → consumed | Second link must not stay valid |

**5. Exact proposed change set**

**5.1 Schema (Slice C, migration `b2d5f8a13c32_stage4c_outbox_worker_schema.py`,
`down_revision = "a1c4e7f90b21"`)**

Proposal (**NOT EXECUTED**):

```sql
ALTER TABLE public.notification_outbox
  ADD COLUMN payload_expires_at  timestamptz NULL,
  ADD COLUMN payload_scrubbed_at timestamptz NULL,
  ADD COLUMN claimed_at          timestamptz NULL,
  ADD COLUMN claim_id            uuid NULL;

ALTER TABLE public.notification_outbox
  DROP CONSTRAINT ck_notification_outbox_outbox_status;

ALTER TABLE public.notification_outbox
  ADD CONSTRAINT ck_notification_outbox_outbox_status
  CHECK (status IN ('pending', 'sending', 'sent', 'failed', 'expired'));

CREATE INDEX ix_outbox_claim
  ON public.notification_outbox (scheduled_at)
  WHERE status IN ('pending', 'sending');

COMMENT ON COLUMN public.notification_outbox.payload_expires_at
  IS 'Auth-mail credential expiry; NULL for clinic mail. Worker must never send after this.';
COMMENT ON COLUMN public.notification_outbox.payload_scrubbed_at
  IS 'Set when body is blanked; retention and audit rely on it.';
```

Downgrade: drop the index, drop the four columns, restore the original three-value CHECK.
It must fail loudly (not silently delete) if any row has `status IN ('sending','expired')`;
the downgrade first maps `sending → pending` and `expired → failed` in the same transaction,
then restores the constraint. This is data-normalising but not destructive.

**5.2 F9 enqueue function (Slice C, same migration)**

```sql
CREATE OR REPLACE FUNCTION app.auth_enqueue_email(
    p_recipient_email text,
    p_subject         text,
    p_body            text,
    p_kind            text,
    p_dedupe_key      text,
    p_payload_expires_at timestamptz
) RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
BEGIN
    IF p_kind NOT IN ('password_reset', 'email_verification') THEN
        RAISE EXCEPTION 'unsupported auth mail kind' USING ERRCODE = '22023';
    END IF;
    IF length(p_recipient_email) > 320 OR length(p_subject) > 200
       OR length(p_kind) > 60 OR length(p_dedupe_key) > 160
       OR length(p_body) > 20000 THEN
        RAISE EXCEPTION 'auth mail field too long' USING ERRCODE = '22001';
    END IF;
    IF p_payload_expires_at IS NULL
       OR p_payload_expires_at <= now()
       OR p_payload_expires_at > now() + interval '45 minutes' THEN
        RAISE EXCEPTION 'invalid auth mail expiry' USING ERRCODE = '22007';
    END IF;

    -- One live auth link per recipient+kind.
    UPDATE public.notification_outbox
       SET status = 'expired',
           body = '',
           payload_scrubbed_at = now()
     WHERE recipient_email = p_recipient_email
       AND kind = p_kind
       AND clinic_id IS NULL
       AND status = 'pending';

    INSERT INTO public.notification_outbox
        (clinic_id, kind, recipient_email, subject, body, dedupe_key,
         scheduled_at, status, attempts, payload_expires_at)
    VALUES
        (NULL, p_kind, p_recipient_email, p_subject, p_body, p_dedupe_key,
         now(), 'pending', 0, p_payload_expires_at)
    ON CONFLICT (dedupe_key) DO NOTHING;
END;
$$;

ALTER FUNCTION app.auth_enqueue_email(text, text, text, text, text, timestamptz) OWNER TO clinicflow_definer;
REVOKE ALL ON FUNCTION app.auth_enqueue_email(text, text, text, text, text, timestamptz) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.auth_enqueue_email(text, text, text, text, text, timestamptz) TO clinicflow_app;
```

F9 supersedes the *queued mail*, not the credential. Token invalidation stays in
`create_auth_token`: the caller must issue/consume the token first, then enqueue. If a future
caller invokes F9 alone, an older token can remain valid until its own expiry. This is stated
in the function comment and asserted by E8.

**5.3 Application changes (Slice D; no DDL)**

| File | Change |
|---|---|
| `backend/app/services/auth.py:192-211` | `create_auth_token` returns `(raw_token, expires_at)`; keep the existing prior-token supersede (`L194-202`), now running with trusted context (SR-05); do not duplicate it |
| `backend/app/services/auth.py:221-262` | `reset_password` / `verify_email` call F5/F6 (SR-05), not ORM check-then-write |
| `backend/app/api/v1/auth.py:116-138`, `:155-175` | Pass `payload_expires_at` and a hashed dedupe key; remove `f"...:{token}"` |
| `backend/app/services/notifications.py:23-48` | `enqueue_email` keeps its clinic-mail signature; auth callers use a new `enqueue_auth_email(...)` that executes F9. Do **not** loosen the clinic path |
| `backend/app/services/notifications.py:232-264` | Replace ORM loop with `outbox_claim` → send → `outbox_complete` / `outbox_fail`; never mutate outbox rows directly |
| `backend/app/services/notifications.py:267-320` | Move reminder selection/insert into `app.queue_due_reminders`; keep a thin wrapper |
| `backend/app/tasks/email.py` | Add `sanitize_error()`; never log `body`; add an SMTP transport selected by `EMAIL_TRANSPORT` (default `file` outside production). Production transport is a **deployment dependency** for enabling the worker |
| `backend/app/worker.py` | Call sweep + reminders + claim; use the worker engine; no request-role session |
| `backend/app/core/config.py` | `worker_enabled`, `outbox_v2_enabled`, `database_worker_url`, `email_transport`; all default to the safe/off value |

Feature flags: `OUTBOX_V2_ENABLED` (routes choose F9/hashed key) and `WORKER_ENABLED`
(worker loop active), both default **false**. The DDL is inert while they are off.

**5.4 Retention / scrub rules**

| Row state | `body` | Kept until |
|---|---|---|
| `pending`/`sending`, before expiry | plaintext | sent, failed, or `payload_expires_at` |
| `sent` | blanked in the `outbox_complete` UPDATE | purged 30 days after `sent_at` |
| `expired` | blanked by sweep or supersede | purged 30 days after `payload_scrubbed_at` |
| `failed` (5 attempts or past expiry) | blanked in `outbox_fail` | purged 30 days after `payload_scrubbed_at` |
| clinic mail (`payload_expires_at IS NULL`) | unchanged; may contain appointment details but **no auth token** | purged 30 days after `sent_at` |

**6. Failure modes and rollback**

| Failure | Detection | Reversal |
|---|---|---|
| F9 rejects a valid enqueue (bad expiry/kind) | HTTP 500 on forgot/resend; log shows the SQL error code | Fix caller; F9 text is in one migration; flag `OUTBOX_V2_ENABLED=false` restores the old path (which fails under RLS - mail is already broken, so no regression) |
| Body scrubbed before the send | Reset link arrives empty; E2E test | Disable `OUTBOX_V2_ENABLED`; re-issue token; investigate ordering |
| Sweep deletes rows still needed | Support cannot find a recent mail | Lower retention only in probe; restore from backup if production (not authorized here) |
| Claim lease too short → duplicate sends | Duplicate e-mail reports; `sent` count > unique tokens | Raise lease; duplicates are at-least-once by design |
| Expiry gate wrong → expired link sent | E2E "expired token is never sent" test | Fix comparison; no data loss |
| Failed rows keep body | E2/E4 query finds `body <> ''` with `status='failed'` | Fix `outbox_fail`; sweep scrubs |
| Worker has no production transport | Queue depth grows; no `sent` rows | Do not enable `WORKER_ENABLED` in production until the transport is approved |

Worst case: all auth mail stops or duplicates. Detection: queue depth, `sent/expired` counters,
and the E2E reset test. Rollback: flags off, then the C migration downgrade (schema only; D is
code).

**7. Acceptance tests** (all `NOT RUN`; E1-E7 are the B3 criteria)

| ID | Case | Level |
|---|---|---|
| E1 | `SELECT dedupe_key FROM notification_outbox` never contains the raw token (regex scan across a seeded run) | L1 DB |
| E2 | After `outbox_complete`, `body=''`, `payload_scrubbed_at IS NOT NULL`, `sent_at` set - all in one statement | L4 worker |
| E3 | `pending` auth row with `payload_expires_at < now()` → sweep sets `expired` and blanks body; never sent | L4 |
| E4 | Sender raises with the reset URL in the message → `last_error` has no URL/token, ≤ 500 chars; logs have no body | L0/L4 |
| E5 | Failed send increments `attempts`; `auth_tokens.expires_at` unchanged | L1/L4 |
| E6 | Two connections: reader sees either pre-send plaintext+pending or post-send blank+sent; never blank+pending | L4 concurrency |
| E7 | Backdated sent/expired/failed rows older than 30 days are purged (probe DB only) | L1 |
| E8 | A second forgot-password supersedes the first pending row and invalidates the first token | L3 HTTP + L1 |
| E9 | `outbox_claim(10)` from two connections returns disjoint ids | L4 concurrency |
| E10 | A `sending` row with `claimed_at` older than the lease returns to `pending` | L4 |
| E11 | Expired auth row is never handed to the sender | L4 |
| E12 | Clinic reminder mail still enqueues and sends; no auth token in it | L4 |
| E13 | `last_error` cannot exceed 500 chars; `sanitize_error(None)` is safe | L0 |

**8. Dependencies:** SR-04 (claim functions/worker role) must land in the same Slice C for
the schema to be usable; SR-05 supplies the expiry/consumption semantics that E8 depends on.
SR-08 is not a dependency but becomes more important once F9 exists.

**9. Effort and diff bound:** **L**. 1 migration + ≤ 7 files (`auth.py`, `api/v1/auth.py`,
`notifications.py`, `tasks/email.py`, `worker.py`, `config.py`, tests), ≤ 500 changed lines,
≤ 12 new tests.

**10. Approval owner:** **Security + Architecture** (this is the B3 decision record).
---

### 4.4 SR-04 - Worker visibility and claim path

**1. Problem**

| Ref | Defect | Label |
|---|---|---|
| `backend/app/worker.py:20-30` | Worker opens `SessionLocal` (the request/runtime role) with no user or clinic context | `READ` |
| §2.2 | With no context the worker sees 0 rows in `users`, `auth_tokens`, `notification_outbox`; therefore **all** mail, including clinic reminders, is silently unsent | `EXECUTED` |
| Catalog | No `clinicflow_worker` role exists; `clinicflow_app` is NOLOGIN and `clinicflow_rls_runtime` is its only login | `EXECUTED` |
| Catalog | `clinicflow_definer` has **no** `SELECT/UPDATE/DELETE` on `notification_outbox` (only column `INSERT`); claim/complete/fail/sweep would fail `42501` even if written | `EXECUTED` |
| `ec102d445fbc:437` | `outbox_isolation` requires `clinic_id = current_clinic_id() AND current_clinic_id() IS NOT NULL`, so auth rows are invisible to the request role | `READ` |

**2. Threat and blast radius**

Today the worker is harmless but useless. The obvious "fix" - give the runtime role a context
or an outbox policy that exposes NULL-clinic rows - would let **any** request-path code read
every reset token and every clinic's mail. The worker must be able to see auth rows and
tenant mail without the request role gaining either. Blast radius of a compromised worker
credential after the fix: it can call five functions, claim queued mail, and send it. It cannot
read `users`, `auth_tokens`, `patients`, or arbitrary audit data. It can read the body of mail
it claims (inherent to sending).

**3. Options**

| Option | Mechanism | Verdict |
|---|---|---|
| **O1 - dedicated role + definer claim functions** | `clinicflow_worker` LOGIN, zero table grants, `EXECUTE` only on `outbox_claim/complete/fail/sweep` and `queue_due_reminders`; functions owned by `clinicflow_definer` | **Recommended** |
| O2 - grant the worker `SELECT/UPDATE` on the outbox and add an outbox policy for NULL clinic | Worker reads rows directly | Rejected: exposes every auth body and every clinic's mail to a second role; a policy exception for NULL clinic weakens the invariant SR-04 is meant to preserve |
| O3 - run the worker as `clinicflow_definer` | Reuse the BYPASSRLS role | Rejected: a worker compromise becomes full-DB read/write; BYPASSRLS is exactly the privilege the worker must not have |
| O4 - keep the app role and synthesize context | Worker sets a service user / clinic | Rejected: no such identity exists; a synthetic clinic admin would grant tenant-wide reads and is forgeable anyway |
| O5 - remote mail service | Move rendering/sending out of the DB path | Rejected for this slice: larger surface, no repository support; note as a future architecture option |

**4. Recommendation**

**O1.** The worker gets *less* privilege than the request role, not more. Every privileged read
is a named function with a narrow return shape; the only table-level widening is on
`clinicflow_definer` (the role that already has BYPASSRLS), not on the worker and not on
`clinicflow_app`. The request role's inability to see NULL-clinic rows is preserved and tested.

**5. Exact proposed change set** (Slice C, same migration as SR-03 schema:
`b2d5f8a13c32_stage4c_outbox_worker_schema.py`)

**5.1 Role and grants (proposal, NOT EXECUTED)**

```sql
-- Role is created without a password; the deployment secret is applied out-of-band.
CREATE ROLE clinicflow_worker
  LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

GRANT USAGE ON SCHEMA public TO clinicflow_worker;

-- Definer needs the outbox DML it does not have today. DELETE is only for the 30-day purge.
GRANT SELECT, UPDATE, DELETE ON TABLE public.notification_outbox TO clinicflow_definer;
-- Verify (do not blindly grant) existing SELECT on appointments/patients/clinics at implementation:
-- SELECT has_table_privilege('clinicflow_definer','public.appointments','SELECT');

REVOKE ALL ON FUNCTION app.outbox_claim(integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION app.outbox_complete(uuid) FROM PUBLIC;
REVOKE ALL ON FUNCTION app.outbox_fail(uuid, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION app.outbox_sweep(integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION app.queue_due_reminders(integer) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION app.outbox_claim(integer)        TO clinicflow_worker;
GRANT EXECUTE ON FUNCTION app.outbox_complete(uuid)        TO clinicflow_worker;
GRANT EXECUTE ON FUNCTION app.outbox_fail(uuid, text)      TO clinicflow_worker;
GRANT EXECUTE ON FUNCTION app.outbox_sweep(integer)        TO clinicflow_worker;
GRANT EXECUTE ON FUNCTION app.queue_due_reminders(integer) TO clinicflow_worker;
```

**No** `GRANT clinicflow_app TO clinicflow_worker`; **no** table grants to the worker; **no**
`BYPASSRLS`.

Migration drift assertions (raise and abort if false): worker role exists and is not a member
of `clinicflow_app`/`clinicflow_definer`; worker has zero table privileges in `public`;
`clinicflow_definer` owns all five functions; none is executable by `PUBLIC`.

**5.2 Function contracts**

| Function | Signature | Returns / writes |
|---|---|---|
| `app.outbox_claim` | `(p_limit integer DEFAULT 25) RETURNS TABLE(id uuid, recipient_email text, subject text, body text, kind text, attempts integer, payload_expires_at timestamptz)` | `UPDATE ... SET status='sending', claim_id=gen_random_uuid(), claimed_at=now()` over `FOR UPDATE SKIP LOCKED` candidates (`status='pending'`, `scheduled_at<=now()`, not expired), ordered by `scheduled_at`, capped at 100 |
| `app.outbox_complete` | `(p_id uuid) RETURNS boolean` | one `UPDATE`: `status='sent'`, `sent_at=now()`, `body=''`, `payload_scrubbed_at=now()`, `attempts=attempts+1`, clear claim, `WHERE id=p_id AND status='sending'` |
| `app.outbox_fail` | `(p_id uuid, p_error text) RETURNS boolean` | `attempts+1`; `last_error` redacted/500 chars; `status` = `failed` at 5 attempts, else `expired` if past `payload_expires_at`, else `pending` with `scheduled_at = now() + min(30, 2^(attempts+1)) minutes`; body/`payload_scrubbed_at` set when failed/expired; clear claim |
| `app.outbox_sweep` | `(p_lease_seconds integer DEFAULT 600) RETURNS TABLE(reclaimed integer, expired integer, purged integer)` | (1) `sending` older than lease → `pending`; (2) `pending/sending/failed` past `payload_expires_at` → `expired` + blank body; (3) delete `sent/failed/expired` older than 30 days |
| `app.queue_due_reminders` | `(p_hours_ahead integer DEFAULT 24) RETURNS integer` | reproduces `notifications.py:267-320` (confirmed appointments in the window, patient e-mail present, clinic resolved) as one `INSERT ... SELECT ... ON CONFLICT (dedupe_key) DO NOTHING`, preserving the existing dedupe key; returns inserted count |

All five are `SECURITY DEFINER`, `SET search_path = pg_catalog, public`, owned by
`clinicflow_definer`, with `REVOKE ALL ... FROM PUBLIC`. `outbox_claim` is `VOLATILE`;
`queue_due_reminders` is `VOLATILE`. Ownership is set explicitly in the same migration
(creation by the migration role would otherwise leave it as `clinicflow_test_admin`):

```sql
ALTER FUNCTION app.outbox_claim(integer)        OWNER TO clinicflow_definer;
ALTER FUNCTION app.outbox_complete(uuid)        OWNER TO clinicflow_definer;
ALTER FUNCTION app.outbox_fail(uuid, text)      OWNER TO clinicflow_definer;
ALTER FUNCTION app.outbox_sweep(integer)        OWNER TO clinicflow_definer;
ALTER FUNCTION app.queue_due_reminders(integer) OWNER TO clinicflow_definer;
```

**5.3 Worker runtime (Slice C/D)**

| File | Change |
|---|---|
| `backend/app/core/config.py` | `worker_enabled: bool = False`, `database_worker_url: str \| None = None` |
| `backend/app/db/session.py` | `worker_engine` / `WorkerSessionLocal` built only from `database_worker_url`; **no fallback** to `database_url` |
| `backend/app/worker.py` | `if settings.worker_enabled and not settings.database_worker_url: raise RuntimeError`; tick = `outbox_sweep` → `queue_due_reminders` → loop `outbox_claim` → send → `outbox_complete`/`outbox_fail`; keep the advisory lock |
| Deployment | `DATABASE_WORKER_URL` is a new secret/DSN (out of scope here; required before `WORKER_ENABLED=true` in any shared environment) |

**6. Failure modes and rollback**

| Failure | Detection | Reversal |
|---|---|---|
| Missing `database_worker_url` | Worker exits at startup with an explicit message | Set the DSN or leave `WORKER_ENABLED=false` |
| Worker cannot `EXECUTE` (grant typo) | First tick logs `42501`; zero sent | Re-run grants; functions/migration stay |
| Definer lacks outbox `SELECT/UPDATE` | `outbox_claim` raises `42501` | Add the grant (already in the migration) |
| Claim does not skip locked rows | Duplicate sends under two workers; E9 fails | Fix function; no data loss |
| Lease too short | Duplicate sends after restart | Raise `p_lease_seconds` |
| Sweep purges too much | Missing history | Restore from backup (production), adjust retention |
| Worker role compromised | Anomalous mail volume | Revoke `CONNECT`/`EXECUTE`, rotate DSN; worker cannot read tenant tables by design |

Worst case: mail stops (if grants are wrong) or duplicates (if claiming is wrong). Detection:
tick logs (`claimed/completed/failed/expired/purged`), queue depth, E9/E10. Rollback: flags
off, then downgrade C (drops functions and role, restores outbox grants/columns).

**7. Acceptance tests** (all `NOT RUN`)

| ID | Case | Level |
|---|---|---|
| W-01 | `has_table_privilege('clinicflow_worker', <each public table>, 'SELECT/INSERT/UPDATE/DELETE')` is false for all | L1 DB |
| W-02 | `clinicflow_worker` is not a member of `clinicflow_app` or `clinicflow_definer` | L1 |
| W-03 | Worker `SELECT * FROM notification_outbox` → `42501`; request role still sees 0 auth rows | L1 |
| W-04 | Worker `EXECUTE outbox_claim(25)` returns only due, unexpired, pending rows | L1 |
| W-05 | Two worker connections get disjoint claims | L4 concurrency |
| W-06 | `outbox_complete` blanks the body and marks sent in one statement | L4 |
| W-07 | `outbox_fail` redacts the error and applies the backoff/expiry branches | L1 |
| W-08 | Sweep reclaims a stale `sending` row, expires old auth rows, purges 31-day-old rows | L1 |
| W-09 | `queue_due_reminders` inserts the expected reminders across two tenants and is idempotent on re-run | L1 |
| W-10 | Full E2E: forgot → claim → send → scrub → token works once → second use fails | L4 |
| W-11 | `WORKER_ENABLED=true` with no worker DSN exits non-zero | L0 process |

**8. Dependencies:** SR-03 schema (same migration) and SR-03 F9 (auth mail must exist before
claiming it). SR-05 is not required for the worker to function, but E2E reset tests need it.

**9. Effort and diff bound:** **L**. Same migration as SR-03 plus `worker.py`,
`db/session.py`, `config.py`, tests; ≤ 6 files, ≤ 350 changed lines (excluding SQL).

**10. Approval owner:** **Security + Architecture**.

---

### 4.5 SR-05 - Pre-login identity/issuance restoration

**1. Problem**

| Ref | Defect | Label |
|---|---|---|
| `backend/app/services/auth.py:107-111` | Register checks duplicates with `select(User).where(email)`; `users_read_self` (`ec102d445fbc:468-471`) returns 0 rows without a matching context, so the check always passes | `READ` |
| `backend/app/services/auth.py:112-120` | `db.add(User)` / `flush()` needs `INSERT ON users`; `users` has only `users_read_self` and `users_update_self` policies - **no INSERT policy** - so register is denied | `READ` |
| `backend/app/services/tenancy.py:80` | `get_clinic_by_slug` runs under `clinic_isolation` (`ec102d445fbc:168-180`), which requires an existing membership; a registrant has none, so the clinic is never found | `READ` |
| `backend/app/services/auth.py:133` | `create_session` inserts `auth_sessions`, whose policy needs `user_id = current_user_id()`; no context is set after the insert | `READ` |
| `backend/app/services/auth.py:214-218` | `request_password_reset` selects `users` by e-mail with no context → always `None`; forgot-password silently sends nothing | `READ` |
| `backend/app/services/auth.py:221-241` | `reset_password` selects `auth_tokens` (owner-only policy) and `users` with no context → always "invalid or expired" | `READ` |
| `backend/app/services/auth.py:244-262` | `verify_email` has the same context defect | `READ` |
| `backend/app/services/auth.py:194-202` | `create_auth_token` already supersedes prior unused tokens, but the `UPDATE` affects 0 rows without context | `READ` |
| `backend/app/api/v1/auth.py:119-137` | After the service returns a token, the route re-selects `users` to build the body; with no context `user is None`, so even a successful token is not enqueued | `READ` |
| `backend/app/api/v1/auth.py:160-175` | `resend-verification` has a real user from the JWT but enqueues a NULL-clinic row, which `outbox_isolation` rejects → 500 | `READ` + `DERIVED` |

**2. Threat and blast radius**

The current state is a broken-feature risk, not an exploit: registration, password reset, and
verification do not work, and the failure mode is a generic message, so it is easy to miss.
The insecure "fix" is to grant `INSERT users`, `UPDATE users` broadly, or to set
`app.allow_user_security_update` from route code - that reintroduces the escalation paths Stage
4a closed. The design must restore the flows without giving the request role any new table
write. If F4 is careless, it becomes an account-enumeration oracle; the HTTP response must stay
generic (SR-08 covers abuse rate).

**3. Options**

| Option | Mechanism | Verdict |
|---|---|---|
| **O1 - four narrow definer functions + trusted context reconstruction** | F3 insert, F4 lookup, F5 reset, F6 verify; one read-only clinic lookup for registration; set context only from a definer return value | **Recommended** |
| O2 - grant `INSERT/UPDATE` on `users` to the app role and use ORM | Reopen R9/R10 | Rejected: directly undoes 4a; the guard trigger and policies cannot distinguish register from escalation |
| O3 - service-account session / superuser DSN for auth routes | Route connects as a privileged role | Rejected: same blast radius as O2, plus a new DSN and role |
| O4 - synchronous user creation in a separate admin service | Out of process | Rejected: no such service; larger operational surface |
| O5 - disable register/reset/verify and document | Remove the routes | Rejected: breaks the product; acceptable only as a temporary kill switch during rollout |

**4. Recommendation**

**O1**, with one added read-only function (`app.auth_clinic_id_by_slug`) beyond F1-F19. Every
write is a single definer function; the route sets `user`/`clinic` context only from a value the
definer just returned. `create_auth_token` keeps its existing (already-correct) supersede
behaviour, now running with trusted context. F5/F6 make consumption atomic and remove the
`allow_user_security_updates` GUC from the reset/verify path.

**5. Exact proposed change set** (Slice E, migration `c3e6a9b24d43_stage4d_prelogin_functions.py`,
`down_revision = "b2d5f8a13c32"`)

**5.1 Functions (proposal, NOT EXECUTED)**

```sql
-- F3: create an unverified, active user. No role/verification parameters exist.
CREATE OR REPLACE FUNCTION app.auth_register_user(
    p_email text, p_password_hash text, p_full_name text, p_phone text
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE v_id uuid;
BEGIN
    INSERT INTO public.users (email, password_hash, full_name, phone, is_verified, is_active)
    VALUES (lower(btrim(p_email)), p_password_hash, btrim(p_full_name), p_phone, false, true)
    RETURNING id INTO v_id;
    RETURN v_id;
END; $$;

-- F4: identity lookup for forgot-password / duplicate check. Returns no credential material.
CREATE OR REPLACE FUNCTION app.auth_user_id_by_email(p_email text)
RETURNS TABLE(user_id uuid, is_active boolean)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
    SELECT u.id, u.is_active FROM public.users u WHERE u.email = lower(btrim(p_email));
$$;

-- F5: atomic single-use password reset. Consumes the token and rotates the password.
CREATE OR REPLACE FUNCTION app.auth_consume_password_reset(
    p_token_hash text, p_new_password_hash text
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE v_user uuid;
BEGIN
    UPDATE public.auth_tokens
       SET used_at = now()
     WHERE token_hash = p_token_hash
       AND purpose = 'password_reset'
       AND used_at IS NULL
       AND expires_at > now()
    RETURNING user_id INTO v_user;

    IF v_user IS NULL THEN
        RAISE EXCEPTION 'invalid or expired token' USING ERRCODE = '22023';
    END IF;

    UPDATE public.users
       SET password_hash = p_new_password_hash, updated_at = now()
     WHERE id = v_user AND is_active;

    UPDATE public.auth_sessions
       SET revoked_at = now()
     WHERE user_id = v_user AND revoked_at IS NULL;

    RETURN v_user;
END; $$;

-- F6: atomic single-use e-mail verification.
CREATE OR REPLACE FUNCTION app.auth_consume_email_verification(p_token_hash text)
RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE v_user uuid;
BEGIN
    UPDATE public.auth_tokens
       SET used_at = now()
     WHERE token_hash = p_token_hash
       AND purpose = 'email_verification'
       AND used_at IS NULL
       AND expires_at > now()
    RETURNING user_id INTO v_user;

    IF v_user IS NULL THEN
        RAISE EXCEPTION 'invalid or expired token' USING ERRCODE = '22023';
    END IF;

    UPDATE public.users SET is_verified = true, updated_at = now() WHERE id = v_user;
    RETURN v_user;
END; $$;

-- F20 (new, read-only): resolve an active clinic slug for registration.
CREATE OR REPLACE FUNCTION app.auth_clinic_id_by_slug(p_slug text)
RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$
    SELECT c.id FROM public.clinics c
     WHERE c.slug = btrim(p_slug) AND c.status = 'active';
$$;

ALTER FUNCTION app.auth_register_user(text, text, text, text)  OWNER TO clinicflow_definer;
ALTER FUNCTION app.auth_user_id_by_email(text)                  OWNER TO clinicflow_definer;
ALTER FUNCTION app.auth_consume_password_reset(text, text)      OWNER TO clinicflow_definer;
ALTER FUNCTION app.auth_consume_email_verification(text)        OWNER TO clinicflow_definer;
ALTER FUNCTION app.auth_clinic_id_by_slug(text)                 OWNER TO clinicflow_definer;

REVOKE ALL ON FUNCTION app.auth_register_user(text, text, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION app.auth_user_id_by_email(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION app.auth_consume_password_reset(text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION app.auth_consume_email_verification(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION app.auth_clinic_id_by_slug(text) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION app.auth_register_user(text, text, text, text) TO clinicflow_app;
GRANT EXECUTE ON FUNCTION app.auth_user_id_by_email(text)                  TO clinicflow_app;
GRANT EXECUTE ON FUNCTION app.auth_consume_password_reset(text, text)      TO clinicflow_app;
GRANT EXECUTE ON FUNCTION app.auth_consume_email_verification(text)        TO clinicflow_app;
GRANT EXECUTE ON FUNCTION app.auth_clinic_id_by_slug(text)                 TO clinicflow_app;
```

**5.2 Trigger change (same migration)**

`app.guard_user_security_columns` currently allows a security-column update when the GUC
`app.allow_user_security_update = 'on'` (`b4e7c2a91d38:172`), which any runtime session can
set. Replace that branch with an unforgeable one: `current_user = 'clinicflow_definer'`. Inside
a `SECURITY DEFINER` function `current_user` is the owner, so F2/F5/F6 are allowed and the app
role is not. After E, the only callers of `allow_user_security_updates` are gone
(`auth.py:233,256` are replaced by F5/F6), so the helper and the GUC branch can be deleted in
the same slice. The existing tests that exercise the GUC path
(`tests/test_authorization_escalation.py:118-128`) must be rewritten to prove the definer path
and the absence of the GUC path - not deleted or skipped.

**5.3 Route/service changes**

| File | Change |
|---|---|
| `backend/app/services/auth.py:107-135` | `register`: F3 → `set_user_context(new_id)` → if `clinic_slug`: F20 → `set_clinic_context(clinic_id)` → existing `find_or_create_patient` / `ensure_patient_membership` → `create_session`; map unique violation to `EMAIL_TAKEN` |
| `backend/app/services/auth.py:214-218` | `request_password_reset`: F4; return `None` for missing/inactive; no direct `users` SELECT |
| `backend/app/api/v1/auth.py:119-137` | Trust the service's `(user_id, email, full_name)` or re-read with the context just set; do not re-select `users` without context |
| `backend/app/services/auth.py:221-241` | `reset_password`: F5; map `22023` to the existing validation error; remove `allow_user_security_updates` |
| `backend/app/services/auth.py:244-262` | `verify_email`: F6; same mapping |
| `backend/app/api/v1/auth.py:154-176` | Resend: `create_auth_token` (context from JWT) → F9 with `payload_expires_at` |
| `backend/app/core/config.py` | `prelogin_functions_enabled: bool = False` (route-level kill switch) |

**6. Failure modes and rollback**

| Failure | Detection | Reversal |
|---|---|---|
| F3 allows an unintended column default (e.g. `is_active=true` is intended, but role is not) | Schema test asserts the function has no role/verification parameter; row inspection | Fix function; downgrade E |
| F5 consumes the token but the password update fails | Transaction rolls back; replay test | Fix function; no partial state by construction |
| Trigger change blocks F2 login updates | Login test fails `42501` | Revert the trigger branch in E; login recovers |
| F4 becomes an enumeration oracle via timing/response | Compare unknown vs known e-mail responses; assert identical body/status | Fix route; F4 itself returns only id/active |
| Registration with a clinic slug creates a membership in the wrong clinic | Cross-tenant test asserts `clinic_id` equals the slug's clinic | Fix F20/context; disable `clinic_slug` via flag |
| Route flag off after rollout | Register/reset return 503 | Re-enable flag; functions remain |

Worst case: registration or reset fails for everyone (visible immediately in E2E tests) or a
membership is attached to the wrong clinic (caught by the cross-tenant test). Rollback: flag off
+ downgrade E.

**7. Acceptance tests** (all `NOT RUN`)

| ID | Case | Level |
|---|---|---|
| P-01 | Register: 201, user `is_verified=false`, no direct `users` INSERT by the app role | L3 + L1 |
| P-02 | Duplicate e-mail: 409 `EMAIL_TAKEN`; concurrent duplicate yields one row | L3 + L2 |
| P-03 | Register with clinic slug: patient + membership in that clinic only | L3 + L1 |
| P-04 | Forgot: known e-mail enqueues one auth row with hashed dedupe key; unknown e-mail returns the same generic response and enqueues nothing | L3 + L1 |
| P-05 | Reset: correct token changes the password, revokes sessions, single-use; second use 400 | L3 |
| P-06 | Concurrent reset with the same token: exactly one succeeds | L4 |
| P-07 | Verify: token sets `is_verified=true`, single-use | L3 |
| P-08 | `auth_user_id_by_email` returns no `password_hash` and no other columns | L1 |
| P-09 | App role cannot `UPDATE users SET is_verified=...` even on its own row after E (the trigger allows only `clinicflow_definer`); the table-level UPDATE grant remains until R10 | L1 |
| P-10 | F5/F6 run with `current_user='clinicflow_definer'` and the trigger permits only that path | L1 |
| P-11 | Resend-verification no longer 500s; exactly one pending auth row | L3 |

**8. Dependencies:** SR-03 F9 + SR-04 worker for end-to-end mail; SR-02a not required.
R9/R10 revokes (Slice F) must **not** be attempted before P-01/P-05/P-07 pass under
`clinicflow_rls_runtime`.

**9. Effort and diff bound:** **L**. 1 migration + `services/auth.py`, `api/v1/auth.py`,
`core/config.py`, tests; ≤ 6 files, ≤ 300 changed lines.

**10. Approval owner:** **Security + Architecture**.
---

### 4.6 SR-06 - R9-R13 revocation readiness

**1. Problem**

| Ref | Defect | Label |
|---|---|---|
| §2.1 B3 | `INSERT users`, `UPDATE users`, `UPDATE clinics`, `INSERT notification_outbox`, `SELECT/UPDATE notification_outbox` remain granted to `clinicflow_app` | `EXECUTED` |
| `d9c2e4b17f60:39-43` | R14 was left because removing it breaks `audit_isolation`; the same "no replacement yet" logic applies to R9-R13 | `READ` |
| Design §17.5 | Each of R9-R13 has a named replacement function or role; none exists in the live database | `READ` |
| Test suite | No runtime test proves a revoke is safe **and** reversible; the downgrade test is informational (`tests/test_rls_migration.py:197-209`) | `READ` |

**2. Threat and blast radius**

These grants are the remaining broad write paths: direct user creation, direct user update
(including security columns if the trigger's GUC is set), clinic update (currently a silent
0-row no-op), and arbitrary outbox insert/read/update. A request-path compromise can write any
of them within RLS. Revoking early - before the replacement is verified under
`clinicflow_rls_runtime` - silently breaks registration, login, password reset, clinic
settings, and all mail. That is why this design **defers all five** and records the exact
evidence each needs.

**3. Options**

| Option | Mechanism | Verdict |
|---|---|---|
| **O1 - per-grant gated revoke, one migration each** | Revoke only after the named replacement passes runtime + downgrade evidence; restore on downgrade | **Recommended** |
| O2 - revoke R9-R13 now in one migration | "Least privilege immediately" | Rejected: breaks register/reset/clinic/mail with no replacement; violates the no-unreviewed-revoke rule |
| O3 - keep grants indefinitely and document | No revokes | Rejected: leaves the broad write path forever; accepted only per-row until the named gate passes |
| O4 - revoke at the role level (drop `clinicflow_app` DML) | Blanket | Rejected: same as O2 but larger; also removes grants that must stay (SELECT on most tables) |

**4. Recommendation**

**O1.** Each revoke is its own migration with its own `down_revision`, its own evidence row,
and its own gate (G-7). No slice may bundle two revokes. R14 is the only near-term revoke and
it lives in Slice B with SR-02a, because its replacement (F11) already exists.

**5. Exact proposed change set** (Slice F; **not authorised**, listed for completeness)

| Revoke | Replacement | Evidence required before the revoke | Priority | Proposed migration | Approval |
|---|---|---|---|---|---|
| **R9** `INSERT ON users` | F3 (Slice E), F16/F17 (4b) | P-01/P-02/P-03 green; `has_table_privilege('clinicflow_app','users','INSERT')` false; no `INSERT INTO users` in app code or tests except through F3/F16/F17 | P1 | `d4f7b0c35e54_revoke_r9_users_insert.py` | Security + Architecture |
| **R10** `UPDATE ON users` | F2 (exists), F5/F6 (Slice E) | P-05/P-07/P-10 green; E has already removed the GUC branch from `guard_user_security_columns` and the `allow_user_security_updates` helper; profile updates still work (see open decision D-04: column-scoped `UPDATE (full_name, phone)` or a profile function) | P1 | `e5a8c1d46f65_revoke_r10_users_update.py` | Security + Architecture |
| **R11** `UPDATE ON clinics` | F18 (4b) | F18 tests green; `PATCH /clinic` returns the updated row instead of 0 rows; clinic `status`/`slug` unchanged by the call | P1 | `f6b9d2e57a76_revoke_r11_clinics_update.py` | Security + Architecture |
| **R12** `INSERT ON notification_outbox` | F9 (C/D) + F19 (Stage 6) | E1-E12 green for auth mail **and** F19 tests green for clinic mail; no `pg_insert(NotificationOutbox)` left in request code | P2 | `a7c0e3f68b87_revoke_r12_outbox_insert.py` | Security + Architecture |
| **R13** `SELECT, UPDATE ON notification_outbox` | Worker claim (Slice C) | W-01..W-10 green; request role reads 0 outbox rows; worker sends without table grants | P2 | `b8d1f4a79c98_revoke_r13_outbox_select_update.py` | Security + Architecture |
| **R14** `SELECT ON platform_admins` | F11 (exists) | B-01/B-02/B-06 green after the policy swap | P0 | `a1c4e7f90b21_stage4b_audit_decouple.py` (Slice B) | Security + Architecture |

Each migration's SQL is the corresponding statement, and nothing else:

```sql
-- One statement per file. Shown as proposals; NONE EXECUTED.
REVOKE INSERT ON TABLE public.users FROM clinicflow_app;                    -- R9
REVOKE UPDATE ON TABLE public.users FROM clinicflow_app;                    -- R10
REVOKE UPDATE ON TABLE public.clinics FROM clinicflow_app;                  -- R11
REVOKE INSERT ON TABLE public.notification_outbox FROM clinicflow_app;      -- R12
REVOKE SELECT, UPDATE ON TABLE public.notification_outbox FROM clinicflow_app; -- R13
```

Rules that must hold for every row:

1. The pre-flight test **passes on the current head** and is re-run immediately before the
   revoke.
2. The downgrade restores exactly the privilege that was removed (table or column level, with
   the same grant option state). No downgrade may "restore everything".
3. The revoke migration contains no policy change, no function change, and no data change.
4. A failed post-revoke smoke (register/reset/clinic/mail) triggers the downgrade in the same
   window; do not "fix forward" by re-granting in a second migration.

**6. Failure modes and rollback**

| Failure | Detection | Reversal |
|---|---|---|
| Revoke lands before the replacement | Smoke fails immediately (register 500, reset 400, mail 0) | Run the downgrade; the grant returns |
| Replacement only works for one tenant | Cross-tenant test fails | Downgrade; fix the function |
| R10 breaks profile updates | `PATCH /me` 42501/0 rows | Downgrade or apply the column-scoped decision D-04 |
| R12/R13 breaks the worker | Queue depth grows, `sent=0` | Downgrade; worker role is unaffected |
| Downgrade restores more than intended | `has_table_privilege` diff in the downgrade test | Fix downgrade; never rely on it until it is exact |

Worst case: a revoke removes the only write path for a user flow. Detection: the per-slice
smoke + `has_table_privilege` assertions. Rollback: one migration downgrade per grant.

**7. Acceptance tests** (all `NOT RUN`; one row per grant)

| ID | Case | Level |
|---|---|---|
| R-01 | Before: privilege present; after: `has_table_privilege` false; downgrade: present again | L1 + L2 |
| R-02 | Replacement flow still succeeds with the privilege revoked | L3 |
| R-03 | Direct SQL using the revoked privilege fails `42501` | L1 |
| R-04 | Cross-tenant replacement calls never write outside the caller's clinic | L1 |
| R-05 | No other privilege changed by the migration (`pg_class`/`pg_attribute` diff) | L2 |

**8. Dependencies:** R9/R10 depend on Slice E; R11 on 4b F18; R12 on C/D + Stage 6 F19;
R13 on C. R14 on B. **No revoke is part of this design's authorised scope.**

**9. Effort and diff bound:** **XS each**. 1 migration + 1 test file per grant, ≤ 40 changed
lines per grant, 0 application files.

**10. Approval owner:** **Security** (with Architecture for R10's column-scope decision).

---

### 4.7 SR-07 - Test architecture and evidence plan

**1. Problem**

| Ref | Defect | Label |
|---|---|---|
| `backend/tests/test_rls_migration.py:197-209` | `test_downgrade_removes_policies` is "informational"; it checks that policies exist after upgrade and explicitly does not run downgrade | `READ` |
| `backend/tests/test_rate_limit.py` | No meaningful assertion of a 429 or of per-route binding | `READ` |
| `backend/tests/test_startup.py` | No secret-validation case | `READ` |
| `backend/tests/test_stage4_functions.py` | Good F1/F2/F7/F8 coverage; no F5/F6, no worker claim, no two-connection concurrency | `READ` |
| Predecessor probes | `assert_platform_admin() IS NULL` was used as a success test; it is invalid for a `void` function (§2.2) | `EXECUTED` |
| No worker tests | No test ever runs a claim/sweep/send cycle | `READ` |

**2. Threat and blast radius**

A weak test layer is how "revoke first, discover the break in production" happens. The
existing suite proves the 4a functions in isolation but not the flows this design changes
(register/reset/worker/downgrade). Without two-connection tests, F5/F6 and the claim path can
look correct in a single-session test and still double-consume or double-send.

**3. Options**

| Option | Mechanism | Verdict |
|---|---|---|
| **O1 - five evidence levels, minimum per gate** | L0 unit, L1 DB-restricted, L2 isolated migration, L3 HTTP, L4 worker concurrency, L5 process | **Recommended** |
| O2 - only HTTP tests | Fast, but cannot prove RLS/grants/downgrade | Rejected |
| O3 - only SQL tests | Cannot prove routes/serialisation | Rejected |
| O4 - rely on the existing suite | Cheapest, but the gaps above are exactly the risky paths | Rejected |

**4. Recommendation**

**O1.** Each slice names its minimum level; a gate is not approved until every listed row has
been run **and its output inspected**. Test files are written in the implementation task, not
here (constraint 12: no test changes in this task).

**5. Exact proposed change set** (test files only, in the slice that needs them)

| File | Additions |
|---|---|
| `backend/tests/test_startup.py` | A-01..A-07 |
| `backend/tests/test_audit_isolation.py` (new) | B-01..B-10 |
| `backend/tests/test_outbox_v2.py` (new) | E1-E13, W-01..W-11 |
| `backend/tests/test_prelogin_flows.py` (new) | P-01..P-11 |
| `backend/tests/test_revokes.py` (new) | R-01..R-05, parameterised per grant |
| `backend/tests/conftest.py` | `worker_engine` fixture (worker DSN), `probe_db` fixture reuse; no changes to existing fixtures' semantics |

No test may be deleted, skipped, or weakened. If a new test is flaky, fix the test or the
design; do not add `xfail`.

**6. Failure modes and rollback**

| Failure | Detection | Reversal |
|---|---|---|
| Test needs a superuser to pass | Fixture inspection; CI runs as runtime | Rewrite the test to run as `clinicflow_rls_runtime` |
| L2 downgrade test damages the disposable head | `PROBE_DB` isolation | Recreate the probe DB; never point L2 at `clinicflow_rls_test` |
| Worker test hangs on a lock | Per-test timeout | Fix the function; do not shorten the lease in the test |
| Test asserts a message string that changes | Brittle assertion | Assert error code/status, not prose |

**7. Acceptance tests** (meta)

| ID | Case | Level |
|---|---|---|
| T-01 | Every gate row has a test ID, a level, and a recorded output | process |
| T-02 | L1 runs as `clinicflow_rls_runtime`, never `clinicflow_test_admin` | L1 |
| T-03 | L2 runs upgrade→downgrade→upgrade on `PROBE_DB` | L2 |
| T-04 | L4 uses two real connections and a fake sender | L4 |

**8. Dependencies:** none; applies to all slices.

**9. Effort and diff bound:** **M** (spread across slices). ≤ 5 test files, ≤ 60 tests, no
production code.

**10. Approval owner:** **Security** (test adequacy), Architecture (gate acceptance).

---

### 4.8 SR-08 - Auth-route abuse controls (candidate, P2)

**1. Problem**

| Ref | Defect | Label |
|---|---|---|
| `backend/app/core/rate_limit.py:232-234` | `AUTH_RATE_LIMIT`, `APPOINTMENT_RATE_LIMIT`, `PAYMENT_RATE_LIMIT` are defined but never bound to a route | `READ` |
| `backend/app/core/rate_limit.py:108-110` | Key derivation trusts the raw `X-API-Key` header; rotating it yields a new bucket, so the limiter is trivially bypassed | `READ` |
| Production middleware only | The limiter is added only when `is_production` (`app/main.py:51-52`); dev/test paths are unthrottled | `READ` |
| In-memory store | Per-process counters; N workers mean N× the limit and a restart resets it | `READ` |
| `backend/app/api/deps.py:100` | `request.state.user_id` exists only after authentication; pre-login routes have no user key | `READ` |
| `backend/tests/test_rate_limit.py` | Does not assert a 429 or per-route binding | `READ` |

**2. Threat and blast radius**

Credential stuffing against `/auth/login`, and mail flooding against `/auth/forgot-password`
and `/auth/resend-verification` (amplified by F9, which any runtime holder can already call).
A missing limit also makes F4's exists/not-exists timing easier to exploit. Blast radius:
account lockout/credential compromise and mail-provider reputation. The fix is not a
substitute for SR-01/SR-03; it reduces abuse rate only.

**3. Options**

| Option | Mechanism | Verdict |
|---|---|---|
| **O1 - defer (recommended for this design)** | Keep as a P2 decision; do not include in slices A-F | **Recommended** |
| O2 - bind the existing limiter | Per-route decorator on login/forgot/reset/verify/resend; key = normalised e-mail + client IP; ignore `X-API-Key` unless it matches a server-side registry; add `Retry-After` | Viable mini-slice **if** approved as G-8; still per-process |
| O3 - Redis/shared store | Shared counters across workers | Recommended later; new infrastructure, not in this repo |
| O4 - edge/WAF | Reverse proxy rate limit | Recommended as defence in depth; deployment-owned |
| O5 - remove `X-API-Key` keying now | Smallest change | Rejected: changes production behaviour without a replacement key; belongs with O2/O3 |

**4. Recommendation**

**Defer (O1).** Record the bypass explicitly rather than shipping a limiter that looks
stronger than it is. If the reviewer wants reset-mail protection before Stage 5, approve a
**separate** mini-slice G-8 containing O2 only (per-process, documented, with a real 429 test).
Do not silently fold O2 into Slice E; the route change and its tests need their own review.

**5. Exact proposed change set** (only if G-8 is approved; **not authorised**)

- `backend/app/core/rate_limit.py`: remove `X-API-Key` as a primary key or validate it against
  a configured allowlist; add `auth_key(request, email)`.
- `backend/app/api/v1/auth.py`: bind `AUTH_RATE_LIMIT` to login, forgot, reset, verify, resend.
- `backend/app/main.py`: ensure the middleware is not production-only, or document the
  deployment-level limiter as the only production control.
- `backend/tests/test_rate_limit.py`: assert 429 + `Retry-After`, per-route isolation, and that
  rotating `X-API-Key` does not reset the bucket.
- No migration, no schema, no role.

**6. Failure modes and rollback**

| Failure | Detection | Reversal |
|---|---|---|
| Legitimate users locked out behind one NAT | Support reports 429s | Raise limit / key by e-mail only; revert commit |
| Limiter blocks the test suite | CI 429s | Use a higher test limit via settings, not by deleting the test |
| `X-API-Key` removal breaks an integration | 401/429 spike | Restore keying until a registry exists |
| Per-process limiter gives false assurance | Load test with 4 workers | Document; move to O3 |

**7. Acceptance tests** (if approved)

| ID | Case | Level |
|---|---|---|
| S-01 | 6th login attempt in 60 s → 429 with `Retry-After` | L3 |
| S-02 | 6th forgot-password → 429; no extra outbox row | L3 + L1 |
| S-03 | Rotating `X-API-Key` does not reset the bucket | L3 |
| S-04 | Different e-mail/IP has an independent bucket | L3 |
| S-05 | Known vs unknown e-mail responses remain indistinguishable | L3 |

**8. Dependencies:** benefits from SR-03/SR-05 but is not a prerequisite for them.

**9. Effort and diff bound:** **S** if approved; ≤ 4 files, 0 migrations.

**10. Approval owner:** **Security** (product/ops for the 429 threshold).
---

## 5. Bounded slice plan and gate table

### 5.1 Slices

| Slice | Contents | Type | Reversible by | Max diff bound |
|---|---|---|---|---|
| **A** | SR-01 only: production secret validation + startup tests | code + L0/L5 tests | revert commit | 2 files, 0 migrations, ≤ 60 lines |
| **B** | SR-02a: `audit_isolation` decoupling + R14 revoke | 1 migration + tests | `downgrade` restores the original policy text and the SELECT grant | 1 migration, ≤ 2 test files |
| **C** | SR-04 + SR-03 schema: outbox columns/CHECK/index, F9, five worker functions, `clinicflow_worker`, definer grants, worker DSN plumbing | 1 migration + `worker.py`/`session.py`/`config.py` | `downgrade` drops functions/role/columns and restores grants; `WORKER_ENABLED=false` | 1 migration, ≤ 6 files, ≤ 350 lines |
| **D** | SR-03 behaviour: hashed dedupe, expiry, same-transaction scrub, retry/backoff, sweep, supersede, log/error sanitisation, sender transport selection | code + tests | flags off; no DDL | ≤ 7 files, ≤ 500 lines |
| **E** | SR-05: F3/F4/F5/F6 + `auth_clinic_id_by_slug` + trigger definer branch + route context reconstruction | 1 migration + routes/services | `downgrade` + `PRELOGIN_FUNCTIONS_ENABLED=false` | 1 migration, ≤ 6 files, ≤ 300 lines |
| **F** | SR-06: one revoke per migration, R9-R13 only (R14 already in B) | 1 migration per grant + tests | per-grant `downgrade` restores exactly that grant | ≤ 40 lines per grant |

**Order:** A → B → C → D → E → F. C before D because D depends on the functions and columns.
E may be developed in parallel with C/D but must not merge before D's F9 acceptance tests are
green. F is **conditional** and may be empty.

### 5.2 Per-slice worst case, detection, rollback

| Slice | Worst-case failure | Detection signal | Rollback |
|---|---|---|---|
| A | Production cannot boot | Crash-loop with `ValidationError` before the port binds | Revert commit; restore the previous image |
| B | All audit writes fail `42501`, or audit reads cross tenants | L1 audit tests; API 500 on audited writes; cross-tenant test | Downgrade B (restores policy + R14) |
| C | Mail stops entirely, or worker can read tenant data | `sent=0` with a growing queue; W-01/W-03 fail | `WORKER_ENABLED=false`, then downgrade C |
| D | Reset/verify links arrive empty or expired; duplicate mail storm | E2E reset fails; duplicate reports; E2/E3/E11 fail | `OUTBOX_V2_ENABLED=false`; revert D; schema stays |
| E | Registration/reset broken, or wrong-clinic membership | P-01/P-03/P-05 fail; 500/409 spikes | `PRELOGIN_FUNCTIONS_ENABLED=false`; downgrade E |
| F | A revoked grant breaks a live flow | R-02 smoke fails; `42501` in logs | Downgrade that one migration only |

### 5.3 Gate table

A gate is **approved only when its evidence exists and has been inspected**. No gate implies
the next. Approval must be recorded in writing before any implementation task starts.

| Gate | Approval needed | Evidence required | Status |
|---|---|---|---|
| **G-1** | Accept the overall design and slice order | This document reviewed; decisions D-01..D-07 answered or explicitly deferred | **NOT MET** |
| **G-2** | SR-01 config guard | A-01..A-07 defined; explicit fail-closed behaviour (production exits before serving); dev/test path unchanged | **NOT MET** |
| **G-3** | SR-02a policy decoupling + R14 | B-01..B-10 designed; negative platform probe under `clinicflow_rls_runtime` pre/post; downgrade round-trip on `PROBE_DB` | **NOT MET** |
| **G-4** | SR-04 worker claim path | W-01..W-11 designed; request role cannot read auth rows; worker can claim without table grants; two-connection disjointness | **NOT MET** |
| **G-5** | SR-03 schema + behaviour | E1-E13 designed; B3 decision recorded (O1 amended, retention values); same-transaction scrub proof | **NOT MET** |
| **G-6** | SR-05 pre-login functions | P-01..P-11 designed; positive/negative runtime tests; no direct `users` INSERT/UPDATE by the app role | **NOT MET** |
| **G-7** | SR-06 revokes (per grant) | For that specific grant: replacement verified under `clinicflow_rls_runtime`, `has_table_privilege` before/after, exact downgrade | **NOT MET** |
| **G-8** (optional) | SR-08 mini-slice | S-01..S-05 designed; product/ops accept a per-process limit | **NOT MET** |

### 5.4 What is **not** authorised even if this design is approved

Even with G-1 approved:

- No Stage 4b or Stage 4c implementation.
- No `FORCE ROW LEVEL SECURITY`, global or per table.
- No `GRANT`/`REVOKE` outside the exact gate-approved migration.
- No `clinicflow_worker`, `clinicflow_platform`, or any new role.
- No `notification_outbox` column, constraint, or index change.
- No change to `backend/.env`, `.env.example`, secrets, deployment, or CI.
- No change to tests (tests are authored in the slice's implementation task).
- No claim that G2 is verified. G2 stays `PARTIAL`.

---

## 6. Test matrix and evidence gaps

### 6.1 Matrix (all rows `NOT RUN`)

| Slice | Test IDs | Layer(s) | Minimum evidence to pass the slice |
|---|---|---|---|
| A | A-01..A-07 | L0, L5 | Output of each start-up case; production boot log; dev boot log |
| B | B-01..B-10 | L1, L2, L3 | `has_table_privilege` before/after; policy expression; cross-tenant read; downgrade round-trip |
| C | W-01..W-11, E1-E3, E5, E9-E11 | L1, L4, L0 | Worker privilege matrix; two-connection claim; sweep/expiry/lease; startup refusal without DSN |
| D | E1-E13 | L1, L3, L4, L0 | Dedupe regex scan; scrub assertion; duplicate/expiry behaviour; sanitised error |
| E | P-01..P-11 | L1, L2, L3, L4 | Register/reset/verify HTTP; concurrent single-use; cross-tenant membership; trigger path |
| F | R-01..R-05 per grant | L1, L2, L3 | Per-grant privilege diff; replacement smoke; exact downgrade |
| G-8 (if approved) | S-01..S-05 | L3 | 429 + `Retry-After`; key-rotation bypass closed |

### 6.2 Evidence levels

| Level | What it is | Runs as |
|---|---|---|
| L0 | Unit / pure function | No DB |
| L1 | DB-restricted integration | `clinicflow_rls_runtime` (never `clinicflow_test_admin`) |
| L2 | Isolated migration round-trip | `PROBE_DB` (separate database) |
| L3 | HTTP through `TestClient` | Runtime role, real DB |
| L4 | Worker concurrency | Worker role + two real connections + fake sender |
| L5 | Process/startup | Subprocess with env overrides |

### 6.3 Evidence gaps this design must close

| # | Gap | Why it matters | Closed by |
|---|---|---|---|
| EG-1 | Downgrade is never executed in CI (`test_rls_migration.py:197-209`) | Every slice claims "reversible by downgrade" | L2 in every slice |
| EG-2 | No startup secret test | G-2 is unverifiable | A-01..A-07 |
| EG-3 | No worker/claim test | G-4 is unverifiable | W-01..W-11 |
| EG-4 | No two-connection reset/verify test | F5/F6 can double-consume | P-06 |
| EG-5 | No dedupe-key/scrub assertion | B3 could regress silently | E1/E2 |
| EG-6 | `test_rate_limit.py` asserts nothing | False confidence in SR-08 | S-01..S-05 (if approved) |
| EG-7 | No definer-ownership assertion for `is_active_clinic_admin` | Owner drift can silently grant superuser semantics | new ownership test (see D-08) |
| EG-8 | No test proves the request role cannot read outbox auth rows after F9 | The main SR-04 containment claim | W-03 |

No test below is claimed to pass. Every one is `NOT RUN`.
---

## 7. Residual risks and accepted limitations

| ID | Residual risk | Accepted? | Why / mitigation | Owner | Revisit |
|---|---|---|---|---|---|
| **R-01** | Any holder of runtime DB credentials can forge `app.current_user_id` / `app.current_clinic_id` and cross tenants or impersonate a platform admin | **Accepted for now** | No HTTP path feeds request data into the GUC (`deps.py:100` uses the verified JWT); runtime DSN must be treated as a high-value secret. SR-02b (platform role/DSN) is the first real fix; tenant GUC forgery remains | Architecture + Security | Before Stage 5 / SR-02b |
| **R-02** | Auth token is plaintext in `notification_outbox.body` for up to the 30-minute TTL | **Accepted (B3)** | Token is useless after expiry; dedupe key is hashed; body scrubbed at send/expiry; 45-minute hard cap | Security | If no-plaintext-at-rest is required, switch to O2 |
| **R-03** | At-least-once delivery: a crash between SMTP accept and `outbox_complete` resends | Accepted | Inherent without an idempotent provider; claim lease bounds duplicates; token single-use limits harm | Architecture | If duplicate mail is unacceptable, add a provider idempotency key |
| **R-04** | No production email transport exists; `get_email_sender()` always returns `FileEmailSender` | **Open** | Worker stays disabled in production until D-06 is answered. Dev/test file sink is not a delivery mechanism | Platform/DevOps | Before enabling `WORKER_ENABLED` in production |
| **R-05** | `backend/.env` still contains a known placeholder secret | **Open (ops)** | SR-01 blocks **production** use; a non-production deployment can still run with it. Rotation is a deployment action, not a code change | Platform/DevOps | Immediately after G-2 |
| **R-06** | `app.is_active_clinic_admin` is owned by SUPERUSER `clinicflow_test_admin`, not `clinicflow_definer` | **Open** | A SECURITY DEFINER function owned by a superuser runs with superuser rights; ownership drift is a privilege bug. Disposable DB may differ from production; verify there | Security + DB owner | Before 4b (D-08) |
| **R-07** | `app.public_clinic_profile` exists but is not in the 15-function inventory | **Open** | Unknown ownership/privileges/grants; needs the same review as F1-F19 | Architecture | 4b inventory |
| **R-08** | No FORCE RLS; table owners and BYPASSRLS roles bypass policies | Accepted | Explicit Stage 5 decision; `clinicflow_definer` BYPASSRLS is required for the worker/functions | Architecture | Stage 5 |
| **R-09** | Downgrades are effectively untested today | **Open** | Every slice claims reversibility; L2 closes this (§6.3 EG-1) | Security | Per slice |
| **R-10** | Auth rate limiting remains absent; `X-API-Key` bypass | **Deferred (SR-08)** | Documented, not fixed; F9 makes mail flooding easier | Security | G-8 or Stage 5 |
| **R-11** | `app.allow_user_security_update` GUC remains a sufficient condition for security-column updates until Slice E | Accepted until E | E replaces the GUC branch with `current_user = 'clinicflow_definer'` and deletes the helper; until then, a runtime session can set the GUC | Security | Slice E |
| **R-12** | 30-day metadata retention keeps recipient e-mail, subject, kind, and timestamps | Accepted | No token; still PII. Shorten if a privacy review requires it | Security/Privacy | B3 review |
| **R-13** | A compromised worker can send any queued mail and read claimed bodies | Accepted | Inherent to a mail worker; it cannot read tenant tables or `auth_tokens` | Security | Stage 6 |
| **R-14** | No secret rotation / `kid`; rotating `SECRET_KEY` logs everyone out | Accepted | Out of scope; document the operational procedure | Architecture | Post-4c |
| **R-15** | `PATCH /clinic` silently updates 0 rows until F18 (4b) | **Open** | Not a security regression, but it hides authorization failures. Document in the API or implement F18 | Architecture | 4b |

---

## 8. Open decisions and the exact next approval

### 8.1 Open decisions

| ID | Question | Default if unanswered | Blocks |
|---|---|---|---|
| **D-01** | Confirm **O1 amended** for B3 (hash key + body scrub + expiry + claim + sweep), or choose O2 (encrypted payload) | O1 amended | Slice C/D (G-5) |
| **D-02** | Confirm the retention values: 30-minute token TTL, 45-minute function cap, 30-day metadata | As stated | Slice C/D |
| **D-03** | When does SR-02b (platform role/DSN) land, and is the GUC residual R-01 accepted until then? | Defer to P1; R-01 accepted | SR-02b, Stage 5 |
| **D-04** | R10 form: full `UPDATE users` revoke + a profile function, or column-scoped `GRANT UPDATE (full_name, phone)` | Column-scoped grant (smaller diff) | Slice F / R10 |
| **D-05** | Who owns `DATABASE_WORKER_URL` and its rotation; is a no-fallback worker DSN acceptable? | Ops-owned secret, no fallback | Enabling C in shared environments |
| **D-06** | Production email transport (SMTP vs provider API) and its owner | Worker disabled in production | Production mail (R-04) |
| **D-07** | Include SR-08 as G-8 now, or defer? | Defer | G-8 only |
| **D-08** | Fix `is_active_clinic_admin` ownership (test_admin → definer) as its own migration before 4b? | Yes, separate migration | 4b / R-06 |
| **D-09** | Bring `public_clinic_profile` into the function inventory | 4b inventory | 4b / R-07 |
| **D-10** | Replace the `.env.example` placeholder and rotate `.env` (ops) | Ops action after G-2 | R-05 |

### 8.2 Exact next approval

> **Approve G-1 (this design and the A→B→C→D→E→F slice order) and authorise Slice A only:
> SR-01 production `SECRET_KEY` validation in `backend/app/core/config.py` plus the A-01..A-07
> tests. Authorise no migration, no database command, no role, no grant or revoke, no outbox
> change, and no Stage 4b/4c work. G2 remains `PARTIAL`.**

Approving G-1 does **not** approve G-3..G-7. Each of those requires its own written approval
after the evidence in §5.3 exists. If the reviewer prefers to approve the design but not Slice
A, say so explicitly; the default is no implementation.

---

## 9. Discrepancies found while re-checking the predecessor documents

| # | Predecessor statement / implication | Observed | Impact | Resolution |
|---|---|---|---|---|
| **D-1** | `d9c2e4b17f60:39-43` says R14 (`SELECT ON platform_admins`) was "deliberately **not** applied" | The privilege **is** present, inherited from the blanket `GRANT ... ON ALL TABLES` at `ec102d445fbc:95`; the 4a revoke list only removes INSERT/UPDATE/DELETE | A reader could conclude there is nothing to revoke; the real state is broader than the docstring | Record the correction in B's docstring; do **not** rewrite the applied migration or treat the grant as intentional |
| **D-2** | Function inventory assumes definer ownership | `app.is_active_clinic_admin` is owned by SUPERUSER `clinicflow_test_admin`; `current_user_id`, `current_clinic_id`, `guard_user_security_columns` are test-admin-owned but not definer | A superuser-owned SECURITY DEFINER function is a privilege anomaly (R-06) | D-08; verify production ownership |
| **D-3** | The inventory lists F1-F19 | `app.public_clinic_profile` exists and is not in the inventory | Unreviewed function surface | D-09 |
| **D-4** | "Downgrade is reversible" | `test_downgrade_removes_policies` does not run a downgrade; it is explicitly informational (`:197-209`) | Reversibility is unproven | L2 in every slice (EG-1) |
| **D-5** | A probe used `assert_platform_admin() IS NULL` as success | A `void` function returns `NULL`/`f` while succeeding; the assertion was meaningless, not a failure of the function | The predecessor's "platform probe" reading was an artifact | Use "returns without raising" (`EXECUTED` correction in §2.2) |
| **D-6** | Identity check must show port `55432` | `inet_server_port()` returns `5432` because the container maps `127.0.0.1:55432 -> 5432/tcp` | The literal check cannot pass from inside the session | Use `docker port` + pinned DSNs + `SHOW port`; document per-command pins |
| **D-7** | Auth mail is broken because of the raw token | Also: `resend-verification` fails because `outbox_isolation` rejects NULL-clinic inserts; `forgot-password` silently returns before enqueue because the route re-selects `users` with no context | The fix needs F9 **and** route context, not only dedupe hashing | SR-03 + SR-05 |
| **D-8** | Definer privileges are minimal | `clinicflow_definer` holds 32 unused column `INSERT` privileges on `users` and `notification_outbox`; §19.3 omits them | Privilege inventory is incomplete; not exploitable without an INSERT path, but should be pruned after R9-R13 | Add to the 4b privilege inventory; do not revoke here |
| **D-9** | Rate limiting exists in production | The limits are defined but unbound; the only effective control is a 100/min global in-memory limit; the test asserts nothing meaningful | SR-08 framing is correct; the bypass is worse than "untuned" | SR-08 / G-8 |
| **D-10** | Dev email sender logs to console | `get_email_sender()` always returns `FileEmailSender` (`.eml` on disk), regardless of environment; both sinks can persist the body | Secret-at-rest risk outside the DB | R-04; sanitize + environment gate in D |
| **D-11** | Register depends on F3 only | Register also needs: `set_user_context` after insert, a definer clinic lookup (`clinics` SELECT is membership-scoped), `set_clinic_context` for patients/memberships, and `create_session` under the new user's context | F3 alone does not restore registration | SR-05 scope expanded and documented |
| **D-12** | Token supersede must be added | `create_auth_token` already marks prior unused tokens consumed (`auth.py:194-202`); it is context-dependent and currently updates 0 rows | Less new code than assumed; keep the existing logic, fix the context | SR-05 |
| **D-13** | `audit_isolation` only has a USING problem | `WITH CHECK` omits the `current_clinic_id() IS NOT NULL` guard, allowing a forged admin to insert an audit row with an arbitrary clinic id | A cross-tenant **write** path, not just a read dependency | B-08 closes it |
| **D-14** | Worker "sees no rows" is a claim | Confirmed by probe: 0 rows in `users`, `auth_tokens`, `notification_outbox` with no context | SR-04 is a hard dependency, not a nice-to-have | Slice C |

**New findings not in the predecessor review**

| # | Finding | Evidence | Handled in |
|---|---|---|---|
| N-1 | `users` has no INSERT policy, so `register` cannot work even with F4/F5 | `ec102d445fbc:468-480` (only SELECT/UPDATE self) | SR-05 F3 |
| N-2 | `clinics` has no UPDATE policy, confirming `PATCH /clinic` is a silent 0-row no-op | `ec102d445fbc:168-180` (SELECT only) | R11 / F18 (4b) |
| N-3 | F9/worker functions require definer `SELECT/UPDATE/DELETE` on the outbox; the 4a privilege inventory does not include them | §2.1 B10 | SR-04 §5.1 |
| N-4 | `forgot-password` re-selects `users` after the service call, so even a valid token is dropped when no context exists | `api/v1/auth.py:119-137` | SR-05 §5.3 |
| N-5 | The reset/verify consumption is check-then-write (`auth.py:221-259`), so two concurrent requests can both pass the check | `READ` | F5/F6, P-06 |

---

## 10. Handling and confirmations for this task

| Confirmation | State |
|---|---|
| Application code changed | **No** |
| Migration / schema / role / grant / policy / test changed | **No** |
| `CREATE` / `ALTER` / `DROP` / `GRANT` / `REVOKE` / `INSERT` / `UPDATE` / `DELETE` executed | **No** |
| Alembic `upgrade` / `downgrade` / `stamp` run | **No** |
| Production / shared / real-patient database touched | **No** |
| `FORCE ROW LEVEL SECURITY` enabled | **No** |
| Production config / secret / deployment changed | **No** |
| Commit / push / tag / deploy | **No** |
| Tests run for this design | **None** - all acceptance tests are `NOT RUN` |
| G2 status | **`PARTIAL`** (unchanged) |
| Stage 4b / 4c | **Not authorised, not started** |

The only writes in this task are this document and an optional pointer in
`docs/roadmap/CLINICFLOW_STATUS.md`. Every SQL statement above is a proposal.

**End of design. Implementation requires G-1 + the slice gate named in §5.3.**

