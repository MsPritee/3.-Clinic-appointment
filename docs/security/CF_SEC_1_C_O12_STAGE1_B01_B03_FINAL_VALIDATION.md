# CF-SEC-1-C — O12 Stage-1 B-01 / B-02 / B-03 Final Focused Validation

**Date:** 2026-11-25
**Scope:** Read-only validation of `CF_SEC_1_C_O12_STAGE1_B01_B03_CORRECTIONS.md` against source, migrations, prior O12 review chain and acceptance scenarios.
**Verdict:** **NEEDS CORRECTIONS** — B-01 and B-03 are validated; B-02 has one medium technical gap before it can be included in the owner decision package.

---

## 1. B-01 — Logical expiry validation

**Disposition: VALIDATED.**

Verified facts:
- Authorization-relevant trusted getters all filter `expires_at > pg_catalog.now()`:
  - `trusted_user_id()` — `f0a7c3b91e46:266`
  - `trusted_clinic_id()` — `f0a7c3b91e46:290`
  - `trusted_context_kind()` — `f0a7c3b91e46:313`
  - `trusted_staff_clinic_id()` — `a20000000001:307`
  - `trusted_clinic_user_id()` — `b5c100000001:50`
- `begin_request_context`, `begin_clinic_context` and `begin_public_context` validate session/context expiry at establishment (`f0a7c3b91e46:120`, `a20000000001:192,207`) and delete all rows for the current backend before inserting (`f0a7c3b91e46:156,220,334`; `a20000000001:115,228`).
- No migration contains `DELETE FROM app_private.request_context WHERE expires_at < now()`; migration-wide search confirmed no physical sweeper.
- The correction document explicitly states logical expiry only and does not claim automatic physical deletion.
- Scenario 43 separates logical rejection from physical row persistence and verifies no context reuse or cross-backend deletion.

No getter or context path was found that omits expiry enforcement.

---

## 2. B-02 — Historical actor snapshots validation

**Disposition: NEEDS CORRECTION — finding V-01.**

### Validated parts
- Snapshot field set limited to `full_name`, `role`, `clinic_id`, `captured_at` — no email/phone/hash/tokens.
- Explicit separation of current authorization (unchanged strict membership/role) from historical display; deleted membership continues to deny current access.
- Historical snapshot cannot establish identity or authorization; clinic scoping prevents cross-clinic display.
- Retention follows `audit_logs`; privacy boundary documented; owner decision required for adoption and wording.

### V-01 (Medium) — caller-supplied `meta` can collide with reserved snapshot key
**Evidence:** `app/services/audit.py:write_audit(db, clinic_id, actor_user_id, action, resource_type, resource_id=None, meta=None)` accepts a caller-supplied JSONB `meta` dict and assigns it directly: `AuditLog(..., meta=meta or {})` (`app/models/platform.py:110-123`). Multiple services pass meta dicts built from request-derived values (e.g., `billing.py` payment/refund meta, `booking.py` appointment meta, `availability_ops.py` exception meta).
**Security concern:** the corrected design places the snapshot under `audit_logs.meta["actor_snapshot"]`. Unless the reserved key is enforced by trusted code, a caller that can influence a `meta` dict could supply or overwrite `actor_snapshot`, turning a historical-display field into caller-controlled data. That would violate "captured from trusted server-side identity/context, never caller-supplied metadata."
**Required correction:** specify that `write_audit` (or a trusted definer audit writer) reserves and overwrites `actor_snapshot` from server-side `context.user_id`, `context.clinic_id`, live membership role and `now()`; strip any caller-supplied value for that key before insert. Alternatively use a dedicated trusted column/table outside caller meta. Add a test that submitting a forged `actor_snapshot` in any API payload is ignored or rejected and the stored value matches server-side context.
**Blocks owner decision package?** Yes — this is a technical correction, not merely an owner choice.

---

## 3. B-03 — Transaction atomicity validation

**Disposition: VALIDATED.**

Verified actual callers:
- `app/api/v1/clinic.py:250-...` `create_staff`: `admin_only_rls`; builds User/Membership/Doctor, `write_audit`, single `db.commit()` at end.
- `app/api/v1/catalog.py:244-...` `create_doctor`: same pattern, single `db.commit()` at end.
- `app/api/deps.py:get_request_db` owns rollback/close; routes own commit.
- `app/services/audit.py:write_audit` adds `AuditLog` to session without committing.

Design contract verified as consistent:
- Definer helper must not commit; invoked via `db.execute` in caller transaction; no autonomous transaction permitted.
- User, membership, audit and doctor-profile/service links participate in caller transaction; failure rolls back all.
- Nested savepoints, if used, remain within caller transaction; no separate connection.
- Errors propagate as `DBAPIError` and must be mapped to sanitized `AppError`/`ConflictError`.
- Scenario 62 correctly forces doctor-profile failure after earlier operations and asserts no partial `users`, `clinic_memberships`, `audit_logs` or `Doctor` row remains.

Distinction: current code already uses one commit at route end; the helper does not yet exist, so atomicity is a required implementation contract, not verified runtime behavior of the helper.

---

## 4. Scenario validation (43, 62–65)
- **43 (B-01):** adequate — tests logical rejection, possible physical persistence, no reuse, no cross-backend deletion. Do not assert physical removal.
- **62 (B-03):** adequate — failure injection after user/membership/audit; asserts full rollback and sanitized error.
- **63 (B-02):** adequate in intent, but must include forged `actor_snapshot` input test (V-01).
- **64 (B-02):** adequate for minimal display fields; add assertion no email/phone/hash in stored snapshot.
- **65 (B-02):** adequate — audit ACL test applies to snapshot.

---

## 5. Historical consistency
The corrections preserve the earlier chain:
- No contradiction with atomic M1/M2/M3 cutover, DB-first rollback, public-context tuple cleanup, STAFF OR PUBLIC union, worker fail-closed boundary, platform audit assertion, or existing trusted policies.
- F/R/N/T dispositions remain consistent; V-01 is new and affects only B-02.
- Scenarios 1–65 remain coherent; scenario 43 revised, 62–65 added.

---

## 6. Remaining owner decisions (unchanged plus V-01 correction)
- V-01 is a technical correction, not an owner decision.
- B-02 snapshot adoption, field set, retention and historical display wording — owner design decision.
- T-01 cleanup authorization; T-02 receptionist permission; T-03 user-creation semantics/global-email eligibility; N-02 manifest/registry/tool; N-04 A/B; D4; F-11; F-09; ANCHOR-1–7; G2 scope; D3 final O12 authorization.

---

## 7. Residual risks
- Expired context rows persist physically until backend reuse; bounded logically, not globally swept.
- Audit snapshot, if adopted, increases retained PII surface (name/role only) and requires privacy sign-off.
- Transaction atomicity depends on strict no-commit discipline in the new helper; scenario 62 must be a release gate.

---

## 8. Explicit implementation authorization boundary
This validation is read-only. It does not authorize implementation, migrations, grants, policy changes, function creation, production access, commit, push or deployment. Prior OD-5/D1/D2/D5/D7 approvals do not authorize O12 implementation.

## 9. Confirmation
No code, tests, migrations, database objects, security configuration or production systems were modified. No DDL/DML was executed. Earlier O12 documents remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
