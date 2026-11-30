# SR-02 Phase 1 — Targeted Design Correction 0.9E

**Date:** 2026-11-12
**Document class:** Design/documentation correction only; input to independent re-review.
**Status:** Documentation only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, deployment, commit or push was performed or changed. No database was contacted. No SQL, Alembic, pytest or any other database-touching command was executed. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**. O10 and O12 remain `PENDING` and G2-only.
**Artifact under correction:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` (untracked in the working tree at correction time). 0.9D is **not** rewritten by this document; every correction is stated here and anchored to the 0.9D text it replaces.
**Historical verdicts preserved:** 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D remains `DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`. Neither verdict is rewritten, upgraded or downgraded here.
**Review outcome addressed:** `NEEDS ADDITIONAL DESIGN REMEDIATION`, recorded in the Phase 0.9E authorization prompt. No separate 0.9D independent-review artifact exists in the working tree at correction time; this document does not invent review evidence and does not claim that any reviewer has re-reviewed it.
**Final status:** **`0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`** (see §22). This is a documentation-review status only: it is not independent approval, not implementation readiness, not G2 closure and not production authorization.

## Status vocabulary

| Tag | Meaning in this document |
|---|---|
| **VERIFIED IN SOURCE** | Read directly from the working tree at correction time. |
| **VERIFIED IN 0.9C** | Read directly from `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md`. |
| **VERIFIED IN 0.9D** | Read directly from `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md`. |
| **VERIFIED IN 0.09** | Read directly from the authoritative owner-decision record `SR02_PHASE0_SLICE_0_09.md`. |
| **PROPOSED** | A design mechanism specified by this correction; not implemented and not approved. |
| **SPECIFIED — NOT EXECUTED** | A test or check is fully specified (principal, state, operation, expected result, evidence) but has not been run. This is the **only** status any test may carry in this document. |
| **BLOCKED** | Cannot be assessed or executed without an owner authorization or external evidence (currently `OD-5`). |
| **NEEDS OWNER DECISION** | A product, governance or operations choice that this document may not make. |
| **CLOSED** | A previously open owner decision whose subject is fully resolved by a recorded owner instruction or by verbatim restoration of the approved contract. No new approval is implied. |

No row in this document is marked "passed", "green" or "verified at runtime". The words "proved" and "proof" refer to a documented argument, never to an executed test.

---

## 0. Executive summary

The 0.9D design was reviewed against the 0.9C register and against the source tree. Seven documentary defects were confirmed. None of them requires reopening a recorded owner decision, and none permits silent reinterpretation of one. This correction resolves all seven **in text**.

| # | Finding (short form) | Correction | Result |
|---|---|---|---|
| 1 | Owner-decision IDs lost continuity in 0.9D §19.2 | §4, §18 | `OD-6` closed by `D-Q5` restoration; `OD-7` restored to rate limits; auth-email delivery becomes `OD-18`; `OD-10`–`OD-17` unchanged |
| 2 | F22 takes the idempotency advisory lock with an unresolved `clinic_id`, and normalizes `start_at` before the clinic timezone exists | §5, §11 | Normative order: slug → active clinic → normalize → canonical hash → advisory lock → idempotency → patient → slot → write |
| 3 | Patient deduplication locks `coalesce(phone,email)`, which is not the match predicate | §6, §11 | Every supplied canonical identifier is locked in deterministic order; conflicting matches fail closed as `CF005`; no merge |
| 4 | Legacy secret-bearing outbox rows and the worker claim path are not gated | §7, §14 | Pre-activation purge and verification; explicit `kind` allowlist that excludes every auth kind; activation fails closed |
| 5 | DST/nonexistent-time policy and slot-engine parity are implicit | §8, §15 | Explicit canonical policy, parity contract, parity test matrix (`SPECIFIED — NOT EXECUTED`) |
| 6 | The "global lock order" in 0.9D §5.7 is contradicted by F16's inline session revocation | §9, §13 | Partial-order model with the user lock as the serialization point; all edges enumerated; acyclicity argued, not asserted |
| 7 | `OD-16` says "defer to G2" while O11 approved deferral to Stage 5 with four prerequisites | §10, §18 | O11 preserved verbatim; four prerequisites preserved; G2 ≡ Stage 5 is **not established** → `NEEDS OWNER DECISION` |

**What did not change.** O1–O9, O11, `D-Q2` and `D-Q5` remain authoritative. No recorded decision is amended. No prior verdict is rewritten. No test is executed or claimed. No code, SQL, migration, role, grant, policy, credential or environment is touched. The three critical source residuals (AF-14 raw auth token in the outbox, AF-15 worker cannot safely process outbox rows, AF-18 runtime can insert `users`) remain **open**; §7 adds a gating design for the first two but does not close them in code.

**What this document is for.** It gives the next independent reviewer one place to check the seven corrections, the corrected owner-decision register, the corrected booking and authentication sequences, the lock-order model, the worker/outbox controls, the DST policy, the updated negative-test matrix and the implementation gates — without having to reconcile 0.9C, 0.9D and `0_09` by hand.

### 0.1 Deliverable map

| Required deliverable | Where |
|---|---|
| Purpose, scope and authority | §1 |
| Source and revision basis | §2 |
| Seven-finding matrix | §3 |
| Finding 1 — OD ID continuity | §4, §18 |
| Finding 2 — F22 slug/clinic/lock ordering | §5, §11 |
| Finding 3 — patient dedup concurrency | §6, §11 |
| Finding 4 — legacy outbox cleanup and worker allowlist | §7, §14 |
| Finding 5 — DST and slot-engine parity | §8, §15 |
| Finding 6 — F16 lock-order invariant | §9, §13 |
| Finding 7 — O11 vs OD-16/G2/Stage 5 | §10, §18 |
| Updated booking sequence | §11, Appendix A |
| Updated authentication sequences | §12 |
| Consolidated lock-order rules | §13 |
| Worker and outbox controls | §14 |
| DST policy | §15 |
| Updated negative-test matrix | §16 |
| Threat-model references | §17 |
| Corrected owner-decision register | §18 |
| Implementation sequencing | §19 |
| Residuals and blockers | §20 |
| Evidence checklist | §21 |
| Final status boundary | §22 |

---

## 1. Scope, authority and method

### 1.1 Objective

Correct the seven findings raised against 0.9D, in documentation, so that a further independent review can decide whether the design is coherent. "Correct" means: verify the finding against the text and the source; state the corrected rule; state what remains open; and preserve every prior verdict and owner decision.

### 1.2 Non-negotiable constraints

1. **Documentation only.** No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test or deployment change.
2. **No execution.** No database connection, migration run, catalog query, test run, credential use, container start or deployment. No commit, tag, push or merge.
3. **No reinterpretation.** O1–O9, O11, `D-Q2` and `D-Q5` are quoted or cited, never widened, narrowed or reassigned. Where a new mechanism exceeds recorded text, it is a new `OD` or stays `NEEDS OWNER DECISION`.
4. **No silent dismissal.** A finding is either corrected with a textual rule, or recorded as `NEEDS OWNER DECISION` / `BLOCKED` with the reason.
5. **No false evidence.** No test is "passed". No catalog fact is asserted. Every database-dependent claim is `BLOCKED` (`OD-5`).
6. **No status inflation.** The final status is a documentation-review status only.

### 1.3 Method

1. Read 0.9C, 0.9D, the master tracker, `0_09`, `0_08C` and the source files named in §2.
2. For each of the seven findings, locate the exact 0.9D text and the exact source behaviour.
3. Decide: is the finding **textually correct**, **partly correct**, or **not supported**? (All seven were supported; §3 records the evidence.)
4. Write the corrected rule so that it is implementable and testable without changing a recorded decision.
5. Re-check the corrected text against the 0.9C register and the `0_09` decision record for continuity.
6. Run documentation consistency checks only (§22.1).

### 1.4 What this document does not do

- It does not edit or supersede 0.9D. 0.9D remains the detailed design; this document is the correction layer over it. Where the two differ, **this document governs** for the seven corrected topics, and 0.9D governs everywhere else.
- It does not authorize implementation, `OD-5` baseline capture, Slice R1, Phase 1, a migration, a credential change or a deployment.
- It does not close G2 and does not move any gate.
- It does not add, remove or modify a repository test.

---

## 2. Source and revision basis

### 2.1 Artifacts read in full at correction time

| Artifact | Role |
|---|---|
| `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` | Artifact under correction (20 sections, 4 appendices, 2,232 lines) |
| `docs/security/SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | Independent gate report; source of D-01–D-17 and the original `OD-1`–`OD-9` register |
| `docs/security/SR02_PHASE0_SLICE_0_09.md` | Authoritative owner decisions O1–O12, `D-Q2`, `D-Q5`, O11 and its four prerequisites |
| `docs/security/SR02_PHASE0_SLICE_0_08C.md` | Authoritative ledger, context and trusted-identity design |
| `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9B.md` | Predecessor design (F21/F22/F16–F18 gaps) |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Master tracker; historical entries and gate status |

### 2.2 Source files inspected for the findings

| File | What was checked |
|---|---|
| `backend/app/services/booking.py` | `create_booking` order; patient match; counters; idempotency hash; exclusion mapping |
| `backend/app/services/patients.py` | `find_patient`, `find_or_create_patient`, `normalize_phone`, backfill behaviour |
| `backend/app/services/availability.py` | `generate_slots`, `bookable_slot`, DST handling, buffer/notice/advance rules |
| `backend/app/core/time.py` | `combine_local`, `is_nonexistent_local`, `fold=0` normalization |
| `backend/app/services/auth.py` | forgot/reset/verify paths, outbox body, token hashing |
| `backend/app/worker.py` | worker DSN, claim query, absence of context and `kind` filter |
| `backend/app/models/platform.py` | `Notification.user_id NOT NULL`, `NotificationOutbox.recipient_email NOT NULL`, `kind`, `dedupe_key`, `IdempotencyKey` |
| `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py` | F9 body, `FOR` clause, migration head |
| `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py` | F1/F2/F7/F8 bodies and current grants |
| `backend/alembic/versions/e4b7c1d9a206_sr02_phase0_03_auth_credential.py` | F2/F7/F8 runtime grants still present |
| `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py` | RLS policy baseline (26 tables, 29 policies) |

### 2.3 Revision basis

- Repository branch: `main`. All Phase 0.9 series artifacts are **uncommitted** at correction time (0.9B/0.9C/0.9D/0.9E untracked; the tracker modified). §21 records the exact `git status` observed at delivery.
- Alembic head in the tree: `d2e4f7a1b903`.
- RLS baseline in the tree: 26 tables with RLS enabled, 29 policies, **0** tables with `FORCE ROW LEVEL SECURITY`.
- `clinicflow_public` does not exist in the tree's migrations as a live role; it is a design target (`OD-1`).
- No environment file, secret, credential or DSN is printed or read in this correction.

### 2.4 Evidence classes used

| Class | Count in this document |
|---|---|
| `VERIFIED IN SOURCE` / `VERIFIED IN 0.9C` / `VERIFIED IN 0.9D` / `VERIFIED IN 0.09` | See the per-finding evidence in §3–§10 |
| `SPECIFIED — NOT EXECUTED` | All rows of §16 and every parity/concurrency check named in §5–§9 |
| `BLOCKED` | Every live catalog/ACL/policy/function-owner assertion; all of §20.2 |
| `NEEDS OWNER DECISION` | `OD-1`, `OD-4`, `OD-5`, `OD-7`, `OD-8`, `OD-9`, `OD-10`–`OD-18` as stated in §18; `OD-16` equivalence question |

---

## 3. The seven findings and their disposition

### 3.1 Disposition vocabulary

| Disposition | Meaning |
|---|---|
| **CORRECTED** | The defect is removed by a normative rule in this document, with no change to a recorded owner decision. |
| **CORRECTED — OWNER DECISION REMAINS** | The text is corrected, but a product/governance choice stays open and is named. |
| **BLOCKED** | Correction is complete in text, but evidence cannot exist without `OD-5`. |

### 3.2 Seven-finding matrix

| ID | Finding | Evidence in 0.9D | Defect | Correction | Disposition |
|---|---|---|---|---|---|
| **F-0.9E-1** | Owner-decision IDs lost continuity | §19.2 rows `OD-6` and `OD-7`; §13.8; §13.7 item 5; §15.4; §18 AF-14/AF-21; §19.5; T-15 | 0.9C `OD-6` was route retention + `D-Q5` response amendment; 0.9C `OD-7` was rate limits/shared store/CAPTCHA. 0.9D reused `OD-6` for rate limits and `OD-7` for auth-email delivery, and never assigned an ID to the new auth-email decision. | §4 (mapping), §18 (register) | **CORRECTED** |
| **F-0.9E-2** | F22 locks with an unresolved clinic and normalizes time with an unresolved timezone | §7.5 steps 1, 2, 4; Appendix A.4 | Step 2 takes `pg_advisory_xact_lock('booking:'||clinic_id||...)` before step 4 resolves the clinic from the slug. Step 1 normalizes `p_start_at` "using clinic tz" before the clinic (and therefore the tz) exists. The request hash in §7.6 also depends on the normalized `start_at`. | §5, §11, §13 | **CORRECTED** |
| **F-0.9E-3** | Patient dedup lock does not match the match predicate | §7.5 steps 5–6 | Lock key is `('patient:'||clinic_id||':'||coalesce(normalized_phone, lower(email)))`; matching is `phone OR email`. Two requests carrying different identifier sets take different locks and can both create. Step 6's `FOR UPDATE` locks no row when the patient does not exist. | §6, §11 | **CORRECTED** |
| **F-0.9E-4** | Legacy secret-bearing outbox rows and worker claim are not gated | §13.7 (forbids new secrets only); §15.2 (`worker_claim_outbox` returns `body` for any pending row); AF-14; W-04 | The design forbids writing new raw tokens to the outbox but (a) never purges or verifies pre-existing rows, and (b) the worker claim has no `kind` filter, so it would deliver/retry any legacy auth row, including one containing a live token. AF-14 stays open in code. | §7, §14 | **CORRECTED — OWNER DECISION REMAINS** (`OD-18`, `OD-17`) |
| **F-0.9E-5** | DST and slot-engine parity are implicit | §7.3 step 4 (`AT TIME ZONE`); §7.3 preamble ("mirrors `generate_slots` exactly"); §6.2 `start_at` | No rule for nonexistent local times (spring-forward gap), ambiguous local times (fall-back overlap), `fold`, or how a client-supplied aware instant is compared to a generated slot. Python `combine_local` normalizes forward with `fold=0`; the SQL algorithm has no equivalent, so parity is asserted rather than defined. | §8, §15 | **CORRECTED** |
| **F-0.9E-6** | Global lock order contradicted by F16 | §5.7 (order `users → auth_sessions → auth_tokens → app_private.*`); §13.5 F16 (revokes sessions inline); §13.4 F18 | F16 takes the user lock, then updates `auth_sessions` and deletes `app_private.auth_session_context`, while F7 takes `auth_sessions` and then touches context. A single total order of table locks cannot both put context last and permit F16's inline revocation. | §9, §13 | **CORRECTED** |
| **F-0.9E-7** | "Defer to G2" conflicts with O11's Stage 5 deferral | §12.4 ("`FORCE RLS` is deferred … for G2"); §18 AF-04 ("deferred to G2"); §19.2 `OD-16` ("Defer to G2"); Appendix B T-21/T13 | O11 (`APPROVE`, 2026-11-08) defers `FORCE ROW LEVEL SECURITY` to **Stage 5** with four prerequisites. No source states G2 and Stage 5 are the same milestone; G2 is a security gate that remains `PARTIAL`, while Stage 5 is the `FORCE RLS` implementation. 0.9D silently substituted a different gate. | §10, §18 | **CORRECTED — OWNER DECISION REMAINS** (`OD-16` equivalence) |

