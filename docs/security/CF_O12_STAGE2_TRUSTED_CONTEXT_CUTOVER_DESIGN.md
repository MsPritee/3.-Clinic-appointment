# CF-O12 Stage 2 — Trusted-Context Cutover Design

| Field | Value |
|---|---|
| Document ID | CF-O12-STAGE2-DESIGN-01 |
| Date | 2026-12-13 |
| Status | DESIGN / PLANNING ONLY — NOT APPROVED, NOT IMPLEMENTED |
| O12 status | UNRESOLVED |
| G2 status | OPEN |
| G1 status | NOT CLOSED (not assessed as closed by this document) |
| Implementation status | NOT AUTHORIZED |

**Mode:** Documentation-only design. No source, migration, SQL, role, grant, RLS policy, function, trigger, configuration, deployment, database, container, service, migration run, test, or proof-of-concept action was performed.

> **Gate statement.** This document completes only a **Stage 2 design/planning artifact**. It does not reach architecture/owner-decision closure, does not remediate O12, does not authorize a migration, does not prove tenant isolation, does not close O12, G1 or G2, does not prove D7, and does not assert that I1-B or I1-C is enforced. Completing the 33-policy inventory in Section D does **not** authorize implementation and does **not** close O12, G1 or G2.

---

## A. Document control, purpose, and authorization boundary

### A.1 Purpose

This document defines a proposed, evidence-cited design for cutting ClinicFlow's database authorization context over from caller-settable legacy getters (`app.current_user_id()`, `app.current_clinic_id()`) to the ledger-backed trusted context primitives that already exist in the repository. It is the Stage 2 design companion to:

- `docs/security/CF_O12_LEGACY_CONTEXT_SECURITY_INVESTIGATION.md` (Stage 1 investigation);
- `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` (Stage 0 read-only evidence);
- `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` (authoritative design/decision register);
- `docs/security/CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md` (master remediation plan, findings CF-O12-001..004, WP-02).

### A.2 What this document is

| Attribute | Statement |
|---|---|
| Type | Design and planning only |
| Evidence rule | Every claimed fact is labelled; unproven or deployed-unknown items are marked as such |
| Change rule | No implementation, migration, database, role, grant, policy, function, test, config or deployment change |
| Decision rule | No owner decision is made, inferred, or implied |
| Closure rule | No closure of O12, G1, G2, D7, I1-B or I1-C is claimed |
| Production rule | No statement is made about the deployed production database, topology, version, HA, pooler, or runtime behavior |

### A.3 What this document is not

- It is not an implementation authorization, migration request, or change ticket.
- It is not a replacement for the Stage 1 investigation or the Stage 1 consolidated register.
- It is not proof that the legacy getter mechanism is exploitable through HTTP. That remains **NOT PROVEN**.
- It is not proof that the trusted context mechanism is complete, correct, or enforced in the deployed environment.
- It is not a statement that the 33-policy inventory is implemented, verified, or owner-accepted as a target state.
- It is not a WP1 revision, errata update, G2 closure, or production-readiness statement.

### A.4 Standing constraints carried into this design

1. The repository is not the deployed database. Absence of evidence in the repository is **not** proof of absence in the deployed environment.
2. The production PostgreSQL target (provider, version, HA, topology, settings, pooler) is **UNKNOWN** from repository evidence.
3. D7 authoritative durability/acknowledgement/fencing is **NOT PROVEN** and is out of scope.
4. I1-B and I1-C are **NOT PROVEN** and are not asserted as enforced.
5. The `platform_admin_read_self` policy was dropped; it must not be counted as a live policy at head.
6. The two helper functions `app.is_active_clinic_admin()` and `app.is_platform_admin()` are already trusted in their head function bodies; older Stage 1 wording that called them legacy-dependent is superseded by newer source evidence and is preserved historically, not edited.
7. Owner decisions D3, D4, V-04, B-02, T-02/T-03, N-02/N-04, F-09, F-11, G2 scope, A-01 enforcement, V-11 technical closure, F15 cutover, 72c execution, and the post-revoke EXECUTE grant set remain open.

---

## B. Evidence discipline, labels, sources, and limitations

### B.1 Evidence labels used in this document

| Label | Meaning |
|---|---|
| **CONFIRMED (source)** | Directly observed in repository source, migrations, or application code at the reviewed head |
| **CONFIRMED (documentation)** | Recorded in an approved evidence/decision artifact (Stage 0, G2 report, Stage 1 register) |
| **PARTIALLY CONFIRMED** | Supported by source or documentation but incomplete, mixed, or not independently verified |
| **PLAUSIBLE** | Mechanically possible from confirmed source facts; reachability not established |
| **NOT PROVEN** | No evidence of external reachability, exploitability, or runtime effect |
| **UNKNOWN** | No repository or deployed evidence available; must not be guessed |
| **PROPOSED** | Design recommendation in this document; not approved, not implemented |
| **SUPERSEDED (historical)** | Earlier statement replaced by newer source evidence; preserved, not edited |

### B.2 Sources inspected for this document

| Source | Use in this document | Evidence class |
|---|---|---|
| `docs/security/CF_O12_LEGACY_CONTEXT_SECURITY_INVESTIGATION.md` | Stage 1 findings, threat identifiers, policy inventory, missing-evidence list | CONFIRMED (documentation) |
| `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` | S-00–S-16 ACL/policy/GUC facts; 27/33 legacy, 4 trusted; caller-set GUC observation | CONFIRMED (documentation) |
| `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` | Decision state; O12 UNRESOLVED; G2 OPEN; implementation NOT AUTHORIZED; F-01/F-09/F-11/V-06/A-01 dependencies | CONFIRMED (documentation) |
| `docs/security/CLINICFLOW_MASTER_SECURITY_REMEDIATION_PLAN.md` | CF-O12-001..004; WP-02 alignment; P0 containment framing | CONFIRMED (documentation) |
| `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md` | Head `b5c100000001`; 33 policies; 28 RLS-enabled relations; 0 forced; ownership/ACL exceptions | CONFIRMED (documentation) |
| `docs/security/TENANT_CONTEXT_FLOW.md` | Documented request/RLS dependency order (partially stale versus `deps.py` head) | PARTIALLY CONFIRMED |
| `backend/app/db/session.py` | Trusted ledger caching/re-establishment, GUC dual-write, cleanup, session factories | CONFIRMED (source) |
| `backend/app/api/deps.py` | Request/platform DB dependencies; proof-bound `begin_request_context`; verified-token identity | CONFIRMED (source) |
| `backend/app/services/tenancy.py` | Membership checks; `begin_clinic_context` after checks | CONFIRMED (source) |
| `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py` | Legacy getter definitions | CONFIRMED (source) |
| `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py` | Base RLS policies and grants | CONFIRMED (source) |
| `backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py` | Membership policy split; `is_active_clinic_admin`; security-column guard | CONFIRMED (source) |
| `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py` | Definer role; F12–F15; `platform_set_clinic_status` actor; runtime DML revokes | CONFIRMED (source) |
| `backend/alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py` | Ledger table; trusted getters; begin/end context functions | CONFIRMED (source) |
| `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py` | Bounded expiry; `begin_clinic_context`; `trusted_staff_clinic_id`; invalidation | CONFIRMED (source) |
| `backend/alembic/versions/a21a00000001_a21a_trusted_clinic_admin_helper.py` | `is_active_clinic_admin` body cut over to `trusted_user_id()` | CONFIRMED (source) |
| `backend/alembic/versions/a21b00000001_a21b_trusted_platform_admin_helper.py` | `is_platform_admin` body cut over to `trusted_user_id()` | CONFIRMED (source) |
| `backend/alembic/versions/a22g10000001_a22_group1_trusted_user_identity_policy_cutover.py` | Four trusted policies | CONFIRMED (source) |
| `backend/alembic/versions/b5c100000001_b5_trusted_clinic_staff_identity.py` | `trusted_clinic_user_id`; `is_active_clinic_admin_for_clinic_context` | CONFIRMED (source) |
| `backend/alembic/versions/a23b00000001_a23b_caller_bound_context_cleanup.py` | Nonce-bound cleanup | CONFIRMED (source) |
| `backend/alembic/versions/a23c00000001_a23c_retire_legacy_session_cleanup.py` | Retirement of `end_session_contexts` | CONFIRMED (source) |
| `backend/alembic/versions/c2e8b47f1a63_sr02_phase0_01_audit_and_platform_cleanup.py` | Clinic-only `audit_isolation`; `platform_admin_read_self` drop | CONFIRMED (source) |
| `backend/alembic/versions/a1c0d1000001_a1_public_role_privilege_boundary.py` | `clinicflow_public` role and three-function allowlist | CONFIRMED (source) |
| `backend/alembic/versions/b1d4f6a90c72_sr02_phase0_0a_harden_runtime_role.py` | Runtime role `NOBYPASSRLS` / no DDL attributes | CONFIRMED (source) |
| `backend/alembic/versions/f0a7c3b91e4c_m4_availability_operations.py` | `impact_isolation`; `notification_read_isolation`; tenant RLS helper | CONFIRMED (source) |
| `backend/alembic/versions/f0a7c3b91e49_sr02_phase1_af14_central_auth_outbox.py` | Auth-worker outbox policies | CONFIRMED (source) |
| `docker-compose.yml` | Dev stack `postgres:17-alpine`, host port `5433` | CONFIRMED (source; dev only) |
| `.github/workflows/ci.yml` | CI stack `postgres:17-alpine`, port `5432` | CONFIRMED (source; CI only) |
| `backend/app/core/config.py` | Database URL defaults; session pooling mode guard | CONFIRMED (source) |

