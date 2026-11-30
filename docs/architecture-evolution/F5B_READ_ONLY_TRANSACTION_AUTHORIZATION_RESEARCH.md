# F-5B — Read-Only Transaction Authorization Architecture Research

**Mode: READ-ONLY RESEARCH AND DESIGN. No implementation, database access, test execution, benchmark, or Git mutation performed.**
**F-5 remains open. No candidate is accepted. Batch 1 remains unauthorized.**

Labels: **CONFIRMED** (directly supported by repository or authoritative external evidence), **INFERRED** (reasoned from documented facts), **UNKNOWN** (cannot be established from available evidence), **NOT MEASURED** (requires authorized implementation/runtime testing).

## 1. Executive summary

**CONFIRMED** The repository currently has no READ ONLY transaction path to authorize: the only match for READ ONLY terminology is a test name (`backend/tests/test_ir09_readiness.py:480`). The research is therefore forward-looking.

**CONFIRMED** PostgreSQL has no SQL-observable, transaction-bound, tamper-proof authorization-state primitive. GUCs are caller-settable; `pg_stat_activity`/PID/XID functions are observational signals; `pgcrypto` provides HMAC but explicitly "No support for signing" and no asymmetric signature verifier; C hooks (ProcessUtility/ExecutorStart/Xact callbacks) exist but are not SQL-facing and no core/contrib extension exposes verified authorization state.

**CONFIRMED** `pg_current_xact_id_if_assigned()` can read the current top-level XID inside a SECURITY DEFINER function without a write in READ ONLY, and `pg_current_xact_id()` can assign one even in READ ONLY on a primary. But XID existence is not authorization, and no documented mechanism binds a pre-existing authorization record to a future/current XID without a protected write or backend-local trusted state.

**INFERRED** No candidate is proven to satisfy both invariants. Strongest partial paths: (D) hardened SECURITY DEFINER verification of a previously established context plus live membership check, and (E) a broker with per-principal DB identity (Cloud SQL IAM / Azure Entra style) as an independent boundary. Neither alone proves exact transaction binding or recovery-generation rejection.

**CONFIRMED** Verdict: **NEEDS MORE RESEARCH / NOT READY FOR OWNER DESIGN ACCEPTANCE.**

## 2. Repository state and current architecture

