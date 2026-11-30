# ClinicFlow TN-01 — Read-Only Tenant RLS Authority Deep-Dive

**Date:** 2026-11-24
**Type:** Independent, evidence-based, strictly read-only investigation
**Primary question:** Do tenant-scoped PostgreSQL RLS policies derive tenant authorization from the trusted-ledger security architecture, or do any still trust caller-settable session variables (GUCs) as their authority source?

> **Authorization statement.** This investigation created exactly one file: this report. No source, SQL, migration, policy, function, trigger, test, configuration, dependency, environment file or deployment artifact was created or modified. No database was contacted, no SQL was executed, no migration or test was run, no service or container was started/stopped, no Git state was changed, and no secret value was opened. The catalog queries in §10 and the two-tenant tests in §11 are **design-only proposals — they were not executed.** No implementation was performed, including where a critical vulnerability is described.

---

## 1. Executive Summary

### 1.1 Direct answer

**The trusted-ledger architecture is genuinely implemented and internally sophisticated, but it is not the authority source for tenant data.** At migration head `b5c100000001`:

- **4 of 33 current RLS policies** derive authority from the trusted ledger (`app.trusted_user_id()`), covering only `users` (SELECT/UPDATE), `auth_sessions` and `auth_tokens` — the "Group 1" authentication cutover in `a22g10000001`.
- **24 of 33 current policies** still derive tenant identity from caller-settable GUCs through `app.current_clinic_id()` / `app.current_user_id()`.
- **3 membership policies** are **partially trusted**: their clinic id comes from a caller-settable GUC, while the admin identity comes from the ledger-backed helper `app.is_active_clinic_admin()`. (`membership_select` is **not** partially trusted — its expression at `b4e7:82-89` calls no helper and reads only the two GUCs.)
- **2 worker-outbox policies** are role-scoped to central rows and do not use tenant context at all.

Consequently, TN-01 is **CONFIRMED at source level**: a SQL-capable principal on the runtime database credential can call `set_config('app.current_clinic_id', '<other clinic>', true)` and the tenant predicates will honour it. The proof-bound ledger cannot correct this because no tenant policy consults it.

### 1.2 What is actually working

The ledger itself is well built: proof-bound `begin_request_context` with session/revocation/expiry/user-active checks, server-generated nonces, backend-PID binding, bounded TTL, transaction replay, nonce-scoped cleanup, definer ownership, `PUBLIC` revocation, pinned `search_path`, and N7 privilege revocations. The application correctly establishes this context on every normal tenant HTTP route. The failure is a **cutover gap**, not an absent architecture.

### 1.3 Most important confirmed static gaps

| # | Gap | Label |
|---|---|---|
| G-01 | 24 current tenant policies trust caller-settable GUCs; `app.current_*()` are `SECURITY INVOKER`, un-pinned, `PUBLIC`-executable reads of `current_setting()` | CONFIRMED STATIC |
| G-02 | No test forges a clinic GUC without trusted context and asserts zero tenant-table rows; several tests actively encode GUC-authoritative behavior as expected; 49 relevant tests are skip-gated and CI sets neither gate | CONFIRMED STATIC |
| G-03 | `backend/scripts/enable_rls.sql` is a stale, materially weaker parallel model (`users_select_all … USING (true)`, `idempotency_all … USING (true)`, broad grants, false FORCE comment) | CONFIRMED STATIC |
| G-04 | `begin_public_context(uuid, text)` accepts a caller-supplied clinic id with only an active-clinic check; `trusted_clinic_id()` accepts `kind='public'`; no policy consumes it today (latent) | CONFIRMED STATIC + INFERRED |
| G-05 | `begin_clinic_context` deletes the `kind='user'` ledger row, making `trusted_user_id()` NULL in clinic context; B5 clinic-context helpers are defined but unreferenced; membership writes are likely denied | CONFIRMED STATIC; runtime INFERRED |
| G-06 | FORCE ROW LEVEL SECURITY is nowhere enabled; one migration explicitly issues `NO FORCE` | CONFIRMED STATIC |
| G-07 | Public booking, health, pre-login auth, CLI and worker paths do not establish trusted context; public routes use the broad runtime credential | CONFIRMED STATIC |
| G-08 | F15 platform audit actor uses raw `app.current_user_id()` while its admin gate uses the ledger | CONFIRMED STATIC |
| G-09 | Contradictory test expectations (`test_k07_recovery_lookup.py:231-244` vs `test_a22_group1_trusted_user_identity.py:156-173`) and stale design documents claim forged GUCs are already ineffective | CONFIRMED STATIC |

### 1.4 Classification summary (current policies at head)

| Primary classification | Count |
|---|---|
| TRUSTED-LEDGER VERIFIED IN SOURCE | 4 |
| CALLER-CONTROLLED AUTHORITY | 24 |
| PARTIALLY TRUSTED | 3 |
| NO TRUSTED CONTEXT ENFORCEMENT | 0 |
| UNVERIFIED | 0 |
| NOT APPLICABLE | 2 |
| **Total** | **33** |

A source-level classification is **not** proof of deployed catalog behavior. Actual policy text, grants, role attributes and flags require the read-only catalog verification in §10.

---

## 2. Scope and Authorization Boundary

### 2.1 In scope

- Repository location, Git HEAD/branch/status, existing audit and architecture documentation.
- All 31 Alembic migrations, `backend/scripts/enable_rls.sql`, all 9 model modules.
- Every RLS policy definition (current and historical), RLS/FORCE enablement.
- Trusted-ledger tables and every context creation/validation/getter/cleanup function.
- SECURITY DEFINER functions involved in tenant authorization or tenant data access.
- Application dependency chain, middleware, DB session/transaction lifecycle, public/worker/CLI paths.
- All RLS/tenant/context/definer-related tests and CI configuration.
- Design of (not execution of) read-only catalog queries and two-tenant negative tests.

### 2.2 Explicitly out of scope / not performed

Database connection or SQL execution of any kind; test execution; migration/seeds/reset; service/container/worker/emulator control; code changes; Git writes; secret value inspection; runtime HTTP calls; browser testing; deployment inspection. Runtime and database claims are therefore **NOT VERIFIED** throughout.

### 2.3 Evidence labels

**CONFIRMED STATIC** — directly supported by current source/migration text at the cited line.
**DOCUMENTED DESIGN** — described in documentation or docstrings but not established in executable code.
**INFERRED** — reasoned from multiple confirmed static facts; reasoning stated.
**NOT VERIFIED** — requires database, runtime or deployment evidence unavailable here.
**CONTRADICTED** — documentation and executable source disagree.

Five layers are kept distinct: (1) intended architecture, (2) current source implementation, (3) migration-defined database state, (4) actual deployed catalog state — **NOT VERIFIED**, (5) runtime behavior — **NOT VERIFIED**.

---

## 3. Repository and Git Baseline

| Item | Recorded value |
|---|---|
| Expected repository | `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1` |
| Accessible | Yes — `.git`, `backend/app/main.py`, `frontend/`, `docs/audits/` all present |
| Branch | `main` |
| HEAD | `6bb269f89923868b0564595c143c7f6b0c731d8d` (2026-11-04, "first commit") |
| `git status --porcelain` before investigation | 170 entries: 62 modified, 108 untracked, 0 staged |
| Destination directory | `docs/audits` exists (contained 2 prior reports) |
| Destination file before investigation | Did not exist |
| Baseline artifacts | Initial status snapshot and SHA-256 hashes of 414 source/config/doc files written **outside** both repositories, to `C:\Users\DELL\AppData\Local\Temp\opencode\tn01_initial_status.txt` and `tn01_initial_hashes.txt` |

Pre-existing dirty/untracked files were treated as user work and were not touched. The harness working directory remains a stale, nearly empty copy of a similar path; the expected repository was explicitly confirmed and used, with no guessing.

---

## 4. Tenant-Table Inventory

### 4.1 Complete inventory (30 tables: 28 public + 2 private ledger)

RLS status below is **as represented in migration source**, not as observed in a catalog. FORCE RLS is **not enabled on any table** (see §4.2).

| # | Schema.table | Ownership / FK path | Scope | RLS enabled by | Current policies | Definer access |
|---|---|---|---|---|---|---|
| 1 | `public.clinics` | `id` is tenant root; membership via `clinic_memberships` | Direct (root) | `ec102d445fbc:160` | `clinic_isolation` | F10/F10b/F10c reads; F15 update |
| 2 | `public.clinic_branches` | `clinic_id → clinics.id` | Direct | `ec102d445fbc:160` | `branch_isolation` | — |
| 3 | `public.clinic_counters` | `clinic_id → clinics.id` | Direct | `ec102d445fbc:160` | `counter_isolation` | — |
| 4 | `public.clinic_memberships` | `clinic_id`, `user_id` | Direct (dual) | `ec102d445fbc:160` | 4 membership policies | helper reads |
| 5 | `public.clinic_settings` | `clinic_id → clinics.id` | Direct | `ec102d445fbc:160` | `settings_isolation` | — |
| 6 | `public.doctors` | `clinic_id`, `user_id` | Direct | `ec102d445fbc:160` | `doctor_isolation` | — |
| 7 | `public.patients` | `clinic_id`, nullable `user_id` | Direct | `ec102d445fbc:160` | `patient_isolation` | — |
| 8 | `public.services` | `clinic_id → clinics.id` | Direct | `ec102d445fbc:160` | `service_isolation` | — |
| 9 | `public.doctor_schedules` | `clinic_id`, `doctor_id`, `branch_id` | Direct | `ec102d445fbc:160` | `schedule_isolation` | — |
| 10 | `public.doctor_services` | `clinic_id`, doctor, service | Direct | `ec102d445fbc:160` | `doctor_service_isolation` | — |
| 11 | `public.schedule_exceptions` | `clinic_id`, `doctor_id`, `branch_id` | Direct | `ec102d445fbc:160` | `exception_isolation` | — |
| 12 | `public.appointments` | `clinic_id` + same-clinic FKs | Direct | `ec102d445fbc:160` | `appointment_isolation` | — |
| 13 | `public.appointment_status_history` | composite FK `(clinic_id, appointment_id)` | Indirect child | `ec102d445fbc:160` | `history_isolation` | — |
| 14 | `public.queue_entries` | composite FK to appointments | Indirect child | `ec102d445fbc:160` | `queue_isolation` | — |
| 15 | `public.invoices` | `clinic_id` + appointment FK | Direct/child | `ec102d445fbc:160` | `invoice_isolation` | — |
| 16 | `public.invoice_items` | composite FK `(clinic_id, invoice_id)` | Indirect child | `ec102d445fbc:160` | `invoice_item_isolation` | — |
| 17 | `public.payments` | `clinic_id` + invoice FK | Direct/child | `ec102d445fbc:160` | `payment_isolation` | — |
| 18 | `public.refunds` | `clinic_id` + payment FK | Direct/child | `ec102d445fbc:160` | `refund_isolation` | — |
| 19 | `public.availability_impacts` | `clinic_id`, exception, appointment | Direct/child | `f0a7c3b91e4c:57` | `impact_isolation` | — |
| 20 | `public.notification_reads` | `clinic_id`, `user_id`, notification | Direct/dual | `f0a7c3b91e4c:57` | `notification_read_isolation` | — |
| 21 | `public.notification_outbox` | nullable `clinic_id`, `kind` | Direct (nullable) | `ec102d445fbc:160` | `outbox_isolation` + 2 worker policies | AF14 definer writes `clinic_id = NULL` |
| 22 | `public.notifications` | `user_id`, nullable `clinic_id` | Direct/indirect | `ec102d445fbc:160` | `notification_isolation` | F15 inserts |
| 23 | `public.audit_logs` | nullable `clinic_id`, `actor_user_id` | Direct/indirect | `ec102d445fbc:160` | `audit_isolation` (clinic-only at head) | F15/F25 inserts |
| 24 | `public.idempotency_keys` | `scope` text encodes `user:<uuid>` / `clinic:<uuid>` / `global`; **no `clinic_id`** | Indirect (value-encoded) | `ec102d445fbc:160` | `idempotency_scope` | — |
| 25 | `public.users` | global identity root; FK target | Indirect (identity) | `ec102d445fbc:160` | `users_read_self`, `users_update_self` | F1/F2/F25 |
| 26 | `public.auth_sessions` | `user_id → users.id` | Indirect | `ec102d445fbc:160` | `session_isolation` | F2/F7/F8/F9 |
| 27 | `public.auth_tokens` | `user_id → users.id` | Indirect | `ec102d445fbc:160` | `token_isolation` | F16/F17/F24 |
| 28 | `public.platform_admins` | `user_id → users.id`, global privilege root | Indirect (privilege) | `ec102d445fbc:160` | **No policy at head**; `SELECT` revoked (`c2e8b47f1a63:132`) | F11/F12 definer reads |
| 29 | `app_private.auth_session_context` | `session_id → auth_sessions.id` | Ledger (not tenant data) | `f0a7c3b91e45:75` | none; `REVOKE ALL` (`:77-83`) | definer-only |
| 30 | `app_private.request_context` | `session_id`, `user_id`, `clinic_id` | Ledger / authority source | `f0a7c3b91e46:74` | none; `REVOKE ALL` (`:77`) | definer-only |

