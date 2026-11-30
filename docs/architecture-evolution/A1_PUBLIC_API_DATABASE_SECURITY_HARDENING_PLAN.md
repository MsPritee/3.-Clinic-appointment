# A1 — Public API & Database Security Hardening: Detailed Implementation Plan

**Document type:** planning only. **No implementation is authorised by this document.**
**Date:** 2026-11-19
**Baseline:** `POST_PHASE_1_NEXT_MILESTONE_ASSESSMENT.md` recommended Candidate A1 as the next milestone.
**Evidence labels used below:** `[VERIFIED]` = read from current working tree / Git history in this task; `[PRIOR CLAIM]` = from earlier reports, re-checked where marked; `[PROPOSED]` = design, not implemented; `[OPEN]` = requires owner decision.

---

## 0. Git state (mandatory pre-inspection record)

`[VERIFIED]` Before and after this read-only inspection:

| Item | Value |
|---|---|
| Branch | `main` |
| HEAD | `6bb269f first commit` (3 commits exist in total: `6bb269f`, `8627043`, `7d8d4bf`) |
| Working tree | **145** dirty (modified + untracked) entries |
| Staged | **0** |
| Changes made by this task | only this planning document |

No reset/checkout/stash/clean/restore/rebase, no commits/pushes, no source/test/config/dependency/migration/DB/role/grant/RLS changes; no production access, no deployment or restart. All existing dirty work preserved.

## 1. Executive summary

`[VERIFIED]` Phase 1's public booking path works and is tested, but anonymous requests run on the ordinary tenant runtime credential; no zero-grant public role or public DSN exists. Tenant RLS policies read caller-settable GUCs; trusted getters and `begin_public_context` exist but are unused by the application. Rate limiting is production-only, in-process and client-keyable. `/ready` always returns 503. The tenant worker cannot drain the outbox because its session has no context.

`[VERIFIED]` The Phase 1 browser evidence gap is resolved: report `11_SUNRISE_BROWSER_E2E_REPORT.md` exists **in the sibling Sunrise repository**, not in CA v1, and documents `APT-000152`, HTTP 201, receptionist visibility, cross-tenant denial, negative cases and mobile checks. The earlier statement that it was "missing/untraceable" was a search-scope error.

`[PROPOSED]` A1 should establish a dedicated public database principal, wire a server-controlled public context, add narrowly scoped definer-mediated writes, enforce per-route abuse protection, and define honest readiness semantics. The trusted-getter RLS cutover (A2) stays separate. A1 is **ready for owner authorisation of planning**, but implementation requires the explicit decisions in §10 and §15.

## 2. Verified current-state architecture

### 2.1 Public routes and shared booking engine
`[VERIFIED]`
- `backend/app/api/v1/public.py:94-122` (directory/profile), `:125-129` (profile), `:132-159` (availability), `:162-173` (v1 booking → full `AppointmentOut`).
- `backend/app/api/v2/public.py:21-35` (v2 booking → 10-field `PublicBookingConfirmation`, status 201).
- `backend/app/services/public_bookings.py:18-46` resolves clinic, validates phone, finds/creates patient and calls authoritative `create_booking(...)`; `:49-62` builds the minimal projection.
- `backend/app/services/booking.py:304-439`: advisory lock `:258-272`, idempotency lookup/store `:231-301`, single `db.commit()` at `:437`, reload/serialize at `:438-439`.
- Both routes use `get_anonymous_request_db` (`backend/app/api/deps.py:244-251` → `backend/app/db/session.py:379-403`), which creates a plain `RLSSession` with **no** identity and no public context call.

