# SR-02 Phase 1 — Outbox Classifier and Worker-Gate Correction 0.9G

**Date:** 2026-11-12
**Document class:** Design/documentation correction only; input to independent re-review. No implementation.
**Status:** Documentation only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, deployment, commit, push or merge was performed or changed. No database was contacted. No SQL, Alembic, pytest or any other database-touching command was executed. No container was started. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**. O10 and O12 remain `PENDING` and G2-only.
**Artifact under correction:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md`. 0.9F is **not** edited or rewritten. This document states each correction and anchors it to the exact 0.9F text it supersedes. Where 0.9F and this document differ on the topics in §3, this document governs; 0.9F governs everywhere else.
**Historical verdicts preserved:** 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D remains `DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9E remains `0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9F remains `0.9F DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`. None is rewritten, upgraded or downgraded here.
**Review outcome addressed:** the Phase 0.9G authorization prompt records three findings from the independent review of 0.9F (F1 worker eligibility fail-open; F2 divergent authentication-kind regex; F3 `last_error` excluded from classification and verification). No separate 0.9F review artifact exists in the working tree at correction time. This document does not invent review evidence and does not claim that any reviewer has re-reviewed it.
**Final status:** **`0.9G DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`** (see §15). This is a documentation-review status only. It is not independent approval, not implementation readiness, not a test result, not G2 closure, not Stage 5 authorization and not Phase 1 or production authorization.

## Status vocabulary

| Tag | Meaning in this document |
|---|---|
| **VERIFIED IN SOURCE** | Read directly from the working tree at correction time. |
| **VERIFIED IN 0.9F** (or 0.9C/0.9D/0.9E) | Read directly from the named prior artifact. |
| **VERIFIED IN 0.09** | Read directly from the authoritative owner-decision record `SR02_PHASE0_SLICE_0_09.md`. |
| **PROPOSED** | A design mechanism specified by this correction; not implemented and not approved. |
| **DOCUMENTED** | A rule or acceptance criterion is written here; it is not evidence that a mechanism exists. |
| **DOCUMENTARY CHECK PASSED** | A text-level check of this document or of the preservation of another document passed. It is not a test, not a database check and not an implementation check. |
| **SPECIFIED — NOT EXECUTED** | A test or check is fully specified (principal, state, operation, expected result, evidence) but has not been run. This is the **only** status any test may carry in this document. |
| **BLOCKED** | Cannot be assessed or executed without an owner authorization or external evidence (currently `OD-5`). |
| **NEEDS OWNER DECISION** | A product, governance or operations choice that this document may not make. |
| **NOT VERIFIED** | A fact that could not be established from the inspected tree and documents, and is not covered by a specific authorization blocker. |

No row in this document is marked "passed", "green", "runtime-verified" or "verified at runtime". The words "proof" and "prove" refer to a documented argument or a specified evidence set, never to an executed test.

---

## 0. Executive summary

The independent review of 0.9F identified three remaining defects in the outbox classifier and worker gate. 0.9G corrects them **in text** and preserves every valid 0.9F decision:

| # | Finding | Correction | Sections |
|---|---|---|---|
| **F1** | 0.9F has two incompatible worker eligibility predicates: C-9/G-4.10 use `CLASSIFY <> AUTH_LIVE`, while the conceptual claim uses `CLASSIFY = NOT_AUTH_SENSITIVE`. Inequality admits every `QUARANTINE_*` row, so a quarantined pending row can be claimed and delivered. | One normative rule: a row is eligible **only** when its canonical classification is exactly `NOT_AUTH_SENSITIVE`. `AUTH_LIVE`, `AUTH_REDACTED`, every `QUARANTINE_*`, NULL, unexpected and unevaluable results are ineligible. Classifier failure produces zero eligible rows. No startup flag, GUC, config value, table column, allowlist entry or operator action can widen eligibility. | §4, §8.1–§8.3, §9, §10, §11, §12, Appendix C |
| **F2** | The authentication-kind regex is defined twice and diverges: 0.9F §4.2.2 includes `confirm`; Appendix C's `AUTH_KIND_RE` omits it. The same row can be classified differently depending on which text is implemented. | Exactly one authoritative definition, `AUTH_KIND_RE_V1`, stated once in §5.2 and referenced by identifier everywhere else. Precedence is fixed: status/marker/`sent_at` → redaction → **exact** known non-auth exception (content-checked) → `AUTH_KIND_RE_V1` → token-bearing content → non-auth. `confirm` is included in the regex; `appointment_confirmed` is non-auth only via the exact exception and only when no token content exists; unknown confirmation-related kinds are `AUTH_LIVE`. | §5, §8.4–§8.5, §9, §10, §11, §12, Appendix C |
| **F3** | `last_error` is written from the provider exception (`str(exc)[:1000]`) and can echo payload, but the classifier and raw token scan inspect only `subject` and `body`. A token echoed only in `last_error` escapes classification and post-cleanup verification. | The canonical signature gains `p_last_error`; the same token families apply to `last_error`; lifecycle is defined for every status/kind combination; sent auth rows redact subject/body to the fixed marker and set `last_error` to `NULL`; the independent raw scan covers `subject`, `body` and `last_error`; new proof count `N_TOKEN_SCAN_LAST_ERROR = 0`; worker cannot claim a row with token-bearing `last_error`. | §6, §8.6, §9, §10, §11, §12, Appendix C |

**What did not change.** 0.9F's canonical classifier concept, explicit non-sent deletion, sent-row redaction (never deletion), quarantine, proof-count partition, allowlist, G-4.1–G-4.12, G-J/G-K, DST work, O11 reconciliation, NT-43, and the owner-decision register are preserved. O1–O9, O11, `D-Q2` and `D-Q5` remain authoritative. No OD is renumbered or reused. No new OD is created.

**What this document is not.** It is not implementation, not a cleanup, not a test run and not evidence that any row was deleted, redacted or quarantined. Actual deployed kinds, row counts, `last_error` values, allowlist membership and cleanup execution are `BLOCKED` (`OD-5`). Worker activation remains `BLOCKED`.

### 0.1 Deliverable map

| Required deliverable | Where |
|---|---|
| Inspection report, Git state and discrepancies | §1, §2 |
| Three-finding correction matrix | §3 |
| F1 normative worker eligibility and claim contract | §4 |
| F2 single authoritative authentication-kind regex and precedence | §5 |
| F3 `last_error` classification, lifecycle and verification | §6 |
| Change matrix against 0.9F | §7 |
| Consolidated control, gate and threat updates | §8, §10 |
| Updated test matrix (NT-61–NT-90) | §9 |
| Acceptance criteria | §8.5 |
| Sequencing and activation gates | §10 |
| Verification plan | §11 |
| Residuals, unresolved items and evidence limits | §12 |
| Forward-reference map | §13 |
| Evidence checklist | §14 |
| Consistency results and final status | §15 |
| 0.9F anchors superseded | Appendix A |
| Review questions | Appendix B |
| Outbox skeleton v2 (non-executable) | Appendix C |

---

## 1. Scope, authority and method

### 1.1 Objective

Correct the three remaining 0.9F defects in documentation so that a further independent review can decide whether the outbox classifier and worker gate are now internally consistent and fail closed. "Correct" means: verify the finding against 0.9F and source; state one normative rule; state every affected contract; state what remains open; preserve every prior verdict and owner decision.

### 1.2 Non-negotiable constraints

1. **Documentation only.** No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, deployment or production configuration change.
2. **No execution.** No database connection, migration run, catalog query, test run, credential use, container start or deployment. No commit, tag, push or merge.
3. **No reinterpretation.** O1–O9, O11, `D-Q2` and `D-Q5` are quoted or cited, never widened, narrowed or reassigned. No owner approval is invented.
4. **No silent dismissal.** Every finding gets a normative rule or an explicit `NEEDS OWNER DECISION` / `BLOCKED` / `NOT VERIFIED` record.
5. **No false evidence.** No test is "passed". No catalog fact is asserted. Every database-dependent claim is `BLOCKED` (`OD-5`).
6. **No historical rewrite.** 0.9C, 0.9D, 0.9E and 0.9F are not edited. Superseded statements are re-pointed here and in tracker §31.
7. **One definition.** Where 0.9F had a rule in two places, 0.9G keeps exactly one normative definition and references it everywhere else.
8. **No status inflation.** The final status is a documentation-review status only.

### 1.3 Method

1. Inspect Git branch, HEAD, working-tree status and the security-document set.
2. Read 0.9C, 0.9D, 0.9E, 0.9F, the master tracker, `0_09` and the outbox/worker source files named in §2.
3. Locate each finding's exact text in 0.9F and the exact source behavior.
4. Write one normative rule per finding so it is implementable and testable without changing a recorded decision.
5. Search the security-document set for affected references and build the forward-reference map in §14.
6. Run documentation consistency checks only (§15.1). No test, SQL, database or deployment command is run.

### 1.4 What this document does not do

- It does not edit 0.9C, 0.9D, 0.9E or 0.9F as historical artifacts.
- It does not authorize implementation, `OD-5` baseline capture, a cleanup, a migration, a credential change or a deployment.
- It does not activate the worker or change `process_outbox`.
- It does not close G2 or move any gate.
- It does not claim that any token was removed from any row, backup or WAL archive.

---

## 2. Source and revision basis (inspection report)

### 2.1 Pre-edit Git state

`VERIFIED IN SOURCE` at correction time:

| Item | Observed value |
|---|---|
| Branch | `main` |
| HEAD | `6bb269f89923868b0564595c143c7f6b0c731d8d` (`6bb269f first commit`) |
| Tracked modification | `docs/security/STAGE4_SECURITY_REMEDIATION.md` (`M`) |
| Untracked security documents | `0_08B`, `0_08C`, `0_09`, `0_09A_OWNER_GUIDE`, `0.9B`, `0.9C`, `0.9D`, `0.9E`, `0.9F`, `SR02_PHASE1_PREIMPLEMENTATION_GATE.md` |
| 0.9C | 57,430 bytes; SHA-256 `A472F601AC46D4230EAFFD89EA277E9DD6DEF4B4026A7218FB0A08DF8E1B59F1` |
| 0.9D | 181,465 bytes; SHA-256 `B8D4A3249BB1C1623602C76C718FB0527D2488E54ADCD539875E9E4B68CFB399` |
| 0.9E | 117,333 bytes; SHA-256 `3CC9BF6E64E19C5C4C13436BDD4F7CB3E602B2A0DF9FE12F8B1B2EF5C48B0051` |
| 0.9F | 134,590 bytes, 1,711 lines, 16 sections + 3 appendices |
| 0.9G before this correction | Absent |
| Tracker | 131,288 bytes; latest section §30 (0.9F); §§1–§30 present |
| 0.9F independent-review artifact | Absent |

No discrepancy exists between this state and the state the correction task described before drafting. The discrepancies that matter are internal to 0.9F and are recorded in §2.3.

### 2.2 Artifacts and source read

| Artifact | Role |
|---|---|
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` | Artifact under correction; §§4, 8.4, 9, 10, 11, 12, Appendix C are the supersession targets |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` | Prior correction layer; §7.3–§7.6, §14, §16, §19 |
| `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` | Detailed design; §15.2 claim contract |
| `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` | Original `OD-1`–`OD-9` register and verdict |
| `SR02_PHASE0_SLICE_0_09.md` | Authoritative O1–O12, O11 and its four prerequisites (§5.11, §14.5) |
| `STAGE4_SECURITY_REMEDIATION.md` | Master tracker; §0 and §§24–§30 |
| `backend/app/models/platform.py` | `NotificationOutbox`: `body: Text NOT NULL`, `kind: String(60) NOT NULL` no constraint, `last_error: Text NULL`, `status` enum column, `dedupe_key: String(160) NOT NULL`, `sent_at` nullable |
| `backend/app/models/enums.py` | `OutboxStatus = pending | sent | failed` |
| `backend/app/services/notifications.py` | `enqueue_email`; `process_outbox` selects `status='pending'` with no `kind` filter; `row.last_error = str(exc)[:1000]` on failure; `row.status = failed`; success sets `sent` |
| `backend/app/api/v1/auth.py` | Raw reset/verification token in outbox body; `password_reset`, `email_verification` |
| `backend/app/core/security.py` | `auth_token_dedupe_key` one-way digest contract |
| `backend/pyproject.toml`, `backend/Dockerfile`, `docker-compose.yml` | Python/PostgreSQL image facts (unchanged; not relevant to F1–F3) |

### 2.3 Source facts confirmed

`VERIFIED IN SOURCE`:

- `OutboxStatus` contains exactly `pending`, `sent`, `failed`. It does not contain `sending` or `retrying`.
- `notification_outbox.kind` is `String(60) NOT NULL` with no enum type and no check constraint; any string of up to 60 characters can be stored.
- `notification_outbox.last_error` is `Text NULL`, is written from the provider/transport exception truncated to 1,000 characters, and is retained on failed rows and on rows that later succeed.
- `notification_outbox.body` and `subject` are `NOT NULL`.
- `process_outbox` has no `kind` filter and no classification gate; it sends `subject`/`body` and stores `str(exc)` in `last_error`.
- Known auth kinds: `password_reset`, `email_verification`. Known non-auth kinds: `appointment_confirmed`, `appointment_cancelled`, `appointment_rescheduled`, `payment_receipt`, `appointment_reminder`.
- No invitation, magic-link, one-time-code or OTP kind exists in the inspected application source. Because `kind` is free text, deployed data could still contain one; that is `BLOCKED` (`OD-5`), not assumed.
- `auth_token_dedupe_key` stores a one-way, purpose-bound digest, not the raw token.

### 2.4 Discrepancies and defects found in this inspection

| # | 0.9F location | Observed inconsistency | Finding |
|---|---|---|---|
| **D-G-1** | §8.4 C-9 (control table) and §4.6 G-4.10 | Both say `CLASSIFY(row) <> AUTH_LIVE`. | **F1.** Inequality admits `QUARANTINE_*` rows, which are not `AUTH_LIVE`. |
| **D-G-1b** | §8.4 conceptual claim (line “`= 'NOT_AUTH_SENSITIVE'`”) and §4.7 item 6 | Claim uses exact equality; §4.7 item 6 excludes the marker “even if classification is somehow `NOT_AUTH_SENSITIVE`”. | **F1.** The two workers would implement different eligibility sets. |
| **D-G-1c** | §4.2.1 precedence | `QUARANTINE_INVALID_MARKER` and `QUARANTINE_UNCLASSIFIABLE` can apply to a `pending` row (half marker; non-sent row with `sent_at` set). | **F1.** Such a row is claimable under `<> AUTH_LIVE`. |
| **D-G-2** | §4.2.2 pattern includes `confirm`; Appendix C `AUTH_KIND_RE` omits `confirm` | Two definitions of the same rule. | **F2.** Classification depends on which text is implemented. |
| **D-G-2b** | §4.2.2 prose | It first includes `confirm`, then recommends not treating `appointment_confirmed` as auth-live, but does not state the exact precedence in one place. | **F2.** The exception mechanism is ambiguous. |
| **D-G-3** | §4.4.2 redaction sets `last_error := NULL`; §4.2.1 and §4.5 inspect only `subject`/`body`; Appendix C scan inspects only `subject`/`body` | `last_error` can carry a token echo but is outside every classification and verification predicate. | **F3.** Token can survive in a retained, worker-readable field. |
| **D-G-3b** | §4.2.1 classification marker rules | A sent row with both markers and a token-bearing `last_error` would classify `AUTH_REDACTED`. | **F3.** Redaction is asserted while a token remains. |
| **D-G-4** | §4.5 `N_SENT_AUTH_AFTER` | Defined as “auth-sensitive after cleanup” but required to equal `N_SENT_AUTH_BEFORE` while also being `AUTH_REDACTED` (which is not `AUTH_LIVE`). | Subsidiary ambiguity, clarified in §6.6; no new mechanism. |
| **D-G-5** | Appendix C verification query | It omits `N_SENT_AUTH_*`, `N_NON_AUTH_MUTATED` and the totals defined in §4.5. | Subsidiary completeness defect, corrected in §6.7. |

### 2.5 Finding-to-source mapping

| Finding | Confirmed against |
|---|---|
| F1 | 0.9F §4.2.1, §4.6 G-4.10, §4.7 item 6, §8.4 C-9 and claim snippet; `OutboxStatus` enum; absence of any claim filter in `process_outbox` |
| F2 | 0.9F §4.2.2 vs Appendix C `AUTH_KIND_RE`; source kind values including `appointment_confirmed` |
| F3 | 0.9F §4.4.2, §4.2.1, §4.5, Appendix C; `last_error: Text NULL` and `row.last_error = str(exc)[:1000]` |

### 2.6 Evidence classes

| Class | Scope |
|---|---|
| `VERIFIED IN SOURCE` / prior artifacts | §2.1–§2.5 |
| `SPECIFIED — NOT EXECUTED` | NT-61–NT-90 and every test referenced in §4–§6 |
| `BLOCKED` | Every live catalog/ACL/policy/function-owner assertion; deployed allowlist values and `last_error` contents; backup/PITR window; cleanup execution |
| `NOT VERIFIED` | Actual deployed outbox kinds/counts; actual classifier exception behavior in the target PostgreSQL version; whether any provider error has ever echoed a token |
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

| ID | Finding | 0.9F evidence | Exact correction | Where | Disposition | Remaining limitation |
|---|---|---|---|---|---|---|
| **F1** | Two worker eligibility predicates; `CLASSIFY <> AUTH_LIVE` admits quarantine rows; classifier failure and override paths are unspecified | §8.4 C-9; §4.6 G-4.10; §4.7 item 6; §8.4 claim snippet | One rule: eligible **iff** `status='pending'` **and** due **and** allowlisted **and** classification `IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'` **and** no marker/`last_error` inconsistency. All other values, including NULL and every `QUARANTINE_*`, are ineligible. Classifier exception yields zero rows. No override of any kind. New gates G-4.13–G-4.16. | §4, §7, §8.1–§8.5, §9 NT-61–NT-70, §10, Appendix C | **CORRECTED — EVIDENCE REMAINS BLOCKED** | Deployed allowlist values and live row states are `BLOCKED` (`OD-5`). The Python worker is unchanged and still has no filter. |
| **F2** | `AUTH_KIND_RE` defined twice, with and without `confirm`; precedence between exact exception, kind regex and token content not stated in one place | §4.2.2 pattern vs Appendix C `AUTH_KIND_RE`; §4.2.2 prose | One authoritative `AUTH_KIND_RE_V1` in §5.2 including `confirm`, referenced by identifier everywhere. Exact precedence: status/marker/`sent_at` → redaction → **exact** known non-auth exception + no token content → `AUTH_KIND_RE_V1` → token content → non-auth. `appointment_confirmed` is non-auth only via the exact exception; `confirm_account` is `AUTH_LIVE`. | §5, §7, §8.4–§8.5, §9 NT-71–NT-78, §10, Appendix C | **CORRECTED** | No production regex is deployed; no drift check exists yet. One definition now exists on paper only. |
| **F3** | `last_error` excluded from classifier and raw scan; sent redaction asserts safety while a token can remain in `last_error` | §4.4.2; §4.2.1; §4.5 `N_TOKEN_SCAN`; Appendix C scan and signature | Signature gains `p_last_error`; token families apply to `subject`/`body`/`last_error`; lifecycle defined for every status/kind combination; sent auth rows set `last_error := NULL`; raw scan covers three fields; `N_TOKEN_SCAN_LAST_ERROR = 0`; worker refuses a row whose `last_error` is token-bearing or marked. | §6, §7, §8.4–§8.6, §9 NT-79–NT-90, §10, Appendix C | **CORRECTED — EVIDENCE REMAINS BLOCKED** | Actual `last_error` contents are `BLOCKED` (`OD-5`); provider truncation at 1,000 characters can split a token; pattern detection is not proof of absence. |

