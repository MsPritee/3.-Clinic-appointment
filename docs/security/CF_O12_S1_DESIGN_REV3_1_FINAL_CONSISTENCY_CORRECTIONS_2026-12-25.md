# CF-O12 S1-DESIGN Revision-3.1 — Final Documentation Consistency Corrections

**Task ID:** CF-O12-S1-DESIGN-REV3-2026-12-25  
**Date:** 2026-12-25  
**Mode:** Read-only source inspection + creation of one new documentation file only  
**Status:** TECHNICAL CORRECTION / REVIEW RECORD — NOT APPROVED, NOT IMPLEMENTED  
**Implementation authorization:** NOT GRANTED  
**Database rehearsal authorization:** NOT GRANTED (S2-REH remains NO-GO)  
**Gate closure:** NOT AUTHORIZED (O12/G1/G2 remain not closed)

---

## 0. Evidence classification legend (applies to every factual claim below)

- **VERIFIED SOURCE FACT** — directly established from inspected source/migration files.
- **HISTORICAL EVIDENCE** — established only by a previous recorded checkpoint/report text in the repository.
- **DERIVED ANALYSIS** — a conclusion derived from verified facts (arithmetic reconciliation), not directly read.
- **DESIGN PROPOSAL** — recommended future architecture/behavior; not implemented.
- **OWNER DECISION REQUIRED** — requires explicit owner approval before implementation.
- **UNKNOWN / NOT VERIFIED** — source or permitted evidence is insufficient; no assumption is made.
- **DEPLOYED STATE UNVERIFIED** — requires a database catalog or runtime environment, which this task does not access.

## 1. Document identity and status

- Target: `docs/security/CF_O12_S1_DESIGN_REV3_1_FINAL_CONSISTENCY_CORRECTIONS_2026-12-25.md`
- Purpose: independently reconcile the remaining inconsistencies between Revision-3 (`docs/security/CF_O12_S1_DESIGN_REV3_INDEPENDENT_REVIEW_CORRECTIONS_2026-12-25.md`) and the underlying source/migrations.
- This is a precision/evidence-quality task only. It does not modify Revision-3 or any previous document.

## 2. Scope and explicit exclusions

In scope: (A) policy-count/predicate classification reconciliation; (B) exact `app.begin_request_context(uuid,text,text)` transition semantics; (C) chronological public-role privilege history; (D) cleanup-function and rollback documentation.

Explicit exclusions: no DB/catalog connection, no runtime tests, no migrations/DB/roles/grants/policies/functions/config changes, no revision of Revision-3, no owner-approval creation, no gate closure.

## 3. Sources inspected (read-only)

Docs:
- `docs/security/CF_O12_S1_DESIGN_REV3_INDEPENDENT_REVIEW_CORRECTIONS_2026-12-25.md`
- `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md`
- `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md`
- `docs/security/CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md`
- `docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md` (policy dependency statements)
- `docs/security/CF_O12_LEGACY_CONTEXT_SECURITY_INVESTIGATION.md` (dependency cross-check note)

Code:
- `backend/app/api/deps.py`
- `backend/app/db/session.py`
- `backend/app/services/tenancy.py`
- `backend/app/core/security.py`

Migrations:
- `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`
- `backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py`
- `backend/alembic/versions/c2e8b47f1a63_sr02_phase0_01_audit_and_platform_cleanup.py`
- `backend/alembic/versions/f0a7c3b91e4c_m4_availability_operations.py`
- `backend/alembic/versions/f0a7c3b91e49_sr02_phase1_af14_central_auth_outbox.py`
- `backend/alembic/versions/a22g10000001_a22_group1_trusted_user_identity_policy_cutover.py`
- `backend/alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py`
- `backend/alembic/versions/f0a7c3b91e4b_sr02_phase1_stage4a_definer_contract_remediation.py` (search_path pinning of affected functions)
- `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py`
- `backend/alembic/versions/a23b00000001_a23b_caller_bound_context_cleanup.py`
- `backend/alembic/versions/a23p00000001_a23_trusted_context_lifecycle.py`
- `backend/alembic/versions/a23c00000001_a23c_retire_legacy_session_cleanup.py`
- `backend/alembic/versions/a1c0d1000001_a1_public_role_privilege_boundary.py`
- `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py` (public_clinic_profile/public_clinic_directory creation and grants)

