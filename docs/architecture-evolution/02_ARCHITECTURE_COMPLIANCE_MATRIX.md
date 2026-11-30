# 02 — Architecture Compliance Matrix (requirement by requirement)

**Method:** each row states the expected requirement (from `00_EXPECTED_ARCHITECTURE_REQUIREMENTS.md`), the observed implementation, file:line evidence, concrete API/function/model/DB objects, status, gap + impact, and a recommendation. Statuses: MATCH / PARTIAL MATCH / MISMATCH / NOT IMPLEMENTED / NOT VERIFIED / NOT APPLICABLE.

**Evidence labels:** `[C]` source-confirmed; `[T]` previously executed test evidence (not re-run here); `[I]` inference.

---

## A. Overall architecture (AR-01…AR-17)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| AR-01 | Independently branded clinic websites, reusable for N clinics | One SPA; `/c/:slug`, `standalone=1` mode with validated `returnTo`, clinic name/colour | `App.tsx:41`; `standalone.ts:26-46`; `PublicLayout.tsx:22-55` `[C]` | `resolveStandaloneContext`, `PublicLayout` | PARTIAL MATCH | Branding is data-driven in one build, not separate per-domain deployments; limits truly independent branding | Decide if separate hosts/themes are required; otherwise document shared-SPA branding as accepted design |
| AR-02 | Patients enter via clinic websites | Public directory and booking routes unauthenticated | `App.tsx:40-41`; `public.py:97-198` `[C]` | `/public/clinics/*` | MATCH | — | — |
| AR-03 | Distinct staff and platform-admin applications | One SPA, role-guarded `/app/*` and `/platform` | `App.tsx:48-120`; `RequireRole/RequirePlatform` 127-158 `[C]` | React Router guards | PARTIAL MATCH | Logical separation only; single build/origin | Document or implement deployment separation if required |
| AR-04 | HTTPS/domain routing + validation/rate limiting at edge | CORS from env; rate-limit middleware production only; HTTPS deploy-time | `main.py:41-63`; `core/rate_limit.py:24-117` `[C]` | CORSMiddleware, token bucket | PARTIAL MATCH | Dev has no rate limiting; identity for limiter computed after middleware | Wire limiter identity earlier; document HTTPS edge config |
| AR-05 | Three separate API surfaces behind auth | Three route prefixes in one app with distinct dependencies | `api/router.py:18-28`; `public.py:28`; `platform.py` `[C]` | api_router | PARTIAL MATCH | Logical, not process-level, separation | Accept if documented; otherwise split apps |
| AR-06 | One modular backend | Services/API/models separated | `backend/app/services/*`, `api/v1/*` `[C]` | Service modules | MATCH | — | — |
| AR-07 | Tenant/domain resolution in core | `get_public_clinic` by slug, `resolve_clinic` by membership | `tenancy.py:90-128,141-200` `[C]` | definer `app.public_clinic_profile` | MATCH | — | — |
| AR-08 | Config: branding, doctors, services, timings | `clinic.py`/`catalog.py` settings, services, schedules | `api/v1/clinic.py`, `catalog.py:169-752` `[C]` | ClinicSettings, Doctor, Service, DoctorSchedule | MATCH | — | — |
| AR-09 | Identity separate from tenant management | `services/auth.py` + `core/security.py` split from `tenancy.py` | `deps.py:266-322`; `security.py:42-119` `[C]` | JWT v2 proof, `require_roles` | MATCH | — | — |
| AR-10 | Core modules enumerated | Booking, tracking, reception, doctor, queue, billing, reports, audit all present | `api/router.py:18-28`; `services/audit.py:10-30` `[C]` | All service modules | MATCH | Tracking is limited (see PT-*) | See patient-tracking rows |
| AR-11 | Booking fans out to reception/doctor/queue/billing | Appointment rows + invoice + staff notices visible to all; doctor not notified | `booking.py:387-416`; `notifications.py:463-497` `[C]` | `notify_staff` | PARTIAL MATCH | Doctors omitted from new-booking notification | Include doctors in staff notice where policy allows |
| AR-12 | Data layer backend-access-only | No frontend DB client; all via `api.ts` | `api.ts:80-139`; public pages `[C]` | fetch client | MATCH | — | — |
| AR-13 | Single authoritative DB with RLS | One Postgres DB; RLS on ~26 tables | `ec102d445fbc:110-160` `[C/T]` | clinicflow_app policies | MATCH | FORCE RLS deferred (roadmap, not scored) | — |
| AR-14 | Private file storage only where required; audit records | Audit table implemented; no private file storage present | `models/platform.py` AuditLog; `audit.py:10-30` `[C]` | audit_logs | NOT APPLICABLE (no file storage requirement active) | No file-storage feature exists | Revisit if attachments are introduced |
| AR-15 | All core modules write same DB | Verified across services; single commit patterns | `booking.py:437`, `billing.py:400`, `queue.py`, `audit.py` `[C]` | SessionLocal | MATCH | — | — |
| AR-16 | DB returns tenant-scoped results | clinic_id filters plus RLS | `tenancy.py:162`; `ec102d445fbc:330-448` `[C/T]` | RLS GUC | MATCH | — | — |
| AR-17 | Three distinct response contracts | Staff/admin/public handlers differ; public booking returns full `AppointmentOut` (patient/invoice/queue) | `public.py:165-198`; `schemas/appointment.py:45-64` `[C]` | AppointmentOut | PARTIAL MATCH | Public projection broader than security target SC-03 | Introduce minimal public confirmation projection (breaking change, coordinate with owner) |

