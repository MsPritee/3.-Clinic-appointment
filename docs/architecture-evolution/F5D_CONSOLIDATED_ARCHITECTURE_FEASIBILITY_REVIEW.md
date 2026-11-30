# F-5D — Consolidated F-5 Architecture Feasibility & Adversarial Security Review

**Mode: READ-ONLY RESEARCH AND FEASIBILITY REVIEW. No implementation, database connection, migration, test, benchmark, or Git mutation performed.**
**F-5 remains open. No architecture is approved. Batch 1 and all later implementation remain unauthorized.**

Labels: **REPOSITORY FACT** (directly observed in current source/migrations), **DOCUMENTED GUARANTEE** (authoritative version-specific source), **DESIGN INFERENCE** (reasoned consequence), **UNVERIFIED ASSUMPTION**, **NOT MEASURED**. Where a prior report's shorthand labels were CONFIRMED/INFERRED/UNKNOWN/NOT MEASURED, they are preserved in quotations and mapped to these categories.

---

## 1. Executive decision

**FINAL CLASSIFICATION: NOT VIABLE UNDER CURRENT CONSTRAINTS.**

No candidate architecture — hardened in-database (A), trusted broker (B), hybrid (C), or alternative topologies (D) — is proven to satisfy all eight F-5 invariants (F5-I1 … F5-I8). The decisive reasons are negative findings, not merely missing evidence:

1. **F5-I1 exact transaction binding is not achievable with the documented primitives under the current constraints.** PostgreSQL exposes transaction *identification* (`pg_current_xact_id_if_assigned()`, `pg_current_xact_id()`) but no SQL-visible, tamper-proof, transaction-bound authorization state. Binding a pre-existing record to a transaction requires a protected write (impossible in a READ ONLY transaction) or verified backend-local state (no core/contrib primitive found). `(DOCUMENTED GUARANTEE + REPOSITORY FACT)`
2. **F5-I2 incarnation binding cannot be derived from database state.** Physical restore duplicates it, logical restore discards it, and no core field or documented composite identifies an incarnation across PITR/clone/failover. An external authority is required, and none exists in the repository. `(DOCUMENTED GUARANTEE + REPOSITORY FACT)`
3. **F5-I4 context integrity fails today.** Caller-settable GUCs drive ~21-24 of ~28 policies, no `FORCE ROW LEVEL SECURITY`, and FastAPI self-signs HS256 JWTs with an in-process secret while holding all DB credentials. `(REPOSITORY FACT — verified this review)`
4. **F5-I5 complete access-path coverage is not achievable with SQLAlchemy events.** 15 access-path categories / 30+ sites exist; raw `driver_connection` and DBAPI traffic are outside every Python-side hook; PgBouncer transaction pooling breaks session state by design. `(REPOSITORY FACT + DOCUMENTED GUARANTEE)`
5. **F5-I8 recovery safety is unproven.** No DB-visible restore/failover event; provider events are best-effort/unordered; a signed generation token without trusted freshness is insufficient. `(DOCUMENTED GUARANTEE)`
6. **Full FastAPI compromise is defeated by no current or proposed in-database design.** Only a broker with genuinely independent principal authentication and per-principal DB identity could limit it, and that broker itself is an unproven, provider-dependent, high-complexity component with its own compromise mode. `(DESIGN INFERENCE)`

The hybrid (C) is the strongest *conceptual* direction but does not resolve the weaknesses — it **relocates** them between components (Section 10). Combining individually unproven mechanisms does not produce a proven boundary. **This review explicitly declines to manufacture a successful architecture.**

This is **not** a claim that F-5 can never be solved under any conceivable constraints; it is a finding that **under the currently established constraints** (shared runtime role, caller-settable GUCs, self-signed JWTs, no external authority, unknown provider, no approved recovery runbook, READ ONLY protection required) no candidate is viable.

---

## 2. Scope and repository baseline

