# Stage 4 Security Remediation — Slices A1/A2

**Date:** 2026-10-30 (last historical entry; Phase 0.9 in §24 dated 2026-11-04; Phase 0.8C in §23
dated 2026-11-04; Slice A1 dated 2026-10-29; Slice A2 appended in §12; SR-02
Phase 0 slices 0A/0.1/0.2/0.3 appended in §13–§16; slice 0.5 appended in §17; slice
0.6 appended in §18; concise slice 0.7 status entry in §19; concise slice 0.8 status
entry in §20; concise slice 0.8A status entry in §21; concise slice 0.8B status entry in §22;
concise slice 0.8C status entry in §23; concise slice 0.9 decision-review entry in §24; concise Phase 1 pre-implementation gate entry in §25; concise Phase 0.9B design-remediation entry in §26; concise Phase 0.9C independent-gate entry in §27; concise Phase 0.9D design-remediation entry in §28; concise Phase 0.9E targeted-correction entry in §29; concise Phase 0.9F final targeted-correction entry in §30; concise Phase 0.9G outbox-worker final-correction entry in §31; concise Phase 0.9H outbox detection, cleanup-proof and status-enum correction entry in §32; concise Phase 0.9I malformed-percent semantics and row-identity evidence correction entry in §33; concise Phase 0.9J independent row-evidence attestation and integrity correction entry in §34)
**Scope authorised:** SR-01 (production `SECRET_KEY` startup validation), B3 partial
(digest authentication tokens in outbox `dedupe_key`), Slice A2 (patient creation
`Idempotency-Key` and the `/api/v1/ready` readiness probe), and SR-02 Phase 0 slices
0A (runtime-role hardening), 0.1 (audit/platform cleanup), 0.2 (dedicated platform
credential), 0.3 (dedicated authentication credential), and 0.5 (the legacy
security-update GUC is no longer authorization), each separately approved,
plus tests and documentation.
**Gate:** G2 remains **`PARTIAL`**.
**Migration head:** `d2e4f7a1b903` (SR-02 Phase 0.6). Earlier state: `f7a1c9d2e480`
for Phase 0.5, `e4b7c1d9a206` for Phase 0.3, `d9c2e4b17f60` for A1/A2, `b1d4f6a90c72`
for 0A, `c2e8b47f1a63` for 0.1, `d3a7f1c9b205` for 0.2.
Each slice used one reversible migration; no unrelated migration was created,
applied, or rolled back.

## 0. Status summary

| Ref | Item | Status |
|---|---|---|
| SR-01 | Production/staging signing-secret validation | **IMPLEMENTED** and **VERIFIED** at unit/process level and in the DB-backed harness |
| B3 (partial) | Raw auth token removed from `notification_outbox.dedupe_key` | **IMPLEMENTED** and **VERIFIED** at unit level and in the DB-backed harness; **PARTIALLY REMEDIATED** overall |
| B3 (remaining) | Raw token in `body`, expiry gate, claim, scrub, worker visibility, cleanup | **BLOCKED** (needs schema/role/grant or approved worker path) |
| SR-02a | Caller-side audit/platform read oracle | **IMPLEMENTED** and **VERIFIED** in Phase 0.1 — see `docs/security/SR02_PHASE0_SLICE_0_1.md` |
| SR-02b | Platform authorization trust boundary (platform credential split) | **IMPLEMENTED** and **VERIFIED** in Phase 0.2 — see `docs/security/SR02_PHASE0_SLICE_0_2.md`; platform authorization still `PARTIAL` because F11/GUC identity is unauthenticated until Phase 1 |
| R9–R13 | Per-grant privilege reduction | **DEFERRED** (unchanged) |
| R14 | `SELECT ON platform_admins` | **IMPLEMENTED** and **VERIFIED** in Phase 0.1 (grant revoked, `platform_admin_read_self` dropped) |
| Stage 2/3 regression suites | DB-backed disposable run completed | **PARTIAL** — targeted security/regression subset 147 passed, 35 skipped, 1 xfailed; full suite has 11 previously documented unrelated failures |
| Platform/HTTP tests | DB-backed disposable run completed | **PASS** — `test_stage4_http.py` and `test_stage4_functions.py` are in the 147-passed subset |
| Worker tests | Require the unapproved worker path | **NOT RUN / BLOCKED** |
| Slice A2 — patient creation `Idempotency-Key` | DB-backed replay/conflict/isolation/concurrency | **IMPLEMENTED** and **VERIFIED** |
| Slice A2 — `/api/v1/ready` readiness | DB + initialised-schema probe, failure paths | **IMPLEMENTED** and **VERIFIED** |
| Slice A2 — rate-limit middleware wiring | Starlette contract + health/readiness bypass | **FIXED** and **VERIFIED** |
| SR-02 Phase 0 / 0.4 | Runtime login role de-privileging (`clinicflow_rls_runtime`) | **IMPLEMENTED** and **VERIFIED** on the disposable DB (migration round-trip; 218 passed, 49 skipped, 1 xfailed) — see `docs/security/SR02_PHASE0_SLICE_0A.md` |
| SR-02 Phase 0 / 0.1 | Audit clinic-only + `platform_admins` read cleanup | **IMPLEMENTED** and **VERIFIED** on the disposable DB (29 policies; 227 passed, 49 skipped, 1 xfailed) — see `docs/security/SR02_PHASE0_SLICE_0_1.md` |
| SR-02 Phase 0 / 0.2 | Dedicated `clinicflow_platform` credential; F12–F15 moved off `clinicflow_app` | **IMPLEMENTED** and **VERIFIED** on the disposable DB (29 policies; 244 passed, 49 skipped, 1 xfailed) — see `docs/security/SR02_PHASE0_SLICE_0_2.md` |
| SR-02 Phase 0 / 0.3 | Dedicated `clinicflow_auth` credential; F1 moved off `clinicflow_app` | **IMPLEMENTED** and **VERIFIED** on the disposable DB (29 policies; 260 passed, 49 skipped, 1 xfailed) — see `docs/security/SR02_PHASE0_SLICE_0_3.md` |
| SR-02 Phase 0 / 0.5 | Caller-settable `app.allow_user_security_update` is no longer an authorization proof; guard requires the auth login principal | **IMPLEMENTED** and **VERIFIED** on the disposable DB (29 policies; 19 focused tests) — see `docs/security/SR02_PHASE0_SLICE_0_5.md` |
| SR-02 Phase 0 / 0.6 | Auth session creation via `app.auth_create_session` + runtime `auth_sessions` `INSERT`/`UPDATE` revoke | **IMPLEMENTED** and **VERIFIED** on the disposable DB (29 policies; 13 focused tests; full suite **294 passed**, 49 skipped, 1 xfailed; migration round-trip) — see `docs/security/SR02_PHASE0_SLICE_0_6.md` |
| SR-02 Phase 0 / 0.7 | Negative security-test programme (N20 added; N1–N10/N17/N8–N10 executed) | **IMPLEMENTED** and **VERIFIED** (testing/documentation phase; full suite **297 passed**, 49 skipped, 1 xfailed; head unchanged `d2e4f7a1b903`) — see `docs/security/SR02_PHASE0_SLICE_0_07.md` |
| SR-02 Phase 0 / 0.8 | Trusted identity architecture readiness review (Phase 1 design assessment) | **ASSESSED** — verdict `READY AFTER SPECIFIED DESIGN DECISIONS`; Phase 1 not started — see `docs/security/SR02_PHASE0_SLICE_0_08.md` |
| SR-02 Phase 0 / 0.8A | Trusted identity design decisions and implementation specification (Phase 1) | **ASSESSED** — verdict `DECISIONS READY FOR OWNER APPROVAL`; specification only — see `docs/security/SR02_PHASE0_SLICE_0_08A.md` |
| SR-02 Phase 0 / 0.8B | Final security design closure and Phase 1 readiness gate (source re-validation of 0.8A) | **ASSESSED** — verdict `NEEDS ADDITIONAL DESIGN WORK`; proposals require owner approval; tests `NOT RUN`; Phase 1 not started — see `docs/security/SR02_PHASE0_SLICE_0_08B.md` |
| SR-02 Phase 0 / 0.8C | Final security blocker resolution and Phase 1 authorization readiness (independent source verification) | **ASSESSED** — verdict `READY FOR OWNER APPROVAL — PHASE 1` (recommendation only); design blockers resolved; D/Q approvals and G2 evidence remain; tests `NOT RUN`; Phase 1 not started — see `docs/security/SR02_PHASE0_SLICE_0_08C.md` |
| SR-02 Phase 0 / 0.9 | Owner decision review and authorization record (decision-review preparation only) | **DECISIONS RECORDED** — all Class A decisions O1–O9 and O11 recorded 2026-11-08 (O1/O2/O3/O5 `APPROVE WITH CONDITIONS`, O4 `APPROVE AS Q5 AMENDMENT`, O6/O7/O9 `APPROVE`, O8 `APPROVE + REVOKE ALL`, O11 `APPROVE`), with `D-Q2` and `D-Q5` accepted; O10 and O12 still `PENDING`; Phase 1 eligible for a separate explicit authorization but still unauthorized; G2 remains `PARTIAL` — see `docs/security/SR02_PHASE0_SLICE_0_09.md` |
| SR-02 Phase 1 / gate | Pre-implementation authorization gate (read-only readiness assessment of recorded O1–O9/O11 against the actual repository) | **GATE ISSUED — `NOT READY — DESIGN OR SECURITY CLARIFICATION REQUIRED`**; O1/O3/O5/O11 conditions consistent at specification level; O4 public-context/booking conditions not carried into the Phase 1 design (`C-O4-1`–`C-O4-3` unresolved); live DB baseline and pooling mode `BLOCKED`; Phase 1 still unauthorized; G2 remains `PARTIAL` — see `docs/security/SR02_PHASE1_PREIMPLEMENTATION_GATE.md` |
| SR-02 Phase 1 / 0.9B | Design remediation of gate blockers A–F (read-only design/documentation only) | **DESIGN COMPLETE — `READY WITH EXPLICITLY LISTED EXTERNAL BLOCKERS`** (recommendation only; not authorization); A/B/C resolved at design level with DB-enforced mechanisms; D `BLOCKED` (disposable-DB authorization absent); E/F design-complete with pooling mode and production credential/runbook plan `NEEDS OWNER DECISION`; all runnable tests `NOT RUN`; no database contacted; Phase 1 still unauthorized; G2 remains `PARTIAL`; O10/O12 remain `PENDING` — see `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9B.md` |
| SR-02 Phase 1 / 0.9C | Independent gate on the 0.9B design (read-only Principal Security Architect / PostgreSQL review) | **GATE ISSUED — `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`**; recorded O2 contradicted (F2/F7/F8 + runtime `auth_sessions` `SELECT` retained), O3 v2 proof contracts not implemented, O4/`D-Q5` response changed without amendment, O5/O8 deviations; public-boundary direction sound but F21/F22/F16–F18 definer grants, F22 write algebra, idempotency race and notification schema unresolved; Slice 1 getter replacement unsafe; runtime O2 negative tests absent; every DB item `BLOCKED` (OD-5); all tests `NOT RUN`; Phase 1 still unauthorized; G2 remains `PARTIAL`; O10/O12 remain `PENDING` — see `docs/security/SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` |
| SR-02 Phase 1 / 0.9D | Design remediation of the 0.9C defect register D-01–D-17 plus additional architectural review (read-only design/documentation only) | **DESIGN REMEDIATION COMPLETE — `READY FOR INDEPENDENT RE-REVIEW`**; all 17 defects and all seven gate findings (A–G) have a design disposition (O2 restored and extended to `auth_tokens`; O3 v2 7-arg/6-arg contracts; `D-Q5` restored verbatim; O5 15-min nonce ledger; O8 `REVOKE ALL` cutover; Slice 1 keeps GUC getters; 20-path NT matrix); no mechanism implemented; no database contacted; all tests `NOT RUN`; critical source residuals AF-14 (raw auth token in outbox), AF-15 (worker RLS), AF-18 (runtime user insert) remain until OD-7/OD-17/OD-10; OD-5–OD-17 outstanding before implementation; Phase 1 still unauthorized; G2 remains `PARTIAL`; O10/O12 remain `PENDING` — see `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` |
| SR-02 Phase 1 / 0.9E | Targeted correction of the seven 0.9D independent-review findings (read-only design/documentation only) | **CORRECTIONS COMPLETE — `0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**; seven findings corrected in text (OD continuity; F22 lock order; patient dedup; legacy outbox purge + worker allowlist; DST parity; F16 lock DAG; O11/OD-16); no mechanism implemented; no database contacted; all tests `SPECIFIED — NOT EXECUTED`; `OD-6` closed, `OD-7` restored to rate limits, auth email is `OD-18`; `OD-16` equivalence `NEEDS OWNER DECISION`; Phase 1 still unauthorized; G2 remains **`PARTIAL`**; O10/O12 remain `PENDING` — see `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` |
| SR-02 Phase 1 / 0.9F | Final targeted correction of the five findings from the independent review of 0.9E (read-only design/documentation only) | **CORRECTIONS COMPLETE — `0.9F DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**; one canonical auth-outbox classifier with explicit non-sent deletion, sent-row redaction (never deletion), unknown-status/kind quarantine, proof counts and a fail-closed worker gate; exact DST slot identity/label with mandatory offset, internal-overlap handling, corrected loss bound, tzdata pinning/fingerprint parity and `CF007`; O11 preserved verbatim with exactly four prerequisites, `OD-16` separate and non-blocking, G2 still `PARTIAL`; new same-email/different-phone concurrency test NT-43; NT-43–NT-60 added (all `SPECIFIED — NOT EXECUTED`); no mechanism implemented; no database contacted; Phase 1 still unauthorized; O10/O12 remain `PENDING` — see `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` |
| SR-02 Phase 1 / 0.9G | Final targeted correction of the three findings from the independent review of 0.9F — outbox worker eligibility, authentication-kind regex and `last_error` (read-only design/documentation only) | **CORRECTIONS COMPLETE — `0.9G DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**; F1: exact `NOT_AUTH_SENSITIVE` is the only worker-eligible classification, every `QUARANTINE_*`/`AUTH_*`/NULL/unexpected/failed result is ineligible, and no flag, GUC, config, column or admin path can widen eligibility; F2: one authoritative `AUTH_KIND_RE_V1` (includes `confirm`) with exact content-checked `KNOWN_NON_AUTH_KINDS_V1` precedence, so `appointment_confirmed` stays non-auth only when token-free and unknown `confirm_account` is `AUTH_LIVE`; F3: `last_error` added to the six-input classifier, lifecycle, sent-row redaction (`NULL`) and three-field raw scan (`N_TOKEN_SCAN_LAST_ERROR = 0`); NT-61–NT-90 added, all `SPECIFIED — NOT EXECUTED`; no mechanism implemented; no database contacted; worker remains `BLOCKED`; Phase 1 still unauthorized; G2 remains **`PARTIAL`**; O10/O12 remain `PENDING` — see `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` |
| SR-02 Phase 1 / 0.9H | Final targeted correction of the three findings from the independent review of 0.9G — incomplete percent-encoded token detection, invalid sent-row before/after count identity and future statuses in the current cleanup predicate (read-only design/documentation only) | **CORRECTIONS COMPLETE — `0.9H DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**; F4: one canonical `detect_token_content_v1` with bounded two-pass strict percent decoding around the unchanged `TOKEN_CONTENT_RE_V1`, tri-state `TOKEN_PRESENT`/`TOKEN_ABSENT`/`UNSAFE_TO_DECODE`, malformed/invalid-UTF-8/NUL/residual escapes fail closed, and every consumer shares the detector; F5: four disjoint sent cohorts and the valid identity `N_SENT_AUTH_REDACTED_AFTER = N_SENT_AUTH_REDACTED_BEFORE + N_SENT_AUTH_LIVE_BEFORE` with `N_SENT_AUTH_LIVE_AFTER = 0`, plus row-id set algebra and a locked maintenance transaction; F6: Contract A fixes the current set to `pending|sent|failed` and non-sent cleanup to `pending|failed`, Contract B keeps `sending`/`retrying` future-only behind nine prerequisites; NT-91–NT-120 added, all `SPECIFIED — NOT EXECUTED`; live catalog/status evidence `BLOCKED — OD-5`; no mechanism implemented; no database contacted; worker remains `BLOCKED`; Phase 1 still unauthorized; G2 remains **`PARTIAL`**; O10/O12 remain `PENDING` — see `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md` |

| SR-02 Phase 1 / 0.9I | Targeted correction of the two findings from the independent review of 0.9H — malformed-percent detector semantics (F7) and insufficient, privacy-unsafe row-identity evidence (F8) (read-only design/documentation only) | **CORRECTIONS COMPLETE — `0.9I DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**; F7: one deterministic percent-class definition — ordinary (`not has_wf`, includes malformed-only such as `50% off`, `%A`, `%ZZ`, `%`), valid-only (`has_wf and not has_mf`, strict decode), mixed (`has_wf and has_mf`, `UNSAFE_TO_DECODE` before any pass) — with invalid UTF-8/NUL/residual-after-depth-2 still fail-closed; malformed-only is `TOKEN_ABSENT` after the literal scan; `N_PCT_MALFORMED_ONLY` is a diagnostic, not a gate; no covered form removed; NT-98 corrected to mixed-only and NT-121–NT-124 added; F8: `ROW_EVIDENCE_V1` NDJSON record per row per capture with 19 fields (`subject_fp`/`body_fp`/`last_error_fp`, marker booleans, `last_error_is_null`, detector tri-states, `audit_fp`, `record_fp`), canonical domain-separated length-prefixed SHA-256 encoding, explicit NULL/empty distinction, session-independent `canon_ts`, sorted LF/UTF-8-no-BOM files, hash-before-mutation, no raw token/PII, independent recomputation; NT-105–NT-114 amended and NT-125–NT-131 added; every touched test `SPECIFIED — NOT EXECUTED`; live catalog/outbox evidence still `BLOCKED — OD-5`; no mechanism implemented; no database contacted; worker remains `BLOCKED`; Phase 1 still unauthorized; G2 remains **`PARTIAL`**; O10/O12 remain `PENDING`; no OD created, `OD-19` unused — see `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9I.md` |

| SR-02 Phase 1 / 0.9J | Independent row-evidence attestation and tamper-resistant evidence anchoring correction of the F9/F10 findings from the review of 0.9I (read-only design/documentation only) | **CORRECTIONS COMPLETE — `0.9J DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**; F9: six-layer trust boundary (L1 file-format validity, L2 record self-consistency, L3 file-hash integrity, L4 evidence-to-actual-row correspondence, L5 anchored capture authenticity, L6 final row-set/cleanup) - `record_fp` recomputation is L2 only, never database correspondence; the independent verifier needs a separate read-only principal, its own snapshot before the first mutation, and DB-side derivation of every content fingerprint, marker/NULL boolean, detector tri-state, all seven `audit_fp` elements plus the whole tuple, `sent_at`, status, recomputed classification and row presence; rows later deleted are validated before deletion; after-state verification covers survivors, redactions, unchanged rows and deletion absence; DB-side comparison returns only per-field booleans/fingerprints and no raw content; dispositions `FAILS CONTRACT` / `INCOMPLETE — BLOCKED` / `MEETS CONTRACT` / `NOT PERFORMED`, with an unvalidated field or missing anchor never upgraded; F10: `EVIDENCE_MANIFEST_V1` binds run/attempt, branch/commit, non-secret DB/environment identity, evidence version, detector/classifier/comparison digests, exactly one before and one after phase binding `(phase, filename, sha256, bytes, row_count)`, ordered capture events, retention class and anchor reference; `VERIFICATION_ATTESTATION_V1` binds the manifest digest, receipt, verifier identity/independence, L1-L6 and disposition; four anchor options specified with `ANCHOR-1`-`ANCHOR-7` `NEEDS OWNER DECISION` and no OD created; verification plan v5 `V0`-`V12` with independent before attestation required before the first mutation; NT-125/NT-127-NT-131 amended and NT-132-NT-141 added, all `SPECIFIED — NOT EXECUTED`; F7 v4 and the `ROW_EVIDENCE_V1` format preserved; live evidence still `BLOCKED — OD-5`; no mechanism implemented; no database contacted; worker remains `BLOCKED`; Phase 1 still unauthorized; G2 remains **`PARTIAL`**; O10/O12 remain `PENDING`; `OD-19` unused - see `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` |

| SR-02 Phase 0 / other items | 1.0 and later | **NOT STARTED** (require separate owner approval) |

Database commands were limited to the standard pytest harness against the disposable
`127.0.0.1:55432` target (see §6.3). The harness recreated the disposable database and applied
the existing migrations to head; no new migration, role, grant, or policy change was made.

## 1. Findings confirmed from the actual tree

### 1.1 Priority A — platform authorization (confirmed, not remediated)

The request path is:

1. `backend/app/api/deps.py:26-45` — `get_token_identity()` verifies the HS256 JWT and takes
   `sub` as the only request identity. URL/header identity is not used.
2. `backend/app/api/deps.py:48-61` — `get_request_db()` calls
   `create_request_session(identity)`.
3. `backend/app/db/session.py:91-99` — `set_user_context()` stores the id in
   `session.info["rls_context"]` and calls `set_config('app.current_user_id', …, true)`.
4. `backend/app/api/deps.py:74-79` — `get_current_user()` loads the user row.
5. `backend/app/api/deps.py:126-141` — `get_platform_admin()` executes
   `app.assert_platform_admin()` and maps SQLSTATE `42501` to 403.
6. `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:330-366` —
   `app.is_platform_admin()` is `SECURITY DEFINER` but derives identity from
   `app.current_user_id()`; `app.assert_platform_admin()` only calls it.
7. `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:437-448, 501-536` —
   `outbox_isolation`, `audit_isolation`, and `platform_admin_isolation` trust the same GUCs.
   `audit_isolation`'s `WITH CHECK` also lacks the `current_clinic_id() IS NOT NULL` guard.

**Trust-boundary failure:** a principal that can execute SQL as the runtime role can issue
`SELECT set_config('app.current_user_id', '<platform-admin-uuid>', false)` and pass F12, or set
`app.current_clinic_id` and cross tenants. The signed JWT protects the HTTP path only; it does
not make the database setting trustworthy.

**Selected remediation:** none applied in this slice. The candidate architecture remains a
separate least-privileged platform credential/DSN plus revocation of platform function
`EXECUTE` from the ordinary runtime role (SR-02b), optionally preceded by decoupling
`audit_isolation` from `platform_admins` (SR-02a, unblocks R14). A trusted
identity-authority alternative (a privileged function that does not accept caller-settable
identity) must be compared before a final choice. Both require new roles/grants/policies and
therefore explicit approval.

**What HTTP tests can and cannot prove:** `backend/tests/test_stage4_http.py:46-62` proves the
legitimate admin route works and a non-admin gets 403 through the application. It cannot prove
that direct SQL under the runtime role is denied; that requires database-level negative tests
against the real runtime role.

