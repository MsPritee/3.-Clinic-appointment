# Competitor Security Assessment (Public, Non-Intrusive)

**Date:** 2026-12-25  
**Subject:** Docterz / Meenakshi Clinic public surfaces  
**Method:** Public documentation and normal page observation only. No auth bypass, no credential attacks, no ID enumeration, no real booking/payment submission, no private data access.  
**Important:** A commercially operating product is **not** proof of secure backend architecture.

## 1. Security posture summary

| Dimension | Docterz (public evidence) | ClinicFlow (repo evidence) | Verdict |
|---|---|---|---|
| Public security documentation | Generic privacy/terms; limited security detail | Extensive internal security docs, threat register, G2/O12/WP1 plans | ClinicFlow has more documented security intent; neither is production-proven safe |
| Tenant isolation proof | UNKNOWN | NOT PROVEN / PARTIAL (RLS exists; G2 not closed) | Insufficient evidence to rate Docterz higher |
| AuthN/AuthZ proof | UNKNOWN (login exists) | PARTIALLY CONFIRMED in code/docs; not fully verified | UNKNOWN vs PARTIAL |
| Transaction correctness | UNKNOWN | Known gaps (D5/D7/I1 not proven) | ClinicFlow gaps are explicitly known; Docterz unknown |
| Compliance claims | Privacy policy/terms present | Internal compliance/readiness not complete | Both unproven |

## 2. Publicly observable competitor signals

### 2.1 What is visible

- HTTPS endpoints for clinic site and Docterz web app (`https://...`). **VERIFIED**.
- Separate domains for clinic site and booking platform (reduces some coupling, but creates redirect/trust-boundary questions). **VERIFIED**.
- Login/signup routes exist (`web.docterz.in/#/signin`, `#/signup`). **VERIFIED**.
- Privacy policy lists data categories and third-party processors (Google Play Services, Firebase Analytics, Firebase Crashlytics, Sentry). **VERIFIED**.
- Privacy policy includes account/data deletion request process via email (7–10 working days). **VERIFIED**.
- Terms include generic liability/disclaimer and jurisdiction (Mumbai, India). **VERIFIED**.

### 2.2 What is not visible

No public evidence for: RBAC model, tenant isolation controls, RLS/DB authorization, object-level authorization, CSRF protections, rate limits, brute-force controls, session cookie flags, audit logging, backup/restore, encryption at rest, incident response, vulnerability management, SOC2/ISO/HIPAA-like compliance, payment PCI scope, webhook signing, or API schema.

## 3. Assessment by requested security area

