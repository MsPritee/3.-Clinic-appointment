# F-5E — Alternative Deployment & Isolation Model Feasibility Investigation

**Owner direction A:** preserve every F-5 invariant as non-negotiable; investigate alternative deployment and isolation models; do not weaken requirements; do not select or approve a production architecture; do not implement.

**Mode: READ-ONLY RESEARCH. No implementation, test execution, database connection, deployment change, secret generation, or Git mutation performed.**

Evidence labels: **VRF** = verified repository fact; **DPG** = documented platform guarantee (authoritative version-specific source); **EXP** = experimental evidence (none obtained in this investigation); **AI** = architectural inference from cited facts; **UA** = unverified assumption; **UQ** = unresolved question. Prior reports' CONFIRMED/INFERRED/UNKNOWN/NOT MEASURED labels are preserved where quoted.

---

## 1. Executive conclusion

**FINAL CLASSIFICATION: NOT VIABLE UNDER INVESTIGATED MODELS.**

All five investigated models — A (database-per-clinic), B (per-principal database identity), C (trusted broker), D (process/service isolation), and E (hybrids) — fail to demonstrate enforcement of all eight invariants. The failures are not merely "insufficient testing": two invariants fail **uniformly** across every model because no documented platform primitive supports them under the investigated constraints:

- **Invariant 1 — exact transaction binding:** PostgreSQL provides transaction *identification* (`pg_current_xact_id_if_assigned()`, `pg_current_xact_id()`, `SET LOCAL`, custom GUCs) but no built-in, SQL-inaccessible, tamper-proof binding of authorization to the exact current transaction without a protected write or externally verified backend-local state. In READ ONLY transactions the write path is unavailable. (DPG + AI from absence; see §10 and §13.)
- **Invariant 2 — database-incarnation binding:** every model depends on either database-local state (restored/cloned with the database) or an external authority. Fencing is effective only if the *protected resource* rejects lower/stale tokens on **every** access; no such resource-side check exists in the repository, and provider restore/failover events are external, best-effort, or absent. (DPG + VRF; §9.)

Additional model-specific failures:

- **A** cannot prevent cross-clinic access under full application compromise if one application process holds all tenant credentials; a central coordinator that holds all credentials becomes the new single trust root. It does not solve transaction binding or incarnation freshness inside each database.
- **B** does not resist credential extraction: environment/in-memory credentials are readable by same-UID siblings via `/proc/pid/environ` and by privileged processes; session-level `SET ROLE` is unsafe under transaction pooling; revocation delay is bounded by token lifetime/group-sync intervals (Cloud SQL ~15 min, Azure DB-side ~30 min) rather than immediate.
- **C** relocates trust: a proxy forwarding application-supplied identity claims is not an independent authenticator; a sidecar shares the application's trust boundary; direct DBAPI paths remain unless application credentials are removed; transaction binding is per-connection, not per-transaction; broker compromise yields impersonation.
- **D** is not a credential boundary: Docker documents namespaces as isolating processes/network but explicitly says cgroups are not an access-control mechanism and default capabilities/mounts can give "incomplete isolation"; OWASP states the OS alone is insufficient to protect process memory.
- **E** multiplies bypass paths and moves weaknesses between components; no combination creates the missing binding/freshness primitives.

**No architecture is selected. No invariant is weakened. Do not interpret "least weak" as "feasible."** F-5 remains open; a separate explicit owner decision is required before any further design work.

---

## 2. Scope and explicit non-authorization statement

This report is research only. It does not accept an architecture, approve a design, authorize Batch 1, authorize migrations/database changes, authorize secret generation, authorize provider resource creation, authorize test implementation, or make a production-readiness claim. All prior F-5 reports remain unmodified. Only this report file was created. If any required investigation would have needed a prohibited action, it was not executed and the limitation is recorded (§14).

---

## 3. Current repository and Git baseline