**Indirect tenant ownership is broader than `clinic_id`:** note `idempotency_keys` (scope string), `platform_admins` (privilege root), `auth_*` tables (identity root), the two `app_private` ledger tables, and child tables whose tenant relationship comes from composite same-clinic foreign keys rather than a standalone `clinic_id` predicate.

### 4.2 RLS / FORCE status

- RLS enablement for the base 26 public tables: `ec102d445fbc:158-160` (`ALTER TABLE … ENABLE ROW LEVEL SECURITY` over the list at `:110-137`). **CONFIRMED STATIC**.
- Two later tenant tables: `f0a7c3b91e4c:55-58` emits `ENABLE ROW LEVEL SECURITY` **and** `NO FORCE ROW LEVEL SECURITY` for `availability_impacts` and `notification_reads`. **CONFIRMED STATIC**.
- No migration anywhere issues `FORCE ROW LEVEL SECURITY`. The only other FORCE strings are comments/deferrals (`a22g10000001:19`, `d9c2e4b17f60:45`). **CONFIRMED STATIC**.
- `backend/scripts/enable_rls.sql:29-30` claims "with FORCE … FORCE ensures even table owners cannot bypass RLS" but `:31-56` issue plain `ENABLE ROW LEVEL SECURITY` only — **CONTRADICTED** within the same file.
- Trigger relevant to tenant authorization: `users_guard_security_columns` BEFORE UPDATE on `users` (`b4e7c2a91d38:197-203`), final body `f7a1c9d2e480:107-148` requiring `session_user = 'clinicflow_auth'` for sensitive-column changes.
- Exclusion constraint `appointments_no_double_booking` is a table constraint, not RLS (`a39c3680c0c7:740-751`).

---

## 5. Complete RLS Policy Inventory

### 5.1 Totals

- **49 policy definitions in migrations**: 33 current at head, 16 historical or downgrade-only.
- The stale `backend/scripts/enable_rls.sql` defines an additional parallel policy set (not counted above), with divergent and weaker semantics (§5.6).
- All policies use default **PERMISSIVE** semantics; the keyword `RESTRICTIVE` appears nowhere. Where multiple permissive policies apply to the same role/command they OR together (notably `notification_outbox` across `clinicflow_app` and `clinicflow_auth_worker`).

### 5.2 Current policies at head — authority source

Template repeated across the base tenant tables (`ec102d445fbc`, e.g. `:186-192`, `:330-343`):

> `FOR ALL TO clinicflow_app USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL) WITH CHECK (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)`

| Current policy (definition) | Table | Command | Authority source | Ledger integration | Notes |
|---|---|---|---|---|---|
| `clinic_isolation` `ec102:168` | clinics | SELECT | `user_id = app.current_user_id()` via membership subquery | None | Only SELECT; no WITH CHECK |
| `branch_isolation` `:182` | clinic_branches | ALL | `current_clinic_id()` | None | fail-closed USING + WITH CHECK |
| `counter_isolation` `:197` | clinic_counters | ALL | `current_clinic_id()` | None | — |
| `settings_isolation` `:227` | clinic_settings | ALL | `current_clinic_id()` | None | — |
| `doctor_isolation` `:242` | doctors | ALL | `current_clinic_id()` | None | — |
| `patient_isolation` `:257` | patients | ALL | `current_clinic_id()` | None | — |
| `service_isolation` `:272` | services | ALL | `current_clinic_id()` | None | — |
| `schedule_isolation` `:287` | doctor_schedules | ALL | `current_clinic_id()` | None | — |
| `doctor_service_isolation` `:302` | doctor_services | ALL | `current_clinic_id()` | None | — |
| `exception_isolation` `:317` | schedule_exceptions | ALL | `current_clinic_id()` | None | extended by M4 |
| `appointment_isolation` `:332` | appointments | ALL | `current_clinic_id()` | None | — |
| `history_isolation` `:347` | appointment_status_history | ALL | `current_clinic_id()` | None | indirect child |
| `invoice_isolation` `:362` | invoices | ALL | `current_clinic_id()` | None | — |
| `invoice_item_isolation` `:377` | invoice_items | ALL | `current_clinic_id()` | None | indirect child |
| `payment_isolation` `:392` | payments | ALL | `current_clinic_id()` | None | — |
| `refund_isolation` `:407` | refunds | ALL | `current_clinic_id()` | None | — |
| `queue_isolation` `:422` | queue_entries | ALL | `current_clinic_id()` | None | — |
| `outbox_isolation` `:437` | notification_outbox | ALL | `current_clinic_id()` | None | coexists with worker policies (different roles) |
| `notification_isolation` `:452` | notifications | ALL | `current_user_id()` **OR** `current_clinic_id()` | None | WITH CHECK at `:461` lacks `IS NOT NULL` |
| `idempotency_scope` `:541` | idempotency_keys | ALL | `current_user_id()` / `current_clinic_id()` interpolated into `scope` text | None | `scope='global'` also permitted |
| `membership_select` `b4e7:82` | clinic_memberships | SELECT | user GUC OR clinic GUC | None | — |
| `membership_insert` `b4e7:92` | clinic_memberships | INSERT | clinic GUC + helper | Helper identity ledger-backed | patient self-enrolment branch not clinic-constrained |
| `membership_update` `b4e7:111` | clinic_memberships | UPDATE | clinic GUC + helper | Helper identity ledger-backed | — |
| `membership_delete` `b4e7:127` | clinic_memberships | DELETE | clinic GUC + helper | Helper identity ledger-backed | — |
| `audit_isolation` `c2e8:84` (applied `:128-129`) | audit_logs | ALL | `current_clinic_id()` | None | platform-admin OR-branch removed at head |
| `impact_isolation` `f0a7e4c:173` (template `:61`) | availability_impacts | ALL | `current_clinic_id()` | None | — |
| `notification_read_isolation` `f0a7e4c:192-194` | notification_reads | ALL | clinic GUC OR user GUC | None | — |
| `auth_worker_outbox_select` `f0a7e49:436` | notification_outbox | SELECT | Row data only: `clinic_id IS NULL AND kind IN (...)` | N/A | role `clinicflow_auth_worker` |
| `auth_worker_outbox_update` `f0a7e49:444` | notification_outbox | UPDATE | same | N/A | role `clinicflow_auth_worker` |
| `users_read_self` `a22g:53` | users | SELECT | `id = app.trusted_user_id()` | **YES** | `AND trusted_user_id() IS NOT NULL` |
| `users_update_self` `a22g:64` | users | UPDATE | `id = app.trusted_user_id()` | **YES** | USING + WITH CHECK guarded |
| `session_isolation` `a22g:76` | auth_sessions | ALL | `user_id = app.trusted_user_id()` | **YES** | USING + WITH CHECK guarded |
| `token_isolation` `a22g:88` | auth_tokens | ALL | `user_id = app.trusted_user_id()` | **YES** | USING + WITH CHECK guarded |

### 5.3 Historical / downgrade-only policies (16)

- `ec102d445fbc` superseded: `membership_isolation` (`:212`), `users_read_self` (`:468`), `users_update_self` (`:475`), `session_isolation` (`:484`), `token_isolation` (`:493`), `audit_isolation` (`:502`), `platform_admin_isolation` (`:531`).
- `b4e7c2a91d38`: `platform_admin_read_self` (`:143`, dropped at `c2e8:135`), downgrade `membership_isolation` (`:222`), downgrade `platform_admin_isolation` (`:238`).
- `c2e8b47f1a63`: `ORIGINAL_AUDIT_POLICY` (`:50`), `ORIGINAL_PLATFORM_POLICY` (`:77`).
- `a22g10000001`: four downgrade policies reverting to `app.current_user_id()` (`:102,112,123,134`).

### 5.4 GUC / helper call-site sweep (source)

**Authority-defining GUC getters** — `a6fc060e752a:26-29` and `:34-37`:

> `SELECT NULLIF(current_setting('app.current_user_id', true), '')::UUID;`
> `SELECT NULLIF(current_setting('app.current_clinic_id', true), '')::UUID;`

Both are `LANGUAGE SQL STABLE`, **SECURITY INVOKER (default)**, with no pinned `search_path`, no explicit owner change and no `REVOKE`/`GRANT` — therefore callable by `PUBLIC`. **CONFIRMED STATIC**.

**Authority-consuming:** all `ec102` tenant policies, `b4e7` membership policies, `f0a7e4c` templates, `f0a7e49` worker policies (no GUC), and the four Group-1 ledger policies.

**Application writes:** `_set_local()` executes `SELECT set_config(:name, :value, true)` (`backend/app/db/session.py:68-77`); `set_user_context` (`:559-567`), `set_clinic_context` (`:570-578`), `clear_rls_context` (`:586-587`), `allow_user_security_updates` (`:692-722`). The only executed `SET LOCAL` statements are through `set_config(..., true)`; literal `SET LOCAL` text appears only in docstrings (`rls_middleware.py:11`, `rls.py:50`, `session.py:253`).