- **CONFIRMED** Root `C:/Users/DELL/Videos/Documents/Project/New folder/New folder/Projects/on git/Samples/3. Clinic appointment/CA v1`; branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`, 167 status entries (60 modified, 107 untracked). Alembic head `b5c100000001` (`b5c100000001...py:24-25`).
- **CONFIRMED** Prior reports: `F5U_PHASE1_AUTH_DB_INVESTIGATION.md`, `F5_PHASE2_XID8_DESIGN_INVESTIGATION.md`, `F5_PHASE3_RECOVERY_AND_CONTEXT_ARCHITECTURE_RESEARCH.md`, `F5A_EXTERNAL_GENERATION_AUTHORITY_RECOVERY_BARRIER_RESEARCH.md`, plus `A2.2_GROUP2_F5_TRANSACTION_BOUND_CONTEXT_DESIGN_ASSESSMENT.md` and `A2.2_GROUP2_MEMBERSHIP_VISIBILITY_PREREQUISITE_DESIGN.md`. All remain NEEDS MORE RESEARCH / NOT READY.
- **CONFIRMED** Ledger `app_private.request_context` (`f0a7c3b91e46:52-78`): PK `(backend_pid, backend_start, nonce)`, kind CHECK, expiry CHECK, RLS, definer-owned, REVOKE ALL from app roles; no `xid8`, no generation column. Writers/getters/grants at `f0a7c3b91e46:83-185,190-243,252-344`, overrides in `a20000000001:43-315`; `f0a7c3b91e4b:81-87` re-owns ledger tables to CURRENT_USER and pins definer search_path; cleanup bearer nonce at `a23b00000001:35-99`.
- **CONFIRMED** Nonce/session validation: proof regex + SHA-256 of `ctx:` proof (`f0a7c3b91e46:106-153`; `f0a7c3b91e45:22-24,57-83,88-179,184-314,319-343`); family revocation on reuse (`f0a7c3b91e45:254-266`).
- **CONFIRMED** Kind gates: `kind IN ('user','clinic','public')` (`f0a7c3b91e46:58-59`); `trusted_staff_clinic_id` excludes public (`a20000000001:290-315`); `trusted_clinic_user_id` is kind='clinic' only (`b5c100000001:36-56`).
- **CONFIRMED** Head policies: ~26 base policies still caller-GUC-driven (`ec102d445fbc:168-560`; `b4e7c2a91d38:79-146`; `c2e8b47f1a63:50-94`; `f0a7c3b91e4c:55-76,173,192-194`); only four use trusted getters (`a22g10000001:49-94`). No FORCE RLS anywhere (`f0a7c3b91e4c:58` is explicit NO FORCE). `INFERRED` ~21-24 of ~28 policies remain GUC-dependent.
- **CONFIRMED** Definer functions hardened with pinned search_path/selective grants (`f0a7c3b91e4b:60-72,86-87`); anomaly: `is_active_clinic_admin(uuid)` owner is migration/admin role (`a21a00000001:28-29`).
- **CONFIRMED** Connection/pool: `backend/app/db/session.py:14-25` runtime engine (pool_pre_ping, 10+20, READ COMMITTED); four RLSSession factories `:309-315,359-365,436-442,521-527`; after_begin GUC replay `:265-271` (no nested check) and trusted re-establishment `:274-306` (skips nested `:285-286`); raw engine bypasses in `cli.py:72`, `worker.py:67-68,98`, `health.py:246,272`, `session.py:215`. `config.py:71-75,125-148` allows only `session` pooling; provider UNKNOWN.
- **CONFIRMED** No pgcrypto/HMAC/JWT verification in migrations; JWT is app-side HS256 (`backend/app/core/security.py:7,42-83`); nonce-bound cleanup is a random bearer token, not a signed capability (`a23b00000001:7,74`).

## 3. F-5 security invariants

Both invariants are preserved unmodified: (1) context for one transaction must never be accepted by another; (2) context from one backend/database incarnation must never be accepted by another, including PID reuse, PITR, restore, clone, failover, emergency recovery. Practical uniqueness is not accepted as a substitute. F5A's generation authority and barrier remain research candidates, not approved architecture.

## 4. Read-only PostgreSQL semantics (authoritative)

**CONFIRMED** `https://www.postgresql.org/docs/17/sql-set-transaction.html`: READ ONLY disallows INSERT/UPDATE/DELETE/MERGE/non-temp COPY FROM, DDL, GRANT/REVOKE, TRUNCATE, EXPLAIN ANALYZE/EXECUTE of those; explicitly "a high-level notion of read-only that does not prevent all writes to disk".

**CONFIRMED** `https://www.postgresql.org/docs/17/runtime-config-custom.html` and `sql-set.html`/`functions-admin.html`: custom two-part GUCs are placeholders; any user can set session-local values; `set_config(..., true)` is transaction-local. Not a trust boundary (INFERRED security conclusion).

**CONFIRMED** `https://www.postgresql.org/docs/17/functions-info.html` and primary source `src/backend/utils/adt/xid8funcs.c`: `pg_current_xact_id_if_assigned()` returns NULL if no XID assigned; `pg_current_xact_id()` calls `GetTopFullTransactionId()` (assigning if needed) with `PreventCommandDuringRecovery` (standby-only rejection) and no READ ONLY check → it can assign an XID in READ ONLY on a primary.

**CONFIRMED** `https://www.postgresql.org/docs/17/ddl-rowsecurity.html`, `sql-createpolicy.html`: policies are SQL expressions run with query privileges; can call functions including `current_setting`; `FORCE ROW LEVEL SECURITY` still bypassed by superusers/BYPASSRLS; no built-in transaction-bound policy context found (UNKNOWN as absence).

**CONFIRMED** `https://www.postgresql.org/docs/17/sql-createfunction.html`: SECURITY DEFINER switches effective user, not transaction; ownership/EXECUTE/search_path hardening mandatory (`pg_temp` last, REVOKE PUBLIC, selective GRANT, single-transaction creation); STABLE is snapshot-scoped, not transaction identity.

## 5. Candidate A — xid8 without per-transaction ledger writes

**CONFIRMED** A definer function can call `pg_current_xact_id_if_assigned()` inside the caller's transaction and read the top-level XID without a write or XID allocation (§4).

**CONFIRMED** XID assignment is possible in READ ONLY via `pg_current_xact_id()`, but this consumes an XID and proves only that a transaction exists — not authorization (§4).

