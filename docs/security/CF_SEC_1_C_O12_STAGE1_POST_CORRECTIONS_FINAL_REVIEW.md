# CF-SEC-1-C — O12 Stage-1 Post-Corrections Final Independent Review

**Date:** 2026-11-25
**Task type:** Strictly read-only independent security design review.
**Verdict:** **NEEDS CORRECTIONS** — one technical inaccuracy and two precision gaps remain. No fundamental architectural flaw was found.

---

## 1. Scope and methodology
Reviewed the ten-document O12 chain plus actual repository evidence:
- Stage-0 evidence S-00…S-16 and G2 baseline E-00…E-12.
- Migrations `a6fc060e752a`, `ec102d445fbc`, `b4e7c2a91d38`, `c2e8b47f1a63`, `a20000000001`, `a21a/b`, `a22g`, `a23b/c/p`, `b5c100000001`, `f0a7c3b91e45`…`4c`.
- Source: `app/api/deps.py`, `app/db/session.py`, `app/api/v1/clinic.py`, `app/api/v1/catalog.py`, `app/api/v1/billing.py`, `app/services/billing.py`, `app/services/auth.py`, `app/services/tenancy.py`, `app/worker.py`, schemas and conftest.
- No new database command was executed; findings are based on preserved evidence and source.

---

## 2. Evidence and source references

| Claim | Source | Check |
|---|---|---|
| Ledger PK and kind check | `f0a7c3b91e46:54-70` | Verified |
| Delete-before-insert in begin functions | `a20000000001:115,228,275,408`; `f0a7c3b91e46:156,220,334` | Verified |
| Public context TTL 15 min | `f0a7c3b91e46:211-226` | Verified |
| Clinic TTL `LEAST(session, auth_context, now+5m)` | `a20000000001:240-253` | Verified |
| No physical expiry sweeper found | migration-wide search: no `DELETE ... WHERE expires_at < now()` | **Verified — see B-01** |
| Runtime `users` INSERT revoked | `f0a7c3b91e48:26` | Verified |
| No `users` INSERT policy | E-03 / S-07 | Verified |
| `auth_register_user` granted only to auth role, `is_verified=false` | `f0a7c3b91e47:104-155` | Verified |
| Billing role gates admin/receptionist | `billing.py:43,58-60` | Verified |
| Admin-only staff/doctor creation | `clinic.py:44-68`, `catalog.py:65-101` | Verified |
| Worker fail-closed | `worker.py:31-56` | Verified |

---

## 3. Full finding disposition matrix

### 3.1 Original F-01 … F-14
| ID | Severity | Disposition | Confirmation |
|---|---|---|---|
| F-01 | Critical | RESOLVED | `TRUSTED_USER()` continuity proved; no contradiction in corrected chain. |
| F-02 | Critical | RESOLVED IN DESIGN | Tuple-matched cleanup now specified; B-01 TTL wording gap remains. |
| F-03 | Critical | RESOLVED IN DESIGN | Gate prerequisite explicit; infrastructure absent and classified. |
| F-04 | High | RESOLVED IN DESIGN | Runtime-only grant and slug-derived clinic documented. |
| F-05 | High | RESOLVED | Atomic cutover preserved. |
| F-06 | Medium | PARTIALLY RESOLVED — D4 | Suspended-clinic admin semantics still owner decision. |
| F-07 | Medium | RESOLVED | Idempotency expression preserved. |
| F-08 | Low | RESOLVED | WITH CHECK clarified. |
| F-09 | Medium | RESOLVED IN DESIGN — F-09 acceptance | Reverse rollback preserved. |
| F-10 | Medium | RESOLVED | Platform audit assertion preserved. |
| F-11 | High | RESOLVED IN DESIGN — owner decision | Disabled-worker boundary intact. |
| F-12 | Medium | RESOLVED | Real-PG test mandate intact. |
| F-13 | Medium | RESOLVED | Nonce isolation tests present. |
| F-14 | Low | RESOLVED IN DESIGN — A/B pending | Union model preserved. |