### 2.2 Tenant resolution and context
`[VERIFIED]`
- `backend/app/services/tenancy.py:90-128`: `get_public_clinic(slug)` calls definer `app.public_clinic_profile(:slug)`, then `set_clinic_context(db, row["id"])` — the clinic id is server-resolved; browser-supplied clinic UUIDs are not accepted in the booking payload.
- `backend/app/db/session.py:336-355` sets `app.current_user_id` / `app.current_clinic_id` as transaction-local GUCs; `after_begin` listener `:77-83` replays them on every transaction.
- `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py:25-38`: `app.current_user_id()` / `app.current_clinic_id()` are plain SQL functions reading `current_setting('app.current_*', true)` — **caller-settable**.
- `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:158-556`: ~27 policies on ~26 tenant tables, all `TO clinicflow_app`, keyed on those GUCs; `idempotency_scope` at `:540-556`.
- `backend/alembic/versions/f0a7c3b91e46_...`: `app_private.request_context` ledger (`:50-77`), `begin_request_context` (`:81-184`), `begin_public_context(uuid,text)` (`:188-247`), trusted getters `trusted_user_id()/trusted_clinic_id()/trusted_context_kind()` (`:249-320`). `begin_public_context` validates an **active clinic id**, writes a `kind='public'` ledger row, and is granted EXECUTE to built-in `PUBLIC` (`:243-247`).
- `[VERIFIED]` No RLS policy references `app.trusted_*`; grep across `backend/alembic/versions` shows policies using `app.current_clinic_id()`. `begin_public_context` has **no application call site** (grep of `backend/app` finds none).
- `[VERIFIED]` `begin_public_context` accepts a clinic id from its caller; it is not an authority boundary by itself — a holder can call it with any active clinic id. The authority must come from the definer slug resolution in `get_public_clinic`.

### 2.3 Rate limiting
`[VERIFIED]` `backend/app/core/rate_limit.py`: in-memory `RateLimiter` (`:24-84`; `locks` declared but unused), `get_client_identifier` (`:96-117`: `request.state.user_id` → client-controlled `X-API-Key` → `request.client.host`; `X-Forwarded-For` only mentioned in a comment), decorator (`:120-178`), middleware with generic 429 body (`:181-242`), per-type constants defined but unused (`:245-249`). `backend/app/main.py:61-63` adds the middleware **only if `settings.is_production`** (`backend/app/core/config.py:145-146` = production/staging). No public-route limits exist.
`[VERIFIED]` `backend/tests/test_rate_limit.py` never reaches 429 on the main app; `test_rate_limit_middleware.py` uses a synthetic app.

### 2.4 Readiness, worker, deployment
`[VERIFIED]` `backend/app/api/v1/health.py`: `/health` `:324-335`; `/ready` `:338-382`; `_probe_public()` `:293-300` and `_probe_ledger()` `:303-310` unconditionally return `unavailable` → `/ready` can never be 200. Tests `test_readiness.py` / `test_ir09_readiness.py` assert this fail-closed state.
`[VERIFIED]` `backend/app/worker.py`: `run_once()` `:59-81` opens `SessionLocal()` with no context; `_run_tenant_tick()` `:51-56` calls `_require_valid_context()` `:36-48`, which raises `WorkerContextUnavailable` when no user/clinic context is present. Therefore the tenant outbox/reminders cannot be processed. `run_auth_once()` `:94-111` uses the dedicated auth-worker role and does not need tenant context. Advisory locks `:20-21,67-74,97-104` give cooperative single-winner behaviour. `process_outbox` `backend/app/services/notifications.py:622-686` has dedupe/backoff/redaction but no `SKIP LOCKED`.
`[VERIFIED]` `backend/app/core/config.py:42-69` has no public DSN. `docker-compose.yml` is stale: Postgres 17 on `5433`, dev credentials, no auth/platform/public URLs. Disposable test DB is configured in `backend/tests/conftest.py:28-79` with host/port/prefix guards (`:53-72`).

## 3. Evidence-backed gap analysis

