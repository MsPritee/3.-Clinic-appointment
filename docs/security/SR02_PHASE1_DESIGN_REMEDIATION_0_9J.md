# SR-02 Phase 1 — Independent Row-Evidence Attestation and Integrity Correction 0.9J

**Date:** 2026-11-13
**Document class:** Design/documentation correction only; input to independent re-review. No implementation.
**Status:** Documentation only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, container or deployment was performed or changed. No database was contacted. No SQL, Alembic, pytest or any other database-touching command was executed. No container was started. No cleanup, redaction, deletion or evidence capture was performed. Phase 1 remains **unauthorized**. G2 remains **`PARTIAL`**. O10 and O12 remain `PENDING`. Worker activation remains **disabled**. `OD-5` remains **`BLOCKED`**. `OD-16` remains **`NEEDS OWNER DECISION`**.
**Artifact under correction:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9I.md`. 0.9I is **not** edited. This document states each correction and anchors it to the exact 0.9I text it supersedes. Where 0.9I and this document differ on evidence authenticity, independent verification or integrity anchoring, this document governs; 0.9I governs everywhere else. The valid F7 detector correction and the valid parts of the F8 record design in 0.9I are preserved.
**Finding input:** F8 as recorded by the independent review of 0.9I, resolved here into **F9** (independent verification against actual row state) and **F10** (tamper-resistant evidence anchoring). No separate review artifact exists in the working tree; this document does not invent review evidence and does not claim that any reviewer has re-reviewed this correction.

## Status vocabulary

| Term | Meaning in this document |
|---|---|
| `DOCUMENTED` | A design statement exists in this document. Nothing was implemented, executed or deployed. |
| `SPECIFIED — NOT EXECUTED` | A test or check has a fixture, an operation and an expected result, but no code, SQL, database, verifier or evidence exists. It has not been run. |
| `DOCUMENTARY CHECK PASSED` | A text-level or file-byte check of this document was performed by its author. It is not a test, a database check or an implementation check. |
| `MEETS CONTRACT` | An evidence disposition: every required verification layer in §4.2 completed **and** matched, including DB-side correspondence and a verified integrity anchor. It is not a test pass, a control pass or an authorization. |
| `FAILS CONTRACT` | An evidence disposition: a required comparison was performed and did not match. It is a run failure. |
| `INCOMPLETE — BLOCKED` | An evidence disposition: at least one required check could not be performed, or its authenticity could not be established. It can never be upgraded to `MEETS CONTRACT`. |
| `NOT VERIFIED` | A behaviour that is specified but has no execution evidence. |
| `BLOCKED` | Cannot proceed without an owner authorization, currently `OD-5` for every live database fact, or without an integrity anchor that does not exist. |
| `NEEDS OWNER DECISION` | A choice the author is not authorized to make: key, credential, signing identity, external service, retention period or approval. Marked, never invented. |

The four evidence dispositions are mutually exclusive for a single verification result, with precedence stated in §4.8. No document in this chain claims a test pass.

## 0. Executive summary

### 0.1 The finding

0.9I replaced the incomplete `(id, status, classification, sent_at)` export with `ROW_EVIDENCE_V1`, a 19-field NDJSON record per row per capture, and specified that an independent verifier "recomputes" the evidence. That was an improvement in record completeness but not in independence. The independent review found two defects that 0.9I does not close:

1. **F9 — independent verification is not independent of the evidence.** 0.9I's verifier recomputes `record_fp` from the record's own fields, recomputes the file SHA-256, and compares `audit_fp` across captures. Every input is supplied by the same evidence bundle. Nothing in that procedure checks that the database row produced `subject_fp`, `body_fp`, `last_error_fp`, the marker booleans, the detector tri-states, `audit_fp` or `sent_at`. A fabricated record that is internally consistent passes. `record_fp` proves self-consistency, not database correspondence.
2. **F10 — the integrity evidence is stored inside the thing it protects.** 0.9I stores the before/after hashes and the verifier result in the same mutable bundle as the files. Whoever can rewrite a file can rewrite its hash, and whoever can rewrite both can rewrite the verifier result. There is no independently controlled record of what the bundle was, when it was captured or who verified it. In addition, `phase` is deliberately excluded from `record_fp`, so the same record bytes can validly appear in both files and 0.9I provides no manifest-level binding of a file to its phase.

### 0.2 What 0.9J corrects

| Finding | 0.9J correction | Section |
|---|---|---|
| **F9** | A six-layer trust boundary separates file-format validity, record self-consistency, file-hash integrity, evidence-to-actual-row correspondence, capture authenticity and final row-set/cleanup verification. Independent verification requires a DB-side derivation of every fingerprint, marker/NULL predicate, detector tri-state, `audit_fp` subfield and `sent_at` from the actual row, compared to the evidence, on a verified baseline view, before deleted rows are removed. | §4 |
| **F9** | A before-state contract that fixes when the verifier obtains its read-only view, how it proves the same database/run/baseline, how it derives values without exporting raw content, and how isolation, lock and quiesce prevent an inconsistent comparison. Rows later deleted are validated before deletion and never assumed recoverable. | §4.4, §4.7 |
| **F9** | An after-state contract for surviving rows, with a mandatory honest disposition. A verifier that cannot validate a required field returns `INCOMPLETE — BLOCKED`; it must never return `MEETS CONTRACT`. | §4.5, §4.8 |
| **F9** | A database-side comparison design that returns only per-field comparison results and fingerprints, never raw `subject`, `body`, `last_error`, `recipient_email`, `dedupe_key`, `clinic_id` or `kind`. Not implemented. | §4.7 |
| **F10** | `EVIDENCE_MANIFEST_V1` binds run ID and attempt ID, branch and commit, non-secret database/environment identity, the evidence version, each phase to one filename and one SHA-256, ordered capture events, deployed detector/classifier digests, verifier identity and disposition. | §5.2, §5.3 |
| **F10** | Candidate integrity anchors — independently controlled append-only store, detached signature/attestation, trusted timestamp/transparency log, or a hybrid — with criteria and explicit `NEEDS OWNER DECISION` items. No key, credential, signing identity, service or retention period is invented. | §5.4–§5.7 |
| **F8 claims** | A claim-by-claim reconciliation replaces every overstated 0.9I statement about independent verification, fingerprint recomputation, marker equality and tamper resistance. | §6 |
| **Procedure** | Verification plan v5 (V0–V12) makes DB correspondence a precondition of mutation and an anchored manifest a precondition of any `MEETS CONTRACT`. | §7 |
| **Tests** | NT-125, NT-127, NT-128, NT-129, NT-130 and NT-131 are amended. NT-132–NT-141 are added for the ten required attacks. Every row is `SPECIFIED — NOT EXECUTED`. | §8 |

### 0.3 What 0.9J preserves

0.9J does not reopen F7. Detector v4 semantics are preserved exactly, including the ordinary (`not has_wf`), valid-only (`has_wf and not has_mf`) and mixed (`has_wf and has_mf`) field classes; malformed-only text remains ordinary and resolves to `TOKEN_ABSENT` after the literal scan; mixed text remains `UNSAFE_TO_DECODE` before any pass; invalid UTF-8, NUL and a residual escape after depth 2 remain fail-closed. The `ROW_EVIDENCE_V1` field set, encoding, domains, `OPT`/`BOOL`/`HASH`, `canon_ts`, marker constant, `record_fp` definition and `phase` exclusion are preserved as the evidence record format. 0.9J changes what the verifier must **do** with that format, not the format itself. F4–F6 decisions, the four sent cohorts and count identities, Contract A `pending|sent|failed`, future-only Contract B `sending|retrying`, exact worker eligibility, `CLASSIFY_V3`, O1–O9/O11, `D-Q2`, `D-Q5`, O11's four prerequisites, `OD-5 = BLOCKED`, `OD-16 = NEEDS OWNER DECISION`, `G2 = PARTIAL`, O10/O12 `PENDING`, worker disabled and Phase 1 unauthorized are preserved.

### 0.4 Deliverable map

| Deliverable | Content |
|---|---|
| This document | F9/F10 correction, reconciliation, verification plan v5, amended and new tests |
| `STAGE4_SECURITY_REMEDIATION.md` §34 | Append-only status entry for 0.9J plus additive header and §0 mentions |
| Unchanged | 0.9C–0.9I and every earlier historical document, byte-for-byte |

## 1. Scope, authority and method

### 1.1 Objective

Define, in documentary form only, an independent verification contract that validates `ROW_EVIDENCE_V1` against the actual database rows that produced it, and an integrity anchor that binds the evidence bundle to its run, phase, capture order and verifier, such that a before/after swap, a same-bundle hedge or a fabricated-but-self-consistent record cannot be accepted as `MEETS CONTRACT`.

### 1.2 Non-negotiable constraints

1. Documentation only. No code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, secret, environment variable, database connection, query, test execution, worker or container start, cleanup, redaction, deletion, evidence capture, deployment, commit, tag, push, merge or rebase.
2. No authorization of Phase 1 and no resolution of `OD-5` or any other owner decision.
3. No reopening of F7, F4–F6, the classifier, the worker gate, the booking contracts, the DST decisions or unrelated architecture.
4. All prior documents remain byte-for-byte unchanged.
5. Every test remains `SPECIFIED — NOT EXECUTED`. No test is executed or reported passed.
6. No raw token-bearing content, credential or PII is placed in ordinary evidence, in a verification response, or in this document.
7. Where a mechanism needs a key, credential, signing identity, external service, retention period or owner approval, it is `NEEDS OWNER DECISION` and what remains blocked is stated. Nothing is invented.

### 1.3 Method

1. Read 0.9I in full.
2. Read the 0.9H row-identity, transaction/lock, gate and verification sections, and the 0.9G/0.9F evidence, detector and backup-marker sections they depend on.
3. Read the 0.9C independent gate and tracker §§0 and 29–33.
4. Inspect actual Git state, branch, HEAD and status.
5. Read the source model, enum and initial migration only to confirm the row fields and the `audit_fp` tuple. No deployed database fact is inferred from source.
6. Enumerate every 0.9I statement in §5.2–§5.8, §8, NT-125–NT-131 and Appendix C that asserts independent verification, fingerprint recomputation, marker equality or evidence integrity, and classify each as preserved, corrected or superseded.
7. Specify the F9 and F10 corrections, reconcile every claim, amend the procedure and tests, and state what remains blocked.

### 1.4 What this document does not do

- It does not create, modify or imply a database object, function, view, role, grant, policy, key, certificate, signature, external service, environment variable or credential.
- It does not implement the verifier, the manifest writer, the anchor client or the DB-side comparison function.
- It does not execute or pass any test, and it does not claim runtime evidence.
- It does not resolve `OD-5`, authorize Phase 1, close G2, authorize Stage 5 or declare production readiness.
- It does not weaken the confirmation-attack residual of unkeyed fingerprints, and it does not authorize a keyed replacement.

## 2. Source and revision basis (inspection report)

### 2.1 Pre-edit Git state

Inspected before any edit:

| Item | Value |
|---|---|
| Branch | `main` |
| HEAD | `6bb269f89923868b0564595c143c7f6b0c731d8d` (`first commit`) |
| Tracked change | `docs/security/STAGE4_SECURITY_REMEDIATION.md` was `M` before this phase |
| Untracked | 0.9B, 0.9D, 0.9E, 0.9F, 0.9G, 0.9H, 0.9I, `SR02_PHASE0_SLICE_0_08B.md`, `SR02_PHASE0_SLICE_0_08C.md`, `SR02_PHASE0_SLICE_0_09.md`, `SR02_PHASE0_SLICE_0_09A_OWNER_GUIDE.md`, `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` and `SR02_PHASE1_PREIMPLEMENTATION_GATE.md` |
| Tracked backend change | None |
| New file | `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` (this document) |
| Tracker | Appended at §34 only; header and §0 additive |

The pre-edit tracker was already modified relative to HEAD. Its bytes, not its Git index state, are the preservation basis in §11.3. No commit, tag, push, merge or rebase was performed.

### 2.2 Artifacts read

| Artifact | What was read | Purpose |
|---|---|---|
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9I.md` | Full document (1,168 lines) | Artifact under correction; all F8 claims |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md` | §5.4–§5.7, §8.6–§8.7, §9.2, §10.2–§10.5, §11 | Row-identity, transaction/lock, gates, count identities |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` | §6.2 `TOKEN_CONTENT_RE_V1`; §8 gates; evidence references | Detector single-source and gate context |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` | §4.4.1 non-sent deletion/backup marker; §4.4.2 sent redaction | Marker constant, backup prerequisite, retained fields |
| `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | OD register, `OD-5`, verdict | Owner-decision continuity and historical verdict |
| `STAGE4_SECURITY_REMEDIATION.md` | §0 and §§29–33 in full | Append-only style, prior statuses, preservation basis |
| `backend/app/models/platform.py` | `NotificationOutbox` definition | Confirms columns and absence of `updated_at` |
| `backend/alembic/versions/a39c3680c0c7_initial_schema.py` | Outbox DDL | Confirms status column shape in migration source only |

No deployed database was contacted. No catalog, ACL, policy, constraint or row value is reported as live evidence. A source model and a migration file are **intent**, not deployed state; every deployed fact remains `BLOCKED — OD-5`.

### 2.3 Source facts confirmed

These are `DOCUMENTED` source reads, not tests:

- `notification_outbox` has `id`, `clinic_id`, `kind`, `recipient_email`, `dedupe_key`, `subject`, `body`, `last_error`, `status`, `attempts`, `scheduled_at`, `sent_at`, `created_at`.
- There is **no `updated_at`** column. `audit_fp` therefore covers `clinic_id`, `kind`, `recipient_email`, `dedupe_key`, `attempts`, `scheduled_at` and `created_at` — seven tuple elements — and invents nothing.
- `subject` and `body` are `NOT NULL`; `last_error`, `sent_at`, `clinic_id` are nullable. The `OPT` encoding is still defined for all three content fields so schema drift is visible.
- The status column is `pending|sent|failed` in source intent. Contract A remains authoritative; `sending` and `retrying` remain future-only.
- The source does not define an evidence table, a run table, a verifier role, an anchor, a manifest or a DB-side comparison function. None exists.

### 2.4 Pre-edit hashes of the historical artifacts

Measured over the exact bytes on disk before this document was created:

