# B-5 — Trusted Clinic-Staff Identity Specification: Correction Addendum

**Mode: READ-ONLY assessment and documentation. No implementation, migration,
database, role, grant, policy, test or Git change was performed.**

Reference documents corrected:
- `B5_TRUSTED_CLINIC_STAFF_IDENTITY_IMPLEMENTATION_SPEC.md` (B5 spec)
- `B5_TRUSTED_CLINIC_STAFF_IDENTITY_DECISION_ASSESSMENT.md` (B5 assessment)

## 0. Preflight and live-state note

| Item | Value |
|---|---|
| Repository | `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1` |
| Branch / HEAD | `main` / `6bb269f89923868b0564595c143c7f6b0c731d8d` (unchanged) |
| Working tree (this review start) | 60 dirty tracked, 178 untracked, no staged — preserved |
| Disposable DB | `127.0.0.1:55432/clinicflow_rls_test`, PostgreSQL 16.15; port 5432 never contacted |
| Live Alembic head | **`a22g10000001`** — single head, chain now `a23p → a23b → a23c → a22g` |
| Live policy count | 33 (27 tenant + 4 Group 1 + 2 auth-worker) |
| Proposed B-5 helpers | **Absent** from source, migrations and live catalog (`to_regprocedure` → NULL/NULL) |

The live head and chain differ from earlier A2.3 reports (which recorded `a23c00000001`):
concurrent work re-parented the A2.2 Group 1 migration onto `a23c`. The B-5 spec's
preflight claim of head `a22g10000001` is therefore accurate at the time of this
addendum, but its implicit parent assumption is stale. This addendum records the
current state and does not alter it.

---

## 1. Clinic active-state validation

