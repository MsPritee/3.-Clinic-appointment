# SR-02 Phase 1 — Targeted Final Design Correction 0.9F

**Date:** 2026-11-12
**Document class:** Design/documentation correction only; input to independent re-review. No implementation.
**Status:** Documentation only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, deployment, commit, push or merge was performed or changed. No database was contacted. No SQL, Alembic, pytest or any other database-touching command was executed. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**. O10 and O12 remain `PENDING` and G2-only.
**Artifact under correction:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md`. 0.9E is **not** edited or rewritten. This document states every correction and anchors it to the 0.9E text it supersedes. Where 0.9E and this document differ on the topics in §3, this document governs; 0.9E governs everywhere else.
**Historical verdicts preserved:** 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D remains `DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9E remains `0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`. None is rewritten, upgraded or downgraded here.
**Review outcome addressed:** the Phase 0.9F authorization prompt records defects found in the independent review of 0.9E. No separate 0.9E review artifact exists in the working tree at correction time. This document does not invent review evidence and does not claim that any reviewer has re-reviewed it.
**Final status:** **`0.9F DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`** (see §16). This is a documentation-review status only. It is not independent approval, not implementation readiness, not a test result, not G2 closure, not Stage 5 authorization and not Phase 1 or production authorization.

## Status vocabulary

| Tag | Meaning in this document |
|---|---|
| **VERIFIED IN SOURCE** | Read directly from the working tree at correction time. |
| **VERIFIED IN 0.9C / 0.9D / 0.9E** | Read directly from the named prior artifact. |
| **VERIFIED IN 0.09** | Read directly from the authoritative owner-decision record `SR02_PHASE0_SLICE_0_09.md`. |
| **PROPOSED** | A design mechanism specified by this correction; not implemented and not approved. |
| **SPECIFIED — NOT EXECUTED** | A test or check is fully specified (principal, state, operation, expected result, evidence) but has not been run. This is the **only** status any test may carry in this document. |
| **BLOCKED** | Cannot be assessed or executed without an owner authorization or external evidence (currently `OD-5`). |
| **NEEDS OWNER DECISION** | A product, governance or operations choice that this document may not make. |
| **NOT VERIFIED** | A fact that could not be established from the inspected tree and documents, and is not covered by a specific authorization blocker. |
| **DOCUMENTED** | A rule or acceptance criterion is written here. It is not evidence that any mechanism exists or was executed. |

No row in this document is marked "passed", "green", "runtime-verified" or "verified at runtime". The words "proof" and "prove" refer to a documented argument or a specified evidence set, never to an executed test.

---

## 0. Executive summary

The independent review of 0.9E identified four substantive design defects and one cross-document consistency requirement. This correction resolves them **in text** without reopening any recorded owner decision:

| # | Review finding | Correction | Sections |
|---|---|---|---|
| 1 | The authentication-outbox inventory, deletion, redaction and verification predicates differ. The deletion step can delete sent rows before redaction; the inventory detects rows the purge does not clean; unknown statuses/kinds are not handled. | One canonical, fail-closed classifier used conceptually by inventory, classification, deletion, redaction, verification and the worker gate. Explicit non-sent deletion; sent rows are redacted, never deleted; unknown statuses/kinds are quarantined; measurable proof counts; worker activation remains fail-closed. | §4, §8.4, §9 (NT-44–NT-53), §10 (T-30/T-31), §11, §12, Appendix C |
| 2 | DST labels cannot distinguish two UTC instants that map to the same local wall-clock time during fall-back. The "at most one hour" loss claim is unsupported. Python/PostgreSQL tzdata parity is not detected or controlled. | Exact slot identity includes UTC instant, IANA zone, local wall clock, offset and reliable abbreviation. Exact label format always includes the offset. Internal fall-back overlaps produce two distinguishable labels. The loss bound is restated correctly. tzdata versions are pinned, fingerprinted, compared and fail closed; golden parity tests are specified. | §5, §8.5, §9 (NT-54–NT-60), §10 (T-32/T-33), §11, §12 |
| 3 | 0.9E's G-H gate adds "OD-16 equivalence answered" to O11's four prerequisites, risking an unintended fifth Stage 5 prerequisite and confusing Stage 5 readiness with G2 evidence. | O11 is preserved verbatim with exactly four prerequisites. OD-16 remains a separate, non-blocking governance question. G-H is corrected to require only O11's four prerequisites. G2 stays `PARTIAL`; O11 prerequisites are not G2 evidence. | §6, §8.6, §8.7, §12 |
| 4 | The 0.9E concurrency matrix does not explicitly test two concurrent first-time bookings with the same normalized email, different phones, different idempotency keys and no existing patient. | New test **NT-43** specifies two real connections/transactions, a barrier, the common email advisory lock, exact assertions and fail-closed conflict variants. It is added to the patient section, the NT matrix, acceptance criteria, threat model and verification plan. | §7, §9 (NT-43), §10 (T-26/T-34), §11, §12 |
| 5 | Cross-document references to outbox cleanup, worker activation, auth-token exposure, DST, slot labels, timezone parity, patient dedup, locks, O11, OD-16, G-H, G2, Stage 5 and Phase 1 are inconsistent after the four corrections. | Every affected historical statement has a forward reference here and in tracker §30. 0.9C/0.9D/0.9E are not edited. No OD is renumbered or reused. | §14, §16, Appendix A |

**What did not change.** O1–O9, O11, `D-Q2` and `D-Q5` remain authoritative. `OD-1`–`OD-18` keep their subjects; no new OD is created. The 0.9C and 0.9D verdicts are historical and unchanged. The three critical source residuals remain open: AF-14 (raw reset/verification token in `notification_outbox.body`), AF-15 (worker claims any pending kind and uses the runtime DSN) and AF-18 (runtime can insert `users`). This document adds design controls; it does not close them in code.

**What this document is for.** It gives the next independent reviewer one place to check the five corrections, the canonical outbox classification, the exact DST slot/label contract, the corrected O11/G-H governance, the new patient-concurrency test and the updated negative-test/threat/gate programme, without reconciling 0.9C, 0.9D, 0.9E, `0_09` and the tracker by hand.

### 0.1 Deliverable map

| Required deliverable | Where |
|---|---|
| Purpose, scope, authority, method | §1 |
| Source and revision basis, pre-edit report, discrepancies | §2 |
| Five-finding correction matrix | §3 |
| Canonical auth-outbox classification, deletion/redaction/quarantine, proof counts, worker gate | §4, Appendix C |
| Exact DST slot identity, label format, overlap/gap behavior, impact, tzdata parity, golden tests | §5 |
| O11/G-H/OD-16/G2 reconciliation | §6 |
| Same-email/different-phone patient concurrency test | §7 |
| Consolidated control and cross-reference corrections | §8 |
| Updated negative-test matrix (NT-01–NT-60) | §9 |
| Updated threat-model references | §10 |
| Acceptance criteria | §11 |
| Sequencing and gates (G-A–G-K) | §12 |
| Residuals, blockers and unresolved decisions | §13 |
| Cross-document forward-reference map | §14 |
| Evidence checklist | §15 |
| Consistency results and final status boundary | §16 |
| 0.9E anchors superseded | Appendix A |
| Review questions | Appendix B |
| Outbox specification skeleton | Appendix C |

---

## 1. Scope, authority and method

### 1.1 Objective

Correct the specific design defects in 0.9E in documentation, so that a further independent review can decide whether the design is coherent. "Correct" means: verify the finding against the text and the source; state the corrected rule; state what remains open; and preserve every prior verdict and owner decision.

### 1.2 Non-negotiable constraints

1. **Documentation only.** No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, deployment or production configuration change.
2. **No execution.** No database connection, migration run, catalog query, test run, credential use, container start or deployment. No commit, tag, push or merge.
3. **No reinterpretation.** O1–O9, O11, `D-Q2` and `D-Q5` are quoted or cited, never widened, narrowed or reassigned. No new owner approval is invented.
4. **No silent dismissal.** A finding is either corrected with a normative rule, or recorded as `NEEDS OWNER DECISION` / `BLOCKED` / `NOT VERIFIED` with the reason.
5. **No false evidence.** No test is "passed". No catalog fact is asserted. Every database-dependent claim is `BLOCKED` (`OD-5`).
6. **No historical rewrite.** 0.9C, 0.9D and 0.9E are not edited. Superseded statements are re-pointed here and in tracker §30.
7. **No status inflation.** The final status is a documentation-review status only.

### 1.3 Method

1. Inspect Git branch, HEAD, working-tree status and the security-document set.
2. Read 0.9C, 0.9D, 0.9E, the master tracker, `0_09`, `0_08C` and the source files named in §2.
3. For each review finding, locate the exact 0.9E text and the exact source behavior.
4. Write the corrected rule so that it is implementable and testable without changing a recorded decision.
5. Search the security-document set for affected references and build the forward-reference map in §14.
6. Run documentation consistency checks only (§16.1). No test, SQL, database or deployment command is run.

### 1.4 What this document does not do

- It does not edit or supersede 0.9C, 0.9D or 0.9E as historical artifacts. It is the correction layer over 0.9E for the topics in §3.
- It does not authorize implementation, `OD-5` baseline capture, Slice R1, Phase 1, Stage 5, a migration, a credential change or a deployment.
- It does not close G2 and does not move any gate.
- It does not add, remove or modify a repository test.
- It does not claim that the outbox is safe, that DST parity exists, that the patient race is fixed, or that the worker can be activated.

---

## 2. Source and revision basis

### 2.1 Pre-edit state observed

`VERIFIED IN SOURCE` at correction time:

| Item | Observed value |
|---|---|
| Branch | `main` |
| HEAD | `6bb269f89923868b0564595c143c7f6b0c731d8d` (`6bb269f first commit`) |
| Tracked modification | `docs/security/STAGE4_SECURITY_REMEDIATION.md` (`M`) |
| Untracked security documents | 0.8B, 0.8C, 0.09, 0.09A, 0.9B, 0.9C, 0.9D, 0.9E, `SR02_PHASE1_PREIMPLEMENTATION_GATE.md` |
| 0.9C on disk | Present, 57,430 bytes |
| 0.9D on disk | Present, 181,465 bytes |
| 0.9E on disk | Present, 117,333 bytes, 1,535 lines |
| Tracker on disk | Present, 115,965 bytes, 1,563 lines, sections §0–§29, latest appended section §29 |
| 0.9F on disk before this correction | Absent |
| 0.9E independent-review artifact | Absent |

There is **no discrepancy** between this observed branch/HEAD/untracked set and the state reported before drafting. The discrepancy is internal to 0.9E and source-versus-design, recorded in §2.4.

### 2.2 Artifacts read in full or in the relevant sections

