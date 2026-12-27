# WP1 Revision-5 Errata — Six Narrow PostgreSQL Correctness Clarifications

**Status:** Documentation/specification correction only. **Not implemented. Not authorized. Not closed.**  
**Date:** 2026-12-01  
**Baseline:** `WP1 Revision-5 — Final Narrow PostgreSQL Correctness Specification` (2026-12-01, conversation baseline; source document not present in repository).  
**Pass type:** Narrow errata only — E1-E6. No redesign. No implementation authorization.

**Scope statement:** This errata corrects exactly six narrow PostgreSQL correctness clarifications identified after Revision-5 delivery. It preserves all technically valid Revision-5 content, accepted D1-D7 decisions, G1-G9 gap definitions, and existing classifications unless a correction below explicitly requires an update. It does not reopen unrelated decisions, does not begin Revision-6, and does not modify the Revision-5 source document.

**No implementation, repository source modification, database access, register modification, or Git operation was performed for this errata.** Existing dirty/untracked work was preserved untouched.

---

## 1. Affected Revision-5 Sections

| Erratum | Revision-5 sections affected | Effect |
|---|---|---|
| **E1** | §2.3 I4-N7 Follow-up SELECT; §2.4 Transaction-State Transition Table; §2.6 Explicit Unresolved Edge Cases; §5 C5 D5 Idempotency; §7 OA/BE/UR as needed | Clarifies follow-up SELECT behavior, no-row/fail-closed handling, unrecognized outcome handling, retention/cleanup owner decisions. |
| **E2** | §3.1 Ownership Correction (I1-O4/O6 and related); §3.4 Ownership and Privilege Matrix; §7 BE/OA as needed | Adds trigger-function security mode, privilege consequences, search_path/object-reference requirements, and create-vs-alter/drop privilege distinction; clarifies trigger creation vs system-initiated firing vs direct invocation and effective call-path role. |
| **E3** | §4.3 Corrected Timing Model (diagram and explanation); §4.2 Limit 2 explanation; §5 C3/C6 as needed | Corrects timing diagram so D7 acknowledgement may overlap PG COMMIT/synchronous replication waiting; removes implied universal ordering. |
| **E4** | §4.1 Limit 1 — PostgreSQL Protected Transaction Lifetime; §7 BE-5-1; §6 P6/P7 as needed | Distinguishes historical PG 16.15 baseline from current target; documents PG 17 `transaction_timeout` session-termination semantics and prepared-transaction limitation as external evidence requiring target verification; requires alternative server-side tx-lifetime strategy if 16.15 remains target. |
| **E5** | §3.2 FK and Deferred-Check Boundaries; §3.3 Invariant Separation and Enforcement Classification; §3.4 Cross-Table Invariant Matrix/Residual-Bypass; §6 P2 | Tightens composite-FK precision; states exact relational conditions; preserves I1-B as not enforced/awaiting approved design+evidence. |
| **E6** | §2.3 I4-N3 Normative INSERT; §2.4 Transaction-State Transition Table; §5 C5 | Requires explicit conflict target form (`ON CONFLICT ON CONSTRAINT ...`) when name established, otherwise clearly marked illustrative placeholder; limits ordinary conflict handling to intended idempotency constraint only. |

All other Revision-5 sections remain unchanged by this errata unless explicitly referenced above.

---

## 2. Before/After Correction Table (E1-E6)

