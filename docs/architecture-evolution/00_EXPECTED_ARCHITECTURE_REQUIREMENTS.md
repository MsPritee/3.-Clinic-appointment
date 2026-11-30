# 00 — Expected Architecture Requirements (source-of-truth extract)

**Audit phase:** Architecture compliance audit (documentation only)
**Purpose:** establish what the project's own documents say the architecture *should* be, before comparing against the implementation. No requirement below was invented by the auditor.

---

## 1. Source documents identified

| Rank | Document | Nature |
|---|---|---|
| 1 | `Architecture.txt` (repo root; Mermaid `flowchart TB`, 117 lines) | **System-wide expected architecture diagram** — clinic websites, secure edge, three API surfaces, one modular backend, central data layer |
| 2 | `Data Flow.txt` (repo root; Mermaid `sequenceDiagram`, 19 lines) | **System-wide expected booking/staff data flow** |
| 3 | `Architecture.png`, `data flow.png` | Rendered copies of #1/#2; visually verified to contain the same content, no extra information |
| 4 | `docs/PLAN/CLINICFLOW_PRODUCTION_LEVEL_PLAN.md` | Gate-based target state (G0–G6), not a topology diagram |
| 5 | `docs/security/SR02_PHASE0_SLICE_0_09.md` §14.6 (L1428–1467) | Owner-approved target security conditions for public booking |
| 6 | `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` Appendix A (L2015–2122) | Explicitly **PROPOSED** target diagrams for the security architecture |
| 7 | `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9B.md` (L1338–1423) | Current (defective) vs target public/authenticated flows |
| 8 | `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md` (L414–469) | Current vs target trust boundary |
| 9 | `docs/security/RLS_HARDENING_DESIGN.md` §2 (L47–119) | Request/data-flow description (current limitations) |
| 10 | Domain fragments | `docs/security/TENANT_CONTEXT_FLOW.md`, `docs/audit/SECURITY_TENANCY_AUDIT.md`, `docs/portal/PORTAL_QR_BOOKING_REVIEW.md`, `docs/platform/SAAS_ONBOARDING_SUBSCRIPTIONS_PLATFORM_REVIEW.md`, `docs/engine/SCHEDULING_RULES.md`, `docs/ops/RECEPTION_QUEUE_REVIEW.md`, `docs/ops/DYNAMIC_AVAILABILITY_DELAYS_REVIEW.md`, `docs/notifications/NOTIFICATIONS_REVIEW.md`, `docs/billing/PAYMENTS_REFUNDS_ANALYTICS_REVIEW.md`, `docs/roadmap/CLINICFLOW_STATUS.md`, `README.md` |

### Source-status caveat (important ambiguity)
`Architecture.txt`, `Data Flow.txt` and their PNGs are **untracked** in Git, undated, unattributed, contain no prose and no "expected/target" label, and are not referenced by any other document found. Their authority as *the* expected architecture is inferred from content and from the audit request itself, not declared in the repository. This is recorded as **A-01** below.

---

## 2. Verifiable requirements — system topology (`Architecture.txt`)

