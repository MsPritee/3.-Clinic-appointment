# 04 — Tenant and Security Compliance

**Important evidence rule applied:** a policy, dependency, middleware or function is not counted as effective merely because it exists. Each control below is traced to how it is invoked on real requests. No security test was executed during this audit; `[T]` marks evidence from previously executed suites.

---

## 1. Tenant resolution is real and authoritative (MATCH)

- Every tenant route is prefixed `/clinics/{clinic_id}` with a typed UUID (e.g. `appointments.py:39`, `catalog.py:54`, `billing.py:41`, `availability.py:45`, `queue.py:18`, `reports.py:28`, `clinic.py:36`, `notifications.py:21`). `[C]`
- `get_clinic_context` (`deps.py:266-282`) resolves the path clinic for the **token-derived** user via `resolve_clinic` (`tenancy.py:141-200`). `[C]`
- `resolve_clinic` checks active membership `(user.id, clinic_id, status=active)` (`tenancy.py:144-156`) and only then sets the clinic GUC (`tenancy.py:162`). Suspended clinic, missing doctor/patient profile all clear the context and return the same generic 404 (`tenancy.py:164-189`, `_clinic_resolution_not_found` 131-138). `[C/T]`
- No default clinic; no body/query/header can override the path tenant. Req10 tests explicitly attempt body/query/header manipulation and confirm denial (`test_req10_multiclinic_isolation.py:506-578`). `[T]`
- Frontend `localStorage['clinicflow.activeClinic']` (`AuthProvider.tsx:6,14,28,95`) only chooses the URL prefix; the server re-validates membership. A forged value cannot grant access. `[C/I]`

**Conclusion:** tenant identity is determined and validated server-side — a core expected requirement is met.

## 2. RLS is enabled and invoked on authenticated requests (MATCH for clinic isolation)

- RLS enabled on ~26 tenant tables with `clinicflow_app` policies (`ec102d445fbc_enable_rls_policies.py:110-160`). `[C]`
- Runtime role `clinicflow_rls_runtime` is NOLOGIN? No — it is a LOGIN role forced `NOSUPERUSER/NOCREATEROLE/NOBYPASSRLS` (`b1d4f6a90c72:74-89`) and inherits `clinicflow_app` (`ec102d445fbc:53-106`). `[C]`
- The same cached `Session` is used by `get_clinic_context` and `get_db_with_rls_context` (aliases at `deps.py:286,291`), and `RLSSession` replays user/clinic GUCs transaction-locally on `after_begin` (`db/session.py:62-83,336-355`). `[C]`
- Handler queries consistently include `clinic_id == context.clinic_id` (e.g. booking, billing, queue, reports, catalog, notifications). RLS is a second layer. Existing negative suites assert cross-clinic read/write denial (`test_rls_enforcement.py:30-207`, `test_req10_*`). `[T]`

## 3. Where the isolation boundary is weaker than expected

### 3.1 Doctor/patient own-data is application-layer only (PARTIAL MATCH)
No RLS policy enforces `doctor_id = current doctor` or `patient_id = current patient`; policies are clinic-only (`ec102d445fbc:241-448`). Ownership is enforced in code:
- `get_appointment_for_context` / `_permission_for_appointment` (`booking.py:77-99`), list filters (`booking.py:788-799`).
- patient detail (`patients.py:151-155`), invoice/receipt (`billing.py:70-77,206-212`), notification centre (`notifications.py:50-53,75-79`), availability own-scope (`availability_ops.py:78-101`). `[C]`

Risk: any new or missed route that queries tenant tables without these helpers exposes clinic-wide records to a logged-in member. Existing tests cover the current routes (`test_req10_*` patient-own section), but the boundary is not defence-in-depth. `[T]`

### 3.2 Trusted context getters are unused by policies (MISMATCH vs SC-08/SC-09)
`app.begin_request_context`, `app.trusted_user_id/clinic_id/context_kind` and the `app_private.request_context` ledger exist (`f0a7c3b91e46:85-321`), and function-level tests prove forged GUCs are ignored by the getters (`test_n7i_a_request_context.py`). However: `[C/T]`
- The migration's own header states it does **not** alter RLS policies or the `app.current_*` getters (`f0a7c3b91e46:11-14`).
- No policy in any migration uses `app.trusted_*`; policies still evaluate `app.current_user_id()`/`app.current_clinic_id()`. `[C]`
- `begin_public_context` exists but is never called by application code; `get_request_db` also does not call `end_request_context`, and its `finally` rolls back the request transaction (`deps.py:148-155`), so the ledger insert may not persist for read-only requests. `[C/I]`