| Artifact | Role |
|---|---|
| `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` | Artifact under correction; §§6–8, 10, 14, 16, 19–22 and appendices are the supersession targets |
| `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` | Detailed design; §§5.7, 7.3, 7.5, 13.7, 15.2, 19.2 and Appendix B/D |
| `docs/security/SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | Original gate and `OD-1`–`OD-9` register |
| `docs/security/SR02_PHASE0_SLICE_0_09.md` | Authoritative O1–O12, `D-Q2`, `D-Q5`, O11 and its exact four prerequisites (§5.11, §14.5) |
| `docs/security/SR02_PHASE0_SLICE_0_08C.md` | Authoritative ledger, context and trusted-identity design |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Master tracker; §0 status table and §§24–29 |
| `backend/app/models/platform.py` | `NotificationOutbox`: free-text `kind`, status enum, body/subject fields |
| `backend/app/models/enums.py` | `OutboxStatus = pending | sent | failed` |
| `backend/app/services/notifications.py` | `enqueue_email`, `process_outbox` (no `kind` filter) |
| `backend/app/api/v1/auth.py` | Raw reset/verification token in outbox bodies; `kind` values |
| `backend/app/services/patients.py` | `find_patient`, `find_or_create_patient`, normalization and backfill |
| `backend/app/services/availability.py` | `generate_slots`, `normalize_requested_start`, `bookable_slot` |
| `backend/app/core/time.py` | `combine_local`, `fold=0`, `is_nonexistent_local` |
| `backend/app/core/security.py` | `auth_token_dedupe_key` digest contract |
| `backend/app/worker.py` | Runtime DSN and claim path |
| `backend/pyproject.toml` | `requires-python >=3.11`; no `tzdata` dependency |
| `backend/Dockerfile` | `python:3.13-slim` |
| `docker-compose.yml` | `postgres:17-alpine` |
| `docs/security/SR02_PHASE0_SLICE_0_09.md` §5.11/§14.5 | O11 verbatim and the four prerequisites |

### 2.3 Source facts confirmed

`VERIFIED IN SOURCE`:

- `OutboxStatus` contains exactly `pending`, `sent`, `failed`. It does **not** contain `sending` or `retrying`.
- `notification_outbox.kind` is `String(60)`, `NOT NULL`, with no enum type and no check constraint. Any string of up to 60 characters can be stored.
- `process_outbox` selects all `status='pending'` rows due for delivery with **no `kind` filter** and passes `subject`/`body` to the sender.
- Auth enqueue paths emit `kind="password_reset"` and `kind="email_verification"` and place the raw token in `body`.
- Non-auth enqueue paths emit `appointment_confirmed`, `appointment_cancelled`, `appointment_rescheduled`, `payment_receipt`, `appointment_reminder`.
- No `invitation`, `magic_link`, `one_time_code` or OTP kind exists in the inspected application source. The kind column's free-text nature means deployed data could still contain one; that is `BLOCKED` (`OD-5`), not assumed.
- `auth_token_dedupe_key` stores `<purpose>:<sha256(purpose:user_id:token)>`, not the raw token. B3's partial remediation is intact.
- `pyproject.toml` does not declare `tzdata`. The backend image is `python:3.13-slim`; the database image is `postgres:17-alpine`; neither is pinned by digest in the inspected files.
- The patient match predicate is `user_id OR phone OR email`, ordered oldest-first, with backfill of empty fields. `patients` has no unique constraint on `(clinic_id, phone)` or `(clinic_id, email)`.
- `generate_slots` skips a window when its **start** is nonexistent; it does not test the **end**; it pins ambiguity with `fold=0`; `normalize_requested_start` silently normalizes a naive input.

### 2.4 Discrepancies found against the previously reported 0.9E state

These are the defects this correction addresses, not edits to 0.9E:

| # | 0.9E location | Observed inconsistency |
|---|---|---|
| D-1 | §7.3 | Inventory uses `kind IN ('password_reset','email_verification') OR body ~* '(token=|reset-password|verify-email)'`; the purge uses only `reset-password?token=` / `verify-email?token=`. The inventory predicate is broader than the purge predicate. |
| D-2 | §7.3 step 3 | The `DELETE` has no `status` predicate. It can delete `status='sent'` rows before step 4 attempts to redact them. |
| D-3 | §7.3 step 3 | It names `sending`, but the current enum has no `sending`. It does not distinguish current known statuses from unknown/future statuses or from inconsistent `sent_at`. |
| D-4 | §7.3–§7.5 | No single canonical classification function; inventory, delete, redact and verify each carry separate regexes; drift is possible. |
| D-5 | §7.4 | The allowlist is explicit, but the worker claim does not also re-check the canonical auth-sensitive classification, and redacted-row marker handling is unspecified. |
| D-6 | §8.3 | "A clinic loses at most one hour of bookable slots" is unsupported when the boundary-skip policy rejects an entire window. |
| D-7 | §8.3 | The policy covers ambiguous **boundaries** but does not state what happens to an unambiguous window that spans an **internal** fall-back overlap. |
| D-8 | §8.3/§8.5 | No exact user-facing label format and no rule that the offset must always be present; a repeated local time can be ambiguous. |
| D-9 | §8.4/§8.5 | No tzdata version source, pinning, detection, fail-closed behavior or golden fingerprint parity. |
| D-10 | §19 G-H | G-H requires both O11's four prerequisites **and** an OD-16 equivalence answer. O11 authorized exactly four prerequisites; this risks a fifth. |
| D-11 | §16 | No same-email/different-phone concurrent first-booking test. |
| D-12 | §20.4 | "Skipped DST windows ... removes one hour" repeats the unsupported bound. |
| D-13 | §10.4/§20.1 | Residual text links `FORCE RLS` to `OD-16`, G-H and Stage 5 without explicitly separating the four Stage 5 prerequisites from G2 evidence. |

### 2.5 Evidence classes used

| Class | Count/scope |
|---|---|
| `VERIFIED IN SOURCE` / prior artifacts | Per-finding evidence in §§4–7 |
| `SPECIFIED — NOT EXECUTED` | All NT rows (§9), the outbox proof run, the tzdata parity suite, the patient concurrency test |
| `BLOCKED` | Every live catalog/ACL/policy/function-owner assertion; deployed outbox kinds/counts; backup/PITR window; all of §13.2 |
| `NOT VERIFIED` | Python/PostgreSQL tzdata versions and runtime behavior; actual deployed notification kinds |
| `NEEDS OWNER DECISION` | `OD-1`, `OD-4`, `OD-5`, `OD-7`, `OD-8`, `OD-9`, `OD-10`–`OD-18` as stated in 0.9E §18; `OD-16` equivalence only |

---

## 3. The five correction findings and their disposition

### 3.1 Disposition vocabulary

| Disposition | Meaning |
|---|---|
| **CORRECTED** | The defect is removed by a normative rule in this document, with no change to a recorded owner decision. |
| **CORRECTED — OWNER DECISION REMAINS** | The text is corrected, but a product/governance choice stays open and is named. |
| **BLOCKED** | Correction is complete in text, but evidence cannot exist without `OD-5` or another authorization. |
| **DOCUMENTARY** | The correction is a consistency/forward-reference change; no new mechanism is required beyond §4–§7. |

### 3.2 Correction matrix

| ID | Review finding | 0.9E evidence | Exact correction | Where | Disposition | Remaining limitation |
|---|---|---|---|---|---|---|
| **F-0.9F-1** | Outbox inventory/classify/delete/redact/verify predicates diverge; sent rows can be deleted; unknown kinds/statuses are unsafe; no measurable cleanup proof or hard worker gate | §7.1–§7.7, §14 C-1–C-10, §16 NT-30–NT-35 | One canonical classifier; explicit non-sent deletion by status; sent rows redacted only; unknown status/kind quarantined and fail closed; six proof counts; raw token-pattern scan; worker claim double-filtered and disabled until independent acceptance; predicate-parity and drift controls; ten negative tests | §4, §8.4, §9 NT-44–NT-53, §10 T-30/T-31, §11 AC-OB-1–8, §12 G-K, Appendix C | **CORRECTED — OWNER DECISION REMAINS** (`OD-18`, `OD-13`, `OD-17`) | Actual deployed kinds, counts, backups/PITR and cleanup execution are `BLOCKED` (`OD-5`). No cleanup is claimed. |
| **F-0.9F-2** | Fall-back repeated local times are indistinguishable; "at most one hour" is false; Python/PostgreSQL tzdata parity is undetected | §8.1–§8.6, §15, §20.4 | Exact slot identity including UTC instant, IANA zone, offset and reliable abbreviation; exact label format with mandatory offset; internal overlap produces two distinguishable slots/labels; true loss bound; tzdata pinning, fingerprint parity and fail-closed `CF007`; seven golden tests | §5, §8.5, §9 NT-54–NT-60, §10 T-32/T-33, §11 AC-DST-1–7, §12 G-J | **CORRECTED** | No implementation; Python engine is nonconforming; tzdata is not pinned in the current tree; versions/runtime behavior `NOT VERIFIED`; parity `SPECIFIED — NOT EXECUTED`. |
| **F-0.9F-3** | G-H makes OD-16 equivalence a fifth Stage 5 prerequisite and blurs Stage 5 readiness with G2 evidence | §10.4 item 4, §19 G-H, §20.1, §20.5 | O11 verbatim; exactly four prerequisites; OD-16 is a separate non-blocking governance question; corrected G-H; explicit reconciliation of what O11 authorizes/does not; G2 remains `PARTIAL`; no new G2 evidence item | §6, §8.6–§8.7, §12, §13.3–§13.4 | **CORRECTED — OWNER DECISION REMAINS** (`OD-16`) | OD-16 is unresolved (`NEEDS OWNER DECISION`). It does not block Stage 5 under O11, but it also does not close or alter G2. |
| **F-0.9F-4** | No concurrent first-booking test with same normalized email, different phones, different idempotency keys and no existing patient | §6.7 NT-25–NT-29, §16 | New **NT-43**: two real connections/transactions, same email, different phones, different keys, no patient; assert one patient, both bookings, independent idempotency, no merge/overwrite, deterministic locks, `CF005` conflicts | §7, §9 NT-43, §10 T-26/T-34, §11 AC-PD-1–6, §12 | **CORRECTED** | The guarantee exists only because both requests supply the same normalized email and therefore take the common email advisory lock. Disjoint identifiers and staff paths remain explicit limitations (§7.7). The second phone is not persisted on the one-phone patient row; no overwrite is claimed. |
| **F-0.9F-5** | Cross-document references affected by the four corrections are inconsistent | 0.9D/0.9E/tracker/O11 references listed in §14 | Forward-reference map; tracker §30; no historical file edited; no OD renumbered/reused | §14, §16, Appendix A, tracker §30 | **DOCUMENTARY** | Historical text still contains the old statements; a reader must follow the forward reference. That is intentional preservation, not silent correction. |

### 3.3 Findings not raised and therefore not changed

The following were checked because the four corrections touch them and were found consistent: `D-Q5` field list; O5's 15-minute ledger; `clinicflow_public` zero grants; the F22 slug → clinic → lock order; the `U → T → S → C` partial lock order; `OD-6` closure; `OD-7` restoration; `OD-18` as the auth-email decision. No change is made to them.

---

## 4. Authentication outbox cleanup — canonical correction

### 4.1 What 0.9E said, and why it is unsafe

`VERIFIED IN 0.9E`, §7.3:

- Inventory: `kind IN ('password_reset','email_verification') OR body ~* '(token=|reset-password|verify-email)'`.
- Delete: `DELETE ... WHERE kind IN ('password_reset','email_verification') OR body ~* '(reset-password\?token=|verify-email\?token=)'` — **no status predicate**.
- Redact: `UPDATE ... WHERE status = 'sent' AND (kind IN (...) OR body ~* (...))`.

`VERIFIED IN SOURCE`: `OutboxStatus` has only `pending`, `sent`, `failed`; `kind` is free text; `process_outbox` has no `kind` filter. Therefore:

1. The delete step can delete `sent` rows before the redaction step sees them.
2. A row detected by the broader inventory regex can escape the narrower purge regex.
3. A sent auth row can be destroyed, losing the audit trail of what was delivered.
4. A future `sending`/`retrying` status or an unknown status has no explicit rule.
5. An unknown auth-like kind or an unexpected token-bearing URL is not reliably classified.
6. There is no measurable partition proving that every auth-sensitive row was deleted, redacted or quarantined.

0.9E's intent is correct; its predicates and lifecycle are not. This section replaces §7.3–§7.5 of 0.9E for the corrected topic. §7.1–§7.2 (source behavior and "stop new writes") remain valid.

### 4.2 Canonical classification model

There is **one** normative classification function, conceptually:

```text
CLASSIFY(row) -> {
  NOT_AUTH_SENSITIVE,
  AUTH_LIVE,
  AUTH_REDACTED,
  QUARANTINE_UNKNOWN_STATUS,
  QUARANTINE_INVALID_MARKER,
  QUARANTINE_UNCLASSIFIABLE
}
```

Every cleanup step, the verification step and the worker gate must use this same classification. The implementation may be one SQL function plus one view; it must not duplicate the predicate in separate scripts. The function is specified in Appendix C.

#### 4.2.1 Classification precedence

Apply in this order; the first match wins:

1. **Unknown status.** If `status` is not one of the known statuses `pending`, `sent`, `failed`, `sending`, `retrying`, classify `QUARANTINE_UNKNOWN_STATUS`. (`sending` and `retrying` are not in the current enum; they become known only if a future schema change adds them and this classifier is updated in the same authorized change. An enum extension without a classifier update therefore fails closed.)
2. **Invalid marker.** If either `subject` or `body` equals the redaction marker but the other does not, or a marker appears on a non-sent row, classify `QUARANTINE_INVALID_MARKER`.
3. **Valid redaction.** If `status='sent'` and both `subject` and `body` equal exactly `[redacted:auth-secret]`, classify `AUTH_REDACTED`. (If `status='sent'` and `sent_at IS NULL`, classify `QUARANTINE_UNCLASSIFIABLE`; the audit timestamp cannot be preserved.)
4. **Inconsistent sent state.** If `status<>'sent'` and `sent_at IS NOT NULL`, classify `QUARANTINE_UNCLASSIFIABLE`; the row may have been delivered and deleted as non-sent.
5. **Auth-like kind.** If the kind is a known auth kind or matches the auth-like kind pattern, classify `AUTH_LIVE`.
6. **Token-bearing content.** If `subject` or `body` matches any token-bearing URL/credential family, classify `AUTH_LIVE`.
7. **Unclassifiable.** If the classifier cannot evaluate the row (unexpected encoding, missing mandatory text, function error), classify `QUARANTINE_UNCLASSIFIABLE`.
8. Otherwise classify `NOT_AUTH_SENSITIVE`.

The classifier is deliberately conservative: a false positive (redact/quarantine a benign row) is acceptable; a false negative (leave a usable token) is not.

#### 4.2.2 Known and auth-like kinds

`VERIFIED IN SOURCE` known auth kinds:

- `password_reset`
- `email_verification`

`VERIFIED IN SOURCE` non-auth kinds emitted by the application:

- `appointment_confirmed`
- `appointment_cancelled`
- `appointment_rescheduled`
- `payment_receipt`
- `appointment_reminder`

`NOT PRESENT IN THE INSPECTED SOURCE`: invitation, magic-login, one-time-code, OTP and MFA kinds. They are **not invented** as current kinds. Because `kind` is free text and deployed data is `BLOCKED` (`OD-5`), the classifier treats any kind matching the auth-like family below as auth-sensitive. This is a defense-in-depth rule for unknown/deployed variants, not a claim that such kinds exist.

Auth-like kind pattern (case-insensitive, applied to `lower(kind)`):

```text
reset | verif | invit | magic | otp | one[-_]?time | token | auth |
password | login | sign[-_]?in | credential | mfa | 2fa | confirm
```

`confirm` is included because a confirmation link can carry a token. A benign `appointment_confirmed` kind contains `confirm`; that is a deliberate false positive at the kind layer, but the application's non-auth kind is still excluded from the worker allowlist and its body is a booking confirmation, not a secret. The classifier may avoid the false positive by matching `confirm` only when the body is token-bearing; the implementation must freeze one rule and test both directions. The recommendation is: **do not** classify `appointment_confirmed` as auth-live solely because of `confirm`; treat the known non-auth kind as non-auth unless its body/subject matches a token-bearing family. The auth-like kind pattern covers unknown kinds; the known non-auth list is an explicit exception. This exception must be an allowlist of exact known non-auth kinds, not a substring rule.

#### 4.2.3 Token-bearing URL/credential families

`body` and `subject` are both inspected. The classifier must detect at least these families, not only the two 0.9E URLs:

| Family | Examples/pattern |
|---|---|
| Query/fragment parameter | `?token=`, `&token=`, `#token=`, `?code=`, `&code=`, `?key=`, `?sig=`, `?signature=`, `?otp=`, `?secret=`, `?auth=`, `?password=`, `?credential=`, `?session=`, `?jwt=`, `?access_token=`, `?refresh_token=`, `?id_token=`, `?magic=`, `?invite=`, `?reset=`, `?verify=`, `?verification=`, `?one_time=`, `?mfa=`, `?2fa=`, case-insensitive, with or without URL encoding |
| Auth path | `/reset-password`, `/reset`, `/verify-email`, `/verify`, `/verification`, `/invite`, `/invitation`, `/magic`, `/auth/...`, `/login`, `/signin`, `/sign-in`, `/otp`, `/mfa`, `/confirm` followed by `/`, `?`, `#` or end |
| Bearer/credential text | `Bearer <token>`, a JWT-shaped `eyJ... . ... . ...`, `token=<value>` / `secret: <value>` / `otp=<value>` with a value of at least 16 URL-safe characters |
| Encoded variants | percent-encoded parameter names, mixed case, query parameters in any position, fragments, relative or absolute URLs, HTML-escaped `&amp;` |

This is a **minimum** family, not a proof of exhaustiveness. The post-cleanup raw scan in §4.6 independently searches for the token-bearing families across every non-redacted row, so a classifier miss still blocks activation. The classifier and the raw scan must be tested against the same adversarial fixture (NT-50, NT-52).

#### 4.2.4 Classification is not based on `recipient_email`

Recipient addresses are not bearer secrets. They are audit metadata for sent rows. A notification to an address containing the word "reset" is not auth-sensitive unless its kind/content is. Do not classify on recipient address; doing so would over-delete unrelated mail.

### 4.3 Lifecycle and status rules

| State | Meaning in the current system | Correct action if `AUTH_LIVE` | Audit outcome |
|---|---|---|---|
| `pending` | Not yet delivered | **Delete** | No body/token retained |
| `sending` | Proposed by 0.9D §15.2/tracker design; **not in the current enum** | If a future schema adds it, **delete** after quiescing; if it appears without the schema, it is an unknown status → quarantine | No body/token retained |
| `failed` | Delivery attempted and failed | **Delete** | No body/token retained |
| `retrying` | Proposed/non-current | Same as `sending`: delete only if a future schema defines it; otherwise quarantine | No body/token retained |
| `sent` | Delivered | **Never delete.** Redact `subject` and `body`; preserve audit metadata | Row remains with exact marker and original `sent_at` |
| unknown | Any value outside the known set | **Quarantine**; do not delete or redact automatically; block worker | Row remains for owner review |
| `sent` with `sent_at IS NULL` | Inconsistent | Quarantine | Cannot preserve the delivery timestamp |
| non-sent with `sent_at IS NOT NULL` | Inconsistent | Quarantine | May have been delivered |

**Hard rule:** the delete statement must use an explicit non-sent status list, not `status <> 'sent'`. `status <> 'sent'` would delete unknown statuses and destroy evidence. The exact predicate is in Appendix C.

**Hard rule:** sent rows are never deleted merely because they contain auth-sensitive material. Deleting them destroys the audit record of what was delivered and does not remove the token from backups. Redaction plus token rotation is the only combination that removes usable access and preserves the audit trail.

### 4.4 Deletion, redaction and quarantine

#### 4.4.1 Non-sent deletion

Delete only when all are true:

1. `CLASSIFY(row) = AUTH_LIVE`;
2. `status IN ('pending','sending','failed','retrying')`;
3. the maintenance job holds the quiesce gate (no worker tick, no scheduler, no API enqueue into the same table during the transaction or maintenance window);
4. the owner has authorized the one-shot operation and a backup/PITR marker exists.

Preserve no tombstone body. A tombstone that keeps the raw token is not deletion. If an audit record of the deletion count is required, store only counts and normalized kind names in the maintenance report, never the body/subject/recipient.

#### 4.4.2 Sent redaction

For `status='sent'` and `CLASSIFY(row)=AUTH_LIVE`:

| Column | Action | Reason |
|---|---|---|
| `subject` | Set to exactly `[redacted:auth-secret]` | Subject can carry a token or code |
| `body` | Set to exactly `[redacted:auth-secret]` | Primary token carrier |
| `last_error` | Set to `NULL` | Provider errors can echo payload |
| `status` | Stay `sent` | Preserve delivery state |
| `sent_at` | Unchanged | Required audit timestamp |
| `id`, `clinic_id`, `kind` | Unchanged | Audit identity and classification history |
| `recipient_email` | Unchanged | Audit metadata; not a bearer secret |
| `dedupe_key` | Unchanged | Already a one-way purpose-bound digest (B3 partial) |
| `attempts`, `scheduled_at`, row timestamps | Unchanged | Audit/delivery metadata |

**Safe replacement representation:** the exact constant `[redacted:auth-secret]`, with no original body length, hash, prefix, suffix or URL retained. A hash of the secret body is **not** retained: it would preserve an offline test for a guessed token and is unnecessary for audit. The marker is the only replacement.

**No usable token:** after redaction, neither `subject` nor `body` contains any character of the original token or URL. The marker is not a template; it is a fixed literal.

#### 4.4.3 Unknown status and unclassifiable rows: quarantine

Quarantine means:

- The row is **not** deleted.
- The row is **not** redacted automatically, because the correct lifecycle is unknown.
- The row is reported by id, status, kind, `sent_at` presence and classification reason only; never by body/subject/recipient content.
- The worker remains disabled.
- An owner/security reviewer decides, on the evidence, whether to delete (non-sent), redact (sent), or take another authorized action. That decision is not made by this document.
- A quarantine row is **not** silently converted to `failed`, `sent` or `pending`.

If there are zero quarantine rows, the cleanup can be considered for acceptance. If there is one, the cleanup is incomplete and the worker gate fails.

### 4.5 Measurable cleanup proof

All counts are captured in one read-only inventory before mutation and one read-only verification after mutation, in the same maintenance record. The report contains counts and normalized kind names only.

