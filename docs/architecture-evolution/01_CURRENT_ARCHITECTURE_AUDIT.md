# 01 — Current Architecture Audit (actual implementation)

**Audit date:** 2026-11-19
**Mode:** read-only source inspection; no tests executed, no DB/schema changes.
**Evidence convention:** `[C]` confirmed in source; `[T]` supported by previously executed tests (not re-run in this audit); `[I]` inference.

---

## 1. Repository and top-level structure

- Frontend: `frontend/` — React 18 + TypeScript + Vite SPA. Routes in `frontend/src/App.tsx:36-120`; public routes `/` and `/c/:slug` (40-41), workspace `/app/*` (48-109), platform `/platform` (111-120). All pages statically imported (9-25). `[C]`
- Backend: `backend/app/` — FastAPI application assembled in `backend/app/main.py:22-188`, single `api_router` with prefix `/api/v1` (`backend/app/api/router.py:18-28`) including health, auth, public, clinic, catalog, availability, notifications, appointments, queue, billing, reports, platform routers. `[C]`
- API modules are organised as `/clinics/{clinic_id}/...` tenant routers and `/public/...` anonymous routers. `[C]`
- Services hold domain logic (`backend/app/services/*`); models in `backend/app/models/*`; schemas in `backend/app/schemas/*`; DB sessions/RLS helpers in `backend/app/db/session.py`; migrations in `backend/alembic/versions/*`. `[C]`
- Tests in `backend/tests/*` span API flow, tenant isolation, RLS, auth, idempotency, booking, queue, billing, M4 availability, AF-14 outbox and worker. `[C/T]`

## 2. Actual architecture vs expected topology

| Expected (`Architecture.txt`) | Actual |
|---|---|
| Independently branded clinic websites (W1/W2/WN) | One SPA with public directory `/` and per-clinic `/c/:slug` pages; `standalone=1&returnTo=…` mode removes platform navigation and applies `clinic.brand_color` / `clinic.name` (`frontend/src/lib/standalone.ts:26-46`; `frontend/src/components/layout/PublicLayout.tsx:22-55`). `[C]` |
| HTTPS / domain routing / request validation / rate limiting at edge | Deployment concern (HTTPS not enforced in code); `CORSMiddleware` from `FRONTEND_ORIGINS` (`main.py:41-55`); rate-limit middleware registered **only in production** (`main.py:61-63`), token bucket in `core/rate_limit.py:24-117`. `[C]` |
| Public Clinic API / Auth / Staff API / Platform Admin API | **Four prefixes in one FastAPI app**, not separate services: `/api/v1/public/*` (`public.py:28`), `/api/v1/auth/*`, `/api/v1/clinics/{id}/*` staff routes, `/api/v1/platform/*` (`platform.py`). Public routes use `get_anonymous_request_db`; staff routes use `get_clinic_context` + `get_request_db`; platform uses `get_platform_db`. `[C]` |
| One modular backend | Yes — services/modules are separated and share a single DB session factory. `[C]` |
| Tenant Management / Config / Identity / Booking / Tracking / Reception / Doctor / Queue / Billing / Reports / Audit | All modules exist: `services/tenancy.py`, `api/v1/clinic.py`, `services/auth.py` + `core/security.py`, `services/booking.py` + `availability.py`, patient-facing notifications/appointments (`api/v1/notifications.py`, `availability/patient-impacts`), reception/doctor API surfaces, `services/queue.py`, `services/billing.py`, `services/reports.py`, `services/audit.py`. `[C]` |
| Central DB backend-only | No frontend DB access; all data via `lib/api.ts` fetch client (`api.ts:80-126`). `[C]` |
| Single authoritative PostgreSQL with tenant isolation and RLS | One DB, RLS enabled on ~26 tenant tables in `ec102d445fbc_enable_rls_policies.py:110-160`; clinic-only predicates; additional hardening migrations. `[C/T]` |
| Audit records | `AuditLog` table and `write_audit` (`services/audit.py:10-30`) called from booking, status changes, billing, configuration, availability, queue, platform. `[C]` |

**Architectural deviation:** the expected diagram implies three *separate* API surfaces at the boundary; the implementation realises them as route groups inside one process, with distinct dependencies. This preserves logical separation but not deployment-level separation. `[C/I]`

## 3. Actual request path (authenticated tenant)

`frontend api.ts` → `POST/GET /api/v1/clinics/{clinic_id}/...` → `get_clinic_context_with_rls` (`deps.py:266-286`) → `get_current_user` → `get_token_identity` (`deps.py:53-79`, v2 JWT with `sid`+`ctx`) → `get_request_db` (`deps.py:82-155`) calls DB `app.begin_request_context(:sid, raw_cookie, nonce)` and `set_user_context` → `resolve_clinic` (`tenancy.py:141-200`) validates active membership and calls `set_clinic_context` → handler queries filtered by `clinic_id`, RLS applies. `[C]`

## 4. Actual request path (anonymous public)

