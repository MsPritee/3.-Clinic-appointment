# SR-02 Phase 0, Slice 0.9 — Owner Decision Review and Authorization Record

**Status:** **DECISIONS RECORDED** (decision review; **all Class A decisions O1–O9 and O11
recorded on 2026-11-08; O10 and O12 still pending; Phase 1 unauthorized; no overall authorization**).
**Date:** 2026-11-04 (prepared); owner responses recorded in §14 from 2026-11-08.
**Authorisation:** Phase 0.9 owner decision-review brief.
**Type:** Decision review and authorization-record preparation. **No implementation.**
**Gate:** G2 remains **`PARTIAL`**.
**Migration head under review:** `d2e4f7a1b903` (SR-02 Phase 0.6). No migration was created,
executed, changed or rolled back in this slice.
**Predecessors:** `SR02_PHASE0_SLICE_0_08.md`, `SR02_PHASE0_SLICE_0_08A.md`,
`SR02_PHASE0_SLICE_0_08B.md`, `SR02_PHASE0_SLICE_0_08C.md`; `STAGE4_SECURITY_REMEDIATION.md`
§§18–23.
**Review verdict (as issued at preparation):** **`OWNER DECISIONS READY FOR REVIEW`**.
**Authorization status:** **NOT AUTHORIZED.** All Class A decisions **O1–O9 and O11** are recorded
(§14.1–§14.10), and **`D-Q2` and `D-Q5` are both accepted**; only **O10 and O12**
remain `PENDING`. No implementation is authorized.

> **This document does not approve implementation.** It converts the Phase 0.8C recommendations
> into an owner-reviewable record. A recommendation is not an approval, a signature is not implied,
> and Phase 1 remains unauthorized until the owner completes §12 in writing. Recorded decisions are
> not implementation authorization.
>
> **Classification discipline.** Material statements are classified as `VERIFIED IN SOURCE`
> (read directly in the named document), `DOCUMENTED ONLY`, `PROPOSED`, `NEEDS CLARIFICATION`,
> `NEEDS OWNER DECISION`, or `BLOCKER`. Source-code facts are cited from Phase 0.8C's inspection;
> they were not re-executed or re-verified against a database in this slice.
>
> **Safety record.** No application code, SQL, migration, schema, role, grant, policy, function,
> credential or environment file was changed. No database was contacted. No test, migration or
> deployment was run. Nothing was committed or pushed.

---

## §1 Scope and restrictions

### 1.1 Purpose

Phase 0.8C concluded `READY FOR OWNER APPROVAL — PHASE 1` and identified twelve owner decisions
(`O1`–`O12`), ten implementation decisions (`D1`–`D10`) and seven programme decisions
(`D-Q1`, `D-Q3`, `D-Q6`–`D-Q10`). Phase 0.9 does **not** re-design the solution. It:

1. re-reads the actual decision wording in the source records;
2. presents every mandatory decision with its recommendation, alternatives, security impact,
   dependencies and the consequence of rejection;
3. explains the critical decisions without technical shorthand;
4. separates mandatory approvals from deferrable, dependent and clarification items;
5. provides a signature-ready authorization record that the owner may complete later.

### 1.2 In scope

- Independent review of the decision registers in 0.8C, 0.8B, 0.8A and the implementation decision
  brief.
- A complete owner decision table and detailed decision records.
- Plain-language explanations, examples and trade-offs.
- Decision dependency mapping, contradictions and missing wording.
- A mandatory authorization checklist and an explicitly blank owner approval record.
- A tracker entry recording only that Phase 0.9 was prepared.

### 1.3 Explicitly out of scope

- Starting or implementing Phase 1.
- Editing application code, SQL, migrations, schema, roles, grants, policies, functions,
  credentials or environment files.
- Connecting to any database, including the disposable test database.
- Running tests, migrations, smoke checks or deployment commands.
- Marking G2 as passed, or claiming production readiness.
- Approving any decision on the owner's behalf.
- Phase 2, Phase 3, Phase 4b or Stage 5 work.

### 1.4 Decision states used in this document

| State | Meaning |
|---|---|
| `PENDING` | No owner response has been recorded. Applies only to O10 and O12. |
| `APPROVE` | Owner accepts the recommendation, with the stated prerequisites. **Used for O6, O7, O9 and O11** (§14.5, §14.7–§14.9, 2026-11-08). |
| `APPROVE WITH CONDITIONS` | Owner accepts the direction but attaches written conditions. **Used for O1, O2, O3 and O5** (§14.1–§14.4, 2026-11-08). |
| `APPROVE AS Q5 AMENDMENT` | Owner accepts O4 and records it as an explicit amendment to brief Q5. **Used for O4** (§14.6, 2026-11-08). |
| `APPROVE + REVOKE ALL` | Owner accepts the cutover and chooses full legacy-session revocation. **Used for O8** (§14.10, 2026-11-08). |
| `REJECT` | Owner declines the recommendation. The consequence is stated per decision. **Not used.** |
| `DEFER` | Owner postpones the decision to a named gate. **Not used.** |
| `NEEDS CLARIFICATION` | The source record is internally inconsistent or omits wording needed for an informed decision. |

### 1.5 What this document deliberately does not resolve

- The policy-count discrepancy (29 tracker vs 30 architecture) is a G2 evidence item, not an owner
  authorization decision.
- All AC-01–AC-20, N1–N20 and P1–P15 tests remain `NOT RUN`. Their absence blocks G2, not the
  owner's ability to review these decisions.
- The pre-existing gaps (registration/reset, worker context, `auth_tokens` DML, platform authority
  binding) are recorded as residual risks and out-of-scope items; they are not silently approved.

---

## §2 Source documents reviewed

| Document | Date | Sections used | What it establishes |
|---|---|---|---|
| `docs/security/SR02_PHASE0_SLICE_0_08C.md` | 2026-11-04 | §§1–14, especially §3 (context architecture), §4 (N7), §5 (credential matrix), §6 (cutover), §7 (patient), §8 (D1–D10), §9 (D-Q), §11 (G2), §12 (O1–O12), §13 (residual risks), §14 (verdict) | The authoritative Phase 1 design and the twelve O decisions. |
| `docs/security/SR02_PHASE0_SLICE_0_08B.md` | 2026-11-04 | §§3–4 (Q1/Q3), §§5–8 (PID, replay, lifecycle, pooling), §§9–12 (cutover, GUC inventory, ownership, FORCE RLS), §§13–16 (credential matrix, roadmap, tests, D register) | The design closure that first named D1–D10 and D-Q1/D-Q3/D-Q6–D-Q10. |
| `docs/security/SR02_PHASE0_SLICE_0_08A.md` | 2026-11-03 | §§3–12, §16 | The earlier design specification. Contains superseded wording, notably around proof storage and Q10 status. |
| `docs/security/SR02_PHASE0_SLICE_0_08.md` | 2026-11-03 | Readiness review and verdict | The original Phase 1 readiness assessment. |
| `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` | 2026-10-31 | Q1–Q10 matrices; B/N/P registers; AC references | The programme-level decision questions and gate expectations. |
| `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md` | — | AC-01–AC-20, AC-11, AC-17, Stage 5 | System architecture, acceptance criteria and the patient-residual wording. |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | 2026-10-30, updated through §23 | §§18–23 | Historical remediation record, gate state and implementation history. |

**Why the earlier records are still cited.** Phase 0.8C supersedes 0.8A/0.8B where they conflict, but
the owner is entitled to see the original question and any changed recommendation. Where the records
disagree, §7.4 states the conflict and identifies which record is authoritative.

**What was not re-verified.** Database catalog state, migration head in the disposable database,
function privileges, policy counts and runtime behaviour. Phase 0.9 is a document review; the
source-line citations are inherited from Phase 0.8C and are marked accordingly.

---

## §3 Decision model and identifier conventions

| Prefix | Meaning | Example |
|---|---|---|
| `O` | Owner authorization decision. Only the owner can record it. | `O2` |
| `D` | Implementation decision derived from the design. Grouped under an O decision. | `D2` |
| `D-Q` | Programme decision carried from the implementation brief. Grouped under an O decision. | `D-Q9` |
| `R` | Residual risk requiring acknowledgment. | `R7` |
| `C` | Contradiction or clarification item found during this review. | `C1` |

### 3.1 Approval classes

| Class | Meaning | Decisions |
|---|---|---|
| **A — Mandatory before Phase 1** | Phase 1 must not start until the owner records this decision. | O1–O9, O11 |
| **B — Mandatory before G2** | Phase 1 may be implemented in slices, but G2 cannot close until this is recorded. | O10 |
| **C — Acknowledgment (delegated)** | A governance acknowledgment, not a new security approval. Still required as G2 evidence. | O12 |
| **D — Clarification** | A source inconsistency or missing wording that should be resolved during owner review, before signature. | C1–C9 |

Class A matches the source record exactly: Phase 0.8C §12.1 states that **O1–O9 and O11 are
prerequisites for Phase 1**, and that **O10 and O12 may be recorded in parallel but must be closed
before G2**. Phase 0.9 does not narrow or widen that rule.

### 3.2 Owner response convention

Every detailed record and checklist row initially ended with:

> **Owner response:** `PENDING` — no response recorded.

That text was intentional. Replacing it required a dated owner record; it could not be inferred from
this document, from a verbal instruction, or from the Phase 0.8C recommendation. The recorded
decisions now carry their dated owner wording in §14; only O10 and O12 remain `PENDING`.

---

## §4 Master owner decision table

Short-form summary. The full record for each decision is in §5. "Blocks" names the earliest gate
that cannot proceed; the source's mandatory Phase 1 set is repeated in §8.

| ID | Question in one line | Recommended option | Class | Blocks | Depends on | Owner response |
|---|---|---|---|---|---|---|
| **O1** | Separate context-proof table and dedicated 256-bit proof, never the refresh hash? | Approve separate `app_private.auth_session_context` + domain-separated hash | A | Phase 1 Slice 1 | O3, O5 | **`APPROVE WITH CONDITIONS`** (2026-11-08, §14.1) |
| **O2** | Revoke runtime `auth_sessions` read and move F2/F7/F8/F9 execution to the auth principal? | Approve both controls; normalize definer ownership | A | Phase 1 Slice 4; G2 (N7) | O1, auth credential (`D-Q2`), O5 | **`APPROVE WITH CONDITIONS`** + **`D-Q2` ACCEPT** (2026-11-08, §14.4) |
| **O3** | Approve F9/F7 v2 contracts, login/refresh bootstrap and orphan cleanup? | Approve app-generated raw proof, DB hash, one-time echo | A | Phase 1 Slice 2 | O1, O2 | **`APPROVE WITH CONDITIONS`** (2026-11-08, §14.2) |
| **O4** | Allow a narrow anonymous `begin_public_context` for public routes? | Approve active-clinic-only public context; no user identity | A | Phase 1 Slice 2/4 | O1, O5, O9 (Q5 amendment) | **`APPROVE AS Q5 AMENDMENT`** + **`D-Q5` ACCEPT** (2026-11-08, §14.6) |
| **O5** | Approve the per-backend ledger, TTL and sweep; restrict pooling? | Approve `backend_pid` + `backend_start` + nonce + 15-min TTL; no statement pooling | A | Phase 1 Slice 1/2; deployment | O1, O6, infra confirmation | **`APPROVE WITH CONDITIONS`** (2026-11-08, §14.3) |
| **O6** | Enforce proof on every authenticated request with no fallback? | Approve `ver=2` enforcement and 401/403/503 mapping | A | Phase 1 Slice 2 | O3, O5, O8 | **`APPROVE`** (2026-11-08, §14.7) |
| **O7** | Protect proofs from logs and error surfaces? | Approve `hide_parameters=True`, sanitized logging, bounded DB parameter logging | A | Phase 1; G2 evidence | O5, O8 | **`APPROVE`** (2026-11-08, §14.8) |
| **O8** | Maintenance-window cutover with strict `ver=2`? | Approve maintenance window + immediate rejection + legacy refresh rotation | A | Phase 1 Slice 4 cutover | O5, O6, O7 | **`APPROVE + REVOKE ALL`** (2026-11-08, §14.10) |
| **O9** | Defer role-aware policies and public projection rewrite to Phase 2/3? | Approve deferral; keep Phase 1 minimal | A | Phase 1 scope | O10 (circular; sequence O9 first) | **`APPROVE`** (2026-11-08, §14.9) |
| **O10** | Does the patient DB residual block G2? | **B** — defer with HTTP restriction + compensating control; G2 stays `PARTIAL` | B | G2 only | O9, Phase 2 plan | `PENDING` |
| **O11** | Defer `FORCE RLS` to Stage 5? | Approve/ratify deferral | A | Phase 1 (approval); Stage 5 (implementation) | Stage 5 plan | **`APPROVE`** with four prerequisites (2026-11-08, §14.5) |
| **O12** | Acknowledge the delegated GUC-removal direction? | Acknowledge; keep function names, remove GUC authority, add CI grep gate | C | G2 evidence | O1, O5 | `PENDING` |

**Reading the table.** Class A is not a statement that every decision must be *implemented* before
Phase 1; it is a statement that every Class A decision must be *approved* before Phase 1 starts.
Implementation is sequenced by the four slices in Phase 0.8C §10.

---

## §5 Detailed owner decision records

Each record uses the fields required by the Phase 0.9 brief. "Security impact if rejected" states
what the owner is choosing to live with, not what this document recommends.

### 5.1 O1 — Separate context-proof store and dedicated proof

| Field | Content |
|---|---|
| **Decision ID** | `O1` (covers `D1`, `D-Q1`, `D-Q3`) |
| **Classification** | Class A — mandatory before Phase 1 |
| **Question** | Do you approve creating a separate `app_private.auth_session_context` table that stores a domain-separated SHA-256 hash of a dedicated 256-bit context proof per session, rather than storing the proof in `auth_sessions` or reusing the refresh-token hash? |
| **Recommended option** | **Approve the separate table and dedicated proof.** The application generates `secrets.token_urlsafe(32)`; F9/F7 and the context setter hash `sha256('ctx:' || raw)` in the database; the table stores only the hash; the raw value is returned once to the application and carried in the access token as `ctx`. |
| **Alternatives** | (a) Add a `context_token_hash` column to `auth_sessions`; (b) use `auth_sessions.id` as the proof; (c) reuse `auth_sessions.token_hash` (the refresh verifier); (d) keep context only in application memory. |
| **Security impact if approved** | Separates the refresh secret from the request-context secret; a database reader cannot mint a proof from the stored hash; the runtime credential can be denied all access to the context table; logout/revocation can delete the context row without changing refresh semantics. |
| **Security impact if rejected** | A column would be readable by any credential that can `SELECT` the session row and would couple two secrets with different lifetimes; reusing the refresh hash means one leaked verifier compromises both refresh and request identity; using the session id makes a public identifier into an authenticator; an application-only cache gives no database-enforced binding. In any of these cases the N7 closure loses its proof anchor. |
| **Operational impact** | New schema/table and definer functions; no backfill of existing sessions; every post-cutover login/refresh creates a context row; users with only an old access token must re-authenticate. |
| **Dependencies** | `O3` (issuance contract), `O5` (per-request ledger), `O2` (runtime read revocation). |
| **Consequence of rejection** | Phase 1 Slice 1 cannot start as designed. Without a proof store there is no trustworthy binding between the HTTP identity and the database session; Phase 1 is blocked and the 0.8C design would need a new anchor. |
| **Evidence** | 0.8C §3.2–§3.3, `D1`/`D-Q1`/`D-Q3`; 0.8B §4; brief Q1/Q3; `models/identity.py:34-49` (refresh hash is a different secret). |
| **Owner response** | **`APPROVE WITH CONDITIONS` (2026-11-08)** — five written conditions: CSPRNG; raw value never stored or logged; verify against the live active/unexpired session; revocation/expiry invalidate the proof; refresh hash and session id never substitute. Negative tests required. Verbatim wording in §14.1. |

