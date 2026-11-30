# F-5 Phase 2 — Strict Transaction-Bound `xid8` Architecture Investigation

**Mode: READ-ONLY DESIGN INVESTIGATION. No implementation, database access, test execution, or Git mutation performed.**
**F-5 is not closed. No owner approval is implied. Batch 1 remains unauthorized.**

Non-negotiable invariant investigated:

> A ledger authorization row created for one backend incarnation must never be accepted by another backend incarnation, even if PostgreSQL reuses the same PID.

## 1. Executive summary

`CONFIRMED` A top-level PostgreSQL transaction ID (`xid8`) is assigned by the database from a cluster-wide counter and cannot be supplied by the application. Binding a context row to `pg_current_xact_id()` at write time and `pg_current_xact_id_if_assigned()` at read time prevents a row from one transaction being accepted by a different transaction **within one live, never-reinitialized cluster**. This is a genuine improvement over PID + `pg_postmaster_start_time()`.

`CONFIRMED` However, the strict invariant is **not established by `xid8` alone**:
- `xid8` uniqueness is scoped to "the life of an installation" (PG16 §74.1). PITR, physical restore, logical restore, clone, and emergency XID reset can produce a database state in which an XID is reissued. Restored ledger rows could then match a new transaction.
- PostgreSQL's `system_identifier` (`pg_control_system()`, PG16 §9.26.10, `pg_proc.dat` oid 3441) is cluster-wide control-file state; it is not evidence of a distinct *incarnation* after PITR/clone (`INFERRED` from its control-file origin). No repository mechanism maintains a database-generation identifier.
- The current SQLAlchemy architecture establishes context once per request and re-establishes only on backend change; a per-transaction key requires context writes in every protected transaction, which is incompatible with read-only transactions (PG16 `sql-set-transaction.html` disallows INSERT/UPDATE/DELETE in READ ONLY).
- No connection-level recovery barrier exists that can invalidate ephemeral context before application traffic is accepted after restore/clone.

`INFERRED` Verdict: **NEEDS MORE RESEARCH**. The design can satisfy the invariant inside one live cluster with a redesigned lifecycle, but the recovery/incarnation guarantee cannot be established from repository evidence. Practical uniqueness is **not** offered as a substitute.

## 2. Current repository state

