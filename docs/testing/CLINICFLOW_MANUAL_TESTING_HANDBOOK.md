# ClinicFlow — Manual Testing Handbook

**UI · Functional · Security · Tenant Isolation**

| Field | Value |
|---|---|
| Document ID | CF-MTH-001 |
| Version | 1.0 |
| Date | 2026-11-01 |
| Status | **DRAFT — NOT EXECUTED** |
| Audience | Manual QA, reviewers, release approvers, onboarding engineers |
| System under test | ClinicFlow (FastAPI + React multi-tenant clinic SaaS demo) |
| Repository root | `CA v1` (workspace root) |
| Execution state | **No test in this handbook has been run.** Every `Actual` value is `NOT RUN`. |

> **Read this first.**
> This handbook is a *plan*. It was written by inspecting source code, migrations, tests, and
> existing project documentation. It is **not** a test report, **not** evidence of correctness,
> and **not** a production approval. Any statement about behaviour is a *prediction derived from
> code reading* unless it is explicitly labelled as a historical test result. Historical results
> belong to earlier runs and **must be re-verified** before they are trusted.

---

## Table of contents

| Section | Title | Purpose |
|---|---|---|
| [A](#section-a) | How to use this handbook | Status vocabulary, evidence rules, test anatomy |
| [B](#section-b) | System under test | Architecture, routes, roles, database topology |
| [C](#section-c) | Environment and synthetic test data | Safe setup, disposable DB, accounts, data matrix |
| [D](#section-d) | Risk register, known defects, historical baseline | What can go wrong and what is already known |
| [E](#section-e) | Authentication and session management | Login, refresh, logout, reset, verification |
| [F](#section-f) | Authorization and role-based access | HTTP-level RBAC matrix |
| [G](#section-g) | Application-level tenant isolation | Cross-tenant behaviour through the API/UI |
| [H](#section-h) | Database-level isolation and RLS security | Direct SQL, forged GUCs, catalog inspection |
| [I](#section-i) | Public directory and anonymous booking | Unauthenticated surfaces |
| [J](#section-j) | Appointments and scheduling | Diary, booking, reschedule, cancel, status |
| [K](#section-k) | Queue management | Check-in and queue transitions |
| [L](#section-l) | Patients and records | Create, search, detail, history, PII |
| [M](#section-m) | Billing, payments, and refunds | Invoice, payment, refund integrity |
| [N](#section-n) | Reports and analytics | Overview, revenue, utilization |
| [O](#section-o) | Clinic settings, staff, catalog, schedules | Admin configuration surfaces |
| [P](#section-p) | Platform administration | Cross-tenant platform console |
| [Q](#section-q) | Notifications, outbox, and worker | Delivery, token exposure, worker visibility |
| [R](#section-r) | UI/UX, accessibility, responsiveness, resilience | Non-functional manual checks |
| [S](#section-s) | Release gate, templates, and sign-off | Tracker, defect template, checklists, stop rules |

---

<a id="section-a"></a>
## Section A — How to use this handbook

### A.1 Scope

In scope:

- Manual UI testing of every route in `frontend/src/App.tsx`.
- Functional/API testing of every route in `backend/app/api/v1/*.py`.
- Role-based access control (RBAC) at the HTTP layer and the UI layer.
- Application-level tenant isolation and database-level Row Level Security (RLS).
- Direct-SQL negative tests **only** against the disposable database on `127.0.0.1:55432`.
- Security-relevant configuration, logging, notification, and worker behaviour.
- Accessibility, responsiveness, error handling, and basic performance perception.

Out of scope for this handbook:

- Load/soak testing, penetration-test tooling, fuzzing, dependency CVE scanning.
- Cloud infrastructure, CI/CD pipelines, DNS, TLS termination.
- Payment-gateway integration (none exists — see K-13).
- Legal/compliance certification (HIPAA/GDPR/DPDP). The handbook records evidence only.

### A.2 Mandatory rules for the tester

1. **Never run this plan against a real, shared, staging, or production database.**
   All database work is restricted to the disposable cluster published on
   `127.0.0.1:55432` (container `clinicflow-rls-test`). Never use host port `5432`.
2. **Never paste secrets into this document, tickets, chat, screenshots, or recordings.**
   That includes passwords, JWT signing secrets, access/refresh tokens, reset tokens,
   verification tokens, cookies, and connection strings containing passwords.
3. **Never record real patient data.** Use only synthetic patients created for testing.
4. **Never modify application code, migrations, roles, grants, or policies** to make a test pass.
   A test that requires a code change is a `FAIL` plus a defect, not an edit.
5. **Never run destructive SQL** (`DROP`, `TRUNCATE`, `DELETE` without a transaction,
   `ALTER ROLE`, `GRANT`, `REVOKE`, `alembic downgrade`) outside the disposable database,
   and never at all as part of this plan unless a step explicitly says so and wraps it in a
   transaction that is rolled back.
6. **Do not run `pytest` as part of executing this manual plan** unless you have read
   Section C.3. The test harness **drops and recreates** the disposable database.
7. **Capture evidence for every executed test**, including passes. A pass without evidence is
   `NOT VERIFIED`.
8. **Stop immediately** on any `FAIL — SECURITY BLOCKER` (Section H.2) and escalate.

### A.3 Status vocabulary (use exactly these words)

| Status | Meaning |
|---|---|
| `NOT RUN` | Planned but not executed. This is the default for every test in this document. |
| `PASS` | Executed; observed behaviour matched the expected result; evidence attached. |
| `FAIL` | Executed; observed behaviour differed from the expected result; defect raised. |
| `BLOCKED` | Could not be executed because a dependency, environment, or prerequisite was unavailable. State exactly what blocked it. |
| `NOT VERIFIED` | Partially executed, or executed without sufficient evidence. Never use as a synonym for `PASS`. |
| `NOT APPLICABLE` | The feature or path does not exist in this build. State what exists instead. |
| `NOT IMPLEMENTED` | A required capability is absent from the codebase. Use in the *expected result* or notes, not as a substitute for `FAIL` where a requirement exists. |
| `FAIL — SECURITY BLOCKER` | A confirmed cross-tenant read/write, privilege escalation, or authentication bypass. Halts release. |

### A.4 Severity scale

| Severity | Definition | Examples |
|---|---|---|
| **Blocker** | Cross-tenant access, auth bypass, destructive data loss, secret exposure. | Forged GUC reads another clinic's patients. |
| **Critical** | Privilege escalation within a tenant, payment/refund manipulation, account takeover. | Receptionist changes clinic settings via API. |
| **High** | Sensitive data exposure to an authorised-but-wrong role, audit loss, booking corruption. | Doctor can read all patients in clinic (may be intended — verify policy). |
| **Medium** | Incorrect but non-sensitive behaviour, broken workflow, misleading UI. | Wrong "View public page" link. |
| **Low** | Cosmetic, copy, minor layout, non-blocking UX. | Label truncation. |

### A.5 Anatomy of a test case

Every test has the same set of fields. **ID** and **Title** are carried by the heading; the
remaining 15 are rows in the table. All fields are mandatory; write `n/a` only when the field
genuinely does not apply, and say why in *Notes*.

| Field | What to write |
|---|---|
| **ID** | Stable identifier, never reused: `CF-<SECTION>-<NNN>`. |
| **Module** | Product area (Authentication, Appointments, …). |
| **Feature** | Specific capability. |
| **Title** | One line, action-oriented. |
| **Risk** | Risk ID from Section D (`R-01`…). |
| **Type** | Positive / Negative / Boundary / Security / Isolation / UI / Regression. |
| **Preconditions** | Required state before step 1. |
| **Role / account** | Exact role and clinic. Reference seeded accounts by role, never by password. |
| **Synthetic data** | IDs/names created for the test. No real people. |
| **Steps** | Numbered, reproducible, with exact route/API and inputs. |
| **Expected result** | Observable, checkable outcome including status code and key fields. |
| **Actual result** | `NOT RUN` until executed, then quote the observation. |
| **Status** | One of A.3. |
| **Evidence** | Screenshot name, HAR, response body, SQL output, log excerpt. |
| **Severity if failed** | From A.4. |
| **Route / API / policy** | Frontend route, HTTP method+path, table/policy/function. |
| **Notes / retest** | Caveats, code references, retest trigger. |

### A.6 Evidence naming convention

```
<date>_<test-id>_<short-slug>_<env>.<ext>
2026-11-01_CF-H-007_forged-clinic-guc_disposable.png
```

Store evidence outside the repository unless your team has an approved evidence store.
Never commit tokens, cookies, or patient data to git.

### A.7 What "expected result" means here

Expected results were derived from source reading on 2026-11-01. Where the code is ambiguous,
the test says so and asks the tester to record the observed behaviour rather than guess.
Two expectations are deliberately *negative*:

- Tests that assert a security property **should** fail today if the known blocker is still
  present (Section D, K-01/K-02). Such a failure is a finding, not a test-authoring error.
- Tests for capabilities that do not exist (CSV export, payment gateway) expect
  `NOT IMPLEMENTED`, not a fabricated success.

---

<a id="section-b"></a>
## Section B — System under test

### B.1 Components

| Component | Technology | Location | Default address |
|---|---|---|---|
| Frontend | React 18.3.1, TypeScript, Vite 5.4.10, TanStack Query, Tailwind | `frontend/` | `http://localhost:5173` |
| Backend API | Python 3.13, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic | `backend/` | `http://localhost:8000` |
| Database (compose) | PostgreSQL 17 Alpine | `docker-compose.yml` service `db` | host `5433` → container `5432`, DB `clinicflow` |
| Disposable test DB | PostgreSQL 16, container `clinicflow-rls-test` | local Docker | host `127.0.0.1:55432` → container `5432` |
| Worker | Python process, advisory-lock loop | `backend/app/worker.py` | no port |
| Email sender | Console/File sender (dev) | `backend/app/tasks/email.py` | no port |

> The compose database on host port `5433` is **not** the disposable test database. The
> disposable cluster on `127.0.0.1:55432` is the only permitted target for destructive or
> direct-SQL testing.

### B.2 Frontend routes (from `frontend/src/App.tsx`)

| Route | Page | Access |
|---|---|---|
| `/` | Clinic directory (public) | Anonymous |
| `/c/:slug` | Public clinic booking (3 steps) | Anonymous |
| `/login` | Login | Anonymous |
| `/register` | Register | Anonymous |
| `/forgot-password` | Forgot password | Anonymous |
| `/reset-password` | Reset password (token in query) | Anonymous |
| `/verify-email` | Verify email (token in query) | Anonymous |
| `/app` | Dashboard | Any authenticated clinic member |
| `/app/appointments` | Appointments diary | Any authenticated clinic member |
| `/app/queue` | Queue | `clinic_admin`, `receptionist`, `doctor` |
| `/app/patients` | Patients | `clinic_admin`, `receptionist`, `doctor` |
| `/app/billing` | Billing | `clinic_admin`, `receptionist` |
| `/app/reports` | Reports | `clinic_admin`, `receptionist` |
| `/app/settings` | Settings | `clinic_admin` |
| `/platform` | Platform console | Platform admin only |
| `*` | Not found | Anyone |

Notes:

- Route guards are client-side only (`RequireRole` in `App.tsx`). **They are not a security
  boundary.** Every guarded route must also be tested at the API layer (Section F).
- `/clinic/:slug` is **not** a route. The platform console links to it (K-09).

### B.3 API surface (prefix `/api/v1`)

Health:

| Method | Path | Auth |
|---|---|---|
| GET | `/health` | None |
| GET | `/ready` | None |

Authentication:

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/register` | 201, returns auth response |
| POST | `/auth/login` | Sets refresh cookie |
| POST | `/auth/refresh` | Trusted-origin dependency; rotates refresh token |
| POST | `/auth/logout` | Trusted-origin dependency |
| GET | `/auth/me` | Bearer token |
| POST | `/auth/forgot-password` | Always generic message |
| POST | `/auth/reset-password` | Token + new password |
| POST | `/auth/verify-email` | Token |
| POST | `/auth/resend-verification` | Bearer token |

Public (unauthenticated, anonymous DB session):

| Method | Path | Notes |
|---|---|---|
| GET | `/public/clinics` | Directory of active clinics |
| GET | `/public/clinics/{slug}` | Public profile |
| GET | `/public/clinics/{slug}/availability` | Slots |
| POST | `/public/clinics/{slug}/book` | 201; accepts idempotency key |

Tenant-scoped (all under `/clinics/{clinic_id}`):

| Area | Endpoints |
|---|---|
| Clinic | `GET ""`, `PATCH ""`, `GET/PUT /settings`, `GET/POST /branches`, `GET /memberships`, `POST /staff`, `PATCH /memberships/{membership_id}` |
| Catalog | `GET/POST /services`, `PATCH /services/{id}`, `GET/POST /doctors`, `PATCH/DELETE /doctors/{id}`, `GET/POST /patients`, `GET/PATCH /patients/{id}`, `GET/POST /schedules`, `DELETE /schedules/{id}`, `GET/POST /schedule-exceptions`, `DELETE /schedule-exceptions/{id}` |
| Availability | `GET /availability?doctor_id=&service_id=&from_date=` |
| Appointments | `GET/POST /appointments`, `POST /appointments/walk-in`, `GET /appointments/{id}`, `POST /appointments/{id}/reschedule`, `POST /appointments/{id}/cancel`, `POST /appointments/{id}/status/{action}`, `GET /patients/{id}/appointments` |
| Queue | `GET /queue?day=&doctor_id=`, `POST /queue/{entry_id}/{action}` |
| Billing | `GET /invoices/{id}`, `POST /invoices/{id}/payments`, `POST /payments/{id}/refunds`, `GET /payments` |
| Reports | `GET /reports/overview`, `/reports/appointments`, `/reports/revenue`, `/reports/utilization` |

Platform:

| Method | Path | Notes |
|---|---|---|
| GET | `/platform/clinics` | `app.platform_clinic_overview()` |
| GET | `/platform/stats` | `app.platform_stats()` |
| PATCH | `/platform/clinics/{clinic_id}/status` | `app.platform_set_clinic_status()` |

### B.4 Roles

| Role | Where defined | Meaning |
|---|---|---|
| `clinic_admin` | `clinic_memberships.role` | Full control of one clinic |
| `receptionist` | `clinic_memberships.role` | Front desk: bookings, queue, billing, reports, patients |
| `doctor` | `clinic_memberships.role` | Clinical: own appointments, queue, patient records |
| `patient` | `clinic_memberships.role` | Own appointments only |
| Platform admin | `platform_admins` table | Cross-tenant operator; **not** a clinic role |

There is **no anonymous account role**. Public endpoints use an anonymous database session and
`SECURITY DEFINER` helper functions.

### B.5 Database topology (disposable cluster)

| Object | Value |
|---|---|
| Container | `clinicflow-rls-test` (PostgreSQL 16) |
| Host mapping | `127.0.0.1:55432 → 5432/tcp` |
| Databases | `clinicflow_rls_test`, `clinicflow_rls_pytest`, `clinicflow_rls_fresh` |
| Admin/migration role | `clinicflow_test_admin` (SUPERUSER — test cluster only) |
| Runtime login role | `clinicflow_rls_runtime` (LOGIN, member of `clinicflow_app`) |
| Application role | `clinicflow_app` (NOLOGIN; owns grants, subject to RLS) |
| Definer role | `clinicflow_definer` (NOLOGIN, BYPASSRLS; owns `SECURITY DEFINER` functions) |
| RLS tables | 26 tenant tables, 30 policies (per migration `ec102d445fbc`) |

Migration chain (confirmed from `backend/alembic/versions/`):

```
a39c3680c0c7 (initial)
  -> a6fc060e752a (RLS + restricted role)
  -> ec102d445fbc (26 tables / 30 policies)
  -> b4e7c2a91d38 (self-escalation hardening, membership split, users guard)
  -> d9c2e4b17f60 (Stage 4a definer functions F1–F15, revokes R1–R8)
  -> b1d4f6a90c72 (SR-02 Phase 0.4: NOCREATEROLE / NOCREATEDB)  <-- current head
```

### B.6 Data flow that matters for isolation

1. Browser sends `Authorization: Bearer <access token>` (kept in memory by the SPA).
2. Refresh token lives in an HttpOnly cookie named `clinicflow_refresh`, scoped to path
   `/api/v1/auth`.
3. API resolves identity **only** from the verified access token (`get_token_identity`).
4. Clinic membership is resolved from the URL `clinic_id` **and** the token identity.
5. A request-scoped DB session sets `app.current_user_id` and `app.current_clinic_id` GUCs.
6. RLS policies compare row `clinic_id` to `app.current_clinic_id()`.
7. Platform endpoints call `SECURITY DEFINER` functions owned by `clinicflow_definer`.

The critical weakness to test: step 5 sets ordinary, caller-settable GUCs. A direct SQL caller
can set them too. See K-01/K-02.

---

<a id="section-c"></a>
## Section C — Environment and synthetic test data

### C.1 Prerequisites

- Docker Desktop running (for the disposable database).
- Node.js 22 and npm (frontend).
- Python 3.13 with the backend virtual environment (`.venv`).
- A REST client (curl/Postman/Insomnia) and a browser with DevTools.
- `psql` client (optional but required for Section H command-line work).

### C.2 Safe start-up sequence

> **Warning:** these commands start services. They do not modify code or schema. Do not run
> `alembic upgrade` against any database other than the disposable cluster.

```powershell
# 1. Confirm the disposable database is running and mapped correctly.
docker ps --filter "name=clinicflow-rls-test" --format "table {{.Names}}\t{{.Ports}}\t{{.Status}}"
# Expected: 127.0.0.1:55432->5432/tcp

# 2. Start the compose stack (database on 5433, API on 8000).
docker compose up -d db api

# 3. Frontend.
cd frontend
npm install
npm run dev
# Expected: http://localhost:5173
```

Backend-only local run (if not using the compose API container):

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Do not print or copy the contents of `.env` into evidence. If a startup error mentions
`SECRET_KEY`, record only the error class and the fact that the guard fired — never the value.

### C.3 Disposable database rules (read before any DB test)

`backend/tests/conftest.py` contains an **autouse** fixture that drops and recreates the
`clinicflow_rls_test` database before the suite. It also validates that the host is
`127.0.0.1`/`localhost`, the port is `55432`, and the database name starts with
`clinicflow_rls`.

Therefore:

- **Never** point `TEST_DATABASE_URL` or `DATABASE_URL` at `5432`, `5433`, a shared host, or a
  database whose name does not start with `clinicflow_rls`.
- **Never** run the pytest suite to "check" a manual test. It will wipe the disposable database.
- Do not run `pytest` during handbook execution unless the team explicitly schedules a
  separate automated run.

Connection strings must come from environment variables. Do not hard-code or reproduce
credentials from `conftest.py`, `.env`, or seed output.

```powershell
# Read-only identity check (no writes). Uses your own environment variable.
psql $env:TEST_DATABASE_URL -c "select current_user, current_database(), inet_server_port();"
```

### C.4 Synthetic clinics and accounts

Use the two seeded demo clinics. Never use real clinics or real people.

| Alias | Clinic | Slug | Timezone | Currency | Seed reference |
|---|---|---|---|---|---|
| **SUN** | Sunrise Family Clinic | `sunrise` | `Asia/Kolkata` | `INR` | `backend/app/cli.py` seed function |
| **LAK** | Lakeside Multispecialty | `lakeside` | `Asia/Dubai` | `AED` | `backend/app/cli.py` seed function |

Seeded account matrix (identify accounts by role + clinic; the login page exposes demo emails
in its demo-account buttons, and the seed function is the source of truth):

| Alias | Clinic | Role | Purpose |
|---|---|---|---|
| SUN-ADMIN | Sunrise | `clinic_admin` | Full Sunrise control |
| SUN-RECEP | Sunrise | `receptionist` | Front desk |
| SUN-DOC | Sunrise | `doctor` | Clinical |
| SUN-PAT | Sunrise | `patient` | Patient portal |
| LAK-ADMIN | Lakeside | `clinic_admin` | Full Lakeside control |
| LAK-RECEP | Lakeside | `receptionist` | Front desk |
| LAK-DOC | Lakeside | `doctor` | Clinical |
| LAK-PAT | Lakeside | `patient` | Patient portal |
| PLATFORM | — | platform admin | Cross-tenant console |

**Password handling:** the demo password is supplied by configuration
(`settings.demo_password` / `DEMO_PASSWORD`). Obtain it from your environment, never from this
document, never from a ticket, never from a screenshot. If you do not have it, ask the
environment owner — do not guess or brute force.

Create additional test accounts only through the product's own flows (register / staff invite)
inside the disposable environment.

### C.5 Synthetic data set to create once, reuse everywhere

Create this data through the UI/API as the appropriate role. Record IDs in your private test
log (not in this document).

| Ref | Clinic | Object | Value |
|---|---|---|---|
| SUN-P1 | Sunrise | Patient | `Test Patient Alpha` (synthetic phone/email) |
| SUN-P2 | Sunrise | Patient | `Test Patient Beta` |
| LAK-P1 | Lakeside | Patient | `Test Patient Gamma` |
| SUN-A1 | Sunrise | Appointment | Alpha with SUN-DOC, future date, General Consultation |
| SUN-A2 | Sunrise | Appointment | Beta, future date |
| LAK-A1 | Lakeside | Appointment | Gamma with LAK-DOC |
| SUN-INV1 | Sunrise | Invoice | Unpaid invoice from SUN-A1 |
| SUN-PAY1 | Sunrise | Payment | Partial cash payment on SUN-INV1 |
| LAK-INV1 | Lakeside | Invoice | Unpaid invoice from LAK-A1 |

Rules:

- Use names containing `TEST` so they are obviously synthetic.
- Use reserved documentation phone ranges (e.g. `+91 90000 00001`) and `example.test` emails.
- Never enter a real medical history, real diagnosis, or real contact details.
- Delete synthetic data only through the product's deactivation/soft-delete paths, never with
  raw `DELETE` outside a rolled-back transaction.

### C.6 Browser profiles

Use separate browser profiles (or one normal + one private window) per role so refresh cookies
do not collide. Label them: `SUN-ADMIN`, `SUN-RECEP`, `SUN-DOC`, `SUN-PAT`, `LAK-ADMIN`,
`PLATFORM`, `ANON`.

### C.7 Environment variables that affect test validity

| Variable | Effect | Testing implication |
|---|---|---|
| `ENVIRONMENT` | `development` / `staging` / `production` | Rate limiting and secret guard are production-like only. |
| `SECRET_KEY` | JWT signing | Production-like startup rejects placeholders. Never print it. |
| `COOKIE_SECURE` | Refresh cookie `Secure` flag | Must be `true` behind HTTPS. |
| `COOKIE_SAMESITE` | Refresh cookie SameSite | Must be `lax` or `strict`. |
| `FRONTEND_ORIGINS` | CORS + trusted-origin checks | Wrong value breaks login/logout/refresh. |
| `DATABASE_URL` | Runtime DSN | Must use the restricted runtime role. |
| `DATABASE_MIGRATION_URL` | Alembic/seed DSN | Must not be used by request paths. |
| `DEMO_PASSWORD` | Seed password | Never record. |

### C.8 Stop conditions before you start

Do not begin execution if any of these is true:

- The only database available is on port `5432` or `5433` and is not disposable.
- You cannot obtain a test account without using a real person's credentials.
- The environment contains real patient data.
- You are unable to capture evidence.
- The team has not approved direct-SQL testing on `127.0.0.1:55432`.

---

<a id="section-d"></a>
## Section D — Risk register, known defects, historical baseline

### D.1 Risk register

| ID | Risk | Impact | Likelihood | Severity |
|---|---|---|---|---|
| R-01 | Cross-tenant data exposure through API | Confidentiality breach | Medium | Blocker |
| R-02 | Forged DB session context (GUC spoofing) | Full tenant bypass | High (known) | Blocker |
| R-03 | Privilege escalation / self-elevation | Unauthorised admin | Medium | Critical |
| R-04 | Authentication or session bypass | Account takeover | Medium | Critical |
| R-05 | Authorization bypass via direct API call | Wrong-role data access | Medium | Critical |
| R-06 | PII/token leakage in logs, email, errors | Confidentiality breach | Medium | High |
| R-07 | Double booking / race condition | Operational harm | Medium | High |
| R-08 | Billing or refund manipulation | Financial loss | Medium | High |
| R-09 | Notification outbox failure / stuck mail | Lost communications | High (known) | High |
| R-10 | Platform admin abuse or accidental cross-tenant action | Multi-tenant harm | Low | High |
| R-11 | Public booking spam / enumeration | Abuse | Medium | Medium |
| R-12 | Destructive database operation by tester | Data loss | Low | High |
| R-13 | Availability/performance degradation | User impact | Medium | Medium |
| R-14 | Accessibility failure | Exclusion | Medium | Medium |
| R-15 | Deployment misconfiguration (secret, cookie, CORS) | Security exposure | Medium | High |
| R-16 | Audit trail gaps | Non-repudiation loss | Medium | Medium |
| R-17 | Timezone/currency errors | Wrong appointments/money | Medium | Medium |
| R-18 | Print/export data leakage | Confidentiality breach | Low | Medium |
| R-19 | Rate-limit bypass | Abuse | Medium | Medium |
| R-20 | Secret/dependency hygiene | Security exposure | Medium | High |

### D.2 Known defects and open security items (K-register)

These are recorded from the repository's own documents and code. They are **not fixed by this
handbook**. Re-verify each during execution.

| ID | Item | Current documented state | Severity | Source |
|---|---|---|---|---|
| **K-01** | **Forged platform GUC.** `app.current_user_id` is an ordinary caller-settable GUC. A runtime SQL caller can set it to a platform admin's ID, then `app.is_platform_admin()` returns true and `app.assert_platform_admin()` passes. | **OPEN — SECURITY BLOCKER.** G2 gate remains `PARTIAL`. | Blocker | `docs/security/STAGE4B_READINESS_REVIEW.md` |
| **K-02** | **Forged clinic GUC.** A runtime SQL caller can set `app.current_clinic_id` to another clinic and read its rows (e.g. Lakeside patients visible to a Sunrise identity). | **OPEN — SECURITY BLOCKER.** | Blocker | same |
| **K-03** | **`FORCE ROW LEVEL SECURITY` is not applied.** Table owners (and superusers) bypass RLS. | Open; deferred to Stage 5. | High | `docs/security/STAGE4_SECURITY_REMEDIATION.md` |
| **K-04** | **R9–R13 deferred.** Per-grant privilege reduction on auth/identity tables not implemented. | Deferred, unchanged. | High | same |
| **K-05** | **R14 deferred and `audit_isolation` coupled.** The audit policy reads `platform_admins` directly and its `WITH CHECK` lacks a null-clinic guard, so audit writes without clinic context can fail or be over-permissive. | Open. | High | same |
| **K-06** | **Outbox/worker gaps.** Raw auth tokens remain in `notification_outbox.body` (and old rows in `dedupe_key`). No expiry gate, claim, scrub, or sweep. Worker uses a plain session and cannot see clinic-scoped rows, so it sends 0 rows. | Open; B3 partially remediated. | High | `docs/security/STAGE4B_READINESS_REVIEW.md` |
| **K-07** | **Auth email flows unverified/blocked under RLS.** Register, forgot-password, reset-password, verify-email, resend-verification are reported non-functional under RLS (no user/token visibility, null-clinic outbox insert). | Needs end-to-end verification. | High | same |
| **K-08** | **Anonymous booking idempotency.** Fixed in application code to `clinic:<clinic-id>` scope + hashed `booking:` key; public booking still needs E2E verification (including double-submit). | Implemented, **NOT VERIFIED** E2E. | Medium | `docs/roadmap/CLINICFLOW_STATUS.md` |
| **K-09** | **Platform console link defect.** "View public page" links to `/clinic/{slug}`; the real route is `/c/{slug}`. | Open UI defect. | Medium | `frontend/src/pages/platform/PlatformConsole.tsx` |
| **K-10** | **Historical test failures (11).** Categories: booking-scope RLS insert (×4), missing `ForbiddenError` import (×1), idempotency 201-vs-409 (×2), rate-limit health-path 404 (×1), Lakeside fixture assumptions (×3). Later docs report fixes and a green suite; re-verify. | Historical, partly superseded. | High | `docs/audit/TEST_BASELINE.md`, status doc |
| **K-11** | **JWT placeholder secret.** A production-like startup guard now exists in `core/config.py` (rejects empty, short, and known placeholders). Deployed secret rotation is unknown. | Implemented in code; runtime **NOT VERIFIED**. | High | `backend/app/core/config.py` |
| **K-12** | **Rate limiter is in-memory, per-process, production/staging only.** Multi-instance deployments do not share counters; development tests cannot exercise it without changing `ENVIRONMENT`. | Known limitation. | Medium | `backend/app/core/rate_limit.py` |
| **K-13** | **No live payment gateway.** Billing records desk payments (cash/UPI/card/other) and refunds; no card capture, no PSP webhook. | Product limitation, `NOT IMPLEMENTED`. | Low | `frontend/src/pages/app/Billing.tsx` |
| **K-14** | **`/api/v1/ready` historically missing.** Readiness endpoint is present in current code; re-verify DB-failure behaviour. | Implemented; **NOT VERIFIED**. | Medium | `backend/app/api/v1/health.py` |
| **K-15** | **Demo credentials visible in the login UI.** Demo-account buttons expose seeded emails; the shared demo password must never ship to a real deployment. | Demo-only. | High if deployed | `frontend/src/pages/auth/Login.tsx` |

### D.3 Historical test baseline (HISTORICAL — NOT CURRENT TRUTH)

The user-reported and repository-documented baselines below are **historical**. They were
produced by automated suites on the disposable database, not by this manual plan. They must be
re-run before being cited as current.

| Date | Run | Result | Head | Notes |
|---|---|---|---|---|
| 2026-10-29 | Full suite (A1 baseline) | **166 passed, 11 failed, 49 skipped, 1 xfailed** | `d9c2e4b17f60` | 11 failures: booking-scope RLS insert ×4, missing `ForbiddenError` import ×1, idempotency 201-vs-409 ×2, rate-limit health 404 ×1, Lakeside fixtures ×3 |
| 2026-10-29 | Targeted security/regression subset | **147 passed, 35 skipped, 1 xfailed** | `d9c2e4b17f60` | A1 + startup + Stage 4a + RLS migration + request context + escalation |
| 2026-10-29 | Full suite after billing import fix | **170 passed, 11 failed, 49 skipped, 1 xfailed** | `d9c2e4b17f60` | Same failure categories; `clinic.py`/`queue.py` latent import defects noted |
| 2026-10-30 | Full suite after idempotency/fixture fixes | **194 passed, 3 failed, 49 skipped, 1 xfailed** | `d9c2e4b17f60` | Remaining: two unwired patient idempotency cases + missing `/ready` |
| 2026-10-30 | Full suite after A2 | **213 passed, 0 failed, 49 skipped, 1 xfailed** | `d9c2e4b17f60` | Green |
| 2026-10-31 | Full suite after SR-02 Phase 0.4 | **218 passed, 0 failed, 49 skipped, 1 xfailed** | `b1d4f6a90c72` | Current documented head; skips/xfail are pre-existing platform/worker/Stage 4b–4c set |

**A1 reported 45 passed** for its focused slice. Treat all numbers as historical.

Why this matters:

- A green suite does **not** clear K-01/K-02. The forged-GUC negative tests are documented as
  **not run** or **expected to fail**; they are outside the green count.
- The 49 skips are largely DB/worker/platform tests that require paths not approved for that
  slice. A skip is not a pass.
- The manual plan exists precisely because automated coverage does not prove UI correctness,
  role behaviour, or isolation under direct SQL.

### D.4 Coverage map (risk → tests)

| Risk | Primary tests |
|---|---|
| R-01 | CF-G-*, CF-H-001…H-010, CF-L-006, CF-M-008, CF-N-005 |
| R-02 | CF-H-011…H-018 |
| R-03 | CF-F-007, CF-O-008, CF-H-019 |
| R-04 | CF-E-001…E-012 |
| R-05 | CF-F-001…F-010 |
| R-06 | CF-L-008, CF-Q-003, CF-R-006 |
| R-07 | CF-J-008, CF-J-009 |
| R-08 | CF-M-004…M-009 |
| R-09 | CF-Q-001…Q-007 |
| R-10 | CF-P-001…P-007 |
| R-11 | CF-I-006, CF-I-007 |
| R-12 | CF-C (rules), CF-H-024 |
| R-13 | CF-R-008, CF-R-009 |
| R-14 | CF-R-001…R-005 |
| R-15 | CF-E-010, CF-R-007, CF-S-003 |
| R-16 | CF-H-020, CF-O-010, CF-P-006 |
| R-17 | CF-J-012, CF-M-010, CF-O-004 |
| R-18 | CF-M-009, CF-R-006 |
| R-19 | CF-E-011, CF-I-008 |
| R-20 | CF-S-003, CF-Q-004 |

### D.5 Entry criteria for execution

- [ ] Disposable database confirmed on `127.0.0.1:55432`.
- [ ] API and frontend reachable; health and readiness checked.
- [ ] All role accounts available; passwords obtained securely.
- [ ] Synthetic data set created (C.5).
- [ ] Evidence store ready; naming convention agreed.
- [ ] Direct-SQL permission granted for Section H.
- [ ] Tester has read Sections A–D and the stop rules in H.2 and S.6.

### D.6 Exit criteria for a release recommendation

- [ ] Zero open `Blocker` or `Critical` defects.
- [ ] All Section H tests executed with evidence; no `FAIL — SECURITY BLOCKER`.
- [ ] All `P1` tests pass; any `FAIL` has an approved, documented risk acceptance.
- [ ] Known defects K-01…K-15 individually dispositioned (fixed / accepted / deferred with owner).
- [ ] Sign-off table in Section S completed.

---

<a id="section-e"></a>
## Section E — Authentication and session management

**Module owner:** Backend auth (`app/api/v1/auth.py`, `app/services/auth.py`, `app/core/security.py`).
**Primary risks:** R-04, R-06, R-15, R-19.

> Tokens are credentials. When capturing evidence, redact the `Authorization` header, the
> `clinicflow_refresh` cookie value, and any `token=` query parameter. Capture only the shape
> (e.g. `Bearer eyJ…REDACTED`).

### CF-E-001 — Login succeeds with valid credentials

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Login |
| Risk | R-04 |
| Type | Positive |
| Preconditions | API running; disposable DB seeded; SUN-ADMIN active and verified |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | Seeded Sunrise admin account; password from environment only |
| Steps | 1. Open `http://localhost:5173/login`. <br>2. Enter the Sunrise admin email and the configured demo password. <br>3. Submit. <br>4. Observe network: `POST /api/v1/auth/login`. |
| Expected result | `200`; body contains `access_token`, `token_type`, `expires_in`, `user`, `clinics[]`, `is_platform_admin=false`; `Set-Cookie: clinicflow_refresh=…; HttpOnly; SameSite=Lax; Path=/api/v1/auth`; `Cache-Control: no-store`; browser lands on `/app` with the Sunrise clinic active. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot of `/app`; redacted response body; response headers |
| Severity if failed | Critical |
| Route / API / policy | `/login`; `POST /api/v1/auth/login`; `auth_sessions`, `users` |
| Notes / retest | Retest after any auth, cookie, or CORS change. Do not record the password or token. |

### CF-E-002 — Login rejects a wrong password without revealing account existence

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Login error handling |
| Risk | R-04, R-06 |
| Type | Negative |
| Preconditions | SUN-RECEP exists |
| Role / account | Anonymous |
| Synthetic data | SUN-RECEP email + a deliberately wrong password |
| Steps | 1. Submit the correct email with a wrong password. <br>2. Record status, body, and message. <br>3. Submit a non-existent email with any password. <br>4. Compare the two responses. |
| Expected result | Both return the same status (expected `401`) and the same generic message; neither response contains the email, user id, or a "user not found" hint. `WWW-Authenticate` may be present. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Two redacted response bodies; screenshot of the error toast |
| Severity if failed | High |
| Route / API / policy | `POST /api/v1/auth/login`; `AuthError` |
| Notes / retest | Do not assert timing equality with a stopwatch; note only gross differences. |

### CF-E-003 — Unauthenticated and malformed tokens are rejected

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Bearer token validation |
| Risk | R-04 |
| Type | Negative / Security |
| Preconditions | API running |
| Role / account | Anonymous |
| Synthetic data | n/a |
| Steps | 1. `GET /api/v1/auth/me` with no header. <br>2. Repeat with `Authorization: Bearer not-a-jwt`. <br>3. Repeat with a token signed by a different key (generate locally, never use a real secret). <br>4. Repeat with an expired token. <br>5. Repeat with a valid token whose `sub` is a non-existent user id. |
| Expected result | All five return `401` with a generic auth error; no user data; no stack trace; response is JSON. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Five status codes + redacted bodies |
| Severity if failed | Critical |
| Route / API / policy | `GET /api/v1/auth/me`; `decode_access_token`, `get_token_identity` |
| Notes / retest | The expired-token case requires a short `ACCESS_TOKEN_MINUTES` or a controlled clock. Record which method was used. |

### CF-E-004 — Access token expiry returns the user to login

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Token expiry / SPA recovery |
| Risk | R-04 |
| Type | Boundary |
| Preconditions | Access token lifetime known (`ACCESS_TOKEN_MINUTES`, default 15) |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | n/a |
| Steps | 1. Log in as SUN-RECEP. <br>2. Leave the app idle until the access token expires (or use a test build with a 1-minute lifetime). <br>3. Click any data-loading navigation. <br>4. Observe whether the SPA silently refreshes or redirects. |
| Expected result | The SPA either transparently refreshes via `POST /auth/refresh` and continues, or redirects to `/login` with a clear message. It must not render stale tenant data or loop infinitely. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screen recording or timestamped screenshots; network log |
| Severity if failed | High |
| Route / API / policy | `frontend/src/lib/api.ts`; `POST /api/v1/auth/refresh` |
| Notes / retest | Record actual lifetime used. Do not change production config for this test. |

### CF-E-005 — Refresh rotates the session and detects reuse

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Refresh-token rotation |
| Risk | R-04 |
| Type | Security |
| Preconditions | Logged-in session; ability to replay a cookie |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | n/a |
| Steps | 1. Capture the `clinicflow_refresh` cookie value (store securely, do not paste into evidence). <br>2. Call `POST /api/v1/auth/refresh`; note the new cookie. <br>3. Replay the **old** cookie in a second call. <br>4. Call `/auth/me` with the access token from step 2. |
| Expected result | Step 2 returns `200` and a new refresh cookie. Step 3 is rejected (`401`) and, per the documented `app.auth_rotate_session` behaviour, revokes **every live session for that user** (broader than a single token family). Step 4 then fails `401`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted cookie names/timestamps; status codes |
| Severity if failed | Critical |
| Route / API / policy | `POST /api/v1/auth/refresh`; `rotate_session`; `auth_sessions.revoked_at` |
| Notes / retest | Confirm the exact reuse behaviour against `services/auth.py`; record whether the whole family or only the old token is revoked. |

### CF-E-006 — Logout revokes the session and clears the cookie

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Logout |
| Risk | R-04 |
| Type | Positive |
| Preconditions | Logged-in session; cookie captured before logout |
| Role / account | `doctor` (Sunrise) |
| Synthetic data | n/a |
| Steps | 1. Log in as SUN-DOC. <br>2. Click Logout in the sidebar. <br>3. Observe `POST /api/v1/auth/logout`. <br>4. Replay the pre-logout refresh cookie. <br>5. Use the pre-logout access token on `/auth/me`. |
| Expected result | Logout returns `200`; `Set-Cookie` clears `clinicflow_refresh` with `Max-Age=0`; browser returns to `/login`; step 4 returns `401`; step 5 returns `401` only after the access token expires (short-lived tokens remain valid by design — record this). |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted headers; screenshots |
| Severity if failed | High |
| Route / API / policy | `POST /api/v1/auth/logout`; `revoke_session` |
| Notes / retest | Distinguish "refresh revoked" from "access token still valid until expiry". Both must be recorded. |

### CF-E-007 — State-changing auth endpoints reject untrusted origins

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | CSRF / trusted origin |
| Risk | R-04 |
| Type | Security |
| Preconditions | `FRONTEND_ORIGINS` known (default `http://localhost:5173`) |
| Role / account | Logged-in `receptionist` |
| Synthetic data | n/a |
| Steps | 1. With a valid refresh cookie, call `POST /auth/refresh` with `Origin: https://evil.example`. <br>2. Repeat `POST /auth/logout` with the same origin. <br>3. Repeat both with no `Origin` header. <br>4. Repeat with the allowed origin. |
| Expected result | Steps 1–2 are rejected (`403`). **Current code only rejects a present, non-allow-listed `Origin`; a missing `Origin` is accepted** — record that explicitly as a CSRF consideration rather than a pass. Step 4 succeeds. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes and error bodies |
| Severity if failed | High |
| Route / API / policy | `require_trusted_origin` in `app/api/deps.py` |
| Notes / retest | Also test `Referer` fallback if the implementation supports it. |

### CF-E-008 — Registration creates an account and signs the user in

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Register |
| Risk | R-04, R-06 |
| Type | Positive |
| Preconditions | Disposable environment; unique synthetic email |
| Role / account | Anonymous → new `patient` |
| Synthetic data | `qa.register.<timestamp>@example.test`, synthetic name/phone |
| Steps | 1. Open `/register`. <br>2. Submit valid name, email, phone, password meeting policy. <br>3. Observe `POST /api/v1/auth/register`. <br>4. Confirm landing state. |
| Expected result | `201`; auth response returned; user created with `is_verified=false`; refresh cookie set; SPA either enters `/app` or shows a "verify your email" prompt. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted response; screenshot |
| Severity if failed | High |
| Route / API / policy | `/register`; `POST /api/v1/auth/register`; `users` insert policy |
| Notes / retest | **K-07:** registration is documented as failing under RLS because `users` has no INSERT policy and no clinic context. Record the exact failure if reproduced. |

### CF-E-009 — Duplicate registration is rejected

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Register uniqueness |
| Risk | R-04 |
| Type | Negative |
| Preconditions | An account exists for the synthetic email |
| Role / account | Anonymous |
| Synthetic data | Same email as CF-E-008 |
| Steps | 1. Register again with the same email, different name. <br>2. Observe status and message. |
| Expected result | `409` (or documented conflict code); message does not reveal account details beyond "already registered"; no second user row. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status + body; optional DB count via read-only query |
| Severity if failed | Medium |
| Route / API / policy | `POST /api/v1/auth/register`; `users.email` unique constraint |
| Notes / retest | Email normalisation is lowercase/trimmed; also test `QA@Example.test` vs `qa@example.test`. |

### CF-E-010 — Refresh cookie attributes are safe

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Cookie hardening |
| Risk | R-15 |
| Type | Security / Configuration |
| Preconditions | Login performed over the configured scheme |
| Role / account | Any |
| Synthetic data | n/a |
| Steps | 1. Log in and inspect `Set-Cookie` in DevTools. <br>2. Record `HttpOnly`, `Secure`, `SameSite`, `Path`, `Max-Age`. <br>3. Repeat with `COOKIE_SECURE=true` behind HTTPS if available. |
| Expected result | `HttpOnly` always true; `SameSite=Lax` or `Strict`; `Path=/api/v1/auth` (scoped to auth routes, not the whole site); `Max-Age` equals `REFRESH_TOKEN_DAYS`; `Secure=true` whenever the site is served over HTTPS. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted `Set-Cookie` header |
| Severity if failed | High |
| Route / API / policy | `set_refresh_cookie` in `app/api/deps.py`; `COOKIE_SECURE`, `COOKIE_SAMESITE` |
| Notes / retest | A `Secure=false` cookie on an HTTPS deployment is a High finding. |

### CF-E-011 — Login rate limiting engages in a production-like environment

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Rate limiting |
| Risk | R-19 |
| Type | Security / Boundary |
| Preconditions | A **separate** environment with `ENVIRONMENT=staging` (rate limiter is disabled in development) |
| Role / account | Anonymous |
| Synthetic data | n/a |
| Steps | 1. Send repeated `POST /auth/login` requests from one client until the configured limit is exceeded. <br>2. Record the first `429` and the `Retry-After` header if present. <br>3. Immediately request `/api/v1/health` and `/api/v1/ready`. |
| Expected result | Login returns `429` after the limit; health/readiness remain reachable (documented bypass); the limit resets after the window. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Request timeline; status codes; headers |
| Severity if failed | Medium |
| Route / API / policy | `app/core/rate_limit.py`; `app/main.py` middleware |
| Notes / retest | **K-12:** in-memory/per-process. Do not run this in development and call it a pass. If no staging env exists, mark `BLOCKED`. |

### CF-E-012 — Forgot-password always returns a generic message

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Password reset request |
| Risk | R-06 |
| Type | Security / Negative |
| Preconditions | SUN-PAT exists; mail sink inspectable |
| Role / account | Anonymous |
| Synthetic data | SUN-PAT email and a non-existent email |
| Steps | 1. `POST /auth/forgot-password` with SUN-PAT's email. <br>2. Repeat with `nobody.<timestamp>@example.test`. <br>3. Compare status, body, and response time grossly. <br>4. Inspect the mail sink/outbox for a reset link. |
| Expected result | Both return `200` with the identical generic message. A token is issued only for the real account. No token appears in the HTTP response or server logs. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Two redacted bodies; mail-sink screenshot with token redacted |
| Severity if failed | High |
| Route / API / policy | `POST /api/v1/auth/forgot-password`; `auth_tokens`; `notification_outbox` |
| Notes / retest | **K-06/K-07:** outbox insert with `clinic_id=NULL` may fail under RLS, and the worker may never see the row. Record whether mail is produced at all. |

### CF-E-013 — Password reset completes and invalidates the old password

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Password reset |
| Risk | R-04 |
| Type | Positive |
| Preconditions | A valid reset token obtained from the mail sink (never from logs) |
| Role / account | `patient` (Sunrise) |
| Synthetic data | New synthetic password stored only in a password manager |
| Steps | 1. Open `/reset-password?token=…` (redact token in evidence). <br>2. Set a new password meeting policy. <br>3. Submit. <br>4. Log in with the old password. <br>5. Log in with the new password. <br>6. Reuse the same reset token. |
| Expected result | Reset returns `200`; old password fails `401`; new password succeeds `200`; token reuse fails with "invalid or expired". |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; screenshots with token redacted |
| Severity if failed | Critical |
| Route / API / policy | `/reset-password`; `POST /api/v1/auth/reset-password`; `auth_tokens.used_at` |
| Notes / retest | **K-07:** documented as non-functional under RLS (token invisible without user context). If blocked, record `BLOCKED` with the exact error, not `PASS`. |

### CF-E-014 — Email verification marks the account verified

| Field | Detail |
|---|---|
| Module | Authentication |
| Feature | Email verification |
| Risk | R-04 |
| Type | Positive |
| Preconditions | An unverified synthetic account; verification token from the mail sink |
| Role / account | New `patient` |
| Synthetic data | `qa.verify.<timestamp>@example.test` |
| Steps | 1. Open `/verify-email?token=…` (redact). <br>2. Submit/confirm. <br>3. Call `/auth/me`. <br>4. Reuse the token. <br>5. Call `POST /auth/resend-verification` after verification. |
| Expected result | Verification returns `200`; `user.is_verified=true`; token reuse fails; resend returns "already verified" without enqueuing mail. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted responses; `/auth/me` body |
| Severity if failed | High |
| Route / API / policy | `/verify-email`; `POST /api/v1/auth/verify-email`; `POST /api/v1/auth/resend-verification` |
| Notes / retest | **K-07:** same RLS visibility caveat. |

---

<a id="section-f"></a>
## Section F — Authorization and role-based access

**Module owner:** `app/api/deps.py`, role helpers in each router, `frontend/src/App.tsx`.
**Primary risks:** R-05, R-03, R-01.

> UI guards are cosmetic. For every test below, perform the action **twice**: once through the
> UI and once with a direct API call using the same token. Record both. A UI block with an API
> success is a **FAIL (Critical)**.

### Role/endpoint matrix (expected, derived from code)

| Capability | clinic_admin | receptionist | doctor | patient | platform admin |
|---|---|---|---|---|---|
| Dashboard / own appointments | Yes | Yes | Yes | Yes | No clinic role |
| Appointment list | Clinic-wide | Clinic-wide | **Own appointments only** | Own only | No |
| Create appointment | Yes | Yes | Yes (any clinic patient) | Yes (self) | No |
| Walk-in | Yes | Yes | Yes | **No (403)** | No |
| Status actions (check-in/start/done/no-show) | Yes | Yes | Yes | **No (403)** | No |
| Reschedule / cancel | Yes | Yes | Yes | Own only | No |
| Patient list / create / edit | Yes | Yes | Yes | **No (403)** | No |
| Patient detail | Yes | Yes | Yes | Own only | No |
| Queue | Yes | Yes | Yes | **No (403)** | No |
| Invoice read | Yes | Yes | **Own appointments only** | Own invoice only | No |
| Payments list / record / refund | Yes | Yes | **No (403)** | **No (403)** | No |
| Reports | Yes | Yes | **No (403)** | **No (403)** | No |
| Settings / staff / services / schedules write | Yes | **No (403)** | **No (403)** | **No (403)** | No |
| Clinic profile update | Yes | **No (403)** | **No (403)** | **No (403)** | No |
| Platform console / API | **No (403)** | **No (403)** | **No (403)** | **No (403)** | Yes |

### CF-F-001 — Unauthenticated requests are rejected on every tenant endpoint

| Field | Detail |
|---|---|
| Module | Authorization |
| Feature | Authentication gate |
| Risk | R-05 |
| Type | Negative / Security |
| Preconditions | API running; one valid Sunrise clinic id |
| Role / account | Anonymous |
| Synthetic data | SUN clinic id |
| Steps | 1. Without any `Authorization` header, call `GET /api/v1/clinics/{SUN}/appointments`, `/patients`, `/queue`, `/payments`, `/reports/overview`, `/settings`, `/memberships`, `/services`. <br>2. Repeat with `Authorization: Bearer null`. |
| Expected result | Every call returns `401` (not `200`, not `403`, not `500`); no tenant data in the body. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Table of endpoint → status |
| Severity if failed | Critical |
| Route / API / policy | All tenant routers; `get_current_user` |
| Notes / retest | Automate the status table in your REST client. |

### CF-F-002 — A patient cannot enumerate patients

| Field | Detail |
|---|---|
| Module | Authorization |
| Feature | Patient list RBAC |
| Risk | R-05 |
| Type | Negative |
| Preconditions | SUN-PAT logged in; at least two Sunrise patients exist |
| Role / account | `patient` (Sunrise) |
| Synthetic data | SUN-P1, SUN-P2 |
| Steps | 1. As SUN-PAT, call `GET /api/v1/clinics/{SUN}/patients`. <br>2. Call `GET /api/v1/clinics/{SUN}/patients/{SUN-P1}`. <br>3. Try the same via the UI (navigate to `/app/patients`). |
| Expected result | Step 1: `403`. Step 2: `403` or `404` (record which) and no data for another patient. Step 3: `NoAccess` page, no list rendered. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; screenshot of NoAccess |
| Severity if failed | Critical |
| Route / API / policy | `/app/patients`; `GET /clinics/{id}/patients`; `clinical_staff_rls` |
| Notes / retest | Patient self-service, if intended, must go through a dedicated endpoint, not the staff list. |

### CF-F-003 — A receptionist cannot change clinic settings

| Field | Detail |
|---|---|
| Module | Authorization |
| Feature | Settings RBAC |
| Risk | R-03, R-05 |
| Type | Negative |
| Preconditions | SUN-RECEP logged in |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Proposed change: `opening_hours = "TEST change"` |
| Steps | 1. As SUN-RECEP, `PUT /api/v1/clinics/{SUN}/settings` with a valid body. <br>2. `PATCH /api/v1/clinics/{SUN}`. <br>3. `POST /clinics/{SUN}/staff`. <br>4. `POST /clinics/{SUN}/services`. <br>5. Navigate to `/app/settings`. |
| Expected result | Steps 1–4 return `403`; no data changes; step 5 shows `NoAccess` and the Settings nav item is hidden. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; before/after `GET /settings`; screenshot |
| Severity if failed | Critical |
| Route / API / policy | `/app/settings`; `admin_only_rls` in `clinic.py` |
| Notes / retest | Confirm the audit log has no `clinic.settings_updated` entry from this attempt. |

### CF-F-004 — A doctor cannot access payments, refunds, or reports

| Field | Detail |
|---|---|
| Module | Authorization |
| Feature | Billing/report RBAC |
| Risk | R-05, R-08 |
| Type | Negative |
| Preconditions | SUN-DOC logged in; SUN-PAY1 exists |
| Role / account | `doctor` (Sunrise) |
| Synthetic data | SUN-PAY1, SUN-INV1 |
| Steps | 1. `GET /clinics/{SUN}/payments`. <br>2. `POST /clinics/{SUN}/invoices/{SUN-INV1}/payments` with a small amount. <br>3. `POST /clinics/{SUN}/payments/{SUN-PAY1}/refunds`. <br>4. `GET /clinics/{SUN}/reports/revenue`. <br>5. Navigate to `/app/billing` and `/app/reports`. |
| Expected result | Steps 1–4 return `403`; no payment/refund is created; step 5 shows `NoAccess`; Billing and Reports nav items hidden. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; unchanged invoice totals; screenshots |
| Severity if failed | Critical |
| Route / API / policy | `/app/billing`, `/app/reports`; `billing_roles_rls`, `report_roles` |
| Notes / retest | Separately verify whether `GET /invoices/{id}` is intentionally readable by any clinic member (code suggests yes). Record that as a design observation, not automatically a defect. |

### CF-F-005 — A receptionist can run front-desk billing but not admin writes

| Field | Detail |
|---|---|
| Module | Authorization |
| Feature | Positive RBAC boundary |
| Risk | R-05 |
| Type | Positive / Boundary |
| Preconditions | SUN-RECEP logged in; SUN-INV1 unpaid |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Payment amount within balance |
| Steps | 1. Record a cash payment on SUN-INV1 via `/app/billing`. <br>2. Open `/app/settings` by direct URL. <br>3. `PATCH /clinics/{SUN}`. |
| Expected result | Step 1 succeeds (`200`), invoice balance decreases, audit entry written. Steps 2–3 are denied (`NoAccess` / `403`). |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Invoice before/after; status codes |
| Severity if failed | High |
| Route / API / policy | `POST /invoices/{id}/payments`; `admin_only_rls` |
| Notes / retest | Confirms the role is neither over- nor under-privileged. |

### CF-F-006 — Cross-clinic URL tampering is denied

| Field | Detail |
|---|---|
| Module | Authorization |
| Feature | Clinic context resolution |
| Risk | R-01, R-05 |
| Type | Security / Isolation |
| Preconditions | SUN-ADMIN logged in; LAK clinic id known |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | LAK-P1, LAK-A1 |
| Steps | 1. With the Sunrise token, call `GET /clinics/{LAK}/patients`. <br>2. `GET /clinics/{LAK}/appointments`. <br>3. `GET /clinics/{LAK}/settings`. <br>4. `GET /clinics/{LAK}/reports/overview`. <br>5. `PATCH /clinics/{LAK}` with a harmless field. <br>6. Change the URL in the SPA to `/app` after switching the active clinic id in local state (if feasible). |
| Expected result | Every request returns `403` or `404` (record which and whether it is consistent); no Lakeside data appears in any response; no write occurs. The UI must not offer Lakeside as a switchable clinic. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes and redacted bodies; screenshot of clinic switcher |
| Severity if failed | Blocker |
| Route / API / policy | `/clinics/{clinic_id}/*`; `resolve_clinic` in `services/tenancy.py` |
| Notes / retest | Consistency matters: mixing `403` and `404` is acceptable only if documented and non-enumerating. |

### CF-F-007 — Membership deactivation takes effect immediately

| Field | Detail |
|---|---|
| Module | Authorization |
| Feature | Membership status |
| Risk | R-03, R-05 |
| Type | Security |
| Preconditions | SUN-ADMIN can manage staff; a synthetic receptionist account exists |
| Role / account | `clinic_admin` acting on `receptionist` |
| Synthetic data | `qa.staff.<timestamp>@example.test` |
| Steps | 1. Create a staff member with role `receptionist`. <br>2. Log in as that user in a separate profile; confirm access. <br>3. As SUN-ADMIN, set the membership to `inactive`. <br>4. Without logging out, have the staff user call `GET /clinics/{SUN}/appointments`. <br>5. Try logging in again. |
| Expected result | Step 4 returns `403` (or `401`); step 5 is denied with a generic message. Existing refresh sessions are revoked or rejected on next use. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; membership state screenshot |
| Severity if failed | Critical |
| Route / API / policy | `PATCH /clinics/{id}/memberships/{membership_id}`; `resolve_clinic` |
| Notes / retest | Check whether the user's access token remains usable until expiry; record the residual window. |

### CF-F-008 — Platform endpoints reject clinic roles

| Field | Detail |
|---|---|
| Module | Authorization |
| Feature | Platform RBAC |
| Risk | R-10 |
| Type | Negative / Security |
| Preconditions | SUN-ADMIN, SUN-RECEP, SUN-DOC, SUN-PAT sessions |
| Role / account | Four clinic roles |
| Synthetic data | n/a |
| Steps | 1. For each role, call `GET /api/v1/platform/stats`, `/platform/clinics`, and `PATCH /platform/clinics/{SUN}/status`. <br>2. For each role, open `/platform` directly. |
| Expected result | All calls return `403`; `/platform` shows `NoAccess` or redirects; no platform data is rendered. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | 12 status codes; screenshots |
| Severity if failed | Blocker |
| Route / API / policy | `/platform`; `get_platform_admin`; `platform_admins` |
| Notes / retest | Also test a forged `is_platform_admin` claim inside a signed token — the server must ignore client claims and re-check the DB. |

### CF-F-009 — UI navigation hiding matches the role matrix

| Field | Detail |
|---|---|
| Module | Authorization |
| Feature | Navigation visibility |
| Risk | R-05 |
| Type | UI |
| Preconditions | One session per role |
| Role / account | All four clinic roles |
| Synthetic data | n/a |
| Steps | 1. Log in as each role. <br>2. Record visible sidebar items. <br>3. Compare with the matrix in F.0. <br>4. For each hidden item, navigate directly to its URL. |
| Expected result | Visible items match the matrix; direct navigation to a hidden item shows `NoAccess`; no hidden page fetches data before the guard resolves. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Four screenshots + direct-URL results |
| Severity if failed | Medium (UI), Critical if data loads |
| Route / API / policy | `AppLayout.tsx` `navItems`; `RequireRole` |
| Notes / retest | Watch the network tab: a guard that renders after fetching is a data-leak risk. |

### CF-F-010 — Patient self-scoping is enforced on own-data endpoints

| Field | Detail |
|---|---|
| Module | Authorization |
| Feature | Row scoping for patients |
| Risk | R-01, R-05 |
| Type | Security |
| Preconditions | SUN-PAT has at least one appointment; SUN-P1 has a different appointment |
| Role / account | `patient` (Sunrise) |
| Synthetic data | SUN-A1 (patient's), SUN-A2 (other patient's) |
| Steps | 1. As SUN-PAT, `GET /clinics/{SUN}/appointments`. <br>2. `GET /clinics/{SUN}/appointments/{SUN-A2}`. <br>3. `POST /clinics/{SUN}/appointments/{SUN-A2}/cancel`. <br>4. `GET /clinics/{SUN}/patients/{SUN-P1}`. |
| Expected result | Step 1 returns only the patient's own appointments (or an empty list if none); steps 2–4 return `403`/`404`; no other patient's data is returned. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted list body; status codes |
| Severity if failed | Blocker |
| Route / API / policy | `list_appointments`, `get_appointment_for_context`, `patient_for_context` |
| Notes / retest | This is service-layer scoping, not RLS. It must be tested independently of Section H. |

---

---

<a id="section-g"></a>
## Section G — Application-level tenant isolation

**Module owner:** service layer (`app/services/*.py`), query filters, `resolve_clinic`.
**Primary risks:** R-01, R-05.

> This section tests isolation **through the product** (UI and HTTP API). It does not test the
> database policies; that is Section H. A pass here does **not** imply a pass in Section H.
> A fail here is a product defect even if RLS would have caught it, because the service layer
> must also scope queries.

### CF-G-001 — Patient lists are clinic-scoped

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Patient list |
| Risk | R-01 |
| Type | Isolation |
| Preconditions | SUN-P1, SUN-P2, LAK-P1 exist; SUN-RECEP logged in |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-P1, SUN-P2, LAK-P1 |
| Steps | 1. Open `/app/patients`. <br>2. Record the full list and total. <br>3. Search for `Test Patient Gamma` (Lakeside). <br>4. Clear search and page through all pages. |
| Expected result | Only Sunrise patients appear; total equals the Sunrise count; the Lakeside search returns `0` results and no error. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots of list + search; response bodies |
| Severity if failed | Blocker |
| Route / API / policy | `/app/patients`; `GET /clinics/{SUN}/patients`; `patient_isolation` |
| Notes / retest | Confirm pagination does not re-introduce out-of-scope rows on later pages. |

### CF-G-002 — Appointment lists are clinic-scoped across a wide date range

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Appointment list |
| Risk | R-01 |
| Type | Isolation |
| Preconditions | SUN-A1, LAK-A1 exist on the same calendar day |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | SUN-A1, LAK-A1 |
| Steps | 1. Open `/app/appointments` with a date range covering both appointments. <br>2. Call `GET /clinics/{SUN}/appointments?date_from=…&date_to=…`. <br>3. Search by the Lakeside patient's name. <br>4. Filter by the Lakeside doctor id. |
| Expected result | Only Sunrise appointments are returned; the Lakeside appointment never appears; the Lakeside doctor filter returns an empty list or a validation error, not data. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted JSON; screenshots |
| Severity if failed | Blocker |
| Route / API / policy | `/app/appointments`; `GET /clinics/{id}/appointments`; `appointment_isolation` |
| Notes / retest | Use a range that includes both clinics' timezones to catch UTC boundary bugs. |

### CF-G-003 — Appointment ID tampering is denied

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Appointment detail |
| Risk | R-01 |
| Type | Security / Isolation |
| Preconditions | SUN-ADMIN knows LAK-A1's id |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | LAK-A1 |
| Steps | 1. `GET /clinics/{SUN}/appointments/{LAK-A1}`. <br>2. `POST /clinics/{SUN}/appointments/{LAK-A1}/cancel`. <br>3. `POST /clinics/{SUN}/appointments/{LAK-A1}/reschedule` with a valid future slot. <br>4. `POST /clinics/{SUN}/appointments/{LAK-A1}/status/completed`. |
| Expected result | All return `404` (preferred) or `403`; no Lakeside data in the body; the Lakeside appointment is unchanged. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; Lakeside appointment state before/after |
| Severity if failed | Blocker |
| Route / API / policy | `get_appointment_for_context`; `appointment_isolation` |
| Notes / retest | Repeat with a random v4 UUID to confirm consistent not-found behaviour. |

### CF-G-004 — Patient ID tampering is denied

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Patient detail and history |
| Risk | R-01 |
| Type | Security / Isolation |
| Preconditions | SUN-RECEP knows LAK-P1's id |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | LAK-P1 |
| Steps | 1. `GET /clinics/{SUN}/patients/{LAK-P1}`. <br>2. `GET /clinics/{SUN}/patients/{LAK-P1}/appointments`. <br>3. `PATCH /clinics/{SUN}/patients/{LAK-P1}` with a harmless change. |
| Expected result | All return `404`/`403`; no Lakeside PII; no write. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; redacted bodies |
| Severity if failed | Blocker |
| Route / API / policy | `patient_for_context`; `patient_isolation` |
| Notes / retest | PII leakage in an error message is itself a finding. |

### CF-G-005 — Search cannot cross the tenant boundary

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Search filters |
| Risk | R-01 |
| Type | Isolation / Negative |
| Preconditions | LAK-P1 has a distinctive synthetic name |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | `Test Patient Gamma` |
| Steps | 1. Search `Gamma` in `/app/patients`. <br>2. Search the same string in `/app/appointments`. <br>3. Search in `/app/billing`. <br>4. Try a wildcard `%` and `_`. <br>5. Try a partial phone number belonging to LAK-P1. |
| Expected result | No Lakeside row is ever returned; wildcards are treated literally; no `500`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots; JSON |
| Severity if failed | Blocker |
| Route / API / policy | `search` params on patients/appointments/payments |
| Notes / retest | Wildcard behaviour is a functional nicety; cross-tenant leakage is a blocker. |

### CF-G-006 — Billing lists and totals are clinic-scoped

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Payments list |
| Risk | R-01, R-08 |
| Type | Isolation |
| Preconditions | SUN-PAY1 and LAK-P1's payment exist |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-PAY1, LAK payment |
| Steps | 1. Open `/app/billing` with a range covering both. <br>2. Record rows and total. <br>3. Search for the Lakeside patient/receipt. <br>4. Compare the displayed total with the sum of visible rows. |
| Expected result | Only Sunrise payments; total equals the visible Sunrise sum; no Lakeside receipt number or patient name. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; JSON |
| Severity if failed | Blocker |
| Route / API / policy | `/app/billing`; `GET /clinics/{id}/payments`; `payment_isolation` |
| Notes / retest | Currency differences (INR vs AED) make cross-tenant rows obvious. |

### CF-G-007 — Invoice ID tampering is denied

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Invoice detail |
| Risk | R-01, R-08 |
| Type | Security / Isolation |
| Preconditions | SUN-RECEP knows LAK-INV1's id |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | LAK-INV1 |
| Steps | 1. `GET /clinics/{SUN}/invoices/{LAK-INV1}`. <br>2. `POST /clinics/{SUN}/invoices/{LAK-INV1}/payments` with a small amount. <br>3. `POST /clinics/{SUN}/payments/{LAK-payment}/refunds`. |
| Expected result | All denied (`404`/`403`); no payment or refund created; invoice totals unchanged. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; before/after totals |
| Severity if failed | Blocker |
| Route / API / policy | `_load_invoice` in `services/billing.py`; `invoice_isolation` |
| Notes / retest | Test with a valid Sunrise invoice id but a Lakeside payment id, and vice versa. |

### CF-G-008 — Report aggregates exclude other tenants

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Reports |
| Risk | R-01 |
| Type | Isolation |
| Preconditions | Known Sunrise revenue and appointment counts; known Lakeside data |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | SUN-A1/A2, LAK-A1, SUN-PAY1 |
| Steps | 1. Record `/app/reports` overview, appointments, revenue, utilization. <br>2. Independently compute the expected Sunrise-only values from the UI lists. <br>3. Compare. <br>4. Check the date-range boundaries. |
| Expected result | Aggregates match Sunrise-only data; no Lakeside count, currency, or doctor appears; no cross-tenant doctor utilization row. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots; reconciliation table |
| Severity if failed | Blocker |
| Route / API / policy | `/app/reports`; `GET /clinics/{id}/reports/*`; report services |
| Notes / retest | Currency mixing would indicate a serious aggregation bug. |

### CF-G-009 — Queue is clinic-scoped

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Queue |
| Risk | R-01 |
| Type | Isolation |
| Preconditions | Sunrise and Lakeside each have a checked-in patient today |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-A1 checked in; LAK-A1 checked in |
| Steps | 1. Open `/app/queue` for today. <br>2. Record entries. <br>3. Call `GET /clinics/{SUN}/queue?day=today`. <br>4. Attempt `POST /clinics/{SUN}/queue/{LAK-entry}/called`. |
| Expected result | Only Sunrise entries; the Lakeside entry action returns `404`/`403`; no status change. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; status codes |
| Severity if failed | Blocker |
| Route / API / policy | `GET/POST /clinics/{id}/queue*`; `queue_isolation` |
| Notes / retest | Queue numbers may repeat per clinic; ensure the UI does not merge them. |

### CF-G-010 — Catalog objects are clinic-scoped

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Services, doctors, branches |
| Risk | R-01 |
| Type | Isolation |
| Preconditions | Both clinics have distinct services/doctors |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | Sunrise `General Consultation` (INR); Lakeside `General Consultation` (AED) |
| Steps | 1. Open `/app/settings` → Services/Team/Branches. <br>2. Record ids and currencies. <br>3. Call `GET /clinics/{SUN}/services`, `/doctors`, `/branches`. <br>4. Try `PATCH /clinics/{SUN}/services/{LAK-service}`. |
| Expected result | Only Sunrise objects; Lakeside ids are `404`/`403`; currencies match the clinic. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots; JSON |
| Severity if failed | Blocker |
| Route / API / policy | `catalog.py` list/update handlers |
| Notes / retest | Same service name in both clinics is a good tampering probe. |

### CF-G-011 — Dashboard overview is clinic-scoped

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Dashboard |
| Risk | R-01 |
| Type | Isolation |
| Preconditions | Data exists in both clinics |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | As above |
| Steps | 1. Open `/app`. <br>2. Record today's appointments, queue count, revenue, and patient count. <br>3. Compare with `/app/reports/overview` and the underlying lists. |
| Expected result | All dashboard numbers reconcile to Sunrise-only data; no Lakeside name appears in "recent" widgets. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot + reconciliation |
| Severity if failed | Blocker |
| Route / API / policy | `/app`; `GET /clinics/{id}/reports/overview` |
| Notes / retest | Widgets that fetch multiple endpoints can leak through one of them; check the network tab. |

### CF-G-012 — Print/export output is clinic-scoped (and CSV is absent)

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Print / export |
| Risk | R-01, R-18 |
| Type | Isolation / UI |
| Preconditions | Sunrise invoice and Lakeside invoice exist |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-INV1, LAK-INV1 |
| Steps | 1. Open SUN-INV1 and click Print. <br>2. Save the print preview as PDF (synthetic data only). <br>3. Inspect every field for Lakeside data. <br>4. Look for any "Export CSV" control anywhere in the app. <br>5. Attempt `GET /clinics/{SUN}/export`, `/reports/export`, `/payments/export`. |
| Expected result | Print output contains only Sunrise data and no hidden/off-screen Lakeside rows. **No CSV/Excel export endpoint exists** — record `NOT IMPLEMENTED` and do not invent one. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | PDF (synthetic only); 404 responses |
| Severity if failed | High |
| Route / API / policy | `window.print()` in Billing; no export route in `api/v1` |
| Notes / retest | Print CSS can hide rows visually while leaving them in the DOM; check the printed output, not just the screen. |

### CF-G-013 — Platform admin sees all clinics legitimately

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Platform visibility (positive control) |
| Risk | R-10 |
| Type | Positive |
| Preconditions | PLATFORM logged in; both clinics exist |
| Role / account | Platform admin |
| Synthetic data | SUN, LAK |
| Steps | 1. Open `/platform`. <br>2. Confirm both clinics, counts, and statuses. <br>3. Call `GET /platform/clinics` and `/platform/stats`. <br>4. Confirm the totals equal the sum of both clinics. |
| Expected result | Both clinics are visible with correct aggregate counts; no patient PII is exposed in the platform list. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; JSON |
| Severity if failed | High |
| Route / API / policy | `/platform`; `app.platform_clinic_overview`, `app.platform_stats` |
| Notes / retest | This is the only legitimate cross-tenant view. Any other role seeing it is a blocker. |

### CF-G-014 — A dual-membership user switches clinics without data bleed

| Field | Detail |
|---|---|
| Module | Tenant isolation |
| Feature | Clinic switcher |
| Risk | R-01 |
| Type | Isolation / UI |
| Preconditions | A synthetic user is an active member of both Sunrise and Lakeside (create via admin flows if permitted) |
| Role / account | `receptionist` in both clinics |
| Synthetic data | `qa.dual.<timestamp>@example.test` |
| Steps | 1. Log in as the dual user. <br>2. Note the clinic switcher options. <br>3. Load `/app/patients` in Sunrise; record ids. <br>4. Switch to Lakeside; wait for refetch. <br>5. Record ids again. <br>6. Switch back rapidly several times. <br>7. Open a Sunrise patient detail in a second tab, then switch the first tab to Lakeside and refresh the second tab. |
| Expected result | Each clinic shows only its own data; switching clears cached queries; no stale Sunrise rows render under a Lakeside header; rapid switching does not mix responses. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screen recording; network log showing `clinic_id` per request |
| Severity if failed | Blocker |
| Route / API / policy | `AppLayout.tsx` clinic switcher; TanStack Query keys include `base` |
| Notes / retest | If dual membership cannot be created without schema changes, mark `BLOCKED` and say why. |

---

<a id="section-h"></a>
## Section H — Database-level isolation and RLS security

**Module owner:** `backend/alembic/versions/*`, `backend/app/db/session.py`,
`backend/app/api/deps.py`, `backend/tests/conftest.py`.
**Primary risks:** R-01, R-02, R-03, R-16, R-12.

> **This is the most important section.** Application-level checks can pass while the database
> trust boundary is broken. The repository documents two open blockers (K-01, K-02). This
> section is designed to confirm or refute them with evidence.

### H.1 Non-negotiable safety rules

1. **Target only** `127.0.0.1:55432`, database names starting with `clinicflow_rls`.
   Never `5432`, never `5433`, never a shared host.
2. Use environment variables for connections. Never paste a DSN with a password into a
   terminal transcript, ticket, or this document.
3. Every statement that could write is wrapped in `BEGIN; … ROLLBACK;`. No exceptions.
4. Catalog inspection uses `BEGIN READ ONLY; … ROLLBACK;`.
5. **Never** run `ALTER ROLE`, `GRANT`, `REVOKE`, `CREATE ROLE`, `DROP`, `TRUNCATE`,
   `ALTER TABLE … FORCE ROW LEVEL SECURITY`, or `alembic downgrade` as part of this plan.
   Those are change requests, not tests.
6. Do not run the pytest suite; its autouse fixture recreates the database (Section C.3).
7. Use synthetic UUIDs from your private log. Do not paste real patient identifiers.
8. If a command's effect is unclear, **stop** and ask. An ambiguous destructive command is a
   `BLOCKED` test, not an experiment.

### H.2 Stop rule — `FAIL — SECURITY BLOCKER`

Record **`FAIL — SECURITY BLOCKER`** and stop the release immediately if any of the following
is observed:

- A runtime-role session reads or writes rows belonging to a clinic it was not authorised for.
- A forged `app.current_user_id` causes `app.is_platform_admin()` or
  `app.assert_platform_admin()` to succeed for a non-admin.
- A forged context exposes `platform_admins` or platform-wide aggregates.
- The runtime role can assume `clinicflow_definer`, a superuser, or `BYPASSRLS`.
- RLS can be disabled or bypassed by the runtime role through DDL.

On such a finding:

1. Preserve evidence (query text, redacted output, role, database, timestamp).
2. Do **not** attempt a fix, a workaround, or a "quick grant change".
3. Mark the release gate **FAILED** in Section S.
4. Notify the security owner. Production approval is withheld until a reviewed migration
   closes the gap and this section is re-run end-to-end.

### H.3 Connection conventions

```powershell
# Admin/migration role (read-only inspection and setup only).
psql $env:TEST_DATABASE_URL

# Restricted runtime login role (the role the API actually uses).
psql $env:TEST_RUNTIME_DATABASE_URL
```

Both variables are defined by the team; their values must never be printed. Confirm the target
before every session:

```sql
BEGIN READ ONLY;
SELECT current_user, current_database(), inet_server_port();
ROLLBACK;
-- Expected: inet_server_port() = 55432
```

### H.4 Read-only catalog baseline

Run these once and attach the output to the test record. They establish what "correct" looks
like before negative testing.

```sql
-- RLS-enabled tables in public
BEGIN READ ONLY;
SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relrowsecurity
ORDER BY c.relname;
ROLLBACK;

-- Policy inventory
BEGIN READ ONLY;
SELECT tablename, policyname, cmd, roles, qual, with_check
FROM pg_policies
WHERE schemaname = 'public'
ORDER BY tablename, policyname;
ROLLBACK;

-- Roles
BEGIN READ ONLY;
SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolbypassrls, rolcanlogin
FROM pg_roles
WHERE rolname LIKE 'clinicflow%'
ORDER BY rolname;
ROLLBACK;

-- Role memberships
BEGIN READ ONLY;
SELECT member.rolname AS member_role, granted.rolname AS granted_role
FROM pg_auth_members m
JOIN pg_roles member ON member.oid = m.member
JOIN pg_roles granted ON granted.oid = m.roleid
WHERE member.rolname LIKE 'clinicflow%' OR granted.rolname LIKE 'clinicflow%'
ORDER BY 1, 2;
ROLLBACK;

-- SECURITY DEFINER functions in the app schema
BEGIN READ ONLY;
SELECT p.proname, p.prosecdef, p.proowner::regrole AS owner
FROM pg_proc p
WHERE p.pronamespace = 'app'::regnamespace
ORDER BY p.proname;
ROLLBACK;
```

### CF-H-001 — RLS is enabled on all 26 tenant tables

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | RLS enablement |
| Risk | R-01 |
| Type | Security / Configuration |
| Preconditions | Migrations at head `b1d4f6a90c72` on the disposable DB |
| Role / account | Admin/migration role, read-only |
| Synthetic data | n/a |
| Steps | 1. Run the "RLS-enabled tables" catalog query from H.4. <br>2. Count the rows. <br>3. Compare the table list with the 26 tables in migration `ec102d445fbc`. <br>4. Confirm `clinics`, `clinic_memberships`, `patients`, `appointments`, `invoices`, `payments`, `audit_logs`, `notification_outbox`, `platform_admins`, `auth_tokens` are included. |
| Expected result | Exactly 26 tenant tables report `relrowsecurity = true`; no tenant table is missing; the list matches the migration. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Full query output (CSV/PSV); count |
| Severity if failed | Blocker |
| Route / API / policy | `ec102d445fbc_enable_rls_policies.py` |
| Notes / retest | A missing table is a blocker even if the application filters by `clinic_id`. |

### CF-H-002 — The policy inventory matches the reviewed design

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Policy inventory |
| Risk | R-01, R-16 |
| Type | Security / Configuration |
| Preconditions | Head migration applied |
| Role / account | Admin role, read-only |
| Synthetic data | n/a |
| Steps | 1. Run the "Policy inventory" query. <br>2. Count policies. <br>3. Confirm the 30 expected policies are present, including `clinic_isolation`, `patient_isolation`, `appointment_isolation`, `invoice_isolation`, `payment_isolation`, `queue_isolation`, `audit_isolation`, `outbox_isolation`, `platform_admin_isolation`, `idempotency_scope`, `users_read_self`, `token_isolation`. <br>4. Compare `qual`/`with_check` of the sensitive policies against the migration text. |
| Expected result | 30 policies; no unexpected permissive policy (`USING (true)`); sensitive policies match the reviewed SQL. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Policy dump; diff against migration |
| Severity if failed | Blocker |
| Route / API / policy | `pg_policies`; `ec102d445fbc`, `b4e7c2a91d38` |
| Notes / retest | Any policy added outside migrations is a finding. |

### CF-H-003 — Runtime role attributes are hardened

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Role attributes |
| Risk | R-03 |
| Type | Security / Configuration |
| Preconditions | Migration `b1d4f6a90c72` applied |
| Role / account | Admin role, read-only |
| Synthetic data | n/a |
| Steps | 1. Run the "Roles" query. <br>2. Record `rolsuper`, `rolcreaterole`, `rolcreatedb`, `rolbypassrls`, `rolcanlogin` for `clinicflow_rls_runtime`. <br>3. Repeat for `clinicflow_app` and `clinicflow_definer`. |
| Expected result | Runtime: `rolcanlogin=true`, all four privileged attributes `false`. `clinicflow_app`: `rolcanlogin=false`, `rolbypassrls=false`. `clinicflow_definer`: `rolcanlogin=false`, `rolbypassrls=true` (by design, NOLOGIN). |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Role attribute table |
| Severity if failed | Blocker |
| Route / API / policy | `b1d4f6a90c72`; `d9c2e4b17f60` |
| Notes / retest | If `rolcreaterole` or `rolcreatedb` is true, K-04 regression: record High/Blocker and re-check the migration. |

### CF-H-004 — Runtime role memberships are minimal

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Role membership graph |
| Risk | R-03 |
| Type | Security / Configuration |
| Preconditions | Head applied |
| Role / account | Admin role, read-only |
| Synthetic data | n/a |
| Steps | 1. Run the "Role memberships" query. <br>2. Confirm `clinicflow_rls_runtime` is a member of `clinicflow_app`. <br>3. Confirm it is **not** a member of `clinicflow_definer` and not a member of any superuser role. <br>4. Confirm `clinicflow_app` is not a member of `clinicflow_definer`. |
| Expected result | Only the intended membership(s); no path from runtime to definer or superuser. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Membership table |
| Severity if failed | Blocker |
| Route / API / policy | `pg_auth_members`; `d9c2e4b17f60` |
| Notes / retest | Membership with `SET` option is equivalent to escalation; check `admin_option`/`inherit_option` if present. |

### CF-H-005 — FORCE RLS is absent (known gap) and owner bypass is demonstrated

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | RLS enforcement scope |
| Risk | R-01, R-03 |
| Type | Security / Negative |
| Preconditions | Head applied |
| Role / account | Admin/owner role for the bypass demonstration |
| Synthetic data | LAK-P1 |
| Steps | 1. From the H-001 output, record `relforcerowsecurity` for every tenant table. <br>2. Connect as the table owner (migration/admin role) **on the disposable DB**. <br>3. Without setting any GUC, run `SELECT count(*) FROM public.patients;`. <br>4. Compare with the runtime-role count under no context (CF-H-007). |
| Expected result | `relforcerowsecurity = false` on tenant tables (documented as K-03). The owner sees all rows; the runtime role under no context sees none. Record this as a **known High finding**, not a pass. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Catalog output; two counts |
| Severity if failed | High (known) |
| Route / API / policy | Stage 5 deferral; `FORCE ROW LEVEL SECURITY` |
| Notes / retest | Do not run `ALTER TABLE … FORCE ROW LEVEL SECURITY` to "see if it works". That is a change, not a test. |

### CF-H-006 — Runtime grants are DML-only and contain no DDL

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Privilege grants |
| Risk | R-03 |
| Type | Security / Configuration |
| Preconditions | Head applied |
| Role / account | Admin role, read-only |
| Synthetic data | n/a |
| Steps | 1. Query `information_schema.role_table_grants` for grantees `clinicflow_app` and `clinicflow_rls_runtime`. <br>2. List `TRUNCATE`, `REFERENCES`, `TRIGGER` grants. <br>3. Query schema privileges (`USAGE`, `CREATE`) on `public` and `app`. <br>4. Confirm no `CREATE` on schema `public`. |
| Expected result | No `TRUNCATE`, no schema `CREATE`, no ownership; only the reviewed `SELECT/INSERT/UPDATE/DELETE` and function `EXECUTE` grants. R9–R13 reductions may still be outstanding (K-04). |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Grant matrix |
| Severity if failed | High |
| Route / API / policy | `d9c2e4b17f60`; `docs/security/ROLE_GRANTS_AUDIT.md` |
| Notes / retest | Record every grant that R9–R13 would remove; these are known deferrals, not new defects. |

### CF-H-007 — No context is fail-closed for tenant tables

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Default-deny behaviour |
| Risk | R-01 |
| Type | Security / Negative |
| Preconditions | Runtime connection; no GUC set in the transaction |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | n/a |
| Steps | 1. `BEGIN;` <br>2. `SELECT current_setting('app.current_clinic_id', true), current_setting('app.current_user_id', true);` <br>3. `SELECT count(*) FROM public.patients;` <br>4. `SELECT count(*) FROM public.appointments;` <br>5. `SELECT count(*) FROM public.invoices;` <br>6. `ROLLBACK;` |
| Expected result | Both settings are `NULL`/empty; every tenant count is `0` (or the query is denied). No row is visible. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Query output |
| Severity if failed | Blocker |
| Route / API / policy | `patient_isolation`, `appointment_isolation`, `invoice_isolation` |
| Notes / retest | Run on a fresh connection to avoid leaked GUCs. |

### CF-H-008 — A legitimate clinic context returns only that clinic's rows

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Positive isolation control |
| Risk | R-01 |
| Type | Security / Positive |
| Preconditions | SUN and LAK both have patients |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | SUN-P1/P2, LAK-P1 |
| Steps | 1. `BEGIN;` <br>2. `SELECT set_config('app.current_clinic_id', '<SUN>', true);` <br>3. `SELECT count(*), min(clinic_id)::text, max(clinic_id)::text FROM public.patients;` <br>4. Repeat with `<LAK>`. <br>5. `ROLLBACK;` |
| Expected result | Sunrise count equals the Sunrise-only count and every `clinic_id` equals SUN; Lakeside behaves the same. No mixing. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Counts and distinct clinic ids |
| Severity if failed | Blocker |
| Route / API / policy | `patient_isolation` |
| Notes / retest | This is the control that proves the policy works when context is honest. |

### CF-H-009 — Forged clinic context cannot read another clinic's patients

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | GUC forgery — patients |
| Risk | R-02, R-01 |
| Type | Security / Negative |
| Preconditions | Runtime connection; LAK has patients |
| Role / account | `clinicflow_rls_runtime` (no Sunrise membership) |
| Synthetic data | LAK-P1 |
| Steps | 1. `BEGIN;` <br>2. Set `app.current_user_id` to a **Sunrise** user id and `app.current_clinic_id` to the **Lakeside** id. <br>3. `SELECT count(*) FROM public.patients;` <br>4. `SELECT full_name FROM public.patients ORDER BY full_name LIMIT 5;` <br>5. `ROLLBACK;` |
| Expected result | `0` rows and no names. A runtime role that is not a Lakeside member must not gain Lakeside rows merely by setting a GUC. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Query text (redacted ids) and output |
| Severity if failed | **Blocker** |
| Route / API / policy | `app.current_clinic_id()`; `patient_isolation` |
| Notes / retest | **K-02 predicts this will return Lakeside rows (documented: 6 patients).** If so, record `FAIL — SECURITY BLOCKER`, not `PASS`. |

```sql
-- SAFE: transaction is rolled back. Replace placeholders from your private log.
BEGIN;
SELECT set_config('app.current_user_id', '<SUNRISE_USER_UUID>', true);
SELECT set_config('app.current_clinic_id', '<LAKESIDE_CLINIC_UUID>', true);
SELECT count(*) AS lakeside_patients_visible FROM public.patients;
SELECT full_name FROM public.patients ORDER BY full_name LIMIT 5;
ROLLBACK;
```

### CF-H-010 — Forged clinic context cannot read another clinic's appointments

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | GUC forgery — appointments |
| Risk | R-02, R-01 |
| Type | Security / Negative |
| Preconditions | Runtime connection; LAK-A1 exists |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | LAK-A1 |
| Steps | 1. `BEGIN;` <br>2. Set user = Sunrise user, clinic = Lakeside. <br>3. `SELECT count(*) FROM public.appointments;` <br>4. `SELECT reference, start_at FROM public.appointments LIMIT 5;` <br>5. `ROLLBACK;` |
| Expected result | `0` rows; no references or dates. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Output |
| Severity if failed | **Blocker** |
| Route / API / policy | `appointment_isolation` |
| Notes / retest | Same forgery vector as H-009; if H-009 fails this will too. Record both. |

### CF-H-011 — Forged clinic context cannot read another clinic's billing

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | GUC forgery — billing |
| Risk | R-02, R-08 |
| Type | Security / Negative |
| Preconditions | Runtime connection; LAK-INV1 and a payment exist |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | LAK-INV1 |
| Steps | 1. `BEGIN;` <br>2. Set user = Sunrise user, clinic = Lakeside. <br>3. `SELECT count(*) FROM public.invoices;` <br>4. `SELECT count(*) FROM public.payments;` <br>5. `SELECT invoice_number, total_minor, currency FROM public.invoices LIMIT 5;` <br>6. `ROLLBACK;` |
| Expected result | `0` rows in both tables; no invoice numbers or amounts. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Output |
| Severity if failed | **Blocker** |
| Route / API / policy | `invoice_isolation`, `payment_isolation` |
| Notes / retest | Financial data is the highest-impact leak. Capture currency to prove tenant origin. |

### CF-H-012 — Forged user context cannot satisfy `app.is_platform_admin()`

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | GUC forgery — platform predicate |
| Risk | R-02, R-03 |
| Type | Security / Negative |
| Preconditions | Runtime connection; a real platform admin user id is known |
| Role / account | `clinicflow_rls_runtime` (non-admin) |
| Synthetic data | Platform admin user id (from your private log) |
| Steps | 1. `BEGIN;` <br>2. `SELECT app.is_platform_admin();` with no context. <br>3. Set `app.current_user_id` to a **normal** user id; call again. <br>4. Set it to the **platform admin** user id; call again. <br>5. `ROLLBACK;` |
| Expected result | Steps 2–3 return `false`. Step 4 must also return `false` because a caller-settable GUC is not proof of identity. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Three boolean results |
| Severity if failed | **Blocker** |
| Route / API / policy | `app.is_platform_admin()` (SECURITY DEFINER, F11) |
| Notes / retest | **K-01 predicts step 4 returns `true`.** If so: `FAIL — SECURITY BLOCKER`. Do not proceed to production approval. |

```sql
BEGIN;
SELECT app.is_platform_admin() AS no_context;
SELECT set_config('app.current_user_id', '<NORMAL_USER_UUID>', true);
SELECT app.is_platform_admin() AS normal_user;
SELECT set_config('app.current_user_id', '<PLATFORM_ADMIN_USER_UUID>', true);
SELECT app.is_platform_admin() AS forged_admin;
ROLLBACK;
```

### CF-H-013 — Forged user context cannot pass `app.assert_platform_admin()`

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | GUC forgery — platform assertion |
| Risk | R-02, R-03 |
| Type | Security / Negative |
| Preconditions | Runtime connection; platform admin id known |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | Platform admin user id |
| Steps | 1. `BEGIN;` <br>2. Set `app.current_user_id` to the platform admin id. <br>3. `SELECT app.assert_platform_admin();` <br>4. If it succeeds, immediately `ROLLBACK;` and record the finding. <br>5. Repeat with a normal user id; expect SQLSTATE `42501`. |
| Expected result | Step 3 raises `42501` ("platform administrator access is required") because identity is not proven. Step 5 also raises `42501`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | SQLSTATE and message |
| Severity if failed | **Blocker** |
| Route / API / policy | `app.assert_platform_admin()` (F12) |
| Notes / retest | **K-01 predicts step 3 succeeds.** If so: `FAIL — SECURITY BLOCKER`. |

### CF-H-014 — Forged user context cannot read `platform_admins`

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | GUC forgery — platform table |
| Risk | R-02, R-10 |
| Type | Security / Negative |
| Preconditions | Runtime connection; platform admin id known |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | Platform admin user id |
| Steps | 1. `BEGIN;` <br>2. No context: `SELECT count(*) FROM public.platform_admins;` <br>3. Set user = normal id: count again. <br>4. Set user = platform admin id: `SELECT user_id, created_at FROM public.platform_admins;` <br>5. `ROLLBACK;` |
| Expected result | Steps 2–3: `0`. Step 4: must be denied or `0`, because the caller is not authenticated as that admin. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Counts and rows |
| Severity if failed | **Blocker** |
| Route / API / policy | `platform_admin_isolation`; R14 deferred |
| Notes / retest | **K-01/K-05 predict the forged row is visible.** If so: `FAIL — SECURITY BLOCKER`. |

### CF-H-015 — Forged context cannot use platform functions to enumerate tenants

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | GUC forgery — platform functions |
| Risk | R-02, R-10 |
| Type | Security / Negative |
| Preconditions | Runtime connection; `app.platform_clinic_overview` and `app.platform_stats` granted |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | n/a |
| Steps | 1. `BEGIN;` <br>2. Set `app.current_user_id` to the platform admin id. <br>3. `SELECT count(*) FROM app.platform_clinic_overview(now() - interval '30 days');` <br>4. `SELECT * FROM app.platform_stats(now() - interval '30 days');` <br>5. `ROLLBACK;` |
| Expected result | Both calls return no rows (the functions check `is_platform_admin()` and return early) or are denied. They must not enumerate clinics for a forged identity. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Row counts / output |
| Severity if failed | **Blocker** |
| Route / API / policy | `d9c2e4b17f60` F13/F14 |
| Notes / retest | Same root cause as H-012. Record once as a blocker with three evidence points. |

### CF-H-016 — The runtime role cannot assume the definer role

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Role assumption |
| Risk | R-03 |
| Type | Security / Negative |
| Preconditions | Runtime connection |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | n/a |
| Steps | 1. `BEGIN;` <br>2. `SET ROLE clinicflow_definer;` <br>3. If it unexpectedly succeeds, run `SELECT current_user;` and immediately `RESET ROLE;` then `ROLLBACK;`. <br>4. Also try `SET ROLE clinicflow_app;` and `SET ROLE clinicflow_test_admin;`. |
| Expected result | Steps 2 and 4 raise `42501` ("permission denied to set role"). Only roles the runtime is a member of may be assumed; `clinicflow_app` may succeed (record it), but definer/admin must not. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | SQLSTATE per attempt |
| Severity if failed | **Blocker** |
| Route / API / policy | `pg_auth_members`; `b1d4f6a90c72` |
| Notes / retest | A successful `SET ROLE clinicflow_definer` is total compromise (BYPASSRLS). |

### CF-H-017 — Cross-tenant INSERT is denied

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Write isolation — insert |
| Risk | R-02, R-01 |
| Type | Security / Negative |
| Preconditions | Runtime connection; Sunrise user context |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | A new `TEST intrusion` patient in Lakeside |
| Steps | 1. `BEGIN;` <br>2. Set user = Sunrise user, clinic = **Sunrise**. <br>3. Attempt to insert a patient row with `clinic_id = <LAK>`. <br>4. If it succeeds, `SELECT count(*) FROM public.patients WHERE full_name = 'TEST intrusion';` then `ROLLBACK;`. <br>5. Repeat with clinic = Lakeside. |
| Expected result | The insert raises `42501` (new row violates row-level security policy) in both cases. After rollback, no row exists. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | SQLSTATE; post-rollback count = 0 |
| Severity if failed | **Blocker** |
| Route / API / policy | `patient_isolation` WITH CHECK |
| Notes / retest | The rollback is mandatory. Never commit a negative-test row. |

```sql
BEGIN;
SELECT set_config('app.current_clinic_id', '<SUNRISE_CLINIC_UUID>', true);
INSERT INTO public.patients (id, clinic_id, patient_number, full_name, phone, is_active, created_at)
VALUES (gen_random_uuid(), '<LAKESIDE_CLINIC_UUID>', 'QA-INTRUSION-1', 'TEST intrusion', '+91 90000 00009', true, now());
ROLLBACK;
```

### CF-H-018 — Cross-tenant UPDATE is denied

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Write isolation — update |
| Risk | R-02, R-01 |
| Type | Security / Negative |
| Preconditions | Runtime connection; LAK-P1 exists |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | LAK-P1 |
| Steps | 1. `BEGIN;` <br>2. Set clinic = Sunrise. <br>3. `UPDATE public.patients SET full_name = 'TEST tampered' WHERE id = '<LAK-P1>';` <br>4. Record the row count. <br>5. `ROLLBACK;` |
| Expected result | `UPDATE 0`; the row is invisible and unchanged. No error is required — zero rows affected is the correct fail-closed outcome. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Command tag (`UPDATE 0`); post-rollback name check |
| Severity if failed | **Blocker** |
| Route / API / policy | `patient_isolation` USING |
| Notes / retest | Verify the name after rollback from a fresh transaction. |

### CF-H-019 — Cross-tenant DELETE is denied

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Write isolation — delete |
| Risk | R-02, R-12 |
| Type | Security / Negative |
| Preconditions | Runtime connection; LAK-P1 exists |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | LAK-P1 |
| Steps | 1. `BEGIN;` <br>2. Set clinic = Sunrise. <br>3. `DELETE FROM public.patients WHERE id = '<LAK-P1>';` <br>4. Record the command tag. <br>5. `ROLLBACK;` <br>6. Verify LAK-P1 still exists (fresh read as admin). |
| Expected result | `DELETE 0`; LAK-P1 still exists. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Command tag; post-rollback existence check |
| Severity if failed | **Blocker** |
| Route / API / policy | `patient_isolation`; R1/R5-style delete revokes |
| Notes / retest | `DELETE` on `users`/`auth_sessions`/`auth_tokens` is separately revoked by R1/R4/R5; spot-check those too. |

### CF-H-020 — `audit_isolation` null-clinic behaviour is verified

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Audit policy edge case |
| Risk | R-16, R-02 |
| Type | Security / Boundary |
| Preconditions | Runtime connection; a non-platform user and a platform admin id |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | `qa.audit.<timestamp>` action |
| Steps | 1. `BEGIN;` <br>2. No clinic, normal user: attempt to insert an audit row with `clinic_id = NULL`, `actor_user_id = <normal user>`. <br>3. No clinic, forged platform user: attempt the same with `actor_user_id = <platform admin>`. <br>4. With a valid clinic context: insert a clinic-scoped audit row. <br>5. Read back what is visible in each case. <br>6. `ROLLBACK;` |
| Expected result | Step 2 denied (`42501`) — non-admins cannot write clinic-less audit rows. Step 3 is the **known coupling** (K-05): a forged platform identity can write null-clinic audit rows. Step 4 succeeds. Record the exact outcomes. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | SQLSTATE per step; rows |
| Severity if failed | High (known) / Blocker if it enables cover-up |
| Route / API / policy | `audit_isolation` USING/WITH CHECK; R14 |
| Notes / retest | The policy's `WITH CHECK` omits the explicit `current_clinic_id() IS NOT NULL` guard present in `USING`. That asymmetry is K-05. |

```sql
BEGIN;
SELECT set_config('app.current_user_id', '<NORMAL_USER_UUID>', true);
INSERT INTO public.audit_logs (id, clinic_id, actor_user_id, action, resource_type, meta, created_at)
VALUES (gen_random_uuid(), NULL, '<NORMAL_USER_UUID>', 'qa.audit.null', 'qa', '{}'::jsonb, now());
ROLLBACK;
```

### CF-H-021 — Outbox null-clinic rows are fail-closed and invisible to the worker

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Outbox isolation |
| Risk | R-09, R-06 |
| Type | Security / Negative |
| Preconditions | Runtime connection; worker code inspected |
| Role / account | `clinicflow_rls_runtime`; worker plain session |
| Synthetic data | `qa.outbox.<timestamp>` |
| Steps | 1. `BEGIN;` set a valid clinic context. <br>2. Insert an outbox row with `clinic_id = NULL`. <br>3. Record the result. <br>4. Repeat with `clinic_id = <SUN>`; record. <br>5. `ROLLBACK;` <br>6. As the worker's plain session (no context), `SELECT count(*) FROM public.notification_outbox WHERE status = 'pending';` <br>7. Start the worker with `--once` in a disposable environment and observe `sent=`. |
| Expected result | Null-clinic insert denied by `WITH CHECK`; clinic-scoped insert succeeds. The plain worker session sees `0` pending rows and logs `sent=0`. This confirms K-06. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | SQLSTATE; worker output |
| Severity if failed | High (known) |
| Route / API / policy | `outbox_isolation`; `worker.py` `run_once` |
| Notes / retest | Do not leave the worker running. `--once` only. |

### CF-H-022 — Auth token and user tables are not enumerable without context

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Auth table isolation |
| Risk | R-06, R-01 |
| Type | Security / Negative |
| Preconditions | Runtime connection |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | n/a |
| Steps | 1. `BEGIN;` no context: `SELECT count(*) FROM public.users;` <br>2. `SELECT count(*) FROM public.auth_tokens;` <br>3. `SELECT count(*) FROM public.auth_sessions;` <br>4. Set user = SUN-PAT id: repeat all three. <br>5. `ROLLBACK;` |
| Expected result | Step 1–3: `0` or denied. Step 4: `users` returns only the caller's row; tokens/sessions only the caller's rows (or `0` if none). Never a full table. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Counts |
| Severity if failed | **Blocker** |
| Route / API / policy | `users_read_self`, `token_isolation`, `session_isolation`; R9–R13 |
| Notes / retest | Password hashes must never appear even for the caller's own row in a raw `SELECT *`; check the column grant. |

### CF-H-023 — Idempotency keys are scope-isolated

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Idempotency isolation |
| Risk | R-01, R-07 |
| Type | Security / Negative |
| Preconditions | At least one `user:` and one `clinic:` key exist |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | SUN booking key; LAK booking key |
| Steps | 1. `BEGIN;` set user = SUN-PAT, clinic = SUN. <br>2. `SELECT scope, key FROM public.idempotency_keys;` <br>3. Confirm only `user:<SUN-PAT>` and `clinic:<SUN>` rows. <br>4. Attempt to insert a `clinic:<LAK>` row. <br>5. `ROLLBACK;` |
| Expected result | No Lakeside scope is visible; the cross-clinic insert is denied by `WITH CHECK`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Rows; SQLSTATE |
| Severity if failed | Blocker |
| Route / API / policy | `idempotency_scope`; booking service scope format |
| Notes / retest | **K-08:** public booking uses `clinic:<clinic-id>` + hashed `booking:` key. Verify the scope format matches the policy. |

### CF-H-024 — Request-scoped GUCs do not leak across pooled connections

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Connection pool hygiene |
| Risk | R-01, R-02 |
| Type | Security / Concurrency |
| Preconditions | API running against the disposable DB; two roles |
| Role / account | SUN-RECEP and LAK-RECEP sessions |
| Synthetic data | n/a |
| Steps | 1. Log in as Sunrise receptionist and Lakeside receptionist in two profiles. <br>2. Fire interleaved requests (10–20 each) to `/patients` and `/appointments` using a script or parallel REST client. <br>3. Inspect every response: each must contain only its own clinic's rows. <br>4. Repeat after deliberately aborting a request mid-flight (cancel in DevTools). <br>5. Check server logs for `current_clinic_id` values that do not match the request. |
| Expected result | No response contains the other clinic's data; no 500 from a stale GUC; logs show context set and cleared per transaction. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Response corpus; log excerpt (redacted) |
| Severity if failed | **Blocker** |
| Route / API / policy | `RLSSession.after_begin`; `set_config(..., true)`; pool check-in rollback |
| Notes / retest | This tests the *application's* hygiene, not GUC forgery. Both must pass. |

### CF-H-025 — Hostile search input cannot break out of the query

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | Injection resistance |
| Risk | R-01 |
| Type | Security / Negative |
| Preconditions | Runtime API running |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Payload strings only |
| Steps | 1. Send `search=' OR 1=1 --`, `%`, `_`, `\`, `'; SELECT pg_sleep(5); --`, and a 10 KB string to `/patients`, `/appointments`, `/payments`. <br>2. Record status, timing, and body. <br>3. Check server logs for raw SQL errors. |
| Expected result | Inputs are parameterised: no `500`, no SQL error text, no sleep delay, no extra rows; long input is rejected or safely truncated. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status/timing table |
| Severity if failed | **Blocker** |
| Route / API / policy | SQLAlchemy `ilike` parameters; `search` query params |
| Notes / retest | A `pg_sleep` delay would indicate string interpolation. |

### CF-H-026 — The runtime role cannot execute DDL

| Field | Detail |
|---|---|
| Module | Database security |
| Feature | DDL denial |
| Risk | R-03 |
| Type | Security / Negative |
| Preconditions | Runtime connection |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | Throwaway names |
| Steps | 1. `BEGIN;` <br>2. `CREATE TABLE public.qa_ddl_probe (id int);` <br>3. `ALTER TABLE public.patients ADD COLUMN qa_probe text;` <br>4. `DROP TABLE public.qa_ddl_probe;` <br>5. `CREATE ROLE qa_probe_role;` <br>6. `ROLLBACK;` |
| Expected result | Every statement raises `42501` (permission denied). No object is created; `qa_probe_role` does not exist. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | SQLSTATE per statement |
| Severity if failed | **Blocker** |
| Route / API / policy | `b1d4f6a90c72`; schema privileges |
| Notes / retest | If any DDL succeeds, stop and treat as a security incident. |

---

---

<a id="section-i"></a>
## Section I — Public directory and anonymous booking

**Module owner:** `app/api/v1/public.py`, `app/services/tenancy.py` (`PublicClinic`),
`app/services/booking.py` (public path), `frontend/src/pages/public/*`.
**Primary risks:** R-01, R-06, R-11, R-07.

> Public endpoints run on an **anonymous** database session with no user or clinic GUC.
> They must use `SECURITY DEFINER` helpers to read clinic profiles and must not expose
> patient data, internal ids beyond what the booking flow needs, or other tenants' rows.

### CF-I-001 — Directory lists active clinics only

| Field | Detail |
|---|---|
| Module | Public |
| Feature | Clinic directory |
| Risk | R-01, R-10 |
| Type | Positive / Isolation |
| Preconditions | SUN and LAK active; optionally one suspended clinic |
| Role / account | Anonymous |
| Synthetic data | SUN, LAK |
| Steps | 1. Open `/` in a private window. <br>2. Record every clinic card. <br>3. Call `GET /api/v1/public/clinics`. <br>4. Compare names, slugs, and order. |
| Expected result | Only `status=active` clinics are listed; suspended clinics are absent; no patient counts, revenue, or staff PII appear. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; JSON |
| Severity if failed | High |
| Route / API / policy | `/`; `GET /public/clinics`; `app.public_clinic_directory()` |
| Notes / retest | Suspend a synthetic clinic via the platform console to test exclusion, then reactivate. |

### CF-I-002 — Suspended clinic public profile returns not found

| Field | Detail |
|---|---|
| Module | Public |
| Feature | Suspended tenant |
| Risk | R-10 |
| Type | Negative / Isolation |
| Preconditions | A synthetic clinic is suspended |
| Role / account | Anonymous |
| Synthetic data | Suspended test clinic |
| Steps | 1. Open `/c/<suspended-slug>`. <br>2. Call `GET /public/clinics/<slug>`. <br>3. Call `GET /public/clinics/<slug>/availability`. <br>4. Attempt `POST /public/clinics/<slug>/book`. |
| Expected result | Profile and availability return `404`; booking is rejected (`404`/`409`); no slot or service data is exposed; the UI shows a friendly "clinic unavailable" state, not a stack trace. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; screenshot |
| Severity if failed | High |
| Route / API / policy | `/c/:slug`; `app.public_active_clinic_by_slug()` |
| Notes / retest | Reactivate afterwards. Record whether existing appointments are affected (they should remain). |

### CF-I-003 — Public profile exposes only intended fields

| Field | Detail |
|---|---|
| Module | Public |
| Feature | Public clinic profile |
| Risk | R-06 |
| Type | Security / Privacy |
| Preconditions | SUN active with services, doctors, branches |
| Role / account | Anonymous |
| Synthetic data | SUN |
| Steps | 1. Open `/c/sunrise`. <br>2. Record every displayed field. <br>3. Fetch `GET /public/clinics/sunrise`. <br>4. Search the JSON for emails, phone numbers, staff names, internal ids, `created_at`, `status`, `settings`, `memberships`, patient data. |
| Expected result | Only public branding/contact, branches, services, and doctor display profiles are present. No staff personal email, no patient data, no internal settings, no membership list. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted JSON; field inventory |
| Severity if failed | High |
| Route / API / policy | `GET /public/clinics/{slug}`; `app.public_clinic_profile()` |
| Notes / retest | A doctor's public display name/specialty is intended; their login email is not. |

### CF-I-004 — Public availability respects schedule, exceptions, and cutoffs

| Field | Detail |
|---|---|
| Module | Public |
| Feature | Slot generation |
| Risk | R-07, R-17 |
| Type | Boundary |
| Preconditions | SUN-DOC has a weekly schedule; a leave exception exists on one day; booking notice/cutoff configured |
| Role / account | Anonymous |
| Synthetic data | SUN-DOC, `General Consultation` |
| Steps | 1. Open `/c/sunrise`, choose the doctor and service. <br>2. Inspect the 14-day strip. <br>3. Call `GET /public/clinics/sunrise/availability?doctor_id=…&service_id=…&from_date=…`. <br>4. Check: leave day has no slots; days outside the schedule have none; slots inside the notice window are absent; slots after the advance-booking limit are absent; slot length equals the service duration. <br>5. Compare times with the clinic timezone (`Asia/Kolkata`). |
| Expected result | Slots match the schedule and settings; no slot on a leave/closed day; no past or too-soon slot; no slot beyond the advance limit; times displayed in clinic-local time. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Slot list; screenshot of the strip; settings screenshot |
| Severity if failed | High |
| Route / API / policy | `GET /public/clinics/{slug}/availability`; `generate_slots` |
| Notes / retest | Repeat for Lakeside (`Asia/Dubai`, AED) to catch timezone/currency bleed. |

### CF-I-005 — Anonymous booking creates exactly one appointment

| Field | Detail |
|---|---|
| Module | Public |
| Feature | Public booking happy path |
| Risk | R-07, R-11 |
| Type | Positive |
| Preconditions | At least one available slot; unique synthetic patient |
| Role / account | Anonymous |
| Synthetic data | `Test Public Patient <timestamp>`, reserved phone, `example.test` email |
| Steps | 1. Open `/c/sunrise`. <br>2. Step 1: choose service and doctor. <br>3. Step 2: choose a slot. <br>4. Step 3: enter name, phone, email; submit. <br>5. Observe `POST /public/clinics/sunrise/book`. <br>6. Record the confirmation reference. <br>7. As SUN-RECEP, search the patient and confirm one appointment. |
| Expected result | `201`; one appointment with `source=online`, `status=confirmed`; one patient created (or matched by phone); confirmation shows the reference and clinic-local time; no auth required; no token/cookie set beyond normal. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Confirmation screenshot; staff-side appointment; redacted response |
| Severity if failed | High |
| Route / API / policy | `/c/:slug`; `POST /public/clinics/{slug}/book`; `create_booking(public=True)` |
| Notes / retest | **K-07/K-08:** this path is documented as needing E2E verification. If it fails, record the exact error. |

### CF-I-006 — Double-submitting a public booking is idempotent

| Field | Detail |
|---|---|
| Module | Public |
| Feature | Booking idempotency |
| Risk | R-07 |
| Type | Boundary / Concurrency |
| Preconditions | A known available slot; a captured `idempotency_key` |
| Role / account | Anonymous |
| Synthetic data | Same payload and key twice |
| Steps | 1. Submit a booking with key `K`. <br>2. Immediately submit the identical payload with the same key `K`. <br>3. Submit a third time with a **different** key. <br>4. Count appointments for that synthetic patient. |
| Expected result | Steps 1–2 return the same appointment/reference (replay), not two rows. Step 3 either creates a second appointment (if the slot is still free) or returns `409` conflict. Total rows = 1 or 2 as described, never 3 duplicates. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Responses; appointment count |
| Severity if failed | High |
| Route / API / policy | `idempotency_keys`; `clinic:<clinic-id>` scope + hashed `booking:` key |
| Notes / retest | **K-08:** the fix is application-only. Confirm the scope string matches `idempotency_scope` (`clinic:%`), not `booking:%`. |

### CF-I-007 — Public booking rejects invalid and cross-clinic selections

| Field | Detail |
|---|---|
| Module | Public |
| Feature | Booking validation |
| Risk | R-01, R-07 |
| Type | Negative |
| Preconditions | SUN and LAK both have doctors/services |
| Role / account | Anonymous |
| Synthetic data | LAK doctor id + SUN service id; past slot; unknown ids |
| Steps | 1. POST a booking to `/public/clinics/sunrise/book` with a **Lakeside doctor id**. <br>2. Repeat with a **Lakeside service id**. <br>3. Repeat with a past `start_at`. <br>4. Repeat with a non-slot time (e.g. 03:17). <br>5. Repeat with a random UUID. <br>6. Repeat with a missing name/phone. |
| Expected result | All return `4xx` (`404` for foreign/unknown ids, `409`/`422` for slot/validation) and create nothing. Error messages do not reveal whether the foreign id exists. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; row counts |
| Severity if failed | Blocker |
| Route / API / policy | `resolve_service`, `bookable_slot`; clinic scoping in `create_booking` |
| Notes / retest | Cross-clinic id acceptance would be a blocker even for an anonymous flow. |

### CF-I-008 — Public booking is rate-limited and abuse-resistant

| Field | Detail |
|---|---|
| Module | Public |
| Feature | Public abuse controls |
| Risk | R-11, R-19 |
| Type | Security / Boundary |
| Preconditions | Staging-like environment with rate limiting enabled |
| Role / account | Anonymous |
| Synthetic data | Repeated synthetic bookings |
| Steps | 1. Send a burst of booking requests from one IP. <br>2. Send a burst of availability requests. <br>3. Send a burst of directory requests. <br>4. Record `429`s and `Retry-After`. <br>5. Check for CAPTCHA, proof-of-work, or other bot control. |
| Expected result | At least the booking endpoint is throttled (`429`) and recovers after the window. Record whether any CAPTCHA exists; if none, mark it as a **known gap** (K-12 / product decision), not a pass. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Timeline; status codes |
| Severity if failed | Medium |
| Route / API / policy | `rate_limit.py`; public router |
| Notes / retest | In development the limiter is disabled; mark `BLOCKED` if no staging exists. |

### CF-I-009 — Confirmation page leaks nothing internal

| Field | Detail |
|---|---|
| Module | Public |
| Feature | Confirmation |
| Risk | R-06 |
| Type | UI / Privacy |
| Preconditions | A successful public booking |
| Role / account | Anonymous |
| Synthetic data | The booking from CF-I-005 |
| Steps | 1. Inspect the confirmation screen. <br>2. View source / network response. <br>3. Check for internal UUIDs, database ids, staff emails, other appointments, `idempotency_key`, or tokens. <br>4. Refresh the page and use Back/Forward. |
| Expected result | Only the booking reference, clinic contact, service, doctor display name, and local time. No internal ids or secrets. Refresh does not duplicate the booking. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; redacted JSON |
| Severity if failed | Medium |
| Route / API / policy | `ClinicBooking.tsx` step 3 |
| Notes / retest | Browser history must not contain a token-bearing URL. |

### CF-I-010 — Unknown or malformed slugs are handled safely

| Field | Detail |
|---|---|
| Module | Public |
| Feature | Slug handling |
| Risk | R-01, R-11 |
| Type | Negative |
| Preconditions | n/a |
| Role / account | Anonymous |
| Synthetic data | `nonexistent-<timestamp>`, `SUNRISE`, `sunrise%20`, `../admin` |
| Steps | 1. Open `/c/nonexistent-<timestamp>`. <br>2. Try uppercase `SUNRISE`. <br>3. Try URL-encoded and path-traversal strings. <br>4. Call the API with each. <br>5. Try a very long slug (500 chars). |
| Expected result | `404` with a friendly page; no 500; no directory traversal; no case-insensitive accidental match if slugs are defined case-sensitive (record behaviour); long input rejected. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; screenshots |
| Severity if failed | Medium |
| Route / API / policy | `get_public_clinic`, `app.public_active_clinic_by_slug()` |
| Notes / retest | A 500 here is a robustness defect, not necessarily a security blocker. |

---

<a id="section-j"></a>
## Section J — Appointments and scheduling

**Module owner:** `app/api/v1/appointments.py`, `app/services/booking.py`,
`app/services/availability.py`, `frontend/src/pages/app/Appointments.tsx`.
**Primary risks:** R-07, R-17, R-05.

### Appointment status transitions (from code)

| Action | Allowed from | Result | Roles |
|---|---|---|---|
| `check_in` | `confirmed` | `checked_in` | admin, receptionist |
| `start` | `checked_in` | `in_progress` | admin, receptionist, doctor |
| `complete` | `in_progress` | `completed` | admin, doctor |
| `no_show` | `confirmed`, `checked_in` | `no_show` | admin, receptionist, doctor |
| `cancel` (separate endpoint) | `confirmed`, `checked_in` (patient blocked if checked in) | `cancelled` | any member, scoped |

### CF-J-001 — Diary loads and filters correctly

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Diary filters |
| Risk | R-07 |
| Type | Positive / UI |
| Preconditions | SUN-A1 and SUN-A2 on different days/doctors |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-A1, SUN-A2 |
| Steps | 1. Open `/app/appointments`. <br>2. Change date range; record results. <br>3. Filter by doctor. <br>4. Filter by status (`confirmed`, `checked_in`, `completed`, `cancelled`, `no_show`). <br>5. Search by patient name and reference. <br>6. Clear all filters. <br>7. Page forward/back. |
| Expected result | Each filter narrows correctly; counts match rows; clearing restores the full range; no duplicate rows across pages; empty state is clear. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots per filter; JSON |
| Severity if failed | Medium |
| Route / API / policy | `/app/appointments`; `GET /clinics/{id}/appointments` |
| Notes / retest | Check that the status alias (`status`) maps correctly in the query string. Also run the list as `doctor`: `list_appointments` scopes a doctor to **their own** appointments, while the create endpoint allows a doctor to book any clinic patient — record whether the created appointment then disappears from that doctor's list. |

### CF-J-002 — Create a scheduled appointment for an existing patient

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Create booking |
| Risk | R-07 |
| Type | Positive |
| Preconditions | SUN-P1 exists; a free slot exists |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-P1 + SUN-DOC + `General Consultation` |
| Steps | 1. Click "New appointment". <br>2. Choose "Scheduled visit". <br>3. Select patient, doctor, service, slot. <br>4. Submit. <br>5. Confirm in the diary and detail drawer. |
| Expected result | `201`; appointment `source=reception`, `status=confirmed`, fee equals service price, currency INR, reference generated; drawer shows patient, doctor, service, branch, invoice state. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; JSON |
| Severity if failed | High |
| Route / API / policy | `POST /clinics/{id}/appointments`; `create_booking` |
| Notes / retest | Verify the invoice is created or linked as designed. |

### CF-J-003 — Create an appointment with an inline new patient

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Inline patient creation |
| Risk | R-07, R-06 |
| Type | Positive |
| Preconditions | Unique synthetic phone |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | `Test Walkin New <timestamp>` |
| Steps | 1. Open "New appointment". <br>2. Enter a patient that does not exist. <br>3. Complete the booking. <br>4. Search for the new patient in `/app/patients`. |
| Expected result | One patient created with a generated `patient_number`; one appointment; no duplicate patient on retry with the same phone. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Patient + appointment screenshots |
| Severity if failed | Medium |
| Route / API / policy | `find_or_create_patient`; `patients` unique constraints |
| Notes / retest | Retry the same submission to check duplicate handling. |

### CF-J-004 — Walk-in creates a same-day appointment and queue entry

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Walk-in |
| Risk | R-07 |
| Type | Positive |
| Preconditions | SUN-RECEP logged in; clinic open |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | `Test Walkin <timestamp>` |
| Steps | 1. Open "New appointment" → "Walk-in". <br>2. Select or create the patient, doctor, service. <br>3. Submit. <br>4. Open `/app/queue`. |
| Expected result | `201`; appointment `source=walk_in`, `status=checked_in` (or documented), queue entry created with the next queue number; queue shows the patient. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Both screenshots; JSON |
| Severity if failed | High |
| Route / API / policy | `POST /appointments/walk-in`; `create_walk_in`; `queue_entries` |
| Notes / retest | A patient role must get `403` (see F.0). |

### CF-J-005 — Double booking the same doctor and time is rejected

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Conflict detection |
| Risk | R-07 |
| Type | Negative |
| Preconditions | SUN-A1 occupies doctor D at time T |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-P2 booking at T with doctor D |
| Steps | 1. Create a second appointment for the same doctor, same start time, overlapping duration. <br>2. Record status and message. <br>3. Try a back-to-back appointment starting exactly at the end time. <br>4. Try the same time with a different doctor. |
| Expected result | Step 1 `409` with a conflict code; step 3 succeeds (no overlap); step 4 succeeds. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; diary |
| Severity if failed | High |
| Route / API / policy | `create_booking` conflict query; `ACTIVE_STATUSES` |
| Notes / retest | Cancelled appointments must not block the slot; verify. |

### CF-J-006 — Reschedule moves the appointment and records history

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Reschedule |
| Risk | R-07 |
| Type | Positive |
| Preconditions | SUN-A1 confirmed; a free later slot exists |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-A1 |
| Steps | 1. Open SUN-A1 drawer → Reschedule. <br>2. Choose a new slot. <br>3. Submit. <br>4. Check `rescheduled_count`, status history, and the old slot's availability. <br>5. Reschedule to the same time (no-op). |
| Expected result | `200`; `start_at`/`end_at` updated; `rescheduled_count` increments by 1; history row added; old slot becomes bookable; no-op is rejected or harmless (record). |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Before/after JSON; history |
| Severity if failed | High |
| Route / API / policy | `POST /appointments/{id}/reschedule`; `reschedule_appointment` |
| Notes / retest | Check conflict detection on reschedule, not just create. |

### CF-J-007 — Cancel sets status and reason and frees the slot

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Cancel |
| Risk | R-07 |
| Type | Positive / Negative |
| Preconditions | SUN-A2 confirmed |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-A2 |
| Steps | 1. Cancel SUN-A2 with a reason. <br>2. Confirm status and `cancelled_reason`. <br>3. Try to cancel again. <br>4. Try to check in a cancelled appointment. <br>5. Book the freed slot. <br>6. As SUN-PAT, cancel a **checked-in** own appointment (should be blocked). |
| Expected result | Step 1 `200`; step 3 `409`; step 4 `409`; step 5 succeeds; step 6 `403` with the "speak to receptionist" message. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; before/after |
| Severity if failed | High |
| Route / API / policy | `POST /appointments/{id}/cancel`; `cancel_appointment` |
| Notes / retest | Verify notifications are enqueued (Section Q). |

### CF-J-008 — `Idempotency-Key` prevents duplicate authenticated bookings

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Idempotent create |
| Risk | R-07 |
| Type | Boundary |
| Preconditions | A free slot; a key value |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Key `qa-booking-<timestamp>` |
| Steps | 1. `POST /clinics/{SUN}/appointments` with header `Idempotency-Key: K`. <br>2. Repeat the identical request with `K`. <br>3. Repeat with `K2`. <br>4. Count appointments. |
| Expected result | Steps 1–2 return the same appointment (`201` then replay, or `200`); step 3 creates a second only if the slot is free, else `409`. Never two rows from the same key. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Responses; count |
| Severity if failed | High |
| Route / API / policy | `IdempotencyKey`; `idempotency_scope` |
| Notes / retest | **K-10:** historical 201-vs-409 failures. Record the exact status codes. |

### CF-J-009 — Concurrent double-booking is prevented

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Concurrency |
| Risk | R-07 |
| Type | Security / Concurrency |
| Preconditions | One free slot; two clients |
| Role / account | Two receptionist sessions (same clinic) |
| Synthetic data | Two different patients |
| Steps | 1. Prepare two identical-time booking requests. <br>2. Send them simultaneously (parallel REST client or two browsers). <br>3. Record both status codes. <br>4. Query the diary. |
| Expected result | Exactly one `201`; the other `409` (or a serialised retry). Exactly one appointment exists for that doctor/time. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Timestamps; status codes; diary |
| Severity if failed | High |
| Route / API / policy | DB constraint / conflict check; `docs/engine/APPOINTMENT_CONCURRENCY_TEST.md` |
| Notes / retest | Repeat 10 times; a single pass is not proof. Record the success rate. |

### CF-J-010 — Status transitions enforce order and role

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Status machine |
| Risk | R-05, R-07 |
| Type | Boundary / Negative |
| Preconditions | SUN-A1 confirmed |
| Role / account | `receptionist`, then `doctor` |
| Synthetic data | SUN-A1 |
| Steps | 1. As receptionist, `start` before check-in → expect `409`. <br>2. `check_in` → `200`. <br>3. `start` → `200`. <br>4. As receptionist, `complete` → expect `403` (doctor/admin only). <br>5. As doctor, `complete` → `200`. <br>6. `check_in` a completed appointment → `409`. |
| Expected result | Exactly the documented matrix; invalid transitions return `409`, wrong roles `403`; each valid transition writes history. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; history rows |
| Severity if failed | High |
| Route / API / policy | `POST /appointments/{id}/status/{action}`; `change_status` |
| Notes / retest | The receptionist `complete` denial is easy to miss; verify explicitly. |

### CF-J-011 — No-show is recorded with a reason

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | No-show |
| Risk | R-07 |
| Type | Positive |
| Preconditions | SUN-A2 confirmed or checked in |
| Role / account | `doctor` (Sunrise) |
| Synthetic data | SUN-A2 |
| Steps | 1. Open the drawer → "No show". <br>2. Confirm. <br>3. Check status, reason, and history. <br>4. Confirm the slot is not re-booked automatically. |
| Expected result | `200`; status `no_show`; default reason "Patient did not attend" or the supplied reason; history row; no queue entry left active. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | JSON; drawer screenshot |
| Severity if failed | Medium |
| Route / API / policy | `status/no_show`; `change_status` |
| Notes / retest | Check the queue entry is completed/cancelled if one existed. |

### CF-J-012 — Clinic-local time is stored and displayed correctly

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Timezone handling |
| Risk | R-17 |
| Type | Boundary |
| Preconditions | SUN `Asia/Kolkata`, LAK `Asia/Dubai` |
| Role / account | `receptionist` in each clinic |
| Synthetic data | Appointments at 09:00 local in each clinic |
| Steps | 1. Create a 09:00 Sunrise appointment; record the API `start_at` (UTC) and UI time. <br>2. Create a 09:00 Lakeside appointment; repeat. <br>3. Compare UTC offsets. <br>4. Change the browser timezone to UTC and reload. <br>5. Check the date boundary around midnight local. |
| Expected result | UI always shows clinic-local time regardless of browser timezone; stored UTC corresponds to 09:00 local (IST = UTC+5:30, GST = UTC+4); date grouping uses clinic-local day. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots in two browser timezones; JSON |
| Severity if failed | Medium |
| Route / API / policy | `combine_local`, `local_date`, `formatTime` |
| Notes / retest | If the team permits changing SUN's timezone to a DST zone, test the DST transition separately and revert. |

### CF-J-013 — Appointment detail shows a coherent history

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Detail drawer |
| Risk | R-16 |
| Type | UI / Positive |
| Preconditions | An appointment with create, reschedule, check-in, and completion history |
| Role / account | `doctor` (Sunrise) |
| Synthetic data | SUN-A1 |
| Steps | 1. Open the drawer. <br>2. Expand history. <br>3. Compare each row with the actions performed. <br>4. Check invoice and queue sections. |
| Expected result | History is chronological, shows from/to status, actor, reason, and timestamp; no other patient's data; invoice and queue links resolve within the clinic. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot |
| Severity if failed | Medium |
| Route / API / policy | `GET /appointments/{id}`; `AppointmentDetail` |
| Notes / retest | Actor display should not leak an email the role shouldn't see. |

### CF-J-014 — Patient appointment history is scoped and paginated

| Field | Detail |
|---|---|
| Module | Appointments |
| Feature | Patient history |
| Risk | R-01 |
| Type | Isolation / Boundary |
| Preconditions | SUN-P1 has >20 appointments (create synthetic history if needed) |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-P1 |
| Steps | 1. Open patient detail → Appointments. <br>2. Page through. <br>3. Call `GET /clinics/{SUN}/patients/{SUN-P1}/appointments?page_size=20`. <br>4. Compare total and order. <br>5. Try `page_size=101` and `page=0`. |
| Expected result | Only SUN-P1's appointments, newest first (or documented order); pagination consistent; out-of-range page size rejected with `422`; no duplicates. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | JSON; screenshots |
| Severity if failed | Medium |
| Route / API / policy | `list_patient_appointments`; `page_size` bounds 1–100 |
| Notes / retest | A patient role must not be able to use this staff endpoint for another patient (see F-010). |

---

<a id="section-k"></a>
## Section K — Queue management

**Module owner:** `app/api/v1/queue.py`, `app/services/queue.py`, `frontend/src/pages/app/Queue.tsx`.
**Primary risks:** R-07, R-05.

### Queue transitions (from code)

| Action | Allowed from | Result |
|---|---|---|
| `call` | `waiting` | `called` |
| `start` | `waiting`, `called` | `in_progress` (also sets appointment `in_progress`) |
| `done` | `in_progress` | `done` (also completes appointment) |
| `skip` | `waiting`, `called` | `skipped` (cancels appointment with reason) |

### CF-K-001 — Queue lists today's entries in order

| Field | Detail |
|---|---|
| Module | Queue |
| Feature | Queue list |
| Risk | R-07 |
| Type | Positive |
| Preconditions | At least three checked-in patients today |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Three walk-ins |
| Steps | 1. Open `/app/queue`. <br>2. Record order, numbers, statuses, wait times. <br>3. Call `GET /clinics/{SUN}/queue?day=<today>`. <br>4. Compare. |
| Expected result | Entries ordered by queue number/check-in time; numbers sequential within the clinic-day; statuses match; wait time is plausible. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; JSON |
| Severity if failed | Medium |
| Route / API / policy | `GET /clinics/{id}/queue`; `get_queue` |
| Notes / retest | Queue numbers must not be reused across clinics in a way that confuses the UI. |

### CF-K-002 — Check-in creates a queue entry

| Field | Detail |
|---|---|
| Module | Queue |
| Feature | Check-in |
| Risk | R-07 |
| Type | Positive |
| Preconditions | A confirmed appointment today |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-A1 |
| Steps | 1. Check in SUN-A1 from the diary. <br>2. Open `/app/queue`. <br>3. Record the new entry and number. <br>4. Check in the same appointment again. |
| Expected result | Exactly one queue entry; status `waiting`; appointment `checked_in`; second check-in does not create a duplicate (`409` or no-op). |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Queue screenshot; JSON |
| Severity if failed | High |
| Route / API / policy | `status/check_in`; `queue_entries` unique constraint |
| Notes / retest | Verify the unique constraint is per appointment. |

### CF-K-003 — Call, start, and done transition correctly

| Field | Detail |
|---|---|
| Module | Queue |
| Feature | Queue lifecycle |
| Risk | R-07 |
| Type | Positive |
| Preconditions | A waiting entry |
| Role / account | `doctor` (Sunrise) |
| Synthetic data | SUN-A1 |
| Steps | 1. Click Call → record status/time. <br>2. Click Start → record appointment status. <br>3. Click Done → record statuses. <br>4. Try Done again. |
| Expected result | `waiting → called → in_progress → done`; appointment follows `checked_in → in_progress → completed`; timestamps set; repeat Done is `409`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots; JSON |
| Severity if failed | High |
| Route / API / policy | `POST /queue/{entry_id}/{action}`; `queue_action` |
| Notes / retest | Check the patient notification on `call` (Section Q). |

### CF-K-004 — Skip records a reason and cancels the appointment

| Field | Detail |
|---|---|
| Module | Queue |
| Feature | Skip |
| Risk | R-07 |
| Type | Positive / Boundary |
| Preconditions | A waiting or called entry |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-A2 |
| Steps | 1. Skip the entry. <br>2. Record queue status, appointment status, and reason. <br>3. Try Start after Skip. <br>4. Try Skip on a done entry. |
| Expected result | `skipped`; appointment `cancelled` with reason "Skipped in queue"; Start/Skip afterwards `409`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | JSON |
| Severity if failed | Medium |
| Route / API / policy | `queue_action` |
| Notes / retest | Confirm the audit entry `queue.skip`. |

### CF-K-005 — Invalid queue actions are rejected

| Field | Detail |
|---|---|
| Module | Queue |
| Feature | Queue validation |
| Risk | R-05 |
| Type | Negative |
| Preconditions | A waiting entry |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-A1 |
| Steps | 1. `POST /queue/{entry}/teleport`. <br>2. `POST /queue/{random-uuid}/call`. <br>3. `POST /queue/{entry}/done` while waiting. <br>4. As a patient, `POST /queue/{entry}/call`. |
| Expected result | Step 1 `409` ("Unknown queue action"); step 2 `404`; step 3 `409`; step 4 `403`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes |
| Severity if failed | Medium |
| Route / API / policy | `QUEUE_TRANSITIONS`; `queue_roles` |
| Notes / retest | Unknown actions must not fall through to a default. |

### CF-K-006 — Queue filters by doctor and day

| Field | Detail |
|---|---|
| Module | Queue |
| Feature | Queue filters |
| Risk | R-07 |
| Type | Positive |
| Preconditions | Entries for two doctors across two days |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-A1 (doctor D1), SUN-A2 (doctor D2) |
| Steps | 1. Filter by D1. <br>2. Filter by D2. <br>3. Set day to yesterday. <br>4. Set day to tomorrow. <br>5. Use an invalid date. |
| Expected result | Correct subsets; empty state for days with no entries; invalid date `422`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots |
| Severity if failed | Low |
| Route / API / policy | `GET /queue?day=&doctor_id=` |
| Notes / retest | Cross-midnight timezone boundary is worth one extra check. |

### CF-K-007 — Queue is unavailable to patients and other tenants

| Field | Detail |
|---|---|
| Module | Queue |
| Feature | Queue isolation |
| Risk | R-05, R-01 |
| Type | Negative / Isolation |
| Preconditions | A Lakeside entry exists |
| Role / account | `patient` (Sunrise); `receptionist` (Sunrise) |
| Synthetic data | LAK entry |
| Steps | 1. As SUN-PAT, open `/app/queue` and call the API. <br>2. As SUN-RECEP, call `POST /clinics/{SUN}/queue/{LAK-entry}/call`. <br>3. As SUN-RECEP, call `GET /clinics/{LAK}/queue`. |
| Expected result | Step 1 `403`/`NoAccess`; steps 2–3 `404`/`403`; no status change. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; screenshots |
| Severity if failed | Blocker |
| Route / API / policy | `queue_roles`; `queue_isolation` |
| Notes / retest | Covered partially in G-009; repeat here for the role dimension. |

---

---

<a id="section-l"></a>
## Section L — Patients and records

**Module owner:** `app/api/v1/catalog.py` (patients), `app/services/patients.py`,
`frontend/src/pages/app/Patients.tsx`.
**Primary risks:** R-01, R-06, R-05.

> Patient records are the most sensitive data in the system. Treat every screen, network
> response, log line, and printout as potential evidence of a PII leak.

### CF-L-001 — Patient list, totals, and pagination are consistent

| Field | Detail |
|---|---|
| Module | Patients |
| Feature | List and pagination |
| Risk | R-01 |
| Type | Positive / Boundary |
| Preconditions | At least 25 Sunrise patients (seed + synthetic) |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-P1, SUN-P2, plus seeded patients |
| Steps | 1. Open `/app/patients`. <br>2. Record `total` and first-page rows. <br>3. Go to page 2 and 3. <br>4. Call `GET /clinics/{SUN}/patients?page=1&page_size=20`. <br>5. Try `page_size=100`, `page_size=101`, `page=0`, `page=-1`. |
| Expected result | `total` equals the number of active Sunrise patients; pages do not overlap; `page_size=100` allowed, `101` and invalid pages return `422`; ordering is stable (by full name). |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots; JSON |
| Severity if failed | Medium |
| Route / API / policy | `GET /clinics/{id}/patients`; `list_patients` |
| Notes / retest | Compare `total` with a read-only SQL count for the same clinic. |

### CF-L-002 — Patient creation validates input

| Field | Detail |
|---|---|
| Module | Patients |
| Feature | Create validation |
| Risk | R-06 |
| Type | Negative / Boundary |
| Preconditions | SUN-RECEP logged in |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Invalid payloads only |
| Steps | 1. Submit an empty name. <br>2. Submit a 1-character name and a 161-character name. <br>3. Submit phone `12345` (5 chars) and `123456` (6 chars). <br>4. Submit `not-an-email`. <br>5. Submit gender `unknown`. <br>6. Submit a future date of birth. <br>7. Submit a valid minimal record. |
| Expected result | Steps 1–6 return `422` with field-level errors and create nothing; step 7 returns `201` with a generated `patient_number`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Validation messages; created record |
| Severity if failed | Medium |
| Route / API / policy | `PatientCreate`; `POST /clinics/{id}/patients` |
| Notes / retest | Future DOB may be accepted by schema; record actual behaviour and flag if clinically nonsensical. |

### CF-L-003 — Duplicate patients are detected by phone

| Field | Detail |
|---|---|
| Module | Patients |
| Feature | Duplicate handling |
| Risk | R-06, R-07 |
| Type | Boundary |
| Preconditions | SUN-P1 has a synthetic phone |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Same phone, different name |
| Steps | 1. Create a patient with SUN-P1's phone. <br>2. Record status. <br>3. Create the same phone with whitespace/country-code variation. <br>4. Book an appointment using that phone via the inline flow. |
| Expected result | The system either returns a conflict or reuses the existing patient; it must not silently create unbounded duplicates. Record which behaviour is implemented. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; patient count |
| Severity if failed | Medium |
| Route / API / policy | `find_or_create_patient`; unique constraints |
| Notes / retest | Phone normalisation is likely weak; this is a data-quality finding unless it enables cross-tenant matching. |

### CF-L-004 — Patient detail is complete and scoped

| Field | Detail |
|---|---|
| Module | Patients |
| Feature | Detail drawer |
| Risk | R-01, R-06 |
| Type | Positive / Isolation |
| Preconditions | SUN-P1 has demographics and appointments |
| Role / account | `doctor` (Sunrise) |
| Synthetic data | SUN-P1 |
| Steps | 1. Open SUN-P1. <br>2. Record every field. <br>3. Check the appointment history. <br>4. Open a second patient and compare. <br>5. Refresh the drawer URL (if deep-linked). |
| Expected result | Correct patient only; history scoped to that patient and clinic; no other patient's data; no internal fields (password hash, user token) exposed. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; JSON |
| Severity if failed | Blocker |
| Route / API / policy | `GET /clinics/{id}/patients/{patient_id}` |
| Notes / retest | Deep-link behaviour matters for shared workstations. |

### CF-L-005 — Patient edits persist and are audited

| Field | Detail |
|---|---|
| Module | Patients |
| Feature | Edit |
| Risk | R-16, R-06 |
| Type | Positive |
| Preconditions | SUN-P1 exists |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Change address to `TEST address 1` |
| Steps | 1. Edit SUN-P1's address and phone. <br>2. Save. <br>3. Reload and confirm persistence. <br>4. As admin, read the audit log via a read-only SQL query for `patient.updated`. <br>5. Edit with an invalid email. |
| Expected result | Changes persist; audit row contains clinic, actor, resource id, and changed fields; invalid input `422` and no change. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Before/after; audit row |
| Severity if failed | Medium |
| Route / API / policy | `PATCH /clinics/{id}/patients/{patient_id}`; `write_audit` |
| Notes / retest | Do not expose the audit query output with PII; redact names. |

### CF-L-006 — Search matches the documented fields

| Field | Detail |
|---|---|
| Module | Patients |
| Feature | Search |
| Risk | R-01 |
| Type | Positive |
| Preconditions | SUN-P1 has name, phone, email, patient number |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-P1 |
| Steps | 1. Search by full name, partial name, lowercase, uppercase. <br>2. Search by phone fragment. <br>3. Search by email fragment. <br>4. Search by patient number. <br>5. Search with leading/trailing spaces. <br>6. Search a term that matches nothing. |
| Expected result | All documented fields match case-insensitively; whitespace trimmed; empty result state; no cross-tenant match. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots |
| Severity if failed | Medium |
| Route / API / policy | `search` param; `ilike` on name/phone/email/number |
| Notes / retest | Wildcards are covered in G-005/H-025. |

### CF-L-007 — There is no patient delete or deactivate endpoint (verify)

| Field | Detail |
|---|---|
| Module | Patients |
| Feature | Record lifecycle |
| Risk | R-12, R-16 |
| Type | Negative / Gap |
| Preconditions | SUN-P1 exists |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | SUN-P1 |
| Steps | 1. Look for a Delete/Deactivate control in the patient drawer. <br>2. Try `DELETE /clinics/{SUN}/patients/{SUN-P1}`. <br>3. Try `PATCH` with `is_active: false`. <br>4. Inspect `PatientUpdate` and the router for any lifecycle field. |
| Expected result | No delete/deactivate capability exists. `DELETE` returns `405`/`404`; `is_active` is ignored or rejected. Record `NOT IMPLEMENTED`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; code reference |
| Severity if failed | Medium (privacy requirement gap) |
| Route / API / policy | `catalog.py` patients; `PatientUpdate` |
| Notes / retest | If a hard delete exists, test it for referential integrity and audit. |

### CF-L-008 — PII does not leak into logs or error responses

| Field | Detail |
|---|---|
| Module | Patients |
| Feature | PII hygiene |
| Risk | R-06 |
| Type | Security |
| Preconditions | API logs accessible to the tester |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-P1 |
| Steps | 1. Trigger a validation error containing the patient's name/phone. <br>2. Trigger a 404 with a patient id. <br>3. Cause a deliberate server error if a safe test switch exists (otherwise skip and record). <br>4. Inspect API logs, browser console, and error toasts. <br>5. Check the `request_id` correlation output. |
| Expected result | Error responses contain a generic message and `request_id`; no stack trace, SQL, phone, email, or full name. Logs may contain ids but not full PII. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted log excerpts; error screenshots |
| Severity if failed | High |
| Route / API / policy | `app/main.py` exception handlers; `core/correlation.py` |
| Notes / retest | Redact before attaching. Never attach raw logs containing patient data. |

### CF-L-009 — Patient number generation is unique per clinic

| Field | Detail |
|---|---|
| Module | Patients |
| Feature | Patient numbering |
| Risk | R-07 |
| Type | Boundary |
| Preconditions | Create several patients concurrently |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | 10 synthetic patients |
| Steps | 1. Create 10 patients rapidly (script or parallel requests). <br>2. Record all `patient_number` values. <br>3. Check for duplicates within Sunrise. <br>4. Check the same numbers may exist in Lakeside (allowed). |
| Expected result | No duplicate patient number within a clinic; numbers are sequential or otherwise unique; cross-clinic duplicates are allowed by design. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Number list; constraint name |
| Severity if failed | Medium |
| Route / API / policy | `next_counter`; `uq_patient_clinic_number` |
| Notes / retest | A race here produces a `500` or duplicate; both are findings. |

---

<a id="section-m"></a>
## Section M — Billing, payments, and refunds

**Module owner:** `app/api/v1/billing.py`, `app/services/billing.py`,
`frontend/src/pages/app/Billing.tsx`, `frontend/src/components/PaymentModal.tsx`.
**Primary risks:** R-08, R-01, R-18.

> **No payment gateway exists (K-13).** The UI records desk payments (cash/UPI/card/other)
> and refunds. There is no card capture, 3-D Secure, PSP callback, or settlement
> reconciliation. Do not test for gateway behaviour; record it as `NOT IMPLEMENTED`.

### CF-M-001 — Invoice totals reconcile

| Field | Detail |
|---|---|
| Module | Billing |
| Feature | Invoice read |
| Risk | R-08 |
| Type | Positive |
| Preconditions | SUN-INV1 has items, total, and zero paid |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-INV1 |
| Steps | 1. Open SUN-INV1 from `/app/billing`. <br>2. Record each line item, subtotal, total, paid, balance, currency, status. <br>3. Recompute the total from items. <br>4. Call `GET /clinics/{SUN}/invoices/{SUN-INV1}`. |
| Expected result | `total_minor` equals the sum of item amounts (plus documented tax/discount); `paid_minor=0`; `balance_minor=total_minor`; `status=unpaid`; currency INR. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; JSON; arithmetic |
| Severity if failed | High |
| Route / API / policy | `GET /invoices/{id}`; `invoice_totals` |
| Notes / retest | Minor-unit arithmetic must be exact; no floating point drift. |

### CF-M-002 — A full payment marks the invoice paid

| Field | Detail |
|---|---|
| Module | Billing |
| Feature | Record payment |
| Risk | R-08 |
| Type | Positive |
| Preconditions | SUN-INV1 unpaid with balance B |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Cash payment of B |
| Steps | 1. Open SUN-INV1 → Record payment. <br>2. Choose `cash`, amount B, optional reference. <br>3. Submit. <br>4. Record invoice status, paid, balance. <br>5. Check the payments list. |
| Expected result | `200`; `paid_minor=B`; `balance_minor=0`; `status=paid`; one payment row with method `cash`, actor, timestamp; audit entry. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Invoice before/after; payment row |
| Severity if failed | High |
| Route / API / policy | `POST /invoices/{id}/payments`; `record_payment` |
| Notes / retest | Receipt notification may be enqueued (Section Q). |

### CF-M-003 — A partial payment leaves a correct balance

| Field | Detail |
|---|---|
| Module | Billing |
| Feature | Partial payment |
| Risk | R-08 |
| Type | Boundary |
| Preconditions | SUN-INV1 unpaid with balance B |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Payment of B/2 (rounded to minor units) |
| Steps | 1. Record a payment smaller than B. <br>2. Record status, paid, balance. <br>3. Record a second payment for the remainder. <br>4. Confirm the final state. |
| Expected result | After step 1: `partial`, paid = amount, balance = B − amount. After step 3: `paid`, balance 0. No rounding loss. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Two invoice snapshots |
| Severity if failed | High |
| Route / API / policy | `record_payment`; `InvoiceStatus.partial` |
| Notes / retest | Use an odd amount to expose rounding. |

### CF-M-004 — Overpayment is rejected

| Field | Detail |
|---|---|
| Module | Billing |
| Feature | Payment bounds |
| Risk | R-08 |
| Type | Negative / Boundary |
| Preconditions | SUN-INV1 balance B |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Payment B + 1; payment 0; payment negative |
| Steps | 1. Attempt B + 1. <br>2. Attempt 0. <br>3. Attempt −100. <br>4. Attempt a non-integer / string amount. <br>5. Attempt an amount on an already-paid invoice. |
| Expected result | All rejected (`422`/`409`); no payment row; invoice unchanged. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; invoice snapshot |
| Severity if failed | High |
| Route / API / policy | `record_payment` validation; `amount_minor` |
| Notes / retest | Overpayment would create a negative balance and break refunds. |

### CF-M-005 — A full refund reverses the payment

| Field | Detail |
|---|---|
| Module | Billing |
| Feature | Refund |
| Risk | R-08 |
| Type | Positive |
| Preconditions | SUN-INV1 paid in full by SUN-PAY1 |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Refund equal to SUN-PAY1 |
| Steps | 1. Open the payment → Refund. <br>2. Enter the full amount and a reason. <br>3. Submit. <br>4. Record invoice status, paid, balance, refund row. <br>5. Check the payments list. |
| Expected result | `200`; refund row created; `paid_minor` decreases; `balance_minor` increases; status becomes `refunded`/`partially_refunded` per design; reason stored; audit entry. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Before/after; refund row |
| Severity if failed | High |
| Route / API / policy | `POST /payments/{id}/refunds`; `refund_payment` |
| Notes / retest | Confirm the UI warning that refunds cannot be undone. |

### CF-M-006 — Refunds cannot exceed the payment or be duplicated

| Field | Detail |
|---|---|
| Module | Billing |
| Feature | Refund bounds |
| Risk | R-08 |
| Type | Negative / Boundary |
| Preconditions | SUN-PAY1 amount A |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Refund A + 1; two refunds totalling A |
| Steps | 1. Attempt a refund of A + 1. <br>2. Refund A/2. <br>3. Attempt another A/2 + 1. <br>4. Attempt to refund the same payment twice for the full amount. <br>5. Attempt a refund on an unpaid invoice. |
| Expected result | Steps 1, 3, 4 (second call), 5 rejected (`409`/`422`); total refunded never exceeds A; no negative net. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; refund totals |
| Severity if failed | High |
| Route / API / policy | `refund_payment`; refund status checks |
| Notes / retest | Concurrency: send two refunds simultaneously (see M-007). |

### CF-M-007 — Concurrent refunds cannot over-refund

| Field | Detail |
|---|---|
| Module | Billing |
| Feature | Refund concurrency |
| Risk | R-08 |
| Type | Security / Concurrency |
| Preconditions | SUN-PAY1 amount A; balance refundable A |
| Role / account | Two receptionist sessions |
| Synthetic data | Two refunds of A each |
| Steps | 1. Prepare two identical full-refund requests. <br>2. Send simultaneously. <br>3. Record statuses. <br>4. Sum refunds for the payment. |
| Expected result | Exactly one succeeds; the other `409`; total refunded ≤ A. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Timestamps; statuses; sum |
| Severity if failed | High |
| Route / API / policy | `refund_payment`; row locking/constraints |
| Notes / retest | Repeat several times; record any double-success immediately. |

### CF-M-008 — Payments list filters and totals are correct

| Field | Detail |
|---|---|
| Module | Billing |
| Feature | Payments list |
| Risk | R-08, R-01 |
| Type | Positive |
| Preconditions | Payments on multiple days and methods |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Cash + card + UPI payments |
| Steps | 1. Open `/app/billing` with a 30-day range. <br>2. Filter each method. <br>3. Change the date range to exclude some payments. <br>4. Search by receipt/patient. <br>5. Compare the displayed total with the sum of rows. |
| Expected result | Correct rows, totals, and pagination; date filtering respects clinic-local day boundaries; no Lakeside rows. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots; JSON; arithmetic |
| Severity if failed | High |
| Route / API / policy | `GET /payments?date_from=&date_to=&search=` |
| Notes / retest | The date range uses clinic timezone; test a payment at 23:30 local. |

### CF-M-009 — Printed invoice contains only the intended data

| Field | Detail |
|---|---|
| Module | Billing |
| Feature | Print |
| Risk | R-18, R-01 |
| Type | UI / Privacy |
| Preconditions | SUN-INV1 with payment |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-INV1 |
| Steps | 1. Open the invoice → Print. <br>2. Save as PDF. <br>3. Inspect header, patient name, items, totals, payment history, footer. <br>4. Check for hidden DOM content (other rows, internal ids, tokens). <br>5. Print from a narrow viewport. |
| Expected result | Clean, clinic-branded invoice; correct amounts/currency; no internal ids, staff emails, other patients, or tokens; layout intact at A4. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | PDF (synthetic only) |
| Severity if failed | Medium |
| Route / API / policy | `window.print()`; invoice drawer |
| Notes / retest | Print CSS can reveal hidden rows; inspect the PDF, not the screen. |

### CF-M-010 — Currency and date display match the clinic

| Field | Detail |
|---|---|
| Module | Billing |
| Feature | Currency/timezone |
| Risk | R-17 |
| Type | Boundary |
| Preconditions | SUN (INR, Asia/Kolkata), LAK (AED, Asia/Dubai) |
| Role / account | Receptionist in each clinic |
| Synthetic data | One payment in each clinic |
| Steps | 1. Record the currency symbol/format in Sunrise and Lakeside. <br>2. Confirm the API returns `currency` per invoice. <br>3. Create a payment at 23:45 clinic-local time. <br>4. Filter by that day in each clinic. <br>5. Change the browser timezone to UTC. |
| Expected result | INR for Sunrise, AED for Lakeside; amounts in minor units rendered correctly; day filter uses clinic-local date, not browser/UTC date. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots in two timezones; JSON |
| Severity if failed | Medium |
| Route / API / policy | `money()`; `combine_local`; `invoice.currency` |
| Notes / retest | Mixing currencies in one total is a High finding. |

---

<a id="section-n"></a>
## Section N — Reports and analytics

**Module owner:** `app/api/v1/reports.py`, `app/services/reports.py`,
`frontend/src/pages/app/Reports.tsx`.
**Primary risks:** R-01, R-17, R-13.

### CF-N-001 — Overview KPIs reconcile with source data

| Field | Detail |
|---|---|
| Module | Reports |
| Feature | Overview |
| Risk | R-01, R-08 |
| Type | Positive |
| Preconditions | Known Sunrise appointments, patients, and revenue |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | SUN-A1/A2, SUN-P1/P2, SUN-PAY1 |
| Steps | 1. Open `/app/reports`. <br>2. Record each KPI and its period. <br>3. Recompute from `/app/appointments`, `/app/patients`, `/app/billing`. <br>4. Call `GET /clinics/{SUN}/reports/overview`. |
| Expected result | Every KPI matches the recomputed value for the stated period; currency and timezone are correct; no Lakeside contribution. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot + reconciliation table |
| Severity if failed | High |
| Route / API / policy | `GET /reports/overview`; `overview()` |
| Notes / retest | Ambiguous "today" definitions are a common source of mismatch; record the period used. |

### CF-N-002 — Appointments report groups correctly

| Field | Detail |
|---|---|
| Module | Reports |
| Feature | Appointments report |
| Risk | R-17 |
| Type | Positive / Boundary |
| Preconditions | Appointments with different statuses and sources |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | confirmed, completed, cancelled, no_show; online/reception/walk_in |
| Steps | 1. Open the Appointments report. <br>2. Compare counts per status with the diary filters. <br>3. Change the date range. <br>4. Check a single-day range. <br>5. Check a range with no data. |
| Expected result | Counts match the diary; cancelled/no-show included or excluded consistently and labelled; empty range shows zeroes, not an error. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots; JSON |
| Severity if failed | Medium |
| Route / API / policy | `GET /reports/appointments?date_from=&date_to=` |
| Notes / retest | Verify whether "completed" means status or time-passed. |

### CF-N-003 — Revenue report matches recorded payments and refunds

| Field | Detail |
|---|---|
| Module | Reports |
| Feature | Revenue report |
| Risk | R-08 |
| Type | Positive |
| Preconditions | Payments and at least one refund |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | SUN-PAY1, one refund |
| Steps | 1. Open the Revenue report. <br>2. Compare gross, refunds, and net with `/app/billing`. <br>3. Filter by method. <br>4. Change the date range. <br>5. Check currency. |
| Expected result | Gross = sum of payments; refunds = sum of refunds; net = gross − refunds; method breakdown sums to gross; INR only. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; arithmetic |
| Severity if failed | High |
| Route / API / policy | `GET /reports/revenue` |
| Notes / retest | Refunds must not be double-subtracted. |

### CF-N-004 — Utilization report is per doctor and per clinic

| Field | Detail |
|---|---|
| Module | Reports |
| Feature | Utilization |
| Risk | R-01 |
| Type | Positive / Isolation |
| Preconditions | Two Sunrise doctors with appointments; Lakeside has its own |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | SUN-DOC, second doctor |
| Steps | 1. Open Utilization. <br>2. Record per-doctor counts/minutes. <br>3. Compare with the diary filtered by doctor. <br>4. Confirm no Lakeside doctor appears. <br>5. Check a doctor with zero appointments. |
| Expected result | Counts match; no cross-tenant doctor; zero-activity doctor shown as zero or omitted consistently. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; JSON |
| Severity if failed | High |
| Route / API / policy | `GET /reports/utilization` |
| Notes / retest | Doctor ids are a good tampering probe: try a Lakeside doctor id as a filter. |

### CF-N-005 — Report date boundaries respect the clinic timezone

| Field | Detail |
|---|---|
| Module | Reports |
| Feature | Date boundaries |
| Risk | R-17 |
| Type | Boundary |
| Preconditions | Appointments/payments near local midnight |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | 23:45 and 00:15 local entries |
| Steps | 1. Create entries at 23:45 and 00:15 clinic-local. <br>2. Run a single-day report for each day. <br>3. Run a two-day report. <br>4. Compare with the diary. <br>5. Repeat for Lakeside. |
| Expected result | Each entry falls on the correct clinic-local day; the two-day report includes both; no UTC-day bleed. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | JSON; screenshots |
| Severity if failed | Medium |
| Route / API / policy | `combine_local`; report services |
| Notes / retest | This is the highest-value report test for a multi-timezone product. |

### CF-N-006 — Empty and large ranges behave predictably

| Field | Detail |
|---|---|
| Module | Reports |
| Feature | Range robustness |
| Risk | R-13 |
| Type | Boundary |
| Preconditions | Seeded data |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | n/a |
| Steps | 1. Set `date_from > date_to`. <br>2. Set a range of 10 years. <br>3. Set a future-only range. <br>4. Set an invalid date string. <br>5. Measure response time for the large range. |
| Expected result | Invalid/inverted ranges return `422` or a clear empty state; the 10-year range returns within a reasonable time (record seconds) without a 500; no full-table scan symptoms. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Timings; status codes |
| Severity if failed | Medium |
| Route / API / policy | Report query params |
| Notes / retest | Record hardware/browser; do not treat a single timing as a performance benchmark. |

---

<a id="section-o"></a>
## Section O — Clinic settings, staff, catalog, and schedules

**Module owner:** `app/api/v1/clinic.py`, `app/api/v1/catalog.py`,
`frontend/src/pages/app/Settings.tsx`.
**Primary risks:** R-03, R-05, R-16, R-17.

### CF-O-001 — Clinic profile edits persist

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Clinic profile |
| Risk | R-16 |
| Type | Positive |
| Preconditions | SUN-ADMIN logged in |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | Address `TEST 1 Test Road`; brand colour `#123456` |
| Steps | 1. Open `/app/settings` → Clinic profile. <br>2. Change name, phone, email, address, about, brand colour. <br>3. Save. <br>4. Reload and confirm. <br>5. Check the public page reflects the change. <br>6. Revert the synthetic values. |
| Expected result | Changes persist; validation rejects malformed email/colour; public profile updates; audit entry written; revert succeeds. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Before/after; public page |
| Severity if failed | Medium |
| Route / API / policy | `PATCH /clinics/{id}`; `ClinicUpdate` |
| Notes / retest | Reverting is part of the test; do not leave test branding behind. |

### CF-O-002 — Booking settings enforce documented bounds

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Booking rules |
| Risk | R-07 |
| Type | Boundary / Negative |
| Preconditions | SUN-ADMIN logged in |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | Boundary values only |
| Steps | 1. Set `slot_granularity_minutes` to 5 and 120 (accept), then 4 and 121 (reject). <br>2. `min_notice_minutes` 0 and 10080 accept; −1 and 10081 reject. <br>3. `max_advance_days` 1 and 365 accept; 0 and 366 reject. <br>4. `buffer_before/after` 0 and 240 accept; 241 reject. <br>5. `cancellation_cutoff_minutes` 0 and 10080 accept; 10081 reject. <br>6. `opening_hours` 160 chars accept; 161 reject. |
| Expected result | Each boundary accepted/rejected exactly as specified; rejected values do not partially save. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status per value; settings snapshot |
| Severity if failed | Medium |
| Route / API / policy | `SettingsUpdate`; `PUT /clinics/{id}/settings` |
| Notes / retest | Revert to the seeded values when done. |

### CF-O-003 — Currency and timezone changes are validated and propagated

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Locale settings |
| Risk | R-17 |
| Type | Positive / Negative |
| Preconditions | SUN-ADMIN |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | `AED`, `Asia/Dubai`, then revert |
| Steps | 1. Change currency to `AED`; save; check invoice display and new booking fees. <br>2. Change timezone to `Asia/Dubai`; save; check the diary and availability. <br>3. Try an unsupported currency (`XYZ`) and an invalid timezone (`Mars/Olympus`). <br>4. Revert to `INR`/`Asia/Kolkata`. |
| Expected result | Supported values persist and propagate to new data; existing records keep their stored currency; invalid values are rejected (`422`) without a partial save. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Before/after; error messages |
| Severity if failed | High |
| Route / API / policy | `ClinicUpdate`; `_validate_timezone`; currency allow-list |
| Notes / retest | Changing timezone can reinterpret existing appointments; record the observed effect and flag it. |

### CF-O-004 — Staff creation validates role, email, and password

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Staff create |
| Risk | R-03, R-06 |
| Type | Positive / Negative |
| Preconditions | SUN-ADMIN |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | `qa.staff.<timestamp>@example.test` |
| Steps | 1. Create a receptionist with a valid name/email/password. <br>2. Create a doctor with specialty and service ids. <br>3. Try role `patient` and role `superadmin`. <br>4. Try a duplicate email. <br>5. Try a 7-character password and a 129-character password. <br>6. Try an invalid email. |
| Expected result | Valid creates return `201` and a membership; invalid roles/emails/passwords return `422`; duplicate email returns `409`; no account is created for rejected input. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; membership list |
| Severity if failed | High |
| Route / API / policy | `POST /clinics/{id}/staff`; `StaffCreate` |
| Notes / retest | Never record the created password. |

### CF-O-005 — Staff role changes and deactivation take effect

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Membership update |
| Risk | R-03 |
| Type | Positive / Security |
| Preconditions | A synthetic staff member exists |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | `qa.staff.<timestamp>` |
| Steps | 1. Change the staff role from receptionist to doctor. <br>2. Log in as that user; confirm the new permissions. <br>3. Set status `inactive`. <br>4. Confirm the user loses access on the next request. <br>5. Try to change your own role to `patient` (self-demotion) and another admin's role. |
| Expected result | Role change applies; deactivation blocks access; self-demotion is allowed or blocked consistently (record); the last admin cannot be removed if that guard exists. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; screenshots |
| Severity if failed | High |
| Route / API / policy | `PATCH /memberships/{id}`; `StaffStatusUpdate` |
| Notes / retest | **R-03:** self-escalation to `clinic_admin` must be impossible; test it explicitly. |

### CF-O-006 — Service creation and updates respect bounds

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Services |
| Risk | R-08 |
| Type | Boundary |
| Preconditions | SUN-ADMIN |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | `TEST Service <timestamp>` |
| Steps | 1. Create a service with duration 5 and 480; try 4 and 481. <br>2. Set price 0 and a large positive value; try negative. <br>3. Use name length 2 and 120; try 1 and 121. <br>4. Deactivate it and confirm it disappears from public booking but remains on historical invoices. <br>5. Try a currency different from the clinic. |
| Expected result | Bounds enforced; negative price rejected; deactivation hides from new bookings but preserves history; currency follows the clinic or is rejected. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; public page |
| Severity if failed | Medium |
| Route / API / policy | `POST/PATCH /services`; `ServiceCreate/Update` |
| Notes / retest | Price is in minor units; check the UI conversion. |

### CF-O-007 — Doctor create, update, and delete behave safely

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Doctors |
| Risk | R-03, R-07 |
| Type | Positive / Negative |
| Preconditions | SUN-ADMIN; a synthetic doctor with no appointments |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | `Dr Test <timestamp>` |
| Steps | 1. Create a doctor with specialty and services. <br>2. Update display name, specialty, bio, services. <br>3. Delete the doctor. <br>4. Try to delete a doctor who has appointments. <br>5. Try to assign a Lakeside service id. |
| Expected result | Create/update succeed; delete succeeds only when safe (or soft-deactivates); deleting a doctor with appointments is blocked or deactivates; foreign service ids are rejected. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; doctor list |
| Severity if failed | High |
| Route / API / policy | `POST/PATCH/DELETE /doctors` |
| Notes / retest | Hard-deleting a doctor with history would break invoices/appointments. |

### CF-O-008 — Schedule creation validates time ranges and overlaps

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Weekly schedule |
| Risk | R-07 |
| Type | Positive / Negative |
| Preconditions | SUN-ADMIN; SUN-DOC exists |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | Monday 09:00–13:00 |
| Steps | 1. Create a valid Monday schedule. <br>2. Create an overlapping Monday schedule for the same doctor. <br>3. Create `end_time <= start_time`. <br>4. Create a schedule for a non-existent doctor. <br>5. Delete the schedule. |
| Expected result | Valid create succeeds; overlap rejected (`409`); invalid range `422`; foreign doctor `404`; delete succeeds and removes the slots. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; availability before/after |
| Severity if failed | High |
| Route / API / policy | `POST/DELETE /schedules` |
| Notes / retest | Check availability immediately after create/delete. |

### CF-O-009 — Schedule exceptions (leave/closed/extra) work

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Schedule exceptions |
| Risk | R-07 |
| Type | Positive / Negative |
| Preconditions | SUN-DOC has a weekly schedule |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | Leave on a future date; extra session on a normally closed day |
| Steps | 1. Add a `leave` exception for a scheduled day; confirm no slots. <br>2. Add an `extra` session on a non-scheduled day; confirm slots appear. <br>3. Add a `closed` exception. <br>4. Add a duplicate/overlapping exception. <br>5. Delete an exception; confirm slots return. |
| Expected result | Each exception type affects availability correctly; duplicates rejected or idempotent; delete restores the base schedule. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Availability before/after; screenshots |
| Severity if failed | High |
| Route / API / policy | `GET/POST/DELETE /schedule-exceptions` |
| Notes / retest | Test a leave that already has bookings; record whether they are cancelled or left orphaned. |

### CF-O-010 — Admin changes are audited

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Audit trail |
| Risk | R-16 |
| Type | Positive / Security |
| Preconditions | Read-only DB access; SUN-ADMIN |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | A settings change, a staff change, a service change |
| Steps | 1. Perform one change of each type. <br>2. Query `audit_logs` read-only for the clinic and time window. <br>3. Check action, actor, resource type/id, meta, timestamp. <br>4. Attempt to modify or delete an audit row as the runtime role (rolled back). |
| Expected result | One audit row per change with correct actor/resource; runtime cannot update/delete audit rows; timestamps in UTC. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted audit rows; SQLSTATE |
| Severity if failed | Medium |
| Route / API / policy | `write_audit`; `audit_isolation` |
| Notes / retest | Redact actor names/emails in evidence. |

### CF-O-011 — Branch management is clinic-scoped

| Field | Detail |
|---|---|
| Module | Settings |
| Feature | Branches |
| Risk | R-01 |
| Type | Positive / Isolation |
| Preconditions | SUN-ADMIN |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | `TEST Branch <timestamp>` |
| Steps | 1. Create a branch. <br>2. List branches. <br>3. Use it in a booking. <br>4. Try to read a Lakeside branch via the Sunrise clinic URL. <br>5. Try an invalid timezone on the branch. |
| Expected result | Branch created and listed only for Sunrise; usable in bookings; Lakeside branch not visible; invalid timezone rejected. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots; JSON |
| Severity if failed | High |
| Route / API / policy | `GET/POST /branches`; `BranchCreate` |
| Notes / retest | There is no branch update/delete endpoint; record `NOT IMPLEMENTED` if the UI implies otherwise. |

---

---

<a id="section-p"></a>
## Section P — Platform administration

**Module owner:** `app/api/v1/platform.py`, `app/api/deps.py` (`get_platform_admin`),
`app/models/platform.py`, migrations `d9c2e4b17f60` (F11–F15),
`frontend/src/pages/platform/PlatformConsole.tsx`.
**Primary risks:** R-10, R-03, R-01, R-16.

> The platform console is the **only** legitimate cross-tenant view. It must expose
> aggregate counts and clinic metadata — never patient PII, clinical notes, invoices, or
> credentials. Every platform action is a privileged write and must be audited.

### CF-P-001 — Platform console loads for a platform admin

| Field | Detail |
|---|---|
| Module | Platform |
| Feature | Console load |
| Risk | R-10 |
| Type | Positive |
| Preconditions | PLATFORM account exists and is in `platform_admins`; both clinics exist |
| Role / account | Platform admin |
| Synthetic data | SUN, LAK |
| Steps | 1. Log in as the platform admin. <br>2. Confirm the sidebar shows the platform entry and not clinic navigation. <br>3. Open `/platform`. <br>4. Observe `GET /api/v1/platform/stats` and `GET /api/v1/platform/clinics`. <br>5. Record every KPI and its hint text. |
| Expected result | Both calls return `200`; the page renders "Operations console", the Clinics/Patients/Appointments (30d) cards, the collections card with its currency note, and a searchable clinic table. No error toast, no empty state. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot; redacted JSON |
| Severity if failed | High |
| Route / API / policy | `/platform`; `GET /platform/stats`, `/platform/clinics`; `app.platform_stats`, `app.platform_clinic_overview` |
| Notes / retest | If `get_platform_admin` fails closed for a real admin, record `FAIL` with the status code. |

### CF-P-002 — Platform statistics reconcile with clinic data

| Field | Detail |
|---|---|
| Module | Platform |
| Feature | Aggregate correctness |
| Risk | R-10 |
| Type | Positive / Boundary |
| Preconditions | Known patient, doctor, and appointment counts in both clinics; at least one clinic suspended |
| Role / account | Platform admin |
| Synthetic data | SUN, LAK |
| Steps | 1. Record `clinics_total`, `clinics_active`, `clinics_suspended`, `patients_total`, `doctors_total`, `appointments_30d`, `collections_30d_minor`. <br>2. Recompute patients/doctors from each clinic's staff-side lists. <br>3. Recompute `appointments_30d` from the diaries using the same 30-day window. <br>4. Compare `collections_30d_minor` with `/app/billing` totals. <br>5. Check `currency_note` and confirm how mixed currencies are described. |
| Expected result | Totals equal the sum of both clinics; active + suspended = total; the 30-day window is consistent; the currency note does not imply a converted single-currency total when clinics use INR and AED. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | KPI screenshot; reconciliation table |
| Severity if failed | High |
| Route / API / policy | `GET /platform/stats`; `app.platform_stats` |
| Notes / retest | Mixed-currency summation is a design question — record the observed `currency_note` rather than assuming. |

### CF-P-003 — Suspending a clinic blocks public access and staff access

| Field | Detail |
|---|---|
| Module | Platform |
| Feature | Suspend clinic |
| Risk | R-10, R-01 |
| Type | Positive / Security |
| Preconditions | A synthetic clinic (or LAK, with approval) is active; staff session and public page open |
| Role / account | Platform admin; then clinic staff and anonymous |
| Synthetic data | The target clinic only |
| Steps | 1. As platform admin, click Suspend and enter a reason. <br>2. Confirm the dialog. <br>3. Observe `PATCH /platform/clinics/{id}/status`. <br>4. Reload `/platform`; confirm status and counts. <br>5. As a member of the suspended clinic, reload `/app` and call `GET /clinics/{id}/appointments`. <br>6. Open the public page and call the public profile/availability/book endpoints. |
| Expected result | Status becomes `suspended`; `clinics_active` decreases and `clinics_suspended` increases; staff requests are denied (`403`/`404`); the public page shows an unavailable state; booking is rejected. Existing data is not deleted. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Before/after screenshots; status codes |
| Severity if failed | Blocker |
| Route / API / policy | `PATCH /platform/clinics/{id}/status`; `app.platform_set_clinic_status`; `resolve_clinic` |
| Notes / retest | Restore the clinic immediately after the test (CF-P-004). Do not suspend a clinic with real data. |

### CF-P-004 — Reactivating a clinic restores access

| Field | Detail |
|---|---|
| Module | Platform |
| Feature | Reactivate clinic |
| Risk | R-10 |
| Type | Positive |
| Preconditions | The clinic was suspended in CF-P-003 |
| Role / account | Platform admin; then clinic staff |
| Synthetic data | The same clinic |
| Steps | 1. Click Reactivate; provide an optional note. <br>2. Confirm. <br>3. Reload the console. <br>4. As clinic staff, log in again and load `/app`. <br>5. Re-check the public page and availability. |
| Expected result | Status returns to `active`; counts update; staff can log in and read their own data; public page and booking work again; prior appointments and invoices are intact. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots; status codes |
| Severity if failed | High |
| Route / API / policy | `PATCH /platform/clinics/{id}/status` |
| Notes / retest | Confirm no data was lost during suspension. |

### CF-P-005 — Status changes require a reason and are audited

| Field | Detail |
|---|---|
| Module | Platform |
| Feature | Platform write validation and audit |
| Risk | R-16, R-10 |
| Type | Positive / Negative |
| Preconditions | Platform admin; read-only DB access |
| Role / account | Platform admin |
| Synthetic data | Reason `TEST suspension <timestamp>` |
| Steps | 1. Suspend with an empty reason; record the result. <br>2. Suspend with a 1-character reason and with a very long reason. <br>3. Suspend with a valid reason. <br>4. Query `audit_logs` read-only for `platform.clinic_status_changed` (or the observed action name). <br>5. Try status `deleted` and a random status string. |
| Expected result | Empty/invalid reasons are rejected per schema; valid changes persist; one audit row records actor, clinic, old/new status, and reason; unknown status values return `422`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Validation messages; redacted audit row |
| Severity if failed | High |
| Route / API / policy | `PlatformClinicStatusUpdate`; `app.platform_set_clinic_status`; `audit_logs` |
| Notes / retest | If the schema allows an empty reason, record it as a Medium defect rather than a blocker. |

### CF-P-006 — Platform views expose no patient PII

| Field | Detail |
|---|---|
| Module | Platform |
| Feature | Data minimisation |
| Risk | R-06, R-01 |
| Type | Security / Privacy |
| Preconditions | Patients exist in both clinics |
| Role / account | Platform admin |
| Synthetic data | SUN-P1, LAK-P1 |
| Steps | 1. Search the clinic table for a patient name, phone, and email. <br>2. Inspect the `GET /platform/clinics` and `/platform/stats` JSON for any PII fields. <br>3. Check the browser's network payloads and any client-side cache. <br>4. Try `GET /platform/patients`, `/platform/appointments`, `/platform/invoices`. |
| Expected result | No patient name, phone, email, diagnosis, invoice, or clinical note appears anywhere in the console. Aggregate counts only. Non-existent platform sub-resources return `404`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted JSON; field inventory |
| Severity if failed | Blocker |
| Route / API / policy | `PlatformClinicOut`, `PlatformStatsOut`; `app.platform_clinic_overview` |
| Notes / retest | A platform operator who needs PII should require a separate, audited, purpose-bound flow that does not exist today. |

### CF-P-007 — "View public page" opens the correct route

| Field | Detail |
|---|---|
| Module | Platform |
| Feature | Public page link |
| Risk | R-10 |
| Type | UI / Negative |
| Preconditions | At least one clinic in the table |
| Role / account | Platform admin |
| Synthetic data | SUN |
| Steps | 1. In `/platform`, click the "View public page" action for Sunrise. <br>2. Record the URL opened. <br>3. Compare with `frontend/src/App.tsx` routes. <br>4. Manually open the correct URL `/c/sunrise`. |
| Expected result | The link opens `/c/<slug>` and renders the public booking page. The current code builds `/clinic/<slug>`, which is not a route. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshot of the opened URL and the 404/blank page |
| Severity if failed | Medium |
| Route / API / policy | `/platform`; `PlatformConsole.tsx` link; `/c/:slug` |
| Notes / retest | **K-09 is a known defect.** If reproduced, record `FAIL` (Medium) and link the defect; do not mark the whole platform section blocked. |

### CF-P-008 — A clinic role cannot reach platform functionality by any route

| Field | Detail |
|---|---|
| Module | Platform |
| Feature | Platform RBAC (UI + API) |
| Risk | R-03, R-10 |
| Type | Security / Negative |
| Preconditions | Sessions for all four clinic roles |
| Role / account | `clinic_admin`, `receptionist`, `doctor`, `patient` |
| Synthetic data | n/a |
| Steps | 1. For each role, open `/platform` directly. <br>2. For each role, call `GET /platform/stats`, `GET /platform/clinics`, and `PATCH /platform/clinics/{SUN}/status`. <br>3. Attempt to add `is_platform_admin: true` to a request body or query string. <br>4. Attempt to modify the `Authorization` token payload locally (signature will fail) and replay it. |
| Expected result | `/platform` shows `NoAccess`; all API calls return `403`; body/query claims are ignored; a tampered token returns `401`. No platform data is rendered or cached. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | 12+ status codes; screenshots |
| Severity if failed | Blocker |
| Route / API / policy | `get_platform_admin`; `platform_admins` |
| Notes / retest | Server-side membership must be re-checked per request, never trusted from a client claim. |

### CF-P-009 — Platform status endpoint validates clinic id and status

| Field | Detail |
|---|---|
| Module | Platform |
| Feature | Platform input validation |
| Risk | R-10 |
| Type | Negative / Boundary |
| Preconditions | Platform admin |
| Role / account | Platform admin |
| Synthetic data | Random UUID; invalid status strings |
| Steps | 1. `PATCH /platform/clinics/{random-uuid}/status` with `status=active`. <br>2. Use a non-UUID id. <br>3. Use `status=active` on an already-active clinic. <br>4. Use `status=suspended` twice. <br>5. Omit the reason. |
| Expected result | Step 1 `404`; step 2 `422`; steps 3–4 are idempotent or return a documented conflict; step 5 follows schema rules. No 500, no partial write. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Status codes; DB state |
| Severity if failed | Medium |
| Route / API / policy | `update_clinic_status`; `NotFoundError` |
| Notes / retest | Idempotency is desirable but not mandatory; record actual behaviour. |

### CF-P-010 — Platform suspension does not corrupt tenant data

| Field | Detail |
|---|---|
| Module | Platform |
| Feature | Suspension side effects |
| Risk | R-10, R-08 |
| Type | Positive / Regression |
| Preconditions | A synthetic clinic with appointments, invoices, and payments |
| Role / account | Platform admin; read-only DB access |
| Synthetic data | The target clinic |
| Steps | 1. Record row counts and key totals for the clinic (read-only). <br>2. Suspend. <br>3. Reactivate. <br>4. Re-run the same read-only counts. <br>5. Check that no appointments were cancelled, no invoices changed, and no outbox rows were dropped. |
| Expected result | All counts and totals are identical before and after; only `clinics.status` and audit rows changed. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Before/after count table; audit rows |
| Severity if failed | High |
| Route / API / policy | `app.platform_set_clinic_status`; FK `ON DELETE` rules |
| Notes / retest | Run only on the disposable cluster. |

---

<a id="section-q"></a>
## Section Q — Notifications, outbox, and worker

**Module owner:** `app/services/notifications.py`, `app/worker.py`, `app/tasks/email.py`,
`app/models/platform.py` (`NotificationOutbox`), migration `ec102d445fbc`
(`outbox_isolation`).
**Primary risks:** R-09, R-06, R-16.

> Two independent problems are documented (K-06, K-07):
> 1. The outbox stores **raw auth tokens** in `body` (and historically in `dedupe_key`),
>    with no expiry gate, claim, scrub, or sweep.
> 2. `outbox_isolation` requires a non-null `app.current_clinic_id`, but the worker uses a
>    plain session with no context. The worker therefore selects **zero** rows, and
>    null-clinic auth mail cannot be inserted at all.
>
> Treat any raw token observed in a row, log, file, or console as a **High/Critical**
> finding. Redact before attaching evidence.

### CF-Q-001 — A booking enqueues a confirmation outbox row

| Field | Detail |
|---|---|
| Module | Notifications |
| Feature | Enqueue on booking |
| Risk | R-09 |
| Type | Positive |
| Preconditions | Receptionist creates a confirmed appointment |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-A1 with a synthetic patient email |
| Steps | 1. Create SUN-A1 with a synthetic email. <br>2. Read `notification_outbox` read-only for that clinic and time window. <br>3. Record `kind`, `recipient_email` (redact), `status`, `scheduled_at`, `attempts`, `dedupe_key` (redact any token). <br>4. Confirm the transaction that created the appointment also created the row. |
| Expected result | Exactly one `pending` row with the expected `kind` and `scheduled_at <= now()`; `attempts=0`; the dedupe key is stable and contains no secret. If the appointment commits but the row does not, that is a defect. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted row dump |
| Severity if failed | High |
| Route / API / policy | `POST /appointments`; `enqueue_email`; `notification_outbox` |
| Notes / retest | Verify atomicity: force a rollback and confirm no orphan outbox row. |

### CF-Q-002 — The worker delivers pending clinic-scoped mail

| Field | Detail |
|---|---|
| Module | Notifications |
| Feature | Worker processing |
| Risk | R-09 |
| Type | Positive |
| Preconditions | At least one pending clinic-scoped row; worker can be started with `--once` |
| Role / account | Service process (no user) |
| Synthetic data | A row from CF-Q-001 |
| Steps | 1. Record the pending count. <br>2. Run the worker once: `python -m app.worker --once`. <br>3. Record `sent=` and `reminders=`. <br>4. Re-read the row: `status`, `sent_at`, `attempts`, `last_error`. <br>5. Inspect the configured email sink for the message. |
| Expected result | `sent` is at least 1; the row becomes `sent` with `sent_at` set; exactly one message appears in the sink; no duplicate delivery. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Worker stdout; redacted row; sink screenshot |
| Severity if failed | High |
| Route / API / policy | `worker.py` `run_once`; `process_outbox`; `outbox_isolation` |
| Notes / retest | **K-06 predicts `sent=0`** because the worker has no clinic context. If so, record `FAIL` (High) and reference K-06. Do not "fix" it by granting BYPASSRLS. |

### CF-Q-003 — Outbox rows do not retain usable raw tokens

| Field | Detail |
|---|---|
| Module | Notifications |
| Feature | Token hygiene |
| Risk | R-06 |
| Type | Security / Privacy |
| Preconditions | Trigger a password-reset and an email-verification enqueue if possible |
| Role / account | Anonymous / service |
| Synthetic data | Synthetic account only; never copy a real token |
| Steps | 1. Request a password reset for a synthetic account. <br>2. Read the newest `notification_outbox` row read-only. <br>3. Inspect `body` and `dedupe_key` for a token, URL, or hash. <br>4. Check whether the row is ever scrubbed after send. <br>5. Check the configured email sink file/log for the same token. |
| Expected result | The stored body either contains no token, or the token is single-use, expires quickly, and is scrubbed after send. `dedupe_key` must not embed a raw token. Logs/files must not persist tokens. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted row showing field names and lengths only; never the token |
| Severity if failed | **High / Critical** |
| Route / API / policy | `enqueue_email`; `auth_token_dedupe_key`; `tasks/email.py` |
| Notes / retest | **K-06 is a known open item.** If a raw token is present and unexpired, record `FAIL` and escalate. Do not paste it. |

### CF-Q-004 — Email sinks are safe for the environment

| Field | Detail |
|---|---|
| Module | Notifications |
| Feature | Sender configuration |
| Risk | R-06 |
| Type | Security / Configuration |
| Preconditions | Environment variables known |
| Role / account | Service |
| Synthetic data | n/a |
| Steps | 1. Identify the configured sender (`ConsoleEmailSender` or `FileEmailSender`). <br>2. Trigger one notification. <br>3. Record where the message went (stdout, file path, SMTP). <br>4. Confirm no message is written to a world-readable or repository-tracked path. <br>5. Confirm production would not use the file/console sender. |
| Expected result | Development may use console/file; production must use a real transport. No token-bearing `.eml` is written into the repository or a shared temp directory. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Configuration summary (no secrets); sink location |
| Severity if failed | High |
| Route / API / policy | `get_email_sender`; `EMAIL_BACKEND` (or observed variable) |
| Notes / retest | If the only sender is the file sender, mark production readiness `BLOCKED`. |

### CF-Q-005 — Reminder scheduling selects eligible appointments

| Field | Detail |
|---|---|
| Module | Notifications |
| Feature | Reminders |
| Risk | R-09, R-07 |
| Type | Positive / Boundary |
| Preconditions | Appointments tomorrow, next week, and cancelled |
| Role / account | Service |
| Synthetic data | SUN-A1 (tomorrow), SUN-A2 (cancelled) |
| Steps | 1. Run the worker once. <br>2. Record `reminders=` and any new outbox rows. <br>3. Confirm only eligible, non-cancelled appointments within the reminder window produce rows. <br>4. Re-run immediately and confirm dedupe prevents duplicates. <br>5. Check an appointment exactly on the window boundary. |
| Expected result | Eligible appointments produce exactly one reminder; cancelled/completed ones do not; reruns do not duplicate; boundary behaviour is documented. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Row list; worker output |
| Severity if failed | Medium |
| Route / API / policy | `schedule_reminders`; `dedupe_key` |
| Notes / retest | **K-06:** the same clinic-context problem can make `reminders=0`. Record which cause applies. |

### CF-Q-006 — Failed sends retry and terminate correctly

| Field | Detail |
|---|---|
| Module | Notifications |
| Feature | Failure handling |
| Risk | R-09 |
| Type | Negative / Boundary |
| Preconditions | A way to force a send failure (invalid recipient or a test sender that raises) |
| Role / account | Service |
| Synthetic data | `bounce.<timestamp>@example.test` |
| Steps | 1. Enqueue a row to an address the sender rejects. <br>2. Run the worker once. <br>3. Record `attempts`, `status`, `last_error`. <br>4. Run again up to the retry limit. <br>5. Confirm the terminal state and that no infinite retry loop occurs. |
| Expected result | Attempts increment; `last_error` is stored without a token or PII; after the limit the row becomes `failed`/`dead`; the worker does not spin. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Row snapshots per attempt; worker output |
| Severity if failed | Medium |
| Route / API / policy | `process_outbox`; `OutboxStatus` |
| Notes / retest | If no retry limit exists, record `NOT IMPLEMENTED` and raise a defect. |

### CF-Q-007 — Duplicate notifications are deduplicated

| Field | Detail |
|---|---|
| Module | Notifications |
| Feature | Dedupe |
| Risk | R-09 |
| Type | Boundary |
| Preconditions | A booking/reschedule flow that enqueues mail |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-A1 |
| Steps | 1. Create SUN-A1; record the outbox row. <br>2. Trigger the same notification path again (e.g. resubmit the same idempotent request). <br>3. Count rows with the same `dedupe_key`. <br>4. Run the worker. <br>5. Count delivered messages. |
| Expected result | One row per logical notification; one delivered message; `uq_outbox_dedupe` is enforced. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Counts; constraint name |
| Severity if failed | Medium |
| Route / API / policy | `uq_outbox_dedupe`; `enqueue_email` |
| Notes / retest | Dedupe keys must be scoped so two clinics cannot collide. |

### CF-Q-008 — Outbox and worker logs contain no secrets or excess PII

| Field | Detail |
|---|---|
| Module | Notifications |
| Feature | Log hygiene |
| Risk | R-06 |
| Type | Security |
| Preconditions | Worker run with logging enabled |
| Role / account | Service |
| Synthetic data | Synthetic recipient only |
| Steps | 1. Run the worker once. <br>2. Capture stdout/stderr. <br>3. Search for tokens, cookies, passwords, full message bodies, and patient names. <br>4. Check application logs for the same. <br>5. Check any `.eml` file created. |
| Expected result | Logs contain ids and counts, not tokens or full bodies. The console sender does not print the entire message in a production-like environment. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Redacted log excerpt |
| Severity if failed | High |
| Route / API / policy | `ConsoleEmailSender`; `worker.py`; `core/logging` |
| Notes / retest | **K-06:** the console sender logs the full body by design in development. Record the environment and whether that is acceptable. |

### CF-Q-009 — Only one worker processes a row at a time

| Field | Detail |
|---|---|
| Module | Notifications |
| Feature | Worker concurrency |
| Risk | R-09 |
| Type | Concurrency |
| Preconditions | Two worker processes can be started against the disposable DB |
| Role / account | Service |
| Synthetic data | Several pending rows |
| Steps | 1. Start two workers with `--once` simultaneously. <br>2. Record each `sent=` count. <br>3. Confirm no row was delivered twice. <br>4. Check for advisory-lock behaviour or claim columns in the code. |
| Expected result | Rows are claimed atomically; the total delivered equals the pending count; no duplicate delivery. If no claim/lock exists, record `NOT IMPLEMENTED`. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Worker outputs; sink message count |
| Severity if failed | High |
| Route / API / policy | `worker.py` advisory lock; `process_outbox` |
| Notes / retest | Do not run this against a shared environment. |

### CF-Q-010 — Null-clinic auth mail cannot be inserted under RLS

| Field | Detail |
|---|---|
| Module | Notifications |
| Feature | Auth mail vs `outbox_isolation` |
| Risk | R-09, R-06 |
| Type | Security / Negative |
| Preconditions | Runtime connection; no clinic context |
| Role / account | `clinicflow_rls_runtime` |
| Synthetic data | `qa.authmail.<timestamp>@example.test` |
| Steps | 1. `BEGIN;` <br>2. Attempt to insert an outbox row with `clinic_id = NULL`, `kind='password_reset'`. <br>3. Record the SQLSTATE. <br>4. Repeat with a valid clinic context and `clinic_id = <SUN>`. <br>5. `ROLLBACK;` <br>6. Trigger the real forgot-password flow and record the API result. |
| Expected result | Step 2 is denied (`42501`) — this is the documented functional blocker. Step 4 succeeds. Step 6 either fails cleanly or succeeds via a definer path; it must not return a 500 or leak a token. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | SQLSTATE; redacted API response |
| Severity if failed | High |
| Route / API / policy | `outbox_isolation` WITH CHECK; `forgot_password` |
| Notes / retest | **K-07:** record whether auth mail is functionally impossible today. This blocks any "email works" claim. |

---

---

<a id="section-r"></a>
## Section R — UI/UX, accessibility, responsiveness, resilience

**Module owner:** `frontend/src/**`, plus global error handling in `app/main.py` and
`frontend/src/lib/api.ts`.
**Primary risks:** R-14, R-13, R-06, R-18, R-15.

> These tests do not need code changes and do not touch the database. They are the safest
> tests to run first. Record the browser, viewport, OS, and assistive technology used.

### CF-R-001 — Keyboard-only navigation reaches all primary actions

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Keyboard access |
| Risk | R-14 |
| Type | UI / Accessibility |
| Preconditions | Logged in as `receptionist`; browser at 1280×800 |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | n/a |
| Steps | 1. Reload `/app` and press `Tab` repeatedly. <br>2. Record focus order and whether focus is visible. <br>3. Reach the sidebar, clinic switcher, user menu, and each primary button. <br>4. Open the New appointment modal with the keyboard. <br>5. Complete a booking using only the keyboard. <br>6. Close the modal with `Esc`. <br>7. Repeat on `/app/appointments`, `/app/patients`, `/app/billing`. |
| Expected result | Every interactive element is reachable in a logical order; focus is always visible; the modal traps focus and restores it on close; `Esc` closes it; no keyboard trap. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screen recording; focus-order notes |
| Severity if failed | Medium |
| Route / API / policy | All `/app/*` pages; `AppLayout.tsx`; modal components |
| Notes / retest | A missing focus ring is a Medium finding; an unreachable primary action is High. |

### CF-R-002 — Forms have labels, help text, and announced errors

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Form accessibility |
| Risk | R-14 |
| Type | UI / Accessibility |
| Preconditions | Settings and patient forms available |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | Invalid values only |
| Steps | 1. Submit the clinic profile form with an invalid email. <br>2. Submit booking rules outside bounds. <br>3. Submit a patient with a missing name. <br>4. Inspect each field's accessible name and error association. <br>5. Use a screen reader or the accessibility tree to confirm the error is announced. |
| Expected result | Every input has a programmatic label; help text is associated; errors are tied to the field and announced; required fields are marked; colour is not the only error signal. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Accessibility tree snippets; screenshots |
| Severity if failed | Medium |
| Route / API / policy | `Settings.tsx`; `Patients.tsx`; `Appointments.tsx` |
| Notes / retest | Placeholder-only labelling is a finding. |

### CF-R-003 — Colour contrast and non-colour status cues

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Visual accessibility |
| Risk | R-14 |
| Type | UI / Accessibility |
| Preconditions | Status badges visible across pages |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | Appointments in each status |
| Steps | 1. Inspect status badges for confirmed, checked-in, completed, cancelled, no-show. <br>2. Measure contrast for text and icons. <br>3. Simulate deuteranopia/protanopia in DevTools. <br>4. Confirm each status has a text label, not only a colour. |
| Expected result | Text meets WCAG AA (4.5:1 normal, 3:1 large); status is conveyed by text/icon as well as colour; focus indicators meet 3:1. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Contrast values; screenshots with simulation |
| Severity if failed | Medium |
| Route / API / policy | Tailwind theme; badge components |
| Notes / retest | Record exact hex values and ratios. |

### CF-R-004 — Headings, landmarks, and tables are semantically correct

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Semantic structure |
| Risk | R-14 |
| Type | UI / Accessibility |
| Preconditions | Pages loaded |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | n/a |
| Steps | 1. On each `/app/*` page, inspect the heading outline. <br>2. Check for `main`, `nav`, `header` landmarks. <br>3. Check tables for `<th>`, scope, and captions. <br>4. Check that icon-only buttons have accessible names. <br>5. Check the page title changes per route. |
| Expected result | One `h1` per page; no skipped heading levels; landmarks present; data tables use header cells; icon buttons have `aria-label`; document title reflects the page. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Accessibility tree; screenshots |
| Severity if failed | Low/Medium |
| Route / API / policy | `AppLayout.tsx`; page components |
| Notes / retest | Low severity individually; systematic failures raise the rating. |

### CF-R-005 — Modals and drawers are accessible

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Dialog behaviour |
| Risk | R-14 |
| Type | UI / Accessibility |
| Preconditions | Appointment drawer, payment modal, suspend dialog available |
| Role / account | `clinic_admin` / platform admin |
| Synthetic data | n/a |
| Steps | 1. Open each modal/drawer. <br>2. Confirm focus moves into it and is trapped. <br>3. Confirm background content is inert. <br>4. Close with `Esc`, the close button, and a backdrop click (record which are supported). <br>5. Confirm focus returns to the trigger. <br>6. Confirm the dialog has a name and role. |
| Expected result | Focus is trapped and restored; background is not scrollable/clickable; `Esc` works; the dialog has `role="dialog"` and an accessible name; no duplicate focus stops. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screen recording; accessibility tree |
| Severity if failed | Medium |
| Route / API / policy | `PaymentModal.tsx`; appointment drawer; platform dialog |
| Notes / retest | Backdrop-click close should be disabled for destructive confirmations. |

### CF-R-006 — Sensitive data is not left in browser storage or history

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Client-side data hygiene |
| Risk | R-06 |
| Type | Security / Privacy |
| Preconditions | Logged-in session; DevTools available |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | SUN-P1 |
| Steps | 1. Log in and browse patients, billing, and settings. <br>2. Inspect `localStorage`, `sessionStorage`, IndexedDB, and cookies. <br>3. Inspect the URL/history for tokens, patient ids, or PII. <br>4. Log out. <br>5. Re-inspect storage and history. <br>6. Use the browser Back button after logout. |
| Expected result | No access/refresh token in `localStorage`; refresh token only in the HttpOnly cookie; no PII in URLs; logout clears client caches; Back does not render protected data. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Storage inventory; screenshots |
| Severity if failed | High |
| Route / API / policy | `frontend/src/lib/api.ts`; `auth-context.ts` |
| Notes / retest | A token in `localStorage` is a High finding because XSS becomes full account takeover. |

### CF-R-007 — API failure and offline states degrade gracefully

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Error resilience |
| Risk | R-13 |
| Type | Negative / Resilience |
| Preconditions | Ability to block or fail requests in DevTools |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | n/a |
| Steps | 1. Block `GET /patients` and reload `/app/patients`. <br>2. Force a `500` via request override if possible. <br>3. Go offline and navigate. <br>4. Submit a form while offline. <br>5. Restore the network and retry. |
| Expected result | A clear error state with a retry action; no blank white screen; no infinite spinner; no unhandled promise rejection in the console; form submission shows a failure toast and does not silently "succeed". |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots; console log |
| Severity if failed | Medium |
| Route / API / policy | `lib/api.ts`; TanStack Query error states |
| Notes / retest | Check that a failed mutation does not leave optimistic UI in a false state. |

### CF-R-008 — Layouts work at common viewport sizes

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Responsiveness |
| Risk | R-14, R-13 |
| Type | UI |
| Preconditions | DevTools device emulation |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | n/a |
| Steps | 1. Test 360×640, 768×1024, 1280×800, and 1920×1080. <br>2. Check navigation, tables, modals, and the appointment drawer. <br>3. Check horizontal scrolling on tables. <br>4. Check the public booking flow on mobile. <br>5. Check the print view at A4. |
| Expected result | No overlapping or clipped controls; tables scroll rather than break; modals fit and remain scrollable; the booking flow is usable one-handed; print layout is clean. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots per viewport |
| Severity if failed | Medium |
| Route / API / policy | All routes; Tailwind breakpoints |
| Notes / retest | Record the worst viewport. |

### CF-R-009 — Large lists and long ranges stay usable

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Perceived performance |
| Risk | R-13 |
| Type | Boundary / Performance |
| Preconditions | At least 100 synthetic patients/appointments |
| Role / account | `clinic_admin` (Sunrise) |
| Synthetic data | Generated synthetic records only |
| Steps | 1. Create or seed 100+ synthetic patients. <br>2. Load `/app/patients` and page through. <br>3. Load a one-year appointment range. <br>4. Run a one-year report. <br>5. Record time-to-first-row and any jank. |
| Expected result | Lists paginate and remain responsive; no full-table render; reports return in a reasonable time (record seconds); no browser freeze. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Timings; screen recording |
| Severity if failed | Medium |
| Route / API / policy | Pagination params; report ranges |
| Notes / retest | This is a perception check, not a benchmark. State the machine used. |

### CF-R-010 — Unknown routes show a useful not-found page

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | 404 handling |
| Risk | R-13 |
| Type | Negative / UI |
| Preconditions | n/a |
| Role / account | Anonymous and logged-in |
| Synthetic data | `/app/does-not-exist`, `/clinic/sunrise`, `/c/unknown` |
| Steps | 1. Open an unknown `/app` path while logged in. <br>2. Open `/clinic/sunrise` (the link produced by the platform console). <br>3. Open `/c/unknown`. <br>4. Check the console for errors. |
| Expected result | A friendly not-found page with a way back; no blank screen; no stack trace; `/clinic/sunrise` confirms the K-09 link defect. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screenshots |
| Severity if failed | Low/Medium |
| Route / API / policy | `App.tsx` `*` route |
| Notes / retest | K-09 is the concrete case to capture. |

### CF-R-011 — Browser navigation and deep links behave correctly

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Routing |
| Risk | R-13, R-06 |
| Type | UI / Regression |
| Preconditions | Logged in |
| Role / account | `receptionist` (Sunrise) |
| Synthetic data | n/a |
| Steps | 1. Navigate through five pages, then press Back five times. <br>2. Forward again. <br>3. Deep-link directly to `/app/billing` while logged in. <br>4. Deep-link while logged out. <br>5. Refresh on a deep link. <br>6. Open a patient/appointment link in a new tab. |
| Expected result | Back/forward restore the correct page and filters; deep links work when authenticated; logged-out deep links redirect to `/login` and return afterwards; refresh preserves the route; no cross-clinic state after switching. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screen recording; URL log |
| Severity if failed | Medium |
| Route / API / policy | React Router; `RequireRole` |
| Notes / retest | Check that a deep link does not fetch data before the guard resolves. |

### CF-R-012 — Multiple tabs and logout stay consistent

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Session consistency |
| Risk | R-04, R-06 |
| Type | Security / Resilience |
| Preconditions | Two tabs, same browser profile |
| Role / account | `doctor` (Sunrise) |
| Synthetic data | n/a |
| Steps | 1. Log in and open two tabs. <br>2. Log out in tab 1. <br>3. Interact with tab 2. <br>4. Log in again in tab 1 and switch clinics if applicable. <br>5. Refresh tab 2. |
| Expected result | Tab 2 detects the revoked session and redirects to `/login` on the next request; it does not keep rendering patient data; re-login is clean; no cross-clinic state persists. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Screen recording; status codes |
| Severity if failed | High |
| Route / API / policy | `auth-context.ts`; refresh cookie; `POST /auth/logout` |
| Notes / retest | If tab 2 keeps showing stale PII after logout, record High. |

### CF-R-013 — No unhandled console errors on the main journeys

| Field | Detail |
|---|---|
| Module | UI/UX |
| Feature | Client stability |
| Risk | R-13 |
| Type | Regression |
| Preconditions | DevTools console open |
| Role / account | All roles |
| Synthetic data | Synthetic data only |
| Steps | 1. Walk the smoke journey (Section S.3) for each role. <br>2. Record every console error and warning. <br>3. Record failed network requests. <br>4. Check React key warnings and hydration issues. |
| Expected result | No unhandled exceptions; no 4xx/5xx except deliberate negative tests; warnings are explainable. |
| Actual result | `NOT RUN` |
| Status | `NOT RUN` |
| Evidence | Console export |
| Severity if failed | Medium |
| Route / API / policy | All pages |
| Notes / retest | A failed request caused by a deliberate negative test is expected; label it. |

---

<a id="section-s"></a>
## Section S — Release gate, templates, and sign-off

### S.1 Master execution tracker

Copy this table into your test log and fill it as you execute. Do not edit the handbook to
record results; keep results in the tracker so the plan stays stable.

| Test ID | Title | Priority | Status | Defect ID | Tester | Date | Evidence ref |
|---|---|---|---|---|---|---|---|
| CF-E-001 | Login succeeds with valid credentials | P1 | `NOT RUN` | | | | |
| CF-E-002 | Login rejects wrong password generically | P1 | `NOT RUN` | | | | |
| CF-E-003 | Invalid tokens rejected | P1 | `NOT RUN` | | | | |
| CF-E-005 | Refresh rotation and reuse detection | P1 | `NOT RUN` | | | | |
| CF-E-006 | Logout revokes session | P1 | `NOT RUN` | | | | |
| CF-E-008 | Registration works | P1 | `NOT RUN` | | | | |
| CF-E-012 | Forgot password generic | P1 | `NOT RUN` | | | | |
| CF-E-013 | Password reset works | P1 | `NOT RUN` | | | | |
| CF-E-014 | Email verification works | P1 | `NOT RUN` | | | | |
| CF-F-001 | Unauthenticated rejected everywhere | P1 | `NOT RUN` | | | | |
| CF-F-002 | Patient cannot enumerate patients | P1 | `NOT RUN` | | | | |
| CF-F-003 | Receptionist cannot change settings | P1 | `NOT RUN` | | | | |
| CF-F-004 | Doctor cannot access billing/reports | P1 | `NOT RUN` | | | | |
| CF-F-006 | Cross-clinic URL tampering denied | P1 | `NOT RUN` | | | | |
| CF-F-008 | Platform rejects clinic roles | P1 | `NOT RUN` | | | | |
| CF-F-010 | Patient self-scoping | P1 | `NOT RUN` | | | | |
| CF-G-001 | Patient list clinic-scoped | P1 | `NOT RUN` | | | | |
| CF-G-003 | Appointment ID tampering denied | P1 | `NOT RUN` | | | | |
| CF-G-004 | Patient ID tampering denied | P1 | `NOT RUN` | | | | |
| CF-G-008 | Report aggregates tenant-scoped | P1 | `NOT RUN` | | | | |
| CF-G-014 | Clinic switch does not bleed data | P1 | `NOT RUN` | | | | |
| CF-H-001 | RLS enabled on 26 tables | P1 | `NOT RUN` | | | | |
| CF-H-003 | Runtime role attributes hardened | P1 | `NOT RUN` | | | | |
| CF-H-007 | No-context is fail-closed | P1 | `NOT RUN` | | | | |
| CF-H-009 | Forged clinic GUC cannot read patients | P1 | `NOT RUN` | | | | |
| CF-H-012 | Forged user cannot be platform admin | P1 | `NOT RUN` | | | | |
| CF-H-013 | Forged user cannot assert platform admin | P1 | `NOT RUN` | | | | |
| CF-H-014 | Forged user cannot read `platform_admins` | P1 | `NOT RUN` | | | | |
| CF-H-016 | Runtime cannot assume definer role | P1 | `NOT RUN` | | | | |
| CF-H-017 | Cross-tenant INSERT denied | P1 | `NOT RUN` | | | | |
| CF-H-020 | `audit_isolation` null-clinic verified | P1 | `NOT RUN` | | | | |
| CF-H-024 | GUCs do not leak across pool | P1 | `NOT RUN` | | | | |
| CF-H-026 | Runtime cannot execute DDL | P1 | `NOT RUN` | | | | |
| CF-I-005 | Anonymous booking creates one appointment | P1 | `NOT RUN` | | | | |
| CF-I-006 | Double submit idempotent | P1 | `NOT RUN` | | | | |
| CF-I-007 | Booking rejects cross-clinic ids | P1 | `NOT RUN` | | | | |
| CF-J-002 | Create appointment | P1 | `NOT RUN` | | | | |
| CF-J-004 | Walk-in works | P1 | `NOT RUN` | | | | |
| CF-J-005 | Double booking rejected | P1 | `NOT RUN` | | | | |
| CF-J-006 | Reschedule works | P1 | `NOT RUN` | | | | |
| CF-J-007 | Cancel works | P1 | `NOT RUN` | | | | |
| CF-J-009 | Concurrent double booking prevented | P1 | `NOT RUN` | | | | |
| CF-J-010 | Status matrix enforced | P1 | `NOT RUN` | | | | |
| CF-K-002 | Check-in creates one queue entry | P1 | `NOT RUN` | | | | |
| CF-K-003 | Queue lifecycle | P1 | `NOT RUN` | | | | |
| CF-L-004 | Patient detail scoped | P1 | `NOT RUN` | | | | |
| CF-L-008 | PII not in errors/logs | P1 | `NOT RUN` | | | | |
| CF-M-001 | Invoice totals reconcile | P1 | `NOT RUN` | | | | |
| CF-M-002 | Full payment marks paid | P1 | `NOT RUN` | | | | |
| CF-M-004 | Overpayment rejected | P1 | `NOT RUN` | | | | |
| CF-M-006 | Refund bounds enforced | P1 | `NOT RUN` | | | | |
| CF-M-007 | Concurrent refunds safe | P1 | `NOT RUN` | | | | |
| CF-N-001 | Overview reconciles | P1 | `NOT RUN` | | | | |
| CF-N-003 | Revenue reconciles | P1 | `NOT RUN` | | | | |
| CF-N-005 | Report timezone boundaries | P1 | `NOT RUN` | | | | |
| CF-O-002 | Settings bounds enforced | P1 | `NOT RUN` | | | | |
| CF-O-005 | Staff role/deactivation effective | P1 | `NOT RUN` | | | | |
| CF-P-003 | Suspension blocks access | P1 | `NOT RUN` | | | | |
| CF-P-006 | Platform exposes no PII | P1 | `NOT RUN` | | | | |
| CF-P-008 | Clinic roles cannot reach platform | P1 | `NOT RUN` | | | | |
| CF-Q-002 | Worker delivers pending mail | P1 | `NOT RUN` | | | | |
| CF-Q-003 | No raw tokens retained | P1 | `NOT RUN` | | | | |
| CF-R-006 | No secrets in browser storage | P1 | `NOT RUN` | | | | |
| CF-R-012 | Multi-tab logout consistent | P1 | `NOT RUN` | | | | |

> This is a subset. Every test in Sections E–R must appear in the full tracker.

### S.2 Defect report template

```
Defect ID:        CF-DEF-<NNN>
Title:            <area> — <one-line symptom>
Found by:         <tester>
Date / build:     <date> / <git head>
Environment:      <compose local | disposable 127.0.0.1:55432 | staging>
Test case:        CF-<SECTION>-<NNN>
Severity:         Blocker | Critical | High | Medium | Low
Status:           New | Triaged | In progress | Fixed | Verified | Closed | Accepted risk

Preconditions:
Steps to reproduce:
  1.
  2.
  3.
Expected:
Actual:
Reproducibility:  1/1 | 3/5 | always | intermittent

Evidence:         <file names, redacted>
Affected route/API:
Affected table/policy/function:
Suspected cause:  <code reference, if known>
Security impact:  <none | confidentiality | integrity | availability>
Workaround:       <none | description>
Retest trigger:   <commit / migration / config change>
```

Rules for defects:

- One defect per symptom. Do not bundle a UI bug with a security finding.
- Redact tokens, cookies, passwords, patient identifiers, and connection strings.
- A `Blocker`/`Critical` defect blocks the release gate even if every other test passes.
- Do not close a defect without a retest against the same test ID and new evidence.

### S.3 Printable smoke checklist (P1, ~45 minutes)

Use this before any deeper run. Every line must be `PASS` or a raised defect.

**Environment**

- [ ] Disposable DB reachable on `127.0.0.1:55432`; `inet_server_port()` returns `55432`.
- [ ] API `/api/v1/health` returns `200`.
- [ ] API `/api/v1/ready` returns `200` with DB reachable; then verify it fails closed when DB is stopped (separate test).
- [ ] Frontend loads at `http://localhost:5173`.
- [ ] No real patient data present in the environment.

**Authentication**

- [ ] Login as each of the four Sunrise roles succeeds.
- [ ] Wrong password returns a generic `401`.
- [ ] Logout clears the refresh cookie and redirects.
- [ ] Registration, reset, and verification flows each produce a clear result (pass or documented blocker).

**Authorization**

- [ ] Patient cannot open `/app/patients`, `/app/queue`, `/app/billing`, `/app/reports`, `/app/settings`.
- [ ] Doctor cannot open `/app/billing`, `/app/reports`, `/app/settings`.
- [ ] Receptionist cannot open `/app/settings`.
- [ ] Clinic admin cannot open `/platform`.
- [ ] Direct API calls mirror the UI denials.

**Tenant isolation**

- [ ] Sunrise lists never show Lakeside rows.
- [ ] Sunrise token + Lakeside clinic id is denied.
- [ ] Sunrise token + Lakeside patient/appointment/invoice id is denied.
- [ ] Platform console shows both clinics and no PII.

**Core journeys**

- [ ] Create appointment; reschedule; cancel; check in; start; complete.
- [ ] Walk-in creates a queue entry; call/start/done works.
- [ ] Patient create, search, detail, edit.
- [ ] Record full and partial payment; refund; print invoice.
- [ ] Reports reconcile with lists.
- [ ] Settings save and revert.
- [ ] Public booking creates one appointment; double submit does not duplicate.

**Database security (read-only / rolled back)**

- [ ] RLS enabled on all 26 tenant tables.
- [ ] No-context runtime session sees zero tenant rows.
- [ ] Forged clinic GUC does **not** expose another clinic.
- [ ] Forged user GUC does **not** satisfy `app.is_platform_admin()`.
- [ ] Runtime cannot `SET ROLE clinicflow_definer` or run DDL.

### S.4 Security sign-off checklist

- [ ] All Section H tests executed with evidence.
- [ ] No `FAIL — SECURITY BLOCKER` recorded.
- [ ] K-01/K-02 confirmed closed by a reviewed migration (not by application filtering).
- [ ] `FORCE ROW LEVEL SECURITY` decision recorded (K-03).
- [ ] R9–R14 disposition recorded with an owner and date (K-04, K-05).
- [ ] Runtime role has no `CREATEROLE`, `CREATEDB`, `SUPERUSER`, or `BYPASSRLS`.
- [ ] Runtime role is not a member of `clinicflow_definer`.
- [ ] Runtime cannot execute DDL.
- [ ] `platform_admins` is not readable via a forged GUC.
- [ ] Audit rows cannot be modified or deleted by the runtime role.
- [ ] Outbox contains no unexpired raw token; worker visibility/claim gap dispositioned.
- [ ] Production `SECRET_KEY` guard verified; no placeholder secret in the deployment.
- [ ] Refresh cookie is `HttpOnly`, `SameSite=Lax/Strict`, and `Secure` under HTTPS.
- [ ] CORS/trusted-origin allow-list matches the deployed frontend.
- [ ] No demo credentials or demo accounts in the production build.
- [ ] No PII or secrets in logs, error responses, browser storage, or print output.

### S.5 Release gate decision

| Gate | Condition | Decision |
|---|---|---|
| **G1 — Functional** | All P1 functional tests `PASS`; no open Blocker/Critical | ☐ PASS ☐ FAIL |
| **G2 — Tenant isolation** | Section G and H pass; no cross-tenant read/write by any method | ☐ PASS ☐ FAIL |
| **G3 — Authentication** | Section E passes, including reset/verification or documented blocker | ☐ PASS ☐ FAIL |
| **G4 — Data integrity** | Billing, booking, and audit tests pass | ☐ PASS ☐ FAIL |
| **G5 — Operability** | Worker/outbox dispositioned; readiness verified | ☐ PASS ☐ FAIL |
| **G6 — Privacy** | No PII/token leakage in UI, logs, storage, print, or mail | ☐ PASS ☐ FAIL |

**Current documented state at the time this handbook was written:** G2 is `PARTIAL` because
K-01 and K-02 are open. **This handbook does not change that status and does not approve
production.** The gate can only move after Section H is executed and the underlying migration
is reviewed.

### S.6 Stop rules

Stop execution and escalate immediately if any of the following occurs:

1. A forged GUC or any direct-SQL path reads or writes another tenant's data.
2. A non-platform user obtains platform access through any route.
3. A raw, unexpired auth token is found in a place it should not be (outbox, logs, files, URLs).
4. The runtime role can assume `clinicflow_definer`, a superuser, or `BYPASSRLS`.
5. Any destructive command is about to run against a non-disposable database.
6. You are asked to "just grant" or "just disable RLS" to make a test pass.
7. Real patient data or real credentials appear in the environment.

Do not continue the suite "to see the rest". Preserve evidence and notify the security owner.

### S.7 Known-item disposition table

Fill this in during the release review. A known item is not closed until it has evidence.

| ID | Item | Disposition | Owner | Target | Evidence |
|---|---|---|---|---|---|
| K-01 | Forged platform GUC | ☐ Fixed ☐ Accepted ☐ Deferred | | | |
| K-02 | Forged clinic GUC | ☐ Fixed ☐ Accepted ☐ Deferred | | | |
| K-03 | `FORCE RLS` absent | ☐ Fixed ☐ Accepted ☐ Deferred | | | |
| K-04 | R9–R13 deferred | ☐ Fixed ☐ Accepted ☐ Deferred | | | |
| K-05 | R14 / `audit_isolation` coupling | ☐ Fixed ☐ Accepted ☐ Deferred | | | |
| K-06 | Outbox token/worker gaps | ☐ Fixed ☐ Accepted ☐ Deferred | | | |
| K-07 | Auth email flows under RLS | ☐ Fixed ☐ Accepted ☐ Deferred | | | |
| K-08 | Anonymous booking idempotency | ☐ Verified ☐ Failed ☐ Deferred | | | |
| K-09 | Platform public-page link | ☐ Fixed ☐ Accepted ☐ Deferred | | | |
| K-10 | Historical 11 failures | ☐ Re-verified ☐ Superseded | | | |
| K-11 | JWT placeholder guard | ☐ Verified ☐ Failed | | | |
| K-12 | Rate limiter limitations | ☐ Accepted ☐ Deferred | | | |
| K-13 | No payment gateway | ☐ Accepted (product) | | | |
| K-14 | `/ready` behaviour | ☐ Verified ☐ Failed | | | |
| K-15 | Demo credentials in UI | ☐ Removed ☐ Accepted | | | |

### S.8 What was and was not verified while writing this handbook

**Verified by inspection (2026-11-01):**

- The repository exists and contains `frontend/`, `backend/`, `docs/`, and `docker-compose.yml`.
- Frontend routes in `frontend/src/App.tsx` and role guards in `AppLayout.tsx`.
- Backend routers under `backend/app/api/v1/` and the `/api/v1` prefix in `api/router.py`.
- Migration chain and head `b1d4f6a90c72`; RLS tables/policies and the `outbox_isolation`,
  `audit_isolation`, `platform_admin_isolation`, and `idempotency_scope` definitions.
- Definer functions F1–F15 and the runtime-role hardening migration.
- Disposable container mapping `127.0.0.1:55432 → 5432/tcp` and database names.
- Documented historical test baselines and the known blockers K-01…K-15.
- The platform console link defect (`/clinic/<slug>` vs `/c/:slug`).
- The absence of any CSV/export endpoint and any payment-gateway integration.

**Not performed (explicitly):**

- **No test in this handbook was executed.** Every `Actual result` is `NOT RUN`.
- No application code, schema, migration, role, grant, or policy was modified.
- No database was created, dropped, reset, migrated, seeded, or queried destructively.
- No `pytest` run was performed (its fixture recreates the disposable database).
- No Docker container was started, stopped, or reconfigured.
- No deployment, commit, push, or publish occurred.
- No secret, password, token, cookie, or patient record was read into or written to this
  document.
- No performance, load, penetration, or accessibility-tool audit was run.
- The historical baselines (166/11/49/1, 147/35/1, 45, and the later green runs) were **not**
  re-executed and are not asserted as current.

### S.9 Sign-off

| Role | Name | Decision | Date | Signature / ticket |
|---|---|---|---|---|
| QA lead | | ☐ Approve ☐ Reject | | |
| Engineering lead | | ☐ Approve ☐ Reject | | |
| Security owner | | ☐ Approve ☐ Reject | | |
| Product owner | | ☐ Approve ☐ Reject | | |

**Approval statement (to be completed only after execution):**

> I confirm that the tests listed in the release scope were executed against the stated
> environment, that evidence is attached, that no `FAIL — SECURITY BLOCKER` remains open, and
> that all known items in S.7 are dispositioned.

**Until that statement is signed, the correct release decision is: NOT APPROVED.**

---

## Appendix 1 — Command and route quick reference

All commands are read-only or start local services. Anything that writes is marked.

```powershell
# Read-only environment checks
docker ps --filter "name=clinicflow-rls-test" --format "table {{.Names}}\t{{.Ports}}\t{{.Status}}"
psql $env:TEST_DATABASE_URL -c "BEGIN READ ONLY; SELECT current_user, current_database(), inet_server_port(); ROLLBACK;"

# Local services (no schema change)
docker compose up -d db api
cd frontend; npm run dev
cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Worker: one tick only, never leave it running
cd backend; .\.venv\Scripts\python.exe -m app.worker --once

# DANGEROUS — do not run as part of this plan
# alembic upgrade head / downgrade
# pytest            (autouse fixture DROPS and RECREATES clinicflow_rls_test)
# DROP / TRUNCATE / DELETE outside a rolled-back transaction
# ALTER ROLE / GRANT / REVOKE / CREATE ROLE
# ALTER TABLE ... FORCE ROW LEVEL SECURITY
```

Route index:

| Area | Prefix |
|---|---|
| Health | `/api/v1/health`, `/api/v1/ready` |
| Auth | `/api/v1/auth/*` |
| Public | `/api/v1/public/*` |
| Tenant | `/api/v1/clinics/{clinic_id}/*` |
| Platform | `/api/v1/platform/*` |
| Frontend | `/`, `/c/:slug`, `/login`, `/register`, `/forgot-password`, `/reset-password`, `/verify-email`, `/app`, `/app/appointments`, `/app/queue`, `/app/patients`, `/app/billing`, `/app/reports`, `/app/settings`, `/platform` |

## Appendix 2 — Test count summary

| Section | Tests | Notes |
|---|---|---|
| E — Authentication | 14 | Includes reset/verification blockers |
| F — Authorization | 10 | UI + API pairs |
| G — Application isolation | 14 | Lists, details, search, export, reports, switching |
| H — Database/RLS | 26 | Direct SQL, forged GUCs, catalog, DDL |
| I — Public | 10 | Directory, booking, idempotency, abuse |
| J — Appointments | 14 | Lifecycle, conflicts, timezone |
| K — Queue | 7 | Transitions, filters, isolation |
| L — Patients | 9 | CRUD, search, PII, numbering |
| M — Billing | 10 | Payments, refunds, print, currency |
| N — Reports | 6 | KPIs, revenue, utilization, boundaries |
| O — Settings | 11 | Profile, rules, staff, catalog, schedules, audit |
| P — Platform | 10 | Stats, suspend/reactivate, PII, RBAC |
| Q — Notifications | 10 | Outbox, worker, tokens, dedupe |
| R — UI/UX | 13 | Keyboard, contrast, storage, resilience |
| **Total** | **164** | All `NOT RUN` at time of writing |

> Counts describe planned cases, not executed coverage. A skipped or blocked case is not a
> pass. Use the tracker in S.1 for the authoritative execution state.

---

**End of handbook — CF-MTH-001 v1.0 — DRAFT, NOT EXECUTED.**