### 3.2 R-01 … R-05
| ID | Disposition | Confirmation |
|---|---|---|
| R-01 | RESOLVED | Users policies corrected; auth policies unchanged; helpers address other-user lookups. |
| R-02 | RESOLVED | TTL table correct; B-01 concerns physical cleanup wording, not values. |
| R-03 | CORRECTLY UNRESOLVED INFRASTRUCTURE | Manifest/registry absent and classified. |
| R-04 | RESOLVED IN DESIGN | Cleanup contract complete except B-01. |
| R-05 | RESOLVED IN DESIGN | A/B owner selection pending. |

### 3.3 N-01 … N-04
| ID | Disposition | Confirmation |
|---|---|---|
| N-01 | RESOLVED IN DESIGN — owner decisions | Helpers specified; global-email and creation semantics pending. |
| N-02 | UNRESOLVED INFRASTRUCTURE | Gate cannot be enforced today. |
| N-03 | RESOLVED IN DESIGN | Tuple matching corrected; B-01 TTL wording. |
| N-04 | RESOLVED IN DESIGN | STAFF OR PUBLIC union intact. |

### 3.4 T-01 … T-03
| ID | Disposition | Confirmation |
|---|---|---|
| T-01 | RESOLVED IN DESIGN WITH B-01 | Element-wise tuple matching validated; TTL fallback wording needs correction. |
| T-02 | RESOLVED IN DESIGN — owner approval | Explicit admin/receptionist check; receptionist approval pending. |
| T-03 | RESOLVED IN DESIGN WITH B-02/B-03 | Definer helper validated; atomicity detail and lookup-status gap remain. |

---

## 4. T-01 validation — public cleanup

### Verified correct
- `unnest(p_nonces, p_backend_pids, p_backend_starts) WITH ORDINALITY` yields positional tuples; `rc.nonce = k.nonce AND rc.backend_pid = k.pid AND rc.backend_start = k.start_ts` prevents cross-product matching.
- Cardinality validation and NULL-component rejection are explicit; PostgreSQL `unnest` padding cannot occur because lengths are equal.
- Duplicate exact tuples are harmless; repeated cleanup returns 0 (idempotent).
- PID reuse with different `backend_start` cannot match; cleanup on a different connection can target the captured establishment tuple.
- `kind='public'` restricts deletion to public rows; user/clinic rows cannot be deleted by this function.

### Gaps
- **B-01 (Medium):** the design states "untracked nonce expires at 15 min; TTL removes them" and "TTL fallback removes abandoned contexts safely." Verified migrations have **no sweeper** that physically deletes expired ledger rows. Expiry is enforced only by getter predicates (`expires_at > now()`) and by the next `begin_*` deleting all rows for that backend. Rows on unused backends persist indefinitely. Security impact: fail-closed authorization remains intact, but cleanup/evidence claims are overstated and storage is unbounded. Required correction: either add an authorized definer sweeper (e.g., `app.sweep_expired_contexts()` with bounded batch and audit) or explicitly state "logical expiry only; physical deletion occurs on next context establishment or explicit cleanup" and remove claims of TTL removal. Test 43 must be revised accordingly.

---

## 5. T-02 validation — clinic user-name lookup

### Verified correct
- Callers: `billing.py:86/585`; billing routes allow `clinic_admin` or `receptionist` (`billing.py:43,58-60`). No doctor/patient caller found.
- Helper binds `p_clinic_id = app.trusted_staff_clinic_id()` and requires `app.trusted_clinic_user_id()`; caller-controlled clinic IDs cannot establish authority.
- Explicit membership check with `role IN ('clinic_admin','receptionist')` inside the definer boundary; no reliance on module purpose.
- Returns only `id, full_name`; definer-owned, pinned search_path, PUBLIC revoked, runtime-only grant.
- Cross-clinic target ids produce no rows; malformed arrays rejected.

### Gaps
- **B-02 (Low):** target-user authorization requires a `clinic_memberships` row for the clinic "any status". A historical payment actor whose membership was deleted will have no display name. Not a security defect, but the functional behavior must be documented and tested.
- Receptionist permission remains a pending owner decision, correctly separated.

---

## 6. T-03 validation — admin-created users

### Verified correct
- Only `admin_only_rls` routes (`clinic.py:256`, `catalog.py:248`) create staff/doctors; role is clinic_admin from trusted context.
- Runtime `users` INSERT revoked (`f0a7c3b91e48`) and no INSERT policy exists; proposed definer helper avoids a broad policy.
- `p_role` restricted to `clinic_admin|receptionist|doctor`; platform/admin escalation excluded.
- Trusted clinic binding prevents arbitrary clinic IDs; audit actor is trusted clinic user; password hash passed as bind parameter (engines use `hide_parameters=True`).
- Existing `auth_register_user` is unsuitable (auth-only grant, `is_verified=false`, no membership), correctly identified.

