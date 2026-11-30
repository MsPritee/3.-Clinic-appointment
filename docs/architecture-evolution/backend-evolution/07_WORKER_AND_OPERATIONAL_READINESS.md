# 07 — Worker and Operational Readiness Assessment

Status: CONFIRMED from current source unless labelled otherwise. No tests executed, no DB available during this assessment.

---

## 1. Tenant worker cannot process its own outbox (CONFIRMED, P1)

- `worker.py:59-81` `run_once()` acquires advisory lock `741852963`, then opens `with SessionLocal() as db` (75) and calls `_run_tenant_tick(db)` (77). **`set_user_context` / `set_clinic_context` are never called** in `worker.py`.
- `RLSSession.__init__` initialises `db.info["rls_context"]` to empty (`db/session.py:40-47,72-74`).
- `_require_valid_context()` (`worker.py:36-48`) rejects empty context; `_run_tenant_tick` calls it first (`51-56`). Therefore `schedule_reminders()` and `process_outbox()` **never execute** via the tenant tick. In `run_forever()` the failure is swallowed and logged each tick (`129-130`); `--once` propagates and exits non-zero (`183-186`).
- RLS corroboration: `outbox_isolation` requires `clinic_id = app.current_clinic_id() AND IS NOT NULL` (`ec102d445fbc:437-447`).
- AF-15 tests (`test_af15_worker_context.py:8-11`) explicitly disclaim DB-backed verification; tests are source-string checks (50–73) and do not call `_require_valid_context` with a session or invoke `run_once()`. Their docstring overclaims.
- **Counter-proof that the pattern works:** `test_af14_central_outbox.py:187-200` calls `run_auth_once()` (dedicated context-free auth-worker credential, lock `741852964`, `worker.py:84-111`) and asserts delivery; same test at 261–265 proves `process_outbox()` works when given a properly contexted tenant session (118–127).

## 2. Outbox mechanics, retry, duplicate protection (CONFIRMED)

- `process_outbox()` (`notifications.py:622-686`): selects `status=pending AND scheduled_at<=now`, limit 25; decryption/send failures increment `attempts`, set `last_error` (token stripped), apply exponential backoff `min(30, 2**attempts)` minutes, terminal `failed` + redaction at ≥5 attempts; success sets `sent`, `sent_at`, redacts body; single commit at 685.
- `enqueue_email()` (`239-277`): `ON CONFLICT DO NOTHING` on `dedupe_key`, errors swallowed in a savepoint so bookings commit. `schedule_reminders()` (`689-731`): dedupe `appointment-reminder:{id}`.
- Schema: `uq_outbox_dedupe` unique (`models/platform.py:84`), `attempts`, `last_error`, `dedupe_key NOT NULL`, `sent_at`.
- Duplicate processing: the advisory lock serialises worker instances on the same DB, but `process_outbox()` itself has **no `FOR UPDATE` / `SKIP LOCKED`** — a process bypassing the keyed lock could send the same row twice.
- Delivery sinks: `FileEmailSender` writes `.eml` to `var/dev_mail` (`tasks/email.py:14-31`), `ConsoleEmailSender` omits body (34–37), `get_email_sender()` returns file sender (40–41). No real provider; no paid service.

## 3. `/ready` always 503 (CONFIRMED, P2)

- `_probe_public()` (`health.py:293-300`) and `_probe_ledger()` (`303-310`) unconditionally return `_UNAVAILABLE`; `is_ready = all(value == _OK …)` (376) → 503 at 377–378 except when tests monkeypatch probes.
- Staleness: migration `f0a7c3b91e46` creates `app_private.request_context`, `begin_request_context`, `begin_public_context`, `trusted_*` getters (52–344), and `deps.py:124-128,203-207` **actually call** `begin_request_context` on authenticated/platform requests. `_probe_ledger`'s docstring ("ledger does not exist in this tree yet") is factually false. `_probe_public`'s "no public credential" is only partly true: no `database_public_url` / no `clinicflow_public` role exists, but `begin_public_context` exists and is unused.
- Tests bake in stale 503 (`test_readiness.py:7-10,19-45`; `test_ir09_readiness.py:268-283`); `test_ir09_readiness.py:480-505` bans the literals `grant `, `revoke `, `insert into`, `delete from`, `set_config`, `current_setting` anywhere in `health.py` — a real probe must avoid those strings even in comments.

