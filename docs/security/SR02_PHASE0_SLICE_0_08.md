# SR-02 Phase 0, Slice 0.8 — Trusted Identity Architecture Readiness Review

**Status:** **COMPLETE** (architecture readiness review phase — read-only source inspection and documentation only).
**Date:** 2026-11-03
**Authorisation:** Phase 0.8 mission (owner-approved execution brief) with the authoritative clarification of 2026-11-03.
**Type:** Architecture readiness review. **No implementation, migration, role/grant/policy change, application-behaviour change, credential change, deployment or commit/push was performed in this slice.**
**Gate:** G2 remains **`PARTIAL`**.
**Migration head under review:** `d2e4f7a1b903` (SR-02 Phase 0.6). No migration was executed or changed in this phase.

---

## §1 Scope and safety statement

### 1.1 Mission

Phase 0.8 was commissioned to conduct a focused architecture-readiness review before implementing
Phase 1 of SR-02 Trusted Tenant Identity.

- Phase 0.7 is reported complete.
- Expected current Alembic head: `d2e4f7a1b903`.
- Phase 0.8 had to determine whether the approved trusted-context architecture is sufficiently
  specified, secure, testable, and ready for implementation.
- This is an architecture review and documentation phase only.
- **Phase 1 was not implemented.**

### 1.2 Safety constraints honoured (mission + authoritative clarification)

1. No production, staging or shared database was contacted.
2. No migration, schema change, permission change, production credential, or shared-database access
   was used or attempted.
3. Database inspection was optional for this phase and, not being necessary for the architecture
   assessment, was not repeated here; the migration head was not re-verified in this slice.
4. If any inspection command had required database writes, schema changes, permission changes,
   production credentials, or shared-database access, the phase would have stopped and reported the
   reason instead of working around it.
5. Read-only source inspection and documentation updates were permitted and used.
6. No downgrade, no weakening of security controls, no test alteration, no real patient data, no
   deploy, commit, push, or Phase 1 start.

### 1.3 Source-of-truth and reporting discipline used

Every design requirement was classified using the authorised set:
`VERIFIED IN SOURCE`, `DOCUMENTED ONLY`, `PROPOSED`, `NOT VERIFIED`, `NEEDS CLARIFICATION`, `BLOCKER`.
Approved N1–N20 and P1–P15 identifiers were preserved without reinterpretation; unspecified
requirements were recorded as `NEEDS CLARIFICATION` rather than invented.

---

## §2 Executive summary and final readiness verdict

### 2.1 Executive summary

The SR-02 investigation (architecture document) concluded that the database cannot distinguish an
app-established identity from an attacker-established one because it reads caller-settable PostgreSQL
custom GUCs (`app.current_user_id`, `app.current_clinic_id`) through `SECURITY INVOKER` getter
functions, and treats a caller-set value as authority.

Phase 0 containment (slices 0.0A/0.1/0.2/0.3/0.4/0.5/0.6) has since been implemented and verified on
the disposable database, closing the platform reach, password-hash oracle, guard-flag bypass,
session-injection surface and over-broad runtime role:

- Phase 0.1 (SR-02a + R14): audit policy decoupled from `platform_admins`; `SELECT` revoked;
  platform predicate uses `app.is_platform_admin()`.
- Phase 0.2 (SR-02b): dedicated `clinicflow_platform` credential; F12–F15 off the tenant
  credential; platform routes on the platform DSN.
- Phase 0.3: dedicated `clinicflow_auth` credential; F1 off the tenant credential; login on the auth
  DSN.
- Phase 0.4: runtime role attributes hardened (`NOSUPERUSER`, `NOCREATEROLE`, `NOCREATEDB`,
  `NOBYPASSRLS`).
- Phase 0.5: interim guard gate requires the auth login principal (`session_user =
  'clinicflow_auth'`) in addition to the flag.
- Phase 0.6: `app.auth_create_session(...)` (`SECURITY DEFINER`, owner `clinicflow_definer`, pinned
  `search_path`) is executable by `clinicflow_auth` only; runtime/app `INSERT, UPDATE` on
  `auth_sessions` revoked.
- Phase 0.7: negative-test programme executed (N20 added; N1–N10/N17/N8–N10 evidence re-executed).