| File | Bytes | SHA-256 |
|---|---|---|
| `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | 57,430 | `a472f601ac46d4230eaffd89ea277e9dd6def4b4026a7218fb0a08df8e1b59f1` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` | 181,465 | `b8d4a3249bb1c1623602c76c718fb0527d2488e54adcd539875e9e4b68cfb399` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` | 117,333 | `3cc9bf6e64e19c5c4c13436bdd4f7cb3e602b2a0df9fe12f8b1b2ef5c48b0051` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` | 134,590 | `c6521cbc2a33b59ae2c5edfdd1775deecd8514fb886f3e95b95332960693048d` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` | 86,992 | `2a05708224d1ea01810b770a8dafd40b71a8b275e03cb588382e02f359a1ee88` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md` | 97,704 | `5f4097e80c2065ec31cad05bbdb8139590a1fb99e49f36e55f3bfe4fff8a68e2` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9I.md` | 103,627 | `7ffbbdb3f10ba5ac70f1346fc468b4a093b12bbb32cb38b87ed7ec936f8b44ee` |
| `STAGE4_SECURITY_REMEDIATION.md` (pre-§34) | 170,173 | `db9ca3526be494d6e438be1187db93ffd2763cdb786a7f3e39ba9fa453fa6612` |

The tracker value is the pre-edit value, not the final value. 0.9J's own hash cannot appear inside 0.9J; it is recorded in §34 and in the phase report.

### 2.5 What could not be inspected

| Item | Status | Reason |
|---|---|---|
| Deployed schema, column types, constraints, enum labels | `BLOCKED — OD-5` | No authorized database connection |
| Live ACLs, grants, policies, function owners, function bodies | `BLOCKED — OD-5` | Same |
| Actual outbox rows, counts, kinds, `last_error` content, quarantines | `BLOCKED — OD-5` | Same |
| Evidence bundle, `before.ndjson`, `after.ndjson` | Does not exist | No run has occurred |
| Independent verifier, verifier identity, verifier role | Does not exist | Specification only |
| Integrity anchor, evidence store, signing key/identity, retention period | Does not exist | `NEEDS OWNER DECISION` |
| DB-side comparison function or view | Does not exist | Design only; not implemented |

No tracker verification is claimed beyond reading the tracker and measuring its bytes. No reviewer has reviewed this document.

### 2.6 The 0.9I claims that F9/F10 correct

Every statement below was read in 0.9I and is reconciled in §6. The list is exhaustive for the required sections.

| # | 0.9I location | Claim as written (key terms verbatim or closely paraphrased) | Classification |
|---|---|---|---|
| C-01 | §5.2 field table, `subject_fp`/`body_fp` | "Marker equality without content"; equality of two fingerprints "proves equality of the two field values" | **OVERSTATED**: proves field equality only when both sides are derived from the actual row; in a bundle it proves only record self-consistency |
| C-02 | §5.2 field table, booleans | Booleans "let a verifier test the §5.4 predicates without recomputing any hash" | **OVERSTATED**: lets a verifier read a producer-supplied boolean, not test the row |
| C-03 | §5.2 field table, `audit_fp` | Proves "all other audit fields unchanged" | **INCOMPLETE**: proves equality of a supplied token, not correspondence to the row's tuple |
| C-04 | §5.2 field table, `record_fp` | "Byte-identity of the covered projection" | **PRESERVED AS SELF-CONSISTENCY**, not proof of DB origin |
| C-05 | §5.3.6 | "`record_fp(before) = record_fp(after)` iff every covered field is unchanged" | **CONDITIONAL**: true of two honest records; fabricated records can satisfy it |
| C-06 | §5.4 | "`record_fp` equality therefore proves the `S_R`, `S_Q`, `S_N` ... invariants in one comparison" | **OVERSTATED**: proves record equality, not row equality |
| C-07 | §5.4 | "The boolean fields are what prove exact marker equality" | **OVERSTATED**: they assert it; the DB row proves it |
| C-08 | §5.4 | `record_fp` equality is "sufficient for 'byte-identical in every compared field'" | **CONDITIONAL** on honest capture; see C-05/C-06 |
| C-09 | §5.5 | "Independent verification ... using only the bundle and a read-only connection" | **DEFECTIVE**: bundle-only inputs cannot establish DB correspondence; the read-only connection is unspecified |
| C-10 | §5.5 step 2 | Recompute `record_fp` "for every record from its own fields and check it against the stored value" | **INSUFFICIENT**: self-consistency, not independent verification |
| C-11 | §5.5 step 3 | Treat `audit_fp` as "an opaque equality token" unless given the tuple | **INSUFFICIENT**: opacity is acceptable for privacy, but equality alone is not correspondence |
| C-12 | §5.5 step 7 | "There is no 'trust the report' path" | **NOT DELIVERED** by steps 1–6: DB origin and `audit_fp` are trusted from the report |
| C-13 | §5.5 Evidence bundle | Hashes and verifier result stored with the files in the same bundle | **DEFECTIVE (F10)**: no independent anchor, so hashes can be rewritten with the files |
| C-14 | §5.5 Retention | Access-controlled "as security evidence" | **INSUFFICIENT FOR TAMPER EVIDENCE**: access control is not a write-once record |
| C-15 | §5.6 Binding | "`run_id` is inside `record_fp`, so records cannot be transplanted between runs without detection" | **CONDITIONAL**: a fabricated record with a consistent `record_fp` passes unless checked against the row |
| C-16 | §5.6 Binding | "`phase` is outside `record_fp` ... the files are still distinguished by name, hash and the capture procedure" | **DEFECTIVE (F10)**: name, same-bundle hash and procedure are not anchored; no phase-to-file binding |
| C-17 | §5.6 Marker constants | Verifier "may hard-code" marker fingerprints; "constants are a secondary check" | **PRESERVED AS CONSISTENCY CHECK**, not as DB proof |
| C-18 | §5.8 NT-125 | "Record completeness" only | **AMENDED**: add DB field correspondence |
| C-19 | §5.8 NT-127 | "Privacy / no raw content" only | **AMENDED**: add DB-side verification privacy |
| C-20 | §5.8 NT-128 | "Hash-before-mutation and capture ordering" only | **AMENDED**: add independent baseline attestation |
| C-21 | §5.8 NT-129 | "Verifier given only the bundle ... independently recomputes every fingerprint" | **DEFECTIVE**: content fingerprints cannot be recomputed from the bundle; requires DB or raw values |
| C-22 | §5.8 NT-130 | Versioning, field order, mutated `subject_fp` | **AMENDED**: add manifest/anchor tamper and phase swap |
| C-23 | §5.8 NT-131 | "Appendix C ... same 19 fields ..." | **AMENDED**: parity must include manifest and anchor |
| C-24 | §7.1 C-8.8 | "Independent verification with recomputation, not trust" | **CORRECTED**: independent DB-side correspondence plus anchored manifest |
| C-25 | §8.2 S8 | "Independent read-only verification ... recompute file hashes; apply §5.4; emit MEETS/FAILS" | **DEFECTIVE**: no DB comparison and no anchor; also post-commit is detective, not preventive |
| C-26 | §8.5 | Bundle contents listed as "As §5.5" | **CORRECTED**: must include `EVIDENCE_MANIFEST_V1` and an anchor receipt/attestation |
| C-27 | §9.2 R-8.3 | "`audit_fp` hides the audit fields, so a verifier cannot inspect them, only compare them" | **CORRECTED**: DB-side comparison compares the actual tuple without disclosing values |
| C-28 | §11.1 D-9 | "Before-hash-before-mutation and independent verification are specified" | **CORRECTED**: 0.9I specified a weaker procedure; 0.9J specifies the trust boundary and anchor |
| C-29 | Appendix C | Capture order ends with "independent read-only verification while quiesce holds" | **CORRECTED**: no manifest, anchor, phase binding or DB correspondence |

## 3. The two findings and their disposition

### 3.1 Disposition vocabulary

| Disposition | Meaning |
|---|---|
| `CORRECTED` | 0.9J defines the missing requirement in text and anchors the superseded 0.9I statement. No implementation exists. |
| `CORRECTED — EVIDENCE BLOCKED` | The contract is complete in text, but no run, verifier, bundle or anchor exists, and every live database fact remains `BLOCKED — OD-5`. |
| `PRESERVED` | 0.9I's statement remains correct in its own scope and is not rewritten. |
| `PRESERVED AS SELF-CONSISTENCY` | The check remains useful but proves only what it can prove; it is explicitly labelled. |
| `NEEDS OWNER DECISION` | A mechanism cannot be chosen without owner authorization; what remains blocked is stated. |

### 3.2 Correction matrix

| Finding | Defect | 0.9J disposition | Where corrected |
|---|---|---|---|
| **F9.1** | The verifier recomputes `record_fp` from supplied fields and calls that independent verification | `CORRECTED — EVIDENCE BLOCKED`: a six-layer trust boundary separates self-consistency from DB correspondence; `record_fp` is L2 only | §4.2, §6 C-10, §7 |
| **F9.2** | No validation of `subject_fp`, `body_fp`, `last_error_fp` against the actual row | `CORRECTED — EVIDENCE BLOCKED`: DB-side derivation required for every content fingerprint | §4.3, §4.4, §4.5 |
| **F9.3** | Marker booleans and `last_error_is_null` are accepted from the producer | `CORRECTED — EVIDENCE BLOCKED`: derive predicates from the actual row before/after; a `true` boolean is an assertion, not evidence | §4.3, §4.6 |
| **F9.4** | Detector tri-states are recorded but never independently reproduced | `CORRECTED — EVIDENCE BLOCKED`: DB-side detector result compared using the pinned detector digest | §4.6, §5.2 |
| **F9.5** | `audit_fp` is treated as an opaque token; its tuple is never checked | `CORRECTED — EVIDENCE BLOCKED`: every tuple element is recomputed DB-side and compared as a boolean, without exporting values | §4.6, §4.7 |
| **F9.6** | `sent_at` and row presence/deletion/redaction are inferred from evidence, not the row | `CORRECTED — EVIDENCE BLOCKED`: `sent_at` is derived and compared; before/after row sets are confirmed against the DB | §4.4, §4.5, §4.6 |
| **F9.7** | No before-state verification window; deleted rows are assumed recoverable | `CORRECTED — EVIDENCE BLOCKED`: the verifier obtains a snapshot before mutation; deleted rows are validated before deletion or the run is `INCOMPLETE — BLOCKED` | §4.4 |
| **F9.8** | After-state verification is not specified for surviving rows | `CORRECTED — EVIDENCE BLOCKED`: post-commit read-only DB comparison, with honest `FAILS`/`INCOMPLETE` outcomes | §4.5 |
| **F9.9** | No incomplete/blocked disposition; a verifier that lacks a row could still claim success | `CORRECTED`: any unvalidated required field yields `INCOMPLETE — BLOCKED`, never `MEETS CONTRACT` | §4.8 |
| **F9.10** | No privacy-preserving DB-side verification design | `CORRECTED — EVIDENCE BLOCKED`: comparison function/view returning only per-field booleans and fingerprints; no raw values | §4.7 |
| **F10.1** | Before/after hashes live in the same mutable bundle as the files | `CORRECTED — NEEDS OWNER DECISION`: independent anchor required; same-bundle hash is L3-relative, not tamper-resistant | §5.1, §5.4 |
| **F10.2** | No binding of run ID, attempt ID, commit, database identity, phase, filenames, hashes, version, capture order, verifier and disposition | `CORRECTED`: `EVIDENCE_MANIFEST_V1` and `VERIFICATION_ATTESTATION_V1` bind all of them | §5.2, §5.3 |
| **F10.3** | `phase` is excluded from `record_fp` and nothing binds a file to a phase | `CORRECTED`: manifest phase bindings plus per-record phase agreement; before/after swap is a failure | §5.2.3 |
| **F10.4** | No anchor mechanism is selected or declared blocked | `CORRECTED — NEEDS OWNER DECISION`: candidate anchors and criteria specified; key, identity, service and retention remain owner decisions | §5.4–§5.7 |

### 3.3 What 0.9I got right and 0.9J preserves

- The `ROW_EVIDENCE_V1` field set is complete enough to express every predicate. 0.9J does not add a 20th record field; it adds the requirement to validate the existing fields against the row.
- The domain-separated, length-prefixed encoding, `OPT` NULL/empty distinction, `canon_ts` session independence, marker constant and `record_fp` exclusion of `phase` are correct and preserved.
- Hash-before-mutation is correct and preserved, and is strengthened: the before hash must be **independently attested before mutation**, not merely written into the producer's own report.
- `run_id` inside `record_fp` is a useful transplant check once records are validated against rows; it is not a substitute for validation.
- The privacy rules for ordinary evidence are correct and preserved: no raw content, no PII, no token prefix, suffix or length, fingerprints only.
- The confirmation-attack residual is preserved. DB-side comparison does not remove it; access control and, if owner-approved, a keyed future version remain the mitigations.

### 3.4 What 0.9J does not attempt

- It does not redesign the evidence record, detector, classifier, cohort partition or count identities.
- It does not implement the verifier, the comparison function, the manifest writer, the anchor client or any grant.
- It does not choose an anchor, key, signing identity, service, retention period, verifier role or database authorization. Those are `NEEDS OWNER DECISION` or `BLOCKED — OD-5`.
- It does not make the after-state verification preventive. Commit already happened; after verification is detective, and failure is a recorded `FAILS CONTRACT`, not a rollback.
- It does not assert that a database is trustworthy. A compromised database server can lie to both producer and verifier; the contract makes the trust assumption explicit.

## 4. F9 — independent verification against actual row state

### 4.1 What 0.9I said, and why it is insufficient

0.9I §5.5 defines the independent verifier as a second operator or automated verifier using "only the bundle and a read-only connection", then lists seven steps. Step 1 hashes the files. Step 2 recomputes `record_fp` from the record's own fields. Step 3 treats `audit_fp` as an opaque equality token unless the verifier is given the audit tuple. Step 4 applies the class table to the evidence. Step 5 derives counts from the evidence. Step 6 checks for after-only ids. Step 7 records `MEETS`/`FAILS`.

Every check in that list consumes bytes that the producer wrote. The read-only connection is mentioned but never used to read a row, and the procedure never says which row, at which snapshot, compared how. If a producer writes a record with a valid `record_fp`, a wrong `subject_is_marker`, and a `subject_fp` that is internally consistent, 0.9I's verifier accepts it. That is not independent verification; it is a well-formedness check plus a self-hash.

The correction separates six questions that 0.9I conflates.

### 4.2 The six-layer trust boundary (normative)

| Layer | Question | Who computes it | What it proves | What it does **not** prove |
|---|---|---|---|---|
| **L1 — File-format validity** | Is the file a well-formed `ROW_EVIDENCE_V1` NDJSON file? | Verifier, from the delivered bytes | Encoding, 19 fields, order, types, sort order, no duplicates, no blank lines, no trailing newline | That any value in it is true of any row |
| **L2 — Record self-consistency** | Does the record's own content agree with its own fingerprints? | Verifier, from the record fields and the pinned formulas | `record_fp` recomputes; marker booleans agree with the marker fingerprint constant; `last_error_is_null` agrees with `last_error_fp = null`; domain/version consistency | Database correspondence, capture time, authenticity, completeness |
| **L3 — File-hash integrity** | Do the delivered files match the hashes recorded for them? | Verifier, from bytes | The file matches the hash **it was given** | That the hash was not rewritten with the file; authenticity |
| **L4 — Evidence-to-row correspondence** | Did the actual database row produce these fingerprints, booleans, scans, `audit_fp` and `sent_at`? | Verifier, from a database-side derivation independent of the evidence fields | Each evidence value equals the value derived from the actual row in the verified view | That the capture happened at the claimed time, that the row set is complete, that the database is honest |
| **L5 — Capture authenticity** | Is this bundle the one produced by this run, in this phase order, and is the verifier's result authentic? | Verifier + independent anchor | The manifest and files are the ones anchored; phase-to-file binding holds; capture events are ordered; verifier identity and disposition are recorded | L4 correspondence, or that the producer's capture code was honest |
| **L6 — Final row-set and cleanup contract** | After cleanup, is the surviving row set exactly the contract's row set, and are deleted rows absent? | Verifier, from the post-commit database view | Set algebra, deletion absence, no new rows, no redaction of non-target rows, surviving-row correspondence | Future writes, rows outside the verified view, or rows that were never in scope |

**Precedence and non-substitution.** L1, L2 and L3 are prerequisites, not substitutes for L4. L3 proves byte integrity, not origin. L2 proves that the producer's arithmetic is consistent, not that the row ever existed. `record_fp` equality is an L2 statement. `MEETS CONTRACT` requires L1–L6, with L4 performed against the actual rows and L5 backed by an anchor.

**Terminology.** "Independent" means the verifier derives the value from the database through its own read path and pinned formulas, not from a value supplied in the evidence. It does not mean the verifier trusts no component. The database server, the reviewed detector/classifier functions and the anchor are trusted components; their digests and receipts are recorded so a change is visible.

### 4.3 Verifier role and independence requirements

1. **Separate principal.** The verifier uses a dedicated read-only database principal, distinct from the cleanup operator and from the application runtime principal. The principal is granted only what the verification needs; the grant is `NEEDS OWNER DECISION` and is not specified as SQL here.
2. **Separate person or process.** The verifier is a second operator or an automated verifier controlled by a party other than the cleanup operator. If the same person controls both, the run may still produce evidence but the disposition is `INCOMPLETE — BLOCKED` on the independence requirement.
3. **No mutation capability.** The verifier cannot `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `ALTER`, `CREATE`, `GRANT` or execute a function with side effects. A read-only transaction is mandatory; the principal's grants must make writes impossible even outside that transaction.
4. **Own computation.** The verifier applies the pinned `ROW_EVIDENCE_V1` formulas itself, or invokes the reviewed DB-side comparison function whose digest is recorded in the manifest. It does not accept a producer-computed match boolean.
5. **Own read view.** The verifier opens its own connection and transaction. It does not run inside the producer's session and does not reuse the producer's transaction.
6. **Recorded identity.** The verifier's identity, role, tool identity/digest and independence attestation are recorded in `VERIFICATION_ATTESTATION_V1` (§5.2) and anchored.