### 5.2 O2 — Remove runtime access to session verifiers and auth functions

| Field | Content |
|---|---|
| **Decision ID** | `O2` (covers `D2`, `D-Q9`; implicitly depends on `D-Q2`) |
| **Classification** | Class A — mandatory before Phase 1; N7 evidence closes at G2 |
| **Question** | Do you approve revoking runtime `SELECT` on `auth_sessions` and moving `EXECUTE` on F2 (`auth_record_login`), F7 (`auth_rotate_session`), F8 (`auth_revoke_session`) and F9 (`auth_create_session`) from the runtime/app role to `clinicflow_auth` only, with definer ownership normalized? |
| **Recommended option** | **Approve both controls as one package.** Revoke runtime `SELECT` on `auth_sessions`; revoke F2/F7/F8/F9 from `clinicflow_app`/runtime and `PUBLIC`; grant them only to `clinicflow_auth`; make `clinicflow_definer` the owner of the auth functions and the identity getters; normalize `is_active_clinic_admin` ownership without moving its `EXECUTE` away from runtime. |
| **Alternatives** | (a) Revoke `SELECT` only; (b) move functions only; (c) keep both and rely on policy text; (d) split auth into per-function credentials. |
| **Security impact if approved** | Closes the N7 account-takeover path: a compromised runtime credential can no longer read a victim's refresh verifier or rotate/revoke/create a session. The auth credential becomes the highest-value secret, with no table grants and a function-only surface. |
| **Security impact if rejected** | N7 remains a `BLOCKER`: a runtime SQL capability plus a forged `app.current_user_id` can read `auth_sessions.token_hash`, call F7, and rotate the victim's session to an attacker-chosen refresh token. Revoking `INSERT/UPDATE/DELETE` alone does not stop this, because F7 is executable and `SELECT` remains. |
| **Operational impact** | Login, refresh and logout require a separate auth DSN/secret and must remain available during those operations; an auth outage returns `503`, not a runtime fallback. Pool sizing, alerting and secret rotation for the auth credential become production requirements. |
| **Dependencies** | `O1` (the context store and v2 contracts), the auth LOGIN role/DSN from brief Q2 (implemented in Phase 0.3/0.6 but not restated as an O decision), `O5` (ledger), `O3` (v2 contract). |
| **Consequence of rejection** | Phase 1 Slice 4 cannot cut over; G2 cannot pass; attempting Phase 1 with runtime still holding these privileges would leave a known account-takeover path. This is one of the decisions that makes Phase 1 unsafe if rejected. |
| **Evidence** | 0.8C §4.1–§4.4, §5.1–§5.4, `D2`/`D-Q9`; `d2e4f7a1b903:242`; `d9c2e4b17f60:747`; `e4b7c1d9a206:220-230`; 0.8B §11/§13. |
| **Owner response** | **`APPROVE WITH CONDITIONS` (2026-11-08)** — both controls; three conditions: verify grants and function ownership; the auth role has no direct table grants; test availability failure, credential rotation and login/refresh/revoke behaviour. **`D-Q2` scope `ACCEPT`** (dedicated auth DSN/secret, bounded pool, availability monitoring, rotation runbook, no table grants; worker deferred to Phase 3; platform unchanged). Verbatim wording in §14.4. |

### 5.3 O3 — Version 2 session contracts and bootstrap

| Field | Content |
|---|---|
| **Decision ID** | `O3` (covers `D3`) |
| **Classification** | Class A — mandatory before Phase 1 |
| **Question** | Do you approve changing F9 and F7 so the application supplies the raw context proof, the database hashes it and creates the context row, and the function returns the session id plus the raw proof once; and approve the login/refresh bootstrap and orphan-session cleanup that depend on it? |
| **Recommended option** | **Approve the v2 contracts.** F9 accepts `context_raw`, creates the session and context row in one transaction, returns `(session_id, context_raw)`. F7 accepts `new_context_raw`, rotates the refresh session, deletes the old context row(s), creates the new context row, returns `(user_id, status, session_id, new_context_raw)`. The application then calls the runtime context setter and signs a `ver=2` access token. If bootstrap fails after F9, F8 revokes the new session. |
| **Alternatives** | (a) Generate the proof inside the database and return it; (b) reuse the refresh transaction and derive the context from the refresh token; (c) return only the hash; (d) pass only the session id and have the setter trust it. |
| **Security impact if approved** | Every live session has a context row and the proof is never stored raw; the application controls the CSPRNG; the database controls hashing; a half-created session is revoked rather than left live; rotation and reuse handling are deterministic. |
| **Security impact if rejected** | There is no defined way to issue a context row, so O1's table is inert and O6 cannot enforce anything. If the proof is generated in the database and returned, the secret crosses the same boundary but the app has less control over generation; if the session id alone is used, a public identifier becomes an authenticator; if the refresh token is reused, the domain separation is lost. |
| **Operational impact** | Service/API contract changes in `services/auth.py`; refresh path code changes; login failure after a partial bootstrap returns `503`; no backfill. |
| **Dependencies** | `O1` (table), `O2` (F9/F7 execution moves to auth). |
| **Consequence of rejection** | Phase 1 Slice 2 cannot implement proof-bearing tokens; Phase 1 is blocked. Rejecting only the echo and choosing database generation is a design change requiring re-review, not a return to the current state. |
| **Evidence** | 0.8C §3.3, §4.3 (`N7-4`), `D3`; `services/auth.py:65-97`; `d2e4f7a1b903:72-121`; `d9c2e4b17f60:127-205`. |
| **Owner response** | **`APPROVE WITH CONDITIONS` (2026-11-08)** — atomic session/context creation; one-time proof disclosure; refresh invalidates the old proof; bootstrap-failure revocation; negative tests for cleanup, rotation, old-proof rejection and rollback. O2 credential approval must be settled before implementation. Verbatim wording in §14.2. |

### 5.4 O4 — Public anonymous context

| Field | Content |
|---|---|
| **Decision ID** | `O4` (covers `D4`; references `D-Q5`, which is not separately defined in 0.8C) |
| **Classification** | Class A — mandatory before Phase 1; also a scope amendment to brief Q5 |
| **Question** | Do you approve a narrow `begin_public_context(clinic_id)` for anonymous public routes that establishes an active-clinic-only context with no user identity, while public projections remain definer-only? This is an exception to the implementation brief's Q5 position of "definer projections only; no anonymous tenant context." |
| **Recommended option** | **Approve the narrow public context, and record it explicitly as an amendment to Q5.** The public resolver uses F10b to find an active clinic, then calls `begin_public_context`; the context row has `context_kind='public'`, `user_id NULL`, `auth_session_id NULL`, and the resolved clinic id. Public child rows are read under that context; no anonymous user identity is fabricated. |
| **Alternatives** | (a) Keep the current caller-set `app.current_clinic_id` after F10b (the status quo; it is a forgery surface); (b) no public context, which breaks branch/service/doctor reads or forces a projection rewrite now; (c) rewrite all public projections in Phase 1 (pulls Phase 3 work forward); (d) expose public data through a separate unprivileged read model. |
| **Security impact if approved** | Removes the caller-set clinic GUC from anonymous paths; a public request can read only the resolved active clinic's public child rows, not another clinic and not user-scoped data; no user identity is created. The residual risk is that "public context" is still a tenant-scoped context, so the public field list and query shape must remain constrained. |
| **Security impact if rejected** | The current anonymous path keeps a caller-settable clinic GUC, which is the same forgery class as N3/N4 on a public route; or public pages break because child rows cannot be read; or Phase 1 must absorb the Phase 3 projection rewrite. None of these is a safe default. |
| **Operational impact** | Public route bootstrap changes; `begin_public_context` must validate clinic active state on every request; rate limiting/abuse controls remain an application concern. |
| **Dependencies** | `O1` (context store), `O5` (ledger), `O9` (Q5 deferral). **Cannot be approved as a pure deferral:** O4 is the exception that makes Q5's deferral coherent. |
| **Consequence of rejection** | Phase 1 Slice 2/4 is blocked for public routes. If the owner requires Q5 to remain absolute, the public-route design must be reworked before Phase 1; the 0.8C verdict would change to `NEEDS ADDITIONAL DESIGN CLARIFICATION`. |
| **Evidence** | 0.8C §3.5, §3.6 item 5, `D4`/`O4`; 0.8B lines 36 and 96 (public context was identified as unspecified); brief Q5. |
| **Owner response** | **`APPROVE AS Q5 AMENDMENT` + `D-Q5` `ACCEPT` (2026-11-08)** — narrow active-clinic-only public context approved; public field list accepted without additions; booking response excludes `patient`, `invoice` and `queue`; four mandatory conditions (read-only non-public table boundary; separate narrowly scoped booking operation; confirmation-only booking response; trusted server-side clinic resolution). Verbatim wording in §14.6. |

### 5.5 O5 — Per-backend context ledger, expiry and cleanup

| Field | Content |
|---|---|
| **Decision ID** | `O5` (covers `D5`, `D-Q6`) |
| **Classification** | Class A — mandatory before Phase 1; deployment confirmation part of the decision |
| **Question** | Do you approve a per-database-backend `app_private.request_context` ledger keyed by `backend_pid`, guarded by `backend_start` and a random nonce, with delete-before-insert, a 15-minute TTL, a definer-only sweep, and a restriction to session or transaction pooling (never statement pooling)? |
| **Recommended option** | **Approve the ledger as specified.** The ledger stores the current context kind (`user`, `clinic`, `public`), the identity/session/clinic identifiers, and a unique nonce. Each setter deletes the current backend's old row before inserting. The getter validates `backend_pid` + `backend_start` + expiry + session/context state. Expired rows are ignored even if the sweep is delayed. |
| **Alternatives** | (a) Replay identity in a transaction-local GUC (the current root cause); (b) a session temp table; (c) an application-side cache keyed by connection; (d) no ledger, relying on token parsing only. |
| **Security impact if approved** | Binds identity to a specific backend generation; a pooled connection cannot carry request A's identity into request B; PID reuse is defeated by `backend_start`; a forged GUC has no effect because the getter never reads it; an expired row stops authorizing. |
| **Security impact if rejected** | There is no trustworthy per-request binding. A pooled backend could serve a second request with the first request's identity, or the design would fall back to the GUC model. That is a direct return to the N7 class. |
| **Operational impact** | One extra setter round trip per transaction; a sweep job or administrator action; pool sizing/health checks; statement pooling is unsupported and would fail closed as an outage. No PgBouncer configuration exists in the repository, so deployment must confirm the mode. |
| **Dependencies** | `O1` (context table), `O6` (fail-closed enforcement), `O8` (cutover); infrastructure confirmation of pooling (brief Q6). |
| **Consequence of rejection** | Phase 1 is blocked: without the ledger, proof enforcement has nowhere to store the binding, and pooled requests cannot be proven independent. |
| **Evidence** | 0.8C §3.4, §3.7, §6.4, `D5`/`D-Q6`; 0.8B §§5–8; `session.py:59-80`. |
| **Owner response** | **`APPROVE WITH CONDITIONS` (2026-11-08)** — seven safeguards: per-request isolation; PID + `backend_start` binding; CSPRNG nonce bound to the request; fail closed with no legacy-GUC fallback; explicit cleanup plus expiry and definer-only sweep; verified deployment pooling mode (session/transaction tested, statement prohibited); concurrency/reuse/rollback/stale-context/PID-generation negative tests. Verbatim wording in §14.3. |

### 5.6 O6 — Fail-closed proof enforcement and error mapping

| Field | Content |
|---|---|
| **Decision ID** | `O6` (covers `D6`) |
| **Classification** | Class A — mandatory before Phase 1 |
| **Question** | Do you approve enforcing a valid `ver=2` token with `sid` and `ctx` on every authenticated request, with `401` for a missing/invalid proof, `403` for a role denial, `503` for auth/ledger unavailability, and no fallback to caller-set identity? |
| **Recommended option** | **Approve fail-closed enforcement.** A token without `ver=2`, `sid`, or `ctx` is rejected even if its signature and `sub` are valid. A valid token whose context cannot be established returns `503`; it does not fall back to a GUC, a runtime session, or a previously cached identity. Role denial remains `403`. |
| **Alternatives** | (a) Fall back to GUC identity during an auth outage; (b) return a generic `401` for all failures; (c) retry with a runtime credential; (d) accept `ver=1` tokens during a grace window. |
| **Security impact if approved** | No identity exists without a proof; an outage becomes a controlled 503 rather than a silent authorization bypass; clients and monitoring can distinguish a bad token from a role denial and from an infrastructure failure. |
| **Security impact if rejected** | Any fallback path re-creates the N7 condition: the caller can set identity. A generic error makes incident response ambiguous but is less dangerous; a grace window for `ver=1` tokens is a proof-less window and is therefore also unsafe. |
| **Operational impact** | Clients must handle `401`/`403`/`503` differently; a 503 runbook and auth availability monitoring are required; an auth outage affects login/refresh even for otherwise healthy tenants. |
| **Dependencies** | `O3` (v2 tokens), `O5` (ledger), `O8` (cutover). |
| **Consequence of rejection** | Phase 1 Slice 2 cannot be completed; if a fallback is chosen instead, Phase 1 is unsafe and G2 cannot pass. |
| **Evidence** | 0.8C §3.6, §6.5, `D6`; 0.8B §9.3; `deps.py:30-49`; `main.py:145-157`. |
| **Owner response** | **`APPROVE` (2026-11-08)** — strict fail-closed enforcement: `ver=2` with `sid` and `ctx` on every authenticated request; `401` missing/invalid proof; `403` role denial; `503` auth/context-ledger unavailability; no `ver=1` grace window; no fallback to caller-set identity, GUC identity, cached identity or runtime credentials. Verbatim wording in §14.7. |

### 5.7 O7 — Proof and secret hygiene in logs

| Field | Content |
|---|---|
| **Decision ID** | `O7` (covers `D7`) |
| **Classification** | Class A — mandatory before Phase 1; G2 evidence at `G2-15` |
| **Question** | Do you approve `hide_parameters=True` on database engines, sanitized exception logging, a ban on tokens/proofs/hashes/session ids/nonces in logs and error bodies, and bounded/disabled PostgreSQL bind-parameter logging? |
| **Recommended option** | **Approve the full hygiene package.** Engines hide bind parameters; the unhandled-exception handler logs a correlation id, route, status and static error code only; no access token, refresh cookie, `ctx`, hash, `sid` or nonce is logged; database parameter logging is not allowed to capture the raw proof; APM/tracing is configured not to capture bodies or authorization headers. |
| **Alternatives** | (a) Application-level redaction only; (b) verbose logging in non-production only; (c) accept the risk because logs are "internal". |
| **Security impact if approved** | Reduces the chance that a proof, nonce or session identifier leaks through logs, traces or error responses. This matters because the raw proof is passed as a bind value to F9/F7 and the setter. |
| **Security impact if rejected** | A single error log or APM capture can expose a live proof or a session id, widening a local bug into a credential compromise. It also fails `G2-15` and weakens incident containment. |
| **Operational impact** | Log-processing and APM configuration changes; forensic analysis uses correlation ids rather than raw parameters; support staff lose some debug detail. |
| **Dependencies** | `O5` (proof parameters exist), `O8` (cutover). |
| **Consequence of rejection** | G2 is blocked. Phase 0.8C §12.1 also lists O7 as a Phase 1 prerequisite; if the owner rejects it, Phase 1 would either pause or proceed with a documented compensating control that must be reviewed as a design change. |
| **Evidence** | 0.8C §3.6 item 8, §13 `R17`, `D7`; `main.py:145-157`; absence of `hide_parameters` in the current engines (recorded in 0.8C). |
| **Owner response** | **`APPROVE` (2026-11-08)** — approve all proposed logging and secret-hygiene protections, including `hide_parameters=True` on every relevant engine, sanitized exception logging, APM/PostgreSQL logging protections, log-capture tests and `G2-15` evidence; no raw secrets in any verbose/debug mode. Sensitive-value list recorded verbatim in §14.8. |

