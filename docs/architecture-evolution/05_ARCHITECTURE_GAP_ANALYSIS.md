# 05 — Architecture Gap Analysis (prioritised)

**Classification rule:** P0 = critical security/tenant-isolation/data-integrity/privacy risk; P1 = important architectural deviation or broken core workflow; P2 = incomplete functionality/maintainability; P3 = minor inconsistency. Postponed owner-approved features are **excluded** from scoring (listed separately at the end).

Evidence labels: `[C]` source-confirmed, `[T]` prior test evidence, `[I]` inference/potential risk, `[U]` unverified.

---

## Confirmed defects / deviations

### GAP-01 — P1 — Public booking response exceeds approved projection
- **What:** `POST /public/clinics/{slug}/book` returns full `AppointmentOut` with `patient`, `invoice`, `queue` (`public.py:165-198`; `schemas/appointment.py:45-64`). `[C]`
- **Why it matters:** contradicts owner-approved SC-03/`0_09.md:1431,1446-1458`; breaks the public/staff response-contract separation (AR-17). Data returned is the caller's own submission plus its invoice/queue, so no confirmed cross-patient leak. `[I]`
- **Requirement violated:** SC-03, AR-17. **Direction:** introduce a minimal `PublicBookingConfirmation` projection (breaking change; coordinate owner decision).

### GAP-02 — P1 — Public write boundary not the approved narrow definer operation
- **What:** anonymous session with clinic GUC writes patients/appointments via the normal service layer; no `clinicflow_public` zero-grant role; `begin_public_context` unused; `require_trusted_origin` absent on public routes. `[C]`
- **Why it matters:** target SC-01/02/05/06 requires a narrow definer function and zero table grants; current boundary relies on route discipline. No confirmed exploit in current routes; Req10 tests report no cross-clinic public leakage. `[T/I]`
- **Requirement:** SC-01, SC-02, SC-05, SC-06, AR-05. **Direction:** implement the F22-style definer booking and public role per approved design.

### GAP-03 — P1 — Refunds are non-idempotent and unlocked
- **What:** `refund_payment` (`billing.py:402-472`) and `POST /payments/{id}/refunds` (`api/v1/billing.py:153-166`) accept no idempotency key and load the payment without `FOR UPDATE`. `[C]`
- **Why:** retries/concurrent requests can create multiple `Refund` rows bounded only by the remaining balance; financial-integrity risk. `[I]`
- **Requirement:** PL-07/G5, BL-06, SR-06. **Direction:** add refund idempotency key + scoped reservation and row lock; add tests.

### GAP-04 — P1 — Trusted context getters not used by RLS policies
- **What:** ledger + `app.trusted_*` exist but policies use GUCs; migration explicitly leaves them unchanged (`f0a7c3b91e46:11-14`); no policy references trusted getters. `[C]`
- **Why:** approved target (SC-08/09, TN-08) not in force; forged-GUC protection proven only at function level. Authenticated requests still verify token+cookie proof, so no demonstrated bypass. `[I]`
- **Requirement:** SC-08, SC-09, TN-08. **Direction:** apply R4 getter flip in a migration after owner approval, then re-run negative tests.

### GAP-05 — P1 — Two divergent authoritative status maps
- **What:** `change_status` forbids receptionist `complete` (`booking.py:602-623,627-628`) while queue `done` allows receptionist and sets appointment `completed` (`queue.py:23-28,94-99,143-154`). `[C]`
- **Why:** the effective permission model is the union of two tables; confusing and audit-ambiguous. `[I]`
- **Requirement:** RD-04, PL-03/G1. **Direction:** unify transitions in one policy module; keep audit resource naming consistent.

### GAP-06 — P2 — Doctor/patient own-data enforcement is application-only
- **What:** all tenant RLS predicates are clinic-only; own-scope exists in app helpers (`booking.py:77-99,788-799`, `patients.py:151-155`, `billing.py:70-77,206-212`, `notifications.py:50-53`, `availability_ops.py:78-101`). `[C]`
- **Why:** a missed helper in a future route exposes clinic-wide data. `[I]`
- **Requirement:** TN-05, TN-06, DM-06. **Direction:** add DB predicates or a mandatory shared query-scoping layer.

### GAP-07 — P2 — Rate limiting ineffective as designed
- **What:** registered only in production (`main.py:61-63`); client identifier falls back to client-supplied `X-API-Key` or IP because `request.state.user_id` is set in a downstream dependency (`rate_limit.py:96-117`); per-route limits defined but unused (246-249). `[C]`
- **Requirement:** AR-04, SR-02, PL-06. **Direction:** compute identity before rate limiting; ignore spoofable headers; apply route-specific limits.

### GAP-08 — P2 — Worker cannot process tenant outbox
- **What:** `run_once` uses a context-free `SessionLocal` (`worker.py:59-81`) while `_require_valid_context` (`worker.py:36-48`) rejects it; AF-15 tests explicitly do not claim DB-backed verification (`test_af15_worker_context.py:8-11`). `[C/T]`
- **Why:** reminders/outbox delivery never runs; notifications remain in-app only in practice. `[I]`
- **Requirement:** DM-08, PL-10. **Direction:** give the tenant worker a proper restricted context (AF-15 follow-up).

