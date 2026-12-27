# Competitor Booking Workflow Analysis — Meenakshi Clinic -> Docterz

**Date:** 2026-12-25  
**Method:** Public read-only observation of clinic website, Docterz marketing pages, public URLs, and third-party listings. No real booking/payment submitted.  
**Limitation:** The Docterz booking SPA (`web.docterz.in`) did not render meaningful content via static fetch and a browser-navigation probe returned `ERR_ABORTED` in this environment; therefore the in-app booking UI steps are partially inferred from URL structure and product claims.

## 1. Entry points observed

| Entry point | URL / mechanism | Evidence | Confidence |
|---|---|---|---|
| Clinic website CTA | "Book An Appointment" -> `https://web.docterz.in/#/doctors/5078806/book_online_appointment` | Meenakshi home page (E1) | VERIFIED |
| WhatsApp chatbot | +91 91560 92797 ("send Hi") | Meenakshi home page (E1) | VERIFIED |
| Branded patient app | Google Play `com.docterz.connect.meenakshiclinic` | Meenakshi home page (E1) | VERIFIED |
| Docterz web auth | `https://web.docterz.in/#/signin`, `#/signup` | Docterz site links (E3/E4) | VERIFIED |

## 2. Reconstructed patient journey (best-effort)

### Step A — Clinic discovery (clinic-owned website)
- Patient lands on `meenakshiclinic.com`.
- Sees doctor, two branches, services, contact info.
- Chooses "Book An Appointment".

**Confidence:** VERIFIED.

### Step B — Redirect to Docterz booking engine
- Browser navigates to `web.docterz.in` hash route containing doctor ID `5078806` and action `book_online_appointment`.
- Clinic identity is not in the visible URL; doctor identity is.
- The booking app is on a different domain than the clinic website.

**Confidence:** VERIFIED for redirect/URL pattern; UNKNOWN for how clinic is resolved server-side from doctor ID.

### Step C — Doctor/clinic context resolution (inferred)
- The SPA likely loads doctor profile/clinic context for doctor `5078806`.
- Given two branches exist on clinic site, branch selection may be required; but this was not publicly observable in the SPA.
- Docterz markets "Manage multiple clinics..." so doctor-to-clinic/branch mapping likely exists.

**Confidence:** INFERRED.

### Step D — Slot selection / patient details (inferred from product claims)
Docterz marketing/third-party listings claim "online appointment booking", "doctor schedule & appointments", "queue management", WhatsApp booking. The booking page likely collects patient details and slot selection, but exact fields and validation are **UNKNOWN**.

**Confidence:** INFERRED (low detail).

### Step E — Confirmation / notifications (inferred)
Docterz markets patient communication, WhatsApp assistant, patient app. Confirmation channel (SMS/WhatsApp/app/email) is **UNKNOWN** for this specific clinic flow.

**Confidence:** INFERRED.

### Step F — Clinic-side handling (inferred from product)
Docterz markets reception app, queue management, case paper, billing, appointment history/status. Receptionist/doctor likely manage the booking in Docterz apps/web.

**Confidence:** PARTIALLY VERIFIED (product capability claims).

## 3. Workflow questions from the brief

