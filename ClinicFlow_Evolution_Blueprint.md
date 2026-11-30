# ClinicFlow Evolution Blueprint

## Current architecture, target architecture, implementation plan and future roadmap

**Purpose:** Technical-team implementation blueprint\
**Product direction:** One central multi-tenant ClinicFlow platform
powering independently branded clinic websites\
**Status:** Target architecture and phased plan; not authorization for
production changes\
**Date:** 18 November 2026

------------------------------------------------------------------------

# 1. Executive decision

ClinicFlow will evolve from its existing clinic-management and
appointment application into a **multi-tenant clinic operations platform
that powers independently branded clinic websites through secure APIs**.

The core principle is:

> **Clinic websites own the patient-facing experience. ClinicFlow owns
> the operational truth.**

Each clinic may have its own website, logo, colours, doctors, services,
booking page and appointment-tracking experience. ClinicFlow remains the
central backend and management system. It validates requests, resolves
the correct clinic, applies business rules, stores appointments and
payment records, and exposes data to authorized clinic staff.

This is an evolution of the existing application, not a greenfield
rewrite.

## Decisions

1.  Keep one authoritative appointment record in ClinicFlow.
2.  Do not create a separate appointment database for each standalone
    clinic website.
3.  Clinic websites call ClinicFlow APIs; they never connect directly to
    PostgreSQL.
4.  ClinicFlow resolves and validates tenant identity server-side.
5.  Clinic staff use ClinicFlow's management application.
6.  Patients should remain in the clinic's branded website experience
    for booking and tracking.
7.  Stabilize and secure current functionality before implementing
    future automation.
8.  Start with a modular monolith and well-defined APIs. Do not
    introduce microservices without a measurable reason.

## Not authorized by this document

This plan does not authorize a rewrite, production database changes,
destructive migrations, production RLS changes, commits, pushes,
deployments, DNS changes, paid services, or implementation of future
WhatsApp/SMS automation. Those require separate explicit approval.

------------------------------------------------------------------------

# 2. Product model and principles

  -----------------------------------------------------------------------
  Surface                 Users                   Responsibility
  ----------------------- ----------------------- -----------------------
  Clinic-owned website    Patients and visitors   Clinic information,
                                                  doctors, services,
                                                  booking and tracking

  ClinicFlow staff        Receptionists, doctors  Appointment operations,
  application             and authorized staff    schedules, queue,
                                                  payments and reports

  ClinicFlow platform     Platform owner / super  Platform-level clinic
  administration          admin                   and system
                                                  administration

  ClinicFlow backend APIs Approved clients        Tenant resolution,
                                                  business rules,
                                                  validation,
                                                  authorization and data
                                                  access

  ClinicFlow database     Backend only            Authoritative
                                                  tenant-scoped
                                                  operational records
  -----------------------------------------------------------------------

## Non-negotiable principles

-   One source of truth for appointments, payments and queue records.
-   No direct database access from public websites.
-   Browser-supplied clinic IDs, prices, doctor IDs and slot values are
    requests, not trusted facts.
-   Tenant isolation is enforced in backend and database layers.
-   Payment success is established by trusted backend/provider
    verification, not a browser message.
-   Appointment, payment, queue and consultation lifecycles remain
    distinct.
-   Appointment reference alone must not expose private patient
    information.
-   Idempotency and database constraints protect against
    duplicate/conflicting operations.
-   Sensitive actions are auditable.
-   Third-party notification failure must not undo a successfully
    committed appointment.
-   Production readiness requires evidence, not merely implemented
    screens or modules.

------------------------------------------------------------------------

# 3. Current system baseline

This section summarizes reported project history. It is not a fresh
source-code audit. The technical team must verify all items against the
current repositories, migrations, tests and runtime configuration.

## 3.1 Reported technology foundation

  -----------------------------------------------------------------------
  Area                    Reported current        Required verification
                          foundation              
  ----------------------- ----------------------- -----------------------
  Backend                 FastAPI                 Routers, dependencies,
                                                  middleware and services

  Frontend                React 18 + TypeScript   Routes, role-specific
                                                  UI and build
                                                  configuration

  Database                PostgreSQL              Schema, migration head,
                                                  roles and grants

  Local development       Docker Compose          Actual ports,
                                                  environment and DB
                                                  targets

  Authentication          Existing auth module    Token lifecycle,
                                                  sessions and
                                                  authorization

  Tenant security         Tenant-aware            Outstanding security
                          dependencies and        gates and independent
                          PostgreSQL RLS work     tests

  Modules                 Appointment, billing,   Completeness and actual
                          clinic, catalog, auth,  API contracts
                          queue, reports          

  Public booking          Public clinic APIs      Current routes,
                          reported                schemas, rate limits
                                                  and tests

  Standalone website      Separate Sunrise        Current integration and
                          repository              repository boundary
  -----------------------------------------------------------------------

