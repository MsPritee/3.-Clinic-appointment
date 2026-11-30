# CF-SEC-1-C — G2 Evidence Baseline Runbook (review draft)

**Status:** PREPARED FOR REVIEW — NOT EXECUTED. Execution blocked by OD-5 and by absence of an authorized disposable role-separated PostgreSQL instance.
**Environment statement:** No database was started. No SQL, psql, Alembic, migration, role, grant, policy or test command was executed in preparing or reviewing this runbook. No production system was contacted.
**Purpose:** Define exactly what will be captured, under what authorization, with what safety constraints, for the G2 evidence baseline and the 29-vs-30 policy reconciliation.

---

## 0. Execution authorization gate (OD-5) — NOT SATISFIED

The runbook itself grants **no** permission. OD-5 must be explicitly approved with all four scope distinctions recorded in `CF_SEC_1_B_OWNER_DECISION_RECORD.md` §3:

| # | Required explicit distinction | Current state |
|---|---|---|
| 1 | Permission to create/use a disposable test database | **NOT GRANTED** |
| 2 | Permission to execute the specified read-only evidence commands | **NOT GRANTED** |
| 3 | No permission to modify migrations, schemas, roles or policies | **Constraint pending record in approval** |
| 4 | No production database access | **Constraint pending record in approval** |

**Stop condition:** if any of 1–2 is not granted, or 3–4 is not recorded, do not execute any command in §3. ANCHOR-6 (read-only verification role/grant) remains blocked by OD-5 and is not provisioned by this runbook.

---

## 1. Preconditions (all must be checked before §3)

- [ ] OD-5 approval recorded with the four distinctions above.
- [ ] Target is a **disposable** PostgreSQL 17 instance containing no production data.
- [ ] Target DSN is not a production DSN; database name follows a disposable convention (e.g. `clinicflow_g2_*`).
- [ ] Migrations were applied earlier by the authorized migrator role; this runbook does **not** apply migrations.
- [ ] Evidence directory allocated: `var/evidence/g2-baseline-<YYYY-MM-DD>/`.
- [ ] Named operator and reviewer recorded in the evidence index.

### 1.1 Mandatory identity preflight (read-only)

Before any capture, confirm the target:

```powershell
psql "$env:DATABASE_URL" -Atc "SELECT current_database(), current_user, inet_server_addr(), inet_server_port();"
```

If the database name does not match the disposable convention, if the address resolves to a production host, or if the operator cannot positively identify the target as disposable — **stop**.

### 1.2 Read-only session constraint

All capture commands run in a session with:

```sql
SET default_transaction_read_only = on;
```

This is a session-local setting; it does not modify database state. Any command that writes, creates, alters, drops, grants or revokes is outside this runbook's scope and must not be executed.

---

## 2. Evidence index template (complete during execution, not now)

Create `var/evidence/g2-baseline-<date>/INDEX.md`:

```
| EvID | Source command (§3) | Output file | SHA-256 | Captured at (UTC) | Captured by | Reviewed by |
|---|---|---|---|---|---|---|
| E-01 | §3.1 | head.txt | | | | |
| E-02 | §3.2 | rls_flags.txt | | | | |
| E-03 | §3.3 | policies.txt | | | | |
| E-04 | §3.4 | roles.txt | | | | |
| E-05 | §3.5 | memberships.txt | | | | |
| E-06 | §3.6 | privileges.txt | | | | |
| E-07 | §3.7 | outbox.txt | | | | |
```

Hash command (run after capture): `Get-FileHash <file> -Algorithm SHA256`.

Without an anchor (ANCHOR-1–7), the best attainable evidence disposition remains `INCOMPLETE — BLOCKED`; do not label any output `MEETS CONTRACT`.

---

## 3. Capture commands (read-only; execute only after §0 and §1 pass)

