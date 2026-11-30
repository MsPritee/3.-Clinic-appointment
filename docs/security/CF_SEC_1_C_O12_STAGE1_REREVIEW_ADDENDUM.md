# CF-SEC-1-C — O12 Stage-1 Re-Review Correction Addendum

**Date:** 2026-11-25
**Status:** DESIGN ADDENDUM FOR FOCUSED RE-REVIEW. NOT IMPLEMENTATION AUTHORIZATION.
**Addresses:** `CF_SEC_1_C_O12_STAGE1_INDEPENDENT_REREVIEW.md` findings **R-01 … R-05**.
**Boundary:** Read-only investigation and design documentation. No application/test code, migration, schema, role, grant, privilege, policy, function or database security change was made. No production database access. Original O12 design, review, correction and re-review documents remain unchanged.

---

## 1. R-01 … R-05 traceability

| ID | Original severity | Re-review concern | Disposition in this addendum | Section |
|---|---|---|---|---|
| R-01 | Medium | Four trusted policies not kind-aware | Corrected design (policy-by-policy); requires owner approval to change users policies | §2 |
| R-02 | Medium | Clinic TTL ≤5 min, not 15 | Corrected with verified TTL table and boundary tests; supersedes prior 15-min references | §3 |
| R-03 | Medium | Readiness gate not mechanical / caller inventory missing | Caller inventory complete; gate design specified; **unresolved infrastructure dependency** | §4 |
| R-04 | Medium | Public cleanup design-only | Full function/application contract specified; still requires implementation authorization | §5 |
| R-05 | Low | Public write allowlist not DB-enforced | Two alternatives with explicit residual risk; owner decision required | §6 |

---

## 2. R-01 — Four existing trusted-context policies

### 2.1 Verified current definitions (facts)

| Policy / table | Current expression (evidence S-07) | Source migration | Identity getter behavior |
|---|---|---|---|
| `users_read_self` / `users` SELECT | `id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL` | `a22g10000001` | `trusted_user_id()` reads ledger `kind='user'` only (`f0a7c3b91e46:254-273`) |
| `users_update_self` / `users` UPDATE | same on `id` | `a22g10000001` | same |
| `session_isolation` / `auth_sessions` ALL | `user_id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL` | `a22g10000001` | same |
| `token_isolation` / `auth_tokens` ALL | same on `user_id` | `a22g10000001` | same |

`begin_clinic_context` (`a20000000001:225-253`) deletes the `kind='user'` row for the backend and inserts a `kind='clinic'` row carrying the same `user_id` and selected `clinic_id`. `trusted_clinic_user_id()` (`b5c100000001:36-53`) returns that user for `kind='clinic'`. Therefore after clinic binding, `trusted_user_id()` is NULL while `TRUSTED_USER() = COALESCE(trusted_user_id(), trusted_clinic_user_id())` remains the authenticated user.

### 2.2 Policy-by-policy authorization rationale (design, not mechanical replacement)

| Policy | Identity need | Correct source | Rationale | SELECT/UPDATE semantics |
|---|---|---|---|---|
| `users_read_self` | authenticated user only (self) | **`TRUSTED_USER()`** | Staff creation at `app/api/v1/clinic.py:263` queries `User` by email after clinic binding; `trusted_user_id()` returns NULL there. Widening to `TRUSTED_USER()` restores the intended self-read in both `kind='user'` and `kind='clinic'` without adding clinic authority. | SELECT unchanged; no clinic predicate |
| `users_update_self` | authenticated user only (self) | **`TRUSTED_USER()`** | Same continuity need for self-profile updates under clinic context; no clinic predicate should be added. | UPDATE unchanged; WITH CHECK must also use `TRUSTED_USER()` |
| `session_isolation` | authentication/session principal only | **keep `trusted_user_id()`** | Legitimate use is proof-bound auth context (`kind='user'`). Runtime has no `auth_sessions` privileges (E-07), so post-binding NULL is not a functional break. Widening to `TRUSTED_USER()` would grant clinic-context access to session rows if any caller ever gained table privileges — privilege expansion. | ALL unchanged |
| `token_isolation` | authentication/session principal only | **keep `trusted_user_id()`** | Same as above; runtime has only SELECT on `auth_tokens`, and no application path queries tokens under clinic context. Widening is unnecessary expansion. | ALL unchanged |

