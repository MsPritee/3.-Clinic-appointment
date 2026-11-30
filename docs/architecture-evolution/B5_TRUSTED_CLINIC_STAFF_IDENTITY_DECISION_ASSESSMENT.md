# B-5 — Trusted Clinic-Staff Identity Architecture Decision Assessment

**ClinicFlow Program — Trusted Identity / RLS Programme**
**Assessment type:** Read-only architectural investigation (no implementation authorized)
**Task:** B-5 — Trusted Clinic-Staff Identity Architecture Decision Assessment
**Date:** 2026-11-22
**Predecessors:** `A2.2_GROUP2_READINESS_ASSESSMENT.md`, `A2.2_GROUP1_PRE_IMPLEMENTATION_GATE_REPORT.md`,
Group 1 implementation (migration `a22g10000001`).

---

## 1. Current architecture

### 1.1 Context kinds and trusted getters

The A2.0 ledger (`app_private.request_context`) carries one row per backend per
established context. Each row has a `kind` (`'user'`, `'clinic'`, `'public'`),
a `user_id`, a `session_id`, a `clinic_id` (only for clinic/public), a `nonce`,
and an `expires_at`. Three trusted getters read this ledger, all
`SECURITY DEFINER`, owned by `clinicflow_definer`, pinned search path, PUBLIC
revoked:

| Getter | kind filter | user_id filter | clinic_id filter | expiry | Returns |
|---|---|---|---|---|---|
| `app.trusted_user_id()` | `kind = 'user'` | (implicit) | — | `expires_at > now()` | `user_id` |
| `app.trusted_clinic_id()` | `kind IN ('user','clinic','public')` | — | — | `expires_at > now()` | `clinic_id` |
| `app.trusted_staff_clinic_id()` | `kind IN ('user','clinic')` | `user_id IS NOT NULL` | `clinic_id IS NOT NULL` | `expires_at > now()` | `clinic_id` |

Key invariant (by design): under a `kind='clinic'` context,
`app.trusted_user_id()` returns **NULL**. This is what keeps the Group 1
user-self policies (`users_read_self`, `session_isolation`, `token_isolation`)
fail-closed under clinic context. It must not be changed.

### 1.2 Clinic context establishment (`app.begin_clinic_context`)

Validates, in order: non-null args, nonce format, a validated `kind='user'`
ledger row on the **same backend** (proof-bound, unexpired), active session,
active user, context-row expiry, **active membership** (`clinic_memberships`,
`status='active'`), **active clinic** (`clinics.status='active'`). Only then
deletes the current backend's ledger rows and inserts a `kind='clinic'` row
carrying `user_id` (from the user ledger row), `session_id`, `clinic_id`, and a
bounded `expires_at` (LEAST of session expiry, context expiry, now()+5min).

So the user-clinic relationship is already validated at establishment time and
recorded in the clinic ledger row (`user_id`, `clinic_id`).

### 1.3 Clinic-admin helper (`app.is_active_clinic_admin`)

Switched to `app.trusted_user_id()` in A2.1a (migration `a21a00000001`).
Under `kind='clinic'`, `trusted_user_id()` is NULL → helper returns false.
Owner: `clinicflow_test_admin` (BYPASSRLS), SECURITY DEFINER, pinned search_path,
EXECUTE granted to `clinicflow_app` + `clinicflow_rls_runtime`, PUBLIC revoked.

### 1.4 Resolve flow (`services/tenancy.py::resolve_clinic`)

Validates active membership, clinic status, doctor/patient profile; only then
calls `begin_clinic_context` + `set_trusted_clinic_context`. Clears clinic
context on any failure. Trusted user context is already bound before
`resolve_clinic` is called (from the request token).

### 1.5 after_begin re-establishment

`_reestablish_trusted_context` re-establishes the **user** context on a new
backend via `begin_request_context`. Clinic context is re-established only if
`clinic_id` is in the cached context, using the cached nonce via
`begin_clinic_context`. Nested transactions (savepoints) are skipped.

---

## 2. Live database evidence

| Object | Live state |
|---|---|
| `app.trusted_user_id()` | owner `clinicflow_definer`, SECURITY DEFINER, granted to app/auth/platform/runtime/definer; PUBLIC revoked |
| `app.trusted_clinic_id()` | same grants (app/auth/platform/runtime/definer) |
| `app.trusted_staff_clinic_id()` | owner `clinicflow_definer`, granted to app + runtime only (not auth/platform); PUBLIC revoked |
| `app.is_active_clinic_admin(uuid)` | owner `clinicflow_test_admin` (BYPASSRLS), granted to app + admin; PUBLIC revoked |
| `app.begin_clinic_context(uuid,text)` | owner `clinicflow_definer`, granted to app + runtime; PUBLIC revoked |
| `app.begin_request_context(...)` | owner `clinicflow_definer`, granted to app/auth/platform/runtime; PUBLIC revoked |
| Alembic head | `a22g10000001` |
| Group 1 policies | cutover to `trusted_user_id()` verified (4 policies) |

