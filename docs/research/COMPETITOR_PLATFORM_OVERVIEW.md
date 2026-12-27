# Competitor Platform Overview — Meenakshi Clinic + Docterz

**Date:** 2026-12-25  
**Scope:** Public, read-only investigation only. No source code changes. No bookings, payments, or account actions performed.  
**Competitor URLs provided:**
- Clinic website: https://meenakshiclinic.com/Pages/index.html
- Booking URL: https://web.docterz.in/#/doctors/5078806/book_online_appointment

## 1. Executive summary

The supplied "competitor" is two linked products, not one:

1. **Meenakshi Clinic website** (`meenakshiclinic.com`) — a clinic-specific marketing website for Dr. Manoj J. Mahajan's Meenakshi Clinic (Ambernath, Maharashtra). It presents clinic information, branches, services, doctor profile, and contact details.
2. **Docterz** (`docterz.in` / `web.docterz.in`) — a separate commercial clinic-management / patient-engagement SaaS platform used by the clinic for online appointment booking (and, per Docterz marketing, also for clinic operations, prescriptions, billing, queue, patient app, WhatsApp assistant, etc.).

**Verified observation:** Clicking "Book Appointment" on the Meenakshi Clinic site redirects users to `https://web.docterz.in/#/doctors/5078806/book_online_appointment` (external domain, different company/product). The doctor/clinic context is carried in the URL path as a numeric doctor identifier (`5078806`).

**What this means for ClinicFlow:** The real comparable product is **Docterz as a multi-clinic SaaS platform**, not the Meenakshi clinic website itself. The Meenakshi site is an example of a clinic-owned front-end that delegates booking to a third-party SaaS booking engine — a model similar to ClinicFlow's intended "clinic website + central backend/API" direction.

## 2. What the company has built (verified / partially verified)

### 2.1 Meenakshi Clinic website (clinic-side front end)

**VERIFIED (public page observation, 2026-12-25):**
- Static/content website with pages: Home (`index.html`), About (`about.html`), Contact (`contact.html`).
- Two physical branches listed: Shivdham Branch and Mohan Greens Branch (Ambernath East).
- Doctor profile: Dr. Manoj J. Mahajan (MBBS, DCH, MD Pediatrics), 30+ years experience.
- Services listed: newborn/infant care, developmental/neuro-pediatrics, consultations/preventive care, medical conditions management, diagnostics/procedures.
- CTAs: "Book An Appointment" links to Docterz booking URL; WhatsApp chatbot number (+91 91560 92797); Google Play app link (`com.docterz.connect.meenakshiclinic`).
- Contact channels: phone, email, Google Maps links, Facebook/Instagram.
- Footer credits indicate third-party website development ("Developed by Mpower").

**INFERRED:** The clinic website is custom/static and maintained separately from Docterz; booking is outsourced via link-out integration (not embedded widget observed on home page).

### 2.2 Docterz platform (SaaS side)

**VERIFIED (Docterz website/public pages, 2026-12-25):**
- Product positioning: "clinic management software" / "digital ecosystem" for doctors/clinics in India.
- Public entry points: `https://www.docterz.in` (marketing, Wix-hosted), `https://web.docterz.in/#/signin`, `#/signup`, doctor booking routes under `web.docterz.in/#/...`.
- Core marketed capabilities: appointment management, queue management, digital prescriptions, billing/Hisaab, patient records, multi-clinic management, analytics, patient communication, vaccine management, reception app, branded patient app (Android/iOS), WhatsApp healthcare assistant, website creation service.
- Branded patient app evidence: Meenakshi has a clinic-specific Android app package (`com.docterz.connect.meenakshiclinic`) linked from clinic site; Docterz marketing offers "Branded Patient App on Android/iOS".
- Support/onboarding model: demo-led sales ("For live demo call +91 72086 16783"), WhatsApp support messaging.

