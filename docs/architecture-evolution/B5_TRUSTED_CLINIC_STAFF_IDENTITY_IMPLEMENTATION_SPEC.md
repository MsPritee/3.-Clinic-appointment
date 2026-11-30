# B-5 — Trusted Clinic-Staff Identity Implementation Specification

**ClinicFlow Program — Trusted Identity / RLS Programme**
**Specification type:** Read-only design and specification (no implementation authorized)
**Task:** B-5 — Trusted Clinic-Staff Identity Implementation Specification
**Date:** 2026-11-22
**Predecessors:** `B5_TRUSTED_CLINIC_STAFF_IDENTITY_DECISION_ASSESSMENT.md`,
`A2.2_GROUP2_READINESS_ASSESSMENT.md`.

---

## 1. Preflight and repository/database identity evidence

| Property | Value |
|---|---|
| Repository root | `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1` |
| Branch | `main` |
| HEAD | `6bb269f89923868b0564595c143c7f6b0c731d8d` |
| Git status lines | 163 (60 modified tracked + 103 untracked) |
| Staged / committed / pushed | none |
| Alembic head (source + live) | `a22g10000001` (single head) |
| Disposable DB | `127.0.0.1:55432/clinicflow_rls_test` |
| PostgreSQL | 16.15 (Debian 16.15-1.pgdg13+2) |
| Host port 5432 | NOT accessed |

No discrepancy detected. No code, migration, database state, or Git state was
changed during this specification task.

---

## 2. Verified current function and role catalog (live)

### 2.1 Relevant functions

| Function | Owner | SECURITY DEFINER | search_path (live) | PUBLIC EXECUTE | Granted to |
|---|---|---|---|---|---|
| `app.trusted_user_id()` | clinicflow_definer | Yes | `pg_catalog, public` | revoked | app, auth, platform, runtime, definer |
| `app.trusted_clinic_id()` | clinicflow_definer | Yes | `pg_catalog, public` | revoked | app, auth, platform, runtime, definer |
| `app.trusted_staff_clinic_id()` | clinicflow_definer | Yes | `pg_catalog, public` | revoked | app, runtime, definer |
| `app.is_active_clinic_admin(uuid)` | clinicflow_test_admin | Yes | `pg_catalog, public` | revoked | app, admin |
| `app.begin_clinic_context(uuid,text)` | clinicflow_definer | Yes | `pg_catalog, public` | revoked | app, runtime, definer |
| `app.begin_request_context(uuid,text,text)` | clinicflow_definer | Yes | `pg_catalog, public` | revoked | app, auth, platform, runtime, definer |

### 2.2 Verified live definitions (key excerpts)

`app.is_active_clinic_admin(p_clinic_id)`:
```sql
SELECT EXISTS (
  SELECT 1 FROM public.clinic_memberships cm
  WHERE cm.clinic_id = p_clinic_id
    AND cm.user_id = app.trusted_user_id()   -- A2.1a: trusted getter
    AND cm.role = 'clinic_admin'
    AND cm.status = 'active'
);
```

`app.trusted_staff_clinic_id()`:
```sql
SELECT rc.clinic_id FROM app_private.request_context rc
WHERE rc.backend_pid = pg_backend_pid()
  AND rc.backend_start = pg_postmaster_start_time()
  AND rc.kind IN ('user', 'clinic')
  AND rc.user_id IS NOT NULL
  AND rc.clinic_id IS NOT NULL
  AND rc.expires_at > now();
```

`app.begin_clinic_context(p_clinic_id, p_nonce)` (validation chain):
1. non-null args, nonce format check;
2. `kind='user'` ledger row on same backend (proof-bound, unexpired);
3. active session (not revoked, not expired);
4. active user;
5. context row expiry;
6. active membership (`status='active'`);
7. active clinic (`status='active'`);
8. DELETE current backend's ledger rows; INSERT `kind='clinic'` row carrying
   `user_id`, `session_id`, `clinic_id`, bounded `expires_at`.

### 2.3 Roles (relevant)

