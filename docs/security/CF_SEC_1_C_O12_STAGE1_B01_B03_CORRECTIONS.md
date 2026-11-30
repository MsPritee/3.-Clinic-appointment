# CF-SEC-1-C — O12 Stage-1 B-01 / B-02 / B-03 Final Corrections

**Date:** 2026-11-25
**Status:** DESIGN CORRECTION FOR FRESH VALIDATION. NOT IMPLEMENTATION AUTHORIZATION.
**Addresses:** `CF_SEC_1_C_O12_STAGE1_POST_CORRECTIONS_FINAL_REVIEW.md` findings B-01, B-02, B-03.
**Boundary:** Read-only investigation and documentation. No application/test code, migration, DDL/DML, database object, role, grant, privilege, RLS policy or SECURITY DEFINER function was changed. No production access. Earlier O12 documents remain unchanged.

---

## 1. Finding dispositions

| ID | Original finding | Root cause | Corrected design | Disposition |
|---|---|---|---|---|
| B-01 | TTL removal claim inaccurate; no sweeper exists | Design overstated `expires_at` as physical deletion | Logical-expiry-only contract; no automatic physical deletion guarantee; any sweeper requires separate authorization | **RESOLVED IN DESIGN** |
| B-02 | Historical actors with deleted membership undefined | `lookup_clinic_user_names` requires current membership; audit display needs separate policy | Current authorization unchanged; optional immutable display snapshot in `audit_logs.meta` with owner decision | **RESOLVED IN DESIGN — snapshot owner decision pending** |
| B-03 | `create_clinic_user` transaction boundary unspecified | Helper atomicity described without caller transaction contract | Helper must not commit; caller owns single transaction covering helper + doctor profile + audit; full rollback on any failure | **RESOLVED IN DESIGN** |

---

## 2. B-01 — Logical expiry only

### 2.1 Verified facts
- `app_private.request_context` has `expires_at`, index `request_context_expiry_idx` (`f0a7c3b91e46:54-79`).
- Trusted getters filter `rc.expires_at > pg_catalog.now()` (`f0a7c3b91e46:254-294`, `a20000000001:290-314`, `b5c100000001:36-53`).
- Migration-wide search found **no** `DELETE ... WHERE expires_at < now()` sweeper and no scheduled cleanup job.
- `begin_request_context`, `begin_clinic_context`, `begin_public_context` delete rows for the current backend before inserting a new one (`f0a7c3b91e46:156,220,334`; `a20000000001:115,228,275,408`).

### 2.2 Corrected contract
1. Trusted getters **reject** rows with `expires_at <= now()`, returning NULL. This is fail-closed authorization behavior.
2. Expired rows **may physically remain** in `app_private.request_context`. The index only supports efficient reads; it does not delete rows.
3. On the **next context establishment for the same backend**, the `begin_*` function deletes all existing rows for that backend before inserting the new one. This is backend-specific physical cleanup, not global TTL cleanup.
4. No automatic physical deletion guarantee exists for rows on backends never reused.
5. A future sweeper (e.g., `app.sweep_expired_contexts(...)`) requires separate design, least-privilege permission model, operational review, batching/rate limits, audit and explicit owner authorization. This addendum does not authorize or implicitly add one.

### 2.3 Revised acceptance scenario 43
**Scenario 43 (revised) — expired public context**
- Preconditions: real PostgreSQL, public context established with a short test expiry; row id/tuple captured; a second backend holds an unrelated public context.
- Step 1: advance clock or set test expiry past `now()`.
- Step 2: attempt tenant read/write using the expired context → **deny** (getter returns NULL).
- Step 3: query catalog directly (test-only admin view of row count) → expired row **may still exist** physically; this is not a failure.
- Step 4: establish a new context on the same backend → previous row for that backend is deleted; new row has a fresh nonce.
- Step 5: attempt to use the old nonce → no match; no authorization.
- Step 6: verify the second backend's context is unaffected by cleanup for the first backend.
- Expected evidence: denial logs, row-count observation, new-context transcript, no cross-backend deletion.
- Do **not** assert "TTL removed the row".

---

## 3. B-02 — Historical actor display after membership deletion

### 3.1 Current authorization rule (unchanged)
- `lookup_clinic_user_names` requires trusted clinic context, active caller membership with `clinic_admin` or `receptionist` role (receptionist pending owner approval), and target users with a membership row in the bound clinic.
- If a historical actor's membership is deleted, the helper returns **no row** for that id. This does not weaken current authorization; a deleted member cannot authorize anything.

### 3.2 Historical display policy (new)
Audit display is a separate concern from authorization. Proposed design:
- At audit-write time, capture an immutable display snapshot into `audit_logs.meta` under a reserved key, e.g.:
  ```
  "actor_snapshot": {
    "full_name": "<from users.full_name at write time>",
    "role": "<membership role at write time>",
    "clinic_id": "<bound clinic>",
    "captured_at": "<timestamp>"
  }
  ```