**Design rule:** only the two `users` policies change; the two auth-table policies remain unchanged. This preserves least privilege and fixes the actual break.

### 2.3 Application impact
- `clinic.py:263` (`select(User).where(User.email == email)`) and `catalog.py:252` staff creation paths work after clinic binding.
- `/me` and login/refresh continue to work under `kind='user'`.
- No new clinic-based authorization is introduced on `users` rows.

### 2.4 Migration sequence to preserve authorization
1. Include the two `users` policy rewrites in the same atomic cutover transaction as the 27 O12 policies (M1/M2/M3). In `kind='user'`, `TRUSTED_USER()` and `trusted_user_id()` are identical, so there is no widening at cutover; in `kind='clinic'`, behavior is restored to the pre-a22g GUC-intent.
2. Do **not** change `session_isolation`/`token_isolation`.
3. Add tests 27/28 (§8) before cutover.

### 2.5 Remaining proof needed
Evidence that `users` queries under clinic context return exactly the self row and no cross-user rows; evidence that auth-table policies still deny under clinic context. Owner approval for changing two already-trusted policies.

---

## 3. R-02 — Actual context TTL (verified)

### 3.1 Verified TTL table

| Context kind | Function | Expiry expression | Actual maximum | Source |
|---|---|---|---|---|
| `user` | `begin_request_context` | `now() + interval '15 minutes'` | 15 min | `a20000000001:407-420` |
| `clinic` | `begin_clinic_context` | `LEAST(v_session.expires_at, v_context_expires, now() + interval '5 minutes')` | **≤5 min**, possibly shorter if session/auth context expires sooner | `a20000000001:240-253` |
| `public` | `begin_public_context` | `now() + interval '15 minutes'` | 15 min | `f0a7c3b91e46:211-226` |

TTL is **fixed in migration source**, not configurable via settings. Cleanup (`end_trusted_context`, `end_trusted_public_context`) runs at request exit, normally **before** expiry; TTL is only the fallback when cleanup fails or the cleanup-key cap overflows. Getters use strict `expires_at > now()`, so at exactly `expires_at` the context is invalid and identity becomes NULL (fail closed).

### 3.2 Design corrections
- All references in O12 design/correction docs to a single "15-minute TTL" are superseded: public and user contexts = 15 min; clinic context = **≤5 min**.
- Test thresholds must be kind-specific:
  - clinic: valid at `T+4m50s`, invalid at `T+5m05s`;
  - public/user: valid at `T+14m50s`, invalid at `T+15m05s`.
- Do **not** claim all contexts expire at exactly five minutes; only that five minutes is the hard maximum for clinic contexts.
- Long-running requests beyond a clinic context's expiry fail closed; they must not silently re-establish context without revalidation (pool re-establishment calls `begin_clinic_context`, which rechecks membership and clinic status).

### 3.3 Remaining proof needed
Boundary tests on real PostgreSQL; no implementation change proposed.

---

## 4. R-03 — Mechanical readiness gate and database-caller inventory

### 4.1 Complete database-caller inventory (facts from repository)