Runtime/deployed catalog: **not accessed** (no DB connection).

---

## 4. A — Policy-count reconciliation

### 4.1 The two conflicting descriptions

Source descriptions found:

1. Stage-0 evidence report: "Policies depending on legacy getters **27 of 33**" and "Policies using trusted getters **4 of 33**" (33 total). (`docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md:99-103`)
2. G2 report reconciliation: "26 base tenant policies + 3 net from splitting `clinic_memberships` into 4 = 29; + 2 new tenant tables = 31; + 2 `clinicflow_auth_worker` outbox policies = 33". (`docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md:80`)
3. Revision-3 restated both: 27 legacy + 4 trusted = 31 of 33.

### 4.2 Policy-level evidence

**Category 1 — legacy-getter-dependent (27 policies), exact list from `CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md:45-75`:**

| # | Policy | Table | Command (per Stage-1 plan) | Defining migration |
|---|---|---|---|---|
| 1 | `history_isolation` | `appointment_status_history` | ALL | `ec102d445fbc` |
| 2 | `appointment_isolation` | `appointments` | ALL | `ec102d445fbc` |
| 3 | `audit_isolation` | `audit_logs` | ALL | `c2e8b47f1a63` (rewritten clinic-only) |
| 4 | `impact_isolation` | `availability_impacts` | ALL | `f0a7c3b91e4c` |
| 5 | `branch_isolation` | `clinic_branches` | ALL | `ec102d445fbc` |
| 6 | `counter_isolation` | `clinic_counters` | ALL | `ec102d445fbc` |
| 7 | `settings_isolation` | `clinic_settings` | ALL | `ec102d445fbc` |
| 8 | `schedule_isolation` | `doctor_schedules` | ALL | `ec102d445fbc` |
| 9 | `doctor_service_isolation` | `doctor_services` | ALL | `ec102d445fbc` |
| 10 | `doctor_isolation` | `doctors` | ALL | `ec102d445fbc` |
| 11 | `invoice_item_isolation` | `invoice_items` | ALL | `ec102d445fbc` |
| 12 | `invoice_isolation` | `invoices` | ALL | `ec102d445fbc` |
| 13 | `outbox_isolation` | `notification_outbox` | ALL | `ec102d445fbc` |
| 14 | `patient_isolation` | `patients` | ALL | `ec102d445fbc` |
| 15 | `payment_isolation` | `payments` | ALL | `ec102d445fbc` |
| 16 | `queue_isolation` | `queue_entries` | ALL | `ec102d445fbc` |
| 17 | `refund_isolation` | `refunds` | ALL | `ec102d445fbc` |
| 18 | `exception_isolation` | `schedule_exceptions` | ALL | `ec102d445fbc` |
| 19 | `service_isolation` | `services` | ALL | `ec102d445fbc` |
| 20 | `membership_delete` | `clinic_memberships` | DELETE | `b4e7c2a91d38` |
| 21 | `membership_insert` | `clinic_memberships` | INSERT | `b4e7c2a91d38` |
| 22 | `membership_select` | `clinic_memberships` | SELECT | `b4e7c2a91d38` |
| 23 | `membership_update` | `clinic_memberships` | UPDATE | `b4e7c2a91d38` |
| 24 | `clinic_isolation` | `clinics` | SELECT | `ec102d445fbc` |
| 25 | `idempotency_scope` | `idempotency_keys` | ALL | `ec102d445fbc` |
| 26 | `notification_read_isolation` | `notification_reads` | ALL | `f0a7c3b91e4c` |
| 27 | `notification_isolation` | `notifications` | ALL | `ec102d445fbc` |

Evidence anchors: `ec102d445fbc` creates the 20 `*_isolation` policies plus `clinic_isolation`, `idempotency_scope`, `audit_isolation` and `platform_admin_isolation` (policy statements at `ec102d445fbc:168-541`); `b4e7c2a91d38:79-146` replaces `membership_isolation` with the 4 `membership_*` policies; `c2e8b47f1a63:128-145` rewrites `audit_isolation`; `f0a7c3b91e4c:173,192-194` creates `impact_isolation` and `notification_read_isolation`.

