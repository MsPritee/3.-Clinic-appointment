# SR-02 Phase 0, Slice 0.9A — Owner Decision Walkthrough (Review Aid)

**Status:** **REVIEW AID — ALL CLASS A DECISIONS O1–O9 AND O11 RECORDED (2026-11-08); O10 AND O12 PENDING; NO OVERALL APPROVAL.**
**Date:** 2026-11-04 (guide prepared); all Class A decisions recorded 2026-11-08.
**Type:** Documentation review aid. **No implementation.**
**Gate:** G2 remains **`PARTIAL`**.
**Phase 1:** **ELIGIBLE FOR A SEPARATE EXPLICIT AUTHORIZATION, BUT STILL UNAUTHORIZED.**
**Predecessors:** `SR02_PHASE0_SLICE_0_09.md` (decision-review record),
`SR02_PHASE0_SLICE_0_08C.md` (authoritative design), 0.8B/0.8A and the implementation
decision brief.
**Formal register:** `SR02_PHASE0_SLICE_0_09.md`; **O1–O9 and O11** are recorded there
(§14.1–§14.10), and both `D-Q2` and `D-Q5` are accepted. `SR02_PHASE0_SLICE_0_08C.md` and
`STAGE4_SECURITY_REMEDIATION.md` are unchanged except for the tracker's factual status note.

> **Read this first.** This document exists so the owner can decide, one decision at a time,
> without being asked to bless a whole architecture in one sitting. A decision is recorded only
> in the owner's own words. A recommendation in this guide is not an approval, and recording one
> decision does not authorize Phase 1.
>
> **Safety record.** No application code, SQL, migration, schema, role, grant, policy, function,
> credential or environment file was changed. No database was contacted. No test, migration or
> deployment was run. Nothing was committed or pushed.

---

## §1 Purpose, scope and method

### 1.1 Purpose

Phase 0.9 produced a complete decision register but deliberately recorded no owner responses.
Phase 0.9A:

1. resolves the nine review questions (C1–C9) that the owner should settle **before** signing;
2. drafted the two previously missing programme decisions (`D-Q2`, `D-Q5`); both were accepted by
   the owner on 2026-11-08 and are now recorded register rows;
3. presents O1–O12 in dependency order, in plain language, with one exact question each;
4. defines how responses are captured verbatim, one decision at a time.

### 1.2 What this guide does not do

- It does not approve, reject, defer or reinterpret any decision.
- It does not change the mandatory set: **O1–O9 and O11 before Phase 1; O10 and O12 before G2.**
- It does not resolve C1–C9 by silently picking an option. Each C item states a recommendation
  **and** whether the owner must decide it or whether a documentation clarification is enough.
- It does not start Phase 1, touch a database, run a test, or change G2.

### 1.3 Interaction rules

| Rule | Detail |
|---|---|
| One at a time | Decisions are presented individually, in the order in §5.1. The owner answers one before the next is presented. |
| No inferred consent | Silence, "sounds fine", or a question is **not** an approval. The owner must state `APPROVE`, `APPROVE WITH CONDITIONS`, `REJECT` or `DEFER`. |
| Verbatim record | The owner's own wording and the date are preserved. The guide does not paraphrase an approval into stronger language. |
| Ambiguity | If a response could mean two things, **one** clarification question is asked before anything is recorded. |
| Deferral limits | Only O10 and O12 may be deferred (to G2) and O11's *implementation* to Stage 5 (its approval is still Class A). No other Class A decision may be deferred past Phase 1. |
| Register update | The formal register is updated **only after** the owner responds to the relevant decision, and only with the owner's actual wording. |

---

## §2 Resolution of the C1–C9 review questions

Each item below follows the same shape: the issue in plain language, the conflicting wording,
the consequence, a recommended resolution, and whether the owner must decide it or a
documentation clarification suffices.

### C1 — Public anonymous context versus brief Q5

**Plain language.** The implementation brief said public pages must not use a tenant context at
all. The Phase 1 design introduces a narrow "public" context so public pages can read a clinic's
branches, services and doctors. That is a real change of policy, but it was not labelled as one.

**Conflicting wording.**
- Brief Q5 (line 37): *"Definer projections only; no anonymous tenant context."*
- Brief Q5 detail (lines 171–173): *"Keep and extend the definer projections. Do not set tenant
  context for anonymous reads. Move the remaining public child data … behind projection
  functions or column-limited views."*
- 0.8C `D4`/`O4`: *"`begin_public_context` for anonymous public routes; no anonymous user
  identity; public projections remain definer-only."* Context row has `context_kind='public'`,
  `user_id NULL`, resolved active clinic id.
- 0.8B line 36 recorded the then-current anonymous path as a defect: it *"still set a
  caller-settable clinic GUC"*.

**Consequence.** There are only three coherent positions:
1. **Approve O4 as a narrow amendment to Q5** — public pages get an active-clinic-only context
   with no user identity; the broad projection rewrite stays in Phase 3.
2. **Keep Q5 absolute** — public pages must not use any tenant context, so the branch/service/
   doctor reads need projections **now** (Phase 3 work pulled into Phase 1), or they break.
