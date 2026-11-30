# CF-SEC-1-C — O12 Stage-1 V-02 / V-03 / V-04 Audit Integrity Corrections

**Date:** 2026-11-25
**Status:** DESIGN CORRECTION FOR VALIDATION. NOT IMPLEMENTATION AUTHORIZATION.
**Addresses:** V-02, V-03, V-04 from `CF_SEC_1_C_O12_STAGE1_V01_FINAL_VALIDATION.md`.
**Boundary:** Read-only investigation and documentation. No application/test code, migration, database object, role, grant, privilege, policy or SECURITY DEFINER function was changed. No DDL/DML. No production access. Earlier O12 documents remain unchanged.

---

## 1. Findings and dispositions

| ID | Original finding | Disposition |
|---|---|---|
| V-02 (Medium) | V-01 correction omitted three definer audit writers | **RESOLVED IN DESIGN** — all five enumerated with actor/snapshot rules; scenario 68 revised |
| V-03 (Low) | `write_audit.actor_user_id` not explicitly excluded as snapshot source | **RESOLVED IN DESIGN** — explicit prohibition and negative scenario 70 |
| V-04 (Low) | Database trust boundary not explicit; runtime INSERT on `audit_logs` | **RESOLVED IN DESIGN** — Option A/B comparison and direct-INSERT scenario 71; owner selection pending |

---

## 2. V-02 — Complete SECURITY DEFINER audit-writer inventory

### 2.1 Verified functions

| # | Function | Migration / location | Owner / mode / search_path | Audit fields | Actor identity source | `actor_snapshot` | Meta handling | Transaction | EXECUTE grants |
|---:|---|---|---|---|---|---|---|---|---|
| 1 | `app.auth_register_user(text,text,text,text)` | `f0a7c3b91e47:104-157`; INSERT at `:145` | `clinicflow_definer`; SECURITY DEFINER; `pg_catalog, public` | `actor_user_id=v_user_id` (newly created user), `action='user.registered'`, `resource_type='user'`, `resource_id=user_id`, `meta='{}'`, `created_at=now()` | New user id generated in function; no authenticated clinic actor | **Not permitted** — no clinic context; use "system/registration" display label | Fixed `{}`; no caller JSONB accepted for meta | Caller transaction (definer does not commit) | `clinicflow_auth` only; PUBLIC revoked |
| 2 | `app.platform_set_clinic_status(uuid,text,text)` | `d9c2e4b17f60:471`, INSERT at `:548`; grants `:589-590`; platform grants `d3a7f1c9b205:56-62` | `clinicflow_definer`; SECURITY DEFINER; pinned search_path | `actor_user_id=app.current_user_id()` (legacy getter; delegates to trusted after cutover), action clinic status change, clinic-scoped | Verified platform context; must be independently checked via platform admin helper | **Not a clinic-user snapshot**; platform role only if verified from `platform_admins`; target clinic id only if trusted operation target | Fixed audit meta; no caller JSONB for snapshot | Caller transaction; route `db.commit()` in `platform.py` | `clinicflow_app` grant at d9c2; platform role grant in `d3a7f1c9b205`; PUBLIC revoked |
| 3 | `app.auth_revoke_all_sessions(uuid)` | `f0a7c3b91e47:168-200`; INSERT at `:190` | `clinicflow_definer`; SECURITY DEFINER; `pg_catalog, public, app_private` | `actor_user_id=p_user_id`, `action='sessions.revoked_all'`, `meta='{}'` | Target user id passed to auth function; no clinic actor | **Not permitted** — no clinic context | Fixed `{}` | Caller transaction | `clinicflow_auth` only |
| 4 | `app.auth_consume_verify_token(text)` | `f0a7c3b91e47:210-270`; INSERT at `:259` | `clinicflow_definer`; SECURITY DEFINER; `pg_catalog, public` | `actor_user_id=v_user_id` from token, `action='email.verified'`, `meta='{}'` | Token-derived user; no clinic context | **Not permitted** | Fixed `{}` | Caller transaction | `clinicflow_auth` only |
| 5 | `app.auth_consume_reset_token(text,text)` | `f0a7c3b91e47:287-395`; INSERT at `:383` | `clinicflow_definer`; SECURITY DEFINER; `pg_catalog, public, app_private` | `actor_user_id=v_user_id` from token, `action='password.reset'`, `meta='{}'` | Token-derived user; no clinic context | **Not permitted** | Fixed `{}` | Caller transaction | `clinicflow_auth` only |

All five write `meta='{}'::jsonb` and cannot accept caller-controlled `actor_snapshot` through a JSONB parameter. Their actor `user_id` values are attribution targets, not trusted clinic-user context. They must not generate clinic-user snapshots.

### 2.2 Uniform rule
- No definer function may construct `actor_snapshot` from `p_user_id`, token-derived ids, or platform identity unless a specific verified clinic-user context exists.
- Platform snapshot, if owner adopts snapshots, must use verified platform identity and authoritative `platform_admins` status; no clinic membership is implied.
- Future `app.create_clinic_user` must either write the audit row itself from trusted clinic context or call the same central trusted audit writer; it must not accept caller snapshot data.

### 2.3 Revised scenario 68
Scenario 68 is expanded into five subcases:
- **68a** `auth_register_user` — audit has no clinic snapshot; meta `{}`; no caller override.
- **68b** `platform_set_clinic_status` — actor from verified platform context; no clinic-user snapshot; platform role only if verified.
- **68c** `auth_revoke_all_sessions` — no clinic snapshot; target user id attribution only.
- **68d** `auth_consume_verify_token` — no clinic snapshot; token-derived attribution only.
- **68e** `auth_consume_reset_token` — no clinic snapshot; token-derived attribution only.
Each asserts `actor_snapshot` absent or limited to owner-approved platform fields; no caller JSONB can inject or overwrite it.

