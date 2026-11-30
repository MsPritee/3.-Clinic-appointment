# CF-SEC-1-C — O12 Stage-1 V-01 Final Independent Validation

**Date:** 2026-11-25
**Scope:** Read-only validation of `CF_SEC_1_C_O12_STAGE1_V01_CORRECTION.md` against actual audit-writing paths, trusted identity resolution, database functions and the complete O12 design chain.
**Verdict:** **NEEDS CORRECTIONS** — V-01 itself is sound, but the correction does not enumerate all definer audit paths and leaves two precision gaps.

---

## 1. V-01 disposition

**V-01 (Medium — caller-supplied `actor_snapshot` collision): RESOLVED IN DESIGN WITH GAPS.**

The corrected contract properly makes `actor_snapshot` a reserved server-controlled key, removes caller-supplied values, constructs snapshots from verified context and authoritative records, and forbids fabrication when identity/membership is unverifiable. The remaining issues below are completeness/precision corrections, not a failure of the core integrity design.

---

## 2. All audit-writing paths reviewed

### 2.1 Application-level central writer
- `app/services/audit.py:write_audit` — `AuditLog(..., meta=meta or {})`; no reserved-key filtering today (the V-01 correction is a future implementation contract).
- **27 call sites** found across `app/services/*.py` and `app/api/v1/*.py`.
- Inspected meta construction: all use fixed server-defined keys (`reference`, `invoice_id`, `amount_minor`, `email`, `role`, `fields`, `delay_minutes`, etc.). No call site passes a raw user-controlled JSON object as `meta`.
- Caller-supplied values appear only as values inside fixed keys, not as arbitrary key/value maps.

### 2.2 Database / definer audit paths (actual migrations)
| Function | Migration | Audit action | V-01 doc coverage |
|---|---|---|---|
| `app.auth_register_user` | `f0a7c3b91e47:145` | `user.registered` | Covered |
| `app.auth_revoke_all_sessions` | `f0a7c3b91e47:190` | `sessions.revoked_all` | **Not enumerated — see V-02** |
| `app.auth_consume_verify_token` | `f0a7c3b91e47:259` | `email.verified` | **Not enumerated — see V-02** |
| `app.auth_consume_reset_token` | `f0a7c3b91e47:383` | `password.reset` | **Not enumerated — see V-02** |
| `app.platform_set_clinic_status` | `d9c2e4b17f60:548` | clinic status change audit | Covered |
| Proposed `app.create_clinic_user` | future | `staff.created` | Covered generically |

These functions write `meta = '{}'::jsonb` and have no clinic context, so they are low-risk by construction, but the correction must enumerate them explicitly.

### 2.3 Direct application inserts
- No direct `AuditLog(...)` constructor outside `write_audit` (`app/models/platform.py:110` is the model only).
- Runtime role has `SELECT`/`INSERT` on `audit_logs` (E-07), so a future direct SQL path could bypass the application contract; no DB-level reserved-key constraint exists. This is an application-trust assumption, not currently a V-01 failure.

---

## 3. New findings

### V-02 (Medium) — incomplete definer audit-path enumeration
**Evidence:** `CF_SEC_1_C_O12_STAGE1_V01_CORRECTION.md` §3.3 lists only `auth_register_user` and `platform_set_clinic_status` as definer audit writers. Actual migrations show three additional functions inserting into `audit_logs`: `auth_revoke_all_sessions`, `auth_consume_verify_token`, `auth_consume_reset_token` (`f0a7c3b91e47:190,259,383`).
**Security impact:** if snapshot adoption proceeds, these paths could be omitted from the reserved-key/no-clinic-snapshot rule, creating inconsistent audit semantics. Current `{}` meta makes exploitation unlikely, but the design must cover every path.
**Required correction:** enumerate all five existing definer audit writers plus proposed helpers; state explicitly that all write `meta={}` and never create clinic-user snapshots; add them to scenario 68.