## 4. DB connectivity / startup / logging (CONFIRMED)

- DSNs: `database_url` default `:5432` (`config.py:44`), separate migration/platform/auth/auth-worker URLs (47–64); `validate_startup_secret()` (83–117), `validate_pooling_mode()` (119–142).
- Engines in `db/session.py`: main 10/20 pool, platform/auth/auth-worker fail closed without DSNs (95–104,172–182,255–265); all `pool_pre_ping=True`, `hide_parameters=True`, READ COMMITTED.
- `main.py:22-28` startup validates only secret, pooling and logging; **no startup DB probe**. `/health` returns 200 from `SELECT 1` (324–335).
- Logging: JSON allow-list + redaction filter in all environments (`core/logging.py:12-58`, `core/redaction.py:33-232`); request middleware logs method/path/status/duration/correlation only (`main.py:65-103`); unhandled handler logs type/route/status/code, never `str(exc)` or traceback (146–178). No metrics/APM exporter — observability is correlation IDs + logs.
- **Inference to verify:** `RequestValidationError` handler echoes `jsonable_encoder(exc.errors())` (`main.py:119-130`); Pydantic v2 includes an `input` field, so a secret submitted to a validated field could be echoed in a 422 body. NOT verified by executed test here.

## 5. Audit cross-check (historical figures treated as claims)

`docs/architecture-evolution/06_ARCHITECTURE_COMPLIANCE_SUMMARY.md` reports 83.0% overall / 56.7% security. Those are audit judgments with no tests executed (document lines 36,40,78), **not independently verified facts**. Current-source cross-check:
- Confirmed GAP-08 (worker context), GAP-09 (`/ready`), GAP-04 (trusted getters unused), GAP-01 (full `AppointmentOut`), GAP-02 (no zero-grant public role), GAP-03 (refunds), GAP-07 (rate limiting), GAP-12 (`COOKIE_SECURE=false`), GAP-14 (PUBLIC grants), doctors-not-notified.
- Stale claims live in **source comments/tests**, not in the audit docs: `health.py:306-308` ledger "does not exist"; `test_readiness.py`/`test_ir09_readiness.py` docstrings; `test_af15_worker_context.py:1-6` overclaim; `core/rls_middleware.py:1-22` references legacy `scripts/enable_rls.sql` and is unregistered.

## 6. Recommendations (PROPOSED — no implementation)

1. **Worker context (P1):** decide trust model first — derive context per outbox row's `clinic_id` via a definer-owned scoped function, or enumerate active clinics and call `set_clinic_context` per clinic. Keep AF-15 fail-closed but make it passable; never grant BYPASSRLS or bypass RLS. Add a DB-backed test invoking `run_once()` end-to-end; remove the AF-15 docstring overclaim.
2. **Outbox (P2):** add `FOR UPDATE SKIP LOCKED` or claim-by-`processing` state so correctness does not depend only on the advisory key; configure retry/terminal-failure policy; emit an observable counter for swallowed enqueue failures; retain redaction and token stripping.
3. **Readiness (P2):** implement `_probe_ledger()` as a read-only getter check (`app.trusted_context_kind()` returns NULL with no ledger row) respecting the literal ban; define what "public credential" means — either add the zero-grant public DSN/role and probe it, or remove the check and re-scope readiness to deployed capabilities. Update stale docstrings/tests in the same change. Optionally add a startup DB probe distinct from liveness.
4. **No new infrastructure needed:** PostgreSQL advisory locks, RLS, definers and the ledger already provide the primitives; no Redis/broker/paid service required for these fixes.
