# ClinicFlow — Complete System Health Audit

**Audit date:** 2026-11-24
**Audit type:** Independent, evidence-based, read-only technical, functional, security and production-readiness assessment
**Commissioned scope:** All layers of ClinicFlow `CA v1` (frontend, backend, REST APIs, authentication, authorization, multi-tenancy, PostgreSQL RLS, database, workflows, billing, security, performance, reliability, UX, accessibility, infrastructure, tests, documentation)

> **Audit-only statement.** This audit created exactly one file: this report. No application source code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, container, CI configuration or deployment was created, modified or executed by the audit team. No database was contacted. No production system was accessed. No commit, tag, push, merge, rebase, build, npm command, Alembic command or pytest run was performed. No existing project file was changed. Read-only static analyzers (`ruff check`, `ruff format --check`, `bash -n`), read-only Git inspection, port probes and read-only filesystem enumeration were the only commands executed; these are recorded in §32.

> **Important target-path disclosure.** The harness-designated workspace root (`C:\Users\DELL\Videos\Documents\Projects\Samples\3. Clinic appointment\CA v1`) contained **only a `.pytest_cache` directory and no application source**. A filesystem search located the actual ClinicFlow `CA v1` Git repository at:
> `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1`
> All evidence in this report refers to that real repository. This report is written to the designated workspace root as the single authorized deliverable. The empty-workspace condition is itself recorded as finding **ENV-001** and as an audit limitation in §33.

---

## 1. Executive Summary

### 1.1 Verdict

**NOT PRODUCTION READY.** The system is a substantial, genuinely engineered multi-tenant application with unusually strong *foundational* security work, but it is not shippable: the trusted tenant-context architecture is only partially cut over, a parallel production SQL script would dismantle isolation if applied, anonymous booking leaks patient PII, the worker and readiness endpoint are non-functional, refunds are unprotected against double-submission, CI cannot pass on the current tree, and none of the RLS/isolation test layer has executed in any recorded run.

### 1.2 Headline numbers

| Metric | Value |
|---|---|
| Confirmed findings (all severities) | See §26.1 summary table (136 finding IDs) |
| Critical findings | 1 |
| High findings | 31 |
| Medium findings | 57 |
| Low findings | 43 |
| Informational findings | 4 |
| Potential / unverified-risk entries | See §27 |
| Frontend routes inventoried | 19 (+ 1 guard-rendered page) |
| Backend API endpoints inventoried | 77 |
| Database tables inventoried | 28 (26 RLS-validated) |
| Alembic revisions | 31, single linear head `b5c100000001` |
| Test functions (static count) | 661 across 58 files; 0 executed in this audit |
| Historical test claims in project docs | 213 passed / 3 failed / 49 skipped / 1 xfailed (2026-10-30, **not** re-executed) |
| Working tree state | 169 dirty entries (62 modified, 107 untracked); 1 commit on `main` |

### 1.3 Top ten blockers

| Rank | Finding | Why it blocks |
|---|---|---|
| 1 | **TN-01** — tenant RLS policies still trust caller-settable GUCs | The central multi-tenant promise is not delivered for tenant tables; a SQL-capable principal can set `app.current_clinic_id` and cross tenants. |
| 2 | **DB-001 / TN-04 / DB-012** — `scripts/enable_rls.sql` is a stale, weaker parallel model | Applying the documented "Production RLS Enablement Script" adds `USING (true)` policies exposing all users (including password hashes) and all idempotency responses. |
| 3 | **QA-002** — the entire RLS/context test layer is skipped | 49 tests (21 request-context + 14 enforcement + 14 corrections) are gated off by unset env flags; skips are exit-0 in CI. |
| 4 | **API-001 / FE-02** — anonymous v1 booking returns full patient PII | Unauthenticated callers can retrieve a matched patient's name, phone, email and DOB; the PII-safe v2 endpoint exists but the frontend does not use it. |
| 5 | **API-003 / TN-06** — `/api/v1/ready` can never return ready | Two probes are hard-coded to `unavailable`; orchestrators will never route traffic or will restart-loop. |
| 6 | **BE-001 / INFRA-004** — tenant worker always aborts and is absent from Compose | No reminders, confirmations, cancellations or receipts are ever delivered. |
| 7 | **BIL-001 / BIL-002 / API-002** — refunds have no row lock and no idempotency | Concurrent or retried refunds can over-refund a payment. |
| 8 | **BE-002 / BIL-005** — production email is a file sink writing decrypted reset tokens; no payment gateway exists | Cleartext account-takeover tokens on disk; "card payments" are unvalidated manual bookkeeping. |
| 9 | **QA-001 / QA-009 / INFRA-005** — no runnable test environment or CI path | Tests require a disposable cluster on port 55432 that is closed; CI lacks migration role passwords and fails lint on 226 errors. |
| 10 | **QA-013** — 169 dirty working-tree entries; all newer security work untracked | CI on `main` would test a materially different, older codebase. |

### 1.4 What is genuinely working (static evidence)

Proof-bound v2 JWTs with session-bound context hashes; Argon2 password hashing and constant-time unknown-user handling; refresh rotation with reuse detection; restricted runtime role with `NOBYPASSRLS`; a `NOLOGIN BYPASSRLS` definer role with no memberships and pinned `search_path`; dedicated auth/platform/auth-worker/public credentials; transaction-local context replay; robust payment and booking idempotency; `FOR UPDATE` invoice locking; composite same-clinic foreign keys; a GiST exclusion constraint preventing normal double bookings; comprehensive log redaction; explicit CORS allowlist and security headers; guarded token storage in the SPA; and an unusually candid internal security record. These are detailed in §31.

---

## 2. Overall System Health Assessment

### 2.1 Production-readiness assessment (independent ratings)

| Domain | Status | Justification |
|---|---|---|
| Frontend readiness | **VERIFIED WITH ISSUES** | All 19 routes, guards, components, forms and API call sites inspected statically; 35 findings including cache leakage on logout, dead deep links, misleading success toasts, refund state bugs, form-validation gaps and accessibility defects. No browser run performed. |
| Backend readiness | **VERIFIED WITH ISSUES** | Full service/core layer inspected; startup, DI, transaction boundaries, validation and error handling present, but worker tick is non-functional and email delivery is a dev sink. |
| API readiness | **VERIFIED WITH ISSUES** | All 77 endpoints inventoried and inspected; auth/role guards and schemas largely consistent; PII leak in v1 booking, unlocked refunds, permanently failing readiness, duplicated role-guard implementations. |
| Authentication readiness | **VERIFIED WITH ISSUES** | Strong token/session primitives verified in source; email verification never enforced, no auth-specific throttling, enumeration on register, no logout-all, demo bootstrap credentials. |
| Authorization readiness | **PARTIALLY VERIFIED** | Server-side role and membership checks present across HTTP paths and services; DB-layer patient-membership self-enrolment unconstrained, public routes use broad runtime credential, platform audit actor uses raw GUC. |
| Database readiness | **VERIFIED WITH ISSUES** | 28 tables, 31-revision single-head chain, strong constraints; model/migration drift on exclusion and notification dedupe, no cumulative-refund constraint, cascade deletion of financial records, missing indexes. |
| Tenant isolation readiness | **FAILED** | Tenant RLS policies still resolve from caller-settable GUCs; trusted ledger cutover covers only four auth policies; B5 clinic identity helpers unused; FORCE RLS not applied; stale script would grant global reads. |
| Security readiness | **FAILED** | Anonymous PII disclosure, cleartext token persistence, rate-limit bypass, image secret-exposure mechanism, incomplete RBAC boundary, no CSP enforcement, tokens in URL query strings. |
| Functional readiness | **PARTIALLY VERIFIED** | Core booking/queue/billing flows exist and are internally consistent; worker/email/readiness/booking-confirmation/deep-link paths are broken or incomplete; no gateway integration. |
| UX readiness | **VERIFIED WITH ISSUES** | Rich loading/empty/error states and confirmations exist; misleading toasts, dead links, hardcoded demo content, stale confirmation display, absent confirmation on refund. |
| Performance readiness | **NOT VERIFIED** | No load test, browser profile or query timing performed; static review found unbounded list endpoints, leading-wildcard searches and a missing paid-at index. |
| Reliability readiness | **FAILED** | `/ready` permanently 503, worker gate always aborts, availability-restore notification failure rolls back state, broad `Exception`→401 masking, no graceful partial-failure evidence. |
| Infrastructure readiness | **FAILED** | Root container, no healthcheck, migration-on-startup race, no worker service, missing migration secrets, dev credentials and placeholder key in Compose, `.env`/`.venv` in build context, broken/destructive setup script. |
| Testing readiness | **FAILED** | Zero tests executed here (DB unavailable); all tests coupled to an autouse destructive DB fixture; 49 security tests silently skipped; vacuous rate-limit assertions; CI fails lint and migration steps; no frontend tests. |

No category is rated `VERIFIED` because either critical parts were not inspected at runtime, or material defects exist.

---

## 3. Audit Scope and Methodology

### 3.1 Method

1. Enumerated the filesystem and resolved the actual repository after detecting the empty designated workspace.
2. Captured a SHA-256 baseline of 416 source/config/doc files outside the repository to enable a final no-modification check.
3. Performed full static inspection in five parallel specialist workstreams: frontend; backend/API; auth/authorization/tenancy/RLS; database/billing; tests/infrastructure/documentation.
4. Cross-checked every load-bearing specialist claim independently by re-reading cited lines (§32 lists the spot-checks).
5. Executed only read-only analyzers and probes.
6. Consolidated 136 uniquely numbered findings, classified by severity and category, with evidence, impact, expected-vs-actual, verification method, confidence and remediation.

### 3.2 Evidence standard

- **CONFIRMED** — directly provable from the inspected source/config at a cited line.
- **POTENTIAL** — plausible under a specific interleaving, configuration or caller; not runtime-proven.
- **SECURITY concern / MISSING implementation / IMPROVEMENT** — labelled explicitly.
- **NOT VERIFIED** — no runtime evidence, no DB catalog, no browser, no load test.
- Historical test numbers quoted from project docs are always labelled as **documented claims**, never as results of this audit.
- A design document or a green historical test record is **not** treated as proof that a control is implemented today.

### 3.3 Explicitly not performed

No HTTP request, browser session, database connection/catalog read, SQL statement, migration, test-suite run, build, container start, npm command, load test, destructive operation, commit or deployment. See §33.

---

## 4. Repository and Architecture Inventory

### 4.1 Structure and major modules

| Layer | Location | Contents |
|---|---|---|
| Backend app | `backend/app/` | `main.py`, `cli.py`, `worker.py`; `api/` (deps, router, v1 with 12 routers, v2 public); `core/` (config, security, errors, logging, redaction, rate_limit, rls_middleware, correlation, idempotency, time); `db/` (base, session, rls, types); `models/` (9 modules); `schemas/` (11 modules); `services/` (15 modules); `tasks/email.py` |
| Database | `backend/alembic/versions/` | 31 revisions, single head `b5c100000001`; `backend/scripts/enable_rls.sql` (stale parallel model) |
| Frontend | `frontend/src/` | React 18 + Vite + TypeScript + Tailwind + React Query; `App.tsx`, `components/`, `lib/`, `pages/{app,auth,platform,public}` |
| Tests | `backend/tests/` | 58 files, 661 static test functions |
| Docs | `docs/` | 140+ files across `audit/`, `security/`, `architecture-evolution/`, `qa/`, `roadmap/`, `PLAN/`, `reports/`, `platform/`, `ops/`, `portal/`, `billing/`, `notifications/`, `clinical/`, `engine/`, `testing/` |
| CI/infra | `.github/workflows/ci.yml`, `backend/Dockerfile`, `docker-compose.yml`, `setup.sh` | Lint/format/type/build/migrate/coverage/Trivy/SARIF; 2 Compose services |

### 4.2 Frontend routes (19 + 1 guard page)

Public: `/`, `/c/:slug`, `/login`, `/register`, `/forgot-password`, `/reset-password`, `/verify-email`, `*`.
Protected: `/app`, `/app/appointments`, `/app/availability`, `/app/notifications`, `/app/queue`, `/app/patients`, `/app/billing`, `/app/reports`, `/app/settings`, `/platform`.
Guard-rendered: `NoAccessPage` (no URL). **Missing:** `/app/appointments/:id` (see FE-05, FE-27).

### 4.3 Backend API routers

`health`, `auth`, `public` (v1), `public` (v2), `clinic`, `catalog`, `availability`, `appointments`, `queue`, `billing`, `reports`, `notifications`, `platform`. All 77 endpoints are tabulated in §7.

### 4.4 Roles

`public/anonymous`, `patient`, `doctor`, `receptionist`, `clinic_admin`, `platform_admin`. The full server-side permission matrix is in §8.3.

### 4.5 Database models / tables (28)

Identity/tenancy: `clinics`, `clinic_branches`, `clinic_settings`, `clinic_memberships`, `clinic_counters`, `users`, `auth_sessions`, `auth_tokens`, `platform_admins`.
Catalog/scheduling: `patients`, `doctors`, `services`, `doctor_services`, `doctor_schedules`, `schedule_exceptions`, `availability_impacts`.
Appointments/queue/billing: `appointments`, `appointment_status_history`, `queue_entries`, `invoices`, `invoice_items`, `payments`, `refunds`.
Platform/ops: `notifications`, `notification_reads`, `notification_outbox`, `audit_logs`, `idempotency_keys`.
The RLS migration validates 26 tables; `availability_impacts` and `notification_reads` were added later (DB inventory gap). Full column/constraint detail is summarised in §10.

### 4.6 Authentication and authorization boundaries

- HTTP: `get_request_db` → `app.begin_request_context(sid, raw_proof, nonce)` → dual GUC write → membership-validated clinic context (`deps.py:82-167`, `tenancy.py:135-218`).
- DB: restricted `clinicflow_app` (RLS subject), `clinicflow_definer` (NOLOGIN/BYPASSRLS function owner), dedicated `clinicflow_auth`, `clinicflow_platform`, `clinicflow_auth_worker`, `clinicflow_public`.
- Public: anonymous session with definer slug/profile lookups, then clinic GUC; **not** on the dedicated public credential (AZ-01).

### 4.7 External integrations

None implemented. No payment gateway SDK/webhook, no SMTP/email API provider (`FileEmailSender` only), no SMS/WhatsApp (explicitly simulated in `f0a7c3b91e4c:198-202`), no Redis, no SENTRY transport verified (DSN configured only), Google Fonts loaded by `index.html` (third-party browser request).

### 4.8 Background / asynchronous operations

`worker.py` tenant tick (advisory-lock serialized) and auth outbox tick (`run_auth_once`); `services/notifications.py` `process_outbox` / `schedule_reminders`; email outbox encryption/redaction; idempotency-key expiry cleanup. The tenant tick cannot run (BE-001); no worker service exists in Compose.

### 4.9 Incomplete / partially implemented features

Email verification (not enforced), real email delivery, real payments/refunds with gateway states, public credential cutover (A1.2), trusted-ledger RLS cutover (only 4 policies), B5 clinic identity policy wiring, FORCE RLS, worker context, readiness public/ledger probes, notification deep links, clinical notes (Phase 08 HELD), platform onboarding/subscriptions (design only), patient-tracking public verification.

### 4.10 Unused, duplicated or disconnected components