3. **Do nothing** — the anonymous path keeps the caller-set clinic GUC, which is the same
   forgery class as the identity-GUC defect. This is not a safe default.

**Recommended resolution.** Approve O4 **explicitly as a narrow amendment to Q5**, with these
limits written into the approval: active clinics only; `context_kind='public'`; `user_id NULL`;
no session; no user-scoped tables; public field list reviewed; projections remain the contract
for the clinic profile and any non-public column must not be reachable.

**Owner approval required?** **Yes — policy amendment.** If the owner refuses the amendment,
the Phase 0.9 verdict changes to `NEEDS ADDITIONAL DESIGN CLARIFICATION` and `O4` is rejected.
This cannot be settled by documentation alone.

### C2 — Auth credential scope (`D-Q2`) was assumed, not recorded

**Plain language.** O2 moves the login/refresh/session functions to a separate database login.
That login was approved earlier only for a much smaller job (password verification). The decision
to widen it to session creation/rotation/revocation is real, but Phase 0.8C cites `D-Q2` without
ever defining it.

**Conflicting wording.**
- 0.8C `D2` dependencies: *"D-Q2, D-Q9, auth credential"*.
- 0.8C §9 register: contains `D-Q1`, `D-Q3`, `D-Q6`–`D-Q10`; **no `D-Q2` row**.
- Brief Q2 (lines 88–90): `clinicflow_auth` was recommended *"Phase 0, but minimal scope:
  `EXECUTE` on F1 only"*; worker *"Not now — Phase 3"*.
- 0.8C `O2`/`D2`: move `F2` (login record), `F7` (rotate), `F8` (revoke), `F9` (create) to
  `clinicflow_auth` **in addition to F1**.

**Consequence.** The owner is being asked to rely on an auth credential whose scope, DSN, secret,
pool sizing and availability model are not restated in the decision record. Widening a
credential without a recorded approval is a governance defect even when the technical direction
is right. It also makes login/refresh/logout dependent on a credential whose outage behaviour
must be defined (`503`, never a runtime fallback).

**Recommended resolution.** Add a real `D-Q2` row (recorded in §3.1) that records the widened scope
`F1/F2/F7/F8/F9`, one auth DSN/secret, deliberate pool sizing, availability monitoring, rotation
runbook, and the worker credential deferred to Phase 3. The owner approves that row together with
O2.

**Owner approval required?** **Yes — credentials and deployment.** A documentation note alone
would leave the widened credential unapproved.

### C3 — Public-route programme decision (`D-Q5`) was referenced, not recorded

**Plain language.** 0.8C says the public-context decision depends on "D-Q5 deferral", but there
is no D-Q5 entry anywhere in 0.8C's register. The only real Q5 text is in the earlier brief. This
is the same traceability defect as C2, on the product side.

**Conflicting wording.**
- 0.8C `D4` dependencies: *"D1, D-Q5 deferral"*.
- 0.8C §9 register: no `D-Q5` row.
- Brief Q5: defines the public-route question (projections vs. public role/context) and requires
  the **product owner to confirm the public field list**.

**Consequence.** Without a recorded D-Q5, O4 and O9 float: the owner may believe they approved a
"deferral" when in fact they approved a new public context. The public field list — a product
decision — is also unowned.

**Recommended resolution.** Add a real `D-Q5` row (recorded in §3.2) that separates the two halves:
(a) approve the narrow public context as the Phase 1 mechanism (linked to C1);
(b) defer the full public projection rewrite to Phase 3, with the owner confirming the public
field list per page.

**Owner approval required?** **Yes — product decision** (public fields) plus the C1 policy choice.

### C4 — Is Q10 "already decided" or still an approval item?

**Plain language.** One record says FORCE RLS is decided (defer); a later record lists it as an
open approval. The owner needs to know whether O11 is a fresh choice or a ratification.

**Conflicting wording.**
- 0.8A §12: *"Decision: defer. Do not enable `FORCE ROW LEVEL SECURITY` in Phase 1."*
- 0.8B §12 repeats the deferral, but 0.8B §16 lists `D-Q10` as an owner approval row.
- 0.8C `O11`/`D-Q10`: *"Owner approval — Yes"*, *"Blocks: Phase 1 (approval)"*.
- 0.8B uses "Slice 5"; 0.8C uses "Stage 5".

**Consequence.** An owner could reasonably conclude "already decided, skip it", leaving a
mandatory Class A row unsigned. Or conclude FORCE RLS implementation is required in Phase 1.

**Recommended resolution.** Record O11 as a **ratification** of the earlier deferral (the
recommended reading), and standardise on **Stage 5** as the implementation stage. The owner may
instead reopen the question; if reopened, it becomes a new design cycle, not a Phase 1 task.

**Owner approval required?** **Yes — but only as ratification** (unless the owner reopens it).

### C5 — Gate labels: "before Phase 1" versus "blocks G2"

**Plain language.** The O table says some decisions block G2; the same document's rule says
they block Phase 1. Read carelessly, an owner could approve Phase 1 while leaving O2 or O7 open.