**Category 2 — trusted-getter-dependent (4 policies), exact list:**

| Policy | Table | Using/With Check source |
|---|---|---|
| `users_read_self` | `users` | `id = app.trusted_user_id()` with NOT NULL guard (`a22g10000001:49-58`) |
| `users_update_self` | `users` | same + `WITH CHECK (id = app.trusted_user_id() AND ... IS NOT NULL)` (`a22g10000001:60-70`) |
| `session_isolation` | `auth_sessions` | `user_id = app.trusted_user_id()` + NOT NULL (`a22g10000001:72-82`) |
| `token_isolation` | `auth_tokens` | `user_id = app.trusted_user_id()` + NOT NULL (`a22g10000001:84-94`) |

Evidence: `a22g10000001:49-94`; `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md:100`.

**Category 3 — neither (2 policies), exact list:**

| Policy | Table | Predicate source |
|---|---|---|
| `auth_worker_outbox_select` | `notification_outbox` | `USING (clinic_id IS NULL AND kind IN ('password_reset','email_verification'))` (`f0a7c3b91e49:79`, `f0a7c3b91e49:436-439`) |
| `auth_worker_outbox_update` | `notification_outbox` | same predicate in `USING` and `WITH CHECK` (`f0a7c3b91e49:444-448`) |

Evidence: `f0a7c3b91e49:79,432-448`.

### 4.3 Mutual exclusivity and exhaustiveness

- **Mutually exclusive:** the source-defined predicates partition the 33 policies: category 1 references `app.current_user_id()`/`app.current_clinic_id()` (legacy GUC getters); category 2 references `app.trusted_user_id()`; category 3 references neither (worker-scoped `clinic_id IS NULL AND kind IN (...)`). No policy in the source lists references both a legacy GUC getter and a trusted getter.
- **Exhaustive:** historical evidence (Stage-0 S-06: 27 + 4 = 31 of 33) plus the two worker policies identified above give exactly 33. The two-policy remainder is the auth-worker outbox policies, which use no legacy or trusted getter.
- **Note on `platform_admin_isolation` / `platform_admin_read_self`:** `platform_admin_isolation` was created in `ec102d445fbc:531`, replaced by `platform_admin_read_self` in `b4e7c2a91d38:143`, and then dropped without replacement in `c2e8b47f1a63:135`. It is therefore not among the 27/4/2 categories. This explains part of the G2 "26 base" arithmetic.

### 4.4 Reconciling the two arithmetic descriptions

Two different classification dimensions are in use:

- The Stage-0/G2 predicate-dependency classification counts policies by whether their predicate uses legacy GUC getters, trusted getters, or neither: 27 + 4 + 2 = 33.
- The G2 incremental object-count arithmetic counts policies by creation/split events: "26 base + 3 net membership split + 2 new tenant tables + 2 worker policies = 33".

Reconciliation (DERIVED ANALYSIS from source):
- The "26 base" in the G2 arithmetic equals the 27 initial `ec102d445fbc` policies minus `platform_admin_isolation` (which is later dropped by `c2e8b47f1a63:135`). I.e., 26 = 27 − 1.
- `membership_isolation` (1 of the 26) is split into 4 policies (`membership_select`, `membership_insert`, `membership_update`, `membership_delete`) by `b4e7c2a91d38:79-146`: net +3.
- `impact_isolation` (availability_impacts) and `notification_read_isolation` (notification_reads) add +2 (`f0a7c3b91e4c:173,192-194`).
- The two auth-worker outbox policies add +2 (`f0a7c3b91e49:436-448`).
- Total: 26 + 3 + 2 + 2 = 33.

The Stage-0 predicate classification and the G2 object-count arithmetic therefore describe the same 33 policies with different groupings. The "31 of 33" in Revision-3 (27 + 4) is correct only if the remaining 2 (the auth-worker outbox policies) are counted separately as "neither".

**Correction to Revision-3:** Revision-3's A section stated the two-policy discrepancy without resolving it; this Revision-3.1 resolves it: the two policies are the auth-worker outbox policies, and the categories are mutually exclusive and exhaustive of the 33.

