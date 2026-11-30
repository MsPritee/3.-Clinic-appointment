# ClinicFlow TN-01 — Owner Decision Brief (G-1, G-2, G-3)

**Date:** 2026-11-25
**Type:** Read-only decision-support document. No implementation, no database access, no SQL execution, no test execution.
**Related records:**
- `docs/audits/CLINICFLOW_TN01_RLS_AUTHORITY_DEEP_DIVE.md`
- `docs/audits/CLINICFLOW_TN01_DISPOSABLE_DB_VERIFICATION_PLAN.md`
- `docs/audits/CLINICFLOW_COMPLETE_SYSTEM_HEALTH_AUDIT.md`

> **Status: UNRESOLVED.** This brief does **not** decide G-1, G-2 or G-3 on behalf of the owner. It presents evidence, options and trade-offs so that the owner can record a decision. No implementation is authorized by this document. TN-01 remains open.

---

## 1. Purpose

Three decisions block any further TN-01 work. They are architectural/authority decisions, not coding choices, and must be made by the owner before any migration batch is authorized:

| Gate | Decision required | Blocks |
|---|---|---|
| **G-1** | Which database functions are the authoritative source of tenant identity in RLS policies | Every tenant-policy rewrite |
| **G-2** | Semantics of the `user`, `clinic` and `public` ledger row kinds, including what happens to user identity after `begin_clinic_context` | Membership policies, patient/doctor self-scope, public paths |
| **G-3** | Disposition of the stale production RLS script | Operational safety; docs and runbooks |

---

## 2. Evidence baseline (all CONFIRMED STATIC unless labelled otherwise)

| # | Fact | Evidence | Label |
|---|---|---|---|
| E-01 | Only four current policies derive authority from the ledger (`users_read_self`, `users_update_self`, `session_isolation`, `token_isolation`); the cutover explicitly changed no other policy | `backend/alembic/versions/a22g10000001_a22_group1_trusted_user_identity_policy_cutover.py:7-19,53-94` | CONFIRMED STATIC |
| E-02 | 24 current policies still resolve tenant identity from `app.current_clinic_id()` / `app.current_user_id()` | `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:186-206,330-343,360-373,390-403,541-556`; `f0a7c3b91e4c:70-76,173,192`; `b4e7c2a91d38:82-135`; `c2e8b47f1a63:84` | CONFIRMED STATIC |
| E-03 | The legacy getters are plain `SECURITY INVOKER` SQL reads of caller-settable GUCs, with no pinned search path and no explicit revocation | `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py:26-37` (`current_setting('app.current_user_id', true)` / `('app.current_clinic_id', true)`) | CONFIRMED STATIC |
| E-04 | `app.trusted_user_id()` reads only `app_private.request_context`, requires `kind='user'`, live expiry and current backend binding | `f0a7c3b91e46...:254-274` | CONFIRMED STATIC |
| E-05 | `app.trusted_clinic_id()` accepts `kind IN ('user','clinic','public')` | `f0a7c3b91e46...:278-298` | CONFIRMED STATIC |
| E-06 | `app.trusted_staff_clinic_id()` accepts `kind IN ('user','clinic')` and requires non-null user and clinic | `a20000000001...:293-315` | CONFIRMED STATIC |
| E-07 | `app.begin_clinic_context` deletes the backend's `kind='user'` row and inserts a `kind='clinic'` row; therefore `trusted_user_id()` returns NULL in clinic context | `a20000000001...:228-250`; `f0a7c3b91e46...:265` | CONFIRMED STATIC; runtime effect INFERRED |
| E-08 | B5 added two definer helpers for clinic-context identity — `app.trusted_clinic_user_id()` (requires `kind='clinic'`) and `app.is_active_clinic_admin_for_clinic_context(uuid)` (re-reads live membership and live clinic status) — but **no policy or application call site references them**; B5 states "all Group 1 / tenant policies are untouched" | `b5c100000001...:7-17,36-94` | CONFIRMED STATIC |
| E-09 | `app.is_active_clinic_admin()` and `app.is_platform_admin()` now derive identity from `app.trusted_user_id()` (ledger), not a GUC | `a21a00000001...:30-49`; `a21b00000001...:29-42` | CONFIRMED STATIC |
| E-10 | `app.begin_public_context(uuid,text)` accepts a caller-supplied clinic id and validates only active clinic status; `clinicflow_app`, runtime and auth retain EXECUTE | `f0a7c3b91e46...:192-247` | CONFIRMED STATIC; exploitation INFERRED |
| E-11 | The stale script grants broad DML/default privileges and defines `users_select_all … USING (true)` and `idempotency_all … USING (true)`; it claims FORCE RLS but issues only `ENABLE ROW LEVEL SECURITY` | `backend/scripts/enable_rls.sql:24-26,31-56,197-200,243-246` | CONFIRMED STATIC |
| E-12 | No migration enables FORCE ROW LEVEL SECURITY; one explicitly issues `NO FORCE` | `f0a7c3b91e4c...:57-58`; deferrals at `a22g...:19`, `d9c2e4b17f60...:45` | CONFIRMED STATIC |
| E-13 | Definer role is `NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT`, owns no tables, has no memberships, pinned search paths, PUBLIC revoked | `d9c2e4b17f60...:597-613,777-863`; `f0a7c3b91e4b...:81-140` | CONFIRMED STATIC; catalog state NOT VERIFIED |
| E-14 | No executable test forges a clinic GUC without trusted context and asserts zero tenant-table rows; 49 relevant tests are skip-gated and CI sets neither gate | `test_request_context.py:53-56`; `test_rls_enforcement.py:24-27`; `test_rls_corrections.py:18-21`; `.github/workflows/ci.yml:80-85` | CONFIRMED STATIC |
| E-15 | The current tenant authority gap is not proven in a deployed catalog or at runtime — no database/test was run by this audit chain | parent report §§16–17 | NOT VERIFIED |