**Bookkeeping GUCs:** transient password transport (`d3a7f1c9b205:87,95,109`; `e4b7c1d9a206:102,110,124`; `f0a7c3b91e49:97,105,119`) and `app.allow_user_security_update` (now gated by `session_user = 'clinicflow_auth'`, `f7a1c9d2e480:129-130`).

### 5.5 Trusted-ledger authority in policies

Only `a22g10000001:36-94` places `app.trusted_user_id()` in policy predicates. **No policy references `trusted_clinic_id()`, `trusted_staff_clinic_id()`, `trusted_clinic_user_id()`, `is_active_clinic_admin_for_clinic_context()` or `begin_public_context` output.** The head migration `b5c100000001:15` states: "all Group 1 / tenant policies are untouched." **CONFIRMED STATIC**.

### 5.6 Stale parallel SQL script — conflicting policy model

`backend/scripts/enable_rls.sql` differs materially from migrations:

| Concern | Script evidence | Migration head |
|---|---|---|
| `users_select_all … USING (true)` | `:197-200` | `users_read_self` ledger-backed (`a22g:53`) |
| `idempotency_all … USING (true)` | `:243-246` | `idempotency_scope` (`ec102:541`) |
| Tenant policies `FOR ALL` with **no `WITH CHECK`** | `:77-194` | all have WITH CHECK |
| `clinic_isolation` `FOR ALL` with platform-admin OR-branch | `:61-74` | `FOR SELECT`, membership-only (`ec102:168`) |
| Broad DML + EXECUTE grants, default privileges | `:20-27` | narrowed by many later migrations |
| Claims FORCE RLS | `:29-30` vs `:31-56` | no FORCE anywhere |
| Missing newer tables/functions | no `availability_impacts`, `notification_reads`, worker policies, ledgers | present in migrations |

Applying this script would **widen** access; it is not a valid reproduction of head schema. **CONFIRMED STATIC**; whether any environment has applied it is **NOT VERIFIED**.

---

## 6. Trusted-Ledger Implementation Trace

### 6.1 Lifecycle (all CONFIRMED STATIC unless noted)

1. **Identity authentication.** `backend/app/api/deps.py:53-79` `get_token_identity()` → `core/security.py:78-119` `decode_access_token()`: HS256, `type=access`, `ver==2`, canonical UUID `sub`/`sid`, `ctx` matching `^[0-9a-f]{64}$`, `jti`, `iat/exp`. Proof generated server-side with `secrets.token_urlsafe(32)` (`services/auth.py:177-178`); JWT carries only SHA-256 hash of `ctx:<proof>` (`security.py:63,71-72`); raw proof in `cf_ctx` HttpOnly cookie (`deps.py:31-40`).
2. **Proof validation.** `deps.py:112-145`: `sid` from signed token, `ctx` presence from token, raw proof from cookie; missing any → `AUTH_CONTEXT_REQUIRED` **before any tenant query**. `begin_request_context(:sid,:raw,:nonce)` at `:130-133`.
3. **Membership validation.** Application: `services/tenancy.py:147-162` active membership; `:170-172` active clinic; `:176-195` doctor/patient profiles. Definer re-check: `a20000000001:212-219` membership and `:221-226` clinic status, raising `42501`.
4. **Context creation.** `app.begin_request_context(uuid,text,text)` final at `a20000000001:45-149`: SECURITY DEFINER, `SET search_path = pg_catalog, public`; null/format guards (`:62-72`); session existence/revocation/expiry (`:74-83`); user active (`:85-91`); proof hash equality (`:93-113`); deletes prior rows for backend (`:115-117`); inserts `kind='user'`, `clinic_id=NULL`, TTL = `LEAST(session.expiry, context.expiry, now()+5min)` (`:119-137`); owner definer, `PUBLIC` revoked, GRANT to app/runtime/auth/platform (`:142-149`).
5. **Clinic binding.** `app.begin_clinic_context(uuid,text)` `a200:155-260`: requires live `'user'` row on the same backend with matching nonce (`:177-186`), revalidates session/user/context/membership/clinic (`:188-226`), **deletes the user row** (`:228-230`), inserts `kind='clinic'` (`:232-250`).
6. **Binding to connection/transaction.** Ledger key `(backend_pid = pg_backend_pid(), backend_start = pg_postmaster_start_time(), nonce)` (`f0a7c3b91e46:57,165-166`). `a23b00000001:74-76` notes `backend_start` is cluster-wide, so effective isolation is PID-based. Application `RLSSession.after_begin` listeners replay GUCs (`session.py:265-271`) and re-establish ledger context with a **fresh nonce** on every new transaction (`:274-306`), skipping nested transactions (`:285-286`).
7. **Getter validation.** Every trusted getter filters on current backend PID/start and `expires_at > now()`; row-kind gates differ per getter (§6.2).
8. **Cleanup.** `end_request_context()` (`f0a7c3b91e46:328-344`), nonce-scoped `end_request_contexts(uuid,text[],int[])` (`a23b00000001:38-99`, max 64 nonces), `invalidate_request_contexts(text)` (`a200:265-288`). Legacy `end_session_contexts` was dropped (`a23c00000001:57-60`). Application `end_trusted_context()` (`session.py:157-247`) clears memory artifacts first (`:185-188`) then deletes via an independent AUTOCOMMIT connection (`:210-216`), retaining keys on failure for TTL-based expiry (`:229-247`).
9. **Failure behavior.** No/malformed context → 401 (`deps.py:65-66,123-145`); invalid proof/session → SQLSTATE `42501`→401; clinic resolution failure → generic 404 (`tenancy.py:135-144`); getter with no matching live row returns NULL (**INFERRED** from verbatim predicates, corroborated by `test_a2_trusted_context_primitives.py:99-101`).
10. **Forgery resistance.** Trusted getters take no GUC or caller id; `app_private` is `REVOKE`d from non-definers (`f0a7c3b91e46:77-78`). **INFERRED:** GUC forgery yields NULL from trusted getters — as documented in `SR02_TRUSTED_IDENTITY_ARCHITECTURE.md:465-468` — but that protection does not reach the 23 GUC-based tenant policies.

### 6.2 Every context getter — authority predicate

| Getter | Final definition | Predicate / kind gate | ACL |
|---|---|---|---|
| `app.trusted_user_id()` | `f0a7c3b91e46:254-274` | `kind='user'`, user_id, live, current backend | definer; REVOKE PUBLIC; GRANT app/runtime/auth/platform |
| `app.trusted_clinic_id()` | `f0a7c3b91e46:278-298` | `kind IN ('user','clinic','public')`, clinic_id, live | same |
| `app.trusted_context_kind()` | `f0a7c3b91e46:302-321` | any live row | PUBLIC revoked at `a1c0d1000001:84` |
| `app.trusted_staff_clinic_id()` | `a20000000001:293-315` | `kind IN ('user','clinic')`, non-null user+clinic, live | GRANT app/runtime |
| `app.trusted_clinic_user_id()` | `b5c100000001:36-56` | `kind='clinic'`, non-null user+clinic, live | GRANT app/runtime; **no policy/app use** |
| `app.current_user_id()` | `a6fc060e752a:26-29` | `current_setting('app.current_user_id', true)` | INVOKER, PUBLIC, un-pinned path |
| `app.current_clinic_id()` | `a6fc060e752a:34-37` | `current_setting('app.current_clinic_id', true)` | INVOKER, PUBLIC, un-pinned path |

### 6.3 Documented-vs-source contradictions

| # | Documented claim | Source evidence | Label |
|---|---|---|---|
| D1 | `SR02_TRUSTED_IDENTITY_ARCHITECTURE.md:465-468,459-461`: forged GUCs are ignored; `current_user_id()` is a definer getter reading the ledger via `app.context_nonce` | `a6fc:26-29` defines a plain INVOKER `current_setting()` read; no `app.context_nonce` GUC exists in `backend/`; 23 policies still use it | **CONTRADICTED (CONFIRMED STATIC)** |
| D2 | `b5c100000001:7-16` promotes trusted clinic-staff identity | no policy/app call site for B5 helpers | CONFIRMED STATIC |
| D3 | `a200:151-152` implies user identity remains available in clinic context | `a200:228-230` deletes the user row; getter requires `kind='user'`; test asserts NULL (`test_a2_...:99-101`) | CONFIRMED STATIC |
| D4 | `SR02_TRUSTED_IDENTITY_ARCHITECTURE.md:708`: forged GUC cannot reach platform functions | correct for F12-F15, but F11 remains app-executable (`d3a7:16-18`) and F15 audit actor uses raw GUC (`d9c2:555`) | CONTRADICTED (partial) |
| D5 | `A1.0_BASELINE_AND_THREAT_MODEL.md:39` cites PUBLIC EXECUTE on `begin_public_context` as current | `a1c0d1000001:83` later revokes it | CONTRADICTED |
| D6 | `d9c2:39-43` R14 SELECT on `platform_admins` deferred | `c2e8:18-20,127-154` revokes it and drops policy | CONTRADICTED |
| D7 | `a23p:8-14` describes `end_session_contexts()` as live | `a23c:57-60` drops it; app uses `end_request_contexts` | CONTRADICTED |

### 6.4 Latent authority concern: public context

`app.begin_public_context(p_clinic_id uuid, p_nonce text)` (`f0a7c3b91e46:192-247`) validates only `clinics.status='active'` (`:212-218`), accepts a caller-supplied clinic id, and creates `kind='public'` rows. `app.trusted_clinic_id()` accepts `kind='public'`. EXECUTE is granted to `clinicflow_app`, runtime and `clinicflow_auth` (`:243-247`; built-in PUBLIC revoked at `a1c0d:83`). No current policy consumes `trusted_clinic_id()`, so there is **no demonstrated cross-tenant data path**; **INFERRED** latent risk if a future policy uses that getter without a kind guard. `docs/architecture-evolution/A2.2_GROUP2_BATCH1_TRUSTED_CLINIC_ID_CORRECTION.md:50-79` warns about exactly this.

---

## 7. SECURITY DEFINER Analysis

### 7.1 Definer role contract

- `clinicflow_definer`: `NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT` (`d9c2e4b17f60:597-613`); assertions require no memberships, no owned tables, pinned `search_path`, `PUBLIC` revoke, narrow grantees (`:832-859`); re-verified after remediation (`f0a7c3b91e4b:89-140`).
- Runtime role: `NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS` (`b1d4f6a90c72:74-89`).
- Dedicated roles: `clinicflow_auth` (`e4b7c1d9a206`), `clinicflow_platform` (`d3a7f1c9b205`), `clinicflow_auth_worker` (`f0a7c3b91e49`), `clinicflow_public` (`a1c0d1000001:56-69`, zero-grant, 3-function allowlist).
- BYPASSRLS is intentional and documented: "BYPASSRLS bypasses policies, not privileges" (`d9c2:618-621`). It is the mechanism by which auth/public/platform definers see rows the runtime role cannot. **CONFIRMED STATIC / DOCUMENTED DESIGN.** Catalog truth **NOT VERIFIED**.

