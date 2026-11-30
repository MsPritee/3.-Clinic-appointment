# ClinicFlow --- Product Vision, Pricing & Future Upgrade Roadmap

**Document type:** Product direction and future-planning reference\
**Status:** Planning baseline --- not an implementation instruction\
**Last updated:** 18 November 2026

------------------------------------------------------------------------

## 1. Purpose of this document

This document records the agreed direction for ClinicFlow's future
development, subscription plans, standalone clinic website offering, and
patient communication strategy.

It is a reference for future planning and AI coding agents. It does
**not** authorize implementation of future features immediately.

The current priority is to complete, test, fix, and stabilize the
existing web-based appointment workflow between ClinicFlow and the
Sunrise standalone clinic website. Future automation should be
considered only after the current system is verified and accepted.

## 2. Current development priority --- do this first

### Current scope

Focus only on the existing web application experience:

-   Patient books an appointment through the standalone clinic website.
-   The booking is processed by the existing ClinicFlow integration.
-   Patient can receive and use an appointment reference to track the
    booking through the web application.
-   Patient can view the permitted appointment details and current
    appointment progress.
-   Doctor and reception staff use the web application to view and
    manage their permitted appointments and workflow.
-   Appointment, queue (where currently implemented), and payment
    information must be represented accurately and separately.
-   The standalone clinic's appointment journey should retain that
    clinic's branding and return navigation.
-   Fix and manually test the issues already discovered in the Sunrise
    booking journey.

### Current scope boundaries

Until the current system is stable and explicitly approved for the next
phase:

-   Do not start WhatsApp automation or a WhatsApp booking bot.
-   Do not start SMS automation.
-   Do not build a new patient mobile application or PWA notification
    product.
-   Do not implement the future central notification/message-routing
    engine.
-   Do not implement predictive no-show features, waitlist automation,
    or advanced automated follow-ups.
-   Do not assume a future feature is already implemented.
-   Do not onboard real clinics/patients on the basis of unverified
    functionality.

**Current direction: web application first.** Patient tracking and
doctor/reception workflow tracking should initially happen through the
existing web applications.

## 3. Product vision

ClinicFlow is intended to become an affordable, multi-clinic management
platform that helps clinics manage appointments, reception, doctor
schedules, patient flow, queue/token operations, billing, payments,
reports, and patient communication.

The long-term product principle is:

> Push the right information to the right person through the channel
> configured by the clinic, while keeping clinic staff in control of
> important operational and financial decisions.

The system should reduce repeated manual coordination. Staff should be
able to focus on exceptions and decisions rather than constantly
checking multiple screens. Automation must remain reliable, auditable,
tenant-isolated, and safe.

## 4. Planned ClinicFlow subscription plans

The following are the proposed prices and feature boundaries discussed
so far. Treat them as a **commercial planning proposal**, not final
published pricing. Recheck hosting, support, payment-provider,
messaging-provider, taxes, and operational costs before selling.

### 4.1 ClinicFlow software plans

  ---------------------------------------------------------------------------
  Feature                       Starter             Growth Premium Automation
  ------------------ ------------------ ------------------ ------------------
  Monthly price                    ₹999             ₹2,499             ₹5,999

  One-time setup fee             ₹2,999             ₹4,999             ₹9,999

  Annual price                   ₹9,990            ₹24,990            ₹59,990
  (equivalent to 2                                         
  months free)                                             

  Doctors included                    1            Up to 5           Up to 10

  Online booking               Included           Included           Included
  page                                                     

  Availability and             Included           Included           Included
  slot management                                          

  Reception                       Basic               Full               Full
  dashboard                                                

  Queue and token          Not included           Included           Included
  system                                                   

  Billing, invoices        Not included           Included           Included
  and payment                                              
  tracking                                                 

  Reports                  Not included           Standard       Advanced and
                                                                    scheduled

  Email confirmation           Included           Included           Included

  WhatsApp booking         Not included       Not included            Planned
  bot                                                      

  Confirm /                Not included       Not included            Planned
  Reschedule /                                             
  Cancel reminders                                         

  Automated                Not included       Not included            Planned
  unconfirmed-slot                                         
  release and                                              
  waitlist                                                 

  QR self check-in         Not included       Not included            Planned
  and live queue                                           
  updates                                                  

  Doctor delay             Not included       Not included            Planned
  alerts                                                   

  UPI payment links        Not included       Not included            Planned
  and verified                                             
  reconciliation                                           

  Invoice/receipt          Not included       Not included            Planned
  delivery through                                         
  WhatsApp                                                 

  Follow-up and            Not included       Not included            Planned
  feedback                                                 
  automation                                               

  Included WhatsApp                None               None        1,000/month
  messages                                                         (proposed)

  Support                         Email    Email and phone  Priority WhatsApp
  ---------------------------------------------------------------------------