### V-03 (Low) — `actor_user_id` parameter not explicitly excluded as snapshot source
**Evidence:** `write_audit` accepts `actor_user_id` separately from context; V-01 doc says identity comes from verified context, but does not explicitly say "never from the `actor_user_id` argument".
**Security impact:** an implementation could derive snapshot identity from `actor_user_id`, which for public/system events is `None` and for self-registration is the target user rather than an authenticated clinic actor. This could fabricate or misattribute clinic snapshots.
**Required correction:** add explicit rule: snapshot identity/clinic/role are derived only from trusted request context and authoritative membership rows; the `actor_user_id` argument is audit attribution metadata and must not be used as a snapshot source.

### V-04 (Low) — direct runtime INSERT bypass not explicitly scoped
**Evidence:** runtime has INSERT on `audit_logs` (E-07); no DB constraint reserves `actor_snapshot`.
**Security impact:** application-only enforcement assumes trusted code. A future direct SQL write could bypass reserved-key semantics.
**Required correction:** state explicitly that V-01 is an application-trust control, not a DB-level integrity guarantee; add a test that a direct runtime INSERT with forged `actor_snapshot` is either prevented by DB design (if adopted) or recorded as accepted residual risk with monitoring. This is an owner risk decision if DB enforcement is not required.

---

## 4. Actor-type validation

| Actor | Trusted source | Snapshot permitted | Missing identity behavior | Historical display |
|---|---|---|---|---|
| Clinic staff | `context.user_id` + trusted clinic + active membership | Yes, if owner adopts snapshots | No snapshot | Display-only; no current authorization |
| Public/unauthenticated | none (`actor_user_id=None`) | No | server-side "public" label | Display-only label |
| Self-registration | definer-verified new user, no clinic | No clinic snapshot | "system/registration" label | Display-only label |
| Platform administration | platform context + `platform_admins` | Platform role only if verified; no clinic membership implied | no snapshot | Display-only; not clinic rights |
| Future worker/system | owner-defined service identity | No clinic snapshot unless designed context (F-11) | explicit system label | Display-only |

No actor category was found where a clinic-user snapshot could be legitimately fabricated from platform or system identity under the corrected contract.

---

## 5. Scenario 63 / 66–69 assessment
- **63:** adequate for central writer; add assertion that `actor_user_id` argument is not used as snapshot source (V-03).
- **66:** public booking no snapshot — adequate.
- **67:** platform actor verification — adequate in intent; must specify authoritative `platform_admins` lookup function (currently `app.is_platform_admin()` exists but returns boolean only; role display may need a verified helper).
- **68:** definer path — **expand** to all five definer audit writers (V-02).
- **69:** missing identity no snapshot — adequate.
- Missing: direct runtime INSERT bypass test (V-04).

---

## 6. Historical consistency
The V-01 correction preserves the earlier chain; no contradiction with atomic cutover, tuple cleanup, STAFF OR PUBLIC union, worker boundary, platform audit assertion or transaction contract. The gaps are additions, not reversals.

---

## 7. Owner decisions still pending
V-02/V-03/V-04 are technical corrections. Owner decisions remain: snapshot adoption, field set, retention, display labels, platform/system actor labels, definer audit changes, T-01/T-02/T-03, N-02, N-04, D4, F-11, F-09, ANCHOR-1–7, G2 scope, D3 final O12 authorization.

---

## 8. Residual risks
- Application-only reserved-key enforcement depends on code discipline; no DB-level constraint today.
- Snapshot metadata increases audit payload slightly; privacy decision required.
- Platform role display needs verified lookup design.

---

## 9. Implementation authorization boundary
This validation is read-only. It does not authorize implementation, DDL/DML, grants, policies, functions, production access, commit, push or deployment. Prior approvals do not authorize O12 implementation.

## 10. Confirmation
No code, tests, migrations, database objects, security configuration or production systems were modified. No DDL/DML was executed. Earlier O12 documents remain unchanged.

**O12 remains unresolved. G2 remains open. O12 implementation remains unauthorized.**
