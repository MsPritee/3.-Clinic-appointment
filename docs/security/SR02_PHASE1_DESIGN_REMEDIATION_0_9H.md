# SR-02 Phase 1 — Outbox Detection, Cleanup Proof and Status-Enum Correction 0.9H

**Date:** 2026-11-12
**Document class:** Design/documentation correction only; input to independent re-review. No implementation.
**Status:** Documentation only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, deployment, commit, push or merge was performed or changed. No database was contacted. No SQL, Alembic, pytest or any other database-touching command was executed. No container was started. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**. O10 and O12 remain `PENDING` and G2-only. Worker activation remains **disabled**.
**Artifact under correction:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md`. 0.9G is **not** edited or rewritten. This document states each correction and anchors it to the exact 0.9G text it supersedes. Where 0.9G and this document differ on the topics in §3, this document governs; 0.9G governs everywhere else.
**Historical verdicts preserved:** 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D remains `DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9E remains `0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9F remains `0.9F DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9G remains `0.9G DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`. None is rewritten, upgraded or downgraded here.
**Review outcome addressed:** the Phase 0.9H authorization prompt records three findings from the independent review of 0.9G (F4 incomplete percent-encoded token detection; F5 mathematically inconsistent sent-row before/after count identity; F6 cleanup naming future statuses that the current source enum does not define). No separate 0.9G review artifact exists in the working tree at correction time. This document does not invent review evidence and does not claim that any reviewer has re-reviewed it.
**Final status:** **`0.9H DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`** (see §13.3). This is a documentation-review status only. It is not independent approval, implementation readiness, a test result, G2 closure, Stage 5 authorization, Phase 1 authorization or production readiness.

## Status vocabulary

| Tag | Meaning in this document |
|---|---|
| **VERIFIED IN SOURCE** | Read directly from the working tree at correction time. |
| **VERIFIED IN 0.9G** (or 0.9C/0.9D/0.9E/0.9F) | Read directly from the named prior artifact. |
| **VERIFIED IN MIGRATION SOURCE** | Read from the Alembic revision file; it is source evidence about intended DDL, **not** live-catalog evidence. |
| **PROPOSED** | A design mechanism specified by this correction; not implemented and not approved. |
| **DOCUMENTED** | A rule or acceptance criterion is written here; it is not evidence that a mechanism exists. |
| **DOCUMENTARY CHECK PASSED** | A text-level check of this document or of the preservation of another document passed. It is not a test, not a database check and not an implementation check. |
| **SPECIFIED — NOT EXECUTED** | A test or check is fully specified (principal, state, operation, expected result, evidence) but has not been run. This is the **only** status any test may carry in this document. |
| **BLOCKED** | Cannot be assessed or executed without an owner authorization or external evidence (currently `OD-5`). |
| **NEEDS OWNER DECISION** | A product, governance or operations choice that this document may not make. |
| **NOT VERIFIED** | A fact that could not be established from the inspected tree and documents, and is not covered by a specific authorization blocker. |

No row in this document is marked "passed", "green", "runtime-verified" or "verified at runtime". For tests and checks, the only permitted status values are `DOCUMENTED`, `DOCUMENTARY CHECK PASSED`, `SPECIFIED — NOT EXECUTED`, `BLOCKED` and `NOT VERIFIED`. The other tags are evidence or disposition classes; they never substitute for a test result. The words "proof" and "prove" refer to a documented argument or a specified evidence set, never to an executed test.

---

## 0. Executive summary

The independent review of 0.9G identified three remaining defects in outbox detection, cleanup proof and status handling. 0.9H corrects them **in text** and preserves every valid 0.9G decision:

| # | Finding | Correction | Sections |
|---|---|---|---|
| **F4** | 0.9G claims encoded URL/parameter/path support, but `TOKEN_CONTENT_RE_V1` matches only literal delimiters, literal parameter names and literal paths. A token hidden as `%3Ftoken%3D` or `%2Freset-password` escapes classification and the raw scan. | One canonical bounded-decoding pipeline, `DETECT_TOKEN_CONTENT_V1(text)`, wraps the unchanged literal regex. It scans the original value, then at most two strict percent-decoding passes, accepts mixed-case escapes, and returns `TOKEN_PRESENT`, `TOKEN_ABSENT` or `UNSAFE_TO_DECODE`. Malformed escapes, invalid UTF-8 and residual escapes after the depth bound fail closed to `QUARANTINE_UNCLASSIFIABLE`. The decoded copy is never stored. All consumers call the same detector. | §4, §7, §8.1–§8.5, §9 NT-91–NT-104, §10, Appendix C |
| **F5** | 0.9G asserts `N_SENT_AUTH_AFTER = N_SENT_AUTH_BEFORE`, but before counts only sent `AUTH_LIVE` rows while after counts all sent `AUTH_REDACTED` rows. Pre-existing redacted rows make the identity false even when cleanup is correct. | Disjoint cohorts and a valid identity: `N_SENT_AUTH_REDACTED_AFTER = N_SENT_AUTH_REDACTED_BEFORE + N_SENT_AUTH_LIVE_BEFORE`, `N_SENT_AUTH_LIVE_AFTER = 0`, with `N_SENT_TOTAL_AFTER = N_SENT_TOTAL_BEFORE`. Stable row-ID set algebra, a single maintenance transaction, a table write-lock and independent post-commit verification are specified. The old single before/after count is retired. | §5, §7, §8.6, §9 NT-105–NT-114, §10, Appendix C |
| **F6** | 0.9G's cleanup predicate uses `pending|sending|failed|retrying`, but the current source enum and initial migration define only `pending|sent|failed`. `sending` and `retrying` are future proposals, not current states. | Two contracts. Contract A: current executable status set is exactly `pending|sent|failed`; non-sent cleanup is exactly `pending|failed`; `sent` follows redaction; every other persisted value is `QUARANTINE_UNKNOWN_STATUS`. Contract B: `sending`/`retrying` are documented only as future, with a full authorization checklist before they may appear in any predicate. | §6, §7, §8.7, §9 NT-115–NT-120, §10, Appendix C |

**What did not change.** 0.9G's single classifier, exact-eligibility worker gate, one `AUTH_KIND_RE_V1`, exact non-auth allowlist, `last_error` inclusion, sent-row redaction (never deletion), quarantine, allowlist, G-4.1–G-4.18, G-J/G-K, DST work, O11 reconciliation, historical verdicts and the owner-decision register are preserved. No OD is renumbered, reused or created.

**What this document is not.** It is not implementation, not a cleanup, not a test run and not evidence that any row was decoded, deleted, redacted or quarantined. Actual deployed status values, column type, constraints, row counts and content are `BLOCKED` (`OD-5`). Worker activation remains `BLOCKED`.

### 0.1 Deliverable map

| Required deliverable | Where |
|---|---|
| Repository inspection and Git state | §2 |
| Three-finding correction matrix | §3 |
| F4 canonical encoded-token detection pipeline | §4 |
| F5 disjoint cohorts, identities, transaction and fixtures | §5 |
| F6 current versus future status contracts | §6 |
| Change matrix against 0.9G | §7 |
| Consolidated controls, claim, threats, acceptance and gates | §8 |
| Updated test matrix (NT-91–NT-120) | §9 |
| Verification plan v3 (transaction, lock, row IDs) | §10 |
| Residuals, unresolved items and evidence limits | §11 |
| Cross-document forward-reference map | §12 |
| Consistency results and final status | §13 |
| 0.9G anchors superseded | Appendix A |
| Review questions | Appendix B |
| Outbox skeleton v3 (non-executable) | Appendix C |

---

## 1. Scope, authority and method

### 1.1 Objective

Correct the three remaining 0.9G defects in documentation so that a further independent review can decide whether encoded-token detection, cleanup proof and status handling are now internally consistent and fail closed. "Correct" means: verify each finding against 0.9G and source; state one normative rule; state every affected contract; state what remains open; preserve every prior verdict and owner decision.

### 1.2 Non-negotiable constraints

1. **Documentation only.** No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, deployment or production configuration change.
2. **No execution.** No database connection, migration run, catalog query, test run, credential use, container start or deployment. No commit, tag, push or merge.
3. **No reinterpretation.** O1–O9, O11, `D-Q2` and `D-Q5` are quoted or cited, never widened, narrowed or reassigned. No owner approval is invented.
4. **No silent dismissal.** Every finding gets a normative rule or an explicit `NEEDS OWNER DECISION` / `BLOCKED` / `NOT VERIFIED` record.
5. **No false evidence.** No test is "passed". No catalog fact is asserted. Every live database-dependent claim is `BLOCKED` (`OD-5`).
6. **No historical rewrite.** 0.9C, 0.9D, 0.9E, 0.9F and 0.9G are not edited. Superseded statements are re-pointed here and in tracker §32.
7. **One definition.** The literal regex stays single-sourced in 0.9G §6.2; this document adds exactly one detection pipeline around it and one authoritative status-set contract.
8. **No status inflation.** The final status is a documentation-review status only.

### 1.3 Method

1. Inspect Git branch, HEAD, working-tree status and the security-document set.
2. Read 0.9C, 0.9D, 0.9E, 0.9F, 0.9G, the master tracker, `0_09`, the outbox model, enum, type helper, initial migration and worker source.
3. Locate each finding's exact text in 0.9G and the exact source behavior.
4. Write one normative rule per finding so it is implementable and testable without changing a recorded decision.
5. Verify the persisted column type from migration source only; never infer it from the Python enum.
6. Search the security-document set for affected references and build the forward-reference map in §12.
7. Run documentation consistency checks only (§13.1). No test, SQL, database or deployment command is run.

### 1.4 What this document does not do

- It does not edit 0.9C, 0.9D, 0.9E, 0.9F or 0.9G as historical artifacts.
- It does not authorize implementation, `OD-5` baseline capture, a cleanup, a migration, a credential change or a deployment.
- It does not activate the worker or change `process_outbox`.
- It does not close G2 or move any gate.
- It does not claim that any token was decoded, removed or redacted, or that any count was measured.

---

## 2. Source and revision basis (inspection report)

### 2.1 Pre-edit Git state

`VERIFIED IN SOURCE` at correction time:

| Item | Observed value |
|---|---|
| Branch | `main` |
| HEAD | `6bb269f89923868b0564595c143c7f6b0c731d8d` (`6bb269f first commit`) |
| Tracked modification | `docs/security/STAGE4_SECURITY_REMEDIATION.md` (`M`) |
| Untracked security documents | `0_08B`, `0_08C`, `0_09`, `0_09A_OWNER_GUIDE`, `0.9B`, `0.9C`, `0.9D`, `0.9E`, `0.9F`, `0.9G`, `SR02_PHASE1_PREIMPLEMENTATION_GATE.md` |
| 0.9G | 86,992 bytes, 1,181 lines, 16 sections + 3 appendices; SHA-256 `2A05708224D1EA01810B770A8DAFD40B71A8B275E03CB588382E02F359A1EE88` |
| 0.9H before this correction | Absent |
| Tracker | 145,674 bytes; latest section §31 (0.9G); §§1–§31 present; no trailing newline |
| 0.9G independent-review artifact | Absent |

No discrepancy exists between this state and the state the correction task described before drafting. The discrepancies that matter are internal to 0.9G and are recorded in §2.4.

### 2.2 Artifacts and source read