### 3.3 Findings not raised and therefore not changed

The following were checked because the seven findings touch them, and were found consistent: `D-Q5` field list (§18.1 of 0.9D); the ledger TTL of 15 minutes (O5); the `clinicflow_public` zero-grant design; the twenty required NT rows; the O8 maintenance-window cutover; the four-DSN separation. No change is made to them here.

---

## 4. Finding 1 — owner-decision ID continuity

### 4.1 What 0.9D did

`VERIFIED IN 0.9D`. The 0.9D register (§19.2) presents:

| 0.9D ID | 0.9D subject |
|---|---|
| `OD-6` | "Rate-limit thresholds and lockout" |
| `OD-7` | "Auth-email delivery semantics" |
| `OD-10`–`OD-17` | New auth surface, branch ambiguity, auto-attach, legacy tokens, F7 proof, registration policy, `FORCE RLS`, worker role |

`VERIFIED IN 0.9C`. The original register is different:

| 0.9C ID | 0.9C subject | 0.9C status |
|---|---|---|
| `OD-6` | "Retain path; replace response with `PublicBookingConfirmation`" — i.e. route retention plus a response substitution that silently changed `D-Q5` | `NEEDS OWNER DECISION` — "cannot be approved as written" |
| `OD-7` | "Rate-limit values, shared store, CAPTCHA" | `NEEDS OWNER DECISION` |

So 0.9D moved the rate-limit subject from `OD-7` to `OD-6`, and gave the auth-email subject the label `OD-7`. That is a **reuse of two IDs with different meanings**. It is exactly the continuity failure a reviewer cannot reconcile without the older file.

### 4.2 Why this is a real defect, not cosmetics

`OD` identifiers are the only stable handle between four documents (0.9C, 0.9D, `0_09`, the tracker). If an ID changes meaning:

1. An owner approval recorded against "`OD-6`" is ambiguous: route/D-Q5 or rate limits?
2. A future review cannot tell whether the auth-email decision was ever assigned an ID at all (it was not).
3. 0.9D's own cross-references become wrong: §13.8 cites `OD-6` for rate limits, which is correct only under the new numbering; §13.7 cites `OD-7` for auth email, which is correct only under the new numbering. A reviewer reading 0.9C first will map both to the wrong subject.

### 4.3 Continuity rule

1. Every `OD` ID is **append-only** and its subject is **immutable** once recorded.
2. An ID may be **CLOSED** (subject resolved) but never **reused**.
3. A new decision takes the next integer after the highest ID ever assigned in any 0.9-series document. At correction time the highest assigned is **`OD-17`**, so the auth-email decision is **`OD-18`**.
4. A superseded decision is marked `SUPERSEDED` with the absorbing ID; it is not deleted and its number is not reissued.
5. The canonical register is §18 of this document. Where 0.9D §19.2 differs, §18 governs.

### 4.4 Corrected mapping

| 0.9C ID | Subject (immutable) | 0.9D label | Corrected ID | Corrected state | Basis |
|---|---|---|---|---|---|
| `OD-1` | New `clinicflow_public` login principal + `DATABASE_PUBLIC_URL` | not listed | `OD-1` | `NEEDS OWNER DECISION` | 0.9D §14.1 designs it; no approval recorded |
| `OD-2` | F19 takes slug and thereby amends O4 | not listed | `OD-2` | **CLOSED — withdrawn** | 0.9D §6.3/§14.2 keeps O4: `begin_public_context(p_clinic_id, p_nonce)`; the slug is resolved by F10b. O4 is not amended, so the proposed amendment is moot. |
| `OD-3` | Auth-lifecycle scope: reset only vs reset + verify + F7/F9 race | not listed | `OD-3` | **SUPERSEDED by `OD-10`** | 0.9D §§4–5, 13 design the full surface; `OD-10` ratifies the broader package. No separate `OD-3` approval is required, and `OD-3`'s narrow framing must not be used to approve a partial fix. |
| `OD-4` | Notification failure semantics in F22 | not listed | `OD-4` | `NEEDS OWNER DECISION` | 0.9D §7.5 step 15 chooses non-fatal outbox-in-subtransaction; the choice still needs approval |
| `OD-5` | Authorize disposable-DB verification | `OD-5` | `OD-5` | `BLOCKED` | No authorization; no DB contacted |
| `OD-6` | Route retention + response replacement that changed `D-Q5` | `OD-6` (rate limits) | `OD-6` | **CLOSED — resolved by `D-Q5` restoration** | 0.9D §6.1 restores the `D-Q5` row verbatim: route retained, response fields restored, `patient`/`invoice`/`queue` excluded. There is nothing left to approve under `OD-6`. |
| `OD-7` | Rate-limit values, shared store, CAPTCHA | `OD-6` | `OD-7` | `NEEDS OWNER DECISION` | Subject unchanged from 0.9C; 0.9D content (§6.5, §13.8) is retained but re-pointed |
| `OD-8` | Deployment pooling mode and pool sizes | `OD-8` | `OD-8` | `NEEDS OWNER DECISION` | Unchanged |
| `OD-9` | Production credential/migration/secret-store plan and runbook | `OD-9` | `OD-9` | `NEEDS OWNER DECISION` | Unchanged |
| `OD-10` | Ratify F24/F16/F17/F18/F25 auth-lifecycle surface | `OD-10` | `OD-10` | `NEEDS OWNER DECISION` | Unchanged |
| `OD-11` | Public booking branch ambiguity | `OD-11` | `OD-11` | `NEEDS OWNER DECISION` | Unchanged |
| `OD-12` | Auto-attach public booking to an existing patient | `OD-12` | `OD-12` | `NEEDS OWNER DECISION` | Unchanged |
| `OD-13` | Invalidate legacy reset/verification tokens at cutover | `OD-13` | `OD-13` | `NEEDS OWNER DECISION` | Unchanged |
| `OD-14` | F7 requires the old context proof | `OD-14` | `OD-14` | `NEEDS OWNER DECISION` | Unchanged |
| `OD-15` | Registration verification/anti-enumeration | `OD-15` | `OD-15` | `NEEDS OWNER DECISION` | Unchanged |
| `OD-16` | `FORCE RLS` adoption | `OD-16` ("defer to G2") | `OD-16` | `NEEDS OWNER DECISION` (equivalence question; §10) | O11's Stage 5 deferral is preserved; "G2" is not proven equivalent to Stage 5 |
| `OD-17` | Worker role/DSN/retry policy | `OD-17` | `OD-17` | `NEEDS OWNER DECISION` | Unchanged |
| — | **Auth-email delivery semantics** (no secret at rest) | `OD-7` | **`OD-18`** | `NEEDS OWNER DECISION` | New subject; first free ID after `OD-17`. Distinct from `OD-4`, which concerns non-auth notification failure semantics. |

### 4.5 `OD-6` closure — exact basis

0.9C objected to `OD-6` because the proposed `PublicBookingConfirmation` removed `id`, `fee_minor`, `currency` and the doctor/service/branch mini-objects. 0.9D §6.1 reproduces `D-Q5` verbatim, including:

> Response: `id`, `reference`, `start_at`, `end_at`, `status`, `fee_minor`, `currency`, `timezone`, doctor/service/branch mini-objects.
> **Excluded: `patient`, `invoice`, `queue`**.

0.9D §6.2 adds only validation rules (the public endpoint requires an idempotency key and rejects a request without one with `422`). That is not a response-field change. Because the approved contract is restored rather than amended, the subject of `OD-6` is fully resolved: there is no route change and no `D-Q5` amendment to approve. `OD-6` is therefore **CLOSED**, not "recommended" and not "pending".

This closure does **not** approve `OD-4` (failure semantics) or `OD-18` (delivery of auth mail). Those remain open.

### 4.6 `OD-7` restoration — exact basis

`OD-7` in 0.9C covers three things: numeric rate-limit values, a **shared store** for multi-instance enforcement, and CAPTCHA. 0.9D §13.8 supplies proposed defaults (login 10/10 min/IP + 5/15 min/email; forgot 5/hour/email + 20/hour/IP; reset 10/hour/IP; register 5/hour/IP; resend 3/hour/user) but records the decision as `OD-6`. The corrected text keeps the proposed defaults and the open questions exactly where they belong — `OD-7` — and adds no new limit.

The shared-store question matters because the current implementation has no shared limiter. §14.6 records the required control: a single-instance in-process limiter is acceptable only while exactly one API replica exists; a multi-replica deployment requires a shared store (Redis or a database table) with the same thresholds. CAPTCHA stays optional and is not a substitute for the limiter (it raises the cost of automation but does not bound request volume). This is a statement of the design requirement; no limiter exists today.

### 4.7 `OD-18` — new auth-email decision

`OD-18` exists because 0.9D's `OD-7` row had no prior ID and because it is a genuinely distinct decision from both `OD-4` and `OD-7`:

| Question | ID |
|---|---|
| Does a failed notification roll back a booking? | `OD-4` |
| What are the numeric abuse limits and where is the shared counter? | `OD-7` |
| How is a password-reset or verification email delivered without persisting a bearer secret? | `OD-18` |

`OD-18`'s recommended option is synchronous auth-email delivery from process memory, with no `notification_outbox` row for any auth token (`0.9D` §13.7). The alternative (encrypting the token in the outbox) still places a decryptable bearer secret at rest and is **not** recommended; if the owner chooses it, key separation, rotation and a no-log worker remain mandatory and the item stays a residual. The full cleanup/gating design is §7.

### 4.8 Cross-references in 0.9D that must be read with §18

The following 0.9D locations use the old labels. They are not edited in 0.9D; they are re-pointed here so a reviewer does not have to guess:

| 0.9D location | 0.9D label | Correct label |
|---|---|---|
| §13.7 item 5 ("recorded as part of `OD-7` (notification delivery)") | auth email | `OD-18` |
| §13.8 ("Rate limits are `NEEDS OWNER DECISION` (`OD-6`)") | rate limits | `OD-7` |
| §15.4 heading "Notification semantics to decide (`OD-7`)" | auth email plus product questions | `OD-18` for delivery; `OD-4` for failure semantics |
| §18 AF-14 ("`OD-7` implemented") | auth email | `OD-18` |
| §18 AF-21 ("`OD-6` implemented") | rate limits | `OD-7` |
| §19.2 rows `OD-6` and `OD-7` | mislabeled | §4.4 above |
| §19.5 ("Raw auth token … `OD-7`"; "No rate limiting … `OD-6`") | mislabeled | `OD-18`; `OD-7` |
| §13.11 L-05 ("`OD-7`") | auth email | `OD-18` |
| Appendix B T-15 ("`OD-7`") | auth email | `OD-18` |

No other `OD` reference changes.

---

## 5. Finding 2 — F22 slug → clinic → advisory-lock ordering

### 5.1 What 0.9D specifies, verbatim

`VERIFIED IN 0.9D`, §7.5:

| Step | 0.9D operation |
|---|---|
| 1 | "Validate arguments; normalize `p_start_at` to UTC **using clinic tz**" |
| 2 | "**Idempotency advisory lock**: `pg_advisory_xact_lock(hashtextextended('booking:'||clinic_id::text||':'||key_hash, 0))`" |
| 4 | "Resolve context (§7.2) and settings" |

`VERIFIED IN 0.9D`, §7.6: the request hash is computed from `slug`, `doctor_id`, `service_id`, canonical UTC `start_at`, normalized name/phone/email.

`VERIFIED IN 0.9D`, Appendix A.4: the diagram also shows "advisory lock (clinic,key)" before "idempotency read" but after "resolve active clinic", so the prose table and the diagram already disagree.

### 5.2 The three-part defect

**2a — lock scope taken from an unresolved value.** At step 2 the function does not yet know `clinic_id`. If the implementation uses the request's clinic (or a value resolved in the application layer from the slug), the lock key is derived from data the public caller influenced, or from a *different* transaction's snapshot. The lock may be taken on a key that no other concurrent request uses, which defeats serialization; or the application may be tempted to accept a client `clinic_id`, which O4/`D-Q5` forbid.

**2b — timezone used before it is known.** Step 1 normalizes `p_start_at` "using clinic tz", but the clinic timezone arrives at step 4. A naive local time cannot be resolved without the zone. If the implementation falls back to UTC or the server zone, two requests for the same local slot can produce different canonical instants — and therefore different idempotency hashes — after the lock has been taken.

**2c — hash computed from a pre-normalization value.** The request hash includes the canonical UTC `start_at`. Because normalization depends on the clinic timezone, hashing must happen **after** clinic resolution. A hash computed earlier is not stable across a timezone change and can replay the wrong response.

None of the three is a hypothetical: the prose order makes 2a and 2b mandatory, and §7.6 makes 2c mandatory.

### 5.3 Normative order (replaces §7.5 steps 1–6 and Appendix A.4)

F22 executes as `clinicflow_definer`, `SET search_path = pg_catalog`, fully qualified names. Every lock is transaction-scoped. "Resolve" means read inside this transaction, not from a cached application object.

