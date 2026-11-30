# CF-SEC-1-C — O12 Stage-1 Focused Independent Re-Review

**Date:** 2026-11-25
**Review target:** `docs/security/CF_SEC_1_C_O12_STAGE1_REREVIEW_ADDENDUM.md` and the complete O12 Stage-1 document chain.
**Posture:** strictly read-only. No code, test, migration, schema, role, grant, privilege, policy, function or database change was made. No existing O12 document was modified.

## 1. Executive verdict

**NEEDS CORRECTIONS.**

R-01 and R-02 are largely correct and evidence-backed. R-04 is a sound contract with two low/medium precision gaps. R-03 is correctly classified as an unresolved infrastructure dependency, not a defect in the proposed design. R-05 contains a material design ambiguity in Alternative A that would break non-public callers if implemented literally, and the addendum understates the number of application paths affected by the `users_read_self` limitation.

These are remediable issues; no fundamental architectural flaw was found. The design is not yet ready for owner implementation-authorization review until the corrections in §6 are made.

---

## 2. R-01 … R-05 dispositions

| ID | Original severity | Disposition | Assessment |
|---|---|---|---|
| R-01 | Medium | **PARTIALLY CORRECTED — additional affected paths found** | Rationale for changing only `users_read_self`/`users_update_self` and retaining `trusted_user_id()` on session/token policies is sound. But `TRUSTED_USER()` only exposes the **caller's own** user id; several application paths query other users under clinic context and remain broken. See finding N-01. |
| R-02 | Medium | **RESOLVED** | TTL values verified from migrations; boundary tests corrected. Minor note: actual clinic TTL may be shorter than 5 min; addendum correctly says ≤5. |
| R-03 | Medium | **CORRECTLY CLASSIFIED AS UNRESOLVED INFRASTRUCTURE** | 13-caller inventory is mostly complete; gate design is valid but not implementable today. Unregistered-caller detection needs an authoritative topology manifest — see N-02. |
| R-04 | Medium | **PARTIALLY CORRECTED** | Contract is sound; two precision gaps: no `backend_start` in cleanup predicate, and no handling if tracking fails after `begin_public_context` succeeds — see N-03. |
| R-05 | Low | **NEEDS CORRECTION** | Alternative A as worded would deny staff access to public-allowed tables; see N-04. Alternative B residual risk is adequately stated. Owner decision still required. |

---

## 3. Evidence inspected and exact source references

- `a22g10000001` — four trusted policies; expressions confirmed in evidence S-07.
- `a20000000001:155-253,407-420` — `begin_clinic_context` and `begin_request_context` TTLs.
- `f0a7c3b91e46:54-79,211-226,254-273` — ledger schema, public context, `trusted_user_id`.
- `b5c100000001:36-53` — `trusted_clinic_user_id`.
- `a23b00000001:38-95` — `end_request_contexts`.
- `app/api/v1/clinic.py:252-270` and `app/api/v1/catalog.py:248-265` — staff/doctor creation queries `select(User)` by email.
- `app/services/billing.py:80-92,580-592` — payment actor name lookups by arbitrary user ids.
- `app/api/deps.py:82-166,169-258,283-299` — request/platform/clinic context paths.
- `app/worker.py:31-56,94-111` — worker fail-closed and auth worker.
- `backend/tests/conftest.py`, `app/cli.py`, `backend/scripts` listing — caller inventory.
- Evidence S-03/S-06/S-07/S-15 and prior O12 reports.

---

## 4. R-01 — detailed verification

### 4.1 Verified facts
- `users_read_self` / `users_update_self`: `id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL` (S-07, `a22g`).
- `session_isolation` / `token_isolation`: `user_id = app.trusted_user_id() AND ...` (S-07, `a22g`).
- `trusted_user_id()` is `kind='user'` only; `begin_clinic_context` replaces the row with `kind='clinic'`, carrying the same `user_id`.
- `TRUSTED_USER()` therefore restores identity for user/clinic kinds; public/platform kinds remain distinct.

### 4.2 Correct parts
- Session/token policies must retain `trusted_user_id()`: their legitimate context is auth-only and runtime lacks auth-table write privileges (E-07); widening would be privilege expansion.
- Two `users` policies changing to `TRUSTED_USER()` preserves SELECT/UPDATE self semantics in `kind='user'` and restores self access in `kind='clinic'`.