### Finding
The proposed `app.is_active_clinic_admin_for_clinic_context(p_clinic_id uuid)`
(B5 spec §3.2, lines 137-154) checks:
- `cm.clinic_id = p_clinic_id` (membership for the requested clinic),
- `cm.user_id = app.trusted_clinic_user_id()` (the clinic ledger row's validated user),
- `cm.role = 'clinic_admin'`,
- `cm.status = 'active'`,
- `p_clinic_id = app.trusted_staff_clinic_id()` (clinic binding).

It does **not** check `public.clinics.status`. This is also acknowledged by the spec
itself at §4.2 lines 204-210 and §4.4 lines 233-234.

### Evidence for existing enforcement
- `app.begin_clinic_context(uuid,text)` requires `c.status = 'active'` at
  establishment, raising `42501 'clinic unavailable'` otherwise
  (`a20000000001_a2_trusted_context_primitives.py:221-226`).
- Application `resolve_clinic` checks `ClinicStatus.active` before calling
  `begin_clinic_context` (`app/services/tenancy.py:147-172,200-207`).
- `platform_set_clinic_status` **writes** `clinics.status` but does **not** invalidate
  `app_private.request_context` rows
  (`d9c2e4b17f60_stage4a_privileged_functions.py:471-516`; live `pg_get_functiondef`
  confirms no ledger cleanup).
- No RLS policy references `clinics.status` (live `pg_policies` check; only
  membership `status='active'` appears).

### Consequence
A clinic suspended after a clinic context is established retains a valid, unexpired
`kind='clinic'` ledger row (TTL ≤ 5 min). The proposed helper would still return
`true` if the membership remains active, because it never re-checks clinic status.

### Transaction-snapshot limitation
Under READ COMMITTED the helper sees the statement's snapshot. A clinic status change
committed before the helper statement starts is visible; one committed during the
statement is not visible until the next statement. Revalidation is therefore
statement-granular, never instantaneous.

### Recommended safest practical approach (Option A preserved)
Add a live clinic-status existence check to the **proposed** helper:

```sql
AND EXISTS (
    SELECT 1 FROM public.clinics c
    WHERE c.id = p_clinic_id AND c.status = 'active'
)
```

This is a narrow addition to the proposed function body — it does not change the
approved Option A architecture, does not alter `trusted_user_id()` gating, and does
not add a migration table change. SECURITY DEFINER is already required for reading
`clinic_memberships` without RLS recursion; the same property covers `clinics`.

If the owner declines per-call clinic revalidation, the alternative is to keep the
TTL-only residual risk and accept it explicitly. **Owner decision required** (see §7).

---

## 2. Transaction isolation and revocation

### Supported isolation level
All application engines are configured `isolation_level="READ COMMITTED"`
(`backend/app/db/session.py:24,356,433,518`). The cleanup path uses AUTOCOMMIT
separately (`:215`). B-5 protected clinic operations should be specified and tested
**only under READ COMMITTED**; no isolation-level change is proposed.

### Isolation-level implications

| Isolation | Snapshot behaviour | Effect on membership/clinic revocation |
|---|---|---|
| **READ COMMITTED** (supported) | Fresh snapshot per statement; a `STABLE` SQL helper evaluates against the calling statement's snapshot. | A revocation committed **before** the helper statement starts is visible to that statement. A revocation committed **during** the statement is seen by the **next** statement. Window = revocation commit → next statement snapshot (normally milliseconds). |
| **REPEATABLE READ** (not supported) | Snapshot fixed at transaction start. | A revocation committed after transaction start is invisible for the entire transaction → revocation latency equals transaction duration (potentially unbounded). Unacceptable for security-sensitive membership checks. |
| **SERIALIZABLE** (not supported) | Transaction-start snapshot plus predicate locking / serialization failures. | Still does **not** make revocation instantaneous for read-only snapshots: a revocation committed after the transaction's snapshot remains invisible. Adds serialization failures and changes application behaviour. No benefit for this helper. |

### Precise revocation guarantee
`is_active_clinic_admin_for_clinic_context()` returns `true` only when, **at the
helper statement's snapshot**, an active `clinic_admin` membership exists for the
bound clinic (and, if the §1 recommendation is adopted, the clinic is active).
- Revocation committed before that snapshot → helper returns `false` on that call.
- Revocation committed during/after that snapshot → helper may return `true` for the
  current statement; the next statement under READ COMMITTED observes it.
- **No claim of instantaneous revocation is made.** The unavoidable race window is
  the interval between the revocation commit and the next statement snapshot in the
  requesting transaction.
- Separately, `begin_clinic_context` re-validates active membership and active clinic
  on every new backend (after commit / connection replacement), so a revoked
  membership fails re-establishment; the ledger row itself persists until TTL or
  B-3 cleanup.

### Role downgrade / deletion
`cm.role='clinic_admin' AND cm.status='active'` is re-read live, so downgrade,
deactivation or deletion of membership is reflected on the next statement (subject
to the snapshot rule above).

---

## 3. Reconciled complete 27-policy inventory

**Correction:** the B5 spec §8 table's "Requires trusted clinic helper?" column
reads as a statement of current fact, but **all 27 policies currently use caller-settable
GUCs** (`app.current_user_id()` / `app.current_clinic_id()`). None uses any
`app.trusted_*` getter. The trusted predicates below are **Group 2 design targets**,
not present source. Row 1 is specifically wrong today: its subquery uses
`app.current_user_id()` (`ec102d445fbc:174`), not `trusted_user_id()`.
All 27 target role `clinicflow_app`.

P1 (clinic-only predicate) = `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL`.

| # | Table | Policy | Cmd | Current identity predicate (source) | Proposed identity predicate (Group 2 target) | B-5 dependency |
|---|---|---|---|---|---|---|
| 1 | clinics | clinic_isolation | SELECT | `id IN (SELECT clinic_id FROM clinic_memberships WHERE user_id = app.current_user_id() AND status='active')` | same shape with `app.trusted_user_id()` | No |
| 2 | clinic_branches | branch_isolation | ALL | P1 | P1 with `app.trusted_clinic_id()` | No |
| 3 | clinic_counters | counter_isolation | ALL | P1 | P1 with `app.trusted_clinic_id()` | No |
| 4 | clinic_memberships | membership_select | SELECT | `(user_id=app.current_user_id() AND ...) OR (clinic_id=app.current_clinic_id() AND ...)` | user branch → trusted user identity under clinic ctx | **Yes** (user branch under clinic ctx) |
| 5 | clinic_memberships | membership_insert | INSERT | WITH CHECK: patient branch on user GUC OR clinic branch with `app.is_active_clinic_admin(app.current_clinic_id())` | clinic branch → clinic-context admin helper | **Yes** |
| 6 | clinic_memberships | membership_update | UPDATE | P1 and `app.is_active_clinic_admin(app.current_clinic_id())` | clinic-context admin helper | **Yes** |
| 7 | clinic_memberships | membership_delete | DELETE | same as 6 | clinic-context admin helper | **Yes** |
| 8 | clinic_settings | settings_isolation | ALL | P1 | P1 with `app.trusted_clinic_id()` | No |
| 9 | doctors | doctor_isolation | ALL | P1 | P1 | No |
| 10 | patients | patient_isolation | ALL | P1 | P1 | No |
| 11 | services | service_isolation | ALL | P1 | P1 | No |
| 12 | doctor_schedules | schedule_isolation | ALL | P1 | P1 | No |
| 13 | doctor_services | doctor_service_isolation | ALL | P1 | P1 | No |
| 14 | schedule_exceptions | exception_isolation | ALL | P1 | P1 | No |
| 15 | appointments | appointment_isolation | ALL | P1 | P1 | No |
| 16 | appointment_status_history | history_isolation | ALL | P1 | P1 | No |
| 17 | invoices | invoice_isolation | ALL | P1 | P1 | No |
| 18 | invoice_items | invoice_item_isolation | ALL | P1 | P1 | No |
| 19 | payments | payment_isolation | ALL | P1 | P1 | No |
| 20 | refunds | refund_isolation | ALL | P1 | P1 | No |
| 21 | queue_entries | queue_isolation | ALL | P1 | P1 | No |
| 22 | notification_outbox | outbox_isolation | ALL | P1 | P1 | No (B-2 for draining only) |
| 23 | notifications | notification_isolation | ALL | `user_id=app.current_user_id() OR (clinic_id=app.current_clinic_id() AND ...)` | user branch → trusted user identity under clinic ctx | **Yes** (user branch) |
| 24 | audit_logs | audit_isolation | ALL | **Current = clinic-only**: P1 (no actor branch) | P1 | **Stale marker**: source has no actor branch, so no B-5 dependency today |
| 25 | availability_impacts | impact_isolation | ALL | P1 | P1 | No |
| 26 | notification_reads | notification_read_isolation | ALL | `(clinic GUC) OR (user GUC)` | user branch → trusted user identity under clinic ctx | **Yes** (user branch) |
| 27 | idempotency_keys | idempotency_scope | ALL | `scope LIKE 'user:%' AND scope='user:'||app.current_user_id()::text OR ... 'clinic:'||app.current_clinic_id()::text OR scope='global'` | user/clinic scope branches → trusted identities | **Yes** (user branch) |

Sources: `ec102d445fbc_enable_rls_policies.py:167-557`, `b4e7c2a91d38_harden_self_escalation_authorization.py:81-135`,
`c2e8b47f1a63_sr02_phase0_01_audit_and_platform_cleanup.py:83-95,127-129` (audit clinic-only),
`f0a7c3b91e4c_m4_availability_operations.py:55-76,173,192-194` (impact/read policies).

### Count reconciliation
- Spec §8 table marks **8** rows as B-5-dependent: 4, 5, 6, 7, 23, 24, 26, 27.
- Spec §8 summary says **7** — wrong. Its enumeration "membership ×4, notification ×2, audit,
  notification_reads, idempotency" double-counts `notification_reads` (in "notification ×2").
- The table also marks 19 rows "Yes" and 5 "Partial" (4, 23, 24, 26, 27) and 3 "No" (5,6,7);
  `19 + 8 = 27`. The summary's "20 + 7 = 27" is arithmetically neat but both parts wrong.
- **Source-verified effective B-5 set is 7**: row 24's marker rests on an `audit_logs`
  actor branch that no longer exists at head (`c2e8b47f1a63:83-95` replaced it with
  clinic-only). So 7 real dependencies (4,5,6,7,23,26,27) + 1 stale marker (24) + 19 safe.
- The separate known "31 vs 33 policy inventory" discrepancy concerns the **total**
  `pg_policies` count (33 = 27 tenant + 4 Group 1 + 2 auth-worker). It is a different,
  larger inventory than the §8 classification. The old "31" expectation undercounted
  `impact_isolation` and `notification_read_isolation`; the live test now asserts 33
  (`tests/test_sr02_phase0_01.py:79-90`) and the live count is 33 — recorded here as a
  concurrent-work change, not a B-5 action.

---

## 4. Helper grants and worker interaction

### Exact specified grants (proposed, not implemented)
For **both** `app.trusted_clinic_user_id()` and
`app.is_active_clinic_admin_for_clinic_context(uuid)`:
- `REVOKE ALL ON FUNCTION ... FROM PUBLIC` (B5 spec §6.2:271,275; §5:249)
- `GRANT EXECUTE ... TO clinicflow_app, clinicflow_rls_runtime` (§6.2:272,276; §5:250)
- Owner `clinicflow_definer` (§3.2:167-168, §5:246), never `clinicflow_test_admin`.
- No grant to auth, platform, public or auth-worker.

Both functions are **absent** from source/migrations/live catalog.

### Do both roles need the grant? — qualified finding
Live role data: `clinicflow_app` is NOLOGIN, `rolinherit=t`;
`pg_auth_members` has `(member=clinicflow_rls_runtime, roleid=clinicflow_app,
inherit_option=t)`; membership `inherit_option=t` overrides the runtime's role-level
`NOINHERIT` (as verified for B-3).

Empirical proof (`has_function_privilege`):
- `app.is_active_clinic_admin(uuid)` — direct ACL only `clinicflow_app` + owner, yet
  `runtime_exec = true` → app grant reaches runtime.
- `app.public_active_clinic_by_slug(text)` — same pattern.
- `app.end_request_contexts(...)` — direct grant to runtime/platform but **not** app →
  `app_exec = false`; runtime grant does **not** reach app.

Therefore:
- A grant to `clinicflow_app` alone **is sufficient** for runtime execution; the
  additional direct runtime grant is **redundant** for runtime access.
- A grant to runtime alone would leave `clinicflow_app` unable to execute; policies
  are declared `TO clinicflow_app`, so retaining the app grant is important.
- Keeping both grants is defensible and matches the existing trusted-getter pattern
  (`trusted_staff_clinic_id`, `begin_clinic_context` are granted to both). The spec's
  implied rationale "runtime needs its own grant" is not supported; the real rationale
  is policy-role coverage and consistency.

### search_path correction
B5 spec §3.1:104 and §5:247 propose `search_path = pg_catalog, public, app_private`
for the new getter. Current contract pins all trusted getters to `pg_catalog, public`
(`f0a7c3b91e4b_sr02_phase1_stage4a_definer_contract_remediation.py:60-72,86-87`; live
`proconfig` confirms). Since all ledger references are schema-qualified, recommend
`SET search_path = pg_catalog, public` for both new functions.

### Existing admin helper (spec claim confirmed)
`app.is_active_clinic_admin(uuid)` live: owner `clinicflow_test_admin`, SECURITY
DEFINER, `search_path=pg_catalog, public`, PUBLIC revoked, direct grantees
`clinicflow_app` + owner; body uses `app.trusted_user_id()` (`a21a00000001:32-49`).
The spec's claims (§2.1:40, §2.3:86, §5:246) are accurate.

### B-2 interaction (identified, not implemented)
B-2 is orthogonal: worker context gate `worker.py:36-56` fails closed; central auth
worker role `clinicflow_auth_worker` has only SELECT + narrow UPDATE on
`notification_outbox` and two dedicated worker policies
(`f0a7c3b91e49:79,432-450`). No policy predicate or trusted helper depends on B-2,
and B-5 grants nothing to worker roles. If workers ever need clinic-scoped access,
that is a separate B-2 architecture decision (worker service principal) — **not**
part of B-5. No B-2 implementation is proposed here.

---

## 5. Implementation verification plan

### 5.1 Proposed DB-backed tests (NOT executed — require B-5 implementation authorization)
All must run as `clinicflow_rls_runtime` against the disposable DB with real RLS
enforcement, asserting SQL results/SQLSTATE and independent admin catalog state:

1. **Cross-clinic denial** — admin of clinic A with clinic-A context calls helper for
   clinic B → `false`; tenant-table query for clinic B → 0 rows.
2. **Revoked membership** — deactivate membership in a committed transaction; next
   helper statement under READ COMMITTED → `false` (assert no instantaneous claim).
3. **Clinic deactivation** — suspend clinic; next helper statement → `false` (requires
   the §1 clinic-status check); also assert re-establishment fails with `42501`.
4. **Expired proof** — set ledger `expires_at` to past; helper → `false`,
   `trusted_staff_clinic_id()` → NULL.
5. **Forged GUCs** — set `app.current_user_id`/`app.current_clinic_id` to other
   identities; helper unaffected (ledger-derived), cross-clinic query denied.
6. **Backend switching** — commit + new backend; helper resolves correct user/clinic
   from the re-established clinic row; exactly one clinic row per backend.
7. **Transaction boundaries** — revocation committed by a concurrent transaction is
   visible to the helper's next statement under READ COMMITTED; assert snapshot rule.
8. **Platform escalation** — clinic context + forged GUC; `is_platform_admin()` →
   false, `assert_platform_admin()` → `42501`.
9. **Grant/catalog assertions** — owner `clinicflow_definer`, SECURITY DEFINER,
   pinned search_path `pg_catalog, public`, PUBLIC none, exact grantees; negative
   `has_function_privilege` for auth/platform/public/worker.

### 5.2 Already executed (existing coverage, not B-5-specific)
- `test_a2_trusted_context_primitives.py:83-254` (8 tests): clinic context establishment,
  membership requirement, expiry, public≠staff getter, token-hash invalidation, grants.
- `test_a21b_platform_admin_security.py:27-129` (10 tests): platform flag preservation,
  forged GUC, missing/expired context, public≠user identity, platform role cannot F11.
- `test_req9_clinic_context_resolution.py:38-234` (9 tests): active membership success,
  cross-clinic non-leak, inactive membership, context set only on success.
- `test_a23p_context_lifecycle.py`, `test_a23b_nonce_cleanup.py`,
  `test_authorization_escalation.py`: backend switching, cleanup isolation, escalation
  negatives — infrastructure reusable for B-5 tests but not proof of the new helpers.

These executed tests do **not** cover the two proposed functions; they are prerequisites,
not substitutes. Proposed tests in §5.1 must be executed after B-5 implementation.

---

## 6. Recommended design (corrected)

Option A (separate clinic-staff identity helper from the already-validated clinic
ledger row) remains recommended, with these corrections:
1. Add a live `clinics.status='active'` check to the admin helper (§1) — or obtain
   explicit owner acceptance of TTL-only deactivation latency.
2. Pin both functions' `search_path` to `pg_catalog, public` (§4).
3. Keep `REVOKE ALL FROM PUBLIC` + grants to `clinicflow_app` and
   `clinicflow_rls_runtime`, with the rationale corrected: app grant is sufficient
   for runtime; runtime grant alone is insufficient.
4. Specify READ COMMITTED as the only supported isolation for protected clinic
   operations and describe revocation as statement-granular, never instantaneous.
5. Correct the §8 policy table: rename the predicate column to "proposed target
   predicate (Group 2)", mark all current predicates as GUC-based, fix `audit_isolation`
   (clinic-only, no actor branch), and state counts as 19 safe / 7 real B-5
   dependencies / 1 stale marker = 27.

## 7. Unresolved owner decisions

1. Approve Option A (B5 assessment §9) and the two function names/contracts.
2. Decide on per-query clinic-status revalidation in the helper (§1) versus TTL-only
   acceptance.
3. Confirm READ COMMITTED is the supported isolation level and accept the
   statement-granular revocation window.
4. Confirm grant set (app + runtime) and `clinicflow_definer` ownership.
5. Confirm deprecated/kept `is_active_clinic_admin` user-context variant.
6. Confirm B-2 remains separate (no worker grants or policy changes in B-5).
7. Confirm the corrected 27-policy classification and that Group 2 policy flips are a
   separate authorization (A2.2 Group 2).

## 8. Implementation and verification prerequisites

- Separate owner authorization for B-5 implementation and for A2.2 Group 2.
- A new migration parented to the then-current head (`a22g10000001` at review time),
  created only after approval.
- Real DB-backed tests from §5.1 executed against the disposable DB before any Group 2
  policy flip.
- No production access, deployment or restart.

## 9. Explicit statement

This addendum is documentation only. No application source, SQL function, migration,
test, role, grant, RLS setting or policy was modified; no migration was executed; no
data was written; no service was restarted or deployed; no Git staging, commit, push,
reset, stash, clean or checkout occurred. All pre-existing dirty and untracked files
were preserved. Only read-only catalog queries were run against the disposable DB.

**Stop after producing this addendum. Do not implement B-5 or A2.2 Group 2.**