## 3.2 Reported existing modules

-   Appointments
-   Billing
-   Clinic
-   Catalog
-   Authentication
-   Queue
-   Reports

The existence of a module does not prove its full workflow is
production-ready. The team must map source files, routes, schemas,
tables, permissions, tenant scope, automated tests, manual evidence and
defects.

## 3.3 Reported Sunrise integration

Previously reported public routes:

``` text
GET  /api/v1/public/clinics/{slug}
GET  /api/v1/public/clinics/{slug}/availability
POST /api/v1/public/clinics/{slug}/book
```

Reported tenant example: slug `sunrise`, name `Sunrise Family Clinic`,
public booking enabled.

The standalone website currently redirects to the ClinicFlow booking
route `/c/sunrise`. This is a useful integration stage, but it is not
yet the final independent clinic-branded booking frontend.

Reported local tests included successful booking visibility in the
correct staff dashboards, invalid slug/slot checks, cross-tenant doctor
rejection, selected tenant visibility checks, idempotency replay and
concurrent submission checks.

Reported outstanding or unverified issues included booking-specific rate
limiting, CAPTCHA/abuse protection, idempotency payload-tampering
behaviour, eight pytest setup errors due to unavailable disposable test
DB, suspended-tenant behaviour, production HTTPS, secure tracking and
complete payment verification. These must be rechecked; this document
does not claim they remain unchanged or have been fixed.

## 3.4 Reported security baseline

The latest Stage 4a report recorded Alembic head `d9c2e4b17f60`, twelve
`SECURITY DEFINER` functions owned by `clinicflow_definer`, twenty-six
tenant tables with RLS enabled and FORCE RLS disabled, restricted
definer-role configuration, PUBLIC EXECUTE revoked, and runtime
inability to `SET ROLE`. Reported tests included 32 Stage 4 function
tests, 9 HTTP tests, and 123 passed plus 1 xfailed in a combined run. G2
remained PARTIAL.

This is historical reported evidence. Reinspect the current database,
migrations, roles, grants, policies, function ownership, middleware
wiring and tests. Do not assume the state is unchanged.

------------------------------------------------------------------------

# 4. Current architecture and target architecture

## 4.1 Current conceptual architecture (reported direction)

``` mermaid
flowchart TB
    Patient[Patient / public visitor]
    Sunrise[Sunrise standalone website]
    Staff[ClinicFlow staff frontend]
    Admin[Platform administration]

    Patient --> Sunrise
    Sunrise -->|Current reported redirect / integration| Public[ClinicFlow public booking route]
    Staff --> API[FastAPI backend APIs]
    Admin --> API
    Public --> API

    API --> Auth[Authentication and authorization]
    API --> Tenant[Tenant-aware clinic context]
    API --> Modules[Existing application modules]

    Modules --> Appointments[Appointments]
    Modules --> Billing[Billing]
    Modules --> Clinic[Clinic and catalog]
    Modules --> Queue[Queue]
    Modules --> Reports[Reports]

    Modules --> DB[(PostgreSQL)]
    DB --> RLS[Row-level security controls]
```

This is a conceptual representation, not a verified deployment diagram.

## 4.2 Target architecture for the current evolution

``` mermaid
flowchart TB
    subgraph Entry["Patient and staff entry points"]
      Patient[Patients]
      SiteA[Clinic A branded website]
      SiteB[Clinic B branded website]
      Staff[ClinicFlow staff application]
      Owner[Platform administration]
    end

    Patient --> SiteA
    Patient --> SiteB

    subgraph Boundary["Secure API boundary"]
      HTTPS[HTTPS and domain routing]
      PublicAPI[Public clinic APIs]
      StaffAPI[Authenticated staff APIs]
    end

    SiteA --> HTTPS
    SiteB --> HTTPS
    Staff --> HTTPS
    Owner --> HTTPS
    HTTPS --> PublicAPI
    HTTPS --> StaffAPI

    subgraph Core["ClinicFlow modular core"]
      Tenant[Trusted tenant resolution]
      Identity[Identity, roles and permissions]
      Config[Clinic configuration and branding]
      Booking[Booking and availability]
      Tracking[Secure appointment tracking]
      Reception[Reception workflows]
      Doctor[Doctor workflows]
      Queue[Queue module]
      Billing[Billing and payment records]
      Reports[Reports]
      Audit[Audit and security events]
    end

    PublicAPI --> Tenant
    StaffAPI --> Identity
    Tenant --> Config
    Tenant --> Booking
    Tenant --> Tracking
    Identity --> Reception
    Identity --> Doctor
    Booking --> Queue
    Booking --> Billing
    Core --> DB[(PostgreSQL: authoritative records)]
    Core --> Storage[(Private file storage, where required)]
    Core --> Audit
```