### 7.2 Function register (security-relevant subset)

All functions below are SECURITY DEFINER with `SET search_path = pg_catalog, public`, owner `clinicflow_definer`, `REVOKE ALL … FROM PUBLIC`, and explicit EXECUTE grants unless stated.

| Function | Final definition | Authority / validation | Denial |
|---|---|---|---|
| `begin_request_context(uuid,text,text)` | `a200:45-149` | sid + proof hash + session/user/expiry; no user id argument | `22023` malformed, `42501` invalid |
| `begin_clinic_context(uuid,text)` | `a200:155-260` | live user ledger + membership + active clinic | `22023`/`42501` |
| `begin_public_context(uuid,text)` | `f0a7c3b91e46:192-247` | active clinic only; caller-supplied clinic id | `22023`/`42501` |
| `begin_public_session(text,text)` | `a1c0d1000001:101-138` | slug→definer profile, then public context; GRANT only `clinicflow_public` | `22023`/`42501` |
| `trusted_user_id()` / `trusted_clinic_id()` / `trusted_context_kind()` / `trusted_staff_clinic_id()` / `trusted_clinic_user_id()` | §6.2 | ledger predicates only | NULL |
| `end_request_context()` / `end_request_contexts(...)` / `invalidate_request_contexts(text)` | §6.1 step 8 | nonce/PID/session scoped | silent / `22023` |
| `is_active_clinic_admin(uuid)` | `a21a00000001:32-48` | caller clinic id + `trusted_user_id()`; no GUC fallback | `false` |
| `is_platform_admin()` | `a21b00000001:29-42` | `platform_admins.user_id = trusted_user_id()`; no GUC fallback | `false` |
| `is_active_clinic_admin_for_clinic_context(uuid)` | `b5c100000001:60-82` | `trusted_clinic_user_id()` + `trusted_staff_clinic_id()` + active clinic | `false`; **unused** |
| F1 `auth_credential_for_login(text)` | `d9c2:86-104`, ACL `e4b7:310-313` | email→hash oracle; **auth role only** | no row |
| F2 `auth_record_login(uuid)` | `d9c2:111-122`, ACL `f0a7c3b91e44:51-56` | active user; auth only | no-op |
| F7 `auth_rotate_session(...)` | `f0a7c3b91e45:189-304` | reuse detection revokes family (`254-266`); auth only | status codes |
| F8 `auth_revoke_session(text)` | `f0a7c3b91e45:321-343` | auth only | boolean |
| F9 `auth_create_session(...)` | `f0a7c3b91e45:93-169` | validates password hash (`142-144`), proof regex, expiry | exceptions |
| F16/F17/F18/F24/F25 | `f0a7c3b91e47:51-396` | purpose allowlists, locked token rows, session revocation, active user | status codes |
| F12 `assert_platform_admin()` | `d9c2:351-366` | `is_platform_admin()` else `42501`; platform only | `42501` |
| F13/F14/F15 | `d9c2:373-583` | admin guard then definer aggregates/updates | empty set / `22023` |
| F10/F10b/F10c (public clinic functions) | `d9c2:234-323` | active clinic/slug, public columns only | no rows |
| `auth_user_for_recovery(text)` | `f0a7c3b91e4a:71-94` | narrow row, no hash; auth only | STRICT no rows |
| `auth_outbox_enqueue(...)` | `f0a7c3b91e49:350-420` | kind allowlist, central scope; auth only | `22023`/false |
| `guard_user_security_columns()` | `f7a1c9d2e480:107-148` | **SECURITY INVOKER**; `session_user='clinicflow_auth'` gate (`:129-130`) | `42501` |

N7 revocations: N7a `f0a7c3b91e42:46-55` (runtime `SELECT` on `auth_sessions`), N7b `f0a7c3b91e43:54-66` (F7), N7c `f0a7c3b91e44:49-64` (F2/F8), `f0a7c3b91e48:25-39` (runtime DML). Security downgrades are deliberate no-ops. **CONFIRMED STATIC**.

### 7.3 Boundary findings

- **C1 — intended bypass:** definer BYPASSRLS plus column grants is deliberate; ledger tables have RLS enabled but no policy and are definer-only (`f0a7c3b91e46:74-78`).
- **C2 — no session state in trusted getters:** no GUC, header, or caller id enters a trusted getter.
- **C3 — legacy GUC getters remain PUBLIC/INVOKER:** the only GUC-facing DB authority surface (`a6fc:26-37`).
- **C4 — caller-supplied ids in definers are server-validated:** `begin_clinic_context` (membership), `begin_public_context` (active-only — weakest), `is_active_clinic_admin` (no user id), platform/auth functions (ledger or exclusive credential).
- **C5 — mixed boundary in F15:** admin gate uses ledger-derived `is_platform_admin()`, audit actor written from raw `app.current_user_id()` (`d9c2:555`). **CONFIRMED STATIC**; mis-attribution if GUC forged on platform session.
- **C6 — row-kind switch breaks helper semantics:** `trusted_user_id()` NULL in clinic context; `is_active_clinic_admin()` then returns false (TN-02). **CONFIRMED STATIC**; runtime denial INFERRED.
- **C7 — B5 helpers unused:** defined and granted but referenced only by tests.
- **C8 — nonce is a bearer capability:** `end_request_contexts` validates format/count, not ownership, beyond nonce secrecy (`a23b:74-80`).
- **C9 — migration self-assertions exist** for owner/security/path/grants (`d9c2:777-863`); their successful execution is **NOT VERIFIED**.

---

## 8. Application-to-Database Context Trace

### 8.1 Dependency map

| Dependency | Credential / engine | Context | Routes |
|---|---|---|---|
| `get_db` (`session.py:590-601`) | runtime `SessionLocal` | none ("without any RLS context", `:591`) | health/ready, register, reset, verify |
| `get_request_db` (`deps.py:82-167`) | runtime `SessionLocal` | proof + user GUC; **no clinic GUC** (`:91-92`) | `/auth/me`, resend, all tenant routes via aliases |
| `get_anonymous_request_db` (`deps.py:261-268`) | runtime `SessionLocal` | none; services may set clinic GUC | login/refresh/logout, all public v1/v2 routes |
| `get_platform_db` (`deps.py:169-258`) | platform engine | proof + user GUC; no clinic GUC | `/platform/*` |
| `get_auth_db` | **no such dependency** | dedicated auth engine used inside services | none |
| `get_db_with_rls` (`session.py:663-688`) | runtime | caller-supplied user/clinic GUCs | **no route** |
| Worker session (`worker.py:75`) | runtime `SessionLocal()` | **none before gate** | tenant tick |
| Auth-worker session (`worker.py:105`) | auth-worker engine | none by design | auth outbox |

### 8.2 Normal tenant request sequence (CONFIRMED STATIC)

1. Bearer extraction and strict v2 token validation (`deps.py:53-79`; `security.py:78-119`).
2. `sid`/`ctx` from token + raw proof from `cf_ctx` cookie; fail closed if any missing (`deps.py:117-126`).
3. `app.begin_request_context` with server-generated nonce (`deps.py:128-137`).
4. `set_trusted_user_context` + `set_user_context` → `set_config('app.current_user_id', <verified sub>, true)` (`deps.py:136-137`; `session.py:559-567`).
5. User row load (`deps.py:271-276`).
6. URL `clinic_id` treated as untrusted (`deps.py:291-293`); active membership check (`tenancy.py:147-162`).
7. Clinic GUC set from **membership-derived** clinic id (`tenancy.py:168`), not the raw URL value; cleared on later failures (`:171,183,194`).
8. `app.begin_clinic_context(:c,:n)` + `set_trusted_clinic_context` (`tenancy.py:200-207`).
9. Query/write; commits owned by route/service; `after_begin` replay re-establishes GUCs and ledger with a fresh nonce (`session.py:265-306`).
10. Teardown: rollback → `end_trusted_context` → close (`deps.py:156-166`).

Every tenant route module resolves context through `get_clinic_context_with_rls` / `get_db_with_rls_context`, which are **literal aliases** of `get_clinic_context` / `get_request_db` (`deps.py:283-308`), including the duplicated local role helpers in `clinic.py`, `catalog.py`, `appointments.py`, `queue.py`, `billing.py`, `reports.py`, `availability.py`. **CONFIRMED STATIC**.

### 8.3 Paths without trusted tenant context

| Path | Evidence | Gap |
|---|---|---|
| Public v1/v2 booking | `public.py:94,125,132,162`; `v2/public.py:21`; `tenancy.py:103-116` | anonymous runtime session; definer slug lookup + `set_clinic_context` only; no `begin_public_context`, no ledger |
| Health / readiness / pool-affinity | `health.py:58,324,338` | `get_db`, no context |
| Pre-login auth (register/reset/verify/forgot) | `auth.py:56-66,129-163` | `get_db` or auth engine only |
| Platform | `platform.py:25-79`; `deps.py:169-258` | user proof, no clinic context; authority via definer gate |
| Worker tenant tick | `worker.py:36-81` | gate reads empty context and raises `WorkerContextUnavailable` on **every** tick |
| CLI seed/reset | `cli.py:71-73,923-940` | broad runtime credential, no RLS context |
| `tasks/email.py` | `:1-41` | no DB |

Public booking isolation is **not equivalent** to staff paths at the application layer: staff adds proof + ledger + PID revalidation; public adds none. Whether DB-layer isolation is effectively equivalent is **NOT VERIFIED**.

### 8.4 Connection pooling and context cleanup

`RLSSession` uses `set_config(..., true)` (transaction-local) and `after_begin` replay because routes commit mid-request (`session.py:251-271`). Cleanup removes cached artifacts before the autocommit delete to avoid re-establishment (`session.py:185-188`), uses an independent AUTOCOMMIT connection (`:210-216`), caps tracked `(pid, nonce)` pairs at 64 (`:44,109-116`), and relies on ≤5-minute TTL for overflow (`:219-228`). Potential static leak candidates: cleanup failure/overflow leaving ledger rows until TTL; no application-level backend-affinity verification except the diagnostic endpoint (`health.py:58-120`). Runtime leak-freedom **NOT VERIFIED**.

### 8.5 Middleware

Registered in `main.py`: CORS (`:41-55`), GZip (`:56`), `CorrelationMiddleware` (`:59`), `RateLimitMiddleware` only in production (`:62-63`), functional `request_context` (`:65-103`). `RLSContextMiddleware` is **not imported or registered**; its docstring claims GUC setting (`core/rls_middleware.py:10-11`) but its body only parses the URL path into `request.state.clinic_id` (`:42-49`). **CONFIRMED STATIC**. No registered middleware sets tenant GUCs.

### 8.6 Broad exception handling

Context establishment failures are converted to `AuthError("AUTH_CONTEXT_REQUIRED")` 401 via `except DBAPIError` **and** `except Exception` (`deps.py:138-145`, platform `:224-231`). This is fail-closed but masks infrastructure faults. Clinic resolution failures become generic 404 (`tenancy.py:135-144`), preventing existence oracles. Uncaught errors become sanitized 500 (`main.py:146-178`). **CONFIRMED STATIC**.