### 5.8 O8 — Maintenance-window cutover and legacy-token handling

| Field | Content |
|---|---|
| **Decision ID** | `O8` (covers `D8`, `D-Q7`) |
| **Classification** | Class A — mandatory before Phase 1; operational rollout decision |
| **Question** | Do you approve a maintenance-window cutover with strict `ver=2` enforcement, immediate rejection of proof-less access tokens, one-time rotation of legacy refresh tokens through F7 v2, no mixed application versions, and a choice between rotating legacy sessions or revoking all sessions? |
| **Recommended option** | **Approve the maintenance window and immediate rejection; rotate legacy refresh sessions once; do not run mixed versions.** Optionally revoke all sessions at cutover if the owner prefers a hard reset. |
| **Alternatives** | (a) Zero-downtime dual-write/expand-contract; (b) a 15-minute dual-accept window for `ver=1` access tokens; (c) a rolling deploy with old and new pods; (d) mandatory full re-login for every user. |
| **Security impact if approved** | Old and new identity authorities never serve traffic simultaneously; a proof-less access token is never accepted; a legacy refresh token is converted by rotation, not by a GUC fallback; the no-fallback invariant remains provable. |
| **Security impact if rejected** | Zero-downtime/rolling deploys either accept proof-less tokens (reopening N7) or reject them (a de facto outage for old clients). A dual-accept window keeps a proof-less path alive for its duration. Full re-login is safe but is a larger support event; it is compatible with the design. |
| **Operational impact** | Declared outage (target ≤ 30 minutes, hard stop 60 minutes); worker stopped; API scaled to zero; backup/PITR marker; smoke suite; post-cutover watch; support comms for users who must re-authenticate. |
| **Dependencies** | `O5` (ledger), `O6` (fail-closed), `O7` (log hygiene); infrastructure confirmation of pooling. |
| **Consequence of rejection** | Phase 1 cannot cut over. If the owner insists on zero downtime without an atomic switch, the design needs a new cutover architecture and the 0.8C verdict would change to `NEEDS ADDITIONAL DESIGN CLARIFICATION`. |
| **Evidence** | 0.8C §6.1–§6.5, `D8`/`D-Q7`; 0.8B §9; brief Q7. |
| **Owner response** | **`APPROVE + REVOKE ALL` (2026-11-08)** — maintenance-window cutover with strict `ver=2`; every legacy refresh session invalidated and all users re-authenticate; no mixed versions or dual-accept window; immediate rejection of proof-less access tokens; target ≤ 30 min, hard stop 60; backup/PITR marker, smoke suite, 60-minute watch; rollback tested before cutover and never restoring proof-less acceptance. Verbatim wording in §14.10. |

### 5.9 O9 — Scope deferral of role-aware policies and public projection rewrite

| Field | Content |
|---|---|
| **Decision ID** | `O9` (covers `D9`; relates to brief Q4 and Q5) |
| **Classification** | Class A — mandatory before Phase 1 |
| **Question** | Do you approve keeping Phase 1 limited to the identity/context cutover, and deferring role-aware database policies (Q4) to Phase 2 and the public-projection rewrite (Q5) to Phase 3? |
| **Recommended option** | **Approve the deferral.** Phase 1 keeps the existing role checks and policy set; it does not add a patient self-predicate to the database and does not rewrite public projections. The narrow public context in O4 is the only public-route change. |
| **Alternatives** | (a) Pull the patient role-aware policy forward into Phase 1 (option A in O10); (b) rewrite public projections now; (c) defer both and also defer the patient decision (rejected: it leaves the residual unowned). |
| **Security impact if approved** | Keeps Phase 1 small and reviewable; the patient DB residual remains and must be handled by O10; the public projection review remains a Phase 3 obligation. |
| **Security impact if rejected** | Pulling Q4 forward would close the patient DB gap sooner but expands Phase 1 with policy rewrites, recursion/performance testing and a policy-count change. Pulling Q5 forward expands Phase 1 into public field review and projection design. Neither is unsafe, but both change the schedule and the evidence set. |
| **Operational impact** | A Phase 2 plan is required for the patient policy; a Phase 3 plan is required for public projections; no Phase 1 role expansion. |
| **Dependencies** | `O10` (the patient residual decision). The two are mutually referential: O9 says "defer", O10 says "what happens to the deferred residual". Approve O9 first, then O10, or approve them as a sequenced package. |
| **Consequence of rejection** | Phase 1 scope is not fixed; if Q4 is pulled forward, O10 option A is effectively chosen and Phase 1 is delayed. If Q5 is pulled forward, O4's narrow context may be replaced by a projection rewrite. In either case, the roadmap and gate dates must be re-issued. |
| **Evidence** | 0.8C §7.3, §8.2, `D9`; brief Q4/Q5. |
| **Owner response** | **`APPROVE` (2026-11-08)** — Phase 1 stays limited to the identity/context cutover (O1–O8 and O11); role-aware database policies (Q4), the patient self-predicate and related policy work deferred to Phase 2; full public projection rewrite (Q5) deferred to Phase 3; patient-isolation residual handled under O10; `FORCE ROW LEVEL SECURITY` implementation remains Stage 5; no additional Phase 1 scope expansion. Verbatim wording in §14.9. |

### 5.10 O10 — Patient-isolation residual

| Field | Content |
|---|---|
| **Decision ID** | `O10` (covers `D10`) |
| **Classification** | Class B — mandatory before G2; **not** a Phase 1 start prerequisite |
| **Question** | How should the clinic-wide `patient_isolation` database policy be handled for G2: **A** fix it before G2, **B** defer it to Phase 2 with a narrow HTTP restriction and compensating control, or **C** treat it as not a defect? |
| **Recommended option** | **B — defer to Phase 2 with the restriction and compensating control.** Phase 1 keeps patient-role HTTP access self-scoped, adds a route/test regression gate and monitoring, records the DB-level residual, and leaves G2 `PARTIAL` until Phase 2 or a written, scoped owner acceptance. |
| **Alternatives** | **A:** add a patient self-predicate before G2 — closes the DB gap but pulls policy work, recursion/performance testing and a policy-count change into Phase 1. **C:** argue the clinic-wide read is intended and unreachable — contradicted by the policy text and the role model; the architecture's AC-11 permits a documented/accepted residual, not a denial that the gap exists. |
| **Security impact if approved (B)** | The DB still permits a patient-context backend to read all patients in the clinic. Current HTTP routes are staff-gated or self-scoped, so no current HTTP disclosure is demonstrated, but the defence-in-depth property is not met. The residual is visible, owned and scheduled. |
| **Security impact if rejected** | If **A** is chosen, Phase 1/G2 is delayed until the policy is rewritten and re-tested; this is safer but larger. If **C** is chosen, the project would be making an unsupported security claim; that is not acceptable for G2. |
| **Operational impact** | B requires a regression gate on every `/patients` route, monitoring, and a Phase 2 plan. A requires poly rewrite, test reruns and a policy-count reconciliation. |
| **Dependencies** | `O9` (scope deferral); AC-11/N18; Phase 2 plan. |
| **Consequence of rejection** | G2 cannot close. Phase 1 can still start and proceed because O10 is a G2 condition, not a Phase 1 start condition. If the owner treats the patient residual as a Phase 1 release blocker, Phase 1 pauses for option A. |
| **Evidence** | 0.8C §7.1–§7.5, `D10`; `ec102d445fbc:255-268`; `SR02_TRUSTED_IDENTITY_ARCHITECTURE.md:1112` (AC-11). |
| **Owner response** | `PENDING` — no response recorded. |

### 5.11 O11 — FORCE RLS deferral

| Field | Content |
|---|---|
| **Decision ID** | `O11` (covers `D-Q10`) |
| **Classification** | Class A — mandatory before Phase 1 (ratification); implementation deferred to Stage 5 |
| **Question** | Do you approve deferring `FORCE ROW LEVEL SECURITY` to Stage 5 rather than enabling it in the Phase 1 release? |
| **Recommended option** | **Approve/ratify the deferral.** Phase 1 does not force RLS. Table owners (migration/definer) can still bypass policies; this is the current state, not a Phase 1 regression. Stage 5 revisits it with a migration/seeding round-trip and the role-aware policy work. |
| **Alternatives** | (a) Force RLS on all tenant tables now; (b) force it per-table; (c) make it a Phase 2 prerequisite. |
| **Security impact if approved** | N7 is closed by removing caller-set identity, not by FORCE RLS. Owner/definer bypass remains a trusted-component risk, recorded as `R13`. |
| **Security impact if rejected** | Forcing RLS now could break Alembic, seeding and maintenance paths, and would expand Phase 1's regression surface. It is a defence-in-depth improvement, not a substitute for the proof binding. If the owner requires it before Phase 1, a separate design and test round is needed. |
| **Operational impact** | Stage 5 planning; no Phase 1 migration; migration/seeding role must be documented before any future FORCE RLS. |
| **Dependencies** | Stage 5 plan; O9 scope. Independent of the other decisions in the sense that it does not change the Phase 1 identity design. |
| **Consequence of rejection** | Phase 1 does not start until a FORCE RLS design is added; this is a schedule/scope change, not a reason to weaken Phase 1. The 0.8C verdict would need re-review. |
| **Evidence** | 0.8B §12; brief Q10; architecture Stage 5; 0.8C §9 `D-Q10`. |
| **Owner response** | **`APPROVE` (2026-11-08)** — ratifies the deferral to Stage 5 with exactly four prerequisites: all Phase 1 tests pass; the definer ownership matrix is stable; the migration/seeding role is documented; a disposable-database round-trip proves maintenance still works. No additional prerequisites were added. Verbatim wording in §14.5. |

### 5.12 O12 — GUC-removal acknowledgment (delegated)

| Field | Content |
|---|---|
| **Decision ID** | `O12` (covers `D-Q8` and brief Q8) |
| **Classification** | Class C — acknowledgment (delegated to Architecture); required before G2 as evidence, not a new security approval |
| **Question** | Do you acknowledge the delegated Q8 direction: keep the `app.current_user_id()`/`app.current_clinic_id()` function names and policy text, replace their bodies with ledger reads, remove all identity GUC reads/writes from the application, and add a CI grep gate? |
| **Recommended option** | **Acknowledge.** The names and signatures stay, so the existing policy set does not need a rewrite. Function bodies and ownership change. Tests and helpers that set `app.current_user_id` must stop doing so; the grep gate fails a build that reintroduces an identity GUC write. |
| **Alternatives** | (a) Rename the functions and rewrite every policy; (b) keep GUC compatibility as a fallback; (c) leave the decision entirely to Architecture without recording it. |
| **Security impact if approved** | Removes the caller-set identity root cause while preserving policy compatibility; a grep gate prevents accidental regression; the legacy GUC becomes inert rather than authoritative. |
| **Security impact if rejected** | If GUC compatibility is retained, the root cause remains available to any code path that writes the GUC. If the functions are renamed without a full policy rewrite, policies break. Neither is acceptable if the no-GUC invariant is to be provable. |
| **Operational impact** | CI gate; test-helper updates; no policy-file rewrite. **0.8C supersedes 0.8B's proposed `app.context_nonce` GUC**: the ledger stores the nonce in `app_private.request_context`, not in a new GUC. |
| **Dependencies** | `O1` (context store), `O5` (ledger); CI configuration. |
| **Consequence of rejection** | The design can still be implemented technically, but the G2 evidence set is incomplete and the delegated governance record is missing. This is a G2 blocker, not a Phase 1 start blocker under the brief's Q8 delegation. |
| **Evidence** | 0.8C §3.5, §9 `D-Q8`; 0.8B §10; brief Q8; `a6fc060e752a:25-38` (legacy GUC getters). |
| **Owner response** | `PENDING` — no response recorded. |

---

## §6 Plain-language explanations of the critical decisions

This section is written for an owner who is accountable for the risk but does not work in the
codebase daily. It uses concrete examples and states the trade-offs directly.

### 6.1 Separate context-proof storage; never reuse the refresh-token hash

**What exists today.** A login creates a refresh token. The database stores a hash of that token in
`auth_sessions.token_hash`. An access token is a signed badge that says "user X" but is not tied to a
live session; the database trusts a value the application writes into the connection
(`app.current_user_id`) to decide who the request is.

**What is proposed.** A second, independent secret — the context proof — is created at login and
refresh. It is 32 random bytes, carried in the access token as `ctx`, and stored only as
`sha256('ctx:' || raw)`. It lives in its own table, linked one-to-one to the session.

**Why not reuse the refresh hash?** They are two different keys for two different locks:

- The refresh token is a long-lived renewal coupon. It is presented rarely, to the refresh endpoint.
- The context proof is a per-request wristband. It is presented on every authenticated request.

If both used the same value, a single leaked database field would let an attacker both renew the
session and impersonate it on every request. If the context proof were a column on `auth_sessions`,
any credential that can read the session row could mint a request identity. The separate table lets
us revoke runtime read access to `auth_sessions` while still validating the proof through a definer
function.

**Why the `ctx:` prefix?** Domain separation. Even if the same raw bytes were used in both places,
the stored verifier would differ because one hash is over the raw value and the other over
`ctx:` plus the raw value. The two systems can never accidentally accept each other's value.

**What the owner is accepting.** A new table, a new secret, no backfill of existing sessions, and a
forced re-authentication for users who hold only an old access token. Users with a live refresh
cookie can rotate transparently.

### 6.2 Moving F2/F7/F8/F9 execution to the authentication principal

**Analogy.** The clinic receptionist can read patient files and update appointments — that is the
runtime role's job. The receptionist should **not** be able to print or renew staff ID badges; that
is the badge office's job. Today the receptionist's key can also operate the badge printer.

**What is proposed.** The functions that verify a password, create a session, rotate a refresh token
and revoke a session (F1/F2/F7/F8/F9) move to a separate `clinicflow_auth` login. The runtime role
keeps tenant reads/writes, but loses `EXECUTE` on those functions. The auth login has no table
grants; its power is limited to those five functions.

**Why it matters.** If an attacker gets the runtime credential through SQL injection or a leaked
DSN, they can currently call `auth_rotate_session` and turn a stolen refresh hash into a session for
any user. Moving the functions means that credential can no longer do it. The attacker would need
the auth credential, which is a separate secret, separate DSN, and separately monitored.

**The trade-off.** Login/refresh/logout now depend on the auth credential being available. If it is
down, the correct behaviour is `503`, not "use the runtime credential instead". That is a deliberate
availability-for-security trade. The auth credential becomes the highest-value secret in the system
and needs its own rotation, alerting and least-privilege review.

### 6.3 Revoking runtime `SELECT` access to `auth_sessions`

**The attack in one sentence.** If the runtime credential can read `auth_sessions` and the database
believes a caller-set `app.current_user_id`, an attacker can claim to be a victim, read the victim's
refresh hash, call the rotate function, and receive a valid session for the victim.

**Why partial fixes fail.** Revoking `INSERT`/`UPDATE` stops direct session creation but not
rotation. Revoking `DELETE` stops direct deletion but not takeover. The `session_isolation` policy is
`FOR ALL`, so it still permits `SELECT` when the forged user id matches. The rotate function only
needs `EXECUTE`, not table rights, and the runtime role still has it.