**Conflicting wording.**
- 0.8C §8 `D2` and `D7` "Blocks" column: **G2**.
- 0.8C §12.1: *"O1–O9 and O11 are prerequisites for Phase 1"*; *"O10 and O12 may be recorded in
  parallel but must be closed before G2."*
- Phase 0.9 §3.1 adopted the §12.1 rule as authoritative.

**Consequence.** Starting Phase 1 without O2 leaves the N7 account-takeover path in place while
new identity code is being built. Starting without O7 allows proof leakage in logs during the
very slice that introduces the proof.

**Recommended resolution.** Confirm in the authorization record: **all Class A decisions are
approved before Phase 1**; G2 is where their *evidence* (N7 tests, log tests) closes. This is a
documentation clarification of the source's own rule, not a new decision.

**Owner approval required?** **No — clarification only**, but the owner should explicitly confirm
the reading when signing, so the register cannot be misread later.

### C6 — `app.context_nonce` GUC in 0.8B versus ledger nonce in 0.8C

**Plain language.** 0.8B proposed putting a nonce in a new database session setting. 0.8C stores
it in the context table instead. If the old idea is implemented, we reintroduce a caller-settable
surface that the design is trying to eliminate.

**Conflicting wording.**
- 0.8B §10: proposes a new `app.context_nonce` GUC.
- 0.8C §3.4/§3.5: nonce is a column in `app_private.request_context`; **no new GUC**.
- O12: *"remove GUC reads/writes"*.

**Consequence.** A literal reading of O12 plus 0.8B could produce "add a nonce GUC", which is
exactly the wrong outcome.

**Recommended resolution.** Record that **0.8C is authoritative**: the nonce lives only in
`app_private.request_context`; no new identity-bearing GUC is created. Add this as a written
condition on O12.

**Owner approval required?** **No — documentation clarification.** Implementation review must
enforce it.

### C7 — Getter implementation: new function names versus in-place replacement

**Plain language.** 0.8B said "new getters under new names"; 0.8C says replace the bodies of the
existing `app.current_*` functions. Both keep policy text working, but they produce different
migrations and rollback plans.

**Conflicting wording.**
- 0.8B §14.1 (Slice 1): *"new trusted getters under new names"*; C3 suggests "re-point canonical
  getters".
- 0.8C §3.5/§10: replace existing `app.current_user_id()` / `app.current_clinic_id()` bodies,
  keeping names and signatures.

**Consequence.** The migration/rollback plan and test expectations differ. The in-place approach
preserves all existing policy text; a rename without a full policy rewrite would break policies.

**Recommended resolution.** Confirm **0.8C in-place replacement** as authoritative, and require
the Slice 1/4 migration review to cite that plan.

**Owner approval required?** **No — implementation clarification.** No security policy change.

### C8 — Platform grants: F11–F15 versus F12–F15

**Plain language.** Two records give the platform credential different function lists. A grant
matrix built from the wrong record either breaks platform administration or leaves a function
on the wrong credential.

**Conflicting wording.**
- 0.8B §13: platform gets **F11–F15**.
- 0.8C §5.2–§5.3: platform gets **F12–F15**; **F11 stays on runtime/app**.

**Consequence.** If platform code actually calls F11, the 0.8C matrix causes an outage; if it
does not, granting F11 to platform is unnecessary privilege. Either way the cutover migration
must not guess.

**Recommended resolution.** Reconcile at Slice 4 by reading the calling code and the catalog:
grant exactly what platform calls, no more. Treat 0.8C as the default; any deviation needs a
written note in the migration review.

**Owner approval required?** **No — implementation clarification.** It is a grant detail, not an
architecture choice. A credential-boundary change would require owner approval; this is not one.

### C9 — Policy count: 29 versus 30

**Plain language.** The tracker says 29 row-level-security policies; the architecture says 30.
Nobody can prove the number until the database catalog is read.

**Conflicting wording.**
- `STAGE4_SECURITY_REMEDIATION.md` status rows: "29 policies".
- `SR02_TRUSTED_IDENTITY_ARCHITECTURE.md` lines 34, 217, 263: "30 policies".
- 0.8C records the count as `NEEDS CLARIFICATION`.

**Consequence.** G2 cannot assert a before/after policy count, and a missing policy could be
mistaken for a clean result. It is an evidence gap, not a demonstrated exploit.

**Recommended resolution.** Make no count claim now; at G2 read `pg_policies` and record the
actual list, then reconcile the discrepancy. This is exactly what the 0.8C G2 evidence item
already requires.

**Owner approval required?** **No — G2 evidence item.**

### 2.1 Summary table

| Item | Type | Owner decision? | Effect on Phase 1 |
|---|---|---|---|
| C1 Q5 vs public context | Policy amendment | **Yes** | O4 must be approved as an amendment, or Phase 1 public routes pause |
| C2 Missing `D-Q2` | Missing decision wording | **Yes** (credentials) | O2 depends on it |
| C3 Missing `D-Q5` | Missing decision wording | **Yes** (product fields) | O4/O9 depend on it |
| C4 Q10 status | Status conflict | **Yes** (ratification) | O11 must be recorded |
| C5 Gate labels | Documentation | Confirm reading | No schedule change |
| C6 `context_nonce` GUC | Documentation | No | Implementation condition |
| C7 Getter names | Documentation | No | Migration condition |
| C8 F11–F15 grants | Implementation detail | No | Migration review item |
| C9 Policy count | G2 evidence | No | G2 only |

