# SR-02 Phase 1 - Independent Gate (Phase 0.9C)

**Date:** 2026-11-10
**Auditor role:** Independent Principal Security Architect / PostgreSQL reviewer
**Status:** Read-only audit and documentation. No database was contacted. No SQL, test, code, migration, role, grant, policy, credential, environment variable, deployment, commit or push was executed or changed. Phase 1 remains **unauthorized** and unstarted. G2 remains **`PARTIAL`**.
**Artifact under audit:** `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9B.md` (1,418 lines, untracked at audit time).
**Final verdict:** `NOT READY — DESIGN OR SECURITY DEFECTS REMAIN` (see §13).

This audit does not accept 0.9B's self-assessment. It re-read the recorded owner decisions and the actual repository, then tested 0.9B's claims against both. Where 0.9B says "design-complete", this document asks whether the design is (a) consistent with the owner's recorded conditions and (b) implementable from the repository as it exists.

## Status vocabulary

| Tag | Meaning |
|---|---|
| **VERIFIED IN SOURCE** | Read directly from the working tree at audit time. |
| **CONTRADICTED** | The audited text says one thing; a recorded decision or the source says another. |
| **DESIGN DEFECT** | An error that would produce an unsafe or non-functioning implementation if built as written. |
| **DESIGN GAP** | An implementation-critical detail is absent or too vague to build or test. |
| **NOT IMPLEMENTED** | The recorded decision requires a change that the audited design does not make. |
| **BLOCKED** | Cannot be assessed or executed without an owner authorization (currently OD-5). |
| **NOT RUN** | A test or runtime claim that has not been executed. |
| **NEEDS OWNER DECISION** | A choice only the owner can make. |

---

## 1. Purpose, scope, method and constraints

### 1.1 Purpose

Decide whether the completed Phase 0.9B design is ready for explicit Phase 1 owner authorization. This is a gate, not a re-design, not an implementation review and not a substitute for running the negative tests.

### 1.2 Inputs read in full

- `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9B.md`
- `docs/security/SR02_PHASE1_PREIMPLEMENTATION_GATE.md`
- `docs/security/SR02_PHASE0_SLICE_0_09.md`
- `docs/security/SR02_PHASE0_SLICE_0_08C.md`
- `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md`
- `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md`
- `docs/security/STAGE4_SECURITY_REMEDIATION.md`

### 1.3 Source inspected

Migration chain to head `d2e4f7a1b903` (11 revisions), specifically `a39c3680c0c7`, `d9c2e4b17f60`, `d2e4f7a1b903`, `ec102d445fbc`, `e4b7c1d9a206`, `d3a7f1c9b205`, `f7a1c9d2e480`; models `appointment.py`, `catalog.py`, `clinic.py`, `platform.py`, `scheduling.py`, `identity.py`; services `auth.py`, `availability.py`, `booking.py`, `patients.py`, `tenancy.py`, `counters.py`, `notifications.py`; API `public.py`, `auth.py`, `deps.py`, `health.py`, `main.py`; DB `session.py`; config `config.py`; schemas `appointment.py`; tests `conftest.py`; deployment files `Dockerfile`, `.env.example`, `docker-compose.yml`, CI workflow.

### 1.4 Constraints

- **OD-5 is blocked.** No database connection, SQL execution, migration run, test run, catalog query or credential use was performed.
- No code, migration, role, grant, policy, function, credential, environment variable, deployment, commit or push was changed.
- Design verification is not runtime verification. Every database-level claim below is `VERIFIED IN SOURCE` or `BLOCKED`; none is `VERIFIED IN DATABASE`.
- The audit preserves recorded history. It does not rewrite the 0.9B document or the tracker's prior entries; it corrects the record in a new entry (§27 of the tracker).

### 1.5 Method

1. Extract every recorded owner condition for O1-O9 and O11 plus `D-Q2`/`D-Q5`.
2. Re-read the current source objects the design claims to rely on.
3. Compare 0.9B's target state to the recorded conditions first, then to the source.
4. Build a four-slice readiness matrix and a 12-scenario attack table.
5. Classify every open decision as a Phase 1 prerequisite, a G2-only condition, a deployment condition or a new owner approval.
6. Issue exactly one verdict and stop.

---

## 2. Evidence base and verification limits

### 2.1 Source facts confirmed at audit time

| # | Fact | Evidence | Tag |
|---|---|---|---|
| F1 | `clinicflow_app` holds `SELECT, INSERT, UPDATE, DELETE` on all `public` tables and sequence usage, minus the R1-R8 revokes. | `ec102d445fbc:93-103` | **VERIFIED IN SOURCE** |
| F2 | `patient_isolation` and `appointment_isolation` are `FOR ALL TO clinicflow_app` with `USING`/`WITH CHECK` on `app.current_clinic_id()`. | `ec102d445fbc:255-268`, `:323-343` | **VERIFIED IN SOURCE** |
| F3 | `get_public_clinic` resolves the slug through F10b and then calls `set_clinic_context(db, row["id"])`. | `tenancy.py:87-125` | **VERIFIED IN SOURCE** |
| F4 | The public booking route calls `find_or_create_patient` then `create_booking` on `get_anonymous_request_db` and returns `AppointmentOut`. | `public.py:164-193` | **VERIFIED IN SOURCE** |
| F5 | `create_booking` writes appointment, status history, invoice/invoice-item, audit and idempotency, but **not** a queue entry. | `booking.py:271-355` | **VERIFIED IN SOURCE** |
| F6 | `appointments_no_double_booking` is `EXCLUDE USING gist (clinic_id WITH =, doctor_id WITH =, tstzrange(occupied_start_at, occupied_end_at, '[)') WITH &&) WHERE status IN (...) AND source <> 'walk_in'`. | `a39c3680c0c7:740-751` | **VERIFIED IN SOURCE** |
| F7 | `clinicflow_definer` is `NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT` and owns no tables. | `d9c2e4b17f60:597-609` | **VERIFIED IN SOURCE** |
| F8 | Definer table privileges are **column-scoped**, not table-wide: no `clinic_settings`, `branches`, `doctor_services`, `doctor_schedules`, `clinic_holidays`; no appointment time/status/doctor columns; no patients phone/email/name; no invoice/queue/counter/idempotency/notification writes. | `d9c2e4b17f60:612-676` | **VERIFIED IN SOURCE** |
| F9 | Current F9 is `app.auth_create_session(uuid, text, timestamptz, text, text)` - **five** arguments, not six. | `d2e4f7a1b903:69`, `:73-121` | **VERIFIED IN SOURCE** |
| F10 | Current F7 returns `TABLE(user_id uuid, status text)` and does not touch a context table. | `d9c2e4b17f60:129-203` | **VERIFIED IN SOURCE** |
| F11 | F2/F7/F8 are currently granted to `clinicflow_app`; F1/F9 are auth-only. | `d9c2e4b17f60:586-590`, `:66-68`; `d2e4f7a1b903:238-242` | **VERIFIED IN SOURCE** |
| F12 | Runtime `INSERT/UPDATE` on `auth_sessions` is revoked; runtime `SELECT` is **not** revoked. | `d2e4f7a1b903:242`; `d9c2e4b17f60:747` | **VERIFIED IN SOURCE** |
| F13 | `reset_password` still performs a direct `AuthSession.__table__.update()` on the runtime session; `verify_email` still uses `allow_user_security_updates`. | `auth.py:277-297`, `:300-315` | **VERIFIED IN SOURCE** |
| F14 | `Notification.user_id` is `NOT NULL`; `NotificationOutbox.recipient_email` is `NOT NULL`. | `platform.py:27-29`, `:58` | **VERIFIED IN SOURCE** |
| F15 | `IdempotencyKey` has a unique `(scope, key)` and no other concurrency guard. | `platform.py:96-101` | **VERIFIED IN SOURCE** |
| F16 | `DoctorService` has **no** `branch_id`; branch is carried by `DoctorSchedule` and `ScheduleException`. | `catalog.py:109-133`; `scheduling.py:23-64` | **VERIFIED IN SOURCE** |
| F17 | `create_booking` computes `occupied_start_at`/`occupied_end_at` from clinic buffers and derives `end_at` from the resolved service duration. | `booking.py:271-285`; `availability.py:95-108`, `:194-197` | **VERIFIED IN SOURCE** |
| F18 | `generate_slots` handles weekday schedules, leave/closed/extra exceptions, granularity, min-notice, max-advance and buffers. | `availability.py:119-264` | **VERIFIED IN SOURCE** |
| F19 | There is no public engine, no `get_public_db`, no `DATABASE_PUBLIC_URL` and no `hide_parameters` in `session.py`. | `session.py:12-20`, `:123-129`, `:199-206` | **VERIFIED IN SOURCE** |
| F20 | `/ready` uses the runtime dependency only, probes `SELECT 1` and `alembic_version`, and has no pooling-affinity probe. | `health.py:29-71` | **VERIFIED IN SOURCE** |
| F21 | `migration_database_url` falls back to `database_url`; `.env.example` omits `DATABASE_MIGRATION_URL`/`DATABASE_RUNTIME_ROLE`; the API image runs `alembic upgrade head`. | `config.py:45-47`, `:109-111`; `Dockerfile:15` | **VERIFIED IN SOURCE** |

