# F-5A — External Generation Authority & Mandatory Recovery Barrier Research

**Mode: READ-ONLY RESEARCH AND DESIGN. No implementation, database access, test execution, benchmark, or Git mutation performed.**
**F-5 remains open. No candidate is accepted. Batch 1 remains unauthorized.**

Labels: **CONFIRMED** (directly supported by repository or authoritative external evidence), **INFERRED** (reasoned from documented facts), **UNKNOWN** (cannot be established from available evidence), **NOT MEASURED** (requires authorized runtime testing).

Strict invariant investigated (unchanged):

> Authorization context created under one database incarnation must never be accepted by another incarnation, including after PID reuse, PITR, restore, clone, failover, or emergency recovery.

## 1. Executive summary

**CONFIRMED** No core PostgreSQL field, and no documented composite of core fields, uniquely identifies a database incarnation across PITR, physical restore, clone, failover, or logical restore (F5 Phase 3 §4; PG docs URLs §12). A strict incarnation guarantee therefore cannot be delivered by database metadata alone; it requires an external authority whose generation advances outside the database rollback domain.

**CONFIRMED** Authoritative mechanisms provide only parts of the answer: audit logs (RFC 9162) provide signed append-only *detection*, not synchronous rejection; TUF provides rollback rejection via strictly increasing signed metadata versions; fencing-token systems (Chubby, ZooKeeper, etcd, Kleppmann) require the *protected resource* to reject lower tokens on every access. No single examined mechanism closes F5A by itself.

**CONFIRMED** The repository has no external authority, no recovery runbook covering PITR/clone/failover, no startup barrier, and no deployment orchestration capable of enforcing one. `/ready` is hard-coded to 503 by two unavailable probes (`health.py:293-310, 338-382`) and is not a security barrier in any case (INFERRED from Kubernetes docs §12).

**INFERRED** Strongest authority model: owner-controlled control plane holding a TUF-style signed monotonic generation chain, recorded in an append-only registry with witnesses, plus an atomic fencing-token installation at the resource boundary (generation checked on every protected access, outside the DB rollback domain) and a fail-closed startup/recovery barrier enforced by orchestration, not by readiness alone. This is **conditional** on provider facts and operating discipline that are currently UNKNOWN.

**CONFIRMED** Verdict: **NEEDS MORE RESEARCH / NOT READY FOR OWNER DESIGN ACCEPTANCE.** The strict invariant is not proven satisfied by any candidate under current constraints.

## 2. Current repository evidence

