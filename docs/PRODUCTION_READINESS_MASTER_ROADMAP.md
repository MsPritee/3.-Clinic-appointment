# ClinicFlow — Production Readiness Master Roadmap

**Document:** Consolidated production-readiness roadmap (security + authorization + interface + interaction + modularity + operations)
**Status:** Planning baseline — not an implementation authorization
**Date:** 2026-11-25
**Repository:** `CA v1` (branch `main`)
**Primary inputs:**
- `docs/security/CLINICFLOW_OVERALL_PROJECT_STATUS_AND_READINESS_AUDIT.md` (2026-11-14)
- `ClinicFlow_Evolution_Blueprint.md` (2026-11-18)
- `CLINICFLOW_PRODUCT_VISION_PRICING_AND_FUTURE_ROADMAP.md` (2026-11-18)
- Source inspection of `backend/` and `frontend/` (2026-11-25)

> **Boundary statement.** This document plans work. It does not authorize database changes, migrations, commits, pushes, deployments, secret changes, or production traffic. Every phase requires its own explicit approval and evidence.

---

## 0. How to read this roadmap

- **Status labels** are reused from the security audit: `VERIFIED COMPLETE`, `DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED`, `PARTIALLY COMPLETE`, `IN PROGRESS`, `BLOCKED`, `DEFERRED`, `NOT STARTED`, `REQUIRES REVIEW`.
- **Gates** are hard stops: no phase may begin until its entry gate is passed and recorded.
- **Evidence rule**: a document, a design, or a green historical test run is not evidence that a control exists today. Source + migration text + recorded execution evidence are required.
- **Sequencing rule**: security/authorization (Track A–H of the security audit) is on the critical path. No production launch, no real patient traffic, and no paid onboarding until Gate B (security approved) and Gate F (launch approved) are recorded.

---

## 1. Executive summary

### 1.1 Verdict
**ClinicFlow is not production-ready.** It is a real, working multi-tenant clinic system with substantial security work landed, but the account-takeover trust boundary (N7) is still open in shipped code, Phase 1 identity work is design-only and unreviewed, G2 (tenant isolation on real PostgreSQL) is `PARTIAL` and unevaluated, the worker/outbox is unsafe, auth lifecycle is incomplete, and the frontend has no automated test coverage, no accessibility audit, no i18n, and no production deployment path beyond a development docker-compose with hard-coded secrets.

### 1.2 Top blockers (cross-cutting)
| # | Blocker | Area | Severity |
|---|---|---|---|
| 1 | N7 open: forged identity GUC + runtime F2/F7/F8 + runtime `SELECT auth_sessions` | Security | Critical |
| 2 | Phase 1 design (0.9J) not independently reviewed; 0.9C `NOT READY` stands | Security | Critical |
| 3 | G2 unclosable: 20 criteria unevaluated; OD-5 blocks live evidence; 0 FORCE RLS | Security/DB | Critical |
| 4 | Worker/outbox unsafe: no context/claims; raw token in `body`; activation disabled | Backend/Async | High |
| 5 | Auth lifecycle incomplete: reset direct session UPDATE; `auth_tokens` DML; registration/reset/verify blocked | Auth | High |
| 6 | Frontend has no test suite, no a11y audit, no i18n, no error-tracking, no perf budget | Frontend | High |
| 7 | CI uses a single superuser-style role; role/grant regressions can pass; skips allowed | CI/CD | High |
| 8 | docker-compose ships dev credentials + placeholder secret; no production deployment manifest | Deploy | High |
| 9 | No observability: no structured metrics/tracing/alerting; dev mail only | Ops | Medium |
| 10 | Modularity gaps: services mix DB/HTTP concerns; no repository layer; frontend pages are large monoliths | Architecture | Medium |

### 1.3 What is genuinely strong (do not regress)
- Restricted runtime role, RLS on 26 tables, split membership policies, users security-column trigger, dedicated platform/auth credentials, 12 privileged definer functions, request-scoped context replay, idempotency + concurrency tests, startup secret guard, Argon2 password hashing, HttpOnly/Secure/SameSite refresh cookie, TanStack Query data layer, React Hook Form + Zod validation, role-aware routing.

---

## 2. Current state snapshot (evidence-based)

### 2.1 Backend
- FastAPI + SQLAlchemy 2.0 + Alembic; Python 3.13; PostgreSQL target (SQLite for local dev).
- 13 API routers (`app/api/v1/*` + `v2/public.py`); ~291 static test functions across 27 modules; last recorded full run 297 passed / 49 skipped / 1 xfailed (2026-11-07).
- Migration head (source-verified chain): `d2e4f7a1b903`; tracker stale at `d9c2e4b17f60`.
- Security programme: Stages 1–4a `VERIFIED COMPLETE`; 4b/4c `PARTIALLY COMPLETE`; Stage 5 `DEFERRED` (FORCE RLS).
- SR-02 Phase 0 (0A–0.7) `VERIFIED COMPLETE`; Phase 0.8/0.9 design-only; Phase 1 `NOT STARTED`.