| Question | Observation | Confidence |
|---|---|---|
| Does booking belong to same company as clinic site? | No. Clinic site is Meenakshi Clinic; booking is Docterz (`web.docterz.in` / Docterz Health-Tech Labs Pvt Ltd per policy). | VERIFIED |
| Separate SaaS platform? | Yes. | VERIFIED |
| Common booking engine for multiple clinics? | Very likely; URL pattern is generic (`/doctors/{id}/book_online_appointment`) and product is marketed to doctors/clinics. | PARTIALLY VERIFIED |
| Separate tenant/subdomain/identifier per clinic? | Doctor numeric ID visible in URL. Clinic identifier not visible. Subdomain-per-clinic not observed. | PARTIALLY VERIFIED |
| How is clinic identity maintained during redirect? | By outbound link containing doctor ID; server-side resolution unknown. | PARTIALLY VERIFIED |
| How is doctor identity maintained? | In URL path segment (`5078806`). | VERIFIED |
| How is patient associated with correct clinic? | UNKNOWN (likely via doctor/clinic mapping after booking; not observable). | UNKNOWN |
| Embedded, redirected, or API-integrated? | Redirect/link-out from clinic website. Branded app and WhatsApp are separate channels. | VERIFIED |
| URL exposes clinic/doctor identifiers? | Doctor ID exposed. No clinic slug/UUID visible. | VERIFIED |
| Prevent booking under wrong clinic? | UNKNOWN. Doctor-ID routing reduces obvious misrouting but does not prove server-side tenant authorization. | UNKNOWN |
| End-to-end process? | Only entry/redirect verified; downstream steps not observable. | PARTIALLY VERIFIED |

## 4. Appointment lifecycle (observable vs unknown)

| Lifecycle stage | Competitor (public evidence) | ClinicFlow (current repo) | Notes |
|---|---|---|---|
| Select clinic | Clinic website is clinic-specific; no clinic picker in observed flow | Public clinic directory + clinic booking page (`/book`, `/book/:clinicId`) | ClinicFlow is marketplace-style; competitor flow is clinic-site-first. |
| Select doctor | Likely after landing on doctor booking URL | Doctor selection in booking flow (SlotPicker/booking page) | Both support doctor selection conceptually. |
| Select service | UNKNOWN | Service/visit type fields exist in booking/API schemas (repo) | Not publicly evidenced for Docterz. |
| Check availability | UNKNOWN (not observed) | Availability API/UI exists (`/availability`, `/v2/public/clinics/{id}/availability`) | ClinicFlow has explicit availability endpoints. |
| Select slot | UNKNOWN | Slot picker UI exists |  |
| Enter patient info | UNKNOWN | Patient/booking form in public booking page |  |
| Validate booking | UNKNOWN | Server-side validation in API/services; idempotency service exists |  |
| Confirm appointment | UNKNOWN | Appointment creation endpoints; status model in backend |  |
| Notifications | WhatsApp/communication marketed | Notifications module exists (`notifications` router/service/model) | Delivery/security details unknown for competitor. |
| Clinic receives/manages | Reception app/queue marketed | Reception/queue/appointments pages exist |  |
| Status changes | UNKNOWN | Appointment status transitions in API/service |  |
| Payment | UNKNOWN | Billing module exists |  |
| Complete/cancel | UNKNOWN | Cancel/reschedule/status endpoints exist |  |

## 5. UX/flow observations

**VERIFIED positives:**
- Very low-friction CTA from clinic website to booking.
- Mobile-friendly clinic site with clear phone/WhatsApp/app options.
- Multi-channel access (web link, WhatsApp, branded app).

**UNKNOWN / risks:**
- No public evidence of slot-locking, double-booking prevention, idempotency, or conflict UX.
- No public evidence of branch selection behavior for a two-branch clinic.
- No public evidence of cancellation/reschedule self-service on the booking URL.

## 6. Evidence

- E1 Meenakshi home page: https://meenakshiclinic.com/Pages/index.html (2026-12-25)
- E2 Booking URL: https://web.docterz.in/#/doctors/5078806/book_online_appointment (2026-12-25)
- E3 Docterz landing: https://www.docterz.in/new-landing-page (2026-12-25)
- E4 Docterz app page: https://www.docterz.in/docterzapp (2026-12-25)
- E5 Browser probe: `tools.browser.tabs.open` to booking URL returned `ERR_ABORTED (-3)` (2026-12-25, local environment)

## 7. Bottom line

The competitor's **front-door workflow is commercially effective** (clinic site -> booking engine handoff). The **operationally critical booking mechanics** (availability correctness, isolation, idempotency, concurrency, status integrity) are not publicly verifiable and must be treated as UNKNOWN, not assumed strong.