| Req ID | Expected requirement (source) |
|---|---|
| AR-01 | Independently branded clinic websites, reusable for many clinics: "Clinic A Website / Own branding, booking, tracking", "Clinic B Website…", "Other Clinic Websites / Same reusable architecture" (L6–8). |
| AR-02 | Patients enter through clinic websites, not the platform directly: `P --> W1`, `P --> W2`, `P --> WN` (L5, L13–15). |
| AR-03 | Distinct staff application and platform-admin application (L10–11). |
| AR-04 | All entry points pass through HTTPS/domain routing and request validation / rate limiting / security controls (L20–21, L28–38). |
| AR-05 | Three separated API surfaces: Public Clinic API (no auth), Authenticated Staff API and Platform Admin API behind Authentication and Authorization (L22–25, L35–38). |
| AR-06 | "ONE MODULAR BACKEND" (L41). |
| AR-07 | Tenant Management resolves clinic and domain; Public API routes through it (L43, L66). |
| AR-08 | Clinic Configuration holds branding, doctors, services and timings; Tenant Management feeds it (L45, L70). |
| AR-09 | Identity and Access Control (users, roles, permissions) is separate from Tenant Management and gates staff/admin APIs (L47, L67–68, L74–78). |
| AR-10 | Core modules enumerated: Appointment Management (availability, slots, booking), Secure Appointment Tracking (patient verification), Reception, Doctor, Queue, Billing, Reports, Audit (L49–63). |
| AR-11 | Booking fans out to Reception, Doctor, Queue and Billing (L80–83); Tenant feeds Booking and Tracking (L71–72). |
| AR-12 | Data layer is "BACKEND ACCESS ONLY" (L86). |
| AR-13 | One "Single Authoritative Database" with "Tenant Isolation and RLS" (L87). |
| AR-14 | Private file storage only where required; audit records for sensitive action history (L89, L91). |
| AR-15 | Every core module writes to the same DB; Audit writes to logs and DB (L94–103, L106–107). |
| AR-16 | DB returns "Tenant-scoped results" to the core (L110). |
| AR-17 | Three distinct response contracts: authorized clinic data → staff, platform-level data → platform admin, public clinic data and booking responses → each clinic website (L113–117). |

## 3. Verifiable requirements — booking/data flow (`Data Flow.txt`)

| Req ID | Expected requirement (source) |
|---|---|
| DF-01 | Participants: Patient, Clinic Website, ClinicFlow Backend, Central Database, ClinicFlow Dashboard (L2–6). |
| DF-02 | Booking originates at the website: `Patient->>Website: Book appointment`; `Website->>API: Send booking request` (L8–9). |
| DF-03 | Backend resolves clinic and validates request (L10). |
| DF-04 | Backend creates a tenant-scoped appointment in the central DB; DB returns the reference (L11–12). |
| DF-05 | Confirmation flows back through the website as a clinic-branded confirmation (L13–14). |
| DF-06 | Staff read path is authorized and clinic-scoped: staff → API → DB "Fetch authorized clinic records" → records → display (L16–19). |

## 4. Verifiable requirements — production gates (`CLINICFLOW_PRODUCTION_LEVEL_PLAN.md`)

| Req ID | Expected requirement (source) |
|---|---|
| PL-01 | Implementation deferred until gates pass; static checks alone do not satisfy G2/G3 (L5, L46, L172). |
| PL-02 | Pilot target is a **single clinic** (L12). |
| PL-03 | G1: prove server-side authorization; all clinic-scoped routes use dependencies; membership validated; no privilege escalation (L39). |
| PL-04 | G2: RLS verified on real disposable Postgres with `clinicflow_app`; negative cross-tenant tests; NULL/malformed context denied; transaction-local context; no BYPASSRLS; wire middleware or enforce deps on all clinic-scoped routes; consider FORCE RLS (L40, L58). |
| PL-05 | G3: no double booking under parallel bookings on real Postgres via EXCLUDE constraint and transactions (L41). |
| PL-06 | G4: public booking cannot cross clinics; idempotency prevents duplicates; queue shows no PII; receptionist/doctor scopes enforced (L42, L89–91). |
| PL-07 | G5: refunds separated from revenue; totals reconcile; clinic-scoped; payment/refund idempotency plan or implementation; no card data (L43, L101). |
| PL-08 | G6: migrations tested/reversible, roles separated, secrets outside repo, HTTPS/cookies plan, backups, health/logging, synthetic demo only (L44). |
| PL-09 | No automatic cancellation without explicit approved policy (L100). |
| PL-10 | Email + in-app via outbox with retries/dedupe; no WhatsApp/SMS (L28, L109). |

## 5. Verifiable requirements — security target design

