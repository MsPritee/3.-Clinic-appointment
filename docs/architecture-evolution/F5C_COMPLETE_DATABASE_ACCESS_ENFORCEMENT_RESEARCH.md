# F-5C — Complete Database Access-Path Enforcement Research

**Mode: READ-ONLY ARCHITECTURE RESEARCH. No implementation, database connection, migration, test execution, benchmark, or Git mutation performed.**
**F-5 remains open. No architecture is approved. Batch 1 and all later implementation remain unauthorized.**

Labels used throughout: **CONFIRMED** (directly supported by repository source or an authoritative external source), **INFERRED** (reasoned consequence of cited facts, not stated verbatim), **UNKNOWN** (cannot be established from available evidence), **NOT MEASURED** (requires authorized runtime testing/benchmark).

**Path notation:** all repository paths below are relative to the verified git root `ROOT = C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1`. The harness-advertised CWD (`...\Projects\Samples\...\CA v1`) contains only `.pytest_cache` and is **not** the code repository.

---

## 1. Executive summary

**CONFIRMED** Authorization enforcement today is concentrated in two `after_begin` **Session**-class event listeners on `RLSSession` (`backend/app/db/session.py:265-271`, `:274-306`). No Connection, Engine, or Pool event listeners exist anywhere in the repository; an earlier broken `before_execute` listener was removed (`backend/app/db/rls.py:63`).

**CONFIRMED** The repository exposes **15 distinct access-path categories** (13 required categories plus discovered plain-`get_db` and DBAPI/probe categories) spanning **30+ concrete code sites**. Only the FastAPI ORM request dependencies establish a ledger proof plus identity GUCs (`backend/app/api/deps.py:82-166`, `:169-258`). Every raw `engine.connect()`/`engine.begin()` path, every direct DBAPI path, the CLI reset path, Alembic, health/readiness probes, the worker advisory-lock connections, and the test plain `sessionmaker` are hook-free.

**CONFIRMED** Zero paths have **proven** authorization coverage of all six F-5 invariants (A–F). The ORM paths have *partial, caller-trust-dependent* coverage: context is replayed from caller-supplied `session.info["rls_context"]` and caller-settable GUCs, so Invariant D (context integrity under arbitrary SQL) is not satisfied.

**CONFIRMED** `do_orm_execute` is ORM-only and does not fire for Core `Connection.execute()` or flush-generated SQL; `before_cursor_execute` is the only SQLAlchemy-level choke point that covers Core + ORM + flush, but code holding `Connection.connection.driver_connection` can issue raw DBAPI SQL outside the event system. PgBouncer transaction pooling breaks session state by design (`server_reset_query` not used; each transaction may land on a different backend).

**CONFIRMED** PostgreSQL core provides no SQL-observable, transaction-bound, tamper-proof authorization state: GUCs are caller-settable, `pgcrypto` is HMAC-only with "No support for signing", and no core/contrib extension exposes verified authorization state (F-5B §§4-7).

**INFERRED** No candidate — Session enforcement, Connection/Pool enforcement, database-side RLS, or trusted broker — is proven to satisfy all of A–F alone. The strongest conceptual boundary is a **hybrid**: trusted broker with per-principal DB identity + restricted DB roles/SECURITY DEFINER verification + application-side lifecycle hooks + F-5A external generation freshness. It is unproven, provider-dependent, and high-cost.

**CONFIRMED** Verdict: **NEEDS MORE RESEARCH — NOT READY FOR OWNER DESIGN ACCEPTANCE.** Do not declare F-5 solved; do not proceed to implementation.

---

## 2. Repository state and Git status