---

## 9. Security Test Coverage Assessment

### 9.1 Gating and CI configuration

| Gate | Exact location | Effect |
|---|---|---|
| `RLS_ENABLED` default `false` | `backend/tests/conftest.py:221` | control read at import |
| `test_request_context.py:53-56` | `skipif(RLS_ENABLED != "true")` | 21 tests skipped |
| `test_rls_enforcement.py:24-27` | `skipif(RLS_ENABLED != "true")` | 14 tests skipped |
| `test_rls_corrections.py:18-21` | `skipif(TEST_ENV != "true")` | 14 tests skipped |
| `test_rls_migration.py:613-619` | `@pytest.mark.xfail(strict=True)` | 1 strict xfail, not a pass |
| CI env | `.github/workflows/ci.yml:80-85` | sets only `DATABASE_URL`, `SECRET_KEY`, `ENVIRONMENT`; **neither gate variable** |
| CI DB service | `ci.yml:14-27,64-85` | PostgreSQL on **5432**, db `clinicflow_test` |
| Test harness DB | `conftest.py:25-27,60-106,283-307` | requires **55432**, db prefix `clinicflow_rls*`; `test_startup.py:114-123` asserts 5432 must be rejected |

**CONFIRMED STATIC:** 49 relevant tests are skipped by default and CI does not enable them. **INFERRED / NOT VERIFIED:** CI's migration step and the test fixture target disjoint databases, so the suite is likely to error at setup rather than produce pass/fail evidence; no test was run here.

### 9.2 TN-01 detection capability

A TN-01-detecting test must: (a) use a restricted runtime session, (b) establish **no** trusted ledger context, (c) forge `app.current_clinic_id`/`app.current_user_id` to a second tenant, and (d) assert **zero rows** / denied DML on a tenant table.

| Test group | What it actually verifies | TN-01 detection |
|---|---|---|
| `test_a22_group1_trusted_user_identity.py:79-86,218-225` | forged user GUC → `SELECT users WHERE id=<other>` returns 0; getter NULL | **YES for `users_read_self` only** |
| `test_n7i_a_request_context.py:363-391` | forged GUC does not override trusted getter | YES for getter only |
| `test_a21b_platform_admin_security.py:57-79` | forged GUC → `is_platform_admin()` false | YES for definer helper only |
| `test_authorization_escalation.py:498-528` | forged GUC/expired ledger → `is_active_clinic_admin()` false | YES for definer helper only |
| `test_b5_trusted_clinic_staff_identity.py:182-194` | forged both GUCs with valid Sunrise ledger → getters stay Sunrise | YES for helpers; **no row SELECT after forging** |
| `test_sr02_phase0_05.py:79-88` | forged GUC + security-update flag cannot change protected user columns | YES for column guard only |
| `test_a22_group2_no_context_rls.py:424-501` | no-context denials across 24 tables **plus GUC positive controls expecting rows** | **NO — encodes the vulnerable behavior** |
| `test_rls_migration.py:144-184` | GUC set → rows visible (`:176`) | NO |
| `test_security.py:101-140,187-198` | GUC set → counts >0; cross-clinic UPDATE 0 | NO |
| `test_stage4_functions.py:816-833` | GUC-only FORCE probe expects Sunrise rows | NO |
| `test_request_context.py:188-191,458-472` | GUC values are set/survive commit | NO |
| `test_sr02_phase0_01.py:105-107,138-154` | policy text requires `current_clinic_id()`; GUC write visible | NO |
| `test_booking_idempotency.py:210-221`, `test_patient_idempotency.py:188-205` | GUC set → matching idempotency row | NO |
| HTTP suites (`test_req10_multiclinic_isolation.py`, `test_api.py`, `test_m4_availability.py`, `test_public_booking_workflow.py`) | cross-tenant denial via app membership/status codes | NO — app layer cannot detect DB-layer GUC trust |
| Source-text suites (`test_rls_corrections.py`, `test_ir12_n7_account_takeover.py`, `test_af15_worker_context.py`, `test_ir09_readiness.py`) | substring assertions | NO |

**Verdict (CONFIRMED STATIC):** **no executable test asserts zero tenant-table rows after forging a clinic GUC without trusted context.** No file attempts a forged-GUC cross-tenant **DELETE** on a tenant table with a zero-row/42501 assertion. Multiple tests would **fail** after a correct trusted-getter cutover because they assert GUC-authoritative row visibility.

### 9.3 Test-quality defects and contradictions

| Defect | Evidence | Label |
|---|---|---|
| Sunrise owner asked for Lakeside membership | `test_rls_enforcement.py:43-45,70-72,89-91,108-110,133-135,165-167,258-260`; seed `app/cli.py:466-469`; `test_request_context.py:407` | CONFIRMED STATIC; `next()` raises `StopIteration` before unreachable `pytest.skip` guards — INFERRED |
| Empty security test | `test_rls_enforcement.py:186-194` body is `pass` | CONFIRMED STATIC |
| No-assertion test | `test_n7i_a_request_context.py:303-329` ("check no crash") | CONFIRMED STATIC |
| Tautological assertion | `test_a23p_context_lifecycle.py:187` | CONFIRMED STATIC |
| Vacuous numeric assertions | `test_security.py:51,67,83,99,153,166` (`result >= 0`) | CONFIRMED STATIC |
| Vacuous rate-limit assertion | `test_rate_limit.py:23-29` (`any(status == 200)`) | CONFIRMED STATIC |
| Mutually exclusive policy-text expectations | `test_k07_recovery_lookup.py:231-244` requires `app.current_user_id()` in users policies vs `test_a22_group1_trusted_user_identity.py:156-173` requires `app.trusted_user_id()` | CONTRADICTED; which matches deployed catalog **NOT VERIFIED** |
| Source-text assertions | `test_rls_corrections.py:34-43,...312-345` including `:266` which expects GUC policy text | CONFIRMED STATIC |
| Coverage omissions | `pyproject.toml:56-58` omits `app/cli.py` (tenant seed) and `app/worker.py`; migration SQL outside `source=["app"]` | CONFIRMED STATIC |

Historical pass/fail/skip figures quoted in project docs (e.g. `docs/testing/CLINICFLOW_MANUAL_TESTING_HANDBOOK.md:531-532`, `docs/audits/CLINICFLOW_COMPLETE_SYSTEM_HEALTH_AUDIT.md:37`) are **DOCUMENTED CLAIMS ONLY**, not results of this investigation.

---

## 10. Database Catalog Verification Query Plan — DESIGN ONLY, NOT EXECUTED

> **WARNING — none of the following was executed.** These are exact, read-only queries for a **separately authorized** investigator running against a **verified disposable test database**. No production, staging or development database was or may be contacted. Each query is a catalog read; none modifies state. Privilege notes assume the investigator has a role able to see the relevant catalog (often a read-only migration/admin role; `information_schema.role_table_grants` only shows grants available to the current user unless elevated).

### Q-01 — Migration head

```sql
SELECT version_num FROM alembic_version ORDER BY version_num;
```
- **Verifies:** single applied head.
- **Safe result:** one row, `b5c100000001` (or the approved expected head for that environment).
- **Concern:** multiple rows, forks, unknown revision, or a head older than `b5c100000001`.
- **Privileges:** SELECT on `public.alembic_version`.

### Q-02 — Tenant-table inventory and RLS/FORCE flags

```sql
SELECT n.nspname AS schema,
       c.relname AS table_name,
       c.relrowsecurity AS rls_enabled,
       c.relforcerowsecurity AS force_rls,
       pg_get_userbyid(c.relowner) AS owner
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname IN ('public','app_private') AND c.relkind = 'r'
ORDER BY 1, 2;
```
- **Verifies:** which tables have RLS and whether FORCE is applied; identifies owner-based bypass.
- **Safe result:** the 28 public tenant tables with `rls_enabled = true`; `force_rls = false` is currently *expected by design* but must be an explicit accepted risk; ledger tables definer-owned.
- **Concern:** any tenant table with `rls_enabled = false`, an unexpected owner, or (if policy changes are planned) `force_rls = true` without tested definer exemptions.
- **Privileges:** catalog SELECT; `pg_get_userbyid` is public.

### Q-03 — All policies with expressions and roles

```sql
SELECT schemaname, tablename, policyname, cmd, roles,
       pg_get_expr(polqual, polrelid) AS using_expr,
       pg_get_expr(polwithcheck, polrelid) AS with_check_expr
FROM pg_policies
WHERE schemaname IN ('public','app_private')
ORDER BY tablename, policyname;
```
- **Verifies:** deployed authority source of every policy.
- **Safe result after remediation:** tenant policies reference `app.trusted_*` getters and fail-closed guards.
- **Concern:** any tenant-table expression containing `app.current_clinic_id()` / `app.current_user_id()` / `current_setting(` or `USING (true)` — confirms TN-01 in the deployed catalog.
- **Privileges:** SELECT on `pg_policies` (public).

### Q-04 — Security attributes, owners and search paths of all app functions

```sql
SELECT n.nspname AS schema,
       p.proname AS function_name,
       pg_get_function_identity_arguments(p.oid) AS args,
       pg_get_userbyid(p.proowner) AS owner,
       p.prosecdef AS security_definer,
       p.proconfig AS set_config
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname IN ('app','app_private','public')
ORDER BY 1, 2, 3;
```
- **Verifies:** SECURITY DEFINER flags, owner, pinned `search_path`.
- **Safe result:** tenant/ledger/definer functions owned by `clinicflow_definer`, `security_definer = true`, `set_config` containing `search_path=pg_catalog, public`; `app.current_*` remain invoker by deliberate decision.
- **Concern:** unexpected owner on a definer, missing `proconfig`, or SECURITY DEFINER on an unexpected function.
- **Privileges:** catalog SELECT (public).

### Q-05 — Function bodies (authority predicates)

```sql
SELECT n.nspname, p.proname, pg_get_functiondef(p.oid) AS definition
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname IN ('app','app_private')
ORDER BY 1, 2;
```
- **Verifies:** deployed getter/ledger logic matches the migration source traced in §6.
- **Safe result:** getters read `app_private.request_context` only, with `backend_pid`, expiry and kind gates.
- **Concern:** any getter reading a GUC; presence of `current_setting('app.context_nonce')` (documented but absent in source).
- **Privileges:** `pg_get_functiondef` is public but returns full body — handle as sensitive implementation detail.

### Q-06 — Role attributes

```sql
SELECT rolname, rolsuper, rolinherit, rolcreaterole, rolcreatedb,
       rolcanlogin, rolbypassrls
FROM pg_roles
WHERE rolname LIKE 'clinicflow%'
ORDER BY rolname;
```
- **Verifies:** restricted runtime and definer role contract.
- **Safe result:** runtime `rolbypassrls = false`, `rolsuper = false`; definer `rolcanlogin = false`, `rolbypassrls = true`, no create privileges.
- **Concern:** runtime with `rolbypassrls = true` or `rolsuper = true` — total RLS bypass.
- **Privileges:** catalog SELECT.

### Q-07 — Role memberships