| Req ID | Expected requirement (source) |
|---|---|
| SC-01 | `begin_public_context(clinic_id)` stays read-only and never grants access to user/staff/membership, patient, appointment, invoice, payment, queue, audit, session or ledger tables (`SR02_PHASE0_SLICE_0_09.md:1435`). |
| SC-02 | Public booking uses a separate narrowly scoped authorized booking operation; it must not inherit general write access from the anonymous public context (`0_09.md:1436`). |
| SC-03 | Booking response returns only approved confirmation fields; excludes patient, invoice and queue (`0_09.md:1431, 1446–1458`). |
| SC-04 | Tenant identity comes from trusted server-side clinic resolution, never caller-set identity GUCs (`0_09.md:1438`). |
| SC-05 | Target public write function is definer-only, every statement scoped to resolved clinic, writes patients/appointments with the exclusion constraint and 23P01→409 mapping, audits without PII, uses `idempotency_keys FOR UPDATE`, and returns a minimal projection (`0_9B.md:1359–1389`). |
| SC-06 | Public role has no table grants; restrictive public-context policies; function projections only (`0_9B.md:1389`). |
| SC-07 | Target DB roles: `clinicflow_public`, `clinicflow_auth`, `clinicflow_platform`, `clinicflow_definer`, `clinicflow_rls_runtime` with no direct table privileges where applicable (`0_9D.md:2035–2061`). |
| SC-08 | Any context failure → getter NULL → RLS zero rows → route 401, never a GUC fallback (`0_9D.md:2102`). |
| SC-09 | Trusted context: `begin_request_context` validates session; `begin_clinic_context` validates active membership and active clinic; getters read `app_private.request_context` keyed by backend pid + nonce; forged GUCs ignored (`SR02_TRUSTED_IDENTITY_ARCHITECTURE.md:438–469`). |
| SC-10 | FORCE RLS is deferred defence-in-depth, not a current requirement (`0_9D.md:1238, 1813`; `0_9E.md:1508–1511`). |

## 6. Domain-level expectations (fragments)

| Req ID | Expectation (source) |
|---|---|
| DM-01 | Membership validated server-side in `resolve_clinic`; no default to "first clinic"; context set transaction-locally (`TENANT_CONTEXT_FLOW.md:13,17,20`). |
| DM-02 | Public endpoints use clinic from `get_public_clinic` and only public APIs — no direct DB access from the website (`PORTAL_QR_BOOKING_REVIEW.md:4,6`). |
| DM-03 | Slot generation honours working hours, buffers, min notice, max advance and `allow_public_booking` (`PORTAL_QR_BOOKING_REVIEW.md:9`; `SCHEDULING_RULES.md:8`). |
| DM-04 | Minimal PII in public responses (`PORTAL_QR_BOOKING_REVIEW.md:12`). |
| DM-05 | Booking idempotency keyed by clinic (`PORTAL_QR_BOOKING_REVIEW.md:15`). |
| DM-06 | Composite FKs enforce same-clinic doctor/patient/service; RLS also enforces isolation (`SCHEDULING_RULES.md:30–31`). |
| DM-07 | No public queue endpoint; no PII on public displays (`RECEPTION_QUEUE_REVIEW.md:12`). |
| DM-08 | Outbox notifications with retries and dedupe; no WhatsApp/SMS provider (`NOTIFICATIONS_REVIEW.md:4,13`). |
| DM-09 | Refunds not counted as revenue (`PAYMENTS_REFUNDS_ANALYTICS_REVIEW.md:7`). |
| DM-10 | No subscription/entitlement fields or endpoints (`SAAS_ONBOARDING_SUBSCRIPTIONS_PLATFORM_REVIEW.md:11`). |

---

## 7. Ambiguities and contradictions recorded (not resolved by the auditor)