**Layer discipline:** E-01…E-14 are source/migration text (layers 2 and 3). The deployed catalog (layer 4) and runtime behavior (layer 5) remain **NOT VERIFIED**. Design documents claiming forged GUCs are already ineffective are **CONTRADICTED** by E-02/E-03.

---

## 3. G-1 — Authoritative getter contract

### 3.1 The decision

Which database function(s) should be the authoritative source of tenant identity in tenant-table RLS policies, and for which policy families?

### 3.2 Options

**Option 1 — Use the existing layered getters as-is (no getter body changes).**

Map policy families to the getters that already exist:

| Policy family | Candidate getter | Rationale |
|---|---|---|
| Staff clinic data (patients, appointments, invoices, payments, queue, schedules, etc.) | `app.trusted_staff_clinic_id()` (E-06) | Requires non-null user **and** clinic; excludes `kind='public'` |
| Patient-owned rows / self-scope | `app.trusted_clinic_user_id()` (E-08) plus explicit clinic match | Requires `kind='clinic'`, binds both user and clinic |
| Identity rows (users, auth_sessions, auth_tokens) | `app.trusted_user_id()` (E-04) | Already cut over; strict `kind='user'` |
| Membership staff writes | B5 clinic-context helper (E-08) | Already re-reads live membership and clinic status |

- **Advantages:** no new DB objects; preserves strict kind separation; `public` kind cannot satisfy staff getters; builds on already-granted, definer-owned functions (E-08, E-13).
- **Trade-offs / prerequisites:** **strongly coupled to G-2**, because `trusted_user_id()` is NULL under clinic context (E-07). Patient/doctor self-scope predicates must be designed per table; a single getter cannot serve all families. Requires per-policy testing (T-11…T-23).
- **Risk if chosen without G-2:** membership and identity policies evaluated in clinic context could deny legitimate writes.

**Option 2 — Widen `app.trusted_user_id()` to accept `kind IN ('user','clinic')` and use it broadly.**

- **Advantages:** simpler, uniform policy text; user identity remains available after `begin_clinic_context`; fewer helper combinations.
- **Trade-offs / prerequisites:** erodes the strict kind boundary documented in E-04; the four already-cutover auth policies would also change semantics (their behavior in clinic context must be re-tested); `kind='public'` must remain excluded; must bind clinic id separately to prevent cross-clinic use; requires explicit verification that widening does not let a caller-supplied clinic id from `begin_public_context` (E-10) become staff authority.
- **Risk if chosen incorrectly:** a single getter used without a clinic-bound predicate can become a cross-tenant authority primitive.

**Option 3 — Keep GUC-based policies and rely on application-layer membership checks only.**

- **Advantages:** no migration work.
- **Trade-offs:** removes the database-layer isolation boundary and relies solely on application code; inconsistent with the established ClinicFlow architecture; would make TN-01 permanent.
- **Audit team view: reject.** This would weaken existing security controls and is not compatible with the preserved architecture requirement. (Recorded here for completeness; the owner may formally reject it.)

