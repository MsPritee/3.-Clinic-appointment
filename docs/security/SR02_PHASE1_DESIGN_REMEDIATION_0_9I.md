# SR-02 Phase 1 — Malformed-Encoding Semantics and Row-Identity Evidence Correction 0.9I

**Date:** 2026-11-13
**Document class:** Design/documentation correction only; input to independent re-review. No implementation.
**Status:** Documentation only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, deployment, commit, tag, push or merge was performed or changed. No database was contacted. No SQL, Alembic, pytest or any other database-touching command was executed. No container was started. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**. O10 and O12 remain `PENDING` and G2-only. Worker activation remains **disabled**. `OD-5` remains **`BLOCKED`** for every live database fact.
**Artifact under correction:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md`. 0.9H is **not** edited or rewritten. This document states each correction and anchors it to the exact 0.9H text it supersedes. Where 0.9H and this document differ on F7 or F8, this document governs; 0.9H governs everywhere else. The valid F4–F6 corrections in 0.9H are preserved.
**Historical verdicts preserved:** 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D remains `DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9E remains `0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9F remains `0.9F DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9G remains `0.9G DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9H remains `0.9H DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`. None is rewritten, upgraded or downgraded here.
**Review outcome addressed:** the Phase 0.9I authorization prompt records two findings from the independent review of 0.9H: F7, the malformed-percent detector semantics contradict the detector algorithm and NT-98; and F8, the row-identity evidence export is too small to verify the per-row invariants that 0.9H promises and has no complete, privacy-conscious evidence contract. No separate 0.9H review artifact exists in the working tree at correction time. This document does not invent review evidence and does not claim that any reviewer has re-reviewed it.
**Final status:** **`0.9I DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`** (see §11.3). This is a documentation-review status only. It is not independent approval, implementation readiness, a test result, G2 closure, Stage 5 authorization, Phase 1 authorization or production readiness.

## Status vocabulary

| Tag | Meaning in this document |
|---|---|
| **VERIFIED IN SOURCE** | Read directly from the working tree at correction time. |
| **VERIFIED IN 0.9H** (or 0.9G/0.9F/0.9C) | Read directly from the named prior artifact. |
| **VERIFIED IN MIGRATION SOURCE** | Read from the Alembic revision file; it is source evidence about intended DDL, **not** live-catalog evidence. |
| **PROPOSED** | A design mechanism specified by this correction; not implemented and not approved. |
| **DOCUMENTED** | A rule or acceptance criterion is written here; it is not evidence that a mechanism exists. |
| **DOCUMENTARY CHECK PASSED** | A text-level check of this document or of the preservation of another document passed. It is not a test, not a database check and not an implementation check. |
| **SPECIFIED — NOT EXECUTED** | A test or check is fully specified (fixture, operation, expected result, evidence) but has not been run. This is the **only** status any test may carry in this document. |
| **BLOCKED** | Cannot be assessed or executed without an owner authorization or external evidence (currently `OD-5`). |
| **NEEDS OWNER DECISION** | A product, governance or operations choice that this document may not make. |
| **NOT VERIFIED** | A fact that could not be established from the inspected tree and documents, and is not covered by a specific authorization blocker. |
| **MEETS CONTRACT / FAILS CONTRACT** | The disposition of an evidence set against the `ROW_EVIDENCE_V1` checks. This is an evidence-verification result, not a test result and not a claim that any code ran. |
| **SUPERSEDED** | 0.9H text that 0.9I replaces for F7 or F8 only. The 0.9H file remains byte-for-byte unchanged; the supersession is recorded here and in §10. |

No row in this document is marked "passed", "green", "runtime-verified" or "verified at runtime". For tests and checks, the only permitted status values are `DOCUMENTED`, `DOCUMENTARY CHECK PASSED`, `SPECIFIED — NOT EXECUTED`, `BLOCKED` and `NOT VERIFIED`. The other tags are evidence or disposition classes; they never substitute for a test result. The words "proof" and "prove" refer to a documented argument or a specified evidence set, never to an executed test.

---

## 0. Executive summary

The independent review of 0.9H identified two remaining defects in the outbox remediation. 0.9I corrects them **in text** and preserves every valid 0.9H F4–F6 correction:

| # | Finding | Correction | Sections |
|---|---|---|---|
| **F7** | The detector returns `TOKEN_ABSENT` when the field has no well-formed `%HH`, but NT-98 and coverage row 10 expect `%A`, a trailing `%` and `%ZZ` to return `UNSAFE_TO_DECODE`. Those inputs have no trigger. The three texts cannot all be true. | One deterministic percent-class definition. Malformed escapes with **no** well-formed `%HH` are ordinary percent text and resolve to `TOKEN_ABSENT` after the literal scan. Mixed valid-and-malformed escapes resolve to `UNSAFE_TO_DECODE`. Valid-only escapes are strictly decoded; invalid UTF-8, NUL and residual escapes after depth 2 remain `UNSAFE_TO_DECODE`. NT-98 is corrected to mixed-only; NT-121–NT-124 are added. All consumers and Appendix C use the same semantics. | §4, §6, §7, §9 NT-98/NT-121–NT-124, §8, Appendix C |
| **F8** | 0.9H's baseline export is only `(id, status, classification, sent_at)`, but §5.4 requires per-row checks of `subject`, `body`, `last_error` and all other audit fields. A hash of that export cannot verify the promised comparisons, and the export has no privacy or canonicalization contract. | A complete `ROW_EVIDENCE_V1` record per row, with stable row id, status, classification, `sent_at`, domain-separated SHA-256 fingerprints of `subject`, `body` and `last_error`, explicit marker-equality and `last_error IS NULL` booleans, detector tri-states, an audit-metadata fingerprint and a record fingerprint. Canonical length-prefixed encoding, explicit NULL representation, fixed field order, versioning, collision assumptions, capture/hash/retention rules and independent verification are specified. No raw token or token-bearing content is exported. | §5, §6, §7, §9 NT-105–NT-114/NT-125–NT-131, §8, Appendix C |

**What did not change.** 0.9H's F4 bounded-decoding decision, `CLASSIFY_V3`, the four disjoint sent cohorts, the count identities, Contract A (`pending|sent|failed`), Contract B future-only (`sending|retrying`), the exact-eligibility worker gate, `AUTH_KIND_RE_V1`, the exact non-auth allowlist, the `last_error` inclusion, sent-row redaction (never deletion), quarantine, G-4.1–G-4.22, G-J/G-K, DST work, O11 reconciliation, historical verdicts and the owner-decision register are preserved. No OD is created, renumbered, reused or silently closed. `TOKEN_CONTENT_RE_V1` remains single-sourced in 0.9G §6.2 and is not restated as a divergent literal.

**What this document is not.** It is not implementation, not a cleanup, not a test run and not evidence that any row was decoded, deleted, redacted, fingerprinted or quarantined. Actual deployed status values, column type, constraints, row counts and content are `BLOCKED` (`OD-5`). Worker activation remains `BLOCKED`.

### 0.1 Deliverable map

| Required deliverable | Where |
|---|---|
| Repository inspection and Git state | §2 |
| Two-finding correction matrix | §3 |
| F7 precise percent classes, detector v4 and policy decision | §4 |
| F8 complete evidence record, canonical encoding and proof mapping | §5 |
| Change matrix against 0.9H | §6 |
| Consolidated controls, classifier impact, acceptance and gates | §7 |
| Verification plan v4 (capture, hashes, retention, independent verification) | §8 |
| Updated test matrix (NT-98, NT-121–NT-131, amended NT-105–NT-114) | §4.8, §5.8 |
| Residuals, unresolved items and evidence limits | §9 |
| Cross-document forward-reference map | §10 |
| Consistency results and final status | §11 |
| 0.9H anchors superseded | Appendix A |
| Review questions | Appendix B |
| Outbox detector and evidence skeleton v4 (non-executable) | Appendix C |

---

## 1. Scope, authority and method

### 1.1 Objective

Correct the two findings from the independent review of 0.9H:

1. **F7 — malformed-percent semantics.** Define a deterministic distinction between ordinary percent text, a valid percent-encoded sequence, a malformed percent escape and a mixed value; decide the disposition of malformed-only text; make the detector, classifier, inventory, cleanup, raw scan, worker claim, tests and Appendix C agree.
2. **F8 — row-identity evidence.** Define a complete, privacy-conscious evidence record that can verify every per-row invariant in 0.9H §5.4, including a live sent row becoming redacted, a pre-existing redacted row remaining unchanged, quarantine and non-auth rows remaining unchanged, non-sent live rows being deleted, and no unexpected row appearing or disappearing.

### 1.2 Non-negotiable constraints

1. **Documentation only.** No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, container or deployment is changed or executed.
2. **Preserve history.** 0.9H and every earlier historical document remain byte-for-byte unchanged. 0.9I is a new artifact. The tracker is append-only; only the header and §0 receive additive mentions, and §33 is appended after §32.
3. **Preserve valid decisions.** The F4–F6 corrections, O1–O9/O11, `D-Q2`, `D-Q5`, O11's four prerequisites, `G2 = PARTIAL`, `O10/O12 = PENDING`, Phase 1 unauthorized and worker activation disabled are preserved. `OD-5` remains blocking.
4. **No reinterpretation.** No owner decision is created, renumbered, reused or closed. No approval is invented. This document does not move G2 or authorize Phase 1.
5. **No false evidence.** No test is "passed". No catalog fact is asserted. Every live database-dependent claim is `BLOCKED` (`OD-5`). A documentary check is not a test. A specified test is not an executed test.
6. **No coverage claim.** The detector remains a minimum detection set, not a proof of universal token detection. Rotation (`OD-13`) remains the only true mitigation for a token that was ever written.

### 1.3 Method

1. Read 0.9H in full, with particular attention to §4.3, §4.5, §4.8, §5.4, §9 NT-98/NT-105–NT-114, §10.2, §10.4 and Appendix C.
2. Read 0.9G §6.2 for the single-sourced `TOKEN_CONTENT_RE_V1`, 0.9F for the detector/count origins and 0.9C for the OD register and historical verdict.
3. Re-read the actual source model, enum, type helper and initial migration. Do not infer deployed schema from a Python enum.
4. Re-read the tracker header, §0 and §§29–32. Do not trust prior documentary-check claims as independent proof of repository state.
5. Define F7 and F8 normatively, map every changed 0.9H anchor, add tests, update the verification plan and Appendix C, then validate the document and the tracker append.

### 1.4 What this document does not do

- It does not edit 0.9H, 0.9G, 0.9F, 0.9E, 0.9D or 0.9C.
- It does not authorize implementation, `OD-5` baseline capture, a cleanup, a migration, a credential change or a deployment.
- It does not close G2 or move any gate.
- It does not decide `OD-4`, `OD-7`, `OD-8`, `OD-9`, `OD-13`, `OD-16`, `OD-17` or `OD-18`.
- It does not claim that any decoder, classifier, evidence generator or verifier exists.

---

## 2. Source and revision basis (inspection report)

### 2.1 Pre-edit Git state

| Item | Observed |
|---|---|
| Branch | `main` |
| HEAD | `6bb269f89923868b0564595c143c7f6b0c731d8d` (`first commit`) |
| Working tree before 0.9I | Tracker `M`; `0_08B`, `0_08C`, `0_09`, `0_09A_OWNER_GUIDE`, 0.9B, 0.9D–0.9H, the 0.9C gate and the Phase 1 pre-implementation gate untracked; no backend change |
| Backend tracked changes | None (`git status --porcelain=v1 -- backend` empty) |
| 0.9H | 97,704 bytes; 1,193 lines; SHA-256 `5f4097e80c2065ec31cad05bbdb8139590a1fb99e49f36e55f3bfe4fff8a68e2`; last write 2026-11-13 18:21:29 |
| Tracker before 0.9I | 158,944 bytes; SHA-256 `c0025a4ceee358b26f9c8d926cc2c78bab0a48da8fc4983723435c2f3bc8fa89`; LF-only; no BOM; no CR; last byte `.`; no trailing newline |
| 0.9C gate | SHA-256 `a472f601ac46d4230eaffd89ea277e9dd6def4b4026a7218fb0a08df8e1b59f1` |
| 0.9D | SHA-256 `b8d4a3249bb1c1623602c76c718fb0527d2488e54adcd539875e9e4b68cfb399` |
| 0.9E | SHA-256 `3cc9bf6e64e19c5c4c13436bdd4f7cb3e602b2a0df9fe12f8b1b2ef5c48b0051` |
| 0.9F | SHA-256 `c6521cbc2a33b59ae2c5edfdd1775deecd8514fb886f3e95b95332960693048d` |
| 0.9G | SHA-256 `2a05708224d1ea01810b770a8dafd40b71a8b275e03cb588382e02f359a1ee88` |

These are observations of the actual tree at correction time. Prior documentary-check claims were not treated as independent proof; the files and Git state were re-read. No commit, tag, push or merge was performed.

### 2.2 Artifacts and source read

| Artifact / source | Use in 0.9I |
|---|---|
| `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md` | Artifact under correction; §4.3, §4.5, §4.8, §5.4, §9.1–§9.2, §10.2, §10.4, §8.6–§8.7, Appendix C |
| `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` | Single-sourced `TOKEN_CONTENT_RE_V1` §6.2; prior classifier and worker-gate context |
| `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` | Detector and count origins; historical statements that 0.9H already superseded |
| `docs/security/SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | OD register, `OD-5`, historical verdict, O11/O10/O12 context |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Header, §0, §§29–32; append-only target for §33 |
| `backend/app/models/platform.py` | `NotificationOutbox` columns and nullability |
| `backend/app/models/enums.py` | `OutboxStatus` |
| `backend/app/db/types.py` | `enum_column` |
| `backend/alembic/versions/a39c3680c0c7_initial_schema.py` | Outbox DDL intent |
| `backend/app/services/notifications.py` | Worker status transitions, read-only context |