- **REPOSITORY FACT** Root: `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1` (harness-advertised CWD contains only `.pytest_cache` and is not the code repo).
- **REPOSITORY FACT** Branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`; `git status --short` = 167 entries (60 modified tracked, 107 untracked); `git diff --cached --name-only` empty. Preserved unchanged.
- **REPOSITORY FACT** Alembic head `b5c100000001` (`backend/alembic/versions/b5c100000001_...py:24-25`; no later `down_revision`).
- **REPOSITORY FACT** Versions: SQLAlchemy `>=2.0.36,<2.2.0` (`backend/pyproject.toml:10`), FastAPI 0.115+, psycopg 3, PyJWT 2.10 (`pyproject.toml:6-19`). PostgreSQL assumptions: disposable PG 16.15; `postgres:17-alpine` in compose/CI (`docker-compose.yml:3`, `.github/workflows/ci.yml:16`); **production provider UNKNOWN** (`docs/security/STAGE4_SECURITY_REMEDIATION.md:1477`: no Render config in-repo).
- **REPOSITORY FACT** Research documents read this review: `F5U_PHASE1_AUTH_DB_INVESTIGATION.md` (208 lines), `F5_PHASE2_XID8_DESIGN_INVESTIGATION.md` (185), `F5_PHASE3_RECOVERY_AND_CONTEXT_ARCHITECTURE_RESEARCH.md` (225), `F5A_EXTERNAL_GENERATION_AUTHORITY_RECOVERY_BARRIER_RESEARCH.md` (216), `F5B_READ_ONLY_TRANSACTION_AUTHORIZATION_RESEARCH.md`, `F5C_COMPLETE_DATABASE_ACCESS_ENFORCEMENT_RESEARCH.md`. None accepts a candidate; all end NEEDS MORE RESEARCH / NOT READY.
- **REPOSITORY FACT** Key migrations: `f0a7c3b91e46` (ledger + getters), `f0a7c3b91e45` (session context), `a20000000001` (trusted primitives, membership + TTL), `a23b00000001` (caller-bound cleanup), `f0a7c3b91e4b` (definer ACL/search_path hardening), `a22g10000001` (trusted-user policies), `b4e7c2a91d38` (split membership policies + `is_active_clinic_admin` anomaly), `d9c2e4b17f60` (definer role, BYPASSRLS), `ec102d445fbc` (broad runtime CRUD + 26 RLS tables), `a6fc060e752a` (runtime role creation), `f0a7c3b91e4c` (`NO FORCE RLS`), `b5c100000001` (head).

### Verification performed this review (not relying on prior summaries)

| Claim | Direct evidence | Result |
|---|---|---|
| FastAPI self-signs HS256 with in-process secret | `backend/app/core/security.py:74` `jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)`, `:80` decode; dev default `config.py:76` | **REPOSITORY FACT — confirmed** |
| Only `session` pooling accepted | `config.py:72-75,125-145` rejects `transaction`/`statement`/unknown; production rejects empty | **REPOSITORY FACT — confirmed** |
| Exactly two authorization hooks, Session-level | `session.py:265` and `:274` `@event.listens_for(RLSSession, "after_begin")`; no other `listens_for` in `backend/app` | **REPOSITORY FACT — confirmed** |
| Nested transactions skipped by re-establishment | `session.py:285-286` `if getattr(transaction, "nested", False): return` | **REPOSITORY FACT — confirmed** |
| Independent AUTOCOMMIT cleanup connection | `session.py:210-218` `bind.connect().execution_options(isolation_level="AUTOCOMMIT")` | **REPOSITORY FACT — confirmed** |
| No FORCE RLS | only `f0a7c3b91e4c:58` `NO FORCE ROW LEVEL SECURITY`; FORCE appears in a test at `tests/test_stage4_functions.py:790` only | **REPOSITORY FACT — confirmed** |
| Readiness probes hard-coded unavailable | `health.py:293-300` `_probe_public`, `:303-310` `_probe_ledger` return `_UNAVAILABLE`; `/ready` at `:338-382` | **REPOSITORY FACT — confirmed** |

### Contradictions / tensions discovered between reports and current evidence

1. **Resolved earlier unknown (not a contradiction):** Phase 2 (`F5_PHASE2...md:49-50`) recorded "exact behavior of XID assignment in a read-only transaction" as UNKNOWN; F5A/F5B later established from `xid8funcs.c` that `pg_current_xact_id()` has no READ ONLY check on a primary and can consume an XID. This is a **progression**, and the current report uses the later, source-backed finding.
2. **Scope refinement:** F5U §7 (`F5U...md:77`) states raw SQL against a *protected table* exists only in `core/idempotency.py` (dead code). F5C's inventory found many more raw SQL *sites*, but most are definer calls, advisory locks, or diagnostics rather than direct protected-table DML. Both are correct at their respective scopes; the F5C inventory is the superset and is used here.
3. **Counting variance:** F5U §8 says "~21 of 28 policies" use caller-settable GUCs; F5C §4 says "~21-24 of ~28". Difference is counting method, not substance; both support the same conclusion.
4. **No material contradiction** affects any final decision. Every report agrees F-5 is open, no candidate accepted, no implementation authorized.

---

## 3. Summary of F-5 Phase 1, Phase 2 and Phase 3

**Phase 1 (F5U):** FastAPI self-signs HS256 JWTs with `settings.secret_key` (`security.py:42-83`, `:74`); no IdP/JWKS/issuer/audience. Runtime role inherits broad CRUD (`ec102d445fbc:93-106`); most policies caller-GUC-driven; no FORCE RLS; four trusted-getter policies (`a22g10000001:49-94`). Full FastAPI compromise can mint tokens and create genuine sessions via auth DB credentials. Function-only access would require a near-total ORM rewrite; external JWT verification and signed `xid8` both blocked. Verdict: no architecture selected. `(REPOSITORY FACT + DESIGN INFERENCE)`

**Phase 2 (xid8):** `xid8` binds a ledger row to a transaction **within one live, never-reinitialized cluster** (`pg_current_xact_id()` at write, `pg_current_xact_id_if_assigned()` at read). `xid8` uniqueness is scoped to "the life of an installation"; PITR/clone/XID reset can reissue XIDs. `system_identifier` is cluster lineage, not incarnation. Per-transaction writes are incompatible with READ ONLY. Session hooks are once-per-request, not per-transaction. Verdict: NEEDS MORE RESEARCH. `(DOCUMENTED GUARANTEE + DESIGN INFERENCE)`

**Phase 3:** No core PG field or composite identifies an incarnation; external generation authority + startup barrier required. READ ONLY prohibits ordinary writes, but `pg_current_xact_id()` can assign an XID on a primary; XID existence is not authorization. Current hooks are Session-level; raw Connection/Engine paths bypass them. Strongest direction = hybrid (authority + barrier + xid8 ledger + broker), unproven. Verdict: NEEDS MORE RESEARCH. `(DOCUMENTED GUARANTEE + REPOSITORY FACT)`

---

## 4. F-5A findings

- No core field/composite identifies a database incarnation; external authority whose generation advances outside the DB rollback domain is required. `(DOCUMENTED GUARANTEE)`
- Authoritative mechanisms provide only parts: RFC 9162 CT gives signed append-only **detection**, not synchronous rejection; TUF gives strictly increasing signed versions with rollback rejection; fencing (Chubby/ZooKeeper/etcd/Kleppmann) requires the **protected resource** to reject lower tokens on every access. `(DOCUMENTED GUARANTEE)`
- Repository has **no** external authority, no PITR/clone/failover runbook, no startup barrier, no orchestration; `/ready` is hard-coded 503. `(REPOSITORY FACT — verified)`
- Strongest authority model = owner-controlled control plane + TUF-style signed monotonic generation + append-only registry/witnesses + atomic fencing at resource + fail-closed barrier. Conditional on provider facts and operating discipline that are UNKNOWN. `(DESIGN INFERENCE)`
- **Critical distinction (F5A §5 / this review §11):** signed generation *integrity*, *monotonicity*, *freshness*, *anti-rollback*, and *incarnation identity* are not interchangeable. A signed chain alone does not prevent rollback. Verdict: NEEDS MORE RESEARCH / NOT READY.

---

## 5. F-5B findings

- No SQL-observable, transaction-bound, tamper-proof authorization state in PG 16/17 core, `pgcrypto`, or surveyed primary sources. GUCs caller-settable; `pg_stat_activity`/PID/XID are observational; C hooks (ProcessUtility/ExecutorStart/Xact/ResourceOwner) exist but are not SQL-facing and no core/contrib extension exposes verified authorization state. `(DOCUMENTED GUARANTEE)`
- `pgcrypto` provides `digest`/`hmac` but "No support for signing"; no `pgp_verify_sig`/asymmetric verifier. PG18+ OAuth validators are a connection-time framework, not a SQL verifier. `(DOCUMENTED GUARANTEE)`
- Exact transaction binding unproven; offline signed tokens have no central revocation (CrunchyData validator docs); RFC 8705/9449 sender-constraining not supported by core PG (bearer-only). `(DOCUMENTED GUARANTEE)`
- No READ ONLY transaction exists in the repository. Strongest partial = hardened SECURITY DEFINER verification + trusted broker + F5A freshness. Verdict: NEEDS MORE RESEARCH. `(REPOSITORY FACT + DESIGN INFERENCE)`

---

## 6. F-5C findings

- 15 access-path categories / 30+ concrete sites; authorization concentrated in two `after_begin` Session listeners. Raw Connection/DBAPI/CLI/worker/migration/test paths are hook-free. `(REPOSITORY FACT — verified)`
- `do_orm_execute` is ORM-only; `before_cursor_execute` is the broadest SQLAlchemy choke point but cannot see raw `driver_connection` traffic; PgBouncer transaction mode breaks session state by design. `(DOCUMENTED GUARANTEE)`
- **0 paths** have proven coverage of all six F-5C invariants; ORM paths have partial caller-trust-dependent coverage.
- Strongest candidate = hybrid broker + restricted roles + SECURITY DEFINER + lifecycle hooks + F-5A; unproven. Verdict: NEEDS MORE RESEARCH / NOT VIABLE as configured. `(DESIGN INFERENCE)`

---

## 7. Current architecture and threat model

**Current enforcement chain:** `get_request_db` (`deps.py:82-166`) requires JWT `sid`+`ctx` + `cf_ctx` cookie, calls `app.begin_request_context` (`:130-133`), replays GUCs, yields Session; `get_clinic_context` (`:283-299`) → `resolve_clinic` (active membership `tenancy.py:150-158`, GUC set `:168`, ledger binding `:203-207`). Teardown rolls back and cleans up via independent AUTOCOMMIT connection. Ledger key = `(backend_pid, pg_postmaster_start_time(), nonce)` with TTL ≤5 min (user/clinic) / 15 min (public). `(REPOSITORY FACT)`

**Adversaries (as defined):**

| Adversary | Capability | Current exposure |
|---|---|---|
| A — arbitrary SQL as `clinicflow_app` | Set GUCs, call granted functions, forge args, replay, trigger tx boundaries | **CONFIRMED** can set `app.current_*`, call definer helpers, read tenant tables via broad CRUD; cross-clinic access likely (`F5U §13`) |
| B — full FastAPI compromise | Mint HS256 JWTs, create sessions, issue SQL via all DB credentials, manipulate claims | **CONFIRMED** not prevented — secret + all DSNs in process (`config.py:44-87`, `security.py:74`); can create genuine sessions via auth DB (F5U §4) |
| C — broker compromise | Control the broker if introduced | **UNVERIFIED ASSUMPTION** — no broker exists; containment depends on per-principal roles/network isolation (unproven) |
| D — superuser compromise | PostgreSQL superuser | **CONFIRMED** residual — bypasses RLS/definers entirely; no in-DB control constrains it |
| E — recovery/infrastructure compromise | Trigger restore/clone/failover | **UNVERIFIED ASSUMPTION** — no authority/barrier; stale state likely accepted from DB alone |

---

## 8. Candidate A — Hardened in-database authorization

**Design:** RLS + restricted runtime roles + dedicated authorization roles + SECURITY DEFINER + protected context storage + transaction-bound ledger + DB-side membership/generation verification + extension state if needed.

**Can it eliminate caller-settable identity trust?** **NOT PROVEN.** To do so the runtime role must lose direct table access and all identity must be re-derived server-side. Current repo does the opposite (broad CRUD `ec102d445fbc:93-106`; GUC policies; no FORCE RLS). A redesigned least-privilege definer layer could improve this, but the definer's own argument validation and the BYPASSRLS owner remain trust anchors. `(REPOSITORY FACT + DESIGN INFERENCE)`

**Challenge results:**

| Challenge | Result | Evidence |
|---|---|---|
| Exact transaction binding | **NOT PROVEN** | No SQL-visible tamper-proof tx state; XID is identification only (F5B §§5,12) |
| Read-only transaction authorization | **NOT PROVEN** | Ledger write impossible in READ ONLY; XID assignment possible but not authorization (F5B §4; `xid8funcs.c`) |
| Arbitrary SQL under runtime role | **PARTIAL** | Definer ledger identity protected; GUC policies forgeable |
| Direct table access | **NOT PROVEN** | Requires role/grant redesign; current broad CRUD |
| GUC forgery | **NOT PROVEN** | Any SQL role can set two-part GUCs (PG docs runtime-config-custom) |
| SECURITY DEFINER misuse | **PARTIAL** | Hardening documented (`f0a7c3b91e4b:60-72,86-87`), but `is_active_clinic_admin` ownership anomaly (`a21a00000001:28-29`) |
| Raw DBAPI access | **NOT PROVEN** | DB-side roles/RLS can constrain, but shared role cannot distinguish principals |
| Connection reuse | **PARTIAL** | Transaction-local GUCs cleared; session state not under transaction pooling |
| Transaction pooling | **NOT PROVEN** | Session state unreliable by design (PgBouncer config) |
| PITR / restore | **NOT PROVEN** | DB-internal generation rolls back with DB (F5A §§2,9) |
| Full FastAPI compromise | **NOT PROVEN** | Shared credentials remain usable |
| Superuser compromise | **NOT VIABLE** | Superuser bypasses all in-DB controls (residual) |

**Minimum privileges for a secure design (DESIGN INFERENCE):** runtime role with *no* direct DML on tenant tables; access only via narrowly scoped SECURITY DEFINER functions (pinned `search_path`, `pg_temp` last, `REVOKE PUBLIC`, selective EXECUTE, re-derived identity, STABLE/side-effect-free); FORCE RLS as defense-in-depth; dedicated per-function roles. **Database-side trusted generation freshness cannot be obtained from rollbackable local state** — it requires an external comparison at the resource boundary (F5A §9).

**Verdict for A: NOT VIABLE (cannot satisfy F5-I1, F5-I4, F5-I8; superuser residual).**

---

## 9. Candidate B — Trusted authorization broker

**Design:** broker controls every protected connection; independently authenticates principals; per-principal DB identity; restricted roles; owns SQL forwarding, pooling, worker/CLI integration, credential custody, generation verification, stale-process fencing, fail-closed behavior.

**Challenge results:**

| # | Question | Result | Evidence / reasoning |
|---|---|---|---|
| 1 | FastAPI connect directly? | **Must be revoked** | Today yes (`config.py:44-70`); design requires removing direct credentials |
| 2 | Worker bypass? | **Must be revoked** | Today yes (`worker.py:67-71,97-101`) |
| 3 | CLI/maintenance bypass? | **Must be revoked** | Today yes (`cli.py:71-73`) |
| 4 | Independent principal auth? | **NOT PROVEN** | Cloud SQL IAM / Azure Entra do per-principal DB identity (docs); PgBouncer `auth_query`/RDS Proxy handle DB credentials, not end-user membership |
| 5 | Prevent arbitrary SQL selecting another clinic? | **PARTIAL** | Per-principal DB identity + no direct app credentials can constrain; SQL forwarded to DB still needs RLS/role enforcement |
| 6 | Bind authorization to exact DB transaction? | **NOT PROVEN** | Broker owns a session, not a DB transaction identity; no documented binding primitive |
| 7 | Prevent replay across connections? | **PARTIAL** | Connection ownership helps; core PG bearer-only, RFC 8705/9449 sender-constraining not in PG |
| 8 | Enforce membership revocation? | **PARTIAL** | Broker can check live at request time; delay bounded by check cadence; UNKNOWN quantified |
| 9 | Reject stale DB generations? | **PARTIAL / conditional** | Only if broker verifies against external authority and resource rejects lower generation (F5A fencing) |
| 10 | Stale broker fencing? | **NOT PROVEN** | Requires authority fencing; none exists |
| 11 | Transaction pooling? | **PARTIAL** | Broker can own physical connections; DB-side state still needed |
| 12 | Broker unavailable? | **DESIGN INFERENCE** fail-closed must be built; no current behavior |
| 13 | Broker fully compromised? | **UNVERIFIED / high impact** | Broker holds credentials and can impersonate principals unless per-principal roles + network isolation constrain it |

**Genuine boundary vs proxy:** a broker that forwards FastAPI-supplied identity claims is **not** a boundary. It must independently authenticate the principal and hold credentials the app cannot use. Cloud SQL IAM (`docs.cloud.google.com/sql/docs/postgres/iam-authentication`) and Azure Entra (`learn.microsoft.com/.../security-entra-concepts`) are documented per-principal DB identity; PgBouncer/RDS Proxy are credential brokers. Provider availability for the target deployment is **UNKNOWN**.

**Verdict for B: NOT PROVEN / NOT VIABLE under current constraints** (no broker exists; cannot bind exact transaction; broker compromise mode unresolved; provider facts UNKNOWN).

---

## 10. Candidate C — Hybrid

**Components and analysis:**

| Component | Responsibility | Trusted inputs | Output | Failure / bypass | Compromise impact | Dependencies |
|---|---|---|---|---|---|---|
| Broker | Own connections, auth principal | Credentials, external authority gating | Per-principal DB session | Forwards app claims if not independent; app direct creds bypass | Impersonation, all tenant data | Provider, network isolation |
| Per-principal DB identity | Distinguish principals at DB | Broker-issued identity | DB role/session identity | Shared role defeats it | Cross-tenant access | Provider IAM/Entra |
| Restricted DB roles | Remove direct table access | Grants from migrations | Least-privilege access | Superuser; grant drift | Data exposure | Correct migrations |
| SECURITY DEFINER verification | Re-derive identity/context | Protected state, current XID | Verified context | Forged args if trusted; stale generation | Context forgery | Definer custody |
| Session/Connection hooks | Lifecycle cleanup/replay | `session.info`, GUCs | Replayed context | Raw DBAPI bypass; tx pooling | Stale context | SQLAlchemy path coverage |
| External generation authority | Monotonic generation | Owner control, signed chain | Generation value | No freshness check; offline tokens | Stale generation accepted | HA authority, keys |
| Recovery barrier | Block stale traffic | Authority verdict | Traffic gate | Direct DB bypass; provider events | Stale state accepted | Orchestration |
| Live membership | Revocation | Directory/membership store | Allow/deny | Cached claims; authority outage | Revoked access | Freshness policy |

**Circular trust dependencies (DESIGN INFERENCE):**
1. Broker trusts app-supplied user identity → app compromise impersonates.
2. DB trusts broker-supplied GUCs that arbitrary SQL can modify → context forgery.
3. Broker trusts a restored DB's generation value → stale generation accepted.
4. External authority trusts an app process that can mint its own claims → generation forgery.
5. Connection hooks assume all paths traverse SQLAlchemy → raw DBAPI bypass.
6. SECURITY DEFINER assumes arguments cannot be forged → identity forgery.
7. Signed generation tokens accepted without freshness verification → rollback accepted.

**Does the hybrid resolve them or move them?** It **moves** them. Every component still has an untrusted input and an unverified boundary; no component independently establishes F5-I1 (exact transaction binding) or F5-I2 (fresh incarnation) with the documented primitives. Multiple partial checks do not compose into a proven boundary. **Verdict for C: NOT PROVEN / strongest conceptual direction, but NOT VIABLE under current constraints.**

---

## 11. Candidate D — Alternative architectures

| Alternative | Addresses | Does NOT address | Threat model | Cost / provider / recovery / residual |
|---|---|---|---|---|
| Database-per-clinic | Tenant isolation (I3) by physical separation | I1 transaction binding, I2 incarnation within each DB, read-only binding | App/admin with credentials to a DB can still forge context | Very high ops; provider-dependent; restores still need generation; N databases to fence |
| Separate credentials per principal | Reduces shared-credential blast radius (B compromise) | I1/I2/I8; SQL forgery within a principal's grants | Compromised principal credential | Provider IAM/Entra; many roles; revocation/rotation |
| Separate schemas + restricted roles | Partial I3/I4 | I1/I2/I5 raw paths, superuser | Role compromise | Moderate; still caller-settable GUCs unless redesigned |
| Trusted query execution service | Can constrain query shapes; central audit | I1 exact binding, I2 freshness, I8 recovery | Service compromise | Function-only rewrite cost (F5U §10); definer privilege concentration |
| PostgreSQL extensions (backend-local state) | Potential I1 if verified state existed | Availability/compatibility unproven; no extension found | Extension/user privilege | Provider support UNKNOWN; no core/contrib primitive identified — do not assume existence |
| Independent authorization service | Central policy + revocation | I1/I2 without authority + resource fence | Service compromise | New HA service; must be resource-side enforced |
| Strongly isolated tenant DB instances | Strong I3 | I1/I2/I8 per instance; cross-instance consistency | Infra/operator compromise | Highest cost; per-instance recovery generation |
| Managed DB security features | Some IAM auth, audit | No DB-visible restore event; no tx-bound context | Provider compromise | AWS events best-effort/unordered (F5A §12); UNKNOWN provider |
| Hardware-backed signing authority | Key custody for generation provenance | Freshness/fencing at resource; I1 | Key/authority compromise | HSM/KMS docs support non-extractable keys; owner decision open |
| External monotonic generation registry | Monotonicity + anti-rollback provenance | Must be enforced at resource; detection ≠ prevention | Authority/registry compromise | TUF/CT docs; witnesses required; UNKNOWN operator capacity |

**Verdict for D: alternatives reduce individual attack surfaces but none satisfies all invariants; no alternative is recommended as a standalone solution.**

---

## 12. Cross-candidate adversarial attack review

Per attack: preconditions, path, expected, blocked?, evidence, residual, mitigation.

### 12.1 Transaction attacks

| Attack | Preconditions | Path | Blocked? | Evidence | Residual risk | Required mitigation |
|---|---|---|---|---|---|---|
| Reuse auth from tx A in tx B | Context replayable | Both txs share backend/GUC or ledger row within TTL | **No (A/B/C/D)** | `session.py:265-271` replays `session.info`; ledger key has no XID | High | Transaction-bound verified state (none proven) |
| Replay capability across two connections | Capability captured | Second connection uses same value | **No (A/C); Partial (B)** | GUC/ledger bearer values; PG bearer-only | High | Sender-constrained or single-use (unproven for DB) |
| Reuse after commit | Mid-request commit common | New tx replays stale `rls_context` | **No** | `session.py:253-257,265-271`; commits in `booking.py` etc. | High | Per-tx re-derivation |
| Reuse after rollback | GUCs tx-local vanish, info persists | Next `after_begin` re-applies | **No** | `set_config(...,true)` semantics + hook | High | Clear `session.info` on rollback |
| Reuse after savepoint rollback | Nested hook skipped | Context from outer tx retained | **No** | `session.py:285-286` | Medium | Nested-aware handling |
| Protected query before context init | Raw path | `engine.connect()`/`driver_connection` | **No** | F5C inventory §4-5 | High | DB-side enforcement on every path |
| Implicit tx before hook | autobegin | Hook fires only when connection begins tx | **No** | SQLAlchemy 2.0 autobegin docs | Medium | Per-statement gate (`before_cursor_execute`) |

### 12.2 Identity attacks

| Attack | Blocked? | Evidence | Residual | Mitigation |
|---|---|---|---|---|
| Forge GUC values | **No (A); Partial (B/C)** | PG custom GUC docs; no FORCE RLS (`f0a7c3b91e4c:58`) | High | Remove GUC as trust source |
| Forged definer args | **Partial** | Definer helpers re-read membership (`b5:60-94`) but some args caller-derived (`b4e7c2a91d38:105,117,122,133`) | Medium | Re-derive all identity server-side |
| Change clinic/user/role | **No** | GUC-driven policies | High | Independent identity + definer verification |
| Replay old auth record | **No** | Ledger TTL within live backend | High | Generation/XID binding |
| Use revoked membership | **Partial** | `tenancy.py:150-158`, `a20000000001:212-219`; in-flight tx may continue ≤ TTL | Medium | Live per-statement membership check |
| Valid capability after scope change | **No** | Offline tokens non-revocable (F5B §12) | Medium | Short TTL + online introspection |

### 12.3 Access-path attacks

| Attack | Blocked? | Evidence | Residual | Mitigation |
|---|---|---|---|---|
| `Session.execute(text())` | **No (ORM hooks)** | `do_orm_execute` ORM-only (SQLAlchemy docs) | High | `before_cursor_execute` gate + DB-side RLS |
| `engine.connect()` / `engine.begin()` | **No today** | No Connection/Pool listeners in `backend/app` (verified) | High | Connection-level hooks + DB roles |
| DBAPI / `driver_connection` | **No** | SQLAlchemy FAQ: raw driver connection; events don't cover it | High | Remove direct DB credentials (broker) |
| Worker / CLI / maintenance | **No today** | `worker.py:67-71`, `cli.py:71-73` | High | Broker-owned or least-privilege roles |
| Health probes | **No (but no tenant data)** | `health.py:243-273` | Low | Keep catalog/read-only |
| Migration execution | **No** | `alembic/env.py:41-53`, admin role BYPASSRLS definer | Low (trusted path) | Separate migration credentials/audit |
| Alternate engines | **No** | 4 engines, no Connection hooks | High | Install hooks on all engines |

### 12.4 Recovery attacks

| Attack | Blocked? | Evidence | Residual | Mitigation |
|---|---|---|---|---|
| PITR to older snapshot | **No** | No generation authority/barrier; XID may be reissued (PG docs) | Critical | External authority + barrier + resource-side rejection |
| Physical/logical restore, clone | **No** | DB-internal state restored/duplicated (F5A §6) | Critical | Generation advance out-of-band |
| Replica promotion / failover | **No** | No DB-visible event; provider events best-effort | Critical | Coordinator-enforced generation |
| Emergency XID reset | **No** | `pg_resetwal -x/-e` (PG docs) | Critical | Generation binding |
| Coordinator outage | **UNKNOWN (design fail-closed)** | F5A §8 crash windows | High | Deny on PENDING/unverified |
| Recovery interrupted before barrier | **UNKNOWN** | F5A §8 windows 3→4,7→8 | High | Compare DB copy to authority every access |
| Stale app/broker process | **No today** | No re-attestation | High | Authority rejection on every protected access |
| Infrastructure migration duplicating state | **UNKNOWN** | Owner decision per migration (F5A §6 event 10) | High | Classify and advance generation |

**Overall (CONFIRMED):** the attack review finds **no candidate that blocks the transaction, identity, access-path, and recovery attack classes simultaneously**. The recovery class is uniformly unblocked.

---

## 13. External generation authority feasibility (F5A reassessment)

| Property | Status | Evidence / limit |
|---|---|---|
| Owner-controlled identity | **NOT ESTABLISHED** | Owner decisions open; no key custody decision (`F5A §2`) |
| Monotonic generation | **PARTIAL (design)** | TUF versions MUST NOT decrease (TUF spec) — provenance only |
| Anti-rollback | **PARTIAL (design)** | Requires resource-side rejection of lower tokens (fencing docs) |
| Trusted freshness verification | **NOT PROVEN** | No DB-visible event; signed chain alone insufficient |
| Append-only evidence | **PARTIAL** | RFC 9162 CT = detection, "logs do not prevent misissuance"; witnesses needed |
| Witness independence | **UNVERIFIED ASSUMPTION** | Witness protocol exists (C2SP); no deployment |
| Resource-boundary enforcement | **NOT ESTABLISHED** | Must reject lower generation on every access; not in repo |
| Mandatory recovery barrier | **NOT ESTABLISHED** | No orchestration; `/ready` is not a security barrier |
| Stale process fencing | **NOT ESTABLISHED** | No authority/lease |
| Fail-closed coordinator outage | **DESIGN INFERENCE only** | PENDING denies; untested |

**Answers to F5D §11 questions:**
1. Can a restored DB prove it is latest generation? **No** — only external comparison at resource boundary can.
2. Can an app process independently verify freshness? **No** (as designed) — app can mint its own claims; needs external verifier/authority.
3. Can arbitrary SQL bypass the check? **Yes** unless enforced at the resource/definer with no caller-controlled input.
4. Can a running broker use stale cached generation? **Yes** without re-attestation/lease.
5. Network partition? **Must fail closed** (deny service); design inference, untested.
6. How detect recovery if provider emits no reliable event? **Only out-of-band owner/coordinator procedure** — the provider cannot be assumed.
7. Is a mandatory external recovery orchestrator required? **Yes** (DESIGN INFERENCE) for barrier + generation advance.

**Critical distinction:** signed integrity ≠ monotonicity ≠ freshness ≠ anti-rollback ≠ incarnation identity. Only a resource-side, freshness-checked generation check addresses F5-I8; none exists. **Verdict: NOT PROVEN.**

---

## 14. Exact transaction binding feasibility (F5B reassessment)

| Mechanism | Identification | Authorization | Replay prevention | Binding | Verdict |
|---|---|---|---|---|---|
| `xid8` (`pg_current_xact_id_if_assigned`) | Yes (top-level XID, no write) | No | No | Within live cluster only | NOT PROVEN |
| `pg_current_xact_id()` | Yes (assigns XID, legal in READ ONLY on primary) | No | No | No | NOT PROVEN |
| Transaction-local state (`set_config(...,true)`) | No | No | No | Caller-settable | NOT VIABLE |
| Extension-internal state | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | NOT PROVEN (no primitive found) |
| SECURITY DEFINER verification | Reads current XID | Verifies pre-existing context | Depends on protected state | No binding created | PARTIAL |
| Single-use capability | n/a | Requires consumption (write) | In-database unproven | No | NOT PROVEN |
| Broker connection ownership | Per-connection | Broker-side | Partial | Not exact DB transaction | PARTIAL |
| Sender-constrained auth (RFC 8705/9449) | Per TLS key/proof | Yes at HTTP layer | Yes for tokens | Not supported by core PG | NOT PROVEN for DB |
| READ ONLY semantics | High-level restriction only | No | No | No | NOT VIABLE as security boundary |

**CONFIRMED:** no candidate binds authorization to the exact current PostgreSQL transaction without an ordinary protected write or verified backend-local state. Transaction *identification* is achievable; transaction *authorization*, *capability authenticity*, *replay prevention*, *transaction binding*, and *incarnation binding* are distinct and none is proven. **Verdict: EXACT TRANSACTION BINDING IS NOT PROVEN.**

---

## 15. Complete access-path feasibility (F5C reassessment)

| Path category | A: In-DB | B: Broker | C: Hybrid | D: Alternatives | Evidence |
|---|---|---|---|---|---|
| ORM requests | Partial | Partial | Partial | Varies | `deps.py:82-166`; hooks on RLSSession |
| Raw Session SQL | Partial | Requires broker | Partial | Varies | `do_orm_execute` ORM-only |
| Raw Connection | No today | Yes if creds removed | Conditional | Varies | No Connection hooks (verified) |
| Direct DBAPI | No | Yes if creds removed | Conditional | Varies | `driver_connection` outside events |
| Workers | No today | Yes if owns | Conditional | Varies | `worker.py:67-71,97-101` |
| Scheduled tasks | n/a (none exist) | n/a | n/a | n/a | No scheduler in repo |
| CLI | No today | Yes if owns | Conditional | Varies | `cli.py:71-73` |
| Authentication | Partial | Broker can own | Conditional | Varies | Multiple auth Sessions |
| Health/readiness | No (diagnostics only) | Probe path | Probe path | Varies | `health.py:293-310,338-382` |
| Migrations | Admin path | Admin path | Admin path | Varies | `alembic/env.py:41-53` |
| Tests | Plain sessions | n/a | n/a | n/a | `conftest.py:263-268` |
| Maintenance | No today | Yes if owns | Conditional | Varies | TRUNCATE/DDL |
| Plain `get_db` | No | Requires broker | Conditional | Varies | `session.py:590-601` |
| Async paths | None discovered | n/a | n/a | n/a | No asyncpg/AsyncSession |

**CONFIRMED:** no candidate achieves complete coverage today. Broker-based designs can *centrally* cover more paths only if FastAPI/workers/CLI are stripped of direct credentials — a deployment change not present in the repository. SQLAlchemy event coverage alone is explicitly insufficient. **Verdict: COMPLETE ACCESS-PATH COVERAGE IS NOT PROVEN.**

---

## 16. Membership revocation and full FastAPI compromise

**Membership revocation (per candidate):**

| Candidate | Current membership verification | Max delay | In-flight tx? | Cached claims? | Authority unavailable? |
|---|---|---|---|---|---|
| A | `tenancy.py:150-158`, `a20000000001:212-219`, `b5:60-94` | Bounded ≤5 min TTL (`a20000000001:245-249`); statement-granular under READ COMMITTED (`b5:16-17`) | **Yes** may continue | TTL-bounded ledger | N/A (DB-local) |
| B | Broker live check | UNKNOWN (check cadence) | Depends on broker | Possible if cached | Must fail closed (UNTESTED) |
| C | Broker + definer | UNKNOWN | Yes unless gated | Possible | Fail closed (design) |
| D | Varies | UNKNOWN | Likely | Likely | UNKNOWN |

**CONFIRMED:** revocation is not immediate in any candidate; the maximum delay is not quantified or accepted by an owner for a broker design. Offline signed tokens have no central revocation (F5B §12). **F5-I7 is PARTIAL / not fully proven.**

**Full FastAPI compromise:**

| Question | Answer | Evidence |
|---|---|---|
| Mint valid user JWTs? | **Yes** | `security.py:74`; no iss/aud; HS256 secret in process |
| Create sessions for arbitrary users? | **Yes (INFERRED end-to-end)** | Auth DB credentials + F1/F9 (`d9c2e4b17f60:86-102`, `f0a7c3b91e45:93-172`) |
| Access all tenant data via shared DB creds? | **Yes (likely)** | Broad CRUD + forgeable GUC policies (F5U §14) |
| Ask broker to impersonate a principal? | **Yes if broker trusts app claims** | UNVERIFIED ASSUMPTION — no broker exists |
| Does independent principal auth prevent this? | **Only if genuinely independent** | Cloud SQL IAM / Entra per-principal identity (docs); requires removing app creds |
| What remains possible even with broker? | Broker compromise → impersonation; app-controlled valid sessions within broker policy; superuser | DESIGN INFERENCE |

**CONFIRMED:** no current design resists full FastAPI compromise. A genuine broker with per-principal DB identity is the only direction that materially limits it, and that is unproven in this deployment. **Do not claim protection.**

---

## 17. Architecture comparison matrix

Labels: **PROVEN / PARTIAL / NOT PROVEN / NOT VIABLE / UNKNOWN**.

| Security property | A: In-database | B: Broker | C: Hybrid | D: Alternatives |
|---|---|---|---|---|
| Exact transaction binding | NOT PROVEN | NOT PROVEN | NOT PROVEN | NOT PROVEN |
| Incarnation binding | NOT PROVEN | PARTIAL (needs authority) | PARTIAL (needs authority) | UNKNOWN |
| Arbitrary SQL forgery resistance | PARTIAL | PARTIAL | PARTIAL | PARTIAL |
| Cross-connection replay resistance | NOT PROVEN | PARTIAL | PARTIAL | UNKNOWN |
| Raw DBAPI coverage | NOT PROVEN | PARTIAL (if creds removed) | PARTIAL | UNKNOWN |
| Complete access-path coverage | NOT PROVEN | PARTIAL | PARTIAL | NOT PROVEN |
| Live membership revocation | PARTIAL (≤TTL) | PARTIAL (delay UNKNOWN) | PARTIAL | UNKNOWN |
| Full FastAPI compromise resistance | NOT PROVEN | PARTIAL (if independent) | PARTIAL | UNKNOWN |
| Stale process fencing | NOT PROVEN | NOT PROVEN | PARTIAL (design) | UNKNOWN |
| PITR/restore/clone safety | NOT PROVEN | PARTIAL (needs authority) | PARTIAL (needs authority) | UNKNOWN |
| Transaction pooling compatibility | PARTIAL | PARTIAL | PARTIAL | UNKNOWN |
| Fail-closed behavior | PARTIAL | PARTIAL (design) | PARTIAL (design) | UNKNOWN |
| Provider independence | PARTIAL (PG-native) | NOT PROVEN | NOT PROVEN | NOT PROVEN |
| Operational complexity | Medium/high | Very high | Very high | Very high |
| Proven against F-5 invariants | **NOT VIABLE** | **NOT VIABLE** | **NOT VIABLE** | **NOT VIABLE** |

---

## 18. Invariant satisfaction matrices

### Candidate A — Hardened in-database

| Invariant | Evidence of satisfaction | Counterexample or bypass | Status |
|---|---|---|---|
| F5-I1 Exact transaction binding | XID readable via `if_assigned` | No tamper-proof binding; XID is identification only | **NOT PROVEN** |
| F5-I2 Incarnation binding | None | Restore/clone duplicates DB state; no core field | **NOT PROVEN** |
| F5-I3 Tenant isolation | RLS + definer getters (4 policies) | Caller-GUC policies; broad CRUD (`ec102d445fbc:93-106`) | **PARTIAL** |
| F5-I4 Context integrity | Ledger proof validation | GUC forgery; no FORCE RLS | **NOT PROVEN** |
| F5-I5 Complete access-path coverage | RLS applies DB-wide in principle | Raw DBAPI uses shared role; hooks Session-only | **NOT PROVEN** |
| F5-I6 Lifecycle isolation | Tx-local GUCs; TTL | Nested tx skipped (`session.py:285-286`); info replay | **PARTIAL** |
| F5-I7 Revocation | Membership checks in definer helpers | In-flight tx ≤ TTL; statement-granular | **PARTIAL** |
| F5-I8 Recovery safety | None | DB-internal generation rolls back | **NOT VIABLE** |

### Candidate B — Trusted broker

| Invariant | Evidence of satisfaction | Counterexample or bypass | Status |
|---|---|---|---|
| F5-I1 Exact transaction binding | Broker owns session | Per-connection, not exact DB transaction | **NOT PROVEN** |
| F5-I2 Incarnation binding | Broker can hold generation (design) | No authority/fence; restored DB accepted | **PARTIAL** |
| F5-I3 Tenant isolation | Per-principal DB identity (Cloud SQL/Entra docs) | Broker forwarding app claims; shared role today | **PARTIAL** |
| F5-I4 Context integrity | Broker controls GUCs | Arbitrary SQL under shared role; broker compromise | **PARTIAL** |
| F5-I5 Complete access-path coverage | Central connection ownership | FastAPI/worker/CLI direct creds today | **PARTIAL** |
| F5-I6 Lifecycle isolation | Broker-managed sessions | Pool reuse; transaction pooling | **PARTIAL** |
| F5-I7 Revocation | Broker live check | Delay UNKNOWN; cached claims | **PARTIAL** |
| F5-I8 Recovery safety | Broker can check authority (design) | No authority/barrier; stale broker | **NOT PROVEN** |

### Candidate C — Hybrid

| Invariant | Evidence of satisfaction | Counterexample or bypass | Status |
|---|---|---|---|
| F5-I1 Exact transaction binding | Layers of verification | No component creates binding; relocates weakness | **NOT PROVEN** |
| F5-I2 Incarnation binding | External authority + DB replica (design) | Freshness unverified; DB replica rolls back | **PARTIAL** |
| F5-I3 Tenant isolation | Per-principal identity + RLS | Circular trust; app claims | **PARTIAL** |
| F5-I4 Context integrity | Definer verification | Forged GUCs/args at multiple boundaries | **PARTIAL** |
| F5-I5 Complete access-path coverage | Broker + hooks + DB | Raw DBAPI; hooks assume SQLAlchemy | **PARTIAL** |
| F5-I6 Lifecycle isolation | Hooks + broker | Nested tx; pool reuse; tx pooling | **PARTIAL** |
| F5-I7 Revocation | Broker + definer live checks | Delay UNKNOWN; in-flight tx | **PARTIAL** |
| F5-I8 Recovery safety | Authority + barrier (design) | Crash windows; direct DB bypass; no barrier in repo | **NOT PROVEN** |

### Candidate D — Alternatives

| Invariant | Evidence of satisfaction | Counterexample or bypass | Status |
|---|---|---|---|
| F5-I1 Exact transaction binding | None | No primitive in any alternative | **NOT PROVEN** |
| F5-I2 Incarnation binding | Registry/authority provenance | No resource-side freshness | **PARTIAL** |
| F5-I3 Tenant isolation | DB-per-clinic / per-principal creds | Admin/superuser; app with DB-wide creds | **PARTIAL** |
| F5-I4 Context integrity | Independent auth services | App claims; in-DB GUCs | **PARTIAL** |
| F5-I5 Complete access-path coverage | Trusted query service | Migration/admin paths; DBAPI | **PARTIAL** |
| F5-I6 Lifecycle isolation | Per-instance isolation | Pool reuse within instance | **PARTIAL** |
| F5-I7 Revocation | Central policy service | Cached claims; propagation delay | **UNKNOWN** |
| F5-I8 Recovery safety | External registry + fencing (design) | Per-instance restores still need authority | **NOT PROVEN** |

**Rule applied:** a candidate cannot be declared viable if any mandatory invariant is NOT PROVEN / NOT VIABLE. **All four candidates fail this rule on F5-I1 (and F5-I8 for A/C/D).** No invariant was silently waived.

---

## 19. Provider and operational dependencies

**UNVERIFIED ASSUMPTION** — production provider unknown. Must be confirmed before any design acceptance:

1. Whether the provider supports per-principal DB identity (Cloud SQL IAM / Azure Entra style) or only shared-role credentials.
2. Whether any JWT/asymmetric signature verifier is available in-DB (`pgcrypto` is HMAC-only; pgjwt HMAC-only, deprecated on PG17 — `supabase.com/docs/guides/database/extensions/pgjwt`).
3. Whether orchestration can enforce a pre-traffic barrier for API, worker, CLI, and migration processes.
4. Whether recovery operations advance generation out-of-band; no DB-visible restore event (AWS events best-effort/unordered; Neon hides branch switching).
5. Connection pooling mode (repo requires `session`; production mode UNKNOWN; `health.py:313-321` only checks declaration).
6. HA and custody of an external authority + signing keys (owner decision open).
7. Operational capacity of a small team for control plane + registry/witness + broker (INFERRED unlikely; NOT MEASURED).

**NOT MEASURED:** all performance and cost figures (per-statement definer/RLS checks, authority round trips, broker latency, pool fragmentation, recovery barrier duration). No benchmarks were run and none are asserted.

---

## 20. Unresolved risks

1. **Exact transaction binding** — no primitive without protected write or verified backend-local state.
2. **Incarnation freshness** — no trusted freshness check; restored DB may accept stale authorization.
3. **Context integrity under arbitrary SQL / full app compromise** — caller-settable GUCs, self-signed JWTs, shared DB credentials.
4. **Complete access-path coverage** — raw DBAPI outside all Python hooks; transaction pooling invalidates session state.
5. **Broker trust model** — independent authentication and per-principal DB identity unproven; broker compromise unresolved.
6. **Revocation delay** — unbounded/unaccepted for broker designs; offline tokens non-revocable.
7. **Provider/extension facts** — all UNKNOWN; free-first and small-team feasibility NOT MEASURED.
8. **Superuser residual** — accepted or not is an owner decision; no in-DB control constrains it.

---

## 21. Required owner decisions

1. Accept/reject that F5-I1 exact transaction binding is not achievable under current constraints; if required, authorize research into a verified backend-local or extension primitive.
2. Own and operate (or explicitly reject) an external generation authority; decide generation model (TUF-style signed versions, registry/witness, both) and signing-key custody.
3. Select a provider and confirm the provider prerequisites in §19.
4. Decide broker vs in-database enforcement; if broker, authorize removing direct DB credentials from FastAPI/workers/CLI.
5. Define the maximum acceptable membership revocation delay and the authority-outage fail-closed policy.
6. Define recovery runbook that advances generation on every event in F5A §6, with dual control/audit.
7. Accept or explicitly accept-as-risk the superuser-compromise residual.
8. Authorize or reject any future implementation design and independent verification tests.

---

## 22. Final feasibility decision

**Allowed conclusions:** FEASIBLE / CONDITIONALLY FEASIBLE / NEEDS MORE RESEARCH / NOT VIABLE UNDER CURRENT CONSTRAINTS.

**SELECTED: NOT VIABLE UNDER CURRENT CONSTRAINTS.**

Rationale: this is stronger than NEEDS MORE RESEARCH because the blocking issues are **negative findings**, not merely gaps in evidence — F5-I1 is not achievable with the documented primitives under the current role/GUC/READ ONLY constraints; F5-I2 cannot be derived from database state; F5-I4 fails in the current architecture; F5-I5 cannot be closed by Python-side events; F5-I8 is unproven and the required authority/barrier does not exist. It is not CONDITIONALLY FEASIBLE because the conditions would require *changing the constraints themselves* (per-principal DB identity, no shared app credentials, external authority with resource-side fencing, universal barrier), which is a new architecture and deployment, not an owner parameter choice within the current design. A future review may re-open F-5 after those constraints change and are verified — this review does not authorize that work.

**Answers to F5D §18 questions:**

1. Any candidate proven to satisfy all eight invariants? **No.**
2. Exact transaction binding possible under current constraints? **No** — identification yes, binding no.
3. Caller-settable GUCs eliminated as a trust dependency? **Not in any current or proven design.**
4. Raw DBAPI and every other path covered? **No.**
5. Broker necessary, sufficient, both, or neither? **Necessary-looking for full app-compromise resistance, not sufficient, and not proven** — a genuine boundary requires independent principal auth + per-principal DB identity + resource-side enforcement.
6. Per-principal DB identity prevent cross-tenant access under full FastAPI compromise? **Only if it is genuinely independent and FastAPI has no direct credentials** — UNPROVEN in this deployment.
7. Membership revocation with acceptable delay? **PARTIAL** — delay bounded today only by TTL; broker delay UNKNOWN and unaccepted.
8. Generation freshness after PITR/restore/clone/failover? **No** — not without external freshness check at the resource boundary.
9. Fail closed during authority/network failure? **Design intent only** — UNTESTED; must be explicitly designed and verified.
10. Assumptions requiring owner decisions? §21 items 1-8.
11. Assumptions requiring provider confirmation? §19 items 1-7.
12. Fundamentally unresolved risks? §20 items 1-8.
13. Any architecture ready for owner design review? **No.** The strongest direction (hybrid C) is not ready; do not select it for implementation design.

---

## 23. Recommended next research or decision gate

**Gate 0 — owner decision required before any further architecture work:** decide whether F5-I1/F5-I2 are absolute requirements under the current constraints. If yes, accept that no current architecture is viable and either (a) authorize a fundamentally different deployment (per-principal DB identity + no direct app credentials + external authority + resource-side fencing) or (b) formally accept the invariants as unmet residual risk. Do not proceed to implementation design under the present constraints.

**Gate 1 — provider facts:** identify the production provider and verify §19 prerequisites with authoritative, version-specific sources.

**Gate 2 — bounded research (only if Gate 0 authorizes):** (a) determine whether any verifiable backend-local/extension transaction-binding primitive exists with provider support; (b) prove or disprove resource-side generation freshness checking; (c) quantify revocation delay for any broker design. All read-only; no implementation.

**Gate 3 — independent verification:** only after Gates 0-2, authorize the test programs enumerated in F5A §15, F5B §20, F5C §21, and Phase 3 §15. No test has been run in any F-5 report to date.

**No gate in this review authorizes implementation.**

---

## 24. Explicit statement — no implementation authorized

This document is a read-only feasibility review. It does not accept an architecture, approve a design, authorize Batch 1, authorize migrations or database changes, authorize security configuration changes, authorize production-readiness claims, or authorize test implementation. All candidate architectures remain unaccepted. **F-5 remains open.** Only the single report at the requested path was created; no application code, tests, migrations, configuration, research documents, database state, or Git state was modified; no database connection was made.

---

### Completion summary

- **Report path:** `docs/architecture-evolution/F5D_CONSOLIDATED_ARCHITECTURE_FEASIBILITY_REVIEW.md`
- **Final feasibility classification:** **NOT VIABLE UNDER CURRENT CONSTRAINTS**
- **Any candidate satisfies all eight invariants:** **No** (all four fail F5-I1; A/C/D also fail F5-I8)
- **Strongest candidate:** Hybrid (C) — broker + per-principal identity + restricted roles + SECURITY DEFINER + lifecycle hooks + external generation authority — but it **relocates rather than resolves** the weaknesses and is unproven.
- **Exact transaction binding conclusion:** Not proven; identification achievable, binding not, without a protected write or verified backend-local state.
- **Complete access-path coverage conclusion:** Not proven; raw DBAPI outside all Python hooks; transaction pooling invalidates session state.
- **Recovery/incarnation binding conclusion:** Not proven; no trusted freshness check; DB-internal generation rolls back with restore.
- **Full FastAPI compromise conclusion:** Not prevented by any current design; only a genuinely independent broker with per-principal DB identity could limit it, and that is unproven.
- **Five most important unresolved risks:** (1) exact transaction binding; (2) incarnation freshness; (3) context integrity under arbitrary SQL/full app compromise; (4) complete access-path coverage; (5) broker trust model / per-principal identity unproven.
- **Required owner decisions:** §21 items 1-8 (invariant absoluteness, authority ownership/model/key custody, provider, broker vs in-DB, revocation delay/fail-closed, recovery runbook, superuser residual, implementation/test authorization).
- **Contradictions discovered in earlier reports:** none material; one earlier unknown (XID assignment in READ ONLY) was resolved by later source-backed research; two scope/counting refinements noted in §2.
- **Confirmation:** no application code, tests, migrations, configuration, database state, or Git state was modified; no production database was contacted; only the single new report file was created.

**STOP. Await explicit owner review.**