The remaining SR-02 defect class — caller-forgeable tenant identity/clinic context (N3/N4/N7) and the
unauthenticated F11 platform authority — is scheduled to be closed by Phase 1 via the approved design:
a DB-verified request context (Option B) backed by a protected context ledger, proof-validated
definer setters, transaction-local nonce, and fail-closed getters, with the 30 existing tenant
policies preserved by keeping getter names/signatures stable.

### 2.2 Final readiness verdict

**Chosen verdict (exactly one): `READY AFTER SPECIFIED DESIGN DECISIONS`.**

The approved trusted-context architecture is, on the evidence available to Phase 0.8:

- **Fundamentally viable** — Option B is coherent, preserves all 30 tenant policy texts, and closes
  the root cause (caller-set value trusted as identity).
- **Sufficiently specified** — Q1–Q10 are answered in the approved decision brief; architecture
  sections §§5–9 detail mechanism, invariants, components, pooling and failure behaviour.
- **Design-supported for security** — definer ownership/privilege/search_path requirements, proof and
  nonce design, fail-closed rules, and credential segmentation are internally consistent; Phase 0
  containment evidence shows the prerequisite halves are implemented.
- **Design-supported for testability** — AC-01–AC-20 and N/P acceptance tests are executable at DB,
  HTTP and migration level against the disposable PostgreSQL instance.

### 2.3 Why the verdict is not `READY FOR PHASE 1` outright

`READY FOR PHASE 1` was not chosen because the final readiness criteria (authenticated identity
independently verified end-to-end, proof not forgeable/replayable, stale context not valid, etc.) are
supported by the approved design but not yet demonstrated by executed Phase 1 implementation. In
addition, specific design decisions must be approved or clarified before Phase 1 implementation may
begin. The phase therefore selects `READY AFTER SPECIFIED DESIGN DECISIONS`, and Phase 1 is the
authorised subsequent step only after those decisions are recorded.

### 2.4 Why the verdict is not `NOT READY — SECURITY BLOCKERS`

The proposed Phase 1 architecture does not permit caller-forged identity or context (design
invariant: setters accept proofs, never identities; getters read the ledger, never legacy GUCs), and no
fundamental security property could not be demonstrated at the design level. Remaining gaps are
planned Phase 1/2/3/4b work items with accepted residual risk, not unresolved design blockers.

---

## §3 Exact source documents and source files inspected

### 3.1 Source documents

| Document | Inspection role | Evidence classification |
|---|---|---|
| `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md` | Primary design source (target boundary, mechanisms, invariants, AC) | Design: `PROPOSED` for Phase 1 objects; DB-state facts `DOCUMENTED ONLY` (captured at head `d9c2e4b17f60`, superseded by Phase 0.6 head `d2e4f7a1b903`) |
| `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` | Q1–Q10 answers, Phase 0 breakdown, blockers B1–B10, AC N/P mapping | `VERIFIED IN SOURCE` for design decisions and authorised Phase 0 scope |
| `docs/security/SR02_PHASE0_SLICE_0_06.md` | Implemented Phase 0.6 state | `VERIFIED IN SOURCE` |
| `docs/security/SR02_PHASE0_SLICE_0_07.md` | Phase 0.7 negative-test programme record | `VERIFIED IN SOURCE` (this phase) |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Live remediation status, G2, migration head | `VERIFIED IN SOURCE` |
| `docs/security/P0A_P0B_EXECUTION_REPORT.md`, `docs/security/RLS_HARDENING_DESIGN.md`, `docs/security/STAGE4B_READINESS_REVIEW.md`, `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md`, `docs/security/RLS_ENFORCEMENT_PLAN.md`, `docs/security/NEGATIVE_CROSS_TENANT_RESULTS.md`, `docs/security/ROLE_GRANTS_AUDIT.md` | Supporting design/evidence history | `DOCUMENTED ONLY` / `VERIFIED IN SOURCE` as cited |

### 3.2 Source files inspected (backend)

- `backend/app/db/session.py` — engines, `RLSSession.after_begin`, `create_request_session`,
  `create_platform_request_session`, `get_db`, context setters/clearer, `allow_user_security_updates`.
- `backend/app/api/deps.py` — `get_token_identity`, `get_request_db`, `get_platform_db`,
  `get_anonymous_request_db`, `get_current_user`, `get_clinic_context`, `require_roles`,
  `get_platform_admin`, refresh-cookie helpers.
