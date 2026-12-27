# Competitor Technical Architecture Assessment (Publicly Observable)

**Date:** 2026-12-25  
**Subject:** Docterz platform as used by Meenakshi Clinic  
**Method:** Public page inspection, URL analysis, privacy/terms review, third-party listings. No intrusive testing.  
**Confidence rule:** VERIFIED / PARTIALLY VERIFIED / INFERRED / UNKNOWN.

## 1. High-level architecture (observed)

```text
[Patient] 
   -> [Clinic marketing website: meenakshiclinic.com (static/site pages)]
       -> link-out CTA
   -> [Docterz web booking SPA: web.docterz.in/#/doctors/{doctorId}/book_online_appointment]
       -> (unknown backend APIs)
   -> [Docterz doctor/reception apps / branded patient app / WhatsApp assistant] (product claims)
```

**VERIFIED:** Separate clinic website and separate Docterz web app domain.  
**INFERRED:** Docterz backend serves multiple client surfaces (web, doctor app, reception, branded patient app, WhatsApp).

## 2. Frontend observations

| Area | Observation | Evidence | Confidence |
|---|---|---|---|
| Clinic website | Simple static multi-page site (HTML pages under `/Pages/`, image assets). | Meenakshi URLs/content | VERIFIED |
| Clinic site tech | No framework fingerprint required; appears static/traditional web pages. | Page structure | PARTIALLY VERIFIED |
| Docterz marketing site | Wix-hosted/static assets on `static.wixstatic.com`. | Page source/content | VERIFIED |
| Docterz web app | `web.docterz.in` uses hash routing (`#/signin`, `#/signup`, `#/doctors/...`). | URLs on Docterz site and booking link | VERIFIED |
| SPA behavior | Static fetch returned no meaningful content; browser probe got `ERR_ABORTED` in this environment. | Tooling observation (2026-12-25) | VERIFIED (observation limit) |
| Responsive design | Meenakshi site includes mobile-friendly layout/content; Docterz markets mobile apps. | Site content | PARTIALLY VERIFIED |
| Public vs authenticated pages | Public booking route appears accessible by link; sign-in/sign-up routes exist. | URLs | PARTIALLY VERIFIED |

## 3. Backend / API observations

| Area | Observation | Confidence |
|---|---|---|
| API endpoints | Not publicly documented; no API schema observed during this pass. | UNKNOWN |
| Request/response structures | UNKNOWN. | UNKNOWN |
| Authentication mechanism | Sign-in/sign-up exist for web app; mobile apps exist. Mechanism (JWT/session/OAuth/OTP) UNKNOWN. | PARTIALLY VERIFIED |
| Session management | UNKNOWN. | UNKNOWN |
| Booking lifecycle | UNKNOWN beyond product claims. | UNKNOWN |
| Status transitions | UNKNOWN. | UNKNOWN |
| Availability management | Marketed as doctor schedule/appointments; implementation unknown. | INFERRED |
| Data validation/error handling | UNKNOWN. | UNKNOWN |
| Rate limiting | UNKNOWN. | UNKNOWN |

## 4. Multi-tenancy assessment (highest priority)

### 4.1 Public signals

- One booking platform domain (`web.docterz.in`) serves doctor-specific booking routes.
- Booking URL includes numeric doctor identifier (`5078806`).
- Docterz markets multi-clinic management and branded patient apps.
- Meenakshi (one clinic/doctor context) uses the shared domain.

### 4.2 Possible tenant models

| Model | Fit with evidence | Confidence |
|---|---|---|
| Shared DB, shared schema, tenant key (`clinic_id`/`doctor_id`) | Most plausible for SaaS with many small clinics and shared web app. | INFERRED (medium) |
| Shared DB, schema-per-tenant | Possible but less common for this scale/product style; no evidence. | UNKNOWN |
| Separate DB per clinic | Unlikely for low-cost SaaS; no evidence. | UNKNOWN |
| Hybrid (shared core + tenant-specific branded app/config) | Plausible: shared backend with per-clinic branding/app config. | INFERRED (medium) |

### 4.3 Tenant boundary questions