## B. Frontend/backend separation (FB-01…FB-06)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| FB-01 | Thin frontend, domain rules in backend | Slot rules, idempotency, validation, persistence all backend | `availability.py:119-269`; `booking.py:304-439`; `patients.py:27-37` `[C]` | Service layer | MATCH | — | — |
| FB-02 | Single API communication pattern | One client with Bearer + cookie + 401 refresh | `api.ts:3-4,80-139` `[C]` | api.request | MATCH | — | — |
| FB-03 | No duplicated business logic | Phone regex duplicated frontend/backend; slot picker duplicated; minor brand-colour literals | `ClinicBooking.tsx:37-46,347-425`; `patients.py:24-37`; `SlotPicker.tsx:48-126` `[C]` | validation helpers | PARTIAL MATCH | Rule drift risk | Extract shared validation contract or expose server hint; reuse `SlotPicker` in public flow |
| FB-04 | No direct DB access from website | None found | `pages/public/*` API-only `[C]` | — | MATCH | — | — |
| FB-05 | Stable contract between UI and API | Hand-maintained TS mirrors of Pydantic schemas | `types.ts:47-97` vs `schemas/clinic.py:9-67` `[C]` | DTOs | PARTIAL MATCH | Schema drift possible | Generate client types from OpenAPI in future |
| FB-06 | Config coupling explicit | `VITE_API_URL`, `FRONTEND_ORIGINS`, separate `VITE_STANDALONE_RETURN_ORIGINS` | `api.ts:3`; `config.py:73,153-155`; `standalone.ts:20-24` `[C]` | two allowlists | PARTIAL MATCH | Two origin lists must be coordinated manually | Document/validate both lists together |

## C. Tenant architecture (TN-01…TN-08)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| TN-01 | Clinic identity from URL path, server-validated | All tenant routers use `/clinics/{clinic_id}` typed UUID; membership check | `deps.py:266-282`; `tenancy.py:141-200` `[C/T]` | get_clinic_context | MATCH | — | — |
| TN-02 | Membership validated server-side, no default clinic | Active membership query; no fallback to first clinic | `tenancy.py:144-162` `[C/T]` | ClinicMembership | MATCH | — | — |
| TN-03 | Generic 404 for private-context failures | All failures funnel to bare `NotFoundError()` | `tenancy.py:131-138`; `errors.py:19-21` `[C/T]` | Req9 behaviour | MATCH | — | — |
| TN-04 | Transaction-local context | `set_config(..., true)`, replayed on `after_begin`, cleared | `db/session.py:62-83,336-355` `[C/T]` | RLSSession | MATCH | — | — |
| TN-05 | Doctor own-data enforcement | App-layer `context.doctor.id` checks; no DB policy | `booking.py:77-87,594-597`; `availability_ops.py:78-101` `[C]` | application checks | PARTIAL MATCH | A missed route could expose clinic-wide doctor data | Add doctor-owned RLS predicates or central query guard |
| TN-06 | Patient own-data enforcement | App-layer checks in appointments, billing, notifications; no DB policy | `booking.py:788-791`; `billing.py:70-77,206-212`; `notifications.py:50-53` `[C/T]` | application checks | PARTIAL MATCH | Same class of risk as TN-05 | Add patient-owned predicates / shared scoping helper |
| TN-07 | RLS clinic isolation | Clinic-only policies on tenant tables | `ec102d445fbc:181-448`; `test_req10_*`, `test_rls_*` `[C/T]` | 26 policies | MATCH | — | — |
| TN-08 | Trusted DB context getters used by policies | Ledger and `trusted_*` getters exist but no policy uses them; GUCs still trusted | `f0a7c3b91e46:11-14,252-321`; policy migration `[C]` | app.trusted_user_id etc. | MISMATCH | Gap between approved target (SC-08/09) and runtime; forged-GUC protection only proven at function level | Apply R4 getter flip via migration after approval; re-run negative tests |

