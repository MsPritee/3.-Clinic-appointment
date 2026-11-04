# SR-02 Phase 0, Slice 0A — Runtime Login Role Hardening (0.4)

**Status:** **IMPLEMENTED** and **VERIFIED** on the disposable database only.
**Date:** 2026-10-31
**Authorisation:** project owner approved beginning Phase 0 in small, independently verified
slices. This slice is **0.4 only** (`clinicflow_rls_runtime` hardening). No other Phase 0 item,
no Phase 1 trusted context, and no other security boundary was changed.
**Review record:** `docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md` §3.2 (item 0.4),
`docs/security/STAGE4_SECURITY_REMEDIATION.md` §13.
**Gate:** G2 remains **`PARTIAL`**.

---

## 1. Scope and authorisation

| Authorised | Not authorised / not done |
|---|---|
| Read-only baseline inspection | Audit policy / SR-02a / R14 |
| Harden `clinicflow_rls_runtime` (0.4) | Platform or auth roles/DSNs (0.2, 0.3) |
| One reversible Alembic migration | Guard-GUC removal (0.5) |
| Focused tests on the disposable DB | Auth-session DML revocation (0.6) |
| Migration apply/downgrade on the disposable DB | F1/F12–F15 grants, `auth_sessions` grants |
| Update the tracker and this record | `FORCE RLS`, Phase 1, any policy/ownership change |

The runtime role keeps `LOGIN`, its `clinicflow_app` membership, and all existing table/function
grants. `rolinherit` was deliberately **not** changed.

---

## 2. Environment

| Item | Value |
|---|---|
| Container | `clinicflow-rls-test` (`postgres:16`), host `127.0.0.1:55432` → container `5432` |
| Database | `clinicflow_rls_test` |
| Admin / migration login | `clinicflow_test_admin` (SUPERUSER, test-only) |
| Runtime login | `clinicflow_rls_runtime` |
| Policy role | `clinicflow_app` (NOLOGIN) |
| Definer | `clinicflow_definer` (NOLOGIN, BYPASSRLS) |
| Host `5432` | **Never used.** Only the native `postgresql-x64-17` service listens there; it was not touched. `chalkmate-postgres` was not started or touched. |

At the start of the slice the Docker daemon was not running and the container was exited. Docker
Desktop was started and the existing container `clinicflow-rls-test` was started. This changed
runtime state, not repository or hosted-system state.

All DB commands targeted `127.0.0.1:55432` only.

---

## 3. Baseline (captured before any change)

**Alembic head:** `d9c2e4b17f60`

| Role | LOGIN | SUPER | INHERIT | CREATEROLE | CREATEDB | BYPASSRLS |
|---|---|---|---|---|---|---|
| `clinicflow_app` | no | no | yes | no | no | no |
| `clinicflow_definer` | no | no | no | no | no | **yes** |
| `clinicflow_rls_runtime` | **yes** | no | no | **yes** | **yes** | no |

Memberships (unchanged target):

| Member | Granted role | inherit_option | set_option | admin_option |
|---|---|---|---|---|
| `clinicflow_rls_runtime` | `clinicflow_app` | true | true | false |
| `clinicflow_test_admin` | `clinicflow_app` | true | true | false |

Other baseline facts:

- Schema privileges: runtime `USAGE` on `public` and `app`; **no `CREATE`** on either.
- Database privileges: runtime `CONNECT=true`, `TEMP=true`, `CREATE=false`.
- Runtime owns **0** relations.
- Table grants are held by `clinicflow_app` and inherited: DELETE 19, INSERT 25, SELECT 27,
  UPDATE 24.
- Policies: 30; RLS-enabled tables: 26; forced: 0.
- `app.auth_credential_for_login(text)` executable by runtime: **true** (unchanged by this slice).
- Tenant baseline with the Sunrise owner context: **24 patients** visible.

### 3.1 Dependency check (why 0.4 is safe)

| Consumer | Role used | Needs CREATEROLE/CREATEDB? |
|---|---|---|
| `tests/conftest.py::_recreate_database()` | `TEST_DATABASE_URL` = `clinicflow_test_admin` | No (admin is SUPERUSER) |
| `tests/conftest.py::_migrate()` / `alembic/env.py` | `DATABASE_MIGRATION_URL` = `clinicflow_test_admin` | No |
| `test_stage4_functions.py` probe DB and migration round-trip | admin URL for DDL/migrations; runtime only for queries | No |
| Seed (`app/cli.py`) | admin session | No |
| Application runtime (`DATABASE_URL`) | `clinicflow_rls_runtime` | No DDL anywhere in `backend/app` |
| RLS migration `GRANT clinicflow_app TO <runtime>` | executed by admin | No |