### 1.2 Priority B — signing secret (confirmed and fixed)

- `backend/app/core/config.py:50` — development default placeholder.
- `backend/app/core/config.py:96-97` — `is_production` is true for `production` and `staging`.
- `backend/.env.example` — public placeholder `change-me-in-production-…`.
- `backend/app/main.py` — no startup validation before this slice.
- `backend/app/core/security.py:46,52` — JWT signing/verification uses `settings.secret_key`.

### 1.3 Priority C — outbox worker (confirmed, not remediated)

- `backend/app/worker.py:20-30` — worker uses the runtime session with no RLS context.
- `backend/app/services/notifications.py:232-264` — selects `pending` rows directly, no claim,
  no `SKIP LOCKED`, no expiry gate, no scrub, one commit at the end.
- `backend/app/api/v1/auth.py` — before this slice, the raw token was interpolated into
  `dedupe_key` for password-reset (L136) and email-verification (L173) messages.
- `backend/app/models/platform.py` — no expiry/claim/scrub columns.
- `backend/app/models/enums.py` — `OutboxStatus` only `pending/sent/failed`.
- `outbox_isolation` requires non-null clinic context, so auth rows (`clinic_id IS NULL`) are
  invisible to the request role and the worker.
- `backend/app/tasks/email.py:39-40` — always returns `FileEmailSender`; dev sinks can persist
  or log the message body.

## 2. JWT-secret guard — implemented behaviour

### 2.1 Implementation

`backend/app/core/config.py`:

- `_MIN_SECRET_LENGTH = 32` characters (at least as strict as the design's 32-byte floor for
  ASCII secrets).
- `_KNOWN_PLACEHOLDER_SECRETS` contains both public repository placeholders.
- `_PLACEHOLDER_MARKERS` covers `change-me`, `changeme`, `change_me`, `development-only`,
  `placeholder`, `insecure`, `example-secret`, `test-secret`, `replace-me`, `your-secret`.
- `Settings.__init__()` calls `self.validate_startup_secret()` after Pydantic construction, so
  every process that loads configuration fails closed (API, worker, CLI, Alembic) without
  depending on the FastAPI lifespan.
