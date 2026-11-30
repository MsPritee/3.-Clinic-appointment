# CF-SEC-1-C — O12 Stage-1 Final Correction Addendum

**Date:** 2026-11-25
**Status:** FINAL DESIGN CORRECTIONS FOR INDEPENDENT VALIDATION. NOT IMPLEMENTATION AUTHORIZATION.
**Addresses:** focused re-review findings **N-01 … N-04** in `CF_SEC_1_C_O12_STAGE1_FOCUSED_REREVIEW.md`.
**Boundary:** read-only investigation and design documentation. No application/test code, migration, schema, role, grant, privilege, policy, function or database security change was made. No production database was accessed. Earlier O12 design/review documents remain unchanged.

---

## 1. N-01 … N-04 traceability

| ID | Prior severity | Finding | Disposition | Section |
|---|---|---|---|---|
| N-01 | Medium | Other-user lookups broken under clinic context | Corrected design — two narrow definer helpers; one owner decision on global email lookup | §2 |
| N-02 | Medium | No authoritative deployment caller manifest | Corrected design — manifest/gate architecture; infrastructure absent → implementation prerequisite | §3 |
| N-03 | Low | Public cleanup lacks backend_start/untracked-nonce handling | Corrected contract — establishment-bound keys, TTL fallback | §4 |
| N-04 | Medium | Alternative A may deny staff operations | Corrected — union predicates per table, staff/public separation proved | §5 |

---

## 2. N-01 — Other-user lookups under clinic context

### 2.1 Verified application queries

| Location | Query | Target user | Business authorization | Current failure |
|---|---|---|---|---|
| `app/api/v1/catalog.py:252` (`create_doctor`) | `select(User).where(User.email == email)` in `User` | Existing global user with matching email, to attach a doctor membership | Caller is active clinic admin for context clinic (`admin_only_rls`) | `users_read_self` permits only self row; after clinic binding `trusted_user_id()` is NULL; lookup returns no row |
| `app/api/v1/clinic.py:263` (`create_staff`) | same | Existing global user to attach staff membership | active clinic admin | same |
| `app/services/billing.py:86` (`_payment_actor_names`) | `select(User.id, User.full_name).where(User.id.in_(ids))` | Payment recording actors for an invoice in the clinic | Billing routes allow clinic_admin/receptionist; actors belong to the same clinic | `users_read_self` blocks other users' rows |
| `app/services/billing.py:585` (`_payment_actor_names_for_ids`) | same from payment list ids | Payment actors in clinic | same | same |

`TRUSTED_USER()` (self-only) does not solve these lookups: it returns exactly one identity — the caller. Broadening it to arbitrary identities is explicitly rejected.

### 2.2 Narrow safe solution — proposed definer functions (design only)

**Function A — staff onboarding lookup**
```sql
app.lookup_user_for_clinic_staff(
    p_clinic_id uuid,
    p_email text
) RETURNS uuid
```
- **Owner:** `clinicflow_definer`; **SECURITY DEFINER**; `SET search_path = pg_catalog, public`.
- **Grants:** `REVOKE ALL ... FROM PUBLIC`; `GRANT EXECUTE ... TO clinicflow_rls_runtime` only.
- **Validation:** email trimmed/lowercased, length ≤254, basic email regex; `p_clinic_id` non-null.
- **Context requirements:** trusted `kind='clinic'` row on this backend; `p_clinic_id = app.trusted_staff_clinic_id()` (prevents passing another clinic); `app.is_active_clinic_admin_for_clinic_context(p_clinic_id)` must be true; user active (`users.is_active`).
- **Target authorization:** return id only if the target user either (a) already has a membership row in `p_clinic_id` (any status), or (b) — **owner decision O-N01** — is an eligible global account for staff onboarding by email. Return NULL otherwise; no exception detail that reveals existence.
- **Returned fields:** `id` only. No email, full_name, phone, password_hash or membership list.
- **Tenant boundary:** definer BYPASSRLS confined to a boolean/id lookup with clinic binding; no raw user row returned.
- **Negative tests:** cross-clinic `p_clinic_id`, non-admin caller, malformed email, unknown email, inactive target, missing context, public context, `kind='user'` (no clinic) context.