## D. Public clinic website integration (PW-01…PW-08)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| PW-01 | Directory via public API | `GET /public/clinics`, definer projection | `public.py:97-125` `[C]` | public_clinic_directory | MATCH | — | — |
| PW-02 | Profile via public API | `GET /public/clinics/{slug}` | `public.py:128-132`; `tenancy.py:90-128` `[C]` | public_clinic_profile | MATCH | — | — |
| PW-03 | Availability via public API | `GET /public/clinics/{slug}/availability` with `public=True` | `public.py:135-162` `[C]` | generate_slots | MATCH | — | — |
| PW-04 | Booking via public API, shared core | `POST .../book` → `create_booking(public=True)` | `public.py:165-198`; `booking.py:304` `[C]` | create_booking | MATCH | — | — |
| PW-05 | Website never accesses DB | None found | `pages/public/*` `[C]` | — | MATCH | — | — |
| PW-06 | Branding/config from backend data | `brand_color`, `name`, `opening_hours`, `timezone`, `currency` consumed | `ClinicBooking.tsx:204,227,418`; `PublicLayout.tsx:20` `[C]` | ClinicPublic | MATCH | Directory sets `opening_hours=None` (`public.py:120`) → "Hours vary" | Populate directory hours if desired |
| PW-07 | Support for embedded clinic websites | Allowlisted `returnTo`, standalone layout | `standalone.ts:26-46`; `PublicLayout.tsx:22-55` `[C]` | standalone context | MATCH | — | — |
| PW-08 | Independently branded separate websites | Not implemented; one SPA in standalone mode | `App.tsx:40-41`; no per-domain code `[C/I]` | — | PARTIAL MATCH | Cannot deploy distinct themes/domains without duplicating SPA config | Confirm requirement; if real, plan theme/host config |

## E. Appointment & booking flow (DF-01…DF-06, BK-01…BK-05)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| DF-01 | Patient→Website→API→DB→Staff participants | Implemented | `public.py:165-198`; `Bookings` frontend `[C]` | — | MATCH | — | — |
| DF-02 | Booking originates at website | Yes | `ClinicBooking.tsx:112-122` `[C]` | POST /book | MATCH | — | — |
| DF-03 | Backend resolves clinic and validates | definer profile + `validate_phone_for_clinic` + `resolve_service` | `public.py:175-179`; `availability.py:65-106` `[C]` | — | MATCH | — | — |
| DF-04 | Tenant-scoped appointment persisted | clinic_id set by context; insert + exclusion constraint | `booking.py:350-377` `[C/T]` | appointments | MATCH | — | — |
| DF-05 | Clinic-branded confirmation via website | Confirmation uses clinic name/colour; reference displayed | `ClinicBooking.tsx:638-676` `[C]` | BookingConfirmation | MATCH | Confirmation lost on refresh (DEF-003, separate defect) | Persist reference in URL/sessionStorage |
| DF-06 | Staff authorized clinic-scoped read | list/detail filters + RLS | `booking.py:783-817`; `booking.py:77-87` `[C/T]` | get_appointment_for_context | MATCH | — | — |
| BK-01 | Booking idempotency | Clinic-scoped hash, advisory lock, ON CONFLICT replay/mismatch | `booking.py:180-301,327-329,417-436` `[C/T]` | idempotency_keys | MATCH | Scope clinic-wide, not user-namespaced | Consider user namespacing |
| BK-02 | Slot/booking rules server-side | min notice, max advance, buffers, schedules, exceptions, exact-slot match | `availability.py:119-269`; `booking.py:334-344` `[C]` | bookable_slot | MATCH | Validation errors flattened to 409 SLOT_UNAVAILABLE | Preserve 422 semantics where meaningful |
| BK-03 | Invoice created at booking | `_create_invoice` with item and status | `booking.py:123-152,387-389` `[C]` | invoices/invoice_items | MATCH | — | — |
| BK-04 | Notifications and audit | Patient email + staff in-app; audit; patient in-app if portal user | `booking.py:390-416`; `notifications.py:463-535` `[C]` | notification_outbox, audit_logs | PARTIAL MATCH | Doctor not notified of new booking | Add doctor to staff notices |
| BK-05 | Visible to reception/doctor | Same DB rows, clinic scoping, staff notices | `booking.py:783-817` `[C/T]` | — | MATCH | — | — |

