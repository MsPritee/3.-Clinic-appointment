# CF-SEC-1-C — O12 Stage-1 T-01 / T-02 / T-03 Corrections

**Date:** 2026-11-25
**Status:** CORRECTED DESIGN — FOR FRESH INDEPENDENT VALIDATION. NOT IMPLEMENTATION AUTHORIZATION.
**Addresses:** `CF_SEC_1_C_O12_STAGE1_FINAL_INDEPENDENT_REVIEW.md` blockers T-01, T-02, T-03.
**Boundary:** Read-only investigation and design documentation. No application code, migration, SQL object, role, grant, privilege, policy, function or database configuration was changed. No DDL/DML executed. No production access. Earlier O12 documents remain unchanged.

---

## 1. Traceability

| ID | Original finding text (final review) | Root cause | Corrected design | Disposition |
|---|---|---|---|---|
| T-01 | `end_public_contexts` uses three independent `ANY(...)` conditions for nonce, PID and backend_start; cross-product matching possible. | Arrays treated as independent sets rather than parallel tuple components. | Element-wise `(nonce, backend_pid, backend_start)` tuple matching via `unnest(... ) WITH ORDINALITY`; idempotent; no cross-backend or cross-request deletion. | **RESOLVED IN DESIGN** |
| T-02 | `lookup_clinic_user_names` receptionist eligibility unspecified; cited b5 helper checks only clinic_admin. | Role check was inferred from module purpose; no explicit role predicate. | Explicit caller authorization inside definer helper: active membership in bound clinic with role `clinic_admin` OR `receptionist`; no other roles; owner approval required to permit receptionist. | **RESOLVED IN DESIGN — owner approval pending** |
| T-03 | No `users` INSERT policy; admin-created User workflow undefined. | Runtime INSERT on `users` was revoked in `f0a7c3b91e48`; no admin registration definer function exists. | New narrowly scoped definer `app.create_clinic_user(...)` with clinic-bound admin check, atomic user+membership creation, audit, no broad INSERT policy. | **RESOLVED IN DESIGN — owner approval pending** |

---

## 2. T-01 — Exact tuple matching for `end_public_contexts`

### 2.1 Root cause
The final addendum proposed:
```
WHERE rc.kind = 'public'
  AND rc.nonce = ANY(p_nonces)
  AND rc.backend_pid = ANY(p_backend_pids)
  AND rc.backend_start = ANY(p_backend_starts)
```
Three independent `ANY` predicates form a Cartesian product: a nonce from request A can be combined with a PID/start from request B. This is imprecise and violates the requirement that all three components originate from the same established context record.

### 2.2 Corrected SQL pattern (design only; not implemented)
```sql
CREATE OR REPLACE FUNCTION app.end_public_contexts(
    p_nonces        text[],
    p_backend_pids  integer[],
    p_backend_starts timestamptz[]
) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    v_deleted integer;
BEGIN
    IF p_nonces IS NULL OR p_backend_pids IS NULL OR p_backend_starts IS NULL THEN
        RAISE EXCEPTION 'missing cleanup tuple' USING ERRCODE = '22023';
    END IF;
    IF cardinality(p_nonces) <> cardinality(p_backend_pids)
       OR cardinality(p_nonces) <> cardinality(p_backend_starts)
       OR cardinality(p_nonces) NOT BETWEEN 1 AND 64 THEN
        RAISE EXCEPTION 'mismatched cleanup tuples' USING ERRCODE = '22023';
    END IF;
    IF EXISTS (
        SELECT 1
        FROM unnest(p_nonces, p_backend_pids, p_backend_starts)
             AS t(nonce, pid, start_ts)
        WHERE nonce IS NULL OR nonce !~ '^[A-Za-z0-9_-]{16,64}$'
           OR pid IS NULL OR pid <= 0
           OR start_ts IS NULL
    ) THEN
        RAISE EXCEPTION 'malformed cleanup tuple' USING ERRCODE = '22023';
    END IF;

    DELETE FROM app_private.request_context rc
    USING (
        SELECT n.nonce AS nonce, n.pid AS pid, n.start_ts AS start_ts
        FROM unnest(p_nonces, p_backend_pids, p_backend_starts)
             WITH ORDINALITY AS n(nonce, pid, start_ts, ord)
    ) AS k
    WHERE rc.kind = 'public'
      AND rc.nonce = k.nonce
      AND rc.backend_pid = k.pid
      AND rc.backend_start = k.start_ts;

    GET DIAGNOSTICS v_deleted = ROW_COUNT;
    RETURN v_deleted;
END;
$$;
ALTER FUNCTION app.end_public_contexts(text[], integer[], timestamptz[])
    OWNER TO clinicflow_definer;
REVOKE ALL ON FUNCTION app.end_public_contexts(text[], integer[], timestamptz[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.end_public_contexts(text[], integer[], timestamptz[])
    TO clinicflow_rls_runtime;
```
`unnest(a,b,c)` yields elements by position, so request A's nonce is paired only with request A's PID and start. `WITH ORDINALITY` preserves order explicitly. `GET DIAGNOSTICS` returns count; repeated calls return 0 — idempotent.

