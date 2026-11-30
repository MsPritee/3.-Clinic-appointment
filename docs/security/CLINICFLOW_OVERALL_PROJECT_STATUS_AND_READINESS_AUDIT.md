# ClinicFlow — Overall Project Status and Readiness Audit

**Audit date:** 2026-11-14 (system date; the commissioning brief named 13 November 2026 — the actual date is used and disclosed)
**Repository:** `CA v1` (working tree at branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`)
**Audit type:** Consolidated, evidence-based, read-only status and readiness audit
**Audience:** Repository owner / decision authority
**Gate under audit:** G2 — recorded as **`PARTIAL`** throughout the source record; not moved by this audit
**Migration head:** `d2e4f7a1b903` (source-verified chain; live `alembic current` **not** run → `BLOCKED`)

> **Audit-only statement.** This audit created exactly one file: this report. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, container, CI configuration or deployment was created, changed or executed. No database was contacted. No SQL, Alembic, pytest, container or worker command was run. No commit, tag, push, merge or rebase was performed. No cleanup, redaction, deletion or evidence capture was performed. No existing file was modified. See §15.4.

---

## 0. How to read this report

### 0.1 Status labels (used exactly, throughout)

| Label | Meaning in this report |
|---|---|
| **VERIFIED COMPLETE** | The phase, gate or control has recorded execution evidence (tests, migration round-trip, DB probes) in the repository evidence record, and the claim is consistent with the source inspected. It was **not re-executed** in this audit; the evidence is historical. |
| **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** | The work exists as a complete document or design, but no independent reviewer or execution evidence has accepted it. Documentation is not completion of the control. |
| **PARTIALLY COMPLETE** | Some components are implemented and evidenced; at least one material component is design-only, blocked, deferred or open. |
| **IN PROGRESS** | Work is actively underway and not yet reviewable as complete. |
| **BLOCKED** | Cannot proceed or cannot be claimed without a decision, credential, environment, evidence or independent review that does not exist. |
| **DEFERRED** | Explicitly postponed by a recorded decision; not a defect claim and not a completion claim. |
| **NOT STARTED** | No implementation work exists. Design documents may exist. |
| **REQUIRES REVIEW** | A claim, count, verdict or artifact exists but is inconsistent, stale or unverified and must be reconciled before it can be relied on. |

Classification tags used for individual claims: `VERIFIED IN SOURCE` (re-read in this working tree at the cited line), `DOCUMENTED ONLY`, `PROPOSED`, `NOT VERIFIED`, `NEEDS CLARIFICATION`, `NEEDS OWNER DECISION`, `BLOCKER`, `BLOCKED – OD-5`.

### 0.2 Evidence discipline

1. A design document, a green historical test run, or a self-declared verdict is **not** evidence that a control exists today. Where the source and the document disagree, the source is reported and the disagreement is recorded.
2. Nothing in this audit is presented as a new test result. Every test claim is labelled with its recorded date and scope, or `SPECIFIED – NOT EXECUTED`.
3. All live-database facts are `BLOCKED – OD-5`. No catalog, role, grant, policy count, row count or status value is asserted as current.
4. Security claims are stated at the layer they were verified: source text, migration text, historical disposable-DB execution, or independent review. Layers are not silently combined.

---

## 1. Executive summary

### 1.1 Overall verdict

**ClinicFlow is not ready for Phase 1 implementation, not ready for G2 closure, and not production-ready.**

The shipped application is a real, working multi-tenant clinic system with meaningful security work already landed: restricted runtime role, RLS on 26 tables, split membership policies, a users security-column trigger, dedicated platform/auth credentials, privileged definer functions, request-scoped context replay, and a substantial historical negative-test programme.

However, the **account-takeover trust boundary is still open in the shipped code**, and the entire corrective design that would close it exists only on paper. The latest design documents (0.9D–0.9J) are self-declared `READY FOR INDEPENDENT RE-REVIEW`; no independent re-review of 0.9J is recorded. The last independent gate (0.9C) verdict, `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`, still stands against the programme. G2 has never been evaluated on a live catalog in this audit and every one of its 20 acceptance criteria is `NOT RUN` except two that are explicitly open (`G2-02 NEEDS CLARIFICATION`, `G2-20 NEEDS OWNER DECISION`).

### 1.2 Phase scorecard

| # | Major phase / workstream | Status | Basis |
|---|---|---|---|
| 1 | Initial audit and G0 baseline | **VERIFIED COMPLETE** | Audit artifacts present; G0 recorded "Done (validated)" in the plan |
| 2 | Stage 1 — RLS + restricted role foundation | **VERIFIED COMPLETE** | Disposable-DB evidence recorded; policies and role re-read in source |
| 3 | Stage 2 — self-escalation hardening | **VERIFIED COMPLETE** | Membership split + users guard trigger evidenced; source re-read |
| 4 | Stage 3 — request context / session audit | **VERIFIED COMPLETE** | `RLSSession` replay + request-session fix evidenced |
| 5 | Stage 4a — privileged functions | **VERIFIED COMPLETE** | 12 definer functions, grants/revokes and round-trip recorded |
| 6 | Stage 4b/4c readiness and remediation design | **PARTIALLY COMPLETE** | Readiness review + design complete; B3/platform blocked; no implementation |
| 7 | Stage 5 — FORCE RLS + role de-privileging | **DEFERRED** | O11 approved deferral with four unexecuted prerequisites |
| 8 | SR-02 Phase 0 implementation (0A–0.7) | **VERIFIED COMPLETE** | 7 slices implemented on disposable DB with recorded suites |
| 9 | Phase 0.8/0.8A/0.8B/0.8C design | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** | 0.8C verdict is a recommendation; later gate rejected the successor design |
| 10 | Phase 0.9 owner decisions | **PARTIALLY COMPLETE** | O1–O9/O11 recorded 2026-11-08; O10/O12 pending; no signed authorization |
| 11 | Phase 1 pre-implementation gate | **VERIFIED COMPLETE** | Gate executed; outcome `NOT READY – DESIGN OR SECURITY CLARIFICATION REQUIRED` |
| 12 | Phase 1 independent gate (0.9C) | **VERIFIED COMPLETE** | Independent gate executed; outcome `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN` |
| 13 | Phase 1 design remediation (0.9D–0.9J) | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** | Six remediation rounds; no independent review of 0.9J |
| 14 | Phase 1 implementation (Slices 1–4) | **NOT STARTED** | No migration, code, test or cutover exists |
| 15 | G2 closure | **BLOCKED** | 20 criteria unevaluated; OD-5 blocks live evidence; patient residual open |
| 16 | Phase 2 — role-aware policies / public projection | **NOT STARTED** | Design only; O10 residual remains |
| 17 | Phase 2/3/4b — outbox, worker, registration/reset/verify | **BLOCKED** | Raw token in outbox body; worker path unapproved; B3 open |

**Counts:** 8 **VERIFIED COMPLETE**, 2 **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED**, 2 **PARTIALLY COMPLETE**, 2 **BLOCKED**, 2 **NOT STARTED**, 1 **DEFERRED** (17 workstreams).

### 1.3 Top five blockers

| Rank | Blocker | Why it blocks |
|---|---|---|
| 1 | **N7 is open in shipped code** — caller-settable identity GUCs still drive authorization; runtime role can still execute F2/F7/F8 and can `SELECT auth_sessions` | A forged `app.current_user_id` plus the readable refresh-hash table is an account-takeover path. The fix is designed (Phase 1) but not implemented. |
| 2 | **Phase 1 design is not independently re-reviewed after 0.9J** | 0.9J self-declares `READY FOR INDEPENDENT RE-REVIEW`; the binding independent verdict (0.9C) remains `NOT READY`. No implementation may start on an unreviewed design. |
| 3 | **G2 cannot close** | All 20 G2 criteria are `NOT RUN`/open; OD-5 blocks every live catalog and outbox fact; FORCE RLS is 0; the 29-vs-30 policy count is unreconciled against a live catalog. |
| 4 | **Worker / outbox security is unresolved** | The worker opens a runtime session with no context or claims; the raw authentication token remains in `notification_outbox.body` (AF-14); activation is disabled by design. |
| 5 | **Authentication lifecycle is incomplete** | `reset_password` still performs a direct `auth_sessions` UPDATE (U3); registration/reset/verify remain blocked (B3); `auth_tokens` DML remains on the runtime role (B4). |

### 1.4 Can implementation proceed?

**No.** Not Phase 1, not Stage 4b, not Stage 5, not the worker, not a production deployment.

The only authorized next action is an **independent re-review of `SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md`**, followed by explicit owner closure of the open decisions (`O10`, `O12`, `OD-5`, `OD-16`, `ANCHOR-1`–`ANCHOR-7`) and the `U`/`D`/`OD` items. Phase 1 feature work, any slice, any database connection, any credential change, any deployment and any G2 claim remain unauthorized.

### 1.5 Single next action

> Commission and record an independent re-review of `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` against 0.9I, 0.9H, the 0.9C register and F9/F10. Do not start implementation, do not contact the database, and do not move G2 until that review is recorded and the owner acts on it.

---

## 2. Scope, method, evidence standard and limitations

### 2.1 In scope

- Repository state: git branch/commits, working-tree modifications, file inventory.
- All security documentation relevant to readiness, including Stage 2/3/4, Stage 4b, SR-02 Phase 0 and Phase 1, and 0.9–0.9J.
- Backend application source that implements identity, tenancy, RLS context and privileged-function call sites.
- Alembic migration chain and its role/grant/policy text.
- Test inventory and recorded test results (historical only).
- CI, container and environment-sample configuration relevant to security verification.
- Decision register O1–O11 and the 0.9A–0.9J program.

### 2.2 Out of scope / deliberately not done

- No live database connection, catalog read, SQL execution, migration, downgrade or seed.
- No test execution, lint execution, build, container start or worker start.
- No secret inspection beyond what is committed in `.env.example` and configuration defaults.
- No code review of the entire product surface (frontend, billing logic, reporting logic) beyond the security-critical paths needed for this readiness judgment.
- No remediation, fix, commit, push or branch change.

### 2.3 Method

1. Enumerated repository and documentation inventory.
2. Read the controlling records end to end: status tracker, production plan, Stage 4/4b records, SR-02 Phase 0 slices, Phase 0.9 and 0.9B–0.9J.
3. Independently re-read the cited source locations for every load-bearing security claim, rather than trusting the documents.
4. Cross-checked migration text for roles, grants, policies and function ownership.
5. Counted static test functions and compared them with recorded historical results.
6. Recorded contradictions explicitly rather than resolving them by assumption.

### 2.4 Evidence limitations

| Limitation | Consequence |
|---|---|
| No database contact | Live head, role attributes, memberships, grants, policy count/text, RLS/forced flags, row contents and migration state are `BLOCKED – OD-5`. |
| No test execution | Every test result quoted is historical. No Phase 1 test exists. |
| Working tree is dirty (user work) | Tracker is modified and 14 SR-02 documents are untracked; they were read as the current record and preserved untouched. |
| Documents disagree | Policy count, migration head in the tracker, and some historical verdicts drift; each is reported with its source. |
| Independent review is absent | 0.9D–0.9J claims are self-assessed. This audit did not perform a full independent design review; it assessed status and consistency. |

---

## 3. Phase-by-phase history and status

### 3.1 Timeline (recorded dates)

| Date | Event | Outcome |
|---|---|---|
| 2026-10-29 | Slices A1/A2 verification on disposable DB | 166 passed / 11 failed / 49 skipped / 1 xfailed; failures recorded as unrelated |
| 2026-10-30 | Stage 4 remediation tracker last historical entry; tracker "last updated" | Stage 4a implemented; G2 `PARTIAL` |
| 2026-11-04 | Phase 0.8C design and Phase 0.9 decision review | 0.8C `READY FOR OWNER APPROVAL – PHASE 1` (recommendation); 0.9 decisions prepared |
| 2026-11-08 | All Class A owner decisions O1–O9 and O11 recorded | Conditions recorded; no overall authorization; O10/O12 pending |
| 2026-11-09 | Phase 0.9B design remediation | `READY WITH EXPLICITLY LISTED EXTERNAL BLOCKERS` |
| 2026-11-10 → 11-12 | Phase 0.9C independent gate; 0.9D remediation | 0.9C `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D `… READY FOR INDEPENDENT RE-REVIEW` |
| 2026-11-12 | 0.9E, 0.9F, 0.9G, 0.9H targeted corrections | Each `… READY FOR INDEPENDENT RE-REVIEW` |
| 2026-11-13 | 0.9I, 0.9J corrections | 0.9I and 0.9J `… READY FOR INDEPENDENT RE-REVIEW`; no later independent review |
| 2026-11-14 | This audit | Status frozen; no changes |

### 3.2 Initial readiness (G0) and early RLS programme

The production plan records G0 as done (audit artifacts exist across `docs/`), and defines G1–G6 with the rule "Do not proceed to next gate without recorded evidence" (`docs/PLAN/CLINICFLOW_PRODUCTION_LEVEL_PLAN.md:38-46`). The early programme produced `RLS_HARDENING_DESIGN.md`, `P0A_P0B_EXECUTION_REPORT.md`, `NEGATIVE_CROSS_TENANT_RESULTS.md`, `RLS_ENFORCEMENT_PLAN.md` and `ROLE_GRANTS_AUDIT.md`.

**Status: VERIFIED COMPLETE** for the baseline audit and the disposable-DB cross-tenant results *as recorded*. The tracker that carries those results is now stale (§3.9).

### 3.3 Stages 1–5

| Stage | Scope | Status | Evidence and residual |
|---|---|---|---|
| Stage 1 | Enable RLS on tenant tables, create `clinicflow_app`, add policies | **VERIFIED COMPLETE** | `ec102d445fbc_enable_rls_policies.py:58-105` (role/grants), `:160` (`ENABLE ROW LEVEL SECURITY`), `:168-541` (policies). Live state not re-read. |
| Stage 2 | Stop self-escalation via `users` columns and `clinic_memberships` | **VERIFIED COMPLETE** | `b4e7c2a91d38:79-148` splits membership policies and makes platform admin read-self; `:155-205` adds `users_guard_security_columns` trigger; `:47-71` adds `is_active_clinic_admin`. |
| Stage 3 | Request-context and session audit | **VERIFIED COMPLETE** | `app/db/session.py:59-80` `RLSSession` + `after_begin` replay; `:293-317` single request session with rollback/close. Historical `test_request_context.py`. |
| Stage 4a | Privileged functions and definer role | **VERIFIED COMPLETE** | `d9c2e4b17f60:589-673` (definer grants), `:602` (definer role `BYPASSRLS`), `:744-751` (safe revokes); 12 functions recorded as owned by `clinicflow_definer`. |
| Stage 4b/4c | B3 auth email/outbox, R9–R13 privilege reduction, platform authorization | **PARTIALLY COMPLETE** | `STAGE4B_READINESS_REVIEW.md`: B3 amended but `BLOCKED`; R9–R13 `DEFER`; platform authorization `BLOCKED` at the DB trust boundary. |
| Stage 5 | `FORCE ROW LEVEL SECURITY`; remove `CREATEROLE`/`CREATEDB`; separate migrator; worker role | **DEFERRED** | O11 approved deferral (`SR02_PHASE0_SLICE_0_09.md` §14.5). Source: no `FORCE ROW LEVEL SECURITY` anywhere in `backend/alembic/versions/`; the `b1d4f6a90c72` downgrade re-grants `CREATEROLE CREATEDB` (`:97`). |

**Important Stage 5 nuance.** The runtime role is hardened on upgrade (`b1d4f6a90c72:78`), but the downgrade intentionally restores test-only capabilities (`:97`). That is acceptable for a disposable database and unacceptable as a production rollback path; it remains a Stage 5 item.

### 3.4 SR-02 Phase 0 implementation (0A–0.7)

| Slice | Change | Status | Recorded result |
|---|---|---|---|
| 0A / 0.4 | Harden `clinicflow_rls_runtime` | **VERIFIED COMPLETE** | Migration round-trip; 218 passed / 49 skipped / 1 xfailed |
| 0.1 | Audit clinic-only; remove platform-admin read oracle; R14 | **VERIFIED COMPLETE** | 29 policies; 227 passed / 49 skipped / 1 xfailed |
| 0.2 | Dedicated `clinicflow_platform`; F12–F15 move off runtime | **VERIFIED COMPLETE** | 29 policies; 244 passed / 49 skipped / 1 xfailed |
| 0.3 | Dedicated `clinicflow_auth`; F1 moves off runtime | **VERIFIED COMPLETE** | 29 policies; 260 passed / 49 skipped / 1 xfailed |
| 0.5 | Legacy `app.allow_user_security_update` is no longer authorization | **VERIFIED COMPLETE** | 279 passed / 49 skipped / 1 xfailed |
| 0.6 | `app.auth_create_session` (F9); runtime `auth_sessions` INSERT/UPDATE revoked | **VERIFIED COMPLETE** | 13 focused tests; 294 passed / 49 skipped / 1 xfailed |
| 0.7 | Negative security-test programme (N20 added) | **VERIFIED COMPLETE** | 297 passed / 49 skipped / 1 xfailed; head unchanged `d2e4f7a1b903` |

These are the strongest execution-evidenced parts of the programme. They still do not close N7: the runtime role retains `SELECT` on `auth_sessions`, and F2/F7/F8 remain runtime-executable by explicit design (`e4b7c1d9a206:220-230`; source grep shows no `REVOKE SELECT ON ... auth_sessions`).

### 3.5 Phase 0.8 series (trusted identity design)

- 0.8, 0.8A and 0.8B defined the trusted-identity architecture and left decisions open.
- 0.8C independently re-read source and resolved the engineering questions, producing a four-slice Phase 1 roadmap and a 20-criterion G2 acceptance gate (`SR02_PHASE0_SLICE_0_08C.md` §10–§11).
- 0.8C's verdict, `READY FOR OWNER APPROVAL – PHASE 1`, is explicitly a recommendation, not an approval, and states G2 remains `PARTIAL`.

**Status: DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED.** The successor design was subsequently rejected at the independent gate, so the 0.8C recommendation cannot be treated as accepted.

### 3.6 Phase 0.9 owner decisions

`SR02_PHASE0_SLICE_0_09.md` records all Class A decisions on 2026-11-08: O1–O9 and O11, each with conditions; O10 and O12 remain `PENDING` and G2-only. The owner-response section remains unsigned, "Authorized scope: None", and "Phase 1 status: eligible for a separate explicit authorization but remains unauthorized" (§12.5).

**Status: PARTIALLY COMPLETE.** Decisions exist; authorization does not.

### 3.7 Phase 1 pre-implementation gate and independent gate

| Gate | Verdict | Meaning |
|---|---|---|
| `SR02_PHASE1_PREIMPLEMENTATION_GATE.md` | `NOT READY – DESIGN OR SECURITY CLARIFICATION REQUIRED` | U1–U8 clarification blockers; Phase 1 not authorized |
| `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN` | D-01–D-17 defects, OD-1–OD-9 owner decisions, live-DB checklist `BLOCKED` |

**Status of the gate activity: VERIFIED COMPLETE. Outcome: NOT READY.** The 0.9C verdict has never been superseded by another independent gate.

### 3.8 Phase 1 design remediation (0.9B–0.9J)

Six remediation rounds respond to the independent findings:

- **0.9B** — first design remediation; `READY WITH EXPLICITLY LISTED EXTERNAL BLOCKERS`.
- **0.9D** — full remediation of D-01–D-17; restores O2/O3/`D-Q5`/O5/O8, F9 seven-arg, F7 six-arg, `clinicflow_public`, F21/F22; `… READY FOR INDEPENDENT RE-REVIEW`.
- **0.9E–0.9H** — targeted corrections (DST/slot parity, outbox classifier, encoded-token detection, cleanup-proof identities).
- **0.9I** — malformed-percent detector semantics and row-identity evidence.
- **0.9J** — independent row-evidence attestation and integrity (F9/F10); `… READY FOR INDEPENDENT RE-REVIEW`.

**Status: DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED.** No independent re-review of 0.9J exists in the repository. Every NT test row in 0.9C–0.9J is `SPECIFIED – NOT EXECUTED`.

### 3.9 Tracker and record drift (audit finding)

| Item | Tracker / older record | Current source / newer record | Disposition |
|---|---|---|---|
| Migration head | `d9c2e4b17f60` (`CLINICFLOW_STATUS.md:24`) | `d2e4f7a1b903` (migration chain; `STAGE4_SECURITY_REMEDIATION.md:3`) | **REQUIRES REVIEW** — tracker stale |
| Tracker last updated | 2026-10-30 | Latest security work dated 2026-11-13 | **REQUIRES REVIEW** |
| Policy count | 29 in Phase 0 status table; 30 in architecture text | Source reconstruction = **29** after `c2e8b47f1a63` drops `platform_admin_read_self` | Live count `BLOCKED – OD-5`; `G2-02` open |
| Phase 1 status | Tracker does not mention Phase 1 | Phase 1 unauthorized, gate `NOT READY` | **REQUIRES REVIEW** — status documents supersede tracker |

**Status: REQUIRES REVIEW.** The tracker is not a reliable current source; the append-only `STAGE4_SECURITY_REMEDIATION.md` and the 0.9-series documents are more current, but neither is independent evidence.

---

## 4. Security implementation audit (as built)

This section describes what the repository actually does at the cited lines. It distinguishes shipped behaviour from designed-but-unimplemented behaviour.

### 4.1 Authentication

| Control | As built | Evidence | Assessment |
|---|---|---|---|
| Access token | HS256 JWT with `sub`, `type`, `iat`, `exp`, `jti` only | `backend/app/core/security.py:37-48`; decode validates signature/expiry/type at `:51-60` | `VERIFIED IN SOURCE`; **no `sid`, no context proof, no `ver`** |
| Request identity | Bearer token → user UUID only | `backend/app/api/deps.py:30-49` | `VERIFIED IN SOURCE`; does **not** check session liveness or revocation |
| Access-token TTL | 15 minutes default | `backend/app/core/config.py:60` | Bounds but does not eliminate stolen-token risk |
| Password verification | `pwdlib` recommended hash; dummy hash for missing account; constant-time path | `security.py:12-16, 26-34`; `services/auth.py:144-160` | `VERIFIED IN SOURCE` |
| Password-hash lookup | F1 on dedicated `clinicflow_auth` credential | `services/auth.py:117-142`; `e4b7c1d9a206:293-323` | `VERIFIED IN SOURCE` |
| Refresh token | 48-byte URL-safe secret; SHA-256 hex verifier | `security.py:63-68`; `models/identity.py:34-49` (as recorded) | `VERIFIED IN SOURCE` |
| Refresh cookie | `HttpOnly`, `Secure` configurable, `SameSite=Lax`, path `/api/v1/auth` | `api/deps.py:176-197` | `VERIFIED IN SOURCE` |
| Session creation | F9 definer; runtime INSERT/UPDATE revoked | `services/auth.py:65-97`; `d2e4f7a1b903:70-121, 238-242` | `VERIFIED IN SOURCE` |
| Refresh rotation | F7 definer with reuse detection and family revoke | `services/auth.py:194-235`; `d9c2e4b17f60:127-205` | `VERIFIED IN SOURCE` |
| Logout/revoke | F8 definer | `services/auth.py:238-245` | `VERIFIED IN SOURCE` |
| Registration | Direct `users` INSERT on runtime session | `services/auth.py:163-191` | Residual **AF-18**: runtime can insert users |
| Password reset | Direct `auth_sessions` UPDATE to revoke | `services/auth.py:277-297` | Residual **U3**; contradicts the F9-only-session-DML direction |
| Auth tokens | Direct `auth_tokens` DML on runtime session | `services/auth.py:248-267` | Residual **B4**; RLS self-scoped only |
| Startup secret guard | Rejects missing/placeholder/short secret in production/staging | `config.py:75-102`; `main.py:26` | `VERIFIED IN SOURCE` |

**Authentication verdict:** the *mechanics* are solid, but the *trust anchor* is not. An access token proves only "this JWT was signed"; it does not prove a live session, a device binding, a context proof, or a server-side revocation state. That is exactly the design gap Phase 1 exists to close.

### 4.2 Authorization

| Control | As built | Evidence | Assessment |
|---|---|---|---|
| Route role gates | `require_roles(...)` checks `ClinicContext.role` | `api/deps.py:138-147` | `VERIFIED IN SOURCE` |
| Clinic membership validation | Active membership + active clinic before context is set | `services/tenancy.py:128-178` | `VERIFIED IN SOURCE` |
| Self-escalation (membership) | Split select/insert/update/delete policies; staff writes require active clinic admin | `b4e7c2a91d38:79-148` | `VERIFIED IN SOURCE` (DB layer) |
| Self-escalation (users) | BEFORE UPDATE trigger rejects protected columns unless definer/BYPASSRLS or auth principal + flag | `b4e7c2a91d38:155-205`; `f7a1c9d2e480:159-190` | `VERIFIED IN SOURCE` |
| Platform admin check | F12 `app.assert_platform_admin()` on platform credential | `api/deps.py:150-166` | `VERIFIED IN SOURCE`; **but F11/GUC identity remains unauthenticated** |
| Authorization source of truth | `app.current_user_id()` / `app.current_clinic_id()` GUCs set by the application | `a6fc060e752a:25-38`; `db/session.py:250-269` | **BLOCKER** — caller-settable, not a trusted context proof |
| Multi-clinic listing | `accesses_for_user` sets clinic context per membership | `services/tenancy.py:181-224` | Design finding **X3**: no restore of the previous context after the probe |
| Anonymous routes | No identity; definer functions + clinic context after resolution | `api/v1/public.py:96-131`; `tenancy.py:87-125` | `VERIFIED IN SOURCE`; O4 boundary is design-only |

**Authorization verdict:** application-level authorization is consistently applied and the database adds real defence in depth. The weakness is architectural: authorization ultimately trusts two GUC values that the runtime database credential can set itself. Until the getters read a trusted ledger (Phase 1), direct SQL or any injection that can call `set_config` bypasses the application checks.

### 4.3 Multi-tenancy and RLS

| Property | As built | Evidence | Assessment |
|---|---|---|---|
| RLS enabled | 26 tenant tables | `ec102d445fbc:160`; list at `:120-145` | `VERIFIED IN SOURCE` |
| Policies | 29 source-reconstructed policies, all `TO clinicflow_app` | `ec102d445fbc:168-541`; `b4e7c2a91d38:79-148`; `c2e8b47f1a63:128-166` | `VERIFIED IN SOURCE`; live count `BLOCKED – OD-5` |
| Patient policy | Clinic-only `FOR ALL`; no patient self-predicate | `ec102d445fbc:257-268` | Residual **O10 / R7** |
| Session policy | User-scoped `FOR ALL` | `ec102d445fbc:484-489` | Cannot help while runtime can `SELECT` the table and forge the user GUC |
| FORCE RLS | None | No `FORCE ROW LEVEL SECURITY` in migrations | **DEFERRED** (O11) |
| Runtime role | `clinicflow_rls_runtime` LOGIN, `NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS` | `b1d4f6a90c72:78`; role name `:50` | `VERIFIED IN SOURCE` on upgrade |
| Grant container | `clinicflow_app` NOLOGIN; broad DML granted then selectively revoked | `ec102d445fbc:58, 94-105`; `d9c2e4b17f60:744-751` | `VERIFIED IN SOURCE` |
| Context replay | `RLSSession.after_begin` replays both GUCs on every transaction | `db/session.py:74-80` | `VERIFIED IN SOURCE` |
| Pool safety | Transaction-local `set_config`; rollback + close at request end | `db/session.py:47-56, 293-317` | `VERIFIED IN SOURCE` |
| Context helpers | `set_user_context` / `set_clinic_context` / `clear_rls_context` | `db/session.py:250-278`; `db/rls.py:27-55` | `VERIFIED IN SOURCE` |

**RLS verdict:** the policy layer is real and non-trivial. It is also **not sufficient by itself**: RLS does not protect against a credential that can forge the context the policies read, and it does not protect against the table owner (no FORCE RLS). Both are known and deferred/designed, not accidental.

### 4.4 Credentials and privileged-function matrix

| Role / principal | Login | Attributes | Privileges (as recorded in migrations) | Evidence |
|---|---|---|---|---|
| `clinicflow_app` | No | Grant container | Broad DML on `public` tables at creation; selected revokes later (users DELETE, clinics INSERT/DELETE, platform_admins DML, session/token/outbox DELETE, notifications/audit UPDATE/DELETE) | `ec102d445fbc:58-105`; `d9c2e4b17f60:744-751` |
| `clinicflow_rls_runtime` | Yes | `NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS`; inherits `clinicflow_app` | Runtime DML subject to RLS | `b1d4f6a90c72:50, 78` |
| `clinicflow_definer` | No | `NOLOGIN NOINHERIT BYPASSRLS NOCREATEROLE NOCREATEDB`; owns privileged functions | Column-scoped SELECT/INSERT/UPDATE for function bodies; F2/F7/F8/F9/F11–F15 | `d9c2e4b17f60:602-673` |
| `clinicflow_platform` | Yes | Restricted login | F12–F15 only; no table grants; context setter later (design) | `d3a7f1c9b205:286-320` |
| `clinicflow_auth` | Yes | Restricted login | F1 (today) and F9 (session creation); no table grants | `e4b7c1d9a206:293-323`; `d2e4f7a1b903:238-242` |
| `PUBLIC` | — | — | All privileged function `EXECUTE` revoked | `d9c2e4b17f60:589`; `d2e4f7a1b903:238` |

**Residual credential defects (all recorded in the 0.9 series):**

- **N7:** runtime can `SELECT auth_sessions` (never revoked), can execute F2/F7/F8 (`e4b7c1d9a206:220-230`), and can set the identity GUC → forgery + refresh-hash read + session lifecycle abuse.
- **AF-18:** runtime can still `INSERT users` (only `DELETE` was revoked at `d9c2e4b17f60:744`).
- **U3:** `reset_password` writes `auth_sessions` directly (`services/auth.py:292-296`), bypassing the F8/F9 definer-only direction.
- **B4:** `auth_tokens` DML remains with runtime (`services/auth.py:248-267`).
- **Platform trust boundary:** the credential split is real, but F11/F12 still derive authority from a GUC the runtime could forge until Phase 1.

### 4.5 Public, anonymous and worker paths

| Path | As built | Evidence | Assessment |
|---|---|---|---|
| Public directory | Definer F10c; no tenant context | `api/v1/public.py:96-124` | `VERIFIED IN SOURCE` |
| Public clinic profile | Definer F10b; then sets clinic context for child rows | `tenancy.py:87-125` | `VERIFIED IN SOURCE`; O4 boundary design-only |
| Public availability/booking | Anonymous session; clinic-scoped writes | `api/v1/public.py:134-193` | `VERIFIED IN SOURCE`; idempotency and RLS apply |
| Worker | `SessionLocal()` with no user/clinic context; advisory lock only | `worker.py:16-32` | **BLOCKER** for outbox/worker activation |
| Outbox token residue | Raw auth token remains in `notification_outbox.body` | Recorded in tracker (`CLINICFLOW_STATUS.md:42`) and 0.9F–0.9J (AF-14) | **BLOCKED** |

### 4.6 Residual defect ledger (what is still wrong in shipped code)

| ID | Defect | Layer | Status | Source |
|---|---|---|---|---|
| N7 | Forged identity GUC + runtime auth-function/session-read access | Application + DB | **OPEN** | 0.8C §2.2, §4; 0.9C D-01–D-17 |
| U1/U2 | Public-context boundary (`clinicflow_public`, `begin_public_context`) | Design | **DESIGN ONLY** | 0.9D; O4 |
| U3 | `reset_password` direct `auth_sessions` UPDATE | Code | **OPEN** | `services/auth.py:277-297` |
| AF-14 | Raw auth token in outbox `body` | Data/worker | **OPEN** | tracker; 0.9F–0.9J |
| AF-15 | Worker uses runtime DSN with no context/claims | Code | **OPEN** | `worker.py:16-32` |
| AF-18 | Runtime can `INSERT users` | DB grant | **OPEN** | `d9c2e4b17f60:744-751` |
| B3 | Registration/reset/verify blocked | Product/auth | **BLOCKED** | `STAGE4B_READINESS_REVIEW.md` |
| B4 | `auth_tokens` DML on runtime | DB grant/code | **DEFERRED** | O9 |
| R7/O10 | Patient DB-level clinic-wide read | DB policy | **OPEN** | `ec102d445fbc:257-268` |
| R13/O11 | No FORCE RLS; owners bypass | DB | **DEFERRED** | Stage 5 |
| Policy count | 29 vs 30 not reconciled against live catalog | Evidence | **REQUIRES REVIEW** | §3.9 |

### 4.7 What is *not* true (non-claims)

- It is **not** true that N7 is fixed. The design to fix it is complete on paper; the code is unchanged.
- It is **not** true that G2 passed. It is `PARTIAL` and unevaluated on a live catalog.
- It is **not** true that 0.9D–0.9J are independently accepted. They are self-declared ready for re-review.
- It is **not** true that the worker is safe to activate. It is disabled by design and has no context/claims.
- It is **not** true that FORCE RLS is applied or that table owners are constrained.
- It is **not** true that the public/patient boundary is final. The public-context design and the patient policy both remain open.
- It is **not** true that any Phase 1 test has run. Every NT/AC/N/P row is `SPECIFIED – NOT EXECUTED`.

---

## 5. O1–O11 decision register (plus O12)

Source: `docs/security/SR02_PHASE0_SLICE_0_09.md` §12, §14; `SR02_PHASE0_SLICE_0_08C.md` §12.

| ID | Decision | Recorded response (2026-11-08) | Conditions / status | Blocks |
|---|---|---|---|---|
| **O1** | D1/D-Q1/D-Q3: separate `auth_session_context` table + dedicated 256-bit hashed proof | `APPROVE WITH CONDITIONS` | Five conditions; mandatory negative tests; §14.1 | Phase 1 |
| **O2** | D2/D-Q9: revoke runtime `auth_sessions` `SELECT`; move F2/F7/F8/F9 to `clinicflow_auth`; normalize ownership | `APPROVE WITH CONDITIONS` + `D-Q2` accepted | Three conditions; N7 evidence closes at G2 | G2 |
| **O3** | D3: F7/F9 v2 return contracts and orphan cleanup | `APPROVE WITH CONDITIONS` | Five safeguards; O2 must settle first | Phase 1 |
| **O4** | D4/D-Q5: `begin_public_context`; no anonymous user identity; public projections definer-only | `APPROVE AS Q5 AMENDMENT` + `D-Q5` accepted | Field list fixed; booking response excludes `patient`/`invoice`/`queue`; four mandatory conditions | Phase 1 |
| **O5** | D5/D-Q6: per-backend ledger, TTL, sweep; transaction/session pooling only | `APPROVE WITH CONDITIONS` | Seven safeguards; deployment pooling mode must be confirmed | Phase 1 / deploy |
| **O6** | D6: strict proof enforcement; 401/403/503 mapping; no fallback | `APPROVE` | Strict `ver=2`/`sid`/`ctx`; no grace window | Phase 1 |
| **O7** | D7: `hide_parameters=True`; sanitized logging | `APPROVE` | Full hygiene package; `G2-15` evidence | G2 |
| **O8** | D8/D-Q7: maintenance window; strict `ver=2`; legacy refresh rotates once | `APPROVE + REVOKE ALL` | Legacy sessions revoked; rollback tested and never proof-less | Phase 1 / rollout |
| **O9** | D9: defer Q4/Q5 to Phase 2/3 | `APPROVE` | No Phase 1 expansion | Phase 1 |
| **O10** | D10: patient residual — B (defer with restriction + compensating control) / A (fix before G2) / C (not a defect) | **`PENDING`** | Recommendation B; G2 stays `PARTIAL` until Phase 2 or written owner acceptance | G2 |
| **O11** | D-Q10: defer `FORCE RLS` to Stage 5 | `APPROVE` | Four prerequisites, none executed | Phase 4 / Stage 5 |
| **O12** | Q8 acknowledgment: keep getter names, remove GUC reads/writes, add grep gate | **`PENDING`** | G2-only; delegated governance record missing | G2 |

**Register verdict:** nine decisions are recorded with conditions, two are pending, and **no overall authorization is signed**. A recorded decision is not an implementation authorization; the 0.9 record explicitly says "Authorized scope: None" and "Phase 1 remains unauthorized."

---

## 6. 0.9A–0.9J documentation audit

### 6.1 Artifact table

| Document | Bytes | Lines | Declared status / verdict | Audit disposition |
|---|---:|---:|---|---|
| `SR02_PHASE0_SLICE_0_09.md` (0.9) | 129,007 | 1,680 | `OWNER DECISIONS READY FOR REVIEW`; O1–O9/O11 recorded; O10/O12 pending | **PARTIALLY COMPLETE** |
| `SR02_PHASE0_SLICE_0_09A_OWNER_GUIDE.md` (0.9A) | 41,189 | 612 | `OWNER WALKTHROUGH READY – PHASE 1 STILL BLOCKED` | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** |
| `SR02_PHASE1_PREIMPLEMENTATION_GATE.md` | 66,666 | 665 | `NOT READY – DESIGN OR SECURITY CLARIFICATION REQUIRED` | **VERIFIED COMPLETE** (gate activity) |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9B.md` | 142,211 | 1,813 | `READY WITH EXPLICITLY LISTED EXTERNAL BLOCKERS` | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** |
| `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | 57,430 | 475 | `NOT READY – DESIGN OR SECURITY DEFECTS REMAIN` | **VERIFIED COMPLETE** (independent gate) |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` | 181,465 | 2,232 | `DESIGN REMEDIATION COMPLETE – READY FOR INDEPENDENT RE-REVIEW` | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` | 117,333 | 1,534 | `0.9E DOCUMENTATION CORRECTIONS COMPLETE – READY FOR INDEPENDENT RE-REVIEW` | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` | 134,590 | 1,710 | `0.9F DOCUMENTATION CORRECTIONS COMPLETE – READY FOR INDEPENDENT RE-REVIEW` | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` | 86,992 | 1,181 | `0.9G DOCUMENTATION CORRECTIONS COMPLETE – READY FOR INDEPENDENT RE-REVIEW` | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md` | 97,704 | 1,193 | `0.9H DOCUMENTATION CORRECTIONS COMPLETE – READY FOR INDEPENDENT RE-REVIEW` | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9I.md` | 103,627 | 1,168 | `0.9I DOCUMENTATION CORRECTIONS COMPLETE – READY FOR INDEPENDENT RE-REVIEW` | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` | 123,757 | 1,190 | `0.9J … READY FOR INDEPENDENT RE-REVIEW` | **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED** |

### 6.2 What the series actually establishes

- A complete, internally detailed design for a trusted context ledger, `ver=2` tokens, public-context bootstrap, platform bootstrap, F7/F9 v2 contracts, outbox classification/redaction, DST/slot parity, evidence records (`ROW_EVIDENCE_V1`), a manifest (`EVIDENCE_MANIFEST_V1`) and an attestation (`VERIFICATION_ATTESTATION_V1`).
- A complete negative-test specification (NT identifiers, fixtures, expected results).
- A complete list of residual risks and owner decisions.

### 6.3 What it does not establish

- That any of it is implemented.
- That any test passes.
- That the design is correct: every round 0.9D–0.9J was produced in response to findings in the previous round, and the last round (0.9J) has not itself been reviewed.
- That the chosen anchor mechanism exists: `ANCHOR-1`–`ANCHOR-7` are `NEEDS OWNER DECISION`, and until an anchor exists no evidence run can be `MEETS CONTRACT`; the best possible disposition is `INCOMPLETE – BLOCKED`.

### 6.4 Documentation count

The decision/remediation series is ~1.28 MB across 12 files and ~15,400 lines. Volume is not verification. The correct status for the series as a whole is **DOCUMENTED COMPLETE – NOT INDEPENDENTLY VERIFIED**, with 0.9C preserved as `NOT READY`.

---

## 7. Testing and verification matrix

### 7.1 Current test inventory (static; not executed)

27 test modules under `backend/tests/` (29 files including `conftest.py` and `__init__.py`), containing **291 statically counted `def test_` functions** (parametrisation can raise the runtime count; no test was run in this audit).

| Test module | Static tests | Purpose |
|---|---:|---|
| `test_rls_migration.py` | 26 | Migration-chain and policy/grant assertions |
| `test_request_context.py` | 21 | Request session, context replay, pool behaviour |
| `test_stage4_functions.py` | 20 | Privileged-function contracts |
| `test_authorization_escalation.py` | 20 | Self-escalation and membership boundaries |
| `test_sr02_phase0_02.py` | 16 | Platform credential |
| `test_sr02_phase0_03.py` | 16 | Auth credential |
| `test_rls_corrections.py` | 14 | Policy corrections |
| `test_rls_enforcement.py` | 14 | RLS enforcement |
| `test_sr02_phase0_05.py` | 14 | Auth-principal guard gate |
| `test_sr02_phase0_06.py` | 13 | Session-creation function |
| `test_security.py` | 12 | API/security regressions |
| `test_startup.py` | 11 | ASGI/startup safety |
| `test_startup_secret.py` | 10 | Secret guard |
| `test_api.py` | 10 | API behaviour |
| `test_auth_dedupe.py` | 10 | Outbox dedupe-key digest |
| `test_patient_idempotency.py` | 9 | Patient creation idempotency |
| `test_stage4_http.py` | 9 | HTTP privileged paths |
| `test_authorization_guards.py` | 9 | Dependency guards |
| `test_sr02_phase0_01.py` | 9 | Audit/platform cleanup |
| `test_sr02_phase0_0a.py` | 5 | Runtime-role hardening |
| `test_readiness.py` | 4 | Readiness endpoint |
| `test_idempotency.py` | 4 | Idempotency core |
| `test_booking_idempotency.py` | 4 | Booking idempotency |
| `test_rate_limit.py` | 4 | Rate limiting |
| `test_sr02_phase0_07.py` | 3 | Negative-test programme |
| `test_billing_auth.py` | 3 | Billing authorization |
| `test_rate_limit_middleware.py` | 1 | Middleware contract |

### 7.2 Recorded historical results (not re-run)

| Milestone | Result | Status |
|---|---|---|
| Phase 0A | 218 passed / 49 skipped / 1 xfailed | Historical |
| Phase 0.1 | 227 / 49 / 1 | Historical |
| Phase 0.2 | 244 / 49 / 1 | Historical |
| Phase 0.3 | 260 / 49 / 1 | Historical |
| Phase 0.5 | 279 / 49 / 1 | Historical |
| Phase 0.6 | 294 / 49 / 1 | Historical |
| Phase 0.7 | **297 passed / 49 skipped / 1 xfailed** | Last recorded full run; historical |
| Phase 1 | **No tests exist** | `SPECIFIED – NOT EXECUTED` |

### 7.3 Verification coverage by claim class

| Claim | Verified by | Current status |
|---|---|---|
| RLS enabled / policies / role grants | Historical disposable DB + migration text | `VERIFIED IN SOURCE` + historical evidence; live `BLOCKED` |
| Cross-tenant read/write/delete blocked | Historical negative tests | Historical; not re-run |
| NULL/malformed context fail-closed | Historical tests | Historical; not re-run |
| Self-escalation blocked | Historical DB tests | Historical; not re-run |
| Runtime cannot create sessions (F9 only) | Phase 0.6 focused tests | Historical |
| Platform/auth credential split | Phase 0.2/0.3 tests | Historical |
| N7 closed | **No test passes; design only** | **BLOCKED** |
| G2 (20 criteria) | Live catalog + full suite + cutover | **NOT RUN** |
| Outbox token removal / worker safety | NT specification only | `SPECIFIED – NOT EXECUTED` |
| Evidence manifest/anchor/attestation | Specification only; no anchors | `INCOMPLETE – BLOCKED` |
| Phase 1 AC/N/P/N7a–N7o | Not written | `NOT STARTED` |

### 7.4 G2 acceptance matrix (summary)

Source: `SR02_PHASE0_SLICE_0_08C.md` §11.

| Criterion group | IDs | Status |
|---|---|---|
| Migration head / policy count / RLS and forced counts | G2-01–G2-03 | `NOT RUN`; G2-02 `NEEDS CLARIFICATION` |
| Roles, grants, memberships, no PUBLIC | G2-04 | `NOT RUN` |
| Proof validation / no GUC fallback | G2-05–G2-06 | `NOT RUN` |
| N3/N4/N7 forgery negatives | G2-07–G2-09 | `NOT RUN`; current gap is `BLOCKER` |
| Cross-tenant / patient / revocation / pool / concurrency | G2-10–G2-14 | `NOT RUN`; G2-11 residual under O10 |
| Error mapping / no leakage / restricted runtime | G2-15–G2-16 | `NOT RUN` |
| HTTP suite / CI / evidence retention | G2-17–G2-19 | `NOT RUN` |
| Patient residual decision | G2-20 | `NEEDS OWNER DECISION` |

### 7.5 CI and harness gaps (source-verified)

| Gap | Evidence | Consequence |
|---|---|---|
| CI uses a single `clinicflow` superuser-style role, not the separated roles | `.github/workflows/ci.yml:14-27, 64-85` | Role/grant regressions and RLS-as-privileged defects can pass CI |
| No disposable role-separated DB, no sequential mandate | `ci.yml:78-85` | Cannot reproduce the evidence harness used for Phase 0 |
| Skips/xfails are not prohibited by CI | `ci.yml:85` | A mandatory security test could be skipped without failing the build |
| No evidence archival (catalog snapshots, cutover record) | `ci.yml` (entire) | G2-18/G2-19 cannot be satisfied from CI |
| `docker-compose.yml` hard-codes development credentials and a placeholder secret | `docker-compose.yml:20-26` | Not a production deployment path; must not be promoted |
| `backend/.env.example` leaves platform/auth DSNs empty | `backend/.env.example:6-11` | Correct fail-closed default; confirms production config is not defined here |

---

## 8. Prioritized blockers

| ID | Severity | Blocker | Evidence | Owner action required |
|---|---|---|---|---|
| **B-01** | Critical | N7 open: forged identity GUC + runtime F2/F7/F8 + runtime `SELECT auth_sessions` | `a6fc060e752a:25-38`; `ec102d445fbc:484-489`; `e4b7c1d9a206:220-230`; no `REVOKE SELECT` in migrations | Authorize Phase 1 after independent design review |
| **B-02** | Critical | Latest Phase 1 design (0.9J) is not independently reviewed; 0.9C `NOT READY` stands | `SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md:5-9`; `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md:7` | Commission independent re-review of 0.9J |
| **B-03** | Critical | G2 unclosable: 20 criteria unevaluated; OD-5 blocks live evidence; 0 FORCE RLS; 29-vs-30 count | 0.8C §11; `STAGE4_SECURITY_REMEDIATION.md` §34; migrations | Approve OD-5 baseline capture; reconcile count; plan Stage 5 |
| **B-04** | High | Worker/outbox unsafe: no context/claims; raw token in `body`; activation disabled | `worker.py:16-32`; tracker `:42`; 0.9F–0.9J AF-14/AF-15 | Authorize outbox schema/worker design separately |
| **B-05** | High | Auth lifecycle incomplete: reset direct session UPDATE; `auth_tokens` DML; registration/reset/verify blocked | `services/auth.py:248-297`; `STAGE4B_READINESS_REVIEW.md` | Authorize B3/B4 remediation after N7 |
| **B-06** | High | Platform authorization still GUC-derived (F11/F12); credential split only partial | `api/deps.py:150-166`; `d3a7f1c9b205:286-320`; tracker `:46` | Fold into Phase 1 platform bootstrap; verify at G2 |
| **B-07** | High | Patient DB policy is clinic-wide; O10 pending | `ec102d445fbc:257-268`; O10 `PENDING` | Choose O10 A/B/C; if B, record written acceptance |
| **B-08** | Medium | Governance incomplete: O10/O12 pending; conditions unsigned; `ANCHOR-1`–`ANCHOR-7`, OD-4/7/8/9/13/16/17/18 open | 0.9 §12; 0.9J F10 | Owner decision record |
| **B-09** | Medium | CI does not model role separation or retain evidence; skips allowed | `ci.yml:14-85` | Build the G2 evidence harness in CI |
| **B-10** | Medium | Runtime can `INSERT users`; downgrade re-grants `CREATEROLE`/`CREATEDB`; no worker role | `d9c2e4b17f60:744-751`; `b1d4f6a90c72:97` | Stage 5 role work |
| **B-11** | Low | Tracker stale (head, date, Phase 1 absence) | §3.9 | Reconcile tracker after review, not during this audit |
| **B-12** | Low | 0.9D–0.9J claims are self-assessed; every NT row unexecuted | 0.9D–0.9J status blocks | Independent review and test execution |

**Top five:** B-01, B-02, B-03, B-04, B-05.

---

## 9. Roadmap A–H

| Track | Objective | Entry condition | Exit evidence | Status |
|---|---|---|---|---|
| **A. Independent design re-review** | Review 0.9J against 0.9I/0.9H/0.9C and F9/F10 | None; can start now | Recorded independent verdict | **NOT STARTED** |
| **B. Owner decision closure** | Close O10/O12, `OD-5`, `OD-16`, `ANCHOR-1`–`ANCHOR-7`, remaining `OD` items; sign or refuse authorization | Track A verdict | Dated, attributable decision record | **PARTIALLY COMPLETE** (O1–O9/O11 only) |
| **C. G2 evidence baseline** | Build disposable role-separated DB, capture catalog/ACL/policy/head snapshots, reconcile 29-vs-30 | Track B approval of OD-5 | `alembic current`, `pg_policies`, `pg_class`, `pg_roles`, `has_*_privilege` evidence | **BLOCKED** |
| **D. Phase 1 Slice 1** | Context-store migration (`app_private`, `auth_session_context`, setters/sweep) | Tracks A+B+C authorized | Migration round-trip + catalog + tests | **NOT STARTED** |
| **E. Phase 1 Slice 2** | Trusted application context (`ver=2`, `sid`/`ctx`, platform/public bootstrap, replay, log hygiene) | Slice 1 merged | CI + grep gate + HTTP traces | **NOT STARTED** |
| **F. Phase 1 Slice 3** | Execute AC/N/P, N7a–N7o, patient HTTP/DB, role/grant matrix | Slices 1–2 | Full evidence pack | **NOT STARTED** |
| **G. Phase 1 Slice 4 + G2** | Cutover migration, revoke runtime `SELECT`, move F2/F7/F8/F9, smoke, G2 evaluation | Slice 3 green + owner approvals | Cutover record + G2 decision | **NOT STARTED** |
| **H. Post-Phase-1 hardening** | Stage 5 FORCE RLS/de-privileging; Phase 2 role-aware policies; outbox/worker; B3 registration/reset/verify | G2 and Phase 1 | Separate gate evidence | **DEFERRED / BLOCKED** |

**Sequencing rule:** A → B → C → D → E → F → G → H. No track may start early, and no track may be skipped by declaring a document "ready."

---

## 10. Can implementation proceed? (per-track decision)

| Track | Can it start now? | Condition |
|---|---|---|
| Phase 1 Slice 1 | **No** | Independent design review (A) + owner authorization (B) + OD-5 baseline (C) |
| Phase 1 Slice 2/3/4 | **No** | Preceding slice green, no skip/xfail, evidence retained |
| Stage 4b (B3/platform) | **No** | Phase 1 identity boundary first; separate owner approval |
| Stage 5 (FORCE RLS / role de-privileging) | **No** | O11 prerequisites; must preserve `is_active_clinic_admin` owner invariant |
| Worker activation | **No** | Outbox schema/claim/visibility + least-privileged worker role + Phase 1 context |
| Production deployment | **No** | G2 passed, all gates evidenced, no Phase 1 test skipped |
| Independent design re-review (A) | **Yes** | The only authorized next action |
| Documentation correction | **Yes** | Allowed, but must not be presented as progress toward readiness |

### 10.1 Why "design complete" is not "ready to implement"

The design series is large and detailed, but every round was corrected by the next round, and the final round is unreviewed. Implementing an unreviewed design would violate the programme's own gate rule and would make the eventual independent review meaningless. The correct sequence is review → owner decision → implementation → verification, not implementation → review.

### 10.2 What would change the answer

- A recorded independent verdict of `READY FOR OWNER AUTHORIZATION` on 0.9J (or a successor), with no open Critical/High findings.
- A signed owner authorization naming O1–O9 and O11 conditions, O10, O12 and the remaining `OD` items.
- An approved OD-5 baseline capture plan that can be executed on the disposable database.
- A funded anchor mechanism (`ANCHOR-1`–`ANCHOR-7`) for any evidence claim that depends on it.

Absent those, implementation remains unauthorized regardless of document volume.

---

## 11. Effort estimate (no guaranteed dates)

These are planning ranges in **person-days**, not commitments. They assume one experienced engineer with repository familiarity, a working disposable PostgreSQL environment, and no new critical findings. They exclude owner decision latency and external service procurement.

| Workstream | Optimistic | Likely | Pessimistic | Notes |
|---|---:|---:|---:|---|
| Independent re-review of 0.9J | 2 | 4 | 6 | Depends on reviewer independence and access |
| Owner decision closure (O10/O12/ODs/anchors) | 2 | 5 | 10 | Mostly decision latency, not engineering |
| G2 evidence harness + baseline capture | 3 | 5 | 8 | Role-separated DB, catalog snapshots, count reconciliation |
| Phase 1 Slice 1 — context store | 5 | 8 | 12 | Migration, definer functions, ACLs, tests |
| Phase 1 Slice 2 — trusted application context | 8 | 12 | 18 | Token v2, platform/public bootstrap, replay, log hygiene |
| Phase 1 Slice 3 — verification | 8 | 14 | 20 | Full AC/N/P/N7 matrix; evidence retention |
| Phase 1 Slice 4 — cutover + G2 | 3 | 6 | 10 | Maintenance window, smoke, rollback rehearsal |
| Stage 5 — FORCE RLS + role de-privileging | 4 | 7 | 12 | Separate migrator, worker role, owner-bypass analysis |
| Outbox/worker (AF-14/AF-15) | 6 | 10 | 16 | Schema, claim, redaction, least-privileged role |
| Registration/reset/verify completion (B3/B4/U3) | 6 | 10 | 16 | Depends on Phase 1 auth contracts |
| **Total to G2 + Phase 1** | **~33** | **~54** | **~84** | Excludes post-Phase-1 product hardening |
| **Total to pilot-ready (incl. Stage 5, worker, auth completion)** | **~49** | **~81** | **~128** | Does not include Phase 2 role-aware policy rewrite |

**Interpretation:** this is a multi-week to multi-month programme, not a short hardening sprint. The largest single risk is not engineering effort; it is the review/decision loop, which can add more elapsed time than the implementation itself. No date should be promised until Track A is complete.

---

## 12. Final recommendations

1. **Do not implement Phase 1 yet.** Commission the independent 0.9J review first. Make the review adversarial: it should try to falsify F9/F10 and the public/platform boundary, not merely read the document.
2. **Treat N7 as the top risk until it is closed by code and tests.** The design is credible; the shipped system still has the path. Do not describe the system as "N7 remediated."
3. **Keep G2 `PARTIAL`.** Do not move it on documentation, unit tests, or a green historical suite. Move it only on the 20-criterion evidence set.
4. **Execute OD-5 as a controlled evidence exercise,** not as a production access. Capture the catalog, roles, grants, policy count/text, RLS/forced flags and outbox state on the disposable database; reconcile 29 vs 30 in writing.
5. **Close O10 explicitly.** Either fix the patient policy in Phase 2 or record a written, scoped, time-bounded acceptance with compensating controls. Silence is not acceptance.
6. **Do not activate the worker.** The outbox still contains raw token material and the worker has no context/claims. Fix the data and the role together.
7. **Fix the tracker last.** Reconcile migration head, date, Phase 1 status and policy count after the review, so the tracker reflects an agreed record rather than becoming another disputed source.
8. **Preserve the historical verdicts.** 0.9C's `NOT READY` and the subsequent `READY FOR INDEPENDENT RE-REVIEW` labels are an honest audit trail. Do not upgrade them retrospectively.
9. **Keep the audit-only boundary.** No fix, migration or test should be performed under the banner of "closing the audit." Each requires its own authorization.
10. **Fund the anchor decision.** Without `ANCHOR-1`–`ANCHOR-7`, no evidence run can ever be `MEETS CONTRACT`; the programme will stall at `INCOMPLETE – BLOCKED` even if the cleanup works.

---

## 13. Glossary

| Term | Meaning |
|---|---|
| **G2** | Production gate: tenant isolation and RLS proven on real PostgreSQL. |
| **N7** | The account-takeover path: forged identity GUC + runtime access to auth functions/session data. |
| **RLS** | PostgreSQL Row-Level Security. |
| **FORCE RLS** | `FORCE ROW LEVEL SECURITY`; makes table owners subject to policies. Not applied. |
| **GUC** | PostgreSQL run-time configuration parameter; `app.current_user_id` / `app.current_clinic_id` are the legacy identity GUCs. |
| **Definer** | `SECURITY DEFINER` function/role that executes with the owner's privileges. |
| **`clinicflow_app`** | NOLOGIN grant container holding table privileges. |
| **`clinicflow_rls_runtime`** | LOGIN runtime role inheriting `clinicflow_app`. |
| **`clinicflow_definer`** | NOLOGIN `BYPASSRLS` role owning privileged functions. |
| **`clinicflow_platform`** | Dedicated platform-administration login role (F12–F15). |
| **`clinicflow_auth`** | Dedicated authentication login role (F1, F9). |
| **F1/F2/F7/F8/F9** | Privileged auth functions: credential lookup, record login, rotate session, revoke session, create session. |
| **F10b/F10c** | Public clinic profile / public directory definer functions. |
| **F11–F15** | Platform authority functions (assert admin, status changes, etc.). |
| **Context proof** | A server-side, session-bound secret that proves the request context; designed but not implemented. |
| **`ver=2`** | Proposed access-token version carrying `sid` and `ctx`; current tokens are unversioned. |
| **OD-5** | The blocked authorization to capture live database evidence. |
| **`ANCHOR-1`–`ANCHOR-7`** | Owner decisions for tamper-resistant evidence anchoring (store, key, identity, retention, verifier, grant, keyed mode). |
| **NT / AC / N / P** | Negative-test, acceptance-criterion, negative and positive test identifiers in the Phase 1 design. |
| **`SPECIFIED – NOT EXECUTED`** | The only permitted test status in 0.9E–0.9J; no test has run. |
| **`MEETS CONTRACT` / `INCOMPLETE – BLOCKED` / `FAILS CONTRACT`** | Evidence dispositions in 0.9J; without an anchor the best possible is `INCOMPLETE – BLOCKED`. |
| **AF-14 / AF-15 / AF-18** | Residual findings: raw token in outbox body; worker without context; runtime can insert users. |
| **B3 / B4** | Blocked auth email/registration/reset work; `auth_tokens` DML residual. |
| **U1–U8, D-01–D-17, OD-1–OD-18** | Finding/decision identifiers from the Phase 1 gates and remediation series. |

---

## 14. Final prioritized action plan

| Priority | Action | Owner | Preconditions | Completion evidence |
|---|---|---|---|---|
| **P0** | Independent re-review of 0.9J | Independent reviewer | None | Dated verdict; findings list; explicit accept/reject |
| **P0** | Owner decision record: O10, O12, OD-5, OD-16, ANCHOR-1–7, remaining ODs | Repository owner | P0 review | Signed, dated, scoped record |
| **P0** | G2 evidence baseline on disposable DB; reconcile 29-vs-30 | Engineering + owner approval | OD-5 approval | Catalog/ACL/policy/head evidence pack |
| **P1** | Phase 1 Slice 1 (context store) | Engineering | P0 complete | Migration round-trip + catalog + tests |
| **P1** | Phase 1 Slice 2 (trusted context) | Engineering | Slice 1 | CI + grep gate + HTTP traces |
| **P1** | Phase 1 Slice 3 (verification) | Engineering | Slice 2 | Full AC/N/P/N7 evidence |
| **P1** | Phase 1 Slice 4 + G2 evaluation | Engineering + owner | Slice 3 | Cutover record + G2 decision |
| **P2** | Stage 5 FORCE RLS / role de-privileging | Engineering | O11 prerequisites | Separate migration + owner-bypass analysis |
| **P2** | Outbox/worker remediation (AF-14/AF-15) | Engineering | Phase 1 context | Schema, claim, redaction, least-privileged role |
| **P2** | Auth completion (B3/B4/U3) | Engineering | Phase 1 auth contracts | Registration/reset/verify tests, no direct session DML |
| **P3** | Phase 2 role-aware policies / patient residual | Engineering + owner | O10 decision | Policy migration + PT tests |
| **P3** | Tracker reconciliation | Documentation owner | All above | Tracker matches verified record |

**Stop condition for this audit:** the audit ends here. It does not authorize any item above. The next actor is the independent reviewer, then the owner.

---

## 15. Audit integrity and repository state

### 15.1 Repository state at audit time

- Branch `main`; HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d` (`first commit`); two prior commits `8627043`, `7d8d4bf`.
- Working tree: `docs/security/STAGE4_SECURITY_REMEDIATION.md` modified; 14 SR-02 Phase 0/1 documents untracked. These are user work and were read only.
- No tracked backend, frontend, migration, CI or deployment file was changed by this audit.

### 15.2 What this audit relied on

Primary: source and migration text in the working tree. Secondary: the controlling security documents, with their own declared statuses preserved. Tertiary: recorded historical test results, quoted as historical only.

### 15.3 Contradictions recorded, not resolved

- Tracker head `d9c2e4b17f60` vs repository head `d2e4f7a1b903`.
- Tracker date 2026-10-30 vs work dated 2026-11-13.
- Policy count 29 (source reconstruction and Phase 0 records) vs 30 (architecture text).
- 0.9C `NOT READY` vs later self-declared `READY FOR INDEPENDENT RE-REVIEW` labels.

Resolving these requires live catalog evidence and an independent reviewer, not another document.

### 15.4 Confirmation of audit-only conduct

- Exactly one file was created: this report.
- No source, migration, test, CI, container or environment file was modified.
- No database was contacted; no SQL, Alembic, pytest or container command was executed.
- No test is reported as newly passed.
- No commit, tag, push, merge or rebase was performed.
- The pre-existing modified and untracked user files were preserved byte-for-byte.

**End of audit.**