**UNKNOWN** whether any documented PostgreSQL API can pre-register a *future* transaction identity; no such mechanism was found. A read-only transaction cannot claim a pre-existing record by comparing XIDs alone unless the record is already bound to that XID — which requires a prior write or protected mapping (INFERRED).

**INFERRED** Claim operations would race: two transactions could read the same unconsumed record; without a protected atomic consume (write) or backend-local trusted state, replay cannot be prevented. No claim protocol is documented.

**CONFIRMED** Absence of an ordinary DML write does not preserve binding: the XID is known but nothing trustworthily associates it with the authorization record. Candidate A alone: **NOT SUFFICIENT**.

## 6. Candidate B — signed short-lived capability

**CONFIRMED** `pgcrypto` provides `digest`, `hmac` (symmetric MAC) and PGP encryption; docs state "No support for signing"; no `pgp_verify_sig`/asymmetric verifier exists in core/pgcrypto (`https://www.postgresql.org/docs/17/pgcrypto.html`; `pgcrypto--1.3.sql`). `pgjwt` is HMAC-only with an open TODO for public keys (`https://github.com/michelp/pgjwt`). Supabase notes pgjwt deprecated on PG17. No provider-supported asymmetric SQL verifier established (UNKNOWN).

**CONFIRMED** PostgreSQL 18+ OAuth support (`https://www.postgresql.org/docs/current/auth-oauth.html`, `oauth-validators.html`) provides a framework where the server cannot check the token itself; custom validator modules perform connection-time validation; identity available via `system_user`. This is authentication at connect, not a SQL-callable transaction verifier. Provider availability UNKNOWN.

**CONFIRMED** Sender-constraining RFCs: RFC 8705 mTLS certificate-bound tokens require the protected resource to compare token certificate thumbprint; RFC 9449 DPoP requires unique proofs per request with `jti` replay detection; RFC 8471 Token Binding is effectively infeasible/abandoned. PostgreSQL core is bearer-only; `clientcert=verify-full` binds a connection to a client certificate, not an RFC 8705 token (INFERRED).

Critical questions:
1. Transaction binding: **UNKNOWN** — no documented DB mechanism; signature alone does not bind to XID.
2. Arbitrary SQL copy into another transaction: **INFERRED yes** if capability is a bearer string in GUC/table.
3. Same capability on second connection: **INFERRED yes** without sender constraint or single-use consumption.
4. Backend-local state required: **INFERRED yes** for non-write binding.
5. Signature verification alone: **CONFIRMED no** replay prevention.
6. Membership revoked before expiry: **INFERRED** offline signed tokens have no central revocation (CrunchyData OAuth validator docs: "tokens cannot be centrally revoked using this method"); only online introspection provides central revocation at a network call per auth.
7. Compromised FastAPI minting: **CONFIRMED yes** if signing key in app (current architecture, F5U §4); requires independent signing authority.
8. Independent signing authority: **INFERRED necessary** for app-compromise resistance.

Candidate B alone: **NOT SUFFICIENT**.

## 7. Candidate C — protected backend-local / extension-internal state

**CONFIRMED** C-level APIs exist: `ProcessUtility_hook`, `ExecutorStart_hook`/`ExecutorRun/Finish/End/CheckPerms`, `RegisterXactCallback`, `RegisterResourceReleaseCallback` (primary source headers `src/include/tcop/utility.h`, `executor/executor.h`, `access/xact.h`, `utils/resowner.h`; docs `https://www.postgresql.org/docs/17/xfunc-c.html`). They are plugin globals/callbacks, not SQL-visible state.

**INFERRED** Ordinary SQL can only reach such state if a loaded C extension explicitly exposes an SQL function; no generic SQL interface documented.

**UNKNOWN** whether any core/contrib extension exposes verified authorization state; none found. Managed-provider support for arbitrary C extensions UNKNOWN (repo has only btree_gist/plpgsql; `A2.2_GROUP2_PUBLIC_DEFINER_CONTRACT_CORRECTION_ADDENDUM.md:101,165`).

**CONFIRMED** `set_config(..., true)` is transaction-local but caller-settable (§4); not protected.

**INFERRED** Backend-local state would be cleared on backend reuse/restart by design but not tied to trusted generation; leak between clients possible if reset hooks missing (PgBouncer `server_reset_query` defaults DISCARD ALL in session pooling but not transaction pooling — `https://www.pgbouncer.org/config.html`). No proven safe mechanism. Candidate C: **UNKNOWN / NOT PROVEN**.