### 2.2 Frontend
- React 18.3 + TS 5.6 + Vite 5.4 + Tailwind 3.4; React Router 6; TanStack Query 5; RHF + Zod; Recharts; Lucide.
- 16 page components (9 app + 5 auth + 1 platform + 2 public); 3 layout components; small UI library.
- No test runner configured (no Vitest/Jest/Playwright/Cypress in package.json); no Storybook; no i18n library; no a11y tooling; no error monitoring (Sentry etc.).
- ESLint strict (`--max-warnings 0`) + `tsc -b` build gate exist and are good.

### 2.3 CI/CD
- GitHub Actions: backend (ruff + format + migrations + pytest + coverage), frontend (eslint + tsc + build), security-scan (Trivy fs).
- Gaps: single superuser DB role; no role-separated DB; skips not prohibited; no evidence archival; no frontend tests; no E2E; no perf/a11y; no deploy job.

### 2.4 Deployment
- `docker-compose.yml` (dev only): hard-coded `clinicflow`/`clinicflow` creds, placeholder `SECRET_KEY`, `ENVIRONMENT: development`, `COOKIE_SECURE: false`, no frontend service, no reverse proxy, no TLS, no healthcheck on api.
- Backend `Dockerfile` exists; frontend has no container definition.
- No Kubernetes/Helm/Terraform; no IaC at all.

---

## 3. Production definition and gates

### 3.1 Release gates (from evolution blueprint, retained)
- **Gate A — Existing workflow stable**: critical defects closed; payment states correct; manual patient/reception/doctor journeys pass.
- **Gate B — Security approved**: tenant isolation, RLS, authorization, public API abuse tests pass; no unresolved critical/high risks silently accepted.
- **Gate C — Branded website model approved**: ≥2 demo clinics; branding/tenant resolution correct; booking/tracking clinic-branded; no cross-tenant leakage.
- **Gate D — Operational modules accepted**: queue, billing, reports, reception workflows have test evidence.
- **Gate E — Future automation approved**: job processing, notification, consent, provider costs, failure handling reviewed.
- **Gate F — Production launch approved**: security, deployment, monitoring, backup, recovery, performance, support tested; owner explicitly approves.

### 3.2 Security gate G2 (20 criteria, from 0.8C §11)
Migration head / policy count / RLS & forced counts (G2-01–03); roles/grants/memberships/no PUBLIC (G2-04); proof validation/no GUC fallback (G2-05–06); N3/N4/N7 forgery negatives (G2-07–09); cross-tenant/patient/revocation/pool/concurrency (G2-10–14); error mapping/no leakage/restricted runtime (G2-15–16); HTTP suite/CI/evidence retention (G2-17–19); patient residual decision (G2-20). **All currently `NOT RUN`.**

### 3.3 Definition of "production level" (acceptance)
A release is production-level only when: (a) Gates A–F and G2 recorded as passed with evidence; (b) no Critical/High open defects; (c) observability + backup/DR + runbooks in place; (d) security review/pen-test completed; (e) performance targets met under load; (f) accessibility audit passed; (g) owner signs launch.

---

## 4. Readiness pillars, current state, and gap list

### Pillar 1 — Security & authorization
**State:** `PARTIALLY COMPLETE` / `BLOCKED` (see security audit §4, §8).
**Gaps:** N7 open; Phase 1 unreviewed/unimplemented; G2 blocked; worker/outbox unsafe; auth lifecycle incomplete (U3, B3, B4); patient policy clinic-wide (O10 pending); no FORCE RLS; CI role separation absent.
**Roadmap:** Security audit Roadmap tracks A–H (§9 of that doc) are authoritative and are incorporated here as **Phase 1–4 of this roadmap**. Do not duplicate; track against them.

### Pillar 2 — Backend architecture & modularity
**State:** `PARTIALLY COMPLETE`.
**Observations:**
- Services are flat modules under `app/services/` (~16 files); acceptable for a modular monolith, but boundaries are implicit.
- `services/auth.py` mixes credential lookup, session lifecycle, token DML, email tasks — hard to test in isolation.
- No repository/DAO layer; SQLAlchemy queries scattered in services and API routers.
- `api/v1/*.py` routers contain business logic in some paths (inspect `public.py`, `billing.py`).
- Shared cross-cutting concerns (tenancy, idempotency, audit) are services, not middleware/decorators consistently.
**Gaps:** implicit module contracts; no documented public/internal API boundary; no dependency-injection container beyond FastAPI deps; large service files.
**Actions:**
- P2-A: Document module boundaries (reuse blueprint §8 table) as code-level contracts: each module owns a package `app/modules/<name>/{api,service,repo,schemas,models}`.
- P2-B: Introduce repository layer for hot paths (appointments, billing, patients) to separate query from business logic.
- P2-C: Move tenant-context resolution and authorization checks to a single dependency (`get_clinic_context`) reused by all routers; remove ad-hoc checks.
- P2-D: Split `services/auth.py` into `auth/credentials.py`, `auth/sessions.py`, `auth/tokens.py`, `auth/registration.py`.
- P2-E: Add `ARCHITECTURE.md` + `MODULE_BOUNDARIES.md` to `docs/`.