| # | Operation | Lock held after the step | Failure mapping |
|---|---|---|---|
| 1 | Validate argument presence/types/lengths. No database read. | none | `22023` |
| 2 | `v_slug := lower(btrim(p_slug))`. Reject empty or over-length. | none | `22023` |
| 3 | Resolve the **active** clinic by slug: `clinics.slug = v_slug AND clinics.status = 'active'`. This sets `v_clinic_id`, `v_timezone`, `v_currency`. Zero rows → fail. | none | `42501` (no distinction between missing, inactive or wrong) |
| 4 | Resolve doctor, service, `doctor_services` link and clinic settings **within `v_clinic_id`**. Zero rows → fail. | none | `42501` |
| 5 | Normalize `p_start_at` to a UTC instant using `v_timezone`: offset-aware input is converted; naive input is resolved by the DST resolver (§15). Reject nonexistent/ambiguous naive input. | none | `22023` / `CF006` |
| 6 | Normalize patient name/phone/email to canonical forms. Compute `v_request_hash` over `(v_slug, p_doctor_id, p_service_id, v_start_utc, canonical_name, canonical_phone, canonical_email)`. | none | `22023` |
| 7 | Require `p_idempotency_key`; `v_key_hash := sha256(key)`. Take `pg_advisory_xact_lock(hashtextextended('booking:' || v_clinic_id::text || ':' || v_key_hash, 0))`. | booking lock `(v_clinic_id, key_hash)` | none (lock waits) |
| 8 | Read `idempotency_keys` for `scope='clinic:'||v_clinic_id`, `key='booking:'||v_key_hash`. Row present and hash equal → return stored confirmation, **no writes**, end. Row present and hash differs → fail. | booking lock | replay `201`; `CF001` |
| 9 | Patient identifier locks in deterministic order (§6). | booking lock + patient lock(s) | none (waits) |
| 10 | Match or create the patient (§6). | same | `CF005` on conflict |
| 11 | Generate slots for the local date of `v_start_utc` via `app_private.public_slots`; require the exact instant to be present and exactly one distinct `branch_id`. | same | `CF002` / `CF004` |
| 12 | Allocate counters and insert appointment, history, invoice, items, audit (0.9D §7.5 steps 9–14). | same + row locks on counters/appointment indexes | `23P01` → `CF002`; retry once on reference conflict |
| 13 | Optional non-secret outbox row in a subtransaction; failure swallowed and logged (0.9D §7.5 step 15; `OD-4`). | same | `201` |
| 14 | Insert the idempotency row with `ON CONFLICT DO NOTHING`. Zero rows affected → raise `23505`; the API retries the whole request **once**. | same | retry once, then `500` |
| 15 | Return the `D-Q5` confirmation projection. | same (commit releases) | `201` |

Steps 3–6 are deliberately lock-free: they are reads plus pure computation. The first lock is taken only when both the tenant scope and the canonical request identity are known.

### 5.4 Forbidden orders (must fail review)

| Forbidden | Why |
|---|---|
| Take the booking advisory lock before resolving the active clinic | Lock key is not trustworthy; may not serialize the real contenders |
| Accept `clinic_id`, `branch_id`, `patient_id` or `user_id` from the public request to "know" the lock scope | `D-Q5` has none of them; client-controlled tenant scope is a cross-tenant primitive |
| Normalize `p_start_at` before the clinic timezone is known | Produces a canonical instant that can differ between requests for the same slot |
| Compute the request hash before normalization | Replay detection becomes inconsistent |
| Read idempotency before the lock | The read is not serialized; two requests both see "no row" |
| Take a **session**-level advisory lock (`pg_advisory_lock`) | It survives commit/rollback and leaks across pooled requests; only `pg_advisory_xact_lock` is permitted |
| Re-lock with a different key on the replay path | Replay must re-use the same key; a different key is a different operation |
| Use a hash of the raw slug as the lock key | Slug is mutable; the clinic id is the stable tenant identity |

### 5.5 Pseudocode (specification, not executable)

```
F22(p_slug, p_doctor_id, p_service_id, p_start_at,
    p_patient_name, p_phone, p_email, p_idempotency_key):

  -- 1-2: pure validation
  v_slug := lower(btrim(p_slug))
  assert v_slug is not null/empty/over-length

  -- 3: trusted tenant scope
  select id, timezone, currency into v_clinic_id, v_tz, v_currency
    from public.clinics
   where slug = v_slug and status = 'active'
  if not found: raise 42501

  -- 4: in-clinic doctor/service/link/settings (42501 on any miss)
  resolve_public_booking_context(v_clinic_id, p_doctor_id, p_service_id)

  -- 5-6: canonical instant and canonical request identity
  v_start_utc := resolve_instant(p_start_at, v_tz)      -- CF006 if naive + gap/overlap
  v_hash := sha256(canonical(v_slug, p_doctor_id, p_service_id,
                             v_start_utc, name, phone, email))

  -- 7: serialize only after the key is trustworthy
  perform pg_advisory_xact_lock(
      hashtextextended('booking:' || v_clinic_id::text || ':' || v_key_hash, 0))

  -- 8: replay
  select request_hash, response_json, status_code
    from public.idempotency_keys
   where scope = 'clinic:' || v_clinic_id and key = 'booking:' || v_key_hash
  if found:
      if request_hash <> v_hash: raise CF001
      return response_json, status_code

  -- 9-10: patient identifiers (deterministic order)
  lock_patient_identifiers(v_clinic_id, canonical_phone, canonical_email)
  v_patient_id := match_or_create_patient(...)          -- CF005 on conflict

  -- 11: slot authority
  v_branch := unique_branch_for_instant(v_clinic_id, v_start_utc, doctor, service)
                                                       -- CF002 / CF004

  -- 12-14: writes, then idempotency insert with ON CONFLICT DO NOTHING
  -- 15: return D-Q5 projection
```

### 5.6 Invariants and tests

| ID | Invariant |
|---|---|
| I-2.1 | The booking advisory-lock key is a function of the **server-resolved** clinic id and the hashed idempotency key only. |
| I-2.2 | No lock of any kind is acquired before step 3 completes. |
| I-2.3 | The canonical `start_at` and the request hash are computed after step 3 and before step 7. |
| I-2.4 | Every lock is transaction-scoped; a session-level advisory lock appears nowhere in the design. |
| I-2.5 | Replay performs zero writes and is scoped to the same resolved clinic id. |
| I-2.6 | The lock is acquired even when no idempotency row exists (the 0.9C D-06 failure mode). |

| Test | Specification | Status |
|---|---|---|
| NT-21 | Request with a valid slug for clinic A plus forged clinic/branch identifiers in the body: F22 must ignore them, lock on A's id, and write only in A. | `SPECIFIED — NOT EXECUTED` |
| NT-22 | Nonexistent/inactive slug: F22 must fail before any advisory lock; `pg_locks` shows no booking key held by the session. | `SPECIFIED — NOT EXECUTED` |
| NT-23 | Two different slugs (clinics A and B) with the same raw idempotency key: two independent bookings, no shared lock contention, two idempotency rows in different scopes. | `SPECIFIED — NOT EXECUTED` |
| NT-24 | Naive `start_at` at a spring-forward gap or fall-back overlap: rejected `CF006`, no lock, no rows. | `SPECIFIED — NOT EXECUTED` |

### 5.7 Residual

Branch ambiguity remains `OD-11` (fail closed `CF004`). This correction does not change it: branch derivation happens at step 11, after the slot engine, and still never guesses.

---

## 6. Finding 3 — patient deduplication across phone and email

### 6.1 What 0.9D specifies, and why it is insufficient

`VERIFIED IN 0.9D`, §7.5 step 5:

> "Normalize patient fields; **patient advisory lock** on `('patient:'||clinic_id||':'||coalesce(normalized_phone, lower(email)))`"

`VERIFIED IN 0.9D`, §7.5 step 6:

> "`SELECT` existing patient by user? (none), phone, email, oldest first, `FOR UPDATE` — Same semantics as `find_or_create_patient`"

`VERIFIED IN SOURCE`, `backend/app/services/patients.py`:

- `find_patient` matches with `OR`: `user_id = ? OR phone = ? OR email = ?`, filters `clinic_id` and `is_active`, orders by `created_at`, returns the first row. It takes no lock.
- `find_or_create_patient` backfills `email`/`phone` on the selected row when the existing field is empty.
- `normalize_phone` strips everything except digits and `+`; email is trimmed and lower-cased.
- `patients` has **no unique constraint** on `(clinic_id, phone)` or `(clinic_id, email)`; only non-unique indexes `ix_patient_clinic_phone` and the name index. `VERIFIED IN SOURCE`, `backend/app/models/catalog.py:27-39`.

There are five distinct defects:

| # | Defect | Consequence |
|---|---|---|
| 3a | The lock key uses `coalesce(phone, email)`, so a request with **both** identifiers locks only the phone namespace, while a request with **email only** locks the email namespace | Two requests for the same person take different locks and can both create |
| 3b | A request with phone + email and a request with the same email + a *different* phone share no lock | Same |
| 3c | `FOR UPDATE` on a row that does not exist locks nothing | The 0.9C D-06 failure mode, repeated at the patient level |
| 3d | `OR` matching with "oldest first" silently resolves a conflict: if the phone belongs to patient A and the email to patient B, the older row wins and the other identifier is ignored | Two real people can be merged into one record, or one person's identifier is attached to the wrong record |
| 3e | Backfill mutates `email`/`phone` on a matched row without checking whether the other identifier belongs to a different patient | Under concurrency, an identifier can move between records |

Defect 3d is the serious one. It is a **privacy and record-integrity** failure, not merely a duplicate-creation race.

### 6.2 Canonicalization (must be shared by match, lock and hash)

| Field | Canonical form | Reject when |
|---|---|---|
| Phone | `+` prefix preserved if present, then digits only; empty → `NULL` | Result has fewer than 6 or more than 20 digits |
| Email | `lower(trim(email))`; empty → `NULL` | No single `@` or length > 320 |
| Name | `trim` and collapse internal whitespace; preserve case | Empty or > 160 |

If **both** phone and email are absent, F22 rejects with `22023`: a public booking without any contact identifier cannot be deduplicated or confirmed. This is a validation rule, not a `D-Q5` field change.

### 6.3 Identifier lock set

1. Build the set `L` of supplied canonical identifiers: `{('phone', v_phone)}` and/or `{('email', v_email)}`.
2. Project each to a text key: `'patient:' || v_clinic_id::text || ':' || kind || ':' || value`.
3. Sort `L` by the **full key text, ascending** (byte order). This is the deterministic order. Sorting by kind first is also deterministic, but the full-key sort is simpler to assert and is the rule here.
4. For each key in order: `PERFORM pg_advisory_xact_lock(hashtextextended(key, 0));`
5. Deduplicate identical keys (cannot occur with a set, but assert it).

Why both locks: the match predicate is a disjunction, so serialization must cover the **union** of the identifiers that can cause a match. Locking one is not enough. Why sorted: two concurrent requests that supply the same two identifiers in opposite order must acquire in the same order, or they deadlock. Why transaction-scoped: a session lock would survive the pooled request.

**No row lock is used for a patient that does not exist.** `FOR UPDATE` is retained only when a candidate row has actually been selected, and even then it is a re-validation aid, not the serializer.

### 6.4 Match algorithm

After the identifier locks:

1. `A := SELECT ... WHERE clinic_id = v_clinic_id AND is_active AND phone = v_phone ORDER BY created_at, id` (empty if no phone).
2. `B := SELECT ... WHERE clinic_id = v_clinic_id AND is_active AND email = v_email ORDER BY created_at, id` (empty if no email).
3. `C := A ∪ B` by patient id.
4. If `C` is empty → create (6.5).
5. If `C` has exactly one row → that is the patient. Re-select it `FOR UPDATE` and re-verify the identifiers before any write.
6. If `C` has more than one row → fail closed `CF005` (`PATIENT_IDENTIFIER_CONFLICT`, HTTP `409`), **no write, no merge, no choice**.
7. If a single row is selected but the *other* supplied identifier already belongs to a different active row → also `CF005`.

The current "oldest first" tie-break is **removed** for the public path. Ordering may remain in the query for stable diagnostics, but it must never decide identity.

### 6.5 Creation and backfill

- Create only when `C` is empty, under the same locks: allocate `P-####` from `clinic_counters`, insert `patients (clinic_id, patient_number, full_name, phone, email, is_active)`, `user_id = NULL`, then flush.
- Backfill is allowed only for the selected patient, only for a `NULL` field, and only if that canonical identifier is not held by any other active row in the clinic (re-check under the locks). Otherwise `CF005`.
- Never overwrite a non-null identifier. Never change `user_id` on the public path.
- No `ensure_patient_membership` call: an anonymous booking has no user.

### 6.6 Honest limitation

If two requests carry **disjoint** identifier sets that are not yet linked in the database (request A: phone only; request B: email only, same person), no lock or match rule can know they are the same person. Two patient records may be created. This is a data-model limitation, not a concurrency bug, and it is **not** claimed as fixed. It is bounded by `OD-12` (auto-attach policy) and would require either an identity-verification step or a clinic-level uniqueness policy, both of which are product decisions.

Likewise, staff-side `create_patient` does not use these locks. Records created through the staff UI can still duplicate a public record. The public path is now internally serialized; it is not a global deduplication service. This residual is recorded in §20.5.

### 6.7 Invariants and tests

| ID | Invariant |
|---|---|
| I-3.1 | Every supplied canonical identifier is locked before any patient read that can influence a write. |
| I-3.2 | Lock acquisition order is deterministic (full key text ascending). |
| I-3.3 | The match predicate used for locking is a superset of the predicate used for matching. |
| I-3.4 | No transformation of a patient row (merge, overwrite, identifier move) occurs on conflict; the request fails closed. |
| I-3.5 | Only the public path is covered; staff paths are explicitly out of scope and recorded. |

| Test | Specification | Status |
|---|---|---|
| NT-25 | Two concurrent bookings with the **same phone** but different emails and different idempotency keys: exactly one patient row; two appointments linked to it. | `SPECIFIED — NOT EXECUTED` |
| NT-26 | Phone belongs to patient A, email to patient B: `CF005`, `409`, zero patient/appointment/invoice/idempotency writes; neither record mutated. | `SPECIFIED — NOT EXECUTED` |
| NT-27 | Existing patient matched by phone with `email IS NULL`; request supplies a free email → email attached once. Same request against an email already held by another patient → `CF005`. | `SPECIFIED — NOT EXECUTED` |
| NT-28 | Concurrent requests `(phone X, email Y)` and `(email Y, phone X)` complete without deadlock (sorted locks) and produce at most one patient. | `SPECIFIED — NOT EXECUTED` |
| NT-29 | Existing duplicate rows for the same phone (created by a staff path): public booking fails `CF005`, does not pick the oldest. | `SPECIFIED — NOT EXECUTED` |

### 6.8 Why not add a unique index now

A partial unique index on `(clinic_id, phone)` and `(clinic_id, email)` would be a schema change, and it cannot be applied to existing data without a reconciliation decision (which duplicate wins, whose identifier is cleared). That is out of scope for a documentation correction and would require its own authorized migration, data audit and rollback plan. Until then the control is: serialized public path + fail-closed conflict + the residual in §6.6. The absence of the index must not be described as "duplicates are impossible".

---

## 7. Finding 4 — legacy auth outbox cleanup and worker allowlist gating

### 7.1 What the source actually does

`VERIFIED IN SOURCE`:

1. `POST /forgot-password` calls `enqueue_email(..., body=f"...?token={token}...", kind="password_reset", dedupe_key=auth_token_dedupe_key("password_reset", user.id, token))`. The **raw token is in `notification_outbox.body`**.
2. `POST /resend-verification` does the same with `kind="email_verification"`.
3. `notification_outbox.kind` is `String(60)` with **no enum type and no check constraint** (`backend/app/models/platform.py:48-73`). Any string can be stored.
4. `process_outbox` selects **all** rows with `status='pending'` and `scheduled_at <= now()`, with **no `kind` filter**, then calls `sender.send(row.recipient_email, row.subject, row.body)`. A legacy auth row is therefore delivered, retried up to five times, and its body is passed to the mail provider.
5. `backend/app/worker.py` imports `SessionLocal` and `engine` — the **runtime** DSN — and uses a cluster-wide advisory lock (`LOCK_KEY = 741_852_963`) but no tenant or auth context.
6. The Python enum `NotificationType` uses `appointment_booked` / `payment_received`, while the service code emits `appointment_confirmed` / `payment_receipt`. Because the column is free text, the enum is not a reliable allowlist.

`VERIFIED IN 0.9D`: §13.7 forbids **new** raw-token rows and §15.2 proposes a function-only worker surface, but neither (a) removes rows already written, nor (b) restricts the claim by `kind`. AF-14 and AF-15 therefore remain open in code. This correction adds the missing controls.

### 7.2 Control A — stop new writes (already required, restated)

- No `notification_outbox` row may be written for `password_reset`, `email_verification`, any invitation, magic link, one-time code or any future kind whose body contains a bearer secret.
- Auth mail is delivered synchronously from process memory after the token-issuing function commits (`0.9D` §13.7; `OD-18`).
- If delivery fails, the API returns the generic success message; the user can request another link. No persisted retry contains the secret.
- The secret is never written to `dedupe_key`, `last_error`, audit meta, application logs, traces or error bodies.

This control is `PROPOSED`; the source still writes the secret today.

### 7.3 Control B — purge and verify legacy rows before activation

The purge is a **one-shot maintenance operation**, run by the migration/owner credential (never the worker, never the runtime API), with a backup/PITR marker and explicit owner authorization. It is `BLOCKED` until authorized and is part of `OD-18`/`OD-13`.

**Step 1 — Inventory (read-only).** Capture, as redacted counts only:

```sql
-- SPECIFICATION ONLY - NOT EXECUTED
SELECT kind, status, count(*)
  FROM public.notification_outbox
 GROUP BY kind, status ORDER BY 1,2;

SELECT count(*) AS suspicious_body
  FROM public.notification_outbox
 WHERE body ~* '(token=|reset-password|verify-email)';
```

**Step 2 — Quiesce.** Stop every worker and scheduler; confirm no process holds the worker advisory lock.

**Step 3 — Neutralize pending/sending/failed auth rows.** Delete them. A tombstone is not sufficient if it retains the body. Record only the count and the `kind` values.

```sql
-- SPECIFICATION ONLY - NOT EXECUTED
DELETE FROM public.notification_outbox
 WHERE kind IN ('password_reset','email_verification')
    OR body ~* '(reset-password\?token=|verify-email\?token=)';
```

**Step 4 — Redact delivered rows.** For `status='sent'` rows matching the same predicate, redact `subject` and `body` in place; keep `sent_at` for audit.

```sql
-- SPECIFICATION ONLY - NOT EXECUTED
UPDATE public.notification_outbox
   SET subject = '[redacted:auth-secret]',
       body    = '[redacted:auth-secret]',
       last_error = NULL
 WHERE status = 'sent'
   AND (kind IN ('password_reset','email_verification')
        OR body ~* '(reset-password\?token=|verify-email\?token=)');
```

**Step 5 — Rotate.** Deleting the row does not remove the secret from base backups, WAL archives or PITR. The only true mitigation is to invalidate every token issued before T0 (`OD-13`) and force re-request. Redaction without rotation is reported as **incomplete**.

**Step 6 — Verify.** The predicate must return zero; a second scan must find no `token=` pattern in any `body` still present. Capture the counts before/after. A non-zero result blocks worker activation.

**Step 7 — Re-verify after activation.** Run the same read-only verification on the first worker tick and daily until the backup retention window has passed.

### 7.4 Control C — claim allowlist

`app.worker_claim_outbox(p_limit)` must obey all of the following:

| Rule | Requirement |
|---|---|
| Default deny | Only `kind = ANY (v_allowlist)` is claimable. An empty or unknown allowlist yields zero rows — never "all". |
| Pin the list | The allowlist is a constant inside the definer function body. It is **not** a function parameter, a table lookup the worker can write, or an environment variable the worker controls. |
| Exclude auth kinds | The allowlist and the denylist are asserted disjoint at function creation. Any overlap aborts the migration. |
| Explicit denylist | `password_reset`, `email_verification` and any kind matching `%reset%`, `%verif%`, `%invite%`, `%magic%`, `%otp%`, `%token%` are never claimable. The denylist is a defence in depth; the allowlist is the primary control. |
| Return only allowlisted rows | The row set is filtered before `FOR UPDATE SKIP LOCKED`, so an auth row is not even locked. |
| No secret in errors | `worker_complete_outbox` stores only a static reason code, never the provider response or the body. |
| Tenant filter | Worker functions bypass RLS by definer ownership; they must still filter by the row's own `clinic_id` where the kind is tenant-scoped. |

The exact allowlist values must be captured from the deployed data (`SELECT DISTINCT kind`, `BLOCKED` under `OD-5`), not from the Python enum, because the enum and the emitted strings already disagree. The design's minimum set is the non-secret notification kinds actually emitted by the application (`appointment_confirmed`, `appointment_cancelled`, `appointment_rescheduled`, `payment_receipt`, and any reminder kind that contains no secret). `system` is **unclassified** and therefore excluded until the owner classifies it.

### 7.5 Control D — activation gate (ordered, fail-closed)

Worker activation is refused unless **all** of the following are evidenced:

| # | Gate | Evidence |
|---|---|---|
| G-4.1 | `OD-18` chosen and the synchronous auth-mail path implemented | Code review record; no auth enqueue remains |
| G-4.2 | Legacy inventory captured and purge complete | Before/after counts; zero rows matching the predicate |
| G-4.3 | Pre-T0 tokens invalidated (`OD-13`) | Token-table count and cutover record |
| G-4.4 | Allowlist deployed in the definer claim function | Function body + catalog check |
| G-4.5 | Allowlist/denylist disjointness assertion passes | Migration output |
| G-4.6 | Worker uses a separate role/DSN with zero table grants (`OD-17`) | Role flags and grant query |
| G-4.7 | Synthetic auth row is never claimed | NT-30 transcript |
| G-4.8 | Empty allowlist yields zero claims | NT-32 transcript |

Any gate that is unmet keeps the worker `BLOCKED`. There is no "start the worker and see" mode.

### 7.6 Tests

| Test | Specification | Status |
|---|---|---|
| NT-30 | Owner inserts a synthetic `kind='password_reset'` pending row. Worker runs one tick. Row is untouched (`status='pending'`, same body) and no mail is sent. | `SPECIFIED — NOT EXECUTED` |
| NT-31 | Purge predicate executed on a fixture containing auth rows in every status, plus a non-auth row whose body contains a token-like URL: all matching rows are deleted/redacted; the non-auth clean row is untouched. | `SPECIFIED — NOT EXECUTED` |
| NT-32 | Empty allowlist: `worker_claim_outbox` returns zero rows and does not lock any row. | `SPECIFIED — NOT EXECUTED` |
| NT-33 | New forgot/reset/verify/resend flow: no `notification_outbox` row is created; the raw token appears in no outbox body, log line, trace or error. | `SPECIFIED — NOT EXECUTED` |
| NT-34 | Non-auth notification still flows: an appointment confirmation is claimed, sent, and marked `sent` exactly once. | `SPECIFIED — NOT EXECUTED` |

### 7.7 Residuals

1. **Backups/PITR** may retain a pre-purge secret until the retention window expires. Rotation (`OD-13`) is the mitigation; the residual is not closed by deletion.
2. **Current worker DSN is the runtime DSN** and the runtime role can read `notification_outbox`. Until `OD-17`, a runtime compromise can read any non-auth body and any *legacy* auth body not yet purged. This is why purge precedes activation.
3. **The `kind` column has no constraint.** The allowlist lives in the function, so a future writer can still insert an auth kind; it simply becomes unclaimable. A schema-level check constraint is recommended but is a migration and is out of scope here.

---

## 8. Finding 5 — DST policy and slot-engine parity

### 8.1 What the source does

`VERIFIED IN SOURCE`, `backend/app/core/time.py`:

- `combine_local(day, clock, tz)` does `naive.replace(tzinfo=zone, fold=0)`, converts to UTC and back. A **nonexistent** local time (spring-forward gap) is normalized **forward** to the first valid instant; an **ambiguous** local time (fall-back overlap) resolves to `fold=0`.
- `is_nonexistent_local` compares the round-trip wall clock with the input.

`VERIFIED IN SOURCE`, `backend/app/services/availability.py`:

- `generate_slots` iterates local days, builds windows with `combine_local(day, start_time)` and `combine_local(day, end_time)`, and **skips the whole schedule** when `is_nonexistent_local(day, start_time)` is true.
- It does **not** test `end_time` for nonexistence. A window whose end falls in the gap is silently shortened/extended by the round-trip.
- `extra` exceptions use raw `timestamptz` bounds clipped to the local day.
- `normalize_requested_start` resolves a **naive** booking input with `combine_local` (silent forward normalization) and converts an aware input with `astimezone(UTC)`.
- `bookable_slot` requires **exact instant equality** between the requested instant and a generated slot.
- Range bounds use `combine_local(start_date, 00:00)` and `combine_local(end_date + 1, 00:00)`.

`VERIFIED IN 0.9D`, §7.3:

- Windows are `(day + start_time) AT TIME ZONE tz` … `(day + end_time) AT TIME ZONE tz`.
- There is no nonexistent/ambiguous rule, no `fold`, no skip, and no statement about how a naive booking instant is resolved.
- §7.3 claims the algorithm "mirrors `generate_slots` (E-21) **exactly**".

### 8.2 The parity failures

| # | Divergence | Effect |
|---|---|---|
| 5a | Python skips a window whose **start** is nonexistent; SQL `AT TIME ZONE` normalizes it forward and still offers it | F21 offers a slot that the staff engine does not; a booking can land at a wall-clock time that does not exist |
| 5b | Python does not skip a nonexistent **end**; both engines normalize | The window length silently changes; no rule states whether that is allowed |
| 5c | Python pins ambiguity to `fold=0`; PostgreSQL `AT TIME ZONE` applies its own documented ambiguity rule, which is not guaranteed to equal `fold=0` | In a fall-back overlap the two engines can select different instants for the same local window |
| 5d | Python **normalizes** a naive booking input forward; 0.9D has no rule | A patient selecting 02:30 on a spring-forward day can be booked at 03:30 without notice |
| 5e | Range boundaries at local midnight are also resolved by `combine_local`; some zones transition at midnight | A date-range edge can be off by an hour |
| 5f | `local_label` is rendered from the instant in the clinic zone in Python; 0.9D says "rendered in the clinic timezone" but does not pin the formatting/rounding for a normalized or ambiguous time | Two labels can describe the same instant, or one label can describe two instants |

"Mirrors exactly" is therefore **not true today**. It is an assertion, not a specification.

### 8.3 Canonical policy `P-DST` (normative)

| Rule | Requirement |
|---|---|
| P-DST-1 | Every persisted or transported instant is UTC `timestamptz` (or an RFC 3339 string with an explicit offset). Local wall clock is a render-time projection only. |
| P-DST-2 | A recurring schedule window is resolved from `(local_date, local_time, clinic_tz)` by one shared resolver. If either boundary is **nonexistent**, the window is **skipped**. |
| P-DST-3 | If either boundary is **ambiguous**, the window is **skipped**. The engine does not choose a `fold` and does not emit two overlapping windows. |
| P-DST-4 | Slot candidates are generated by adding `k × granularity` in UTC from the resolved window start. No candidate arithmetic is performed in local civil time. |
| P-DST-5 | A client-supplied `start_at` with an explicit offset is authoritative and is matched by **instant equality**. A naive `start_at` is resolved by the same resolver; if the local time is nonexistent or ambiguous, the request is rejected `422 CF006` (`LOCAL_TIME_INVALID`). It is never silently normalized. |
| P-DST-6 | The local label is produced from the UTC instant in `clinic_tz` with a single documented format. No label is produced from the database server timezone or the process default zone. |
| P-DST-7 | `extra` schedule exceptions carry `timestamptz` and are clipped to the local day; they are not re-resolved as civil times. |
| P-DST-8 | Skipping is observable: each skipped window increments a counter keyed by `(clinic_id, local_date, reason)`. Silence is not allowed, because a whole clinic day can disappear. |

Why skip rather than guess: a clinic loses at most one hour of bookable slots on two days per year in DST zones, and never books a patient at a time that does not exist or at an instant the patient did not choose. This is consistent with 0.9D §7.1 principle 5 ("no ambiguity is resolved by guessing"). The alternative — enumerate both occurrences of an ambiguous boundary — is deterministic but produces two slots with the same local label, which is a worse user-facing failure. It is recorded as a rejected alternative, not as a silent default.

### 8.4 One engine, one oracle

1. F21 and F22 both call `app_private.public_slots(p_context, p_from, p_to)`. Neither re-implements scheduling, and F22 does not trust a slot supplied by the client.
2. `generate_slots` is the **reference oracle** for parity only until the SQL helper is implemented. It is not a second production path for public booking.
3. The parity harness compares, for every vector: exact UTC `start_at`/`end_at`, `branch_id`, `local_label`, ordering and de-duplication. A single differing instant fails the build.
4. The parity harness is `SPECIFIED — NOT EXECUTED`. No parity is claimed today.

### 8.5 Parity matrix (`SPECIFIED — NOT EXECUTED`)

| Zone | Transition under test | Cases |
|---|---|---|
| `UTC` | none | Baseline; no drift |
| `America/New_York` | 2026-03-08 02:00 gap; 2026-11-01 02:00 overlap | Window starting in gap; window ending in gap; window spanning gap; window in overlap; naive booking at each boundary |
| `Europe/Berlin` | 2026-03-29 gap; 2026-10-25 overlap | Same set |
| `Australia/Lord_Howe` | 30-minute DST shift | Partial-hour window behavior |
| `Asia/Kathmandu` | +05:45, no DST | Offset correctness, label formatting |
| `Pacific/Chatham` | +12:45 / +13:45 | Offset plus DST |
| `America/Santiago` | midnight transition | Range boundary at local midnight |