**The fix.** Remove `SELECT` on `auth_sessions` from the runtime/app role entirely, and move the
rotate/revoke/create functions to the auth principal. Defence in depth: even if the getter is
bypassed, there is no verifier to read and no function to call.

**What the owner is accepting.** Any runtime code that legitimately reads `auth_sessions` must be
rewritten to call an auth function. Tests and operational scripts must use the auth credential. No
"temporary" re-grant is permitted during an incident; that would restore the attack path.

### 6.4 Version 2 authentication contracts and legacy refresh handling

**The problem.** An old access token proves only "user X". After cutover, that is not enough: the
database needs a live session and a matching context proof. If the system silently accepts old tokens
and upgrades them using a GUC, N7 returns.

**The proposal.** A new token has `ver=2`, a session id (`sid`), and the context proof (`ctx`). A
token without all three is rejected with `401`. The application generates the raw proof, F9/F7 hash
it and store it, and the application passes the same raw value to the context setter. The raw value is
never stored.

**Legacy refresh tokens.** A user who still has a valid refresh cookie is not forced to retype a
password. The old refresh token is accepted **once** by F7 v2, which rotates the session, creates the
new context row, and returns a `ver=2` token. This is a session rotation, not a GUC fallback. A user
who has only an old access token, or whose refresh token is expired/revoked, logs in again.

**Concurrent refresh.** Two tabs or devices refreshing at the same moment can race. The row lock
serializes them; the second sees a rotated/revoked session and triggers family revocation. Both
clients may have to log in again. That is stricter than silent double-issue and is documented as an
accepted behaviour.

**The trade-off.** A short re-authentication wave at cutover and some support load. The alternative —
a dual-accept window for proof-less tokens — is a period in which the attack path still works. The
0.8C recommendation is to reject immediately and rotate legacy refresh tokens once. The owner may
instead require a full session reset; both are compatible with the design, but the reset is a larger
support event.

### 6.5 Trusted context for platform-admin operations

**The problem.** Platform administration uses a separate DSN and a separate login. Today that
dependency sets only `app.current_user_id`. After the getter flip, the getter will ignore the GUC, so
the platform function `assert_platform_admin` would see `NULL` and every platform operation would fail
closed. A naive fix is to exempt the platform DSN from the proof requirement — that would create a
second, unverified identity authority.

**The proposal.** The platform dependency establishes the **same** trusted context as a tenant
request: the platform user presents a `ver=2` token with `sid`/`ctx`, the platform connection calls
`begin_request_context`, and then F12–F15 read the trusted getter. Platform gets the context
setter/end/getter set and F12–F15; it does **not** get the ledger table or the auth functions.

**Example.** A support administrator opens the platform clinic overview. The request carries the
administrator's proof, the platform connection binds it to that backend, F12 verifies the
administrator role from the database, and the overview query runs. If the proof is missing, the
request fails closed rather than falling back to "the DSN is platform, so trust it".

**The trade-off.** Platform operations now need a valid logged-in administrator session, not just a
platform DSN. This is intentional: a leaked DSN alone should not be an authorization grant.

### 6.6 Public anonymous request context

**The problem.** A public booking page needs to show a clinic's branches, services and doctors. The
current code resolves the clinic slug through a definer projection, then writes the clinic id into
`app.current_clinic_id` so the tenant policies allow the child reads. That GUC is caller-settable —
the same forgery class as the user GUC, just on an anonymous route.

**The proposal.** Add `begin_public_context(clinic_id)`. It accepts only an active clinic, writes a
`public` ledger row with `user_id NULL` and no session, and the public child reads run under that
context. No anonymous user identity is fabricated.

**The tension with Q5.** The implementation brief's Q5 says "definer projections only; no anonymous
tenant context." O4 is a deliberate, narrow exception: a clinic-scoped context with no user. The
owner must either approve that amendment explicitly or require a different public-route design. This
is the most important scope clarification in the package; it is not a silent reinterpretation of Q5.

**The trade-off.** The public context still grants read access to the resolved clinic's child rows.
The public field list and query shape must remain constrained, and abuse/rate limiting is an
application concern. The alternative is to rewrite all public projections now (Phase 3 work) or to
leave a caller-set clinic GUC on an anonymous path.

### 6.7 Backend PID, backend start time, nonce, expiry and cleanup

**Why a PID alone is not enough.** Database connections are pooled. A backend process can serve
request A, return to the pool, and later serve request B. If the ledger keyed only on `backend_pid`,
request B could inherit request A's identity — especially if the process was restarted and the PID was
reused. `backend_start` distinguishes the current process generation; a random nonce makes accidental
row reuse detectable; the 15-minute expiry bounds the damage from an abandoned row.

**The write rule.** Each setter deletes the current backend's old row before inserting the new one. If
validation fails, the backend is left with **no** row, not the previous request's context. That is
fail-closed: a failed re-bind denies service to that request but cannot preserve a stale identity.

**Cleanup.** Expired rows are ignored by the getter, so a delayed sweep is a storage issue, not an
authorization bypass. The sweep runs as a definer-only maintenance action, outside request
transactions, and is never granted to runtime/auth/platform.

**Example.** A doctor's request and a patient's request land on the same pooled backend in sequence.
Without delete-before-insert, the patient could see the doctor's context. With the ledger, the
patient's setter deletes the doctor's row, validates the patient's proof, and inserts the patient's
context; if the proof is bad, no row remains and the patient sees zero rows.

### 6.8 Transaction pooling versus statement pooling

**Transaction pooling.** Each transaction checks out a backend. `after_begin` establishes the
context for that transaction. The setter and the getter run in the same transaction, so the
`backend_pid`/`backend_start` match. This is supported.

**Session pooling.** The backend is stable across requests. The context must be explicitly ended or
deleted, and the 15-minute TTL is the backstop. This is supported.

**Statement pooling.** Individual statements can be routed to different backends. The setter might
run on backend 1 and the getter on backend 2. The getter sees no matching row and returns `NULL`, so
queries return zero rows. That is a **functional outage**, not a safe mode. It is prohibited.

**What the owner is accepting.** An extra setter round trip per transaction (a small performance
cost), pool sizing/health-check review, and an infrastructure confirmation that no PgBouncer or proxy
is in statement mode. There is no PgBouncer configuration in the repository, so this must be
confirmed at deployment.

### 6.9 Maintenance-window cutover and rollback restrictions

**Why not zero downtime?** During a rolling or dual-write deploy, old and new application versions
serve traffic at the same time. The old version writes GUC identity; the new version requires a
proof. The system must either accept proof-less tokens (reopening N7) or reject them (an outage for
old clients). A flag or dual-write framework does not remove that choice; it hides it. The only way
to keep "no caller-set identity fallback" provable is to switch all traffic atomically.

**The sequence.** Freeze traffic and the worker; record the pre-state; take a backup/PITR marker;
apply the database migrations; deploy the new image; verify the role/grant/context behaviour; run the
smoke suite; resume traffic; watch for at least 60 minutes. Database first, then application, because
the application needs the new functions.

**Rollback.** Before the first production request after traffic resumes, a rollback is permitted:
restore the backup/PITR marker, redeploy the old image, verify the old head/grants. After traffic has
started, **do not downgrade the getter/revoke migration**: that would restore the N7 attack surface
while real sessions exist. The practical path is roll forward, or declare an incident and restore
with owner/security approval. Never "temporarily" re-grant runtime `SELECT` or re-enable GUC
getters; that is a security regression, not a rollback.

**The trade-off.** A declared outage (target ≤ 30 minutes, hard stop 60 minutes), support comms, and
operational discipline. The alternative is a longer mixed-version window in which the security
property is hard to prove.

### 6.10 Patient-isolation residual and Phase 2 deferral

**What the database policy does.** `patient_isolation` allows a runtime session with a valid clinic
context to read **all patients in that clinic**. It has no patient self-predicate. This is the
current policy and no later migration changes it.

**What the HTTP layer does.** `/patients` list/create/update are gated to clinic admin,
receptionist or doctor. `/patients/{id}` performs a self-check for the patient role.
`/patients/{id}/appointments` uses `patient_for_context`. Reports, queue and billing exclude the
patient role. So the current HTTP surface does not demonstrate a patient reading another patient's
record.

**Why it is still a defect.** RLS is the last line of defence. A compromised patient session, an
application bug that lets a patient call a staff service, or a future route could reach the
clinic-wide policy at the database level. That is an elevation beyond the patient boundary even if
today's routes are safe.

**The options.** **A** fixes the policy before G2: safest, but pulls policy work, recursion/
performance testing and a policy-count change into Phase 1. **B** defers to Phase 2 with a narrow
HTTP restriction, a route/test regression gate, monitoring and a written residual: keeps Phase 1
small, but G2 cannot be marked complete. **C** says it is not a defect: contradicted by the policy
text and the role model; the architecture's AC-11 permits a documented/accepted residual, not a
denial.

**The recommendation.** B. It is honest about the residual, keeps the current HTTP protections, and
makes the Phase 2 fix explicit. The owner may choose A if G2 must be complete before Phase 2; that
is a schedule decision, not a security shortcut.

### 6.11 `FORCE RLS` deferral

**What FORCE RLS does.** Normal RLS applies to non-owners. A table owner — and a role with
`BYPASSRLS` — can bypass the policies. `FORCE ROW LEVEL SECURITY` makes the policies apply to the
table owner too.

**Why it is deferred.** The Phase 1 problem is not owner bypass; it is caller-set identity. The
trusted getters remove that root cause. `clinicflow_definer` is `BYPASSRLS` by design, and the
migration/seeding role needs to operate. Forcing RLS now would expand Phase 1 into Alembic, seeding
and maintenance paths, with a high regression surface, before the identity work is proven.

**What remains.** Table owners and the definer can still bypass policies. That is a trusted-component
risk (`R13`), not a new Phase 1 regression. Stage 5 revisits it with a migration/seeding round-trip
and the role-aware policy work.

**The trade-off.** A future penetration test may flag owner bypass. The answer is the Stage 5 plan,
not a claim that Phase 1 closed it.

### 6.12 Required acknowledgment of residual risks

Approving Phase 1 does **not** make the system risk-free. The owner is acknowledging, at minimum:

- a stolen access token is a bearer credential until it expires; the design is not replay-proof and
  is not MFA;
- the auth credential is a high-value secret; its compromise allows login/refresh/revoke for
  arbitrary users;
- a definer bug is a total-identity compromise;
- the patient DB residual remains under O10/B;
- table owners and the definer can bypass RLS until Stage 5;
- registration/reset/verify, worker context, `auth_tokens` DML and platform authority binding are
  pre-existing gaps outside Phase 1;
- the test harness is necessary but not sufficient evidence;
- logs/APM must be configured not to capture proofs, tokens or parameters;
- a mixed-version deploy or a post-traffic downgrade can reopen N7.

The full register is in §10. No residual is "accepted" by this document; acceptance is an owner
response.

---

## §7 Dependency and decision mapping

### 7.1 D and D-Q to O mapping

| Source decision | Owner decision | What the mapping means |
|---|---|---|
| `D1` | `O1` | The separate context table is the storage half of O1. |
| `D2` | `O2` | The runtime read revoke + auth function move is O2. |
| `D3` | `O3` | The v2 contracts and bootstrap are O3. |
| `D4` | `O4` | Public context is O4. |
| `D5` | `O5` | The per-backend ledger is O5. |
| `D6` | `O6` | Fail-closed proof enforcement is O6. |
| `D7` | `O7` | Log/parameter hygiene is O7. |
| `D8` | `O8` | Cutover and legacy-token handling are O8. |
| `D9` | `O9` | Scope deferral is O9. |
| `D10` | `O10` | The patient residual is O10. |
| `D-Q1` | `O1` | Protected schema/table approval. |
| `D-Q3` | `O1` | Dedicated proof/token semantics. |
| `D-Q6` | `O5` | Pooling mode confirmation. |
| `D-Q7` | `O8` | Token cutover. |
| `D-Q8` | `O12` | GUC-removal acknowledgment. |
| `D-Q9` | `O2` | Auth function ownership/`EXECUTE`. |
| `D-Q10` | `O11` | `FORCE RLS` deferral. |
| `D-Q2` (accepted 2026-11-08; see §14.4) | `O2` | Auth credential scope: F1/F2/F7/F8/F9 on `clinicflow_auth`, dedicated DSN/secret/pool, worker deferred, platform unchanged. |
| `D-Q5` (accepted 2026-11-08; see §14.6) | `O4` + `O9` | Public-route amendment: narrow active-clinic public context, no user identity, approved public field list; full projection rewrite deferred to Phase 3. |

**Finding (documentation gap, now closed).** 0.8C uses `D-Q2` and `D-Q5` as dependencies but does
not include them in its §9 register. They are defined only in the earlier implementation brief (Q2
and Q5). **Both were drafted in Phase 0.9A and accepted by the owner on 2026-11-08**: `D-Q2` as part
of O2 (§14.4) and `D-Q5` as part of O4 (§14.6). The public-context design itself is in 0.8C §3.5.

### 7.2 Dependency graph and recommended approval order

```text
Clarifications first (C1-C9):
  C1 public context vs Q5  -> affects O4/O9
  C2 auth credential/Q2    -> affects O2
  C3 F11/F12-F15 grant     -> affects O2 (migration detail)
  C4 Q10 status            -> affects O11
  C5 gate labels           -> affects O2/O7/O10
  C6 Q7 cutover choice     -> affects O8
  C7-C9 documentation      -> no gate change

Package A - proof foundation:
  O1 (context store)
    + O3 (v2 issuance)
    + O5 (ledger/pooling)
    + O2 (runtime revoke + auth functions)
    + O11 (FORCE RLS deferral ratification)

Package B - enforcement and cutover:
  O6 (fail-closed)
    + O7 (log hygiene)
    + O8 (maintenance window)
    + O4 (public context)
    + O9 (scope deferral)

Package C - G2:
  O10 (patient residual, after O9)
    + O12 (GUC-removal acknowledgment)
```

The source rule is stricter than the package labels: **all of O1–O9 and O11 must be approved before
Phase 1 starts** (0.8C §12.1). The packages describe implementation order, not a licence to start
with a partial approval.

### 7.3 Decisions that cannot be approved independently

| Group | Why it must be decided together | Safe sequencing |
|---|---|---|
| **O1 + O3** | O1 creates the table; O3 creates the only path that writes a row. O1 alone is inert; O3 alone has nowhere to store the hash. | Approve as one package; implement Slice 1 then Slice 2. |
| **O1 + O2 + O5** | The context store, the runtime read revoke and the ledger are the three parts of the proof binding. If O2 is rejected, runtime can still read/rotate sessions; if O5 is rejected, there is no per-request binding; if O1 is rejected, neither has an anchor. | Approve together; implement in Slices 1, 2 and 4. |
| **O2 + O3** | F7/F9 v2 are auth functions. Approving the contracts while leaving `EXECUTE` on runtime gives a false sense of closure; approving the move without the contracts leaves the old return shape. | One package. |
| **O4 + O9 (Q5)** | O4 is the narrow exception to Q5; O9 defers the broader public-projection rewrite. O4 cannot be described as "deferring Q5" on its own, and O9 alone leaves public routes either broken or on the caller-set GUC. | Approve O9 first (scope), then O4 (exception), or as a labelled pair. |
| **O5 + O6 + O8** | The ledger stores the binding, O6 refuses to proceed without it, and O8 is the only cutover that keeps old and new identity authorities from overlapping. | One enforcement/cutover package. |
| **O9 + O10** | Circular dependency in 0.8C: D9 lists D10, D10 lists D9. O9 says "defer the patient policy"; O10 says "what happens to the deferred residual". | Approve O9 first, then O10; or approve as a pair with O9 recorded first. |
| **O11** | Independent of the identity design. It can be ratified alone, but its implementation is Stage 5. | Ratify in Package A; implement later. |
| **O12** | Independent acknowledgment, but its implementation touches O1/O5 and CI. | Record in Package C or earlier; no security approval. |