| Gap | Status | Evidence | Safe/unsafe | Change needed |
|---|---|---|---|---|
| A. Anonymous DB access | `[VERIFIED]` broad runtime credential | no `clinicflow_public` in code/config/migrations; `deps.py:244-251`; app engine `session.py:12-23`; broad `clinicflow_app` grants in `ec102...:94-105` | Unsafe for untrusted traffic: full tenant DML surface reachable; RLS is the only barrier | A1: dedicated zero-grant role + definer-mediated reads/writes |
| B. Context trust | `[VERIFIED]` GUC-based policies; trusted getters unused; `begin_public_context` unused | `a6fc...:25-38`, `ec102...`, `f0a7...:188-320`, `tenancy.py:90-128` | Unsafe: caller can set GUCs; no DB-verified ledger authority in policies | A1: wire server-controlled public context; **A2**: flip policies to trusted getters |
| C. Abuse protection | `[VERIFIED]` production-only, in-process, client-keyable | `rate_limit.py`, `main.py:61-63`, `test_rate_limit.py` | Unsafe: no dev/test enforcement, no multi-instance effect, spoofable key | A1: per-route limits, trustworthy key, DB-backed store option, configurable enablement |
| D. Readiness | `[VERIFIED]` always 503 | `health.py:293-310` | Safe but non-functional gate: cannot support deployment decisions | A1: real probes and semantics (§7) |
| E. Worker/outbox | `[VERIFIED]` tenant tick cannot run | `worker.py:36-81`, `test_af15_worker_context.py:8-11` (source-only) | Safe (fails closed), but reminders/outbox delivery unavailable | Separate milestone (§8, §10) |

`[PRIOR CLAIM — COULD NOT BE FULLY VERIFIED]` The statement "public-role/definer boundary is the only blocker" is too narrow: A2's trusted-getter cutover, abuse protection and worker context are independent prerequisites for patient traffic. Verified from code, not just reports.

## 4. Threat model and trust boundaries

1. **Anonymous internet client** → v1/v2 public routes. Untrusted: slug, doctor/service/slot, patient fields, idempotency key, headers. Trusted only as *input* after server validation.
2. **Definer boundary** → `app.public_clinic_profile(slug)` resolves active tenant; this is the only acceptable source of `clinic_id` for public requests.
3. **GUC trust boundary (currently broken)** → `app.current_*()` reads session GUCs; application code sets them, so any code path (or future vulnerability) that sets a different value changes the DB's tenant view. A1 must ensure only server-resolved values are written and add negative tests; A2 must make policies independent of caller GUCs.
4. **Idempotency/concurrency boundary** → advisory lock + DB unique key + request hash; must remain in the authoritative service.
5. **Abuse boundary** → currently absent on public routes in test/dev; must be per-route and keyed on non-spoofable identity.
6. **Worker boundary** → tenant worker must never use definer/BYPASSRLS to "fix" context; it needs a validated per-tenant context (separate milestone).
7. **Clinic websites** → browsers hold no secrets; CORS/origin checks are not authentication; tenant identity comes from each site's configured slug and is resolved server-side.

## 5. Current vs proposed database privilege matrix

### 5.1 Current (verified)

| Principal | Current privileges (verified) |
|---|---|
| `clinicflow_public` | **Does not exist** (no role, no DSN, no config key). |
| built-in `PUBLIC` | `[VERIFIED]` EXECUTE on `app.begin_public_context(uuid,text)` and granted `trusted_context_kind()` (`f0a7...:243-247` and later lines); most sensitive functions explicitly `REVOKE ALL FROM PUBLIC`; no explicit tenant table grants found in the reviewed migrations (requires live ACL confirmation). |
| runtime login (`clinicflow_rls_runtime` in tests; deployment role from `DATABASE_URL`) | `[VERIFIED]` inherits broad CRUD on tenant tables via membership in `clinicflow_app` (`ec102...:94-105`); specific denials: `auth_sessions` SELECT, `users` INSERT, auth token DML, F2/F7/F8/F12–F15. This is the credential used by anonymous public booking. |
| `clinicflow_app` (NOLOGIN group) | `[VERIFIED]` target of RLS policies; retains public projections F10/F10b/F10c, `is_platform_admin`, `is_active_clinic_admin`; broad table/sequence CRUD; owns no tables. |
| `clinicflow_definer` | `[VERIFIED]` NOLOGIN, NOINHERIT, BYPASSRLS, no memberships, owns no tables, owns definer functions, column-scoped DML grants, pinned `search_path` after `f0a7c3b91e4b` remediation. |
| `clinicflow_platform` / `clinicflow_auth` / `clinicflow_auth_worker` | `[VERIFIED]` dedicated DSNs; platform F12–F15 only, auth lifecycle functions only, worker `notification_outbox` select/limited update on `clinic_id IS NULL` rows only. |