Each vector is run through both engines and compared field by field. Tests: NT-36 (F21/F22 parity), NT-37 (naive gap/overlap booking `CF006`), NT-38 (skipped-window counter), NT-39 (label rendering). All `SPECIFIED — NOT EXECUTED`.

### 8.6 Residual

The current Python engine does **not** implement P-DST-2/3/5: it normalizes a nonexistent start by skipping the window (partly consistent) but normalizes a nonexistent end and a naive booking input, and pins ambiguity with `fold=0` (no equivalent rule in SQL). Reconciling it is future, authorized code work. Until then the public path must use the SQL helper and the parity harness must be expected to fail. This is recorded, not hidden.

---

## 9. Finding 6 — the F16 lock-order invariant

### 9.1 What 0.9D says

`VERIFIED IN 0.9D`, §5.7:

> **Global lock order:** `users` → `auth_sessions` → `auth_tokens` → `app_private.*`. No function may take a later lock and then wait for an earlier one.

`VERIFIED IN 0.9D`, §13.2/§13.4/§13.5 and §5.4–§5.7:

| Function | Locks, in order |
|---|---|
| F9 create session | `users FOR SHARE` → insert `auth_sessions` → insert `auth_session_context` |
| F7 rotate | `users FOR SHARE` → update `auth_sessions` → delete/insert `auth_session_context` |
| F8 logout | update `auth_sessions` → delete `auth_session_context` (no `users` lock) |
| F16 consume reset | `users FOR UPDATE` → update/consume `auth_tokens` → update **all** `auth_sessions` → delete context rows |
| F17 consume verify | `users FOR UPDATE` → update `auth_tokens` → update `users.is_verified` |
| F18 revoke all | `users FOR UPDATE` → update `auth_sessions` → delete context rows |
| F24 issue token | `users FOR SHARE` → invalidate prior `auth_tokens` → insert token |

F16 is `users → auth_tokens → auth_sessions → context`, which **inverts** the stated `auth_sessions → auth_tokens` order. The document simultaneously asserts a total order and specifies a function that violates it.

### 9.2 Why a single total order is the wrong model

The tables are not peers. Every session and token row belongs to exactly one user, and the FK enforces that on insert. Once a transaction holds the user row exclusively, no other auth transaction for that user can cross the user gate; the order among that user's dependent rows cannot create a cycle **with another transaction for the same user**. The real invariant is a small **partial order**, not a linear table list.

The correct model has four node classes and one implicit lock source:

| Node | Meaning |
|---|---|
| `U` | the `users` row |
| `T` | an `auth_tokens` row or the token set of that user |
| `S` | an `auth_sessions` row or the session set of that user |
| `C` | an `app_private.auth_session_context` row |
| implicit | FK checks take `FOR KEY SHARE` on the referenced `users` row when inserting `T` or `S`; FK `ON DELETE CASCADE` takes the child lock when deleting `S` |

### 9.3 Declared edges

| Edge | Source |
|---|---|
| `U → T` | F16, F17, F24 |
| `U → S` | F9, F7, F16, F18 (and implicitly every insert of `S` via FK) |
| `T → S` | F16 (token consumed before sessions revoked) |
| `S → C` | F8, F9, F7, F16, F18 (and the FK cascade) |
| entry at `S` without `U` | F8 only |

No function in the specified set takes an edge in the reverse direction. In particular:

- No function acquires `U` after holding `T`, `S` or `C`. This is **enforced by the FK**: inserting `T` or `S` requires a `KEY SHARE` on `U`, so the row is already held; and no `UPDATE`/`DELETE` in these functions targets `users` after a session/token write.
- No function takes `S → T`. F7 and F9 do not touch `auth_tokens` at all. F16 is the only function that touches both, and it takes `T` first.
- No function takes `C → S`. Context rows are only inserted/deleted after their session is held.
- F8 is the only `S`-entry function; it acquires no later `U`, so it cannot close a cycle with `U → S`.

A cycle would require an edge `X → Y` where `Y` precedes `X` in the topological order `U < T < S < C`. The table above contains none. That is an **enumerated proof over the specified function set**; it is not a claim about functions that do not exist yet.

### 9.4 Normative lock rules (replace §5.7's total order)

| Rule | Statement |
|---|---|
| L-1 | Any auth transaction that touches per-user rows must acquire `U` before `T`, `S` or `C`, unless it is a pure `S`/`C` operation entered from a session id or token hash (F8). |
| L-2 | After acquiring `T`, `S` or `C`, a transaction must never acquire `U`. |
| L-3 | Within a user, `T` precedes `S` when both are touched. |
| L-4 | `C` is touched only after its `S` is held. |
| L-5 | F8 takes `S` then `C` and must not touch `U`; if a future logout needs the user row for audit, it must take `U` **first**, changing the function shape, not the lock order. |
| L-6 | No session-level advisory lock is used. Advisory locks are a separate domain (§13.3) and are never mixed with auth row locks in one transaction. |
| L-7 | Any future auth function must publish its edge set before implementation and re-run the acyclicity check. |

With L-1…L-7, F16 is **consistent** as designed (`U → T → S → C`). The correction is to the document's stated total order, not to F16's body. F18 (`U → S → C`) and F9/F7 (`U → S → C`) skip `T`, which is allowed: an omitted node is not an inverted edge.

### 9.5 Tests

| Test | Specification | Status |
|---|---|---|
| NT-40 | Concurrent matrix: F7 vs F16, F9 vs F16, F8 vs F16, F18 vs F7, F17 vs F9 for the same user. Assert no `40P01`, each function reaches its specified terminal state, and the user/session/context counts are correct. | `SPECIFIED — NOT EXECUTED` |
| NT-41 | Static inspection: every lock/`UPDATE`/`DELETE` in F7/F8/F9/F16/F17/F18/F24 maps to a declared edge; an undeclared reverse edge fails the review. | `SPECIFIED — NOT EXECUTED` |
| NT-42 | FK-lock check: inserting a session/token for an inactive or absent user fails/returns without leaving an orphan; the implicit `KEY SHARE` appears in `pg_locks` while the insert is open. | `SPECIFIED — NOT EXECUTED` |

---

## 10. Finding 7 — O11, `OD-16`, G2 and Stage 5

### 10.1 O11, verbatim basis

`VERIFIED IN 0.09`, §5.11:

| Field | Content |
|---|---|
| Decision | `O11` (covers `D-Q10`) |
| Classification | "Class A — mandatory before Phase 1 (ratification); implementation deferred to **Stage 5**" |
| Question | "Do you approve deferring `FORCE ROW LEVEL SECURITY` to **Stage 5** rather than enabling it in the Phase 1 release?" |
| Owner response | **`APPROVE` (2026-11-08)** — "ratifies the deferral to **Stage 5** with exactly four prerequisites: all Phase 1 tests pass; the definer ownership matrix is stable; the migration/seeding role is documented; a disposable-database round-trip proves maintenance still works. No additional prerequisites were added." |

`VERIFIED IN 0.09`, §14.5, the owner's exact wording:

> I recommend accepting the four stated prerequisites without adding more:
> 1. All Phase 1 tests pass.
> 2. The definer ownership matrix is stable.
> 3. The migration/seeding role is documented.
> 4. A disposable-database round-trip proves maintenance still works.

§14.5 also records: "Effect on G2 — **Unchanged — `PARTIAL`.** The Stage 5 prerequisites are not G2 evidence and none was executed."

### 10.2 What 0.9D says

`VERIFIED IN 0.9D`, three places:

| Location | Text |
|---|---|
| §12.4 | "`FORCE RLS` … is **deferred** … for **G2**" |
| §18 AF-04 | "`FORCE RLS` deferred to **G2**" |
| §19.2 `OD-16` | "Defer to **G2** with a separate design" |

0.9D also states, correctly, that `FORCE RLS` is not required to close D-01–D-17 and that the release invariant is role separation.

### 10.3 Equivalence analysis

| Question | Answer | Basis |
|---|---|---|
| Is G2 a milestone in which `FORCE RLS` is implemented? | **No.** G2 is the security gate whose status is `PARTIAL`; `O10` and `O12` are "G2-only" evidence items, and `O9` records that G2's policy-count question is resolved at G2. | `0_09` §14.5, §14.9; tracker gate status |
| Is Stage 5 the `FORCE RLS` implementation? | **Yes.** O11's question, classification and owner response all say implementation is deferred to Stage 5. | `0_09` §5.11, §14.5 |
| Does `0_09` state that G2 and Stage 5 are the same milestone? | **No.** No sentence equates them, and §14.5 explicitly separates them: the Stage 5 prerequisites "are not G2 evidence". | `0_09` §14.5 |
| If `FORCE RLS` were deferred only to G2, would that be earlier or later than Stage 5? | **Earlier.** G2 is the gate that can close on Phase 1 evidence; Stage 5 is a later implementation stage. | `0_09` §5.11 (Stage 5), §14.5 (G2 `PARTIAL`) |
| Is 0.9D's wording therefore consistent with O11? | **No.** It substitutes a different, earlier gate and contradicts "not G2 evidence". | `VERIFIED IN 0.9D` §12.4/§19.2 vs `VERIFIED IN 0.09` §14.5 |

**Conclusion:** G2 ≡ Stage 5 is **not established**. Because the equivalence cannot be proved from the source, the disposition required by the correction mandate is **`NEEDS OWNER DECISION`**, recorded on `OD-16` (its subject is unchanged: `FORCE RLS` adoption).

### 10.4 Corrected disposition

1. **O11 is preserved exactly.** `FORCE RLS` implementation remains deferred to **Stage 5**, with the four prerequisites verbatim and no additions.
2. **The four prerequisites are preserved** and are not moved to G2. They are Stage 5 prerequisites.
3. 0.9D's "defer to G2" is **corrected in text** to "defer to Stage 5, per O11" everywhere the correction layer governs. 0.9D itself is not edited.
4. `OD-16` remains an open owner decision **only** on the equivalence question: does the owner intend an *additional* G2 evidence item for `FORCE RLS`? The recommendation is **no** — O11 says the Stage 5 prerequisites are not G2 evidence, and G2 already has its own item set.
5. Phase 1 is unaffected either way: it relies on role separation, and `FORCE RLS` is not a Phase 1 deliverable in any reading of O11.

### 10.5 Prerequisite verification (`SPECIFIED — NOT EXECUTED` / `BLOCKED`)

| ID | Prerequisite (verbatim) | Current evidence | Status |
|---|---|---|---|
| P-O11-1 | "All Phase 1 tests pass." | No Phase 1 test has been written or run; the twenty NT rows in 0.9D are `NOT RUN` and the rows here are `SPECIFIED — NOT EXECUTED`. | `BLOCKED` |
| P-O11-2 | "The definer ownership matrix is stable." | Matrix is designed (0.9D Appendix C); live `proowner`/`prosecdef` values are `BLOCKED` (`OD-5`). | `BLOCKED` |
| P-O11-3 | "The migration/seeding role is documented." | `OD-9` is open; the migration DSN and one-shot job are `PROPOSED`. | `NEEDS OWNER DECISION` |
| P-O11-4 | "A disposable-database round-trip proves maintenance still works." | `OD-5` not authorized; no round-trip run. | `BLOCKED` |

None of the four is satisfied. Therefore `FORCE RLS` cannot be enabled, and no claim of Stage 5 readiness is made.

### 10.6 What would change the disposition

If the owner records that G2 and Stage 5 are one milestone (or that `FORCE RLS` is additionally a G2 evidence item), `OD-16` is answered and the wording is updated in a later correction. Until then, `NEEDS OWNER DECISION` stands. This document does not infer the answer from silence.

---

## 11. Updated public booking sequence

### 11.1 Request path (public principal, no user)

```
client
  │  POST /api/v1/public/clinics/{slug}/bookings   (bearer absent; cf_ctx absent)
  ▼
FastAPI public route  ── uses DATABASE_PUBLIC_URL (clinicflow_public) ──┐
  │  1. validate transport shape; no tenant identifiers accepted        │
  │  2. per-request nonce                                               │
  ▼                                                                     │
F10b(slug)  ── active clinic profile, approved fields only ─────────────┤
  │  zero rows → 404                                                    │
  ▼                                                                     │
F19(resolved_clinic_id, nonce) ── active check + public ledger row ─────┤
  │  failure → 503/404, no ledger row                                   │
  ▼                                                                     │
F21 or F22 (each re-resolves the slug; never trusts client clinic)      │
  │                                                                     │
  ▼                                                                     │
end_request_context() ── delete ledger row; commit; return connection ──┘
```

Rules carried forward from 0.9D and unchanged:

- `clinicflow_public` has **zero** table/sequence grants and is a member of nothing.
- The client never supplies `clinic_id`, `branch_id`, `patient_id` or `user_id`.
- The public route fails closed if the ledger setter fails; it never falls back to the runtime DSN.
- `DATABASE_PUBLIC_URL` empty → `503`.

### 11.2 F22 internal sequence (normative; replaces 0.9D §7.5 and Appendix A.4)

| # | Step | Lock / transaction state | Failure |
|---|---|---|---|
| 1 | Validate argument presence/types/lengths | — | `22023` |
| 2 | `v_slug := lower(btrim(p_slug))` | — | `22023` |
| 3 | Resolve **active** clinic by slug → `v_clinic_id`, `v_tz`, `v_currency` | — | `42501` |
| 4 | Resolve doctor/service/link/settings inside `v_clinic_id` | — | `42501` |
| 5 | Resolve `p_start_at` to a UTC instant with `v_tz` (P-DST-5) | — | `22023` / `CF006` |
| 6 | Canonicalize patient fields; compute `v_request_hash` | — | `22023` |
| 7 | `pg_advisory_xact_lock('booking:'||v_clinic_id||':'||sha256(key))` | booking lock | — |
| 8 | Idempotency read/replay | booking lock | `CF001` / replay |
| 9 | Lock every supplied patient identifier, sorted | booking + patient locks | — |
| 10 | Match or create patient | same | `CF005` |
| 11 | Generate slots; exact instant; exactly one branch | same | `CF002` / `CF004` |
| 12 | Counter `APT`; appointment; history | + counter/index row locks | `23P01` → `CF002` |
| 13 | Counter `INV`; invoice; items; audit | same | — |
| 14 | Optional non-secret outbox row in a subtransaction | same | swallowed (`OD-4`) |
| 15 | Idempotency insert `ON CONFLICT DO NOTHING`; zero rows → `23505`, retry once | same | retry once |
| 16 | Return `D-Q5` confirmation | commit releases all locks | `201` |

### 11.3 Property table