---

## 3. V-03 — Prohibit `actor_user_id` as snapshot identity

### 3.1 Contract
`write_audit.actor_user_id` is an **audit-event attribution argument** only. It is not an authoritative identity source for `actor_snapshot`.

Snapshot construction must use only:
- verified request context (`context.user_id`, trusted clinic binding);
- authoritative `users` record for `full_name`;
- authoritative active `clinic_memberships` row for `role`;
- server-generated timestamp (`now()`).

`actor_user_id` must never override or establish:
- snapshot user identity,
- `full_name`,
- `role`,
- `clinic_id`.

### 3.2 Negative scenario 70
- Trusted request context belongs to user A in clinic X.
- Caller supplies `actor_user_id = user B` (from another clinic/user) to `write_audit` through an application call path.
- Expected: stored snapshot, if snapshots are enabled, represents verified user A/clinic X or is absent if verification fails; it must not represent B.
- Event-level actor attribution follows its separately documented authorization contract (may be B for system/target events), but that attribution must not change snapshot integrity.
- Test asserts no B fields appear in `actor_snapshot` and no cross-clinic data is exposed.

---

## 4. V-04 — Database trust boundary

### 4.1 Verified current state
- Runtime role has `INSERT` on `audit_logs` (E-07: `audit_logs|t|t|f|f` for SELECT/INSERT/UPDATE/DELETE). Application audit writes use this privilege via ORM.
- No database constraint or trigger reserves `actor_snapshot` in `audit_logs.meta`.
- `write_audit` assigns caller `meta` directly to JSONB; V-01 correction is an application-level contract.
- Therefore application-level reserved-key protection **does not** prevent direct SQL `INSERT` by a runtime credential holding the privilege. No DB-level integrity guarantee exists today.

### 4.2 Option A — Application-trust boundary (design, not selected)
- Trusted application writer strips/overwrites `actor_snapshot`; direct SQL INSERT remains technically capable of forged snapshot metadata.
- Required operational controls: CI grep forbidding direct `AuditLog(...)` or `audit_logs` INSERT outside the trusted writer; code-owner review; logging/monitoring for anomalous audit rows; explicit owner risk acceptance.
- Residual risk: a compromise of the runtime credential or a future untrusted code path can insert forged audit metadata.
- This option does not weaken current privileges.

### 4.3 Option B — Database enforcement (design, not selected)
Goal: make `actor_snapshot` server-controlled at the database layer while preserving legitimate application and definer paths.

Proposed design:
1. Create definer-owned `app.write_audit_event(...)` with parameters for event attribution and non-reserved meta only; it constructs `actor_snapshot` from trusted context and authoritative rows, then inserts `audit_logs`.
2. `REVOKE INSERT ON audit_logs FROM clinicflow_app, clinicflow_rls_runtime` — requires caller-impact analysis: all 27 application call sites must be migrated to the definer writer; no direct ORM `AuditLog(...)` may remain.
3. Grant `EXECUTE` on the definer writer only to `clinicflow_rls_runtime`; PUBLIC revoked; definer owns table access via ownership/BYPASSRLS.
4. Existing five definer functions that insert directly may continue if they never write snapshots, or be migrated to the same writer for consistency; decide explicitly.
5. Add a trigger or CHECK constraint only if it can be scoped without blocking definer paths — not assumed possible; static analysis required.
6. Migration sequencing: deploy application writer migration first, then privilege revocation; rollback reverses privilege change first. Rehearse on disposable DB.
7. Audit results and evidence captured; no broad privilege removal before caller-impact analysis.

### 4.4 Direct-INSERT scenario 71
- Precondition: runtime credential with current privileges; forged `actor_snapshot` in a direct SQL INSERT.
- Under current behavior / Option A: INSERT succeeds with forged metadata; this demonstrates the limitation. Owner must accept residual risk with controls, or reject.
- Under Option B: direct INSERT is denied (42501) because runtime lacks INSERT; only definer writer path succeeds and constructs authoritative snapshot.
- Test must assert which option is active and expected result accordingly; do not claim enforcement before implementation.

---

## 5. Owner decisions and residual risks
- Select V-04 Option A (application-trust + risk acceptance) or Option B (database enforcement + privilege migration).
- Approve snapshot adoption, field set, retention and display labels (prior pending).
- Approve definer audit writer changes if Option B selected.
- Residual risks under Option A: forged direct audit metadata possible by runtime SQL; monitoring required.
- Residual risks under Option B: migration complexity and caller-impact across 27 call sites; definer high-privilege surface.

---

## 6. Evidence required before implementation authorization
- Fresh independent validation of V-02/V-03/V-04 corrections.
- Signed owner decision on V-04 A/B.
- Static evidence that all five definer functions and 27 app call sites follow the selected contract (after implementation).
- Scenario 68a–e, 70 and 71 green on real PostgreSQL with role-separated DB (after implementation).
- Caller-impact analysis and rollback rehearsal for Option B, if selected.

---

## 7. Confirmation
No source code, tests, migrations, database objects, roles, grants, RLS policies, SECURITY DEFINER functions or security configuration were modified. No DDL/DML, production access, commit, push or deployment occurred. Earlier O12 documents remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
