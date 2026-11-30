# SR-02 Phase 1 — Pre-Implementation Authorization Gate

**Date:** 2026-11-09
**Mode:** Read-only inspection and documentation. No code, schema, SQL, migration, role, grant, policy, credential, environment, database, test, deployment, commit or push was performed.
**Scope:** Phase 1 only — Slice 1 (trusted context store), Slice 2 (auth/application integration), Slice 3 (security verification), Slice 4 (controlled cutover), limited to the recorded Phase 1 decisions O1–O8 and O11.
**Decision state:** O1–O9 and O11 recorded 2026-11-08; `D-Q2` and `D-Q5` accepted; O10 and O12 still `PENDING` (G2-only).
**Gate state:** G2 remains **`PARTIAL`**.
**Repository migration head:** `d2e4f7a1b903` (source-verified; not applied by this mission).
**Final verdict:** **`NOT READY — DESIGN OR SECURITY CLARIFICATION REQUIRED`** — see §13.

---

## 1. Purpose, scope, method and constraints

### 1.1 Purpose

This gate answers one question only:

> May the owner be asked to authorize Phase 1 implementation now, on the basis of the recorded decisions and the actual repository?

It does **not** authorize Phase 1, start Slice 1, approve G2, reopen any recorded decision, or replace the owner's separate written authorization. A gate verdict of readiness would not itself be an authorization.

### 1.2 What was inspected

The inspection read the actual repository, not predecessor summaries:

- Phase 0 records: `SR02_PHASE0_SLICE_0_08C.md` (authoritative Phase 1 design), `SR02_PHASE0_SLICE_0_09.md` (§14.1–§14.10, verbatim owner wording), `SR02_PHASE0_SLICE_0_09A_OWNER_GUIDE.md`, `SR02_TRUSTED_IDENTITY_ARCHITECTURE.md`, `SR02_IMPLEMENTATION_DECISION_BRIEF.md`, `STAGE4_SECURITY_REMEDIATION.md`, and the Phase 0.1–0.7 records.
- All 11 Alembic revisions in `backend/alembic/versions/`.
- Runtime code: `backend/app/db/session.py`, `backend/app/db/rls.py`, `backend/app/api/deps.py`, `backend/app/services/auth.py`, `backend/app/services/booking.py`, `backend/app/services/tenancy.py`, `backend/app/services/patients.py`, `backend/app/api/v1/public.py`, `backend/app/api/v1/auth.py`, `backend/app/schemas/appointment.py`, `backend/app/core/config.py`, `backend/app/core/security.py`, `backend/app/core/logging.py`, `backend/app/core/errors.py`, `backend/app/core/rls_middleware.py`, `backend/app/main.py`.
- Test harness: `backend/tests/conftest.py` and the existing SR-02/Stage 4 test files.
- Deployment/secret files: `docker-compose.yml`, `backend/Dockerfile`, `backend/.env.example`, `backend/alembic.ini`.

### 1.3 What was deliberately not done

No database connection was opened. No production, shared or disposable database was contacted. No migration, role, grant, policy, function or credential was created, altered or dropped. No test was executed. No application code, schema, SQL file or configuration was changed. No deployment was performed. Nothing was committed or pushed.

Because database access is not authorized for this mission, every live database-state assertion is marked `NOT VERIFIED` or `BLOCKED`. No live fact is inferred from a design document.

### 1.4 Status vocabulary

| Status | Meaning in this gate |
|---|---|
| `VERIFIED` | The requirement is recorded verbatim in the decision register and the design/source specifies an implementable mechanism consistent with it. This is **specification verification only**; it is not test execution. |
| `NOT VERIFIED` | The requirement is recorded, but the design is silent, contradictory, or the repository cannot be confirmed to satisfy it. |
| `NOT RUN` | The mechanism exists or is specified, but the mandatory positive/negative test or evidence has not been executed. |
| `BLOCKED` | Execution requires an external action that is not authorized here (database access, deployment information, or an owner/security decision). |

**No condition in this gate is marked `VERIFIED` on the basis of a test result.** Every execution row is separately marked `NOT RUN` or `BLOCKED`.

### 1.5 Approved Phase 1 boundary

Per O9 (§14.9), Phase 1 includes only the identity/context cutover: O1, O2, O3, O4, O5, O6, O7, O8 and the O11 ratification. Phase 2 (role-aware policies, patient self-predicate), Phase 3 (full public projection rewrite), O10, O12 and Stage 5 `FORCE ROW LEVEL SECURITY` are outside Phase 1 and are not pulled into it by this gate.

---

## 2. Repository baseline

### 2.1 Migration chain

The migration chain is linear. Source inspection of every revision confirms:

| Order | Revision | Purpose |
|---|---|---|
| 1 | `a39c3680c0c7` | Initial schema |
| 2 | `a6fc060e752a` | `app` schema and legacy GUC getters |
| 3 | `ec102d445fbc` | RLS policies, `clinicflow_app`, restricted role wiring |
| 4 | `b4e7c2a91d38` | Self-escalation hardening; membership/platform policy split |
| 5 | `d9c2e4b17f60` | Stage 4a definer role and F1/F2/F7/F8/F10–F15 |
| 6 | `b1d4f6a90c72` | Runtime login role de-privileging |
| 7 | `c2e8b47f1a63` | Audit clinic-only; platform-admin read cleanup |
| 8 | `d3a7f1c9b205` | `clinicflow_platform` credential; F12–F15 moved off runtime |
| 9 | `e4b7c1d9a206` | `clinicflow_auth` credential; F1 moved off runtime |
| 10 | `f7a1c9d2e480` | Guard trigger requires the auth login principal |
| 11 | `d2e4f7a1b903` | `app.auth_create_session`; runtime `auth_sessions` `INSERT`/`UPDATE` revoked |

**Head:** `d2e4f7a1b903`. This matches the tracker and Phase 0.8C. `alembic current` / `alembic heads` was **not** executed (`BLOCKED` — no database access).

### 2.2 Roles and privileges (source-verified)

| Role | Login | Source of truth | Current source-level state |
|---|---|---|---|
| `clinicflow_app` | No | `ec102d445fbc:58` | NOLOGIN grant container; `SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public` (`ec102d445fbc:95`); default privileges grant future tables/sequences/functions (`ec102d445fbc:100-105`) |
| `clinicflow_rls_runtime` | Yes | Provisioned outside migrations; named in `b1d4f6a90c72:50` | Inherits `clinicflow_app`; hardened to `NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS` (`b1d4f6a90c72:78`) |
| `clinicflow_definer` | No | `d9c2e4b17f60:602,609` | NOLOGIN, NOSUPERUSER, BYPASSRLS, NOCREATEROLE, NOCREATEDB, NOINHERIT; owns privileged functions |
| `clinicflow_platform` | Yes | `d3a7f1c9b205:296` | No memberships; no table grants; `EXECUTE` on F12–F15 only |
| `clinicflow_auth` | Yes | `e4b7c1d9a206:303` | No memberships; no table grants; `EXECUTE` on F1 only today, F2/F7/F8/F9 to be added in Phase 1 |

The runtime login inherits through `clinicflow_app`; therefore any `clinicflow_app` privilege is effectively a runtime privilege. Live role attributes, memberships and effective privileges are **`NOT VERIFIED`** (`BLOCKED` — no database access).

### 2.3 Functions and ownership

The Stage 4a migration creates the definer role and the first privileged-function set: F1 `auth_credential_for_login`, F2 `auth_record_login`, F7 `auth_rotate_session`, F8 `auth_revoke_session`, F10 `public_active_clinic_by_slug`, F10b `public_clinic_profile`, F10c `public_clinic_directory`, F11 `is_platform_admin`, F12–F15. The Phase 0.6 migration adds F9 `auth_create_session`.

Source-level grant state relevant to Phase 1:

- F1 is executable by `clinicflow_auth` only, and revoked from `clinicflow_app` (`e4b7c1d9a206`; asserted at `:222-249`).
- F9 is executable by `clinicflow_auth` only, and revoked from `clinicflow_app` (`d2e4f7a1b903:232-244`).
- F2, F7 and F8 deliberately remain executable by `clinicflow_app` today (`e4b7c1d9a206:220-230`). Phase 1 Slice 4 must move them to `clinicflow_auth`.
- F12–F15 are executable by `clinicflow_platform` only (`d3a7f1c9b205`).
- F11 remains executable by runtime/app; it is a UI flag, not an authorization boundary.
- No Phase 1 context functions exist in the repository: `begin_request_context`, `begin_clinic_context`, `begin_public_context`, `end_request_context`, `sweep_request_context`, `app_private.auth_session_context` and `app_private.request_context` are all absent.

Function ownership is asserted by the creating migrations, but live `pg_proc.proowner` and `pg_proc.proacl` are **`NOT VERIFIED`** (`BLOCKED`).