| Symbol | Definition | Required result |
|---|---|---|
| `N0_LIVE` | Rows classified `AUTH_LIVE` before cleanup | Reported |
| `N0_REDACTED` | Rows classified `AUTH_REDACTED` before cleanup | Reported; normally 0 on first run |
| `N0_QUARANTINE` | Rows classified `QUARANTINE_*` before cleanup | Reported; must be 0 for acceptance or explicitly resolved |
| `N0_NON_AUTH` | Rows classified `NOT_AUTH_SENSITIVE` before cleanup | Reported |
| `N_DELETED` | `AUTH_LIVE` + non-sent statuses deleted | `N_DELETED >= 0`; all are gone after |
| `N_REDACTED` | `AUTH_LIVE` + `sent` rows redacted | `N_REDACTED >= 0`; all have exact marker after |
| `N_REMAIN_LIVE` | Rows classified `AUTH_LIVE` after cleanup | **Must be 0** |
| `N_REMAIN_REDACTED` | Rows classified `AUTH_REDACTED` after cleanup | Must equal `N0_REDACTED + N_REDACTED` |
| `N_REMAIN_QUARANTINE` | Rows classified `QUARANTINE_*` after cleanup | **Must be 0** for worker activation; otherwise reported and blocking |
| `N_UNCLASSIFIABLE` | Rows the classifier cannot evaluate | **Must be 0** |
| `N_SENT_AUTH_BEFORE` | `status='sent'` rows that were auth-sensitive before cleanup | Reported |
| `N_SENT_AUTH_AFTER` | `status='sent'` rows that are auth-sensitive after cleanup | Must equal `N_SENT_AUTH_BEFORE` (none deleted) and all must be `AUTH_REDACTED` |
| `N_TOKEN_SCAN` | Non-redacted rows whose subject/body match any token-bearing family | **Must be 0** |
| `N_NON_AUTH_MUTATED` | Non-auth rows changed by the cleanup | **Must be 0** |
| `N_TOTAL_BEFORE` / `N_TOTAL_AFTER` | Total row count | `N_TOTAL_AFTER = N_TOTAL_BEFORE - N_DELETED` |

Partition identities that must hold:

```text
N0_LIVE = N_DELETED + N_REDACTED + N_REMAIN_LIVE
N_REMAIN_LIVE = 0
N_SENT_AUTH_AFTER = N_SENT_AUTH_BEFORE
N_REMAIN_REDACTED = N0_REDACTED + N_REDACTED
N_REMAIN_QUARANTINE = N0_QUARANTINE
N_UNCLASSIFIABLE = 0
N_TOKEN_SCAN = 0
N_NON_AUTH_MUTATED = 0
```

`N_TOKEN_SCAN` explicitly excludes rows whose `subject` and `body` are both exactly the redaction marker. It independently scans every other row, including rows classified `NOT_AUTH_SENSITIVE`. This is the final guard against a classifier false negative: if a token-bearing body survives under a non-auth kind, the scan still fails the cleanup.

### 4.6 Worker activation gate

The worker must remain **disabled** until the cleanup proof is independently accepted. The documented procedure's existence is not evidence of completion. The gate is fail-closed and additive to 0.9E §7.5:

| Gate | Requirement | Evidence | Status |
|---|---|---|---|
| G-4.1 | `OD-18` chosen; synchronous auth-mail path implemented; no auth enqueue remains | Code review; grep for auth `enqueue_email`; NT-33 | `NEEDS OWNER DECISION` / `SPECIFIED — NOT EXECUTED` |
| G-4.2 | Inventory captured with `N0_LIVE`, `N0_QUARANTINE`, `N0_NON_AUTH` and normalized kinds | Signed read-only report | `BLOCKED` (`OD-5`) |
| G-4.3 | Legacy non-sent auth rows deleted; sent auth rows redacted | `N_DELETED`, `N_REDACTED`, sent-count equality | `BLOCKED` (`OD-5`) |
| G-4.4 | Proof counts independently accepted | `N_REMAIN_LIVE=0`, `N_REMAIN_QUARANTINE=0`, `N_UNCLASSIFIABLE=0`, `N_TOKEN_SCAN=0`, `N_NON_AUTH_MUTATED=0` | `BLOCKED` (`OD-5`) |
| G-4.5 | No unknown status, invalid marker or unclassifiable row remains | Inventory/verification report | `BLOCKED` (`OD-5`) |
| G-4.6 | Pre-T0 tokens invalidated (`OD-13`) | Token-table count and cutover record | `BLOCKED` |
| G-4.7 | Pinned allowlist deployed in the definer claim function | Function body and catalog check | `PROPOSED` / `BLOCKED` |
| G-4.8 | Allowlist and denylist disjoint; migration aborts on overlap | Migration output | `PROPOSED` |
| G-4.9 | Canonical classifier parity verified (NT-52) | Same fixture through inventory/delete/redact/verify/claim | `SPECIFIED — NOT EXECUTED` |
| G-4.10 | Worker claim double-filters `kind` allowlist **and** `CLASSIFY(row) <> AUTH_LIVE` **and** no redaction marker | Function body plus NT-30/NT-53 | `SPECIFIED — NOT EXECUTED` |
| G-4.11 | Separate worker role/DSN with zero table grants (`OD-17`) | Role flags and grant query W-01/W-02 | `NEEDS OWNER DECISION` |
| G-4.12 | Synthetic auth row is never claimed; empty allowlist yields zero rows | NT-30, NT-32 | `SPECIFIED — NOT EXECUTED` |

If any gate is unmet, the worker is `BLOCKED`. There is no "start the worker and see" mode. The worker is not the purge tool and must not be activated to perform cleanup.

### 4.7 Drift prevention and predicate parity

1. **One definition.** `app_private.classify_outbox_row(...)` is the single definition of `CLASSIFY`. Inventory, delete, redact, verification and the worker claim call it (or a view built on it). Inline copies of the regex are forbidden.
2. **One view.** `app_private.auth_sensitive_outbox_v` projects every row with its classification and reason. The inventory and verification read this view; they do not re-implement the rule.
3. **No dynamic allowlist.** The worker allowlist remains a pinned constant inside `worker_claim_outbox`; it is not a parameter, table the worker can write, or environment variable.
4. **Parity assertion.** NT-52 runs one fixture through all five consumers and asserts identical selected sets. A row selected by inventory but not by delete/redact/verify/claim fails the test.
5. **Migration-time assertion.** The authorized migration that creates the classifier and the claim function asserts that the classifier's auth-kind set and the worker denylist are disjoint from the allowlist. Overlap aborts the migration.
6. **No marker bypass.** The worker excludes any row whose `subject` or `body` is the redaction marker, even if its kind is allowlisted and its classification is somehow `NOT_AUTH_SENSITIVE`.
7. **Documented change control.** Any change to the auth-kind set, token-bearing families, marker or status set requires a new authorized design correction and a rerun of NT-44–NT-53. A production hotfix that edits only one copy is a defect.

### 4.8 Negative tests

The ten outbox tests are **NT-44–NT-53** in §9. They cover: sent rows not deleted; sent rows redacted; pending/sending/failed/retrying deletion; unrelated rows unchanged; invitation/magic-link patterns; unknown auth-like kinds; unexpected token-bearing URLs; unknown statuses; predicate parity; and worker disabled when any sensitive row remains. Every row is `SPECIFIED — NOT EXECUTED`.

### 4.9 Residuals

| Residual | Honest statement |
|---|---|
| Backups/WAL/PITR | Deletion/redaction does not remove a token from base backups or WAL archives. `OD-13` rotation is the only true mitigation; redaction without rotation is incomplete. |
| Deployed kinds/counts | The actual `kind` values and row counts are `BLOCKED` (`OD-5`). The classifier is specified against the target state, not observed data. |
| Free-text kind | The column has no check constraint. The function-level classifier and allowlist mitigate; a schema constraint is a future authorized migration. |
| Unknown status/kind | Quarantine is a manual step. If the owner does not resolve it, the worker stays disabled. |
| No cleanup claimed | No row has been counted, deleted or redacted. This is a design, not a completed cleanup. |

---

## 5. DST, slot identity, labels and timezone-database parity

### 5.1 What 0.9E said, and the correction boundary

`VERIFIED IN 0.9E`, §8.3, preserves the correct high-level decisions: UTC instants; a shared resolver; skip a window whose boundary is nonexistent or ambiguous; generate candidates in UTC; reject a naive gap/overlap input with `CF006`; render labels from the clinic zone. This document **preserves those decisions** and corrects four gaps:

1. A slot identity and label format that distinguish repeated fall-back wall-clock times.
2. Explicit treatment of an unambiguous window that spans an internal fall-back overlap.
3. A truthful statement of the availability impact when a boundary-skip policy rejects a whole window.
4. A Python/PostgreSQL tzdata version-detection, pinning and fail-closed parity contract.

`VERIFIED IN SOURCE` behavior that must not be mistaken for conformance:

- `combine_local` uses `fold=0`; a nonexistent local time is normalized forward.
- `generate_slots` skips a window whose **start** is nonexistent; it does not test the end.
- `normalize_requested_start` silently normalizes a naive input.
- `bookable_slot` requires exact instant equality.

The current Python engine is a **reference oracle**, not a conforming implementation. No parity is claimed.

### 5.2 Exact canonical slot identity

A bookable slot is identified by the tuple:

```text
slot_key = (clinic_id, doctor_id, service_id, branch_id, start_at_utc)
```

`start_at_utc` is a PostgreSQL `timestamptz` normalized to UTC. Two slots with the same `slot_key` are the same slot; two slots with different `start_at_utc` are different slots, even if their local wall-clock representation is identical.

Every returned slot also carries this canonical projection:

| Field | Type/format | Role |
|---|---|---|
| `start_at_utc` | `timestamptz`, UTC, microsecond precision | **Identity** |
| `clinic_tz` | IANA TZID, e.g. `America/New_York` | Identity scope / rendering |
| `local_date` | `YYYY-MM-DD` in `clinic_tz` | Display |
| `local_time` | `HH:MM` (24-hour) in `clinic_tz` | Display only; never identity |
| `utc_offset` | `±HH:MM` at `start_at_utc`, e.g. `-04:00` | **Display disambiguator** |
| `abbreviation` | IANA abbreviation at the instant, e.g. `EDT`, `EST`, or `NULL` if not reliable | Display; optional |
| `label` | Exact format in §5.3 | Display |
| `start_at` | RFC 3339 string with explicit offset, e.g. `2026-11-01T01:30:00-04:00` | Transport/machine-readable |

`clinic_tz` is stored on the clinic and is not accepted from the public client. The offset and abbreviation are derived from `start_at_utc` and `clinic_tz`; they are never accepted from the client as identity. `local_time` alone is **not** a slot identifier and must not be used for matching, uniqueness or idempotency.

### 5.3 Exact user-facing label format

The canonical label is:

```text
<Ddd> <D> <Mmm> <YYYY>, <HH>:<MM> <ABBR> (UTC<±HH:MM>)
```

- `<Ddd>`: three-letter English weekday (`Mon`…`Sun`).
- `<D>`: day of month, no leading zero.
- `<Mmm>`: three-letter English month (`Jan`…`Dec`).
- `<YYYY>`: four-digit year.
- `<HH>`: 24-hour, zero-padded.
- `<MM>`: minute, zero-padded.
- `<ABBR>`: the zone abbreviation at that instant, present **only if** it is unambiguous for that offset in that zone; otherwise the entire ` <ABBR>` segment is omitted.
- `(UTC<±HH:MM>)`: **mandatory**, sign always present, colon between hours and minutes; `(UTC+00:00)` for UTC.

Examples of the exact strings:

```text
Sun 1 Nov 2026, 00:30 EDT (UTC-04:00)
Sun 1 Nov 2026, 01:00 EDT (UTC-04:00)
Sun 1 Nov 2026, 01:30 EDT (UTC-04:00)
Sun 1 Nov 2026, 01:00 EST (UTC-05:00)
Sun 1 Nov 2026, 01:30 EST (UTC-05:00)
Sun 1 Nov 2026, 02:00 EST (UTC-05:00)
```

If the abbreviation is not reliable, the label is:

```text
Sun 1 Nov 2026, 01:30 (UTC-04:00)
```

**Hard rules:**

1. A label must never consist only of a local wall-clock string such as `1 Nov 2026, 01:30` or `01:30`.
2. The offset is present in every label. The abbreviation is supplementary, never the sole disambiguator.
3. Two different `start_at_utc` values must produce different labels, even when `local_date` and `local_time` are identical. If a rendering function produces equal labels for different instants, it is defective.
4. The label is rendered from the UTC instant in `clinic_tz`. It is never rendered from the database server zone, the process default zone, or a stored local string.
5. `local_date` and `local_time` may be returned for accessibility/grouping, but the client must not reconstruct the booking instant from them alone. The client submits `start_at` with an offset or an unambiguous naive local time per §5.4.
6. The offset is formatted with an ASCII hyphen/minus or plus (`-04:00`, `+05:45`), not a Unicode dash, so machine parsing is stable. The label is English; localization may change wording only if it preserves the offset and distinguishes repeated times.

### 5.4 DST transition behavior (normative, preserving 0.9E decisions)

| Rule | Requirement |
|---|---|
| **DST-1** | Every persisted or transported instant is UTC `timestamptz` or an RFC 3339 string with an explicit offset. Local wall clock is a render-time projection only. |
| **DST-2** | A recurring schedule window is resolved from `(local_date, local_time, clinic_tz)` by one shared resolver. If either boundary is **nonexistent**, the window is **skipped** and counted with reason `gap_boundary`. |
| **DST-3** | If either boundary is **ambiguous**, the window is **skipped** and counted with reason `overlap_boundary`. The engine does not choose a `fold` for a boundary. |
| **DST-4** | If both boundaries are unambiguous, resolve both to UTC and generate candidates by adding `k × granularity` in **UTC** from `window_start_utc`, visiting instants strictly less than `window_end_utc` (half-open interval). No candidate arithmetic is performed in local civil time. |
| **DST-5** | An unambiguous window that spans an **internal** spring-forward gap or fall-back overlap is **not** skipped. UTC arithmetic produces only real instants; a gap removes the nonexistent local times; an overlap produces both occurrences. |
| **DST-6** | Slot labels are rendered from each UTC instant per §5.3. A repeated local time during an internal fall-back overlap produces two slots with the same `local_time` and different `utc_offset`/`abbreviation`; both are returned. No de-duplication by local label is permitted. |
| **DST-7** | A client-supplied `start_at` with an explicit offset is authoritative and is matched by **instant equality**. A naive `start_at` is resolved by the same resolver; if the local time is nonexistent or ambiguous, the request is rejected `422 CF006` (`LOCAL_TIME_INVALID`). It is never silently normalized. |
| **DST-8** | An offset-aware instant that is valid but not exactly a generated slot is `CF002` (slot unavailable), not `CF006`. `CF006` is only for a naive local time that cannot be resolved uniquely. |
| **DST-9** | Range boundaries use the same resolver. A range boundary that is nonexistent or ambiguous fails closed with `CF006` rather than shifting the range. |
| **DST-10** | `extra` schedule exceptions carry `timestamptz` and are clipped to the local day; they are not re-resolved as civil times. |
| **DST-11** | Skipping is observable: each skipped window increments a counter keyed by `(clinic_id, local_date, reason)` with reasons `gap_boundary`, `overlap_boundary`, `nonpositive_window` and `tzdata_mismatch`. Silence is not allowed. |
| **DST-12** | The label and offset are produced by one rendering function shared by F21/F22 and the staff UI. A second formatter is a parity defect. |

#### 5.4.1 Boundary examples

| Case | Behavior |
|---|---|
| Spring-forward, window starts at 02:30 on the gap day | Start is nonexistent → whole window skipped (`gap_boundary`), even if later local times would exist. This is the preserved 0.9E boundary-skip decision. |
| Spring-forward, window 01:30–03:30 on the gap day | Both boundaries exist → generate in UTC; local 02:00–02:59 has no instant and therefore no slot. |
| Fall-back, window starts at 01:00 on the overlap day | Start is ambiguous → whole window skipped (`overlap_boundary`). |
| Fall-back, window 00:30–02:30 on the overlap day | Both boundaries unambiguous → generate in UTC; both 01:00/01:30 occurrences appear with different offsets. |
| Fall-back, window 00:00–02:00 | Both boundaries unambiguous; internal overlap; both occurrences appear; end is exclusive. |
| Midnight transition, window boundary at local midnight | Resolver classifies the boundary; if ambiguous/nonexistent, skip and count; if unambiguous, use the resolved instant. |

### 5.5 Concrete fall-back example: `America/New_York`, 2026-11-01