### Pillar 3 — Data layer & persistence
**State:** `PARTIALLY COMPLETE` (migrations exist; RLS heavy; no seed versioning for non-demo).
**Gaps:** SQLite/Postgres dual-target (risk of dialect drift); no migration rollback rehearsal; no backup/restore drill; no data-retention policy; dev seed command `--reset` destructive; no read replicas; no connection pooling config documented (pgbouncer).
**Actions:**
- P3-A: Remove SQLite from production path; document Postgres-only for non-dev; keep SQLite only for unit tests behind a flag.
- P3-B: Add migration rollback rehearsal in CI (upgrade → downgrade → upgrade) on disposable DB.
- P3-C: Add automated backup (pg_dump) + restore drill documented and tested quarterly.
- P3-D: Define retention/deletion policy for patients, appointments, audit, outbox; implement soft-delete + purge jobs.
- P3-E: Add DB-level constraints audit (FKs, unique, check) review; document in `DATA_MODEL.md`.
- P3-F: Confirm pooling mode (transaction vs session) for Phase 1 (O5 condition).

### Pillar 4 — API design & versioning
**State:** `PARTIALLY COMPLETE`.
**Observations:** v1/v2 split exists (`api/v2/public.py`); idempotency present; error envelope `{error:{...}}` consistent.
**Gaps:** no OpenAPI contract tests; no API versioning/deprecation policy; no rate-limit headers; no request-id/correlation propagation to client; no pagination standard documented; no webhook signature verification (payment) end-to-end; no API changelog.
**Actions:**
- P4-A: Publish OpenAPI spec; add contract tests (schemathesis/dredd) in CI.
- P4-B: Standardize pagination (`limit`/`offset` or cursor) + `Link` headers; document.
- P4-C: Add `X-Request-Id` / correlation id to responses and logs.
- P4-D: Define versioning policy (URL path, deprecation window, sunset headers).
- P4-E: Payment webhook: implement + test signature verification, idempotency, replay protection.
- P4-F: Public API abuse protection: per-endpoint rate limits, request size limits, CAPTCHA hook (optional), enumeration protection.

### Pillar 5 — Frontend interface (UI/UX)
**State:** `PARTIALLY COMPLETE` (functional, responsive-ish, Tailwind).
**Observations:** pages are large (Appointments/Billing/Settings likely 500+ lines); no design system beyond `components/ui`; no Storybook; no theming/branding tokens beyond Tailwind; no skeleton states in some views; tables likely not responsive on mobile.
**Gaps:** no component library documentation; no design tokens; no empty/error/loading state consistency; no mobile-first review; no dark mode (optional); no print styles for receipts.
**Actions:**
- P5-A: Extract a design-token layer (colors, spacing, typography) in Tailwind config + CSS variables; document.
- P5-B: Build a small component library in `components/ui` (Button, Input, Select, Modal, Table, EmptyState, Skeleton, Toast) with variants; add Storybook (optional) or at least a `/dev` route.
- P5-C: Audit every page for loading/empty/error states; standardize with shared components.
- P5-D: Mobile UX pass: responsive tables → cards, touch targets ≥44px, bottom nav on small screens, modal full-screen on mobile.
- P5-E: Print stylesheet for receipts/invoices.
- P5-F: UX copy review: consistent terminology, helpful validation messages, confirmation dialogs for destructive actions.

### Pillar 6 — Frontend interaction & state
**State:** `PARTIALLY COMPLETE`.
**Observations:** TanStack Query used; access token in memory (good); refresh single-flight (good); no optimistic updates consistency; no global error boundary beyond `AppErrorBoundary`; no retry/backoff policy; no offline handling; forms use RHF+Zod.
**Gaps:** no request cancellation on unmount (some); no mutation error rollback; no toast dedup; no session-expired UX beyond handler; no telemetry.
**Actions:**
- P6-A: Add global mutation error handling + toast; standardize `onError`.
- P6-B: Add request cancellation (`AbortController`) in queries where appropriate.
- P6-C: Define loading-state policy (skeleton vs spinner) and implement.
- P6-D: Add optimistic updates for queue actions with rollback.
- P6-E: Add idle-timeout / session-expired modal with redirect preservation.
- P6-F: Add offline detection banner.

### Pillar 7 — Accessibility (a11y)
**State:** `NOT STARTED` (no evidence).
**Gaps:** no keyboard navigation audit; no screen-reader labels; no focus management in modals; no color-contrast check; no skip link; no `aria-live` for queue updates; forms may lack associated labels.
**Actions:**
- P7-A: Run axe-core automated scan on all routes; fix violations.
- P7-B: Keyboard-only walkthrough of critical flows (login, booking, queue, billing).
- P7-C: Add focus trap + restore in modals; `aria-live` regions for dynamic queue/status.
- P7-D: Color-contrast audit against WCAG 2.1 AA; adjust Tailwind palette.
- P7-E: Add skip-to-content link; semantic landmarks; proper heading hierarchy.
- P7-F: Document accessibility statement + manual test checklist.