> **Audit team preliminary view — NOT A DECISION:** Option 1, conditional on G-2 being resolved in favour of strict kind separation. This view is advisory only; the owner must choose and record the decision.

### 3.3 Information still required

- Catalog verification Q-03/Q-04/Q-05/Q-09 to confirm the deployed getters match source (E-04…E-06).
- Two-tenant baseline T-11/T-12/T-13 to prove GUC authority at runtime before any change.
- Owner confirmation of role-aware predicates for patient and doctor self-scope.

---

## 4. G-2 — `user`, `clinic` and `public` context semantics

### 4.1 The decision

Define what each ledger row kind means, which getters may read it, and how identity behaves when the row kind changes — specifically the fact that `begin_clinic_context` replaces the user row (E-07).

### 4.2 Options

**Option A — Preserve strict row-kind replacement; rewire staff policies to B5 clinic-context helpers.**

- Keep `trusted_user_id()` strictly `kind='user'` (E-04).
- Use `trusted_clinic_user_id()` and `is_active_clinic_admin_for_clinic_context()` (E-08) for policies evaluated in clinic context.
- Keep `trusted_staff_clinic_id()` for staff clinic identity (E-06).
- Keep `kind='public'` excluded from all staff getters; `trusted_clinic_id()` (E-05) must **not** be used as a tenant-policy authority without an explicit kind guard.
- **Advantages:** preserves the current ledger lifecycle and kind separation; B5 helpers already re-read live membership and clinic status; smallest change to the trusted-context machinery.
- **Trade-offs:** B5 helpers are currently unreferenced, so their behavior needs full DB-backed verification (Q-05, T-08, T-10, T-28). READ COMMITTED snapshot semantics are statement-granular, not instantaneous (`b5c100000001:16-17`) — the owner must accept that revocation granularity. Requires careful mapping of which policies run in user context vs clinic context.

**Option B — Retain the user row when establishing clinic context.**

- Modify the ledger write path so `begin_clinic_context` adds a `kind='clinic'` row **without deleting** the `kind='user'` row, allowing `trusted_user_id()` to keep working.
- **Advantages:** simplest mental model for identity continuity; fewer policy rewrites.
- **Trade-offs:** changes ledger lifecycle, nonce/cleanup semantics and row-uniqueness assumptions (`(backend_pid, backend_start, nonce)` primary key); duplicate rows with the same nonce require new key design; all cleanup functions and `after_begin` replay must be re-verified (Q-12, T-04…T-07, T-16, T-17). Larger blast radius than Option A.

**Option C — Widen `trusted_user_id()` to accept both `user` and `clinic` rows (pairs with G-1 Option 2).**

- **Advantages:** uniform identity across contexts.
- **Trade-offs:** same risks as G-1 Option 2; must explicitly prevent `kind='public'` from satisfying identity, and must still bind clinic id for tenant policies. Changes the semantics of four already-cutover policies.

> **Audit team preliminary view — NOT A DECISION:** Option A, because it preserves the existing hardened ledger lifecycle and uses helpers that already exist and are granted, with explicit live-membership revalidation (E-08). The owner must still decide.

### 4.3 Required invariants regardless of option

1. `kind='public'` must never satisfy a staff or patient identity getter.
2. No caller-supplied clinic id may become authority without active-membership and active-clinic validation (E-10 is the current weak point).
3. Backend-PID binding, expiry, nonce, proof and cleanup semantics must be retained.
4. Missing, expired, malformed, revoked or mismatched context must fail closed (zero rows / `42501`), never open.
5. Any change must be validated by T-03…T-10, T-14, T-16, T-17 and T-28 before policy cutover.

---

## 5. G-3 — Disposition of `backend/scripts/enable_rls.sql`

### 5.1 The decision

What should happen to the stale "Production RLS Enablement Script"?

### 5.2 Options

**Option 1 — Retire it and make Alembic the sole authority.**

- Replace the file with a short notice pointing to `alembic upgrade head`, or remove it from operational use after owner approval.
- **Advantages:** eliminates a parallel policy model that would grant global reads (E-11) and a false FORCE RLS claim (E-12); aligns with the migration-defined source of truth.
- **Trade-offs:** any runbook, README or doc that references the script must be updated (documentation change requires its own authorization); operators must be informed.
- **Residual risk:** if a copy survives outside version control, it can still be applied — record this limitation.