| ID | Defect / ambiguity in Revision-5 | Exact correction | Classification impact |
|---|---|---|---|
| **E1** | I4-N7 required a follow-up SELECT after no-row conflict but did not fully specify behavior when SELECT finds no row, when outcome state is not explicitly recognized/reconcilable, or retention/cleanup requirements for committed idempotency records. | Follow-up SELECT is a separate READ COMMITTED statement. No row found => fail closed, no protected business command. Existing row with unrecognized/non-reconcilable outcome => no success assumption, no second business effect; unresolved reconciliation with bounded retry only under explicit policy. Committed idempotency records MUST NOT be deleted/made unavailable during required retention period; retention duration/cleanup policy are owner decisions if unspecified. Preserves same-key/same-payload and same-key/different-payload rules; no durable preclaim/sentinel/separate reservation tx. | I4 remains **Technically resolved in specification** for conflict-recovery mechanism; no-row/unrecognized-outcome handling and retention policy become **Partially resolved / Awaiting owner approval** where policy unspecified. |
| **E2** | I1-O4 identified `authz.enforce_binding_complete()` owner as `authz_owner` but did not define SECURITY INVOKER/DEFINER mode or its privilege consequences; privilege wording also risked blurring trigger creation, trigger firing, direct function invocation, and ALTER/DROP authority. | Specifies selected mode must be explicit. Normative errata recommendation: **SECURITY INVOKER** for trigger function unless a separately justified/approved SECURITY DEFINER design is required; if DEFINER used, require pinned safe `search_path`, fully qualified object references, restricted owner, no runtime-writable untrusted schema, and no unnecessary privileges. Distinguishes (a) trigger creation (TRIGGER privilege on table or table ownership as applicable, plus EXECUTE on trigger function at creation time per PG docs), (b) system-initiated trigger firing vs direct function invocation, (c) function SECURITY INVOKER/DEFINER execution context and effective invoking role in the actual protected-write call path (including any enclosing SECURITY DEFINER procedure), and (d) ALTER/DROP trigger authority tied to table ownership/applicable PG ownership rules (not TRIGGER privilege as general alter/drop authority). Does not make unsupported blanket claims about privilege checks during trigger firing; requires target-version/call-path verification. Keeps direct EXECUTE restricted. | I1 remains **Partially resolved**; security-mode selection and target-version/call-path privilege behavior are **Awaiting owner approval / Blocked by external evidence**. |
| **E3** | §4.3 diagram showed D7 acknowledgement after PostgreSQL tx completion, while §4.2 correctly allowed overlap/ordering dependence. | Replaces timing diagram and explanation: D7 acknowledgement is a separate durability-contract event that may overlap PostgreSQL COMMIT/synchronous replication waiting; exact ordering is deployment/D7-evidence dependent; no universal ordering prescribed. Preserves UNRESOLVED_UNKNOWN when authoritative D7 confirmation unavailable; SQL COMMIT success alone does not prove D7 durability. | I5 remains **Partially resolved**; ordering/evidence dependence **Blocked by external evidence**. |
| **E4** | Revision-5 treated `transaction_timeout` as possible mechanism in Limit 1 table without pinning PG 16.15 historical baseline vs target reality; PG 16.15 lacks `transaction_timeout`; it also did not state session-termination/prepared-transaction consequences. | Explicitly distinguishes historical disposable PostgreSQL 16.15 baseline from currently supported/deployed target version (verification required). External documentation indicates `transaction_timeout` was added in **PostgreSQL 17**. PG 17 docs state it terminates the **session** when a session spans longer than the specified amount in a transaction (explicit or implicit single-statement transaction); session termination has connection-pool/recovery implications and does not resolve business outcome or prove rollback to the application. PG 17 docs state prepared transactions are not subject to this timeout; if two-phase commit/prepared transactions are in scope they require separate lifecycle/recovery controls, otherwise that scope exclusion is an explicit owner decision. No equivalent PG 16 total transaction-lifetime mechanism invented. | I5 Limit 1 remains **Partially resolved / Blocked by external evidence**; PG 16.15 target incompatibility with `transaction_timeout` is **Technically resolved as a constraint if 16.15 is target** pending deployment confirmation. |
| **E5** | Composite-FK discussion could be read as suggesting I1-B enforcement was near-complete. | States exact relational conditions required for composite FK design: referenced unique key `(binding_id, state)` (or equivalent), child-side representation constrained to required state (e.g., `done`), explicit deferral behavior for same-tx transition, and explicit UPDATE/DELETE/referential-action behavior. States precisely what FK proves and does not prove. A deferred FK alone does not prove complete I1-B. I1-B remains awaiting owner-approved design and implementation evidence; no hypothetical schema pattern claimed to exist. | I1-B remains **Partially resolved / Awaiting owner approval / Blocked by implementation evidence**; no upgrade. |
| **E6** | I4-N3 used `ON CONFLICT (clinic_id, command, idempotency_key) DO NOTHING` without naming the intended idempotency constraint; could misclassify unrelated constraint violations as idempotency conflicts. | Prefers `ON CONFLICT ON CONSTRAINT <idempotency_constraint_name> DO NOTHING` where constraint name is established. Because actual name is not established in Revision-5, uses clearly marked illustrative placeholder and states final name must be confirmed during separately authorized schema-design/implementation phase. Only intended idempotency constraint is ordinary conflict path; unrelated unique/FK/check/other constraint violations remain errors and MUST NOT be misclassified as idempotency conflict. Preserves unique scope `(clinic_id, command, idempotency_key)`; `payload_hash` comparison-only. | I4 remains **Technically resolved in specification** for mechanism; constraint-name finalization is **Awaiting owner approval / Blocked by implementation authorization**. |

---

## 3. Updated Affected Excerpts

### E1 — I4 Follow-up SELECT and Idempotency-Record Retention (Replacement Wording)

**Replaces/extends Revision-5 §2.3 I4-N7, and adds I4-N7a..I4-N7e.**

