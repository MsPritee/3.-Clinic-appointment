# Cross-Project Security Comparison — Chalk & Duster v5 → ClinicFlow

**Type:** Independent, read-only security comparison and recommendation exercise
**Date:** 2026-11-24
**Project A (reference):** Chalk & Duster v5 multi-tenant ERP
**Project B (target):** ClinicFlow `CA v1` multi-tenant clinic-management SaaS

> **Final rule observed:** this is analysis and reporting only. Discovering a critical vulnerability did not authorize a fix. No implementation, patch, migration, configuration change, test modification, service action or deployment was performed. Every recommendation below is a **proposal** requiring explicit owner approval before any work begins.

---

## 1. Executive Summary

### 1.1 Purpose and outcome

The Chalk & Duster v5 independent security audit (`docs/audits/MULTITENANT_SAAS_INDEPENDENT_SECURITY_AUDIT.md`, 757 lines) was reviewed in full and its important findings were independently re-checked against actual source. It was found **substantially accurate**: all four Critical findings and essentially all opened High findings were independently confirmed as static evidence. Nothing inspected contradicted a finding. Its own evidence standard — zero runtime, zero database verification — remains correct and is preserved in this comparison.

ClinicFlow was independently re-inspected at implementation level (migrations, dependencies, services, routers, tests, CI, frontend configuration) rather than relying on its architecture documents or its existing audit report. The comparison shows that **ClinicFlow is not a weaker system by virtue of using PostgreSQL RLS**; in several areas it has materially stronger primitives than Chalk & Duster. However, it reproduces several of the same *classes* of failure in different form:

| Shared failure class | Chalk & Duster manifestation | ClinicFlow manifestation |
|---|---|---|
| Trust boundary declared but not authoritative | Public Firestore rules; Admin SDK bypasses rules (`firestore.rules:99-143`, `config/firebase.js:69-71`) | Tenant RLS predicates still read caller-settable GUCs; trusted ledger authoritative for only 4 auth policies (`ec102d445fbc:330-343`, `a22g10000001:7-19`) |
| Tenant validation that does not check the object | `tenantValidation.js:16-118` compares two request-derived strings | Largely **covered** in services (`booking.py:60-99`, `billing.py:425`) but not at the DB layer for all paths |
| Secrets/auth artifacts exposed | Reset/verification links in API responses (`authController.js:1019-1025`), MFA secrets cleartext (`mfaService.js:70-77`) | Decrypted reset tokens written to `.eml` files (`tasks/email.py:20-31`), known demo platform-admin password (`config.py:82`), `.env` baked into image (`Dockerfile:11`) |
| Tests that do not exercise the control | Empty tenant tests (`multiTenant.test.js:31-34`), unconditional success (`test-tenant-isolation.js:145`) | 49 RLS/context tests skip-gated (`test_request_context.py:53-56` et al.), vacuous rate-limit assertions (`test_rate_limit.py:13-30`) |
| Middleware/control present but ineffective | Limiters mounted after routers (`server.js:339-376`) | Attacker-controlled rate-limit key (`rate_limit.py:96-117`), production-only wiring (`main.py:62-63`) |

### 1.2 Classification headline

- **ADOPT (4):** principles ClinicFlow should explicitly adopt because it does not adequately address them today.
- **ADAPT (8):** useful principles requiring ClinicFlow-specific implementation.
- **REJECT (5):** approaches unsuitable for ClinicFlow or weakening its architecture.
- **ALREADY COVERED (11):** implements controls with source evidence, subject to runtime/database re-verification.
- **UNVERIFIED (10):** evidence insufficient; independent verification missing.

### 1.3 Bottom line

The most valuable lesson from Chalk & Duster is **not** a Firestore rule or a specific middleware; it is the discipline of asking *"what is the authoritative source of truth for tenant identity, and is the control that claims to enforce it actually on the runtime path and actually tested?"* Applied to ClinicFlow, that question exposes one CRITICAL gap (tenant RLS authority, TN-01) and several HIGH gaps that are already recorded in `CLINICFLOW_COMPLETE_SYSTEM_HEALTH_AUDIT.md`. ClinicFlow's existing architecture is the right architecture to fix them; it must be completed and verified, not replaced.

---

## 2. Scope and Methodology

### 2.1 Repository roots and initial state (read-only)