**Plan positioning**

-   **Starter --- Online appointments:** for a solo doctor or small
    clinic that mainly needs a clinic booking page and basic appointment
    handling.
-   **Growth --- Clinic operations:** for clinics that need reception,
    multiple doctors, queue/token handling, billing, payment tracking,
    and reports.
-   **Premium Automation --- Less manual coordination:** for clinics
    that want patient communication and operational automation through
    configurable channels, initially including WhatsApp.

Premium is intended to include the Growth and Starter capabilities,
subject to the final entitlement matrix.

### 4.2 Additional branch pricing

  Plan                   Proposed charge per extra branch
  -------------------- ----------------------------------
  Growth                                     ₹1,499/month
  Premium Automation                         ₹2,999/month
  5 or more branches                       Custom pricing

Clarify whether branch limits, doctor limits, message quotas, and
reports apply per clinic, per branch, or across the entire tenant before
implementation and sale.

## 5. Separate standalone clinic website product

The standalone clinic website is a separate product from the ClinicFlow
software subscription. A clinic may purchase a website independently and
optionally connect its Book Appointment journey to ClinicFlow.

  Website package     One-time development price Scope
  ----------------- ---------------------------- --------------------------------------------------
  Basic                                   ₹7,999 5 pages: Home, About, Services, Doctors, Contact
  Standard                               ₹14,999 8--10 pages
  Pro                                    ₹24,999 Up to 15 pages

### Website features discussed

  --------------------------------------------------------------------------
  Feature                        Basic           Standard                Pro
  ----------------- ------------------ ------------------ ------------------
  Mobile-friendly             Included           Included           Included
  design                                                  

  Click-to-call and           Included           Included           Included
  WhatsApp button                                         

  Google Maps and             Included           Included           Included
  clinic timings                                          

  Book Appointment                  No           Included           Included
  button linked to                                        
  ClinicFlow                                              

  Basic SEO                   Included           Included           Included

  Google Business                   No           Included           Included
  Profile setup                                           

  Blog/health tips                  No                 No           Included

  Patient reviews                   No           Included           Included
  section                                                 

  Advanced local                    No                 No           Included
  SEO                                                     
  --------------------------------------------------------------------------

### Hosting, domain, and bundles

-   Proposed hosting and maintenance: ₹500/month or ₹5,000/year.
-   This should clearly define the included hosting, SSL, backups, and
    limited small content edits.
-   Domain registration/renewal is charged at actual cost and passed
    through to the clinic; an indicative estimate discussed was
    ₹800--₹1,500/year. Actual price depends on domain and registrar.
-   Proposed bundle: waive website maintenance and give 20% off the
    website development price when the clinic purchases a Growth or
    Premium ClinicFlow plan.
-   Confirm the commercial terms and cost viability before publishing.