- `CONFIRMED` Repository root: `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1`. The harness-advertised directory contains only `.pytest_cache`.
- `CONFIRMED` Branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`; `git status --short`: 167 entries — 60 modified tracked, 107 untracked. No state-changing operation was performed.
- `CONFIRMED` Alembic head `b5c100000001` (`b5c100000001...py:24-25`; no migration uses it as `down_revision`).
- `CONFIRMED` Existing F-5 documents located: `docs/architecture-evolution/A2.2_GROUP2_MEMBERSHIP_VISIBILITY_PREREQUISITE_DESIGN.md` (F-5 recorded at §5.1 and §12 item 12), `docs/architecture-evolution/A2.2_GROUP2_F5_TRANSACTION_BOUND_CONTEXT_DESIGN_ASSESSMENT.md` (prior "NOT READY" assessment), `docs/architecture-evolution/F5U_PHASE1_AUTH_DB_INVESTIGATION.md` (auth/DB evidence). This report is new and does not alter them.
- `CONFIRMED` Current ledger/schema/functions: `app_private.request_context` at `f0a7c3b91e46:52-78` (PK `(backend_pid, backend_start, nonce)`, kind CHECK, expiry CHECK, RLS, definer ownership, REVOKE ALL); `begin_request_context` `f0a7c3b91e46:83-185` + `a20000000001:40-149`; `begin_clinic_context` `a20000000001:151-260`; `begin_public_context` `f0a7c3b91e46:190-243`; getters `f0a7c3b91e46:252-321`, `a20000000001:291-311`, `b5c100000001:36-56`; cleanup `a23b00000001:38-109`, `f0a7c3b91e46:326-344`, `a20000000001:262-288`.
- `CONFIRMED` Runtime role grants and RLS posture are documented in `F5U_PHASE1_AUTH_DB_INVESTIGATION.md` §§7-9; no FORCE RLS exists; most policies still use caller-settable GUCs.

## 3. Existing F-5 implementation and architecture

- `CONFIRMED` Current identity is `(backend_pid, pg_postmaster_start_time())`; `pg_postmaster_start_time()` is cluster-wide, not per-backend. The ambiguity and failed Option 1/Option 2 alternatives are recorded in the prior assessment.
- `CONFIRMED` Writers use delete-before-insert keyed to the backend (`f0a7c3b91e46:155-174, 220-238`; `a20000000001:115-137, 228-250`). Cleanup is nonce/session-bound (`a23b00000001:74-83`). TTL ≤5 min for user/clinic, 15 min for public.
- `CONFIRMED` Session hooks: `backend/app/db/session.py:265-271` (`after_begin` GUC replay) and `:274-306` (`after_begin` trusted re-establishment, skips nested transactions at `:285-286`, generates fresh nonce at `:290`, calls `begin_request_context` at `:291-294` and optionally `begin_clinic_context` at `:300-303`).
- `CONFIRMED` Request dependencies: `backend/app/api/deps.py:82-166` (`get_request_db`), `:169-258` (`get_platform_db`), `:261-268` (`get_anonymous_request_db`), `:283-308` (`get_clinic_context` aliases). Context is established before yielding the Session, not per transaction.
- `CONFIRMED` Mid-request commits are common (`services/booking.py:437,511,581,672,765`; `billing.py:470`; `notifications.py:685,730`; route commits in `api/v1/catalog.py:198,224,301,335,401,520,564,617,645,707,735`).

## 4. Verified PostgreSQL `xid8` semantics

`CONFIRMED` (authoritative sources listed in §15):
- Non-virtual XIDs are assigned sequentially from a **global counter used by all databases in the cluster**; assignment occurs when a transaction first writes (PG16 §74.1).
- `xid8` is 64-bit including the 32-bit epoch; it "does not wrap around during the life of an installation" (PG16 §74.1, §9.26.8 note).
- `pg_current_xact_id()` returns the current transaction ID, assigning one if needed, and returns the **top-level** XID inside a subtransaction. `pg_current_xact_id_if_assigned()` returns NULL if none assigned, also returns top-level XID, and is recommended for transactions that might otherwise be read-only.
- Both are `STABLE` and `PARALLEL UNSAFE` (`pg_proc.dat` oids 5059/5060); no extra role privilege is documented. `pg_xact_status` (oid 5066) is VOLATILE; it reports prepared transactions as `in progress`, which `pg_prepared_xacts` disambiguates.
- A READ ONLY transaction disallows `INSERT`, `UPDATE`, `DELETE`, `MERGE`, and non-temporary `COPY FROM` (PG16 `sql-set-transaction.html`). Therefore a ledger-write-per-transaction design cannot serve read-only transactions without an alternative.
- `pg_control_system()` returns cluster-wide control-file state including `system_identifier` (PG16 §9.26.10 Table 9.84/9.86; `pg_proc.dat` oid 3441).

`UNKNOWN` (not verifiable without authorized runtime testing or provider facts):
- Exact behavior of XID assignment in a read-only transaction at the deployed PG version; whether `pg_current_xact_id()` is callable there and what side effects it has.
- Whether the target provider allows any control-file/incarnation introspection needed for a generation identifier.
- Live catalog privileges and ACLs (no database connection was permitted).

`INFERRED` XID gaps/consumption are normal (rolled-back transactions consume XIDs); this affects wraparound/vacuum monitoring but not identity correctness within a cluster. `xid8` alone provides **no** cross-restore/clone incarnation guarantee.

## 5. Proposed transaction-bound context model

Non-executable design shape:
1. Add `transaction_id xid8 NOT NULL` to `app_private.request_context`; enforce uniqueness on it (`UNIQUE` or PK). Retain `nonce`, `session_id`, `kind`, `user_id`, `clinic_id`, `expires_at`, and all existing kind gates.
2. Writer obtains `pg_current_xact_id()` (XID assigned by ledger DML) and upserts the single row for that transaction; context transitions mutate the row in place.
3. Getters obtain `pg_current_xact_id_if_assigned()`; NULL → return NULL (fail closed). Select only `WHERE transaction_id = <that value>`, then apply existing kind/expiry/session checks.
4. One helper returning the current trusted context row is preferred over independent getter calls, to avoid inconsistent resolution.
5. GUCs remain non-authorization state only; no `app.current_*` value may be used as identity evidence.

`CONFIRMED` (from §2 evidence) this requires changing all writers, getters, cleanup, and the `after_begin` hooks. `INFERRED` it also requires changing application code that assumes request-scoped context survives multiple commits.

## 6. Ledger schema and state-machine requirements

- `CONFIRMED` A uniqueness constraint on `transaction_id` is necessary but **not sufficient**: without a state machine, `begin_request_context` + `begin_clinic_context` in one transaction collide (current DELETE+INSERT behavior at `a20000000001:115-137, 228-250`); `begin_public_context` in the same transaction needs an explicit allowed transition or rejection.
- Required state rules (design, not implemented):
  - `NONE → user → clinic`; `NONE → public`; `user → public` and `clinic → public` forbidden unless an owner-approved transition is defined.
  - Re-initialization in the same transaction must be idempotent or explicitly rejected, never create a second row.
  - Invalidation deletes/marks the single row; nonce/session validation remains as defense in depth.
  - A stale committed row from transaction T is inert for T+1 because `pg_current_xact_id_if_assigned()` cannot return T.
- `CONFIRMED` Existing kind CHECK (`f0a7c3b91e46:58-59`) and expiry CHECK (`:66`) remain useful; no direct ORM/table access by runtime exists for the ledger (REVOKE ALL at `:76-78`).

## 7. SQLAlchemy integration design

`CONFIRMED` Current engine/session facts: `backend/app/db/session.py:14-25` runtime engine with `pool_pre_ping=True`, `pool_size=10`, `max_overflow=20`, `READ COMMITTED`, no `poolclass` override; `SessionLocal` `:309-315`; platform/auth/auth-worker engines `:331-366`, `:408-443`, `:491-528`; `RLSSession` `after_begin` hooks `:265-306`; `get_db_with_rls()` uses explicit `db.begin()` at `:675`; `create_request_session` `:604-635` establishes no ledger.

`INFERRED` Coverage gaps for a transaction-bound design:
- `after_begin` fires per transaction on `RLSSession`, but raw `engine.connect()` paths (`worker.py:67-71,97-101`), `engine.begin()` seeding (`cli.py:72-73`), and non-RLSSession engines are not covered. Health/idempotency paths use `get_db` with no context.
- Multiple Sessions per request (auth DB + runtime DB) need independent per-transaction contexts; `services/auth.py` commits on `auth_db` at `:201,269,310,384,431,452,486,512` and on runtime at `:336,391,529`.
- Savepoints are skipped by the current hook (`session.py:285-286`); an XID-bound row created before a savepoint survives savepoint rollback, which is correct for identity but must be tested.
- Streaming responses or background tasks that outlive the request dependency's finalizer currently have no context cleanup path; with XID binding the row is inert but cleanup still matters for ledger growth.
- Read-only transactions cannot write a context row (PG docs §2); `INFERRED` they must either be denied protected access or use a separately authorized mechanism.
- Transaction-mode poolers (if used in production) change backend-identity assumptions but not XID binding; their effect on hook timing is `UNKNOWN`.

`CONFIRMED` Conclusion: context **cannot** be guaranteed before the first protected query on every current path without source changes; once-per-request initialization is insufficient.

## 8. Recovery and incarnation invalidation design

`INFERRED` Required design (not implemented):
- Maintain a database-generation identifier distinct from `system_identifier`; candidates: an operator-issued UUID stored in a protected table, rotated by an explicit recovery procedure; or an external recovery coordinator that stamps a new generation at startup. No such mechanism exists in the repository.
- Include the generation in the ledger key or validate it on every getter read; otherwise restored rows from an old generation can match reissued XIDs.
- Execute `TRUNCATE`/delete of ephemeral context rows as a startup barrier before any application traffic is accepted, with multiple application instances gated on a single coordinator.
- Cover: normal restart, crash recovery, PITR, physical backup restore, logical dump/restore, clone, failover, replica promotion, and emergency XID reset.

`CONFIRMED` No migration, function, config, or orchestration in the repository performs startup invalidation or generation tracking. `UNKNOWN` whether the hosting provider exposes a hook that can guarantee the barrier before traffic; no provider is identified in code (`STAGE4_SECURITY_REMEDIATION.md:1477` notes "no Render config in-repo"). `INFERRED` a normal database startup hook alone cannot be assumed to cover clones/restores.

## 9. Threat analysis

| Threat | Prevented by XID-bound design? | Mechanism | Residual |
|---|---|---|---|
| Forged custom GUC values | `CONFIRMED` yes for ledger identity | Getters derive XID server-side; no GUC input | `CONFIRMED` GUC-based RLS policies remain forgeable under arbitrary SQL (F5U §13) |
| Direct SQL under `clinicflow_app` | `INFERRED` partially — cannot read another transaction's context row, but can still forge GUC-driven policies | XID key + getters | Broad tenant CRUD and GUC forgery remain |
| Reuse of another transaction's row | `CONFIRMED` yes within one cluster lifetime | `transaction_id` equality | `UNKNOWN` after XID reissue/restore |
| Same backend PID reused | `CONFIRMED` yes within one cluster lifetime | Identity no longer PID-based | Recovery cases as above |
| Stale committed rows | `CONFIRMED` inert for other transactions | XID mismatch | Ledger growth/cleanup |
| Replay of previously valid context | `CONFIRMED` inert outside its transaction | XID mismatch | Replay inside same transaction relies on state machine |
| Concurrent initialization | `INFERRED` prevented by unique constraint + upsert/locking | Need tests | Lock contention possible |
| Rollback after establishment | `INFERRED` row not committed; XID consumed | MVCC | Consumed XID only |
| Savepoint rollback | `INFERRED` row remains in outer transaction | Top-level XID | Need test |
| Application-server compromise | `CONFIRMED` no | App can still create genuine sessions via auth DB (F5U §4/§14) | Out of scope of XID design |
| Database restart/restore | `UNKNOWN` | No generation/barrier in repo | Strict invariant not established |

## 10. Failure-mode matrix

| Failure scenario | Expected behavior | Can stale context be accepted? | Required safeguard |
|---|---|---|---|
| Missing XID | Getter returns NULL; tenant access denied | No | `pg_current_xact_id_if_assigned()` NULL → fail closed |
| Context not initialized | Getter NULL; denied | No | Writer before first protected query in every transaction |
| Rollback | Row not committed; XID consumed | No (within cluster) | Transaction atomicity |
| Savepoint rollback | Top-level row persists for outer transaction | No (within cluster) | Savepoint/state-machine tests |
| Connection reuse | New transaction → new XID | No | Getter uses current XID only |
| PID reuse | No PID in identity | No (within cluster) | Transaction-bound key |
| PostgreSQL restart | Rows may survive physically; XIDs continue | `UNKNOWN` | Startup invalidation + generation check |
| Crash recovery | `UNKNOWN` | `UNKNOWN` | Coordinator-managed barrier |
| PITR | XID reissue possible | `UNKNOWN` — strict invariant not established | Generation token + invalidation before traffic |
| Clone/restore | Restored rows may match new XIDs | `UNKNOWN` | Same as PITR |
| Failover | XID history copied; promotion semantics `UNKNOWN` | `UNKNOWN` | Coordinator + tests |
| Concurrent initialization | One row per XID; otherwise fail closed | No | UNIQUE + upsert/locking tests |
| Forged GUC | Ignored by ledger getters | No (for ledger); yes for legacy GUC policies | Remove GUC authorization or keep other controls |

## 11. Performance and operational analysis

`NOT MEASURED` — no database writes, implementation, or benchmark were authorized. Required future measurements:
- XIDs consumed per second and per request; wraparound/vacuum monitoring impact.
- One ledger write per top-level transaction: write amplification, WAL volume, index growth, and cleanup throughput.
- Getter latency inside RLS policies (one or more calls per row), plan shape on `transaction_id` index, and parallel-query behavior (`PARALLEL UNSAFE` built-ins).
- Connection pooler mode, reconnect/pre-ping frequency, and hook execution counts.
- Recovery barrier duration and multi-instance startup coordination.

`INFERRED` Read-heavy workloads would be most affected because currently read-only transactions would become writers. No performance acceptance is claimed.

## 12. Compatibility with existing F-5 controls

`CONFIRMED` Preserved by the proposed design: nonce/session validation (`f0a7c3b91e45:57-83`, `a23b00000001:38-109`), kind CHECK and gates (`f0a7c3b91e46:58-59`; `a20000000001:293-311`; `b5c100000001:36-56`), RLS policies (unchanged), role grants and REVOKEs (no broadening proposed), definer ownership and pinned search_path (`d9c2e4b17f60:597-613`, `f0a7c3b91e4b:60-72,86-87`), public-context restrictions (`a1c0d1000001:71-95,132-138`), and GUC non-authorization for the new key.

`CONFIRMED` Changes required: ledger schema/PK, writers, getters, cleanup, `after_begin` hooks, and any application code assuming request-scoped context. No existing control may be silently removed; each change needs separate owner approval.

## 13. Unresolved technical questions

1. How to maintain a database-incarnation/generation identifier that changes on PITR/clone but is available to definer functions before traffic.
2. Whether an external recovery coordinator is required and who owns it.
3. Whether read-only transactions can be denied protected access without breaking existing routes.
4. Hook coverage for `engine.connect()`, auth DB sessions, worker/CLI, health, and background tasks.
5. Provider support for control-file/incarnation introspection and startup barriers.
6. Whether `pg_current_xact_id()` side effects in read-only transactions are acceptable at the deployed version.
7. Recovery semantics after failover/promotion and transaction-mode pooling.
8. Downgrade behavior with mixed old/new ledger rows.

## 14. Independent verification and testing plan

All tests require separate authorization; none were run.
- Deterministic unit/model tests: XID comparison logic, state machine transitions, NULL handling, savepoint behavior model.
- Disposable-PostgreSQL integration tests: two distinct physical backends; same-PID-reuse model (cannot be safely forced — use a deterministic model of the comparison); stale row from transaction T; assert T+1 cannot read it; valid context works on originating backend; public-context denial; forged-GUC denial; expiry denial; missing-identity denial; unauthorized role access; rollback/savepoint; reconnect/re-establishment; cleanup and downgrade verification; existing Batch 0 no-context matrix unchanged.
- Recovery tests in an authorized environment: restart, PITR, physical restore, logical restore, clone, failover/promotion — assert generation invalidation before traffic.
- Performance tests as listed in §11, with explicit sample-size protocol.

## 15. Recommendation and final decision criteria

`CONFIRMED` Sources: PG16 `https://www.postgresql.org/docs/16/transaction-id.html` (§74.1), `https://www.postgresql.org/docs/16/functions-info.html` (§§9.26.8, 9.26.10, Tables 9.80/9.84/9.86), `https://www.postgresql.org/docs/17/functions-info.html` (§9.27.8), `https://www.postgresql.org/docs/16/sql-set-transaction.html`, `https://raw.githubusercontent.com/postgres/postgres/REL_16_STABLE/src/include/catalog/pg_proc.dat` (oids 3441, 5059, 5060, 5066). Repository references are cited inline.

