# SR-02 Phase 1 — Design Remediation (Phase 0.9B)

**Document ID:** SR02-P1-DESIGN-0.9B
**Date:** 2026-11-09
**Status:** Design and documentation only. **Not** an authorization to implement Phase 1.
**Input gate:** `docs/security/SR02_PHASE1_PREIMPLEMENTATION_GATE.md` — verdict `NOT READY — DESIGN OR SECURITY CLARIFICATION REQUIRED`
**Authoritative design inputs:** `SR02_PHASE0_SLICE_0_09.md` (O1–O12), `SR02_PHASE0_SLICE_0_08C.md`, `SR02_TRUSTED_IDENTITY_ARCHITECTURE.md`, `SR02_IMPLEMENTATION_DECISION_BRIEF.md`, `STAGE4_SECURITY_REMEDIATION.md`
**Migration head at inspection:** `d2e4f7a1b903` (11 linear revisions)
**Phase 1 state:** **NOT STARTED**
**G2 state:** **`PARTIAL`**

---

## Status vocabulary

| Tag | Meaning in this document |
|---|---|
| **VERIFIED IN SOURCE** | Read directly from the repository at the cited path/line. No database was contacted. |
| **VERIFIED IN DISPOSABLE DATABASE** | Executed against an owner-authorized disposable database and evidenced. **No occurrence in this document.** |
| **PROPOSED** | A design in this document. Not approved, not implemented, not tested. |
| **NOT VERIFIED** | Cannot be established from the repository or from executed tests. |
| **BLOCKED** | Requires an external authorization or environment that is absent. |
| **NEEDS OWNER DECISION** | Requires an explicit owner response before implementation. Not a reopening of a recorded Class A decision. |

**Safety statement.** This document is the only artefact produced by Phase 0.9B. No application code, migration, SQL, role, privilege, policy, function, credential, environment variable, database, test, deployment, commit or push was created or executed. No database was contacted. No secret is printed. Phase 1 remains unauthorized.

**Scope statement.** This document resolves the six design blockers A–F in the gate (gate IDs U1–U6). It does not reopen O1–O9, O11, `D-Q2` or `D-Q5`. It does not pull Phase 2, Phase 3, Phase 4b, registration, worker outbox, role-aware policies or `FORCE RLS` into Phase 1. Gate items U7/U8 are G2-only and are not resolved here.

**Blocker key used throughout.**

| This document | Gate ID | Subject |
|---|---|---|
| Blocker A | U1 | Anonymous public-context authorization boundary |
| Blocker B | U2 | Dedicated public booking operation and confirmation-only response |
| Blocker C | U3 | `reset_password` direct `auth_sessions` `UPDATE` contradiction |
| Blocker D | U4 | Disposable-database verification plan |
| Blocker E | U5 | Deployment pooling architecture |
| Blocker F | U6 | Production credential/secret and runbook architecture |
| (not A–F) | U7/U8 | O10/O12 pending and G2 evidence — **G2-only, unchanged** |

---

## 1. Executive summary

### 1.1 What was wrong

The gate found that the recorded O4 conditions were not carried into the Phase 1 design:

1. A `public` context wrote the resolved clinic id into `app.current_clinic_id`. The `patient_isolation` and `appointment_isolation` policies are `FOR ALL TO clinicflow_app` and trust that GUC, while `clinicflow_app` holds `SELECT, INSERT, UPDATE, DELETE ON ALL TABLES`. Anonymous public traffic could therefore read and write clinic-wide patient and appointment rows. The public handler also returned `AppointmentOut`, which includes `patient`, `invoice` and `queue` (`backend/app/api/v1/public.py:164-193`; `backend/app/services/booking.py:275-355`; `backend/app/schemas/appointment.py:45-64`).
2. No separate, narrowly scoped booking operation existed. Booking wrote through the same anonymous runtime session and inherited general DML.
3. `reset_password` performed a direct `AuthSession.__table__.update()` (`backend/app/services/auth.py:292-296`) after runtime `UPDATE` on `auth_sessions` was revoked (`backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:242`).

### 1.2 What this document resolves

| Blocker | Resolution | Status | DB-enforced? |
|---|---|---|---|
| A | Dedicated `clinicflow_public` login principal with **zero table grants**; function/projection-only public surface; public context created by slug inside a definer function; **restrictive** context-kind policies denying `public` on every sensitive tenant table | **PROPOSED** (complete design) | Yes — two independent DB barriers |
| B | Single `app.public_create_booking(...)` definer operation; trusted slug resolution inside the function; server-side slot revalidation; idempotency, audit and outbox inside the transaction; `PublicBookingConfirmation` returns no patient, invoice, queue or internal UUIDs | **PROPOSED** (complete design + contracts) | Yes — function is the only public write path |
| C | Remove the runtime `UPDATE`; new auth-principal functions `app.auth_consume_password_reset(...)` and `app.auth_revoke_all_sessions(...)`; reset route moves to the `clinicflow_auth` DSN; concurrency protocol specified; no runtime shortcut | **PROPOSED** (complete design) | Yes — auth-only `EXECUTE`, runtime `UPDATE` stays revoked |
| D | Full disposable-database verification plan (host `127.0.0.1`, port `55432`, `clinicflow_rls*`, dedicated principals, read/write split, reset, round-trip, catalog queries, prohibited targets) | **BLOCKED** — owner authorization absent; no DB contacted | n/a |
| E | Pooling architecture: current `QueuePool`; **session pooling or direct connections only**; statement pooling prohibited; transaction pooling **not supported** because the context ledger is keyed by `pg_backend_pid()`; `after_begin` replay; readiness probe detects mode change | **PROPOSED** + **NEEDS OWNER DECISION** (deployment mode) | Partly — readiness probe is runtime-enforced |
| F | Full credential matrix, DSN ownership, migration-vs-traffic split, role creation, rotation, pool sizing, health checks, monitoring, redaction, incident response, runbook | **PROPOSED** + **NEEDS OWNER DECISION** (production manifest/secret store) | Yes — grants are DB-enforced; operational plan is not |

### 1.3 Bottom line

- Blocker A is closed **at design level** with a mechanism that is enforced by PostgreSQL grants and RLS, not by application checks. Anonymous public context can no longer reach `patients`, `appointments`, invoices, payments, queue, audit, auth or the context ledger.
- Blocker B is closed **at design level** with a defined function, request/response schema, error map, transaction boundary, idempotency, rate-limit and audit behaviour, and a confirmation-only contract.
- Blocker C is closed **at design level**. The contradiction is removed rather than documented away: reset and session revocation move to the auth principal through definer functions.
- Blockers D, E and F are **not closable from the repository**. D needs owner authorization for a disposable database; E needs a recorded deployment pooling mode; F needs an approved production credential/runbook plan. This document supplies the exact plan for each, so the owner can close them by decision or environment.
- No test is claimed as run. Every matrix row in §13 is `NOT RUN`.
- Phase 1 scope is unchanged: four slices, O1–O9 and O11 only, no Phase 2/3/4b work.
- **Final verdict: `READY WITH EXPLICITLY LISTED EXTERNAL BLOCKERS`.** This is a recommendation only and is not owner authorization.

### 1.4 What this document does not do

It does not approve Phase 1, Slice 1, G2, Phase 2, Phase 3, Stage 5, a database connection, a deployment, a credential change or a migration. It does not reopen O1–O9, O11, `D-Q2` or `D-Q5`. It does not modify any file other than itself and the tracker status entry in `STAGE4_SECURITY_REMEDIATION.md`.

---

## 2. Source evidence

### 2.1 Method

Every source claim below was read from the working tree on 2026-11-09 with the repository at branch `main`, migration head `d2e4f7a1b903`. No database was contacted, so no claim in this document is tagged `VERIFIED IN DISPOSABLE DATABASE`. Where the repository is silent, the claim is `NOT VERIFIED` or `BLOCKED`.

### 2.2 Verified facts used by the design

| # | Fact | Evidence | Tag |
|---|---|---|---|
| E1 | Public booking route is `POST /api/v1/public/clinics/{slug}/book`, returns `response_model=AppointmentOut`, uses `get_anonymous_request_db`, resolves the slug, calls `find_or_create_patient` then `create_booking`. | `backend/app/api/v1/public.py:164-193` | **VERIFIED IN SOURCE** |
| E2 | `get_public_clinic` resolves an active clinic through `app.public_clinic_profile` and then calls `set_clinic_context(db, row["id"])`. | `backend/app/services/tenancy.py:87-125` | **VERIFIED IN SOURCE** |
| E3 | `resolve_clinic` validates active membership **before** setting the clinic GUC; `accesses_for_user` also sets the GUC per membership. | `backend/app/services/tenancy.py:128-160`, `:163-239` | **VERIFIED IN SOURCE** |
| E4 | `clinicflow_app` receives `GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public`, sequence usage and default privileges. | `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:93-103` | **VERIFIED IN SOURCE** |
| E5 | `patient_isolation` and `appointment_isolation` are `FOR ALL TO clinicflow_app` with `USING`/`WITH CHECK` of `clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL`. A `public` context that sets the clinic GUC satisfies both. | `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:255-268`, `:323-343` | **VERIFIED IN SOURCE** |
| E6 | `create_booking` writes `Appointment`, invoice/invoice items, status history, audit and idempotency, commits, then `_load_appointment` eager-loads patient/invoice/payments/refunds/queue/history and returns `appointment_out`. Booking does **not** create a queue entry (queue is created later); the response can still contain `queue` if one exists. | `backend/app/services/booking.py:50-73`, `:122-177`, `:231-355`; `backend/app/services/serializers.py:41-90` | **VERIFIED IN SOURCE** |
| E7 | `AppointmentOut` contains `patient`, `doctor`, `service`, `branch`, `invoice`, `queue`, plus `clinic_id` and internal `id`. | `backend/app/schemas/appointment.py:45-64` | **VERIFIED IN SOURCE** |
| E8 | `PublicBookingRequest` accepts `doctor_id`, `service_id`, `start_at`, patient name/phone/email and an optional `idempotency_key`. | `backend/app/schemas/appointment.py:79-90` | **VERIFIED IN SOURCE** |
| E9 | `RLSSession.after_begin` replays only `app.current_user_id` and `app.current_clinic_id` from `session.info["rls_context"]`, using `set_config(..., is_local=true)`. | `backend/app/db/session.py:37-80` | **VERIFIED IN SOURCE** |
| E10 | Runtime engine is a SQLAlchemy `QueuePool` with `pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`, `READ COMMITTED`; platform `5/10`; auth `2/3`. No pooler is configured anywhere in the repository. | `backend/app/db/session.py:12-20`, `:123-129`, `:198-206` | **VERIFIED IN SOURCE** |
| E11 | `create_session` calls `app.auth_create_session` (F9) on the auth credential; `authenticate` calls F1 then `set_user_context` + F2; `rotate_session` calls F7 then `set_user_context`; `revoke_session` calls F8. | `backend/app/services/auth.py:65-98`, `:100-161`, `:194-236`, `:238-246` | **VERIFIED IN SOURCE** |
| E12 | `reset_password` selects the token on the request session, updates the user through `allow_user_security_updates`, then executes `AuthSession.__table__.update()` directly. | `backend/app/services/auth.py:277-297` | **VERIFIED IN SOURCE** |
| E13 | Runtime `INSERT, UPDATE` on `auth_sessions` is revoked; `app.auth_create_session` is auth-only (`GRANT EXECUTE TO clinicflow_auth`, `REVOKE EXECUTE FROM clinicflow_app`). | `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:235-242` | **VERIFIED IN SOURCE** |
| E14 | F2, F7 and F8 remain executable by `clinicflow_app`; F1/F9 are auth-only; F11 is runtime; F12–F15 are platform-only. | `backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py:214-230`; `d9c2e4b17f60:58-82`; `d3a7f1c9b205` | **VERIFIED IN SOURCE** |
| E15 | The user-security guard requires `session_user = 'clinicflow_auth'` plus the update GUC, or the definer/superuser paths; a runtime `session_user` fails. | `backend/alembic/versions/f7a1c9d2e480_sr02_phase0_05_guard_principal_gate.py:18-31`, `:86-140` | **VERIFIED IN SOURCE** |
| E16 | `verify_email` also updates a guarded user column through `allow_user_security_updates` while the route uses `get_db` (runtime, no auth principal). | `backend/app/services/auth.py:300-315`; `backend/app/api/v1/auth.py:149-153` | **VERIFIED IN SOURCE** |
| E17 | `get_db` is a plain `SessionLocal` dependency with no identity/context. | `backend/app/db/session.py:281-291`; `backend/app/api/v1/auth.py:17`, `:116-156` | **VERIFIED IN SOURCE** |
| E18 | `create_auth_token` inserts `auth_tokens` directly from the runtime session. | `backend/app/services/auth.py:248-268` | **VERIFIED IN SOURCE** |
| E19 | Access tokens carry only `sub/type/iat/exp/jti`; refresh tokens are `secrets.token_urlsafe(48)`; `hash_token` is plain SHA-256. | `backend/app/core/security.py:37-68` | **VERIFIED IN SOURCE** |
| E20 | `JsonFormatter` emits the message, request id and full `formatException`; no redaction filter exists. | `backend/app/core/logging.py:10-25` | **VERIFIED IN SOURCE** |
| E21 | Rate limiting is an in-memory, per-process token bucket, enabled only in production, with a single global limit; health/ready are exempt. | `backend/app/main.py:60-62`; `backend/app/core/rate_limit.py:201-215` | **VERIFIED IN SOURCE** |
| E22 | `DATABASE_URL` is the runtime DSN; `DATABASE_MIGRATION_URL` exists in settings and falls back to `DATABASE_URL`; `DATABASE_RUNTIME_ROLE` exists; `DATABASE_AUTH_URL` and `DATABASE_PLATFORM_URL` are documented as dedicated and fail closed. | `backend/app/core/config.py:42-56`; `backend/.env.example:2-11` | **VERIFIED IN SOURCE** |
| E23 | Alembic uses `settings.migration_database_url` and exports `DATABASE_RUNTIME_ROLE`. | `backend/alembic/env.py:12-20` | **VERIFIED IN SOURCE** |
| E24 | The API container runs `alembic upgrade head && uvicorn ...` with the runtime environment; `.env.example` omits `DATABASE_MIGRATION_URL` and `DATABASE_RUNTIME_ROLE`. | `backend/Dockerfile:15`; `backend/.env.example:1-11` | **VERIFIED IN SOURCE** |
| E25 | `docker-compose.yml` is development-only: one `clinicflow` superuser-ish bootstrap role, one DSN, placeholder secret, host port `5433`. | `docker-compose.yml:1-34` | **VERIFIED IN SOURCE** |
| E26 | CI runs a single `clinicflow/clinicflow` service on `5432` and does not use the disposable-DB guard. | `.github/workflows/ci.yml:14-27` | **VERIFIED IN SOURCE** |
| E27 | The test harness hard-fails unless every DSN targets `127.0.0.1`/`localhost`, port `55432`, database prefix `clinicflow_rls`, distinct principals. | `backend/tests/conftest.py:24-121` | **VERIFIED IN SOURCE** |
| E28 | The migration chain creates `clinicflow_auth`, `clinicflow_platform` and `clinicflow_definer`, and sets login passwords from environment values; therefore the migration principal needs `CREATEROLE` (or roles must be pre-created). | `e4b7c1d9a206:94-114`, `:293-323`; `d3a7f1c9b205:79-99`, `:286-320`; `d9c2e4b17f60:602-609` | **VERIFIED IN SOURCE** |
| E29 | `appointments` has an `EXCLUDE USING gist` no-double-booking constraint on `(clinic_id, doctor_id, tstzrange(occupied_start_at, occupied_end_at))` for confirmed/checked-in/in-progress non-walk-in rows; `btree_gist` is installed. | `backend/alembic/versions/a39c3680c0c7_initial_schema.py:24`, `:740-751` | **VERIFIED IN SOURCE** |
| E30 | `generate_slots` enforces `allow_public_booking`, `min_notice_minutes`, `max_advance_days`, date-range cap and uses clinic settings; `resolve_service` validates doctor/service/branch membership. | `backend/app/services/availability.py:120-169`, `:276-296` | **VERIFIED IN SOURCE** |
| E31 | `IdempotencyKey` has `(scope, key)` unique, `request_hash`, `response_json`, `status_code`, `expires_at`. | `backend/app/models/platform.py:96-111` | **VERIFIED IN SOURCE** |
| E32 | `audit_logs` is written through `write_audit(clinic_id, actor_user_id, action, resource_type, resource_id, meta, request_id)`; there is a clinic-only policy and platform `SELECT` is revoked. | `backend/app/services/audit.py:10-30`; `c2e8b47f1a63` | **VERIFIED IN SOURCE** |
| E33 | F8 (`app.auth_revoke_session(text)`) revokes one session by token hash and is executable by `clinicflow_app`. | `d9c2e4b17f60:208-227`; `e4b7c1d9a206:222-230` | **VERIFIED IN SOURCE** |
| E34 | F9 (`app.auth_create_session`) inserts a session for an active user and is auth-only. | `d2e4f7a1b903:73-121`, `:238-240` | **VERIFIED IN SOURCE** |
| E35 | Public route registration is mounted under `/api/v1/public`; `main.py` installs CORS, security headers, correlation and the production-only rate limit; unhandled exceptions are logged with `logger.exception` and mapped to a generic 500. | `backend/app/main.py:60-120`; `backend/app/api/v1/public.py:1-20` | **VERIFIED IN SOURCE** |

### 2.3 Source-level baseline counts