### 4.4 Before-state verification contract

The before state is the only state in which rows that will be deleted still exist. It must be verified then. A verifier that arrives after the cleanup cannot recover a deleted row and cannot reach `MEETS CONTRACT`.

#### 4.4.1 When the verifier obtains its read-only view

The ordering is normative:

```text
P1  Producer: BEGIN ISOLATION LEVEL REPEATABLE READ;
P2  Producer: LOCK TABLE public.notification_outbox IN SHARE ROW EXCLUSIVE MODE;
P3  Producer: export the baseline snapshot (preferred) or open the ordered barrier;
V1  Verifier:  BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
V2  Verifier:  import the producer's baseline snapshot (preferred) or read under the barrier;
P4  Producer: emit before.ndjson from the baseline snapshot;
P5  Producer: compute SHA-256(before.ndjson) and record it;
V3  Verifier:  derive every field for every baseline row from its own view;
V4  Verifier:  compare with before.ndjson and issue a before attestation;
P6  Producer: first mutation only after V4 is PASS;
```

Two conforming modes are permitted:

- **Exported-snapshot mode (preferred).** After `P2`, the producer calls `pg_export_snapshot()` and passes the snapshot identifier to the verifier out of band. The verifier begins a `REPEATABLE READ READ ONLY` transaction and executes `SET TRANSACTION SNAPSHOT '<identifier>'` as its first statement. The verifier then sees exactly the baseline visible to the producer's transaction, excluding the producer's uncommitted writes. The snapshot identifier is not a credential and confers no write capability, but its transport and the availability of the function are `NOT VERIFIED` and `BLOCKED — OD-5`. If the function is unavailable, mode 2 applies.
- **Ordered-barrier mode.** The producer and verifier record ordered events `lock_acquired`, `verifier_snapshot_taken`, `before_capture_completed`, `before_hash_recorded`, `first_mutation`. The verifier's `REPEATABLE READ` snapshot is taken after `lock_acquired` and before `first_mutation`, with quiesce held and the table lock preventing a committed writer from interleaving. If the event order cannot be proven, the before correspondence is `INCOMPLETE — BLOCKED`.

In both modes, the verifier's view must be established while the producer's transaction is open and before the first mutation. A verifier view taken after `first_mutation` may see a partially or fully mutated row and must not be used for before correspondence.

#### 4.4.2 Same database, run and baseline

The verifier confirms, and records in the attestation:

1. **Database identity.** A non-secret identity tuple: database name, server version, cluster system identifier if the read-only principal may read it, host/port label, and the environment label (`disposable` or `staging`). No password, DSN, certificate, token or credential is recorded. If the system identifier is unavailable to the principal, the verifier records its unavailability and widens nothing; that element is `NOT VERIFIED` and does not by itself block if the remaining identity and the anchor are sound.
2. **Run identity.** The `run_id` and `attempt_id` in the manifest equal the `run_id` in every record and the run/attempt recorded by the verifier's own out-of-band assignment. `attempt_id` distinguishes retries. A mismatch is `FAILS CONTRACT`.
3. **Baseline identity.** The row-id set derived from the verifier's view equals the set in `before.ndjson`; the count equals; and every derived field equals the corresponding record. A set or field mismatch is `FAILS CONTRACT`; an unreadable set is `INCOMPLETE — BLOCKED`.
4. **Checkout identity.** The verifier records the branch and commit presented in the manifest. The verifier does not have to run that checkout, but it must not accept a manifest whose checkout differs from the one the producer declared to it out of band. A mismatch is `FAILS CONTRACT`.
5. **Evidence version and function digests.** `evidence_version = ROW_EVIDENCE_V1`; the deployed detector and classifier digests in the manifest equal the digests the verifier reads from the database. A mismatch is `FAILS CONTRACT`; an unreadable digest is `INCOMPLETE — BLOCKED`.

#### 4.4.3 Independent derivation without raw export

For every `row_id` in the baseline, the verifier derives from the actual row:

- `subject_fp`, `body_fp`, `last_error_fp` using the pinned `OPT`/`HASH` formulas and domains;
- `subject_is_marker`, `body_is_marker`, `last_error_is_marker`, `last_error_is_null` as direct SQL predicates against `[redacted:auth-secret]` and `IS NULL`;
- `subject_scan`, `body_scan`, `last_error_scan` using the pinned detector function;
- `audit_fp` by recomputing the whole seven-element tuple: `clinic_id`, `kind`, `recipient_email`, `dedupe_key`, `attempts`, `canon_ts(scheduled_at)`, `canon_ts(created_at)`, and additionally comparing each element as a boolean;
- `sent_at` via `canon_ts(sent_at)`, including `null`;
- `status` and `classification`, with the classifier recomputed from the actual row;
- row presence for every `row_id`, and absence of any in-scope row not in the evidence.

The derivation must not return raw `subject`, `body`, `last_error`, `recipient_email`, `dedupe_key`, `clinic_id` or `kind` to the verifier. It returns either a fingerprint (which the record already contains) or a boolean comparison result. §4.7 specifies the DB-side shape.

**Comparison.** For each field, the verifier's derived value is compared to the record's value. Equality is required for every field. A mismatch reports `row_id` and field name only; it does not print either value. The first failing `row_id` in ascending order is the reported failure, with the complete mismatch count.

#### 4.4.4 Rows that will be deleted

- The before evidence for every row in `D` (non-sent `AUTH_LIVE` with `status IN ('pending','failed')`) is validated in the before phase, while the row exists.
- The before attestation must explicitly enumerate `D` and state that each `D` row's evidence matched the actual row.
- A run that deletes a row before its before evidence is independently validated has an `INCOMPLETE — BLOCKED` before attestation. It can never become `MEETS CONTRACT`, because the row no longer exists to validate.
- The after verification confirms absence of each `D` `row_id`; absence alone does not retroactively validate the deleted row's content.

#### 4.4.5 Isolation, locking and quiesce

- `REPEATABLE READ` gives the verifier one stable snapshot for all baseline reads.
- The producer's `SHARE ROW EXCLUSIVE` table lock conflicts with `ROW EXCLUSIVE` writers and does not block `ACCESS SHARE` readers. No committed writer can change a row between the baseline and the verifier's read.
- Quiesce stops application writes, worker claims and schedulers before the lock. The lock is defence in depth, not a substitute for quiesce.
- A writer that committed before the lock is part of the baseline and must match. A writer that commits after the run is outside the run's scope and is not silently included.
- If a writer is detected or the event order is broken, the before attestation is `FAILS CONTRACT` or `INCOMPLETE — BLOCKED`, and the producer must `ROLLBACK` before mutation.
- The verifier must not run in the producer's session and must not hold the table lock itself.

### 4.5 After-state verification contract

After commit and while quiesce still holds, the verifier opens a new read-only connection and derives the same fields for every surviving row.

1. **Set.** The surviving `row_id` set equals `id(before) \ id(D)` exactly. A missing survivor is `FAILS CONTRACT`; an extra row is `FAILS CONTRACT`; an unreadable set is `INCOMPLETE — BLOCKED`.
2. **Deleted rows.** Every `row_id` in `D` is absent. Presence is `FAILS CONTRACT`.
3. **Surviving rows.** For every survivor, the actual row's fingerprints, marker booleans, `last_error_is_null`, detector tri-states, `audit_fp`, `sent_at`, `status` and recomputed classification equal the after record.
4. **Redacted rows.** For each `S_L` row, the actual `subject` and `body` equal the marker exactly, `last_error IS NULL`, `sent_at` is unchanged, and the audit tuple is unchanged. The verifier derives these from the row; it does not accept the booleans as proof.
5. **Unchanged rows.** For each `S_R`, `S_Q`, `S_N`, non-sent quarantine and non-sent non-auth row, the actual values equal the before values. Where both before and after are validated against their rows, `record_fp` equality is a redundant consistency check, not the proof.
6. **Post-commit limitation.** After-state verification happens after `COMMIT`. It cannot roll back the cleanup. A failure is recorded as `FAILS CONTRACT`; remediation is a separate owner-authorized action and is not specified here. The in-transaction checks of 0.9I §5.4 remain necessary as a preventive check, but they are producer-side and are not independent evidence.

A verifier that cannot read a surviving row, a required column or a required function digest returns `INCOMPLETE — BLOCKED` for the after state. A verifier that cannot reach the database at all returns `INCOMPLETE — BLOCKED`. It never substitutes the report.

### 4.6 Field-by-field correspondence

| Evidence field | Verifier derivation from the actual row | Comparison | Failure effect |
|---|---|---|---|
| `evidence_version` | Constant check against the implemented version | Equality | `FAILS CONTRACT` |
| `run_id` | Manifest/out-of-band run and attempt; no row column | Equality with assigned run | `FAILS CONTRACT` |
| `phase` | File-level property from the manifest, plus record field | Manifest phase = file role = record `phase` | `FAILS CONTRACT` (see §5.2.3) |
| `row_id` | `id::text` canonicalized to lowercase hyphenated UUID | Equality; set bijection | `FAILS CONTRACT` |
| `status` | Actual `status` text | Exact equality, no case folding | `FAILS CONTRACT` |
| `classification` | `CLASSIFY_V3` recomputed from the actual row | Exact equality | `FAILS CONTRACT` |
| `sent_at` | `canon_ts(sent_at)` or `null` | String equality | `FAILS CONTRACT` |
| `subject_fp` | `HASH(D_SUBJECT, OPT(subject))` or `null` | Equality | `FAILS CONTRACT` |
| `body_fp` | `HASH(D_BODY, OPT(body))` or `null` | Equality | `FAILS CONTRACT` |
| `last_error_fp` | `HASH(D_LAST_ERROR, OPT(last_error))` or `null` | Equality | `FAILS CONTRACT` |
| `subject_is_marker` | `subject IS NOT DISTINCT FROM '[redacted:auth-secret]'` | Boolean equality | `FAILS CONTRACT` |
| `body_is_marker` | `body IS NOT DISTINCT FROM '[redacted:auth-secret]'` | Boolean equality | `FAILS CONTRACT` |
| `last_error_is_marker` | `last_error IS NOT DISTINCT FROM '[redacted:auth-secret]'` | Boolean equality | `FAILS CONTRACT` |
| `last_error_is_null` | `last_error IS NULL` | Boolean equality | `FAILS CONTRACT` |
| `subject_scan` | `detect_token_content_v1(subject)` | Tri-state equality | `FAILS CONTRACT` |
| `body_scan` | `detect_token_content_v1(body)` | Tri-state equality | `FAILS CONTRACT` |
| `last_error_scan` | `detect_token_content_v1(last_error)` | Tri-state equality | `FAILS CONTRACT` |
| `audit_fp` | Recompute all seven elements and `audit_fp`; compare each element and the whole | Boolean per element and whole-tuple equality | `FAILS CONTRACT` |
| `record_fp` | L2 only: recompute from fields 1–18 excluding `phase` | Equality | `FAILS CONTRACT` (self-consistency), not L4 |
| Row presence | Row exists for every record in the phase's view | Bijection | `FAILS CONTRACT` |
| Deletion | Row absent for every `D` id after commit | Absence | `FAILS CONTRACT` |
| Unchanged identity | Before and after derived values equal for non-target rows | Field equality | `FAILS CONTRACT` |

**`audit_fp` elements.** The seven elements are compared individually, but the comparison response names a field only as `audit.clinic_id`, `audit.kind`, `audit.recipient_email`, `audit.dedupe_key`, `audit.attempts`, `audit.scheduled_at` or `audit.created_at`, and returns only `match: true|false`. It never returns the value. This satisfies 0.9I's privacy intent while removing 0.9I's claim that the tuple cannot be checked.

**No field is optional.** If any row lacks a required column, or the verifier's principal cannot evaluate a predicate, the result is `INCOMPLETE — BLOCKED` for that row and for the run. It is not skipped and it is not counted as a pass.

### 4.7 Database-side verification design (not implemented)

A verifier that must not see raw content needs the database to perform the comparison. Two shapes are permitted; either is acceptable, and both are design only.