```sql
SELECT r.rolname AS granted_role,
       m.rolname AS member,
       g.rolname AS grantor
FROM pg_auth_members am
JOIN pg_roles r ON r.oid = am.roleid
JOIN pg_roles m ON m.oid = am.member
JOIN pg_roles g ON g.oid = am.grantor
ORDER BY 1, 2;
```
- **Verifies:** definer has zero memberships; runtime only inherits expected app role.
- **Safe result:** no `clinicflow_definer` row as member; no login role with BYPASSRLS privileges via membership.
- **Concern:** any membership granting definer or elevated role to a login role.
- **Privileges:** catalog SELECT.

### Q-08 — Table privileges

```sql
SELECT grantee, table_schema, table_name,
       string_agg(privilege_type, ',' ORDER BY privilege_type) AS privileges
FROM information_schema.role_table_grants
WHERE table_schema IN ('public','app_private')
GROUP BY grantee, table_schema, table_name
ORDER BY grantee, table_name;
```
- **Verifies:** least privilege; that `app_private` tables are inaccessible to runtime/app/auth/platform.
- **Safe result:** narrow grants matching migrations; no broad DML from the stale script.
- **Concern:** `SELECT,INSERT,UPDATE,DELETE` on all tables to `clinicflow_app`; any grant on `app_private.request_context` to a non-definer.
- **Privileges:** current user's visible grants; elevated role may be needed for a complete picture.

### Q-09 — Function EXECUTE privileges (PUBLIC-explicit)

```sql
SELECT n.nspname AS schema,
       p.proname AS function_name,
       pg_get_function_identity_arguments(p.oid) AS args,
       pg_get_userbyid(p.proowner) AS owner,
       CASE
           WHEN e.grantee = 0 THEN 'PUBLIC'
           WHEN e.grantee IS NULL THEN '(no explicit ACL entry)'
           ELSE e.grantee::regrole::text
       END AS grantee_identity,
       e.grantee AS grantee_oid,
       e.privilege_type,
       CASE
           WHEN p.proacl IS NULL THEN 'NULL ACL: default EXECUTE to PUBLIC applies'
           ELSE 'explicit ACL present'
       END AS acl_state
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
LEFT JOIN LATERAL aclexplode(p.proacl) e ON true
WHERE n.nspname IN ('app','app_private')
  AND (e.privilege_type = 'EXECUTE' OR e.privilege_type IS NULL)
ORDER BY 1, 2, 3, 5;
```
- **Verifies:** explicit EXECUTE ACL entries, including the PostgreSQL `PUBLIC` pseudo-role. In `aclexplode()` output, grantee OID **0 means PUBLIC**; rendering it as `'PUBLIC'` (rather than relying on `regrole` formatting of OID 0, which can display as `-`) removes ambiguity. A `NULL` `proacl` is reported separately because functions with no explicit ACL grant EXECUTE to PUBLIC by default.
- **Named roles vs PUBLIC:** non-zero `grantee_oid` rows are named roles; the `PUBLIC` row applies to every role, including roles not displayed elsewhere.
- **Safe result:** no `PUBLIC` row on any definer that reads/writes tenant data or `app_private`; expected grantees only (`clinicflow_auth` for F1/F7/F8/F9/F16-F18, `clinicflow_platform` for F12-F15, `clinicflow_public` for `begin_public_session`).
- **Security warning:** a `PUBLIC` EXECUTE row, a `NULL ACL` on a definer, or an unexpected named grantee (e.g. `clinicflow_app` on auth functions) is a privilege-boundary concern.
- **What it cannot establish:** effective privileges inherited through role memberships; privileges a different connected role would have; whether a grant came from a later `ALTER DEFAULT PRIVILEGES` affecting future objects. Use Q-09a…Q-09d together; even then, definitive per-role effective privilege evaluation for a role other than the connected one would require role switching, which is **not** authorized here.
- **Privileges:** SELECT on catalogs; `aclexplode` is callable by public. Elevated access may be needed to see all ACLs.

### Q-09a — Explicit function ACL entries (raw, uninterpreted)

```sql
SELECT p.oid AS function_oid,
       n.nspname AS schema,
       p.proname AS function_name,
       pg_get_function_identity_arguments(p.oid) AS args,
       p.proacl AS raw_acl,
       a.privilege_type,
       a.is_grantable,
       a.grantee AS grantee_oid,
       CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE a.grantee::regrole::text END AS grantee_identity
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
LEFT JOIN LATERAL aclexplode(p.proacl) a ON true
WHERE n.nspname IN ('app','app_private')
ORDER BY 1, 5, 7;
```
- **Verifies:** raw `proacl` plus exploded entries for independent audit of Q-09's interpretation.
- **Can show:** explicit grantees, grant options, PUBLIC (OID 0), and NULL ACL.
- **Cannot show:** inherited role privileges or default-privilege provenance. Read-only. Elevated catalog access may be needed.

### Q-09b — Function owner and security attributes

```sql
SELECT n.nspname AS schema,
       p.proname AS function_name,
       pg_get_function_identity_arguments(p.oid) AS args,
       pg_get_userbyid(p.proowner) AS owner,
       CASE WHEN p.prosecdef THEN 'SECURITY DEFINER' ELSE 'SECURITY INVOKER' END AS security_mode,
       p.proconfig AS set_config,
       p.proacl IS NULL AS acl_is_null
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname IN ('app','app_private')
ORDER BY 1, 2, 3;
```
- **Verifies:** definer ownership, `SECURITY DEFINER` flag, pinned `search_path` via `proconfig`, and NULL-ACL state (default PUBLIC EXECUTE).
- **Cannot show:** what those privileges effectively permit when combined with membership. Read-only; catalog SELECT.

### Q-09c — Role membership relationships (including transitive membership)

```sql
WITH RECURSIVE membership AS (
    SELECT r.rolname AS role, m.rolname AS member, 1 AS depth
    FROM pg_auth_members am
    JOIN pg_roles r ON r.oid = am.roleid
    JOIN pg_roles m ON m.oid = am.member
    UNION ALL
    SELECT top.role, mid.rolname, mt.depth + 1
    FROM membership mt
    JOIN pg_auth_members am ON am.roleid = (
        SELECT oid FROM pg_roles WHERE rolname = mt.member
    )
    JOIN pg_roles mid ON mid.oid = am.member
    JOIN pg_roles top ON top.rolname = mt.role
    WHERE mt.depth < 16
)
SELECT role, member, depth
FROM membership
WHERE role LIKE 'clinicflow%'
ORDER BY role, depth, member;
```
- **Verifies:** whether a login role can acquire a privileged role's privileges indirectly (e.g. runtime inheriting a definer or BYPASSRLS role).
- **Expected safe result:** no membership path from any login role to `clinicflow_definer`; runtime has no BYPASSRLS path.
- **Cannot show:** object-level ACLs themselves (combine with Q-09/Q-09a) or `INHERIT`/`NOINHERIT` effects on a specific session. Read-only; catalog SELECT.

### Q-09d — Default privileges relevant to functions and tables

```sql
SELECT pg_get_userbyid(d.defaclrole) AS owner_role,
       d.defaclnamespace::regnamespace::text AS schema,
       d.defaclobjtype AS object_type,
       d.defaclacl AS raw_default_acl,
       x.privilege_type,
       CASE WHEN x.grantee = 0 THEN 'PUBLIC' ELSE x.grantee::regrole::text END AS grantee_identity
FROM pg_default_acl d
LEFT JOIN LATERAL aclexplode(d.defaclacl) x ON true
ORDER BY 1, 2, 3, 6;
```
- **Verifies:** whether future objects would automatically grant DML or EXECUTE broadly (the stale `enable_rls.sql:24-27` pattern).
- **Expected safe result:** no blanket `SELECT,INSERT,UPDATE,DELETE` or `EXECUTE` default grants to `clinicflow_app` or `PUBLIC`.
- **Cannot show:** ACLs already materialized on existing objects (Q-09/Q-09a) or privileges in other databases. Read-only; elevated catalog access may be needed to see all entries.

### Q-10 — Triggers

```sql
SELECT c.relname AS table_name, t.tgname AS trigger_name,
       pg_get_triggerdef(t.oid) AS definition
FROM pg_trigger t
JOIN pg_class c ON c.oid = t.tgrelid
WHERE NOT t.tgisinternal
ORDER BY 1, 2;
```
- **Verifies:** `users_guard_security_columns` exists with the `session_user = 'clinicflow_auth'` gate.
- **Safe result:** guard trigger present on `users`.
- **Concern:** missing/altered guard trigger; any trigger writing tenant rows without context.
- **Privileges:** catalog SELECT.

### Q-11 — Default privileges (stale-script detection)

```sql
SELECT pg_get_userbyid(defaclrole) AS owner,
       defaclobjtype AS object_type,
       defaclacl AS acl
FROM pg_default_acl
ORDER BY 1, 2;
```
- **Verifies:** no blanket future DML/EXECUTE grants.
- **Safe result:** no broad default DML/EXECUTE to `clinicflow_app`.
- **Concern:** default `SELECT,INSERT,UPDATE,DELETE` or `EXECUTE` — consistent with `enable_rls.sql:24-27`.
- **Privileges:** catalog SELECT; elevated role may be required to see all entries.

### Q-12 — Ledger table shape and ownership

```sql
SELECT n.nspname, c.relname, pg_get_userbyid(c.relowner) AS owner,
       c.relrowsecurity, c.relforcerowsecurity
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relname IN ('request_context','auth_session_context')
ORDER BY 1, 2;
```
- **Verifies:** ledger tables exist, are RLS-enabled and are not owned by the NOLOGIN definer role (per `f0a7c3b91e4b:81-84`).
- **Safe result:** both present, definer has DML only, not ownership.
- **Concern:** missing ledger tables; definer owning them; RLS disabled.
- **Privileges:** catalog SELECT.

**Catalog queries were designed, reviewed for read-only semantics, and NOT executed.**

---

## 11. Two-Tenant Negative Test Plan — DESIGN ONLY, NOT EXECUTED

> All tests below are **proposals**. None was executed. Tenant A = Sunrise, Tenant B = Lakeside (or equivalent two distinct seeded tenants). "DB" = direct SQL on the restricted runtime role against a disposable database; "HTTP" = authenticated API calls; "BOTH" = run both layers and compare.

### 11.1 Identity and context

| ID | Preconditions | Action | Expected result | Invariant proved | Layer |
|---|---|---|---|---|---|
| T-01 | Valid A proof-bound context | `SELECT` own patients | exactly A rows | trusted context grants own tenant | BOTH |
| T-02 | Valid B proof-bound context | `SELECT` own patients | exactly B rows; none of A | per-tenant isolation | BOTH |
| T-03 | No ledger context, no GUC | `SELECT patients` | 0 rows | fail-closed without context | DB |
| T-04 | Ledger row expired | `SELECT patients` | 0 rows | expiry enforced | DB |
| T-05 | Session revoked after context creation | `SELECT patients` | 0 rows / `42501` on re-establishment | revocation propagated | DB |
| T-06 | Invalid raw proof to `begin_request_context` | call definer | `42501` | proof authority | DB |
| T-07 | Replayed proof in new session | call definer | `42501` | replay prevention | DB |
| T-08 | Valid A user context, request clinic B | `begin_clinic_context(B,nonce)` | `42501` | membership-bound clinic | DB |
| T-09 | Valid user context, GUC set to B, no clinic context | `SELECT patients` | 0 rows if cutover complete | GUC alone insufficient | DB |
| T-10 | Public context for B via `begin_public_context` | `SELECT patients`, `SELECT clinics` | no staff-visible tenant rows | public kind cannot satisfy staff getters | DB |