## F. Database architecture (DB-01…DB-07)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| DB-01 | Single authoritative DB | One Postgres cluster; runtime/migration DSNs separated | `config.py:44-47`; `alembic/env.py:12-20` `[C]` | — | MATCH | — | — |
| DB-02 | No conflicting website appointment store | No localStorage/IndexedDB/DB writes in public frontend | `pages/public/*` `[C]` | — | MATCH | — | — |
| DB-03 | RLS enabled on tenant tables | ~26 tables, `clinicflow_app` policies | `ec102d445fbc:110-160` `[C/T]` | — | MATCH | — | — |
| DB-04 | Tenant FK integrity | Composite FKs same clinic | `SCHEDULING_RULES.md:30-31`; models/migrations `[C]` | — | MATCH | — | — |
| DB-05 | No double booking | GiST exclusion + 23P01 mapping | `a39c3680c0c7:740-751`; `booking.py:368-377` `[C/T]` | appointments_no_double_booking | MATCH | — | — |
| DB-06 | DB role separation | clinicflow_app/rls_runtime/definer/platform/auth/auth_worker | `b1d4f6a90c72`, `d9c2e4b17f60`, `d3a7f1c9b205`, `e4b7c1d9a206`, `f0a7c3b91e49` `[C]` | Roles | MATCH | Dev compose uses superuser `clinicflow` (`docker-compose.yml:5-7`) | Document dev-only limitation |
| DB-07 | Source-of-truth for all writes | HTTP paths use services; CLI seed writes directly offline | `cli.py:240-262,732-890` `[C]` | seed | PARTIAL MATCH | Offline seed bypasses booking rules; safe if never used on production | Add guard/flag forbidding seed writes outside disposable DB |