| Item | Value | Tag |
|---|---|---|
| Linear migrations to head | 11, head `d2e4f7a1b903` | **VERIFIED IN SOURCE** |
| RLS-enabled tables in the source chain | 26 | **VERIFIED IN SOURCE** |
| `FORCE ROW LEVEL SECURITY` tables | 0 | **VERIFIED IN SOURCE** |
| Policies produced by the source chain | 29 (architecture's “30” is stale) | **VERIFIED IN SOURCE** |
| `clinicflow_auth` direct table grants | 0 | **VERIFIED IN SOURCE** |
| `clinicflow_platform` direct table grants | 0 | **VERIFIED IN SOURCE** |
| `clinicflow_app` tenant table grants | full `SELECT/INSERT/UPDATE/DELETE` except the R1–R8 revokes | **VERIFIED IN SOURCE** |
| Access-token claims | `sub`, `type`, `iat`, `exp`, `jti` only | **VERIFIED IN SOURCE** |
| Tests executed for this mission | 0 | **VERIFIED IN SOURCE** |

### 2.4 What could not be verified

| Item | Reason | Tag |
|---|---|---|
| Live roles, memberships, role attributes | No disposable DB authorized | **BLOCKED** |
| Live grants, function owners, `prosecdef`, `proconfig`, `EXECUTE` ACLs | No disposable DB authorized | **BLOCKED** |
| Live policy count, `relrowsecurity`, `relforcerowsecurity` | No disposable DB authorized | **BLOCKED** |
| Migration round-trip (`upgrade → downgrade → upgrade`) | No disposable DB authorized | **BLOCKED** |
| Deployment pooling mode / pooler presence | Not recorded, not in repository | **NOT VERIFIED** |
| Production credential ownership, secret store, rotation history | Not in repository | **NOT VERIFIED** |
| Whether the current reset/verify paths fail at runtime | Inferred from guard + grants; not executed | **NOT VERIFIED** (design-level inference) |

---

## 3. Blocker A — anonymous public-context authorization boundary (gate U1)

### 3.1 The defect, precisely

Today an anonymous request to `POST /api/v1/public/clinics/{slug}/book` runs on `clinicflow_rls_runtime`, which inherits `clinicflow_app` (`ec102d445fbc:90`, `b1d4f6a90c72`). `get_public_clinic` resolves the slug and calls `set_clinic_context` (`tenancy.py:106`). From that point:

- `app.current_clinic_id()` returns a real clinic id;
- `patient_isolation` and `appointment_isolation` are `FOR ALL TO clinicflow_app` with `USING` **and** `WITH CHECK` on that id (`ec102d445fbc:255-268`, `:323-343`);
- `clinicflow_app` holds `SELECT, INSERT, UPDATE, DELETE` on all tables (`ec102d445fbc:93-96`).

Therefore the anonymous public session has the same row-level authority as a clinic staff session, limited only by the clinic id it just derived from a **public URL slug**. Slug knowledge is not a secret (the directory is public). The resulting exposure is clinic-wide patient and appointment read/write, plus invoices, payments, queue entries, counters and audit, because those tables are also clinic-scoped and fully granted.

This is a **DB** defect, not a handler defect. Any fix that only stops the handler from reading is insufficient: SQL injection, a future refactor, or a misplaced query in a public service would re-open it.

### 3.2 Requirements the design must satisfy

| ID | Requirement | Source |
|---|---|---|
| A-R1 | `begin_public_context` must never reach user, staff, membership, patient, appointment, invoice, payment, queue, audit, auth-session or context-ledger tables. | O4 C-O4-1 |
| A-R2 | Public booking must not inherit general write access from the public context; it uses a separate, narrowly scoped operation. | O4 C-O4-2 |
| A-R3 | The public booking response is confirmation-only. | O4 C-O4-3 |
| A-R4 | Tenant identity comes from trusted server-side clinic resolution, never caller-set identity GUCs. | O4 C-O4-4 |
| A-R5 | The guarantee is enforced by the database, not by application conditionals. | Gate §13.3 item 1 |
| A-R6 | Negative tests must prove the anonymous public context cannot read or write the sensitive set, including with forged GUCs. | Gate U1 |

### 3.3 Alternatives evaluated

| # | Alternative | What it would guarantee | Why it is not selected (or how it is used) |
|---|---|---|---|
| 1 | Keep one runtime principal; add Python checks (`if public: deny`) | Nothing at DB level. Bypassed by any direct query, injection or refactor. | **Rejected.** Violates A-R5. |
| 2 | Keep one runtime principal; add RLS `context_kind` predicate only | DB-enforced row filtering while the context ledger is intact. But the principal still holds full DML and `EXECUTE` on every privileged function (F2/F7/F8/F11). A single policy regression or a ledger tamper path exposes tenant-wide data. | **Rejected as the primary barrier.** Retained as defense-in-depth layer 2. |
| 3 | Separate public **schema** (`public_api`) with views and no access to `public` schema | Strong isolation, but PostgreSQL `search_path`/`USAGE` mistakes and definer-owned views still cross schemas; live tables must move or be mirrored, which is a large migration. | **Rejected for Phase 1** (scope/operational risk). |
| 4 | Per-tenant database or per-tenant role | Strongest isolation, but changes the tenancy model and deployment cost; outside Phase 1 and not required by O4. | **Rejected for Phase 1.** |
| 5 | Dedicated `clinicflow_public` login principal with **zero table grants** and `EXECUTE` on a closed function set | The database physically refuses table DML with `42501`, regardless of GUCs, SQL injection, handler bugs or ledger state. | **Selected as layer 1 (primary).** |
| 6 | Restrictive RLS policies denying `context_kind='public'` on sensitive tables | Second independent barrier if a future migration grants a table to the public principal or if a public context is created on the runtime principal. | **Selected as layer 2.** |
| 7 | Projection functions/views returning only public fields (never raw rows) | Least data by construction; no patient, invoice, queue or internal identifiers cross the boundary. | **Selected as layer 3.** |
| 8 | Read replica with restricted views | Extra infrastructure and no write path for booking; does not solve booking. | **Rejected.** |

**Selected architecture = 5 + 6 + 7.** The barriers are independent:

1. **Grant barrier:** `clinicflow_public` has no `USAGE` on `public`? No — it needs `USAGE` to call functions, but **zero table/sequence grants** on tenant tables. Table access fails with `42501` before RLS is evaluated.
2. **Policy barrier:** restrictive policies deny `public` context on every sensitive table for `clinicflow_app` and its inheritors. If layer 1 is ever weakened by a grant, layer 2 still filters.
3. **Projection barrier:** even the permitted public reads are function results with fixed columns, not table rows. There is no `SELECT *` path.

### 3.4 Principal and grant design

New role (created by a Phase 1 migration or by the operator; see §15):

```sql
-- Illustrative DDL. Not applied.
CREATE ROLE clinicflow_public
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
-- Password supplied out-of-band by the deployment secret store, never in SQL text.
REVOKE ALL ON SCHEMA public FROM clinicflow_public;
GRANT USAGE ON SCHEMA public TO clinicflow_public;
-- No GRANT on any table or sequence in schema public. Not one.
GRANT USAGE ON SCHEMA app TO clinicflow_public;
```

`clinicflow_public` is **not** a member of `clinicflow_app` and not a member of `clinicflow_definer`. Membership in `clinicflow_app` would immediately re-grant all tenant DML and destroy the boundary.

Function/ACL set — public `EXECUTE` to `clinicflow_public` (and the existing runtime grant where noted), `REVOKE ALL ... FROM PUBLIC` on each:

| Function | Signature | Returns | Purpose |
|---|---|---|---|
| F19 `app.begin_public_context` | `(p_slug text)` | clinic profile columns | Resolve an **active** clinic by slug inside the definer and write a `public` context row. No arbitrary clinic id accepted. |
| F10b `app.public_clinic_profile` | `(p_slug text)` | profile columns | Existing profile read; keep runtime `EXECUTE`, add `clinicflow_public`. |
| F10c `app.public_clinic_directory` | `()` | directory columns | Existing directory read; keep runtime `EXECUTE`, add `clinicflow_public`. |
| F21 `app.public_availability_inputs` | `(p_slug text, p_doctor_id uuid, p_service_id uuid, p_from date, p_to date, p_branch_id uuid)` | `jsonb` | Validated doctor/service/branch + schedule + holiday + busy intervals (`start/end` only) + scheduling settings. No patient/appointment identity. |
| F22 `app.public_create_booking` | see §4 | confirmation row | The **only** public write operation. |
| `app.end_request_context` | `()` | `void` | Clear the ledger row for the current backend. |
| F20 `app.current_context_kind` | `()` | `text` | Read-only context introspection for policies/health. |
| Remaining context setters | — | — | **Not granted.** `begin_request_context`, `begin_clinic_context`, `begin_user_context` are not executable by the public principal. |

The public principal also receives `EXECUTE` on `app.current_user_id()` / `app.current_clinic_id()`? **No.** It does not need them; policies are not evaluated for a principal with no table grants. Withholding them removes a probing surface.

### 3.5 Public context creation (F19)

Signature change from the 0.8C draft `begin_public_context(p_clinic_id uuid)` to `begin_public_context(p_slug text)` is **PROPOSED** and is a refinement inside O4, not a reopening of it. Rationale: a slug-based setter removes the last caller-controlled tenant identifier from the public path. Even if an injection can call the function, it can only ask for a clinic that is publicly resolvable; it cannot name another tenant by UUID. This is recorded as owner decision OD-2 in §16.

Behaviour:

1. Return no row / raise `P0002` if `p_slug` is null, empty or does not resolve to an **active** clinic. Suspended and unknown clinics are indistinguishable (`404`).
2. Upsert one `app_private.request_context` row for `pg_backend_pid()` with `context_kind='public'`, `user_id NULL`, `auth_session_id NULL`, `clinic_id` = resolved id, `expires_at = now() + interval '5 minutes'`, `backend_start = pg_backend_start()` snapshot (see §7.4).
3. If a live context row already exists for the backend with a different kind or clinic, raise `42501` rather than overwrite. A public request must not inherit or replace a staff context on a reused connection.
4. Return only the profile columns already exposed by F10b.
5. The function is `SECURITY DEFINER`, owned by `clinicflow_definer`, `SET search_path = pg_catalog, public`, `REVOKE ALL ... FROM PUBLIC`.

The application **never** sets `app.current_clinic_id` on the public connection. The only clinic value is the one written by F19 inside the definer.

### 3.6 Context-kind enforcement (layer 2)

New getter, definer-owned, `STABLE`, `search_path` pinned:

```sql
-- Illustrative. Not applied.
CREATE OR REPLACE FUNCTION app.current_context_kind()
RETURNS text
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    SELECT COALESCE(
        (SELECT rc.context_kind
           FROM app_private.request_context rc
          WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
            AND rc.backend_start = pg_catalog.pg_backend_start()
            AND rc.expires_at > pg_catalog.now()),
        'none'
    );
$$;
```

Restrictive policy on each sensitive table (ANDed with existing permissive policies):

```sql
-- Illustrative. One statement per sensitive table.
CREATE POLICY public_context_denied ON public.patients
    AS RESTRICTIVE
    FOR ALL
    TO clinicflow_app
    USING (app.current_context_kind() IS DISTINCT FROM 'public')
    WITH CHECK (app.current_context_kind() IS DISTINCT FROM 'public');
```

Apply to the tenant-data class (the matrix in §9 is authoritative):

`patients`, `appointments`, `appointment_status_history`, `invoices`, `invoice_items`, `payments`, `refunds`, `queue_entries`, `clinic_counters`, `idempotency_keys`, `audit_logs`, `clinic_memberships`, `notification_outbox`, `notifications`, and any medical-record/prescription tables present at head.

Do **not** add the restrictive policy to the public projection inputs (`clinics`, `clinic_settings`, `branches`, `doctors`, `services`, `doctor_services`, `doctor_schedules`, `clinic_holidays`). The public principal has no grants there anyway; those rows are only reachable through F10b/F10c/F19/F21, which are definer-owned and apply their own `status='active'` / clinic predicates.

Why restrictive rather than editing the 29 existing policies: it is additive, reversible with `DROP POLICY`, and cannot accidentally widen or narrow an existing predicate. It also survives unrelated policy rewrites in later phases.

### 3.7 Trusted clinic resolution and GUC forgery

| Attack | Result under this design |
|---|---|
| Caller sends `clinic_id` in body/query/header | Ignored. No public schema field accepts a clinic id; F19/F21/F22 take `slug` only. |
| Caller sends `X-Clinic-Id` | Ignored; no dependency reads it. |
| SQL injection executes `SELECT set_config('app.current_clinic_id', '<other>', true)` | The public principal has no table grants, so the GUC is irrelevant. If the injection reaches a function, only F19/F21/F22 are executable; F19 re-resolves the slug and F22 resolves the clinic internally. |
| SQL injection calls `begin_clinic_context(<other clinic>, …)` | `EXECUTE` is not granted to `clinicflow_public`; `42501`. |
| SQL injection calls F2/F7/F8/F9/F11/F12–F15 | Not granted; `42501`. |
| Public context sets a clinic, then queries `patients` | `42501` (layer 1). If layer 1 were removed, restrictive policy returns zero rows and rejects writes (layer 2). |
| Reused pooled connection still has a staff context | F19 refuses to overwrite a different-kind live row; `after_begin` replay cannot inject a staff context because the public session never calls `set_user_context`. |
| Context row expired or backend reused | `current_context_kind()` returns `none`; sensitive policies fail closed; F19 recreates the row. |

### 3.8 Abuse resistance (public, unauthenticated)

| Control | Design | Limit / status |
|---|---|---|
| Booking rate | Per-IP and per-phone-hash buckets on the public booking route | **PROPOSED**: 10 booking attempts / 10 min / IP, 5 / day / phone hash, 60 / hour / clinic. Returns `429 RATE_LIMITED`. |
| Enumeration | Uniform `404 CLINIC_NOT_FOUND` for unknown/suspended; uniform `409/404` for slots; the booking confirmation never reveals whether a patient record existed | **PROPOSED** |
| Double submit | `Idempotency-Key` + `(scope,key)` unique + request fingerprint; concurrent duplicates converge on one row | **PROPOSED** (F22) |
| Slot race | `EXCLUDE` constraint `appointments_no_double_booking` is the final authority; `23P01` → `409 SLOT_UNAVAILABLE` | **VERIFIED IN SOURCE** constraint; mapping **PROPOSED** |
| Bulk scraping | Directory/profile endpoints are public by product design; add no PII. Availability inputs return only busy intervals. | **PROPOSED** |
| Distributed rate limiting | Current limiter is per-process/in-memory; multi-instance deployments need a shared store or an ingress limiter | **NEEDS OWNER DECISION** (OD-7) |
| CAPTCHA / proof-of-work | Not included in Phase 1 | **NEEDS OWNER DECISION** (OD-7) |
| Patient merge / wrong-patient attach | `find-or-create` matches phone/email inside the clinic; shared phone can attach a booking to an existing patient. Confirmation exposes no patient data, so this is a data-quality risk, not an exposure. | **Accepted Phase 1 residual**, Phase 4b identity work |

### 3.9 SQL-injection containment

1. F19/F21/F22 accept only typed parameters (`text`, `uuid`, `date`, `timestamptz`, `bigint`); no dynamic SQL, no `EXECUTE format(...)` with caller text, no identifier interpolation.
2. Every function pins `search_path = pg_catalog, public` and is owned by `clinicflow_definer` (NOSUPERUSER, BYPASSRLS, NOLOGIN, NOINHERIT).
3. `REVOKE ALL ON FUNCTION ... FROM PUBLIC` precedes each `GRANT EXECUTE`.
4. The public DSN is separate; `hide_parameters=True` is set on the engine (§8.10), so bind values do not appear in exception traces.
5. Definer bodies use explicit `clinic_id = v_clinic_id` predicates on every statement because the definer bypasses RLS. This is the single highest-risk review item; §13 includes cross-clinic negative tests and §9 lists every table touched.

### 3.10 Residual risk after this design

| Residual | Severity | Why acceptable in Phase 1 | Owner/phase |
|---|---|---|---|
| Definer function body is a manual clinic-scoping surface (BYPASSRLS) | Medium | One function, small body, explicit predicates, cross-clinic tests, catalog review; no other public write path | Phase 1 Slice 2 review |
| Public role password is a new secret to manage | Low | Same rotation/runbook pattern as auth/platform (§8) | OD-1 + §15 |
| Availability reveals busy intervals | Low | Required for booking; no patient identity, no appointment identity; minimum granularity is slot length | Accepted |
| In-process rate limiting is per instance | Medium | Documented; shared-store/ingress decision is OD-7 before multi-instance | OD-7 |
| Public context ledger is keyed by backend pid | Medium | Requires session pooling (§7); readiness probe fails closed on transaction pooling | Blocker E |

---

## 4. Blocker B — dedicated public booking operation and confirmation-only response (gate U2)

### 4.1 Current versus target

| Aspect | Current | Target (Phase 1) |
|---|---|---|
| Principal | Anonymous `clinicflow_rls_runtime` (inherits all tenant DML) | `clinicflow_public` (zero table grants) |
| Tenant source | Slug → F10b → `set_clinic_context` in Python | Slug resolved **inside** F22; no caller/route-set GUC |
| Write path | `find_or_create_patient` + `create_booking` ORM writes | One call to `app.public_create_booking(...)` |
| Slot validation | Python `bookable_slot` / `generate_slots` | Re-validated inside F22 + `EXCLUDE` constraint |
| Response | `AppointmentOut` with patient, doctor, service, branch, invoice, queue, clinic id, appointment id | `PublicBookingConfirmation` with reference, status, times, timezone, names only |
| Idempotency | Python `IdempotencyKey` insert/read | Same table, inside F22, with `FOR UPDATE` |
| Audit | `write_audit` ORM | `audit_logs` insert inside F22 (no PII in meta) |
| Error surface | ORM/`IntegrityError` mapping in Python | Typed SQLSTATE mapping in F22 + route |

### 4.2 Route

**Canonical route (changed response):**

```
POST /api/v1/public/clinics/{slug}/book
```

The path is retained to avoid a second anonymous write endpoint. The response model changes from `AppointmentOut` to `PublicBookingConfirmation`; this is a **breaking public API change** (owner decision OD-6). No alias path returning the old shape is retained, because a second shape would preserve the exposure.

Request headers:

| Header | Required | Notes |
|---|---|---|
| `Content-Type: application/json` | yes | |
| `Idempotency-Key` | recommended | 1–120 visible ASCII characters. Precedence over the body field. |
| `Origin` | browser clients | Existing trusted-origin middleware applies to state-changing routes. Public booking is cookie-less, so CSRF impact is limited to booking spam. |

### 4.3 Function contract (F22)

```sql
-- Illustrative signature. Not applied.
CREATE OR REPLACE FUNCTION app.public_create_booking(
    p_slug             text,
    p_doctor_id        uuid,
    p_service_id       uuid,
    p_branch_id        uuid,
    p_start_at         timestamptz,
    p_patient_name     text,
    p_phone            text,
    p_email            text,
    p_idempotency_key  text,
    p_request_id       text
)
RETURNS TABLE (
    appointment_reference text,
    status                text,
    start_at              timestamptz,
    end_at                timestamptz,
    timezone              text,
    doctor_name           text,
    service_name          text,
    branch_name           text
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$ ... $$;
```

Ownership/ACL rules:

| Rule | Value |
|---|---|
| Owner | `clinicflow_definer` (NOLOGIN, NOSUPERUSER, BYPASSRLS, NOINHERIT) |
| `REVOKE ALL ... FROM PUBLIC` | yes |
| `GRANT EXECUTE` | `clinicflow_public` **only** |
| `clinicflow_app`, `clinicflow_auth`, `clinicflow_platform` | **no** `EXECUTE` |
| `search_path` | pinned `pg_catalog, public` |
| Dynamic SQL | none |
| Transaction | executes inside the caller's single transaction; no autonomous commit |

### 4.4 Validation and revalidation sequence

F22 trusts **nothing** from the request except typed values. It performs, in order, inside one transaction:

1. **Clinic**: `SELECT` the active clinic by `p_slug`. Unknown or suspended → `P0002` (`404 CLINIC_NOT_FOUND`). No clinic id parameter exists.
2. **Input hygiene**: trim name/phone/email; reject null/blank, out-of-range lengths, control characters, or a malformed email. Raise `22023` (`400 INVALID_BOOKING_REQUEST`).
3. **Product switch**: read `clinic_settings.allow_public_booking`; false → `P0001 PUBLIC_BOOKING_DISABLED` (`403 BOOKING_DISABLED`).
4. **Branch**: must belong to the clinic and be active. If `p_branch_id` is null and the doctor has exactly one active branch, use it; otherwise `P0002` (`404 SLOT_NOT_FOUND`).
5. **Doctor/service link**: doctor active, service active, both in the clinic, and a `doctor_services` row linking them (and the branch) exists. Any mismatch → `P0002` (uniform; do not reveal which part failed).
6. **Time window**: `p_start_at` must be timezone-aware, `>= now() + clinic.min_notice_minutes`, `<= today + clinic.max_advance_days`, and fall on the doctor's schedule for that local weekday/time in the clinic timezone. Holidays/exceptions → not bookable.
7. **Conflicts**: no overlapping `appointments` row for the same clinic/doctor in an active status (`confirmed`, `checked_in`, `in_progress`), excluding walk-ins, using `tstzrange` overlap. The `appointments_no_double_booking` `EXCLUDE` constraint remains the final authority under concurrency (`23P01`).
8. **Idempotency**: see §4.5.
9. **Patient**: find-or-create scoped to the clinic (see §4.6).
10. **Write**: appointment, status history (`confirmed`), invoice + invoice item, audit, idempotency, notifications (F23).
11. **Return**: confirmation row only.

F22 **must not** call `app.current_clinic_id()` as an authorization source. Because the owner is BYPASSRLS, every statement carries an explicit `clinic_id = v_clinic_id` predicate (or an equivalent join to the resolved clinic). This is the review-critical rule recorded in §3.10.

### 4.5 Idempotency

- Key source: `Idempotency-Key` header, else body `idempotency_key`. Empty/absent → no idempotency (still protected by the slot constraint and advisory lock).
- Storage: existing `idempotency_keys` table (`scope='booking:'||v_clinic_id`, `key=encode(sha256(convert_to(key,'UTF8')),'hex')`, unique `(scope,key)`).
- Fingerprint: `sha256` of canonical `clinic_id|doctor_id|service_id|branch_id|start_at(UTC, ISO)|lower(name)|lower(phone)|lower(email)`. Stored in `request_hash`.
- Hit with matching fingerprint: load the appointment **scoped to the clinic**, return its confirmation row, make **no** writes, do not extend the TTL.
- Hit with different fingerprint: `P0001 IDEMPOTENCY_MISMATCH` (`409`).
- Concurrent duplicate: `SELECT ... FOR UPDATE` on the key row; the loser waits, then observes the committed row and returns the same confirmation.
- Expired row (`expires_at <= now()`): update it in place to the new fingerprint/response after the new booking succeeds (unique key preserved). TTL 24 hours, matching current behaviour.
- The response stored in `response_json` is only `{"appointment_id": "<uuid>"}`; the confirmation is re-derived by F22 from the appointment, never returned from JSON.

### 4.6 Patient find-or-create inside F22

- Normalize phone to digits with optional leading `+`; normalize email to lower case.
- Match an existing `patients` row in the clinic on **normalized phone**, else **normalized email**, `is_active = true`, newest first.
- Serialize the find-or-create per clinic+phone with `pg_advisory_xact_lock(hashtextextended('patient:'||v_clinic_id||':'||v_phone, 0))`. This prevents duplicate patient rows from concurrent public bookings with the same phone without locking the whole clinic.
- Insert a patient with `patient_number` from the clinic counter, `user_id NULL`, `is_active true`.
- The confirmation does not reveal whether the patient existed.
- **Residual:** a shared phone can attach a booking to an existing patient. This is a data-quality issue, not an exposure, and is Phase 4b identity work.

### 4.7 Transaction boundaries and failure behaviour

| Boundary | Rule |
|---|---|
| Request | Exactly one database transaction on the public session. |
| Function | All reads/writes of F22 (and F23) are in that transaction; no `COMMIT` inside the function. |
| Success | Route commits once after F22 returns; confirmation built from the function row. |
| Validation/conflict | Raise; route rolls back; no partial appointment/invoice/audit/idempotency rows. |
| Notification failure | F23 runs in the same transaction. A failure rolls back the booking rather than silently confirming without a notification. If the owner prefers best-effort notifications, F23 moves to a post-commit outbox insert; recorded as OD-4. |
| Commit failure | Route returns `503 BOOKING_UNAVAILABLE`; no success body. |
| Connection loss | The EXCLUDE constraint and unique idempotency key make a retry safe. |
| Timeout | Statement timeout applies; no partial commit. |

### 4.8 Logging and audit

| Data | Where | Rule |
|---|---|---|
| Appointment creation | `audit_logs` row | `action='appointment.public_booking'`, `actor_user_id NULL`, `resource_type='appointment'`, `resource_id=<appointment id>`, `meta` limited to `{"source":"public","idempotent":bool}` and `request_id` |
| PII in audit meta | — | **Prohibited**: no name, phone, email, date of birth, clinical text |
| Application log | Route | `slug`, outcome, status code, request id, duration, hashed client identifier; **no** patient fields, token, DSN or SQL text |
| Notification | `notification_outbox`/`notifications` | Patient email (if provided) and staff notification; dedupe key includes only the appointment id |
| Error log | Global handler | Generic 500; exception text redacted (§8.10); no bind parameters |
| Rate-limit log | Middleware | Bucket key hash, route, status; no PII |

### 4.9 Positive example

```http
POST /api/v1/public/clinics/riverside-family-clinic/book
Content-Type: application/json
Idempotency-Key: 6a1c2f0e-...

{
  "doctor_id":  "0f3f2f5e-6a1e-4a0e-9f2a-0f1f2e3d4c5b",
  "service_id": "b3d6a0c2-1e4f-4b7c-8d90-2a3b4c5d6e7f",
  "branch_id":  "c4e7b1d3-2f5a-4c8d-9e01-3b4c5d6e7f80",
  "start_at":   "2026-11-12T10:30:00+05:30",
  "patient_name": "Asha Rao",
  "phone": "+91 98765 43210",
  "email": "asha@example.com"
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reference": "APT-2026-004217",
  "status": "confirmed",
  "start_at": "2026-11-12T10:30:00+05:30",
  "end_at": "2026-11-12T11:00:00+05:30",
  "timezone": "Asia/Kolkata",
  "clinic_name": "Riverside Family Clinic",
  "doctor_name": "Dr. Meera Nair",
  "service_name": "General Consultation",
  "branch_name": "Riverside Main"
}
```

**Response allowlist:** `reference`, `status`, `start_at`, `end_at`, `timezone`, `clinic_name`, `doctor_name`, `service_name`, `branch_name`. Nothing else.

**Explicitly excluded:** `id`, `clinic_id`, `patient_id`, `doctor_id`, `service_id`, `branch_id`, `invoice`, `invoice_number`, `fee_minor`, `currency` (unless the owner adds it), `queue`, `queue_number`, `created_by_user_id`, `source`, `rescheduled_count`, `status_history`, and any token/session value.

### 4.10 Negative examples

| Request | Expected |
|---|---|
| Body includes `clinic_id` for another tenant | `422` (unknown field; schema `extra="forbid"`), no lookup, no write |
| Body includes `patient_id`, `fee_minor`, `status`, `source` | `422` unknown field |
| `start_at` without offset (`"2026-11-12T10:30:00"`) | `400 INVALID_BOOKING_REQUEST` (timezone required) |
| `start_at` in the past / beyond max advance / outside schedule | `404 SLOT_NOT_FOUND` (uniform) |
| Doctor belongs to another clinic | `404 SLOT_NOT_FOUND` |
| Service not linked to doctor | `404 SLOT_NOT_FOUND` |
| Clinic suspended/unknown slug | `404 CLINIC_NOT_FOUND` |
| Clinic disables public booking | `403 BOOKING_DISABLED` |
| Slot taken between availability and booking | `409 SLOT_UNAVAILABLE` |
| Same idempotency key, different payload | `409 IDEMPOTENCY_MISMATCH` |
| Same idempotency key, same payload | `201` with the **same** `reference`; no second appointment |
| More than the per-IP/phone/clinic limit | `429 RATE_LIMITED` |
| `DATABASE_PUBLIC_URL` unset / function missing | `503 BOOKING_UNAVAILABLE` (fail closed; never falls back to runtime) |
| Malformed JSON | `422` |
| Unknown slug plus a forged `app.current_clinic_id` in a query parameter | `404`; the parameter is never read |

### 4.11 Changed routes, schemas and services

| File / object | Change | Slice |
|---|---|---|
| `backend/app/api/v1/public.py` | `book` uses `get_public_db`; calls F22; maps SQLSTATE; returns `PublicBookingConfirmation`; no ORM booking calls | 2 |
| `backend/app/api/v1/public.py` | `get_clinic` uses F19 (profile) instead of `get_public_clinic` + ORM settings read | 2 |
| `backend/app/api/v1/public.py` | `availability` uses F21 + pure slot generator; no tenant ORM reads | 2 |
| `backend/app/api/v1/public.py` | `list_clinics` uses F10c only (already function-based) | 2 |
| `backend/app/schemas/appointment.py` | Add `PublicBookingConfirmation`; keep `AppointmentOut` for staff; tighten `PublicBookingRequest` (`extra="forbid"`, `branch_id`, timezone-aware `start_at`, optional `idempotency_key`) | 2 |
| `backend/app/services/booking.py` | Remove the `public=True` path from `create_booking`; staff booking keeps `AppointmentOut`; no public caller uses `_load_appointment` | 2 |
| `backend/app/services/tenancy.py` | Add `resolve_public_clinic` (F19); stop calling `set_clinic_context` on public routes | 2 |
| `backend/app/services/availability.py` | Split DB loader from pure `generate_slots_from_snapshot`; public uses F21 snapshot | 2 |
| `backend/app/api/deps.py` | Add `get_public_db` (public DSN, fail closed) | 2 |
| `backend/app/db/session.py` | Add lazily built public engine/session factory (`2/3` pool) | 2 |
| `backend/app/core/errors.py` | Add `INVALID_BOOKING_REQUEST`-style codes (`INVALID_BOOKING_REQUEST`, `BOOKING_DISABLED`, `SLOT_UNAVAILABLE`, `IDEMPOTENCY_MISMATCH`, `BOOKING_UNAVAILABLE`) | 2 |
| `backend/app/core/rate_limit.py` | Route-aware public buckets | 2 |
| `backend/app/main.py` | Wire the public limiter and error mapping | 2 |
| `backend/tests/security/test_public_boundary.py` | New negative suite (catalog + HTTP) | 3 |
| `backend/tests/security/test_public_booking.py` | New contract/idempotency/concurrency suite | 3 |
| `backend/tests/conftest.py` | Add `TEST_PUBLIC_DATABASE_URL` guard (same disposable rules) | 3 |

Names in the first column are existing paths; no file is modified by this document.

---

## 5. Blocker C — `reset_password` contradiction and auth-lifecycle boundary (gate U3)

### 5.1 The contradiction, and a second instance of the same defect

`reset_password` currently runs on `get_db` (plain `SessionLocal`, no identity, runtime DSN) and:

1. reads the reset token from `auth_tokens` on the runtime session (`services/auth.py:278-285`);
2. updates `users.password_hash` inside `allow_user_security_updates` (`:289-290`);
3. marks the token used (`:291`);
4. executes `AuthSession.__table__.update()` to revoke **all** sessions for the user (`:292-296`);
5. commits (`:297`).

Two independent failures:

- **Privilege failure:** runtime `UPDATE` on `auth_sessions` was revoked in Phase 0.6 (`d2e4f7a1b903:242`). Step 4 must raise `42501`. The path is likely broken.
- **Guard failure:** the user-security guard permits a guarded update only when `current_user='clinicflow_definer'`, or `session_user='clinicflow_auth'` with the GUC on, or a superuser/BYPASSRLS (`f7a1c9d2e480:66-140`). A runtime `session_user` is `clinicflow_rls_runtime`, so step 2 must also raise `42501`. **`reset_password` is broken twice over.**

The same guard applies to `verify_email` (`services/auth.py:300-315`), which also runs on `get_db` (`api/v1/auth.py:149-153`). It is a **second instance of the same Phase 0.5/0.6 inconsistency** and must be classified with reset, not silently left.

`create_auth_token` inserts `auth_tokens` directly (`services/auth.py:248-268`). Runtime `INSERT` on `auth_tokens` is not revoked (only `DELETE` is, `d9c2e4b17f60:748`), so token issuance still works. It is the R9 residual and is **not** widened here.

### 5.2 Options

| # | Option | Assessment |
|---|---|---|
| 1 | Keep the runtime `UPDATE` and re-grant `UPDATE` on `auth_sessions` | Re-opens the Phase 0.6 account-takeover primitive. **Rejected.** |
| 2 | Add a caller-settable GUC bypass for reset | Re-opens the Phase 0.5 defect. **Rejected.** |
| 3 | Call F8 (single-session revoke) for every session from Python | Still needs a table read of `auth_sessions` (runtime has no `SELECT` per Phase 1 target) and N round-trips; not atomic. **Rejected.** |
| 4 | Move reset/verify to the dedicated `clinicflow_auth` principal through new definer functions | One atomic operation, auth-only `EXECUTE`, runtime grants stay revoked, no table DML by the traffic principal. | **Selected.** |
| 5 | Defer everything to Phase 4b | Leaves a security-relevant lifecycle path broken and contradicts O2. **Rejected for reset; accepted for registration/token issuance.** |

### 5.3 Selected design

**F16 — `app.auth_consume_password_reset(p_token_hash text, p_new_password_hash text) RETURNS uuid`**

- `SECURITY DEFINER`, owner `clinicflow_definer`, `search_path = pg_catalog, public`, `REVOKE ALL FROM PUBLIC`, `GRANT EXECUTE TO clinicflow_auth` only.
- Body, one transaction:
  1. `SELECT ... FROM auth_tokens WHERE token_hash = p_token_hash AND purpose = 'password_reset' FOR UPDATE`. Missing, used, or expired → `P0001 RESET_TOKEN_INVALID` (`400`, uniform message).
  2. `SELECT ... FROM users WHERE id = v_user_id FOR UPDATE`; missing/inactive → `P0001 RESET_TOKEN_INVALID` (do not distinguish).
  3. `UPDATE users SET password_hash = p_new_password_hash WHERE id = v_user_id`. The definer branch of the guard permits this; no GUC is set, and the runtime grant is irrelevant.
  4. `UPDATE auth_tokens SET used_at = now() WHERE id = v_token_id`.
  5. `PERFORM app.auth_revoke_all_sessions(v_user_id)` (F18).
  6. Return `v_user_id`.
- Rejects null/empty hash and hashes that are not 64 hex characters (`22023`).

**F17 — `app.auth_apply_email_verification(p_token_hash text) RETURNS uuid`** *(recommended minimal repair; OD-3)*

- Same ownership/ACL pattern.
- Locks the `email_verification` token `FOR UPDATE`, validates unused/unexpired, locks the user, sets `is_verified = true`, marks the token used, returns the user id.
- If the owner prefers to keep Phase 1 strictly to reset, F17 is deferred to Phase 4b and the current `verify_email` failure is recorded as a known functional gap with a failing test; this document recommends inclusion because it shares the exact defect.

**F18 — `app.auth_revoke_all_sessions(p_user_id uuid) RETURNS integer`**

- Definer-owned; `REVOKE ALL FROM PUBLIC`; `GRANT EXECUTE TO clinicflow_auth` only.
- `UPDATE auth_sessions SET revoked_at = now() WHERE user_id = p_user_id AND revoked_at IS NULL RETURNING 1`, returns the count.
- Used by F16 and available for a future explicit "sign out everywhere" and incident response.

### 5.4 Why `SECURITY DEFINER` is required

`clinicflow_auth` has **zero** table grants (`e4b7c1d9a206`), and runtime `INSERT/UPDATE` on `auth_sessions` is revoked. Without a definer, F16/F17/F18 cannot read tokens, read/update users, or revoke sessions. The definer is the reviewed privileged surface; its ownership, `prosecdef`, `proconfig`, and ACLs are asserted by the migration post-checks (same pattern as `d2e4f7a1b903:151-175`).

The definer **must not** be `SUPERUSER`; it is `NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT` (`d9c2e4b17f60:602-609`). BYPASSRLS is required because `auth_tokens`/`auth_sessions` have no policies for the definer; the function bodies carry explicit `user_id` predicates.

### 5.5 Route and credential changes

| Item | Change |
|---|---|
| `POST /api/v1/auth/reset-password` | Use a new `get_auth_db` dependency (dedicated `clinicflow_auth` DSN), not `get_db`. |
| `POST /api/v1/auth/verify-email` | Use `get_auth_db`; call F17. |
| `app.services.auth.reset_password` | Replace with `SELECT app.auth_consume_password_reset(:hash, :new_hash)`; remove token ORM read, guard context manager, direct `AuthSession` update. |
| `app.services.auth.verify_email` | Replace with `SELECT app.auth_apply_email_verification(:hash)`; remove guard context manager. |
| `app.api.deps` | Add `get_auth_db` (fail closed with 503 if `DATABASE_AUTH_URL` is unset; never fall back). |
| `allow_user_security_updates` | Not used by the reset/verify paths any more. Keep for other reviewed flows. |
| Runtime grants | Unchanged: `auth_sessions` `INSERT/UPDATE` stay revoked; the new functions are auth-only. |

### 5.6 Transaction boundaries, failures and concurrency

| Case | Behaviour |
|---|---|
| Invalid/used/expired token | `P0001 RESET_TOKEN_INVALID` → `400` uniform; no state change. |
| Two concurrent resets with the same token | `FOR UPDATE` serializes; the second sees `used_at` set → `400`; exactly one password change. |
| Reset concurrent with refresh (F7) | F16/F18 locks the `users` row `FOR UPDATE`; F7 takes a `FOR SHARE` lock on the same user row before rotating. A rotation that committed first is covered by the revoke-all `UPDATE`; a rotation that starts after the reset commits sees the session revoked and fails. |
| Login already verified the old password, reset commits, then F9 inserts | **Close by design:** F9 is re-declared to take `p_password_hash` and insert only when `users.password_hash = p_password_hash` under `FOR SHARE`. The caller passes the hash it verified (F1 returned it). A stale login then raises `P0001` and gets `401`, not a session. Recorded as part of OD-3. |
| Token marked used but session revoke fails | Same transaction → both roll back; the token remains usable and the caller can retry. No half-reset. |
| Password update fails (constraint/trigger) | Whole transaction rolls back. |
| Auth DSN missing | `503 AUTH_UNAVAILABLE`; no fallback to runtime. |
| Function missing/ACL wrong | `42501` → `503 AUTH_UNAVAILABLE` (server misconfiguration, not client error). |
| Hash/token logging | Only `hash_token(raw)` is passed; raw tokens never enter SQL text, logs or audit. |

The `hash_token` function remains plain SHA-256 (`core/security.py:67-68`). That is a pre-existing property, not introduced here; token theft from a database dump is tracked in §12 (T4/T5) and is not widened. A keyed HMAC is Phase 4b.

### 5.7 Negative tests (details in §13)

- reset with used/expired/unknown token → `400`, no password change, no session revocation;
- double reset → one success, one `400`;
- reset revokes all sessions; a revoked refresh token → `401`;
- runtime principal cannot execute F16/F17/F18 (`42501`);
- runtime `UPDATE auth_sessions` still `42501`;
- verify-email path (if included) updates only `is_verified` and marks one token;
- concurrent reset/refresh leaves no active session created before the reset.

### 5.8 Phase 4b classification (explicitly out of Phase 1)

| Item | Why deferred | Residual risk | Owner/phase |
|---|---|---|---|
| `register` (insert user + password hash + verification token) | Insert path; guard is update-only; no session creation; needs its own design for token issuance and duplicate-email races | Low–medium: runtime can insert users; email uniqueness constraint is the control | Phase 4b |
| `request_password_reset` / `resend-verification` token issuance (`create_auth_token`) | R9 residual: runtime `INSERT auth_tokens`; no session/privilege creation | Medium: token rows are scoped, hashed, expiring; no direct takeover without the raw token | Phase 4b |
| Token cleanup/retention, one-time claim hardening, resend throttling | Operational and schema work | Low | Phase 4b |
| Move token issuance to definer functions | Reuses the F16/F17 pattern but needs a broader credential review | Low once pattern proven | Phase 4b |
| Keyed HMAC for token-at-rest | Changes stored hashes and cutover | Medium if DB dump is in scope | Phase 4b |

Phase 4b is **not** started, designed in detail here, or authorized.

### 5.9 Residual risk after this design

| Residual | Severity | Note |
|---|---|---|
| Definer bodies update guarded columns | Low | Reviewed ownership/ACL; definer branch is the intended privileged path; post-check assertions |
| F9 signature change | Low | Caller and tests update in Slice 2; old signature dropped so no caller can bypass the hash check |
| Registration/token issuance still runtime DML | Medium | Explicit Phase 4b item, not widened |
| SHA-256 token-at-rest | Medium | Pre-existing; Phase 4b |

---

## 6. Blocker D — disposable-database verification plan (gate U4)

### 6.1 Status

**`BLOCKED`.** No disposable database has been authorized for this mission. This document did **not** connect to any database, run any migration, create any role or execute any test. The plan below is the exact procedure to execute once the owner authorizes it; until then every database-dependent matrix row stays `BLOCKED`/`NOT RUN`.

### 6.2 Authorized target (proposed, must be confirmed by the owner)

| Field | Value | Source |
|---|---|---|
| Host | `127.0.0.1` (or `localhost`), loopback only | `backend/tests/conftest.py:24` |
| Port | `55432` | `backend/tests/conftest.py:25` |
| Database | `clinicflow_rls_*` (prefix required) | `backend/tests/conftest.py:26` |
| Migration/admin principal | `clinicflow_test_admin` (or a declared equivalent) | `backend/tests/conftest.py:28-31` |
| Runtime principal | `clinicflow_rls_runtime` (inherits `clinicflow_app`) | `backend/tests/conftest.py:32-35` |
| Platform principal | `clinicflow_platform` | `backend/tests/conftest.py:36-39` |
| Auth principal | `clinicflow_auth` | `backend/tests/conftest.py:41-44` |
| Public principal (new) | `clinicflow_public` | **PROPOSED** (§3.4) |
| Server | PostgreSQL 17 (development image `postgres:17-alpine`) | `docker-compose.yml:3`; CI `postgres:17-alpine` |

The harness refuses to start if any DSN violates the host/port/prefix rule, if the runtime principal equals the admin principal, if platform/auth principals are not the dedicated names, or if auth/platform reuse another credential (`conftest.py:48-121`). Phase 1 Slice 3 adds the same guard for `TEST_PUBLIC_DATABASE_URL`.

### 6.3 Prohibited targets (hard rule)

The following must **never** be used, even if reachable, even read-only:

- any production or shared/staging database;
- any database configured by `backend/.env` or `backend/.env.example`;
- port `5432` on any host;
- any database whose name does not start with `clinicflow_rls`;
- any database outside `127.0.0.1`/`localhost` (including container names, LAN IPs, managed Postgres endpoints, Render services);
- the developer's ordinary `clinicflow` / `clinicflow_test` databases used by `docker-compose`/CI;
- any cluster where the migration principal is a superuser over unrelated databases.

If a connection attempt would violate any row, the correct action is **stop and mark `BLOCKED`**, not “use it read-only”.

### 6.4 Authorization the owner must supply

| Item | Why | Status |
|---|---|---|
| Explicit authorization to use the disposable cluster for Phase 1 design verification | DB access is not authorized by the design mission | **NEEDS OWNER DECISION** (OD-5) |
| Confirmation of host/port/database/principals above | Prevent accidental shared-target use | **NEEDS OWNER DECISION** |
| Confirmation that the cluster is disposable and may be dropped/recreated | The harness drops and recreates the DB (`conftest.py:212-220`) | **NEEDS OWNER DECISION** |
| Confirmation that `clinicflow_test_admin` may `CREATEROLE` | Migrations create auth/platform/definer roles (`e4b7c1d9a206`, `d3a7f1c9b205`, `d9c2e4b17f60`) | **NEEDS OWNER DECISION** |
| A backup/reset acknowledgement: the DB is not a backup target and may be lost | Data is disposable | **NEEDS OWNER DECISION** |

No credentials are to be pasted into this document, the tracker, a commit or chat. They are read from the test environment only.

### 6.5 Read versus write permissions

| Principal | Read | Write | May migrate? | May create roles? |
|---|---|---|---|---|
| `clinicflow_test_admin` | all schemas/tables | all | yes (`alembic upgrade/downgrade`) | yes (role-creating migrations) |
| `clinicflow_rls_runtime` | tenant rows permitted by RLS | tenant DML permitted by RLS and R1–R8 revokes | no | no |
| `clinicflow_platform` | via F12–F15 only | via F12–F15 only | no | no |
| `clinicflow_auth` | via F1/F9/F16–F18 only | via F16–F18 only | no | no |
| `clinicflow_public` (proposed) | via F10b/F10c/F19/F21/F22 only; **zero table `SELECT`** | via F22 only; **zero table DML** | no | no |
| `clinicflow_definer` | owns function bodies; BYPASSRLS | via owned functions | no | no |

The tests must use the **lowest** principal that can exercise the behaviour: catalog assertions as admin; runtime/policy tests as `clinicflow_rls_runtime`; auth tests as `clinicflow_auth`; public tests as `clinicflow_public`; platform tests as `clinicflow_platform`. Never assert a negative as admin (a superuser/BYPASSRLS result proves nothing).

### 6.6 Reset and backup procedure

1. Confirm the target satisfies §6.2 and none of §6.3.
2. Record the pre-run state (optional, if the cluster is not trivially disposable): database list, `pg_roles` snapshot, current Alembic version.
3. Run the harness fixture, which:
   - connects to the `postgres` maintenance DB as the admin principal;
   - `DROP DATABASE IF EXISTS "<name>" WITH (FORCE)`;
   - `CREATE DATABASE "<name>"`;
   - runs `alembic upgrade head` with `DATABASE_MIGRATION_URL` and `DATABASE_RUNTIME_ROLE` (`conftest.py:212-227`).
4. Baseline snapshot (§6.7) **before** any Phase 1 migration.
5. Run the Phase 1 tests.
6. Round-trip (§6.8).
7. Recreate from scratch for a clean final run.
8. Destroy the cluster/database only if it was created for this purpose. Otherwise leave it recreated and empty of test data.

There is no production backup to take or restore. If the owner designates the cluster as shared for any reason, it is **not** a valid disposable target and the run must stop.

### 6.7 Baseline snapshot (source of truth: catalog, not documents)

Run as the admin principal and record the output verbatim in the Slice 1 evidence file:

| # | Query intent | Expected source-level value | Status before run |
|---|---|---|---|
| D1 | `SELECT version()` | PostgreSQL 17.x | **BLOCKED** |
| D2 | `SELECT rolname, rolcanlogin, rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolbypassrls FROM pg_roles WHERE rolname LIKE 'clinicflow%' ORDER BY 1` | `_app` NOLOGIN; `_rls_runtime` LOGIN no super; `_auth`/`_platform` LOGIN no super/no bypass; `_definer` NOLOGIN BYPASSRLS NOINHERIT; new `_public` LOGIN no bypass | **BLOCKED** |
| D3 | `pg_auth_members`: `clinicflow_app` granted to runtime; no auth/platform/public membership in `clinicflow_app` | as above | **BLOCKED** |
| D4 | Table privileges for `clinicflow_app` on `patients`, `appointments`, `invoices`, `payments`, `queue_entries`, `audit_logs`, `auth_sessions`, `auth_tokens` | full tenant DML except R1–R8 revokes; auth tables restricted | **BLOCKED** |
| D5 | Table privileges for `clinicflow_auth`, `clinicflow_platform`, `clinicflow_public` | zero on all tenant/auth tables | **BLOCKED** |
| D6 | Function owner/`prosecdef`/`proconfig` for F1–F18 | definer-owned, `prosecdef=true`, `search_path=pg_catalog, public` | **BLOCKED** |
| D7 | `has_function_privilege` for each function × principal | matches §9 matrix | **BLOCKED** |
| D8 | `pg_policies`: count and names | 29 before Phase 1; restrictive policies added by Phase 1 | **BLOCKED** |
| D9 | `pg_class.relrowsecurity/relforcerowsecurity` | 26 RLS tables, 0 forced | **BLOCKED** |
| D10 | `pg_proc` body check: no `SECURITY DEFINER` function owned by a superuser | none | **BLOCKED** |
| D11 | `alembic_version.version_num` | `d2e4f7a1b903` | **BLOCKED** |

The “expected source-level value” is not evidence. Only the query output from the authorized disposable DB is evidence, and it is tagged `VERIFIED IN DISPOSABLE DATABASE`.

### 6.8 Migration round-trip

For **each** Phase 1 slice (independently reversible):

1. Start from a freshly recreated DB at the slice's parent revision.
2. `alembic upgrade head` (or to the slice revision).
3. Run the slice's post-check assertions and negative tests.
4. `alembic downgrade -1` (or to the parent).
5. Re-run the baseline catalog queries; the downgrade must restore the prior ACL/policy/function state **without** restoring anonymous tenant access or proof-less acceptance.
6. `alembic upgrade head` again.
7. Re-run the slice's tests and the baseline snapshot; values must match step 3.
8. Record both upgrade and downgrade outputs.

A downgrade that restores a revoked runtime grant, a permissive public policy, or a proof-less function is a **failed** round-trip even if the command exits 0.

### 6.9 Required evidence format

For every executed item: timestamp, target (host/port/db, never the password), principal, command or test id, expected, actual, SQLSTATE/HTTP status, pass/fail, artefact path. The tracker entry must use `VERIFIED IN DISPOSABLE DATABASE` only for rows with this evidence. A row with a command but no captured output is `NOT VERIFIED`.

### 6.10 What will not be done even after authorization

- No production/shared DB, no port `5432`, no `backend/.env`, no Render/managed endpoint.
- No Phase 2/3/4b migration.
- No new feature outside the Phase 1 slices.
- No data copied from a real database into the disposable one.
- No secret printed in evidence.

---

## 7. Blocker E — pooling architecture (gate U5)

### 7.1 Current state (verified)

| Item | Finding | Evidence | Tag |
|---|---|---|---|
| Pool implementation | SQLAlchemy `QueuePool` (sync psycopg), one pool per engine | `backend/app/db/session.py:12-20` | **VERIFIED IN SOURCE** |
| Runtime pool | `pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`, `READ COMMITTED` | `session.py:12-20` | **VERIFIED IN SOURCE** |
| Platform pool | `5/10` | `session.py:123-129` | **VERIFIED IN SOURCE** |
| Auth pool | `2/3` | `session.py:198-206` | **VERIFIED IN SOURCE** |
| Context propagation | `set_config(name, value, is_local=true)`; `after_begin` replays both GUCs on every transaction | `session.py:37-80` | **VERIFIED IN SOURCE** |
| PgBouncer / external pooler | None in the repository, Compose, Dockerfile, CI or documented deployment | repository scan | **VERIFIED IN SOURCE** (absence) |
| Deployment pooling mode | Not recorded | — | **NOT VERIFIED** |
| `hide_parameters` | Not set (default `False`) | `session.py:12-20` | **VERIFIED IN SOURCE** |

### 7.2 Decision

| Mode | Phase 1 status | Reason |
|---|---|---|
| Direct connection (no pooler) | **Supported** | PID stable per session; `after_begin` replay and `backend_pid` ledger work. |
| **Session pooling** | **Supported** | One server backend per client session for the session's lifetime; PID stable; context ledger works; `after_begin` replays on each transaction. |
| **Transaction pooling** | **NOT SUPPORTED in Phase 1** | The context ledger is keyed by `pg_backend_pid()`; a transaction pooler may hand each transaction to a different backend, so the ledger row is not addressable. Also `after_begin` sees a different backend. |
| **Statement pooling** | **PROHIBITED** | No session/transaction affinity; `SET LOCAL` and the ledger cannot be relied on; multi-statement transactions break. |

This is the resolution of C-O5-6 and the “do not claim transaction pooling supported without demonstrated lifecycle” requirement. Transaction pooling can only be enabled after Slice 1's context store is re-keyed to a **client-supplied request id** (not `pg_backend_pid()`) and a lifecycle test proves context correctness, which is **not** Phase 1. That would be a new design and owner decision (Phase 2+).

### 7.3 Why the context ledger forces session affinity

The Phase 1 design (0.8C §3) stores one `app_private.request_context` row per `backend_pid`, with `backend_start` to detect backend reuse, and policies read it through `current_user_id()` / `current_clinic_id()` / `current_context_kind()`. Under transaction pooling:

- `pg_backend_pid()` inside transaction 1 and transaction 2 can differ, so the row written at `begin_request_context` is invisible to the next statement;
- the `after_begin` listener replays GUCs, but the getters no longer read GUCs — they read the ledger by PID;
- the result is fail-closed (no access) rather than data leakage, but the application is functionally broken.

Fail-closed is not a substitute for a supported mode. Phase 1 therefore **requires** session pooling or direct connections.

### 7.4 Reuse, cleanup and poisoning

| Control | Design |
|---|---|
| Transaction-local GUCs | `set_config(..., is_local=true)` only; no session-level `SET`. Cleared at commit/rollback. |
| `after_begin` replay | Re-applies the two legacy GUCs from `session.info["rls_context"]`; Phase 1 adds the context-proof/kind replay only if the getters still need GUCs (they read the ledger, so this is compatibility only). |
| Context row cleanup | `end_request_context()` deletes the current PID's row at the end of the request; a scheduled `sweep_request_context()` deletes expired rows. Both are definer-owned; only the public/runtime setters are granted. |
| Backend reuse detection | Every getter compares the stored `backend_start` with `pg_backend_start()`. A mismatch means the PID belonged to a previous backend → context is treated as absent (`none`), not reused. |
| Poisoned connection | Any error → session rollback → return to pool; `pool_pre_ping` discards dead connections; `end_request_context` is best-effort in `finally`. |
| Pool leakage test | Open a pooled connection, set a staff GUC, commit, return it, then acquire another connection and assert no user/clinic/context from the first request. |
| `hide_parameters` | Set `hide_parameters=True` on every engine so SQL bind values (tokens, DSNs, PII) do not appear in exception traces. |

### 7.5 `backend_pid` + `backend_start` protocol

```sql
-- Illustrative. Not applied.
CREATE TABLE app_private.request_context (
    backend_pid    integer PRIMARY KEY,
    backend_start  timestamptz NOT NULL,
    ...
);
```

- On begin: read `pg_backend_pid()` and `pg_backend_start()`; insert/replace only if the existing row's `backend_start` matches or the row is expired; otherwise raise `42501`.
- On read: require `backend_pid = pg_backend_pid()`, `backend_start = pg_backend_start()`, `expires_at > now()`. Any mismatch → `none`.
- On end/sweep: delete by PID or expiry.
- Scheduled sweep interval must be shorter than the context TTL (5 minutes) plus clock skew; e.g. every 60 seconds.

### 7.6 Isolation and transaction settings

- `READ COMMITTED` on all engines (`session.py:19`, `:129`, `:205`).
- One transaction per request for identity/clinic reads; the context row is written in the same transaction that first uses it.
- Booking/ reset use a single transaction each; no nested autonomous transactions.
- `pool_pre_ping=True` everywhere.
- Statement timeout: set a reviewed per-role `statement_timeout` (e.g. 15s web, 30s migrations) so a stuck query cannot hold a pooled backend indefinitely. **PROPOSED.**

### 7.7 Pool sizing

Per worker/process:

| Engine | `pool_size` | `max_overflow` | Max server connections per worker |
|---|---|---|---|
| Runtime | 10 | 20 | 30 |
| Platform | 5 | 10 | 15 |
| Auth | 2 | 3 | 5 |
| Public (new) | 2 | 3 | 5 |
| **Total** | | | **55** |

Formula: `workers × 55 + migration job + admin/ops ≤ Postgres max_connections × safety_factor`. Example: 4 API workers → 220 connections just for the API, which is too high for a small managed instance; reduce runtime to `5/10` and public/auth to `1/2` if the deployment has fewer than 8 workers, or introduce session pooling with a pooler-side limit. The exact numbers are a deployment decision (OD-8), but the **sum must be recorded and checked** before rollout. Statement pooling is prohibited, so a pooler does not reduce per-session state requirements.

### 7.8 Mode-change failure detection (readiness)

`/api/v1/ready` gains a context-affinity probe:

1. Open a connection, start a transaction, read `pg_backend_pid()` and `pg_backend_start()`.
2. Commit, then start a second transaction on the **same** SQLAlchemy connection and read both again.
3. If the PID/`backend_start` changed, the deployment is using transaction pooling → return `503` with `reason="pooling_mode_unsupported"` (no DSN, no host).
4. If the probe itself fails (missing context schema), `503`.

This turns an unsupported mode into a visible readiness failure instead of a silent functional break. It is **PROPOSED** and must be tested in Slice 4.

### 7.9 Deployment checklist (pooling)

- [ ] Record the deployment mode: direct or session pooling. **Owner/ops.**
- [ ] PgBouncer (if any) is `pool_mode=session`; `statement` and `transaction` are rejected by configuration review.
- [ ] Pooler `max_client_conn` / `default_pool_size` are consistent with §7.7.
- [ ] No `SET`/`RESET` session-level GUC anywhere in the request path; only `set_config(..., true)`.
- [ ] Readiness probe (§7.8) passes for 10 consecutive minutes in staging.
- [ ] Pool-leak and backend-reuse tests pass on the disposable DB.
- [ ] `hide_parameters=True` verified in the engine config.
- [ ] Statement timeout and idle-in-transaction timeout are set.
- [ ] Rollback plan if mode is wrong: switch to direct connections / session pooling; do not “try” transaction pooling in production.

---

## 8. Blocker F — credential, secret and runbook architecture (gate U6)

### 8.1 Current state (verified)

| Item | Finding | Evidence | Tag |
|---|---|---|---|
| Runtime DSN | `DATABASE_URL`, restricted role expected | `config.py:43-44`; `.env.example:2` | **VERIFIED IN SOURCE** |
| Migration DSN | `DATABASE_MIGRATION_URL`, **falls back to `DATABASE_URL` when empty** | `config.py:45-47` | **VERIFIED IN SOURCE** |
| Runtime role name | `DATABASE_RUNTIME_ROLE`, empty by default | `config.py:48-49` | **VERIFIED IN SOURCE** |
| Platform DSN | `DATABASE_PLATFORM_URL`, fail closed, no fallback | `config.py:50-53`; `session.py:105-118` | **VERIFIED IN SOURCE** |
| Auth DSN | `DATABASE_AUTH_URL`, fail closed, no fallback | `config.py:54-56`; `session.py:190-215` | **VERIFIED IN SOURCE** |
| Public DSN | **Does not exist** | repository | **VERIFIED IN SOURCE** (absence) |
| `.env.example` | Documents runtime/platform/auth only; **omits** migration DSN/role | `.env.example:1-11` | **VERIFIED IN SOURCE** |
| Alembic | Uses `migration_database_url`; exports runtime role | `alembic/env.py:12-20` | **VERIFIED IN SOURCE** |
| API container | Runs `alembic upgrade head` before `uvicorn` using the runtime environment | `Dockerfile:15` | **VERIFIED IN SOURCE** |
| Compose | One bootstrap `clinicflow` role, one DSN, placeholder secret, dev only | `docker-compose.yml:1-34` | **VERIFIED IN SOURCE** |
| CI | One `clinicflow/clinicflow` service on `5432` | `.github/workflows/ci.yml:14-27` | **VERIFIED IN SOURCE** |
| Role creation | Migrations create auth/platform/definer and `ALTER ROLE ... PASSWORD` from env values | `e4b7c1d9a206:94-114`; `d3a7f1c9b205:79-99`; `d9c2e4b17f60:602-609` | **VERIFIED IN SOURCE** |
| Secret validation | Production/staging rejects short/placeholder `SECRET_KEY`; no other secret is validated | `config.py:73-103` | **VERIFIED IN SOURCE** |
| Secret redaction | No redaction in logging; `hide_parameters` not set | `logging.py:10-25`; `session.py:12-20` | **VERIFIED IN SOURCE** |

### 8.2 Target credential matrix

| Role | Login | Inherits | Direct table grants | Function `EXECUTE` | DSN env | Pool | Purpose | Owner |
|---|---|---|---|---|---|---|---|---|
| `clinicflow_migrator` (name illustrative; may remain the existing admin role) | yes | none | schema owner / DDL | n/a | `DATABASE_MIGRATION_URL` | n/a | Alembic, seed/admin only | Operator |
| `clinicflow_app` | no | — | tenant DML (R1–R8 revokes) | F2/F7/F8/F11 + public helpers as reviewed | — | — | Grant container | Migration |
| `clinicflow_rls_runtime` | yes | `clinicflow_app` | via inheritance | via inheritance | `DATABASE_URL` | 10/20 | Clinic-facing API | Operator |
| `clinicflow_auth` | yes | none | **zero** | F1, F9, **F16, F17, F18** only | `DATABASE_AUTH_URL` | 2/3 | Authentication lifecycle | Operator |
| `clinicflow_platform` | yes | none | **zero** | F12–F15 only | `DATABASE_PLATFORM_URL` | 5/10 | Platform administration | Operator |
| `clinicflow_public` (new) | yes | none | **zero** | F10b, F10c, F19, F21, F22 only | `DATABASE_PUBLIC_URL` (new) | 2/3 | Anonymous public surface | Operator |
| `clinicflow_definer` | no | none | owns functions/context tables; BYPASSRLS | n/a | — | — | Definer owner | Migration |

Rules:

1. No login role is a member of another login role.
2. `clinicflow_auth`, `clinicflow_platform` and `clinicflow_public` have **zero** direct table/sequence grants; any grant is a release blocker.
3. `clinicflow_public` is never a member of `clinicflow_app`.
4. `clinicflow_definer` is NOLOGIN, NOSUPERUSER, BYPASSRLS, NOCREATEROLE, NOCREATEDB, NOINHERIT.
5. `clinicflow_app` remains NOLOGIN; only the runtime login inherits it.
6. The migration principal is never used by the API, worker or tests' runtime path.

### 8.3 DSN variables and ownership

| Variable | Read by | Must never be read by | Fallback |
|---|---|---|---|
| `DATABASE_URL` | app engine, worker, seed | public/auth/platform routes | none (default dev DSN only in development) |
| `DATABASE_MIGRATION_URL` | Alembic, seed/admin | API request path | **Remove the fallback** for staging/production; fail closed if unset |
| `DATABASE_RUNTIME_ROLE` | Alembic grant step | request path | empty → migration post-check must fail in production |
| `DATABASE_AUTH_URL` | auth engine (F1/F9/F16–F18) | clinic/public/platform | fail closed `503` |
| `DATABASE_PLATFORM_URL` | platform engine (F12–F15) | clinic/auth/public | fail closed `503` |
| `DATABASE_PUBLIC_URL` (new) | public engine (F10b/F10c/F19/F21/F22) | clinic/auth/platform | fail closed `503`; **never** fall back to `DATABASE_URL` |
| `DATABASE_AUTH_PASSWORD` / `DATABASE_PLATFORM_PASSWORD` / `DATABASE_PUBLIC_PASSWORD` | migration/ops role creation only | runtime app | unset → role NOT created/rotated, migration fails loudly |

**Fallback fix (required):** `migration_database_url` currently returns `database_url` when empty (`config.py:45-47`). In staging/production this can migrate as the runtime role (or worse, the runtime DSN's role) and makes the credential split cosmetic. Phase 1 Slice 4 must make the fallback development-only and raise on startup in production/staging when `DATABASE_MIGRATION_URL` or `DATABASE_RUNTIME_ROLE` is missing. This is a config change, not executed here.

### 8.4 Migration principal versus traffic principal

| Concern | Current | Target |
|---|---|---|
| Who runs Alembic | API container, with whatever `DATABASE_URL`/migration env is present | A **separate init/one-shot job** with `DATABASE_MIGRATION_URL`; the API container never migrates |
| Role attributes | Admin principal needs `CREATEROLE` because migrations create roles and set passwords | Either (a) keep a dedicated `clinicflow_migrator` with `CREATEROLE`, or (b) operator pre-creates login roles and migrations only `GRANT`/`ALTER OWNER` (preferred) |
| Password source | Migration reads `DATABASE_*_PASSWORD` and runs `ALTER ROLE ... PASSWORD` | Secret store injects the password; the SQL is executed by the init job; no password in migration files or logs |
| Schema ownership | Admin owns schema/objects | `clinicflow_migrator` owns DDL; `clinicflow_definer` owns reviewed functions; runtime owns nothing |
| Rollback | `alembic downgrade` as the same admin | Same, restricted to the disposable DB or a reviewed maintenance window |

The API Dockerfile must stop running `alembic upgrade head` in `CMD` (`Dockerfile:15`). Migration on every replica start is a race and exposes the migration credential to the traffic container.

### 8.5 Least privilege and injection containment

- Each engine is built from exactly one DSN; there is no “try auth then runtime” chain.
- A missing DSN raises a typed error → route maps to `503`; no fallback.
- `hide_parameters=True` on all engines.
- No DSN, role password or token is logged, returned in an error payload, or stored in `audit_logs.meta`.
- Error messages are static; SQLSTATE is mapped, not echoed.
- The public/definer functions use typed parameters and no dynamic SQL (§3.9).
- The migration principal is never reachable from an HTTP handler.

### 8.6 Rotation

| Credential | Procedure | Overlap | Verification |
|---|---|---|---|
| `clinicflow_auth` | Secret store updates `DATABASE_AUTH_URL`/password; `ALTER ROLE` via init job; rolling restart | Keep old password valid for one drain window if the store supports two versions; otherwise accept a short 503 | Login, refresh, reset, verify; F1/F9/F16–F18 `EXECUTE`; no table grants |
| `clinicflow_platform` | Same | Same | F12–F15; platform route 403/200 |
| `clinicflow_public` | Same | Same | Public profile/availability/booking; no table grants |
| `clinicflow_rls_runtime` | Same; `ALTER ROLE` only, never re-grant | Same | Tenant read/write; RLS still active |
| `SECRET_KEY` | Rotate only with a planned token-invalidation event; all sessions/tokens become invalid | n/a (hard cutover) | Existing access tokens `401`; re-login works |
| Migration principal | Rotate in the init job/secret store; not used at runtime | n/a | `alembic current`; round-trip in disposable DB |

Rules: never print the secret; never put it in a shell history; never commit `.env`; never reuse a DSN across roles; invalidate pooled connections after rotation (`dispose()`/restart).

### 8.7 Pool sizing per credential

Use §7.7. The auth pool is small on purpose; a login storm must fail closed (`503`) rather than exhaust the runtime pool or the database. Public booking uses its own pool so a public traffic spike cannot starve clinic staff. Platform is operationally low-volume.

### 8.8 Health checks and readiness

| Probe | Checks | Failure behaviour |
|---|---|---|
| `/api/v1/health` | process alive | 200 |
| `/api/v1/ready` | runtime DSN `SELECT 1`; schema at head; **context-affinity probe** (§7.8) | 503 with a static reason |
| Auth subsystem | `clinicflow_auth` configured and F1 callable | Login/reset return `503 AUTH_UNAVAILABLE`; API stays ready |
| Public subsystem | `clinicflow_public` configured and F22 callable | Public routes `503 BOOKING_UNAVAILABLE`; API stays ready |
| Platform subsystem | `clinicflow_platform` configured and F12 callable | Platform routes `503`; API stays ready |

Do not make the whole API unready because an optional subsystem is intentionally disabled (platform/public may be unset in some deployments). Do make the failure explicit and fail closed.

### 8.9 Monitoring (auth DB and credentials)

| Signal | Why | Alert |
|---|---|---|
| `503 AUTH_UNAVAILABLE` rate | Auth DSN/pool/function break | > 1% for 5 min |
| Login failure vs success ratio | Credential stuffing / F1 break | Baseline deviation |
| Auth pool saturation / wait time | Pool too small or leak | Wait > 250 ms p95 |
| F16/F17 error rate | Reset/verify break | Any sustained error |
| Reset requests per minute | Abuse | Threshold (OD-7) |
| Session creation rate per user/IP | Takeover signal | Anomaly |
| Public booking 5xx / `42501` | Grant/misconfig or boundary regression | Any `42501` |
| Public booking 429 rate | Abuse/limit tuning | Baseline deviation |
| Migration job failures | Schema drift | Any failure |
| `pg_stat_activity` connections by role | Pool sizing/leak | > 80% of budget |

No metric label may contain a DSN, token, email, phone or patient id. Use role names and static route names.

### 8.10 Redaction

1. Set `hide_parameters=True` on runtime, auth, platform and public engines.
2. Add a logging filter that redacts keys matching `(?i)(password|passwd|secret|token|authorization|cookie|dsn|database_url|api[_-]?key)` in structured records and exception text.
3. Sanitize exception strings before `logger.exception`: replace `postgresql+psycopg://...` with `postgresql+psycopg://<redacted>`, and replace `password=...` with `password=<redacted>`.
4. Never log request bodies on `/auth/*` or `/public/*/book`; log only field **names**/outcome.
5. `X-Request-ID` is safe; correlation ids are not secrets.
6. Audit meta is an allowlist, not a copy of the request.

### 8.11 Incident response

| Scenario | Immediate action | Follow-up |
|---|---|---|
| Runtime credential leaked | Rotate runtime password; terminate its backends; review `pg_stat_activity` and audit; RLS limits blast radius to the tenant the attacker can name (still rotate) | Post-incident review; check for new roles/grants |
| Auth credential leaked | Rotate; terminate auth backends; F16 revoke-all for affected users if session abuse suspected; review login/reset logs | Rotate `SECRET_KEY` if tokens may be forged |
| Public credential leaked | Rotate; terminate public backends; verify the role still has **zero** table grants; review public booking/audit for spam | Confirm F22 scoping |
| Platform credential leaked | Rotate; terminate; review F12–F15 calls/audit; revoke platform admin rows | Platform authorization is still `PARTIAL` until Phase 1 |
| Migration credential leaked | Rotate; review schema/ACL changes; run the catalog baseline; restore from a reviewed migration state | Treat as full compromise |
| Definer function altered | Compare `pg_proc`/owner/ACL to the migration; drop/recreate from the reviewed revision; run negative tests | Root-cause the DDL path |
| Refresh token theft/replay | F8/F18 revoke; force re-login; review rotation reuse detection | Phase 4b HMAC |
| Reset link theft | F16 is single-use; verify used/expired; revoke all sessions; notify user | Rate-limit reset |
| Log leak | Rotate any exposed secret; purge log store per policy; add redaction rule | Review retention |

### 8.12 Runbook (production, concise)

**Pre-deploy**

1. Confirm the release is Phase 1-authorized and the gate has been re-run.
2. Confirm pooling mode is direct/session (§7.9).
3. Confirm all DSNs are present and point at the right roles; confirm no fallback is active.
4. Confirm the migration job uses `DATABASE_MIGRATION_URL`; the API image does not migrate.
5. Take a database backup/snapshot outside the disposable environment.

**Deploy**

6. Run the migration job; verify `alembic current` and the catalog post-checks.
7. Deploy the API with the new images; wait for `/ready`.
8. Verify auth login/refresh/reset, public profile/availability/booking, and a staff tenant read/write.
9. Watch the signals in §8.9 for 30 minutes.

**Rotate**

10. Update the secret in the store; run the `ALTER ROLE` init step; rolling restart; verify; revoke old backends if the store supports one active secret.

**Rollback**

11. Roll back the application image first; keep the schema if the migration is backward compatible.
12. If a schema rollback is required, use the slice's reviewed downgrade and re-run the baseline; never restore a revoked grant or anonymous access.
13. Disable public booking (`503`) if the boundary is in doubt; do not fall back to runtime.

**Incident**

14. Follow §8.11; preserve logs; do not paste secrets into the incident channel.

### 8.13 Configuration changes required (documentation only; not made)

| File | Change | Slice |
|---|---|---|
| `backend/app/core/config.py` | Production-only fail-closed for `DATABASE_MIGRATION_URL`/`DATABASE_RUNTIME_ROLE`; add `database_public_url`; add startup validation that auth/platform/public DSNs are distinct from runtime | 2/4 |
| `backend/.env.example` | Add `DATABASE_MIGRATION_URL`, `DATABASE_RUNTIME_ROLE`, `DATABASE_PUBLIC_URL`, and the password variables used only by the init job | 4 |
| `backend/Dockerfile` | Remove `alembic upgrade head` from `CMD`; API starts `uvicorn` only | 4 |
| `docker-compose.yml` (dev) | Optional: add auth/platform/public roles and DSNs to match the matrix; keep dev-only credentials | 4 |
| `.github/workflows/ci.yml` | Add a security job on `127.0.0.1:55432/clinicflow_rls_*` with distinct principals; keep the existing unit job | 4 |
| Deployment manifest (outside repo or new file) | One secret per role, migration job, pooling mode, probes | 4 |

**No paid infrastructure is required.** A single PostgreSQL 17 instance with session pooling, four login roles and one migration job is sufficient for Phase 1. Redis/shared rate limiting is optional and only needed for multi-instance public traffic (OD-7).

### 8.14 Residual risk after this design

| Residual | Severity | Note |
|---|---|---|
| No production deployment manifest exists in-repo | Medium | `NOT VERIFIED`; owner must provide/approve before Slice 4 |
| Migration principal may need `CREATEROLE` | Medium | Prefer operator-created roles; otherwise document the privilege and monitor DDL |
| Secret store/rotation history unknown | Medium | Owner/ops decision; runbook above is the required shape |
| In-process rate limiting | Medium | Single-instance only until OD-7 |
| `SECRET_KEY` rotation invalidates all tokens | Low | Expected; plan the cutover |
| Public DSN adds one more secret | Low | Same lifecycle as auth/platform |

---

## 9. Function and privilege matrix

### 9.1 Roles and effective privileges (target)

| Role | Login | Inherits | Direct table privileges | Schema privileges | Purpose |
|---|---|---|---|---|---|
| `clinicflow_migrator` | yes | none | DDL owner (or pre-created role; see §8.4) | `CREATE` on `public`, `app`, `app_private` | Alembic/ops only |
| `clinicflow_app` | no | — | Tenant DML minus R1–R8; no `auth_sessions` `INSERT/UPDATE`; no `DELETE` on audit/notifications/outbox | `USAGE` on `public`, `app` | Grant container |
| `clinicflow_rls_runtime` | yes | `clinicflow_app` | via inheritance | `USAGE` | Clinic API |
| `clinicflow_auth` | yes | none | **none** | `USAGE` on `app` | Auth lifecycle |
| `clinicflow_platform` | yes | none | **none** | `USAGE` on `app` | Platform admin |
| `clinicflow_public` | yes | none | **none** | `USAGE` on `public`, `app` | Anonymous public |
| `clinicflow_definer` | no | none | owns functions + `app_private` context tables; BYPASSRLS | owns `app` functions | Reviewed definer |

Invariant: `clinicflow_auth`, `clinicflow_platform` and `clinicflow_public` must each have **zero** rows in `information_schema.role_table_grants` / `pg_class` ACLs for tenant and auth tables. A single grant is a release blocker.

### 9.2 Function matrix

“Current” reflects the source chain at head; “Phase 1” is the target. `D` = definer-owned, `pinned` = `SET search_path = pg_catalog, public`, `PUB` = `REVOKE ALL FROM PUBLIC`.

| ID | Function (signature) | Current `EXECUTE` | Phase 1 `EXECUTE` | Owner | D | PUB | Phase 1 change |
|---|---|---|---|---|---|---|---|
| F1 | `app.auth_credential_for_login(text)` | `clinicflow_auth` | `clinicflow_auth` | definer | yes | yes | none |
| F2 | `app.auth_record_login(uuid)` | `clinicflow_app` | `clinicflow_app` | definer | yes | yes | none |
| F7 | `app.auth_rotate_session(text,text,timestamptz,text,text)` | `clinicflow_app` | `clinicflow_app` | definer | yes | yes | add user-row `FOR SHARE` (OD-3) |
| F8 | `app.auth_revoke_session(text)` | `clinicflow_app` | `clinicflow_app` | definer | yes | yes | none |
| F9 | `app.auth_create_session(uuid,text,text,timestamptz,text,text)` | `clinicflow_auth` | `clinicflow_auth` | definer | yes | yes | add `p_password_hash` + `FOR SHARE`; old signature dropped (OD-3) |
| F10 | `app.public_active_clinic_by_slug(text)` | `clinicflow_app` | `clinicflow_app`, `clinicflow_public` | definer | yes | yes | grant public |
| F10b | `app.public_clinic_profile(text)` | `clinicflow_app` | `clinicflow_app`, `clinicflow_public` | definer | yes | yes | grant public |
| F10c | `app.public_clinic_directory()` | `clinicflow_app` | `clinicflow_app`, `clinicflow_public` | definer | yes | yes | grant public |
| F11 | `app.is_platform_admin()` | `clinicflow_app` | `clinicflow_app` | definer | yes | yes | none |
| F12 | `app.assert_platform_admin()` | `clinicflow_platform` | `clinicflow_platform` | definer | yes | yes | none |
| F13 | `app.platform_clinic_overview(timestamptz)` | `clinicflow_platform` | `clinicflow_platform` | definer | yes | yes | none |
| F14 | `app.platform_stats(timestamptz)` | `clinicflow_platform` | `clinicflow_platform` | definer | yes | yes | none |
| F15 | `app.platform_set_clinic_status(uuid,text,text)` | `clinicflow_platform` | `clinicflow_platform` | definer | yes | yes | none |
| **F16** | `app.auth_consume_password_reset(text,text)` | — | `clinicflow_auth` | definer | yes | yes | new |
| **F17** | `app.auth_apply_email_verification(text)` | — | `clinicflow_auth` | definer | yes | yes | new (OD-3) |
| **F18** | `app.auth_revoke_all_sessions(uuid)` | — | `clinicflow_auth` | definer | yes | yes | new |
| **F19** | `app.begin_public_context(text)` → profile | — | `clinicflow_public` | definer | yes | yes | new (replaces 0.8C slug→id variant) |
| **F20** | `app.current_context_kind()` | — | `clinicflow_app`, `clinicflow_public` | definer | yes | yes | new |
| **F21** | `app.public_availability_inputs(text,uuid,uuid,date,date,uuid)` | — | `clinicflow_public` | definer | yes | yes | new |
| **F22** | `app.public_create_booking(text,uuid,uuid,uuid,timestamptz,text,text,text,text,text)` | — | `clinicflow_public` | definer | yes | yes | new |
| **F23** | `app.public_booking_notify(uuid,uuid)` | — | **none** (definer-internal; called by F22) | definer | yes | yes | new |
| — | `app.guard_user_security_columns()` | trigger (no grant needed) | unchanged | definer | no (trigger) | yes | none |
| — | `app.end_request_context()` | — | `clinicflow_app`, `clinicflow_public` | definer | yes | yes | new (Slice 1) |
| — | `app.begin_request_context(...)` | — | `clinicflow_app` | definer | yes | yes | new (Slice 1) |
| — | `app.begin_clinic_context(...)` | — | `clinicflow_app` | definer | yes | yes | new (Slice 1) |
| — | `app.sweep_request_context()` | — | **none** (scheduler/definer) | definer | yes | yes | new (Slice 1) |

Current F12–F15 grants: moved to `clinicflow_platform` in Phase 0.2 (`d3a7f1c9b205`); F11 remains on `clinicflow_app`. If the live catalog differs, the live value wins and the difference is a finding (baseline D7).

### 9.3 Table exposure matrix

`—` = no grant. `R` = `SELECT` via RLS/permissive policy. `DML` = `SELECT/INSERT/UPDATE/DELETE` subject to RLS and R1–R8. All function-mediated access is not a table grant.

| Table class | `clinicflow_app`/runtime | `clinicflow_auth` | `clinicflow_platform` | `clinicflow_public` | Public reachability |
|---|---|---|---|---|---|
| `clinics`, `clinic_settings`, `branches`, `doctors`, `services`, `doctor_services`, `doctor_schedules`, `clinic_holidays` | R/DML (staff) | — | — | — | F10b/F10c/F19/F21 projection only |
| `patients` | DML | — | — | — | **none** |
| `appointments`, `appointment_status_history` | DML | — | — | — | **none** (F22 writes, returns no row) |
| `invoices`, `invoice_items`, `payments`, `refunds` | DML | — | — | — | **none** |
| `queue_entries` | DML | — | — | — | **none** |
| `clinic_counters`, `idempotency_keys` | DML | — | — | — | **none** (F22 writes) |
| `audit_logs` | `INSERT`, `SELECT` (no `UPDATE/DELETE`) | — | — | — | **none** (F22 inserts) |
| `clinic_memberships` | R/DML per policy | — | — | — | **none** |
| `users` | `SELECT`/`INSERT`/`UPDATE` (no `DELETE`), guard applies | — | — | — | **none** |
| `auth_sessions` | `SELECT` only (Phase 1 target; `INSERT/UPDATE` revoked) | via F9/F16/F18 | — | — | **none** |
| `auth_tokens` | `SELECT/INSERT/UPDATE` (no `DELETE`) R9 residual | via F16/F17 | — | — | **none** |
| `attempts`? (if present) | per policy | — | — | — | **none** |
| `notification_outbox`, `notifications` | `SELECT/INSERT` (no `UPDATE/DELETE` on notifications) | — | — | — | **none** |
| `platform_admins` | `SELECT` only | — | via F12–F15 | — | **none** |
| `app_private.request_context` | — | — | — | — | **none** |
| `app_private.auth_session_context` | — | — | — | — | **none** |

The Phase 1 migration post-check must enumerate **every** table in `public` and fail if `clinicflow_public` has any privilege other than `USAGE` on the schema. It must also fail if `clinicflow_auth`/`clinicflow_platform` gain a table privilege.

### 9.4 Policy changes (layer 2)

New restrictive policy `public_context_denied` (`AS RESTRICTIVE FOR ALL TO clinicflow_app`, `USING`/`WITH CHECK` `app.current_context_kind() IS DISTINCT FROM 'public'`) on the sensitive class:

`patients`, `appointments`, `appointment_status_history`, `invoices`, `invoice_items`, `payments`, `refunds`, `queue_entries`, `clinic_counters`, `idempotency_keys`, `audit_logs`, `clinic_memberships`, `notification_outbox`, `notifications`, and any medical/prescription table present at head.

Expected counts after Phase 1: 29 existing + N restrictive (N = number of sensitive tables). The exact N is recorded from the catalog at Slice 2, not guessed here.

### 9.5 Migration post-check assertions (must be in the migration)

1. `clinicflow_public` exists, `LOGIN`, `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEROLE`, `NOCREATEDB`.
2. `clinicflow_public` has **zero** table/sequence privileges in `public`.
3. `clinicflow_public` is not a member of `clinicflow_app`.
4. F19/F21/F22 are owned by `clinicflow_definer`, `prosecdef=true`, `proconfig` contains `search_path=pg_catalog, public`, `PUBLIC` has no `EXECUTE`, and only `clinicflow_public` has `EXECUTE`.
5. F16/F17/F18 have the same shape and only `clinicflow_auth` has `EXECUTE`.
6. F23 has no `EXECUTE` grantee other than the definer.
7. Runtime still cannot execute F1/F16/F17/F18; runtime still cannot `INSERT/UPDATE auth_sessions`.
8. `clinicflow_auth`/`clinicflow_platform` still have zero table grants.
9. The restrictive policies exist, are `RESTRICTIVE`, and target `clinicflow_app`.
10. Every definer function is NOSUPERUSER-owned; no `SECURITY DEFINER` function is owned by a superuser.
11. Schema/function owners are not driftable by the runtime role.
12. `alembic_version` is the expected revision.

A failed check aborts the migration.

### 9.6 Release-blocking privilege invariants

- No `clinicflow_public` table grant.
- No public `EXECUTE` on any privileged function.
- No runtime `EXECUTE` on F1/F9/F16/F17/F18.
- No runtime `INSERT/UPDATE` on `auth_sessions`.
- No `BYPASSRLS` login role.
- No `SECURITY DEFINER` function owned by a superuser or by a login role.
- No `PUBLIC` `EXECUTE` on any function in `app`.
- No `FORCE ROW LEVEL SECURITY` introduced by Phase 1 (deferred).

---

## 10. Public booking API contracts

### 10.1 `POST /api/v1/public/clinics/{slug}/book`

| Property | Value |
|---|---|
| Auth | None (anonymous). Cookie-less. |
| Tenant input | `slug` path parameter only |
| Body | `PublicBookingRequest` (`extra="forbid"`) |
| Success | `201 PublicBookingConfirmation` |
| Idempotent replay | `201` with the same `reference` |
| Errors | §10.4 |
| Rate limit | §10.5 |
| Transaction | one; function atomic |
| Cache | `Cache-Control: no-store` |
| Security headers | existing middleware |

### 10.2 Request schema

| Field | Type | Required | Constraints | Notes |
|---|---|---|---|---|
| `doctor_id` | UUID | yes | must be active, in clinic, linked to service/branch | public identifier |
| `service_id` | UUID | yes | active, in clinic | public identifier |
| `branch_id` | UUID | conditional | active, in clinic; may be omitted if the doctor has exactly one active branch | public identifier |
| `start_at` | ISO 8601 datetime | yes | timezone offset required; future; within notice/advance/schedule | canonicalized to UTC in the fingerprint |
| `patient_name` | string | yes | 2–160 chars; no control chars | not echoed in confirmation |
| `phone` | string | yes | 6–32 chars; digits, spaces, `+`, `-`, `()` | normalized for matching |
| `email` | email string | no | ≤ 320; normalized lower case | used for confirmation email |
| `idempotency_key` | string | no | 1–120 ASCII | header takes precedence |

**Forbidden fields (rejected with `422`):** `clinic_id`, `patient_id`, `appointment_id`, `invoice_id`, `fee_minor`, `currency`, `status`, `source`, `created_by_user_id`, `queue_number`, `doctor`, `service`, `branch`, `token`, `user_id`.

### 10.3 Response schema

`PublicBookingConfirmation`:

| Field | Type | Nullable | Notes |
|---|---|---|---|
| `reference` | string | no | appointment reference; the confirmation code |
| `status` | string | no | always `"confirmed"` in Phase 1 |
| `start_at` | datetime (offset) | no | clinic-local offset or UTC; contract must pick one (recommend clinic-local with offset) |
| `end_at` | datetime (offset) | no | same convention |
| `timezone` | string IANA | no | e.g. `Asia/Kolkata` |
| `clinic_name` | string | no | display name |
| `doctor_name` | string | no | display name |
| `service_name` | string | no | display name |
| `branch_name` | string | yes | null if the clinic has no branch record |

**Never present:** any UUID, `clinic_id`, `patient`, `invoice`, `queue`, `fee`, `currency`, `created_by`, `source`, `history`, `rescheduled_count`, tokens, hashes, internal paths.

### 10.4 Error contract

| HTTP | Code | Trigger | Body |
|---|---|---|---|
| `400` | `INVALID_BOOKING_REQUEST` | missing/malformed field, naive datetime, bad lengths | `{"detail":{"code":"INVALID_BOOKING_REQUEST","message":"..."}}` |
| `403` | `BOOKING_DISABLED` | `allow_public_booking = false` | static message |
| `404` | `CLINIC_NOT_FOUND` | unknown/suspended slug | static message |
| `404` | `SLOT_NOT_FOUND` | doctor/service/branch mismatch, outside schedule/notice/advance, holiday | static, **uniform** |
| `409` | `SLOT_UNAVAILABLE` | `23P01` exclusion violation or busy slot | static |
| `409` | `IDEMPOTENCY_MISMATCH` | key reused with a different fingerprint | static |
| `422` | FastAPI validation | unknown field / wrong type | standard |
| `429` | `RATE_LIMITED` | bucket exceeded | `Retry-After` header |
| `503` | `BOOKING_UNAVAILABLE` | public DSN unset, function missing, `42501`, connection failure | static; no internals |
| `500` | `INTERNAL_ERROR` | unexpected | generic; request id only |

Error bodies must not include SQLSTATE, table/column names, DSNs, tenant ids or stack traces. `42501` on the public path is logged at error level with the request id (server-side only).

### 10.5 Rate-limit contract

| Bucket | Key | Limit | Window | Status |
|---|---|---|---|---|
| Per client | hashed IP | 10 booking attempts | 10 min | `429` |
| Per phone | normalized phone hash | 5 bookings | 24 h | `429` |
| Per clinic | clinic id | 60 bookings | 1 h | `429` |
| Global | route | 100 requests | 1 min | `429` |

**PROPOSED** values; tune after evidence. In-process only until OD-7. `Retry-After` is set. The limiter must not reveal whether a phone exists.

### 10.6 `GET /api/v1/public/clinics/{slug}` (changed internals)

- Uses F19 (or F10b + projection) and returns only public profile fields.
- No `clinic_settings` ORM read outside the function; no clinic GUC set.
- Response unchanged in shape unless owner approves a field change.

### 10.7 `GET /api/v1/public/clinics/{slug}/availability` (changed internals)

- Validates doctor/service/branch through F21; returns only free slots.
- `AvailabilityResponse` may keep `doctor_id`/`service_id`/`branch_id` (they are request inputs / public identifiers), but must not include patient, appointment or invoice data.
- If `allow_public_booking=false`, return the existing validation error (or `403`), consistently with booking.
- Slots are advisory; F22 revalidates.

### 10.8 `GET /api/v1/public/clinics` (unchanged)

- Uses F10c. No tenant table access. No context row required.

### 10.9 Versioning and compatibility

The confirmation response is a **breaking change**. Clients that read `patient`, `invoice` or `queue` from the public booking response must be updated. There is no compatibility field for those objects. If a client needs appointment management after booking, it must authenticate; Phase 1 does not add an anonymous management token. This is owner decision OD-6.

---

## 11. Updated diagrams

### 11.1 Current public flow (defect)

```
Browser
  │  POST /public/clinics/{slug}/book
  ▼
FastAPI (public.py)  ── get_anonymous_request_db ──► runtime engine (full DML)
  │
  ├─ get_public_clinic(slug): F10b (definer) ──► active clinic
  │      └─ set_clinic_context(clinic_id)  ← public URL controls the GUC
  │
  ├─ find_or_create_patient ──► patients (RLS: clinic_id = GUC → ALLOW)
  ├─ create_booking ──► appointments/invoices/queue/audit/idempotency
  │                      (RLS: clinic_id = GUC → ALLOW; full DML)
  └─ appointment_out ──► patient + invoice + queue + ids
```

Result: anonymous slug knowledge ⇒ clinic-wide patient/appointment read/write.

### 11.2 Target public flow (Phase 1)

```
Browser
  │  POST /public/clinics/{slug}/book
  ▼
FastAPI (public.py)  ── get_public_db ──► clinicflow_public
  │                                        (LOGIN, zero table grants)
  ├─ F19 begin_public_context(slug) ──► app_private.request_context(kind=public)
  │        (definer resolves active clinic; no caller clinic id)
  │
  ├─ F21 public_availability_inputs(slug, doctor, service, dates)
  │        (definer: validated schedule + busy start/end only)
  │
  └─ F22 public_create_booking(slug, ...)
           │  definer (BYPASSRLS) — every statement scoped to v_clinic_id
           ├─ clinics/settings/branches/doctors/services  (read)
           ├─ patients (find-or-create, advisory lock)
           ├─ appointments + EXCLUDE constraint (23P01 → 409)
           ├─ appointment_status_history
           ├─ invoices + invoice_items
           ├─ audit_logs (no PII)
           ├─ idempotency_keys (FOR UPDATE)
           └─ F23 notifications/outbox
           ▼
     confirmation row (reference, times, names)
           ▼
     PublicBookingConfirmation  (no patient/invoice/queue/ids)
```

Barriers: **(1)** `clinicflow_public` has no table grants; **(2)** restrictive `public_context_denied` policies; **(3)** function projections only.

### 11.3 Target authenticated clinic flow (unchanged by Phase 1 except context store)

```
Access token (sub only) ──► get_token_identity(sub)
  │
  ├─ runtime engine (clinicflow_rls_runtime)
  ├─ begin_request_context(user, session proof) ──► request_context(kind=user)
  ├─ resolve_clinic(membership) ──► begin_clinic_context(user, session, clinic)
  │        (definer validates proof + active membership; no caller GUC)
  ├─ after_begin replays legacy GUCs / getters read the ledger
  ├─ RLS permissive policies (clinic/user) + restrictive public_context_denied (kind != public)
  └─ commit / end_request_context / sweep
```

### 11.4 Reset-password flow (target)

```
POST /auth/reset-password  (get_auth_db → clinicflow_auth, zero table grants)
  │
  └─ F16 auth_consume_password_reset(hash, new_hash)  [definer]
        ├─ SELECT auth_tokens ... FOR UPDATE (unused/unexpired/purpose)
        ├─ SELECT users ... FOR UPDATE (active)
        ├─ UPDATE users.password_hash
        ├─ UPDATE auth_tokens.used_at
        └─ F18 auth_revoke_all_sessions(user_id)
              └─ UPDATE auth_sessions SET revoked_at=now() WHERE user_id=... AND revoked_at IS NULL
  ▼
200 / 400 (uniform) — no runtime table DML anywhere
```

### 11.5 Context and pooling lifecycle

```
Request start
  │  acquire connection (session pooling / direct only)
  ├─ begin
  │    └─ after_begin: replay set_config(..., true) for compatibility
  ├─ begin_*_context: INSERT request_context(backend_pid, backend_start, kind, expiry)
  ├─ statements: getters read request_context by (pid, backend_start, now < expiry)
  ├─ commit/rollback  (GUCs cleared)
  ├─ end_request_context: DELETE row for this pid
  └─ return connection to pool
        └─ next request: new row; backend reuse detected by backend_start
```

Unsupported: transaction pooling (pid changes mid-request) and statement pooling (no transaction affinity).

---

## 12. Cross-design threat model

Every threat has a DB-level or operational mitigation and at least one acceptance test in §13. “Test” is an ID; no test is claimed as run.

| ID | Threat | Affected surface | Mitigation | Acceptance test |
|---|---|---|---|---|
| T1 | **Anonymous impersonation**: public traffic obtains a user/clinic identity and acts as staff. | Public context, GUCs, ledger | Public principal has zero table grants; F19 refuses to overwrite a different-kind context; `begin_clinic_context`/`begin_request_context` are not executable by public; ledger is definer-only. | NT-A1, NT-A2, NT-A3 |
| T2 | **Cross-clinic access**: caller names another tenant (id/header/GUC) and reads/writes its rows. | Public + clinic routes | No clinic id in public schemas; F19/F21/F22 resolve by slug; every F22 statement is scoped to `v_clinic_id`; F21 validates doctor/service/branch membership; runtime `resolve_clinic` requires active membership. | NT-A4, NT-A5, NT-B3 |
| T3 | **Patient exposure** via the booking response or availability. | `PublicBookingConfirmation`, F21 | Confirmation allowlist excludes patient/invoice/queue/ids; F21 returns busy start/end only, no patient data; unrestricted `AppointmentOut` is staff-only. | NT-B1, NT-B2, NT-B6 |
| T4 | **Proof theft**: access/refresh token stolen from storage, logs or a DB dump. | Tokens, logging | HttpOnly/SameSite cookies (existing); TLS; raw token never logged; `hide_parameters`; hashed at rest; short access expiry; SHA-256 at-rest is a known residual (Phase 4b HMAC). | NT-D1, NT-D2 |
| T5 | **Proof replay**: refresh token reused after rotation. | F7, refresh route | F7 rotation + reuse detection; revoked/expired refresh fails; F16/F18 revoke all on reset. | NT-C3, NT-C4 |
| T6 | **Revocation race**: a refresh rotates concurrently with reset/revoke and survives. | F7/F9/F16/F18 | `FOR UPDATE` on user row in F16/F18; `FOR SHARE` + password-hash check in F7/F9; one transaction. | NT-C5, NT-C6 |
| T7 | **Refresh replay after logout/reset** | F8/F16/F18 | Session revoked by token hash or user id; refresh validates live unrevoked/unexpired. | NT-C4 |
| T8 | **Credential compromise** (runtime/auth/platform/public/migration). | DSNs, roles | Separate DSNs per role; zero-grant auth/platform/public; rotation runbook; least privilege; monitoring; incident response. | NT-E1, NT-E2, NT-F1 |
| T9 | **Definer abuse**: an over-broad or altered `SECURITY DEFINER` function reads/writes another tenant. | F16–F23, definer role | Definer NOSUPERUSER, NOLOGIN, NOINHERIT; pinned `search_path`; `PUBLIC` revoked; explicit clinic predicates; catalog post-checks; cross-clinic tests. | NT-B3, NT-B4, NT-F2 |
| T10 | **SQL injection** in a public/auth route. | Public/auth handlers | Typed parameters; no dynamic SQL/identifiers; separate low-privilege principals; `hide_parameters`; generic errors. | NT-A6, NT-B7 |
| T11 | **Pool leakage**: context from one request visible to the next. | `after_begin`, ledger, pool | Transaction-local `set_config`; `end_request_context`; expiry; `backend_start` check; leak test; session pooling only. | NT-E3, NT-E4 |
| T12 | **Platform escalation**: clinic/public credential reaches F12–F15 or platform tables. | Platform routes | Platform functions only on `clinicflow_platform`; zero table grants; F11 identity from ledger; runtime/public cannot execute F12–F15. | NT-F3 |
| T13 | **Reset takeover**: stolen/raced reset token changes a password and keeps the attacker session. | F16/F18/F9 | Single-use `FOR UPDATE` token; atomic password+revoke; all sessions revoked; F9 hash check; uniform errors. | NT-C1, NT-C2, NT-C5, NT-C6 |
| T14 | **Booking abuse**: spam, slot exhaustion, enumeration, DoS. | Public booking | Per-IP/phone/clinic limits; idempotency; `EXCLUDE` race control; uniform errors; separate pool; no PII in response. | NT-B5, NT-B8, NT-G1 |
| T15 | **Log leakage**: tokens/PII/DSNs in logs or errors. | Logging, handlers | `hide_parameters`; redaction filter; static error bodies; no request-body logging; exception sanitizer. | NT-D1, NT-D3 |
| T16 | **Existence oracle**: response reveals whether a phone/email/clinic/patient exists. | Booking, reset, directory | Uniform `404`; confirmation never echoes patient; reset returns the same message for invalid/used/unknown; directory is public by design. | NT-B2, NT-C7 |
| T17 | **Ledger tampering**: runtime/public writes `request_context` directly. | `app_private` | No grants to any login role; definer-only; RLS with no policy; foreign key/check constraints; expiry. | NT-A7 |
| T18 | **No-context / worker access**: a session with no context reads tenant data. | Worker, background | Getters return `none`; permissive policies require non-null context; worker uses its own reviewed path (not Phase 1); no public grants. | NT-A8, NT-F4 |
| T19 | **Migration-role exposure**: API container migrates as a privileged role. | Dockerfile, deploy | Separate migration job; remove `alembic upgrade` from API CMD; production fail-closed; secret not in app env. | NT-E5, NT-F5 |
| T20 | **Mode change to transaction pooling** silently breaks context. | Deployment | Readiness affinity probe; documented session-only; statement pooling prohibited. | NT-E6 |

---

## 13. Negative-test matrix

All rows are **`NOT RUN`** in this document. “DB” rows require the authorized disposable database (§6); “HTTP” rows require the app test client against the same DB; “static” rows are source/config assertions. No row may be marked passed without captured evidence.

### 13.1 Blocker A — public boundary

| ID | Layer | Setup | Action | Expected | Slice | Status |
|---|---|---|---|---|---|---|
| NT-A1 | DB | Connect as `clinicflow_public` | `SELECT count(*) FROM public.patients` | `42501` | 2 | **NOT RUN** |
| NT-A2 | DB | Same | `INSERT/UPDATE/DELETE` on `patients`, `appointments`, `invoices`, `payments`, `queue_entries`, `audit_logs`, `auth_sessions`, `auth_tokens`, `app_private.request_context` | `42501` for every table | 2 | **NOT RUN** |
| NT-A3 | DB | Runtime session; create a `public` context via F19 | Query the same sensitive set | Zero rows / `42501`; restrictive policy denies | 2 | **NOT RUN** |
| NT-A4 | DB | Public session; start F19 for clinic A | Attempt doctor/service/branch from clinic B through F21/F22 | `404 SLOT_NOT_FOUND`; no row written | 2 | **NOT RUN** |
| NT-A5 | DB | Runtime session | `set_config('app.current_clinic_id', <other clinic>, true)` then query `patients` | Zero rows (getters read the ledger, not the GUC) | 2 | **NOT RUN** |
| NT-A6 | DB/HTTP | Public session | Injection-shaped slug/body (`' OR 1=1`, `;`, `$$`) | `404`/`422`; no extra rows; no SQL error leaked | 2 | **NOT RUN** |
| NT-A7 | DB | Runtime/public | Direct `INSERT/UPDATE/DELETE` on `app_private.request_context` | `42501` | 1/2 | **NOT RUN** |
| NT-A8 | DB | Runtime session with no context | `SELECT` tenant tables | Zero rows (fail closed) | 1 | **NOT RUN** |
| NT-A9 | DB | Public session | `EXECUTE app.begin_clinic_context(...)`, `app.begin_request_context(...)`, F2/F7/F8/F9/F11/F12–F15 | `42501` for each | 2 | **NOT RUN** |
| NT-A10 | DB | Catalog | Enumerate `clinicflow_public` table/sequence grants | Zero | 2 | **NOT RUN** |
| NT-A11 | DB | Public session | Call F19 for a suspended/unknown slug | `P0002`/`404`; no context row for the clinic | 2 | **NOT RUN** |
| NT-A12 | DB | Two backends / pooled connection | Public context on backend 1; reuse connection for a staff request | No public context leaks into the staff context; `end_request_context` removed the row | 1/2 | **NOT RUN** |

### 13.2 Blocker B — booking contract and races

| ID | Layer | Setup | Action | Expected | Slice | Status |
|---|---|---|---|---|---|---|
| NT-B1 | HTTP | Valid booking | Read response keys | Exactly the allowlist; no `patient`/`invoice`/`queue`/UUID | 2/3 | **NOT RUN** |
| NT-B2 | HTTP | Booking with an existing vs new phone | Compare responses/bodies | Indistinguishable except the reference; no patient id | 2/3 | **NOT RUN** |
| NT-B3 | DB/HTTP | Doctor/service/branch from another clinic | Book | `404 SLOT_NOT_FOUND`; no appointment/invoice/patient row | 2/3 | **NOT RUN** |
| NT-B4 | DB | Call F22 with a forged `p_slug`/ids | Attempt cross-clinic write | Rejected; zero rows outside the resolved clinic | 2/3 | **NOT RUN** |
| NT-B5 | HTTP | Two concurrent bookings for the same slot | Fire in parallel | One `201`, one `409 SLOT_UNAVAILABLE`; exactly one appointment | 2/3 | **NOT RUN** |
| NT-B6 | HTTP | `allow_public_booking=false` | Availability and book | Consistent `403 BOOKING_DISABLED`; no write | 2/3 | **NOT RUN** |
| NT-B7 | HTTP | Unknown body fields (`clinic_id`, `fee_minor`, `status`, `patient_id`) | Book | `422`; no lookup/write | 2/3 | **NOT RUN** |
| NT-B8 | HTTP | Same `Idempotency-Key`, same payload ×2 | Book twice | Same `reference`; one appointment/invoice/audit | 2/3 | **NOT RUN** |
| NT-B9 | HTTP | Same key, different payload | Book | `409 IDEMPOTENCY_MISMATCH`; no second appointment | 2/3 | **NOT RUN** |
| NT-B10 | HTTP | Naive datetime / past / beyond max advance | Book | `400`/`404`; no write | 2/3 | **NOT RUN** |
| NT-B11 | DB | F22 failure injected after appointment insert | Retry / inspect | No partial invoice/audit/idempotency; transaction rolled back | 2/3 | **NOT RUN** |
| NT-B12 | HTTP | `DATABASE_PUBLIC_URL` unset | Book | `503 BOOKING_UNAVAILABLE`; no runtime fallback | 2/3 | **NOT RUN** |
| NT-B13 | DB | F22 audit row | Inspect `meta` | No name/phone/email/clinical text; `actor_user_id` null | 2/3 | **NOT RUN** |
| NT-B14 | HTTP | Availability snapshot | Inspect fields | No patient/appointment identity; only slot times/ids | 2/3 | **NOT RUN** |
| NT-B15 | DB | Book, then query `patients` as public | Direct read | `42501`; the booking did not create a public-readable path | 2/3 | **NOT RUN** |

### 13.3 Blocker C — reset/auth lifecycle

| ID | Layer | Setup | Action | Expected | Slice | Status |
|---|---|---|---|---|---|---|
| NT-C1 | DB | Valid reset token | F16 once | Password changed; token used; all sessions revoked | 2/3 | **NOT RUN** |
| NT-C2 | DB | Same token twice | F16 twice | First succeeds; second `P0001 RESET_TOKEN_INVALID`; no second password change | 2/3 | **NOT RUN** |
| NT-C3 | HTTP | Expired token | Reset | `400` uniform; no change | 2/3 | **NOT RUN** |
| NT-C4 | HTTP | Reset, then refresh with an old refresh token | Refresh | `401` (revoked) | 2/3 | **NOT RUN** |
| NT-C5 | DB | Concurrent reset + refresh | Run in parallel | No session created before the reset survives; consistent final state | 2/3 | **NOT RUN** |
| NT-C6 | DB | Login verified old hash, reset commits, then F9 | Create session | `P0001`; no session | 2/3 | **NOT RUN** |
| NT-C7 | HTTP | Unknown/used reset token | Reset | Same message/status as invalid; no user enumeration | 2/3 | **NOT RUN** |
| NT-C8 | DB | Runtime role | `EXECUTE F16/F17/F18` | `42501` | 2/3 | **NOT RUN** |
| NT-C9 | DB | Runtime role | `INSERT/UPDATE auth_sessions` | `42501` | 2/3 | **NOT RUN** |
| NT-C10 | DB | Catalog | Check F16–F18 owner/ACL | Definer-owned, `prosecdef`, pinned, auth-only, no `PUBLIC` | 2/3 | **NOT RUN** |
| NT-C11 | HTTP/DB | Verify-email (if F17 included) | Verify twice | First verifies; second fails; only `is_verified` changed | 2/3 | **NOT RUN** |
| NT-C12 | HTTP | Verify-email (if deferred) | Verify | Documented failure recorded; no silent success | 4b | **NOT RUN** |
| NT-C13 | DB | Reset with null/malformed hash | F16 | `22023`; no change | 2/3 | **NOT RUN** |

### 13.4 Blockers D/E/F — environment, pool, credential

| ID | Layer | Setup | Action | Expected | Slice | Status |
|---|---|---|---|---|---|---|
| NT-D1 | Static | Logs after login/reset/public booking | Search for raw tokens/passwords/DSN | None; redaction works | 2/4 | **NOT RUN** |
| NT-D2 | DB | `auth_sessions`/`auth_tokens` dump | Inspect stored values | Only hashes, no raw token | 2/3 | **NOT RUN** |
| NT-D3 | HTTP | Force an unexpected exception | Read response/log | Static 500; request id; no stack/SQL/DSN in the response | 2/4 | **NOT RUN** |
| NT-E1 | DB | Catalog | `clinicflow_public`/auth/platform grants | Zero table grants; distinct roles | 2/4 | **NOT RUN** |
| NT-E2 | Static | Config | Missing `DATABASE_AUTH_URL`/`PUBLIC_URL`/`PLATFORM_URL` | Route `503`; no fallback to `DATABASE_URL` | 2/4 | **NOT RUN** |
| NT-E3 | DB | Pool | Set context, commit, return connection, acquire again | No previous context visible | 1/4 | **NOT RUN** |
| NT-E4 | DB | Pool | Two concurrent requests on different backends | Contexts isolated; `backend_start` check works | 1/4 | **NOT RUN** |
| NT-E5 | Static/ops | API container env | Inspect CMD and env | No `alembic upgrade` in API; migration DSN absent from API | 4 | **NOT RUN** |
| NT-E6 | HTTP | Simulated transaction pooler | `/ready` affinity probe | `503 pooling_mode_unsupported` | 4 | **NOT RUN** |
| NT-F1 | DB | Catalog | `clinicflow_auth`/platform/public table grants | Zero | 2/4 | **NOT RUN** |
| NT-F2 | DB | Catalog | Definer functions owner/`prosecdef`/`proconfig`/ACL | Matches §9.5 | 2/4 | **NOT RUN** |
| NT-F3 | DB | Runtime/public | `EXECUTE` F12–F15 | `42501` | 2/4 | **NOT RUN** |
| NT-F4 | DB | Worker/no context | Read tenant data | Zero rows / reviewed worker path only | 4 | **NOT RUN** |
| NT-F5 | Ops | Production-like env | Missing migration DSN/role | Startup/migration fails closed; no runtime fallback | 4 | **NOT RUN** |
| NT-G1 | HTTP | Exceed each rate bucket | Book | `429` with `Retry-After`; no write | 2/4 | **NOT RUN** |
| NT-G2 | DB | Baseline catalog | Run §6.7 D1–D11 | Matches source-level expectations | 1/3 | **BLOCKED** |

---

## 14. Migration and rollback plan

### 14.1 Revision sequence

No revision is created by this document. Names are placeholders; each slice is one reversible revision, parent = current head at the time.

| Slice | Revision (placeholder) | Contents | Downgrade |
|---|---|---|---|
| 1 | `<rev>_sr02_phase1_context_store.py` | `app_private` schema; `request_context`; `auth_session_context`; private validators; `begin_request_context`, `begin_clinic_context`, `begin_public_context` (slug), `end_request_context`, `sweep_request_context`; `current_*` getters (replaced in place); indexes; RLS on private tables; ACLs; post-checks. **No application code.** | Drop functions/tables/schema objects; restore prior getters; no tenant data touched. |
| 2 | `<rev>_sr02_phase1_public_boundary.py` | `clinicflow_public` role (or assert operator-created); zero table grants; F19–F23 (or F19/F21/F22 + F23 internal); restrictive `public_context_denied` policies; F16–F18 auth functions; F7/F9 replacement (OD-3); function grants; post-checks. | Drop policies/functions; revoke public grants; set public role NOLOGIN (leave inert, matching the auth/platform precedent); **never** re-grant runtime `auth_sessions` DML or anonymous tenant access. |
| 3 | none | Tests only (`backend/tests/security/*` + conftest public DSN guard). | n/a |
| 4 | optional `<rev>_sr02_phase1_hardening.py` | Only if the owner approves additional catalog assertions/`FORCE RLS`-adjacent hardening. **Not required** for A–C. | Reviewed inverse. |

### 14.2 Expand/contract order (application deploy)

1. **Expand (schema):** apply Slice 1 (context store) and Slice 2 (functions/policies/role/grants). The old public route still runs on runtime; it is not yet switched. No regression is expected because the new objects are additive.
2. **Switch (app):** deploy the code that uses `get_public_db` + F19/F21/F22, `get_auth_db` + F16/F17, and the new confirmation schema. Remove public use of `create_booking`/`appointment_out`.
3. **Contract (after soak):** remove dead code paths and, if any, the temporary compatibility shims. Do not revoke grants that staff routes need.
4. **Never** do a big-bang where the schema migration drops the old policy/function before the application switch is observable as healthy.

### 14.3 Data migration

- No tenant data is rewritten.
- Existing `idempotency_keys` rows remain valid; the scope/key scheme is unchanged.
- Existing sessions remain valid until expiry/revocation; O8's cutover REVOKE ALL is a separate recorded decision and is **not** executed here.
- No backfill of `request_context`; rows are per-request and ephemeral.
- No change to `auth_sessions`/`auth_tokens` columns.

### 14.4 Failure and rollback triggers

| Trigger | Action |
|---|---|
| Migration post-check fails | Transaction rolls back; do not deploy; fix the migration |
| `/ready` fails after Slice 1 | Roll back Slice 1; keep the previous app image |
| Public booking 5xx/`42501` after switch | Disable public booking (`503`); roll back the app image; keep the schema if additive; do not fall back to runtime |
| Reset/verify `5xx` after switch | Roll back the app image; auth routes fail closed; do not re-grant runtime DML |
| Pooling probe fails | Switch to direct/session pooling; do not enable transaction pooling |
| Credential misconfiguration | Roll back the deployment; rotate; verify roles; never print the secret |

### 14.5 Forbidden rollbacks

- Re-granting `INSERT/UPDATE` on `auth_sessions` to runtime.
- Re-granting any public/auth/platform table privilege.
- Restoring the old `AppointmentOut` public booking response.
- Re-enabling `set_clinic_context` on the public path.
- Restoring a proof-less context setter (the Phase 0.5 defect).
- Dropping the restrictive policies while keeping a public table grant.
- Enabling statement/transaction pooling to “make the context work”.

### 14.6 Migration post-checks

Every Phase 1 migration ends with the assertions in §9.5. A migration that cannot assert its own invariants is not accepted, even if it applies cleanly.

---

## 15. Deployment and runbook

### 15.1 Preflight checklist (owner/ops)

- [ ] Phase 1 has a **separate explicit owner authorization** (this document is not one).
- [ ] The Phase 1 gate has been re-run and accepts the A–F resolutions.
- [ ] Pooling mode is recorded: **direct or session** only; `statement` prohibited; `transaction` unsupported (§7).
- [ ] All DSNs exist and are distinct: runtime, auth, platform, public, migration.
- [ ] `DATABASE_MIGRATION_URL` and `DATABASE_RUNTIME_ROLE` are set; the production fallback is disabled.
- [ ] The API image does **not** run migrations; a one-shot migration job exists.
- [ ] Secrets come from the approved store; none are in git, `.env.example`, Compose or CI logs.
- [ ] A database backup/snapshot exists outside the disposable environment.
- [ ] Monitoring for §8.9 is live.
- [ ] Rollback image and the reviewed downgrade procedure are available.

### 15.2 Environment matrix (names only; no values)

| Variable | Runtime app | Migration job | Worker | Notes |
|---|---|---|---|---|
| `ENVIRONMENT` | yes | yes | yes | production/staging/development |
| `SECRET_KEY` | yes | no | yes | ≥ 32 chars, unique, CSPRNG; production validation exists |
| `DATABASE_URL` | yes | no | yes | `clinicflow_rls_runtime` |
| `DATABASE_MIGRATION_URL` | **no** | yes | no | dedicated migrator |
| `DATABASE_RUNTIME_ROLE` | no | yes | no | grant target for migrations |
| `DATABASE_AUTH_URL` | yes | no | no | `clinicflow_auth` |
| `DATABASE_PLATFORM_URL` | yes | no | no | `clinicflow_platform` |
| `DATABASE_PUBLIC_URL` | yes | no | no | `clinicflow_public` (new) |
| `DATABASE_*_PASSWORD` | **no** | yes (role init/rotation only) | no | never in the app |
| `FRONTEND_ORIGINS`, cookie flags | yes | no | no | existing |

### 15.3 Role provisioning order

1. Operator creates the login roles (preferred) or grants `CREATEROLE` to the migration principal for the init job.
2. Set passwords from the secret store; never in SQL text or logs.
3. Create/repair `clinicflow_definer` (NOLOGIN, BYPASSRLS, NOINHERIT).
4. Grant `clinicflow_app` to `clinicflow_rls_runtime`.
5. Run the migration job: schema objects, functions, policies, grants, post-checks.
6. Verify the catalog baseline (§6.7) and the function matrix (§9.2).
7. Do **not** grant `clinicflow_app` to `clinicflow_public`/auth/platform.

### 15.4 Migration job

- Separate container/job, same image is fine, command `alembic upgrade head`.
- Environment: `DATABASE_MIGRATION_URL`, `DATABASE_RUNTIME_ROLE`, `DATABASE_*_PASSWORD` (for role init/rotation), never `DATABASE_URL` as the migration target.
- Runs once per release, not per replica.
- Fails the release if any post-check fails.
- Logs the revision and check results, never the DSN/password.

### 15.5 Application deploy

1. Deploy the image with `uvicorn` only (no Alembic).
2. Wait for `/ready` including the affinity probe.
3. Smoke tests:
   - `POST /auth/login` → tokens; `GET /auth/me` → user;
   - `POST /auth/refresh` → new token; old token rejected;
   - `POST /auth/reset-password` with a disposable token → `200`; sessions revoked; old refresh `401`;
   - `GET /public/clinics` → directory;
   - `GET /public/clinics/{slug}` → profile;
   - `GET /public/clinics/{slug}/availability` → slots;
   - `POST /public/clinics/{slug}/book` → confirmation only; repeat with the same key → same reference;
   - staff clinic read/write on a disposable test tenant.
4. Watch §8.9 for 30 minutes.

### 15.6 Monitoring and alerts

Use §8.9. Add one dashboard per credential/role and one for the public boundary. Alerts must not contain PII. A single `42501` on the public path is a page (it means the boundary or a grant is wrong).

### 15.7 Rollback

Follow §14.4/§14.5. In short: roll back the app image first; keep additive schema if compatible; disable public booking on any doubt; never restore a revoked grant or the old response; never switch to transaction pooling as a workaround.

### 15.8 Rotation

Follow §8.6. Rotate one credential at a time; verify the subsystem; drain old backends; re-run the negative tests for that role.

### 15.9 Incident response

Follow §8.11. Preserve logs, rotate, terminate backends, revoke sessions where relevant, and re-run the catalog baseline before restoring traffic.

### 15.10 Development and CI differences

- `docker-compose.yml` is development-only: it may keep placeholder credentials, but it must not be used as a security verification target.
- CI's `clinicflow_test` on `5432` is **not** a valid security target; Phase 1 Slice 4 adds a security job on `127.0.0.1:55432` with `clinicflow_rls_*` and distinct principals.
- No paid infrastructure is required; a single PostgreSQL instance with session pooling is sufficient.

### 15.11 Runbook acceptance

The runbook is accepted only if the owner/ops can execute §15.1–§15.9 without reading source code, and every step names the role/DSN class rather than a secret. **Status: PROPOSED / NEEDS OWNER DECISION (OD-9).**

---

## 16. Remaining owner decisions

These are **not** reopenings of O1–O9, O11, `D-Q2` or `D-Q5`. Each is an implementation-scope decision created by this remediation. Until recorded, Phase 1 must not proceed past the indicated point.

| ID | Decision | Options | Recommendation | Blocks | Status |
|---|---|---|---|---|---|
| **OD-1** | Approve a dedicated `clinicflow_public` login principal and `DATABASE_PUBLIC_URL` | (a) approve; (b) use the runtime principal with RLS-only (rejected in §3.3) | (a) | Slice 2 | **NEEDS OWNER DECISION** |
| **OD-2** | Approve F19 `begin_public_context(p_slug text)` to supersede 0.8C's clinic-id variant | (a) approve; (b) keep clinic-id variant (weaker) | (a) | Slice 1/2 | **NEEDS OWNER DECISION** |
| **OD-3** | Scope of the auth-lifecycle fix: reset only, or reset + email verification + F7/F9 race closure | (a) reset + verify + race closure; (b) reset only, record verify/race as functional gaps | (a) | Slice 2 | **NEEDS OWNER DECISION** |
| **OD-4** | Notification failure semantics in F22 | (a) same transaction (roll back booking); (b) best-effort after commit | (a) for consistency; (b) if email must never block booking | Slice 2 | **NEEDS OWNER DECISION** |
| **OD-5** | Authorize the disposable database and confirm §6.2/§6.4 | (a) authorize; (b) remain `BLOCKED` | (a) | Slice 1/3; G2 evidence | **NEEDS OWNER DECISION** |
| **OD-6** | Approve the breaking public booking response and route retention | (a) retain path, new confirmation; (b) new path and deprecate the old | (a) to avoid a second write endpoint | Slice 2 | **NEEDS OWNER DECISION** |
| **OD-7** | Abuse controls: rate-limit values, shared store, CAPTCHA | (a) in-process limits, single instance; (b) shared store; (c) add CAPTCHA | (a) for Phase 1; (b) before multi-instance | Slice 2/4 | **NEEDS OWNER DECISION** |
| **OD-8** | Deployment pooling mode and pool sizes | (a) direct; (b) session pooling; (c) transaction (unsupported) | (a) or (b); reject (c) | Slice 4 | **NEEDS OWNER DECISION** |
| **OD-9** | Approve the production credential/migration/secret-store plan and runbook | (a) approve; (b) revise | (a) | Slice 4 | **NEEDS OWNER DECISION** |

Recorded decisions that remain intact and are **not** part of OD-1–OD-9: O1–O9, O11, `D-Q2`, `D-Q5`. O10/O12 remain `PENDING` (G2-only).

---

## 17. Dependencies and sequence

### 17.1 Dependency graph

```
Owner closes OD-5 (disposable DB) ──► Slice 1 (context store)
                                          │
Owner closes OD-1/2/3/4/6 ───────────────► Slice 2 (public boundary + auth fix)
                                          │
                                          ├──► Slice 3 (negative tests + evidence)
                                          │        │
                                          │        └──► G2 evidence (U8) after U7 (O10/O12)
                                          │
Owner closes OD-7/8/9 ────────────────────┴──► Slice 4 (cutover/pooling/credentials)
```

### 17.2 Critical path

1. **OD-5** (disposable DB) blocks every DB-dependent check: baseline, migration round-trip, all DB negative tests, G2 evidence.
2. **Slice 1** must land before Slice 2 because F19/F20 and the public context depend on `request_context`.
3. **Slice 2** must land before Slice 3 can prove A–C.
4. **Slice 3** must produce evidence before G2 can move from `PARTIAL`.
5. **Slice 4** is deployment-gated by OD-7/8/9; it does not block the design verdict.
6. O10/O12 (U7) remain G2-only and do not block Phase 1 implementation, but they block G2 closure.

### 17.3 Per-slice prerequisites and exit criteria

| Slice | Prerequisites | Exit criteria |
|---|---|---|
| 1 | OD-5; Phase 1 authorization; migration review | Context tables/functions/ACLs applied; round-trip; post-checks; no policy change yet |
| 2 | Slice 1; OD-1/2/3/4/6; function review | F16–F23 + public role + restrictive policies; app switched; public booking confirmation-only |
| 3 | Slice 2; OD-5 | Every NT row executed with evidence; no `NOT RUN` on A–C rows |
| 4 | Slices 1–3; OD-7/8/9; production manifest | Session pooling/direct; credentials split; readiness affinity; runbook; rollback proven |

### 17.4 What must not be pulled forward

- Phase 2 (role-aware policies), Phase 3 (public projection rewrite / full public API), Phase 4b (registration/token issuance/HMAC), worker outbox.
- `FORCE ROW LEVEL SECURITY`.
- Replay protection for access-token `jti`.
- A new public appointment-management token.
- Any change to O1–O9/O11, `D-Q2`, `D-Q5`.

---

## 18. Final readiness recommendation

### 18.1 Acceptance check against the gate's seven prerequisites (§13.3)

| # | Gate prerequisite | Result in this document | Status |
|---|---|---|---|
| 1 | Written Slice 2 addendum selecting the public-context mechanism and proving anonymous context cannot reach the sensitive set | §3: dedicated zero-grant public principal + function surface + restrictive policies; NT-A1–A12 | **DESIGN COMPLETE**; tests `NOT RUN`; live proof `BLOCKED` |
| 2 | Written separate public booking operation + confirmation-only schema | §4, §10; F22/F23; `PublicBookingConfirmation` allowlist; NT-B1–B15 | **DESIGN COMPLETE**; tests `NOT RUN` |
| 3 | Explicit reset-path classification | §5; F16–F18; runtime `UPDATE` removed; Phase 4b classified; NT-C1–C13 | **DESIGN COMPLETE**; tests `NOT RUN` |
| 4 | Approved disposable database and credentials | §6 plan; no authorization | **BLOCKED** (OD-5) |
| 5 | Confirmed pooling mode (session/transaction only; statement prohibited) | §7: session/direct supported; transaction **not supported**; statement prohibited; readiness probe | **DESIGN COMPLETE**; mode `NEEDS OWNER DECISION` (OD-8) |
| 6 | Production credential/secret and runbook plan | §8, §15; full matrix, rotation, monitoring, incident, config changes | **DESIGN COMPLETE**; approval `NEEDS OWNER DECISION` (OD-9) |
| 7 | Re-run the gate with real evidence | Not performed | **REQUIRED NEXT** |

### 18.2 Acceptance check against this mission's criteria

| Criterion | Result |
|---|---|
| A–F resolved or explicitly external | A/B/C/E/F design-complete; D external; E mode + F approval external |
| Public context cannot access tenant-wide data | Yes, by two independent DB barriers + projection functions; proven only when NT-A runs |
| Booking confirmation-only | Yes, allowlist schema + tests |
| Reset contradiction resolved | Yes, runtime `UPDATE` removed; auth-principal functions |
| Pooling fully specified | Yes, with transaction pooling explicitly unsupported |
| Credential ownership explicit | Yes, per-role owner/DSN/grants/rotation |
| Every major threat has a negative test | Yes, T1–T20 → NT matrix |
| O1–O9/O11 intact | Yes; only implementation-scope OD-1–OD-9 added |
| Phase 1 scope unchanged | Yes; four slices, no Phase 2/3/4b |
| Documents internally consistent | Yes; status tags and cross-references verified |
| Tests actually executed | **No**; every runnable row is `NOT RUN` or `BLOCKED` |

### 18.3 External blockers (must be closed by the owner, not by more design)

1. **OD-5** — authorize the disposable database and confirm §6.2/§6.4. Without it, D, all DB tests and G2 evidence stay `BLOCKED`.
2. **OD-8** — record direct or session pooling (transaction unsupported; statement prohibited). Without it, Slice 4 cannot deploy.
3. **OD-9** — approve the production credential/migration/secret-store plan and runbook. Without it, O2 C-O2-4 / O11 P-O11-3 remain unmet.
4. **OD-1/2/3/4/6/7** — implementation-scope approvals required before Slice 2 (public principal, slug setter, auth scope, notification semantics, response change, abuse controls).

### 18.4 What is not claimed

- No test was executed; no database was contacted; no code/migration/role/grant/credential/config was changed.
- No G2 row moved from `NOT RUN`/`BLOCKED`; G2 remains **`PARTIAL`**.
- O10/O12 remain `PENDING` (G2-only). U7/U8 are not resolved.
- Phase 1 remains **unauthorized** and **not started**.
- The prior gate verdict (`NOT READY — DESIGN OR SECURITY CLARIFICATION REQUIRED`) stands until the gate is re-run with evidence and the owner acts. This document supersedes the gate **only** on the design questions, not on the verdict authority.

### 18.5 Verdict

**`READY WITH EXPLICITLY LISTED EXTERNAL BLOCKERS`**

This is a recommendation to the owner and the next gate. It is **not** an authorization. The explicitly listed external blockers are OD-5 (disposable database), OD-8 (pooling mode), OD-9 (production credential/runbook), and the implementation-scope approvals OD-1, OD-2, OD-3, OD-4, OD-6, OD-7. No Phase 1 implementation may begin until the owner records these and issues a separate explicit authorization.

**STOP.**