### 4.3 New finding N-01 (Medium) — additional affected paths
The addendum states staff creation (`clinic.py:263`) is the affected path. Verification found more:
- `catalog.py:252` (create doctor) also queries `User` by email under clinic context.
- `billing.py:86` and `billing.py:585` query `User.full_name` for arbitrary actor ids under clinic context.
`users_read_self` permits only the caller's own row. Changing it to `TRUSTED_USER()` still returns only the caller's row; these lookups of **other** users will still return no rows. This is a pre-existing limitation but the addendum's claim that R-01 is fully corrected for "other application paths" is incomplete.
**Required correction:** either add a definer-based user lookup for admin/billing paths, or explicitly mark those paths as broken/deferred with an owner decision and tests. Do not silently accept.

### 4.4 Least privilege
The two proposed policy changes do not add clinic authority; they preserve self-only semantics across kinds. No least-privilege defect found in the change itself.

---

## 5. R-02 — TTL verification
- User context: `now() + 15 minutes` (`a20000000001`).
- Public context: `now() + 15 minutes` (`f0a7c3b91e46`).
- Clinic context: `LEAST(v_session.expires_at, v_context_expires, now() + interval '5 minutes')` (`a20000000001:240-253`) → ≤5 minutes.
- Getters use `expires_at > now()`; at exactly `expires_at`, identity is NULL (fail closed). Cleanup runs at request exit, before expiry in normal cases; TTL is fallback only.
- Boundary tests 29/30 in the addendum correctly use `T+4m50s`/`T+5m05s` and `T+14m50s`/`T+15m05s`, and explicitly avoid claiming exactly 5 minutes.
**Disposition: RESOLVED.** Add one test for the case where `auth_session_context.expires_at` is shorter than 5 minutes (clinic TTL shrinks accordingly).

---

## 6. R-03 — Readiness gate verification

### 6.1 Inventory challenge
The 13-caller inventory covers API, public routes, auth, clinic resolution, platform, tenant worker, auth worker, scheduled jobs, CLI, scripts/probes, Alembic, pytest and external website. Missing or under-specified:
- `app/tasks/email.py` and any direct service-level DB sessions (covered implicitly by worker/API but not enumerated).
- Any deployment-specific process using `clinicflow_public` role outside the API (unknown from repo).
- Unregistered callers: the gate queries a registry; a process that never registers is invisible unless the expected set is defined by an authoritative deployment manifest. The addendum says "any missing/stale/unready row" but does not define how the expected set is sourced.

### 6.2 Gate design assessment
- Registry identity/heartbeat/restart invalidation semantics are valid.
- Stale >60s and new instance_id on restart are safe defaults.
- Database role mapping in the inventory is reasonable.
- Alembic/pytest/scripts/external website classifications are correct (excluded or maintenance-only).
- The cutover tool can refuse execution **if** the expected caller set and registry are implemented; neither exists today.

### 6.3 New finding N-02 (Medium) — topology manifest required
Add an authoritative deployment manifest listing every required caller identity and role; the cutover tool must compare registry entries against the manifest and fail if any required caller is absent, stale or unready. Without this, the gate cannot detect unregistered callers. Keep R-03 unresolved until the registry, heartbeat code, manifest and enforcement tool are authorized and implemented.

---

## 7. R-04 — Public cleanup contract verification

Verified: owner `clinicflow_definer`, SECURITY DEFINER, fixed search_path, runtime-only grants, nonce validation, idempotency, kind='public' isolation, exception/finally cleanup, pool re-establishment, TTL fallback. Sound overall.

### 7.1 New finding N-03 (Low) — precision gaps
- Cleanup predicate uses nonce+pid but not `backend_start`. Nonce randomness makes collision negligible, but adding `backend_start` (as the ledger PK uses it) removes any PID-reuse edge case.
- If `begin_public_context` succeeds but the application fails before `set_trusted_public_context` records the nonce, the row is untracked until TTL. Design must state this explicitly and treat it as bounded-TTL fallback, not silent success.

Neither gap is an authorization bypass. Disposition: **PARTIALLY CORRECTED**, awaiting these specifications and implementation authorization.

---

## 8. R-05 — Public write restrictions