### Expected behaviour

-   Clinic websites render clinic-specific branding and patient-facing
    pages.
-   ClinicFlow APIs supply safe public clinic details and real
    availability.
-   ClinicFlow validates and creates appointments.
-   One appointment record is stored in ClinicFlow.
-   Authorized staff see that appointment in the correct clinic
    dashboard.
-   Secure tracking returns only permitted details after verification.
-   The patient does not need to use a generic ClinicFlow-branded
    booking page.
-   WhatsApp, SMS and advanced automation are not required for this
    current evolution.

## 4.3 Future architecture

``` mermaid
flowchart TB
    subgraph Clients["Entry points"]
      Patients[Patients]
      Websites[Clinic websites]
      Staff[Staff applications]
      Platform[Platform owner console]
    end

    subgraph Edge["Edge and API boundary"]
      WAF[WAF / HTTPS / rate limits]
      Gateway[API routing and authentication]
      Resolver[Domain and tenant resolver]
    end

    subgraph Core["ClinicFlow core - modular monolith initially"]
      Identity[Identity and access]
      Tenancy[Tenancy and clinic provisioning]
      Booking[Booking engine]
      Queue[Queue and tokens]
      Billing[Patient billing and reconciliation]
      Rules[Business rules and events]
      Scheduler[Job scheduler]
      Workers[Background workers]
      Notify[Central notification controller]
      Reports[Reports and analytics]
      Plans[Subscriptions and entitlements]
      Audit[Audit and security records]
    end

    subgraph Data["Data layer"]
      PG[(PostgreSQL)]
      Redis[(Redis, when justified)]
      Files[(Private file storage)]
      Outbox[(Transactional outbox / durable job records)]
    end

    subgraph Providers["External providers"]
      WA[Official WhatsApp Business Platform]
      SMS[Compliant SMS provider]
      Email[Email provider]
      Pay[Payment / UPI gateway]
      Push[Web push / PWA provider]
    end

    Clients --> WAF --> Gateway --> Resolver --> Core
    Core --> PG
    Core --> Files
    Core --> Outbox
    Workers <--> Redis
    Workers --> Notify
    Notify --> WA
    Notify --> SMS
    Notify --> Email
    Notify --> Push
    Billing <--> Pay
    Core --> Audit
    Core --> Plans
```

This is a later target, not a list of current implementation
requirements.

------------------------------------------------------------------------

# 5. Current patient-facing architecture and workflows

## 5.1 Booking sequence

``` mermaid
sequenceDiagram
    actor Patient
    participant Site as Clinic website
    participant API as ClinicFlow public API
    participant DB as PostgreSQL
    participant Staff as ClinicFlow staff dashboard

    Patient->>Site: Open clinic website
    Patient->>Site: Choose Book Appointment
    Site->>API: Request public clinic configuration
    API->>DB: Resolve clinic and public data
    DB-->>API: Safe clinic configuration
    API-->>Site: Public details
    Site-->>Patient: Render clinic-branded booking

    Patient->>Site: Select doctor, service, date and slot
    Site->>API: Request availability
    API->>DB: Validate clinic and availability
    DB-->>API: Available slots
    API-->>Site: Availability result

    Patient->>Site: Submit booking details
    Site->>API: Booking request and idempotency key
    API->>API: Validate tenant, input, doctor, slot and rules
    API->>DB: Create appointment transactionally
    DB-->>API: Appointment reference
    API-->>Site: Confirmed booking result
    Site-->>Patient: Clinic-branded confirmation

    Staff->>API: Request authorized clinic appointments
    API->>DB: Tenant-scoped query
    DB-->>API: Authorized appointments
    API-->>Staff: Appointment appears in correct dashboard
```

## 5.2 Appointment tracking sequence

``` mermaid
sequenceDiagram
    actor Patient
    participant Site as Clinic website
    participant API as ClinicFlow tracking API
    participant Verify as Verification mechanism
    participant DB as PostgreSQL

    Patient->>Site: Choose Track Appointment
    Site-->>Patient: Ask for reference and verification details
    Patient->>Site: Submit details
    Site->>API: Start verification
    API->>Verify: Issue or validate challenge
    Verify-->>Patient: OTP or approved challenge
    Patient->>Site: Submit verification
    Site->>API: Verify challenge
    API->>DB: Fetch matching appointment after verification
    DB-->>API: Permitted appointment data
    API-->>Site: Minimal tracking response
    Site-->>Patient: Clinic-branded tracking details
```

The team must inspect whether a tracking endpoint already exists. If
not, design and review its contract before implementation. Appointment
reference alone must not expose patient information.

## 5.3 Payment flow