### 2.3 Source facts confirmed

`VERIFIED IN SOURCE`:

- `NotificationOutbox` is at `backend/app/models/platform.py:47-73`.
- Columns: `id` (UUID primary key), `clinic_id` (UUID, nullable), `kind` (`String(60)`, not null), `recipient_email` (`String(320)`, not null), `subject` (`String(200)`, not null), `body` (`Text`, not null), `scheduled_at` (`timestamptz`, not null), `status` (non-native enum, not null), `attempts` (`Integer`, not null), `last_error` (`Text`, nullable), `dedupe_key` (`String(160)`, not null, unique), `sent_at` (`timestamptz`, nullable), `created_at` (`timestamptz`, not null).
- There is **no** `updated_at` column on `notification_outbox`. This matters for F8: the evidence cannot rely on an `updated_at` audit field.
- `OutboxStatus` at `backend/app/models/enums.py:84-87` is exactly `pending`, `sent`, `failed`.
- `enum_column` at `backend/app/db/types.py:9-17` uses `native_enum=False`, `length=40`, `create_constraint=True`, `validate_strings=True`.
- The initial migration at `backend/alembic/versions/a39c3680c0c7_initial_schema.py:403-452` creates the outbox table; the status column at lines 415-427 is a bounded character column with a three-value check and `native_enum=False`. No later revision alters the status column, type or constraint.

`VERIFIED IN MIGRATION SOURCE`, not live-catalog evidence: the migration is source intent. The deployed column type, length, constraint text, labels and actual row values are **`BLOCKED — OD-5`**. A Python enum is not evidence about the deployed database. No database was contacted.

### 2.4 F7 contradiction confirmed in 0.9H

`VERIFIED IN 0.9H`:

- §4.3 rule 2 says decoding is attempted only when the field contains at least one `%HH`; a field with no well-formed escape (for example `50% off`) is scanned literally and is not treated as malformed.
- §4.3 rule 3 says that once triggered, every `%` must be followed by exactly two hexadecimal digits; a `%` followed by fewer than two characters or a non-hex character is `MALFORMED_ESCAPE`.
- §4.3's algorithm returns `TOKEN_ABSENT` when `field does not contain at least one well-formed %HH`.
- NT-98 expects `%3Ftoken%3G`, `%A`, a trailing `%` and `%ZZ` to produce `MALFORMED_ESCAPE` and `UNSAFE_TO_DECODE`.
- §4.5 coverage row 10 groups `%3Ftoken%3G`, `%A` and `%` together as "malformed encoded input ... with encoding evidence".

`%A`, a bare `%` and `%ZZ` contain no well-formed `%HH`. Under rule 2 and the algorithm they are `TOKEN_ABSENT`. Under NT-98 and row 10 they are `UNSAFE_TO_DECODE`. The three texts disagree. That is F7.

### 2.5 F8 evidence gap confirmed in 0.9H

`VERIFIED IN 0.9H`:

- §5.4 step 1 says the before/after cohort export contains `(id, status, classification, sent_at)`.
- §5.4 step 3 requires per-row checks of `subject` and `body` exactly equal to the marker, `last_error IS NULL`, and "all other audit fields unchanged".
- §10.2 writes `(id, status, classification, sent_at, marker flags)` to `before.csv` and `after.csv`.
- Appendix C has no evidence record, no canonical encoding, no `last_error` check, no audit-metadata fingerprint and no privacy rule.

The export does not contain `subject`, `body`, `last_error` or the other audit fields, and does not contain enough committed information to verify them. A SHA-256 of this export is a hash of an incomplete export. It cannot prove the §5.4 comparisons, and it has no rule preventing raw token-bearing content from being exported if someone "fixes" it by adding raw fields. That is F8.

### 2.6 Evidence classes and limits

`DOCUMENTED`:

- Source facts in §2.3 are documentary/source observations, not live database evidence.
- The F7 decision is a design rule. Its behavior in the target PostgreSQL is `NOT VERIFIED` because no decoder exists and no test was executed.
- The F8 evidence contract is a design rule. No evidence file, fingerprint, manifest or signature exists.
- Every live count, cohort, status value, constraint, row and token is `BLOCKED — OD-5`.
- No claim in this document is a test result. Every test row is `SPECIFIED — NOT EXECUTED`.

---

## 3. The two findings and their disposition

### 3.1 Disposition vocabulary

| Disposition | Meaning |
|---|---|
| **CORRECTED** | The normative text now resolves the finding without contradiction. |
| **CORRECTED — EVIDENCE REMAINS BLOCKED** | The rule is complete in text, but confirming evidence requires `OD-5` or an implementation that does not exist. |
| **PRESERVED** | A valid 0.9H decision is carried forward unchanged. |
| **SUPERSEDED (0.9H)** | The named 0.9H statement is replaced for F7 or F8 only; the 0.9H file is not edited. |

### 3.2 Correction matrix

| Finding | 0.9H defect | 0.9I correction | Disposition |
|---|---|---|---|
| **F7** | Algorithm/rule 2 says no `%HH` trigger → `TOKEN_ABSENT`; rule 3 and NT-98 say `%A`, `%`, `%ZZ` → `UNSAFE`; coverage row 10 conflates malformed-only with mixed. Three texts disagree. | Deterministic field classes; malformed-only is ordinary text (`TOKEN_ABSENT` after literal scan); mixed valid+malformed is `UNSAFE_TO_DECODE`; valid-only is strictly decoded; invalid UTF-8/NUL/residual remain `UNSAFE`. NT-98 corrected to mixed-only; NT-121–NT-124 added; all consumers and Appendix C aligned. | **CORRECTED** |
| **F8** | Export is `(id, status, classification, sent_at)` plus marker flags, but §5.4 checks `subject`, `body`, `last_error` and all other audit fields. No privacy or canonicalization contract. | Complete `ROW_EVIDENCE_V1` record with fingerprints, marker booleans, NULL boolean, detector tri-states, audit fingerprint and record fingerprint; canonical length-prefixed SHA-256 encoding; explicit NULL/empty distinction; capture/hash/retention/independent-verification rules; no raw token/PII. NT-105–NT-114 amended; NT-125–NT-131 added. | **CORRECTED — EVIDENCE REMAINS BLOCKED** |

### 3.3 What 0.9H got right and 0.9I preserves

- **F4:** one canonical detector, bounded two-pass strict decoding, literal scan first, decoded text never stored, all consumers share the detector, `TOKEN_CONTENT_RE_V1` single-sourced in 0.9G §6.2.
- **F5:** four disjoint sent cohorts, valid count identities, row-id set algebra, locked maintenance transaction, ten fixtures.
- **F6:** Contract A current status set `pending|sent|failed`; non-sent cleanup `pending|failed`; unknown status quarantine; Contract B future-only `sending|retrying` behind nine prerequisites.
- `CLASSIFY_V3`, `AUTH_KIND_RE_V1`, exact non-auth allowlist, exact-eligibility worker gate, `last_error` inclusion, sent-row redaction (never deletion), quarantine, G-4.19–G-4.22, G-J/G-K, DST work, O11 reconciliation and the historical verdicts.

### 3.4 What 0.9I does not attempt

- It does not reopen F4–F6 or any unrelated architecture.
- It does not decide whether encoded content should be decoded at ingest (`OD-4`) or whether tokens should be rotated (`OD-13`).
- It does not choose a retention period, a signature algorithm implementation or a database account.
- It does not create, renumber, reuse or close an OD.
- It does not authorize implementation, a database connection, a cleanup, a test run or a deployment.

---

## 4. F7 — malformed-percent semantics

### 4.1 What 0.9H said, and why it is contradictory

0.9H §4.3 gives a detector with two incompatible readings:

1. The **trigger** reading: decoding is attempted only when at least one well-formed `%HH` exists. With no trigger, the field is ordinary and `TOKEN_ABSENT`.
2. The **strictness** reading: once any trigger exists, every `%` must be followed by two hex digits; any malformed `%` is `UNSAFE_TO_DECODE`.

Both readings are individually defensible. They cannot both apply to `%A`, `%` and `%ZZ`, because those values contain no trigger. 0.9H NT-98 and §4.5 row 10 nevertheless expect `UNSAFE_TO_DECODE` for them. The contradiction is not a wording issue: an implementer cannot satisfy the algorithm, NT-98 and row 10 at the same time.

0.9I resolves it by separating **field-level percent class** from **escape-level validity**:

- At the **escape** level, a `%` is either a valid `%HH` escape or a malformed escape.
- At the **field** level, a value has either at least one valid escape or none. That trigger decides whether decoding is attempted.
- A field with no valid escape is **ordinary percent text**, even if it contains malformed `%` characters. It is not an encoding attempt under the detector's decoding model.
- A field with at least one valid escape and at least one malformed escape is **mixed** and fails closed.
- A field with only valid escapes is **valid-only** and is strictly decoded.

This distinction is deterministic, explainable and compatible with both ordinary text and fail-closed decoding. It is developed formally below.

### 4.2 Precise definitions

Let `x` be the exact stored PostgreSQL `text` value. No normalization, case folding, Unicode normalization or trimming is applied before classification. Let `x[i]` be the character at zero-based position `i` over the Unicode scalar sequence of `x`; `%` and the hexadecimal digits are ASCII, so no ambiguity arises.

```text
is_hex(c)      := c in [0-9A-Fa-f]
PCT(x)         := { i | x[i] = '%' }
WF(x)          := { i in PCT(x) | i + 2 < len(x)
                               and is_hex(x[i+1])
                               and is_hex(x[i+2]) }
MF(x)          := PCT(x) \ WF(x)
has_wf(x)      := WF(x) is not empty
has_mf(x)      := MF(x) is not empty
```

Definitions:

1. **Valid percent escape.** A `%` at position `i` is a valid percent escape iff `i ∈ WF(x)`: it is followed by exactly two hexadecimal digits. The escape consumes `%` and the two digits. The escape is **not** re-scanned as part of a later escape in the same pass. `%3f` and `%3F` are equivalent; mixed-case hex is valid.
2. **Valid percent-encoded sequence.** A maximal run of one or more adjacent valid escapes, for example `%74%6F%6B%65%6E`. Adjacency means the next `%` starts immediately after the previous two hex digits. A sequence may be a single escape.
3. **Malformed percent escape.** A `%` at a position in `MF(x)`: it is followed by fewer than two characters, or by a character that is not a hexadecimal digit, or it is the final character. Examples: the `%` in `%A`, `%ZZ`, `%`, `50% off`, `%GG`, `%A%`; the second `%` in `%%41`; the trailing `%` in `100%25%`.
4. **Ordinary percent text.** A field with no valid percent escape: `not has_wf(x)`. This includes a field with no `%` at all, a field with only malformed escapes, and a field with both. Ordinary text is not an encoding attempt under the detector's model.
5. **Malformed-only text.** A field with at least one malformed escape and no valid escape: `has_mf(x) and not has_wf(x)`. This is a subset of ordinary percent text. `%`, `%A`, `%ZZ`, `%GG`, `%%`, `%A%`, `50% off` and `100% complete` are malformed-only or have no `%`; all are ordinary.
6. **Valid-only text.** A field with at least one valid escape and no malformed escape: `has_wf(x) and not has_mf(x)`. `100%25`, `%41%42%43`, `%3Ftoken%3D...` and `%25253Ftoken%25253D...` are valid-only at the field level.
7. **Mixed valid and malformed.** A field with at least one valid escape and at least one malformed escape: `has_wf(x) and has_mf(x)`. `%3Ftoken%3G`, `%3Ftoken%3Dvalue%`, `100%25%`, `%%41` and `%41%` are mixed.
8. **Exhaustiveness.** For any field, exactly one of these three holds: ordinary (`not has_wf`), valid-only (`has_wf and not has_mf`), or mixed (`has_wf and has_mf`). The classes are mutually exclusive and exhaustive. There is no fourth class.
9. **NULL.** SQL `NULL` is not text. The detector returns `TOKEN_ABSENT` for `NULL` before any percent analysis, matching 0.9H.
10. **No implicit decoding.** Ordinary text is not decoded. A malformed escape is never silently dropped, repaired or treated as a literal character during a decode pass. Mixed text is not partially decoded; it fails closed.
11. **`%25`.** `%25` is a valid escape for a literal percent sign. It does not create a new trigger by itself beyond the trigger already present. A pass decodes left-to-right and does not re-scan decoded `%` as an escape in the same pass. `100%25` decodes to `100%` in one pass; the decoded `%` is ordinary because it has no following `%HH`.
12. **`%00`.** `%00` is a valid escape at the field level, but decodes to a NUL byte. It is `NUL_BYTE` and `UNSAFE_TO_DECODE`. PostgreSQL `text` cannot retain NUL; accepting it would invite truncation or smuggling.
13. **UTF-8.** Decoded bytes must be strict UTF-8. Invalid sequences, overlong encodings, surrogates and code points above U+10FFFF are `INVALID_UTF8` and `UNSAFE_TO_DECODE`. No replacement character, Latin-1 fallback or lossy normalization is permitted.
14. **Depth.** At most two decode passes. Depth 1 covers single encoding; depth 2 covers double encoding. A valid escape that remains after depth 2 is `RESIDUAL_ESCAPE` and `UNSAFE_TO_DECODE`. There is no third pass and no iteration to a fixed point.
15. **Bounded work.** Each pass is a single left-to-right scan. Decoding shrinks `%HH` from three characters to one byte. Input lengths are bounded by the field definitions (`subject` 200; `last_error` is application-truncated to 1,000; `body` is engine-limited text). No additional length cap is introduced that could fail open.