| Role | LOGIN | BYPASSRLS | Notes |
|---|---|---|---|
| clinicflow_app | no | no | policy target (NOLOGIN) |
| clinicflow_rls_runtime | yes | no | application runtime |
| clinicflow_definer | no | yes | owns trusted helpers |
| clinicflow_test_admin | yes | yes | owns `is_active_clinic_admin`; admin only |

---

## 3. Exact proposed function contracts

### 3.1 `app.trusted_clinic_user_id()`

**Purpose:** Return the validated user identity bound to the current
`kind='clinic'` ledger row, without weakening `app.trusted_user_id()` (which
stays NULL under clinic context).

```sql
CREATE OR REPLACE FUNCTION app.trusted_clinic_user_id()
RETURNS uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public, app_private
AS $$
    SELECT rc.user_id
    FROM app_private.request_context rc
    WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
      AND rc.backend_start = pg_catalog.pg_postmaster_start_time()
      AND rc.kind = 'clinic'
      AND rc.user_id IS NOT NULL
      AND rc.clinic_id IS NOT NULL
      AND rc.expires_at > pg_catalog.now();
$$;
```

- **Return type:** `uuid` (NULL when no valid clinic row).
- **Identity source:** `app_private.request_context.user_id` from the
  `kind='clinic'` row established by `begin_clinic_context`.
- **Context kind accepted:** `'clinic'` only. User/public contexts return NULL.
- **Backend binding:** `backend_pid` + `backend_start` match (prevents
  cross-backend reuse, consistent with all other getters).
- **Expiry:** `expires_at > now()` enforced in the getter.
- **Fail-closed:** returns NULL on missing/expired/invalid context, wrong kind,
  missing user_id/clinic_id, or backend mismatch. Never raises; NULL is the
  denial signal.
- **RLS-safe:** yes — pure SELECT on the ledger, SECURITY DEFINER, no
  side effects. Safe in policy expressions.
- **Does not accept parameters:** no caller-controlled input.

### 3.2 `app.is_active_clinic_admin_for_clinic_context(p_clinic_id uuid)`

**Purpose:** Clinic-context-aware admin authorization helper. Validates that
the current clinic context's user is an active clinic admin of `p_clinic_id`.

```sql
CREATE OR REPLACE FUNCTION app.is_active_clinic_admin_for_clinic_context(p_clinic_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.clinic_memberships cm
        WHERE cm.clinic_id = p_clinic_id
          AND cm.user_id = app.trusted_clinic_user_id()
          AND cm.role = 'clinic_admin'
          AND cm.status = 'active'
          AND p_clinic_id = app.trusted_staff_clinic_id()
    );
$$;
```

- **Return type:** `boolean`.
- **Identity source:** `app.trusted_clinic_user_id()` (from the clinic ledger
  row) — never a caller-supplied or GUC value.
- **Clinic binding:** `p_clinic_id` must equal `app.trusted_staff_clinic_id()`,
  so the helper cannot be used to probe admin status for a different clinic
  than the one in context.
- **Membership check:** live `SELECT` against `clinic_memberships` on every call
  (`status = 'active'`, `role = 'clinic_admin'`). No caching.
- **Fail-closed:** returns false if context is absent/expired/invalid, if
  `trusted_clinic_user_id()` is NULL, if `p_clinic_id` does not match the
  context's clinic, or if no active admin membership exists.
- **SECURITY DEFINER:** Yes, owned by `clinicflow_definer` (BYPASSRLS) so the
  read of `clinic_memberships` does not recurse under RLS. Pinned search_path.
- **RLS-safe:** yes — boolean-returning, no side effects, suitable for policy
  expressions.

### 3.3 Preserved boundaries

- `app.trusted_user_id()` is **not** modified; under clinic context it stays NULL.
  Group 1 user/session/token policies remain fail-closed under clinic context.
- `app.is_active_clinic_admin()` (user-context variant) is **not** modified.
- No general-purpose identity lookup is introduced; both new helpers are
  kind-gated and backend-bound.
- No path to platform-admin escalation: `is_platform_admin()` / `assert_platform_admin()`
  derive from `trusted_user_id()` (NULL under clinic context).