### 5.2 Proposed A1 (design only — nothing implemented)

| Principal | Proposed privileges | Denials |
|---|---|---|
| `clinicflow_public` | NOLOGIN, NOINHERIT, NOBYPASSRLS, NOCREATEROLE/CREATEDB; USAGE on `app` schema; EXECUTE **only** on allowlisted definers: public profile/directory, a new public context wrapper, and a new public booking write function (or set of narrow functions) | **Zero direct table privileges**; no EXECUTE on `begin_public_context`, auth/platform/worker functions, `clinicflow_app` membership, or any RLS-policy-changing DDL |
| runtime login | Unchanged for staff/authenticated traffic; public routes no longer use it | No new broad grants; no public-DSN reuse |
| `clinicflow_app` | Unchanged | No new membership for public |
| `clinicflow_definer` | Owns new public definer(s); minimal column-scoped DML for booking write set (existing F22 grants are a starting point) | Never granted to public; no new BYPASSRLS usage outside definer functions |
| built-in `PUBLIC` | Nothing new | **Revoke** EXECUTE on `begin_public_context` and `trusted_context_kind` from `PUBLIC`, granting only through the new wrapper |

`[OPEN]` Exact function signatures and the write-adapter refactor require owner approval (OD-03).

### 5.3 Required public operations and side effects (verified from code)

Reads: active clinic profile (`app.public_clinic_profile`), `clinic_settings`, branches, services, doctors, doctor_services, schedules/exceptions/availability impacts, public slot availability and booked appointments (conflict check).
Writes: `patients` (find/create), `clinic_counters` (reference allocation via `next_counter`), `appointments`, `appointment_status_history`, `invoices`, `invoice_items`, `idempotency_keys`, `notification_outbox`, `audit_logs`, staff `notifications`.
`[VERIFIED]` All side effects are currently produced inside `create_public_booking` → `create_booking` → `_create_invoice`/`_add_history`/`confirm_booking_messages`/`write_audit` and committed once (booking.py:379-437). Any definer-mediated design must preserve these exactly and must not fork the booking rules.

## 6. Public API rate-limit proposal `[PROPOSED — thresholds are owner decisions]`

Current implementation is insufficient (§2.3). Proposed:

| Route | Initial threshold (owner decision) | Key |
|---|---|---|
| `GET /api/v1/public/clinics` and `/{slug}` | 60/min per client | trusted client key |
| `GET /api/v1/public/clinics/{slug}/availability` | 30/min per client; 300/min per clinic | client + clinic slug |
| `POST /api/v1/public/clinics/{slug}/book` (v1+v2) | 5/min per client; 3/min per phone-hash; 10/min per clinic | client + phone hash + clinic |
| Future tracking start/confirm | 5/min per client, 3/min per phone hash, 5 attempts per verification | planned only, not implemented |

Behavior: burst tolerance ~2× steady rate with token bucket; HTTP 429 with uniform `{"error":{"code":"RATE_LIMITED",...}}`, `Retry-After` and `X-RateLimit-*` headers; no internal diagnostics. Keying: prefer authenticated user id; otherwise a hash of client IP plus route, **never** a client-supplied `X-API-Key`; ignore `X-Forwarded-For` unless the request arrives from a configured trusted proxy (explicit proxy count/CIDR config). Storage: keep in-process for dev; for production use a Postgres-backed counter table (free/self-hostable, atomic upsert, shared across instances) or an approved shared store — **no paid external dependency** without owner approval (OD-12). Multi-instance in-process mode must be explicitly flagged as non-production.

## 7. Readiness design `[PROPOSED]`

- **Liveness** (`/health`): process answers; DB connectivity may be reported as `degraded` but liveness stays truthful. Never gate liveness on optional dependencies.
- **Readiness** (`/ready`): HTTP 200 only when all *required* checks pass:
  1. DB reachable within short timeout (pool exhaustion ⇒ 503);
  2. runtime role identity correct and required privileges present;
  3. Alembic revision matches expected head (mismatch ⇒ 503);
  4. auth and platform credentials usable;
  5. public credential/definer path usable (A1);
  6. request-context ledger round-trip verified (after A2; before A2 keep fail-closed and report explicitly);
  7. required environment configuration present (secret validation remains fail-closed at startup).