These definitions do not restate `TOKEN_CONTENT_RE_V1`. The regex remains single-sourced in 0.9G §6.2 and is used unchanged by the literal matcher.

---

### 4.3 Detector v4 — normative algorithm

This supersedes 0.9H §4.3 rules 2 and 3 and its pseudocode for F7 only. The signature, the three return values, the literal-first rule, the two-pass bound, the strict UTF-8 rule, the NUL rule and the “never store or return decoded text” rule are unchanged.

```text
app_private.detect_token_content_v1(p_field text)
RETURNS text
-- returns exactly one of: 'TOKEN_PRESENT', 'TOKEN_ABSENT', 'UNSAFE_TO_DECODE'
```

```text
detect(field):
  if field is null:
      return TOKEN_ABSENT
  if literal_match(field, TOKEN_CONTENT_RE_V1):
      return TOKEN_PRESENT
  if not has_wf(field):
      return TOKEN_ABSENT                       -- ordinary percent text (F7)
  if has_mf(field):
      return UNSAFE_TO_DECODE                   -- mixed valid + malformed (F7)
  candidate := field                            -- valid-only from here
  for depth in 1..2:
      result := percent_decode_strict(candidate)
      if result.status = INVALID_UTF8: return UNSAFE_TO_DECODE
      if result.status = NUL_BYTE:     return UNSAFE_TO_DECODE
      candidate := result.text
      if literal_match(candidate, TOKEN_CONTENT_RE_V1):
          return TOKEN_PRESENT
      if not has_wf(candidate):
          return TOKEN_ABSENT
      if has_mf(candidate):
          return UNSAFE_TO_DECODE
  return UNSAFE_TO_DECODE                       -- RESIDUAL_ESCAPE after depth 2
```

Rules, in precedence order:

1. **Literal scan first, unchanged.** A literal match on the stored value is `TOKEN_PRESENT` before any percent analysis. This preserves 0.9H and needs no trigger.
2. **No well-formed escape → ordinary text.** If `not has_wf(field)`, the value is ordinary percent text and returns `TOKEN_ABSENT`. Malformed `%` characters do not create an encoding attempt. This is the F7 correction. It applies to `%`, `%A`, `%ZZ`, `%%`, `50% off` and `100% complete`, and to text with no `%` at all.
3. **Mixed → fail closed.** If `has_wf(field) and has_mf(field)`, the value is mixed and returns `UNSAFE_TO_DECODE` **before** any decode pass. Partial decoding is never performed. This is the other half of the F7 correction and the corrected meaning of 0.9H NT-98.
4. **Valid-only → strict decode.** If `has_wf(field) and not has_mf(field)`, each pass decodes every escape. A `%` that is not a valid escape cannot occur in a valid-only value at the start of a pass. After a pass, the decoded result is re-evaluated: literal match → `TOKEN_PRESENT`; no valid escape → `TOKEN_ABSENT`; mixed → `UNSAFE_TO_DECODE`; otherwise continue.
5. **Invalid UTF-8 → `UNSAFE_TO_DECODE`.** Strict decoding only. No replacement character, lossy fallback, overlong acceptance, surrogate acceptance or code point above U+10FFFF. Invalid UTF-8 is reached only from a valid-only escape sequence, so it remains a true encoding failure.
6. **NUL → `UNSAFE_TO_DECODE`.** `%00` is a valid escape that yields a NUL byte. PostgreSQL `text` cannot store NUL, so accepting it would create truncation or smuggling risk. A decoded NUL anywhere in the result is `NUL_BYTE`.
7. **Depth is two.** After the second pass, any remaining valid escape is `RESIDUAL_ESCAPE` and `UNSAFE_TO_DECODE`. There is no third pass, no fixed-point iteration and no depth chosen by input content.
8. **Decoded text is never stored or returned.** The function returns only the tri-state. Decoded bytes exist only in the function’s local working value and are discarded. No evidence record in §5 contains decoded or raw content.
9. **Case.** `[0-9A-Fa-f]` only. `%3f` and `%3F` are the same escape. Letters `G`–`Z` and `g`–`z` are not hexadecimal; a `%` followed by them is malformed.
10. **Adjacency.** Each valid escape consumes exactly three characters. `%%41` has a malformed first `%` and a valid second escape, so it is mixed → `UNSAFE_TO_DECODE`. `%2541` is valid-only at the field level and decodes to `%41` at depth 1; depth 2 then yields `A`, which is ordinary text → `TOKEN_ABSENT`.
11. **No normalization.** No Unicode NFC/NFD, case folding, whitespace trimming or newline normalization runs before or between passes. The classification is over the exact stored characters.
12. **Termination.** Each pass strictly reduces the number of characters (three characters → one byte, and a byte re-encodes to at most one character in UTF-8), and the loop is bounded at two. The function always terminates.

### 4.4 Behaviour table for the required inputs

Each row is the complete, deterministic outcome of detector v4. `D` is `detect_token_content_v1`. “Trigger” is `has_wf`. The **Class** column uses §4.2: ordinary, valid-only or mixed. A trailing note gives the decisive rule.

| Input | `%` positions | Trigger | Class | Decode | `D(x)` | Decisive rule |
|---|---|---|---|---|---|---|
| `50% off` | 1 malformed | no | ordinary (malformed-only) | none | `TOKEN_ABSENT` | Rule 2 |
| `100%` | 1 malformed | no | ordinary (malformed-only) | none | `TOKEN_ABSENT` | Rule 2 |
| `100%25` | 1 valid | yes | valid-only | `100%` (no trigger) | `TOKEN_ABSENT` | Rules 4, then 2 on the result |
| `%` | 1 malformed (final char) | no | ordinary (malformed-only) | none | `TOKEN_ABSENT` | Rule 2 |
| `%A` | 1 malformed (one char after) | no | ordinary (malformed-only) | none | `TOKEN_ABSENT` | Rule 2 |
| `%ZZ` | 1 malformed (non-hex) | no | ordinary (malformed-only) | none | `TOKEN_ABSENT` | Rule 2 |
| `%GG` | 1 malformed | no | ordinary (malformed-only) | none | `TOKEN_ABSENT` | Rule 2 |
| `%%` | 2 malformed | no | ordinary (malformed-only) | none | `TOKEN_ABSENT` | Rule 2 |
| `%3Ftoken%3G` | 2: valid then malformed | yes | mixed | none | `UNSAFE_TO_DECODE` | Rule 3 |
| `%3Ftoken%3Dvalue%` | 3: two valid, trailing malformed | yes | mixed | none | `UNSAFE_TO_DECODE` | Rule 3 |
| `%3Ftoken%3DAbCdEf0123456789` | 2 valid | yes | valid-only | `?token=AbCdEf0123456789` | `TOKEN_PRESENT` | Rules 4 and 1 on the result |
| `%25253Ftoken%25253D` | 4 valid | yes | valid-only | depth 1 `%253Ftoken%253D`, depth 2 `%3Ftoken%3D` → residual | `UNSAFE_TO_DECODE` | Rule 7 |
| `%253Ftoken%253DAbCdEf0123456789` | 4 valid | yes | valid-only | depth 1 `%3Ftoken%3D...`, depth 2 `?token=...` | `TOKEN_PRESENT` | Rules 4 and 1 |
| `%3ftoken%3dAbCdEf0123456789` | 2 valid, lowercase hex | yes | valid-only | `?token=AbCdEf0123456789` | `TOKEN_PRESENT` | Rules 9 and 4 |
| `%3F%74%6F%6B%65%6E%3DAbCdEf0123456789` | many valid | yes | valid-only | `?token=AbCdEf0123456789` | `TOKEN_PRESENT` | Rules 4 and 1 |
| `%00token` | 1 valid | yes | valid-only | NUL + `token` | `UNSAFE_TO_DECODE` | Rule 6 |
| `%FF%FE` | 2 valid | yes | valid-only | invalid UTF-8 | `UNSAFE_TO_DECODE` | Rule 5 |
| `%%41` | 1 malformed, 1 valid | yes | mixed | none | `UNSAFE_TO_DECODE` | Rule 3 |
| `%2541` | 1 valid | yes | valid-only | depth 1 `%41`, depth 2 `A` | `TOKEN_ABSENT` | Rules 4, then 2 |
| `Please reset: https://app.example/reset?token=AbCdEf0123456789` | none | no | ordinary | none | `TOKEN_PRESENT` | Rule 1 (literal) |
| `NULL` | n/a | n/a | n/a | none | `TOKEN_ABSENT` | Rule 0 (pre-percent) |
| `` (empty string) | none | no | ordinary | none | `TOKEN_ABSENT` | Rule 2 |

Two rows deserve emphasis because they are the F7 boundary:

- **Malformed with no valid escape is ordinary.** `%A`, `%`, `%ZZ` and `%GG` are not encoding evidence. Quarantining every message that contains a bare `%` would quarantine ordinary prose, prices and scores with no security benefit, because there is nothing decodable to hide a token behind.
- **Mixed is not ordinary.** A value that has a real escape and a broken escape could hide a token behind the real escape while using the broken escape to defeat a naive decoder. It fails closed. This is the difference 0.9H NT-98 was reaching for; NT-98 is corrected in §4.8.

### 4.5 Malformed-only policy decision and justification

**Decision.** Malformed-only text — `has_mf(x) and not has_wf(x)` — is **ordinary percent text** and resolves to `TOKEN_ABSENT` after the literal scan. It is **not** quarantined and does **not** count as `UNSAFE_TO_DECODE`. Mixed valid-and-malformed text is quarantined as `UNSAFE_TO_DECODE`.

**Security justification.**

1. **No hiding place.** `TOKEN_ABSENT` is reached only after the literal scan and only when no valid escape exists anywhere in the field. With no valid escape, no byte can be produced by decoding, so a token cannot be hidden behind a malformed escape. The only tokens that could exist are literal ones, and rule 1 has already checked for those.
2. **Fail-closed is retained where it matters.** The unsafe case is a field that *does* decode. Mixed text decodes under a permissive decoder and fails under a strict one; that ambiguity is exactly where a bypass lives. 0.9I refuses to choose permissively: mixed is `UNSAFE_TO_DECODE` before any pass. Invalid UTF-8, NUL and residual escapes after depth 2 also fail closed.
3. **No coverage loss.** §4.5 of 0.9H requires coverage of encoded forms, not of every string containing `%`. Every token-bearing form the detector claims to cover — encoded delimiters, encoded parameter names, encoded paths, encoded bearer/JWT text, double encoding, mixed hex case — contains at least one well-formed `%HH`. Rule 3 therefore still sees it. The malformed-only policy removes no covered form from the detection set. §4.7 states the resulting coverage limits explicitly.
4. **Quarantine remains meaningful.** If malformed-only text were quarantined, large volumes of ordinary outbox rows (prices, percentages, scores, prose such as “50% off”) would become `QUARANTINE_INVALID_MARKER`/`UNCLASSIFIABLE` noise. That would train operators to bulk-skip quarantine, which is a worse security outcome than the false positive it avoids. Keeping quarantine reserved for genuine decode ambiguity preserves its signal.
5. **Determinism.** The rule is decided by `has_wf` and `has_mf` alone, before any decode. Two implementers reading the same field reach the same class. There is no judgement call about “how malformed is malformed”.

**Compatibility justification.** Ordinary text such as `50% off`, `100%`, `%`, `%A`, `%ZZ` and `%GG` is preserved as non-token content. This keeps the detector from converting benign outbox traffic into quarantine, and it keeps the cleanup and worker predicates from deleting or blocking rows solely because they contain a percent sign. `100%25` decodes cleanly to `100%` and is also `TOKEN_ABSENT`; both spellings of the same message therefore agree, which is a desirable property.

**Diagnostic, not gate.** The implementation may record `N_PCT_MALFORMED_ONLY`, the count of rows/fields classified ordinary only because of rule 2 (i.e. `has_mf and not has_wf`). This is a **diagnostic** for review and drift detection. It is **not** an activation gate, not a G-4 condition, not part of the count identities and not a reason to quarantine. A nonzero value does not block cleanup and does not authorize it.

---

### 4.6 Consumer consistency

Every consumer of token content must obtain its answer from `detect_token_content_v1` v4 and must not implement its own percent logic. The following table is the complete consumer set. A new consumer is a defect until it is added here.

| # | Consumer | 0.9H location | What it must use | What it must not do |
|---|---|---|---|---|
| 1 | `classify_outbox_row` / `CLASSIFY_V3` | 0.9H §8.2 | `D(subject)`, `D(body)`, `D(last_error)` from v4 | Inline `~ TOKEN_CONTENT_RE_V1`; its own malformed test |
| 2 | Cleanup inventory view | §7.3 | The classifier’s stored-in-query classification | Reimplement percent classes in the view |
| 3 | Delete decision (non-sent `AUTH_LIVE`) | §10.2 S4 | Classifier result | Delete on a direct regex or on “contains `%`” |
| 4 | Redact decision (sent `AUTH_LIVE`) | §10.2 S3 | Classifier result | Redact on a direct regex; redact on malformed-only text |
| 5 | Post-cleanup raw scan | §10.3 | Three-field `D` plus `N_TOKEN_DECODE_UNSAFE_AFTER` | Direct regex scan; treat malformed-only as unsafe |
| 6 | Worker claim eligibility | §7.5, §8.2 | Classifier result (exact eligibility) | Content test inside the claim query |
| 7 | NT-86, NT-91–NT-104, NT-121–NT-124 | §9.1, §4.8 | Detector v4 | Fixture-specific reinterpretation of `%` handling |
| 8 | Verification plan v4 | §8 | Detector v4 for all tri-state assertions | A second “malformed” definition in the verifier |
| 9 | Appendix C skeleton | Appendix C | v4 pseudocode as the only pseudocode | A second, older pseudocode block |