| # | Process / entry point | Database role(s) | Accesses RLS-protected relations? | Required trusted context | Readiness evidence | Action before cutover |
|---:|---|---|---|---|---|---|
| 1 | FastAPI app instances (`uvicorn app.main:app`) | runtime (`clinicflow_rls_runtime`), auth, platform, public | Yes | request (`kind='user'`), clinic (`kind='clinic'`) for staff; public for anonymous | register readiness with digest of deployed code | Upgrade all instances; gate blocks cutover otherwise |
| 2 | Public booking v1/v2 routes | runtime via `SessionLocal()` | Yes | `begin_public_context` + cleanup | per-instance public booking smoke test | Upgrade; new public context required |
| 3 | Auth login/refresh/verify/reset paths | auth credential + runtime session | Yes (`users`, sessions via definer) | `begin_request_context` via `establish_response_context` | auth HTTP smoke evidence | Upgrade/verify |
| 4 | Clinic resolution / staff routes | runtime | Yes | `begin_clinic_context` after membership validation | staff route HTTP evidence | Upgrade/verify |
| 5 | Platform console | platform credential | No tenant table grants; definer helpers | `begin_request_context` on platform session | platform smoke test | Upgrade/verify |
| 6 | Tenant worker (`worker.py run_once`) | runtime | Yes | **Currently none** — fails closed | test showing `WorkerContextUnavailable` | Keep disabled or exclude from tenant tables; owner decision F-11 |
| 7 | Auth worker (`worker.py --auth`) | `clinicflow_auth_worker` | RLS-scoped central outbox only | none (RLS predicate) | auth worker smoke | Upgrade/verify; no legacy getter use |
| 8 | Scheduled jobs / reminders | same as worker | Yes | same as worker | same as worker | Covered by worker decision |
| 9 | CLI (`app/cli.py seed` etc.) | migrator/admin (`clinicflow_test_admin` in disposable) | Schema/seed; not tenant request paths | none | migration/seed log | Exclude from tenant operations; run only in maintenance window |
| 10 | `backend/scripts/*`, `backend/_probe_*`, `test_db_connection.py` | admin/runtime | Mixed; dev diagnostics | none | inventory review | Disable or restrict; not part of production caller set |
| 11 | Alembic migrations | migrator | DDL; no tenant request context | none | `alembic current` evidence | Maintenance window only; cutover migration itself |
| 12 | pytest harness (`conftest.py` DSNs) | admin, runtime, platform, auth, auth_worker, public | Yes, by design | test-managed contexts | CI evidence | Keep in disposable DB only; never production |
| 13 | Standalone clinic website (external repo) | none direct; calls public API | Via API only | public context at API | HTTP integration evidence | Confirm it does not pass clinic IDs to API |

### 4.2 Mechanical gate design (design only — infrastructure absent today)

Proposed `app.deployment_readiness` registry (new table requires authorized migration):
- columns: `instance_id uuid PK`, `process_kind text` (`api`, `worker_tenant`, `worker_auth`, `platform`, `cli`, `test_harness`), `db_role text`, `o12_capability_digest text`, `registered_at timestamptz`, `heartbeat_at timestamptz`, `ready boolean`.
- Instances register on startup and heartbeat every ≤30s with a digest of the deployed O12 capability set (public context, identity assertions, cleanup).
- Stale readiness: `now() - heartbeat_at > 60s` → treated as unready; restarts produce a new `instance_id`, so prior readiness cannot carry over.
- Cutover tool (separate deployment job) queries required `process_kind` rows; requires all `api` instances ready plus worker/auth/platform as applicable; if `worker_tenant` is not disabled it must be ready or the gate fails. Any missing/stale/unready row exits non-zero and cutover does not start.
- The cutover tool itself is the enforcing process; it refuses to run migrations unless gate passes. Evidence: gate output artifact archived with hashes.
- Rollback: gate also required for rollback; DB rollback first, then application rollback.

### 4.3 Missing infrastructure (R-03 remains partially unresolved)
The repository has **no** readiness registry, deployment orchestration metadata, or cutover enforcement tool. The design above is precise but not implementable without new infrastructure (table + registration code + deployment job). Therefore R-03 is **PARTIALLY RESOLVED**: inventory complete, gate specified, but no existing mechanism makes cutover impossible today. Owner must authorize building the gate before implementation.

---

## 5. R-04 — Public-context cleanup function contract

### 5.1 Proposed function (design only; do not implement under this task)

