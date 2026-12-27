# ClinicFlow vs Competitor Comparison

**Date:** 2026-12-25  
**Competitor:** Meenakshi Clinic website + Docterz SaaS booking/clinic platform  
**Evidence classes:** VERIFIED / PARTIALLY VERIFIED / INFERRED / UNKNOWN / NOT APPLICABLE

## 1. Comparison matrix

| Category | Competitor (Meenakshi + Docterz) | ClinicFlow | Stronger System | Evidence |
|---|---|---|---|---|
| Multi-tenancy | Shared SaaS serving doctor-specific booking routes; multi-clinic marketed. | Multi-tenant clinic SaaS by design (clinic-scoped models/APIs/docs). | ClinicFlow (design intent) / Insufficient evidence (proven) | E1-E4, repo API/models/docs |
| Clinic isolation | UNKNOWN enforcement; doctor ID in URL. | RLS/context hardening exists but G2 not closed; O12 trust boundary open. | Neither proven; ClinicFlow more transparent | G2 report, master plan |
| Doctor management | Doctor profile/app workflows marketed. | Doctor users/scheduling/availability in app and API. | Tie / ClinicFlow more inspectable | Docterz pages, `api/v1/clinic.py` `availability.py` |
| Appointment booking | Public booking URL works as entry point. | Native public booking routes + v1/v2 public APIs. | ClinicFlow (control/integration) | App.tsx, public router |
| Availability engine | Marketed scheduling; internals UNKNOWN. | Explicit availability service/router/schema. | ClinicFlow (verifiable surface) | `availability.py`, services |
| Concurrent bookings | UNKNOWN. | Idempotency service exists; D5/race-proof not fully proven. | Insufficient evidence | idempotency service, master plan |
| Reception dashboard | Reception app marketed. | Reception-oriented pages (Appointments, Queue, Patients, Billing). | ClinicFlow (visible in repo) | frontend pages |
| Patient experience | Simple clinic-site CTA, WhatsApp, branded app. | Public clinic directory/booking pages; no WhatsApp/app parity evidenced. | Competitor (omnichannel maturity) | Meenakshi site, Docterz marketing |
| Authentication | Sign-in/sign-up exist. | JWT/session auth code and role deps. | Insufficient evidence | web.docterz.in routes, auth API |
| Authorization | UNKNOWN. | Role/context checks + RLS policies; unresolved trust boundary. | Neither proven | security docs |
| Database security | UNKNOWN. | Postgres RLS, roles, definer functions (partial, not closed). | ClinicFlow (documented controls) | migrations/security docs |
| API security | UNKNOWN. | FastAPI schemas, deps, rate limiter (partial). | Insufficient evidence | codebase |
| Payment handling | No public flow observed. | Billing module exists; no PCI-grade evidence. | Insufficient evidence | billing router/service |
| Notifications | WhatsApp assistant/communication marketed. | Notifications router/service/model exists. | Competitor (channels) / ClinicFlow (code control) | Docterz app page, notifications code |
| Audit logging | UNKNOWN. | Audit/outbox/notification records exist partially; D6 not proven. | ClinicFlow (partial evidence) | migrations/services |
| Scalability | Commercial SaaS, multi-surface. | Single-app architecture, not production-proven. | Competitor (commercial operation) | public product presence |
| Reliability | Commercially operating. | D7/HA/fencing unknown/unproven. | Competitor (operational evidence) | D7 gaps in master plan |
| Reporting | Analytics marketed. | Reports router/page exists. | Tie (unknown depth) | reports module |
| Pricing | Third-party yearly pricing visible. | Proposed ₹999/₹2499/₹5999 + setup roadmap. | ClinicFlow (transparent proposal) | TechnologyCounter, brief |
| Customization | Branded app + website service. | Can build per-clinic frontend/API model; not packaged. | Competitor (packaged offering) | createwebsite page |
| Business model | Demo-led SaaS + branded app + website services. | Proposed subscription + setup; not launched. | Competitor (active) | Docterz site |

## 2. Ratings (evidence-limited)

| Dimension | Competitor | ClinicFlow | Notes |
|---|---:|---:|---|
| Product maturity | 7/10 | 5/10 | Competitor is live commercial product; ClinicFlow is repo-stage with broad scope. |
| Technical architecture | N/A (insufficient public evidence) | 5/10 | ClinicFlow architecture visible but not hardened/closed. |
| Security assurance | N/A (insufficient public evidence) | 3/10 | ClinicFlow has strong security awareness/docs but unresolved critical gaps and unproven closure. |
| Appointment reliability | N/A | 4/10 | ClinicFlow has booking/availability/idempotency pieces; race/commit certainty not proven. |
| User experience | 6/10 | 5/10 | Competitor has low-friction CTA + WhatsApp/app; ClinicFlow has fuller in-app workflow but less polished omnichannel. |
| Business readiness | 7/10 | 3/10 | Competitor sells today; ClinicFlow not production-safe/commercially packaged. |
| Scalability | N/A | 4/10 | Neither proven; ClinicFlow lacks HA/D7 evidence. |
| Extensibility | 5/10 (inferred) | 7/10 | ClinicFlow codebase is modular and inspectable; can evolve with evidence. |

## 3. Direct answers

1. **Is competitor more mature than ClinicFlow?** Yes, commercially and operationally.  
2. **Is its appointment engine better?** UNKNOWN. It is more deployed; not demonstrably more correct.  
3. **Is its multi-clinic architecture better?** UNKNOWN. It is in market use; internal isolation is not verifiable.  
4. **Does it demonstrate stronger tenant isolation?** No public demonstration. Cannot rate stronger than ClinicFlow.  
5. **Is its security architecture demonstrably stronger?** No. Not demonstrable from public evidence.  
6. **Is its backend architecture more scalable?** UNKNOWN.  
7. **Does it have better commercial readiness?** Yes.  
8. **Does it offer better clinic management?** Likely yes for current market packaging (apps/WhatsApp/website service); ClinicFlow has broader codebase foundation but not packaged.  
9. **What does ClinicFlow already do better?** Transparent architecture, explicit security gap tracking, native integrated booking/API codebase, RLS/role-separation groundwork, test/evidence discipline.  
10. **Where are we significantly behind?** Production readiness, proven security closure, commercial packaging, omnichannel patient access, deployment/ops evidence.

## 4. Overall verdict

**Both have different strengths.**  
Docterz is **commercially stronger**. ClinicFlow is **architecturally more inspectable and potentially more controllable** if security/transaction gaps are closed with evidence. No claim of superior competitor security can be made from public data.
