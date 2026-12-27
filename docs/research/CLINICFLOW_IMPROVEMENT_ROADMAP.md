# ClinicFlow Improvement Roadmap (Evidence-Backed)

**Date:** 2026-12-25  
**Inputs:** Competitor research (Meenakshi/Docterz), ClinicFlow repo baseline, security docs (`CF_SEC_1_C_G2_EVIDENCE_REPORT.md`, `CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md`, `CLINICFLOW_OVERALL_PROJECT_STATUS_AND_READINESS_AUDIT.md`).  
**Rule:** No implementation performed. Recommendations require owner approval and evidence.

## Priority definitions

- **P0 Critical:** security/isolation/transaction correctness; blocks safe production.
- **P1 High:** appointment correctness, reliability, abuse resistance.
- **P2 Product:** UX, onboarding, workflows, reporting.
- **P3 Commercial:** growth/automation/packaging.

## P0 — Critical

### P0-1 Fix tenant-context trust boundary (O12/legacy GUC)
- **Problem:** Legacy caller-controlled GUC context can undermine tenant isolation; 27 policies depend on legacy getters (O12 Stage-0 evidence). G2 not closed.
- **Evidence:** `CF_O12_STAGE0_EVIDENCE.md` findings; `CF_SEC_1_C_G2_EVIDENCE_REPORT.md` (0 PASS / 3 FAIL / 3 PARTIAL / 1 BLOCKED / 13 NOT RUN).
- **Competitor approach:** UNKNOWN.
- **ClinicFlow current:** RLS/context plumbing exists; trusted cutover incomplete.
- **Proposed solution:** Execute approved O12 cutover sequence: trusted context setters/getters only, rewrite dependent policies/functions, explicit grants, revoke unsafe PUBLIC EXECUTE paths, add forged-context negative tests.
- **Files/modules:** security migrations (new, future), `backend/app/db/session.py`, `backend/app/api/deps.py`, RLS policies/functions, `docs/security/*`.
- **Dependencies:** Owner decisions (O12/D3), disposable DB test env, G2 criteria reconciliation.
- **Risks:** Breaking legitimate access; migration sequencing errors.
- **Testing:** G2-05..20, forged GUC tests, cross-tenant CRUD matrix, auth/session regression.
- **Acceptance criteria:** No caller-settable context can access tenant data; all tenant policies use trusted context; evidence archived.
- **New architecture decision?** Yes (O12 cutover decision/execution approval).

### P0-2 Close G2 with real evidence
- **Problem:** Tenant isolation not independently proven.
- **Evidence:** G2 report shows NOT CLOSED; migration head/count mismatches and NOT RUN suites.
- **Competitor approach:** UNKNOWN.
- **ClinicFlow current:** Partial evidence only.
- **Proposed solution:** Reconcile expected policy/head counts (owner-accepted), run full G2 matrix on disposable env, capture artifacts.
- **Files/modules:** tests under `backend/tests/security/*`, evidence runbooks/reports.
- **Dependencies:** P0-1, environment/credentials owner-approved.
- **Risks:** False confidence if criteria ambiguous.
- **Testing:** Full G2-01..20 as applicable.
- **Acceptance criteria:** Each G2 criterion PASS/PARTIAL/BLOCKED with evidence; no silent skips.
- **New architecture decision?** Possibly (criteria acceptance).

### P0-3 Define authoritative write path + DB invariants for protected writes
- **Problem:** WP1 D2-D4/I1 not proven; direct table privileges and missing binding enforcement create bypass risk.
- **Evidence:** Master security plan CF-WP1-001..010.
- **Competitor approach:** UNKNOWN.
- **ClinicFlow current:** Mixed service/ORM/definer patterns.
- **Proposed solution:** For booking/billing/membership-sensitive writes, define authoritative service + DB function/constraint path; deny ad-hoc privileged writes.
- **Files/modules:** `services/booking.py`, `services/billing.py`, `api/v1/*`, migrations for constraints/functions.
- **Dependencies:** P0-1, WP1 design decisions.
- **Risks:** Refactor regressions.
- **Testing:** privilege-matrix tests, negative direct-write tests.
- **Acceptance criteria:** Protected writes impossible without authorized path.
- **New architecture decision?** Yes (WP1).