No discrepancy with migration source.

---

## 3. Architectural options

### Option A — Separate trusted clinic-staff identity helper (RECOMMENDED)

Introduce a new getter, e.g. `app.trusted_clinic_user_id()`, that returns
`rc.user_id` from the ledger row where `kind = 'clinic'`, `user_id IS NOT NULL`,
`clinic_id IS NOT NULL`, backend-bound, unexpired. This is the **same** user
that `begin_clinic_context` already validated and stored. No change to
`trusted_user_id()` (stays NULL under clinic context, preserving Group 1).

A clinic-context-aware admin check, e.g.
`app.is_active_clinic_admin_for_context(p_clinic_id)`, would use
`trusted_clinic_user_id()` instead of `trusted_user_id()`. The existing
`is_active_clinic_admin()` is left unchanged for user-context callers.

**Pros:**
- Preserves the kind-gating that protects user-self policies (Group 1).
- Reuses the already-validated user-clinic binding stored in the clinic ledger row.
- Minimal new surface; fail-closed by construction (NULL when no clinic row).
- No context switching, no second proof token, no transaction-boundary risk.

**Cons:**
- Adds one new SECURITY DEFINER helper + grant + test burden.
- Two admin helpers (user-context vs clinic-context) must be kept in sync; or a
  single helper must accept a context-kind parameter (which risks misuse).

### Option B — Separate user-membership authorization proof

Establish a separate, narrowly scoped membership proof token (e.g. a hash in a
new ledger column) before clinic-context operations. The helper validates this
proof instead of the context kind.

**Pros:** Could allow admin authorization without depending on context kind.

**Cons:**
- Introduces a second proof lifecycle (issuance, expiry, revocation, replay
  protection, transaction binding) — duplicates A2.0's complexity.
- Replay/cross-backend risk: a proof minted on backend A could be replayed on
  backend B unless bound to backend_pid/start (same problem A2.0 already solved
  for context rows).
- Revocation latency: proof must be revoked on membership revocation; otherwise
  stale admin authorization persists until expiry.
- Not supported by any existing primitive; would require new migration, new
  tests, new audit surface.

### Option C — Preserve user context for membership authorization

Keep the `kind='user'` ledger row alongside the `kind='clinic'` row so
`trusted_user_id()` stays non-NULL under clinic context. `is_active_clinic_admin`
then works unchanged.

**Pros:** Reuses existing helper without new functions.

**Cons:**
- `begin_clinic_context` currently does `DELETE ... WHERE backend_pid=... AND
  backend_start=...` then inserts `kind='clinic'`. Keeping both rows requires
  changing that DELETE to be kind-scoped, or inserting both. This changes the
  "one context kind per backend" invariant and complicates cleanup
  (`end_trusted_context` deletes by backend_pid+start+nonce; multiple rows per
  backend with different nonces would need nonce-scoped cleanup, which already
  exists but adds complexity).
- Risk of confusion: a backend with both user and clinic rows — which kind
  applies? `trusted_user_id()` returns a non-NULL user under clinic context,
  which would re-open user-self policies (Group 1) under clinic context unless
  those policies also gain a kind check. That undermines the kind-gating that
  Group 1 depends on. **This is a security regression risk.**
- Not recommended.

### Option D (identified safer design) — Reuse clinic ledger row's user_id directly

`begin_clinic_context` already stores `user_id` in the clinic ledger row and
validates active membership + active clinic + active user + session + context
expiry before inserting. A helper that simply returns `rc.user_id` where
`kind='clinic'` and unexpired (and backend-bound) is sufficient and minimal.
This is essentially Option A, with the helper named to reflect that it returns
the clinic-context's validated user, not a separate identity.

---

## 4. Threat analysis