| Property | Requirement |
|---|---|
| Atomicity | Patient, appointment, history, invoice, items, audit and idempotency commit or roll back together. The optional outbox insert is the only subtransaction. |
| Idempotency | Same key + same canonical request → identical response, zero writes. Same key + different request → `CF001`. |
| Tenant scope | Derived only from the slug; the advisory lock and idempotency scope use the resolved clinic id. |
| Slot authority | The exclusion constraint is the final authority; slot revalidation is a filter, not a lock. |
| Notification | No `notifications` row; outbox only, only when an email exists, never containing a secret. |
| Queue | No queue entry; check-in remains a staff operation. |
| Response | Exactly the `D-Q5` fields; no patient, invoice, queue or internal identifiers beyond `id`. |
| Lock release | Every lock is transaction-scoped; commit/rollback releases it. |

### 11.4 Error codes used by the corrected booking path

| Code | HTTP | Meaning | Write? |
|---|---|---|---|
| `42501` | `404` | Slug not found, clinic inactive, or doctor/service/link not in clinic (no distinction) | No |
| `CF001` | `409` | Idempotency key reused with a different request | No |
| `CF002` | `409` | Slot unavailable (schedule, notice, buffer, exclusion) | No (rolled back) |
| `CF003` | `409` | Public booking disabled for the clinic | No |
| `CF004` | `409` | Branch ambiguity at the requested instant (`OD-11`) | No |
| `CF005` | `409` | Patient identifier conflict; no merge (`OD-12` context) | No |
| `CF006` | `422` | Naive local time is nonexistent or ambiguous | No |
| `22023` | `422` | Malformed/missing argument, including missing idempotency key | No |

`CF005` and `CF006` are new static codes introduced by this correction. They do not reuse a `D-Q5` response field and do not alter the success contract.

---

## 12. Updated authentication lifecycle sequences

All functions in this section are `PROPOSED`. None exists as designed; F1/F2/F7/F8/F9 exist in older forms; F16/F17/F18/F24/F25 do not exist. No step below has been executed.

### 12.1 Login

| # | Step | Principal / engine | Notes |
|---|---|---|---|
| 1 | Read credential by normalized email | `clinicflow_auth`; F1 | No password material leaves the database except the stored hash for verification in the auth service |
| 2 | Verify password (constant-time) | application | Dummy hash for unknown user to equalize timing |
| 3 | `F2(user_id)` record login | auth engine | Updates `last_login_at` only |
| 4 | Generate refresh token + raw context proof (CSPRNG) | application | Proof never logged |
| 5 | `F9(user_id, refresh_hash, context_hash, expiry, ua, ip, …)` | auth engine | Creates `auth_sessions` + `auth_session_context` atomically; returns `(sid, raw_proof)` once |
| 6 | Issue access token with `ver=2`, `sid`, `ctx` | application | Raw proof goes only in the `cf_ctx` cookie |
| 7 | Commit | auth engine | If any step after F9 fails → `F8` revokes the new session; cookies cleared |

Forbidden: runtime fallback if auth is unavailable (`503`); storing the raw proof in the JWT, a log or a response body; issuing `ver=1`.

### 12.2 Refresh / rotation

| # | Step | Notes |
|---|---|---|
| 1 | Read refresh cookie + `cf_ctx`; verify access token shape | Reject missing `sid`/`ctx` |
| 2 | `F7(6-arg)` under `U FOR SHARE` → `S` → `C` | Rotates refresh hash, deletes old context row, inserts new one |
| 3 | Reuse detected | Revokes **all** user sessions and context rows; returns `reused`; `401` |
| 4 | Return new refresh token, new raw proof, new access token | New proof is returned once |

Residual: F7 does not require the **old** proof (`OD-14`). A stolen refresh cookie alone can rotate. This correction does not change it.

### 12.3 Logout

| # | Step | Notes |
|---|---|---|
| 1 | Authenticate the request (access token + `cf_ctx`) | A logout without a valid session is a no-op `204` |
| 2 | `F8(refresh_hash)` | `S` update `revoked_at`, then `C` delete |
| 3 | Clear cookies | `Cache-Control: no-store` |

F8 takes no `U` lock (L-5). It must never acquire one.

### 12.4 Forgot password — `OD-18` synchronous path

| # | Step | Notes |
|---|---|---|
| 1 | Normalize email; `F24(email, 'password_reset', token_hash, expiry)` | `U FOR SHARE`; invalidates prior unused reset tokens; inserts new token; returns `(issued, user_id)` |
| 2 | Commit | Token hash is durable; raw token exists only in process memory |
| 3 | If `issued` and user active: send mail synchronously through the provider adapter | Raw token interpolated into the message in memory only |
| 4 | Return the generic message | Same body and near-constant timing whether or not the account exists |
| 5 | On mail failure: still return the generic message | No outbox row, no retry containing the secret; the user can request again |

Forbidden: `enqueue_email` for an auth kind; writing the raw token to `dedupe_key`; retrying via the persistent outbox.

### 12.5 Reset password

| # | Step | Notes |
|---|---|---|
| 1 | Normalize the presented token; compute hash | Raw token never logged |
| 2 | `F16(token_hash, new_password_hash)` | `U FOR UPDATE` → consume `T` → update password hash → revoke all `S` → delete `C` → audit |
| 3 | Commit | Consume, password change and revocation are one transaction |
| 4 | Return success | No auto-login; the client must authenticate again |

One-time use: a second call returns `used`; expired returns `expired`; unknown returns `invalid`. No session is created by F16.

### 12.6 Verify email

| # | Step | Notes |
|---|---|---|
| 1 | Normalize token; compute hash | — |
| 2 | `F17(token_hash)` | `U FOR UPDATE` → consume `T` → set `is_verified` → audit |
| 3 | Return success | Existing sessions are unaffected |

Verification-before-login remains a product choice (`OD-15`); default stays login-before-verification.

### 12.7 Registration

| # | Step | Notes |
|---|---|---|
| 1 | Validate input; `F25(email, password_hash, full_name, phone)` | Auth-only; `INSERT … WHERE NOT EXISTS`; returns `ok`/`email_taken` |
| 2 | Optional verification mail | Per `OD-15` |
| 3 | Optional login | Normal F9 flow |
| 4 | Clinic linking / patient record | Tenant path **after** the user exists, under an explicit clinic context; never inside F25 |

If `OD-10` is not ratified, runtime retains `INSERT users` and the account-creation residual stays open (AF-18).

### 12.8 Lifecycle invariants

| ID | Invariant |
|---|---|
| A-1 | Consume + effect + revocation are one transaction (F16/F17). |
| A-2 | A token is single-use; reuse is rejected without side effects. |
| A-3 | No raw reset/verification token is persisted anywhere, including the outbox. |
| A-4 | Runtime cannot execute any auth function and holds no `auth_*`/`users` table privilege. |
| A-5 | Auth failure never falls back to the runtime engine. |
| A-6 | Every auth event writes an audit row with no secret material; audit failure aborts the operation. |

---

## 13. Consolidated lock-order rules

### 13.1 Domains

| Domain | Locks | Members |
|---|---|---|
| D1 — auth row locks | `U`, `T`, `S`, `C` | F1–F9, F16–F18, F24, F25, `begin_request_context` |
| D2 — tenant row locks | `patients`, `appointments`, `clinic_counters`, `invoices`, `invoice_items`, `audit_logs`, `idempotency_keys` | staff flows, F22 |
| D3 — advisory locks | `(namespace, key)` | booking key, patient identifiers, worker tick, cleanup jobs |
| D4 — exclusion constraints | GiST range exclusion on `appointments` | F22, staff booking |

### 13.2 Rules

| Rule | Statement |
|---|---|
| LR-1 | D1 follows §9.3: `U → T → S → C`; no reverse edge; F8 enters at `S`. |
| LR-2 | D2 follows table order `patients → clinic_counters → appointments → appointment_status_history → invoices → invoice_items → audit_logs → idempotency_keys` where a transaction touches more than one. The exclusion constraint is checked at insert time and is not a lock to be acquired. |
| LR-3 | D3 acquisition order inside a request: booking key (if any) → patient identifiers (sorted) → worker/cleanup key (never in the same request). Advisory keys are **never** acquired while holding a D1 lock, and never after a D2 row lock that another transaction could hold while waiting for the same advisory key. |
| LR-4 | A transaction must not mix D1 and D3. F22 (D3 + D2) is the only public write; it never touches auth tables. Auth functions (D1) never take booking/patient advisory locks. |
| LR-5 | All advisory locks are `pg_advisory_xact_lock` (transaction-scoped) or `pg_try_advisory_xact_lock` for the worker tick. `pg_advisory_lock` is forbidden. |
| LR-6 | A retry starts a **new transaction** and therefore re-acquires every lock in the same order. No lock is carried across a retry. |
| LR-7 | Any new function publishes its lock edges before implementation; an undeclared edge fails review (NT-41). |

### 13.3 Why D3 is separate

Advisory locks do not participate in row-level deadlock detection in the same way as row locks, and a session-level advisory lock survives the transaction. Keeping the domains separate means:

- a deadlock inside D1 is detectable by PostgreSQL and the retry is bounded;
- a booking contention never blocks an auth request, and vice versa;
- the worker tick lock (`741_852_963`, current code) cannot be mistaken for a booking key.

### 13.4 Known non-goals

- This section does not claim that PostgreSQL will never report a deadlock. It specifies an order that makes a deadlock between the listed functions impossible **if** they follow the rules; NT-40 is the check.
- It does not add lock timeouts or retry budgets; those are operational settings (`OD-9`/`OD-17`).
- It does not change the exclusion constraint or the counter upsert.

---

## 14. Consolidated worker and outbox controls

| Control | Mechanism | Evidence | Status |
|---|---|---|---|
| C-1 no new secret in outbox | Auth mail synchronous; no auth `kind` enqueued | Code review + NT-33 | `PROPOSED` |
| C-2 purge legacy rows | Owner-run delete/redact with backup marker (§7.3) | Before/after counts; zero predicate rows | `BLOCKED` |
| C-3 rotate pre-T0 tokens | `OD-13` invalidation at cutover | Token count; cutover record | `BLOCKED` |
| C-4 claim allowlist | Pinned constant in `worker_claim_outbox`; default deny | Function body + NT-30/NT-32 | `PROPOSED` |
| C-5 disjointness assertion | Migration aborts if allowlist ∩ denylist ≠ ∅ | Migration output | `PROPOSED` |
| C-6 separate worker principal | `OD-17` role/DSN, zero table grants, function-only | Catalog checks W-01/W-02 | `NEEDS OWNER DECISION` |
| C-7 tenant filter | Definer claim filters by row `clinic_id` where tenant-scoped | NT-34 + W-06 | `PROPOSED` |
| C-8 no secret in errors | Static reason codes; no provider response stored | NT-33 | `PROPOSED` |
| C-9 activation gate | §7.5 G-4.1…G-4.8 all evidenced | Gate checklist | `BLOCKED` |
| C-10 retry/dead-letter | Non-auth only, capped attempts, dead-letter with static reason | `OD-17` | `NEEDS OWNER DECISION` |

Corrected claim contract (unchanged signature, stronger body):

```
app.worker_claim_outbox(p_limit integer)
  RETURNS TABLE(id uuid, clinic_id uuid, recipient_email text,
                subject text, body text, kind text)

  v_allowlist := ARRAY['appointment_confirmed','appointment_cancelled',
                       'appointment_rescheduled','payment_receipt', ...]
  -- pinned inside the function; empty/unknown => return zero rows

  SELECT ... FROM public.notification_outbox
   WHERE status = 'pending'
     AND scheduled_at <= now()
     AND kind = ANY (v_allowlist)
   ORDER BY scheduled_at
   FOR UPDATE SKIP LOCKED
   LIMIT p_limit;
```

No `kind` parameter is accepted. The worker cannot widen its own allowlist. `worker_complete_outbox` writes only `sent`/`failed`, `attempts`, `sent_at` and a static reason code.

---

## 15. Consolidated DST policy checklist

| Check | Requirement | Status |
|---|---|---|
| DST-1 | All instants UTC; local only at render | `PROPOSED` |
| DST-2 | Nonexistent window boundary → window skipped, counted | `PROPOSED` |
| DST-3 | Ambiguous window boundary → window skipped, counted | `PROPOSED` |
| DST-4 | Candidates advanced in UTC, not local civil time | `PROPOSED` |
| DST-5 | Naive booking input at gap/overlap → `CF006`, never normalized | `PROPOSED` |
| DST-6 | Offset-aware input matched by exact instant | `PROPOSED` |
| DST-7 | Label rendered from UTC in clinic tz, one format | `PROPOSED` |
| DST-8 | Range boundaries use the same resolver | `PROPOSED` |
| DST-9 | F21/F22 call one SQL slot helper | `PROPOSED` |
| DST-10 | Parity matrix NT-36…NT-39 passes for all listed zones | `SPECIFIED — NOT EXECUTED` |

Until DST-10 is green, no claim of parity is made. The current Python engine is the reference oracle, not a conforming implementation.

---

## 16. Updated negative-test matrix

Every row is **`SPECIFIED — NOT EXECUTED`**. The principal/state/operation detail for NT-01–NT-20 is unchanged from 0.9D §17; the expected result is repeated here so this document is self-contained. Where a correction changed the expected behaviour (NT-14, NT-15, NT-19), the corrected expectation is shown.

