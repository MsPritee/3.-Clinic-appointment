# CF-SEC-1-B — Owner Decision Record

**Status:** PARTIALLY COMPLETE — documentation-only correction. No implementation, database access, migration, schema, role, policy or credential change was made.
**Purpose:** Consolidated record of owner decisions required before Phase 1 implementation.
**Authority:** Owner instructions dated 2026-11-25; imported prior owner decision for ANCHOR-2 (2026-11-14).
**Rule:** Engineering recommendations are not owner approvals. Items marked `PENDING`, `BLOCKED` or `NEEDS OWNER DECISION` are not decisions. This record does not authorize Phase 1.

---

## 1. Imported owner decision — ANCHOR-2

The following decision is imported verbatim from the owner's previously established approval. It is recorded as APPROVED, with its mandatory conditions preserved in full. Implementation is not authorized by the decision itself.

> ### ANCHOR-2 — Owner Decision
>
> **Decision: APPROVED — Option D (Hybrid signing-key custody with owner-controlled authority).**
>
> The ClinicFlow owner explicitly approves Option D, subject to the following mandatory conditions:
>
> 1. Protected private-key storage.
> 2. Restricted signing access, limited to authorized components and operations.
> 3. Auditable signing-key operations.
> 4. Defined key rotation and revocation procedures.
> 5. Independent recovery controls.
> 6. ClinicFlow owner retains authority over the signing identity.
> 7. No mandatory paid external signing service, HSM, KMS, or equivalent infrastructure for the initial implementation.
> 8. Any adoption of an external signing, HSM, KMS, or key-management service requires separate evaluation and explicit owner approval.
> 9. Historical signature verification must remain possible after key rotation or revocation.
>
> **Implementation status:** NOT YET IMPLEMENTED.
>
> **Approval status:** APPROVED.
>
> **Implementation authorization:** This decision does not independently authorize implementation. Phase 1 remains subject to its separate security gates and explicit implementation approval.
>
> **Source:** Explicit owner approval in the earlier ClinicFlow project conversation, subsequently available in ChatGPT project context.
>
> **Decision date:** 2026-11-14 (original approval conversation; verify against conversation history before recording as an exact date).

**Recording note:** The approval text above is reproduced from the owner's 2026-11-25 instruction. The original conversation record is not present in this repository; the date is recorded with the owner's own verification caveat and is not independently evidenced here.

---

## 2. Decision register (current state)

| ID | Decision | Recorded status | Notes |
|---|---|---|---|
| **ANCHOR-1** | Integrity anchor mechanism. | **Option D SELECTED — final wording confirmation OUTSTANDING.** | Selection recorded per owner instruction 2026-11-25. Option D is consistent with imported ANCHOR-2 Option D. Final wording must be confirmed before it is treated as a closed decision. |
| **ANCHOR-2** | Signing key identity and custody. | **APPROVED — Option D, with 9 mandatory conditions (§1).** | Imported owner decision. Not yet implemented. Does not authorize Phase 1. |
| **ANCHOR-3** | External service or controlled store. | `NEEDS OWNER DECISION` — preserved unresolved. | Condition 7/8 of ANCHOR-2 constrain external service adoption. |
| **ANCHOR-4** | Retention period. | `NEEDS OWNER DECISION` — preserved unresolved. | — |
| **ANCHOR-5** | Verifier identity and independence acceptance. | `NEEDS OWNER DECISION` — preserved unresolved. | — |
| **ANCHOR-6** | Read-only verification role and comparison grant. | **BLOCKED — depends on OD-5.** | No grant may be approved or provisioned until OD-5 is closed. |
| **ANCHOR-7** | Keyed fingerprint mode. | `NEEDS OWNER DECISION` — preserved unresolved. | — |
| **O10** | Patient DB policy (clinic-wide; no patient self-predicate). | **Option B — ENGINEERING RECOMMENDATION ONLY. NOT APPROVED.** | Accepting deferral requires explicit risk acceptance + documented compensating controls. Silence is not acceptance. G2-20 stays open. |
| **O12** | Q8 acknowledgment (getter names, remove GUC reads/writes, grep gate). | **UNRESOLVED — preserved.** | — |
| **OD-5** | G2 live-database evidence capture authorization. | **BLOCKED — NOT APPROVED. No execution authorized.** | See §3 for the required explicit scope distinctions. |
| **OD-16** | Integrity anchor key/custody residual. | `NEEDS OWNER DECISION` — preserved unresolved. | — |
| **OD-1/4/7/8/9/13/17/18** | Remaining OD items from the 0.9 series. | Preserved unresolved as recorded in `SR02_OWNER_DECISION_AND_AUTHORIZATION_PACKAGE_0_9L.md` and `CLINICFLOW_STATUS.md`. | No change made. |
| **O1–O9, O11** | Previously recorded owner decisions (2026-11-08). | Preserved with their recorded conditions. Not reopened. | This correction does not alter them. |

---

## 3. OD-5 — required explicit scope (not an approval)