## G. Security & RLS (SC-01…SC-10, SR-01…SR-06)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| SC-01 | Public context read-only, no staff/patient/appointment access | `begin_public_context` exists but unused; app uses anonymous session + clinic GUC | `deps.py:244-251`; `tenancy.py:109`; `f0a7c3b91e46:192-247` `[C]` | begin_public_context | MISMATCH | Potential clinic-wide read if a future public route queries clinic tables | Use narrow public context/role per target design |
| SC-02 | Public booking via narrowly scoped operation, not general write | Direct writes to patients/appointments under clinic GUC | `public.py:180-198` `[C]` | create_booking | MISMATCH | Architectural deviation from owner-approved target; current routes constrained, but boundary weaker | Implement definer-only F22 booking (owner decision required) |
| SC-03 | Minimal public confirmation, no patient/invoice/queue | Returns full `AppointmentOut` including patient, invoice, queue | `public.py:167`; `schemas/appointment.py:45-64` `[C]` | AppointmentOut | MISMATCH | More data than target; includes caller's own PII/invoice/queue but breaks projection contract | Add PublicBookingConfirmation projection |
| SC-04 | Server-side tenant resolution, never caller GUCs | Clinic resolved server-side; GUCs set only by application after validation | `tenancy.py:141-162`; `db/session.py:347-355` `[C/T]` | — | MATCH | — | — |
| SC-05 | Definer booking with FKs/exclusion/audit/idempotency | Booking uses application transaction + DB constraints; not definer-only | `booking.py:258-439` `[C]` | create_booking | PARTIAL MATCH | Mechanics present, boundary differs | See SC-02 |
| SC-06 | Public role zero table grants | No `clinicflow_public` role used at runtime; anonymous session inherits clinicflow_app | `deps.py:244-251` `[C]` | role model | MISMATCH | Target role separation absent | Introduce public role per design |
| SC-07 | Separated DB roles with minimal grants | 5 roles present with narrow function grants and DML revokes | migrations listed in `01_CURRENT_ARCHITECTURE_AUDIT.md` §5 `[C]` | roles | MATCH | Public role missing (SC-06) | — |
| SC-08 | Context failure → NULL → 0 rows → 401 | Auth path fails closed; RLS policies still use GUCs, not trusted getters | `deps.py:118-128`; `f0a7c3b91e46:11-14` `[C/T]` | — | PARTIAL MATCH | Target getter flip missing | See TN-08 |
| SC-09 | Validated request context at DB boundary | v2 JWT + `cf_ctx` proof + `begin_request_context` ledger | `security.py:42-119`; `deps.py:82-155`; `f0a7c3b91e46:85-177` `[C/T]` | app.begin_request_context | MATCH | — | — |
| SC-10 | FORCE RLS deferred | Explicitly deferred to Stage 5; no FORCE RLS | `0_9D.md:1238`; migrations `[C]` | — | NOT APPLICABLE | Postponed by owner decision — not scored | Revisit at Stage 5 |
| SR-01 | Strong auth/session handling | Argon2, v2 tokens, reuse detection, generic errors | `services/auth.py:177-245,313-373`; `test_stage4_http.py` `[C/T]` | — | MATCH | — | — |
| SR-02 | Rate limiting | Token bucket, production-only middleware; client identity after middleware; specific limits unused | `main.py:61-63`; `rate_limit.py:96-117,246-249` `[C]` | RateLimitMiddleware | PARTIAL MATCH | Bypassable via `X-API-Key`; no per-route limits | Fix identity sourcing; enable per-route limits |
| SR-03 | Secure cookies | `cf_ctx` HttpOnly/SameSite=lax; `Secure` from `cookie_secure` default false | `deps.py:31-40`; `config.py:74` `[C]` | cf_ctx | PARTIAL MATCH | Production deployment must set `COOKIE_SECURE=true`; no CSRF token (header-borne access token mitigates) | Add startup guard for production |
| SR-04 | Validation + sanitized errors | Pydantic schemas, AppError handlers, `hide_parameters=True`, generic 404 | `main.py:105-178`; `session.py:20`; `errors.py` `[C/T]` | — | MATCH | 422 details echo field errors (expected) | — |
| SR-05 | Billing authorization | Staff-only payment/refund/list; patient/doctor own invoice/receipt | `billing.py:43,58-60,324-325,410-411,485-486` `[C/T]` | require_roles | MATCH | — | — |
| SR-06 | Idempotency across write operations | Booking, patient, payment yes; refunds no | `booking.py`; `catalog.py:444-521`; `billing.py:73-141`; no refund key `[C]` | idempotency_keys | PARTIAL MATCH | Duplicate refunds possible | Add refund idempotency + row lock |

## H. Reception & doctor workflows (RD-01…RD-06)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| RD-01 | Reception daily calendar/filters | Diary with Today/Tomorrow, doctor/status filters, search | `Appointments.tsx:91-124,126-153` `[C]` | appointments query | MATCH | — | — |
| RD-02 | Check-in + queue token | `check_in` transition + `add_to_queue` atomic counter | `booking.py:602-607,155-177`; `counters.py:11-28` `[C]` | queue_entries | MATCH | — | — |
| RD-03 | Doctor call/start/complete | Queue actions with doctor own-scope | `queue.py:91-185` `[C]` | QUEUE_TRANSITIONS | MATCH | — | — |
| RD-04 | Role map authoritative and consistent | Two divergent transition tables | `booking.py:602-623` vs `queue.py:23-28,94-99` `[C]` | transitions | PARTIAL MATCH | Receptionist can complete via queue but not via status route | Unify transition policy in one module |
| RD-05 | Doctor own availability controls | Delay/unavailable/restore own-scoped | `availability_ops.py:78-101,362-643` `[C]` | ScheduleException | MATCH | — | — |
| RD-06 | Reception sees operational changes | Staff doctor list, affected list, diary strip | `availability.py:216-279`; `Appointments.tsx` strip `[C]` | AvailabilityImpact | MATCH | — | — |