### 2.4 RLS table and policy baseline

- `ec102d445fbc:110-137` lists **26** tenant tables; `:158-160` enables RLS on each. There is no `FORCE ROW LEVEL SECURITY` anywhere in the chain (only a comment at `d9c2e4b17f60`).
- `ec102d445fbc` creates 27 policies. `b4e7c2a91d38` drops `membership_isolation` and `platform_admin_isolation` and creates `membership_select`, `membership_insert`, `membership_update`, `membership_delete` and `platform_admin_read_self` (net +3 → 30). `c2e8b47f1a63` drops `audit_isolation` and `platform_admin_read_self` and recreates `audit_isolation` (net −1 → **29**).
- **Source-level policy count is 29.** The tracker's 29 is correct; the architecture document's "30 expected" is stale. Live `pg_policies` count is **`BLOCKED`**.
- The `patient_isolation` and `appointment_isolation` policies are clinic-only and `FOR ALL` with matching `WITH CHECK` clauses: `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL` (`ec102d445fbc:257-268`, `:332-343`). This fact is material to §5.3 and §12.
- `clinicflow_app` holds `SELECT, INSERT, UPDATE, DELETE ON ALL TABLES` (`ec102d445fbc:95`). RLS is the only tenant boundary on those tables.

### 2.5 Authentication, session and context lifecycle (source-verified)

| Hop | Current source behaviour | Phase 1 target |
|---|---|---|
| Access token creation | `create_access_token` emits only `sub`, `type`, `iat`, `exp`, `jti` (`core/security.py:37-48`) | `ver=2`, `sub`, `sid`, `ctx`, `iat`, `exp`, `jti` |
| Access token validation | `decode_access_token` checks signature/expiry and `type` only (`:51-60`) | Also require `ver=2`, `sid`, `ctx`; reject proof-less tokens |
| Request identity | `get_token_identity` returns `sub` as the only identity (`api/deps.py:30-49`) | Typed identity bound to session/proof |
| Request session | `get_request_db` → `create_request_session(identity)` (`deps.py:52-65`) | Bootstrap `begin_request_context(sid, ctx)`; no GUC identity |
| RLS context write | `set_user_context`/`set_clinic_context` write `app.current_user_id`/`app.current_clinic_id` via `set_config` (`db/session.py:250-271`) | Remove identity writes; replay proof/context only |
| Transaction replay | `RLSSession.after_begin` replays `session.info["rls_context"]` (`db/session.py:75-90`) | Replay proof + context via the same setters |
| Login | `authenticate` → F1 → `create_session` (F9) → `set_user_context` → build response (`services/auth.py:130-190`) | F1/F9 on auth credential; bootstrap runtime context; sign `ver=2` |
| Refresh | `rotate_session` calls F7, then `set_user_context(db, row["user_id"])` (`services/auth.py:194-235`) | F7 v2 on auth; delete old context row; bootstrap new; no GUC |
| Logout | `revoke_session` calls F8 (`services/auth.py:238-245`) | F8 on auth; delete context row; `end_request_context` |
| Password reset | `reset_password` updates `users.password_hash` under `allow_user_security_updates` and directly `UPDATE`s `auth_sessions` (`services/auth.py:277-297`) | Not defined in Phase 1 design; see §12 U3 |
| Anonymous/public | `get_anonymous_request_db` → `create_request_session()` with no identity (`deps.py:88-95`); `tenancy` sets clinic GUC from server-side slug resolution (`services/tenancy.py:106,149,203`) | `begin_public_context(clinic_id)`; no user identity |
| Platform | `get_platform_db` → `create_platform_request_session(identity)` (`deps.py:68-79`) | Bootstrap the same trusted proof before F12–F15 |

### 2.6 Public booking and public-context flow (source-verified)

- `POST /public/clinics/{slug}/book` declares `response_model=AppointmentOut` (`api/v1/public.py:164-173`).
- `AppointmentOut` includes `patient`, `invoice` and `queue` (`schemas/appointment.py:45-64`).
- The route calls `get_public_clinic`, then `find_or_create_patient`, then `create_booking` on the **anonymous runtime session** (`public.py:169-193`); `create_booking` inserts `Appointment` and related rows (`services/booking.py:275-355`).
- The anonymous session uses the runtime credential with no user identity (`deps.py:88-95`). It therefore relies on the current caller-set clinic GUC for RLS.
- `D-Q5`/O4's recorded booking contract excludes `patient`, `invoice` and `queue` and requires a **separate narrowly scoped booking operation** (§14.6, C-O4-2/C-O4-3). Neither the response model nor the separate operation exists today.
- The Phase 0.8C Phase 1 design mentions `begin_public_context` only for reading public child rows (`§3.6` item 5) and does not specify the public booking write path or the compensation for the broad runtime table grants.

### 2.7 Tests and fixtures

- `backend/tests/conftest.py` enforces a disposable-database guard (`127.0.0.1:55432`, database prefix `clinicflow_rls`), four distinct roles (`clinicflow_test_admin`, `clinicflow_rls_runtime`, `clinicflow_platform`, `clinicflow_auth`), and an autouse fixture that recreates/migrates/seeds.
- Existing suites include Phase 0A/0.1/0.2/0.3/0.5/0.6/0.7 tests and the Stage 2/3/4 suites. There is **no** `backend/tests/security/` directory and **no** Phase 1 context-store/proof test file.
- No Phase 1 test was executed. The repository's recorded last full run is 297 passed, 49 skipped, 1 xfailed (Phase 0.7); that is historical evidence, not Phase 1 evidence.

### 2.8 Deployment and secret handling

- `docker-compose.yml` uses development credentials (`clinicflow:clinicflow`), a public placeholder `SECRET_KEY`, `COOKIE_SECURE=false`, and only `DATABASE_URL`. It does not configure `DATABASE_AUTH_URL`, `DATABASE_PLATFORM_URL` or `DATABASE_MIGRATION_URL`.
- `backend/Dockerfile` runs `alembic upgrade head && uvicorn ...` in the same container, so the migration step uses the runtime DSN unless `DATABASE_MIGRATION_URL` is supplied.
- `backend/.env.example` documents the dedicated platform and auth DSNs and the production secret floor, but does **not** document `DATABASE_MIGRATION_URL` or `DATABASE_RUNTIME_ROLE`.
- `core/config.py:44-58` defines the four DSN fields; `:75-111` rejects a missing/short/placeholder secret in production/staging and falls back from `DATABASE_MIGRATION_URL` to `DATABASE_URL`.
- No PgBouncer or other pooler configuration exists in the repository. All engines use SQLAlchemy's default `QueuePool` (runtime `pool_size=10, max_overflow=20`, `db/session.py:12-24`; platform 5/10, `:123-130`; auth 2/3, `:199-206`). `hide_parameters=True` is absent from every engine.
- The unhandled-exception handler logs the full exception (`main.py:145-152`; `core/logging.py:11-20` includes `formatException`).

### 2.9 Live-state limitation

Every statement about actual database roles, memberships, effective grants, policy count, RLS table count, forced-RLS count, function ownership/ACLs and migration round-trip is **`NOT VERIFIED`** or **`BLOCKED`**. The source inspection above is sufficient to identify design/implementation mismatches; it is not a substitute for a catalog snapshot on an approved disposable database.

---

## 3. Decision verification

### 3.1 Recorded decisions

Every row below was read from `SR02_PHASE0_SLICE_0_09.md` §14 and cross-checked against the owner guide. No decision is reopened.