`America/New_York` observes EDT (`UTC-04:00`) before the transition and EST (`UTC-05:00`) after it. On 2026-11-01 the clocks go back at 02:00 EDT to 01:00 EST; local times 01:00–01:59 occur twice.

Schedule window: `00:30`–`02:30` local, granularity 30 minutes. The window boundaries are unambiguous: 00:30 EDT and 02:30 EST. The window spans the internal overlap. It is **not** skipped.

| UTC instant | Local wall clock | Offset | Abbreviation | Exact label |
|---|---|---|---|---|
| `2026-11-01T04:30:00Z` | 00:30 | `-04:00` | EDT | `Sun 1 Nov 2026, 00:30 EDT (UTC-04:00)` |
| `2026-11-01T05:00:00Z` | 01:00 | `-04:00` | EDT | `Sun 1 Nov 2026, 01:00 EDT (UTC-04:00)` |
| `2026-11-01T05:30:00Z` | 01:30 | `-04:00` | EDT | `Sun 1 Nov 2026, 01:30 EDT (UTC-04:00)` |
| `2026-11-01T06:00:00Z` | 01:00 | `-05:00` | EST | `Sun 1 Nov 2026, 01:00 EST (UTC-05:00)` |
| `2026-11-01T06:30:00Z` | 01:30 | `-05:00` | EST | `Sun 1 Nov 2026, 01:30 EST (UTC-05:00)` |
| `2026-11-01T07:00:00Z` | 02:00 | `-05:00` | EST | `Sun 1 Nov 2026, 02:00 EST (UTC-05:00)` |

Window end is `2026-11-01T07:30:00Z` (02:30 EST), excluded. The repeated `01:00` and `01:30` are never presented as indistinguishable choices. A naive input `2026-11-01T01:30:00` is rejected `CF006`; an offset-aware `2026-11-01T01:30:00-04:00` or `2026-11-01T01:30:00-05:00` is matched by exact instant if that slot exists.

A window `01:00`–`03:00` on the same day has an ambiguous start (01:00 occurs twice) and is skipped with `overlap_boundary`; this preserves DST-3. That is a deliberate availability loss; §5.7 states its true size.

### 5.6 Concrete spring-forward example: `America/New_York`, 2026-03-08

The clocks jump from 02:00 EST to 03:00 EDT; local times 02:00–02:59 do not exist.

| Case | Result |
|---|---|
| Window `01:30`–`03:30` | Boundaries exist; slots `06:30Z` (`Sun 8 Mar 2026, 01:30 EST (UTC-05:00)`) and `07:00Z` (`Sun 8 Mar 2026, 03:00 EDT (UTC-04:00)`); end `07:30Z` excluded. No slot is fabricated for 02:00/02:30. |
| Window `02:30`–`03:30` | Start nonexistent → whole window skipped (`gap_boundary`). |
| Naive `2026-03-08T02:30:00` | `CF006`; not normalized to 03:30. |
| Offset-aware `2026-03-08T03:00:00-04:00` | Resolves to `07:00Z`; accepted only if it equals a generated slot. |
| Offset-aware `2026-03-08T02:30:00-05:00` | Resolves to `07:30Z`; if that is the excluded end, `CF002`, not `CF006`. |

### 5.7 Impact of the boundary-skip policy — re-evaluation of "at most one hour"

`VERIFIED IN 0.9E`, §8.3: "a clinic loses at most one hour of bookable slots on two days per year in DST zones." `VERIFIED IN 0.9E`, §20.4: "The chosen policy removes one hour of slots on transition days."

**This claim is withdrawn as unsupported.** The policy skips an **entire schedule window** when either boundary is nonexistent or ambiguous. The loss is not bounded by one hour; it depends on the window length and on where the transition falls relative to the window boundary.

Correct statement:

```text
Loss(local date d, clinic C) =
  sum of the UTC durations of all recurring schedule windows of C on d
  whose start or end local time is nonexistent or ambiguous,
  plus any window rejected as nonpositive.
```

Consequences:

- A 09:00–17:00 clinic on a date whose transition is at 02:00 normally loses **zero** windows, because neither boundary is near the transition.
- A clinic with a single 12-hour window whose boundary falls in the gap/overlap loses the **whole 12 hours**, not one hour.
- A 24-hour schedule represented as one window whose boundary is at the transition loses the **whole day**, not one hour.
- Multiple windows can each be skipped; the loss is additive.
- A window that spans the transition internally but has unambiguous boundaries loses **no** window; it may gain an extra repeated hour of slots on fall-back or skip nonexistent local times on spring-forward.
- The exact result depends on the clinic's IANA zone, the tzdata release, the window boundaries and the granularity. No universal availability guarantee is made.
- A schedule can become empty on a transition day. The system must expose the skipped-window counter and return an empty slot list rather than invent a slot or silently move the window.

**Safer alternative:** boundary clipping (resolve each boundary to the nearest valid unique instant, or clamp to the post-transition edge) would preserve more slots and is technically feasible. It changes the approved "skip the whole window" policy, requires an owner decision and a new parity contract, and is **not adopted here**. It is recorded as an alternative, not a silent default. Enumerating both occurrences of an ambiguous boundary is a different alternative; it is not adopted because ambiguous **boundaries** remain skipped by DST-3, while internal occurrences are handled by DST-5/DST-6.

### 5.8 Python/PostgreSQL timezone-database parity

#### 5.8.1 Current facts

`VERIFIED IN SOURCE`/`NOT VERIFIED`:

- `pyproject.toml` has `requires-python >=3.11` and **no `tzdata` dependency**.
- `backend/Dockerfile` uses `python:3.13-slim`, not pinned by digest.
- `docker-compose.yml` uses `postgres:17-alpine`, not pinned by digest.
- Python's `zoneinfo` may use the operating-system zoneinfo database (`/usr/share/zoneinfo`) or the PyPI `tzdata` package if the system database is absent. The actual source in the deployed image is `NOT VERIFIED`.
- PostgreSQL has its own timezone data from its build/OS package. Its release string is not exposed by a portable SQL catalog function; the actual version is `NOT VERIFIED`.
- There is no startup check, readiness check or migration assertion that the two sides use the same tzdata release.
- Python and PostgreSQL do **not** automatically use identical timezone data merely because they run on the same host; containers can carry different releases.

#### 5.8.2 Required control design

| ID | Requirement |
|---|---|
| TZ-1 | Pin the Python timezone source. Either rely on a pinned OS `tzdata` package in the backend image or declare a pinned `tzdata==YYYY.N` dependency (future authorized change). Record which source is used. A floating base image is not sufficient. |
| TZ-2 | Pin the PostgreSQL image by digest and record its OS `tzdata` package version in the deployment manifest. A floating `postgres:17-alpine` tag is not sufficient. |
| TZ-3 | Record a deployment manifest with: Python version, Python tzdata source (`system`/`pypi`/`unknown`), Python tzdata release, PostgreSQL image digest, PostgreSQL tzdata release, both image digests, and the frozen golden-vector set version. |
| TZ-4 | Implement one SQL fingerprint function (future) `app_private.tz_transition_fingerprint()` and one Python equivalent. Both compute a SHA-256 over the canonical text of the frozen vectors: `(zone, naive_local, resolved_utc, offset, abbreviation, fold_policy)`. The same vector list is used on both sides. |
| TZ-5 | Compare fingerprints at startup and in readiness. If either side reports `UNKNOWN`, if a zone is missing (`ZoneInfoNotFoundError` / SQL error), or if the fingerprints differ, the environment is `TZ_DATA_MISMATCH`. |
| TZ-6 | While `TZ_DATA_MISMATCH` is active, public slot generation, public slot validation and public booking fail closed with `CF007` (`TZ_DATA_MISMATCH`, HTTP `503`). The readiness probe fails. There is no fallback to UTC, the server zone, a cached slot list or a "best effort" label. |
| TZ-7 | A tzdata update is a controlled release: freeze new vectors, run NT-54–NT-60, rebuild both images, deploy atomically, verify the fingerprint, and retain rollback images. No live package update and no independent update of only one side. |
| TZ-8 | Version equality alone is not proof of behavioral parity, and fingerprint equality on a small vector set is not proof for every zone. Production requires both (a) the same recorded IANA release string, where obtainable, and (b) fingerprint equality on the full frozen vector set. If either is unknown, fail closed. |
| TZ-9 | The readiness/log output exposes versions and fingerprint only; it exposes no secret, token, DSN or patient data. |
| TZ-10 | A mismatch is not "fixed" by silently updating one container. It is a deployment event with a new manifest and a new evidence record. |

`CF007` is new and currently free: `CF001`–`CF006` are in use. It does not change the `D-Q5` success contract; it is a fail-closed availability/error code. If a later owner decision prefers a different code, the code must be assigned in a new correction; no existing code is reused.

#### 5.8.3 Version visibility

| Side | How to obtain a version (design) | Current status |
|---|---|---|
| Python | `importlib.metadata.version("tzdata")` if the PyPI package is present; otherwise read the zoneinfo database metadata/version line or report `UNKNOWN`. `zoneinfo.TZPATH` and `available_timezones()` are logged. | `NOT VERIFIED` |
| PostgreSQL | Deployment manifest records the image digest and OS package version; runtime fingerprint proves behavior. Do not assume a SQL built-in version function exists. | `NOT VERIFIED` |
| Readiness | Report `tzdata_source`, `tzdata_release`, `fingerprint`, `vector_set_version`; fail if unknown/mismatch. | `PROPOSED` |

### 5.9 Golden parity vectors and tests

The vector set must be frozen in a versioned file and used by both engines. All rows below are `SPECIFIED — NOT EXECUTED`; exact transition dates must be confirmed against the pinned tzdata release when the vectors are created, and any change is a controlled tzdata update, not a silent test edit.

| Category | Zones and cases |
|---|---|
| Ordinary dates | `UTC`; `America/New_York` 2026-06-15 12:00; `Europe/Berlin` 2026-06-15 12:00; `Asia/Kathmandu` 2026-06-15 12:00; `Pacific/Chatham` 2026-06-15 12:00 |
| Spring-forward gap | `America/New_York` 2026-03-08 01:30/02:00/02:30/03:00; `Europe/Berlin` 2026-03-29 01:30/02:00/02:30/03:00; `Australia/Lord_Howe` 30-minute shift |
| Fall-back overlap | `America/New_York` 2026-11-01 00:30–02:30; `Europe/Berlin` 2026-10-25 01:30–03:30; `Australia/Lord_Howe` 30-minute overlap |
| Window spanning internal overlap | The §5.5 window; the same pattern in `Europe/Berlin` and `Australia/Lord_Howe` |
| Midnight transitions | `America/Santiago` and one other zone with a local-midnight transition; boundary resolution, range clipping, label offset |
| Historical rule changes | `Pacific/Apia` 2011-12-30 (skipped day); `Asia/Tehran` after DST abolition; `Europe/Kyiv` rule change; `America/Sao_Paulo` midnight DST start; `Africa/Casablanca` Ramadan negative-DST period |
| Half-hour/45-minute offsets | `Asia/Kathmandu` `+05:45`; `Pacific/Chatham` `+12:45`/`+13:45`; `Australia/Lord_Howe` 30-minute DST |
| Label distinctness | Every repeated local time must have two different exact labels with different offsets; no label may omit the offset |

Tests:

| ID | Test | Status |
|---|---|---|
| NT-54 | Python/PostgreSQL fingerprint parity on the ordinary-date vector set | `SPECIFIED — NOT EXECUTED` |
| NT-55 | Spring-forward: boundary skip (`gap_boundary`), internal-gap slot omission, naive `CF006`, offset-aware exact-instant match | `SPECIFIED — NOT EXECUTED` |
| NT-56 | Fall-back: ambiguous-boundary skip (`overlap_boundary`), internal-overlap double occurrence, exact labels/offsets, no local-label dedupe | `SPECIFIED — NOT EXECUTED` |
| NT-57 | Midnight-transition and half-hour/45-minute offset vectors | `SPECIFIED — NOT EXECUTED` |
| NT-58 | Historical rule-change vectors produce identical instants/labels on both engines | `SPECIFIED — NOT EXECUTED` |
| NT-59 | Label format: mandatory offset; repeated local time yields two distinct labels; no local-only label | `SPECIFIED — NOT EXECUTED` |
| NT-60 | Controlled tzdata update: unknown/mismatched fingerprint yields `CF007` and readiness failure; matching manifest yields acceptance; no UTC fallback | `SPECIFIED — NOT EXECUTED` |

### 5.10 Residuals

| Residual | Honest statement |
|---|---|
| No implementation | No resolver, renderer, fingerprint function, readiness check or `CF007` exists. |
| Python nonconformance | The current Python engine normalizes a naive input and pins `fold=0`; it does not implement DST-3/DST-5/DST-7. It is an oracle only. |
| Unpinned tzdata | Current images and dependency set do not pin tzdata. `NOT VERIFIED`, and a deployment risk until TZ-1/TZ-2 are implemented. |
| Availability loss | The skip policy can remove a whole window or a whole day. No availability guarantee is made. |
| Golden vectors | The listed dates are illustrative until frozen against the pinned release. Historical vectors must be confirmed, not assumed. |
| No parity claim | NT-54–NT-60 are `SPECIFIED — NOT EXECUTED`; no parity is claimed. |

---

## 6. O11, G-H, OD-16, G2 and Stage 5 — governance correction

### 6.1 O11 verbatim

`VERIFIED IN 0.09`, §5.11 and §14.5:

| Field | Content |
|---|---|
| Decision | `O11` (covers `D-Q10`) |
| Classification | Class A — mandatory before Phase 1 (ratification); implementation deferred to **Stage 5** |
| Question | "Do you approve deferring `FORCE ROW LEVEL SECURITY` to **Stage 5** rather than enabling it in the Phase 1 release?" |
| Owner response | **`APPROVE` (2026-11-08)** — ratifies the deferral to **Stage 5** with exactly four prerequisites; no additional prerequisites were added. |

The four prerequisites, verbatim from `0_09` §14.5:

> I recommend accepting the four stated prerequisites without adding more:
> 1. All Phase 1 tests pass.
> 2. The definer ownership matrix is stable.
> 3. The migration/seeding role is documented.
> 4. A disposable-database round-trip proves maintenance still works.

`0_09` §14.5 also records: "Effect on G2 — **Unchanged — `PARTIAL`.** The Stage 5 prerequisites are not G2 evidence and none was executed."

### 6.2 Explicit reconciliation

| Question | Answer | Basis |
|---|---|---|
| What does O11 authorize? | Deferring `FORCE ROW LEVEL SECURITY` implementation to **Stage 5**; Phase 1 does not force RLS; Stage 5 revisits it with the migration/seeding round-trip and role-aware policy work. | `0_09` §5.11, §14.5 |
| What does O11 **not** authorize? | Enabling `FORCE RLS` now; adding a fifth prerequisite; treating Stage 5 as G2; closing G2; authorizing Phase 1, any migration, any role/grant/policy change or any deployment. | `0_09` §5.11, §14.5 |
| What do the four prerequisites mean? | They are **Stage 5 entry conditions**. P-O11-1 requires Phase 1 tests to pass; P-O11-2 requires the definer ownership matrix to be stable; P-O11-3 requires the migration/seeding role to be documented; P-O11-4 requires a disposable-database round-trip proving maintenance still works. | `0_09` §14.5 |
| What does OD-16 ask? | Whether the owner intends an **additional G2 evidence item** for `FORCE RLS`, or treats G2 and Stage 5 as one milestone. It does not ask to change O11 or to add a prerequisite. | 0.9C `OD-16`; 0.9E §10.3 |
| Why is OD-16 not a fifth O11 prerequisite? | O11 ratifies exactly four prerequisites and says "No additional prerequisites were added." OD-16 is a governance/evidence question about G2, not a Stage 5 entry condition. Making it a gate condition would silently amend O11. | `0_09` §5.11, §14.5 |
| Why does G2 remain a separate evidence gate? | G2 is the security gate whose status is `PARTIAL`; O10 and O12 are G2-only; `0_09` §14.5 explicitly says the Stage 5 prerequisites are not G2 evidence. Stage 5 readiness and G2 closure are different questions. | `0_09` §14.5, §14.9; tracker gate status |

### 6.3 What O11 authorizes and does not authorize

**Authorizes:**

- The `FORCE RLS` deferral to Stage 5.
- Stage 5 planning against the four prerequisites.
- No change to the Phase 1 release invariant: role separation, not `FORCE RLS`.

**Does not authorize:**

- Any `FORCE RLS` work now.
- A different deferral target (e.g. G2).
- A fifth prerequisite.
- Any claim that Stage 5 is complete or that G2 is closed.
- Any Phase 1 implementation, database connection, role/grant/policy change, credential change or deployment.