## 8. Candidate D — SECURITY DEFINER read-only verification

**CONFIRMED** A definer function can be owned by `clinicflow_definer`, pinned `search_path = pg_catalog, public` with `pg_temp` last, PUBLIC revoked and selective EXECUTE (PG docs §4; repo pattern `f0a7c3b91e4b:60-72,86-87`). It can consult protected state (ledger/generation replica) and the current XID without writing.

**CONFIRMED** It can perform live membership checks: `is_active_clinic_admin_for_clinic_context(uuid)` re-reads membership and clinic status per call (`b5c100000001:60-94`); `begin_clinic_context` validates active membership (`a20000000001:212-219`).

**CONFIRMED** Limitations: arguments such as `clinic_id` may still be caller-controlled in head policies (`b4e7c2a91d38:105,117,122,133` use `app.current_clinic_id()`); the function cannot create transaction binding from nothing — it verifies a previously established context. Concurrency/snapshot: STABLE functions see statement snapshot; revocation is statement-granular under READ COMMITTED (`b5c100000001:16-17`), so a transaction already in flight may continue until its ledger TTL (≤5 min, INFERRED from F5U §5).

**INFERRED** With external generation supply (F5A) and protected generation replica, D can reject old-generation contexts. But arbitrary SQL under `clinicflow_app` can still forge GUC-driven policies independent of D. Candidate D: **strongest in-DB verifier, not a complete solution**.

## 9. Candidate E — trusted authorization broker

**CONFIRMED** PgBouncer has its own user DB and `auth_query` loads DB password hashes; it can authenticate via cert/LDAP/PAM, but this is DB-role/credential handling, not independent end-user membership (`https://www.pgbouncer.org/config.html`). AWS RDS Proxy separates client IAM from DB secrets/credentials (`https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy-connecting.html`) — again DB roles, not end-user authorization.

**CONFIRMED** Cloud SQL IAM database authentication grants DB privileges to individual IAM users/service accounts and creates DB accounts per principal (`https://docs.cloud.google.com/sql/docs/postgres/iam-authentication`); Azure Entra maps tokens to DB roles by unique user ID (`https://learn.microsoft.com/en-us/azure/postgresql/security/security-entra-concepts`). These are connection-time authenticated identities — closer to an independent boundary.

**INFERRED** A genuine broker must own all protected connections (app cannot bypass), independently authenticate end users (not forward app claims), check membership live, verify generation, and reject stale instances. That requires new infrastructure and provider support (UNKNOWN). Full FastAPI compromise: **INFERRED** limited only if broker independently authorizes every action; otherwise valid app-controlled sessions remain usable. Candidate E: **strongest conceptual boundary, highest dependency/cost**.

## 10. Additional alternatives

**CONFIRMED** Connection-time identity via OAuth validator (`system_user`), client-cert CN mapping (`https://www.postgresql.org/docs/current/auth-cert.html`), and native IAM DB auth are documented ways for the DB to know an authenticated principal rather than an app-supplied GUC. They are per-connection, not per-statement membership verification.

**INFERRED** Database-per-tenant isolation would remove cross-tenant RLS reliance but multiplies operational cost and does not solve read-only transaction binding or app-server compromise.

**UNKNOWN** any extension providing per-transaction capabilities without writes. No recommendation made.

## 11. Transaction and pooling compatibility

**CONFIRMED** Repo uses autobegin, after_begin Session hooks, savepoints (`notifications.py:273,439`; `availability_ops.py:291,323`), multiple sessions per request (auth+runtime), raw engine paths bypassing hooks, and `session` pooling validation (`config.py:125-148`). No READ ONLY usage. No `ConnectionEvents`/`PoolEvents` hooks (INFERRED by grep).

**CONFIRMED** READ ONLY DEFERRABLE requires SERIALIZABLE and READ ONLY (`sql-set-transaction.html`); REPEATABLE READ uses transaction snapshot; READ COMMITTED re-reads per statement. Savepoint rollback cancels `SET LOCAL` values (docs); `pg_current_xact_id()` returns top-level XID inside subtransactions. Pooler transaction mode is incompatible with session-based context (PgBouncer docs); repo forbids it but cannot prove production mode (UNKNOWN).

**INFERRED** No existing mechanism can guarantee authorization before every protected query across all listed paths; timing window exists for raw Connection paths and any path where context is established after first query.