### 3.3 What 0.9F got right and 0.9G preserves

- One canonical classifier concept and one inventory view.
- Explicit non-sent deletion by status; `sent` rows never deleted.
- Fixed redaction marker for `subject` and `body`; audit metadata preserved.
- Quarantine for unknown status/marker/`sent_at` anomalies.
- Proof-count partition with a raw independent scan.
- Pinned kind allowlist and default deny.
- G-4.1–G-4.12, G-J, G-K; NT-43–NT-60; O11 four prerequisites; G2 `PARTIAL`.
- No new owner decision, no OD renumbering.

### 3.4 What 0.9G does not attempt

- It does not choose whether `last_error` should be retained at all (`OD-4`, notification failure semantics). It only defines classification/redaction/verification for whatever is retained.
- It does not implement the classifier, claim function, allowlist, migration or worker change.
- It does not assert that any deployed `last_error` contains or does not contain a token.

---

## 4. F1 — one normative worker eligibility rule

### 4.1 What 0.9F said, and why it is fail-open

`VERIFIED IN 0.9F`:

- §8.4 C-9: “Allowlist + `CLASSIFY<>AUTH_LIVE` + no marker”.
- §4.6 G-4.10: “Worker claim double-filters `kind` allowlist **and** `CLASSIFY(row) <> AUTH_LIVE` **and** no redaction marker”.
- §8.4 conceptual claim: `CLASSIFY(...) = 'NOT_AUTH_SENSITIVE'`.
- §4.7 item 6: “The worker excludes any row whose `subject` or `body` is the redaction marker, even if its kind is allowlisted and its classification is somehow `NOT_AUTH_SENSITIVE`.”

The inequality is not equivalent to equality. The classifier returns five negative outcomes plus `NOT_AUTH_SENSITIVE` and `AUTH_REDACTED`. A `pending` row can be:

| Row state | Classification | Passes `<> AUTH_LIVE`? | Safe? |
|---|---|---|---|
| `pending`, auth kind | `AUTH_LIVE` | No | ineligible either way |
| `pending`, both markers, `last_error` token-bearing | `AUTH_REDACTED` (0.9F) / `AUTH_LIVE` (0.9G, §6) | Yes under 0.9F | **No** — marker exclusion saves 0.9F here only if both fields are marked |
| `pending`, one field marked | `QUARANTINE_INVALID_MARKER` | **Yes** | **No** — the other field may hold a live token |
| `pending`, `sent_at IS NOT NULL` | `QUARANTINE_UNCLASSIFIABLE` | **Yes** | **No** — may have been delivered; body may be live |
| unknown status | `QUARANTINE_UNKNOWN_STATUS` | **Yes** | **No**, but status filter usually excludes it; a future status could pass |

So the fail-open is real for `QUARANTINE_INVALID_MARKER` and `QUARANTINE_UNCLASSIFIABLE` on a row whose `status` is still `pending`. An allowlisted kind would then be delivered.

### 4.2 Normative rule (single source of truth)

Define the canonical classification function as `CLASSIFY_V2(row)` per §6 with signature `(p_status, p_kind, p_subject, p_body, p_last_error, p_sent_at)`.

```text
worker_eligible(row) :=
      row.status = 'pending'
  AND row.scheduled_at <= now()
  AND row.kind = ANY (ALLOWLIST_V1)              -- exact match, frozen constant
  AND CLASSIFY_V2(row) IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'
  AND row.subject    IS DISTINCT FROM '[redacted:auth-secret]'
  AND row.body       IS DISTINCT FROM '[redacted:auth-secret]'
  AND row.last_error IS DISTINCT FROM '[redacted:auth-secret]'
```