### B.3 Evidence limitations

1. No database connection, catalog query, container, service, migration run, test, or POC was executed for this document.
2. All database behavior described as “observed” is taken from the Stage 0/G2 documentation, not re-observed here.
3. The deployed production database is **UNKNOWN**. Repository `postgres:17-alpine` (dev/CI) must not be read as the production version or topology.
4. The repository may differ from the deployed database (drift). No deployed catalog snapshot was available.
5. `docs/security/DASHBOARD_SECURITY_AND_ISOLATION_AUDIT.md` was previously confirmed **NOT FOUND**; no dashboard-audit finding is asserted or revalidated here.
6. The Stage 1 investigation contains statements that newer repository evidence supersedes. Those are identified in Section C.6 and are **not edited in the Stage 1 file**.

---

## C. Confirmed head-state architecture facts

This section records only facts supported by repository source or by the cited evidence documents. Interpretations are labelled separately.

### C.1 Legacy identity getters

| Fact | Source | Label |
|---|---|---|
| `app.current_user_id()` reads `current_setting('app.current_user_id', true)`, returns `NULLIF(..., '')::UUID` | `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py:26-30` | CONFIRMED (source) |
| `app.current_clinic_id()` reads `current_setting('app.current_clinic_id', true)`, returns `NULLIF(..., '')::UUID` | `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py:33-38` | CONFIRMED (source) |
| Neither function is declared `SECURITY DEFINER` in the creating migration; PostgreSQL SQL functions default to invoker | `a6fc060e752a:26-38` | CONFIRMED (source) |
| Stage 0 observed PUBLIC EXECUTE and no explicit runtime-role grant | `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` §4.1, S-01 | CONFIRMED (documentation) |
| Caller-set valid UUIDs are returned verbatim by the legacy getters | `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` §6, S-13 | CONFIRMED (documentation) |

**Design significance (interpretation):** the legacy getters are a compatibility read of a caller-writable session setting. They do not, by themselves, bind a value to the authenticated principal who established the session.

### C.2 Trusted context ledger and primitives

| Fact | Source | Label |
|---|---|---|
| Ledger table `app_private.request_context` stores `backend_pid`, `backend_start`, `nonce`, `kind` (`user`/`clinic`/`public`), `user_id`, `session_id`, `clinic_id`, `created_at`, `expires_at` | `backend/alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py:54-65` | CONFIRMED (source) |
| `begin_request_context(p_sid, p_context_raw, p_nonce)` validates session, user active state, stored context hash, and context expiry; deletes prior backend rows; inserts `kind='user'` | `f0a7c3b91e46:85-178`; expiry bounded at `a20000000001:119-137` | CONFIRMED (source) |
| Bounded expiry is `LEAST(session.expires_at, context.expires_at, now() + interval '5 minutes')` | `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py:132-136` | CONFIRMED (source) |
| `begin_clinic_context(p_clinic_id, p_nonce)` requires an existing `kind='user'` ledger row matching the nonce, revalidates session/user/context, active membership, active clinic; deletes prior backend rows; inserts `kind='clinic'` | `a20000000001:155-251`, especially `:177-226` and `:228-249` | CONFIRMED (source) |
| `begin_public_context(p_clinic_id, p_nonce)` requires an active clinic and inserts `kind='public'` | `f0a7c3b91e46:192-240` | CONFIRMED (source) |
| `trusted_user_id()` returns `user_id` only for `kind='user'` and unexpired backend-bound rows | `f0a7c3b91e46:254-267` | CONFIRMED (source) |
| `trusted_clinic_id()` returns `clinic_id` for `kind IN ('user','clinic','public')` and unexpired backend-bound rows | `f0a7c3b91e46:278-291` | CONFIRMED (source) |
| `trusted_context_kind()` returns the unexpired backend-bound kind | `f0a7c3b91e46:302-314` | CONFIRMED (source) |
| `trusted_staff_clinic_id()` requires `kind IN ('user','clinic')`, `user_id IS NOT NULL`, `clinic_id IS NOT NULL`, and unexpired backend-bound rows | `a20000000001:293-308` | CONFIRMED (source) |
| `trusted_clinic_user_id()` requires `kind='clinic'`, `user_id IS NOT NULL`, `clinic_id IS NOT NULL`, and unexpired backend-bound rows | `backend/alembic/versions/b5c100000001_b5_trusted_clinic_staff_identity.py:36-51` | CONFIRMED (source) |
| Trusted getters are `SECURITY DEFINER`, `STABLE`, pinned `search_path`, definer-owned, PUBLIC revoked, explicit grants | `f0a7c3b91e46:254-321`; Stage 0 S-02/S-15 | CONFIRMED (source/documentation) |
| `end_request_contexts(p_session_id, p_nonces, p_backend_pids)` deletes only rows matching the supplied nonces (and optional backend PIDs); nonce values are generated in-process | `backend/alembic/versions/a23b00000001_a23b_caller_bound_context_cleanup.py:38-99`; `backend/app/db/session.py:86-118` | CONFIRMED (source) |
| `end_session_contexts` (legacy, session-wide) is retired by `a23c00000001` | `backend/alembic/versions/a23c00000001_a23c_retire_legacy_session_cleanup.py:38-60` | CONFIRMED (source) |

### C.3 Application context lifecycle

| Fact | Source | Label |
|---|---|---|
| The request dependency validates the `cf_ctx` proof through `app.begin_request_context`, caches proof/nonce in memory, then dual-writes the user GUC | `backend/app/api/deps.py:82-166`, especially `:123-137` | CONFIRMED (source) |
| The platform dependency establishes a proof-bound request context and dual-writes the user GUC | `backend/app/api/deps.py:169-258`, especially `:212-237` | CONFIRMED (source) |
| `resolve_clinic` performs membership/profile checks before calling `app.begin_clinic_context`, then caches the trusted clinic binding and dual-writes the clinic GUC | `backend/app/services/tenancy.py:197-207` | CONFIRMED (source) |
| `set_user_context` / `set_clinic_context` write transaction-local GUCs via `set_config(..., true)` | `backend/app/db/session.py:559-578`, `:68-77` | CONFIRMED (source) |
| `RLSSession.after_begin` replays GUCs and re-establishes trusted context on a new backend, including clinic rebinding when cached | `backend/app/db/session.py:265-306` | CONFIRMED (source) |
| Teardown rolls back, deletes nonce-bound ledger rows, and closes; cleanup failures retain retry state and fall back to the bounded TTL | `backend/app/db/session.py:157-237`, `:604-635` | CONFIRMED (source) |
| A GUC-only platform session factory exists (`create_platform_request_session`) and does not establish a proof-bound ledger row | `backend/app/db/session.py:638-660` | CONFIRMED (source) |

**Interpretation:** the application currently runs a **dual-write** model: the legacy GUCs remain populated for the still-legacy policies, while the trusted ledger is established and re-established for trusted getters. The trusted ledger does not yet replace the GUCs for the 27 legacy-dependent policies.

### C.4 Roles, ownership, grants, and RLS at the reviewed head

| Fact | Source | Label |
|---|---|---|
| `clinicflow_app` is the NOLOGIN group role; `clinicflow_rls_runtime` is the runtime login role | `backend/alembic/versions/b1d4f6a90c72_sr02_phase0_0a_harden_runtime_role.py:7-18`, `:78`; G2 E-05/E-06 | CONFIRMED (source/documentation) |
| Runtime is `NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS` | `b1d4f6a90c72:78` | CONFIRMED (source) |
| `clinicflow_definer` is `NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT` and owns the definer functions | `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:595-610` | CONFIRMED (source) |
| `clinicflow_public` is a dedicated login role with no table/sequence/function privileges by default; only schema USAGE and a three-function allowlist are granted | `backend/alembic/versions/a1c0d1000001_a1_public_role_privilege_boundary.py:52-95`, `:132-138` | CONFIRMED (source) |
| RLS is enabled on tenant tables; **FORCE RLS is 0** at the G2 baseline | `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md:55-57`; `f0a7c3b91e4c:57-58` explicitly sets `NO FORCE` | CONFIRMED (documentation/source) |
| Runtime keeps direct DML grants on tenant tables; a partial set of revokes exists | `d9c2e4b17f60:765-772`; `f0a7c3b91e4c:67` | CONFIRMED (source) |
| Legacy getters retain PUBLIC EXECUTE and are among four functions not owned by `clinicflow_definer` | G2 `:68-69`, `:82` | CONFIRMED (documentation) |
| `is_active_clinic_admin` and `guard_user_security_columns` are the other two non-definer-owned functions in the G2 ownership exception set | G2 `:69` | CONFIRMED (documentation) |

