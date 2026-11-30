# ClinicFlow — Current Implementation Baseline

**Status:** DRAFT — to be completed during Phase 0 (task `CF-BASE-0-01`)
**Date started:** 2026-11-25
**Owner:** TBD
**Purpose:** Verified map of what actually exists in the repository today. No assumptions; every entry must cite file:line or migration ID.

> **Rule:** If an item cannot be verified against source, mark it `UNVERIFIED` and do not build on it.

---

## 1. Repository state

| Item | Value | Evidence |
|---|---|---|
| Branch | `main` | `git status` |
| HEAD | `6bb269f89923868b0564595c143c7f6b0c731d8d` ("first commit") | `git log` |
| Working tree | Dirty (user work in progress) | `git status --short` |
| Migration head (source-verified chain) | `d2e4f7a1b903` | migration files |
| Tracker-recorded head (stale) | `d9c2e4b17f60` | `CLINICFLOW_STATUS.md:24` |

## 2. Backend modules (verified 2026-11-25)

### 2.1 API routers (`backend/app/api/v1/`, 13 + `v2/`)
| Router | File | Size | Purpose |
|---|---|---:|---|
| appointments | `appointments.py` | 7,259 | appointment CRUD/status |
| auth | `auth.py` | 7,150 | login/register/refresh/logout/reset/verify |
| availability | `availability.py` | 12,155 | slot generation & holds |
| billing | `billing.py` | 6,715 | payments/receipts/refunds |
| catalog | `catalog.py` | 25,775 | services/doctors/branches |
| clinic | `clinic.py` | 13,367 | clinic profile/settings |
| health | `health.py` | 14,822 | health/readiness |
| notifications | `notifications.py` | 5,492 | notifications (v2 surface) |
| platform | `platform.py` | 2,264 | platform admin |
| public | `public.py` | 5,550 | anonymous clinic/availability/booking |
| queue | `queue.py` | 1,836 | queue call/start/done/skip |
| reports | `reports.py` | 2,924 | analytics |
| (v2) public | `app/api/v2/public.py` | — | v2 public booking |

### 2.2 Services (`backend/app/services/`, 16)
| Service | Size (bytes) | Notes |
|---|---:|---|
| audit.py | 738 | audit trail |
| auth.py | 20,210 | **split candidate** (credentials/sessions/tokens/registration) |
| availability.py | 11,075 | slot computation |
| availability_ops.py | 23,674 | availability mutations |
| billing.py | 22,838 | payments/receipts/refunds |
| booking.py | 29,716 | appointment creation/lifecycle |
| counters.py | 1,504 | counters |
| idempotency.py | 8,568 | idempotency core |
| notifications.py | 26,235 | notifications |
| patients.py | 4,717 | patient CRUD/search |
| public_bookings.py | 2,235 | anonymous booking |
| queue.py | 7,337 | queue transitions |
| reports.py | 12,953 | analytics queries |
| serializers.py | 3,614 | serialization helpers |
| tenancy.py | 9,685 | clinic context resolution |

### 2.3 Models (`backend/app/models/`, 9)
`appointment.py`, `billing.py`, `catalog.py`, `clinic.py`, `enums.py`, `identity.py`, `platform.py`, `scheduling.py`, `__init__.py`.

### 2.4 Schemas (`backend/app/schemas/`, 12)
`appointment`, `auth`, `billing`, `catalog`, `clinic`, `common`, `notifications`, `platform`, `queue`, `reports`, `scheduling` (+ `__init__`).

### 2.5 Core (`backend/app/core/`, 12)
`config`, `correlation`, `errors`, `idempotency`, `logging`, `rate_limit`, `redaction`, `rls_middleware`, `security`, `time`, `__init__`.

### 2.6 DB (`backend/app/db/`, 5)
`base`, `rls`, `session`, `types`, `__init__`.

### 2.7 Tasks / worker
- `app/tasks/email.py` — dev mail only (no real provider wired).
- `app/worker.py` — advisory lock; no user/clinic context (AF-15).

## 3. Frontend modules

| Area | Path | Notes |
|---|---|---|
| Pages (app) | `frontend/src/pages/app/*` (9) | TODO: size/complexity |
| Pages (auth) | `frontend/src/pages/auth/*` (5) | |
| Pages (public) | `frontend/src/pages/public/*` (2) | |
| Pages (platform) | `frontend/src/pages/platform/*` (1) | |
| Components | `frontend/src/components/*` | ui library minimal |
| Lib | `frontend/src/lib/*` (8) | api, auth-context, types, hooks, format, error, toast, standalone |

## 4. Database