### 2.2 What this audit did not verify

| Item | Reason | Tag |
|---|---|---|
| Live role attributes, memberships, grants, function owners, `prosecdef`, `proconfig` | No database authorized | **BLOCKED** |
| Live policy count, `relrowsecurity`, `relforcerowsecurity` | No database authorized | **BLOCKED** |
| Whether `reset_password`/`verify_email` actually fail at runtime today | Inferred from grants and guard; not executed | **NOT RUN** |
| Migration round-trip and every negative test | No database authorized | **NOT RUN** |
| Deployment pooling mode, production secret store, production manifest | Not in repository | **NOT VERIFIED** |
| Whether F21/F22 can execute with the current definer grants | Inferred from `d9c2e4b17f60:612-676`; not executed | **DESIGN DEFECT** (source-inferred) |

### 2.3 Accuracy of 0.9B's own source-evidence table

0.9B's E1-E35 table is mostly accurate. Four entries matter to this gate:

1. **E14 is accurate as a current-state fact but is used as the target state.** F2/F7/F8 *do* remain executable by `clinicflow_app` today; the defect is that 0.9B keeps that after Phase 1, contradicting O2.
2. **§9.2's "Current" F9 signature is wrong.** It says six arguments; the source has five (`d2e4f7a1b903:69`).
3. **§3.9 says `hide_parameters=True` "is set on the engine".** It is not (`session.py:12-20`); §7.1 correctly says "Not set".
4. **§1.4 and §16 say the document does not reopen O1-O9, O11, `D-Q2` or `D-Q5`.** It changes O2, O3, O4/`D-Q5` and O5. That claim is false and is itself a documentation defect (§6, D-14).

---

## 3. Recorded-decision compliance (O1-O9, O11, D-Q2, D-Q5)

This is the first decisive section. Phase 1 authorization cannot be granted if a recorded Class A condition is contradicted. 0.9B's own §18.2 claims "O1-O9/O11 intact". That claim is not supported.

| Decision | Recorded condition (source) | 0.9B treatment | Status | Evidence |
|---|---|---|---|---|
| **O1** | Separate `app_private.auth_session_context`; CSPRNG proof; domain-separated hash; raw proof disclosed once; expires with session; no raw storage. `0_09:183-199`; `0_08C:200-207` | Slice 1 creates the table. No F9/F7 proof parameter, no context-row issuance, no one-time echo, no `ver=2` token. The table is inert. | **PARTIAL - NOT IMPLEMENTED** | `0_9B:1149`, `:1559`; `0_08C:227-228` |
| **O2** | Revoke runtime `SELECT auth_sessions`; move `EXECUTE` on F2/F7/F8/F9 to `clinicflow_auth` only; definer ownership normalized. `0_09:206-207`, `:215`; `0_08C:478-485`, `:507-508` | F2/F7/F8 remain `clinicflow_app`; runtime `SELECT auth_sessions` remains; the release invariant omits F2/F7/F8; post-check 7 omits them. | **CONTRADICTED** | `0_9B:1146-1148`, `:1189`, `:1215`, `:1228` |
| **O3** | F9 v2 accepts `context_raw`, creates session + context row atomically, returns `(session_id, context_raw)`; F7 v2 rotates context, deletes old rows, returns `(user_id, status, session_id, new_context_raw)`; app signs `ver=2`. `0_09:223-224`, `:232`; `0_08C:227-228` | F9 only adds `p_password_hash` and `FOR SHARE`; F7 only adds `FOR SHARE`; return shapes unchanged; no context-row creation; no `ver=2`. | **NOT IMPLEMENTED** | `0_9B:1147-1149`, `:1559` |
| **O4 / C-O4-1/2/4** | Public context is read-only and never reaches user/staff/membership, patient, appointment, invoice, payment, queue, audit, auth-session or ledger tables; booking is a separate operation; tenant identity is trusted server-side. `0_09:1446-1449` | Dedicated zero-grant `clinicflow_public`, closed F19/F21/F22 surface, trusted slug resolution, separate F22. Directionally satisfies these three conditions. | **PARTIAL - DIRECTION SOUND** | `0_9B:198-228`, `:334-427` |
| **O4 / C-O4-3 + D-Q5** | Booking response: `id`, `reference`, `start_at`, `end_at`, `status`, `fee_minor`, `currency`, `timezone`, doctor/service/branch **mini-objects**; exclude `patient`, `invoice`, `queue`. Additions require a later owner decision. `0_09:1451-1461` | `PublicBookingConfirmation` removes `id`, `fee_minor`, `currency` and the mini-objects; substitutes name strings. OD-6 does not state that it amends `D-Q5`; §16 says `D-Q5` is not reopened. | **CONTRADICTED** | `0_9B:508-510`, `:1271-1285`, `:1699`, `:1713` |
| **O5** | Ledger keyed by `backend_pid` + `backend_start` + random nonce; delete-before-insert; **15-minute TTL**; definer-only sweep; session or transaction pooling only. `0_09:257-258`, `:266` | Ledger and session-only decision preserved. But F19 writes a **5-minute** TTL and no nonce is specified. | **PARTIAL - TWO DEVIATIONS** | `0_9B:237`, `:870`; `0_08C:204`, `:246` |
| **O6** | Every authenticated request requires a valid `ver=2` token with `sid` and `ctx`; missing/invalid -> 401; no fallback. `0_09:268-284` | No `ver=2` issuance exists (O3 absent). §14.3 says existing sessions remain valid. Enforcement cannot be designed against a token that is never minted. | **BLOCKED BY O3** | `0_9B:1575` |
| **O7** | Proof/secret hygiene in logs, traces, parameters and errors; no raw proof; `hide_parameters`. `0_09:285-301` | §8.10 lists the controls as work to do. §3.9 falsely claims `hide_parameters` is already set. No redaction filter exists. | **PARTIAL - MISSTATED** | `0_9B:319`, `:821`, `:1045-1050`; `session.py:12-20` |
| **O8** | Maintenance-window cutover with **REVOKE ALL** legacy refresh sessions; strict `ver=2`; no mixed versions; no proof-less acceptance. `0_09:308-317`, `:1611-1634` | §14.3 explicitly says the O8 cutover is "not executed here"; no slice includes REVOKE ALL; §14.2 expand/contract keeps old sessions and old code. | **NOT CARRIED** | `0_9B:1566-1575`, `:1749` |
| **O9** | Phase 1 limited to identity/context cutover; Q4 to Phase 2; Q5 projection rewrite to Phase 3. `0_09:325-334` | Four slices, no Phase 2/3/4b feature work. | **PRESERVED** | `0_9B:1751-1757` |
| **O11** | Ratify `FORCE RLS` deferral; four prerequisites. `0_09:359-368` | No `FORCE RLS` introduced; migration/seeding principal documented. P-O11-4 (disposable round-trip) is blocked. | **PRESERVED (design)** | `0_9B:1233`, `:987-996` |
| **D-Q2** | Dedicated auth DSN/secret; no table grants; bounded pool; rotation; no runtime fallback. `0_09:215` | §8 matrix, fail-closed DSNs, pool sizing and rotation are consistent. | **PRESERVED (design)** | `0_9B:923-1010` |
| **D-Q5** | Same as O4/C-O4-3. `0_09:1419`, `:1451-1461` | Same breach as O4. | **CONTRADICTED** | `0_9B:508-510`, `:1271-1285` |