### 7.4 Contradictions and wording inconsistencies found

| ID | Inconsistency | Source locations | Effect on the owner decision | Required resolution |
|---|---|---|---|---|
| **C1** | **Q5 vs public context.** The brief says "definer projections only; no anonymous tenant context". 0.8C introduces `begin_public_context` for anonymous routes in Phase 1 and does not label it a Q5 deviation. | Brief Q5 (line 37); 0.8C §3.5, `D4`, `O4`; 0.8B lines 36/96 | O4 is a substantive amendment to an earlier programme decision, not a routine approval. | Owner must explicitly approve O4 as a narrow Q5 amendment, or require a different public-route design. If Q5 must remain absolute, O4 is rejected and the verdict becomes `NEEDS ADDITIONAL DESIGN CLARIFICATION`. **Resolved 2026-11-08:** O4 approved as an explicit Q5 amendment with `D-Q5` accepted (§14.6). |
| **C2** | **Auth credential/Q2 is assumed, not decided.** O2 depends on `D-Q2`, but 0.8C §9 has no D-Q2 row. | 0.8C `D2` dependency; brief Q2; Phases 0.2/0.3/0.6 | The owner is asked to approve moving functions to a credential whose operational model (DSN, secret, pool, availability) is not restated in the decision record. | Add a cross-reference to the Phase 0.3/0.6 auth credential approvals and confirm the auth DSN/secret/availability before O2 is signed. **Resolved 2026-11-08:** `D-Q2` accepted with O2 (§14.4); grant/ownership, no-table-grant and availability/rotation tests remain O2 conditions. |
| **C3** | **Q7 cutover differs.** The brief recommends force re-login within a 15-minute TTL and mentions a 15-minute dual-accept; 0.8C recommends immediate rejection and no dual-accept. | Brief Q7 (lines 39, 312); 0.8A §9; 0.8B §9.2; 0.8C `D-Q7`, `O8` | The owner must choose between immediate rejection (recommended), a 15-minute dual-accept, or a full session revoke. The choice changes user impact and the proof-less window. | Record the choice in O8. Do not treat the brief's dual-accept as the default; 0.8C is authoritative on the recommendation. **Resolved 2026-11-08:** O8 approved with **REVOKE ALL** and no dual-accept (§14.10). |
| **C4** | **Q10 status conflict.** 0.8A says Q10 is "decided: defer"; 0.8B calls it a decision but lists D-Q10 as an approval; 0.8C lists D-Q10/O11 as owner approval required. | 0.8A §12; 0.8B §12 and §16; 0.8C `D-Q10`, `O11` | O11 may be a ratification of an already-decided position rather than a new decision. The mandatory Phase 1 set still includes it. | Owner records O11 as ratification (recommended) or reopens it. Clarify "Stage 5" (0.8C) vs "Slice 5" (0.8B). **Resolved 2026-11-08:** O11 recorded as `APPROVE` — ratification of the Stage 5 deferral (§14.5). |
| **C5** | **Gate labels are imprecise.** 0.8C's O table says O2 and O7 block G2, while §12.1 says O1–O9 and O11 are prerequisites for Phase 1. | 0.8C §12 table and §12.1 | An owner could read O2/O7 as "only needed at G2" and approve Phase 1 without them. | Treat all Class A decisions as approval-before-Phase-1; their *evidence* (N7 tests, log tests) closes at G2. Record this interpretation in the authorization. |
| **C6** | **`app.context_nonce` GUC drift.** 0.8B §10 proposes a new `app.context_nonce` GUC; 0.8C §3.4 stores the nonce in the ledger and says no new GUC. | 0.8B §10; 0.8C §3.4/§3.5 | O12's "remove GUC reads/writes" must not be read as "add a new GUC for the nonce". | Confirm 0.8C is authoritative: the nonce lives in `app_private.request_context`, not in a GUC. |
| **C7** | **Getter implementation drift.** 0.8B Slice 1 says "new trusted getters under new names" and C3 "re-point canonical getters"; 0.8C replaces the existing `app.current_*` bodies in place, keeping names/signatures. | 0.8B §14.1; 0.8C §3.5/§10 Slice 4 | Both preserve policy text, but the migration/rollback plan differs. | Confirm 0.8C's in-place replacement is authoritative; the migration review must use that plan. |
| **C8** | **Platform grant drift.** 0.8B §13 gives platform F11–F15; 0.8C §5.2/§5.3 gives platform F12–F15, with F11 on runtime/app. | 0.8B §13; 0.8C §5.2–§5.3 | The Slice 4 migration's grant matrix could differ depending on which record is followed. | Reconcile before the cutover migration. If the platform genuinely needs F11, grant it explicitly; do not infer it. |
| **C9** | **Policy count.** The tracker says 29 policies; the architecture says 30; 0.8C records `NEEDS CLARIFICATION`. | STAGE4 §18.4; architecture lines 34/217/263; 0.8C V22/G2-02 | Not an owner decision, but G2 cannot assert a count until the catalog is read. | Resolve with `pg_policies` at G2; no count claim now. |

### 7.5 Missing decision wording

1. **`D-Q2` and `D-Q5` have no 0.8C register rows.** They are referenced as dependencies but defined
   only in the earlier brief. This is a traceability defect. The owner decision table maps them to
   O2 and O4/O9, but the Phase 1 record should add the missing rows or cross-references.
2. **O4 does not cite Q5's exact prohibition.** It should say "this amends Q5" explicitly. Phase 0.9
   adds that wording; the owner should treat O4 as an amendment, not a clarification.
3. **O2 does not state the auth credential's operational prerequisites.** It names "auth credential"
   as a dependency but does not restate the DSN/secret/pool/availability requirement. The owner
   should require those to be confirmed before signature.
4. **O11 does not resolve the "already decided" status.** It should state whether the owner is
   ratifying or reopening Q10.
5. **No decision row covers the F11/F12–F15 grant boundary.** This is an implementation detail for
   Slice 4, but it must be reconciled in the migration review.

---

## §8 Authorization blockers and classification

### 8.1 Decisions that must be approved before Phase 1

These are the Class A decisions. They match the source record exactly (0.8C §12.1: O1–O9 and O11).

| Decision | Why it blocks Phase 1 | What approval unlocks |
|---|---|---|
| **O1** | No context store means no proof binding. | Slice 1 can be implemented. |
| **O2** | N7 remains an account-takeover path. | Slice 4 can remove runtime read/execute. |
| **O3** | No v2 contract means no context row can be issued. | Slice 2 can implement proof-bearing tokens. |
| **O4** | Public routes either keep a caller-set clinic GUC or break. | Public route bootstrap can be implemented. |
| **O5** | No ledger means no per-request binding; pooling is unsafe. | Slices 1/2 and deployment can proceed. |
| **O6** | No fail-closed enforcement means a fallback path can survive. | Slice 2 enforcement can be completed. |
| **O7** | Proofs can leak through logs/APM; G2-15 fails. | Slice 2/4 can be operated safely. |
| **O8** | No safe cutover means old and new identity authorities overlap. | Slice 4 cutover can be scheduled. |
| **O9** | Phase 1 scope is not fixed; O10 cannot be framed. | The four-slice roadmap is authorized. |
| **O11** | The source treats FORCE RLS deferral as a Phase 1 prerequisite/ratification. | Phase 1 can proceed without forcing RLS. |

### 8.2 Decisions that can be deferred (to a named gate)

| Decision | Can be deferred until | Why it is not a Phase 1 start blocker |
|---|---|---|
| **O10** | Before G2 | Phase 1 can implement Slices 1–4; G2 cannot close without the patient residual decision. |
| **O12** | Before G2 | The brief delegates Q8 to Architecture; it is an acknowledgment/evidence item, not a new security approval. |
| **O11 implementation** | Stage 5 | The decision/ratification is Class A, but the FORCE RLS change itself is out of Phase 1. |

**No other mandatory decision can be deferred past Phase 1.** O1–O9 and O11 must be recorded before
Slice 1/2 implementation per 0.8C §12.1 and §14.1.

### 8.3 Decisions that require additional clarification

These do not necessarily prevent the owner from reviewing the package, but they should be resolved
before signature because they affect what the owner is approving.

| Item | Clarification needed | Affects |
|---|---|---|
| **C1** | Is O4 an explicit amendment to Q5, or must public routes remain "definer projections only"? | O4, O9, Phase 1 scope — **resolved 2026-11-08: O4 + `D-Q5` accepted (§14.6)** |
| **C2** | Confirm the auth credential's DSN/secret/pool/availability and the Q2 scope (worker deferred). | O2 — **resolved 2026-11-08: `D-Q2` accepted (§14.4)** |
| **C3** | Reconcile the F11/F12–F15 platform grant boundary. | O2, Slice 4 migration |
| **C4** | Is O11 a ratification of an already-decided Q10, or a fresh decision? | O11 — **resolved 2026-11-08: ratification recorded (§14.5)** |
| **C5** | Confirm that O2/O7 are approval-before-Phase-1 even though their evidence closes at G2. | O2, O7, O10 |
| **C6** | Confirm Q7: immediate rejection (recommended) vs 15-minute dual-accept vs full session revoke. | O8 — **resolved 2026-11-08: `REVOKE ALL`, no dual-accept (§14.10)** |
| **C7** | Confirm 0.8C's in-place getter replacement is authoritative over 0.8B's "new names" plan. | Slice 1/4 migration |
| **C8** | Confirm no new `app.context_nonce` GUC; the nonce lives in the ledger. | O12 |
| **C9** | Accept that the policy count is unresolved until the G2 catalog read. | G2-02, not Phase 1 |

### 8.4 Decisions that would make Phase 1 unsafe if rejected

| Decision | If rejected, what becomes unsafe | Why |
|---|---|---|
| **O1** | The proof has no storage anchor. | A column/reused hash/session id all collapse the separation between refresh and request identity. |
| **O2** | N7 account takeover remains. | Runtime can read the refresh verifier and execute F7. |
| **O4** | Public routes keep a caller-set clinic GUC, or break. | That is the same forgery class on an anonymous path. |
| **O5** | Pooled requests can inherit stale identity. | Without the ledger, the binding is per-connection state, not per-request. |
| **O6** | An outage can become a silent authorization fallback. | A fallback to GUC identity re-creates N7. |
| **O7** | A proof or session id can leak through logs/APM. | The raw proof is passed as a bind value. |
| **O8** | Mixed versions or dual-accept keep a proof-less window open. | Old and new identity authorities overlap. |

**Not "unsafe" but still blocking:** O3 (without it the design cannot issue a proof), O9 (scope and
patient ownership), O11 (schedule/scope if FORCE RLS is forced now), O10 (G2 only; choosing A is
safer but slower, choosing C is an unsupported claim), O12 (governance/evidence only).

### 8.5 What is not an authorization blocker

- The tests are `NOT RUN`. That blocks **G2**, not the owner's review. Approving Phase 1 authorizes
  the work that will run them; it does not assert they pass.
- The policy-count discrepancy is a G2 evidence gap.
- The patient DB residual is a G2 condition (O10), not a Phase 1 start condition.
- The pre-existing gaps (registration/reset, worker, `auth_tokens` DML, platform authority binding,
  B5/B8/B10) are out of Phase 1 scope; they are residual risks, not reasons to reject the identity
  design.

---

## §9 Mandatory authorization checklist

**Instructions.** The owner completes this checklist only after reviewing §5–§7 and resolving the
clarifications in §8.3. A row is not approved because it is recommended; it is approved only when the
owner writes a response and signs §12. No row in this document is pre-filled.

### 9.1 Decision checklist

| # | Decision | Class | Owner response (owner to complete) |
|---|---|---|---|
| 1 | **O1** — separate context table + dedicated proof | A | **`APPROVE WITH CONDITIONS`** (2026-11-08) — conditions in §14.1 |
| 2 | **O2** — revoke runtime `SELECT`; move F2/F7/F8/F9 to auth | A | **`APPROVE WITH CONDITIONS`** + **`D-Q2` ACCEPT** (2026-11-08) — conditions in §14.4 |
| 3 | **O3** — F9/F7 v2 contracts and bootstrap | A | **`APPROVE WITH CONDITIONS`** (2026-11-08) — conditions in §14.2 |
| 4 | **O4** — narrow `begin_public_context` (Q5 amendment) | A | **`APPROVE AS Q5 AMENDMENT`** + **`D-Q5` ACCEPT** (2026-11-08) — field list and four conditions in §14.6 |
| 5 | **O5** — per-backend ledger, TTL, sweep, pooling restriction | A | **`APPROVE WITH CONDITIONS`** (2026-11-08) — conditions in §14.3 |
| 6 | **O6** — fail-closed proof enforcement and error mapping | A | **`APPROVE`** (2026-11-08) — wording in §14.7 |
| 7 | **O7** — `hide_parameters`, sanitized logs, bounded DB parameters | A | **`APPROVE`** (2026-11-08) — protections and sensitive-value list in §14.8 |
| 8 | **O8** — maintenance-window cutover and legacy refresh handling | A | **`APPROVE + REVOKE ALL`** (2026-11-08) — wording in §14.10 |
| 9 | **O9** — defer Q4/Q5, fix Phase 1 scope | A | **`APPROVE`** (2026-11-08) — scope in §14.9 |
| 10 | **O10** — patient residual: A, B or C (recommend B) | B (before G2) | `PENDING` |
| 11 | **O11** — ratify `FORCE RLS` deferral to Stage 5 | A | **`APPROVE`** (2026-11-08) — four prerequisites in §14.5 |
| 12 | **O12** — acknowledge delegated GUC removal | C (before G2) | `PENDING` |

### 9.2 Operational prerequisite confirmations

These are not new security decisions; they are the conditions the owner must confirm so Phase 1 is
executed safely. They are repeated from 0.8C §12.1.

| # | Confirmation | Owner response |
|---|---|---|
| P1 | Only the disposable `127.0.0.1:55432/clinicflow_rls_test` database will be used; no host `5432`, no `backend/.env`, no `chalkmate-postgres`. | `PENDING` |
| P2 | Pytest will run sequentially; no parallel test run against the disposable database. | `PENDING` |
| P3 | No completed migration will be downgraded; rollback follows 0.8C §6.5. | `PENDING` |
| P4 | No control will be weakened, skipped or `xfail`ed to make a test pass. | `PENDING` |
| P5 | N7 remains a `BLOCKER` until N7a–N7o pass on the cutover configuration. | `PENDING` |
| P6 | G2 remains `PARTIAL`; this authorization does not claim production readiness. | `PENDING` |
| P7 | Pooling mode will be confirmed as session or transaction; statement pooling is prohibited. | `PENDING` |
| P8 | The auth credential's DSN, secret, pool sizing and availability monitoring will be confirmed before O2 is implemented. | `PENDING` |
| P9 | Logs/APM/PostgreSQL parameter logging will not capture tokens, proofs, hashes, session ids or nonces. | `PENDING` |

### 9.3 Checklist integrity

- This checklist is **not signed**. It is a template for the owner.
- The presence of a recommendation in §5 does not mean the owner has accepted it.
- If the owner approves with conditions, the conditions must be written in §12 and reflected in the
  Phase 1 evidence record.
- If the owner rejects a Class A decision, Phase 1 does not start; see §11.4.

---

## §10 Residual risk acknowledgment