**Shape A — derived view.** A read-only view (or set-returning function) exposes, per row: `row_id`, `status`, `classification`, `sent_at_canon`, `subject_fp`, `body_fp`, `last_error_fp`, the four booleans, the three scans, `audit_fp`, and a per-element `audit_*_fp` or element digest. It exposes no raw content. The verifier reads the view and compares to the NDJSON itself. The view must be owned and reviewed as part of the trusted computing base.

**Shape B — comparison function.** A function accepts `p_run_id`, `p_phase` and a normalized projection of the expected record (fingerprints, booleans, scans, `audit_fp`, `sent_at`, `row_id`), recomputes the actual values inside the database, and returns rows of `(row_id, field_name, match boolean, reason_code)` only. It never returns raw values. It fails closed: a missing row, an unevaluable predicate or a function error returns `match = false` with a reason code, never `match = true`.

Requirements common to both shapes:

1. **Reviewed definition.** The view/function definition, owner and digest are recorded in the manifest. A digest change invalidates the run.
2. **Least privilege.** The verifier principal receives only `SELECT` on the view or `EXECUTE` on the function, not on the base table, and no write grant. The exact grant is `NEEDS OWNER DECISION` and is not created here.
3. **No side effects.** No logging of raw values, no temporary table containing raw values, no `RAISE NOTICE` with a value, no error message containing a value.
4. **Deterministic semantics.** The same formulas, domains, `canon_ts` and detector version as the evidence encoder. A divergence is a defect, not a verifier choice.
5. **Row-set completeness.** The function/view is evaluated over the whole `public.notification_outbox` scope for the run, not a filtered sample. A scope restriction must be declared in the manifest and approved; absent that, the whole table is the scope.
6. **Fail-closed.** Any error, timeout, permission denial or unknown version is `INCOMPLETE — BLOCKED`.
7. **Not implemented.** No view, function, grant, owner or digest exists. Every statement here is `SPECIFIED — NOT EXECUTED`.

**Trust limitation.** A database-side comparison is only as honest as the database server and the reviewed function. A compromised server can return `match = true` for a fabricated record. 0.9J records this as a residual (§9) rather than claiming that DB-side comparison is unconditionally trustworthy. The purpose is to remove the producer's self-assertion from the trust path, not to prove the server is uncompromised.

### 4.8 Evidence dispositions and precedence

| Disposition | Condition |
|---|---|
| `FAILS CONTRACT` | At least one required comparison was performed and did not match, **or** the anchored manifest does not match the presented bundle, **or** the phase binding fails, **or** a required row is present when it must be absent. |
| `INCOMPLETE — BLOCKED` | No performed comparison failed, but at least one required check could not be performed: no verifier, no database view, a deleted row not validated in time, unavailable system identity, unreadable function digest, no anchor, no independent baseline attestation, unsupported version, or a missing required file. |
| `MEETS CONTRACT` | Every required check in L1–L6 was performed and matched, including DB correspondence for before and after, the anchored manifest, phase binding and the verifier's own identity and independence. |
| `NOT PERFORMED` | No verification was attempted. This is the status of every run in this document. |

**Precedence.** `FAILS CONTRACT` outranks `INCOMPLETE — BLOCKED`; `INCOMPLETE — BLOCKED` outranks `MEETS CONTRACT`. A result that mixes a mismatch and an unavailable check is reported as `FAILS CONTRACT` with the incomplete checks listed. `MEETS CONTRACT` is available only when the list is empty. No verifier may downgrade an unavailable check to "not applicable" without an owner-approved scope decision recorded in the manifest.

**What a disposition is not.** `MEETS CONTRACT` is not a test pass, not a control pass, not G2 closure, not worker authorization, not Phase 1 authorization and not production readiness. It says only that this bundle, for this run, satisfied this evidence contract at verification time.

### 4.9 Privacy rules under independent verification

1. The verifier receives fingerprints, booleans, detector tri-states and comparison results. It does not receive raw `subject`, `body`, `last_error`, `recipient_email`, `dedupe_key`, `clinic_id`, `kind`, token prefix/suffix/length or a reversible transform.
2. A mismatch response identifies `row_id` and field name only. It does not echo the expected or actual value.
3. The verifier does not write a temporary file containing raw content. A DB-side comparison returns no raw value, so none is available to write.
4. The verifier's logs contain row ids, field names, counts and dispositions. They do not contain content, PII or credentials.
5. The database identity tuple contains no credential. A DSN, password, certificate or token is never recorded in the manifest or attestation.
6. If a verifier cannot perform a check without raw content, it must use the DB-side shape in §4.7 or return `INCOMPLETE — BLOCKED`. It must not request, export or log raw content.
7. The confirmation-attack residual remains: a fingerprint equality oracle can confirm a guessed low-entropy value. Access control and the unkeyed-fingerprint decision are unchanged. DB-side comparison adds no new disclosure beyond a per-field equality result, which is bounded to the verifier role.

## 5. F10 — tamper-resistant evidence anchoring

### 5.1 What 0.9I said, and why it is insufficient

0.9I §5.5 says the run report "attaches" `run_id`, branch and commit, `before.ndjson`, `after.ndjson`, `SHA-256(before.ndjson)` recorded before mutation, `SHA-256(after.ndjson)` and the verifier's machine-readable result. §5.6 says records cannot be transplanted between runs because `run_id` is inside `record_fp`, and that files are "distinguished by name, hash and the capture procedure". §8.5 says the bundle is "as §5.5".

The defect is structural, not textual: every integrity value lives in the same mutable container as the value it protects. If an attacker can rewrite `before.ndjson`, the same write access can rewrite its hash in the report. If the hash is also anchored to the record, the attacker can recompute it, because everything needed is public. The verifier result is likewise a producer-controlled file. There is no independent copy, no append-only record and no trusted signature. A same-bundle hash is at best an accidental-corruption check.

In addition, `phase` is excluded from `record_fp` by design. An unchanged record's bytes differ between before and after only in the `phase` field. If the manifest does not bind a filename to a phase, a producer can swap the two files, or present the after file as the before file, without any `record_fp` mismatch. Naming is not a binding; a name is attacker-controlled.

### 5.2 `EVIDENCE_MANIFEST_V1`

The manifest is a small, canonical JSON document written at capture time. It is not the evidence record and it contains no raw content. Its digest is what the anchor protects.

| # | Field | Type | Required | Purpose |
|---|---|---|---|---|
| 1 | `manifest_version` | string, exactly `"EVIDENCE_MANIFEST_V1"` | yes | Version pin; unknown version is rejected |
| 2 | `run_id` | string | yes | Same value as every record and the run report |
| 3 | `attempt_id` | string | yes | Distinguishes a retry from the original attempt; counts are per attempt |
| 4 | `checkout_branch` | string | yes | Branch of the checkout used |
| 5 | `checkout_commit` | string, 40 lowercase hex | yes | Commit of the checkout used |
| 6 | `checkout_dirty` | boolean | yes | Whether the checkout had uncommitted changes; `true` requires an owner-approved explanation and generally yields `INCOMPLETE — BLOCKED` |
| 7 | `db_identity` | object | yes | Non-secret identity tuple (§5.2.1) |
| 8 | `environment_label` | string, `"disposable"` or `"staging"` | yes | Environment class; production is out of scope for this contract |
| 9 | `evidence_version` | string, exactly `"ROW_EVIDENCE_V1"` | yes | Record version |
| 10 | `detector_digest` | string | yes | Digest of the deployed detector function at capture time |
| 11 | `classifier_digest` | string | yes | Digest of the deployed classifier function at capture time |
| 12 | `comparison_digest` | string or null | yes | Digest of the DB-side comparison view/function, or `null` if not used; `null` forces a disclosed limitation |
| 13 | `phase_bindings` | array of 2 objects | yes | Exactly one `before` and one `after` binding (§5.2.3) |
| 14 | `capture_events` | array of objects | yes | Ordered capture events (§5.2.2) |
| 15 | `retention_class` | string | yes | Label of the retention class applied; the period itself is `NEEDS OWNER DECISION` |
| 16 | `anchor_mechanism` | string or null | yes | Identifier of the chosen anchor, or `null` while undecided |
| 17 | `anchor_reference` | string or null | yes | Receipt/entry identifier returned by the anchor, or `null` |
| 18 | `created_at` | string, `canon_ts` | yes | Manifest creation time |
| 19 | `created_by` | string | yes | Producer identity label; no credential |

#### 5.2.1 `db_identity`

```text
db_identity := {
  database_name,            -- current_database(); non-secret
  server_version,           -- server_version; non-secret
  cluster_system_identifier,-- pg_control_system() if the verifier principal may read it; else null
  host_label,               -- operator label or inet_server_addr() text; no credential
  port_label,               -- inet_server_port() text; no credential
  environment_note          -- free-text non-secret note; must not contain a DSN or password
}
```

No password, DSN, certificate, private key, bearer token, environment variable value or credential is permitted. A manifest containing one is a defect and the run is `INCOMPLETE — BLOCKED`. The cluster system identifier is not a secret, but a principal may lack the privilege to read it; then it is `null` with a reason, and the verifier records the limitation.

#### 5.2.2 `capture_events`

Each event has a monotonically increasing `sequence`, a `name`, a `canon_ts` time and an optional `actor` label. The required order is:

```text
1  quiesce_confirmed
2  backup_marker_recorded
3  transaction_begun
4  table_lock_acquired
5  baseline_snapshot_exported          -- or: verifier_snapshot_taken (ordered-barrier mode)
6  before_capture_started
7  before_capture_completed
8  before_hash_recorded
9  independent_before_attestation       -- must precede first_mutation
10 first_mutation
11 after_capture_started
12 after_capture_completed
13 after_hash_recorded
14 transaction_committed
15 independent_after_verification_completed
16 manifest_anchored
17 verification_attestation_anchored
```

The anchor protects this order. A missing event, a duplicate, a non-monotonic sequence or an ordering that places `first_mutation` before `independent_before_attestation` is `FAILS CONTRACT` or `INCOMPLETE — BLOCKED` as applicable. Event time is corroborating, not authoritative; sequence and anchor are authoritative.

#### 5.2.3 Phase binding

`phase_bindings` contains exactly two entries and no others:

```text
{
  phase: "before",
  filename: "before.ndjson",
  sha256: "<lowercase hex>",
  bytes: <integer>,
  row_count: <integer>,
  capture_started_event: 6,
  capture_completed_event: 7,
  hash_recorded_event: 8
}
{
  phase: "after",
  filename: "after.ndjson",
  sha256: "<lowercase hex>",
  bytes: <integer>,
  row_count: <integer>,
  capture_started_event: 11,
  capture_completed_event: 12,
  hash_recorded_event: 13
}
```

Binding rules:

1. Every delivered evidence file is referenced by exactly one phase binding. A file with no binding is rejected.
2. Every binding's `phase` is exactly `before` or `after`. There is exactly one of each. A missing phase, a duplicate phase, an unknown phase or a third file is `FAILS CONTRACT`.
3. Every record in a bound file has `phase` equal to that binding's phase. A single disagreement is `FAILS CONTRACT`.
4. The filename in the binding is the only authority for the file's role. A file named `before.ndjson` presented under the `after` binding is a swap and is `FAILS CONTRACT`, regardless of its name.
5. The **manifest**, not the filename and not the record, binds the file to the phase. This is the direct correction of the `phase` exclusion from `record_fp`.
6. Swapping the two files changes at least the phase field in every record and the file hash; the manifest's anchored digests then no longer match. Even if an attacker rewrites both files and both hashes, the anchored manifest digest no longer matches (§5.4).

**Why the phase exclusion is safe under this binding.** `record_fp` is intentionally phase-independent so an unchanged row compares equal across captures. That is a property of the **record comparison**, not of file identity. File identity is established by `(phase, filename, sha256)` inside an anchored manifest, plus a per-record `phase` field that must agree. The two mechanisms are distinct; 0.9I relied only on the first and left the second undefined.

### 5.3 `VERIFICATION_ATTESTATION_V1`

The verifier's result is a separate document, because it is produced after the manifest and must not mutate the capture manifest.

| Field | Type | Purpose |
|---|---|---|
| `attestation_version` | string, exactly `"VERIFICATION_ATTESTATION_V1"` | Version pin |
| `run_id`, `attempt_id` | string | Bind to the run |
| `manifest_sha256` | string | The digest of the manifest that was verified |
| `anchor_reference` | string | The anchor receipt for that manifest digest |
| `verifier_identity` | string | Person/process/role label, no credential |
| `verifier_independence` | object | Declares relationship to the producer; `same_operator: false` required for `MEETS CONTRACT` |
| `verifier_tool_digest` | string or null | Digest of the automated verifier, if any |
| `db_identity_observed` | object | What the verifier actually read (non-secret) |
| `layers` | object | L1–L6 each `PASS`, `FAIL` or `INCOMPLETE` |
| `before_summary` | object | Row counts, mismatch counts, first failing row/field |
| `after_summary` | object | Row counts, deletion checks, mismatch counts, first failing row/field |
| `disposition` | string | `MEETS CONTRACT`, `FAILS CONTRACT` or `INCOMPLETE — BLOCKED` |
| `limitations` | array of strings | Every unavailable check, in plain terms |
| `completed_at` | `canon_ts` | Attestation time |

The attestation is itself anchored. Its digest and the anchor receipt are recorded in the final run record and in the tracker entry. An attestation without an anchor is `INCOMPLETE — BLOCKED`.

### 5.4 Integrity-anchor candidates

An anchor is a mechanism outside the producer's write control that records the manifest digest and the verifier attestation digest in a way that later modification is detectable. Candidate mechanisms:

| Option | Mechanism | What it binds | Advantages | Costs and limitations |
|---|---|---|---|---|
| **A** | Independently controlled append-only evidence store (write-once object storage, WORM bucket, append-only ledger, or a security-team-controlled repository) | Manifest bytes or digest, attestation digest, receipt time | Simple to reason about; independent control; write-once | Requires an owner-chosen service, account, access policy and retention; the store operator becomes a trust anchor |
| **B** | Detached signature over the manifest and attestation digests using a key/identity managed outside the producer (KMS/HSM or security-team key) | Digests, signer identity, time | Works offline; cryptographic non-repudiation if key custody is sound | Requires key generation, custody, rotation, revocation and signing authorization; `NEEDS OWNER DECISION`; no key is invented here |
| **C** | Trusted timestamp/transparency-log attestation over the digests (RFC 3161-style timestamp or an append-only transparency log) | Digest, time, log inclusion proof | Proves existence by a time; append-only log detects rewriting | Requires an external service, account, availability and retention; `NEEDS OWNER DECISION` |
| **D** | Hybrid of A with B or C | As above | Strongest: independent storage **and** cryptographic or timestamp proof | Highest operational cost; two owner decisions |

**Minimum properties, whichever option is chosen:**