### 6.4 The four prerequisites — current evidence

| ID | Prerequisite (verbatim) | Current evidence | Status |
|---|---|---|---|
| P-O11-1 | "All Phase 1 tests pass." | No Phase 1 test has been written or run. NT-01–NT-60 are `SPECIFIED — NOT EXECUTED`. | `BLOCKED` |
| P-O11-2 | "The definer ownership matrix is stable." | Matrix designed in 0.9D Appendix C; live `proowner`/`prosecdef` values `BLOCKED` (`OD-5`). | `BLOCKED` |
| P-O11-3 | "The migration/seeding role is documented." | `OD-9` open; migration DSN/one-shot job `PROPOSED`. | `NEEDS OWNER DECISION` |
| P-O11-4 | "A disposable-database round-trip proves maintenance still works." | `OD-5` not authorized; no round-trip run. | `BLOCKED` |

None is satisfied. `FORCE RLS` cannot be enabled. No Stage 5 readiness is claimed.

### 6.5 OD-16 treatment

`OD-16` remains an open owner decision with its original subject (`FORCE RLS` adoption) and its equivalence question:

> Does the owner intend an additional G2 evidence item for `FORCE RLS`, or is G2 the same milestone as Stage 5?

Disposition:

- `OD-16` is **`NEEDS OWNER DECISION`** on that question only.
- It is **not** a Stage 5 prerequisite and **does not block** the four O11 prerequisites.
- It does **not** modify O11.
- It does **not** make `FORCE RLS` a G2 item; no G2 evidence item is added by this document.
- If the owner later answers it, the answer updates a future correction/tracker entry. Silence is not interpreted as either answer.
- The recommended option (unchanged from 0.9E) is: preserve O11's Stage 5 deferral and do **not** add a G2 evidence item. This is a recommendation, not an approval.

### 6.6 Corrected G-H and all affected references

0.9E §19 G-H currently reads:

> "Before any `FORCE RLS` work: O11's four prerequisites satisfied (P-O11-1…4) and `OD-16` equivalence answered."

The corrected rule is:

> **G-H — Before any `FORCE RLS` work:** O11's four prerequisites (P-O11-1…4) are satisfied. `OD-16` equivalence is **not** a G-H condition. `OD-16` remains a separate, non-blocking governance question. If `OD-16` is unresolved, Stage 5 may still proceed once the four prerequisites are met, but G2 status is unchanged and no additional G2 evidence is implied.

`G-H` status remains **`BLOCKED`**, because none of the four prerequisites is met. `OD-16` does not change that status.

Affected references and their corrected reading:

| Historical location | Historical text | Corrected reading |
|---|---|---|
| 0.9E §19 G-H | four prerequisites **and** OD-16 equivalence | four prerequisites only; OD-16 separate |
| 0.9E §10.4 item 4 | OD-16 is an open equivalence question | unchanged, but explicitly non-blocking to Stage 5 |
| 0.9E §20.1 residual | "`OD-16`, G-H" | Stage 5 residual is G-H/O11; OD-16 is a separate governance residual |
| 0.9E §20.5 | "G2 is closed, or `FORCE RLS` unnecessary" not claimed | unchanged; add "O11 prerequisites do not close G2" |
| 0.9D §12.4 | deferred "for G2" | deferred to **Stage 5**, per O11 |
| 0.9D §18 AF-04 | deferred to G2 | deferred to Stage 5; G2 equivalence is OD-16 |
| 0.9D §19.2 `OD-16` | "Defer to G2" | Stage 5 per O11; OD-16 asks the separate equivalence question |
| 0.9D T-21 / T13 | `OD-16` deferral | same ID, target Stage 5; G2 evidence separate |
| Tracker §0/§28/§29 | OD-16/Stage 5 references | tracker §30 forward-references this correction |
| Stage 5 references | any "G2" deferral target | Stage 5; G2 remains `PARTIAL` |
| Phase 1 references | "FORCE RLS deferred" | Phase 1 does not force RLS; this does not authorize Phase 1 |

### 6.7 G2 remains separate and `PARTIAL`

- G2 is **`PARTIAL`**.
- No O11 prerequisite is G2 evidence.
- No `FORCE RLS` evidence is added to G2.
- O10 and O12 remain `PENDING` and G2-only.
- This document does not close, move or re-scope G2.
- `FORCE RLS` is deferred, not waived. The owner-bypass risk remains recorded (`AF-04`, `R13`/T-21).

### 6.8 No invented approval

This section quotes O11 and `0_09` §14.5. It does not infer a new owner decision, does not answer OD-16, and does not claim that the owner approved a fifth prerequisite or a G2 evidence item. No new OD is assigned. The last assigned OD remains `OD-18`; the next free number, if ever needed, is `OD-19`, but this document does not need one.

---

## 7. Patient deduplication concurrency — same email, different phones

### 7.1 Rules preserved from 0.9E

0.9E §6 is preserved except for the explicit test and clarifications below:

- Canonicalization: phone `+`/digits, 6–20 digits; email `lower(trim)`, one `@`, ≤320; name trim/collapse.
- Both identifiers absent → `22023`.
- Lock set: every supplied canonical identifier, keyed `patient:<clinic_id>:<kind>:<value>`, sorted by full key text ascending, transaction-scoped `pg_advisory_xact_lock`.
- Match: phone set ∪ email set; empty → create; one row → re-select `FOR UPDATE` and re-verify; more than one row or cross-held identifier → `CF005`, no merge, no overwrite.
- Creation under the same locks; backfill only a `NULL` field on the selected row and only if no other active row holds that identifier; never overwrite; `user_id = NULL`; no membership.
- Honest limitations: disjoint identifier sets; staff paths; no unique index; one phone field.

### 7.2 Why same normalized email guarantees serialization

For two requests with the same normalized email `E` in clinic `C`:

```text
key_email = 'patient:' || C::text || ':email:' || E
key_phone1 = 'patient:' || C::text || ':phone:' || P1
key_phone2 = 'patient:' || C::text || ':phone:' || P2
```

The full-key sort places `...:email:E` before any `...:phone:P*` because `e` precedes `p`. Both requests therefore acquire `key_email` **first**. The first acquires it and proceeds; the second waits. When the first commits, the second re-reads and matches the newly created patient by email. The second does not create a second patient. The phone locks differ, but they are acquired after the common email lock, so they cannot produce a creation race.

This guarantee is conditional on **both** requests supplying the same normalized email. It does not cover disjoint identifier sets (one request email-only, the other phone-only) or staff-side creation. Those remain explicit limitations.

### 7.3 NT-43 — concurrent first booking, same email, different phones

| Field | Specification |
|---|---|
| Test ID | **NT-43** |
| Principal | `clinicflow_public` (PUB), two independent API/DB sessions |
| Preconditions | Clinic `C` active; doctor `D`; service `S`; an unambiguous bookable instant `T`; no active patient in `C` with normalized email `E`, phone `P1` or phone `P2`; no appointment at `T`; no idempotency rows for `K1`/`K2`; worker disabled |
| Request A | `email=E`, `phone=P1`, `idempotency_key=K1`, same doctor/service/start `T` |
| Request B | `email=E`, `phone=P2`, `idempotency_key=K2`, same doctor/service/start `T` |
| Concurrency | Separate connections and transactions; a barrier releases both requests after connection/transaction start so both attempt patient resolution before either commits; no artificial sleep is the sole serialization mechanism |
| Lock expectation | Both acquire `patient:C:email:E`; acquisition is serialized; the second waits; phone locks follow in sorted order; no lock is acquired before clinic resolution (0.9E §5/§11 order) |
| Idempotency | `K1 ≠ K2`; booking advisory keys differ; each has its own scope `clinic:C` and its own request hash; one response must not be replayed to the other |
| Expected patient | Exactly one active patient row in `C` for `E`; `email=E`; `phone` is the first committed non-null value (`P1` or `P2`); `user_id IS NULL`; no second patient row; no merge |
| Expected bookings | Two distinct appointments at `T`? **No.** If `T` is the same exact slot and the service/doctor duration overlaps, the exclusion constraint permits only one appointment. The test must use two **different non-overlapping bookable instants** if it is asserting two successful bookings; if it deliberately uses the same instant, exactly one booking succeeds and the loser gets `CF002` with a full rollback. NT-43's primary variant uses two distinct non-overlapping instants `T1`/`T2` from the same generated slot set so both bookings can commit. |
| Expected linkage | Both committed appointments reference the same single patient id. |
| Conflict variant | If `P2` already belongs to a different active patient (or `P1` does), the request that would attach it must fail closed `CF005`, write zero patient/appointment/invoice/idempotency rows, and mutate neither patient. |
| Deadlock | No `40P01`; if the lock waiter times out, the test reports the timeout as a failure, not as success. |
| Evidence | Two connection ids/backend pids, the lock keys observed, both request/response transcripts, redacted SQL counts for patients/appointments/idempotency rows, and the final row snapshots. |

### 7.4 Required assertions