### 3.1 The central finding

The 0.9B statement that it "does not reopen O1-O9, O11, `D-Q2` or `D-Q5`" (`0_9B:76`, `:1699`) is **factually false**. The design:

- **keeps** the O2 account-takeover grants it was required to remove;
- **omits** the O3 v2 proof contracts entirely;
- **changes** the owner-accepted `D-Q5` booking response field list;
- **changes** the O5 TTL from 15 to 5 minutes and drops the nonce from F19;
- **does not plan** the O8 `REVOKE ALL` cutover it says is approved.

These are not implementation-scope refinements. They are changes to recorded owner conditions. OD-1-OD-9 do not ask the owner to approve them: OD-3 is scoped to "reset only vs reset + verify + F7/F9 race closure", not to the O2 grant move or O3 proof contracts; OD-6 is scoped to "route retention + breaking response", not to an explicit `D-Q5` amendment; OD-2 is framed as "within O4" rather than as an O4 amendment.

---

## 4. Verification of gate blockers A-F (U1-U6)

### 4.1 Blocker A / U1 - anonymous public-context boundary

**0.9B claim:** dedicated `clinicflow_public` login with zero table/sequence grants, closed F19/F21/F22 function surface, and restrictive `public_context_denied` policies as a second barrier.

**Independent finding: PARTIAL - the primary barrier is sound; the implementation and the second-barrier claim are not.**

| Finding | Severity | Evidence |
|---|---|---|
| **A-1** The primary barrier is real: no public table grant, no membership in `clinicflow_app`/`clinicflow_definer`, definer-only functions, `REVOKE ALL FROM PUBLIC`, pinned `search_path`. | Positive | `0_9B:204-228` |
| **A-2** `public_context_denied` is declared `TO clinicflow_app` only. It does **not** apply to `clinicflow_public`. The statement that it is a second barrier "if public gains a table grant" is false: a future grant to `clinicflow_public` would be governed by RLS default-deny plus the absence of a permissive policy, not by this policy. If a later permissive policy is created `TO PUBLIC`, the restrictive policy still would not bind `clinicflow_public`. | **Medium (design accuracy)** | `0_9B:275`, `:1201-1203` |
| **A-3** No definer grant plan. F21 reads `clinic_settings`, `branches`, `doctor_services`, `doctor_schedules`, `schedule_exceptions`, `clinic_holidays`, doctor/service columns and appointment time columns; F22 needs `SELECT/INSERT/UPDATE` on `patients`, `appointments`, `appointment_status_history`, `invoices`, `invoice_items`, `idempotency_keys`, `clinic_counters`, `audit_logs` and notification tables. The current definer grants are column-scoped and insufficient. §9.5's post-checks never assert them. Built as written, F21/F22 will fail with `42501`. | **High (implementability)** | `d9c2e4b17f60:612-676`; `0_9B:1212-1218` |
| **A-4** `REVOKE ALL ON SCHEMA public FROM clinicflow_public` is a no-op for a new role and is immediately cancelled by `GRANT USAGE`. It does not remove the default `PUBLIC` USAGE on schema `public`. Not fatal, because table grants are the boundary, but the illustrative DDL does not do what it claims. | **Low** | `0_9B:207-208` |
| **A-5** F19 writes `expires_at = now() + interval '5 minutes'` and does not generate the O5 nonce. | **Medium (recorded-condition deviation)** | `0_9B:237`; `0_09:257-258` |

### 4.2 Blocker B / U2 - dedicated booking operation and confirmation-only response

**0.9B claim:** a single definer operation F22 with trusted slug resolution, server-side revalidation, idempotency, audit/outbox in one transaction, and a confirmation-only response.

**Independent finding: PARTIAL - the boundary direction is correct; the function contract is not implementable or testable as written.**

| Finding | Severity | Evidence |
|---|---|---|
| **B-1** The separate operation and response allowlist are the right direction. No `AppointmentOut`; no patient/invoice/queue/internal UUIDs in the confirmation. | Positive | `0_9B:344`, `:508-510`, `:1271-1285` |
| **B-2** F22 does not specify the write algebra that `create_booking` currently performs: `occupied_start_at`/`occupied_end_at` from `buffer_before_minutes`/`buffer_after_minutes`; `end_at` from `doctor_services.duration_override_minutes` or `services.duration_minutes`; appointment reference, invoice number and patient number from `clinic_counters` under a row lock. Without these, the manual conflict check can disagree with the `EXCLUDE` constraint, and the inserts fail on `NOT NULL`/unique fields. | **High (implementability)** | `0_9B:411-425`; `booking.py:271-314`; `patients.py:66`; `availability.py:95-108` |
| **B-3** F22 step 5 says a `doctor_services` row links "them (and the branch)". `doctor_services` has no `branch_id`. Branch validity must be proved through `doctor_schedules`/`schedule_exceptions`, which F22 never specifies. | **Medium (factual error)** | `0_9B:419`; `catalog.py:109-133` |
| **B-4** F22's idempotency concurrency protocol is wrong. `SELECT ... FOR UPDATE` on a key row that does **not exist yet** does not serialize two inserters. Both transactions see no row, both proceed, and the loser gets an unmapped `23505` unique violation. The design provides no `INSERT ... ON CONFLICT` and no unique-violation retry. NT-B8 is a sequential double-submit, so it cannot catch this. | **High (race)** | `0_9B:436`, `:1501`; `platform.py:96-101` |
| **B-5** F23 cannot satisfy the schema. `notifications.user_id` is `NOT NULL`; public booking has no user. `notification_outbox.recipient_email` is `NOT NULL`; public booking email is optional. The F23 signature `(uuid, uuid)` carries neither a user nor an email. The design says a notification failure rolls back the booking, but does not define a no-email path. | **Medium (implementability / availability)** | `0_9B:424`, `:457`, `:469`; `platform.py:27-29`, `:58` |
| **B-6** F22 does not reproduce `generate_slots` semantics: weekday windows, leave/closed/extra exceptions, slot granularity, min-notice, max-advance, branch-specific schedules and DST/nonexistent-local handling. F21 returns "inputs" and the Python generator stays, so F21 and F22 can disagree about whether a slot is bookable. | **Medium (consistency)** | `0_9B:1321-1326`; `availability.py:119-264` |
| **B-7** §11.1 says the current `create_booking` writes queue entries. It does not. Minor source-accuracy error. | **Low** | `0_9B:1352`; `booking.py:271-355` |

