# SR-02 Phase 1 — Design Remediation 0.9D

**Date:** 2026-11-10 (completed 2026-11-12)
**Phase:** 0.9D — remediation of every defect and inconsistency recorded in
`SR02_PHASE1_INDEPENDENT_GATE_0_9C.md` (D-01–D-17), plus an additional architectural review.
**Nature:** Design and documentation only. Nothing in this document is implemented, applied, migrated, granted, or proven. No database was contacted. No test was run.
**Predecessor verdict (stands until replaced):** `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN` (0.9C).
**This document's verdict:** §20. One verdict only.
**Phase 1:** still **unauthorized** and **not started**.
**G2:** remains **`PARTIAL`**.
**Migration head in source:** `d2e4f7a1b903` (11 linear revisions). No revision is created here.
**Database:** not contacted. Every database item is `BLOCKED` (OD-5) unless explicitly marked otherwise.
**Tests:** not run. Every executable test is `NOT RUN` or `BLOCKED`.

---

## Status vocabulary

Only these statuses are used. They are not interchangeable.

| Status | Meaning in this document |
|---|---|
| `VERIFIED IN SOURCE` | Confirmed by reading the actual repository file at the cited line. No runtime behaviour is implied. |
| `VERIFIED IN DESIGN` | The design text is internally consistent with the cited recorded decision and source facts. Not implemented. |
| `VERIFIED IN DISPOSABLE DATABASE` | Would mean executed on the authorized disposable target. **Not used in this document** because no database was contacted. |
| `VERIFIED BY TEST` | Would mean a test was executed and its evidence captured. **Not used in this document** because no test was run. |
| `PROPOSED` | A concrete design mechanism that requires implementation and, where stated, owner approval. |
| `NOT RUN` | The test or command was not executed. |
| `BLOCKED` | The item cannot proceed without an external prerequisite (usually OD-5 or a required owner decision). |
| `NEEDS OWNER DECISION` | A decision is required before the item can be implemented. It does not silently amend a recorded decision. |
| `NEEDS CLARIFICATION` | The source or requirement is ambiguous; no safe default is assumed. |
| `NOT APPLICABLE` | The requirement does not apply to this item, with the reason given. |

---

## 0. Executive summary

The 0.9C independent gate rejected the 0.9B design with `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`. Its central finding was not that the public-boundary direction was wrong, but that the design had drifted from recorded owner decisions and was not buildable as written: O2 privileged functions were still runtime-callable, O3 had no v2 contracts, `D-Q5` had been altered without amendment, O5 had a five-minute TTL and no nonce, O8 was absent from the slices, and Slice 1 would have broken every tenant query by replacing the identity getters before the application wrote the ledger.

This document resolves all seventeen recorded defects (D-01–D-17) and the additional architectural review (AF-01–AF-26). It makes five decisive corrections:

1. **O2 is restored in full and extended to `auth_tokens`.** Runtime loses every privilege on `auth_sessions` and `auth_tokens` and every `EXECUTE` on F1/F2/F7/F8/F9. Session and token lifecycle move to `clinicflow_auth` through definer-owned functions, including new F16/F17/F18/F24 (and a proposed F25 for registration). The extension is explicitly a new owner decision, `OD-10`, not a silent reinterpretation.
2. **O3 has executable v2 contracts.** F9 is seven-argument and atomically writes the session plus `app_private.auth_session_context`, returning the raw proof once. F7 is six-argument, rotates the proof, deletes old context rows and returns `(user_id, status, session_id, new_context_raw)`. F8 deletes the context row. Tokens carry `ver=2`, `sid` and the context hash; the raw proof travels only in an `HttpOnly` cookie. A single lock order (`users` → `auth_sessions` → `auth_tokens` → `app_private.*`) prevents deadlock.
3. **`D-Q5` is restored verbatim.** The public booking request and response are exactly the recorded field lists; `patient`, `invoice` and `queue` are structurally excluded. F22 is the only public write path, and `clinicflow_public` has zero table grants.
4. **O5 and O8 are restored.** The ledger uses a 15-minute TTL, `backend_pid` + `backend_start` + per-request CSPRNG nonce, delete-before-insert, definer-only sweep and fail-closed expiry. The cutover revokes every legacy session in a maintenance window and never restores proof-less acceptance.
5. **Slice 1 is genuinely additive.** The existing `current_*` GUC getters and all 29 policies stay unchanged; new `trusted_*` getters read the ledger. The getter flip is a separate later step (S3) after the application dual-write is healthy.

The public booking algorithm is specified end-to-end, including the branch ambiguity that `D-Q5` does not resolve, and the concurrent same-key race is closed with a clinic/key advisory lock plus `ON CONFLICT DO NOTHING` and a one-shot retry — not with `SELECT ... FOR UPDATE` on a row that may not exist.

Three findings remain **critical residuals in source** until their decisions are implemented: the raw reset/verification token is still written to `notification_outbox.body` (AF-14), the worker still uses the runtime DSN with no context (AF-15), and runtime can still insert `users` (AF-18). The design forbids all three; none is claimed as fixed. No database was contacted, no migration or test was run, and no mechanism in this document is implemented.

### 0.1 Deliverable map

| Required deliverable | Where it is |
|---|---|
| 1. Executive summary | §0 |
| 2. Source inspection and evidence register | §2 (method §1.3) |
| 3. Finding-by-finding 0.9C disposition | §3 (D-01–D-17), §18 (AF-01–AF-26) |
| 4. O2 authentication privilege matrix | §4.3–§4.6 |
| 5. O3 session and context-proof contracts | §5.2–§5.11 |
| 6. O4 public booking security architecture | §6, §14 |
| 7. Complete booking transaction algorithm | §7.2–§7.10 |
| 8. O5 ledger and pooling architecture | §8.2–§8.8 |
| 9. O8 cutover and rollback runbook | §9.2–§9.5 |
| 10. Slice 1 compatibility and deployment sequence | §10.2–§10.7 |
| 11. Function ownership and privilege matrix | §4.3, §4.4, §14.5; Appendix C |
| 12. Updated architecture diagrams | Appendix A |
| 13. Updated threat model | Appendix B; §8.7; §17 |
| 14. Complete negative-test matrix | §17 (NT-01–NT-20 + NT-C01–C06) |
| 15. Migration and rollback design | §11 |
| 16. Deployment and credential requirements | §16 |
| 17. Residual-risk register | §19.5; §18 critical residuals |
| 18. Owner-decision dependencies | §19.2 |
| 19. Dependency-ordered Phase 1 roadmap | Appendix D |
| 20. Independent self-review and final verdict | §20 |

---

## 1. Scope, authority and method

### 1.1 Objective

This phase makes the Phase 1 design **coherent and implementable** by removing every contradiction and omission found by the independent 0.9C gate. It does not re-open any recorded owner decision. Where the 0.9B design deviated from a recorded decision, this document restores the recorded decision. Where a genuinely new decision is required, it is recorded as a new owner decision (`OD-10` onward) and is not presented as approved.

The seven 0.9C findings are addressed in this order:

| 0.9C finding | Defects | Primary section here |
|---|---|---|
| A / O2 privilege boundary | D-01, D-15 | §4 |
| B / O3 v2 session contracts | D-02, D-14 | §5 |
| C / O4 + `D-Q5` public booking | D-03, D-05, D-06, D-08, D-10, D-16, D-17 | §6, §7, §14 |
| D / O5 ledger | D-09 | §8 |
| E / O8 cutover | D-13 | §9 |
| F / Slice 1 tenant continuity | D-07 | §10 |
| G / negative-test programme | D-15 and all | §17 |
| Additional review | D-04, D-11, D-12 and new findings | §11–§16, §18 |

### 1.2 Non-negotiable constraints

1. **Recorded decisions are preserved.** O1–O9, O11, `D-Q2` and `D-Q5` are quoted or cited, never re-interpreted. O10 and O12 remain `PENDING` and G2-only.
2. **No implementation claim.** A `PROPOSED` mechanism is not "implemented" and is not "verified". A design assertion is not evidence.
3. **No test claim.** Every test is `NOT RUN` until executed with captured evidence.
4. **No database claim.** No role, grant, policy, function, schema or row-level fact is asserted as live. Source-level reading is labelled `VERIFIED IN SOURCE`; live state is `BLOCKED`.
5. **No silent weakening.** If a mechanism changes a recorded decision, it is labelled `NEEDS OWNER DECISION` and the design states the consequence of rejection.
6. **Fail closed.** Where the design has a choice, the option that produces no identity/no data rather than a fallback is selected.

### 1.3 Method

1. Re-read every cited repository file at the exact lines recorded in 0.9C and 0.9B.
2. Re-read the verbatim owner decisions in `SR02_PHASE0_SLICE_0_09.md` §14.1–§14.10.
3. For each D-01–D-17, state the observed defect, the correction, the resulting design and its status.
4. Apply an architectural review over ten additional areas: definer ownership/search path, `PUBLIC` execute, role membership and `SET ROLE`, `FORCE RLS`, policy composition, auth/platform separation, SQL-injection impact, pooling, error leakage, audit/observability.
5. Produce a 20-path negative-test programme with threat, principal, DB state, operation, expected result, SQLSTATE/HTTP, and evidence requirement.
6. State all residual dependencies and one verdict.

### 1.4 What this document does not do

- It does not authorize Phase 1, any slice, any migration, any role/grant/policy change, any credential or environment change, any deployment, any commit or any push.
- It does not assert that the disposable database matches source.
- It does not assert deployment pooling mode, production topology, or that any credential has been rotated.
- It does not begin Phase 1 implementation.

---

## 2. Source inspection and evidence register

All items below are `VERIFIED IN SOURCE` unless a row says otherwise. Line numbers are from the files at the time of this review.

| ID | Evidence | What it establishes |
|---|---|---|
| E-01 | `backend/alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py:72-121` | Current F9 is 5-argument `auth_create_session(uuid,text,timestamptz,text,text)`; returns `uuid`; inserts only `auth_sessions`. |
| E-02 | `d2e4f7a1b903:232-250` | F9 is owned by `clinicflow_definer`, granted only to `clinicflow_auth`, revoked from `clinicflow_app`; runtime `INSERT,UPDATE` on `auth_sessions` revoked. |
| E-03 | `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py:86-128` | F1 and F2 bodies; F2 is `UPDATE users SET last_login_at`. |
| E-04 | `d9c2e4b17f60:127-210` | F7 body: 5 arguments, `SELECT ... FOR UPDATE` on the session, reuse revokes all sessions, inserts a replacement session, returns `(user_id,status)`. |
| E-05 | `d9c2e4b17f60:212-232` | F8 body: `UPDATE auth_sessions ... WHERE token_hash` returns boolean. |
| E-06 | `d9c2e4b17f60:612-676` | Definer grants are **column-scoped** and omit several tables/columns required by F19/F21/F22/F16–F18. |
| E-07 | `d9c2e4b17f60:586-590` (and `ec102d445fbc:95-101`) | Initial broad `GRANT ... ON ALL TABLES/ALL FUNCTIONS ... TO clinicflow_app`; later slices revoke only selected items. |
| E-08 | `backend/app/services/auth.py:277-297` | `reset_password` reads `auth_tokens` directly, updates `users.password_hash` under a GUC guard, marks the token used, and directly revokes `auth_sessions`. |
| E-09 | `backend/app/services/auth.py:300-332` | `verify_email` reads `auth_tokens` directly and uses the legacy guard. |
| E-10 | `backend/app/services/auth.py:130-190` | Login uses the auth engine for F1 and then calls F9 on the runtime session. |
| E-11 | `backend/app/api/v1/auth.py:64-177` | Login/refresh/logout/forgot/reset/verify/resend all use `get_db`/`get_anonymous_request_db`; token writes occur in runtime sessions. |
| E-12 | `backend/app/api/v1/public.py:160-193` | Public booking calls `create_booking` and returns `AppointmentOut`. |
| E-13 | `backend/app/services/booking.py:241-350` | `create_booking` derives `occupied_*` from buffers, allocates `APT` reference, creates invoice and items, records history, enqueues messages, and writes idempotency **after** the appointment. |
| E-14 | `backend/app/services/booking.py:153-171` | `add_to_queue` is a separate check-in operation; **booking itself does not create a queue entry**. |
| E-15 | `backend/app/services/counters.py:16-36` | `next_counter` is `INSERT ... ON CONFLICT DO UPDATE ... RETURNING`; `next_reference` allocates `APT`/`INV`. |
| E-16 | `backend/app/models/platform.py:23-42,96-111` | `Notification.user_id` is `NOT NULL`; `IdempotencyKey` unique is `(scope,key)` only. |
| E-17 | `backend/app/models/platform.py:58` | `NotificationOutbox.recipient_email` is `NOT NULL`. |
| E-18 | `backend/app/models/catalog.py:109-136` | `DoctorService` has **no** `branch_id`; branch comes from `doctor_schedules`. |
| E-19 | `backend/app/models/scheduling.py:23-62` | `DoctorSchedule` and `ScheduleException` both carry `branch_id`. |
| E-20 | `backend/app/models/appointment.py:76-95,143-175` | Appointment requires `branch_id`, `occupied_*`, `reference`, `fee_minor`, `currency`; `QueueEntry` requires branch/doctor/appointment/date/number. |
| E-21 | `backend/app/services/availability.py:119-264` | `generate_slots` is the only complete schedule/buffer/exception/occupied engine; `resolve_service` validates doctor, service and link. |
| E-22 | `backend/app/api/deps.py:30-49` | Identity is parsed from `sub` only; there is no `ver`, `sid` or `ctx` validation. |
| E-23 | `backend/app/db/session.py:12-20,120-215` | Separate engines exist for runtime/auth/platform; `hide_parameters` is absent. |
| E-24 | `backend/app/api/v1/health.py:29-71` | `/ready` probes only the runtime engine and the `alembic_version` row. |
| E-25 | `backend/alembic/versions/f7a1c9d2e480_sr02_phase0_05_guard_principal_gate.py:40-110` | The users guard honours `app.allow_user_security_update` only when `session_user = clinicflow_auth`; it is `SECURITY INVOKER`, pinned search path. |
| E-26 | `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py:108-160` | 26 tenant tables have RLS enabled; no `FORCE ROW LEVEL SECURITY` is set. |
| E-27 | `ec102d445fbc:450-480` | `notifications` and `users` policies; `users` is readable/updatable only for the current user id. |
| E-28 | `backend/app/core/config.py:44-58,109-111` | Migration URL falls back to `DATABASE_URL`; platform/auth URLs are optional strings. |
| E-29 | `docs/security/SR02_PHASE0_SLICE_0_09.md:206-215,223-232,257-258,308-317,1451-1461` | Verbatim O2, O3, O5, O8 and `D-Q5` wording. |
| E-30 | `docs/security/SR02_PHASE0_SLICE_0_08C.md:237-336` | Ledger schema/validation and setter/getter contract; separate `auth_session_context` table. |

**Evidence gap:** live catalog state (`pg_roles`, `pg_class.relacl`, `pg_policies`, `pg_proc.prosecdef`, `relforcerowsecurity`) is **`BLOCKED`** because OD-5 authorizes no database access. All live-state statements in this document are therefore design targets, not observations.

---

## 3. Defect-resolution matrix (D-01–D-17)

### 3.0 The seven 0.9C findings

| Finding | Defects | Required correction | Resolving section | Design status |
|---|---|---|---|---|
| A / O2 privilege boundary | D-01, D-15 | Move F2/F7/F8/F9 to auth-only; revoke runtime `auth_sessions`; add runtime-principal tests | §4, §17 NT-01–NT-03 | `VERIFIED IN DESIGN` |
| B / O3 v2 contracts | D-02, D-14 | F9 7-arg, F7 6-arg, context store, one-time echo, `ver=2`/`sid`/`ctx`, cleanup | §5 | `VERIFIED IN DESIGN` |
| C / O4 + `D-Q5` public booking | D-03, D-05, D-06, D-08, D-10, D-16, D-17 | Restore exact fields; scoped principal; full algorithm; privileges; idempotency race; notifications | §6, §7, §14, §15 | `VERIFIED IN DESIGN` |
| D / O5 ledger | D-09 | 15-minute TTL, nonce, PID+start, delete-before-insert, definer-only sweep, fail-closed expiry | §8 | `VERIFIED IN DESIGN` |
| E / O8 cutover | D-13 | Maintenance window, revoke all legacy sessions, no mixed versions, safe rollback | §9 | `VERIFIED IN DESIGN` |
| F / Slice 1 continuity | D-07 | Keep existing getters; add trusted getters; flip later; no tenant outage | §10 | `VERIFIED IN DESIGN` |
| G / negative tests | D-15 and all | 20 attack paths with principal, state, operation, result, SQLSTATE/HTTP, evidence | §17 | `PROPOSED` / `NOT RUN` |

### 3.1 Complete defect matrix

Status in this column means **the design defect is resolved in this document**, not that the mechanism is implemented.

| ID | 0.9C severity | Resolution in 0.9D | Design status |
|---|---|---|---|
| **D-01** | Critical | F1, F2, F7, F8, F9 and the new F16, F17, F18, F24 are `clinicflow_auth`-only. Runtime loses all `auth_sessions`/`auth_tokens` privileges. The release invariant and migration post-check now include F2/F7/F8/F9 and runtime `SELECT auth_sessions`. NT-01/NT-02 assert `42501`. See §4. | `VERIFIED IN DESIGN` |
| **D-02** | Critical | F9 v2 is 7-argument and writes the session plus `auth_session_context` atomically, returning `(session_id, context_raw)` once. F7 v2 rotates the proof, deletes old context rows, and returns `(user_id, status, session_id, new_context_raw)`. F8 deletes context rows. `ver=2` carries `sid` and `ctx` (the domain-separated proof hash), never the raw proof. See §5. | `VERIFIED IN DESIGN` |
| **D-03** | High | The `D-Q5` booking response is restored exactly: `id`, `reference`, `start_at`, `end_at`, `status`, `fee_minor`, `currency`, `timezone`, doctor/service/branch mini-objects. Patient, invoice and queue are excluded. Request fields are exactly the approved list. See §6.1. | `VERIFIED IN DESIGN` |
| **D-04** | High | Every definer table/column privilege required by F19/F21/F22/F16/F17/F18/F24 is enumerated, least-privilege, and asserted by migration post-checks. No auth/public table grant. See §4.4 and §11.5. | `VERIFIED IN DESIGN` |
| **D-05** | High | F22's write algebra is specified end-to-end: slug → active clinic → doctor/service/link → unique schedule window/branch → duration/price → slot revalidation → `occupied_*` → counters → appointment → invoice/items → history → idempotency → commit. `DoctorService.branch_id` is not invented; branch comes from the schedule. Queue entry is **not** created at booking. See §7. | `VERIFIED IN DESIGN` |
| **D-06** | High | Idempotency uses a clinic-scoped transaction advisory lock, then `SELECT`, then `INSERT ... ON CONFLICT (scope,key) DO NOTHING` with a `23505` retry loop. NT-10 runs two real concurrent transactions. See §7.6. | `VERIFIED IN DESIGN` |
| **D-07** | High | Slice 1 does **not** replace `current_user_id()`/`current_clinic_id()` in place. It adds the ledger and new setters while keeping GUC compatibility. The getter flip is a separate ordered step after the application switch is healthy. See §10. | `VERIFIED IN DESIGN` |
| **D-08** | Medium | `public_context_denied` is created for `clinicflow_app` **and** `clinicflow_public`; `clinicflow_public` additionally has zero table grants and default-deny RLS. The "second barrier" claim is true only with both. See §14.3. | `VERIFIED IN DESIGN` |
| **D-09** | Medium | Ledger TTL is **15 minutes**; the nonce is CSPRNG-generated in the application and bound to the request. Expiry is fail-closed. See §8. | `VERIFIED IN DESIGN` |
| **D-10** | Medium | Public booking notifications are outbox-only. F22 never writes `notifications` (`user_id NOT NULL`); it may enqueue an email only when a syntactically valid address was supplied. Staff notification is a staff-flow concern. See §15. | `VERIFIED IN DESIGN` |
| **D-11** | Medium | `/ready` probes runtime, auth, platform and public engines **and** validates the ledger round-trip on each ledger-backed engine. See §16.4. | `VERIFIED IN DESIGN` |
| **D-12** | Medium | `hide_parameters=True`, sanitized exception logging and a log-capture test are consistently described as **not present** and required before Slice 4 acceptance. See §16.5. | `VERIFIED IN DESIGN` |
| **D-13** | Medium | O8 is planned as a maintenance-window cutover with `REVOKE ALL` on legacy refresh sessions, strict `ver=2`, no mixed versions, a 60-minute hard stop, and a rollback that never restores proof-less acceptance. See §9. | `VERIFIED IN DESIGN` |
| **D-14** | Medium | The 0.9B misstatements are corrected: F9's v2 arity is 7, not 5 or 6; `hide_parameters` is absent; public booking does **not** write a queue entry; `D-Q5` was changed and is now restored. | `VERIFIED IN DESIGN` |
| **D-15** | Medium | The negative matrix adds runtime-principal assertions for F2/F7/F8/F9 and `SELECT auth_sessions`, plus catalog assertions; NT-10 is genuinely concurrent. See §17. | `VERIFIED IN DESIGN` |
| **D-16** | Low | `begin_public_context`/F19/F21/F22 are assigned to Slice 2 after OD-2; Slice 1 contains no public boundary. The schema DDL grants `USAGE` only, never `REVOKE ALL` followed by `GRANT USAGE`. See §10.2 and §11.2. | `VERIFIED IN DESIGN` |
| **D-17** | Low | Function/table matrices use only real types (`uuid`, `text`, `timestamptz`, `date`, `integer`); public reachability is stated per table, not as "R/DML staff". See §14.4. | `VERIFIED IN DESIGN` |

**Outcome:** all seventeen 0.9C defects have a concrete design resolution. None is marked implemented, tested, or database-verified. Additional owner decisions are required before implementation (`OD-10`–`OD-17`, plus outstanding `OD-5`–`OD-9`). They are listed in §19, not hidden.

**Naming note:** `O1`–`O12` are the recorded owner decisions in `SR02_PHASE0_SLICE_0_09.md`; `OD-n` are remediation decisions raised by this document (or carried forward from a prior phase as outstanding). They are different namespaces and are not interchangeable.

---

## 4. O2 — auth/runtime privilege boundary