## 12. Membership revocation and stale authorization

**CONFIRMED** Head policies do not check membership per statement (§2); membership validation happens in `resolve_clinic`/`begin_clinic_context` and helper functions; revocation is statement-granular under READ COMMITTED (`b5c100000001:16-17`) with bounded ledger TTL ≤5 min (INFERRED from `a20000000001:245-249`). An in-flight transaction may continue after revocation.

**CONFIRMED** Offline signed tokens have no central revocation (CrunchyData validator docs); online introspection provides central revocation at a network call. Documented lifetimes: AWS RDS IAM token 15 min and "only used for authentication and doesn't affect the session after it is established"; Cloud SQL token 1 hour, group propagation ~15 min; RFC 6960 OCSP uses thisUpdate/nextUpdate with no fixed numeric delay and warns replay of old good responses.

**INFERRED** A database-side live membership check is necessary for immediate revocation; caching is safe only within an explicitly accepted staleness bound; authority unavailability must fail closed.

## 13. F-5A generation authority integration

**INFERRED** Any viable read-only mechanism must include: signed monotonic generation chain (TUF-style versions), external authority freshness check, append-only registry evidence/witnesses, recovery barrier, DB-side generation verification, stale-process rejection. Putting a generation number in a signed token is **not sufficient** without a trusted freshness check: a restored database can still verify an old token if it does not learn that a new generation exists.

**CONFIRMED** F5A research §§4-9: DB-internal generation state rolls back with restore; fencing requires external authority; no provider DB-visible restore event; `/ready` is not a security barrier. A read-only capability from an earlier generation must be rejected by comparing against the external authority at resource boundary (INFERRED).

## 14. Threat model

| Threat | Prevented / limited / detected / not prevented |
|---|---|
| Arbitrary SQL under clinicflow_app | **INFERRED** definer verification limits ledger forgery; GUC policies remain forgeable; no write-based claim fence |
| Full FastAPI compromise | **CONFIRMED** not prevented by D; **INFERRED** limited only by E with independent user auth |
| Capability replay | **CONFIRMED** signature alone insufficient; **INFERRED** sender-constrained tokens or single-use consumption needed |
| Forged function arguments | **INFERRED** definer must re-derive identity from protected state, not trust clinic/user args |
| Membership revocation | **INFERRED** at next clinic resolution; in-flight txn may continue ≤ TTL |
| Recovery/PITR | **INFERRED** only external generation comparison rejects old context |
| Authority unavailable | **INFERRED** fail closed required |

## 15. Candidate comparison table

| Candidate | Works in READ ONLY | Transaction binding | Arbitrary SQL forgery resistance | Replay resistance | Recovery compatibility | Provider dependency | Complexity |
|---|---|---|---|---|---|---|---|
| xid8 without ledger writes | Yes (XID readable/assignable) — CONFIRMED | **UNKNOWN / not established** | Low alone | Low alone | Within live cluster only | Low (PG-native) | Medium |
| Signed capability | Yes in principle — INFERRED | **UNKNOWN** | Medium if key external; current app key in-process = low | **CONFIRMED no** without sender constraint | Needs generation + freshness | UNKNOWN; pgcrypto HMAC only, no asymmetric verifier | High |
| Protected backend-local state | Unknown | Unknown | Unknown | Unknown | Unknown | Extension/provider UNKNOWN | High |
| SECURITY DEFINER verification | Yes — CONFIRMED | Verifies pre-existing context only | Medium/high if args re-derived | Depends on ledger/claim | With F5A generation | Low | Medium |
| Trusted broker | Yes (INFERRED) | Per-request/connection, not inherently per-txn | High if owns connections | High if independently authenticates | Needs generation integration | High/new infra | Very high |
| Connection-time OAuth/cert identity | Yes at login | Per-connection, not per-statement | High for identity | Medium | Needs generation | PG18+/provider UNKNOWN | High |

## 16. Failure-mode matrix