| # | Area | Docterz public evidence | ClinicFlow current state (repo) | What can be inferred | Unknowns | Stronger implementation | How to verify (ClinicFlow) |
|---|---|---|---|---|---|---|---|
| 1 | Authentication & authorization | Login/signup exist. | JWT+DB session validation, role dependencies, request context plumbing (`api/deps.py`, `db/session.py`, security docs). | Docterz has auth; model unknown. | MFA, password policy, token model, RBAC enforcement. | Centralized server-side RBAC + object-level checks + short-lived tokens. | AuthN/AuthZ integration tests; role matrix; IDOR negative tests. |
| 2 | Patient account security | Branded app/web signup implied. | Patient flows exist; reset/verify flows partially evidenced. | Basic account flows likely exist. | Enumeration protection, verification, lockout, session revocation. | Uniform errors, rate limits, verified channels, revocation on reset. | Abuse tests, reset/verify tests, session invalidation tests. |
| 3 | Clinic-level access control | Multi-clinic marketed. | Tenant context + RLS policies exist in migrations/docs. | Clinic scoping likely exists. | Enforcement layer and bypasses. | DB-enforced tenant boundary (trusted context + RLS/authoritative checks). | Cross-tenant CRUD matrix under real roles. |
| 4 | Doctor-level access control | Doctor-specific routes/apps. | Doctor role/pages/APIs exist. | Doctor scoping likely. | Object-level rules. | Doctor can access only own clinic/patients/appointments. | IDOR tests across doctors/clinics. |
| 5 | Receptionist permissions | Reception app marketed. | Reception workflows and role-based UI/API exist. | Reception role likely. | Least-privilege enforcement. | Explicit permission matrix, no admin-only actions. | Role-based endpoint tests. |
| 6 | Platform admin privileges | Not public. | Platform admin router exists (`/v1/platform`). | Docterz likely has internal admin. | Privilege separation/audit. | Separate admin authz, audited actions, break-glass controls. | Admin action audit tests; privilege escalation tests. |
| 7 | Tenant isolation | Doctor ID in URL; shared domain. | RLS enabled in migrations; G2 0 PASS/3 FAIL/3 PARTIAL/1 BLOCKED/13 NOT RUN (historical evidence). | Docterz tenant isolation unproven. | Cross-tenant leakage risk unknown. | Trusted non-forgeable context + RLS + forced policy where safe + tested. | G2-style negative tests, forged-context tests. |
| 8 | API authentication | UNKNOWN. | Bearer/session context in code. | Unknown. | Token scope, expiry, rotation. | Signed tokens, server-side session state where needed, rotation. | Token tamper/expiry/replay tests. |
| 9 | Session security | UNKNOWN. | Refresh/session mechanisms present; details need verification. | Unknown. | Cookie flags, CSRF, fixation. | HttpOnly/Secure/SameSite, rotation, revoke-on-logout/reset. | Browser/session tests. |
| 10 | Cookie security | Policy mentions cookies generally. | CORS/cookie config exists in settings; deployment unknown. | Unknown. | Flags and scope. | Secure cookie config by env; no sensitive data in JS-readable cookies. | Header/config inspection in staging. |
| 11 | CSRF protection | UNKNOWN. | No CSRF middleware found in repo search (`CF-ABUSE-002` not proven). | Risk depends on auth mode. | CSRF tokens/SameSite strategy. | CSRF tokens for cookie-auth flows; strict Origin checks. | CSRF PoC tests in staging. |
| 12 | XSS protection | UNKNOWN. | React frontend + API; no full CSP review done. | Unknown. | Output encoding, CSP, sanitization. | CSP, escape/sanitize, no unsafe HTML. | Frontend security scan/manual payload tests. |
| 13 | SQL injection protection | UNKNOWN. | SQLAlchemy/parameterized patterns used. | Likely lower risk in ORM paths. | Raw SQL review. | Parameterized queries only; lint/review raw SQL. | Static review + DB tests. |
| 14 | Rate limiting | UNKNOWN. | In-memory rate limiter exists; process-local; not per-sensitive-route/distributed (`CF-ABUSE-001`). | Unknown. | Distributed rate limits. | Redis/gateway limits for auth/booking/OTP/reset. | Load/abuse tests. |
| 15 | Brute-force protection | UNKNOWN. | Partial via general rate limit; not proven for auth endpoints. | Unknown. | Account/IP throttles, lockouts. | Per-account/IP/device throttling + alerts. | Auth abuse simulation. |
| 16 | Appointment manipulation | UNKNOWN. | Status transition logic in services/APIs; needs object-level verification. | Unknown. | State machine enforcement. | Server-side state machine + audit + tenant checks. | Invalid transition tests. |
| 17 | Booking enumeration | Doctor ID visible (`5078806`). | Clinic IDs/UUIDs used in APIs; object-level controls must be proven. | Enumeration surface may exist. | IDOR if authz weak. | Unpredictable IDs are not enough; enforce authz. | Enumerate-style IDOR tests (authorized). |
| 18 | IDOR vulnerabilities | UNKNOWN. | Known concern; G2 cross-tenant/object tests not run. | Unknown. | Mandatory object-level checks. | Deny-by-default ownership checks. | Cross-tenant/object negative tests. |
| 19 | Sensitive patient data exposure | Policy states collection/retention; no breach evidence seen. | PII present in models; redaction partial. | Unknown. | Minimize/log redaction/access controls. | Field-level access, audit, redaction, export controls. | Log review + access tests. |
| 20 | Payment security | No public payment flow observed. | Billing module exists; payment security controls unknown. | Unknown. | PCI/PG tokenization. | Use gateway-hosted/tokenized payments; no raw card storage. | Payment integration security review. |
| 21 | Webhook security | UNKNOWN. | No webhook surface reviewed. | Unknown. | Signature verification/replay protection. | HMAC signatures, timestamp window, idempotency. | Signed webhook tests. |
| 22 | Audit logging | UNKNOWN. | Audit tables/functions exist partially; completeness not proven (`D6`). | Unknown. | Trusted actor/tenant audit. | Immutable audit events for sensitive actions. | Audit completeness tests. |
| 23 | Data retention/deletion | Email deletion request process (policy). | No full retention/deletion program evidenced. | Basic process claimed. | SLA unclear. | Self-serve deletion/export workflows + audited retention. | Data lifecycle tests. |
| 24 | Backup/DR | UNKNOWN. | D7/HA/fencing/restore not evidenced in repo. | Unknown. | Defined RPO/RTO, restore drills. | Tested backups, fenced failover, restore verification. | DR drills/evidence. |
| 25 | Privacy/regulatory compliance | Generic privacy/terms; Indian jurisdiction. | No compliance certification evidenced. | Minimal policy presence. | Formal compliance program unknown. | DPDP-aligned policies, DPA, consent, breach process. | Legal/compliance review. |