The G2 evidence runbook (`CF_SEC_1_C_G2_EVIDENCE_RUNBOOK.md`) does **not** authorize execution. Any future OD-5 approval must explicitly distinguish the following four points:

| # | Required explicit distinction | Current state |
|---|---|---|
| 1 | Permission to create/use a disposable test database. | NOT GRANTED |
| 2 | Permission to execute the specified read-only evidence commands. | NOT GRANTED |
| 3 | No permission to modify migrations, schemas, roles or policies. | CONSTRAINT TO BE RECORDED IN APPROVAL |
| 4 | No production database access. | CONSTRAINT TO BE RECORDED IN APPROVAL |

**OD-5 remains BLOCKED.** Nothing in this document authorizes database contact, evidence capture, or execution of the runbook.

---

## 4. Mapping — 13 independent-review findings to owner decisions and technical disposition

Source: `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_0_9J.md` §13.1 (independent verdict `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`). No finding is closed by this correction. Columns `Severity`, `Blocks implementation`, `Correction` and `Verification evidence` are reproduced from the source register. Owner-decision mappings are marked `source` when the finding cites the decision, and `inferred` when engineering mapped it from related context; inferred mappings are not owner decisions.

| Finding | Severity (source) | Blocks implementation (source) | Owner decision / dependency | Correction (source) | Verification evidence (source acceptance test) | Status |
|---|---|---|---|---|---|---|
| **IR-01** | Critical | Yes | O3 (`source`); O2 and OD-5 (`inferred` via Phase 1 authorization) | Migrate to approved F9 v2; revoke full privilege set. | Auth-only `EXECUTE`; runtime deny `SELECT`/`INSERT`/`UPDATE`/`DELETE`; atomic context tests. | Not implemented. |
| **IR-02** | Critical | Yes | OD-4, ANCHOR-6 (`inferred`; source cites 0.9D AF-14 / 0.9J §9.2) | Redact token before enqueue; hash-only outbox. | Outbox redaction test; hash-only assertion. | Not implemented. |
| **IR-03** | Critical | Yes | OD-5, ANCHOR-1–7 (`source`: 0.9J anchors; OD-5) | Owner anchor decisions + implementation. | V0–V12 execution + anchor receipt. | Blocked (ANCHOR-2 approved; ANCHOR-1 D selected pending wording; ANCHOR-6 blocked by OD-5). |
| **IR-04** | High | Yes | O3 (`source`) | Implement F7 v2; preserve lock order. | Rotation negative/positive tests. | Not implemented. |
| **IR-05** | High | Yes | O2 (`source`) | Apply migration; runtime-principal NT tests. | NT runtime `42501` assertions. | Not implemented. |
| **IR-06** | High | Yes | U3, O2 (`source`) | Move reset to auth function; U3 decision. | Reset flow evidence tests. | Not implemented. |
| **IR-07** | High | Yes | AF-18 (`source`); Stage 5 role work (`inferred`) | Revoke runtime user DML; post-check. | Negative runtime-insert test. | Not implemented. |
| **IR-08** | High | **Partially** | D-04/D-05 (`source`); Stage 5 (`inferred`) | Specify F22 algebra; definer grant plan. | Golden F21/F22 tests; definer ACL tests. | Design incomplete; **finding not closed**. Source blocker status is `Partially` — not downgraded. |
| **IR-09** | Medium | No | D-11 (`source`) | Probe all engines. | Multi-engine readiness tests. | Not implemented. |
| **IR-10** | Medium | No | D-12 (`source`); O7 (`inferred`) | Implement engine + filter. | Log redaction tests. | Not implemented. |
| **IR-11** | Medium | No | O8 (`source`) | Add cutover plan. | Rollback/mixed-version tests. | Not implemented. |
| **IR-12** | Low | No | D-15 (`source`); OD-5 for evidence (`inferred`) | Execute N7a–N7o + NT. | N7a–N7o execution. | Not started. |
| **IR-13** | Informational | **Yes (for evidence phase)** | ANCHOR-1–7, O10, O12, OD items (`source`: owner register) | Obtain decisions. | None. | Finding **not closed**. Decision recording advanced (ANCHOR-2 approved, ANCHOR-1 D selected) but O10/O12/OD-5/ANCHOR-3–7 and other ODs remain open; source blocker status preserved. |

---

## 5. Authorization statement (NOT COMPLETE)

> Phase 1 implementation is **NOT AUTHORIZED**. ANCHOR-2 approval does not change this. Required before authorization: final ANCHOR-1 wording confirmation; OD-5 closure with the four explicit scope distinctions; ANCHOR-6 unblocking; O10 risk acceptance (if Option B is taken); O12 resolution; and closure of remaining ODs.

Signed owner record: ____________________  Date: ______________

---

*This file is a documentation-only correction. It imports one existing approval, records one selection with outstanding wording, preserves all unresolved decisions, and maps the 13 independent findings. It invents no approvals and authorizes no implementation.*