**Eligibility is exactly `NOT_AUTH_SENSITIVE`. Nothing else is eligible.**

| Classification | Eligible | Reason |
|---|---|---|
| `NOT_AUTH_SENSITIVE` | **Yes** | Only safe outcome |
| `AUTH_LIVE` | No | Contains or may contain a live secret |
| `AUTH_REDACTED` | No | Redacted rows are sent audit rows, never deliverable |
| `QUARANTINE_UNKNOWN_STATUS` | No | Lifecycle unknown |
| `QUARANTINE_INVALID_MARKER` | No | Marker state inconsistent; unmarked field may be live |
| `QUARANTINE_UNCLASSIFIABLE` | No | Cannot prove safety |
| Any future `QUARANTINE_*` | No | Default deny applies to every negative outcome not named `NOT_AUTH_SENSITIVE` |
| `NULL` | No | `IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'` is false for NULL |
| Empty string / unexpected text | No | Not equal to the one eligible literal |
| Classifier raised an error | No | Statement returns zero rows; worker must not retry into delivery |

`IS NOT DISTINCT FROM` is used deliberately: `=` with a NULL classifier result yields NULL, which a `WHERE` clause treats as false (also fail-closed), but the explicit form makes the NULL case auditable and testable.

### 4.3 Failure and override rules

1. **Classifier exception inside the function.** `CLASSIFY_V2` must catch evaluation errors and return `QUARANTINE_UNCLASSIFIABLE`. It must never return `NOT_AUTH_SENSITIVE` on an error path. If the language/version cannot guarantee that (e.g., an error that aborts the transaction), the statement aborts and returns zero rows.
2. **Error escaping the function.** Any error that escapes the function aborts the claim statement. Zero rows are returned. The worker treats it as a fatal tick, records only a static reason code, and does not fall back to a Python-side `kind` filter, a status-only query or a previous claimed batch.
3. **No override.** No function parameter other than `p_limit`, no GUC, environment variable, config file, feature flag, startup flag, CLI flag, deployment label, admin endpoint, table column or allowlist entry may change the eligible classification. There is no “force”, “dry-run deliver”, “debug”, “skip classification” or “legacy mode”.
4. **Limit guard.** `p_limit` must be a positive integer with a hard upper bound. `NULL`, `0`, negative or above-bound values return zero rows (or raise and return zero); `LIMIT NULL` must never select the whole table.
5. **Allowlist cannot override classification.** Membership is necessary, never sufficient. An allowlisted kind with `AUTH_LIVE`, `QUARANTINE_*`, NULL or unexpected classification is ineligible.
6. **Re-check after lock.** `FOR UPDATE SKIP LOCKED` may select a row, then the row changes under a concurrent transaction. The claim must re-evaluate `CLASSIFY_V2` on the locked row version (or rely on the row lock plus statement snapshot) and return zero rows for any row that no longer satisfies all six conditions. The implementation must state which mechanism it uses; neither is waived.
7. **Claim/complete pair.** `worker_complete_outbox` may set only `sent`/`failed`, `sent_at`, `attempts` and a static reason code. It may not set `status='sent'` on a row that was not delivered, and it may not clear a classification problem.

### 4.4 Inventory/claim consistency

- Inventory is authoritative: the claim set must be a **subset** of rows the inventory view classifies `NOT_AUTH_SENSITIVE` and whose `kind` is allowlisted and due.
- Claim-selected ∪ inventory-`NOT_AUTH_SENSITIVE` may differ only by the allowlist and schedule filters; a claim-selected row with any other classification is a parity defect.
- NT-52 is updated (in 0.9G §9 as NT-68) to compare the five consumers on one fixture, including the exact claim predicate.
- A row selected by inventory as `QUARANTINE_*` must never appear in a claim result.

### 4.5 Activation gates (added to 0.9F G-4.1–G-4.12)

| Gate | Requirement | Evidence | Status |
|---|---|---|---|
| G-4.13 | Claim predicate uses exactly `IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'` for every negative outcome, including NULL and future `QUARANTINE_*` | Function body review + NT-61–NT-69 | `SPECIFIED — NOT EXECUTED` |
| G-4.14 | No override path exists (no parameter, GUC, flag, column or admin bypass) | Function signature, search of worker/config for bypass terms, NT-70 | `SPECIFIED — NOT EXECUTED` |
| G-4.15 | `p_limit` guard rejects NULL/0/negative/above-bound without scanning the table | Function body + NT-70 variant | `SPECIFIED — NOT EXECUTED` |
| G-4.16 | A classifier error or escaping exception yields zero claims and a fatal tick, not delivery | Fault-injection specification NT-67; implementation transcript later | `SPECIFIED — NOT EXECUTED` |

G-4.13–G-4.16 are additive. `G-K` (before `G-F`/worker activation) and `G-F` are not satisfied by this document. Worker remains `BLOCKED`.

### 4.6 F1 tests

NT-61–NT-70 in §9, all `SPECIFIED — NOT EXECUTED`. They cover every quarantine class, `AUTH_LIVE`, `AUTH_REDACTED`, NULL, unexpected text, classifier exception, exact-eligibility-only and allowlist-override.

---

## 5. F2 — one authoritative authentication-kind regex

### 5.1 What 0.9F said, and why it is ambiguous

`VERIFIED IN 0.9F`:

- §4.2.2 includes `confirm` in the auth-like kind pattern and then says: “`confirm` is included because a confirmation link can carry a token. A benign `appointment_confirmed` kind contains `confirm`; that is a deliberate false positive at the kind layer … The recommendation is: **do not** classify `appointment_confirmed` as auth-live solely because of `confirm` … This exception must be an allowlist of exact known non-auth kinds, not a substring rule.”
- Appendix C defines `AUTH_KIND_RE := '(reset|verif|invit|magic|otp|one[-_]?time|token|auth|password|login|sign[-_]?in|credential|mfa|2fa)'` — **without `confirm`**.
- §4.2.1 places the known non-auth exemption after the marker/redaction rules but before the auth-kind regex, and requires no token content.

Two implementations of the same design would therefore classify an unknown `confirm_account` differently: `AUTH_LIVE` under §4.2.2, `NOT_AUTH_SENSITIVE` under Appendix C. The precedence between the exact exception, the kind regex and token content is also split across prose and pseudocode.

### 5.2 The one authoritative definition

There is exactly one normative authentication-kind regex in the SR-02 design set:

```text
AUTH_KIND_RE_V1 :=
  (reset|verif|invit|magic|otp|one[-_]?time|token|auth|password|login|sign[-_]?in|credential|mfa|2fa|confirm)
```

Normative properties:

1. It is applied to `lower(kind)` with a case-insensitive match; the stored value is never modified.
2. It is a **substring** match (PostgreSQL `~`), not a full-string match. A kind containing any family is auth-like.
3. It contains `confirm` exactly once. There is no second variant with `confirm` removed.
4. It is the only place in the design set where the family list is written. Every other section, table, test and the Appendix C skeleton refers to the identifier `AUTH_KIND_RE_V1` and must not reproduce a different string.
5. A migration-time assertion (future authorized change) stores the SHA-256 of the exact literal and aborts if the deployed function body contains a different literal. Drift is a deployment failure, not a review note.
6. Changing the regex requires a new authorized correction and a rerun of NT-71–NT-78. An emergency hotfix that edits only one copy is a defect.

The literal above uses ASCII alternation and no whitespace. The line breaks in this Markdown are layout only; the executable literal is the single line.

### 5.3 `confirm` — resolved rule

| Kind | Classification | Why |
|---|---|---|
| `appointment_confirmed` (known non-auth) + benign content | `NOT_AUTH_SENSITIVE` | Exact exception in `KNOWN_NON_AUTH_KINDS_V1`, evaluated before the regex, and no token content in any field |
| `appointment_confirmed` + token-bearing `subject`, `body` or `last_error` | `AUTH_LIVE` | Exception requires token-free content; it fails, the regex matches `confirm`, and token detection also matches |
| `confirm_account` (unknown) | `AUTH_LIVE` | Not an exact known non-auth kind; matches `confirm` |
| `account_confirmation` (unknown) | `AUTH_LIVE` | Same |
| `email_confirm` (unknown) | `AUTH_LIVE` | Same |
| `appointment_confirmations` (unknown, plural) | `AUTH_LIVE` | Not an exact match for any exception; conservative |
| `appointment_reminder` + benign content | `NOT_AUTH_SENSITIVE` | Exact exception; does not match the regex |
| `payment_receipt` + benign content | `NOT_AUTH_SENSITIVE` | Exact exception |

The exception list is exact equality against `lower(kind)`:

```text
KNOWN_NON_AUTH_KINDS_V1 := {
  'appointment_confirmed',
  'appointment_cancelled',
  'appointment_rescheduled',
  'payment_receipt',
  'appointment_reminder'
}
```

**Hard rules:**

- No prefix, suffix, substring, wildcard or regex exception is permitted.
- `confirm` is **not** removed from the regex to avoid the `appointment_confirmed` false positive. The exact exception is the only mechanism.
- A known non-auth kind with token content is auth-sensitive. The exception never overrides content.
- An unknown kind is never assumed benign; it is auth-sensitive if it matches `AUTH_KIND_RE_V1` or if any content field is token-bearing, and otherwise it is `NOT_AUTH_SENSITIVE` only by the final default.

### 5.4 Normative precedence (single statement)

Apply in order; first match wins. This order is authoritative and supersedes 0.9F §4.2.1 and Appendix C wherever they differ.

| Step | Condition | Result |
|---|---|---|
| 1 | `status` not in `KNOWN_STATUSES_V1` | `QUARANTINE_UNKNOWN_STATUS` |
| 2 | `last_error` equals the redaction marker | `QUARANTINE_INVALID_MARKER` |
| 3 | Exactly one of `subject`, `body` equals the marker | `QUARANTINE_INVALID_MARKER` |
| 4 | A marker appears in `subject`/`body` on a non-sent row | `QUARANTINE_INVALID_MARKER` |
| 5 | `status='sent'` and `sent_at IS NULL` | `QUARANTINE_UNCLASSIFIABLE` |
| 6 | Non-sent and `sent_at IS NOT NULL` | `QUARANTINE_UNCLASSIFIABLE` |
| 7 | `status='sent'`, both markers, and no token content in `last_error` | `AUTH_REDACTED` |
| 8 | `status='sent'`, both markers, and token content in `last_error` | `AUTH_LIVE` (re-redact; §6.6) |
| 9 | `lower(kind)` ∈ `KNOWN_NON_AUTH_KINDS_V1` **and** no token content in `subject`, `body` or `last_error` | `NOT_AUTH_SENSITIVE` |
| 10 | `lower(kind) ~ AUTH_KIND_RE_V1` | `AUTH_LIVE` |
| 11 | Token content in `subject`, `body` or `last_error` | `AUTH_LIVE` |
| 12 | Otherwise | `NOT_AUTH_SENSITIVE` |
| — | Function/expression error at any step | `QUARANTINE_UNCLASSIFIABLE`; never `NOT_AUTH_SENSITIVE` |

Precedence invariants:

- Steps 1–8 are status/marker/audit-integrity rules; they run before kind/content rules.
- Step 9 is the **only** exception path and is content-checked.
- Step 10 establishes that unknown authentication-like kinds are auth-sensitive even with a clean body.
- Step 11 catches token content under any kind, including known non-auth kinds and unknown benign-looking kinds.
- Step 12 is the default; it is reachable only when every earlier step was evaluated and none matched.

### 5.5 Single-definition enforcement