| Threat | Option A (separate helper) | Option B (membership proof) | Option C (preserve user ctx) |
|---|---|---|---|
| Caller-forged GUC impersonation | Safe: helper reads only the ledger, not GUCs. | Safe if proof is server-bound. | Safe for identity, but re-opens user-self policies unless kind-checked. |
| User A → clinic B | Safe: helper returns user_id only from a clinic row whose `clinic_id = B` required active membership at establishment. | Depends on proof binding; replay risk. | Safe if kind-check added to user-self policies. |
| Clinic A → clinic B | Safe: `trusted_staff_clinic_id()` / `trusted_clinic_id()` are backend-bound and kind-gated; cross-backend reuse impossible. | Depends. | Risk of stale user row leaking. |
| Revoked membership | Mitigated by expiry (≤ 5 min) + re-establishment (membership re-checked on `begin_clinic_context`). Immediate revocation within TTL is a documented limitation (same as user context). | Requires explicit proof revocation. | Same as A. |
| Expired/revoked trusted proof | Fail-closed: helper returns NULL. | Depends. | Fail-closed if kind filter retained. |
| Context switching across transactions | Safe: after_begin re-establishes clinic context using cached nonce; helper reads current backend's row. | Proof must be re-issued per transaction. | Same-backend/multi-backend row accumulation; more complex. |
| Backend connection pooling | Safe: backend_pid+backend_start scoping prevents cross-backend reuse. | Proof must be backend-bound. | Risk of row accumulation across backends. |
| Nested transactions (savepoints) | after_begin skips savepoints; clinic context inherited from outer transaction. | Depends. | Same. |
| SECURITY DEFINER privilege escalation | Helper owned by clinicflow_definer, pinned search_path, PUBLIC revoked. No escalation path. | New function; must match. | Same. |
| Cross-tenant data access | Clinic policies key off `trusted_clinic_id()`/`trusted_staff_clinic_id()` (backend-bound). Safe once flipped. | Depends. | Safe if flipped. |
| Platform-admin escalation | `is_platform_admin()` uses `trusted_user_id()` (NULL under clinic) → platform admin denied under clinic context. Safe. | Must preserve. | Must preserve; risk if user ctx retained. |
| Worker/background execution | No change; workers remain fail-closed (B-2 separate). | No change. | No change. |

---

## 5. Recommended identity contract