1. `SELECT count(*) FROM patients WHERE clinic_id=C AND is_active AND lower(email)=E` = **1**.
2. Total patients created for this scenario = **1**; no row for `P1`-only or `P2`-only was created separately.
3. Both committed appointments have `patient_id` = that one patient.
4. The two appointments have distinct ids and are both visible; the two idempotency rows have distinct key hashes and both exist.
5. Replaying `K1` returns request A's stored outcome and zero writes; replaying `K2` returns request B's stored outcome. A cross-replay (`K1` with B's payload or vice versa) fails `CF001`.
6. The patient's `phone` is exactly one of `P1`/`P2`, is non-null, and is not changed by the second request. No overwrite occurs.
7. The second request's phone is **not** silently attached when the patient already has a non-null phone. It is also not used to overwrite the first. The patient row has one phone field; this is a stated data-model limitation, not a merge.
8. `user_id IS NULL` on the created patient; no membership row; no `patients` update moves an identifier between rows.
9. No deadlock (`40P01`); the lock ordering is deterministic and the test completes within its bound.
10. If the scenario is run with `P1`/`P2` supplied in opposite textual order, the outcome is the same (sorted full keys).
11. If `E` is supplied with different case/whitespace but normalizes to the same `E`, both requests still serialize on the same email key.
12. If either phone is already held by another active patient, the conflicting request returns `CF005`/`409`, zero writes, and neither patient is merged or mutated.

### 7.5 What NT-43 does not prove

- It does not prove deduplication for **disjoint** identifier sets (email-only vs phone-only). No design can, without a shared identifier or an identity-verification step; this is a documented limitation.
- It does not cover staff-side `create_patient`, which does not take these locks.
- It does not add a unique index or a schema constraint.
- It does not retain both phone numbers. The schema has one phone field; the second is not persisted on the patient. If the product requires both, a schema/product decision is needed; no OD is invented here.
- It does not prove `P1`/`P2` are the same person in reality; it proves the public path serializes the shared email and fails closed on conflicting associations.

### 7.6 Additions to the matrix, threat model and verification plan

- NT-43 is in §9 immediately after NT-42.
- T-26 is updated to include NT-43; T-34 is added for the same-email/different-phone race.
- AC-PD-1–AC-PD-6 are in §11.
- G-K/G-F evidence includes NT-43 when the patient path is exercised; no worker activation depends on it, but the booking path cannot be accepted without it.
- The test is `SPECIFIED — NOT EXECUTED`; execution requires an authorized disposable DB (`OD-5`) and is `BLOCKED`.

### 7.7 Residuals

| Residual | Honest statement |
|---|---|
| Disjoint identifiers | Email-only vs phone-only requests can create two records. Not fixed; requires identity verification or a clinic uniqueness policy (`OD-12` context). |
| Staff path | `create_patient` does not use the public locks; staff-created duplicates remain possible. |
| No unique index | `(clinic_id, email)`/`(clinic_id, phone)` uniqueness is a future authorized migration with a data-reconciliation decision. |
| One phone | The patient row retains one non-null phone; the other supplied phone is not persisted there. No overwrite is claimed; no both-phones capability is claimed. |
| Lock hash collisions | `hashtextextended` collisions can over-serialize, not under-serialize. The design does not rely on collision-freedom for correctness; a collision causes extra waiting. |
| No execution | NT-43 has not run. |

---

## 8. Consolidated corrections to affected 0.9E controls

### 8.1 Booking sequence references

0.9E §11.2 step 5 resolves `p_start_at` with `v_tz` and may return `CF006`. This remains correct. The following clarifications apply:

- The resolver is the §5.4/DST contract, not the current Python `combine_local`.
- A naive gap/overlap is `CF006`; an offset-aware instant that is not a slot is `CF002`.
- The booking response includes `timezone` and the exact `start_at`/`end_at`; the slot projection may include the §5.2 fields. `D-Q5` fields are not removed or renamed.
- The client may submit an RFC 3339 `start_at` with offset; it never submits a `clinic_tz`, offset or label as authority.
- The idempotency request hash uses the canonical UTC instant, so two different offsets that resolve to the same instant hash identically; two different repeated-hour instants hash differently.

### 8.2 Lock references

0.9E §13 (D1–D4, LR-1–LR-7) is preserved. NT-43 adds no new lock domain and no new lock order:

- Booking lock `(clinic, key_hash)` is acquired before patient locks.
- Patient locks are sorted full-key ascending; email precedes phone.
- The same-email guarantee is a consequence of the common email key, not a new global lock.
- No patient row lock is used to serialize a nonexistent row; the advisory lock is the serializer.
- The timezone fingerprint is a read/check, not a lock; it does not enter the lock order.

### 8.3 Authentication references

0.9E §12 (auth lifecycle) is preserved. `OD-18` remains auth-email delivery; `OD-13` remains pre-T0 token invalidation; `OD-17` remains worker role/DSN. The outbox correction does not create a new auth flow:

- New auth mail is synchronous from process memory; no auth outbox row.
- Legacy auth rows are deleted (non-sent) or redacted (sent) under §4.
- Redaction is not a substitute for `OD-13` rotation; both are required.
- `auth_token_dedupe_key` remains a one-way digest and is preserved on sent rows.

### 8.4 Worker and outbox controls

0.9E §14 controls are updated as follows (old IDs preserved; new controls added):

| Control | Mechanism | Evidence | Status |
|---|---|---|---|
| C-1 no new secret in outbox | Synchronous auth mail; no auth kind enqueued | Code review + NT-33 | `PROPOSED` |
| C-2 canonical classifier | One `app_private.classify_outbox_row` + view | Function/view body; NT-52 | `PROPOSED` |
| C-3 inventory | Read-only counts by classification/status/kind | Signed report | `BLOCKED` (`OD-5`) |
| C-4 non-sent deletion | Explicit non-sent status list; delete only `AUTH_LIVE` | `N_DELETED`; NT-44/46 | `BLOCKED` |
| C-5 sent redaction | Redact subject/body, preserve audit metadata, exact marker | `N_REDACTED`; NT-45 | `BLOCKED` |
| C-6 quarantine | Unknown status/kind/marker/inconsistent row; no auto-mutation | `N_REMAIN_QUARANTINE`; NT-51 | `BLOCKED` |
| C-7 proof counts | §4.5 partition and raw token scan | Signed acceptance | `BLOCKED` |
| C-8 claim allowlist | Pinned constant; default deny | Function body; NT-30/NT-32 | `PROPOSED` |
| C-9 claim double filter | Allowlist + `CLASSIFY<>AUTH_LIVE` + no marker | Function body; NT-53 | `PROPOSED` |
| C-10 disjointness | Migration aborts if allowlist ∩ denylist ≠ ∅ | Migration output | `PROPOSED` |
| C-11 separate worker role | `OD-17` role/DSN; zero table grants; function-only | Catalog checks W-01/W-02 | `NEEDS OWNER DECISION` |
| C-12 no secret in errors | Static reason codes; no provider response | NT-33 | `PROPOSED` |
| C-13 activation gate | G-4.1–G-4.12 all evidenced; independent acceptance | Gate checklist | `BLOCKED` |
| C-14 rotation | `OD-13` invalidates pre-T0 tokens | Token count; cutover record | `BLOCKED` |
| C-15 retry/dead-letter | Non-auth only; capped attempts; static reason | `OD-17` | `NEEDS OWNER DECISION` |

The corrected claim contract is conceptually:

```text
app.worker_claim_outbox(p_limit integer)
  RETURNS TABLE(id uuid, clinic_id uuid, recipient_email text,
                subject text, body text, kind text)

  v_allowlist := ARRAY['appointment_confirmed','appointment_cancelled',
                       'appointment_rescheduled','payment_receipt', ...]
  -- pinned inside the function; empty/unknown => zero rows

  SELECT ...
    FROM public.notification_outbox o
   WHERE o.status = 'pending'
     AND o.scheduled_at <= now()
     AND o.kind = ANY (v_allowlist)
     AND app_private.classify_outbox_row(o.status, o.kind, o.subject, o.body, o.sent_at)
         = 'NOT_AUTH_SENSITIVE'
     AND o.subject <> '[redacted:auth-secret]'
     AND o.body    <> '[redacted:auth-secret]'
   ORDER BY o.scheduled_at
   FOR UPDATE SKIP LOCKED
   LIMIT p_limit;
```

No `kind` parameter is accepted. The worker cannot widen its allowlist. `worker_complete_outbox` writes only `sent`/`failed`, `attempts`, `sent_at` and a static reason code. The exact allowlist values must be captured from the deployed data (`SELECT DISTINCT kind`, `BLOCKED` under `OD-5`), not from the Python enum.

### 8.5 DST checklist

0.9E §15 checklist is replaced by:

| Check | Requirement | Status |
|---|---|---|
| DST-1 | All instants UTC; local only at render | `PROPOSED` |
| DST-2 | Nonexistent boundary → window skipped, counted | `PROPOSED` |
| DST-3 | Ambiguous boundary → window skipped, counted | `PROPOSED` |
| DST-4 | Unambiguous window spanning internal transition is not skipped; candidates advanced in UTC | `PROPOSED` |
| DST-5 | Repeated local times produce two slots with different offsets/labels; no local-label dedupe | `PROPOSED` |
| DST-6 | Naive gap/overlap input → `CF006`, never normalized | `PROPOSED` |
| DST-7 | Offset-aware input matched by exact instant; valid non-slot → `CF002` | `PROPOSED` |
| DST-8 | Exact label format with mandatory offset; abbreviation optional | `PROPOSED` |
| DST-9 | Range boundaries use the same resolver | `PROPOSED` |
| DST-10 | One shared SQL slot helper; one renderer | `PROPOSED` |
| DST-11 | tzdata pinned, fingerprinted, compared; mismatch → `CF007`/`503` | `PROPOSED` |
| DST-12 | Golden vectors NT-54–NT-60 pass | `SPECIFIED — NOT EXECUTED` |
| DST-13 | Skipped-window counter by zone/date/reason | `PROPOSED` |

Until DST-12 is green, no claim of parity is made. The current Python engine is the reference oracle, not a conforming implementation.

### 8.6 Owner-decision register

0.9E §18 remains the canonical register. This correction:

- preserves `OD-1`–`OD-18` subjects and statuses;
- keeps `OD-6` **CLOSED**, `OD-2` **CLOSED — withdrawn**, `OD-3` **SUPERSEDED by OD-10**;
- keeps `OD-16` **`NEEDS OWNER DECISION`** on the equivalence question only;
- keeps `OD-18` as auth-email delivery;
- assigns no new OD; last assigned is `OD-18`, next free is `OD-19` if ever needed;
- does not renumber any ID.

### 8.7 Sequencing and gate corrections

0.9E §19 G-A–G-I are preserved, except G-H as corrected in §6.6. Two gates are added:

| Gate | Attached to | Requirement | Evidence | Status |
|---|---|---|---|---|
| G-J | Before any public slot exposure in an environment | tzdata manifest complete; Python/PostgreSQL fingerprint parity; `CF007` fail-closed path verified; NT-54–NT-60 accepted | Manifest + fingerprint + test result files | `BLOCKED` |
| G-K | Before G-F/worker activation | Outbox canonical classifier parity (NT-52); proof counts accepted (`N_REMAIN_LIVE=0`, `N_REMAIN_QUARANTINE=0`, `N_UNCLASSIFIABLE=0`, `N_TOKEN_SCAN=0`, sent-count equality); independent acceptance recorded | Signed cleanup report + NT-44–NT-53 | `BLOCKED` (`OD-5`) |

`G-H` corrected:

| Gate | Attached to | Requirement | Evidence | Status |
|---|---|---|---|---|
| G-H | Before any `FORCE RLS` work | O11's four prerequisites (P-O11-1…4) satisfied. **OD-16 equivalence is not a G-H condition.** | §6.4 evidence | `BLOCKED` |

Sequencing rules:

1. No implementation task starts before G-A; an owner decision cannot be inferred from a design.
2. G-D precedes any catalog assertion.
3. G-K precedes G-F; the worker is not a purge tool.
4. G-F precedes worker activation.
5. G-G precedes O8 cutover.
6. G-J precedes any public slot exposure; a mismatch blocks booking and readiness.
7. `FORCE RLS` (G-H) is after Phase 1, per O11; it is not a Phase 1 task and not a G2 substitute.
8. Any change to the corrected topics requires a new correction document; editing 0.9E silently is not permitted.

---

## 9. Updated negative-test matrix

Every row is **`SPECIFIED — NOT EXECUTED`**. NT-01–NT-42 preserve the 0.9E expectations, with corrected expectations where §4–§7 require them. NT-43–NT-60 are new. The live-catalog portion is additionally `BLOCKED` by `OD-5`; the status column remains the mandated test vocabulary, and the blocker is stated after the matrix.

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
| NT-31 | Purge predicate across statuses | OWNER | Auth rows deleted/redacted by explicit status; clean rows untouched | `SPECIFIED — NOT EXECUTED` |
| NT-32 | Empty allowlist | worker | Zero claims; zero row locks | `SPECIFIED — NOT EXECUTED` |
| NT-33 | New auth flows | APP | No outbox row; no secret anywhere | `SPECIFIED — NOT EXECUTED` |
| NT-34 | Non-auth notification | worker | Claimed/sent once; marked `sent` | `SPECIFIED — NOT EXECUTED` |
| NT-35 | Auth mail provider failure | APP | Generic response; no outbox row; no partial account state | `SPECIFIED — NOT EXECUTED` |
| NT-36 | F21/F22 slot parity matrix | PUB | Identical instants, branches, labels, ordering | `SPECIFIED — NOT EXECUTED` |
| NT-37 | Naive gap/overlap across all matrix zones | PUB | `CF006` in every zone | `SPECIFIED — NOT EXECUTED` |
| NT-38 | Skipped-window diagnostics | PUB | Counter increments by zone/date/reason | `SPECIFIED — NOT EXECUTED` |
| NT-39 | Label rendering across offsets | PUB | One documented format; clinic tz only; offset present | `SPECIFIED — NOT EXECUTED` |
| NT-40 | Auth lock matrix (F7/F9/F8/F16/F17/F18) | AUTH | No `40P01`; correct terminal state | `SPECIFIED — NOT EXECUTED` |
| NT-41 | Static lock-edge inspection | reviewer | Every lock maps to a declared edge | `SPECIFIED — NOT EXECUTED` |
| NT-42 | FK implicit `KEY SHARE` | AUTH | No orphan session/token; lock visible | `SPECIFIED — NOT EXECUTED` |
| **NT-43** | **Two concurrent first bookings, same normalized email `E`, different phones `P1`/`P2`, different idempotency keys `K1`/`K2`, no existing patient, separate connections/transactions, different non-overlapping slots `T1`/`T2`** | **PUB** | **Exactly one patient; both appointments link to it; independent idempotency; no merge; no overwrite; common email lock serializes; no `40P01`; conflicting phone association variant → `CF005`, zero writes** | `SPECIFIED — NOT EXECUTED` |
| **NT-44** | **Sent auth row is not deleted by cleanup** | **OWNER** | **Row still exists with `status='sent'`; `sent_at` unchanged; `id`/`kind`/`dedupe_key`/`attempts` unchanged** | `SPECIFIED — NOT EXECUTED` |
| **NT-45** | **Sent auth row is redacted, not delivered again** | **OWNER** | **`subject='[redacted:auth-secret]'`, `body='[redacted:auth-secret]'`, `last_error IS NULL`; no token/URL remains; `sent_at` preserved; worker never claims it** | `SPECIFIED — NOT EXECUTED` |
| **NT-46** | **Pending/sending/failed/retrying auth rows are deleted; unrelated non-auth rows remain** | **OWNER** | **Every `AUTH_LIVE` non-sent row deleted; each non-auth row byte-identical; `N_DELETED` matches the non-sent auth count** | `SPECIFIED — NOT EXECUTED` |
| **NT-47** | **Unrelated notifications remain unchanged** | **OWNER** | **A non-auth sent row, a non-auth pending row and a benign body containing the word "verify" but no token-bearing URL are untouched; no classification false positive on the benign row** | `SPECIFIED — NOT EXECUTED` |
| **NT-48** | **Invitation and magic-link token patterns** | **OWNER** | **Synthetic `kind='invitation'`/`kind='magic_login'` rows and bodies with `/invite?token=`, `/magic?token=`, `/invitation/...` are classified `AUTH_LIVE`; non-sent deleted, sent redacted; no mail claimed** | `SPECIFIED — NOT EXECUTED` |
| **NT-49** | **Unknown auth-like kinds** | **OWNER** | **`password_reset_v2`, `email_verify_otp`, `auth_magic_link`, `login_link` are classified `AUTH_LIVE` even if the body looks benign; handled by status; no delivery** | `SPECIFIED — NOT EXECUTED` |
| **NT-50** | **Unexpected token-bearing URL/body formats** | **OWNER** | **`?code=`, `?sig=`, `?otp=`, `?access_token=`, `#token=`, `/auth/confirm/...`, percent-encoded, mixed-case, HTML-escaped and fragment forms are `AUTH_LIVE`; no non-redacted token survives** | `SPECIFIED — NOT EXECUTED` |
| **NT-51** | **Unknown status values fail closed** | **OWNER** | **A fixture row with a status outside the known set (created via a disposable-DB test enum extension) is `QUARANTINE_UNKNOWN_STATUS`; not deleted, not redacted, worker claims zero, activation fails** | `SPECIFIED — NOT EXECUTED` |
| **NT-52** | **Inventory/purge/redact/verify/claim predicate parity** | **OWNER + reviewer** | **One fixture through all five consumers yields identical selected sets; every `AUTH_LIVE` row is deleted or redacted; no row selected by inventory is missed; no row selected by claim is `AUTH_LIVE`; marker rows are excluded** | `SPECIFIED — NOT EXECUTED` |
| **NT-53** | **Worker remains disabled when any sensitive row remains** | **OWNER + worker** | **One remaining pending auth row, one quarantine row or one unclassifiable row makes G-K/G-F fail; claim returns zero; no mail is sent; no startup flag overrides** | `SPECIFIED — NOT EXECUTED` |
| **NT-54** | **Python/PostgreSQL tzdata fingerprint parity — ordinary dates** | **APP + DB** | **Identical fingerprint for the frozen ordinary-date vectors; readiness passes** | `SPECIFIED — NOT EXECUTED` |
| **NT-55** | **Spring-forward gap vectors** | **APP + DB** | **Boundary gap → window skipped and counted; internal gap omits nonexistent local times; naive input `CF006`; offset-aware instant matched exactly** | `SPECIFIED — NOT EXECUTED` |
| **NT-56** | **Fall-back overlap and internal-overlap vectors** | **APP + DB** | **Ambiguous boundary → skipped/counted; unambiguous internal-overlap window returns both occurrences with distinct offsets/labels; no local-label dedupe** | `SPECIFIED — NOT EXECUTED` |
| **NT-57** | **Midnight-transition and half-hour/45-minute offset vectors** | **APP + DB** | **Boundary resolved or rejected consistently; labels carry correct offsets; no server-zone leakage** | `SPECIFIED — NOT EXECUTED` |
| **NT-58** | **Historical timezone-rule changes** | **APP + DB** | **Both engines produce identical instants/labels for the frozen historical vectors** | `SPECIFIED — NOT EXECUTED` |
| **NT-59** | **Exact label format and repeated-label distinctness** | **APP** | **Every label matches §5.3; two different UTC instants with the same local wall clock have different labels; no label omits the offset; no local-only label** | `SPECIFIED — NOT EXECUTED` |
| **NT-60** | **Controlled tzdata update and mismatch fail-closed** | **APP + DB + deploy** | **Unknown/mismatched fingerprint → `CF007`/`503`, readiness fails, no UTC fallback; matching manifest/vector update → acceptance; no one-sided update** | `SPECIFIED — NOT EXECUTED` |

Supplemental catalog assertions NT-C01–NT-C06 (0.9D §17) remain required and unchanged. They are `SPECIFIED — NOT EXECUTED` and `BLOCKED` by `OD-5` for the live-catalog portion.

Programme rules (unchanged):

- Real concurrent connections are required for NT-14, NT-15, NT-17, NT-25, NT-26, NT-28, NT-40 and NT-43. Simulated state is not acceptable evidence.
- A test that cannot run is reported `BLOCKED`, never "passed by inspection".
- No test is added to the repository by this document.
- Evidence = redacted command output, test id, environment, timestamp and result file.
- NT-51 requires a disposable-DB test enum extension or an equivalent fixture; that is test infrastructure, not a production schema change, and it is not authorized here.

---

## 10. Updated threat-model references

0.9E §17 is updated as follows. Existing T-01–T-29 keep their meaning; T-21/T-26/T-27/T-28 are re-pointed; T-30–T-34 are added.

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
| T-15 | Reset/verification replay or secret at rest | F16/F17 one-time; synchronous mail (`OD-18`); §4 cleanup | NT-19, NT-33, NT-44–NT-53 |
| T-16 | Platform request without trusted context | `begin_request_context` | NT-20 |
| T-17 | Definer search-path hijack | `search_path=pg_catalog`; qualified names | NT-C02 |
| T-18 | `PUBLIC` execute on definer function | Revoke-then-grant; catalog assertion | NT-C02 |
| T-19 | `SET ROLE` to definer/auth/public | No membership; `NOINHERIT` | NT-C03 |
| T-20 | Error/log leakage of SQL/DSN/token/PII | Static codes; `hide_parameters`; log capture | NT-19, NT-33 |
| T-21 | Owner connection bypasses RLS | Role separation; `FORCE RLS` deferred to **Stage 5** by O11; G2 remains `PARTIAL`; OD-16 is separate | deployment check; G-H |
| T-22 | Statement pooling detaches ledger | Session/transaction pooling (`OD-8`) | NT-17 |
| T-23 | Migration DSN used by API | Separate one-shot job (`OD-9`) | deployment check |
| T-24 | Unverified registration creates attacker account | F25 (`OD-10`); `OD-15` | NT-19 |
| **T-25** | Booking lock taken on an untrusted/unresolved clinic scope | §5 order; server-resolved clinic only | NT-21–NT-23 |
| **T-26** | Two people merged or one person split by identifier matching, including same-email/different-phone concurrency | §6 union-of-identifiers locks; common email key; `CF005`; no oldest-wins; NT-43 | NT-25–NT-29, **NT-43** |
| **T-27** | Legacy auth token delivered or exposed by the worker; sent row deleted or left live; classifier drift | §4 canonical classifier, delete/redact/quarantine, proof counts, double-filtered claim, G-K/G-F | NT-30–NT-35, **NT-44–NT-53** |
| **T-28** | Silent DST normalization books the wrong wall-clock time; repeated fall-back label is ambiguous | §5 exact identity/label, DST-1–DST-12, `CF006`, tzdata parity | NT-24, NT-36–NT-39, **NT-54–NT-60** |
| **T-29** | Lock-order inversion deadlocks or corrupts auth state | §9 DAG; L-1–L-7 | NT-40–NT-42 |
| **T-30** | Auth-sensitive outbox row survives cleanup or is misclassified, and the worker delivers a live token | One canonical classifier; explicit non-sent deletion; sent redaction; quarantine; `N_TOKEN_SCAN=0`; G-K before G-F | NT-44–NT-53 |
| **T-31** | Sent auth row is deleted, destroying audit and masking exposure | Sent rows never deleted; sent-count equality; exact marker; audit metadata preserved | NT-44, NT-45, NT-52 |
| **T-32** | Python and PostgreSQL tzdata differ, so a slot instant/label is wrong | Pinned versions; fingerprint parity; `CF007`; G-J; controlled update | NT-54–NT-60 |
| **T-33** | Two different UTC instants share one local label and the patient books the wrong occurrence | Slot key uses UTC; label always includes offset; no local-label dedupe; both occurrences returned | NT-56, NT-59 |
| **T-34** | Same-email/different-phone concurrent first bookings create duplicate patients or overwrite identifiers | Common email advisory lock; sorted full-key order; re-match after wait; `CF005` on conflict; no merge/overwrite | **NT-43** |

---

## 11. Acceptance criteria

These are design acceptance criteria. They are **DOCUMENTED** here; their verification is **SPECIFIED — NOT EXECUTED**. No criterion is claimed as met.

### 11.1 Outbox

| ID | Criterion | Verification |
|---|---|---|
| AC-OB-1 | Inventory, classification, deletion, redaction, verification and worker gate use one canonical classification model | NT-52; function/view body review |
| AC-OB-2 | Sent authentication rows are redacted, never deleted | NT-44, NT-45; sent-count equality |
| AC-OB-3 | Non-sent authentication rows are handled by explicit status rules (`pending`/`sending`/`failed`/`retrying`) | NT-46; Appendix C predicate |
| AC-OB-4 | Unknown kinds, unknown statuses, invalid markers and unclassifiable rows fail closed and are quarantined | NT-49, NT-51; `N_REMAIN_QUARANTINE=0` |
| AC-OB-5 | Unrelated notifications remain unchanged | NT-47; `N_NON_AUTH_MUTATED=0` |
| AC-OB-6 | Cleanup proof reports before/deleted/redacted/quarantined/remaining/unclassifiable and no usable token remains | §4.5; `N_TOKEN_SCAN=0` |
| AC-OB-7 | Worker remains disabled until cleanup proof is independently accepted | G-K/G-F; NT-53 |
| AC-OB-8 | Predicate parity and drift prevention are implemented and tested | NT-52; one definition rule |

### 11.2 DST

| ID | Criterion | Verification |
|---|---|---|
| AC-DST-1 | Slot identity is `(clinic, doctor, service, branch, UTC instant)`; local wall clock is not identity | NT-36, NT-56 |
| AC-DST-2 | Exact user-facing label includes the offset and distinguishes repeated local times | NT-59 |
| AC-DST-3 | Unambiguous window spanning an internal fall-back overlap returns both occurrences with distinct labels | NT-56 |
| AC-DST-4 | Nonexistent/ambiguous boundaries are skipped and counted; internal gaps/overlaps follow DST-4–DST-6 | NT-55, NT-56 |
| AC-DST-5 | Naive gap/overlap input is `CF006`; offset-aware input is `CF002`/match, never normalized | NT-37, NT-55 |
| AC-DST-6 | Schedule-window skipping impact is stated as whole-window loss, not "at most one hour" | §5.7; documentary check |
| AC-DST-7 | Python/PostgreSQL tzdata versions are visible, pinned, fingerprinted and fail closed on mismatch (`CF007`) | NT-54–NT-60; G-J |

### 11.3 Governance

| ID | Criterion | Verification |
|---|---|---|
| AC-GOV-1 | O11 retains exactly four prerequisites, verbatim, with no addition | §6.1; documentary check against `0_09` §14.5 |
| AC-GOV-2 | OD-16 is not a fifth O11 prerequisite and does not gate Stage 5 under O11 | §6.2–§6.6; G-H text |
| AC-GOV-3 | G2 remains separate and `PARTIAL`; O11 prerequisites are not G2 evidence | §6.7; tracker |
| AC-GOV-4 | No new OD is invented; no OD renumbered or reused | §8.6; documentary check |

### 11.4 Patient concurrency

| ID | Criterion | Verification |
|---|---|---|
| AC-PD-1 | Two concurrent first bookings with same normalized email, different phones, different keys, no existing patient produce exactly one patient | NT-43 |
| AC-PD-2 | Both bookings link to that patient and are handled by their independent idempotency keys | NT-43 |
| AC-PD-3 | No patient merge and no identifier overwrite | NT-43 |
| AC-PD-4 | A conflicting phone/email association fails closed `CF005` with zero writes | NT-43 conflict variant; NT-26 |
| AC-PD-5 | Lock ordering is deterministic and deadlock-safe; no `40P01` | NT-43; NT-40 |
| AC-PD-6 | Disjoint-identifier and staff-path limitations remain explicitly documented | §7.7; NT-43 scope |

### 11.5 Cross-document and authorization

| ID | Criterion | Verification |
|---|---|---|
| AC-X-1 | 0.9C/0.9D/0.9E remain byte-identical to their pre-0.9F state | git status/hash check |
| AC-X-2 | Tracker update is append-only; prior entries/verdicts preserved | §30 diff review |
| AC-X-3 | No code, SQL, migration, database, test execution, worker activation, deployment or production change occurred | git status; authorization boundary |

---

## 12. Implementation verification plan

No task below is authorized. The plan exists so the next reviewer can see how the corrected design would be verified after separate authorization.

### 12.1 Evidence order

1. **G-A owner records** (`OD-18`, `OD-7`, `OD-4`, `OD-1`, `OD-16` disposition).
2. **G-D read-only baseline** (`OD-5`): roles, ACLs, policies, function owners, head, deployed outbox kinds/counts.
3. **G-B lock edges** published and reviewed (NT-41).
4. **G-C DST contract** published; golden vectors frozen.
5. **G-J tzdata manifest/fingerprint** accepted before public slot exposure.
6. **G-K outbox classifier/proof** accepted before worker activation.
7. **G-F worker activation** only after G-K and all G-4 gates.
8. **G-G O8 cutover** after cleanup/rotation.
9. **G-I release tests** NT-01–NT-60 on a real disposable DB.
10. **G-H Stage 5** only after O11's four prerequisites; OD-16 separate.

### 12.2 Outbox verification recipe (specification)

1. Quiesce all workers/schedulers; prove no worker advisory lock is held.
2. Start a maintenance transaction (or an equivalent quiesce window with row locks).
3. Capture `N0_*` from the canonical view.
4. Redact every `AUTH_LIVE` `sent` row to the exact marker; capture `N_REDACTED`.
5. Delete every `AUTH_LIVE` row with `status IN ('pending','sending','failed','retrying')`; capture `N_DELETED`.
6. Do not touch `NOT_AUTH_SENSITIVE` rows; do not touch quarantine rows.
7. Commit only after the statements succeed; capture `N_REMAIN_*`, `N_SENT_AUTH_AFTER`, `N_TOKEN_SCAN`, `N_NON_AUTH_MUTATED`, `N_TOTAL_*`.
8. Verify §4.5 identities.
9. Run NT-52 on the same fixture; run NT-53 with a residual row.
10. Independent security acceptance signs the report. Until then, worker remains disabled.

Nothing in this recipe is executed by this document. It is a specification.

### 12.3 DST verification recipe (specification)

1. Freeze the golden vector file and its version.
2. Record Python tzdata source/release and PostgreSQL image digest/OS package version.
3. Run the Python and SQL fingerprint functions over the same vectors; compare.
4. Run NT-54–NT-60 on a disposable DB and a disposable app environment.
5. Verify `CF007` blocks booking and readiness on a deliberate mismatch.
6. Verify labels for repeated times using NT-59.
7. Accept only if fingerprint and vectors match; otherwise keep G-J `BLOCKED`.

### 12.4 Patient concurrency verification recipe (specification)

1. Authorize a disposable DB (`OD-5`) with two real connections.
2. Seed clinic/doctor/service and two non-overlapping slots.
3. Ensure no patient with `E`/`P1`/`P2`; no idempotency `K1`/`K2`.
4. Start both transactions; barrier; release both.
5. Assert §7.4/AC-PD-1–6.
6. Run the conflict variant and the normalization variant.
7. Record backend pids, lock keys, transcripts and final snapshots.
8. Report `SPECIFIED — NOT EXECUTED` until the run actually happens; then report the real result, not a design claim.

---

## 13. Residuals, blockers and unresolved decisions

### 13.1 Corrected in text, still open in code

| Residual | Severity | Why it is still open | Owner / gate |
|---|---|---|---|
| Raw auth token written to `notification_outbox.body` | **Critical** | Source still does it; §4 forbids new writes and specifies cleanup, but nothing is implemented or counted | `OD-18`, `OD-13`, G-K |
| Worker claims/delivers any pending kind | High | No `kind` filter/classifier in current `process_outbox`; claim function not implemented | `OD-17`, G-F |
| Worker uses the runtime DSN | High | `worker.py` imports the runtime engine/session | `OD-17` |
| Runtime can insert `users` | High | F25 not ratified/implemented | `OD-10` |
| No live catalog/ACL/policy/function-owner evidence | High | `OD-5` not authorized | `OD-5`, G-D |
| No rate limiting/shared store/CAPTCHA | High | `OD-7` not decided | `OD-7` |
| Statement pooling can detach the ledger | High | `OD-8` not decided | `OD-8` |
| No `FORCE RLS` | Medium | Deferred to Stage 5 by O11; four prerequisites unmet; G2 `PARTIAL` | G-H; OD-16 separate |
| F7 accepts a refresh cookie without old proof | Medium | `OD-14` not decided | `OD-14` |
| Legacy tokens valid until expiry | Medium | `OD-13` not decided | `OD-13` |
| DST policy not implemented; parity unproven | High | Current Python engine nonconforming; no fingerprint/resolver | §5, G-J |
| tzdata not pinned | High | Current images/deps float; versions `NOT VERIFIED` | TZ-1/TZ-2, G-J |
| F16/F7 lock-order document inconsistency | Medium | Corrected in 0.9E §9; code bodies unchanged | G-B |
| Patient dedup has no DB uniqueness constraint | Medium | Schema change out of scope; public path serialized only | §7.7 |
| Same-email/different-phone test not run | Medium | NT-43 `SPECIFIED — NOT EXECUTED`; `OD-5` | G-I |
| Second phone not persisted on one-phone patient row | Medium | Data-model limitation; no overwrite is claimed | §7.7 |

### 13.2 Blocked evidence (`OD-5`)

The following cannot be asserted from source and remain `BLOCKED`:

- actual `pg_roles` flags for every application role;
- actual `relacl` / `relforcerowsecurity` for all 26 RLS tables;
- actual policy count and targets;
- `pg_proc` ownership, `prosecdef`, `proconfig`, `proacl`;
- `pg_auth_members` / `SET ROLE` behavior;
- definer column grants;
- `clinics.slug` uniqueness and active-clinic resolver;
- actual exclusion-constraint definition;
- actual migration head on the target;
- actual `kind` values and row counts in `notification_outbox`;
- backup/PITR retention window;
- Python/PostgreSQL tzdata versions and actual runtime fingerprint.

No statement in §4–§7 depends on a value from this list being observed; the design is specified against the target state and flagged where live state matters.

### 13.3 Owner decisions outstanding

Fifteen decisions remain open: `OD-1`, `OD-4`, `OD-5`, `OD-7`, `OD-8`, `OD-9`, `OD-10`, `OD-11`, `OD-12`, `OD-13`, `OD-14`, `OD-15`, `OD-16`, `OD-17`, `OD-18`. Two are closed (`OD-6`; `OD-2` withdrawn); one is superseded (`OD-3`).

`OD-16` is unresolved on the equivalence question only. It does not block Stage 5 under O11 and does not change G2.

### 13.4 Residuals introduced or sharpened by this correction

| Residual | Honest statement |
|---|---|
| Quarantine is manual | An unknown status/kind or invalid marker leaves a row for owner review. The worker stays disabled until it is resolved. |
| Raw token scan is a second implementation | The classifier and the scan must be kept aligned; NT-52 and NT-50 are the drift checks. |
| `CF007` is new | It is free now; client error handling must be updated when implemented. It does not change `D-Q5` success fields. |
| TZ fingerprint vectors are frozen | A tzdata update changes the vectors through a controlled release, not a silent test edit. |
| Whole-window DST loss | The skip policy can remove a whole window/day; no availability guarantee is made. |
| Same-email guarantee is conditional | It holds only when both requests supply the same normalized email; disjoint sets remain exposed. |
| Second phone | The patient row keeps one non-null phone; the other is not persisted there. No merge/overwrite is claimed. |
| OD-16 | It remains a governance question; it neither closes G2 nor blocks Stage 5. |

### 13.5 What is explicitly not claimed

- Not claimed: the design is implemented.
- Not claimed: any test passes.
- Not claimed: the outbox is clean or safe today.
- Not claimed: the worker can be activated.
- Not claimed: DST parity exists or the Python engine conforms.
- Not claimed: tzdata versions match.
- Not claimed: one patient is guaranteed for disjoint identifiers or staff creation.
- Not claimed: G2 is closed, Stage 5 is approved, or Phase 1 is authorized.
- Not claimed: `FORCE RLS` is unnecessary. It is deferred by O11, not waived.

---

## 14. Cross-document consistency and forward references

### 14.1 References searched

The security-document set was searched for: outbox cleanup, worker activation, authentication token exposure, DST, slot labels, timezone parity, patient deduplication, concurrency locks, O11, OD-16, G-H, G2, Stage 5 and Phase 1 authorization. Historical 0.9C, 0.9D and 0.9E are **not edited**; the following table is the forward-reference map.

### 14.2 Forward-reference map

| Historical location | Historical statement | 0.9F correction | Read with |
|---|---|---|---|
| 0.9E §7.3 inventory | Broad `kind OR body` predicate | Canonical classifier | §4.2, Appendix C |
| 0.9E §7.3 step 3 delete | No status predicate; can delete sent rows; mentions `sending` | Explicit non-sent list; sent never deleted | §4.3–§4.4 |
| 0.9E §7.3 step 4 redact | Redacts after deletion; same predicate drift | Redact only `sent`; exact marker; preserve audit | §4.4.2 |
| 0.9E §7.4 allowlist | Kind allowlist only; no classifier/marker double filter | Add C-9 double filter | §8.4 |
| 0.9E §7.5 gates | G-4.1–G-4.8 | G-4.9–G-4.12 added; independent acceptance | §4.6 |
| 0.9E §7.6 tests | NT-30–NT-35 | NT-44–NT-53 added | §9 |
| 0.9E §8.3 P-DST | Boundary skip; "at most one hour" | Internal overlap; exact labels; true loss bound | §5.4–§5.7 |
| 0.9E §8.4/§8.5 parity | No tzdata versions/fingerprint; illustrative zones | TZ-1–TZ-10; NT-54–NT-60 | §5.8–§5.9 |
| 0.9E §10.4 item 4 | OD-16 open equivalence | Still open; explicitly non-blocking to Stage 5 | §6.5–§6.6 |
| 0.9E §14 C-2/C-3/C-4/C-9 | Purge/allowlist/gate controls | C-2–C-15 corrected/expanded | §8.4 |
| 0.9E §15 DST checklist | No internal overlap/label/tzdata rows | Replaced by DST-1–DST-13 | §8.5 |
| 0.9E §16 NT matrix | NT-01–NT-42 | NT-01–NT-60 | §9 |
| 0.9E §17 T-21/T-26/T-27/T-28 | Mixed targets/tests | Re-pointed; T-30–T-34 added | §10 |
| 0.9E §19 G-H | Four prerequisites **and** OD-16 | Four prerequisites only; OD-16 separate | §6.6, §8.7 |
| 0.9E §20.1 residual | "`OD-16`, G-H" | Stage 5 residual G-H; OD-16 governance | §13.1 |
| 0.9E §20.4 | "removes one hour" | Whole-window loss; true bound | §5.7 |
| 0.9E §21 E-5/E-6/E-8 | 0.9E sections | Add 0.9F §4/§5/§6 | §15 |
| 0.9D §5.7 total lock order | `users → sessions → tokens → context` | 0.9E §9 partial order remains authoritative | 0.9E §9; §8.2 |
| 0.9D §7.3 slot SQL | "mirrors exactly" | Conform to §5; parity oracle only | §5.1, §5.10 |
| 0.9D §7.5 step 5 | `coalesce(phone,email)` lock | 0.9E §6 union-of-identifiers locks; NT-43 | §7 |
| 0.9D §13.7 | Forbids new auth secrets | §4 adds legacy cleanup; no new write | §4.1–§4.2 |
| 0.9D §15.2 | `worker_claim_outbox`; `sending` | Claim double filter; `sending` not in current enum | §4.3, §8.4 |
| 0.9D §19.2 `OD-16` | "Defer to G2" | Stage 5 per O11; OD-16 separate | §6.6 |
| 0.9D §18 AF-04 | "deferred to G2" | "deferred to Stage 5 (O11); G2 equivalence OD-16" | §6.6 |
| 0.9D Appendix B T-21/T13 | OD-16 deferral | Stage 5 target; G2 separate | §6.6, §10 |
| 0.9C `OD-16` | `FORCE RLS` adoption | Unchanged subject; equivalence still open | §6.5 |
| `0_09` §5.11/§14.5 | O11; four prerequisites; G2 unchanged | Quoted verbatim; no addition | §6.1–§6.4 |
| Tracker §0/§28/§29 | 0.9E entry; OD-16/G2/Stage 5 | §30 appended; append-only | §16, tracker §30 |
| Stage 5 references | Any "G2" deferral | Stage 5; G2 `PARTIAL` | §6.6–§6.7 |
| Phase 1 references | `FORCE RLS` deferred | Phase 1 does not force RLS; no Phase 1 authorization | §6.3, §16 |

### 14.3 Historical documents preserved

- `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md`: unchanged; verdict `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`.
- `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md`: unchanged; verdict `DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`.
- `SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md`: unchanged; verdict `0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`.
- No historical statement is silently rewritten. A reader who follows the forward reference arrives here.

### 14.4 Tracker update

`docs/security/STAGE4_SECURITY_REMEDIATION.md` is updated append-only:

- header mentions §30;
- §0 status table gains one 0.9F row before the "other items" row;
- §30 is appended after §29;
- all prior sections and verdicts are preserved;
- no OD is renumbered or reused.

---

## 15. Evidence checklist for the next review

### 15.1 Artifacts the reviewer should open

| # | Artifact | What to check |
|---|---|---|
| E-1 | This document, §3 | Five findings and dispositions |
| E-2 | This document, §4 and Appendix C | Canonical classifier, lifecycle, proof counts, worker gate |
| E-3 | This document, §5 | Slot identity, label format, internal overlap, tzdata parity |
| E-4 | This document, §6 | O11 verbatim, four prerequisites, OD-16 separate, G2 `PARTIAL` |
| E-5 | This document, §7 | NT-43 scenario/assertions/limitations |
| E-6 | This document, §9–§11 | NT matrix, threat model, acceptance criteria |
| E-7 | This document, §12 | Verification recipes and gate order |
| E-8 | This document, §14 | Forward-reference map |
| E-9 | This document, §16 | Consistency results and status boundary |
| E-10 | `SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` | Historical text under correction |
| E-11 | `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | Original `OD-1`–`OD-9` and D-01–D-17 |
| E-12 | `SR02_PHASE0_SLICE_0_09.md` §5.11, §14.5 | O11 and the four prerequisites |
| E-13 | `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` | Detailed design not repeated here |
| E-14 | `STAGE4_SECURITY_REMEDIATION.md` §30 | Tracker entry for this correction |

### 15.2 Documentation checks the reviewer can run without a database

| Check | Pass condition |
|---|---|
| Five-finding coverage | §3 has exactly five rows, each with a correction section |
| Outbox predicate parity | §4 names one classifier; NT-52 is present; no contradictory delete/redact predicate in §4 |
| Sent-row preservation | §4.4.2 and NT-44/NT-45 say sent rows are redacted, never deleted |
| Unknown status/kind | §4.4.3 and NT-49/NT-51 say fail closed/quarantine |
| Proof counts | §4.5 has the partition identities and `N_TOKEN_SCAN=0` |
| Worker gate | §4.6 requires independent acceptance; NT-53 |
| DST label distinctness | §5.3/§5.5 show two different instants with different labels |
| Internal overlap | §5.4 DST-5/DST-6 and NT-56 |
| Loss statement | §5.7 withdraws "at most one hour"; no unsupported bound |
| tzdata parity | §5.8 has version sources, pinning, fingerprint, fail-closed `CF007`, controlled update |
| Golden tests | NT-54–NT-60 cover ordinary, gap, overlap, internal overlap, midnight, historical |
| O11 | §6.1 quotes exactly four prerequisites; no fifth |
| OD-16 | §6.5 keeps it separate and non-blocking to Stage 5 |
| G2 | §6.7 keeps `PARTIAL` |
| Patient test | NT-43 and §7 have same email/different phones/different keys/no patient/separate connections |
| Historical preservation | 0.9C/0.9D/0.9E hashes unchanged |
| Tracker append-only | §30 added; §29 and prior text intact |
| Final status | §16 uses exactly one mandated string |

### 15.3 Evidence that must **not** be accepted

- A claim that NT-14/NT-15/NT-25/NT-28/NT-40/NT-43 "pass by inspection".
- A catalog assertion without a `pg_*` transcript and `OD-5` authorization.
- A statement that "G2 = Stage 5" without an owner record.
- A statement that O11 has a fifth prerequisite.
- A statement that the outbox is safe because the design forbids new tokens; the code must stop writing them and the legacy rows must be counted/deleted/redacted/quarantined.
- A statement that slots are "identical" without the parity/fingerprint result files.
- A statement that a repeated `01:30` is distinguishable without the offset-bearing label.
- A statement that "at most one hour" is lost; the true whole-window loss must be reported.

---

## 16. Consistency results and final status boundary

### 16.1 Self-checks run (documentation only)

| # | Check | Result |
|---|---|---|
| 1 | All five findings have a dedicated correction section | Pass (documentation) |
| 2 | One canonical outbox classifier; explicit non-sent delete; sent redact; unknown quarantine | Pass (text) |
| 3 | Proof counts/partition/raw token scan specified | Pass (text) |
| 4 | Worker gate remains fail-closed and requires independent acceptance | Pass (text) |
| 5 | Slot identity includes UTC/zone/offset; label always includes offset | Pass (text) |
| 6 | Internal overlap produces two distinguishable labels | Pass (text) |
| 7 | "At most one hour" withdrawn; true whole-window loss stated | Pass (text) |
| 8 | tzdata pinning/fingerprint/fail-closed `CF007`/golden tests specified | Pass (text) |
| 9 | O11 has exactly four prerequisites; OD-16 is not a fifth | Pass (text) |
| 10 | G2 remains `PARTIAL`; Stage 5 separate | Pass (text) |
| 11 | NT-43 same-email/different-phone test specified with assertions | Pass (text) |
| 12 | NT-01–NT-60 all carry `SPECIFIED — NOT EXECUTED` | Pass (text) |
| 13 | 0.9C/0.9D/0.9E not edited | Pass (checked by git status/hash) |
| 14 | Tracker update append-only | Pass (checked by diff) |
| 15 | No code/SQL/migration/role/grant/policy/credential/env/deployment change | Pass (checked by git status) |
| 16 | Final status is exactly one mandated string | Pass |

These are **documentary** checks. They do not replace an independent review, a test run or a database verification.

### 16.2 Delivery boundary

- Files created: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md`.
- File modified: `docs/security/STAGE4_SECURITY_REMEDIATION.md` (append-only: header mention, §0 row, §30).
- No other file is created, modified or deleted by this correction.
- No commit, tag, push or merge is performed.
- No database is contacted; no migration, SQL, test, container, deployment or credential operation is performed.
- `git status` at delivery is expected to show the 0.9 series documents as untracked and the tracker as modified; the exact output is reported with the delivery message, not asserted here as a test result.

### 16.3 Final status

**`0.9F DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**

This status means only that the five findings have a written disposition, the outbox/DST/governance/patient text is internally consistent **on paper**, and the historical documents are preserved. It is not:

- independent approval;
- implementation readiness;
- a test result;
- G2 closure;
- Stage 5 authorization;
- Phase 1 authorization;
- production readiness;
- a claim that the outbox, worker, tzdata parity or patient dedup is safe today.

### 16.4 Recommended next gate

1. **Independent re-review** of this document against the 0.9E text, the 0.9C register, `0_09` §14.5 and the five findings.
2. If accepted, **owner decisions**: `OD-18`, `OD-7`, `OD-4`, `OD-1`, `OD-16` (separate equivalence), then the remaining open ODs.
3. **`OD-5` authorization** and the read-only baseline (G-D).
4. **G-J** tzdata manifest/fingerprint acceptance before any public slot exposure.
5. **G-K** outbox cleanup proof acceptance before G-F worker activation.
6. Only then, with separate authorization, the Phase 1 slices in 0.9D Appendix D, with G-A–G-K enforced.

No step is authorized by this document.

---

## Appendix A — 0.9E anchors superseded by this correction

0.9E is not edited. These are the exact anchors a later authorized consolidation should use. Section references are authoritative; line numbers may drift.

| 0.9E location | 0.9E text (short) | 0.9F correction |
|---|---|---|
| §7.3 Step 1 inventory | `kind IN (...) OR body ~* '(token=|reset-password|verify-email)'` | Replace with canonical classifier (§4.2/Appendix C) |
| §7.3 Step 3 delete | No status predicate; deletes sent rows; mentions `sending` | Explicit non-sent status list; never delete sent (§4.3–§4.4) |
| §7.3 Step 4 redact | Same predicate as delete; sent redaction after deletion | Redact `sent` only; exact marker; preserve audit (§4.4.2) |
| §7.3 Step 6 verify | "predicate must return zero"; single scan | Six counts + partition + raw token scan (§4.5) |
| §7.4 claim | Kind allowlist only | Add classifier/marker double filter (§8.4 C-9) |
| §7.5 G-4.1–G-4.8 | Activation gate | G-4.9–G-4.12 added (§4.6) |
| §7.6 NT-30–NT-35 | Outbox tests | NT-44–NT-53 added (§9) |
| §8.3 P-DST-1–P-DST-8 | Boundary skip; "at most one hour" | Internal overlap + true loss bound (§5.4–§5.7) |
| §8.4/§8.5 parity | Oracle + illustrative matrix | tzdata pin/fingerprint/`CF007` + NT-54–NT-60 (§5.8–§5.9) |
| §10.4 item 4 | OD-16 open | OD-16 separate/non-blocking to Stage 5 (§6.5) |
| §14 C-2/C-3/C-4/C-9 | Purge/allowlist/gate | C-2–C-15 (§8.4) |
| §15 DST checklist | DST-1–DST-10 | DST-1–DST-13 (§8.5) |
| §16 NT matrix | NT-01–NT-42 | NT-01–NT-60 (§9) |
| §17 T-21/T-26/T-27/T-28 | Mixed targets/tests | Re-pointed; T-30–T-34 (§10) |
| §19 G-H | Four prerequisites **and** OD-16 | Four prerequisites only (§6.6) |
| §20.1 residual | "`OD-16`, G-H" | Stage 5 G-H; OD-16 separate (§13.1) |
| §20.4 | "removes one hour" | Whole-window loss (§5.7) |
| §21 E-5/E-6/E-8 | 0.9E sections | Add 0.9F §4/§5/§6 (§15) |

## Appendix B — Review questions

| # | Question for the independent reviewer | Where to look |
|---|---|---|
| 1 | Can any sent auth row be deleted by the cleanup predicate? | §4.3–§4.4, NT-44, Appendix C |
| 2 | Are inventory, delete, redact, verify and claim using one classification? | §4.2, §4.7, NT-52 |
| 3 | Can an unknown status/kind or unexpected token URL escape? | §4.2.3, §4.4.3, NT-49–NT-51 |
| 4 | Is there measurable proof that no usable token remains? | §4.5, `N_TOKEN_SCAN=0` |
| 5 | Can a patient book the wrong occurrence of a repeated 01:30? | §5.2–§5.5, NT-56, NT-59 |
| 6 | Is the "at most one hour" claim gone, and is the true loss stated? | §5.7 |
| 7 | Is Python/PostgreSQL tzdata parity detected and controlled? | §5.8, NT-54–NT-60 |
| 8 | Does O11 still have exactly four prerequisites? | §6.1–§6.2 |
| 9 | Is OD-16 a fifth prerequisite? | §6.5–§6.6 |
| 10 | Does G2 remain separate and `PARTIAL`? | §6.7 |
| 11 | Does NT-43 prove the same-email/different-phone case without weakening it? | §7.3–§7.5 |
| 12 | Are 0.9C/0.9D/0.9E preserved and the tracker append-only? | §14, §16, tracker §30 |

## Appendix C — Outbox specification skeleton (specification only; not executable)

This appendix is a design skeleton. It is **not** SQL to run. Names are illustrative; the authorized implementation must place the function in a schema not writable by runtime/worker, use qualified names and a pinned `search_path`, and grant only what the worker gate requires.

```text
-- Constant
REDACTION_MARKER := '[redacted:auth-secret]'

-- Known statuses
KNOWN_NON_SENT := ('pending','sending','failed','retrying')
KNOWN_SENT     := ('sent')
KNOWN_STATUSES := KNOWN_NON_SENT || KNOWN_SENT

-- Known exact non-auth kinds (allowlist exceptions; captured from deployed data)
KNOWN_NON_AUTH_KINDS := (
  'appointment_confirmed','appointment_cancelled',
  'appointment_rescheduled','payment_receipt','appointment_reminder'
)

-- Auth-like kind regex (conceptual)
AUTH_KIND_RE := '(reset|verif|invit|magic|otp|one[-_]?time|token|auth|
                  password|login|sign[-_]?in|credential|mfa|2fa)'