`core/idempotency.py` (unused, broken async body read), `core/rls_middleware.py` (unregistered, path-derived tenant data), `get_db_with_rls` (no callers), five local `require_roles` reimplementations, `SlotPicker.publicApi` branch, `canRefund = false`, `_statuses` no-op, `backend/_probe_*.py`/`_rc*.txt`/`_err.txt`, orphan `.pyc` `ir01_f9_v2_upgrade`, generated `tsbuildinfo` and timestamped Vite config committed, `backend/var/dev_mail/*.eml`.

---

## 5. Frontend Audit Results

Static inspection of every file under `frontend/src` plus build configuration. Detailed findings FE-01…FE-35 are in §26.

- **Routing/navigation:** guards are present and consistent (`RequireAuth`, `RequireClinic`, `RequireRole`, `RequirePlatform`), but backend-generated appointment deep links are dead (FE-05, FE-27). Direct URL access, refresh behavior, 404/NoAccess and redirect-on-401 handling are implemented in source. Browser back/forward, session-expiry UX and actual rendered layouts were **not** runtime-verified.
- **Components/UI:** consistent `PageLoader`, `SkeletonRows`, `EmptyState`, `ErrorState`, `StatusBadge`; duplicated action buttons and dead code (FE-34), hardcoded demo clinic names and fake queue/prices (FE-25), misleading copy (FE-24, FE-33), fake "disabled" anchor (FE-30).
- **Forms/validation:** login/register/reset use explicit IDs and validation; most staff forms are `type="button"` with no `<form>` validation, so native `min`/`max` never apply (FE-09…FE-15). Currency-based phone heuristic is wrong for non-India INR and India non-INR clinics (FE-17). Backend validation is inconsistent (BE-006).
- **State management:** single-flight refresh, 401 retry, abort signals, retry exclusions — good; cache and active-clinic state survive logout (FE-01); queue success toast fires before API success (FE-03); refund modal retains stale state (FE-09); `crypto.randomUUID()` unguarded on non-secure origins (FE-16); confirmation restored from `sessionStorage` is never revalidated (FE-18); toast timers not cleared (FE-35).
- **Responsive design:** `.table-wrap { overflow-x-auto }`, responsive grids, print CSS; off-canvas nav remains focusable when closed (FE-08). Actual multi-viewport rendering **not verified**.
- **Accessibility:** focus-visible styling and Escape handling exist; unassociated labels (FE-06), no focus trap/initial focus/restoration in Modal/Drawer (FE-07), focusable hidden nav (FE-08), ≈3.1:1 secondary text contrast (FE-23), empty-scheme links (FE-30).
- **Security in frontend:** no XSS sinks found; tokens not in browser storage; open-redirect allowlist in `lib/standalone.ts`; but demo credentials including platform admin rendered unconditionally (FE-21), reset/verify tokens in URL query strings (FE-20), CSP env flags unused (FE-22), dev mail path shown in production UI (FE-29), v1 public booking used instead of PII-safe v2 (FE-02).
- **Integration:** every frontend API path exists on the backend; base URL from `VITE_API_URL`; error envelope matches. No frontend test framework exists.

---

## 6. Backend Audit Results

Detailed findings BE-001…BE-018 in §26.

- **Startup/config:** strict production secret validation (missing/placeholder/<32 chars rejected), pooling-mode validation, docs/OpenAPI disabled in production, security headers, CORS allowlist, sanitized 500 handler with correlation ID — strong.
- **Middleware order:** `CorrelationMiddleware` plus `request_context`; rate limiter added only in production and ends up outside the correlation middleware, so 429 responses lack correlation ID (BE-017).
- **DI/session lifecycle:** one request session, `RLSSession.after_begin` context replay, nonce-bound cleanup, explicit rollback/close. Broad `except Exception` during context establishment converts any failure to 401 (BE-011).
- **Validation:** Pydantic schemas plus service checks are authoritative; however phone validation is public-route-only (BE-006), several free-text fields are unbounded (BE-013), and per-endpoint rate limits are dead constants (BE-008).
- **Business logic:** booking/advisory-lock/idempotency, availability operations, queue, billing are substantial; walk-ins bypass overlap protection (BE-004), `find_or_create_patient` is TOCTOU-prone (BE-005), availability restore is not failure-isolated (BE-014).
- **Reliability:** worker tick always aborts (BE-001), dev file email sink persists decrypted reset tokens (BE-002), setup script broken/destructive (BE-007), Docker posture weak (BE-012).
- **Dead code:** `core/idempotency.py` and `core/rls_middleware.py` contain unsafe/broken patterns if ever enabled (BE-009); unused imports.

---

## 7. API Audit Results

### 7.1 Endpoint inventory (77 endpoints)

| Module | Endpoints | Auth / role notes |
|---|---|---|
| Health/root | `GET /`, `GET /api/v1/health/pool-affinity`, `GET /api/v1/health`, `GET /api/v1/ready` | none; `/ready` always 503 (API-003); pool-affinity exposes environment/PIDs (BE-018) |
| Auth (9) | `POST register`, `login`, `refresh`, `logout`, `GET me`, `POST forgot-password`, `reset-password`, `verify-email`, `resend-verification` | refresh/logout use cookie + `require_trusted_origin`; others anonymous or Bearer |
| Public (5) | v1: `GET /clinics`, `GET /clinics/{slug}`, `GET /clinics/{slug}/availability`, `POST /clinics/{slug}/book`; v2: `POST /clinics/{slug}/book` | anonymous; v1 booking leaks PII (API-001); v1/v2 overlap |
| Clinic admin (9) | `GET/PATCH /clinics/{id}`, `GET/PUT /settings`, `GET/POST /branches`, `GET /memberships`, `POST /staff`, `PATCH /memberships/{id}` | any role for reads; clinic_admin for writes |
| Catalog/scheduling (17) | services, doctors, patients, schedules, schedule-exceptions CRUD | staff reads; clinic_admin writes; patients list capped 1–100 |
| Availability (9) | availability, status, delay, unavailable, restore, doctors, affected, coordination, patient-impacts | patient-impacts patient-only in handler; others staff |
| Appointments (8) | list, create, walk-in, detail, reschedule, cancel, status action, patient appointments | any role + service-level object scoping; patient forced self-only |
| Queue (2) | `GET /queue`, `POST /queue/{entryId}/{action}` | admin/receptionist/doctor; doctor auto-filtered |
| Billing (5) | invoice detail, record payment, receipt, refund, payment list | admin/receptionist for money writes; refunds unprotected (API-002) |
| Reports (4) | overview, appointments, revenue, utilization | admin/receptionist; 366-day cap |
| Notifications (3) | list, unread-count, mark read | any role + ownership filter |
| Platform (3) | clinics, stats, set clinic status | platform admin via dedicated DB + F12 |

### 7.2 Cross-cutting API observations

- **Method/path consistency:** all called paths exist; no duplicate methods on the same path; v1/v2 public booking is the only functional overlap.
- **Validation:** `page_size` bounded 1–100 on list endpoints; date ranges capped (62 days availability, 366 days reports); several unbounded list endpoints (services, doctors, schedules, exceptions, queue, patient-impacts).
- **Errors:** standard `{ error: { code, message, details } }` envelope; rate-limit 429 uses raw `{"detail"}` (BE-017); broad exception→401 masks backend faults (BE-011).
- **Rate limiting:** bypassable via attacker-controlled `X-API-Key`, in-memory and unbounded, production-only, per-endpoint limits unused (BE-003, BE-008, AU-02).
- **Sensitive exposure:** anonymous booking PII (API-001), pool-affinity diagnostics (BE-018), idempotency cache stores patient names (BIL-004).
- **No destructive API operation was executed against any shared or production data.**

---

## 8. Authentication and Authorization Audit

### 8.1 Authentication lifecycle

| Stage | Verified in source | Gap |
|---|---|---|
| Registration | Argon2 hash, `is_verified=false`, generic-ish flow | `EMAIL_TAKEN` discloses account existence (AU-04); verification not enforced (AU-01) |
| Login | Constant-time dummy hash, strict v2 token mint, session bound to password hash | No auth-specific throttle/lockout (AU-02) |
| Logout | Revokes current session, proof-bound access token dies with it | No logout-all API (AU-05) |
| Token validation | HS256, v2-only, `sid`/`ctx`/`jti`, type/sub/iat/exp, context proof hashed | — |
| Refresh | Hash at rest, rotation with reuse detection revoking family | Origin check optional; `cookie_secure` unvalidated in prod (AU-03) |
| Password reset | Single-use token, session revocation on reset | Token in URL query string (FE-20); raw token in outbox body and on disk (BE-002) |
| Account status | `is_active` checked; disabled accounts rejected | `is_verified` never used as a gate (AU-01) |
| Bootstrap | Platform admin seeded from CLI | Known demo password, printed to console (AU-07, BE-015) |

### 8.2 Authorization enforcement

Role checks exist at both API dependencies and service layer; no role or clinic id is trusted from a request parameter for authorization (clinic id from URL is membership-validated before context is set). IDOR is mitigated by service-level object scoping (`booking.py:788-799`, `billing.py:173-214`, `catalog.py:530-533`). Platform routes use a separate credential and definer gate.

### 8.3 Role-permission matrix (from source)

| Capability | anonymous | patient | doctor | receptionist | clinic_admin | platform_admin |
|---|---|---|---|---|---|---|
| Public directory/booking | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Auth register/login/forgot/reset/verify/refresh/logout | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `/auth/me`, resend-verification | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Tenant endpoints (active membership required) | ❌ | own clinic | own clinic | own clinic | own clinic | ❌ (no membership → 404) |
| Appointments: list/create/reschedule/cancel | — | own only | own doctor | all | all | — |
| Walk-in / status changes | — | ❌ | partial (own) | check-in/start/no-show | all | — |
| Queue | — | ❌ | ✅ | ✅ | ✅ | — |
| Patients: list/create/update | — | read own | ✅ | ✅ | ✅ | — |
| Services/doctors/schedules/settings/branch writes | — | ❌ | read-only | mostly read-only | ✅ | — |
| Billing: payments/refunds/list | — | ❌ | ❌ | ✅ | ✅ | — |
| Billing: invoice/receipt read | — | own only | own only | ✅ | ✅ | — |
| Reports | — | ❌ | ❌ | ✅ | ✅ | — |
| Notifications | — | own | own | own | own | — |
| `/api/v1/platform/*` | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |

### 8.4 Findings summary

AU-01 (verification never enforced), AU-02 (auth throttling), AU-03 (Origin/cookie), AU-04 (enumeration), AU-05 (logout-all), AU-06 (password policy/Argon2 params), AU-07 (demo bootstrap), AZ-01 (public credential), AZ-02 (self-enrolment), AZ-03 (platform audit actor), plus FE-20/FE-21.

---

## 9. Multi-Tenant Security and RLS Audit

### 9.1 Architecture as implemented

1. **Runtime role** `clinicflow_app`: `NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS`; RLS enabled on tenant tables; policies `TO clinicflow_app`; fail-closed predicates `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL`.
2. **Context ledger** `app_private.request_context` owned by the definer role; `begin_request_context(sid, raw_proof, nonce)` validates session + proof + active user and stores a `kind='user'` row; `begin_clinic_context(clinic_id, nonce)` revalidates membership/clinic and replaces it with a `kind='clinic'` row; backend-PID- and TTL-bound.
3. **Trusted getters** `trusted_user_id()`, `trusted_clinic_id()`, `trusted_staff_clinic_id()`, `trusted_clinic_user_id()`.
4. **Definer role** `clinicflow_definer`: `NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT`, zero members, owns no tables, pinned `search_path`, `PUBLIC` revoked, narrow grants.
5. **Dedicated credentials** for auth, platform, auth-worker and public.

### 9.2 Cutover status (critical)

| Policy group | Getter used | Status |
|---|---|---|
| `users_read_self`, `users_update_self`, `session_isolation`, `token_isolation` | `app.trusted_user_id()` | **Cut over** (`a22g10000001`) |
| All other tenant policies (patients, appointments, invoices, payments, doctors, queue, notifications, audit, idempotency, etc.) | `app.current_clinic_id()` / `app.current_user_id()` GUCs | **NOT cut over** (`ec102d445fbc`) |

The project's own test docstring states: *"These tests do NOT claim trusted-ledger enforcement (policies are still GUC based)"* (`tests/test_a22_group2_no_context_rls.py:5-6`). B5 helpers (`trusted_clinic_user_id`, `is_active_clinic_admin_for_clinic_context`) are defined but referenced by no policy; `begin_clinic_context` deletes the `kind='user'` row, making `trusted_user_id()` NULL for clinic-context operations (TN-02). FORCE RLS is not enabled anywhere (TN-03).

### 9.3 Cross-tenant scenarios

| Scenario | Status |
|---|---|
| Clinic A reads Clinic B patients/appointments/billing via HTTP parameter manipulation | **Not verified at runtime**; static code validates membership and scopes by validated clinic id; no client-controlled tenant id reaches `set_config` in reviewed HTTP code |
| Same via direct SQL on the runtime credential with forged GUC | **Security concern, statically confirmed possible** (TN-01) — not executed |
| Anonymous public booking crosses clinics | **Not verified**; public clinic id is resolved by definer slug lookup then clinic GUC; public routes use broad runtime credential (AZ-01) |
| Receptionist/doctor/patient reads another tenant's data | **Not verified at runtime**; service scoping present in source |
| Pooled connection reuse with stale context | Static evidence of replay/cleanup in `RLSSession`; runtime test layer skipped (QA-002) |
| Missing/malformed context | Static fail-closed behavior in `deps.py`; runtime test layer skipped |

**Documentation contradiction:** `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md:465-468` claims forged GUCs become ineffective; tenant policies do not implement this. Root cause classified `CONFIRMED` at source level.

---

## 10. Database Audit

### 10.1 Schema summary

- 28 tables; 26 validated by the RLS migration; `Uuid` PKs with Python-side `uuid4`; `TIMESTAMPTZ` via `TimestampMixin` on most core tables; non-native enums as `VARCHAR(40)` + CHECK.
- Strong composite same-clinic FKs on `appointments`, `appointment_status_history`, `queue_entries`, `invoices`, `invoice_items`, `payments`, `refunds` prevent cross-tenant linking.
- GiST exclusion `appointments_no_double_booking` on `(clinic_id, doctor_id, tstzrange(occupied_start_at, occupied_end_at, '[)'))` where status in active set and source ≠ `walk_in`.
- Atomic counters via `INSERT … ON CONFLICT DO UPDATE … RETURNING`.
- No soft-delete columns; `is_active` flags only. Financial tables `ON DELETE CASCADE` from `clinics` (DB-007).
- Missing: cumulative-refund constraint, invoice-total-to-items constraint, currency format checks, FK from `schedule_exceptions.actor` ids, paid-at index, model declaration of exclusion constraint and notification dedupe index.

### 10.2 Migration chain

31 revisions, one head `b5c100000001`, no forks, no duplicate ids, all down-revisions resolve. Passwords sourced from env (no hardcoded production secrets in migrations). Several downgrades intentionally no-op; `ec102d445fbc` downgrade disables RLS and drops the role ("disposable test environments only"). Orphan compiled artifact `ir01_f9_v2_upgrade.cpython-313.pyc` has no source (TN-07, DB-005).

### 10.3 RLS script conflict

`backend/scripts/enable_rls.sql` is an obsolete Stage-1 model: grants broad DML/EXECUTE, creates `users_select_all … USING (true)` and `idempotency_all … USING (true)`, contains no trusted getters, no N7 revocations, no guard trigger, and comments claim FORCE RLS while issuing only `ENABLE ROW LEVEL SECURITY`. Applying it would materially weaken isolation (DB-001, DB-012, TN-03, TN-04, DB-018).