``` mermaid
flowchart TD
    Start[Patient chooses payment method]
    Choice{Payment method}
    Online[Online payment]
    Cash[Cash at clinic]
    Provider[Trusted payment provider]
    Verify[Backend verifies provider evidence]
    Staff[Authorized receptionist confirms cash]
    Paid[Payment marked paid]
    Pending[Payment remains pending / failed]
    Receipt[Receipt generated according to verified state]
    Audit[Audit financial action]

    Start --> Choice
    Choice --> Online
    Choice --> Cash
    Online --> Provider --> Verify
    Verify -->|Verified| Paid
    Verify -->|Pending / failed / invalid| Pending
    Cash --> Staff --> Paid
    Paid --> Receipt
    Paid --> Audit
    Pending --> Audit
```

Online payment success must be verified server-side. Cash is marked
received only after an authorized staff action. Appointment confirmation
and payment confirmation are separate states.

------------------------------------------------------------------------

# 6. Detailed implementation phases

## Phase 0 - Repository baseline and existing workflow stabilization

**Classification: Current work; immediate priority.**

### 0.1 Safe inspection

Inspect ClinicFlow and Sunrise repositories separately:

-   Record paths, branches and Git status.
-   Preserve all dirty/uncommitted work.
-   Inspect existing documentation, known defects and test reports.
-   Inspect routers, schemas, dependencies, middleware and services.
-   Inspect frontend routes and role-specific screens.
-   Inspect migrations and current migration head.
-   Identify local, test, staging and production DB targets without
    modifying them.
-   Confirm test commands use the intended disposable/test environment.
-   Verify API contracts rather than inventing new ones.

Deliverable: `CURRENT_IMPLEMENTATION_BASELINE.md`.

### 0.2 Existing appointment defects

Verify and resolve the previously reported issues if still present:

1.  Back navigation returns to the correct clinic website experience.
2.  Payment method is visible and represented correctly.
3.  Book Another Visit works.
4.  Mobile number validation is correct and user-friendly.
5.  Online payment is verified by the backend.
6.  Cash payment is confirmed by authorized staff.
7.  Receipt generation follows verified payment state.
8.  Patient-facing booking uses clinic branding.
9.  Secure Track Appointment journey is assessed and implemented only
    after API/security review.

### 0.3 State lifecycle review

Document actual transitions and permissions for appointment, payment,
queue and consultation states. Keep them separate. Do not infer one
state from another.

### 0.4 Manual end-to-end testing

Test patient booking, invalid input, invalid clinic/doctor/service/slot,
slot conflict, concurrent booking, duplicate submission, idempotency,
receptionist visibility, doctor visibility, reschedule/cancel where
supported, online payment success/failure/pending, invalid callbacks,
cash confirmation, receipt generation, mobile/desktop layouts and API
downtime.

### Phase 0 exit criteria

-   Critical/high defects resolved or formally documented for approval.
-   No duplicate/conflicting bookings in concurrency tests.
-   No payment success inferred from frontend-only state.
-   Cash receipt follows authorized confirmation.
-   Correct staff can see appointments.
-   Cross-tenant tests pass.
-   Disposable test DB and test setup are functional.
-   Manual evidence is recorded.

## Phase 1 - Security and tenant isolation completion

**Classification: Current work; mandatory gate.**

### 1.1 Tenant identity and authorization

-   Verify trusted tenant-context resolution.
-   Complete outstanding security gates, including the reported G2 gap.
-   Verify tenant scope on every sensitive API.
-   Prevent browser-supplied IDs, slugs or headers from overriding
    trusted context.
-   Verify user-to-clinic membership and role permissions.
-   Verify platform-owner permissions separately.
-   Verify public endpoints return only explicitly public data.
-   Verify clinic suspension and public booking disablement.
-   Verify staff APIs reject anonymous access.

### 1.2 PostgreSQL and RLS

-   Inspect current migrations, RLS policies, roles, grants and function
    ownership.
-   Verify runtime role permissions and inability to assume privileged
    roles.
-   Verify tenant context is set and cleared safely.
-   Test connection-pool reuse for tenant-context leakage.
-   Test missing, invalid and forged tenant context.
-   Do not change production RLS or database configuration without
    explicit authorization.

### 1.3 Public API abuse protection

-   Rate-limit profile, availability, booking and tracking endpoints.
-   Apply request-size limits and strict validation.
-   Use parameterized database access.
-   Configure appropriate CORS, browser security headers and CSRF
    protections where applicable.
-   Prevent appointment enumeration.
-   Avoid exposing internal exceptions.
-   Monitor repeated invalid requests.
-   CAPTCHA may be considered as an additional control, never as a
    substitute for authorization or rate limiting.

### 1.4 Idempotency and concurrency

-   Define key scope and expiry.
-   Bind the key to a canonical request payload or hash.
-   Return a clear mismatch error when the same key is reused with a
    different payload.