- `backend/app/api/v1/auth.py` — login/refresh/logout/register/forgot/reset/verify wiring.
- `backend/app/api/v1/platform.py` — platform route dependency wiring.
- `backend/app/services/auth.py` — `authenticate`, `create_session`, `rotate_session`, `revoke_session`, `build_auth_response`, token helpers.
- `backend/app/services/tenancy.py` — `resolve_clinic`, `get_public_clinic`, `is_platform_admin`, accesses.
- `backend/app/core/security.py` — access-token encode/decode, refresh-token hashing, dummy hash.
- `backend/app/db/rls.py`, `backend/app/core/rls_middleware.py`, `backend/app/worker.py` — supporting context/pooling paths.

### 3.3 Source files inspected (migrations)

- `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py`
- `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`
- `backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py`
- `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py`
- `backend/alembic/versions/c2e8b47f1a63_sr02_phase0_01_audit_and_platform_cleanup.py`
- `backend/alembic/versions/d3a7f1c9b205_sr02_phase0_02_platform_credential.py`
- `backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py`
- `backend/alembic/versions/b1d4f6a90c72_sr02_phase0_0a_harden_runtime_role.py`
- `backend/alembic/versions/f7a1c9d2e480_sr02_phase0_05_guard_principal_gate.py`
- `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py`

### 3.4 Source files inspected (tests)

- `backend/tests/conftest.py`, `backend/tests/test_request_context.py`,
  `backend/tests/test_stage4_functions.py`, `backend/tests/test_stage4_http.py`,
  `backend/tests/test_sr02_phase0_0a.py` … `backend/tests/test_sr02_phase0_07.py`,
  `backend/tests/test_rls_migration.py`, `backend/tests/test_authorization_escalation.py`,
  `backend/tests/test_api.py`.

---

## §4 Current implementation architecture

### 4.1 Phase 0 containment state (implemented, verified)

| Slice | Change | Status |
|---|---|---|
| 0.0A | runtime login role hardening | **IMPLEMENTED/VERIFIED** (runtime: `NOSUPERUSER`, `NOCREATEROLE`, `NOCREATEDB`, `NOBYPASSRLS`) |
| 0.1 | SR-02a + R14 audit/platform cleanup | **IMPLEMENTED/VERIFIED** |
| 0.2 | dedicated platform credential (SR-02b) | **IMPLEMENTED/VERIFIED** |
| 0.3 | dedicated auth credential (F1) | **IMPLEMENTED/VERIFIED** |
| 0.4 | runtime role attribute hardening | **IMPLEMENTED/VERIFIED** |
| 0.5 | interim guard principal gate | **IMPLEMENTED/VERIFIED** |
| 0.6 | auth session creation function + runtime DML revoke | **IMPLEMENTED/VERIFIED** |
| 0.7 | negative security-test programme | **COMPLETE** (docs/tests only) |

### 4.2 Post-Phase-0.6 implementation facts (head `d2e4f7a1b903`)

- Migration head: `d2e4f7a1b903`; policies: 29; RLS-enabled tables: 26; `FORCE RLS`: 0.
- `app.auth_create_session(uuid, text, timestamptz, text, text)`:
  `SECURITY DEFINER`, owner `clinicflow_definer`, `SET search_path = pg_catalog, public`,
  `LANGUAGE plpgsql`, fail-closed validation (`22023` on null hash / out-of-window expiry;
  insert only for an existing active user; row-count check).
- ACL: `EXECUTE` allowed for `clinicflow_auth` only; denied for `clinicflow_app`,
  `clinicflow_rls_runtime`, `clinicflow_platform`, `PUBLIC`.
- Table: runtime/app `INSERT, UPDATE` on `public.auth_sessions` revoked; definer retains DML
  (required by F7); auth holds no `auth_sessions` DML.
- `auth_tokens` DML revoke: **deferred** (Stage 4b / blocker B4).
- Guard trigger interim gate: flag `app.allow_user_security_update='on'` **and**
  `session_user='clinicflow_auth'` permits protected-column updates; otherwise `42501`.
- Access token: `sub`, `type`, `iat`, `exp`, `jti`; **no session binding** (`sid`/`ctx` absent) — to
  be added by Phase 1.

### 4.3 Design architecture (Phase 1 target, not implemented)

See §6 for the full design evaluation.

---