| Question | Assessment |
|---|---|
| How is clinic context established? | Likely server-side from doctor/clinic mapping; doctor ID is visible client-side. UNKNOWN internally. |
| Is doctor record clinic-scoped? | Likely yes in business model, but no schema evidence. |
| Can cross-clinic access occur? | UNKNOWN. No evidence of IDOR protections or failures. |
| Tenant identity from URL/token/session/server mapping? | URL carries doctor ID; actual authorization source UNKNOWN. |
| Clinic-specific branding/config? | Yes for branded app and website integration (VERIFIED as product capability). |

**Assessment:** Docterz appears to be a **shared multi-tenant SaaS** with per-doctor/per-clinic configuration. The exact isolation mechanism (app-level only vs DB-enforced RLS/schema isolation) is **UNKNOWN**.

## 5. Security-relevant technical signals

| Signal | Observation | Confidence |
|---|---|---|
| Transport | HTTPS URLs observed. | VERIFIED |
| Third-party SDK/services (privacy policy) | Google Play Services, Google Analytics for Firebase, Firebase Crashlytics, Sentry. | VERIFIED (policy statement) |
| Data collected (policy) | Personal info, contact list, videos/images, device details; log data; cookies mentioned for web/third-party libs. | VERIFIED (policy statement) |
| Account deletion | Email request to `admin@docterz.in`, 7–10 working days. | VERIFIED (policy statement) |
| Security claim | "Commercially acceptable means of protecting it... no method 100% secure". Generic, non-specific. | VERIFIED (policy statement) |
| CSRF/CORS/RLS/rate limits | No public evidence. | UNKNOWN |
| Role model | Marketing implies doctor/reception/patient surfaces; platform admin not public. | INFERRED |

## 6. Operational/scale signals

| Signal | Observation | Confidence |
|---|---|---|
| Multi-surface product | Web app, doctor app, reception app, branded patient app, WhatsApp assistant. | VERIFIED (marketing) |
| Multi-clinic management | Marketed. | VERIFIED (marketing) |
| Integrations | WhatsApp, Google Business review engagement, app stores, Firebase/Sentry/Google services per policy. | PARTIALLY VERIFIED |
| Deployment details | No public infra details. | UNKNOWN |

## 7. ClinicFlow comparison (architecture)

| Area | Docterz (observed) | ClinicFlow (repo) | Evidence |
|---|---|---|---|
| Frontend | Separate clinic website + external booking SPA | React SPA with public booking routes (`/book`, `/book/:clinicId`) and app routes | `frontend/src/App.tsx` |
| Backend | Unknown | FastAPI, 12 v1 routers + v2 public router (`backend/app/api/router.py`, `backend/app/api/v1/*.py`) | repo |
| Multi-tenancy | Doctor-ID routed shared SaaS (inferred) | Clinic-scoped model with RLS/context work in migrations/docs (`clinic_id` patterns, RLS docs) | repo/docs |
| Public booking | External hosted booking page | Native public booking API/pages (`/v1/public/*`, `/v2/public/*`) | repo |
| Ops surfaces | Doctor/reception/patient apps marketed | Reception/queue/appointments/settings/billing/reports pages in one web app | repo |
| Isolation proof | UNKNOWN | Extensive RLS/security design docs exist, but G2 not closed / production-safety not proven | `docs/security/*` |

## 8. Key unknowns requiring owner decision / further evidence

1. Actual tenant identifier model and server-side enforcement.
2. Whether doctor IDs are enumerable and whether object-level authorization prevents cross-tenant access.
3. How availability conflicts/double-booking are prevented.
4. Whether audit logs, rate limits, CSRF, and session controls exist.
5. Whether data is segregated by schema/DB or row-level keys.

## 9. Bottom line

**Technically observable maturity:** Docterz has a real, multi-surface commercial product and a working clinic-to-booking handoff.  
**Technically provable security/architecture quality:** UNKNOWN. Public evidence is insufficient to conclude strong tenant isolation, transaction correctness, or secure API authorization. ClinicFlow should not copy Docterz's unknown internals; it should copy the clear product pattern (simple clinic handoff + multi-surface operations) while proving its own isolation/correctness.