**Limit:** exact policy names/commands/roles/USING/WITH CHECK per policy are not all captured in the repository as text (the Stage-0 evidence files are referenced by hash only). Deployed catalog policy enumeration is therefore still **DEPLOYED STATE UNVERIFIED**.

---

## 5. B — `begin_request_context()` transition semantics

### 5.1 Exact function definition (VERIFIED SOURCE FACT)

`app.begin_request_context(p_sid uuid, p_context_raw text, p_nonce text) RETURNS void`, `LANGUAGE plpgsql`, `SECURITY DEFINER`, `SET search_path = pg_catalog, public, app_private` (later pinned to `pg_catalog, public` by `f0a7c3b91e4b` — see §5.1.1). Source: `f0a7c3b91e46:85-93`.

Execution order inside the function body (VERIFIED SOURCE FACT, `f0a7c3b91e46:101-174`):

1. **Input validation (fails before anything else):**
   - `p_sid`, `p_context_raw`, `p_nonce` must be non-null (`:102-104`).
   - `p_context_raw` must match `^[A-Za-z0-9_-]{43}$` (`:106-108`).
   - `p_nonce` must match `^[A-Za-z0-9_-]{16,64}$` (`:110-112`).
2. **Session lookup and validity:** select `public.auth_sessions` by `s.id = p_sid`; if not found, or `revoked_at IS NOT NULL`, or `expires_at <= now()` → raise `invalid session` (42501) (`:114-123`).
3. **User activity:** select `public.users` by `u.id = v_session.user_id`; `v_user_active` must be true (`:125-131`).
4. **Context row lookup:** select from `app_private.auth_session_context` by `c.session_id = p_sid`; not found → `missing context row` (42501) (`:133-140`); `v_context_expires <= now()` → `expired context` (42501) (`:142-144`).
5. **Proof hash binding:** compute `sha256('ctx:' || p_context_raw)` and compare to stored `v_stored_hash`; mismatch → `context mismatch` (42501) (`:146-153`).
6. **Only after all validations pass:** `DELETE FROM app_private.request_context rc WHERE rc.backend_pid = pg_backend_pid() AND rc.backend_start = pg_postmaster_start_time()` (all existing rows for this backend are removed; comment: "delete-before-insert (O5 replay prevention)") (`:155-158`).
7. **Insert the new row:** `kind='user'`, `user_id = v_session.user_id`, `session_id = p_sid`, `clinic_id = NULL`, `expires_at = now() + 15 minutes` (`:160-174`).

Grants/owner: owner set to `clinicflow_definer` (`f0a7c3b91e46:180-184`); `REVOKE ALL ... FROM PUBLIC`; grant EXECUTE to app/runtime/auth/platform roles.

### 5.1.1 search_path pinning (VERIFIED SOURCE FACT)

`f0a7c3b91e4b` pins the search_path of `app.begin_request_context(uuid,text,text)` (and the other listed functions) to `pg_catalog, public` because all `app_private` references inside those bodies are schema-qualified. Source: `f0a7c3b91e4b` `SEARCH_PATH_FUNCTIONS` list (lines 60-72; `app.begin_request_context(uuid, text, text)` at line 64, `app.end_request_context()` at line 69) and the `ALTER FUNCTION ... SET search_path = pg_catalog, public;` loop (lines 86-87).

### 5.2 Exception behavior and transaction/statement boundaries (VERIFIED SOURCE FACT)

- Any validation failure raises before the DELETE, so no ledger row is removed or inserted by this function.
- The DELETE and INSERT are consecutive SQL statements inside the function body; they execute in the caller's transaction (the function is `SECURITY DEFINER` but not `AUTONOMOUS`/`SET TRANSACTION` aware; it is invoked via `SELECT app.begin_request_context(...)` inside the caller's transaction).
- PostgreSQL statement semantics: if the INSERT fails (for example a constraint violation), the statement's changes are rolled back. Because the DELETE and INSERT are separate statements in the same transaction, a failure after the DELETE aborts the transaction and the DELETE's effect is rolled back only if the transaction is aborted/rolled back. Runtime execution was not performed in this task; the source establishes the statement/transaction semantics, not runtime observed behavior.
- There is no application-level exception handler inside the function.

### 5.3 Caller path and rollback behavior (VERIFIED SOURCE FACT)