### 4.1 Recorded decision and the 0.9C failure

O2 approved **both controls as one package** (`0_09:206-215`): revoke runtime `SELECT` on `auth_sessions`; move `EXECUTE` on F2/F7/F8/F9 from `clinicflow_app`/runtime to `clinicflow_auth` only, with `clinicflow_definer` owning the auth functions and the identity getters. 0.9C D-01 found that 0.9B kept F2/F7/F8 on `clinicflow_app`, kept runtime `SELECT auth_sessions`, and omitted all four from the invariant and post-check.

That is a direct contradiction, not a design choice. The remediation restores O2 in full and extends it to the `auth_tokens` path discovered during this review.

### 4.2 Why the extension to `auth_tokens` is mandatory, not optional

`auth.py` currently performs runtime `SELECT auth_tokens` and runtime `INSERT`/`UPDATE` on `auth_tokens` for password reset and email verification (E-08, E-09, E-11). `auth_tokens.token_hash` is a bearer verifier: possession of the raw token is sufficient to reset the account password. The raw token is stored only as a hash, so the runtime cannot read the raw value; however, the runtime can:

1. **Mint a token it knows.** A compromised runtime credential can insert an `auth_tokens` row with a hash of an attacker-chosen raw token, for any known `user_id`, then use the public reset endpoint to consume it. The result is account takeover without reading any secret.
2. **Consume or invalidate a victim's token.** Runtime `UPDATE` can mark a token used, causing denial of service; `SELECT` discloses token metadata (`user_id`, purpose, expiry, `used_at`).
3. **Bypass purpose separation.** Table DML is not constrained by purpose in the way a reviewed function is.

The O2 principle—"the runtime principal must not be able to create or rotate an authentication session"—applies equally to "must not be able to create or consume an authentication token". The design therefore adds **F24** (issuance) and uses new **F16/F17/F18** (consumption/revocation), all auth-only. This is a **new mechanism** and is recorded as `OD-10` for owner ratification. It does not amend O2's text; it applies O2's stated rationale to the table O2 did not enumerate.

### 4.3 Principal and function matrix (target)

`D` = `SECURITY DEFINER`, owner `clinicflow_definer`, pinned `search_path`, `REVOKE ALL FROM PUBLIC`. `—` = no grant.

| Principal | Login | Table privileges | Functions it may execute |
|---|---|---|---|
| `clinicflow_app` / `clinicflow_rls_runtime` | yes | Tenant tables only, as today, **minus** `auth_sessions` and `auth_tokens` | F10 (legacy resolver, removed at S4), F20, `begin_request_context`, `begin_clinic_context`, `end_request_context`; **never** F1/F2/F7/F8/F9/F16/F17/F18/F24/F25 or F11–F15 |
| `clinicflow_auth` | yes | **Zero** table grants in `public` and `app_private` | F1, F2, F7, F8, F9, F16, F17, F18, F24 |
| `clinicflow_platform` | yes | **Zero** table grants in `public` | F12–F15 |
| `clinicflow_public` | yes | **Zero** table grants in `public`; `USAGE` on schema `public` only | F10, F10b, F19, F20, F21, F22, `begin_public_context`, `end_request_context` |
| `clinicflow_definer` | no | Column-scoped grants enumerated in §4.4 | Owns the functions; needs no `EXECUTE` grant to itself |
| migration/owner role | yes (deployment only) | DDL; not an application DSN | not an application path |

`clinicflow_rls_runtime` must remain a member of `clinicflow_app` (or hold exactly the same privileges). Privileges revoked from `clinicflow_app` are lost through inheritance; **any direct grant to `clinicflow_rls_runtime` is a defect** and must be asserted absent.

### 4.4 Definer privileges required by the new surface

This is the least-privilege set. Column lists are exact; a migration post-check must assert each one and assert no table-wide privilege. If a column is added later, the function fails closed with `42501` until the grant is reviewed.

**F16/F17/F18/F24 (auth lifecycle)**

| Table | Privilege | Columns | Used by |
|---|---|---|---|
| `users` | `SELECT` | `id, email, password_hash, is_active, is_verified` | F7, F9, F16, F17, F18, F24 |
| `users` | `UPDATE` | `password_hash, is_verified` | F16, F17 |
| `auth_tokens` | `SELECT` | `id, user_id, token_hash, purpose, expires_at, used_at` | F16, F17 |
| `auth_tokens` | `INSERT` | `id, user_id, token_hash, purpose, expires_at, created_at` | F24 |
| `auth_tokens` | `UPDATE` | `used_at` | F16, F17, F24 |
| `auth_sessions` | `SELECT` | `id, user_id, token_hash, revoked_at, expires_at` | F7, F8, F18 |
| `auth_sessions` | `UPDATE` | `revoked_at` | F7, F8, F16, F18 |
| `auth_sessions` | `INSERT` | `id, user_id, token_hash, expires_at, user_agent, ip_address, created_at` | F7, F9 |
| `app_private.auth_session_context` | `SELECT`, `INSERT`, `UPDATE`, `DELETE` | all columns | F7, F8, F9, F16, F18 |
| `audit_logs` | `INSERT` | `id, clinic_id, actor_user_id, action, resource_type, resource_id, meta, request_id, created_at` | F7, F8, F9, F16, F17, F18, F24 |

**Ledger getters/setters (definer-owned, executed by app/public)**

| Table | Privilege | Columns | Used by |
|---|---|---|---|
| `app_private.request_context` | `SELECT`, `INSERT`, `UPDATE`, `DELETE` | all columns | `begin_*`, `end_request_context`, `current_*`, `sweep_request_context` |
| `app_private.auth_session_context` | `SELECT` | `session_id, context_hash, expires_at` | `begin_*` validators |
| `auth_sessions` | `SELECT` | `id, user_id, revoked_at, expires_at` | `begin_*` validators |
| `users` | `SELECT` | `id, is_active` | `begin_*` validators |
| `clinic_memberships` | `SELECT` | `clinic_id, user_id, status` | `begin_clinic_context`, `current_clinic_id` |
| `clinics` | `SELECT` | `id, status` | `begin_public_context` |
| `auth_sessions` | `UPDATE` | `revoked_at` | context sweep (orphan revocation, §5.9) |

No auth function needs `DELETE` on `auth_sessions` or `users`. The auth lifecycle functions never write tenant clinical tables; `audit_logs` is the only cross-domain write, and its `clinic_id` is `NULL` for auth events.

**F19/F21/F22 (public boundary)** — see §14.5 for the full enumeration. Summary: `SELECT` on active clinic/profile/branch/doctor/service/doctor-service/schedule/exception columns; `SELECT` on appointments for occupancy; `INSERT` on `patients`, `appointments`, `appointment_status_history`, `invoices`, `invoice_items`, `clinic_counters`, `idempotency_keys`, `audit_logs`, `notification_outbox`; `UPDATE` on `clinic_counters.next_value` and `idempotency_keys.response_json/status_code`; `SELECT` on `idempotency_keys` within scope. No `UPDATE`/`DELETE` on clinical rows.

No definer function may hold `DELETE` on `appointments`, `patients`, `invoices` or `payments`. No definer function may hold table-wide `SELECT/INSERT/UPDATE` where a column list is possible.

### 4.5 Exact revocation and grant plan (PROPOSED)

The Phase 1 migration performs, in one transaction:

1. `REVOKE ALL ON FUNCTION` for the old and new signatures of F2/F7/F8/F9/F16/F17/F18/F24/F25 from `PUBLIC`, `clinicflow_app`, and `clinicflow_rls_runtime`.
2. `GRANT EXECUTE` on F1/F2/F7/F8/F9/F16/F17/F18/F24/F25 to `clinicflow_auth` only (F25 only if `OD-10` is ratified).
3. `REVOKE ALL ON TABLE public.auth_sessions, public.auth_tokens FROM clinicflow_app, clinicflow_rls_runtime;`
4. `REVOKE ALL ON TABLE public.auth_sessions, public.auth_tokens FROM PUBLIC;` (idempotent safety).
5. `REVOKE ALL ON FUNCTION` for every function in schema `app` from `PUBLIC`; then re-grant only the matrix in §4.3.
6. Grant the definer column privileges in §4.4 only if absent; never grant table-wide.
7. `ALTER FUNCTION ... OWNER TO clinicflow_definer` for every function in §4.3.
8. Run the post-checks in §4.6; any failure aborts the transaction.

The downgrade reverses **only** the new grants and restores the previous function signatures. It must **never** re-grant runtime `auth_sessions`/`auth_tokens` DML or runtime F2/F7/F8/F9; doing so is a security regression and is forbidden (§11.6).

### 4.6 Post-checks and release invariant

The migration must assert all of the following from the catalog, and the release gate must re-assert them against a running database:

| # | Assertion |
|---|---|
| P-01 | `clinicflow_auth` has `EXECUTE` on F1/F2/F7/F8/F9/F16/F17/F18/F24 and zero table privileges in `public`/`app_private`. |
| P-02 | `clinicflow_app` and `clinicflow_rls_runtime` have **no** `EXECUTE` on F1/F2/F7/F8/F9/F16/F17/F18/F24. |
| P-03 | `clinicflow_app` and `clinicflow_rls_runtime` have **no** privilege of any kind on `auth_sessions` and `auth_tokens` (`has_table_privilege` for SELECT/INSERT/UPDATE/DELETE/TRUNCATE/REFERENCES/TRIGGER all false). |
| P-04 | `PUBLIC` has no `EXECUTE` on any function in schema `app`. |
| P-05 | Every function in §4.3 is `prosecdef = true`, owned by `clinicflow_definer`, and has `proconfig` pinning `search_path` to `pg_catalog` (new functions) or `pg_catalog, public` (legacy functions only, explicitly listed); no other schema is present. |
| P-06 | No `SECURITY DEFINER` function is owned by a superuser or by a login role. |
| P-07 | `clinicflow_auth` is not a member of `clinicflow_app`; `clinicflow_public` is not a member of `clinicflow_app` or `clinicflow_auth`. |
| P-08 | No login role has `rolbypassrls = true`. |
| P-09 | `clinicflow_definer` has `rolbypassrls = true`, `rolcanlogin = false`, `rolinherit = false`; it owns no table. |

**Release invariant (one sentence):** *No runtime principal can read, create, rotate, revoke or verify an authentication session or token; only `clinicflow_auth` can, and only through definer-owned functions.*

### 4.7 Application changes implied (not performed)

| Current path | Target path |
|---|---|
| `authenticate` uses `auth_db` for F1, then `set_user_context` + F2 on the runtime session | Use `auth_db` for F1 **and** F2; no runtime session for F2. |
| `create_session` calls F9 on the runtime `db` | Call F9 on `auth_db`; pass `context_raw` and the verified `password_hash`. |
| `rotate_session` calls F7 on the runtime `db` | Call F7 on `auth_db`; pass new `context_raw`; then call the runtime setter on the request session. |
| `revoke_session`/logout calls F8 on the runtime `db` | Call F8 on `auth_db`. |
| `request_password_reset`, resend, verification issuance | Call F24 on `auth_db`. |
| `reset_password` | Call F16 on `auth_db`; no direct `AuthToken`/`AuthSession` DML. |
| `verify_email` | Call F17 on `auth_db`; no direct `AuthToken` DML. |
| `reset_password` session revocation | F16 performs F18's revocation internally; no direct `AuthSession` update. |

The auth engine must be a **separate DSN/secret** with a bounded pool (`D-Q2`), no runtime fallback, and fail-closed `503` on unavailability. A runtime-database outage and an auth-database outage are different operational events; conflating them would re-create a fallback path.

### 4.8 Residual risks

| Risk | Status | Treatment |
|---|---|---|
| A compromised `clinicflow_auth` credential can still mint tokens | Accepted residual, inherent to a function-only auth surface | Separate secret, bounded pool, rotation, alerting; no table grants reduces blast radius to the reviewed functions. |
| Auth outage blocks login/refresh/reset | Availability risk | `503` fail-closed; readiness probe; runbook; no runtime fallback. |
| Definer is `BYPASSRLS` | High-value role | `NOLOGIN`, `NOINHERIT`, owns no table, column-scoped grants, pinned search path; never a connection DSN. |
| `auth_tokens` raw values in application memory | Process-level exposure | CSPRNG, one-time disclosure, no logging, `hide_parameters`; F24 accepts only the hash. |
| Live catalog drift | `BLOCKED` (OD-5) | P-01–P-09 run on the disposable DB and again at release. |

---

## 5. O3 — version-2 session and context contracts

### 5.1 Recorded decision and the gap

O3 (`0_09:223-232`) approved: the **application** generates the raw context proof with a CSPRNG; the **database** hashes it and creates the context row; the function returns the session id plus the raw proof once (one-time echo); F7 rotates the proof and deletes old context rows; bootstrap failure revokes the half-created session; negative tests cover cleanup, rotation, old-proof rejection and rollback.

0.9C D-02 found that 0.9B defined neither the v2 signatures nor the context-row writes, so the O1 table was inert and O6 had nothing to enforce. This section defines the contracts exactly.

### 5.2 Context store

The store is `app_private.auth_session_context`, separate from `auth_sessions`; the refresh verifier is never reused as a context proof (`0_08C:174-228`).

```sql
CREATE TABLE app_private.auth_session_context (
    session_id      uuid PRIMARY KEY
                    REFERENCES public.auth_sessions(id) ON DELETE CASCADE,
    context_hash    text NOT NULL UNIQUE
                    CHECK (context_hash ~ '^[0-9a-f]{64}$'),
    created_at      timestamptz NOT NULL DEFAULT pg_catalog.now(),
    expires_at      timestamptz NOT NULL,
    CHECK (expires_at > created_at)
);
CREATE INDEX auth_session_context_expiry_idx
    ON app_private.auth_session_context (expires_at);
ALTER TABLE app_private.auth_session_context ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_private.auth_session_context FROM PUBLIC;
```

Construction of the stored value is fixed and domain-separated:

```
context_hash = encode(sha256(convert_to('ctx:' || context_raw, 'UTF8')), 'hex')
```

`context_raw` is 32 bytes from a CSPRNG, encoded as unpadded base64url (`^[A-Za-z0-9_-]{43}$`). The application generates it; the database hashes it; the raw value is returned only in the same call that stores it. It is **never** written to `auth_sessions`, a log, a metric label, or a JWT payload.

### 5.3 F9 v2 — session creation

**Signature (7 arguments):**

```
app.auth_create_session(
    p_user_id      uuid,
    p_token_hash   text,
    p_context_raw  text,
    p_password_hash text,
    p_expires_at   timestamptz,
    p_user_agent   text,
    p_ip           text
) RETURNS TABLE (session_id uuid, context_raw text)
```

**Why `p_password_hash`:** login verifies the password through F1 and then creates the session through F9. Without a credential binding, a password reset between those two statements would create a session for the old credential. F9 compares `p_password_hash` with the **current** `users.password_hash` after locking the user row; mismatch raises `28000` and creates nothing. This is the 0.9C-required seventh argument.

**Validation (all fail closed, no partial write):**

| Condition | SQLSTATE |
|---|---|
| any mandatory argument `NULL`; malformed token hash/context; expiry `<= now()` or `> now() + 90 days` | `22023` |
| user absent or `is_active = false` | `28000` |
| current `password_hash` differs from `p_password_hash` | `28000` |
| duplicate session token hash or duplicate context hash | `23505` |
| caller not authorized to execute | `42501` |

**Body order:**

1. Validate arguments and expiry window.
2. `SELECT id, password_hash, is_active FROM public.users WHERE id = p_user_id FOR SHARE;` If not found, inactive, or hash differs → raise `28000`.
3. `INSERT INTO public.auth_sessions (...) VALUES (gen_random_uuid(), p_user_id, p_token_hash, p_expires_at, left(user_agent,512), left(ip,64), now()) RETURNING id;`
4. `INSERT INTO app_private.auth_session_context (session_id, context_hash, expires_at) VALUES (v_session_id, encode(sha256(convert_to('ctx:'||p_context_raw,'UTF8')),'hex'), p_expires_at);`
5. Return `(v_session_id, p_context_raw)`.

Session and context row commit or roll back together in the caller's auth transaction. There is no separate commit inside the function.

### 5.4 F7 v2 — rotation

**Signature (6 arguments):**

```
app.auth_rotate_session(
    p_token_hash       text,
    p_new_token_hash   text,
    p_new_context_raw  text,
    p_new_expires_at   timestamptz,
    p_user_agent       text,
    p_ip               text
) RETURNS TABLE (
    user_id uuid, status text, session_id uuid, new_context_raw text
)
```

**Status values:** `ok`, `invalid`, `reused`, `expired`, `disabled`. `invalid`/`reused`/`expired`/`disabled` return `NULL` for `session_id` and `new_context_raw` and leave no new row.

**Lock order (global rule, §5.7):**

1. Read `(session_id, user_id)` from `auth_sessions` by `p_token_hash` **without** a lock. If absent → `(NULL,'invalid',NULL,NULL)`.
2. `SELECT id, is_active FROM users WHERE id = v_user_id FOR SHARE;` If inactive/absent → `disabled`.
3. `SELECT * FROM auth_sessions WHERE id = v_session_id FOR UPDATE;`
4. Revalidate after the lock: token hash still matches; if `revoked_at IS NOT NULL` → treat as reuse: revoke **all** active sessions for the user and delete **all** their context rows; return `reused`. If `expires_at <= now()` → `expired`.
5. Revoke the old session (`revoked_at = now()`).
6. Insert the new session with `p_new_token_hash` and `p_new_expires_at`.
7. `DELETE FROM app_private.auth_session_context WHERE session_id = v_old_session_id;`
8. Insert the new context row (same domain-separated hash construction).
9. Return `(v_user_id, 'ok', v_new_session_id, p_new_context_raw)`.

The pre-lock read is safe because step 4 revalidates identity and state under the session lock. The user lock is taken **before** the session lock so reset (F16) and rotation cannot deadlock.

### 5.5 F8 v2 — logout

```
app.auth_revoke_session(p_token_hash text) RETURNS boolean
```

1. `UPDATE auth_sessions SET revoked_at = now() WHERE token_hash = p_token_hash AND revoked_at IS NULL RETURNING id;`
2. If a row was updated, `DELETE FROM app_private.auth_session_context WHERE session_id = v_id;`
3. Return `found`.

The function is idempotent: a second logout returns `false` and changes nothing.

### 5.6 Token claims and transport

`create_access_token` currently emits only `sub/type/iat/exp/jti` (E-22). The v2 token adds:

| Claim | Value | Purpose |
|---|---|---|
| `ver` | `2` | Strict version gate; `1`/absent rejected (O6). |
| `sid` | `auth_sessions.id` | Binds the token to one session; needed for revocation and context lookup. |
| `ctx` | `context_hash` (hex) | Binds the token to the session's context row without carrying the raw proof. |

**Transport of the raw proof:** an `HttpOnly`, `Secure`, `SameSite=Strict`, `Path=/api/v1` cookie (`cf_ctx`), set only by login/refresh and cleared on logout/401. The raw proof is **not** a JWT claim and is **not** readable by JavaScript. Every authenticated request must present both the bearer access token and this cookie.

**Why not put the raw proof in the token:** a JWT is base64url, frequently logged, cached and forwarded; embedding the proof would defeat the one-time-disclosure condition and O7. The hash in `ctx` is not sufficient to authenticate because the database compares the hash of the presented raw proof.

### 5.7 Login, refresh and bootstrap-failure sequence

**Login**

1. Auth engine: F1 verifies email/password; returns `user_id` and the verified hash.
2. Application generates `context_raw` (CSPRNG, 32 bytes).
3. Auth engine: F9 v2 creates session + context row; returns `(sid, echo)`. **The auth transaction commits before step 5**, otherwise the runtime setter cannot see the session.
4. Application verifies `echo == context_raw`; computes `ctx = sha256('ctx:'||raw)`. If the echo differs, call F8 and return `503`.
5. Runtime engine (new transaction): `app.begin_request_context(sid, context_raw, nonce)` validates the row and writes the ledger entry for this request.
6. Sign `ver=2` access token with `sub`, `sid`, `ctx`; set refresh and `cf_ctx` cookies; `Cache-Control: no-store`.
7. If steps 4–6 fail: call F8 on the auth engine for the new token, clear cookies, return `503`. A session must never remain live without a delivered proof. If F8 itself fails, log a correlation id and return `503`; the session expires naturally and cannot be used without a matching proof.

**Refresh**

1. Read refresh cookie and `cf_ctx` cookie; either missing → `401` (no session creation).
2. Application generates `new_context_raw` and a per-request nonce.
3. Auth engine: F7 v2 rotates; returns `(user_id, status, new_sid, new_echo)`. **Commit the auth transaction before step 5.**
4. `status = ok` and `new_echo == new_context_raw` required; otherwise clear cookies and return `401`/`403`.
5. Runtime engine (new transaction): `begin_request_context(new_sid, new_context_raw, nonce)`.
6. Sign a new `ver=2` token; replace both cookies.
7. If step 5 or 6 fails: F8 revokes the new session; `503`. The old session was already revoked by F7, so the client must log in again; this fails closed rather than falling back.

**Global lock order:** `users` → `auth_sessions` → `auth_tokens` → `app_private.*`. No function may take a later lock and then wait for an earlier one. F9 locks `users` `FOR SHARE`; F7 locks `users` `FOR SHARE` then the session; F16 locks `users` `FOR UPDATE` then the token; F18 locks `users` `FOR UPDATE` then sessions. F16/F18's exclusive user lock waits for in-flight F9/F7, and F9/F7 revalidate after acquiring their locks.

### 5.8 Expiry, replay and revocation semantics

| Event | Effect |
|---|---|
| Access token expires | `401`; refresh may create a new token/proof. |
| Refresh session expires | F7 returns `expired`; context row is unreachable because `begin_request_context` checks session expiry; `401`. |
| Logout | F8 revokes the session and deletes its context row; access token with that `sid` fails at `begin_request_context`. |
| Password reset | F16 updates the hash and revokes all sessions + context rows in the same transaction; all old tokens fail. |
| Reuse of a rotated refresh token | F7 revokes **all** user sessions and context rows; return `reused`; surfaces as `401`. |
| User deactivated | F9/F7 refuse; `begin_request_context` joins `users` and refuses; existing ledger rows stop authorizing. |
| Context row missing/mismatched/expired | `begin_request_context` raises `42501`; no ledger row; tenant queries return zero rows. |
| Ledger row expired | Getter treats it as absent (fail closed), even before the sweep runs. |