Impact: the approved target "getter flip" is not in force. Current authenticated requests still validate token + cookie proof before setting GUCs, so this is an architectural deviation rather than a demonstrated bypass. `[I]`

### 3.3 Public boundary is clinic-scoped but not narrowly privileged (MISMATCH vs SC-01/02/03/06)
- Public routes depend on `get_anonymous_request_db`, which has no token/membership (`deps.py:244-251`). `[C]`
- `get_public_clinic` uses definer `app.public_clinic_profile(slug)` (active clinics only) and then sets the clinic GUC (`tenancy.py:90-128`). `[C]`
- Booking writes `patients`/`appointments` through the ordinary service layer under that GUC (`public.py:180-198`), not through the target zero-grant public role + definer F22 (`0_9B.md:1359-1389`). `[C]`
- The response is full `AppointmentOut` including `patient`, `invoice`, `queue` (`public.py:167`, `schemas/appointment.py:45-64`), contrary to the approved minimal confirmation projection (`0_09.md:1431,1446-1458`). `[C]`
- `require_trusted_origin()` (`deps.py:325-329`) is **not** applied to any public route. `[C]`

Current public handlers use only definer projections and limited queries, and Req10 tests report no cross-clinic public leakage (`test_req10_multiclinic_isolation.py:177-309`). `[T]` Therefore: confirmed **architectural deviation / potential risk**, not a confirmed exploit in this audit. Do not claim a P0 breach. `[I]`

### 3.4 Other security-relevant observations

| Observation | Evidence | Classification |
|---|---|---|
| Rate limiting only in production; client identity from `X-API-Key` header or IP because `request.state.user_id` is set later in dependency order | `main.py:61-63`; `rate_limit.py:96-117` | Confirmed weakness (P2); bypassable limiter |
| `cf_ctx` Secure flag defaults false; SameSite=lax; no CSRF token (access token is header-borne, mitigating) | `deps.py:31-40`; `config.py:74` | Confirmed config risk for production (P2) |
| FORCE RLS not applied | migrations; deferred to Stage 5 in `0_9D.md:1238` | Roadmap, **not scored** per owner scope |
| 422 handler echoes Pydantic field errors; SQL parameters hidden; AppError messages sanitized | `main.py:119-130,146-178`; `session.py:20` | Acceptable; no confirmed leakage |
| Idempotency exists for booking, patient, payment; **not** for refunds | `booking.py:180-301`; `catalog.py:444-521`; `billing.py:73-141`; `billing.py:153-166` | Confirmed financial-integrity gap (P1) |
| Tenant worker fails closed on missing context, so it cannot process its own outbox | `worker.py:36-48,59-81`; `test_af15_worker_context.py:8-11` | Confirmed operational defect (P2) |
| Public enqueue EXECUTE granted to PUBLIC; low risk | `f0a7c3b91e46:245-247,320` | Potential risk (P3) |
| Dev compose uses superuser `clinicflow` | `docker-compose.yml:5-7,21` | Documented dev limitation |
| 5 DB roles with narrow function grants and DML revokes; auth/platform/worker separated | migrations listed in `01_CURRENT_ARCHITECTURE_AUDIT.md` §5 | Confirmed strength |

## 4. UI checks vs backend security evidence

- UI route guards (`RequireRole`, `RequireClinic`) and hidden nav items were observed in source (`App.tsx:127-158`; `AppLayout.tsx navItems`). These are **not** security evidence. `[C]`
- Backend enforcement is via `require_roles` (`deps.py:294-303`) and local `_*_with_rls` helpers, plus tenant filters; existing suites test HTTP-level denial (`test_authorization_guards.py`, `test_authorization_escalation.py`, `test_stage4_http.py`). `[T]`
- This audit did not execute those suites or any browser session; no new security test result is claimed.

## 5. Compliance summary for this domain

| Area | Status | Basis |
|---|---|---|
| Server-side tenant resolution | MATCH | source + prior Req9/Req10 tests |
| Clinic-scoped RLS invocation | MATCH | source + prior RLS tests |
| Req9 generic 404 | MATCH | source + prior tests |
| Role/permission enforcement | MATCH | source + prior authorization tests |
| Doctor/patient own-data at DB layer | PARTIAL MATCH | source; app-layer only |
| Trusted getter policy flip | MISMATCH | source; migration explicitly not applied |
| Public write boundary | MISMATCH | source vs owner-approved target design |
| Public response projection | MISMATCH | source vs SC-03 |
| Rate limiting | PARTIAL MATCH | source; ordering/config issues |
| Cookie hardening | PARTIAL MATCH | config default; production operator must set |
| Idempotency | PARTIAL MATCH | refunds missing |
| FORCE RLS | NOT APPLICABLE (deferred) | owner decision; not scored |