**PARTIALLY VERIFIED (third-party listings, not official pricing page):**
- TechnologyCounter lists plans: Standard ₹11,800/year; Branded Patient App on Android ₹21,240/year; Branded Patient App on Android+iOS ₹29,500/year. Source: https://technologycounter.com/products/docterz (accessed 2026-12-25). Pricing not found on an official Docterz pricing page during this pass.

## 3. Business/operating model (observed)

| Aspect | Evidence | Confidence |
|---|---|---|
| Target customer | Individual doctors/clinics (pediatrics emphasis visible), India | VERIFIED |
| Multi-clinic support | "Manage multiple clinics..." and "Multi Clinic Management" marketed | VERIFIED (marketing claim) |
| Clinic-specific branding | Branded patient app per clinic; clinic website integration | VERIFIED |
| Booking distribution | Direct booking URL (`web.docterz.in/#/doctors/{id}/book_online_appointment`) usable from clinic website | VERIFIED |
| Website service | Docterz offers website creation integrated with appointment management | VERIFIED |
| WhatsApp workflow | WhatsApp chatbot/assistant promoted by clinic and Docterz | VERIFIED |
| Revenue signals | Demo-led sales; yearly plans listed by third party; branded-app upsell | PARTIALLY VERIFIED |

## 4. Public footprint / entities

- Marketing site: `www.docterz.in` (Wix). 
- Web app: `web.docterz.in` (SPA, hash routing).
- Privacy policy names "Docterz Health-Tech Labs Pvt Ltd" (effective 2022-09-01). Terms also name "Docterz Health-Tech Labs Private Limited" and state "Docterz is operated by Indian Pediatric Network Pvt. Ltd" / copyright "2014 – 2020". 
- **UNKNOWN / NEEDS CLARIFICATION:** Current legal entity structure and which entity is the contracting controller/processor for a given clinic deployment.

## 5. What was not observable

- Internal admin dashboards, receptionist workflows, doctor console, platform-admin console (authentication required).
- Actual API contracts, DB schema, tenant model, RLS/authorization internals.
- Real booking submission, slot locking, payment flow, notification delivery.
- Production security controls beyond public policy statements.

## 6. Evidence log

| # | Source | What it supports | Date accessed |
|---|---|---|---|
| E1 | https://meenakshiclinic.com/Pages/index.html | Clinic identity, branches, services, Docterz booking link, WhatsApp/app links | 2026-12-25 |
| E2 | https://web.docterz.in/#/doctors/5078806/book_online_appointment | Booking endpoint exists; SPA hash route; doctor-id-in-URL pattern (navigation attempt via browser tool failed with ERR_ABORTED; URL itself observed from clinic link) | 2026-12-25 |
| E3 | https://www.docterz.in/new-landing-page | Product positioning, multi-clinic/branding claims, demo CTA | 2026-12-25 |
| E4 | https://www.docterz.in/docterzapp | Feature claims (queue, prescriptions, billing, multi-clinic, WhatsApp assistant) | 2026-12-25 |
| E5 | https://www.docterz.in/createwebsite | Website creation offering | 2026-12-25 |
| E6 | https://www.docterz.in/privacy | Privacy policy, data categories, third-party services, deletion process | 2026-12-25 |
| E7 | https://www.docterz.in/copy-of-privacy | Terms, liability, jurisdiction, third-party services | 2026-12-25 |
| E8 | https://technologycounter.com/products/docterz | Third-party pricing/features listing | 2026-12-25 |
| E9 | https://web.docterz.in/#/signin and #/signup | Public auth entry points exist (URLs observed from Docterz pages) | 2026-12-25 |

## 7. Confidence

- **High:** Meenakshi uses Docterz for booking; Docterz is a separate SaaS product; booking URL carries doctor ID.
- **Medium:** Docterz is multi-tenant and used by multiple clinics (strongly supported by product design/marketing, but no tenant list inspected).
- **Low/Unknown:** Internal architecture, security enforcement, data isolation implementation, compliance posture.