**Specific consistency points.**

- `%A`, `%`, `%ZZ`, `%GG`, `%%`, `50% off` and `100%` are `TOKEN_ABSENT` in **all nine** consumers. None of them quarantines, deletes, redacts or blocks these values.
- `%3Ftoken%3G`, `%3Ftoken%3Dvalue%`, `%%41` and `%41%` are `UNSAFE_TO_DECODE` in **all nine** consumers. Every consumer routes them to quarantine with no mutation.
- `100%25` is `TOKEN_ABSENT`. `%3Ftoken%3D...` and `%253Ftoken%3D...` are `TOKEN_PRESENT`.
- The diagnostic `N_PCT_MALFORMED_ONLY` may be produced by the inventory and the raw scan. It is not read by the claim, the delete decision or the redact decision.
- `TOKEN_CONTENT_RE_V1` remains single-sourced in 0.9G §6.2. Rule 1 uses it literally. Rules 2–7 use `has_wf`, `has_mf` and strict decode; they do not restate or alter the regex.

### 4.7 Coverage limits (explicit, unchanged in scope)

The F7 correction **does not reduce the covered set** in 0.9H §4.5. Every form 0.9H claims to detect still has at least one well-formed `%HH` and is still decoded and matched. The correction only reclassifies values that were never decodable in the first place.

Covered, as in 0.9H: percent-encoded ASCII in the trigger set; single and double encoding; mixed hex case; encoded delimiters; encoded parameter names; encoded paths; encoded bearer/JWT text; mixed valid-and-malformed input (quarantined); invalid UTF-8 (quarantined); NUL (quarantined); residual escape after depth 2 (quarantined).

Explicitly **not** covered and not claimed, as in 0.9H §4.7: non-percent encodings (HTML entities, base64, base64url, JSON `\u`, multipart, punycode, Unicode normalization tricks, compressed or encrypted payloads); triple-or-deeper encoding that decodes to ordinary text with no residual escape; provider-side transformation or truncation that destroys the trigger; tokens split across fields; and semantic secrets that match no shape family.

Newly **named** but not newly excluded: malformed-only percent text (`%`, `%A`, `%ZZ`, `%GG`, `%%`, and prose such as `50% off`) is ordinary text by decision. It was already `TOKEN_ABSENT` under 0.9H rule 2 and the algorithm; 0.9I makes that explicit and removes the contradictory NT-98 expectation. The residual risk is a token hidden in a form that has **no** well-formed escape at all — which would require a non-percent encoding, and is already outside the detector’s claimed set. Rotation (`OD-13`) remains the only true mitigation for a token that was ever written.

**Coverage-limit change statement.** No coverage row is removed. Row 10 of 0.9H §4.5 is split in 0.9I: mixed valid-and-malformed remains `UNSAFE_TO_DECODE`; malformed-only moves to the ordinary/`TOKEN_ABSENT` row. The net covered set is identical; only the boundary text is now consistent.

### 4.8 F7 tests

All rows are **`SPECIFIED — NOT EXECUTED`**. NT-98 is corrected here and supersedes 0.9H §9.1 NT-98. NT-121–NT-124 are new; they do not reuse or renumber an existing test. NT-103 is unchanged and remains consistent with the corrected semantics.

**Corrected NT-98.**

| ID | Fixture / attack | Operation | Expected result | Status |
|---|---|---|---|---|
| **NT-98** (corrected) | **Mixed** valid and malformed escapes: `%3Ftoken%3G`, `%3Ftoken%3Dvalue%`, `%%41`, `%41%`, `100%25%` | Classify each field with `CLASSIFY_V3`; inventory; cleanup; raw scan | `has_wf and has_mf`; `UNSAFE_TO_DECODE`; `QUARANTINE_UNCLASSIFIABLE`; no mutation, no deletion, no redaction, no delivery; `N_TOKEN_DECODE_UNSAFE_BEFORE/AFTER` include the row | `SPECIFIED — NOT EXECUTED` |

**New F7 tests.**

| ID | Fixture / attack | Operation | Expected result | Status |
|---|---|---|---|---|
| **NT-121** | **Malformed-only** ordinary percent text: `50% off`, `100%`, `%`, `%A`, `%ZZ`, `%GG`, `%%`, `100% complete`, empty string | Classify; inventory; cleanup; raw scan | `not has_wf`; ordinary class; `TOKEN_ABSENT`; `NOT_AUTH_SENSITIVE` if `kind` is non-auth, or `AUTH_LIVE` **only** if a separate literal match exists; no quarantine from the `%` alone; row unchanged; `N_PCT_MALFORMED_ONLY` increments but is not a gate | `SPECIFIED — NOT EXECUTED` |
| **NT-122** | **Valid-only benign decode**: `100%25`; `rate=5%25`; `%2541`; `%41%42%43` (decodes to `ABC`); `%2525` (decodes to `%`) | Classify; raw scan | Strict decode completes with no token; the decoded result has no trigger; `TOKEN_ABSENT`; row unchanged; no quarantine; mixed class is **not** triggered | `SPECIFIED — NOT EXECUTED` |
| **NT-123** | **Boundary matrix**: every input in §4.4, including `%3Ftoken%3Dvalue%`, `%25253Ftoken%25253D`, `%3ftoken%3dAbCdEf0123456789`, `%00token`, `%FF%FE`, `%%41`, and a field with two adjacent escapes `%41%42` | Detector-only harness; then classify | Each row matches §4.4 exactly, including class, whether a decode pass occurs, and the final tri-state; no input produces a value other than the three permitted returns; no decoded text is persisted or logged | `SPECIFIED — NOT EXECUTED` |
| **NT-124** | **Shared-semantics and Appendix parity**: compare NT-98/NT-121/NT-122/NT-123 expectations against §4.6, §8 and Appendix C; static search for any second percent-class definition | Text search; checklist; equivalence harness | One detector definition; every consumer in §4.6 cites v4; Appendix C pseudocode is identical in effect to §4.3; zero direct regex predicates in executable paths; zero consumer that treats malformed-only as unsafe or mixed as absent | `SPECIFIED — NOT EXECUTED` |

NT-124 is the F7 counterpart of NT-104. NT-104 remains the shared-semantics test for direct-regex use; NT-124 additionally covers percent-class agreement across the detector, NT-98/NT-121–NT-123, §8 and Appendix C. Neither test may be reported as executed by this document.

---

## 5. F8 — row-identity evidence

### 5.1 What 0.9H said, and why it is insufficient

`VERIFIED IN 0.9H`:

- §5.4 step 1 exports `(id, status, classification, sent_at)`; §10.2 S2/S6 write `(id, status, classification, sent_at, marker flags)` to `before.csv` / `after.csv`.
- §5.4 step 3 requires, for `id ∈ S_L`: `status='sent'`, classification `AUTH_REDACTED`, `sent_at` unchanged, **`subject` and `body` exactly the marker**, **`last_error IS NULL`**, and **all other audit fields unchanged**.
- For `S_R`, `S_Q`, `S_N` and non-sent quarantine/non-auth rows it requires the row to be **byte-identical in every compared field**.
- §5.4 step 5 hashes the before and after files and attaches them to the run report.

Those requirements cannot be checked against the stated export. The export carries no value derived from `subject`, `body` or `last_error`, so “subject and body exactly the marker” and “`last_error IS NULL`” are not decidable from it. It carries no audit-field value, so “all other audit fields unchanged” is not decidable. A SHA-256 of that file is a hash of an incomplete projection: two runs with different secrets but the same `(id,status,classification,sent_at)` tuples produce the same hash. The export is also unspecified as bytes: CSV quoting, NULL rendering, timestamp formatting, row order and encoding are all unstated, so two honest verifiers can disagree on the hash.

There is a second, opposite defect. The obvious “fix” — add the raw fields to the CSV — would export raw token-bearing bodies, recipient addresses and `last_error` text to an analyst workstation. That is a privacy regression and an evidence-handling failure. F8 must therefore be corrected with a record that is **sufficient to prove the comparisons** while **excluding the content it proves things about**.

### 5.2 The `ROW_EVIDENCE_V1` record

There is exactly one evidence record per row per capture. A capture emits a **newline-delimited JSON (NDJSON)** file: one RFC 8259 JSON object per line, LF separated, UTF-8 without BOM, no blank lines, no trailing newline after the last object. Field order in each object is the order below. Values shown are the JSON types; `null` is JSON `null`.

| # | Field | JSON type | Meaning | Used to prove |
|---|---|---|---|---|
| 1 | `evidence_version` | string | Exactly `"ROW_EVIDENCE_V1"` | Version pin |
| 2 | `run_id` | string | Operator-assigned run identifier, unique per cleanup run | Binding to run report |
| 3 | `phase` | string | Exactly `"before"` or `"after"` | Capture phase |
| 4 | `row_id` | string | Canonical `id`: lowercase hyphenated UUID text | Row identity and set algebra |
| 5 | `status` | string | Exact stored status text, no case folding | Status invariants |
| 6 | `classification` | string | Exact `CLASSIFY_V3` output | Cohort partition |
| 7 | `sent_at` | string or null | Canonical UTC timestamp (see §5.3.4), or `null` | `sent_at` unchanged |
| 8 | `subject_fp` | string or null | Domain-separated SHA-256 of `subject`, lowercase hex; `null` only if `subject` is SQL NULL | Marker equality without content |
| 9 | `body_fp` | string or null | Domain-separated SHA-256 of `body` | Marker equality without content |
| 10 | `last_error_fp` | string or null | Domain-separated SHA-256 of `last_error`; `null` if `last_error IS NULL` | `last_error IS NULL` and unchanged content |
| 11 | `subject_is_marker` | boolean | `subject = '[redacted:auth-secret]'` exactly | §5.4 marker check |
| 12 | `body_is_marker` | boolean | `body = '[redacted:auth-secret]'` exactly | §5.4 marker check |
| 13 | `last_error_is_marker` | boolean | `last_error = '[redacted:auth-secret]'` exactly | Invalid-marker quarantine |
| 14 | `last_error_is_null` | boolean | `last_error IS NULL` | §5.4 `last_error IS NULL` |
| 15 | `subject_scan` | string | `D(subject)` ∈ `TOKEN_PRESENT`, `TOKEN_ABSENT`, `UNSAFE_TO_DECODE` | Detector tri-state preserved |
| 16 | `body_scan` | string | `D(body)` | Detector tri-state preserved |
| 17 | `last_error_scan` | string | `D(last_error)` | Detector tri-state preserved |
| 18 | `audit_fp` | string | Domain-separated SHA-256 of the audit metadata tuple (§5.3.5) | “All other audit fields unchanged” |
| 19 | `record_fp` | string | Domain-separated SHA-256 of fields 1–18 in order, excluding `phase` and `record_fp` (§5.3.6) | Byte-identity of the covered projection |

Field justifications:

- **`subject_fp`, `body_fp`, `last_error_fp`** replace raw content. They are one-way, domain-separated and do not permit recovery for a high-entropy token. Equality of two fingerprints proves equality of the two field values under the collision assumption in §5.6.
- **`*_is_marker` and `last_error_is_null`** are explicit booleans rather than inferred from a fingerprint. They let a verifier test the §5.4 predicates without recomputing any hash and without knowing the marker’s fingerprint constant.
- **`*_scan`** records the detector tri-state that the classifier actually used. It makes a classification change auditable and detects a detector change between captures.
- **`audit_fp`** covers the fields §5.4 calls “all other audit fields” without exporting recipient address, dedupe key, clinic id or timestamps in the clear.
- **`record_fp`** is a single comparison token for “this row is unchanged over every covered field”. Because `phase` is excluded, an unchanged row has the **same** `record_fp` before and after; a redacted row has a **different** one.

The record deliberately contains **no** raw `subject`, `body`, `last_error`, `recipient_email`, `dedupe_key`, `clinic_id`, `kind`, `attempts`, `scheduled_at` or `created_at`. It also contains no URL, token, token prefix, token suffix, token length, body length or hash of a secret **as a secret**. Fingerprints are of whole fields and are only compared, never reversed.

**Explicit statement.** No raw token and no token-bearing content appears in ordinary evidence. A token that survives in a row appears in the evidence only as the SHA-256 fingerprint of a field that is classified `AUTH_LIVE` before cleanup, which is itself `UNSAFE`-free evidence that a token existed. The evidence does not name it.

### 5.3 Canonical encoding and fingerprint formulas

The following is normative. Two conforming implementations must produce byte-identical fingerprints for the same row state.

#### 5.3.1 Primitives

```text
u32be(n)     := the 4-byte unsigned big-endian encoding of n; 0 <= n < 2^32
U(c)         := the strict UTF-8 bytes of string c
LEN(f)       := u32be(byte_length(U(f)))
OPT(f)       := 0x00                                  if f IS NULL
              | 0x01 || LEN(f) || U(f)                otherwise
BOOL(b)      := 0x01 if b is true, 0x00 if b is false
HASH(d, p)   := lowercase_hex( SHA-256( U(d) || 0x00 || p ) )
```