-- Token-bearing content families (conceptual)
TOKEN_CONTENT_RE := '(?i)(
  [?&#](token|secret|code|key|sig|signature|otp|auth|password|credential|
          session|jwt|access[_-]?token|refresh[_-]?token|id[_-]?token|
          magic|invite|invitation|reset|verify|verification|one[_-]?time|
          mfa|2fa)=
 | /(reset-password|reset|verify-email|verify|verification|invite|
     invitation|magic|auth|login|signin|sign-in|otp|mfa|confirm)([/?#]|$)
 | bearer[[:space:]]+[A-Za-z0-9._~+/=-]{16,}
 | eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}
 | (token|secret|otp|code)[[:space:]]*[:=][[:space:]]*[A-Za-z0-9._~+/=-]{16,}
)'

classify_outbox_row(status, kind, subject, body, sent_at) ->
  IF status NOT IN KNOWN_STATUSES:
      RETURN 'QUARANTINE_UNKNOWN_STATUS'
  IF (subject = MARKER) XOR (body = MARKER):
      RETURN 'QUARANTINE_INVALID_MARKER'
  IF status IN KNOWN_NON_SENT AND (subject = MARKER OR body = MARKER):
      RETURN 'QUARANTINE_INVALID_MARKER'
  IF status = 'sent' AND sent_at IS NULL:
      RETURN 'QUARANTINE_UNCLASSIFIABLE'
  IF status IN KNOWN_NON_SENT AND sent_at IS NOT NULL:
      RETURN 'QUARANTINE_UNCLASSIFIABLE'
  IF status = 'sent' AND subject = MARKER AND body = MARKER:
      RETURN 'AUTH_REDACTED'
  IF lower(kind) IN KNOWN_NON_AUTH_KINDS
     AND subject !~ TOKEN_CONTENT_RE
     AND body    !~ TOKEN_CONTENT_RE:
      RETURN 'NOT_AUTH_SENSITIVE'
  IF lower(kind) ~ AUTH_KIND_RE:
      RETURN 'AUTH_LIVE'
  IF subject ~ TOKEN_CONTENT_RE OR body ~ TOKEN_CONTENT_RE:
      RETURN 'AUTH_LIVE'
  RETURN 'NOT_AUTH_SENSITIVE'