| Decision | Recorded response | Date | Verbatim source | Repository/design consistency |
|---|---|---|---|---|
| O1 | `APPROVE WITH CONDITIONS` | 2026-11-08 | §14.1 | Consistent: Phase 0.8C §3.2/§3.5 specify a separate 256-bit proof, domain-separated hash, live-session validation, revocation/expiry handling and no refresh-hash/session-id substitution |
| O2 | `APPROVE WITH CONDITIONS` + `D-Q2` `ACCEPT` | 2026-11-08 | §14.4 | Consistent: Phase 0.8C §4.3/§5.4 specify runtime `auth_sessions` `SELECT` revoke, F2/F7/F8/F9 move to `clinicflow_auth`, ownership normalization |
| O3 | `APPROVE WITH CONDITIONS` | 2026-11-08 | §14.2 | Consistent: Phase 0.8C §3.3/§4.3 specify single-transaction F9/F7 v2, one-time echo, old-proof deletion, F8 cleanup |
| O4 | `APPROVE AS Q5 AMENDMENT` + `D-Q5` `ACCEPT` | 2026-11-08 | §14.6 | **Not consistent**: the four conditions are recorded, but the Phase 1 design does not define the read-only boundary mechanism or the separate booking operation; see §5.3 and §12 |
| O5 | `APPROVE WITH CONDITIONS` | 2026-11-08 | §14.3 | Consistent for six safeguards; the seventh (deployment pooling confirmation) is `BLOCKED` |
| O6 | `APPROVE` | 2026-11-08 | §14.7 | Consistent: strict `ver=2`, `401`/`403`/`503`, no fallback, no grace window |
| O7 | `APPROVE` | 2026-11-08 | §14.8 | Consistent: `hide_parameters=True`, sanitized logging, log-capture tests, `G2-15` |
| O8 | `APPROVE + REVOKE ALL` | 2026-11-08 | §14.10 | Consistent: maintenance window, strict `ver=2`, REVOKE ALL legacy sessions, no mixed versions, rollback never restores proof-less acceptance |
| O9 | `APPROVE` | 2026-11-08 | §14.9 | Consistent: Phase 1 = O1–O8 + O11; Phase 2/3/Stage 5 boundaries fixed |
| O10 | `PENDING` | — | §12/§14 | G2-only; patient residual remains open |
| O11 | `APPROVE` | 2026-11-08 | §14.5 | Consistent: ratifies Stage 5 deferral with four prerequisites; none executed |
| O12 | `PENDING` | — | §12/§14 | G2-only; delegated GUC-removal acknowledgment |

`D-Q2` (auth credential scope) and `D-Q5` (public-route field list) are accepted (§14.4, §14.6). They are not re-opened here.

### 3.2 Mandatory set and eligibility

- The mandatory set before Phase 1 is **O1–O9 and O11**. All are recorded.
- O10 and O12 are required before **G2**, not before Phase 1.
- Phase 1 is therefore *eligible* for a separate explicit authorization. It remains *unauthorized*. This gate does not grant it.

### 3.3 Decision-to-design observations

- O1/O3/O5/O6/O7/O8 map cleanly to the Phase 0.8C design and require no decision change.
- O2's no-direct-table-grant condition is consistent with the Phase 0.3/0.6 migrations for F1/F9, but F2/F7/F8 are still runtime-executable today; that is a scheduled Slice 4 change, not a contradiction.
- O11 is a ratification of deferral, not a Phase 1 implementation task; Stage 5 remains out of scope.
- O4 is the only recorded decision whose conditions are not carried into the authoritative Phase 1 design. That is a design-clarification item, not a request to reopen O4.

---

## 4. Condition matrix — O1, O2, O3, O5, O11

### 4.1 O1 — separate context-proof storage and dedicated proof (5 conditions)

| ID | Exact requirement | Source | Dependency | Positive test | Negative test | PASS evidence | Gate status | Execution |
|---|---|---|---|---|---|---|---|---|
| C-O1-1 | Proof generated with a cryptographically secure random generator; `secrets.token_urlsafe(32)` is the named mechanism | §14.1; 0.8C §3.2 | Slice 2 application generation | 256-bit value from CSPRNG; sample uniqueness | Predictable/static/short proof rejected; grep gate forbids `random.` for proof material | Code review + unit test + grep output | `VERIFIED` | `NOT RUN` |
| C-O1-2 | Raw proof never stored in the database or written to logs | §14.1; 0.8C §3.2/§3.6(8); O7 | Slice 1 hash column; Slice 2 `hide_parameters`/sanitized handler | Raw value appears only once in the login/refresh response; DB stores a domain-separated hash | DB dump, logs, traces, APM, SQL parameters, stack traces, error bodies contain no raw proof/hash | Schema diff + log-capture + parameter-log test | `VERIFIED` (spec) | `NOT RUN` |
| C-O1-3 | Database verifies the proof against the correct, active, unexpired session | §14.1; 0.8C §3.5/§3.7 | Slice 1 setter + Slice 2 binding | Valid `(sid, ctx)` bootstraps identity | Wrong/blank/legacy proof; expired session; revoked session; inactive user → `42501` or `NULL` | N7f/N7g/N7m transcripts | `VERIFIED` (spec) | `NOT RUN` |
| C-O1-4 | Revocation and expiry invalidate the proof | §14.1; 0.8C §3.3/§3.5 | F7/F8 v2 + getter join | Logout/refresh/expiry invalidates the next request | Old proof after rotation/logout/expiry is rejected | N7j/N7l/N7m transcripts | `VERIFIED` (spec) | `NOT RUN` |
| C-O1-5 | Refresh-token hash and session id never substitute for the context proof | §14.1; 0.8C §3.2 (`D-Q3` domain separation) | F9/F7 hash inputs | Proof hash differs from refresh hash; `sid` alone cannot bootstrap | Replaying the refresh hash as `ctx`, or the session id as `ctx`, fails | Hash-preimage/domain-separation test | `VERIFIED` (spec) | `NOT RUN` |

### 4.2 O2 — remove runtime session-verifier access; move auth lifecycle to the auth principal (4 conditions)

| ID | Exact requirement | Source | Dependency | Positive test | Negative test | PASS evidence | Gate status | Execution |
|---|---|---|---|---|---|---|---|---|
| C-O2-1 | Verify grants and function ownership; F2/F7/F8/F9 executable only by `clinicflow_auth`; definer ownership normalized | §14.4; 0.8C §4.3/§5.4 | Slice 4 migration + catalog read | `has_function_privilege` matrix shows auth-only and definer ownership | Runtime `EXECUTE` on F2/F7/F8/F9 → `42501`; `PUBLIC` has none | `pg_proc`/`pg_auth_members` snapshot + ACL matrix | `BLOCKED` | `BLOCKED` |
| C-O2-2 | The auth role has no direct table grants | §14.4; 0.8C §5.1/§5.3 | Role matrix + catalog read | `information_schema.role_table_grants` returns zero rows for `clinicflow_auth` | Auth `SELECT`/`INSERT`/`UPDATE`/`DELETE` on `auth_sessions`/context tables → `42501` | Table-grant count + negative probes | `BLOCKED` | `BLOCKED` |
| C-O2-3 | Test availability failure, credential rotation and login/refresh/revoke behaviour | §14.4; 0.8C §3.3/§6.6 | Slice 3 tests + auth-outage simulation | `503 AUTH_UNAVAILABLE` on outage; rotation works; login/refresh/revoke lifecycle passes | No runtime fallback on auth outage; stale credential denied | Failure-injection output + HTTP transcripts | `NOT RUN` | `NOT RUN` |
| C-O2-4 | Secrets managed safely; bounded connection pool; availability monitoring and rotation runbook exist | §14.4; `D-Q2` accepted scope | Deployment manifest + runbooks | Dedicated DSN/secret per credential; pool limits; monitoring and rotation documented | No secret in repo/logs; no unbounded pool; no shared DSN | Deployment review + secret scan + runbook | `NOT VERIFIED` | `NOT RUN` |

### 4.3 O3 — F9/F7 version-2 contracts and bootstrap safeguards (5 conditions)

| ID | Exact requirement | Source | Dependency | Positive test | Negative test | PASS evidence | Gate status | Execution |
|---|---|---|---|---|---|---|---|---|
| C-O3-1 | Session creation and context-row creation succeed or fail together in one transaction | §14.2; 0.8C §3.3 | F9/F7 v2 implementation | Both session and context row commit | Injected failure rolls back both; no orphan session | Transaction test transcript | `VERIFIED` (spec) | `NOT RUN` |
| C-O3-2 | One-time disclosure: raw proof is not persisted, logged or returned through unrelated responses | §14.2; 0.8C §3.3 | O3 single echo + O7 hygiene | Raw proof returned once on login/refresh | Not in DB, logs, `/me`, error bodies or unrelated APIs | Log-capture + response-shape test | `VERIFIED` (spec) | `NOT RUN` |
| C-O3-3 | Refresh invalidates the old proof and issues a new one; the old proof no longer establishes identity | §14.2; 0.8C §3.3 | F7 v2 delete-old-row + getter | New proof works after refresh | Old `(sid, ctx)` → `401`/zero rows | N7l/N7j transcripts | `VERIFIED` (spec) | `NOT RUN` |
| C-O3-4 | If bootstrap fails after F9, revoke the session; no active orphan | §14.2; 0.8C §3.3 | F8 call on failure path | Failed bootstrap leaves no live session | Orphan check returns zero active rows | Failure-injection transcript | `VERIFIED` (spec) | `NOT RUN` |
| C-O3-5 | Negative tests: failed bootstrap cleanup, proof rotation, old-proof rejection, transaction rollback | §14.2; 0.8C §4.4 | Slice 3 verification set | Tests pass | No skip/xfail | Test output | `NOT RUN` | `NOT RUN` |

### 4.4 O5 — per-backend ledger, expiry, cleanup and pooling (7 conditions)