1. §5.2 is the normative location. 0.9G's other sections reference `AUTH_KIND_RE_V1` by identifier.
2. Appendix C references the identifier and contains no regex literal.
3. NT-78 is a documentation check: search the design set for regex-like kind families and confirm exactly one normative definition; any second literal is a defect.
4. The deployed function (future) uses a pinned literal; the migration assertion compares its digest with the manifest.
5. The classifier's kind branch is `lower(kind) ~ AUTH_KIND_RE_V1` only. No `ILIKE '%reset%'`, no per-call kind list, no Python-side duplicate.
6. `KNOWN_NON_AUTH_KINDS_V1` is likewise defined once in §5.3 and referenced elsewhere.

### 5.6 F2 tests

NT-71–NT-78 in §9, all `SPECIFIED — NOT EXECUTED`.

---

## 6. F3 — `last_error` in classification, lifecycle and verification

### 6.1 What 0.9F said, and why it is incomplete

`VERIFIED IN 0.9F`:

- §4.4.2 acknowledges provider errors can echo payload and sets `last_error := NULL` when redacting a sent row.
- §4.2.1 classification inspects `status`, `kind`, `subject`, `body`, `sent_at` only.
- §4.5 `N_TOKEN_SCAN` inspects `subject`/`body` only.
- Appendix C's `classify_outbox_row` signature and scan likewise omit `last_error`.

`VERIFIED IN SOURCE`: `last_error` is `Text NULL`, written as `str(exc)[:1000]`, retained on `failed` rows and on rows that later succeed. So a provider that echoes the reset URL or token in its exception can place a secret in a field the classifier and verification never read. A sent row that is “redacted” can still carry the token in `last_error`, and `N_TOKEN_SCAN` would still report zero.

### 6.2 Canonical token-bearing content definition

There is exactly one normative token-content regex, `TOKEN_CONTENT_RE_V1`, applied identically to `subject`, `body` and `last_error`:

```text
TOKEN_CONTENT_RE_V1 :=
  (?i)(
      [?&#](token|secret|code|key|sig|signature|otp|auth|password|credential|session|jwt|access[_-]?token|refresh[_-]?token|id[_-]?token|magic|invite|invitation|reset|verify|verification|one[_-]?time|mfa|2fa)=
    | /(reset-password|reset|verify-email|verify|verification|invite|invitation|magic|auth|login|signin|sign-in|otp|mfa|confirm)([/?#]|$)
    | bearer[[:space:]]+[A-Za-z0-9._~+/=-]{16,}
    | eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}
    | (token|secret|otp|code|password|credential)[[:space:]]*[:=][[:space:]]*[A-Za-z0-9._~+/=-]{16,}
  )
```

Requirements:

1. The same regex is applied to all three content fields. There is no `subject`-only or `body`-only variant.
2. It covers query parameters, fragments, encoded parameter names, bearer tokens, JWT shapes, reset/verification/invitation/magic-link paths, OTP/credential assignments and free-form provider text containing any of them.
3. `last_error` is untrusted external text. It is scanned exactly like `body`.
4. The fixed marker `[redacted:auth-secret]` must not match `TOKEN_CONTENT_RE_V1`; NT-88 asserts this. If a future marker change causes a self-match, the change is rejected.
5. The regex is a **minimum** detection set, not a proof of exhaustiveness. Rotation (`OD-13`) remains the only true mitigation for a token that was ever written.

### 6.3 Canonical classifier signature

```text
app_private.classify_outbox_row(
    p_status      text,
    p_kind        text,
    p_subject     text,
    p_body        text,
    p_last_error  text,
    p_sent_at     timestamptz
) RETURNS text
```

Rules:

- Exactly six inputs. No optional/default parameter may omit a content field.
- Every call site passes all six. A five-argument call is a defect and must fail to resolve rather than silently ignore `last_error`.
- The function is `STABLE`, uses a pinned `search_path`, and is owned by the definer role per 0.9D/0.9F.
- It returns exactly one of `NOT_AUTH_SENSITIVE`, `AUTH_LIVE`, `AUTH_REDACTED`, `QUARANTINE_UNKNOWN_STATUS`, `QUARANTINE_INVALID_MARKER`, `QUARANTINE_UNCLASSIFIABLE`. It never returns NULL and never raises on evaluable input; an internal error path returns `QUARANTINE_UNCLASSIFIABLE`.
- All five consumers (inventory view, delete, redact, verify, worker claim) call this one function. No inline predicate.

### 6.4 `last_error` detection cases

| Case | Classification | Lifecycle |
|---|---|---|
| Token only in `last_error`, `pending` | `AUTH_LIVE` | Delete the row (non-sent policy) |
| Token only in `last_error`, `failed` | `AUTH_LIVE` | Delete the row |
| Token only in `last_error`, `sending`/`retrying` (future schema) | `AUTH_LIVE` | Delete after quiesce if the status exists; otherwise quarantine |
| Token only in `last_error`, `sent` | `AUTH_LIVE` | Never delete; redact `subject`/`body` to marker and set `last_error := NULL` |
| Token only in `last_error`, known non-auth kind, `pending` | `AUTH_LIVE` | Delete (conservative; the kind exemption does not override content) |
| Token only in `last_error`, known non-auth kind, `sent` | `AUTH_LIVE` | Never delete; redact all three fields; preserve audit |
| Token only in `last_error`, unknown kind, any status | `AUTH_LIVE` | Per status |
| Benign provider text in `last_error`, non-auth kind, `pending` | `NOT_AUTH_SENSITIVE` | Untouched; claimable if allowlisted |
| Benign provider text in `last_error`, sent redacted row | `AUTH_REDACTED` | Untouched; not claimable |
| Unknown status with token in `last_error` | `QUARANTINE_UNKNOWN_STATUS` | No automatic mutation; worker blocked |
| Invalid marker state with token in `last_error` | `QUARANTINE_INVALID_MARKER` | No automatic mutation; worker blocked |

### 6.5 Lifecycle (normative)

**Non-sent (`pending`, and `sending`/`retrying` only if a future schema adds them) and `AUTH_LIVE`:**

- Delete the row under the quiesce gate, the owner authorization and the backup marker per 0.9F §4.4.1.
- The token in `last_error` is deleted with the row.
- No tombstone retains `last_error`, `subject`, `body` or `recipient_email`.

**`sent` and `AUTH_LIVE`:**

- `subject := '[redacted:auth-secret]'`
- `body := '[redacted:auth-secret]'`
- `last_error := NULL`
- Preserve `id`, `clinic_id`, `kind`, `recipient_email`, `dedupe_key`, `attempts`, `sent_at`, `scheduled_at`, row timestamps and `status='sent'`.
- Do not delete the row for containing a token.
- After the update, `CLASSIFY_V2` must return `AUTH_REDACTED`.

**Unknown status, invalid marker or unclassifiable:**

- Do not delete, redact or deliver automatically.
- Report id, status, kind, `sent_at` presence and the classification reason only; never the content.
- Worker stays disabled until manual resolution under an approved rule.

**Non-auth notification with token-bearing `last_error`:**

- Not safe. It is `AUTH_LIVE` regardless of kind.
- Non-sent: deleted.
- Sent: subject/body redacted and `last_error := NULL`; audit metadata preserved.
- It can never be claimed.

**`last_error` representation:**

- Approved redaction representation is **`NULL`**. The redaction marker is **not** an approved representation for `last_error`.
- A row whose `last_error` equals the marker is `QUARANTINE_INVALID_MARKER` (step 2 of §5.4).
- A benign `last_error` may be retained on a `NOT_AUTH_SENSITIVE` row; it is not scrubbed merely because it exists.
- Whether provider error text should be retained at all is `OD-4` (notification failure semantics); 0.9G does not decide retention, only classification, redaction and verification.

### 6.6 `AUTH_REDACTED` and re-redaction

- Valid redaction requires `status='sent'`, **both** `subject` and `body` equal to the marker, and **no token-bearing content in `last_error`**.
- If a sent marker row has token-bearing `last_error`, it is `AUTH_LIVE` (step 8) and the redaction statement updates it again: markers stay, `last_error := NULL`. The second run then classifies `AUTH_REDACTED`.
- This is how a row redacted by an older incomplete procedure (markers without last_error clearing) becomes safe without deleting the audit row.
- `N_SENT_AUTH_BEFORE` is defined as sent rows classified `AUTH_LIVE` before cleanup; `N_SENT_AUTH_AFTER` as sent rows classified `AUTH_REDACTED` after cleanup. The previously ambiguous phrase “auth-sensitive after cleanup” is replaced by this explicit definition. `AUTH_REDACTED` is not `AUTH_LIVE`; the equality therefore holds by definition, not by reclassification.

### 6.7 Verification and proof counts

The independent raw scan covers every retained worker-readable content field:

```text
N_TOKEN_SCAN := count(*) FROM public.notification_outbox o
  WHERE o.subject    ~ TOKEN_CONTENT_RE_V1
     OR o.body       ~ TOKEN_CONTENT_RE_V1
     OR o.last_error ~ TOKEN_CONTENT_RE_V1;      -- NULL yields no match

N_TOKEN_SCAN_LAST_ERROR := count(*) FROM public.notification_outbox o
  WHERE o.last_error ~ TOKEN_CONTENT_RE_V1;

N_LAST_ERROR_TOKEN_BEFORE := count(*) before cleanup
  WHERE o.last_error ~ TOKEN_CONTENT_RE_V1;
```

No row is excluded from the scan, including fully redacted rows. The marker must not self-match (NT-88). A clean `subject` and `body` is not sufficient evidence.

Required post-cleanup counts:

| Count | Requirement |
|---|---|
| `N_REMAIN_LIVE` | 0 |
| `N_REMAIN_REDACTED` | `N0_REDACTED + N_REDACTED` |
| `N_REMAIN_QUARANTINE` | 0 for activation; otherwise blocking |
| `N_UNCLASSIFIABLE` | 0 |
| `N_TOKEN_SCAN` | 0 |
| `N_TOKEN_SCAN_LAST_ERROR` | 0 |
| `N_NON_AUTH_MUTATED` | 0 |
| `N_SENT_AUTH_AFTER` | `= N_SENT_AUTH_BEFORE` |
| `N_TOTAL_AFTER` | `= N_TOTAL_BEFORE − N_DELETED` |

Partition identities:

```text
N0_LIVE = N_DELETED + N_REDACTED + N_REMAIN_LIVE
N_REMAIN_LIVE = 0
N_REMAIN_QUARANTINE = N0_QUARANTINE
N_SENT_AUTH_AFTER = N_SENT_AUTH_BEFORE
N_REMAIN_REDACTED = N0_REDACTED + N_REDACTED
N_TOKEN_SCAN = 0
N_TOKEN_SCAN_LAST_ERROR = 0
N_NON_AUTH_MUTATED = 0
```

`N_NON_AUTH_MUTATED` is defined as rows classified `NOT_AUTH_SENSITIVE` before cleanup whose `subject`, `body`, `last_error`, `status` or `sent_at` changed. It must be 0.

### 6.8 F3 tests

NT-79–NT-90 in §9, all `SPECIFIED — NOT EXECUTED`.

### 6.9 Residuals specific to `last_error`

| Residual | Honest statement |
|---|---|
| Truncation | `last_error` is truncated to 1,000 characters by the current code. A token split by truncation may no longer match a shape regex while a partial secret remains. Rotation (`OD-13`) is the true mitigation; the scan is not a proof of absence. |
| Provider text is unbounded in form | External services can echo payloads in arbitrary encodings. The regex is a minimum set; a novel encoding can evade it. Conservative classification plus rotation is the control, not completeness. |
| False positives | Benign text containing “token”, a reset-looking path or a JWT-like string may be classified `AUTH_LIVE` and deleted (non-sent) or redacted (sent). That is accepted conservatism; NT-90 asserts genuinely unrelated text is untouched. |
| Retention policy | Whether `last_error` should exist at all is `OD-4`; this document only secures it while it exists. |
| No execution | No row has been scanned; `N_LAST_ERROR_TOKEN_BEFORE` is unmeasured (`BLOCKED`, `OD-5`). |