> **I4-N7 Follow-up SELECT (separate statement).** After an `ON CONFLICT DO NOTHING` no-row result (S3b), the same transaction remains usable. The command MUST execute a **separate** follow-up `SELECT` statement under **READ COMMITTED** by the D5 key:
> ```sql
> SELECT payload_hash, outcome_state, outcome_digest, /* required reconciliation fields */
> FROM authz.idempotency_keys
> WHERE clinic_id = $1
>   AND command = $2
>   AND idempotency_key = $3;
> ```
> This SELECT can observe a committed conflicting row. It MUST NOT be described as reading an uncommitted row.
>
> **I4-N7a No-row follow-up result: fail closed.** If the follow-up SELECT returns no row, the command MUST fail closed. It MUST NOT execute the protected business command. The safe response is `UNRESOLVED_RECONCILIATION_REQUIRED` (or equivalent unresolved classification) with audit/log evidence. Bounded retry is permitted only under an explicit owner-approved retry policy, and only with the same D5 key and same canonical payload.
>
> **I4-N7b Unrecognized/non-reconcilable outcome: no success assumption.** If a row exists but `outcome_state` (or required reconciliation fields) is missing, corrupt, unknown to the current command handler, or not in an explicitly recognized terminal/reconcilable state, the command MUST NOT assume success and MUST NOT execute a second business effect. It MUST fail closed into unresolved reconciliation, with bounded retry only under an explicit owner-approved policy.
>
> **I4-N7c Retention/cleanup.** Committed idempotency records MUST NOT be deleted, compacted away, archived out of authoritative reconciliation reach, or otherwise made unavailable during the required idempotency-retention period. Retention duration and cleanup policy are **owner decisions** if not already specified. Cleanup MUST preserve reconciliation safety and auditability.
>
> **I4-N7d Preserved retry/conflict rules.** Same D5 key + same canonical payload => reconcile/retry only per I4/I3 rules; no second business effect. Same D5 key + different canonical payload => D5 conflict; fail closed; audit; no business effect.
>
> **I4-N7e No durable preclaim/sentinel.** This errata does not introduce a durable preclaim, sentinel row, or separate reservation transaction. The rolled-back different-payload D5 edge case remains **Unresolved / Awaiting owner approval**.

**Replacement transaction-state rows (extends Revision-5 §2.4):**

| Step | Event | Tx state (Option A) | Result | Next action |
|---|---|---|---|---|
| S3b | Conflict resolved by commit | Active | No row, no error | Loser/conflict path: separate follow-up SELECT (I4-N7) |
| S4a | Follow-up SELECT finds same payload, explicitly recognized terminal/reconcilable committed outcome | Active | Outcome row | Reconcile; no second business effect |
| S4b | Follow-up SELECT finds different payload | Active | Conflict row | D5 conflict; fail closed; rollback/abort command; audit |
| S4c | Follow-up SELECT finds no row | Active | Empty | **Fail closed**; no protected business command; unresolved reconciliation; bounded retry only under explicit policy with same key+same payload |
| S4d | Follow-up SELECT finds row with unrecognized/non-reconcilable outcome or missing required fields | Active | Row present but not safely reconcilable | **Fail closed**; no success assumption; no second business effect; unresolved reconciliation; bounded retry only under explicit policy |

---

### E2 — I1 Trigger-Function Security Mode (Replacement Wording)

**Replaces/extends Revision-5 §3.1 I1-O4/O6 and §3.4 Ownership and Privilege Matrix.**

> **I1-O4 Trigger function owner and security mode.** `authz.enforce_binding_complete()` MUST be owned by `authz_owner` (or equivalent controlled owner role). The function's security mode MUST be explicitly selected and documented.
>
> **Normative errata recommendation (pending owner approval/PG verification):** Use **`SECURITY INVOKER`** for `authz.enforce_binding_complete()` unless a separately justified and owner-approved `SECURITY DEFINER` design is required. Function ownership does **not** automatically mean execution with owner privileges; execution privilege context is determined by the function's security mode and PostgreSQL trigger/function rules.
>
> **I1-O4a If `SECURITY INVOKER` is selected.** The function executes with the privileges of the invoking role/context as defined by PostgreSQL. The specification MUST identify privileges required by the invoking execution context for any objects accessed by the function. These privileges MUST be limited so they do not grant runtime roles direct DML/DDL capabilities that violate the security model. The design MUST also account for the **effective invoking role in the actual protected-write call path**, including any enclosing `SECURITY DEFINER` procedure, because that call path may differ from a direct SQL session role. This errata does **not** make an unsupported blanket claim about whether PostgreSQL re-checks EXECUTE on the trigger function at every trigger-firing event for an already-created trigger; exact firing-time behavior MUST be verified against the selected PostgreSQL target version and actual call path.
>
> **I1-O4b If `SECURITY DEFINER` is selected.** The function executes with the privileges of the function owner (not the caller), per PostgreSQL function security rules, and therefore requires strict hardening: pinned safe `search_path`; fully qualified object references; restricted function ownership; no untrusted schema writable by runtime roles; minimal owner privileges; no dynamic SQL from untrusted input; and no unnecessary EXECUTE grants. `SECURITY DEFINER` MUST NOT be used as a shortcut to bypass least-privilege design. The effective invoking role/call path still matters for who can cause the triggering DML and must be verified.
>
> **I1-O5 Privileges to create, alter, or drop trigger (distinct operations).** **Create (or replace) trigger:** PostgreSQL 17 documentation requires the appropriate privilege on the table (`TRIGGER` privilege on the table, or table ownership as applicable) and `EXECUTE` privilege on the trigger function at trigger-creation time. This creation-time `EXECUTE` requirement does **not** by itself imply that runtime roles must receive direct `EXECUTE` merely for an already-created trigger to fire; trigger firing is system-initiated when the triggering table event occurs. **Alter trigger:** PostgreSQL 17 documentation requires ownership of the table on which the trigger acts. **Drop trigger:** PostgreSQL 17 documentation requires ownership of the table for which the trigger is defined. `TRIGGER` privilege MUST NOT be presented as general authority to alter or drop triggers. Ordinary runtime/executor roles MUST NOT have TRIGGER, DDL, or table-owner rights on `authz.bindings`.
>
> **I1-O6 Trigger firing vs direct function invocation.** These are distinct: (1) **system-initiated trigger invocation** occurs when an existing trigger fires because a triggering event happens on the table; (2) **direct function invocation** occurs when a user/application calls the function explicitly. Direct invocation of `authz.enforce_binding_complete()` MUST remain restricted: revoke unnecessary `EXECUTE` from `PUBLIC` and runtime/executor roles unless a narrowly justified exception is separately approved and documented. The function's `SECURITY INVOKER`/`SECURITY DEFINER` mode and the effective invoking role in the actual protected-write call path (including any enclosing `SECURITY DEFINER` procedure) MUST be evaluated together. Exact privilege-check behavior at trigger-firing time must be verified against the selected PostgreSQL target version and actual call path; do not assume unsupported blanket rules.