Grep over `backend/app` and `backend/tests` found no runtime DDL except the admin-driven
`CREATE/DROP DATABASE` blocks above. **Decision: safe to implement 0.4.**

---

## 4. Change implemented

**New migration:** `backend/alembic/versions/b1d4f6a90c72_sr02_phase0_0a_harden_runtime_role.py`

| Field | Value |
|---|---|
| Revision | `b1d4f6a90c72` |
| Down revision | `d9c2e4b17f60` |
| Revision slug | `sr02_phase0_0a_harden_runtime_role` |
| Head before | `d9c2e4b17f60` |
| Head after | `b1d4f6a90c72` |

Upgrade (proposed = executed text):

```sql
ALTER ROLE <runtime> NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS;
```

Post-check in the migration fails if any of `rolsuper`, `rolcreaterole`, `rolcreatedb`,
`rolbypassrls` remains true.

Downgrade restores **only** the two attributes this migration changed:

```sql
ALTER ROLE <runtime> NOSUPERUSER CREATEROLE CREATEDB NOBYPASSRLS;
```

`SUPERUSER` and `BYPASSRLS` are never granted, because the role never had them.

Role resolution: `DATABASE_RUNTIME_ROLE` if set, otherwise `clinicflow_rls_runtime`; validated
against `^[a-zA-Z_][a-zA-Z0-9_]{0,62}$`; the migration raises a clear error if the role is missing.

---

## 5. Verification results

### 5.1 After upgrade (actual runtime login)

| Check | Expected | Observed |
|---|---|---|
| `rolsuper` | false | false |
| `rolcreaterole` | false | false |
| `rolcreatedb` | false | false |
| `rolbypassrls` | false | false |
| `rolcanlogin` | true | true |
| `rolinherit` | false (unchanged) | false |
| `CREATE ROLE` | denied 42501 | denied 42501 |
| `CREATE DATABASE` | denied 42501 | denied 42501 |
| `pg_has_role(current_user, 'clinicflow_app', 'MEMBER')` | true | true |
| `has_table_privilege(..., 'public.patients', 'SELECT')` | true | true |
| `has_function_privilege(..., F1, 'EXECUTE')` | true | true |
| `has_schema_privilege(public/app, 'CREATE')` | false / false | false / false |
| `CONNECT` / `TEMP` | true / true | true / true |
| Relations owned by runtime | 0 | 0 |
| Sunrise owner context, `patients` count | 24 | 24 |

Unchanged baseline facts re-measured after upgrade: membership row identical
(`inherit_option=true`), table-grant counts 19/25/27/24, policies 30, RLS tables 26, forced 0.

### 5.2 Tests (sequential, one process at a time)

| Run | Command target | Result |
|---|---|---|
| Focused | `tests/test_sr02_phase0_0a.py` | **5 passed** |
| Related subset | `test_startup.py test_rls_migration.py test_request_context.py test_stage4_functions.py` | **68 passed, 21 skipped, 1 xfailed in 43.57s** |
| Full suite | `pytest` (single process, disposable DB) | **218 passed, 49 skipped, 1 xfailed in 33.89s** |
| Lint | `ruff check` on the two changed Python files | **All checks passed** |

The previous full-suite baseline was `213 passed, 49 skipped, 1 xfailed`; this slice adds 5
passing tests. Skips and the xfail are the pre-existing platform/worker/Stage 4b–4c set and are
unchanged.

Focused coverage:

1. runtime role attributes are hardened;
2. membership and effective grants are unchanged;
3. runtime cannot create a role (SQLSTATE 42501);
4. runtime cannot create a database (SQLSTATE 42501);
5. normal login and tenant reads still work (`/auth/me`, Sunrise patient list).

One iteration was needed: the first `/auth/me` assertion read `email` at the top level; the
response nests it under `user`. The test was corrected to `["user"]["email"]`; no application
code was changed.