```sql
app.end_public_contexts(
    p_nonces text[],
    p_backend_pids integer[] DEFAULT NULL
) RETURNS integer
```
- **Owner:** `clinicflow_definer` (`NOLOGIN`, `BYPASSRLS`); migration must set owner explicitly.
- **Security mode:** `SECURITY DEFINER`, `SET search_path = pg_catalog, public` (no `app_private` needed for DELETE; owner privileges apply).
- **Grants:** `REVOKE ALL ... FROM PUBLIC`; `GRANT EXECUTE ... TO clinicflow_rls_runtime` only. No grant to auth/platform/public role.
- **Input validation:** `p_nonces IS NOT NULL`, `1 <= cardinality <= 64`, each nonce `^[A-Za-z0-9_-]{16,64}$`, `p_backend_pids` cardinality equals nonces when provided.
- **Backend/request binding:** DELETE predicate `kind='public' AND nonce = ANY(p_nonces) AND (p_backend_pids IS NULL OR backend_pid = ANY(p_backend_pids))`. Binds by server-generated nonce and PostgreSQL backend PID; no client input.
- **Request identifier:** public contexts have `session_id=NULL`; nonce is the sole request identifier. Nonces are CSPRNG-generated in-process by `secrets.token_urlsafe(16)` and never accepted from HTTP headers/cookies/body.
- **Concurrent cleanup:** kind + nonce + pid scoping means one request cannot delete another's row even if two public requests share a backend; `backend_start` is not needed because nonce is unique per establishment.
- **Idempotency:** repeated calls return 0; no error.
- **Normal completion:** `finally` in `create_request_session` / anonymous dependency: rollback request transaction, then call cleanup on independent autocommit connection.
- **Exceptions/cancellation:** same `finally`; failure retained as retryable pending record with sanitized logging (no nonce/PID values).
- **Connection-pool reuse:** `RLSSession.after_begin` re-establishes public context on a new backend via `begin_public_context(cached_clinic_id, new_nonce)` (which revalidates clinic active) and records a new cleanup identity; old nonces remain in the tracking set.
- **TTL fallback:** public rows expire at 15 min (`f0a7c3b91e46`); if cleanup never succeeds, TTL removes them; this is logged, never silently claimed as cleanup.
- **Application integration points:** new `TRUSTED_PUBLIC_CONTEXT_KEY` in `session.info`; `set_trusted_public_context()` after successful `begin_public_context`; `end_trusted_public_context()` in every anonymous request teardown; cleanup tracking via `record_cleanup_identity` equivalent.
- **Interaction with ledger:** table PK `(backend_pid, backend_start, nonce)`; function cannot delete `kind='user'`/`kind='clinic'` rows; compatible with `end_request_contexts` which requires non-NULL session_id.

### 5.2 Remaining proof needed
Function body/grants evidence after authorized implementation; tests 20/21/29/30 (§8). R-04 remains design-only and requires owner authorization.

---

## 6. R-05 — Public write-table enforcement

### 6.1 Verified public booking writes (facts)

| Table | Public operation | Role | Context | RLS policy | DB restricts to public? |
|---|---|---|---|---|---|
| `patients` | INSERT / SELECT by phone/email | runtime | `kind='public'` | `patient_isolation` (`trusted_clinic_id()`) | **No** — any clinic-context kind can write |
| `appointments` | INSERT / SELECT | runtime | public | `appointment_isolation` | No |
| `appointment_status_history` | INSERT | runtime | public | `history_isolation` | No |
| `invoices` | INSERT / SELECT | runtime | public | `invoice_isolation` | No |
| `invoice_items` | INSERT | runtime | public | `invoice_item_isolation` | No |
| `clinic_counters` | INSERT/UPDATE upsert via `next_reference` | runtime | public | `counter_isolation` | No |
| `notification_outbox` | INSERT (`confirm_booking_messages`) | runtime | public | `outbox_isolation` | No |
| `audit_logs` | INSERT (`write_audit`) | runtime | public | `audit_isolation` | No |
| `idempotency_keys` | INSERT / SELECT / conflict replay | runtime | public | `idempotency_scope` | No |
| `notifications` | conditional INSERT when patient has `user_id` | runtime | public | `notification_isolation` | No |

Denied-by-application tests (§8 test 26): `clinic_settings`, `clinics`, `users`, `clinic_memberships`, `doctors`, `services`, `payments`, `refunds`, `queue_entries`, `schedule_exceptions`, `availability_impacts`, `auth_sessions`, `auth_tokens`.

### 6.2 Alternatives

**Alternative A — Database-enforced public write restrictions (recommended for production).**
- Add definer getter `app.trusted_public_clinic_id()` returning `clinic_id` only for `kind='public'` with backend binding/expiry.
- Split policies so public-facing tables use a predicate that permits `trusted_public_clinic_id()` only where needed, and staff-only tables add `AND app.trusted_context_kind() <> 'public'`.
- Requires new function + policy migration + owner approval; increases migration complexity but makes application bypass impossible at DB layer.