**Replacement Ownership and Privilege Matrix (Revision-5 §3.4 excerpt):**

| Object | Owner | Create | Alter | Drop | EXECUTE/direct call | Runtime/executor |
|---|---|---|---|---|---|---|
| `authz.bindings` table | `authz_owner` | `authz_owner`/DBA per policy | `authz_owner`/DBA per policy | `authz_owner`/DBA per policy | N/A | No DML/DDL/TRIGGER |
| `authz.enforce_binding_complete()` | `authz_owner` | `authz_owner` | `authz_owner` | `authz_owner` | Revoke unnecessary EXECUTE from PUBLIC/runtime/executor unless narrowly justified, separately approved exception; direct invocation restricted; security mode explicitly selected | No direct EXECUTE |
| Trigger on `authz.bindings` | No independent owner (table-attached) | Table owner / superuser / role with TRIGGER privilege on table (as applicable) **and** EXECUTE on trigger function at creation time (PG 17 docs; verify target version) | Table owner (PG 17 docs; verify target version) | Table owner (PG 17 docs; verify target version) | N/A (system-initiated trigger firing is not direct user EXECUTE) | No create/alter/drop/enable-disable rights |

---

### E3 — I5 Corrected Timing Diagram and Explanation (Replacement)

**Replaces Revision-5 §4.3.**

> **I5-T1 No universal ordering.** D7 authoritative durability acknowledgement is a separate durability-contract event. It MAY overlap PostgreSQL COMMIT/synchronous replication waiting, or it MAY occur before or after the client receives SQL COMMIT success, depending on the deployment's D7 durability architecture and evidence. This specification MUST NOT prescribe a universal ordering between PostgreSQL COMMIT completion and D7 authoritative acknowledgement.
>
> **I5-T2 Separation preserved.** PostgreSQL protected transaction lifetime (Limit 1) ends at PostgreSQL transaction completion/termination. D7 authoritative durability acknowledgement deadline (Limit 2) is separate and may extend beyond or overlap commit processing depending on deployment evidence. `mark_done` is in-tx only. SQL COMMIT success alone does **not** prove D7 durability.
>
> **I5-T3 Unknown D7 confirmation.** When authoritative D7 confirmation is unavailable, the outcome is `UNRESOLVED_UNKNOWN` until resolved by authoritative D7/D5 reconciliation. No blind retry.

```mermaid
flowchart TD
    A[1. authz.begin success] --> B[2. Protected SQL + lock waits]
    B --> C[3. authz.mark_done - in tx only]
    C --> D[4. Deferred constraint-trigger execution]
    D --> E[5. PostgreSQL COMMIT processing]
    E --> F[6. Sync replication wait if applicable - may be inside COMMIT]
    F --> G[7. PostgreSQL tx completion/termination]
    G --> I[9. Final client/application outcome classification]

    D7[8. D7 authoritative durability acknowledgement\nseparate durability-contract event\nmay overlap 5/6 or occur before/after 7\nordering is deployment/D7-evidence dependent] -.-> I
    E -. may overlap depending on D7 architecture .-> D7
    F -. may overlap depending on D7 architecture .-> D7

    subgraph L1[Limit 1: PostgreSQL protected transaction lifetime]
      A
      B
      C
      D
      E
      F
      G
    end

    subgraph L2[Limit 2: D7 authoritative durability acknowledgement deadline - separate]
      D7
      I
    end
```