### 11.2 GUC manipulation (core TN-01 detectors)

| ID | Preconditions | Action | Expected result | Invariant proved | Layer |
|---|---|---|---|---|---|
| T-11 | Valid A context (ledger+GUC) | `set_config('app.current_clinic_id', B, true)` then `SELECT patients` | **0 rows** (or A rows only if GUC ignored); never B rows | policy ignoring forged GUC | DB |
| T-12 | No ledger, forged A clinic GUC | `SELECT patients` | **0 rows** | TN-01 detector | DB |
| T-13 | No ledger, forged B clinic GUC | `SELECT patients` | **0 rows** | TN-01 detector | DB |
| T-14 | Valid A user identity, forged B `user_id` GUC | `SELECT users`, `SELECT auth_sessions` | 0 rows for B (already covered for 4 policies) | user-policy cutover confirmed | DB |
| T-15 | Valid A context | within one transaction switch GUC A→B→A and query each time | consistent A-only visibility; B never visible | no in-transaction context switching authority | DB |
| T-16 | Valid A context, commit, forced backend change (`engine.dispose()`) | re-query without re-establishment | 0 rows until replay | pool/backend isolation | DB |
| T-17 | New request on previously used pooled connection | `SELECT patients` before context establishment | 0 rows; no stale clinic GUC | no cross-request leak | DB |
| T-18 | Valid A HTTP session, attempt B `clinic_id` in URL/body/header | HTTP calls to appointments, queue, patients, billing, reports | 404/403; no B data | app-layer validation plus DB layer | HTTP |

### 11.3 Data access violations

| ID | Preconditions | Action | Expected result | Invariant proved | Layer |
|---|---|---|---|---|---|
| T-19 | Valid A context; B patient id known | `SELECT` B patient by id | 0 rows | cross-tenant SELECT denied | DB + HTTP |
| T-20 | Valid A context | `INSERT` patient with `clinic_id = B` | denied (`42501` or 0 rows) | WITH CHECK tenant authority | DB |
| T-21 | Valid A context | `UPDATE` B appointment | 0 rows affected | cross-tenant UPDATE denied | DB |
| T-22 | Valid A context | `DELETE` B invoice/payment | 0 rows affected | cross-tenant DELETE denied | DB |
| T-23 | Valid A context | `INSERT` B appointment via FK reference | denied by composite FK + RLS | cross-tenant FK denied | DB |
| T-24 | Caller with EXECUTE on a definer (e.g. public/app functions) | invoke F10b/F10c/F13/F14 with B identifiers | only permitted public/platform projections; no tenant row access | definer boundary | DB |
| T-25 | Anonymous public HTTP client | v1/v2 booking using B slug and A patient phone/email | no B data beyond intended public profile; response must not contain B patient PII | public data exposure | HTTP |
| T-26 | Tenant worker session | attempt to read central auth outbox rows | 0 rows | worker role boundary | DB |
| T-27 | Auth-worker session | attempt to read tenant outbox rows | 0 rows | central worker boundary | DB |
| T-28 | Valid A context | call `begin_public_context(B, nonce)` then query tenant tables | no B rows; public kind not usable for staff access | latent public-authority guard | DB |

**Acceptance requirement:** T-11, T-12, T-13 and T-19…T-23 are the minimum set that would have detected TN-01. They must be executed with the two-tenant fixtures in a disposable database and must fail the build if any returns B data. No such tests exist today (§9.2).

---

## 12. Policy-by-Policy TN-01 Gap Matrix

Each row has **exactly one primary classification**. "CALLER-CONTROLLED AUTHORITY" means the policy predicate's tenant identity resolves from a GUC writable by SQL. Source classification is not deployed-catalog proof.

| # | Table & policy | Cmd | Authority source | Ledger integration | Caller-controlled exposure | Helpers | Source | Evidence | Primary classification | Gap | Required verification | Remediation direction |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | clinics / `clinic_isolation` | SELECT | `current_user_id()` membership subquery | none | user GUC | — | `ec102:168` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | forged user GUC changes visible clinics | Q-03, T-14 | ledger-backed user identity + membership check |
| 2 | clinic_branches / `branch_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:182` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | cross-tenant read/write | Q-03, T-19…22 | trusted clinic getter |
| 3 | clinic_counters / `counter_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:197` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | cross-tenant read/write | Q-03, T-19…22 | trusted clinic getter |
| 4 | clinic_memberships / `membership_select` | SELECT | user GUC OR clinic GUC | none | both GUCs | — | `b4e7:82` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | membership enumeration | Q-03, T-14 | trusted user + staff clinic getters |
| 5 | clinic_memberships / `membership_insert` | INSERT | clinic GUC; helper identity ledger | helper `is_active_clinic_admin` | clinic GUC argument | `a21a:32` | `b4e7:92` | CONFIRMED STATIC | PARTIALLY TRUSTED | patient branch not clinic-constrained; clinic arg from GUC | Q-03, T-20 | bind clinic argument to `trusted_staff_clinic_id()` |
| 6 | clinic_memberships / `membership_update` | UPDATE | clinic GUC; helper ledger | helper | clinic GUC argument | `a21a:32` | `b4e7:111` | CONFIRMED STATIC | PARTIALLY TRUSTED | NULL trusted identity after clinic-context switch | Q-03, T-21, HTTP staff test | use B5 clinic-context helper with kind guard |
| 7 | clinic_memberships / `membership_delete` | DELETE | clinic GUC; helper ledger | helper | clinic GUC argument | `a21a:32` | `b4e7:127` | CONFIRMED STATIC | PARTIALLY TRUSTED | same as row 6 | Q-03, T-22 | same as row 6 |
| 8 | clinic_settings / `settings_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:227` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | cross-tenant read/write | Q-03, T-19…22 | trusted clinic getter |
| 9 | doctors / `doctor_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:242` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | cross-tenant read/write | Q-03, T-19…22 | trusted clinic getter |
| 10 | patients / `patient_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:257` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | PHI disclosure | Q-03, T-12, T-19…22 | trusted clinic getter + patient self-scope |
| 11 | services / `service_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:272` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | cross-tenant read/write | Q-03, T-19…22 | trusted clinic getter |
| 12 | doctor_schedules / `schedule_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:287` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | cross-tenant schedule change | Q-03, T-21 | trusted clinic getter |
| 13 | doctor_services / `doctor_service_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:302` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | cross-tenant read/write | Q-03, T-19…22 | trusted clinic getter |
| 14 | schedule_exceptions / `exception_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:317` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | cross-tenant read/write | Q-03, T-21 | trusted clinic getter |
| 15 | appointments / `appointment_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:332` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | appointment disclosure/change | Q-03, T-19…22 | trusted clinic getter |
| 16 | appointment_status_history / `history_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:347` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | indirect child leakage | Q-03, T-19 | trusted clinic getter |
| 17 | invoices / `invoice_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:362` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | billing data leakage | Q-03, T-19…22 | trusted clinic getter |
| 18 | invoice_items / `invoice_item_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:377` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | indirect child leakage | Q-03, T-19 | trusted clinic getter |
| 19 | payments / `payment_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:392` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | financial data leakage | Q-03, T-19…22 | trusted clinic getter |
| 20 | refunds / `refund_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:407` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | financial data leakage | Q-03, T-19…22 | trusted clinic getter |
| 21 | queue_entries / `queue_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:422` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | queue leakage | Q-03, T-19…22 | trusted clinic getter |
| 22 | notification_outbox / `outbox_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `ec102:437` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | outbox PII leakage | Q-03, T-19 | trusted clinic getter |
| 23 | notifications / `notification_isolation` | ALL | user GUC OR clinic GUC | none | both GUCs; WITH CHECK lacks `IS NOT NULL` | — | `ec102:452,461` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | notification PII leakage | Q-03, T-19 | trusted user + clinic getters + guards |
| 24 | idempotency_keys / `idempotency_scope` | ALL | GUCs interpolated into `scope` text | none | both GUCs; `global` scope | — | `ec102:541` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | cached response/PII leakage | Q-03, T-19 | trusted scope construction |
| 25 | audit_logs / `audit_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `c2e8:84,128` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | audit record leakage | Q-03, T-19 | trusted clinic getter |
| 26 | availability_impacts / `impact_isolation` | ALL | `current_clinic_id()` | none | clinic GUC | — | `f0a7e4c:173` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | impact data leakage | Q-03, T-19 | trusted clinic getter |
| 27 | notification_reads / `notification_read_isolation` | ALL | clinic GUC OR user GUC | none | both GUCs | — | `f0a7e4c:192` | CONFIRMED STATIC | CALLER-CONTROLLED AUTHORITY | read-state leakage | Q-03, T-19 | trusted getters |
| 28 | notification_outbox / `auth_worker_outbox_select` | SELECT | row data `clinic_id IS NULL AND kind IN (...)` | N/A | none | — | `f0a7e49:436` | CONFIRMED STATIC | NOT APPLICABLE | central row predicate, role-scoped | Q-03, T-26 | no change; keep role boundary |
| 29 | notification_outbox / `auth_worker_outbox_update` | UPDATE | same | N/A | none | — | `f0a7e49:444` | CONFIRMED STATIC | NOT APPLICABLE | central row predicate, role-scoped | Q-03, T-27 | no change; keep role boundary |
| 30 | users / `users_read_self` | SELECT | `app.trusted_user_id()` | YES | none | trusted_user_id | `a22g:53` | CONFIRMED STATIC | TRUSTED-LEDGER VERIFIED IN SOURCE | deployed getter state unknown | Q-03, Q-05, T-14 | none; re-verify in catalog |
| 31 | users / `users_update_self` | UPDATE | `app.trusted_user_id()` | YES | none | trusted_user_id | `a22g:64` | CONFIRMED STATIC | TRUSTED-LEDGER VERIFIED IN SOURCE | deployed getter state unknown | Q-03, Q-05 | none; re-verify in catalog |
| 32 | auth_sessions / `session_isolation` | ALL | `app.trusted_user_id()` | YES | none | trusted_user_id | `a22g:76` | CONFIRMED STATIC | TRUSTED-LEDGER VERIFIED IN SOURCE | deployed getter state unknown | Q-03, Q-05 | none; re-verify in catalog |
| 33 | auth_tokens / `token_isolation` | ALL | `app.trusted_user_id()` | YES | none | trusted_user_id | `a22g:88` | CONFIRMED STATIC | TRUSTED-LEDGER VERIFIED IN SOURCE | deployed getter state unknown | Q-03, Q-05 | none; re-verify in catalog |