- `Settings.validate_startup_secret()` returns immediately when `is_production` is false.
  Otherwise it rejects, in order:
  1. missing/empty/whitespace-only (`RuntimeError`, "SECRET_KEY is not set");
  2. exact known placeholders or any placeholder marker (`RuntimeError`, "known public example
     or placeholder value");
  3. fewer than 32 characters (`RuntimeError`, "too short").

`backend/app/main.py`:

- `create_app()` calls `settings.validate_startup_secret()` as its first statement, before
  logging, middleware, routes, or listeners. This is redundancy on top of the constructor so
  the startup contract is explicit and independently testable.

### 2.2 Non-leakage properties

- The guard raises plain `RuntimeError`; it deliberately does **not** use a Pydantic validator.
  Pydantic v2 `ValidationError` includes the offending input in its structured errors, which
  would echo the secret into logs/test output.
- Messages are fixed strings. They contain no secret value, length, prefix, suffix, or hash.
- The guard does not log anything.

### 2.3 Compatibility

- `development`, `test`, `local`, and any non-production environment keep the placeholder and
  start normally; explicitly configured test secrets are unaffected.
- `production` and `staging` are treated the same, matching the existing `is_production`
  contract.
- `backend/.env.example` now documents generating a 32+ character secret with
  `python -c "import secrets; print(secrets.token_urlsafe(48))"` and warns that the checked-in
  value is a development-only placeholder. `backend/.env` was not modified and no real secret
  was added anywhere.

## 3. B3 partial — auth-token dedupe keys

### 3.1 Format

`backend/app/core/security.py` adds:

```text
auth_token_dedupe_key(purpose, user_id, token)
    -> "<purpose>:<sha256(purpose:user_id:token)>"
```

- `purpose` must match `^[a-z][a-z0-9_]*$`, so it cannot contain the `:` separator and the
  preimage is unambiguous.
- `user_id` is normalised with `uuid.UUID(...)` to its canonical lowercase string; string and
  UUID inputs produce the same key.
- `token` must be a non-empty string with no leading/trailing whitespace.
- Invalid input raises `ValueError` with a value-free message.
- The digest is plain SHA-256 over the UTF-8 preimage. Authentication tokens are generated by
  `secrets.token_urlsafe(48)` and therefore have high entropy; the digest is not reversible and
  is not a password hash.

### 3.2 Call sites updated

| File | Line | Purpose |
|---|---|---|
| `backend/app/api/v1/auth.py` | forgotten-password flow | `auth_token_dedupe_key("password_reset", user.id, token)` |
| `backend/app/api/v1/auth.py` | resend-verification flow | `auth_token_dedupe_key("email_verification", user.id, token)` |

The message bodies, token generation, token hashing, 30-minute expiry, and delivery behaviour
are unchanged. The two purposes include the purpose slug in both the prefix and the digest, so
the same token/user produces different keys.

### 3.3 What is still exposed / unfixed

- The raw token remains in `notification_outbox.body` because the email link must contain it.
  This slice does not change delivery, so any principal that can read the outbox row can still
  read the token until the row is scrubbed.
- Existing outbox rows written before this slice still have raw tokens in `dedupe_key`. There
  is no migration or backfill in this slice.
- No expiry gate at delivery, no claim/`SKIP LOCKED`, no body scrub, no sanitized-error review,
  no restart-safe cleanup, and no worker visibility path.
- Therefore **B3 is `PARTIALLY REMEDIATED`**, not fixed. Do not describe auth-email handling as
  secure.

## 4. Platform and worker work — documented, not implemented

### 4.1 Platform authorization (blocked)

Required before any implementation:

1. Compare (a) a separate `clinicflow_platform` LOGIN role + `PLATFORM_DATABASE_URL` used only
   by platform dependencies, with (b) a privileged identity-authority function that does not
   accept caller-settable identity. Document ownership, grants, RLS interaction, and abuse
   cases for the selected option.
2. Revoke platform-function `EXECUTE` from `clinicflow_rls_runtime`/`clinicflow_app` only after
   the replacement path exists and is verified under the restricted runtime role.
3. Add direct-SQL negative tests (no context, forged user GUC, forged clinic GUC, ordinary
   roles, legitimate admin) and catalog assertions. These are **blocked acceptance criteria**,
   not passing tests. They are deliberately not added as strict `xfail` in this slice.

### 4.2 Worker/outbox (blocked)

Future work requires explicit approval for a schema migration, a dedicated least-privileged
worker role, and definer claim/complete/expire functions:

- `payload_expires_at` populated from `auth_tokens.expires_at`; deliveries must refuse tokens
  after their actual 30-minute expiry.
- A 45-minute cleanup backstop may delete/expire abandoned rows; it must never extend delivery
  permission beyond 30 minutes.
- Concurrency-safe claim (`FOR UPDATE SKIP LOCKED` + `claim_id`/`claimed_at`), `sending` and
  `expired` states, sanitized errors, same-transaction body scrub on terminal success/failure,
  restart-safe sweep, and worker DSN with zero table grants.
- Tests for expiry, duplicate enqueue, concurrent claims, worker restart, retry, cleanup, and
  transaction rollback. All are currently **BLOCKED**.

## 5. Changed files

| File | Change |
|---|---|
| `backend/app/core/config.py` | Secret constants, constructor guard, `validate_startup_secret()` |
| `backend/app/main.py` | Guard call first in `create_app()`; import/line-length formatting only |
| `backend/app/core/security.py` | `_PURPOSE_PATTERN`, `auth_token_dedupe_key()` |
| `backend/app/api/v1/auth.py` | Import helper; two dedupe-key call sites |
| `backend/.env.example` | Production secret guidance comments; placeholder unchanged |
| `backend/tests/test_startup_secret.py` | New 23-case SR-01 suite (unit + process smoke) |
| `backend/tests/test_auth_dedupe.py` | New 22-case dedupe-helper suite |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | This record |
| `docs/roadmap/CLINICFLOW_STATUS.md` | Slice A1 status, next action, artifact |

No migration, schema, role, grant, revoke, or RLS policy was created or modified. R9–R14 are
untouched.

## 6. Commands and actual outcomes

### 6.1 Lint

```powershell
cd backend
python -m ruff check app/core/config.py app/core/security.py app/main.py app/api/v1/auth.py tests/test_startup_secret.py tests/test_auth_dedupe.py
```

Result: `All checks passed!`

### 6.2 New unit tests (no DB fixture)

These tests do not need the database, so they were first executed standalone with
`--noconftest`, pinned to the disposable host/port, and with `DATABASE_URL` set to the
restricted role. The same 45 tests also passed inside the full DB-backed run (§6.3).

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://clinicflow_test_admin:test@127.0.0.1:55432/clinicflow_rls_test'
$env:TEST_RUNTIME_DATABASE_URL='postgresql+psycopg://clinicflow_rls_runtime:test@127.0.0.1:55432/clinicflow_rls_test'
$env:DATABASE_URL='postgresql+psycopg://clinicflow_rls_runtime:test@127.0.0.1:55432/clinicflow_rls_test'
$env:ENVIRONMENT='test'
$env:SECRET_KEY='test-secret-key-not-used-in-production'
python -m pytest --noconftest tests/test_startup_secret.py tests/test_auth_dedupe.py -p no:cacheprovider
```

Result: `45 passed in 3.66s`. Re-run under the standard DB-backed harness
(`python -m pytest tests/test_startup_secret.py tests/test_auth_dedupe.py -p no:cacheprovider`):
`45 passed in 19.33s`.

Coverage includes: production/staging placeholder, missing, empty, whitespace, 31-character
and 32+ character secrets; non-production compatibility; exception text free of the supplied
secret; `create_app()` calling the guard; a subprocess `import app.main` failing non-zero with
an unsafe secret and not printing it; deterministic/different-token/different-purpose/
different-user keys; raw-token absence; documented format; UUID normalisation; invalid input.

### 6.3 Standard DB-backed harness — completed

Docker was started after the initial unit-only run. The target was confirmed from the Docker
mapping, not from `inet_server_port()` alone:

```text
docker port clinicflow-rls-test
5432/tcp -> 127.0.0.1:55432
```

Inside the container `inet_server_port()` reports `5432` (the container port); the host target
used by every command is the mapped `127.0.0.1:55432`. The pre-run head was `d9c2e4b17f60`.

Full suite:

```powershell
python -m pytest tests -p no:cacheprovider --tb=short -rf
```

Result: **166 passed, 11 failed, 49 skipped, 1 xfailed in 33.61s**.

Targeted security/regression subset:

```powershell
python -m pytest tests/test_startup_secret.py tests/test_auth_dedupe.py tests/test_startup.py `
  tests/test_stage4_http.py tests/test_stage4_functions.py tests/test_rls_migration.py `
  tests/test_request_context.py tests/test_authorization_escalation.py `
  tests/test_rls_corrections.py -p no:cacheprovider --tb=short -rf
```

Result: **147 passed, 35 skipped, 1 xfailed in 46.41s**. The two new files alone, under the
same harness, produced **45 passed in 19.33s**.

The 11 full-suite failures are all outside this slice's changed code and were already known:

| Count | Test(s) | Cause | Disposition |
|---|---|---|---|
| 4 | `test_api.py` booking/payment/queue/reschedule/public-booking | `idempotency_keys` rejects the `booking:<clinic>` scope under RLS (`InsufficientPrivilege`) | Deferred: reviewed policy/function change required |
| 1 | `test_api.py::test_roles_and_tenant_isolation` | `NameError: name 'ForbiddenError' is not defined` at `backend/app/api/v1/billing.py:40` | Separately tracked defect; not authorised in A1 |
| 2 | `test_idempotency.py` duplicate/conflict cases | 201 instead of 409; idempotency behaviour under the current RLS/scope path | Pre-existing; unrelated to A1 |
| 1 | `test_rate_limit.py::test_health_check_bypasses_rate_limit` | 404 for the test's health path | Pre-existing harness/path mismatch |
| 3 | `test_security.py` clinic-switching/cross-clinic/patient-filter | `StopIteration` on the Lakeside fixture data assumptions | Stage 6 data-assumption fixes |

The harness session fixture dropped/recreated `clinicflow_rls_test` and applied the existing
migrations to head. That is the suite's normal baseline; no migration file was added or changed
and the head remained `d9c2e4b17f60` before and after. Post-run catalog check:

```text
head=d9c2e4b17f60
clinicflow_app|login=false|super=false|bypass=false|inherit=true
clinicflow_definer|login=false|super=false|bypass=true|inherit=false
clinicflow_rls_runtime|login=true|super=false|bypass=false|inherit=false
runtime_member_of_app=true
definer_members=0
policies=30
```

No host connection to port 5432 was made; only the mapped `127.0.0.1:55432` target was used.
Direct-SQL forged-GUC negative tests remain **BLOCKED** acceptance criteria and were not added
as `xfail`. Migration upgrade/rollback/re-upgrade remains **NOT RUN** because no migration was
implemented.

## 7. Implemented vs verified

| Item | Implemented | Verified |
|---|---|---|
| SR-01 validator + startup call | Yes | Unit/process tests; lint; passed in the DB-backed harness |
| B3 digest helper + two call sites | Yes | Unit tests; lint; passed in the DB-backed harness |
| B3 end-to-end email/outbox behaviour | No | Not attempted |
| Platform authorization fix | No (docs only) | No; direct-SQL forged-GUC tests remain blocked |
| Worker visibility/claim/scrub | No (docs only) | No |
| Stage 2/3 regressions | No code change | **PARTIAL**: targeted subset 147 passed; 11 pre-existing full-suite failures documented in §6.3 |
| Stage 4a HTTP/function tests | No code change | **PASS** in the targeted subset |
| Migration/role/grant/policy changes | None | Head re-queried before/after: `d9c2e4b17f60`; roles, memberships, and policy count unchanged |

## 8. Remaining risks and deferred grants

1. **Platform GUC forgery (OPEN, P0):** direct SQL as `clinicflow_rls_runtime` can set
   `app.current_user_id`/`app.current_clinic_id`, pass `assert_platform_admin()`, and read
   across tenants. Platform functions and RLS are not safe against this until SR-02 is approved
   and implemented.
2. **`audit_isolation` coupling (OPEN):** it reads `platform_admins` directly and its
   `WITH CHECK` lacks the null-clinic guard. R14 stays deferred.
3. **R9–R13 (DEFERRED):** no replacement path implemented/verified under the runtime role.
4. **R14 (DEFERRED):** unchanged.
5. **Outbox body (OPEN):** raw authentication tokens still live in `body`; old rows also keep
   raw tokens in `dedupe_key`.
6. **Worker (OPEN):** zero visibility, no expiry gate, no concurrency-safe claim, no scrub, no
   cleanup, development-only email sink.
7. **Registration/reset/verification (BLOCKED):** registration fails beyond F3; reset/verification
   need the outbox/auth remediation. The forgot-password path also runs without user context,
   so the user lookup is expected to return no row; do not describe these flows as working.
8. **Anonymous booking (BLOCKED):** `idempotency_keys` rejects the application's `booking:<clinic>`
   scope because the Stage 3 policy accepts only `user:`, `clinic:`, and `global`. The smallest
   safe application-only design is to reuse the audited `clinic:<clinic>` scope with a namespaced
   `booking:<key>` key; both authenticated and public booking already set the clinic GUC after
   validating membership/public clinic. No policy change is required, but this was not
   implemented in the Slice A1 task.
9. **`ForbiddenError` imports (CONFIRMED, PARTIALLY FIXED):** the original report was accurate.
   `app/api/v1/billing.py` raised `ForbiddenError` without importing it; a one-line import fix and
   a focused regression test were added on 2026-10-29 (see §10). The same missing import remains
   in `app/api/v1/clinic.py` and `app/api/v1/queue.py`; those were left unchanged because they
   were outside the authorised billing fix.
10. **`FileEmailSender` (OPEN):** still the only sender, and it writes message bodies to disk.

## 9. Approval boundaries

This slice stops here. Not applied, not authorised by this slice:

- Any `clinicflow_platform` role, alternate platform DSN, function signature change, or
  `EXECUTE` revoke.
- Any `audit_isolation`/R14 change, or any R9–R13 revoke.
- Any outbox schema migration, status enum change, worker role, table grant, or claim function.
- Any worker rewrite, expiry/scrub implementation, or cleanup job.
- Any deployment, secret rotation, commit, or push.

Before any of the above: obtain explicit approval, then implement with catalog assertions and
runtime-role negative tests, and only then update the gate. **G2 remains `PARTIAL`.**

## 10. Follow-up: billing `NameError` and booking-scope diagnosis (2026-10-29)

This follow-up did **not** change any migration, role, grant, revoke, RLS policy, definer
function, or ownership. Migration head stayed `d9c2e4b17f60`; the policy count stayed `30`; no
`booking:%` rows exist because every attempted insert was rejected.

### 10.1 Task A — billing authorization fix (IMPLEMENTED / VERIFIED)

- Root cause: `backend/app/api/v1/billing.py:40` raised `ForbiddenError` while the module imported
  only `ConflictError`-family classes through other modules. Any caller that reached the billing
  role guard with a disallowed role got `NameError` instead of `403 FORBIDDEN`.
- Fix: added `from app.core.errors import ForbiddenError`; no logic change. The pre-existing
  101-character assignment at the guard construction site was wrapped only to keep `ruff` clean.
- Focused regression test: `backend/tests/test_billing_auth.py` (4 cases) asserts the guard raises
  the project `ForbiddenError` with status 403/code `FORBIDDEN`, allows admin/receptionist, and
  resolves `billing.ForbiddenError` to the project class.
- Result: `4 passed in 17.81s` under the standard DB-backed harness; `ruff check` clean.
- Adjacent latent defects found, **not changed**: `app/api/v1/clinic.py:50,62` and
  `app/api/v1/queue.py:27` raise the same unimported name. After the billing fix,
  `test_api.py::test_roles_and_tenant_isolation` progresses past the billing 403 and now fails at
  `clinic.py:50`.

### 10.2 Task B — booking idempotency under RLS (DIAGNOSED; IMPLEMENTED IN §11.2)

`create_booking` reads and writes `IdempotencyKey` with `scope = f"booking:{clinic.id}"`
(`app/services/booking.py:191-195,320-330`). The Stage 3 `idempotency_scope` policy
(`alembic/versions/ec102d445fbc_enable_rls_policies.py:541-557`) permits only
`user:<current_user_id>`, `clinic:<current_clinic_id>`, and `global`. `booking:<clinic>` matches no
branch, so the INSERT fails `WITH CHECK` with SQLSTATE `42501`:
`new row violates row-level security policy for table "idempotency_keys"`.

Authenticated booking already has both GUCs (`resolve_clinic` validates membership and sets the
clinic); public booking also sets `app.current_clinic_id` in `get_public_clinic` after resolving an
active clinic. The prefix, not missing context, is the defect.

Smallest safe design (proposal only): reuse the audited clinic scope — read/write with
`scope = f"clinic:{clinic.id}"` and `key = f"booking:{caller_key}"`. The policy then enforces
`scope = 'clinic:' || current_clinic_id`, so a caller can only use the clinic validated for that
transaction; the key prefix avoids collisions with other clinic-scoped idempotency records.
No migration/function/grant change is needed. A `booking:` policy branch would also work but is a
DB change and is not recommended while the application-only option exists. Direct-SQL GUC forgery
remains the separate platform trust-boundary issue documented in §4.1. The implemented version in
§11.2 keeps the clinic scope but hashes the caller key (`booking:<sha256>`) so the stored key stays
within `String(120)`.

### 10.3 Task C — remaining failure classification

| Failure | Classification | Evidence |
|---|---|---|
| `test_idempotency_key_prevents_duplicate_creation` (201 vs 409) | Implementation gap | `/clinics/{id}/patients` never applies `idempotent_operation`; the `Idempotency-Key` header is ignored. First create returns 201, second identical create is rejected by duplicate handling as 409. |
| `test_idempotency_key_conflict_with_different_params` (201 vs 409) | Implementation gap | Same unused middleware; different payload creates a second patient (201) instead of a cached-key conflict (409). |
| `test_health_check_bypasses_rate_limit` (404) | Endpoint mismatch | `/api/v1/health` exists; the test also calls `/api/v1/ready`, which is not routed (the rate limiter exempts it, but no handler exists). |
| Three Lakeside `StopIteration` failures | Fixture assumption | `db_owner` is built from `owner@sunrise.demo`, whose only active membership is Sunrise; the Lakeside clinic belongs to `owner@lakeside.demo`. `next(...)` without a default raises before the later `if not lakeside_id: skip`. |

### 10.4 Commands and actual results

```powershell
python -m pytest tests/test_billing_auth.py -p no:cacheprovider --tb=short -v
# 4 passed in 17.81s

python -m ruff check app/api/v1/billing.py tests/test_billing_auth.py
# All checks passed!

python -m pytest tests -p no:cacheprovider --tb=no -rf
# 11 failed, 170 passed, 49 skipped, 1 xfailed in 59.90s
```

The 11 failures are the four booking-family RLS failures, the `clinic.py` `NameError`, the two
unwired-idempotency failures, the missing `/ready` route, and the three Lakeside fixture failures.
Post-run: `head=d9c2e4b17f60`, `policies=30`, `runtime_member_of_app=true`, `definer_members=0`,
`booking_keys=0`. No host connection to port 5432 was made.

## 11. Follow-up: guard imports, booking idempotency, Lakeside fixtures (2026-10-30)

This follow-up changed application code and tests only. **No** migration, schema, role, grant,
revoke, RLS policy, `SECURITY DEFINER`, ownership, or platform-authorization change was made.
Migration head stayed `d9c2e4b17f60`; the policy count stayed `30`;
`runtime_member_of_app=true`; `definer_members=0`; `booking:%` rows stayed `0`.

### 11.1 Task 1 — remaining `ForbiddenError` imports (IMPLEMENTED / VERIFIED)

- Root cause: `backend/app/api/v1/clinic.py:50,62` and `backend/app/api/v1/queue.py:27` raised
  `ForbiddenError` without importing it. A disallowed role produced `NameError`/500 instead of
  `403 FORBIDDEN`.
- Fix: added `from app.core.errors import ForbiddenError` to both modules. In `queue.py` the
  now-unused `require_roles` import was removed; in `clinic.py` one pre-existing over-long
  `list_branches` signature was wrapped to keep `ruff` clean. No guard logic or allowed-role set
  changed.
- Regression coverage: `backend/tests/test_authorization_guards.py` (12 cases) asserts:
  both modules resolve the project `ForbiddenError`; the clinic admin/staff-view/queue guards reject
  a patient with `403 FORBIDDEN`; the clinic staff-view guard allows admin/receptionist/doctor; a
  patient receives HTTP 403 (not 500/`NameError`) from `PATCH /clinics/{id}` and
  `GET /clinics/{id}/queue`; an owner can still `PATCH /clinics/{id}` and a receptionist can still
  read the queue.
- Result: part of `16 passed in 9.55s` together with the Task 2 tests; `ruff check` clean.

### 11.2 Task 2 — booking idempotency application-only fix (IMPLEMENTED / VERIFIED)

- Before: `create_booking` read/wrote `scope = f"booking:{clinic.id}"`, which the
  `idempotency_scope` policy rejects (`42501 new row violates row-level security policy`).
- After: two small helpers in `app/services/booking.py`:
  - `_booking_idempotency_scope(clinic)` → `clinic:<clinic-id>` (43 chars, fits `String(80)`);
  - `_booking_idempotency_key(key)` → `booking:<sha256(caller-key)>` (72 chars, fits
    `String(120)` even when the caller supplies the schema maximum of 120 characters).
  Lookup and insert both use the same helpers, so replay semantics are unchanged. The existing
  `UniqueConstraint("scope", "key")` still provides the final duplicate guard. No migration,
  policy, grant, role, or definer change is needed: authenticated booking already sets the clinic
  GUC in `resolve_clinic`, and public booking sets it in `get_public_clinic` after resolving an
  active clinic.
- Regression coverage: `backend/tests/test_booking_idempotency.py` (4 cases):
  1. authenticated replay with a 120-character key returns the same appointment and leaves one row;
  2. reusing a key with a different patient payload returns `409`/`IDEMPOTENCY_MISMATCH`;
  3. public booking replay returns the same appointment and leaves one row;
  4. the same caller key in Sunrise and Lakeside creates two appointments in different clinics,
     stores two rows (`clinic:<sunrise>`/`clinic:<lakeside>`) with the same hashed key, and the
     runtime role sees only the row matching its clinic GUC.
- Result: part of `16 passed in 9.55s`; `ruff check` clean.
- Production rollout note: any pre-existing `booking:%` rows (none in the disposable database)
  would no longer be found by the new lookup, so a deploy that must preserve historical replay
  behaviour would need a separately approved backfill. `booking:%` keys are not created by the new
  code. A concurrent same-key race can still reach the unique constraint (pre-existing behaviour)
  and is not addressed in this slice.

### 11.3 Task 3 — Lakeside isolation fixtures (IMPLEMENTED / VERIFIED)

- Root cause: `db_owner` is built from `owner@sunrise.demo`, whose only active membership is
  Sunrise; the Lakeside clinic belongs to `owner@lakeside.demo`. The old `next(...)` calls raised
  `StopIteration` before the later `if not lakeside_id: pytest.skip(...)` could run.
- Fix: added a `db_lakeside_owner` fixture in `backend/tests/conftest.py` that resolves
  `owner@lakeside.demo` and its active memberships. The three tests now inject that fixture and
  obtain the Lakeside clinic/user explicitly. No test is skipped and the negative cross-clinic
  checks are preserved and strengthened:
  - clinic switching asserts the two tenant ids differ and both contexts see seeded patients;
  - cross-clinic update still asserts zero rows changed;
  - application filtering asserts the current clinic's patients are visible and the other
    clinic's are not.
- The duplicated `TestAppointmentConflictPrevention` class was removed and the blind
  `pytest.raises(Exception)` was narrowed to `pytest.raises(IntegrityError)` for `ruff` cleanliness
  without changing the exclusion-constraint assertion.
- Results: each test individually `1 passed` (7.12s / 7.07s / 7.97s); the three together
  `3 passed in 7.08s`; the whole `tests/test_security.py` file `12 passed`.

### 11.4 Task 4 — diagnosis only (NO CHANGES)

- **Patient `Idempotency-Key` (2 failures):** `/clinics/{id}/patients` never reads the
  `Idempotency-Key` header and `app/core/idempotency.py::idempotent_operation` is not applied to
  any route. The first test's second identical create is rejected by `PATIENT_EXISTS` (409), so the
  two status codes differ; the second test's different payload creates a second patient (201)
  because no key is consulted. This is an implementation gap relative to the tests' intent.
  Proposal (not approved, not implemented): add an explicit idempotency dependency/service for
  patient creation using the existing `IdempotencyKey` model with an audited `user:` or `clinic:`
  scope, or intentionally change the tests to match the product decision.
- **`/api/v1/ready` (1 failure):** `app/api/v1/health.py` registers only `/health`; no `/ready`
  handler exists. The rate limiter is not the cause, and it is disabled outside production
  (`app/main.py:61`). Proposal: add a readiness endpoint that checks the database/migration state,
  or update the test if readiness is out of scope. Not implemented.
- No middleware, route, or unrelated behaviour was changed.

### 11.5 Commands and actual results

```powershell
# Baseline reproduced before changes
python -m pytest
# 11 failed, 170 passed, 49 skipped, 1 xfailed in 59.90s

# New focused tests (guard imports + booking idempotency)
python -m pytest tests/test_authorization_guards.py tests/test_booking_idempotency.py
# 16 passed in 9.55s

# Lakeside tests individually, then together
python -m pytest "tests/test_security.py::TestRealRLSEnforcement::test_rls_clinic_switching"
# 1 passed in 7.12s
python -m pytest "tests/test_security.py::TestRealRLSEnforcement::test_rls_prevents_cross_clinic_updates"
# 1 passed in 7.07s
python -m pytest "tests/test_security.py::TestApplicationLevelIsolation::test_app_filters_patients_by_clinic"
# 1 passed in 7.97s
python -m pytest <the three test ids>
# 3 passed in 7.08s
python -m pytest tests/test_security.py
# 12 passed in 7.27s

# Existing regression subset (booking/API, patient idempotency, rate-limit)
python -m pytest tests/test_api.py tests/test_idempotency.py tests/test_rate_limit.py
# 3 failed, 15 passed in 13.24s
# only the two unwired patient-key cases and the absent /ready route remain

# Lint
python -m ruff check app/api/v1/clinic.py app/api/v1/queue.py app/services/booking.py `
  tests/conftest.py tests/test_security.py tests/test_authorization_guards.py `
  tests/test_booking_idempotency.py
# All checks passed!

# Full suite, once at the end
python -m pytest
# 3 failed, 194 passed, 49 skipped, 1 xfailed in 27.84s
```

The pytest session fixture dropped/recreated `clinicflow_rls_test` and applied the existing
migrations before each run; no migration file was added or changed. Post-run catalog check:

```text
head=d9c2e4b17f60
policies=30
runtime_member_of_app=true
definer_members=0
booking_scope_rows=0
```

No host connection to port 5432 was made; only the mapped `127.0.0.1:55432` target was used.
The remaining three failures are diagnosed in §11.4 and were deliberately not modified. Direct-SQL
forged-GUC negative tests, platform authorization, B3/outbox, R9–R14, and Stage 4b/4c remain
blocked/deferred. **G2 remains `PARTIAL`.**

## 12. Slice A2 — patient idempotency + readiness (IMPLEMENTED / VERIFIED)

**Date:** 2026-10-30
**Authorised scope:** wire the existing `Idempotency-Key` header on patient creation and add
`/api/v1/ready`; tests and documentation only. No schema, migration, policy, role, grant/revoke,
`SECURITY DEFINER`, deployment, commit, or push was performed. **G2 remains `PARTIAL`.**

### 12.1 Root causes

- `backend/app/api/v1/catalog.py::create_patient_record` never read `Idempotency-Key`. The
  first retry with the same payload reached `find_patient` and returned `409 PATIENT_EXISTS`
  instead of replaying the original `201`; a retry with a different payload created a second
  patient. This is why the two baseline patient-idempotency tests failed.
- `backend/app/core/idempotency.py::idempotent_operation` is not applied to any route and is not
  safe to apply: it wraps a synchronous callable, derives scope from request data instead of the
  verified RLS context, and decodes JSONB responses itself. It was left untouched and unused.
- `backend/app/api/v1/health.py` registered only `/health`; `/api/v1/ready` returned `404`.
- `RateLimitMiddleware` did not match either Starlette middleware contract
  (`__init__(default_limits)` plus `async __call__(request, call_next)` instead of
  `__init__(app, ...)` plus `dispatch(request, call_next)`). It is only registered in production,
  so the test suite never instantiated it. It was fixed while verifying the intended
  health/readiness bypass.

### 12.2 Patient creation idempotency

New module `backend/app/services/idempotency.py`, used only by
`POST /api/v1/clinics/{clinic_id}/patients`:

- **Key validation:** absent header → existing behaviour; otherwise the value is stripped and must
  be 1–120 characters with no control characters. Blank, over-long, and malformed values raise the
  project's `422 VALIDATION_ERROR` shape without touching the database.
- **Scope:** `user:<user-id>` (41 characters), derived from the token-backed `ClinicContext`, so the
  existing `idempotency_scope` RLS policy is satisfied without change.
- **Storage key:** `patient:<clinic-id>:<sha256(caller-key)>` (109 characters). The clinic id is
  part of the key, so the same caller key cannot address another clinic's cached response.
- **Request fingerprint:** SHA-256 of a canonical JSON object containing the normalised persisted
  fields (`full_name`, `phone`, `email`, `date_of_birth`, `gender`, `address`).
- **Reservation:** expired rows for the same slot are deleted, then
  `INSERT ... ON CONFLICT (scope, key) DO NOTHING RETURNING id` is executed.
  - reservation acquired → execute the business write;
  - existing row with the same fingerprint and a cached response → return the cached `201` body
    (verified against the stored `clinic_id` before returning);
  - existing row with a different fingerprint → `409 IDEMPOTENCY_MISMATCH`;
  - existing row with no cached response → `409 IDEMPOTENCY_IN_PROGRESS`;
  - a conflicting row that is not visible under RLS → `409 IDEMPOTENCY_CONFLICT` (fail closed).
- **Atomicity:** reservation, patient row, audit row, response update, and commit all occur in the
  request transaction. Any exception rolls back the reservation, so this path cannot leave a stale
  in-progress row. A duplicate `PATIENT_EXISTS` also rolls back the reservation, leaving the key
  reusable for another payload.
- **Replay ordering:** replay is checked before the duplicate scan so a retry succeeds even though
  the first attempt's patient now exists.
- **Missing header:** unchanged (`201`, and a second identical request still returns
  `409 PATIENT_EXISTS`).

**Concurrency:** the unique `(scope, key)` constraint is the serialisation point. A second request
with the same slot blocks on the insert until the first commits, then reads the committed row and
replays it (or returns `409`). If the first transaction rolls back, the second acquires the
reservation itself. The DB-backed two-thread test in §12.4 exercises this path.

**No new policy or schema:** the design reuses the existing table, `String(80)`/`String(120)`
columns, unique constraint, TTL convention (24 hours, matching booking), and the
`user:`/`clinic:`/`global` policy. Nothing in the RLS surface was weakened.

### 12.3 Readiness endpoint and rate limiting

- `/api/v1/health` is unchanged: process liveness plus a database ping, with `database` and
  `environment` fields.
- `/api/v1/ready` is new and is deliberately separate:
  - requires `SELECT 1` **and** a populated `alembic_version` row;
  - `200 {"status":"ready","checks":{"database":"ok","schema":"ok"}}` on success;
  - `503 {"status":"not_ready","checks":{...}}` when the database is unavailable or the schema is
    not initialised;
  - the response contains no migration identifier, DSN, SQL, exception text, or configuration.
    Failures are logged server-side with only the exception type.
- The readiness query runs on the request-scoped session without RLS context; the runtime role
  already has `SELECT` on `alembic_version` (verified). No grant was changed.
- Deployment fit: the project runs one API container and one PostgreSQL container with a
  `pg_isready` healthcheck. Readiness is safe for an orchestrator or reverse proxy to consume and
  does not change the compose/deployment files. It intentionally does **not** compare against a
  hard-coded Alembic head, so a future migration does not require an application code change.
- `RateLimitMiddleware` now subclasses `BaseHTTPMiddleware`, accepts the wrapped `app`, and
  implements `dispatch`. `/api/v1/health` and `/api/v1/ready` remain exempt, as intended; other
  paths still receive the configured limit. A sub-application test proves construction, bypass,
  `X-RateLimit-*` headers, and `429`/`Retry-After` behaviour.

### 12.4 Tests and actual commands

All runs were sequential against the disposable PostgreSQL at `127.0.0.1:55432`; the session
fixture dropped/recreated `clinicflow_rls_test` and applied the existing migrations. No mocked
database path is used for the idempotency or readiness success/failure assertions; only the
simulated DB/schema outage uses a dependency override.

```powershell
# Focused patient idempotency (new file + strengthened baseline file)
python -m pytest tests/test_patient_idempotency.py tests/test_idempotency.py
# 15 passed in 10.19s

# Focused readiness and rate-limit middleware wiring
python -m pytest tests/test_readiness.py tests/test_rate_limit_middleware.py
# 5 passed in 7.47s

# Relevant API/security regressions
python -m pytest tests/test_api.py tests/test_idempotency.py tests/test_rate_limit.py `
  tests/test_booking_idempotency.py tests/test_security.py `
  tests/test_authorization_guards.py tests/test_request_context.py tests/test_stage4_http.py
# 55 passed, 21 skipped in 16.65s

# Lint on every changed Python file
python -m ruff check app/services/idempotency.py app/api/v1/catalog.py `
  app/api/v1/health.py app/schemas/common.py app/core/rate_limit.py `
  tests/test_patient_idempotency.py tests/test_readiness.py `
  tests/test_rate_limit_middleware.py tests/test_idempotency.py tests/test_stage4_http.py
# All checks passed!

# Full suite, once at the end, sequentially
python -m pytest
# 213 passed, 49 skipped, 1 xfailed in 31.79s
```

The previous baseline was `194 passed, 3 failed, 49 skipped, 1 xfailed`; the three baseline
failures (two patient-key cases and the absent `/ready`) now pass, and the new focused coverage
adds 16 passing cases. Skips remain the pre-existing platform/worker/Stage 4b/4c set; the xfail is
the pre-existing strict `clinics` platform-branch expectation.

Post-run database/catalog state:

```text
head=d9c2e4b17f60            # identical before and after every run; no migration added
policies=30                  # unchanged
runtime_member_of_app=true   # unchanged
definer_members=0            # unchanged
max_scope_len=43             # clinic:<uuid>; user:<uuid> is 41
max_key_len=109              # patient:<uuid>:<sha256>
patient_rows_without_response=0
patient_scopes_invalid=0
```

### 12.5 Remaining risks / deferred work

1. `backend/app/core/idempotency.py` is still present, unused, and unsafe (synchronous wrapper,
   request-derived scope, JSONB decoding). It should be deleted or formally deprecated under a
   separate approval; no route uses it after this slice.
2. The in-memory rate limiter is per process. Multi-instance deployments do not share counters, and
   the bypass is path-based. Moving to Redis/distributed limiting remains deferred.
3. Readiness proves connectivity plus a non-empty `alembic_version`, not equality with the expected
   head. A partially applied migration with a non-empty version row could still report ready.
4. Expired idempotency rows are only removed when the same `(scope, key)` slot is retried; there is
   no sweep job. Storage growth and worker-based cleanup remain deferred/blocked.
5. Replay returns the cached `201` for up to 24 hours even if the patient was later deactivated or
   deleted. This is standard idempotency behaviour but should be documented for API consumers.
6. Per-user scope isolates staff members from each other: two users may reuse the same key to create
   two patients. This is a deliberate isolation property, not a global dedupe guarantee.
7. Direct-SQL GUC forgery, platform authorization, B3/outbox, R9–R14, FORCE RLS, and Stage 4b/4c
   remain blocked/deferred. Runtime-role de-privileging is now **partially** addressed: Phase 0
   item 0.4 removed `CREATEROLE`/`CREATEDB` from `clinicflow_rls_runtime` (§13), but the full
   runtime/trusted-context programme is not complete. **G2 remains `PARTIAL`.**

---

## 13. SR-02 Phase 0, slice 0A — runtime login role hardening (0.4)

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0A.md`.

### 13.1 Scope

Authorised change: `clinicflow_rls_runtime` becomes `NOSUPERUSER`, `NOCREATEROLE`,
`NOCREATEDB`, `NOBYPASSRLS`. Nothing else in Phase 0 was touched.

Explicitly unchanged: `rolinherit`, the `clinicflow_rls_runtime -> clinicflow_app` membership
(including its `INHERIT` option), table/function grants, schema/database privileges, ownership,
all 30 RLS policies, `audit_isolation`, `platform_admin_read_self`, `platform_admins` grants,
F1/F12–F15 grants, `auth_sessions` grants, the guard trigger, and `SECURITY DEFINER` ownership.

### 13.2 Why the attributes were removable

Baseline inspection confirmed that the test bootstrap (`tests/conftest.py`) and Alembic both
connect with `clinicflow_test_admin` (SUPERUSER) via `TEST_DATABASE_URL` /
`DATABASE_MIGRATION_URL`. The runtime role performs no DDL at application runtime and owns no
relations. `CREATE DATABASE`/`DROP DATABASE` in the harness and the Stage 4a probe all run as the
admin role. No dependency on runtime `CREATEROLE`/`CREATEDB` exists.

### 13.3 Migration

| Field | Value |
|---|---|
| Revision | `b1d4f6a90c72` (`sr02_phase0_0a_harden_runtime_role`) |
| Down revision | `d9c2e4b17f60` |
| Head before | `d9c2e4b17f60` |
| Head after | `b1d4f6a90c72` |
| Upgrade | `ALTER ROLE <runtime> NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS` plus a post-check |
| Downgrade | `ALTER ROLE <runtime> NOSUPERUSER CREATEROLE CREATEDB NOBYPASSRLS` (only the two changed attributes are restored) |

The role is resolved from `DATABASE_RUNTIME_ROLE` (falling back to `clinicflow_rls_runtime`) and
validated; the migration raises rather than guessing if the role does not exist.

### 13.4 Verification summary

| Check | Result |
|---|---|
| Runtime `rolsuper` / `rolcreaterole` / `rolcreatedb` / `rolbypassrls` | all `false` |
| Runtime `rolcanlogin` / `rolinherit` | `true` / `false` (unchanged) |
| Runtime `CREATE ROLE` / `CREATE DATABASE` | both denied, SQLSTATE `42501` |
| Membership `clinicflow_rls_runtime -> clinicflow_app` | unchanged (`inherit_option=true`) |
| Table-grant counts | unchanged: DELETE 19, INSERT 25, SELECT 27, UPDATE 24 |
| Policies / RLS tables / forced | 30 / 26 / 0 (unchanged) |
| Effective tenant read (Sunrise owner context) | 24 patients, unchanged |
| Downgrade | restores `CREATEROLE`/`CREATEDB`; `SUPERUSER`/`BYPASSRLS` stay false |
| Focused tests | `test_sr02_phase0_0a.py`: 5 passed |
| Related subset | 68 passed, 21 skipped, 1 xfailed in 43.57s |
| Full suite | **218 passed, 49 skipped, 1 xfailed in 33.89s** |
| Ruff | clean on the changed Python files |

The full suite includes the Stage 4a probe, which downgrades to `b4e7c2a91d38` and re-upgrades to
head. Because role attributes are cluster-global, that probe temporarily restores
`CREATEROLE`/`CREATEDB`; it ends at head with the runtime role hardened again. Final state was
re-checked after the run.

### 13.5 Residual

This slice removes cluster-level DDL capability from the runtime login. It does **not** make the
database an authorization boundary for tenant data: a runtime SQL caller can still set
`app.current_clinic_id` and read that tenant's rows (SR-02 root cause). Phase 0 items 0.2–0.3 and
0.5–0.8 remain unimplemented and require separate approval (0.1 is addressed in §14). **G2 remains
`PARTIAL`.**

---

## 14. SR-02 Phase 0, slice 0.1 — audit and platform access cleanup (SR-02a + R14)

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0_1.md`.

### 14.1 Scope

Authorised change (decision brief §3.4.2): make `audit_isolation` clinic-only in both
`USING` and `WITH CHECK`, drop `platform_admin_read_self`, and revoke
`SELECT ON public.platform_admins` from `clinicflow_app`.

Explicitly unchanged: all other 29 policies, every other grant, all roles and memberships, F1/F11–F15
and their ownership, `auth_sessions`/`auth_tokens` grants, the guard trigger, RLS enable/force flags,
and the slice 0A runtime-role attributes.

### 14.2 Why this is safe

- Only `audit_isolation` referenced `platform_admins`; after the rewrite no policy does.
- `app.is_platform_admin()` (F11) and `app.assert_platform_admin()` (F12) are `SECURITY DEFINER`
  owned by `clinicflow_definer`, so revoking the caller's table grant does not affect them.
- Every runtime `write_audit()` call site passes a non-null clinic id (`billing.py`, `booking.py`,
  `queue.py`); F15 writes `audit_logs` as the definer. No runtime audit read endpoint exists.
- No runtime code selects `platform_admins` directly; the only references are the seed TRUNCATE
  list (`app/cli.py`, admin-only) and the ORM model. No application change was needed.

### 14.3 Migration

| Field | Value |
|---|---|
| Revision | `c2e8b47f1a63` (`sr02_phase0_01_audit_and_platform_cleanup`) |
| Down revision | `b1d4f6a90c72` |
| Head before | `b1d4f6a90c72` |
| Head after | `c2e8b47f1a63` |
| Upgrade | drop/recreate `audit_isolation` clinic-only; `REVOKE SELECT`; drop `platform_admin_read_self`; post-checks |
| Downgrade | restore the two original policy texts verbatim and `GRANT SELECT` |

### 14.4 Verification summary

| Check | Result |
|---|---|
| Policy count | 30 → **29** (measured, matching the approved change) |
| `audit_isolation` `USING` / `WITH CHECK` | identical clinic-only predicates with `IS NOT NULL` |
| `platform_admins` policies | none |
| `clinicflow_app` privileges on `platform_admins` | none (SELECT removed) |
| `clinicflow_app` SELECT-grant count | 27 → **26** (only `platform_admins` removed) |
| Legitimate clinic audit write/read | works under the runtime login |
| Null-clinic audit write | denied by RLS, including for a platform admin |
| Direct `platform_admins` read as runtime | denied, including with a platform GUC |
| F11/F12 | still behave (true/void for platform, false/42501 for owner) |
| Runtime role (slice 0A) | `SUPERUSER/CREATEROLE/CREATEDB/BYPASSRLS` all false |
| Focused 0.1 tests | 9 passed |
| Related subset | 116 passed, 1 xfailed in 47.41s |
| Full suite | **227 passed, 49 skipped, 1 xfailed in 81.42s** |
| Downgrade → re-upgrade | exact original state → hardened 0.1 state; 0A intact |

### 14.5 Residual

This closes the caller-side `platform_admins` UUID oracle and the platform branch of the audit
policy. It does **not** fix tenant-context forgery: a runtime SQL caller can still set
`app.current_clinic_id` and read that tenant's audit rows. That remains a Phase 1 objective.
Phase 0 items 0.2–0.3 were subsequently implemented in §15–§16; 0.5–0.8 remain
unimplemented and require separate approval.
**G2 remains `PARTIAL`.**

## 15. SR-02 Phase 0, slice 0.2 — dedicated platform credential (SR-02b)

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0_2.md`.

### 15.1 Scope

Authorised change (decision brief §3.4.3): create `clinicflow_platform` as a dedicated LOGIN
role, grant it `USAGE` on schema `app` and `EXECUTE` on F12–F15 only, revoke F12–F15 from
`clinicflow_app`, and route `/platform/*` through a separate engine built from
`DATABASE_PLATFORM_URL`. A missing DSN fails closed with `503 PLATFORM_UNAVAILABLE`; it never
falls back to the runtime credential.

Explicitly unchanged: all 29 policies, RLS enable/force flags (26 / 0), F11, F12–F15 definitions
and ownership, slice 0.1 audit/platform state, slice 0A runtime-role attributes,
`auth_sessions`/`auth_tokens`, the guard trigger, and every other role/grant/ownership.

### 15.2 Why this is safe

- `clinicflow_platform` receives no table, column, or sequence privileges. F12–F15 are
  `SECURITY DEFINER` owned by `clinicflow_definer`, so platform reporting works without giving the
  new credential direct data access.
- The runtime credential loses F12–F15 but keeps F11 (`app.is_platform_admin()`) because it is
  read-only and feeds the `/auth/me` UI flag. F11 is not an authorization boundary; F12 performs
  the assertion and F13–F15 independently return nothing for non-admins.
- Authentication remains on the runtime session; only the verified token identity is copied to
  `app.current_user_id` on the platform session. No client-supplied identity or clinic id is
  trusted.
- The role password is read only from `DATABASE_PLATFORM_PASSWORD` at migration time and applied
  through a transaction-local GUC plus server-side `format('%L')`; it never appears in the
  migration text, SQL string, logs, or error messages.
- Downgrade restores F12–F15 to `clinicflow_app` and sets the platform role `NOLOGIN` without
  dropping it, so live sessions are not invalidated and roll-forward stays clean.

### 15.3 Migration

| Field | Value |
|---|---|
| Revision | `d3a7f1c9b205` (`sr02_phase0_02_platform_credential`) |
| Down revision | `c2e8b47f1a63` |
| Head before | `c2e8b47f1a63` |
| Head after | `d3a7f1c9b205` |
| Upgrade | create/alter least-privilege role; optional password via GUC; `GRANT USAGE ON SCHEMA app`; `REVOKE ALL FROM PUBLIC` + grant F12–F15 to platform + revoke from app; post-checks |
| Downgrade | revoke platform F12–F15, grant them back to `clinicflow_app`, revoke schema `USAGE`, set `NOLOGIN`; post-checks |

### 15.4 Verification summary

| Check | Result |
|---|---|
| Head | `d3a7f1c9b205` (`alembic current` and `heads`) |
| Policies / RLS tables / forced | **29 / 26 / 0** (unchanged) |
| Platform role attributes | `(LOGIN, NOSUPERUSER, NOINHERIT, NOCREATEROLE, NOCREATEDB, NOBYPASSRLS)` |
| Platform memberships / `clinicflow_app` membership | **0 / none** |
| Platform schema privileges | `USAGE app=true`, `CREATE app=false` |
| Platform table / column grants | **0 / 0** |
| F11 effective ACL | app **true**, runtime **true**, platform **false** |
| F12–F15 effective ACL | app **false**, runtime **false**, platform **true** |
| Platform session `current_user` | `clinicflow_platform` |
| F12/F13–F15 as non-admin | denied / empty rows |
| Platform direct table read | denied (`42501`) |
| Runtime F12–F15 | denied (`42501` each) |
| `/platform/*` over HTTP | 200 for admin; 403 for non-admin; **503** without the platform DSN |
| Clinic routes / `/auth/me` | 200 on runtime credential, including with the platform DSN unset |
| Slice 0A / 0.1 state | intact; 0.1 audit policy clinic-only; no app `SELECT` on `platform_admins` |
| Focused 0.2 tests | **16 passed** |
| Related subset | **92 passed, 21 skipped, 1 xfailed** |
| Full suite | **244 passed, 49 skipped, 1 xfailed in 102.67s** |
| Downgrade → re-upgrade | exact pre-0.2 ACLs → approved 0.2 ACLs; identity stability preserved |
| Ruff `check` on changed files | **All checks passed** |

### 15.5 Residual

The credential split removes F12–F15 from the clinic runtime login, but it does **not**
authenticate the GUC identity. F11 still reads `app.current_user_id`, and any SQL caller on the
runtime connection can set that GUC (and `app.current_clinic_id`). F12–F15 re-check the
`platform_admins` row as the definer and therefore still deny a non-admin, but the context itself
is not trusted. Closing this is Phase 1 work. The platform DSN is a high-value secret and must
remain only in the deployment secret store; the revoke and the application routing switch must
deploy together. Treat downgrade as a security event. Phase 0 item 0.3 was subsequently
implemented in §16 and 0.5 in §17; 0.6–0.8 remain unimplemented and require separate
approval. **G2 remains `PARTIAL`.**

## 16. SR-02 Phase 0, slice 0.3 — dedicated authentication credential

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0_3.md`.

### 16.1 Scope

Authorised change (decision brief §3.4.4, blockers B1/B2/B4): create `clinicflow_auth` as a
dedicated LOGIN role, grant it `USAGE` on schema `app` and `EXECUTE` on F1
`app.auth_credential_for_login(text)` only, revoke F1 from `clinicflow_app`, and run the F1
lookup on a short-lived session built from `DATABASE_AUTH_URL`. A missing DSN fails closed with
`503 AUTH_UNAVAILABLE`; it never falls back to the runtime credential.

The complete login lifecycle was inspected before implementation. Only F1 returns password
hashes. F2 (login recording), F7 (refresh rotation), F8 (revocation), `user_by_id`, session
creation, `build_auth_response()` (memberships/clinics/doctors/patients), F11, `/auth/me`, and
clinic routes continue on the runtime credential because they need the tenant policies. Platform
routes continue on the platform credential. Moving more than F1 would require broad table grants
or policy changes outside this slice.

Explicitly unchanged: all 29 policies, RLS enable/force flags (26 / 0), F2/F7/F8 definitions and
grants, F11, F12–F15, slice 0.1 audit/platform state, slice 0A runtime-role attributes,
`auth_sessions`/`auth_tokens`, the guard trigger, the 94 `clinicflow_app` tenant table grants,
and every other role/grant/ownership.

### 16.2 Why this is safe

- `clinicflow_auth` receives no table, column, or sequence privileges. F1 is `SECURITY DEFINER`
  owned by `clinicflow_definer`, so the hash lookup works without giving the new credential
  direct data access.
- The role has `LOGIN`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOINHERIT`, `NOBYPASSRLS`,
  zero memberships, and is not a member of `clinicflow_app`.
- The auth session executes F1 once and is closed **before** Argon2 verification and before the
  rest of the request, so the high-value password-hash connection is not held.
- The runtime credential loses F1 but keeps F2/F7/F8 and all tenant operations, so login,
  refresh, logout, `/auth/me`, and clinic routes keep their approved path.
- The role password is read only from `DATABASE_AUTH_PASSWORD` at migration time and applied
  through a transaction-local GUC plus server-side `format('%L')`; it never appears in the
  migration text, SQL string, logs, or error messages. The auth DSN is never exposed to client
  code or logs.
- Downgrade restores F1 to `clinicflow_app` and sets the auth role `NOLOGIN` without dropping it,
  so live sessions are not invalidated and roll-forward stays clean.

### 16.3 Migration

| Field | Value |
|---|---|
| Revision | `e4b7c1d9a206` (`sr02_phase0_03_auth_credential`) |
| Down revision | `d3a7f1c9b205` |
| Head before | `d3a7f1c9b205` |
| Head after | `e4b7c1d9a206` |
| Upgrade | create/alter least-privilege role; optional password via GUC; `GRANT USAGE ON SCHEMA app`; `REVOKE ALL FROM PUBLIC` + grant F1 to auth + revoke from app; post-checks |
| Downgrade | revoke auth F1, grant it back to `clinicflow_app`, revoke schema `USAGE`, set `NOLOGIN`; post-checks |

### 16.4 Verification summary

| Check | Result |
|---|---|
| Head | `e4b7c1d9a206` |
| Policies / RLS tables / forced | **29 / 26 / 0** (unchanged) |
| Auth role attributes | `(LOGIN, NOSUPERUSER, NOINHERIT, NOCREATEROLE, NOCREATEDB, NOBYPASSRLS)` |
| Auth memberships / `clinicflow_app` membership | **0 / none** |
| Auth schema privileges | `USAGE app=true`, `CREATE app=false` |
| Auth table / column grants | **0 / 0** |
| F1 effective ACL | auth **true**, app **false**, runtime **false**, platform **false**, `PUBLIC` **false** |
| F2/F7/F8 effective ACL | auth **false**, app **true**, runtime **true** |
| F12–F15 effective ACL | auth **false**, platform **true** |
| Auth direct table read | denied (`42501`) |
| Runtime F1 | denied (`42501`) |
| Auth F2/F7/F8/F11/F13 | denied (`42501` each) |
| Login (valid) | 200 with user, membership, clinic, token, refresh cookie |
| Login (wrong password / unknown email) | 401 `INVALID_CREDENTIALS`, no session cookie |
| Login without the auth DSN | **503** `AUTH_UNAVAILABLE`; existing sessions/clinic routes still 200 |
| Refresh / logout / `/auth/me` / clinic routes | 200 on runtime credential |
| Platform routes / platform credential | unchanged |
| Slice 0A / 0.1 / 0.2 state | intact; `clinicflow_app` table grants **94 → 94** |
| Focused 0.3 tests | **16 passed in 21.30s** |
| Related subset | **148 passed, 1 xfailed in 62.94s** |
| Full suite | **260 passed, 49 skipped, 1 xfailed in 88.59s** |
| Downgrade → re-upgrade | F1 and schema grants restored; role `NOLOGIN` → `LOGIN`; approved matrix restored |
| Ruff `check` on changed files | **All checks passed** |

### 16.5 Residual

The credential split removes the password-hash oracle from the clinic runtime login, but it does
**not** authenticate the GUC identity. F2, `user_by_id`, F11, and the tenant policies still read
`app.current_user_id` / `app.current_clinic_id`, and any SQL caller on the runtime connection can
set those GUCs. F11/GUC impersonation and tenant-context forgery remain until Phase 1. The auth
DSN is a high-value secret because F1 returns password hashes; it must remain only in the
deployment secret store, never in client code or logs. The revoke and the application routing
switch must deploy together. Registration and password-reset flows remain pre-existing broken
under RLS and are deferred to Phase 4b. Treat downgrade as a security event. Phase 0 item 0.5
was subsequently implemented in §17 and item 0.6 in §18; 0.7–0.8 remain unimplemented and
require separate approval. **G2 remains `PARTIAL`.**

## 17. SR-02 Phase 0, slice 0.5 — caller flag is not authorization

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0_5.md`.

### 17.1 Scope and baseline

Authorised change (decision brief §3.4.6, acceptance test N9): stop treating
`app.allow_user_security_update` as an independent authorization proof for the protected
`public.users` columns. No policy, role attribute, table grant, F1/F2/F7/F8/F11–F15 definition,
or credential routing changed.

Baseline before the change, measured on the disposable DB:

- the guard trigger accepted a bare `app.allow_user_security_update='on'` from a runtime
  connection; with a forged `app.current_user_id` and that flag, the runtime credential changed
  `owner@sunrise.demo.password_hash` (along with every other protected column);
- `current_setting` is caller-settable, so the flag was never an authorization boundary.

### 17.2 Design and execution-context proof

The interim gate keeps the flag but requires the database login identity to be the dedicated
authentication role:

```sql
IF coalesce(current_setting('app.allow_user_security_update', true), '') = 'on'
   AND session_user = 'clinicflow_auth' THEN
    RETURN NEW;
END IF;
```

A disposable probe (a definer-owned function updating a scratch table with a logging trigger,
then dropped) measured:

| Path | `session_user` | `current_user` |
|---|---|---|
| runtime → `SECURITY DEFINER` function → trigger | `clinicflow_rls_runtime` | `clinicflow_definer` |
| runtime → direct `UPDATE` → trigger | `clinicflow_rls_runtime` | `clinicflow_rls_runtime` |

`session_user` therefore stays the login role inside a definer function, so the flag cannot be
satisfied by a runtime caller, while F2 still takes the reviewed definer branch and writes only
`last_login_at`. The runtime role cannot `SET ROLE clinicflow_auth` or
`SET SESSION AUTHORIZATION clinicflow_auth`. The auth role has no `users` table or column
privileges, so the gated branch is additionally unreachable without a future reviewed grant.

### 17.3 Migration

| Field | Value |
|---|---|
| Revision | `f7a1c9d2e480` (`sr02_phase0_05_guard_principal_gate`) |
| Down revision | `e4b7c1d9a206` |
| Head before | `e4b7c1d9a206` |
| Head after | `f7a1c9d2e480` |
| Upgrade | `CREATE OR REPLACE FUNCTION app.guard_user_security_columns()` with the `session_user` gate; post-checks |
| Downgrade | restore the exact `d9c2e4b17f60` body (flag-only branch); post-checks |

The function remains `SECURITY INVOKER`, owned as before, with
`search_path=pg_catalog, public`. `CREATE OR REPLACE` preserves the owner, ACL, and trigger.

### 17.4 Verification summary

| Check | Result |
|---|---|
| Head | `f7a1c9d2e480` |
| Policies / RLS tables / forced | **29 / 26 / 0** (unchanged) |
| `clinicflow_app` table grants | **94** (unchanged) |
| Guard trigger | enabled (`O`) |
| Guard function | `SECURITY INVOKER`, pinned `search_path`, principal gate present |
| Runtime forged context + flag → `password_hash`/`email`/`is_active`/`is_verified`/`last_login_at`/`id` | **42501 each** |
| Runtime `allow_user_security_updates()` → protected update | **42501** |
| Auth role → `UPDATE users` (flag set) | **42501** |
| Runtime → `SET ROLE`/`SET SESSION AUTHORIZATION clinicflow_auth` | **42501 each** |
| F2 `auth_record_login` → `last_login_at` | **succeeds** (definer branch) |
| Full `authenticate()` login | **succeeds**; `last_login_at` set |
| Ordinary profile update (`full_name`, `phone`) | **succeeds** |
| Migration/admin `UPDATE` without the flag | **succeeds** |
| Auth / platform `UPDATE` on `public.users` | **false / false** |
| Downgrade → re-upgrade | gate removed → restored; head `f7a1c9d2e480` |
| Focused 0.5 tests | **19 passed** |
| Related subset | **167 passed, 1 xfailed in 51.71s** |
| Full suite | **279 passed, 49 skipped, 1 xfailed in 68.81s** |
| Ruff `check` on changed Python files | **All checks passed** |

### 17.5 Residual

This closes the caller-flag authorization hole but does **not** authenticate the tenant identity:
`app.current_user_id` / `app.current_clinic_id` remain forgeable, so the runtime caller can still
reach another user's row through the tenant policy. Phase 0.5 stops the flag from authorizing the
protected write; Phase 1 must replace the identity GUC and the interim flag with a
database-verified context proof. The gated flag remains an interim mechanism and must not be
treated as a long-term boundary. Registration, reset, and verify remain pre-existing broken under
RLS (Phase 4b). Downgrade re-opens the flag bypass and is a security event. **G2 remains
`PARTIAL`.**

---

## 18. SR-02 Phase 0, slice 0.6 — auth session creation function and revoke

**Status:** IMPLEMENTED and VERIFIED on the disposable database only. Full record:
`docs/security/SR02_PHASE0_SLICE_0_06.md`.

### 18.1 Scope

Authorised change (decision brief §3.4.7, blocker B4, acceptance tests N8 / P4 / P5): create
`app.auth_create_session(uuid, text, timestamptz, text, text)` as `SECURITY DEFINER` owned by
`clinicflow_definer` with pinned `search_path`, `REVOKE ALL ... FROM PUBLIC`, `GRANT EXECUTE ...
TO clinicflow_auth`, `REVOKE EXECUTE ... FROM clinicflow_app`, and
`REVOKE INSERT, UPDATE ON public.auth_sessions FROM clinicflow_app`; move login's session creation
onto the function through the dedicated auth engine; add focused session-creation tests.

Explicitly unchanged: all 29 policies, RLS enable/force flags (26 / 0), F1/F2/F7/F8/F11 and
F12–F15 definitions and grants, the slice 0.1/0.2/0.3/0.5 state, the guard trigger, the
`auth_tokens` grants (their revoke stays deferred to Stage 4b, blocker B4), credential routing,
and the runtime role attributes.

### 18.2 Design and shipped function

The shipped function keeps the approved brief parameter list and semantics but uses a
`LANGUAGE plpgsql` body with fail-closed validation (null token hash, expiry outside
`(now(), now() + 90 days]` → `22023`, insert only for an existing active user, row-count check)
in line with the approved F7 style.

| Check | Result |
|---|---|
| Function owner / `SECURITY DEFINER` / pinned `search_path` | **`clinicflow_definer` / definer / pinned** |
| Function `EXECUTE` | auth **true**, app/runtime/platform/PUBLIC **false** |
| Runtime / app `auth_sessions` INSERT + UPDATE | **false / false** (revoked; effective via app membership) |
| Definer retains `auth_sessions` INSERT + UPDATE (required by F7) | true |
| Auth credential direct read/write on `auth_sessions` | false / false (`42501`) |
| Auth credential function execution (valid request) | session created; invalid request → `22023` |

### 18.3 Migration

| Field | Value |
|---|---|
| Revision | `d2e4f7a1b903` (`sr02_phase0_06_auth_session_creation`) |
| Down revision | `f7a1c9d2e480` |
| Head before | `f7a1c9d2e480` |
| Head after | `d2e4f7a1b903` |
| Upgrade | create/replace `app.auth_create_session`; owner `clinicflow_definer`; function ACLs; revoke runtime `INSERT, UPDATE` on `auth_sessions`; post-checks |
| Downgrade | revoke/drop function; re-grant `INSERT, UPDATE` on `auth_sessions` |

### 18.4 Verification summary

| Check | Result |
|---|---|
| Head | `d2e4f7a1b903` |
| Policies / RLS tables / forced | **29 / 26 / 0** (unchanged) |
| Auth function behaviour | **pass** (create / `22023` / fail-closed user checks) |
| Runtime `auth_sessions` write | **denied** (`42501`) |
| Login / refresh / logout over HTTP | **pass** (login via function; refresh rotation + reuse `401 SESSION_REUSED`; logout clear + replay `401`) |
| Focused 0.6 tests | **13 passed** |
| Related subset | **169 passed, 1 xfailed in 39.06s** |
| Full suite | **294 passed, 49 skipped, 1 xfailed in 45.13s** |
| Downgrade → re-upgrade | **pass** (head back to `d2e4f7a1b903`) |
| Ruff `check` on changed Python files | **All checks passed** |

### 18.5 Residual

Phase 0.6 closes the session-creation half of the session-injection threat: the runtime
credential can no longer create or update `auth_sessions` rows, and session creation now runs
only through the `SECURITY DEFINER` function executable by the dedicated auth login. It does **not**
authenticate the tenant identity (Phase 1), does not revoke `auth_tokens` yet (Stage 4b / blocker
B4), and does not change the worker/outbox programme. **G2 remains `PARTIAL`.**

---

## 19. Phase 0.7 status entry — negative security-test programme

**Status:** Phase 0.7 complete (testing and documentation phase only). No application behaviour,
schema, role, grant, or policy was changed beyond adding the missing negative tests.

- Full record: `docs/security/SR02_PHASE0_SLICE_0_07.md`.
- Added missing negative coverage: **N20** — error responses must not leak internals (failed login /
  denied-context). Added `backend/tests/test_sr02_phase0_07.py` (**3 passed**).
- Negative/positive regression programme executed: related set **197 passed, 49 skipped, 1 xfailed**
  in 36.03s; full suite **297 passed, 49 skipped, 1 xfailed in 50.02s**; ruff clean on changed files.
- Migration head unchanged: **`d2e4f7a1b903`** (SR-02 Phase 0.6).
- Phase 0.7 added no new confirmed vulnerabilities.

Open GUF-forgery / context-proof items remain Phase 1 work. **G2 remains `PARTIAL`.**

---

## 20. Phase 0.8 status entry — trusted identity architecture readiness review

**Status:** Phase 0.8 complete (architecture readiness review phase; documentation only). No application
behaviour, schema, migration, role, grant, policy, or privilege was changed.

- Full record: `docs/security/SR02_PHASE0_SLICE_0_08.md`.
- Final readiness verdict: **`READY AFTER SPECIFIED DESIGN DECISIONS`** — the approved trusted-context
  architecture is fundamentally viable and design-supported, with outstanding design decisions
  (Q1, Q3, Q6, Q7, Q8, Q9, Q10) requiring owner approval before Phase 1 implementation.
- Phase 0.8 changed no database or application state; no migration, test or runtime command was run.
- Phase 1 was not started.
- Open GUF-forgery / context-proof items remain Phase 1 work. **G2 remains `PARTIAL`.**

---

## 21. Phase 0.8A status entry — trusted identity design decisions and implementation specification

**Status:** Phase 0.8A complete (design specification phase; documentation and design validation only). No application
behaviour, schema, migration, role, grant, policy, function, database or deployment change was made.

- Full record: `docs/security/SR02_PHASE0_SLICE_0_08A.md`.
- Phase 0.8 verdict: **`READY AFTER SPECIFIED DESIGN DECISIONS`**; Phase 0.8A formalised the pending design
  decisions into the Phase 1 implementation specification.
- Phase 0.8A final verdict: **`DECISIONS READY FOR OWNER APPROVAL`** — outstanding owner approvals remain
  before Phase 1 implementation.
- Phase 0.8A changed no database or application state; no database connection, migration, test, code or
  deployment was performed.
- Phase 1 was not started.
- Open GUF-forgery / context-proof items remain Phase 1 work. **G2 remains `PARTIAL`.**

---

## 22. Phase 0.8B status entry — final security design closure and Phase 1 readiness gate

**Status:** Phase 0.8B complete (design validation, source inspection and documentation only). No
application behaviour, schema, migration, role, grant, policy, function, credential, environment,
database, test or deployment change was made.

- Full record: `docs/security/SR02_PHASE0_SLICE_0_08B.md`.
- Phase 0.8B re-validated the Phase 0.8A specification line-by-line against the actual source. The
  design direction remains sound, but several 0.8A positions were found to be unsafe or ambiguous as
  written and are corrected in the 0.8B record. The corrections are **proposals**, not approvals.
- Key corrections recorded (all `PROPOSED`, pending owner decision):
  - Q3 storage must **not** reuse `auth_sessions.token_hash` (the refresh-token hash). A dedicated
    `app_private.auth_session_context` table with a domain-separated hash is specified instead.
  - Login/refresh bootstrap, a trusted `begin_public_context` for anonymous routes, per-backend
    delete-before-insert cleanup with `backend_start` + TTL, and the `ver=2` `sid`/`ctx` access-token
    claims are specified.
  - The N7 path is a live design gap: the runtime retains `SELECT` on `auth_sessions` and F7 accepts
    the stored hash. Proposed closure: revoke runtime `SELECT` and move F2/F7/F8/F9 to
    `clinicflow_auth` only.
  - `hide_parameters=True` and sanitized error mapping are specified to prevent proof/nonce leakage.
- Phase 0.8B final verdict: **`NEEDS ADDITIONAL DESIGN WORK`** — the outstanding owner decisions
  (D-Q1/D-Q3/D-Q6–D-Q10, D1–D10) and the new corrections are not yet approved.
- No AC-01–AC-20 / N1–N20 / P1–P15 test was executed in this slice; every matrix row is `NOT RUN`.
- No database connection, migration, test, code or deployment was performed; the disposable DB was
  not contacted.
- Phase 1, Phase 0.9 and Slice 5 were not started. **G2 remains `PARTIAL`.**

---

## 23. Phase 0.8C status entry — final security blocker resolution and Phase 1 authorization readiness

**Status:** Phase 0.8C complete (design resolution, independent source inspection and documentation
only). No application behaviour, schema, migration, role, grant, policy, function, credential,
environment, database, test or deployment change was made.

- Full record: `docs/security/SR02_PHASE0_SLICE_0_08C.md`.
- Phase 0.8C independently re-read the source and resolved every 0.8B design blocker:
  - separate `app_private.auth_session_context` table; dedicated 256-bit proof; domain-separated
    hash; refresh hash never reused (D1/D-Q3);
  - per-backend `request_context` ledger with `backend_start`, TTL, sweep, and trusted
    setters/getters; no caller-set identity GUC fallback (D3/D5/D6);
  - platform bootstrap fix: `get_platform_db` must establish the same trusted context before
    F12–F15, otherwise platform routes break after the getter flip (D2);
  - `after_begin` replay of the user proof and clinic/public context; cleanup suppression;
    `accesses_for_user` restore (D3);
  - N7 closure: revoke runtime `SELECT` on `auth_sessions`, move F2/F7/F8/F9 `EXECUTE` to
    `clinicflow_auth` only, F7/F9 v2 contracts, negative tests N7a–N7o (D2);
  - maintenance-window cutover, strict `ver=2`, legacy refresh rotates once, no dual-accept, exact
    rollback conditions (D8/D-Q7);
  - patient residual classified **B**: defer to Phase 2 with HTTP restriction/compensating control;
    G2 remains `PARTIAL` until Phase 2 or a written owner acceptance (D10).
- The patient HTTP surface was re-verified as staff-gated/self-scoped; the remaining defect is the
  DB-level clinic-only `patient_isolation` policy (`ec102d445fbc:255-268`). It is a
  defence-in-depth gap, not a currently demonstrated HTTP exposure.
- Phase 0.8C final verdict: **`READY FOR OWNER APPROVAL — PHASE 1`** (recommendation only). Owner
  approvals D1–D10 and D-Q1/D-Q3/D-Q6–D-Q10 remain outstanding; this is not an approval.
- No AC-01–AC-20 / N1–N20 / P1–P15 test was executed in this slice; every matrix row remains
  `NOT RUN`. No database connection, migration, test, code or deployment was performed; the
  disposable DB was not contacted.
- Phase 1, Phase 0.9 and Slice 5 were not started. **G2 remains `PARTIAL`.**

---

## 24. Phase 0.9 status entry — owner decision review and authorization record

**Status:** Phase 0.9 was prepared as a decision review (documentation only). No application behaviour,
schema, migration, role, grant, policy, function, credential, environment, database, test or
deployment change was made. **At preparation, no decision had been approved.**

- Full record: `docs/security/SR02_PHASE0_SLICE_0_09.md`.
- Phase 0.9 independently re-read the O1–O12, D1–D10 and D-Q1/D-Q3/D-Q6–D-Q10 wording in Phase 0.8C,
  0.8B, 0.8A and the implementation decision brief, then produced:
  - a complete owner decision table with question, recommendation, alternatives, security impact,
    dependencies and consequence of rejection for every decision;
  - plain-language explanations of the twelve critical decisions;
  - the D/D-Q-to-O mapping, the dependency graph and the decisions that cannot be approved
    independently;
  - a mandatory authorization checklist and a residual-risk acknowledgment register;
  - a blank owner response/authorization record (no signature, no date, every response `PENDING`).
- Mandatory approvals remain exactly **O1–O9 and O11** before Phase 1; **O10** is mandatory before G2;
  **O12** is a delegated acknowledgment required before G2. Phase 0.9 did not narrow or widen this
  rule.
- Nine clarifications/contradictions (C1–C9) are recorded, notably: O4 is a narrow amendment to
  implementation-brief Q5 ("no anonymous tenant context"); 0.8C references `D-Q2`/`D-Q5` without
  register rows; O11 may be a ratification of an "already decided" Q10; `app.context_nonce` and
  getter-implementation wording in 0.8B are superseded by 0.8C; platform F11 vs F12–F15 grant drift;
  and the unresolved 29-vs-30 policy count (G2 evidence only).
- Phase 0.9 final verdict: **`OWNER DECISIONS READY FOR REVIEW`** (recommendation only). At
  preparation, every owner response was `PENDING` and the authorization statement and approval date
  were blank.
- **Phase 0.9A update (2026-11-08):** **all Class A decisions O1–O9 and O11 are recorded** in
  `SR02_PHASE0_SLICE_0_09.md` §14.1–§14.10, with the owner's verbatim wording. O1, O2, O3 and O5 are
  **`APPROVE WITH CONDITIONS`**; O4 is **`APPROVE AS Q5 AMENDMENT`** with `D-Q5` accepted; O6, O7 and
  O9 are **`APPROVE`**; O8 is **`APPROVE + REVOKE ALL`**; O11 is **`APPROVE`** (Stage 5 ratification).
  Key conditions: O1 CSPRNG proof, raw never stored/logged, live active/unexpired verification,
  revocation/expiry invalidation, no hash/session-id substitution; O2 grant/ownership verification,
  no direct auth-table grants, availability/rotation/login-refresh-revoke tests, with `D-Q2`
  accepted (dedicated auth DSN/secret/pool, monitoring, rotation runbook, worker deferred, platform
  unchanged); O4 read-only public context boundary, separate booking operation, confirmation-only
  booking response, trusted server-side clinic resolution; O5 the seven ledger/pooling safeguards;
  O6 strict `ver=2`/`sid`/`ctx` with `401`/`403`/`503` and no fallback or grace window; O7 the full
  logging/secret-hygiene package and `G2-15` evidence; O8 maintenance-window cutover with **REVOKE
  ALL** legacy sessions and rollback that never restores proof-less acceptance; O9 Phase 1 limited to
  O1–O8 and O11, Q4 to Phase 2 and Q5 to Phase 3. `D-Q2` resolves **C2**; `D-Q5`/O4 resolves **C1**;
  O8 resolves the Q7 cutover conflict; O11 resolves **C4**. **No overall authorization was granted.**
  **O10 and O12 remain `PENDING`**, and Phase 1 remains unauthorized pending a separate explicit
  authorization. No implementation, test, database contact or deployment was performed.
- Phase 1 is **eligible for a separate explicit authorization** because all Class A decisions are
  recorded, but it **remains unauthorized** and unstarted. O10 and O12 are still open (G2).
  No AC-01–AC-20 / N1–N20 /
  P1–P15 test was executed in this slice; every matrix row remains `NOT RUN`. No database connection,
  migration, test, code or deployment was performed; the disposable DB was not contacted.
  **G2 remains `PARTIAL`.**




---

## 25. Phase 1 status entry — pre-implementation authorization gate

**Status:** Gate issued (read-only inspection and documentation only). No application behaviour, schema, migration, role, grant, policy, function, credential, environment, database, test, deployment, commit or push was performed.

- Full record: `docs/security/SR02_PHASE1_PREIMPLEMENTATION_GATE.md`.
- Final verdict: **`NOT READY — DESIGN OR SECURITY CLARIFICATION REQUIRED`**.
- Decision verification: O1–O9 and O11 re-read from §14 and matched the recorded wording; `D-Q2` and `D-Q5` accepted; O10 and O12 remain `PENDING` (G2-only). No decision was reopened.
- Condition matrix: 25 mandated rows (O1 5, O2 4, O3 5, O5 7, O11 4). 14 `VERIFIED` at specification level, 4 `NOT RUN`, 5 `BLOCKED`, 2 `NOT VERIFIED`; no execution evidence exists for any row.
- Blocking design findings:
  - **C-O4-1/C-O4-2/C-O4-3 are not carried into the Phase 1 design.** A `public` context sets `clinic_id`; `clinicflow_app` holds full DML and `patient_isolation`/`appointment_isolation` trust `app.current_clinic_id()`, so anonymous public traffic could read/write clinic-wide patient and appointment rows. No separate booking operation or confirmation-only response is specified; the current route returns `AppointmentOut` with `patient`, `invoice`, `queue`.
  - **Live baseline unverified.** No disposable database was authorized; roles, memberships, grants, function ownership/ACLs, policy count, RLS/forced counts and migration round-trip are `BLOCKED`.
  - **Reset-password contradiction.** `reset_password` still directly `UPDATE`s `auth_sessions` after `d2e4f7a1b903` revoked runtime `UPDATE`.
- Source-level baseline: 11 linear migrations, head `d2e4f7a1b903`; 26 RLS tables, 0 forced; 29 policies after `ec102d445fbc` + `b4e7c2a91d38` + `c2e8b47f1a63`; F1/F9 auth-only, F2/F7/F8 still runtime; access tokens lack `ver`/`sid`/`ctx`; `hide_parameters` absent; unhandled errors log full exceptions.
- Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**.
- Moved to `READY FOR OWNER AUTHORIZATION`: a Slice 2 design addendum for the public-context boundary and booking operation, an explicit reset-password classification, an approved disposable DB, a confirmed pooling mode, and a production credential/runbook plan.

---

## 26. Phase 0.9B status entry — design remediation of gate blockers A–F

**Status:** Design and documentation only. No application code, migration, SQL, role, grant, policy, function, credential, environment variable, database, test, deployment, commit or push was performed. No database was contacted. No secret is printed. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**.

- Full record: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9B.md`.
- Final recommendation: **`READY WITH EXPLICITLY LISTED EXTERNAL BLOCKERS`** (recommendation only; not owner authorization).
- Scope: resolves the six design blockers A–F = gate IDs U1–U6. Does not reopen O1–O9, O11, `D-Q2` or `D-Q5`. U7/U8 remain G2-only (`O10`/`O12` still `PENDING`).
- Blocker outcomes:
  - **A (U1) — public-context boundary:** **PROPOSED / design-complete.** Dedicated `clinicflow_public` login principal with **zero table/sequence grants**, a closed function surface (F19/F21/F22), and restrictive `public_context_denied` RLS policies as a second barrier. Anonymous public context cannot reach `patients`, `appointments`, invoices, payments, queue, audit, auth or the context ledger by grant; GUC forgery is irrelevant because no public table grant exists. Not proven live — NT-A1–A12 `NOT RUN`.
  - **B (U2) — public booking:** **PROPOSED / design-complete.** Single definer operation `app.public_create_booking(...)` (F22) with trusted slug resolution, server-side revalidation, idempotency, `EXCLUDE`-constraint race handling, audit/outbox in the same transaction, and `PublicBookingConfirmation` allowlist (no patient, invoice, queue or internal UUIDs). Not proven live — NT-B1–B15 `NOT RUN`.
  - **C (U3) — reset contradiction:** **PROPOSED / design-complete.** Removes the direct runtime `auth_sessions` `UPDATE`; reset/verify move to `clinicflow_auth` through definer functions F16/F17/F18. Runtime `UPDATE` stays revoked; no runtime shortcut. The same shared defect in `verify_email` is classified; F17 inclusion and F7/F9 race closure are owner decisions (OD-3). NT-C1–C13 `NOT RUN`.
  - **D (U4) — disposable-DB verification:** **`BLOCKED`.** No disposable database was authorized; no connection was made. The exact target (`127.0.0.1:55432`, `clinicflow_rls*`, distinct principals), prohibited targets, read/write split, reset, migration round-trip and catalog queries are specified for later execution. OD-5 must close this.
  - **E (U5) — pooling:** **PROPOSED / design-complete.** Direct connections and **session pooling** supported; **transaction pooling not supported** (context ledger keyed by `pg_backend_pid()`/`pg_backend_start()`); **statement pooling prohibited**. `after_begin` replay, cleanup, backend-reuse detection, pool-leak tests, sizing and a readiness affinity probe are specified. Deployment mode is OD-8.
  - **F (U6) — credentials/runbook:** **PROPOSED / design-complete.** Full role/DSN/ownership matrix, migration-vs-traffic split, fail-closed DSNs, rotation, pool sizing, health checks, monitoring, redaction, incident response and production runbook. Production manifest/secret-store approval is OD-9.
- Cross-design threat model T1–T20 each maps to at least one negative test (NT-A/B/C/D/E/F/G); every runnable row is `NOT RUN`, and NT-G2 is `BLOCKED`.
- New implementation-scope owner decisions OD-1–OD-9 remain `NEEDS OWNER DECISION`; none reopens a recorded Class A decision. Critical external blockers: OD-5 (disposable DB), OD-8 (pooling mode), OD-9 (production credential/runbook); Slice 2 also needs OD-1/2/3/4/6/7.
- Source-level baseline reconfirmed: 11 linear migrations, head `d2e4f7a1b903`; 26 RLS tables; 0 `FORCE RLS`; 29 policies; `clinicflow_app` full tenant DML; `get_public_clinic` sets the clinic GUC; public booking returns `AppointmentOut`; `reset_password` still performs a direct `auth_sessions` `UPDATE`; no pooler configured; `.env.example` omits `DATABASE_MIGRATION_URL`/`DATABASE_RUNTIME_ROLE`; API image runs Alembic on start; CI uses port `5432` and is not a security target; no Render config in-repo.
- The prior gate verdict (`NOT READY — DESIGN OR SECURITY CLARIFICATION REQUIRED`) stands until the gate is re-run with evidenced tests and the owner acts. This entry records design progress only; it does not authorize implementation or move G2.

## 27. Phase 0.9C status entry — independent gate on the 0.9B design

**Status:** Independent audit and documentation only. No application code, migration, SQL, role, grant, policy, function, credential, environment variable, database, test, deployment, commit or push was performed or changed. No database was contacted. No secret is printed. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**.

- Full record: `docs/security/SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` (13 sections).
- Final verdict: **`NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`**.
- Scope: independent verification of 0.9B against the recorded O1–O9/O11 and `D-Q2`/`D-Q5` decisions and against the actual repository. It re-asks no recorded approval.
- **Correction to §26:** §26 stated that the 0.9B design "does not reopen O1–O9, O11, `D-Q2` or `D-Q5`" and that OD-1–OD-9 "none reopens a recorded Class A decision." The audit finds that claim factually false:
  - **O2 — CONTRADICTED.** 0.9B keeps `EXECUTE` on F2/F7/F8 for `clinicflow_app`/runtime and keeps runtime `SELECT` on `auth_sessions`; the release invariant and post-check omit F2/F7/F8. That is the account-takeover path O2 was approved to close (`0_09:206-215`; `0_08C:478-485`).
  - **O3 — NOT IMPLEMENTED.** The approved v2 `context_raw` contracts, atomic `auth_session_context` issuance, one-time proof echo and `ver=2` issuance are absent. F9 only adds `p_password_hash`; F7 only adds `FOR SHARE`. O6/O8 therefore cannot be enforced as designed (`0_09:223-232`; `0_08C:227-228`).
  - **O4/`D-Q5` — CONTRADICTED.** `PublicBookingConfirmation` removes the owner-accepted `id`, `fee_minor`, `currency` and doctor/service/branch mini-objects and substitutes names. OD-6 is scoped to route retention/breaking response and does not state a `D-Q5` amendment (`0_09:1451-1461`; `0_9B:1271-1285`).
  - **O5 — TWO DEVIATIONS.** F19 uses a 5-minute TTL instead of the approved 15 minutes and does not specify the nonce (`0_09:257-258`; `0_9B:237`).
  - **O8 — NOT CARRIED INTO THE SLICES.** No slice plans the approved `REVOKE ALL` maintenance-window cutover; §14.3 keeps existing sessions (`0_09:308-317`; `0_9B:1575`).
- Blocker re-verification (U1–U6): A directionally sound but not buildable as written (definer grants absent; `public_context_denied` is `TO clinicflow_app` only, not a barrier for `clinicflow_public`); B directionally sound but F22 lacks buffer/end-time/counter/branch/schedule algebra and misanalyses the idempotency race; C direction removes the direct `UPDATE` but is incomplete without O2/O3 and the F16–F18 definer grants; D is a coherent plan but `BLOCKED` (no DB); E mode correct but readiness probes only the runtime engine; F is a credible design pending OD-9.
- Defect register: 17 items (D-01–D-17). Critical: D-01 (O2), D-02 (O3). High: D-03 (`D-Q5`), D-04 (definer grants), D-05 (F22 write contract), D-06 (idempotency race), D-07 (Slice 1 getter replacement would break tenant traffic). The NT matrix cannot detect O2: NT-A9 tests the public principal, not runtime, and no test asserts runtime F2/F7/F8 denial or `SELECT auth_sessions` denial (D-15).
- Four-slice readiness: all four slices are **not ready to implement**. Slice 1 (OD-5, D-07, O5); Slice 2 (O2/O3/`D-Q5`, D-04/D-05/D-06/D-10); Slice 3 (depends on Slice 2, OD-5); Slice 4 (OD-7/8/9, O8 cutover, D-11/D-12/D-13). Design approval of a slice is not implementation authorization.
- Attack scenarios: 12 analysed. S6 (concurrent same-key idempotency) is uncovered; S11 (compromised runtime credential reads `auth_sessions.token_hash` and rotates a session) is contradicted by the retained O2 grants and untested. All other scenarios map to design tests but remain `NOT RUN`.
- Owner actions added as compliance corrections (not re-asking recorded approvals): C-1 O2, C-2 O3, C-3 `D-Q5`, C-4 O5, C-5 O8. OD-1–OD-9 remain `NEEDS OWNER DECISION`; OD-3 and OD-6 are scoped too narrowly to cure their underlying contradictions. OD-5 remains `BLOCKED`. O10/O12 remain `PENDING` and G2-only; OD-8/OD-9 are deployment conditions.
- Database checks DB-1–DB-15 and operational items OP-1–OP-10 are `BLOCKED`, `NOT RUN`, `NOT VERIFIED` or `DESIGN GAP`; none is runtime-verified.
- The 0.9B recommendation `READY WITH EXPLICITLY LISTED EXTERNAL BLOCKERS` is **not accepted**. The verdict can move to `READY WITH EXPLICITLY LISTED OWNER DECISIONS` only after the O2/O3/`D-Q5`/O5/O8 corrections and the implementing detail (definer grants, F22 algebra, idempotency, notifications, Slice 1 sequencing, runtime-principal tests) are written; it can move to `READY FOR OWNER AUTHORIZATION` only after those corrections **and** OD-5 is closed with executed DB evidence.
- **STOP.** This entry records the audit only; it does not authorize Phase 1, any slice, a database connection, a credential change, a deployment, a commit or a push, and it does not move G2.

## 28. Phase 0.9D status entry — remediation of the 0.9C independent-gate findings

**Status:** Design and documentation only. No application code, migration, SQL, role, grant, policy, function, credential, environment variable, database, test, deployment, commit or push was performed or changed. No database was contacted. No secret is printed. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**. O10 and O12 remain `PENDING` and G2-only.

- Full record: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` (20 sections, 4 appendices; dated 2026-11-10, completed 2026-11-12).
- Final verdict: **`DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**. This is a design-review verdict only; it is not implementation readiness and not production authorization.
- Scope: resolves all seven 0.9C findings (A/O2, B/O3, C/O4 + `D-Q5`, D/O5, E/O8, F/Slice 1, G/negative tests) and all seventeen recorded defects D-01–D-17, plus an additional architectural review (AF-01–AF-26).
- **O2 restored and extended.** F1/F2/F7/F8/F9 plus new F16/F17/F18/F24 (and proposed F25) are `clinicflow_auth`-only, definer-owned. Runtime loses every privilege on `auth_sessions` and `auth_tokens`, including `SELECT`, `INSERT`, `UPDATE` and `EXECUTE`. The extension to `auth_tokens` is an explicit new owner decision (`OD-10`), not a reinterpretation of O2. §4; NT-01–NT-03; NT-19.
- **O3 v2 contracts defined.** F9 is 7-argument and atomically creates `auth_sessions` + `app_private.auth_session_context`, returning `(session_id, context_raw)` once. F7 is 6-argument, rotates the proof, deletes old context rows and returns `(user_id, status, session_id, new_context_raw)`. F8 deletes the context row. Tokens carry `ver=2`, `sid`, `ctx`; the raw proof is an `HttpOnly`/`Secure`/`SameSite=Strict` cookie. Global lock order: `users` → `auth_sessions` → `auth_tokens` → `app_private.*`. §5; NT-05–NT-10.
- **O4/`D-Q5` restored verbatim.** Request `patient_name, phone, email, doctor_id, service_id, start_at, idempotency_key`; response `id, reference, start_at, end_at, status, fee_minor, currency, timezone` plus doctor/service/branch mini-objects; `patient`, `invoice`, `queue` excluded. `clinicflow_public` has zero table grants; F22 is the only write path. §6, §7, §14.
- **Booking algorithm completed.** Slug → active clinic → doctor/service/link → schedule/exception/notice/buffer → duration/price → slot revalidation → unique branch (ambiguous → `CF004`/409) → counters → appointment (exclusion constraint `23P01`) → history → invoice/items → audit → optional non-secret outbox → idempotency. No queue entry and no `notifications` row at booking. §7.
- **Concurrent idempotency race closed.** Clinic/key transaction advisory lock, read, `INSERT ... ON CONFLICT (scope,key) DO NOTHING`, one-shot `23505` retry. `SELECT ... FOR UPDATE` on a nonexistent row is explicitly rejected as non-serializing. NT-14 requires two real concurrent transactions. §7.6.
- **O5 restored.** 15-minute TTL, CSPRNG nonce bound per request, `backend_pid` + `backend_start`, delete-before-insert, definer-only sweep, fail-closed expiry independent of cleanup, session/transaction pooling only. §8; NT-17.
- **O8 cutover defined.** Maintenance window, backup/PITR marker, API scaled to zero, all legacy refresh sessions revoked, strict `ver=2`, full non-rolling image replacement, smoke suite, 60-minute watch. Rollback never restores proof-less acceptance or runtime auth grants. §9.
- **Slice 1 is additive.** Existing `current_user_id()`/`current_clinic_id()` and all 29 policies stay unchanged; new `trusted_*` getters read the ledger. Getter flip is S3 after app dual-write S2 is healthy; S4 removes GUC writes. Forbidden transitional states are enumerated (§10.7). §10.
- **Negative-test programme.** Exactly twenty required attack paths (NT-01–NT-20) with threat, principal, DB state, operation, expected result, SQLSTATE/HTTP and evidence, plus six catalogue assertions (NT-C01–C06). All are `NOT RUN`; none is claimed as passed. §17.
- **Additional findings.** AF-01–AF-26 documented, including definer `search_path`, `PUBLIC` execute, role membership/`SET ROLE`, `FORCE RLS` deferral, policy composition, engine separation, SQL injection, pooling, error leakage, audit, migration/downgrade safety, workers/outbox, registration/reset/verification, deployment secrets/rotation. §12–§16, §18.
- **Critical source residuals (open, not closed).** AF-14 raw reset/verification token is still written to `notification_outbox.body`; AF-15 the worker still uses the runtime DSN with no context; AF-18 runtime can still insert `users` until F25 is ratified. The design forbids all three; implementation is `BLOCKED` by `OD-7`, `OD-17` and `OD-10` respectively.
- **Owner decisions outstanding.** `OD-5`–`OD-9` (pre-existing) and `OD-10`–`OD-17` (new). Each has a recommended option and a stated consequence of rejection. None reopens O1–O9, O11, `D-Q2` or `D-Q5`. §19.2.
- **Database/deployment evidence.** All live state is `BLOCKED` (`OD-5`): roles, ACLs, policies, function owners/`proconfig`, memberships, `slug` uniqueness, exclusion-constraint definition, actual head. Pooling mode (`OD-8`) and production credentials/migration job/rotation (`OD-9`) remain `NEEDS OWNER DECISION`.
- **Tests not executed.** All NT rows, the migration round-trip, slot-engine parity, concurrent booking/idempotency, log-capture, multi-engine readiness and the full backend suite are `NOT RUN`. No test file was added or modified.
- **Cross-document consistency.** The 0.9C register is not rewritten; its verdict stands as the prior gate result. The 0.9B recommendation remains not accepted. This entry records the remediation design only.
- **Exact next authorized step:** independent re-review of `SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md` against the 0.9C register. After that, and only with explicit owner authorization, `OD-5` baseline capture followed by task T1/T2 in Appendix D — not Phase 1 feature work.
- **STOP.** This entry does not authorize Phase 1, any slice, implementation, a database connection, a credential change, a deployment, a commit or a push, and it does not move G2.

---

## 29. Phase 0.9E status entry — targeted correction of the seven 0.9D review findings

**Status:** Design and documentation only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, deployment, commit, push or merge was performed or changed. No database was contacted. No SQL, Alembic, pytest or other database-touching command was executed. No secret is printed. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**. O10 and O12 remain `PENDING` and G2-only.

- Full record: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` (22 sections, 2 appendices; dated 2026-11-12).
- Final status: **`0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**. This is a documentation-review status only; it is not independent approval, implementation readiness, a test result, G2 closure, Phase 1 authorization or production authorization.
- Input: the `NEEDS ADDITIONAL DESIGN REMEDIATION` review outcome recorded in the Phase 0.9E authorization prompt. No separate 0.9D independent-review artifact exists in the working tree; this entry does not invent review evidence and does not claim that any reviewer has re-reviewed the correction.
- Artifact under correction: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md`. 0.9D is **not** edited; every correction is stated in 0.9E and anchored to the 0.9D text it replaces. 0.9D keeps its historical verdict **`DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**; 0.9C keeps **`NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`**. Neither verdict is rewritten.

**Seven findings — disposition (all supported against source and prior text):**

| # | Finding | Disposition |
|---|---|---|
| 1 | `OD` ID continuity lost in 0.9D §19.2 (`OD-6`/`OD-7` meanings moved; new auth-email subject unlabelled) | **CORRECTED** — append-only mapping; `OD-6` CLOSED by `D-Q5` restoration; `OD-7` restored to rate limits/shared store/CAPTCHA; auth-email delivery is **`OD-18`**; `OD-10`–`OD-17` unchanged. |
| 2 | F22 takes the booking advisory lock with an unresolved `clinic_id` and normalizes `start_at` before the clinic timezone exists | **CORRECTED** — normative order: slug → active clinic → in-clinic context → DST resolution → canonical hash → advisory lock → idempotency → patient identifiers → slot → writes → idempotent return. Client tenant identifiers are never accepted. |
| 3 | Patient dedup locks `coalesce(phone,email)` while matching is `phone OR email`; `FOR UPDATE` locks no nonexistent row; oldest-first silently merges people | **CORRECTED** — every supplied canonical identifier locked in deterministic sorted order; conflicting phone/email matches fail closed as new `CF005`; no merge, no overwrite; disjoint-identifier and staff-path limitations stated honestly. |
| 4 | Legacy secret-bearing outbox rows are not purged and the worker claim has no `kind` filter | **CORRECTED — OWNER DECISION REMAINS** — pre-activation inventory/purge/redaction + token rotation, pinned default-deny kind allowlist excluding every auth kind, and fail-closed activation gates G-4.1–G-4.8. Controls are `PROPOSED`/`BLOCKED`, not implemented. |
| 5 | DST/nonexistent-time policy and F21/F22 slot parity are asserted, not specified | **CORRECTED** — canonical policy `P-DST-1…8` (gap/overlap windows skipped and counted, naive gap/overlap input rejected `CF006`, offset-aware input matched by exact instant), one shared SQL slot helper and a multi-zone parity matrix. |
| 6 | 0.9D's total lock order `users → auth_sessions → auth_tokens → app_private.*` is contradicted by F16 | **CORRECTED** — partial order `U → T → S → C` with the user row as serialization point, FK-implicit `KEY SHARE` included, all edges enumerated, acyclicity argued over the specified function set; rules L-1…L-7. |
| 7 | "Defer `FORCE RLS` to G2" conflicts with O11's deferral to Stage 5 with four prerequisites | **CORRECTED — OWNER DECISION REMAINS** — O11 (`APPROVE`, 2026-11-08) and all four prerequisites preserved verbatim; G2 ≡ Stage 5 is **not established** by `0_09` §14.5, so `OD-16` equivalence is `NEEDS OWNER DECISION`; no new G2 item is created. |

**Owner-decision continuity (canonical register: 0.9E §18):**

- `OD-1` open; `OD-2` **CLOSED — withdrawn** (O4 stands; F19 keeps `clinic_id`); `OD-3` **SUPERSEDED by `OD-10`**.
- `OD-4` open (notification failure semantics); `OD-5` `BLOCKED` (disposable-DB authorization); `OD-6` **CLOSED** by verbatim `D-Q5` restoration; `OD-7` **restored** to rate-limit values, shared store and CAPTCHA.
- `OD-8`–`OD-17` unchanged in subject; `OD-16` additionally carries the G2/Stage 5 equivalence question; `OD-17` is worker role/DSN/retry.
- `OD-18` is the new auth-email delivery decision (no bearer secret at rest), the first free ID after `OD-17`. It is distinct from `OD-4` and `OD-7`.
- No existing `OD` number is reassigned. O1–O9, O11, `D-Q2` and `D-Q5` remain authoritative and unamended.

**O11 / `OD-16` / G2 / Stage 5 reconciliation:**

- O11 defers `FORCE ROW LEVEL SECURITY` implementation to **Stage 5** and ratifies exactly four prerequisites: (1) all Phase 1 tests pass; (2) the definer ownership matrix is stable; (3) the migration/seeding role is documented; (4) a disposable-database round-trip proves maintenance still works.
- None of the four is satisfied today: P-O11-1 `BLOCKED`, P-O11-2 `BLOCKED` (`OD-5`), P-O11-3 `NEEDS OWNER DECISION` (`OD-9`), P-O11-4 `BLOCKED` (`OD-5`). No Stage 5 readiness is claimed.
- G2 remains `PARTIAL`; `FORCE RLS` is **deferred, not waived**, and remains a residual risk (`AF-04`). The release invariant remains role separation, not `FORCE RLS`.

**Tests:** every NT row (NT-01–NT-42), the parity matrix, the concurrency matrix, the purge verification and the catalog assertions are **`SPECIFIED — NOT EXECUTED`**. The live-catalog portion is additionally `BLOCKED` by `OD-5`. No test was added, modified or run; no "passed by inspection" claim is made.

**Residuals still open in code (not closed by this documentation):** AF-14 raw reset/verification token written to `notification_outbox.body`; AF-15 worker claims any pending kind and uses the runtime DSN; AF-18 runtime can insert `users`; no live catalog/ACL/policy/function-owner evidence (`OD-5`); no rate limiter/shared store/CAPTCHA (`OD-7`); pooling mode (`OD-8`); credentials/migration job (`OD-9`); F7 old-proof requirement (`OD-14`); legacy tokens valid until expiry (`OD-13`); no DST parity proven; public patient path serialized but staff path not; no DB uniqueness constraint on patient phone/email.

**Forbidden actions:** none performed. No commit, tag, push or merge. Only documentation was created/modified: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` (new) and this tracker entry plus the §0 row and header mention of §29.

- **Exact next authorized step:** independent re-review of `SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md` against the 0.9C register and the seven findings. After that, and only with explicit owner authorization, record the open `OD` decisions (`OD-18`, `OD-7`, `OD-4`, `OD-1`, `OD-16` equivalence, then the rest), then authorize `OD-5` baseline capture (G-D). Phase 1 feature work remains unauthorized.
- **STOP.** This entry does not authorize Phase 1, any slice, implementation, a database connection, a credential change, a deployment, a commit or a push, and it does not move G2.

## 30. Phase 0.9F status entry — final targeted correction of the five 0.9E review findings

**Status:** Design and documentation only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, deployment, commit, push or merge was performed or changed. No database was contacted. No SQL, Alembic, pytest or other database-touching command was executed. No secret is printed. No container or worker was started. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**. O10 and O12 remain `PENDING` and G2-only.

- Full record: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` (16 sections, 3 appendices; dated 2026-11-12).
- Final status: **`0.9F DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**. This is a documentation-review status only; it is not independent approval, implementation readiness, a test result, G2 closure, Stage 5 authorization, Phase 1 authorization or production authorization.
- Input: the defects recorded in the Phase 0.9F authorization prompt following the independent review of 0.9E. No separate 0.9E independent-review artifact exists in the working tree at correction time; this entry does not invent review evidence and does not claim that any reviewer has re-reviewed the correction.
- Artifact under correction: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9E.md`. 0.9E is **not** edited; every correction is stated in 0.9F and anchored to the 0.9E text it supersedes. Historical verdicts are preserved unchanged: 0.9C `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D `DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9E `0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`.
- Status vocabulary: every test row is `SPECIFIED — NOT EXECUTED`; live catalog/ACL/policy/function-owner and deployed outbox-kind/count evidence is `BLOCKED` (`OD-5`); runtime tzdata versions are `NOT VERIFIED`; open product/governance choices are `NEEDS OWNER DECISION`. No row is "passed", "green" or "verified at runtime".

**Five findings — disposition (all supported against source and prior text):**

| # | Finding | Disposition |
|---|---|---|
| 1 | Outbox inventory, deletion, redaction, verification and worker-claim predicates diverge; the delete step can delete sent rows before redaction; unknown statuses/kinds and unexpected token-bearing URLs are not handled; no measurable cleanup proof | **CORRECTED — OWNER DECISION REMAINS** — one canonical `CLASSIFY(row)` used by inventory, classification, deletion, redaction, verification and the worker gate; explicit non-sent deletion (`pending`/`sending`/`failed`/`retrying`), sent rows **redacted and never deleted** with audit metadata preserved; unknown status, invalid marker and unclassifiable rows **quarantined** and fail closed; six proof counts plus an independent raw token scan; worker disabled until independent acceptance (G-4.1–G-4.12, G-K); predicate-parity and drift controls; NT-44–NT-53. Actual deployed kinds/counts and any cleanup remain `BLOCKED` (`OD-5`). |
| 2 | DST labels cannot distinguish two UTC instants sharing a local wall clock during fall-back; the "at most one hour" loss claim is unsupported; Python/PostgreSQL tzdata parity is undetected and uncontrolled | **CORRECTED** — exact slot identity `(clinic, doctor, service, branch, UTC instant)` with IANA zone, local wall clock, offset and reliable abbreviation; exact label format with **mandatory** `(UTC±HH:MM)` and optional abbreviation, so the repeated `01:30` yields two distinct labels; unambiguous windows spanning an internal fall-back overlap return both occurrences; true loss bound is the sum of whole skipped windows (possibly a whole day); tzdata pinned, fingerprinted and compared with fail-closed `CF007`/`503`; NT-54–NT-60. No parity is claimed; the current Python engine is an oracle only. |
| 3 | 0.9E's G-H adds "OD-16 equivalence answered" to O11's four prerequisites, risking an unintended fifth Stage 5 prerequisite and confusing Stage 5 readiness with G2 evidence | **CORRECTED — OWNER DECISION REMAINS** — O11 (`APPROVE`, 2026-11-08) preserved verbatim with **exactly four** prerequisites; `OD-16` is a separate governance question that does **not** gate Stage 5 under O11; G-H corrected to the four prerequisites only; G2 stays `PARTIAL`; O11 prerequisites are **not** G2 evidence. |
| 4 | No concurrency test for two first-time bookings with the same normalized email, different phones, different idempotency keys and no existing patient | **CORRECTED** — new **NT-43** with two real connections/transactions, a barrier, the common email advisory lock, exact assertions (exactly one patient, both bookings linked, independent idempotency, no merge, no overwrite, deterministic deadlock-safe order, `CF005` on conflicting association) and its honest limitations (the one-phone patient row retains one phone; disjoint identifiers and staff paths remain exposed). `SPECIFIED — NOT EXECUTED`. |
| 5 | Cross-document references to outbox cleanup, worker activation, auth-token exposure, DST, labels, tzdata, patient dedup, locks, O11, OD-16, G-H, G2, Stage 5 and Phase 1 are inconsistent after the four corrections | **DOCUMENTARY** — forward-reference map in 0.9F §14 and this entry; 0.9C/0.9D/0.9E not edited; no OD renumbered or reused; historical statements preserved and re-pointed. |

**Canonical outbox classification (0.9F §4):**

- One definition only: `app_private.classify_outbox_row(status, kind, subject, body, sent_at)` returning `NOT_AUTH_SENSITIVE`, `AUTH_LIVE`, `AUTH_REDACTED` or a `QUARANTINE_*` reason. Inventory and verification read one view; deletion, redaction and the worker claim call the same function. Inline regex copies are forbidden.
- Precedence: unknown status → invalid marker → valid redaction → inconsistent `sent_at` → auth-like kind → token-bearing content → unclassifiable → non-auth. A classifier error is reported `QUARANTINE_UNCLASSIFIABLE`, never `NOT_AUTH_SENSITIVE`.
- Known auth kinds `password_reset`, `email_verification`; known non-auth kinds `appointment_confirmed`, `appointment_cancelled`, `appointment_rescheduled`, `payment_receipt`, `appointment_reminder`. Invitation/magic-link/OTP kinds are **not present** in the inspected source; because `kind` is free text (`String(60)`, no check constraint) the classifier still treats auth-like unknown kinds and token-bearing URLs as `AUTH_LIVE`.
- Lifecycle: `pending`/`sending`/`failed`/`retrying` + `AUTH_LIVE` → delete; `sent` + `AUTH_LIVE` → redact to the exact marker `[redacted:auth-secret]`, `last_error := NULL`, keep `sent_at`, `id`, `kind`, `recipient_email`, `dedupe_key`; unknown status/marker/inconsistent row → quarantine, no automatic mutation.
- Proof: `N0_*` before and `N_*` after with the partition identities `N_REMAIN_LIVE = 0`, `N_REMAIN_QUARANTINE = 0`, `N_UNCLASSIFIABLE = 0`, `N_TOKEN_SCAN = 0`, `N_NON_AUTH_MUTATED = 0`, `N_SENT_AUTH_AFTER = N_SENT_AUTH_BEFORE`, `N_TOTAL_AFTER = N_TOTAL_BEFORE − N_DELETED`.
- Worker: claim still filters a pinned default-deny `kind` allowlist, **and** `CLASSIFY <> AUTH_LIVE`, **and** excludes the redaction marker. G-4.1–G-4.12 and G-K must be evidenced and independently accepted before activation. The worker is not a purge tool.

**DST parity design (0.9F §5):**

- Slot identity is the UTC instant plus clinic/doctor/service/branch; local wall clock, offset and abbreviation are render-time projections and are never identity. `local_time` alone may not be used for matching, uniqueness or idempotency.
- Label: `<Ddd> <D> <Mmm> <YYYY>, <HH>:<MM> <ABBR> (UTC<±HH:MM>)`, offset mandatory, abbreviation only when unambiguous. Repeated local times must render two different labels; a local-only label is a defect.
- Boundary gaps/overlaps skip the whole window and increment a counter; an unambiguous window spanning an internal gap/overlap is not skipped and its candidates advance in UTC. Naive gap/overlap input is `CF006`; an offset-aware valid non-slot is `CF002`.
- Concrete worked example (`America/New_York`, 2026-11-01) shows `01:00 EDT (UTC-04:00)` and `01:00 EST (UTC-05:00)` as distinct slots.
- The "at most one hour" statement is **withdrawn**; the true bound is the sum of the durations of all skipped windows and can be a whole day. No availability guarantee is made.
- tzdata: pin the Python source and the PostgreSQL image digest, record both releases in a deployment manifest, compute matching fingerprints over frozen golden vectors, and fail closed with `CF007`/`503` (readiness fails) on unknown or mismatched data. Version equality alone is not parity. A tzdata update is a controlled release.

**O11 / `OD-16` / G2 / Stage 5 reconciliation (corrected):**

- O11 defers `FORCE ROW LEVEL SECURITY` to **Stage 5** and ratifies exactly four prerequisites: (1) all Phase 1 tests pass; (2) the definer ownership matrix is stable; (3) the migration/seeding role is documented; (4) a disposable-database round-trip proves maintenance still works. No fifth prerequisite exists.
- None is satisfied: P-O11-1 `BLOCKED`; P-O11-2 `BLOCKED` (`OD-5`); P-O11-3 `NEEDS OWNER DECISION` (`OD-9`); P-O11-4 `BLOCKED` (`OD-5`). G-H remains `BLOCKED`.
- `OD-16` keeps its subject (`FORCE RLS` adoption) and remains `NEEDS OWNER DECISION` on the G2/Stage 5 equivalence question only. It is **not** a G-H condition, does **not** block Stage 5 under O11, does **not** amend O11 and adds **no** G2 evidence item.
- G2 remains **`PARTIAL`**; O11's prerequisites are not G2 evidence; O10 and O12 remain `PENDING` and G2-only. `FORCE RLS` is deferred, not waived (`AF-04`).

**Patient concurrency (0.9F §7, NT-43):** same normalized email in the same clinic produces the same `patient:<clinic>:email:<E>` advisory key; full-key ascending sort places `email` before `phone`, so both requests serialize on the email key and the second re-matches the newly created patient. The test asserts exactly one patient, both appointments linked to it, independent idempotency keys, no merge, no overwrite, no `40P01`, `CF005` on conflicting phone/email association, and stable behavior under reversed identifier order and email case/whitespace differences. It is `SPECIFIED — NOT EXECUTED`. It does not prove disjoint-identifier dedup, does not cover the staff creation path, adds no unique index and does not persist both phones.

**Gate changes (0.9F §8.7):**

- `G-H` corrected — four O11 prerequisites only; `OD-16` separate; status `BLOCKED`.
- `G-J` added — before any public slot exposure: tzdata manifest, Python/PostgreSQL fingerprint parity, `CF007` fail-closed path, NT-54–NT-60 accepted. Status `BLOCKED`.
- `G-K` added — before G-F/worker activation: canonical classifier parity (NT-52) and accepted proof counts (NT-44–NT-53). Status `BLOCKED` (`OD-5`).
- `G-A`–`G-I` preserved; the sequencing rules of 0.9F §8.7 apply.

**Owner-decision continuity:** the canonical register remains 0.9E §18. `OD-1`–`OD-18` keep their subjects; no OD is renumbered or reused. `OD-6` CLOSED by `D-Q5` restoration; `OD-2` CLOSED — withdrawn; `OD-3` SUPERSEDED by `OD-10`; `OD-7` restored to rate limits/shared store/CAPTCHA; `OD-16` carries the separate equivalence question; `OD-18` is auth-email delivery. Last assigned OD is `OD-18`; the next free number, if ever needed, is `OD-19`, and it was not needed. O1–O9, O11, `D-Q2` and `D-Q5` remain authoritative and unamended.

**Tests:** every NT row (NT-01–NT-60) is **`SPECIFIED — NOT EXECUTED`**. NT-43 is the new same-email/different-phone concurrency test; NT-44–NT-53 are the outbox tests; NT-54–NT-60 are the DST/tzdata tests. Real concurrent connections are required for NT-14, NT-15, NT-17, NT-25, NT-26, NT-28, NT-40 and NT-43. The live-catalog portion and every cleanup/proof run are additionally `BLOCKED` by `OD-5`. No test was added, modified or run; no "passed by inspection" claim is made.

**Residuals still open in code (not closed by this documentation):** AF-14 raw reset/verification token written to `notification_outbox.body`; AF-15 worker claims any pending kind and uses the runtime DSN; AF-18 runtime can insert `users`; no live catalog/ACL/policy/function-owner evidence (`OD-5`); no deployed outbox kind/count inventory (`OD-5`); no rate limiter/shared store/CAPTCHA (`OD-7`); pooling mode (`OD-8`); credentials/migration job (`OD-9`); F7 old-proof requirement (`OD-14`); legacy tokens valid until expiry (`OD-13`); no DST resolver/renderer/fingerprint implemented (`G-J`); tzdata unpinned and versions `NOT VERIFIED`; no DB uniqueness constraint on patient phone/email; staff patient path unserialized; second supplied phone not persisted; quarantine resolution is manual.

**Cross-document consistency:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` §14 carries the forward-reference map for 0.9D/0.9E statements about outbox cleanup, worker activation, auth-token exposure, DST, slot labels, timezone parity, patient dedup, lock order, O11, `OD-16`, G-H, G2, Stage 5 and Phase 1. 0.9C, 0.9D and 0.9E are **not edited**; no historical verdict is rewritten; a reader follows the forward reference.

**Forbidden actions:** none performed. No commit, tag, push or merge. Only documentation was created/modified: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` (new) and this tracker entry plus the §0 row and header mention of §30. No code, SQL, migration, schema, role, grant, policy, function, credential, environment variable, database, test, worker or deployment was touched.

- **Exact next authorized step:** independent re-review of `SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md` against the 0.9E text, the 0.9C register, `0_09` §5.11/§14.5 and the five findings. After that, and only with explicit owner authorization, record the open `OD` decisions (`OD-18`, `OD-7`, `OD-4`, `OD-1`, `OD-16` equivalence, then the rest), then authorize `OD-5` baseline capture (G-D). Phase 1 feature work remains unauthorized.
- **STOP.** This entry does not authorize Phase 1, any slice, implementation, a database connection, a credential change, a deployment, a commit or a push, and it does not move G2.

## 31. Phase 0.9G status entry - outbox classifier and worker-gate final correction of the three 0.9F review findings

**Status:** Design and documentation only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, deployment, commit, push or merge was performed or changed. No database was contacted. No SQL, Alembic, pytest or other database-touching command was executed. No secret is printed. No container or worker was started. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**. O10 and O12 remain `PENDING` and G2-only.

- Full record: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` (16 sections, 3 appendices; dated 2026-11-12).
- Final status: **`0.9G DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**. This is a documentation-review status only; it is not independent approval, implementation readiness, a test result, G2 closure, Stage 5 authorization, Phase 1 authorization or production authorization.
- Input: the three defects recorded in the Phase 0.9G authorization prompt following the independent review of 0.9F. No separate 0.9F independent-review artifact exists in the working tree; this entry does not invent review evidence and does not claim that any reviewer has re-reviewed the correction.
- Artifact under correction: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md`. 0.9F is **not** edited; every correction is stated in 0.9G and anchored to the 0.9F text it supersedes (0.9G Appendix A). Historical verdicts are preserved unchanged: 0.9C `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D `DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9E `0.9E DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`; 0.9F `0.9F DOCUMENTATION CORRECTIONS COMPLETE — READY FOR INDEPENDENT RE-REVIEW`.
- Status vocabulary: every test row is `SPECIFIED — NOT EXECUTED`; live catalog/ACL/policy/function-owner, deployed outbox-kind/count and `last_error`-content evidence is `BLOCKED` (`OD-5`); target-PostgreSQL exception behavior is `NOT VERIFIED`; open product/governance choices are `NEEDS OWNER DECISION`. No row is "passed", "green" or "verified at runtime".

**Three findings - disposition (all supported against 0.9F and source):**

| # | Finding | Disposition |
|---|---|---|
| F1 | 0.9F carries two incompatible worker eligibility predicates: C-9/G-4.10 use `CLASSIFY <> AUTH_LIVE`, while the conceptual claim uses `CLASSIFY = NOT_AUTH_SENSITIVE`. Inequality admits every `QUARANTINE_*` row, so a quarantined pending row could be claimed and delivered. | **CORRECTED — EVIDENCE REMAINS BLOCKED** - one normative rule: a row is eligible **only** when `status='pending'`, due, in the exact frozen kind allowlist, and `CLASSIFY_V2(...) IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE'`, with no marker/`last_error` inconsistency. `AUTH_LIVE`, `AUTH_REDACTED`, every `QUARANTINE_*` (including future ones), NULL, empty/unexpected text and unevaluable results are ineligible. A classifier exception or escaping statement error yields **zero claims** and a fatal tick. No function parameter beyond `p_limit`, GUC, startup flag, env var, config value, table column, allowlist entry, admin endpoint or "force/debug/legacy" mode can widen eligibility; `p_limit` must be positive and capped. New gates G-4.13-G-4.16; NT-61-NT-70. |
| F2 | The authentication-kind regex is defined twice and diverges: 0.9F §4.2.2 includes `confirm`; Appendix C's `AUTH_KIND_RE` omits it. The same row can classify differently depending on which text is implemented. | **CORRECTED** - exactly one authoritative `AUTH_KIND_RE_V1` (includes `confirm`), stated once in 0.9G §5.2 and referenced by identifier everywhere. Exact single precedence: status → marker/`sent_at` integrity → valid/re-redacted sent row → **exact** `KNOWN_NON_AUTH_KINDS_V1` + token-free content → `AUTH_KIND_RE_V1` → token-bearing content → non-auth. The exception list is exact equality only; no substring/prefix/suffix/wildcard rule. `appointment_confirmed` is non-auth only via the exact exception and only when no field is token-bearing; unknown `confirm_account`, `account_confirmation`, `email_confirm` and plural/near-miss variants are `AUTH_LIVE`; mixed case uses `lower(kind)`. A migration-time digest assertion is specified to prevent drift. NT-71-NT-78. |
| F3 | `last_error` is written from provider exceptions (`str(exc)[:1000]`) and can echo payload, but 0.9F's classifier and raw token scan inspect only `subject` and `body`. A token echoed only in `last_error` escapes classification and post-cleanup verification. | **CORRECTED — EVIDENCE REMAINS BLOCKED** - canonical signature becomes `app_private.classify_outbox_row(p_status,p_kind,p_subject,p_body,p_last_error,p_sent_at)`; every call site passes six inputs, and a five-argument call is a defect. One `TOKEN_CONTENT_RE_V1` applies identically to `subject`, `body` and `last_error` (query/fragment/encoded parameter names, bearer, JWT, reset/verify/invite/magic paths, OTP/credential assignments, provider echoes). Lifecycle is explicit per status/kind: non-sent `AUTH_LIVE` is deleted; sent `AUTH_LIVE` is never deleted, redacts `subject`/`body` to `[redacted:auth-secret]` and sets `last_error := NULL` while preserving `id`, `clinic_id`, `kind`, `recipient_email`, `dedupe_key`, `attempts`, `sent_at`, `scheduled_at` and status; a marker row with token-bearing `last_error` is `AUTH_LIVE` and re-redacted, not deleted; unknown status/marker/unclassifiable rows are quarantined without automatic mutation. Raw verification covers three fields and adds mandatory `N_TOKEN_SCAN_LAST_ERROR = 0`. The worker refuses any row whose `last_error` is token-bearing or marked. NT-79-NT-90. |

**Canonical worker eligibility (0.9G §4.2, §8.2):**

- `worker_eligible(row) := status='pending' AND scheduled_at <= now() AND kind = ANY(ALLOWLIST_V1) AND CLASSIFY_V2(row) IS NOT DISTINCT FROM 'NOT_AUTH_SENSITIVE' AND subject IS DISTINCT FROM '[redacted:auth-secret]' AND body IS DISTINCT FROM '[redacted:auth-secret]' AND last_error IS DISTINCT FROM '[redacted:auth-secret]'`.
- The allowlist is necessary, never sufficient; it cannot rescue an unsafe classification. The claim set must be a subset of the inventory's `NOT_AUTH_SENSITIVE` set; any `QUARANTINE_*` member is a parity defect.
- `IS NOT DISTINCT FROM` is deliberate: NULL yields false and is auditable/testable. No override surface exists.

**Authoritative regex and precedence (0.9G §5.2-§5.4):**

- `AUTH_KIND_RE_V1 := (reset|verif|invit|magic|otp|one[-_]?time|token|auth|password|login|sign[-_]?in|credential|mfa|2fa|confirm)` — case-insensitive substring match on `lower(kind)`; the literal is written once and every other section, table, test and Appendix C reference uses the identifier only.
- `KNOWN_NON_AUTH_KINDS_V1 := {appointment_confirmed, appointment_cancelled, appointment_rescheduled, payment_receipt, appointment_reminder}` — exact equality, content-checked, evaluated before the regex.
- `confirm` is resolved explicitly: known benign `appointment_confirmed` is non-auth only via the exact exception when no field is token-bearing; unknown confirmation-related kinds are `AUTH_LIVE`; a known non-auth kind with token content is `AUTH_LIVE`; unknown kinds with auth-shaped or token-bearing content never become safe by default.

**`last_error` contract (0.9G §6):**

- Classification inputs: `status`, `kind`, `subject`, `body`, `last_error`, `sent_at` — exactly six, no optional content field.
- Detection families are identical to `subject`/`body`; provider text is untrusted external text and is never assumed safe because it came from an external service.
- Non-sent `AUTH_LIVE`: delete under the quiesce/backup/owner-authorization gate; the token leaves with the row.
- Sent `AUTH_LIVE`: never delete; markers on subject/body; `last_error := NULL`; audit metadata preserved; re-classification must return `AUTH_REDACTED`.
- Non-auth kind with token-bearing `last_error`: `AUTH_LIVE`; same lifecycle; never claimable.
- Unknown status/inconsistent row: quarantine; no automatic delete/redact/delivery; manual resolution required.
- Approved `last_error` redaction representation is **`NULL`**; the marker is not approved for `last_error`; a marker in `last_error` is `QUARANTINE_INVALID_MARKER`.
- Verification: `N_TOKEN_SCAN` over three fields, plus mandatory `N_TOKEN_SCAN_LAST_ERROR = 0`; `N_REMAIN_LIVE=0`, `N_REMAIN_QUARANTINE=0`, `N_UNCLASSIFIABLE=0`, `N_NON_AUTH_MUTATED=0`, `N_SENT_AUTH_AFTER=N_SENT_AUTH_BEFORE`, `N_TOTAL_AFTER=N_TOTAL_BEFORE-N_DELETED`. Truncation at 1,000 characters can split a token; the scan is detection, not proof of absence, and `OD-13` rotation remains the true mitigation.

**Tests:** all NT rows remain **`SPECIFIED — NOT EXECUTED`**. NT-52 is extended by NT-68 (five-consumer parity including the exact claim predicate) and NT-53 by NT-67/NT-89 (classifier exception and residual `last_error` token). New rows: NT-61-NT-70 (F1 eligibility/override), NT-71-NT-78 (F2 regex/`confirm`/single-literal), NT-79-NT-90 (F3 `last_error` classification, lifecycle, redaction and scan). No test was added, modified or run; no "passed by inspection" claim is made.

**Gates:** `G-A`-`G-I`, `G-J` and `G-K` are preserved; `G-K` is strengthened to require classifier parity, exact eligibility, no override, three-field scan (`N_TOKEN_SCAN_LAST_ERROR=0`) and accepted proof counts before `G-F`/worker activation. New additive gates: G-4.13 (exact eligibility), G-4.14 (no override), G-4.15 (`p_limit` guard), G-4.16 (classifier failure → zero claims), G-4.17 (`last_error` in signature and every call site), G-4.18 (marker row with token-bearing `last_error` re-redacted, not deleted). Every gate is `BLOCKED` or `SPECIFIED — NOT EXECUTED`; the worker remains disabled.

**Preserved 0.9F decisions:** one canonical classifier concept and inventory view; explicit non-sent deletion by status; sent rows never deleted; fixed redaction marker with audit metadata preserved; quarantine for unknown status/marker/`sent_at` anomalies; proof-count partition with independent raw scan; pinned default-deny allowlist; G-4.1-G-4.12; G-J; O11 verbatim with exactly four prerequisites; `OD-16` separate and non-blocking; G2 `PARTIAL`; O10/O12 `PENDING`.

**Owner-decision continuity:** the canonical register remains 0.9E §18. `OD-1`-`OD-18` keep their subjects; no OD is renumbered or reused; no new OD is created. Last assigned OD is `OD-18`; the next free number, if ever needed, is `OD-19`, and it was not needed. Open items include `OD-4` (`last_error` retention/failure semantics), `OD-7`, `OD-8`, `OD-9`, `OD-13`, `OD-17`, `OD-18` and the `OD-16` equivalence question (`NEEDS OWNER DECISION`, separate and non-blocking to O11).

**Residuals still open in code (not closed by this documentation):** AF-14 raw reset/verification token written to `notification_outbox.body`; AF-15 worker claims any pending kind and uses the runtime DSN; AF-18 runtime can insert `users`; `last_error` receives `str(exc)[:1000]` from the provider; no canonical function/view/allowlist/migration/gates deployed; no live catalog/ACL/policy/function-owner evidence (`OD-5`); no deployed outbox kind/count/`last_error` inventory (`OD-5`); target-PostgreSQL classifier exception behavior `NOT VERIFIED`; `sending`/`retrying` are proposed only and not in the current enum; provider truncation can split a token; quarantine resolution is manual.

**Cross-document consistency:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` §13 carries the forward-reference map for the superseded 0.9F statements about `CLASSIFY <> AUTH_LIVE`, `AUTH_KIND_RE`, `confirm`, `last_error`, `worker_claim_outbox`, inventory, cleanup, sent-row redaction, token verification, G-K/G-F, NT-52/NT-53 and worker activation. 0.9C, 0.9D, 0.9E and 0.9F are **not edited**; no historical verdict is rewritten; a reader follows the forward reference.

**Forbidden actions:** none performed. No commit, tag, push or merge. Only documentation was created/modified: `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` (new) and this tracker entry plus the §0 row and header mention of §31. No code, SQL, migration, schema, role, grant, policy, function, credential, environment variable, database, test, worker or deployment was touched.

- **Exact next authorized step:** independent re-review of `SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md` against the 0.9F text, the 0.9C register, `0_09` §5.11/§14.5 and the three findings. After that, and only with explicit owner authorization, record the open `OD` decisions (`OD-18`, `OD-4`, `OD-7`, `OD-1`, `OD-16` equivalence, then the rest), then authorize `OD-5` baseline capture (G-D) and the `G-K` outbox proof before `G-F` activation. Phase 1 feature work remains unauthorized.
- **STOP.** This entry does not authorize Phase 1, any slice, implementation, a database connection, a credential change, a deployment, a commit or a push, and it does not move G2.

## 32. Phase 0.9H status entry — outbox encoded-token detection, cleanup-proof and status-enum correction of the three 0.9G review findings

**Date:** 2026-11-12
**Scope:** Phase 0.9H targeted documentation correction only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker or deployment was changed or executed. No database was contacted and no SQL, Alembic, pytest or container command was run. No commit, tag, push or merge. Phase 1 remains **unauthorized**. G2 remains **`PARTIAL`**. O10/O12 remain `PENDING`. Worker activation remains **disabled**.
**Deliverables:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md` (new) and this append-only entry plus the header §32 mention and the §0 0.9H row.
**Artifact under correction:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9G.md`. 0.9C, 0.9D, 0.9E, 0.9F and 0.9G are **not edited**; every superseded statement is re-pointed in 0.9H §7 and §12.

**Pre-edit inspection and Git state.** Branch `main`; HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d` (`first commit`); the tracker was already `M`; 0.9B–0.9G, `0_08B`, `0_08C`, `0_09`, `0_09A_OWNER_GUIDE` and the Phase 1 pre-implementation gate were untracked. 0.9G is 86,992 bytes, 1,181 lines, SHA-256 `2A05708224D1EA01810B770A8DAFD40B71A8B275E03CB588382E02F359A1EE88`. Source facts read directly: `OutboxStatus` at `backend/app/models/enums.py:84-87` is exactly `pending|sent|failed`; `NotificationOutbox` at `backend/app/models/platform.py:47-70` stores `status` through `enum_column(OutboxStatus, "outbox_status")` at lines 64-66; `backend/app/db/types.py:9-17` uses `native_enum=False`, `length=40`, `create_constraint=True`, `validate_strings=True`; the initial migration `backend/alembic/versions/a39c3680c0c7_initial_schema.py:403-452` creates the status column at lines 417-425 as a bounded character column with a three-value check and `native_enum=False`; no later revision alters it. This is **migration-source intent**, not live-catalog evidence. The deployed column type, constraint text, labels and row values are `BLOCKED — OD-5`. `process_outbox` at `backend/app/services/notifications.py:232-262` selects only `pending`, sets `failed` after five attempts and `sent` on success; it is unchanged and remains disabled. A Python enum is not evidence about the deployed database.

**F4 — encoded-token detection (corrected).** 0.9G's `TOKEN_CONTENT_RE_V1` matches literal delimiters, parameter names, paths, bearer and JWT shapes only; `%3Ftoken%3D`, `%74%6F%6B%65%6E%3D`, `%2Freset-password%3F`, mixed-case escapes and double encoding escape it, and 0.9G §6.7 applies the regex directly to `subject`, `body` and `last_error`. 0.9H selects **Option A — bounded canonical decoding** and wraps the unchanged regex in one detector, `app_private.detect_token_content_v1(p_field text)`, returning `TOKEN_PRESENT`, `TOKEN_ABSENT` or `UNSAFE_TO_DECODE`. The literal scan runs first; decoding triggers only on a well-formed `%HH`; at most two strict left-to-right passes are allowed; mixed-case hex is accepted; a malformed escape, invalid strict UTF-8, `%00` or a residual `%HH` after depth 2 returns `UNSAFE_TO_DECODE`; any detector error is fatal and never `TOKEN_ABSENT`; decoded text is never stored, normalized or used for mutation. `UNSAFE_TO_DECODE` resolves to `QUARANTINE_UNCLASSIFIABLE` unless an earlier precedence step yields `AUTH_LIVE` or a status/marker quarantine. The detector covers literal parameters, encoded delimiters (`%3F`, `%26`, `%23`), encoded parameter names, encoded reset/verify/invite paths, mixed-case escapes, double encoding, bearer, JWT, fragments and malformed input; triple-or-deeper encoding that leaves a residual escape quarantines; ordinary text such as `50% off` and `100%25` stays `TOKEN_ABSENT`. Detection is a minimum set, not a proof of absence: non-percent encodings, deeper forms that decode to plain text without a residual escape, truncation, provider transformation and cross-field splits remain outside the guarantee, and `OD-13` rotation remains the true mitigation. `CLASSIFY_V3`, inventory, delete/redact decisions, post-cleanup scan, claim and all tests use the same detector; a direct `~ TOKEN_CONTENT_RE_V1` in an executable predicate is a defect (NT-104). The regex stays single-sourced in 0.9G §6.2.

**F5 — sent-row proof (corrected).** 0.9G asserts `N_SENT_AUTH_AFTER = N_SENT_AUTH_BEFORE`, but the before count is sent `AUTH_LIVE` (`L`) and the after count is all sent `AUTH_REDACTED`, which is `R + L` when `R` pre-existing redacted rows exist. The equality is false whenever `R > 0`. 0.9H defines four disjoint sent cohorts: `S_L` (sent live), `S_R` (sent redacted), `S_Q` (sent quarantine) and `S_N` (sent non-auth), and the valid identities `N_SENT_AUTH_REDACTED_AFTER = N_SENT_AUTH_REDACTED_BEFORE + N_SENT_AUTH_LIVE_BEFORE`, `N_SENT_AUTH_LIVE_AFTER = 0`, `N_SENT_TOTAL_AFTER = N_SENT_TOTAL_BEFORE`, `N_REDACTED_THIS_RUN = N_SENT_AUTH_LIVE_BEFORE`. Row-id set algebra proves which rows moved: `S_L' = ∅`, `S_R' = S_R ⊎ S_L`, `S_Q' = S_Q`, `S_N' = S_N`, `id(after) = id(before) − D`. The normative run is one `BEGIN ISOLATION LEVEL REPEATABLE READ` transaction with `LOCK TABLE public.notification_outbox IN SHARE ROW EXCLUSIVE MODE` taken immediately after `BEGIN`, baseline export, redaction of sent live rows, deletion of non-sent live rows with `status IN ('pending','failed')`, after export, count and row-set checks, commit only on success, then independent read-only verification while quiesce is still held. Workers/schedulers are quiesced first; writers block; readers are not blocked; retries recapture the baseline; counts are per run; a second committed run is idempotent; malformed markers and unknown statuses remain quarantine and block activation. The ten required fixtures are NT-105–NT-114 with expected before/after counts and row identities; NT-109 is the counterexample that fails the old identity (`2 + 2 = 4` vs `4 = 2`), and NT-105 shows why a first-run-only fixture masked the defect. The old single pair is withdrawn.

**F6 — current versus future status (corrected).** 0.9G's `KNOWN_STATUSES_V1` and executable delete predicate include `sending` and `retrying`, but the current source enum and initial migration define only `pending`, `sent`, `failed`. 0.9H separates two contracts. **Contract A (current, executable):** `CURRENT_STATUSES_V1 := ('pending','sent','failed')`; `CURRENT_NON_SENT_V1 := ('pending','failed')`; `sent` follows redaction; a non-sent live row is deletable only under `pending|failed`; the claim is `status='pending'`; every other persisted value — `sending`, `retrying`, `expired`, `paused`, empty, mixed-case or NULL — is `QUARANTINE_UNKNOWN_STATUS`, is not claimed/deleted/redacted/delivered, and blocks activation. **Contract B (future only, non-executable):** `FUTURE_STATUSES_PROPOSED := ('sending','retrying')` may appear in an executable predicate only after nine prerequisites: explicit owner authorization; a migration with tested rollback; updated ORM/enum; defined worker transitions/lease/stale reclamation; a versioned classifier status set; updated cleanup semantics per state; updated verification cohorts; new negative/idempotency/concurrency tests; and independent review. A Python enum change does **not** alter the deployed constraint. Live schema evidence remains `BLOCKED — OD-5`; deployed values outside the three-value set are `NOT VERIFIED`.

**Precedence and controls.** `CLASSIFY_V3` applies, in order: current-status check; marker in `last_error`; one-sided marker; marker on non-sent; `sent` without `sent_at`; non-sent with `sent_at`; sent + both markers + detector `TOKEN_ABSENT` → `AUTH_REDACTED`; same + `TOKEN_PRESENT` → `AUTH_LIVE` (re-redact); same + `UNSAFE_TO_DECODE` → `QUARANTINE_UNCLASSIFIABLE`; exact non-auth kind with three `TOKEN_ABSENT` results → `NOT_AUTH_SENSITIVE`; auth-kind regex → `AUTH_LIVE`; any `TOKEN_PRESENT` → `AUTH_LIVE`; any `UNSAFE_TO_DECODE` → `QUARANTINE_UNCLASSIFIABLE`; otherwise `NOT_AUTH_SENSITIVE`; any function error → `QUARANTINE_UNCLASSIFIABLE`. The claim predicate is otherwise unchanged and adds nothing that can widen eligibility. New controls C-22 (one detector), C-23 (decode fail-closed), C-24 (current status set only), C-25 (cohort/row-id proof) and C-26 (locked run and signed exports) are added; C-1–C-21 are preserved with textual refinements. New gates G-4.19 (shared detector), G-4.20 (decode fail-closed), G-4.21 (current status set) and G-4.22 (cohort/row-id proof) are additive to G-4.13–G-4.18; `G-K` is strengthened to require `N_TOKEN_DECODE_UNSAFE=0`, the four-cohort identities and row-set evidence. All gates remain `BLOCKED` or `SPECIFIED — NOT EXECUTED`.

**Tests.** NT-91–NT-104 cover F4 (literal, encoded delimiters, encoded names, encoded paths, mixed case, double encoding, triple encoding, malformed, invalid UTF-8, NUL, bearer/JWT, fragment, benign percent text and shared-semantics audit). NT-105–NT-114 cover F5 (the ten fixtures and the old-identity counterexample). NT-115–NT-120 cover F6 (current values, non-sent cleanup set, `sending`/`retrying` as unknown, forced future-status rows, source/migration parity and NULL/empty/mixed-case values). NT-86 is retained and read through the detector. **Every new row is `SPECIFIED — NOT EXECUTED`**; no test code was added, modified or executed, and no test is reported as passed.

**Cross-document reconciliation.** 0.9H §12 maps every affected reference: 0.9G §5.4/§6.4–§6.7/§8.1/§10.2/§11.1/Appendix C and the corresponding 0.9F §4.2.1/§4.3/§4.5/NT-46/AC-OB-3/Appendix C statements are superseded for F4–F6 only; 0.9E §7.3 step 3 and 0.9D §15.2 are read as historical/future references; `STAGE4_SECURITY_REMEDIATION_DESIGN.md` is reference only and not adopted. 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D, 0.9E, 0.9F and 0.9G remain `READY FOR INDEPENDENT RE-REVIEW`. No OD is created, reused or renumbered; the last assigned OD remains `OD-18`, `OD-19` is unused, and `OD-5` remains blocking for all live evidence.

**Forbidden actions:** none performed. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker or deployment was touched. No database was contacted; no SQL, Alembic, pytest or container command was executed. No commit, tag, push or merge. 0.9C–0.9G were not written during 0.9H; 0.9G matches its pre-edit SHA-256 `2A0570…A1EE88`; this tracker entry is append-only and §§1–§31 are preserved.

**Residuals still open:** AF-14 (raw auth token in `notification_outbox.body`), AF-15 (worker claims any pending kind and uses the runtime DSN), AF-18 (runtime can insert `users`), provider `last_error` text, no deployed decoder/classifier/view/allowlist/gates, no live catalog or outbox inventory (`OD-5`), target-PostgreSQL decoder behavior `NOT VERIFIED`, `OD-4`/`OD-7`/`OD-8`/`OD-9`/`OD-13`/`OD-16`/`OD-17`/`OD-18` open, and `sending`/`retrying` still future-only.

- **Exact next authorized step:** independent re-review of `SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md` against 0.9G, the 0.9C register and F4–F6. After that, and only with explicit owner authorization, record the open `OD` decisions, then authorize `OD-5` baseline capture (G-D) and the strengthened `G-K` outbox proof before `G-F` activation. Phase 1 feature work remains unauthorized.
- **STOP.** This entry does not authorize Phase 1, any slice, implementation, a database connection, a credential change, a deployment, a commit or a push, and it does not move G2.

## 33. Phase 0.9I status entry — malformed-percent detector semantics and row-identity evidence correction of the two 0.9H review findings

**Date:** 2026-11-13
**Scope:** Phase 0.9I targeted documentation correction only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, container or deployment was changed or executed. No database was contacted and no SQL, Alembic, pytest or container command was run. No commit, tag, push or merge. Phase 1 remains **unauthorized**. G2 remains **`PARTIAL`**. O10/O12 remain `PENDING`. Worker activation remains **disabled**. `OD-5` remains **`BLOCKED`**.
**Deliverables:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9I.md` (new) and this append-only entry plus the header §33 mention and the §0 0.9I row.
**Artifact under correction:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9H.md`. 0.9C, 0.9D, 0.9E, 0.9F, 0.9G and 0.9H are **not edited**; every superseded statement is re-pointed in 0.9I §6, §10 and Appendix A. The valid 0.9H F4–F6 corrections are preserved.

**Pre-edit inspection and Git state.** Branch `main`; HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d` (`first commit`); the tracker was already `M`; 0.9B–0.9H, the 0.9C gate and the Phase 1 pre-implementation gate untracked; no tracked backend change. Pre-edit hashes: 0.9C `a472f601ac46d4230eaffd89ea277e9dd6def4b4026a7218fb0a08df8e1b59f1` (57,430 bytes); 0.9D `b8d4a3249bb1c1623602c76c718fb0527d2488e54adcd539875e9e4b68cfb399` (181,465); 0.9E `3cc9bf6e64e19c5c4c13436bdd4f7cb3e602b2a0df9fe12f8b1b2ef5c48b0051` (117,333); 0.9F `c6521cbc2a33b59ae2c5edfdd1775deecd8514fb886f3e95b95332960693048d` (134,590); 0.9G `2a05708224d1ea01810b770a8dafd40b71a8b275e03cb588382e02f359a1ee88` (86,992); 0.9H `5f4097e80c2065ec31cad05bbdb8139590a1fb99e49f36e55f3bfe4fff8a68e2` (97,704 bytes, 1,193 lines); tracker `c0025a4ceee358b26f9c8d926cc2c78bab0a48da8fc4983723435c2f3bc8fa89` (158,944 bytes, LF-only, no BOM, no CR, last byte `.`).

**F7 — malformed-percent detector semantics (0.9H §4.3, §4.5 row 10, §9.1 NT-98).** 0.9H rule 2 and the algorithm return `TOKEN_ABSENT` when the field has no well-formed `%HH`; rule 3 and NT-98 expect `%A`, a trailing `%` and `%ZZ` to return `MALFORMED_ESCAPE`/`UNSAFE_TO_DECODE`; coverage row 10 conflates malformed-only with mixed. The three texts cannot all hold. 0.9I defines three mutually exclusive and exhaustive field classes over the exact stored characters: **ordinary** (`not has_wf`), **valid-only** (`has_wf and not has_mf`) and **mixed** (`has_wf and has_mf`), where `WF` is the set of `%` followed by two hex digits `[0-9A-Fa-f]` and `MF` is every other `%`. **Decision:** malformed-only text is ordinary percent text and resolves to `TOKEN_ABSENT` after the literal scan; mixed text resolves to `UNSAFE_TO_DECODE` before any decode pass; valid-only text is strictly decoded at most twice; invalid UTF-8, `%00`/NUL and a residual escape after depth 2 remain `UNSAFE_TO_DECODE`. Behaviour is fixed for `50% off`, `100%`, `100%25`, `%`, `%A`, `%ZZ`, `%GG`, `%%`, `%3Ftoken%3G`, `%3Ftoken%3Dvalue%`, `%25253Ftoken%25253D`, `%3ftoken%3d...`, `%00token`, `%FF%FE`, `%%41`, `%2541` and literal token URLs. **Justification:** a field with no valid escape cannot decode to any byte, so malformed-only text cannot hide a token beyond the literal scan; mixed text is exactly where a permissive and a strict decoder disagree, so it fails closed; and quarantining all bare-percent prose would flood quarantine and train operators to skip it. **Coverage:** no covered form loses detection — every encoded form 0.9H claims contains at least one well-formed `%HH`; row 10 is split, not deleted. `N_PCT_MALFORMED_ONLY` is recorded as a diagnostic and is **not** an activation gate. All nine consumers (classifier, inventory, delete, redact, raw scan, claim, NT corpus, verifier, Appendix C) use the one detector. NT-98 is corrected to mixed-only; NT-121 (malformed-only ordinary), NT-122 (valid-only benign decode), NT-123 (boundary matrix) and NT-124 (shared semantics/Appendix parity) are added.

**F8 — row-identity evidence (0.9H §5.4, §10.2, Appendix C).** 0.9H exports only `(id, status, classification, sent_at)` plus marker flags, yet §5.4 requires per-row proof that `subject`/`body` are exactly `[redacted:auth-secret]`, `last_error IS NULL`, and every audit field is unchanged; a hash of that projection cannot prove those predicates, and the obvious fix of adding raw fields would export tokens, recipient addresses and provider text. 0.9I defines `ROW_EVIDENCE_V1`: one NDJSON record per row per capture with 19 fields in fixed order — `evidence_version`, `run_id`, `phase`, `row_id`, `status`, `classification`, `sent_at`, `subject_fp`, `body_fp`, `last_error_fp`, `subject_is_marker`, `body_is_marker`, `last_error_is_marker`, `last_error_is_null`, `subject_scan`, `body_scan`, `last_error_scan`, `audit_fp`, `record_fp`. Fingerprints are domain-separated SHA-256 over `u32be`-length-prefixed UTF-8, with explicit NULL (`0x00`) versus present (`0x01 || LEN || bytes`) so NULL, empty string and field-boundary shifts are distinguishable; `canon_ts` renders UTC with six fractional digits independently of session `TimeZone`; `audit_fp` covers `clinic_id`, `kind`, `recipient_email`, `dedupe_key`, `attempts`, `scheduled_at`, `created_at` (there is no `updated_at` on `notification_outbox`); `record_fp` covers fields 1–18 except `phase` and itself, so an unchanged row has equal `record_fp` across captures and a redacted row must differ. Files are LF, UTF-8 without BOM, sorted by `row_id`, no trailing newline. `SHA-256(before.ndjson)` is recorded **before** any mutation; the after capture and hash are taken before `COMMIT`; independent verification recomputes every fingerprint and row-set identity rather than trusting the report, and reports `MEETS CONTRACT`/`FAILS CONTRACT` (an evidence disposition, not a test result). No raw token, token-bearing content or PII appears in ordinary evidence; the unkeyed-fingerprint confirmation-attack residual is recorded and a keyed mode is left as an unnumbered owner decision, not a new OD. NT-105–NT-114 keep their fixtures and gain mandatory evidence assertions; NT-125 (record completeness), NT-126 (canonicalization/NULL/boundary), NT-127 (privacy/no raw sentinel), NT-128 (hash-before-mutation and capture order), NT-129 (independent verification/row-set proof), NT-130 (versioning/collision) and NT-131 (Appendix C parity) are added.

**Tests.** NT-98 is corrected; NT-121–NT-124 and NT-125–NT-131 are new. NT-105–NT-114 are amended without renumbering. **Every touched row is `SPECIFIED — NOT EXECUTED`**; no test code was added, modified or executed, and no test is reported passed. The next free NT identifier is **NT-132**. NT-01–NT-104 other than NT-98 are unchanged by 0.9I.

**Preservation.** 0.9C, 0.9D, 0.9E, 0.9F, 0.9G and 0.9H match their pre-edit SHA-256 values above byte-for-byte after 0.9I; 0.9B and the Phase 0 documents are untouched. This entry is append-only; the header §32 sentence is extended with a §33 mention and the §0 table gains one 0.9I row. §§1–§32 are preserved. 0.9I is 103,627 bytes, 1,168 lines, UTF-8 without BOM, LF-only, no HTML comments and no placeholder tokens.

**Preserved verdicts, gates and decisions.** 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D, 0.9E, 0.9F, 0.9G and 0.9H remain `... READY FOR INDEPENDENT RE-REVIEW`. G2 remains **`PARTIAL`**; O10/O12 remain `PENDING` and G2-only; O1–O9/O11, `D-Q2`, `D-Q5` and O11's four prerequisites are untouched; `OD-5` is still the sole execution blocker; `OD-16` remains `NEEDS OWNER DECISION` and separate; `OD-4`, `OD-7`, `OD-8`, `OD-9`, `OD-13`, `OD-17` and `OD-18` remain open. No OD is created, renumbered, reused or closed; the last assigned OD remains `OD-18` and `OD-19` is unused.

**Forbidden actions:** none performed. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker or deployment was touched. No database was contacted; no SQL, Alembic, pytest or container command was executed. No commit, tag, push or merge. 0.9C–0.9H were not written during 0.9I.

**Residuals still open:** malformed-only text is not decoded (out of the claimed coverage set); mixed text quarantines until manually resolved; depth is two; no decoder/classifier/evidence generator/verifier exists and target-PostgreSQL behaviour is `NOT VERIFIED`; unkeyed fingerprints allow a low-entropy confirmation attack, mitigated only by access control; evidence retention and keyed mode need owner decisions; live catalog, status values, constraints and outbox content remain `BLOCKED — OD-5`; AF-14, AF-15 and AF-18 remain open.

- **Exact next authorized step:** independent re-review of `SR02_PHASE1_DESIGN_REMEDIATION_0_9I.md` against 0.9H, the 0.9C register and F7/F8. After that, and only with explicit owner authorization, record the open `OD` decisions, then authorize `OD-5` baseline capture (G-D) and the strengthened `G-K` outbox proof before `G-F` activation. Phase 1 feature work remains unauthorized.
- **STOP.** This entry does not authorize Phase 1, any slice, implementation, a database connection, a credential change, a deployment, a commit or a push, and it does not move G2.

## 34. Phase 0.9J status entry - independent row-evidence attestation and integrity correction of the F9/F10 findings from the review of 0.9I

**Date:** 2026-11-13
**Scope:** Phase 0.9J targeted documentation correction only. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker, container or deployment was changed or executed. No database was contacted and no SQL, Alembic, pytest or container command was run. No cleanup, redaction, deletion or evidence capture was performed. No commit, tag, push, merge or rebase. Phase 1 remains **unauthorized**. G2 remains **`PARTIAL`**. O10/O12 remain `PENDING`. Worker activation remains **disabled**. `OD-5` remains **`BLOCKED`**.
**Deliverables:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` (new) and this append-only entry plus the header §34 mention and the §0 0.9J row.
**Artifact under correction:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9I.md`. 0.9C-0.9I are **not edited**; every superseded statement is re-pointed in 0.9J §6, §10 and Appendix A. The valid F7 detector v4 correction and the valid `ROW_EVIDENCE_V1` record format (19 fields, order, domains, `OPT`/`BOOL`/`HASH`, `canon_ts`, `record_fp` excluding `phase`) are preserved unchanged.

**Pre-edit inspection and Git state.** Branch `main`; HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d` (`first commit`); the tracker was already `M`; 0.9B-0.9I, the 0.9C gate and the Phase 1 pre-implementation gate untracked; no tracked backend change. Pre-edit hashes: 0.9C `a472f601ac46d4230eaffd89ea277e9dd6def4b4026a7218fb0a08df8e1b59f1` (57,430 bytes); 0.9D `b8d4a3249bb1c1623602c76c718fb0527d2488e54adcd539875e9e4b68cfb399` (181,465); 0.9E `3cc9bf6e64e19c5c4c13436bdd4f7cb3e602b2a0df9fe12f8b1b2ef5c48b0051` (117,333); 0.9F `c6521cbc2a33b59ae2c5edfdd1775deecd8514fb886f3e95b95332960693048d` (134,590); 0.9G `2a05708224d1ea01810b770a8dafd40b71a8b275e03cb588382e02f359a1ee88` (86,992); 0.9H `5f4097e80c2065ec31cad05bbdb8139590a1fb99e49f36e55f3bfe4fff8a68e2` (97,704); 0.9I `7ffbbdb3f10ba5ac70f1346fc468b4a093b12bbb32cb38b87ed7ec936f8b44ee` (103,627); tracker `db9ca3526be494d6e438be1187db93ffd2763cdb786a7f3e39ba9fa453fa6612` (170,173 bytes, LF-only, no BOM, no CR, last byte `.`).

**F9 - independent verification against actual row state.** 0.9I's verifier recomputed `record_fp` from the record's own fields, recomputed the file hash from the same bundle, and treated `audit_fp` as an opaque equality token. Every input came from the producer's bundle, so a fabricated but internally consistent record passed, and a `true` marker boolean was accepted as marker proof. 0.9J defines a six-layer trust boundary: **L1** file-format validity; **L2** record self-consistency (`record_fp` recomputation only); **L3** file-hash integrity against the manifest; **L4** evidence-to-actual-row correspondence, derived DB-side; **L5** capture authenticity through an anchored manifest and ordered events; **L6** final row-set and cleanup contract. L1-L3 are prerequisites, never substitutes for L4; a self-hash proves byte integrity, not database origin. The verifier must use a separate read-only principal, its own transaction and its own read view, and must derive every evidence field from the actual row: `subject_fp`/`body_fp`/`last_error_fp`; `subject_is_marker`/`body_is_marker`/`last_error_is_marker`/`last_error_is_null`; the three detector tri-states; all seven `audit_fp` tuple elements plus the whole tuple; `sent_at`; `status`; recomputed classification; and row presence. The **before** contract establishes the verifier view before the first mutation, preferably through an exported `REPEATABLE READ` snapshot or an ordered barrier under the producer's `SHARE ROW EXCLUSIVE` lock and quiesce; rows later deleted are validated while they still exist. The **after** contract covers every survivor, redacted row, unchanged row and deleted-row absence. The DB-side comparison design returns only `(row_id, field_name, match, reason_code)` or a raw-content-free derived view; it never returns `subject`, `body`, `last_error`, `recipient_email`, `dedupe_key`, `clinic_id` or `kind`. Dispositions are `FAILS CONTRACT`, `INCOMPLETE — BLOCKED`, `MEETS CONTRACT` and `NOT PERFORMED`, with `FAILS` over `INCOMPLETE` over `MEETS`; any unvalidated required field, missing verifier, missing anchor or missed before window is `INCOMPLETE — BLOCKED` and can never become `MEETS CONTRACT`. The residual that a compromised database server can lie to both producer and verifier is recorded, not hidden.

**F10 - tamper-resistant evidence anchoring.** 0.9I stored the before/after hashes and the verifier result in the same mutable bundle as the files, so whoever could rewrite a file could rewrite its hash, and nothing bound `phase` to a file even though `phase` is excluded from `record_fp`. 0.9J defines `EVIDENCE_MANIFEST_V1`, which binds `run_id`, `attempt_id`, branch, commit, dirty state, a non-secret database/environment identity, evidence version, deployed detector/classifier/comparison digests, exactly one `before` and one `after` phase binding `(phase, filename, sha256, bytes, row_count)`, the ordered capture events, retention class and anchor reference; and `VERIFICATION_ATTESTATION_V1`, which binds the manifest digest, anchor receipt, verifier identity/independence, observed database identity, L1-L6 results, limitations and disposition. The **anchored manifest**, not the filename and not the record, establishes each file's phase; every record's own `phase` must agree; a swap is `FAILS CONTRACT`. Four anchor options are specified - independently controlled append-only/write-once store, detached signature over the digests, trusted timestamp/transparency-log attestation, or a hybrid - with minimum properties: outside the producer's unilateral write control, append-only for retention, containing both phase bindings, re-readable receipt, and no raw content or credential. No mechanism is selected. `ANCHOR-1` anchor choice, `ANCHOR-2` signing key/identity and custody, `ANCHOR-3` external service/store, `ANCHOR-4` retention period, `ANCHOR-5` verifier identity/independence, `ANCHOR-6` read-only verification grant and `ANCHOR-7` keyed fingerprint mode are `NEEDS OWNER DECISION` unnumbered needs; none consumes `OD-19` and no OD is created, renumbered, reused or closed. Until an anchor exists no run can be `MEETS CONTRACT`; the best available disposition is `INCOMPLETE — BLOCKED`.

**Procedure and tests.** Verification plan v5 (`V0`-`V12`) makes the independent before correspondence a hard precondition of the first mutation (`V4`), retains the producer-side in-transaction checks (`V7`), and requires post-commit DB correspondence (`V9`), an anchored manifest (`V10`) and an anchored attestation (`V11`) before quiesce release. The bundle now includes the manifest, the attestation and the anchor receipt. NT-125 (record completeness and field correspondence), NT-127 (privacy under independent verification), NT-128 (capture ordering and baseline integrity), NT-129 (independent verification and row-set proof), NT-130 (versioning, manifest integrity and tamper detection) and NT-131 (Appendix C parity) are amended; NT-132-NT-141 are added for the ten required attacks (wrong marker boolean with valid `record_fp`; fabricated consistent content fingerprints; incorrect `audit_fp`; deleted baseline row validated only before deletion; surviving row diverging after commit; NDJSON modified with unchanged manifest; NDJSON and same-bundle report rewritten together; before/after phase swap; missing independent baseline attestation; unavailable verifier or anchor). NT-126 is unchanged. **Every touched row is `SPECIFIED — NOT EXECUTED`**; no test code was added, modified or executed, and no test is reported passed. The next free NT identifier is **NT-142**.

**Preservation.** 0.9C, 0.9D, 0.9E, 0.9F, 0.9G, 0.9H and 0.9I match their pre-edit SHA-256 values above byte-for-byte after 0.9J; 0.9B and the Phase 0 documents are untouched. This entry is append-only; the header §33 sentence is extended with a §34 mention and the §0 table gains one 0.9J row. §§1-§33 are preserved. `SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` is 123,757 bytes, 1,190 lines, SHA-256 `871b2883629fac67e30d840c064bb16163b30493569e718dfabe5206dc9e3083`, UTF-8 without BOM, LF-only, no CR, no HTML comments and no placeholder tokens.

**Preserved verdicts, gates and decisions.** 0.9C remains `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`; 0.9D, 0.9E, 0.9F, 0.9G, 0.9H and 0.9I remain `... READY FOR INDEPENDENT RE-REVIEW`. F7 v4, F4-F6, the four sent cohorts and count identities, Contract A `pending|sent|failed`, future-only Contract B `sending|retrying`, the exact worker eligibility and classifier, O1-O9/O11, `D-Q2`, `D-Q5`, O11's four prerequisites, `OD-5 = BLOCKED`, `OD-16 = NEEDS OWNER DECISION`, `G2 = PARTIAL`, O10/O12 `PENDING`, the disabled worker and the unauthorized Phase 1 are unchanged. `OD-4`, `OD-7`, `OD-8`, `OD-9`, `OD-13`, `OD-17` and `OD-18` remain open; the last assigned OD remains `OD-18` and `OD-19` is unused. No OD is created, renumbered, reused or closed.

**Forbidden actions:** none performed. No application code, SQL, DDL, migration, schema, role, grant, policy, function, trigger, credential, environment variable, database, test, worker or deployment was touched. No database was contacted; no SQL, Alembic, pytest or container command was executed. No cleanup, redaction, deletion or evidence capture was performed. No commit, tag, push, merge or rebase. 0.9C-0.9I were not written during 0.9J.

**Residuals still open:** R-9.1-R-9.10 and R-10.1-R-10.7 - DB-side correspondence trusts the database server and the reviewed comparison function; after-state verification is post-commit and detective; a missed before window is permanently `INCOMPLETE — BLOCKED`; no verifier, comparison view/function, manifest writer, anchor client, key, service, retention period or evidence bundle exists; the unkeyed-fingerprint confirmation attack remains and keyed mode is not authorized; `pg_export_snapshot()`, `SET TRANSACTION SNAPSHOT`, `pg_control_system()` and the proposed grants are `NOT VERIFIED` on the target database; the whole-table versus bucketed capture question is unresolved; the verifier's independence is an organizational declaration; live catalog, constraint, status and outbox content remain `BLOCKED — OD-5`.

- **Exact next authorized step:** independent re-review of `SR02_PHASE1_DESIGN_REMEDIATION_0_9J.md` against 0.9I, 0.9H, the 0.9C register and F9/F10. After that, and only with explicit owner authorization, record the open `OD` decisions and the `ANCHOR-1`-`ANCHOR-7` owner needs, then authorize `OD-5` baseline capture (G-D) and the strengthened `G-K` outbox proof before `G-F` activation. Phase 1 feature work remains unauthorized.
- **STOP.** This entry does not authorize Phase 1, any slice, implementation, a database connection, a credential change, a deployment, a commit or a push, and it does not move G2.