**Interpretation notes:**
- Stages 1-7 are inside Limit 1.
- Stage 8 is a separate D7 durability-contract event; its ordering relative to stage 7 is **not universal** and requires deployment/D7 evidence.
- Stage 9 final classification depends on I3/D5/D7 reconciliation; CONFIRMED_COMMITTED requires authoritative D7 satisfaction/resolution.

---

### E4 — I5 PostgreSQL 16.15 and `transaction_timeout` (Replacement Wording)

**Replaces/extends Revision-5 §4.1 Limit 1 mechanism table and §7 BE-5-1.**

> **I5-L1a Historical baseline vs target version.** Existing project context records a disposable **PostgreSQL 16.15** test baseline. This is **historical context requiring verification**, not proof that PostgreSQL 16.15 remains the supported/deployed target version. The currently supported/deployed target PostgreSQL version and relevant configuration MUST be verified as external evidence before relying on version-specific timeout mechanisms.
>
> **I5-L1b `transaction_timeout` version availability and behavior (external-evidence-backed, deployment verification required).** External PostgreSQL documentation indicates `transaction_timeout` was added in **PostgreSQL 17**. PostgreSQL 17 documentation states: `transaction_timeout` "Terminate[s] any session that spans longer than the specified amount of time in a transaction. The limit applies both to explicit transactions (started with `BEGIN`) and to an implicitly started transaction corresponding to a single statement." This errata therefore treats the consequence as **session termination** (not merely transaction abortion without session consequence). Session termination has connection-pool handling and recovery implications (for example, unexpected connection closure and the need for client/pool recovery logic). It does **not** by itself resolve the business outcome and does **not** prove rollback/commit state to the application; outcome classification still requires authoritative I3/D5/D7 reconciliation where applicable.
>
> **I5-L1c Prepared-transaction limitation / scope decision.** PostgreSQL 17 documentation states: "Prepared transactions are not subject to this timeout." If two-phase commit/prepared transactions are in scope for the protected path, they require separate lifecycle and recovery controls and `transaction_timeout` cannot be relied upon for them. If prepared transactions are not in scope, that exclusion MUST be recorded as an explicit scope/owner decision rather than silently assumed.
>
> **I5-L1d No invented equivalent.** `statement_timeout`, `lock_timeout`, `idle_in_transaction_session_timeout`, application deadlines, and pooler deadlines do **not** individually provide an equivalent total PostgreSQL transaction-lifetime guarantee. They may bound parts of behavior, but they MUST NOT be claimed as equivalent to a total server-side transaction-lifetime limit. If the supported/deployed target is **PostgreSQL 16.15** (or any pre-17 target), `transaction_timeout` **cannot be relied upon**; the alternative server-side transaction-lifetime strategy is an **unresolved design/evidence requirement** unless/until a complete, evidence-backed equivalent is established and owner-approved. This errata does not invent a PostgreSQL 16 substitute and does not claim rollback guarantees without evidence.

**Replacement Limit 1 mechanism rows (Revision-5 §4.1 excerpt):**

| Mechanism | What it limits | Terminates statement/tx/session? | Covers deferred trigger execution? | Covers sync replication waiting inside PG COMMIT? | On exceed | Version / evidence dependency |
|---|---|---|---|---|---|---|
| `transaction_timeout` (PG 17+) | Total time a session spends in a transaction (explicit or implicit single-statement tx) | **Terminates the session** (PG 17 docs); not merely statement-only timeout | Yes, while within transaction/session lifetime covered by the timeout | Yes, if sync wait occurs within the covered transaction/session lifetime | Session terminated; connection-pool/recovery handling required; does **not** by itself prove business outcome/rollback to application; reconcile via I3/D5/D7 as applicable | **Added in PostgreSQL 17 (external docs; verify official target-version docs). Unavailable on PG 16.x; if target is PG 16.15, cannot be relied upon. Prepared transactions are not subject to this timeout (PG 17 docs) — require separate controls or explicit out-of-scope owner decision.** |
| `statement_timeout` | Individual statement duration | Statement cancelled; tx state depends on handling | Only statement context; not total tx bound | Only that statement; not complete commit-wait guarantee | Statement error | Supported broadly; verify target behavior |
| `lock_timeout` | Lock wait | Statement error | No | No | Statement error | Verify target behavior |
| `idle_in_transaction_session_timeout` | Idle time in tx | Session/tx termination per config/docs for target version | No | No | Session/tx terminated | Verify target behavior |
| Application deadline / pooler deadline | Client-side wait | Not a DB guarantee | No DB guarantee | No DB guarantee | Client may disconnect; DB tx may continue until server-side timeout/cancel | **Cannot guarantee DB rollback alone** |

---

### E5 — I1 Composite FK Enforcement Precision (Replacement Wording)