### P0-4 Transaction correctness for booking (no double-booking/unknown commit)
- **Problem:** D5/D7/unknown-commit reconciliation not proven.
- **Evidence:** Master plan CF-WP1-005/007, CF-TXN-001/002.
- **Competitor approach:** UNKNOWN.
- **ClinicFlow current:** idempotency service exists for some flows; no full reconciliation/HA evidence.
- **Proposed solution:** DB uniqueness constraints for slot/appointment conflicts; idempotency keys with payload hash on all booking mutations; explicit transaction outcome states (committed/aborted/unknown).
- **Files/modules:** `services/idempotency.py`, `services/booking.py`, appointment/availability migrations.
- **Dependencies:** P0-3, DB constraint design.
- **Risks:** UX complexity for unknown outcomes.
- **Testing:** parallel race tests, timeout/commit-failure injection, retry/replay tests.
- **Acceptance criteria:** No duplicate committed booking; retries safe; unknown outcomes visible and reconcilable.
- **New architecture decision?** Yes (D5/D7 behavior).

## P1 — High Priority

### P1-1 Harden auth/session/reset flows
- **Problem:** Auth flows exist but abuse/CSRF/session hardening not fully proven.
- **Evidence:** CF-AUTH-001/002, CF-ABUSE-002.
- **Competitor approach:** Login/signup present; controls UNKNOWN.
- **ClinicFlow current:** JWT/session/refresh/reset code exists.
- **Proposed solution:** Rate-limit auth endpoints, uniform errors, revoke sessions on reset, secure cookie settings, CSRF strategy for cookie flows.
- **Files/modules:** `api/v1/auth.py`, `services/auth.py`, `core/config.py`, `main.py`.
- **Dependencies:** P0-1.
- **Risks:** login friction.
- **Testing:** auth abuse tests, CSRF tests, session revocation tests.
- **Acceptance criteria:** brute-force throttled; reset revokes active sessions; CSRF protected where applicable.
- **New architecture decision?** Maybe (cookie vs bearer model).

### P1-2 API abuse controls / rate limiting
- **Problem:** In-memory global limiter only.
- **Evidence:** `core/rate_limit.py` (process-local), CF-ABUSE-001.
- **Competitor approach:** UNKNOWN.
- **ClinicFlow current:** 100/min default global middleware.
- **Proposed solution:** Distributed per-IP/per-user/per-endpoint limits; stricter on auth/booking/public endpoints.
- **Files/modules:** `core/rate_limit.py`, deployment/gateway config.
- **Dependencies:** deployment choice.
- **Risks:** false positives.
- **Testing:** burst tests.
- **Acceptance criteria:** limits enforced across instances/restarts.
- **New architecture decision?** Yes (infra/gateway choice).

### P1-3 Object-level authorization matrix
- **Problem:** Endpoint-level role checks are insufficient for tenant/object isolation.
- **Evidence:** CF-AUTHZ-001, G2 not run.
- **Competitor approach:** UNKNOWN.
- **ClinicFlow current:** partial role deps.
- **Proposed solution:** Centralize object ownership checks; deny-by-default.
- **Files/modules:** `api/deps.py`, all v1 routers/services.
- **Dependencies:** P0-1.
- **Risks:** access regressions.
- **Testing:** IDOR matrix for every resource ID.
- **Acceptance criteria:** no cross-clinic/object access by ID tampering.
- **New architecture decision?** No.

### P1-4 Observability and audit completeness
- **Problem:** D6 audit completeness not proven.
- **Evidence:** CF-WP1-006.
- **Competitor approach:** UNKNOWN.
- **ClinicFlow current:** some audit tables/functions exist.
- **Proposed solution:** Audit sensitive actions (auth, role changes, booking status/payment, admin actions) with trusted actor/tenant/timestamp.
- **Files/modules:** services, DB audit tables/functions.
- **Dependencies:** P0-1.
- **Risks:** log volume/PII exposure.
- **Testing:** audit assertions.
- **Acceptance criteria:** every sensitive action emits auditable record.
- **New architecture decision?** Maybe (audit schema).

## P2 — Product Improvements