---

## §3 Register rows for the previously missing decisions

> **STATUS (2026-11-08).** Both `D-Q2` and `D-Q5` have been **accepted by the owner** and are
> recorded in `SR02_PHASE0_SLICE_0_09.md` (`D-Q2` in §14.4 with O2; `D-Q5` in §14.6 with O4).
> Neither row is a draft any more. The draft text below is retained for traceability only.

### 3.1 `D-Q2` — Authentication credential scope (accepted 2026-11-08)

| Field | Recorded content |
|---|---|
| **ID** | `D-Q2` (accepted) |
| **Question** | What is the approved scope of the `clinicflow_auth` credential for Phase 1? |
| **Proposed decision** | Approve `clinicflow_auth` as the **sole** executor of `F1` (password verification), `F2` (login record), `F7` (rotate session), `F8` (revoke session) and `F9` (create session). One dedicated DSN/secret; deliberate pool size; availability monitoring; rotation runbook; no table grants. `clinicflow_worker` remains deferred to Phase 3; platform scope is unchanged. |
| **Why it is needed** | Brief Q2 approved the auth role for **F1 only** in Phase 0. Phase 0.8C `D2` moves four more functions to it, which is a scope expansion with credential/deployment consequences. |
| **Alternatives** | (a) Keep brief Q2's F1-only scope and leave F2/F7/F8/F9 on runtime — this reopens the N7 dependency that O2 exists to close; (b) per-function credentials — more isolation, much higher operational cost; (c) a single auth function that dispatches by operation — smaller grant surface, larger single point of failure. |
| **Recommendation** | Approve the widened scope with the operational conditions. |
| **Security impact** | Makes the auth credential the highest-value secret; compromise permits login/refresh/revoke for arbitrary users. In exchange, the runtime credential loses the ability to rotate a victim's session. |
| **Operational impact** | Separate DSN/secret/pool; auth outage returns `503`; login/refresh/logout depend on this credential; rotation/alerting required. |
| **Dependencies** | O2, O1, O3. |
| **Status** | **ACCEPTED 2026-11-08 — recorded in `SR02_PHASE0_SLICE_0_09.md` §14.4 with O2.** |

### 3.2 `D-Q5` — Public-route identity policy (accepted 2026-11-08)

| Field | Recorded content |
|---|---|
| **ID** | `D-Q5` (accepted) |
| **Question** | Should public anonymous pages use a narrow clinic-only context, or must they remain "definer projections only"? |
| **Proposed decision** | Approve `begin_public_context(clinic_id)` for anonymous public routes: active clinics only, `context_kind='public'`, `user_id NULL`, no session, no user-scoped tables. Defer the full public projection rewrite to Phase 3. The owner confirms the public field list per page (clinic profile, directory, booking). |
| **Why it is needed** | It is the only way to remove the caller-set clinic GUC from anonymous routes in Phase 1 without pulling the Phase 3 projection rewrite forward. It is a deliberate, narrow amendment to brief Q5. |
| **Alternatives** | (a) Q5 absolute: rewrite branches/services/doctors/settings projections in Phase 1, or public pages break; (b) keep the caller-set clinic GUC (status quo — a forgery surface); (c) a separate unprivileged read model (larger change). |
| **Recommendation** | Approve the narrow context as a labelled amendment, with the public field list confirmed. |
| **Security impact** | Removes a caller-settable tenant scope from anonymous paths. Residual: the public context still reads the resolved clinic's public child rows, so the field list and query shape must stay constrained. |
| **Operational impact** | Public bootstrap changes; active-clinic validation per request; rate limiting remains an application concern. |
| **Dependencies** | O1, O5, O9, C1. |
| **Status** | **ACCEPTED 2026-11-08 — recorded in `SR02_PHASE0_SLICE_0_09.md` §14.6 with O4.** |

---

## §4 Walkthrough order and rationale

The owner answers in dependency order, not numerical order, so each answer is informed by the
one it depends on. If the owner prefers a different order, the guide follows the owner.

| Order | Decision | Why here |
|---|---|---|
| 1 | **O1** | Storage anchor; everything else depends on it. |
| 2 | **O3** | The only path that writes a context row; O1 alone is inert. |
| 3 | **O5** | Per-request binding; required by O2/O6/O8. |
| 4 | **O2** | Revoke + auth move; depends on O1/O3 and the accepted `D-Q2`. |
| 5 | **O11** | Independent ratification; settles the FORCE RLS question early. |
| 6 | **O6** | Enforcement; depends on O3/O5. |
| 7 | **O7** | Proof hygiene; conditions how O5/O8 are operated. |
| 8 | **O8** | Cutover; depends on O5/O6/O7. |
| 9 | **O9** | Scope; decides what stays out of Phase 1. |
| 10 | **O4** | Public exception; coherent only after O9; tied to C1/`D-Q5`. |
| 11 | **O10** | Patient residual; depends on O9; G2 condition. |
| 12 | **O12** | Delegated acknowledgment; depends on O1/O5; G2 condition. |