## 4. ClinicFlow-specific challenge comparison

| ClinicFlow challenge | A. ClinicFlow current state | B. Competitor public evidence | C. Reasonable inference | D. Unknown | E. Stronger implementation | F. Verify in ClinicFlow |
|---|---|---|---|---|---|---|
| Transaction-bound authorization | Planned/discussed; not implemented/proven (WP1/I1 gaps). | None. | Competitor may use app-level checks. | DB-bound authz. | Bind authz decision to same DB tx/context as write. | Tx-scoped authz tests; forced-context mismatch tests. |
| PostgreSQL RLS enforcement | RLS enabled on 28 relations, 33 policies, 0 forced, 29 public relations (historical baseline report). G2 not closed. | None. | Unknown. | Whether any DB RLS exists. | RLS as defense-in-depth with trusted context; minimize bypass roles. | Policy/catalog evidence + negative tests. |
| Cross-tenant data isolation | Not independently proven; legacy GUC context trust boundary is a critical concern. | Doctor ID in URL only. | Isolation may be app-level. | Actual isolation. | Tenant key + trusted context + tests per table/endpoint. | G2 cross-tenant matrix. |
| Database role separation | Runtime/definer/auth/platform roles exist historically; privileges still need hardening. | None. | Unknown. | Role model. | Least-privilege roles, no runtime BYPASSRLS/superuser. | Role/grant audit. |
| Authorization token authenticity/freshness | JWT/session code exists; full proof not complete. | None. | Standard token/session likely. | Freshness/revocation. | Short-lived access + revocable refresh/session records. | Expiry/revocation/replay tests. |
| Transaction identity verification | GUC/ledger context exists but legacy getters risky (O12). | None. | Unknown. | Any equivalent control. | Trusted tx-local identity set by server only. | Forged GUC tests. |
| Idempotency | Service exists for some flows; full D5 not proven. | None. | Unknown. | Duplicate booking protection. | Idempotency key + payload hash + unique constraints + reconciliation. | Concurrency/retry tests. |
| Concurrent booking protection | Not fully proven. | None. | Unknown. | Slot lock strategy. | DB uniqueness/constraint + tx-safe slot claim. | Parallel booking race tests. |
| Double-booking | Risk not closed. | None. | Unknown. | Real behavior. | Unique slot constraints + conflict handling. | Race-condition suite. |
| Rollback/uncertain commit outcomes | Reconciliation not proven (`CF-TXN-001`). | None. | Unknown. | Outcome handling. | Outbox/idempotent state machine with unknown-commit reconciliation. | Failure-injection tests. |
| Privilege escalation | Stage 2/4 hardening done historically; residual risks remain. | None. | Unknown. | Admin/role boundaries. | Deny-by-default RBAC + DB constraints. | Role escalation tests. |
| Database-level enforcement | Partial (RLS/definer functions) but trust boundary unresolved. | None. | Unknown. | DB enforcement. | DB checks for critical invariants, not UI-only. | Direct DB-role tests. |
| Security testing/verification | Many tests exist but critical suites NOT RUN / G2 not closed. | None. | Unknown. | Competitor test rigor. | CI-gated security suites with evidence. | Run and archive G2/WP1 negative suites. |

## 5. Risk rating (public-evidence only)

**Docterz public security assurance: LOW VISIBILITY / UNVERIFIABLE.**  
This is not an accusation of insecurity; it is a statement that public evidence is insufficient.

**ClinicFlow security assurance: PARTIAL BUT NOT PRODUCTION-SAFE.**  
ClinicFlow has stronger internal security documentation and explicit identification of gaps, but critical isolation/authorization/transaction proofs remain open.

## 6. What ClinicFlow should learn

1. **Product simplicity is good:** low-friction booking handoff works.
2. **Do not infer security from UX maturity:** booking UX can be polished while authorization/isolation remain weak.
3. **Make trust boundaries explicit:** clinic website -> booking engine -> backend must carry verifiable tenant context.
4. **Public trust signals matter:** publish clear security/privacy/subprocessor/data-retention docs (accurate, not marketing fluff).
5. **Prove isolation with evidence:** ClinicFlow can differentiate by being able to demonstrate tenant isolation and correctness.

## 7. Evidence

- Privacy policy: https://www.docterz.in/privacy (2026-12-25)
- Terms: https://www.docterz.in/copy-of-privacy (2026-12-25)
- Booking URL pattern: https://web.docterz.in/#/doctors/5078806/book_online_appointment (2026-12-25)
- ClinicFlow G2 evidence: `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md`
- ClinicFlow master plan: `docs/security/CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md`
- ClinicFlow status audit: `docs/security/CLINICFLOW_OVERALL_PROJECT_STATUS_AND_READINESS_AUDIT.md`