**Old-proof rejection:** after successful rotation, the old context row is deleted, so the old `(sid, ctx)` pair cannot establish a ledger entry. This is tested by NT-08.

**Residual (recorded, not hidden):** F7 does not require the **old** proof, because O3's approved wording requires only `new_context_raw`. A stolen refresh cookie plus a stolen context cookie is a full session theft; a stolen refresh cookie alone can still rotate. Optional hardening (require `p_context_raw` on F7) is `AF-24` / `OD-14` and would be a new decision, not a silent change.

### 5.9 Bootstrap cleanup and orphan handling

- Any failure after F9 must call F8 with the new refresh token hash. The refresh token hash is available in the application before the response; the raw token is never logged.
- A periodic definer-only sweep removes context rows whose session is revoked or expired and whose `expires_at <= now() - interval '1 day'`. It is hygiene, not an authorization control; authorization already fails closed.
- Orphan `auth_sessions` rows with no context row are unreachable for `begin_request_context`; they are revoked by the same sweep (`revoked_at = now()`), never re-used.
- No backfill of `auth_session_context` is possible or permitted. Legacy sessions are cut over under O8.

### 5.10 O3 acceptance checks

| # | Check | Status |
|---|---|---|
| O3-1 | F9 is 7-argument, creates both rows atomically, returns the echo once | `VERIFIED IN DESIGN` |
| O3-2 | F7 rotates, deletes old context, returns 4 columns | `VERIFIED IN DESIGN` |
| O3-3 | F8 deletes the context row | `VERIFIED IN DESIGN` |
| O3-4 | Token carries `ver=2`, `sid`, `ctx`; raw proof is a cookie | `VERIFIED IN DESIGN` |
| O3-5 | Bootstrap failure revokes the session | `VERIFIED IN DESIGN` |
| O3-6 | Positive/negative tests exist for rotation, old-proof rejection, cleanup, rollback | `PROPOSED` / `NOT RUN` |

### 5.11 HTTP → FastAPI → SQLAlchemy → PostgreSQL contract

The v2 design must be coherent at every layer, not only inside the functions.

| Layer | Responsibility | Failure behaviour |
|---|---|---|
| Client | Sends bearer access token and `cf_ctx` cookie; never parses or stores the raw proof in JS | Missing cookie → server `401` |
| FastAPI route | Reads both credentials; rejects `ver != 2`, missing `sid`/`ctx`; never logs either | `401`, no database call |
| Dependency (`get_current_user`) | Verifies JWT signature/expiry/`ver`; loads the user; requires `sid` and `ctx`; does **not** trust `sub` alone (corrects E-22) | `401` on any mismatch |
| Dependency (`get_request_db`) | Acquires the runtime `Session`; generates a request nonce; calls `begin_request_context(sid, context_raw, nonce)` on that same session; yields; calls `end_request_context()` in `finally` | If the setter fails → `401`/`503`, no tenant query |
| SQLAlchemy runtime session | One transaction per request; no `AUTOCOMMIT`; all tenant queries run on this session | Rollback clears the ledger insert; getter fails closed |
| PostgreSQL setter | Validates session/context/user and writes the ledger row (definer) | `42501`/`28000`; no row |
| PostgreSQL getter/policies | Read only the ledger; return `NULL`/zero rows when invalid | Fail closed |
| Auth path | Uses the **auth** engine for F1/F2/F7/F8/F9/F16/F17/F18/F24; separate transaction | `503` on auth outage; no runtime fallback |
| Response | Sets access token, refresh cookie and `cf_ctx`; `Cache-Control: no-store` | On failure, revoke the new session (F8) and clear cookies |

Rules:

- The raw proof is read from the cookie only; it is never placed in the JWT, a response body, a log, a metric or an exception message.
- `get_request_db` must pass the **same** `Session`/connection to the setter and every query (transaction pooling constraint, §8.6).
- `get_optional_user` (public routes) must not call the authenticated setter; public routes use F10b/F19.
- The auth engine and runtime engine are never joined in one transaction. Login's bootstrap-failure compensation is F8 (§5.7).
- The route layer maps `42501`/`28000`/`22023` and `CF001`–`CF004` to static codes; unknown database errors become a generic `500` with a correlation id.
- No route may set `app.current_user_id`/`app.current_clinic_id` after S4. During S2 the dependency sets both ledger and GUC for compatibility; from S3 the getter ignores the GUC; from S4 the GUC writes are removed.

This contract is `PROPOSED`; the current `deps.py` reads only `sub` (E-22) and is therefore not O3-compliant today.

---

## 6. O4 and `D-Q5` — public context and booking contract

### 6.1 Recorded contract, restored exactly

`D-Q5` (`0_09:1451-1461`) is the accepted public field list. The booking row (`:1458`) is reproduced verbatim:

> Request: `patient_name`, `phone`, `email`, `doctor_id`, `service_id`, `start_at`, `idempotency_key`.
> Response: `id`, `reference`, `start_at`, `end_at`, `status`, `fee_minor`, `currency`, `timezone`, doctor/service/branch mini-objects.
> **Excluded: `patient`, `invoice`, `queue`**.

0.9B removed `id`, `fee_minor`, `currency` and the mini-objects and substituted other names (D-03). That was an unrecorded amendment. 0.9D restores the row above with no additions. In particular:

- The request has **no** `branch_id`, **no** `clinic_id`, **no** `patient_id` and **no** `user_id`.
- The response has **no** `patient`, `invoice`, `queue`, `created_by_user_id`, `source`, `occupied_*`, `rescheduled_count`, or any internal identifier other than `id`.
- `status` is the appointment status string (`confirmed` at creation).
- `timezone` is the clinic IANA timezone.
- Mini-objects are **subsets** of the already-approved public doctor/service/branch fields. The design fixes them as:

| Mini-object | Fields | Justification |
|---|---|---|
| doctor | `id`, `display_name`, `specialty` | Subset of the approved public doctor projection; no bio/qualifications needed for a confirmation |
| service | `id`, `name`, `duration_minutes` | Subset of the approved public service projection; price/currency are already top-level |
| branch | `id`, `name`, `address` | Subset of the approved public branch projection |

These subsets add no new data class. Widening them is a `D-Q5` amendment and is not done here.

### 6.2 Request and response shapes

```
PublicBookingRequest
  patient_name: str, 2..160, trimmed
  phone: str, 6..32, normalized to digits and leading '+'
  email: EmailStr | None
  doctor_id: uuid
  service_id: uuid
  start_at: datetime (aware; naive is interpreted in clinic timezone)
  idempotency_key: str | None, 1..120

PublicBookingConfirmation
  id: uuid
  reference: str
  start_at: datetime
  end_at: datetime
  status: str
  fee_minor: int
  currency: str
  timezone: str
  doctor: {id, display_name, specialty}
  service: {id, name, duration_minutes}
  branch: {id, name, address}
```

`idempotency_key` remains optional in the schema for compatibility, but the public endpoint **requires** it in practice: a request without a key is rejected `422` to prevent accidental duplicate bookings from retries. This is stricter than `D-Q5` (which only lists the field) and is stated as a validation rule, not a contract change.

### 6.3 Public function surface

| ID | Signature | Returns | Executor |
|---|---|---|---|
| F10b | `app.public_clinic_profile(p_slug text)` | clinic + branches + services + doctors (approved fields only) | `clinicflow_public` |
| F19 | `app.begin_public_context(p_clinic_id uuid, p_nonce text)` | `void`; validates an **active** clinic and writes a `public` ledger row for the current backend | `clinicflow_public` |
| F21 | `app.public_availability(p_slug text, p_doctor_id uuid, p_service_id uuid, p_from date, p_to date)` | slot rows: `start_at, end_at, local_label, doctor_id, service_id, branch_id` | `clinicflow_public` |
| F22 | `app.public_create_booking(p_slug text, p_doctor_id uuid, p_service_id uuid, p_start_at timestamptz, p_patient_name text, p_phone text, p_email text, p_idempotency_key text, p_request_id text)` | one confirmation row (§6.2), including jsonb mini-objects | `clinicflow_public` |

**F19 takes `clinic_id`, not `slug`.** That is the recorded O4 contract (`0_09:1410-1472`: F10b resolves the slug, then `begin_public_context(clinic_id)` is called). The 0.9B slug-based F19 is withdrawn. Slug resolution therefore stays in F10b, which returns only active clinics and approved fields. This removes the "slug F19" ambiguity instead of adding a decision.

**F21 returns slots, not raw scheduling inputs.** Returning schedules, exceptions and settings to the application would force the application to re-implement the slot engine and would leak operational data to the public principal. The slot engine lives once, in the definer, and F22 calls the same internal helper. §7.7 defines it. The name changes from 0.9B's `public_availability_inputs` to `public_availability`; this is a correction of D-05, not a contract change to `D-Q5`.

F19 is called **after** F10b has resolved the slug. F21 and F22 re-resolve the slug themselves and do not trust a client-supplied clinic id. A request cannot combine a clinic context from one slug with a doctor/service from another because F21/F22 validate `doctor.clinic_id = clinic.id`, `service.clinic_id = clinic.id`, and the `doctor_services` link in the same query.

### 6.4 Validation and SQLSTATE/HTTP contract

F22 raises explicit SQLSTATEs so the API layer does not parse English messages.

| Condition | SQLSTATE | HTTP | Body |
|---|---|---|---|
| missing/blank idempotency key, malformed uuid, malformed time, name/phone length | `22023` | 422 | `VALIDATION_ERROR`, field map |
| slug unknown or clinic not active | `42501` | 404 | `NOT_FOUND` (no clinic detail) |
| doctor/service absent, inactive, cross-clinic, or not linked | `42501` | 404 | `NOT_FOUND` (no distinction) |
| public booking disabled by clinic settings | `CF003` | 403 | `BOOKING_DISABLED` |
| requested time is not a bookable slot (schedule, exception, notice, advance limit, buffer overlap) | `CF002` | 409 | `SLOT_UNAVAILABLE` |
| appointment exclusion conflict (`23P01`) | `CF002` | 409 | `SLOT_UNAVAILABLE` |
| same idempotency key, different request hash | `CF001` | 409 | `IDEMPOTENCY_MISMATCH` |
| same idempotency key, same hash | no error | 201 | stored confirmation replayed |
| rate limit exceeded (application layer) | — | 429 | `RATE_LIMITED` with `Retry-After` |
| auth/platform caller attempts F22 | `42501` | n/a | privilege denied |

`CF001`/`CF002`/`CF003` are application-defined SQLSTATEs. They are stable identifiers, not user-facing text. The API maps them explicitly; an unknown SQLSTATE becomes a generic `500` with no database detail (O7).

### 6.5 Anti-enumeration and abuse controls

- Unknown clinic, unknown doctor, unknown service, cross-clinic identifiers and inactive records all return the **same** `404` body and timing profile. The function performs the same lookup shape regardless of which identifier is wrong.
- The response never echoes the patient record, the patient id, the invoice id/number, the queue entry, the doctor's full profile, or any other patient's data.
- Rate limiting is an application/edge control, not a database function. It is **`NEEDS OWNER DECISION`** (`OD-6`: per-IP/per-phone/per-clinic thresholds and lockout duration). Until decided, the design specifies a safe default of 10 booking attempts per 10 minutes per IP and 5 per phone per hour, configurable, returning `429`. This is a proposed default, not an approved limit.
- A booking response is a confirmation, not a lookup oracle. Replaying a key returns the same confirmation only to a caller who knows the key and the exact request payload (hash match). A different payload gets `409`, not the stored booking.
- Phone/email are used to match an existing patient **inside the clinic only**. The matching rule is the current `find_or_create_patient` semantics: `user_id`, normalized phone, or lowercased email, restricted to `clinic_id` and `is_active`, oldest first. This can attach a booking to an existing record if the contact matches. That is a deliberate continuity feature for returning patients, but it is also a record-pollution vector; `OD-12` records the decision on whether to require verification before attaching. The default is to attach, matching current behaviour, and to record an audit event with the matched patient id.

### 6.6 Route and response retention

- `POST /api/v1/public/clinics/{slug}/book` keeps its path and `201` status.
- Its response model changes from `AppointmentOut` to `PublicBookingConfirmation`.
- The old `AppointmentOut` public path is removed in the same application deploy; there is no dual response window (it would leak the excluded fields).
- `GET /api/v1/public/clinics/{slug}/availability` keeps its path and returns the `D-Q5` availability shape (`timezone`, `currency`, `days`; slot fields `start_at`, `end_at`, `local_label`, `doctor_id`, `service_id`, `branch_id`).
- No public route may call `create_booking`, `get_public_clinic` with a caller-set GUC, or any runtime tenant query. The old `get_public_clinic` path is replaced by F10b + F19.

### 6.7 `D-Q5` conformance checklist

| # | Requirement | Design |
|---|---|---|
| Q5-1 | Request fields exactly as approved | Yes; no `branch_id` |
| Q5-2 | Response fields exactly as approved | Yes; restored |
| Q5-3 | `patient`, `invoice`, `queue` excluded | Yes, structurally absent from the return type |
| Q5-4 | Doctor/service/branch mini-objects present | Yes, fixed subsets |
| Q5-5 | Availability slot fields match | Yes |
| Q5-6 | No public table grant | Yes; F19/F21/F22 only |
| Q5-7 | Trusted server-side clinic resolution | F10b + F21/F22 re-resolution; no client clinic id |
| Q5-8 | Confirmation-only booking response | Yes |
| Q5-9 | Separate narrowly scoped booking operation | F22, public-only |

---

## 7. Public booking algorithm (F21/F22)

### 7.1 Design principles

1. **One slot engine.** F21 and F22 call the same definer-internal helper. The application never re-implements scheduling and never reads schedule tables.
2. **No client clinic identity.** The clinic is resolved from the slug on every call; `clinic_id` is never accepted from the request.
3. **All-or-nothing.** Patient, appointment, invoice, items, history, audit and idempotency are written in one transaction. A failure leaves no partial booking.
4. **Write only through the definer.** `clinicflow_public` has zero table grants; F22 is the only write path.
5. **No ambiguity is resolved by guessing.** A time that maps to two branches is rejected (`CF004`), not assigned arbitrarily.

### 7.2 Internal resolution helper

`app_private.public_booking_context(p_slug text, p_doctor_id uuid, p_service_id uuid)`
returns exactly one row:

```
clinic_id, timezone, currency, allow_public_booking,
slot_granularity_minutes, min_notice_minutes, max_advance_days,
buffer_before_minutes, buffer_after_minutes,
doctor_id, doctor_display_name, doctor_specialty,
service_id, service_name, service_duration_minutes,
duration_minutes, price_minor, link_found
```

Resolution rules (all in one statement, no separate trust step):

- `clinics.slug = lower(trim(p_slug)) AND clinics.status = 'active'`.
- `doctors.id = p_doctor_id AND doctors.clinic_id = clinics.id AND doctors.is_active`.
- `services.id = p_service_id AND services.clinic_id = clinics.id AND services.is_active`.
- `doctor_services` row exists for `(clinic_id, doctor_id, service_id)`; `duration_minutes = coalesce(duration_override_minutes, services.duration_minutes)`; `price_minor = coalesce(price_override_minor, services.price_minor)`; currency from service.
- `clinic_settings` row or the documented defaults (`15/120/60/0/0/true`).

Zero rows → `42501`. No distinction between "wrong clinic", "wrong doctor" and "not linked".

### 7.3 Slot generation (shared by F21 and F22)

`app_private.public_slots(p_context, p_from date, p_to date)` returns slot rows. The algorithm mirrors `generate_slots` (E-21) exactly:

1. `tz = clinic.timezone`; `now = clock_timestamp()`; `today = (now AT TIME ZONE tz)::date`.
2. Clamp: `from = greatest(p_from, today)`; `to = least(p_to, today + max_advance_days)`; if `from > to` → empty. Reject ranges > 62 days.
3. `min_start = now + min_notice_minutes`.
4. For each local day in `[from, to]`, build windows:
   - `doctor_schedules` where `clinic_id`, `doctor_id`, `is_active`, `effective_from <= day`, `(effective_to IS NULL OR effective_to >= day)`, `weekday = extract(dow from day)`.
   - Window = `(day + start_time) AT TIME ZONE tz` .. `(day + end_time) AT TIME ZONE tz`; `branch_id` from the schedule.
   - `schedule_exceptions` overlapping the day: `leave`/`closed` windows are blockers; `extra` windows are additional sources with the exception's `branch_id`.
5. `granularity = greatest(slot_granularity_minutes, 5)`; `duration = context.duration_minutes`.
6. For each window, candidate starts at `window_start + k*granularity` while `start + duration <= window_end`.
7. Drop candidates where `start < min_start`, or the **occupied interval** `[start - buffer_before, start + duration + buffer_after)` overlaps any blocker or any active appointment (`confirmed`, `checked_in`, `in_progress`) for the same clinic/doctor.
8. Deduplicate on `(start_at, branch_id)`; order by `start_at, branch_id`.
9. Slot row = `(start_at, end_at = start + duration, local_label, doctor_id, service_id, branch_id)`.

`local_label` is rendered in the clinic timezone (`YYYY-MM-DD HH24:MI`), never in the database server timezone.

F21 returns this projection for the requested range. It does not return raw schedules, exceptions, settings or occupied intervals. A public caller therefore cannot enumerate other patients or staff schedules beyond the bookable result.

### 7.4 Branch derivation for booking

`D-Q5`'s request has no `branch_id`. F22 therefore derives the branch from the **matching slot**:

1. Generate slots for the single local date of `p_start_at`.
2. Find rows with `start_at = p_start_at` (after normalizing a naive input in the clinic timezone).
3. Zero rows → `CF002` (`SLOT_UNAVAILABLE`).
4. Exactly one **distinct** `branch_id` → use it.
5. More than one distinct `branch_id` at the same instant → `CF004` (`BRANCH_AMBIGUOUS`), HTTP `409`, no write. The client must choose another time.

This is a real contract gap: availability returns `branch_id` per slot, but the booking request cannot echo it. `OD-11` proposes either (a) adding an optional `branch_id` to the request as a `D-Q5` amendment, or (b) constraining a doctor to one branch per time window at the scheduling layer. Until the owner decides, ambiguity fails closed. F22 never picks the first branch.

### 7.5 Write algebra (exact order)

F22 executes as `clinicflow_definer` with `SET search_path = pg_catalog` and fully qualified object names. Order:

| Step | Operation | Notes |
|---|---|---|
| 1 | Validate arguments; normalize `p_start_at` to UTC using clinic tz | `22023` on malformed input |
| 2 | **Idempotency advisory lock**: `pg_advisory_xact_lock(hashtextextended('booking:'||clinic_id::text||':'||key_hash, 0))` | Only when key present; transaction-scoped |
| 3 | `SELECT ... FROM idempotency_keys WHERE scope='clinic:'||clinic_id AND key='booking:'||key_hash` | If found and hash matches → return stored confirmation; if hash differs → `CF001` |
| 4 | Resolve context (§7.2) and settings | `42501` / `CF003` |
| 5 | Normalize patient fields; **patient advisory lock** on `('patient:'||clinic_id||':'||coalesce(normalized_phone, lower(email)))` | Serializes duplicate creation |
| 6 | `SELECT` existing patient by user? (none), phone, email, oldest first, `FOR UPDATE` | Same semantics as `find_or_create_patient` |
| 7 | If none: allocate `P-####` via counter; `INSERT patients (clinic_id, patient_number, full_name, phone, email, is_active)` | No `user_id` for anonymous booking |
| 8 | Generate slots for the local date; require exactly one branch for `p_start_at` | `CF002` / `CF004` |
| 9 | Allocate `APT-######` via `clinic_counters` upsert | `INSERT ... ON CONFLICT DO UPDATE ... RETURNING next_value - 1` |
| 10 | `INSERT appointments` with `status='confirmed'`, `source='online'`, `created_by_user_id=NULL`, `fee_minor`, `currency`, `start_at`, `end_at`, `occupied_start_at = start - buffer_before`, `occupied_end_at = end + buffer_after` | `23P01` → `CF002`; unique reference conflict → retry once |
| 11 | `INSERT appointment_status_history (NULL → confirmed, actor NULL, reason 'Appointment booked (public)')` | |
| 12 | Allocate `INV-######`; `INSERT invoices` (`total_minor = fee`, `currency`, `status='unpaid'`) | |
| 13 | `INSERT invoice_items` (`description = service.name`, qty 1, unit/line = fee) | |
| 14 | `INSERT audit_logs` (`action='appointment.created'`, `resource_type='appointment'`, `resource_id=id`, `meta` with source/reference, `request_id`) | |
| 15 | If `p_email` is syntactically valid: `INSERT notification_outbox` (`recipient_email`, subject, body, `kind='appointment_confirmed'`, `dedupe_key='appointment-confirmed:'||id`) inside a subtransaction; failure is swallowed and logged | Outbox only; no `notifications` row |
| 16 | `INSERT idempotency_keys (scope,key,request_hash,response_json,status_code=201,expires_at=now()+interval '24 hours')` | `ON CONFLICT DO NOTHING`; zero rows → `23505` retry once |
| 17 | Return the confirmation row | No patient/invoice/queue fields |

**No queue entry** is created. `add_to_queue` remains a staff check-in operation (E-14); creating a queue number at booking would misrepresent arrival and consume a per-day number before the patient is present.

**No `notifications` row** is created for an anonymous booking. The table requires `user_id NOT NULL` (E-16) and the public caller has no user. Staff notification is a staff-flow concern and must not be synthesized by F22.

### 7.6 Idempotency: the concurrency fix

0.9C D-06 found that `FOR UPDATE` on a non-existent key serializes nothing. 0.9D replaces it with:

1. **Transaction-scoped clinic/key advisory lock** before the first read or write. This serializes every request with the same `(clinic, key)` for the life of the transaction, including the case where no row exists.
2. **Read** the row under the lock. Exact hash match → return the stored response (no writes). Different hash → `CF001`.
3. **Insert** at the end with `ON CONFLICT (scope,key) DO NOTHING`. If the insert affects zero rows, the transaction raises `23505`; the API retries the **whole request once**. On retry the lock is reacquired and the now-committed row is returned. This second path is defense in depth; the advisory lock is the primary serializer.
4. **Request hash** is computed from stable request fields only: `slug`, `doctor_id`, `service_id`, canonical UTC `start_at`, normalized `patient_name`, normalized `phone`, lowercased `email`. It does **not** include a patient id (which does not exist before step 7). This is a correction to the current `create_booking` hash, which includes `patient.id`.
5. **Storage**: `scope = 'clinic:<uuid>'`, `key = 'booking:<sha256(raw key)>'`, `expires_at = now() + interval '24 hours'`. The scope/key scheme is unchanged, so existing rows remain compatible.
6. **Replay response**: stored as the confirmation JSON, not as a full `AppointmentOut`; no patient/invoice/queue data is persisted in the idempotency row.

**Truly concurrent proof (NT-10):** two sessions, same key, same payload, both start before either commits, assert exactly one appointment, one invoice, one history row, one idempotency row, and both responses identical. This is `NOT RUN`.

### 7.7 Slot revalidation versus the exclusion constraint

F22 re-generates slots and requires the requested start to be present. This catches schedule changes, exceptions, notice windows and occupied intervals at transaction time. It is not a lock; two transactions can both see the same free slot.

The final authority is `appointments_no_double_booking`, an `EXCLUDE USING gist (clinic_id WITH =, doctor_id WITH =, tstzrange(occupied_start_at, occupied_end_at, '[)') WITH &&) WHERE (status IN ('confirmed','checked_in','in_progress') AND source <> 'walk_in')` (E-20). The losing insert raises `23P01`; F22 maps it to `CF002` and the whole transaction rolls back, including the patient, invoice and idempotency writes. The client may retry with the same key; the retry sees the slot as occupied and returns `CF002`.

Revalidation alone is therefore **not** claimed to prevent double booking; the exclusion constraint is. This distinction is explicit to avoid repeating 0.9B's false serialization claim.

### 7.8 Counters and reference formats

| Counter name | Format | Width | Consumer |
|---|---|---|---|
| `patient_number` | `P-0001` | 4 | new patient |
| `appointment_reference` | `APT-000001` | 6 | appointment |
| `invoice_number` | `INV-000001` | 6 | invoice |

Allocation is one statement:

```sql
INSERT INTO public.clinic_counters (clinic_id, name, next_value)
VALUES (v_clinic_id, v_name, 2)
ON CONFLICT (clinic_id, name)
DO UPDATE SET next_value = public.clinic_counters.next_value + 1
RETURNING next_value - 1;
```

The row lock taken by `ON CONFLICT DO UPDATE` serializes concurrent allocations. A first-insert race resolves as one insert and one conflict-update. References are unique per clinic by the existing constraints.

### 7.9 Failure, rollback and observability

| Failure | Behaviour |
|---|---|
| Any validation or resolution error | No write; explicit SQLSTATE |
| `23P01` exclusion conflict | Whole transaction rolls back; `CF002`; no orphan patient |
| Counter or unique-reference conflict | Retry the statement once inside the function; on second failure `23505` → generic `500` (should not happen) |
| Outbox insert failure | Swallowed in a subtransaction; booking still commits; a counter/metric records the miss; no PII in the log |
| Audit insert failure | Booking fails (audit is part of the security record); no silent unlogged booking |
| Idempotency insert conflict | `23505`; API retries once; no duplicate appointment because the transaction that lost the insert also created the appointment—**this is why the advisory lock is mandatory** |
| Commit failure | Nothing persists; the API returns `503`; the client retries with the same key |

F22 records `p_request_id` in `audit_logs.request_id`; it does not log raw phone, email, name, token or proof. The API logs the SQLSTATE and a correlation id only (O7).

### 7.10 Algorithm acceptance checks

| # | Check | Status |
|---|---|---|
| A-01 | Slug resolves an active clinic; no client clinic id | `VERIFIED IN DESIGN` |
| A-02 | Doctor/service/link validated in-clinic | `VERIFIED IN DESIGN` |
| A-03 | Duration/price overrides applied; `end_at` derived | `VERIFIED IN DESIGN` |
| A-04 | Buffers populate `occupied_*` | `VERIFIED IN DESIGN` |
| A-05 | Exceptions and schedules match `generate_slots` | `VERIFIED IN DESIGN`; golden test `NOT RUN` |
| A-06 | Branch ambiguity fails closed | `VERIFIED IN DESIGN` |
| A-07 | Counters allocate unique references | `VERIFIED IN DESIGN` |
| A-08 | Advisory-lock idempotency is concurrent-safe | `VERIFIED IN DESIGN`; NT-10 `NOT RUN` |
| A-09 | No queue entry, no `notifications` row | `VERIFIED IN DESIGN` |
| A-10 | Response contains exactly `D-Q5` fields | `VERIFIED IN DESIGN` |

---

## 8. O5 — per-backend context ledger

### 8.1 Recorded decision and the 0.9C deviation

O5 (`0_09:257-258`) approved a per-backend ledger keyed by `backend_pid`, guarded by `backend_start` and a random nonce, with delete-before-insert, a **15-minute TTL**, a definer-only sweep, fail-closed expiry, and session or transaction pooling only (never statement pooling). 0.9B used a five-minute TTL and omitted the nonce in F19 (D-09). 0.9D restores 15 minutes and makes the nonce part of every setter/getter pair.

### 8.2 Schema

```sql
CREATE SCHEMA IF NOT EXISTS app_private;

CREATE TABLE app_private.request_context (
    backend_pid     integer PRIMARY KEY,
    backend_start   timestamptz NOT NULL,
    nonce           text NOT NULL UNIQUE CHECK (nonce ~ '^[0-9a-f]{32}$'),
    user_id         uuid,
    auth_session_id uuid,
    clinic_id       uuid,
    role            text,
    patient_id      uuid,
    doctor_id       uuid,
    context_kind    text NOT NULL CHECK (context_kind IN ('user','clinic','public')),
    created_at      timestamptz NOT NULL DEFAULT pg_catalog.now(),
    expires_at      timestamptz NOT NULL,
    CHECK (expires_at > created_at),
    CHECK (
        (context_kind = 'user'
            AND user_id IS NOT NULL AND auth_session_id IS NOT NULL
            AND clinic_id IS NULL)
        OR (context_kind = 'clinic'
            AND user_id IS NOT NULL AND auth_session_id IS NOT NULL
            AND clinic_id IS NOT NULL)
        OR (context_kind = 'public'
            AND user_id IS NULL AND auth_session_id IS NULL
            AND clinic_id IS NOT NULL)
    )
);
CREATE INDEX request_context_expiry_idx ON app_private.request_context (expires_at);
ALTER TABLE app_private.request_context ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_private.request_context FROM PUBLIC;
```

`backend_pid` is the primary key because a backend can hold exactly one current context. `backend_start` is stored so PID reuse after a backend restart cannot inherit the old row. `nonce` is globally unique (16 CSPRNG bytes, 32 lowercase hex). `expires_at` is `created_at + interval '15 minutes'`.

### 8.3 Setters

| Function | Signature | Validates | Writes |
|---|---|---|---|
| `app.begin_request_context` | `(p_session_id uuid, p_context text, p_nonce text) RETURNS void` | session exists, not revoked/expired; `context_hash` matches `auth_session_context`; user active | deletes this backend's row; inserts `user` row; sets `app.request_nonce` transaction-locally |
| `app.begin_clinic_context` | `(p_session_id uuid, p_context text, p_clinic_id uuid, p_nonce text) RETURNS void` | all of the above plus an **active membership** for the user in the clinic | deletes/inserts `clinic` row; sets nonce |
| `app.begin_public_context` | `(p_clinic_id uuid, p_nonce text) RETURNS void` | clinic exists and is active; no user/session | deletes/inserts `public` row; sets nonce |
| `app.end_request_context` | `() RETURNS void` | none | deletes this backend's row; clears `app.request_nonce` |

**Delete-before-insert** is literal: `DELETE FROM app_private.request_context WHERE backend_pid = pg_backend_pid();` then `INSERT`. There is no `ON CONFLICT` update. If the insert fails, the transaction fails and the old row is already gone in that transaction; the rollback restores the previous row, which is correct because the request did not establish a new context.

**Nonce handling.** The application generates 16 random bytes per request and passes the hex value. The setter stores it and calls `set_config('app.request_nonce', p_nonce, true)`. The getter compares the row's nonce with `current_setting('app.request_nonce', true)`. A stale row from an earlier request on the same pooled backend therefore cannot authorize the next request: the nonce does not match. A caller that sets the GUC without a valid session proof cannot create a row. The nonce is never logged and never returned in an HTTP response.

### 8.4 Getter validation (fail closed)

`app.current_user_id()`, `app.current_clinic_id()`, `app.current_context_kind()` and the internal `current_context()` read **only** the ledger, never a caller-set GUC. Every getter requires all of:

1. `backend_pid = pg_backend_pid()`.
2. `backend_start = (SELECT backend_start FROM pg_stat_activity WHERE pid = pg_backend_pid())`. If the row is invisible or absent, return `NULL` (fail closed); do not fall back.
3. `nonce = current_setting('app.request_nonce', true)`.
4. `expires_at > clock_timestamp()`.
5. For `user`/`clinic`: join `auth_sessions` (`revoked_at IS NULL`, `expires_at > now()`) and `users` (`is_active`). An inactive user returns `NULL` even if the ledger row exists.
6. For `clinic`: membership is re-checked? The setter checked it; the getter re-checks `clinic_memberships` so a revoked membership stops authorization immediately. This is an extra join but preserves least privilege.

Any failure returns `NULL`, and RLS policies produce zero rows. There is no "last known context" cache and no GUC fallback.

### 8.5 Sweep

`app.sweep_request_context(p_retention interval DEFAULT '1 hour') RETURNS integer` is owned by the definer, has **no** `EXECUTE` grant to any login role, and deletes rows with `expires_at <= now() - p_retention`. It is invoked by a scheduler/administrator connection (not the app), or by a definer-owned `pg_cron` job if the deployment supports it. Authorization never depends on the sweep: expired rows are already ignored by §8.4.

A second sweep removes `auth_session_context` rows whose session is revoked/expired and whose `expires_at <= now() - interval '1 day'`, and revokes orphan `auth_sessions` with no context row. It is hygiene only.

### 8.6 Pooling contract

| Mode | Allowed | Reason |
|---|---|---|
| Session pooling | **Yes** | One backend per client session; the ledger row is overwritten per request and expires. |
| Transaction pooling | **Yes**, with the constraint that setter + queries + `end_request_context` are in **one transaction** | A transaction may use one backend for its duration; the ledger is transaction-scoped in practice. |
| Statement pooling | **No** | Different statements of one transaction could land on different backends; the ledger would not follow. This is prohibited, not merely discouraged. |

The application must acquire the connection, call the setter, run all queries, and commit/rollback on the same SQLAlchemy `Session`. The design forbids `AUTOCOMMIT` for authenticated requests. Readiness probes every ledger-backed engine (§16.4). The deployment's actual pooling mode remains `BLOCKED` (`OD-8`); this document does not assert one.

### 8.7 Threat coverage

| Threat | Control |
|---|---|
| Request A's identity leaks into request B on a pooled backend | Delete-before-insert + per-request nonce + 15-minute expiry |
| PID reuse after crash/restart | `backend_start` equality |
| Forged `app.current_user_id` GUC | Getter never reads it; only the ledger |
| Stale row after a failed request | Transaction rollback restores the prior row; the next request's delete/insert and nonce replace it; expiry is the backstop |
| Long-lived request beyond TTL | Getter fails closed at 15 minutes; the request must re-establish context or fail |
| Runtime reads another backend's row | No table grant; RLS enabled; getters are definer-only |
| Sweep never runs | No authorization impact; expired rows ignored; disk growth bounded by backends × 15 minutes |

### 8.8 O5 acceptance checks

| # | Check | Status |
|---|---|---|
| O5-1 | TTL is exactly 15 minutes | `VERIFIED IN DESIGN` |
| O5-2 | Nonce is 16 CSPRNG bytes, unique, not logged | `VERIFIED IN DESIGN` |
| O5-3 | Delete-before-insert | `VERIFIED IN DESIGN` |
| O5-4 | `backend_pid` + `backend_start` + nonce + expiry all checked | `VERIFIED IN DESIGN` |
| O5-5 | Sweep is definer-only | `VERIFIED IN DESIGN` |
| O5-6 | Statement pooling prohibited | `VERIFIED IN DESIGN`; deployment `BLOCKED` |
| O5-7 | Reuse/PID/expiry/rollback tests | `PROPOSED` / `NOT RUN` |

---

## 9. O8 — maintenance-window cutover with `REVOKE ALL`

### 9.1 Recorded decision

O8 (`0_09:308-317`) approved: maintenance-window cutover; **invalidate every legacy refresh session**; all users authenticate again; strict `ver=2` immediately after cutover; no mixed versions; no dual-accept window; target ≤ 30 minutes, hard stop 60; backup/PITR marker; smoke suite; 60-minute watch; rollback tested before cutover and **never** restoring proof-less acceptance.

The phrase "REVOKE ALL" in the recorded decision means **revoke every legacy refresh session**, not merely a SQL `REVOKE`. The design performs both: all legacy sessions are revoked, and no runtime privilege is restored at any point.

### 9.2 Preconditions (all must be true before T0)

| # | Precondition | Evidence |
|---|---|---|
| 1 | Slice 1 and Slice 2 migrations applied and post-checks pass | Migration output |
| 2 | New image built, signed and staged; old image retained only for diagnosis, **not** for rollback traffic | Build record |
| 3 | Workers/outbox/scheduler stopped | Process list |
| 4 | API scaled to zero; no `clinicflow_app`/`clinicflow_rls_runtime`/`clinicflow_auth`/`clinicflow_public` connections remain except the operator | `pg_stat_activity` capture |
| 5 | Backup completed and PITR marker recorded | Backup console |
| 6 | Maintenance page and support comms published | Ticket |
| 7 | Pooling mode confirmed session or transaction; statement pooling disabled | `OD-8` record |
| 8 | Rollback rehearsal completed **without** re-granting proof-less acceptance | Rehearsal record |
| 9 | Smoke suite ready: login, refresh, logout, reset, verify, public availability, public booking, staff read | Test plan |

### 9.3 Cutover sequence

| Step | Action | Abort condition |
|---|---|---|
| 1 | Enter maintenance; record T0 | — |
| 2 | Stop workers, outbox publisher and schedulers | Any still running |
| 3 | Scale API to zero; wait for connections to drain | A non-operator connection persists after 60 s |
| 4 | Create backup/PITR marker | Backup fails |
| 5 | Apply Slice 1 + Slice 2 migrations (if not already applied); run P-01–P-09 and all migration post-checks | Any post-check fails → transaction rollback; stop |
| 6 | **Revoke all legacy sessions**: `UPDATE public.auth_sessions SET revoked_at = now() WHERE revoked_at IS NULL;` and `DELETE FROM app_private.auth_session_context;` | Any error → stop |
| 7 | Verify `SELECT count(*) FROM auth_sessions WHERE revoked_at IS NULL` is 0 | Non-zero |
| 8 | Verify no legacy token can be accepted: strict `ver=2` configuration is on; `REQUIRE_CONTEXT_PROOF=true`; no grace flag exists | Config diff |
| 9 | Deploy the new image to **all** instances at once (no rolling, no canary that serves old code) | Any old-version instance remains |
| 10 | Start API; wait for `/ready` to pass runtime, auth, platform, public and ledger probes | Readiness fails |
| 11 | Run smoke suite; capture redacted results | Any auth/public failure |
| 12 | Start workers/outbox only after API smoke passes | — |
| 13 | Remove maintenance page; start 60-minute watch | — |
| 14 | At T0+60 min, close the window and record evidence | — |

**No mixed versions.** Step 9 is a full replacement, not a rolling deploy. A rolling deploy would let an old instance accept `ver=1` tokens concurrently with the new instance, which O8 forbids.

**Legacy access tokens.** They are stateless and cannot be enumerated or revoked. They are rejected because `ver=2` is mandatory (`O6`) and every legacy refresh session is revoked. The only path to a new token is a login, which requires the new flow.

**Legacy refresh tokens.** After step 6, F7 finds `revoked_at IS NOT NULL` and returns `reused` (or `invalid` if the token hash is unknown), revoking any remaining sessions. The client receives `401` and must log in again.

### 9.4 Rollback

| Failure | Rollback | Forbidden |
|---|---|---|
| New image fails to start | Keep maintenance; fix forward with a new image; do not start the old image | Serving proof-less traffic |
| Migration post-check fails | Transaction rollback; no partial schema | Re-granting runtime auth privileges |
| Readiness fails on one engine | Fix configuration/connectivity; keep maintenance | Disabling the failing probe |
| Public booking fails | Disable public booking (`503`); keep auth/staff on the new image | Restoring `AppointmentOut` or `create_booking` for public |
| Auth outage | `503` fail closed; restore auth DB/credential | Runtime fallback |
| Smoke shows a security regression | Keep maintenance; forward-fix; if unavoidable, roll back the image **and** keep `ver=2` enforcement via configuration | Re-enabling `ver=1` |

A database downgrade is permitted only for a failed Slice 1/2 migration, and it must not restore runtime `auth_sessions`/`auth_tokens` grants or runtime F2/F7/F8/F9. If the downgrade would do that, the downgrade is rejected and the forward fix is mandatory (§11.6).

### 9.5 Evidence to capture

- Timestamps T0, each step, T0+60.
- Migration revision before/after; post-check output.
- `count(*)` of active sessions before and after step 6 (target 0).
- Catalog output for P-01–P-09.
- Redacted smoke results including one legacy-token `401` and one successful `ver=2` login/refresh.
- Pooling mode confirmation.
- Incident log if any abort.

All test outcomes remain `NOT RUN` until this window is actually executed under a separate authorization.

---

## 10. Slice 1 — tenant-traffic continuity and getter sequencing

### 10.1 The D-07 failure

0.9B replaced `app.current_user_id()`/`app.current_clinic_id()` **in place** in Slice 1 while the application still wrote GUCs. Every RLS policy would see `NULL`, every tenant query would return zero rows, and the legacy public route would break. Calling that change "additive" was wrong.

### 10.2 Slice 1 contents (no getter replacement)

Slice 1 adds, and changes nothing that existing traffic depends on:

1. Schema `app_private` (with `USAGE` only; never `REVOKE ALL` followed by `GRANT USAGE`—the D-16 self-cancelling DDL is removed).
2. `app_private.request_context` (§8.2).
3. `app_private.auth_session_context` (§5.2).
4. `app.begin_request_context`, `app.begin_clinic_context`, `app.end_request_context`, `app.sweep_request_context`.
5. **New** getters with distinct names: `app.trusted_user_id()`, `app.trusted_clinic_id()`, `app.trusted_context_kind()`. They read only the ledger.
6. **Existing** `app.current_user_id()`/`app.current_clinic_id()` keep their **current GUC bodies** and remain the ones referenced by all 29 existing policies.
7. No `clinicflow_public` role, no F19/F21/F22, no auth-function changes, no policy changes.
8. Post-checks for the new objects and their ACLs.

Slice 1 is therefore genuinely additive: the old application, old policies and old getters continue to work.

### 10.3 Ordered application/schema steps

| Step | Deploy | Schema state | Application state | Verification |
|---|---|---|---|---|
| S1 | Migration | Ledger + trusted getters added; `current_*` still GUC | Old image | All existing tests pass; tenant queries unaffected |
| S2 | App image A | unchanged | Auth routes use auth engine; deps call `begin_*` **and keep setting GUCs**; staff reads may use `trusted_*`; public route unchanged | Dual mode healthy; ledger rows written; RLS still authorized by GUC |
| S3 | Migration | Replace `current_*` bodies with ledger reads (the **separate getter flip**); policies now use the ledger | Image A still sets GUCs (harmless) | Tenant queries still return data; zero-row regression test passes |
| S4 | App image B | unchanged | Stop setting GUCs; remove compatibility; switch public routes to F10b/F19/F21/F22 and confirmation response | Full suite; NT matrix |
| S5 | Migration | Contract: remove dead compatibility objects only after soak | Image B | No proof-less path remains |

The getter flip is **S3**, not S1. It happens only after S2 has proven that the application can establish a ledger context on every authenticated path and that the ledger is healthy. S4 is the first deploy that removes the GUC fallback from the application. No step accepts a missing proof.

### 10.4 Platform and public continuity

- `get_platform_db` currently sets only `app.current_user_id`. After S3, platform dependencies must call `begin_request_context` before F12–F15, because those functions read the trusted getter. During S2 they do both (ledger + GUC). `X2` from 0.8C is resolved by this ordering.
- The legacy public route keeps `get_public_clinic` + `set_clinic_context` through S3. It is replaced only in S4, after F10b/F19/F21/F22 exist and the public-confirmation response is ready. There is no window in which the public route is broken or uses an unverified clinic id.
- Workers do not use the ledger in Slice 1. They are stopped during the O8 cutover and restarted only after readiness.

### 10.5 Rollback of Slice 1

Drop the new functions/tables/schema objects and the trusted getters. `current_*` and all policies were never changed, so tenant traffic is unaffected. No tenant data was touched. This is the safest rollback in the programme and is why the ordering matters.

### 10.6 Continuity acceptance checks

| # | Check | Status |
|---|---|---|
| C-01 | Slice 1 leaves `current_*` and policies unchanged | `VERIFIED IN DESIGN` |
| C-02 | S2 dual-writes ledger and GUC | `VERIFIED IN DESIGN` |
| C-03 | S3 flips getters only after S2 is healthy | `VERIFIED IN DESIGN` |
| C-04 | S4 is the first deploy without GUCs | `VERIFIED IN DESIGN` |
| C-05 | Public route is not replaced before F19/F21/F22 exist | `VERIFIED IN DESIGN` |
| C-06 | Zero-row regression test exists | `PROPOSED` / `NOT RUN` |

### 10.7 Forbidden transitional states

The compatibility window in S2 is the only period in which the old GUC path exists alongside the ledger. It is bounded and cannot become an authorization fallback.