O10 and O12 are the only decisions that may be deferred to G2. O11's *implementation* may be
deferred to Stage 5, but its approval is still Class A.

---

## §5 Owner walkthrough — O1–O12

Each entry is self-contained and ends with the exact question the owner must answer. No entry is
approved.

### 5.1 O1 — Separate context-proof storage and a dedicated proof

- **What it means.** Give each login session its own random secret ("context proof") that is
  stored only as a one-way hash in its own table, instead of reusing the refresh-token hash or
  putting the proof on the session row.
- **Why ClinicFlow needs it.** It is the anchor that lets the database verify "this request really
  belongs to this live session" without trusting a value the application can set.
- **Recommended option.** Separate `app_private.auth_session_context` table; 256-bit random proof
  generated by the application; database stores `sha256('ctx:' || raw)`; refresh hash is never
  reused.
- **Main alternative.** A `context_token_hash` column on `auth_sessions`, or reusing the session
  id or refresh hash.
- **Security risk if rejected.** A leaked database row could mint request identity, or one leaked
  verifier would compromise both refresh and request identity. There is no trustworthy anchor for
  the rest of the design.
- **Blocks.** Phase 1 (Class A).
- **Question.** *Do you approve creating a separate `app_private.auth_session_context` table with
  a dedicated 256-bit context proof whose domain-separated hash is stored, and never reusing the
  refresh-token hash or the session id as the proof?*

### 5.2 O3 — Version 2 session contracts

- **What it means.** Change session creation and rotation so the application supplies the raw
  proof, the database hashes and stores it, and the raw value is handed back exactly once for the
  access token. A token then carries `ver=2`, a session id and the proof.
- **Why ClinicFlow needs it.** O1's table is useless without a defined way to create, rotate and
  return the proof.
- **Recommended option.** F9/F7 v2 as described; login/refresh bootstrap completes in one
  transaction; a half-created session is revoked.
- **Main alternative.** Generate the proof inside the database and return it; reuse the refresh
  transaction; trust the session id alone.
- **Security risk if rejected.** No context row can be issued, so enforcement cannot exist; the
  weaker alternatives collapse the separation between session identifier and secret.
- **Blocks.** Phase 1 (Class A).
- **Question.** *Do you approve the F9/F7 version-2 contracts, where the application generates the
  raw proof, the database hashes and stores it, the raw value is echoed once, and a failed login
  bootstrap revokes the half-created session?*

### 5.3 O5 — Per-backend context ledger, expiry, cleanup and pooling

- **What it means.** Each database connection writes down which request identity it is currently
  serving in a private table, keyed by process id, process start time and a random nonce, with a
  15-minute expiry. Each new request overwrites it; expired rows are ignored.
- **Why ClinicFlow needs it.** Pooled connections are reused. Without a per-request record, one
  request's identity could leak into the next one on the same connection.
- **Recommended option.** `app_private.request_context` as specified; delete-before-insert;
  definer-only sweep; session or transaction pooling only; statement pooling prohibited.
- **Main alternative.** A transaction-local GUC (the current root cause), a session temp table, or
  an application-side cache.
- **Security risk if rejected.** Pooled requests can inherit stale identity, or the design falls
  back to the forgeable GUC model.
- **Blocks.** Phase 1 (Class A); deployment must confirm the pooling mode.
- **Question.** *Do you approve the per-backend `app_private.request_context` ledger with
  `backend_pid`, `backend_start` and a random nonce, delete-before-insert, a 15-minute TTL, a
  definer-only cleanup sweep, and a restriction to session or transaction pooling (statement
  pooling prohibited)?*

### 5.4 O2 — Remove runtime access to session verifiers and auth functions

- **What it means.** Take away the runtime credential's ability to read session rows and to run
  the login/rotate/revoke/create functions; give those functions to the dedicated auth credential.
- **Why ClinicFlow needs it.** Today a forged identity value plus runtime read access can let an
  attacker rotate a victim's session — the N7 account-takeover path.
- **Recommended option.** Revoke runtime `SELECT` on `auth_sessions`; move F2/F7/F8/F9 `EXECUTE`
  to `clinicflow_auth` only; normalize definer ownership.
- **Main alternative.** Revoke `SELECT` only, or move only the functions.
- **Security risk if rejected.** N7 remains exploitable: partial revokes do not stop session
  rotation.
- **Blocks.** Phase 1 approval (Class A); N7 evidence closes at G2. Depends on accepted `D-Q2`.
- **Question.** *Do you approve revoking runtime `SELECT` on `auth_sessions` and moving `EXECUTE`
  on F2/F7/F8/F9 to `clinicflow_auth` only, with definer ownership normalized and the auth
  credential's DSN, secret, pooling and availability confirmed first?*

### 5.5 O11 — FORCE RLS deferral

