# F-5 Phase 3 — Recovery Identity, Read-Only Authorization & Complete Transaction Coverage Research

**Mode: READ-ONLY RESEARCH AND DESIGN. No implementation, database access, test execution, benchmark, or Git mutation performed.**
**F-5 is not closed. No candidate is accepted. Batch 1 remains unauthorized.**

Labels: **CONFIRMED** (directly supported by repository or authoritative external evidence), **INFERRED** (reasonable interpretation, not directly established), **UNKNOWN** (cannot be established from available evidence), **NOT MEASURED** (requires authorized implementation/runtime testing).

Non-negotiable invariant investigated:

> A ledger authorization context created under one backend/database incarnation must never be accepted by another incarnation, including after PID reuse, PITR, restore, clone, failover, or emergency recovery. A transaction context must also never be accepted by another transaction.

## 1. Executive summary

**CONFIRMED** No core PostgreSQL field uniquely identifies a database incarnation across PITR, physical restore, clone, failover, or logical restore. `system_identifier` is cluster-lineage metadata inherited by physical copies; timeline IDs identify WAL branches and can repeat; XIDs and LSNs are mutable counters resettable by `pg_resetwal` or restorable state. A strict incarnation guarantee therefore requires an **externally owned generation authority** plus a startup barrier, not a PostgreSQL field alone.

**CONFIRMED** READ ONLY transactions prohibit ordinary INSERT/UPDATE/DELETE, but `pg_current_xact_id()` can still assign an XID on a primary (consuming it) and errors during recovery. XID assignment is possible in read-only, but an XID existing is not proof of a protected write, and protected authorization state still needs a trustworthy binding mechanism.

**CONFIRMED** Current authorization hooks are Session-level `after_begin` events. They cover every `RLSSession` transaction but not raw Connection/Engine paths (worker advisory locks, CLI TRUNCATE, health probes, ledger cleanup). Complete coverage cannot be claimed with the current architecture.

**INFERRED** No candidate is proven to satisfy the strict invariant under current constraints. The strongest direction is a hybrid: external generation authority + startup barrier + transaction-bound ledger (Candidate 1) plus a trusted broker boundary (Candidate 4) for full app-compromise resistance. This needs owner decisions, provider facts and independent testing before it can even be designed for implementation. F-5 status: **NEEDS MORE RESEARCH**.

## 2. Current repository evidence

