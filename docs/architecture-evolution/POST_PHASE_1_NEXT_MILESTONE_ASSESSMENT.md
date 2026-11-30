# Post-Phase-1 Architecture Assessment and Next Milestone Roadmap

**Document type:** inspection, gap analysis and roadmap preparation only.
**Status:** planning artifact. **No implementation is authorised by this document.**
**Date:** 2026-11-19
**Baseline:** Phase 1 — Public Booking API and Sunrise Standalone Website Integration, formally **ACCEPTED — PHASE 1 COMPLETE FOR ITS DEFINED SCOPE** (`docs/architecture-evolution/backend-evolution/phase-1-public-booking/13_PHASE_1_FORMAL_ACCEPTANCE_RECORD.md`).

---

## 1. Executive summary

Phase 1 delivered a working additive public booking path: v1 preserved, v2 minimal confirmation (10 fields), shared authoritative booking engine, verified idempotency/concurrency, and a Sunrise standalone site that books through ClinicFlow APIs. DB-backed verification ended with **103 passed / 0 failed / 0 skipped / 0 errors** on the disposable database; compilation and lint passed.

The architecture is functional but **not hardened for unrestricted public or patient-facing traffic**. The decisive gaps are all at the anonymous/public boundary:

- No zero-grant `clinicflow_public` role or dedicated DSN — public booking runs on the ordinary tenant runtime credential, isolated only by RLS.
- RLS policies still use caller-settable GUC getters (`app.current_*()`); trusted getters exist but no policy uses them. Prior security probes demonstrated GUC forgery.
- `app.begin_public_context` exists and is granted to `PUBLIC`, but the application never calls it.
- Rate limiting is production-only, in-process, not applied per route, and keyed partly by a client-controlled header.
- `/ready` always returns 503 (`_probe_public` / `_probe_ledger` hardcode `unavailable`), so no runtime readiness gate can pass.
- Tenant worker ticks fail closed before processing the outbox (`SessionLocal()` has no context).
- Patient tracking, OTP and scoped tracking tokens are **designed but absent** from code and migrations.

**Recommendation:** the next milestone is **Candidate A — Public API and database security hardening**, performed as a small staged sequence (A1 public credential/boundary + abuse protection, then A2 trusted-identity/RLS cutover behind its own gate). It is the prerequisite for patient tracking, second-clinic onboarding and any production traffic. Tracking, payment/lifecycle changes, outbox reliability and a second clinic must wait.

## 2. Current verified architecture

- One FastAPI modular monolith, one authoritative PostgreSQL database, tenant isolation via RLS (`~26` tables), 6 least-privilege roles plus the runtime login role, `SECURITY DEFINER` functions with pinned `search_path`.
- Independent Sunrise website (`Standalone clinic\Clinic 1`, outside the CA repository) calls v1 profile/availability and v2 booking over HTTPS-configurable public APIs; no direct DB access.
- Clinic identity resolved server-side through definer `app.public_clinic_profile(slug)`; no browser-supplied clinic UUID accepted.
- Shared orchestration `public_bookings.py` delegates to authoritative `create_booking`; transaction-scoped advisory lock, `ON CONFLICT DO NOTHING` idempotency storage, GiST exclusion constraint for slot conflicts, single commit.

## 3. Current implementation status

Classification key: **IV** implemented & verified · **IPV** implemented but incompletely verified · **PI** partially implemented · **DNI** designed but not implemented · **ND** not designed · **BD** blocked by dependency.