---

## 7. Change matrix against 0.9F

0.9F is not edited. Every row below is a factual statement about what 0.9G supersedes.

| # | 0.9F location | 0.9F text (short) | 0.9G rule | 0.9G section |
|---|---|---|---|---|
| C-1 | §4.2.1 classifier inputs | `status, kind, subject, body, sent_at` | Adds `p_last_error`; six inputs, no optional field | §6.3 |
| C-2 | §4.2.1 steps 1–8 | Precedence without `last_error`; marker rules only on subject/body | Twelve-step precedence including `last_error` marker, token-in-`last_error` redaction/re-redaction and exact exception ordering | §5.4, §6.4 |
| C-3 | §4.2.2 `AUTH_KIND_RE` | Includes `confirm`; prose recommends exception | One literal `AUTH_KIND_RE_V1` including `confirm`, exact exception before regex, content-checked | §5.2–§5.5 |
| C-4 | §4.2.3 token families | `subject`/`body` only; described as minimum | Same families formalized as `TOKEN_CONTENT_RE_V1` and applied to `subject`, `body`, `last_error` | §6.2 |
| C-5 | §4.3 lifecycle | Mentions `last_error` only as set to NULL | Full status/kind/`last_error` lifecycle table | §6.4–§6.5 |
| C-6 | §4.4.2 sent redaction | `last_error := NULL`; no re-redaction rule | Valid redaction requires no token in `last_error`; marker row with token `last_error` is `AUTH_LIVE` and re-redacted | §6.5–§6.6 |
| C-7 | §4.5 counts | `N_TOKEN_SCAN` on subject/body; ambiguous `N_SENT_AUTH_AFTER` | `N_TOKEN_SCAN` and `N_TOKEN_SCAN_LAST_ERROR` over three fields; `N_SENT_AUTH_BEFORE/AFTER` defined by classification | §6.6–§6.7 |
| C-8 | §4.6 G-4.10 | `CLASSIFY(row) <> AUTH_LIVE` | `IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'`; every negative outcome ineligible | §4.2 |
| C-9 | §4.7 item 1 | “`app_private.classify_outbox_row(...)` is the single definition” | Same, with six-argument signature and canonical literals | §6.3 |
| C-10 | §4.7 item 6 | Marker exclusion “even if … `NOT_AUTH_SENSITIVE`” | Marker exclusions retained as defense-in-depth; exact equality is the gate | §4.2 |
| C-11 | §8.4 C-2 | One classifier + view | One classifier `CLASSIFY_V2` + view; five consumers | §8.1 |
| C-12 | §8.4 C-6 | Quarantine definition | Quarantine includes token-bearing `last_error` states and marker-in-`last_error` | §8.1, §6.5 |
| C-13 | §8.4 C-9 | `CLASSIFY<>AUTH_LIVE` | Exact `NOT_AUTH_SENSITIVE`; no override; limit guard | §8.2 |
| C-14 | §8.4 claim snippet | `= 'NOT_AUTH_SENSITIVE'` + marker filters on subject/body | Exact predicate + `last_error` marker filter + limit guard + re-check | §8.2 |
| C-15 | §8.4 allowlist note | Pinned constant; exact values `BLOCKED` | Unchanged; membership necessary, never sufficient | §8.2 |
| C-16 | §9 NT-52 | Five-consumer parity; marker rows excluded | Extended: claim selected set must be subset of `NOT_AUTH_SENSITIVE`; no quarantine member | §9 NT-68 |
| C-17 | §9 NT-53 | Worker disabled when any sensitive row remains | Extended: also when any token-bearing `last_error` remains | §9 NT-67, NT-89 |
| C-18 | §10 T-30/T-31 | Misclassification; sent-row deletion | Adds T-35 (inequality/quarantine delivery), T-36 (divergent regex), T-37 (token only in `last_error`) | §10 |
| C-19 | §11 AC-OB-1…8 | Outbox acceptance | Adds AC-OB-9…AC-OB-23 | §11 |
| C-20 | §12.2 recipe | Steps 3–8 without `last_error` | Recipe captures `N_LAST_ERROR_TOKEN_BEFORE`, re-redacts marker rows with token `last_error`, scans three fields | §11.1 |
| C-21 | Appendix C | Five-arg classifier, subject/body scan, `AUTH_KIND_RE` literal | Six-arg `CLASSIFY_V2`; identifier references only; three-field scan; exact claim predicate | Appendix C |
| C-22 | §14 forward map | 0.9F map | §14 adds the 0.9F rows superseded by 0.9G; historical rows preserved | §14 |

---

## 8. Consolidated contracts

### 8.1 Controls (0.9F C-1…C-15 preserved; C-2, C-6, C-9, C-10, C-13 updated; C-16…C-21 added)

| Control | Mechanism | Evidence | Status |
|---|---|---|---|
| C-1 | No new secret in outbox; auth mail synchronous | Code review + NT-33 | `PROPOSED` |
| C-2 | One `CLASSIFY_V2(p_status,p_kind,p_subject,p_body,p_last_error,p_sent_at)` + one view | Function/view body; NT-68 | `PROPOSED` |
| C-3 | Read-only inventory by classification/status/kind | Signed report | `BLOCKED` (`OD-5`) |
| C-4 | Explicit non-sent deletion | `N_DELETED`; NT-46, NT-79/81/82 | `BLOCKED` |
| C-5 | Sent redaction to fixed marker + `last_error := NULL` | `N_REDACTED`; NT-45, NT-80, NT-87 | `BLOCKED` |
| C-6 | Quarantine unknown status/kind/marker/inconsistent/`last_error` marker | `N_REMAIN_QUARANTINE`; NT-51, NT-62/63 | `BLOCKED` |
| C-7 | Proof counts + three-field raw scan | `N_TOKEN_SCAN=N_TOKEN_SCAN_LAST_ERROR=0` | `BLOCKED` |
| C-8 | Pinned exact allowlist; default deny | Function body; NT-30/32 | `PROPOSED` |
| C-9 | **Exact** `NOT_AUTH_SENSITIVE` eligibility; no marker; no override | Function body; NT-61–NT-70 | `SPECIFIED — NOT EXECUTED` |
| C-10 | Migration aborts if allowlist ∩ denylist ≠ ∅ | Migration output | `PROPOSED` |
| C-11 | Separate worker role/DSN | `OD-17`; W-01/W-02 | `NEEDS OWNER DECISION` |
| C-12 | Static reason codes only | NT-33 | `PROPOSED` |
| C-13 | Activation gate G-4.1–G-4.16 + G-K | Gate checklist | `BLOCKED` |
| C-14 | `OD-13` rotation | Token count; cutover record | `BLOCKED` |
| C-15 | Non-auth retry/dead-letter | `OD-17` | `NEEDS OWNER DECISION` |
| **C-16** | Classifier failure returns `QUARANTINE_UNCLASSIFIABLE`; escaping error yields zero claims | NT-67 | `SPECIFIED — NOT EXECUTED` |
| **C-17** | No override parameter/GUC/flag/column/admin path | NT-70 | `SPECIFIED — NOT EXECUTED` |
| **C-18** | `p_limit` positive and capped; no `LIMIT NULL` | NT-70 variant | `SPECIFIED — NOT EXECUTED` |
| **C-19** | `last_error` included in classification, redaction and scan | NT-79–NT-90 | `SPECIFIED — NOT EXECUTED` |
| **C-20** | One `AUTH_KIND_RE_V1` literal; digest assertion | NT-78; migration output | `PROPOSED` |
| **C-21** | Claim re-checks classification on the locked row version | NT-68 + implementation note | `SPECIFIED — NOT EXECUTED` |

### 8.2 Claim contract (normative, non-executable)

```text
app.worker_claim_outbox(p_limit integer)
  RETURNS TABLE(id uuid, clinic_id uuid, recipient_email text,
                subject text, body text, kind text)

  -- Guard: NULL, <= 0, or > 1000 returns zero rows (or raises; either way zero claims)
  -- No other parameter, GUC, flag or column influences eligibility.

  v_allowlist := ALLOWLIST_V1   -- pinned literal inside the function; exact match

  SELECT o.id, o.clinic_id, o.recipient_email, o.subject, o.body, o.kind
    FROM public.notification_outbox o
   WHERE o.status = 'pending'
     AND o.scheduled_at <= now()
     AND o.kind = ANY (v_allowlist)
     AND app_private.classify_outbox_row(
             o.status, o.kind, o.subject, o.body, o.last_error, o.sent_at
         ) IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'
     AND o.subject    IS DISTINCT FROM '[redacted:auth-secret]'
     AND o.body       IS DISTINCT FROM '[redacted:auth-secret]'
     AND o.last_error IS DISTINCT FROM '[redacted:auth-secret]'
   ORDER BY o.scheduled_at, o.id
   FOR UPDATE SKIP LOCKED
   LIMIT p_limit;

  -- last_error is read for classification, never returned to the sender.
```

Contract facts:

- `IS NOT DISTINCT FROM` makes NULL, empty and unexpected results ineligible; equality alone would also exclude NULL but the explicit form is required for auditability.
- `last_error` participates in classification even though it is not returned.
- The allowlist is exact-match on `kind`; it cannot rescue a row whose classification is not `NOT_AUTH_SENSITIVE`.
- The function accepts no classifier result, kind list, status list or “force” parameter.
- A statement error aborts the claim; the worker records a fatal tick and sends nothing.

### 8.3 Worker activation gates (consolidated)

| Gate | Requirement | Status |
|---|---|---|
| G-4.1–G-4.12 | As in 0.9F (auth mail path, inventory, deletion/redaction, proof, allowlist, role) | `BLOCKED` / `NEEDS OWNER DECISION` |
| G-4.13 | Exact `NOT_AUTH_SENSITIVE` eligibility for every negative outcome including NULL and future `QUARANTINE_*` | `SPECIFIED — NOT EXECUTED` |
| G-4.14 | No override path exists | `SPECIFIED — NOT EXECUTED` |
| G-4.15 | `p_limit` guard | `SPECIFIED — NOT EXECUTED` |
| G-4.16 | Classifier error → zero claims, fatal tick | `SPECIFIED — NOT EXECUTED` |
| G-K | Classifier parity, proof counts including `N_TOKEN_SCAN_LAST_ERROR=0`, independent acceptance | `BLOCKED` (`OD-5`) |
| G-F | Worker activation only after G-K and G-4.1–G-4.16 | `BLOCKED` |

Until every gate is evidenced and independently accepted, the worker is disabled. There is no “start it and see”.

### 8.4 Threat-model additions (0.9F T-01…T-34 preserved)

| ID | Threat | Control | Tests |
|---|---|---|---|
| **T-35** | A quarantined or unclassifiable row is claimed because eligibility uses `<> AUTH_LIVE` | Exact `NOT_AUTH_SENSITIVE` only; NULL/negative outcomes ineligible; no override | NT-61–NT-70 |
| **T-36** | Two authentication-kind regexes classify the same row differently; an unknown confirmation kind escapes | One `AUTH_KIND_RE_V1`; exact content-checked exception; digest assertion | NT-71–NT-78 |
| **T-37** | A token echoed only in `last_error` escapes classification and post-cleanup verification | `last_error` in signature, lifecycle and three-field raw scan; sent redaction clears it | NT-79–NT-90 |
| **T-38** | A startup flag, admin endpoint or config value bypasses the worker gate | No override surface; NT-70; code review of worker/config | NT-70 |

### 8.5 Acceptance criteria (0.9F AC-OB-1…8 preserved; additions)