`OPT` makes SQL NULL and the empty string distinguishable: NULL is the single byte `0x00`; the empty string is `0x01 || 0x00000000`. This distinction matters because `last_error IS NULL` is a §5.4 invariant and an empty `last_error` is not NULL.

#### 5.3.2 Field domains

Each fingerprint has its own domain string. Domain separation prevents a hash of one field being replayed as a hash of another.

```text
D_SUBJECT    := "ROW_EVIDENCE_V1.subject"
D_BODY       := "ROW_EVIDENCE_V1.body"
D_LAST_ERROR := "ROW_EVIDENCE_V1.last_error"
D_AUDIT      := "ROW_EVIDENCE_V1.audit"
D_RECORD     := "ROW_EVIDENCE_V1.record"
```

#### 5.3.3 Content fingerprints

```text
subject_fp    := HASH(D_SUBJECT,    OPT(subject))        or null if subject IS NULL
body_fp       := HASH(D_BODY,       OPT(body))           or null if body IS NULL
last_error_fp := HASH(D_LAST_ERROR, OPT(last_error))     or null if last_error IS NULL
```

`subject` and `body` are `NOT NULL` in the source model, so `null` is not expected for them; the encoding still defines it so that a schema drift is visible rather than undefined.

#### 5.3.4 Canonical timestamp

`timestamptz` rendering depends on the session `TimeZone`, so the record must not use `to_char(sent_at, ...)` directly. The canonical value is the UTC instant rendered by:

```text
canon_ts(t) := to_char((t AT TIME ZONE 'UTC'), 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"')
```

That is, ISO 8601 with exactly six fractional digits and a literal `Z`, for example `2026-11-13T18:21:29.123456Z`. A `timestamptz` with whole seconds renders `.000000`. The same function is used for `sent_at`. It is also used inside `audit_fp` for `scheduled_at` and `created_at`, so that the audit fingerprint is independent of the capture session’s time zone.

#### 5.3.5 Audit fingerprint

```text
audit_fp := HASH(D_AUDIT,
    OPT(clinic_id)                ||   -- canonical lowercase hyphenated UUID, nullable
    OPT(kind)                     ||
    OPT(recipient_email)          ||
    OPT(dedupe_key)               ||
    OPT(attempts::text)           ||
    OPT(canon_ts(scheduled_at))   ||
    OPT(canon_ts(created_at))
)
```

`canon_ts` input is never NULL for `scheduled_at` or `created_at` in the source model, but `OPT` is applied uniformly. `attempts` is rendered as base-10 text with no padding or sign. `notification_outbox` has **no `updated_at` column**, so none is covered and none is invented; this was confirmed in source (§2.3).

`id`, `status`, `classification`, `sent_at`, `subject`, `body` and `last_error` are **not** in `audit_fp`. `id` is `row_id`; the others have their own fields. The separation keeps each fingerprint’s meaning exact.

#### 5.3.6 Record fingerprint

```text
record_fp := HASH(D_RECORD,
    OPT(evidence_version)  ||
    OPT(run_id)            ||
    OPT(row_id)            ||
    OPT(status)            ||
    OPT(classification)    ||
    OPT(sent_at)           ||   -- already canonical, or NULL
    OPT(subject_fp)        ||
    OPT(body_fp)           ||
    OPT(last_error_fp)     ||
    BOOL(subject_is_marker)||
    BOOL(body_is_marker)   ||
    BOOL(last_error_is_marker) ||
    BOOL(last_error_is_null)   ||
    OPT(subject_scan)      ||
    OPT(body_scan)         ||
    OPT(last_error_scan)   ||
    OPT(audit_fp)
)
```

`phase` is **excluded** so that an unchanged row compares equal across captures. `record_fp` itself is excluded because it cannot hash itself. Every other field of the record is included. Therefore `record_fp(before) = record_fp(after)` for a given `row_id` **iff** every covered field is unchanged, under the §5.6 assumptions.

#### 5.3.7 File encoding and ordering

- NDJSON, one object per line, `LF` (`0x0A`) only, UTF-8 without BOM, no blank lines.
- Records sorted by `row_id` ascending in byte order (`C` collation on the lowercase hex-and-hyphen UUID text). Sorting makes the file byte-deterministic independent of database scan order.
- JSON strings use `\"`, `\\` and `\u00XX` only where RFC 8259 requires; no locale-dependent number formatting; booleans are `true`/`false`; `null` is `null`.
- No trailing newline after the last record.
- The file’s SHA-256 is computed over exactly these bytes.

These rules make the file hash reproducible and make a diff of two captures meaningful.

---

### 5.4 Row-class partition and proof mapping

Let `B` and `A` be the before and after `ROW_EVIDENCE_V1` sets, keyed by `row_id`. Both captures use the same `run_id` and the same `evidence_version`. The classifier is `CLASSIFY_V3`, and every class below is the **before** class unless stated otherwise.

| Row class (before) | Set | Required relation to after | Exact `ROW_EVIDENCE_V1` checks |
|---|---|---|---|
| Sent live | `S_L` | Still present; becomes redacted | `A[row_id].status = 'sent'`; `classification = 'AUTH_REDACTED'`; `sent_at` string-equal; `subject_is_marker = true`; `body_is_marker = true`; `last_error_is_null = true`; `last_error_fp = null`; `last_error_is_marker = false`; `subject_fp ≠ B.subject_fp`; `body_fp ≠ B.body_fp`; `audit_fp` equal; `record_fp` different |
| Sent redacted | `S_R` | Present and unchanged | `A.record_fp = B.record_fp`; `classification = 'AUTH_REDACTED'` |
| Sent quarantine | `S_Q` | Present and unchanged | `A.record_fp = B.record_fp`; `classification` still in `{QUARANTINE_INVALID_MARKER, QUARANTINE_UNCLASSIFIABLE}` |
| Sent non-auth | `S_N` | Present and unchanged | `A.record_fp = B.record_fp`; `classification = 'NOT_AUTH_SENSITIVE'` |
| Non-sent live, `pending|failed` | `D` | Absent | `row_id ∉ A` |
| Non-sent quarantine | `S_{Q,ns}` | Present and unchanged | `A.record_fp = B.record_fp`; classification still a `QUARANTINE_*` value |
| Non-sent non-auth | `S_{N,ns}` | Present and unchanged | `A.record_fp = B.record_fp`; `classification = 'NOT_AUTH_SENSITIVE'` |
| Non-sent unknown status | `S_{U,ns}` | Present and unchanged | `A.record_fp = B.record_fp`; `classification = 'QUARANTINE_UNKNOWN_STATUS'` |

**Set identities over `row_id`.**

```text
id(A)        = id(B) \ id(D)
S_L'         = ∅
id(S_R')     = id(S_R) ∪ id(S_L)
id(S_Q')     = id(S_Q)
id(S_N')     = id(S_N)
id(S_T')     = id(S_T)
id(B) ⊇ id(A)                    -- no unexpected row appears
∀ r ∈ id(A) ∩ id(B): r ∉ S_L  ⇒  A[r].record_fp = B[r].record_fp
```

**Why `record_fp` equality is sufficient for “byte-identical in every compared field”.** For an unchanged row, `run_id`, `row_id`, `status`, `classification`, `sent_at`, all three fingerprints, all four booleans, all three scans and `audit_fp` are unchanged, so the canonical byte string in §5.3.6 is identical, so `record_fp` is identical. Conversely, under the collision assumption, `record_fp` equality implies every covered field is equal. `record_fp` equality therefore proves the `S_R`, `S_Q`, `S_N`, non-sent quarantine and non-sent non-auth invariants in one comparison.

**Why a redacted row must have a different `record_fp`.** `classification` changes from `AUTH_LIVE` to `AUTH_REDACTED`, `subject_fp`/`body_fp` change to the marker fingerprints and `last_error_fp` changes to `null`. At least one covered field therefore differs, so a redacted row whose `record_fp` is unchanged is a **failure** (the redaction did not happen) and must be reported as such.

**Explicit marker equality.** The verifier checks `subject_is_marker`/`body_is_marker` directly. It must **not** rely only on `subject_fp` consistency: a defect that writes the marker into `subject` but leaves `body` intact would still change both fingerprints, but `body_is_marker` would be `false`. The boolean fields are what prove exact marker equality.

**`sent_at` semantics.** “Unchanged” is string equality of the canonical UTC text. A change of session time zone does not change `canon_ts`, so a false failure from time-zone rendering is impossible. A genuine `sent_at` change changes the string and fails.

**Count cross-check.** The evidence must also reproduce the 0.9H §5.3 counts: `|S_L|`, `|S_R|`, `|S_Q|`, `|S_N|`, `|D|` computed from `B`, and `|S_L'| = 0`, `|S_R'| = |S_R| + |S_L|` from `A`. The counts are derived **from the same records**, so a count and a row set cannot disagree silently.

### 5.5 Capture, hashing, retention and independent verification

**Capture.** The before capture is taken inside the §5.5 maintenance transaction, after the lock, before any mutation. The after capture is taken in the same transaction after redaction/deletion and before `COMMIT`. Both are produced by one read-only query per capture over `public.notification_outbox` that computes the record fields. The query must use the classifier and detector; it must not export raw content. If the transaction rolls back, both captures are discarded and a retry takes a fresh baseline with the same `run_id` prefix plus an attempt suffix; counts are per attempt and never carried across retries.

**Hash before mutation.** `SHA-256(before.ndjson)` is computed and recorded **before** the first `UPDATE` or `DELETE`. This is the §5.4 step 5 requirement made concrete: the before state cannot be reconstructed after commit, so its hash must exist before the mutation. A hash taken afterwards is not evidence of the before state.

**After capture and hash.** `SHA-256(after.ndjson)` is computed after the after capture and before `COMMIT` (or in the immediate read-only verification transaction while quiesce still holds). The after file is compared to the before file by the rules in §5.4, not merely by hash.

**Evidence bundle.** The run report attaches: `run_id`; branch and commit of the checkout used; the exact output of the version query used to stamp the record; `before.ndjson`; `after.ndjson`; `SHA-256(before.ndjson)` recorded before mutation; `SHA-256(after.ndjson)`; the four `N_SENT_AUTH_*` counts; `N_DELETED`; `N_TOTAL_BEFORE/AFTER`; `N_TOKEN_SCAN`, `N_TOKEN_SCAN_LAST_ERROR`, `N_TOKEN_DECODE_UNSAFE`; `N_PCT_MALFORMED_ONLY` as a diagnostic; and the verifier’s machine-readable result. The bundle contains no raw content and no credential.

**Retention.** The evidence files and the run report are retained with the same retention as the security change record for the cleanup (the period itself is an owner decision and is **not** set here; it is not `OD-13`, `OD-4` or any new OD). Until that decision exists, the bundle is retained for at least as long as the cleanup is auditable. The files are access-controlled as security evidence, not as application data. Because they contain no raw token, a leak of the bundle does not leak a token; it can at most reveal that a given field value was present, via a confirmation attack (§5.6).

**Independent verification.** Verification is performed by a second operator or automated verifier that did **not** produce the cleanup, using only the bundle and a read-only connection, while quiesce still holds. The verifier:

1. Recomputes `SHA-256` of both files and checks them against the report.
2. Recomputes `record_fp` for every record from its own fields and checks it against the stored value. A mismatch means the record was altered or the encoder diverged.
3. Recomputes `audit_fp` only if it is given the audit tuple under an approved handling procedure; otherwise it treats `audit_fp` as an opaque equality token and checks equality across captures.
4. Applies the §5.4 class table and set identities.
5. Confirms the count identities from 0.9H §5.3 using counts derived from the records.
6. Confirms that no `row_id` appears only in `A`.
7. Records `MEETS CONTRACT` or `FAILS CONTRACT` with the first failing `row_id` and rule. `FAILS CONTRACT` is a run failure, not a test result.

A verifier that cannot recompute a fingerprint because it lacks the row must say so and must not claim `MEETS CONTRACT`. There is no “trust the report” path.

**Separation from tests.** This section specifies an evidence procedure. No bundle exists, no hash exists and no verifier has run. NT-105–NT-114 and NT-125–NT-131 remain `SPECIFIED — NOT EXECUTED`.

### 5.6 Collision, versioning and assumptions

**Hash assumption.** `ROW_EVIDENCE_V1` assumes SHA-256 second-preimage and collision resistance for the covered field lengths. The strongest realistic attack is not a collision but a **confirmation attack**: an observer who already suspects a field value can compute its fingerprint and compare. This is why the record is access-controlled and why raw content is excluded; it is not a cryptographic secrecy claim. A keyed construction (HMAC) would remove the confirmation attack but would require a key-management decision that is **not** authorized here and is not created as an OD. The residual is recorded in §9.

**Length assumption.** `LEN` is `u32be`, so a field of `2^32` bytes or more cannot be encoded. Such a row cannot produce a conforming record and the capture must fail closed, not truncate. This is far above the `subject` (`String(200)`) and `last_error` practical bounds; `body` is `Text`, and a multi-gigabyte body would already be an operational anomaly.

**Versioning.** Any change to the field set, field order, domains, encoding or formulas requires a new version string (`ROW_EVIDENCE_V2` or later). `ROW_EVIDENCE_V1` is frozen once used for a run. A verifier must reject a record whose `evidence_version` it does not implement; it must not “best effort” parse a different version. Mixing versions in one bundle is a failure.

**Determinism assumptions.** The encoder is deterministic given the row state and `run_id`: no salt, no random nonce, no clock read, no session time zone, no locale, no database row order. A non-deterministic element is a defect.

**Binding.** `run_id` is inside `record_fp`, so records cannot be transplanted between runs without detection. `phase` is outside `record_fp` by design, so the *same* record bytes can legitimately appear in both files; the files are still distinguished by name, hash and the capture procedure. A verifier must treat `phase` as a file-level property, not a per-record secret.