- **What it means.** Do not turn on `FORCE ROW LEVEL SECURITY` in Phase 1. Table owners and the
  definer can still bypass policies; that is the current state, not a new regression.
- **Why ClinicFlow needs it.** The actual Phase 1 defect is caller-set identity, not owner bypass.
  Forcing RLS now would expand the release into migrations, seeding and maintenance paths.
- **Recommended option.** Ratify the deferral to Stage 5, with prerequisites recorded.
- **Main alternative.** Force RLS on all tenant tables now, or per table.
- **Security risk if rejected.** Forcing it now risks breaking Alembic/seeding and adds a large
  regression surface; owner bypass remains a trusted-component risk until Stage 5.
- **Blocks.** Phase 1 approval (Class A, as ratification); implementation is Stage 5.
- **Question.** *Do you ratify the deferral of `FORCE ROW LEVEL SECURITY` to Stage 5, on the
  understanding that table owners and the definer can still bypass policies until then?*

### 5.6 O6 — Fail-closed proof enforcement and error mapping

- **What it means.** Every authenticated request must present a valid `ver=2` token with a session
  id and proof. Missing or invalid proof is rejected; an auth outage returns `503`; there is no
  fallback to a caller-set identity.
- **Why ClinicFlow needs it.** A fallback path would silently recreate the original vulnerability
  whenever something goes wrong.
- **Recommended option.** Fail closed with `401` (bad/missing proof), `403` (role denial), `503`
  (auth/ledger unavailable); no `ver=1` grace window.
- **Main alternative.** Fall back to the old identity value during outages, accept old tokens for
  15 minutes, or return a generic error for everything.
- **Security risk if rejected.** Any fallback or grace window keeps a proof-less path alive.
- **Blocks.** Phase 1 (Class A).
- **Question.** *Do you approve enforcing a valid `ver=2` token with `sid` and `ctx` on every
  authenticated request, mapping failures to `401`/`403`/`503`, with no caller-set identity
  fallback and no `ver=1` grace window?*

### 5.7 O7 — Proof and secret hygiene in logs

- **What it means.** Make sure tokens, proofs, hashes, session ids and nonces never appear in
  logs, error pages, traces or database parameter logging.
- **Why ClinicFlow needs it.** The proof is passed as a database parameter; one verbose log line
  can turn a local bug into a stolen credential.
- **Recommended option.** `hide_parameters=True`, sanitized exception logging, correlation ids,
  no bodies or authorization headers in APM, bounded PostgreSQL parameter logging.
- **Main alternative.** Application-level redaction only, or verbose logging in non-production.
- **Security risk if rejected.** A live proof or session id can leak, and G2's log-hygiene
  evidence (`G2-15`) cannot pass.
- **Blocks.** Phase 1 approval (Class A); evidence at G2.
- **Question.** *Do you approve `hide_parameters=True`, sanitized exception logging, and a rule
  that tokens, proofs, hashes, session ids and nonces are never written to logs, traces, error
  bodies or PostgreSQL parameter logs?*

### 5.8 O8 — Maintenance-window cutover and legacy refresh handling

- **What it means.** Switch the whole system at once during a short declared outage. Old
  proof-less access tokens are rejected immediately. Users with a live refresh cookie are rotated
  once into the new scheme; users with only an old access token log in again.
- **Why ClinicFlow needs it.** During a rolling deploy, old and new versions run together. Either
  old tokens are accepted (reopening the vulnerability) or they are rejected (an outage anyway).
- **Recommended option.** Maintenance window, immediate rejection, one-time legacy refresh
  rotation, no mixed versions. Optional full session revoke if the owner prefers a hard reset.
- **Main alternative.** Zero-downtime dual-write, a 15-minute dual-accept window, or a rolling
  deploy.
- **Security risk if rejected.** A mixed-version or dual-accept window keeps the attack path open;
  zero downtime is not compatible with provable "no fallback".
- **Blocks.** Phase 1 (Class A).
- **Question.** *Do you approve a maintenance-window cutover with strict `ver=2` enforcement,
  immediate rejection of proof-less access tokens, one-time rotation of legacy refresh sessions,
  no mixed application versions, and the rollback rules in 0.8C §6.5? (You may instead choose a
  full session revoke.)*

### 5.9 O9 — Phase 1 scope: defer role-aware policies and the projection rewrite

- **What it means.** Keep Phase 1 focused on identity and context. Patient self-only database
  policies go to Phase 2; the full public projection rewrite goes to Phase 3; the public context
  exception is handled separately under O4.
- **Why ClinicFlow needs it.** Without a fixed scope, Phase 1 either balloons or leaves the
  patient residual unowned.
- **Recommended option.** Approve the deferral; Phase 2 plan required for the patient policy;
  Phase 3 plan for public projections.
- **Main alternative.** Pull patient role-aware policies forward, pull the projection rewrite
  forward, or defer both without owning the residual.
- **Security risk if rejected.** Scope expands or the patient residual has no owner; pulling
  policy work forward is safer but slower and changes the evidence set.