### GAP-09 — P2 — Readiness endpoint permanently not ready
- **What:** `_probe_public` and `_probe_ledger` return hard-coded `_UNAVAILABLE` (`health.py:293-310`) although the ledger functions exist in migrations; `/ready` therefore always 503 (`health.py:376-378`). `[C]`
- **Why:** fail-closed is safe, but the endpoint cannot be used as a traffic gate or demo health signal.
- **Requirement:** PL-08/G6. **Direction:** implement real probes against the dedicated contexts.

### GAP-10 — P2 — Frontend duplicates domain logic and slot picker
- **What:** Indian mobile regex duplicated (`ClinicBooking.tsx:37-46` vs `patients.py:24-37`); public booking reimplements `SlotPicker` (347-425 vs `SlotPicker.tsx:48-126`); default brand colour repeated. `[C]`
- **Why:** rule drift; extra maintenance; hidden coupling. `[I]`
- **Requirement:** FB-03. **Direction:** share the picker component and expose server validation hints; centralise presentation constants.

### GAP-11 — P2 — Not independently deployed branded websites
- **What:** one SPA with `/c/:slug` and a validated standalone handoff (`standalone.ts`, `PublicLayout.tsx`), not per-domain/per-tenant deployments. `[C/I]`
- **Requirement:** AR-01, AR-03, PW-08. **Direction:** confirm whether separate hosts/themes are required; if yes, plan host/theme config without duplicating booking core.

### GAP-12 — P2 — Cookie hardening not enforced in production config
- **What:** `cf_ctx` Secure flag from `COOKIE_SECURE` default false (`config.py:74`); startup secret validation does not check it. `[C]`
- **Requirement:** SR-03, PL-08. **Direction:** fail startup in production when `COOKIE_SECURE=false`; document reverse-proxy requirements.

### GAP-13 — P2 — Patient creation concurrency
- **What:** `find_or_create_patient` has no DB uniqueness on (clinic, phone)/(clinic, email) and no row lock (`patients.py:40-65,98-139`); idempotency keys serialize only identical keys. `[C/I]`
- **Requirement:** DM-05, PL-06. **Direction:** add unique constraints + conflict handling.

### GAP-14 — P3 — Cosmetic/informational inconsistencies
- Hardcoded clinic display names in `Dashboard.tsx:377-379`; public directory `opening_hours=None` (`public.py:120`); unused legacy role aliases (`clinic.py:38-41`, `catalog.py:56-62`); hand-maintained TS/Pydantic mirrors (`types.ts:47-97`); public enqueue EXECUTE to PUBLIC (`f0a7c3b91e46:245-247`). `[C]`

---

## Potential risks (not confirmed)

| ID | Risk | Why uncertain |
|---|---|---|
| PR-01 | Clinic-wide read possible under public context if a future public route queries clinic tables | `begin_public_context` unused and no current route does so; Req10 tests show no leak `[I]` |
| PR-02 | Ledger insert rolled back on read-only requests | `deps.py:148-155` rolls back; `end_request_context` unused, but authenticated proof is still validated each request `[C/I]` |
| PR-03 | Offline CLI seed bypasses booking rules | `cli.py:240-262` is not an HTTP path; no evidence of production use `[C/I]` |
| PR-04 | In-memory rate-limit buckets not shared across processes | Deployment topology unknown `[I]` |

## Unverified / not checked in this audit

- Live Postgres RLS behaviour (`:55432` not listening; no DB queries executed). `[U]`
- Actual HTTPS/domain routing and production cookie flags (deployment not inspected). `[U]`
- Browser-level role/tenant behaviour (no browser session used in this audit; prior manual report exists but was not re-run). `[U]`
- Email/SMS/worker delivery in a live worker process. `[U]`

## Explicitly postponed — NOT scored

WhatsApp/SMS automation, PWA/push, automated reminders, waitlists/auto slot filling, QR self-check-in automation, WhatsApp booking bot, subscription/entitlement management, advanced analytics/predictive features, clinical notes/prescriptions, full public projection rewrite (Phase 3), role-aware DB policies (Phase 2), FORCE RLS (Stage 5), sender-constrained tokens.

## Recommended implementation order (recommendation only)

1. GAP-01 + GAP-02 together (public boundary & projection — owner decision required because projection change is breaking).
2. GAP-03 (refund integrity).
3. GAP-04 (trusted getter flip) with full negative RLS re-verification.
4. GAP-05 (single transition policy).
5. GAP-06 / GAP-08 (scoping layer + worker context).
6. GAP-07 / GAP-09 / GAP-12 (operational hardening).
7. GAP-10 / GAP-11 / GAP-13 / GAP-14 (maintainability & clarity).

No implementation was performed.
