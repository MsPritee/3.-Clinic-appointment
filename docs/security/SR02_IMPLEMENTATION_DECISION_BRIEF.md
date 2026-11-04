# SR-02 — Implementation Decision Brief

**Status:** Decision brief only. **NOTHING IMPLEMENTED.**
**Date:** 2026-10-31
**Source document:** `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md`
**Current Alembic head:** `d9c2e4b17f60`
**Gate:** G2 remains **`PARTIAL`**.
**Audience:** project owner, security reviewer, platform owner.

---

## 0. Read this first

The investigation found one root cause: **the database treats a caller-settable PostgreSQL
setting as identity.** Fixing it needs a schema addition (`app_private`), new database
functions, and a credential split. None of that is authorised yet.

This brief converts the architecture document into:

1. a recommended answer to each open question, with the security and operational trade-offs;
2. a plain-language explanation of the proposed design;
3. a Phase 0 breakdown with proposed SQL (**not executed**);
4. the concrete blockers that will stop implementation;
5. the tests that must pass before G2 can move.

**Phase 0 is containment, not the SR-02 fix.** After Phase 0, a runtime SQL caller can still
read another clinic's tenant rows by setting `app.current_clinic_id`. Only Phase 1 closes that.

### 0.1 Decision checklist

| # | Decision | Recommendation | Owner decision? | Blocks |
|---|---|---|---|---|
| Q1 | New `app_private` schema/table + definer functions | **Approve the design now; implement in Phase 1** | **Yes** (schema) | Phase 1 |
| Q2 | New LOGIN roles/DSNs (`auth`, `platform`, `worker`) | **Platform now; auth (F1 only) now; worker Phase 3** | **Yes** (roles/secrets/deploy) | 0.2, 0.3, 0.6 |
| Q3 | Phase 1 proof: `auth_sessions.id` or dedicated token | **Dedicated 256-bit hashed context token; `sid` is interim only** | **Yes** (schema/token semantics) | Phase 1 |
| Q4 | Role-aware policies | **Staff see clinic-wide; patient sees self only** (matrix in §1) | **Yes** (product + security) | Phase 2 |
| Q5 | Public routes | **Definer projections only; no anonymous tenant context** | **Yes** (product: which fields are public) | Phase 3 |
| Q6 | Connection pooling mode | **Session or transaction pooling; never statement pooling** | **Confirm** (platform/infra) | Deployment |
| Q7 | Token cutover | **Force re-login within one 15-minute access-token TTL; no permanent fallback** | **Yes** (product/comms) | Rollout |
| Q8 | Legacy GUC names | **Keep the function names; stop reading/writing the GUCs; grep gate** | **No** — delegated to Architecture | Cleanup |
| Q9 | Auth session/token function ownership | **Owned by `clinicflow_definer`; `EXECUTE` only to `clinicflow_auth`** | **Yes** (new definer surface) | 0.6 |
| Q10 | `FORCE RLS` in the same release | **Defer to Stage 5** | **Yes** (architecture) | Phase 4 |

### 0.2 What is being asked of the owner

- **Now:** approve or reject Q1–Q10, and approve or reject the Phase 0 scope in §3.
- **Not now:** Phase 1 implementation, any migration, any role/grant/policy change, any
  application edit.

Every SQL block in this brief is labelled **PROPOSED — NOT EXECUTED**. None of it was run.

---

## 1. Answers to Q1–Q10

### Q1 — Approve a new `app_private` schema/table and definer functions?

**Recommended answer:** **Approve the design direction now; authorise implementation only as
the Phase 1 slice, after Phase 0 containment is live.** The schema itself is small: one
protected schema, one table, five getters, three setters, one cleanup function.

**Reasoning:** The current getters (`app.current_user_id()`, `app.current_clinic_id()`) are
plain decoders of caller-set strings. No amount of policy rewriting can make a caller-set
string trustworthy. The only durable fix is to store the verified identity where the caller
cannot write it and have the getters read that store. Keeping the getter names and signatures
means all 30 existing policies continue to work unchanged.

**Security implications:** Closes the root cause for identity and tenant context. Adds one
new high-value object: a bug in a definer setter/getter is a total compromise, so the function
bodies must stay minimal, pinned (`SET search_path = pg_catalog, public, app_private`), fully
schema-qualified, and independently reviewed. The context table must have no runtime grants.

**Operational implications:** One extra round trip per transaction, one new schema and table,
a sweep job for expired rows, and a new failure mode (setter unavailable → fail closed). It is
compatible with the existing `RLSSession.after_begin` hook and with a single connection pool.

**Project-owner decision required:** **Yes.** This is the only item that changes the schema
and creates a new trust anchor. It can be approved in principle without approving a date.

---

### Q2 — Approve new LOGIN roles and DSNs (`clinicflow_auth`, `clinicflow_platform`, `clinicflow_worker`)?

**Recommended answer:** **Split in three:**

| Role | Recommend | Why |
|---|---|---|
| `clinicflow_platform` | **Yes, Phase 0** | Removes F12–F15 from the tenant credential. Highest benefit, lowest blast radius. |
| `clinicflow_auth` | **Yes, Phase 0, but minimal scope: `EXECUTE` on F1 only** | Removes the password-hash oracle from the tenant credential without requiring new policies (see §4, B2/B3). |
| `clinicflow_worker` | **Not now — Phase 3** | The worker is currently inert under RLS and needs claim/sweep functions (F19), not a credential swap. |

**Reasoning:** A single credential that can serve tenant CRUD, read password hashes, and call
platform functions is the reason one leaked DSN is a full compromise. The platform split is a
pure win. A full "auth role" is **not** a pure win: the login response needs profile and
membership reads, and all 30 policies are `TO clinicflow_app`, so a new role sees nothing
unless it is added to policies or inherits the app role (which re-inherits all tenant DML).
The minimal F1-only auth role avoids that trap.

**Security implications:** The tenant runtime credential loses the password-hash oracle and the
platform functions. It still has tenant DML and auth-session insert until 0.6. The auth
credential becomes a high-value login-only credential; it must live in a separate secret, be
network-restricted, and never be used by tenant routes.

**Operational implications:** Two (then three) DSNs, three secrets, three pool configurations,
rotation runbooks, and a deploy order (roles/grants first, config second, route switch third).
Connection-pool count grows; size each pool deliberately.

**Project-owner decision required:** **Yes** (infrastructure/secrets). Security can define the
grants; the owner must approve new credentials and deployment changes.

---

### Q3 — Phase 1 proof: `auth_sessions.id` (no schema change) or a dedicated 256-bit `context_token_hash`?

**Recommended answer:** **Dedicated 256-bit context token, stored only as a SHA-256 hash,
issued at login, rotated on refresh, revoked with the session.** Use `sid` only as an interim
if a phased rollout needs it, and never as the final design.

**Reasoning:** A session UUID is an identifier, not a secret. It appears in database rows,
diagnostics, and any future admin view; if it leaks, it becomes a bearer credential. A
dedicated random secret with hash-at-rest gives the database a value it can verify without
storing a usable copy. It also lets the DB distinguish "this token was issued to this session"
from "this row exists".

**Security implications:** Better theft resistance and cleaner revocation (delete/rotate the
hash, not just the row). The access token still carries the proof, so a stolen access token is
still a session — this design does not make tokens sender-constrained. Do not log the token or
its hash. Do not put it in URLs.

**Operational implications:** One column (or one small table), one extra secret in the access
token payload, rotation on refresh, and a cutover that invalidates old tokens. The DB lookup is
an indexed equality check; cost is negligible.

**Project-owner decision required:** **Yes.** It changes the token contract and the schema.
The interim `sid` option is cheaper but weaker; do not ship it as the final answer.

---

### Q4 — Role-aware policies: which roles may use clinic-wide context?

**Recommended answer:** **Adopt this matrix, then encode it in Phase 2:**