- **Blocks.** Phase 1 (Class A).
- **Question.** *Do you approve keeping Phase 1 limited to the identity/context cutover, deferring
  role-aware database policies to Phase 2 and the public projection rewrite to Phase 3, with the
  patient residual handled under O10?*

### 5.10 O4 — Narrow public anonymous context

- **What it means.** Public pages get a restricted context that names only an active clinic and no
  user, so they can read that clinic's public child rows without trusting a value the caller set.
- **Why ClinicFlow needs it.** Today the anonymous path sets a clinic value the caller could forge;
  the alternative is rewriting all public projections now.
- **Recommended option.** `begin_public_context(clinic_id)` with active-only validation,
  `user_id NULL`, no session, public projections still the contract; recorded as a narrow
  amendment to Q5.
- **Main alternative.** Keep Q5 absolute and rewrite the projections in Phase 1, keep the current
  caller-set clinic value, or expose public data through a separate read model.
- **Security risk if rejected.** Public routes keep a forgeable scope or break; the Phase 0.9
  verdict moves to `NEEDS ADDITIONAL DESIGN CLARIFICATION`.
- **Blocks.** Phase 1 (Class A); tied to C1 and the accepted `D-Q5`.
- **Question.** *Do you approve a narrow `begin_public_context(clinic_id)` for anonymous public
  routes — active clinics only, no user identity, no session, public projections remaining the
  contract — and record it explicitly as an amendment to brief Q5?*

### 5.11 O10 — Patient-isolation residual

- **What it means.** The database policy still lets a patient-context connection read every
  patient in the clinic. Today's HTTP routes are staff-gated or self-scoped, so no live exposure
  is demonstrated, but the database is not a second line of defence for patients.
- **Why ClinicFlow needs it.** The owner must choose whether G2 waits for a policy fix or accepts a
  documented residual with compensating controls.
- **Recommended option.** **B** — defer the policy fix to Phase 2, keep the HTTP restriction, add a
  route/test regression gate and monitoring, record the residual, and leave G2 `PARTIAL`.
- **Main alternative.** **A** — fix the policy before G2 (safer, larger, delays Phase 1/G2);
  **C** — declare it not a defect (not supportable).
- **Security risk if rejected.** Choosing A delays G2; choosing C makes an unsupported security
  claim. Phase 1 itself can proceed under B.
- **Blocks.** G2 (Class B); not a Phase 1 start blocker.
- **Question.** *Which option do you choose for the patient-isolation database residual: A (fix
  before G2), B (defer to Phase 2 with HTTP restriction, regression gate, monitoring and a
  written residual — recommended), or C (not a defect)?*

### 5.12 O12 — Delegated GUC-removal acknowledgment

- **What it means.** Keep the existing `app.current_user_id()` / `app.current_clinic_id()` function
  names so policies do not change, but replace their bodies with ledger reads and stop the
  application from reading or writing identity settings. Add a CI check that fails if an identity
  setting is reintroduced.
- **Why ClinicFlow needs it.** It removes the root cause while preserving policy compatibility, and
  it prevents accidental regression.
- **Recommended option.** Acknowledge; no new identity GUC (the nonce stays in the ledger); CI grep
  gate.
- **Main alternative.** Rename functions and rewrite every policy, or keep the old setting as a
  fallback.
- **Security risk if rejected.** The old setting remains available to any code path that writes it,
  or policies break if functions are renamed without a full rewrite.
- **Blocks.** G2 evidence (Class C); not a Phase 1 start blocker.
- **Question.** *Do you acknowledge the delegated direction to keep the `app.current_*` function
  names, replace their bodies with trusted ledger reads, remove all identity-setting reads/writes
  from the application, add a CI gate against reintroduction, and add no `app.context_nonce` GUC?*

---

## §6 Response record

Responses recorded: **all Class A decisions O1–O9 and O11** (2026-11-08), including `D-Q2` and
`D-Q5` acceptance. **O10 and O12 remain open.** The formal register
(`SR02_PHASE0_SLICE_0_09.md` §14) is the authoritative record; this table is the walkthrough log.