## I. Billing & payment flow (BL-01…BL-07)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| BL-01 | Invoice from appointment | `_create_invoice` at booking | `booking.py:123-152` `[C]` | invoices | MATCH | — | — |
| BL-02 | Eligibility (completed only) | `_ensure_checkout_eligible` | `billing.py:105-122,334` `[C]` | — | MATCH | — | — |
| BL-03 | Idempotent payments + locking | Header/payload key, scoped reservation, FOR UPDATE invoice | `api/v1/billing.py:73-141`; `billing.py:331` `[C/T]` | idempotency_keys | MATCH | — | — |
| BL-04 | Receipt + history | get_receipt_for_context, payment list, invoice totals from payments/refunds | `billing.py:125-214,237-266,475-579` `[C]` | receipts/payments | MATCH | Print defect is UI-only (DEF-001) | — |
| BL-05 | Refunds separated from revenue | Reports subtract refunds; invoice status derived | `reports.py:79-87`; `serializers.py:18-25` `[C]` | refunds | MATCH | — | — |
| BL-06 | Refund integrity/idempotency | No key, no row lock | `billing.py:402-472` `[C]` | refunds | PARTIAL MATCH | Retry/concurrency can create duplicate refunds | Add idempotency + FOR UPDATE |
| BL-07 | No card data / no gateway | Desk payments only | `PaymentModal.tsx:185-187` `[C]` | — | MATCH | — | — |

## J. Queue management (QU-01…QU-05)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| QU-01 | Sequential clinic-scoped tokens | Atomic counter per branch/doctor/day | `counters.py:11-28`; DB unique constraints `[C]` | clinic_counters | MATCH | — | — |
| QU-02 | Queue status visibility | Kanban board with polling | `Queue.tsx:31-46,129-192` `[C]` | — | MATCH | — | — |
| QU-03 | Transitions enforced | `QUEUE_TRANSITIONS` with role checks | `queue.py:23-28,94-104` `[C]` | — | MATCH | — | — |
| QU-04 | Appointment coupling | Queue start/done/skip updates appointment status + history | `queue.py:130-168` `[C]` | — | MATCH | — | — |
| QU-05 | No public queue/PII | No public queue endpoint | `RECEPTION_QUEUE_REVIEW.md:12`; `public.py:97-198` `[C]` | — | MATCH | — | — |

## K. Patient appointment tracking (PT-01…PT-05)

| ID | Expected | Actual | Evidence | Objects | Status | Gap / impact | Recommended direction |
|---|---|---|---|---|---|---|---|
| PT-01 | Secure tracking module with patient verification | Authenticated patient session is the verification; no anonymous reference lookup | `booking.py:788-791`; `App.tsx:40-46` `[C]` | patient role | PARTIAL MATCH | Requirement of "verification" is only auth, not reference+identity proof | Define tracking contract explicitly |
| PT-02 | Patient sees own appointments only | `Appointment.patient_id == context.patient.id` | `booking.py:788-791` `[C/T]` | — | MATCH | — | — |
| PT-03 | Patient sees own notifications | user_id + clinic_id filters | `notifications.py:50-53,75-79` `[C/T]` | — | MATCH | — | — |
| PT-04 | Patient sees invoice/receipt for own visits | `get_invoice_for_context`/`get_receipt_for_context` own checks | `billing.py:70-77,206-212` `[C]` | — | MATCH | — | — |
| PT-05 | Appointment timing updates (M4) | `patient-impacts` endpoint, estimated vs rescheduled labels | `availability.py:282-335` `[C]` | AvailabilityImpact | MATCH | — | — |

---

## Status counts by category (for scoring in `06_ARCHITECTURE_COMPLIANCE_SUMMARY.md`)

| Category | M | P | MM | NI | NV | NA | Total |
|---|---|---|---|---|---|---|---|
| Overall architecture | 10 | 6 | 0 | 0 | 0 | 1 | 17 |
| Frontend/backend separation | 3 | 3 | 0 | 0 | 0 | 0 | 6 |
| Tenant architecture | 5 | 2 | 1 | 0 | 0 | 0 | 8 |
| Public website integration | 7 | 1 | 0 | 0 | 0 | 0 | 8 |
| Appointment/booking | 10 | 1 | 0 | 0 | 0 | 0 | 11 |
| Database architecture | 6 | 1 | 0 | 0 | 0 | 0 | 7 |
| Security & RLS | 6 | 5 | 4 | 0 | 0 | 1 | 16 |
| Reception/doctor | 5 | 1 | 0 | 0 | 0 | 0 | 6 |
| Billing/payment | 6 | 1 | 0 | 0 | 0 | 0 | 7 |
| Queue | 5 | 0 | 0 | 0 | 0 | 0 | 5 |
| Patient tracking | 4 | 1 | 0 | 0 | 0 | 0 | 5 |

No requirement was marked NOT VERIFIED in this matrix because every row was traced to source or previously executed test evidence; limitations of that evidence are stated in `01` and `06`.