### 2.3 Lifecycle and edge cases
- **Backend/context capture:** `begin_public_context` captures `pg_backend_pid()` and `pg_postmaster_start_time()` at establishment; application caches `(pid, backend_start, nonce)` in `session.info`. Cleanup passes those captured values, not the cleanup connection's current values.
- **Different connection cleanup:** cleanup runs on an independent autocommit connection; tuple matching ensures the original establishing backend identity is targeted even if the cleanup connection has a different PID.
- **Cross-backend protection:** a nonce from backend X cannot delete backend Y's row because `backend_pid`/`backend_start` must match X's recorded tuple.
- **Partial/mixed tuples:** rejected by validation or simply no match; no broad deletion.
- **Duplicate requests:** repeated cleanup of same tuple returns 0; duplicate tuple entries in arrays are harmless.
- **Untracked nonce:** if begin succeeds but tracking fails, no tuple is recorded; row expires at 15 min via `request_context_expiry_idx` (`f0a7c3b91e46`); sanitized warning emitted. TTL fallback remains.
- **Exception/cancellation:** `finally` in anonymous request dependency rolls back then invokes cleanup; failures retained as retryable pending record with sanitized logging; original outcome never masked.
- **Connection-pool reuse:** `RLSSession.after_begin` re-establishes public context on a new backend with a new nonce and records a new tuple; old tuples remain tracked until cleanup or TTL.

### 2.4 Acceptance tests added/revised
- **Test 32 (revised):** two public requests on same backend, distinct nonces; cleanup request A removes only A's row; B remains.
- **Test 42 (revised):** mixed tuple arrays (nonce A + PID B + start B) delete nothing; exact tuple deletes only target.
- **Test 43 (revised):** untracked nonce expires at 15 min; sanitized warning; no broad PID cleanup.
- **Test 49 (new):** duplicate cleanup calls return 1 then 0; no error.
- **Test 50 (new):** reused PID with different `backend_start` cannot match old row.
- **Test 51 (new):** cleanup on different connection than establishment succeeds only with captured tuple.

---

## 3. T-02 — Receptionist authorization for `lookup_clinic_user_names`

### 3.1 Callers and required roles (verified)
- `billing.py:86` and `billing.py:585` call `_payment_actor_names*` from billing endpoints.
- `app/api/v1/billing.py:43,58-60` gates billing endpoints with `clinic_admin` **or** `receptionist` roles via `require_roles`.
- No doctor/patient caller of these helpers was found.
- Therefore the helper must accept exactly `clinic_admin` and `receptionist`; other roles must be denied. Receptionist permission is a **pending owner decision** because the existing b5 clinic-bound helper checks only admin.