| Area | Status | Basis / evidence |
|---|---|---|
| 1. Public profile & availability APIs | **IV** | `api/v1/public.py:94-159`, `tenancy.py:90-128`, definer F10b/F10c; tests in `test_public_booking_workflow.py`, `test_m4_availability.py`, Req10 suites |
| 2. v1 / v2 public booking + shared service | **IV** | `api/v1/public.py:162-173`, `api/v2/public.py:21-35`, `services/public_bookings.py:18-62`; Phase 1 tests (9 passed) |
| 3. Idempotency & transactions | **IV** (booking/payment) · **DNI** (F22 definer-only write path) | `booking.py:180-439`, `billing.py` reserve/complete; 103-test regression; no `public_create_booking` definer exists |
| 4. Tenant resolution & RLS integration | **PI** | GUCs + definer resolution work (`deps.py:82-155`, `session.py`), but canonical RLS policies use forgeable GUCs; trusted getters unused; `begin_public_context` unused |
| 5. Public DB role / definer boundary | **PI / DNI** | Definer getters done; no `clinicflow_public` role/DSN; `REVOKE ALL FROM PUBLIC` incomplete (`begin_public_context` granted to PUBLIC); anonymous writes direct ORM DML |
| 6. Authentication & authorization | **IV** | v2 proof-bound JWT, dedicated auth/platform/worker credentials, `AUTH_CONTEXT_REQUIRED`, role guards; broad negative test suites |
| 7. Rate limiting / abuse prevention | **PI** | In-memory bucket, production-only, `X-API-Key`/IP keyed, per-route constants unused; no shared store; test suite cannot observe 429 on main app |
| 8. Readiness / health | **PI** | `/health` works; `/ready` hard-fails 503 by design (`health.py:293-310`); tests assert 503 |
| 9. Appointment lifecycle | **IV** (core) · **IPV** (full role matrix) | `booking.py:304-767`, enums, history; two divergent `complete` paths (queue vs `change_status`) |
| 10. Queue management | **IV** | `queue.py`, concurrency tests with unique tokens, cross-clinic tests |
| 11. Payment & billing | **IV** (payments) · **IPV** (refunds) · **DNI** (gateway) | Payment idempotency + receipts + auth verified; refunds lack idempotency/lock; no gateway/webhook; desk-entered only |
| 12. Notification / outbox | **IV** (encrypt/dedupe/retry/redaction) · **IPV** (worker concurrency) · **PI** (delivery) | `notifications.py:239-731`, AF-14 tests; simulated/file sinks only; no `SKIP LOCKED`; tenant worker tick blocked by `_require_valid_context` (`worker.py:36-81`) |
| 13. Patient tracking infrastructure | **DNI** | No OTP, no tracking tables/definers/policies/endpoints/UI; design document `backend-evolution/03` is explicitly PROPOSED |
| 14. Independent clinic website integration | **IPV** | Sunrise uses real v2 API; only one site; hardcoded Sunrise defaults in `integration.ts`, `data/site.ts`, `utils/date.ts`; `.env.local` selects mock adapter; no automated frontend suite |

**Health summary:** the product core is implemented and tested; the security boundary and operational gates are not. Formal Phase 1 acceptance is scope-limited and explicitly excludes production readiness.

## 4. Candidate milestone comparison

| Candidate | Business value | Security importance | Readiness | Dependencies / blockers | Risk now | Blocks others? |
|---|---|---|---|---|---|---|
| **A — Public API & DB security hardening** | High: enables safe public traffic | **Highest**: GUC forgery, no public role, weak throttling | PI: definer/ledger primitives exist, unwired | Migration for public role/grants, app wiring, negative tests, owner decisions OD-01/03/12 | Medium-high; RLS getter flip is a P0-class cutover hazard — must be staged | **Yes — blocks B, E, any production use** |
| B — Patient tracking | High: explicit patient requirement | High: enumeration, OTP, scoped tokens | **DNI**: proposal only | Depends on A (anonymous trusted context, abuse protection), D-light (delivery), owner decisions on channel/shared phones/TTLs | **High now** (would inherit unhardened boundary) | No |
| C — Payment & lifecycle | Medium-high: desk payments work; gateway not requested | Medium-high: refund race, divergent transitions | PI: refunds incomplete, no gateway | Owner decision on paid gateway; transition unification needs regression | Medium | Not a prerequisite for A/B |
| D — Notification/outbox reliability | Medium: reminders & delivery | Medium | PI: outbox works, worker blocked | Trusted-context lifecycle, DB-backed tests | Low-medium | D-light (worker context) is a **prerequisite for B's OTP delivery** |
| E — Second clinic validation | Medium: proves reusability | Medium: multiplies public exposure | IPV: one site, hardcoded defaults | Depends on A, OD-16 ownership decision, second clinic config, browser tests | Medium-high if done before A | No |

## 5. Dependency analysis

Correct dependency order (hard edges marked `→`):

1. **Owner decisions & approval** → any implementation.
2. **A1 (public credential, definer boundary, abuse protection)** → **A2 (trusted-getter RLS cutover)** → any public production traffic.
3. **A1 + A2 + D-light (worker context / outbox)** → **B (tracking)** → Sunrise tracking page.
4. **A1** → **C (payment/lifecycle integrity)**; gateway work additionally requires paid-provider approval.
5. **A1 + A2 + B + OD-16** → **E (second clinic)**.