**Function B — clinic payment actor display names**
```sql
app.lookup_clinic_user_names(
    p_clinic_id uuid,
    p_user_ids uuid[]
) RETURNS TABLE(id uuid, full_name text)
```
- **Owner/security/search_path/grants:** same as Function A.
- **Validation:** `p_user_ids` non-null, cardinality 1–100, no NULL elements; clinic non-null.
- **Context requirements:** `p_clinic_id = app.trusted_staff_clinic_id()`; caller must have active membership in `p_clinic_id` with role in (`clinic_admin`, `receptionist`) — matching billing role gates; b5 clinic-bound helper pattern.
- **Target authorization:** only users with a `clinic_memberships` row for `p_clinic_id` are returned; this prevents arbitrary user-directory disclosure across tenants.
- **Returned fields:** `id`, `full_name` only.
- **Negative tests:** foreign-clinic target user, doctor/patient role caller, public context, empty/oversized id array, malformed uuid, missing context.

**Important additional issue (not solved by these helpers):** staff creation of a *new* User row (`db.add(User(...))` at `clinic.py:270`, `catalog.py:259`) has no `users` INSERT policy in E-03; it is already denied by RLS. A complete fix requires an authorized definer registration path for admin-created users. This is recorded as an unresolved technical prerequisite (§7) and requires owner decision; it is not silently assumed away.

---

## 3. N-02 — Authoritative deployment manifest and readiness gate

### 3.1 Authoritative source (proposed; does not exist today)
`deploy/o12_caller_manifest.yaml` in the repository, version-controlled and required for cutover. Each entry records:
- `caller_id` (stable process identity), `process_kind` (`api`, `worker_tenant`, `worker_auth`, `platform`, `cli`, `script`, `alembic`, `pytest`, `external_site`), `database_role`, `db_access` (`tenant` / `auth_only` / `platform` / `schema` / `none`), `required_context` (`request`, `clinic`, `public`, `none`, `excluded`), `context_contract_version`, `owner_team`.
- Manifest changes require CI review + two-person owner/ops approval; unsigned changes are rejected.

### 3.2 Discovery and registration (proposed)
- Every API instance registers on startup with `caller_id`, `instance_id` (uuid), `code_digest`, `context_contract_version`, `db_role`, `application_name`, `registered_at`, `heartbeat_at`.
- Scheduled/one-shot processes (worker ticks, CLI, Alembic, pytest harness) register at invocation with a short-lived registration row and deregister on exit.
- External website integration is recorded with `db_access: none` and evidence of HTTP-only calls; it is explicitly excluded from DB caller enforcement.
- Discovery of unknown callers: all connections must set `application_name` to a manifest `caller_id`; the cutover tool samples `pg_stat_activity` and flags any application_name/role pair not in the manifest. Without distinct roles or enforced application_name, unknown-caller detection is limited — stated as prerequisite infrastructure.

### 3.3 Reconciliation and fail-closed conditions
The cutover tool compares manifest expectations with live registration rows and `pg_stat_activity`:
- expected caller absent or unverified → block;
- unknown caller detected → block;
- heartbeat older than 60s → stale → block;
- restart produces new `instance_id`; old registration becomes stale → block until new registration;
- `context_contract_version` below required → block;
- manifest/live disagreement → block.
Tool exits non-zero and no migration runs on any failure. Rollback uses the same gate before DB rollback; DB rollback precedes app rollback.

### 3.4 Existing vs proposed
**Existing:** none. No registry table, no manifest, no heartbeat code, no cutover enforcement tool, no enforced `application_name`. **Proposed:** all of §3.1–3.3. N-02 remains an **implementation prerequisite**, not a resolved control; the design is valid but cannot currently make cutover impossible.

---

## 4. N-03 — Corrected public-context cleanup contract

### 4.1 Function contract (design only)
`app.end_public_contexts(p_nonces text[], p_backend_pids integer[], p_backend_starts timestamptz[]) RETURNS integer`
- **Owner:** `clinicflow_definer`; **SECURITY DEFINER**; `SET search_path = pg_catalog, public`.
- **Grants:** PUBLIC revoked; `GRANT EXECUTE TO clinicflow_rls_runtime` only.
- **Validation:** arrays non-null, equal cardinality 1–64, nonce regex `^[A-Za-z0-9_-]{16,64}$`, pids >0, backend_starts non-null.