## §5 Threat model and attacker capabilities

### 5.1 Adversary set (design)

- Direct SQL caller holding `clinicflow_rls_runtime` credentials (or arbitrary SQL in an app session).
- Clinic/platform/auth credential holders (the auth credential is a high-value account-takeover
  credential by design).
- Compromised application process or SQL injection inside an app connection.
- Stolen session proof / refresh token (bearer).
- Migration/admin/definer superuser (out of scope).

### 5.2 Goals

- Read/write another tenant's data; establish platform authority; take over an account; escalate.

### 5.3 Phase 0.8 assessment

The design threat model is consistent with Phase 0 findings (A1–A9) and Phase 0 containment evidence.
Phase 0 closed the password-hash, platform-reach, session-injection and guard-blast-radius halves;
the identity-forgery half remains open by design and is the Phase 1 scope.

---

## §6 Protected-context design evaluation

### 6.1 Design selected

**Option B — DB-verified request context**, with Option A containment and Phase 0 slices as the
interim.

### 6.2 Mechanism (design)

- Protected schema `app_private` (owner `clinicflow_definer`; no runtime grants).
- Table `app_private.request_context` keyed by `(pg_backend_pid(), nonce)` with TTL and context kind.
- Definer setters accepting a **proof**, never an identity:
  - `app.begin_request_context(p_session_proof, p_nonce)` — validates session/proof, user, active.
  - `app.begin_clinic_context(p_clinic_id, p_nonce)` — validates membership + clinic.
  - `app.end_request_context(p_nonce)`.
- Definer getters reading the ledger by `(pg_backend_pid(), nonce)`; missing/expired → `NULL`.
- Legacy GUC getters become ledger-backed; policies keep names/signatures.

### 6.3 Invariants (design, decision brief §2.9)

1. Setter accepts a proof, never an identity.
2. No getter reads a legacy identity GUC.
3. Ledger has no runtime grant.
4. Nonce transaction-local, random, never logged.
5. Ledger row written/read in same backend and transaction.
6. Missing/expired/wrong context → `NULL` → zero rows, never fallback.
7. App uses DB-returned user id as authoritative.
8. Auth credential is login-only and never used by tenant routes.

### 6.4 Evidence and implications (significant-claim format)

| # | Claim | Evidence source | Classification | Security implication | Remaining uncertainty |
|---|---|---|---|---|---|
| 6.4.1 | The database must stop trusting caller-set GUCs. | `SR02_TRUSTED_IDENTITY_ARCHITECTURE.md` §3.1–§3.3, `decision brief` §2 | `PROPOSED` (design) | Root-cause fix requires ledger; containment alone insufficient. | Phase 1 implementation pending design approvals. |
| 6.4.2 | Phase 0 containment is implemented and verified. | `SR02_PHASE0_SLICE_0_06.md`, `STAGE4_SECURITY_REMEDIATION.md` §18, Phase 0.7 run | `VERIFIED IN SOURCE` | Prerequisite halves closed. | End-to-end Phase 1 behaviour not yet executed. |
| 6.4.3 | Design preserves the 30 tenant policies. | `decision brief` §2.6, `architecture` §8.2.2 | `PROPOSED` | Policy churn avoided; Phase 2 adds role-aware predicates. | Phase 2 policy changes pending. |

---

## §7 Nonce, proof, replay and backend-PID analysis

- Design: nonce = random transaction-local lookup key (128-bit per design); authority is the ledger row.
- Proof: session token (design: dedicated 256-bit hashed context token; interim: session id) validated
  by definer against `auth_sessions` (`revoked_at`, `expires_at`, `users.is_active`).
- Replay: proof is bearer semantics; valid proof → new context via new nonce; revocation via session
  row; reuse detection via F7; sender-constrained tokens future work (Phase 2).
- Backend PID: setter/getter in same transaction; `pg_backend_pid()` key; transaction pooling OK,
  statement pooling rejected (Q6).
- Fail closed: missing/expired/wrong nonce → `NULL` → zero rows.

Phase 0.8 status: design-level analysis complete; Phase 1 implementation to validate at runtime.

---

## §8 SECURITY DEFINER ownership and privilege analysis

- Design: context setters/getters/cleanup owned by `clinicflow_definer`; pinned `search_path`;
  `SECURITY DEFINER`; `REVOKE ALL FROM PUBLIC`; EXECUTE only to intended roles; no dynamic SQL; fully
  qualified names.