### C.5 Head function inventory relevant to identity

| Function | Head identity source | Source | Label |
|---|---|---|---|
| `app.current_user_id()` | GUC `app.current_user_id` | `a6fc060e752a:26-30` | CONFIRMED (source) |
| `app.current_clinic_id()` | GUC `app.current_clinic_id` | `a6fc060e752a:33-38` | CONFIRMED (source) |
| `app.is_active_clinic_admin(uuid)` | `app.trusted_user_id()` in upgrade body | `a21a00000001:32-47` | CONFIRMED (source) |
| `app.is_platform_admin()` | `app.trusted_user_id()` in upgrade body | `a21b00000001:29-41` | CONFIRMED (source) |
| `app.is_active_clinic_admin_for_clinic_context(uuid)` | `trusted_clinic_user_id()` + `trusted_staff_clinic_id()` | `b5c100000001:60-81` | CONFIRMED (source) |
| `app.platform_set_clinic_status(uuid,text,text)` | `app.current_user_id()` for the audit actor | `d9c2e4b17f60:548-562`, especially `:555` | CONFIRMED (source) |
| `app.guard_user_security_columns()` | Transaction-local guard GUC `app.allow_user_security_update`, not an identity getter | `b4e7c2a91d38:158-190`, especially `:172`; `d9c2e4b17f60:714-758` | CONFIRMED (source) |

**Fact:** at the reviewed head, `platform_set_clinic_status()` is the **only repository function body** identified by the Stage 0 dependency capture that still reads a legacy identity getter for authorization-adjacent output (the audit actor). Stage 0 S-04/S-05 reported exactly one function, `app.platform_set_clinic_status`, and S-16 confirms the `app.current_user_id()` actor write.

**Fact:** the authorization gate inside `platform_set_clinic_status()` is `app.is_platform_admin()`, whose head body uses `app.trusted_user_id()`. Therefore the authorization decision is trusted at head; the residual legacy read is the audit-attribution expression, not the authorization predicate. This is an attribution/provenance issue (V-06/F15/A-01), not a demonstrated authorization bypass inside that function.

### C.6 Head-state precision corrections (supersede older Stage 1 wording)

These corrections are recorded here because newer repository evidence supersedes parts of the Stage 1 investigation. The Stage 1 investigation is **not** edited.

| Older Stage 1 wording | Head-state correction | Source |
|---|---|---|
| `is_active_clinic_admin` is legacy-dependent (`CF_O12_LEGACY_CONTEXT_SECURITY_INVESTIGATION.md:109`, `:168`) | The head **upgrade** body uses `app.trusted_user_id()`. The downgrade body still contains the legacy call. The function remains non-definer-owned and non-definer-ACL-reviewed. | `a21a00000001:32-47` (upgrade), `:52-74` (downgrade); G2 `:69` |
| `is_platform_admin` may be listed among legacy readers | The head **upgrade** body uses `app.trusted_user_id()`. The downgrade body still contains the legacy call. | `a21b00000001:29-41` (upgrade), `:46-65` (downgrade) |
| `clinic_isolation` is `FOR ALL` on `id = current_clinic_id` | At head it is `FOR SELECT` with a membership subquery on `app.current_user_id()` and `status = 'active'`. | `ec102d445fbc:167-178` |
| `platform_admin_read_self` is a live legacy policy | It is **dropped** by `c2e8b47f1a63:134-136`. It must not be counted among the 33 live policies. | `c2e8b47f1a63:127-136` |
| `audit_isolation` retains a platform-admin branch | At head `audit_isolation` is clinic-only (`clinic_id = app.current_clinic_id() AND ... IS NOT NULL`). The platform branch exists only in the historical `ORIGINAL_AUDIT_POLICY` used for downgrade. | `c2e8b47f1a63:83-95` (head), `:127-129` (upgrade), `:157-159` (downgrade) |
| `is_active_clinic_admin_for_clinic_context` is used by policies | It is defined by B5 but **no policy uses it** at the reviewed head; membership write policies still call `is_active_clinic_admin(app.current_clinic_id())`. | `b5c100000001:60-94`; `b4e7c2a91d38:91-135` |

### C.7 Confirmed kind-continuity fact and its derived consequence

| Fact | Source | Label |
|---|---|---|
| `begin_clinic_context` deletes the user-context row and inserts a row with `kind='clinic'` | `a20000000001:228-249` | CONFIRMED (source) |
| `trusted_user_id()` returns a value only for `kind='user'` | `f0a7c3b91e46:254-267` | CONFIRMED (source) |
| The four A22 trusted policies (`users_read_self`, `users_update_self`, `session_isolation`, `token_isolation`) use `app.trusted_user_id()` only | `a22g10000001:49-94` | CONFIRMED (source) |
| After clinic binding, `trusted_user_id()` therefore returns NULL for that backend | Derived directly from the two confirmed facts above | **DERIVED FROM CONFIRMED SOURCE FACTS; runtime behavior not executed** |
| The `users` self-read/self-update policies therefore deny in clinic context unless a kind-aware helper is used | Derived from A22 + kind filter | **DERIVED; runtime behavior UNKNOWN — NOT RUNTIME-VERIFIED** |
| Membership write policies call `is_active_clinic_admin(app.current_clinic_id())`, whose head body uses `trusted_user_id()`; after clinic binding that helper's identity argument is NULL | `b4e7c2a91d38:91-135`; `a21a00000001:32-47`; `a20000000001:228-249` | **DERIVED; runtime behavior UNKNOWN — NOT RUNTIME-VERIFIED** |

**Design significance (interpretation):** the kind transition at clinic binding is the core continuity problem behind F-01/R-01. The repository already contains the kind-aware pieces (`trusted_clinic_user_id()`, `trusted_staff_clinic_id()`, `is_active_clinic_admin_for_clinic_context()`), but the head policy set does **not** use them. The Stage 1 register records the design resolution (`TRUSTED_USER()` kind-aware continuity; R-01) but implementation is **NOT DONE**. This document treats the gap as **design-resolved, not implemented**.

> **Caution.** The derived membership-write consequence is a **functional/authorization-continuity risk hypothesis**, not a confirmed runtime failure and not an exploit. It must be validated on an authorized disposable database before any claim. It does not establish a cross-tenant access path.

### C.8 Deployed-state unknowns

The following are **UNKNOWN** and are not inferred from repository absence:

- production PostgreSQL provider/version/HA/topology/settings;
- production role memberships, grants, ACLs, and `proacl` values;
- production function/policy definitions and drift from repository head;
- production RLS/forced-RLS state;
- production pooler/session-reset behavior;
- production `search_path`, `statement_timeout`, `transaction_timeout`, and connection limits;
- production query routing between runtime, platform, auth, worker, and public credentials.

---

## D. The 33-policy reconciliation at head

### D.1 Reconciliation statement

At the reviewed head, the live policy set is reconciled exactly as:

**27 legacy-dependent + 4 trusted-getter-dependent + 2 auth-worker outbox = 33 policies.**

This is the count recorded by O12 Stage 0 (S-06/S-07) and the G2 baseline (`CF_SEC_1_C_G2_EVIDENCE_REPORT.md:55-57`). The repository migration cross-check is consistent but is **not** runtime-authoritative; the database is authoritative only with deployed catalog evidence, which is unavailable.

### D.2 Full 33-policy inventory

The “Legacy” label means the policy predicate references `app.current_user_id()` and/or `app.current_clinic_id()` directly or through a helper that still depends on them. “Trusted” means the predicate references `app.trusted_user_id()` directly. The worker policies use neither identity getter.