| ID | Exact requirement | Source | Dependency | Positive test | Negative test | PASS evidence | Gate status | Execution |
|---|---|---|---|---|---|---|---|---|
| C-O5-1 | Every request establishes its own context; no request inherits a previous request's identity | §14.3; 0.8C §3.4 | Setter delete-before-insert + getter validation | Each request bootstraps its own row | Request B after request A sees no A context | N7n pool-reuse transcript | `VERIFIED` (spec) | `NOT RUN` |
| C-O5-2 | Validate backend PID **and** `backend_start`, not PID alone | §14.3; 0.8C §3.4/§3.5 | Ledger key and getter | Matching PID/`backend_start` authorizes | Stale/reused PID with mismatched `backend_start` → no identity | PID-generation mismatch test | `VERIFIED` (spec) | `NOT RUN` |
| C-O5-3 | CSPRNG, unpredictable nonce bound to the current request | §14.3; 0.8C §3.4 | Setter generation and ledger row | Nonce format `^[0-9a-f]{32}$`; unique | Reused/predictable nonce rejected | Nonce uniqueness test | `VERIFIED` (spec) | `NOT RUN` |
| C-O5-4 | Missing/expired/mismatched/invalid context returns no identity — never a legacy-GUC fallback | §14.3; 0.8C §3.5/§3.7; O6 | Getter bodies + error mapping | Valid context authorizes; invalid returns `NULL` | Forged GUC has no effect; expired/mismatched → zero rows/`401` | AC-02/N3/N4/N7d transcripts | `VERIFIED` (spec) | `NOT RUN` |
| C-O5-5 | Explicit cleanup at request completion, with expiry and restricted definer-only sweep as backup | §14.3; 0.8C §3.4 | `end_request_context` + TTL + sweep ownership | Row deleted at teardown; expired rows swept | Runtime/platform/auth cannot execute the sweep | Teardown test + `has_function_privilege` | `VERIFIED` (spec) | `NOT RUN` |
| C-O5-6 | Confirm the actual deployment pooling mode; test session and transaction pooling; reject statement pooling | §14.3; 0.8C §6.4 | Deployment information | Mode documented; session/transaction tests pass | Statement pooling detected → release blocked | Deployment record + pool test | `BLOCKED` | `BLOCKED` |
| C-O5-7 | Concurrency tests: simultaneous requests, connection reuse, rollback, stale contexts, PID-generation mismatch | §14.3; 0.8C §4.4 | Slice 3 negative set | Concurrency suite passes | No cross-request identity leak | Test output | `NOT RUN` | `NOT RUN` |

### 4.5 O11 — `FORCE ROW LEVEL SECURITY` deferral ratification (4 prerequisites)

| ID | Exact prerequisite | Source | Dependency | Positive test | Negative test | PASS evidence | Gate status | Execution |
|---|---|---|---|---|---|---|---|---|
| P-O11-1 | All Phase 1 tests pass | §14.5 | Phase 1 exit | Full AC/N/P/N7 suite green | No skip/xfail | CI artifact | `NOT RUN` | `NOT RUN` |
| P-O11-2 | The definer ownership matrix is stable | §14.5 | Slice 4 ownership normalization + catalog read | All identity-bearing functions definer-owned | No function owned by the migration login after commit | `pg_proc.proowner` snapshot | `BLOCKED` | `BLOCKED` |
| P-O11-3 | The migration/seeding role is documented | §14.5 | Runbook/configuration | Dedicated migration role and DSN documented | No fallback to the runtime DSN in production | Config review + runbook | `NOT VERIFIED` | `NOT RUN` |
| P-O11-4 | A disposable-database round-trip proves maintenance still works | §14.5 | Approved disposable DB | Upgrade/downgrade round-trip passes | No data loss outside the disposable DB | Migration log + before/after catalog | `BLOCKED` | `BLOCKED` |

### 4.6 Supplementary recorded-condition check — O4 (outside the mandated five-decision matrix)

O4 is part of Phase 1 under O9. Its conditions are recorded in §14.6 and are checked here because they are material to Phase 1 readiness.

| ID | Exact requirement | Source | Gate status | Execution |
|---|---|---|---|---|
| C-O4-1 | `begin_public_context(clinic_id)` is read-only and never provides access to user/staff/membership, patient, appointment, invoice, payment, queue, audit, auth-session or context-ledger tables | §14.6 | `NOT VERIFIED` — no design mechanism prevents the public clinic context from satisfying the clinic-only `FOR ALL` policies on `patients`/`appointments` while `clinicflow_app` holds full DML; see §5.3 | `NOT RUN` |
| C-O4-2 | Public booking uses a separate narrowly scoped and authorized booking operation; it does not inherit general write access from the public context | §14.6 | `NOT VERIFIED` — no such operation or credential is defined in Phase 0.8C Slice 2; current code writes through the anonymous runtime session | `NOT RUN` |
| C-O4-3 | Booking returns only the approved confirmation fields plus permitted doctor/service/branch mini-objects; `patient`, `invoice`, `queue` excluded | §14.6; `D-Q5` | `NOT VERIFIED` — `response_model=AppointmentOut` still includes `patient`, `invoice`, `queue` | `NOT RUN` |
| C-O4-4 | Tenant identity comes from trusted server-side clinic resolution, never caller-set identity GUCs | §14.6 | `VERIFIED` (source): slug resolution is server-side in `services/tenancy.py`; the target `begin_public_context(clinic_id)` preserves this | `NOT RUN` |

### 4.7 Matrix summary

| Status | Count | Rows |
|---|---|---|
| `VERIFIED` (specification only) | 14 | O1-1…O1-5; O3-1…O3-4; O5-1…O5-5 |
| `NOT RUN` | 4 | O2-3; O3-5; O5-7; P-O11-1 |
| `BLOCKED` | 5 | O2-1; O2-2; O5-6; P-O11-2; P-O11-4 |
| `NOT VERIFIED` | 2 | O2-4; P-O11-3 |
| **Total (mandated matrix)** | **25** | |

**No mandated condition is execution-verified.** The 14 `VERIFIED` rows confirm that the recorded requirement and the design mechanism agree; they are not test passes.

---

## 5. Architecture assessment

### 5.1 Acceptance-criteria coverage (AC-01–AC-20)

Status is source-level assessment unless marked. Every row is `NOT RUN` as a test.

| AC | Criterion (abridged) | Source-level assessment | Execution |
|---|---|---|---|
| AC-01 | No context → `NULL` getters, zero tenant rows, platform false | Likely satisfiable today only because no GUC is set; not a Phase 1 control | `NOT RUN` |
| AC-02 | Forged user/clinic GUC has no effect | **CURRENTLY FAILS**: getters read caller-set GUCs (`a6fc060e752a:25-38`; `db/session.py:250-271`) | `NOT RUN` |
| AC-03 | Runtime `assert_platform_admin()` denied; F13–F15 not executable | Structurally supported: F12–F15 are platform-only (`d3a7f1c9b205`) | `NOT RUN` |
| AC-04 | Runtime `platform_admins` `SELECT` denied; audit no caller read | Structurally supported: `c2e8b47f1a63` revokes `SELECT` and makes audit clinic-only | `NOT RUN` |
| AC-05 | Guard GUC alone has no effect; other user's password hash cannot change | Structurally supported: guard requires `session_user = 'clinicflow_auth'` (`f7a1c9d2e480`) | `NOT RUN` |
| AC-06 | Runtime `auth_sessions`/`auth_tokens` `INSERT` denied; forged session unusable | Partial: `auth_sessions` `INSERT`/`UPDATE` revoked (`d2e4f7a1b903:242`); `auth_tokens` DML remains (R9) | `NOT RUN` |
| AC-07 | Cross-clinic read/write denied; forged clinic GUC changes nothing | **CURRENTLY FAILS**: clinic GUC is authoritative | `NOT RUN` |
| AC-08 | Membership writes require active clinic admin | Policies enforce this via `app.is_active_clinic_admin` (`b4e7c2a91d38`); forged GUC remains a risk until the flip | `NOT RUN` |
| AC-09 | Revoked/expired proof rejected; proof-less token rejected after cutover | **CURRENTLY FAILS**: access token carries no proof/`sid`/`ctx` | `NOT RUN` |
| AC-10 | No context leak across pooled connections | No ledger today; `after_begin` replays GUC context | `NOT RUN` |
| AC-11 | Patient cannot read clinic-wide rows, or residual is documented | **CURRENTLY FAILS** at DB level (`patient_isolation` is clinic-only); HTTP is self-scoped | `NOT RUN` |
| AC-12 | Only active memberships establish clinic context | Application-level check exists; target DB proof | `NOT RUN` |
| AC-13 | Direct SQL cannot access `app_private.request_context` | `app_private` does not exist yet | `BLOCKED` |
| AC-14 | Runtime cannot execute F1 | Structurally supported (`e4b7c1d9a206`) | `NOT RUN` |
| AC-15 | Platform routes use platform credential; tenant cannot call F11–F15 | Structurally supported for F12–F15 (`d3a7f1c9b205`); F11 intentionally runtime | `NOT RUN` |
| AC-16 | Public routes expose only public columns; anonymous context cannot read non-public columns | **CURRENTLY FAILS** for booking response (`AppointmentOut` includes `patient`/`invoice`/`queue`); public context read boundary undefined | `NOT RUN` |
| AC-17 | Migration round-trip restores prior state; policy count reconciled | `BLOCKED` (no disposable DB); source count is 29 | `BLOCKED` |
| AC-18 | Focused/full suites pass; Ruff clean | `BLOCKED` (no execution); no Phase 1 suites exist | `BLOCKED` |
| AC-19 | No credentials/SQL/exception text/proofs leak via health/ready/errors | **CURRENTLY FAILS** at source: unhandled handler logs full exception; `hide_parameters` absent | `NOT RUN` |
| AC-20 | Setter failures logged without proof/nonce; alerting exists | Target only; no implementation or alerting today | `NOT RUN` |