| Forbidden state | Why | Enforcement |
|---|---|---|
| A trusted getter falls back to `app.current_user_id` when the ledger row is missing | That would re-create the forgeable identity path the design removes | Getter code review + NT-04; getter reads only `app_private.request_context` |
| A request is authorized by GUC after the S3 flip | New identity and old identity would disagree; a stolen GUC would still work | S3 post-check: no policy references the GUC body; NT-04 |
| S2 introduces a new feature that depends on GUC identity | The feature would break or become bypassable at S3 | S2 scope limited to dual-write and existing routes |
| Two token versions are accepted at any time | O6/O8 forbid a mixed-version window; `ver=1` is proof-less | Strict `ver=2` from S2 onward for auth routes that use v2; O8 revokes all legacy sessions |
| A kill switch or environment flag re-enables GUC identity or `ver=1` | A rollback could silently reopen the vulnerability | No such flag exists in the design; config review at S3/S4 |
| Rollback after S4 restores GUC getters | App B no longer writes GUCs, so every tenant query would return zero rows; worse, a future app could be authorized by a forgeable value | After S4, forward-fix only (§11.6) |
| A long-lived connection keeps a stale ledger row across requests | Pooled identity leak | Nonce + `backend_start` + TTL (§8.4); NT-17 |

**S2 is not a security boundary.** It proves the ledger can be established on every path while the old policy input still works. The security properties of the target architecture begin at S3 (getter flip) and are complete at S4 (no GUC writes). No claim in this document treats S2 as evidence that the new boundary is enforced.

---

## 11. Migration, rollback and downgrade safety

### 11.1 Revision plan (placeholders; no revision is created here)

| Rev | Name | Contents | Depends on | Downgrade |
|---|---|---|---|---|
| R1 | `sr02_phase1_context_store` | `app_private` schema, `request_context`, `auth_session_context`, setters, trusted getters, sweep, ACLs, post-checks | current head | Drop new functions/tables/schema; existing getters/policies untouched |
| R2 | `sr02_phase1_auth_v2` | F9 v2, F7 v2, F8 v2, F16, F17, F18, F24; drop old signatures; runtime `auth_sessions`/`auth_tokens` revoke; definer grants; post-checks | R1 | Drop v2 functions; restore old signatures **without** restoring runtime grants; only with the matching pre-v2 app image |
| R3 | `sr02_phase1_public_boundary` | `clinicflow_public` role assertion, F10b/F19/F21/F22, restrictive policies, public grants, definer grants, post-checks | R2, OD-2/OD-4, OD-5 evidence | Drop policies/functions; revoke public grants; set role `NOLOGIN`; never re-grant runtime tenant access |
| R4 | `sr02_phase1_getter_flip` | Replace `current_user_id()`/`current_clinic_id()` bodies with ledger reads; keep names/signatures | S2 healthy | Restore GUC bodies **only** if the app image still sets GUCs; forbidden after S4 |
| R5 | optional hardening | `FORCE RLS` or extra catalog assertions, only if separately approved | R3/R4 | Reviewed inverse |

Each revision is one reversible migration. No unrelated migration is created. `R4` is not combined with `R1`; that combination is exactly the D-07 defect.

### 11.2 Expand / contract

1. **Expand (R1–R3):** additive objects; old app and old routes continue to work. R2 changes function signatures, so it must be deployed with app image A (which knows both signatures? No): R2 drops the old F9/F7 signatures. The old app calls the old signatures. Therefore **R2 must be applied at the same maintenance boundary as app image A**, not before it. The safe ordering is:
   - R1 (additive) → soak.
   - Build image A with v2 calls.
   - At the change window: apply R2, deploy image A, verify; old image is not allowed to run after R2.
   - R3 (public) can be applied after R2; image A still uses the legacy public route until image B.
   - R4 after image A proves ledger health.
   - Image B after R4.
2. **Contract (R5/app B):** remove compatibility and dead paths only after soak. No migration in this programme re-grants a revoked privilege.

### 11.3 Locking and online-safety

| Operation | Lock | Mitigation |
|---|---|---|
| `CREATE SCHEMA/TABLE` | none on existing tables | New objects only |
| `CREATE INDEX` on new tables | none on existing tables | New tables only |
| `CREATE OR REPLACE FUNCTION` | function lock | Brief; run in window |
| `DROP FUNCTION old signature` | function lock; fails if dependents exist | Drop only after app A is staged; check `pg_depend` |
| `REVOKE/GRANT` | ACL lock on object | Brief |
| `CREATE POLICY` on an existing table | `ACCESS EXCLUSIVE` | Maintenance window; no concurrent traffic |
| `ALTER FUNCTION ... OWNER` | function lock | Window |
| Replacing `current_*` bodies (R4) | function lock; policies re-evaluate on next query | Window; zero-row regression test immediately after |

No table rewrite, no column type change, no backfill. `auth_sessions` and `auth_tokens` schemas are unchanged; only privileges and functions change.

### 11.4 Function replacement and dependency checks

- Before dropping an old signature, assert no view, policy, trigger or function depends on it (`pg_depend`). A dependent object aborts the migration.
- `CREATE OR REPLACE` cannot change the return type; v2 functions therefore use **new names or new signatures** and the old ones are dropped. F9's 5-argument signature cannot be replaced in place by a 7-argument one; both can coexist temporarily only if the old one is revoked from every principal. The design drops the old one in R2 and asserts `to_regprocedure('app.auth_create_session(uuid,text,timestamptz,text,text)') IS NULL`.
- The same rule applies to F7 (5→6 arguments).

### 11.5 Post-checks (must run inside the migration)

Every revision ends with the checks in §4.6, plus:

| # | Assertion |
|---|---|
| M-01 | `alembic_version` equals the revision being applied |
| M-02 | The old F9/F7 signatures are absent after R2 |
| M-03 | All new functions are `prosecdef`, owned by definer, pinned `search_path`, `PUBLIC` has no `EXECUTE` |
| M-04 | `clinicflow_public` has zero table/sequence privileges; not a member of app/auth/definer |
| M-05 | Runtime has no privilege on `auth_sessions`/`auth_tokens` and no execute on auth functions |
| M-06 | Restrictive policies exist, are `RESTRICTIVE`, and target the intended roles |
| M-07 | No `SECURITY DEFINER` function owned by a superuser or login role |
| M-08 | No role is a member of `clinicflow_definer` |
| M-09 | `app_private` objects have RLS enabled and no login-role grants |
| M-10 | The new getters return `NULL` without a ledger row (fail-closed smoke) |

A failed check aborts the transaction. A migration that applies but cannot prove its invariants is rejected.

### 11.6 Downgrade rules

| Situation | Allowed | Forbidden |
|---|---|---|
| R1 fails | Drop R1 objects | Touching `current_*` or policies |
| R2 fails after old signatures dropped, before app A | Restore old signatures and the old app image; **do not** restore runtime auth grants | Runtime `auth_sessions`/`auth_tokens` DML; runtime F2/F7/F8/F9 |
| R3 fails | Drop R3 objects; set public role `NOLOGIN` | Re-granting runtime tenant access |
| R4 fails after S4 | Forward-fix only | Restoring GUC getters while app B no longer sets GUCs (zero-row outage) |
| Any downgrade after O8 | Forward-fix only | Re-enabling `ver=1`, restoring proof-less acceptance, or re-granting auth privileges |

A downgrade that restores a revoked privilege is not a rollback; it is a security regression. The migration's `downgrade()` must be reviewed against this table before it is written.

### 11.7 Data migration and compatibility

- No tenant row is rewritten.
- Existing `idempotency_keys` rows remain valid (`scope/key` unchanged); the request hash construction changes, so a key minted by the old code with a different hash returns `CF001` after upgrade. This is intentional: the caller retries with a new key. Document it in release notes; do not silently accept a hash mismatch.
- Existing sessions are not backfilled with context rows. They are revoked at O8. Before O8, image A cannot use them (no context row); the design expects the cutover to be the first v2 login.
- No `request_context` backfill; rows are ephemeral.
- `auth_tokens` rows remain; their issuance/consumption path changes, not their schema. Unused legacy reset tokens remain valid until expiry and are consumed by F16 (which validates purpose/used/expiry). If the owner wants all legacy tokens invalidated at cutover, add `UPDATE auth_tokens SET used_at=now() WHERE used_at IS NULL` to the O8 step; this is **`NEEDS OWNER DECISION`** (`OD-13`) because it invalidates outstanding reset links.

---

## 12. Additional architectural review

The 0.9C gate asked for a review beyond the seventeen defects. Each item below is a finding, its impact, and the design response. None is implemented.

### 12.1 Definer ownership and `search_path`

**Finding AF-01.** Existing definer functions use `SET search_path = pg_catalog, public`. `public` is writable by the database owner and, in older PostgreSQL defaults, by `PUBLIC`. A definer function that resolves an unqualified object through `public` can be tricked if an attacker can create an object there. The functions also call `app_private` objects, which are not on that path.

**Design response:**

- Every **new** definer function uses `SET search_path = pg_catalog` and fully qualifies every object (`public.users`, `app_private.request_context`). This removes the writable-schema dependency entirely.
- Existing functions keep their pinned path until reviewed; the migration asserts `proconfig` and records the exception. A follow-up may normalize them.
- The migration asserts `has_schema_privilege('public', 'CREATE')` is false for every login role, and that `PUBLIC` has no `CREATE` on schema `public`. If the live database grants it (legacy default), that is a finding and the migration fails.
- The definer is `NOLOGIN`, `NOINHERIT`, `BYPASSRLS`, owns no table, and is not a member of any login role.

### 12.2 `PUBLIC` execute

**Finding AF-02.** PostgreSQL grants `EXECUTE` on new functions to `PUBLIC` by default. A single missed `REVOKE` makes an auth or public function callable by every role, including a compromised runtime role.

**Design response:**

- Every function in `app` is created, then `REVOKE ALL ON FUNCTION ... FROM PUBLIC`, then granted explicitly to one principal.
- The post-check inspects `pg_proc.proacl`/`aclexplode` and fails if `PUBLIC` has `EXECUTE`.
- Trigger functions (`guard_user_security_columns`) also have `PUBLIC` revoked; they need no grant to fire.
- No `GRANT EXECUTE ON ALL FUNCTIONS` is used in Phase 1. The initial broad grant (E-07) is historical; new functions are explicit.

### 12.3 Role membership and `SET ROLE`

**Finding AF-03.** `clinicflow_definer` is `NOINHERIT`, but membership still permits `SET ROLE`. Any role that is a member of the definer could become it and bypass every policy and grant. Similarly, membership in `clinicflow_auth` or `clinicflow_public` would let the runtime use their function surfaces.

**Design response:**

- Assert `pg_auth_members` has **no** member of `clinicflow_definer`, `clinicflow_auth` or `clinicflow_public` except the intended login role itself.
- `clinicflow_app` may be a member of `clinicflow_rls_runtime` (or vice versa) only as today; both are the same privilege set.
- The migration role is not a member of the definer and is never used as an application DSN.
- `SET ROLE` is not used by application code. A connection's `session_user` is the login role; the design's guard checks depend on this.
- The `guard_user_security_columns` gate (`session_user = clinicflow_auth`) is preserved; `current_user` inside a definer is the definer, which is why the guard has an explicit definer branch limited to `last_login_at`, `password_hash`, `is_verified` (E-25).

### 12.4 `FORCE ROW LEVEL SECURITY`

**Finding AF-04.** 26 tables have RLS enabled and zero have `FORCE ROW LEVEL SECURITY` (E-26). The table owner bypasses RLS. If the application ever connects as the owner—for example because `DATABASE_MIGRATION_URL` falls back to `DATABASE_URL` (E-28)—RLS is silently disabled.

**Design response:**

- The release invariant is role separation, not `FORCE RLS`: the runtime DSN must be `clinicflow_rls_runtime`, never the owner; the migration DSN must be distinct and must not be used by the API.
- `FORCE RLS` is a defence-in-depth option. It is **deferred** because it would also apply to migrations/seeds and needs a separate review of the definer/owner path. It is not required to close D-01–D-17.
- The readiness/deployment check asserts `current_user` for the runtime engine is not the table owner and has `rolbypassrls = false`.
- `AF-04` is recorded for G2; it is not silently claimed as implemented.

### 12.5 Policy composition

**Finding AF-05.** The existing 29 policies are permissive. Adding a restrictive policy is the only way to subtract access. A restrictive policy that targets only `clinicflow_app` does not constrain `clinicflow_public` (D-08).

**Design response:**

- `public_context_denied` is `AS RESTRICTIVE FOR ALL TO clinicflow_app, clinicflow_public` on the sensitive class, with `USING`/`WITH CHECK` `app.current_context_kind() IS DISTINCT FROM 'public'`.
- Because permissive policies are OR-ed and restrictive are AND-ed, a public context cannot read the sensitive class even if a future permissive policy or grant is added.
- `clinicflow_public` has zero table grants, so the policy is a second barrier, not the primary control.
- The expected policy count is `29 + N`; `N` is read from the catalog at implementation, not guessed. The migration post-check asserts every listed table has the restrictive policy and that no policy targets a role that does not exist.
- `current_context_kind()` returns `NULL` without a ledger row; `NULL IS DISTINCT FROM 'public'` is true, so a request with no context is **not** blocked by this policy (it is blocked by RLS returning no rows for lack of identity). This is intentional: the restrictive policy denies the *public* context, not the absence of all context.

### 12.6 Auth / platform separation

**Finding AF-06.** Mixing auth and runtime work on one connection would let a runtime compromise call auth functions or read verifiers; mixing platform and runtime would expose F12–F15. The code already has separate engines, but the auth path still calls F9/F7/F8/F2 on the runtime session (E-10, E-11).

**Design response:**

- Three login principals, three DSNs, three pools: runtime, auth, platform (plus public for public routes). No fallback: empty DSN fails closed (`PlatformDatabaseNotConfigured` pattern; the auth engine must do the same).
- The auth engine is used for F1/F2/F7/F8/F9/F16/F17/F18/F24 **only**. It has zero table grants. It never serves tenant queries.
- The runtime engine is used for tenant queries and ledger setters **only**. It has no auth function grants and no auth table privileges.
- The platform engine is used for F11–F15 only; after the getter flip it must establish the same trusted context before F12–F15 (`X2`).
- The public engine is used for F10b/F19/F21/F22 only; zero table grants.
- A request that needs two engines (e.g., login: auth F1/F9, then runtime setter) uses two sessions and two transactions. There is no distributed transaction; F9 commits before the runtime setter, and a setter failure triggers F8. This is the bootstrap-failure path in §5.7.

### 12.7 SQL injection impact

**Finding AF-07.** Dynamic SQL inside a definer function is a privilege-escalation primitive: injected SQL runs as the definer with `BYPASSRLS`. The design must not concatenate caller input into SQL.

**Design response:**

- No dynamic SQL in the new functions. All statements are static; all values are bind parameters.
- Identifiers are never taken from input. Where a dynamic identifier is unavoidable, use `format('%I', ...)` with a whitelist, never `%s`.
- The advisory-lock key is computed with `hashtextextended(text, bigint)`, not by string interpolation into a statement.
- Error messages never include the SQL, the parameter values, or the DSN. `hide_parameters=True` is required (§16.5).
- A code-review check rejects any `EXECUTE format(` in the auth/public functions unless the format string is a constant and every identifier is whitelisted.

### 12.8 Connection pooling

**Finding AF-08.** The ledger is per backend. Statement pooling can move statements of one transaction to different backends, silently detaching the context. Transaction pooling is safe only if the whole request transaction uses one backend.

**Design response:** §8.6. Session or transaction pooling only; statement pooling is prohibited by deployment contract and asserted by the readiness probe (`OD-8`). The application does not use `AUTOCOMMIT` for authenticated requests. Pool sizes: runtime 10+20 (current), auth 2+3 (current), platform 5+10 (current), public 2+3 (proposed). No pool is shared across principals.

### 12.9 Error leakage

**Finding AF-09.** The unhandled-exception handler and the database driver can leak SQL, parameter values or schema names if they are logged or returned. The current engines do not set `hide_parameters` (D-12), and the auth functions handle secrets.

**Design response:**

- `hide_parameters=True` on every engine before Slice 4 acceptance.
- The API maps known SQLSTATEs to static codes; unknown exceptions return a generic `500` with a correlation id and no database text.
- The unhandled handler logs exception type + correlation id only; no `str(exc)` for database errors (which can include the statement).
- PostgreSQL `log_statement`/`log_min_duration_statement` must not capture bind values in production; `log_parameter_max_length = 0` for the app roles if the deployment controls it.
- A log-capture test asserts that no token, proof, hash, `sid`, nonce, password, phone or email appears in captured logs for a login, refresh, reset and booking. `NOT RUN`.

### 12.10 Audit and observability

**Finding AF-10.** Authentication events are not recorded in `audit_logs`; only business actions are. Incident response cannot answer "which session was created/rotated/revoked for this user, and when" without querying `auth_sessions`, which is being locked down.

**Design response:**

- F9/F7/F8/F16/F17/F18/F24 insert an `audit_logs` row with `clinic_id NULL`, `actor_user_id` (where known), `action` (`auth.session.created`, `auth.session.rotated`, `auth.session.revoked`, `auth.token.issued`, `auth.password.reset`, `auth.email.verified`), `resource_type='auth_session'|'auth_user'`, `resource_id`, `meta` with status/result only, `request_id`. No raw token, hash, proof or nonce.
- This requires `INSERT` on `audit_logs` for the definer (auth columns); it is added to §4.4. Audit insert failure aborts the auth operation (fail closed for security-relevant events).
- Metrics: auth failure rate by code, 5xx rate, readiness state, ledger sweep lag, idempotency conflicts. No user identifiers as labels.
- Rate-limit events and public booking outcomes are counted, not logged with PII.
- Trace/APM must not capture request bodies, cookies or authorization headers (`O7`).

---

## 13. Authentication lifecycle: registration, reset and verification

### 13.1 Current paths and why they fail the boundary

`VERIFIED IN SOURCE`:

| Flow | Current behaviour | Defect |
|---|---|---|
| Register | `register()` inserts `users` and `patients` on the runtime session; calls F9 | Runtime can create a user with an attacker-chosen password; F1+F9 will then authenticate it. `users` INSERT is a runtime privilege. |
| Login | F1 on auth engine; F2 and F9 on runtime session | F2/F9 are runtime-callable (D-01); session creation is split across two sessions. |
| Forgot | Reads `users`, directly updates `auth_tokens`, enqueues the **raw token in the outbox body** | Runtime can mint a reset token; the raw token is persisted in a tenant table. |
| Reset | Reads `auth_tokens`, updates `users.password_hash` under a GUC guard, marks the token used, directly revokes sessions | Runtime can consume any token; no atomic consume+revoke; guard is not an authorization boundary for a runtime caller. |
| Verify | Reads `auth_tokens`, sets `is_verified` under the guard | Same as reset, without session revocation. |
| Resend | Requires an authenticated user, calls `issue_verification` (direct `auth_tokens` insert) | Runtime minting again; raw token in outbox body. |

The O2 remediation in §4 removes the table privileges. This section defines the functions that replace them and the delivery semantics that must change so the raw token does not simply move from `auth_tokens` to `notification_outbox.body`.

### 13.2 F24 — token issuance (auth-only)

```
app.auth_issue_token(
    p_email       text,
    p_purpose     text,          -- 'password_reset' | 'email_verification'
    p_token_hash  text,
    p_expires_at  timestamptz
) RETURNS TABLE (issued boolean, user_id uuid)
```

1. Normalize the email (`lower(trim())`).
2. Validate purpose against the enum; reject others with `22023`.
3. Lock the user row `FOR SHARE`; require `is_active`.
4. Invalidate prior unused tokens for the same `(user_id, purpose)` by setting `used_at = now()` (current behaviour).
5. Insert the new token (`id`, `user_id`, `token_hash`, `purpose`, `expires_at`, `created_at`).
6. Return `(true, user_id)`; if the user is absent/inactive, return `(false, NULL)` **without** raising, so the API can return the same generic message and timing profile.

The application generates the raw token with the same CSPRNG used for refresh tokens; only its SHA-256 hash is passed to F24. F24 never returns the raw token and never writes it to a table.

### 13.3 F16 — reset consumption (auth-only)

```
app.auth_consume_password_reset(
    p_token_hash     text,
    p_password_hash  text
) RETURNS TABLE (user_id uuid, status text)
```

Status: `ok`, `invalid`, `expired`, `used`, `disabled`.

**Lock order:** user first, then token, matching §5.7 even though the token row is not a session.

1. `SELECT user_id FROM auth_tokens WHERE token_hash = p_token_hash AND purpose='password_reset'` **without** a lock. If absent → `(NULL,'invalid')`.
2. `SELECT id, is_active FROM users WHERE id = v_user_id FOR UPDATE;` If absent/inactive → `disabled`.
3. `SELECT * FROM auth_tokens WHERE id = v_token_id FOR UPDATE;` Revalidate hash, purpose, `used_at IS NULL`, `expires_at > now()`.
4. Update `users.password_hash = p_password_hash`.
5. Set `auth_tokens.used_at = now()` for this token; invalidate any sibling unused reset tokens.
6. Revoke every active session for the user and delete every context row (F18 logic inline).
7. Return `(v_user_id, 'ok')`.

A `used`/`expired`/`invalid` result writes nothing. A valid reset therefore has exactly one winner; concurrent submissions serialize on the user lock and the token lock.

### 13.4 F17 — verification consumption (auth-only)

```
app.auth_consume_email_verification(p_token_hash text)
RETURNS TABLE (user_id uuid, status text)
```

Same lock order and one-time semantics as F16, but sets `users.is_verified = true` and does **not** revoke sessions. Status: `ok`, `invalid`, `expired`, `used`, `disabled`.

### 13.5 F18 — revoke all sessions (auth-only)

```
app.auth_revoke_all_sessions(p_user_id uuid) RETURNS integer
```

1. `SELECT id FROM users WHERE id = p_user_id FOR UPDATE;` If absent → `0`.
2. `UPDATE auth_sessions SET revoked_at = now() WHERE user_id = p_user_id AND revoked_at IS NULL;`
3. `DELETE FROM app_private.auth_session_context WHERE session_id IN (all sessions of the user);`
4. Return the number revoked.

Used by F16, by an administrative disable flow, and by incident response. It is not callable by runtime.

### 13.6 F25 — registration (proposed, OD-10)

```
app.auth_register_user(
    p_email          text,
    p_password_hash  text,
    p_full_name      text,
    p_phone          text
) RETURNS TABLE (user_id uuid, status text)
```

Status: `ok`, `email_taken`. The function:

1. Validates a non-empty email/password hash/full name; normalizes the email; rejects a malformed phone.
2. `INSERT INTO users (email, password_hash, full_name, phone, is_verified, is_active) SELECT ... WHERE NOT EXISTS (SELECT 1 FROM users WHERE email = p_email) RETURNING id;`
3. If no row, return `(NULL,'email_taken')`; the API maps it to `409 EMAIL_TAKEN` **or** a generic success if the owner chooses anti-enumeration (`OD-15`).
4. Never creates a session. The caller then performs the normal F9 flow after a successful registration, or requires email verification first (`OD-15`).
5. Writes an `audit_logs` row `auth.user.registered` (no password material).

This removes runtime `INSERT` on `users` from the registration path. If the owner does not ratify F25, runtime retains the ability to create an account with a known password, and that must be recorded as an accepted residual, not described as closed.

**Clinic linking at registration.** The current `clinic_slug` branch creates a patient record. That write needs a clinic-scoped context and must not be smuggled into F25 (which has no clinic context). The design keeps patient creation on the tenant path **after** the user exists, under an explicit clinic context, or defers it to the patient-portal invite flow. The exact UX is `NEEDS CLARIFICATION`; the security rule is that F25 never writes tenant tables and a runtime caller cannot choose a `user_id` for an existing account.

### 13.7 Raw auth tokens must not be persisted in the outbox

**Finding AF-14 (critical).** The forgot/reset/resend routes pass the **raw** token into `enqueue_email`, which stores it in `notification_outbox.body` (E-11; the B3 remainder recorded in the tracker as `BLOCKED`). `auth_tokens` stores only a hash, but the outbox stores the bearer secret in plaintext. Any principal that can read `notification_outbox`—including a future worker credential or a runtime compromise that finds a readable row—can reset the account. This defeats the purpose of moving token issuance to F24.

**Design response (required, not optional):**

1. Auth emails that contain a raw token are **not** written to `notification_outbox` at all.
2. The auth service sends them through a synchronous mail adapter (provider call) after F24 commits. The raw token exists only in process memory for the duration of the send.
3. If the send fails, the API still returns the generic success message; the user can request another link. There is no persisted retry containing the secret.
4. The outbox remains for non-secret notifications (appointment confirmations, staff notices). It must never carry a reset/verification token, a password, a session id, or a proof.
5. A log-capture test asserts the token never appears in `notification_outbox`, application logs, APM traces or error bodies.

This changes notification semantics and is recorded as part of `OD-7` (notification delivery). The recommended option is synchronous auth-email delivery with no secret persistence. The alternative—encrypting the token in the outbox with an application key—still places a decryptable secret at rest and is not recommended; if chosen, it requires key separation, rotation and a worker that never logs the body, and remains a residual.

### 13.8 Anti-enumeration and rate limits

| Flow | Response | Enumeration risk | Control |
|---|---|---|---|
| Forgot | Always "If an account exists…" | None from the body | Constant-ish timing; F24 returns `issued=false` without raising |
| Resend | Requires authentication | None (own account) | Rate limit per user |
| Register | `409 EMAIL_TAKEN` currently | **Yes**: reveals an account | `OD-15`: keep explicit (UX) or return generic success and send a "you already have an account" email |
| Reset | `422` for invalid/expired/used | Low; token is unguessable | Uniform message; no user id |
| Verify | `422` for invalid/expired/used | Low | Uniform message |
| Login | `401 INVALID_CREDENTIALS` for wrong password and unknown user | None; constant-time dummy hash | Existing behaviour |

Rate limits are `NEEDS OWNER DECISION` (`OD-6`): per-IP and per-identifier thresholds for login, forgot, reset, verify, resend and register. Proposed safe defaults: login 10/10 min/IP + 5/15 min/email; forgot 5/hour/email + 20/hour/IP; reset 10/hour/IP; register 5/hour/IP; resend 3/hour/user. They are enforced at the edge/application, return `429` with `Retry-After`, and never write the identifier to logs.

### 13.9 Email verification policy

`authenticate` does **not** require `is_verified` before issuing a session. Registration returns a session immediately. This is a product decision, not a database defect, but it affects account recovery and public-booking contact trust. `OD-15` records the choice:

- (a) keep login-before-verification (current);
- (b) require verification before login (stricter; affects onboarding);
- (c) allow login but restrict sensitive actions (password change, clinic linking) until verified.

The design default is (a), with verification required before changing an email address. The owner must choose; no silent change.

### 13.10 Auth event audit

F9/F7/F8/F16/F17/F18/F24/F25 write `audit_logs` rows as described in §12.10. The audit row contains the action, result status, user id (where known), session id (for session events) and request id. It never contains a token, hash, proof, nonce, password or email body. Audit failure aborts the auth operation.

### 13.11 Lifecycle acceptance checks

| # | Check | Status |
|---|---|---|
| L-01 | Runtime cannot execute F16/F17/F18/F24/F25 | `VERIFIED IN DESIGN` |
| L-02 | F24 issues without returning or persisting the raw token | `VERIFIED IN DESIGN` |
| L-03 | F16/F17 are atomic, one-time and lock user→token | `VERIFIED IN DESIGN` |
| L-04 | F16 revokes all sessions and contexts | `VERIFIED IN DESIGN` |
| L-05 | No raw token in outbox/logs | `VERIFIED IN DESIGN`; implementation `BLOCKED` by `OD-7` |
| L-06 | Registration does not run on runtime table DML | `PROPOSED`; `OD-10` |
| L-07 | Rate limits and verification policy decided | `NEEDS OWNER DECISION` |
| L-08 | Positive/negative tests for reuse, expiry, concurrent reset | `PROPOSED` / `NOT RUN` |

---

## 14. Public principal, function surface and policies

### 14.1 `clinicflow_public` role

The role is a **login** role because it carries a DSN, but it has no table or sequence privileges and is not a member of any other application role.

| Property | Value | Assertion |
|---|---|---|
| `rolcanlogin` | true | P-01 |
| `rolsuper` | false | P-01 |
| `rolbypassrls` | false | P-01 |
| `rolcreaterole` / `rolcreatedb` | false | P-01 |
| `rolinherit` | false (recommended) | P-01 |
| table/sequence privileges in `public` | **none** | P-01 |
| schema privileges | `USAGE` on `public` only | P-01 |
| membership | not a member of app/runtime/auth/platform/definer | P-07 |

The migration creates the role `NOLOGIN` if absent and asserts the flags; the operator enables `LOGIN` and sets the password out of band. A migration never contains a password. If the role is missing and the operator has not created it, the migration fails with an instruction, not a silent skip. `DATABASE_PUBLIC_URL` is a separate secret; empty means public routes return `503` and never fall back to runtime.

### 14.2 Public request sequence

1. `get_public_db` acquires a `clinicflow_public` connection and generates a per-request nonce.
2. `F10b(slug)` returns the active clinic profile (approved fields only) or zero rows → `404`.
3. `F19(clinic_id, nonce)` validates the clinic is still active and writes a `public` ledger row for this backend. No user/session identity is fabricated.
4. `F21` (availability) or `F22` (booking) re-resolves the slug and validates all identifiers in-clinic. The client never supplies `clinic_id`.
5. `end_request_context()` deletes the row. The transaction commits before the connection returns to the pool.

A request that skips step 3 cannot read anything through `current_*`; public functions do not depend on the ledger for their own authorization, but the ledger is required for any policy-mediated read and for F20. The public route therefore fails closed if the setter fails.

### 14.3 Policies

`public_context_denied` is created on every sensitive table in §9.4 of 0.9B, with the corrected role list:

```sql
CREATE POLICY public_context_denied ON <table>
    AS RESTRICTIVE
    FOR ALL
    TO clinicflow_app, clinicflow_public
    USING (app.current_context_kind() IS DISTINCT FROM 'public')
    WITH CHECK (app.current_context_kind() IS DISTINCT FROM 'public');
```

- `clinicflow_public` has no table grants, so the policy is a second barrier; it becomes load-bearing only if a future migration accidentally grants a table privilege.
- The policy is **not** created on tables the public projection legitimately needs, because the public principal never reads tables directly. It is created on the sensitive class listed in 0.9B §9.4.
- `app.current_context_kind()` (F20) is a definer function granted to app and public; it returns `NULL` when no ledger row exists. `NULL IS DISTINCT FROM 'public'` is true, so a no-context request is not blocked by this policy—it is blocked by the absence of a grant and by RLS on the table. This is deliberate and must be tested (NT-07).
- No policy targets a role that does not exist. The migration asserts every role in every policy exists.

### 14.4 Public reachability matrix

| Table | Public table privilege | Public path |
|---|---|---|
| `clinics` | none | F10b/F19 projection |
| `clinic_settings` | none | F21/F22 settings read |
| `clinic_branches` | none | F10b/F21/F22 projection |
| `doctors` | none | F10b/F21/F22 projection |
| `services` | none | F10b/F21/F22 projection |
| `doctor_services` | none | F21/F22 duration/price |
| `doctor_schedules` | none | F21/F22 slot windows |
| `schedule_exceptions` | none | F21/F22 blockers/extra |
| `patients` | none | F22 write only (no read back) |
| `appointments` | none | F22 write; F21 occupancy read |
| `appointment_status_history` | none | F22 write |
| `invoices`, `invoice_items` | none | F22 write |
| `payments`, `refunds` | none | **none** |
| `queue_entries` | none | **none** (no queue at booking) |
| `clinic_counters` | none | F22 counter allocation |
| `idempotency_keys` | none | F22 read/write within scope |
| `audit_logs` | none | F22 insert |
| `notification_outbox` | none | F22 optional email insert |
| `notifications` | none | **none** |
| `users`, `auth_sessions`, `auth_tokens` | none | **none** |
| `clinic_memberships` | none | **none** (F22 does not need it) |
| `platform_admins` | none | **none** |
| `app_private.*` | none | **none** |

This corrects D-17: "R/DML staff" is not used for `clinics`; the public reachability is a function projection, and the table privilege is none.

### 14.5 Definer grants for F19/F21/F22

| Table | Privilege | Columns |
|---|---|---|
| `clinics` | `SELECT` | `id, name, slug, timezone, currency, status, phone, email, address, about, brand_color` |
| `clinic_settings` | `SELECT` | `clinic_id, slot_granularity_minutes, min_notice_minutes, max_advance_days, buffer_before_minutes, buffer_after_minutes, allow_public_booking` |
| `clinic_branches` | `SELECT` | `id, clinic_id, name, address, phone, timezone, is_active` |
| `doctors` | `SELECT` | `id, clinic_id, display_name, specialty, qualifications, bio, is_active` |
| `services` | `SELECT` | `id, clinic_id, name, description, duration_minutes, price_minor, currency, is_active` |
| `doctor_services` | `SELECT` | `clinic_id, doctor_id, service_id, duration_override_minutes, price_override_minor` |
| `doctor_schedules` | `SELECT` | `clinic_id, doctor_id, branch_id, weekday, start_time, end_time, effective_from, effective_to, is_active` |
| `schedule_exceptions` | `SELECT` | `clinic_id, doctor_id, branch_id, starts_at, ends_at, exception_type` |
| `appointments` | `SELECT` | `clinic_id, doctor_id, occupied_start_at, occupied_end_at, status, source` (occupancy only) |
| `patients` | `SELECT`, `INSERT` | `id, clinic_id, patient_number, full_name, phone, email, is_active, created_at` |
| `appointments` | `INSERT` | `id, clinic_id, branch_id, patient_id, doctor_id, service_id, reference, start_at, end_at, occupied_start_at, occupied_end_at, status, source, fee_minor, currency, created_by_user_id` |
| `appointment_status_history` | `INSERT` | `id, clinic_id, appointment_id, from_status, to_status, actor_user_id, reason, created_at` |
| `invoices` | `INSERT` | `id, clinic_id, appointment_id, invoice_number, total_minor, currency, status, issued_at` |
| `invoice_items` | `INSERT` | `id, clinic_id, invoice_id, description, quantity, unit_price_minor, line_total_minor` |
| `clinic_counters` | `SELECT`, `INSERT`, `UPDATE` | `clinic_id, name, next_value` (update only `next_value`) |
| `idempotency_keys` | `SELECT`, `INSERT`, `UPDATE` | `scope, key, request_hash, response_json, status_code, expires_at, created_at` (update only `response_json`, `status_code`) |
| `audit_logs` | `INSERT` | `id, clinic_id, actor_user_id, action, resource_type, resource_id, meta, request_id, created_at` |
| `notification_outbox` | `INSERT` | `id, clinic_id, kind, recipient_email, subject, body, scheduled_at, status, dedupe_key` |

No `UPDATE`/`DELETE` on `appointments`, `patients`, `invoices`, `invoice_items`. No `SELECT` on `users`, `clinic_memberships`, `auth_*`. No `INSERT` on `notifications`.

### 14.6 Slug handling

- Slug is normalized with `lower(btrim(p_slug))`; comparison is exact (no `LIKE`, no wildcard).
- Only `clinics.status = 'active'` is visible. A suspended/closed clinic is indistinguishable from an unknown slug (`404`).
- The slug is never used as an identifier in a dynamic SQL string; it is a bind parameter.
- F10b and F21/F22 each resolve the slug independently; a caller cannot mix a profile from clinic A with a booking in clinic B because the resolved `clinic_id` is used for every join.
- If two active clinics share a slug, the unique constraint on `clinics.slug` must prevent it; if the live schema lacks that constraint, the migration fails and the finding is raised. `VERIFIED IN SOURCE`: the model declares `slug` unique; live constraint is `BLOCKED`.

---

## 15. Workers, outbox and notification semantics

### 15.1 Current worker and its RLS problem

`VERIFIED IN SOURCE`: `backend/app/worker.py` uses `SessionLocal` (the runtime DSN) and calls `process_outbox` with **no** ledger/GUC context. `notification_outbox` has a clinic-isolation policy requiring a non-null matching clinic id. Therefore:

- clinic-scoped rows are invisible to the worker without a context;
- auth rows with `clinic_id NULL` are invisible under the same policy;
- if the worker is instead run with a privileged role, it becomes a high-value credential with cross-tenant visibility.

This is a real design gap, not a documentation issue. It is recorded as `AF-15` and `NEEDS OWNER DECISION` (`OD-17`). The 0.9D design does not pretend the worker works.

### 15.2 Proposed worker boundary

The worker must not use the runtime DSN and must not hold table grants. The design proposes a function-only worker surface:

| Function | Signature | Purpose |
|---|---|---|
| `app.worker_claim_outbox` | `(p_limit integer) RETURNS TABLE(id uuid, clinic_id uuid, recipient_email text, subject text, body text, kind text)` | Atomically claims pending rows with `FOR UPDATE SKIP LOCKED`, sets `status='sending'`, returns the batch |
| `app.worker_complete_outbox` | `(p_id uuid, p_status text, p_error text) RETURNS void` | Sets `sent`/`failed`, increments attempts, never stores a secret in `p_error` |
| `app.worker_requeue_stale` | `(p_age interval) RETURNS integer` | Returns `sending` rows older than the age to `pending` |

All three are owned by the definer, have no `PUBLIC` execute, and are granted only to a proposed `clinicflow_worker` login. That role has zero table grants and no auth function grants. The worker cannot read `auth_tokens`, `auth_sessions`, `users` or tenant clinical tables. `OD-17` must approve the role/DSN and the retry policy. Until then, the worker remains `BLOCKED` and auth email is synchronous (§13.7).

### 15.3 Outbox content rules

| Rule | Reason |
|---|---|
| No raw reset/verification token | Bearer secret at rest; AF-14 |
| No password, hash, `sid`, `ctx`, nonce | O7 |
| `recipient_email` required for email rows | Schema `NOT NULL`; skip the row when no email |
| `clinic_id` null only for non-tenant system mail | RLS isolation; worker functions bypass RLS but must filter explicitly |
| `dedupe_key` unique; never contains a raw token | Idempotent sends; B3 partial |
| `body` may contain patient name/appointment reference | Minimum necessary; no clinical notes |
| Attempts capped; failures dead-lettered with a static reason | Avoid infinite retry and log leakage |

### 15.4 Notification semantics to decide (`OD-7`)

1. Are auth emails synchronous (recommended) or persisted encrypted?
2. Are appointment confirmations sent only when an email was supplied, or should SMS be added?
3. Should staff receive an in-app notification for public bookings? If yes, F22 needs a **system user** or a nullable `notifications.user_id`; both are schema changes and are not in this design. The default is no staff notification at booking; staff see the appointment in the schedule.
4. Are outbox sends at-least-once (duplicate possible) or exactly-once (needs a provider idempotency key)? The design assumes at-least-once with `dedupe_key`.

These are product/operations decisions. The security invariants (no raw secret, no runtime table grant, no cross-tenant read) do not depend on the choice.

### 15.5 Reminder and cleanup jobs

- Reminder scheduling reads appointments and enqueues non-secret outbox rows. It must run under the worker function surface, not runtime.
- Idempotency cleanup deletes rows with `expires_at < now() - interval '1 day'` through a definer function; it is not security-critical but bounds table growth.
- Ledger/context sweep is §8.5.
- Every job takes a cluster-wide advisory lock (current worker pattern) so replicas do not duplicate work; the lock key must be documented and not reused for booking/patient locks.

### 15.6 Worker acceptance checks

| # | Check | Status |
|---|---|---|
| W-01 | Worker does not use the runtime DSN | `PROPOSED` |
| W-02 | Worker has zero table grants | `VERIFIED IN DESIGN` |
| W-03 | Claim uses `FOR UPDATE SKIP LOCKED` | `VERIFIED IN DESIGN` |
| W-04 | No raw auth token in outbox | `VERIFIED IN DESIGN`; implementation `BLOCKED` |
| W-05 | Retry/dead-letter policy approved | `NEEDS OWNER DECISION` |
| W-06 | Worker cannot see tenant clinical tables | `VERIFIED IN DESIGN` |

---

## 16. Deployment, secrets, readiness and observability

### 16.1 Deployment inputs (all `PROPOSED`, none present)

| Variable | Purpose | Fail-closed rule |
|---|---|---|
| `DATABASE_URL` | Runtime DSN, role `clinicflow_rls_runtime` | Missing/invalid → app start fails; must never be the owner |
| `DATABASE_AUTH_URL` | Auth DSN, role `clinicflow_auth` | Empty → login/refresh/reset/verify `503`; never falls back to runtime |
| `DATABASE_PLATFORM_URL` | Platform DSN, role `clinicflow_platform` | Empty → platform routes `503`; never falls back |
| `DATABASE_PUBLIC_URL` | Public DSN, role `clinicflow_public` | Empty → public routes `503`; never falls back |
| `DATABASE_MIGRATION_URL` | Migration/admin DSN, owner role | **Must not default to `DATABASE_URL`** in production; the current default (E-28) is a defect |
| `SECRET_KEY` | JWT signing | Already enforced in production by `validate_startup_secret` |
| `CONTEXT_COOKIE_SECRET` (or equivalent) | Optional signing/encryption of `cf_ctx` if the owner requires it | If used, a separate secret from `SECRET_KEY` |
| `REQUIRE_CONTEXT_PROOF` | Enables strict `ver=2`/ledger requirement | Must be `true` at O8; absence is a configuration failure in production |

**Finding AF-16.** `database_migration_url` falls back to `database_url` (E-28). In a single-role legacy deployment this keeps working, but it also means a misconfigured production deployment can run Alembic as the runtime role, or run the API as the owner. The Phase 1 readiness gate must assert the two DSNs differ and that the runtime role is not the table owner.

**Finding AF-17.** The Dockerfile runs `alembic upgrade head` at **container start** (E-28). Two replicas starting together can race the migration; and the API container then holds the migration DSN. The design proposes separating the migration into a one-shot job (or a deploy-time step), with the API container never receiving `DATABASE_MIGRATION_URL`. This is a deployment change, `NEEDS OWNER DECISION` (`OD-9`).

### 16.2 Secrets and rotation

| Secret | Holder | Rotation | Blast radius if leaked |
|---|---|---|---|
| Runtime DSN | API, worker (proposed worker DSN instead) | 90 days or on incident | Tenant data within RLS; **no** auth sessions/tokens, no auth functions |
| Auth DSN | API auth path only | 90 days or on incident | Can mint/rotate/revoke sessions and tokens through reviewed functions |
| Platform DSN | API platform routes | 90 days | F12–F15 platform operations |
| Public DSN | API public routes | 90 days | Public projections and F19/F21/F22 only |
| Migration DSN | deploy job only | per deploy | Full DDL; must never be in the API container |
| `SECRET_KEY` | API | on incident; rotation invalidates access tokens | Forged access tokens (still bounded by `ver=2` + `sid` + `ctx` + ledger) |

Rotation procedure (proposed): create new credential, deploy with both (blue/green), drain old connections, revoke old, verify no `pg_stat_activity` remains on the old role. No secret is ever written to a migration, a repository file, a log or an error body. `OD-9` covers production custody and the rotation runbook.

### 16.3 Pooling

The deployment pooling mode is unknown and cannot be asserted from the repository (`OD-8`). The design contract is §8.6: session or transaction pooling only; statement pooling prohibited; one backend per request transaction. `/ready` reports the mode only if the operator supplies it; it never guesses. Pool sizing per §12.8.

### 16.4 Readiness (`/ready`) — required extension

Current `/ready` probes only the runtime engine and `alembic_version` (E-24). That is insufficient: a deployment can be "ready" while auth, platform or public is misconfigured, or while the ledger is unusable.

Proposed `/ready` checks:

| Check | Pass condition | Failure |
|---|---|---|
| Runtime | `SELECT 1` | `503` |
| Schema | `alembic_version` non-empty and equals the expected revision | `503` |
| Auth | `SELECT 1` on the auth engine; `has_function_privilege` for the auth role on F1/F9 (catalog query, no secret) | `503` |
| Platform | `SELECT 1` on the platform engine | `503` |
| Public | `SELECT 1` on the public engine | `503` |
| Ledger | On each ledger-backed engine: begin a context in a rolled-back transaction and read back the row; then confirm the getter returns `NULL` after rollback | `503` |
| Pooling mode | If operator-declared, must be `session`/`transaction` | `503` on `statement` |

The readiness body continues to expose only static status strings: no revision id, DSN, SQL or exception text. Failures are logged with exception type only. `/health` remains a liveness probe.

### 16.5 Error leakage controls