- **Optional dependencies** (file/console email sink, worker, non-essential notifications): failure ⇒ 200 with a `degraded` detail, **except** where a feature requiring them is enabled (e.g., OTP delivery once tracking ships), in which case they become required.
- Outage behavior: DB outage / pool exhaustion / migration mismatch / missing required config ⇒ 503; optional messaging outage ⇒ 200 + degraded. Do not report healthy when required traffic cannot be served. Current endpoints remain unchanged until implementation is approved.

## 8. Outbox worker analysis

`[VERIFIED]` Global process with advisory-lock election; not tenant-scoped by construction. `run_once()` uses a context-free `SessionLocal()`, fails at `_require_valid_context`, so no tenant outbox rows or reminders are processed. `run_auth_once()` is separate and functional under the auth-worker role. Existing tests are source-level only and explicitly do not claim DB-backed runtime coverage.
`[PROPOSED]` Secure direction: iterate active clinics, establish a DB-verified tenant context per clinic through a validated definer (never BYPASSRLS or broad grants), claim rows with `FOR UPDATE ... SKIP LOCKED` under that context, and audit delivery. This depends on the A2 context lifecycle and belongs to a **separate milestone** (§10 worker decision), not A1. A1 must not claim readiness for notification-dependent features while this remains broken.

## 9. Phase 1 browser-evidence reconciliation

`[VERIFIED — resolved]` Report 11 **exists** at:
`C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\Standalone clinic\Clinic 1\docs\architecture-evolution\backend-evolution\phase-1-public-booking\11_SUNRISE_BROWSER_E2E_REPORT.md` (outside the CA v1 repository; Sunrise is not a Git repo).

Contents verified: decision **PASS — BROWSER E2E VERIFIED**; disposable DB `127.0.0.1:55432/clinicflow_rls_test`, Alembic head `f0a7c3b91e4c`; browser on `http://127.0.0.1:5174`, backend `:8000`; API `POST /api/v2/public/clinics/sunrise/book` → **201**, 10 response fields; reference **APT-000152**; count 151→152; invoice `INV-000152`, 1 history row, 1 audit row, outbox row; receptionist saw one row; Lakeside saw none; negative cases and 390px flow (APT-000154) recorded; network-interruption, rate-limit recovery and staff-created booking marked NOT TESTED; screenshot path recorded. The earlier "missing/untraceable" claim in CA v1's acceptance record was a **search-scope error**, not missing evidence.

`[VERIFIED]` CA v1 acceptance record exists (`13_PHASE_1_FORMAL_ACCEPTANCE_RECORD.md`) and states ACCEPTED for defined scope with no production readiness or Phase 2 authorization. `git log -S "APT-000152"` found no commit containing it (documents are untracked), so the evidence lives only in the working tree of the Sunrise repo.

**Evidence status: VERIFIED (with location correction).** Recommended later documentation-only correction: reference the Sunrise path in the acceptance record; do not rewrite historical results.

## 10. Owner decision records `[PROPOSED — none decided by this plan]`

### OD-03 — Public database role and grants
- **Option 1 (recommended):** dedicated zero-grant `clinicflow_public` NOLOGIN role + DSN; all public data access through allowlisted definers; public writes through narrowly scoped definer functions that reuse the authoritative service rules. *Pros:* smallest attack surface, explicit audit, no direct table rights. *Cons:* migration and adapter refactor complexity; careful rollback needed.
- **Option 2:** keep runtime credential and rely solely on RLS + application checks. *Pros:* minimal change. *Cons:* leaves the principal finding unresolved; unsafe for untrusted traffic — **not recommended**.
- **Option 3:** dedicated role with narrowly scoped direct table grants. *Pros:* simpler than definer writes. *Cons:* contradicts "zero direct table privileges"; grants can be widened accidentally — **not recommended**.
- Requires owner approval to create the role/credentials and accept migration/rollback risk.