### Gaps
- **B-03 (Low):** atomicity is stated for user+membership+audit but the doctor profile/service assignment in `create_doctor` remains outside the helper. The design must explicitly state that the definer function does **not** commit and that the caller's single transaction covers helper + doctor profile; otherwise a partial registration (user+membership without doctor profile) can occur on later failure.
- Owner decision on global-email lookup eligibility and `is_verified=true` for admin-created accounts remains pending.

---

## 7. Acceptance test coverage assessment (1–61)
- Scenarios 1–34: real PostgreSQL RLS, cover forgery, missing/malformed/expired context, cross-backend, pool reuse, worker, rollback, public cleanup, public writes. Adequate.
- 35–39: N-01 helpers; require implementation. Adequate with B-02 test addition.
- 40–41: readiness gate; require future infrastructure.
- 42–43 and 49–51: T-01 tuple cleanup; adequate, but 43 must reflect B-01 (logical vs physical expiry).
- 52–54: T-02 role denial; adequate, receptionist outcome pending owner.
- 55–61: T-03 registration; adequate, add test for no internal COMMIT / full rollback across doctor profile failure (B-03).
- **Missing:** expired-row persistence/sweeper test; duplicate nonce with different tuple test; test that helper returns no row for membership-deleted actor (B-02).
- No test relies solely on application mocks; all security-critical tests specify real PostgreSQL RLS.

---

## 8. Remaining technical blockers
| ID | Severity | Issue | Blocks implementation authorization? |
|---|---|---|---|
| B-01 | Medium | TTL removal claim inaccurate; no physical sweeper | Yes — wording/design correction required |
| B-02 | Low | Membership-status behavior for historical actors undocumented | No — document + test |
| B-03 | Low | Transaction boundary across helper and doctor profile unspecified | Yes — design clarification required |

No Critical or High technical blocker remains.

---

## 9. Owner decision register (categories preserved)
| Item | Category | Status |
|---|---|---|
| T-01 cleanup function + app changes | Implementation authorization | Pending |
| T-02 receptionist lookup permission | Owner design decision | Pending |
| T-03 user-creation semantics / helper authorization | Design decision + implementation authorization | Pending |
| N-01 global-email lookup eligibility | Owner design decision | Pending |
| N-02 manifest/registry/cutover tool + signatories | Implementation authorization + governance | Pending; deployment blocker |
| N-03 cleanup function authorization | Implementation authorization | Pending (covered by T-01) |
| N-04 Alternative A vs B | Design decision / risk acceptance | Pending |
| D4 suspended-clinic admin semantics | Owner design decision | Pending |
| F-11 worker boundary | Design decision / risk acceptance | Pending |
| F-09 rollback acceptance | Risk acceptance | Pending |
| ANCHOR-1…7 | Evidence requirement / owner decisions | Pending |
| G2 scope | Evidence requirement | Pending |
| D3 final O12 authorization | Implementation authorization | Pending |

Prior OD-5, D1, D2, D5, D7 approvals are evidence/documentation authorizations only and do not authorize O12 implementation.

---

## 10. Residual risks
- Definer BYPASSRLS helpers remain high-value targets; minimal return sets and pinned search_path are required controls.
- Application-level role gates remain the authorization model for staff roles; RLS enforces tenant, not role — must not be misrepresented.
- Public-write DB enforcement (Alternative A) vs application-only (B) remains an unclosed design choice.
- Readiness gate cannot be mechanically enforced today.

---

## 11. Recommended next step
Issue a short correction note for B-01 (TTL wording/sweeper decision), B-02 and B-03, then return for final validation. After no technical blockers remain, the owner may consider a separate scoped implementation authorization. Do not implement before that decision.

---

## 12. Authorization boundary and confirmation
This review was strictly read-only. Only this new report was created. No earlier O12 document was modified. No code, test, migration, database object, role, grant, privilege, policy or function was changed. No DDL/DML, production access, commit, push or deployment occurred. **O12 remains unresolved; G2 remains open; implementation remains unauthorized.** This verdict is not implementation approval.