| Item | Project A — Chalk & Duster v5 | Project B — ClinicFlow CA v1 |
|---|---|---|
| Root | `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\chalk and duster\final\chalk and duster_v5 multi-tenant ERP` | `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1` |
| Accessible | Yes | Yes |
| Git repository | **No** — `git -C <root>` returned `fatal: not a git repository`; no `.git` directory | Yes — branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d` (2026-11-04) |
| Initial working-tree state | N/A (no Git metadata); captured a 1,356-file path/size/timestamp inventory for change detection | 170 entries: 62 modified, 108 untracked (includes the previously created ClinicFlow audit report) |
| Destination state | Not applicable | `docs\audits\` existed; contained **one** file (`CLINICFLOW_COMPLETE_SYSTEM_HEALTH_AUDIT.md`); the comparison report did **not** exist |

The harness-designated workspace (`…\Documents\Projects\Samples\3. Clinic appointment\CA v1`) remains a stale, mostly empty copy; the real ClinicFlow repository is the path above and the path of the report supplied with this task. No cleaning, resetting, stashing or checkout was performed in either tree.

### 2.2 Evidence inspected

**Project A:** the full audit report (lines 1–757); `frontend/firestore.rules:66-191`, `frontend/firebase.json`, `backend/src/config/firebase.js`, `backend/src/middleware/verifyToken.js`, `tenantValidation.js`, `roleBased.js`, `backend/src/constants/roles.js`, `backend/src/services/authorizationService.js`, `customClaimsService.js`, `backend/src/controllers/authController.js`, `userProfileController.js`, `pdfController.js`, `auditController.js`, `profileQueueController.js`, `backend/src/routes/profile.js`, `quiz.js`, `emailAnalytics.js`, `pdf.js`, `backend/src/services/studentDataService.js`, `adminDataService.js`, `examV2Service.js`, `quizService.js`, `mfaService.js`, `sessionService.js`, `lockoutService.js`, `inviteTokenService.js`, `subscriptionService.js`, `recaptchaService.js`, `backend/server.js`, `backend/src/config/platformAdminFirebase.js`, `frontend/src/services/ai.ts`, `frontend/cloud-functions/index.js`, `frontend/src/components/landing/EnhancedCodeEditor.tsx`, `backend/__tests__/integration/multiTenant.test.js`, `backend/src/test-tenant-isolation.js`.

**Project B:** `backend/app/main.py`, `core/config.py`, `core/security.py`, `core/rate_limit.py`, `api/deps.py`, `api/v1/{auth,public,billing,health,notifications}.py`, `api/v2/public.py`, `db/session.py`, `services/{auth,tenancy,booking,billing,idempotency,notifications,public_bookings}.py`, `models/{billing,enums}.py`, `schemas/{appointment,catalog}.py`, `tasks/email.py`, `worker.py`, `tests/conftest.py` and named test modules, `.github/workflows/ci.yml`, `backend/Dockerfile`, `docker-compose.yml`, `alembic.ini`, frontend `api.ts` / `vite.config.ts` / `index.html`, and migrations: `a39c3680c0c7`, `a6fc060e752a`, `ec102d445fbc`, `d9c2e4b17f60`, `b1d4f6a90c72`, `f0a7c3b91e42/43/44/46/47/48/49`, `f0a7c3b91e4b/4c`, `f7a1c9d2e480`, `a1c0d1000001`, `a20000000001`, `a21b00000001`, `a22g10000001`, `b5c100000001`, plus `backend/scripts/enable_rls.sql`.

**Context documents (read as context, not treated as proof):** `docs/audits/CLINICFLOW_COMPLETE_SYSTEM_HEALTH_AUDIT.md` and ClinicFlow security architecture documents.

### 2.3 Evidence labels used throughout

| Label | Meaning |
|---|---|
| **CONFIRMED STATIC** | Directly supported by inspected source/config/migration text at the cited line. |
| **DESIGN ONLY** | Described in docs/comments or defined as unused code; not verified as wired into a runtime path. |
| **RUNTIME UNVERIFIED** | Requires a running application/request/test; none was executed. |
| **DATABASE UNVERIFIED** | Requires inspecting a live database catalog; none was contacted. |
| **NOT INSPECTED** | Evidence unavailable or outside scope; stated explicitly. |

---

## 3. Read-Only Verification Statement

The following operations were **performed** and are demonstrably read-only: filesystem enumeration; `Test-Path`; `Get-Content`/`Select-String`; `git -C <root> status --porcelain`, `branch --show-current`, `log -1` (read-only Git); file inventory/hash snapshots written **outside both repositories** to `C:\Users\DELL\AppData\Local\Temp\opencode\` for change detection.

The following were **not performed**: any file edit/delete/rename/format in either repository; `git add`/`commit`/`push`/`checkout`/`stash`; any database connection or query; any migration, seed, reset or cleanup; any service/container/worker/emulator start or stop; any package install or upgrade; any build, lint or test execution; any HTTP request; any credential/secret/key/token value inspection; any security check disabled or modified; any code, SQL, policy, middleware or architecture copied between projects; any deployment.

No runtime or database verification is claimed anywhere in this report. A migration's catalog self-assertion is reported as **present in code**, never as successfully executed.

---

## 4. Project Architecture Comparison

| Dimension | Chalk & Duster v5 | ClinicFlow CA v1 |
|---|---|---|
| Frontend | React SPA; Firebase client SDK; direct Firestore reads governed by client-side rules; Vite `VITE_*` config | React 18 + Vite + TypeScript + Tailwind + React Query; all data via `/api/v1` (one hardcoded base in `frontend/src/lib/api.ts:4`); no direct DB access |
| Backend | Express API (`backend/server.js`); Firebase Admin SDK for all Firestore access | FastAPI (`backend/app/main.py`); SQLAlchemy sessions; service layer; dedicated DB engines per principal |
| Data authority | Firestore rules for client traffic; Admin SDK **bypasses** rules for server traffic; flat collections with `institutionId`; secondary Supabase PostgreSQL CMS via Prisma (schema **NOT INSPECTED**) | PostgreSQL 16-style RLS on tenant tables; restricted `clinicflow_app` role with `NOBYPASSRLS`; `clinicflow_definer` (`NOLOGIN BYPASSRLS`) owns SECURITY DEFINER functions; trusted request-context ledger |
| Tenant identity | `req.user.institutionId` derived in `verifyToken.js:115-117` from claims-or-Firestore; request parameters frequently used as tenant selector | `clinic_id` from URL but validated against active membership before context (`services/tenancy.py:147-218`); DB predicates use `app.current_clinic_id()` GUC; ledger getters exist but not used by tenant policies |
| Roles | `platform_owner` 200, `super_admin` 100, `department_admin` 75, `teacher` 50, `student` 25 (`constants/roles.js:8-22`) | `platform_admin`, `clinic_admin`, `doctor`, `receptionist`, `patient`, anonymous/public |
| Authorization | Middleware `requireRole`, `isAdmin`, `validateTenantAccess`; helper `checkCanManageUser` exists but underused | API dependencies `require_roles` plus local equivalents; service-layer object scoping; DB policies; definer gates |
| Isolation enforcement point | Application query filters + client rules; no DB-layer isolation for server traffic | Database layer (RLS) **plus** application scoping — stronger design, partially implemented |
| Session lifecycle | Firebase ID token; `verifyIdToken` without `checkRevoked`; advisory session docs; claims | Strict v2 JWT with session id + context proof; refresh rotation with reuse detection; ledger-bound revocation checking |
| Background work | Cloud functions, queue profile updates with no tenant id, subscription scheduler with no in-repo caller | Worker with fail-closed context gate (always aborts), auth outbox, file email sink; no Compose worker |
| Verification | Audit report 4 Critical/19 High; placeholder and self-declared-success tenant tests | 661 static test functions; 49 security tests skip-gated; CI broken on current tree; no tests executed in this comparison |

### 4.1 Critical architectural distinction (explicitly respected)

Firestore rules and PostgreSQL RLS are not interchangeable. Chalk & Duster's rules are a **client-facing** control in a system where the server bypasses them; ClinicFlow's RLS is a **server-side database** control applied to a role that cannot bypass it (`b1d4f6a90c72:74-89`). Therefore this report:

- does not recommend importing Firestore rules into ClinicFlow;
- does not recommend replacing RLS with application-only tenant filters;
- does not assume either architecture is superior overall;
- treats caller-settable identifiers as untrusted in both projects;
- evaluates whether ClinicFlow's intended DB authority is actually wired into runtime paths (it is not, for tenant tables — TN-01);
- distinguishes implemented controls from design-only documentation at every point.

---

## 5. Security Lesson Comparison Matrix

Each row is one transferable lesson. Classification is per lesson, using exactly the five allowed categories.

| # | Security principle | C&D lesson (finding) | ClinicFlow equivalent | Class | Evidence label(s) |
|---|---|---|---|---|---|
| L1 | Tenant isolation must be authoritative at the data layer, independent of client and application code | MT-001 public Firestore rules + Admin SDK bypass | RLS exists but tenant predicates use caller-settable GUCs; ledger authoritative for 4 policies only | **ADAPT** | CONFIRMED STATIC; DATABASE UNVERIFIED |
| L2 | Derive tenant identity only from verified identity and make it immutable to the subject | MT-003 mass assignment of `institutionId` | Clinic resolved from validated membership; DB guard trigger protects user security columns; GUC still SQL-settable | **ADAPT** | CONFIRMED STATIC |
| L3 | A "tenant validation" check must load the target object and compare ownership | MT-006 string-to-string comparison | Service-layer object scoping on appointments, payments, notifications | **ALREADY COVERED** | CONFIRMED STATIC; RUNTIME UNVERIFIED |
| L4 | Self-service writes must use a strict allow-list excluding security-sensitive fields | MT-003 permissive profile update | Users guard trigger + `users_read_self` on trusted getter + role-gated staff endpoints | **ALREADY COVERED** | CONFIRMED STATIC; DATABASE UNVERIFIED |
| L5 | Never return authentication artifacts in API responses | MT-002 reset/verification links returned | No tokens returned by API, but decrypted tokens persisted to `.eml` and tokens placed in URLs | **ADAPT** | CONFIRMED STATIC |
| L6 | A tenant-level role must never bypass tenant isolation | MT-011 `SUPER_ADMIN` unconditional bypass | Platform uses dedicated credential; runtime has no bypass; but GUC trust gap affects all roles | **ADAPT** | CONFIRMED STATIC |
| L7 | Role/privilege changes go through a dedicated, hierarchy-checked, audited endpoint | MT-004 arbitrary user update including `role` | `POST /clinics/{id}/staff` + membership DB policy; B5 helper unused and ledger-kind mismatch | **ADAPT** | CONFIRMED STATIC; RUNTIME UNVERIFIED |
| L8 | Do not persist, print or echo plaintext credentials and MFA secrets | MT-005 PDF temp passwords; MT-016 cleartext MFA secret | Demo password default/printing, decrypted tokens on disk, `.env` in Docker image | **ADOPT** | CONFIRMED STATIC |
| L9 | Stored secrets must be encrypted at rest and never echoed in responses | MT-016 MFA secret + full profile in login response | Outbox encryption implemented; delivery path defeats it; idempotency cache stores PII | **ADAPT** | CONFIRMED STATIC |
| L10 | Session revocation must be checked on every request, not merely recorded | MT-020 no `checkRevoked`, advisory sessions | Proof-bound ledger validates session on every request; reuse detection; no logout-all API | **ALREADY COVERED** (with gap) | CONFIRMED STATIC |
| L11 | Security middleware registration order is security-critical | MT-018 limiters mounted after routers | Middleware registered in `main.py`; RLS middleware dead/unregistered; key bypass remains | **ALREADY COVERED** (registration) / **ADAPT** (effectiveness) | CONFIRMED STATIC |
| L12 | CSRF exemptions must be reconciled with the actual auth transport | MT-017 cookie-preferring auth + broad exemptions | Bearer for data writes; Origin check only on refresh/logout and optional | **ADAPT** | CONFIRMED STATIC |
| L13 | Fail closed on missing security config; never fall back from elevated to tenant identity | MT-015 platform fallback to main project | Dedicated engines raise on empty URL; startup secret/pooling validation; Compose dev defaults remain | **ALREADY COVERED** (core) / **ADAPT** (deployment) | CONFIRMED STATIC |
| L14 | Server-provider keys must never ship in a browser bundle | MT-014 `VITE_*` AI keys in frontend | No provider keys observed in inspected frontend env/build config; CSP flags documented but unused | **ALREADY COVERED** (keys) / **UNVERIFIED** (bundle) | CONFIRMED STATIC; NOT INSPECTED (bundle) |
| L15 | Background/async state must carry verified tenant identity and have a validating consumer | MT-027 queue writes with no `institutionId` | Worker gate fails closed but no context is ever established; outbox structure sound | **ADAPT** | CONFIRMED STATIC |
| L16 | Unauthenticated surfaces must not return sensitive data or answer keys | MT-013 unauthenticated quiz answer key; MT-012 analytics | v1 anonymous booking returns PII; pool-affinity diagnostics unauthenticated | **ADOPT** | CONFIRMED STATIC |
| L17 | Isolation tests must be executed, two-tenant negative, and fail if a filter is removed | MT-031 empty/success-only tenant tests | 49 security tests skip-gated; vacuous rate-limit tests; CI does not enable flags | **ADOPT** | CONFIRMED STATIC |
| L18 | Defense in depth: more than one independent enforcement layer | Positive controls in C&D (`verifyToken.js`, hierarchy helper) | RLS + app scoping + definer + roles designed; GUC gap collapses DB layer | **ADAPT** | CONFIRMED STATIC |
| L19 | Client-side rules are not a substitute for server-side authorization; do not import Firestore-rule model | MT-001 root cause | Keep PostgreSQL RLS; do not replace with app filters or client rules | **REJECT** (importing) | CONFIRMED STATIC |
| L20 | Do not trust caller-supplied tenant identifiers or role-check-only authorization | MT-004, MT-006, MT-011 | ClinicFlow validates membership, but tenant predicates still use settable GUC | **REJECT** (as authority) | CONFIRMED STATIC |
| L21 | Do not copy permissive role bypass, plaintext credential or `VITE_*` key patterns | MT-005, MT-011, MT-014 | Would weaken ClinicFlow's role/definer model and secret hygiene | **REJECT** | CONFIRMED STATIC |
| L22 | Email verification must gate protected access | C&D positive control `verifyToken.js:95-103` | `is_verified` fetched but never enforced | **ADOPT** | CONFIRMED STATIC |
| L23 | Status/active checks on every request and no advisory-only revocation | C&D positive control `verifyToken.js:68-93`, gap at `:47` | Ledger validates active user per request; sessions proof-bound | **ALREADY COVERED** | CONFIRMED STATIC |
| L24 | Tenant-scoped retention and lockout state | MT-007 global retention; MT-008 global lockout records | `audit_logs` is RLS-scoped; no retention job; rate-limit buckets global in memory | **ADAPT** | CONFIRMED STATIC |

---

## 6. ADOPT Recommendations

These are proposed principles ClinicFlow should explicitly adopt. Each is a proposal only; none was implemented.

### ADOPT-1 — Executed, mutation-sensitive two-tenant negative tests

1. **Principle:** tenant isolation evidence must come from executed tests with at least two real tenants, and the tests must fail when a tenant filter is removed.
2. **Original finding:** MT-031 — `backend/__tests__/integration/multiTenant.test.js:31-34,70-77` are empty placeholders; `backend/src/test-tenant-isolation.js:118-145` logs a warning but returns `{ success: true }` unconditionally; summary at `:472-484` trusts those flags.
3. **C&D evidence:** `backend/__tests__/integration/multiTenant.test.js:31-34,70-77`; `backend/src/test-tenant-isolation.js:112-151,462-489` (CONFIRMED STATIC; no tests executed).
4. **ClinicFlow equivalent:** 49 tests that would exercise RLS/request context are skip-gated by unset `RLS_ENABLED`/`TEST_ENV`; CI sets neither; rate-limit tests assert only that exempt endpoints return 200.
5. **CF evidence:** `backend/tests/test_request_context.py:53-56` (21 tests), `test_rls_enforcement.py:24-27` (14), `test_rls_corrections.py:18-21` (14); `.github/workflows/ci.yml:80-85`; `test_rate_limit.py:13-30` (CONFIRMED STATIC).
6. **Classification:** **ADOPT**. Test shapes exist but effective, executed verification does not.
7. **Reasoning:** the underlying threat is *false assurance*: skip-gated or vacuous tests are indistinguishable from passing tests in CI, so a broken tenant filter can ship unnoticed. ClinicFlow's failure is not the absence of test code but the absence of executed evidence.
8. **Risk if adopted incorrectly:** enabling skips without fixing fixtures (`test_rls_enforcement.py:40-45` uses the Sunrise owner to request Lakeside membership) produces red CI and pressure to disable the checks again — reproducing the C&D failure mode.
9. **Next step (proposal):** authorize an owner-approved test-policy change: make DB-backed tenant tests opt-in-and-required in a designated disposable environment, add two-tenant negative fixtures that assert row-level absence, and make skips of mandatory tests fail the build.
10. **Owner approval required:** **Yes** — changes test policy, CI semantics and potentially a disposable test environment.

### ADOPT-2 — No sensitive data or authentication artifacts on unauthenticated surfaces

1. **Principle:** any endpoint reachable without authentication must return only data strictly necessary for its purpose and must never return authentication artifacts or another subject's PII.
2. **Original finding:** MT-002 reset/verification links returned in API responses (`authController.js:1019-1025`, `:779-785`); MT-013 unauthenticated quiz answer-key email (`routes/quiz.js:43`, `quizService.js:418-448`); MT-012 email analytics guarded only by `verifyToken`.
3. **C&D evidence:** `backend/src/controllers/authController.js:995-1035`, `:755-785`; `backend/src/routes/quiz.js:7-43`; `backend/src/services/quizService.js:377-451`; `backend/src/routes/emailAnalytics.js:19-95` (CONFIRMED STATIC).
4. **ClinicFlow equivalent:** v1 anonymous booking returns `AppointmentOut` including `PatientMini` (name, phone, email, DOB, patient number) to an unauthenticated caller; v2 PII-safe confirmation exists but the SPA calls v1. `GET /health/pool-affinity` exposes environment and backend PIDs unauthenticated.
5. **CF evidence:** `api/v1/public.py:162-173`; `schemas/appointment.py:45-64`; `schemas/catalog.py:109-115`; `services/public_bookings.py:27-33`; `api/v2/public.py:21-35`; `schemas/appointment.py:67-84`; `frontend/src/lib/api.ts:4`; `api/v1/health.py:58-120` (CONFIRMED STATIC; RUNTIME UNVERIFIED).
6. **Classification:** **ADOPT**. CF's default public path does not adequately minimize exposure; the correct pattern already exists but is unused.
7. **Reasoning:** the threat is possession-based impersonation and privacy disclosure. In C&D the artifact is a reset link; in CF it is a matched patient's stored PII. Both arise from returning the "full domain object" from a public endpoint.
8. **Risk if adopted incorrectly:** changing the response model without checking frontend consumers could break booking confirmation UI; switching blindly to v2 requires verifying that `PublicBookingConfirmation` carries every field the SPA renders.
9. **Next step (proposal):** authorize a contract review of v1/v2 public booking responses and SPA consumption, then propose a single minimized public contract and removal of unauthenticated diagnostics.
10. **Owner approval required:** **Yes** — API contract change and possible frontend change.

### ADOPT-3 — Email verification as an enforced access gate

1. **Principle:** a registration flow that emits verification tokens must make verification an actual authorization precondition, not a cosmetic state flag.
2. **Original finding:** C&D's `verifyToken.js:95-103` conditionally enforces email verification — a positive control worth transferring (the C&D audit's weakness was elsewhere).
3. **C&D evidence:** `backend/src/middleware/verifyToken.js:68-103` (CONFIRMED STATIC).
4. **ClinicFlow equivalent:** registration sets `is_verified=false`; login selects it but checks only `is_active`; `user_by_id` checks only `is_active`; the only other use is an "already verified?" check in resend. No middleware or dependency gates on verification.
5. **CF evidence:** `f0a7c3b91e47_...py:141-142`; `backend/app/services/auth.py:238-260,539-542`; `api/v1/auth.py:69-91,160-186` (CONFIRMED STATIC; RUNTIME UNVERIFIED).
6. **Classification:** **ADOPT**. No adequate CF implementation exists today.
7. **Reasoning:** an attacker can register with any email and immediately obtain a usable authenticated identity; this weakens password-reset identity assurance and patient self-service trust.
8. **Risk if adopted incorrectly:** a blanket gate would break staff accounts created by clinic admins (which are set verified at creation) and could lock out legacy unverified users; policy must define exceptions and a migration path.
9. **Next step (proposal):** propose a verification policy (which roles require it, whether unverified sessions are read-only, how legacy accounts are handled) before any code change.
10. **Owner approval required:** **Yes** — product and account-lifecycle policy decision.

### ADOPT-4 — No plaintext credentials, tokens or secrets persisted, printed or echoed

1. **Principle:** secrets must be encrypted at rest, never written in cleartext to durable storage, never printed to logs/consoles, and never echoed in responses.
2. **Original finding:** MT-005 plaintext temporary passwords printed into PDFs (`pdfController.js:29-35`, `pdfService.js:69-70`); MT-016 cleartext MFA secrets (`mfaService.js:70-77`) and full profile in login response (`authController.js:168-176`).
3. **C&D evidence:** `backend/src/controllers/pdfController.js:9-48`; `backend/src/services/pdfService.js:69-70`; `backend/src/services/mfaService.js:70-77`; `backend/src/controllers/authController.js:160-176` (CONFIRMED STATIC).
4. **ClinicFlow equivalent:** `FileEmailSender` writes full decrypted message bodies (including reset/verification tokens) to `backend/var/dev_mail/*.eml`; demo platform admin password defaults to a known value and is printed by the seed CLI; `COPY . .` with no `.dockerignore` bakes local `.env` into the image; idempotency cache stores patient names.
5. **CF evidence:** `backend/app/tasks/email.py:20-31,40-41`; `services/notifications.py:643-680`; `core/config.py:82`; `app/cli.py:939-940`; `backend/Dockerfile:11`; `api/v1/billing.py:132-139`; `schemas/billing.py:20` (CONFIRMED STATIC).
6. **Classification:** **ADOPT**. CF encrypts outbox bodies at rest (a positive) but defeats that control at delivery; no secret-hygiene policy covers dev defaults or image contents.
7. **Reasoning:** both projects demonstrate that encryption at rest alone is insufficient when a downstream component materializes the plaintext into a durable, weakly protected location.
8. **Risk if adopted incorrectly:** removing the file sink before a real provider exists would disable all email delivery; a hastily added `.dockerignore` could omit a file genuinely needed at runtime.
9. **Next step (proposal):** propose a secret-handling standard (envelope encryption, ephemeral delivery, no plaintext persistence, startup refusal for demo credentials in production) and an inventory of every location where secrets are materialized.
10. **Owner approval required:** **Yes** — infrastructure, operations and product decisions.

---

## 7. ADAPT Recommendations

These principles are valid but require ClinicFlow-specific implementation. **Nothing from Chalk & Duster's implementation should be copied.**

### ADAPT-1 — Complete the trusted-authority cutover for tenant predicates (highest priority)

1. **Principle:** tenant isolation must resolve identity from a trusted, server-established source, not from caller-settable state.
2. **C&D finding:** MT-001/MT-006 — client rules and request-derived strings are not an isolation boundary.
3. **C&D evidence:** `frontend/firestore.rules:99-143`; `backend/src/middleware/tenantValidation.js:16-118`; `backend/src/config/firebase.js:69-71` (CONFIRMED STATIC).
4. **CF equivalent:** proof-bound ledger and trusted getters are implemented, and clinic identity is validated server-side before context is applied — but all tenant-table RLS policies still use `app.current_clinic_id()` / `app.current_user_id()`, which are `SECURITY INVOKER` reads of caller-settable settings. The cutover covered only four auth policies. The project's own tests disclaim trusted-ledger enforcement.
5. **CF evidence:** `db/session.py:27-28,265-306`; `api/deps.py:121-145`; `services/tenancy.py:197-207` (comment: "GUC dual-write … retained for the current RLS policies"); `a6fc060e752a:26-37`; `f0a7c3b91e46:254-267`; `a22g10000001:7-19`; `ec102d445fbc:186-206,330-343,360-373,390-403`; `tests/test_a22_group2_no_context_rls.py:5-6` (CONFIRMED STATIC; DATABASE UNVERIFIED; RUNTIME UNVERIFIED).
6. **Classification:** **ADAPT**. The principle is transferable; the implementation must be ClinicFlow's ledger-backed PostgreSQL getters, not Firestore rules or a generic tenant middleware.
7. **Reasoning:** copying Chalk & Duster's request-string validation into ClinicFlow would replace a stronger DB-layer design with a weaker application check. The correct action is to finish ClinicFlow's existing cutover.
8. **Risk if adopted incorrectly:** flipping policies without reconciling the ledger `kind='user'` → `kind='clinic'` switch would break legitimate staff operations (ADAPT-3). Owner sign-off on tenant-scoped predicates is required.
9. **Next step (proposal):** propose a policy-by-policy cutover map (table, command, getter, role-aware predicate), with a disposable-DB negative test per table before and after.
10. **Owner approval required:** **Yes** — security architecture and owner decision on predicate semantics.

### ADAPT-2 — Keep the DB-layer boundary; wire the public credential instead of adding application filters

1. **Principle:** a privileged server path must not silently bypass the data-layer boundary; separate principals should separate blast radius.
2. **C&D finding:** MT-001 — Admin SDK bypasses all Firestore rules.
3. **C&D evidence:** `backend/src/config/firebase.js:69-71`; `frontend/firestore.rules:99-143` (CONFIRMED STATIC).
4. **CF equivalent:** runtime role genuinely cannot bypass RLS (`NOBYPASSRLS`), which is stronger than C&D; but anonymous/public routes still use that broad runtime credential, and a dedicated zero-grant `clinicflow_public` role is defined but unused.
5. **CF evidence:** `b1d4f6a90c72:74-89`; `a1c0d1000001:61-95`; `config.py:53-70`; `session.py:331-556`; `api/deps.py:261-268` (CONFIRMED STATIC; DATABASE UNVERIFIED).
6. **Classification:** **ADAPT**. Preserve RLS; implement A1.2 in ClinicFlow's own engine/credential model.
7. **Reasoning:** replacing RLS with application filters (the C&D pattern) would remove ClinicFlow's strongest control. Conversely, leaving public traffic on the runtime credential leaves an unnecessary attack surface.
8. **Risk if adopted incorrectly:** wiring the public engine before definer wrappers and context establishment are tested could break public booking outright.
9. **Next step (proposal):** propose a public-credential cutover with explicit function grants and a fail-closed readiness probe.
10. **Owner approval required:** **Yes** — DB principal and deployment decision.

### ADAPT-3 — Role changes via dedicated, hierarchy-checked, audited endpoint

1. **Principle:** privilege/role assignment must be a dedicated operation with hierarchy checks and audit, never part of a generic profile update.
2. **C&D finding:** MT-004 — `role`, `active`, `status`, `isApproved` allowed in a generic update guarded only by coarse `isAdmin`; sound `checkCanManageUser` exists but unused.
3. **C&D evidence:** `backend/src/controllers/userProfileController.js:11-64`; `backend/src/routes/profile.js:14-18`; `backend/src/middleware/roleBased.js:95-121`; `backend/src/services/authorizationService.js:79-129` (CONFIRMED STATIC).
4. **CF equivalent:** staff creation and membership status changes are separate clinic-admin endpoints with DB policies requiring an active clinic admin — a good design. But after `begin_clinic_context` replaces the ledger row, `trusted_user_id()` returns NULL, so those policies likely deny legitimate operations; B5's clinic-context helpers are defined but unreferenced by any policy.
5. **CF evidence:** `api/v1/clinic.py` staff/membership endpoints; `b4e7c2a91d38:92-135`; `a20000000001:228-250`; `f0a7c3b91e46:252-267`; `b5c100000001:33-94`; `tests/test_b5_trusted_clinic_staff_identity.py:191` (CONFIRMED STATIC; RUNTIME UNVERIFIED).
6. **Classification:** **ADAPT**. ClinicFlow's endpoint separation is adequate; the ledger semantics need a CF-specific reconciliation, not C&D's hierarchy helper.
7. **Reasoning:** adopting a generic "admin can manage user" helper would flatten ClinicFlow's clinic-level authority model.
8. **Risk if adopted incorrectly:** widening `trusted_user_id()` to accept `kind='clinic'` rows without binding `clinic_id` could create a new cross-clinic authorization path.
9. **Next step (proposal):** propose explicit getter semantics for clinic-context identity and an HTTP-level regression test for staff creation/status change.
10. **Owner approval required:** **Yes** — authorization semantics.

### ADAPT-4 — Object-level authorization beyond role checks

1. **Principle:** a role check alone must never prove resource ownership; the target object must be loaded and scoped.
2. **C&D finding:** MT-006, MT-009, MT-010, MT-011 — permission-only `authorize()`, existence-only `getDocument()`, raw `:id` fetches.
3. **C&D evidence:** `tenantValidation.js:16-118`; `studentDataService.js:33-45,75-94`; `examV2Service.js:281-307,644-662`; `authorizationService.js:202-206` (CONFIRMED STATIC).
4. **CF equivalent:** already implemented in services for appointments (doctor/patient branches), payments/receipts/refunds and notifications; the remaining gap is at the DB-policy layer (ADAPT-1), not in these service checks.
5. **CF evidence:** `booking.py:60-99,783-794`; `billing.py:425`; `api/v1/notifications.py:50-53,118-124`; `tenancy.py:147-218` (CONFIRMED STATIC; RUNTIME UNVERIFIED).
6. **Classification:** **ADAPT** — retain CF's service scoping; extend authoritative enforcement to the DB layer rather than copying C&D's helper.
7. **Reasoning:** CF's layered approach is stronger; a C&D-style single middleware would reduce defense in depth.
8. **Risk if adopted incorrectly:** duplicating object checks in middleware could introduce a second, divergent source of truth for ownership.
9. **Next step (proposal):** propose a per-resource authorization map showing API role guard, service object scope and DB predicate side by side, with gap markers.
10. **Owner approval required:** **Yes** for policy changes; **No** for documentation-only mapping.

### ADAPT-5 — Session revocation and token lifecycle

1. **Principle:** revocation must be evaluated on every request; recorded-but-unchecked session state is not a control.
2. **C&D finding:** MT-020 — no `checkRevoked`; advisory session docs; `revokeTokens` only calls `revokeRefreshTokens`.
3. **C&D evidence:** `backend/src/middleware/verifyToken.js:47,106-113`; `backend/src/services/customClaimsService.js:172-180`; `sessionService.js:137-181` (CONFIRMED STATIC).
4. **CF equivalent:** stronger — every request opens a proof-bound ledger context validated against session/proof/active user; refresh rotation has reuse detection. Gaps: no logout-all API despite DB function F18, and reset/verify tokens in URL query strings.
5. **CF evidence:** `security.py:78-119`; `deps.py:121-145`; `f0a7c3b91e46:254-344`; `services/auth.py:343-390`; `api/v1/auth.py:114-121,179`; `f0a7c3b91e48:37` (CONFIRMED STATIC).
6. **Classification:** **ADAPT**. The core control is covered; the remaining lifecycle items require CF-specific design.
7. **Reasoning:** C&D's Firebase-token fix does not apply to CF's custom JWTs; CF must extend its own ledger/session design.
8. **Risk if adopted incorrectly:** exposing F18 without rate limits could allow session-revocation abuse; moving tokens from query to fragment requires frontend and email-template coordination.
9. **Next step (proposal):** propose a token-transport and session-management design (code exchange, logout-all exposure, revocation propagation).
10. **Owner approval required:** **Yes**.

### ADAPT-6 — CSRF middleware order and exemption reconciliation

1. **Principle:** exemptions must be enumerated against the actual authentication transport, and middleware must be demonstrably on the request path.
2. **C&D finding:** MT-017 broad `skipPaths` including cookie-authenticated prefixes while `verifyToken` prefers cookies; MT-018 limiters after routers.
3. **C&D evidence:** `backend/server.js:240-286,339-376`; `backend/src/middleware/verifyToken.js:20-36` (CONFIRMED STATIC).
4. **CF equivalent:** limiter is registered in `main.py` (so it executes) but is bypassable via `X-API-Key`, in-memory and production-only; `RLSContextMiddleware` is dead code that would derive tenant id from URL path if enabled; Origin check is optional and applied only to refresh/logout.
5. **CF evidence:** `main.py:41-64`; `core/rls_middleware.py:1-54`; `core/rate_limit.py:31-35,96-117,245-249`; `deps.py:342-346`; `api/v1/auth.py:95,114` (CONFIRMED STATIC; RUNTIME UNVERIFIED).
6. **Classification:** **ADAPT**. CF's bearer-token design is preferable; fix the CF-specific gaps, do not copy C&D's CSRF/exemption structure.
7. **Reasoning:** importing a cookie-oriented CSRF design would weaken a bearer-token API and could conflict with proof-bound context cookies.
8. **Risk if adopted incorrectly:** keying rate limits on a client-supplied "user id" header would create a new bypass.
9. **Next step (proposal):** propose a stable client-identity contract (proxy-validated IP or authenticated claim established in middleware), shared-state limiting and removal of dead middleware.
10. **Owner approval required:** **Yes** — abuse-control and proxy configuration.

### ADAPT-7 — Fail-closed configuration and no credential fallback

1. **Principle:** missing security configuration must abort startup or operation; an elevated principal must never fall back to a lower-trust credential.
2. **C&D finding:** MT-015 — platform admin Firebase config falls back to the main service account with only a warning, collapsing project separation.
3. **C&D evidence:** `backend/src/config/platformAdminFirebase.js:30-63` (CONFIRMED STATIC; deployment state RUNTIME UNVERIFIED). Credential files were not opened.
4. **CF equivalent:** dedicated engines raise `NotConfigured` on empty URLs, startup rejects weak/missing `SECRET_KEY` and invalid pooling, passwords are passed via `set_config` rather than SQL literals. Gaps: Compose still ships dev credentials and a placeholder key, `cookie_secure` is not validated in production, `alembic.ini` retains a hardcoded default DSN.
5. **CF evidence:** `config.py:53-70,80-82,96-148`; `session.py:331-556`; `main.py:26-27`; `f0a7c3b91e49:65-109`; `docker-compose.yml:5-7,21-26`; `alembic.ini:5` (CONFIRMED STATIC).
6. **Classification:** **ADAPT** — core control covered; deployment contract needs CF-specific completion.
7. **Reasoning:** C&D's project-separation fix is Firebase-specific; the equivalent in CF is credential/DSN separation, which already exists in code.
8. **Risk if adopted incorrectly:** aggressive startup refusal without a staged rollout could break existing deployments that rely on the hardcoded DSN default.
9. **Next step (proposal):** propose a single required-environment contract and a production configuration audit for Compose/Kubernetes values.
10. **Owner approval required:** **Yes** for deployment policy; **No** for documenting the existing contract.

### ADAPT-8 — Background work and async state carry verified tenant identity

1. **Principle:** deferred/background operations must carry a validated tenant context and have a consumer that validates it before writing.
2. **C&D finding:** MT-027 profile queue writes with arbitrary `userId`/`updateData`, no `institutionId`, any authenticated submitter; no consumer found in-repo; MT-038 scheduler with no caller.
3. **C&D evidence:** `backend/src/controllers/profileQueueController.js:12-67`; `backend/src/routes/profile.js:14-15`; `backend/src/services/subscriptionService.js:537-578,689` (CONFIRMED STATIC; out-of-repo consumer NOT INSPECTED).
4. **CF equivalent:** the worker is correctly fail-closed but establishes no context, so it always aborts; the auth outbox is encrypted and has a dedicated credential; no worker exists in Compose. The design intent is better than C&D's, but functionality is absent.
5. **CF evidence:** `worker.py:36-56,75-79,94-111,126-135`; `session.py:58-65`; `services/notifications.py:643-680`; `docker-compose.yml:1-34` (CONFIRMED STATIC; RUNTIME UNVERIFIED).
6. **Classification:** **ADAPT** — implement a per-tenant worker context model consistent with CF's ledger; do not copy C&D's context-free queue.
7. **Reasoning:** a context-free queue would weaken CF's fail-closed design; a global "system" context could become a cross-tenant bypass.
8. **Risk if adopted incorrectly:** a single elevated worker principal with BYPASSRLS would defeat tenant isolation for all queued work.
9. **Next step (proposal):** propose a bounded per-tenant worker context (or explicitly scoped system context) with catalog and row-level tests.
10. **Owner approval required:** **Yes** — background identity model.

---

## 8. REJECT Recommendations and Reasons

These approaches are explicitly **not recommended** for ClinicFlow.

### REJECT-1 — Importing Firestore security rules or replacing RLS with application-only filters

1. **Principle:** do not transplant a client-rule model into a server-enforced DB system.
2. **C&D finding:** MT-001.
3. **C&D evidence:** `frontend/firestore.rules:99-143`; `backend/src/config/firebase.js:69-71` (CONFIRMED STATIC).
4. **CF equivalent:** `clinicflow_app` is `NOBYPASSRLS`; RLS is the authoritative data-layer control.
5. **CF evidence:** `b1d4f6a90c72:74-89`; `ec102d445fbc:158-160`; `f0a7c3b91e4c:57-58` (CONFIRMED STATIC).
6. **Classification:** **REJECT**.
7. **Reasoning:** Firestore rules govern direct client SDK access; ClinicFlow clients have no direct DB access. Replacing RLS with app filters would remove the only layer that survives an application bug.
8. **Risk if adopted incorrectly:** total loss of DB-layer tenant isolation; every future query becomes a security boundary.
9. **Next step (proposal):** none — record as an architectural prohibition.
10. **Owner approval:** not required to reject; any future change to this decision requires owner approval.

### REJECT-2 — Treating caller-supplied tenant identifiers as trusted authority

1. **Principle:** request parameters, body fields and client-stored role/tenant values are untrusted.
2. **C&D finding:** MT-003, MT-006, MT-011.
3. **C&D evidence:** `authController.js:288-314`; `tenantValidation.js:37-40`; `authorizationService.js:202-206` (CONFIRMED STATIC).
4. **CF equivalent:** clinic id is membership-validated before context (`tenancy.py:147-218`) — good — but SQL-layer GUCs remain caller-settable and tenant policies depend on them.
5. **CF evidence:** `a6fc060e752a:26-37`; `ec102d445fbc:330-343`; `db/session.py:27-28` (CONFIRMED STATIC).
6. **Classification:** **REJECT** as a design principle (while acknowledging the current partial implementation must be fixed).
7. **Reasoning:** adopting request-derived tenant authority would legitimize the current TN-01 gap.
8. **Risk if adopted incorrectly:** cross-tenant read/write becomes reachable from ordinary requests.
9. **Next step (proposal):** none; see ADAPT-1 for the sanctioned direction.
10. **Owner approval:** not required to reject.

### REJECT-3 — Role-check-only authorization

1. **Principle:** `isAdmin`/`requireRole` is not proof of resource ownership.
2. **C&D finding:** MT-004, MT-009, MT-010.
3. **C&D evidence:** `roleBased.js:95-121`; `studentDataService.js:33-45`; `examV2Service.js:281-307` (CONFIRMED STATIC).
4. **CF equivalent:** CF already adds service-layer object scoping; do not remove it in favour of role guards.
5. **CF evidence:** `booking.py:60-99`; `billing.py:425`; `api/v1/notifications.py:50-53` (CONFIRMED STATIC).
6. **Classification:** **REJECT**.
7. **Reasoning:** it would reduce CF's defense in depth and reintroduce IDOR/BOLA exposure.
8. **Risk if adopted incorrectly:** horizontal privilege escalation across patients/appointments within a clinic.
9. **Next step (proposal):** none; maintain the layered model (ADAPT-4).
10. **Owner approval:** not required to reject.

### REJECT-4 — Copying C&D's privileged-role bypass pattern

1. **Principle:** tenant-level platform roles must not bypass tenant isolation.
2. **C&D finding:** MT-011 (`SUPER_ADMIN` unconditional success), MT-015 project fallback.
3. **C&D evidence:** `authorizationService.js:202-206`; `tenantValidation.js:20-26`; `platformAdminFirebase.js:38-54` (CONFIRMED STATIC).
4. **CF equivalent:** platform authority is separated by dedicated credential and definer gates (`get_platform_admin`, F12-F15), not by a blanket bypass in tenant policies.
5. **CF evidence:** `d9c2e4b17f60:330-341`; `a21b00000001:8-9,33-34,55-56`; `api/deps.py` platform dependency (CONFIRMED STATIC).
6. **Classification:** **REJECT**.
7. **Reasoning:** importing a bypass would undermine CF's role-separated design and the N7 hardening already landed.
8. **Risk if adopted incorrectly:** a clinic admin or forged GUC could inherit platform-level reach.
9. **Next step (proposal):** none; note the residual raw-GUC usage in F11/F15 as a separate CF-specific item (AZ-03).
10. **Owner approval:** not required to reject.

### REJECT-5 — Copying C&D's secret and key handling patterns

1. **Principle:** never ship provider keys in the browser, persist plaintext secrets, or print credentials.
2. **C&D finding:** MT-014 (`VITE_*` AI keys), MT-005 (PDF temp passwords), MT-016 (MFA secrets).
3. **C&D evidence:** `frontend/src/services/ai.ts:43-57`; `pdfService.js:69-70`; `mfaService.js:70-77` (CONFIRMED STATIC).
4. **CF equivalent:** CF has no observed `VITE_*` provider keys, but has analogous exposure through the file email sink, demo password printing and image contents.
5. **CF evidence:** `tasks/email.py:20-31`; `config.py:82`; `cli.py:939-940`; `Dockerfile:11`; absence of `.dockerignore` (CONFIRMED STATIC).
6. **Classification:** **REJECT** the C&D patterns; **ADOPT-4** covers the CF-specific corrective principle.
7. **Reasoning:** these patterns reduce security in either project and are not portable "lessons learned" except as negative examples.
8. **Risk if adopted incorrectly:** credential extraction from browser bundles or disk artifacts.
9. **Next step (proposal):** none for adoption; see ADOPT-4.
10. **Owner approval:** not required to reject.

---

## 9. ALREADY COVERED Controls with Evidence

"Already covered" means **implemented in source**, not runtime-proven. Every row carries a runtime and/or database verification caveat.

| # | Control | CF implementation evidence | Label |
|---|---|---|---|
| C1 | Strict v2 JWT validation (type, UUID `sub`/`sid`, `ctx` hash, `jti`, exp/iat) | `backend/app/core/security.py:78-119` | CONFIRMED STATIC; RUNTIME UNVERIFIED |
| C2 | Proof-bound request context; session + proof validated before tenant queries; nonce-bound cleanup | `api/deps.py:82-166`; `db/session.py:120-306`; `f0a7c3b91e46:254-344` | CONFIRMED STATIC; DATABASE/RUNTIME UNVERIFIED |
| C3 | Constant-time handling of unknown accounts; Argon2 hashing | `core/security.py:14-16`; `services/auth.py:250-257`; `pyproject.toml:17` | CONFIRMED STATIC |
| C4 | Refresh rotation with reuse detection; tokens hashed at rest | `services/auth.py:343-390`; `f0a7c3b91e45:184-314` | CONFIRMED STATIC |
| C5 | Restricted runtime role (`NOBYPASSRLS`) with self-assertion | `b1d4f6a90c72:74-89` | CONFIRMED STATIC; DATABASE UNVERIFIED |
| C6 | Definer role hardening: `NOLOGIN`, `BYPASSRLS`, no ownership/memberships, pinned `search_path`, `PUBLIC` revoked | `d9c2e4b17f60:14-15,602-609`; `f0a7c3b91e4b:80-140` | CONFIRMED STATIC; DATABASE UNVERIFIED |
| C7 | N7a/b/c revocations: runtime cannot read `auth_sessions` or execute auth rotation/lifecycle functions | `f0a7c3b91e42:46-55`; `f0a7c3b91e43:54-66`; `f0a7c3b91e44:49-64`; `f0a7c3b91e48:25-39` | CONFIRMED STATIC; DATABASE UNVERIFIED |
| C8 | Guard trigger binds security-column updates to `session_user='clinicflow_auth'` (not GUC alone) | `f7a1c9d2e480:129-130` | CONFIRMED STATIC; DATABASE UNVERIFIED |
| C9 | Dedicated credential engines with no fallback; passwords from env via `set_config` | `config.py:53-70`; `session.py:331-556`; `f0a7c3b91e49:65-109` | CONFIRMED STATIC |
| C10 | Object-level scoping (appointments/doctor/patient, payments, notifications) | `booking.py:60-99,783-794`; `billing.py:425`; `api/v1/notifications.py:50-53,118-124` | CONFIRMED STATIC; RUNTIME UNVERIFIED |
| C11 | Payment `FOR UPDATE` + transaction-scoped idempotency; atomic counters; outbox encryption; log redaction; startup secret/pooling fail-closed; security headers | `billing.py:330-331`; `api/v1/billing.py:81-140`; `counters.py:16-28`; `services/idempotency.py:125-202`; `core/redaction.py:27-232`; `config.py:96-148`; `main.py:26-39,82-92,146-178` | CONFIRMED STATIC; RUNTIME UNVERIFIED |

**Not "already covered":** tenant-table trusted-getter enforcement (TN-01), FORCE RLS, public-credential wiring, refund lock/idempotency, auth throttling, verification gate, CSP, executed isolation evidence. These appear in §11.

---

## 10. UNVERIFIED Controls and Missing Evidence

| # | Control / claim | Why unverified | Missing independent evidence |
|---|---|---|---|
| U1 | Deployed RLS catalog state: policies, `relrowsecurity`, `relforcerowsecurity`, grants, role memberships | No DB connection; migrations only show intent | Read-only catalog inspection on a designated disposable DB |
| U2 | Successful execution of Alembic chain and catalog self-assertions | No migration run; assertion presence is not assertion success | Applied migration log plus catalog query on disposable DB |
| U3 | Cross-tenant denial over HTTP and SQL | No running app; 49 relevant tests skip-gated | Executed two-tenant negative suite with row-count assertions |
| U4 | Pooled-connection context cleanup / replay under concurrency | No request executed | Executed pool-reuse test with forced connection churn |
| U5 | No SQL injection / no client-controlled GUC in reachable paths | Static review found parameterized SQL and membership validation only | Authorized dynamic testing and code review of all raw-SQL call sites |
| U6 | Whether `app.current_*` GUCs are reachable from any deployed non-application principal | No DB/user inventory | Role and grant audit plus access-log review |
| U7 | Public credential cutover and zero-grant behavior at runtime | `database_public_url` unused in code | Catalog grants for `clinicflow_public` and a public-route request with that credential |
| U8 | Refund concurrency safety | No concurrent requests or financial transactions executed | Authorized concurrent refund test on disposable data |
| U9 | Worker tick behavior and outbox delivery | No worker was started; gate statically always aborts | Executed worker tick against disposable DB with a real provider stub |
| U10 | Browser-level CSP/Referrer-Policy/TLS headers and frontend rendering/a11y | No browser session; proxy config not available | Browser and header inspection in a deployed test environment |

**Project A unresolved items carried forward (all from its own audit, unchanged by this comparison):** Firestore rules deployment state (U-01), `decodedToken.claims` vs top-level claims (U-02), `tempPassword` semantics (U-03), `/api/api/admin/create-admin` route existence (U-04), out-of-repo queue worker (U-05), production AI keys in bundle (U-06), `PLATFORM_ADMIN_*` env values (U-07), gateway/proxy compensating controls (U-08), legacy documents missing `institutionId` (U-09), Helmet behavior (U-10). These are **RUNTIME UNVERIFIED / NOT INSPECTED** and were not re-tested.

---

## 11. Highest-Priority ClinicFlow Security Gaps

Ranked by security impact, combining both evidence streams. All IDs refer to `CLINICFLOW_COMPLETE_SYSTEM_HEALTH_AUDIT.md`.

| Rank | Gap | Evidence label | Why highest priority |
|---|---|---|---|
| 1 | **TN-01** — tenant RLS predicates use caller-settable GUCs; trusted ledger authoritative for only 4 policies | CONFIRMED STATIC; DATABASE/RUNTIME UNVERIFIED | Cross-tenant read/write at the DB layer for any SQL-capable principal; directly parallels C&D's "rules exist but privileged path bypasses them" class |
| 2 | **DB-001/TN-04/DB-012** — `scripts/enable_rls.sql` would add `USING (true)` policies exposing all users and cached idempotency responses; tests inspect only the migration file | CONFIRMED STATIC | Operational action can dismantle isolation; no test detects it |
| 3 | **QA-002/QA-001** — 49 RLS/context tests skip-gated; all tests coupled to an unavailable disposable DB; CI does not enable flags | CONFIRMED STATIC | No executed evidence for the controls in ranks 1–2 |
| 4 | **API-001/FE-02** — anonymous v1 booking returns full patient PII; PII-safe v2 exists but unused | CONFIRMED STATIC; RUNTIME UNVERIFIED | Unauthenticated privacy disclosure, same class as C&D MT-002/MT-013 |
| 5 | **AZ-01** — anonymous routes use broad runtime credential; zero-grant public role unused | CONFIRMED STATIC; DATABASE UNVERIFIED | Larger blast radius for any public-path bug |
| 6 | **BIL-001/BIL-002** — refunds unlocked, non-idempotent, uncapped | CONFIRMED STATIC; RUNTIME UNVERIFIED | Financial integrity under concurrency |
| 7 | **BE-002/BE-015/AU-07/FE-21** — plaintext token file sink, known demo platform-admin password, demo credentials in login UI | CONFIRMED STATIC | Direct account-takeover material; same class as C&D MT-005/MT-016 |
| 8 | **BE-003/BE-008/AU-02** — rate limiting bypassable, production-only, in-memory, auth limiter unbound | CONFIRMED STATIC; RUNTIME UNVERIFIED | Brute force and abuse exposure |
| 9 | **AU-01** — email verification never enforced | CONFIRMED STATIC | Identity assurance gap; C&D positive control exists |
| 10 | **API-003/BE-001** — `/ready` always 503; worker always aborts | CONFIRMED STATIC | Operational controls non-functional; no delivery |

---

## 12. Owner Decisions Required

No decision was made by this audit. The following require explicit owner authorization before any implementation:

1. **D-1:** approve or reject the trusted-getter policy cutover for all tenant tables, including role-aware patient/doctor predicates (ADAPT-1, TN-01).
2. **D-2:** decide FORCE ROW LEVEL SECURITY and owner-bypass risk acceptance (TN-03; currently deferred by the project).
3. **D-3:** approve retirement or replacement of `backend/scripts/enable_rls.sql` as the sole RLS authority (DB-001/TN-04).
4. **D-4:** approve public-credential cutover (A1.2) and its deployment prerequisites (AZ-01).
5. **D-5:** approve reconciliation of ledger-context identity semantics for staff membership operations (TN-02, ADAPT-3).
6. **D-6:** approve a single minimized public booking contract and deprecation path for v1 (ADOPT-2).
7. **D-7:** approve email-verification policy including exceptions for staff accounts and legacy users (ADOPT-3).
8. **D-8:** approve a secret-handling standard, real email provider selection and removal of demo credentials from non-local environments (ADOPT-4).
9. **D-9:** approve mandatory, executed two-tenant negative tests and fail-on-skip CI policy (ADOPT-1).
10. **D-10:** approve refund/gateway scope: idempotency and locking now versus full PSP integration later (BIL-001/002/005).
11. **D-11:** approve abuse-control design (stable client identity, shared-state limiter, auth-specific limits) (ADAPT-6).
12. **D-12:** approve the background-job identity model (per-tenant context versus explicitly scoped system principal) (ADAPT-8).

---

## 13. Recommended Verification Roadmap

All items are **proposals** and must remain read-only until separately authorized.

1. **V-1 — Catalog truth (DATABASE UNVERIFIED → resolved):** on a designated disposable database, read-only inspection of `pg_class` flags, `pg_policies`, `pg_roles`, `pg_auth_members`, `information_schema.role_table_grants` and `alembic_version`; compare against migration intent. No changes.
2. **V-2 — Trusted-context proof (RUNTIME UNVERIFIED → resolved):** execute a two-tenant negative suite with real fixtures that asserts zero rows for the wrong tenant across patients, appointments, invoices, payments, queue, notifications and audit; repeat with a deliberately removed filter to prove the test fails.
3. **V-3 — GUC forgery check:** with explicit authorization on a disposable DB, attempt caller-set GUC access and record whether tenant policies ignore it; this must not be attempted on any shared or production database.
4. **V-4 — Context lifecycle:** execute pool-reuse and transaction/savepoint tests asserting cleanup and replay; verify no stale context survives `rollback`.
5. **V-5 — Public boundary:** capture actual response bodies from v1 and v2 public booking and verify which fields are returned; confirm which credential the anonymous dependency uses.
6. **V-6 — Money integrity:** authorized concurrency test with two simultaneous full refunds on disposable data; assert cumulative refunds never exceed the payment.
7. **V-7 — Delivery path:** authorized worker tick with a stub provider; assert no plaintext token is written to any durable path.
8. **V-8 — Abuse controls:** authorized HTTP test asserting limiting by stable identity, `429` with `Retry-After`, and no bypass via arbitrary headers.
9. **V-9 — Deployment headers/secrets:** in a deployed test environment, inspect response headers (CSP, Referrer-Policy, HSTS), image contents and secret injection without reading secret values.
10. **V-10 — CI truth:** make CI run on the promoted revision with required env flags and mandatory tests; verify lint/format gates and migration prerequisites before any release decision.

Ordering principle: **V-1 and V-2 before any code change**, because they determine whether the gap is real in the deployed catalog and whether the test suite can detect regressions.

---

## 14. Limitations and Confidence Assessment

| Area | Confidence | Basis / limitation |
|---|---|---|
| Chalk & Duster audit accuracy | High for inspected findings | Full report read; all 4 Critical and opened High findings independently confirmed as static; several sub-files and all runtime/deployment state **NOT INSPECTED** |
| ClinicFlow implementation state (static) | High | Direct source/migration/test/CI reads independently re-derived; no reliance on design docs as proof |
| ClinicFlow deployed database state | None | **DATABASE UNVERIFIED** — no catalog query; policy/grant/role counts unknown |
| ClinicFlow runtime behavior | None | **RUNTIME UNVERIFIED** — no HTTP, worker, test, payment or email execution |
| Cross-tenant exploitability | Low (static possibility only) | TN-01 is statically confirmed; exploitation requires SQL-capable access, not demonstrated |
| Chalk & Duster claims not re-opened | Moderate | Reliance on the independent audit report for findings whose sub-files were not opened; explicitly labelled |
| Secret values | No inspection | Credential/secret/key/token values deliberately excluded; only structure and non-secret logic reviewed |
| Git state comparison | High for CF, N/A for A | CF read-only Git commands; Project A has no Git metadata, so a 1,356-file inventory snapshot was used |
| Report completeness | Moderate-high | Both repositories' relevant security surfaces inspected; out-of-repo schedulers/workers/proxy/deployment environments outside scope |

No test, build, lint, migration or database command was executed in this comparison. Any pass/fail numbers quoted from existing reports are historical claims, not results of this work.

---

## 15. Final Conclusion

### 15.1 Which Chalk & Duster lessons genuinely apply to ClinicFlow?

The transferable lessons are architectural disciplines, not Firestore artifacts: (1) an isolation control must be authoritative at the data layer and independent of application state; (2) tenant identity must be derived from verified identity and immutable to the subject; (3) role checks are not ownership checks; (4) security-sensitive fields need strict allow-lists and dedicated change endpoints; (5) authentication artifacts and PII must never be exposed on unauthenticated surfaces; (6) secrets must not be persisted, printed or echoed in plaintext; (7) security middleware and rate limiters must be demonstrably on the request path with stable identity keys; (8) background work must carry verified tenant context; (9) tests must be executed, two-tenant negative and mutation-sensitive; (10) email verification and revocation must be enforced, not recorded.

### 15.2 Which are already covered by ClinicFlow's existing architecture?

Strict JWT validation, proof-bound request context with nonce/TTL/PID binding, Argon2 hashing and constant-time unknown-user handling, refresh rotation with reuse detection, restricted runtime role with `NOBYPASSRLS`, hardened definer role with pinned `search_path` and revoked `PUBLIC`, N7 revocations, guard-trigger principal gating, dedicated no-fallback credentials, service-layer object scoping, payment locking and transaction-scoped idempotency, outbox encryption, log redaction, and startup fail-closed validation — all **CONFIRMED STATIC**, with runtime/database verification explicitly outstanding (§9).

### 15.3 Which require adaptation rather than direct adoption?

Tenant-policy authority (trusted ledger cutover), public-credential wiring, staff-membership authorization semantics after context switch, session/token lifecycle extensions, CSRF/abuse-control design for a bearer-token API, deployment fail-closed configuration, and background-job identity. Each must be implemented in ClinicFlow's PostgreSQL/definer/ledger model; copying Chalk & Duster's Firebase or Express mechanisms would weaken it (§7).

### 15.4 Which recommendations should be rejected?

Importing Firestore rules; replacing RLS with application-only filters; trusting caller-supplied tenant identifiers; relying on role checks alone for object ownership; copying platform-role bypass patterns; copying plaintext credential, MFA-secret or `VITE_*` provider-key handling (§8).

### 15.5 What are ClinicFlow's most important remaining security gaps?

TN-01 (tenant RLS authority), the stale permissive `enable_rls.sql`, the absence of executed isolation evidence (49 skip-gated tests), anonymous v1 PII exposure, public routes on the broad runtime credential, unlocked/non-idempotent refunds, plaintext token persistence and demo privileged credentials, ineffective rate limiting, unenforced email verification, and non-functional readiness/worker paths (§11).

### 15.6 What should be independently verified before any implementation decision?

The deployed database catalog (policies, flags, grants, roles, head), the actual behavior of tenant isolation over HTTP and SQL with two real tenants, whether removing a tenant filter makes the tests fail, which credential and response contract public routes actually use, refund concurrency behavior, delivery-path plaintext handling, abuse-control behavior, and production header/secret configuration (§13). Until V-1 and V-2 are complete, any decision about TN-01 remediation rests on static evidence only.

### 15.7 Final statement

ClinicFlow does not need Chalk & Duster's architecture. It needs its own architecture **finished and proven**. The Chalk & Duster audit is valuable as a catalogue of failure modes and as a reminder that a control which is present in source but absent from the runtime path provides no assurance. That is precisely the question ClinicFlow must now answer for its tenant RLS policies.

**No source code, configuration, test, migration, dependency, database, service or deployment was modified. No commit or deployment occurred. This report is the only new file created.**

---

## 16. Final read-only verification of project state

| Check | Result |
|---|---|
| ClinicFlow Git working tree after inspection | **UNCHANGED.** `git status --porcelain` output is byte-identical to the initial 170-line snapshot (`…\Temp\opencode\crossproj_cf_initial_status.txt`); `git log -1` still `6bb269f…`. Note: Git collapses the entirely-untracked `docs/audits/` directory into a single `?? docs/audits/` entry, so file-level confirmation was performed separately with `git status --porcelain -- <path>` and directory enumeration. |
| Chalk & Duster file inventory after inspection | **UNCHANGED.** The 1,356-file path/size/timestamp inventory is identical to `crossproj_cd_initial_inventory.txt` (Compare-Object: no differences). Project A has no Git metadata, so this inventory is the change-detection basis. |
| Git changes staged/committed | **None** — no Git write command was executed; `git ls-files` confirms the report is untracked, not staged |
| New files in ClinicFlow `docs/audits/` | **Exactly one:** `CROSS_PROJECT_SECURITY_COMPARISON_CHALK_AND_DUSTER_TO_CLINICFLOW.md` (66,065 bytes). The pre-existing `CLINICFLOW_COMPLETE_SYSTEM_HEALTH_AUDIT.md` was not modified. |
| New files in Chalk & Duster | **None** |
| Report structure | All 15 required sections plus the verification section are present; no implementation code, SQL patch, migration script or modified configuration is included |