**Marker constants.** The verifier may hard-code the two expected marker fingerprints derived from `[redacted:auth-secret]` under `D_SUBJECT` and `D_BODY`. It must still check the booleans; the constants are a secondary check, not the primary one.

### 5.7 Privacy rules (normative)

1. Ordinary evidence contains **no** raw `subject`, `body` or `last_error`, and **no** substring, prefix, suffix, length or reversible transform of them.
2. Ordinary evidence contains **no** raw `recipient_email`, `dedupe_key`, `clinic_id` or `kind`; they are covered only by `audit_fp`.
3. The evidence file is never written to an application log, a chat channel, a ticket attachment or a repository. It is a security artifact with restricted access.
4. The evidence generator does **not** select `subject`, `body` or `last_error` into any intermediate result that outlives the statement. Fingerprints are computed in the same statement that emits the record.
5. A capture that would emit a raw field is a defect and must fail closed, not warn and continue.
6. The marker fingerprints are the only content-derived constants permitted in a verifier’s source. No token fingerprint is ever committed.
7. If an owner later requires a **keyed** fingerprint, that is a new decision and a new evidence version; it is not retrofitted into `ROW_EVIDENCE_V1` and is not created here.

### 5.8 F8 tests

All rows are **`SPECIFIED — NOT EXECUTED`**. NT-105–NT-114 are the 0.9H cohort tests and are amended here: each now also requires the `ROW_EVIDENCE_V1` checks. NT-125–NT-131 are new. NT-105–NT-114 keep their IDs and fixtures; only the evidence assertion is added.

**Amended cohort tests (0.9H IDs preserved).**

| ID | 0.9H fixture (unchanged) | Added mandatory evidence assertion | Status |
|---|---|---|---|
| **NT-105** | Live + redacted + non-auth sent rows | `S_L` row: marker booleans true, `last_error_is_null` true, `audit_fp` equal, `record_fp` changed. `S_R`/`S_N` rows: `record_fp` equal across captures. | `SPECIFIED — NOT EXECUTED` |
| **NT-106** | Redaction-only path | `N_REDACTED_THIS_RUN = |S_L|`; every `S_L` `record_fp` changed exactly once; no `S_R` `record_fp` changed | `SPECIFIED — NOT EXECUTED` |
| **NT-107** | Deletion-only path | Every `D` `row_id` absent from `A`; every surviving `record_fp` equal; `id(A) = id(B) \ id(D)` | `SPECIFIED — NOT EXECUTED` |
| **NT-108** | Marker-only row | `record_fp` equal; `classification` still `AUTH_REDACTED`; no mutation | `SPECIFIED — NOT EXECUTED` |
| **NT-109** | Quarantine row | `record_fp` equal; classification still `QUARANTINE_*`; present in `A` | `SPECIFIED — NOT EXECUTED` |
| **NT-110** | Invalid marker row | `record_fp` equal; `subject_is_marker ≠ body_is_marker`; still `QUARANTINE_INVALID_MARKER` | `SPECIFIED — NOT EXECUTED` |
| **NT-111** | Non-auth sent row | `record_fp` equal; `classification = 'NOT_AUTH_SENSITIVE'`; not deleted | `SPECIFIED — NOT EXECUTED` |
| **NT-112** | `sent_at` preserved | `A.sent_at` string-equal to `B.sent_at` for every `S_L` row | `SPECIFIED — NOT EXECUTED` |
| **NT-113** | Unknown status | `record_fp` equal; present in `A`; `QUARANTINE_UNKNOWN_STATUS` | `SPECIFIED — NOT EXECUTED` |
| **NT-114** | Count identity re-check | Counts derived from the records satisfy 0.9H §5.3; `record_fp`-based row sets agree with those counts | `SPECIFIED — NOT EXECUTED` |

**New F8 tests.**

| ID | Fixture / attack | Operation | Expected result | Status |
|---|---|---|---|---|
| **NT-125** | **Record completeness**: every row in a mixed fixture, including a row with `clinic_id` NULL, a row with `last_error` NULL, a row with empty-string `last_error`, and a row with a marker in only one field | Generate `ROW_EVIDENCE_V1` for before and after | Every record has exactly the 19 fields in §5.2 in order; no field missing; no extra field; `null` appears only for nullable columns; empty string and NULL are distinct (`last_error_fp` differs, `last_error_is_null` differs) | `SPECIFIED — NOT EXECUTED` |
| **NT-126** | **Canonicalization, NULL and boundary**: values that differ only by field boundary (for example `kind='ab', recipient_email='c'` vs `kind='a', recipient_email='bc'`), embedded NUL-free UTF-8, non-ASCII text, and SQL NULL vs `''` | Compute fingerprints with a reference encoder | Boundary shift changes `audit_fp`; non-ASCII encodes as UTF-8; NULL `/` `''` produce different `OPT` bytes and different fingerprints; `canon_ts` is identical across two sessions with different `TimeZone` settings; `record_fp` ignores `phase` and includes `run_id` | `SPECIFIED — NOT EXECUTED` |
| **NT-127** | **Privacy / no raw content**: run the generator over a fixture containing a unique sentinel token string and a unique sentinel email address | Inspect the NDJSON bytes and any temporary file or log | Neither sentinel appears in any evidence byte, temporary file, log line or error message; no field length of the sentinel is exposed; the record still proves marker equality and equality across captures | `SPECIFIED — NOT EXECUTED` |
| **NT-128** | **Hash-before-mutation and capture ordering** | Instrument a disposable run | `SHA-256(before.ndjson)` is recorded before the first `UPDATE`/`DELETE`; the after capture is taken before `COMMIT`; a hash computed only after mutation is rejected as evidence; a rolled-back run discards both files | `SPECIFIED — NOT EXECUTED` |
| **NT-129** | **Independent verification and row-set proof**: verifier given only the bundle | Apply §5.4 | Verifier independently recomputes every fingerprint and identity; reports `MEETS CONTRACT` on a correct bundle and `FAILS CONTRACT` with the first failing `row_id` on a tampered record, a swapped `row_id`, an extra after-only row, a missing after row, and a redacted row whose `record_fp` is unchanged | `SPECIFIED — NOT EXECUTED` |
| **NT-130** | **Versioning and collision assumptions**: a record with `evidence_version='ROW_EVIDENCE_V2'`, a record with a changed field order, and a record with a mutated `subject_fp` | Verifier | Unknown version rejected without parsing; changed field order changes `record_fp` and is rejected; mutated fingerprint fails `record_fp` recomputation; no “best effort” acceptance | `SPECIFIED — NOT EXECUTED` |
| **NT-131** | **Appendix C parity**: compare Appendix C evidence skeleton against §5.2–§5.3 | Text search; checklist | Same 19 fields, same order, same domains, same `OPT`/`BOOL`/`HASH` definitions, same `phase` exclusion; no second encoding | `SPECIFIED — NOT EXECUTED` |

---

## 6. Change matrix against 0.9H

0.9H is not edited. The table states, for each affected anchor, what 0.9I replaces and what it preserves. Supersession is limited to F7 and F8.

| 0.9H anchor | 0.9H statement | 0.9I disposition | 0.9I location |
|---|---|---|---|
| §4.3 rule 2 | Decode only if at least one `%HH`; otherwise literal only | **PRESERVED IN SUBSTANCE, MADE EXPLICIT**: `not has_wf → TOKEN_ABSENT` | §4.3 rule 2 |
| §4.3 rule 3 | Once triggered, every `%` must be valid or `MALFORMED_ESCAPE` | **SUPERSEDED**: mixed fails closed before any pass; malformed-only is ordinary | §4.3 rule 3 |
| §4.3 pseudocode | `if does not contain %HH: return TOKEN_ABSENT` … `MALFORMED_ESCAPE → UNSAFE` | **SUPERSEDED** by detector v4 pseudocode | §4.3 |
| §4.3 rules 1, 4–10 | Literal first; strict UTF-8; NUL; depth; no storage; case; termination | **PRESERVED** | §4.3 rules 1, 5–12 |
| §4.4 | Detector tri-state semantics | **PRESERVED** | §4.6 |
| §4.5 row 10 | `%A`, `%`, `%3Ftoken%3G` all “malformed with encoding evidence” → `UNSAFE` | **SUPERSEDED**: split into mixed (`UNSAFE`) and malformed-only (ordinary) | §4.5, §4.7 |
| §4.5 row 13 | `50% off`, `100%25` → `TOKEN_ABSENT` | **PRESERVED**, now consistent with rule 2 | §4.4, §4.7 |
| §4.6 | Consumer list | **PRESERVED AND EXTENDED** with the v4 consistency points | §4.6 |
| §4.7 | Coverage limits | **PRESERVED**; explicit statement that no row is removed | §4.7 |
| §4.8 | Points to NT-91–NT-104 | **PRESERVED**, with NT-98 corrected and NT-121–NT-124 added | §4.8 |
| §5.4 steps 1–6 | Row-identity checks with a `(id,status,classification,sent_at)` export | **SUPERSEDED (evidence mechanism only)**: the invariants are preserved and made verifiable by `ROW_EVIDENCE_V1` | §5.1–§5.5 |
| §5.4 invariants | Live→redacted, others unchanged, non-sent deleted, no new row | **PRESERVED** | §5.4 |
| §5.3 count identities | Seven count identities and row sets | **PRESERVED**; counts must be derived from the evidence records | §5.4 |
| §5.5 transaction/lock | Single maintenance transaction | **PRESERVED**; captures placed inside it | §5.5 |
| §8.2 `CLASSIFY_V3` | Precedence table | **PRESERVED**; detector v4 plugged in unchanged | §4.6, §7.2 |
| §9.1 NT-98 | `%A`, `%`, `%ZZ`, `%3Ftoken%3G` → `UNSAFE` | **SUPERSEDED**: NT-98 is mixed-only | §4.8 |
| §9.1 NT-103 | `50% off`, `100%25` benign | **PRESERVED**; consistent with NT-121/NT-122 | §4.8 |
| §9.2 NT-105–NT-114 | Cohort tests | **AMENDED**: same fixtures, mandatory evidence assertions added | §5.8 |
| §10.2 S2/S6 | `before.csv` / `after.csv` `(id,status,classification,sent_at,marker flags)` | **SUPERSEDED**: `before.ndjson` / `after.ndjson` `ROW_EVIDENCE_V1` | §5.5, §8 |
| §10.4 | Verification counts and scan | **PRESERVED**, with `N_PCT_MALFORMED_ONLY` added as a diagnostic | §8 |
| Appendix C | Detector/classifier skeleton, no evidence record | **SUPERSEDED**: skeleton v4 with evidence record | Appendix C |

**Statements that remain in force unchanged.** The F4 strategy choice (Option A, bounded strict decoding), the F5 four-cohort partition and identities, the F6 Contract A/Contract B split, the exact-eligibility worker gate, `AUTH_KIND_RE_V1`, the non-auth allowlist, `last_error` inclusion, redaction-never-deletion for sent rows, quarantine for unknown status and invalid markers, G-4.1–G-4.22, G-J, G-K, DST work, O11’s four prerequisites, `G2 = PARTIAL`, O10/O12 `PENDING`, Phase 1 unauthorized and worker activation disabled. No superession in this table moves any gate.

---

## 7. Consolidated controls, classifier impact and gates

### 7.1 Consolidated control list

| Control | Requirement | Status |
|---|---|---|
| **C-7.1** | Exactly one detector, `detect_token_content_v1` v4 | `DOCUMENTED` |
| **C-7.2** | Literal scan before percent analysis | `DOCUMENTED` |
| **C-7.3** | `not has_wf` → `TOKEN_ABSENT` (malformed-only is ordinary) | `DOCUMENTED` |
| **C-7.4** | `has_wf and has_mf` → `UNSAFE_TO_DECODE` before any pass | `DOCUMENTED` |
| **C-7.5** | Valid-only → strict decode, at most two passes | `DOCUMENTED` |
| **C-7.6** | Invalid UTF-8 / NUL / residual escape → `UNSAFE_TO_DECODE` | `DOCUMENTED` |
| **C-7.7** | No decoded or raw text stored, logged or exported | `DOCUMENTED` |
| **C-7.8** | All consumers use v4; no direct regex in executable paths | `DOCUMENTED`; `SPECIFIED — NOT EXECUTED` as NT-104/NT-124 |
| **C-7.9** | Coverage set unchanged; limits stated | `DOCUMENTED` |
| **C-7.10** | `N_PCT_MALFORMED_ONLY` is diagnostic, not a gate | `DOCUMENTED` |
| **C-8.1** | One `ROW_EVIDENCE_V1` record per row per capture | `DOCUMENTED` |
| **C-8.2** | Complete field set sufficient for every §5.4 comparison | `DOCUMENTED` |
| **C-8.3** | Canonical length-prefixed, domain-separated SHA-256 encoding | `DOCUMENTED` |
| **C-8.4** | Explicit NULL vs empty distinction | `DOCUMENTED` |
| **C-8.5** | Deterministic file encoding and sort order | `DOCUMENTED` |
| **C-8.6** | No raw token, token-bearing content or PII in evidence | `DOCUMENTED` |
| **C-8.7** | Hash of before file recorded before mutation | `DOCUMENTED` |
| **C-8.8** | Independent verification with recomputation, not trust | `DOCUMENTED` |
| **C-8.9** | Version freeze; unknown version rejected | `DOCUMENTED` |
| **C-8.10** | Residual confirmation-attack risk recorded, keyed mode not authorized | `DOCUMENTED` |

