# 10 — Backend Evolution Roadmap (PROPOSED — not started)

Phases are reordered from the suggested structure where evidence requires it: the trusted-identity prerequisites (clinic context, public context, worker context, lifecycle cleanup) must precede the RLS getter flip; public projection and write-boundary work can proceed first; tracking depends on both the public boundary and abuse protection.

**Global prerequisite (BLOCKED):** disposable Postgres at `127.0.0.1:55432` had no listener during this assessment. Restore it and capture a catalog baseline before any migration; run all suites sequentially (never parallel DB recreation).

---

## Phase 1 — Public Booking API Hardening (P1)

| Item | Change | Depends on | Exit criteria |
|---|---|---|---|
| 1.1 | Minimal `PublicBookingConfirmation` projection (C1) + Sunrise update (C2) | OD-02 | Response has no PII/invoice/queue/UUIDs; Sunrise E2E booking passes |
| 1.2 | Zero-grant `clinicflow_public` role + restricted public context + definer booking (C3) | OD-03, DB | Public role cannot SELECT tenant tables; definer only writer; cross-clinic slug cannot book |
| 1.3 | Verify booking idempotency under new boundary (C4) | 1.2 | Replay/mismatch/concurrency tests green |
| 1.4 | Public abuse protection initial configuration (C5) | OD-12 | Spoofable key ignored; CORS-safe 429; documented thresholds |
| 1.5 | API contract published to `08_...` as versioned | 1.1–1.4 | Second clinic can integrate from docs alone |

Tests: public projection field assertions, cross-clinic denial, idempotency replay/mismatch, 23P01→409, rate-limit behaviour, log redaction.

## Phase 2 — Trusted Identity and RLS Remediation (P1/P0-class hazard)

| Item | Change | Depends on | Exit criteria |
|---|---|---|---|
| 2.1 | Add `app.begin_clinic_context`, wire it in `resolve_clinic`; add `begin_public_context` to public reads; `end_request_context` in all request cleanups (C6) | OD-04, DB | Ledger row contains validated clinic/user; cleanup verified |
| 2.2 | Worker context fix + outbox claim (`SKIP LOCKED`) (C9) | 2.1 | DB-backed `run_once()` test moves a tenant row pending→sent |
| 2.3 | Remove `PUBLIC` EXECUTE on context functions; zero-grant hardening (C8) | 1.2, 2.1 | Function ACL assertions |
| 2.4 | R4 policy/helper getter flip with dual-write and verbatim downgrade (C7) | 2.1–2.3 + full green | Forged GUC returns zero rows; no-ledger denied; all tenant suites green in both directions |

**Do not start 2.4 before 2.1–2.3 are verified** — naive flip causes outage or stale-ledger identity bleed.

## Phase 3 — Secure Patient Tracking Backend (P1)

| Item | Change | Depends on | Exit criteria |
|---|---|---|---|
| 3.1 | Tracking tables, hashed code/token storage, RLS policies, definers (C10) | OD-05/06, Phase 2 boundary | No direct public SELECT on code/token tables |
| 3.2 | 4 proposed tracking endpoints + minimal `TrackingOut` (C11) | 3.1, C5 | Generic response parity, no enumeration oracle |
| 3.3 | DB-backed attempt/lockout/expiry + audit/redaction + rate keys (C13) | 3.1, 3.2 | Brute-force/replay/expiry tests pass |
| 3.4 | Sunrise tracking frontend (C12) | 3.2 | E2E tracking for synthetic booking; no token in localStorage |

No SMS/WhatsApp claim; simulated adapter labelled until owner approves a provider (OD-05).

## Phase 4 — Payment and Appointment Lifecycle Integrity (P1/P2)

| Item | Change | Depends on | Exit criteria |
|---|---|---|---|
| 4.1 | Refund idempotency + `FOR UPDATE` + state (C14) | OD-11 | Concurrent/retry refunds cannot exceed payment |
| 4.2 | Cash two-step confirmation (C15) | OD-10 | Receipt only after confirmed tender |
| 4.3 | Unified appointment transition registry (C16) + server `allowed_actions` (C17) | OD-09 | One role map; no duplicate history; UI parity |

No new gateway or paid service; no change to desk-only payment model without approval.

## Phase 5 — Operational Hardening (P2)

| Item | Change | Depends on | Exit criteria |
|---|---|---|---|
| 5.1 | Real `/ready` probes (C18) | OD-13, 2.1/2.2 | `/ready` can reach 200 without monkeypatch |
| 5.2 | Outbox observability/configured retry policy | 2.2 | Swallowed enqueue failures visible; terminal policy decided |
| 5.3 | Stale docstrings/tests cleanup (`health.py`, AF-15, RLS middleware) | — | Claims match source |
| 5.4 | Final security verification | all above | Full sequential regression + negative tenant suite |

## Phase 6 — Multi-Clinic Validation (P2, blocked by OD-15)

- Build/onboard a second independently branded website with its own slug/domain.
- Verify both sites use the same backend contract with no per-site branching.
- Re-run public booking + tracking E2E for both clinics; cross-clinic denial; Req9 generic 404 preserved.
- Sign off against `08_...` acceptance criteria.

## Cross-phase rules

1. All DB migrations on disposable DB only; sequential test runs; explicit downgrades.
2. Keep GUC dual-write until after 2.4; keep legacy public path behind a flag until Phase 1 green.
3. No rollback by disabling RLS or granting BYPASSRLS to runtime.
4. Each phase ends with evidence, not code inspection alone.
5. Owner decisions in `11_...` must be resolved before the corresponding item starts.

## Suggested independent fast-track items

C1+C2, C4, C14, C16+C17, and C5 initial configuration can proceed in parallel with Phase 2 preparation, provided test windows do not overlap on the disposable DB.