| Membership role | Context kind | Clinic-wide read | Clinic-wide write | Notes |
|---|---|---|---|---|
| `clinic_admin` | clinic | Yes | Yes (tenant tables + memberships) | Current behaviour, but only through a verified context |
| `receptionist` | clinic | Yes (patients, appointments, billing, queue) | Yes for front-desk tables | No settings, no membership role changes |
| `doctor` | clinic | Yes for clinical tables; scoped where the product requires | Own appointments/notes only | Needs a product decision on "all patients vs assigned patients" |
| `patient` | patient-scoped | **No** | Own profile/booking only | A patient membership is still a tenant membership today |
| platform admin | platform | Aggregates only (F13/F14) | Clinic status only (F15) | No tenant rows |

**Reasoning:** Today 17 of 30 policies require only a clinic id. Any patient who can establish
clinic context can read clinic-wide rows through direct SQL. The application's `require_roles`
is not a database boundary. A patient-scoped context is the minimum honest fix.

**Security implications:** Without this, the trusted-context work still leaves a
patient-to-clinic escalation. With it, policies must be written and tested per table; a wrong
predicate can break legitimate doctor/receptionist flows or silently broaden access.

**Operational implications:** Phase 2 is the largest test surface in the programme: every
endpoint × every role × allow/deny. It needs a staged rollout and a feature flag for
patient-scoped context.