- **CONFIRMED** Root: `C:/Users/DELL/Videos/Documents/Project/New folder/New folder/Projects/on git/Samples/3. Clinic appointment/CA v1`. Branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`, 167 status entries (60 modified tracked, 107 untracked). No state-changing operation was performed.
- **CONFIRMED** Alembic head `b5c100000001` (`backend/alembic/versions/b5c100000001_b5_trusted_clinic_staff_identity.py:24-25`; no migration uses it as down_revision).
- **CONFIRMED** Backend: FastAPI 0.115+, SQLAlchemy 2.0.36-2.2 (`backend/pyproject.toml:6-19`). External research used SQLAlchemy 2.0.58 docs (latest 2.0 line at research time). PostgreSQL assumptions: disposable PG 16.15; compose/CI image postgres:17-alpine (`docker-compose.yml:3`, `.github/workflows/ci.yml:16`); no production provider identified in code.
- **CONFIRMED** Ledger: `app_private.request_context` at `f0a7c3b91e46:52-78` (PK backend_pid/backend_start/nonce, kind CHECK, expiry CHECK, RLS, definer owner, REVOKE ALL); writers `f0a7c3b91e46:83-185,190-243`, `a20000000001:40-260`; getters `f0a7c3b91e46:252-321`, `a20000000001:291-311`, `b5c100000001:36-56`; cleanup `a23b00000001:38-109`, `f0a7c3b91e46:326-344`, `a20000000001:262-288`.
- **CONFIRMED** Session implementation: `backend/app/db/session.py:14-25` engine (pool_pre_ping, pool_size 10, max_overflow 20, READ COMMITTED), factories at `:309-315,359-365,436-442,521-527` (all `class_=RLSSession`), after_begin hooks at `:265-271` (GUC replay, no nested check) and `:274-306` (trusted re-establishment, skips nested at `:285-286`), cleanup using independent AUTOCOMMIT connection at `:210-218`.
- **CONFIRMED** Prior F-5 documents: `A2.2_GROUP2_MEMBERSHIP_VISIBILITY_PREREQUISITE_DESIGN.md` (§5.1, §12 item 12), `A2.2_GROUP2_F5_TRANSACTION_BOUND_CONTEXT_DESIGN_ASSESSMENT.md` (NOT READY), `F5U_PHASE1_AUTH_DB_INVESTIGATION.md` (auth/DB evidence). This report is new and does not modify them.

## 3. Phase 2 blocker reassessment

| Blocker from Phase 2 | Phase 3 status | Evidence |
|---|---|---|
| Database incarnation identity | **CONFIRMED unresolved** — no core PG field works; external authority required | PG docs/source research §4 |
| Read-only transaction authorization | **CONFIRMED partially addressable** — XID can be assigned in READ ONLY on primary, but binding state still unsolved | PG docs/source §5 |
| Complete transaction coverage | **CONFIRMED unresolved** — raw Connection/Engine paths bypass Session hooks | Repository inventory §6 |
| PID reuse within a live cluster | **CONFIRMED addressable** by xid8 binding | PG §74.1 + design §7 |
| Recovery/clone XID reissue | **CONFIRMED unresolved** | PG resetwal/PITR research §4 |

## 4. Research A — Database incarnation identity

### A.1 Candidate A — External owner-controlled generation authority

**CONFIRMED design requirements (not implemented):**
- Generation state lives outside the database (operator-controlled store or control plane), advances monotonically on every recovery/clone/PITR/failover event.
- The database holds a copy in a protected table, verified by definer functions; old generations are rejected by comparison.
- Startup is blocked by a barrier: application instances, workers and schedulers cannot accept traffic until generation verification succeeds.
- Concurrent recovery events must be serialized by the authority; a coordinator outage must fail closed (no traffic), never fall back to an old generation.
- Stale application instances must be rejected by the authority or by per-request generation revalidation; otherwise they can keep using an old generation.
- Generation updates must not be rollback-coupled to the database (external authority is independent).

**INFERRED** This is the only candidate that can establish a *trustworthy new generation* after recovery, but its guarantee is conditional on the authority being correct and the barrier being universal. **UNKNOWN** whether the owner can operate such an authority at acceptable cost.

### A.2 Candidate B — Protected database generation state alone

**CONFIRMED** A generation row inside PostgreSQL can be rolled back by physical restore, duplicated by clone, or lost by logical restore into a fresh cluster. It cannot by itself distinguish incarnations. It is useful only as a replica of an external generation, verified at startup. **INFERRED** not sufficient alone.

### A.3 Candidate C — PostgreSQL control-file and recovery metadata

Authoritative findings (URLs in §10):
- **CONFIRMED** `system_identifier` comes from `pg_control`, is described in source as "hopefully-unique", generated at `initdb` from time+PID, and is inherited by physical copies/standbys. It identifies cluster lineage, not incarnation.
- **CONFIRMED** `pg_control_checkpoint()` exposes `timeline_id`, `prev_timeline_id`, `checkpoint_lsn`, `next_xid`; `pg_control_recovery()` exposes backup/LSN metadata; `pg_is_in_recovery()`, `pg_last_wal_replay_lsn()`, `pg_last_xact_replay_timestamp()` expose recovery state.
- **CONFIRMED** A new timeline is created when archive recovery completes, but repeated PITR from the same backup to the same target can recreate identical timeline/LSN/XID histories.
- **CONFIRMED** `pg_resetwal -x` sets next XID; `-e` sets epoch; docs say epoch is not stored except in pg_control. Recovery advice after corruption is initdb + restore.
- **CONFIRMED** `pg_upgrade` runs `initdb` for the destination (new system_identifier) while preserving old XIDs/epoch.
- **CONFIRMED (negative)** No single documented field, and no documented composite, uniquely identifies every incarnation. Do not treat any control metadata as a tamper-proof incarnation token.

### A.4 Candidate D — Startup and recovery barrier

**INFERRED** Required layers: PostgreSQL start; generation verification before listeners accept traffic; application instance gating (all instances, workers, schedulers); coordinator availability gate; failover gate in orchestration; network-partition policy (deny service, never proceed with stale generation). **CONFIRMED** No such mechanism exists in this repository. **UNKNOWN** whether the target provider can guarantee a barrier before traffic; no provider is identified in code. A normal database startup hook is not sufficient (INFERRED) because restore/clone events are external to the database process.

## 5. Research B — Read-only transaction authorization

**CONFIRMED** PG docs: READ ONLY disallows INSERT/UPDATE/DELETE/MERGE and non-temporary COPY FROM, DDL, GRANT/REVOKE, TRUNCATE, and EXPLAIN ANALYZE/EXECUTE of those; explicitly "does not prevent all writes to disk". Temp-table writes and sequence advancement are not in the disallowed list (INFERRED from the enumerated list).

**CONFIRMED** `pg_current_xact_id()` source (`xid8funcs.c`) calls `GetTopFullTransactionId()` after `PreventCommandDuringRecovery`; it has no read-only check, so on a primary it assigns and consumes an XID even in a READ ONLY transaction. `pg_current_xact_id_if_assigned()` returns NULL if none assigned. **CONFIRMED** Therefore XID existence is not a protected-write proof.

Options assessed:

1. **Transaction-bound xid8 with pre-existing authorization record.** Identity authenticated by session proof + external generation; XID read via `if_assigned`; if NULL, definer may call `pg_current_xact_id()` (consumes XID, still read-only legal). **INFERRED** workable for read-only in principle, but the pre-existing record is not itself transaction-bound unless a write or protected mapping associates it with the XID — unresolved.
2. **Signed short-lived capability verified by PostgreSQL.** **CONFIRMED** pgcrypto provides symmetric HMAC (`hmac(data,key,type)`); no core asymmetric signature primitive found; pgcrypto PGP has "No support for signing". **UNKNOWN** provider support for pgcrypto. Key custody inside DB weakens protection against DB-level attackers; app-server compromise cannot mint DB-held-key HMACs if key is truly inaccessible, but the app still needs to obtain/use capability (INFERRED).
3. **Backend-local or extension-internal verified state.** **CONFIRMED (negative)** `backend_start` is NULL inside SECURITY DEFINER without pg_read_all_stats (docs + pgstatfuncs source); no documented core per-transaction secure state. **UNKNOWN** any extension-specific mechanism.
4. **Narrowly privileged SECURITY DEFINER verification.** **CONFIRMED** must use `SET search_path = trusted, pg_temp`, REVOKE PUBLIC, selective GRANT, single-transaction creation (PG CREATE FUNCTION docs). Argument forgery remains if the definer trusts caller-supplied identity; it must re-derive from protected state.
5. **Separate trusted authorization service/broker.** **INFERRED** strongest against app compromise if it independently authenticates end users; highest operational cost; provider dependencies UNKNOWN.
6. **Hybrid write-bound/read-only.** **INFERRED** feasible only if the read-only path can authenticate a capability and bind it to the current XID without caller-controlled state; not yet proven.

**CONFIRMED** Conclusion: read-only compatibility is technically possible via XID assignment in definer calls, but a complete, non-forgeable, transaction-bound, read-only authorization design is **not established** by repository or authoritative external evidence.

## 6. Research C — Complete transaction coverage

**CONFIRMED** Inventory highlights (full details in Phase 1 report §§7-9 and current investigation):
- Every `SessionLocal`/`create_*_session()` factory uses `RLSSession`, so `after_begin` fires per connection/transaction. SQLAlchemy docs CONFIRM `after_begin` is per-connection, fires after `Connection.begin()` and before first ORM SQL; the event must use the supplied `Connection`, not the Session.
- **CONFIRMED bypasses** (Session events never fire): `worker.py:67-71` and `:97-101` (raw advisory-lock connections), `cli.py:72-73` (raw `engine.begin()` + TRUNCATE on protected tables), `health.py:246-248,272-273` (raw probes), `session.py:215-216` (AUTOCOMMIT cleanup connection). Test-only bypass: `tests/conftest.py:263-268` plain `AdminSessionLocal`.
- **CONFIRMED near-misses**: auth helper sessions have RLSSession hooks but no trusted context; worker Session has empty GUCs and a fail-closed gate (`worker.py:36-48`); public/login flows establish ledger manually mid-handler; `create_platform_request_session` (`session.py:638-660`) lacks end_trusted_context in finalizer but is unused in web paths; savepoints skip trusted re-establishment (`session.py:285-286`) but not GUC replay.
- **CONFIRMED** Mid-request commits are pervasive (booking, billing, notifications, catalog, clinic routes), so once-per-request initialization is insufficient.
- **CONFIRMED** No StreamingResponse, BackgroundTasks, scheduler, or alternate engine in `backend/app`; no public engine.
- **INFERRED** SQLAlchemy `do_orm_execute` is ORM-only; full coverage would require `ConnectionEvents`/`PoolEvents` for raw paths. Pool auto-rollback on checkin is observable via `PoolEvents.reset()`, not `ConnectionEvents.rollback()`. backend connection can change within a Connection lifetime after invalidation.

**CONFIRMED** Complete coverage is not achievable with Session-level hooks alone; required architectural change is a two-layer enforcement model (logical Session scope + physical Connection/Pool scope) or a broker that owns all protected access.

## 7. Proposed centralized enforcement architecture (design only)

**INFERRED** If pursued, the design must combine:
1. External generation authority + generation row in DB + startup barrier (§4).
2. Transaction-bound ledger keyed by `xid8` with a state machine, plus definer getters using `if_assigned()` and fail-closed NULL (Phase 2 §§5-6).
3. Two-layer SQLAlchemy enforcement: Session `after_begin`/`after_transaction_create` for logical transactions, plus `ConnectionEvents`/`PoolEvents` (engine_connect, checkout, connect/reset) for raw paths; deny-by-default for protected table access that has no current authorization context.
4. Broker boundary for sensitive operations if full app-compromise resistance is required.
5. Preserve all existing controls (§12).

No code exists; this is a candidate design, not an implementation.

## 8. Full candidate comparison

| Criterion | 1: xid8 + external generation + ledger | 2: xid8 + external generation + read-only verification state | 3: signed capability + independent verification | 4: trusted DB access broker | 5: hybrid (1+4) |
|---|---|---|---|---|---|
| Strict invariant | **INFERRED** only within one generation; recovery safety conditional on authority + barrier | **INFERRED** same plus unresolved read-only binding | **UNKNOWN** no core signature primitive; generation still external | **INFERRED** strong if broker owns generation and auth | **INFERRED** strongest but most complex |
| Arbitrary SQL as clinicflow_app | **INFERRED** ledger identity protected; GUC policies still forgeable | Same | **UNKNOWN** capability in GUC could be replayed unless definer-verified | **CONFIRMED** if app role has no protected-table access — requires new deployment | **INFERRED** strong |
| Full FastAPI compromise | **CONFIRMED** not prevented | Not prevented | **INFERRED** maybe, if signing key outside app | **INFERRED** limited if broker independently authenticates end users | **INFERRED** best available |
| Recovery safety | **INFERRED** external authority required | Same | Same | **INFERRED** broker must own recovery generation | Same |
| Read-only compatibility | **INFERRED** via definer XID assignment; binding unsolved | **INFERRED** unresolved | **UNKNOWN** | **INFERRED** broker-side state can support read-only | **INFERRED** unresolved |
| Transaction coverage | **CONFIRMED** needs two-layer hooks | Same | Same | **INFERRED** broker centralizes coverage | Same |
| Provider dependency | **UNKNOWN** | **UNKNOWN** | **UNKNOWN** pgcrypto/extension | **UNKNOWN** new service/infra | High (INFERRED) |
| Extension dependency | Low (PG-native) | Low/UNKNOWN | pgcrypto or custom (UNKNOWN support) | None necessarily | UNKNOWN |
| Operational complexity | High | Higher | High | Very high | Very high |
| Free-first feasibility | **UNKNOWN** | UNKNOWN | UNKNOWN | Low (INFERRED) | Low (INFERRED) |
| Solo-team maintainability | Medium/high burden (INFERRED) | Higher | Higher | Low (INFERRED) | Low (INFERRED) |
| Failure behavior | Fail closed if authority/barrier correct | Same | UNKNOWN | Fail closed if broker unavailable | Fail closed |
| Remaining trust assumptions | Authority, barrier, hooks, generation replica | Plus read-only binding | Key custody, extension, provider | Broker, deployment, end-user auth | All of the above |

**CONFIRMED** No candidate is force-selected. **INFERRED** Hybrid is strongest but carries the highest operational burden.

## 9. Threat analysis

| Scenario | Prevented / limited / detected / not prevented |
|---|---|
| 1. Arbitrary SQL as clinicflow_app | **INFERRED** transaction ledger identity prevents reuse of another transaction; **CONFIRMED** GUC-forgery of existing policies remains unless those policies are also redesigned; broad tenant CRUD remains |
| 2. Full FastAPI compromise | **CONFIRMED** not prevented by ledger alone; **INFERRED** only a broker with independent end-user auth limits it |
| 3. Signing-authority compromise | **INFERRED** ledger/session proof cannot be forged from JWT secret alone; but app with DB credentials can create genuine sessions (F5U §4) |
| 4. Recovery-coordinator compromise | **INFERRED** could advance generation maliciously and force denial of service; cannot silently authorize old contexts if barrier correct |
| 5. PostgreSQL superuser compromise | **CONFIRMED** cannot be prevented; bypasses RLS and reads/writes everything |
| 6. Backup/restore operator compromise | **INFERRED** can restore old state; only external authority + barrier can reject it; UNKNOWN operational enforcement |
| 7. Network partition during recovery | **INFERRED** must fail closed (no traffic) if generation verification cannot complete |
| 8. Stale app instance after failover | **INFERRED** rejected by generation revalidation at request/transaction; UNKNOWN without authority |

**CONFIRMED** Tenant isolation alone does not defeat full app-server compromise.

## 10. Authoritative sources

PostgreSQL 17/16 documentation and source (all read-only, no DB connection):
- `https://www.postgresql.org/docs/17/functions-info.html` §§9.27.8, 9.27.10, 9.27.1; PG16 equivalents §§9.26.8, 9.26.10, 9.26.1.
- `https://www.postgresql.org/docs/17/transaction-id.html` (PG16 §74.1): cluster-wide XID counter, xid8 no wrap.
- `https://www.postgresql.org/docs/17/sql-set-transaction.html`: READ ONLY restrictions.
- `https://www.postgresql.org/docs/17/continuous-archiving.html`: PITR, timeline IDs, backup/restore (pg_dump limitation).
- `https://www.postgresql.org/docs/17/warm-standby.html`: promotion.
- `https://www.postgresql.org/docs/17/app-pgresetwal.html`: reset XID/epoch.
- `https://www.postgresql.org/docs/17/pgupgrade.html` and source `pg_upgrade.c`: new initdb, preserved XIDs.
- `https://www.postgresql.org/docs/17/routine-vacuuming.html` §24.1.5: wraparound.
- `https://www.postgresql.org/docs/17/monitoring-stats.html` §27.2.2: stats visibility restrictions.
- `https://www.postgresql.org/docs/17/sql-createfunction.html`: SECURITY DEFINER safety.
- `https://www.postgresql.org/docs/17/pgcrypto.html`: HMAC; PGP signing limitation.
- PostgreSQL source mirrors: `pg_control.h`, `pg_controldata.c`, `xlog.c`, `xid8funcs.c`, `pgstatfuncs.c`, `pg_proc.dat`, `system_functions.sql`, `pg_upgrade.c`, `pg_createsubscriber.c` (REL_17_STABLE / doxygen).
- SQLAlchemy 2.0 docs: `https://docs.sqlalchemy.org/en/20/orm/events.html`, `orm/session_events.html`, `orm/session_basics.html`, `orm/session_transaction.html`, `core/events.html`, `core/pooling.html`, `core/connections.html`, `faq/connections.html`, `dialects/postgresql.html`; source `rel_2_0_58/lib/sqlalchemy/orm/session.py`.
- Repository docs used for provider context: `docs/architecture-evolution/A2.2_GROUP2_PUBLIC_ACCESS_ARCHITECTURE_REVIEW.md:79` (free-first hosting), `docs/security/STAGE4_SECURITY_REMEDIATION.md:1477` (no Render config in-repo), `docs/architecture-evolution/F5U_PHASE1_AUTH_DB_INVESTIGATION.md` §§7-9, 17.