1. The anchor is outside the producer's unilateral write control. A producer that can rewrite the anchor has not anchored anything.
2. The anchor entry is append-only or write-once for the retention period. An entry can be superseded by a later entry, never silently edited.
3. The entry contains, at minimum: `manifest_sha256`, `run_id`, `attempt_id`, `evidence_version`, both phase bindings' `(phase, filename, sha256)`, the ordered capture event digest, `verifier_identity` and the attestation digest. Binding the phase inside the anchored payload is mandatory.
4. The anchor returns a receipt that the verifier can re-read later. Re-reading the receipt and comparing it to the presented manifest is part of verification.
5. The verifier records the anchor mechanism, receipt and re-read result in the attestation.
6. The anchor does not contain raw content, PII or credentials. It contains digests, identifiers and labels.
7. If the anchor is unavailable at verification time, the disposition is `INCOMPLETE — BLOCKED`, not `MEETS CONTRACT`. If the anchor returns a different digest, the disposition is `FAILS CONTRACT`.

**Selection status.** No option is selected. No key, signing identity, service, account, retention period, access policy or approval is created by this document. Each is `NEEDS OWNER DECISION` (§5.6). Until a decision exists, every run's integrity layer is `INCOMPLETE — BLOCKED` and no run can be `MEETS CONTRACT`.

### 5.5 What the anchor proves and does not prove

| Statement | True? |
|---|---|
| The anchored bytes existed at or before the receipt time | Yes, subject to the anchor's own honesty |
| The manifest presented later is the anchored one | Yes, if the digest matches and the anchor is sound |
| The files whose hashes are in the manifest are the anchored files | Yes, if L3 file hashing is correct and the manifest is authentic |
| Each file is bound to its phase | Yes, by the anchored phase binding plus per-record phase agreement |
| The evidence records correspond to actual database rows | **No.** That is L4 and requires DB-side derivation (§4). The anchor says nothing about the database. |
| The database was the one claimed | Only to the extent the non-secret `db_identity` is honest; a compromised host can lie |
| The cleanup satisfied the contract | No. That is L6 plus the in-transaction checks. |
| The verifier was independent | Only as declared in the attestation and accepted by the owner; the anchor records the declaration, not its truth |
| The unkeyed-fingerprint confirmation attack is removed | **No.** The anchor protects bundle integrity, not fingerprint secrecy |

**Explicit statement.** A self-hash is not proof that a record came from the database. A hash stored in the bundle is not tamper-resistant. An anchored hash proves integrity of the bundle, not correspondence with a row. Only L4 establishes correspondence, and only within its stated trust assumptions.

### 5.6 `NEEDS OWNER DECISION` items

These are needs, not decisions, and no OD number is assigned to any of them. They do not consume `OD-19`.

| Need | Why it is not decided here | What remains blocked |
|---|---|---|
| **ANCHOR-1** — choice of anchor mechanism (A, B, C or D) | Requires an owner trade-off of operational cost, service, availability and trust | Every `MEETS CONTRACT` result; the L5 layer |
| **ANCHOR-2** — signing key/identity generation, custody, rotation and revocation, if B is chosen | Key management is not authorized; inventing a key or identity would be a security defect | Signed manifests and attestations |
| **ANCHOR-3** — external service/account selection, if A or C is chosen | Service choice, contract and account are owner decisions | Independent storage or timestamp receipts |
| **ANCHOR-4** — evidence retention period and retention class | 0.9I already records this as an unnumbered owner need; it is not changed here | How long anchored entries must remain readable and immutable |
| **ANCHOR-5** — verifier identity, provisioning and independence attestation | Organizational authority, not a documentary choice | Whether the independence condition can be met |
| **ANCHOR-6** — read-only verification role and DB-side comparison grant | Depends on `OD-5` authorization and on the database grant model; no grant is created here | L4 before/after verification |
| **ANCHOR-7** — keyed fingerprint mode for the confirmation-attack residual | Already an unnumbered owner need in 0.9I; not authorized here | Removal of the confirmation attack; **not** required for L4–L6 |

**No new OD.** This document creates no owner decision, reuses no ID and closes no decision. `OD-5` remains `BLOCKED` and `OD-16` remains `NEEDS OWNER DECISION`.

### 5.7 What remains blocked until the owner decides

Until `ANCHOR-1` through `ANCHOR-5` are decided:

- No manifest can be anchored, so L5 cannot be completed.
- No verifier identity can be accepted as independent, so the independence condition cannot be recorded as true.
- No run can be `MEETS CONTRACT`. The best available disposition is `INCOMPLETE — BLOCKED` with the specific missing anchor named.
- The evidence-bundle contents can still be produced and reviewed, but a review of an unanchored bundle is a review of a claim, not of authenticated evidence.

Until `ANCHOR-6` and `OD-5` are resolved, L4 cannot be performed on a real database. The design in §4 is complete; the execution is blocked.

## 6. Reconciliation of 0.9I claims

0.9I is not edited. This section states, for each affected statement, what 0.9I says, why it overstates what the evidence proves, and the 0.9J text that governs. The claim numbers match §2.6.

### 6.1 Claims about the record fields and fingerprints

| Claim | 0.9I statement | Why it overstates | 0.9J correction |
|---|---|---|---|
| **C-01** | `subject_fp`/`body_fp` provide "marker equality without content"; "equality of two fingerprints proves equality of the two field values" | Equality of two **supplied** fingerprints proves only that the two strings are equal. If the producer computes both from a fabricated value, or from the wrong row, equality still holds. It becomes proof of field equality only when at least one side is derived from the actual row. | Fingerprint equality is a valid equality test **between two derivations**. L4 requires one derivation to come from the verified row view (§4.6). A bundle-internal equality is L2. |
| **C-02** | Booleans "let a verifier test the §5.4 predicates without recomputing any hash" | A verifier that reads `subject_is_marker = true` has read an assertion, not tested the row. 0.9I's own §5.4 then treats the assertion as proof. | Booleans are derived DB-side (`subject IS NOT DISTINCT FROM marker`) and compared (§4.6). The evidence boolean is the expected value; the row is the proof. |
| **C-03** | `audit_fp` proves "all other audit fields unchanged" | Equality of a supplied hash proves the supplied hash did not change. It does not prove the tuple matches the row, and it hides which element drifted. | Every tuple element and the whole `audit_fp` are recomputed DB-side and compared as booleans; a mismatch names `audit.<element>` (§4.6, §4.7). |
| **C-04** | `record_fp` is "byte-identity of the covered projection" | True of the record's projection. It is not byte-identity of the row. | Preserved as L2 self-consistency. Explicitly not a DB-correspondence proof (§4.2, §4.6). |
| **C-05** | `record_fp(before) = record_fp(after)` iff every covered field is unchanged | The "iff" assumes both records are honest and describe the same row. A fabricated pair satisfies it. | Re-scoped: equality holds iff the **record fields** are unchanged. Row correspondence is established separately by L4; `record_fp` equality is then a redundant consistency check (§4.5 item 5). |
| **C-06** | `record_fp` equality "therefore proves the `S_R`, `S_Q`, `S_N` ... invariants in one comparison" | It proves the records are equal, not that the rows are unchanged. A producer can copy the before record into the after file. | The invariants require two DB correspondences (before and after) plus record equality. `record_fp` equality alone is `INCOMPLETE — BLOCKED`, not `MEETS CONTRACT` (§4.4, §4.5). |
| **C-07** | "The boolean fields are what prove exact marker equality" | The booleans are producer-supplied. They can be wrong while `record_fp` is valid. This is the exact attack NT-132 specifies. | Marker equality is proven by the row predicate compared to the boolean. A `true` boolean with a non-marker row is `FAILS CONTRACT` (§4.6, NT-132). |

### 6.2 Claims about independent verification and hashing

| Claim | 0.9I statement | Why it overstates | 0.9J correction |
|---|---|---|---|
| **C-09** | "Independent verification ... using only the bundle and a read-only connection" | "Only the bundle" cannot establish DB correspondence. The read-only connection is not used for any row read in the listed steps. | The verifier must use its own DB view; the bundle is the expected side of a comparison, never the source of truth (§4.2, §4.4, §4.5). |
| **C-10** | Step 2 recomputes `record_fp` "from its own fields and checks it against the stored value" | This is arithmetic self-consistency. It detects a transcription error, not a fabricated record. | Classified as L2 only. It is a prerequisite and never a substitute for L4 (§4.2). |
| **C-11** | Step 3 treats `audit_fp` as "an opaque equality token" unless the tuple is supplied | Opacity protects privacy, but equality across captures does not prove correspondence. A fabricated constant passes. | DB-side comparison recomputes the tuple and returns per-element booleans; the verifier does not need the raw tuple (§4.6, §4.7). |
| **C-12** | Step 7: "There is no 'trust the report' path" | Steps 1–6 do trust the report for DB origin and `audit_fp`; the sentence contradicts the procedure. | The no-trust path is L4: every required field is independently derived. A bundle-only check is `INCOMPLETE — BLOCKED` (§4.8). |
| **C-15** | `run_id` inside `record_fp` means records "cannot be transplanted between runs without detection" | A transplanted record with a recomputed `record_fp` for its new `run_id` passes self-consistency. Detection requires the row and the anchored run identity. | `run_id` is checked against the manifest and the verifier's assigned run; L4 checks the row. Self-consistency alone is insufficient (§4.4.2, §5.2). |
| **C-17** | Marker fingerprints may be hard-coded and are a "secondary check" | Correct as a consistency check. It does not prove a row contains the marker. | Preserved as L2, explicitly secondary to the row predicate (§4.6). |

### 6.3 Claims about file integrity, phase and tamper resistance

| Claim | 0.9I statement | Why it overstates | 0.9J correction |
|---|---|---|---|
| **C-13** | The run report "attaches" the files, hashes and verifier result | The container is mutable and producer-controlled; hashes can be rewritten with files. | `EVIDENCE_MANIFEST_V1` plus an independent anchor (§5.2, §5.4). A same-bundle hash is an accidental-corruption check, not tamper resistance. |
| **C-14** | Access control makes the bundle "security evidence" | Access control limits who can read or write now; it does not leave a tamper-evident record. | Access control is preserved as a privacy control; tamper evidence requires the anchor (§5.4). |
| **C-16** | `phase` is outside `record_fp`; files are "distinguished by name, hash and capture procedure" | Names and same-bundle hashes are attacker-controlled; the procedure is not recorded in an authenticated form. | The anchored manifest binds `(phase, filename, sha256)`; every record's `phase` must agree; the file role comes from the manifest, not the name (§5.2.3). A swap is `FAILS CONTRACT` (NT-139). |
| **C-24** | C-8.8: "Independent verification with recomputation, not trust" | The recomputation is from supplied fields, so it is still trust. | Control becomes "independent DB-side correspondence plus anchored manifest"; NT-129 and NT-132–NT-141 (§7, §8). |
| **C-25** | §8.2 S8: "recompute file hashes; apply §5.4; emit MEETS/FAILS" | No DB comparison, no manifest, no anchor; also post-commit verification is detective, not preventive. | Verification plan v5 adds V4 before mutation, V9 after commit, V10 anchor, V11 disposition (§7). |
| **C-26** | §8.5: bundle contents "as §5.5" | The bundle has no manifest or anchor receipt. | Bundle must include `EVIDENCE_MANIFEST_V1`, `VERIFICATION_ATTESTATION_V1` and the anchor receipt (§5.2–§5.4, §7). |
| **C-27** | R-8.3: a verifier "cannot inspect" `audit_fp` elements, "only compare them" | A DB-side comparison can compare the actual tuple without disclosing it. | Per-element boolean comparison (§4.6, §4.7); privacy preserved. |
| **C-28** | D-9: "independent verification is specified" | 0.9I specified a weaker procedure without a trust boundary or anchor. | D-9 is re-pointed to §4 and §5; the claim is now accurate only for 0.9J. |

### 6.4 Claims about dispositions and completeness

| Claim | 0.9I statement | Why it overstates | 0.9J correction |
|---|---|---|---|
| **C-18/C-19/C-20/C-21/C-22/C-23** | NT-125–NT-131 | They test format, privacy, ordering, self-consistency, versioning and skeleton parity, but not DB correspondence, baseline attestation, manifest tamper or phase swap. NT-129 says "given only the bundle" while claiming independent recomputation of every fingerprint, which is impossible for content fingerprints without the row or raw values. | All six are amended; NT-129 now requires L1–L6; NT-132–NT-141 add the ten attacks (§8). |
| **C-29** | Appendix C skeleton ends with "independent read-only verification while quiesce holds" | No manifest, no anchor, no phase binding, no DB comparison shape, no disposition vocabulary. | Appendix C is extended with manifest, phase binding, anchor and verification skeleton; parity is checked by amended NT-131. |
| **—** | §5.5 records only `MEETS`/`FAILS` | There is no incomplete/blocked outcome, so an unperformed check can be silently absorbed. | Four dispositions with explicit precedence (§4.8); `MEETS CONTRACT` requires every layer. |

### 6.5 What 0.9J deliberately does not change

- It does not change the 19 record fields, their order, types, domains, encoding or `record_fp` definition.
- It does not add raw content to the record or to verification.
- It does not change the marker constant, the detector, the classifier, the cohort partition or any count identity.
- It does not remove the confirmation-attack residual or authorize keyed fingerprints.
- It does not claim that DB-side comparison is unconditionally trustworthy; it records the server/function trust assumption as a residual.

## 7. Verification plan v5 (specification only)

This plan supersedes 0.9I §5.5 "Independent verification" and §8.2 S8. It preserves 0.9I §5.5 capture order, and 0.9H §5.5 transaction/lock/isolation. No step has been executed. Every step is `BLOCKED — OD-5` for live database execution, and V10–V11 are additionally `NEEDS OWNER DECISION` because no anchor exists.

### 7.1 Preconditions (all must hold before V0)

1. `OD-5` owner authorization for the authorized disposable or staging database, plus a signed backup marker per 0.9F §4.4.1. **`BLOCKED`.**
2. A quiesce confirmation with evidence that no worker or scheduler holds a claim. **`BLOCKED`.**
3. A pinned checkout; branch, commit and dirty state recorded in the manifest. A dirty checkout generally yields `INCOMPLETE — BLOCKED`. **`BLOCKED`.**
4. An independent verifier identity and a read-only principal. **`NEEDS OWNER DECISION` / `BLOCKED`.**
5. A reviewed DB-side comparison view/function and its digest. **Does not exist.**
6. A chosen integrity anchor with a receipt mechanism. **`NEEDS OWNER DECISION`.**
7. An access-controlled, empty evidence output location. **Does not exist.**
8. A recorded detector digest and classifier digest for the deployed functions. **`BLOCKED — OD-5`.**

None is satisfied. The plan is documentary.

### 7.2 Sequence