**Alternative B — Application-only allowlist with residual risk.**
- Keep current policies; restrict service code to the allowlist and run negative tests.
- **Residual risk:** any code path, script, SQL console or compromised runtime credential holding a public context can write any clinic-scoped table whose policy is `ALL`; application allowlisting is not database authorization.
- Requires explicit owner risk acceptance and documented compensating controls (code review gate, CI grep for direct writes, monitoring).

### 6.3 Owner decision
Choose A or B before implementation authorization. If B, sign a scoped risk acceptance with compensating controls and review date. R-05 remains **PARTIALLY RESOLVED** pending that decision.

---

## 7. Updated identity-source and policy matrix

| Context | `trusted_user_id()` | `trusted_clinic_user_id()` | `TRUSTED_USER()` | `trusted_clinic_id()` | `trusted_staff_clinic_id()` | `trusted_context_kind()` | TTL |
|---|---|---|---|---|---|---|---|
| user | user | NULL | user | NULL | NULL | `user` | 15 min |
| clinic | NULL | user | user | clinic | clinic | `clinic` | ≤5 min |
| public | NULL | NULL | NULL | clinic | NULL | `public` | 15 min |
| platform | user | NULL | user | NULL | NULL | `user` | 15 min |
| worker | NULL | NULL | NULL | NULL | NULL | NULL | n/a |

Policy sources: 27 O12 policies per correction §10, with `TRUSTED_USER()` for user branches; two `users` policies updated per §2; four auth/public unaffected as specified.

---

## 8. Updated PostgreSQL RLS acceptance scenarios (additions to the 26)

| # | Scenario | Setup / actor | Operation | Expected result | Real PG |
|---:|---|---|---|---|---|
| 27 | R-01 users continuity | staff with clinic context | query `users` by email | self row visible; no other users | Yes |
| 28 | R-01 auth policies under clinic | same | query `auth_sessions`/`auth_tokens` | denied (0 rows / 42501) | Yes |
| 29 | R-02 clinic TTL boundary | clinic context at T+4m50s then T+5m05s | tenant query | valid then denied | Yes |
| 30 | R-02 public TTL boundary | public context at T+14m50s then T+15m05s | booking read | valid then denied | Yes |
| 31 | R-03 gate negative | one API instance unready | attempt cutover | cutover refuses, no DB change | N/A (deployment tool) |
| 32 | R-04 public cleanup isolation | two public requests, nonces A/B | cleanup A | B row remains; user/clinic rows unaffected | Yes |
| 33 | R-05 public bypass attempt | public context | INSERT into `clinic_settings` | denied by chosen enforcement (A or B test) | Yes |
| 34 | R-01 `users_update_self` | staff after binding | update own row via policy | succeeds; no cross-user update | Yes |

All scenarios continue to require real PostgreSQL RLS, no mocks.

---

## 9. Remaining technical uncertainties

1. R-03 infrastructure absent (registry, heartbeats, enforcement tool) — design specified, not built.
2. R-04 function/application code not implemented; contract only.
3. R-05 enforcement alternative not chosen.
4. F-06/D4 membership admin semantics and suspended-clinic behavior unresolved.
5. F-11 worker boundary (disabled vs designed trusted context) unresolved.
6. F-09 rollback acceptance not signed.
7. ANCHOR-1–7 / G2 evidence scope unchanged.
8. Whether any external process beyond the inventoried 13 callers exists in deployment (must be confirmed by owner operations team).

---

## 10. Explicit owner decisions required

- Approve the two `users` policy changes (R-01) or accept the clinic-context staff-lookup failure.
- Approve correction of TTL references and boundary tests (R-02) — factual, but requires design sign-off.
- Authorize building the readiness registry and cutover enforcement tool (R-03).
- Authorize `end_public_contexts` function and application public-context lifecycle code (R-04).
- Choose R-05 Alternative A (DB-enforced) or B (application-only with risk acceptance).
- Resolve D4, F-11 worker boundary, and F-09 rollback acceptance.
- D3 final O12 implementation authorization after focused re-review.

---

## 11. Statement of no implementation

No application or test code, migration, schema, role, grant, privilege, policy or function change was made. No DDL/DML was executed. No production database was accessed. No original O12 design, review, correction or re-review document was modified. O12 remains **unresolved**; G2 remains **open**; implementation remains **unauthorized**. This addendum is suitable for a focused independent re-review only.