### Pillar 8 — Performance
**State:** `NOT STARTED` (no budgets).
**Gaps:** no bundle size budget; no code-splitting beyond route-level (Vite default); no image optimization; no caching strategy for public clinic config; no Lighthouse CI; no DB query profiling; no N+1 detection.
**Actions:**
- P8-A: Add Lighthouse CI in frontend pipeline with thresholds (LCP <2.5s, CLS <0.1, TBT <200ms).
- P8-B: Route-level code splitting (already via lazy? check); add `React.lazy` for heavy pages (Reports, Settings).
- P8-C: Add bundle analyzer + size budget in CI.
- P8-D: Backend: add query profiling (SQLAlchemy echo in dev), N+1 detection via `nplusone` or manual review of hot endpoints.
- P8-E: Add caching headers for public clinic config (ETag/Cache-Control) with tenant-aware keys.
- P8-F: Load test booking/availability endpoints (k6) with defined targets (e.g., 50 RPS, p95 <500ms).

### Pillar 9 — Testing & quality
**State:** `PARTIALLY COMPLETE` (backend strong historically; frontend none).
**Gaps:** frontend unit/component/E2E absent; backend tests not run in this audit; no mutation testing; no contract tests; no visual regression; no a11y tests.
**Actions:**
- P9-A: Add Vitest + React Testing Library to frontend; test auth-context, api client, form validation, key components.
- P9-B: Add Playwright E2E for critical journeys: login, booking, queue call/start/done, billing payment, reports render.
- P9-C: Add visual regression (Playwright screenshots) for key pages.
- P9-D: Backend: re-run full suite on disposable role-separated DB; record results; prohibit skips/xfails in CI.
- P9-E: Add property-based tests for slot generation/conflict detection.
- P9-F: Add mutation testing (mutmut) for security-critical modules (optional, later).

### Pillar 10 — CI/CD & release engineering
**State:** `PARTIALLY COMPLETE`.
**Gaps:** role-separated DB; skip prohibition; evidence archival; frontend tests; E2E; deploy stage; secret scanning; SAST; DAST; dependency review.
**Actions:**
- P10-A: CI uses role-separated disposable DB (clinicflow_rls_runtime etc.) with seed; run migrations as migrator role.
- P10-B: Add `--no-skip` / fail on xfail for security tests; track skipped count.
- P10-C: Add secret scanning (gitleaks) + dependency review (Dependabot/Renovate) + SAST (CodeQL/semgrep).
- P10-D: Add frontend test + E2E jobs.
- P10-E: Add release workflow: build images, push to registry, deploy to staging, smoke tests, manual prod approval.
- P10-F: Add evidence archival step (catalog snapshots, test reports) as CI artifacts.

### Pillar 11 — Observability & operations
**State:** `NOT STARTED`.
**Gaps:** no structured metrics; no tracing; no alerting; no centralized logs; dev mail only; no health/readiness depth; no SLOs.
**Actions:**
- P11-A: Structured JSON logging with correlation id (already `correlation.py`); ship to aggregator (Loki/ELK/CloudWatch).
- P11-B: Add Prometheus metrics endpoint (request latency, error rate, DB pool, queue depth) + Grafana dashboards.
- P11-C: Add OpenTelemetry tracing (FastAPI + SQLAlchemy + httpx).
- P11-D: Deepen `/health` and `/ready` (DB connectivity, migrations head, worker heartbeat).
- P11-E: Define SLOs (availability 99.5%, p95 latency, error rate) + alerting rules.
- P11-F: Email provider integration (replace dev mail) + delivery tracking.
- P11-G: Runbooks for incidents (DB down, auth outage, payment webhook failure).

### Pillar 12 — Security operations
**State:** `PARTIALLY COMPLETE`.
**Gaps:** CSP disabled in dev with no prod enforcement path documented beyond README; secrets in docker-compose; no secret manager; no rotation procedure; no WAF; no DDoS protection; no pen test.
**Actions:**
- P12-A: Enable strict CSP in production (reverse proxy or Vite env) per README §CSP; test with no console errors.
- P12-B: Move secrets to a secret manager (Vault/SM/Key Vault); remove from compose; use env injection.
- P12-C: Document secret rotation procedure (SECRET_KEY, DB creds, provider keys).
- P12-D: Add HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy headers.
- P12-E: Dependency vulnerability scanning in CI (already Trivy) + automated PRs.
- P12-F: Schedule external pen test before launch; remediate findings.
- P12-G: Add WAF/CDN (Cloudflare) in front of public endpoints.

### Pillar 13 — Deployment & infrastructure
**State:** `NOT STARTED` (dev compose only).
**Gaps:** no prod compose/k8s; no TLS termination; no frontend container; no blue/green or rollback; no DB migration strategy for zero-downtime; no env parity.
**Actions:**
- P13-A: Create `docker-compose.prod.yml` (or Helm chart) with api, web, db, reverse proxy (nginx/caddy) with TLS.
- P13-B: Frontend container (nginx serving built assets) with SPA fallback.
- P13-C: Zero-downtime migration strategy (expand/contract, backward-compatible migrations).
- P13-D: Backup automation + restore drill + documented RTO/RPO.
- P13-E: Staging environment mirroring prod (for E2E + pen test).
- P13-F: Rollback procedure documented and rehearsed.