### 4.3 Blocker C / U3 - reset/auth lifecycle boundary

**0.9B claim:** remove the runtime `auth_sessions` update; move reset/verify to `clinicflow_auth` through F16/F17/F18; runtime grants stay revoked; F7/F9 race closed.

**Independent finding: PARTIAL - the direction removes the direct `UPDATE`, but the O2/O3 gaps make the lifecycle incomplete.**

| Finding | Severity | Evidence |
|---|---|---|
| **C-1** F16/F17/F18 are definer-owned, auth-only, with explicit token/user locks and atomic revocation. This is the correct shape. | Positive | `0_9B:588-612` |
| **C-2** No definer grant plan for F16/F17/F18. F16 needs `SELECT/UPDATE` on `auth_tokens`, `SELECT/UPDATE` on `users`; F18 needs `UPDATE` on `auth_sessions`. The design asserts auth-only `EXECUTE` but never enumerates the definer's table privileges or post-checks them. | **High (implementability)** | `0_9B:1213`; `d9c2e4b17f60:612-676` |
| **C-3** The F7/F9 race closure depends on the O3 v2 contract: F9 must verify `users.password_hash = p_password_hash` under `FOR SHARE`, and F7 must take a `FOR SHARE` lock on the same user row. 0.9B adds the lock language but does not add `p_password_hash` to the *current* five-argument F9 correctly (it misstates the signature), and does not add the context proof. | **High (contract)** | `0_9B:1147-1149`, `:639` |
| **C-4** O2 remains violated: runtime still executes F2/F7/F8 and still reads `auth_sessions`. A compromised runtime credential can still read a refresh verifier and rotate a victim session. That is the exact N7 path O2 was approved to close. | **Critical** | `0_9B:1146-1148`, `:1189`; `0_09:210` |
| **C-5** `verify_email` is correctly identified as a second instance of the same defect. F17 inclusion is OD-3. | Positive | `0_9B:574`, `:602-606` |

### 4.4 Blocker D / U4 - disposable-database verification plan

**Independent finding: PASS as a plan; BLOCKED as evidence.** The target, prohibited targets, read/write split, reset, round-trip, catalog queries and evidence format are coherent (`0_9B:681-806`). No database was authorized; nothing was run. This blocker is external, not a design defect.

### 4.5 Blocker E / U5 - pooling

**Independent finding: PARTIAL - the mode decision is correct; detection and a couple of invariants are incomplete.**

| Finding | Severity | Evidence |
|---|---|---|
| **E-1** Direct/session only; transaction pooling unsupported; statement pooling prohibited. This is the correct conclusion given a `pg_backend_pid()`-keyed ledger. | Positive | `0_9B:823-842` |
| **E-2** `/ready` gains only a runtime-engine affinity probe. `get_db` is the runtime dependency. If public/auth/platform are on transaction pooling while runtime is direct, `/ready` passes and those paths fail closed at runtime. The probe must cover every engine that has a ledger-backed context. | **Medium** | `health.py:29-71`; `0_9B:894-903` |
| **E-3** `hide_parameters` is described as both set and not set (§3.9 vs §7.1). It is not set in source. | **Medium** | `0_9B:319`, `:821`; `session.py:12-20` |
| **E-4** `after_begin` still replays legacy identity GUCs (`0_9B:849`). O12 requires removing identity GUC reads/writes; the design keeps a compatibility replay. This may be harmless if getters are ledger-only, but it contradicts the O12 direction and the "no identity GUC is trusted" invariant. | **Low** | `0_9B:849`; `0_08C:377-381` |

### 4.6 Blocker F / U6 - credential, secret and runbook architecture

**Independent finding: PASS as a design; NEEDS OWNER DECISION for production.** The role/DSN matrix, migration-vs-traffic split, fail-closed DSN rules, pool sizing, rotation, monitoring, incident response and runbook are substantially complete (`0_9B:919-1120`). `.env.example` gaps and the Dockerfile migration-on-start behaviour are correctly identified. This is a deployment decision, not the reason for the verdict.

---

## 5. Decision inventory and classification

The mission requires preserving O1-O9 and O11, scoping OD-1-OD-9/O10/O12, and classifying each as a Phase 1 prerequisite, a G2-only condition, a deployment condition or a new owner approval. No recorded approval is re-asked.

| ID | What it actually decides | Classification | Blocks | Status | Audit note |
|---|---|---|---|---|---|
| `O10` | Patient-isolation residual (DB policy still clinic-wide) | **G2-only** (Class B); not a Phase 1 start prerequisite | G2 closure | `PENDING` | If the owner makes it a Phase 1 release blocker, scope changes. Otherwise Phase 1 may start under option B. |
| `O12` | GUC-removal acknowledgment + CI grep gate | **G2-only evidence** (Class C, delegated) | G2 evidence | `PENDING` | 0.9B keeps a legacy GUC replay, so O12 evidence would fail if implemented as written. |
| `OD-1` | New `clinicflow_public` login principal + `DATABASE_PUBLIC_URL` | **Phase 1 prerequisite** (Slice 2); new owner approval | Slice 2 | `NEEDS OWNER DECISION` | Genuinely new; O4 approved a public *context*, not a new login principal. |
| `OD-2` | `begin_public_context(p_slug)` supersedes O4's `clinic_id` variant | **Phase 1 prerequisite** (Slice 1/2); **amends O4** | Slice 1/2 | `NEEDS OWNER DECISION` | Must be recorded as an explicit O4 amendment, not "within O4". |
| `OD-3` | Auth-lifecycle scope: reset only vs reset + verify + F7/F9 race | **Phase 1 prerequisite** (Slice 2); new owner approval | Slice 2 | `NEEDS OWNER DECISION` | **Scoped too narrowly.** It omits the O2 grant move and the O3 v2 proof contracts. As written, the owner would approve a partial fix that leaves O2/O3 violated. |
| `OD-4` | Notification failure semantics in F22 | **Phase 1 prerequisite** (Slice 2); new owner approval | Slice 2 | `NEEDS OWNER DECISION` | Also blocked by the `Notification.user_id`/`outbox.recipient_email` schema mismatch. |
| `OD-5` | Authorize the disposable database and confirm §6.2/§6.4 | **Phase 1 prerequisite + G2 evidence**; external authorization | Slice 1/3; all DB tests | `BLOCKED` | No DB contacted. |
| `OD-6` | Retain path; replace response with `PublicBookingConfirmation` | **Phase 1 prerequisite** (Slice 2); new owner approval | Slice 2 | `NEEDS OWNER DECISION` | **Cannot be approved as written.** It silently changes `D-Q5`; it must either restore the approved fields or explicitly amend `D-Q5`. |
| `OD-7` | Rate-limit values, shared store, CAPTCHA | **Phase 1 prerequisite** (Slice 2/4); new owner approval | Slice 2/4 | `NEEDS OWNER DECISION` | In-process limits are acceptable for one instance; multi-instance needs a shared store. |
| `OD-8` | Deployment pooling mode and pool sizes | **Deployment-only** (Slice 4); new owner/ops decision | Slice 4 | `NEEDS OWNER DECISION` | Does not block the design verdict. |
| `OD-9` | Production credential/migration/secret-store plan and runbook | **Deployment-only** (Slice 4); new owner approval | Slice 4; O2 C-O2-4 / O11 P-O11-3 | `NEEDS OWNER DECISION` | Does not block the design verdict. |

### 5.1 New decisions the audit adds (not re-asking recorded approvals)

These are **compliance corrections** to already-recorded decisions, not new policy choices:

1. **O2 compliance:** either implement F2/F7/F8 auth-only + revoke runtime `SELECT auth_sessions`, or record a written owner amendment that defers O2 and accepts the account-takeover path. Silence is not an option.
2. **O3 compliance:** implement the v2 `context_raw` contracts and `ver=2` issuance, or record a written owner amendment that removes O1/O3 from Phase 1 and reclassifies O6/O8.
3. **O4/D-Q5 compliance:** restore `id`, `fee_minor`, `currency` and doctor/service/branch mini-objects, or record an explicit `D-Q5` amendment listing every removed field. OD-6 must say which.
4. **O5 compliance:** restore the 15-minute TTL and the nonce, or record an explicit O5 amendment for the 5-minute TTL and nonce removal.
5. **O8 compliance:** add the `REVOKE ALL` maintenance-window cutover to the slice plan, or record an explicit scope change.

---

## 6. Design defect register

Severity reflects security impact if the design is implemented as written.

| ID | Severity | Defect | Evidence | Required correction |
|---|---|---|---|---|
| **D-01** | **Critical** | O2 not implemented: F2/F7/F8 stay on `clinicflow_app`; runtime `SELECT auth_sessions` stays; the invariant and post-check omit F2/F7/F8. A runtime compromise can still read a refresh verifier and rotate a victim session. | `0_9B:1146-1148`, `:1189`, `:1215`, `:1228`; `0_09:206-215`; `0_08C:478-485`, `:507-508` | Move F2/F7/F8 to auth-only; revoke runtime `SELECT auth_sessions`; add all four to the invariant and post-checks; add NT rows that assert `42501` for runtime F2/F7/F8 and `SELECT auth_sessions`. |
| **D-02** | **Critical** | O3 v2 contracts absent: no `context_raw`, no one-time echo, no `auth_session_context` issuance, no `ver=2`; F7's return shape is unchanged; F9 only adds `p_password_hash`. O1's table is inert and O6 cannot be enforced. | `0_9B:1147-1149`, `:1559`; `0_09:223-232`; `0_08C:227-228` | Specify and add F9/F7 v2 signatures, context-row insert/delete, return shapes, app bootstrap and `ver=2` signing; add positive/negative tests for rotation, old-proof rejection, orphan cleanup and bootstrap rollback. |
| **D-03** | **High** | `D-Q5` response contract changed without amendment: `id`, `fee_minor`, `currency` and mini-objects removed; names substituted. OD-6 does not amend `D-Q5`; §16 says `D-Q5` is not reopened. | `0_09:1451-1461`; `0_9B:508-510`, `:1271-1285`, `:1699`, `:1713` | Restore the approved fields or record an explicit `D-Q5` amendment. Do not describe the change as "within O4". |
| **D-04** | **High** | No definer grant plan for F19/F21/F22/F16/F17/F18. Current definer privileges are column-scoped and insufficient. Built as written, the functions raise `42501`. §9.5 does not check definer table/column grants. | `d9c2e4b17f60:612-676`; `0_9B:1212-1218` | Enumerate every definer `SELECT/INSERT/UPDATE` (column-scoped where possible), add a migration post-check that asserts them, and add a negative test that the public/auth principals still have no table grants. |
| **D-05** | **High** | F22 write contract incomplete/incorrect: no `occupied_*` buffers, no `end_at` derivation, no counter allocation, no `doctor_services.branch_id` (column does not exist), vague schedule-exception handling. | `0_9B:411-425`; `booking.py:271-314`; `catalog.py:109-133`; `availability.py:119-264` | Specify the exact SQL write algebra and ordering; validate branch through schedules; define counter locking and reference formats; add a golden test comparing F21 slots to F22 acceptance. |
| **D-06** | **High** | Idempotency concurrency claim is false: `FOR UPDATE` on a non-existent key does not serialize; no `ON CONFLICT`/`23505` retry. NT-B8 is sequential. | `0_9B:436`, `:1501`; `platform.py:96-101` | Use a clinic-scoped advisory lock or `INSERT ... ON CONFLICT DO NOTHING` + unique-violation handling; add a truly concurrent NT row. |
| **D-07** | **High** | Slice 1 replaces `current_*` getters "in place" while the application still writes GUCs and before the app switch. All tenant queries would return zero rows; the old public route breaks. §14.2 calls the change "additive". | `0_9B:1559-1566`; `0_08C:816` | Do not replace the getters in Slice 1. Keep GUC compatibility until the application switch is deployed and healthy; make the getter replacement a separate, ordered step. |
| **D-08** | **Medium** | `public_context_denied` is `TO clinicflow_app` only; it is not a barrier for `clinicflow_public`. The claim that it protects a future public table grant is false. | `0_9B:275`, `:1201-1203` | Either add `clinicflow_public` to the policy (`TO clinicflow_app, clinicflow_public`) or delete the "second barrier" claim and rely on zero grants + RLS default-deny. |
| **D-09** | **Medium** | O5 deviations: TTL 5 minutes vs approved 15; nonce absent from F19. | `0_09:257-258`; `0_9B:237`, `:870` | Restore 15 minutes and specify the nonce, or record an O5 amendment. |
| **D-10** | **Medium** | F23 cannot write the notification tables: `Notification.user_id NOT NULL`, `outbox.recipient_email NOT NULL`, public email optional. | `platform.py:27-29`, `:58`; `0_9B:424`, `:457` | Define the staff-recipient/no-email path (outbox-only, nullable or a system user), or make notifications best-effort after commit. |
| **D-11** | **Medium** | Readiness probe covers only the runtime engine; public/auth/platform can be on transaction pooling while `/ready` passes. | `health.py:29-71`; `0_9B:894-903` | Probe every ledger-backed engine, or disable readiness until all four are verified. |
| **D-12** | **Medium** | `hide_parameters` is falsely described as set; no redaction filter; T15/O7 mitigation is not present. | `0_9B:319` vs `:821`; `session.py:12-20` | State it as future work consistently; add it to Slice 4 acceptance and the log-capture test. |
| **D-13** | **Medium** | O8 cutover not planned: no `REVOKE ALL`, no strict `ver=2` cutover, §14.3 keeps existing sessions. | `0_09:308-317`; `0_9B:1575` | Add the maintenance-window cutover, REVOKE ALL, no-mixed-version rule and rollback proof to Slice 4. |
| **D-14** | **Medium** | Documentation integrity: §1.4/§16 claim no O1-O9/D-Q5 reopening; §9.2 misstates the F9 signature (five vs six args); §3.9 misstates `hide_parameters`; §11.1 says `create_booking` writes a queue entry. | `0_9B:76`, `:1699`, `:1149`, `:319`, `:1352` | Correct the claims; do not rely on the self-assessment. |
| **D-15** | **Medium** | Test matrix cannot detect O2: NT-A9 tests F2/F7/F8 only against `clinicflow_public`; NT-C8/C9 test F16-F18 and `auth_sessions` INSERT/UPDATE, not runtime F2/F7/F8 or runtime `SELECT auth_sessions`. The suite would pass while O2 is violated. | `0_9B:1485`, `:1521-1522` | Add runtime-principal negative tests for F2/F7/F8 and `SELECT auth_sessions`; add a catalog assertion. |
| **D-16** | **Low** | Slice sequencing/duplication: `begin_public_context` is in Slice 1, while F19/OD-2 are in Slice 2; §9.2 lists both. The schema `REVOKE ALL` then `GRANT USAGE` is self-cancelling. | `0_9B:1559-1560`, `:1161`; `:207-208` | Assign F19 to one slice, after OD-2; simplify the schema DDL. |
| **D-17** | **Low** | Minor factual errors: `bigint` listed as an F19/F21/F22 parameter type when none uses it; "R/DML staff" for `clinics` implies public reachability. | `0_9B:316`, `:1180` | Correct the function/table matrices. |

