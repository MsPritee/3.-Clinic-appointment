# ClinicFlow – Production-Level Plan

**Date:** 2026-10-28  
**Project:** ClinicFlow (Multi-tenant clinic appointment/operations SaaS)  
**Status:** Audit-validated, Implementation deferred until gates passed  
**Approach:** Read-only-first, evidence-driven, defense-in-depth

---

## 1) Purpose

This plan converts the completed Phases 0-8 audit into an actionable, gate-based roadmap to reach a verifiably pilot-ready state for a single clinic. The work already done (detailed reports under `docs/`) is treated as ground truth; we do not rebuild what is already inspected.

---

## 2) Validated State (from OVERALL_PHASES_0-8_REPORT.md)

| Area | State | Evidence |
|---|---|---|
| **Repo/Git** | Not a git repo (no `.git`). Branch/commit/dirty unavailable. | Phase 00 |
| **Tenant Isolation/RLS** | Strong design: `app.current_user_id()`, `app.current_clinic_id()`, policies for ~26 tables, `clinicflow_app` role, fail-closed patterns. Gaps: RLS middleware not wired in `main.py`, `FORCE RLS` not used, negative cross-tenant tests blocked (no running Postgres). | Phase 01, `docs/security/*` |
| **AuthN/Z** | JWT access/refresh, httpOnly/Secure/SameSite cookies, trusted origins, server-side authZ via deps, argon2 passwords. | Phase 01 |
| **Appointments/Scheduling** | EXCLUDE constraint on occupied ranges, composite FKs same-clinic, state machine, timezone handling, concurrency protected. | Phase 02 |
| **Public Booking/QR** | Slug-based public routes, slot generation with rules, idempotency on booking, minimal PII. | Phase 03 |
| **Reception/Queue** | Clinic-scoped, role-restricted, queue transitions enforced, no public queue PII leakage found. | Phase 04 |
| **Dynamic Availability/Delays** | ScheduleException/Schedule CRUD audited, slots recalculated; **no impact analysis UI/endpoint** before applying changes. | Phase 05 |
| **Payments/Reports** | Invoices/Payments/Refunds separated correctly (refunds not revenue), RLS/role scoped; **no idempotency/webhooks**. | Phase 06 |
| **Notifications** | Email + in-app via outbox with retries/dedup; **no WhatsApp/SMS**. | Phase 07 |
| **Clinical Notes/Prescriptions** | **HELD** pending clinical/compliance review and G1-G6 gates. | Phase 08 |
| **Tests/Lint/Env** | 50 ruff errors (23 fixable), full pytest timed out (DB/env), RLS correction tests skip without `TEST_ENV=true`; Docker installed but daemon not running, no Postgres client visible. | Phase 00 |

---

## 3) Production Gates

| Gate | Name | Goal | Exit Criteria (evidence required) |
|---|---|---|---|
| **G0** | Baseline Audit | Done (validated) | All audit artifacts exist under `docs/` (audit/security/engine/portal/ops/billing/notifications/clinical/roadmap/reports). Blockers documented. |
| **G1** | AuthN/Z Integrity | Prove server-side enforcement | Token/cookie/CSRF review complete, all clinic-scoped routes use deps, membership validated, no privilege escalation paths. Evidence in tracker. |
| **G2** | Tenant Isolation + RLS (Real Postgres) | Prove cross-tenant impossible | RLS policies verified on disposable Postgres with `clinicflow_app` role, negative cross-tenant (read/write/delete) pass, NULL/malformed context denied, context transaction-local, no BYPASSRLS. Wire middleware or enforce deps usage; consider `FORCE RLS`. |
| **G3** | Appointment Engine Correctness | Prove no double-booking/conflicts | Concurrency test (parallel bookings same slot) passes on real Postgres via EXCLUDE constraint + transactions; state transitions valid; reschedule/cancel correct. |
| **G4** | Booking/Reception/Queue Safety | Prove public flows safe | Public booking cannot cross clinics, idempotency prevents duplicates, queue shows no PII, receptionist/doctor scopes enforced. |
| **G5** | Payments/Reports Integrity | Prove financial correctness | Refunds separated from revenue, totals reconcile, clinic-scoped only, idempotency/webhook plan or implementation if used; no card data stored. |
| **G6** | Pilot Readiness | Safe to onboard first clinic | Migrations tested/reversible on disposable DB, roles separated, secrets outside repo, HTTPS/cookies plan, backups/restore tested or rehearsed, health/logging, synthetic demo only, scope/limits documented, incident/recovery basics. |

