# STAGE 4B/4C READINESS REVIEW - B3, R9-R13, PLATFORM AUTHORIZATION

**Status:** AUDIT / PLANNING ONLY - documentation deliverable
**Date:** 2026-10-28
**Auditor:** read-only review against the working tree and the disposable PostgreSQL instance
**Reported head:** `d9c2e4b17f60`
**Confirmed head (disposable DB):** `d9c2e4b17f60 (head)`
**Gate:** G2 stays `PARTIAL`

This document does not implement anything. No application code, migration, schema, role,
grant, policy, or test was changed. No `CREATE`, `ALTER`, `DROP`, `GRANT`, `REVOKE`,
`INSERT`, `UPDATE`, or `DELETE` was executed. No migration was run. No commit, push, or
deploy was performed.

---

## 1. Executive verdict

| Area | Verdict | One-line reason |
|---|---|---|
| **B3 - authentication email / outbox** | **BLOCKED** | `O1` is the right target, but the current outbox cannot deliver *any* mail under RLS, cannot tell whether a token is still valid at send time, never scrubs the body, and has no sweep. The raw token is still the dedupe key. |
| **R9 - `INSERT ON users`** | **DEFER** | F3/F16/F17 do not exist. The grant is already inert under RLS (no `users` INSERT policy), but the three legitimate flows are broken and must be rebuilt through functions first. |
| **R10 - `UPDATE ON users`** | **DEFER** | Only F2 is replaced. F5/F6 do not exist; reset/verify still write `users` directly and are already broken by the absence of request context on their routes. |
| **R11 - `UPDATE ON clinics`** | **DEFER** | F18 does not exist. `PATCH /clinic` already updates 0 rows (no `clinics` UPDATE policy), so the grant is inert but the route is silently broken. |
| **R12 - `INSERT ON notification_outbox`** | **DEFER** | F9/F19 do not exist. Clinic-scoped mail still depends on this grant; auth mail cannot be inserted at all because its `clinic_id` is `NULL`. |
| **R13 - `SELECT, UPDATE ON notification_outbox`** | **DEFER** | No worker role or claim function exists (Stage 6). The worker currently sees 0 outbox rows, so R13 is not the only worker defect. |
| **Platform authorization (DB trust boundary)** | **BLOCKED** | `app.current_user_id` is an ordinary, caller-settable GUC. A runtime SQL caller can forge it, `app.is_platform_admin()` returns `true`, `app.assert_platform_admin()` passes, and `platform_admins` becomes readable. No HTTP-level path to set the GUC was found. |
| **JWT secret hygiene** | **BLOCKED (app layer)** | `backend/.env` uses the public example placeholder for `SECRET_KEY`; there is no production startup guard. Anyone who knows the placeholder can mint an access token for any known user id. |

**Bottom line:** Stage 4b cannot start on the currently planned scope. The B3 decision is
answerable (O1, amended), but its implementation is gated on a worker visibility/claim path
that the design pushed to Stage 6. R9-R13 are all **Defer** under the stated revocation rule
because no replacement is both implemented and verified under the restricted runtime role.
Platform authorization is **BLOCKED at the database trust boundary**; the database cannot
distinguish an application-set GUC from an attacker-set GUC, and a second, independent
app-layer blocker exists in the JWT secret configuration.

---

## 2. Repository and live state inspected

### 2.1 Repository

| Item | Observed |
|---|---|
| Working tree | Not a git repository; all Stage 4a edits remain uncommitted working-tree files |
| Alembic heads (repo) | `d9c2e4b17f60` |
| Migration chain | `a39c3680c0c7` -> `a6fc060e752a` -> `ec102d445fbc` -> `b4e7c2a91d38` -> `d9c2e4b17f60` |
| Backend env | `backend/.env` exists, `ENVIRONMENT=development`, `DATABASE_URL` points at `localhost:5432/clinicflow`, `SECRET_KEY` set to the **public example placeholder** `change-me-in-production-please-use-a-long-random-value` |
| Root env | No root `.env`; `config.py` also reads `../.env`, so the backend file is authoritative |

### 2.2 Disposable database (`clinicflow-rls-test`, `127.0.0.1:55432`, DB `clinicflow_rls_test`)

| Item | Observed |
|---|---|
| Alembic current | `d9c2e4b17f60 (head)` (with env pinned to 55432) |
| `app` schema functions | 16 total: the 12 Stage 4a functions plus `current_user_id`, `current_clinic_id`, `guard_user_security_columns`, `is_active_clinic_admin` |
| RLS tables | 26 tables with `relrowsecurity = true`; `relforcerowsecurity = false` on all |
| Platform admin seeded | `platform@clinicflow.dev` = `16b1addf-0ade-4ffc-ad69-b0c7158bd921` |
| Demo clinics | `sunrise` = `4494ff7f-fb06-4f41-91e6-bf2e0b34c205`; `lakeside` = `3d81800b-df6a-4604-b3dd-0af2df650456` |
| Outbox rows | 0 (so outbox visibility could not be demonstrated empirically; see §3.4) |

### 2.3 Roles and memberships

| Role | LOGIN | SUPER | BYPASSRLS | CREATEROLE | CREATEDB | INHERIT |
|---|---|---|---|---|---|---|
| `clinicflow_app` | f | f | f | f | f | t |
| `clinicflow_definer` | f | f | **t** | f | f | f |
| `clinicflow_rls_runtime` | t | f | f | t (test only) | t (test only) | f |

`clinicflow_app` is granted to `clinicflow_rls_runtime` with `inherit_option = t` and
`set_option = t`; `clinicflow_test_admin` is also a member.

### 2.4 Live grants on `clinicflow_app` (verified by `aclexplode`, not copied from docs)

```text
users                 INSERT, SELECT, UPDATE
clinics               SELECT, UPDATE
notification_outbox   INSERT, SELECT, UPDATE
platform_admins       SELECT
```

R1-R8 are in force (`DELETE` on users/sessions/tokens/outbox, `INSERT, DELETE` on clinics,
`INSERT, UPDATE, DELETE` on platform_admins, `UPDATE, DELETE` on notifications and
audit_logs are all absent). **R9-R13 are all still present.**

### 2.5 Live policies that decide the findings

| Table | Policy | Command | Predicate |
|---|---|---|---|
| `notification_outbox` | `outbox_isolation` | ALL | `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL` |
| `users` | `users_read_self` | SELECT | `id = app.current_user_id() AND ... IS NOT NULL` |
| `users` | `users_update_self` | UPDATE | same, plus matching `WITH CHECK` |
| `auth_tokens` | `token_isolation` | ALL | `user_id = app.current_user_id() AND ... IS NOT NULL` |
| `platform_admins` | `platform_admin_read_self` | SELECT | `user_id = app.current_user_id() AND ... IS NOT NULL` |
| `clinics` | `clinic_isolation` | **SELECT only** | membership-based |
| `audit_logs` | `audit_isolation` | ALL | clinic match **OR** `EXISTS (SELECT 1 FROM platform_admins WHERE user_id = app.current_user_id())` |