### 6.1 What 0.9B gets right

The audit should not obscure the progress:

- The **public-context boundary concept** (zero-grant principal + definer projections + separate booking function) is materially better than the current anonymous runtime session and correctly addresses the original Blocker A.
- The **confirmation-only response direction** and uniform error taxonomy address the original Blocker B disclosure.
- The **reset/verify move to `clinicflow_auth`** removes the direct runtime `auth_sessions` update and correctly identifies the second guard failure.
- The **session-only pooling conclusion** is correct given the ledger design.
- The **credential/runbook matrix** is a credible foundation for OD-9.

The verdict is not a rejection of the architecture. It is a finding that the implementation-level design is not yet safe to authorize because it contradicts three recorded Class A decisions and is not buildable as written.

---

## 7. Four-slice implementation-readiness matrix

**Critical rule:** approval of a slice's design is **not** implementation authorization. Each slice needs its own owner authorization after this gate is re-run and its preconditions are met.

| Field | Slice 1 - Context store | Slice 2 - Public boundary + auth | Slice 3 - Negative tests + evidence | Slice 4 - Cutover / pooling / credentials |
|---|---|---|---|---|
| **Scope** | `app_private` schema; `request_context`; `auth_session_context`; validators; setters/end/sweep; indexes/RLS/ACLs; post-checks. No app code. | `clinicflow_public`; zero grants; F19-F23; F16-F18; F7/F9 v2 (O3); restrictive policies; grants; post-checks. App switch to `get_public_db`/`get_auth_db` and confirmation schema. | Execute every NT row with captured evidence; catalog baseline; migration round-trip. | Maintenance-window cutover (O8); pooling mode; per-role DSNs; readiness; rotation; runbook; backup/PITR. |
| **Preconditions** | OD-5; Phase 1 authorization; O1/O3 design corrected; migration review; getter-replacement sequencing fixed (D-07). | Slice 1; OD-1/2/3/4/6; **O2/O3 compliance**; definer grant plan (D-04); F22 contract complete (D-05/D-06/D-10); `D-Q5` amendment or restoration. | Slice 2; OD-5; all Slice 2 post-checks pass. | Slices 1-3; OD-7/8/9; production manifest; O8 cutover plan; backup/PITR. |
| **Files** | New `backend/alembic/versions/<rev>_sr02_phase1_context_store.py`; `backend/tests/security/test_context_store.py`. | New `_public_boundary.py`; `backend/app/api/v1/public.py`; `schemas/appointment.py`; `services/booking.py`; `services/tenancy.py`; `services/availability.py`; `api/deps.py`; `db/session.py`; `services/auth.py`; `api/v1/auth.py`; tests. | `backend/tests/security/*`; `conftest.py` public/auth DSN guards; evidence files. | Deployment manifests, secret-store config, Dockerfile/CMD, readiness probe, runbook, monitoring config. |
| **Migration dependencies** | Parent = current head `d2e4f7a1b903`. One reversible revision. | Parent = Slice 1 revision. One reversible revision. | None. | Optional hardening revision only if owner approves. |
| **Invariants** | `app_private` no login-role grants; RLS enabled, no `FORCE`; nonce unique; TTL per O5 (15 min unless amended); delete-before-insert; getters **not** switched yet. | Public role zero table/sequence grants; not a member of app/definer; F19/F21/F22 definer-owned, pinned, `PUBLIC` revoked, public-only `EXECUTE`; F2/F7/F8/F9 auth-only; runtime no `SELECT auth_sessions`; F16-F18 auth-only; restrictive policy applies to every principal that could reach the table. | Every NT row has captured evidence; no `NOT RUN` on A-C; `NT-G2` no longer `BLOCKED` (if OD-5 closed). | Session/direct only; no statement/transaction pooling; per-role DSNs; no fallback; `hide_parameters`; all engines probed; no mixed versions; no proof-less token acceptance. |
| **Positive tests** | Context row created/read/expired/cleaned; nonce uniqueness; backend reuse rejected; policy still permissive for staff. | Public profile/availability/booking happy path; confirmation allowlist; reset/verify happy path; login/refresh `ver=2`; same-key replay. | Full suite + focused security suite; migration round-trip. | Smoke suite; readiness 10 min; rotation; rollback drill. |
| **Negative tests** | Direct `app_private` DML -> `42501`; expired row -> no context; PID reuse -> no context. | NT-A1-A12, NT-B1-B15, NT-C1-C13, NT-D1-D3, NT-E1-E6, NT-F1-F5, NT-G1. | Evidence review; no unexecuted row. | Pool leak; transaction-pool detection; missing DSN; wrong role; rollback does not restore proof-less acceptance. |
| **Rollback** | Drop functions/tables/schema objects; restore prior getters; no tenant data touched. | Drop policies/functions; revoke public grants; set public role NOLOGIN; **never** re-grant runtime `auth_sessions` DML or anonymous tenant access. | n/a. | App image rollback first; schema rollback only if backward compatible; disable public booking with 503 if in doubt. |
| **Acceptance** | Round-trip; post-checks; no policy change yet; staff traffic unaffected. | F16-F23 + public role + policies applied; app switched; confirmation-only; `D-Q5`/O2/O3 compliant. | Every A-C row evidenced; G2 residual documented. | Session/direct confirmed; credentials split; readiness affinity; runbook; rollback proven. |
| **Stop conditions** | Any getter replacement before app switch; any login-role grant on `app_private`; any policy change. | Any public table grant; any runtime F2/F7/F8; any missing definer grant; any `D-Q5` change without amendment; any idempotency race unresolved. | Any `NOT RUN` A-C row; any unexplained failure. | Transaction pooling detected; missing DSN; no backup; mixed versions. |

### 7.1 Slice-readiness conclusion

| Slice | Ready to implement? | Reason |
|---|---|---|
| 1 | **No** | OD-5 blocked; D-07 getter sequencing is unsafe; O5 TTL/nonce deviations. |
| 2 | **No** | O2, O3 and `D-Q5` contradictions; definer grants absent; F22 contract incomplete; idempotency race; notification schema mismatch. |
| 3 | **No** | Depends on Slice 2; OD-5 blocked. |
| 4 | **No** | OD-7/8/9 open; O8 cutover not planned; readiness probe incomplete. |

---

## 8. Attack-scenario analysis (12 scenarios)

Each scenario states the expected secure outcome and the test that must exist. "Coverage" is about the **design's test matrix**, not execution; every row is `NOT RUN`.