### OD-01 — Trusted-origin / deployment model
- Architecture (given): independent branded clinic websites over HTTPS, ClinicFlow authoritative, no DB access or privileged browser secrets, no redirect to generic booking page.
- **Recommended model:** (1) tenant identity from each site's configured slug, server-resolved via definer; (2) strict CORS allowlist per clinic origin, HTTPS-only in production; (3) `require_trusted_origin` applied as *defence in depth*, never as authentication; (4) anonymous public API remains unauthenticated but rate-limited and audited; (5) no client-supplied clinic UUID/price/status trusted; (6) per-clinic deployment config in the website repo, not in ClinicFlow code. CORS/origin must not be treated as proof of trust. Requires owner confirmation of domains/origins and deployment model.

### OD-12 — Rate-limit policy and storage
- Options: in-process (dev only), Postgres-backed shared counters (recommended free-first production option), or external shared store (requires approval/budget). Thresholds per §6 are proposals. Requires owner approval of thresholds, proxy trust configuration and storage choice.

### Readiness decision
- Adopt §7 semantics. Requires owner approval that optional dependency failure may return 200 with `degraded`, and that ledger probe remains fail-closed until A2.

### Worker decision
- **Recommendation: separate milestone after A2.** A1 fixes the public boundary; worker context needs the A2 ledger lifecycle and per-clinic context, and combining it would enlarge A1 risk. A1 must not claim notification-dependent readiness. Requires owner acknowledgement of the deferral.

## 11. Staged A1 roadmap

| Stage | Objective | Likely files | Depends on | Risks / tests / acceptance | Owner approval |
|---|---|---|---|---|---|
| **A1.0 Baseline & threat model** | Confirm current code, DB inventory, test baseline; measurable criteria | this plan, test suite list | owner go-ahead | Risk: stale assumptions; tests: run existing 103-test suite read-only baseline; accept: list of attack surfaces + green baseline | Yes (to start implementation) |
| **A1.1 Public DB privilege boundary** | Create zero-grant role/DSN; definer-mediated reads/writes; preserve shared engine | new migration, `config.py`, `db/session.py`, `api/deps.py`, new public session dep, definer wrapper(s), `public_bookings.py` if adapter needed | OD-03 | Risk: breaking v1/v2 booking or side effects; tests: privilege denial, v1/v2 regression, side-effect parity; accept: public role cannot touch tenant tables directly, all 8 side effects preserved | Yes (OD-03) |
| **A1.2 Public tenant context** | Wire server-resolved context via definer wrapper; revoke direct `begin_public_context` from PUBLIC; negative cross-tenant tests | `tenancy.py`, `deps.py`, new definer, migration, tests | A1.1 | Risk: context bleed on pooled connections; tests: forged slug/GUC denial, cross-tenant read/write, context cleanup; accept: no caller-controlled tenant authority; **A2 cutover remains blocked** | Yes |
| **A1.3 Public abuse protection** | Per-route limits, trusted proxy keying, 429 contract, multi-instance storage option | `core/rate_limit.py`, `main.py`, `config.py`, tests | OD-12 | Risk: false positives / bypass; tests: spoofed headers, threshold, multi-instance simulation; accept: 429 observed in test env, no client-controlled key | Yes (OD-12) |
| **A1.4 Readiness semantics** | Real required/optional probes, honest 503 behaviour | `api/v1/health.py`, readiness tests | A1.1–A1.3 | Risk: false-ready; tests: DB outage, pool exhaustion, migration mismatch, missing config, optional sink failure; accept: 200 only when required checks pass | Yes (readiness decision) |
| **A1.5 Independent verification** | DB-backed security + full regression + browser re-run | tests only, docs | all above | Tests: privilege denial, cross-tenant, idempotency/concurrency, v1/v2 compatibility, outbox/readiness, Sunrise E2E + manual checklist; accept: all green, evidence recorded | Sign-off |

Sequence rationale: privilege boundary before context wiring (otherwise public role lacks safe access), context before abuse protection (limits keyed to a known principal), readiness last (it attests the previous stages). Worker reliability is deliberately excluded (§10).