**Rule:** Do not proceed to next gate without recorded evidence. Static checks alone do not satisfy G2/G3.

---

## 4) Phased Execution Plan (Post-Audit)

### PHASE P0-A – Environment & RLS Enforcement Readiness | Priority: P0 | Gate: G2 prep
**Goal:** Make RLS verifiable without changing security posture.

| ID | Task | Type | Acceptance |
|---|---|---|---|
| P0-A1 | **Disposable Postgres** | Setup (local) | Run Postgres locally (Docker if daemon available, or local install). Use isolated DB + test creds. Never touch prod/shared. |
| P0-A2 | **Wire/Enforce RLS context** | Review/Minor fix (if trivial) | Decide: wire `RLSContextMiddleware` in `backend/app/main.py` OR enforce `get_db_with_rls_context` on all clinic-scoped routes. Document choice. Avoid enabling RLS globally until verified. |
| P0-A3 | **Consider FORCE RLS** | Review/Migration note | Evaluate adding `FORCE ROW LEVEL SECURITY` for tenant tables (prevents table owners from bypassing). Only do in migration if safe and approved; test on disposable DB. |
| P0-A4 | **Role separation check** | Audit | Confirm runtime uses `clinicflow_app`, migrations use separate role. Verify no `BYPASSRLS`/superuser. Document in `docs/security/ROLE_GRANTS_AUDIT.md`. |

**Artifacts:** `docs/security/RLS_ENFORCEMENT_PLAN.md` (choice + rationale + risks)

### PHASE P0-B – RLS & Tenant Isolation Verification | Priority: P0 | Gate: G2
**Goal:** Prove enforcement with real Postgres.

| ID | Task | Type | Acceptance |
|---|---|---|---|
| P0-B1 | **Migrate on disposable DB** | Test | Run Alembic up to head on disposable Postgres. Record commands/outcome. Verify RLS enabled on tenant tables. |
| P0-B2 | **Negative cross-tenant tests** | Test | Clinic A vs B: read/write/delete patient, appointment, payment, queue, report. All blocked. |
| P0-B3 | **NULL/malformed context** | Test | With `app.current_clinic_id` NULL/missing, queries return no rows/deny (fail-closed). |
| P0-B4 | **Role enforcement** | Test | Connect as `clinicflow_app` (restricted) vs privileged; confirm policies apply. |
| P0-B5 | **Transaction scope** | Test | Verify context set before queries, not leaked across connections/rollbacks. |

**Artifacts:** `docs/security/NEGATIVE_CROSS_TENANT_RESULTS.md` (pass/fail with SQL/commands)

### PHASE P0-C – Concurrency & Appointment Safety | Priority: P0 | Gate: G3
| ID | Task | Type | Acceptance |
|---|---|---|---|
| P0-C1 | **Slot concurrency test** | Test | Two parallel booking attempts for same slot -> exactly 1 succeeds, other gets conflict (IntegrityError 23P01 mapped). |
| P0-C2 | **Reschedule/cancel rules** | Verify | Cutoffs enforced, availability freed correctly, history recorded. |
| P0-C3 | **State transitions** | Verify | Invalid transitions rejected. |

**Artifacts:** `docs/engine/APPOINTMENT_CONCURRENCY_RESULTS.md`

### PHASE P0-D – Public/Reception/Queue Safety | Priority: P0 | Gate: G4
| ID | Task | Type | Acceptance |
|---|---|---|---|
| P0-D1 | **Public booking isolation** | Test | Cannot book Clinic B via Clinic A slug/context. |
| P0-D2 | **Idempotency** | Test | Duplicate submission with same key doesn't create duplicate appointment. |
| P0-D3 | **Queue PII** | Inspect/Test | Public views show no names/phones/diagnoses; staff views properly scoped. |

**Artifacts:** `docs/portal/BOOKING_QUEUE_SAFETY_RESULTS.md`

### PHASE P1-A – Fix Critical Operational Gaps | Priority: P1 | Gates: G4/G5
**Goal:** Address verified gaps without over-engineering.

| ID | Task | Type | Acceptance |
|---|---|---|---|
| P1-A1 | **Impact analysis for schedule changes** | Feature (minimal) | Add endpoint to list appointments affected by a ScheduleException (leave/closed) before applying. Admin-only, clinic-scoped. Show count/list with details needed to decide keep/move/cancel. **No automatic cancellation** unless explicit policy approved. |
| P1-A2 | **Payment/refund idempotency** | Feature (minimal) | Add idempotency keys to payment/refund creation (like booking). Store request hash, prevent duplicates. |
| P1-A3 | **Lint cleanup** | Quality | Fix ruff errors (start with fixable ones). Goal: clean lint before CI. |