---

## 4. Revocation semantics

### 4.1 Fresh membership check on every call

`is_active_clinic_admin_for_clinic_context` performs a **live SELECT** against
`clinic_memberships` on every invocation. There is no cached authorization
result. A membership deactivated or deleted between calls is reflected on the
next call (subject to transaction snapshot — see §4.2).

### 4.2 Transaction snapshot and concurrent revocation

- PostgreSQL `READ COMMITTED` (the app's isolation level) takes a fresh snapshot
  per statement. A revocation committed by another transaction **before** the
  helper's SELECT will be visible. A revocation committed **during** the helper's
  SELECT is not visible (snapshot is taken at statement start) — this is standard
  PostgreSQL semantics and cannot be eliminated without `SERIALIZABLE`.
- `begin_clinic_context` validates membership at establishment time only. A
  membership revoked after establishment but before TTL expiry leaves the clinic
  ledger row intact; the helper's live SELECT catches the revocation on the next
  call (within the same transaction snapshot rules above).
- Clinic deactivation: `begin_clinic_context` requires `clinics.status='active'`
  at establishment. A clinic deactivated after establishment is not re-checked
  by the helper (helper checks membership, not clinic status). Residual risk:
  a deactivated clinic's context remains valid until TTL expiry. Mitigation:
  `resolve_clinic` checks clinic status before establishing context; but
  in-flight contexts are not revoked on clinic deactivation. **This residual
  race requires owner approval if stricter behavior is desired.**
- Role downgrade (admin → receptionist): `is_active_clinic_admin_for_clinic_context`
  checks `role = 'clinic_admin' AND status = 'active'` live, so a downgraded
  membership is rejected on the next call.
- Membership deletion: same as deactivation — live SELECT returns no row → false.

### 4.3 Bounded delay that cannot be eliminated

- **TTL bound (≤ 5 min):** if a membership is revoked and the clinic context
  is already established, the helper's live SELECT catches it on the next
  statement within the same transaction snapshot. The ledger row itself persists
  until TTL expiry or cleanup, but the helper no longer returns true once the
  live SELECT sees the revocation. No bounded delay for the helper's
  authorization decision (subject to snapshot semantics).
- **Exception:** if the revocation happens in a transaction that has not yet
  committed when the helper's statement starts, the revocation is invisible
  until that transaction commits and a new statement begins. This is inherent to
  READ COMMITTED and cannot be eliminated without changing isolation level
  (out of scope).

### 4.4 Residual race conditions

1. Snapshot race (above) — inherent, documented, acceptable under READ COMMITTED.
2. Clinic deactivation during active context — helper does not re-check clinic
   status; mitigated by TTL. Owner decision required if stricter.
3. Backend pooling re-establishment — `begin_clinic_context` re-validates
   membership at re-establishment time (after commit on new backend), so a
   revoked membership fails re-establishment. Good.

---

## 5. PostgreSQL security contract

| Requirement | Specification |
|---|---|
| SECURITY DEFINER vs INVOKER | DEFINER for both new functions (helper must read `clinic_memberships` without RLS recursion; getter must read ledger). |
| Owner | `clinicflow_definer` (BYPASSRLS, NOLOGIN) for both. `is_active_clinic_admin_for_clinic_context` must NOT be owned by `clinicflow_test_admin` (unlike the existing `is_active_clinic_admin`) — consistency and least privilege. |
| search_path | Pinned: `pg_catalog, public` (and `app_private` for the getter). |
| Schema-qualified references | All table/function references schema-qualified (`public.clinic_memberships`, `app.trusted_clinic_user_id`, etc.). |
| PUBLIC EXECUTE | Revoked (`REVOKE ALL ... FROM PUBLIC`). |
| Explicit grants | `clinicflow_app`, `clinicflow_rls_runtime` only. Not `clinicflow_auth`, `clinicflow_platform`, `clinicflow_public`, `clinicflow_auth_worker`. |
| Runtime role cannot assume privileged roles | `clinicflow_rls_runtime` is not a member of `clinicflow_definer`; EXECUTE grant is sufficient. |
| Safe under RLS | Both functions are boolean/uuid-returning, no side effects, no DML. Safe in policy expressions. |
| Caller-controlled GUC protection | Helpers read only the ledger (backend-bound, proof-derived). No GUC input. |
| Nested helper escalation | `is_active_clinic_admin_for_clinic_context` calls `trusted_clinic_user_id()` and `trusted_staff_clinic_id()` (both read-only getters). No escalation path. `p_clinic_id` is compared against the context's clinic, preventing cross-clinic probing. |

---

## 6. Migration design (proposed, not created)

### 6.1 Proposed revision

- **Revision ID placeholder:** `b5c100000001` (final value assigned at implementation)
- **Parent:** `a22g10000001` (Group 1 cutover head)
- **Branch labels:** None
- **Depends on:** None (functions only; no table changes)

### 6.2 Upgrade operations (in order)

1. `CREATE OR REPLACE FUNCTION app.trusted_clinic_user_id()` (§3.1) — owned by clinicflow_definer.
2. `ALTER FUNCTION app.trusted_clinic_user_id() OWNER TO clinicflow_definer;`
3. `REVOKE ALL ON FUNCTION app.trusted_clinic_user_id() FROM PUBLIC;`
4. `GRANT EXECUTE ON FUNCTION app.trusted_clinic_user_id() TO clinicflow_app, clinicflow_rls_runtime;`
5. `CREATE OR REPLACE FUNCTION app.is_active_clinic_admin_for_clinic_context(p_clinic_id uuid)` (§3.2) — owned by clinicflow_definer.
6. `ALTER FUNCTION ... OWNER TO clinicflow_definer;`
7. `REVOKE ALL ... FROM PUBLIC;`
8. `GRANT EXECUTE ... TO clinicflow_app, clinicflow_rls_runtime;`

No policy, role, grant (other than the two functions), table, or RLS change.

### 6.3 Downgrade operations (reverse order)

8. `REVOKE EXECUTE ... FROM clinicflow_app, clinicflow_rls_runtime;`
7. `REVOKE ALL ... FROM PUBLIC;` (no-op if already revoked)
6. `DROP FUNCTION IF EXISTS app.is_active_clinic_admin_for_clinic_context(uuid);`
5. `REVOKE EXECUTE ... FROM clinicflow_app, clinicflow_rls_runtime;`
4. `REVOKE ALL ... FROM PUBLIC;`
3. `DROP FUNCTION IF EXISTS app.trusted_clinic_user_id();`

Downgrade restores the previous catalog state (no new functions). Group 1
functions and policies are untouched.

### 6.4 Safety

- **Idempotent:** `CREATE OR REPLACE` + `DROP IF EXISTS` in downgrade. Re-running
  upgrade is safe.
- **Partial failure:** each `op.execute` is transactional (Alembic wraps in a
  transaction). A failure mid-migration rolls back the entire migration. No
  partial state.
- **Group 1 compatibility:** no Group 1 function or policy is referenced or
  modified. Migration is additive only.
- **Migration head:** unchanged until this migration is applied (separate
  authorization required).

---

## 7. Database-backed test specifications

Each test runs as `clinicflow_rls_runtime` (member of `clinicflow_app`) against
the disposable DB, exercising real PostgreSQL RLS/enforcement. SQL-string
inspection is not sufficient.

| # | Invariant | Setup | Role | Operation | Expected | Proof method |
|---|---|---|---|---|---|---|
| 1 | Valid active membership accepted | Establish trusted user context for an active clinic admin; call `begin_clinic_context(clinic_id, nonce)` | runtime | `SELECT app.is_active_clinic_admin_for_clinic_context(clinic_id)` | `true` | SQL result |
| 2 | Forged user GUC cannot impersonate | Set `app.current_user_id` to another admin; no trusted clinic context | runtime | same helper | `false` | SQL result (GUC ignored) |
| 3 | Forged clinic GUC cannot switch clinic | Set `app.current_clinic_id` to clinic B; trusted context is clinic A | runtime | helper for clinic B | `false` | SQL result |
| 4 | User cannot access another clinic's data | Trusted context for clinic A; query tenant table filtered to clinic B | runtime | `SELECT count(*) FROM patients WHERE clinic_id = B` | 0 rows (RLS) | row count |
| 5 | Expired clinic context rejected | Expire the ledger row (update `expires_at` to past) | runtime | helper call | `false` / error | SQL result or SQLSTATE 42501 |
| 6 | Revoked membership rejected immediately | Revoke membership (status='inactive'); call helper | runtime | helper call | `false` | SQL result (live SELECT) |
| 7 | Deleted membership rejected | Delete the membership row | runtime | helper call | `false` | SQL result |
| 8 | Deactivated clinic rejected | Set clinic status='suspended'; re-establish context | runtime | `begin_clinic_context` | SQLSTATE 42501 (`clinic unavailable`) | error code |
| 9 | Role change respected | Change role to 'receptionist' | runtime | helper call | `false` | SQL result |
| 10 | Clinic context cannot satisfy platform admin | Trusted clinic context; call `is_platform_admin()` | runtime | `SELECT app.is_platform_admin()` | `false` | SQL result |
| 11 | Clinic context cannot make `trusted_user_id()` non-NULL or bypass Group 1 | Trusted clinic context; query user-self policy | runtime | `SELECT app.trusted_user_id()`; `SELECT count(*) FROM users WHERE id = <other>` | NULL; 0 rows | SQL result + row count |

Additional required tests:
- **Connection pooling:** establish clinic context, commit, verify re-establishment on new backend (extend `test_context_is_reestablished_after_commit` pattern to clinic context). Assert exactly one row per backend for the session.
- **Transaction boundaries:** revoked membership in a concurrent transaction is visible to the helper's next statement under READ COMMITTED.
- **Backend switching:** after commit + new backend checkout, helper returns correct clinic; `trusted_clinic_user_id()` matches the clinic ledger row's user.
- **Nested transactions (savepoints):** clinic context inherited; helper still works.

Each test must prove PostgreSQL enforcement: use the runtime role (not superuser), assert on actual query results / SQLSTATE, and verify via an independent admin query that the ledger state matches. SQL-string inspection alone is insufficient.

---

## 8. Complete 27-policy impact classification

| # | Table | Policy | Safe without B-5? | Requires trusted clinic helper? | Requires clinic-context admin helper? | Separate dependency? |
|---|---|---|---|---|---|---|
| 1 | clinics | clinic_isolation | Yes (uses trusted_user_id via membership subquery under user ctx) | No | No | No |
| 2 | clinic_branches | branch_isolation | Yes | trusted_clinic_id | No | No |
| 3 | clinic_counters | counter_isolation | Yes | trusted_clinic_id | No | No |
| 4 | clinic_memberships | membership_select | Partial (user branch under user ctx OK; clinic branch OK) | trusted_clinic_id + trusted_user_id/trusted_clinic_user_id | No | B-5 for user branch under clinic ctx |
| 5 | clinic_memberships | membership_insert | No | trusted_clinic_id | Yes (admin mutation) | B-5 |
| 6 | clinic_memberships | membership_update | No | trusted_clinic_id | Yes (admin mutation) | B-5 |
| 7 | clinic_memberships | membership_delete | No | trusted_clinic_id | Yes (admin mutation) | B-5 |
| 8 | clinic_settings | settings_isolation | Yes | trusted_clinic_id | No | No |
| 9 | doctors | doctor_isolation | Yes | trusted_clinic_id | No | No |
| 10 | patients | patient_isolation | Yes | trusted_clinic_id | No | No |
| 11 | services | service_isolation | Yes | trusted_clinic_id | No | No |
| 12 | doctor_schedules | schedule_isolation | Yes | trusted_clinic_id | No | No |
| 13 | doctor_services | doctor_service_isolation | Yes | trusted_clinic_id | No | No |
| 14 | schedule_exceptions | exception_isolation | Yes | trusted_clinic_id | No | No |
| 15 | appointments | appointment_isolation | Yes | trusted_clinic_id | No | No |
| 16 | appointment_status_history | history_isolation | Yes | trusted_clinic_id | No | No |
| 17 | invoices | invoice_isolation | Yes | trusted_clinic_id | No | No |
| 18 | invoice_items | invoice_item_isolation | Yes | trusted_clinic_id | No | No |
| 19 | payments | payment_isolation | Yes | trusted_clinic_id | No | No |
| 20 | refunds | refund_isolation | Yes | trusted_clinic_id | No | No |
| 21 | queue_entries | queue_isolation | Yes | trusted_clinic_id | No | No |
| 22 | notification_outbox | outbox_isolation | Yes | trusted_clinic_id | No | No (B-2 for draining) |
| 23 | notifications | notification_isolation | Partial (user branch) | trusted_clinic_id + trusted_user_id/trusted_clinic_user_id | No | B-5 for user branch under clinic ctx |
| 24 | audit_logs | audit_isolation | Partial (actor branch) | trusted_clinic_id + trusted_user_id | No | B-5 for actor branch under clinic ctx |
| 25 | availability_impacts | impact_isolation | Yes | trusted_clinic_id | No | No |
| 26 | notification_reads | notification_read_isolation | Partial (user branch) | trusted_clinic_id + trusted_user_id/trusted_clinic_user_id | No | B-5 for user branch under clinic ctx |
| 27 | idempotency_keys | idempotency_scope | Partial (user/clinic/global branches) | trusted_clinic_id + trusted_user_id/trusted_clinic_user_id | No | B-5 for user branch under clinic ctx |

**Summary:** 20 policies safe without B-5 (pure clinic-scoped). 7 require the new trusted clinic user helper or have a B-5 dependency (membership ×4 incl. select, notification ×2, audit, notification_reads, idempotency). No policy requires B-2 directly (B-2 affects worker draining, not policy predicates).

---

## 9. Risks, unresolved owner decisions, and explicit assumptions

### Risks
1. **Revocation latency (TTL ≤ 5 min)** for clinic deactivation and membership
   revocation within an established context. Mitigated by live SELECT in the
   helper for membership; clinic deactivation is NOT re-checked by the helper
   (residual race, documented in §4.4).
2. **Snapshot race** under READ COMMITTED for concurrent revocation — inherent,
   documented.
3. **Two admin helpers** (user-context vs clinic-context) must be kept in sync;
   risk of using the wrong one in a policy. Mitigation: clear naming and a
   single call site per context kind.
4. **Backend pooling** — helper reads current backend's row; correct by construction
   (backend_pid + backend_start scoping). Tested via connection-pooling test.

### Unresolved owner decisions
1. Approval of Option A (separate helper) vs. alternatives.
2. Tolerance for clinic deactivation revocation delay (TTL-bound) or requirement
   for per-query clinic status revalidation.
3. Whether `is_active_clinic_admin` (user-context variant) should be deprecated
   after Group 2 flips.
4. Exact function names and grant sets (recommended in §3 and §5).
5. Whether `clinicflow_platform` / `clinicflow_auth` should have EXECUTE on the
   new helper (recommended: no).

### Explicit assumptions
- `app_private.request_context` schema is unchanged (no migration needed for
  the helper, only function creation).
- `begin_clinic_context` already stores `user_id` in the clinic ledger row and
  validates active membership + active clinic. This is verified from migration
  source `a20000000001`.
- The disposable database remains at `a22g10000001` with no drift.
- Group 1 policies and `trusted_user_id()` remain unchanged.

---

## 10. Final verdict

# **READY FOR OWNER REVIEW**

The specification is complete: exact function contracts, revocation semantics with
residual risks identified, PostgreSQL security/grants matrix, migration
upgrade/downgrade plan, 11+ database-backed test specifications, and full
27-policy impact classification. Owner decisions on Option A and the unresolved
items in §9 are required before any implementation.

No implementation, migration, database change, policy change, source/test
change, deployment, restart, or Git operation was performed during this task.

---

*End of specification. Awaiting owner review and separate authorization.*