Rollback per stage: reversible migrations with verbatim downgrade; feature-flag new public path with fallback to current runtime session during staged rollout; restore prior grants/ACLs from a recorded pre-change inventory; no data migrations; revert config/route changes via version control. Do not drop or recreate databases/roles in rollback.

## 12. Separate A2 gate — trusted-getter RLS cutover

`[PROPOSED]` A2 flips ~31 policies from `app.current_*()` to `app.trusted_*()` backed by `app_private.request_context`, adds `begin_clinic_context`, full context lifecycle (begin/end on every request), removes residual PUBLIC grants and completes the ledger cutover.

**Why separate:** it changes the authorization semantics of the entire tenant model; prior analysis classifies a naive flip as P0-class (all staff operations could fail; stale ledger rows could bleed identity across pooled connections). It needs its own migration rehearsal, downgrade plan and approval.
**What A1 depends on:** only the *wiring* of a server-controlled public context; A1 does **not** require policies to use trusted getters. Residual risk until A2: GUC forgery remains theoretically possible; therefore public booking/tracking must not be exposed to untrusted production traffic before A2 (or only behind a separately approved, tightly monitored exception).
**Tests before A2 authorisation:** DB-backed forged-GUC denial, context proof round-trip across commits, cross-tenant negative matrix, worker context, full regression, and downgrade rehearsal on the disposable DB.
**Not implemented here.**

## 13. Test and acceptance strategy

- DB-backed suites: existing 103-test baseline (public booking, idempotency, Req9/Req10, billing, queue, outbox, patient idempotency, Phase 1 v2) plus new privilege-denial and context-forgery tests.
- Static: `py_compile`, `ruff`, route registration checks (v1 → `AppointmentOut`, v2 → `PublicBookingConfirmation`).
- Negative: forged GUC/slug/clinic id, cross-tenant read/write, public role table access, malicious headers, 429 bypass attempts, role/ACL assertions via `information_schema` / `has_table_privilege`.
- Runtime: 10-field v2 parity, idempotent replay/mismatch, concurrent same-key, side-effect counts, readiness failure modes, worker tick (separate milestone).
- Browser: re-run Sunrise v2 booking + receptionist + Lakeside invisibility against disposable DB; record new evidence in CA v1 (and cross-reference the Sunrise report).
- Acceptance: all tests pass, no skips added, no weakened assertions; evidence stored in a new verification report; no production claim.

## 14. Rollback and recovery strategy

- Record current roles/ACLs/policies and migration head before any change; use additive migrations with verbatim `downgrade()`.
- Public path behind a config flag: disable to return traffic to the current v1/v2 behaviour without schema rollback.
- Rate limits configurable/disableable; no external service to uninstall in the free-first design.
- Readiness changes are code-only; revert returns to current fail-closed behaviour (safe).
- If a migration fails mid-way, stop, preserve evidence, and restore from the recorded inventory on the disposable DB only; never touch production or unrelated databases.

## 15. Open questions and explicit owner approvals required

1. Approve A1 implementation start (this plan is not authorisation).
2. OD-03: approve `clinicflow_public` role, DSN, grants and definer-write adapter approach.
3. OD-01: approve origin/CORS/deployment model and per-clinic domain/slug configuration.
4. OD-12: approve thresholds, keying, proxy trust and DB-backed storage.
5. Approve readiness semantics (required vs optional/degraded).
6. Acknowledge worker deferral and A2 separation; approve A2 only after its own gate evidence.
7. Decide whether to expose public booking to real patient traffic before A2 (recommendation: no).
8. Approve a later documentation-only correction of the Phase 1 acceptance record's browser-evidence location error.

## 16. Final recommendation

**A1 is ready for implementation authorisation provided the owner first approves items 1–6 of §15.** The repository evidence is sufficient to define a safe, staged plan; the remaining blockers are decisions, not missing facts. Do **not** begin A1, A2, tracking, payment or worker implementation without explicit owner approval. No part of A1 should be marked implemented by this document.

---

**Safety confirmation:** this task made exactly one repository write — this planning document. Git state unchanged: `main`, `6bb269f`, 145 dirty, 0 staged. No application source, test, configuration, dependency, migration, database, role, grant, RLS, production or deployment changes; no commits or pushes. Stop here and await owner approval.