## 6. Proposed add-ons

  -----------------------------------------------------------------------
  Add-on                                                   Proposed price
  ------------------------------ ----------------------------------------
  Extra doctor beyond plan limit                               ₹299/month

  Extra WhatsApp messages         ₹0.40/message or ₹399 per 1,000-message
                                                                     pack

  Custom clinic branding in                               ₹1,999 one-time
  patient messages               

  Data migration from                                     ₹2,999 one-time
  Excel/paper records            

  On-site staff training                                   ₹1,999/session

  Hindi and Marathi templates              Included in Premium (proposed)

  Google review request                                        ₹499/month
  automation                     

  Custom report or feature work                         ₹800--₹1,000/hour
  -----------------------------------------------------------------------

These are initial estimates. WhatsApp, SMS, email, payment gateway,
hosting, taxes, and third-party provider charges must be calculated
separately. Do not promise a fixed message cost or unlimited messaging
without verifying the provider's current rate card and the actual
message category.

## 7. Future communication and notification architecture

### 7.1 One central controller, multiple independent channels

The agreed future direction is to build **one central ClinicFlow
notification and message-routing controller**. Individual delivery
channels should be separate adapters connected to this controller.

The clinic (the customer purchasing ClinicFlow) configures which
channels it has purchased, enabled, and wants to use. The controller
selects the permitted channel for each notification based on:

-   The clinic's subscription entitlements and purchased add-ons.
-   The clinic's channel configuration.
-   The patient's available contact details and communication
    preferences.
-   Patient consent and applicable messaging rules.
-   The type and importance of the event.
-   Channel availability, delivery result, and fallback policy.

The controller should route the message to the correct clinic's enabled
channel. It must not send through a channel that the clinic has not
purchased/enabled or that the patient has not consented to use where
consent is required.

### 7.2 Planned channels

  -----------------------------------------------------------------------
  Channel                 Purpose                 Commercial/technical
                                                  direction
  ----------------------- ----------------------- -----------------------
  ClinicFlow web          Notifications for       Core application
  dashboard               reception, doctors, and capability; role-based
                          clinic admins           

  Patient web experience  Appointment tracking    Current web-first
                          and status updates      priority
                          while the patient uses  
                          the website             

  ClinicFlow PWA/app push Patient device          Future optional
                          notifications without   channel; requires
                          WhatsApp                installation/browser
                                                  permission and
                                                  supported
                                                  device/browser

  Email                   Booking confirmations,  Existing email
                          receipts, reports, and  capability must be
                          other suitable notices  verified; provider and
                                                  delivery costs may
                                                  apply

  SMS                     Important updates and   Paid provider channel;
                          fallback for patients   applicable Indian
                          without app/WhatsApp    messaging regulations
                                                  and registration
                                                  requirements must be
                                                  followed

  WhatsApp Business       Booking bot, reminders, Premium or paid add-on;
  Platform                queue/delay updates,    Meta/provider charges
                          and patient replies     apply

  Other channels          Possible future         Add only after product
                          integrations            and cost review
  -----------------------------------------------------------------------

**Important distinction:** The central controller is our own ClinicFlow
software. It does not make third-party delivery free. WhatsApp and SMS
provider charges still apply even when a clinic uses its own registered
business number. A clinic-owned WhatsApp number provides its own
business identity, but official API messaging remains subject to Meta's
rules and pricing. Using a normal WhatsApp Business mobile app alone
does not provide the same server-side automation/webhook capability as
the official platform API.

### 7.3 Example routing behaviour

1.  A patient books an appointment on a clinic website.
2.  ClinicFlow records the booking event.
3.  The central controller checks the clinic's plan, enabled channels,
    patient preference/consent, and event rules.
4.  It sends the confirmation through the eligible configured
    channel(s), such as email, patient web notification, push, SMS, or
    WhatsApp.
5.  Delivery status, failures, retries, and provider references are
    recorded.
6.  If a configured channel fails, the controller may use an approved
    fallback channel. It must not silently incur paid charges or bypass
    consent/settings.
7.  The patient can use the clinic website to track the appointment
    regardless of whether optional messaging channels are enabled.

The controller should support per-clinic templates, language preferences
(English, Hindi, Marathi where configured), message quotas, usage
reporting, delivery logs, retry policies, and cost tracking.