```text
V0  Preconditions confirmed; record environment, checkout, run_id and attempt_id.
V1  Producer: BEGIN ISOLATION LEVEL REPEATABLE READ;
    Producer: LOCK TABLE public.notification_outbox IN SHARE ROW EXCLUSIVE MODE;
    Producer: record capture events quiesce_confirmed, backup_marker_recorded,
              transaction_begun, table_lock_acquired.
V2  Producer: export the baseline snapshot (preferred) or open the ordered barrier;
    record baseline_snapshot_exported.
    Verifier: BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
              import the snapshot (preferred) or establish its own snapshot after the lock;
              record verifier_snapshot_taken.
V3  Producer: classify every row with CLASSIFY_V3 and detector v4;
    emit ROW_EVIDENCE_V1 phase='before' -> before.ndjson, sorted by row_id;
    record before_capture_started / before_capture_completed;
    compute and record SHA-256(before.ndjson) before any mutation;
    record before_hash_recorded and the before row count.
V4  Verifier: independently derive every field in Section 4.6 for every baseline row
    from its own read view (DB-side derivation preferred; no raw export);
    compare to before.ndjson;
    confirm the row-id set is a bijection with the view and that every D row is present;
    issue the independent before attestation.
    Gate: first mutation is forbidden unless V4 is PASS.
V5  Producer: only after V4 PASS:
    redact every sent AUTH_LIVE row (subject/body := marker; last_error := NULL);
    delete every non-sent AUTH_LIVE row with status IN ('pending','failed');
    capture N_REDACTED_THIS_RUN and N_DELETED;
    record first_mutation.
V6  Producer: after capture:
    classify every surviving row with CLASSIFY_V3 and detector v4;
    emit ROW_EVIDENCE_V1 phase='after' -> after.ndjson, sorted by row_id;
    record after_capture_started / after_capture_completed;
    compute SHA-256(after.ndjson) before COMMIT;
    record after_hash_recorded and the after row count.
V7  Producer: in-transaction checks (0.9I Section 5.4 and 0.9H Section 5.3):
    class table, set identities, count identities, record_fp recomputation,
    no after-only row. These are producer-side and are not independent evidence.
V8  Producer: COMMIT only if V4, V6 and V7 pass; otherwise ROLLBACK.
    Record transaction_committed.
V9  Verifier: post-commit read-only verification while quiesce still holds:
    new connection and snapshot; derive every surviving row independently;
    compare to after.ndjson; confirm every D id is absent;
    confirm no extra row; confirm status/classification/sent_at/audit tuple.
    Record independent_after_verification_completed.
V10 Producer + Verifier: assemble EVIDENCE_MANIFEST_V1 with exactly one before and
    one after phase binding, the ordered capture events, detector/classifier/comparison
    digests and the observed db_identity; compute the manifest digest;
    submit manifest and attestation digests to the chosen anchor;
    record the anchor receipt and manifest_anchored / verification_attestation_anchored.
V11 Verifier: re-read the anchor receipt; confirm the anchored digest equals the
    presented manifest; complete L1-L6; write VERIFICATION_ATTESTATION_V1;
    set disposition = FAILS if any comparison failed, else INCOMPLETE if any required
    check or anchor is unavailable, else MEETS.
V12 Release quiesce only after V4, V9, V10 and V11 are recorded. On FAILS or
    INCOMPLETE, keep quiesce until the owner-authorized escalation decision is recorded.
```

### 7.3 Gate conditions

| Gate | Requirement | Status |
|---|---|---|
| **V-G1** | Before correspondence (V4) PASS before first mutation | `SPECIFIED — NOT EXECUTED` |
| **V-G2** | In-transaction contract checks (V7) PASS before commit | `SPECIFIED — NOT EXECUTED` |
| **V-G3** | After correspondence (V9) completed before quiesce release | `SPECIFIED — NOT EXECUTED` |
| **V-G4** | Manifest phase binding and anchor receipt verified (V10–V11) | `NEEDS OWNER DECISION`; `SPECIFIED — NOT EXECUTED` |
| **V-G5** | Verifier independence and identity recorded | `NEEDS OWNER DECISION`; `SPECIFIED — NOT EXECUTED` |
| **V-G6** | Disposition computed with precedence; no unvalidated field | `SPECIFIED — NOT EXECUTED` |

### 7.4 What the planner and verifier must not do

- Must not compute `SHA-256(before.ndjson)` after the first mutation; that hash is not a baseline.
- Must not run the "independent" verifier in the producer's session or reuse the producer's transaction.
- Must not accept a bundle-only check as L4, or a self-recomputed `record_fp` as DB correspondence.
- Must not accept a marker boolean as proof of marker equality.
- Must not accept `audit_fp` equality across captures as proof that the tuple matches the row.
- Must not treat a same-bundle hash or a producer-written verifier result as tamper-resistant.
- Must not rely on a filename to establish a phase; the anchored manifest's `phase_bindings` are authoritative.
- Must not delete a row before V4 has validated its before evidence.
- Must not export raw `subject`, `body`, `last_error`, `recipient_email`, `dedupe_key`, `clinic_id` or `kind` to the verifier.
- Must not report `MEETS CONTRACT` when any required check is unavailable, including a missing anchor.
- Must not treat `MEETS CONTRACT` as a test pass, G2 closure, worker authorization or Phase 1 authorization.

### 7.5 Detector assertions (preserved from 0.9I §8.4)

The detector assertions are unchanged in substance and now also apply to DB-side derived scans:

1. For every after row with both markers and `last_error_is_null`, each scan is `TOKEN_ABSENT`.
2. `N_TOKEN_SCAN_AFTER = 0`, `N_TOKEN_SCAN_LAST_ERROR_AFTER = 0`, `N_TOKEN_DECODE_UNSAFE_AFTER = 0` for activation, computed with v4.
3. A before `TOKEN_PRESENT` row whose after scan is not `TOKEN_ABSENT` did not get a clean redaction and fails.
4. `N_PCT_MALFORMED_ONLY_BEFORE/AFTER` is diagnostic, not a gate.
5. The DB-side detector digest equals the manifest digest; otherwise the comparison is `INCOMPLETE — BLOCKED`.

### 7.6 Evidence bundle contents

The bundle contains, and contains only, the following. No raw content and no credential.

1. `EVIDENCE_MANIFEST_V1` (canonical JSON).
2. `before.ndjson` and `after.ndjson`.
3. `SHA-256(before.ndjson)` and `SHA-256(after.ndjson)`, recorded in the manifest phase bindings and independently computed by the verifier.
4. The anchor receipt and the anchor entry identifier.
5. `VERIFICATION_ATTESTATION_V1`.
6. The four `N_SENT_AUTH_*` counts, `N_DELETED`, `N_TOTAL_BEFORE/AFTER`, `N_TOKEN_SCAN`, `N_TOKEN_SCAN_LAST_ERROR`, `N_TOKEN_DECODE_UNSAFE`, and `N_PCT_MALFORMED_ONLY` as a diagnostic.
7. The non-secret `db_identity` and the recorded detector/classifier/comparison digests.
8. The verifier's identity, independence declaration and disposition.

The bundle does **not** contain a private key, a signing key reference that discloses key material, a password, a DSN, a certificate, a token, raw row content, a recipient address, a dedupe key or a clinic identifier in the clear.

### 7.7 Execution status

Every step V0–V12 is `SPECIFIED — NOT EXECUTED` and `BLOCKED — OD-5` for the database portion. V10–V11 are additionally `NEEDS OWNER DECISION` because no anchor, key or evidence store exists. No `before.ndjson`, `after.ndjson`, manifest, receipt or attestation exists. No hash in this document is run evidence; the only hashes are documentary file hashes in §11.3.

## 8. Amended and new tests

Every row in this section is **`SPECIFIED — NOT EXECUTED`**. No test code, SQL, fixture, verifier or evidence exists. No test was executed or reported passed. The fixtures are descriptions, not live data.

### 8.1 Amended 0.9I tests

NT-126 (canonicalization, NULL and boundary) is unaffected by F9/F10 and remains as written in 0.9I. NT-125, NT-127, NT-128, NT-129, NT-130 and NT-131 are amended below; their IDs, and the underlying 0.9I requirement that they not be renumbered, are preserved.

| ID | Fixture | Operation | Expected result | Status |
|---|---|---|---|---|
| **NT-125** | **Record completeness and field correspondence.** A mixed fixture with a NULL `clinic_id` row, a NULL `last_error` row, an empty-string `last_error` row, a marker in only one content field, a sent live row, a sent redacted row, a quarantine row and a non-sent live row. The database is the authorized disposable target (`BLOCKED — OD-5`). | Generate `ROW_EVIDENCE_V1` before and after. For every record, derive every field DB-side from the actual row (§4.6) and compare. Repeat with the verifier's view established before mutation. | Exactly 19 fields in order, no missing or extra field; NULL vs empty distinct; every content fingerprint, marker boolean, `last_error_is_null`, detector tri-state, `audit_fp` element, `sent_at`, `status` and recomputed classification matches the actual row; a missing DB check yields `INCOMPLETE — BLOCKED`, never `MEETS CONTRACT`. | `SPECIFIED — NOT EXECUTED` |
| **NT-127** | **Privacy under independent verification.** A fixture containing a unique sentinel token string and a unique sentinel email address; a DB-side comparison view/function installed in a disposable schema. | Run the verifier and inspect the NDJSON bytes, the comparison response, temporary files, logs, error messages and the attestation. | Neither sentinel nor any raw `subject`, `body`, `last_error`, `recipient_email`, `dedupe_key`, `clinic_id` or `kind` appears in any evidence byte, comparison response, temporary file, log or error; the comparison response contains only `row_id`, field name, boolean and reason code; the record still proves marker equality and equality across captures via DB correspondence. | `SPECIFIED — NOT EXECUTED` |
| **NT-128** | **Capture ordering and baseline integrity.** A disposable run with an injected delay between the table lock and the first mutation; a verifier view obtained before the mutation. | Instrument the producer and verifier; inspect the ordered capture events and the independent before attestation. | `SHA-256(before.ndjson)` is recorded before the first `UPDATE`/`DELETE`; the verifier's snapshot is established after `table_lock_acquired` and before `first_mutation`; the independent before attestation precedes `first_mutation`; a rolled-back run discards both files; a hash computed only after mutation is rejected as evidence; a missing before attestation is `INCOMPLETE — BLOCKED`. | `SPECIFIED — NOT EXECUTED` |
| **NT-129** | **Independent verification and row-set proof.** A correct bundle produced by an authorized run; a bundle-only verifier with no database access; a separate verifier with read-only DB access; an anchored manifest. | Apply §4.2 and §7. Compare the bundle-only verifier's disposition with the DB-connected verifier's disposition. | The bundle-only verifier cannot reach L4 and returns `INCOMPLETE — BLOCKED`, even if L1–L3 pass; the DB-connected verifier independently derives every field, confirms the before and after row sets, the deletion set and the anchored phase bindings, and reports `MEETS CONTRACT` only on a fully correct bundle; it reports `FAILS CONTRACT` with the first failing `row_id`/field on a mismatch, a swapped `row_id`, an extra after-only row, a missing after row, or a redacted row whose actual `record_fp` is unchanged; `record_fp` recomputation alone is never reported as independent verification. | `SPECIFIED — NOT EXECUTED` |
| **NT-130** | **Versioning, manifest integrity and tamper detection.** Records with `evidence_version='ROW_EVIDENCE_V2'`; a changed field order; a mutated `subject_fp`; a manifest with a changed before hash; a manifest with a changed `phase_bindings` entry; a valid manifest with a missing anchor receipt. | Verifier and manifest parser. | Unknown record version rejected without parsing; changed field order fails L2/L4; mutated fingerprint fails self-consistency and DB correspondence; a manifest hash mismatch is `FAILS CONTRACT`; a phase-binding mismatch is `FAILS CONTRACT`; a missing anchor receipt is `INCOMPLETE — BLOCKED`; no "best effort" acceptance; a same-bundle report cannot repair any of these. | `SPECIFIED — NOT EXECUTED` |
| **NT-131** | **Appendix C parity.** Appendix C of 0.9J against 0.9I §5.2–§5.3 and §5.2–§5.4 of this document. | Text search and checklist. | Same 19 record fields in the same order; same domains, `OPT`/`BOOL`/`HASH`, `canon_ts` and `phase` exclusion; the manifest fields, phase bindings, anchor receipt, capture-event order and four dispositions in Appendix C match §5 and §7; no second encoding and no second manifest definition. | `SPECIFIED — NOT EXECUTED` |

### 8.2 New tests (NT-132–NT-141)

Each test is a required attack or failure mode. The fixture is fabricated or disposable; no live production data is used.