-   Ensure concurrent requests cannot create duplicate appointments.
-   Ensure retries do not duplicate payment or other side effects.
-   Test transaction rollback and recovery.

### 1.5 Privacy and audit

-   Minimize patient data collection.
-   Do not log OTPs, tokens, payment secrets or unnecessary patient
    data.
-   Audit sensitive staff and financial actions.
-   Restrict audit access.
-   Define retention and deletion requirements with appropriate review.
-   Keep tracking responses minimal.

### Phase 1 exit criteria

Independent tests demonstrate tenant isolation, authorization, RLS
controls, public API abuse protection, correct idempotency, privacy and
audit behaviour. Security sign-off is required before real patient
traffic.

## Phase 2 - Independent clinic-branded website platform

**Classification: Current strategic evolution.**

### 2.1 Reusable website frontend

Do not create separate booking code for every clinic. Build reusable
components and clinic-specific configuration for:

-   Clinic name, logo and colours.
-   Home and about content.
-   Doctors and specialties.
-   Services and consultation information.
-   Timings and contact details.
-   Booking page.
-   Appointment tracking page.
-   Responsive mobile layout.

Clinic content is configuration/data. Shared booking logic is reusable
code.

### 2.2 Domain and tenant resolution

Desired mapping:

``` text
sunriseclinic.example  -> configured Sunrise tenant
clinicb.example        -> configured Clinic B tenant
```

Requirements:

-   Verify domain ownership.
-   Prevent domain takeover or duplicate claims.
-   Maintain explicit domain-to-tenant mapping.
-   Handle domain changes and deactivation.
-   Enforce HTTPS.
-   Trust forwarded headers only from configured proxies.
-   Include tenant identity in cache keys for tenant-specific public
    content.
-   Never publicly cache patient-specific responses.
-   Use validated slug/subdomain routing as an interim option if custom
    domains are not ready.

### 2.3 Public clinic configuration

Inspect existing public API first. It should return only safe public
fields such as clinic display name, branding, contact details, public
address/hours, public services, public doctor profiles and
booking-enabled status.

Do not expose internal staff information, private credentials, internal
metadata or patient records.

### 2.4 Independent branded booking frontend

-   Render the clinic's own booking UI.
-   Fetch public clinic configuration from ClinicFlow.
-   Fetch real availability from ClinicFlow.
-   Submit booking requests to ClinicFlow.
-   Show confirmation only after backend success.
-   Display booking reference and Track Appointment entry point.
-   Handle unavailable slots, invalid input and API downtime clearly.
-   Keep the patient in the clinic-branded experience.

### 2.5 Secure tracking

-   Add Track Appointment as a distinct clinic website entry point.
-   Ask for booking reference and approved verification details.
-   Use registered-mobile OTP or another reviewed secure verification
    method.
-   Rate-limit verification and expire challenges.
-   Return only permitted appointment information.
-   Never expose another patient's identity, contact details, private
    notes or internal records.
-   Inspect existing tracking capability before designing a new
    endpoint.

### 2.6 Multi-clinic proof

Test at least two demo clinics with different branding and clinic
configuration. Verify domain/slug resolution, doctors, services,
availability, booking, correct staff visibility, cross-tenant denial and
secure tracking.

### Phase 2 exit criteria

-   Multiple demo clinic websites use the same reusable architecture.
-   Patient booking and tracking stay clinic-branded.
-   ClinicFlow remains the only appointment source of truth.
-   No separate clinic appointment database exists.
-   Tenant isolation and domain routing are tested.
-   Desktop/mobile and integration tests pass.

------------------------------------------------------------------------

# 7. Later phases - future plan, not current scope

## Phase 3 - Complete deeper clinic operations

Complete and verify existing modules rather than rewriting them.

  -----------------------------------------------------------------------
  Module                              Capabilities to verify/complete
  ----------------------------------- -----------------------------------
  Booking                             Reschedule, cancellation, slot
                                      holds, conflict protection, clinic
                                      holidays

  Reception                           Master calendar, search,
                                      reschedule/cancel, check-in, cash
                                      confirmation

  Doctor                              Schedule, appointment list,
                                      availability and authorized status
                                      actions

  Queue                               Token generation, check-in,
                                      ordering, status transitions and
                                      privacy

  Billing                             Online verification, cash,
                                      receipts, reconciliation and audit

  Reports                             Appointment, doctor, payment and
                                      operational reports

  Clinic settings                     Working hours, holidays, services,
                                      policies and branding
  -----------------------------------------------------------------------

Do not assume a nurse or other staff role exists. Verify the role model
before adding roles.

## Phase 4 - Background jobs and event processing

Potential components:

-   Background workers.
-   Durable job queue.
-   Scheduled job execution.
-   Transactional outbox or equivalent reliable event publication.
-   Retry with backoff.
-   Idempotent job handlers.
-   Dead-letter/failure handling.
-   Job monitoring.