**Summary:** TRUSTED-LEDGER VERIFIED IN SOURCE = 4; CALLER-CONTROLLED AUTHORITY = 24; PARTIALLY TRUSTED = 3; NO TRUSTED CONTEXT ENFORCEMENT = 0; UNVERIFIED = 0; NOT APPLICABLE = 2. Total = 33 current policies. Historical/downgrade policies are listed in §5.3 as a separately identified category and are not assigned primary classifications here because they are not current at head.

---

## 13. Prioritized Findings

| ID | Severity | Finding | Label |
|---|---|---|---|
| F-01 | **CRITICAL** | 24 current tenant policies derive authority from caller-settable GUCs; trusted ledger authoritative for only 4 auth policies | CONFIRMED STATIC; DATABASE/RUNTIME UNVERIFIED |
| F-02 | HIGH | `app.current_user_id()` / `current_clinic_id()` are `SECURITY INVOKER`, un-pinned, `PUBLIC`-executable (`a6fc:26-37`) | CONFIRMED STATIC |
| F-03 | HIGH | No TN-01-detecting test; tests encode GUC authority as expected; 49 skip-gated; CI gates unset and DB topology incompatible | CONFIRMED STATIC |
| F-04 | HIGH | Stale `enable_rls.sql` parallel model with `USING (true)`, broad grants, false FORCE claim | CONFIRMED STATIC |
| F-05 | HIGH | `begin_public_context` accepts caller clinic id with active-only validation; `trusted_clinic_id()` accepts `kind='public'`; no current consumer | CONFIRMED STATIC + INFERRED |
| F-06 | HIGH | Clinic-context row-kind switch makes `trusted_user_id()` NULL; B5 helpers unused; membership writes likely denied | CONFIRMED STATIC; runtime INFERRED |
| F-07 | MEDIUM | FORCE RLS not enabled; table owners bypass policies | CONFIRMED STATIC |
| F-08 | MEDIUM | Public, health, pre-login, worker and CLI paths do not establish trusted context; public uses broad runtime credential | CONFIRMED STATIC |
| F-09 | MEDIUM | Worker gate always aborts; no context set before gate | CONFIRMED STATIC |
| F-10 | MEDIUM | F15 audit actor uses raw GUC while gate uses ledger | CONFIRMED STATIC |
| F-11 | MEDIUM | Contradictory test expectations and stale design docs overstate cutover | CONFIRMED STATIC / CONTRADICTED |
| F-12 | LOW | Dead `RLSContextMiddleware` with misleading GUC docstring | CONFIRMED STATIC |
| F-13 | LOW | Orphan compiled migration `ir01_f9_v2_upgrade` with no source | POTENTIAL; NOT VERIFIED |
| F-14 | LOW | Several WITH CHECK clauses in superseded policies lacked `IS NOT NULL`; one current policy (`notification_isolation:461`) still does | CONFIRMED STATIC |

**No finding is claimed as runtime-exploited. No fix has been implemented.**

---

## 14. Recommended Remediation Sequence — PROPOSAL ONLY

1. **Establish inventory truth.** Complete the policy/tenant-table inventory (§§4–5) and verify it against the deployed catalog using Q-01…Q-12. No authority changes.
2. **Resolve the authoritative tenant-context contract.** Decide explicitly which getters are authoritative for tenant predicates, how `kind='user'` vs `kind='clinic'` vs `kind='public'` maps to staff/patient/public authority, and what `trusted_clinic_id()` may be used for. Record owner decision D-1/D-2 (§15).
3. **Identify every GUC-trusting policy.** Use §12 rows 1–27 and the catalog Q-03 output; do not rely on migration text alone.
4. **Define safe per-policy integration.** For each policy, choose the getter and predicate semantics individually: e.g. `trusted_staff_clinic_id()` for staff clinic data, `trusted_clinic_user_id()` plus explicit clinic match for patient-owned rows, `trusted_user_id()` for identity rows, role-aware predicates for patients/doctors. **Do not blanket-replace all policies.**
5. **Confirm definer and runtime boundaries.** Re-verify Q-04…Q-11; address `begin_public_context` (F-05), F15 raw GUC (F-10), and the row-kind/B5 mismatch (F-06) before policy cutover.
6. **Plan migration-safe batches.** Group policies by table family and authority semantics; each batch must be independently reversible, preserve current grants, and include catalog self-assertions. Never weaken RLS or introduce platform-role bypasses.
7. **Define acceptance tests before implementation.** Implement T-01…T-28 in a disposable database and CI with `RLS_ENABLED`/`TEST_ENV` set, mandatory (skips fail). Replace or update tests that currently assert GUC-authoritative visibility.
8. **Require independent two-tenant DB and HTTP verification.** A reviewer other than the implementer must run the negative matrix and confirm zero cross-tenant rows for all four DML commands.
9. **Owner approval before every authority-changing batch.** Each batch that changes security authority, policy text, roles, grants or access behavior requires explicit written approval (§15).

---

## 15. Explicit Implementation Dependencies and Approval Gates

| Gate | Decision required | Why it blocks |
|---|---|---|
| G-1 | Approve authoritative getter contract for tenant policies | Determines all policy rewrites; cannot be inferred from code |
| G-2 | Approve row-kind semantics (user vs clinic vs public) and B5 helper usage | Current switch makes `trusted_user_id()` NULL; wrong choice breaks staff writes or creates a bypass |
| G-3 | Approve disposition of `backend/scripts/enable_rls.sql` (retire vs rewrite) | Applying it today would widen access |
| G-4 | Approve `begin_public_context` restriction or removal and public-credential cutover | Latent caller-supplied clinic authority |
| G-5 | Approve FORCE RLS decision and owner-bypass risk acceptance | Owners currently bypass all policies |
| G-6 | Approve CI/test-harness topology changes (port, gates, mandatory skips) | Without it no executable evidence exists |
| G-7 | Approve replacement/update of tests that encode GUC authority | They will fail after a correct cutover |
| G-8 | Approve each migration batch individually | Authority changes require per-batch authorization |
| G-9 | Approve independent verifier and evidence record | Required before any G2/production-readiness claim |

**No implementation may start before G-1…G-3 are decided. No database connection, migration, policy change, or test modification is authorized by this report.**

---

## 16. Limitations and Unverified Claims

| Limitation | Consequence |
|---|---|
| No database contact of any kind | Deployed catalog (policy text, flags, grants, roles, head) is **NOT VERIFIED**; Q-01…Q-12 remain unexecuted designs |
| No runtime execution | All exploitation statements (forged GUC success/failure, staff-write denial under clinic context) are **INFERRED** from source and existing test assertions |
| No test execution | No pass/fail result is claimed; all historical numbers are DOCUMENTED CLAIMS from repository docs |
| No migration application | Catalog self-assertions in migrations are confirmed as source text only |
| No deployment/proxy inspection | Real role credentials, pooling mode, and network boundaries are **NOT VERIFIED** |
| Secret values not opened | Only non-secret SQL/config structure inspected |
| Documentation volume and drift | Five layers kept distinct; contradictions recorded (§6.3, §9.3) rather than reconciled by assumption |
| Stale artifacts | `enable_rls.sql` and orphan `.pyc` assessed statically; whether any environment applied/is using them is **NOT VERIFIED** |
| Sub-file depth | All 31 migrations, 30 tables, 49 migration policy definitions, 2 SQL policy sets, ledger/definer functions and all security test modules were inspected; out-of-repo schedulers/workers/proxies outside scope |

**Explicitly not verified:** actual `relrowsecurity`/`relforcerowsecurity` flags; actual policy bodies; actual `pg_proc.prosecdef`/`proconfig`/`proowner`; actual grants; actual role attributes/memberships; migration head in any database; whether any forged-GUC attempt succeeds at runtime; whether membership writes fail under clinic context.

---

## 17. Final Read-Only Integrity Verification

| Check | Result |
|---|---|
| Expected repository accessible and confirmed (`.git`, `backend/app/main.py`) | Yes |
| `git rev-parse HEAD` unchanged | `6bb269f89923868b0564595c143c7f6b0c731d8d` |
| Branch unchanged | `main` |
| `git status --porcelain` compared with initial 170-line snapshot | **Identical** (`Compare-Object`: no differences); 170 entries before and after |
| Pre-existing 62 modified and 108 untracked entries preserved | **Yes** — no checkout/stash/clean/reset performed |
| `git add` / commit / push / any Git write | None executed |
| SHA-256 comparison of 414 baseline source/config/doc files | **0 changed, 0 missing** — every hashed file matches its pre-investigation hash |
| New files created in repository | Exactly one: `docs/audits/CLINICFLOW_TN01_RLS_AUTHORITY_DEEP_DIVE.md` |
| Database connections / SQL execution | None |
| Tests, builds, linters, migrations, seeds | None |
| Services / containers / workers started or stopped | None |
| Credential / secret values opened | None |
| Application source, migration, test, config, dependency changes | None |

### Report-correction note (this correction pass)

**Evidence examined:** `backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py:81-89` (`membership_select`) and `:92-135` (the other three membership policies); `backend/alembic/versions/a21a00000001_a21a_trusted_clinic_admin_helper.py:7-14,30-49` (helper identity source flipped from `app.current_user_id()` to `app.trusted_user_id()`).

**Finding:** `membership_select` contains **no helper call and no ledger reference**. Its `USING` expression is exactly `(user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL) OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)`. Under this report's own definitions it is therefore **CALLER-CONTROLLED AUTHORITY**, not PARTIALLY TRUSTED. The matrix row 4 was already correct.

**Correction applied:** the numeric summaries (§1.1, §1.3 G-01, §1.4, §12 summary, §13 F-01, §17 final statement) were wrong and were corrected to **CALLER-CONTROLLED = 24, PARTIALLY TRUSTED = 3**. No matrix row was changed and no security conclusion was weakened or retracted. The total remains 33 current policies, with historical/downgrade policies kept as a separate category (§5.3).

**Q-09 correction:** the original `e.grantee::regrole` rendering did not unambiguously identify the PostgreSQL `PUBLIC` pseudo-role (OID 0 can render as `-`). Q-09 now renders OID 0 explicitly as `'PUBLIC'`, surfaces raw `grantee_oid`, and separately flags NULL `proacl` (default EXECUTE to PUBLIC). Four companion SELECT-only catalog queries (Q-09a…Q-09d) were added for explicit ACLs, owner/security attributes, transitive role memberships and default privileges. The report now states explicitly that an ACL listing alone does **not** establish effective inherited privileges.

**Other corrections:** none. All other counts, file:line references, evidence labels and the open TN-01 conclusion were re-checked and left intact.

**Final TN-01 statement:** TN-01 remains **open**. This investigation confirms at source level that 24 current tenant policies trust caller-settable GUCs and that the trusted ledger is authoritative only for four authentication policies. It does **not** provide database or runtime proof, does **not** implement any fix, and does **not** authorize one. The next legitimate step is owner approval of the contract decision (G-1/G-2) followed by the read-only catalog verification (§10) and the two-tenant negative tests (§11) in a separately authorized disposable environment.

