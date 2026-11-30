# CF-SEC-1-C — O12 Stage-1 V-01 Audit Snapshot Integrity Correction

**Date:** 2026-11-25
**Status:** DESIGN CORRECTION FOR VALIDATION. NOT IMPLEMENTATION AUTHORIZATION.
**Addresses:** V-01 from `CF_SEC_1_C_O12_STAGE1_B01_B03_FINAL_VALIDATION.md`.
**Boundary:** Read-only investigation and documentation. No application/test code, migration, database object, role, grant, privilege, policy or SECURITY DEFINER function was changed. No DDL/DML. No production access. Earlier O12 documents remain unchanged.

---

## 1. V-01 original finding

**Severity:** Medium
**Finding:** `audit_logs.meta` accepts caller-supplied JSONB. The historical actor snapshot proposal placed `actor_snapshot` under that key, so a caller could supply or overwrite `meta["actor_snapshot"]`, violating the requirement that snapshot data be captured only from verified server-side identity/context.

## 2. Root cause and exact source references

| Source | Verified fact |
|---|---|
| `app/services/audit.py:write_audit` | Signature includes `meta: dict[str, Any] | None = None`; constructs `AuditLog(..., meta=meta or {})` with no reserved-key filtering. |
| `app/models/platform.py:110-123` | `AuditLog.meta` is a JSONB column (`default=dict`, `nullable=False`). |
| 27 `write_audit(...)` call sites in `app/services/*.py` and `app/api/v1/*.py` | Meta dicts are built in application code; many include request-derived values (e.g., `billing.py` payment/refund meta, `booking.py` appointment meta, `availability_ops.py` exception meta). |
| `app/services/public_bookings.py:42` | Public booking passes `actor_user_id=None` — unauthenticated/system audit event exists. |
| `app/api/v1/platform.py` | Platform status change calls definer `app.platform_set_clinic_status(...)`; audit is written inside the definer function, not via `write_audit`. |
| `f0a7c3b91e47:141-155` | `app.auth_register_user` writes `audit_logs` directly with actor = newly registered user, `clinic_id` NULL, `meta='{}'`. |
| `d9c2e4b17f60:555` / `platform_set_clinic_status` | Audit actor from `app.current_user_id()` (to become trusted after cutover); direct SQL audit write. |

**Root cause:** no reserved-key ownership model for `audit_logs.meta`; caller-controlled JSONB and server-controlled snapshot would share the same namespace.

---

## 3. Corrected trusted-writer contract (design only)

### 3.1 Reserved key ownership
- `actor_snapshot` is a **reserved server-controlled key** in `audit_logs.meta`.
- Define `RESERVED_META_KEYS = frozenset({"actor_snapshot"})` in the trusted audit writer.
- Caller-provided `meta["actor_snapshot"]` is untrusted and must be removed before persistence.
- Existing non-reserved metadata keys retain intended behavior; no other caller meta is altered.

### 3.2 Authoritative snapshot construction
When snapshots are enabled (owner decision) **and** a trusted clinic-user context exists:
```
actor_snapshot := {
  "full_name": <users.full_name retrieved by trusted user id>,
  "role": <active clinic_membership.role for trusted clinic + user>,
  "clinic_id": <trusted clinic id from context>,
  "captured_at": <server-generated UTC timestamp>
}
```
Required properties:
- `user_id` and `clinic_id` originate only from verified authenticated request context (`context.user_id`, trusted clinic binding), never from caller meta or request body.
- Role is retrieved/verified from authoritative active membership data at audit-write time.
- `full_name` is read from the authoritative `users` row using the trusted user id.
- `captured_at` is generated server-side by the trusted writer.
- No caller-controlled value may override any snapshot field.
- The writer removes any caller `actor_snapshot` first, then inserts the authoritative snapshot; overwrite is deterministic.
- If identity or active membership cannot be verified, **no snapshot is created** (no fabricated data). The audit row is still written with its normal `actor_user_id` and non-reserved meta.

### 3.3 Audit writing paths covered
1. **Application-level `write_audit`:** central contract applies to all 27 call sites; reserved key stripped; snapshot added only with trusted clinic context.
2. **Definer functions writing `audit_logs` directly:** `auth_register_user`, `platform_set_clinic_status`, and any future helper must follow the same rule if snapshots are adopted. They must use trusted identity from their own validated context and authoritative rows; they must not accept caller-supplied snapshot data.
3. **No separate connection/autonomous write:** audit rows participate in the caller transaction, preserving B-03 atomicity.