``` mermaid
flowchart LR
    Transaction[Appointment transaction]
    DB[(PostgreSQL)]
    Outbox[Outbox event]
    Worker[Background worker]
    Handler[Event handler]
    Result[Action / delivery result]

    Transaction --> DB
    Transaction --> Outbox
    Outbox --> Worker --> Handler --> Result
```

A notification provider outage must not undo an already committed
appointment. Redis can be evaluated when required; it is not mandatory
merely because it appears in a diagram.

## Phase 5 - Central notification controller

All modules request notifications through one controller.

Potential channels:

-   Staff dashboard.
-   Email.
-   Web/PWA push.
-   Official WhatsApp Business Platform.
-   SMS provider.

The controller checks tenant, entitlement, clinic channel configuration,
patient consent/preferences, event, template/language, quota/cost,
provider result, retries and permitted fallback.

``` mermaid
flowchart TD
    Event[Appointment / operational event]
    Controller[Central notification controller]
    Plan[Check plan and entitlement]
    Consent[Check consent and preferences]
    Config[Check clinic channel configuration]
    Route[Select permitted channel]
    Send[Send via channel adapter]
    Log[Record result and usage]
    Retry[Retry or mark failure]

    Event --> Controller --> Plan --> Consent --> Config --> Route --> Send --> Log --> Retry
```

No silent paid fallback, consent bypass or cross-tenant
credential/template access. Third-party WhatsApp and SMS are not free
merely because the clinic owns its number. Provider fees and applicable
Indian messaging requirements must be reviewed.

## Phase 6 - Subscription and entitlement platform

Potential capabilities:

-   Plan catalogue and clinic assignment.
-   Trial, monthly and annual terms.
-   Upgrade/downgrade and renewal.
-   Grace period, expiry, suspension and reactivation.
-   Doctor, branch and message quotas.
-   Add-ons and usage tracking.
-   Subscription billing history.
-   Audited overrides.

Backend APIs must enforce entitlements; frontend button hiding is
insufficient. Downgrade must not silently delete clinic data. Previously
discussed plan prices are proposals, not approved commercial
commitments.

## Phase 7 - Advanced automation

Potential later capabilities:

-   WhatsApp booking assistant.
-   Appointment reminders.
-   Confirmation, rescheduling and cancellation workflows.
-   Waitlist and slot filling.
-   QR check-in.
-   Live queue updates.
-   Doctor delay alerts.
-   Verified payment links.
-   WhatsApp invoices/receipts.
-   Follow-up and feedback automation.
-   Scheduled reports and advanced analytics.

Each capability requires separate requirements, consent, security,
provider-cost and failure-handling review.

## Phase 8 - Production operations and scale

-   CDN/WAF and secure edge configuration.
-   Central logs, metrics, tracing and alerting.
-   Backup automation and restore drills.
-   Deployment automation and rollback.
-   Load and concurrency tests.
-   Capacity and cost monitoring.
-   Incident response.
-   Periodic security review and penetration testing.

Use a modular monolith initially. Consider microservices only when
actual scale, team ownership or operational requirements justify the
added complexity.

------------------------------------------------------------------------

# 8. Module boundaries

  -----------------------------------------------------------------------
  Module                  Owns                    Must not own
  ----------------------- ----------------------- -----------------------
  Clinic website          Presentation, patient   Appointment truth,
                          input and branding      payment verification or
                                                  authorization

  Public API              Public clinic data,     Unrestricted
                          availability and        patient/staff data
                          booking boundary        

  Identity/access         Authentication,         Clinic business records
                          sessions, roles and     
                          permissions             

  Tenancy                 Clinic resolution,      Frontend-only tenant
                          membership and tenant   selection
                          context                 

  Booking                 Appointment creation    Payment-provider truth
                          and lifecycle           

  Queue                   Token and queue         Appointment financial
                          lifecycle               state

  Billing                 Patient payment         ClinicFlow subscription
                          records, verification   entitlement unless
                          and receipts            explicitly separated

  Notifications (future)  Routing, consent and    Appointment source of
                          delivery tracking       truth

  Subscriptions (future)  ClinicFlow plans and    Patient appointment
                          entitlements            payments

  Audit                   Traceable               Unrestricted patient
                          security/business       data replication
                          actions                 

  Reports                 Authorized aggregation  Bypassing tenant
                          and exports             authorization
  -----------------------------------------------------------------------

------------------------------------------------------------------------

# 9. Security and data requirements

## Public website is an untrusted client

-   Treat all submitted fields as untrusted.
-   Never embed backend secrets.
-   Do not trust browser clinic IDs, doctor IDs, prices or availability.
-   Validate all input server-side.
-   Rate-limit and constrain request sizes.
-   Use HTTPS.
-   Do not rely on CORS as authorization.
-   Avoid exposing internal errors.
-   Prevent public caching of patient-specific responses.