- Permitted fields: `full_name`, `role`, `clinic_id`, `captured_at` only. No email, phone, password hash, tokens, or cross-clinic membership data.
- Integrity protection: the snapshot is written by the same trusted transaction as the audit row; normal audit-table protections apply. Retention follows `audit_logs` retention policy. Audit rows are restricted to authorized readers.
- Query behavior: billing/receipt display first uses the current helper for active actors; for missing rows, falls back only to `audit_logs.meta.actor_snapshot` for the exact `(clinic_id, actor_user_id, action)` audit lineage. Retained display names never grant access or imply current membership.
- Privacy boundary: snapshot is minimal and clinic-scoped; no additional user information is exposed.

### 3.3 Owner decision required
Adopting immutable actor snapshots changes what is stored in audit metadata and retention/privacy posture. Owner must approve:
- whether to store `actor_snapshot` at all;
- exact field set and retention alignment;
- whether receipts may display historical names after membership deletion, or must show an explicit "former user" label.

If rejected, the documented behavior remains: deleted-membership actors display as unresolved/blank, with no cross-clinic lookup.

### 3.4 Acceptance scenarios
- **Scenario 63:** membership deleted after audit event; current authorization via helper denied; audit display uses approved snapshot or unresolved label per owner decision; no cross-clinic data exposed.
- **Scenario 64:** receipt generation with historical actor id after membership deletion shows only approved fields; no email/phone/role escalation.
- **Scenario 65:** audit reader without clinic authorization cannot read snapshot (existing audit ACL tests apply).

---

## 4. B-03 — Transaction boundary for `create_clinic_user`

### 4.1 Verified callers and current transaction behavior
- `app/api/v1/clinic.py:250-...` `create_staff`: builds User/Membership/Doctor, calls `write_audit`, then `db.commit()` once at end.
- `app/api/v1/catalog.py:244-...` `create_doctor`: same pattern with doctor profile and service links, then `db.commit()` once at end.
- Both use `get_db_with_rls_context` (alias of `get_request_db`); the dependency owns rollback/close, routes own commit.
- `app.services.audit.write_audit` adds an `AuditLog` to the session; it does not commit.

### 4.2 Required implementation contract (design only)
- `app.create_clinic_user(...)` is a PostgreSQL function invoked via `SELECT`/`db.execute` inside the caller's transaction. It **must not commit**; PL/pgSQL functions called in this manner cannot issue transaction control, and the design must preserve that.
- All of the following participate in the **single caller transaction**:
  1. `users` INSERT inside the definer helper;
  2. `clinic_memberships` INSERT inside the helper;
  3. `audit_logs` INSERT (either inside helper or immediately after via `write_audit`, but before caller commit);
  4. doctor profile `Doctor` INSERT and service links when the workflow requires it.
- The caller commits exactly once after all steps succeed. Any failure in any step rolls back the entire operation; no partial user, membership, audit or doctor row remains.
- Nested transactions/savepoints: if a caller uses `session.begin_nested()` for isolated validation, the helper must still operate inside that savepoint; no autonomous transaction is permitted. A savepoint rollback discards helper writes with the rest of the nested work.
- Error handling: database errors propagate as `DBAPIError`; API layer maps to sanitized `AppError`/`ConflictError` messages (e.g., `email_taken`, `MEMBERSHIP_EXISTS`) without exposing SQL text, constraint names, password hashes or DSNs.
- No broad `users` INSERT policy; runtime retains no direct INSERT on `users` (`f0a7c3b91e48`).

### 4.3 Acceptance scenario 62 (new)
**Scenario 62 — full rollback on doctor-profile failure**
- Preconditions: trusted clinic admin context; payload for doctor creation; forced failure injected in doctor-profile insert (e.g., invalid service link or test trigger), real PostgreSQL transaction.
- Steps: helper creates user successfully; helper creates membership successfully; audit insert succeeds; doctor-profile insert fails; exception propagates; caller dependency rolls back.
- Expected results: no `users` row for the test email; no `clinic_memberships` row; no `audit_logs` row for the attempted action; no `Doctor` row; API returns sanitized error; no secret material in response or logs.
- Evidence: database row-count assertions by test-only admin; API error body; log redaction check.

---

## 5. Remaining owner decisions
- B-01: whether to ever authorize a physical sweeper (not authorized here).
- B-02: adopt/reject actor snapshots, field set, retention and historical display wording.
- B-03: approve `create_clinic_user` helper and the single-caller-transaction contract.
- Prior pending: T-01 cleanup function authorization, T-02 receptionist permission, T-03 global-email eligibility, N-02 manifest/registry/tool, N-04 A/B, D4, F-11, F-09, ANCHOR-1–7, G2 scope, D3 final O12 authorization.

---

## 6. Residual risks and evidence required
- Expired ledger rows consume storage until backend reuse; bounded by per-backend delete and logical expiry, not global sweeper.
- Actor snapshots increase audit metadata; privacy/retention decision required.
- Transaction correctness depends on no hidden `commit()` in helper or service layer; static review + scenario 62 required before implementation authorization.
- Evidence required: fresh independent validation of this addendum; signed owner decision register; post-implementation (separately authorized) rollback rehearsal and evidence capture.

---

## 7. Confirmation
No source code, tests, database objects, security configuration or production systems were modified. No DDL/DML, commit, push or deployment occurred. Earlier O12 documents remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