There is **no INSERT policy on `users`** and **no UPDATE policy on `clinics`**. This is the
root cause of two "already broken" flows described below, and it is not called out in the
Stage 4a record.

### 2.6 Definer grants (verified)

`clinicflow_definer` holds column-scoped `INSERT` on **`users`** (10 columns) and on
**`notification_outbox`** (12 columns). No Stage 4a function performs either insert. This
contradicts the Stage 4a deviation note (§10.1).

### 2.7 Evidence grading used in this report

| Label | Meaning |
|---|---|
| **EXECUTED** | Read-only SQL was run on 55432 and the output was inspected |
| **READ** | Source/SQL text was read directly |
| **DERIVED** | Concluded from policy text and code, because executing the case would require a write |
| **NOT RUN** | No test exists, or running it would violate the read-only constraint |

No test was run in this review; `pytest` seeds and mutates the database, which the task
forbids. Existing Stage 4a results are treated as claims, not re-verified here.

---

## 3. Part A - B3 authentication email / outbox

### 3.1 What the code actually does

| Step | Observed behaviour | Evidence |
|---|---|---|
| Token issuance | `create_auth_token` revokes previous unused tokens of the same purpose, then inserts a new `auth_tokens` row with `expires_at = utcnow() + timedelta(minutes=30)` | `backend/app/services/auth.py:192-211` (READ) |
| TTL configurability | Hard-coded 30 minutes; no setting, no per-purpose override | same (READ) |
| Dedupe key (reset) | `dedupe_key=f"password-reset:{token}"` - **raw token** | `backend/app/api/v1/auth.py:136` (READ) |
| Dedupe key (verification) | `dedupe_key=f"email-verification:{token}"` - **raw token** | `backend/app/api/v1/auth.py:173` (READ) |
| Recipient row | `clinic_id=None` for both auth kinds | `backend/app/api/v1/auth.py:125,163` (READ) |
| Enqueue | `INSERT ... ON CONFLICT (dedupe_key) DO NOTHING` | `backend/app/services/notifications.py:34-48` (READ) |
| Delivery | `SELECT` pending rows (`scheduled_at <= now()`), send, set `status='sent'`, `sent_at`, `attempts += 1`, commit; **no body scrub, no expiry check, no claim/lock** | `backend/app/services/notifications.py:232-264` (READ) |
| Failure | `attempts += 1`; after 5 `status='failed'`; `last_error = str(exc)[:1000]`; backoff `min(30, 2**attempts)` minutes | same (READ) |
| Cleanup / sweep | None anywhere in `backend/app` or `backend/scripts` | grep (READ) |
| Status values | `pending`, `sent`, `failed` only; no `expired` | `backend/app/models/enums.py` + live CHECK constraint (READ/EXECUTED) |
| Worker identity | `SessionLocal` on the runtime DSN; **no user/clinic context** | `backend/app/worker.py:20-30` (READ) |
| Sinks | `ConsoleEmailSender` logs the full body; `FileEmailSender` writes a token-bearing `.eml`; `get_email_sender()` returns `FileEmailSender` | `backend/app/tasks/email.py` (READ) |

### 3.2 The functional blocker that precedes B3

The outbox is not just unsafe for auth mail - **it cannot send any mail at all under RLS**:

1. `outbox_isolation` requires a non-null `app.current_clinic_id` for both `USING` and
   `WITH CHECK`.
2. The worker sets no context (`worker.py` uses the plain `SessionLocal`).
3. Therefore `process_outbox` selects **0 rows** for every `kind`, and `schedule_reminders`
   selects **0 appointments** (the appointment policies are also clinic-scoped).
4. Auth rows additionally cannot be *inserted* by the runtime role, because
   `clinic_id=NULL` fails `WITH CHECK`.

Stage 4a deferred the worker to Stage 6. That deferral is correct as a least-privilege
decision, but it means **B3 cannot be implemented end-to-end in 4b** without pulling a
minimal worker visibility/claim path forward. Adding F9 alone would only move the failure
one step later.

A second, independent blocker: the three auth-email routes are already non-functional under
RLS, before the outbox is reached:

| Route | Session | Why it fails today | Evidence |
|---|---|---|---|
| `POST /auth/forgot-password` | `get_db()` (no context) | `SELECT users WHERE email=...` returns 0 rows, so no token is issued | `auth.py:116`, `auth.py:119-121`, policy (DERIVED) |
| `POST /auth/reset-password` | `get_db()` (no context) | `auth_tokens` is invisible without `current_user_id`; always "invalid or expired" | `services/auth.py:221-229`, policy (DERIVED) |
| `POST /auth/verify-email` | `get_db()` (no context) | same | `services/auth.py:244-252` (DERIVED) |
| `POST /auth/register` | `get_db()` (no context) | `INSERT INTO users` has no policy -> denied; also never enqueues a verification email | `services/auth.py:107-135`, `api/v1/auth.py:53-61` (DERIVED) |
| `POST /auth/resend-verification` | request context | token is issued, but `INSERT notification_outbox (clinic_id=NULL)` fails `WITH CHECK` | `api/v1/auth.py:154-175` (DERIVED) |

**Consequence for the B3 decision:** O1/O2/O3 all assume a working issuance path. The 4b
scope must first include F1/F3/F4/F5/F6 (or an equivalent pre-login identity design), and
the worker path must be designed in the same slice.

### 3.3 Evaluation of the documented options (design §18)

No new option is invented; the four documented options are assessed as written.

| Option | Assessment against this codebase |
|---|---|
| **O1 - hash key + body scrub** | Correct direction, **not currently present**. Dedupe uses the raw token, body is never scrubbed, and no sweep exists. The documented mechanism also needs one addition it does not specify: a per-row expiry marker, because the outbox has no way to know the token's `expires_at` (it stores no `user_id`, and `auth_tokens` stores only the hash). Without it, criterion 3 cannot be met. |
| **O2 - encrypted payload** | Solves plaintext-at-rest, but **does not solve worker visibility, expiry, or cleanup**. It adds a column, a key, rotation, and a decrypt path, and still needs the same sweep and worker role. It is a valid follow-up, not a 4b unblock. |
| **O3 - synchronous auth mail** | The only option that removes the worker dependency entirely and could unblock 4b immediately. Rejected in §18.3 for availability/latency coupling; that reasoning is sound for production, but O3 is the fallback if the project refuses to pull the worker path into 4b. It still needs body/error scrubbing and must not log tokens. |
| **O4 - one-time secret table** | O2 with more surface; no advantage here. |

**Recommendation:** **O1, amended**, with O2 as the documented fallback if "no plaintext at
rest" becomes a hard requirement. The amendments are mandatory, not optional:

1. `dedupe_key = "{kind}:{sha256(purpose:user_id:token)}"` (never the raw token).
2. Add `notification_outbox.payload_expires_at timestamptz NULL`, set from the token row's
   `expires_at` at enqueue time.
3. Delivery refuses any row where `now() >= payload_expires_at`; the worker marks it
   `expired` and scrubs the body.
4. Successful send performs `status='sent', sent_at=now(), body='', payload_scrubbed_at=now()`
   in the **same UPDATE** as the transaction commit.