| ID | Issue |
|---|---|
| A-01 | Primary architecture diagrams are untracked, undated, unattributed, unlabelled and unreferenced; authoritative status inferred, not declared. |
| A-02 | "ClinicFlow is the source of truth for appointments" and "clinic website must use public APIs" are **implied** by AR-17/DF-02–DF-05 but never stated verbatim as normative rules. Treated as derived requirements, not quotes. |
| A-03 | Middleware wiring is contradictory across docs: `SECURITY_TENANCY_AUDIT.md:7` says RLSContextMiddleware integrated; `TENANT_CONTEXT_FLOW.md:24`, `OVERALL_PHASES_0-8_REPORT.md:35` and `PLAN.md:21` say it is not wired; `RLS_HARDENING_DESIGN.md:40` shows a construction TypeError. |
| A-04 | Production readiness contradicts: `README.md:4,262` says production-ready; `PLAN.md:5`, AI QA report and `P0A_P0B_EXECUTION_REPORT.md:274` say gated/not ready. |
| A-05 | Test/quality claims contradict: `README.md:23,233–234` claims 100% coverage/10-of-10; `PLAN.md:30` and `CLINICFLOW_STATUS.md:53–58` report failures/timeouts. |
| A-06 | Public booking write path: root diagrams imply simple Public API→DB write; `PORTAL_QR_BOOKING_REVIEW.md:26` accepts `get_db()` without RLS; `0_9B.md:1340–1389` calls exactly that a **defect** and prescribes a definer function with zero-grant public role. Diagram and target security design disagree. |
| A-07 | GUC trust anchor: `SECURITY_TENANCY_AUDIT.md` treats app GUCs as trusted; readiness audit calls them a BLOCKER because caller-settable. |
| A-08 | FORCE RLS timing: `0_9D.md` says deferred to G2; `0_9E/F.md` correct to Stage 5; `CLINICFLOW_STATUS.md:49` says NOT APPLIED. |
| A-09 | Git baseline: `PLAN.md:20` and `OVERALL_PHASES_0-8_REPORT.md:18` say "not a git repository"; current repo has `.git` and commits. |
| A-10 | White-label expectation (AR-01) vs `README.md:35–37` describing a single frontend with public directory/booking only. |

## 8. Explicitly postponed / out of scope (must NOT reduce compliance score)

WhatsApp/SMS automation; PWA/push; automated reminders; waitlists and automatic slot filling; QR self-check-in automation; WhatsApp booking bot; subscription/entitlement management; advanced analytics and predictive features; clinical notes/prescriptions (`PHASE08_HOLD.md`); full public projection rewrite (deferred Phase 3 per `0_09.md:1467`); role-aware DB policies (deferred Phase 2); FORCE RLS (Stage 5); sender-constrained tokens; production deployment/payment-gateway integration.

Sources: `CLINICFLOW_PRODUCTION_LEVEL_PLAN.md:5,100,109,123–124,172`; `README.md:246–258`; `PHASE08_HOLD.md:3,7–8,16–18`; `SR02_PHASE0_SLICE_0_09.md:60–69,334,358,1467`; `SR02_PHASE1_DESIGN_REMEDIATION_0_9B.md:1753`; `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md:1238,2232`; `STAGE4_SECURITY_REMEDIATION_PROMPT.md:42`.

---

## 9. Scoring method (applied in later documents)

- Each requirement is rated MATCH / PARTIAL MATCH / MISMATCH / NOT IMPLEMENTED / NOT VERIFIED / NOT APPLICABLE against **source evidence**, not documentation claims alone.
- Category compliance % = (MATCH + 0.5×PARTIAL MATCH) / (MATCH + PARTIAL MATCH + MISMATCH + NOT IMPLEMENTED) × 100; NOT VERIFIED and NOT APPLICABLE are excluded from the denominator and reported separately.
- Percentages are omitted where evidence is too thin to enumerate requirements.
- A confirmed P0 finding overrides any score: a high percentage never cancels a critical tenant-isolation, security or data-integrity defect.