**Artifacts:** `docs/ops/SCHEDULE_IMPACT_ANALYSIS_DESIGN.md`, `docs/billing/PAYMENT_IDEMPOTENCY_DESIGN.md`

### PHASE P1-B – Notifications & Reporting Polish | Priority: P1 | Gate: G5
| ID | Task | Type | Acceptance |
|---|---|---|---|
| P1-B1 | **Notifications review** | Verify | Confirm outbox resilience, booking succeeds if provider down, minimal PPII data. Document gaps (SMS/WhatsApp) for future. |
| P1-B2 | **Reports reconciliation** | Verify | Verify totals against invoices/payments/refunds on test data. |

### PHASE P2-A – Pilot Readiness | Priority: P0 | Gate: G6
| ID | Task | Type | Acceptance |
|---|---|---|---|
| P2-A1 | **Secrets/config** | Audit | `.env` not committed, `.env.example` complete, secure cookie settings documented, HTTPS considerations. |
| P2-A2 | **Migrations/reversibility** | Verify | Check down migrations, tested on disposable DB. |
| P2-A3 | **Health/logging** | Verify | Health check exists, structured logs, error handling. |
| P2-A4 | **Backups/restore plan** | Document/Test | Document backup procedure and test restore on disposable DB (at least rehearsal). |
| P2-A5 |taglio **Demo (synthetic)** | Prepare | Synthetic data, demo script showing booking/QR/queue/payments/reports, no real patient data. | #!

**Artifacts:** `docs/pilot/PILOT_READINESS_CHECKLIST.md`, `docs/pilot/PILOT_SCOPE_LIMITS.md`

### PHASE P3 – Clinical Notes/Prescriptions | Priority: P2 | Held
**Status:** Held until G1-G6 passed and separate clinical/compliance review/approval. No implementation planned in this plan.

---

## 5) Immediate Next Steps (Execute Now)

Based on the audit, the highest priority is **verifying RLS on real Postgres** (G2). Environment is currently blocked (no Docker daemon, no Postgres). 

| Step | Action | Notes |
|---|---|---|
| **1** | **Start Postgres** | Try to start Docker daemon or use local Postgres. If unavailable, document BLOCKED and proceed with static verification of enforcement logic. |
| **2** | **Prepare disposable DB** | Create isolated DB for verification. Use test credentials only. |
| **3** | **Run migrations** | `cd backend && alembic upgrade head` on disposable DB. Verify RLS enabled. |
| **4** | **Negative cross-tenant tests** | Follow `docs/security/NEGATIVE_CROSS_TENANT_TEST_PLAN.md` with `clinicflow_app` role. Record results. |
| **5** | **Update tracker** | Update `docs/roadmap/CLINICFLOW_STATUS.md` with G2 progress, blockers, evidence. |

---

## 6) Risk Mitigation

| Risk | Impact | Mitigation |
|---|---|---|
| **No Postgres available** | Critical (blocks G2/G3) | Document BLOCKED; continue static audit of policies/context flow; plan for Postgres setup. |
| **RLS middleware not wired** | High | Either wire middleware OR enforce usage of `get_db_with_rls_context` on all clinic-scoped routes. Verify in codebase. |
| **FORCE RLS missing** | Medium-High | Consider adding in migration after verification. Prevents owner bypass. |
| **Lint errors (50)** | Medium | Fix fixable ones first; ensure CI clean. |
| **No impact analysis** | Medium-High | Implement minimal endpoint in P1-A1 (no automatic cancellation). |
| **No payment idempotency** | Medium-High | Implement minimal in P1-A2. |

---

## 7) Definition of Done (Pilot-Ready)

ClinicFlow is pilot-ready only when:

- [ ] **G0-G6** all passed with evidence
- [ ] **RLS enforced on real Postgres** with restricted role, negative cross-tenant tests pass
- [ ] **No double-booking** under concurrency
- [ ] **Public flows leak no PPII** (verified)
- [ ] **Payments/reports correct** (refunds separated, totals reconcile)
- [ ] **Migrations tested/reversible** on disposable DB
- [ ] **Secrets outside repo, secure cookies/HTTPS documented**
- [ ] **Backups/restore tested** or rehearsed
- [ ] **Synthetic demo only, scope/limits documented**
- [ ] **Known limitations recorded** and accepted

---

**This plan is read-only in intent - implementation will only proceed after gates pass with evidence. The audit is complete; next step is environment setup to enable G2 verification.**