- Phase 0.6 verified: `app.auth_create_session` owner `clinicflow_definer`, pinned search_path,
  auth-only EXECUTE, runtime/app table DML revoked.
- Phase 0.8 finding (design prerequisite): existing `app.current_user_id()`, `app.current_clinic_id()`
  and `app.is_active_clinic_admin()` were owned by the migration superuser at inspection
  (`d9c2e4b17f60`), with the architecture recording that ownership should be normalised before
  relying on them. Phase 1 should normalise ownership to `clinicflow_definer` (design prerequisite,
  blocker B7 follow-up).

---

## §9 RLS policy integration and fail-closed behavior

- Design: getters keep names/signatures; 29 tenant policies continue to work; Phase 2 role-aware adds.
- Fail-closed: no context → `NULL` → 0 rows; setter failure → `42501`; no fallback to GUC writes.

---

## §10 Connection-pool and transaction lifecycle

- Design: one session/connection per request; `after_begin` re-applies nonce + setters; ledger row in
  same tx; commit clears tx-local nonce; `end_request_context` cleanup; pooled connection returns no
  nonce/row; transaction pooling OK, statement pooling rejected.
- Phase 0.6/0.7 evidence: `RLSSession.after_begin` replays tx-local user/clinic GUCs from
  `session.info`; `create_request_session` owns rollback+close; transaction-local semantics prevent
  pool leakage (Phase 0.7 negative/positive evidence).

---

## §11 Credential responsibility and privilege matrix

Matrix (post-Phase 0.6 design state) summarises:
- `clinicflow_definer`: owner of context/auth functions; `BYPASSRLS`; no login/memberships; retains
  `auth_sessions` DML for F7.
- `clinicflow_app`: NOLOGIN policy role; tenant DML; no F1/F12–F15/auth-session DML post-0.6; EXECUTE
  F2/F7/F8/F11.
- `clinicflow_rls_runtime`: LOGIN tenant runtime; member of `clinicflow_app` (inherit); hardened
  attributes; no auth-session DML; no F1/F12–F15.
- `clinicflow_auth`: LOGIN; EXECUTE F1 + `auth_create_session` only; no tenant DML, no platform
  functions, no `auth_sessions` DML.
- `clinicflow_platform`: LOGIN; EXECUTE F12–F15 only; no tenant DML; no memberships.
- `PUBLIC`: no `EXECUTE` on auth/context functions; no table grants on protected tables.

Design adds `clinicflow_worker` (Phase 3).

---

## §12 Phase 1 implementation slices and dependencies

Proposed Phase 1 sequence (each a separate approval gate):

1. **Slice 1 — Context store migration:** `app_private` schema/table + cleanup + setters/getters
   (design Q1 pending owner approval; ownership normalisation prerequisite).
2. **Slice 2 — Application changes:** proof-bearing access token; nonce + setter in `after_begin`;
   `begin_clinic_context`; DB-authoritative user; cleanup; remove legacy GUC writes from production
   paths (Q8); guard reads context field.
3. **Slice 3 — Tests:** `test_sr02_trusted_context.py` + AC N/P execution (B10).
4. **Cutover:** reject proof-less tokens after window; force re-login (Q7); no GUF fallback.

Dependencies/decisions required before implementation: Q1, Q3, Q6, Q7, Q8, Q9, Q10, plus Phase 2/3
items (Q4, Q5).

---

## §13 Phase 1 positive and negative acceptance-test specifications

Mapping of design ACs to N/P cases (decision brief §5.5) with authoritative "Passes from" annotations:

| AC | Covered by | Passes from |
|---|---|---|
| AC-01/02 | N3, N4, N12 | Phase 1 |
| AC-03/04 | N5, N6 | Phase 0 / Phase 1 |
| AC-05 | N9 | Phase 0 |
| AC-06 | N8 | Phase 0 |
| AC-07 | N1, N2, N13, P13 | Phase 1 |
| AC-08 | N17, P6 | Phase 1/2 |
| AC-09 | N14, N19 | Phase 1 |
| AC-10 | N15, N16, P14, P15 | Phase 1 |
| AC-11 | N18 | Phase 2 |
| AC-12 | N13, N14 | Phase 1 |
| AC-13 | N11 | Phase 1 |
| AC-14 | N10 | Phase 0 |
| AC-15 | N5, P7 | Phase 0 / Phase 1 |
| AC-16 | P8 | Phase 3 |
| AC-17 | P12 | Every phase |
| AC-18 | §5.4 | CI |
| AC-19 | N20 | Phase 0/1 |
| AC-20 | Ops log review | Ops |