### 7.4 Events that may trigger future messages

-   Appointment created, confirmed, rescheduled, or cancelled.
-   Reminder due.
-   Patient check-in recorded.
-   Queue position or turn changed.
-   Doctor delay or unavailability recorded.
-   Consultation marked complete by an authorized user.
-   Payment successfully verified or cash receipt confirmed by staff.
-   Receipt generated.
-   Follow-up date reached.
-   Feedback request due.
-   Message delivery failed or requires staff attention.

Do not automatically infer that a consultation is complete or cash has
been received. Do not mark an online payment as paid based only on a
browser/frontend success screen; verify it through the payment
provider's trusted server-side confirmation.

## 8. Future automation roadmap

These are future ideas, not current implementation commitments.

### Phase A --- Stabilize the current web-based system (current priority)

-   Complete existing standalone website ↔ ClinicFlow appointment
    integration fixes.
-   Ensure clinic-specific branding and correct back navigation.
-   Correct payment-method display and existing payment workflows.
-   Fix mobile-number validation and duplicate submission handling.
-   Fix the Book Another Visit journey.
-   Ensure cash receipt generation follows receptionist confirmation.
-   Verify online payment status using trusted provider confirmation
    where online payment is supported.
-   Add secure patient appointment tracking through the web application.
-   Ensure doctors and reception staff can track and update their
    permitted workflows through the web application.
-   Test tenant isolation, authorization, audit trails, and end-to-end
    journeys.
-   Resolve and retest known security/integration blockers before any
    real patient-facing launch.

### Phase B --- Central notification foundation

-   Define event names and event payload contracts.
-   Create the central notification/message-routing controller.
-   Create a channel adapter interface for dashboard, web, email, push,
    SMS, and WhatsApp.
-   Implement durable job scheduling, retries, idempotency, delivery
    records, and failure handling.
-   Add clinic-level channel settings, patient preferences/consent,
    quotas, and usage logs.
-   Enforce plan entitlements on the backend.

### Phase C --- Patient communication channels

-   Improve email notifications.
-   Add optional patient PWA/browser push notifications.
-   Add SMS provider integration as a paid channel/fallback.
-   Add official WhatsApp Business Platform integration, including
    per-clinic business number onboarding and webhook handling.
-   Add multilingual templates and patient reply handling.

### Phase D --- Premium operational automation

-   WhatsApp booking bot.
-   Confirm/reschedule/cancel reminders.
-   Clinic-configurable unconfirmed appointment handling.
-   Waitlist offers and controlled slot filling.
-   QR and message-based patient arrival/check-in.
-   Live queue updates and estimated waiting time.
-   Doctor delay and unavailability alerts.
-   One-tap doctor workflow actions with safe staff oversight.
-   Payment links, verified reconciliation, and automatic receipt
    delivery.
-   Follow-up and feedback reminders.
-   Scheduled clinic summaries and reports.

### Phase E --- Advanced capabilities

-   No-show trend analysis and, only when sufficient reliable data
    exists, carefully evaluated prediction.
-   Advanced waiting-time and clinic workload analytics.
-   More sophisticated branch-level reporting and automation.
-   Additional integrations after cost, privacy, and reliability review.

## 9. Subscription and feature entitlement management

ClinicFlow will eventually need a central subscription and
feature-entitlement module controlled by the platform administrator.

It should support:

-   Plan catalogue: Starter, Growth, Premium Automation.
-   Assigning a plan to each clinic/tenant.
-   Feature entitlements independent of hardcoded plan-name checks.
-   Doctor, branch, and message quotas.
-   Paid add-ons and usage-based charges.
-   Subscription start/end dates, trials, renewals, upgrades, and
    downgrades.
-   Payment and subscription history.
-   Grace periods, expiry, suspension, and reactivation.
-   Clinic-specific channel configuration.
-   Audited manual entitlement overrides.

**Enforcement requirements**