| Failure scenario | Expected behavior | Can stale/forged context be accepted? | Required safeguard |
|---|---|---|---|
| READ ONLY transaction starts | Context must be verified before protected query | INFERRED yes if hook omitted | Definer verification + full path coverage |
| XID not assigned | if_assigned NULL → deny | No | Fail-closed NULL |
| Missing authorization context | Deny | No | Protected state lookup |
| Forged GUC | Ignored by definer ledger check | **Yes for legacy GUC policies** | Redesign GUC policies |
| Forged function arguments | Re-derive from protected state | No if implemented | Argument validation |
| Capability replay | Reject outside its binding | **Yes without sender constraint/consumption** | mTLS/DPoP-like or single-use |
| Cross-connection replay | Reject | **Yes for bearer token** | Connection binding |
| Backend reuse | Re-establish per transaction | Unknown | Two-layer events + reset |
| PID reuse | XID/generation, not PID | No within generation | Transaction/generation binding |
| Savepoint rollback | XID stable; context retained | No within transaction | Xact semantics |
| Transaction rollback | Context not committed | No | MVCC |
| Membership revoked | Deny at next resolution; in-flight may continue | INFERRED ≤ TTL | Live membership check |
| Generation changed | Reject old generation | **Yes without external freshness** | F5A authority |
| PITR or restore | New generation required | **Yes from DB alone** | External generation + barrier |
| Coordinator unavailable | Fail closed | No | Deny-by-default |
| Stale application process | Rejected by generation check | Unknown | Re-attestation |

## 17. Provider and extension prerequisites

**UNKNOWN** production provider. Mandatory verifications: extension availability (`pgcrypto`, any JWT validator), PG version (18+ for OAuth validator framework), provider support for per-principal DB identity (Cloud SQL IAM/Azure Entra style), connection pooling mode, ability to enforce broker/authority reachability, and recovery procedures that advance generation. Repo has only btree_gist/plpgsql (`A2.2_GROUP2_PUBLIC_DEFINER_CONTRACT_CORRECTION_ADDENDUM.md:101,165`).

## 18. Performance and operational analysis

**NOT MEASURED.** Cost drivers (INFERRED): per-transaction definer verification; live membership checks; external authority calls per request; key management; broker infrastructure; fail-closed availability impact; pooler reset overhead. No figures asserted. Free-first feasibility UNKNOWN; full hybrid likely high operational burden for a small team.

## 19. Unresolved risks

1. No proven way to bind authorization to exact current transaction without a protected write or backend-local trusted state.
2. `pgcrypto` cannot verify asymmetric signatures; provider support for any verifier UNKNOWN.
3. Bearer capability replay/sender-constraint unresolved for DB connections.
4. Live membership revocation delay and offline-token non-revocability.
5. F5A generation freshness still research candidate; restored DB may accept old signed tokens.

## 20. Independent verification plan

All require separate authorization: (1) prove or disprove transaction binding via XID/definer without write; (2) test capability forgery/replay across connections/backends; (3) membership revocation timing tests; (4) definer ACL/search_path/argument-forgery tests; (5) READ ONLY/SAVEPOINT/rollback/reconnect tests; (6) raw engine path coverage; (7) F5A generation mismatch/PITR/clone tests; (8) performance measurement. No tests were run here.

## 21. Final recommendation and decision criteria answers

1. **Can any candidate safely authorize READ ONLY transactions?** **INFERRED partially** — definer verification can check pre-existing context; no candidate proves full binding.
2. **Can it bind authorization to the exact current transaction?** **CONFIRMED not established** by any candidate without a protected write/state.
3. **Can arbitrary SQL under clinicflow_app forge or replay it?** **INFERRED** ledger forgery limited by D; GUC policies and bearer replay remain.
4. **Can it enforce live clinic membership revocation?** **INFERRED** via definer live checks, with bounded delay; in-flight transactions may continue.
5. **Can it reject authorization from a previous database generation?** **INFERRED only with F5A external freshness**; token generation alone insufficient.
6. **Can it work across all relevant transaction/connection paths?** **CONFIRMED no** with current Session-only hooks.
7. **Does it require extension/provider features?** **UNKNOWN** for asymmetric verification; likely new infra for broker/generation authority.
8. **Trust assumptions remaining:** authority/key custody, provider support, definer hardening, membership freshness, no superuser compromise, full path coverage.
9. **Strongest candidate:** **D + E + F5A generation** (hardened definer verification behind an independently authenticating broker with external generation freshness) — still unproven and high cost.
10. **Status:** **NEEDS MORE RESEARCH.** Do not proceed to implementation design until owner decisions and provider facts are resolved.

**F-5 remains open. No candidate accepted. No implementation, database connection, test, benchmark, or Git operation performed. STOP and await explicit owner review.**