### 8.1 Alternative A verification
`trusted_public_clinic_id()` must return clinic id only for `kind='public'`. The addendum proposes "public-facing tables use a predicate that permits `trusted_public_clinic_id()` only where needed, and staff-only tables add `AND kind <> 'public'`."
**New finding N-04 (Medium):** implemented literally, public-facing tables would be accessible **only** to public contexts and staff would lose access to `patients`, `appointments`, `invoices`, `notification_outbox`, etc. Correct design must use a union predicate for public-allowed tables:
```
(clinic_id = trusted_clinic_id() AND trusted_context_kind() <> 'public')
OR (clinic_id = trusted_public_clinic_id())
```
with fail-closed NULL guards; staff-only tables add `AND trusted_context_kind() <> 'public'`. This covers all ten allowlisted tables and preserves non-public operations. Direct runtime access with a user/clinic context is handled by the kind guard; public context is handled by the public-only getter.

### 8.2 Alternative B
Application-only allowlist is not database authorization. Residual risk (any runtime SQL with public context can write any clinic-scoped ALL table) is correctly described. Compensating controls required: CI grep for direct writes, code-owner review, monitoring, and signed risk acceptance.

### 8.3 Technical recommendation
Prefer Alternative A for production; it closes the DB-level bypass. Owner decision required; this review does not select it.

---

## 9. Full-design consistency assessment

- Original F-01…F-14 remain represented across the chain; no silent alteration found.
- 27-policy mapping remains consistent; the two additional `users` policy changes are additive and do not conflict.
- Identity semantics are consistent: `TRUSTED_USER()` for user/clinic; `trusted_user_id()` for auth-only; `trusted_clinic_id()` for clinic/public; no worker identity.
- Public write allowlist and cleanup contract are consistent with the ledger schema.
- 34 scenarios cover most combined behavior; gaps: N-01 paths, shortened clinic TTL, unregistered caller, Alternative A union predicate, backend_start precision.
- Migration/rollback sequence remains safe and atomic; no undocumented intermediate authorization state found.
- R-05 Alternative A ambiguity and R-01 path understatement are the only new contradictions.

---

## 10. Acceptance-test adequacy

Adequate for F-01/F-02 core, TTL boundaries, forged/expired/cross-backend contexts, pool reuse, worker denial, and rollback. Insufficient without additions:
- staff/doctor creation and billing actor lookup after clinic binding (N-01);
- shortened clinic TTL when auth context expires earlier (R-02);
- unregistered-caller gate failure (N-02);
- Alternative A union predicate for public-allowed tables (N-04);
- `backend_start` and untracked-nonce TTL fallback (N-03).

---

## 11. Remaining technical blockers

1. N-01 — other-user lookup paths not solved by `TRUSTED_USER()` alone.
2. N-02 — topology manifest + registry + enforcement tool absent.
3. N-03 — cleanup precision gaps.
4. N-04 — Alternative A union predicate ambiguity.
5. R-05 owner choice A/B.
6. D4, F-11, F-09, ANCHOR-1–7, D3 pending.

---

## 12. Owner decisions (separate from technical defects)

- **R-01:** authorize the two `users` policy changes, and decide remediation for N-01 paths.
- **R-03:** authorize readiness registry, heartbeat code, manifest and cutover enforcement tool.
- **R-04:** authorize `end_public_contexts` function and application lifecycle changes.
- **R-05:** select Alternative A (DB-enforced) or B (application-only with risk acceptance).
- **D4:** `is_active_clinic_admin` disposition / suspended-clinic membership behavior.
- **F-11:** worker boundary (disabled with evidence vs designed trusted context).
- **F-09:** rollback acceptance.
- **ANCHOR-1–7 and G2 evidence scope.**
- **D3:** final O12 implementation authorization after corrections.

Prior evidence-exercise authorization is **not** implementation authorization.

---

## 13. Recommended next step

Produce a short final addendum correcting N-01 through N-04, then return for a final focused re-review. Do not authorize implementation before that review and explicit owner approval.

---

## 14. Statement of no implementation

This re-review was read-only. No code, test, database, security configuration, role, grant, privilege, policy or function change occurred. No existing design or review document was modified. O12 remains **unresolved**, G2 remains **open**, and implementation remains **unauthorized**.