### Pillar 14 — Documentation & governance
**State:** `PARTIALLY COMPLETE` (extensive security docs; product docs; gaps in module/API/data docs).
**Gaps:** no current architecture doc verified against source; no API contract doc; no data model doc; no runbooks; no onboarding guide; no contribution guide; tracker stale.
**Actions:**
- P14-A: Reconcile tracker (migration head, date, Phase 1 status, policy count) after review.
- P14-B: Create `CURRENT_ARCHITECTURE.md`, `API_CONTRACTS.md`, `DATA_MODEL.md`, `MODULE_BOUNDARIES.md`.
- P14-C: Add `CONTRIBUTING.md`, `SECURITY.md` (vuln reporting), `RUNBOOK.md`.
- P14-D: Keep docs in sync via PR checklist.

### Pillar 15 — Privacy & compliance
**State:** `NOT STARTED`.
**Gaps:** no privacy policy; no consent management; no data export/deletion (right to be forgotten); no retention schedule; no DPA; no audit of PII in logs; Indian data protection (DPDP Act) considerations.
**Actions:**
- P15-A: PII inventory (what is collected, where stored, who accesses).
- P15-B: Redact PII from logs (extend `redaction.py`); verify no OTPs/tokens/secrets logged.
- P15-C: Implement data export + deletion workflows for patients (admin-gated, audited).
- P15-D: Retention schedule + automated purge (with legal review).
- P15-E: Consent capture for notifications; respect preferences.
- P15-F: Publish privacy policy + terms; cookie consent if applicable.
- P15-G: Legal review for DPDP Act / healthcare data handling.

---

## 5. Phased roadmap

### Phase 0 — Baseline & stabilization (NOW)
**Classification:** Current work; immediate priority.
**Entry:** none. **Exit:** Gate A.
**Deliverables:**
- Reconcile repo state; preserve dirty work; record `CURRENT_IMPLEMENTATION_BASELINE.md`.
- Fix reported appointment defects (back nav, payment method display, Book Another Visit, mobile validation, online payment verification, cash confirmation, receipt generation, branding, tracking assessment).
- State lifecycle review (appointment/payment/queue/consultation).
- Manual E2E test pass with evidence.
- Disposable test DB functional (resolve 8 setup errors).
**Effort:** 10–20 person-days.

### Phase 1 — Security & tenant isolation completion (MANDATORY GATE)
**Classification:** Current work; mandatory.
**Entry:** Phase 0 exit + Track A (independent 0.9J review) + Track B (owner decisions) + Track C (G2 baseline).
**Exit:** Gate B + G2 passed.
**Sub-phases (from security audit Roadmap A–H):**
1. A: Independent re-review of 0.9J.
2. B: Owner decision closure (O10/O12, OD-5, OD-16, ANCHOR-1–7, remaining OD).
3. C: G2 evidence baseline on disposable role-separated DB; reconcile 29 vs 30.
4. D: Phase 1 Slice 1 — context store migration.
5. E: Phase 1 Slice 2 — trusted application context (ver=2, sid/ctx, platform/public bootstrap, replay, log hygiene).
6. F: Phase 1 Slice 3 — verification (AC/N/P/N7 matrix).
7. G: Phase 1 Slice 4 + G2 evaluation (cutover, revoke runtime SELECT, move F2/F7/F8/F9).
8. H: Post-Phase-1 hardening (Stage 5 FORCE RLS, Phase 2 role-aware policies, outbox/worker, B3/B4/U3).
**Effort:** ~33–84 person-days (security audit §11).

### Phase 2 — Independent clinic-branded website platform
**Classification:** Current strategic evolution.
**Entry:** Gate B passed. **Exit:** Gate C.
**Deliverables:** reusable website frontend; domain/tenant resolution; public clinic config; branded booking frontend; secure tracking; multi-clinic proof (≥2 clinics).
**Effort:** 20–40 person-days.

### Phase 3 — Core operational module completion
**Classification:** Later phase.
**Entry:** Gate C. **Exit:** Gate D.
**Deliverables:** booking (reschedule/cancel/holds/holidays), reception (master calendar, search), doctor (schedule, availability), queue (token, ordering, privacy), billing (online verification, cash, receipts, reconciliation, audit), reports (appointment/doctor/payment/ops), clinic settings (hours, holidays, services, policies, branding).
**Effort:** 30–60 person-days.

### Phase 4 — Background jobs & event processing
**Classification:** Later phase.
**Entry:** Gate D + outbox remediation (AF-14/AF-15 closed). **Exit:** worker activated with evidence.
**Deliverables:** durable job queue, outbox, retries, idempotent handlers, dead-letter, monitoring; least-privileged worker role; context/claims in worker.
**Effort:** 15–30 person-days.

### Phase 5 — Notification controller & subscriptions
**Classification:** Future (Premium tier).
**Entry:** Phase 4 + commercial decisions. **Exit:** Gate E.
**Deliverables:** central notification controller; channel adapters (dashboard, web, email, push, SMS, WhatsApp); consent/preferences/quotas; plan entitlements; subscription lifecycle; audited overrides.
**Effort:** 40–80 person-days.