**Option 2 — Rewrite it as a read-only verification script.**

- Convert it to catalog assertions only: no `CREATE POLICY`, no `GRANT`, no `ALTER TABLE`. It would report drift instead of changing state.
- **Advantages:** preserves a familiar operational entry point while removing the ability to weaken isolation.
- **Trade-offs:** ongoing maintenance burden; must stay synchronized with 31 migrations; needs its own tests; writing it is an implementation task requiring separate authorization.

**Option 3 — Keep it unchanged but add a prominent "obsolete — do not run" banner.**

- **Advantages:** minimal immediate change.
- **Trade-offs:** weakest option. The dangerous statements remain executable; a banner does not prevent accidental application. Does not resolve the contradiction.
- **Audit team preliminary view: reject as insufficient.**

> **Audit team preliminary view — NOT A DECISION:** Option 1, with Option 2 as an acceptable follow-up if an operational verification script is wanted. The owner must decide.

### 5.3 Required checks whatever is chosen

- Q-08/Q-11 (table and default privileges) and Q-03 (policies) must show no evidence that the stale model has already been applied.
- `docs/security/*` and README references to the script must be reconciled in a separately authorized documentation task.
- No changes to the script are authorized by this brief.

---

## 6. Interdependencies and sequencing

```
G-1 (getter contract)  <-- depends on -->  G-2 (kind semantics)
        |                                      |
        +---------- both precede --------------+
                         |
                    P-01…P-12 preflight (authorization record)
                         |
                    Q-01…Q-12 + Q-09a…d catalog reads
                         |
                    T-01…T-28 baseline (T-11/12/13, T-19…T-23 expected to FAIL)
                         |
                    owner approves each policy-family migration batch
                         |
                    T-11/12/13 + T-19…T-23 must PASS post-change
                         |
                    independent reviewer + catalog snapshots
```

G-3 can be decided independently but must be resolved before any production-readiness claim, because leaving the stale script active undermines every other control.

**No implementation may begin before G-1 and G-2 are decided and the catalog/baseline evidence is captured.**

---

## 7. Decision record template (to be completed by the owner)

| Field | Entry |
|---|---|
| Decision ID | G-1 / G-2 / G-3 |
| Chosen option | ______________________ |
| Rationale | ______________________ |
| Rejected options and why | ______________________ |
| Known trade-offs accepted | ______________________ |
| Preconditions that must be met first | ______________________ |
| Approver (name/role) | ______________________ |
| Date | ______________________ |
| Authorization scope granted | ______________________ |
| Evidence reference (catalog run ID / baseline test run) | ______________________ |
| Next authorized action | ______________________ |

---

## 8. Verification required after a decision (proposals only)

| After decision | Required verification |
|---|---|
| G-1 | Q-03/Q-04/Q-05/Q-09 family: deployed getters, owners, ACLs, search paths; T-14, T-19…T-23 |
| G-2 | Q-12 (ledger ownership/RLS), T-03…T-10, T-16, T-17, T-28; positive controls T-01/T-02 |
| G-3 | Q-03/Q-08/Q-11: no trace of stale permissive policies or default grants |
| Any migration batch | Pre/post catalog snapshots + mandatory set T-11, T-12, T-13, T-19…T-23 passing; no skipped security tests; independent reviewer |

All verification remains subject to the preflight and authorization record in `CLINICFLOW_TN01_DISPOSABLE_DB_VERIFICATION_PLAN.md`.

---

## 9. Limitations

- Every fact in §2 comes from source or migration text; **no deployed catalog or runtime behavior was inspected**.
- The audit team's "preliminary views" are advisory and explicitly **not decisions**.
- Option trade-offs involving runtime semantics (revocation granularity, pool reuse, `after_begin` replay) are **INFERRED** from source and existing test assertions; they require the authorized DB/test evidence before any change.
- This brief neither weakens nor overstates the central finding: **24 of 33 current policies derive tenant authority from caller-settable GUCs; TN-01 remains open.**
- No source, migration, policy, grant, test, configuration or database change is authorized by this document.

---

## 10. Final integrity statement

This task created exactly one file: this decision brief. No application source, SQL, migration, test, CI, configuration, dependency, environment or deployment file was changed. No database was contacted, no SQL executed, no test/build/lint run, no service/container started or stopped, no Git state changed, and no secret value opened. G-1, G-2 and G-3 remain **UNRESOLVED** and are recorded for owner decision only.