### 3.2 Corrected helper contract (design only)
```sql
app.lookup_clinic_user_names(
    p_clinic_id uuid,
    p_user_ids uuid[]
) RETURNS TABLE(id uuid, full_name text)
```
- **Owner:** `clinicflow_definer`; **SECURITY DEFINER**; `SET search_path = pg_catalog, public`.
- **Grants:** PUBLIC revoked; `GRANT EXECUTE TO clinicflow_rls_runtime` only.
- **Validation:** clinic non-null; `p_user_ids` non-null, cardinality 1–100, no NULL elements.
- **Trusted context:** requires `kind='clinic'` row on current backend; `p_clinic_id = app.trusted_staff_clinic_id()`; `app.trusted_clinic_user_id()` non-null.
- **Caller role check (explicit, not module-inferred):**
```
EXISTS (
  SELECT 1 FROM public.clinic_memberships m
  WHERE m.clinic_id = p_clinic_id
    AND m.user_id = app.trusted_clinic_user_id()
    AND m.status = 'active'
    AND m.role IN ('clinic_admin', 'receptionist')
)
```
  If false, raise `42501` with a static message (no role/identity disclosure).
- **Target-user authorization:** for each requested id, return a row only if that user has a `clinic_memberships` row for `p_clinic_id` (any status) — prevents cross-clinic enumeration. Ignore/deny ids outside the clinic; do not reveal existence.
- **Returned fields:** `id`, `full_name` only. No email, phone, hash, roles or membership data.
- **Audit:** no secret material; optional audit of helper invocation with caller id, clinic id, count of ids — subject to owner approval.

### 3.3 Denial behavior and negative tests
- Deny: missing context, `kind='user'` (no clinic), `kind='public'`, non-admin/non-receptionist role, cross-clinic target, malformed array, empty/oversized array, inactive caller.
- Tests 38/39 revised; **Test 52 (new):** receptionist succeeds, doctor/patient denied; **Test 53 (new):** cross-clinic target id produces no row; **Test 54 (new):** malformed/empty array rejected without disclosure.

---

## 4. T-03 — Admin-created User registration

### 4.1 Verified workflow and defect
- Entry points: `POST /api/v1/clinic/staff` (`clinic.py:250-...`) and `POST /api/v1/catalog/doctors` (`catalog.py:244-...`), both gated by `admin_only_rls` (active clinic admin in trusted clinic context).
- Both look up `User` by email; if absent, they `db.add(User(...))` with password hash and `is_verified=True`.
- Migration `f0a7c3b91e48` revoked `INSERT` on `users` from `clinicflow_app` and `clinicflow_rls_runtime`.
- E-03 shows only `users_read_self` (SELECT) and `users_update_self` (UPDATE) policies; **no INSERT policy** exists.
- Existing `app.auth_register_user` (`f0a7c3b91e47`) is definer-owned but granted only to `clinicflow_auth`, inserts `is_verified=false`, writes `user.registered` audit, and has no clinic/membership binding. It is not suitable for admin-created staff: wrong grantee, no tenant binding, no membership creation, wrong verification state.

**Conclusion:** admin-created User registration is **broken today** (pre-existing defect + missing registration workflow), not an intended restriction. Owner must approve the business semantics below.