- **VRF** Root: `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1` (harness-advertised CWD contains only `.pytest_cache`).
- **VRF** Branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`; `git status --short` = 167 entries (60 modified tracked, 107 untracked); `git diff --cached --name-only` empty. Preserved unchanged.
- **VRF** Alembic head `b5c100000001` (`b5c100000001...py:24-25`).
- **VRF** F-5 reports present and unmodified: `F5U_PHASE1_AUTH_DB_INVESTIGATION.md`, `F5_PHASE2_XID8_DESIGN_INVESTIGATION.md`, `F5_PHASE3_RECOVERY_AND_CONTEXT_ARCHITECTURE_RESEARCH.md`, `F5A_EXTERNAL_GENERATION_AUTHORITY_RECOVERY_BARRIER_RESEARCH.md`, `F5B_READ_ONLY_TRANSACTION_AUTHORIZATION_RESEARCH.md`, `F5C_COMPLETE_DATABASE_ACCESS_ENFORCEMENT_RESEARCH.md`, `F5D_CONSOLIDATED_ARCHITECTURE_FEASIBILITY_REVIEW.md`. This is the first F5E report.

---

## 4. Verified current architecture facts

| Fact | Evidence | Label |
|---|---|---|
| Single PostgreSQL container `postgres:17-alpine`, single DB `clinicflow`, credentials in compose env | `docker-compose.yml:1-16` (POSTGRES_USER/PASSWORD/DB `clinicflow`, port 5433, named volume) | VRF |
| Single `api` container with **all** DSNs and SECRET_KEY in environment | `docker-compose.yml:18-31`; `config.py:42-87` (runtime, migration, platform, auth, auth-worker, public DSNs, secret, outbox key) | VRF |
| Migrations and server run in the **same** container process chain | `backend/Dockerfile:15` `alembic upgrade head && uvicorn app.main:app` | VRF |
| No worker service, no per-tenant services, no orchestration/barrier manifests | `docker-compose.yml` only `db`+`api`; glob of `*.yaml/*.yml/Procfile/*.tf` finds only `docker-compose.yml`; no k8s/Helm/Terraform/render config | VRF |
| Only `session` pooling accepted; transaction/statement rejected | `config.py:71-75,125-148` | VRF |
| Runtime role holds broad tenant CRUD; most policies caller-GUC-driven; no FORCE RLS | `ec102d445fbc:93-106,110-137`; `f0a7c3b91e4c:58` (`NO FORCE`); four trusted-getter policies `a22g10000001:49-94` | VRF |
| Two `after_begin` Session listeners; no Connection/Pool hooks | `session.py:265,274`; no other `listens_for` in `backend/app` | VRF |
| Independent AUTOCOMMIT cleanup connection | `session.py:210-218` | VRF |
| HS256 self-signed JWTs with in-process secret | `security.py:74,80`; dev default `config.py:76` | VRF |
| No READ ONLY transactions in application code | only test name `tests/test_ir09_readiness.py:480` | VRF |
| Four engines (runtime/platform/auth/auth-worker), no public engine | `session.py:14-25,325-392,402-475,485-556`; `config.py:65-70` | VRF |
| 15 access-path categories / 30+ concrete sites; zero with proven full invariant coverage | F5C §5 inventory | VRF |

---

## 5. Summary of F-5A–F-5D conclusions and newly discovered contradictions

- **Phase 1/F5U:** self-contained FastAPI; no IdP/JWKS/issuer/audience; self-signed HS256; broad runtime role; caller-settable GUCs; full FastAPI compromise defeats current design. No architecture selected.
- **Phase 2:** `xid8` binds within one live cluster only; PITR/clone can reissue XIDs; per-transaction writes incompatible with READ ONLY; once-per-request hooks insufficient.
- **Phase 3:** no core PG incarnation field; external authority + barrier required; raw Connection paths bypass Session hooks; hybrid strongest but unproven.
- **F5A:** TUF-style signed monotonic generation + append-only registry/witnesses + resource-side fencing + fail-closed barrier is the strongest authority model, but none exists in-repo; CT = detection not prevention; provider events best-effort/unordered; no DB-visible restore event.
- **F5B:** no SQL-visible transaction-bound tamper-proof state; `pgcrypto` HMAC only, no signature verification; exact binding unproven; offline tokens non-revocable.
- **F5C:** 15 access-path categories; no complete coverage; `before_cursor_execute` broadest in-framework choke point but raw DBAPI bypasses it; PgBouncer transaction pooling breaks session state.
- **F5D:** **NOT VIABLE UNDER CURRENT CONSTRAINTS**; all candidates fail F5-I1; hybrid moves weaknesses rather than resolving them.

**Newly discovered contradictions / material refinements in F5E:**

1. **Refinement (not contradiction):** F5D treated "per-principal DB identity" as the one direction that could materially limit full FastAPI compromise. F5E adds the credential-extraction layer: env/in-memory credentials are readable by same-UID processes (`/proc/pid/environ`, `ptrace(2)`), and OWASP states "the operating system alone is not sufficient to protect your process memory." Therefore per-principal DB identity only helps if credentials are *non-extractable* by the compromised process (e.g., broker-held or hardware-backed). This strengthens, rather than reverses, F5D.
2. **Refinement:** F5C/F5D treated transaction pooling as a generic session-state risk. F5E obtains a **vendor-documented confirmation**: ClickHouse Managed Postgres FAQ states session-level `SET ROLE` under transaction pooling "can apply to another client's queries" — converting an inference into a documented cross-principal leak.
3. **Refinement:** prior reports said "no numeric database-per-instance cap" generically. F5E documents concrete **instance** limits (RDS default 40/region, 20 in ap-south-1; Cloud SQL 100/1000 instances per project) while confirming no documented database-per-instance cap for the three providers — important for cost/scaling analysis, not a contradiction.
4. **No material contradiction** was found that would change any F-5A–F-5D conclusion. All prior reports remain consistent with current source.

---

## 6. Detailed evaluation of Candidates A–E

### Candidate A — Database-per-clinic

**Design:** dedicated PostgreSQL database or instance per clinic, independent credentials/roles, shared or isolated application processes, central lifecycle/generation coordinator.

**Documented platform facts (DPG):**
- AWS RDS: "By default, you can have up to a total of 40 DB instances…"; `ap-south-1: 20`, other supported regions 40, adjustable via Service Quotas (`CHAP_Limits.html`). Snapshot restore: "you create a new DB instance when you restore the snapshot" and backs up "the entire DB instance and not just individual databases" (`USER_RestoreFromSnapshot.html`). PITR: "creating a new DB instance without modifying the source DB instance" (`USER_PIT.html`). No documented numeric max databases per PostgreSQL instance (UQ). No distinct RDS-for-PostgreSQL copy-on-write clone doc found; Aurora CoW cloning is a separate feature with a 15-clone CoW limit and inherits master username/password (`Aurora.Managing.Clone.html`).
- Cloud SQL: "You can have up to 1,000 instances per project" (new network architecture) / 100 (old); read replicas count as instances (`quotas`). "A point-in-time recovery always creates a new instance; you cannot perform a PITR to an existing instance" (`backup-recovery/pitr`). IAM authorization carries over on restore within the same project but not across projects (`iam-authentication`). No documented hard max databases per instance; "500" is a metrics-collection threshold only.
- Azure flexible server: "performing a PITR creates a new server in the same region"; "restore operation … always creates a new database server"; parameters, firewall rules and private endpoints are not copied, and the operator must "Ensure that appropriate logins and database-level permissions are in place" (`concepts-backup-restore`, `ms.date: 2026-11-16`). "Clone" is documented as PITR to a new server; no standalone CoW clone guarantee (UQ). No numeric database cap found.
- PostgreSQL physical restore: "this method can only support restoration of an entire database cluster, not a subset"; WAL does not restore config files (`continuous-archiving.html`). `pg_dumpall` dumps roles and, by default, passwords (`app-pg-dumpall.html`).

**Invariant evaluation:**
- **I3 Tenant isolation (PARTIAL):** separate databases/instances give strong separation *if* credentials are per-tenant and isolated. If a single application process holds all tenant DSNs (as today), full compromise reaches all tenants. A central lifecycle control plane that provisions/rotates all credentials becomes the single compromise target.
- **I1 Exact transaction binding (NOT PROVEN):** database separation does not create a transaction binding primitive inside each database. Same PG limitation applies.
- **I2 Incarnation binding (NOT PROVEN):** restore/clone creates a new instance/server but copies roles and state; local generation state is restored with the database. No DB-visible freshness event; a stale clone with duplicated state is indistinguishable by local state alone.
- **I4 Context integrity (PARTIAL):** per-tenant DB roles reduce blast radius, but GUC forgery inside a tenant database remains; no FORCE RLS.
- **I5 Complete access-path coverage (PARTIAL):** each tenant DB still has raw Connection/DBAPI/migration/admin paths; broker or per-DB enforcement still required.
- **I6 No leakage (PARTIAL):** cross-tenant leakage prevented at DB boundary; intra-tenant transaction/pool leakage unchanged.
- **I7 Live revocation (PARTIAL):** credential rotation per tenant is operationally heavy; revocation delay unquantified.
- **I8 Recovery safety (NOT PROVEN):** external authority + resource-side fencing still required; not provided by separation alone.

**Verdict: NOT VIABLE UNDER INVESTIGATED MODELS.** Database separation alone does not satisfy I1, I2, or I8; full-app compromise resistance requires credentials the app cannot extract.

### Candidate B — Dedicated database identity per principal or tenant

**Documented platform facts (DPG):**
- `SET ROLE` requires the session user to hold the role with the `SET` option through a chain of memberships (SET TRUE is default); "The `SET ROLE` command always allows selecting any role that the original login role is directly or indirectly a member of" (`sql-set-role.html`, `role-membership.html`). `SET SESSION AUTHORIZATION` can only change to another user if the authenticated user is a superuser (`sql-set-session-authorization.html`); neither command can be used inside a `SECURITY DEFINER` function.
- `session_user` = authenticated login identity; `current_user` = permission-checking identity, changed by `SET ROLE` and inside `SECURITY DEFINER` (`functions-info.html`). `CREATE ROLE` requires CREATEROLE or superuser; roles are cluster-wide (`sql-createrole.html`). `REVOKE` supports `ADMIN/INHERIT/SET OPTION FOR`; a user can only revoke what they granted directly (`sql-revoke.html`).
- RLS policies can be role-specific, e.g. `USING (manager = current_user)`; default-deny when no policy; superusers/BYPASSRLS and owners bypass (FORCE RLS only covers owners) (`ddl-rowsecurity.html`).
- PgBouncer: without `user=`, "there will be one pool per user"; `auth_query` fetches password hashes via `auth_user`; AWS RDS forbids `SELECT` on `pg_authid` even for `rds_superuser`; SCRAM credentials require identical salt/iterations (`config.html`). `server_reset_query` unused in transaction mode; `session_authorization` is tracked by PgBouncer, but ClickHouse Managed Postgres documents that session-level `SET ROLE` under transaction pooling "can apply to another client's queries" (`managed-postgres/faq`).
- Cloud SQL IAM: tokens valid one hour; group membership propagation ~15 minutes; max 200 IAM groups; 12,000 login authorizations/minute/instance (`iam-authentication`). Azure Entra: user tokens up to 1 hour, MI tokens up to 24 hours; deleted user "can still sign in until the token expires (up to 60 minutes from token issuing)" but removal from the DB revokes immediately; group autosync every 30 minutes (`security-entra-concepts`, `security-entra-configure`, `ms.date: 2026-07-14`).

**Invariant evaluation:**
- **I4 (PARTIAL/positive):** ordinary SQL cannot `SET ROLE` to an arbitrary other role without membership+SET; `SET SESSION AUTHORIZATION` is superuser-gated. RLS keyed on `session_user` is not switchable by non-superusers. This is a genuine improvement over caller-settable GUCs.
- **I5/I6 (FAIL under transaction pooling):** session-level role assumption leaks across clients in transaction pooling (DPG above); pooled connection reuse with shared credentials remains a cross-principal path.
- **I1 (NOT PROVEN):** per-principal identity does not bind authorization to a transaction; `SET LOCAL` is caller-settable and savepoint-reversible.
- **I2/I8 (NOT PROVEN):** restore copies roles/passwords (physical restore) or re-creates them (`pg_dumpall`); no incarnation freshness.
- **I7 (PARTIAL, quantified by platform only):** revocation bounded by 1-hour tokens, ~15 min (Cloud SQL) / ~30 min (Azure) group sync; long-running in-flight transactions are not terminated by token expiry (RDS IAM docs: token "only used for authentication and doesn't affect the session after it is established" — F5B §12).
- **Full FastAPI compromise (FAIL):** if the app process holds principal credentials in env/memory, same-UID `/proc/pid/environ` reads and `ptrace` allow extraction; OWASP: OS alone insufficient and restarting does not revoke stolen credentials.

**Verdict: NOT VIABLE UNDER INVESTIGATED MODELS.** Improves I4 only; does not solve I1/I2/I8 and fails under full process compromise.

### Candidate C — Trusted database access broker

**Documented platform facts (DPG):**
- OWASP Identity Propagation: "possession of user context alone does not establish the caller's service identity"; "Every service trusted to supply these attributes can misrepresent them"; "remove client-supplied copies, authenticate the proxy, and prevent requests from bypassing it"; "A valid signature establishes the issuer and integrity of an assertion, not permission for every request."
- SPIFFE Broker API (Incubating): "Servers MUST NOT trust reference data provided by the client without independent verification"; "MUST maintain a strict allow-only policy"; "Local references MUST NOT be used across network boundaries"; verify object UID at time of issuing SVIDs.
- NIST SP 800-207: "no implicit trust granted to assets or user accounts based solely on their physical or network location."
- Istio security model/best practices: sidecar "runs within the same trust boundary" and "It should be assumed that a compromised workload also includes a compromise of the sidecar proxy"; "minimal security boundary between an application and its sidecar"; "it is not secure to rely on all traffic being captured unconditionally"; mTLS "provides only authentication, not authorization."
- Kleppmann/Chubby/TUF: fencing requires the storage/resource server to reject stale tokens on every access; CT logs "do not themselves prevent misissuance."

**Evaluation:**
- **I5 (PARTIAL):** a broker can own all protected connections *only if* FastAPI, workers, CLI, migrations, and maintenance are denied direct DB credentials. Today they are not (VRF §4). Raw `driver_connection` in the app process bypasses any proxy.
- **I4 (PARTIAL):** a genuine broker independently verifying the principal is a real boundary; a proxy forwarding app claims is not (DPG above).
- **I1 (NOT PROVEN):** broker owns a *session*, not an exact PostgreSQL transaction identity; no documented binding primitive.
- **I2/I8 (PARTIAL/UNPROVEN):** broker can check an external authority, but must itself be freshness-checked and fenced; stale broker instances require authority rejection on every access; no such authority exists.
- **Full FastAPI compromise (PARTIAL):** only if the broker independently authenticates the end user and the app has no DB credentials.
- **Broker compromise (FAIL/UNVERIFIED):** broker holds credentials and can impersonate principals; containment depends on per-principal roles and network isolation, neither present.

**Verdict: NOT VIABLE UNDER INVESTIGATED MODELS.** Relocates trust; does not prove I1/I2/I8; new single point of compromise.

### Candidate D — Process and service isolation

**Documented platform facts (DPG):**
- Docker: namespaces mean "Processes running within a container cannot see, and even less affect, processes running in another container"; but cgroups "do not play a role in preventing one container from accessing or affecting the data and processes of another container"; default capabilities/mounts "may provide incomplete isolation"; user-namespace remapping "is available but not enabled by default"; only trusted users should control the daemon.
- `namespaces(7)`: namespaces isolate PID, network, mount, user, IPC, UTS, cgroup root; creation usually needs CAP_SYS_ADMIN.
- `proc_pid_environ(5)`/`ptrace(2)`: `/proc/pid/environ` is readable under PTRACE_MODE_READ_FSCREDS; access denied only if UIDs mismatch and caller lacks CAP_SYS_PTRACE; ptrace can "observe and control" and "examine and change the tracee's memory and registers." `hidepid=0` is the default.
- OWASP Secrets Management: "the operating system alone is not sufficient to protect your process memory"; "The only foolproof approach … is to fully physically isolate your process memory from all other untrusted processes"; "Restarting the application does not itself revoke stolen credentials."
- Kubernetes multi-tenancy: dedicated clusters may be necessary; kubelet/node permissions enable lateral movement; consider seccomp/AppArmor/SELinux or sandboxed containers.

**Evaluation:** process isolation provides *some* blast-radius reduction between tenant-facing API, workers, admin, and migration processes **if** they have distinct credentials and the host boundary is correctly configured. It does **not** provide a cryptographic credential boundary: a same-UID or privileged sibling can read env/memory; a compromised container may have incomplete isolation; and the current deployment runs migrations and API in the same container (`Dockerfile:15`). It contributes nothing to I1/I2/I8.

**Verdict: NOT VIABLE UNDER INVESTIGATED MODELS.**

### Candidate E — Hybrid isolation models

Meaningful combinations evaluated: A+B (per-tenant DB + per-principal roles), A+C (per-tenant DB + broker), B+D (per-principal roles + process isolation), A+B+C+D (full hybrid with external authority and fencing).

| Hybrid | Exact boundary | Enforces | Resists arbitrary SQL | Survives process compromise / recovery / clone | Bypass paths | Failure detection/fail-closed |
|---|---|---|---|---|---|---|
| A+B | DB instance boundary + role boundary | I3 partial, I4 partial | Inside tenant DB still GUC/SET-ROLE risks | No (app holds creds; restore copies state) | Raw DBAPI, migration path, SET ROLE leaks | None in repo |
| A+C | Broker + per-tenant DB | I3 partial, I4 if broker independent | Broker controls SQL, DB still needs RLS | No if broker/app creds extractable; recovery unverified | Direct DB credentials, broker compromise | Authority check not implemented |
| B+D | Role boundary + process boundary | I4 partial | SET ROLE leak under pooling; GUCs | No — same-UID env/memory reads | `ptrace`, `/proc`, transaction pooling | None |
| A+B+C+D + external authority | Broker + per-principal roles + isolated processes + authority/fencing | I3/I4 partial; I2/I8 conditional on resource-side fencing | Still no transaction binding primitive | No — I1 unsolved; stale processes need authority rejection on every access | Raw DBAPI, admin, superuser, stale broker | Design intent only (Chubby/K8s patterns); untested |

**Verdict: NOT VIABLE UNDER INVESTIGATED MODELS.** No hybrid creates the missing I1/I2 primitives; they move weaknesses between components and enlarge the bypass surface.

---

## 7. Invariant-by-invariant compliance matrix

Status: **PASS** (demonstrated enforcement + evidence) / **PARTIAL** / **FAIL** / **UNPROVEN**. No candidate has a PASS on I1 or I2.

| Invariant | A: DB-per-clinic | B: Per-principal identity | C: Broker | D: Process isolation | E: Hybrid |
|---|---|---|---|---|---|
| I1 Exact transaction binding | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN |
| I2 Incarnation binding | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN |
| I3 Tenant isolation | PARTIAL (fails under shared app creds) | PARTIAL (SET ROLE/pooling leak) | PARTIAL (if owns connections) | PARTIAL | PARTIAL |
| I4 Context integrity | PARTIAL | PARTIAL (best of five) | PARTIAL (if independent) | UNPROVEN | PARTIAL |
| I5 Complete access-path coverage | PARTIAL | PARTIAL | PARTIAL (if creds removed) | PARTIAL | PARTIAL |
| I6 No context leakage | PARTIAL | FAIL (txn pooling SET ROLE) | PARTIAL | PARTIAL | PARTIAL |
| I7 Live revocation delay | UNPROVEN | PARTIAL (token/group-sync bounded) | PARTIAL (cadence unquantified) | UNPROVEN | PARTIAL |
| I8 Recovery safety / fail-closed | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN | UNPROVEN |
| Full FastAPI compromise | FAIL if shared creds | FAIL if creds extractable | PARTIAL if independent auth + no app creds | FAIL | PARTIAL |
| Superuser compromise | FAIL (residual) | FAIL (residual) | FAIL (residual) | FAIL (residual) | FAIL (residual) |

---

## 8. Threat-scenario matrix

Abbreviations: **P** pass, **F** fail, **U** unproven. Columns A–E are candidate verdicts. "Evidence/test required" applies to all candidates.

| # | Scenario (precondition / capability) | Expected behavior & enforcing boundary | Documented guarantee / evidence | Residual risk | Required evidence/test | A | B | C | D | E |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Arbitrary SQL under ordinary app DB identity (SQLi / direct session) | Context unforgeable; tenant rows constrained | PG custom GUCs caller-settable; no FORCE RLS (VRF); `SET ROLE` gated (DPG) | GUC forgery; cross-tenant reads | Forged-GUC + cross-tenant test | F | U | U | U | U |
| 2 | Full FastAPI process compromise (secret + all DSNs) | No impersonation, no bulk tenant data | `security.py:74`; `config.py:44-87`; OWASP memory/OS limits; env readable via `/proc` | Token minting, session creation, bulk reads | Full-compromise simulation | F | F | U | F | U |
| 3 | Worker/background process compromise | Scoped to its own identity; no tenant data | `worker.py:67-71,97-101` hook-free; distinct auth-worker role | Auth-outbox actions within grants | Worker credential-extraction test | U | U | U | U | U |
| 4 | One clinic's credentials compromised | Cannot reach another clinic | DB separation (A), role boundary (B) | Central coordinator holds all creds (A); app holds all (today) | Cross-clinic credential test | U | U | U | U | U |
| 5 | Pooled connection reused by another principal | No context leak | ClickHouse: `SET ROLE` under txn pooling "can apply to another client's queries"; PgBouncer `server_reset_query` unused in txn mode | Cross-principal role leak | Two-principal pooler test | F | F | U | F | F |
| 6 | Transaction rollback | Context not carried forward | `SET LOCAL` txn-scoped; `session.info` replay (VRF) | Stale replay via app hooks | Rollback/replay test | U | F | U | U | U |
| 7 | Savepoint rollback | Context correct for outer txn | `SET`/`SET LOCAL` canceled by earlier savepoint rollback; nested hook skipped (`session.py:285-286`) | Outer context retained | Savepoint test | U | U | U | U | U |
| 8 | PID reuse | No context acceptance | Ledger keyed by `(pid, start, nonce)`; XID better but cluster-scoped | Reuse within TTL/generation | PID-reuse model test | U | U | U | U | U |
| 9 | DB restart / roll-forward crash recovery | No context invalidation needed if state unchanged | PG WAL rolls forward same state (F5A §6) | Ledger rows persist physically | Restart test | U | U | U | U | U |
| 10 | PITR to earlier point | Old context rejected; generation advanced | RDS/Cloud SQL/Azure PITR creates new instance/server; no DB-visible event | Restored old state accepted | PITR + generation mismatch test | F | F | U | F | U |
| 11 | Physical restore / clone | New incarnation; old context rejected | RDS snapshot "entire DB instance"; Aurora CoW inherits master creds; physical restore copies cluster | Duplicated state/credentials | Restore/clone test | F | F | U | F | U |
| 12 | Logical restore / clone | New incarnation | `pg_dumpall` dumps roles and passwords by default | Roles/state recreated with old generation | Logical restore test | F | F | U | F | U |
| 13 | Replica promotion / failover | New incarnation + barrier | Azure restore creates new server; no DB-visible failover event | Stale writer accepted | Failover test | F | F | U | F | U |
| 14 | Emergency XID reset / identity discontinuity | Generation advance + rejection | `pg_resetwal -x/-e` (F5A §12) | XID reissue matches old rows | XID-reset test | F | F | U | F | U |
| 15 | Authority outage / network partition | Fail closed | Chubby "blocks all application calls"; readinessGate missing ⇒ False | Availability vs stale acceptance | Partition/coordinator-outage test | F | F | U | F | U |
| 16 | Revocation while txn in flight | Denied within defined max delay | Cloud SQL ~15 min group propagation; Azure 30 min sync; token expiry doesn't end session | Revoked access persists | In-flight revocation timing test | F | U | U | U | U |
| 17 | Stale app/worker process after recovery | Rejected at next protected access | Authority must reject lower generation on every call; no repo mechanism | Stale process uses old context | Stale-process test | F | F | U | F | U |
| 18 | Raw DBAPI / direct driver outside hooks | DB-enforced denial | `driver_connection` outside SQLAlchemy events; no Connection hooks (VRF) | Unauthorized query | Raw driver test | F | F | F | F | F |
| 19 | Admin/maintenance/backup access | Audited, least privilege, generation-safe | `alembic/env.py:41-53`; `Dockerfile:15`; admin role BYPASSRLS definer | Admin path bypasses app enforcement | Admin-path audit test | F | F | F | F | F |
| 20 | Backup/restore of secrets, credentials, generation state | Credentials not silently restored with stale generation | `pg_dumpall` dumps passwords; RDS snapshot entire instance; provider IAM auth carries over within project | Stale creds/generation accepted | Secret/generation restore test | F | F | U | F | U |
| 21 | Superuser / infrastructure-admin compromise | Residual, explicitly accepted or rejected | Superuser bypasses RLS/definers (DPG) | Total data/state exposure | Out of scope for all DB-side controls | F | F | F | F | F |

**Summary:** no candidate passes scenarios 1, 2, 5, 10–14, 17–21; scenarios 3, 4, 6–9, 15, 16 remain unproven at best. This is an honest failure result, not a selection.

---

## 9. Incarnation and recovery analysis

**First-class requirement:** a fresh, non-reusable incarnation identity must be established across PITR, physical restore, logical restore, clone, failover/promotion, state-duplicating migration, and emergency recovery, and verified at **every protected access**, not only startup/readiness.

- **Platform behavior (DPG):** restore/PITR creates a *new* instance/server (RDS, Cloud SQL, Azure) but copies or recreates roles, passwords, and all local state; Aurora CoW clones share pages and inherit master credentials; WAL does not restore config files; `pg_dumpall` dumps roles/passwords by default. Therefore **local generation state is either restored with the database or recreated with stale values** — it cannot establish freshness.
- **No DB-visible event (from F5A, unchanged):** provider events are external/best-effort/unordered; no provider documents a restore/failover event visible inside the database process.
- **Fencing requirement (DPG):** Kleppmann — "the storage server ... rejects the request with token 33" and "requires the storage server to take an active role in checking tokens"; Chubby — master rejects older epoch numbers on every call; TUF — "Never accepting files older than those that have been seen previously" and protect against fast-forward.
- **Detection ≠ prevention (DPG):** RFC 9162 — "The logs do not themselves prevent misissuance, but they ensure that interested parties ... can detect such misissuance."
- **Fail-closed patterns (DPG):** Chubby blocks all application calls during lease jeopardy; Kubernetes readinessGate missing condition defaults to False; Istio default-deny rationale.
- **Repository status (VRF):** no external authority, no fencing installation at the resource boundary, no recovery runbook advancing generation, no startup/traffic barrier; readiness stubs hard-coded `UNAVAILABLE` (`health.py:293-310`), `/ready` 503 (`338-382`).

**Conclusion (AI + DPG):** every investigated model's incarnation guarantee depends on an external owner-controlled authority with monotonic generation, independent witnesses, resource-side rejection on every access, and a universal traffic barrier. No investigated model supplies those components; their absence is not a configuration gap but an unbuilt architecture. **I2/I8 = UNPROVEN/FAIL for A–E.**

---

## 10. Transaction binding and READ ONLY analysis

**Distinction maintained:** transaction *identification* (`pg_current_xact_id_if_assigned()`, top-level XID in subtransactions, `pg_backend_pid()`, snapshots) ≠ transaction *authorization binding* (a verified, non-forgeable association between an authorization decision and that exact transaction incarnation).

- **Available primitives (DPG):** `SET LOCAL`/`set_config(...,true)` are transaction-scoped but caller-settable and canceled by earlier savepoint rollback; custom two-part GUCs are placeholders any SQL role can set; `SET ROLE` changes permission-checking identity but is session-level and unsafe under transaction pooling; RLS expressions use row values and run with query privileges; no built-in transaction-incarnation authorization primitive found in PG 17/19 docs (AI from absence).
- **READ ONLY (DPG):** READ ONLY disallows ordinary DML/DDL but is "a high-level notion of read-only that does not prevent all writes to disk"; `pg_current_xact_id()` can assign an XID on a primary; XID existence is not authorization (F5B/F5D).
- **Backend-local state (DPG/AI):** C-level hooks exist but are not SQL-facing; no core/contrib extension exposing verified authorization state was found; provider support for any such extension is UNKNOWN.
- **Repository hooks (VRF):** `after_begin` listeners replay `session.info` GUCs and mint ledger rows with fresh nonces; nested transactions skipped; raw Connection/DBAPI paths uncovered.

**Conclusion:** no candidate (A–E) establishes exact transaction binding, nor correctly handles READ ONLY protected access, without a protected write or verified backend-local state. **I1 = UNPROVEN for all.**

---

## 11. Revocation analysis

| Candidate | Authoritative source | Propagation | Max delay | In-flight txn | Partition | Offline capability | Technical enforcement |
|---|---|---|---|---|---|---|---|
| A | Tenant credential store / central coordinator | Credential rotation per DB | UQ (operationally heavy) | Continues | UQ | Rotated creds remain until revoked | Not specified |
| B | IdP + DB roles | Token expiry + group sync | Cloud SQL ~15 min group propagation; Azure 30 min DB-side sync; tokens 1h (MI up to 24h) | Continues (token "doesn't affect the session after established") | UQ | Usable until expiry | Platform-documented, but not F5-enforced max |
| C | Broker policy engine | Per-request/per-tick check | UQ (cadence not defined) | Depends on broker | Must fail closed (design) | Possible if cached | Not in repo |
| D | Per-service credential lifecycle | Process restart/rotation | UQ | Continues | UQ | Yes | Not in repo |
| E | Combined | Combined | UQ | Continues | Design only | Possible | Not in repo |

**Finding:** no candidate defines a *technically enforced, independently testable* maximum revocation delay that is acceptable under F5-I7. Platform token/group-sync bounds (15/30 min) are documented facts, not F5-enforced guarantees, and RDS IAM explicitly notes tokens do not affect established sessions. **I7 = PARTIAL at best.**

---

## 12. Operational and economic comparison

| Dimension | A: DB-per-clinic | B: Per-principal | C: Broker | D: Process isolation | E: Hybrid |
|---|---|---|---|---|---|
| DB/instance count | Grows with clinics (RDS default 40/region; Cloud SQL 100/1000 per project) | 1 DB, many roles | 1+ DBs, broker tier | 1+ DBs, many services | Largest |
| Role count | Per-tenant roles | Per-principal roles (proliferation) | Broker-managed | Per-service | Highest |
| Connections/pooling | Per-tenant pools; connection multiplication | Pools per user or forced user; txn pooling unsafe | Broker pools; pooling-mode constraints | Per-service pools | Complex |
| Provisioning/offboarding | Create/drop DB/instance + creds | Create/revoke roles + creds | Broker policy + creds | Service credentials | All combined |
| Recovery steps | Restore each DB/instance; advance generation externally | Restore roles/creds; advance generation | Broker + DB recovery; re-attest | Per-service restart/re-attest | Most steps |
| Latency/throughput | **NOT MEASURED** | **NOT MEASURED** | Extra hop (**NOT MEASURED**) | **NOT MEASURED** | **NOT MEASURED** |
| Availability dependency | Per-tenant DB availability | IdP/DB roles | Broker is hard dependency | Host/container runtime | All |
| Monitoring/audit | Per-tenant | Role/token audit | Broker audit | Process audit | Broadest |
| Cost / ₹0 preference | Instance-per-clinic likely exceeds free-first at scale (technical inference; no prices invented) | Low marginal DB cost; IdP may be paid | New service; may require paid infra | Container/orchestration cost | Highest; may mandate paid infra |

**Technical feasibility ≠ economic suitability.** The ₹0/free-first preference must not weaken invariants; none of the models is technically feasible anyway, so cost is not the deciding factor. No benchmark numbers or prices are asserted.

---

## 13. Evidence register with primary-source references

**Repository (VRF):** `docker-compose.yml:1-34`; `backend/Dockerfile:15`; `backend/app/core/config.py:42-87,96-148`; `backend/app/core/security.py:74,80`; `backend/app/db/session.py:14-25,210-218,265,274,285-286,325-556`; `backend/app/api/deps.py:82-166,283-320`; `backend/app/api/v1/health.py:293-310,338-382`; `backend/alembic/env.py:41-53`; migrations `ec102d445fbc:93-106,110-137`, `f0a7c3b91e4c:58`, `a22g10000001:49-94`, `d9c2e4b17f60`, `f0a7c3b91e46`, `a20000000001`, `a21a00000001:28`; F5A–F5D reports as listed in §3.

**PostgreSQL (DPG, `/docs/17/` unless noted):** `sql-set.html`, `functions-admin.html`, `runtime-config-custom.html`, `sql-set-role.html`, `role-membership.html`, `sql-set-session-authorization.html`, `sql-createrole.html`, `sql-revoke.html`, `functions-info.html`, `ddl-rowsecurity.html`, `continuous-archiving.html`, `app-pg-dumpall.html`, `sql-set-transaction.html`, `transaction-id.html`, `app-pgresetwal.html`, `sql-createfunction.html`, `pgcrypto.html`. Banner noted: PostgreSQL 19 released 2026-11-19; no PG19-specific behavior claim is made beyond the negative mechanism gap.

**PgBouncer (DPG):** https://www.pgbouncer.org/config.html (`pool_mode`, `server_reset_query`, `auth_user`/`auth_query`, `max_db_connections`/`max_user_connections`, `force_user` SHOW field, SCRAM caveat, RDS `pg_authid` restriction, `session_authorization` tracking); https://www.pgbouncer.org/usage.html.

**Provider (DPG):** AWS `CHAP_Limits.html`, `USER_RestoreFromSnapshot.html`, `API_RestoreDBInstanceFromDBSnapshot.html`, `USER_PIT.html`, `cli/.../restore-db-instance-to-point-in-time.html`, `prescriptive-guidance/.../backup-recovery/rds.html`, `Aurora.Managing.Clone.html`, `USER_PIOPS.Autoscaling.html`; Cloud SQL `quotas`, `backup-recovery/pitr`, `iam-authentication`; Azure `backup-restore/concepts-backup-restore` (`ms.date: 2026-11-16`), `configure-maintain/concepts-limits` (`ms.date: 2026-07-08`), `security/security-entra-concepts` and `security-manage-entra-users`/`security-entra-configure` (`ms.date: 2026-07-14`), `high-availability/concepts-high-availability`; ClickHouse `docs/products/managed-postgres/faq`.

**Isolation/credentials/trust (DPG):** Docker `docs.docker.com/engine/security/`; `man7.org` `namespaces(7)`, `proc_pid_environ(5)`, `ptrace(2)`, `proc(5)` (man-pages 6.19); OWASP `Secrets_Management_Cheat_Sheet.html`, `Identity_Propagation_Patterns_Cheat_Sheet.html`; Kubernetes `docs/concepts/security/multi-tenancy/`, `docs/concepts/workloads/pods/pod-lifecycle/#pod-readiness-gate` (v1.37); NIST SP 800-207 (Aug 2020); Istio `docs/ops/deployment/security-model/`, `docs/ops/best-practices/security/` (v1.32); SPIFFE `spiffe.io/docs/latest/spiffe-specs/spiffe_broker_api/` (Incubating).

**Fencing/freshness/signing (DPG):** Kleppmann `martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html`; Chubby OSDI 2006 (`usenix.org/legacy/event/osdi06/...`); TUF `theupdateframework.io/security/` (last modified 2024-10-12); RFC 9162 (`rfc-editor.org/rfc/rfc9162.html`, Dec 2021, Experimental); AWS KMS `asymmetric-key-specs.html`; GCP KMS `cloud.google.com/kms/docs/hsm`.

**No experimental evidence (EXP):** no test, benchmark, restore drill, or database connection was performed in any F-5 report; all performance values remain NOT MEASURED.

---

## 14. Unresolved assumptions and required experiments

**Prohibited this task (not executed):** DB connections, restores/clones/PITR, role/grant changes, secret generation, provider resource creation, test execution, dependency/container changes, Git mutations. These are required before any feasibility claim can be upgraded and are explicitly deferred to owner authorization.

**Required experiments (all read-only design until separately authorized):**
1. Transaction binding proof/disproof: attempt cross-transaction and cross-connection context replay under each candidate; test READ ONLY paths; verify savepoint/rollback behavior.
2. Incarnation freshness: PITR, physical/logical restore, clone, failover/promotion, XID reset — assert old context rejection and generation advance at resource boundary.
3. Authority/fencing: linearizable monotonic generation under concurrent recovery; stale-token rejection on every access; partition/outage fail-closed; witness/split-view tests; key rotation.
4. Credential extraction: same-UID `/proc/pid/environ` and `ptrace` threat model under each deployment isolation configuration; broker-held vs env-held credentials.
5. Pooler semantics: session vs transaction mode with `SET ROLE`/`SET LOCAL`; cross-principal leak test; managed-provider behavior confirmation (conflicting Entra/PgBouncer guidance).
6. Access-path coverage: raw `driver_connection`, DBAPI, worker, CLI, migration, health, admin paths under each model.
7. Revocation timing: in-flight transaction and cached-claim behavior; measured maximum delay under network partition.
8. Performance/availability: per-access authority checks, broker hop, per-tenant instance count, pool fragmentation — all NOT MEASURED.

**Unresolved questions (UQ):** production provider and its isolation/fencing capabilities; target PG version in production; whether any verified backend-local transaction-binding extension exists with provider support; target revocation-delay policy; who owns/operates the authority/witnesses and signing keys; cost ceiling; whether superuser compromise is accepted as residual.

---

## 15. Explicit failure reasons for rejected or unproven candidates

| Candidate | Explicit failure reason |
|---|---|
| A — DB-per-clinic | Fails I1 (no transaction binding inside each DB), I2/I8 (restore/clone duplicates state and credentials; no resource-side freshness), full FastAPI compromise if one process holds all tenant credentials. A central credential-holding control plane merely moves the single point of compromise. |
| B — Per-principal identity | Improves I4 only. Fails I1/I2/I8; fails I6 under transaction pooling (documented `SET ROLE` cross-client leak); fails under full process compromise because env/memory credentials are extractable; revocation bounded by token/group-sync, not F5-enforced. |
| C — Broker | Relocates trust rather than removing it: forwarding app claims is not independent authentication (OWASP/SPIFFE/NIST); sidecar shares app trust boundary (Istio); raw DBAPI bypasses unless credentials are removed; per-connection not per-transaction binding; broker compromise = impersonation; fail-closed/fencing unimplemented. |
| D — Process isolation | No credential boundary: cgroups are not access control; Docker defaults can give incomplete isolation; same-UID `/proc` and privileged `ptrace` read credentials; OWASP says OS alone insufficient. Contributes nothing to I1/I2/I8; current deployment runs migration+API in one container. |
| E — Hybrids | No combination supplies the missing I1/I2 primitives; each component trusts inputs from another; bypass paths multiply; failures are detectable only with an authority/barrier that does not exist. "Least weak" is not "feasible." |

---

## 16. Final feasibility classification

**NOT VIABLE UNDER INVESTIGATED MODELS.**

Rationale: every investigated model fails at least the two uniformly unenforceable invariants (I1 exact transaction binding, I2 incarnation binding/freshness) and the recovery/fail-closed requirement (I8), and each has additional model-specific failures (§15). No candidate is CONDITIONALLY FEASIBLE because the missing prerequisites are not external parameters to an otherwise sound design — they are new architectural primitives (resource-side freshness checking, transaction-bound authorization state, non-extractable per-principal credentials, universally enforced traffic barrier) that no investigated model supplies. The classification is not INCONCLUSIVE: the insufficiency is established from documented platform behavior and verified repository facts, not from lack of effort. It is not FEASIBLE WITH EVIDENCE by any measure.

**F-5 remains open. No architecture selected or approved. No implementation authorized.**

---

## 17. Owner decisions required before any further design work

1. Confirm whether invariants I1 and I2 remain absolute non-negotiable requirements (owner direction A says yes); if so, acknowledge that no investigated model satisfies them.
2. Decide whether to accept a fundamentally different trust model — e.g., an external authority with resource-side fencing and non-extractable per-principal credentials — as a *new* research premise, and separately authorize its design study.
3. Identify the production provider and confirm the §13 provider prerequisites with authoritative version-specific evidence.
4. Define the maximum acceptable revocation delay and the technically enforcing mechanism, plus fail-closed behavior on authority outage.
5. Decide the superuser/infrastructure-admin residual: accept explicitly as risk or require a control that PostgreSQL cannot provide.
6. Decide whether the ₹0/free-first constraint is binding; note that no candidate is technically feasible regardless of cost.
7. Authorize or decline the experiments in §14; none may begin without a separate explicit decision.
8. Confirm that no implementation, Batch 1, migration, database change, or architecture acceptance is authorized by this report.

---

**STOP. Await owner review and a separate explicit decision.**