| Item | Value | Evidence |
|---|---|---|
| Engine | PostgreSQL 17 (target); SQLite for local dev | docker-compose, config |
| Tables with RLS | 26 | `ec102d445fbc:160` |
| Policies (source-reconstructed) | 29 | migrations |
| FORCE RLS | none | grep migrations |
| Runtime role | `clinicflow_rls_runtime` (NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS) | `b1d4f6a90c72:78` |

## 5. Tests (verified 2026-11-25)

| Item | Value |
|---|---|
| Backend test files (`test_*.py`) | 58 |
| Static `def test_` count | 661 |
| Frontend test files | 3 (format, api, useAuth) — 17 tests |
| Frontend E2E (Playwright) | none yet |
| Last recorded full run | not re-run in this session (audit-only boundary) |

## 6. CI/CD

- Workflow: `.github/workflows/ci.yml` (backend + frontend + security-scan).
- Gaps recorded in security audit §7.5.

## 7. Known defects / open items

See `docs/security/CLINICFLOW_OVERALL_PROJECT_STATUS_AND_READINESS_AUDIT.md` §4.6 residual defect ledger and §8 blockers.

## 6. Endpoint inventory (verified 2026-11-25)

Route counts per router (from `@router.<verb>` decorators):

| Router | Endpoints |
|---|---:|
| appointments | 8 |
| auth | 9 |
| availability | 9 |
| billing | 5 |
| catalog | 17 |
| clinic | 9 |
| health | 3 |
| notifications | 3 |
| platform | 3 |
| public (v1) | 4 |
| public (v2) | 1 |
| queue | 2 |
| reports | 4 |
| **Total** | **77** |

Base path: `/api/v1` (v2 under `/api/v2`). Auth: Bearer access token + HttpOnly refresh cookie. All staff routes gated by `require_roles` / `RequireClinic`; public routes anonymous with definer functions.

## 6b. RLS-enabled tenant tables (26) — `ec102d445fbc`

> **Correction note (2026-11-25, owner D2):** the source-reconstructed figures below (26 tables / 29 policies) describe the reviewed 2026-11-14 baseline. OD-5 evidence captured on the disposable DB shows **29 public relations listed, 28 RLS-enabled, 0 forced, 33 policies**; `alembic_version` is RLS-off. Head is `b5c100000001` with `d2e4f7a1b903` as historical checkpoint (owner D1). Original evidence files and hashes are preserved unchanged. Source: `CF_SEC_1_C_G2_EVIDENCE_REPORT.md` and `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md`.

`clinics`, `clinic_branches`, `clinic_counters`, `clinic_memberships`, `clinic_settings`, `doctors`, `patients`, `services`, `doctor_schedules`, `doctor_services`, `schedule_exceptions`, `appointments`, `appointment_status_history`, `invoices`, `invoice_items`, `payments`, `refunds`, `queue_entries`, `notification_outbox`, `notifications`, `users`, `auth_sessions`, `auth_tokens`, `audit_logs`, `platform_admins`, `idempotency_keys`.

FORCE RLS: **none** (deferred, O11). Policies: 29 (source-reconstructed; live count BLOCKED – OD-5).

## 7. Findings during baseline (2026-11-25)

1. **CF-SEC-1-A already has a recorded independent review.** `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_0_9J.md` (dated 2026-11-14) records an adversarial re-review of 0.9J with verdict `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN` (13 findings). This contradicts the 2026-11-14 overall audit statement that "no independent re-review of 0.9J exists." The review file is the authoritative evidence; the audit claim should be corrected (CF-BASE-0-02).
2. **Phase 1 remains blocked.** CF-SEC-1-B (owner decision record) and CF-SEC-1-C (G2 baseline) are NOT STARTED; O10/O12/OD-5/OD-16/ANCHOR-1–7 remain open. No Phase 1 implementation may start.
3. **Lighthouse baseline (2026-11-25):** performance 93, accessibility 91, best-practices 96, SEO 91 (home page, production build, desktop). Accessibility 91 < 100 target; remediate axe violations in Pillar 7.
4. **Frontend test harness now exists:** Vitest + RTL + Playwright; 17 unit tests + 3 E2E smoke tests passing.

## 8. Verification checklist for this document

- [x] Every module row cites a file path.
- [x] Endpoint inventory recorded (77 endpoints).
- [x] RLS table list recorded (26 tables, source-verified).
- [x] Test counts recorded (58 files / 661 static tests; frontend 17 + 3 + 5 E2E).
- [x] Unverified/live-blocked items marked.
- [ ] Reviewed by second person (open).

---

*This document is a living baseline. Update it as the codebase changes; never let it drift silently.*