| Artifact | Role |
|---|---|
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` | Artifact under correction; §§5.4, 6.2, 6.4–6.7, 8.1, 8.3, 9, 10, 11, 13 and Appendix C are the supersession targets |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` | Earlier layer; §4.2.1, §4.3, §4.5, NT-46, AC-OB-3 and Appendix C carry the same defects |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` | Outbox purge origin; §7.3 step 3 names `sending` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` | §15.2 proposes `sending` and `worker_claim_outbox` |
| `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | `OD-1`–`OD-9` register and verdict |
| `SR02_PHASE0_SLICE_0_09.md` | Authoritative O1–O12, O11 and its four prerequisites |
| `STAGE4_SECURITY_REMEDIATION.md` | Master tracker; §0 and §§29–§31 |
| `backend/app/models/enums.py` | `OutboxStatus` at lines 84–87: exactly `pending`, `sent`, `failed` |
| `backend/app/models/platform.py` | `NotificationOutbox` at lines 47–70; `status` lines 64–66; `last_error` line 68; `sent_at` line 70 |
| `backend/app/db/types.py` | `enum_column` lines 9–17: `SAEnum(..., native_enum=False, length=40, create_constraint=True, validate_strings=True)` |
| `backend/alembic/versions/a39c3680c0c7_initial_schema.py` | `notification_outbox` lines 403–452; `status` column lines 417–425 |
| `backend/alembic/versions/*` | No later revision alters the outbox status column, type, or check constraint |
| `backend/app/services/notifications.py` | `process_outbox` lines 232–262; selects `pending`, sets `failed` after five attempts, `sent` on success |

### 2.3 Source facts confirmed

`VERIFIED IN SOURCE` / `VERIFIED IN MIGRATION SOURCE`:

- `OutboxStatus` has exactly three members: `pending`, `sent`, `failed`. It has no `sending`, `retrying`, `expired`, `paused` or other value.
- The ORM declares `status` through `enum_column(OutboxStatus, "outbox_status")`, which is a **non-native** SQLAlchemy `Enum` with `length=40` and `create_constraint=True`. It is not a PostgreSQL `CREATE TYPE ... AS ENUM`.
- The initial migration creates `notification_outbox.status` as `sa.Enum('pending','sent','failed', name='outbox_status', native_enum=False, create_constraint=True, length=40)`. In PostgreSQL this is a character type of length 40 constrained to the three values, not a native enum type.
- No subsequent migration in the inspected revision history alters the outbox status column, its type, or its check constraint.
- `notification_outbox.status` is `NOT NULL`. `last_error` is `Text NULL`, written as `str(exc)[:1000]`. `body` and `subject` are `NOT NULL`. `kind` is `String(60)` with no constraint. `sent_at` is nullable.
- `process_outbox` selects only `status='pending'` and `scheduled_at <= now()`, with no `kind` filter and no classifier. It sets `failed` at five attempts, otherwise reschedules; on success it sets `sent` and `sent_at`.
- Live deployed column type, check constraint text, enum labels and row values are **not** verified by source inspection. They are `BLOCKED — OD-5`. A Python enum is not evidence about the deployed database.

### 2.4 Discrepancies and defects found in this inspection

| # | 0.9G location | Observed inconsistency | Finding |
|---|---|---|---|
| **D-H-1** | §6.2 requirement 2 and the literal regex; NT-86 | The regex accepts literal `?token=`, literal `/reset-password`, bearer and JWT forms. It has no `%HH` alternatives. `%3Ftoken%3D...`, `%2Freset-password%3F...` and fully encoded parameter names do not match. §6.2 nevertheless claims encoded parameter names and paths are covered. | **F4.** Encoded tokens escape the classifier and the raw scan. |
| **D-H-1b** | §6.7 raw scan | The scan compares `subject`, `body` and `last_error` directly with `~ TOKEN_CONTENT_RE_V1`. Even a corrected regex would be used inconsistently if the classifier gained decoding and the scan did not. | **F4.** Classifier, cleanup and verification need one shared detector. |
| **D-H-2** | §6.6 and §6.7 | `N_SENT_AUTH_BEFORE` is sent `AUTH_LIVE`; `N_SENT_AUTH_AFTER` is sent `AUTH_REDACTED`; the text asserts equality. With `R` pre-existing redacted rows and `L` live rows, after cleanup `N_SENT_AUTH_REDACTED_AFTER = R + L`, while `N_SENT_AUTH_BEFORE = L`. Equality holds only when `R = 0`. | **F5.** The identity is false for any non-empty pre-existing redacted population. |
| **D-H-2b** | §11.1 recipe and Appendix C | The recipe captures `N0_REDACTED` but never uses it to correct the sent-row identity; there is no row-ID cohort, transaction boundary, locking rule or concurrency treatment. | **F5.** Aggregate counts alone cannot prove which rows moved. |
| **D-H-3** | §5.4 step 1, §6.4, §6.5, §11.1 step 5, Appendix C | `sending` and `retrying` appear in `KNOWN_STATUSES_V1`, in lifecycle rows and in the executable delete predicate, although the current enum and migration define only `pending`, `sent`, `failed`. | **F6.** The cleanup contract names states the source cannot persist. |
| **D-H-3b** | §12.1 residual row | 0.9G notes `sending`/`retrying` are not in the current enum but still leaves them in the executable predicate and known-status set. | **F6.** A note is not a contract separation. |
| **D-H-4** | §6.6 | `N_SENT_AUTH_AFTER` is described as "auth-sensitive after cleanup" and also as `AUTH_REDACTED`; the two phrases imply different populations. | Subsidiary to F5; resolved by disjoint cohorts in §5. |
| **D-H-5** | Appendix C verification | The scan and counts still use the single before/after sent pair and direct regex matches; `N_TOKEN_SCAN_LAST_ERROR` exists but there is no unsafe-decode count. | Subsidiary to F4/F5; corrected in §8 and Appendix C. |

### 2.5 Finding-to-source mapping

| Finding | Confirmed against |
|---|---|
| F4 | 0.9G §6.2 regex and requirement 2, §6.7 scan, NT-86, Appendix C; source `last_error`/`body` free text; no decoder anywhere in source |
| F5 | 0.9G §6.6, §6.7 table and partition identities, §11.1 recipe, Appendix C; 0.9F §4.5 `N_SENT_AUTH_*` |
| F6 | 0.9G §5.4 step 1, §6.4, §6.5, §11.1 step 5, Appendix C; `enums.py:84-87`; `platform.py:64-66`; `types.py:9-17`; `a39c3680c0c7_initial_schema.py:417-425`; absence of a later altering migration |

### 2.6 Persisted-type determination

| Question | Answer | Evidence class |
|---|---|---|
| Is the outbox status a PostgreSQL native enum? | Source and migration indicate **no**: `native_enum=False`, `VARCHAR(40)` plus a CHECK constraint. | `VERIFIED IN SOURCE` / `VERIFIED IN MIGRATION SOURCE` |
| Is the column text? | It is a character type (`VARCHAR(40)`), not unbounded `text`, with a three-value check in the initial migration. | `VERIFIED IN MIGRATION SOURCE` |
| Does the deployed database match the migration? | **Unknown.** No catalog was read and no database was contacted. | `BLOCKED — OD-5` |
| Could a Python enum change alter the deployed constraint? | **No.** An ORM enum change is not a migration and does not change a deployed CHECK constraint. | `VERIFIED IN SOURCE` |
| Are `sending`/`retrying` currently persistable under the migration? | The initial migration's check constraint admits only `pending`, `sent`, `failed`; whether the deployed constraint matches is `BLOCKED — OD-5`. | `VERIFIED IN MIGRATION SOURCE` + `BLOCKED` |

### 2.7 Evidence classes

| Class | Scope |
|---|---|
| `VERIFIED IN SOURCE` / prior artifacts | §2.1–§2.6 |
| `SPECIFIED — NOT EXECUTED` | NT-91–NT-120 and every test referenced in §4–§6 |
| `BLOCKED` | Every live catalog/ACL/policy/constraint assertion; deployed status values; deployed `last_error` contents; cleanup execution |
| `NOT VERIFIED` | Actual deployed column type/check constraint; classifier decoder behavior in the target PostgreSQL version; whether any provider error has ever echoed an encoded token |
| `NEEDS OWNER DECISION` | `OD-1`, `OD-4`, `OD-5`, `OD-7`–`OD-18` as recorded; no new OD |

---

## 3. The three findings and their disposition

### 3.1 Disposition vocabulary

| Disposition | Meaning |
|---|---|
| **CORRECTED** | The defect is removed by a normative rule in this document, with no change to a recorded owner decision. |
| **CORRECTED — EVIDENCE REMAINS BLOCKED** | The rule is complete in text, but confirming evidence requires `OD-5` or an implementation that does not exist. |
| **UNRESOLVED — OWNER DECISION** | A choice this document may not make; worker stays blocked. |
| **DOCUMENTARY** | A consistency/forward-reference change. |

### 3.2 Correction matrix

| ID | Finding | 0.9G evidence | Exact correction | Where | Disposition | Remaining limitation |
|---|---|---|---|---|---|---|
| **F4** | Literal-only detection cannot see percent-encoded delimiters, parameter names, paths or mixed-case/double-encoded forms, although 0.9G claims those forms are covered | §6.2 regex and requirement 2; §6.7 direct `~` scan; NT-86; Appendix C | One canonical pipeline `DETECT_TOKEN_CONTENT_V1(text)` with a bounded two-pass strict percent decoder around the unchanged `TOKEN_CONTENT_RE_V1`; returns `TOKEN_PRESENT`, `TOKEN_ABSENT` or `UNSAFE_TO_DECODE`; malformed escapes, invalid UTF-8, NUL and residual escapes after the depth bound fail closed; decoded copies are never stored; all consumers call the detector. New gates G-4.19–G-4.20; NT-91–NT-104. | §4, §7, §8.1–§8.5, §9, §10, Appendix C | **CORRECTED — EVIDENCE REMAINS BLOCKED** | Deployed contents are `BLOCKED` (`OD-5`); non-percent encodings, triple-or-deeper forms that still decode to text, truncation and provider-side transformation are outside the guarantee. No decoder exists or was run. |
| **F5** | Before counts only sent `AUTH_LIVE`; after counts all sent `AUTH_REDACTED`; pre-existing redacted rows break the asserted equality | §6.6, §6.7 table and identities, §11.1, Appendix C | Four disjoint cohorts; `N_SENT_AUTH_REDACTED_AFTER = N_SENT_AUTH_REDACTED_BEFORE + N_SENT_AUTH_LIVE_BEFORE`, `N_SENT_AUTH_LIVE_AFTER = 0`, `N_SENT_TOTAL_AFTER = N_SENT_TOTAL_BEFORE`; row-ID set algebra; one maintenance transaction with a table write-lock; independent post-commit verification; ten fixtures. New gate G-4.22; NT-105–NT-114. | §5, §7, §8.6, §9, §10, Appendix C | **CORRECTED** | No count was measured; live populations are `BLOCKED` (`OD-5`); the identity assumes no sent row is inserted or deleted in the maintenance window, which the lock and quiesce enforce. |
| **F6** | Executable cleanup includes `sending`/`retrying`, which the current source enum and initial migration do not define | §5.4 step 1; §6.4; §6.5; §11.1 step 5; Appendix C; §12.1 note | Contract A fixes the current set to `pending|sent|failed` and the non-sent cleanup set to `pending|failed`; `sent` redacts; every other persisted value, including `sending`/`retrying`, is `QUARANTINE_UNKNOWN_STATUS`. Contract B records `sending`/`retrying` as future-only with a nine-item authorization checklist and forbids them in current predicates. New gate G-4.21; NT-115–NT-120. | §6, §7, §8.7, §9, §10, Appendix C | **CORRECTED** | The deployed column type/constraint is `BLOCKED` (`OD-5`); this document verifies only source and migration intent, not the live catalog. |

### 3.3 What 0.9G got right and 0.9H preserves

- One canonical classifier and one inventory view; five consumers call the same function.
- Exact `NOT_AUTH_SENSITIVE` worker eligibility; all negative, NULL and error outcomes ineligible.
- One authoritative `AUTH_KIND_RE_V1`; exact content-checked `KNOWN_NON_AUTH_KINDS_V1`.
- `last_error` in the signature, lifecycle, redaction and verification.
- Non-sent deletion by explicit status; sent rows never deleted; fixed marker; audit metadata preserved.
- Quarantine for unknown status, invalid marker and unclassifiable rows.
- Proof-count partition with an independent raw scan; pinned default-deny allowlist.
- G-4.1–G-4.18, G-J, G-K; NT-43–NT-90; O11's four prerequisites; G2 `PARTIAL`; O10/O12 `PENDING`.
- No new owner decision and no OD renumbering.

### 3.4 What 0.9H does not attempt

- It does not implement or run the decoder, classifier, cleanup, claim or migration.
- It does not decide whether encoded content should be decoded at ingest (`OD-4`/product decision) or whether tokens should be rotated (`OD-13`).
- It does not assert that any deployed status outside the three-value enum exists, or that the deployed constraint matches the migration.
- It does not expand the architecture, reopen 0.9C–0.9G decisions or add a new owner decision.

---

## 4. F4 — one canonical encoded-token detection pipeline

### 4.1 What 0.9G said, and why it is incomplete

`VERIFIED IN 0.9G`:

- §6.2 defines `TOKEN_CONTENT_RE_V1` with literal `[?&#](token|...)=`, literal `/(reset-password|...)([/?#]|$)`, bearer, JWT and assignment families.
- §6.2 requirement 2 claims it covers "query parameters, fragments, encoded parameter names ... reset/verification/invitation/magic-link paths".
- §6.7 applies the regex directly with `~` to `subject`, `body` and `last_error`.
- NT-86 asserts that an "encoded reset URL (`%3Ftoken%3D`, percent-encoded path)" is `AUTH_LIVE`.

The regex contains no percent-escape alternative. A provider error containing `https%3A%2F%2Fapp.example%2Freset-password%3Ftoken%3Dabc...` or `%74%6F%6B%65%6E%3Dabc...` does not match any family. The row can be `NOT_AUTH_SENSITIVE` and the raw scan reports zero. This is F4.

### 4.2 Strategy selection

**Selected: Option A — bounded canonical decoding**, wrapped by one detector.

Why Option A:

1. Percent-encoding is a reversible byte transform over the same ASCII trigger set. Decoding a bounded number of times lets the existing single regex recognize every encoded spelling without maintaining a combinatorial list of encoded literals.
2. Option B (explicit encoded alternatives) would need alternatives for every encoded delimiter, every encoded character of every parameter name and every encoded path segment, plus mixed-case hex variants and double encoding. That list is large, easy to leave incomplete and impossible to prove exhaustive in review; it is the same literal-only weakness one level deeper.
3. Option A gives one deterministic place to define malformed-input, recursion and UTF-8 policy, and one place for tests to target.
4. Option A keeps `TOKEN_CONTENT_RE_V1` unchanged and single-sourced in 0.9G §6.2. The regex remains the literal matcher; the new pipeline is the only canonical **detector**.

Option B is rejected as the primary strategy. It may be used inside an implementation only as an optimization that is proven byte-for-byte equivalent to Option A by NT-104; it may not become a second semantic definition.

### 4.3 Canonical detector contract

Define exactly one detector:

```text
app_private.detect_token_content_v1(p_field text)
RETURNS text
-- returns exactly one of: 'TOKEN_PRESENT', 'TOKEN_ABSENT', 'UNSAFE_TO_DECODE'
```

Normative algorithm:

```text
detect(field):
  if field is null: return TOKEN_ABSENT
  if literal_match(field, TOKEN_CONTENT_RE_V1): return TOKEN_PRESENT
  if field does not contain at least one well-formed %HH: return TOKEN_ABSENT
  candidate := field
  for depth in 1..2:
      result := percent_decode_strict(candidate)
      if result.status = MALFORMED_ESCAPE: return UNSAFE_TO_DECODE
      if result.status = INVALID_UTF8:     return UNSAFE_TO_DECODE
      if result.status = NUL_BYTE:         return UNSAFE_TO_DECODE
      candidate := result.text
      if literal_match(candidate, TOKEN_CONTENT_RE_V1): return TOKEN_PRESENT
      if candidate contains no well-formed %HH: return TOKEN_ABSENT
  return UNSAFE_TO_DECODE   -- residual escape after the approved depth
```

Rules:

1. **Literal scan first.** The original stored value is matched before any decode. A literal token is detected even if the value also contains malformed escapes.
2. **Encoding trigger.** Decoding is attempted only when the field contains at least one `%HH` where `H` is `[0-9A-Fa-f]`. A field with no well-formed escape (for example `50% off`) is scanned literally and is not treated as malformed.
3. **Strict decode.** Once triggered, every `%` in the field must be followed by exactly two hexadecimal digits. A `%` followed by fewer than two characters or a non-hex character is `MALFORMED_ESCAPE`. `%00` is `NUL_BYTE` because PostgreSQL text cannot retain NUL. Mixed-case hex is accepted; `%3f` and `%3F` are equivalent.
4. **UTF-8 validation.** Decoded bytes are interpreted as strict UTF-8. Invalid sequences are `INVALID_UTF8`; no replacement character, no Latin-1 fallback and no lossy normalization is permitted. No Unicode case folding or normalization is applied; the literal regex remains the semantic matcher.
5. **Depth.** At most **two** decode passes. Depth 1 covers single encoding; depth 2 covers double encoding (`%253F` → `%3F` → `?`). Never iterate to a fixed point, never recurse on the output and never decode a third time.
6. **Residual escape.** If the depth-2 result still contains a well-formed `%HH`, the field is `UNSAFE_TO_DECODE`. This is how triple-or-deeper encoding fails closed instead of being silently accepted as safe.
7. **No mutation.** The decoder is read-only. It returns candidates in memory; the stored field is never replaced, normalized or partially decoded. Redaction and deletion operate on the original row and use the fixed marker, never on decoded text.
8. **Bounded work.** Decoding shrinks the input (`%HH` is three characters to one byte) and is capped at two passes, so there is no expansion or recursion bomb. Input length is already bounded by the field definition (`subject` 200; `last_error` is application-truncated to 1,000; `body` is engine-limited text). No additional length cap is introduced that could fail open.
9. **Error path.** Any internal error returns `UNSAFE_TO_DECODE`, never `TOKEN_ABSENT`. A detector error must not make a row deliverable.

### 4.4 Classification integration

`detect_token_content_v1` is the only token-content predicate. The classifier evaluates it once per content field and reuses the three results for all branches.

`CLASSIFY_V3(p_status,p_kind,p_subject,p_body,p_last_error,p_sent_at)` follows §8.2. The detector result is consumed as follows:

| Detector result for a field | Semantics |
|---|---|
| `TOKEN_PRESENT` | The field contains a literal or decodable token-bearing form. |
| `TOKEN_ABSENT` | No literal match and no encoding evidence, **or** all approved decode passes completed with no match and no residual escape. |
| `UNSAFE_TO_DECODE` | Encoding evidence exists but safety cannot be established: malformed escape, invalid UTF-8, NUL or residual escape after depth 2. |

`UNSAFE_TO_DECODE` on any field is never treated as safe. It resolves to `QUARANTINE_UNCLASSIFIABLE` unless an earlier precedence step already produced `AUTH_LIVE` or a status/marker quarantine.

### 4.5 Required coverage

| # | Required form | Covered by | Expected detector result |
|---|---|---|---|
| 1 | Literal query parameter (`?token=`, `&code=`) | Direct regex | `TOKEN_PRESENT` |
| 2 | Encoded query delimiters (`%3F`, `%26`, `%23`) | Depth-1 decode then regex | `TOKEN_PRESENT` |
| 3 | Encoded parameter names (`%74%6F%6B%65%6E%3D`) | Depth-1 decode then regex | `TOKEN_PRESENT` |
| 4 | Encoded reset/verification/invitation path (`%2Freset-password%3F`) | Depth-1 decode then regex | `TOKEN_PRESENT` |
| 5 | Mixed-case escapes (`%3f`, `%2F`, `%6a`) | Decoder accepts `[0-9A-Fa-f]` | `TOKEN_PRESENT` |
| 6 | Double encoding (`%253Ftoken%253D`) | Two-pass decode | `TOKEN_PRESENT` |
| 7 | Bearer token (`Bearer%20<token>` after decode, or literal) | Decode then bearer family | `TOKEN_PRESENT` |
| 8 | JWT shape after decode or literal | Decode then JWT family | `TOKEN_PRESENT` |
| 9 | URL fragment (`#token=`, `%23token%3D`) | Literal or decode then regex | `TOKEN_PRESENT` |
| 10 | Malformed encoded input (`%3Ftoken%3G`, `%A`, `%`) with encoding evidence | Strict decoder | `UNSAFE_TO_DECODE` → quarantine |
| 11 | Invalid UTF-8 (`%FF%FE`) | Strict UTF-8 validation | `UNSAFE_TO_DECODE` → quarantine |
| 12 | Triple encoding (`%25253F`) | Depth-2 residual escape | `UNSAFE_TO_DECODE` → quarantine |
| 13 | Ordinary percent text (`50% off`, `100%25`) | No `%HH` trigger, or clean decode | `TOKEN_ABSENT` → non-token path |

### 4.6 Shared detection semantics

The following **must** call `detect_token_content_v1` and must not apply `TOKEN_CONTENT_RE_V1` directly to a stored field:

1. `classify_outbox_row` / `CLASSIFY_V3` — all three content fields.
2. Cleanup inventory view — classification is computed by the classifier, which uses the detector.
3. Delete and redact decisions — via the classifier, never via an inline regex.
4. Post-cleanup raw verification — three-field scan plus the `UNSAFE` count.
5. Worker claim — via the classifier; the claim does not run its own content test.
6. NT-86 and NT-91–NT-104 — all use the detector semantics.

A direct `subject ~ TOKEN_CONTENT_RE_V1`, `body ~ ...` or `last_error ~ ...` in an executable cleanup, claim or verification predicate is a defect (NT-104).

### 4.7 Coverage limits (explicit)

Covered: percent-encoded ASCII in the trigger set, single and double encoding, mixed hex case, encoded delimiters, encoded parameter names, encoded paths, encoded bearer/JWT text, malformed-input quarantine and residual-escape quarantine.

**Not covered and not claimed:** non-percent encodings (HTML entities, base64, base64url, JSON `\u` escapes, multipart form encoding, punycode, Unicode normalization tricks, compressed or encrypted payloads); triple-or-deeper encoding that still decodes to ordinary text without a residual escape (the depth bound is two); provider-side transformation or truncation that destroys the trigger; tokens split across fields; and semantic secrets that do not match any shape family. Rotation (`OD-13`) remains the only true mitigation for a token that was ever written. The detector is a **minimum** detection set, not a proof of absence.

### 4.8 F4 tests

NT-91–NT-104 in §9, all `SPECIFIED — NOT EXECUTED`. NT-86 is retained and read through this detector; it is not rewritten in 0.9G. Its expected result (`AUTH_LIVE`) is unchanged; its detection path is now the canonical detector rather than a direct regex.

---

## 5. F5 — disjoint sent-row cohorts and valid proof identities

### 5.1 What 0.9G said, and why it is false

`VERIFIED IN 0.9G`:

- §6.6: "`N_SENT_AUTH_BEFORE` is defined as sent rows classified `AUTH_LIVE` before cleanup; `N_SENT_AUTH_AFTER` as sent rows classified `AUTH_REDACTED` after cleanup ... the equality therefore holds by definition."
- §6.7 table: `N_SENT_AUTH_AFTER` must `= N_SENT_AUTH_BEFORE`.
- §6.7 identity: `N_SENT_AUTH_AFTER = N_SENT_AUTH_BEFORE`.
- §11.1 step 3 captures `N0_REDACTED`; step 7 captures `N_SENT_AUTH_AFTER`; no identity uses `N0_REDACTED` to correct the sent-row comparison.

Let `L` be sent rows classified `AUTH_LIVE` before cleanup and `R` be sent rows already `AUTH_REDACTED` before cleanup. 0.9G asserts:

```text
after-redacted = before-live
             R' = L
```

But cleanup converts every live sent row to redacted and never deletes a sent row, so:

```text
R' = R + L
```

The assertion is therefore false whenever `R > 0`. A database with one previously redacted row and one live row ends at `R' = 2` while `L = 1`. Correct cleanup fails its own proof. This is F5.

### 5.2 Disjoint baseline populations

Define the following **disjoint** sent cohorts, all evaluated with `CLASSIFY_V3` in the baseline transaction:

| Cohort | Definition | Symbol |
|---|---|---|
| Sent live | `status='sent'` and classification `AUTH_LIVE` | `S_L` (`L = |S_L|`) |
| Sent redacted | `status='sent'` and classification `AUTH_REDACTED` | `S_R` (`R = |S_R|`) |
| Sent quarantine | `status='sent'` and classification in `{QUARANTINE_INVALID_MARKER, QUARANTINE_UNCLASSIFIABLE}` | `S_Q` |
| Sent non-auth | `status='sent'` and classification `NOT_AUTH_SENSITIVE` | `S_N` |
| Sent total | all rows with `status='sent'` | `S_T = S_L ⊎ S_R ⊎ S_Q ⊎ S_N` |

For non-sent rows, define:

| Cohort | Definition | Treatment |
|---|---|---|
| Non-sent live, current status | `status IN ('pending','failed')` and `AUTH_LIVE` | Deleted (`D`) |
| Non-sent quarantine | any non-sent `QUARANTINE_*` | Untouched |
| Non-sent non-auth | `NOT_AUTH_SENSITIVE` | Untouched |
| Non-sent live, future/unknown status | cannot exist as `AUTH_LIVE`: status precedence yields `QUARANTINE_UNKNOWN_STATUS` | Quarantine, untouched |

The cohorts are disjoint by construction because each row has exactly one status and the classifier returns exactly one value.

### 5.3 Normative identities (no sent deletion)

For a cleanup run in which no sent row is deleted or inserted:

```text
N_SENT_AUTH_LIVE_BEFORE      = L
N_SENT_AUTH_REDACTED_BEFORE  = R
N_SENT_AUTH_REDACTED_AFTER   = R + L
N_SENT_AUTH_LIVE_AFTER       = 0
N_SENT_TOTAL_AFTER           = N_SENT_TOTAL_BEFORE
N_REDACTED_THIS_RUN          = L
N_REMAIN_REDACTED            = R + L
```

Derived row-set identities:

```text
S_L' = ∅
S_R' = S_R ∪ S_L
S_Q' = S_Q
S_N' = S_N
id(S_T') = id(S_T)
```

Global identities:

```text
N_REMAIN_LIVE        = 0
N_DELETED            = |non-sent AUTH_LIVE with status IN ('pending','failed')|
N_REMAIN_REDACTED    = N_SENT_AUTH_REDACTED_AFTER
N_TOTAL_AFTER        = N_TOTAL_BEFORE − N_DELETED
N_NON_AUTH_MUTATED   = 0
N_TOKEN_SCAN         = 0
N_TOKEN_SCAN_LAST_ERROR = 0
N_TOKEN_DECODE_UNSAFE   = 0
N_REMAIN_QUARANTINE  = 0 for activation; otherwise blocking
N_UNCLASSIFIABLE     = 0
```

Retired statements:

- `N_SENT_AUTH_AFTER = N_SENT_AUTH_BEFORE` is **withdrawn**. It mixed two populations and is not a valid proof.
- The single `N_SENT_AUTH_*` name is replaced by the four explicit counts. Any document that still uses a single pair is superseded by this section.
- `N_REDACTED_THIS_RUN = L` holds because every live sent row is redacted once in the run, including a marker row re-redacted only because `last_error` held a token (that row is `AUTH_LIVE` before, so it is in `L`). It does not include already-valid redacted rows.

### 5.4 Stable row-identity verification

Counts are necessary but not sufficient. The run must also prove **which** rows moved:

1. Before cleanup, capture a cohort export containing `(id, status, classification, sent_at)` for every row. The `id` is the primary key; ids are unique, so semantic duplicates are still distinct rows.
2. After cleanup, capture the same export.
3. Verify the following per-row rules:
   - `id ∈ S_L`: present after, `status='sent'`, classification `AUTH_REDACTED`, `sent_at` unchanged, `subject` and `body` exactly the marker, `last_error IS NULL`, all other audit fields unchanged.
   - `id ∈ S_R`: byte-identical in every compared field.
   - `id ∈ S_Q`: byte-identical; still quarantine.
   - `id ∈ S_N`: byte-identical.
   - `id ∈ D` (non-sent live): absent after.
   - Non-sent quarantine and non-sent non-auth ids: byte-identical.
   - No id appears after that was absent before.
4. Compare the id sets, not only totals: `id(after) = id(before) − D`, `S_R' = S_R ⊎ S_L`, `S_L' = ∅`.
5. Export both cohort files, record a SHA-256 of the before file **before** cleanup and of the after file after verification, and attach them to the signed run report. The before state cannot be reconstructed after commit, so the hash is part of the evidence.
6. A count that matches while a row id moved to the wrong bucket is a failure, not a pass.

### 5.5 Transaction, isolation and locking

The normative future run is a **single maintenance transaction**:

```text
T0: BEGIN ISOLATION LEVEL REPEATABLE READ;
    LOCK TABLE public.notification_outbox IN SHARE ROW EXCLUSIVE MODE;
    -- first statement after BEGIN, before any read used for the baseline
    -- quiesce workers and schedulers before BEGIN; prove no worker lock is held
    -- record the backup marker required by 0.9F §4.4.1
    capture baseline cohorts and export
    redact sent AUTH_LIVE
    delete non-sent AUTH_LIVE where status IN ('pending','failed')
    capture after cohorts and export
    verify counts and row sets
    COMMIT only if every identity holds; otherwise ROLLBACK
T1: read-only independent verification while quiesce is still held
```

Why this shape:

- **Snapshot.** `REPEATABLE READ` gives one stable snapshot for baseline and after-reads; the transaction sees its own writes. A weaker isolation level without the lock could let a row change between capture and cleanup.
- **Write exclusion.** `SHARE ROW EXCLUSIVE` conflicts with `ROW EXCLUSIVE` (the lock mode used by `INSERT`, `UPDATE`, `DELETE`) and with itself, but not with `ACCESS SHARE` (`SELECT`). Concurrent writers block for the whole window; readers are not blocked.
- **Acquisition order.** The lock is taken immediately after `BEGIN`, before the baseline read. A transaction that committed before the lock is in the baseline; one that is still in flight either blocks or is visible in the snapshot. There is no window in which a writer inserts between baseline and cleanup.
- **Atomicity.** A failed identity or statement rolls back the whole run; there is no partially cleaned state and no need for a compensating delete.
- **Quiesce.** Application writes are already stopped by the worker/scheduler quiesce. The lock is defence in depth against a missed writer; it is not a substitute for quiesce.
- **Backup.** The backup marker and retention decision are the same prerequisites used by 0.9F §4.4.1 and are not decided here.

If a platform cannot hold one transaction for the window, the only permitted alternative is an owner-approved maintenance mode with the same table lock, a signed before-cohort export, a separate cleanup transaction and a read-only verification while quiesce still holds. It must preserve the same identities and row sets. A split run without the lock is not an approved variant.

### 5.6 Rows entering or changing during cleanup

- An `INSERT` after the lock blocks until the transaction ends. It cannot be silently included or omitted.
- An `UPDATE`/`DELETE` after the lock blocks. A blocked writer may proceed after commit; therefore independent verification must run **while quiesce is still held**. If the writer lands before verification, verification sees a changed row or an extra id and the run fails.
- A writer that committed before the lock is part of the baseline and is classified accordingly.
- A row inserted by the cleanup itself? The cleanup performs no insert. The claim and application are not running.
- A cleanup retry after rollback starts a new transaction and recaptures the baseline. Counts are **per run**; they are never carried across retries.
- A second committed cleanup run is idempotent: `L=0`, so `R' = R + 0 = R`; `N_REDACTED_THIS_RUN=0`; no row changes.
- A malformed pre-existing marker is `S_Q`, not `S_L` or `S_R`; it is not silently "repaired", does not enter the identity and blocks activation until manual resolution. Once resolved under an approved rule, a new baseline is taken.
- An unknown status is `QUARANTINE_UNKNOWN_STATUS`, not a sent cohort, and is never mutated or deleted.
- Duplicate semantic content is irrelevant to identity: rows are keyed by `id`; there is no duplicate-key ambiguity.

### 5.7 Worked examples

Symbolic ids are used in the document; the run log maps each symbol to the generated UUID.

| Fixture | Rows before | `L` | `R` | After `L` | After `R` | Deleted | Row-set result | Status |
|---|---|---|---|---|---|---|---|---|
| **NT-105** zero pre-existing redacted, one live sent | `s-live-1` | 1 | 0 | 0 | 1 | 0 | `S_R' = {s-live-1}` | `SPECIFIED — NOT EXECUTED` |
| **NT-106** one pre-existing redacted, zero live | `s-red-1` | 0 | 1 | 0 | 1 | 0 | unchanged | `SPECIFIED — NOT EXECUTED` |
| **NT-107** three pre-existing redacted | `s-red-1..3` | 0 | 3 | 0 | 3 | 0 | unchanged | `SPECIFIED — NOT EXECUTED` |
| **NT-108** three live sent | `s-live-1..3` | 3 | 0 | 0 | 3 | 0 | `S_R' = {s-live-1..3}` | `SPECIFIED — NOT EXECUTED` |
| **NT-109** mixed | `s-red-1,2`; `s-live-1,2` | 2 | 2 | 0 | 4 | 0 | `S_R' = S_R ∪ S_L` | `SPECIFIED — NOT EXECUTED` |
| **NT-110** invalid marker | `s-bad-1` (one marker) | 0 | 0 | 0 | 0 | 0 | `S_Q' = {s-bad-1}`; unchanged | `SPECIFIED — NOT EXECUTED` |
| **NT-111** unknown status | `s-unk-1` (`paused`, token body) | 0 | 0 | 0 | 0 | 0 | `QUARANTINE_UNKNOWN_STATUS`; unchanged | `SPECIFIED — NOT EXECUTED` |
| **NT-112** repeated cleanup | run 1: `s-red-1`, `s-live-1`; run 2: same | 1 | 1 | 0 | 2 | 0 | run 2 has `L=0`, `R=2`; `2 = 2 + 0`; no change | `SPECIFIED — NOT EXECUTED` |
| **NT-113** concurrent modification | `s-live-1`; second session attempts `UPDATE` | 1 | 0 | 0 | 1 | 0 | writer blocked; no extra id or field change | `SPECIFIED — NOT EXECUTED` |
| **NT-114** non-auth sent unchanged | `s-live-1`, `s-na-1`, `s-na-2` | 1 | 0 | 0 | 1 | 0 | non-auth rows byte-identical; sent total 3 before/after | `SPECIFIED — NOT EXECUTED` |

These are worked examples of the NT-105–NT-114 test definitions in §9, not separate tests. Their expected counts and row sets are the fixture expectations; the authoritative test row is in §9.

Worked arithmetic for **NT-109**:

```text
Before: L = 2 (s-live-1, s-live-2); R = 2 (s-red-1, s-red-2)
After:  L' = 0; R' = 2 + 2 = 4
Check:  R' = R + L = 4
Old 0.9G check: R' = L → 4 = 2  (false; this is the defect)
```

Worked arithmetic for **NT-105**:

```text
Before: L = 1; R = 0
After:  L' = 0; R' = 0 + 1 = 1
Old check happens to pass here, which is why the defect was not caught by a first-run-only fixture.
```

### 5.8 F5 tests

NT-105–NT-114 in §9, all `SPECIFIED — NOT EXECUTED`. Each fixture lists its rows, `L`, `R`, after counts and expected row sets.

---

## 6. F6 — current status set versus future status extension

### 6.1 What 0.9G said, and why it is inconsistent

`VERIFIED IN 0.9G`:

- §5.4 step 1: `status` not in `KNOWN_STATUSES_V1` → `QUARANTINE_UNKNOWN_STATUS`.
- Appendix C: `KNOWN_STATUSES_V1 := ('pending','sent','failed','sending','retrying')` and `KNOWN_NON_SENT_V1 := ('pending','sending','failed','retrying')`.
- §6.4 includes a row for `sending`/`retrying` "future schema".
- §6.5 says "Non-sent (`pending`, and `sending`/`retrying` only if a future schema adds them)".
- §11.1 step 5 deletes `status IN ('pending','sending','failed','retrying')`.
- Appendix C delete uses the same four-value list.

`VERIFIED IN SOURCE`:

- `OutboxStatus` is exactly `pending`, `sent`, `failed`.
- The ORM uses a non-native enum; the initial migration creates `VARCHAR(40)` with a three-value check constraint.
- `process_outbox` only selects `pending`, sets `failed` after five attempts and `sent` on success.
- No other current status exists. `sending`/`retrying` are proposals from 0.9D §15.2 and related design text, not source states.

A predicate that includes `sending`/`retrying` in the **current** contract is executable text that describes a schema the repository does not have. If the deployed schema is stricter, the predicate is dead code that creates false confidence; if the deployed schema is looser, the predicate silently treats an unaudited state as deletable. Both are wrong. This is F6.

### 6.2 Contract A — current source-defined status set (normative, executable)

```text
CURRENT_STATUSES_V1 := ('pending', 'sent', 'failed')
CURRENT_NON_SENT_V1 := ('pending', 'failed')
CURRENT_SENT_V1     := ('sent')
```

Rules:

1. The classifier's status step is exactly `status IS NULL OR status <> ALL (CURRENT_STATUSES_V1)` → `QUARANTINE_UNKNOWN_STATUS`. A NULL status is impossible under the source schema but is still handled fail-closed.
2. A non-sent `AUTH_LIVE` row is deletable **only** when `status IN ('pending','failed')`. No other value is inferred, coerced or mapped.
3. A `sent` `AUTH_LIVE` row follows the sent-row redaction lifecycle: markers on `subject`/`body`, `last_error := NULL`, audit metadata preserved, never deleted.
4. Every other persisted value, including `sending`, `retrying`, `expired`, `paused`, an empty string, a mixed-case `Pending`, or an unexpected label, is `QUARANTINE_UNKNOWN_STATUS`: not claimable, not deleted, not redacted, not delivered. It blocks activation until manual resolution under an approved rule.
5. The claim predicate remains `status='pending'`; a future or unknown status can never be claimed.
6. This contract is executable against the current schema as described by source and migration. It is **not** a claim about the live deployed check constraint, which is `BLOCKED — OD-5`.
7. The three current values are not renamed, aliased or extended here. `sent` remains the only delivered state; `failed` remains terminal under the current worker (five attempts).

### 6.3 Contract B — future status extension (design only, non-executable)

The following are **proposed future status names** and nothing more:

```text
FUTURE_STATUSES_PROPOSED := ('sending', 'retrying')
```

They are not members of `CURRENT_STATUSES_V1`, not in the classifier's known set, not in any cleanup predicate, not in the claim, not in the allowlist and not in the current worker state machine. They are recorded so a future change has a named target, not so the current design can pretend they exist.

Before `sending` or `retrying` may appear in **any** executable predicate, all of the following are required:

| # | Prerequisite | Why |
|---|---|---|
| 1 | Explicit owner authorization for the schema change | Not implied by this document or by Phase 1 |
| 2 | Migration that changes the column type/check constraint (or native enum) and a tested rollback | A Python enum edit does not alter a deployed constraint |
| 3 | Updated ORM model and `OutboxStatus` | Keeps source and migration aligned |
| 4 | Defined worker transitions, lease/heartbeat semantics and stale-row reclamation | A new state has no meaning without transitions |
| 5 | Updated classifier status set, e.g. `CURRENT_STATUSES_V2`, with a versioned literal | The classifier must not accept an unversioned status |
| 6 | Updated cleanup: which new states are deletable, which are sent-like, which quarantine | Never infer deletion from a name |
| 7 | Updated raw verification counts and cohorts | The proof must cover the new state |
| 8 | New negative, idempotency and concurrency tests | Re-run of the full NT matrix plus new rows |
| 9 | Independent security review and acceptance | Same gate as any other status-set change |

Until every prerequisite is met, `sending` and `retrying` are **unknown** in the current deployment. If one is observed, the classifier returns `QUARANTINE_UNKNOWN_STATUS` and the worker stays disabled.

### 6.4 Persisted-type discipline

- A Python `StrEnum` member is an application fact, not a database fact.
- A SQLAlchemy `Enum(native_enum=False, create_constraint=True)` describes intended DDL; it is evidence from source and migration, not from the deployed catalog.
- `VERIFIED IN MIGRATION SOURCE`: the initial revision creates a bounded character column with a three-value check and no later revision was found that alters it.
- `BLOCKED — OD-5`: the deployed column type, length, constraint text, enum labels and actual values.
- `NOT VERIFIED`: whether any deployed row holds a value outside the three-value set (for example because a manual DDL change was applied).
- No live database fact is asserted anywhere in this document.

### 6.5 Interaction with the proof

The cleanup proof in §5 counts only `pending`/`failed` deletions and `sent` cohorts. A row in an unknown/future status is not included in `N_DELETED` or in the sent cohorts; it remains in `N_REMAIN_QUARANTINE`. Because activation requires `N_REMAIN_QUARANTINE = 0`, an unexpected state blocks activation rather than being silently cleaned. This is the intended fail-closed interaction between F5 and F6.

### 6.6 F6 tests

NT-115–NT-120 in §9, all `SPECIFIED — NOT EXECUTED`.

---

## 7. Change matrix against 0.9G

0.9G is not edited. Every row is a factual statement about what 0.9H supersedes.

| # | 0.9G location | 0.9G text (short) | 0.9H rule | 0.9H section |
|---|---|---|---|---|
| H-1 | §5.4 step 1 | `KNOWN_STATUSES_V1` includes `sending`/`retrying` | `CURRENT_STATUSES_V1 = (pending,sent,failed)`; every other value quarantines | §6.2 |
| H-2 | §6.2 regex | Literal-only families; claims encoded names/paths | `TOKEN_CONTENT_RE_V1` retained as the literal matcher; `DETECT_TOKEN_CONTENT_V1` adds bounded strict decoding | §4.2–§4.3 |
| H-3 | §6.2 requirement 2 | Claims encoded parameter/path coverage | Coverage is explicitly enumerated, with malformed/invalid/residual cases returning `UNSAFE_TO_DECODE` | §4.5–§4.7 |
| H-4 | §6.4 lifecycle | `sending`/`retrying` rows listed as deletable if the schema adds them | Current lifecycle has no such rows; they quarantine; future states are Contract B only | §6.2–§6.3 |
| H-5 | §6.5 non-sent list | `pending` and `sending`/`retrying` "only if a future schema adds them" | Current non-sent set is exactly `pending|failed`; no conditional executable branch | §6.2 |
| H-6 | §6.6 sent counts | Before = `AUTH_LIVE`, after = `AUTH_REDACTED`, asserted equal | Four disjoint cohorts; `R' = R + L`; `L' = 0`; old pair withdrawn | §5.2–§5.3 |
| H-7 | §6.7 table/identities | `N_SENT_AUTH_AFTER = N_SENT_AUTH_BEFORE` | Replaced by `N_SENT_AUTH_REDACTED_AFTER = N_SENT_AUTH_REDACTED_BEFORE + N_SENT_AUTH_LIVE_BEFORE` and `N_SENT_AUTH_LIVE_AFTER = 0` | §5.3 |
| H-8 | §6.7 scan | `subject/body/last_error ~ TOKEN_CONTENT_RE_V1` | `DETECT_TOKEN_CONTENT_V1(field) = 'TOKEN_PRESENT'`; new `N_TOKEN_DECODE_UNSAFE = 0` | §4.6, §5.3 |
| H-9 | §7 C-7/C-19 | `N_TOKEN_SCAN` definition; `last_error` scan | Detector-based scan; unsafe-decode count; no direct regex in executable predicates | §8.1 |
| H-10 | §8.1 C-4 | Delete non-sent by status | Delete only `pending|failed`; unknown/future quarantine | §8.1 |
| H-11 | §8.1 C-7 | Proof counts | Four sent cohorts, row-id sets, unsafe-decode count | §8.1 |
| H-12 | §9 NT-86 | One encoded-URL test, underspecified | Retained; extended by NT-91–NT-104 covering delimiters, names, paths, case, double, triple, bearer, JWT, fragment, malformed, invalid UTF-8 and benign percent text | §9 |
| H-13 | §10.2 G-K | Counts without split sent cohorts or unsafe decode | G-K requires the new identities, `N_TOKEN_DECODE_UNSAFE=0`, row-set evidence and the current status set | §8.8 |
| H-14 | §10.3 gates | G-4.13–G-4.18 | Adds G-4.19 (shared detector), G-4.20 (decode fail-closed), G-4.21 (current status set), G-4.22 (cohort/row-id proof) | §8.9 |
| H-15 | §11.1 recipe | Delete includes `sending`/`retrying`; no lock/cohort | Single locked transaction; `pending|failed` only; baseline/after exports and row-set check | §10.1 |
| H-16 | §12.1 residual | `sending`/`retrying` noted but still in predicates | Contract B separates them from current execution | §6.3 |
| H-17 | Appendix C | Four-value status sets; direct regex; old sent pair | Three-value current set; detector calls; four cohorts; row-set verification | Appendix C |

---

## 8. Consolidated contracts, precedence v3, threats, acceptance and gates

### 8.1 Controls (C-1–C-21 preserved; C-22–C-26 added)

0.9G §8.1 C-1–C-21 remain in force with these textual refinements: C-2 names `CLASSIFY_V3` (six inputs, unchanged signature); C-4 is limited to `status IN ('pending','failed')`; C-6 adds `QUARANTINE_UNKNOWN_STATUS` for any non-current status; C-7 uses the detector and adds `N_TOKEN_DECODE_UNSAFE`; C-19 routes through the detector; C-20 and C-21 are unchanged. New controls:

| Control | Mechanism | Evidence | Status |
|---|---|---|---|
| **C-22** | One canonical token detector `app_private.detect_token_content_v1(text)`; no executable predicate applies `TOKEN_CONTENT_RE_V1` directly to a stored field | Function body review; NT-104; raw-scan definition | `SPECIFIED — NOT EXECUTED` |
| **C-23** | Decoding fails closed: malformed escape, invalid UTF-8, NUL or residual escape after depth 2 returns `UNSAFE_TO_DECODE`, never `TOKEN_ABSENT`; detector errors are fatal to the run | NT-95–NT-100; NT-104 | `SPECIFIED — NOT EXECUTED` |
| **C-24** | Current executable status set is exactly `pending|sent|failed`; non-sent cleanup is exactly `pending|failed`; any other persisted value quarantines and is not mutated | NT-115–NT-120; function body review | `SPECIFIED — NOT EXECUTED` |
| **C-25** | Proof is by disjoint sent cohorts and row-id set algebra, not by a single sent before/after pair | NT-105–NT-114; signed cohort exports | `SPECIFIED — NOT EXECUTED` |
| **C-26** | One maintenance transaction, taken table write-lock, before/after cohort exports with SHA-256, independent read-only verification while quiesced | §10; NT-113 | `SPECIFIED — NOT EXECUTED` |

No control above is implemented. C-24 is executable text about the current schema as described by source and migration; it is not a statement about the deployed catalog (`BLOCKED — OD-5`).

### 8.2 Normative precedence v3 (`CLASSIFY_V3`)

Apply in order; first match wins. This replaces 0.9G §5.4 and supersedes 0.9F §4.2.1 and 0.9F Appendix C wherever they differ. `D(x)` abbreviates `detect_token_content_v1(x)`.

| Step | Condition | Result |
|---|---|---|
| 1 | `status IS NULL` or `status NOT IN CURRENT_STATUSES_V1` | `QUARANTINE_UNKNOWN_STATUS` |
| 2 | `last_error` equals the redaction marker | `QUARANTINE_INVALID_MARKER` |
| 3 | Exactly one of `subject`, `body` equals the marker | `QUARANTINE_INVALID_MARKER` |
| 4 | A marker appears in `subject`/`body` on a non-sent row | `QUARANTINE_INVALID_MARKER` |
| 5 | `status='sent'` and `sent_at IS NULL` | `QUARANTINE_UNCLASSIFIABLE` |
| 6 | Non-sent and `sent_at IS NOT NULL` | `QUARANTINE_UNCLASSIFIABLE` |
| 7 | `status='sent'`, both markers, `D(last_error)='TOKEN_ABSENT'` | `AUTH_REDACTED` |
| 8 | `status='sent'`, both markers, `D(last_error)='TOKEN_PRESENT'` | `AUTH_LIVE` (re-redact) |
| 9 | `status='sent'`, both markers, `D(last_error)='UNSAFE_TO_DECODE'` | `QUARANTINE_UNCLASSIFIABLE` |
| 10 | `lower(kind) IN KNOWN_NON_AUTH_KINDS_V1` **and** `D(subject)=D(body)=D(last_error)='TOKEN_ABSENT'` | `NOT_AUTH_SENSITIVE` |
| 11 | `lower(kind) ~ AUTH_KIND_RE_V1` | `AUTH_LIVE` |
| 12 | `D(subject)='TOKEN_PRESENT'` or `D(body)='TOKEN_PRESENT'` or `D(last_error)='TOKEN_PRESENT'` | `AUTH_LIVE` |
| 13 | `D(subject)='UNSAFE_TO_DECODE'` or `D(body)='UNSAFE_TO_DECODE'` or `D(last_error)='UNSAFE_TO_DECODE'` | `QUARANTINE_UNCLASSIFIABLE` |
| 14 | Otherwise | `NOT_AUTH_SENSITIVE` |
| — | Function/expression error at any step | `QUARANTINE_UNCLASSIFIABLE`; never `NOT_AUTH_SENSITIVE` |

Precedence invariants:

- Steps 1–9 are status, marker and audit-integrity rules and run before kind/content rules.
- Step 7 is the **only** path to `AUTH_REDACTED`. It requires a clean detector result on `last_error`; a marker row is never redacted by assumption.
- Step 10 is the **only** exception path and requires three explicit `TOKEN_ABSENT` results. An `UNSAFE` result on any field cannot reach step 10.
- Step 11 establishes that authentication-like kinds are sensitive even with a clean body.
- Step 12 catches token content under any kind, including exact non-auth kinds.
- Step 13 sends an otherwise-unmatched unsafe field to quarantine. It is reached by an exact non-auth or benign-looking kind whose encoding evidence cannot be resolved safely; the row is not deleted, redacted or delivered.
- Step 12 is evaluated before step 13, so a field with a literal or decodable token is `AUTH_LIVE` even if another field is unsafe. `AUTH_LIVE` is the safer outcome: it forces redaction or deletion.
- Step 14 is reachable only when every earlier step was evaluated and none matched.
- `D(x)` is called once per field per row; the three results are reused. Implementations must not re-evaluate with different semantics.

### 8.3 Claim contract (semantics unchanged from 0.9G §8.2)

The claim predicate is unchanged except that classification is `CLASSIFY_V3` and therefore uses the shared detector:

```text
worker_eligible(row) :=
      row.status = 'pending'                                  -- current status only
  AND row.scheduled_at <= now()
  AND row.kind = ANY (ALLOWLIST_V1)                            -- exact, pinned
  AND app_private.classify_outbox_row(
          row.status, row.kind, row.subject, row.body, row.last_error, row.sent_at
      ) IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'
  AND row.subject    IS DISTINCT FROM '[redacted:auth-secret]'
  AND row.body       IS DISTINCT FROM '[redacted:auth-secret]'
  AND row.last_error IS DISTINCT FROM '[redacted:auth-secret]'
  FOR UPDATE SKIP LOCKED
  LIMIT p_limit                                                -- guarded, bounded
```

- The claim never applies the regex or the decoder itself. It calls the classifier, which calls the detector. A second content test in the claim is a defect (NT-104).
- `status='pending'` is the only claimable current status. `sending`, `retrying`, `expired`, `paused`, mixed-case values and NULL are never claimable; they are `QUARANTINE_UNKNOWN_STATUS` at step 1 before any kind or content rule.
- `last_error` is read for classification but never returned to the sender.
- The `p_limit` guard, override prohibition, statement-error behavior and `FOR UPDATE SKIP LOCKED` contract are as specified in 0.9G §8.2 and are not weakened here.

### 8.4 New threats (T-39–T-41)

| Threat | Description | Control | Tests |
|---|---|---|---|
| **T-39** | A token written in percent-encoded form (delimiter, parameter name, path, mixed-case hex or double encoding) escapes the literal classifier and the raw scan, so a live credential is treated as benign, delivered or retained | One detector with bounded strict decoding; `UNSAFE_TO_DECODE` quarantines; three-field scan uses the same detector; `N_TOKEN_DECODE_UNSAFE=0` | NT-91–NT-104, NT-86 |
| **T-40** | Cleanup proof passes while sent rows move to the wrong cohort, because the before/after counts are not disjoint or a pre-existing redacted row masks the error | Four disjoint sent cohorts; `R' = R + L`; `L' = 0`; row-id set algebra; locked maintenance transaction; signed cohort exports | NT-105–NT-114 |
| **T-41** | A future or unknown status is treated as deletable (or claimable) because the executable predicate names states the current schema cannot produce, creating false confidence or destructive handling of an unaudited state | Contract A fixes the current set; unknown values quarantine without mutation; Contract B requires nine prerequisites before any future status appears in a predicate | NT-115–NT-120 |

T-39 is a detection-coverage threat, not a claim of completeness: the detector is a minimum set and rotation (`OD-13`) remains the only true mitigation for a token that was ever written. T-40 and T-41 are proof and lifecycle threats; they do not require a hostile principal, only an inconsistent run.

### 8.5 Acceptance criteria (AC-OB-1–AC-OB-23 preserved; AC-OB-24–AC-OB-33 added)

| ID | Criterion | Evidence | Status |
|---|---|---|---|
| **AC-OB-24** | Exactly one canonical detection pipeline exists and all six consumers use it | Function body review; NT-104 | `SPECIFIED — NOT EXECUTED` |
| **AC-OB-25** | Literal, encoded delimiter, encoded name, encoded path, mixed-case, double-encoded, bearer, JWT and fragment forms are detected | NT-91–NT-94, NT-96, NT-101, NT-102 | `SPECIFIED — NOT EXECUTED` |
| **AC-OB-26** | Malformed, invalid-UTF-8, NUL and residual-escape inputs fail closed and cannot make a row deliverable | NT-95, NT-97–NT-100 | `SPECIFIED — NOT EXECUTED` |
| **AC-OB-27** | Benign percent text is not misclassified, and the original stored value is never rewritten by decoding | NT-103 | `SPECIFIED — NOT EXECUTED` |
| **AC-OB-28** | Sent cohorts are disjoint and the identity `N_SENT_AUTH_REDACTED_AFTER = N_SENT_AUTH_REDACTED_BEFORE + N_SENT_AUTH_LIVE_BEFORE` holds with `N_SENT_AUTH_LIVE_AFTER = 0` | NT-105–NT-114 | `SPECIFIED — NOT EXECUTED` |
| **AC-OB-29** | Row-identity evidence proves which rows moved; a correct total with a wrong row set fails | NT-109, NT-112–NT-114 | `SPECIFIED — NOT EXECUTED` |
| **AC-OB-30** | Concurrency, isolation, lock, retry and unknown-status behavior match §5.5–§5.6 | NT-111, NT-113 | `SPECIFIED — NOT EXECUTED` |
| **AC-OB-31** | The current cleanup predicate names only `pending` and `failed` for non-sent deletion, and only `sent` for redaction | NT-115–NT-118 | `SPECIFIED — NOT EXECUTED` |
| **AC-OB-32** | `sending`/`retrying` appear only in future-only documentation and cannot be claimed, deleted or redacted now | NT-117, NT-118; text search | `DOCUMENTED` |
| **AC-OB-33** | Unknown, NULL, empty and mixed-case statuses fail closed with no mutation | NT-119, NT-120 | `SPECIFIED — NOT EXECUTED` |

AC-OB-32 is a documentation-consistency criterion for this artifact (it can be checked by reading the text); the rest are test specifications that have not been run.

### 8.6 Activation gates (G-4.1–G-4.18 preserved; G-4.19–G-4.22 added)

| Gate | Requirement | Evidence | Status |
|---|---|---|---|
| **G-4.19** | One canonical detector; classifier, inventory, deletion/redaction decisions, raw verification and claim all use it; no executable predicate applies `TOKEN_CONTENT_RE_V1` directly | Function body review; NT-104; text search | `SPECIFIED — NOT EXECUTED` |
| **G-4.20** | Encoding fail-closed: malformed, invalid UTF-8, NUL and residual-escape cases return `UNSAFE_TO_DECODE`; detector error is fatal; no decoded text is persisted | NT-95, NT-97–NT-100; NT-103 | `SPECIFIED — NOT EXECUTED` |
| **G-4.21** | Current executable status set is exactly `pending|sent|failed`; non-sent cleanup exactly `pending|failed`; no future status appears in a predicate | NT-115–NT-120; function body review | `SPECIFIED — NOT EXECUTED` |
| **G-4.22** | Sent cohorts are disjoint; the §5.3 identities and §5.4 row-id rules hold; signed before/after exports and a table lock are part of the run evidence | NT-105–NT-114; signed run report | `SPECIFIED — NOT EXECUTED` |

G-4.19–G-4.22 are additive to 0.9G G-4.13–G-4.18. None is satisfied by this document.

### 8.7 Strengthened `G-K` (replaces 0.9G §10.2 for outbox proof)

`G-K` is satisfied only when all of the following are recorded from an authorized disposable database under `OD-5`:

1. Canonical classifier parity (NT-68) and exact-eligibility predicate (NT-61–NT-69).
2. No override surface (NT-70).
3. `N_REMAIN_LIVE = 0`, `N_REMAIN_QUARANTINE = 0`, `N_UNCLASSIFIABLE = 0`, `N_TOKEN_SCAN = 0`, `N_TOKEN_SCAN_LAST_ERROR = 0`, `N_TOKEN_DECODE_UNSAFE = 0`, `N_NON_AUTH_MUTATED = 0`.
4. `N_SENT_AUTH_LIVE_AFTER = 0`, `N_SENT_AUTH_REDACTED_AFTER = N_SENT_AUTH_REDACTED_BEFORE + N_SENT_AUTH_LIVE_BEFORE`, `N_SENT_TOTAL_AFTER = N_SENT_TOTAL_BEFORE`.
5. Row-id set algebra from §5.4, with SHA-256 hashes of both cohort exports and the signature of the independent verifier.
6. Current status set proof (G-4.21), including the deployed constraint reading (`BLOCKED — OD-5`).
7. Detector proof (G-4.19, G-4.20), including the NT-91–NT-104 results.

`G-K` remains `BLOCKED` (`OD-5`). `G-F` and worker activation remain `BLOCKED`. This document satisfies no gate.

---

## 9. Test matrix (NT-91–NT-120)

Every row in this section is **`SPECIFIED — NOT EXECUTED`**. NT-01–NT-90 are preserved from 0.9F/0.9G. NT-86 is retained unchanged as text and is now read through the canonical detector; it is not edited in 0.9G. Each new row names its fixture, operation, expected result and the invariant it proves. A test that would require a live database is `BLOCKED` at execution time by `OD-5`; it is still specified here.

### 9.1 F4 — detection tests

| ID | Fixture / attack | Operation | Expected result | Status |
|---|---|---|---|---|
| **NT-91** | Literal query parameter: `Please reset: https://app.example/reset?token=AbCdEf0123456789` in `body`; benign `kind` | Classify; inventory; raw scan | `D(body)='TOKEN_PRESENT'`; `AUTH_LIVE`; non-sent row deleted, sent row redacted | `SPECIFIED — NOT EXECUTED` |
| **NT-92** | Encoded delimiters: `https://app.example/x%3Ftoken%3DAbCdEf0123456789` and `%26code%3D...`, `%23token%3D...` | Classify | Depth-1 decode matches parameter family; `TOKEN_PRESENT`; `AUTH_LIVE` | `SPECIFIED — NOT EXECUTED` |
| **NT-93** | Encoded parameter name: `%74%6F%6B%65%6E%3DAbCdEf0123456789` | Classify | Decode to `token=...`; `TOKEN_PRESENT`; `AUTH_LIVE` | `SPECIFIED — NOT EXECUTED` |
| **NT-94** | Encoded path: `%2Freset-password%3Ftoken%3D...`, `%2Fverify-email%3F...`, `%2Finvite%2F...` | Classify | Decode then path family matches; `TOKEN_PRESENT`; `AUTH_LIVE` | `SPECIFIED — NOT EXECUTED` |
| **NT-95** | Mixed-case escapes: `%3f`, `%2F`, `%6a`, `%6A` in the same value | Classify | Decoder accepts `[0-9A-Fa-f]`; `TOKEN_PRESENT`; `AUTH_LIVE` | `SPECIFIED — NOT EXECUTED` |
| **NT-96** | Double encoding: `%253Ftoken%253DAbCdEf...`; `%252Freset-password%253F` | Classify | Two passes decode to `?token=` / `/reset-password?`; `TOKEN_PRESENT`; `AUTH_LIVE` | `SPECIFIED — NOT EXECUTED` |
| **NT-97** | Triple encoding: `%25253Ftoken%25253D...` | Classify | After depth 2 a residual `%HH` remains; `UNSAFE_TO_DECODE`; `QUARANTINE_UNCLASSIFIABLE`; not deleted, redacted or delivered | `SPECIFIED — NOT EXECUTED` |
| **NT-98** | Malformed escapes with encoding evidence: `%3Ftoken%3G`, `%A`, trailing `%`, `%ZZ` | Classify | `MALFORMED_ESCAPE`; `UNSAFE_TO_DECODE`; quarantine; no mutation | `SPECIFIED — NOT EXECUTED` |
| **NT-99** | Invalid UTF-8: `%FF%FE%3Dtoken%3D` | Classify | `INVALID_UTF8`; `UNSAFE_TO_DECODE`; quarantine; no replacement-character fallback | `SPECIFIED — NOT EXECUTED` |
| **NT-100** | NUL escape: `%00token%3D...` | Classify | `NUL_BYTE`; `UNSAFE_TO_DECODE`; quarantine; never truncated at NUL and treated as benign | `SPECIFIED — NOT EXECUTED` |
| **NT-101** | Encoded bearer/JWT: `Bearer%20AbCdEf0123456789...`; `eyJhbGciOi...%2EeyJzdWIi...%2Esig` | Classify | Decode then bearer/JWT family matches; `TOKEN_PRESENT`; `AUTH_LIVE` | `SPECIFIED — NOT EXECUTED` |
| **NT-102** | Fragment: literal `#token=...` and encoded `%23token%3D...` | Classify | Both `TOKEN_PRESENT`; `AUTH_LIVE` | `SPECIFIED — NOT EXECUTED` |
| **NT-103** | Benign percent text: `Discount 50% off`, `100%25`, `rate=5%25` | Classify; cleanup; scan | `50% off` has no `%HH` → `TOKEN_ABSENT`; `100%25` decodes cleanly to `100%` with no token → `TOKEN_ABSENT`; row untouched; original stored value unchanged | `SPECIFIED — NOT EXECUTED` |
| **NT-104** | Shared-semantics audit: static search of classifier, inventory, cleanup, raw scan and claim for direct `~ TOKEN_CONTENT_RE_V1`; and, if Option B is ever used inside an implementation, a byte-equivalence check against the detector over the NT-91–NT-103 corpus | Text search; equivalence harness | Exactly one detector definition; zero direct regex predicates in executable paths; any optimization is byte-equivalent | `SPECIFIED — NOT EXECUTED` |

NT-86 (0.9G) remains the base encoded-URL case. NT-91–NT-102 extend it to every required encoding form; NT-103 covers benign text; NT-104 enforces shared semantics.

### 9.2 F5 — cohort and proof tests

All fixtures run in a disposable database with the §5.5 transaction and lock. `R` and `L` are `N_SENT_AUTH_REDACTED_BEFORE` and `N_SENT_AUTH_LIVE_BEFORE`. Expected counts are as in §5.7; row identities use the symbolic ids shown there.

| ID | Fixture | Before state | Expected after counts | Expected row sets | Status |
|---|---|---|---|---|---|
| **NT-105** | Zero pre-existing redacted, one live sent | `L=1`, `R=0` | `L'=0`, `R'=1`, deleted 0 | `S_R'={s-live-1}` | `SPECIFIED — NOT EXECUTED` |
| **NT-106** | One pre-existing redacted, zero live | `L=0`, `R=1` | `L'=0`, `R'=1`, deleted 0 | unchanged | `SPECIFIED — NOT EXECUTED` |
| **NT-107** | Multiple pre-existing redacted | `L=0`, `R=3` | `L'=0`, `R'=3` | unchanged | `SPECIFIED — NOT EXECUTED` |
| **NT-108** | Multiple live sent converted | `L=3`, `R=0` | `L'=0`, `R'=3` | `S_R'={s-live-1..3}` | `SPECIFIED — NOT EXECUTED` |
| **NT-109** | Mixed pre-existing and newly redacted | `L=2`, `R=2` | `L'=0`, `R'=4` | `S_R'=S_R ∪ S_L` | `SPECIFIED — NOT EXECUTED` |
| **NT-110** | Invalid redaction marker | one marker only on `subject` | `L'=0`, `R'=0` | `s-bad-1` remains `QUARANTINE_INVALID_MARKER`, byte-identical | `SPECIFIED — NOT EXECUTED` |
| **NT-111** | Unknown status | `s-unk-1` status `paused`, token body | unchanged | `QUARANTINE_UNKNOWN_STATUS`; not deleted/redacted; blocks activation | `SPECIFIED — NOT EXECUTED` |
| **NT-112** | Repeated cleanup execution | run 2 after NT-109 state | `L=0`, `R=4`; `L'=0`, `R'=4` | no row change; `L'=R+L` still holds (`4=4+0`) | `SPECIFIED — NOT EXECUTED` |
| **NT-113** | Concurrent modification attempt | `L=1`; second session issues `UPDATE ... SET body='x'` during the run | `L'=0`, `R'=1`; writer blocked until commit | no extra id; no field change from the blocked writer; verification while quiesced | `SPECIFIED — NOT EXECUTED` |
| **NT-114** | Non-authentication sent rows unchanged | `L=1`; two `s-na-*` sent non-auth | `L'=0`, `R'=1`; sent total 3 | non-auth rows byte-identical; `N_NON_AUTH_MUTATED=0` | `SPECIFIED — NOT EXECUTED` |

NT-110 and NT-111 also assert that a quarantine row does not enter `N_DELETED` or the sent cohorts and that `N_REMAIN_QUARANTINE` is non-zero, which blocks activation.

### 9.3 F6 — status-contract tests

| ID | Fixture / attack | Operation | Expected result | Status |
|---|---|---|---|---|
| **NT-115** | Current values `pending`, `sent`, `failed` | Classify each with benign content | `pending`/`failed` → non-sent paths; `sent` requires `sent_at` and follows redaction; none is `QUARANTINE_UNKNOWN_STATUS` | `SPECIFIED — NOT EXECUTED` |
| **NT-116** | Non-sent `AUTH_LIVE` rows in `pending` and `failed` | Cleanup | Both deleted; `status='sent'` live row redacted instead; no other status appears in the delete predicate | `SPECIFIED — NOT EXECUTED` |
| **NT-117** | `sending` and `retrying` passed to the classifier | Classify directly (no insert needed) | `QUARANTINE_UNKNOWN_STATUS`; claim returns zero; no mutation | `SPECIFIED — NOT EXECUTED` |
| **NT-118** | `sending`/`retrying` rows forced into a disposable test schema (test-only constraint relaxation) | Cleanup; claim; scan | Not deleted, not redacted, not claimed; quarantine count non-zero; production predicate text unchanged | `SPECIFIED — NOT EXECUTED` |
| **NT-119** | Source/migration parity | Static read of `OutboxStatus`, `enum_column`, initial migration and later revisions | Exactly three values in all; no later altering migration; Python enum is not treated as live catalog evidence | `SPECIFIED — NOT EXECUTED` |
| **NT-120** | `NULL`, empty string, `Pending`, `SENT`, `expired`, `paused` | Classify; claim | Every non-current value → `QUARANTINE_UNKNOWN_STATUS`; zero claims; no mutation | `SPECIFIED — NOT EXECUTED` |

NT-119 is a static/documentary check in nature, but it is listed as a test and therefore carries `SPECIFIED — NOT EXECUTED`. The source read itself is reported as `DOCUMENTED` in §2.3, not as a test pass.

---

## 10. Verification plan v3 (specification only)

No step below is executed or authorized by this document. It replaces 0.9G §11.1 for outbox proof.

### 10.1 Preconditions

1. `OD-5` owner authorization for an authorized disposable or staging database, and a signed backup marker per 0.9F §4.4.1.
2. Worker and scheduler quiesced; proof that no worker lock is held and no claim is in flight.
3. The detector and classifier functions installed in the test schema from reviewed source; function digests recorded.
4. The current status set confirmed against the deployed constraint (G-4.21). If the deployed constraint differs from migration source, stop and escalate; do not run.
5. Cohort export tooling available and its output path write-protected for the run.

### 10.2 Run sequence

```text
S0  Quiesce workers/schedulers; record quiesce evidence.
S1  BEGIN ISOLATION LEVEL REPEATABLE READ;
    LOCK TABLE public.notification_outbox IN SHARE ROW EXCLUSIVE MODE;
S2  Baseline:
      classify every row with CLASSIFY_V3
      export (id, status, classification, sent_at, marker flags) to before.csv
      compute SHA-256(before.csv)
      capture N0_LIVE, N0_REDACTED, N0_QUARANTINE, N0_NON_AUTH,
              N_SENT_AUTH_LIVE_BEFORE, N_SENT_AUTH_REDACTED_BEFORE,
              N_SENT_TOTAL_BEFORE, N_LAST_ERROR_TOKEN_BEFORE,
              N_TOKEN_DECODE_UNSAFE_BEFORE, N_TOTAL_BEFORE
S3  Redact every sent AUTH_LIVE row:
      subject := marker; body := marker; last_error := NULL;
      preserve id, clinic_id, kind, recipient_email, dedupe_key,
               attempts, sent_at, scheduled_at, status, timestamps
      capture N_REDACTED_THIS_RUN
S4  Delete every non-sent AUTH_LIVE row with status IN ('pending','failed');
      capture N_DELETED; never delete a sent row
S5  Do not touch NOT_AUTH_SENSITIVE, AUTH_REDACTED, quarantine or unknown-status rows.
S6  After-reads in the same transaction:
      export (id, status, classification, sent_at, marker flags) to after.csv
      compute SHA-256(after.csv)
      capture N_SENT_AUTH_LIVE_AFTER, N_SENT_AUTH_REDACTED_AFTER,
              N_SENT_TOTAL_AFTER, N_REMAIN_LIVE, N_REMAIN_REDACTED,
              N_REMAIN_QUARANTINE, N_UNCLASSIFIABLE,
              N_TOKEN_SCAN, N_TOKEN_SCAN_LAST_ERROR, N_TOKEN_DECODE_UNSAFE,
              N_NON_AUTH_MUTATED, N_TOTAL_AFTER
S7  Verify §5.3 identities and §5.4 row sets. Any failure → ROLLBACK.
S8  COMMIT only if every check holds.
S9  Independent read-only verification while quiesce is still held:
      re-read counts, verify hashes, confirm no new id and no quarantine change.
S10 Release quiesce only after the signed report is produced.
```

### 10.3 Count definitions (v3)

```text
N_TOKEN_SCAN := count(*) where D(subject)='TOKEN_PRESENT'
                        or D(body)='TOKEN_PRESENT'
                        or D(last_error)='TOKEN_PRESENT'
N_TOKEN_SCAN_LAST_ERROR := count(*) where D(last_error)='TOKEN_PRESENT'
N_TOKEN_DECODE_UNSAFE  := count(*) where any of D(subject),D(body),D(last_error)
                                  = 'UNSAFE_TO_DECODE'
N_LAST_ERROR_TOKEN_BEFORE := same as N_TOKEN_SCAN_LAST_ERROR before cleanup
N_NON_AUTH_MUTATED := NOT_AUTH_SENSITIVE rows whose subject, body, last_error,
                      status or sent_at changed
```

No row is excluded from the scan, including fully redacted rows. `N_TOKEN_SCAN` counts rows, not fields; a row with two token fields counts once. The marker must not self-match (NT-88, preserved). `N_TOKEN_DECODE_UNSAFE` must be 0 for activation; a non-zero value is a blocking quarantine, not a deletion trigger.

### 10.4 Required identities and checks

| Check | Requirement |
|---|---|
| `N_SENT_AUTH_LIVE_AFTER` | `= 0` |
| `N_SENT_AUTH_REDACTED_AFTER` | `= N_SENT_AUTH_REDACTED_BEFORE + N_SENT_AUTH_LIVE_BEFORE` |
| `N_SENT_TOTAL_AFTER` | `= N_SENT_TOTAL_BEFORE` |
| `N_REDACTED_THIS_RUN` | `= N_SENT_AUTH_LIVE_BEFORE` |
| `N_REMAIN_LIVE` | `= 0` |
| `N_REMAIN_REDACTED` | `= N_SENT_AUTH_REDACTED_AFTER` |
| `N_TOTAL_AFTER` | `= N_TOTAL_BEFORE − N_DELETED` |
| `N_NON_AUTH_MUTATED` | `= 0` |
| `N_TOKEN_SCAN` | `= 0` |
| `N_TOKEN_SCAN_LAST_ERROR` | `= 0` |
| `N_TOKEN_DECODE_UNSAFE` | `= 0` |
| `N_REMAIN_QUARANTINE` | `= 0` for activation; non-zero blocks |
| `N_UNCLASSIFIABLE` | `= 0` |
| Row-id sets | `S_L'=∅`; `S_R'=S_R ⊎ S_L`; `S_Q'=S_Q`; `S_N'=S_N`; `id(after)=id(before)−D` |
| Exports | two files, two SHA-256 hashes, both attached to the signed report |

`N0_REDACTED` from 0.9G is retained as `N_SENT_AUTH_REDACTED_BEFORE`; `N_REDACTED` is retained as `N_REDACTED_THIS_RUN`. The single `N_SENT_AUTH_BEFORE/AFTER` pair is retired.

### 10.5 Retry, rollback and split-run rules

- A failed check or statement → `ROLLBACK`; the next attempt recaptures the baseline. Counts are per run and never reused.
- If one transaction is impossible, only the owner-approved maintenance-mode variant in §5.5 is permitted, with the same lock, exports and independent verification.
- A second committed run is idempotent: `L=0`, `R'=R`, `N_REDACTED_THIS_RUN=0`, no row change. NT-112 checks this.
- Independent verification must run before quiesce is released; otherwise a blocked writer can invalidate the evidence.

---

## 11. Residuals, unresolved decisions and evidence limits

### 11.1 Detection residuals

| Residual | Honest statement |
|---|---|
| Non-percent encodings | HTML entities, base64/base64url, JSON `\u`, multipart, punycode, compression and encryption are outside the guarantee. A token in such a form may not be detected. |
| Depth bound | Triple-or-deeper encoding is quarantined only if a residual `%HH` remains after depth 2. A three-layer encoding that resolves to plain text without a residual escape is outside the guarantee; depth is intentionally bounded against recursion. |
| Truncation | `last_error` is application-truncated to 1,000 characters. A token split by truncation may lose its trigger; rotation (`OD-13`) is the true mitigation. |
| Provider transformation | A provider that re-encodes, strips or splits text can defeat any shape detector. The detector is a minimum set, not a proof of absence. |
| False positives | Benign text that looks like a token or path is treated as `AUTH_LIVE` (conservative). NT-103 checks ordinary percent text is not misclassified; other benign shapes may still be conservative. |
| Cross-field tokens | A token split across `subject`/`body`/`last_error` is not reassembled. |
| No semantic detection | A secret that matches no shape family (for example a bare opaque string with no label) is outside the guarantee. |

### 11.2 Proof residuals

| Residual | Honest statement |
|---|---|
| No live evidence | No row count, cohort, status value or constraint was read. Every numeric claim is a specification. `BLOCKED — OD-5`. |
| Assumed exclusivity | The identity assumes no sent row is inserted or deleted during the maintenance window. Quiesce plus the table lock enforce this; a split run without the lock is not approved. |
| Operator error | The run depends on the operator taking the lock and exporting before mutating. The signed report and independent verification are the control, not prevention. |
| Backup/restore | Backup and retention are 0.9F §4.4.1 prerequisites (`OD-5`); this document does not choose them. |
| Deployed schema drift | If the deployed constraint admits values the migration does not, G-4.21 fails and the run stops; it is not silently normalized. |

### 11.3 Status residuals

| Residual | Honest statement |
|---|---|
| Future statuses | `sending`/`retrying` remain unimplemented design proposals. Contract B's nine prerequisites are not met. |
| Current worker | `process_outbox` still selects `pending` with no kind or classifier filter. It is unchanged and remains disabled. |
| Python/migration parity | Source parity is `DOCUMENTED`; deployed parity is `BLOCKED — OD-5`. |
| Unknown deployed values | Whether any deployed row holds a value outside the three-value set is `NOT VERIFIED`. |

### 11.4 Unresolved owner decisions (no new OD)

| Item | State | Effect on 0.9H |
|---|---|---|
| `OD-4` | open | Encoding/retention policy for `last_error`; detector secures it while it exists |
| `OD-5` | open / blocking | All live catalog, count, cohort and cleanup evidence |
| `OD-7`, `OD-8`, `OD-9` | open | Unchanged; not touched by F4–F6 |
| `OD-13` | open / blocking | Rotation remains the true mitigation for a token ever written |
| `OD-16` | `NEEDS OWNER DECISION` | Separate from O11, non-blocking to O11 |
| `OD-17` | open | Worker role/DSN and dead-letter policy; unchanged |
| `OD-18` | open | Unchanged; not used by 0.9H |
| `OD-19` | unused | Not created, not renumbered |

No OD is created, reused or renumbered. `OD-1`–`OD-19` keep their recorded meanings.

---

## 12. Cross-document reconciliation and forward-reference map

The security-document set was searched for: `TOKEN_CONTENT_RE_V1`, `NT-86`, percent encoding, `%3F`, encoded delimiters, `N_SENT_AUTH_BEFORE`, `N_SENT_AUTH_AFTER`, `N0_REDACTED`, `sending`, `retrying`, non-sent cleanup, sent-row redaction, raw token scan, worker activation, `G-K`, `G-F`.

### 12.1 Forward-reference map

| Document | Statement / location | Status after 0.9H |
|---|---|---|
| 0.9G §5.4 step 1 / Appendix C | `KNOWN_STATUSES_V1` includes `sending`/`retrying` | **Superseded** by §6.2 `CURRENT_STATUSES_V1` |
| 0.9G §6.2 | Literal regex, claim of encoded-name/path coverage | Regex **retained** as literal matcher; coverage claim **superseded** by §4.3–§4.7 |
| 0.9G §6.2 / NT-86 | One encoded-URL case | **Extended** by NT-91–NT-104; NT-86 text unchanged and read through the detector |
| 0.9G §6.4–§6.5 | `sending`/`retrying` rows and conditional delete | **Superseded** by §6.2 Contract A and §6.3 Contract B |
| 0.9G §6.6 | `N_SENT_AUTH_BEFORE/AFTER` equality | **Withdrawn**; replaced by §5.3 four cohorts and `R' = R + L` |
| 0.9G §6.7 / 0.9F §4.5 | `N0_REDACTED`, `N_REDACTED` | **Renamed** to `N_SENT_AUTH_REDACTED_BEFORE` and `N_REDACTED_THIS_RUN`; the old sent equality is withdrawn (§5.3, §10.3) |
| 0.9G §6.7 | Direct `~ TOKEN_CONTENT_RE_V1` scan; old sent identity | **Superseded** by §8.2/§10.3 detector scan and §10.4 identities |
| 0.9G §8.1 C-7, C-19 | Three-field scan, proof counts | **Refined** by C-22–C-26; counts renamed in §10.3 |
| 0.9G §8.4 claim | `CLASSIFY_V2` exact eligibility | **Preserved**; `CLASSIFY_V3` adds detector semantics only (§8.3) |
| 0.9G §9 NT-86 | Encoded URL test | **Retained and extended**; not rewritten |
| 0.9G §10.2 `G-K` | Old sent identity, no unsafe count | **Superseded** by §8.7 |
| 0.9G §10.3 G-4.13–G-4.18 | Activation gates | **Preserved**; G-4.19–G-4.22 added (§8.6) |
| 0.9G §11.1 recipe | Four-value delete, no lock/cohort | **Superseded** by §10 |
| 0.9G §12.1 residual | `sending`/`retrying` note only | **Superseded** by §6.3 Contract B |
| 0.9G Appendix C | Four-value status sets, direct regex, old sent pair | **Superseded** by Appendix C v3 |
| 0.9F §4.2.1 / §4.3 / §4.5 / NT-46 / AC-OB-3 / Appendix C | Same literal-only detection, old sent counts, future-status predicate | **Superseded** for these topics by 0.9H §§4–6; 0.9F text unchanged |
| 0.9E §7.3 step 3 | Names `sending` in the outbox purge | **Read as historical**; current executable text is 0.9H §6.2. 0.9E unchanged |
| 0.9D §15.2 | Proposes `sending` and `worker_claim_outbox` | **Future-only reference**; not current (`OD` register unchanged) |
| `STAGE4_SECURITY_REMEDIATION.md` §29–§31 | 0.9F/0.9G entries | **Preserved**; §32 records 0.9H |
| `0_09` / `0_09A` | O11 and four prerequisites | **Unchanged**; 0.9H does not widen O11 |
| `STAGE4_SECURITY_REMEDIATION_DESIGN.md` | Separate future-status/claim design | **Reference only**; not adopted, not edited |

### 12.2 How to read superseded text

- 0.9C–0.9G are historical. They are not edited. Where this map says "superseded", the 0.9H rule governs for the topics in §3; elsewhere the earlier document survives.
- A reader who finds `N_SENT_AUTH_AFTER = N_SENT_AUTH_BEFORE` in 0.9F/0.9G must apply §5.3 instead.
- A reader who finds `status IN ('pending','sending','failed','retrying')` in 0.9D/0.9E/0.9F/0.9G must apply §6.2 instead for current execution.
- A reader who finds `subject ~ TOKEN_CONTENT_RE_V1` must apply §4.3/§4.6 instead.
- No earlier verdict is changed by this map: 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D–0.9G remain `READY FOR INDEPENDENT RE-REVIEW`.

### 12.3 Preservation check

`DOCUMENTED`: 0.9C–0.9G files are byte-identical to their pre-0.9H state (SHA-256 recomputed in §13.1). The tracker is append-only (§13.2). No prior decision, OD, verdict or gate is renumbered or removed.

---

## 13. Consistency results and final status

### 13.1 Documentary checks performed

These are text-level checks of this document and of file preservation. They are **not** tests, database checks or implementation checks.

| # | Check | Result |
|---|---|---|
| 1 | Both required deliverables exist; 0.9H is new and the tracker is the only tracked file modified | **DOCUMENTARY CHECK PASSED** |
| 2 | 0.9C–0.9F were not written during 0.9H (last write predates 0.9H); 0.9G SHA-256 matches the pre-edit value ending `…A1EE88` | **DOCUMENTARY CHECK PASSED** |
| 3 | Tracker remains append-only: §§1–§31 intact, one new §32, header and §0 updated additively | **DOCUMENTARY CHECK PASSED** |
| 4 | F4–F6 each appear with a normative rule and a change matrix row | **DOCUMENTARY CHECK PASSED** |
| 5 | `TOKEN_CONTENT_RE_V1` remains single-sourced in 0.9G §6.2; 0.9H references the identifier and does not define a divergent literal | **DOCUMENTARY CHECK PASSED** |
| 6 | Every new test NT-91–NT-120 carries `SPECIFIED — NOT EXECUTED`; no test is reported as passed | **DOCUMENTARY CHECK PASSED** |
| 7 | No new OD; `OD-1`–`OD-19` keep their meanings | **DOCUMENTARY CHECK PASSED** |
| 8 | No claim of live database, catalog, cleanup, decoder or test evidence appears | **DOCUMENTARY CHECK PASSED** |
| 9 | 0.9H contains no placeholder, unresolved marker or template token | **DOCUMENTARY CHECK PASSED** |
| 10 | Final status line matches exactly one permitted status | **DOCUMENTARY CHECK PASSED** |

SHA-256 values observed at completion (the 0.9H file is not listed because a file cannot contain its own stable hash):

| Artifact | SHA-256 | Last write |
|---|---|---|
| 0.9C gate (`SR02_PHASE1_INDEPENDENT_GATE_0_9C.md`) | `a472f601ac46d4230eaffd89ea277e9dd6def4b4026a7218fb0a08df8e1b59f1` | 2026-11-10 13:51:18 |
| 0.9D | `b8d4a3249bb1c1623602c76c718fb0527d2488e54adcd539875e9e4b68cfb399` | 2026-11-12 08:58:42 |
| 0.9E | `3cc9bf6e64e19c5c4c13436bdd4f7cb3e602b2a0df9fe12f8b1b2ef5c48b0051` | 2026-11-12 19:00:29 |
| 0.9F | `c6521cbc2a33b59ae2c5edfdd1775deecd8514fb886f3e95b95332960693048d` | 2026-11-12 20:18:11 |
| 0.9G | `2a05708224d1ea01810b770a8dafd40b71a8b275e03cb588382e02f359a1ee88` | 2026-11-12 20:40:25 |

The 0.9G value matches the pre-edit hash in §2.1 exactly. The earlier four files were never opened for writing in this correction; their last-write times precede 0.9H. These are file-preservation observations, not a substitute for independent review.

### 13.2 Tracker append-only statement

Tracker §32 is appended after §31. Existing bytes are preserved, including the absence of a trailing newline before the append. The header gains one §32 mention and §0 gains one 0.9H row; neither removes or rewrites an earlier row. The 0.9C `NOT READY` row and the 0.9D–0.9G `READY` rows are unchanged. No commit, tag, push or merge is performed.

### 13.3 Final status

**Artifact status:** `0.9H DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`.

This status means only that the three findings F4, F5 and F6 have a normative documentary correction and that the documentary checks in §13.1 passed. It does **not** mean: independent approval; implementation readiness; that any test was executed; that any database was inspected or cleaned; that G2, G-K or G-F closed; that worker activation is authorized; that Phase 1 is authorized; or that the system is production-ready.

Phase 1 remains **unauthorized**. G2 remains **`PARTIAL`**. Worker activation remains **disabled**. O10 and O12 remain `PENDING` and G2-only. `OD-5` remains blocking for all live evidence.

---

## Appendix A — 0.9G anchors superseded by 0.9H

| 0.9G anchor | 0.9G content | 0.9H replacement |
|---|---|---|
| §5.4 step 1 | Unknown status = not in five-value set | §8.2 step 1; `CURRENT_STATUSES_V1` three values |
| §6.2 | Literal regex + claim of encoded coverage | §4.2–§4.3; regex retained as literal matcher, detector added |
| §6.2 req. 2 | Encoded names/paths claimed | §4.5–§4.7; enumerated coverage and explicit limits |
| §6.4 | `sending`/`retrying` lifecycle rows | §6.2–§6.3; current vs future |
| §6.5 | Conditional non-sent list | §6.2; exactly `pending|failed` |
| §6.6 | Sent before/after equality | §5.2–§5.3; four cohorts |
| §6.7 | Direct regex scan + old identity | §8.2, §10.3–§10.4 |
| §8.1 C-4/C-6/C-7/C-19 | Delete/proof/`last_error` controls | §8.1; refined and C-22–C-26 added |
| §8.2 claim | `CLASSIFY_V2` predicate | §8.3; same semantics, `CLASSIFY_V3` |
| §9 NT-86 | Single encoded-URL test | §9.1; retained and extended by NT-91–NT-104 |
| §10.2 `G-K` | Old identities, no unsafe count | §8.7; four cohorts, unsafe count, row sets |
| §10.3 gates | G-4.13–G-4.18 | §8.6; G-4.19–G-4.22 added |
| §11.1 recipe | Four-value delete, no lock | §10; locked transaction and cohorts |
| §12.1 residual | `sending`/`retrying` note only | §6.3; contract separation |
| Appendix C | Four-value sets, direct regex, old pair | Appendix C v3 |

## Appendix B — Questions for the independent reviewer

1. Is bounded canonical decoding (Option A) with a two-pass limit, strict UTF-8, NUL rejection and residual-escape quarantine sufficient for F4, given the explicit coverage limits in §4.7?
2. Is the detector the sole token predicate in every executable path, with direct `~ TOKEN_CONTENT_RE_V1` treated as a defect (NT-104)?
3. Are the four sent cohorts disjoint, and is `N_SENT_AUTH_REDACTED_AFTER = N_SENT_AUTH_REDACTED_BEFORE + N_SENT_AUTH_LIVE_BEFORE` with `N_SENT_AUTH_LIVE_AFTER = 0` mathematically valid for all ten fixtures?
4. Does the row-id set algebra in §5.4 prove which rows moved, beyond aggregate counts?
5. Are the isolation level, table lock, quiesce, retry and split-run rules sufficient to exclude concurrent modification from the proof?
6. Is Contract A consistent with `OutboxStatus`, `enum_column`, the initial migration and `process_outbox`, and is the live-catalog claim correctly marked `BLOCKED — OD-5`?
7. Is Contract B sufficiently separated from current execution, with all nine prerequisites recorded?
8. Is every new test correctly `SPECIFIED — NOT EXECUTED`, and is any statement in 0.9H an unearned evidence claim?
9. Are 0.9C–0.9G preserved byte-for-byte and is the tracker update append-only?
10. Does any 0.9H statement reopen an O1–O9/O11/`D-Q2`/`D-Q5` decision or create an owner decision it may not make?

## Appendix C — Outbox skeleton v3 (non-executable)

This skeleton is documentation. It is not valid SQL for execution, has not been parsed by PostgreSQL, contains no live DDL and must not be applied. It shows names and shapes only.

```text
-- CURRENT, SOURCE-DERIVED STATUS CONTRACT (Contract A)
CURRENT_STATUSES_V1 := ('pending', 'sent', 'failed')
CURRENT_NON_SENT_V1 := ('pending', 'failed')
CURRENT_SENT_V1     := ('sent')

-- FUTURE ONLY (Contract B); must not appear in any current predicate
FUTURE_STATUSES_PROPOSED := ('sending', 'retrying')

-- ONE CANONICAL DETECTOR (specification; not created by this document)
app_private.detect_token_content_v1(p_field text) RETURNS text
  -- 'TOKEN_PRESENT' | 'TOKEN_ABSENT' | 'UNSAFE_TO_DECODE'
  -- literal scan with TOKEN_CONTENT_RE_V1 (single source: 0.9G §6.2)
  -- at most two strict percent-decode passes
  -- malformed / invalid UTF-8 / NUL / residual escape -> 'UNSAFE_TO_DECODE'
  -- never stores or returns decoded text

-- ONE CANONICAL CLASSIFIER (v3; six inputs)
app_private.classify_outbox_row(
  p_status text, p_kind text, p_subject text,
  p_body text, p_last_error text, p_sent_at timestamptz
) RETURNS text
  -- AUTH_LIVE | AUTH_REDACTED | NOT_AUTH_SENSITIVE
  -- QUARANTINE_UNKNOWN_STATUS | QUARANTINE_INVALID_MARKER
  -- QUARANTINE_UNCLASSIFIABLE
  -- precedence per §8.2

-- CLEANUP DECISIONS (specification)
sent  + AUTH_LIVE              -> redact subject/body to marker; last_error := NULL
pending|failed + AUTH_LIVE     -> delete
sent  + AUTH_REDACTED          -> no change
any   + NOT_AUTH_SENSITIVE     -> no change
any   + QUARANTINE_*           -> no change; blocks activation
any unknown/future status      -> QUARANTINE_UNKNOWN_STATUS; no change

-- CLAIM (semantics unchanged; classifier v3)
app.worker_claim_outbox(p_limit integer) RETURNS TABLE(...)
  WHERE status = 'pending'
    AND scheduled_at <= now()
    AND kind = ANY (ALLOWLIST_V1)
    AND classify_outbox_row(...) IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'
    AND subject/body/last_error IS DISTINCT FROM marker
  ORDER BY scheduled_at, id
  FOR UPDATE SKIP LOCKED
  LIMIT p_limit

-- PROOF (v3)
N_SENT_AUTH_LIVE_AFTER        = 0
N_SENT_AUTH_REDACTED_AFTER    = N_SENT_AUTH_REDACTED_BEFORE + N_SENT_AUTH_LIVE_BEFORE
N_SENT_TOTAL_AFTER            = N_SENT_TOTAL_BEFORE
N_REDACTED_THIS_RUN           = N_SENT_AUTH_LIVE_BEFORE
N_REMAIN_LIVE                 = 0
N_REMAIN_REDACTED             = N_SENT_AUTH_REDACTED_AFTER
N_TOTAL_AFTER                 = N_TOTAL_BEFORE - N_DELETED
N_NON_AUTH_MUTATED            = 0
N_TOKEN_SCAN                  = 0
N_TOKEN_SCAN_LAST_ERROR       = 0
N_TOKEN_DECODE_UNSAFE         = 0
N_REMAIN_QUARANTINE           = 0        -- activation requirement
N_UNCLASSIFIABLE              = 0
S_L' = empty; S_R' = S_R union S_L; S_Q' = S_Q; S_N' = S_N
id(after) = id(before) - D
```

End of 0.9H.