---

## 11. Patient Workflow Audit

| Step | Implementation status | Finding |
|---|---|---|
| Open public clinic directory | Implemented (`GET /public/clinics`); hardcoded demo content in UI | FE-25 |
| Select department/service and doctor | Implemented via public profile + availability | — |
| View available slots | Implemented; 62-day cap; timezone handling mixed | FE-12, FE-17 |
| Submit booking | Implemented on both v1 and v2; per-slot idempotency; exclusion constraint | API-001, FE-02, FE-16, BE-005 |
| Receive confirmation | Confirmation returned; UI relies on full `AppointmentOut`; client-side `sessionStorage` display never revalidated | API-001, FE-02, FE-18 |
| View appointment information | Confirmation screen only; no authenticated patient appointment-history route in SPA | FE-18, FE-27 |
| Cancel / reschedule | Backend endpoints exist with cutoff rules; no public/patient self-service UI flow found | MISSING (§28) |
| Notifications of changes | Backend generates links; SPA ignores `notification.link`; email never delivered | FE-27, BE-001, BE-002 |

**Not verified at runtime:** no browser session, no actual booking, no email receipt.

---

## 12. Receptionist Workflow Audit

| Step | Status | Finding |
|---|---|---|
| Login | Implemented | FE-21 (demo creds shown) |
| View appointments / daily schedule | Implemented; dashboard queries only today and ignores doctor filter | FE-26 |
| Create appointment / walk-in | Implemented; walk-ins bypass overlap protection | BE-004 |
| Reschedule / cancel | Implemented with reason/status checks and confirmations; cancellation voids partially paid invoices without refund | BIL-008 |
| Manage patients | Implemented; edit form lacks validation; duplicate patients possible | FE-10, BE-005, BE-006 |
| Queue management | Implemented; success toast shown before API result | FE-03 |
| Availability coordination | Implemented; affected list shows only first doctor; no pending guard | FE-04, FE-28, BE-014 |
| Billing | Implemented manual payments with idempotency; refunds unprotected and no confirmation dialog | BIL-001/002, FE-09, FE-31 |
| Reports | Implemented; misleading chart unit labels | FE-33 |

---

## 13. Doctor Workflow Audit

| Step | Status | Finding |
|---|---|---|
| Login / assigned appointments | Implemented; backend scopes list to doctor; dashboard copy says "your list" but query has no doctor filter | FE-26 |
| Daily schedule | Implemented via `/schedules`, `/availability`, `/queue` (doctor auto-filtered) | — |
| Manage availability (delay/unavailable/restore) | Implemented; custom delay bounds unenforced; datetime ordering/timezone unvalidated; restore notification not failure-isolated | FE-11, FE-12, BE-014, DB-014 |
| Update appointment statuses | Implemented (start/complete/no_show on own appointments) | — |
| Changes reflected in other interfaces | Availability impacts/queue/invalidation implemented; affected list UI incomplete; notifications not delivered | FE-04, FE-27, BE-001 |

---

## 14. Clinic Administrator Workflow Audit

Implemented: clinic PATCH/settings/branches/services/doctors/schedules/exceptions CRUD, staff creation and membership status changes, appointments/queue/billing/reports review. Notable gaps: schedule creation allows inverted times and uses UTC default date (FE-13), service modal bypasses validation (FE-14), staff form validates only password/specialty and sets static credentials with no forced rotation (FE-15), membership-write DB policy likely fails after clinic context switch (TN-02), billing refund gaps (BIL-001/002), financial records cascade-delete with clinic (DB-007).

---

## 15. Platform Administrator Workflow Audit

Implemented: `GET /platform/clinics`, `GET /platform/stats`, `PATCH /platform/clinics/{id}/status` via dedicated platform credential and definer gate F12-F15; SPA console exists and guards the route. Gaps: platform console formats mixed-currency totals as INR (FE-32), platform audit actor in F15 uses raw GUC (AZ-03), patient-membership self-enrolment unconstrained (AZ-02), known demo platform admin credential if seeded (AU-07, BE-015), no onboarding/subscriptions implementation (§28), platform GUC trust boundary historically recorded as BLOCKED in project docs now partially addressed for auth only.

---

## 16. Appointment and Scheduling Edge Cases

| Scenario | Assessment |
|---|---|
| Two patients book same slot | GiST exclusion + advisory lock + 23P01 handling for normal bookings (static, strong) |
| Simultaneous requests / double-click booking | Idempotency key + advisory xact lock + `submitGuardRef` in SPA (static) |
| Duplicate appointment submissions | Idempotency replay for authenticated and public bookings |
| Walk-in overlap | **Unprotected** (BE-004, DB-019) |
| Booking in past / outside hours | `bookable_slot` checks notice/cutoff/hours in service; frontend validation gaps (FE-12/13) |
| Doctor becomes unavailable after booking | `availability_impacts` records original/estimated/rescheduled times separately (positive); UI lists only first doctor (FE-04); notifications never delivered (BE-001) |
| Rescheduling conflicts | Re-check with `exclude_appointment_id` + 23P01 handling (positive) |
| Invalid status transitions | Application-only enforcement (DB-014) |
| Cancellation after slot reassigned | Exclusion constraint covers active statuses; terminal states may overlap by design |
| Timezone/DST | `TIMESTAMPTZ` storage; clinic timezone used in queue day; `datetime-local`→UTC uses browser zone (FE-12); UTC default effective date (FE-13) |
| Concurrent staff changes | No application-level optimistic locking on schedule/settings writes; **NOT VERIFIED** |

No runtime concurrency test was executed.

---

## 17. Billing and Payment Audit

### 17.1 Implementation status

Real, internally consistent **manual bookkeeping**: invoice auto-created per appointment; atomic reference counters; `clinic_admin`/`receptionist` only for money writes; `FOR UPDATE` invoice lock; payment idempotency (`Idempotency-Key` with reserve/complete transaction); receipts and audit rows; partial/full refunds with status recalculation; paginated payment list.

### 17.2 Explicitly NOT implemented

No payment gateway (Stripe/RazorPay/PayU/Cashfree), no authorize/capture/tokenization, no signed webhooks, no `pending`/`failed` payment or refund states, no gateway refund IDs, no chargebacks/disputes/settlement/reconciliation, no tax/discount/multi-currency conversion, no real SMS/WhatsApp. `method=card` is a label only; `reference` is unvalidated free text.

### 17.3 Financial risks

BIL-001 refund TOCTOU (no `FOR UPDATE` on payment, no cumulative-refund constraint); BIL-002 no refund idempotency; BIL-003 optional payment idempotency; BIL-004 clinic-wide idempotency scope caching patient names; BIL-008 cancelling voids partially paid invoices without refund; BIL-009 refund totals filtered by payment date rather than refund date; API-002 duplicates BIL-001/002.

**No real payment or financial transaction was triggered.**

---

## 18. Application Security Audit

| OWASP area | Assessment |
|---|---|
| Injection | No SQL injection found in request paths; all `text()` calls parameterized; only f-string SQL is a hardcoded `TRUNCATE` list in `cli.py:73`. Command injection: none found. |
| Broken access control | HTTP path role/membership checks present; DB-layer gaps TN-01, TN-02, AZ-01, AZ-02, DB-001. |
| Cryptographic failures | Argon2, strict JWT v2, hashed tokens, outbox encryption; Argon2 params unpinned (AU-06); reset tokens in URLs (FE-20) and on disk (BE-002). |
| Security misconfiguration | Root container, placeholder SECRET_KEY in Compose, `COOKIE_SECURE=false`, no CSP enforcement, `.env` in build context, dev diagnostics endpoint, unvalidated `brand_color`. |
| Sensitive data exposure | Anonymous v1 booking PII (API-001), idempotency cache PII (BIL-004), decrypted tokens in `.eml` (BE-002). |
| SSRF | No outbound URL fetch from user input found; no gateway/provider integration exists. |
| XSS | No frontend sinks (`dangerouslySetInnerHTML`, `innerHTML`, `eval`, `document.write`) found; no CSP; `brand_color` unvalidated (POTENTIAL stored-CSS injection). |
| CSRF | Bearer tokens for data writes (correct); `require_trusted_origin` on cookie refresh/logout only and optional Origin (BE-010, AU-03). |
| Rate limiting / abuse | Bypassable via `X-API-Key`, in-memory, production-only, unbounded buckets, per-endpoint limits unused (BE-003/008, AU-02). |
| Secrets management | `.env` gitignored and untracked; but baked into image via `COPY . .` with no `.dockerignore` (INFRA-002); hardcoded default DSN in `alembic.ini` and config (DB-003); demo password (BE-015, AU-07). |
| Headers | X-Content-Type-Options, X-Frame-Options, Referrer-Policy (backend), Permissions-Policy, HSTS in production; no CSP; frontend `Referrer-Policy` meta absent (FE-22). |
| Logging/monitoring | Strong recursive redaction, `hide_parameters=True`, generic 500 handler; 429 lacks correlation ID; broad 401 masking (BE-011, BE-017). |
| Dependency risk | Python version ranges without lock (INFRA-007); floating `trivy-action@master`; frontend has committed lockfile. |

All checks are static; no external scanning or exploitation was performed.

---

## 19. Performance Audit

**No load test, browser profile or query timing was performed — NOT VERIFIED.** Static risks:

- Unbounded list endpoints: services, doctors, schedules, schedule-exceptions, queue, patient-impacts (§7).
- Missing `(clinic_id, paid_at DESC)` index for the common payment list/report path (DB-010).
- Leading-wildcard `ILIKE '%…%'` search on patient name, receipt number, payment reference (BIL-011).
- In-memory rate-limit buckets never evicted (BE-003).
- `crypto.randomUUID()` invoked on every React render (FE-16).
- `useRef(initialValue)` argument evaluated each render; query cache retains PII until logout (FE-01).
- Docker image includes a 117 MB Windows venv (INFRA-002).
- No frontend bundle-size measurement or React re-render profiling.

---

## 20. Reliability and Error Handling Audit

| Failure mode | Status |
|---|---|
| Backend unavailable | Frontend shows `ErrorState` with retry; backend sanitized 500 handler — static only, not runtime-tested |
| Database unavailable | `/health` reports degraded; `/ready` always 503 regardless (API-003); broad `Exception`→401 during context setup (BE-011) |
| `/ready` truthfulness | **FAILED** — hard-coded unavailable probes (API-003, TN-06) |
| Worker partial failure | Tenant tick aborts every time (BE-001); `run_forever` logs and continues silently |
| Availability restore failure | Notification failure rolls back restored state (BE-014) |
| Transaction boundaries | Booking/payment/idempotency use explicit transactions and locks (positive); refund commits inside service (BIL-007) |
| Retry behavior | Frontend retries exclude 401/403/404 and disable mutation retries (positive); refund retry can double-refund (BIL-002) |
| Startup/shutdown | Strict config validation; migration-on-startup race across replicas (BE-012); no Compose worker; no backup/restore job (INFRA-010) |
| Timeout handling | No explicit HTTP client timeouts observed in frontend `api.ts`; **NOT VERIFIED** at proxy level |

---

## 21. UI/UX Audit

Strengths: consistent loading/empty/error states, confirmations on destructive appointment/schedule/clinic actions, role-filtered navigation, status badges, print CSS for receipts, accessible toasts (`role="status"`).

Problems: queue success announced before API success (FE-03); affected-appointments list truncated to first doctor (FE-04); appointment deep links ignored (FE-05, FE-27); refund modal stale state and no confirmation (FE-09, FE-31); dashboard mislabeled "upcoming"/"your list" (FE-26); hardcoded clinic names, fake queue and "from 0" prices (FE-25); misleading privacy footer (FE-24); misleading chart currency labels (FE-33); platform currency formatting (FE-32); dev path shown to production users (FE-29); duplicate payment buttons and dead code (FE-34); empty `mailto:`/`tel:` links (FE-30).

---

## 22. Accessibility Audit

**No screen-reader or keyboard runtime test was performed.** Static findings:

- `Field` renders `<label>` without `htmlFor` and inputs without `id`; errors not linked via `aria-describedby` (FE-06) — affects most staff forms.
- `Modal` has `role="dialog" aria-modal="true"` but no focus trap, initial focus or focus restoration; `Drawer` has no dialog role/name (FE-07) — `aria-modal` overstates behavior.
- Off-canvas mobile nav is translated off-screen but remains in tab order and a11y tree (FE-08).
- `ink-400` (#8494a9) small text ≈3.1:1 on white, below WCAG AA 4.5:1 (FE-23).
- Empty-scheme anchors and pointer-events-none "disabled" anchor remain focusable (FE-30).
- Positive: `focus-visible` styling, Escape-to-close, semantic status toasts.

---

## 23. Cross-Module Integration Audit

| Integration | Status |
|---|---|
| Appointment creation → availability/slot consumption | Backend consistent; exclusion constraint + availability recalculation; UI affected-list incomplete (FE-04) |
| Cancellation → slot release / invoice void | Slot released; invoice voided while payments remain — accounting gap (BIL-008) |
| Doctor availability → booking availability / notifications | Backend impacts recorded; notifications never delivered (BE-001); UI shows only first doctor (FE-04) |
| Queue ↔ appointments | Invalidation wired; misleading success toast (FE-03) |
| Billing ↔ appointment/clinic | Composite same-clinic FKs; idempotency caching PII; refund races (BIL-001/004) |
| Role permissions across modules | Consistent in source; DB policy mismatch after clinic-context switch (TN-02) |
| Frontend state ↔ backend changes | React Query invalidation; stale cache survives logout (FE-01); stale client-side confirmation (FE-18) |
| API contracts ↔ frontend expectations | All called paths exist; envelope matches; public booking uses PII-heavy v1 instead of v2 (FE-02) |
| Backend-generated links ↔ SPA routes | **Broken** — `/app/appointments?focus=` ignored, `/app/appointments/:id` absent (FE-05, FE-27) |

---

## 24. Infrastructure and Deployment Audit

- `backend/Dockerfile`: single stage, root user, no healthcheck, `pip install .` before sources (effectively empty wheel), `COPY . .` without `.dockerignore` (bakes `.env` and 117 MB `.venv`), startup `alembic upgrade head && uvicorn` on every replica (INFRA-002, BE-012).
- `docker-compose.yml`: only `db` and `api`; no worker; fixed credentials `clinicflow/clinicflow`; DB published on host `5433`; placeholder `SECRET_KEY`, `ENVIRONMENT=development`, `COOKIE_SECURE=false`; DB healthcheck and `depends_on: service_healthy` are positives (INFRA-003/004).
- Required migration secrets (`DATABASE_PLATFORM_PASSWORD`, `DATABASE_AUTH_PASSWORD`, `DATABASE_AUTH_WORKER_PASSWORD`, `DATABASE_PUBLIC_PASSWORD`, `DATABASE_RUNTIME_ROLE`, `AUTH_OUTBOX_KEY`) are not in `docker-compose.yml` or `.env.example`; fresh deployment fails at migration (INFRA-005).
- `setup.sh`: corrupted shebang, unclosed command substitution/truncated redirect (syntax error confirmed read-only at line 73), unconditional `DROP DATABASE`, stale paths (INFRA-006, BE-007).
- `backend/.env` exists locally (keys `ENVIRONMENT`, three DB URLs, `SECRET_KEY`, token lifetimes, origins, cookie flags, `DEMO_PASSWORD`, `SENTRY_DSN`); values were not read or reproduced.
- CI: lint/format/type/build/migrate/coverage/Trivy/SARIF jobs exist but fail on 226 lint errors, 82 format violations, missing migration role passwords and an incompatible DB port (QA-008, QA-009).
- Backup/restore, log retention, incident process: **NOT VERIFIED** / absent from Compose (INFRA-010).

---

## 25. Automated Testing Audit

### 25.1 Inventory

58 test files, 661 static test functions. Coverage areas: API workflows, booking/queue/billing/public booking, availability, registration/HTTP auth, idempotency (booking/patient/auth), startup/config/secrets/readiness/log redaction/rate limit, RLS migration/enforcement/corrections, multi-clinic isolation, clinic-context resolution, escalation guards, Stage 4 definer functions, SR-02 Phase 0/1, A1/A2/A21/A22/A23/AF14/AF15/B5. **Zero frontend tests** (`frontend/package.json` has no test script; no `*.test.*`/`*.spec.*`, no Vitest/Playwright config).

### 25.2 Critical test-suite defects

- Every test is coupled to a session-scoped `autouse` fixture that drops/recreates a disposable DB at `127.0.0.1:55432` and runs Alembic (QA-001). Port 55432 is closed here; Docker daemon is down; all 661 tests would error before test bodies.
- 49 tests are unconditionally skipped without `RLS_ENABLED=true` / `TEST_ENV=true`; these are exactly the RLS/request-context layer (QA-002). Skips are exit-0.
- `test_rls_enforcement.py` uses the Sunrise owner fixture to request Lakeside membership, so enabling the skipped suite would fail rather than skip (QA-003).
- `login()` reuses the passed client, overwriting cookies across identities despite a comment claiming isolation (QA-004).
- Rate-limit tests are vacuous (health is exempt; optional header assertions; middleware absent outside production) (QA-005).
- ~31 test bodies assert only status codes; 14 tests assert source-text substrings (QA-006, QA-007).
- One strict xfail encodes an intentionally unimplemented platform policy boundary (QA-010).
- CI fails lint/format and migration steps on the current tree (QA-008, QA-009); 169 dirty VCS entries mean CI on `main` tests a different codebase (QA-013).

### 25.3 Actual execution in this audit

**No test was run.** Execution prerequisites and observed environment are in §32. All pass/fail/skip numbers in this report are attributed historical claims from repository documentation, not results of this audit.

---

## 26. Confirmed Findings — Detailed Evidence

### 26.1 Finding summary table

All finding IDs are unique. "Verification status" describes how the finding was established; **no runtime result is implied** by "CONFIRMED (static)".

| Finding ID | Severity | Category | Module | Title | Verification Status |
|---|---|---|---|---|---|
| ENV-001 | INFORMATIONAL | ARCHITECTURE | Audit environment | Designated workspace empty; audited repo at a different path | CONFIRMED (filesystem) |
| FE-01 | HIGH | SECURITY | AuthProvider | Query cache and active-clinic state never cleared on logout | CONFIRMED (static) |
| FE-02 | MEDIUM | SECURITY | ClinicBooking | Public booking calls v1 instead of PII-safe v2 | CONFIRMED (static) |
| FE-03 | HIGH | FRONTEND | Queue | Success toast fired before API succeeds | CONFIRMED (static) |
| FE-04 | HIGH | FRONTEND | Availability | Affected appointments show only first doctor | CONFIRMED (static) |
| FE-05 | HIGH | FRONTEND | Dashboard/Queue/App | Backend appointment deep links are dead | CONFIRMED (static) |
| FE-06 | MEDIUM | ACCESSIBILITY | Shared UI | Field labels not associated with inputs | CONFIRMED (static) |
| FE-07 | MEDIUM | ACCESSIBILITY | Shared UI | Modal/Drawer lack focus trap and restoration | CONFIRMED (static) |
| FE-08 | MEDIUM | ACCESSIBILITY | AppLayout | Off-canvas nav focusable when closed | CONFIRMED (static) |
| FE-09 | HIGH | FRONTEND | Billing | Refund modal stale state and NaN accepted | CONFIRMED (static) |
| FE-10 | MEDIUM | FRONTEND | Patients | Patient edit form has no validation | CONFIRMED (static) |
| FE-11 | MEDIUM | FRONTEND | Availability | Delay 5–480 hint unenforced | CONFIRMED (static) |
| FE-12 | MEDIUM | FRONTEND | Availability | Unavailability accepts empty/past/inverted datetimes | POTENTIAL (static) |
| FE-13 | MEDIUM | FRONTEND | Settings | Schedule creation lacks time-order validation | CONFIRMED (static) |
| FE-14 | MEDIUM | FRONTEND | Settings | Service modal bypasses HTML validation | CONFIRMED (static) |
| FE-15 | MEDIUM | FRONTEND | Settings | Team member form validates only password/specialty | CONFIRMED (static) |
| FE-16 | MEDIUM | FRONTEND | ClinicBooking/Appointments | Unguarded crypto.randomUUID on non-secure origins | CONFIRMED (static) |
| FE-17 | MEDIUM | FRONTEND | ClinicBooking | Phone validation keyed off currency, not country | CONFIRMED (static) |
| FE-18 | MEDIUM | FRONTEND | ClinicBooking | sessionStorage confirmation never revalidated | POTENTIAL (static) |
| FE-19 | MEDIUM | FRONTEND | VerifyEmail | Double POST under React StrictMode | POTENTIAL (static) |
| FE-20 | MEDIUM | SECURITY | ResetPassword/VerifyEmail | Reset/verify tokens in URL query strings | SECURITY concern (static) |
| FE-21 | MEDIUM | SECURITY | Login | Demo credentials incl. platform admin shown unconditionally | SECURITY concern (static) |
| FE-22 | MEDIUM | SECURITY | Build config | No CSP enforced; env flags unused | SECURITY concern (static) |
| FE-23 | MEDIUM | ACCESSIBILITY | CSS | Secondary text below WCAG AA contrast | POTENTIAL (static) |
| FE-24 | LOW | UX | PublicLayout | Footer falsely says no clinical records stored | CONFIRMED (static) |
| FE-25 | LOW | UX | ClinicDirectory/Dashboard | Hardcoded clinic names, fake queue and "from 0" pricing | CONFIRMED (static) |
| FE-26 | MEDIUM | FRONTEND | Dashboard | "Upcoming" queries only today; doctor list unfiltered | CONFIRMED (static) |
| FE-27 | LOW | FRONTEND | Notifications | Notification links never rendered; target route missing | MISSING (static) |
| FE-28 | LOW | FRONTEND | Availability | No per-action pending guard on coordination | POTENTIAL (static) |
| FE-29 | LOW | UX | ForgotPassword | Dev mail path shown to all users | CONFIRMED (static) |
| FE-30 | LOW | ACCESSIBILITY | Patients | Empty mailto:/tel: links; fake-disabled anchor focusable | CONFIRMED (static) |
| FE-31 | MEDIUM | UX | Billing | Irreversible refund has no confirmation dialog | CONFIRMED (static) |
| FE-32 | LOW | FRONTEND | PlatformConsole | Mixed-currency collections formatted as INR | CONFIRMED (static) |
| FE-33 | LOW | UX | Reports | Misleading currency labels on unitless charts | CONFIRMED (static) |
| FE-34 | INFORMATIONAL | FRONTEND | Appointments/Dashboard/SlotPicker | Dead code and duplicate action affordances | CONFIRMED (static) |
| FE-35 | LOW | FRONTEND | ToastProvider | Toast timers not cleared on unmount | POTENTIAL (static) |
| API-001 | HIGH | SECURITY | v1 public booking | Anonymous booking returns full patient PII | CONFIRMED (static) |
| API-002 | HIGH | API | Billing refunds | No idempotency and no row lock on refund | CONFIRMED (static) |
| API-003 | HIGH | RELIABILITY | Health | /ready can never return ready | CONFIRMED (static) |
| BE-001 | HIGH | RELIABILITY | Worker | Tenant worker tick always aborts | CONFIRMED (static) |
| BE-002 | HIGH | SECURITY | Email/tasks | Production email writes decrypted auth tokens to disk | CONFIRMED (static) |
| BE-003 | MEDIUM | SECURITY | Rate limiting | Client-controlled key, unbounded buckets, dead user-id path | CONFIRMED (static) |
| BE-004 | MEDIUM | BACKEND | Booking | Walk-ins excluded from double-booking protection | CONFIRMED (static) |
| BE-005 | MEDIUM | DATABASE | Patients | find_or_create_patient is TOCTOU-prone | POTENTIAL (static) |
| BE-006 | MEDIUM | BACKEND | Validation | Phone validation only on public booking path | CONFIRMED (static) |
| BE-007 | MEDIUM | RELIABILITY | setup.sh | Broken syntax and destructive DROP DATABASE | CONFIRMED (read-only check) |
| BE-008 | MEDIUM | SECURITY | Rate limiting | Disabled outside production; endpoint limits unused | CONFIRMED (static) |
| BE-009 | LOW | BACKEND | Dead code | Unsafe/broken legacy helpers | CONFIRMED (static) |
| BE-010 | LOW | SECURITY | deps/auth | CSRF guard partial; Origin optional | CONFIRMED (static) |
| BE-011 | LOW | RELIABILITY | deps | Broad Exception converted to 401 | CONFIRMED (static) |
| BE-012 | MEDIUM | INFRASTRUCTURE | Docker | Root container, install order, startup migrations | CONFIRMED (static) |
| BE-013 | LOW | BACKEND | Schemas | Unbounded free-text fields and brand_color | CONFIRMED (static) |
| BE-014 | LOW | RELIABILITY | Availability ops | Restore notification not failure-isolated | CONFIRMED (static) |
| BE-015 | LOW | SECURITY | Config/CLI | Demo password default and credential printing | CONFIRMED (static) |
| BE-016 | LOW | BACKEND | Email | EmailSender abstract stub; no real provider | MISSING (static) |
| BE-017 | INFORMATIONAL | API | Rate limit | 429 envelope and correlation ID inconsistency | CONFIRMED (static) |
| BE-018 | INFORMATIONAL | SECURITY | Health | Unauthenticated pool-affinity diagnostics | CONFIRMED (static) |
| DB-001 | HIGH | SECURITY | enable_rls.sql | Stale script exposes all users and password hashes | CONFIRMED (static) |
| DB-002 | MEDIUM | SECURITY | Grants | Over-broad grants and default privileges | CONFIRMED (static) |
| DB-003 | LOW | SECURITY | alembic.ini | Hardcoded default DB credentials | CONFIRMED (static) |
| DB-004 | LOW | DOCUMENTATION | DB audit doc | Migration audit documentation stale | CONFIRMED (static) |
| DB-005 | LOW | DATABASE | Orphan artifact | Compiled migration with no source | POTENTIAL (static) |
| DB-006 | MEDIUM | DATABASE | Models/migration | Notification dedupe index missing from model | CONFIRMED (static) |
| DB-007 | MEDIUM | DATABASE | Financial tables | Clinic deletion cascades to financial records | CONFIRMED (static) |
| DB-008 | MEDIUM | DATABASE | schedule_exceptions | Actor ids have no FK | CONFIRMED (static) |
| DB-009 | MEDIUM | DATABASE | Scheduling | Missing same-clinic composite FKs | POTENTIAL (static) |
| DB-010 | MEDIUM | PERFORMANCE | Payments | Missing paid-at index; leading-wildcard search | CONFIRMED (static) |
| DB-011 | LOW | DATABASE | Migration | Destructive/non-idempotent downgrade | CONFIRMED (static) |
| DB-012 | MEDIUM | SECURITY | enable_rls.sql | Global idempotency policy exposes cached PII | CONFIRMED (static) |
| DB-013 | HIGH | DATABASE | Appointment model | Exclusion constraint missing from ORM model | CONFIRMED (static) |
| DB-014 | LOW | DATABASE | Status enums | Status transitions only in application | CONFIRMED (static) |
| DB-015 | LOW | DATABASE | Invoices | Total not constrained to line items | CONFIRMED (static) |
| DB-016 | LOW | DATABASE | Currency | Currency format/consistency unchecked | CONFIRMED (static) |
| DB-017 | LOW | DATABASE | Timestamps | Inconsistent timestamp mixins | CONFIRMED (static) |
| DB-018 | LOW | TESTING | RLS corrections | RLS tests inspect only one artifact | CONFIRMED (static) |
| DB-019 | LOW | DATABASE | Exclusion predicate | Walk-ins/terminal statuses excluded | CONFIRMED (static) |
| BIL-001 | HIGH | SECURITY | Refunds | Refund TOCTOU permits over-refunding | CONFIRMED/POTENTIAL race |
| BIL-002 | HIGH | API | Refunds | No refund idempotency | CONFIRMED (static) |
| BIL-003 | MEDIUM | SECURITY | Payments | Payment idempotency optional | CONFIRMED (static) |
| BIL-004 | MEDIUM | SECURITY | Idempotency | Clinic-wide scope caches patient PII | CONFIRMED (static) |
| BIL-005 | HIGH | ARCHITECTURE | Billing | No payment gateway, states or webhooks | MISSING (static) |
| BIL-006 | LOW | BACKEND | Amount validation | No currency/max checks | CONFIRMED (static) |
| BIL-007 | LOW | RELIABILITY | Refunds | Service commits transaction itself | CONFIRMED (static) |
| BIL-008 | MEDIUM | DATABASE | Cancellation | Partially paid invoices voided without refund | CONFIRMED (static) |
| BIL-009 | LOW | BACKEND | Payment list | Refund totals filtered by payment date | CONFIRMED (static) |
| BIL-010 | LOW | BACKEND | Receipts | Non-deterministic previous-payment tie handling | CONFIRMED (static) |
| BIL-011 | LOW | PERFORMANCE | Payment search | Leading-wildcard ILIKE | CONFIRMED (static) |
| BIL-012 | LOW | SECURITY | Payment reference | Free-text reference echoed to clients | POTENTIAL (static) |
| BIL-013 | LOW | ARCHITECTURE | Refunds | No external id or failure states | MISSING (static) |
| TN-01 | CRITICAL | TENANT_ISOLATION | RLS policies | Tenant RLS still trusts caller-settable GUCs | CONFIRMED (static) |
| TN-02 | MEDIUM | TENANT_ISOLATION | B5 helpers | Clinic identity helpers unused; trusted_user_id NULL | CONFIRMED (static) |
| TN-03 | MEDIUM | TENANT_ISOLATION | FORCE RLS | FORCE RLS never enabled; script comment false | CONFIRMED (static) |
| TN-04 | MEDIUM | TENANT_ISOLATION | enable_rls.sql | Stale weaker parallel security model | CONFIRMED (static) |
| TN-05 | LOW | TENANT_ISOLATION | rls_middleware | Dead middleware with misleading docstring | CONFIRMED (static) |
| TN-06 | MEDIUM | RELIABILITY | Health | /ready cannot pass (duplicate of API-003, different layer) | CONFIRMED (static) |
| TN-07 | LOW | DATABASE | Orphan artifact | ir01_f9_v2_upgrade bytecode without source | POTENTIAL (static) |
| AZ-01 | MEDIUM | AUTHORIZATION | Public routes | Anonymous routes use broad runtime credential | CONFIRMED (static) |
| AZ-02 | MEDIUM | AUTHORIZATION | Membership policy | Self-enrolment as patient not clinic-constrained | POTENTIAL (static) |
| AZ-03 | LOW | AUTHORIZATION | F15 | Platform audit actor uses raw GUC | POTENTIAL (static) |
| AU-01 | MEDIUM | AUTHENTICATION | Auth lifecycle | Email verification never enforced | CONFIRMED (static) |
| AU-02 | MEDIUM | AUTHENTICATION | Rate limiting | No auth-specific limiter/lockout | POTENTIAL (static) |
| AU-03 | LOW | AUTHENTICATION | Cookies/Origin | Origin optional; cookie_secure unvalidated | CONFIRMED (static) |
| AU-04 | LOW | AUTHENTICATION | Register | Account enumeration via EMAIL_TAKEN | CONFIRMED (static) |
| AU-05 | LOW | AUTHENTICATION | Logout | No logout-all API | CONFIRMED (static) |
| AU-06 | LOW | AUTHENTICATION | Password policy | Weak policy; Argon2 params unpinned | CONFIRMED (static) |
| AU-07 | MEDIUM | AUTHENTICATION | Bootstrap | Known demo platform-admin credential | POTENTIAL (static) |
| QA-001 | HIGH | TESTING | conftest | All tests coupled to unavailable disposable DB | CONFIRMED (env + static) |
| QA-002 | HIGH | TESTING | Security tests | Entire 49-test RLS/context layer skipped | CONFIRMED (static) |
| QA-003 | HIGH | TESTING | RLS enforcement | Invalid tenant fixture assumption | CONFIRMED (static) |
| QA-004 | HIGH | TESTING | conftest.login | Cookie isolation claim contradicted by code | CONFIRMED (static) |
| QA-005 | HIGH | TESTING | Rate-limit tests | Vacuous assertions | CONFIRMED (static) |
| QA-006 | MEDIUM | TESTING | Many tests | Status-code-only assertions | CONFIRMED (static) |
| QA-007 | MEDIUM | TESTING | RLS corrections | Source-text assertions as behavioural tests | CONFIRMED (static) |
| QA-008 | HIGH | TESTING | CI | Lint/format gates fail (226 errors, 82 files) | CONFIRMED (executed read-only) |
| QA-009 | HIGH | INFRASTRUCTURE | CI | Migration step cannot succeed | CONFIRMED (static) |
| QA-010 | MEDIUM | TESTING | RLS migration | Strict xfail encodes unimplemented boundary | CONFIRMED (static) |
| QA-011 | MEDIUM | TESTING | Mocks | Mocking hides integration boundaries | POTENTIAL (static) |
| QA-012 | LOW | TESTING | Test hygiene | Dead helper, duplicate import, no lifespan | CONFIRMED (static) |
| QA-013 | HIGH | INFRASTRUCTURE | VCS | 169 dirty entries; CI tests different code | CONFIRMED (git) |
| INFRA-001 | HIGH | INFRASTRUCTURE | Dockerfile | Root, single-stage, no healthcheck | CONFIRMED (static) |
| INFRA-002 | HIGH | SECURITY | Docker context | .env and .venv copied into image | CONFIRMED (static) |
| INFRA-003 | HIGH | SECURITY | Compose | Dev credentials, placeholder key, exposed DB | CONFIRMED (static) |
| INFRA-004 | HIGH | INFRASTRUCTURE | Compose | No worker service | MISSING (static) |
| INFRA-005 | HIGH | CONFIGURATION | Env contract | Migration secrets missing from config samples | CONFIRMED (static) |
| INFRA-006 | HIGH | INFRASTRUCTURE | setup.sh | Broken and destructive setup script | CONFIRMED (read-only check) |
| INFRA-007 | MEDIUM | INFRASTRUCTURE | Supply chain | Unpinned Python deps and CI actions | CONFIRMED (static) |
| INFRA-008 | LOW | INFRASTRUCTURE | Repo hygiene | Committed/stray artifacts | CONFIRMED (static) |
| INFRA-009 | MEDIUM | INFRASTRUCTURE | CSP config | Documented CSP switches not implemented | MISSING (static) |
| INFRA-010 | MEDIUM | INFRASTRUCTURE | Operations | Backup/restore/log retention not evidenced | NOT VERIFIED |
| DOC-001 | HIGH | DOCUMENTATION | README | Describes a different, smaller, older project | CONFIRMED (static) |
| DOC-002 | HIGH | DOCUMENTATION | Status tracker | Stale by 10+ days and a whole migration chain | CONFIRMED (static) |
| DOC-003 | MEDIUM | DOCUMENTATION | Readiness audit | Internally careful but factually stale | CONFIRMED (static) |
| DOC-004 | MEDIUM | DOCUMENTATION | Baseline docs | Contradict Git state (no .git / ruff counts) | CONFIRMED (static) |
| DOC-005 | MEDIUM | DOCUMENTATION | Test handbook | Stale topology and migration head | CONFIRMED (static) |
| DOC-006 | LOW | DOCUMENTATION | QA defect doc | Stale counters | CONFIRMED (static) |
| DOC-007 | MEDIUM | DOCUMENTATION | Security design docs | Overstate implemented enforcement | CONFIRMED (static) |

### 26.2 Detailed evidence — CRITICAL and HIGH findings

**ENV-001 — INFORMATIONAL | ARCHITECTURE | Audit environment**
- *Observation:* The harness-designated workspace contained only `.pytest_cache`; `cmd /c dir /a` showed 0 files. The real repo was found at the `…\Documents\Project\New folder\New folder\Projects\on git\...` path and verified by `.git`, 31 migrations and 58 tests.
- *Why / impact:* An audit executed strictly in the designated workspace would have produced an empty report; incorrect target selection is a material evidence risk.
- *Expected vs actual:* Expected source at workspace root; actual empty root with real code elsewhere.
- *Verification:* filesystem enumeration, `git -C`, `Test-Path`. Confidence: HIGH.
- *Remediation:* Correct the harness working directory mapping or record the canonical repo path in the audit brief.

**TN-01 — CRITICAL | TENANT_ISOLATION | RLS policy cutover**
- *Evidence:* `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:186-206` and throughout: `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL` for patients, appointments (`330-343`), invoices (`360-373`), payments (`390-403`), doctors (`240-253`), etc. `backend/alembic/versions/a22g10000001_a22_group1_trusted_user_identity_policy_cutover.py:7-18` limits cutover to four auth policies. `backend/app/db/session.py` dual-writes both GUCs. `backend/tests/test_a22_group2_no_context_rls.py:5-6`: "policies are still GUC based".
- *Why / problem:* The trusted ledger is authoritative only for `users` and auth-session/token policies. Tenant predicates still read a plain `SECURITY INVOKER` getter over `current_setting()` (`a6fc060e752a:32-38`), which any SQL-capable session can set with `set_config(..., true)`.
- *Impact / security:* Full horizontal cross-tenant read/write for a principal with runtime SQL access (compromised runtime DSN or an injection in an app connection). **Not reachable from a normal HTTP request parameter in the reviewed code.**
- *Expected:* `app.trusted_staff_clinic_id()` / `app.trusted_clinic_user_id()` with ledger validation. *Actual:* caller-settable GUC.
- *Repro (derived, not executed):* `BEGIN; SELECT set_config('app.current_clinic_id','<victim>',true); SELECT count(*) FROM patients; ROLLBACK;`
- *Verification:* static policy-body diff + test docstring; no DB touched. Confidence HIGH (code), exploitation POTENTIAL.
- *Remediation:* Migration flipping all tenant policies to trusted getters; update tests to assert ledger-backed enforcement; remove policy use of `app.current_*`.
- *Prerequisites:* owner decision on role-aware patient/doctor predicates; disposable DB for regression proof.

**FE-01 — HIGH | SECURITY | AuthProvider**
- *Evidence:* `frontend/src/components/AuthProvider.tsx:33-39` `clearSession` resets only auth state; `main.tsx:12-24` creates a `QueryClient` with `staleTime: 15_000`; grep found no `queryClient.clear()`. `AuthProvider.tsx:13-15,25-28` reads/writes `clinicflow.activeClinic` in localStorage but never removes it.
- *Why:* Cached patients, invoices and appointment details survive sign-out; query keys include the same clinic id, so a second user sees the prior user's data immediately.
- *Expected:* purge cache and local clinic selection on logout/expiry. *Actual:* both persist. Confidence HIGH.
- *Remediation:* expose `QueryClient` to `AuthProvider`; call `clear()` in `clearSession`; remove the localStorage key.

**FE-03 — HIGH | FRONTEND | Queue**
- *Evidence:* `Queue.tsx:48-51` fires `toast({ title: label, tone: 'info' })` immediately after `mutate()`, while `onError` at `:45` adds a second error toast and `onSuccess` at `:40-44` only invalidates queries.
- *Why:* Reception sees "Consultation started"/"Visit completed" even when the API rejects; contradictory toasts.
- *Expected:* success toast in `onSuccess`. Confidence HIGH. *Remediation:* move toast into `onSuccess` with mutation variables.

**FE-04 — HIGH | FRONTEND | Availability**
- *Evidence:* `Availability.tsx:371-379`: `const first = doctors[0]`; query params `{ doctor_id: first }`; called with all doctors at `:364`.
- *Why:* With two or more delayed/unavailable doctors, impacts 2..n are omitted; a card can say "3 affected" while none are listed.
- *Expected:* aggregate all doctors. Confidence HIGH. *Remediation:* omit filter for staff aggregate or `Promise.all` per doctor with a key covering all ids.

**FE-05 — HIGH | FRONTEND | Deep links**
- *Evidence:* `Dashboard.tsx:177-180` and `Queue.tsx:184,253` emit `/app/appointments?focus=<id>`; `Appointments.tsx:18` imports no `useSearchParams`/`useLocation`; grep found no `focus` reader; `App.tsx:59` has no `:id` route. Backend emits both formats (`availability_ops.py:299`, `notifications.py:534,562,590`).
- *Why:* Every deep link lands on the generic list with no detail opened; notification links would 404.
- *Expected:* route/param opens `AppointmentDrawer`. Confidence HIGH. *Remediation:* add `/app/appointments/:id` or read `focus` and align backend links.

**FE-09 — HIGH | FRONTEND | Billing refund**
- *Evidence:* `Billing.tsx:370-372` state; no reset when `payment` changes; `:390-397` checks `value <= 0` and `value > refundable`; `NaN` passes both and `JSON.stringify` emits `null`; backend `RefundCreate.amount_minor: int = Field(gt=0)` (`schemas/billing.py:63-65`) returns generic 422.
- *Why:* A refund prepared for one payment carries over to another; non-numeric input produces malformed request.
- *Expected:* reset per payment, `Number.isFinite`. Confidence HIGH. *Remediation:* `useEffect` on `payment?.id` + finite check.

**API-001 — HIGH | SECURITY | v1 public booking**
- *Evidence:* `backend/app/api/v1/public.py:162-173` `response_model=AppointmentOut`; `schemas/appointment.py:59` includes `patient: PatientMini`; `schemas/catalog.py:109-115` exposes `patient_number`, `full_name`, `phone`, `email`, `date_of_birth`; `services/public_bookings.py:27-33` calls `find_or_create_patient`, which matches on email/phone (`services/patients.py:110-128`). v2 (`api/v2/public.py:21-35`) returns `PublicBookingConfirmation` which explicitly excludes PII (`schemas/appointment.py:67-84`).
- *Why / security:* An anonymous caller submitting a victim's known phone/email receives the victim's stored PII in the 201 response.
- *Expected:* minimal confirmation only. Confidence HIGH. *Remediation:* change v1 response model to the v2 projection or deprecate v1 public booking.

**API-002 / BIL-001 / BIL-002 — HIGH | API/SECURITY | Refunds**
- *Evidence:* `api/v1/billing.py:153-166` has no `Idempotency-Key` handling (contrast `add_payment` at `:81-140`); `services/billing.py:412-431` loads Payment via plain `select` with `joinedload(Payment.refunds)` — no `.with_for_update()` (contrast `record_payment` at `:331`); `:432-439` computes refundable from that snapshot; `:440-470` appends and commits; no cumulative-refund DB constraint (`models/billing.py:130-137`).
- *Why / impact:* Two concurrent full-refund requests both see `already_refunded = 0` and can both commit; a retry after a lost response creates a second refund. Financial loss and reconciliation failure.
- *Expected:* `Σ refunds ≤ payment.amount_minor`, replay-safe retries. Confidence HIGH for missing lock/idempotency; POTENTIAL interleaving.
- *Remediation:* `with_for_update()` + idempotency reserve/complete + DB cap trigger; add concurrency test.

**API-003 / TN-06 — HIGH | RELIABILITY | `/ready`**
- *Evidence:* `health.py:293-300` `_probe_public()` returns `_UNAVAILABLE` ("No public engine or credential exists in this tree yet"); `:303-310` `_probe_ledger()` returns `_UNAVAILABLE` ("ledger and its getters do not exist"); `:362-371` both included in `checks`; `:376-378` `all(value == _OK …)` then 503. Contradicted by `f0a7c3b91e46`, `a20000000001`, `a1c0d1000001`, and call sites in `public.py:105`, `deps.py:131`.
- *Expected:* ready when dependencies healthy. *Actual:* unconditional 503. Confidence HIGH.
- *Remediation:* implement real probes or exclude not-applicable checks from `all()`.

**BE-001 — HIGH | RELIABILITY | Worker**
- *Evidence:* `worker.py:36-48` `_require_valid_context` reads `db.info['rls_context']` and raises if empty; `:51-56` gate precedes `schedule_reminders`/`process_outbox`; `:75-79` `SessionLocal()` with no `set_*_context` call before the gate; `db/session.py:58-65` initialises empty context; `worker.py:126-135` logs `tenant worker tick failed` and continues. `tests/test_af15_worker_context.py:8-11` admits DB behavior not claimed; `pyproject.toml:58` omits `worker.py` from coverage.
- *Why:* No reminders or tenant emails are ever sent. Confidence HIGH.
- *Remediation:* establish validated worker context per tenant before gate; DB-backed integration test; add worker service.

**BE-002 — HIGH | SECURITY | Email**
- *Evidence:* `tasks/email.py:40-41` `get_email_sender()` unconditionally returns `FileEmailSender`; `:20-31` writes full `message.as_string()` to `var/dev_mail/*.eml`; `services/notifications.py:643-658` decrypts body then sends; `:680` redacts DB row only after send; token kinds at `:34-38,229-236`. Repository already contains `backend/var/dev_mail/*.eml` files.
- *Why / security:* Reset/verification tokens are persisted in cleartext on disk and no real email is delivered in any environment. Confidence HIGH.
- *Remediation:* environment-driven provider; refuse production startup with file sink; never persist decrypted bodies.

**DB-001 / TN-04 / DB-012 / TN-03 — HIGH | SECURITY | enable_rls.sql**
- *Evidence (verified by direct grep):* `backend/scripts/enable_rls.sql:197-200` `CREATE POLICY users_select_all ON users … USING (true);`; `:243-246` `CREATE POLICY idempotency_all ON idempotency_keys … USING (true);`; `:12-27` broad DML/EXECUTE grants; `:29-30` comment claims FORCE RLS but `:31-56` use plain `ENABLE ROW LEVEL SECURITY`. Authoritative migrations use `users_read_self` (`ec102d445fbc:467-472`) and `idempotency_scope` (`:540-557`); no migration enables FORCE RLS.
- *Why / security:* Applying the documented script adds permissive policies (PostgreSQL ORs them), exposing all users including password hashes and all cached idempotency responses containing patient names.
- *Expected:* migration at head `b5c100000001` is the only authority. Confidence HIGH (code), conditional on script use.
- *Remediation:* delete/replace the script with a pointer to `alembic upgrade head`; parameterize RLS tests over both artifacts.

**DB-013 — HIGH | DATABASE | model drift**
- *Evidence:* `a39c3680c0c7_initial_schema.py:740-751` defines `appointments_no_double_booking` GiST `EXCLUDE`; `app/models/appointment.py:32-62` declares no `ExclusionConstraint`; grep found the constraint only in the migration. `booking.py:510-518` handles `23P01`.
- *Why:* `env.py` autogenerate uses `Base.metadata`; a generated revision could drop the constraint, silently removing double-booking protection. Confidence HIGH (drift), consequence POTENTIAL.
- *Remediation:* declare the constraint in the model or exclude it explicitly from autogenerate; add regression assertion.

**BIL-005 — HIGH | ARCHITECTURE | Billing status**
- *Evidence:* `enums.py:99-114` statuses only `{succeeded, partially_refunded, refunded}` / `{completed}`; no gateway SDK/webhook/reconciliation code anywhere under `backend/app`; `models/billing.py:115` `reference` is free text; `f0a7c3b91e4c:198-202` marks notification delivery simulated.
- *Why:* "Card" payments are manual bookkeeping with no external proof. Confidence HIGH.
- *Remediation:* integrate a PSP with pending/authorized/captured/failed states, signed webhooks and reconciliation.

**QA-001 — HIGH | TESTING | DB coupling**
- *Evidence:* `conftest.py:25-32` hardcodes `127.0.0.1:55432/clinicflow_rls*`; `:60-87` validates every URL at import; `:283-307` session-scoped `autouse=True` fixture drops/recreates DB and migrates; `Test-NetConnection 127.0.0.1:55432` = False; `docker info` fails (daemon down).
- *Why:* All 661 tests would error before test bodies in this environment. Confidence HIGH.
- *Remediation:* make DB fixture opt-in/marked; skip integration tests cleanly when DB absent.

**QA-002 — HIGH | TESTING | Silent skips**
- *Evidence:* `test_request_context.py:53-56` (21 tests, `RLS_ENABLED`), `test_rls_enforcement.py:24-27` (14, `RLS_ENABLED`), `test_rls_corrections.py:18-21` (14, `TEST_ENV`); CI sets only `DATABASE_URL`, `SECRET_KEY`, `ENVIRONMENT` (`ci.yml:80-85`); documented runs report "49 skipped".
- *Why:* Entire RLS/context layer contributes zero effective coverage; skips are exit-0. Confidence HIGH.
- *Remediation:* set flags in harness; fail CI on skipped mandatory tests.

**QA-003 — HIGH | TESTING | Invalid fixture**
- *Evidence:* `test_rls_enforcement.py:40-45,67-72,86-91,105-110,130-135,162-167` use `next(... for c in owner["clinics"] if c["clinic_slug"] == "lakeside")`; owner fixture is `owner@sunrise.demo` (`conftest.py:508-509`); `conftest.py:451-457` documents `db_lakeside_owner` precisely because `db_owner` resolves Sunrise only; guard `if not lakeside_id: pytest.skip` is unreachable because `StopIteration` fires first.
- *Why:* Enabling the skipped suite exposes failing tests. Confidence HIGH.
- *Remediation:* use Lakeside owner fixtures or Sunrise-only negative cases.

**QA-004 — HIGH | TESTING | Cookie isolation**
- *Evidence:* `conftest.py:494-504`: comment claims a "dedicated client" avoids cookie sharing, but `:503` is `payload["client"] = client` — the same object. Multiple logins per client in `test_public_booking_workflow.py:81,110,123` and `test_a21b_platform_admin_security.py:28-53`.
- *Why:* Later logins overwrite `cf_ctx`; negative tenant assertions may pass for the wrong reason or be order-dependent. Confidence MEDIUM-HIGH.
- *Remediation:* fresh `TestClient(app)` per identity.

**QA-005 — HIGH | TESTING | Vacuous rate-limit tests**
- *Evidence:* `test_rate_limit.py:13-30` hits `/health` (exempt) and asserts only `any(r.status_code == 200)`; `:31-43` conditional header assertion; `:57-67` only checks both users get 200; real middleware registered only in production (`main.py:61-63`); behavioural test uses a synthetic sub-app (`test_rate_limit_middleware.py:16-56`).
- *Why:* Production rate limiting is effectively untested. Confidence HIGH.
- *Remediation:* test real app with production-like settings; assert 429, `Retry-After`, headers, per-client separation.

**QA-008 / QA-009 — HIGH | CI**
- *Evidence:* `ci.yml:45-51` runs `ruff check .` and `ruff format --check .`; read-only execution produced **226 errors** (reproduced independently) and 82 files needing reformat (whole-tree check additionally panicked). `ci.yml:64-69` runs `alembic upgrade head` with only `DATABASE_URL`, while migrations require `DATABASE_PLATFORM_PASSWORD` (`d3a7f1c9b205:281-294`), `DATABASE_AUTH_PASSWORD` (`e4b7c1d9a206:58,289`), `DATABASE_AUTH_WORKER_PASSWORD` (`f0a7c3b91e49:67,323`), `DATABASE_PUBLIC_PASSWORD` (`a1c0d1000001:43-46`).
- *Why:* CI is red before tests. Confidence HIGH.

**QA-013 — HIGH | VCS**
- *Evidence:* `git status --porcelain`: 62 modified + 107 untracked; `git log -1` = `6bb269f…` dated 2026-11-04; all newer security migrations and tests untracked.
- *Why:* CI on `main` tests a different, older codebase; green CI would not validate shipped code. Confidence HIGH.

**INFRA-001…006 — HIGH | INFRASTRUCTURE**
- *Evidence:* `backend/Dockerfile:1` root base, no `USER`/`HEALTHCHECK`; `:9` install before `:11` `COPY . .`; `:15` startup migrations. No `.dockerignore`; `backend/.env` and 117 MB `.venv` exist. `docker-compose.yml:5-7,21-25` dev credentials, `SECRET_KEY: change-me` equivalent, `ENVIRONMENT: development`, `COOKIE_SECURE: "false"`, DB published `5433`; no worker service. Required migration secrets absent from Compose and `.env.example`. `setup.sh:1` corrupted shebang and `:69-73` unclosed substitution confirmed by read-only `bash -n` (line 73 syntax error); `:115-120` unconditional `DROP DATABASE`.
- *Impact:* Secret exposure into images, startup races, no delivery worker, failed fresh deployment, unsafe local setup. Confidence HIGH.

**DOC-001 / DOC-002 — HIGH | DOCUMENTATION**
- *Evidence:* `README.md:9` "SQLite for local development" vs PostgreSQL; `:23,184,233` "10/10 passing"/"100% coverage" vs 661 tests and no threshold; `:205` "Multi-stage Docker builds" vs single-stage Dockerfile; `:262` "ready for production deployment" vs the project's own readiness audit verdict. `docs/roadmap/CLINICFLOW_STATUS.md:6` "Last updated 2026-10-30"; `:20` head `d2e4f7a1b903` vs actual `b5c100000001`.
- *Impact:* Onboarding and release decisions based on false claims. Confidence HIGH.

### 26.3 Compact register — MEDIUM, LOW and INFORMATIONAL findings

Each entry: observation → impact → expected vs actual → verification → confidence → remediation. All are static unless stated.

- **FE-02 (MEDIUM, SECURITY, ClinicBooking):** `api.ts:4` hardcodes `/api/v1`; `ClinicBooking.tsx:243-253` types result as full `Appointment`; v2 PII-safe confirmation exists (`api/v2/public.py:21-35`). → over-exposure in public client. Expected v2. HIGH confidence. Use versioned base and `PublicBookingConfirmation`.
- **FE-06 (MEDIUM, ACCESSIBILITY):** `ui/index.tsx:288-297` `<label className="label">` without `htmlFor`; consumers pass bare inputs. → screen readers cannot associate labels; label click does not focus. Expected `useId()` + `htmlFor`/`aria-describedby`. HIGH.
- **FE-07 (MEDIUM, ACCESSIBILITY):** `ui/index.tsx:132-163` Escape + body overflow only; `Drawer` `:181-229` no dialog role. → focus escapes overlay; `aria-modal` overstates. Expected focus trap + restoration. HIGH.
- **FE-08 (MEDIUM, ACCESSIBILITY):** `AppLayout.tsx:87-92` off-canvas nav translated but not `inert`/`aria-hidden`. → hidden links in tab order. Expected inert below `lg`. HIGH.
- **FE-10 (MEDIUM, FRONTEND):** `Patients.tsx:193-199` add validates; `:433` edit button calls `mutate()` directly; fields `:441-466` unbounded. → corrupt PHI. Expected shared zod schema. HIGH.
- **FE-11 (MEDIUM, FRONTEND):** `Availability.tsx:86-94,35-38` no 5–480 check; backend `scheduling.py:94-96` only `gt=0`. → implausible ETA/noisy notifications. HIGH.
- **FE-12 (MEDIUM, POTENTIAL):** `Availability.tsx:121-127,156-166` no min/cross-field checks; browser-zone `toISOString()` vs clinic zone. → inverted/past/off-by-hours state. MEDIUM confidence.
- **FE-13 (MEDIUM, FRONTEND):** `Settings.tsx:814-824,843-848,889-894` no `end > start`; default date from UTC. → zero/negative windows. HIGH.
- **FE-14 (MEDIUM, FRONTEND):** `Settings.tsx:455,422-437,462-476` `type="button"` outside `<form>`, no value checks. → bad services created. HIGH.
- **FE-15 (MEDIUM, FRONTEND):** `Settings.tsx:591-597` validates password/specialty only; `clinic.py:137-144` requires name ≥2. → server 422; static staff credentials. HIGH.
- **FE-16 (MEDIUM, FRONTEND):** `ClinicBooking.tsx:190,558`, `Appointments.tsx:447` unguarded `crypto.randomUUID()`; guarded pattern at `PaymentModal.tsx:40-44`; `useRef` arg evaluated each render. → blank page on plain HTTP. HIGH.
- **FE-17 (MEDIUM, FRONTEND):** `ClinicBooking.tsx:283-292,159-168` currency-based phone rule; backend min 6 chars. → valid patients blocked / invalid stored. HIGH.
- **FE-18 (MEDIUM, POTENTIAL):** `ClinicBooking.tsx:187-196,254-257,816` confirmation from `sessionStorage`, no server lookup, keyed only by slug. → cancelled booking still shown as confirmed; tamperable. HIGH.
- **FE-19 (MEDIUM, POTENTIAL):** `VerifyEmail.tsx:14-30` effect double-invoked by `StrictMode` (`main.tsx:27`); backend consumes token once. → false failure state. MEDIUM.
- **FE-20 (MEDIUM, SECURITY):** `ResetPassword.tsx:23-24`, `VerifyEmail.tsx:9-10`, `auth.py:144` token in `?token=`; no Referrer-Policy meta. → token leakage via history/referrer/logs. MEDIUM exploitability.
- **FE-21 (MEDIUM, SECURITY):** `Login.tsx:18-24,110-128` unconditional demo accounts incl. platform admin and `DemoPass123!`. → trivial privileged login if seeded. HIGH code confidence.
- **FE-22 (MEDIUM, SECURITY):** `vite.config.ts:20-31` CSP commented out; `.env.example:9-16` flags unused; no `index.html` referrer meta. → no XSS defense-in-depth. HIGH repo; proxy NOT VERIFIED.
- **FE-23 (MEDIUM, ACCESSIBILITY):** `tailwind.config.js:12` `ink.400 #8494a9` ≈3.1:1 on white at 10–11px. → below WCAG AA. MEDIUM.
- **FE-26 (MEDIUM, FRONTEND):** `Dashboard.tsx:35-42` always `date_from=date_to=today`, no doctor filter; `:73-74,158` copy says "upcoming"/"your list". → missed visits, wrong workload. HIGH.
- **FE-31 (MEDIUM, UX):** `Billing.tsx:410` mutate without confirmation though modal says irreversible; no `Idempotency-Key` (`:375-380`). → accidental/double refund. HIGH confirmation, MEDIUM double-refund.
- **BE-003 (MEDIUM, SECURITY):** `rate_limit.py:96-117` attacker-controlled `X-API-Key` key; `:31-35` no eviction; `deps.py:297` sets `user_id` only in endpoint dependency (after middleware); constants `:245-249` unused. → bypass + memory growth. HIGH.
- **BE-004 (MEDIUM):** `a39c3680c0c7:740-750` excludes `source <> 'walk_in'`; `booking.py:725-745` no `bookable_slot`/23P01 handling. → overlapping walk-ins, possible 500. HIGH.
- **BE-005 (MEDIUM, POTENTIAL):** `patients.py:110-128` find-then-create; `models/catalog.py:27-39` no unique phone/email; counters generate distinct numbers. → duplicate patients. MEDIUM-HIGH.
- **BE-006 (MEDIUM):** `patients.py:27-37` validator called only by `public_bookings.py:23-26`; `catalog.py:444-521` and `booking.py:691-701` bypass it; `schemas/catalog.py:92-97` only length ≥6. → invalid contact data. HIGH.
- **BE-007 (MEDIUM):** `setup.sh:1` and `:69-73` broken; `:115-120` DROP DATABASE. → setup fails / data loss. HIGH.
- **BE-008 (MEDIUM):** `main.py:61-63` middleware only in production; `rate_limit.py:246-248` unused constants. → unlimited auth/bookings in dev-like deployments. HIGH.
- **BE-012 (MEDIUM):** Dockerfile root/no healthcheck/install order/startup migrations; Compose no worker/restart/limits. → privilege and race risk. HIGH.
- **DB-002 (MEDIUM, SECURITY):** `enable_rls.sql:24-27` broad DML + default privileges; `ec102d445fbc:93-106` EXECUTE on all functions. → privilege creep. HIGH.
- **DB-006 (MEDIUM):** `platform.py:23-26` model lacks `uq_notification_dedupe` from `f0a7c3b91e4c:135-141`; `env.py:34,50` `compare_type=True`. → autogenerate would drop dedupe index. HIGH.
- **DB-007 (MEDIUM):** `billing.py:40,76,102,140` financial tables `ondelete="CASCADE"` from clinics; no archive. → irreversible accounting loss. HIGH.
- **DB-008 (MEDIUM):** `scheduling.py:91-92` actor ids plain Uuid without FK. → orphan attribution. HIGH.
- **DB-009 (MEDIUM, POTENTIAL):** core tables use composite same-clinic FKs; `scheduling.py:37-45,70-78,117-127`, `catalog.py:123-131`, `platform.py:65-73` use independent FKs. → cross-clinic linkage by writer bug. MEDIUM.
- **DB-010 (MEDIUM, PERFORMANCE):** `billing.py:508-511,527` filters/orders `paid_at`; only `(clinic_id, created_at)` index (`models/billing.py:98`). → sequential scans. HIGH.
- **DB-012 (MEDIUM, SECURITY):** `enable_rls.sql:243-246` global idempotency policy vs `ec102d445fbc:540-557` scoped; cached responses include patient names. → cross-tenant PII. HIGH.
- **TN-02 (MEDIUM):** `b5c100000001:33-94` helpers unused; `a20000000001:228-250` replaces user ledger row with clinic row; `trusted_user_id()` requires kind='user' (`f0a7c3b91e46:252-267`); B5 test asserts NULL (`test_b5…:191`). → staff membership writes likely denied after context switch. HIGH (runtime impact NOT VERIFIED).
- **TN-03 (MEDIUM):** `f0a7c3b91e4c:55-66` `NO FORCE ROW LEVEL SECURITY`; no migration enables FORCE; script comment false. → owner-role bypass if connections drift. HIGH.
- **TN-04 (MEDIUM):** `enable_rls.sql` stale parallel model; see DB-001/012. HIGH.
- **TN-06 (MEDIUM):** see API-003. HIGH.
- **AZ-01 (MEDIUM):** `deps.py:261-268`, `session.py:604-635`, `config.py:65-70` — `database_public_url` declared but unused; `a1c0d1000001:20-22` and `test_a1_public_privileges.py:3-5` confirm public routes still on runtime credential. → larger blast radius. HIGH.
- **AZ-02 (MEDIUM, POTENTIAL):** `b4e7c2a91d38:91-108` patient membership INSERT branch constrains user/role/status but not clinic_id. → self-enrolment into arbitrary clinic at DB layer; no HTTP path found. MEDIUM.
- **AU-01 (MEDIUM):** `f0a7c3b91e47:141-142` inserts `is_verified=false`; `auth.py:238-257,539-542` checks only `is_active`; only other use is "already verified?" in resend. → verification bypass. HIGH.
- **AU-02 (MEDIUM, POTENTIAL):** `rate_limit.py:248` `AUTH_RATE_LIMIT` defined, unused; `auth.py:212-276` no lockout. → credential stuffing. HIGH absence.
- **AU-07 (MEDIUM, POTENTIAL):** `cli.py:376-390,923-940` seeds `platform@clinicflow.dev` and prints `demo_password` default `"DemoPass123!"` (`config.py:82`). → platform takeover if seeded in prod. HIGH code, deployment NOT VERIFIED.
- **BIL-003 (MEDIUM):** `services/idempotency.py:54-62` returns None when header absent. → duplicate payments. HIGH.
- **BIL-004 (MEDIUM, SECURITY):** `billing.py:93-99,132-139` scope `clinic:{id}`; cached response includes `patient_name` (`schemas/billing.py:20`). → cross-operator PII confusion. HIGH.
- **BIL-008 (MEDIUM):** `booking.py:560-564` voids invoice on cancellation; `billing.py:279-297` early-returns for void; `:107-110` blocks checkout. → paid-but-void invoices with no refund trail. HIGH.
- **QA-006 (MEDIUM):** ~31 test bodies assert only status codes (e.g. `test_rls_enforcement.py:55-63`, `test_public_booking_workflow.py:104-116`). → boundaries not proven at data level. HIGH.
- **QA-007 (MEDIUM):** `test_rls_corrections.py:27-40,91,102,120,128,145` read source text with CWD-relative paths. → brittle false signal. HIGH.
- **QA-010 (MEDIUM):** `test_rls_migration.py:613-634` strict xfail for unimplemented platform policy. → known gap encoded. HIGH.
- **QA-011 (MEDIUM, POTENTIAL):** `test_af14_outbox_encryption.py:159-181,247-355`, `test_a21c_auth_bootstrap.py:30-78`, `test_f25_registration_http.py:236-259` patch sender/commit/auth functions. → integration boundaries unproven. MEDIUM.
- **INFRA-007 (MEDIUM):** `pyproject.toml:6-27` ranges, no lock; `ci.yml:135` `trivy-action@master`; no `permissions:` block. → non-reproducible builds. HIGH.
- **INFRA-009 (MEDIUM):** `README.md:224-228`, `.env.example:15-16` document CSP flags; `vite.config.ts:20-31` comments only. → operators get no CSP. HIGH.
- **INFRA-010 (MEDIUM, NOT VERIFIED):** `docker-compose.yml:10-11` only DB volume; no backup/restore/log retention. → G6 cannot be evidenced. HIGH absence.
- **DOC-003 (MEDIUM):** readiness audit `:8` head `d2e4f7a1b903`; `:456,468,472` say Phase 1 no tests / N7 unclosed; current tree has N7/A22/AF14 tests. → stale inventory (cautious verdict still valid). HIGH.
- **DOC-004 (MEDIUM):** `docs/audit/REPO_INVENTORY.md:4-5` says no `.git`; actual `.git` with 3 commits; `TEST_BASELINE.md:15-16` 50 ruff errors vs 226. HIGH.
- **DOC-005 (MEDIUM):** `docs/testing/CLINICFLOW_MANUAL_TESTING_HANDBOOK.md:287,289-298` 26 tables/30 policies and head `b1d4f6a90c72`. HIGH.
- **DOC-007 (MEDIUM):** `SR02_TRUSTED_IDENTITY_ARCHITECTURE.md:465-468` claims forged GUCs ineffective; `TENANT_CONTEXT_FLOW.md:5-10` describes removed two-session flow; `b5c100000001:7-16` promotes unused helpers; `test_ir12_n7_account_takeover.py:13-17` is source-only. HIGH.

**LOW / INFORMATIONAL register**

- **FE-24** `PublicLayout.tsx:130` "No clinical records are stored" contradicts persisted patients/appointments/invoices → consent risk. Expected accurate retention copy. HIGH.
- **FE-25** `ClinicDirectory.tsx:61,69-73,170-174`, `Dashboard.tsx:377-379` hardcoded names, fake queue, "from 0" prices → misleading. HIGH.
- **FE-27** `Notifications.tsx:90-111` ignores `item.link`; backend targets `/app/appointments/:id` which has no route → dead feature. HIGH.
- **FE-28** `Availability.tsx:196-207,238-248` no `isPending` guard → duplicate coordination POSTs. MEDIUM.
- **FE-29** `ForgotPassword.tsx:44-48` shows `backend/var/dev_mail` path in production → confusing/internal disclosure. HIGH.
- **FE-30** `Patients.tsx:351-360,380-390` empty `tel:`/`mailto:` and focusable fake-disabled anchor → dead interactions. HIGH.
- **FE-32** `PlatformConsole.tsx:93-98` formats `collections_30d_minor` as INR though `currency_note` exists → wrong interpretation. HIGH.
- **FE-33** `Reports.tsx:164,268-270` currency attached to counts/percentages → misread analytics. HIGH.
- **FE-34** `Appointments.tsx:737,778-782,882-886`, `Dashboard.tsx:381-382`, `SlotPicker.tsx:16,32` dead code/duplicate buttons → maintenance noise. HIGH.
- **FE-35** `ui/toast.tsx:20-25` timers not cleared → post-unmount setState warnings. LOW.
- **BE-009** `core/idempotency.py:29-42,107-124` async body treated as bytes + broad exception as duplicate; `core/rls_middleware.py:39-52` path-derived clinic id; `session.py:663-688` unused helper; unused imports in `reports.py:9`, `billing.py:1,5,12` → latent risk. HIGH.
- **BE-010** `deps.py:342-346` Origin checked only if present; applied only at `auth.py:95,114`; cookie paths `/api/v1` vs `/api/v1/auth` → weak CSRF defense-in-depth. MEDIUM.
- **BE-011** `deps.py:138-145,224-231` `except Exception` → 401 masking DB/config errors. HIGH.
- **BE-013** `schemas/catalog.py:23,56,90,106`, `clinic.py:98-100,121,145`, `scheduling.py:82` unbounded strings; `brand_color` only max_length 16 → potential stored-CSS injection. HIGH (presence), POTENTIAL impact.
- **BE-014** `availability_ops.py:290-340` savepoints used; `:612-634` restore notifications unguarded → state rollback. HIGH.
- **BE-015** `config.py:82` demo password default; `cli.py:939-940` prints it → takeover if seeded. HIGH.
- **BE-016** `tasks/email.py:9-11` abstract `send` raising `NotImplementedError` → no provider. HIGH.
- **BE-017** `rate_limit.py:222-233` raw `{"detail"}` 429; middleware outside correlation → no correlation ID. HIGH.
- **BE-018** `health.py:58-120` exposes environment, pooling mode, backend PIDs unauthenticated → minor recon. HIGH.
- **DB-003** `alembic.ini:5` hardcoded `clinicflow:clinicflow@localhost:5433` → known default credential. HIGH.
- **DB-004** `docs/audit/DB_MIGRATIONS_AUDIT.md:4-9` lists 3 migrations; `docs/billing/PAYMENTS_REFUNDS_ANALYTICS_REVIEW.md:9-10,25` claims no payment idempotency → stale. HIGH.
- **DB-005 / TN-07** orphan `__pycache__/ir01_f9_v2_upgrade.cpython-313.pyc` with no source → possible revision resolution failure. MEDIUM.
- **DB-011** `ec102d445fbc:560-659` destructive downgrade disables RLS and drops role; non-idempotent CREATE POLICY → rollback risk. HIGH.
- **DB-014** `booking.py:602-620`, `queue.py:23-28` status transitions app-only → illegal states via direct SQL. HIGH.
- **DB-015** `billing.py:44,79-82` no total=Σitems constraint → future inconsistency. HIGH.
- **DB-016** `clinic.py:28`, `billing.py:45,106`, `appointment.py:87` currency String(3) unchecked → mismatch risk. HIGH.
- **DB-017** `InvoiceItem`, notifications, outbox, audit, idempotency, sessions/tokens, counters, doctor_services, history lack full timestamps → auditability gaps. HIGH.
- **DB-018** `test_rls_corrections.py:234-249,273-286` checks only migration file → DB-001/012 pass CI. HIGH.
- **DB-019** `a39c3680c0c7:749` excludes walk-ins/terminal statuses → documented design gap. HIGH.
- **BIL-006** `schemas/billing.py:54-57`, `billing.py:324-343` no max/currency check → typo amounts. HIGH.
- **BIL-007** `billing.py:470` commit inside service vs router-level commit for payments → early durability. HIGH.
- **BIL-009** `billing.py:543-551` refund aggregate uses `paid_at` conditions, not `refunded_at` → wrong period reporting. HIGH.
- **BIL-010** `billing.py:128-135` `paid_at` ties non-deterministic → unstable receipt history. HIGH.
- **BIL-011** `billing.py:512-520` leading-wildcard `ilike` → scans. HIGH.
- **BIL-012** `models/billing.py:115`, `schemas/billing.py:14,57` free-text reference echoed → sensitive-data pasting risk. MEDIUM.
- **BIL-013** `models/billing.py:128-157`, `enums.py:112-114` no gateway id/failure states → no reconciliation. HIGH.
- **TN-05** `rls_middleware.py:1-54`, `main.py:41-64` dead middleware with false SET LOCAL docstring; if enabled would trust path clinic id → future misconfiguration. HIGH.
- **AZ-03** `d9c2e4b17f60:548-562` F15 audit actor from raw GUC → mis-attribution under elevated SQL caller. MEDIUM.
- **AU-03** `deps.py:342-346,349-370`, `config.py:80-81` Origin optional; `cookie_secure` default False unvalidated → interception risk. MEDIUM.
- **AU-04** `auth.py:314-315` `EMAIL_TAKEN` → account enumeration. HIGH.
- **AU-05** `auth.py:114-121`, `auth.py:414-433`, F18 unused → no revoke-all. HIGH.
- **AU-06** `schemas/auth.py:17,63`, `security.py:12` min 8 only; Argon2 params from library defaults → weak passwords/unpinned cost. HIGH policy, MEDIUM params.
- **QA-012** `test_req10_multiclinic_isolation.py:43-47` dead closed-client helper; `test_booking_idempotency.py:181` F811 re-import; several `TestClient(app)` without context manager → lint/lifespan gaps. HIGH.
- **INFRA-008** committed `tsbuildinfo`/timestamped Vite config; untracked probes and `var/dev_mail` → noise/diagnostics leakage. HIGH.
- **DOC-006** `docs/qa/15_DEFECT_INVESTIGATION_PHASE_1.md:35-38` 126→127 dirty entries vs 169 → traceability drift. HIGH.

### 26.4 Required attributes not separately restated

For every finding above: **steps to reproduce** are either the code-derived repro in §26.2 or the cited call path in §26.3 and were **not executed**; **evidence collected** is the cited `file:line` source text; **verification method** is static source/config inspection except ENV-001 (filesystem), QA-008/BE-007/INFRA-006 (read-only analyzer execution) and QA-013 (read-only Git); **confidence level** is stated in each entry; **dependencies/prerequisites for fixing** are noted where material (TN-01 requires an owner decision on role-aware predicates and a disposable DB; BIL-001/002 require a concurrency test harness; QA-002/003 require the disposable cluster and env flags; INFRA-002 requires a secret-injection mechanism). No finding is presented as a runtime-confirmed defect.

---

## 27. Potential Issues and Unverified Risks

1. **Cross-tenant HTTP exploitation** — NOT VERIFIED. No running app, no created tenants/users, no authorized test DB; code-level membership checks exist, but the RLS test layer that would prove isolation is skipped (QA-002).
2. **Actual RLS catalog state** — NOT VERIFIED. No database connection; policy count/relforcerowsecurity/grants/role memberships as deployed are unknown. Static migrations say 26 tables, no FORCE RLS; docs disagree on 29 vs 30 policies.
3. **Doctor dashboard data leakage** — NOT VERIFIED. FE-26 shows no doctor filter in the SPA; backend scoping is present in source but not runtime-observed.
4. **Concurrent double booking / double refund** — NOT VERIFIED. Derivable from code; no concurrency test run.
5. **Browser rendering at target viewports, keyboard/screen-reader behavior, color contrast as composited** — NOT VERIFIED. No browser session.
6. **Rate-limit effectiveness under load / multiple workers** — NOT VERIFIED. No load test; static bypass confirmed.
7. **Production reverse-proxy headers (CSP, HSTS, Referrer-Policy), HTTPS termination, request-size limits** — NOT VERIFIED.
8. **Presence of demo accounts in any deployed environment and actual `.env` secret values** — NOT VERIFIED. Values intentionally not read.
9. **Whether the orphan `ir01_f9_v2_upgrade` revision was ever applied to a deployed DB** — NOT VERIFIED.
10. **Backup/restore drills, log retention, incident procedures** — NOT VERIFIED (absent from repository configuration).
11. **Historical test results (213 passed / 3 failed / 49 skipped / 1 xfailed)** — NOT VERIFIED; documented claims only, last recorded 2026-10-30, and contradicted by current CI lint state.
12. **Worker/auth-outbox end-to-end delivery** — NOT VERIFIED; statically non-functional for tenant ticks (BE-001).

---

## 28. Missing Features and Incomplete Implementations

| Feature | Status | Evidence |
|---|---|---|
| Trusted-ledger RLS cutover for tenant tables | Partial (4 auth policies only) | `a22g10000001:7-18`; TN-01 |
| Public credential cutover (A1.2) | Not implemented | `a1c0d1000001:20-22`; AZ-01 |
| FORCE ROW LEVEL SECURITY | Deferred / not implemented | no migration enables it; TN-03 |
| Real email provider | Not implemented (`FileEmailSender` only) | `tasks/email.py:40-41`; BE-002/016 |
| Worker execution in Compose | Not implemented | `docker-compose.yml` has db+api only; INFRA-004 |
| Real payment gateway, webhooks, pending/failed states, refunds-to-source | Not implemented | `enums.py:99-114`; BIL-005 |
| Email verification enforcement | Not implemented | AU-01 |
| Patient-facing cancel/reschedule UI | Not implemented in SPA | FE-18, §11 |
| Notification deep links | Not implemented | FE-27 |
| `/app/appointments/:id` route | Not implemented | FE-05 |
| Frontend test framework | Not implemented | `frontend/package.json:6-10`; QA |
| Backup/restore job | Not implemented in repository | INFRA-010 |
| Clinical notes (Phase 08) | HELD by project | `docs/clinical/PHASE08_HOLD.md` |
| Platform onboarding/subscriptions | Design only | `docs/platform/SAAS_ONBOARDING_SUBSCRIPTIONS_PLATFORM_REVIEW.md` |
| SMS/WhatsApp delivery | Explicitly simulated | `f0a7c3b91e4c:198-202` |
| CSP implementation | Documented only | FE-22, INFRA-009 |
| Authentication-specific rate limiting | Defined but unbound | `rate_limit.py:248`, AU-02 |

---

## 29. Production Readiness Blockers

Ordered by gating effect:

1. **TN-01** — tenant RLS not backed by the trusted ledger (tenant-isolation readiness FAILED).
2. **DB-001 / TN-04 / DB-012 / DB-018** — stale production SQL script would grant global reads; tests do not check it.
3. **QA-002 / QA-003 / QA-001** — no executed evidence for RLS, tenant isolation, context replay or pool-leak controls; test harness unrunnable here.
4. **API-001 / FE-02** — unauthenticated PII disclosure.
5. **API-003 / TN-06 / BE-001 / INFRA-004** — readiness always 503; no email/reminder delivery.
6. **BIL-001 / BIL-002 / API-002 / BIL-005** — refund races and no gateway.
7. **BE-002 / BE-015 / AU-07 / FE-21** — cleartext token persistence and known privileged credentials.
8. **BE-003 / BE-008 / AU-02** — ineffective rate limiting.
9. **QA-008 / QA-009 / QA-013 / INFRA-005** — CI cannot validate the shipped tree; missing secret contract.
10. **INFRA-001…003 / INFRA-006** — container and Compose posture.
11. **DOC-001 / DOC-002 / DOC-007** — status/documentation cannot be trusted for a go/no-go decision.
12. **FE-01 / FE-03 / FE-04 / FE-05 / FE-09** — user-visible correctness and cross-user data exposure issues.

---

## 30. Recommended Remediation Roadmap

**Phase 0 — evidence and traceability (before any code change):** commit or explicitly promote the 169 dirty entries; pin CI to that SHA; stand up the role-separated disposable cluster on 55432 with all `*_PASSWORD` env vars; set `RLS_ENABLED=true`/`TEST_ENV=true`; make skips fatal; fix lint/format; repair `test_rls_enforcement.py` fixtures; replace vacuous rate-limit tests.

**Phase 1 — tenant authority (security-critical):** migrate all tenant RLS policies to trusted getters (TN-01); reconcile B5 ledger-kind helpers (TN-02); retire `enable_rls.sql` (DB-001/TN-04); decide and document FORCE RLS (TN-03); wire the public credential (AZ-01); re-run the full negative cross-tenant suite against a live disposable catalog.

**Phase 2 — data exposure and money:** replace v1 public booking response with `PublicBookingConfirmation` (API-001/FE-02); lock payment rows and require idempotency for refunds (BIL-001/002/003); scope idempotency by user (BIL-004); resolve cancellation/void-with-payment (BIL-008); declare the exclusion constraint and dedupe index in models (DB-013/006); add paid-at index (DB-010).

**Phase 3 — delivery and readiness:** implement real public/ledger readiness probes (API-003); establish worker context and add Compose worker service (BE-001/INFRA-004); replace `FileEmailSender` with an environment-aware provider and stop persisting decrypted tokens (BE-002); move reset tokens out of URLs (FE-20); enforce email verification (AU-01).

**Phase 4 — abuse and deployment:** fix rate-limit keying/eviction and wire auth/payment/appointment limits with shared state (BE-003/008, AU-02); non-root multi-stage image with `.dockerignore`, healthcheck and separate migration job (INFRA-001/002, BE-012); remove dev credentials/placeholder key from Compose and refuse seed in production (INFRA-003, AU-07, BE-015); implement CSP/Referrer-Policy (FE-22, INFRA-009).

**Phase 5 — frontend quality:** clear cache on logout (FE-01); correct queue toasts, affected list and deep links (FE-03/04/05); unify form validation and refund state (FE-09…FE-15); accessibility pass (FE-06/07/08/23/30); correct UX copy and hardcoded content (FE-24/25/26/29/32/33); add frontend tests.

**Phase 6 — operational:** backup/restore drill, log retention, dependency lockfiles, pinned CI actions, regenerate all status docs from a single automated source (INFRA-007/010, DOC-001…007).

---

## 31. Positive Findings and Verified Security Controls

All are **static source verifications**, not runtime tests.

1. **Strict v2 JWTs** — HS256, token type, canonical UUID `sub`/`sid`, SHA-256-hex `ctx`, `ver == 2`, `iat`/`exp` ordering (`security.py:78-119`); legacy/proof-less tokens rejected (`deps.py:62-79`).
2. **Proof-bound context** — `begin_request_context` validates session + proof before any tenant query (`deps.py:121-145`); per-backend, nonce-bound, PID-bound, TTL-bounded ledger (`db/session.py:86-247`; `f0a7c3b91e46`).
3. **Password security** — Argon2 via `PasswordHash.recommended()`; constant-time dummy verification for unknown users (`security.py:14-16`; `auth.py:250-254`).
4. **Refresh rotation with reuse detection** revoking session families; refresh tokens hashed at rest (`auth.py:340-411`; `f0a7c3b91e45:184-314`).
5. **Session creation bound to verified password hash** (`f0a7c3b91e45:132-144`).
6. **Restricted runtime role** `NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS` (`b1d4f6a90c72:74-89`).
7. **Definer role hardening** — `NOLOGIN NOINHERIT BYPASSRLS`, zero members, no table ownership, pinned `search_path`, `PUBLIC` revoked, catalog self-assertions (`d9c2e4b17f60:597-613,777-862`; `f0a7c3b91e4b:89-140`).
8. **Dedicated credentials** for auth/platform/auth-worker/public with no fallback to runtime DSN (`config.py:54-58`; `session.py:408-556`).
9. **Guard trigger principal gate** requires `session_user = 'clinicflow_auth'` (`f7a1c9d2e480:106-148`).
10. **Same-clinic composite FKs** on all core financial and appointment tables (`appointment.py:35-54`; `billing.py:31-35,65-69,92-96,131-135`).
11. **GiST exclusion constraint** preventing normal double bookings (`a39c3680c0c7:740-751`).
12. **Atomic counters** via `INSERT … ON CONFLICT DO UPDATE … RETURNING` (`counters.py:16-28`).
13. **Transaction-scoped idempotency** with reservation, business write, audit and cached response committing atomically (`services/idempotency.py:125-202`); booking advisory lock and 23P01 handling (`booking.py:180-301,327-436`).
14. **`FOR UPDATE` invoice locking** before settlement (`billing.py:43-51,330-331`).
15. **Log redaction** — recursive secret/token/DSN/email/traceback filter in all environments (`redaction.py:27-232`; `logging.py:53`); `hide_parameters=True` on every engine (`session.py:20-22,355,432,517`); sanitized 500 handler (`main.py:146-178`).
16. **CORS allowlist**, security headers, HSTS in production, docs disabled in production (`main.py:29-39,41-55,82-92`).
17. **Startup fail-closed** secret (missing/placeholder/<32 chars) and pooling validation (`config.py:89-148`; `main.py:26-27`).
18. **Generic tenant-resolution errors** — identical 404 for nonexistent/unauthorized/suspended clinics (`tenancy.py:135-144`).
19. **Frontend token hygiene** — access token in module memory, refresh cookie HttpOnly, single-flight refresh, guarded open-redirect allowlist, no XSS sinks (`api.ts:6-7`; `deps.py:349-357`; `standalone.ts:26-46`).
20. **Responsive tables, loading/empty/error states, focus-visible styling, print CSS, confirmation dialogs on key destructive actions** (`index.css`, `ui/index.tsx`).
21. **Project's own candid risk register** documents open N7, FORCE RLS deferral, worker/outbox blockers and G2 `PARTIAL` (`CLINICFLOW_STATUS.md`, `CLINICFLOW_OVERALL_PROJECT_STATUS_AND_READINESS_AUDIT.md`).

---

## 32. Testing Commands and Actual Results

### 32.1 Executed in this audit (all read-only)

| Command / action | Actual result |
|---|---|
| `Get-ChildItem -Force` / `cmd /c dir /a` on designated workspace | Only `.pytest_cache`; **0 files** |
| Filesystem search for `clinicflow`/`clinic`/`appointment` names | Located real repo at the `…\Documents\Project\New folder\New folder\Projects\on git\...` path |
| `git status --porcelain`, `git branch --show-current`, `git log -1` | `main`; HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d` (2026-11-04); 62 modified + 107 untracked |
| `python --version`, `py --version` | Python 3.13.6 |
| `docker --version` | Docker CLI 29.8.0 |
| `docker info` (via subagent) | Failed — daemon not available (`npipe:////./pipe/dockerDesktopLinuxEngine`) |
| `Test-NetConnection 127.0.0.1 -Port 5432` | True (a host-local PostgreSQL process, PID 6348); **not connected to** |
| `Test-NetConnection 127.0.0.1 -Port 55432` | False (test cluster required by suite) |
| Env var name enumeration | No `DATABASE_URL`/`SECRET_KEY`/`RLS_ENABLED`/`TEST_ENV` set in process environment |
| `backend/.env` key enumeration (values redacted) | Keys: `ENVIRONMENT`, `DATABASE_URL`, `DATABASE_AUTH_URL`, `DATABASE_PLATFORM_URL`, `SECRET_KEY`, `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS`, `FRONTEND_ORIGINS`, `COOKIE_SECURE`, `COOKIE_SAMESITE`, `DEMO_PASSWORD`, `SENTRY_DSN` |
| `python -m ruff check --no-cache <backend>` | **226 errors** (independently reproduced) |
| `ruff format --check --no-cache` | 82 files would be reformatted; whole-tree invocation panicked (read-only subagent run) |
| `bash -n setup.sh` (subagent) | Syntax error at line 73; exit 2. Corrupted shebang independently verified at line 1 |
| SHA-256 baseline of 416 source/config/doc files | Captured to a temp file outside the repository for final verification |
| Targeted `Select-String` verification of specialist evidence | Confirmed API-001 response model, API-003 hard-coded probes, BE-001 worker gate, BE-003 rate-limit key, TN-01 GUC policies, `enable_rls.sql` `USING (true)` policies, FE-01/03/04 code lines, corrupted shebang |

### 32.2 Not executed (with reason)

| Not executed | Reason |
|---|---|
| `pytest` (any subset, including `--collect-only`) | Autouse fixture drops/recreates a DB at 127.0.0.1:55432 and runs migrations; port closed, Docker daemon down, no explicitly designated test environment; would write `.pytest_cache`/`__pycache__` |
| Alembic commands / DB connection / catalog query | No authorized test DB designated; rules prohibit production contact and schema/role changes |
| `npm ci`, `npm run build`, `npm run lint`, frontend tests | Audit-only; builds write generated files; no frontend test script exists |
| Docker build/compose up | Daemon unavailable; would create containers |
| Browser automation / HTTP requests against a running app | No running application was authorized or available; no browser workflow was commissioned as an executable target |
| `setup.sh`, seed CLI, worker, payment/refund API calls | Destructive or state-changing; explicitly prohibited |
| Load/performance testing | Would require a running authorized environment; no results claimed |
| Secret value inspection | Values redacted deliberately; not required for findings |

### 32.3 Historical results quoted (NOT this audit's results)

`docs/roadmap/CLINICFLOW_STATUS.md:92-94` claims (2026-10-30): full suite **213 passed, 49 skipped, 1 xfailed**; focused patient-idempotency 15 passed; readiness/rate-limit 5 passed; API/security regression 55 passed, 21 skipped; `ruff` clean. `docs/security/CLINICFLOW_OVERALL_PROJECT_STATUS_AND_READINESS_AUDIT.md:44` verdict: "not ready for Phase 1 implementation, not ready for G2 closure, and not production-ready." Both are **documented claims**, not reproduced here; the current tree's 226 lint errors contradict "ruff clean".

---

## 33. Audit Limitations

1. **No runtime verification of any kind** — no HTTP request, browser session, database connection, SQL statement, migration, test, build, container, worker or payment. Every finding is static or read-only-tool based.
2. **Target-path discrepancy** — the designated workspace was empty; the audited repository was discovered at a different path (ENV-001). Any environment-specific assumption about which tree is "the project" must be confirmed by the owner.
3. **No designated local test database** — a PostgreSQL process listens on 5432, but no environment was explicitly designated as a safe test target; it was not contacted.
4. **Dirty working tree** — findings describe the working tree, not a committed revision; CI on `main` would test different code (QA-013).
5. **Skip-gated security tests** — the control layer that would empirically prove tenant isolation has never executed in recorded runs (QA-002).
6. **Documentation volume and drift** — 140+ docs often contradict each other and the code; source was treated as authoritative and contradictions recorded rather than reconciled.
7. **Frontend visual/responsive/a11y** — computed contrast and DOM structure were inspected; actual rendering, keyboard navigation and screen-reader behavior were not.
8. **Secrets** — only key names were enumerated; values were neither read nor reproduced.
9. **Deployment/proxy** — no production configuration, ingress, secret store or operational process was available.
10. **Historical artifacts** — probe scripts and dev-mail files were observed but not executed or used as evidence of runtime behavior.
11. **No guarantee of completeness at runtime** — static inspection cannot prove the absence of all defects; this report identifies what was found and what could not be checked.

---

## 34. Final Verdict

**NOT PRODUCTION READY.**

The decision rests on actual findings, not on an absence of evidence alone:

- **Tenant isolation readiness is FAILED** (TN-01): the trusted-ledger design is not authoritative for tenant tables; the system's strongest advertised control is only partially implemented.
- **A documented production SQL script would dismantle isolation** (DB-001, TN-04, DB-012) and the tests that should catch this inspect only the migration file (DB-018).
- **Security readiness is FAILED**: unauthenticated PII disclosure (API-001), cleartext persistence of account-takeover tokens (BE-002), bypassable rate limiting (BE-003), known privileged credentials (FE-21, AU-07, BE-015) and image secret-exposure mechanism (INFRA-002).
- **Reliability readiness is FAILED**: `/ready` can never pass (API-003), the worker never processes a tick (BE-001), and no email is delivered in any environment (BE-002).
- **Financial integrity is unproven**: refunds are race-prone and non-idempotent (BIL-001/002), and there is no payment gateway, verification or failure lifecycle (BIL-005).
- **Testing/CI readiness is FAILED**: 661 tests cannot run here, the entire 49-test RLS layer is silently skipped (QA-002), CI fails lint and migration steps (QA-008/009), and the working tree is not the committed tree (QA-013).
- **Infrastructure readiness is FAILED**: root container, no healthcheck/worker, dev credentials and placeholder key in Compose, missing secret contract, broken setup script (INFRA-001…006).

The system is **close to a coherent, well-designed platform** — the cryptographic, role-separation, idempotency and audit foundations are materially better than typical early-stage systems (§31) — but the gaps above are gating, not cosmetic. The project's own most recent readiness audit reaches the same verdict, and although newer uncommitted work has closed some historical issues (notably the auth-path N7 revocations), it has not closed the tenant-policy cutover, the operational blockers or the test-evidence gap.

**Recommended verdict review trigger:** re-audit after Phase 0–2 of §30 are complete and the full negative cross-tenant suite has actually executed against a disposable, role-separated database.

**No application source code, database, schema, configuration, dependency, container, CI setting or deployment was modified by this audit. No commit or deployment occurred. The only file created is this report.**