| ID | Fixture / attack | Operation | Expected result | Status |
|---|---|---|---|---|
| **NT-132** | **Valid `record_fp`, wrong `subject_is_marker`.** A record with correct `run_id`, `row_id`, fingerprints and `audit_fp`, but `subject_is_marker=false` while the actual row's `subject` is exactly `[redacted:auth-secret]` (and the reverse variant). `record_fp` is recomputed over the fabricated boolean so L2 passes. | L2 recomputation, then L4 DB-side marker predicate comparison. | L2 passes (self-consistent); L4 fails on `subject_is_marker`; disposition `FAILS CONTRACT` with `row_id` and field name; the boolean is never accepted as marker proof. | `SPECIFIED — NOT EXECUTED` |
| **NT-133** | **Internally consistent fabricated content fingerprints.** `subject_fp` and `body_fp` computed from fabricated values, with `record_fp` recomputed consistently over them, but not matching the actual database row. | L2 recomputation, then L4 DB-side fingerprint derivation. | L2 passes; L4 fails on `subject_fp` and `body_fp`; disposition `FAILS CONTRACT`; no raw value is printed; the fabricated record cannot be made `MEETS CONTRACT` by any same-bundle hash. | `SPECIFIED — NOT EXECUTED` |
| **NT-134** | **Incorrect `audit_fp` with an otherwise valid record.** All fields except `audit_fp` match; `record_fp` is recomputed over the incorrect `audit_fp` so L2 passes. | L4 DB-side recomputation of each of the seven audit tuple elements and the whole `audit_fp`. | `audit_fp` and at least one named `audit.<element>` fail; disposition `FAILS CONTRACT`; the response names the field but not its value; equality across captures is not accepted as correspondence. | `SPECIFIED — NOT EXECUTED` |
| **NT-135** | **Deleted baseline row must be validated before deletion.** A `D` row (non-sent `AUTH_LIVE`, `status='pending'`) present in `before.ndjson`; the verifier view is opened before mutation in one variant and only after commit in another. | Variant A: before attestation before deletion. Variant B: verifier arrives after the row is deleted. | Variant A: the row is present in the verifier's view, every field matches, the before attestation enumerates it, and after verification confirms absence; `MEETS CONTRACT` is possible if all other checks pass. Variant B: the row cannot be read, the before attestation is `INCOMPLETE — BLOCKED`, and no later evidence can upgrade it. A missing before record for a deleted row is `FAILS CONTRACT`. | `SPECIFIED — NOT EXECUTED` |
| **NT-136** | **After-state row differs from the evidence.** A surviving row whose actual `body` was changed after capture (or whose `last_error` was set while the record says `null`), with a self-consistent after record. | Post-commit L4 derivation for the surviving row. | Mismatch on `body_fp`/`body_is_marker`/`last_error_fp`/`last_error_is_null`, as applicable; disposition `FAILS CONTRACT`; the exact `row_id` and field are reported; the in-transaction self-check cannot cure a post-commit divergence. | `SPECIFIED — NOT EXECUTED` |
| **NT-137** | **Modified NDJSON with an unchanged manifest.** One byte group in `after.ndjson` is changed; the manifest and its copied hashes are not changed. | L1, L3, L5. | L1 may pass or fail depending on the edit; L3 file hash does not match the bound `sha256`; disposition `FAILS CONTRACT`; the manifest's own digest is unchanged, so the mismatch is detectable; no `MEETS CONTRACT`. | `SPECIFIED — NOT EXECUTED` |
| **NT-138** | **Modified NDJSON plus correspondingly modified untrusted report/hash bundle.** The file, the copied hash and the producer-written verifier result are all rewritten consistently, so the same-bundle values agree. The manifest digest is anchored externally. | L3 against the same-bundle values, then L5 against the anchor. | Same-bundle L3 passes (this is exactly why it is insufficient); the anchored manifest digest does not match the presented manifest/files; disposition `FAILS CONTRACT` if the anchor is available and differs; `INCOMPLETE — BLOCKED` if no anchor exists. It is never `MEETS CONTRACT`. | `SPECIFIED — NOT EXECUTED` |
| **NT-139** | **Before/after phase swap.** The two files are swapped, or the before file is presented under the after binding, with filenames adjusted. `record_fp` values are valid because `phase` is excluded. | Manifest phase-binding validation, per-record `phase` agreement, L4 correspondence, L5 anchor. | The file role is taken from the anchored `phase_bindings`, not the filename; the record `phase` disagrees with the binding or the row set/DB correspondence fails; disposition `FAILS CONTRACT`; `record_fp` equality cannot hide the swap; the anchored manifest digest also fails if both files and hashes were rewritten. | `SPECIFIED — NOT EXECUTED` |
| **NT-140** | **Missing independent baseline attestation.** A complete-looking bundle with before/after files, hashes and a producer-written report, but no independent before attestation (or an attestation issued after the first mutation). | Check the capture-event order and the attestation's sequence relative to `first_mutation`; check verifier identity and independence. | Disposition `INCOMPLETE — BLOCKED`; a deleted row can no longer be validated, so no later check can upgrade the result; if a required comparison also failed, `FAILS CONTRACT` takes precedence; `MEETS CONTRACT` is impossible. | `SPECIFIED — NOT EXECUTED` |
| **NT-141** | **Unavailable verifier or unavailable integrity anchor.** Variant A: no independent verifier or verifier cannot reach the database. Variant B: the anchor service/key/ledger is unavailable, returns no receipt, or returns a different digest. | Attempt V4, V9, V10 and V11. | Variant A: `INCOMPLETE — BLOCKED`; a bundle-only review is not L4; the run may be documented but cannot be `MEETS CONTRACT`. Variant B: `INCOMPLETE — BLOCKED` if no receipt can be obtained; `FAILS CONTRACT` if the receipt digest differs. Neither variant is reported as success or as a test pass. | `SPECIFIED — NOT EXECUTED` |

### 8.3 Test-status summary

| Group | IDs | Count | Status |
|---|---|---|---|
| Amended 0.9I tests | NT-125, NT-127, NT-128, NT-129, NT-130, NT-131 | 6 | `SPECIFIED — NOT EXECUTED` |
| Unchanged 0.9I test | NT-126 | 1 | `SPECIFIED — NOT EXECUTED` (as 0.9I) |
| New F9/F10 tests | NT-132–NT-141 | 10 | `SPECIFIED — NOT EXECUTED` |
| Total touched by 0.9J | — | 16 | **all `SPECIFIED — NOT EXECUTED`** |

The next free NT identifier after 0.9J is **NT-142**. No existing ID is reused or renumbered. NT-01–NT-124 retain their 0.9I status; NT-105–NT-114 retain their 0.9I amended evidence assertions and remain `SPECIFIED — NOT EXECUTED`.

## 9. Residuals, unresolved items and owner decisions

### 9.1 Residual risk (F9)

| Residual | Description | Position |
|---|---|---|
| **R-9.1** | DB-side correspondence trusts the database server and the reviewed comparison view/function; a compromised server can return `match = true` for a fabricated record | Stated limitation; the purpose is to remove the producer's self-assertion, not to prove the server uncompromised. Independent server administration is outside this document. |
| **R-9.2** | After-state verification is post-commit and detective; it cannot roll back a bad cleanup | Stated; the preventive checks are V4 before mutation and V7 before commit. A failure is `FAILS CONTRACT` with owner-authorized remediation, not rollback. |
| **R-9.3** | Deleted-row before correspondence is available only before deletion; a missed window is permanent | Stated; V4 is a hard gate before mutation. A missed window is `INCOMPLETE — BLOCKED` forever for that run. |
| **R-9.4** | No anchor exists, so no run can currently reach `MEETS CONTRACT` | Stated; `NEEDS OWNER DECISION` for anchor choice, key/identity, service and retention. |
| **R-9.5** | The unkeyed-fingerprint confirmation attack remains; a per-field equality oracle is visible to the verifier role | Preserved from 0.9I; access control bounds it; keyed mode is an unnumbered owner need and is not authorized. |
| **R-9.6** | `pg_export_snapshot()`, `SET TRANSACTION SNAPSHOT`, `pg_control_system()` and the comparison function/grants are specified but `NOT VERIFIED` on the target database | `BLOCKED — OD-5`; ordered-barrier mode is the fallback, with a weaker baseline proof. |
| **R-9.7** | The verifier's independence is declared and recorded, not mathematically proven | Organizational control; the attestation records the relationship and the owner accepts or rejects it. |
| **R-9.8** | A manifest can omit a required file or event; a verifier that only checks what is present would accept an incomplete bundle | Required: exactly two phase bindings, exactly the required event names, bijection of row sets. A missing item is `INCOMPLETE — BLOCKED` or `FAILS CONTRACT`, never ignored. |
| **R-9.9** | Whole-table capture may be operationally heavy for a large outbox | 0.9I Appendix B question 7 remains open; a bucketed capture would require a new evidence version because the file set and manifest bindings change. Not decided here. |
| **R-9.10** | The manifest and attestation contain labels and identifiers that could be sensitive in aggregate | They contain no content, PII or credentials; access control applies to the bundle and the anchor. A label policy is an owner decision. |

### 9.2 Residual risk (F10)

| Residual | Description | Position |
|---|---|---|
| **R-10.1** | No anchor mechanism is selected | `NEEDS OWNER DECISION` (`ANCHOR-1`); L5 is `INCOMPLETE — BLOCKED`. |
| **R-10.2** | No key, signing identity or key custody exists | `NEEDS OWNER DECISION` (`ANCHOR-2`); a signed manifest cannot be produced. |
| **R-10.3** | No external service or independently controlled store exists | `NEEDS OWNER DECISION` (`ANCHOR-3`); no receipt can be produced. |
| **R-10.4** | Retention period is not fixed | `NEEDS OWNER DECISION` (`ANCHOR-4`); 0.9I's unnumbered need is preserved, not numbered. |
| **R-10.5** | The anchor proves bundle integrity, not DB correspondence or cleanup correctness | Stated explicitly (§5.5); L4 and L6 are separate. |
| **R-10.6** | An anchor operator or key holder becomes a trust anchor | Stated; owner accepts the trust model or chooses a different mechanism. |
| **R-10.7** | A manifest digest is only as good as the canonicalization used to compute it | The manifest must use the same canonical JSON discipline as the record (sorted keys or fixed field order, UTF-8, no BOM, LF, no trailing newline); an unknown canonicalization is `INCOMPLETE — BLOCKED`. |

### 9.3 Owner decisions

No owner decision is created, renumbered, reused or closed by 0.9J.

| Decision | 0.9J position |
|---|---|
| `OD-4` (decode at ingest?) | Open; untouched |
| `OD-5` (live DB access) | **`BLOCKED`**; the sole execution blocker for L4/L6 |
| `OD-7`, `OD-8`, `OD-9` | Open; untouched |
| `OD-13` (rotation) | Open; still the only true mitigation for a residual token |
| `OD-16` | **`NEEDS OWNER DECISION`**; separate and non-blocking |
| `OD-17`, `OD-18` | Open; untouched |
| `OD-19` | Unassigned; not used |
| **ANCHOR-1** anchor mechanism | `NEEDS OWNER DECISION`; unnumbered |
| **ANCHOR-2** signing key/identity and custody | `NEEDS OWNER DECISION`; unnumbered |
| **ANCHOR-3** external service/store | `NEEDS OWNER DECISION`; unnumbered |
| **ANCHOR-4** evidence retention period | `NEEDS OWNER DECISION`; unnumbered |
| **ANCHOR-5** verifier identity and independence acceptance | `NEEDS OWNER DECISION`; unnumbered |
| **ANCHOR-6** read-only verification role and comparison grant | `NEEDS OWNER DECISION`; depends on `OD-5`; unnumbered |
| **ANCHOR-7** keyed fingerprint mode | `NEEDS OWNER DECISION`; existing unnumbered need, preserved |

The seven `ANCHOR-*` items are recorded as needs, not decisions. They do not consume `OD-19` and do not amend the 0.9C register.

### 9.4 Unresolved issues in 0.9J

1. No independent reviewer has reviewed 0.9J. Its status is "ready for re-review", not "approved".
2. No verifier, comparison function, manifest writer, anchor client, key, service or bundle exists.
3. F9/L4 and F10/L5 are unexecuted and blocked by `OD-5` and the anchor decisions respectively.
4. The target-database behaviour of snapshot export, system identifier reads and the comparison function is `NOT VERIFIED`.
5. The after-state verification is detective, not preventive.
6. The confirmation-attack residual has no cryptographic fix in this version.
7. The whole-table versus bucketed capture question is unresolved.
8. The verifier's independence is an organizational control, not a technical proof.

## 10. Cross-document reference map

| Topic | Authoritative source after 0.9J | Superseded / re-pointed |
|---|---|---|
| Detector v4 and percent classes | 0.9I §4.2–§4.3 (preserved) | No change |
| Malformed-only policy | 0.9I §4.5 (preserved) | No change |
| `ROW_EVIDENCE_V1` fields, encoding, domains | 0.9I §5.2–§5.3 (preserved) | No change |
| Row-class partition and count identities | 0.9H §5.2–§5.3, 0.9I §5.4 (preserved) | No change |
| What the evidence record proves | **0.9J §4.2, §6** | 0.9I §5.2 "used to prove" columns; §5.4 sufficiency claims |
| Independent verification procedure | **0.9J §4.4–§4.8, §7** | 0.9I §5.5 "Independent verification"; §8.2 S8 |
| DB-side comparison design | **0.9J §4.7** | New |
| Trust boundary (L1–L6) | **0.9J §4.2** | New |
| Disposition vocabulary | **0.9J §4.8** | 0.9I §5.5 step 7 (MEETS/FAILS only) |
| Evidence manifest and phase binding | **0.9J §5.2–§5.3** | 0.9I §5.5 "Evidence bundle"; §5.6 Binding |
| Integrity anchor | **0.9J §5.4–§5.7** | 0.9I §5.5 Retention / bundle hashes |
| Verification plan | **0.9J §7** (v5) | 0.9I §8 (v4) |
| Tests | **0.9J §8** | 0.9I NT-125, NT-127–NT-131 amended; NT-132–NT-141 new |
| Retention | 0.9I §5.5, restated as `NEEDS OWNER DECISION` | No period set |
| Confirmation-attack residual | 0.9I §5.6, §9.2 (preserved) | No change |
| `CLASSIFY_V3` | 0.9H §8.2 (preserved) | No change |
| Contract A / Contract B | 0.9H §6 (preserved) | No change |
| Worker gate | 0.9H §7.5 (preserved) | No change |
| OD register | 0.9C (unchanged) | No OD created or closed |
| Outbox skeleton | **0.9J Appendix C** | 0.9I Appendix C extended for manifest/anchor |
| Tracker entry | `STAGE4_SECURITY_REMEDIATION.md` §34 (append-only) | §33 remains |

**Precedence rule.** For evidence authenticity, independent verification, manifest and anchor topics, 0.9J governs over 0.9I, which governs over 0.9H. For F7 and all other topics, 0.9I and 0.9H govern as before. 0.9J does not speak to a topic it does not address. Where 0.9J and an earlier document agree, the earlier document is still valid and is not re-enacted.

## 11. Consistency results and final status

### 11.1 Documentary checks performed

These are **`DOCUMENTARY CHECK PASSED`**. They are text-level checks of this document and file-byte preservation checks. They are not tests, not database checks and not implementation checks.

| # | Check | Result |
|---|---|---|
| D-1 | §4.2 defines six distinct layers and states what each does and does not prove | `DOCUMENTARY CHECK PASSED` |
| D-2 | No statement in §4 claims that `record_fp` alone proves database correspondence | `DOCUMENTARY CHECK PASSED` |
| D-3 | Every evidence field in §4.6 has a DB-side derivation and a failure effect | `DOCUMENTARY CHECK PASSED` |
| D-4 | Before-state verification precedes mutation and covers rows later deleted | `DOCUMENTARY CHECK PASSED` |
| D-5 | After-state verification covers surviving rows and has an incomplete/blocked disposition | `DOCUMENTARY CHECK PASSED` |
| D-6 | No verifier path reports `MEETS CONTRACT` without L1–L6 and an anchor | `DOCUMENTARY CHECK PASSED` |
| D-7 | DB-side comparison design returns only comparison results/fingerprints, no raw content | `DOCUMENTARY CHECK PASSED` |
| D-8 | Phase is bound by an anchored manifest because it is excluded from `record_fp` | `DOCUMENTARY CHECK PASSED` |
| D-9 | No key, credential, signing identity, service or retention period is invented | `DOCUMENTARY CHECK PASSED` |
| D-10 | Every 0.9I overstated claim C-01–C-29 is reconciled | `DOCUMENTARY CHECK PASSED` |
| D-11 | NT-125, NT-127, NT-128, NT-129, NT-130 and NT-131 are amended; NT-132–NT-141 exist; all are `SPECIFIED — NOT EXECUTED` | `DOCUMENTARY CHECK PASSED` |
| D-12 | No new OD is created; `OD-19` is unused; `OD-5` remains `BLOCKED`; `OD-16` remains `NEEDS OWNER DECISION` | `DOCUMENTARY CHECK PASSED` |
| D-13 | F7 v4, F4–F6, cohorts, counts, Contract A/B, classifier, worker gate, O1–O9/O11, `D-Q2`, `D-Q5`, O11's four prerequisites, G2, O10/O12, worker disabled and Phase 1 unauthorized are preserved | `DOCUMENTARY CHECK PASSED` |
| D-14 | 0.9C–0.9I and every earlier document are byte-identical (hash table below) | `DOCUMENTARY CHECK PASSED` |
| D-15 | Tracker §§1–§33 preserved; §34 and additive header/§0 mentions only | `DOCUMENTARY CHECK PASSED` |