**Project-owner decision required:** **Yes — product decision** (especially "doctor sees all
clinic patients or only assigned patients"). Security can propose the matrix; the owner must
accept the product behaviour.

---

### Q5 — Public routes: definer projections or a public role/context?

**Recommended answer:** **Keep and extend the definer projections.** Do not set tenant context
for anonymous reads. Move the remaining public child data (branches, services, doctors,
settings) behind projection functions or column-limited views.

**Reasoning:** `get_public_clinic()` currently resolves an active slug through
`app.public_clinic_profile` and then sets `app.current_clinic_id` so the handler can read
`clinic_settings`, branches, services and doctors under tenant policies. That makes the
anonymous path depend on the same forgeable clinic GUC and exposes non-public columns to any
runtime SQL caller. A projection returns exactly the public shape.

**Security implications:** Removes anonymous dependence on tenant context, prevents accidental
exposure of internal columns, and gives a single reviewable list of public fields. The definer
functions become the public contract, so their column lists and grants need tests.

**Operational implications:** A small amount of SQL per projection; cache-friendly; no new
role. If projections grow unwieldy, a dedicated public role with column grants is the fallback,
but that is a bigger policy change.

**Project-owner decision required:** **Yes — product** must confirm the public field list per
page (clinic profile, directory, booking). Security signs off on the projections.

---

### Q6 — PgBouncer mode: confirm session/transaction pooling; statement pooling unsupported

**Recommended answer:** **Session or transaction pooling only. Add a startup/deploy check that
rejects statement pooling.**

**Reasoning:** The design keys context by `(pg_backend_pid(), nonce)`. The setter and the
getter must run on the same server backend. Session pooling keeps the backend for the client
session; transaction pooling keeps it for the transaction, which is enough because the setter
and every query run inside the transaction. Statement pooling can move the next statement to a
different backend, so the getter would see no row and fail closed (or, worse, a stale row if
the nonce were reused — it is not).

**Security implications:** Fail-closed is acceptable, but silent 0-row responses would look
like data loss. A misconfiguration must be detected at deploy, not in production.

**Operational implications:** Confirm the production proxy mode, the pool sizes, and the
`pg_backend_pid()` behaviour. Document the restriction in the runbook.

**Project-owner decision required:** **Confirm with the platform/infra owner.** This is a
fact-finding decision, not a design choice.

---

### Q7 — Access-token cutover: force re-login or dual-accept?

**Recommended answer:** **Force re-login. Dual-accept for at most one access-token lifetime
(15 minutes); no indefinite fallback.**

**Reasoning:** Tokens without a context proof cannot be upgraded server-side without a refresh
token. A long dual-accept window leaves the old GUC path reachable, which defeats the purpose.
A 15-minute window covers clock skew and in-flight requests without keeping the hole open.

**Security implications:** A permanent fallback is a permanent vulnerability. Short dual-accept
is acceptable only if it requires a valid refresh token to obtain a new proof-bearing token.

**Operational implications:** All users sign in again at cutover; support load; coordinated
release notes; a metric for "old token rejected" during the window.

**Project-owner decision required:** **Yes** (user-facing cutover and communications).

---

### Q8 — Keep the legacy `app.current_*` GUC names, or remove the writes entirely?

**Recommended answer:** **Keep the function names (all policies depend on them); remove every
read of the legacy GUCs and every production write of `app.current_user_id` /
`app.current_clinic_id`. Add a CI grep gate.**

**Reasoning:** Keeping the names avoids rewriting 30 policies and keeps this a contained
change. Keeping the GUC reads keeps the vulnerability. The two must be separated: names stay,
values move to the protected table.

**Security implications:** A leftover `set_config('app.current_user_id', ...)` is harmless only
if no getter reads it; a leftover getter read is fatal. The grep gate must cover application
code and migrations.

**Operational implications:** The test harness currently sets the GUCs directly
(`tests/test_request_context.py`, `_set_context` helpers). Those helpers must be replaced or
the tests will pass for the wrong reason.

**Project-owner decision required:** **No** — delegated to Architecture/Security. Record the
decision so the cleanup is not reopened.

---

### Q9 — How are auth-session/token creation functions owned and granted?

**Recommended answer:** **Owned by `clinicflow_definer`; `REVOKE ALL ... FROM PUBLIC`;
`GRANT EXECUTE` only to `clinicflow_auth`; `SET search_path = pg_catalog, public`; no dynamic
SQL; independent review. Never grant them to `clinicflow_app`/runtime.**

**Reasoning:** Session creation is the account-takeover primitive. A function that accepts a
user id is **not** an authenticator; it is only safe if the credential that can call it is
already trusted with login. That is why ownership alone is not enough: the grant must be
exclusive to the auth role.

**Security implications:** Closes session injection for the tenant credential. An attacker who
holds the auth credential can still issue sessions for any user — treat that credential as
equivalent to account takeover. It must be login-only, network-restricted, rotated, and
monitored.

**Operational implications:** One new function, one grant, one auth DSN, and a deploy order
that moves login's session creation before the runtime `INSERT` is revoked. This is the
highest-risk Phase 0 step.

**Project-owner decision required:** **Yes — security sign-off** for the new definer surface
and the auth credential's handling.

---

### Q10 — Is `FORCE RLS` (Stage 5) in scope for the same release?

**Recommended answer:** **No. Defer to Stage 5, after Phase 1/2 are stable.**

**Reasoning:** `FORCE ROW LEVEL SECURITY` makes table owners subject to policies. The
`clinicflow_definer` role has `BYPASSRLS`, so definer functions are unaffected, but the
migration/admin role and any owner-run tooling would change behaviour. It is a broad,
hard-to-test change that does not fix the GUC forgery.

**Security implications:** Defense in depth against owner-context mistakes; not a substitute
for trusted context. Needs a reviewed exception list for definer-owned tables.

**Operational implications:** Migration/seed/maintenance scripts must run as a role with an
explicit policy or `BYPASSRLS`; backup/restore and support procedures need review.

**Project-owner decision required:** **Yes — architecture**, but it is not urgent and should
not gate Phase 1.

### 1.1 Q1–Q10 at a glance

| # | Recommended | Owner? | Cost | Residual after the decision |
|---|---|---|---|---|
| Q1 | Approve design; implement Phase 1 | Yes | Medium–High | Definer bug = total; app compromise = total |
| Q2 | Platform now, F1-auth now, worker later | Yes | Medium | Auth credential = account takeover if stolen |
| Q3 | Dedicated 256-bit hashed token | Yes | Medium | Stolen token = session; no sender constraint |
| Q4 | Staff-wide vs patient-scoped matrix | Yes | High | Product behaviour change; test matrix |
| Q5 | Definer projections | Yes | Low–Medium | Public field list must be reviewed |
| Q6 | Session/transaction pooling only | Confirm | Low | Statement pooling = fail closed |
| Q7 | Force re-login, 15-min dual-accept | Yes | Low | Support load at cutover |
| Q8 | Keep names, remove GUC reads/writes | No | Low | Test helpers must change |
| Q9 | Definer-owned, auth-only EXECUTE | Yes | Medium | Auth credential is high-value |
| Q10 | Defer FORCE RLS | Yes | Low now | Owners still bypass until Stage 5 |

---

## 2. The recommended architecture, in plain language

### 2.1 The problem in one analogy

Today the database is a hotel that gives anyone a room key if they write the room number on a
form. The form is `app.current_user_id`. The hotel never checks who filled it in.

The fix is a **front desk**: you show a claim ticket (a session proof), the desk checks it
against its own records, and only then writes your room number into a ledger that guests
cannot edit. The ledger is the protected context table; the claim ticket is the session proof;
the room number is the user/clinic id.

### 2.2 The three pieces

| Piece | What it is | Who can write it | Who can read it |
|---|---|---|---|
| **Session proof** | A random secret issued at login, stored as a SHA-256 hash in `auth_sessions` (Phase 1: dedicated `context_token_hash`; interim: session id) | Only the auth path (definer function) | The definer verifier and the auth role |
| **Context ledger** | `app_private.request_context`, one row per active request, keyed by `(pg_backend_pid(), nonce)` | Only definer setters, after they verify the proof and the membership | Only definer getters (and the owner) |
| **Nonce** | A random transaction-local value `app.context_nonce` | The application (it is only a lookup key) | Anyone; it is not an authority |

The nonce is deliberately **not** a secret. Setting it to a random value returns `NULL`
(fail closed). Setting it to the application's value is useless without the matching row, and
the row only exists after a verified proof.

### 2.3 How the backend proves identity

1. At login, the app verifies the password **in Python** against the hash returned by F1.
2. On success, the app creates a session and issues:
   - a short-lived access token (15 minutes) carrying `sub` and a context proof (`ctx`);
   - an `HttpOnly` refresh cookie with rotation and reuse detection.
3. The database stores only the hash of the proof. It never sees the raw token.
4. On each request, the app verifies the JWT signature, expiry and type, extracts `sub` and
   `ctx`, and calls `app.begin_request_context(ctx, nonce)`.
5. The definer function hashes `ctx`, finds a live `auth_sessions` row, checks `revoked_at`,
   `expires_at`, and `users.is_active`, then writes the user into the ledger and returns it.
6. The app treats the **returned** user id as authoritative. If it differs from the JWT `sub`,
   the request is rejected.

The database never accepts "I am user X". It accepts "here is a proof", and it decides which
user that proof belongs to.

### 2.4 How clinic membership is validated

1. The URL clinic id is untrusted. The app keeps its existing `resolve_clinic()` check for a
   fast, well-worded 403.
2. Then it calls `app.begin_clinic_context(clinic_id, nonce)`.
3. The definer function reads the ledger row for `(pg_backend_pid(), nonce)`, requires a live
   user, and checks an **active** `clinic_memberships` row for that user and clinic, plus an
   **active** clinic.
4. It writes `clinic_id`, `membership_role`, `patient_id` and `doctor_id` into the same row.
5. A patient gets a patient-scoped context (Phase 2), so a clinic-wide table has no predicate
   that matches.

The app no longer "sets the clinic"; it asks the database to validate and record it.

### 2.5 How the database verifies the context

- The setters are `SECURITY DEFINER`, owned by `clinicflow_definer`, with a pinned
  `search_path` and no dynamic SQL.
- The ledger lives in `app_private`, which has **no** `USAGE` or table grants for
  `clinicflow_app` or `clinicflow_rls_runtime`.
- `app.current_user_id()` / `app.current_clinic_id()` keep their names and signatures, but
  their bodies read the ledger by `(pg_backend_pid(), current_setting('app.context_nonce', true))`
  and **never** read `app.current_user_id` / `app.current_clinic_id`.
- Missing row, expired row, wrong nonce, wrong backend → `NULL` → policies match nothing.

A forged legacy GUC is now just an unused string.

### 2.6 How RLS policies consume the verified context

The 30 policies are unchanged. They still call:

```sql
clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL
user_id   = app.current_user_id()  AND app.current_user_id()  IS NOT NULL
```

The difference is what those functions return. Because the functions now read the verified
ledger, every existing policy inherits the new guarantee. Phase 2 adds new predicates
(`current_membership_role()`, `current_patient_id()`) for role-aware tables; that is a policy
change, not a getter change.

### 2.7 Connection pooling and transaction rollback

- One HTTP request gets one SQLAlchemy `Session` and one pooled connection.
- `RLSSession.after_begin` runs at the start of every transaction. It stores the nonce in
  `session.info`, sets `app.context_nonce` transaction-locally, and calls the setters.
- The ledger row is written **in the request transaction**. If the request rolls back, the row
  rolls back too. That is fail-closed: a failed transaction leaves no trusted context behind.
- After a mid-request `commit()`, the transaction-local nonce is cleared. The next
  `after_begin` re-applies the nonce and re-establishes the ledger row from the same proof.
  Routes that commit early keep working.
- At request end, `app.end_request_context(nonce)` deletes the row (best effort), then the
  session rolls back and closes. If the delete fails, the TTL and the nonce uniqueness make the
  row unreachable; a sweep removes expired rows.
- A pooled connection returning to the pool has no nonce and no ledger row it can address. The
  next request gets a new nonce; the old row cannot be selected by it.
- **Transaction pooling** works because setter and getter are in the same transaction.
  **Statement pooling** does not, and must be rejected at deploy.

### 2.8 Request diagram

```text
 Browser
   │  Authorization: Bearer <access token: sub, ctx>
   │  Cookie: clinicflow_refresh (rotating)
   ▼
 FastAPI
   │ 1. verify JWT signature / exp / type
   │ 2. nonce = 128-bit random
   │ 3. set_config('app.context_nonce', nonce, true)
   ▼
 PostgreSQL — runtime role
   │ 4. SELECT app.begin_request_context(ctx, nonce)
   │      SECURITY DEFINER, owner clinicflow_definer
   │      ├─ sha256(ctx) → auth_sessions (not revoked, not expired)
   │      ├─ users.is_active
   │      └─ INSERT app_private.request_context(pg_backend_pid(), nonce, user_id, ...)
   │ 5. SELECT app.begin_clinic_context(:clinic_id, nonce)
   │      ├─ read context row for (pg_backend_pid(), nonce)
   │      ├─ active clinic_memberships + active clinics
   │      └─ UPDATE row: clinic_id, role, patient_id, doctor_id
   │ 6. SELECT ... FROM patients ...
   │      └─ RLS policy → app.current_clinic_id()
   │           └─ SECURITY DEFINER getter reads request_context
   │                by (pg_backend_pid(), app.context_nonce)
   ▼
 Tenant rows (only the verified tenant)

 Attacker — direct SQL with the runtime credential
   │ SET app.current_user_id = '<victim>'
   │ SET app.current_clinic_id = '<victim clinic>'
   │ SELECT ... FROM patients
   ▼
   0 rows. The getters ignore those settings; app_private has no grant;
   the setters require a proof the attacker does not have.
```

### 2.9 Invariants that must hold

1. A context setter accepts a **proof**, never an identity.
2. No getter reads a legacy identity GUC.
3. The ledger has no runtime grant (no `USAGE` on the schema, no table privilege).
4. The nonce is transaction-local, random per transaction, and never logged.
5. The ledger row is written and read in the same backend and transaction.
6. Missing/expired/wrong context → `NULL` → zero rows, never a fallback.
7. The app uses the **DB-returned** user id, not the JWT `sub`, as authoritative.
8. The auth credential is login-only and never used by tenant routes.

---

## 3. Phase 0 breakdown

### 3.1 What Phase 0 is and is not

| Is | Is not |
|---|---|
| Containment of the platform, password-hash, session-injection and guard-flag blast radii | A fix for tenant clinic forgery |
| Reversible, small, independently testable changes | A schema migration for the context store |
| A prerequisite for Phase 1 | A reason to claim G2 is closed |

After Phase 0, this still works for a runtime SQL caller and must be documented as residual:

```sql
SET app.current_clinic_id = '<any clinic>';
SELECT * FROM patients;   -- still returns that clinic's rows
```

### 3.2 Phase 0 operations

| Item | Current state | Proposed change | Dependencies | Risk | Rollback |
|---|---|---|---|---|---|
| **0.0 Pre-flight** | No captured baseline in the change record | Read-only catalog capture: role attributes, function ACLs, policy list, counts, head | None | None (read-only) | N/A |
| **0.1 SR-02a + R14** | `audit_isolation` reads `platform_admins` as the caller; `WITH CHECK` second branch has no clinic constraint; `platform_admins` SELECT granted; `platform_admin_read_self` policy exists | Replace the policy with a **clinic-only** predicate (both `USING` and `WITH CHECK`); `REVOKE SELECT ON platform_admins`; drop `platform_admin_read_self` | 0.0 | **Medium**: a null-clinic audit write would fail; every app call site passes a clinic id today, and F15 writes as definer | Recreate the old policy and re-grant SELECT (restores the oracle — emergency only) |
| **0.2 Platform credential** | F12–F15 executable by runtime; platform routes use the runtime DSN; F11 reports admin status from the GUC | Create `clinicflow_platform`; grant F12–F15; add `DATABASE_PLATFORM_URL`; move `/platform/*`; revoke F12–F15 from `clinicflow_app`; **keep F11 on runtime** for `/auth/me` | 0.1 (audit no longer reads `platform_admins`/F11) | **Medium**: a missing DSN breaks `/platform/*`; F11 still forgeable but advisory only | Re-grant F12–F15 to `clinicflow_app`; revert config; platform routes fall back to runtime DSN |
| **0.3 Auth credential (minimal)** | F1 executable by runtime and returns `password_hash` for any email | Create `clinicflow_auth` with `USAGE` on `app` + `EXECUTE` on F1 only; add `DATABASE_AUTH_URL`; login calls F1 on a short-lived auth session, then continues on runtime; revoke F1 from `clinicflow_app` | 0.0 | **Medium**: login now needs two sessions; auth DSN outage fails login (fail closed); auth credential is a hash oracle if stolen | Re-grant F1 to `clinicflow_app`; remove auth DSN |
| **0.4 Runtime-role hardening** | `clinicflow_rls_runtime` has `CREATEROLE`, `CREATEDB`; `NOINHERIT`; no schema CREATE | `NOCREATEROLE`, `NOCREATEDB`, `NOSUPERUSER`, `NOBYPASSRLS`; verify no `CREATE` on `public`/`app`; leave `INHERIT` as-is (membership already inherits) | 0.0 | **Low**: test bootstrap uses the admin DSN | Re-grant the attributes (not recommended) |
| **0.5 Guard-GUC removal (interim)** | `app.allow_user_security_update='on'` bypasses the guard trigger for any caller | Gate the flag on `session_user = 'clinicflow_auth'` as well as the GUC; keep the definer branch and the superuser/BYPASSRLS branch; target Phase 1 replaces the flag with a ledger field | 0.3 (auth role exists); 0.6 for the session path | **Low–Medium**: reset/verify/resend are already broken under RLS; this does not regress a working flow | Restore the old trigger body |
| **0.6 Auth-session DML revocation** | Runtime has `INSERT, UPDATE` on `auth_sessions`; login inserts via ORM; `register`/reset also insert | Add `app.auth_create_session(...)` (definer, auth-only); move login's session creation to the auth DSN; `REVOKE INSERT, UPDATE ON auth_sessions` from `clinicflow_app`. **Do not revoke `auth_tokens` yet** (see B4) | 0.3, Q9 | **High**: if the function or DSN is wrong, login fails for everyone; deploy function → switch login → revoke, in that order | Re-grant `INSERT, UPDATE` on `auth_sessions`; switch login back to ORM |
| **0.7 Negative tests** | No runtime-credential tests for F1/F12–F15/guard/insert | Add the DB-level and HTTP-level negative tests in §5; run sequentially against the disposable DB | 0.1–0.6 | **Low** | Tests only; remove or mark skip |
| **0.8 Documentation and residual** | SR-02 status is "investigation only" | Record what Phase 0 closes and what it does not; add the grep gate for `current_setting('app.current_user_id')` in production code | 0.7 | **Low** | Docs only |

### 3.3 Recommended execution order

1. **0.0** baseline (read-only).
2. **0.4** role hardening (independent, lowest risk).
3. **0.1** audit/R14 (independent, unblocks 0.2).
4. **0.2** platform split (deploy config + routes, then revoke).
5. **0.3** F1-only auth split (deploy config + login change, then revoke).
6. **0.6** session-creation function + revoke (highest risk; function → login switch → revoke → test).
7. **0.5** guard gate (after the auth principal exists).
8. **0.7 / 0.8** tests and records.

Do not bundle 0.2, 0.3 and 0.6 into one migration/deploy. Each must be independently
reversible and independently tested.

### 3.4 Proposed SQL

> **All statements below are PROPOSED and have NOT been executed.** They are shown so a human
> reviewer can approve or reject the exact text. Placeholders (`:'...'`) must be supplied by
> the deployment secret store, never committed.

#### 3.4.1 0.0 Pre-flight (read-only)

```sql
-- PROPOSED — NOT EXECUTED. Read-only baseline.
SELECT rolname, rolsuper, rolbypassrls, rolcanlogin, rolcreaterole, rolcreatedb, rolinherit
FROM pg_catalog.pg_roles
WHERE rolname IN ('clinicflow_app','clinicflow_rls_runtime','clinicflow_definer');

SELECT r.rolname AS member, g.rolname AS granted_role, m.inherit_option, m.admin_option
FROM pg_catalog.pg_auth_members m
JOIN pg_catalog.pg_roles r ON r.oid = m.member
JOIN pg_catalog.pg_roles g ON g.oid = m.roleid
WHERE r.rolname IN ('clinicflow_rls_runtime','clinicflow_app');

SELECT p.proname, pg_catalog.pg_get_userbyid(p.proowner) AS owner,
       p.prosecdef, p.proconfig,
       has_function_privilege('clinicflow_rls_runtime', p.oid, 'EXECUTE') AS runtime_exec,
       has_function_privilege('clinicflow_app', p.oid, 'EXECUTE') AS app_exec
FROM pg_catalog.pg_proc p
JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'app'
ORDER BY p.proname;

SELECT tablename, policyname, cmd, roles
FROM pg_catalog.pg_policies
WHERE schemaname = 'public'
ORDER BY tablename, policyname;

SELECT table_name, string_agg(privilege_type, ', ' ORDER BY privilege_type) AS privileges
FROM information_schema.role_table_grants
WHERE grantee = 'clinicflow_app' AND table_schema = 'public'
GROUP BY table_name ORDER BY table_name;

SELECT version_num FROM public.alembic_version;
```

Expected baseline: head `d9c2e4b17f60`, 30 policies, 26 RLS tables, 0 forced, runtime
`CREATEROLE=true`, `CREATEDB=true`, F1 executable by runtime.

#### 3.4.2 0.1 SR-02a + R14

```sql
-- PROPOSED — NOT EXECUTED.
-- Replaces the caller-side platform_admins read. The platform branch is removed
-- entirely so that 0.2 can revoke F11-F15 without breaking audit writes.
-- Deliberately clinic-only: every current app audit write passes a clinic id,
-- and F15 writes as the definer. A "null clinic + self" branch would WIDEN insert
-- ability to any authenticated caller, so it is not used.
DROP POLICY IF EXISTS audit_isolation ON public.audit_logs;

CREATE POLICY audit_isolation ON public.audit_logs
    FOR ALL
    TO clinicflow_app
    USING (
        clinic_id = app.current_clinic_id()
        AND app.current_clinic_id() IS NOT NULL
    )
    WITH CHECK (
        clinic_id = app.current_clinic_id()
        AND app.current_clinic_id() IS NOT NULL
    );

-- R14: no caller-side platform admin reads.
REVOKE SELECT ON public.platform_admins FROM clinicflow_app;
DROP POLICY IF EXISTS platform_admin_read_self ON public.platform_admins;
```

Expected after 0.1: policy count **29** (30 − 1 dropped), not 30. Record this approved change.

#### 3.4.3 0.2 Platform credential

```sql
-- PROPOSED — NOT EXECUTED.
-- The password is supplied at deploy time and stored only in the secret manager.
CREATE ROLE clinicflow_platform LOGIN PASSWORD :'platform_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

GRANT USAGE ON SCHEMA app TO clinicflow_platform;

GRANT EXECUTE ON FUNCTION app.assert_platform_admin() TO clinicflow_platform;
GRANT EXECUTE ON FUNCTION app.platform_clinic_overview(timestamptz) TO clinicflow_platform;
GRANT EXECUTE ON FUNCTION app.platform_stats(timestamptz) TO clinicflow_platform;
GRANT EXECUTE ON FUNCTION app.platform_set_clinic_status(uuid, text, text) TO clinicflow_platform;

-- The tenant credential loses the platform functions.
REVOKE EXECUTE ON FUNCTION app.assert_platform_admin() FROM clinicflow_app;
REVOKE EXECUTE ON FUNCTION app.platform_clinic_overview(timestamptz) FROM clinicflow_app;
REVOKE EXECUTE ON FUNCTION app.platform_stats(timestamptz) FROM clinicflow_app;
REVOKE EXECUTE ON FUNCTION app.platform_set_clinic_status(uuid, text, text) FROM clinicflow_app;

-- Deliberately NOT revoked: app.is_platform_admin() (F11). It is read-only and
-- feeds the /auth/me UI flag. It is NOT an authorization boundary.
```

Application/deployment (not SQL): add `DATABASE_PLATFORM_URL`; create a platform engine; route
`get_platform_admin` and `/platform/*` through it; deploy config before revoking.

#### 3.4.4 0.3 Auth credential (F1 only)

```sql
-- PROPOSED — NOT EXECUTED.
CREATE ROLE clinicflow_auth LOGIN PASSWORD :'auth_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

GRANT USAGE ON SCHEMA app TO clinicflow_auth;
GRANT EXECUTE ON FUNCTION app.auth_credential_for_login(text) TO clinicflow_auth;

-- The tenant credential can no longer read password hashes.
REVOKE EXECUTE ON FUNCTION app.auth_credential_for_login(text) FROM clinicflow_app;
```

Notes:
- `clinicflow_auth` is **not** a member of `clinicflow_app` and gets **no table grants**.
- F1 is `SECURITY DEFINER`, so it reads `users` as the definer; no policy change is needed.
- Application: `authenticate()` performs the F1 call on a short-lived auth session/engine, then
  closes it and continues on the runtime session for F2, `user_by_id`, session creation and the
  response.
- Do **not** move `build_auth_response()` to the auth role: it reads memberships, clinics,
  doctors and patients, and the policies are `TO clinicflow_app` (see §4, B3).

#### 3.4.5 0.4 Runtime-role hardening

```sql
-- PROPOSED — NOT EXECUTED.
ALTER ROLE clinicflow_rls_runtime NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS;

-- Verify, do not assume:
SELECT has_schema_privilege('clinicflow_rls_runtime','public','CREATE') AS can_create_public,
       has_schema_privilege('clinicflow_rls_runtime','app','CREATE')    AS can_create_app,
       has_function_privilege('clinicflow_rls_runtime',
           'app.auth_credential_for_login(text)','EXECUTE')             AS can_read_hashes;

-- Leave rolinherit as-is: the runtime inherits clinicflow_app through the
-- membership's inherit_option. Re-test before changing either attribute.
```

#### 3.4.6 0.5 Guard trigger (interim principal gate)

```sql
-- PROPOSED — NOT EXECUTED.
-- Interim: the application flag only works for the auth login role.
-- Target (Phase 1): replace with app.current_security_update_allowed() from the
-- protected context row.
CREATE OR REPLACE FUNCTION app.guard_user_security_columns()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
    IF current_user = 'clinicflow_definer' THEN
        IF NEW.id IS DISTINCT FROM OLD.id
            OR NEW.email IS DISTINCT FROM OLD.email
            OR NEW.is_active IS DISTINCT FROM OLD.is_active
        THEN
            RAISE EXCEPTION 'Changing security-sensitive user columns is not permitted'
                USING ERRCODE = '42501',
                      HINT = 'Use a reviewed authentication/administration flow.';
        END IF;
        RETURN NEW;
    END IF;

    IF (
        SELECT r.rolsuper OR r.rolbypassrls
        FROM pg_catalog.pg_roles r
        WHERE r.rolname = current_user
    ) THEN
        RETURN NEW;
    END IF;

    IF coalesce(current_setting('app.allow_user_security_update', true), '') = 'on'
       AND session_user = 'clinicflow_auth' THEN
        RETURN NEW;
    END IF;

    IF NEW.id IS DISTINCT FROM OLD.id
        OR NEW.email IS DISTINCT FROM OLD.email
        OR NEW.password_hash IS DISTINCT FROM OLD.password_hash
        OR NEW.is_active IS DISTINCT FROM OLD.is_active
        OR NEW.is_verified IS DISTINCT FROM OLD.is_verified
        OR NEW.last_login_at IS DISTINCT FROM OLD.last_login_at
    THEN
        RAISE EXCEPTION 'Changing security-sensitive user columns is not permitted'
            USING ERRCODE = '42501',
                  HINT = 'Use a reviewed authentication/administration flow.';
    END IF;

    RETURN NEW;
END;
$$;
```

`session_user` is the login role and does not change inside a definer function, so a runtime
SQL caller cannot satisfy the gate by setting the GUC.

#### 3.4.7 0.6 Auth-session creation function and revoke

```sql
-- PROPOSED — NOT EXECUTED.
-- WARNING: this function accepts a user id. It is NOT an authenticator. It is
-- safe only because EXECUTE is exclusive to the auth login role and the tenant
-- runtime role cannot call it. Grant it to clinicflow_auth only, never to
-- clinicflow_app / clinicflow_rls_runtime.
CREATE OR REPLACE FUNCTION app.auth_create_session(
    p_user_id uuid,
    p_token_hash text,
    p_expires_at timestamptz,
    p_user_agent text,
    p_ip text
) RETURNS uuid
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
    INSERT INTO public.auth_sessions (
        id, user_id, token_hash, expires_at, user_agent, ip_address, created_at
    )
    SELECT pg_catalog.gen_random_uuid(),
           u.id,
           p_token_hash,
           p_expires_at,
           NULLIF(pg_catalog.left(p_user_agent, 512), ''),
           NULLIF(pg_catalog.left(p_ip, 64), ''),
           pg_catalog.now()
    FROM public.users u
    WHERE u.id = p_user_id
      AND u.is_active
      AND p_token_hash IS NOT NULL
      AND p_expires_at > pg_catalog.now()
      AND p_expires_at <= pg_catalog.now() + interval '90 days'
    RETURNING id;
$$;

ALTER FUNCTION app.auth_create_session(uuid, text, timestamptz, text, text)
    OWNER TO clinicflow_definer;
REVOKE ALL ON FUNCTION app.auth_create_session(uuid, text, timestamptz, text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.auth_create_session(uuid, text, timestamptz, text, text)
    TO clinicflow_auth;

-- Only after login has moved to the function:
REVOKE INSERT, UPDATE ON public.auth_sessions FROM clinicflow_app;
```

Deploy order: create function + grant → switch login to the auth DSN + function → verify a real
login → revoke the runtime `INSERT`/`UPDATE` → re-run the positive and negative tests.

**Do not revoke `auth_tokens` yet.** `resend_verification` is a working-ish path that writes
tokens on the runtime session; `forgot/reset/verify` are already broken. The `auth_tokens`
revoke belongs with F5/F6/F9 in Stage 4b (see §4, B4).

### 3.5 Phase 0 rollback summary

| Item | Rollback action | Residual during rollback |
|---|---|---|
| 0.1 | Recreate `audit_isolation`; `GRANT SELECT ON platform_admins`; recreate policy | Platform UUID oracle returns |
| 0.2 | Re-grant F12–F15 to `clinicflow_app`; remove platform DSN; routes use runtime | Platform forgeable again |
| 0.3 | Re-grant F1 to `clinicflow_app`; remove auth DSN | Password-hash oracle returns |
| 0.4 | Re-grant role attributes (discouraged) | Wider blast radius |
| 0.5 | Restore the old trigger body | Guard flag forgeable again |
| 0.6 | Re-grant `INSERT, UPDATE ON auth_sessions`; login uses ORM | Session injection returns |

Every rollback reopens a known hole. Prefer roll-forward; require a named approver for any
rollback that crosses a security boundary.

---

## 4. Implementation blockers

The Phase 0 plan above is feasible, but several blockers constrain the order. Each blocker is
listed with evidence, options and a recommendation.

### B1 — Login and password verification (medium)

**Evidence.** `authenticate()` reads F1, verifies Argon2 in Python, calls `set_user_context`,
F2, then `user_by_id` (`services/auth.py:69-104`). The route then calls `create_session` and
`build_auth_response` (`api/v1/auth.py:65-83`). `build_auth_response` calls `accesses_for_user`
(memberships, clinics, doctors, patients) and `is_platform_admin` (`services/auth.py:34-43`).

**Why it blocks.** A "pure auth role" cannot build the login response: all 30 policies are
`TO clinicflow_app`, so `clinicflow_auth` would see zero rows on `users`, `clinics`,
`clinic_memberships`, `doctors` and `patients` even with table grants. Adding the role to every
policy is a large policy change; making it a member of `clinicflow_app` re-inherits all tenant
DML.

**Options.**

1. **F1-only auth split (recommended, Phase 0):** auth role executes F1 only; the rest of login
   stays on the runtime session. Closes the hash oracle; no policy change.
2. Full auth role with `TO clinicflow_auth` SELECT policies: 5+ policy changes, a second RLS
   surface, and more test matrix. Defer.
3. Definer `auth_login_profile(user_id)` function: new function, Stage 4b; cleanest long-term.

**Recommendation.** Option 1 now, Option 3 in Phase 2/4b. Do not make `clinicflow_auth` a
member of `clinicflow_app`.

---

### B2 — Password-hash oracle SR-02-F1 (high)

**Evidence.** `app.auth_credential_for_login(text)` is `SECURITY DEFINER`, executable by
`clinicflow_rls_runtime`, and returns `(user_id, password_hash, is_active, is_verified)` for any
email (`d9c2e4b17f60:86-104`). A direct SQL caller can dump every hash and crack them offline.

**Why it blocks.** Any Phase 0 claim of "credential segmentation" that leaves F1 on the runtime
credential is false. The auth split (0.3) is therefore a gate, not an optional extra.

**Options.**

1. **Revoke F1 from the runtime role; grant only to `clinicflow_auth`** (recommended).
2. Change F1 to return a boolean and move Argon2 verification into the database — not viable
   without a PostgreSQL Argon2 implementation; do not do it.
3. Encrypt hashes at rest with a key the DB does not have — large change, no benefit against a
   SQL caller who can call F1.

**Recommendation.** Option 1, tested by `has_function_privilege` and by an HTTP login test.
Treat the auth credential as an account-takeover credential.

---

### B3 — Registration and password reset (high, pre-existing)

**Evidence.**
- `POST /auth/register` uses `get_db()` (no context) and `db.add(User)`
  (`api/v1/auth.py:54-62`, `services/auth.py:107-135`).
- `public.users` has only `users_read_self` and `users_update_self`; **there is no INSERT
  policy** (`ec102d445fbc:468-480`). Under the runtime role the INSERT is denied (42501).
- `forgot-password`, `reset-password`, `verify-email` use `get_db()` with no context, so
  `select(User)` / `select(AuthToken)` return 0 rows (`api/v1/auth.py:116-152`,
  `services/auth.py:214-259`).
- `enqueue_email` inserts `notification_outbox` with `clinic_id=NULL` for auth mail, but
  `outbox_isolation` requires a non-null current clinic (`ec102d445fbc`), so auth mail also
  fails.

**Why it blocks.** These flows are **already non-functional under RLS**, not merely
un-hardened. Phase 0 must not treat them as working baselines, and the auth split must not be
sold as "registration now works". Fixing them needs F3/F5/F6/F9 (Stage 4b), which the design
review records as blocked on B3.

**Options.**

1. Leave them broken and document it (recommended for Phase 0); add a feature flag/kill switch
   if the routes are reachable in production.
2. Implement F3/F5/F6/F9 in the same release — expands scope into Stage 4b and needs its own
   approval.
3. Grant `INSERT/UPDATE` on `users`/`auth_tokens`/`notification_outbox` — rejected; reopens
   self-escalation and arbitrary writes.

**Recommendation.** Option 1 for Phase 0; schedule 4b separately. Any acceptance test that
claims registration/reset works must be marked "Phase 4b", not "Phase 0".

---

### B4 — Session creation, rotation and revocation (high)

**Evidence.**
- `create_session()` inserts `auth_sessions` through the ORM on the runtime session
  (`services/auth.py:54-66`); the route commits (`api/v1/auth.py:73-79`).
- `rotate_session()` uses F7 (definer) and works (`services/auth.py:138-179`).
- `revoke_session()` uses F8 (definer) and works (`services/auth.py:182-189`).
- Access tokens carry `sub/type/iat/exp/jti`, **no session id** (`core/security.py:37-48`);
  `decode_access_token` checks only signature and type (`:51-60`). Logout/rotation does not
  invalidate an unexpired access token.
- Runtime has `INSERT, UPDATE` on `auth_sessions` and `auth_tokens`.

**Why it blocks.** Revoking `INSERT` without a replacement breaks login. A replacement that
accepts `p_user_id` is forgeable **unless** its `EXECUTE` is exclusive to the auth role (0.6).
Rotation/revocation are already function-based and do not block Phase 0, but access-token
binding does block true revocation (Phase 1/2).

**Recommendation.**

- Phase 0: add `auth_create_session`, move login to the auth DSN, revoke runtime
  `INSERT/UPDATE` on `auth_sessions`. Keep F7/F8 as-is.
- Phase 1: bind the access token to the context proof so a revoked session rejects on the next
  request.
- Phase 2: rotate the context proof on refresh; short access-token TTL; consider
  sender-constrained tokens later.

---

### B5 — Platform administrator authentication (medium)

**Evidence.** `get_platform_admin()` calls `app.assert_platform_admin()` (F12), which calls F11,
which reads `app.current_user_id` (`deps.py:126-141`, `d9c2e4b17f60:330-365`). The platform
routes use the runtime DSN (`api/v1/platform.py`).

**Why it blocks.** Moving routes to the platform DSN is not enough if authority is still the
GUC: a caller with platform credentials can forge any admin id. The goal for Phase 0 is to
remove platform reach from the **tenant** credential, not to make the platform credential
immune to its own holder.

**Options.**

1. **Phase 0:** platform role + DSN; revoke F12–F15 from runtime; keep F11 read-only for
   `/auth/me`; document that the platform credential is a service-level authority.
2. Derive authority from `session_user`/role membership inside F12 (`pg_has_role(...)`), and
   use the JWT subject only for audit. Stronger, but changes F12 and needs a product decision
   on audit attribution.
3. Phase 2: bind platform authority to the verified context token and a platform role.

**Recommendation.** Option 1 now; evaluate Option 2 during Phase 1; Option 3 is the target.

---

### B6 — Background workers (medium)

**Evidence.** `worker.py` uses `SessionLocal` (runtime DSN) with no RLS context
(`worker.py:20-30`). `notification_outbox` and `appointments` are clinic-scoped
(`outbox_isolation`, `appointment_isolation`), so the worker sees 0 rows for outbox claims and
reminders. `enqueue_email` with a null clinic also fails the outbox policy.

**Why it blocks.** The worker cannot be "fixed" by granting `BYPASSRLS`; that would create a
second superuser-equivalent path. It needs its own role and claim/sweep functions that select
across tenants deliberately (F19), plus a way to enqueue null-clinic auth mail.

**Recommendation.** Defer to Phase 3. Do not change the worker credential in Phase 0. Document
that outbox processing and auth email are non-functional under RLS until then.

---

### B7 — Existing `SECURITY DEFINER` functions (medium)

**Evidence.** Twelve functions are owned by `clinicflow_definer` and executable by the runtime
role: F1, F2, F7, F8, F10/F10b/F10c and F11–F15. (F3–F6, F9 and F16–F18 are designed but not
yet created.) `app.current_user_id()`, `app.current_clinic_id()` and
`app.is_active_clinic_admin()` are owned by the migration superuser (`clinicflow_test_admin`),
not the definer. F1 returns hashes; F11–F15 trust the GUC.

**Why it blocks.** The definer surface is already large and has inconsistent ownership. A Phase
1 context setter adds more definer code; ownership and `search_path` must be normalised first,
or the boundary is built on an inconsistent base.

**Recommendation.**

- Phase 0: no ownership changes; capture the inventory (0.0); revoke F1/F12–F15 as above.
- Phase 1: require every new definer function to be owned by `clinicflow_definer`, with
  `proconfig` containing the pinned `search_path`, `REVOKE ALL FROM PUBLIC`, and only the
  intended role granted.
- Separate cleanup: re-own `current_*` / `is_active_clinic_admin` to the definer, with tests.

---

### B8 — Existing RLS policies (high)

**Evidence.** 30 policies, 26 tables, 0 forced. 17 policies are clinic-only; 7 are self-or-
clinic; 6 are self-only; `audit_isolation` mixes self/clinic/platform. All are
`TO clinicflow_app`. `membership_insert`'s admin branch does not constrain the inserted
`user_id` (`b4e7c2a91d38:91-108`). `audit_isolation`'s `WITH CHECK` second branch does not
constrain `clinic_id`.

**Why it blocks.** The context design preserves policy text, so it does not fix the
membership-escalation or audit-injection branches; those are policy fixes, not context fixes.
Role-aware policies (Q4) are a separate, larger change. Also, the policy count changes from 30
to 29 after 0.1, so migration tests must assert the approved count.

**Recommendation.**

- Phase 0: only `audit_isolation` (0.1). Do not touch the other 29.
- Phase 1: no policy text changes; getter bodies change.
- Phase 2: role-aware policies + `membership_insert`/`membership_update` fixes (constrain the
  target `user_id`, require an admin membership for the target clinic, and audit the change).
- Stage 5: `FORCE RLS` (Q10).

---

### B9 — Database connection pooling (medium)

**Evidence.** `create_engine(..., pool_size=10, max_overflow=20, isolation_level="READ
COMMITTED")` (`db/session.py:11-19`). `RLSSession.after_begin` replays only the two identity
GUCs (`:73-79`). `create_request_session` rolls back and closes (`:134-158`). The current
pooled-leak test proves transaction-local GUCs do not leak (`tests/test_request_context.py:442-503`).

**Why it blocks.** The new design depends on `(pg_backend_pid(), nonce)` and on the setter
running in the same transaction as the queries. A pooler in statement mode breaks it; a
session-level `SET` (not `SET LOCAL`) can survive commit and poison a pooled connection (the
guard flag is in this category today). The nonce must never be reused across requests.

**Recommendation.**

- Keep one pool; add the nonce + setters to `after_begin`.
- Reset session state on check-in: `DISCARD ALL` is too broad for a pooled app; instead,
  remove all session-level app settings from production code and keep the context
  transaction-local.
- Require session/transaction pooling (Q6); add a startup check for the pooler mode.
- TTL: 5–15 minutes, refreshed at each `after_begin`; cap request duration below the TTL.

---

### B10 — Test harness and evidence (medium)

**Evidence.** `tests/test_request_context.py` mints tokens directly and sets GUCs via
`set_user_context`/`set_clinic_context` (e.g. `:349-435`). Many RLS tests are skipped unless
`RLS_ENABLED=true` (`:50-53`). There is no `register` test; there is no runtime-credential
negative test for F1/F12–F15. `conftest.py` recreates and migrates the disposable DB.

**Why it blocks.** After Phase 1, a test that sets the legacy GUC and sees rows would pass for
the wrong reason (or fail confusingly). The harness must use the real setters and must include
"forged GUC → 0 rows" tests. Mocked tests are not evidence for a DB trust boundary.

**Recommendation.** Add a dedicated `test_sr02_trusted_context.py` (Phase 1) plus Phase 0
negative tests, all run with the runtime role, sequentially, against the disposable DB. Record
skips explicitly.

---

## 5. Acceptance tests

### 5.1 Rules

1. Negative tests must run as `clinicflow_rls_runtime` (or the phase's real credential), **not**
   as the admin/migration role.
2. No mocks for DB trust-boundary claims. A mocked test is unit coverage, not evidence.
3. One pytest process at a time against the disposable DB.
4. Tests resolve UUIDs by slug/email, never hard-code them.
5. Each test states the phase that makes it pass. Some are expected to **fail today**; that is
   the documented baseline, not a regression.

### 5.2 Negative tests

| ID | Proves | Level | Given / When / Then | Passes from |
|---|---|---|---|---|
| N1 | Sunrise cannot read Lakeside | HTTP | Sunrise owner token → `GET /api/v1/clinics/{lakeside}/patients` → **403**, and no Lakeside patient id appears in any response | Today (regression) |
| N2 | Sunrise cannot read Lakeside at SQL level | DB | Real context setter as Sunrise owner; `SELECT count(*) FROM patients WHERE clinic_id = :lakeside` → **0** | Phase 1 |
| N3 | Forged clinic GUC does nothing | DB | As runtime: `set_config('app.current_clinic_id', :lakeside, true)`; `SELECT count(*) FROM patients` → **0** (today: >0 — expected failure) | Phase 1 |
| N4 | Forged clinic GUC does not change `app.current_clinic_id()` | DB | Same as N3; `app.current_clinic_id() IS NULL` → true | Phase 1 |
| N5 | Forged platform GUC gives no platform authority | DB | As runtime: set `app.current_user_id` to a real admin UUID; `app.assert_platform_admin()` → **42501**; F13/F14/F15 → permission denied or 0 rows; `SELECT * FROM platform_admins` → **42501** | Phase 0 (0.1 + 0.2) |
| N6 | `is_platform_admin()` is not authority | DB | Same forged GUC; `app.is_platform_admin()` may return true until Phase 1, but no platform data function is executable | Phase 0 / 1 |
| N7 | A user cannot forge another user | DB | As runtime: `set_config('app.current_user_id', :victim, true)`; `SELECT count(*) FROM auth_sessions WHERE user_id = :victim` → **0**; `SELECT count(*) FROM users WHERE id = :victim` → **0** (today: >0 — expected failure) | Phase 1 |
| N8 | A forged session row cannot be used | DB + HTTP | As runtime: `INSERT INTO auth_sessions (...)` → **42501**; then `POST /auth/refresh` with the chosen raw token → **401** | Phase 0 (0.6) |
| N9 | Password takeover via the guard flag | DB | As runtime: set `app.allow_user_security_update='on'`; `UPDATE users SET password_hash=... WHERE id=:victim` → **42501**; victim login with the new password → **401** | Phase 0 (0.5) |
| N10 | Runtime cannot read password hashes | DB | As runtime: `SELECT * FROM app.auth_credential_for_login('owner@sunrise.demo')` → **42501**; `has_function_privilege` false | Phase 0 (0.3) |
| N11 | Runtime cannot read/write the context store | DB | As runtime: `SELECT/INSERT/UPDATE/DELETE app_private.request_context` → **42501**; `has_schema_privilege(...,'app_private','USAGE')` false | Phase 1 |
| N12 | Missing context fails closed | DB | As runtime with no setter: `app.current_user_id()`/`current_clinic_id()` → NULL; tenant tables → 0 rows | Phase 1 |
| N13 | Wrong/expired nonce fails closed | DB | Valid context row, then `set_config('app.context_nonce', random, true)`; tenant tables → 0 rows | Phase 1 |
| N14 | An expired/revoked proof is rejected | DB + HTTP | Revoke the session; next request → **401**; `begin_request_context` → 42501 | Phase 1 |
| N15 | Context does not cross pooled requests | DB + pool | `pool_size=1`: request A establishes Sunrise; close; request B with no setter → 0 rows and `pg_backend_pid()` unchanged; request C with Lakeside → only Lakeside | Phase 1 (extend today's test) |
| N16 | A failed transaction leaves no context | DB | Start tx, establish context, force an error and roll back; `SELECT count(*) FROM app_private.request_context WHERE backend_pid=pg_backend_pid()` → 0; next statement → 0 rows until `after_begin` re-establishes | Phase 1 |
| N17 | Forged admin cannot escalate a membership | DB | As runtime: forge an admin UUID + clinic; `INSERT INTO clinic_memberships (... 'clinic_admin' ...)` for the attacker → **42501** | Phase 1/2 |
| N18 | Patient cannot read clinic-wide rows | DB | Valid patient context; `SELECT count(*) FROM patients WHERE clinic_id=:own` → only own row or 0; no other patient's data | Phase 2 |
| N19 | Old tokens without a proof are rejected | HTTP | Token minted before cutover → **401** after the window | Phase 1 cutover |
| N20 | Error responses leak nothing | HTTP | `/health`, `/ready`, failed login, failed context setter → no SQL, DSN, hash, nonce or proof | Phase 0/1 |

### 5.3 Positive tests

| ID | Proves | Level | Given / When / Then | Passes from |
|---|---|---|---|---|
| P1 | Normal login works | HTTP | Seeded Sunrise owner → `POST /auth/login` → **200**, access token, refresh cookie | Today |
| P2 | Request identity drives RLS | HTTP | `GET /auth/me` → own user; `GET /clinics/{sunrise}/patients` → 200 with data | Today |
| P3 | Clinic operations work | HTTP | Create patient/appointment in own clinic → 201/200; read back | Today |
| P4 | Refresh rotates and reuse is detected | HTTP | Refresh → new cookie; replay old refresh → **401** and family revoked | Today |
| P5 | Logout revokes | HTTP | Logout → refresh → **401** | Today |
| P6 | Admin can manage staff in own clinic | HTTP | Clinic admin creates a staff membership → 201; non-admin → 403 | Today (app path) |
| P7 | Platform route works with the platform credential | HTTP | Platform DSN + admin token → `GET /platform/clinics` → 200; runtime credential → 42501 | Phase 0 (0.2) |
| P8 | Public routes work anonymously | HTTP | `GET /public/clinics/{slug}` → 200, only public fields; suspended/unknown → 404 | Today / Phase 3 |
| P9 | Registration works | HTTP | `POST /auth/register` → 201; user `is_verified=false`; no direct `users` INSERT by the runtime role | Phase 4b |
| P10 | Reset/verify work | HTTP | Forgot → token; reset → login with new password; verify → `is_verified=true` | Phase 4b |
| P11 | Worker processes the outbox | Worker | Enqueue one row; `python -m app.worker --once` → `sent=1`; row status sent | Phase 3 |
| P12 | Migration round-trip | Migration | Upgrade → downgrade → upgrade on the disposable DB; head before/after recorded; policy count 29 after 0.1 (or the approved number) | Every phase |
| P13 | Pooled reuse with two tenants | DB | Same connection: Sunrise context → 24; Lakeside context → 7; no cross-visibility | Today (GUC) / Phase 1 (proof) |
| P14 | Concurrent requests do not collide | DB + HTTP | Two parallel requests, same user, different nonces → both 200, no context mix | Phase 1 |
| P15 | Context setter recovers after commit | DB | Establish context, `commit()`, next query still scoped correctly | Phase 1 |

### 5.4 Suite and evidence expectations

When a phase is implemented, the change record must include:

```text
# proposed commands (NOT run for this brief)
python -m pytest tests/test_sr02_trusted_context.py
python -m pytest tests/test_request_context.py tests/test_stage4_functions.py
python -m pytest tests/test_authorization_escalation.py tests/test_stage4_http.py
python -m pytest
ruff check backend/app backend/tests
alembic current
```

with exact pass/skip counts, the head before and after, skipped/blocked test names, and the
negative-test output as the runtime role. The existing suite is sequential; do not run two
pytest processes concurrently.

### 5.5 Acceptance-criteria mapping

| AC (architecture doc) | Covered by |
|---|---|
| AC-01, AC-02 | N3, N4, N12 |
| AC-03, AC-04 | N5, N6 |
| AC-05 | N9 |
| AC-06 | N8 |
| AC-07 | N1, N2, N13, P13 |
| AC-08 | N17, P6 |
| AC-09 | N14, N19 |
| AC-10 | N15, N16, P14, P15 |
| AC-11 | N18 |
| AC-12 | N13, N14 |
| AC-13 | N11 |
| AC-14 | N10 |
| AC-15 | N5, P7 |
| AC-16 | P8 |
| AC-17 | P12 |
| AC-18 | §5.4 |
| AC-19 | N20 |
| AC-20 | Ops log review (not executable in pytest) |

---

## 6. Files inspected for this brief

**Source document**

- `docs/security/SR02_TRUSTED_IDENTITY_ARCHITECTURE.md` (structure and Q1–Q10 verified)

**Application**

- `backend/app/api/deps.py`
- `backend/app/api/v1/auth.py`
- `backend/app/api/v1/platform.py`
- `backend/app/services/auth.py`
- `backend/app/services/tenancy.py`
- `backend/app/services/audit.py`
- `backend/app/services/notifications.py` (grep: enqueue/outbox/worker)
- `backend/app/core/config.py`
- `backend/app/core/security.py`
- `backend/app/core/rls_middleware.py`
- `backend/app/db/session.py`
- `backend/app/db/rls.py`
- `backend/app/worker.py`

**Migrations**

- `backend/alembic/versions/a6fc060e752a_add_rls_policies_and_restricted_role.py`
- `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`
- `backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py`
- `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py`

**Tests (read, not run)**

- `backend/tests/test_request_context.py`
- `backend/tests/conftest.py` (fixtures, DB recreation, runtime role)
- `backend/tests` file listing (test names only)

**Security/roadmap documents (grep for cross-references)**

- `docs/security/RLS_HARDENING_DESIGN.md`
- `docs/security/STAGE4B_READINESS_REVIEW.md`
- `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md`
- `docs/security/STAGE4_SECURITY_REMEDIATION.md`
- `docs/security/STAGE4_SECURITY_REMEDIATION_DESIGN.md`
- `docs/roadmap/CLINICFLOW_STATUS.md`

---

## 7. State confirmation

- **No application file was edited.**
- **No migration was created or applied.**
- **No RLS policy, role, membership, grant, ownership or `SECURITY DEFINER` function was
  changed.**
- **No database setting was changed.**
- **No SQL was executed.**
- **No test was run.** No database was created, dropped or recreated.
- **No production or shared database was accessed.**
- **No commit, push or deployment was made.**
- The only file created by this task is `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md`.

All SQL in §3.4 is proposed text for review. It must not be executed until the corresponding
decision (Q1–Q10) and Phase 0 scope are approved, and each change is delivered as its own
reversible migration/test slice.

---

## 8. Approval record

| Decision | Approve / Reject / Defer | Name | Date | Notes |
|---|---|---|---|---|
| Q1 `app_private` design | | | | |
| Q2 platform role/DSN | | | | |
| Q2 auth role/DSN | | | | |
| Q2 worker role (defer?) | | | | |
| Q3 dedicated context token | | | | |
| Q4 role-aware matrix | | | | |
| Q5 public projections | | | | |
| Q6 pooling mode confirmed | | | | |
| Q7 cutover plan | | | | |
| Q9 auth function ownership | | | | |
| Q10 FORCE RLS deferral | | | | |
| Phase 0 scope (0.1–0.6) | | | | |
| Phase 0 execution order | | | | |

**Bottom line:** approve Q1–Q10 and Phase 0, or reject them with reasons. Phase 0 is worth
doing because it removes the platform, password-hash, guard-flag and session-injection blast
radii. It does not make the database an authorization boundary for tenant data; only Phase 1
does that.
