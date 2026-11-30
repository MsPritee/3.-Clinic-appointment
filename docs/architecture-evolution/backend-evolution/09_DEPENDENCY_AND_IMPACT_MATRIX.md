# 09 — Dependency and Impact Matrix (PROPOSED changes)

Order column references `10_BACKEND_EVOLUTION_ROADMAP.md`. All changes are PROPOSED; none implemented. "Independent?" = can proceed without waiting for another change.

| ID | Change | Why needed | Modules affected | Tables/migrations | APIs affected | Frontend changes | Security implications | Regression risks | Required tests | Depends on | Order | Independent? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 | Minimal `PublicBookingConfirmation` projection | Closes GAP-01/SC-03; 46 fields → ~11 | schemas, serializers, public API | none | `POST /public/clinics/{slug}/book` response | Sunrise `publicApi.ts`, `ClinicBookingFlow.tsx` | Removes PII/invoice/queue/UUID exposure | Breaking for any client reading extra fields | field-set assertions on response; staff `AppointmentOut` unchanged | OD-02 | 1 | Yes |
| C2 | Sunrise contract adaptation | Required if C1 ships | Sunrise API client/booking flow | none | consumes C1 | two files only (documented) | N/A | localized | booking E2E, confirmation display fields | C1 | 1 | No (C1) |
| C3 | Zero-grant public role + definer booking | Approved SC-02/05/06 boundary | roles, definers, public service | new role/grants; definer F22-style function; policy review | `POST /book` call chain | none | High: wrong grants break all public booking; correct grants close boundary | booking failures, tenant-context loss | cross-clinic public booking denial, no general write access | OD-03, OD-14, C6 partial | 1/2 | No |
| C4 | Booking idempotency verification | Confirm existing mechanism under new boundary | booking service, idempotency | none | `POST /book` | none | Prevents duplicates | replay semantics may change with definer | replay/mismatch/concurrency tests | C3 | 1 | Partly |
| C5 | Public API abuse protection | AR-04/SR-02 gaps; tracking will need it | rate_limit, CORS, public routes | none | all `/public/*` + future tracking | Sunrise client error UX (429) | Server-side, not CORS | rate-limit false positives | per-IP/clinic/reference keys, 429 shape | OD-12, C11 for tracking limits | 1/3 | Yes (initial), No (tracking keys) |
| C6 | `begin_clinic_context` + ledger lifecycle wiring | Prerequisite for safe getter flip | deps, session, tenancy | new definer + function grants; no policy change | all authenticated/platform/public flows | none | High: stale ledger identity risk | login/refresh/tenant/public breakage if wrong | forged GUC, no-ledger, cross-backend, cleanup | OD-04, OD-14 | 2 | No |
| C7 | R4 policy/helper getter flip | SC-08/09 target | all RLS policies, definer helpers | one policy migration with verbatim downgrade | all tenant routes | none | **P0-class hazard** if done before C6 | tenant-wide outage or identity bleed | full negative cross-tenant suite both directions | C6, C3, C9 | 2 | No |
| C8 | Remove `PUBLIC` EXECUTE on context functions | Least privilege | roles/grants | grant migration | public/anonymous paths | none | Closes ledger overwrite vector | public booking may break if grant removed before C3 | function ACL assertions, public booking E2E | C3, C6 | 2 | No |
| C9 | Worker tenant context + outbox locking | Worker dead code; duplicate sends | worker, notifications, session | possible definer/outbox claim function | none | none | Must not grant BYPASSRLS | missed/outbox duplicates | DB-backed `run_once()` test; AF-15 update | OD-04, C6 | 2/5 | Partly |
| C10 | Tracking tables/definers/RLS | No tracking capability | models, migrations, definers | new tracking_verifications/tokens + policies + grants | none yet | none | High: code/token hashes, tenant binding | schema/RLS mistakes leak PII | negative tenant/expiry/replay tests | OD-05, OD-06, OD-14 | 3 | No |
| C11 | Tracking APIs + minimal `TrackingOut` | Required for standalone tracking frontend | schemas, services, api/v1 | depends C10 | 4 proposed public routes | consumes C12 | Enumeration/brute force risk | generic-error parity, rate limits | security suite + contract tests | C10, C5 | 3 | No |
| C12 | Sunrise tracking page | Frontend blocked today | Sunrise routes/API client | none | consumes C11 | new page, Bearer in memory only | Never store token in localStorage | contract drift | E2E with a synthetic booking | C11, OD-01 | 3/6 | No |
| C13 | Tracking audit + rate keys | Abuse protection for verification | audit, rate_limit | none | tracking endpoints | none | Log redaction | false lockouts | audit/redaction/limit tests | C10, C11, C5 | 3 | No |
| C14 | Refund idempotency + row lock + state | PAY-01 financial integrity | billing service/API, idempotency | possible Refund status column migration | `POST /payments/{id}/refunds` | Billing refund modal key | Prevents duplicate refunds | balance/status recalculation | concurrency + replay tests | OD-11, OD-14 | 4 | Yes |
| C15 | Cash two-step confirmation | PAY-03 | billing, audit, roles | possible payment status additions | payment recording | PaymentModal wording | Requires admin authorization | changes demo flow | role tests, receipt-after-confirm | OD-10 | 4 | Partly |
| C16 | Unified appointment transition registry | F3/F5 divergence | booking, queue, audit, APIs | none | status + queue actions | capability list (C17) | Receptionist completion policy | many workflow regressions | all transition/role/duplicate tests | OD-09 | 4 | Yes |
| C17 | Server-provided `allowed_actions` | Frontend role flags advisory/inconsistent | Booking/queue frontend | none | new field or endpoint | Appointments.tsx, Queue.tsx | Improves consistency | stale capabilities | UI/API parity tests | C16 | 4 | No (C16) |
| C18 | Readiness probes | `/ready` always 503 | health, deps | none (uses existing ledger) | `/ready` | none | Must not leak internals | tests currently assert 503 | monkeypatch-free 200 path | OD-13, C6, C9 | 5 | Partly |
| C19 | Multi-clinic validation | Phase 6 acceptance | both repos | none | all public APIs | second branded site | tenant isolation | requires second site | E2E for two clinics | OD-01, OD-15, all above | 6 | No |

## Critical path

C1 → C2 (can ship alone); C6 → C7 is the security-critical chain and must include C3/C8/C9 before the flip; C10 → C11 → C12 → C13 is the tracking chain and depends on C5/C6 for tenant/abuse controls; C14/C15/C16/C17 can run in parallel with Phase 2 if they do not touch policy predicates; C18 after C6/C9; C19 last.

## Safe independent changes (low coupling)

C1+C2 (response projection), C4 (idempotency tests), C14 (refunds), C16+C17 (lifecycle registry), C5 initial rate-limit configuration — all can proceed with coordinated test windows but do not require the RLS flip.

## Coordination hazards

- C7 before C6/C9 = outage/identity bleed.
- C8 before C3 = public booking breaks.
- C11 before C10 = no secure token storage.
- C12 before C11 = fake/insecure tracking frontend.
- C2 before C1 = contract mismatch.
- Any migration phase requires OD-14 (DB available) and a sequential test run (no parallel DB recreation).