- **CONFIRMED** Root: `ROOT` as defined above. Branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`.
- **CONFIRMED** `git status --short`: 167 entries — 60 modified tracked, 107 untracked. `git diff --cached --name-only` empty (no staged changes). These were preserved unchanged.
- **CONFIRMED** Alembic head `b5c100000001` (`backend/alembic/versions/b5c100000001_b5_trusted_clinic_staff_identity.py:24-25`; no later migration uses it as `down_revision`).
- **CONFIRMED** Prior F-5 research present in `docs/architecture-evolution/`: `F5U_PHASE1_AUTH_DB_INVESTIGATION.md`, `F5_PHASE2_XID8_DESIGN_INVESTIGATION.md`, `F5_PHASE3_RECOVERY_AND_CONTEXT_ARCHITECTURE_RESEARCH.md`, `F5A_EXTERNAL_GENERATION_AUTHORITY_RECOVERY_BARRIER_RESEARCH.md`, `F5B_READ_ONLY_TRANSACTION_AUTHORIZATION_RESEARCH.md`, plus A2.2 Group 2 design/assessment documents. All conclude NEEDS MORE RESEARCH / NOT READY; none accepts a candidate.

**CONFIRMED** No files were created, modified, deleted, staged, or committed during this research other than the single report at the requested path.

---

## 3. F-5 security invariants

All six invariants are preserved unmodified:

- **A — Transaction binding:** authorization for one transaction must never be accepted by another.
- **B — Database incarnation binding:** authorization from one backend/database incarnation must never be accepted by another (PID reuse, PostgreSQL restart, PITR, physical restore, logical restore, clone, replica promotion, failover, emergency XID reset/recovery).
- **C — Tenant isolation:** a user authorized for clinic A must never reach clinic B through arbitrary SQL, raw connections, ORM, workers, CLI, or any other path.
- **D — Context integrity:** an attacker executing arbitrary SQL as `clinicflow_app` must not forge user/clinic identity, role, transaction authorization, or generation context.
- **E — Lifecycle isolation:** no context leak across transactions, savepoints, connections, pool reuse, sessions, requests, worker jobs, or processes.
- **F — Revocation:** membership/permission revocation must have explicitly defined, verified semantics; immediate revocation is not assumed.

Practical uniqueness/probabilistic collision resistance is not accepted as a substitute for a strict guarantee. F-5A's generation authority and F-5B's read-only candidates remain **research inputs, not approved architecture**.

---

## 4. Current database architecture

**Engines/factories (CONFIRMED):** four application engines, all SQLAlchemy 2.0 (`backend/pyproject.toml:10` → `sqlalchemy>=2.0.36,<2.2.0`):

| Engine | Definition | Role / DSN | Pool |
|---|---|---|---|
| Runtime | `backend/app/db/session.py:14-25`, factory `:309-315` | `settings.database_url` (default `clinicflow`, `core/config.py:44`) | size 10 / overflow 20, `pool_pre_ping`, READ COMMITTED, `hide_parameters=True` |
| Platform | `:325-392` | `DATABASE_PLATFORM_URL` (`config.py:50-53`) | 5 / 10 |
| Auth | `:402-475` | `DATABASE_AUTH_URL` (`config.py:54-58`) | 2 / 3 |
| Auth-worker | `:485-556` | `DATABASE_AUTH_WORKER_URL` (`config.py:59-64`) | 2 / 3 |
| Migration/admin | `backend/alembic/env.py:14-16,41-45` | `DATABASE_MIGRATION_URL` | `NullPool` |

All four app factories use `class_=RLSSession` (`:309-315, :359-365, :436-442, :521-527`). `config.py:71-75,125-148` allows only `session` pooling mode; transaction/statement/unknown rejected; production rejects an empty mode.

**Authorization hooks (CONFIRMED):** two `after_begin` Session events — `_replay_rls_context` (`:265-271`) replays `app.current_user_id`/`app.current_clinic_id` GUCs via `set_config(...,true)` from `session.info["rls_context"]` with no nested-transaction check; `_reestablish_trusted_context` (`:274-306`) skips nested transactions (`:285-286`), mints a fresh nonce (`:290`), calls `app.begin_request_context` (`:291-294`), records cleanup identity (`:297`), optionally `app.begin_clinic_context` (`:300-303`), and tracks backend PID (`:305-306`). Cleanup uses an **independent AUTOCOMMIT Connection** (`:210-218`).

**Ledger/schema (CONFIRMED):** `app_private.request_context` (`f0a7c3b91e46:52-78`), keyed by `(backend_pid, backend_start, nonce)` with `kind IN ('user','clinic','public')`, expiry checks/index, RLS, definer-owned, REVOKE ALL from app roles. Trusted getters `trusted_user_id`/`trusted_clinic_id`/`trusted_context_kind` (`:252-321`) validate PID + postmaster-start + expiry. Overrides in `a20000000001:43-315` (bounded TTL `LEAST(session, context, now()+5min)` at `:132-136`; active membership check in `begin_clinic_context` at `:212-219`). `f0a7c3b91e4b:81-87` re-owns ledger tables and pins `search_path = pg_catalog, public`. No `xid8`/generation column; identity is `(backend_pid, pg_postmaster_start_time())`, TTL-bounded.

**Policies/grants (CONFIRMED):** ~26 base RLS policies remain caller-GUC-driven (`ec102d445fbc:168-560`; `b4e7c2a91d38:79-146`; `c2e8b47f1a63:50-94`; `f0a7c3b91e4c:55-76,173,192-194`). Only four use trusted getters (`a22g10000001:49-94`). **No `FORCE ROW LEVEL SECURITY` anywhere** (`f0a7c3b91e4c:58` is explicit `NO FORCE`); superusers/`BYPASSRLS` still bypass. Runtime role inherits broad CRUD (`ec102d445fbc:93-106`); `clinicflow_app` is NOLOGIN at the DB layer (`a6fc060e752a:58`) but is the effective app role. Anomaly: `is_active_clinic_admin(uuid)` has no `OWNER TO clinicflow_definer` (`b4e7c2a91d38:47-71`; ownership preserved as migration/admin role per `a21a00000001:28-29`).

**FastAPI compromise (CONFIRMED from F-5U):** FastAPI self-signs HS256 JWTs with in-process `settings.secret_key` (`backend/app/core/security.py:7,42-83`); no external IdP/JWKS/issuer/audience. A compromised FastAPI process can mint tokens and use auth-DB credentials.

---

## 5. Complete access-path inventory

**CONFIRMED** — Built from source only; no runtime/grant state assumed. 15 categories, 30+ concrete sites.

| Access path | Current implementation | Session or Connection | Can bypass standard dependency? | Authorization coverage | Evidence |
|---|---|---|---|---|---|
| FastAPI ORM request | `get_request_db`/`get_db_with_rls_context` alias; `get_clinic_context_with_rls`; `require_roles` | Session (`RLSSession`) | No — these restore context | Partial: ledger proof + user GUC (`deps.py:130-137`), clinic GUC + ledger clinic (`:203-207`, `tenancy.py:147-218`) | `backend/app/api/deps.py:82-166,283-320` |
| Raw SQLAlchemy Session | `db.execute(text(...))` for definer calls and advisory locks across services/routes | Session | Partly — depends on calling dependency | Varies: ledger-backed when on request Session; none on auth/public/anonymous Sessions | `services/auth.py:83-508`; `tenancy.py:84,103-106,203-206`; `booking.py:265-272`; `api/v1/platform.py:30-78`; `api/v1/public.py:105` |
| Raw engine Connection | ledger cleanup AUTOCOMMIT, worker advisory locks, CLI reset, health probes, Alembic, probe scripts | Connection | **Yes** | None (hooks never fire) | `session.py:210-216`; `worker.py:67-71,97-101`; `cli.py:71-73`; `health.py:243-273`; `alembic/env.py:46`; `test_db_connection.py:4` |
| Direct DBAPI access | `psycopg.connect` in probe/test/setup | DBAPI | **Yes** | None | `_probe_n7o.py:1-14`; `tests/conftest.py:283-291`; `setup.sh:115-147` |
| Background worker | `run_once` advisory lock + `SessionLocal()`; tenant tick fails closed; auth tick via auth-worker Session | Connection + Session | **Yes** (lock connection) | Tenant tick fails closed (`worker.py:36-48,53`) before protected work; auth tick has no tenant context by design | `worker.py:59-111,119-136` |
| Scheduled task | **None** — only `time.sleep` loop; no APScheduler/Celery/cron; no worker service in Compose | n/a | n/a | n/a | `worker.py:119-136`; `docker-compose.yml:1-34`; `.github/workflows/ci.yml:1-146` |
| CLI command | `seed --reset`: ORM seed + raw `engine.begin()` TRUNCATE of 26 tables | Connection + Session | **Yes** | None | `cli.py:41-73,923-950` |
| Authentication flow | multiple auth Sessions + definer calls + commits; runtime Session for protected reads | Session (auth/runtime) | Partly | Auth definer grants are DB-side (runtime UNKNOWN); protected reads after `establish_response_context` | `services/auth.py:59-543`; `api/v1/auth.py:56-186` |
| Health probe | plain `get_db` Session + raw connections + catalog reads + `db.commit()` at `health.py:86` | Session + Connection | **Yes** | None (read-only diagnostic intent; no authorization) | `health.py:58-120,134-321,324-335` |
| Readiness probe | `/ready` assembles probes, 503 on any non-ok; `_probe_public`/`_probe_ledger` are stubs | Session | **Yes** | None; fail-closed as traffic signal only | `health.py:293-310,338-382` |
| Migration process | Alembic `NullPool` raw Connection; runs on container start and in CI | Connection | **Yes** | Migration/admin role (BYPASSRLS definer) | `alembic/env.py:14-53`; `Dockerfile:15`; `.github/workflows/ci.yml:53-76` |
| Test fixture | autouse DB recreate/migrate/seed; plain admin `sessionmaker` (no hooks); runtime fixtures set no context; `establish_trusted_context` sets ledger proof | Session + DBAPI | **Yes** | Only `establish_trusted_context` (`conftest.py:544-609`) sets proof; admin sessionmaker has no hooks | `tests/conftest.py:256-306,373-421,544-609` |
| Maintenance operation | `cli seed --reset` TRUNCATE; test DB drop/create; role/DDL via `op.execute`; `setup.sh` psql | Connection/DBAPI | **Yes** | None | `cli.py:41-73`; `setup.sh:109-147`; migrations e.g. `d3a7f1c9b205:286-320` |
| Plain `get_db` consumer *(discovered)* | `/health/*`, `/auth/register`, `/auth/reset-password`, `/auth/verify-email`, dead idempotency decorator | Session (`RLSSession`) | **Yes** | No GUC/ledger at entry | `session.py:590-601`; `health.py:59,325,339`; `auth.py:58,155,161` |
| Async DB access | **None** — only async HTTP middleware with no DB I/O | n/a | n/a | n/a | `main.py:65-103`; `core/rls_middleware.py:39-54` (unregistered) |

**UNKNOWN (cannot be established from source):** deployed grants/roles in any target database; whether migrations are applied; whether definer functions enforce proof as designed at runtime; whether `clinicflow_public` credential exists outside tests; whether raw bypass paths are reachable in the production topology (CLI/worker deployment).

**CONFIRMED** No `READ ONLY` transaction exists in application code (only test name `tests/test_ir09_readiness.py:480`; operator procedures in `docs/testing/CLINICFLOW_MANUAL_TESTING_HANDBOOK.md:1427-1520,4522`). **CONFIRMED** No `LISTEN/NOTIFY`, no `do_orm_execute` listener, no `PoolEvents`/`ConnectionEvents` listeners (only the two `after_begin` Session listeners; `core/rls_middleware.py` never registered in `main.py:41-63`).

---

## 6. Session enforcement analysis (Candidate A)

Authoritative source: SQLAlchemy 2.0.58 docs (`https://docs.sqlalchemy.org/en/20/orm/events.html`, `.../orm/session_events.html`; generated 19 Nov 2026).

**CONFIRMED** Event semantics:
- `after_begin` fires "after a transaction is begun on a connection"; it is **per-connection**, not per-SessionTransaction — a Session with multiple connections emits it per connection. SQL must be emitted via the supplied `Connection`, not the Session.
- `before_commit` fires before commit, **not per flush** (the Session may emit SQL many times per transaction).
- `after_commit` fires after commit; the Session "is not in an active transaction... and therefore can not emit SQL" — only `before_commit` can emit SQL for every transaction.
- `after_rollback` fires only when a real DBAPI rollback occurs; `after_soft_rollback` fires for all rollbacks including savepoint/soft rollbacks (with `Session.is_active` check).
- `after_transaction_create/end` fire for each `SessionTransaction`, including nested/savepoints, matched pairs; `SessionTransaction.parent is None` indicates outermost, `.nested` indicates SAVEPOINT.
- `do_orm_execute` is **ORM-only**: it does **not** trigger for Core `Connection.execute()` or Engine-originated statements, nor for flush-internal SQL.

Answers to mission questions (labels):
1. Every transaction identified before first protected query? **CONFIRMED no** — `after_begin` fires only when a connection begins a transaction; with autobegin the first SQL may already be in flight relative to hook setup, and raw paths never touch the Session.
2. Authorization initialized before application SQL? **INFERRED only for request Sessions that pass through `get_request_db`** — and even there it is replay of caller-held state, not independent verification.
3. Application bypass the custom Session? **CONFIRMED yes** — plain `sessionmaker` in tests (`conftest.py:263-268`), and any code constructing a plain Session.
4. Raw SQL bypass ORM hooks? **CONFIRMED yes** — `do_orm_execute` does not fire for `text()` Core executes; raw `db.execute(text(...))` is not intercepted by ORM-only events.
5. Multiple sessions share one request safely? **UNKNOWN / INFERRED risk** — auth+platform+runtime Sessions coexist (`services/auth.py:279-337`, `deps.py:169-258`); each has independent context; no cross-session atomicity guarantee.
6. Survive mid-request commit without leakage? **INFERRED no** — after commit a new transaction triggers `after_begin` replay from stale `session.info["rls_context"]`; cleanup is deferred to dependency teardown on an independent connection.
7. After rollback? **INFERRED** context in `session.info` persists; GUCs are transaction-local (`set_config(...,true)`) and vanish, but replay re-applies them on the next `after_begin`.
8. After nested transaction rollback? **CONFIRMED** `_reestablish_trusted_context` explicitly skips nested transactions (`session.py:285-286`); `after_begin` has no nested check (`:265-271`).
9. Transaction created without expected hooks? **CONFIRMED yes** — every raw Connection/DBAPI path; plain Session.
10. Arbitrary SQL invalidate/forge context? **CONFIRMED yes** — GUCs are caller-settable (SQLAlchemy-side `set_config` is not privileged); `clinicflow_app` can set `app.current_*` and call granted definer functions (F-5U/F-5B).

**Conclusion (CONFIRMED):** ORM event coverage is not database-level enforcement. Session enforcement cannot establish authorization for every protected transaction; it only initializes/replays session state on the paths that use `RLSSession`.

---

## 7. Connection and Pool enforcement analysis (Candidate B)

Authoritative sources: SQLAlchemy 2.0.58 `https://docs.sqlalchemy.org/en/20/core/events.html`, `.../core/pooling.html`, `.../core/connections.html`, `.../faq/connections.html`; PgBouncer 1.26.1 `https://www.pgbouncer.org/config.html`, `.../features.html`, `.../usage.html`.

**CONFIRMED** Framework facts:
- `ConnectionEvents.before_cursor_execute` / `before_execute` are the documented hooks "to intercept **all** SQL executions regardless of whether the Core or ORM APIs are in use"; `before_cursor_execute` sees the exact SQL string sent to the DBAPI cursor and, with `retval=True`, can rewrite/deny.
- `ConnectionEvents.commit/rollback` do **not** intercept pool auto-commit/rollback on checkin (`reset_on_return`); `PoolEvents.reset` is needed for those.
- `engine_connect` wraps a DBAPI connection; there can be multiple `PoolEvents.checkout()` within one `Connection` if invalidated. Listeners added after a `Connection` is instantiated "usually will not be available on that Connection instance."
- `PoolEvents.checkout` fires on connection retrieval (once per checkout, not per transaction — the per-transaction reading is **INFERRED** from autobegin); `checkin` on return; `reset` on DBAPI rollback before return; `invalidate` on disconnect/invalidation; `first_connect` once.
- `pool_pre_ping` emits a test statement at checkout and recycles dead connections, but "does not accommodate for connections dropped in the middle of transactions".
- `reset_on_return` calls DBAPI `rollback()` on return to clear transactional state; PostgreSQL dialect additionally issues `DISCARD/RESET/DEALLOCATE/UNLISTEN` as configured.
- Raw driver access: `Connection.connection.driver_connection` (or `.dbapi_connection`) reaches the real driver connection; "if these operations are performed on the DBAPI connection directly, the owning Connection will not be aware of these changes in state." No authoritative doc states raw-DBAPI bypass is detectable via SQLAlchemy events (**UNKNOWN**).

Answers:
1. Every protected SQL through an enforceable boundary? **INFERRED no** — only SQL traversing SQLAlchemy's execution path; raw driver calls are outside.
2. Raw SQL bypass? **CONFIRMED yes for ORM hooks; no for `before_cursor_execute` within SQLAlchemy** — but raw DBAPI bypasses even that.
3. Application obtain DBAPI connection? **CONFIRMED yes** via `driver_connection`.
4. Direct driver bypass events? **INFERRED yes** (no contrary documented guarantee).
5. Pooled connection retain stale authorization? **INFERRED yes** if state is session-GUC-based and reset is misconfigured; `reset_on_return` rollback clears transaction-local GUCs but session-level GUCs require `DISCARD ALL`/`RESET`.
6. Failed reset return unsafe connection? **UNKNOWN** — no source-level evidence; requires runtime verification.
7. Multiple engines? **CONFIRMED** four engines; a listener must be installed on each (registration-timing caveat applies).
8. Multiple database URLs? **CONFIRMED** distinct DSNs per engine (`config.py:44-70`).
9. Workers/CLI? **CONFIRMED** those paths use raw `engine.connect()`/`engine.begin()`; a Connection-level listener on the Engine *would* see them (unlike Session hooks), but the current repo has none.
10. Transaction pooling? **CONFIRMED no durable session state** — PgBouncer transaction mode releases the server after each transaction and does not use `server_reset_query`; "each transaction ends up in a different connection and thus gets a different session state."

**Connection-level vs transaction binding (CONFIRMED):** a `before_cursor_execute` gate can authorize each statement within SQLAlchemy, but it is a Python-side choke point, not a DB-enforced boundary. It **cannot guarantee exact transaction binding** via session state under transaction pooling, and cannot see raw DBAPI traffic. **INFERRED** it can initialize/validate state but not provide a database-grade transaction-bound guarantee.

---

## 8. Database-side enforcement analysis (Candidate C)

Authoritative sources: PG 17 `https://www.postgresql.org/docs/17/ddl-rowsecurity.html`, `sql-createpolicy.html`, `sql-createfunction.html`, `runtime-config-custom.html`, `sql-set.html`, `functions-admin.html`, `sql-set-transaction.html`, `functions-info.html`; primary source `xid8funcs.c`, `utility.c`.

**CONFIRMED** PostgreSQL facts (from F-5B and independent verification):
- Custom GUCs are two-part placeholders; **any user can set session-local values**; `set_config(...,true)` is transaction-local. Not a trust boundary.
- RLS policy expressions are SQL run with the querying user's privileges; can call `current_setting()`; `FORCE RLS` still bypassed by superusers/`BYPASSRLS`; **no built-in transaction-bound authorization context** (UNKNOWN as absence).
- `SECURITY DEFINER` switches effective user only, not transaction; requires pinned `search_path` (with `pg_temp` last), `REVOKE PUBLIC`, selective GRANT; `STABLE` is snapshot-scoped.
- `pg_current_xact_id_if_assigned()` reads the top-level XID without writing; `pg_current_xact_id()` can assign an XID even in READ ONLY on a primary; `READ ONLY` is a high-level SQL restriction only ("does not prevent all writes to disk").
- `pgcrypto` has `digest`/`hmac` but "No support for signing"; no asymmetric signature verifier.

Repository-specific answers:
1. Can `clinicflow_app` directly modify identity context? **CONFIRMED yes** — GUCs are caller-settable; no FORCE RLS.
2. Access tenant tables without verification function? **CONFIRMED yes** — GUC-driven policies rely on caller-set GUCs; only 4 policies use trusted getters.
3. Bypass authorization via a different query path? **CONFIRMED yes** — any raw path with the runtime role inherits broad CRUD and sets its own GUCs.
4. Policies verify context for every statement? **INFERRED** only for the 4 trusted-getter policies; the rest verify nothing beyond caller-supplied GUC equality.
5. Policies distinguish valid transaction from replay? **CONFIRMED no** — identity key is `(backend_pid, postmaster_start, nonce)` with TTL; no XID/generation column; a replay within TTL/live backend is not distinguishable by policy alone.
6. Protected context cleared reliably? **INFERRED** transaction-local GUCs cleared at transaction end; ledger rows persist until TTL/cleanup via independent AUTOCOMMIT connection (`session.py:210-216`).
7. DB checks survive transaction rollback? **INFERRED** definer reads are consistent with the transaction snapshot; ledger inserts roll back with the transaction.
8. Restored DB accept stale authorization? **INFERRED yes from DB alone** — DB-internal state rolls back with restore; F-5A external generation authority is required to reject (F-5A §§4-9).

**Minimum privileges for a secure design (INFERRED):** runtime role should have no direct DML on tenant tables; access only via narrowly scoped SECURITY DEFINER functions with pinned search_path, PUBLIC revoked, selective EXECUTE, argument re-derivation from protected state, and side-effect-free/STABLE semantics; `FORCE ROW LEVEL SECURITY` as defense-in-depth (still not effective against superuser/BYPASSRLS). Current repo does not meet this (broad CRUD at `ec102d445fbc:93-106`; `is_active_clinic_admin` ownership anomaly).

---

## 9. Trusted broker analysis (Candidate D)

Authoritative sources: PgBouncer `https://www.pgbouncer.org/config.html` (own user DB, `auth_query` loads password hashes, cert/LDAP/PAM auth); AWS RDS Proxy `https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy-connecting.html`; Cloud SQL IAM DB auth `https://docs.cloud.google.com/sql/docs/postgres/iam-authentication`; Azure Entra `https://learn.microsoft.com/en-us/azure/postgresql/security/security-entra-concepts`.

**CONFIRMED** Cloud SQL grants DB privileges to individual IAM principals and creates a DB account per principal; Azure maps tokens to DB roles by unique user ID. These are connection-time authenticated identities — a genuine independent boundary. PgBouncer `auth_query` and RDS Proxy primarily handle DB-role credentials, not end-user membership (INFERRED limitation).

Answers:
1. FastAPI connect directly to PostgreSQL? **CONFIRMED yes today** (own engine/credentials). A broker would have to revoke those credentials from FastAPI — not present in repo.
2. Workers connect directly? **CONFIRMED yes** (`worker.py:67-71,97-101`).
3. CLI bypass broker? **CONFIRMED yes** (`cli.py:71-73`).
4. Credentials owner? **CONFIRMED** today split across settings (`config.py:44-70`); no broker custody.
5. Independent principal verification? **CONFIRMED** today none — FastAPI self-signs JWTs (F-5U).
6. Clinic membership checked? **CONFIRMED** in app (`tenancy.py:150-158`) and DB definer helpers (`a20000000001:212-219`; `b5c100000001:60-94`), not by an independent broker.
7. Transaction identity bound? **INFERRED** only via ledger `(pid, start, nonce)`; no broker binding.
8. Generation freshness checked? **CONFIRMED no** — no DB-visible restore event; F-5A is a research candidate.
9. Stale broker instances fenced? **UNKNOWN / none** — no fencing mechanism in repo.
10. Prevent cross-clinic SQL? **CONFIRMED no** — arbitrary SQL under `clinicflow_app` with GUCs can cross policies.
11. Broker unavailable? **INFERRED** fail-closed must be designed; no current behavior.
12. Broker compromised? **INFERRED** containment depends on per-principal roles/network isolation; not established.

**CONFIRMED** A broker eliminates caller-controlled GUC trust **only if** it owns all connections, independently authenticates principals, and issues per-principal DB identities so that `clinicflow_app`-style shared-role arbitrary SQL is impossible. A proxy that merely forwards FastAPI identity claims is **not** a security boundary (F-5U/F-5B). **INFERRED** broker necessity is strong but not *proven*; a sufficiently hardened DB-side design with per-principal roles could theoretically substitute, but none is demonstrated here.

---

## 10. Hybrid architecture analysis (Candidate E)

| Hybrid | Identity established by | Membership authorized by | Transaction binding | Generation freshness | Raw SQL prevention | Revocation | Credential owner | Cleanup |
|---|---|---|---|---|---|---|---|---|
| Session + Connection | App GUCs / session.info | App + definer helpers | Ledger `(pid,start,nonce)` | None | No (DBAPI bypass) | App resolution | App | Session teardown |
| Connection + RLS | App GUCs | RLS policies | GUC only | None | No | Statement-granular | App | Pool reset |
| Broker + restricted roles | Broker (per-principal DB identity) | Broker + DB definer | Broker session + ledger | F-5A authority | Yes if FastAPI has no direct creds | Broker live check | Broker | Broker + pool |
| Broker + SECURITY DEFINER | Broker | Definer verified | Ledger + broker | F-5A authority | Yes | Definer live check | Broker | Definer + cleanup |
| Broker + F-5A + per-principal identity | Independent authority | Authority + DB | External + DB | F-5A external | Yes | Authority-bound | Authority | Broker |

**Circular trust dependencies (INFERRED):** broker needs identity from an authority; authority freshness needs a trusted clock/registry; DB generation verification needs a replica of external generation state that itself must be protected from arbitrary SQL; application lifecycle hooks depend on the same GUCs they are meant to verify. Multiple weak checks do not compose into a strong boundary. The strongest combination — broker + restricted roles + SECURITY DEFINER + F-5A + per-principal DB identity — is **UNPROVEN**, provider-dependent, and incurs new infrastructure. **No hybrid is accepted.**

---

## 11. Transaction lifecycle analysis

**CONFIRMED** Repo uses autobegin, after_begin Session hooks, `db.begin()` (`session.py:675`, legacy unused), savepoints (`services/notifications.py:273,439`; `services/availability_ops.py:291,323`), multiple sessions per request, and raw engine paths. READ COMMITTED by default; no READ ONLY usage. No async DB access.

| State | When authorization established/checked | Vulnerability window (INFERRED) |
|---|---|---|
| READ COMMITTED | GUC replay at `after_begin`; policy per statement | First statement on raw path; after commit before new `after_begin` |
| REPEATABLE READ / SERIALIZABLE | Snapshot at first statement | GUC may be replayed after snapshot; membership checks use query snapshot (PG docs race) |
| READ ONLY / DEFERRABLE | No current usage | n/a today; F-5B candidates unproven |
| autobegin | Hook fires when connection begins transaction | Any SQL emitted before hook completes; `after_begin` cannot emit via Session |
| Commit → new transaction | Replay from `session.info` on next `after_begin` | Stale `rls_context` reused across transactions |
| Rollback | GUCs transaction-local vanish; info persists | Next transaction replays stale context |
| Savepoint rollback | Nested `after_begin` hooks skipped (`session.py:285-286`) | Context from outer tx retained across savepoint boundary |
| Pool checkout/checkin | No pool hooks; only Session hooks | Raw connection has no context at all |
| Worker connection reuse | Advisory-lock connection hook-free | No context; tenant tick fails closed |

**CONFIRMED** No mechanism guarantees authorization before every protected query across all paths; time windows exist for raw Connection/DBAPI paths and any path where context is established after the first query.

---

## 12. Pooling and deployment compatibility

**CONFIRMED** SQLAlchemy QueuePool (default) used with size/overflow/pre-ping; Alembic uses `NullPool` (`alembic/env.py:41-45`); no StaticPool. Repo config permits only `session` pooling (`config.py:125-148`).

**CONFIRMED** PgBouncer modes (1.26.1): session = server released on disconnect (all features); transaction = released after transaction; statement = released after query. Transaction mode is incompatible with `SET/RESET`, LISTEN, WITH HOLD cursors, PREPARE/DEALLOCATE, session-level advisory locks, LOAD; `server_reset_query` (default `DISCARD ALL`) is **not used** in transaction mode; each transaction may get a different backend. `track_extra_parameters` caveat: untracked `SET` values leak to other clients sharing a server connection unless `server_reset_query_always`. SQLAlchemy asyncpg + PgBouncer requires `NullPool` + DISCARD and dynamic prepared-statement names (`https://docs.sqlalchemy.org/en/20/dialects/postgresql.html`). No asyncpg in repo (INFERRED not applicable today).

**CONFIRMED** PID changes on backend reuse/restart/pool rotation invalidate the current ledger identity key `(backend_pid, pg_postmaster_start_time())`; `_reestablish_trusted_context` tracks backend PID (`session.py:305-306`) but there is no external generation binding (F-5A). Deployment: multiple processes/workers/replicas and horizontal scaling are **UNKNOWN** from source; production provider and pooling mode **UNKNOWN**.

**INFERRED** Session-based authorization state is not durable under transaction pooling; enforcement must be per-statement and/or database-side (roles/RLS/definer), which cannot alone solve transaction binding (§§7-8).

---

## 13. F-5A integration

**CONFIRMED** F-5A established: no core PG field identifies a database incarnation; TUF-style signed monotonic generation + append-only registry/witnesses + fencing + startup barrier is strongest but unproven; no authority/runbook/barrier in repo; `/ready` is a traffic signal, not a security barrier. A signed generation number **without trusted freshness verification is insufficient** — a restored database can still verify an old token.

Per architecture (INFERRED):
1. Verify generation freshness at resource boundary — only hybrid with F-5A external authority can; not proven.
2. Reject stale application instances — requires authority re-attestation; absent.
3. Reject stale broker instances — requires fencing; absent.
4. Reject capabilities from earlier generations — requires trusted freshness check; absent.
5. Prevent context reuse — ledger TTL helps within a live incarnation; restore defeats it.
6. Preserve authorization across valid transactions — ledger + hooks do today, at the cost of caller trust.
7. Enforce membership revocation — definer live checks with bounded delay (F-5B §12).
8. Fail closed during coordinator outage — must be designed; absent.
9. Recover safely after PITR/restore/clone/failover — unproven; requires external generation advance.

---

## 14. F-5B integration

**CONFIRMED** F-5B established: no SQL-visible transaction-bound tamper-proof authorization primitive; `pgcrypto` HMAC-only/no signature verification; PG 18+ OAuth validators are a connection-time framework, not a SQL verifier; offline signed tokens have no central revocation; exact transaction binding unproven; strongest partial = hardened SECURITY DEFINER verification + trusted broker + F-5A freshness.

- Session/Connection enforcement cannot consume F-5B read-only capabilities in a way that proves transaction binding — the capability would be a bearer value replayable through GUCs (F-5B §6).
- Database-side SECURITY DEFINER verification is the only in-DB component that can consult F-5B-protected state without a write, but it verifies *previously established* context, not binding created from nothing (F-5B §8).
- Broker with per-principal DB identity is the only candidate that could bind a capability to an authenticated connection, but sender-constrained tokens (RFC 8705/9449) are not supported by core PG (bearer-only) and provider support is UNKNOWN (F-5B §6).
- No architecture here currently integrates read-only transaction authorization; there are no READ ONLY transactions to authorize.

---

## 15. Threat model

| Threat | Analysis / status |
|---|---|
| Arbitrary SQL as `clinicflow_app` | **CONFIRMED** can set GUCs, call granted definers, and read tenant tables via broad CRUD — defeats current context integrity (D) |
| Set/overwrite custom GUCs | **CONFIRMED** any SQL role can set two-part placeholders |
| Call every granted function with forged args | **INFERRED** definer helpers exist; argument validation inconsistent (`is_active_clinic_admin` clinic arg from caller GUC) |
| Bypass FastAPI dependencies | **CONFIRMED** via raw Connection/DBAPI/CLI/worker paths |
| Access raw SQLAlchemy Connection | **CONFIRMED** via `engine.connect()`/`begin()` and `driver_connection` |
| Pooled connection reuse | **INFERRED** session-GUC state can persist across reuse; no pool hooks |
| Worker/CLI DB access | **CONFIRMED** hook-free paths exist |
| Replay observed authorization values | **INFERRED** ledger `(pid,start,nonce)` replayable within TTL/live backend; no XID/generation binding |
| Rollback/savepoint/transaction boundaries | **CONFIRMED** hooks skip nested transactions; GUCs transaction-local; info persists |
| Full FastAPI compromise | **CONFIRMED** defeats current design — app self-signs JWTs and holds DB credentials; only an independent broker boundary (D) could limit it (INFERRED, unproven) |
| PostgreSQL superuser compromise | **CONFIRMED** residual trust assumption — superusers/BYPASSRLS bypass RLS and all definer guards; out of scope for any in-DB mechanism |

---

## 16. Comparison table (required)

| Property | Session enforcement | Connection/Pool enforcement | Database-side enforcement | Trusted broker | Hybrid |
|---|---|---|---|---|---|
| Covers ORM | Partial (RLSSession only) — CONFIRMED | Yes (`before_cursor_execute`) — INFERRED | Yes via RLS/definer — CONFIRMED | Yes if owns connections — INFERRED | Yes — INFERRED |
| Covers raw SQL | No (`do_orm_execute` ORM-only) — CONFIRMED | Yes within SQLAlchemy — CONFIRMED; no for raw DBAPI | Yes — CONFIRMED | Yes — INFERRED | Conditional — INFERRED |
| Covers direct DBAPI | No — CONFIRMED | No — INFERRED | Yes — CONFIRMED | Yes if no direct creds — INFERRED | Conditional — INFERRED |
| Covers workers | No (Session hooks) — CONFIRMED | Partial (Engine-level) — INFERRED | Yes — CONFIRMED | Yes if owns connections — INFERRED | Conditional — INFERRED |
| Covers CLI | No — CONFIRMED | Partial — INFERRED | Yes — CONFIRMED | Yes if owns connections — INFERRED | Conditional — INFERRED |
| Transaction binding | No — CONFIRMED | No (state-based) — INFERRED | No (no SQL primitive) — CONFIRMED | Per-connection only — INFERRED | UNKNOWN / unproven |
| GUC forgery resistance | None — CONFIRMED | None — CONFIRMED | Partial (definer) — CONFIRMED | High if creds removed — INFERRED | Conditional — INFERRED |
| Replay resistance | Low — INFERRED | Low — INFERRED | Low without write/generation — INFERRED | Medium/high — INFERRED | UNKNOWN |
| Connection reuse safety | Poor — INFERRED | Depends on reset — UNKNOWN | Good (DB-side) — INFERRED | Good — INFERRED | Conditional — INFERRED |
| Transaction pooling | Incompatible — CONFIRMED | State unreliable — CONFIRMED | Compatible (per-stmt) — INFERRED | Compatible — INFERRED | UNKNOWN |
| Live revocation | App-resolution only — CONFIRMED | Same as Session — INFERRED | Definer live check, bounded — CONFIRMED | Broker live check — INFERRED | Conditional — INFERRED |
| Generation freshness | None — CONFIRMED | None — CONFIRMED | DB-internal rolls back — CONFIRMED | Needs F-5A — INFERRED | Via F-5A — INFERRED |
| FastAPI compromise resistance | None — CONFIRMED | None — CONFIRMED | Limited (shared role) — INFERRED | High if independent — INFERRED | Conditional — INFERRED |
| Operational complexity | Low (already present) | Medium | Medium/high | Very high (new infra) | Very high |

---

## 17. Adversarial failure matrix (required)

| Attack or failure | Expected behavior | Can tenant access be bypassed? | Required safeguard |
|---|---|---|---|
| ORM request | Context verified before first protected query | **Yes today** (caller GUC replay) | Independent identity + definer verification |
| Raw SQL execution | Intercepted and authorized | **Yes today** (`do_orm_execute` ORM-only) | `before_cursor_execute` gate + DB-side RLS |
| Direct engine Connection | Hooks fire or DB denies | **Yes today** (no hooks) | Connection-level hooks + DB-side enforcement |
| Direct DBAPI access | Denied or DB-enforced | **Yes today** (outside events) | Remove direct creds; DB-side roles/RLS |
| Forged GUC | Ignored by verification | **Yes today** | Definer re-derive identity; FORCE RLS (limited) |
| Forged function arguments | Rejected/validated | **Yes for some helpers** | Argument validation from protected state |
| Session reused | Context cleared/re-established | INFERRED yes | Lifecycle hooks + nonce rotation |
| Connection reused | No stale context | INFERRED yes | DISCARD ALL / reset; per-statement gate |
| Pool reset failure | Connection discarded, not reused | UNKNOWN | Fail-closed on reset error |
| PID reuse | XID/generation, not PID, decides | INFERRED yes within TTL | F-5A generation binding |
| Worker bypass | Fails closed | No for tenant tick (fail-closed today); auth tick no tenant data | Broker/worker credentials with least privilege |
| CLI bypass | No unauthorized truncation | **Yes today** (raw TRUNCATE) | Restrict CLI role; broker-mediated maintenance |
| Health probe bypass | No tenant data exposed | No (diagnostics only) | Keep probes read-only/catalog-only |
| Transaction pooling | Per-statement enforcement | INFERRED yes if session state | DB-side roles/RLS; no session-state reliance |
| Savepoint rollback | Context not leaked | No within transaction | Nested-aware hooks |
| Full FastAPI compromise | Independent boundary limits damage | **Yes today** | Broker with independent principal auth |
| Broker compromise | Contained by per-principal roles/network | UNKNOWN | Least privilege + network isolation |
| Membership revocation | Deny at next resolution | INFERRED ≤ TTL in-flight | Live membership check |
| Generation change | Reject old generation | **Yes from DB alone** | F-5A external freshness |
| PITR/restore | New generation required | **Yes from DB alone** | External authority + startup barrier |
| Coordinator unavailable | Fail closed | No | Deny-by-default |

---

## 18. Provider and extension prerequisites

**UNKNOWN** production provider; **UNKNOWN** exact PostgreSQL major version (research assumes 16/17; PG18+ OAuth validator framework noted where relevant). Items requiring verification before any design acceptance:

- Extension availability: `pgcrypto` (HMAC only, no signature verification); any JWT/crypto verifier (pgjwt deprecated on PG17, HMAC-only with open TODO for public keys); no established asymmetric in-DB verifier (`https://www.postgresql.org/docs/17/pgcrypto.html`, `https://github.com/michelp/pgjwt`, `https://supabase.com/docs/guides/database/extensions/pgjwt`).
- Independent per-principal DB identity support (Cloud SQL IAM / Azure Entra style) or a broker with cert/LDAP auth; no such provider evidence in repo.
- Pooler mode and `server_reset_query`/`track_extra_parameters` configuration; managed pooling limitations.
- Ability to enforce an external generation authority and startup barrier, and to advance generation on PITR/restore/clone/failover.
- Repo currently documents only `btree_gist`/`plpgsql` extensions (`A2.2_GROUP2_PUBLIC_DEFINER_CONTRACT_CORRECTION_ADDENDUM.md:101,165`).
- No provider support, extension API, or performance figure is asserted beyond the cited sources.

---

## 19. Performance and operational analysis

**NOT MEASURED** — no benchmark, test, or runtime observation was performed. Cost categories (INFERRED, not quantified):

| Category | Session | Connection/Pool | DB-side | Broker | Hybrid |
|---|---|---|---|---|---|
| Additional network round trips | Hook ledger calls | Checkout hooks | Per-statement definer | Per-request auth + DB | Highest |
| Auth checks per transaction | 1-2 ledger calls | State init | Definer calls | Broker + DB | Multiple |
| Auth checks per statement | None (ORM-only) | `before_cursor_execute` | RLS/definer per query | Broker per query | Per statement |
| Broker latency | n/a | n/a | n/a | New hop | Present |
| Connection count | 4 engines (10/20, 5/10, 2/3, 2/3) | Same | Same | Broker pool adds | More |
| Pool fragmentation | Low | Reset overhead | Low | Per-principal pools | High |
| Membership lookup | App resolution | Same | Definer live check | Broker live check | Duplicated |
| Generation freshness lookup | None | None | None unless added | External call | External call |
| Failure recovery | Teardown cleanup | Invalidation/reconnect | MVCC | Broker restart/fencing | Complex |
| Operational monitoring | Existing hooks | Pool events | DB audit | Broker audit | Broadest |
| Credential rotation | Settings-based | Settings-based | Roles/grants | Broker custody | Authority custody |

**Likely bottlenecks (INFERRED):** per-statement `before_cursor_execute` filtering; per-statement definer/RLS checks; external authority calls per request; per-principal pool fragmentation; broker hop. **Independent test plan required** (§21); no values claimed.

---

## 20. Unresolved risks

1. **No proven exact transaction binding** without a protected write or verified backend-local state (F-5B §§5-8).
2. **Complete access-path coverage unproven** — raw DBAPI paths are outside every Python-side hook; DB-side enforcement is undermined by caller-settable GUCs and lack of FORCE RLS.
3. **Context integrity (D) fails today** — arbitrary SQL under `clinicflow_app` can forge GUCs and call definer helpers; FastAPI self-signs JWTs and holds DB credentials.
4. **Revocation semantics (F)** are bounded/statement-granular only; in-flight transactions may continue within ledger TTL (≤5 min); offline tokens have no central revocation.
5. **Generation freshness (B)** unproven — no DB-visible restore/PITR/failover event; F-5A authority/barrier is an unaccepted research candidate; a restored DB may accept old signed context.
6. Transaction pooling incompatible with session state; production pooling/provider UNKNOWN.
7. Broker necessity and trust model unresolved; broker compromise containment unproven.
8. Performance/operational cost NOT MEASURED; free-tier feasibility UNKNOWN.

---

## 21. Independent verification plan

All items require separate explicit authorization; none were executed here:

1. **Access-path coverage audit** — enumerate all engines/connections in a deployed topology; confirm no direct `clinicflow_app` credentials outside a broker; test raw `driver_connection` SQL.
2. **Transaction binding test** — attempt cross-transaction/cross-connection capability replay; verify XID/definer behavior without writes (F-5B §§5,8).
3. **Forgery test** — set GUCs and call definer helpers with forged arguments under `clinicflow_app`; verify re-derivation from protected state.
4. **Lifecycle test** — session reuse, connection reuse, savepoint rollback, commit→new transaction, rollback, pool reset failure, PID reuse.
5. **Revocation timing test** — revoke membership mid-transaction and measure enforcement delay.
6. **Pooling test** — session vs transaction pooling (PgBouncer), `server_reset_query`, `track_extra_parameters` leakage.
7. **Generation/recovery test** — F-5A mismatch, PITR, clone, failover; verify stale context rejection.
8. **Full-compromise simulation** — assume FastAPI signing key and DB credentials compromised; measure independent-boundary containment.
9. **Performance benchmark** — per-statement hooks, definer/RLS checks, broker latency, external authority calls (all NOT MEASURED today).

---

## 22. Final recommendation and decision-criteria answers

1. **Does SQLAlchemy Session-level enforcement cover every database access path?** **CONFIRMED no** — only `RLSSession` paths; raw Connection/DBAPI/CLI/worker/migration/test paths are uncovered.
2. **Can Connection/Pool enforcement close the bypasses?** **INFERRED partially** — `before_cursor_execute` covers Core+ORM+flush within SQLAlchemy, but raw `driver_connection` bypasses it and transaction pooling invalidates session state; not a complete close.
3. **Can database-side RLS independently enforce identity and tenant isolation?** **CONFIRMED no today** — GUC-driven policies trust caller-set values and there is no FORCE RLS; only 4 trusted-getter policies exist. A re-architected least-privilege + definer design could improve this (INFERRED, unproven).
4. **Is a trusted broker necessary?** **INFERRED likely** for FastAPI-compromise resistance and eliminating shared-role GUC trust, but not formally proven; a per-principal DB-identity design could substitute (unproven).
5. **Can any candidate prevent direct database access outside its security boundary?** **CONFIRMED no** for any Python-side mechanism; **INFERRED** only a broker that owns all credentials plus DB-side per-principal roles could.
6. **Can any candidate enforce exact transaction binding?** **CONFIRMED no** — no mechanism proven (F-5B §§5-8; no SQL-visible tamper-proof transaction state).
7. **Can it survive connection reuse and transaction pooling?** **INFERRED no** for session-state designs; **UNKNOWN** for a re-architected DB-side design.
8. **Can it integrate with F-5A generation freshness?** **INFERRED** only a broker/hybrid with external authority; signed token alone insufficient; no current integration.
9. **Can it integrate with F-5B read-only authorization?** **CONFIRMED** no READ ONLY transactions exist today; F-5B candidates are unproven and replay-prone without sender constraints.
10. **Can it handle live membership revocation?** **INFERRED** via definer/broker live checks with bounded delay; immediate revocation not proven; in-flight transactions may continue.
11. **What happens under full FastAPI compromise?** **CONFIRMED** current design is defeated (self-signed JWTs + DB credentials); only an independent broker boundary could limit it (INFERRED, unproven).
12. **What is the strongest candidate?** **Hybrid:** trusted broker with per-principal DB identity + restricted DB roles + hardened SECURITY DEFINER verification + application Session/Connection lifecycle hooks + F-5A external generation authority. Still unproven, provider-dependent, very high complexity.
13. **What critical assumptions remain?** External authority/key custody; provider support for per-principal identity and extensions; definer hardening and argument validation; membership freshness bounds; no superuser/BYPASSRLS compromise; complete path coverage; fail-closed availability; measured performance.
14. **Status:** **NEEDS MORE RESEARCH — NOT VIABLE as configured, NOT READY FOR OWNER DESIGN ACCEPTANCE.** Do not declare F-5 solved. Do not approve an architecture. Do not interpret this authorization as implementation authorization.

**STOP. Await explicit owner review.**

---

### Completion summary

- **Deliverable:** `docs/architecture-evolution/F5C_COMPLETE_DATABASE_ACCESS_ENFORCEMENT_RESEARCH.md`
- **Access-path categories discovered:** 15 (30+ concrete code sites).
- **Paths with proven authorization coverage of all F-5 invariants:** 0 (ORM request paths have partial, caller-trust-dependent coverage only).
- **Strongest architecture candidate:** hybrid broker + restricted roles + SECURITY DEFINER + lifecycle hooks + F-5A (unproven).
- **Complete access-path coverage proven:** No. **Exact transaction binding proven:** No. **Raw SQL bypass prevented:** No. **Broker necessity established:** Not proven (strongly inferred).
- **Five most important unresolved risks:** (1) no exact transaction binding; (2) incomplete access-path coverage / raw DBAPI bypass; (3) GUC forgery + FastAPI compromise defeat current context integrity; (4) revocation delay / offline non-revocability; (5) generation freshness unproven across restore/PITR/clone.
- **Required owner decisions:** external authority ownership & key custody; provider selection & extension availability; broker vs DB-side enforcement; acceptable revocation delay; fail-closed policy; pooling/topology facts; authorization for any future implementation design and independent tests.
- **Confirmation:** no application code, tests, migrations, configuration, database state, or Git state was modified; no database connection was made; only the single new report file was created.