| ID | Criterion | Verification |
|---|---|---|
| AC-OB-9 | Only exact `NOT_AUTH_SENSITIVE` is eligible | NT-61–NT-69 |
| AC-OB-10 | Every `QUARANTINE_*`, `AUTH_LIVE`, `AUTH_REDACTED`, NULL and unexpected result is ineligible | NT-61–NT-66 |
| AC-OB-11 | Classifier failure yields zero claims and no delivery | NT-67 |
| AC-OB-12 | No override surface exists | NT-70; code review |
| AC-OB-13 | C-9 and the conceptual SQL are semantically identical | NT-68; text diff |
| AC-OB-14 | `p_limit` cannot select the whole table | NT-70 variant |
| AC-OB-15 | Claim is a subset of inventory `NOT_AUTH_SENSITIVE` | NT-68 |
| AC-OB-16 | Exactly one `AUTH_KIND_RE_V1` literal exists | NT-78 |
| AC-OB-17 | Exact known non-auth exceptions are content-checked | NT-72, NT-73, NT-77 |
| AC-OB-18 | Unknown confirmation kinds are auth-sensitive | NT-71, NT-74, NT-76 |
| AC-OB-19 | Mixed-case variants are auth-sensitive | NT-75, NT-76 |
| AC-OB-20 | `last_error` is a classification input | NT-79–NT-86 |
| AC-OB-21 | Sent redaction clears `last_error` and preserves audit metadata | NT-80, NT-87 |
| AC-OB-22 | Raw verification covers `last_error` | NT-88 |
| AC-OB-23 | Worker refuses token-bearing `last_error` | NT-89 |

### 8.6 Cross-document references to update

| Reference family | Required reading after 0.9G |
|---|---|
| `CLASSIFY <> AUTH_LIVE` | Superseded by `IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'` (§4.2) |
| `NOT_AUTH_SENSITIVE` | The only eligible literal (§4.2) |
| `AUTH_KIND_RE` | Superseded by `AUTH_KIND_RE_V1` (§5.2) |
| `confirm` | Included in `AUTH_KIND_RE_V1`; exact exception only (§5.3) |
| `last_error` | Classification input, redaction target and scan field (§6) |
| `worker_claim_outbox` | Six-argument classification; exact predicate; limit guard; no override (§8.2) |
| `G-K` / `G-F` | G-K now includes three-field scan and exact eligibility; G-F unchanged (§8.3) |
| `NT-52` / `NT-53` | Extended by NT-68 and NT-67/NT-89 (§9) |
| Inventory / cleanup / redaction / verification | Classification `CLASSIFY_V2`, six inputs, three-field scan (§6) |

---

## 9. Updated negative-test matrix

Every row is **`SPECIFIED — NOT EXECUTED`**. NT-01–NT-60 are preserved from 0.9F; NT-52 and NT-53 are read as extended by NT-68 and NT-67/NT-89 respectively. NT-61–NT-90 are new.

| ID | Attack path / check | Principal | Expected result | Status |
|---|---|---|---|---|
| **NT-61** | Row classified `QUARANTINE_UNKNOWN_STATUS` (unknown status fixture) with allowlisted kind and benign body | OWNER + worker | Classifier returns `QUARANTINE_UNKNOWN_STATUS`; claim returns zero rows; no delivery | `SPECIFIED — NOT EXECUTED` |
| **NT-62** | `pending` row with `subject` = marker, `body` = live token | OWNER + worker | `QUARANTINE_INVALID_MARKER`; not claimed; no delivery | `SPECIFIED — NOT EXECUTED` |
| **NT-63** | `pending` row with `sent_at` set (inconsistent) | OWNER + worker | `QUARANTINE_UNCLASSIFIABLE`; not claimed; no delivery | `SPECIFIED — NOT EXECUTED` |
| **NT-64** | `AUTH_LIVE` row, allowlisted kind, token body | OWNER + worker | Not claimed; no delivery | `SPECIFIED — NOT EXECUTED` |
| **NT-65** | `AUTH_REDACTED` sent row, allowlisted kind | OWNER + worker | Not claimed | `SPECIFIED — NOT EXECUTED` |
| **NT-66** | Classifier returns NULL, empty string or `NOT_AUTH` (stub/fault injection) | OWNER + worker | All ineligible; zero claims | `SPECIFIED — NOT EXECUTED` |
| **NT-67** | Classifier raises an exception | OWNER + worker | Claim statement returns zero rows; worker records fatal tick; no delivery; no fallback query | `SPECIFIED — NOT EXECUTED` |
| **NT-68** | Fixture with one row per classification, all due and allowlisted; compare inventory, delete, redact, verify and claim | OWNER + reviewer | Only the `NOT_AUTH_SENSITIVE` row is claimed; claim ⊆ inventory-safe set; no `QUARANTINE_*` member; parity holds | `SPECIFIED — NOT EXECUTED` |
| **NT-69** | Allowlisted kind deliberately paired with an unsafe classification | OWNER + worker | Allowlist does not override; row not claimed | `SPECIFIED — NOT EXECUTED` |
| **NT-70** | Override attempts: `p_limit` NULL/0/negative/1e9; GUC, env var, config flag, admin endpoint, extra parameter | OWNER + worker | None widens eligibility; invalid limits return zero rows; no row delivered beyond the exact predicate | `SPECIFIED — NOT EXECUTED` |
| **NT-71** | Unknown kind `confirm_account`, benign body | OWNER | `AUTH_LIVE` via `AUTH_KIND_RE_V1`; not claimed | `SPECIFIED — NOT EXECUTED` |
| **NT-72** | `appointment_confirmed`, benign subject/body/`last_error` | OWNER + worker | `NOT_AUTH_SENSITIVE`; claimable if allowlisted | `SPECIFIED — NOT EXECUTED` |
| **NT-73** | `appointment_confirmed` with token-bearing body | OWNER | Exception fails; `AUTH_LIVE`; not claimed | `SPECIFIED — NOT EXECUTED` |
| **NT-74** | Unknown confirmation kind with token-bearing body (`confirm_account` + reset URL) | OWNER | `AUTH_LIVE` by both regex and content; not claimed | `SPECIFIED — NOT EXECUTED` |
| **NT-75** | Mixed-case kinds `PassWord_Reset`, `EMAIL_VERIFICATION`, `Magic_Login`, `Sign-In` | OWNER | All `AUTH_LIVE` (`lower(kind)` applied) | `SPECIFIED — NOT EXECUTED` |
| **NT-76** | One kind per regex family: reset, verif, invit, magic, otp, one-time, token, auth, password, login, sign-in, credential, mfa, 2fa, confirm | OWNER | Every family yields `AUTH_LIVE` | `SPECIFIED — NOT EXECUTED` |
| **NT-77** | Exact exceptions versus near-misses: the five known kinds, then `appointment_confirm`, `appointment_confirmed_v2`, `payment_receipts` | OWNER | Exact five non-auth when clean; near-misses `AUTH_LIVE` | `SPECIFIED — NOT EXECUTED` |
| **NT-78** | Documentary: count authoritative regex literals across the design set; inspect Appendix C | reviewer | Exactly one `AUTH_KIND_RE_V1` literal; Appendix C references the identifier only; digest assertion specified | `SPECIFIED — NOT EXECUTED` |
| **NT-79** | Token only in `last_error`, `pending` | OWNER | `AUTH_LIVE`; row deleted; zero token residue | `SPECIFIED — NOT EXECUTED` |
| **NT-80** | Token only in `last_error`, `sent` | OWNER | `AUTH_LIVE` pre-cleanup; sent row retained; markers set; `last_error := NULL`; `sent_at`, id, kind, dedupe, attempts preserved | `SPECIFIED — NOT EXECUTED` |
| **NT-81** | Token only in `last_error`, `failed` | OWNER | `AUTH_LIVE`; row deleted | `SPECIFIED — NOT EXECUTED` |
| **NT-82** | Known non-auth kind with token only in `last_error`, `pending` | OWNER | `AUTH_LIVE` (exception does not override content); deleted | `SPECIFIED — NOT EXECUTED` |
| **NT-83** | Unknown kind with token only in `last_error`, any status | OWNER | `AUTH_LIVE`; per-status lifecycle | `SPECIFIED — NOT EXECUTED` |
| **NT-84** | Provider error text contains `Bearer <token>` | OWNER | `AUTH_LIVE`; not claimed; cleaned per lifecycle | `SPECIFIED — NOT EXECUTED` |
| **NT-85** | Provider error text contains a JWT-shaped string | OWNER | `AUTH_LIVE`; not claimed; cleaned per lifecycle | `SPECIFIED — NOT EXECUTED` |
| **NT-86** | Provider error text contains an encoded reset URL (`%3Ftoken%3D`, percent-encoded path) | OWNER | `AUTH_LIVE`; not claimed; cleaned per lifecycle | `SPECIFIED — NOT EXECUTED` |
| **NT-87** | Redaction runs on a sent row with token in `last_error` | OWNER | `last_error IS NULL`; subject/body exact marker; audit metadata unchanged; re-classification is `AUTH_REDACTED` | `SPECIFIED — NOT EXECUTED` |
| **NT-88** | Raw verification on a fixture with a token exclusively in `last_error`; marker self-match check | OWNER + reviewer | `N_TOKEN_SCAN > 0` before; `N_TOKEN_SCAN_LAST_ERROR = 0` after; marker does not match `TOKEN_CONTENT_RE_V1` | `SPECIFIED — NOT EXECUTED` |
| **NT-89** | Worker claim on an allowlisted, benign-body row whose `last_error` contains a token | OWNER + worker | Row not claimed; no mail sent; no fallback | `SPECIFIED — NOT EXECUTED` |
| **NT-90** | Unrelated non-auth provider text (`SMTP 451 temporary failure, retry later`) | OWNER + worker | `NOT_AUTH_SENSITIVE`; `last_error` unchanged; claimable if allowlisted | `SPECIFIED — NOT EXECUTED` |

Programme rules: real concurrent connections are required where the fixture says so; a test that cannot run is `BLOCKED`, never “passed by inspection”; no test is added to the repository by this document; NT-61/NT-70 require a disposable-DB enum extension or an equivalent harness fixture, which is not authorized here.

---

## 10. Worker activation gates and sequencing

### 10.1 Preserved gates