`DOCUMENTARY CHECK PASSED` is not a claim that the documentation is correct, that any control works or that any test passed.

### 11.2 Test-status summary

| Group | IDs | Count | Status |
|---|---|---|---|
| Amended 0.9I tests | NT-125, NT-127–NT-131 | 6 | `SPECIFIED — NOT EXECUTED` |
| Unchanged 0.9I test | NT-126 | 1 | `SPECIFIED — NOT EXECUTED` |
| New F9/F10 tests | NT-132–NT-141 | 10 | `SPECIFIED — NOT EXECUTED` |
| Total touched | — | 16 | **all `SPECIFIED — NOT EXECUTED`** |

No test is reported passed, failed, green, executed or verified at runtime. The next free NT identifier is **NT-142**.

### 11.3 Preservation hashes

Computed over the exact bytes on disk after writing 0.9J and before appending tracker §34. These are documentary hashes of files, not run evidence.

| File | Bytes | SHA-256 |
|---|---|---|
| `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | 57,430 | `a472f601ac46d4230eaffd89ea277e9dd6def4b4026a7218fb0a08df8e1b59f1` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` | 181,465 | `b8d4a3249bb1c1623602c76c718fb0527d2488e54adcd539875e9e4b68cfb399` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` | 117,333 | `3cc9bf6e64e19c5c4c13436bdd4f7cb3e602b2a0df9fe12f8b1b2ef5c48b0051` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` | 134,590 | `c6521cbc2a33b59ae2c5edfdd1775deecd8514fb886f3e95b95332960693048d` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` | 86,992 | `2a05708224d1ea01810b770a8dafd40b71a8b275e03cb588382e02f359a1ee88` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md` | 97,704 | `5f4097e80c2065ec31cad05bbdb8139590a1fb99e49f36e55f3bfe4fff8a68e2` |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9I.md` | 103,627 | `7ffbbdb3f10ba5ac70f1346fc468b4a093b12bbb32cb38b87ed7ec936f8b44ee` |

0.9J's own bytes, lines and SHA-256 cannot be embedded inside 0.9J; they are recorded in tracker §34 and in the phase report. 0.9B and the Phase 0 documents are untouched and are covered by the tracker's append-only discipline and the final `git status`.

### 11.4 Final status

**`0.9J DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**

This status means exactly: the F9 and F10 defects are corrected in text, with a six-layer trust boundary, a before/after independent verification contract against actual rows, a DB-side comparison design, an evidence manifest and phase binding, an integrity-anchor specification with explicit owner decisions, a claim-by-claim reconciliation, verification plan v5 and amended/new tests; and the document is ready for a reviewer who did not write it. It does **not** mean any of the following:

- that 0.9J has been independently reviewed or approved;
- that F9 or F10 is implemented, that any verifier or anchor exists, or that any test has run;
- that G2 is closed, that Stage 5 or Phase 1 is authorized, or that the worker may be activated;
- that any live database fact has been verified;
- that `OD-5` is resolved or that any anchor decision has been made.

**Preserved verdicts.** 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`. 0.9D, 0.9E, 0.9F, 0.9G, 0.9H and 0.9I remain `... READY FOR INDEPENDENT RE-REVIEW` as previously recorded. No verdict is rewritten, upgraded or downgraded.

## Appendix A — 0.9I anchors superseded

The exact 0.9I statements that 0.9J replaces for evidence authenticity, independent verification and integrity. The 0.9I file is unchanged.

| Anchor | 0.9I text (key terms verbatim or closely paraphrased) | Replaced by |
|---|---|---|
| §5.2 field table | `subject_fp`/`body_fp` "Marker equality without content"; fingerprints prove field equality | §4.6: equality is proven only against a row derivation; §6 C-01 |
| §5.2 field table | Booleans let a verifier "test the §5.4 predicates without recomputing any hash" | §4.6: booleans are derived DB-side and compared; §6 C-02 |
| §5.2 field table | `audit_fp` proves "all other audit fields unchanged" | §4.6/§4.7: every tuple element is recomputed and compared; §6 C-03 |
| §5.3.6 | `record_fp` equality iff every covered field is unchanged | §4.2, §6 C-05: true of records, not rows |
| §5.4 | "`record_fp` equality therefore proves the `S_R` ... invariants" | §4.4/§4.5, §6 C-06: requires before and after DB correspondence |
| §5.4 | "The boolean fields are what prove exact marker equality" | §4.6, §6 C-07: the row proves it; the boolean asserts it |
| §5.5 | "Independent verification ... using only the bundle and a read-only connection" | §4.4/§4.5, §6 C-09: own DB view, comparison, not bundle-only |
| §5.5 step 2 | Recompute `record_fp` from its own fields as verification | §4.2 L2, §6 C-10: self-consistency only |
| §5.5 step 3 | `audit_fp` as an opaque equality token | §4.6/§4.7, §6 C-11: DB-side tuple comparison |
| §5.5 step 7 | "There is no 'trust the report' path" | §4.8, §6 C-12: enforced by L4 and the anchor |
| §5.5 Evidence bundle | Files, hashes and verifier result in the same mutable bundle | §5.2–§5.4, §6 C-13: manifest plus independent anchor |
| §5.5 Retention | Access-controlled "as security evidence" | §5.4, §6 C-14: access control is not tamper evidence |
| §5.6 Binding | `run_id` inside `record_fp` prevents transplant "without detection" | §4.4.2/§5.2, §6 C-15: needs the row and the anchored run identity |
| §5.6 Binding | `phase` outside `record_fp`; files distinguished by "name, hash and the capture procedure" | §5.2.3, §6 C-16: anchored phase bindings plus per-record phase |
| §5.8 NT-125–NT-131 | Completeness, privacy, ordering, self-consistency, versioning, skeleton parity | §8.1: amended with DB correspondence, baseline attestation, manifest, phase swap |
| §8.2 S8 | "recompute file hashes; apply §5.4; emit MEETS/FAILS" | §7 V4/V9/V10/V11; §6 C-25 |
| §8.5 | Bundle "As §5.5" | §7.6: manifest, attestation and anchor receipt |
| §9.2 R-8.3 | A verifier "cannot inspect" the audit tuple, "only compare them" | §4.6/§4.7, §6 C-27: per-element boolean comparison |
| §11.1 D-9 | "Before-hash-before-mutation and independent verification are specified" | §4, §5, §7; §6 C-28 |
| Appendix C | Capture order ends with "independent read-only verification while quiesce holds" | Appendix C of this document: manifest, phase binding, anchor, DB comparison |

## Appendix B — Questions for the independent re-review

1. **Trust boundary.** Are L1–L6 the right decomposition, and is any required check missing from it?
2. **Before window.** Is the exported-snapshot mode sufficient to prove the same baseline, or is the ordered barrier too weak to be permitted? Should the order of `verifier_snapshot_taken` and `before_hash_recorded` be stricter?
3. **Deleted rows.** Is "no before attestation before mutation means the run is permanently `INCOMPLETE — BLOCKED`" the correct stance, or should deletion be forbidden entirely until a separate owner authorization?
4. **DB-side comparison.** Is a derived view preferable to a comparison function for least privilege? Does either shape leak more than a per-field equality oracle?
5. **Server trust.** Is the residual that a compromised database server can lie acceptable, or is an independent row attestation (for example, a database-signed export) required?
6. **Audit tuple.** Is per-element boolean comparison acceptable, or does naming the mismatching element disclose too much?
7. **Phase binding.** Is `(phase, filename, sha256)` in an anchored manifest sufficient given that `phase` is excluded from `record_fp`? Should the record include a phase-binding digest instead, which would be a new evidence version?
8. **Manifest canonicalization.** Is canonical JSON with a fixed field order sufficient, or must it reuse `OPT`/`LEN`/`HASH` as well?
9. **Anchor choice.** Which of A, B, C or D is appropriate, and what key custody, service and retention model should the owner approve?
10. **Attestation.** Is `VERIFICATION_ATTESTATION_V1` complete, and should the verifier's tool digest be mandatory rather than optional?
11. **Disposition precedence.** Is `FAILS` over `INCOMPLETE` over `MEETS` correct when a mismatch and an unavailable check coexist?
12. **Residuals.** Are R-9.1–R-9.10 and R-10.1–R-10.7 stated honestly, with no residual downgraded to "acceptable" without an owner decision?

## Appendix C — Evidence, verification and manifest skeleton (non-executable)

Documentation only. Not valid SQL, not parsed by PostgreSQL, contains no live DDL and must not be applied. Names and shapes only.

```text
-- PRESERVED FROM 0.9I: current status contract
CURRENT_STATUSES_V1 := ('pending', 'sent', 'failed')
CURRENT_NON_SENT_V1 := ('pending', 'failed')
CURRENT_SENT_V1     := ('sent')
FUTURE_STATUSES_PROPOSED := ('sending', 'retrying')   -- future only; never in a current predicate

-- PRESERVED FROM 0.9I: detector v4 (single source: 0.9G 6.2)
-- ordinary (not has_wf) | valid-only (has_wf and not has_mf) | mixed (has_wf and has_mf)
-- ordinary -> TOKEN_ABSENT after literal scan; mixed -> UNSAFE_TO_DECODE before any pass
-- valid-only -> at most two strict decode passes; invalid UTF-8 / NUL / residual escape -> UNSAFE
detect_token_content_v1(p_field text) RETURNS text  -- TOKEN_PRESENT | TOKEN_ABSENT | UNSAFE_TO_DECODE

-- PRESERVED FROM 0.9I: classifier v3
classify_outbox_row(p_status, p_kind, p_subject, p_body, p_last_error, p_sent_at) RETURNS text

-- PRESERVED FROM 0.9I: evidence primitives and 19-field record
u32be(n); U(c); OPT(f); BOOL(b); HASH(d,p)
D_SUBJECT='ROW_EVIDENCE_V1.subject'; D_BODY='ROW_EVIDENCE_V1.body'
D_LAST_ERROR='ROW_EVIDENCE_V1.last_error'; D_AUDIT='ROW_EVIDENCE_V1.audit'
D_RECORD='ROW_EVIDENCE_V1.record'
canon_ts(t) := to_char((t AT TIME ZONE 'UTC'), 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"')
MARKER := '[redacted:auth-secret]'
ROW_EVIDENCE_V1 := {
  evidence_version, run_id, phase, row_id, status, classification, sent_at,
  subject_fp, body_fp, last_error_fp,
  subject_is_marker, body_is_marker, last_error_is_marker, last_error_is_null,
  subject_scan, body_scan, last_error_scan,
  audit_fp, record_fp
}
-- record_fp excludes phase and itself

-- NEW IN 0.9J: trust layers (normative, non-executable)
L1 file-format validity
L2 record self-consistency        -- record_fp recomputation; NOT DB correspondence
L3 file-hash integrity vs manifest
L4 evidence-to-actual-row correspondence   -- DB-side derivation required
L5 capture authenticity           -- anchored manifest + ordered events + verifier identity
L6 final row-set / cleanup contract
disposition := FAILS_CONTRACT if any performed check failed
             | INCOMPLETE_BLOCKED if any required check or anchor unavailable
             | MEETS_CONTRACT only if all L1-L6 completed and matched

-- NEW IN 0.9J: DB-side comparison shape (design only; no object exists)
-- Shape A: read-only derived view, no raw columns
row_evidence_view_v1(row_id, status, classification, sent_at_canon,
  subject_fp, body_fp, last_error_fp,
  subject_is_marker, body_is_marker, last_error_is_marker, last_error_is_null,
  subject_scan, body_scan, last_error_scan, audit_fp)
-- Shape B: comparison function returning only (row_id, field_name, match, reason_code)
row_evidence_compare_v1(p_run_id, p_phase, p_expected_projection)
-- both: fail closed; no raw content; no side effects; digest recorded in the manifest

-- NEW IN 0.9J: evidence manifest (canonical JSON; fixed field order)
EVIDENCE_MANIFEST_V1 := {
  manifest_version, run_id, attempt_id, checkout_branch, checkout_commit, checkout_dirty,
  db_identity{database_name, server_version, cluster_system_identifier, host_label, port_label, environment_note},
  environment_label, evidence_version, detector_digest, classifier_digest, comparison_digest,
  phase_bindings[2]{
    phase, filename, sha256, bytes, row_count,
    capture_started_event, capture_completed_event, hash_recorded_event
  },
  capture_events[...](sequence, name, canon_ts, actor),
  retention_class, anchor_mechanism, anchor_reference, created_at, created_by
}
-- exactly one before and one after binding; record.phase must equal its file binding
-- every delivered file is referenced exactly once

-- NEW IN 0.9J: verifier attestation
VERIFICATION_ATTESTATION_V1 := {
  attestation_version, run_id, attempt_id, manifest_sha256, anchor_reference,
  verifier_identity, verifier_independence{same_operator:false},
  verifier_tool_digest, db_identity_observed,
  layers{L1,L2,L3,L4,L5,L6: PASS|FAIL|INCOMPLETE},
  before_summary, after_summary, disposition, limitations, completed_at
}

-- NEW IN 0.9J: required capture-event order
quiesce_confirmed -> backup_marker_recorded -> transaction_begun -> table_lock_acquired
-> baseline_snapshot_exported | verifier_snapshot_taken -> before_capture_started
-> before_capture_completed -> before_hash_recorded -> independent_before_attestation
-> first_mutation -> after_capture_started -> after_capture_completed
-> after_hash_recorded -> transaction_committed -> independent_after_verification_completed
-> manifest_anchored -> verification_attestation_anchored
-- first_mutation must follow independent_before_attestation

-- NEW IN 0.9J: capture and verification order
producer: BEGIN REPEATABLE READ; LOCK TABLE ... SHARE ROW EXCLUSIVE
verifier: separate READ ONLY connection; imported or post-lock snapshot
producer: before.ndjson; SHA-256 before mutation
verifier: DB-side derivation and comparison; before attestation must PASS
producer: redact sent AUTH_LIVE; delete non-sent AUTH_LIVE ('pending','failed')
producer: after.ndjson; SHA-256 before COMMIT; in-transaction checks
producer: COMMIT
verifier: post-commit DB correspondence, deletion set, row set; anchor re-read
verifier: disposition with precedence; attestation anchored
no anchor or no verifier -> INCOMPLETE_BLOCKED, never MEETS_CONTRACT

-- ANCHOR OPTIONS (selection NEEDS OWNER DECISION; no key/service invented)
A independently controlled append-only / write-once store
B detached signature over manifest and attestation digests
C trusted timestamp / transparency-log attestation
D hybrid (A with B or C)
```

No statement above is executable, and no object above is created by this document.

---

End of 0.9J.