### 4.2 Binding semantics (precise)
- The ledger primary key is `(backend_pid, backend_start, nonce)` (`f0a7c3b91e46:54-70`). Therefore the delete predicate must use **all three**, not PID or nonce alone:
```
DELETE FROM app_private.request_context rc
 WHERE rc.kind = 'public'
   AND rc.nonce = ANY(p_nonces)
   AND rc.backend_pid = ANY(p_backend_pids)
   AND rc.backend_start = ANY(p_backend_starts)
```
- `backend_start` is obtained at **context establishment** via `pg_catalog.pg_postmaster_start_time()` inside `begin_public_context` and recorded in `session.info` together with `pg_backend_pid()` and nonce. Cleanup passes the recorded values. Using the cleanup connection's *current* backend identity would fail when cleanup runs on a different pooled connection; the design therefore binds to the establishing identity captured in session state, which is what the ledger row actually stores.
- A nonce generated on backend X cannot delete a row on backend Y because the `(pid, backend_start, nonce)` tuple differs.
- Concurrent cleanup: two requests on the same backend have distinct nonces; each delete matches only its own tuple. Idempotent: second call returns 0.

### 4.3 Lifecycle, pooling, exceptions, TTL
- Normal: `finally` in anonymous request dependency rolls back request transaction, then calls cleanup on an independent autocommit connection.
- Exception/cancellation: same `finally`; failures retained as retryable pending record with sanitized logging (no nonce/PID values); original request outcome never masked.
- Pool reuse: `RLSSession.after_begin` re-establishes public context on a new backend via `begin_public_context(cached_clinic_id, new_nonce)`, records a new `(pid, backend_start, nonce)` key; old keys remain tracked until cleanup.
- Untracked nonce: if begin succeeds but tracking fails, row has no cleanup key; it expires at 15 min (`f0a7c3b91e46`) via `request_context_expiry_idx`; sanitized warning emitted. TTL fallback is logged, never claimed as successful cleanup.
- No broad deletion by PID alone or nonce alone; no cross-kind deletion (`kind='public'`).

---

## 5. N-04 — Staff/public policy union (Alternative A correction)

### 5.1 Trusted public getter (proposed)
`app.trusted_public_clinic_id()` — definer-owned, SECURITY DEFINER, pinned search_path, reads `app_private.request_context` with `kind='public'`, backend-bound, `expires_at > now()`, returns `clinic_id`. Grants: runtime only; PUBLIC revoked.

### 5.2 Per-table union matrix

Common expressions:
- `STAFF(c) := c = app.trusted_clinic_id() AND c IS NOT NULL AND app.trusted_context_kind() <> 'public'`
- `PUBLIC(c) := c = app.trusted_public_clinic_id() AND c IS NOT NULL`
- `UNION(c) := STAFF(c) OR PUBLIC(c)`

| Table | Existing policy | Proposed staff predicate | Proposed public predicate | Combined | WITH CHECK |
|---|---|---|---|---|---|
| `patients` | `patient_isolation` clinic | `STAFF(clinic_id)` | `PUBLIC(clinic_id)` | `UNION` | same |
| `appointments` | `appointment_isolation` | `STAFF(clinic_id)` | `PUBLIC(clinic_id)` | `UNION` | same |
| `appointment_status_history` | `history_isolation` | `STAFF(clinic_id)` | `PUBLIC(clinic_id)` | `UNION` | same |
| `invoices` | `invoice_isolation` | `STAFF(clinic_id)` | `PUBLIC(clinic_id)` | `UNION` | same |
| `invoice_items` | `invoice_item_isolation` | `STAFF(clinic_id)` | `PUBLIC(clinic_id)` | `UNION` | same |
| `clinic_counters` | `counter_isolation` | `STAFF(clinic_id)` | `PUBLIC(clinic_id)` | `UNION` | same (upsert) |
| `notification_outbox` | `outbox_isolation` | `STAFF(clinic_id)` | `PUBLIC(clinic_id)` | `UNION` | same; worker policies unchanged |
| `audit_logs` | `audit_isolation` | `STAFF(clinic_id)` | `PUBLIC(clinic_id)` | `UNION` | same |
| `idempotency_keys` | `idempotency_scope` | staff user/clinic/global with kind guard | public clinic scope only (`'clinic:'||trusted_public_clinic_id()`) | staff union public; global preserved for staff | same |
| `notifications` | `notification_isolation` | staff user/clinic with kind guard | public clinic branch only (no user branch) | `UNION`; add NOT NULL guards in USING and WITH CHECK | same |