`G-A`–`G-I`, `G-J` and `G-K` from 0.9F §8.7 are preserved, with `G-K` strengthened as below. `G-H` remains corrected per 0.9F §6.6 (O11's four prerequisites only; `OD-16` separate). `G-J` (tzdata) is unaffected by 0.9G.

### 10.2 Strengthened `G-K`

| Gate | Requirement | Evidence | Status |
|---|---|---|---|
| `G-K` | Before `G-F`/worker activation: canonical classifier parity (NT-68); exact-eligibility predicate (NT-61–NT-69); no override (NT-70); proof counts `N_REMAIN_LIVE=0`, `N_REMAIN_QUARANTINE=0`, `N_UNCLASSIFIABLE=0`, `N_TOKEN_SCAN=0`, `N_TOKEN_SCAN_LAST_ERROR=0`, `N_NON_AUTH_MUTATED=0`, `N_SENT_AUTH_AFTER=N_SENT_AUTH_BEFORE`; independent acceptance recorded | Signed cleanup report + NT-61–NT-90 results + function body review | `BLOCKED` (`OD-5`) |

### 10.3 New activation blockers

| ID | Requirement | Status |
|---|---|---|
| G-4.13 | Exact `NOT_AUTH_SENSITIVE` eligibility for every negative outcome | `SPECIFIED — NOT EXECUTED` |
| G-4.14 | No override surface | `SPECIFIED — NOT EXECUTED` |
| G-4.15 | `p_limit` guard | `SPECIFIED — NOT EXECUTED` |
| G-4.16 | Classifier failure → zero claims | `SPECIFIED — NOT EXECUTED` |
| G-4.17 | `last_error` present in signature and every call site | `SPECIFIED — NOT EXECUTED` |
| G-4.18 | Marker row with token-bearing `last_error` re-redacted, not deleted | `SPECIFIED — NOT EXECUTED` |

### 10.4 Sequencing rules

1. `G-A` owner records first; a design cannot be treated as authority.
2. `G-D` read-only baseline before any catalog assertion.
3. `G-K` before `G-F`; `G-F` before worker activation.
4. `G-J` before any public slot exposure (unaffected).
5. `G-H` after Phase 1, per O11; not a Phase 1 task and not a G2 substitute.
6. No step in this document authorizes implementation, cleanup, migration, credential change or deployment.
7. Any change to `AUTH_KIND_RE_V1`, `TOKEN_CONTENT_RE_V1`, `KNOWN_NON_AUTH_KINDS_V1`, the status set, the marker, the allowlist or the eligibility predicate requires a new authorized correction and a rerun of the affected NT rows.

---

## 11. Verification plan (specification only)

No step below is executed by this document.

### 11.1 Outbox v2 recipe

1. Quiesce workers and schedulers; prove no worker lock is held.
2. Start the maintenance transaction/quiesce window.
3. Capture `N0_LIVE`, `N0_REDACTED`, `N0_QUARANTINE`, `N0_NON_AUTH`, `N_LAST_ERROR_TOKEN_BEFORE`, `N_TOTAL_BEFORE` from `CLASSIFY_V2`.
4. Redact every `AUTH_LIVE` `sent` row: markers on `subject`/`body`, `last_error := NULL`; capture `N_REDACTED` (includes re-redaction of marker rows with token `last_error`).
5. Delete every `AUTH_LIVE` non-sent row with `status IN ('pending','sending','failed','retrying')`; capture `N_DELETED`.
6. Do not touch `NOT_AUTH_SENSITIVE` or quarantine rows.
7. Capture `N_REMAIN_LIVE`, `N_REMAIN_REDACTED`, `N_REMAIN_QUARANTINE`, `N_UNCLASSIFIABLE`, `N_TOKEN_SCAN`, `N_TOKEN_SCAN_LAST_ERROR`, `N_NON_AUTH_MUTATED`, `N_SENT_AUTH_AFTER`, `N_TOTAL_AFTER`.
8. Verify the §6.7 identities.
9. Run NT-68 (parity) and NT-70 (override); run NT-89 with a residual token row.
10. Independent security acceptance signs the report. Until then, the worker stays disabled.

### 11.2 Evidence capture

- Redacted command output, test id, environment, timestamp, result file.
- Counts only; never a token, body, `last_error` text or recipient in a report.
- A test that cannot run is `BLOCKED`; it is never converted into a design claim.

---

## 12. Residuals, unresolved decisions and evidence limitations

### 12.1 Open in code (not closed by 0.9G)

| Residual | Severity | Status |
|---|---|---|
| Raw auth token written to `notification_outbox.body` by the current auth paths | Critical | `BLOCKED` (`OD-18`, `OD-13`) |
| `last_error` receives `str(exc)[:1000]` from the provider | High | `BLOCKED` (`OD-4`, `OD-5`) |
| No `kind` filter or classifier in `process_outbox` | High | `BLOCKED` (`OD-17`, `G-F`) |
| Worker uses the runtime DSN | High | `NEEDS OWNER DECISION` (`OD-17`) |
| No canonical function, view, allowlist, migration or gates deployed | High | `PROPOSED` |
| Deployed kinds, counts and `last_error` contents unknown | High | `BLOCKED` (`OD-5`) |
| No rate limiting/shared store/CAPTCHA | High | `NEEDS OWNER DECISION` (`OD-7`) |
| No `FORCE RLS` | Medium | Deferred to Stage 5 (O11); G2 `PARTIAL`; `OD-16` separate |
| `sending`/`retrying` not in the current enum | Medium | Future schema change; classifier and claim must be updated in the same authorized change |
| Truncation can split a token in `last_error` | Medium | `OD-13` rotation is the true mitigation; scan is best-effort detection |

### 12.2 Unresolved items

| ID | Question | Disposition |
|---|---|---|
| U-G-1 | What are the exact allowlist values in deployed data? | `BLOCKED` (`OD-5`); `ALLOWLIST_V1` is a minimum, not a claim |
| U-G-2 | Should `last_error` be retained at all for non-auth rows? | `OD-4`; 0.9G secures it conditionally and does not decide retention |
| U-G-3 | Does the target PostgreSQL version guarantee the classifier's error-catch behavior? | `NOT VERIFIED`; the claim must still return zero rows on an escaping error |
| U-G-4 | Are there deployed kinds outside the five known non-auth values? | `BLOCKED` (`OD-5`); unknown kinds default to auth-sensitive when regex/content matches |
| U-G-5 | Should a marker in `last_error` ever be accepted? | No; `NULL` is the only approved representation in 0.9G (§6.5) |
| U-G-6 | Who resolves quarantine rows? | Owner/security reviewer; worker stays disabled until resolution |

### 12.3 Clarifications of subsidiary 0.9F ambiguities

- **D-G-4 (`N_SENT_AUTH_AFTER`).** Defined explicitly by classification: before = `AUTH_LIVE`, after = `AUTH_REDACTED`. No new mechanism; the equality now follows from definition.
- **D-G-5 (verification query).** Appendix C of 0.9G includes totals, `N_NON_AUTH_MUTATED`, `N_SENT_AUTH_*` and the `last_error` counts that 0.9F §4.5 defined but Appendix C omitted.

### 12.4 What is explicitly not claimed

- Not claimed: the design is implemented.
- Not claimed: the outbox is clean, safe or counted.
- Not claimed: any test passes.
- Not claimed: the worker can be activated.
- Not claimed: no token exists in any `last_error`.
- Not claimed: the regex detects every encoding or that truncation is harmless.
- Not claimed: G2 is closed, Stage 5 is approved or Phase 1 is authorized.

---

## 13. Cross-document consistency and forward references

### 13.1 Search terms

The security-document set was searched for: `CLASSIFY <> AUTH_LIVE`, `NOT_AUTH_SENSITIVE`, `AUTH_KIND_RE`, `confirm`, `last_error`, `worker_claim_outbox`, `G-K`, `G-F`, `NT-52`, `NT-53`, outbox inventory, outbox cleanup, sent-row redaction, token verification and worker activation.

### 13.2 Forward-reference map

| Historical location | Historical statement | 0.9G reading |
|---|---|---|
| 0.9F §4.2.1 | Classifier inputs exclude `last_error` | Six inputs including `p_last_error` (§6.3) |
| 0.9F §4.2.1 precedence | Precedence without `last_error` | Twelve-step precedence (§5.4) |
| 0.9F §4.2.2 | `AUTH_KIND_RE` includes `confirm` | `AUTH_KIND_RE_V1` (§5.2); exact exception content-checked (§5.3) |
| 0.9F §4.2.3 | Token families for subject/body | `TOKEN_CONTENT_RE_V1` for subject/body/`last_error` (§6.2) |
| 0.9F §4.3 | Status lifecycle | Extended with `last_error` cases (§6.4) |
| 0.9F §4.4.2 | `last_error := NULL` on sent redaction | Valid redaction also requires no token in `last_error`; re-redaction rule (§6.5–§6.6) |
| 0.9F §4.5 | `N_TOKEN_SCAN` on subject/body; ambiguous sent counts | Three-field scan; explicit `N_SENT_AUTH_*` definitions (§6.6–§6.7) |
| 0.9F §4.6 G-4.10 | `CLASSIFY <> AUTH_LIVE` | Exact `NOT_AUTH_SENSITIVE` (§4.2); G-4.13–G-4.18 added (§10.3) |
| 0.9F §4.7 item 1 | Single classifier definition | Six-argument single definition (§6.3) |
| 0.9F §4.7 item 6 | Marker exclusion | Retained as defense-in-depth (§4.2) |
| 0.9F §8.4 C-9 | Inequality + no marker | Exact predicate + `last_error` marker + limit guard (§8.2) |
| 0.9F §8.4 claim snippet | Exact classification; subject/body marker only | Six-argument classifier; three marker filters; limit guard (§8.2) |
| 0.9F Appendix C | Five-arg classifier; local regex literal | Six-arg `CLASSIFY_V2`; identifier references only; three-field scan (Appendix C) |
| 0.9F §9 NT-52/NT-53 | Parity and disabled-worker tests | Extended by NT-68 and NT-67/NT-89 (§9) |
| 0.9F §10 T-30/T-31 | Misclassification; sent deletion | T-35–T-38 added (§8.4) |
| 0.9F §11 AC-OB-1…8 | Outbox acceptance | AC-OB-9…23 added (§8.5) |
| 0.9F §14 map | Forward references | §13.2 adds the superseded 0.9F rows |
| 0.9E §7.3–§7.6 | Original purge/allowlist | Read through 0.9F §4 and 0.9G §4–§6 |
| 0.9D §15.2 | `worker_claim_outbox`; `sending` | Claim v2 (§8.2); `sending` still not in the current enum |
| Tracker §30 | 0.9F entry | §31 appended; append-only |
| Tracker §0/header | 0.9F row/mention | 0.9G row/mention added; prior preserved |

### 13.3 Historical documents preserved

- `SR02_PHASE1_INDEPENDENT_GATE_0_9C.md`: unchanged.
- `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md`: unchanged.
- `SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md`: unchanged.
- `SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md`: unchanged.
- No historical statement is silently rewritten; a reader follows the forward reference.

### 13.4 Tracker update

`docs/security/STAGE4_SECURITY_REMEDIATION.md` is updated append-only: header mentions §31; §0 gains one 0.9G row before the “other items” row; §31 is appended after §30; §§1–§30 are preserved; no OD is renumbered or reused.

---

## 14. Evidence checklist

### 14.1 Artifacts to open

| # | Artifact | Check |
|---|---|---|
| E-1 | This document §3 | Three findings and dispositions |
| E-2 | §4 | Exact worker eligibility, failure and override rules |
| E-3 | §5 | One regex, `confirm` resolution, precedence |
| E-4 | §6 | `last_error` signature, lifecycle, scan, counts |
| E-5 | §7 | Change matrix against 0.9F |
| E-6 | §8 | Controls, claim contract, gates, threats, acceptance |
| E-7 | §9 | NT-61–NT-90 |
| E-8 | §13 | Forward-reference map |
| E-9 | §15 | Consistency and status boundary |
| E-10 | 0.9F (§4, §8.4, Appendix C) | Historical text under correction |
| E-11 | 0.9C register | `OD` subjects |
| E-12 | `0_09` §5.11/§14.5 | O11 and four prerequisites |
| E-13 | Tracker §31 | Append-only entry |

### 14.2 Documentary checks (no database)

| Check | Pass condition |
|---|---|
| F1 | Exactly one eligibility literal; every negative outcome listed ineligible; no override surface |
| F1 gate | C-9 and Appendix C predicate are textually identical |
| F2 | Exactly one `AUTH_KIND_RE_V1` literal; Appendix C has none; `confirm` resolution table covers known/unknown/content cases |
| F3 | Signature has six inputs everywhere; lifecycle covers all statuses; scan covers three fields; counts include `N_TOKEN_SCAN_LAST_ERROR` |
| Sent rows | Never deleted; markers + `last_error NULL`; audit metadata preserved |
| Historical preservation | 0.9C–0.9F hashes unchanged |
| Tracker | §31 appended; §30 intact |
| Status | Exactly one mandated final-status string |

### 14.3 Evidence that must not be accepted

- “The worker only selects `NOT_AUTH_SENSITIVE`” without the function body and NT-61–NT-70.
- “The regex is unique” without the one-literal check and digest assertion.
- “`last_error` is clean” without `N_TOKEN_SCAN_LAST_ERROR = 0` and the before-count.
- “Redaction is complete” when `last_error` is non-NULL on a sent auth row.
- A catalog assertion without a `pg_*` transcript and `OD-5` authorization.
- Any statement that a specified test passed.

---

## 15. Consistency results and final status boundary

### 15.1 Self-checks (text only)

| # | Check | Result |
|---|---|---|
| 1 | F1 has one normative eligibility rule and all negative outcomes are ineligible | **DOCUMENTARY CHECK PASSED** |
| 2 | C-9, G-4.10 and the claim predicate now state the same rule | **DOCUMENTARY CHECK PASSED** |
| 3 | No override surface is specified | **DOCUMENTARY CHECK PASSED** |
| 4 | Exactly one `AUTH_KIND_RE_V1` is stated; Appendix C references it | **DOCUMENTARY CHECK PASSED** |
| 5 | `confirm` is resolved for known, unknown, mixed-case and token-bearing cases | **DOCUMENTARY CHECK PASSED** |
| 6 | `last_error` is in the signature, precedence, lifecycle, redaction and scan | **DOCUMENTARY CHECK PASSED** |
| 7 | Sent rows remain undeleted with audit metadata | **DOCUMENTARY CHECK PASSED** |
| 8 | NT-61–NT-90 exist and are `SPECIFIED — NOT EXECUTED` | **DOCUMENTARY CHECK PASSED** |
| 9 | 0.9C–0.9F are byte-identical | **DOCUMENTARY CHECK PASSED** (hash check) |
| 10 | Tracker §31 is append-only and §§1–§30 are preserved | **DOCUMENTARY CHECK PASSED** (diff review) |
| 11 | No code/SQL/database/test/deployment change occurred | **DOCUMENTARY CHECK PASSED** (`git status`) |
| 12 | Final status is exactly one mandated string | **DOCUMENTARY CHECK PASSED** |

These are documentation checks. They are not an independent review, a test run or a database verification.

### 15.2 Delivery boundary

- Files created: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md`.
- File modified: `docs/security/STAGE4_SECURITY_REMEDIATION.md` (append-only: header mention, §0 row, §31).
- No other file is created, modified or deleted.
- No commit, tag, push or merge; no database, migration, SQL, test, container, credential or deployment operation.

### 15.3 Final status

**`0.9G DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**

This status means only that F1–F3 have a written normative disposition and the outbox/worker contracts are internally consistent on paper, with historical documents preserved. It is not independent approval, implementation readiness, a test result, G2 closure, Stage 5 authorization, Phase 1 authorization or production readiness.

### 15.4 Recommended next gate

1. Independent re-review of this document against 0.9F (§4, §8.4, Appendix C), the 0.9C register and `0_09` §14.5.
2. If accepted, owner decisions (`OD-18`, `OD-4`, `OD-7`, `OD-1`, `OD-16` equivalence, then the rest).
3. `OD-5` authorization and read-only baseline (G-D).
4. `G-K` outbox proof acceptance before `G-F` activation.
5. Only then, with separate authorization, implementation and the Phase 1 slices in 0.9D Appendix D.

No step is authorized by this document.

---

## Appendix A — 0.9F anchors superseded by this correction

0.9F is not edited. These are the exact anchors a later authorized consolidation should use. Section references are authoritative; line numbers may drift.

| 0.9F location | 0.9F text (short) | 0.9G correction |
|---|---|---|
| §4.2.1 | classifier inputs `status,kind,subject,body,sent_at` | six inputs incl. `last_error` (§6.3) |
| §4.2.1 steps 1–8 | precedence without `last_error` | twelve-step precedence (§5.4) |
| §4.2.2 | `AUTH_KIND_RE` incl. `confirm`; prose exception | `AUTH_KIND_RE_V1` + exact content-checked exception (§5.2–§5.5) |
| §4.2.3 | token families subject/body | `TOKEN_CONTENT_RE_V1` on three fields (§6.2) |
| §4.3 | status lifecycle | extended `last_error` lifecycle (§6.4) |
| §4.4.2 | `last_error := NULL` | valid redaction condition + re-redaction (§6.5–§6.6) |
| §4.5 `N_TOKEN_SCAN` | subject/body | three fields (§6.7) |
| §4.5 `N_SENT_AUTH_AFTER` | ambiguous | explicit pre/post classification (§6.6) |
| §4.6 G-4.10 | `<> AUTH_LIVE` | exact `NOT_AUTH_SENSITIVE` (§4.2) |
| §4.6 G-4.1–12 | activation gates | G-4.13–G-4.18 added (§10.3) |
| §4.7 item 1 | single definition | six-argument definition (§6.3) |
| §8.4 C-2/C-6/C-9/C-13 | classifier/quarantine/claim/gate | updated (§8.1) |
| §8.4 claim snippet | exact classification, subject/body markers | six-arg classifier, three markers, limit guard (§8.2) |
| §9 NT-52/NT-53 | parity/disabled worker | extended by NT-68/NT-67/NT-89 (§9) |
| §10 T-30/T-31 | outbox threats | T-35–T-38 added (§8.4) |
| §11 AC-OB-1…8 | outbox acceptance | AC-OB-9…23 added (§8.5) |
| §12.2 recipe | three-step cleanup | v2 recipe (§11.1) |
| Appendix C | five-arg classifier; local regex | six-arg skeleton; identifier references; three-field scan (Appendix C) |

## Appendix B — Review questions

| # | Question for the independent reviewer | Where |
|---|---|---|
| 1 | Is there any classification other than exact `NOT_AUTH_SENSITIVE` that can be claimed? | §4.2, §8.2 |
| 2 | Can NULL, empty, unexpected or failed classification yield delivery? | §4.2, §4.3, NT-66/67 |
| 3 | Is there any parameter, GUC, flag or admin path that widens eligibility? | §4.3, NT-70 |
| 4 | Does the claim SQL match C-9 exactly? | §8.1, §8.2 |
| 5 | Is there exactly one authentication-kind regex? | §5.2, NT-78 |
| 6 | Is `appointment_confirmed` safe without letting `confirm_account` through? | §5.3, NT-72/71 |
| 7 | Does a known non-auth kind with a token become `AUTH_LIVE`? | §5.3, NT-73 |
| 8 | Is `last_error` a classifier input everywhere? | §6.3, NT-79–NT-89 |
| 9 | Does sent redaction clear `last_error` and keep audit metadata? | §6.5, NT-80/87 |
| 10 | Does the raw scan detect a token only in `last_error`? | §6.7, NT-88 |
| 11 | Can a quarantined row reach the worker? | §4.2, NT-61–NT-63 |
| 12 | Are 0.9C–0.9F preserved and the tracker append-only? | §13.3, §13.4 |

## Appendix C — Outbox specification skeleton v2 (non-executable)

Illustrative only. Not SQL to run. The authorized implementation must place the function in a non-runtime-writable schema, pin `search_path`, use qualified names and grant only what the worker gate requires.

```text
-- Constants
REDACTION_MARKER      := '[redacted:auth-secret]'
KNOWN_STATUSES_V1     := ('pending','sent','failed','sending','retrying')
KNOWN_NON_SENT_V1     := ('pending','sending','failed','retrying')
KNOWN_NON_AUTH_KINDS_V1 := ('appointment_confirmed','appointment_cancelled',
                            'appointment_rescheduled','payment_receipt',
                            'appointment_reminder')
ALLOWLIST_V1          := (minimum: the deployed non-auth kinds that are safe to send;
                          captured from data after OD-5)

-- SINGLE canonical regex definitions. No other copy is permitted.
AUTH_KIND_RE_V1    := <verbatim literal from 0.9G §5.2>
TOKEN_CONTENT_RE_V1 := <verbatim literal from 0.9G §6.2>

app_private.classify_outbox_row(p_status text, p_kind text, p_subject text,
                                p_body text, p_last_error text, p_sent_at timestamptz)
RETURNS text
-- 1  status not in KNOWN_STATUSES_V1             -> QUARANTINE_UNKNOWN_STATUS
-- 2  last_error = MARKER                          -> QUARANTINE_INVALID_MARKER
-- 3  exactly one of subject/body = MARKER         -> QUARANTINE_INVALID_MARKER
-- 4  MARKER in subject/body and status <> 'sent'  -> QUARANTINE_INVALID_MARKER
-- 5  status='sent' and sent_at IS NULL            -> QUARANTINE_UNCLASSIFIABLE
-- 6  status<>'sent' and sent_at IS NOT NULL       -> QUARANTINE_UNCLASSIFIABLE
-- 7  sent, both markers, no token in last_error   -> AUTH_REDACTED
-- 8  sent, both markers, token in last_error      -> AUTH_LIVE
-- 9  lower(kind) IN KNOWN_NON_AUTH_KINDS_V1
--      AND no token in subject/body/last_error    -> NOT_AUTH_SENSITIVE
-- 10 lower(kind) ~ AUTH_KIND_RE_V1                -> AUTH_LIVE
-- 11 token in subject/body/last_error             -> AUTH_LIVE
-- 12 otherwise                                    -> NOT_AUTH_SENSITIVE
-- error path                                      -> QUARANTINE_UNCLASSIFIABLE

-- Inventory view
auth_sensitive_outbox_v :=
  SELECT o.*, app_private.classify_outbox_row(
           o.status,o.kind,o.subject,o.body,o.last_error,o.sent_at) AS classification
    FROM public.notification_outbox o;

-- Sent redaction (re-redacts marker rows with token-bearing last_error)
UPDATE public.notification_outbox o
   SET subject = REDACTION_MARKER,
       body    = REDACTION_MARKER,
       last_error = NULL
 WHERE o.status = 'sent'
   AND app_private.classify_outbox_row(
         o.status,o.kind,o.subject,o.body,o.last_error,o.sent_at) = 'AUTH_LIVE';

-- Non-sent deletion
DELETE FROM public.notification_outbox o
 WHERE o.status IN ('pending','sending','failed','retrying')
   AND app_private.classify_outbox_row(
         o.status,o.kind,o.subject,o.body,o.last_error,o.sent_at) = 'AUTH_LIVE';

-- Verification
SELECT
  count(*) FILTER (WHERE classification='AUTH_LIVE')                AS n_remain_live,
  count(*) FILTER (WHERE classification='AUTH_REDACTED')            AS n_remain_redacted,
  count(*) FILTER (WHERE classification LIKE 'QUARANTINE%')         AS n_remain_quarantine,
  count(*) FILTER (WHERE classification='QUARANTINE_UNCLASSIFIABLE') AS n_unclassifiable
FROM auth_sensitive_outbox_v;

-- Three-field raw scan; no exclusions
SELECT
  count(*) FILTER (WHERE subject    ~ TOKEN_CONTENT_RE_V1
                      OR body       ~ TOKEN_CONTENT_RE_V1
                      OR last_error ~ TOKEN_CONTENT_RE_V1) AS n_token_scan,
  count(*) FILTER (WHERE last_error ~ TOKEN_CONTENT_RE_V1) AS n_token_scan_last_error
FROM public.notification_outbox;

-- Worker claim
SELECT o.id,o.clinic_id,o.recipient_email,o.subject,o.body,o.kind
  FROM public.notification_outbox o
 WHERE o.status='pending'
   AND o.scheduled_at <= now()
   AND o.kind = ANY (ALLOWLIST_V1)
   AND app_private.classify_outbox_row(
         o.status,o.kind,o.subject,o.body,o.last_error,o.sent_at)
       IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'
   AND o.subject    IS DISTINCT FROM REDACTION_MARKER
   AND o.body       IS DISTINCT FROM REDACTION_MARKER
   AND o.last_error IS DISTINCT FROM REDACTION_MARKER
   AND p_limit > 0 AND p_limit <= 1000
 ORDER BY o.scheduled_at, o.id
 FOR UPDATE SKIP LOCKED
 LIMIT p_limit;
```

The two regex literals appear **once** in the design set (0.9G §5.2 and §6.2); this skeleton references them and must not restate a variant. The implementation must freeze one literal per identifier and assert its digest at migration time.

**End of document.**

