# CF-O12 S3-POL-A PostgreSQL Backend Identity Terminology Correction

Date: 2026-12-26
Project: ClinicFlow
Branch (before): feature/clinicflow-security-architecture-preservation-1
HEAD (before): 541d8a7b239d28306f770fb52113f7b5b5425ec9
Status: DOCUMENTATION-ONLY CORRECTION REPORT - PROPOSAL/CLARIFICATION ONLY

## 1. Document identity and correction status

This report clarifies terminology used in:
- `docs/security/CF_O12_S3_POL_A_SCOPE_RESOLUTION_AND_SEMANTIC_DECISION_PACKAGE_2026-12-26.md`

This report does not edit the original S3-POL-A package. It does not modify migrations, application code, database objects, functions, roles, grants, policies, RLS, configuration, or tests. It does not connect to PostgreSQL, execute catalog queries, run migrations, rehearsals, downgrades, or deployment operations. It does not create or imply owner approval or implementation authorization. It does not change any gate classification or policy-scope decision.

## 2. Original terminology requiring clarification

The original S3-POL-A package Section 7 ("Existing-versus-proposed helper semantic comparison") contains this row (source: `docs/security/CF_O12_S3_POL_A_SCOPE_RESOLUTION_AND_SEMANTIC_DECISION_PACKAGE_2026-12-26.md:228`):

| Dimension | Existing: app.current_clinic_id() ... | Proposed: app.trusted_staff_clinic_id() ... | Semantic impact / evidence status |
|---|---|---|---|
| Backend PID / backend-start binding | None | Requires `rc.backend_pid = pg_catalog.pg_backend_pid() AND rc.backend_start = pg_catalog.pg_postmaster_start_time()` | Adds backend binding (security improvement / anti-reuse control). No equivalent in legacy getter. |

The issue: "backend-start binding" / "Backend PID / backend-start binding" is an inaccurate shorthand because `pg_postmaster_start_time()` is not a per-backend process-start timestamp. The original package also references "backend/session binding" elsewhere in descriptive text (e.g., Section 6 candidate rows and Section 2/7 narrative), which should be read with the same qualification.

The underlying SQL expression is accurate as quoted; the terminology label needs correction.

## 3. PostgreSQL function semantics

### 3.1 pg_backend_pid()

Source context (PostgreSQL documented behavior, applied to the inspected SQL): `pg_catalog.pg_backend_pid()` returns the process ID of the server process (backend) attached to the current session.

What it establishes:
- It identifies the current PostgreSQL backend process by PID at the time of evaluation.
- In the inspected migration, it is used both when inserting ledger rows and when selecting them (e.g., `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py:124-125,237-238,302-303,417-418` for insert/select comparisons).

What it does not establish by itself:
- It does not prove the backend is the same process instance across a PostgreSQL server restart.
- It does not prove that a PID was never reused by a different backend process within the same PostgreSQL server lifetime.

### 3.2 pg_postmaster_start_time()

Source context (PostgreSQL documented behavior, applied to the inspected SQL): `pg_catalog.pg_postmaster_start_time()` returns the start time of the PostgreSQL server instance (postmaster/supervisor startup time).

What it establishes:
- It identifies the PostgreSQL server/postmaster start time for the running PostgreSQL instance.
- It changes when the PostgreSQL server instance is restarted.

What it does not establish:
- It is not the individual backend process's actual start time.
- It does not distinguish two different backend processes that were started at different times within the same PostgreSQL server lifetime if they happen to share the same PID.

### 3.3 Exact source expressions (verified)

Migration: `backend/alembic/versions/a20000000001_a2_trusted_context_primitives.py`

- Ledger row insert binds current backend PID and postmaster start time:
  - `pg_catalog.pg_backend_pid()` / `pg_catalog.pg_postmaster_start_time()` at lines 124-125 (begin_request_context path), 237-238 (begin_clinic_context path), 417-418 (downgrade/restored begin_request_context path).
- Ledger row selection/match requires same backend PID and same stored postmaster start time:
  - `WHERE rc.backend_pid = pg_catalog.pg_backend_pid() AND rc.backend_start = pg_catalog.pg_postmaster_start_time()` at lines 116-117, 179-180, 229-230, 302-303, 409-410.