The risks below are carried from 0.8C §13. "Acknowledgment" is an owner action; this document records
none. A risk is not closed by being listed.

| Risk | Summary | Relevant decision | Residual after Phase 1 | Owner acknowledgment |
|---|---|---|---|---|
| **R1** | A definer bug in a setter/getter is a total identity compromise. | O1, O5 | Cannot be eliminated; definer is a trusted component. | `PENDING` |
| **R2** | Compromise of `clinicflow_auth` allows arbitrary login/refresh/revoke. | O2 | Auth credential becomes the highest-value secret. | `PENDING` |
| **R3** | A stolen access token is a bearer compromise until expiry. | O1, O3, O8 | Not replay-proof; not MFA. | `PENDING` |
| **R4** | Statement pooling or a proxy breaks backend affinity. | O5 | Fails closed (401/503), not impersonation. | `PENDING` |
| **R5** | Sweep failure leaves expired ledger rows. | O5 | Getters ignore expired rows; storage growth only. | `PENDING` |
| **R6** | Platform context bootstrap omitted or bypassed. | O2, O4 | Platform fails closed; no table grants. | `PENDING` |
| **R7** | Patient DB-level clinic-wide read remains. | O10 (B) | Open until Phase 2 or written acceptance. | `PENDING` (requires O10) |
| **R8** | Legacy refresh tokens/sessions during cutover. | O8 | Rotation handles live refresh; expired users re-login. | `PENDING` |
| **R9** | `auth_tokens` DML remains runtime (B4). | O9 | Out of Phase 1; Phase 4b/Stage 5. | `PENDING` |
| **R10** | Registration/reset/verify remain blocked (B3). | O9 | Out of Phase 1; Phase 4b. | `PENDING` |
| **R11** | Worker has no user context (B6/P11). | O9 | Out of Phase 1; Phase 3. | `PENDING` |
| **R12** | Policy count ambiguity (29 vs 30). | G2 evidence | Not an exploit; evidence gap. | `PENDING` |
| **R13** | `FORCE RLS` deferred; owners bypass RLS. | O11 | Table owners remain trusted until Stage 5. | `PENDING` |
| **R14** | Test harness cannot fully model pooling/roles. | G2 evidence | A green suite is necessary, not sufficient. | `PENDING` |
| **R15** | "Proof" misunderstood as replay-proof or MFA. | O1, O3 | Documentation/architecture risk. | `PENDING` |
| **R16** | Mixed-version deploy or rollback reopens N7. | O8 | Operational discipline required. | `PENDING` |
| **R17** | Proof/nonce/hash leakage via logs, traces or error bodies. | O7 | APM/PostgreSQL logging must be configured. | `PENDING` |
| **R18** | `is_active_clinic_admin` ownership normalization breaks policy execution. | O2 | Must be verified at cutover. | `PENDING` |

### 10.1 Residual-risk statement

Approving the Phase 1 decisions would mean accepting the **design residual risks** R1–R6, R8, R12,
R14–R18 as described, **not** closing them. R7 is separate and requires O10. R9–R11 and R13 remain
pre-existing/out-of-scope gaps; O9 and O11 record the deferral, not a fix.

No risk in this table is accepted by Phase 0.9. The owner's acknowledgment is `PENDING` for every row.

---

## §11 Phase 1 authorization conditions

### 11.1 What a complete approval would authorize

If the owner approves O1–O9 and O11, and records O10/O12 as required, the authorization would permit:

1. **Slice 1** — context-store migration in a disposable database.
2. **Slice 2** — trusted application context, `ver=2` tokens, platform/public bootstrap, error
   mapping, log hygiene.
3. **Slice 3** — security verification (AC/N/P, N7a–N7o, patient HTTP/DB evidence) on the disposable
   database.
4. **Slice 4** — controlled cutover under the maintenance-window plan, with the evidence record.

It would **not** authorize Phase 2, Phase 3, Phase 4b, Stage 5, a G2 pass, a production-readiness
claim, or any change outside the four slices.

### 11.2 Conditions attached to any approval

1. **No caller-set identity GUC fallback at any point**, including outages, rollback and emergency
   recovery.
2. **N7 remains a `BLOCKER`** until N7a–N7o pass on the cutover configuration.
3. **Mandatory-test rule** (0.8C §11.2): no AC/N/P test may be skipped, `xfail`ed or treated as an
   expected failure to make G2 pass.
4. **Disposable DB only**: `127.0.0.1:55432/clinicflow_rls_test`; no host `5432`, no `backend/.env`,
   no `chalkmate-postgres`; sequential pytest; no downgrade of completed migrations.
5. **Evidence retention**: before/after catalog, test output, cutover record, owner decisions and any
   residual acceptance.
6. **G2 remains `PARTIAL`** until the full G2 gate and O10 are satisfied.
7. **O4 is an explicit Q5 amendment**; if the owner does not accept it, Phase 1 public-route work
   pauses for a new design.
8. **O2's auth credential prerequisites** (DSN, secret, pooling, availability) are confirmed before
   implementation.

### 11.3 Partial approval

Phase 0.8C §12.1 does not permit a partial start: O1–O9 and O11 are prerequisites for Phase 1. If the
owner approves only some of them:

- **No Phase 1 slice starts.**
- Design/documentation work may continue, and the owner may record the remaining decisions later.
- A partial approval must not be described as "Phase 1 approved with conditions" unless every Class A
  decision is recorded. The correct description is "Phase 1 remains blocked pending O…".

**Status 2026-11-08:** all Class A decisions O1–O9 and O11 are recorded. Phase 1 is therefore
*eligible* for a separate explicit authorization, but it is **not authorized** and no slice starts
until that authorization is given.

### 11.4 Consequence of rejection

| Rejected decision | Consequence |
|---|---|
| **O1, O2, O3, O5** | The proof foundation is incomplete; Phase 1 is blocked or unsafe. The design must be revised before re-review. |
| **O4** | Public routes either keep the caller-set clinic GUC or break; Q5 remains absolute; the verdict becomes `NEEDS ADDITIONAL DESIGN CLARIFICATION`. |
| **O6, O8** | A fallback or mixed-version window remains; Phase 1 is unsafe. |
| **O7** | G2-15 cannot pass; proof leakage risk remains; Phase 1 should not cut over without a reviewed compensating control. |
| **O9** | Phase 1 scope expands (Q4/Q5 pulled forward) or O10 cannot be framed; re-plan required. |
| **O10** | G2 cannot close. Choosing A delays Phase 1/G2; choosing C is not supportable. Phase 1 itself can proceed under B. |
| **O11** | Phase 1 pauses for a FORCE RLS design; this is a scope/schedule change, not a reason to weaken the identity design. |
| **O12** | G2 evidence is incomplete; the design can still be implemented, but the delegated governance record is missing. |

### 11.5 What approval would not prove

- That N7 is fixed (tests not run; implementation not started).
- That the patient DB residual is closed (O10/B).
- That the system is production-ready.
- That any AC/N/P test passes.
- That the auth credential, pooling mode or log pipeline is production-configured.

---

## §12 Owner response and authorization record

**This section is intentionally blank.** Phase 0.9 prepares it; it does not complete it. Filling it in
is the owner's act, and it must be dated and attributable.

### 12.1 Owner details

| Field | Owner entry |
|---|---|
| Owner name | ______________________________ |
| Role / authority | ______________________________ |
| Date | ______________________________ |
| Review completed (version/commit) | ______________________________ |
| Clarifications C1–C9 resolved? | Yes / No / Deferred (list) |

### 12.2 Decision responses

| Decision | Response (`APPROVE` / `APPROVE WITH CONDITIONS` / `REJECT` / `DEFER`) | Conditions / notes |
|---|---|---|
| O1 | `APPROVE WITH CONDITIONS` (2026-11-08) | Five conditions; see §14.1 for verbatim wording and mandatory negative tests. |
| O2 | `APPROVE WITH CONDITIONS` + `D-Q2` ACCEPT (2026-11-08) | Three conditions; see §14.4. N7 evidence closes at G2. |
| O3 | `APPROVE WITH CONDITIONS` (2026-11-08) | Five safeguards; see §14.2. O2 must be settled before implementation. |
| O4 | `APPROVE AS Q5 AMENDMENT` + `D-Q5` ACCEPT (2026-11-08) | Field list accepted without additions; booking response excludes `patient`/`invoice`/`queue`; four mandatory conditions; see §14.6. |
| O5 | `APPROVE WITH CONDITIONS` (2026-11-08) | Seven safeguards; see §14.3. Deployment pooling mode must be confirmed before release. |
| O6 | `APPROVE` (2026-11-08) | Strict `ver=2`/`sid`/`ctx`; `401`/`403`/`503`; no grace window or fallback; see §14.7. |
| O7 | `APPROVE` (2026-11-08) | Full hygiene package; sensitive-value list; `G2-15` evidence; see §14.8. |
| O8 (cutover choice: rotate / revoke all / dual-accept) | `APPROVE + REVOKE ALL` (2026-11-08) | Legacy sessions revoked; re-authentication required; rollback tested and never proof-less; see §14.10. |
| O9 | `APPROVE` (2026-11-08) | Q4 to Phase 2; Q5 to Phase 3; residual under O10; no Phase 1 expansion; see §14.9. |
| O10 (A / B / C) | | |
| O11 | `APPROVE` (2026-11-08) | Ratifies Stage 5 deferral with four prerequisites; see §14.5. Implementation remains Stage 5. |
| O12 | | |

### 12.3 Residual risk responses

| Risk group | Acknowledged? | Notes / compensating control |
|---|---|---|
| R1–R6, R8, R12, R14–R18 (design/operational) | Yes / No | |
| R7 (patient residual) | Yes / No / Requires Phase 2 | |
| R9–R11, R13 (pre-existing/out of scope) | Yes / No | |

### 12.4 Authorization statement (template — unsigned; a separate explicit authorization is required)

> I, **[name]**, in the role of **[role]**, have reviewed
> `docs/security/SR02_PHASE0_SLICE_0_09.md`, the Phase 0.8C design record and the referenced
> predecessor documents. I understand that Phase 0.8C's verdict was a recommendation, that no test
> has been run, that G2 remains `PARTIAL`, and that N7 remains a `BLOCKER` until its negative tests
> pass.
>
> I authorize Phase 1 to proceed within the four-slice scope in Phase 0.8C §10, subject to the
> conditions recorded above and the following limitations:
>
> **[conditions]**
>
> I understand that this authorization does **not** approve Phase 2, Phase 3, Phase 4b or Stage 5,
> does **not** mark G2 as passed, and does **not** constitute a production-readiness claim.
>
> Signed: ______________________  Date: ______________

### 12.5 Current status

| Field | Value |
|---|---|
| Owner response recorded? | **Yes — all Class A: O1–O9 and O11 (2026-11-08); O10 and O12 still `PENDING`** |
| Approval date | **Not set** (no overall authorization) |
| Authorized scope | **None** |
| Phase 1 status | **All Class A decisions recorded; Phase 1 is eligible for a separate explicit authorization but remains unauthorized** |
| G2 status | **`PARTIAL`** |

---

## §13 Review verdict

**`OWNER DECISIONS READY FOR REVIEW`** (verdict as issued at preparation)

**Current status (2026-11-08):** all Class A decisions **O1–O9 and O11 are recorded**; Phase 1 is
**eligible for a separate explicit authorization but remains unauthorized**; O10 and O12 are still
open; G2 remains `PARTIAL`.

### 13.1 Basis for the verdict

- Every mandatory decision in the source record is represented: O1–O9 and O11 (Class A), O10
  (Class B, before G2) and O12 (Class C acknowledgment).
- Every decision has a stated question, recommendation, alternatives, security impact, dependencies
  and consequence of rejection.
- The D1–D10 and D-Q1/D-Q3/D-Q6–D-Q10 decisions are mapped to the O decisions; the implicit D-Q2 and
  D-Q5 references are identified and mapped.
- The critical decisions are explained in plain language with examples and explicit trade-offs.
- The contradictions and missing wording are recorded (C1–C9), not hidden. C1 (Q5/public context)
  is resolved by O4/`D-Q5`; C2 (auth credential) is resolved by the accepted `D-Q2`; C4 (Q10) is
  resolved by the O11 ratification. C5–C9 remain clarifications/evidence.
- The authorization record is not blank: **all Class A decisions O1–O9 and O11 are recorded
  (2026-11-08)** in §14.1–§14.10; **`D-Q2` and `D-Q5` are both accepted**. `D-Q5` is now the
  recorded public-route amendment. No overall authorization exists; **O10 and O12** remain
  unrecorded, and the approval date and authorization statement remain blank.

### 13.2 Why not `NEEDS ADDITIONAL DESIGN CLARIFICATION`

The Phase 1 design is documented and implementable. The remaining owner item is **O10's residual
option**; the former open choices (O4's Q5 amendment, O8's cutover mode) and the `D-Q2`/`D-Q5`
traceability gap are now recorded. Status conflicts in earlier records (Q10, Q7, getter approach)
remain documentation history, not design blockers. None requires a new architecture. If the owner
later requires Q5 to remain absolute, or rejects O1/O2/O5/O6, the verdict must change to
`NEEDS ADDITIONAL DESIGN CLARIFICATION`.

### 13.3 Why not `NOT READY FOR OWNER REVIEW`

The decision set is complete enough to review, the recommendations are explicit, and the safety
constraints are recorded. `NOT READY` would require a missing decision that the owner cannot evaluate
or a source conflict that makes the package misleading. C1–C9 are disclosed and bounded.

### 13.4 What would change this verdict

- **`NEEDS ADDITIONAL DESIGN CLARIFICATION`** if O4 is rejected and Q5 must remain absolute; if O1,
  O2, O5 or O6 is rejected; or if the auth-credential/Q2 gap cannot be resolved from the existing
  records.
- **`NOT READY FOR OWNER REVIEW`** if a new source inspection finds a runtime path to
  `auth_sessions`, refresh hashes or caller-set identity that the 0.8C design does not cover; or if
  the decision set is found to omit a mandatory decision.
- The verdict does **not** become "approved" by this document. Only §12, completed by the owner,
  can do that.

### 13.5 Closing statement

Phase 0.9 is a decision-review artifact. It recorded that the owner decisions were ready to be
reviewed. Since preparation, **all Class A decisions O1–O9 and O11 have been recorded (2026-11-08)**
in §14.1–§14.10. **O10 and O12 remain open.** Phase 1 is eligible for a separate explicit
authorization but remains unauthorized. G2 remains `PARTIAL`.

---

## §14 Owner responses recorded after preparation (Phase 0.9A)

**Recording rule.** A row appears here only after the owner states a response. The owner's wording
is preserved verbatim; it is not paraphrased into a stronger approval. **Current status:** O1–O9 and
O11 are recorded; O10 and O12 remain unrecorded. Recording decisions does **not** authorize Phase 1.

**Historical note.** Each record's "Effect on other decisions" and "Effect on Phase 1" rows describe
the state **on that record's date**. Later records supersede them; the current status is §12.5.

### 14.1 O1 — `APPROVE WITH CONDITIONS` (2026-11-08)

| Field | Value |
|---|---|
| Decision | O1 — separate context-proof storage and dedicated proof (`D1`/`D-Q1`/`D-Q3`) |
| Response class | **`APPROVE WITH CONDITIONS`** |
| Date recorded | 2026-11-08 |
| Recorded by | Owner (response supplied in the Phase 0.9A walkthrough) |
| Effect on O1 | Approved with the conditions below; O1 is no longer `PENDING`. |
| Effect on other decisions | **None.** O2–O12 remain `PENDING`. |
| Effect on Phase 1 | **Still blocked** pending O2–O9 and O11. No implementation was performed. |
| Effect on G2 | **Unchanged — `PARTIAL`.** |
| Overall authorization | **Still not granted.** §12.4 remains unsigned. |