| # | Policy | Table | Command | Identity dependency | Role | Source |
|---:|---|---|---|---|---|---|
| 1 | `users_read_self` | `users` | SELECT | Trusted `app.trusted_user_id()` | `clinicflow_app` | `a22g10000001:49-58` |
| 2 | `users_update_self` | `users` | UPDATE | Trusted `app.trusted_user_id()` | `clinicflow_app` | `a22g10000001:60-70` |
| 3 | `session_isolation` | `auth_sessions` | ALL | Trusted `app.trusted_user_id()` | `clinicflow_app` | `a22g10000001:72-82` |
| 4 | `token_isolation` | `auth_tokens` | ALL | Trusted `app.trusted_user_id()` | `clinicflow_app` | `a22g10000001:84-94` |
| 5 | `auth_worker_outbox_select` | `notification_outbox` | SELECT | Worker predicate; no identity getter | `clinicflow_auth_worker` | `f0a7c3b91e49:432-441` |
| 6 | `auth_worker_outbox_update` | `notification_outbox` | UPDATE | Worker predicate; no identity getter | `clinicflow_auth_worker` | `f0a7c3b91e49:442-450` |
| 7 | `clinic_isolation` | `clinics` | SELECT | Legacy `app.current_user_id()` in membership subquery | `clinicflow_app` | `ec102d445fbc:167-178` |
| 8 | `branch_isolation` | `clinic_branches` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:182-193` |
| 9 | `counter_isolation` | `clinic_counters` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:196-208` |
| 10 | `settings_isolation` | `clinic_settings` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:226-238` |
| 11 | `doctor_isolation` | `doctors` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:241-253` |
| 12 | `patient_isolation` | `patients` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:256-268` |
| 13 | `service_isolation` | `services` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:271-283` |
| 14 | `schedule_isolation` | `doctor_schedules` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:286-298` |
| 15 | `doctor_service_isolation` | `doctor_services` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:301-313` |
| 16 | `exception_isolation` | `schedule_exceptions` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:316-328` |
| 17 | `appointment_isolation` | `appointments` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:331-343` |
| 18 | `history_isolation` | `appointment_status_history` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:346-358` |
| 19 | `invoice_isolation` | `invoices` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:361-373` |
| 20 | `invoice_item_isolation` | `invoice_items` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:376-388` |
| 21 | `payment_isolation` | `payments` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:391-403` |
| 22 | `refund_isolation` | `refunds` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:406-418` |
| 23 | `queue_isolation` | `queue_entries` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:421-433` |
| 24 | `outbox_isolation` | `notification_outbox` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:436-448` |
| 25 | `notification_isolation` | `notifications` | ALL | Legacy `app.current_clinic_id()` | `clinicflow_app` | `ec102d445fbc:451-463` |
| 26 | `membership_select` | `clinic_memberships` | SELECT | Legacy user OR clinic getters | `clinicflow_app` | `b4e7c2a91d38:81-89` |
| 27 | `membership_insert` | `clinic_memberships` | INSERT | Legacy clinic getter + `is_active_clinic_admin()` helper | `clinicflow_app` | `b4e7c2a91d38:91-108` |
| 28 | `membership_update` | `clinic_memberships` | UPDATE | Legacy clinic getter + `is_active_clinic_admin()` helper | `clinicflow_app` | `b4e7c2a91d38:110-124` |
| 29 | `membership_delete` | `clinic_memberships` | DELETE | Legacy clinic getter + `is_active_clinic_admin()` helper | `clinicflow_app` | `b4e7c2a91d38:126-135` |
| 30 | `audit_isolation` | `audit_logs` | ALL | Legacy clinic getter only (head) | `clinicflow_app` | `c2e8b47f1a63:83-95`, `:127-129` |
| 31 | `idempotency_scope` | `idempotency_keys` | ALL | Legacy user and clinic getters | `clinicflow_app` | `ec102d445fbc:540-557` |
| 32 | `impact_isolation` | `availability_impacts` | ALL | Legacy clinic getter | `clinicflow_app` | `f0a7c3b91e4c:70-76`, `:173` |
| 33 | `notification_read_isolation` | `notification_reads` | ALL | Legacy clinic OR user getters | `clinicflow_app` | `f0a7c3b91e4c:73-76`, `:192-194` |

### D.3 Reconciliation checks

| Check | Result |
|---|---|
| Trusted-getter policies | 4 (`users_read_self`, `users_update_self`, `session_isolation`, `token_isolation`) |
| Auth-worker outbox policies | 2 (`auth_worker_outbox_select`, `auth_worker_outbox_update`) |
| Legacy-dependent policies | 27 |
| Total | 33 |
| Dropped policy excluded | `platform_admin_read_self` dropped by `c2e8b47f1a63:134-136`; not counted |
| Historical duplicate excluded | `membership_isolation`, `platform_admin_isolation`, and the legacy versions of the four trusted policies are replaced/dropped; not counted as live |
| `audit_isolation` branch correction | Head is clinic-only; the platform branch is historical downgrade SQL only |
| `clinic_isolation` correction | Head is `FOR SELECT` with a membership subquery on `app.current_user_id()`; it is not `id = app.current_clinic_id()` |

### D.4 What this reconciliation does and does not establish

**Establishes:**
- a complete, source-cited inventory of the 33 live policies at the reviewed head;
- the exact split between legacy, trusted, and worker policies;
- the exclusions and head-state corrections that prevent double counting.

**Does not establish:**
- that the deployed database actually has these 33 policies;
- that any of the 27 legacy policies is exploitable;
- that any policy rewrite has been implemented or tested;
- that O12, G1 or G2 is closed;
- any authorization to implement.

> **Explicit statement.** Completing this inventory does **not** authorize implementation, does **not** make the design approved, does **not** close O12/G1/G2, and does **not** prove tenant isolation.

---

## E. Threat and scenario classification

Threat identifiers are reused from the Stage 1 investigation where available (`CF-O12-T1`–`T4`, `T7`–`T9`). The inspected Stage 1 excerpt did not contain distinct `T5`/`T6` content; none is invented here.

### E.1 Assets and trust boundaries

| Asset | Why it matters | Current boundary |
|---|---|---|
| Tenant rows (patients, appointments, invoices, payments, etc.) | Cross-tenant read/write is a critical isolation failure | RLS policies; 27 still keyed to legacy GUC getters |
| Identity and session rows (`users`, `auth_sessions`, `auth_tokens`) | Account takeover / session forgery | 4 trusted policies; kind-continuity gap in clinic context |
| Audit rows (`audit_logs`) | Non-repudiation and attribution | Clinic-only RLS; definer write path; actor currently legacy in F15 |
| Idempotency keys | Replay / duplicate-effect control | Legacy user/clinic policy |
| Request-context ledger (`app_private.request_context`) | Trusted-identity source | Definer-owned; backend-bound; expiring; nonce cleanup |
| Database roles/grants | Who can call getters and read tables | Runtime NOBYPASSRLS; definer BYPASSRLS; public role allowlist |

### E.2 Confirmed facts (not threats by themselves)

| ID | Confirmed fact | Source | Label |
|---|---|---|---|
| F-01 | Legacy getters are invoker, PUBLIC-executable, and return caller-set GUC values | Stage 0 S-01/S-13; `a6fc060e752a:26-38` | CONFIRMED |
| F-02 | 27/33 policies depend on legacy getters; 4 use trusted getters; 2 worker policies use neither | Stage 0 S-06/S-07; Section D | CONFIRMED |
| F-03 | Trusted getters ignore caller-set GUCs and read only the ledger | Stage 0 S-14/S-15 | CONFIRMED |
| F-04 | The only head function body reading a legacy identity getter is `platform_set_clinic_status()` for the audit actor | Stage 0 S-04/S-05/S-16; `d9c2e4b17f60:555` | CONFIRMED |
| F-05 | Authorization inside `platform_set_clinic_status()` is `is_platform_admin()`, whose head body uses `trusted_user_id()` | `d9c2e4b17f60:471-562`; `a21b00000001:29-41` | CONFIRMED |
| F-06 | `is_active_clinic_admin()` head body uses `trusted_user_id()`; it is not definer-owned at the G2 baseline | `a21a00000001:32-47`; G2 `:69` | CONFIRMED |
| F-07 | `begin_clinic_context` changes ledger kind from `user` to `clinic` | `a20000000001:228-249` | CONFIRMED |
| F-08 | `trusted_user_id()` is kind-`user` only; `trusted_clinic_user_id()` is kind-`clinic` only; `trusted_staff_clinic_id()` excludes `public` | `f0a7c3b91e46:254-267`; `b5c100000001:36-51`; `a20000000001:293-308` | CONFIRMED |
| F-09 | No policy uses `is_active_clinic_admin_for_clinic_context()` at head | `b5c100000001:60-94`; policy inventory Section D | CONFIRMED (source) |
| F-10 | RLS is enabled but not forced; definer bypasses RLS; runtime does not | G2 `:55-57`; `d9c2e4b17f60:595-610`; `b1d4f6a90c72:78` | CONFIRMED |

### E.3 Plausible threats (mechanism plausible; reachability not proven)

| ID | Threat | Mechanism | Evidence | Status |
|---|---|---|---|---|
| CF-O12-T1 | Clinic-context substitution | A DB principal able to execute SQL/`set_config` in the runtime session sets a valid clinic UUID; legacy policy predicates trust it | Stage 0 S-13; `a6fc060e752a:33-38`; 19 clinic-keyed policies | **PLAUSIBLE (DB principal); NOT PROVEN (external HTTP)** |
| CF-O12-T2 | Actor substitution | Same capability sets a valid user UUID; legacy actor/identity reads trust it | Stage 0 S-13; `a6fc060e752a:26-30`; `platform_set_clinic_status` actor | **PLAUSIBLE (DB principal); NOT PROVEN (external HTTP)** |
| CF-O12-T3 | Role substitution | Crafted context changes membership/role predicate outcomes | `b4e7c2a91d38:81-135`; `a21a00000001:32-47` | **PLAUSIBLE (DB principal); NOT PROVEN** |
| CF-O12-T4 | Session contamination | Pooled backend reuses unexpired context or stale GUC state | `backend/app/db/session.py:157-237`, `:265-306`; pool behavior UNKNOWN | **NOT PROVEN** |
| CF-O12-T7 | Privileged-function trust | Definer function uses a legacy getter for an authorization-adjacent value | `d9c2e4b17f60:555` | **PLAUSIBLE (DB principal); NOT PROVEN (external HTTP)** |
| CF-O12-T8 | RLS bypass / incomplete enforcement | BYPASSRLS owner, no FORCE RLS, direct DML grants, or definer path bypasses policy intent | G2 `:55-57`; `d9c2e4b17f60:765-772`; `f0a7c3b91e4c:67` | **PARTIALLY CONFIRMED (configuration facts); impact NOT PROVEN** |
| CF-O12-T9 | Audit attribution manipulation | Caller influences the legacy user context before a privileged action writes the actor | `d9c2e4b17f60:548-562`; Stage 0 S-16 | **PLAUSIBLE (DB principal); NOT PROVEN** |

### E.4 Unproven scenarios (explicitly not claimed)

| Scenario | Status | Why not claimed |
|---|---|---|
| External HTTP request can set `app.current_user_id` or `app.current_clinic_id` | **NOT PROVEN** | No request-controlled `set_config` endpoint or SQL-injection path was identified in inspected code |
| Cross-tenant read/write is reachable by an unauthenticated or ordinary HTTP caller | **NOT PROVEN** | Requires a DB-capability path and controlled testing that was not executed |
| Generic SQL injection exists in the application | **NOT PROVEN** | Not established by the inspected source; no such path is asserted |
| Pool contamination is occurring | **NOT PROVEN** | Transaction-local GUCs and ledger cleanup are present; production pooler behavior is UNKNOWN |
| `platform_set_clinic_status` authorization can be bypassed by the legacy actor read | **NOT PROVEN / implausible on current source** | Its gate is trusted `is_platform_admin()`; the legacy read is attribution, not the gate |
| Deployed production matches repository head | **UNKNOWN** | No deployed catalog evidence |

### E.5 Derived continuity risk (hypothesis, not a threat claim)

The kind transition at clinic binding (F-07/F-08) implies that, **if** the application performs a `users` self-read/self-update or a membership admin write **after** `begin_clinic_context` in the same backend, then:

- `users_read_self` / `users_update_self` use `trusted_user_id()` (kind `user`) and return no row/deny;
- `is_active_clinic_admin(app.current_clinic_id())` calls `trusted_user_id()` (kind `user`) and therefore sees a NULL user argument, so the admin predicate denies.

This is a **fail-closed functional/authorization-continuity risk**, not an access-widening path. It is **DERIVED FROM CONFIRMED SOURCE FACTS** and is **NOT RUNTIME-VERIFIED**. It must be tested on an authorized disposable database before any claim about user-visible impact. It is the concrete reason the design in Sections G–I uses kind-aware helpers.

---

## F. Design objectives, invariants, non-goals, and inherited constraints

### F.1 Design objectives

1. Make the trusted ledger the **only** source of authorization identity for protected database operations.
2. Preserve legitimate staff/patient/admin flows and tenant semantics during the transition.
3. Fail closed on absent, expired, ambiguous, or kind-mismatched context.
4. Remove caller-settable GUC values from protected authorization and audit attribution.
5. Keep the change reversible with a rehearsed downgrade and catalog evidence.
6. Avoid privilege expansion and avoid granting trusted primitives to roles that do not need them.
7. Keep audit attribution consistent with the identity used for authorization.

### F.2 Proposed invariants (design targets, not verified properties)

| ID | Invariant | Status |
|---|---|---|
| I-01 | Protected authorization and tenant predicates derive only from a backend-bound, unexpired, proof-established ledger row | PROPOSED; not implemented/proven |
| I-02 | Missing/expired/ambiguous/kind-mismatched context denies; no fallback to a caller-set GUC | PROPOSED; not implemented/proven |
| I-03 | Every protected operation has fresh, server-controlled, non-reusable operation context (owner-approved `V11-G1` policy) | POLICY CONFIRMED; technical closure OPEN |
| I-04 | Legacy compatibility helpers do not authorize protected operations through caller-controlled GUCs (owner-approved `V11-C1` policy) | POLICY CONFIRMED; implementation OPEN |
| I-05 | Kind-aware user identity continuity across user→clinic binding (`TRUSTED_USER()` design) | DESIGN RESOLVED (R-01/F-01); NOT IMPLEMENTED |
| I-06 | Policy rewrite preserves command, role, and tenant semantics; no widening | PROPOSED |
| I-07 | Identity primitives are least-privilege, explicitly granted, and not PUBLIC-executable | PROPOSED; legacy getters currently PUBLIC |
| I-08 | Audit actor resolves to the same trusted identity used for authorization (`F15-1`/`A01-1` policy) | POLICY CONFIRMED; enforcement OPEN |
| I-09 | Context lifecycle is transaction-local, bounded, nonce-bound, and cleanup-failure-safe | PARTIALLY IMPLEMENTED; runtime evidence UNKNOWN |
| I-10 | Cutover is a single reviewed migration sequence with a rehearsed reverse downgrade | PROPOSED; F-09 acceptance PENDING |

### F.3 Non-goals

- Closing O12, G1, G2, D7, I1-B or I1-C.
- Enabling the tenant worker or deciding the worker trust boundary (F-11).
- Deciding the public-write / R-05 / N-04 product/security choice.
- Adopting `actor_snapshot` or deciding audit snapshot fields (B-02/V-01).
- Deciding FORCE RLS adoption or the O10 patient residual (G2-20).
- Resolving the missing dashboard audit.
- Changing WP1 D1–D7, I4 Option A, or I5 two-limit semantics.
- Changing any source, migration, database, grant, policy, role, or test.

### F.4 Inherited owner-approved policy constraints

The Stage 1 register records the following owner-confirmed policy/design labels. They constrain any future implementation; they do **not** authorize it and they do **not** establish technical closure.

| Label | Constraint relevant to this design | Source |
|---|---|---|
| `V11-G1` | Strict operation-level freshness; an earlier unexpired context must not authorize or attribute a later protected operation | `CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md:302` |
| `V11-T1` | PG16 XID binding is an additional layer only, using `pg_current_xact_id_if_assigned()`, fail-closed on absence/ambiguity; not a substitute for freshness | Register `:303` |
| `V11-C1` | Legacy compatibility helpers must be removed from protected paths or strictly isolated; no caller-GUC fallback | Register `:304` |
| `V11-R1` | READ COMMITTED; next-operation revocation with in-flight completion; `clock_timestamp()` expiry; old-generation invalidation requires fresh proof | Register `:287`, `:360` |
| `A01-1` | Four-identity policy approved: JWT `sub`, trusted ledger identity, platform-admin identity, audit actor; enforcement form still pending | Register `:306`, `:288` |
| `F15-1` | F15 audit actor must derive from the same validated trusted identity used for platform authorization | Register `:307`, `:362` |
| `72C-1` | Harness design approved; execution blocked pending separate authorization | Register `:308`, `:289` |

> These are **policy/design inputs**, not implementation approval. V-11 technical closure, A-01 enforcement, F15 cutover, and 72c execution remain open/blocked per the register.

---

## G. Proposed cutover architecture and phase sequence

### G.1 Options considered (proposal only)

| Option | Description | Strengths | Weaknesses / risks | Disposition |
|---|---|---|---|---|
| A | Redefine the legacy getters in place to delegate to the trusted getters | Minimal caller churn; any missed caller fails closed against the ledger | Keeps 27 policies semantically dependent on the legacy names; changes the meaning of `current_user_id()` for pre-clinic paths; does not fix kind continuity; delegation/ownership/INVOKER details need review | **PROPOSED AS DEFENSE-IN-DEPTH, NOT AS THE PRIMARY CUTOVER** |
| B | Rewrite all 27 policies, update the F15 actor, add explicit grants, then revoke PUBLIC | Removes legacy dependency from the policy surface | Large blast radius; needs complete caller/lifecycle inventory; high risk of breaking legitimate flows; rollout complexity | **PROPOSED ONLY WITH FULL PREREQUISITES AND OWNER APPROVAL** |
| C | Hybrid phased cutover: lifecycle completeness → kind-aware helpers → policy groups → function actor → legacy delegation → explicit grants/revoke → verification/rollback | Reduces per-step blast radius; each phase can be gated and reversed; preserves auditability | More steps; requires strong change control and evidence capture at each phase | **RECOMMENDED DESIGN SHAPE (PROPOSED, NOT APPROVED)** |

### G.2 Proposed phase sequence

| Phase | Objective | Entry condition | Exit evidence | Stop condition |
|---|---|---|---|---|
| P0 | Confirm deployed baseline and caller inventory | Owner authorization for read-only/deployed evidence | Catalog snapshot; caller manifest/registry; route→context inventory | Missing deployed evidence or missing caller inventory |
| P1 | Close lifecycle coverage gaps | Route inventory exists | Every tenant-touching route establishes proof-bound context before queries; GUC-only compatibility paths identified | Any protected route without trusted context |
| P2 | Implement kind-aware identity helpers | Owner approves helper scope | `TRUSTED_USER()` / clinic-context helper semantics proven on disposable DB | Kind ambiguity or widening |
| P3 | Rewrite policy groups | P1–P2 evidence accepted | Policy predicates and ACL hashes match approved target; no widening | Any policy fails semantic equivalence review |
| P4 | Cut over F15 actor and remaining function readers | A-01/F15 enforcement form approved | `platform_set_clinic_status` actor uses trusted identity; forged-GUC differential fails closed | Actor mismatch or stale-context authorization |
| P5 | Delegate legacy getters (defense-in-depth) | P3–P4 accepted | Legacy names fail closed when ledger is absent/expired | Any caller depends on caller-GUC authority |
| P6 | Revoke PUBLIC and apply explicit grants | P3–P5 accepted; grant set owner-approved | `proacl`/`has_function_privilege` evidence for every role; no owner-only breakage | Missing post-revoke grant set |
| P7 | Verification and rollback rehearsal | P6 complete | Full test matrix, catalog hashes, downgrade→upgrade rehearsal | Any test failure or hash mismatch |

### G.3 Sequencing rules

1. **Do not revoke PUBLIC standalone.** Stage 0 §4.1/S-01 establishes that a bare revoke would leave only the function owner able to execute, breaking 27 policies and legitimate operations.
2. **Rewrite policies before revoking** the getters they call, or perform the policy rewrite and grant change in one reviewed transaction with a verified downgrade.
3. **Do not grant trusted primitives to new roles** without a caller inventory and owner approval. Worker/public grants are explicitly **UNKNOWN** and must not be guessed.
4. **Do not use GUC-only compatibility sessions** for protected operations. The V-11/B-01 concern is that a stale unexpired ledger row could otherwise authorize a later operation without fresh proof.
5. **Do not treat `trusted_clinic_id()` as a tenant-table predicate by default.** It accepts `kind='public'`; tenant-table policies should use the staff-scoped getter (`trusted_staff_clinic_id()`) unless the public context is explicitly intended and separately authorized.
6. **Keep the audit actor and the authorization identity linked** (F15-1/A01-1). Do not source the actor from a client value or a legacy GUC.

---

## H. Policy-level rewrite design (proposed)

### H.1 Rewrite principles

- Preserve each policy's `FOR` command, target role (`clinicflow_app`), and tenant semantics.
- Replace the legacy getter with the narrowest trusted getter appropriate to the intended context kind.
- Add explicit `IS NOT NULL` fail-closed guards to both `USING` and `WITH CHECK` where the policy is writable.
- Do not broaden a policy from `clinic_id = ...` to a helper that also accepts `kind='public'`.
- Keep `scope = 'global'` idempotency behavior only if the owner confirms it; otherwise fail closed for missing identity.
- Do not add a platform-admin read branch to `audit_isolation`; use a definer read path if platform audit reads are required.

### H.2 Getter-selection matrix (proposed)

| Intended context | Proposed getter | Why |
|---|---|---|
| Staff tenant tables (clinic-scoped read/write) | `app.trusted_staff_clinic_id()` | Requires `kind IN ('user','clinic')`; excludes `public`; requires both user and clinic non-null |
| Clinic-bound user identity (staff self-row, membership admin helper) | `app.trusted_clinic_user_id()` | Requires `kind='clinic'`; returns the user bound to the clinic context |
| Kind-aware user identity across user→clinic transition (`users` self policies) | `TRUSTED_USER()` design helper (kind-aware) | Preserves self-read/self-update continuity approved under R-01/F-01; not implemented |
| Auth-session/token self rows (user context) | `app.trusted_user_id()` | Existing A22 design; auth operations run in user context per R-01 |
| Membership admin check in clinic context | `app.is_active_clinic_admin_for_clinic_context(clinic_id)` | Re-reads live membership and clinic status; uses clinic-context helpers |
| Platform authorization | `app.is_platform_admin()` | Head body already trusted |
| Platform audit actor | Same trusted identity used for authorization | F15-1/A01-1 policy; enforcement form pending |

### H.3 Policy-by-policy target (proposed)

| Policy group | Current legacy source | Proposed target | Notes |
|---|---|---|---|
| `clinic_isolation` | `current_user_id()` membership subquery (`ec102d445fbc:167-178`) | `TRUSTED_USER()` membership subquery with active status | Must work in user context (clinic list before selection) and clinic context |
| 18 simple clinic tables (`branch` … `notification`) | `current_clinic_id()` (`ec102d445fbc:182-463`) | `trusted_staff_clinic_id()` with `IS NOT NULL` | Excludes public context; preserves tenant scope |
| `membership_select` | user OR clinic legacy (`b4e7c2a91d38:81-89`) | `TRUSTED_USER()` OR `trusted_staff_clinic_id()`, both non-null | Preserves self + clinic visibility |
| `membership_insert` | self-patient OR clinic-admin (`b4e7c2a91d38:91-108`) | self-patient via `TRUSTED_USER()`; admin via `is_active_clinic_admin_for_clinic_context(trusted_staff_clinic_id())` | Do not widen the patient branch |
| `membership_update` / `membership_delete` | clinic-admin (`b4e7c2a91d38:110-135`) | `is_active_clinic_admin_for_clinic_context(trusted_staff_clinic_id())` | Fail closed when clinic context absent |
| `audit_isolation` | clinic-only legacy (`c2e8b47f1a63:83-95`) | `trusted_staff_clinic_id()` with `IS NOT NULL` | No platform branch; F15 definer write remains separate |
| `idempotency_scope` | user/clinic legacy (`ec102d445fbc:540-557`) | `TRUSTED_USER()` for user scope; `trusted_staff_clinic_id()` for clinic scope; owner decision on `global` | Preserve exact scope-string semantics |
| `impact_isolation` | clinic legacy (`f0a7c3b91e4c:70-76`, `:173`) | `trusted_staff_clinic_id()` with `IS NOT NULL` | Same tenant semantics |
| `notification_read_isolation` | clinic OR user legacy (`f0a7c3b91e4c:73-76`, `:192-194`) | `trusted_staff_clinic_id()` OR `TRUSTED_USER()`, both non-null | Preserve self-read behavior |
| `users_read_self` / `users_update_self` | trusted `trusted_user_id()` (`a22g10000001:49-70`) | `TRUSTED_USER()` kind-aware | R-01 design resolution; owner approval pending |
| `session_isolation` / `token_isolation` | trusted `trusted_user_id()` (`a22g10000001:72-94`) | Retain `trusted_user_id()` per R-01 | Do not change without owner approval |
| `auth_worker_outbox_*` | Worker predicate (`f0a7c3b91e49:432-450`) | No change proposed | Separate worker trust boundary (F-11) |

### H.4 Semantic-equivalence review requirements

For every rewritten policy, the implementation review must record:

- the exact old and new predicate text;
- the exact command and role;
- the context kind(s) under which the policy is expected to match;
- a positive and a negative test for each kind;
- confirmation that no `kind='public'` context can satisfy a staff tenant policy;
- confirmation that a NULL/expired/ambiguous identity denies;
- confirmation that the change does not broaden the patient self-insert or admin paths.

---

## I. Function, privilege, and grant design (proposed)

### I.1 Function dispositions

| Function | Proposed disposition | Rationale | Status |
|---|---|---|---|
| `app.current_user_id()` | Convert to a fail-closed compatibility read or retire after all callers/policies move | Legacy getter is the trust-boundary weakness; bare revoke is unsafe | PROPOSED; owner decision needed |
| `app.current_clinic_id()` | Same as above | Same | PROPOSED |
| `app.trusted_user_id()` | Keep; use for auth/user-context identity | Existing trusted primitive | NO CHANGE PROPOSED |
| `app.trusted_clinic_id()` | Keep for public-aware clinic reads; do not use as a default staff tenant predicate | Accepts `kind='public'` | NO CHANGE PROPOSED |
| `app.trusted_staff_clinic_id()` | Use for staff tenant-table policies | Excludes public; requires user+clinic | PROPOSED USE |
| `app.trusted_clinic_user_id()` | Use for clinic-bound user identity and admin helper | Kind=`clinic` | PROPOSED USE |
| `TRUSTED_USER()` (design helper) | Implement kind-aware user identity for `users` self policies | Resolves R-01/F-01 continuity | **DESIGN ONLY; NOT IMPLEMENTED** |
| `app.is_active_clinic_admin(uuid)` | Migrate membership write policies to `is_active_clinic_admin_for_clinic_context`, then decide D4 (retire or re-own) | Head body trusted but kind-`user` only; owner is not definer | PROPOSED; D4 PENDING |
| `app.is_platform_admin()` | Keep; head body trusted | Authorization gate is already trusted | NO CHANGE PROPOSED |
| `app.is_active_clinic_admin_for_clinic_context(uuid)` | Use in clinic-context admin policies | Re-reads membership and clinic status | PROPOSED USE |
| `app.platform_set_clinic_status(...)` | Replace legacy actor with trusted identity; enforce same-operation freshness and four-identity linkage | Fixes V-06/F15 attribution | PROPOSED; F15/A-01 OPEN |
| `app.guard_user_security_columns()` | Keep INVOKER; keep separate guard GUC | Not an identity getter; E2 errata says INVOKER default; DEFINER requires separate justification | NO CHANGE PROPOSED |
| `app.begin_*` / `app.end_request_contexts` | Keep definer-owned, pinned search_path, existing grants | Lifecycle primitives | NO CHANGE PROPOSED |

### I.2 Ownership normalization (proposed, not authorized)

| Object | Head ownership fact | Proposed review | Risk |
|---|---|---|---|
| `app.current_user_id()`, `app.current_clinic_id()` | Test-admin-owned at G2 baseline | Re-own to `clinicflow_definer` or document an approved alternative | Owner change can alter function semantics and ACL inheritance |
| `app.guard_user_security_columns()` | Test-admin-owned at G2 baseline | Re-own only with a reviewed reason; keep INVOKER | A definer trigger function would change `current_user` semantics |
| `app.is_active_clinic_admin(uuid)` | Test-admin-owned at G2 baseline | Re-own to definer only if D4 selects that path | Must not change the identity source accidentally |

> Ownership changes are database privilege changes and are **not** authorized by this document. They require a separate reviewed migration and ACL evidence.

### I.3 Proposed post-cutover EXECUTE matrix

The exact post-revoke grant set is an **open owner decision** (`D3`/post-revoke grant set). The table below is a **proposal**, not an approval.

| Principal | Legacy getters after cutover | Trusted getters | `TRUSTED_USER()` | Admin helpers | Notes |
|---|---|---|---|---|---|
| `clinicflow_app` (group) | Explicit EXECUTE only if still needed by a reviewed caller; otherwise none | Existing explicit grants | Proposed grant | Existing grants for B5 helpers | Runtime inherits through membership |
| `clinicflow_rls_runtime` | Same as above | Existing explicit grants | Proposed grant | Existing grants | NOBYPASSRLS |
| `clinicflow_auth` | Explicit EXECUTE only if a reviewed auth path needs it | Existing explicit grants | Proposed grant | Not proposed | Auth uses user context |
| `clinicflow_platform` | Explicit EXECUTE only if a reviewed platform path needs it | Existing explicit grants | Proposed grant | Not proposed | F12–F15 use definer |
| `clinicflow_auth_worker` | **UNKNOWN** | **No grant observed** | **Not proposed** | **Not proposed** | F-11 worker boundary open |
| `clinicflow_public` | **No grant proposed** | **No grant observed** | **No grant proposed** | **No grant proposed** | Only the 3-function public allowlist |
| PUBLIC | **REVOKE proposed** | Already revoked | Revoke | Already revoked | Bare revoke unsafe until policies/callers are ready |

### I.4 Mandatory grant evidence before any revoke

Before a PUBLIC revoke or any grant change is proposed for execution, the following must be captured on an authorized disposable database and recorded:

1. `proacl` and `has_function_privilege` for every role in the matrix above.
2. Policy predicate catalog for all 33 policies.
3. Function definitions (`pg_get_functiondef`) for legacy getters, trusted getters, admin helpers, and F15.
4. Role attributes (`rolsuper`, `rolbypassrls`, `rolinherit`, memberships).
5. A before/after SHA-256 hash and timestamp for each artifact.
6. A negative test proving a caller without the grant fails closed, and a positive test proving each intended caller still works.

---

## J. Application and session lifecycle design (proposed)

### J.1 Authenticated tenant request (current and proposed)

Current sequence (confirmed source):

1. Verified token identity is derived from the JWT only (`deps.py:53-79`).
2. Proof-bound `app.begin_request_context` runs; failure raises `AUTH_CONTEXT_REQUIRED` before any tenant query (`deps.py:123-145`).
3. `set_trusted_user_context` caches the proof/nonce in memory; `set_user_context` dual-writes the legacy user GUC (`deps.py:134-137`).
4. `resolve_clinic` validates membership/profile and then calls `app.begin_clinic_context`; it caches the trusted clinic binding and dual-writes the clinic GUC (`tenancy.py:197-207`).
5. Teardown rolls back, deletes nonce-bound ledger rows, and closes (`deps.py:156-166`; `session.py:157-237`).

Proposed target:

- The ledger row, not the GUC, is the authority for every protected decision.
- The GUC write remains only as a compatibility mechanism until every policy and function is cut over; it must not be the authority.
- `TRUSTED_USER()` (or the applicable kind-aware helper) must preserve self-read/self-update continuity after clinic binding.
- Membership admin writes must use the clinic-context admin helper, not the kind-`user` helper.

### J.2 Platform request

Current sequence (confirmed source):

- `get_platform_db` establishes a proof-bound `begin_request_context` and dual-writes the user GUC (`deps.py:212-237`).
- `create_platform_request_session` is a separate factory that sets only the legacy GUC and does not establish a ledger row (`session.py:638-660`).
- The F15 function currently writes `app.current_user_id()` as the audit actor (`d9c2e4b17f60:555`).

Proposed target:

- No protected platform operation may rely on a GUC-only compatibility session.
- The F15 actor must use the same trusted identity as the authorization gate.
- Same-operation freshness (V11-G1) and four-identity enforcement (A01-1) must be implemented and validated before the cutover is claimed.
- The legacy `create_platform_request_session` path must be inventoried; if any protected caller uses it, it must be removed from the protected path or strictly isolated (V11-C1).

### J.3 Worker request

- `clinicflow_auth_worker` has the two outbox policies and no trusted-getter grant observed (Stage 0 §4.2).
- The tenant worker is treated as disabled/fail-closed by the Stage 1 design (F-11).
- This document proposes **no** worker context change and **no** worker grant. Enabling the worker requires a separate trusted worker-context design and owner decision.

### J.4 Public request

- `clinicflow_public` has no direct table/sequence/function privileges by default; it has schema USAGE and a three-function allowlist (`a1c0d1000001:71-95`, `:132-138`).
- `begin_public_session` resolves the slug through the public profile function and establishes a `kind='public'` ledger row (`a1c0d1000001:97-138`).
- Tenant-table policies must not treat `kind='public'` as staff context. This is why `trusted_staff_clinic_id()` is proposed for staff tables.
- Public write behavior / R-05 / N-04 remains an open product/security decision; this document does not change it.

### J.5 Session reset, pooling, and cleanup

Confirmed mechanisms:

- GUCs are transaction-local (`set_config(..., true)`; `session.py:68-77`).
- `RLSSession.after_begin` replays GUCs and re-establishes trusted context on a new backend (`session.py:265-306`).
- Cleanup is nonce-bound and uses an independent autocommit connection to persist even when the request transaction rolls back (`session.py:208-237`).
- Cleanup failure retains retry state; the bounded ledger TTL (≤5 minutes) is the fallback (`session.py:157-237`).

**UNKNOWN:** production pooler behavior, connection reuse across tenants, and whether any external pooler resets session state. These require runtime evidence and are not inferred.

### J.6 Failure handling requirements (proposed)

| Failure | Required outcome | Current mechanism |
|---|---|---|
| Missing/invalid proof cookie | Deny before tenant query | `deps.py:123-145` |
| Invalid/expired session, inactive user, expired context, context mismatch | Deny with `42501` | `begin_request_context` body |
| Missing/inactive membership or inactive clinic on clinic bind | Deny with `42501` | `begin_clinic_context` body |
| Kind mismatch (user getter in clinic context) | Deny/fail closed | Kind filters; derived consequence in Section C.7 |
| Ambiguous ledger rows | Reject as ambiguous (owner-approved V11-T1 requirement) | Not implemented |
| Cleanup failure | Do not mask request outcome; bounded TTL; retry state | `session.py:157-237` |
| Missing platform/auth/public DSN | Fail closed, no fallback to runtime credential | `session.py:331-344`, `:408-421` |

---

## K. Rollout, rollback, verification, open items, and owner decisions

### K.1 Rollout design (proposed)

1. **Single reviewed migration sequence.** Do not ship policy rewrites, function changes, and grant changes as unrelated ad hoc steps.
2. **DB-first rollback.** The Stage 1 design requires all-instance coordination and DB-first rollback (F-03/F-09 dependencies).
3. **Strict reverse downgrade.** Restore exact prior policy expressions, function bodies (including legacy getter bodies), and ACLs. F-09 owner risk acceptance is **PENDING**; the downgrade intentionally restores GUC-based authorization as a controlled recovery path.
4. **Rehearse upgrade → downgrade → upgrade** on a disposable database before production consideration.
5. **Recapture catalog evidence** after each phase and compare to the S-01/S-03/S-06/S-07 baseline with SHA-256 and timestamps.
6. **Do not roll back by weakening tests or grants.**

### K.2 Verification matrix (design requirements, not executed)

| Verification | Requirement | Status |
|---|---|---|
| No protected policy/function uses a caller-controlled identity getter | Static grep and catalog predicate review | NOT RUN |
| 27 rewritten policies preserve tenant semantics | Table-by-table positive/negative tests | NOT RUN |
| Forged GUC cannot authorize | N3/N4/N7 negatives and forged-GUC differential | NOT RUN |
| Cross-tenant matrix | All tenant tables, all roles | NOT RUN |
| Kind continuity | User→clinic self-read/self-update and admin writes | NOT RUN |
| F15 actor provenance | Same trusted identity as authorization; 72d | NOT EXECUTABLE UNTIL A-01/F15 CUTOVER |
| Stale-ledger compatibility | 72c harness | DESIGN APPROVED; EXECUTION BLOCKED |
| Pool reuse | N7n / pooler test | NOT RUN |
| Cleanup failure | Fault injection; TTL fallback | NOT RUN |
| No raw proof/token logging | Log capture | NOT RUN |
| Full CI security suites | Role-separated PostgreSQL; no skip/xfail | NOT RUN |

### K.3 Unavailable evidence and unresolved questions

| Item | Why it matters | Status | What would close it |
|---|---|---|---|
| Production PostgreSQL provider/version/HA/topology/settings | Determines timeout, pooling, and behavior assumptions | **UNKNOWN** | Owner/ops/provider evidence and authorized catalog snapshot |
| Deployed role memberships/grants/ACLs | Determines real caller capability | **UNKNOWN** | Read-only `pg_roles`/`pg_proc`/`pg_policy` snapshot |
| Deployed function/policy definitions vs repository | Drift risk | **UNKNOWN** | Catalog diff |
| Deployed RLS/FORCE RLS state | Bypass risk | **UNKNOWN** at deployment | Catalog evidence |
| Pooler/session reset behavior | Contamination risk | **NOT PROVEN** | Runtime pool test |
| External HTTP reachability of legacy GUC substitution | Exploitability | **NOT PROVEN** | Authorized security test; SQLi review |
| D7 durability/ack/fencing | Authoritative write outcome | **NOT PROVEN** | External D7 evidence |
| I1-B/I1-C enforcement | Gate trust | **NOT PROVEN** | Separate evidence |
| Post-revoke EXECUTE grant set | Avoid owner-only breakage | **PENDING OWNER DECISION** | Explicit role-by-role grant decision |
| D4 suspended-clinic semantics / `is_active_clinic_admin` disposition | Membership write behavior | **PENDING OWNER DECISION** | D4 decision |
| Worker trust boundary (F-11) | Worker enablement | **PENDING OWNER DECISION** | Separate worker design |
| Public write / R-05 / N-04 | Public route security | **PENDING OWNER DECISION** | Product/security decision |
| V-04 Option B / audit writer | Audit boundary | **NOT ACCEPTED / UNSELECTED** | Owner decision |
| V-01 `actor_snapshot` adoption | Audit display/history | **PENDING OWNER DECISION** | Adoption/field/retention decision |
| A-01 enforcement form / mismatch mapping / rejection audit | Four-identity closure | **OPEN** | Implemented enforcement and tests |
| V-11 technical closure | Same-operation freshness | **OPEN** | Engineering + evidence |
| F15 cutover | Platform actor | **UNAUTHORIZED / OPEN** | Approved migration and implementation |
| 72c execution | Stale-ledger harness | **BLOCKED** | Separate execution authorization |
| WP1 D5 rolled-back different-payload edge case | WP1 preclaim semantics | **UNRESOLVED / AWAITING OWNER APPROVAL** | Owner decision; not modified here |
| Missing dashboard audit | Audit traceability | **FILE NOT FOUND** | Locate or re-perform audit |

### K.4 Owner decisions required before implementation

| Decision | Question | Current state |
|---|---|---|
| D3 | Ledger-backed cutover + PUBLIC revoke, or documented legacy acceptance with compensating controls and review date? | **UNRESOLVED** |
| D4 | Migrate callers and retire `is_active_clinic_admin`, or re-own to definer? Decide suspended-clinic membership-write semantics. | **PENDING** |
| Post-revoke grant set | Which roles get explicit EXECUTE on legacy/trusted helpers after PUBLIC revoke? | **PENDING** |
| V-04 | Audit writer option (Option A/B) and caller migration | **NOT ACCEPTED / UNSELECTED** |
| B-02 / V-01 | Adopt `actor_snapshot`; fields, retention, display, labels | **PENDING** |
| T-02 / T-03 | Receptionist eligibility and admin-created-user semantics | **PENDING** |
| N-02 / N-04 | Caller manifest/registry/heartbeat; public-write decision | **OPEN** |
| F-09 | Rollback risk acceptance (reverse downgrade restores GUC authorization) | **NOT ACCEPTED** |
| F-11 | Worker disabled/fail-closed or separate trusted worker design | **NOT ACCEPTED** |
| G2 scope | G2 evidence scope and acceptance | **OPEN** |
| V-11 | Technical closure of freshness/invalidation | **OPEN** |
| A-01 | Enforcement form, mismatch mapping, rejection audit | **OPEN** |
| F15 | Platform actor cutover implementation | **UNAUTHORIZED** |
| 72c | Harness execution | **BLOCKED** |
| Production evidence | Provide/authorize deployed catalog and runtime evidence | **PENDING** |

### K.5 Implementation-readiness verdict

| Gate | State | Evidence |
|---|---|---|
| State 1 — design documentation consolidated | This Stage 2 document adds design detail only | This document |
| State 2 — architecture and owner decisions resolved | **NOT REACHED** | Open decisions in K.4; V-11/A-01/F15 open |
| State 3 — explicit implementation authorization | **NOT REACHED** | No owner authorization exists |
| O12 | **UNRESOLVED** | Stage 1 register; this document |
| G2 | **OPEN** | G2 report: 0 PASS, 3 FAIL, 3 PARTIAL, 1 BLOCKED, 13 NOT RUN |
| G1 | **NOT CLOSED** | Master plan Gate 1 NOT COMPLETE |
| D7 | **NOT PROVEN** | Stage 1/Stage 2 evidence gaps |
| I1-B / I1-C | **NOT PROVEN / NOT ASSERTED** | No enforcement evidence |

> **Final disposition.** This document is a design artifact only. It does not remediate O12, does not authorize migration or implementation, does not close O12/G1/G2, does not prove D7, does not assert I1-B/I1-C enforcement, and does not make ClinicFlow production-ready. The 33-policy inventory is complete as an inventory only; its completion does not authorize implementation and does not close O12/G1/G2.

### K.6 What must not be inferred from this document

- That a policy rewrite has been approved or scheduled.
- That any role will receive or lose a grant.
- That `TRUSTED_USER()` exists in the database.
- That the deployed production database matches the repository.
- That any threat is exploitable or non-exploitable in production.
- That the legacy getters can be revoked safely today.
- That O12, G1, G2, D7, I1-B or I1-C is closed.
- That any WP1 decision (including the rolled-back different-payload D5 edge case) is resolved.

---

**End of Stage 2 design document. O12 remains UNRESOLVED. G1/G2 remain NOT CLOSED. Implementation remains NOT AUTHORIZED.**