### 5.2 Design strengths

- The Phase 0.8C context-proof architecture is coherent: a separate proof, domain-separated hash, definer-only ledger, live-session validation, fail-closed getters, delete-before-insert, per-backend `backend_start` binding, and a definer-only sweep.
- The N7 closure is correctly scoped: revoke runtime `auth_sessions` `SELECT`, move F2/F7/F8/F9 to `clinicflow_auth`, and remove the GUC identity path.
- The four-slice roadmap is independently reviewable and reversible before traffic; the cutover plan correctly refuses dual-accept and GUC fallback.
- O7's logging package is specific enough to implement (`hide_parameters=True`, sanitized exception handler, no verbose mode, log-capture tests).

### 5.3 Critical design gap: the public-context authorization boundary

This is the central finding of the gate.

The recorded O4 condition C-O4-1 says `begin_public_context(clinic_id)` must be read-only and must **never provide access** to patient, appointment, invoice, payment, queue, audit, auth-session or context-ledger tables. The Phase 0.8C design does not define how that is enforced.

The actual source makes the gap concrete:

1. `clinicflow_app` holds `SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public` (`ec102d445fbc:95`), and the runtime role inherits those privileges.
2. `patient_isolation` and `appointment_isolation` are `FOR ALL` policies whose `USING` and `WITH CHECK` are only `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL` (`ec102d445fbc:257-268`, `:332-343`).
3. The Phase 1 `begin_public_context(clinic_id)` writes a `public` ledger row with `user_id NULL` and `clinic_id` set (0.8C §3.4/§3.5).
4. The replaced `app.current_clinic_id()` returns that clinic for a `public` context (0.8C §3.5).

Therefore, on the current policy set, a session holding a `public` context would satisfy the `patients` and `appointments` policies for that clinic and could read **and write** those rows, because the runtime credential already has full DML. The public context function itself is read-only, but it changes the value that the table policies trust. That is precisely the access C-O4-1 forbids.

The design needs one explicit mechanism, for example:

- a policy predicate that requires a non-null user identity for sensitive tables (role-aware policy work currently deferred to Phase 2), or
- a separate read-only public credential/role with no tenant-table grants and a projection-only surface, or
- a context kind that `current_clinic_id()` does not expose to tenant-table policies, with public reads served only by definer projections.

None of these is selected or specified in Phase 1. The current public route also queries `clinic_branches`, `services`, `doctors` and `doctor_services` directly (`api/v1/public.py:30-62`), so a projection-only rewrite would overlap with the Phase 3 work O9 defers. This is a scope/design contradiction that must be resolved before Slice 2.

### 5.4 Other current-vs-target contradictions (all scheduled, none a decision reversal)

| # | Contradiction | Source | Phase 1 handling |
|---|---|---|---|
| X1 | Access tokens carry no `ver`/`sid`/`ctx` | `core/security.py:37-48` | Slice 2 |
| X2 | `set_user_context` still writes the identity GUC on login, refresh, tenancy and `after_begin` | `services/auth.py:156,232`; `services/tenancy.py:106,149,203`; `db/session.py:306,333,359,422` | Slice 2 removes identity writes; nothing may remain |
| X3 | `hide_parameters` absent; unhandled handler logs full exception | `db/session.py:12-24,123-130,199-206`; `main.py:145-152`; `core/logging.py:11-20` | Slice 2 |
| X4 | Public booking writes through the anonymous runtime session and returns `AppointmentOut` | `api/v1/public.py:164-193`; `schemas/appointment.py:45-64` | **Unresolved — see §12 U2** |
| X5 | `reset_password` directly `UPDATE`s `auth_sessions` after runtime `UPDATE` was revoked | `services/auth.py:277-297`; `d2e4f7a1b903:242` | **Unresolved — see §12 U3** |
| X6 | `rotate_session` calls F7 and then writes the user GUC | `services/auth.py:194-235` | Slice 2 |
| X7 | F2/F7/F8 remain runtime-executable; `is_active_clinic_admin` ownership not normalized | `e4b7c1d9a206:220-230`; 0.8C §5.4 | Slice 4 |
| X8 | `create_auth_token` directly updates `auth_tokens` | `services/auth.py:248-263` | Out of Phase 1 (R9); must not weaken |
| X9 | Policy-count documentation says 30 in the architecture, 29 in the tracker | `ec102d445fbc` + `b4e7c2a91d38` + `c2e8b47f1a63` | Source count is 29; live count `BLOCKED` |

---

## 6. Dependency graph and sequencing

```
O1 (D1/D-Q3) ──► Slice 1 context store ──► Slice 2 proof/token binding ──► Slice 3 proof tests
O3 (D3)      ──► F9/F7 v2 contracts ─────► Slice 2 call sites ──────────► Slice 3 rotation tests
O5 (D5/D-Q6) ──► ledger/TTL/sweep ───────► Slice 2 after_begin ────────► Slice 3 pool tests ──► pooling confirmation
O6 (D6)      ──► error mapping ──────────► Slice 2 ─────────────────────► Slice 3 no-fallback
O7 (D7)      ──► hide_parameters/logging ► Slice 2 ─────────────────────► Slice 3 leak tests
O4 (D4/D-Q5) ──► [DESIGN GAP] public-context boundary + booking op ─────► Slice 2/3 public tests
O2 (D2/D-Q9) ──► Slice 4 revokes/ownership ─────────────────────────────► Slice 3 ACL tests
O8 (D8/D-Q7) ──► Slice 4 cutover / REVOKE ALL ──────────────────────────► smoke + rollback
O11 (D-Q10)  ──► Stage 5 only (no Phase 1 implementation)
O10/O12      ──► G2 only
```

**Hard sequencing constraints:**

1. O2 must be settled before implementation (recorded O3 condition). It is settled; the *implementation* of the credential move is Slice 4.
2. Stale and Slice 3 must be green before Slice 4.
3. Slice 1 must be merged before Slice 2; Slice 2 must be merged before Slice 3.
4. No cutover before the deployment pooling mode is confirmed (C-O5-6), backup/PITR exists, the worker is stopped, and no mixed application versions are running.
5. The O4 public-context boundary and booking operation must be specified before the public-context work item in Slice 2.
6. O10 and O12 must close before G2, not before Phase 1.
7. No Phase 2, Phase 3, Stage 5, worker outbox, registration/reset/verify or `FORCE RLS` work may be pulled into Phase 1.

---

## 7. Four-slice Phase 1 roadmap