## 11. Failure-mode matrix

| Failure scenario | Expected behavior | Can stale context be accepted? | Required safeguard |
|---|---|---|---|
| Normal new transaction | Context for current XID; deny if absent | No | Transaction-bound ledger + definer getter |
| READ ONLY transaction | XID assignable by definer; binding must still hold | UNKNOWN | Authorized read-only design (unresolved) |
| Missing transaction context | Getter NULL; deny | No | if_assigned NULL fail-closed |
| Rollback | Row not committed; XID consumed | No | Transaction atomicity |
| Savepoint rollback | Top-level row persists | No (within txn) | Nested-hook semantics + tests |
| Connection reuse | New txn → new XID | No | XID binding |
| PID reuse | PID not in identity | No (within generation) | XID binding |
| PostgreSQL restart | Rows may survive; generation verified | UNKNOWN | Startup barrier |
| Crash recovery | Generation verification before traffic | UNKNOWN | Coordinator + tests |
| PITR | New generation required | UNKNOWN — xid8 alone insufficient | External generation + barrier |
| Physical restore | Same as PITR | UNKNOWN | Same |
| Logical restore | New cluster/generation | UNKNOWN | Same |
| Clone | New generation required | UNKNOWN | Same |
| Failover/promotion | New generation + barrier | UNKNOWN | Same |
| Coordinator unavailable | Fail closed; no traffic | No | Deny-by-default |
| Stale app instance | Rejected by generation revalidation | UNKNOWN | Request/txn generation check |
| Forged GUC | Ignored by ledger getters | No (ledger); legacy GUC policies remain | Redesign GUC policies |
| Replay of old capability | Inert outside its XID/generation | UNKNOWN for signed capability | XID + generation binding |
| Concurrent generation change | Serialized; fail closed on mismatch | No | Coordinator serialization |

