# 12 — Final Backend Evolution Summary

Assessment only. No code, configuration, database, policy, role or migration changes were made. Verdicts below distinguish CONFIRMED current state from PROPOSED target design.

---

## 1. Is the new Sunrise booking frontend correctly integrated with ClinicFlow?
**CONFIRMED: yes, at the API/contract level.** `/appointment` uses direct public APIs (`ClinicBookingFlow.tsx:170-178`, `publicApi.ts:95-194`), no direct DB access, tenant slug server-resolved, body idempotency key regenerated per slot, error envelope matches, confirmation shows reference; public bookings become normal clinic-scoped appointments (`booking.py:350-437`) and staff see them via `list_appointments` plus synchronous in-app notices (`notifications.py:463-535`). Historical E2E PASS rows were NOT re-executed. Known mismatches: 46-field response vs 8 fields used, unconditional Indian phone regex, 30-day UI horizon, generic error handling, no time-of-day on confirmation.

## 2. Does ClinicFlow remain the single authoritative source of appointment data?
**CONFIRMED: yes.** All booking paths (public, staff, walk-in) call the same `create_booking`; public frontend keeps no appointment store; only ClinicFlow writes appointments; invoice/receipt derive from persisted rows. Offline CLI seed writes directly (`cli.py:240-262,732-890`) — operator caveat, not an HTTP path.

## 3. Exact backend modifications for independent clinic booking frontends (PROPOSED)
- Minimal `PublicBookingConfirmation` projection (C1) — response_model at `public.py:167` + new schema/serializer; Sunrise two-file update (C2).
- Zero-grant `clinicflow_public` role + restricted public context + definer F22-style booking (C3); role/grant/policy migration.
- DB-backed abuse protection (C5): ignore `X-API-Key`, fix middleware order/CORS 429, per-clinic/per-reference buckets, configurable thresholds.
- Publish versioned contract (`08_...`) for any clinic slug; no Sunrise-specific branches (grep confirms none in backend app source outside seed).

## 4. Exact modifications for secure patient tracking (PROPOSED)
- New hashed verification/token tables, RLS policies, narrow definers, purpose-bound tokens (C10).
- Four endpoints: start / confirm / track / revoke with generic responses, tenant+appointment binding, 5-min verification and 15-min tracking token proposals (C11).
- DB attempt counters, lockout, replay protection, audit/redaction (C13).
- Minimal `TrackingOut`; no `AppointmentOut` reuse; Sunrise tracking page only after backend exists (C12).
- No SMS/WhatsApp claim; simulated adapter labelled; provider only after owner approval.

## 5. Confirmed public booking security weaknesses
- Full `AppointmentOut` with patient PII, invoice, queue, UUIDs (`public.py:167`, `schemas/appointment.py:45-64`).
- Anonymous runtime session with clinic GUC writes patients/appointments; no zero-grant role; `begin_public_context` unused (`deps.py:244-251`, `tenancy.py:109`, `public.py:180-198`).
- Rate limiting production-only, in-process, keyed partly by client-supplied `X-API-Key`; middleware order strips CORS from 429 (`main.py:61-63`, `rate_limit.py:96-117,222-233`).
- Optional idempotency key; duplicate patients possible with different keys (`patients.py:40-65,98-139`).
- No confirmed cross-clinic exploit in this assessment; prior Req10 tests report denial (NOT re-run).

## 6. State of zero-grant public role / definer booking
**NOT IMPLEMENTED.** No `clinicflow_public` role in migrations; `begin_public_context` exists but unused (`f0a7c3b91e46:190-247`); public routes use ordinary runtime credential; definer functions exist for profiles (`app.public_clinic_profile`) but not for booking writes. Target design documented in `0_9B.md:1359-1389`.

## 7. State of trusted getters and RLS policies
**PARTIALLY VERIFIED / MISMATCH vs target.** Six definer-owned, pinned-search_path functions exist (`f0a7c3b91e46:83-344`), `begin_request_context` is called on authenticated requests (`deps.py:124-128`), but **zero policies use `app.trusted_*`**; 31 policies use GUCs directly. `begin_clinic_context` absent; `end_request_context` unused by app code; no FORCE RLS (deferred). Live catalog enforcement NOT VERIFIED (DB offline).

## 8. Risks of migrating to trusted identity
**P0-class hazard** if done naively: no clinic-kind ledger row → tenant-wide denial; no public/worker ledger contexts → booking/outage; stale ledger on pooled backends → identity bleed; GUC-reading helper functions → split authority; stale tests/PUBLIC grants → false confidence. Plan must stage `begin_clinic_context`/lifecycle first, keep GUC dual-write, add DB-backed negative tests, then flip predicates with verbatim downgrade (`04_...`).

## 9. Preventing enumeration and tracking-token abuse
Require reference **plus** phone; identical generic 202 response/dummy work for unmatched references; sequential `APT-######` references mean never accept a bare reference; hashed one-time codes with attempt limits and lockout; hashed purpose/tenant/appointment-bound opaque tokens; expiry/revocation; per-IP/phone/reference/token DB counters; no code/token/raw phone in URLs or logs; audit only masked data (`03_...` §5). No approved SMS provider today.

## 10. What must change in the payment lifecycle
**CONFIRMED:** no gateway verification/callbacks; cash is an enum with immediate `succeeded`; payment idempotency works; **refunds have no idempotency key and no row lock** (`billing.py:402-472`). Proposed: explicit payment state machine, idempotent row-locked refunds, future HMAC-verified event dedupe (not now), server-derived amounts/currency, two-step authorized cash confirmation (`06_...`). No new gateway.