| Slice | Scope | Key files/objects | Entry gate | Exit gate | Rollback |
|---|---|---|---|---|---|
| **1 — Context store** | `app_private` schema; `auth_session_context`; `request_context`; private validators; `begin_request_context`, `begin_clinic_context`, `begin_public_context`, `end_request_context`, `sweep_request_context`; indexes/RLS/ACLs; migration post-checks | New migration `<rev>_sr02_phase1_context_store.py`; DB tests | Owner authorization; approved disposable DB; Slice 1 migration review | Catalog/ACL assertions; setter happy path; wrong/expired/revoked/inactive/PID-mismatch tests; no runtime/platform/auth table grants; `prosecdef`/`proconfig` asserted | Drop `app_private` objects; old app still uses GUCs; safe while Slice 1 is the only deployed change |
| **2 — Trusted application context** | `ver=2` tokens (`sub`, `sid`, `ctx`, `iat`, `exp`, `jti`); typed identity; runtime/platform bootstrap; `after_begin` replay; `accesses_for_user` restore; `begin_clinic_context`; `begin_public_context`; error mapping; `hide_parameters=True`; remove all identity `set_user_context` calls; F7/F9 v2 call sites; **public booking operation and confirmation schema (blocked on clarification)** | `core/security.py`, `api/deps.py`, `db/session.py`, `services/auth.py`, `services/tenancy.py`, `main.py`, `core/config.py`, platform wiring, public router/booking service; tests | Slice 1 merged; O4 clarification; auth/platform DSNs in test env | Unit tests for token parsing/`ver` enforcement; replay/restore; error mapping; platform bootstrap; grep gate for identity GUC writes; login/refresh/logout/me HTTP tests | Revert the code branch; not deployed until Slice 4 |
| **3 — Security verification** | Execute AC-01–AC-20, N1–N20, P1–P15, N7a–N7o, patient HTTP/DB tests, role/grant assertions, pool/concurrency/revocation/error tests, policy-count reconciliation | Test suites and `docs/security/evidence/` | Slices 1–2; disposable DB; sequential pytest; no host DB | Full matrix green; no skip/xfail; ACL matrix; policy count; pool evidence; CI artifact | None; evidence retained; any failure blocks Slice 4 |
| **4 — Controlled cutover** | Replace getter bodies with ledger reads; F2/F7/F8/F9 v2; revoke runtime `auth_sessions` `SELECT`; move auth `EXECUTE`; ownership normalization; grant setters/getters; deploy image; smoke; rollback readiness; **REVOKE ALL legacy sessions** | Cutover migration; `docs/security/evidence/cutover_record.md`; runbook; smoke script | Slices 1–3 green; all approvals; backup/PITR; worker stopped; no mixed versions; pooling confirmed | Post-checks; N7a–N7e; smoke; before/after catalog; owner sign-off | Before traffic: restore backup/redeploy old. After traffic: no getter/revoke downgrade; roll forward or incident recovery |

**Slice 2 scope warning.** As currently written, Phase 0.8C Slice 2 does not include a work item for O4 C-O4-2/C-O4-3. A Phase 1 authorization based on that roadmap would leave a recorded mandatory condition unimplemented. The roadmap above flags the missing item explicitly; it may not be silently dropped.

---

## 8. Migration and rollback strategy

### 8.1 Migrations that Phase 1 would add

| Migration | Contents | Reversibility |
|---|---|---|
| Slice 1 context store | `CREATE SCHEMA app_private`; `auth_session_context`; `request_context`; validation functions; four setters + end + sweep; indexes; `ENABLE ROW LEVEL SECURITY` on the ledger; `REVOKE ALL FROM PUBLIC`; ACLs; post-checks | Downgrade drops the new objects. No tenant data is touched. Safe while Slice 1 is the only deployed change (the old application still uses GUCs) |
| Slice 4 cutover | Replace `app.current_user_id()`/`app.current_clinic_id()` bodies; F2/F7/F8/F9 v2 contracts; `REVOKE SELECT ON auth_sessions FROM clinicflow_app`; move `EXECUTE`; normalize `is_active_clinic_admin` ownership; grant setters/getters; post-checks | Downgrade exists for pre-traffic only. **Never downgrade after the first production request**; roll forward |

No migration was created or applied in this mission.

### 8.2 Required post-checks

Every Phase 1 migration must fail closed if any of the following is not true:

- expected Alembic head;
- function ownership is `clinicflow_definer`;
- `prosecdef = true` and `proconfig` pins `search_path` for every identity-bearing function;
- F1/F2/F7/F8/F9 `EXECUTE` is `clinicflow_auth` only; `PUBLIC` has none;
- runtime/app has `EXECUTE` on F3–F5, F11, `is_active_clinic_admin`, the getters and setters — not on F1/F2/F7/F8/F9 or the sweep;
- `clinicflow_auth` and `clinicflow_platform` have zero direct table grants on `auth_sessions`, `auth_session_context`, `request_context`, `users` and tenant tables;
- runtime/app cannot `SELECT` `auth_sessions` or the private context tables;
- no `PUBLIC` `USAGE` on `app_private`;
- policy count and RLS-table count match the approved set;
- the ledger has RLS enabled with no policy (definer-only access) and is **not** forced.

### 8.3 Rollback rules

1. Rollback is permitted only before the first production request after traffic resumes.
2. A migration post-check failure, a role/grant assertion failure, a mandatory smoke failure, or a non-starting image is a failed cutover: stop, restore the backup/PITR marker, redeploy the previous image, verify the old head/grants, then resume.
3. A migration downgrade is acceptable only if proven reversible, all smoke-created sessions are revoked/deleted first, and no production session exists.
4. Because the old image relies on the GUC identity path, rollback **reopens N7**. It is an emergency containment action and must be recorded as a security incident.
5. After traffic has started, never downgrade the getter/revoke migration. Never "temporarily" re-grant runtime `SELECT` on `auth_sessions` or re-enable GUC getters. Roll forward, or declare an incident and use the approved recovery path.
6. Never restore proof-less token acceptance as a rollback option (O8).

### 8.4 Live-state caveat

The repository head is `d2e4f7a1b903`, but `alembic current`, the actual `pg_policies` count, the RLS/forced counts, the role/grant snapshot and the round-trip are all `BLOCKED`. The Phase 1 cutover record must capture the real pre-state before any migration is applied.

---

## 9. AC/N/P test matrix

### 9.1 AC-01–AC-20

See §5.1. All 20 rows are `NOT RUN` or `BLOCKED` as execution evidence. No AC is claimed as passing.

### 9.2 N7a–N7o (the N7 closure set)

| ID | Test | Expected | Current source assessment | Execution |
|---|---|---|---|---|
| N7a | Runtime `SELECT id, token_hash FROM auth_sessions` | `42501` | **Fails today** — runtime `SELECT` was never revoked | `NOT RUN` |
| N7b | Runtime `EXECUTE app.auth_rotate_session(...)` | `42501` | **Fails today** — F7 remains runtime-executable | `NOT RUN` |
| N7c | Runtime `EXECUTE F2/F7/F8/F9` | `42501` each | Partial: F9 `42501`; F2/F7/F8 executable | `NOT RUN` |
| N7d | Forged user GUC, then tenant/`auth_sessions` read | `NULL` getters; zero rows; `auth_sessions` denied | **Fails today** | `NOT RUN` |
| N7e | Runtime `SELECT` on `app_private` tables | `42501` | `BLOCKED` — objects do not exist yet | `BLOCKED` |
| N7f | Runtime `begin_request_context` with valid `(sid, ctx)` | Success for own request | `BLOCKED` — not implemented | `BLOCKED` |
| N7g | Runtime `begin_request_context` with wrong/blank/legacy proof | `42501`; no row; zero rows | `BLOCKED` | `BLOCKED` |
| N7h | Auth credential table DML | `42501`; only definer functions work | `BLOCKED` — live grant check | `BLOCKED` |
| N7i | Auth executes F2/F7/F8/F9 with valid inputs | Success; v2 contract | `BLOCKED` — v2 not implemented | `BLOCKED` |
| N7j | Two concurrent refreshes with the same old token | One rotation; reuse revokes family | `BLOCKED` | `BLOCKED` |
| N7k | `ver=1`/proof-less token on `/me` and a tenant route | `401 AUTH_CONTEXT_REQUIRED`; no DB identity | **Fails today** — `ver=1` is the only format | `NOT RUN` |
| N7l | Logout, then reuse old access token | `401`/zero rows; context deleted | **Fails today** — no context row | `NOT RUN` |
| N7m | Deactivated user/deleted session with existing ledger row | `NULL` getters; zero rows | **Fails today** — no ledger | `NOT RUN` |
| N7n | Pool reuse: request A then request B with no bootstrap | No A context survives | `NOT RUN` — no ledger | `NOT RUN` |
| N7o | Platform F12–F15 with valid proof vs none | Valid succeeds; none `42501`/zero | Partial: credential split exists; no proof | `NOT RUN` |

### 9.3 N1–N20 and P1–P15

The N1–N20 and P1–P15 identifiers are retained from the Phase 0 record. No Phase 1 execution exists. All rows are `NOT RUN`, with the following source-level exceptions:

- N3/N4 (forged clinic GUC) **currently fail** at source.
- N7 (session-verifier takeover) **currently fails** at source.
- N18 (patient cross-read) is a documented residual under O10.
- N20 (no internal leakage) is **currently unprotected** at source because the unhandled handler logs the exception.

The mandatory-test rule applies: no AC/N/P/N7 test may be skipped, `xfail`ed, quarantined or marked "expected failure" to make a gate pass. A test that cannot run is `BLOCKED`, not `PASS`.

### 9.4 Evidence required for a future `PASS`

For every mandatory row: command, pinned commit/tree, disposable-DB identity, raw output, timestamp and the reviewer's name. A green unit test alone is not evidence for a DB/HTTP control. Evidence must be retained under `docs/security/evidence/` and indexed.