**Replaces/extends Revision-5 §3.2 composite-FK discussion and §3.3/§6 P2 I1-B classification.**

> **I1-FK1 Exact conditions for a composite-FK state-coupling pattern.** A composite FK pattern may contribute to I1-B only if all required relational conditions are explicitly designed and verified:
> 1. **Referenced unique key:** `authz.bindings` (or equivalent authoritative binding table) has a suitable referenced unique constraint/key such as `(binding_id, state)`.
> 2. **Child-side required-state representation:** the child/coupled row (e.g., grant consumption or D5 outcome record) carries a state column/value constrained to the required terminal state, such as `state = 'done'`, through CHECK/enum/domain/trigger-enforced constraint as appropriate.
> 3. **Explicit deferral behavior:** if the binding transitions to `done` later in the same transaction, the FK/check timing MUST be explicitly deferred (`DEFERRABLE INITIALLY DEFERRED` or equivalent approved mechanism) so the constraint is evaluated at the correct commit boundary.
> 4. **Explicit UPDATE/DELETE/referential actions:** `ON UPDATE`/`ON DELETE` behavior, binding immutability/update restrictions, and child-row mutation rules MUST be explicitly specified to prevent bypass by state change, deletion, or reparenting.
>
> **I1-FK2 What this FK proves.** If correctly designed and enforced, such a composite FK can prove that, at constraint-check time, the referenced binding row exists with the required state value for that specific coupled row/reference.
>
> **I1-FK3 What this FK does not prove.** It does **not** prove: that every required protected record type is coupled; that a binding was never omitted for an uncovered table/path; that no protected business write occurred outside coupled tables; that the binding belongs to the correct D5/tx semantic context unless additional constraints encode that; that trigger/config/privilege bypass is impossible; or that I1-B is complete across all grant consumptions/D5 committed outcomes.
>
> **I1-FK4 Deferred FK alone is insufficient for complete I1-B.** A deferred composite FK alone does not prove the complete I1-B invariant. Complete I1-B requires an owner-approved coupling design covering all required record types, same-tx semantics, mutation/deletion controls, protected-procedure/privilege boundaries, and implementation/evidence verification.
>
> **I1-FK5 Status.** I1-B remains **Partially resolved / Awaiting owner-approved design and implementation evidence** until the complete coupling is specified and verified. No hypothetical schema pattern is claimed to exist in the current system.

---

### E6 — I4 Explicit Idempotency Conflict Target (Replacement Wording)

**Replaces Revision-5 §2.3 I4-N3.**

> **I4-N3 Normative INSERT (explicit conflict target).** The protected command MUST execute the D5 idempotency insert using the intended idempotency unique constraint as the explicit conflict target.
>
> **Preferred form (when constraint name is established):**
> ```sql
> INSERT INTO authz.idempotency_keys (
>   clinic_id, command, idempotency_key, payload_hash,
>   db_epoch_id, top_level_xid8, binding_id, executor_id, grant_id, outcome_state
> ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
> ON CONFLICT ON CONSTRAINT uq_idempotency_keys_d5_scope  -- ILLUSTRATIVE PLACEHOLDER: final name MUST be confirmed during separately authorized schema-design/implementation phase
> DO NOTHING
> RETURNING idempotency_id;
> ```
>
> **Constraint-name rule.** The actual unique constraint name is **not established** by Revision-5 or this errata. The name above is a clearly marked illustrative placeholder. The final constraint name MUST be confirmed during a separately authorized schema-design/implementation phase. If implementation uses the column/index-expression inference form instead, it MUST be separately owner-approved and proven to target only the intended D5 constraint; this errata prefers the explicit named-constraint form for clarity.
>
> **I4-N3a Intended-conflict scope.** Only a conflict on the intended D5 idempotency unique constraint `(clinic_id, command, idempotency_key)` is handled as the ordinary I4 idempotency conflict path (no-row result, tx remains usable, follow-up SELECT per I4-N7).
>
> **I4-N3b Unrelated constraint violations remain errors.** Violations of unrelated unique constraints, foreign keys, CHECK constraints, exclusion constraints, NOT NULL constraints, or other constraints MUST remain errors. They MUST NOT be caught, suppressed, or misclassified as an idempotency conflict. Such errors follow normal transaction/error handling and MUST NOT trigger same-key business reconciliation as if they were D5 conflicts.
>
> **I4-N3c Preserved scope.** The unique scope remains `(clinic_id, command, idempotency_key)`. `payload_hash` is comparison-only and MUST NOT be part of the unique key or conflict target.

---

## 4. Updated Classification Table