`backend/app/api/deps.py:110-145` (function `get_request_db`):
- The app calls `db.execute(text("SELECT app.begin_request_context(:sid, :raw, :nonce)"), ...)` (lines 130-133).
- On success: `set_trusted_user_context(db, session_id, context_raw, nonce)` and `set_user_context(db, identity)` (lines 136-137).
- On `DBAPIError` or other `Exception` from the call: `db.rollback()`, `db.close()`, raise `AuthError("AUTH_CONTEXT_REQUIRED", ...)` (lines 138-145).
- The `finally` block first rolls back the session transaction, then calls `end_trusted_context(db)` (lines 156-162).

`backend/app/db/session.py:157-247` (`end_trusted_context`) documents the cleanup policy: cached context is removed from `session.info` first; then `SELECT app.end_request_contexts(:s, :n, :p)` is executed (on an independent autocommit connection when the session is Engine-bound) to delete only rows whose `(backend_pid, nonce)` pairs were recorded by this request; tracking is cleared only after confirmed success; on failure the tracked keys are retained for retry and a sanitized warning is logged.

### 5.4 Corrected transition semantics for `begin_request_context`

| Case | Source behavior | Consequence |
|---|---|---|
| Missing/null args | raise 22023 at `:102-104` | No row change |
| Malformed proof (regex) | raise 22023 at `:106-108` | No row change |
| Malformed nonce | raise 22023 at `:110-112` | No row change |
| Session missing / revoked / expired | raise 42501 at `:118-123` | No row change |
| User inactive | raise 42501 at `:125-131` | No row change |
| Missing/expired auth session context row | raise 42501 at `:138-144` | No row change |
| Proof hash mismatch | raise 42501 at `:151-153` | No row change |
| All validations pass | DELETE backend rows (`:155-158`), then INSERT user row (`:160-174`) | AUTHENTICATED_USER (kind='user', user_id/session_id set, clinic_id NULL), subject to transaction commit |
| Failure after DELETE (e.g., INSERT error) | statement/transaction abort semantics apply | Source does not execute/prove runtime; transaction rollback would undo the DELETE and prevent the INSERT |

Correction to Revision-3: Revision-3's lifecycle table said for `begin_request_context` "Deletes backend rows, inserts user row" without the qualification that the DELETE occurs only after all validations. Also Revision-3 did not distinguish that the DELETE is backend-scoped (all kinds) and that the new row is kind='user' with `user_id = v_session.user_id` (DB-bound session user), not the app-derived JWT identity.

---

## 6. C — Public-role privilege chronology

Distinction being made throughout: the PostgreSQL built-in pseudo-role is named `public`; the database role named `clinicflow_public` is a separate, application-created role.

### 6.1 Chronological source-defined changes