---

## 10. Threats, residual risks and invariants

### 10.1 Mandatory security invariants

| ID | Invariant | Current source status | Phase 1 requirement |
|---|---|---|---|
| MV-1 | No caller-set identity GUC is trusted for authorization | **Violated** — getters read `app.current_*`; login/refresh/tenancy/`after_begin` write them | Getters ledger-only; no identity `set_user_context` calls; grep gate |
| MV-2 | Session IDs are never authentication secrets | No proof exists today; session id is not used as a credential | Keep it that way: `sid` is a locator, `ctx` is the proof |
| MV-3 | Refresh-token hash is never reused as a context proof | No context proof exists | Domain-separated `'ctx:'||raw` hash |
| MV-4 | Runtime has no private-table or session-verifier access | **Violated** — runtime can `SELECT auth_sessions` (no revoke) | Revoke `SELECT`; no `app_private` grants |
| MV-5 | No `PUBLIC` privileged execution | Structurally supported for F1/F9/F12–F15; live ACL `BLOCKED` | Assert `PUBLIC` has no `EXECUTE`/`USAGE` |
| MV-6 | No identity fallback (GUC, cache, runtime credential) | **Violated** — GUC path is the identity authority | Fail closed; no fallback in code or DB |
| MV-7 | No statement pooling | Unconfirmed; no pooler config in repo | Confirm session/transaction mode; reject statement mode |
| MV-8 | No secret/proof leakage in logs, traces, parameters or errors | **Violated** at source — full exception logging; no `hide_parameters` | `hide_parameters=True`; sanitized handler; log-capture tests |
| MV-9 | Tenant isolation is never weakened | At risk: the public-context boundary is undefined and would expose clinic-wide patient/appointment rows | Define the boundary before Slice 2 |
| MV-10 | No unjustified irreversible migration | Slice 1 is reversible; Slice 4 is pre-traffic reversible only | Post-checks; no post-traffic downgrade; roll-forward plan |

### 10.2 Residual risks carried into Phase 1

| ID | Risk | Phase 1 status |
|---|---|---|
| R1 | Definer bug is a total identity compromise | Cannot be eliminated; minimal bodies, pinned `search_path`, review, tests |
| R2 | `clinicflow_auth` compromise allows arbitrary login/refresh/revoke | Separate DSN/secret, no table grants, rotation, alerting |
| R3 | Stolen access token is a bearer compromise until `exp` | Short TTL, no replay claim, TLS, no logging |
| R4 | Statement pooling/proxy breaks backend affinity | Fail closed; deployment confirmation required |
| R5 | Sweep failure leaves expired rows | Getters reject expired rows; storage growth only |
| R6 | Platform bootstrap omitted/bypassed | Fail closed; N7o |
| R7 | Patient DB-level clinic-wide read | O10 pending; G2 stays `PARTIAL` |
| R8 | Legacy refresh sessions at cutover | O8 REVOKE ALL; users re-authenticate |
| R9 | `auth_tokens` DML remains on runtime | Out of Phase 1; must not weaken |
| R10 | Registration/reset/verify remain blocked | Out of Phase 1; see U3 |
| R11 | Worker has no user context | Must not call identity getters; Phase 3 |
| R12 | Policy-count ambiguity | Source 29; live `BLOCKED` |
| R13 | `FORCE RLS` deferred; owners bypass RLS | O11 ratification; Stage 5 |
| R14 | Test harness cannot fully model pooling | Separate roles, disposable DB, evidence review |
| R15 | "Proof" misread as replay-proof/MFA | Explicit non-claims |
| R16 | Mixed-version deploy/rollback reopens N7 | Maintenance window; no post-traffic downgrade |
| R17 | Proof/nonce/hash leakage | O7 package; third-party APM/PG logging must comply |
| R18 | `is_active_clinic_admin` ownership change breaks policies | Verify at Slice 4 |
| **R19** | **Public context grants clinic-wide patient/appointment access** | **New/heightened by Phase 1 if C-O4-1 is not resolved** |

### 10.3 Residual-risk statement

Phase 1 reduces the N7 account-takeover path only if the full Slice 1–4 design is implemented and verified. It does not eliminate bearer-token theft, auth-credential compromise, definer compromise, the patient DB residual, owner `BYPASSRLS`, worker/registration gaps, `auth_tokens` DML, or the new public-context exposure described in §5.3. None is claimed as fixed.

---

## 11. Deployment prerequisites and secret handling

### 11.1 Credential matrix required at cutover

| Credential | Use | Must not |
|---|---|---|
| `clinicflow_rls_runtime` | Clinic-facing runtime, public reads/writes, context setters/getters | Execute F1/F2/F7/F8/F9; read `auth_sessions`/`app_private`; call the sweep |
| `clinicflow_auth` | F1/F2/F7/F8/F9 only | Hold table grants; read/write the context ledger; serve tenant queries |
| `clinicflow_platform` | F12–F15 + context setter/end/getter | Execute auth functions; hold table grants |
| Migration/admin role | Alembic and grants | Be used by the running application |
| `clinicflow_definer` | Function owner (NOLOGIN) | Be a connection identity |

### 11.2 Prerequisites before Slice 4

1. Dedicated DSN and secret for each credential, stored in the deployment secret manager; no secret in the repository or compose file.
2. `DATABASE_MIGRATION_URL` and `DATABASE_RUNTIME_ROLE` documented in the production manifest and runbook (currently absent from `.env.example`).
3. Pooling mode confirmed: session or transaction only; statement pooling prohibited. No PgBouncer configuration exists in the repository; the deployment must state the mode or add the configuration.
4. Bounded pools for runtime/auth/platform; no unbounded overflow in production.
5. `hide_parameters=True` on every engine; PostgreSQL bind-parameter logging disabled or bounded; APM configured not to capture bodies, headers, cookies or bind values.
6. Backup/PITR marker verified; worker stopped; API scaled to zero; no mixed application versions.
7. Maintenance window: target outage ≤ 30 minutes, hard stop 60 minutes.
8. Smoke suite: login, `/me`, refresh, logout, clinic list, cross-tenant denial, patient self-scope, public route, N7a–N7e.
9. Post-cutover monitoring for ≥ 60 minutes: 401/403/503 rates, 5xx, RLS zero-row spikes, sweep behaviour, pool reuse.
10. Runbooks: credential rotation, break-glass session revoke, auth-outage `503`, definer-bug recovery, incident escalation.

### 11.3 Current repository gaps

- `docker-compose.yml` is development-only and does not configure auth/platform/migration DSNs; it also embeds a placeholder secret.
- `backend/Dockerfile` runs migrations and the API with the same environment; without `DATABASE_MIGRATION_URL` the migration falls back to the runtime DSN (`core/config.py:109-111`).
- `.env.example` omits `DATABASE_MIGRATION_URL` and `DATABASE_RUNTIME_ROLE`.
- No production/staging deployment manifest, secret-manager integration, pooler config, or operational runbook exists in the repository.
- These are deployment prerequisites, not Phase 1 code changes. They are `NOT VERIFIED` and must be closed before cutover.

---

## 12. Unresolved issues, contradictions and blockers

### 12.1 Blocking issues