## 12. Provider and deployment requirements

**UNKNOWN** concrete production provider from repository evidence. Requirements for any candidate: ability to run PostgreSQL 16/17; external generation authority reachable from all app instances/workers; startup barrier before traffic; possible pgcrypto extension (candidate 3); possible broker service (candidate 4/5); operator procedures for PITR/clone/failover that advance generation; monitoring/alerting on generation mismatch. **CONFIRMED** no such provider/authority configuration exists in the repository.

## 13. Operational and cost analysis

**NOT MEASURED.** Known cost drivers (INFERRED): one context write or definer XID assignment per transaction; XID consumption and wraparound monitoring; ledger/index growth and cleanup; extra round trips; two-layer event enforcement; external authority availability and recovery runbooks; broker deployment if chosen. Free-first and solo-team feasibility **UNKNOWN** without owner/provider decisions; broker/hybrid likely high burden.

## 14. Unresolved assumptions and risks

1. Whether an external generation authority can be built and operated with guaranteed recovery coverage.
2. Whether a startup barrier can be enforced by the provider before any traffic.
3. Whether read-only protected access can be transaction-bound without an ordinary ledger write and without caller-controlled state.
4. Whether full transaction coverage can be enforced at Connection/Pool level for all raw paths without breaking worker/CLI/health.
5. Whether pgcrypto/signed capabilities are available and key custody is acceptable.
6. Provider/extension support and free-first constraints.
7. Full app-server compromise remains outside ledger-only designs.