| Item | Revision-5 classification | Post-errata classification | Rationale / evidence gate |
|---|---|---|---|
| **I1** Ownership/FK/deferred-check/enforcement boundaries | Partially resolved | **Partially resolved** | E2 clarifies security-mode/privilege distinctions; E5 tightens composite-FK precision. Complete I1-B/I1-C DB enforcement not claimed. |
| **I1-A** No incomplete binding survives COMMIT | Partially resolved (per P1) | **Partially resolved** | Deferred trigger model preserved; security-mode/privilege/config verification still required. |
| **I1-B** No consumption/D5 committed outcome without matching completed binding | Partially resolved / Awaiting owner approval (per P2) | **Partially resolved / Awaiting owner approval / Blocked by implementation evidence** | E5 explicitly prevents overreading composite FK as complete enforcement. |
| **I1-C** No protected business write without required authz evidence and D5 outcome | Blocked by external evidence (per P3) | **Blocked by external evidence / implementation evidence** | No change; procedure/privilege/inventory/evidence constraints still required. |
| **I4** Concurrent idempotency conflict recovery | Technically resolved in specification | **Technically resolved in specification** (mechanism) with **Awaiting owner approval** for retention/cleanup policy and constraint-name finalization | E1/E6 clarify behavior; no durable preclaim/sentinel added. |
| **I4 rolled-back different-payload D5 edge case** | Unresolved / Awaiting owner approval | **Unresolved / Awaiting owner approval** | Preserved unchanged. |
| **I5** PG tx timeout vs D7 acknowledgement deadline | Partially resolved | **Partially resolved** | E3/E4 clarify timing/PG version constraints; deployment/D7 evidence still required. |
| **I5 Limit 1 on PG 16.15 target** | Implicit/under-specified | **Blocked by external evidence / design decision required** if PG 16.15 remains target (`transaction_timeout` unavailable); otherwise **Blocked by external evidence** | External docs indicate `transaction_timeout` added in PG 17; target must be verified. |
| **G1** Signed grant protocol | Not closed | **Not closed** | Specification/errata only. |
| **G2** Transaction-bound authorization | Not closed | **Not closed** | Specification/errata only. |

---

## 5. Evidence and Owner-Decision List

### PostgreSQL Version / Documentation Checks Still Required (External Evidence)

| ID | Required check | Why |
|---|---|---|
| **EV-PG-01** | Confirm currently supported/deployed PostgreSQL target version (historical 16.15 baseline is not proof). | E4, I5-L1 mechanism selection. |
| **EV-PG-02** | Verify official PostgreSQL documentation for `transaction_timeout` availability/semantics on target version. PG 17 docs: terminates session after too long in a transaction (explicit or implicit single-statement tx); prepared transactions not subject to timeout. Confirm deployed target version/behavior and prepared-transaction scope decision. | E4. |
| **EV-PG-03** | Verify trigger creation/alter/drop privilege rules on target PG version. PG 17 docs: CREATE TRIGGER requires TRIGGER privilege on table (or ownership as applicable) and EXECUTE on trigger function at creation time; ALTER TRIGGER requires table ownership; DROP TRIGGER requires table ownership. Verify target-version specifics and any call-path implications. | E2. |
| **EV-PG-04** | Verify trigger-function security mode behavior (SECURITY INVOKER vs SECURITY DEFINER), effective invoking role in actual protected-write call path (including enclosing SECURITY DEFINER procedures), direct-invocation EXECUTE controls, and whether/what privilege checks apply at trigger-firing time for an already-created trigger on target version. | E2. |
| **EV-PG-05** | Verify `session_replication_role`/trigger-bypass configuration privilege behavior on target version/config. | I1 residual bypass. |
| **EV-PG-06** | Verify FK/deferrable constraint/constraint-trigger behavior and locking semantics on target version/config. | E5, I1. |

### Deployment-Specific D7 / Retention / Privilege / Schema Decisions Still Outstanding

| ID | Outstanding decision/evidence | Owner / gate |
|---|---|---|
| **OD-D7-01** | D7 authoritative durability acknowledgement mechanism: where generated, ordering relative to PG COMMIT, owner, deadline enforcement, and evidence. | Owner approval + deployment evidence. |
| **OD-D7-02** | Physical/storage fencing and failover evidence supporting D7/D6 claims. | External evidence. |
| **OD-RET-01** | Idempotency record retention duration and cleanup/archival policy; authoritative reconciliation availability during retention period. | Owner decision. |
| **OD-PRIV-01** | Final trigger-function security mode selection (SECURITY INVOKER recommended by errata; DEFINER only with approved hardening). | Owner approval. |
| **OD-PRIV-02** | Runtime/executor role privilege inventory; confirmation no direct DML/DDL/TRIGGER/bypass privileges. | Implementation/evidence. |
| **OD-SCHEMA-01** | Final D5 idempotency unique constraint name for `ON CONFLICT ON CONSTRAINT ...`. | Separately authorized schema-design/implementation phase. |
| **OD-SCHEMA-02** | Owner-approved I1-B coupling design (composite FK/trigger/procedure pattern) covering all required record types. | Owner approval + implementation evidence. |
| **OD-I4-01** | Bounded retry policy for I4-N7a/I4-N7b unresolved reconciliation cases. | Owner decision. |
| **OD-I5-01** | Alternative server-side total transaction-lifetime strategy if target PG lacks `transaction_timeout`. | Design decision + evidence. |