### 7.2 Classifier impact

`CLASSIFY_V3` is **not** renumbered or restructured. Its six inputs, precedence order and outputs are unchanged. The only change is the behaviour of `D(x)` for percent inputs, as defined in §4.3. Concretely:

| Precedence step | Effect of F7 on the classifier |
|---|---|
| 1 (unknown status) | None |
| 2 (`last_error` is marker) | None; marker equality is literal |
| 3 (one marker only) | None |
| 4 (marker on non-sent) | None |
| 5/6 (`sent_at` audit integrity) | None |
| 7–9 (sent marker rows, `D(last_error)`) | A malformed-only `last_error` is now `TOKEN_ABSENT` like any ordinary text; previously the text was ambiguous |
| 10–11 (non-auth kind, content) | Malformed-only content is `TOKEN_ABSENT`; mixed is `UNSAFE` |
| 12 (auth kind, content) | Same substitution; `TOKEN_PRESENT` and `UNSAFE` outcomes unchanged |
| default | None |

The net classification change is confined to fields that are malformed-only. Under 0.9H they were `TOKEN_ABSENT` by the algorithm and `UNSAFE` by NT-98; 0.9I fixes them to `TOKEN_ABSENT` and removes the contradiction. No row that was `AUTH_LIVE` becomes less protected: `AUTH_LIVE` requires `TOKEN_PRESENT`, which is unchanged.

### 7.3 Gates and status (unchanged)

| Gate / item | 0.9I position |
|---|---|
| G-4.1–G-4.22 | Unchanged; no new gate created |
| G-J / G-K | Unchanged |
| G2 | **`PARTIAL`** — not closed, not moved |
| O10 / O12 | **`PENDING`**, G2-only |
| O1–O9, O11, `D-Q2`, `D-Q5` | Preserved; O11’s four prerequisites intact |
| `OD-5` | **`BLOCKED`** for live database evidence |
| Worker activation | **Disabled / `BLOCKED`** until all gates have executed evidence |
| Phase 1 | **Unauthorized** |
| New OD | **None created** |

### 7.4 Acceptance criteria for the F7/F8 corrections

The corrections are acceptable for re-review when all of the following hold:

1. §4.4 is internally consistent with §4.3 and all nine consumers in §4.6.
2. NT-98 is mixed-only and NT-121–NT-124 cover malformed-only, valid-only, the boundary matrix and shared semantics.
3. `ROW_EVIDENCE_V1` contains every field needed for every §5.4 predicate, and §5.4 maps each predicate to a field.
4. The canonical encoding distinguishes NULL from empty and from a boundary shift, and is session-time-zone independent.
5. No ordinary evidence field can carry raw token-bearing content or PII.
6. The before hash is defined as taken before mutation.
7. Independent verification recomputes rather than trusts.
8. Every test row is `SPECIFIED — NOT EXECUTED`; nothing is reported passed.

These are documentary acceptance criteria. Satisfying them is not a test result and does not approve implementation.

---

## 8. Verification plan v4

This supersedes 0.9H §10.2 S2/S6 and the evidence description in §10.3 for F8, and 0.9H §10.4 for the detector assertions. The step order, lock, isolation and commit rule of 0.9H §5.5 and §10.2 are preserved.

### 8.1 Preconditions (all must hold before S0)

1. `OD-5` owner authorization for an authorized disposable or staging database, and a signed backup marker per 0.9F §4.4.1.
2. A quiesce confirmation with evidence that no worker or scheduler holds a claim.
3. A pinned checkout; the branch and commit are recorded in the bundle.
4. The verifier is identified and is not the cleanup operator.
5. The evidence output location is access-controlled and confirmed empty.

None of these is satisfied in this document. The whole plan is **`BLOCKED — OD-5`** at execution.

### 8.2 Sequence (documentary specification)

```text
S0  Quiesce workers/schedulers; record quiesce evidence.
S1  BEGIN ISOLATION LEVEL REPEATABLE READ;
    LOCK TABLE public.notification_outbox IN SHARE ROW EXCLUSIVE MODE;
S2  Baseline:
      classify every row with CLASSIFY_V3 (detector v4)
      emit ROW_EVIDENCE_V1 phase='before' -> before.ndjson (sorted by row_id)
      SHA-256(before.ndjson) recorded BEFORE any mutation
      derive N_SENT_AUTH_LIVE_BEFORE, N_SENT_AUTH_REDACTED_BEFORE,
             N_SENT_TOTAL_BEFORE, N_TOTAL_BEFORE, N_PCT_MALFORMED_ONLY
S3  Redact every sent AUTH_LIVE row:
      subject := '[redacted:auth-secret]';
      body    := '[redacted:auth-secret]';
      last_error := NULL;
      preserve id, clinic_id, kind, recipient_email, dedupe_key,
               attempts, sent_at, scheduled_at, status, created_at
      capture N_REDACTED_THIS_RUN
S4  Delete every non-sent AUTH_LIVE row with status IN ('pending','failed');
      capture N_DELETED; never delete a sent row
S5  Do not touch NOT_AUTH_SENSITIVE, AUTH_REDACTED, quarantine or unknown-status rows.
S6  After capture:
      classify every surviving row with CLASSIFY_V3 (detector v4)
      emit ROW_EVIDENCE_V1 phase='after' -> after.ndjson (sorted by row_id)
      SHA-256(after.ndjson) recorded before COMMIT
S7  Verify, in the same transaction:
      §5.4 class table and set identities
      count identities of 0.9H §5.3, derived from the records
      every record_fp recomputation
      no after-only row_id
      COMMIT only if every check holds; otherwise ROLLBACK
S8  Independent read-only verification while quiesce still holds:
      recompute file hashes; apply §5.4; emit MEETS/FAILS CONTRACT
S9  Release quiesce only after S8 completes.
```

### 8.3 What the planner must not do

- Must not compute `SHA-256(before.ndjson)` after S3/S4. That hash would not evidence the before state.
- Must not export raw `subject`, `body`, `last_error`, `recipient_email`, `dedupe_key`, `clinic_id` or `kind`.
- Must not use CSV or session-dependent timestamp rendering.
- Must not compare only counts. Count equality with a wrong row set is a failure (§5.4).
- Must not run the verifier in the same session that performed the mutation.
- Must not treat `MEETS CONTRACT` as a test pass or as G2 closure.

### 8.4 Detector assertions in verification

For every row, the after capture records `subject_scan`, `body_scan`, `last_error_scan`. The verifier checks:

1. For every after row with both markers and `last_error_is_null`, each scan is `TOKEN_ABSENT` (the marker itself and NULL must not be read as token-bearing).
2. `N_TOKEN_SCAN_AFTER = 0`, `N_TOKEN_SCAN_LAST_ERROR_AFTER = 0`, `N_TOKEN_DECODE_UNSAFE_AFTER = 0` for activation, computed with v4.
3. A row whose before `subject_scan` was `TOKEN_PRESENT` and whose after `subject_scan` is not `TOKEN_ABSENT` did not get a clean redaction and fails.
4. `N_PCT_MALFORMED_ONLY_BEFORE/AFTER` is reported. A difference is expected only if a deleted or redacted row contained malformed-only text; it is diagnostic, not a gate.

### 8.5 Evidence bundle contents

As §5.5. The bundle is `ROW_EVIDENCE_V1`-only. No `before.csv`/`after.csv` file is produced or accepted; 0.9H’s CSV names are superseded.

### 8.6 Execution status

Every step S0–S9 is **`BLOCKED — OD-5`**. No step has been executed. No file named `before.ndjson` or `after.ndjson` exists. No hash in this document is an executed hash except the document-preservation hashes in §11, which are documentary hashes of files, not run evidence.

---

## 9. Residuals, unresolved items and owner decisions

### 9.1 Residual risk (F7)

| Residual | Description | Mitigation / position |
|---|---|---|
| R-7.1 | Malformed-only text with no well-formed escape is `TOKEN_ABSENT`; a token hidden in a non-percent encoding is not seen | Out of the claimed coverage set (§4.7); rotation (`OD-13`) is the true mitigation |
| R-7.2 | Mixed text is quarantined and blocks activation until resolved | Intended fail-closed; manual resolution under an approved rule |
| R-7.3 | Depth is two; triple encoding that decodes to plain text without a residual escape is not decoded | Stated limit; residual escape is quarantined |
| R-7.4 | Detector behaviour in target PostgreSQL is specified but `NOT VERIFIED` | NT-121–NT-124 are `SPECIFIED — NOT EXECUTED`; no decoder exists |
| R-7.5 | Ordinary text containing `%` is not quarantined, so a future consumer could treat `%` as dangerous | §4.6 is the single consumer list; a new consumer is a defect |

### 9.2 Residual risk (F8)

| Residual | Description | Mitigation / position |
|---|---|---|
| R-8.1 | SHA-256 fingerprints allow a confirmation attack for a low-entropy guessed value | Evidence is access-controlled (§5.7); keyed mode would need an owner decision and is not created here |
| R-8.2 | Fingerprint equality assumes collision resistance | Stated assumption (§5.6); SHA-256 is the approved choice in this document |
| R-8.3 | `audit_fp` hides the audit fields, so a verifier cannot inspect them, only compare them | Integrity is preserved; content confidentiality is intentional |
| R-8.4 | No evidence bundle exists | Entire plan `BLOCKED — OD-5` |
| R-8.5 | `LEN` is `u32be`; an oversized field fails the capture | Fail closed, no truncation (§5.6) |
| R-8.6 | Retention period not fixed | Owner decision; not an OD created here |

### 9.3 Owner decisions

No owner decision is created, renumbered, reused or closed by 0.9I. Specifically:

| Decision | 0.9I position |
|---|---|
| `OD-4` (decode at ingest?) | Open; not decided here |
| `OD-5` (live DB access) | **`BLOCKED`**; the sole execution blocker |
| `OD-7`, `OD-8`, `OD-9` | Open; untouched |
| `OD-13` (rotation) | Open; still the only true mitigation |
| `OD-16` | `NEEDS OWNER DECISION`; separate, non-blocking |
| `OD-17`, `OD-18` | Open; untouched |
| `OD-19` | Unassigned; not used |
| Retention period for the evidence bundle | `NEEDS OWNER DECISION`; deliberately not assigned an OD number |
| Keyed fingerprint mode | `NEEDS OWNER DECISION`; deliberately not assigned an OD number |

The two deliberately unnumbered items are recorded as needs, not as decisions. They do not consume `OD-19`.

### 9.4 Unresolved issues in 0.9I

1. No independent reviewer has yet reviewed 0.9I. The status is “ready for re-review”, not “approved”.
2. The F7 behaviour is specified, not executed. Target-PostgreSQL behaviour of the eventual implementation is `NOT VERIFIED`.
3. The F8 encoder and verifier are specified, not implemented. No bundle exists.
4. Live schema, status values, constraints and content are `BLOCKED — OD-5`.
5. The confirmation-attack residual has no cryptographic fix in this version.

These are stated so that the re-review does not mistake a complete document for complete evidence.

---

## 10. Cross-document reference map

| Topic | Authoritative source after 0.9I | Superseded / re-pointed |
|---|---|---|
| `TOKEN_CONTENT_RE_V1` literal | 0.9G §6.2 (single source, unchanged) | — |
| Detector algorithm and percent classes | **0.9I §4.2–§4.3** | 0.9H §4.3 rules 2–3 and pseudocode |
| Required percent behaviour | **0.9I §4.4** | 0.9H §4.5 row 10 (split) |
| Malformed-only policy | **0.9I §4.5** | 0.9H's implied rule 3 reading |
| Consumer list | **0.9I §4.6** | 0.9H §4.6 (extended) |
| Coverage limits | 0.9H §4.7, restated in **0.9I §4.7** | No scope change |
| NT-98 | **0.9I §4.8** (mixed-only) | 0.9H §9.1 NT-98 |
| NT-121–NT-124 | **0.9I §4.8** | New |
| Sent cohorts and count identities | 0.9H §5.2–§5.3 (unchanged) | 0.9G §6.6–§6.7 (already superseded) |
| Row-identity invariants | 0.9H §5.4, made verifiable in **0.9I §5.4** | 0.9H §5.4 export mechanism |
| Evidence record and encoding | **0.9I §5.2–§5.3** | 0.9H §5.4 step 1, §10.2 S2/S6 |
| Evidence capture, hashing, retention, verification | **0.9I §5.5** | 0.9H §5.4 steps 5–6, §10.2 |
| Privacy rules for evidence | **0.9I §5.7** | New |
| NT-105–NT-114 | 0.9H §9.2, **amended by 0.9I §5.8** | 0.9H evidence assertions |
| NT-125–NT-131 | **0.9I §5.8** | New |
| `CLASSIFY_V3` precedence | 0.9H §8.2 (unchanged) | 0.9G §5.4, 0.9F §4.2.1 |
| Contract A / Contract B | 0.9H §6 (unchanged) | — |
| Worker gate | 0.9H §7.5 (unchanged) | — |
| Verification sequence | **0.9I §8** | 0.9H §10.2 for S2/S6 and evidence |
| OD register | 0.9C (unchanged) | — |
| Outbox skeleton | **0.9I Appendix C** | 0.9H Appendix C |
| Tracker entry | `STAGE4_SECURITY_REMEDIATION.md` §33 (append-only) | §32 remains |

**Precedence rule.** For F7 and F8 topics, 0.9I governs over 0.9H. For all other topics, 0.9H governs over 0.9G/0.9F, and 0.9I does not speak. Where 0.9I and an earlier document agree, the earlier document is still valid and is not re-enacted.