## 15. Independent verification plan

All require separate authorization. Unit/model tests: generation comparison, XID comparison, state machine, NULL/fail-closed, savepoint model. Disposable-PostgreSQL integration tests: two backends, stale row, PID-reuse model, rollback/savepoint, reconnect, public/forged-GUC/expired denial, unauthorized roles, cleanup/downgrade, two-layer event coverage including raw engine paths. Authorized recovery tests: restart, crash recovery, PITR, physical restore, logical restore, clone, failover/promotion, coordinator outage, stale app instance; assert generation mismatch denies traffic. Performance: XID consumption, write/WAL volume, getter latency, plan shape, pooler mode, recovery barrier duration. No benchmarks were run.

## 16. Final recommendation and decision criteria

1. **Is any candidate proven to satisfy the strict invariant?** **CONFIRMED no.** Candidates 1/4/5 are conditional on an external generation authority and universal barrier; no candidate is proven under current constraints.
2. **Can recovery/restore/clone produce a new trusted incarnation generation?** **INFERRED yes only via external authority**; PostgreSQL metadata alone cannot.
3. **Can read-only transactions be authorized without weakening identity integrity?** **UNKNOWN** — XID assignment is possible, but transaction-bound protected state for read-only is unresolved.
4. **Can every protected transaction be forced through the lifecycle?** **CONFIRMED not with current Session-level hooks**; two-layer enforcement or broker required.
5. **Can arbitrary SQL under clinicflow_app forge or replay context?** **INFERRED** ledger identity no; GUC-based policy authorization yes until redesigned.
6. **What remains possible after full FastAPI compromise?** **CONFIRMED** token minting, broad data access via runtime credentials, session creation via auth DB; only broker with independent user auth materially limits this.
7. **Mandatory prerequisites?** External generation authority + startup barrier; two-layer enforcement redesign; provider/extension facts; read-only design resolution; independent testing.
8. **Production-grade path maintainable by a small team?** **UNKNOWN / INFERRED unlikely** for broker/hybrid without operational support; simpler ledger-only path does not meet strict invariant.
9. **Owner decisions needed:** accept external authority ownership and cost; choose read-only strategy; choose Session+Connection enforcement vs broker; define provider; authorize separate implementation design and tests.
10. **Should F-5 proceed?** **NEEDS MORE RESEARCH** — do not proceed to implementation design until items 1-9 are resolved.

**F-5 remains open. No candidate is accepted. No implementation, database connection, test, benchmark, or Git operation was performed. STOP and await explicit owner review.**