### 4.2 Secure registration design (design only)
```sql
app.create_clinic_user(
    p_clinic_id uuid,
    p_email text,
    p_password_hash text,
    p_full_name text,
    p_phone text,
    p_role text,
    p_is_verified boolean DEFAULT true
) RETURNS TABLE(status text, user_id uuid, membership_id uuid)
```
- **Owner:** `clinicflow_definer`; **SECURITY DEFINER**; `SET search_path = pg_catalog, public`.
- **Grants:** PUBLIC revoked; `GRANT EXECUTE TO clinicflow_rls_runtime` only. No broad `users` INSERT policy; runtime retains no direct INSERT on `users`.
- **Validation:** email lowercase/trim + regex; password_hash non-null (hash computed in application before call); full_name length; phone regex; `p_role IN ('clinic_admin','receptionist','doctor')` — **patient role excluded** (self-registration path only).
- **Trusted context:** `p_clinic_id = app.trusted_staff_clinic_id()`; `app.trusted_clinic_user_id()` non-null; caller active clinic admin for bound clinic via `app.is_active_clinic_admin_for_clinic_context(p_clinic_id)`. Caller-supplied clinic IDs are never accepted as authority.
- **Atomicity:** in one transaction: (1) check duplicate email; return `email_taken` without disclosure detail; (2) INSERT `users` with generated uuid, supplied hash, `is_active=true`, `is_verified=p_is_verified`, timestamps; (3) INSERT `clinic_memberships` with `clinic_id=p_clinic_id`, `user_id`, `role=p_role`, `status='active'`; (4) INSERT audit `staff.created` with actor `app.trusted_clinic_user_id()`, clinic id, new user id, meta without secrets; (5) return status/user_id/membership_id. Any failure rolls back all steps.
- **Role escalation prevention:** role comes from validated enum check and admin caller; no caller-supplied arbitrary role strings; patient role cannot be created via this path.
- **Tenant binding:** membership always uses the trusted clinic id; no caller-supplied clinic id authority.
- **Doctor profile:** doctor row creation remains a separate, already tenant-scoped operation in `catalog.py`/`clinic.py` after the helper returns; it does not require additional `users` privileges.
- **Audit:** actor = trusted clinic user; action `staff.created`; meta includes email and role but never password hash.

### 4.3 Alternatives if owner rejects a combined helper
1. **Separate helpers:** `create_global_user` (auth credential) + `create_clinic_membership` (runtime, definer) — two-phase with compensating rollback; higher partial-failure risk.
2. **Auth-service onboarding:** route admin request through platform/auth service with invitation flow; larger architectural change.
Owner must select; this design recommends the combined definer helper.

### 4.4 Negative tests
- Test 55: cross-clinic `p_clinic_id` → denial, no user created.
- Test 56: non-admin caller / doctor/patient role → denial.
- Test 57: duplicate email → `email_taken`, no membership created.
- Test 58: arbitrary role string (e.g. `platform_admin`) → rejection.
- Test 59: forced failure after user insert (membership insert) → full rollback, no orphan user.
- Test 60: missing/public context → denial.
- Test 61: password hash never appears in audit or returned payload.

---

## 5. Security assumptions and residual risks
- Definer functions run with BYPASSRLS; their bodies must return only scalar/minimal fields and never raw tenant rows.
- Client-supplied clinic IDs are validated against trusted context, not used as authority.
- `application_name` gate and manifest remain absent (N-02 prerequisite) — unchanged.
- Alternative A/B public-write decision remains owner-owned — unchanged.
- No implementation of any helper/function/policy in this task.

## 6. Owner decisions still required
- Approve T-01 function and application cleanup changes (implementation authorization).
- Approve receptionist role for `lookup_clinic_user_names` (T-02 owner design decision).
- Approve combined `create_clinic_user` helper and admin-created user semantics (T-03 owner design decision + implementation authorization).
- Prior pending: N-02 infrastructure, N-04 A/B, D4, F-11, F-09, ANCHOR-1–7, G2 scope, D3 final O12 authorization.

## 7. Evidence required before implementation authorization
- Re-review of this addendum with no open technical blockers.
- Signed owner decision register for the above items.
- Evidence that downgrade/restoration and rollback rehearsal are green on disposable DB (after implementation, separately authorized).
- No production evidence used or required for design validation.

## 8. Confirmation
No code, tests, database objects, security settings or production systems were modified. No earlier O12 document was changed. This addendum is a corrected design for fresh independent validation only. O12 remains unresolved; G2 remains open; implementation remains unauthorized.