### Phase 6 — Production operations, scale & launch
**Classification:** Final gate.
**Entry:** Gates A–E + G2 passed. **Exit:** Gate F.
**Deliverables:** Pillars 5–15 actions completed (UI polish, a11y, perf, testing, CI/CD, observability, secops, deployment, docs, privacy); pen test; load test; backup/DR drill; runbooks; owner sign-off.
**Effort:** 30–60 person-days.

**Total estimated to launch-ready:** ~180–370 person-days (excluding decision latency and external procurement). Decision/review latency is the dominant calendar risk.

---

## 6. Work-package dependency map

```
Phase 0 (baseline) ──► Phase 1.A (review) ──► Phase 1.B (decisions) ──► Phase 1.C (G2 baseline)
                                                                          │
                                                                          ▼
                                                              Phase 1.D (slice 1) ──► 1.E ──► 1.F ──► 1.G (G2)
                                                                                                              │
                                                                                                              ▼
Phase 2 (branded sites) ◄──────────────────────────────────────────────────────────────────────────────────────┘
   │
   ├──► Phase 3 (ops modules)
   │       │
   │       └──► Phase 4 (jobs/outbox) ──► Phase 5 (notifications/subs)
   │
   └──► Pillar 5-15 hardening (parallel, gated by Gate B for secops/prod)
                                                                          │
                                                                          ▼
                                                              Phase 6 (launch) ──► Gate F
```

Cross-cutting pillars (5–15) can progress in parallel with Phases 0–3 for non-security items (UI, a11y, perf, docs), but production deployment (Pillar 13) and secops (Pillar 12) require Gate B.

---

## 7. Effort summary (person-days)

| Phase / Workstream | Optimistic | Likely | Pessimistic |
|---|---:|---:|---:|
| Phase 0 baseline & stabilization | 10 | 15 | 20 |
| Phase 1 security (A–H) | 33 | 54 | 84 |
| Phase 2 branded website platform | 20 | 30 | 40 |
| Phase 3 ops module completion | 30 | 45 | 60 |
| Phase 4 jobs & outbox | 15 | 22 | 30 |
| Phase 5 notifications & subscriptions | 40 | 60 | 80 |
| Pillar 5 UI/UX polish | 10 | 15 | 20 |
| Pillar 6 interaction/state | 5 | 8 | 12 |
| Pillar 7 accessibility | 8 | 12 | 18 |
| Pillar 8 performance | 8 | 12 | 18 |
| Pillar 9 testing (frontend + E2E) | 12 | 18 | 25 |
| Pillar 10 CI/CD | 8 | 12 | 18 |
| Pillar 11 observability | 10 | 15 | 22 |
| Pillar 12 security ops | 8 | 12 | 18 |
| Pillar 13 deployment/infra | 10 | 15 | 22 |
| Pillar 14 documentation | 5 | 8 | 12 |
| Pillar 15 privacy/compliance | 8 | 12 | 18 |
| **Total to launch-ready** | **~240** | **~375** | **~535** |

---

## 8. Risk register

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | N7 exploited before fix (account takeover) | Medium | Critical | Block prod traffic; prioritize Phase 1; do not onboard real patients |
| R2 | Review/decision latency stalls programme | High | High | Single next action = independent 0.9J review; owner decision register |
| R3 | Phase 1 design flaw discovered during implementation | Medium | High | Adversarial review; slice-by-slice gates; rollback rehearsal |
| R4 | RLS bypass via table owner (no FORCE RLS) | Low (needs DB access) | Critical | Stage 5 FORCE RLS; least-privilege roles; pen test |
| R5 | Frontend ships without tests → regressions | High | Medium | Pillar 9 before launch; E2E on critical flows |
| R6 | Secret leakage via compose/env | Medium | High | Secret manager; gitleaks; remove defaults |
| R7 | Payment webhook spoofing | Medium | Critical | Signature verification + idempotency tests (P4-E) |
| R8 | Cross-tenant data leak via pool context | Medium | Critical | Phase 1 context proof; pool tests (G2-13) |
| R9 | Worker processes raw token from outbox | High if activated | Critical | Keep worker disabled; fix AF-14/AF-15 first |
| R10 | Scope creep into automation before stabilization | High | Medium | Enforce scope boundaries (product vision §2); gates |
| R11 | Single-region / no DR | Medium | High | Backups + restore drill; staging |
| R12 | Accessibility lawsuit / exclusion | Medium | Medium | Pillar 7; WCAG 2.1 AA target |
| R13 | Performance cliff under load | Medium | Medium | Pillar 8; load tests before launch |
| R14 | Documentation drift | High | Low | P14-D PR checklist; tracker reconciliation |

---

## 9. Definition of done (production launch)

All of the following must be recorded with evidence:

1. Gates A, B, C, D, E, F passed and signed by owner.
2. G2 (all 20 criteria) passed on a live, role-separated PostgreSQL with evidence pack.
3. N7 closed in code + tests; runtime `SELECT auth_sessions` revoked; F2/F7/F8/F9 moved to `clinicflow_auth`.
4. Worker activated only after AF-14/AF-15 closed and least-privileged role in place.
5. Auth lifecycle complete: registration/reset/verify working; no direct `auth_sessions` DML in app code; `auth_tokens` DML off runtime.
6. Frontend: Vitest unit + Playwright E2E green on critical flows; axe-core 0 serious violations; Lighthouse thresholds met.
7. CI: role-separated DB; no skips/xfails on security tests; SAST/secret scan/dependency review green.
8. Observability: structured logs + metrics + tracing + alerting live; SLOs defined.
9. Deployment: prod compose/k8s + TLS + frontend container + backup automation + restore drill passed + rollback rehearsed.
10. Security ops: CSP enforced; secrets in manager; rotation documented; pen test completed with findings remediated.
11. Privacy: PII inventory; redaction verified; export/deletion workflows; privacy policy published.
12. Documentation: architecture/API/data/runbooks current; tracker reconciled.
13. Owner explicit launch approval recorded.

---

## 9.5 Milestone schedule (relative weeks, from kickoff)

Assumes a small team (1–2 engineers + 1 reviewer + owner) and that Phase 1.A (independent review) starts in week 1. Decision latency is the dominant calendar risk; treat dates as planning, not commitments.

| Week | Milestone | Gate / Evidence |
|---:|---|---|
| 1 | Independent re-review of 0.9J commissioned & completed; Phase 0 baseline doc drafted | Track A verdict |
| 2 | Owner decision record (O10, O12, OD-5, OD-16, ANCHOR-1–7); G2 baseline captured on disposable DB; 29-vs-30 reconciled | Tracks B + C |
| 3–4 | Phase 0 stabilization: defect fixes, manual E2E, disposable DB green; frontend test harness (Vitest) added | Gate A |
| 5–6 | Phase 1 Slice 1 (context store) migration + round-trip + catalog tests | — |
| 7–9 | Phase 1 Slice 2 (trusted context, ver=2, platform/public bootstrap, replay, log hygiene) | — |
| 10–12 | Phase 1 Slice 3 (AC/N/P/N7 matrix) + evidence retention | — |
| 13 | Phase 1 Slice 4 cutover + G2 evaluation | **Gate B + G2** |
| 14–15 | Stage 5 (FORCE RLS) + outbox/worker remediation (AF-14/AF-15) + auth completion (B3/B4/U3) | — |
| 16–19 | Phase 2 branded website platform (≥2 demo clinics, secure tracking) | **Gate C** |
| 20–26 | Phase 3 ops module completion (booking/billing/queue/reports/settings) | **Gate D** |
| 27–30 | Phase 4 jobs/outbox activated; Phase 5 notification controller (if commercially approved) | **Gate E** |
| 31–36 | Phase 6 launch hardening: UI polish, a11y, perf, E2E, observability, secops, deployment, privacy, pen test | **Gate F** |

## 9.6 Task ID convention & tracking

Every work item is tracked with an ID of the form `CF-<pillar>-<phase>-<nn>` (e.g., `CF-SEC-1-01`, `CF-FE-0-03`, `CF-CI-1-02`). Suggested fields per task: `ID`, `Pillar`, `Phase`, `Title`, `Depends on`, `Effort (days)`, `Owner`, `Status`, `Evidence link`.

Status flow: `NOT STARTED → IN PROGRESS → IN REVIEW → DONE (evidence recorded)` or `BLOCKED (reason)`.

Track in a single board (GitHub Projects or a markdown table in `docs/PROGRESS.md`). Update status only when evidence is recorded — never on "code written."

## 9.7 Phase 0 — executable task list (start here)

| ID | Pillar | Task | Depends on | Effort | Output |
|---|---|---|---|---:|---|
| CF-BASE-0-01 | Docs | Create `CURRENT_IMPLEMENTATION_BASELINE.md` (modules, APIs, schema, tests, defects) | — | 2 | `docs/CURRENT_IMPLEMENTATION_BASELINE.md` |
| CF-BASE-0-02 | Docs | Reconcile `CLINICFLOW_STATUS.md` (head, date, Phase 1 status, policy count) | Track A/B | 1 | updated tracker |
| CF-BASE-0-03 | Testing | Fix 8 disposable-DB setup errors; document test DB provisioning | — | 2 | green `pytest` collection |
| CF-BASE-0-04 | Testing | Re-run full backend suite on role-separated disposable DB; record results | CF-BASE-0-03 | 1 | evidence report |
| CF-BASE-0-05 | QA | Manual E2E plan + execution for patient/reception/doctor journeys | CF-BASE-0-01 | 3 | `MANUAL_E2E_TEST_PLAN.md` |
| CF-APP-0-01 | Backend | Fix back-navigation to correct clinic website experience | CF-BASE-0-01 | 1 | code + test |
| CF-APP-0-02 | Backend | Fix payment-method display and cash-confirmation flow | CF-BASE-0-01 | 2 | code + test |
| CF-APP-0-03 | Frontend | Fix "Book Another Visit" journey | CF-BASE-0-01 | 1 | code + test |
| CF-APP-0-04 | Frontend | Mobile-number validation UX | CF-BASE-0-01 | 1 | code + test |
| CF-APP-0-05 | Backend | Online-payment server-side verification (if supported) | CF-BASE-0-01 | 3 | code + webhook test |
| CF-APP-0-06 | Backend | Cash receipt follows authorized confirmation | CF-APP-0-02 | 1 | code + test |
| CF-APP-0-07 | Frontend | Clinic branding on patient booking/tracking | CF-BASE-0-01 | 2 | code + visual check |
| CF-FE-0-01 | Frontend | Add Vitest + React Testing Library; first tests (auth-context, api client) | — | 2 | `frontend/vitest.config.ts` |
| CF-FE-0-02 | Frontend | Add Playwright E2E skeleton for login + booking | CF-FE-0-01 | 3 | `frontend/e2e/` |
| CF-CI-0-01 | CI/CD | Frontend test + type-check jobs already present; add unit test step | CF-FE-0-01 | 1 | `.github/workflows/ci.yml` |
| CF-DOC-0-01 | Docs | Create `MODULE_BOUNDARIES.md` from blueprint §8 | CF-BASE-0-01 | 1 | `docs/MODULE_BOUNDARIES.md` |