## Tenant isolation

-   Resolve tenant from trusted server-side configuration.
-   Verify domain ownership.
-   Enforce tenant scope in service and database layers.
-   Test missing and forged tenant context.
-   Test cross-tenant reads, writes, updates, exports and tracking.
-   Verify connection-pool tenant-context cleanup.
-   Revalidate tenant context in background jobs.

## Payment security

-   Browser success is not payment proof.
-   Verify provider callbacks/webhooks server-side.
-   Validate amount, currency, order reference and payment status.
-   Make webhook processing idempotent.
-   Audit payment transitions.
-   Cash requires authorized staff confirmation.
-   Keep clinic patient payments separate from ClinicFlow subscription
    payments.

## Tracking and privacy

-   Appointment reference alone must not expose personal information.
-   Use approved verification.
-   Rate-limit attempts and expire challenges.
-   Avoid OTPs/tokens/patient details in URLs.
-   Return minimum necessary information.
-   Prevent appointment enumeration.
-   Do not expose internal notes or other patients' queue details.

## Secrets

-   Store secrets server-side.
-   Never commit secrets.
-   Rotate exposed credentials.
-   Restrict provider credentials.
-   Audit credential access.
-   Do not store card data unless explicitly designed and approved.

------------------------------------------------------------------------

# 10. Testing and release gates

  -----------------------------------------------------------------------
  Category                            Required examples
  ----------------------------------- -----------------------------------
  Functional                          Booking, availability, tracking,
                                      staff workflows

  Security                            Tenant isolation, authorization,
                                      injection, abuse

  Payment                             Success, failure, pending,
                                      duplicate webhook, invalid
                                      signature

  Concurrency                         Simultaneous booking and
                                      idempotency

  Privacy                             Tracking disclosure, data
                                      minimization and logging

  UI/UX                               Desktop, mobile, keyboard and error
                                      states

  Reliability                         API outage, retry and worker
                                      failure

  Performance                         Availability and booking under
                                      expected load

  Recovery                            Backup restoration

  Integration                         Website -\> API -\> database -\>
                                      correct staff dashboard
  -----------------------------------------------------------------------

### Release gates

**Gate A - Existing workflow stable:** critical defects closed, payment
states correct, manual patient/reception/doctor journeys pass.

**Gate B - Security approved:** tenant isolation, RLS, authorization and
public API abuse tests pass; unresolved critical/high risks are not
silently accepted.

**Gate C - Branded website model approved:** multiple demo clinics work,
branding and tenant resolution are correct, booking/tracking remain
clinic-branded and no cross-tenant leakage occurs.

**Gate D - Operational modules accepted:** queue, billing, reports and
reception workflows have test evidence.

**Gate E - Future automation approved:** job processing, notification,
consent, provider costs and failure handling are reviewed.

**Gate F - Production launch approved:** security, deployment,
monitoring, backup, recovery, performance and support are tested; owner
explicitly approves production changes.

------------------------------------------------------------------------

# 11. Technical-team execution protocol

Every task must follow this sequence:

1.  Read the relevant project documentation and this blueprint.
2.  Inspect repository status and preserve all existing changes.
3.  Inspect current code, APIs, migrations and tests.
4.  Produce a scoped implementation plan and list affected files.
5.  Identify security and tenant-isolation implications.
6.  Identify API/schema/database contract changes.
7.  Implement only the approved scope.
8.  Add/update automated tests.
9.  Run tests in the correct disposable/test environment.
10. Perform manual browser/API tests where required.
11. Record actual results, failures and evidence.
12. Update architecture and QA documentation.
13. Stop at approval gates for production, migrations, commits, pushes
    and deployment.

### Mandatory constraints

-   Do not reset, clean, overwrite or discard dirty Git state.
-   Keep ClinicFlow and Sunrise repositories separate.
-   Do not assume an API exists; inspect it.
-   Do not invent request/response contracts.
-   Do not modify schemas/migrations outside approved scope.
-   Do not run destructive database commands.
-   Do not test using production data.
-   Do not weaken RLS, authorization, validation or tests.
-   Do not skip failing tests without documented approval.
-   Do not fabricate evidence.
-   Do not commit, push, deploy or change DNS without explicit approval.
-   Do not add paid services without approval.
-   Preserve architecture unless a documented reason and approval
    justify a change.

------------------------------------------------------------------------