**Recommend Option A (separate trusted clinic-staff identity helper, reusing the
clinic ledger row's user_id).** Do not modify `app.trusted_user_id()`.

### 5.1 Contract

| Context kind | `trusted_user_id()` | `trusted_clinic_user_id()` (new) | `trusted_staff_clinic_id()` | `trusted_clinic_id()` |
|---|---|---|---|---|---|
| `user` | user id | NULL | NULL (no clinic_id) | NULL (unless clinic set) | user's clinic (if set) |
| `clinic` | **NULL** (by design) | user id (validated) | clinic id | clinic id |
| `public` | NULL | NULL | NULL | public clinic (if set) |
| none | NULL | NULL | NULL | NULL |

- `trusted_clinic_user_id()` returns `rc.user_id` from `app_private.request_context`
  where `backend_pid = pg_backend_pid()`, `backend_start = pg_postmaster_start_time()`,
  `kind = 'clinic'`, `user_id IS NOT NULL`, `clinic_id IS NOT NULL`,
  `expires_at > now()`. SECURITY DEFINER, owned by clinicflow_definer, pinned
  search_path, PUBLIC revoked, granted to clinicflow_app + clinicflow_rls_runtime.
- The user-clinic relationship is validated at `begin_clinic_context` time
  (active membership + active user + active clinic + session + context expiry).
  The helper only reads the already-validated ledger row; it does not re-query
  membership. Revocation takes effect at TTL expiry (≤ 5 min) or on
  re-establishment, consistent with the existing user-context model.
- Missing/invalid/expired context → NULL → fail-closed.

### 5.2 Helpers

- `app.is_active_clinic_admin(p_clinic_id)` remains **unchanged** (uses
  `trusted_user_id()`; works under user context).
- A new helper, e.g. `app.is_active_clinic_admin_for_clinic_context(p_clinic_id)`,
  uses `trusted_clinic_user_id()` and validates `p_clinic_id` against the
  clinic ledger row's `clinic_id` (i.e. `p_clinic_id = trusted_staff_clinic_id()`)
  plus active membership. This is the helper Group 2 membership policies would
  use under clinic context.
- Alternatively, a single helper with an explicit context-kind parameter is
  rejected (risk of misuse). Two clearly named helpers are safer.

### 5.3 Which Group 2 policy classes depend on this

| Policy class | Dependency |
|---|---|
| `membership_select` (user branch) | Can use `trusted_user_id()` under user context; under clinic context the clinic branch covers staff. May need `trusted_clinic_user_id()` if patient self-view under clinic context is required. |
| `membership_insert/update/delete` | Require `is_active_clinic_admin` → under clinic context need the new clinic-context helper. **Blocks until B-5 resolved.** |
| `notification_isolation` (user branch) | `trusted_user_id()` under user context; clinic branch covers staff. |
| `notification_read_isolation` (user branch) | Same. |
| `clinics` (SELECT) | `trusted_user_id()` via membership subquery; works under user context. |
| `audit_logs` (actor branch) | `trusted_user_id()`; works under user context. |
| Pure clinic-scoped policies (`*_isolation`) | Only `trusted_clinic_id()` / `trusted_staff_clinic_id()`; no user identity needed. **Not blocked by B-5.** |

So B-5 blocks only the **admin-mutation** and **user-branch-under-clinic-context**
policy classes, not the bulk of Group 2.

---

## 6. Group 2 policy impact

- **Pure clinic-scoped policies** (branch, counter, settings, doctor, patient,
  service, schedule, doctor_service, exception, appointment, history, invoice,
  invoice_item, payment, refund, queue, outbox, availability_impacts) can be
  flipped to `app.trusted_clinic_id()` / `app.trusted_staff_clinic_id()` once
  the clinic-context negative tests exist, **independent of B-5**.
- **Membership and notification policies** (user branches + admin mutations)
  require B-5 resolution first.
- **audit_logs** actor branch and **clinics** SELECT rely on `trusted_user_id()`
  (user context) and are not blocked by B-5, but need the same negative-test
  evidence.

---

## 7. Required test strategy (before any Group 2 implementation)

PostgreSQL-level (RLS-enforced, not SQL-string inspection) tests must prove:

1. No trusted context → clinic data denied (all tenant tables).
2. Forged clinic/user GUC → denied.
3. User A (clinic A context) cannot read clinic B rows.
4. Clinic A context cannot read clinic B rows (cross-clinic).
5. Revoked membership → admin helper returns false (and RLS denies) after
   re-establishment (or within TTL window).
6. Expired proof → `trusted_staff_clinic_id()` NULL → denied.
7. Public context → `trusted_staff_clinic_id()` NULL → denied.
8. User context cannot inherit clinic privileges
   (`trusted_staff_clinic_id()` NULL under user context without clinic binding).
9. Clinic context cannot escalate platform privileges
   (`is_platform_admin()` false under clinic context).
10. Commit/rollback/backend-switch re-establishes clinic context correctly
    (extend `test_context_is_reestablished_after_commit` pattern to clinic
    context).
11. `is_active_clinic_admin_for_clinic_context` (new helper) returns true only
    for an active admin of the bound clinic, false otherwise, under forged GUC.

---

## 8. Unresolved decisions

1. **Owner decision on B-5** — confirm Option A (separate clinic-staff identity
   helper) vs. an alternative. This assessment recommends Option A but does not
   authorize implementation.
2. **Revocation latency tolerance** — whether ≤ 5 min TTL is acceptable or
   per-query membership revalidation is required (affects `begin_clinic_context`
   and helper design).
3. **Helper naming and grant set** — exact function name, whether
   `clinicflow_platform` should have EXECUTE (recommended: no), whether
   `clinicflow_auth` should (recommended: no).
4. **Whether `is_active_clinic_admin` (user-context variant) should remain or be
   deprecated** in favor of the clinic-context variant once Group 2 flips.
5. **B-2 interaction** — the recommended helper does not change worker behavior;
   worker identity remains a separate decision. However, if workers ever need
   clinic-scoped read access, they would need a service principal that can
   establish a clinic context (out of scope here).

---

## 9. Explicit owner decision required

The owner must decide:

> **Should clinic-admin and clinic-staff authorization under a `kind='clinic'`
> context use a dedicated, separate trusted helper derived from the clinic
> ledger row's validated user (Option A), leaving `app.trusted_user_id()`
> NULL-gated under clinic context to protect Group 1 user-self policies?**

If yes, Group 2 can proceed to implementation authorization for the pure
clinic-scoped policy family first, then the membership/admin family after the
new helper and its tests land. If no, Option B or C must be evaluated with
their additional complexity and risk.

---

## 10. Final verdict

# **B-5 DESIGN READY FOR OWNER DECISION**

Option A is recommended: a separate trusted clinic-staff identity helper derived
from the already-validated clinic ledger row, preserving `trusted_user_id()`
kind-gating for Group 1. The security contract, threat analysis, Group 2 policy
impact, and required test strategy are defined. Owner decision on Option A (and
the unresolved items in §8) is required before any implementation.

No implementation, migration, database change, policy change, source/test
change, deployment, restart or Git operation was performed during this
assessment.

---

*End of assessment. Awaiting owner review and separate authorization.*