- Trusted helper definition (`app.trusted_staff_clinic_id()`): lines 291-315, with identity binding at 302-303 and expiry check at 307 (`rc.expires_at > pg_catalog.now()`).

The column is named `backend_start` in the SQL (e.g., lines 120, 233, 413), but the value stored/compared is `pg_postmaster_start_time()` (lines 125, 238, 303, 418). The name is an implementation label in source; the semantic is PostgreSQL postmaster-start time.

## 4. Corrected interpretation of the combined identity check

Corrected interpretation:

The trusted-context helper binds the ledger row to the current PostgreSQL backend PID and the PostgreSQL postmaster start time. This is **backend PID plus PostgreSQL postmaster-start identity binding**; it is not a per-backend process-start timestamp. It distinguishes contexts across PostgreSQL server restarts, but the comparison alone does not establish that PID reuse within the same server lifetime is impossible. The separate ledger expiry condition remains an independent freshness control.

What the combined comparison binds:
- The ledger row is matched only when the current backend PID equals the stored PID and the current PostgreSQL postmaster start time equals the stored postmaster start time.
- This binds the row to the current backend PID within the identity of the currently running PostgreSQL server instance (as identified by postmaster start time).

What it does not establish:
- It does not establish a verified individual backend-process start timestamp.
- It does not establish that a PID cannot be reused by another backend process during the same PostgreSQL server lifetime.
- It does not by itself prove absence of all stale-context reuse scenarios; it is one binding control alongside nonce/ledger-row lifecycle, expiry, and cleanup controls.

## 5. PID reuse and server-restart limitations

### 5.1 Server restart

Why server restart changes the postmaster-start identity:
- `pg_postmaster_start_time()` reflects PostgreSQL server/postmaster startup. After a server restart, the postmaster start time changes (new server instance start). Therefore a stored row carrying the old postmaster start time will not match the new server instance's `pg_postmaster_start_time()` value, causing the comparison to fail closed for that old row.

### 5.2 PID reuse within the same server lifetime

PID reuse within the same PostgreSQL server lifetime must not be claimed impossible solely from this comparison.
- `pg_backend_pid()` can, in principle, be reused by OS process ID recycling over time.
- Because the stored start value is the PostgreSQL postmaster start time (same for the whole server lifetime), two different backend processes in the same server lifetime could share the same PID and the same postmaster start time value. The PID+postmaster-start comparison alone would not distinguish those two processes.
- This report does not claim such reuse occurred or is exploitable; it states only that the comparison alone does not establish impossibility.

### 5.3 No overstatement

The comparison provides a real binding control: it ties lookup to the current backend PID and the current server-instance postmaster start time, and it fails closed when either does not match. That is stronger than no binding. But it must not be described as a verified per-backend process-start timestamp or as proof that PID reuse within the same server lifetime is impossible.

## 6. Relationship to ledger expiry and trusted-context controls

The ledger expiry check remains an independent freshness control.

Source evidence:
- `app.trusted_staff_clinic_id()` requires `rc.expires_at > pg_catalog.now()` (`a20000000001:307`).
- `begin_request_context` / bounded expiry logic is described in the migration header and body (`a20000000001:17-18,119-137` as inspected previously) and stores `expires_at` in the inserted row (`120-126,233-239`).
- Stage 2 design records bounded expiry and nonce-bound cleanup as separate controls (`docs/security/CF_O12_STAGE2_TRUSTED_CONTEXT_CUTOVER_DESIGN.md:142,144,153-154`).

Control separation:
- **Backend PID plus PostgreSQL postmaster-start identity binding**: binds row lookup to current backend PID + current PostgreSQL server-instance postmaster start time.
- **Expiry/freshness** (`expires_at > pg_catalog.now()`): limits row validity by time; independent of PID/postmaster identity.
- **Nonce-bound cleanup / lifecycle controls**: separate ledger lifecycle controls (source-confirmed in migrations/design; not re-verified at runtime here).

These controls are complementary. This correction does not remove or weaken any of them; it clarifies one control's terminology.

## 7. Impact on conclusions in the original S3-POL-A package

### 7.1 Statements requiring terminology correction

In `docs/security/CF_O12_S3_POL_A_SCOPE_RESOLUTION_AND_SEMANTIC_DECISION_PACKAGE_2026-12-26.md`:

1. Section 7 table row "Backend PID / backend-start binding" (line 228): label "backend-start binding" is inaccurate shorthand. The expression is correct; the label should be "backend PID plus PostgreSQL postmaster-start identity binding" (or explicitly qualified). The impact text "Adds backend binding (security improvement / anti-reuse control)" remains directionally valid but should not be read as a per-backend start timestamp or as PID-reuse impossibility.
2. Section 7 row "Expiry / freshness" (line 230): remains valid; it already states expiry/freshness independently.
3. Section 6 "Known semantic difference" column (lines 191-207): "backend/session binding + expiry required" is a compressed shorthand. It remains acceptable only if read as including backend PID plus PostgreSQL postmaster-start identity binding (not per-backend process-start timestamp) plus expiry. The correction applies to that shorthand.
4. Section 2 executive summary (line 55): "backend/session binding, expiry, fail-closed on missing ledger row" is shorthand; same qualification applies.

### 7.2 Conclusions that remain valid

- The replacement removes caller-controlled GUC authority (security improvement) and changes authorization semantics. (Valid.)
- The helper is ledger-bound, requires `kind IN ('user','clinic')`, requires non-null user_id/clinic_id, requires expiry freshness, and fails closed on missing/unmatched row. (Valid; source-confirmed.)
- Public-kind exclusion by the proposed helper is source-confirmed. (Valid.)
- `backend/session binding` as a general phrase is incomplete; the precise meaning is backend PID plus PostgreSQL postmaster-start identity binding. (Correction needed.)
- No membership/active-clinic recheck is added by the replacement. (Valid.)
- Deployed ownership/grants/effective privileges are NOT VERIFIED. (Valid.)
- Semantic equivalence is NOT PROVEN. (Valid.)
- The 17-policy candidate boundary, 16-policy retain/exclude boundary, and all 33-policy classifications remain unchanged. (Valid.)
- Gate classifications and prerequisites remain unchanged. (Valid.)

## 8. Exact recommended replacement wording

Recommended replacement wording (substantially equivalent, as required):

"The trusted-context helper binds the ledger row to the current PostgreSQL backend PID and the PostgreSQL postmaster start time. This is backend PID plus PostgreSQL postmaster-start identity binding; it is not a per-backend process-start timestamp. It distinguishes contexts across PostgreSQL server restarts, but the comparison alone does not establish that PID reuse within the same server lifetime is impossible. The separate ledger expiry condition remains an independent freshness control."

For the original package Section 7 table row, the label can be corrected to:

`Backend PID plus PostgreSQL postmaster-start identity binding` (replacing `Backend PID / backend-start binding` as an unqualified shorthand).

This correction report does not apply that edit to the original package.

## 9. Security and authorization status preservation

This correction is terminology/precision only. It does not change scope, decisions, gates, or authorization.

- S3-POL-A policy scope: RESOLVED AS A PROPOSAL.
- Owner approval: NOT GRANTED.
- Implementation authorization: NOT GRANTED.
- Database/catalog verification: NOT PERFORMED.
- Rehearsal: NOT PERFORMED.
- O12: UNRESOLVED.
- G1: OPEN.
- G2: OPEN.
- Production readiness: NOT ESTABLISHED.

No gate classification or policy-scope decision is changed by this correction.

## 10. Completion and Git-state report

- Exact new file path: `docs/security/CF_O12_S3_POL_A_POSTGRES_BACKEND_IDENTITY_TERMINOLOGY_CORRECTION_2026-12-26.md`
- Line count and section count: 174 lines, 10 sections (`##` headings) (verified after write).
- Branch and HEAD before/after: `feature/clinicflow-security-architecture-preservation-1` / `541d8a7b239d28306f770fb52113f7b5b5425ec9` (unchanged).
- Git status before: one modified `frontend/tsconfig.app.tsbuildinfo` plus pre-existing untracked files; prior S3-POL-A assessment and scope-resolution package already present as untracked.
- Git status after: unchanged except the single new correction report file added as untracked.
- Confirmation that all existing work was preserved: YES.
- Confirmation that no prohibited operation occurred: YES (no code/migration/DB/catalog/policy/function/role/grant/RLS/config/test change; no DB connection or SQL execution; no rehearsal/downgrade/deployment; no Git staging/commit/push/stash/reset/clean/branch switch; no owner approval or implementation authorization created).