### 3.4 Historical use boundary
- Snapshot is **display-only** for historical attribution (e.g., billing actor name after membership deletion).
- It must never be used to establish current identity, membership, role or authorization.
- Current authorization continues to require trusted context and active membership/role checks.
- Cross-clinic display is prevented by clinic-scoped snapshot and audit ACLs.

---

## 4. System, platform and unauthenticated actor handling

| Event type | Verified example | Safe behavior |
|---|---|---|
| Clinic staff event | booking/payment/queue/staff audit with `context.user_id` and clinic context | Snapshot allowed from authoritative context if owner adopts snapshots |
| Public/unauthenticated event | `public_bookings.py:42` (`actor_user_id=None`) | **No snapshot**; display uses explicit server-side label such as "public" or "system"; no caller-supplied identity; non-reserved meta retained |
| Self-registration | `auth_register_user` definer writes `actor_user_id = new user`, `clinic_id NULL`, `meta={}` | **No clinic snapshot** (no clinic context); display uses "system/registration" label; no fabricated clinic or role |
| Platform administration | `platform_set_clinic_status` definer via `get_platform_db` | Platform actor identity must come from verified platform context; snapshot may include `role="platform_admin"` only if verified from `platform_admins`; `clinic_id` may be the target clinic only if it is the trusted target of the operation; otherwise NULL. If unverifiable, no snapshot. |
| Worker/system job | no current worker audit writes found; future jobs | Must use explicit service actor identity defined by owner; no clinic snapshot unless a designed trusted worker context exists (F-11); no caller-supplied snapshot |

These rules prevent the assumption that every audit event has a clinic user context.

---

## 5. Revised acceptance scenario 63

**Scenario 63 (revised) — forged `actor_snapshot` and historical display**
Preconditions: real PostgreSQL, trusted clinic context for staff actor, second clinic/user as attack target, audit snapshot adoption enabled per owner decision.
Steps:
1. Caller submits a request whose payload or service meta includes `meta["actor_snapshot"]` naming another user, role and clinic.
2. Trusted audit writer removes the caller-supplied reserved key before persistence.
3. If trusted clinic context and active membership exist, stored snapshot is generated from authoritative server-side identity/membership: `full_name`, `role`, `clinic_id`, `captured_at`.
4. Assert caller cannot override any of the four fields; stored values equal server-side values.
5. Attempt with missing/invalid trusted context: no snapshot is created; non-reserved meta remains; no fabricated identity.
6. Delete the actor's membership after the audit event; current authorization via helper is denied; historical display uses the stored snapshot or the approved unresolved label; no cross-clinic data exposed.
7. Non-reserved meta fields (e.g., payment method, invoice id) remain intact.
Expected evidence: stored JSONB snapshot, API response, denial logs, row-level assertions by test-only admin.

### Additional scenarios
- **66:** public booking audit contains no snapshot; display label is server-side "public"; no caller-supplied identity survives.
- **67:** platform status change audit uses verified platform identity; no clinic snapshot unless verified target clinic; non-admin cannot forge platform snapshot.
- **68:** definer-written audit (`auth_register_user` equivalent) contains no clinic snapshot; no caller meta override.
- **69:** missing/unverifiable identity produces no snapshot and no error that discloses identity existence.

---

## 6. Residual risks and owner decisions
- Snapshot adoption remains optional; owner must decide whether to store actor snapshots at all.
- Owner must approve exact field set, retention alignment and historical display wording (snapshot vs "former user").
- Owner must approve system/platform actor display labels.
- Definer audit-writer changes require implementation authorization.
- Snapshots increase audit metadata slightly; fields are limited to name/role/clinic/time and are clinic-scoped.

---

## 7. Evidence required before implementation authorization
- Fresh independent validation that V-01 is resolved in design.
- Signed owner decisions for snapshot adoption, field set, retention, display labels and definer changes.
- Static evidence that all 27 `write_audit` call sites and all definer audit writes use the reserved-key contract (after implementation, separately authorized).
- Scenario 63 and 66–69 green on real PostgreSQL with role-separated DB (after implementation).

---

## 8. Confirmation
No source code, tests, migrations, database objects, security configuration or production systems were modified. No DDL/DML, commit, push or deployment occurred. Earlier O12 documents remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