| Migration | Change | Evidence |
|---|---|---|
| `f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py:188-246` | Creates `app.begin_public_context(uuid, text)`. Grants: `REVOKE ALL ... FROM PUBLIC`; `GRANT EXECUTE ... TO {APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, public` (the last is the PostgreSQL pseudo-role `public`). | `f0a7c3b91e46:243-246` |
| `f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py:302-320` | Creates `app.trusted_context_kind()`. `REVOKE ALL ... FROM PUBLIC`; grants EXECUTE to app/runtime/auth/platform/**and** pseudo-role `public`. | `f0a7c3b91e46:317-320` |
| `f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py:324-344` | Creates `app.end_request_context()` (no-arg). `REVOKE ALL ... FROM PUBLIC`; grants EXECUTE to app/runtime/auth/platform. | `f0a7c3b91e46:340-343` |
| `d9c2e4b17f60_stage4a_privileged_functions.py:589-590` | Creates `app.public_clinic_profile(text)` and `app.public_clinic_directory()`. `REVOKE ALL ... FROM PUBLIC`; grants EXECUTE to `clinicflow_app`. | `d9c2e4b17f60:589-590` |
| `a1c0d1000001_a1_public_role_privilege_boundary.py:55-69` | Idempotently creates role `clinicflow_public`: `LOGIN PASSWORD ... NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS`. | `a1c0d1000001:55-69` |
| `a1c0d1000001_a1_public_role_privilege_boundary.py:71-86` | Revokes all privileges on tables/sequences/functions in schemas `public` and `app` for `clinicflow_public`; revokes CREATE on schemas `public, app, app_private`; and revokes `app.begin_public_context(uuid,text)` and `app.trusted_context_kind()` from pseudo-role `public`. | `a1c0d1000001:71-86` |
| `a1c0d1000001_a1_public_role_privilege_boundary.py:88-95` | Grants `USAGE ON SCHEMA app` to `clinicflow_public`; for `app.public_clinic_profile(text)` and `app.public_clinic_directory()` revokes from pseudo-role `public` and grants EXECUTE to `clinicflow_public`. | `a1c0d1000001:88-95` |
| `a1c0d1000001_a1_public_role_privilege_boundary.py:97-138` | Creates `app.begin_public_session(text, text)` (`SECURITY DEFINER`, `SET search_path = pg_catalog, public`), validates slug/nonce, resolves clinic via `app.public_clinic_profile`, calls `app.begin_public_context(v_clinic_id, p_nonce)`; `REVOKE ALL ... FROM PUBLIC`; `GRANT EXECUTE ... TO clinicflow_public`. | `a1c0d1000001:97-138` |
| (downgrade of a1c0d1000001) | Lines 141-155: restores PUBLIC grants on `begin_public_context` and `trusted_context_kind`, revokes EXECUTE from `clinicflow_public` for the three allowlist functions, drops `begin_public_session`, revokes schema usage, drops role. | `a1c0d1000001:141-155` |

Summary of expected source-defined end state (after all listed upgrades, before any later unverified changes):

- Pseudo-role `public` has no EXECUTE on `app.begin_public_context(uuid,text)` or `app.trusted_context_kind()` (revoked by `a1c0d1000001:83-84`).
- Database role `clinicflow_public` has: no table/sequence/function/table-ownership/create privileges (revoked at `a1c0d1000001:72-82`), `USAGE` on schema `app`, and EXECUTE only on `app.public_clinic_profile(text)`, `app.public_clinic_directory()`, `app.begin_public_session(text,text)`.
- `app.begin_public_session` is owned by `clinicflow_definer` and is the only supported entry point to public context establishment via slug; it calls `app.begin_public_context` internally.
- `app.end_request_context()` (no-arg) still exists in source (not dropped by any upgrade; only the f0a7c3b91e46 downgrade lists a drop), with PUBLIC revoke and grants to app/runtime/auth/platform.

**Limit:** role attributes, memberships and effective deployed privileges are not inspected; the source-defined statements above are the only permitted evidence. **DEPLOYED STATE UNVERIFIED.**

---

## 7. D — Cleanup-function and rollback reconciliation

### 7.1 The three function definitions and their lifecycle

| Function | Signature | Defined by | Final source state | Purpose |
|---|---|---|---|---|
| `app.end_request_context()` | none | `f0a7c3b91e46:324-344` | Exists at head (no upgrade drops it; only the f0a7c3b91e46 downgrade has a drop line) | Deletes ledger rows for the **current backend** (`backend_pid = pg_backend_pid()` and `backend_start = pg_postmaster_start_time()`) |
| `app.end_request_contexts(...)` | `(p_session_id uuid, p_nonces text[], p_backend_pids integer[] DEFAULT NULL)` | `a23b00000001:38-117` | Exists at head | Deletes rows matching the given session id and the exact nonce list (optionally filtered by backend pids); bearer-capability: only rows whose nonce was generated and retained by the calling request |
| `app.end_session_contexts(uuid)` | `(p_session_id uuid)` | `a23p00000001:30-48` | Created in `a23p00000001`, **dropped by `a23c00000001:55-61`** | Session-wide delete (all rows for a session id) |

Details:

- `end_request_context()` body (`f0a7c3b91e46:328-337`): `DELETE FROM app_private.request_context rc WHERE rc.backend_pid = pg_backend_pid() AND rc.backend_start = pg_postmaster_start_time();` — i.e., only the current backend's rows, not nonce-bound. Its docstring in `a23p00000001:7-15` notes this is insufficient when a mid-request commit moves the next query to a different pooled connection.
- `end_request_contexts` input validation (`a23b00000001:52-71`): `p_session_id` and `p_nonces` non-null; `p_nonces` cardinality between 1 and 64; every nonce matches `^[A-Za-z0-9_-]{16,64}$`; if `p_backend_pids` is supplied, its cardinality must equal `p_nonces` cardinality.
- `end_request_contexts` delete predicate (`a23b00000001:77-83`): rows with `rc.session_id = p_session_id` and `rc.nonce = ANY (p_nonces)` and (if pids given) `rc.backend_pid = ANY (p_backend_pids)`.
- Grants: `end_request_context()`: `REVOKE ALL ... FROM PUBLIC` (`f0a7c3b91e46:341`), grants to app/runtime/auth/platform (`:343`). `end_request_contexts`: `REVOKE ALL ... FROM PUBLIC` (`a23b00000001:95`), grants EXECUTE to RUNTIME and PLATFORM (`a23b00000001:97-98`). `end_session_contexts`: created with grants to app/runtime/platform/auth (`a23p00000001:44-48`); dropped by a23c.
- search_path pinning: `f0a7c3b91e4b` pins `app.end_request_context()` to `pg_catalog, public` (it was in SEARCH_PATH_FUNCTIONS list).

### 7.2 Which function the application calls

- `backend/app/db/session.py:209` executes `SELECT app.end_request_contexts(:s, :n, :p)`.
- Call path: `deps.get_request_db` / `get_platform_db` `finally` blocks call `end_trusted_context(db)` (`deps.py:162`, `deps.py:254`).
- `end_trusted_context` (`session.py:157-247`):
  1. Removes cached context artifacts from `session.info` first (so cleanup cannot re-trigger the `after_begin` re-establishment hook) (`:185-188`).
  2. Builds params from tracked `(backend_pid, nonce)` key set (from `record_cleanup_identity`) and calls `app.end_request_contexts` with `(session_id, nonces, pids)` (`:202-216`).
  3. Uses an independent autocommit connection when the session is Engine-bound, so cleanup persists even if the request transaction is later rolled back (`:211-216`).
  4. On confirmed success: clears tracked key sets (`:219-222`).
  5. On failure: retains `TRUSTED_CLEANUP_PENDING_KEY` with the identifiers (without logging identifier values), logs a sanitized warning, and falls back to the bounded TTL (`:229-247`).

### 7.3 Corrected cleanup/rollback semantics

- **Successful cleanup:** only the rows this request recorded (session id + exact (pid,nonce) pairs) are deleted, on an independent autocommit connection; request business writes are not committed by cleanup.
- **Cleanup failure:** tracked keys are retained for retry; the ledger rows may still exist and are bounded by the 15-minute TTL (`request_context.expires_at`); no identifier values are logged.
- **Request transaction rollback:** if the request transaction is rolled back, any ledger row inserted by `begin_request_context`/`begin_clinic_context`/`begin_public_context` in that transaction is rolled back too; explicit cleanup via `end_request_contexts` is a separate, stronger guarantee that deletes rows even if the request transaction is rolled back.
- **TTL expiry:** all trusted getters require `expires_at > now()`, so an un-cleaned row becomes ineffective at expiry.
- **Legacy `end_request_context()`** (current-backend-only delete) is superseded by the nonce/pid-bound `end_request_contexts`; no application call site for the no-arg function was found in the inspected application code.

---

## 8. Consolidated corrected lifecycle/state table

Corrected statements that override Revision-3:

1. `begin_request_context` does **not** delete before validation. All validations (args, session, user, context row, hash) must pass before the backend-scoped DELETE; the DELETE removes all backend rows for the current backend, then inserts one `kind='user'` row.
2. For `begin_clinic_context`, the DELETE also occurs only after all validations pass (validation order documented in Revision-3; the failure-before-DELETE case leaves the existing user row intact).
3. A failure after the DELETE (insert error) is transaction-abort semantics; runtime effect is not proven by source inspection.
4. `trusted_user_id()` is kind='user' only; after `begin_clinic_context` replaces the row with kind='clinic', `trusted_user_id()` returns no user id. The user identity survives only via `trusted_clinic_user_id()` (kind='clinic' rows with non-null user_id) and via the copied user_id on the clinic row.
5. Policy total is 33; categories 27 legacy + 4 trusted + 2 worker are mutually exclusive and exhaustive of the 33.
6. The application cleanup function is `app.end_request_contexts(uuid,text[],integer[])`, not `end_request_context()` and not `end_session_contexts(uuid)` (the latter is dropped).

## 9. Remaining unresolved findings

- Deployed catalog state (policy names/commands/roles/USING/WITH CHECK, effective grants, role memberships/attributes) is **DEPLOYED STATE UNVERIFIED**.
- Exact per-policy identity list is source-derived (Stage-1 plan §3.1 + migration statements); the Stage-0 evidence files themselves are not in the repository (hash-only references).
- `app.end_request_context()` (no-arg) retirement status at deployed head is UNKNOWN (no upgrade drops it).
- Runtime transaction behavior for post-DELETE insert failure is not executed/proven.
- JWT sub ↔ DB session user binding is still unverified (Rev3 FND-14) and is not addressed by this document.

## 10. Owner decisions still required

(unchanged from Rev2/Rev3): D3 boundary/inventory, D4, V-06/F15/A-01, V-11 technical closure/freshness contract, N-04/R-05/F-14, F-09 acceptance, F-11, V-04, post-revoke EXECUTE grant matrix, TRUSTED_USER/generic continuity semantics, OWN-02 numeric precision, reconciled disposable env spec, N-02 rehearsal-only exception, ANCHOR-1/3/4/5/6/7, O10/G2-20. Plus: explicit decision on whether `app.end_request_context()` (no-arg) is retired, and on JWT sub↔session user binding enforcement.

## 11. Implementation-readiness assessment

- Revision-3.1 documentation: COMPLETE (this document).
- Source-level reconciliation: COMPLETE (A–D resolved to source evidence, with catalog-dependent items explicitly marked unverified).
- Runtime/deployed-state verification: NOT PERFORMED.
- Architecture ready for implementation: **NO**.
- S2-REH authorization: NOT GRANTED BY THIS TASK.
- O12: UNRESOLVED. G1: OPEN. G2: OPEN.
- Production readiness: NOT ESTABLISHED.

## 12. Git preservation and completion report

- Branch: `feature/clinicflow-security-architecture-preservation-1`
- HEAD: `541d8a7b239d28306f770fb52113f7b5b5425ec9`
- Pre-task Git status: dirty; preserved (see task pre-check). No stash/reset/restore/clean/branch switch/amend/commit/push performed.
- New file (only new change attributable to this task): `docs/security/CF_O12_S1_DESIGN_REV3_1_FINAL_CONSISTENCY_CORRECTIONS_2026-12-25.md`
- No application code, backend/frontend source, migrations, SQL functions, policies, roles, grants, database objects, tests, config, or dependencies were modified.
- No gate closed; no new implementation/rehearsal authorization assumed.

### Completion verification
- Complete `git status --short` captured before and after; all pre-existing modified/untracked files preserved; only the new Rev3.1 file added.
- Summary of findings:
  - **A (policy-count reconciliation):** RESOLVED. 33 policies = 27 legacy-getter-dependent + 4 trusted-getter-dependent + 2 auth-worker outbox policies (neither). The G2 "26 base + 3 net + 2 + 2 = 33" arithmetic is reconciled (26 = 27 − dropped `platform_admin_isolation`).
  - **B (`begin_request_context()` transitions):** RESOLVED/corrected. Validation precedes DELETE; DELETE is backend-scoped and occurs before INSERT; failure before DELETE leaves prior rows intact; post-DELETE failure is transaction-abort semantics (runtime unverified).
  - **C (public-role privilege chronology):** RESOLVED for source-defined statements; pseudo-role `public` vs role `clinicflow_public` distinguished; deployed state unverified.
  - **D (cleanup functions):** RESOLVED. App calls `app.end_request_contexts(uuid,text[],integer[])`; `end_request_context()` (no-arg) exists but is not called by app; `end_session_contexts(uuid)` is dropped.

**Final status distinction:**
- Revision-3.1 documentation: COMPLETE
- Source-level reconciliation: COMPLETE
- Runtime/deployed-state verification: NOT PERFORMED
- S2-REH authorization: NOT GRANTED BY THIS TASK
- O12: UNRESOLVED
- G1: OPEN
- G2: OPEN
- Production readiness: NOT ESTABLISHED