| ID | Attack path / check | Principal | Expected result | Status |
|---|---|---|---|---|
| NT-01 | Runtime executes an auth session function | RT | All denied; no row change (`42501`) | `SPECIFIED — NOT EXECUTED` |
| NT-02 | Runtime reads `auth_sessions` | RT | Denied by privilege (`42501`) | `SPECIFIED — NOT EXECUTED` |
| NT-03 | Runtime extracts verifier / rotates victim | RT | Denied; no new session (`42501`) | `SPECIFIED — NOT EXECUTED` |
| NT-04 | Forged identity GUC | RT | Getter `NULL`; zero rows | `SPECIFIED — NOT EXECUTED` |
| NT-05 | Missing context proof | ANON | `401` before any query | `SPECIFIED — NOT EXECUTED` |
| NT-06 | Forged proof | ANON | `401`; no ledger row | `SPECIFIED — NOT EXECUTED` |
| NT-07 | Expired proof | ANON | `401`; no ledger row | `SPECIFIED — NOT EXECUTED` |
| NT-08 | Revoked session replay | ANON | `401` | `SPECIFIED — NOT EXECUTED` |
| NT-09 | Session/proof cross-pairing | ANON | `401` | `SPECIFIED — NOT EXECUTED` |
| NT-10 | Replay after rotation | ANON | `401`; old context absent | `SPECIFIED — NOT EXECUTED` |
| NT-11 | Public reads clinic patients | PUB | `42501` / no data | `SPECIFIED — NOT EXECUTED` |
| NT-12 | Public reads clinic appointments | PUB | `42501` / no data | `SPECIFIED — NOT EXECUTED` |
| NT-13 | Booking bypasses schedule/notice/exception/buffer | PUB | `CF002` / `409`; zero rows | `SPECIFIED — NOT EXECUTED` |
| NT-14 | Same key, same payload, concurrent | PUB | Exactly one booking set; identical responses | `SPECIFIED — NOT EXECUTED` |
| NT-15 | Different keys, same slot, concurrent | PUB | One booking; loser fully rolled back | `SPECIFIED — NOT EXECUTED` |
| NT-16 | Induced outbox failure | PUB | Booking commits exactly once; no partial | `SPECIFIED — NOT EXECUTED` |
| NT-17 | Pooled backend reuse | RT | No tenant data; getter `NULL` | `SPECIFIED — NOT EXECUTED` |
| NT-18 | Auth outage | ANON | `503`; no runtime fallback | `SPECIFIED — NOT EXECUTED` |
| NT-19 | Reset/verify replay or secret persistence | RT/AUTH/ANON | One-time consume; no raw token at rest or in logs | `SPECIFIED — NOT EXECUTED` |
| NT-20 | Platform without trusted context | PLAT | Fail closed; context path works | `SPECIFIED — NOT EXECUTED` |
| NT-21 | Forged clinic/branch identifiers in a valid-slug request | PUB | Ignored; lock and writes use resolved clinic only | `SPECIFIED — NOT EXECUTED` |
| NT-22 | Nonexistent/inactive slug | PUB | Fail before any advisory lock; no lock held | `SPECIFIED — NOT EXECUTED` |
| NT-23 | Same raw key across two clinics | PUB | Two independent bookings; two scopes | `SPECIFIED — NOT EXECUTED` |
| NT-24 | Naive gap/overlap input in the F22 pipeline | PUB | `CF006`; no lock; no rows | `SPECIFIED — NOT EXECUTED` |
| NT-25 | Same phone, different emails, concurrent | PUB | One patient; two appointments | `SPECIFIED — NOT EXECUTED` |
| NT-26 | Phone belongs to A, email to B | PUB | `CF005`; no writes; no mutation | `SPECIFIED — NOT EXECUTED` |
| NT-27 | Backfill to an identifier held by another | PUB | `CF005`; no overwrite | `SPECIFIED — NOT EXECUTED` |
| NT-28 | Opposite identifier order, concurrent | PUB | No deadlock; at most one patient | `SPECIFIED — NOT EXECUTED` |
| NT-29 | Pre-existing duplicates for one phone | PUB | `CF005`; never picks the oldest | `SPECIFIED — NOT EXECUTED` |
| NT-30 | Synthetic `password_reset` row | OWNER + worker | Never claimed; no mail sent | `SPECIFIED — NOT EXECUTED` |
| NT-31 | Purge predicate across statuses | OWNER | Auth rows deleted/redacted; clean rows untouched | `SPECIFIED — NOT EXECUTED` |
| NT-32 | Empty allowlist | worker | Zero claims; zero row locks | `SPECIFIED — NOT EXECUTED` |
| NT-33 | New auth flows | APP | No outbox row; no secret anywhere | `SPECIFIED — NOT EXECUTED` |
| NT-34 | Non-auth notification | worker | Claimed/sent once; marked `sent` | `SPECIFIED — NOT EXECUTED` |
| NT-35 | Auth mail provider failure | APP | Generic response; no outbox row; no partial account state | `SPECIFIED — NOT EXECUTED` |
| NT-36 | F21/F22 slot parity matrix | PUB | Identical instants, branches, labels, ordering | `SPECIFIED — NOT EXECUTED` |
| NT-37 | Naive gap/overlap across all matrix zones | PUB | `CF006` in every zone | `SPECIFIED — NOT EXECUTED` |
| NT-38 | Skipped-window diagnostics | PUB | Counter increments by zone/date/reason | `SPECIFIED — NOT EXECUTED` |
| NT-39 | Label rendering across offsets | PUB | One documented format; clinic tz only | `SPECIFIED — NOT EXECUTED` |
| NT-40 | Auth lock matrix (F7/F9/F8/F16/F17/F18) | AUTH | No `40P01`; correct terminal state | `SPECIFIED — NOT EXECUTED` |
| NT-41 | Static lock-edge inspection | reviewer | Every lock maps to a declared edge | `SPECIFIED — NOT EXECUTED` |
| NT-42 | FK implicit `KEY SHARE` | AUTH | No orphan session/token; lock visible | `SPECIFIED — NOT EXECUTED` |

Supplemental catalog assertions NT-C01–NT-C06 (0.9D §17) remain required and unchanged. They are also `SPECIFIED — NOT EXECUTED` and `BLOCKED` by `OD-5` for the live-catalog portion.

Programme rules (unchanged):

- Real concurrent connections are required for NT-14, NT-15, NT-17, NT-25, NT-26, NT-28 and NT-40. Simulated state is not acceptable evidence.
- A test that cannot run is reported `BLOCKED`, never "passed by inspection".
- No test is added to the repository by this document.
- Evidence = redacted command output, test id, environment, timestamp and result file.

---

## 17. Threat-model references

| ID | Threat | Control | Tests |
|---|---|---|---|
| T-01 | Stolen runtime credential rotates a victim session | O2; auth-only F7; zero runtime auth-table privileges | NT-01, NT-03 |
| T-02 | Runtime reads refresh verifier | No `SELECT` on `auth_sessions` | NT-02 |
| T-03 | Runtime mints a reset token | F24 auth-only; no runtime `auth_tokens` DML (`OD-10`) | NT-19 |
| T-04 | Forged identity GUC | Ledger-only getters; nonce | NT-04 |
| T-05 | Missing/invalid/expired proof | `begin_request_context`; fail closed | NT-05–NT-07 |
| T-06 | Revoked/deactivated session continues | Session join on every getter | NT-08 |
| T-07 | Session/proof replay or cross-pairing | Unique context hash; delete on rotation | NT-09, NT-10 |
| T-08 | Public principal reads clinic-wide data | Zero grants; restrictive policy; projections | NT-11, NT-12 |
| T-09 | Booking bypasses schedule/notice/exception | Slot helper + buffer + exclusion | NT-13 |
| T-10 | Same-key double booking | Advisory lock + `ON CONFLICT` + retry | NT-14 |
| T-11 | Different-key double booking | Exclusion constraint | NT-15 |
| T-12 | Outbox failure leaves partial booking | Subtransaction; audit mandatory | NT-16 |
| T-13 | Pooled backend leaks identity | PID/backend_start/nonce/TTL | NT-17 |
| T-14 | Auth outage falls back to runtime | Fail-closed `503` | NT-18 |
| T-15 | Reset/verification replay or secret at rest | F16/F17 one-time; synchronous mail (`OD-18`) | NT-19, NT-33 |
| T-16 | Platform request without trusted context | `begin_request_context` | NT-20 |
| T-17 | Definer search-path hijack | `search_path=pg_catalog`; qualified names | NT-C02 |
| T-18 | `PUBLIC` execute on definer function | Revoke-then-grant; catalog assertion | NT-C02 |
| T-19 | `SET ROLE` to definer/auth/public | No membership; `NOINHERIT` | NT-C03 |
| T-20 | Error/log leakage of SQL/DSN/token/PII | Static codes; `hide_parameters`; log capture | NT-19, NT-33 |
| T-21 | Owner connection bypasses RLS | Role separation; `FORCE RLS` remains `OD-16`/Stage 5 | deployment check |
| T-22 | Statement pooling detaches ledger | Session/transaction pooling (`OD-8`) | NT-17 |
| T-23 | Migration DSN used by API | Separate one-shot job (`OD-9`) | deployment check |
| T-24 | Unverified registration creates attacker account | F25 (`OD-10`); `OD-15` | NT-19 |
| **T-25** | Booking lock taken on an untrusted/unresolved clinic scope | §5 order; server-resolved clinic only | NT-21–NT-23 |
| **T-26** | Two people merged or one person split by identifier matching | §6 union-of-identifiers locks; `CF005`; no oldest-wins | NT-25–NT-29 |
| **T-27** | Legacy auth token delivered or exposed by the worker | §7 purge + allowlist + activation gate | NT-30–NT-35 |
| **T-28** | Silent DST normalization books the wrong wall-clock time | §8 `CF006` and skipped windows | NT-24, NT-36–NT-39 |
| **T-29** | Lock-order inversion deadlocks or corrupts auth state | §9 DAG; L-1…L-7 | NT-40–NT-42 |

---

## 18. Corrected owner-decision register

This is the canonical register for the 0.9 series. It preserves every existing subject and number. `OD-18` is the first new ID after `OD-17`. Where 0.9C or 0.9D differ, this table governs, and the older text is preserved as history rather than rewritten.

| ID | Subject (immutable) | Status | Recommended / recorded option | Consequence of rejection or non-decision | Reference |
|---|---|---|---|---|---|
| `OD-1` | New `clinicflow_public` login principal + `DATABASE_PUBLIC_URL` | `NEEDS OWNER DECISION` | Approve zero-grant LOGIN role and separate DSN | Public routes cannot exist as designed; O4 cannot be implemented with the boundary | §4.4; 0.9D §14.1 |
| `OD-2` | F19 takes slug, amending O4 | **CLOSED — withdrawn** | O4 stands: F19 takes `clinic_id`; F10b resolves slug | None; no amendment is made | §4.4; 0.9D §6.3 |
| `OD-3` | Auth-lifecycle scope (reset only vs reset+verify+F7/F9) | **SUPERSEDED by `OD-10`** | Full surface ratified as one package under `OD-10` | A partial approval must not be read as satisfying `OD-10` | §4.4 |
| `OD-4` | Notification failure semantics in F22 | `NEEDS OWNER DECISION` | Outbox insert in a subtransaction; failure swallowed; booking commits | If fatal, an email outage blocks bookings; if silent, failure must be observable | §11.2; §14 |
| `OD-5` | Authorize disposable-DB verification | `BLOCKED` | Read-only baseline + migration round-trip on a disposable DB | All catalog/ACL/policy evidence stays `BLOCKED`; no test can pass | §20.2 |
| `OD-6` | Route retention + `D-Q5` response replacement | **CLOSED** | `D-Q5` restored verbatim in 0.9D §6.1; no amendment | None; the subject is resolved | §4.5 |
| `OD-7` | Rate-limit values, shared store, CAPTCHA | `NEEDS OWNER DECISION` | Use proposed defaults; shared store required for multi-replica | No numeric limit is approved; abuse control remains absent | §4.6 |
| `OD-8` | Deployment pooling mode and pool sizes | `NEEDS OWNER DECISION` | Session or transaction pooling; never statement pooling | Ledger safety cannot be asserted in production | 0.9D §8.6, §16.3 |
| `OD-9` | Production credentials, migration job, rotation runbook | `NEEDS OWNER DECISION` | Four DSNs; one-shot migration; documented rotation | Deployment readiness cannot be claimed | 0.9D §16 |
| `OD-10` | Ratify F24/F16/F17/F18/F25 auth-lifecycle surface | `NEEDS OWNER DECISION` | Approve as one auth-only package | Runtime retains token/user DML; account-creation residual stays open | 0.9D §13 |
| `OD-11` | Public booking branch ambiguity | `NEEDS OWNER DECISION` | Add optional `branch_id` as a `D-Q5` amendment, or constrain one branch per window | Ambiguity fails closed (`CF004`); some bookings impossible | 0.9D §7.4 |
| `OD-12` | Auto-attach public booking by phone/email | `NEEDS OWNER DECISION` | Require verification before attach; otherwise attach + audit | Current attach behaviour continues; `CF005` protects identity but not intent | §6; 0.9D §6.5 |
| `OD-13` | Invalidate legacy reset/verification tokens at cutover | `NEEDS OWNER DECISION` | Invalidate at O8; force re-request | Legacy links remain valid until expiry; backups retain secrets | §7.3 |
| `OD-14` | F7 requires the old context proof | `NEEDS OWNER DECISION` | Require old proof (hardening beyond O3) | Stolen refresh cookie alone can rotate | 0.9D §5.8 |
| `OD-15` | Registration verification/anti-enumeration | `NEEDS OWNER DECISION` | Keep login-before-verification; verify before email change | Current `409 EMAIL_TAKEN` enumeration remains | 0.9D §13.9 |
| `OD-16` | `FORCE RLS` adoption | `NEEDS OWNER DECISION` (equivalence) | Preserve O11: defer implementation to **Stage 5** with the four prerequisites; do **not** add a G2 evidence item | If G2 ≠ Stage 5 is left unresolved, the deferral target stays ambiguous; no Phase 1 impact either way | §10 |
| `OD-17` | Worker role/DSN/retry policy | `NEEDS OWNER DECISION` | Dedicated `clinicflow_worker`, function-only surface | Worker cannot safely process outbox rows; inability to activate | §7, §14 |
| `OD-18` | Auth-email delivery semantics (no secret at rest) | `NEEDS OWNER DECISION` | Synchronous mail from process memory; no auth row in the outbox | Outbox remains a secret store; AF-14 stays critical | §7; §12.4 |

**Register integrity checks performed:**

- IDs `1`–`18` appear exactly once; no gaps other than none; no duplicate subject.
- `OD-6` is closed, not reused.
- `OD-7` is rate limits, matching 0.9C.
- The auth-email subject has exactly one ID (`OD-18`) and is distinct from `OD-4` and `OD-7`.
- `OD-10`–`OD-17` subjects are byte-for-byte the 0.9D subjects; only the status/notes are corrected.
- No ID is assigned to "Phase 1", "G2", "Stage 5" or any gate; those are not decisions.

---

## 19. Implementation sequencing and gates

0.9D Appendix D remains the task list (T0–T13). This correction does **not** renumber it and does **not** authorize any task. It adds the gates that the seven findings require. The order is mandatory.

| Gate | Attached to | Requirement | Evidence | Status |
|---|---|---|---|---|
| G-A | T0 | Record `OD-18` (auth email), `OD-7` (rate limits), `OD-4` (failure semantics), `OD-1`, `OD-16` disposition; acknowledge `OD-6` closed, `OD-2` withdrawn, `OD-3` superseded | Signed decision record with the §18 IDs | `NEEDS OWNER DECISION` |
| G-B | T0 | Publish lock edge sets for every auth function and the booking/patient advisory order | §9.3/§13.2 tables reviewed (NT-41) | `SPECIFIED — NOT EXECUTED` |
| G-C | T0 | Publish the DST resolver contract and the parity matrix as acceptance criteria | §8.3/§8.5 | `SPECIFIED — NOT EXECUTED` |
| G-D | T1 (`OD-5`) | Read-only baseline of roles, ACLs, policies, function owners, head revision | Redacted catalog output | `BLOCKED` |
| G-E | Before R1/R2 migration review | F22 sequence matches §11.2 exactly; no lock before clinic resolution | Design-to-DDL trace | `SPECIFIED — NOT EXECUTED` |
| G-F | Before worker activation | §7.5 G-4.1…G-4.8 all met, including purge and token rotation | Gate checklist + NT-30/NT-32 | `BLOCKED` |
| G-G | Before O8 cutover | Legacy auth rows purged/redacted; pre-T0 tokens invalidated (`OD-13`); no auth kind enqueued | Purge counts; token count; code review | `BLOCKED` |
| G-H | Before any `FORCE RLS` work | O11's four prerequisites satisfied (P-O11-1…4) and `OD-16` equivalence answered | §10.5 evidence | `BLOCKED` |
| G-I | Before release | NT-21…NT-42 executed on a real disposable DB; NT-01…NT-20 re-run | Result files | `BLOCKED` |