- **CONFIRMED** Root: `C:/Users/DELL/Videos/Documents/Project/New folder/New folder/Projects/on git/Samples/3. Clinic appointment/CA v1`. Branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`, 167 status entries (60 modified tracked, 107 untracked). Alembic head `b5c100000001` (`b5c100000001...py:24-25`).
- **CONFIRMED** F-5 documents: `F5U_PHASE1_AUTH_DB_INVESTIGATION.md`, `F5_PHASE2_XID8_DESIGN_INVESTIGATION.md`, `F5_PHASE3_RECOVERY_AND_CONTEXT_ARCHITECTURE_RESEARCH.md`, `A2.2_GROUP2_F5_TRANSACTION_BOUND_CONTEXT_DESIGN_ASSESSMENT.md`, `A2.2_GROUP2_MEMBERSHIP_VISIBILITY_PREREQUISITE_DESIGN.md` (§5.1, §12 item 12). All end NEEDS MORE RESEARCH / NOT READY; none accept a candidate.
- **CONFIRMED** PostgreSQL assumptions: disposable PG 16.15; `docker-compose.yml:3` and `.github/workflows/ci.yml:16` use `postgres:17-alpine`; `setup.sh:60-74` assumes PG 17 data dir; production provider **UNKNOWN** (`docs/security/STAGE4_SECURITY_REMEDIATION.md:1477`: no Render config in-repo).
- **CONFIRMED** Roles/credentials: `backend/app/core/config.py:42-87` defines DSNs, `secret_key` (`:76`), pooling mode (`:75`), signing/outbox keys (`:85-87`). Roles from migrations: `clinicflow_app` group + `clinicflow_rls_runtime` (`ec102d445fbc:57-58,90`, `b1d4f6a90c72:78`), `clinicflow_definer` BYPASSRLS (`d9c2e4b17f60:14,602-618`), `clinicflow_auth` (`e4b7c1d9a206:293-324`), `clinicflow_auth_worker` (`f0a7c3b91e49:65,151-227`), `clinicflow_platform` (`d3a7f1c9b205:296-318`), `clinicflow_public` zero grants (`a1c0d1000001:37-95`), admin `clinicflow_test_admin` (`a21a00000001:28`).
- **CONFIRMED** Startup paths: `backend/app/main.py:22-27` validates secret/pooling at `create_app()`; `config.py:89-94` validates secret in `Settings.__init__` (covers API/worker/CLI/Alembic); no FastAPI lifespan/startup event. `worker.py:157-188` `main()` with `--once/--auth/--interval` and in-process `run_forever` at `:119-136`. `backend/alembic/env.py:12-20` uses migration DSN; `backend/Dockerfile:15` runs `alembic upgrade head && uvicorn …` on every API replica (flagged as a defect in `SR02_PHASE1_DESIGN_REMEDIATION_0_9B.md:985`).
- **CONFIRMED** Health/readiness: `api/v1/health.py:324-335` `/health` is liveness; `:338-382` `/ready` 503 unless all probes OK, but `_probe_public` (`:293-300`) and `_probe_ledger` (`:303-310`) are hard-coded UNAVAILABLE, so `/ready` always 503 (corroborated `A1_IMPLEMENTATION_REPORT.md:26`).
- **CONFIRMED** Deployment/orchestration: `docker-compose.yml` has only `db` + `api`; no worker service, migration job, k8s/Helm/Terraform, `render.yaml`, Procfile, systemd unit, cron, or external scheduler. No external authority, coordinator, barrier, or monitoring config anywhere in the repository.
- **CONFIRMED** Backup/restore docs describe `pg_dump`/`psql` restores (`PHASE2_1_RLS_ROLLBACK_INSTRUCTIONS.md:19-22,29-30,141-145,250`; `PHASE2_1C_RESULTS_REPORT.md:462,516-518`) but no PITR/clone/failover operator runbook exists in `docs/ops/` or elsewhere.
- **CONFIRMED** Owner/signing decisions open: `SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9L.md:64-71` (ANCHOR-1/2/3/6/7 all NOT APPROVED), `PHASE0_9R_A_COMPLETED_SECURITY_DECISION_PACKAGE.md:143,163-167`, `PHASE0_9U_OWNER_DECISION_REGISTER...md:97-100`, `SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md:43,163,588,602`. No signing key identity/custody decision exists.

## 3. Strict invariant and trust assumptions

The invariant must hold across PID reuse, PITR, restore, clone, failover, and emergency recovery. Derived trust requirements:
1. Generation advances outside the database rollback domain (CONFIRMED: physical restores copy DB state; see §12).
2. The protected resource rejects any generation lower than the highest accepted, on every protected access (CONFIRMED fencing requirement, §12).
3. No application process can advance generation or mint a valid generation token on its own (INFERRED from TUF/KMS custody docs).
4. Recovery state uncertainty fails closed (CONFIRMED Chubby "block all application calls" pattern, §12).

**UNKNOWN** whether the owner can operate such authority; **UNKNOWN** provider support; **UNKNOWN** whether existing staff can maintain it.

## 4. External authority options comparison

| Option | What it provides | What it does NOT provide | Verdict |
|---|---|---|---|
| **A. Independent owner-controlled control plane** | Monotonic generation, independent storage, authorization policy, audit, serialization of recovery events (INFERRED design) | Does not by itself fence the DB; requires barrier + DB-side check; availability burden | **INFERRED strongest standalone authority**, unproven operationally |
| **B. Append-only registry** (RFC 9162 CT / QLDB / Azure Confidential Ledger) | Signed append-only evidence, Merkle consistency proofs, tamper evidence; QLDB/Azure give sequenced/hash-chained entries (CONFIRMED §12) | CT explicitly "logs do not themselves prevent misissuance"; requires trusted checkpoint outside, witnesses/monitors, and split-view detection; QLDB end-of-support announced; paid services | **INFERRED useful as evidence/audit layer, not inline fence** |
| **C. Owner-signed generation authorization** (TUF-style signed versions, KMS/HSM keys) | Strictly increasing signed metadata version; clients MUST NOT accept lower versions; root keys offline; threshold signatures; key rotation (CONFIRMED TUF §12) | Does not bind to live DB state; needs verifier at DB/broker; key custody decision open in this repo; freeze attacks bounded by metadata expiry (CONFIRMED) | **INFERRED strongest generation *provenance* mechanism** |
| **D. Managed provider recovery hooks** | External events (RDS `RDS-EVENT-0019/0020/0021`, `0071`; Cloud SQL/Azure/Supabase/Neon control-plane APIs) (CONFIRMED §12) | AWS explicitly unordered/best-effort/may be missing; no provider documents a DB-visible restore/failover event; Neon intentionally hides branch switch behind stable connection string | **UNKNOWN / unsuitable as authoritative fence** |
| **E. Hybrid (A+C+B as evidence + fencing at resource)** | Monotonic signed generation + independent audit + resource-side rejection | Highest complexity; every component must be correct; provider/orchestration prerequisites UNKNOWN | **INFERRED strongest but unproven** |

**CONFIRMED** No option alone is proven sufficient. **INFERRED** Hybrid is the only configuration that covers provenance, detection, and enforcement.

## 5. Generation semantics

**INFERRED design requirements (not implemented):**
- A new incarnation is created by any event that can roll back or duplicate database state relative to a previously accepted authorization context.
- MUST advance: PITR, physical backup restore, logical dump restore, database clone, replica promotion/failover that changes the writable incarnation, emergency XID reset / `pg_resetwal`, infrastructure migration that changes the database identity, registry/authority recovery.
- MUST NOT advance: normal PostgreSQL process restart, crash recovery that rolls forward the same committed state, application restart, rolling deploy of the same generation, replica read-only operation.
- Generations are strictly monotonic and never reused. Generation is bound to database identity (DSN/cluster identifier from the authority, not `system_identifier` alone), environment (production/staging), and deployment identity.
- Old generations are rejected by comparing against the authority's highest accepted generation on every protected access.
- Multiple replicas/app instances share one generation until a recovery event; concurrent recovery operations are serialized by the authority (compare-and-swap / linearizable revision, §12).
- **CONFIRMED** No such semantics exist in the repository.

## 6. Recovery-event classification

| # | Event | New generation? | Reason / evidence |
|---|---|---|---|
| 1 | Normal PostgreSQL restart | No (INFERRED) | Process restart only; committed state unchanged |
| 2 | Crash recovery (roll-forward) | No (INFERRED) | WAL rolls forward same state (PG WAL docs §12) |
| 3 | Physical backup restore | **Yes** (CONFIRMED) | Overwrites state; control file copied |
| 4 | PITR | **Yes** (CONFIRMED) | Restores to prior state; new instance in RDS/Cloud SQL |
| 5 | Logical dump/restore | **Yes** (CONFIRMED) | Fresh cluster/initdb; no lineage link |
| 6 | Database clone | **Yes** (CONFIRMED) | Duplicates state; two writable incarnations |
| 7 | Replica promotion | **Yes** (CONFIRMED) | New writable timeline/epoch |
| 8 | Failover | **Yes** (CONFIRMED) | New writable endpoint; stale writers possible |
| 9 | Emergency XID reset | **Yes** (CONFIRMED) | `pg_resetwal -x/-e` rewrites counters |
| 10 | Infrastructure migration | **Yes if state can be rolled back/duplicated** (INFERRED) | Must be decided by owner per migration |

## 7. Mandatory startup barrier architecture

**INFERRED design (no code exists):**
- Enforcer: an external control-plane/orchestrator gate (Kubernetes readinessGate with missing condition = False; ingress/service membership; or equivalent provider control plane) plus an in-process fail-closed guard in FastAPI, worker, CLI and migration processes. **CONFIRMED** Kubernetes documents readinessGate missing-condition ⇒ False and AND semantics (§12); no doc describes readiness as a *security* barrier (CONFIRMED negative).
- Direct DB connection bypass: **INFERRED** a process with DB credentials can bypass an orchestrator gate; therefore DB-side generation verification on every protected transaction is mandatory (§9).
- PostgreSQL itself enforces no part of the barrier (CONFIRMED: no repo mechanism; no core event for restore).
- Application cannot accept traffic before verification if the in-process guard rejects all protected work until verified (INFERRED); readiness alone is insufficient.
- Workers: must re-register with authority each tick or hold a fenced generation token; stop on mismatch/expiry (INFERRED from fencing docs).
- Already-running process invalidation: authority rejects lower generation on next protected access; long-lived processes must re-attest periodically (INFERRED from Chubby epoch calls).
- In-flight transactions during recovery: must be blocked/quiesced before generation advance; after advance, incomplete transactions are rejected by generation check (INFERRED; 2PC gives only "very high probability", §12).
- Control-plane unavailable after startup: fail closed (deny protected access); never fall back to cached generation beyond a short verified lease (INFERRED, must be owner-decided).

## 8. Atomic recovery protocol (design only)

Steps: (1) detect/initiate recovery → (2) quiesce traffic/workers → (3) owner-authorized generation advance in external authority → (4) durable install/verify in DB (protected table copy, not authoritative alone) → (5) app/worker re-registration → (6) reject stale processes → (7) verify old context cannot be reused → (8) controlled traffic re-enable → (9) audited completion.

**Crash windows and behavior (INFERRED):**

| Window between | Risk if crash | Required behavior |
|---|---|---|
| 1→2 | Recovery started, traffic still flowing | Authority marks generation PENDING; all access denies immediately on PENDING |
| 2→3 | Traffic quiesced, no new generation | Deny; control plane cannot approve old generation |
| 3→4 | Authority advanced, DB copy not updated | DB-side check compares to authority on every access → deny until installed |
| 4→5 | DB updated, apps not re-registered | Stale app tokens lower than authority → deny |
| 5→6 | Some processes re-registered | Only verified processes pass; stale denied |
| 6→7 | Stale processes denied but context rows remain | Generation mismatch rejects old rows; cleanup best-effort |
| 7→8 | Verified but no traffic yet | Deny until orchestrator re-enables readiness |
| 8→9 | Traffic flowing, audit incomplete | Continue deny-on-mismatch; audit eventually consistent; owner review |

**CONFIRMED** PostgreSQL 2PC is only "very high probability" and requires an external transaction manager (§12); it cannot be the sole atomicity mechanism. **INFERRED** the authority's linearizable generation record (etcd revision / consensus CAS) is the atomic pivot; the protocol must never accept an old generation because recovery is incomplete.

## 9. Database-side enforcement options

| Location | Who can modify | Forgeable by clinicflow_app? | Restore rollback? | Suitable? |
|---|---|---|---|---|
| Protected DB generation table | Migrator/definer only (INFERRED) | No if REVOKE enforced | **Yes** — restored with DB | Replica only, not authority |
| SECURITY DEFINER verification function | Owner (definer) | No if re-derives from protected state + authority | Function persists, data may roll back | Useful with external comparison (CONFIRMED definer hardening §12) |
| Backend startup config / GUC | Operator/app | **Yes** (custom GUCs caller-settable) | N/A | **NOT trusted** |
| Extension-internal state | Extension owner | UNKNOWN | UNKNOWN | UNKNOWN; no such extension identified |
| Trusted broker | Broker operator | No, if app has no direct protected access | Broker outside DB | Strongest (INFERRED) |
| Signed generation capability | Key holder | No if verified against protected public key + monotonic version | Signature persists; version check rejects rollback | Strong provenance; needs verifier (CONFIRMED TUF) |

**CONFIRMED** app-writable GUC must not be generation evidence. **INFERRED** every transaction must verify generation via definer/broker against authority; if authority unreachable, deny.

## 10. Threat model / failure modes

| Threat | Prevents | Limits | Detects | Cannot prevent |
|---|---|---|---|---|
| Arbitrary SQL under clinicflow_app | Replay of older generation if DB-side check enforced | GUC forgery of tenant policies remains | Authority mismatch logs | Direct damage to tables within its grants |
| Full FastAPI compromise | Generation minting if signing key external | Data access via runtime DB credentials | Anomalous generation requests | Token minting via stolen app secret/auth DB (F5U §4) |
| Worker compromise | Acting under old generation | Scope of auth-worker role | Re-registration failures | Auth-outbox actions within its narrow grants |
| External authority compromise | — | — | Signed audit trail/consistency proofs | Arbitrary generation changes; needs independent witnesses |
| Signing-key compromise | — | Threshold/offline keys limit single-key theft | CT/registry logging | Forged generations until rotation/revocation detected |
| PostgreSQL superuser compromise | — | — | Audit outside DB | All DB data/state |
| Recovery operator compromise | — | Owner authorization + dual control | Registry history | Malicious authorized restore (process control needed) |
| Stale app instance | Authority rejects lower generation | — | Re-attestation failures | Local in-memory state until next protected access |
| Network partition | Fail closed if authority unreachable | — | Partition alerts | Availability |
| Registry rollback/replay | Signed version + consistency proof detection | External checkpoint required | Monitor/witness | Undetected split view without witnesses |
| Concurrent recovery events | CAS/linearizable authority serializes | — | Revision history | Bugs in coordinator |

**CONFIRMED** Tenant isolation alone does not defeat full application-server compromise.

## 11. Operational and cost analysis

**NOT MEASURED.** Qualitative (INFERRED unless noted):
- Security: hybrid > control-plane-only > signed-only > provider-events-only.
- Availability: external authority becomes a hard dependency; must be HA or fail closed (CONFIRMED fail-closed requirement).
- Recovery complexity: every restore/PITR/clone/failover requires an owner-authorized generation advance step; no such runbook exists (CONFIRMED).
- Auditability: append-only registry + signed versions gives strong evidence (CONFIRMED).
- Provider dependency: UNKNOWN production provider; no provider offers DB-visible restore events (CONFIRMED absence in fetched docs).
- Extension dependency: none strictly required for authority; pgcrypto/HSM optional for signing; UNKNOWN provider support.
- Additional infrastructure: control plane + registry/witness + possibly broker; concrete cost UNKNOWN (no prices invented; QLDB end-of-support noted).
- Free-first deployment: conceptual only; **UNKNOWN** verified provider support; paid managed ledgers are not assumed free.
- Solo-team maintainability: **UNKNOWN / INFERRED low** for full hybrid; high operational burden.
- Key management: owner decision open in repo (§2); offline root, threshold, rotation required by TUF pattern (CONFIRMED).
- Failure recovery: fail closed; no fallback to old generation (INFERRED).

## 12. Provider-specific prerequisites

**UNKNOWN** production provider. What must be verified before any design acceptance: (a) HA external authority reachable from all app/worker processes; (b) orchestration that can enforce readinessGate/fail-closed traffic gating; (c) recovery procedures that advance generation out-of-band; (d) whether pgcrypto/HSM/KMS/broker are available; (e) whether connection pooling is transaction mode (repo requires `session` mode at `config.py:125-148`; `health.py:313-321` only probes declaration). Documented provider facts (CONFIRMED): RDS events external/best-effort/unordered; Cloud SQL/Azure/Supabase restores create new instances/servers or overwrite state; Neon hides branch switch behind stable connection string; Azure says restore cannot be tracked except via activity log. All URLs in §14.

## 13. Unresolved questions

1. Who owns and operates the external authority, and where does its state live relative to DB backups?
2. Which provider, and can it enforce a pre-traffic barrier for app/worker/CLI/migration processes?
3. Which generation model: owner-signed TUF-style versions, append-only registry, or both?
4. Where is signing key custody (owner decision ANCHOR-2 open in repo)?
5. How are in-flight transactions and rolling deployments handled without briefly accepting old generation?
6. Can DB-side verification be enforced on every raw Connection path without a broker?
7. What is the fail-closed availability policy when the authority is unreachable?
8. Who performs and audits generation advancement during emergency recovery?
9. Is the operational burden acceptable for a solo/small team under free-first constraints?

## 14. Authoritative sources

Repository: evidence cited in §2; F5 Phase 1/2/3 reports; `backend/app/main.py`, `worker.py`, `alembic/env.py`, `api/v1/health.py`, `core/config.py`, `docker-compose.yml`, `.github/workflows/ci.yml`, `backend/Dockerfile`, `setup.sh`, docs/security owner-decision packages.

External (all read-only fetched):
- RFC 9162 Certificate Transparency: `https://www.rfc-editor.org/rfc/rfc9162` — append-only Merkle proofs, detection-not-prevention, trusted-third-party and gossip limitations.
- C2SP witness protocol: `https://c2sp.org/tlog-witness@main` — witness checkpoint verification and partition caveat.
- TUF spec 1.0.37: `https://theupdateframework.github.io/specification/latest/` — rollback/fast-forward protection, version MUST NOT decrease, root rotation N+1, offline/threshold keys, freeze limitation; `https://theupdateframework.io/`.
- Sigstore docs: `https://docs.sigstore.dev/about/overview/`, `https://docs.sigstore.dev/logging/overview/`, `https://docs.sigstore.dev/about/security/` — keyless signing, Rekor append-only, monitoring requirement, SLO 99.5% (documented).
- AWS KMS: `https://docs.aws.amazon.com/kms/latest/developerguide/symmetric-asymmetric.html`, `kms-cryptography.html`, `offline-public-key.html` — non-extractable keys, HSM FIPS 140-3 L3, auth/logging.
- GCP KMS: `https://docs.cloud.google.com/kms/docs/hsm`, `https://cloud.google.com/kms/docs/protection-levels` — non-extractable keys, HSM attestation.
- HashiCorp Vault transit: `https://developer.hashicorp.com/vault/docs/secrets/transit` — sign/verify, non-exportable keys.
- Kleppmann fencing: `https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html` — fencing tokens, GC/lease failure, resource must reject lower tokens.
- Chubby: `https://www.usenix.org/legacy/events/osdi06/tech/full_papers/burrows/burrows_html/` — lock acquisition count/sequencer, epoch rejection, block calls under uncertainty.
- ZooKeeper recipes: `https://zookeeper.apache.org/doc/current/recipes.html`; etcd guarantees: `https://etcd.io/docs/v3.5/learning/api_guarantees/`, `https://etcd.io/docs/v3.6/dev-guide/api_concurrency_reference_v3/`.
- PostgreSQL: `https://www.postgresql.org/docs/17/sql-prepare-transaction.html` (very high probability, external TM), `wal-intro.html`, `sql-discard.html` (DISCARD ALL), `continuous-archiving.html`, `app-pgresetwal.html`, `functions-info.html`, `transaction-id.html`.
- Kubernetes: `https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/`, `https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/` (readinessGate missing ⇒ False); Istio caveat `https://istio.io/latest/docs/ops/configuration/mesh/app-health-check/`.
- PgBouncer: `https://www.pgbouncer.org/config.html` (server_reset_query DISCARD ALL; transaction pooling caveat).
- POSIX/Linux: `https://pubs.opengroup.org/onlinepubs/9699919799/functions/rename.html`, `https://man7.org/linux/man-pages/man2/rename.2.html`, `fsync.2.html`; PostgreSQL `durable_rename()` source `src/backend/storage/file/fd.c`.
- Provider docs: AWS RDS events/PITR/EventBridge; Cloud SQL backup-restore; Azure PostgreSQL backup/restore/business continuity; Supabase backups/PITR API/cloning; Neon branch restore — exact URLs recorded in the Phase 3/authority research; headline: no DB-visible restore event, AWS events unordered/best-effort.
- Managed ledgers: AWS QLDB docs (immutable hash-chained journal, digest, end-of-support 07/31/2025), Azure Confidential Ledger docs (append-only, receipts, incrementing transaction ids).