5. Permanent failure scrubs the body in the same update that sets `failed`.
6. A sweep runs on every worker tick and is idempotent/resumable.
7. A stable per-recipient key (see §3.5) or an explicit decision to accept one row per token.

### 3.4 Ten-criterion assessment

| # | Criterion | Verdict | Evidence / gap |
|---|---|---|---|
| 1 | Dedupe key is `{kind}:{sha256(token)}`, never raw | **FAIL** | `auth.py:136,173` use the raw token. Both key forms fit 160 chars if hashed (`password_reset:` + 64 = 79). |
| 2 | Token expiry independent of message retention | **PASS (partially)** | TTL is 30 min in `create_auth_token`; retention is not implemented at all, so they cannot yet diverge. The TTL is hard-coded, not configurable. |
| 3 | Unsent message cannot be delivered after token expiry | **FAIL** | `process_outbox` has no expiry predicate and no expiry column. A pending row created at T0 will be sent at T0+3h if the worker was down. |
| 4 | Retries do not extend token validity | **PASS** | Retry updates only `outbox.attempts/scheduled_at`; `auth_tokens.expires_at` is never touched. But because of #3, retries can still deliver an already-dead link. |
| 5 | Successful delivery reliably cleans sensitive content | **FAIL** | `body` is never cleared; `sent` rows retain the token indefinitely. |
| 6 | Expired/failed/abandoned messages have a restart-safe cleanup path | **FAIL** | No sweep, no `expired` state, no cleanup code. A failed row and a never-processed row both retain the body forever. |
| 7 | Duplicate requests do not reveal or reconstruct raw tokens | **FAIL** | The raw token is the dedupe key, so any reader of the table can reconstruct a live link without reading `body`. Also, each request mints a new token and therefore a new key, so duplicates are not suppressed at all. |
| 8 | Logs/errors/traces/retry records do not leak secrets | **FAIL** | `ConsoleEmailSender` logs the body; `FileEmailSender` writes the token to `var/dev_mail/*.eml`; `last_error = str(exc)[:1000]` is unsanitized; `dedupe_key` contains the raw token. |
| 9 | Concurrency cannot send stale/expired tokens | **FAIL** | No `FOR UPDATE SKIP LOCKED`, no claim state, no expiry check. The cluster-wide advisory lock in `worker.run_once` serialises worker ticks only; a direct `process_outbox` call or two processes bypass it. |
| 10 | Cleanup is safe under rollback / interruption | **N/A -> FAIL** | There is no cleanup to assess. Any future cleanup must be a single idempotent UPDATE and must tolerate a crash after SMTP send but before commit (at-least-once). |

### 3.5 Retention decision

The proposed **45 minutes** conflates four different things. Split them:

| Class | Recommended | Rationale |
|---|---|---|
| **Token validity** | **30 minutes** from issuance (existing, hard-coded) | Confirmed in `create_auth_token`. Do not silently change it to 45. |
| **Deliverable window for a pending message** | **Until `payload_expires_at`** (the token's `expires_at`) | A message delivered after the token dies is a support ticket and a phishing-looking dead link. Delivery must stop at 30 min, not 45. |
| **Sensitive body - successfully sent** | **0 seconds** (scrub in the same transaction as `sent`) | Criterion E2/E6. |
| **Sensitive body - permanently failed** | **0 seconds** (scrub when `attempts >= 5`) | The token is useless to the recipient at that point; keeping it is pure risk. |
| **Sensitive body - abandoned/expired** | **At most 30 min + 5 min grace = 35 min**; **45 min is the absolute hard cap/backstop**, not the target | The sweep may lag the token by one tick. 45 min gives one full delivery cycle of headroom without doubling the exposure window. |
| **Non-sensitive metadata (kind, recipient, status, attempts, timestamps, hashed dedupe key)** | **30 days**, then delete | Supports dedupe, incident review, and "was the mail sent?" without retaining the secret. `recipient_email` is PII; consider hashing it at the same 30-day boundary. |
| **`last_error`** | **Keep a bounded, sanitized code** (`SMTP_TIMEOUT`, `TOKEN_EXPIRED`), not provider text | `str(exc)[:1000]` can echo the message body. |

Per-state behaviour:

| State | Body | Metadata | Notes |
|---|---|---|---|
| `pending` (deliverable) | plaintext, existing | kept | Only while `now() < payload_expires_at`. |
| `pending` (past expiry) | **scrub to `''`** | `status='expired'`, `last_error='TOKEN_EXPIRED'`, `sent_at=NULL` | Must be a single UPDATE; safe to re-run. |
| `sent` | **scrub to `''`** | `status='sent'`, `sent_at=now()`, `attempts` incremented | Same transaction as the send bookkeeping. |
| `failed` (permanent) | **scrub to `''`** | `status='failed'`, sanitized `last_error`, `attempts=5` | Do not retry after scrub. |
| `retried` | unchanged (still deliverable) | `attempts++`, `scheduled_at = min(now()+backoff, payload_expires_at)` | Never schedule beyond expiry. |

**Do not** use the 45-minute retention as the token lifetime. The link text in
`auth.py:132,170` already says "expires in 30 minutes"; a 45-minute delivery window would
contradict the email.

### 3.6 Schema support

| Requirement | Current schema | Needed for amended O1 |
|---|---|---|
| Hashed dedupe key | `dedupe_key varchar(160) NOT NULL`, unique | No change; 64+prefix fits |
| Expiry at send time | **absent** | `payload_expires_at timestamptz NULL` |
| Proof of scrub | absent | optional `payload_scrubbed_at timestamptz NULL` |
| Expired state | CHECK allows only `pending/sent/failed` (non-native enum) | Extend the CHECK with `expired` (a constraint swap, not a type change) |
| Sweep index | `ix_outbox_status_schedule (status, scheduled_at)` | Reuse it, or add `(status, payload_expires_at)` |
| Auth rows visible to worker | **blocked by `outbox_isolation`** | Separate worker role + claim function, or a policy split that keeps auth rows invisible to the request role |
| Body scrub authority | `UPDATE` on outbox (R13) | Worker role/claim function; **do not** grant the request role broader access |

`notification_outbox` has no `user_id`, so the worker cannot join to `auth_tokens` to learn
the expiry. Adding `payload_expires_at` is the minimal fix; encrypting the payload (O2) does
not remove this need.

### 3.7 Required cleanup and retry behaviour

1. **Claim:** `SELECT ... FOR UPDATE SKIP LOCKED` (or a claim function) so two workers cannot
   send the same row. Keep the existing advisory lock as a second line of defence.
2. **Expiry gate:** `payload_expires_at IS NOT NULL AND now() >= payload_expires_at` ->
   `expired` + scrub, without calling the sender.
3. **Send:** on success, one UPDATE sets `status`, `sent_at`, `attempts`, `body=''`.
4. **Failure:** sanitize the error; if `attempts >= 5` -> `failed` + scrub; else reschedule
   with a cap at `payload_expires_at`.
5. **Sweep:** every tick, scrub/expire any `pending` row past expiry, delete sensitive
   metadata after 30 days, and do it in bounded batches so a restart resumes safely.
6. **Never** put the raw token in `last_error`, logs, audit `meta`, or the dedupe key.
7. **At-least-once is acceptable**, but it must be documented: a crash after SMTP accept and
   before commit will resend. The token is single-use, so a duplicate link is annoying, not
   exploitable.

### 3.8 Race conditions

| Race | Effect today | Required mitigation |
|---|---|---|
| Worker A sends, crashes before commit; Worker B retries | Duplicate email | Accept at-least-once; claim + idempotent provider if available |
| Two workers select the same pending row | Duplicate email | `FOR UPDATE SKIP LOCKED` or claim state |
| Enqueue while sweep runs | Sweep may delete a row that was just refreshed | Sweep only `pending` rows past expiry; upsert must not resurrect expired rows (`WHERE status='pending'`) |
| Token used between enqueue and send | Email contains a dead link | Expiry gate + single-use semantics; optionally suppress if the hash is already `used_at` (would require worker read of `auth_tokens`, so prefer not to) |
| New reset request while an old row is pending | Old row carries an invalidated token | Stable per-recipient key with upsert, or expiry-gate the old row |
| App clock vs worker clock | Early/late expiry | Use database `now()` in the worker, not `utcnow()` |
| Rollback after scrub | Body restored by rollback, status not sent | Scrub and status in one UPDATE in one transaction; never scrub in a separate commit |

### 3.9 Tests required before implementation (see §7 for the full matrix)

- Expired token with a queued row -> no send, `expired`, body empty.
- Retry after expiry -> no send.
- Duplicate enqueue -> one deliverable row (or explicitly documented per-token rows).
- Crash before send and crash after send/before commit -> no lost row; duplicate tolerated.
- Successful send -> body empty in the same committed state.
- Permanent failure -> body empty, `failed`, sanitized error.
- Sweep after restart -> abandoned rows expired/scrubbed; rerun is idempotent.
- Concurrent delivery + expiry -> exactly one outcome.
- Leak checks: dedupe key, body, logs, `.eml`, `last_error`.
- Post-window dump -> no usable token.

### 3.10 B3 verdict

> **BLOCKED - not ready for implementation.**

The option decision is made (O1 amended, O2 fallback), but implementation requires:

1. A worker visibility + claim path (minimal F19/R13 slice pulled forward, or a separate
   worker role), because the worker currently sees 0 rows for **all** mail.
2. A pre-login identity/issuance path (F1/F3/F4/F5/F6) because reset/verify/forgot/register
   are already non-functional under RLS.
3. The schema additions in §3.6.
4. The scrub/expiry/sweep behaviour in §3.7.
5. The tests in §3.9.

**No schema change or code change is authorised by this review.**

---

## 4. Part B - R9-R13 per-grant review

### 4.1 Exact definitions (design §17.5, quoted meaning)

| ID | Revoke | Documented replacement | Slice |
|---|---|---|---|
| R9 | `INSERT ON users` | F3 (register), F16 (staff), F17 (doctor) | 4b |
| R10 | `UPDATE ON users` | F2 (`last_login_at`), F5 (`password_hash`), F6 (`is_verified`) | 4b |
| R11 | `UPDATE ON clinics` | F18 `app.clinic_update_profile(...)` | 4b |
| R12 | `INSERT ON notification_outbox` | F9 (auth mail) **and** F19 (clinic mail) | 4b + Stage 6 |
| R13 | `SELECT, UPDATE ON notification_outbox` | worker role / claim function | Stage 6 |

### 4.2 Matrix

| Grant ID | Object and privilege | Current consumers | Replacement path | Replacement status | Revocation risk | Required tests | Recommendation | Dependencies |
|---|---|---|---|---|---|---|---|---|
| **R9** | `public.users` - `INSERT` (table-level) | `POST /auth/register` -> `services.auth.register` `db.add(User)`; `POST /clinic/staff` -> `clinic.py:264`; `POST /clinic/doctors` -> `catalog.py:245`; CLI uses the admin DSN and is unaffected | F3 `auth_register_user`, F16 staff-create, F17 doctor-create | **Missing** (none implemented) | No *new* breakage: `users` has no INSERT policy, so all three already fail closed. Once the functions exist, keeping the grant would allow arbitrary user rows (including `is_verified`, `password_hash`) via direct SQL, subject only to RLS (which has no INSERT policy today) and to the guard trigger (which does not fire on INSERT) | Positive: all three routes succeed under the runtime role. Negative: direct `INSERT INTO users` denied; cross-clinic staff/doctor creation denied; duplicate email rejected | **Defer** | F3/F16/F17 implemented + HTTP-tested under `clinicflow_rls_runtime`; confirm guard-trigger behaviour for definer INSERT (no trigger on INSERT today) |
| **R10** | `public.users` - `UPDATE` (table-level) | F2 (already replaced); `reset_password` `auth.py:234`; `verify_email` `auth.py:257` | F2 (done), F5 `auth_consume_password_reset`, F6 `auth_consume_email_verification` | **Partially implemented**: F2 verified; F5/F6 **missing** | Direct UPDATE is self-scoped by policy, but the guard trigger can be bypassed by setting `app.allow_user_security_update='on'` (an ordinary GUC), so a SQL-capable caller can change `password_hash`/`is_verified` without the current password. Reset/verify routes are already non-functional. `allow_user_security_updates` becomes dead code after revocation | Positive: F5 resets and revokes sessions; F6 verifies; both under runtime. Negative: direct `UPDATE users SET password_hash=...` denied after revocation; guard GUC has no effect; expired/used token rejected | **Defer** | F5/F6 implemented + runtime-tested; F2 re-verified; remove `allow_user_security_updates` in the same slice |
| **R11** | `public.clinics` - `UPDATE` (table-level) | `PATCH /clinic` -> `update_clinic` `clinic.py:131-150` only | F18 `app.clinic_update_profile(...)` (spec in design §17.5) | **Missing** | The grant is currently inert: `clinics` has only a SELECT policy, so the ORM UPDATE affects 0 rows and the route silently returns success. If a policy is added later, the grant would let a clinic admin change `status` (un-suspend) or `slug`, which F18 deliberately excludes | Positive: F18 updates the eight profile columns for an active clinic admin and writes one audit row. Negative: `status`/`slug`/`id` unchanged; non-admin gets `42501`; direct UPDATE denied after revocation; cross-clinic update denied | **Defer** | F18 implemented + runtime-tested; decide whether to revoke early as a "fail loud" measure (the route would then raise instead of silently returning 200) |
| **R12** | `public.notification_outbox` - `INSERT` (table-level) | `enqueue_email` call sites: auth reset/verification; appointment booked/cancelled/rescheduled; payment receipt; `schedule_reminders` uses `pg_insert` directly | F9 (auth mail) + F19 (clinic mail, deferred to Stage 6) | **Missing** (neither F9 nor F19 exists) | Revoking now breaks appointment/payment/reminder email, which currently work when a clinic context exists. It does **not** fix auth mail, because auth inserts already fail on `clinic_id=NULL`. Keeping it lets the runtime compose arbitrary mail for its own clinic (phishing content, spoofed subject) | Positive: each enqueue path succeeds through F9/F19. Negative: direct `INSERT INTO notification_outbox` denied; cross-clinic insert denied; `clinic_id=NULL` insert denied for the request role | **Defer** | F9 + F19 implemented; worker claim path; policy split; runtime HTTP/worker tests |
| **R13** | `public.notification_outbox` - `SELECT, UPDATE` (table-level) | `process_outbox` worker (`worker.py:30`, runtime DSN, no context); no request route reads or updates the outbox | Worker role + claim function (F19-adjacent) | **Missing** | The worker currently sees **0 rows**, so keeping the grant does not make mail work; it only gives the request role the ability to read/tamper clinic mail bodies if it obtains a clinic GUC. Revoking without the worker role makes the worker fail loudly instead of silently doing nothing | Positive: worker role claims pending rows, sends, scrubs. Negative: request role `SELECT`/`UPDATE` on outbox denied; worker cannot read another tenant's rows; forged clinic GUC cannot reach auth rows (`clinic_id=NULL`) | **Defer** | Separate worker role (not a member of `clinicflow_app`), claim function with `EXECUTE` only to that role, expiry/scrub/sweep, Stage 6 |

### 4.3 Per-grant notes

**R9.** The design assumed the grant was still doing useful work. In reality RLS already
blocks all three inserts because there is no `users` INSERT policy. That does not make the
grant safe to revoke under the stated rule, because the legitimate flows are broken and must
be rebuilt through functions first. It does mean the *security* delta of revoking is zero
today; the *functional* delta is also zero. Revoking early would only make the failure mode
explicit. Recommend defer and bundle the revoke with F3/F16/F17 so the routes go from broken
to working to least-privilege in one reviewed slice.

**R10.** F2 is the only completed replacement. `reset_password` and `verify_email` both use
`get_db()` with no identity context, so they cannot even find the token row. The guard trigger
is not a substitute for F5/F6: it can be disabled for a transaction with
`set_config('app.allow_user_security_update','on',true)`, which is the same class of forgeable
GUC as the identity GUC. After F5/F6, `allow_user_security_updates` should be deleted, not
left as an unused escape hatch.

**R11.** `PATCH /clinic` currently returns a 200 with unchanged data. This is a correctness
bug that predates Stage 4b and was not listed in the Stage 4a known gaps. F18 fixes it and
removes the need for the grant. Because the grant is inert, an interim "revoke now" is
technically safe and would convert silent success into a loud `42501`; it is nevertheless
**not recommended here** because it violates the "replacement exists and is tested" rule.

**R12.** The outbox `WITH CHECK` requires `clinic_id = app.current_clinic_id()`, so the
current blast radius is limited to the caller's clinic. Auth rows (`clinic_id=NULL`) are
rejected outright. This is why the auth-email design cannot be implemented by adding a
function alone: F9 would need to insert `clinic_id=NULL` as definer, and then the worker still
cannot see the row. F19 is not just "clinic mail"; it is the enqueue half of the worker
boundary.

**R13.** The worker is the only consumer. `process_outbox` has no claim and no context, and
`worker.py` uses the runtime DSN. Removing `SELECT`/`UPDATE` without a worker role turns a
silent no-op into a hard failure - which is actually desirable, but it must be paired with the
worker role so mail still flows. Keep this strictly separate from request-scoped grants; do
not "fix" the worker by granting it tenant-wide context or weakening RLS.

### 4.4 Revocation-rule disposition

The rule is: **recommend revocation only when the replacement path exists and has been tested
under the restricted runtime role.** Under that rule:

- R9: **no** (F3/F16/F17 missing -> Defer)
- R10: **no** (F5/F6 missing -> Defer)
- R11: **no** (F18 missing -> Defer)
- R12: **no** (F9/F19 missing -> Defer)
- R13: **no** (worker role/claim missing -> Defer)

**No grant is approved for revocation in this review.** "Defer" is a decision, not an
omission; each row has a concrete prerequisite.

---

## 5. Part C - Platform authorization trust boundary

### 5.1 The actual chain (traced end to end)

| Step | Code | What happens |
|---|---|---|
| 1. JWT validation | `api/deps.py:26-45` -> `core/security.py:36-60` | Bearer token decoded with HS256 and `settings.secret_key`; `sub` parsed as a UUID. This is the only identity source. |
| 2. Identity -> GUC | `api/deps.py:48-61` -> `db/session.py:91-99` | `get_request_db` calls `create_request_session(identity)`, which calls `set_user_context(db, user_id)`. That executes `SELECT set_config('app.current_user_id', :value, true)`. |
| 3. Context replay | `db/session.py:73-79` | `RLSSession.after_begin` re-applies the same GUC after every commit. |
| 4. Platform check | `api/deps.py:126-141` | `get_platform_admin` executes `SELECT app.assert_platform_admin()` (F12). |
| 5. F12 / F11 | migration `d9c2e4b17f60` | F12 raises `42501` if `NOT app.is_platform_admin()`. F11 is `EXISTS (SELECT 1 FROM public.platform_admins WHERE user_id = app.current_user_id())`, `SECURITY DEFINER`, no parameters. |
| 6. Platform data | F13/F14/F15 | Each re-checks `app.is_platform_admin()` and returns empty/silent if false. F15 can update `clinics.status` as definer and writes audit/notification rows. |
| 7. Policies | `platform_admin_read_self`, `audit_isolation` | `platform_admin_read_self` lets the caller see the row `user_id = current_user_id`. `audit_isolation` grants audit visibility if such a row exists. |

### 5.2 Executed probes (read-only, runtime role)

```text
-- no context
SELECT app.is_platform_admin();                     -> f

-- forged identity (platform admin UUID)
BEGIN;
SELECT set_config('app.current_user_id',
  '16b1addf-0ade-4ffc-ad69-b0c7158bd921', true);
SELECT app.is_platform_admin();                     -> t
SELECT app.assert_platform_admin() IS NULL;         -> t   (no exception)
SELECT count(*) FROM platform_admins;               -> 1
ROLLBACK;

-- forged tenant identity (sunrise owner) + lakeside clinic
BEGIN;
SELECT set_config('app.current_user_id',
  '532c2ad5-c8ea-48ca-b571-f6c1ad273ab1', true);
SELECT set_config('app.current_clinic_id',
  '3d81800b-df6a-4604-b3dd-0af2df650456', true);
SELECT count(*) FROM patients;                      -> 6   (lakeside patients)
ROLLBACK;

-- identity is required even for self-scoped reads
SELECT count(*) FROM users;                         -> 0   (no context)
SELECT count(*) FROM auth_tokens;                   -> 0   (no context)
```

The probes were `SELECT set_config(...)` inside `BEGIN`/`ROLLBACK`; no row was written. They
are evidence that **the GUC is not a trust boundary**: any SQL executed on the runtime
connection can set it, and `SECURITY DEFINER` functions read it as if it were authenticated.

### 5.3 Findings

| # | Finding | Severity | Evidence |
|---|---|---|---|
| C1 | `app.current_user_id` is caller-settable. `set_config` requires no privilege, and the runtime role can execute it. | **High** | EXECUTED |
| C2 | F11/F12 treat the GUC as identity. Forging the platform admin's UUID makes `is_platform_admin()` true and `assert_platform_admin()` pass. | **High** | EXECUTED |
| C3 | `platform_admin_read_self` lets the forged identity read the admin row; `audit_isolation` then exposes platform-level audit visibility. | **High** | EXECUTED + policy text |
| C4 | F13/F14/F15 gate on the same predicate, so a forged GUC reaches platform aggregates and `platform_set_clinic_status`. | **High** | READ |
| C5 | No HTTP-level path was found that lets a client set the GUC directly. Identity comes from the verified JWT; clinic context comes from `resolve_clinic` after membership validation; public context comes from F10's slug lookup. | Informational | READ (`deps.py`, `tenancy.py`) |
| C6 | The database cannot distinguish "the app authenticated this user" from "an attacker ran SQL in the app's session". The design acknowledges this in §7.7; this review confirms it is not theoretical. | **High** | READ + EXECUTED |
| C7 | `backend/.env` sets `SECRET_KEY` to the public `.env.example` placeholder, and there is no startup validation. On a deployment that reuses this file, an attacker can mint an access token for any known user id, including `platform@clinicflow.dev`. | **Critical (app layer)** | READ (`.env`, `config.py:21`, `security.py:46`, no guard found) |
| C8 | `audit_isolation` directly reads `platform_admins` with the caller's privileges, which is why R14 cannot be revoked today and why C3 is reachable. | Medium | READ + EXECUTED (`pg_policies`) |
| C9 | The `users` guard trigger is bypassable with `app.allow_user_security_update='on'`, the same forgeable-GUC class. | Medium | READ (function body) |

### 5.4 Paths considered and rejected as HTTP-level bypasses

| Path | Why it is not a bypass |
|---|---|
| `Authorization: Bearer <forged JWT>` | Rejected unless the attacker knows `SECRET_KEY`; see C7 - with the placeholder, this *is* a bypass. |
| URL/query `clinic_id` | Treated as untrusted; `resolve_clinic` verifies an active membership before setting the clinic GUC (`tenancy.py:120-160`). |
| `X-User-Id` / custom headers | Not read anywhere; `get_token_identity` is the only source. |
| Public slug -> clinic GUC | The clinic id comes from F10's active-clinic lookup, never from the client. |
| Register/staff/doctor body fields | Cannot set `is_platform_admin`; `platform_admins` has no write policy and the grant is revoked. |
| `set_config` via an API parameter | No route passes user text into `set_config`; all GUC values come from verified identity or function results. |

### 5.5 Minimal remediation design (not implemented)

Ordered by cost/benefit. None of this is authorised by this review.

1. **P0 - fail closed on the JWT secret.** Add a startup check that refuses to start when
   `is_production` and `secret_key` is empty, shorter than 32 chars, or equal to either
   documented placeholder. Rotate the deployed secret. This closes C7 without touching the DB.
2. **P0 - decouple `audit_isolation` from `platform_admins`.** Replace the direct `EXISTS`
   with `app.is_platform_admin()` (already `SECURITY DEFINER`), then revoke R14
   (`SELECT ON platform_admins`). This removes the enumeration/confirmation path (C3/C8).
3. **P1 - split the platform surface onto its own role/DSN.** A `clinicflow_platform`
   connection that holds only `EXECUTE` on F11-F15 and no tenant-table grants would mean a
   forged GUC in a *tenant* session cannot reach platform data, because the tenant role
   lacks `EXECUTE` on those functions. This is the only design that meaningfully raises the
   bar without pretending the GUC is an authenticator.
4. **P1 - document the residual boundary.** State explicitly that platform authorization is
   only as strong as "no arbitrary SQL execution in the app session", and that SQL injection
   is therefore a total platform compromise. Do not describe F11/F12 as an authorization
   boundary in security claims.
5. **P2 - add the negative tests in §7.4.** The required test "a forged GUC alone does not
   grant authority" **will fail today**. Either implement (3) or record it as an accepted,
   documented limitation with a compensating control (no dynamic SQL, parameterised queries,
   WAF, least-privilege DSNs).

### 5.6 Platform verdict

> **BLOCKED at the database trust boundary.**

No application-level HTTP bypass was found, but the database-layer claim is false: a runtime
SQL caller can forge platform-admin status. The JWT placeholder secret is an independent,
arguably more urgent, app-layer blocker.

---

## 6. Required implementation order

The dependencies are strict; doing these out of order either breaks mail or creates a
privilege gap.

| # | Slice | Work | Exit criterion |
|---|---|---|---|
| 0 | **Decision** | Approve B3 = O1 amended; approve pulling a minimal worker claim path into 4b (or choose O3); approve platform P0 items | Written approval recorded |
| 1 | **4b (identity)** | F1/F3/F4/F5/F6 (or the approved pre-login design) so forgot/reset/verify/register work under RLS | Runtime HTTP tests for all four flows |
| 2 | **4b (schema)** | `payload_expires_at`, optional `payload_scrubbed_at`, `expired` status CHECK, expiry index | Isolated migration up/down on a scratch DB |
| 3 | **4b (worker visibility)** | Minimal worker role + `app.outbox_claim(...)` (or equivalent) with `EXECUTE` only to the worker role; request role keeps no auth-row visibility | Worker sees auth rows; request role sees none |
| 4 | **4b (B3 core)** | F9 enqueue function, hashed dedupe key, expiry gate, same-transaction scrub, sanitized errors, sweep | B3 test matrix (§7.1) |
| 5 | **4b (R9/R10)** | F16/F17 staff/doctor creation; then revoke R9; revoke R10 after F5/F6 | Positive + negative tests per §7.2 |
| 6 | **4b (R11)** | F18; then revoke R11 | `PATCH /clinic` works; `status`/`slug` immutable; direct UPDATE denied |
| 7 | **4b+6 (R12/R13)** | F19; worker role/claim; then revoke R12/R13 | Clinic mail flows; request role cannot read/update outbox |
| 8 | **P0 platform** | JWT secret guard; `audit_isolation` decoupling; R14 | Forged GUC cannot enumerate admins; startup refuses placeholder secret |
| 9 | **P1 platform** | Platform role/DSN split | Tenant session cannot execute platform functions |
| 10 | **Stage 5/6** | FORCE RLS, runtime de-privileging, E2E isolation | G2 gate review |

Do **not** start 4b at step 2 without step 1: the schema/worker work is useless while the
issuance routes cannot see a user or a token.

---

## 7. Part D - Test plan and evidence gaps

Every test below is **not run** in this review. "Level" is the required execution
environment.

### 7.1 B3

| # | Test | Level | Current status |
|---|---|---|---|
| B3-1 | Expired token + queued email -> no send, `expired`, body `''` | Worker integration (runtime DSN) | No test; behaviour absent |
| B3-2 | Retry after token expiry -> no send; `auth_tokens.expires_at` unchanged | Worker integration | No test; behaviour absent |
| B3-3 | Duplicate enqueue -> one deliverable row (or documented per-token rows); dedupe key contains no raw token | DB restricted + unit | No test; raw token present |
| B3-4 | Worker crash before send -> row remains pending and is retried | Worker integration (kill/rollback) | No test; no claim |
| B3-5 | Worker crash after send/before commit -> duplicate tolerated, no data loss | Worker integration | No test |
| B3-6 | Cleanup after successful delivery -> body empty in the same committed state | DB restricted | No test; body retained |
| B3-7 | Cleanup after permanent failure -> body empty, sanitized `last_error` | DB restricted | No test |
| B3-8 | Sweep after worker restart -> abandoned rows expired/scrubbed; rerun idempotent | Worker integration | No test; no sweep |
| B3-9 | Concurrent delivery + expiry -> exactly one outcome, no send after expiry | Worker integration | No test; no locking |
| B3-10 | Secret leakage: `dedupe_key`, `body`, logs, `.eml`, `last_error`, traces | DB restricted + log capture | No test; multiple leaks |
| B3-11 | Post-retention dump contains no usable token | Isolated migration/scratch dump | No test |
| B3-12 | Auth rows invisible to the request role, visible to the worker role | DB restricted (two roles) | No test; worker sees nothing |

### 7.2 R9-R13

| # | Test | Level | Current status |
|---|---|---|---|
| R-1 | For each grant: the replacement path succeeds under `clinicflow_rls_runtime` | HTTP integration + DB restricted | Replacements missing |
| R-2 | After revocation, direct SQL on the object is denied (`42501`) | DB restricted | Not applicable yet |
| R-3 | Cross-clinic access remains denied on the replacement path | DB restricted + HTTP | Stage 2/3 coverage exists for some paths; not for R9-R13 |
| R-4 | Stage 2 and Stage 3 suites still pass | Full test run | Reported 82 passed + 1 xfail; **not re-run** |
| R-5 | Worker operations do not gain broad cross-tenant access | Worker integration | No worker role |
| R-6 | `ON CONFLICT` enqueue still works after F9/F19 (no reliance on outbox UPDATE) | DB restricted | No test |
| R-7 | Revoked `UPDATE users` cannot be bypassed with `app.allow_user_security_update` | DB restricted | Guard bypass exists today |

### 7.3 Platform authorization

| # | Test | Level | Current status |
|---|---|---|---|
| P-1 | Ordinary clinic admin cannot forge platform-admin status over HTTP (no header/param/body path) | HTTP integration | No dedicated test; code path reviewed |
| P-2 | Patient and staff cannot invoke `/platform/*` (`403`) | HTTP integration | Existing `test_stage4_http.py` covers non-admin 403 (reported pass) |
| P-3 | A forged GUC alone does not grant authority | DB restricted (runtime role) | **Would FAIL today** - this is the blocker |
| P-4 | `SET ROLE clinicflow_definer` is denied | DB restricted | Reported pass in §19.5; not re-run |
| P-5 | A fresh role with only schema `USAGE` cannot execute F11/F12 | DB restricted | Reported pass in §19.5; not re-run |
| P-6 | Genuine platform admin routes remain functional | HTTP integration | Reported pass; not re-run |
| P-7 | Forged clinic GUC cannot read another tenant's patients unless the role is entitled | DB restricted | **Fails today** (6 lakeside patients visible to a sunrise identity) |
| P-8 | Production startup refuses a default/placeholder/short `SECRET_KEY` | Startup/unit | No guard exists |

### 7.4 Evidence gaps

1. No test covers the outbox, auth email, token expiry, dedupe, retries, or worker
   interruption.
2. No test asserts that a forged GUC fails to grant platform authority - because it does
   grant it.
3. No test covers the `clinic_id=NULL` outbox case.
4. No test covers `PATCH /clinic` (it would reveal the 0-row update).
5. No test covers `register` under RLS (it would reveal the missing INSERT policy).
6. The outbox table is empty in the disposable DB, so worker visibility is derived from the
   policy text rather than demonstrated with a fixture.
7. Stage 4a's 123-passed result was not reproduced in this review; it remains a claim.
8. `ruff`/lint was not run in this review.

---

## 8. Dependencies and unresolved decisions

| # | Decision / dependency | Owner | Blocks |
|---|---|---|---|
| D1 | Approve O1 amended + the exact retention numbers in §3.5 | Security reviewer | B3, 4b |
| D2 | Pull a minimal worker claim path into 4b, or adopt O3 for auth mail | Architecture | B3, R12, R13 |
| D3 | Approve the schema additions (`payload_expires_at`, `expired`, index) | Reviewer | B3 |
| D4 | Approve the stable-dedupe semantics (per-recipient upsert vs per-token rows) | Reviewer | B3-3, duplicates |
| D5 | Approve F3/F5/F6/F16/F17/F18/F19 specifications | Reviewer | R9-R12 |
| D6 | Approve the worker role design (non-member of `clinicflow_app`, claim function) | Security | R13, B3 |
| D7 | Decide whether R11 is revoked early as a fail-loud measure | Reviewer | R11 |
| D8 | Approve the JWT secret startup guard (P0) | Security | Platform, all auth |
| D9 | Approve R14 decoupling + revoke | Security | Platform enumeration |
| D10 | Decide whether platform authorization is accepted as app-process-only or gets the role/DSN split | Architecture | G2, platform |
| D11 | Keep FORCE RLS (Stage 5) and the worker role (Stage 6) out of 4b | All | Scope |

**Unresolved:** whether the project accepts "plaintext token in `body` for <= 35 minutes" (O1)
or requires ciphertext (O2). This is the only genuine option choice left; everything else is
an amendment.

---

## 9. Exact next approval required

> **Approve or reject the following five items. No implementation may start until they are
> recorded.**

1. **B3 = O1 amended** with:
   - hashed dedupe key `{kind}:{sha256(purpose:user_id:token)}`;
   - `payload_expires_at` = token `expires_at` (30 min);
   - delivery gate at token expiry, sweep at expiry + 5 min, 45 min as an absolute backstop
     only;
   - same-transaction body scrub on `sent` and on permanent `failed`;
   - sanitized `last_error`; no token in logs, `.eml`, audit, or dedupe;
   - idempotent, restart-safe sweep; claim/`SKIP LOCKED` on delivery.
2. **Scope change:** authorise the minimal worker visibility/claim path in 4b
   (preferred), **or** explicitly choose O3 for auth mail and defer the outbox path.
3. **R9-R13 = Defer**, with the prerequisites in §4.2 recorded as the sign-off. No revoke is
   approved now.
4. **Platform P0:** authorise the JWT secret startup guard and the `audit_isolation`/R14
   decoupling; accept or reject the documented "app-process boundary" limitation.
5. **G2 stays `PARTIAL`.** No FORCE RLS, no worker role beyond the approved minimal claim
   path, no R9-R13 revocation, no outbox schema change until the above is approved.

---

## 10. Discrepancies against the Stage 4a completion report

| # | Stage 4a claim | Actual finding | Impact |
|---|---|---|---|
| 10.1 | §19.3: "Table-level `INSERT, UPDATE` remains only on `auth_sessions`/`auth_tokens`; every other definer privilege is column-scoped" | `clinicflow_definer` holds column-scoped **INSERT on `users`** and **INSERT on `notification_outbox`**, both unused by any 4a function (verified: 32 column privileges) | Least-privilege claim is overstated; remove or explicitly justify before 4b |
| 10.2 | §19.3: "Extra definer column grants (all read-only unless noted)" | The `users`/outbox INSERT grants are writes, not read-only, and are not listed | Same as 10.1 |
| 10.3 | §19.7: registration/reset "remain 4b" | They are **already non-functional under RLS**: no `users` INSERT policy; `forgot/reset/verify` use `get_db()` with no context so they cannot see `users`/`auth_tokens` | 4b is larger than a B3 decision; it needs F1/F3/F4/F5/F6 |
| 10.4 | §19.5 runtime probes cover "F11 returns false; F11/F12 return true only for a platform-admin GUC" | True, but the GUC itself is forgeable. No test asserts that a forged GUC must fail | Platform authorization is BLOCKED, not merely "GUC-based" |
| 10.5 | §19.7: R9-R13 "remain unrevoked (4b/4c)" | Correct, but the report does not note that R9/R11 are already inert under RLS, nor that the worker sees 0 rows for all mail | Changes the B3/R13 sequencing |
| 10.6 | §19 known gaps | Does not mention (a) `PATCH /clinic` returns 200 with 0 rows, (b) the worker sends nothing at all, (c) the placeholder `SECRET_KEY`, (d) the raw token in `dedupe_key` | These are material to 4b/4c |
| 10.7 | §19.6 "Stage 2/3 regressions preserved: VERIFIED" | Not re-run in this review; treated as a claim | Evidence gap, not a contradiction |
| 10.8 | Report implies the outbox is a live path | Under RLS, `outbox_isolation` + no worker context means `process_outbox` selects 0 rows; `schedule_reminders` selects 0 appointments | Mail is currently non-functional, independent of B3 |

---

## 11. Safety and constraint disclosure

- **Documentation only.** The only file created by this task is this report (and a pointer
  update to `docs/roadmap/CLINICFLOW_STATUS.md`).
- **No DDL/DML.** All SQL executed was `SELECT`, `set_config(...)` inside
  `BEGIN`/`ROLLBACK`, and catalog reads. No `INSERT`, `UPDATE`, `DELETE`, `CREATE`, `ALTER`,
  `DROP`, `GRANT`, or `REVOKE` was executed.
- **No migration** was run. The head was confirmed with `alembic current` against 55432.
- **Constraint breach to disclose:** during the earlier part of this session, one
  `alembic current` was executed **without** the 55432 environment overrides. It used
  `backend/.env` and therefore connected to `localhost:5432/clinicflow`. That command only
  read `alembic_version` (reported `a6fc060e752a`) and made no changes; no patient data was
  read. Every subsequent database command was pinned to `127.0.0.1:55432`. This is recorded
  here because the task explicitly forbade connecting to 5432. The default configuration
  points at 5432, so all future commands must set `DATABASE_URL`/`DATABASE_MIGRATION_URL`
  explicitly.
- **No tests were run**, because the suite seeds and mutates the database.
- **No claim of verification** is made for any Stage 4a result beyond what is marked
  EXECUTED in this report.

---

## 12. Commands and files inspected

### 12.1 Commands (read-only)

```powershell
# Repo / migration state
python -m alembic heads
python -m alembic current            # with DATABASE_URL/DATABASE_MIGRATION_URL pinned to 55432

# Catalog / roles / grants / policies
docker exec clinicflow-rls-test psql -U clinicflow_test_admin -d clinicflow_rls_test \
  -c "SELECT rolname, rolcanlogin, rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolinherit FROM pg_roles ..."
docker exec clinicflow-rls-test psql ... -c "SELECT ... aclexplode(c.relacl) ..."
docker exec clinicflow-rls-test psql ... -c "SELECT ... aclexplode(a.attacl) ..."
docker exec clinicflow-rls-test psql ... -c "SELECT tablename, policyname, cmd, qual, with_check FROM pg_policies ..."
docker exec clinicflow-rls-test psql ... -c "SELECT tgname, pg_get_triggerdef(oid) FROM pg_trigger ..."
docker exec clinicflow-rls-test psql ... -c "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint ..."
docker exec clinicflow-rls-test psql ... -c "SELECT indexname, indexdef FROM pg_indexes ..."
docker exec clinicflow-rls-test psql ... -c "SELECT pg_get_functiondef(...)"

# Read-only runtime probes (SELECT / set_config inside BEGIN ... ROLLBACK)
docker exec -e PGPASSWORD=test clinicflow-rls-test psql -U clinicflow_rls_runtime -d clinicflow_rls_test \
  -c "SELECT app.is_platform_admin()" \
  -c "BEGIN; SELECT set_config('app.current_user_id', '<admin-uuid>', true); ... ROLLBACK;" \
  -c "BEGIN; SELECT set_config('app.current_user_id', '<owner-uuid>', true); SELECT set_config('app.current_clinic_id', '<lakeside-uuid>', true); SELECT count(*) FROM patients; ROLLBACK;" \
  -c "SELECT count(*) FROM users" -c "SELECT count(*) FROM auth_tokens"
```

### 12.2 Files inspected

| File | Why |
|---|---|
| `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md` | §7.7, §17, §18, §19 (governing definitions) |
| `docs/roadmap/CLINICFLOW_STATUS.md` | Tracker state and conventions |
| `backend/app/services/notifications.py` | `enqueue_email`, `process_outbox`, `schedule_reminders` |
| `backend/app/services/auth.py` | token issuance/TTL, reset/verify, register |
| `backend/app/api/v1/auth.py` | auth routes, raw-token dedupe keys |
| `backend/app/api/deps.py` | JWT identity, request session, platform gate |
| `backend/app/api/v1/clinic.py`, `catalog.py` | `users` INSERT consumers, `PATCH /clinic` |
| `backend/app/services/tenancy.py` | clinic resolution and F10/F11 wrappers |
| `backend/app/db/session.py` | `set_config`, replay, `get_db`, request session |
| `backend/app/worker.py` | worker DSN and advisory lock |
| `backend/app/tasks/email.py` | `ConsoleEmailSender` / `FileEmailSender` |
| `backend/app/models/platform.py`, `models/enums.py` | outbox schema, status values |
| `backend/app/core/security.py`, `core/config.py` | JWT, secret key, `is_production` |
| `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py` | outbox/users/clinics/platform policies |
| `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py` | F1-F15, R1-R8, definer grants |
| `backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py` | guard trigger, membership policies |
| `backend/.env`, `backend/.env.example` | `SECRET_KEY`, `DATABASE_URL` |
| `backend/tests/test_stage4_functions.py`, `test_stage4_http.py`, `test_authorization_escalation.py`, `test_rate_limit.py` | Existing coverage and gaps |
| `backend/scripts/enable_rls.sql` | Presence of any cleanup logic (none found) |