1. **Can the strict invariant be met with this design?** `INFERRED` Within one live cluster, yes, given a complete lifecycle redesign. Across PITR/clone/recovery, **not as designed**; an additional incarnation/generation mechanism and traffic barrier are required.
2. **Exact assumptions:** XID never reissued in the live cluster; every protected query runs after context establishment in that transaction; no read-only transaction requires protected access; startup invalidation precedes traffic; multiple app instances coordinate; no unhandled raw connection path.
3. **Can assumptions fail silently?** `CONFIRMED` Yes — recovery/clone XID reuse, missed hook, read-only transaction, pooler behavior, and savepoint rollback are all silent-failure candidates without tests.
4. **Recovery guarantee after PITR/clone:** `UNKNOWN` — none established by `xid8` alone.
5. **Every relevant transaction before protected access?** `CONFIRMED` Not with the current Session-level hooks and non-RLSSession paths.
6. **Safe under arbitrary SQL as `clinicflow_app`?** `INFERRED` Ledger identity yes; full tenant authorization no, because GUC-based policies remain forgeable.
7. **Residual risks:** recovery/incarnation, read-only transactions, hook coverage, XID consumption, pooler mode, full app-server compromise.
8. **Independent testing before implementation:** required (§14).
9. **Status:** **NEEDS MORE RESEARCH.** `INFERRED` The design is promising but cannot yet be declared viable for the strict invariant; F-5 remains open, and no owner approval or implementation is granted.

**No implementation, database connection, test, benchmark, or Git operation was performed. STOP and await explicit owner review.**