# 12. Recommended work-package sequence

  -----------------------------------------------------------------------------
                  Order Work package          Dependency       Outcome
  --------------------- --------------------- ---------------- ----------------
                      0 Current repository    None             Accurate
                        and implementation                     current-state
                        baseline                               map

                      1 Appointment/payment   Baseline         Reliable
                        stabilization                          existing
                                                               workflow

                      2 Tenant security       Baseline;        Approved
                        completion            investigation    security
                                              can run          foundation
                                              alongside defect 
                                              review           

                      3 Public API and        Baseline and     Verified API
                        tracking gap          security review  contracts and
                        assessment                             gaps

                      4 Reusable branded      Stable API and   Clinic-owned
                        booking frontend      security gate    patient
                                                               experience

                      5 Domain/tenant         Tenant model and Multiple clinic
                        configuration         clinic           websites
                                              configuration    

                      6 Secure appointment    Verification and Patient tracking
                        tracking              API review       

                      7 Multi-clinic          Work packages    Reusable model
                        end-to-end proof      4-6              validated

                      8 Core operational      Stable booking   Mature clinic
                        module completion     and security     operations

                      9 Background processing Stable event     Reliable async
                                              requirements     foundation

                     10 Notification          Workers, consent Unified
                        controller            and entitlement  communication
                                              design           

                     11 Subscription and      Commercial plan  SaaS control
                        entitlements          decisions        

                     12 Advanced automation   Notifications,   Premium
                                              queue, billing   capabilities
                                              and policy       

                     13 Production operations All release      Launch-ready
                        and scale             gates            operation
  -----------------------------------------------------------------------------

------------------------------------------------------------------------

# 13. Required technical documentation

Create or update these living documents. Do not duplicate an existing
maintained document; update and cross-reference it instead.

  --------------------------------------------------------------------------
  Document                               Purpose
  -------------------------------------- -----------------------------------
  `CURRENT_IMPLEMENTATION_BASELINE.md`   Verified current modules, APIs,
                                         schema and test state

  `CURRENT_ARCHITECTURE.md`              Architecture actually present in
                                         source/runtime

  `TARGET_ARCHITECTURE.md`               Approved target diagrams and
                                         boundaries

  `ARCHITECTURE_GAP_ANALYSIS.md`         Difference between current and
                                         target

  `API_CONTRACTS.md`                     Verified public, staff and platform
                                         contracts

  `TENANT_SECURITY_MATRIX.md`            Tenant and role access rules

  `APPOINTMENT_STATE_MODEL.md`           Appointment lifecycle

  `PAYMENT_STATE_MODEL.md`               Payment and receipt lifecycle

  `QUEUE_STATE_MODEL.md`                 Queue lifecycle

  `CLINIC_WEBSITE_INTEGRATION.md`        Branding, domains, booking and
                                         tracking

  `MANUAL_E2E_TEST_PLAN.md`              Manual test scenarios and evidence

  `AUTOMATED_TEST_MATRIX.md`             Test coverage and results

  `IMPLEMENTATION_ROADMAP.md`            Phases, dependencies, owners and
                                         acceptance

  `PRODUCTION_READINESS_REPORT.md`       Evidence-based release decision
  --------------------------------------------------------------------------

------------------------------------------------------------------------

# 14. Definition of completed current evolution

The current evolution is complete when:

1.  Existing appointment workflows are stable and tested.
2.  Security and tenant-isolation gates are approved.
3.  ClinicFlow is the single appointment source of truth.
4.  A clinic website renders its own branded booking experience.
5.  Multiple clinics use the same reusable frontend architecture.
6.  Each clinic resolves to the correct tenant through a trusted
    mechanism.
7.  Availability and booking are handled by ClinicFlow APIs.
8.  Patients do not need a generic ClinicFlow booking frontend.
9.  Appointment tracking is available through a secure clinic-branded
    journey.
10. Authorized staff see appointments in the correct ClinicFlow
    dashboard.
11. Appointment, payment, queue and consultation states remain separate.
12. Desktop, mobile, security, concurrency and integration tests pass
    with evidence.
13. Critical/high issues are not silently ignored.
14. Production readiness is not claimed without operational and security
    evidence.

------------------------------------------------------------------------

# 15. Final product direction

**ClinicFlow is a central multi-tenant clinic management platform that
powers each clinic's own digital patient experience.**

Each clinic receives its own branded website, booking and tracking
experience, staff workflows and clinic data. ClinicFlow supplies the
central secure backend, appointment and operational management, staff
interfaces and platform administration.

The differentiator is:

**Clinic-owned patient experience + centralized operational control +
secure multi-tenant architecture.**

Implementation strategy:

-   **Now:** stabilize, secure and evolve the existing appointment and
    website integration.
-   **Next:** prove reusable clinic-branded websites with multiple demo
    clinics.
-   **Later:** deepen operational modules and add background processing,
    notifications, subscriptions and automation.
-   **Finally:** complete production operations and scale based on
    measured needs.

**Do not rebuild ClinicFlow. Do not implement every future box
immediately. Evolve the existing system in controlled, evidence-backed
phases.**