## 9.8 Phase 1 (security) — executable task list (gated)

| ID | Task | Depends on | Effort | Output |
|---|---|---|---|---|
| CF-SEC-1-A | Independent re-review of 0.9J (adversarial) | — | 4 | dated verdict |
| CF-SEC-1-B | Owner decision record (O10, O12, OD-5, OD-16, ANCHOR-1–7, remaining OD) | CF-SEC-1-A | 5 | signed record |
| CF-SEC-1-C | G2 evidence baseline on disposable role-separated DB; reconcile 29 vs 30 | CF-SEC-1-B | 5 | evidence pack |
| CF-SEC-1-D1 | Slice 1: context-store migration (`app_private`, `auth_session_context`, setters/sweep) | CF-SEC-1-C | 8 | migration + tests |
| CF-SEC-1-D2 | Slice 2: trusted application context (ver=2, sid/ctx, bootstrap, replay, log hygiene) | CF-SEC-1-D1 | 12 | code + grep gate |
| CF-SEC-1-D3 | Slice 3: AC/N/P/N7 verification matrix | CF-SEC-1-D2 | 14 | evidence pack |
| CF-SEC-1-D4 | Slice 4: cutover, revoke runtime SELECT, move F2/F7/F8/F9, smoke, G2 evaluation | CF-SEC-1-D3 | 6 | cutover record + G2 |
| CF-SEC-1-H1 | Stage 5: FORCE RLS + role de-privileging | CF-SEC-1-D4 | 7 | migration + analysis |
| CF-SEC-1-H2 | Outbox/worker remediation (AF-14/AF-15) | CF-SEC-1-D4 | 10 | schema + role + tests |
| CF-SEC-1-H3 | Auth completion (B3/B4/U3): registration/reset/verify, no direct session DML | CF-SEC-1-D4 | 10 | tests + code |

## 9.9 Progress tracking

Create `docs/PROGRESS.md` as the single source of truth for task status. Template:

```
| ID | Status | Owner | Started | Done | Evidence |
|---|---|---|---|---|---|
| CF-BASE-0-01 | NOT STARTED | — | — | — | — |
```

Update only with recorded evidence. A task is `DONE` only when its exit evidence exists and is linked.

## 10. Immediate next actions (ordered)

1. **Commission independent re-review of `SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md`** against 0.9I/0.9H/0.9C and F9/F10. (Only authorized next action per security audit.)
2. Owner closes O10, O12, OD-5, OD-16, ANCHOR-1–7 and remaining OD items with a dated, attributable record.
3. Capture G2 evidence baseline on disposable role-separated DB; reconcile 29 vs 30 policy count.
4. Reconcile `CLINICFLOW_STATUS.md` (migration head, date, Phase 1 status, policy count) after review — not during.
5. Start Phase 0 baseline work in parallel where it does not touch security-critical paths (repo baseline doc, defect list, manual E2E plan).
6. Set up frontend test harness (Vitest + RTL) and add first tests (auth-context, api client) — independent of security gate.
7. Add Lighthouse CI + bundle size budget to frontend pipeline.
8. Replace dev mail with a real provider in staging only after Gate B.

> **Stop condition:** This roadmap does not authorize any implementation. Each item above requires its own approval and evidence. The next actor is the independent reviewer, then the owner.

---

## 11. References

- `docs/security/CLINICFLOW_OVERALL_PROJECT_STATUS_AND_READINESS_AUDIT.md`
- `docs/security/STAGE4_SECURITY_REMEDIATION.md`
- `docs/security/SR02_PHASE0_SLICE_0_08C.md` (G2 matrix)
- `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md`
- `ClinicFlow_Evolution_Blueprint.md`
- `CLINICFLOW_PRODUCT_VISION_PRICING_AND_FUTURE_ROADMAP.md`
- `docs/PHASE1_SECURITY_FOUNDATION.md`
- `docs/testing/CLINICFLOW_MANUAL_TESTING_HANDBOOK.md`
- `README.md` (CSP section)
- `.github/workflows/ci.yml`
- `docker-compose.yml`

---

**End of roadmap.** This document is a planning baseline. It must be updated as evidence is recorded; claims must never be upgraded without the corresponding evidence.