| Decision | Presented | Owner response | Owner's exact wording | Date |
|---|---|---|---|---|
| O1 | Yes | **`APPROVE WITH CONDITIONS`** | *"APPROVE WITH CONDITIONS … subject to …"* — five conditions (CSPRNG; raw never stored or logged; verify active/unexpired session; revocation/expiry invalidate; no refresh-hash/session-id substitution) plus mandatory negative tests. Full verbatim text in `SR02_PHASE0_SLICE_0_09.md` §14.1. | 2026-11-08 |
| O3 | Yes | **`APPROVE WITH CONDITIONS`** | Five safeguards (atomic session/context creation; one-time proof disclosure; refresh invalidates old proof; bootstrap-failure revocation; negative tests for cleanup, rotation, old-proof rejection and rollback). Full verbatim in `SR02_PHASE0_SLICE_0_09.md` §14.2. | 2026-11-08 |
| O5 | Yes | **`APPROVE WITH CONDITIONS`** | Seven safeguards (request isolation; PID + `backend_start`; CSPRNG nonce; fail closed with no GUC fallback; explicit cleanup + definer sweep; pooling verification, statement prohibited; concurrency tests). Full verbatim in `SR02_PHASE0_SLICE_0_09.md` §14.3. | 2026-11-08 |
| O2 | Yes | **`APPROVE WITH CONDITIONS`** + `D-Q2` **`ACCEPT`** | Conditions: verify grants and function ownership; the auth role has no direct table grants; test availability failure, credential rotation and login/refresh/revoke. `D-Q2` scope: dedicated auth DSN/secret, bounded pool, availability monitoring, rotation runbook, no table grants; worker deferred to Phase 3; platform unchanged. Full verbatim in `SR02_PHASE0_SLICE_0_09.md` §14.4. | 2026-11-08 |
| O11 | Yes | **`APPROVE`** | Ratifies the `FORCE RLS` deferral to Stage 5 with exactly four prerequisites: all Phase 1 tests pass; definer ownership matrix stable; migration/seeding role documented; disposable-database round-trip proves maintenance still works. No extra conditions. Full verbatim in `SR02_PHASE0_SLICE_0_09.md` §14.5. | 2026-11-08 |
| O4 | Yes | **`APPROVE AS Q5 AMENDMENT`** + `D-Q5` **`ACCEPT`** | Approves the narrow anonymous public context as an explicit Q5 amendment; accepts the proposed field list with no additions; booking response excludes `patient`/`invoice`/`queue`; four conditions (read-only public context with no user/staff/patient/appointment/invoice/payment/queue/audit/auth-session/context-ledger access; separate narrowly scoped booking operation; confirmation-only booking response; trusted server-side clinic resolution, never caller-set GUCs). Full verbatim in `SR02_PHASE0_SLICE_0_09.md` §14.6. | 2026-11-08 |
| O6 | Yes | **`APPROVE`** | Strict `ver=2` with `sid` and `ctx` on every authenticated request; `401` missing/invalid proof; `403` role denial; `503` auth/context-ledger unavailable; no `ver=1` grace window; no fallback to caller-set identity, GUC identity, cached identity or runtime credentials. Full verbatim in `SR02_PHASE0_SLICE_0_09.md` §14.7. | 2026-11-08 |
| O7 | Yes | **`APPROVE`** | All logging and secret-hygiene protections; no tokens, cookies, proofs, proof/refresh/password hashes, session/context ids, nonces, signing secrets, API keys, DSNs, connection strings or patient personal data in logs, traces, SQL parameters, stack traces or error responses; `hide_parameters=True` on every relevant engine; sanitized exceptions; APM/PostgreSQL protections; log-capture tests and `G2-15`; no verbose mode exposing raw secrets. Full verbatim in `SR02_PHASE0_SLICE_0_09.md` §14.8. | 2026-11-08 |
| O8 | Yes | **`APPROVE + REVOKE ALL`** | Maintenance-window cutover; invalidate every legacy refresh session and require all users to re-authenticate; strict `ver=2` immediately; reject proof-less access tokens; no mixed versions or dual-accept; target ≤30 min, hard stop 60; backup/PITR marker, smoke suite, 60-minute monitoring; rollback tested before cutover and never restoring proof-less acceptance. Full verbatim in `SR02_PHASE0_SLICE_0_09.md` §14.10. | 2026-11-08 |
| O9 | Yes | **`APPROVE`** | Phase 1 = identity/context cutover (O1–O8 and O11); Phase 2 = Q4 role-aware policies, patient self-predicate and related policy work; Phase 3 = full public projection rewrite (Q5); patient residual under O10; Stage 5 = `FORCE RLS` implementation; no additional Phase 1 scope expansion. Full verbatim in `SR02_PHASE0_SLICE_0_09.md` §14.9. | 2026-11-08 |
| O10 | Not yet presented | `PENDING` | — | — |
| O12 | Not yet presented | `PENDING` | — | — |

**Record format.** An answer is recorded with the owner's exact words and date; conditions are
kept verbatim. Recording all Class A decisions does **not** authorize Phase 1; a separate explicit
authorization is required. Only O10 and O12 remain open.

---

## §7 Status

| Field | Value |
|---|---|
| C1–C9 | C1 resolved by O4; C2 resolved by `D-Q2`; C3 resolved by `D-Q5`; C4 resolved by O11 ratification; the Q7/cutover conflict resolved by O8 `REVOKE ALL`; C5–C9 remain clarifications/evidence |
| `D-Q2`/`D-Q5` | **Both accepted (2026-11-08)** — `D-Q2` in §14.4, `D-Q5` in §14.6 |
| Decisions recorded | **All Class A: O1–O9 and O11 (2026-11-08)** |
| Decisions still pending | **O10 (G2), O12 (G2 acknowledgment)** |
| Phase 1 | **Eligible for a separate explicit authorization; still UNAUTHORIZED** |
| G2 | **`PARTIAL`** |
| Formal register updated | **Yes — O1–O9 and O11** (`SR02_PHASE0_SLICE_0_09.md` §14.1–§14.10) |

**Status:** `OWNER WALKTHROUGH READY — PHASE 1 STILL BLOCKED`