-   Enforce feature access on the backend APIs, not only by hiding
    frontend controls.
-   Preserve clinic data if a subscription is downgraded or expires.
-   Do not delete existing doctors/branches when a limit is exceeded;
    prevent additional additions and notify authorized clinic admins.
-   Make upgrades/downgrades follow explicit billing-cycle rules.
-   Record who changed a plan or entitlement and when.
-   Keep every clinic's subscription, message credentials, usage,
    templates, and delivery records tenant-isolated.

## 10. Product and safety principles

1.  **Web-first now:** the current appointment and tracking workflow
    must work reliably through the web application before optional
    automation is introduced.
2.  **One controller, independent channels:** notification rules should
    not be duplicated separately in every channel integration.
3.  **Plan-aware routing:** only use channels the clinic has purchased
    and enabled.
4.  **Patient choice and consent:** respect patient communication
    preferences and applicable laws/provider policies.
5.  **Tenant isolation:** no clinic can access another clinic's
    patients, appointments, messages, credentials, or usage.
6.  **Auditable automation:** every automated action should have a
    traceable system actor, event, outcome, and relevant clinic context.
7.  **Idempotent processing:** retries must not create duplicate
    bookings, payments, receipts, or unintended duplicate actions.
8.  **Financial accuracy:** cash is recorded only after authorized staff
    confirms receipt; online payments require trusted provider
    verification.
9.  **Human control:** staff can correct operational mistakes through
    authorized, audited actions. Automation must not make clinical
    decisions.
10. **No unsupported claims:** distinguish implemented, tested, planned,
    simulated, and unavailable features in all documentation and sales
    material.

## 11. Instructions for future AI coding agents

This document describes the product direction. It is **not permission to
implement every item**.

Before any future code change:

-   Inspect the relevant repository, current Git status, architecture,
    migrations, API contracts, and tests.
-   Confirm whether the requested feature already exists and identify
    its actual implementation status.
-   Preserve all uncommitted work and unrelated changes.
-   Keep ClinicFlow and each standalone clinic website in their separate
    repositories/directories.
-   Do not invent APIs, roles, payment-provider behaviour, or workflow
    states.
-   Do not weaken security checks, tenant isolation, RLS, validation, or
    tests to make a feature pass.
-   Do not modify production data, run destructive migrations, deploy,
    commit, or push without explicit approval.
-   Propose a narrow implementation plan and identify risks before
    making changes.
-   Provide test evidence and clearly report anything blocked or
    unverified.

## 12. Decision summary

  -----------------------------------------------------------------------
  Area                                Agreed direction
  ----------------------------------- -----------------------------------
  Immediate priority                  Complete and test the existing
                                      web-based appointment system and
                                      tracking

  Patient tracking now                Through the clinic website/web
                                      application

  Doctor/reception workflow now       Through the ClinicFlow web
                                      application

  Future software plans               Starter ₹999, Growth ₹2,499,
                                      Premium Automation ₹5,999 per month
                                      (proposed)

  Separate website product            Basic ₹7,999, Standard ₹14,999, Pro
                                      ₹24,999 one-time (proposed)

  Future messaging architecture       One central controller routing
                                      through separately managed channel
                                      adapters

  Future channels                     Dashboard, web, email, PWA/app
                                      push, SMS, WhatsApp, and possible
                                      later channels

  WhatsApp                            Optional paid Premium/add-on
                                      channel; clinic can connect its own
                                      business number, but API charges
                                      still apply

  Current implementation boundary     Do not begin future
                                      messaging/automation work until the
                                      current web workflow is stabilized
                                      and the next phase is explicitly
                                      approved
  -----------------------------------------------------------------------

------------------------------------------------------------------------

**Guiding statement:** First make ClinicFlow's existing web-based
appointment journey dependable for patients, doctors, and receptionists.
Then expand it into a plan-aware, multi-channel clinic communication and
automation platform without compromising security, privacy, reliability,
or affordability.