## 15. Independent verification plan

All require separate authorization: (1) authority model proof with linearizable CAS and monotonic generation under concurrent recovery; (2) CRDT/registry/witness split-view tests; (3) signed-generation verification including key rotation/revocation and replay rejection; (4) recovery drills for restart, crash, PITR, physical/logical restore, clone, failover/promotion, XID reset, infrastructure migration; (5) barrier tests for API/worker/CLI/migration/health, rolling deploys, network partitions, coordinator outage; (6) DB-side enforcement tests for every raw Connection path; (7) stale-process and in-flight transaction tests; (8) audit/replay/rollback detection; (9) performance and availability measurement (NOT MEASURED). No tests were run here.

## 16. Final decision criteria answers

1. **Can an external authority guarantee a new trusted generation after every relevant recovery event?** **INFERRED only conditionally** — if it is independent, monotonic, owner-authorized, and wired into every recovery path; no candidate is proven under current constraints.
2. **Can a restored/cloned DB be prevented from accepting its old generation?** **INFERRED yes only via external generation comparison at resource boundary**; DB-internal state alone cannot.
3. **Can the barrier be enforced before every protected access path?** **CONFIRMED not currently**; requires orchestration + in-process + DB-side enforcement redesign.
4. **Can stale FastAPI/worker instances be invalidated?** **INFERRED** via authority rejection on every protected access and periodic re-attestation; UNKNOWN operationally.
5. **Can recovery remain fail-closed during partial failure?** **INFERRED design yes** (PENDING generation denies); UNKNOWN without implementation and tests.
6. **What if authority unavailable?** Fail closed; deny protected access (INFERRED, owner must approve).
7. **Trust assumptions remaining:** authority integrity/availability, witness monitoring, key custody, provider recovery wiring, operator process, no superuser compromise.
8. **Maintainable for small team?** **UNKNOWN / INFERRED unlikely** for full hybrid; simpler models do not meet the strict invariant.
9. **Owner decisions:** authority ownership, generation model, key custody, provider, recovery runbook, fail-closed policy, barrier enforcement, authorization for implementation design/tests.
10. **Status:** **NEEDS MORE RESEARCH.** Do not proceed to implementation design until owner decisions and provider facts are resolved.

**F-5 remains open. No candidate accepted. No implementation, database connection, test, benchmark, or Git operation performed. STOP and await explicit owner review.**