### 5.3 Proof of separation
- Public callers (kind='public') have `trusted_clinic_id()` non-null but `trusted_context_kind()='public'`, so `STAFF` is false; only `PUBLIC` matches. They receive no staff role authority and no user identity.
- Staff callers (kind='clinic' or 'user') have `trusted_public_clinic_id()` NULL, so `PUBLIC` is false; `STAFF` preserves existing behavior. No legitimate staff access is denied by the union.
- Clinic-context callers cannot bypass public restrictions: they are staff, not public; their allowed operations are the existing tenant operations, unchanged.
- Cross-clinic writes denied: both getters are backend-bound and return only the bound clinic; passing arbitrary clinic ids does not affect them.
- Anonymous/missing context: both getters NULL → deny.
- `trusted_context_kind()` already has explicit grants (including public role in `f0a7c3b91e46`), so kind checks are available to runtime policy evaluation.

### 5.4 Alternative B (retained, not selected)
Application-only allowlist with residual risk: any runtime SQL holding a public context can write any clinic-scoped `ALL` table. Compensating controls: CI grep for direct writes, code-owner review, monitoring, signed risk acceptance. Owner decision required; this addendum does not choose.

---

## 6. New and updated PostgreSQL RLS acceptance tests

| # | Scenario | Expected result | Real PG |
|---:|---|---|---|
| 35 | Staff create doctor (`catalog.py:252`) after clinic binding via Function A | existing user id returned; membership created | Yes |
| 36 | Staff create staff (`clinic.py:263`) via Function A | same | Yes |
| 37 | Billing actor names via Function B | only same-clinic actor names returned | Yes |
| 38 | Function A cross-clinic id | NULL / 42501 | Yes |
| 39 | Function B foreign-clinic target | no rows | Yes |
| 40 | Manifest gate: unready instance | cutover blocked, no DB change | deployment tool |
| 41 | Manifest gate: unknown application_name | cutover blocked | deployment tool |
| 42 | Public cleanup with `(pid, backend_start, nonce)` | own row removed; other request rows remain | Yes |
| 43 | Untracked public nonce | row expires at 15m; sanitized warning | Yes |
| 44 | Union policy staff path on all 10 tables | staff operations succeed | Yes |
| 45 | Union policy public path on all 10 tables | allowed writes succeed only for resolved clinic | Yes |
| 46 | Union policy public on staff-only table | denied | Yes |
| 47 | Union policy cross-clinic write | denied | Yes |
| 48 | Union policy missing context | denied | Yes |

Existing scenarios 1–34 remain valid; scenario 33 must be updated to use the union predicate outcome under the selected alternative.

---

## 7. Remaining assumptions, technical uncertainties and owner decisions

**Verified facts vs proposals:** all application query locations, policy definitions, ledger schema and TTL expressions are verified facts; functions, manifest, registry, union policies and gate are proposals only.

**Remaining technical uncertainties:**
- Admin-created User INSERT path has no `users` INSERT policy (E-03); new-user staff onboarding is already broken and needs an authorized definer registration path.
- `application_name`-based unknown-caller detection requires deployment-wide enforcement; absent today.
- Function B role check depends on billing role gates (`clinic_admin`, `receptionist`) being authoritative.
- Whether global email lookup for staff onboarding (Function A option b) is acceptable.

**Owner decisions required:**
- **N-01:** approve `lookup_user_for_clinic_staff` / `lookup_clinic_user_names`; decide global-email lookup eligibility and admin-created User registration path.
- **N-02:** authorize manifest, registry, heartbeat, application_name enforcement and cutover tool; approve manifest signatories.
- **N-03:** authorize `end_public_contexts` function and application cleanup changes.
- **N-04:** select Alternative A (DB-enforced union) or B (application-only with risk acceptance).
- Prior decisions still pending: D4 suspended-clinic behavior, F-11 worker boundary, F-09 rollback acceptance, ANCHOR-1–7 / G2 evidence scope, D3 final O12 authorization.

---

## 8. Source references and evidence inspected
`app/api/v1/catalog.py:244-270`, `app/api/v1/clinic.py:250-280`, `app/services/billing.py:80-92,560-592`, `app/api/deps.py`, `app/db/session.py`, `app/worker.py`, `app/cli.py`, `backend/tests/conftest.py`, migrations `a22g10000001`, `a20000000001`, `f0a7c3b91e46`, `b5c100000001`, `a23b00000001`, `f0a7c3b91e49`, evidence S-03/S-06/S-07/S-15, and all five prior O12 documents.

---

## 9. Statement of no implementation
No implementation, migration, DDL/DML, role/grant/privilege/policy/function/application/test change, production access, commit, push or deployment occurred. All earlier O12 design and review documents remain unchanged. O12 is **unresolved**, G2 is **open**, and implementation is **unauthorized**. This addendum is ready for independent validation only.