## 11. What must change in appointment lifecycle permissions
**CONFIRMED divergence:** `change_status('complete')` forbids receptionist (`booking.py:616`) but queue `done` allows and sets appointment `completed` (`queue.py:94-99,143-154`); UI mirrors it (`Appointments.tsx:732` vs `Queue.tsx:225-252`). No central validator, no row locks, inconsistent `started_at`. Proposed: single transition registry + role map + `FOR UPDATE` + idempotent replay + server-provided `allowed_actions`.

## 12. Worker and readiness issues
**CONFIRMED:** tenant worker opens a context-free session then fails its own gate → outbox/reminders never run (`worker.py:36-81`); AF-15 tests only source-string checks. `/ready` always 503 due to hard-coded `_UNAVAILABLE` probes (`health.py:293-310,376-378`) despite ledger existing. Recommendations in `07_...`; no Redis/broker needed.

## 13. Existing backend modules reusable without rewriting
`create_booking`/`bookable_slot`/`generate_slots`, `IdempotencyKey` + `services/idempotency.py`, auth v2 tokens/hashing/dedupe + definer patterns, `app.public_clinic_profile`, `write_audit`, `next_reference`, RLS/session helpers, outbox with dedupe/redaction, role deps, reports, queue counters. Reuse-first; no parallel booking engine.

## 14. API contracts that must change
- `POST /public/clinics/{slug}/book` response → minimal confirmation (breaking; owner approval).
- New tracking routes (additive) and their error codes/429 shape.
- Billing refund route (add idempotency semantics, no URL change).
- Appointments/queue: add server-provided capability list (additive).
Publish versioned contract in `08_...`.

## 15. Likely migrations
- Role/grant/policy migration for `clinicflow_public` + public barriers.
- Definer `public_create_booking` function (SECURITY DEFINER, pinned search_path, narrow grant).
- `begin_clinic_context` definer + lifecycle functions; R4 policy flip with downgrade.
- Tracking tables (`tracking_verifications`, `tracking_tokens`), indexes, RLS policies, definers; possibly outbox recipient change for phone (owner decision).
- Refund status/idempotency supporting column(s) if adopted; cash confirmation state if adopted.
All PROPOSED; none created or executed.

## 16. Changes that can be implemented independently
Minimal response projection + Sunrise update; booking idempotency verification; rate-limit configuration (initial); refund integrity; unified lifecycle registry + capability list; stale docstring/test cleanup. Everything touching policy predicates or public credentials must be coordinated with Phase 2.

## 17. Recommended implementation order
Restore DB/verification → Phase 1 public hardening → Phase 2 trusted identity (clinic/public/worker contexts before getter flip) → Phase 3 tracking → Phase 4 payment/lifecycle → Phase 5 operational hardening → Phase 6 second clinic. Details in `10_...` and `09_DEPENDENCY_AND_IMPACT_MATRIX.md`.

## 18. Remaining owner decisions
OD-01…OD-15 in `11_...`: website deployment model, breaking projection, public role timing, migration sequencing, verification channel, phone-recipient schema, queue number in tracking, TTL/rate numbers, receptionist completion policy, cash authorization, refund state, rate-limit store/numbers, readiness definition, DB availability, second-clinic ownership.

---

## Top 10 highest-priority backend changes

| # | Change | Priority | Depends |
|---|---|---|---|
| 1 | Minimal public confirmation projection (+ Sunrise update) | P1 | OD-02 |
| 2 | Zero-grant public role + definer booking boundary | P1 | OD-03, DB |
| 3 | `begin_clinic_context` + ledger lifecycle wiring | P1 | OD-04 |
| 4 | R4 trusted-getter policy flip with dual-write + downgrade | P1/P0-class hazard | 3 |
| 5 | Refund idempotency + row lock | P1 | OD-11 |
| 6 | Public abuse protection (key/order/thresholds) | P1 | OD-12 |
| 7 | Tracking verification/token backend + minimal projection | P1 | OD-05/06, 2/6 |
| 8 | Worker tenant context + outbox claim | P1 | 3 |
| 9 | Unified appointment transition registry + capabilities | P1 | OD-09 |
| 10 | `/ready` real probes | P2 | OD-13 |

## Security regression plan (PROPOSED)
Restore disposable DB; capture catalog baseline; run existing Req9/Req10/RLS/auth/idempotency suites sequentially; add DB-backed tests for forged GUC vs trusted getters, no-ledger denial, public role no-table-grants, definer cross-clinic write denial, booking replay/mismatch, tracking enumeration/brute-force/replay/expiry, refund concurrency, rate-limit spoofing, log redaction; verify both migration directions; no parallel DB recreation.

## Multi-clinic acceptance criteria (PROPOSED)
Two independently branded websites, distinct slugs/domains; same backend contract with no per-site branch; minimal projections on booking and tracking; cross-clinic denial for appointments/patients/queues/billing/reports/availability/notifications; Req9 generic 404 preserved; booking + tracking E2E green on both; docs versioned for third clinic.

## Evidence references
All findings cite exact file:line in `01`–`11`. Key limits: disposable DB `:55432` unavailable; no tests executed; Sunrise repo has no Git metadata; prior PASS results are historical and marked NOT VERIFIED.