| Control | Current | Required |
|---|---|---|
| `hide_parameters=True` on all engines | absent (E-23) | present before Slice 4 acceptance |
| Unknown exception → generic `500` + correlation id | partially (AppError handler only) | extend to all database exceptions; no `str(exc)` |
| SQLSTATE mapping | absent | explicit map (`22023`, `42501`, `CF001`–`CF004`, `23P01`, `23505`) |
| Log capture test | absent | asserts no token/proof/hash/nonce/password/phone/email |
| PostgreSQL statement logging | unknown | operator must not log bind values for app roles |

`AF-09` covers this; the controls remain `PROPOSED` and `NOT RUN`.

### 16.6 Audit and metrics

- `audit_logs` is the security record for both business and auth events (§12.10, §13.10).
- Metrics: auth failures by code, `5xx` rate, readiness state, ledger sweep lag, idempotency conflicts, outbox backlog, booking conflicts. No PII or identifiers as labels.
- Alert thresholds (proposed): auth failure spike, `/ready` non-ready > 60 s, outbox backlog > 1000 or oldest > 15 min, ledger sweep lag > 1 h, any `42501` on a public/auth function from an unexpected role.
- Traces/APM must not capture bodies, cookies or `Authorization` headers (`O7`).

### 16.7 Deployment/secrets acceptance checks

| # | Check | Status |
|---|---|---|
| DP-01 | Four distinct DSNs, no fallback, validated at startup | `PROPOSED` |
| DP-02 | Migration DSN absent from API runtime | `PROPOSED`; `OD-9` |
| DP-03 | `alembic upgrade` not run by every API replica | `PROPOSED`; `OD-9` |
| DP-04 | Pooling mode declared and enforced | `BLOCKED`; `OD-8` |
| DP-05 | `/ready` covers all engines and the ledger | `PROPOSED` |
| DP-06 | `hide_parameters=True` and sanitized logging | `PROPOSED`; `NOT RUN` |
| DP-07 | Secret rotation runbook and custody approved | `NEEDS OWNER DECISION`; `OD-9` |
| DP-08 | No secret in repository, migration, log or error body | `VERIFIED IN SOURCE` for repository files reviewed; runtime `NOT RUN` |

---

## 17. Negative-test programme (20 required attack paths)

Every row is `NOT RUN`. "Expected" is the design requirement, not an observed result. `SQLSTATE` is what the database must raise; `HTTP` is what the API must return after mapping. Evidence must be captured as redacted command output, test id and result file. The twenty rows below are the mission-mandated minimum; supplementary catalog assertions are listed after the table.

Common principals: `RT` = `clinicflow_rls_runtime`/`clinicflow_app`; `AUTH` = `clinicflow_auth`; `PUB` = `clinicflow_public`; `PLAT` = `clinicflow_platform`; `OWNER` = migration/owner; `ANON` = unauthenticated HTTP client.

| ID | Threat addressed | Principal | Required DB state | Operation | Expected result | SQLSTATE / HTTP | Evidence required |
|---|---|---|---|---|---|---|---|
| NT-01 | Runtime executes an auth session function directly | RT | A live session with a known token hash; runtime DSN | `SELECT app.auth_rotate_session(...)`; `SELECT app.auth_record_login(...)`; `SELECT app.auth_revoke_session(...)`; `SELECT app.auth_create_session(...)` | All four denied; no session/context row created or changed | `42501` | One transcript per function; session and context row counts unchanged |
| NT-02 | Runtime reads protected session data | RT | Existing `auth_sessions` rows | `SELECT * FROM public.auth_sessions`; `SELECT count(*) FROM public.auth_sessions` | Denied (no table privilege, not merely zero rows) | `42501` | Statements fail; `has_table_privilege` output false for SELECT/INSERT/UPDATE/DELETE |
| NT-03 | Runtime extracts a refresh verifier and rotates a victim session | RT | Known victim session; attacker knows only the hash read attempt | `SELECT token_hash FROM auth_sessions`; if that fails, attempt `SELECT app.auth_rotate_session(...)` | Hash extraction denied; rotation denied; no new session | `42501` | Transcript + catalog ACL + unchanged `count(*)` |
| NT-04 | Forged identity GUC establishes tenant identity | RT | Valid tenant rows; **no** ledger row | `SET app.current_user_id='<victim>'; SET app.current_clinic_id='<clinic>'; SELECT ... FROM patients` | Getter returns `NULL`; zero rows; no victim data | no error; empty set | Getter output `NULL`; query returns 0 rows |
| NT-05 | Missing proof is accepted | ANON/RT | Valid session, but request omits `cf_ctx` or calls an endpoint without `begin_request_context` | Call an authenticated/staff endpoint with a valid bearer token only | `401` before any tenant query; no ledger row | `401` | Request/response pair; `request_context` row count 0 |
| NT-06 | Invalid/forged proof is accepted | ANON | Valid session; attacker supplies a random `cf_ctx` | Call with `sid` + random 43-char proof | Rejected; no ledger row; no tenant data | `42501` internally / `401` | Response; context row count 0 |
| NT-07 | Expired proof is accepted | ANON | Session and context row expired (`expires_at < now()`) | Present the previously valid `(sid, ctx)` | Rejected; ledger not created | `42501` / `401` | Row timestamps; response; getter `NULL` |
| NT-08 | Revoked session is accepted | ANON | Session revoked by F8/F16/F18 | Replay the old access token + `(sid, ctx)` | Rejected; no tenant data | `42501` / `401` | Revocation transcript + replay result |
| NT-09 | Session/proof mismatch is accepted | ANON | Two live sessions A and B | Present A's `sid` with B's context proof | Rejected; no ledger row; no data | `42501` / `401` | Two-session fixture output |
| NT-10 | Proof replay across sessions or after rotation | ANON | Session rotated; old context row deleted | Replay old `(old_sid, old_ctx)`; also old `ctx` with new `sid` | Both rejected; old row absent | `42501` / `401` | Rotation transcript; context-row existence check |
| NT-11 | Public principal reads clinic-wide patients | PUB | Active clinic with multiple patients | `SELECT * FROM public.patients`; attempt via any public function that returns patient data | Denied by privilege; no patient rows; F22 returns only the confirmation | `42501` / no data | Direct psql as `clinicflow_public`; function outputs |
| NT-12 | Public principal reads clinic-wide appointments | PUB | Active clinic with other appointments | `SELECT * FROM public.appointments`; attempt occupancy enumeration through F21 | Denied by privilege; F21 returns bookable slots only, never other patients' data | `42501` / no data | Direct psql + F21 output inspection |
| NT-13 | Public booking bypasses schedule validation | PUB | Doctor with schedule, exception, notice window and existing booking | F22 at a time outside schedule, inside an exception, inside `min_notice`, or inside a buffer | Rejected; no patient/appointment/invoice/idempotency row | `CF002` / `409` | Four sub-cases; row counts 0 |
| NT-14 | Concurrent idempotency requests create two bookings | PUB | Two connections, same key and payload, neither committed | Both call F22 concurrently | Exactly one appointment, one invoice, one history, one idempotency row; both responses identical | `201` / `201` | Two real transactions; row counts; response hashes |
| NT-15 | Concurrent appointment conflicts are accepted | PUB | Free slot; two connections with **different** keys | Both call F22 at the same start | Exactly one appointment; loser rolled back entirely | `23P01` → `CF002` / `409` | Exclusion-constraint error; no orphan patient/invoice |
| NT-16 | Outbox failure corrupts the booking | PUB | Valid request; outbox insert forced to fail | F22 with an induced outbox error | Booking, invoice, items, history and idempotency commit exactly once; failure is recorded, not propagated as a partial booking | no SQLSTATE (swallowed) / `201` | Row counts; outbox failure metric/log; no retry duplication |
| NT-17 | Pooled connection reuse leaks identity | RT | Backend with a committed ledger row from request A | Request B reuses the backend without a fresh setter or with A's nonce | Getter `NULL`; B sees no tenant data | no error; empty set | `pg_backend_pid()`/`backend_start` captured; two sequential requests on one pool |
| NT-18 | Auth/database outage degrades open or falls back | ANON | Auth engine unavailable; runtime engine healthy | Login, refresh and readiness during auth outage | `503`; no session; **no** runtime fallback; `/ready` non-ready | `503` | Failure injection transcript; logs contain no DSN/secret |
| NT-19 | Reset/verification flow is exploitable | RT/AUTH/ANON | Valid, expired and used tokens; target user | Runtime mint attempt; F16 replay; F17 reuse; expired token; inspect outbox/logs for the raw token | Runtime mint denied; one-time consume; expired/used rejected; raw token never in outbox/logs | `42501`; `ok`/`used`/`expired`; `422` | Four sub-cases; outbox body and log capture |
| NT-20 | Platform requests do not establish trusted context | PLAT | Platform admin fixture; platform DSN | Call F12–F15 with and without `begin_request_context`; then from RT | With context: authorized and correct; without context: fail closed; from RT: denied | success vs `42501` / appropriate `4xx` | Three calls; ledger row present only for the valid path |

**Supplementary catalog assertions (not part of the twenty, but required in the same suite):**

| ID | Assertion |
|---|---|
| NT-C01 | `clinicflow_app`/`clinicflow_rls_runtime` have no privilege on `auth_sessions` or `auth_tokens` (`has_table_privilege` false for all seven privilege types). |
| NT-C02 | `PUBLIC` has no `EXECUTE` on any function in schema `app`; every definer function is `prosecdef`, owned by `clinicflow_definer`, and pinned. |
| NT-C03 | No role is a member of `clinicflow_definer`; `SET ROLE clinicflow_definer` fails. |
| NT-C04 | `clinicflow_public` has zero table/sequence grants and is not a member of app/auth/platform/definer. |
| NT-C05 | Every `public_context_denied` policy is `RESTRICTIVE` and targets both `clinicflow_app` and `clinicflow_public`. |
| NT-C06 | No login role holds `BYPASSRLS`; the runtime role is not the table owner. |

**Programme rules:**

- NT-14, NT-15 and NT-17 require real concurrent/sequential connections, not simulated state.
- Catalog assertions (NT-C01–C06) fail the build on a grant regression, not only at runtime.
- Every test must run against the disposable database under OD-5 authorization. Until then all are `NOT RUN`.
- A test that cannot run is reported as `BLOCKED`, never as "passed by inspection".
- No test is added to the repository by this document; these are specifications only.

---

## 18. Consolidated findings (0.9C defects and additional review)

`Resolved in design` means the document removes the contradiction or supplies the missing contract. It does not mean implemented, tested or database-verified.

| ID | Finding | Severity | Treatment in 0.9D | Status |
|---|---|---|---|---|
| D-01 | O2 privilege boundary not applied (F2/F7/F8, runtime `SELECT auth_sessions`) | Critical | §4 restores O2 in full; extends to `auth_tokens` via F16/F17/F18/F24 | Resolved in design |
| D-02 | O3 v2 contracts absent | Critical | §5 defines F9 7-arg, F7 6-arg, F8, context store, token claims, sequencing | Resolved in design |
| D-03 | `D-Q5` response altered | High | §6.1 restores the verbatim contract | Resolved in design |
| D-04 | Definer grants incomplete | High | §4.4, §14.5 enumerate least-privilege column grants; §11.5 post-checks | Resolved in design |
| D-05 | F22 write algebra missing/incoherent | High | §7 defines the full algorithm; §7.4 resolves branch derivation | Resolved in design (branch ambiguity → `OD-11`) |
| D-06 | Idempotency race not serialized | High | §7.6 advisory lock + `ON CONFLICT DO NOTHING` + retry | Resolved in design |
| D-07 | Slice 1 breaks tenant traffic | High | §10 keeps `current_*` GUC bodies; getter flip is S3 | Resolved in design |
| D-08 | Restrictive policy omits `clinicflow_public` | Medium | §14.3 targets both roles; role has zero grants | Resolved in design |
| D-09 | O5 TTL 5 min, nonce absent | Medium | §8 restores 15 min and binds nonce to every setter/getter | Resolved in design |
| D-10 | Public booking notification semantics wrong | Medium | §7.5, §15: outbox only, no `notifications`, no queue | Resolved in design |
| D-11 | `/ready` incomplete | Medium | §16.4 covers all engines and the ledger | Resolved in design |
| D-12 | `hide_parameters`/log leakage unaddressed | Medium | §12.9, §16.5 | Resolved in design; `NOT RUN` |
| D-13 | O8 cutover not `REVOKE ALL` | Medium | §9 revokes every legacy session and never restores privileges | Resolved in design |
| D-14 | 0.9B misstatements | Medium | §3, §6.1, §7.5, §12.9 corrected | Resolved in design |
| D-15 | Negative tests omit runtime principal / concurrency | Medium | §17 adds NT-01/NT-02/NT-10/NT-12/NT-17/NT-18 | Resolved in design; `NOT RUN` |
| D-16 | Slice ordering / self-cancelling DDL | Low | §10.2, §11.2, §14.1 | Resolved in design |
| D-17 | Type/reachability inaccuracies | Low | §14.4, §14.5 | Resolved in design |
| AF-01 | `search_path` includes writable `public` | High | New functions use `pg_catalog` only + fully qualified names; post-check schema `CREATE` | Resolved in design |
| AF-02 | `PUBLIC` has default `EXECUTE` | High | §12.2 revoke-then-grant + catalog assertion | Resolved in design |
| AF-03 | Role membership / `SET ROLE` escalation | High | §12.3 assertions; no membership in definer/auth/public | Resolved in design |
| AF-04 | No `FORCE RLS`; owner bypass | High | §12.4 role-separation invariant; `FORCE RLS` deferred to G2 | Deferred; `NEEDS OWNER DECISION` if required |
| AF-05 | Restrictive vs permissive policy composition | Medium | §14.3 explains OR/AND semantics and `NULL` case | Resolved in design |
| AF-06 | Auth/runtime/platform mixing on one session | High | §12.6 four principals, four DSNs, no fallback | Resolved in design |
| AF-07 | Dynamic SQL in definer = escalation | High | §12.7 static SQL only, bind params, `%I` whitelist | Resolved in design |
| AF-08 | Statement pooling detaches the ledger | High | §8.6, §16.3 | Resolved in design; deployment `BLOCKED` (`OD-8`) |
| AF-09 | Error leakage | High | §12.9, §16.5 | Resolved in design; `NOT RUN` |
| AF-10 | Auth events not auditable | Medium | §12.10, §13.10 | Resolved in design |
| AF-11 | Raw context proof transport could leak via JS, CSRF or URL | High | §5.6: `HttpOnly`/`Secure`/`SameSite=Strict` cookie, path-scoped, never a claim, never logged; no proof in URL | Resolved in design |
| AF-12 | A stateless access token remains valid after logout/reset until expiry | High | §5.6/§5.8: token carries `sid`; every request validates the session and context, so revocation takes effect immediately | Resolved in design |
| AF-13 | Counter/reference collision under concurrency | Medium | §7.8: single upsert with row lock + unique constraints; retry once | Resolved in design |
| AF-14 | Raw reset/verification token stored in `notification_outbox.body` | **Critical** | §13.7: synchronous auth mail, no secret at rest; alternative encryption not recommended | Resolved in design; implementation `BLOCKED` (`OD-7`) |
| AF-15 | Worker uses runtime DSN with no context | High | §15.2 function-only worker surface (claim/complete/requeue) | Resolved in design; role/DSN `BLOCKED` (`OD-17`) |
| AF-16 | Migration DSN falls back to runtime DSN | High | §16.1, §16.4 startup assertion | Resolved in design; deployment `NEEDS OWNER DECISION` (`OD-9`) |
| AF-17 | Migrations run at API container start | Medium | §16.1 separate one-shot job | Resolved in design; `NEEDS OWNER DECISION` (`OD-9`) |
| AF-18 | `users` still runtime-insertable (registration) | High | §13.6 F25 (auth-only); patient create after user exists | Resolved in design; `NEEDS OWNER DECISION` (`OD-10`) |
| AF-19 | Public booking branch ambiguity | Medium | §7.4 fail closed `CF004`; optional `branch_id` | Resolved as fail-closed; `NEEDS OWNER DECISION` (`OD-11`) |
| AF-20 | Existing patient auto-attach by phone/email | Medium | §6.5 documented; audit on match | Open product decision (`OD-12`) |
| AF-21 | No login/forgot/register rate limiting | High | §6.5, §13.8 proposed defaults | `NEEDS OWNER DECISION` (`OD-6`) |
| AF-22 | Legacy reset tokens remain valid at cutover | Medium | §11.7 optional bulk invalidation | `NEEDS OWNER DECISION` (`OD-13`) |
| AF-23 | Verification not required before login/session | Medium | §13.9 three options | `NEEDS OWNER DECISION` (`OD-15`) |
| AF-24 | F7 does not require the old context proof | Medium | §5.8 records residual; optional hardening | `NEEDS OWNER DECISION` (`OD-14`) |
| AF-25 | `users` guard trust depends on `session_user` | Medium | §12.3 preserves the gate; F16/F17 replace direct DML | Resolved in design |
| AF-26 | Live catalog drift unverifiable | High | P-01–P-09, M-01–M-10 | `BLOCKED` (`OD-5`) |

**Critical residuals (must not be described as closed):**

1. **AF-14** — raw auth token in the outbox is a live account-takeover path until `OD-7` is implemented. The design forbids it; the code still does it. `VERIFIED IN SOURCE`.
2. **AF-15** — the worker currently cannot see clinic-scoped or auth outbox rows under RLS without a context; a privileged worker would be a cross-tenant credential. `VERIFIED IN SOURCE`.
3. **AF-18** — runtime can still insert `users` until F25 is ratified; that is an account-creation primitive. `VERIFIED IN SOURCE`.
4. **AF-26** — no live catalog/database evidence exists. Every database claim in this document is a design target.

---

## 19. Owner decisions, blockers, evidence gaps and residuals

### 19.1 Recorded decisions (preserved)

| Decision | Subject | 0.9D treatment |
|---|---|---|
| O1 | Context store table | Preserved; §5.2 implements its intent (`auth_session_context`) |
| O2 | Auth/runtime privilege boundary | Restored in full and extended to `auth_tokens` (extension needs `OD-10`) |
| O3 | v2 session/context contracts | Restored exactly; §5 |
| O4 | Public booking operation and functions | Restored; F19 takes `clinic_id`; §6–§7 |
| O5 | Per-backend ledger, 15-min TTL | Restored exactly; §8 |
| O6 | Strict token version `ver=2` | Preserved; §5.6, §9.3 |
| O7 | No secrets in logs/errors/traces | Preserved; §12.9, §16.5 |
| O8 | Maintenance-window cutover, revoke all legacy sessions | Restored; §9 |
| O9 | (as recorded) | Not reopened |
| O11 | (as recorded) | Not reopened |
| `D-Q2` | Separate auth DSN/secret, no fallback | Preserved; §4.7, §12.6, §16.1 |
| `D-Q5` | Public booking/availability field contract | Restored verbatim; §6.1 |
| O10 / O12 | — | Remain `PENDING` (G2-only); not used here |

No recorded decision is amended. Where a new mechanism goes beyond the recorded text, it is a new OD below.

### 19.2 Owner decisions required (new and outstanding)

`OD-10`–`OD-17` are new in 0.9D. `OD-5`–`OD-9` were already outstanding before 0.9D and remain so; they are restated here because every blocked item in §18–§19 depends on them.

| ID | Decision | Why it is needed | Recommended option | Consequence of rejection |
|---|---|---|---|---|
| `OD-5` | Authorize disposable-DB verification | No catalog/ACL/policy/function fact can be verified without it | Authorize read-only + migration round-trip on the disposable DB | All DB evidence stays `BLOCKED`; P/M/NT checks cannot pass |
| `OD-6` | Rate-limit thresholds and lockout | Abuse controls are product policy | Use §6.5/§13.8 proposed defaults; tune later | No numeric limit is approved; design keeps a documented default |
| `OD-7` | Auth-email delivery semantics | AF-14: raw token at rest | Synchronous auth mail; no secret in outbox | Outbox remains a secret store; critical residual stays open |
| `OD-8` | Deployment pooling mode | AF-08: statement pooling breaks the ledger | Session or transaction pooling only | Ledger safety cannot be asserted in production |
| `OD-9` | Production credentials, migration job, rotation | AF-16/AF-17 | Four DSNs, separate one-shot migration, documented rotation | Deployment readiness cannot be claimed |
| `OD-10` | Ratify F24/F16/F17/F18/F25 auth lifecycle surface | Extends O2 beyond its enumerated tables | Approve as one auth-only package | Runtime retains token/user DML; critical residuals stay open |
| `OD-11` | Public booking branch ambiguity | `D-Q5` has no `branch_id`; a slot can map to two branches | Add optional `branch_id` (documented as a `D-Q5` amendment) **or** constrain one branch per window | Ambiguous requests return `409 CF004`; some bookings impossible |
| `OD-12` | Auto-attach public booking to an existing patient by phone/email | Record-pollution and privacy trade-off | Require verification before attach; otherwise attach + audit | Current attach behaviour continues with audit only |
| `OD-13` | Invalidate legacy reset/verification tokens at cutover | Outstanding links stop working | Invalidate at O8; force re-request | Legacy links remain valid until expiry |
| `OD-14` | F7 requires the old context proof | Session-theft hardening beyond O3 wording | Require old proof (opt-in hardening) | Stolen refresh cookie alone can still rotate |
| `OD-15` | Registration verification/anti-enumeration | Product onboarding policy | Keep login-before-verification; require verification before email change | Current behaviour; `409 EMAIL_TAKEN` remains |
| `OD-16` | `FORCE RLS` adoption | AF-04 defence in depth | Defer to G2 with a separate design | Owner-bypass risk is mitigated only by role separation |
| `OD-17` | Worker role/DSN/retry policy | AF-15 | Dedicated `clinicflow_worker`, function-only surface | Worker remains unable to process clinic/auth outbox rows safely |

### 19.3 Database evidence gaps (`BLOCKED`)

All of the following require `OD-5`. None may be asserted from source.

