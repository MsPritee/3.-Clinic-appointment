# ClinicFlow - Security Remediation Design + Bounded Implementation Proposal

**Task type:** audit, design, and planning only
**Predecessor:** `docs/security/STAGE4B_READINESS_REVIEW.md`
**Status of this prompt:** proposal for review; it does not authorize implementation

---

## Prompt (copy from here)

You are working in the ClinicFlow repository at:

`C:\Users\DELL\Videos\Documents\Projects\Samples\3. Clinic appointment\CA v1`

### 1. Objective

Produce a **security-remediation design and bounded implementation proposal** for the
findings in `docs/security/STAGE4B_READINESS_REVIEW.md`.

This task answers **how** the P0/P1 findings should be fixed, in what order, with what
blast radius, rollback, and tests. It does **not** implement the fixes, and it does **not**
authorize Stage 4b or Stage 4c.

The required deliverable is a new document:

`docs/security/STAGE4_SECURITY_REMEDIATION_DESIGN.md`

No application code, migration, schema, role, grant, RLS policy, or test may be changed.
Any SQL shown in the document is a **proposal**, not an executed statement.

### 2. Mandatory safety constraints (non-negotiable)

**Do not:**

1. Modify application code, migrations, schema, roles, grants, RLS policies, or tests.
2. Execute `CREATE`, `ALTER`, `DROP`, `GRANT`, `REVOKE`, `INSERT`, `UPDATE`, or `DELETE`.
3. Run Alembic migrations (`upgrade`, `downgrade`, `stamp`) or any destructive test.
4. Connect to PostgreSQL on port **5432**, or to any production, shared, or real-patient
   database. The only permitted database is the disposable instance at
   `127.0.0.1:55432` (container `clinicflow-rls-test`, DB `clinicflow_rls_test`).
5. Enable **global FORCE ROW LEVEL SECURITY**, or `FORCE ROW LEVEL SECURITY` on any table.
   FORCE RLS is a separate Stage 5 decision and is out of scope here.
6. Revoke, grant, or "clean up" any privilege, including R9-R14. **Unreviewed revocations
   are prohibited.** Every proposed revoke must appear in the document with its replacement
   path, test evidence, and approval owner, and must remain unexecuted.
7. Create a worker role, a platform role, or any new database role.
8. Change the `notification_outbox` schema or add columns.
9. Change production configuration, environment files, secrets, or deployment settings.
10. Commit, push, tag, or deploy.
11. Weaken, delete, or skip an existing test to make a result pass.
12. Claim that a test passed unless it was actually run and its output inspected. Otherwise
    write **NOT RUN** and state why.
13. Begin Stage 4b/4c implementation, even if the design concludes it is obvious.

**Pre-flight identity check (required before any database command):**

```sql
SELECT current_database(), inet_server_port(), current_user;
```

Abort and ask for direction if the port is not `55432` or the database is not
`clinicflow_rls_test`. Always pin `DATABASE_URL` and `DATABASE_MIGRATION_URL` explicitly;
`backend/.env` points at `localhost:5432` and must not be used for database access.

**Stop and request review** if a decision cannot be made safely from available evidence, or
if a proposed remediation requires a production change.

### 3. Evidence baseline

Read and cross-check, do not assume:

- `docs/security/STAGE4B_READINESS_REVIEW.md` (findings C1-C9, B3 criteria, R9-R13 matrix)
- `docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md` (§7.7, §17, §18, §19)
- `docs/roadmap/CLINICFLOW_STATUS.md`
- `backend/app/api/deps.py`, `backend/app/db/session.py`, `backend/app/services/auth.py`,
  `backend/app/services/notifications.py`, `backend/app/services/tenancy.py`,
  `backend/app/worker.py`, `backend/app/tasks/email.py`, `backend/app/core/config.py`,
  `backend/app/core/security.py`
- `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`
- `backend/alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py`
- `backend/alembic/versions/b4e7c2a91d38_harden_self_escalation_authorization.py`
- Existing tests under `backend/tests/`

Treat the Stage 4a completion report as a claim. Re-verify the specific points the design
depends on (head, grants, policies, function bodies, worker context) and record any
discrepancy instead of guessing.

### 4. Required remediation scope

Design each item below. Do not assume all items are approved; present them as a decision
set with explicit recommendations.

| ID | Item | Priority | Design question |
|---|---|---|---|
| SR-01 | JWT secret validation and deployment guard | P0 | How to fail closed when `SECRET_KEY` is default, placeholder, empty, or short, without breaking local development |
| SR-02 | Platform-admin trust boundary | P0 | How to remove the `platform_admins` enumeration path (R14 + `audit_isolation`) and how far to go beyond it (platform role/DSN split, residual-risk acceptance) |
| SR-03 | B3 outbox remediation (O1 amended) | P0 | Exact schema, enqueue function, expiry gate, same-transaction scrub, retry/backoff, restart-safe sweep, dedupe semantics, log/error sanitization, retention periods |
| SR-04 | Worker visibility and claim path | P0 (dependency) | Minimal worker identity/claim design that does not grant tenant-wide access or weaken RLS; role vs definer-function options; how the request role is denied auth rows |
| SR-05 | Pre-login identity/issuance restoration | P1 | F1/F3/F4/F5/F6 dependency map: how forgot/reset/verify/register become functional under RLS without reintroducing direct table writes |
| SR-06 | R9-R13 revocation readiness | P1/P2 | Per-grant evidence required before a later revoke; no revocation in this task; how to sequence revokes so each is independently reversible |
| SR-07 | Test architecture and evidence plan | Cross-cutting | Which tests must be DB-restricted, isolated-migration, HTTP, or worker-integration; minimum evidence to approve each slice |
| SR-08 | Auth-route abuse controls (candidate) | P2 | Whether the defined-but-unbound auth rate limits should be part of remediation; flag as a decision, do not assume approval |