| ID | Issue | Severity | Evidence | Required resolution | Blocks |
|---|---|---|---|---|---|
| **U1** | The public-context authorization boundary is undefined. A `public` ledger row sets `clinic_id`, and the clinic-only `FOR ALL` policies plus full runtime DML would let an anonymous public session read/write `patients` and `appointments`. This violates C-O4-1. | **Critical** | `ec102d445fbc:95,257-268,332-343`; 0.8C §3.4/§3.5; §14.6 C-O4-1 | A written Slice 2 design addendum selecting and specifying the enforcement mechanism (policy predicate, separate read-only credential, or projection-only surface), with negative tests proving anonymous public context cannot reach sensitive tables | Slice 2; Phase 1 authorization |
| **U2** | No separate, narrowly scoped public booking operation is defined. Current booking writes through the anonymous runtime session and returns `AppointmentOut` with `patient`, `invoice` and `queue`. This violates C-O4-2/C-O4-3. | **Critical** | `api/v1/public.py:164-193`; `services/booking.py:275-355`; `schemas/appointment.py:45-64`; §14.6 | Specify the booking operation (function/role/grant), its trusted clinic resolution, and the confirmation-only response schema excluding `patient`, `invoice`, `queue`; add to Slice 2 and Slice 3 tests | Slice 2; Phase 1 authorization |
| **U3** | `reset_password` directly `UPDATE`s `auth_sessions` from the runtime session after runtime `UPDATE` was revoked in Phase 0.6. This is a functional/security consistency defect: the path is likely broken and it contradicts the "auth lifecycle only through definer functions" direction. | **High** | `services/auth.py:277-297`; `d2e4f7a1b903:242` | Classify it explicitly: either move reset/revoke to the auth principal/F8 in Phase 1 Slice 2, or record it as a known out-of-scope functional gap with a test demonstrating the current behaviour. Do not leave it implicit. | Slice 2 review; O2 consistency |
| **U4** | No approved disposable database is available to this gate, so the live baseline (roles, memberships, grants, function ownership/ACLs, policy count, RLS/forced counts, round-trip) cannot be verified. | **High (process)** | §2.9 | Owner authorizes a disposable `127.0.0.1:55432/clinicflow_rls*` database and credentials for Slice 1 and Slice 3; re-run the baseline snapshot | Slice 1; Slice 3; P-O11-4 |
| **U5** | Deployment pooling mode is unconfirmed; no pooler configuration exists in the repository. | **Medium (release)** | §2.8; C-O5-6 | Deployment record confirms session or transaction pooling and rejects statement pooling; add the configuration if a pooler is introduced | Slice 4; O5 C-O5-6 |
| **U6** | Production credential/secret matrix and runbooks are incomplete in the repository (`docker-compose` dev-only; `.env.example` omits migration role; Dockerfile migrates with the runtime DSN by default). | **Medium** | §2.8; §11.3 | Add a production deployment manifest and runbook outside Phase 1 code scope; do not deploy Phase 1 without it | Slice 4; O2 C-O2-4; P-O11-3 |
| **U7** | O10 (patient residual) and O12 (GUC-removal acknowledgment) remain `PENDING`. | **G2-only** | §14; 0.8C §12 | Owner records O10/O12 before G2 | G2 only — not Phase 1 |
| **U8** | G2 evidence is absent: every AC/N/P/N7 row is `NOT RUN` or `BLOCKED`; G2 remains `PARTIAL`. | **Status** | §9 | Execute Slice 3 and retain evidence | G2 only |

### 12.2 Non-blocking observations to carry into implementation

- `rotate_session` still calls `set_user_context` after F7 (`services/auth.py:232`); Slice 2 must remove it.
- `create_auth_token` directly updates `auth_tokens` (`services/auth.py:248-263`); R9 residual, out of Phase 1, must not be widened.
- `is_active_clinic_admin` ownership is described as migration-owned in 0.8C §5.4; Slice 4 must normalize it and re-run recursion tests.
- The architecture's "30 policies" is stale; the source chain produces 29. The live count remains `BLOCKED`. G2-02 must reconcile against the catalog, not the document.
- The test tree is flat and has no `tests/security/` directory; Slice 3 must create the Phase 1 suites rather than assuming they exist.
- The access-token `jti` is currently random but unused for replay detection; Phase 1 does not add replay protection, and the design must not claim it does.

### 12.3 Explicitly recorded contradictions

| # | Contradiction | Resolution status |
|---|---|---|
| C1 | O4's four conditions are recorded after Phase 0.8C and are not reflected in the authoritative Slice 2 design | **Open — U1/U2** |
| C2 | O4 requires the public context to be read-only, while O9 defers the full public projection rewrite to Phase 3 and the current public routes query tenant tables directly | **Open — requires a narrow Phase 1 mechanism that does not pull Phase 3 forward** |
| C3 | Phase 0.6 revoked runtime `auth_sessions` `UPDATE`, but `reset_password` still performs a direct update | **Open — U3** |
| C4 | Architecture says 30 policies; the migration chain produces 29 | Source reconciles to 29; live count `BLOCKED` |
| C5 | `.env.example` documents auth/platform DSNs but not the migration DSN/role, while the Dockerfile migrates with the runtime DSN by default | **Open — U6** |

---

## 13. Final verdict

### 13.1 Verdict

**`NOT READY — DESIGN OR SECURITY CLARIFICATION REQUIRED`**

### 13.2 Why

All Class A decisions are recorded, and the O1/O2/O3/O5/O11 conditions are internally consistent with the Phase 0.8C design at the specification level. The blocker is not a missing decision. It is a missing **Phase 1 implementation design** for a recorded mandatory condition:

- O4 C-O4-1 requires the anonymous public context to be read-only and to provide no access to patient/appointment tables. With the current policy set and full runtime DML, a `public` context that sets `clinic_id` would satisfy the clinic-only `FOR ALL` policies on those tables. The design does not specify the mechanism that prevents this.
- O4 C-O4-2/C-O4-3 require a separate, narrowly scoped booking operation and a confirmation-only response. Phase 0.8C Slice 2 has no work item for either, and the current implementation does both the opposite: it writes through the anonymous runtime session and returns `patient`, `invoice` and `queue`.

Implementing Phase 1 as currently designed would therefore leave a recorded mandatory condition unimplemented and could introduce a clinic-wide patient/appointment exposure for anonymous public traffic. That is a design/security clarification, not an implementation detail.

Two further items reinforce the verdict: the live database baseline is unverifiable without an approved disposable database, and the reset-password path contradicts the Phase 0.6 privilege model. Neither is a reason to reopen a decision; both must be classified before implementation.

### 13.3 What would move the gate to `READY FOR OWNER AUTHORIZATION`

A subsequent gate may return `READY FOR OWNER AUTHORIZATION` only when all of the following are recorded:

1. A written Slice 2 design addendum that selects and specifies the public-context enforcement mechanism and proves, with planned negative tests, that anonymous `public` context cannot read or write `patients`, `appointments`, `invoices`, `payments`, `queue_entries`, `audit_logs`, auth sessions or the context ledger.
2. A written Slice 2 design for the separate public booking operation and the confirmation-only response schema (excluding `patient`, `invoice`, `queue`).
3. An explicit classification of the reset-password path: fixed in Phase 1 Slice 2 or recorded as an out-of-scope functional gap with evidence.
4. An approved disposable database and credentials for the Slice 1/3 baseline snapshot and round-trip.
5. A confirmed deployment pooling mode (session/transaction only; statement prohibited).
6. A production credential/secret and runbook plan sufficient for O2 C-O2-4 and O11 P-O11-3.
7. A re-run of this gate that updates the `BLOCKED`/`NOT VERIFIED` rows with real evidence.

### 13.4 What this verdict does not mean

- It does not reject or reopen O1–O9, O11, `D-Q2` or `D-Q5`.
- It does not approve G2 or move G2 from `PARTIAL`.
- It does not approve Phase 2, Phase 3 or Stage 5.
- It does not start Phase 1, Slice 1, or any implementation work.
- It does not authorize database access, deployment or credential changes.

### 13.5 Stop statement

This gate is a read-only readiness assessment. No code, schema, SQL, migration, role, grant, policy, function, credential, environment, database, test, deployment, commit or push was performed. Phase 1 remains **unauthorized**. The owner must issue a separate explicit authorization, and the clarifications in §13.3 must be resolved first.

---

## Appendix A — Inspection crosswalk

| Topic | Primary source |
|---|---|
| Owner decisions and verbatim conditions | `docs/security/SR02_PHASE0_SLICE_0_09.md` §14.1–§14.10 |
| Phase 1 architecture and slices | `docs/security/SR02_PHASE0_SLICE_0_08C.md` §3–§13 |
| Acceptance criteria | `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md` §10 |
| Migration chain | `backend/alembic/versions/*.py` (11 revisions; head `d2e4f7a1b903`) |
| Runtime session/context | `backend/app/db/session.py`; `backend/app/db/rls.py` |
| Request identity/dependencies | `backend/app/api/deps.py` |
| Auth lifecycle | `backend/app/services/auth.py`; `backend/app/api/v1/auth.py` |
| Public flow | `backend/app/api/v1/public.py`; `backend/app/services/booking.py`; `backend/app/services/tenancy.py` |
| Response schema | `backend/app/schemas/appointment.py` |
| Token claims | `backend/app/core/security.py` |
| Logging | `backend/app/main.py`; `backend/app/core/logging.py` |
| Config/deployment | `backend/app/core/config.py`; `backend/.env.example`; `docker-compose.yml`; `backend/Dockerfile` |
| Test harness | `backend/tests/conftest.py` |

## Appendix B — Status ledger for this gate

| Item | Result |
|---|---|
| Class A decisions re-read and matched | 10/10 (`O1`–`O9`, `O11`) |
| `D-Q2` / `D-Q5` | Accepted; no change |
| Mandated condition rows | 25 (14 spec-verified, 4 not run, 5 blocked, 2 not verified) |
| O4 supplementary rows | 4 (1 spec-verified, 3 not verified) |
| Live database assertions | None executed |
| Tests executed | 0 |
| Files changed by this mission | 1 new gate document + 1 tracker status entry |
| Phase 1 started | **No** |
| G2 | **`PARTIAL`** |