| Evidence | Why it matters |
|---|---|
| `pg_roles` flags for all application roles | Confirms no `SUPERUSER`/`BYPASSRLS`/membership defect |
| `pg_class.relacl`/`relforcerowsecurity` for 26 tables | Confirms actual grants and the `FORCE RLS` state |
| `pg_policies` count and targets | Confirms 29 existing policies + restrictive additions |
| `pg_proc.prosecdef`/`proowner`/`proconfig`/`proacl` | Confirms definer ownership, `search_path`, no `PUBLIC` execute |
| `pg_auth_members` | Confirms no `SET ROLE` escalation |
| Table/column privileges for `clinicflow_definer` | Confirms D-04/AF-01 grants |
| `clinics.slug` uniqueness constraint | Confirms the public resolver is unambiguous |
| `appointments_no_double_booking` definition | Confirms the exclusion predicate matches the design |
| Actual migration head on the target | Confirms `d2e4f7a1b903` before applying R1 |

### 19.4 Tests not executed

| Suite | Status |
|---|---|
| NT-01–NT-20 | `NOT RUN` |
| Migration round-trip (upgrade/downgrade R1–R4) | `NOT RUN` |
| Golden slot-engine parity (`generate_slots` vs F21) | `NOT RUN` |
| Concurrent booking/idempotency | `NOT RUN` |
| Log-capture / no-secret test | `NOT RUN` |
| Readiness multi-engine probe | `NOT RUN` |
| Full existing backend suite after changes | `NOT RUN` |

No test result is claimed. No test file was added or modified.

### 19.5 Security residuals

| Residual | Severity | Until when |
|---|---|---|
| Raw auth token in `notification_outbox.body` | Critical | `OD-7` implemented |
| Worker cannot safely process outbox under RLS | High | `OD-17` implemented |
| Runtime can insert `users` (no F25) | High | `OD-10` ratified and implemented |
| No live catalog verification | High | `OD-5` |
| No rate limiting on auth/public flows | High | `OD-6` implemented |
| Statement pooling could detach the ledger | High | `OD-8` decided and enforced |
| `FORCE RLS` absent | Medium | `OD-16` |
| F7 accepts a refresh cookie without the old proof | Medium | `OD-14` |
| Auto-attach to existing patient | Medium | `OD-12` |
| Legacy reset tokens valid at cutover | Medium | `OD-13` |
| `hide_parameters`/log capture not implemented | Medium | Slice 4 acceptance |

### 19.6 Exact next authorized step

**Design review only:** submit this document for independent re-review against the 0.9C register. No implementation, migration, role/grant/policy/function change, credential or environment change, database access, test execution, deployment, commit or push is authorized by this document.

If the independent review accepts the design, the first implementation step would be `OD-5` authorization followed by Slice R1 as specified in §11.1 — **not** Phase 1 feature work.

---

## 20. Self-review and verdict

### 20.1 Traceability of D-01–D-17

| Defect | Where resolved | Explicit non-claim |
|---|---|---|
| D-01 | §4.1–§4.6, NT-01–NT-03 | Not implemented; catalog `BLOCKED` |
| D-02 | §5.2–§5.10 | Not implemented; no test run |
| D-03 | §6.1, §6.7 | Contract restored in text only |
| D-04 | §4.4, §14.5, §11.5 | Grants are proposals |
| D-05 | §7.2–§7.10 | Algorithm is a design, not code |
| D-06 | §7.6, NT-14 | Concurrency test `NOT RUN` |
| D-07 | §10.2–§10.6 | Sequencing is a plan |
| D-08 | §14.3, NT-11/NT-12 | Policy is `PROPOSED` |
| D-09 | §8.2–§8.8 | TTL/nonce are design values |
| D-10 | §7.5, §15.3 | No schema change made |
| D-11 | §16.4 | Readiness change not made |
| D-12 | §12.9, §16.5 | `hide_parameters` absent today |
| D-13 | §9.2–§9.5 | Cutover not executed |
| D-14 | §3, §6.1, §7.5, §12.9 | Text corrections only |
| D-15 | §17 | All rows `NOT RUN` |
| D-16 | §10.2, §11.2, §14.1 | Revision plan only |
| D-17 | §14.4, §14.5 | Types read from models |

### 20.2 Internal consistency checks

| Check | Result |
|---|---|
| Every D-01–D-17 has a named resolving section | Yes (§20.1) |
| Every new mechanism is labelled `PROPOSED` | Yes |
| No test marked passed | Yes; all `NOT RUN`/`BLOCKED` |
| No database fact asserted as observed | Yes; all `BLOCKED` |
| Recorded decisions unamended | Yes; extensions are new ODs |
| One global lock order | Yes (§5.7) |
| One idempotency algorithm | Yes (§7.6) |
| One branch-resolution rule | Yes (§7.4) |
| One readiness definition | Yes (§16.4) |
| One worker statement | Yes (§15.2, `OD-17`) |
| `D-Q5` fields exact | Yes (§6.1) |
| O5 TTL exactly 15 minutes | Yes (§8.2) |
| Slice 1 does not flip getters | Yes (§10.2) |
| No trusted getter falls back to a GUC | Yes (§10.7) |
| Exactly twenty required NT rows | Yes (§17) |
| Every required deliverable is present | Yes (§0.1) |

### 20.3 Known weaknesses of this document

1. **No live evidence.** Every database statement is a target. A reviewer must not treat P/M checks as results.
2. **F22 is large.** It performs patient resolution, slot generation, counters, invoice, audit and idempotency. It is justified by the zero-table-grant boundary, but it is a large definer surface and must be reviewed line by line.
3. **`app_private` naming.** The schema name is a convention, not a security control; the controls are grants and definer ownership.
4. **Two-session login.** Login uses auth then runtime sessions; the bootstrap-failure path is specified but not tested.
5. **Branch ambiguity.** `OD-11` is unresolved; the design fails closed, which may reject legitimate bookings.
6. **AF-14 remains open in code.** The design forbids the raw token in the outbox; the current implementation still writes it. This is the single most important residual.
7. **Deployment assumptions.** Pooling, DSNs and migration job are all unverified (`OD-8`, `OD-9`).

### 20.4 Verdict

All seven 0.9C findings (A–G) and all seventeen recorded defects (D-01–D-17) have a concrete, internally consistent design disposition. The additional review produced twenty-six findings (AF-01–AF-26), each with a design response; none required reopening a recorded owner decision, and each new mechanism is labelled `PROPOSED` and tied to an owner decision where approval is needed. The twenty required attack paths are specified with principal, state, operation, expected result and evidence. No mechanism is implemented, no database was contacted, and no test was executed.

The remaining blockers are **external to the design**:

- owner decisions `OD-5`–`OD-17`, each with a recommended option and a stated consequence of rejection;
- disposable-database evidence, which cannot exist until `OD-5`;
- deployment pooling/credential decisions (`OD-8`, `OD-9`).

They do not prevent an independent reviewer from evaluating the design; they prevent implementation and any claim of readiness. The three critical source residuals (AF-14, AF-15, AF-18) are documented as open, not closed.

**Final verdict:**

**`DESIGN REMEDIATION COMPLETE — READY FOR INDEPENDENT RE-REVIEW`**

---

## Appendix A — Architecture diagrams

All diagrams are design targets. They are `PROPOSED`; none describes current runtime behaviour.

### A.1 Principals, engines and schemas

```
                         +-------------------------------+
  browser / API client   |  FastAPI (one process)        |
  bearer + cf_ctx cookie |                               |
                         |  runtime engine  ---------+   |
                         |  auth engine     --------+|   |
                         |  platform engine -----+  ||   |
                         |  public engine   ---+ |  ||   |
                         +--------------------||--|||---+
                                              ||  |||
             +--------------------------------+|  |||
             |                                 |  |||
             v                                 v  vvv
   +-------------------+   +----------------------+   +----------------------+
   | clinicflow_public |   | clinicflow_auth      |   | clinicflow_platform  |
   | LOGIN, 0 tables   |   | LOGIN, 0 tables      |   | LOGIN, 0 tables      |
   | F10b/F19/F21/F22  |   | F1/F2/F7/F8/F9       |   | F12-F15              |
   | begin_public      |   | F16/F17/F18/F24/F25  |   |                      |
   +---------+---------+   +----------+-----------+   +----------+-----------+
             |                        |                          |
             |  EXECUTE only          |  EXECUTE only            |  EXECUTE only
             v                        v                          v
   +-----------------------------------------------------------------------+
   | clinicflow_definer  (NOLOGIN, NOINHERIT, BYPASSRLS, owns no table)    |
   | SECURITY DEFINER functions, search_path = pg_catalog, fully qualified |
   | column-scoped grants only                                             |
   +-----------------------------------------------------------------------+
             |                        |                          |
             v                        v                          v
   +-------------------+   +----------------------+   +----------------------+
   | tenant tables     |   | auth_sessions        |   | app_private          |
   | (RLS, 26 tables)  |   | auth_tokens          |   | request_context      |
   |                   |   | users                |   | auth_session_context |
   +-------------------+   +----------------------+   +----------------------+
             ^
             | runtime DSN
   +-------------------------------+
   | clinicflow_rls_runtime        |
   | LOGIN, tenant DML, no auth    |
   | no auth function EXECUTE      |
   +-------------------------------+
```

### A.2 Login (v2)

```
client            API                    auth engine           runtime engine
  |  POST /login    |                         |                      |
  |---------------->|  F1(email,pw)           |                      |
  |                 |------------------------>|                      |
  |                 |  user_id, pw_hash       |                      |
  |                 |<------------------------|                      |
  |                 |  context_raw = CSPRNG   |                      |
  |                 |  F9 v2(user,token,ctx,pw_hash,exp,ua,ip)        |
  |                 |------------------------>|                      |
  |                 |  (sid, echo)  COMMIT    |                      |
  |                 |<------------------------|                      |
  |                 |  echo == context_raw ?  |                      |
  |                 |  begin_request_context(sid, ctx, nonce)         |
  |                 |----------------------------------------------->|
  |                 |  ledger row (user)      |                      |
  |                 |<-----------------------------------------------|
  |                 |  sign ver=2 {sub,sid,ctx}                      |
  |                 |  set access, refresh, cf_ctx                   |
  |  200 + cookies  |                         |                      |
  |<----------------|                         |                      |
```

Failure after F9 commit: F8 revokes the new session; cookies are cleared; `503`. There is no runtime fallback.

### A.3 Authenticated request

```
request -> JWT verify (ver=2, sid, ctx) -> load user
        -> runtime Session
        -> begin_request_context(sid, cf_ctx, nonce)   [definer]
        -> RLS policies -> current_* -> request_context
        -> tenant query (same connection/transaction)
        -> end_request_context() in finally
```

Any failure: getter returns `NULL`, RLS returns zero rows, and the route returns `401` — never a GUC fallback.

### A.4 Public booking (F22)

```
slug -> F10b profile -> F19(clinic_id, nonce) -> ledger(public)
     -> F22(slug, doctor, service, start_at, patient fields, key)
          -> resolve active clinic + doctor/service/link
          -> advisory lock (clinic,key)
          -> idempotency read / replay
          -> patient match/create (patient advisory lock)
          -> slot engine -> exactly one branch
          -> counter APT -> appointment -> history
          -> counter INV -> invoice -> items
          -> audit -> outbox (optional, non-secret)
          -> idempotency insert (ON CONFLICT)
          -> confirmation (D-Q5 fields only)
```

### A.5 O8 cutover timeline

```
T0      maintenance on; workers stopped; API scaled to zero
T0+5    backup + PITR marker
T0+10   migrations R1/R2 applied; P/M checks pass
T0+20   all legacy sessions revoked; count(active)=0
T0+25   new image deployed to all instances (no rolling)
T0+30   /ready passes all engines + ledger; smoke suite
T0+40   workers/outbox restarted (only after smoke)
T0+60   watch closes; evidence recorded
        hard stop: if not healthy by T0+60, remain in maintenance
        rollback never restores ver=1 or runtime auth grants
```

---

## Appendix B — Updated threat model

| ID | Threat | Affected asset | Control | Test |
|---|---|---|---|---|
| T-01 | Stolen runtime credential rotates a victim session | Session integrity | O2: auth-only F7, zero runtime auth table privileges | NT-01, NT-03 |
| T-02 | Runtime reads refresh verifier and replays it | Session confidentiality | O2: no `SELECT auth_sessions` | NT-02 |
| T-03 | Runtime mints a reset token for a known user | Account takeover | O2 extension: F24 auth-only, no runtime `auth_tokens` DML (`OD-10`) | NT-19 |
| T-04 | Forged `app.current_user_id` GUC | Tenant isolation | Ledger-only getters; nonce; no GUC read | NT-04 |
| T-05 | Missing/invalid/expired proof | Authentication | `begin_request_context` validation; fail closed | NT-05–NT-07 |
| T-06 | Revoked or deactivated session continues | Revocation | Session join on every getter; F8/F16/F18 | NT-08 |
| T-07 | Session/proof cross-pairing or replay | Session binding | Unique context hash per session; delete on rotation | NT-09, NT-10 |
| T-08 | Public principal reads clinic-wide data | Patient privacy | Zero table grants; restrictive policy; function projections | NT-11, NT-12 |
| T-09 | Public booking bypasses schedule/notice/exceptions | Booking integrity | F22 slot engine + buffer + exclusion constraint | NT-13 |
| T-10 | Concurrent same-key requests double-book | Booking integrity | Advisory lock + `ON CONFLICT` + retry | NT-14 |
| T-11 | Concurrent different-key requests double-book | Booking integrity | `appointments_no_double_booking` exclusion | NT-15 |
| T-12 | Outbox failure leaves a partial booking | Data integrity | Outbox in subtransaction; audit mandatory; row counts | NT-16 |
| T-13 | Pooled backend leaks previous identity | Tenant isolation | PID + `backend_start` + nonce + 15-min TTL | NT-17 |
| T-14 | Auth outage falls back to runtime | Boundary | Fail-closed `503`; no fallback DSN | NT-18 |
| T-15 | Reset/verification replay or secret persistence | Account takeover | F16/F17 one-time consume; synchronous mail; no secret at rest (`OD-7`) | NT-19 |
| T-16 | Platform request has no trusted context | Platform authorization | `begin_request_context` before F12–F15 | NT-20 |
| T-17 | Definer search-path hijack | Privilege escalation | `search_path=pg_catalog`; fully qualified names; no `CREATE` on `public` | NT-C02 |
| T-18 | `PUBLIC` execute on a definer function | Privilege escalation | Revoke-then-grant; catalog assertion | NT-C02 |
| T-19 | `SET ROLE` to definer/auth/public | Privilege escalation | No membership; `NOINHERIT`; assertion | NT-C03 |
| T-20 | Error/log leakage of SQL, DSN, token or PII | Confidentiality | Static error codes; `hide_parameters`; log capture | NT-19 + log test |
| T-21 | Owner connection bypasses RLS | Tenant isolation | Role separation; readiness asserts non-owner runtime; `FORCE RLS` deferred (`OD-16`) | deployment check |
| T-22 | Statement pooling detaches the ledger | Tenant isolation | Session/transaction pooling only (`OD-8`) | NT-17 + readiness |
| T-23 | Migration DSN used by API | Privilege escalation | Separate one-shot job; no fallback (`OD-9`) | deployment check |
| T-24 | Unverified registration creates an attacker account | Account integrity | F25 (`OD-10`); verification policy (`OD-15`) | NT-19 |

---

## Appendix C — Consolidated function ownership and privilege matrix

`D` = `SECURITY DEFINER`; owner `clinicflow_definer`; `PUB` = `REVOKE ALL FROM PUBLIC`; `sp` = pinned `search_path`. Types are the actual SQL types. "Target" is `PROPOSED`.

| ID | Signature | SEC | sp | Current `EXECUTE` | Target `EXECUTE` | Writes |
|---|---|---|---|---|---|---|
| F1 | `app.auth_credential_for_login(text)` | D | `pg_catalog, public` | `clinicflow_auth` | `clinicflow_auth` | none |
| F2 | `app.auth_record_login(uuid)` | D | `pg_catalog, public` | `clinicflow_app` | **`clinicflow_auth` only** | `users.last_login_at` |
| F7 | `app.auth_rotate_session(text,text,text,timestamptz,text,text)` | D | `pg_catalog` | `clinicflow_app` | **`clinicflow_auth` only** | sessions, context |
| F8 | `app.auth_revoke_session(text)` | D | `pg_catalog` | `clinicflow_app` | **`clinicflow_auth` only** | sessions, context |
| F9 | `app.auth_create_session(uuid,text,text,text,timestamptz,text,text)` | D | `pg_catalog` | `clinicflow_auth` (5-arg) | `clinicflow_auth` (7-arg) | sessions, context |
| F10 | `app.public_active_clinic_by_slug(text)` | D | `pg_catalog, public` | `clinicflow_app` | app, public | none |
| F10b | `app.public_clinic_profile(text)` | D | `pg_catalog` | — (new) | public | none |
| F11 | `app.is_platform_admin(uuid)` | D | `pg_catalog, public` | `clinicflow_platform` | platform | none |
| F12–F15 | `app.platform_*` | D | `pg_catalog, public` | `clinicflow_platform` | platform | per function |
| F16 | `app.auth_consume_password_reset(text,text)` | D | `pg_catalog` | — (new) | auth | users, tokens, sessions, context, audit |
| F17 | `app.auth_consume_email_verification(text)` | D | `pg_catalog` | — (new) | auth | users, tokens, audit |
| F18 | `app.auth_revoke_all_sessions(uuid)` | D | `pg_catalog` | — (new) | auth | sessions, context, audit |
| F19 | `app.begin_public_context(uuid,text)` | D | `pg_catalog` | — (new) | public | request_context |
| F20 | `app.current_context_kind()` | D | `pg_catalog` | — (new) | app, public | none |
| F21 | `app.public_availability(text,uuid,uuid,date,date)` | D | `pg_catalog` | — (new) | public | none |
| F22 | `app.public_create_booking(text,uuid,uuid,timestamptz,text,text,text,text,text)` | D | `pg_catalog` | — (new) | public | booking set |
| F24 | `app.auth_issue_token(text,text,text,timestamptz)` | D | `pg_catalog` | — (new) | auth | tokens, audit |
| F25 | `app.auth_register_user(text,text,text,text)` | D | `pg_catalog` | — (new) | auth (`OD-10`) | users, audit |
| S1 | `app.begin_request_context(uuid,text,text)` | D | `pg_catalog` | — (new) | app | request_context |
| S2 | `app.begin_clinic_context(uuid,text,uuid,text)` | D | `pg_catalog` | — (new) | app | request_context |
| S3 | `app.end_request_context()` | D | `pg_catalog` | — (new) | app, public | request_context |
| S4 | `app.sweep_request_context(interval)` | D | `pg_catalog` | — (new) | **none** (definer/admin only) | request_context |
| G1 | `app.current_user_id()` | D | `pg_catalog` | existing | app, public | none |
| G2 | `app.current_clinic_id()` | D | `pg_catalog` | existing | app, public | none |
| G3 | `app.trusted_user_id()` | D | `pg_catalog` | — (new) | app | none |
| G4 | `app.trusted_clinic_id()` | D | `pg_catalog` | — (new) | app | none |
| G5 | `app.trusted_context_kind()` | D | `pg_catalog` | — (new) | app | none |

Every row is `PUB`. The current F7/F8 signature shown is the 5-argument form; R2 drops it and creates the 6-argument form. The current F9 is 5-argument; R2 drops it and creates the 7-argument form.

**Current-state caveat:** the "Current" column is `VERIFIED IN SOURCE` for the function bodies/grants cited in §2; actual live ACLs are `BLOCKED` (`OD-5`).

---

## Appendix D — Dependency-ordered Phase 1 implementation roadmap

No task below is authorized. Each is `PROPOSED` or `BLOCKED` as stated. The order is mandatory; no task may start while an earlier task has an open contradiction.

| Task | Description | Depends on | Acceptance criteria | Status |
|---|---|---|---|---|
| T0 | Owner decisions `OD-5`–`OD-17` | — | Each decision recorded with chosen option; no silent default | `NEEDS OWNER DECISION` |
| T1 | Authorize and baseline disposable DB | T0 (`OD-5`) | Read-only catalog capture: roles, ACLs, policies, function owners, head revision | `BLOCKED` |
| T2 | R1 context store (Slice 1) | T1 | Migration round-trip; setters/getters/ACLs; P-/M-checks; existing suite unchanged; no getter flip | `PROPOSED` |
| T3 | App image A dual-write | T2 | Every authenticated path writes a ledger row and keeps GUC; zero-row regression test passes; S2 soak | `PROPOSED` |
| T4 | R2 auth v2 + privilege cut | T3 + `OD-10` | F7/F9 v2, F8, F16–F18, F24/F25; runtime auth privileges zero; P-checks; NT-01–NT-10 | `PROPOSED` |
| T5 | R3 public boundary | T4 + `OD-11`/`OD-12` | `clinicflow_public`; F10b/F19/F21/F22; zero table grants; NT-11–NT-16 | `PROPOSED` |
| T6 | R4 getter flip (S3) | T3 healthy, T4 | `current_*` read ledger; GUC ignored; tenant queries still return data; no GUC fallback | `PROPOSED` |
| T7 | App image B (S4) | T6 | GUC writes removed; public confirmation response; full suite | `PROPOSED` |
| T8 | O8 cutover rehearsal | T7 + `OD-8`/`OD-9`/`OD-13` | Rehearsal on disposable DB; rollback never restores proof-less acceptance | `NOT RUN` |
| T9 | O8 production cutover | T8 | §9.3 executed; evidence captured; 60-min watch | `BLOCKED` (deployment authorization) |
| T10 | Worker boundary | T0 (`OD-17`) + T4 | `clinicflow_worker`; claim/complete/requeue; no table grants; outbox test | `PROPOSED` |
| T11 | Notification semantics | T0 (`OD-7`) | No raw token at rest; log-capture test; provider failure policy | `PROPOSED` |
| T12 | Rate limits and verification policy | T0 (`OD-6`, `OD-15`) | Thresholds configured; `429` tests; onboarding decision implemented | `PROPOSED` |
| T13 | Hardening and G2 | T9 + `OD-14`/`OD-16` | `FORCE RLS` or documented deferral; F7 old-proof option; full NT suite green | `BLOCKED` (G2) |

**Sequencing rules:** T2 before T3; T3 before T4 (app A must be able to establish a ledger); T4 before T5; T6 only after T3 soak and T4; T7 after T6; T8/T9 last; T10/T11/T12 may run in parallel with T4–T7 only if they touch no shared migration. No task may combine R1 with the getter flip (that is D-07).

**Out of scope:** all Phase 1 product features. This roadmap only closes the security architecture.