### 5. Required analysis for each item

For every SR item, the document must contain:

1. **Problem** - the exact defect, with `file:line` and an evidence label
   (`EXECUTED`, `READ`, `DERIVED`, `NOT RUN`).
2. **Threat and blast radius** - who can trigger it, what they gain, what remains possible
   after the fix.
3. **Options** - at least two where a real choice exists. State rejected options and why.
   Do not invent options that ignore the documented B3 definitions in design §18.
4. **Recommendation** - one option, with the reasoning and the residual risk.
5. **Exact proposed change set** - files to modify, functions to add/change (full
   signature), migration revision name and `down_revision`, upgrade/downgrade outline,
   proposed grants/revokes, and whether a feature flag or rollout gate is needed.
   SQL appears in the document only.
6. **Failure modes and rollback** - what breaks if the change is wrong, how to detect it,
   and the exact reversal.
7. **Acceptance tests** - positive, negative, cross-tenant, and regression cases, with the
   execution level for each.
8. **Dependencies** - which other SR items must land first.
9. **Effort and diff bound** - S/M/L and the maximum number of files/migrations the slice
   may touch.
10. **Approval owner** - security, architecture, or both.

### 6. Bounded implementation proposal

After the per-item designs, add a **slice plan**. Each slice must be independently
reviewable, independently reversible, and must not contain another slice's revokes.

Proposed shape (adjust only with justification):

| Slice | Contents | Type | Reversible by |
|---|---|---|---|
| A | SR-01 config guard only | code + startup test plan | revert commit |
| B | SR-02a `audit_isolation` decoupling + R14 revoke | one migration | downgrade restores policy and grant |
| C | SR-04 + SR-03 schema (`payload_expires_at`, `expired` CHECK, index, worker role/claim) | one migration + worker | downgrade; worker flag off |
| D | SR-03 behaviour (F9, expiry, scrub, sweep, sanitization) | code + worker | flag off; downgrade only if DDL was in C |
| E | SR-05 pre-login functions | one migration + routes | downgrade; routes feature-gated |
| F | SR-06 revokes (R9, R10, R11, R12, R13, R14) | one migration per grant | downgrade restores each grant |

Rules for the slice plan:

- No slice may enable FORCE RLS.
- No slice may revoke a grant before its replacement is verified under
  `clinicflow_rls_runtime`.
- No slice may widen the request role's access to satisfy the worker.
- Every slice must state its worst-case failure and the detection signal.
- The plan must state what is **not** authorized even if the design is approved.

### 7. Explicit non-goals

This task does not:

- authorize Stage 4b or Stage 4c;
- enable FORCE RLS globally or per table;
- revoke or grant any privilege;
- create any role;
- change the outbox schema;
- change production configuration, secrets, or deployment;
- write or modify tests;
- claim G2 is verified.

G2 remains `PARTIAL`.

### 8. Approval gates

The document must end with a gate table. A gate is approved only when its evidence exists.

| Gate | Approval needed | Evidence required |
|---|---|---|
| G-1 | Accept the overall design and slice order | This document reviewed |
| G-2 | SR-01 config guard | Startup test plan + explicit fail-closed behaviour |
| G-3 | SR-02a policy decoupling + R14 | Negative platform probe under runtime role |
| G-4 | SR-04 worker claim path | Request role cannot read auth rows; worker can |
| G-5 | SR-03 schema + behaviour | B3 test matrix designed and accepted |
| G-6 | SR-05 pre-login functions | Positive/negative runtime tests designed |
| G-7 | SR-06 revokes | Replacement verified for that specific grant |

No gate implies the next. Approval must be recorded in writing before any implementation
task starts.

### 9. Required output structure

`docs/security/STAGE4_SECURITY_REMEDIATION_DESIGN.md` must contain:

1. Executive decision summary (one row per SR item: recommend / defer / reject).
2. Baseline re-verification (head, grants, policies, probes, evidence labels).
3. Threat-model delta (what changes, what does not).
4. Per-item designs (SR-01 to SR-08) using the structure in §5.
5. Bounded slice plan and gate table.
6. Test matrix and evidence gaps.
7. Residual risks and accepted limitations (including the platform GUC boundary if it is
   accepted rather than fixed).
8. Open decisions and the exact next approval.
9. Discrepancies found while re-checking the predecessor documents.

### 10. Completion gate

Stop after producing the design document (and an optional pointer update in
`docs/roadmap/CLINICFLOW_STATUS.md` if the project convention requires it).

Report:

- changed files;
- commands executed, and the database identity check output;
- findings and any discrepancy from the readiness review;
- confirmation that no code, migration, schema, role, grant, policy, or test was changed;
- confirmation that no production change, global FORCE RLS, or unreviewed revocation was
  performed;
- the exact approval needed next.

Do not start implementation. Do not begin Stage 4b/4c. Do not claim tests passed unless
they were run and inspected.

---

## Why this prompt is scoped this way

- The predecessor review is a **decision record**, not an implementation authorization.
- The highest-risk items (JWT secret, platform GUC boundary, outbox secret handling) need
  designs with explicit failure modes before any SQL is written.
- FORCE RLS, revokes, and worker roles interact; authorizing them independently is how
  privilege gaps and silent mail failures are introduced.
- The slice plan keeps every change reversible and makes the approval gates auditable.