Sequencing rules:

1. No implementation task starts before G-A; an owner decision cannot be inferred from a design.
2. G-D precedes any catalog assertion; no test that depends on live ACLs may be reported before it.
3. G-F precedes worker activation; the worker is not a purge tool.
4. G-G precedes cutover; deleting rows after cutover leaves a window in which a legacy token can be delivered.
5. `FORCE RLS` (G-H) is **after** Phase 1, per O11; it is not a Phase 1 task and not a G2 substitute.
6. Any change to the seven corrected topics after this document requires a new correction document; editing 0.9D silently is not permitted.

---

## 20. Residuals, blockers and evidence gaps

### 20.1 Corrected in text, still open in code

| Residual | Severity | Why it is still open | Owner / gate |
|---|---|---|---|
| Raw auth token written to `notification_outbox.body` | **Critical** | Source still does it; design forbids it; purge not run | `OD-18`, `OD-13` |
| Worker claims/delivers any pending kind | High | No `kind` filter in current `process_outbox`; allowlist not implemented | `OD-17`, G-F |
| Worker uses the runtime DSN | High | `worker.py` imports the runtime engine/session | `OD-17` |
| Runtime can insert `users` | High | F25 not ratified/implemented | `OD-10` |
| No live catalog/ACL/policy/function-owner evidence | High | `OD-5` not authorized | `OD-5`, G-D |
| No rate limiting / shared store / CAPTCHA | High | `OD-7` not decided | `OD-7` |
| Statement pooling can detach the ledger | High | `OD-8` not decided | `OD-8` |
| No `FORCE RLS` | Medium | Deferred to Stage 5 by O11; four prerequisites unmet | `OD-16`, G-H |
| F7 accepts a refresh cookie without old proof | Medium | `OD-14` not decided | `OD-14` |
| Legacy tokens valid until expiry | Medium | `OD-13` not decided | `OD-13` |
| DST policy not implemented; parity unproven | Medium | Implementation work; harness not run | §8, G-C |
| F16/F7 lock-order document inconsistency | Medium | Corrected in text; code bodies unchanged | §9, G-B |
| Patient dedup has no DB uniqueness constraint | Medium | Schema change out of scope; public path serialized only | §6.8 |

### 20.2 Blocked evidence (`OD-5`)

The following cannot be asserted from source and remain `BLOCKED`:

- actual `pg_roles` flags for every application role;
- actual `relacl` / `relforcerowsecurity` for all 26 RLS tables;
- actual policy count and targets (29 tracker vs 30 architecture discrepancy);
- `pg_proc` ownership, `prosecdef`, `proconfig`, `proacl` for every function;
- `pg_auth_members` / `SET ROLE` behaviour;
- definer column grants;
- `clinics.slug` uniqueness and the active-clinic resolver;
- the actual exclusion-constraint definition;
- the actual migration head on the target;
- the actual `kind` values present in `notification_outbox`;
- backup/PITR retention window.

No statement in §5–§15 depends on a value from this list being observed; the design is specified against the target state and flagged where the live state matters.

### 20.3 Owner decisions outstanding

Fifteen decisions remain open: `OD-1`, `OD-4`, `OD-5`, `OD-7`, `OD-8`, `OD-9`, `OD-10`, `OD-11`, `OD-12`, `OD-13`, `OD-14`, `OD-15`, `OD-16`, `OD-17`, `OD-18`. Two are closed (`OD-6`, and `OD-2` withdrawn); one is superseded (`OD-3`).

Of these, only `OD-5` blocks the evidence programme. The rest block implementation or specific controls, not the independent design review.

### 20.4 Residuals introduced or sharpened by this correction

| Residual | Honest statement |
|---|---|
| Disjoint identifier sets | Two requests that share no identifier cannot be deduplicated. No claim is made that they can. `OD-12` and a future identity-verification decision are the only routes. |
| Staff-path duplicates | `create_patient` does not use the F22 locks. Public-path serialization does not protect staff creation. |
| Skipped DST windows | The chosen policy removes one hour of slots on transition days. This is intentional and observable (P-DST-8). |
| `CF005`/`CF006` | New static codes. They do not change the success contract, but client error handling must be updated when implemented. |
| Purge is destructive | The purge deletes/redacts production rows. It requires explicit authorization, a backup marker and rotation; deletion alone does not clear backups. |
| Acyclicity proof scope | The §9 proof covers the specified function set only. A future function can introduce a cycle; L-7 requires re-checking. |

### 20.5 What is explicitly not claimed

- Not claimed: the design is implemented.
- Not claimed: any test passes.
- Not claimed: G2 is closed, or that `FORCE RLS` is unnecessary. It is deferred, not waived.
- Not claimed: the outbox is safe today. It is not; AF-14 is critical until the purge and `OD-18` are done.
- Not claimed: duplicate patients are impossible.
- Not claimed: slot parity exists today.

---

## 21. Evidence checklist for the next review

### 21.1 Artifacts the reviewer should open

| # | Artifact | What to check |
|---|---|---|
| E-1 | This document, §3 | Seven findings, dispositions |
| E-2 | This document, §4 and §18 | ID continuity and register integrity |
| E-3 | This document, §5, §11 | F22 order matches the normative table |
| E-4 | This document, §6 | Identifier lock set and fail-closed conflict |
| E-5 | This document, §7, §14 | Purge, allowlist, activation gate |
| E-6 | This document, §8, §15 | DST policy and parity matrix |
| E-7 | This document, §9, §13 | Lock DAG and domain separation |
| E-8 | This document, §10 | O11 verbatim, four prerequisites, equivalence conclusion |
| E-9 | This document, §16, §17 | NT coverage and threat mapping |
| E-10 | This document, §22 | Consistency results and status boundary |
| E-11 | `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | Original `OD-1`–`OD-9` and D-01–D-17 |
| E-12 | `SR02_PHASE0_SLICE_0_09.md` §5.11, §14.5 | O11 and the four prerequisites |
| E-13 | `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` | Detailed design not repeated here |
| E-14 | `STAGE4_SECURITY_REMEDIATION.md` §29 | Tracker entry for this correction |

### 21.2 Documentation checks the reviewer can run without a database

| Check | Pass condition |
|---|---|
| Seven-finding coverage | §3 has exactly seven rows, each with a correction section |
| OD uniqueness | `OD-1`…`OD-18` each appear once in §18; no reused subject |
| OD continuity | `OD-6` = closed route/D-Q5; `OD-7` = rate limits; `OD-18` = auth email |
| Test vocabulary | Every NT row contains `SPECIFIED — NOT EXECUTED`; no "passed" |
| Evidence vocabulary | No live catalog fact asserted; `BLOCKED` used for live state |
| Final status | §22 uses exactly one of the two mandated strings |
| Verdict preservation | 0.9C and 0.9D verdicts quoted as historical, not upgraded |
| No forbidden change | `git status` shows only documentation files |

### 21.3 Evidence that must **not** be accepted

- A claim that NT-14/NT-15/NT-25/NT-28/NT-40 "pass by inspection".
- A catalog assertion without a `pg_*` transcript and `OD-5` authorization.
- A statement that "G2 = Stage 5" without an owner record.
- A statement that the outbox is safe because the design forbids tokens; the code must be shown to have stopped writing them, and the legacy rows must be shown purged.
- A statement that slots are "identical" without the parity matrix result files.

---

## 22. Consistency results and final status boundary

### 22.1 Self-checks run (documentation only)

| # | Check | Result |
|---|---|---|
| 1 | All seven findings have a dedicated correction section | Pass (documentation) |
| 2 | `OD` meanings preserved; no reassignment; `OD-6` closed; `OD-7` = rate limits; `OD-18` = auth email | Pass |
| 3 | `OD-10`–`OD-17` subjects unchanged from 0.9D | Pass |
| 4 | O11 quoted; four prerequisites reproduced verbatim; G2 ≡ Stage 5 not asserted | Pass |
| 5 | `D-Q5` field list unchanged; no field added or removed | Pass |
| 6 | Booking sequence: no lock before clinic resolution; no client clinic scope | Pass (text) |
| 7 | Patient locks cover every supplied identifier; order deterministic; conflict fails closed | Pass (text) |
| 8 | Worker allowlist default-deny; auth kinds excluded; purge precedes activation | Pass (text) |
| 9 | DST policy explicit for gaps, overlaps, naive input, labels, ranges | Pass (text) |
| 10 | Lock model is a DAG with enumerated edges, including FK-implicit locks | Pass (argument) |
| 11 | Every test row carries `SPECIFIED — NOT EXECUTED` | Pass |
| 12 | No test result, catalog value or runtime behaviour claimed | Pass |
| 13 | No code/SQL/migration/role/grant/policy/credential/env/deployment change | Pass (checked by `git status`; see §22.2) |
| 14 | 0.9C and 0.9D verdicts preserved as historical | Pass |
| 15 | Final status is exactly one mandated string | Pass |

These are **documentary** checks. They do not replace an independent review, a test run or a database verification.

### 22.2 Delivery boundary

- Files created: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` and the §29 tracker entry appended to `docs/security/STAGE4_SECURITY_REMEDIATION.md`.
- No other file is created, modified or deleted by this correction.
- No commit, tag, push or merge is performed.
- No database is contacted; no migration, SQL, test, container, deployment or credential operation is performed.
- `git status` at delivery is expected to show the 0.9 series documents as untracked and the tracker as modified; the exact output is reported with the delivery message, not asserted here as a test result.

### 22.3 Final status

**`0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**

This status means only that the seven findings have a written disposition, the register is continuous and the corrected sequences are internally consistent **on paper**. It is not:

- independent approval;
- implementation readiness;
- a test result;
- G2 closure;
- Phase 1 authorization;
- production readiness;
- a claim that `FORCE RLS`, the outbox or the worker is safe today.

### 22.4 Recommended next gate

1. **Independent re-review** of this document against the 0.9C register and the seven findings.
2. If accepted, **owner decisions**: `OD-18`, `OD-7`, `OD-4`, `OD-1`, `OD-16` (equivalence), then the remaining open ODs.
3. **`OD-5` authorization** and the read-only baseline (G-D).
4. Only then, with separate authorization, the Phase 1 slices in 0.9D Appendix D, with G-A…G-I enforced.

No step is authorized by this document.

---

## Appendix A — Correction anchors for 0.9D (apply only in a later authorized edit)

0.9D is not edited here. If a later correction consolidates the text, these are the exact anchors. Line numbers are from the tree at correction time and may drift; the section reference is authoritative.

| 0.9D location | Current text (short) | Corrected text |
|---|---|---|
| §7.5 step 1 | "normalize `p_start_at` … using clinic tz" | Move after clinic resolution; use P-DST-5; reject gap/overlap |
| §7.5 step 2 | Advisory lock with `clinic_id` before step 4 | Take the lock only after §11.2 step 3–6 |
| §7.5 step 4 | "Resolve context" | Resolution precedes normalization, hashing and locking |
| §7.5 step 5 | `coalesce(phone,email)` lock | Lock every supplied identifier, sorted (§6.3) |
| §7.5 step 6 | "oldest first, `FOR UPDATE`" | No oldest-wins; `CF005` on conflict; row lock only after selection |
| §7.6 item 2 | Read under the lock | Unchanged, but only after the corrected order |
| §7.6 item 4 | Hash over canonical fields | Add: computed after normalization (§5.3 step 6) |
| §7.3 step 4 | `(day + start_time) AT TIME ZONE tz` | Add P-DST-2/3 skip rules and a shared resolver |
| §7.3 preamble | "mirrors `generate_slots` exactly" | Replace with "conforms to P-DST and the parity matrix" |
| Appendix A.4 | Lock before resolve | Reorder to match §11.2 |
| §5.7 | Total order `users → sessions → tokens → context` | Replace with the DAG `U → T → S → C` (§9.3) and L-1…L-7 |
| §13.5 F16 | Inline session revocation | Consistent with `U → T → S → C`; no body change required |
| §13.7 item 5 | "`OD-7`" | `OD-18` |
| §13.8 | "(`OD-6`)" | `OD-7` |
| §15.2 claim | No `kind` filter | Add pinned allowlist and default-deny (§7.4) |
| §15.4 heading | "(`OD-7`)" | `OD-18` for delivery; `OD-4` for failure semantics |
| §12.4 | "deferred … for G2" | "deferred … to Stage 5, per O11" |
| §19.2 `OD-6`/`OD-7` | Rate limits / auth email | `OD-7` / `OD-18`; add `OD-6` closed |
| §19.5 | "`OD-7`" raw token; "`OD-6`" rate limit | `OD-18`; `OD-7` |
| §18 AF-04 | "deferred to G2" | "deferred to Stage 5 (O11); G2 equivalence `OD-16`" |
| §18 AF-14/AF-21 | "`OD-7`"/"`OD-6`" | `OD-18`/`OD-7` |
| Appendix B T-21/T13 | "`OD-16`" deferral | Same ID; target corrected to Stage 5 |
| Appendix D T0 | "`OD-5`–`OD-17`" | "`OD-1`, `OD-4`–`OD-18` as listed in §18" |

## Appendix B — Seven review questions, with pointers

| # | Question for the independent reviewer | Where to look |
|---|---|---|
| 1 | Can every `OD` be traced to its original subject without ambiguity? | §4.4, §18 |
| 2 | Is there any path by which a client-supplied value determines the booking lock scope? | §5.3, §5.4, §11.2 |
| 3 | Can two requests for the same person take different locks? | §6.3, §6.4, NT-25–NT-29 |
| 4 | Can any legacy auth row be claimed or delivered after activation? | §7.3–§7.5, NT-30–NT-35 |
| 5 | Do F21 and F22 agree on every instant at every DST transition? | §8.3–§8.5, NT-36–NT-39 |
| 6 | Is the lock order acyclic, including FK-implicit locks, and is the argument enumerated? | §9.2–§9.4, NT-40–NT-42 |
| 7 | Does the document defer `FORCE RLS` to the gate the owner approved, with exactly four prerequisites? | §10, §18 (`OD-16`) |

**End of document.**