```powershell
# 3.1 Migration head — G2-01
alembic current > var/evidence/g2-baseline-<date>/head.txt

# 3.2 RLS flags — G2-03
psql "$env:DATABASE_URL" -c "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind='r' ORDER BY relname;" > .../rls_flags.txt

# 3.3 Policies — G2-02 / G2-04
psql "$env:DATABASE_URL" -c "SELECT schemaname, tablename, policyname, roles, cmd FROM pg_policies WHERE schemaname='public' ORDER BY tablename, policyname;" > .../policies.txt
psql "$env:DATABASE_URL" -c "SELECT count(*) AS policy_count FROM pg_policies WHERE schemaname='public';" > .../policy_count.txt

# 3.4 Roles and attributes — G2-04 / G2-16
psql "$env:DATABASE_URL" -c "SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolbypassrls, rolcanlogin FROM pg_roles WHERE rolname LIKE 'clinicflow%' ORDER BY rolname;" > .../roles.txt

# 3.5 Memberships — G2-04
psql "$env:DATABASE_URL" -c "SELECT r.rolname AS role, m.rolname AS member FROM pg_auth_members am JOIN pg_roles r ON r.oid=am.roleid JOIN pg_roles m ON m.oid=am.member ORDER BY r.rolname, m.rolname;" > .../memberships.txt

# 3.6 Privilege matrix — G2-04 / G2-16
psql "$env:DATABASE_URL" -c "SELECT table_name, has_table_privilege('clinicflow_rls_runtime', table_name, 'SELECT') AS sel, has_table_privilege('clinicflow_rls_runtime', table_name, 'INSERT') AS ins, has_table_privilege('clinicflow_rls_runtime', table_name, 'UPDATE') AS upd, has_table_privilege('clinicflow_rls_runtime', table_name, 'DELETE') AS del FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name;" > .../privileges.txt

# 3.7 Outbox state (counts only; never select body) — AF-14 context
psql "$env:DATABASE_URL" -c "SELECT count(*) AS outbox_rows, count(*) FILTER (WHERE sent_at IS NULL) AS unsent FROM notification_outbox;" > .../outbox.txt
```

**Never select `notification_outbox.body`, token columns, secret columns or PII columns.**

---

## 4. G2 coverage of this baseline

This baseline can inform only the catalog-level criteria:

| Criterion | Addressed by §3 | Status after baseline |
|---|---|---|
| G2-01 migration head | §3.1 | Can be evaluated |
| G2-02 policy count reconciliation | §3.3 + §5 | Can be evaluated only after written reconciliation |
| G2-03 RLS/forced counts | §3.2 | Can be evaluated |
| G2-04 roles, memberships, grants, no PUBLIC | §3.4–3.6 | Can be evaluated |
| G2-16 restricted runtime (partial: ACL matrix) | §3.4–3.6 | Partially; negative probes still required |

**Not addressed by this baseline:** G2-05–G2-15, G2-17–G2-20 (proof validation, forgery negatives, cross-tenant, revocation, pool, concurrency, error mapping, HTTP suite, CI suite, retention, patient residual). Those remain `NOT RUN`. Capturing this baseline does not close G2.

---

## 5. Reconciliation: 29 vs 30 policies

Source positions: overall audit records a source-reconstructed **29** (after `c2e8b47f1a63` drops `platform_admin_read_self`); architecture text records **30**.

Procedure (during authorized execution only):
1. Record actual `pg_policies` count from §3.3.
2. Enumerate every policy row; map each to the migration that created it (include dropped/renamed policies in the written history).
3. Write a disposition in `docs/security/CLINICFLOW_STATUS.md`, citing E-03/E-04 evidence IDs.
4. Leave G2-02 open until the written reconciliation is recorded and reviewed.

---

## 6. Post-execution reporting (not authorization)

- Save outputs and hashes; complete `INDEX.md`.
- Report actual counts and any discrepancy from expected 26 RLS / 0 forced / 29 policies.
- Do not infer N7 closure, G2 closure, Phase 1 authorization, or implementation permission from a successful capture.
- Any follow-up (roles/grants changes, verifier provisioning, cutover) requires its own authorization.

---

## 7. Review checklist (for owner / independent reviewer, before any execution)

- [ ] OD-5 approval exists with all four scope distinctions explicitly recorded.
- [ ] Disposable target identity confirmed by §1.1.
- [ ] Operator/reviewer named; evidence directory allocated.
- [ ] Read-only constraint understood; no DDL/DML, no production access.
- [ ] ANCHOR-6 remains blocked; no grant provisioning in this runbook.
- [ ] Reviewer accepts that this baseline does not close G2 and does not authorize Phase 1.

---

*Prepared 2026-11-25 for review. Not executed. No database started or contacted.*