Note: the Stage 4a probe inside `test_stage4_functions.py` downgrades to `b4e7c2a91d38` and
re-upgrades to head. Because role attributes are cluster-global, this temporarily restores
`CREATEROLE`/`CREATEDB` during that test and re-hardens them on re-upgrade. The final state after
every run was re-checked and is hardened.

### 5.3 Final state after all runs

```text
head = b1d4f6a90c72
clinicflow_rls_runtime: LOGIN=t SUPER=f INHERIT=f CREATEROLE=f CREATEDB=f BYPASSRLS=f
membership runtime -> clinicflow_app: inherit_option=t (unchanged)
table grants: DELETE 19 / INSERT 25 / SELECT 27 / UPDATE 24 (unchanged)
policies=30  rls_tables=26  forced=0
probe roles/databases left behind: 0
```

---

## 6. Downgrade verification

1. `alembic downgrade d9c2e4b17f60` ran only this revision
   (`b1d4f6a90c72 -> d9c2e4b17f60`); no unrelated migration was downgraded.
2. Observed after downgrade: head `d9c2e4b17f60`; runtime `CREATEROLE=true`, `CREATEDB=true`;
   `SUPERUSER=false`, `BYPASSRLS=false`; `LOGIN=true`, `INHERIT=false`.
3. Membership and all grant counts were unchanged (same as baseline).
4. As expected, with the attributes restored the probe statements succeeded, creating
   `sr02_probe_role_c041710e` and `sr02_probe_db_c34cb2c8` on the disposable cluster. Both were
   dropped immediately as admin, and a follow-up query confirmed `0` matching probe roles and `0`
   matching probe databases.
5. `alembic upgrade head` was re-applied and the hardened state re-verified.
6. The final full-suite run also exercised downgrade/upgrade via the Stage 4a probe and ended at
   head with the role hardened.

Downgrade is therefore functionally correct and restores exactly the pre-slice attributes.
It is still a **security rollback**: it re-opens `CREATEROLE`/`CREATEDB` on the runtime login and
should require a named approver.

---

## 7. Files changed

| File | Change |
|---|---|
| `backend/alembic/versions/b1d4f6a90c72_sr02_phase0_0a_harden_runtime_role.py` | **New** — reversible 0.4 migration |
| `backend/tests/test_sr02_phase0_0a.py` | **New** — 5 focused runtime-role tests |
| `docs/security/SR02_PHASE0_SLICE_0A.md` | **New** — this record |
| `docs/security/STAGE4_SECURITY_REMEDIATION.md` | Updated status summary, residual note, and §13 |

No application code changed. No other migration was added or edited.

---

## 8. Confirmation that no other security boundary changed

- `audit_isolation`, `platform_admin_read_self`, and `platform_admins` grants: **untouched**.
- F1 and F12–F15 grants: **untouched**.
- `auth_sessions` / `auth_tokens` grants: **untouched**.
- Guard trigger and `app.allow_user_security_update`: **untouched**.
- `SECURITY DEFINER` functions and ownership: **untouched**.
- RLS policy count/text, RLS-enabled tables, `FORCE RLS`: **untouched**.
- `rolinherit`, role memberships, table/function/schema/database grants, ownership: **untouched**.
- No application configuration, DSN, or route changed.
- No production or shared database was accessed; host port 5432 was never used.
- No commit, push, or deployment.

Repository state outside the four files above is unchanged.

---

## 9. Is Slice 0A safe to approve as complete?

**Yes, with two conditions.**

Why it is safe:

- The only persistent security change is the removal of four cluster-level attributes from one
  login role; the role already lacked `SUPERUSER`/`BYPASSRLS` and keeps all tenant privileges.
- The change is reversible and was verified in both directions on the disposable database.
- Bootstrap, migrations, seeding, and the Stage 4a probe all run as the admin role; no runtime
  dependency on `CREATEROLE`/`CREATEDB` exists.
- Full regression suite is green (218 passed, 49 skipped, 1 xfailed), including normal login and
  tenant reads.

Conditions:

1. **Treat downgrade as a security event.** It restores `CREATEROLE`/`CREATEDB`; require a named
   approver and re-upgrade immediately.
2. **Do not overstate the result.** This closes cluster-level DDL capability only. Tenant-context
   forgery (the SR-02 root cause) still works with the runtime credential until Phase 1, so G2
   remains `PARTIAL` and Phase 0 items 0.1–0.3 and 0.5–0.8 still need separate approval.

**Slice 0A: complete and safe to approve.**