`GET /api/v1/public/clinics`, `/{slug}`, `/{slug}/availability`, `POST /{slug}/book` (`public.py:97-198`) → `get_anonymous_request_db` (`deps.py:244-251`, no token/membership) → definer `app.public_clinic_directory()` / `app.public_clinic_profile(slug)` → `get_public_clinic` sets clinic GUC (`tenancy.py:90-128`) → queries via `generate_slots(public=True)` and `create_booking(public=True)`. `[C]`

Important: the owner-approved target design SC-01/SC-02/SC-05 expects a zero-grant `clinicflow_public` role and a narrowly scoped definer booking function; the current code uses the anonymous session with clinic GUC and direct writes to `patients`/`appointments`. This is a **confirmed architectural mismatch** against the security target documents, though existing Req9/Req10 tests report cross-clinic denial. `[C/T]`

## 5. Actual data layer

- Tenant tables carry `clinic_id` with composite FKs (e.g., doctor/patient/service scoped to clinic — `docs/engine/SCHEDULING_RULES.md:30-31` reflecting models/migrations). `[C]`
- Double-booking prevention: GiST exclusion constraint on `(clinic_id, doctor_id, tstzrange(occupied_start_at, occupied_end_at))` for active non-walk-in statuses (`a39c3680c0c7_initial_schema.py:740-751`); violated as SQLSTATE `23P01` mapped to `SLOT_UNAVAILABLE` (`booking.py:368-377`). `[C/T]`
- Payments/receipts derive from `Payment` + `Refund` rows via `invoice_totals` (`services/serializers.py:18-25`); no duplicated appointment store anywhere in the public frontend. `[C]`
- Offline CLI seed writes appointments directly (`app/cli.py:240-262, 732-890`) — not an HTTP path; operator awareness item, not a runtime source-of-truth conflict. `[C]`

## 6. Module summaries

| Module | Actual | Notable deviation |
|---|---|---|
| Reception | `Appointments.tsx` + `api/v1/appointments.py`, `services/booking.py` status transitions; filters, walk-in, reschedule, cancel. `[C]` | Receptionist can `complete` via queue `done` but not via `change_status('complete')` — divergent role maps (`queue.py:94-99,143-154` vs `booking.py:616,627-628`). |
| Doctor | `Availability.tsx`, `api/v1/availability.py`, `services/availability_ops.py`; own-scope enforced in `_doctor_for_write` (`availability_ops.py:78-101`). `[C]` | Delay/unavailability create `AvailabilityImpact` estimates; never modify `Appointment.start_at`. `[C]` |
| Queue | `Queue.tsx`, `queue.py`; atomic clinic-scoped counters (`counters.py:11-28`), DB uniqueness (`models/appointment.py:146-154`). `[C]` | Same completion-permission divergence. |
| Billing | `PaymentModal.tsx`, `Billing.tsx`, `api/v1/billing.py`, `services/billing.py`; idempotent payments, RLS/role scoping. `[C]` | Refunds have no idempotency key and no row lock (`billing.py:402-472`, `api/v1/billing.py:153-166`). |
| Reports | `reports.py` four endpoints, admin/receptionist only, all clinic-filtered (`services/reports.py:46-367`). `[C]` | No doctor/patient reports by design. |
| Clinic config | `clinic.py`, `catalog.py`, `Settings.tsx`; admin-only mutations, audited. `[C]` | Unused legacy role aliases remain; no behavioural impact. |
| Patient tracking | Patient role can list own appointments (`booking.py:788-791`), view own invoices/receipts (`billing.py:70-77,206-212`) and notifications (`notifications.py:50-53,75-79`); public confirmation shows reference. `[C]` | No public "track by reference with patient verification" endpoint; tracking requires authenticated patient session. Expected `TRACK` module exists only as logged-in patient views. |

## 7. Operational hazards found (detail in `05_ARCHITECTURE_GAP_ANALYSIS.md`)

1. `/ready` always returns 503 because `_probe_public`/`_probe_ledger` are hard-coded `_UNAVAILABLE` (`health.py:293-310`), despite ledger functions now existing in migrations. `[C]`
2. Tenant worker creates an RLS-less session while `_require_valid_context` fails closed → outbox processing cannot run (`worker.py:36-48,59-81`); AF-15 tests explicitly do not claim DB-backed verification. `[C/T]`
3. `begin_public_context` exists but is never called by app code; public context sets only clinic GUC. `[C]`
4. `trusted_*` getters exist but no RLS policy uses them; policies still read GUCs. `[C]`
5. Rate limiting active only in production and derives client identity after middleware ordering (`core/rate_limit.py:105-117`; `main.py:61-63`). `[C]`
6. `cf_ctx` `Secure` flag defaults false (`config.py:74`); no CSRF token, but access token is header-borne. `[C]`

## 8. Evidence references

All file/line references above are direct source reads performed during this audit. Test-based statements are labelled `[T]` and refer to previously executed suites (`test_req9_*`, `test_req10_*`, `test_rls_*`, `test_stage4_*`, `test_af15_*`); **no test was executed during this audit**, and the disposable Postgres port `:55432` was not listening, so no live DB verification was possible.