Phase 0.7-executed negative cases: N1, N2, N5, N6, N8, N9, N10, N12, N15/N16, N17, N20 (and P1–P8,
P12–P15 positives re-run). Phase 1-routed cases (N3, N4, N7, N11, N13, N18, N19) remain to be executed.

---

## §14 Blockers, risks and unresolved decisions

- **Blockers:** B3 (registration/reset/verify broken — Phase 4b); B6 (worker — Phase 3); B8 policy
  fixes (Phase 2); B10 harness (Phase 1); B5 platform authority binding (Phase 1 design).
- **Risks:** R1–R16 as documented (definer bug, context-table value, nonce leakage, pooling, PID reuse,
  performance, role-aware rollout, public projections, app/DB skew, rollback, credentials totality,
  F1 oracle, patient residual, test harness GUC, definer ownership, legacy GUC writes).
- **Unresolved decisions needing owner approval before Phase 1:** Q1 (app_private design), Q3 (context
  token), Q6 (pooling mode), Q7 (cutover), Q8 (legacy GUC removal), Q9 (function ownership — Phase 0.6
  implemented the auth half), Q10 (FORCE RLS deferral). Q4/Q5 deferred to Phases 2/3.

---

## §15 Explicit G2 assessment

**G2 remains `PARTIAL`.** Phase 0.8 assessed readiness for Phase 1 and selected
`READY AFTER SPECIFIED DESIGN DECISIONS`. G2 can move beyond `PARTIAL` only after Phase 1
implementation and execution of AC-01–AC-20 against the real runtime role, followed by Phase 2
role-aware work.

---

## §16 Safety confirmation: no database or application behavior changed

- No application file was edited.
- No migration was created or applied.
- No RLS policy, role, membership, grant, ownership or `SECURITY DEFINER` function was modified.
- No database setting was changed.
- No SQL was executed; no database inspection was repeated in this phase.
- No test was run (no DB-backed work was required for this source-review phase).
- No production or shared database was accessed.
- No credential, connection string or secret was printed.
- No commit, push or deployment occurred.

## §17 Final completion report (Phase 0.8 format)

1. **Exact verdict:** `READY AFTER SPECIFIED DESIGN DECISIONS`.
2. **Phase 0.8 complete:** yes (review + documentation deliverable).
3. **Documents and source files inspected:** listed in §3.
4. **Key verified security properties:** Phase 0 containment (0.6 session function, guard gate, F1,
   platform split, runtime hardening) verified; design invariants for Phase 1 identified.
5. **Documented-only or unverified properties:** Phase 1 design objects and end-to-end behaviour are
   `PROPOSED`/`NOT VERIFIED` until implemented; architecture-doc DB facts predate Phase 0.5/0.6.
6. **BLOCKER / HIGH / MEDIUM / LOW findings:** no unresolved critical/high design blocker for Phase 1;
   HIGH = residual tenant-identity forgery (Phase 1); MEDIUM = definer-ownership normalisation,
   context-table value, patient-role residual, app-credential totality; LOW = test-only role deviations
   (now remediated).
7. **Decisions requiring owner approval:** Q1, Q3, Q6, Q7, Q8, Q9, Q10 (+ Phase 2/3 items).
8. **Proposed Phase 1 implementation sequence:** slices 1–3 + cutover (§12).
9. **Acceptance-test coverage:** AC-01–AC-20 / N1–N20 / P1–P15 mapping (§13).
10. **G2 status:** `PARTIAL`.
11. **Files created or updated:** `docs/security/SR02_PHASE0_SLICE_0_08.md` (new); `docs/security/STAGE4_SECURITY_REMEDIATION.md` (updated).
12. **Whether application behavior, database schema, migration history, roles or privileges changed:** **No.**
13. **Confirmation that no commit, push or deployment occurred:** **Yes.**

**Final stop point: Phase 0.8 complete. Do not start Phase 1, Phase 0.9, or any implementation work
without separate owner authorization.**