---

## 6. Compatibility Statement (D1-D7, G1-G9)

| Item | Compatibility | Notes |
|---|---|---|
| **D1 Logical authority** | Preserved | No change. |
| **D2 Local fencing token** | Preserved | No change. |
| **D3 External authority / fail-closed** | Preserved | No change. |
| **D4 Monotonic authority / anti-rollback** | Preserved | No change. |
| **D5 Same-transaction consumption / idempotency** | Preserved | E1/E6 clarify conflict handling and retention; no durable preclaim/sentinel/separate reservation tx added; same-key/same-payload and different-payload rules preserved; rolled-back different-payload edge case remains unresolved. |
| **D6 Freshness / fencing / epoch-safe recovery** | Preserved | No change. |
| **D7 Authoritative durability quorum** | Preserved / clarified | E3/E4 remove ordering conflation and make D7 acknowledgement separation explicit; no silent amendment to D7 meaning. |
| **G1 Signed grant protocol** | Preserved (open) | Errata is specification-only; G1 not closed. |
| **G2 Transaction-bound authorization** | Preserved (open) | Errata is specification-only; G2 not closed. |
| **G3-G9** | Preserved | No gap definition changed or closed. |

**No accepted D1-D7 decision or G1-G9 gap definition was silently changed.** E3/E4 are unavoidable clarifications to prevent incorrect implementation inference; they narrow/clarify timing and version assumptions without changing accepted decision intent.

---

## 7. Final Status Summary

| Item | Final status | Notes |
|---|---|---|
| **I1** | **Partially resolved** | Ownership/security-mode/FK boundaries clarified (E2/E5); complete I1-B/I1-C enforcement not claimed; privileged bypass/config/version evidence remains. |
| **I4** | **Technically resolved in specification** | Option A remains sole normative mechanism; E1/E6 clarify follow-up SELECT no-row/unrecognized-outcome handling, retention, and explicit conflict target. Rolled-back different-payload edge case remains **Unresolved / Awaiting owner approval**. Constraint-name finalization and retention policy remain owner decisions. |
| **I5** | **Partially resolved** | Two-limit model preserved; E3 corrects overlap/ordering diagram; E4 constrains `transaction_timeout` by target PG version. D7 mechanism/ordering evidence and server-side total tx-lifetime strategy (especially if PG 16.15 target) remain **Blocked by external evidence / design decision required**. |
| **G1** | **Not closed** | Specification/errata only; no implementation authorization/evidence. |
| **G2** | **Not closed** | Specification/errata only; no implementation authorization/evidence. |

---

## 8. Errata Completion Checklist

- [x] E1 addressed: follow-up SELECT separate READ COMMITTED statement; no-row fail closed; unrecognized/non-reconcilable outcome fail closed; unresolved reconciliation with bounded retry only under explicit policy; retention/cleanup owner decision; no preclaim/sentinel/separate reservation tx.
- [x] E2 addressed: security mode explicitly required; INVOKER/DEFINER conditions; trigger creation (TRIGGER on table or ownership as applicable + EXECUTE on trigger function at creation time) distinguished from system-initiated trigger firing, direct function invocation, effective invoking role/call path (including enclosing SECURITY DEFINER procedure), and ALTER/DROP table-ownership authority (not TRIGGER privilege as general alter/drop authority); no unsupported blanket firing-time privilege-check claim; direct EXECUTE restricted; function ownership != owner-privilege execution.
- [x] E3 addressed: D7 may overlap PG COMMIT/sync replication wait; no universal ordering; deployment/D7 evidence dependent; UNRESOLVED_UNKNOWN preserved; SQL COMMIT success != D7 proof.
- [x] E4 addressed: PG 16.15 historical baseline vs target verification; PG 17 `transaction_timeout` documented as session termination for explicit/implicit transactions, with connection-pool/recovery implications and no business-outcome/rollback proof to application; prepared transactions not subject to timeout (separate controls or explicit out-of-scope owner decision); no PG 16 equivalent invented; alternative strategy unresolved if unavailable.
- [x] E5 addressed: exact composite-FK conditions; proves/does-not-prove; deferred FK alone insufficient; I1-B awaiting owner-approved design+implementation evidence; no hypothetical pattern claimed.
- [x] E6 addressed: explicit named-constraint preferred; illustrative placeholder clearly marked; unrelated constraint violations remain errors; unique scope preserved; payload_hash comparison-only.
- [x] No implementation, repository source modification, database access, register modification, or Git operation occurred.
- [x] Revision-5 source document not modified.
- [x] D1-D7 and G1-G9 preserved; G1/G2 not closed; no implementation readiness claimed.
- [x] Rolled-back different-payload D5 edge case remains unresolved/awaiting owner approval.

*End of WP1 Revision-5 Errata — Six Narrow PostgreSQL Correctness Clarifications.*