**Owner's exact wording (verbatim):**

> APPROVE WITH CONDITIONS :
>
> I recommend approving this architecture, subject to one important implementation condition:
> - The context proof must be generated using a cryptographically secure random generator.
> - Its raw value must never be stored in the database or written to logs.
> - The database must verify it against the correct, active, unexpired session.
> - Revocation and expiry must invalidate the proof.
> - The refresh-token hash and session ID must never substitute for the context proof.
>
> Implement all five security conditions listed above; verify proof expiry, revocation, and session binding with negative tests before proceeding.

**Conditions, as recorded:**

| # | Condition | Where it binds |
|---|---|---|
| C-O1-1 | The context proof is generated with a cryptographically secure random generator. | O1/O3 implementation (application generation; `secrets.token_urlsafe(32)` is the named mechanism). |
| C-O1-2 | The raw value is never stored in the database or written to logs. | O1 (hash-only storage) and O7 (log/APM/parameter hygiene). |
| C-O1-3 | The database verifies the proof against the correct, active, unexpired session. | O3 (issuance) and O5/O6 (getter and fail-closed enforcement). |
| C-O1-4 | Revocation and expiry invalidate the proof. | O3 (rotation/revocation) and O5 (TTL; expired rows rejected). |
| C-O1-5 | The refresh-token hash and session id never substitute for the context proof. | O1/O3 (`D-Q3` domain separation). |

**Required verification (recorded condition, not yet executed):** negative tests for proof expiry,
proof revocation and session binding are required **before proceeding** past implementation and into
cutover/G2 evidence. They belong to the Phase 1 Slice 3 verification set (N7a–N7o and the AC/N/P
matrices). This records the requirement only; no test was run and no code was written in this phase.

**Sequencing interpretation (explicit):** "before proceeding" is recorded as a condition on Phase 1
implementation and its verification, **not** as permission to start Phase 1 now. Phase 1 remains
blocked until O2–O9 and O11 are recorded. If the owner intended a different sequencing, the owner
should correct this note in their next response.

**Consistency check.** All five conditions match the Phase 0.8C design: CSPRNG generation in the
application, hash-only storage, live-session validation in the definer getter, revocation/expiry
handling, and refusal to reuse the refresh hash or session id as the proof. No design change is
implied by the conditions.

### 14.2 O3 — `APPROVE WITH CONDITIONS` (2026-11-08)

| Field | Value |
|---|---|
| Decision | O3 — F9/F7 version-2 session contracts and bootstrap (`D3`) |
| Response class | **`APPROVE WITH CONDITIONS`** |
| Date recorded | 2026-11-08 |
| Recorded by | Owner (response supplied in the Phase 0.9A walkthrough) |
| Effect on O3 | Approved with the safeguards below; O3 is no longer `PENDING`. |
| Effect on other decisions | **None.** O2, O4–O12 remain `PENDING`. In particular, this is not an O2 approval; the owner's sequencing condition is recorded, not resolved. |
| Effect on Phase 1 | **Still blocked** pending O2, O4–O9 and O11. No implementation was performed. |
| Effect on G2 | **Unchanged — `PARTIAL`.** |
| Overall authorization | **Still not granted.** §12.4 remains unsigned. |

**Owner's exact wording (verbatim):**

> I would add these implementation safeguards:
> 1. Atomicity: Session creation and context-row creation must succeed or fail together in one database transaction.
> 2. One-time disclosure: The raw proof must not be persisted, logged, or returned through unrelated API responses.
> 3. Rotation: Refresh must invalidate the old context proof and create a new one. The old proof must no longer establish identity.
> 4. Failure cleanup: If login bootstrap fails after F9 creates a session, revoke that session; do not leave an active orphan session.
> 5. Negative tests: Test failed bootstrap cleanup, proof rotation, old-proof rejection, and transaction rollback.
>
> APPROVE WITH CONDITIONS
> Implement the five safeguards above. Verify atomic session/context creation, one-time proof disclosure, old-proof invalidation after refresh, bootstrap-failure revocation, and transaction rollback with negative tests. O2 credential approval must be settled before implementation.

**Conditions, as recorded:**

| # | Safeguard | Where it binds |
|---|---|---|
| C-O3-1 | Atomicity: session creation and context-row creation succeed or fail together in one transaction. | F9/F7 v2 implementation (single transaction). |
| C-O3-2 | One-time disclosure: the raw proof is not persisted, logged, or returned through unrelated API responses. | O3 (single echo) and O7 (no logs/traces/error bodies). |
| C-O3-3 | Rotation: refresh invalidates the old proof and issues a new one; the old proof can no longer establish identity. | F7 v2 rotation/delete-old-row behaviour; O5 getter enforcement. |
| C-O3-4 | Failure cleanup: if bootstrap fails after F9, revoke the session; no active orphan. | F8 call on bootstrap failure; login error path. |
| C-O3-5 | Negative tests: failed bootstrap cleanup, proof rotation, old-proof rejection, transaction rollback. | Phase 1 Slice 3 verification set (N7a–N7o and AC/N/P matrices). |

**Sequencing condition (recorded):** "O2 credential approval must be settled before
implementation." This is recorded as an implementation precondition on O3. It does **not** approve
O2, and it does not change the requirement that O2 itself be approved before Phase 1 starts.

**Required verification (recorded, not executed):** atomic session/context creation; one-time proof
disclosure; old-proof invalidation after refresh; bootstrap-failure revocation; transaction
rollback. These are recorded as mandatory negative tests; none was run and no code or database
action was taken in this phase.

**Consistency check.** All five safeguards match the Phase 0.8C design: F9/F7 operate in one
transaction, the raw proof is returned once, rotation deletes the old context row, failed bootstrap
revokes the session, and the verification set already includes rotation/rollback/cleanup cases. No
design change is implied.

### 14.3 O5 — `APPROVE WITH CONDITIONS` (2026-11-08)

| Field | Value |
|---|---|
| Decision | O5 — per-backend context ledger, expiry, cleanup and pooling (`D5`/`D-Q6`) |
| Response class | **`APPROVE WITH CONDITIONS`** |
| Date recorded | 2026-11-08 |
| Recorded by | Owner (response supplied in the Phase 0.9A walkthrough) |
| Effect on O5 | Approved with the safeguards below; O5 is no longer `PENDING`. |
| Effect on other decisions | **None.** O2, O4, O6–O12 remain `PENDING`. |
| Effect on Phase 1 | **Still blocked** pending O2, O4, O6–O9 and O11. No implementation was performed. |
| Effect on G2 | **Unchanged — `PARTIAL`.** |
| Overall authorization | **Still not granted.** §12.4 remains unsigned. |

**Owner's exact wording (verbatim):**

> Request isolation: Every new request must establish its own context. A previous request's identity must never be inherited.
>
> Backend binding: Validate the backend PID and backend start time, not just the PID.
>
> Nonce security: Generate a cryptographically secure, unpredictable nonce and bind it to the current request.
>
> Fail closed: Missing, expired, mismatched or invalid context must return no identity—not fall back to legacy GUC values.
>
> Cleanup: Perform explicit cleanup at request completion, with expiry and a restricted definer-only sweep as backup.
>
> Pooling verification: Confirm the actual deployment pooling mode. Session and transaction pooling must be tested; statement pooling must be rejected.
>
> Concurrency tests: Test simultaneous requests, connection reuse, rollback, stale contexts and PID-generation mismatches.
>
> APPROVE WITH CONDITIONS
> Implement all seven safeguards above. Verify request isolation, backend PID and backend_start binding, nonce validation, fail-closed behavior, cleanup, connection reuse, transaction pooling and concurrency using negative tests. Confirm the actual deployment pooling mode before release. Statement pooling is prohibited.

**Conditions, as recorded:**

| # | Safeguard | Where it binds |
|---|---|---|
| C-O5-1 | Request isolation: every request establishes its own context; no inheritance. | Setter delete-before-insert; getter validation (O5/O6). |
| C-O5-2 | Backend binding: validate PID **and** `backend_start`, not PID alone. | Ledger key and getter validation. |
| C-O5-3 | Nonce security: cryptographically secure, unpredictable nonce bound to the current request. | Setter generation and ledger row. |
| C-O5-4 | Fail closed: missing/expired/mismatched/invalid context yields no identity, never a legacy-GUC fallback. | Getter returns `NULL`; O6 error mapping. |
| C-O5-5 | Cleanup: explicit cleanup at request completion, with expiry and a restricted definer-only sweep as backup. | Request teardown, TTL, sweep ownership. |
| C-O5-6 | Pooling verification: confirm the actual deployment mode; test session and transaction pooling; reject statement pooling. | Deployment confirmation; O8 cutover prerequisites. |
| C-O5-7 | Concurrency tests: simultaneous requests, connection reuse, rollback, stale contexts, PID-generation mismatch. | Phase 1 Slice 3 negative-test set. |

**Sequencing condition (recorded):** the actual deployment pooling mode must be confirmed **before
release**. This is an O5/O8 release prerequisite; it does not authorize a release and does not mark
G2 passed.

**Required verification (recorded, not executed):** request isolation, PID and `backend_start`
binding, nonce validation, fail-closed behaviour, cleanup, connection reuse, transaction pooling and
concurrency. None was run and no code or database action was taken in this phase.

**Consistency check.** All seven safeguards match the Phase 0.8C ledger design. The only external
dependency is the deployment pooling confirmation, which the design already lists as an
infrastructure prerequisite because no PgBouncer configuration exists in the repository.

### 14.4 O2 — `APPROVE WITH CONDITIONS` + `D-Q2` `ACCEPT` (2026-11-08)

| Field | Value |
|---|---|
| Decision | O2 — remove runtime session-verifier access and move F2/F7/F8/F9 to the auth principal (`D2`/`D-Q9`), together with `D-Q2` |
| Response class | **`APPROVE WITH CONDITIONS`**; `D-Q2` scope **`ACCEPT`** |
| Date recorded | 2026-11-08 |
| Recorded by | Owner (Phase 0.9A walkthrough; one clarification asked because the pasted form showed no selected `D-Q2` option) |
| Effect on O2 | Approved with the conditions below; O2 is no longer `PENDING`. |
| Effect on `D-Q2` | The credential scope is accepted and is recorded here as the approved scope. |
| Effect on other decisions | **None.** O4, O6–O12 remain `PENDING`. |
| Effect on Phase 1 | **Still blocked** pending O4, O6–O9 and O11. No implementation was performed. |
| Effect on G2 | **Unchanged — `PARTIAL`.** N7 remains a `BLOCKER` until N7a–N7o pass. |
| Overall authorization | **Still not granted.** §12.4 remains unsigned. |

**Owner's exact wording (verbatim, consolidated from the response):**

> O2 — APPROVE WITH CONDITIONS
>
> Close the N7 account-takeover path; require dedicated auth credentials and operational safeguards.
>
> Verify grants and function ownership; ensure the auth role has no direct table grants; test availability failure, credential rotation and login/refresh/revoke behavior.
>
> Draft `D-Q2` scope: ACCEPT
>
> Dedicated auth DSN and secret, bounded connection pool, availability monitoring, rotation runbook, no table grants; worker credential deferred to Phase 3 and platform credential unchanged.

**Conditions, as recorded:**

| # | Condition | Where it binds |
|---|---|---|
| C-O2-1 | Verify grants and function ownership (definer ownership normalized; F2/F7/F8/F9 only on `clinicflow_auth`). | Slice 4 migration review and catalog check. |
| C-O2-2 | The auth role has **no direct table grants**. | Auth role grant matrix; `auth_sessions` and context-table access. |
| C-O2-3 | Test availability failure, credential rotation and login/refresh/revoke behaviour. | Phase 1 Slice 3 negative tests; auth-outage `503` path. |
| C-O2-4 | Secrets managed safely; connection pooling bounded; availability and rotation procedures exist. | Deployment prerequisites; runbooks and pool sizing. |

**`D-Q2` accepted scope:**

- `clinicflow_auth` executes **F1/F2/F7/F8/F9** only.
- Dedicated auth DSN and secret; bounded connection pool; availability monitoring; rotation runbook.
- No direct table grants; function-only surface.
- `clinicflow_worker` stays deferred to Phase 3.
- `clinicflow_platform` scope unchanged.

**Sequencing / verification (recorded, not executed):** the grant/ownership verification, the
no-table-grant check, and the availability/rotation/login-refresh-revoke tests are required before
the O2 controls are relied upon. N7 remains a `BLOCKER` until N7a–N7o pass on the cutover
configuration. No code, grant, database or test action was performed in this phase.

**Consistency check.** The accepted scope matches Phase 0.8C `D2`/§5, the Phase 0.6 auth credential,
and the owner's O3 sequencing condition that O2 be settled before implementation. It does not
approve O4, O6–O12 or any implementation step.

---

### 14.5 O11 — `APPROVE` (2026-11-08)

| Field | Value |
|---|---|
| Decision | O11 — ratify the deferral of `FORCE ROW LEVEL SECURITY` to Stage 5 (`D-Q10`, brief Q10) |
| Response class | **`APPROVE`** |
| Date recorded | 2026-11-08 |
| Recorded by | Owner (Phase 0.9A walkthrough; one clarification asked because no option was selected on the reply) |
| Effect on O11 | Approved/ratified with four prerequisites; O11 is no longer `PENDING`. |
| Effect on other decisions | **None.** O4, O6–O10 and O12 remain `PENDING`. |
| Effect on Phase 1 | **Still blocked** pending O4 and O6–O9. No implementation was performed. |
| Effect on G2 | **Unchanged — `PARTIAL`.** The Stage 5 prerequisites are not G2 evidence and none was executed. |
| Overall authorization | **Still not granted.** §12.4 remains unsigned. |

**Owner's exact wording (verbatim):**

> I recommend accepting the four stated prerequisites without adding more:
> 1. All Phase 1 tests pass.
> 2. The definer ownership matrix is stable.
> 3. The migration/seeding role is documented.
> 4. A disposable-database round-trip proves maintenance still works.
>
> Your decision: Do you approve O11 with these prerequisites?
> - APPROVE
> - APPROVE WITH CONDITIONS
> - REJECT
> - NEEDS CLARIFICATION

**Class clarification (recorded):** no option was marked in the reply, so one clarification was
asked. The owner confirmed: **O11 = `APPROVE`** — ratify the Stage 5 deferral with exactly the four
stated prerequisites and no additional conditions.

**Prerequisites, as recorded:**

| # | Prerequisite | Where it binds |
|---|---|---|
| P-O11-1 | All Phase 1 tests pass. | Phase 1 exit criteria before any Stage 5 work. |
| P-O11-2 | The definer ownership matrix is stable. | Owner/definer role matrix; Stage 5 design input. |
| P-O11-3 | The migration/seeding role is documented. | Stage 5 prerequisite; migration/seeding runbook. |
| P-O11-4 | A disposable-database round-trip proves maintenance still works. | Stage 5 implementation test; not run in Phase 1. |

**Scope confirmation.** This ratifies the deferral only. Phase 1 does not enable `FORCE ROW LEVEL
SECURITY`; table owners and the definer can still bypass policies (`R13`) until Stage 5. The four
prerequisites are release/Stage 5 conditions, not completed checks, and **none was executed** in
this phase. No code, migration, database or test action was performed.

**Consistency check.** This converts the earlier "decided: defer" status (`D-Q10`) into an explicit
owner ratification, resolving **C4**. It does not change the Phase 1 identity design, does not
authorize Phase 1, and adds no new prerequisite beyond the four stated.

---