| # | Attack scenario | Expected secure outcome | Required test | Coverage in 0.9B |
|---|---|---|---|---|
| **S1** | Anonymous caller forges `app.current_clinic_id`, `X-Clinic-Id`, or a `clinic_id` body/query field to read another clinic's patients/appointments. | Request ignored or `404`; zero rows; no write; no error detail. | NT-A5, NT-B7, NT-A6 | Covered by design (NT-A5, NT-B7). Needs runtime proof. |
| **S2** | Anonymous caller submits another clinic's `doctor_id`/`service_id`/`branch_id` to F22. | Uniform `404 SLOT_NOT_FOUND`; no patient/appointment/invoice row outside the resolved clinic. | NT-A4, NT-B3, NT-B4 | Covered by design. F22 branch validation is factually incomplete (D-05), so the test cannot be implemented as written. |
| **S3** | Anonymous principal attempts direct `SELECT/INSERT/UPDATE/DELETE` on `patients`, `appointments`, invoices, payments, queue, audit, auth tables, ledger. | `42501` for every table. | NT-A1, NT-A2, NT-A10 | Covered by design. Strong primary barrier. |
| **S4** | A pooled connection previously used by staff is reused by a public request (or vice versa); context leaks. | No public context inherits staff identity; F19 refuses to overwrite a different-kind live context; `end_request_context` clears. | NT-A12, NT-E3, NT-E4 | Covered by design. Requires session pooling and the readiness probe. |
| **S5** | Two concurrent bookings for the same doctor/slot. | Exactly one `201`; one `409 SLOT_UNAVAILABLE`; one appointment; `EXCLUDE` is the final authority. | NT-B5 | Covered by design. |
| **S6** | Two concurrent requests with the same `Idempotency-Key` and same payload. | One appointment; both responses carry the same reference; no duplicate invoice/audit. | A **truly concurrent** version of NT-B8 | **Not covered.** NT-B8 is sequential; `FOR UPDATE` on a missing row does not serialize (D-06). |
| **S7** | Same key, different payload. | `409 IDEMPOTENCY_MISMATCH`; no second appointment; original row unchanged. | NT-B9 | Covered by design. |
| **S8** | Booking/availability response over-exposes patient, invoice, queue, internal UUIDs or fee/currency not in the approved contract. | Confirmation allowlist only; availability returns slot times/ids only; no patient or appointment identity. | NT-B1, NT-B2, NT-B14 | Covered by design, but the allowlist itself changes `D-Q5` (D-03). |
| **S9** | Reset token replay, or reset concurrent with refresh, leaves an attacker session alive. | One reset; token single-use; all sessions revoked; refresh after reset -> `401`; no session created before reset survives. | NT-C1, NT-C2, NT-C4, NT-C5 | Covered by design. Depends on F16/F18 grants and the F7 `FOR SHARE` closure (D-02/D-04). |
| **S10** | Login verifies the old password, reset commits, then F9 creates a session. | F9 rejects the stale hash (`P0001`); no session; client gets `401`. | NT-C6 | Covered by design, but F9's signature/contract is misstated and the O3 proof is absent (D-02). |
| **S11** | A compromised runtime credential reads `auth_sessions.token_hash` and calls F7 to rotate a victim session. | Runtime cannot `SELECT auth_sessions` and cannot execute F7; `42501`. | A runtime-principal test for F2/F7/F8 and `SELECT auth_sessions` | **Not covered and contradicted.** O2 keeps both grants; NT-A9 tests the public principal, not runtime (D-01/D-15). This is the most serious scenario. |
| **S12** | Definer over-scoping or SQL injection: a crafted slug/name/email reaches dynamic SQL, or an F22 statement lacks a clinic predicate and writes/reads another tenant. | No dynamic SQL/identifiers; every statement carries `clinic_id = v_clinic_id`; injection-shaped input -> `404`/`422`; no cross-clinic rows. | NT-A6, NT-B3, NT-B4, NT-B7 | Covered by design. Needs code review + DB tests; F22's incomplete contract makes the cross-clinic test non-deterministic. |

### 8.1 Scenario conclusion

The matrix has **one hard gap (S6)** and **one contradiction (S11)**. S6 is a real duplicate-booking race on a public endpoint. S11 is the exact N7 account-takeover path that O2 was approved to close. A test suite that passes S1-S10 and S12 while failing to assert S11 would give false assurance.

---

## 9. Required owner decisions (exact)

The owner is not being asked to re-approve O1-O9 or O11. The owner is being asked to resolve the following, in order.

### 9.1 Compliance corrections (no new policy choice)

| # | Decision | Options | Recommendation | Blocks |
|---|---|---|---|---|
| **C-1** | O2: keep or remove runtime F2/F7/F8 + `SELECT auth_sessions` | (a) implement O2 as recorded; (b) record a written amendment deferring O2 and accepting N7 | **(a)** | Slice 2/4; Phase 1 authorization |
| **C-2** | O3: implement v2 proof contracts or remove O1/O3 from Phase 1 | (a) implement O3; (b) amend O1/O3/O6/O8 scope | **(a)** | Slice 2; O6/O8 |
| **C-3** | `D-Q5`: restore approved fields or amend the contract | (a) restore `id`/`fee_minor`/`currency`/mini-objects; (b) explicitly amend `D-Q5` and list removals | **(a)** unless the owner wants a narrower public contract; then (b) must be explicit | Slice 2 |
| **C-4** | O5: 15-minute TTL + nonce, or 5-minute/no-nonce amendment | (a) restore O5; (b) amend O5 | **(a)** | Slice 1/2 |
| **C-5** | O8: add the `REVOKE ALL` cutover to Slice 4 | (a) add it; (b) defer O8 with a written amendment | **(a)** | Slice 4; Phase 1 cutover |

### 9.2 New implementation-scope decisions

| ID | Decision | Recommendation | Blocks |
|---|---|---|---|
| **OD-1** | Approve `clinicflow_public` + `DATABASE_PUBLIC_URL` | Approve | Slice 2 |
| **OD-2** | Approve slug-based F19 as an **explicit O4 amendment** | Approve, recorded as an amendment | Slice 1/2 |
| **OD-3** | Auth scope: reset only, or reset + verify + race closure **+ O2 grant move + O3 proof contracts** | Expand to include O2/O3; otherwise record them as Phase 1 blockers | Slice 2 |
| **OD-4** | Notification semantics: same transaction vs post-commit outbox | Same transaction for consistency, but only after the schema mismatch is resolved | Slice 2 |
| **OD-5** | Authorize the disposable database and confirm §6.2/§6.4 | Authorize | Slice 1/3; G2 |
| **OD-6** | Route retention + breaking response; **explicit `D-Q5` amendment or restoration** | Retain path; restore approved fields or amend explicitly | Slice 2 |
| **OD-7** | Rate limits / shared store / CAPTCHA | In-process for one instance; shared store before multi-instance | Slice 2/4 |
| **OD-8** | Pooling mode / pool sizes | Direct or session; reject transaction; ship with the readiness probe fixed | Slice 4 |
| **OD-9** | Production credential/migration/secret-store plan and runbook | Approve after the manifest and no-fallback checks are reviewed | Slice 4 |

### 9.3 Decisions that are not Phase 1 prerequisites

- **O10** remains `PENDING` and G2-only. It does not block Phase 1 start under option B. If the owner chooses option A, Phase 1 scope expands.
- **O12** remains `PENDING` and G2-only. It must be closed before G2 evidence, not before Slice 1.
- **OD-8/OD-9** are deployment conditions. They do not block the design verdict, but they block Slice 4.

---

## 10. Database verification checklist (BLOCKED)

No database was contacted. Every item below is `BLOCKED` by OD-5 and must be executed on the authorized disposable target only (`127.0.0.1:55432`, `clinicflow_rls*`, distinct principals).