-- A function error or an unevaluable row must be caught by the caller and
-- reported as QUARANTINE_UNCLASSIFIABLE; it must never fall through to NOT_AUTH.

-- Inventory view
auth_sensitive_outbox_v :=
  SELECT o.*, classify_outbox_row(...) AS classification
    FROM public.notification_outbox o

-- Inventory (read-only)
SELECT classification, status, kind, count(*)
  FROM auth_sensitive_outbox_v
 GROUP BY 1,2,3 ORDER BY 1,2,3;

-- Sent redaction
UPDATE public.notification_outbox o
   SET subject = REDACTION_MARKER,
       body    = REDACTION_MARKER,
       last_error = NULL
 WHERE o.status = 'sent'
   AND classify_outbox_row(o.status,o.kind,o.subject,o.body,o.sent_at) = 'AUTH_LIVE';

-- Non-sent deletion (explicit statuses; never sent)
DELETE FROM public.notification_outbox o
 WHERE o.status IN ('pending','sending','failed','retrying')
   AND classify_outbox_row(o.status,o.kind,o.subject,o.body,o.sent_at) = 'AUTH_LIVE';

-- Verification
SELECT
  count(*) FILTER (WHERE classification = 'AUTH_LIVE') AS n_remain_live,
  count(*) FILTER (WHERE classification = 'AUTH_REDACTED') AS n_remain_redacted,
  count(*) FILTER (WHERE classification LIKE 'QUARANTINE%') AS n_remain_quarantine,
  count(*) FILTER (WHERE classification = 'QUARANTINE_UNCLASSIFIABLE') AS n_unclassifiable
FROM auth_sensitive_outbox_v;

-- Independent raw scan (exclude exact marker rows)
SELECT count(*) AS n_token_scan
  FROM public.notification_outbox
 WHERE NOT (subject = REDACTION_MARKER AND body = REDACTION_MARKER)
   AND (subject ~ TOKEN_CONTENT_RE OR body ~ TOKEN_CONTENT_RE);
```

The implementation must freeze one regex, one status set, one marker and one known-non-auth list. Any divergence is a defect. The exact allowlist is captured from deployed data after `OD-5`; the skeleton's list is a minimum, not a claim about production.

**End of document.**