Security prerequisites are explicit: **tracking must not be built on the current anonymous path**. A reference lookup would be an unauthenticated enumeration surface; with forgeable GUCs and no public role, it would amplify the existing problem. The same holds for onboarding a second clinic before the public boundary is fixed.

## 6. Security blockers

1. **No zero-grant public principal / DSN** — anonymous booking inherits broad runtime DML privileges; RLS is the only barrier.
2. **Forgeable tenant context** — canonical `app.current_user_id()/current_clinic_id()` read caller-set GUCs; trusted getters unused by policies. Naive flip risks outage and stale-ledger identity bleed; staged cutover mandatory.
3. **`begin_public_context` unused** — the existing DB-verified public-context function is never invoked.
4. **No narrow public write definer** — public booking writes patients/appointments directly; a future grant change could bypass intent.
5. **Abuse protection ineffective** — production-only, in-process, client-keyable, no per-route limits, no shared store; no origin check on public booking.
6. **`/ready` permanently 503** — runtime readiness gate cannot pass; readiness probes must become real before any deployment claim.
7. **Tenant worker cannot drain outbox** — `_require_valid_context` fails for context-free session; OTP/notification delivery for tracking depends on fixing this.
8. **Browser E2E evidence missing** — report `11_SUNRISE_BROWSER_E2E_REPORT.md` absent; claimed `APT-000152` untraceable. Do not treat browser verification as proven.

## 7. Recommended next milestone

**Candidate A — Public API and database security hardening**, staged as:

- **A1 (this recommendation's exact scope):** dedicated public principal + DSN, public route session wiring, `begin_public_context`, narrow definer write path for public booking, public read projection preserved (v2 minimal), abuse protection on public routes, negative/privilege test suite, readiness public probe.
- **A2 (separate gate, following milestone):** trusted-getter RLS cutover with `begin_clinic_context`, lifecycle wiring, dual-write verification, verbatim downgrade plan.

Why A next: highest security value; unblocks B, D-light-dependent tracking, and E; existing primitives (definer getters, ledger, proof functions, role separation) mean it is an extension, not a rebuild; no paid infrastructure is required. Why others wait: B and E inherit the unresolved boundary; C is desk-only with no approved gateway and is not on the public critical path; D beyond the small worker-context fix can follow.

## 8. Detailed proposed scope (A1)

1. Create the zero-grant public role and dedicated connection URL/config; add a public session dependency used only by public routes; grant EXECUTE on the minimal definer set, no table grants.
2. Call `app.begin_public_context` on every public request, with transaction-local cleanup; verify clinic identity is solely definer-resolved.
3. Add a narrow definer for public booking writes (F22-style) or an equivalently verified write boundary; keep v1/v2 contracts and the shared engine unchanged.
4. Wire per-route rate limits for profile, availability and booking (v1+v2), with uniform 429 and non-client-controlled keys; make enablement configurable for test environments; ignore spoofed forwarded headers.
5. Apply origin/request-size checks where compatible with server-to-server clients; keep generic error bodies.
6. Make the `/ready` public probe real; leave the ledger probe fail-closed until A2 verifies it.
7. Add negative tests: forged GUC/clinic id, cross-tenant read/write denial, public role cannot touch tenant tables, definer ACL assertions, rate-limit behaviour, v2 projection field parity.
8. Keep v1 full response unchanged; no v1 deprecation in this milestone.

## 9. Explicit exclusions (A1)

- No patient tracking, OTP, reference/mobile lookup or tracking page.
- No payment, refund, gateway, cash-attestation or appointment-transition changes.
- No outbox worker redesign beyond what is required for the readiness gate.
- No trusted-getter RLS flip (A2), no `FORCE RLS`, no schema-wide role revocation beyond A1's public scope.
- No second clinic onboarding, no frontend changes beyond error/rate-limit handling already supported.
- No production deployment, no paid provider, no commit/push, no Phase 2 authorisation.

## 10. Acceptance criteria (A1)

- Public role exists with zero direct table grants; public routes demonstrably use it; anonymous tenant table access denied in DB-backed negative tests.
- `begin_public_context` invoked and cleaned up on every public request; forged slugs/IDs/GUCs cannot select another tenant.
- Public booking still produces exactly one appointment/invoice/side-effect set (v1 and v2 regressions green); v2 remains exactly 10 fields.
- Rate limits enforced in a configured test environment for profile/availability/booking with uniform 429; bypass via client headers not possible.
- `/ready` public probe reflects the real credential; no claim of full readiness while the ledger probe remains fail-closed.
- Full disposable-DB regression (baseline 103 tests) plus new negatives passes; compile and ruff pass; no skipped/failing tests.
- Browser re-verification of Sunrise booking + receptionist visibility under the new boundary, with recorded evidence (the absent report must be produced or the gap disclosed).

## 11. Future roadmap (small, sequential, gated)

| Step | Milestone | Security gate | Runtime gate | Browser gate | Owner gate |
|---|---|---|---|---|---|
| 0 | Owner decisions & approval | Review OD-01/03/12/16, tracking channel, RLS cutover | — | — | **Explicit approval required** |
| 1 | **A1 — public boundary + abuse protection** | Negative privilege/GUC tests | 103+ DB tests, compile/lint, `/ready` public probe | Sunrise booking + receptionist visibility | Sign-off before A2 |
| 2 | **A2 — trusted identity & RLS getter flip** | DB-verified context tests, downgrade rehearsal | Full DB suites; no identity bleed | Same public journeys | **Separate approval (P0 hazard)** |
| 3 | **D-light — worker context & readiness** | Fail-closed context proof, outbox isolation | Worker tick drains outbox in DB test; real probes | Notification/receipt UI check | Approval for probe semantics |
| 4 | **B — patient tracking backend** | Enumeration parity, OTP brute force/replay, minimal DTO | DB-backed tracking tests | Sunrise tracking page at 390px | Delivery channel + TTLs + shared-phone policy |
| 5 | **C — payment/lifecycle integrity** | Refund idempotency, transition permissions | Full billing/lifecycle suites | Receptionist payment/refund UI | Gateway/provider approval if real money |
| 6 | **E — second clinic validation** | Tenant isolation negative tests | Cross-clinic DB suites | Second branded site E2E | Second clinic ownership/config |
| 7 | Production hardening (optional) | FORCE RLS, real provider, abuse monitoring | Staging soak | Controlled pilot | **Explicit production acceptance** |

## 12. Owner decisions required before implementation

1. **OD-01** website deployment model / trusted origins (affects origin checks).
2. **OD-03** public-role timing and migration window; authorisation to add a new DB role/grants.
3. **OD-12** rate-limit thresholds, keying and store (DB-backed vs shared; no paid infrastructure without approval).
4. **A2 cutover** authorisation and sequencing for the trusted-getter RLS flip (P0-class change).
5. Definition of `/ready` (ledger probe semantics) and whether to correct the stale probe in A1.
6. v1 deprecation policy (not part of A1, but affects long-term public surface).
7. For later steps: tracking delivery channel (simulated vs real SMS/WhatsApp), shared family-phone policy, `queue_number` visibility, TTL/attempt limits; refund/gateway policy; second-clinic ownership.

---

## Appendix — inconsistencies found while comparing docs to code

- Root `README.md` claims SQLite and "production-ready"; contradicts the PostgreSQL/RLS implementation and Phase 1 exclusions. Do not rely on it.
- `docs/roadmap/CLINICFLOW_STATUS.md` is stale (old head, policy counts, claims rate limit fixed) — contradicted by current code and Nov-2026 audits.
- Older documents use "Phase 1" for the **security foundation**, a different phase from the accepted "Phase 1 — Public Booking API and Sunrise integration"; names must be disambiguated in all future plans.
- `docs/architecture-evolution/02...` states "four P1 deviations" but lists five (GAP-01…GAP-05).
- `docs/billing/PAYMENTS_REFUNDS_ANALYTICS_REVIEW.md` says payment idempotency is absent; current code has it (refunds still do not).
- `DB_MIGRATIONS_AUDIT.md` lists a stale migration head.
- Documentation claims the tenant worker cannot process the outbox; code confirms this (`worker.py:36-81` fails closed with a context-free session) — the code finding is authoritative.
- Browser E2E report 11 is missing and `APT-000152` is untraceable; recorded as an evidence gap in the Phase 1 acceptance record.

## Final disposition

This document is **planning only**. No source, test, configuration, database, migration, role, grant, RLS or environment change was made. Branch `main`, HEAD `6bb269f`, 145 dirty entries, 0 staged entries — unchanged and preserved. **Stop and await explicit owner approval before implementing any milestone.**