### 14.6 O4 — `APPROVE AS Q5 AMENDMENT` + `D-Q5` `ACCEPT` (2026-11-08)

| Field | Value |
|---|---|
| Decision | O4 — narrow anonymous public context (`D4`), recorded as an explicit amendment to brief Q5, together with `D-Q5` |
| Response class | **`APPROVE AS Q5 AMENDMENT`**; `D-Q5` **`ACCEPT`** |
| Date recorded | 2026-11-08 |
| Recorded by | Owner (consolidated Phase 0.9A decision review) |
| Effect on O4 | Approved with four mandatory conditions; O4 is no longer `PENDING`. |
| Effect on `D-Q5` | The draft public-route policy and public field list are accepted and are now a recorded decision. |
| Effect on other decisions | **None.** O10 and O12 remain `PENDING`. |
| Effect on Phase 1 | **All Class A decisions are now recorded**, but Phase 1 remains **unauthorized** pending a separate explicit authorization. |
| Effect on G2 | **Unchanged — `PARTIAL`.** The public field list is a design decision, not `G2-15` or route evidence. |
| Overall authorization | **Still not granted.** §12.4 remains unsigned. |

**Owner's exact wording (verbatim):**

> I approve the narrow anonymous public context and explicitly accept the amendment to brief Q5.
>
> I accept the proposed D-Q5 public field list without additional fields or expansions.
>
> The booking response must exclude `patient`, `invoice` and `queue`.
>
> Additional mandatory condition:
>
> 1. `begin_public_context(clinic_id)` must remain read-only and must never provide access to user/staff/membership, patient, appointment, invoice, payment, queue, audit, authentication-session or context-ledger tables.
> 2. Public booking must use a separate narrowly scoped and authorized booking operation. It must not inherit general write access from the anonymous public context.
> 3. The booking operation must return only the approved confirmation fields and explicitly permitted doctor/service/branch mini-objects.
> 4. Tenant identity must come from trusted server-side clinic resolution, never caller-set identity GUCs.
>
> Record O4 as APPROVE AS Q5 AMENDMENT and D-Q5 as ACCEPT, with these conditions.

**Conditions, as recorded:**

| # | Condition | Where it binds |
|---|---|---|
| C-O4-1 | `begin_public_context(clinic_id)` is **read-only** and never reaches user/staff/membership, patient, appointment, invoice, payment, queue, audit, auth-session or context-ledger tables. | Public context grant/policy design; negative route/table tests. |
| C-O4-2 | Public booking uses a **separate narrowly scoped and authorized booking operation**; it does not inherit general write access from the public context. | Booking function/role design; write-path review. |
| C-O4-3 | The booking operation returns **only approved confirmation fields** plus explicitly permitted doctor/service/branch mini-objects. | Public booking response contract; field-list test. |
| C-O4-4 | Tenant identity comes from **trusted server-side clinic resolution**, never caller-set identity GUCs. | Resolver/context order; negative forgery test. |

**`D-Q5` accepted public field list:**

| Public page | Approved fields only |
|---|---|
| Directory (`GET /public/clinics`) | `id`, `name`, `slug`, `timezone`, `currency`, `phone`, `address`, `about`, `brand_color`, `opening_hours`, `doctors_count`, `services_count` |
| Clinic profile (`GET /public/clinics/{slug}`) | Clinic: `id`, `name`, `slug`, `timezone`, `currency`, `phone`, `email`, `address`, `about`, `brand_color`, `opening_hours`. Branches: `id`, `name`, `address`, `phone`, `timezone`, `is_active`. Services: `id`, `name`, `description`, `duration_minutes`, `price_minor`, `currency`, `is_active`. Doctors: `id`, `display_name`, `specialty`, `qualifications`, `bio`, `is_active`, `service_ids` |
| Availability (`GET /public/clinics/{slug}/availability`) | `timezone`, `currency`, `days`; slot fields `start_at`, `end_at`, `local_label`, `doctor_id`, `service_id`, `branch_id` |
| Booking (`POST /public/clinics/{slug}/book`) | Request: `patient_name`, `phone`, `email`, `doctor_id`, `service_id`, `start_at`, `idempotency_key`. Response: `id`, `reference`, `start_at`, `end_at`, `status`, `fee_minor`, `currency`, `timezone`, doctor/service/branch mini-objects. **Excluded: `patient`, `invoice`, `queue`** |

No additional fields were accepted. The list in this table is the recorded contract; additions
require a later owner decision.

**Q5 amendment (explicit).** Brief Q5 said "definer projections only; no anonymous tenant
context." O4 records a narrow, explicit amendment: anonymous routes may establish an active-clinic
`public` context (no user identity, no session, no user-scoped tables) so public child rows can be
read without a caller-set clinic GUC, while public projections remain definer-only and the contract
for the public shape. The full public projection rewrite remains deferred to Phase 3 under O9.

**Scope confirmation.** This approves the design only. No context function, route, grant, response
model or test was created or changed.

---

### 14.7 O6 — `APPROVE` (2026-11-08)

| Field | Value |
|---|---|
| Decision | O6 — fail-closed proof enforcement and error mapping (`D6`) |
| Response class | **`APPROVE`** |
| Date recorded | 2026-11-08 |
| Recorded by | Owner (consolidated Phase 0.9A decision review) |
| Effect on O6 | Approved; O6 is no longer `PENDING`. |
| Effect on other decisions | **None.** O10 and O12 remain `PENDING`. |
| Effect on Phase 1 | All Class A decisions recorded; Phase 1 remains **unauthorized** pending separate authorization. |
| Effect on G2 | **Unchanged — `PARTIAL`.** Enforcement evidence is still `NOT RUN`. |
| Overall authorization | **Still not granted.** §12.4 remains unsigned. |

**Owner's exact wording (verbatim):**

> Approve strict fail-closed enforcement:
>
> - Every authenticated request requires a valid `ver=2` token containing `sid` and `ctx`.
> - Missing or invalid proof: HTTP 401.
> - Role denial: HTTP 403.
> - Authentication or context-ledger unavailability: HTTP 503.
> - No `ver=1` grace window.
> - No fallback to caller-set identity, GUC identity, cached identity or runtime credentials.

**Recorded enforcement matrix:**

| Condition | Result |
|---|---|
| Valid `ver=2` token with `sid` and `ctx` | Proceed under the bound identity |
| Missing proof, invalid proof, missing `ver=2`/`sid`/`ctx` | **`401`** |
| Role denial | **`403`** |
| Auth or context-ledger unavailable | **`503`** |
| `ver=1` token | Rejected — **no grace window** |
| Fallback to caller-set identity, GUC identity, cached identity or runtime credential | **Prohibited** |

**Scope confirmation.** No middleware, dependency, error handler or test was changed. Evidence for
the mapping remains `NOT RUN`.

---

### 14.8 O7 — `APPROVE` (2026-11-08)

| Field | Value |
|---|---|
| Decision | O7 — proof and secret hygiene in logs, traces and error surfaces (`D7`) |
| Response class | **`APPROVE`** |
| Date recorded | 2026-11-08 |
| Recorded by | Owner (consolidated Phase 0.9A decision review) |
| Effect on O7 | Approved; O7 is no longer `PENDING`. |
| Effect on other decisions | **None.** O10 and O12 remain `PENDING`. |
| Effect on Phase 1 | All Class A decisions recorded; Phase 1 remains **unauthorized** pending separate authorization. |
| Effect on G2 | **Unchanged — `PARTIAL`.** `G2-15` evidence is still `NOT RUN`. |
| Overall authorization | **Still not granted.** §12.4 remains unsigned. |

**Owner's exact wording (verbatim):**

> Approve all proposed logging and secret-hygiene protections.
>
> No access tokens, refresh tokens, cookies, context proofs, proof hashes, refresh hashes, passwords, password hashes, session identifiers, context identifiers, nonces, signing secrets, API keys, DSNs, connection strings or patient personal data may appear in logs, traces, SQL parameters, stack traces or error responses.
>
> Require `hide_parameters=True` on every relevant SQLAlchemy engine, sanitized exception logging, APM/PostgreSQL logging protections, log-capture tests and the G2-15 evidence.
>
> No verbose/debug mode may expose raw proofs or secrets.

**Recorded protections:** `hide_parameters=True` on every relevant SQLAlchemy engine; sanitized
exception logging (correlation id, method, route template, status and static code only); APM and
PostgreSQL logging configured not to capture bodies, headers, cookies or bind values; log-capture
tests and the `G2-15` evidence; no verbose/debug mode that exposes raw proofs or secrets.

**Recorded sensitive values (never in logs, traces, SQL parameters, stack traces or error
responses):** access tokens; refresh tokens; cookies; context proofs; proof hashes; refresh hashes;
passwords; password hashes; session identifiers; context identifiers; nonces; signing secrets; API
keys; DSNs; connection strings; patient personal data.

**Scope confirmation.** No logging, APM, database parameter or engine configuration was changed.
All evidence remains `NOT RUN`.

---

### 14.9 O9 — `APPROVE` (2026-11-08)

| Field | Value |
|---|---|
| Decision | O9 — Phase 1 scope and deferral of role-aware policies (Q4) and the public projection rewrite (Q5) (`D9`) |
| Response class | **`APPROVE`** |
| Date recorded | 2026-11-08 |
| Recorded by | Owner (consolidated Phase 0.9A decision review) |
| Effect on O9 | Approved; O9 is no longer `PENDING`. |
| Effect on other decisions | **None.** O10 and O12 remain `PENDING`. |
| Effect on Phase 1 | Phase 1 scope is now fixed; **authorization is still a separate step and is not granted.** |
| Effect on G2 | **Unchanged — `PARTIAL`.** Deferral is not evidence. |
| Overall authorization | **Still not granted.** §12.4 remains unsigned. |

**Owner's exact wording (verbatim):**

> Approve the proposed Phase 1 scope:
>
> - Phase 1: identity/context cutover, O1–O8 and O11.
> - Phase 2: role-aware database policies (Q4), patient self-predicate and related policy work.
> - Phase 3: full public projection rewrite (Q5).
> - Patient-isolation residual handled under O10.
> - Stage 5: FORCE ROW LEVEL SECURITY implementation.
>
> No additional Phase 1 scope expansion.

**Recorded scope:**

| Gate | Included work |
|---|---|
| Phase 1 | Identity/context cutover: O1, O2, O3, O4, O5, O6, O7 and O8, plus the O11 ratification |
| Phase 2 | Role-aware database policies (Q4), patient self-predicate and related policy work |
| Phase 3 | Full public projection rewrite (Q5) |
| O10 | Patient-isolation residual decision (still `PENDING`) |
| Stage 5 | `FORCE ROW LEVEL SECURITY` implementation |

**Scope confirmation.** No Phase 1 scope expansion is permitted. No code, migration, database or
test action was taken.

---

### 14.10 O8 — `APPROVE + REVOKE ALL` (2026-11-08)

| Field | Value |
|---|---|
| Decision | O8 — maintenance-window cutover and legacy-session handling (`D8`/`D-Q7`) |
| Response class | **`APPROVE + REVOKE ALL`** |
| Date recorded | 2026-11-08 |
| Recorded by | Owner (consolidated Phase 0.9A decision review) |
| Effect on O8 | Approved; the cutover choice is **REVOKE ALL** (not ROTATE). O8 is no longer `PENDING`. |
| Effect on other decisions | **None.** O10 and O12 remain `PENDING`. |
| Effect on Phase 1 | All Class A decisions recorded; Phase 1 remains **unauthorized** pending separate authorization. |
| Effect on G2 | **Unchanged — `PARTIAL`.** Cutover and rollback evidence are `NOT RUN`. |
| Overall authorization | **Still not granted.** §12.4 remains unsigned. |

**Owner's exact wording (verbatim):**

> Approve the maintenance-window cutover using REVOKE ALL for legacy refresh sessions.
>
> - Invalidate every legacy refresh session.
> - Require all users to authenticate again.
> - Strict `ver=2` enforcement immediately after cutover.
> - Reject all proof-less access tokens.
> - No mixed application versions or dual-accept window.
> - Target outage ≤30 minutes; hard stop 60 minutes.
> - Backup/PITR marker, smoke suite and 60-minute post-cutover monitoring.
> - Test rollback before cutover.
> - Rollback must never restore proof-less token acceptance.

**Cutover choice, as recorded:**

| Option | Decision |
|---|---|
| **ROTATE** legacy refresh sessions once | **Not chosen** |
| **REVOKE ALL** legacy refresh sessions | **Chosen** — every legacy refresh session invalidated; all users re-authenticate |

**Recorded cutover requirements:** maintenance window; strict `ver=2` immediately after cutover;
immediate rejection of proof-less access tokens; no mixed versions and no dual-accept window;
target outage ≤ 30 minutes and hard stop 60 minutes; backup/PITR marker; smoke suite; 60-minute
post-cutover monitoring; rollback tested before cutover; rollback never restores proof-less token
acceptance.

**Scope confirmation.** No deployment, configuration, session, database or test action was
performed.

---

## Appendix A — Decision source crosswalk

| O | 0.8C §12 row | D rows (0.8C §8) | D-Q rows (0.8C §9) | 0.8B §16 | Brief |
|---|---|---|---|---|---|
| O1 | `O1` | D1 | D-Q1, D-Q3 | D-Q1, D-Q3, D1 | Q1, Q3 |
| O2 | `O2` | D2 | D-Q9 (and implicit D-Q2) | D-Q9, D2 | Q2, Q9 |
| O3 | `O3` | D3 | — | D3 | Q3 |
| O4 | `O4` | D4 | implicit D-Q5 | D4 | Q5 |
| O5 | `O5` | D5 | D-Q6 | D-Q6, D5 | Q6 |
| O6 | `O6` | D6 | — | D6 | Q7 (no-fallback) |
| O7 | `O7` | D7 | — | D7 | — |
| O8 | `O8` | D8 | D-Q7 | D-Q7, D8 | Q7 |
| O9 | `O9` | D9 | — | D9 | Q4, Q5 |
| O10 | `O10` | D10 | — | D10 | — |
| O11 | `O11` | — | D-Q10 | D-Q10 | Q10 |
| O12 | `O12` | — | D-Q8 | D-Q8 | Q8 |

## Appendix B — Glossary

| Term | Plain meaning |
|---|---|
| **Access token** | Short-lived signed badge presented on each request. |
| **Refresh token** | Longer-lived coupon used to obtain a new access token; stored as a hash. |
| **Context proof (`ctx`)** | Dedicated secret that binds an access token to a live session; stored only as a hash. |
| **GUC** | PostgreSQL session setting (here, `app.current_user_id`/`app.current_clinic_id`). A caller-set GUC is the root cause of N7. |
| **RLS** | Row-Level Security: database policies that filter rows by the current context. |
| **`SECURITY DEFINER`** | A function that runs with its owner's privileges, not the caller's. |
| **Definer** | The role that owns the identity/context functions; a trusted component. |
| **Runtime / `clinicflow_app`** | The credential used for clinic-facing tenant requests. |
| **Auth / `clinicflow_auth`** | The credential used only for login/refresh/logout/session functions. |
| **Platform / `clinicflow_platform`** | The credential used for platform administration. |
| **Ledger (`request_context`)** | Per-backend row that records which identity/context the current request established. |
| **Backend PID / `backend_start`** | Process id of the database backend and its start time; used to detect PID reuse. |
| **Transaction pooling** | A pool mode where each transaction may use a different backend; context is re-bound per transaction. |
| **Statement pooling** | A pool mode where individual statements may use different backends; incompatible with the ledger and prohibited. |
| **N7** | The account-takeover path through forged identity GUC + runtime `auth_sessions` read + F7 execution. |
| **G2** | The security gate that remains `PARTIAL` until the full evidence set passes. |