---

## 11. Consistency results and final status

### 11.1 Documentary checks performed

These are **`DOCUMENTARY CHECK PASSED`**. They are text-level checks of this document and of file preservation. They are not tests, not database checks and not implementation checks.

| # | Check | Result |
|---|---|---|
| D-1 | Every percent class in §4.2 is mutually exclusive and exhaustive | `DOCUMENTARY CHECK PASSED` |
| D-2 | Every input required by the review appears in §4.4 with a deterministic result | `DOCUMENTARY CHECK PASSED` |
| D-3 | §4.3, §4.4, §4.6, §4.7, §4.8, §8 and Appendix C use one percent semantics | `DOCUMENTARY CHECK PASSED` |
| D-4 | NT-98 is mixed-only and no longer claims `%A`, `%`, `%ZZ` are unsafe | `DOCUMENTARY CHECK PASSED` |
| D-5 | NT-121–NT-124 exist and are `SPECIFIED — NOT EXECUTED` | `DOCUMENTARY CHECK PASSED` |
| D-6 | Every §5.4 predicate maps to a `ROW_EVIDENCE_V1` field | `DOCUMENTARY CHECK PASSED` |
| D-7 | The record has no raw content or PII field and no reversed fingerprint | `DOCUMENTARY CHECK PASSED` |
| D-8 | Canonical encoding distinguishes NULL/empty/boundary; timestamp is session-independent | `DOCUMENTARY CHECK PASSED` |
| D-9 | Before-hash-before-mutation and independent verification are specified | `DOCUMENTARY CHECK PASSED` |
| D-10 | NT-105–NT-114 carry the mandatory evidence assertion and remain `SPECIFIED — NOT EXECUTED` | `DOCUMENTARY CHECK PASSED` |
| D-11 | NT-125–NT-131 exist and are `SPECIFIED — NOT EXECUTED` | `DOCUMENTARY CHECK PASSED` |
| D-12 | No new OD is created; `OD-19` is unused; `OD-5` remains `BLOCKED` | `DOCUMENTARY CHECK PASSED` |
| D-13 | G2 `PARTIAL`, O10/O12 `PENDING`, Phase 1 unauthorized, worker disabled | `DOCUMENTARY CHECK PASSED` |
| D-14 | 0.9H and all earlier documents are byte-identical (hash table below) | `DOCUMENTARY CHECK PASSED` |
| D-15 | Tracker §§1–§32 preserved; §33 and additive header/§0 mentions only | `DOCUMENTARY CHECK PASSED` |

`DOCUMENTARY CHECK PASSED` on D-14 and D-15 is a preservation check of file bytes, not a claim that the documentation is correct or that any control works.

### 11.2 Test-status summary

| Group | IDs | Count | Status |
|---|---|---|---|
| Corrected F7 test | NT-98 | 1 | `SPECIFIED — NOT EXECUTED` |
| New F7 tests | NT-121–NT-124 | 4 | `SPECIFIED — NOT EXECUTED` |
| Amended F8 cohort tests | NT-105–NT-114 | 10 | `SPECIFIED — NOT EXECUTED` |
| New F8 tests | NT-125–NT-131 | 7 | `SPECIFIED — NOT EXECUTED` |
| Total touched by 0.9I | — | 22 | **all `SPECIFIED — NOT EXECUTED`** |

NT-01–NT-104 other than NT-98 are unchanged by 0.9I and retain their prior status in 0.9H. No test in this document is reported passed, failed, green, executed or verified at runtime. The next free NT identifier after 0.9I is **NT-132**.

### 11.3 Preservation hashes

Computed over the exact bytes on disk after writing 0.9I and before appending tracker §33. These are documentary hashes.

| File | Bytes | SHA-256 |
|---|---|---|
| `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | 57,430 | `a472f601ac46d4230eaffd89ea277e9dd6def4b4026a7218fb0a08df8e1b59f1` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` | 181,465 | `b8d4a3249bb1c1623602c76c718fb0527d2488e54adcd539875e9e4b68cfb399` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` | 117,333 | `3cc9bf6e64e19c5c4c13436bdd4f7cb3e602b2a0df9fe12f8b1b2ef5c48b0051` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` | 134,590 | `c6521cbc2a33b59ae2c5edfdd1775deecd8514fb886f3e95b95332960693048d` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` | 86,992 | `2a05708224d1ea01810b770a8dafd40b71a8b275e03cb588382e02f359a1ee88` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md` | 97,704 | `5f4097e80c2065ec31cad05bbdb8139590a1fb99e49f36e55f3bfe4fff8a68e2` |

These values match the pre-edit values in §2.1. 0.9B and the Phase 0 documents are also unchanged and are not hashed here; their preservation is covered by the tracker’s append-only discipline and by the final `git status`.

### 11.4 Final status

**`0.9I DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**

This status means exactly: the two findings F7 and F8 from the review of 0.9H are corrected in text, with consistent semantics across every consumer, a complete evidence contract, updated tests and an updated verification plan; and the document is ready for a reviewer who has not written it. It does **not** mean any of the following:

- that 0.9I has been independently reviewed or approved;
- that F7 or F8 is implemented, or that any test has run;
- that G2 is closed, that Stage 5 or Phase 1 is authorized, or that the worker may be activated;
- that any live database fact has been verified;
- that `OD-5` is resolved.

**Preserved verdicts.** 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`. 0.9D, 0.9E, 0.9F, 0.9G and 0.9H remain `... READY FOR INDEPENDENT RE-REVIEW` as previously recorded. No verdict is rewritten, upgraded or downgraded.

---

## Appendix A — 0.9H anchors superseded

For traceability, the exact 0.9H statements that 0.9I replaces for F7 or F8. The 0.9H file is unchanged.

| Anchor | 0.9H text (paraphrased with key terms verbatim) | Replaced by |
|---|---|---|
| §4.3 rule 2 | “if field does not contain at least one well-formed `%HH`: return `TOKEN_ABSENT`” | §4.3 rule 2 (preserved, now explicitly named “ordinary text”) |
| §4.3 rule 3 | “once triggered, every `%` must be followed by exactly two hexadecimal digits” | §4.3 rules 3 and 5 (mixed fails closed; malformed-only never triggers) |
| §4.5 row 10 | “Malformed encoded input (`%3Ftoken%3G`, `%A`, `%`) with encoding evidence → `UNSAFE_TO_DECODE`” | §4.4 and §4.7 (split) |
| §5.4 step 1 | “capture a cohort export containing `(id, status, classification, sent_at)`” | §5.2, §5.3 |
| §5.4 step 3 | “`subject` and `body` exactly the marker, `last_error IS NULL`, all other audit fields unchanged” | Preserved as a requirement; §5.4 now maps each to a field |
| §5.4 step 5 | “SHA-256 of the before file before cleanup” | §5.5 (made explicit and ordered) |
| §9.1 NT-98 | “`%3Ftoken%3G`, `%A`, trailing `%`, `%ZZ` → `MALFORMED_ESCAPE`; `UNSAFE`” | §4.8 NT-98 (mixed-only) |
| §9.2 NT-105–NT-114 | Cohort assertions without an evidence record | §5.8 (amended) |
| §10.2 S2 | “export `(id, status, classification, sent_at, marker flags)` to `before.csv`” | §8.2 S2 (`ROW_EVIDENCE_V1`) |
| §10.2 S6 | “export ... to `after.csv`” | §8.2 S6 |
| Appendix C | Detector and classifier skeleton, no evidence record | Appendix C of this document |

## Appendix B — Questions for the independent re-review

1. **F7 boundary.** Is “malformed-only with no well-formed escape is ordinary text” an acceptable fail-open boundary, given that such a field cannot decode to a token? If not, what evidence would justify quarantining it without quarantining `50% off`?
2. **Mixed classification.** Does pre-decode rejection of any `has_wf and has_mf` value cover every case where a permissive decoder and a strict decoder would disagree?
3. **Depth.** Is two passes the correct bound for the intended token population, or should it be tied to a measured encoding distribution (`OD-5`)?
4. **F8 completeness.** Does §5.2 contain every field needed to decide every §5.4 predicate? Identify any predicate that still lacks a field.
5. **Fingerprint choice.** Is unkeyed domain-separated SHA-256 acceptable for evidence equality, with the confirmation-attack residual recorded, or is a keyed mode required before implementation?
6. **Canonicalization.** Are `LEN`/`OPT`/`BOOL` and the `canon_ts` definition sufficient to make two honest encoders byte-identical?
7. **Volume.** For a large outbox, is a full NDJSON capture of every row acceptable, or is a bucketed capture with per-bucket hashes needed? If bucketed, which identities must remain exact?
8. **Independent verification.** Is recomputation of every `record_fp` adequate, or must the verifier also recompute `audit_fp` from the raw audit tuple?
9. **Retention.** Should the evidence bundle follow the security change record, the database backup, or a shorter period?
10. **Residuals.** Are R-7.1–R-7.5 and R-8.1–R-8.6 stated honestly and completely, with no residual downgraded to “acceptable” without an owner decision?

## Appendix C — Outbox detector and evidence skeleton v4 (non-executable)

Documentation only. Not valid SQL, not parsed by PostgreSQL, contains no live DDL and must not be applied. Names and shapes only.

```text
-- CURRENT, SOURCE-DERIVED STATUS CONTRACT (Contract A; unchanged)
CURRENT_STATUSES_V1 := ('pending', 'sent', 'failed')
CURRENT_NON_SENT_V1 := ('pending', 'failed')
CURRENT_SENT_V1     := ('sent')

-- FUTURE ONLY (Contract B; must not appear in any current predicate)
FUTURE_STATUSES_PROPOSED := ('sending', 'retrying')

-- F7: percent classes (normative definitions; see 0.9I 4.2)
PCT(x)  := positions of '%' in x
WF(x)   := { i in PCT(x) | i+2 < len(x) and is_hex(x[i+1]) and is_hex(x[i+2]) }
MF(x)   := PCT(x) \ WF(x)
-- field class: ordinary (not has_wf) | valid-only (has_wf and not has_mf) | mixed (has_wf and has_mf)

-- F7: ONE CANONICAL DETECTOR (specification only)
app_private.detect_token_content_v1(p_field text) RETURNS text
  -- returns 'TOKEN_PRESENT' | 'TOKEN_ABSENT' | 'UNSAFE_TO_DECODE'
  -- null -> TOKEN_ABSENT
  -- literal scan with TOKEN_CONTENT_RE_V1 (single source: 0.9G 6.2) -> TOKEN_PRESENT
  -- not has_wf -> TOKEN_ABSENT                       (malformed-only is ordinary)
  -- has_wf and has_mf -> UNSAFE_TO_DECODE           (mixed fails closed, no pass)
  -- valid-only -> at most two strict decode passes
  -- invalid UTF-8 / NUL / residual escape -> UNSAFE_TO_DECODE
  -- never stores, logs or returns decoded text

-- ONE CANONICAL CLASSIFIER (v3; unchanged six inputs)
app_private.classify_outbox_row(
  p_status text, p_kind text, p_subject text, p_body text,
  p_last_error text, p_sent_at timestamptz) RETURNS text

-- F8: evidence primitives
u32be(n)   := 4-byte unsigned big-endian
U(c)       := strict UTF-8 bytes of c
OPT(f)     := 0x00 if f is null else 0x01 || u32be(len(U(f))) || U(f)
BOOL(b)    := 0x01 if true else 0x00
HASH(d, p) := lowercase_hex(SHA-256(U(d) || 0x00 || p))
D_SUBJECT    := 'ROW_EVIDENCE_V1.subject'
D_BODY       := 'ROW_EVIDENCE_V1.body'
D_LAST_ERROR := 'ROW_EVIDENCE_V1.last_error'
D_AUDIT      := 'ROW_EVIDENCE_V1.audit'
D_RECORD     := 'ROW_EVIDENCE_V1.record'
canon_ts(t)  := to_char((t AT TIME ZONE 'UTC'), 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"')
MARKER       := '[redacted:auth-secret]'

-- F8: one record per row per capture (19 fields, this order)
ROW_EVIDENCE_V1 := {
  evidence_version, run_id, phase, row_id, status, classification, sent_at,
  subject_fp, body_fp, last_error_fp,
  subject_is_marker, body_is_marker, last_error_is_marker, last_error_is_null,
  subject_scan, body_scan, last_error_scan,
  audit_fp, record_fp
}
-- subject_fp    = HASH(D_SUBJECT,    OPT(subject))
-- body_fp       = HASH(D_BODY,       OPT(body))
-- last_error_fp = HASH(D_LAST_ERROR, OPT(last_error))
-- audit_fp      = HASH(D_AUDIT, OPT(clinic_id) || OPT(kind) || OPT(recipient_email)
--                       || OPT(dedupe_key) || OPT(attempts::text)
--                       || OPT(canon_ts(scheduled_at)) || OPT(canon_ts(created_at)))
-- record_fp     = HASH(D_RECORD, fields 1-18 in order, excluding 'phase' and 'record_fp')
-- file: NDJSON, LF, UTF-8 no BOM, sorted by row_id, no trailing newline

-- F8: capture order (inside the 0.9H 5.5 maintenance transaction)
before capture -> SHA-256(before.ndjson) BEFORE mutation
redact sent AUTH_LIVE -> delete non-sent AUTH_LIVE ('pending','failed')
after capture -> SHA-256(after.ndjson) before COMMIT
verify 0.9I 5.4 + 0.9H 5.3 -> COMMIT else ROLLBACK
independent read-only verification while quiesce holds
```

No statement above is executable, and no object above is created by this document.

---

End of 0.9I.