### P2-1 Booking UX parity + differentiation
- **Problem:** Competitor has simple CTA and omnichannel booking.
- **Evidence:** Meenakshi CTA -> Docterz URL; WhatsApp/app.
- **Competitor approach:** link-out to booking engine + WhatsApp + branded app.
- **ClinicFlow current:** native booking pages exist.
- **Proposed solution:** one-link clinic booking page, mobile-first flow, clear slot/branch/doctor selection, confirmation status page.
- **Files/modules:** `frontend/src/pages/public/*`, booking APIs.
- **Dependencies:** P0-4 correctness.
- **Risks:** UX churn.
- **Testing:** E2E booking/cancel/reschedule.
- **Acceptance criteria:** patient can book in under 60 seconds with clear confirmation.
- **New architecture decision?** No.

### P2-2 Receptionist operations console hardening
- **Problem:** Must be simple and fast (product goal).
- **Evidence:** ClinicFlow goal; competitor reception app marketed.
- **Competitor approach:** dedicated reception app.
- **ClinicFlow current:** App pages exist.
- **Proposed solution:** queue-first dashboard, today's appointments, walk-in flow, status buttons, payment capture.
- **Files/modules:** `pages/app/Queue.tsx`, `Appointments.tsx`, `Patients.tsx`, `Billing.tsx`.
- **Dependencies:** P0-4/P1-3.
- **Risks:** feature creep.
- **Testing:** role-based E2E.
- **Acceptance criteria:** receptionist can complete core tasks without admin help.
- **New architecture decision?** No.

### P2-3 Clinic onboarding & branding
- **Problem:** Competitor offers website + branded app.
- **Evidence:** Docterz createwebsite/branded app.
- **Competitor approach:** packaged services.
- **ClinicFlow current:** no packaged onboarding flow.
- **Proposed solution:** clinic setup wizard, branded booking page/domain config, data import templates.
- **Files/modules:** platform/clinic settings pages/APIs.
- **Dependencies:** stable tenant model.
- **Risks:** ops overhead.
- **Testing:** onboarding E2E.
- **Acceptance criteria:** new clinic can go live with booking link in one day.
- **New architecture decision?** Maybe (custom domain model).

## P3 — Commercial Expansion

### P3-1 WhatsApp reminders and booking assistant
- **Problem:** Competitor uses WhatsApp as real channel.
- **Evidence:** Meenakshi WhatsApp CTA; Docterz WhatsApp assistant.
- **Competitor approach:** WhatsApp chatbot for booking/queue/records.
- **ClinicFlow current:** notifications module exists; WhatsApp not evidenced.
- **Proposed solution:** start with reminders/confirmations (opt-in), then booking assistant.
- **Files/modules:** notifications service/provider adapters.
- **Dependencies:** P1-4, consent/audit, provider contracts.
- **Risks:** compliance, template costs.
- **Testing:** delivery/idempotency/opt-out tests.
- **Acceptance criteria:** opt-in reminders delivered with audit trail.
- **New architecture decision?** Yes (provider/integration).

### P3-2 Payments and subscription packaging
- **Problem:** Need sustainable business model.
- **Evidence:** competitor yearly plans; ClinicFlow roadmap.
- **Competitor approach:** yearly SaaS + branded app tiers.
- **ClinicFlow current:** billing module but no SaaS packaging.
- **Proposed solution:** launch Starter/Growth with annual discount; add add-ons.
- **Files/modules:** billing/product docs (no code now).
- **Dependencies:** production readiness.
- **Risks:** underpricing/overpromising.
- **Testing:** pricing pilot.
- **Acceptance criteria:** 5 pilot clinics on paid plan.
- **New architecture decision?** Business decision.

## Dependency graph (recommended order)

```text
P0-1 O12 trusted-context cutover
  -> P0-2 G2 evidence closure
  -> P0-3 authoritative write paths / WP1 invariants
    -> P0-4 booking transaction correctness + idempotency + unknown-commit handling
      -> P1-1 auth/session hardening
      -> P1-2 rate limiting / abuse controls
      -> P1-3 object-level authorization matrix
      -> P1-4 audit completeness
        -> P2 (product UX/onboarding)
          -> P3 (WhatsApp/payments/scale packaging)
```

Parallelizable (after P0-1): docs cleanup, threat model, test harness prep, pricing/packaging research. Not parallelizable: any claim of production-safe tenant isolation before P0-1/P0-2.