| # | Check | Expected | Status |
|---|---|---|---|
| DB-1 | `clinicflow_public` attributes | `LOGIN`, `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEROLE`, `NOCREATEDB`; not a member of app/definer | **BLOCKED** |
| DB-2 | `clinicflow_public` table/sequence grants | Zero in `public` | **BLOCKED** |
| DB-3 | `clinicflow_auth`/`clinicflow_platform` table grants | Zero | **BLOCKED** |
| DB-4 | F19/F21/F22 owner, `prosecdef`, `proconfig`, ACL | Definer-owned; `search_path=pg_catalog, public`; `PUBLIC` no `EXECUTE`; public-only | **BLOCKED** |
| DB-5 | F16/F17/F18 same shape | Auth-only | **BLOCKED** |
| DB-6 | F1/F2/F7/F8/F9 ACL | Auth-only; **runtime has no `EXECUTE`** (O2) | **BLOCKED** |
| DB-7 | Runtime `SELECT/INSERT/UPDATE/DELETE` on `auth_sessions` | `SELECT` denied; `INSERT/UPDATE` denied (O2) | **BLOCKED** |
| DB-8 | Definer table/column grants for F19/F21/F22/F16/F17/F18 | Exactly the enumerated least-privilege set; no extras | **BLOCKED** |
| DB-9 | Policy inventory | 29 existing + N restrictive; `public_context_denied` is `RESTRICTIVE` and applies to every principal that can reach the table | **BLOCKED** |
| DB-10 | `relrowsecurity` / `relforcerowsecurity` | 26 enabled; 0 forced | **BLOCKED** |
| DB-11 | `app_private.request_context`/`auth_session_context` | RLS enabled; no login-role grants; nonce unique; TTL per O5 | **BLOCKED** |
| DB-12 | `appointments_no_double_booking` | Exists with the exact `tstzrange` predicate | **BLOCKED** |
| DB-13 | Migration round-trip | `upgrade -> downgrade -> upgrade` succeeds | **BLOCKED** |
| DB-14 | Baseline D1-D11 | Matches source-level expectations | **BLOCKED** |
| DB-15 | Negative tests NT-A/B/C/D/E/F/G | Every row executed with captured evidence | **BLOCKED** |

---

## 11. Deployment and operational readiness checklist

| # | Item | Status | Note |
|---|---|---|---|
| OP-1 | Pooling mode recorded (direct or session) | **NEEDS OWNER DECISION (OD-8)** | Transaction/statement prohibited. |
| OP-2 | Readiness probe covers runtime, public, auth and platform engines | **DESIGN GAP (D-11)** | Current `/ready` uses the runtime dependency only. |
| OP-3 | Per-role DSNs and secret-store entries; no fallback | **NEEDS OWNER DECISION (OD-9)** | `DATABASE_PUBLIC_URL` does not exist yet; `migration_database_url` still falls back to runtime. |
| OP-4 | Migration job separate from the API image | **DESIGN/TARGET** | Dockerfile still runs `alembic upgrade head`; must be removed for production. |
| OP-5 | `hide_parameters=True` on every engine; redaction filter | **NOT IMPLEMENTED (D-12)** | Not set in source; no filter exists. |
| OP-6 | O8 maintenance-window cutover with REVOKE ALL | **NOT PLANNED (D-13)** | No slice includes it. |
| OP-7 | Backup/PITR marker, worker stopped, API scaled to zero | **NOT VERIFIED** | Deployment runbook only. |
| OP-8 | Rotation, incident response, break-glass revoke | **DESIGN COMPLETE** | §8.11-§8.12; approval OD-9. |
| OP-9 | Monitoring: 401/403/503, 5xx, RLS zero-row spikes, pool reuse | **DESIGN COMPLETE** | §8.9; no live evidence. |
| OP-10 | Rollback never restores proof-less token acceptance | **DESIGN COMPLETE** | §14.5/§15.7; must be tested at cutover. |

---

## 12. Residual risks and explicit non-claims

### 12.1 Residual risks after the corrected design (even if all findings are fixed)

| Risk | Severity | Why it remains |
|---|---|---|
| Definer function body is a manual clinic-scoping surface (`BYPASSRLS`) | Medium | One bug is a cross-tenant read/write. Mitigated by small bodies, explicit predicates, review and cross-clinic tests; not eliminated. |
| Shared phone attaches a public booking to an existing patient | Medium | Data-quality, not disclosure; confirmation exposes no patient data. Phase 4b identity work. |
| Availability reveals busy intervals | Low | Required for booking; no patient/appointment identity. |
| In-process rate limiting is per instance | Medium | Spam/DoS across instances until OD-7 shared store. |
| SHA-256 token-at-rest | Medium | Pre-existing; a DB dump permits offline verification; HMAC is Phase 4b. |
| No `FORCE RLS`; owner/definer bypass | Medium | O11 ratified deferral; Stage 5. |
| Patient DB-level clinic-wide read | Medium | O10 pending; G2 remains `PARTIAL`. |
| Worker/registration/token-issuance gaps | Medium | Phase 3/4b; not widened by Phase 1. |
| Stolen access token is a bearer compromise until `exp` | Low | Short TTL; no replay claim. |

### 12.2 Explicit non-claims

- No database was contacted; no SQL, migration, role, grant, policy, function, credential, environment variable or deployment was changed.
- No test was executed. Every NT row is `NOT RUN` or `BLOCKED`.
- This document does not claim that any blocker is resolved at runtime. It claims only what the source shows and what the recorded decisions require.
- This document does not authorize Phase 1, any slice, G2 closure, Phase 2/3/4b, Stage 5, a deployment or a credential change.
- O10 and O12 remain `PENDING`; G2 remains `PARTIAL`.
- The 0.9B verdict `READY WITH EXPLICITLY LISTED EXTERNAL BLOCKERS` is a recommendation only and is not accepted by this audit.

---

## 13. Final verdict

**`NOT READY — DESIGN OR SECURITY DEFECTS REMAIN`**

### 13.1 Why this verdict

1. **O2 is contradicted, not deferred.** The owner approved removing runtime `EXECUTE` on F2/F7/F8 and runtime `SELECT` on `auth_sessions`. 0.9B keeps all four. This is the exact N7 account-takeover path. A Phase 1 authorization on this design would authorize a known blocker.
2. **O3 is not implemented.** The approved v2 contracts (`context_raw`, atomic context-row issuance, one-time echo, `ver=2`) do not appear. The `auth_session_context` table is inert. Without `ver=2`, O6 cannot enforce proof and O8 cannot cut over.
3. **O4/`D-Q5` is changed without an amendment.** The owner accepted a booking response containing `id`, `fee_minor`, `currency` and doctor/service/branch mini-objects. 0.9B removes them and substitutes names, while stating that `D-Q5` is not reopened. OD-6 does not cure this.
4. **The public boundary is directionally strong but not buildable as written.** The definer has no grants for F21/F22/F16/F17/F18; F22 lacks the buffer/end-time/counter/branch/schedule algebra; the idempotency race is misanalysed; the notification tables are schema-incompatible.
5. **The rollout plan would break tenant traffic.** Slice 1 replaces `current_*` getters while the app still writes GUCs, contradicting its own "additive" claim and 0.8C's Slice 1.
6. **The test matrix would not catch the worst failure.** NT-A9 tests the public principal, not runtime; no test asserts runtime cannot execute F2/F7/F8 or `SELECT auth_sessions`. The suite could pass while O2 remains violated.

The external blockers (OD-5, OD-8, OD-9) are real, but they are **not** the reason for this verdict. The reason is that the design itself does not implement three recorded Class A decisions and is not implementable in its F21/F22/F16-F18 detail.

### 13.2 What would change the verdict

The verdict can move to `READY WITH EXPLICITLY LISTED OWNER DECISIONS` only when:

- O2 and O3 compliance is written into the slice design (or the owner records explicit amendments);
- `D-Q5` is restored or explicitly amended;
- O5 TTL/nonce and O8 cutover are aligned or amended;
- the definer grant plan and F22 write algebra are specified;
- the idempotency race and notification schema issues are closed;
- Slice 1 no longer replaces the getters before the app switch;
- the NT matrix adds runtime-principal O2 assertions and a concurrent idempotency test.

It can move to `READY FOR OWNER AUTHORIZATION` only after those corrections **and** OD-5 is closed with the DB evidence in §10.

### 13.3 Stop condition

**STOP.** Phase 1 remains unauthorized and unstarted. No implementation, database connection, migration, test, role/grant change, credential change, deployment, commit or push is authorized by this document. The tracker receives a factual Phase 0.9C entry only.

---

*End of independent gate.*
