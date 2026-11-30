# ClinicFlow TN-01 — Disposable Database Verification Plan

**Date:** 2026-11-24
**Status:** PLAN ONLY — NOT EXECUTED, NOT AUTHORIZED TO EXECUTE
**Parent investigation:** `docs/audits/CLINICFLOW_TN01_RLS_AUTHORITY_DEEP_DIVE.md`

> This document is a planning artifact for a **future, separately authorized** verification session. It contains no execution results. No database connection, SQL execution, migration, test, service start, or configuration change has been performed. All catalog queries below are **SELECT-only** catalog inspections and are **not to be executed** without explicit authorization against a verified disposable database.
>
> **Core finding remains open:** the trusted ledger exists in source, but current tenant-data RLS policies still derive tenant authority from caller-settable GUCs (24 of 33 current policies at source level). This plan does not weaken, retract, or overstate that finding, and it does not implement a fix.

---

## 1. Purpose and scope

1.1 Define mandatory identity and safety preflight checks before any catalog read or two-tenant test.
1.2 Review and reuse the SELECT-only catalog queries Q-01…Q-12 (plus Q-09a…Q-09d) from the parent report, with privileges, expected output, interpretation, and limitations.
1.3 Group the existing test IDs T-01…T-28 into execution phases and identify the minimum release-blocking set.
1.4 Define acceptance gates for any future remediation, without deciding the owner's open architectural decisions.

### 1.3 Evidence layers kept separate

1. Intended architecture (design documents).
2. Source implementation (code and migration text).
3. Migration-defined database state (what an applied migration would create).
4. Actual database catalog — **NOT VERIFIED** in this plan.
5. Runtime behavior — **NOT VERIFIED** in this plan.

Evidence labels: **CONFIRMED STATIC**, **DOCUMENTED DESIGN**, **INFERRED**, **NOT VERIFIED**, **CONTRADICTED**.

---

## 2. Database identity and safety prerequisites (B1)

### 2.1 Authorization record — mandatory before any connection

A separately issued authorization record must exist and must explicitly state, at minimum:

| Field | Requirement |
|---|---|
| Environment identifier | A unique, recorded disposable environment ID (e.g. a ticket/run identifier). **A database name is never sufficient evidence of disposability.** |
| Exact database name | Must match the authorized value exactly. |
| Exact host | Must match the authorized host exactly (expected local disposable host from the project's test contract: `127.0.0.1`). |
| Exact port | Must match the authorized port exactly (expected disposable test port from `backend/tests/conftest.py:25-35`: `55432`). |
| Authorized owner | The role expected to own the target database. |
| Allowed connection roles | Explicitly enumerated read-only/admin test roles. |
| Time window / expiry | The authorization must have a defined validity period. |
| Named approver | The owner or delegate authorizing this specific verification session. |

**Stop condition (S-0):** if any field is missing, contradictory, or inferred from a filename or convention, **stop**. Do not connect.

### 2.2 Preflight identity checks (read-only, first statements of any authorized session)

| ID | Check (read-only) | Expected safe result | Stop condition |
|---|---|---|---|
| P-01 | `SELECT current_database();` | Exact authorized database name | Any mismatch |
| P-02 | `SELECT session_user;` | Exact authorized login role | Any mismatch or unexpected role |
| P-03 | `SELECT current_user;` | Exact authorized effective role; note any `SET ROLE` state | Any unexplained difference from `session_user` |
| P-04 | `SELECT inet_server_addr(), inet_server_port();` | Authorized host and port | Any other address/port — especially a production endpoint |
| P-05 | `SELECT version();` | Expected disposable PostgreSQL major version (project docs reference PostgreSQL 16) | Unexpected major version |
| P-06 | `SELECT count(*) FROM alembic_version;` and `SELECT version_num FROM alembic_version;` | Exactly one row, expected head (`b5c100000001` or the explicitly approved environment head) | Zero, multiple, or unknown revision |
| P-07 | `SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = current_database();` | Authorized database owner | Any unexpected owner |
| P-08 | `SELECT rolname, rolsuper, rolbypassrls, rolcanlogin FROM pg_roles WHERE rolname = current_user;` | Test role without superuser/BYPASSRLS unless explicitly authorized for catalog access | Unexpected privilege elevation |
| P-09 | Synthetic-data attestation check (read-only): confirm clinic slugs/patient emails belong to the documented synthetic seed set (e.g. `sunrise`, `lakeside`, `*.demo`); no real names, phone numbers, or emails | All rows clearly synthetic | **Any real-looking patient data → immediate stop and report** |
| P-10 | Credential provenance attestation | Written confirmation that no production/staging password, token, DSN, or service-account value is reused in this environment | Any uncertainty → stop |
| P-11 | Isolation attestation | Written confirmation that the cluster is disposable and network-isolated from production/staging | Any uncertainty → stop |
| P-12 | Environment match | `current_database()`, `session_user`, host and port all match the authorization record and the project's disposable contract (`127.0.0.1:55432`, `clinicflow_rls*` prefix) simultaneously | Any single mismatch → stop |

### 2.3 Hard stop conditions

Stop the session immediately if any of the following occurs:

1. Any identity check P-01…P-08 is missing, contradictory, or inconclusive.
2. The database name matches the disposable convention but host/port/owner do not.
3. Any real patient data is suspected (P-09).
4. Any production credential or secret reuse is suspected (P-10).
5. The migration head does not match the authorized revision (P-06).
6. The connected role unexpectedly has `SUPERUSER` or `BYPASSRLS` (P-08), unless the authorization record explicitly scopes an elevated catalog-inspection role and the limitation is recorded.
7. Any operation in this plan would require DDL, DML, transaction control, role change, or configuration modification.

**Never infer that a database is disposable from its name, port, or seed content alone.** The authorization record plus multiple independent identity checks are required.

---

## 3. Catalog verification query plan (B2)

All queries are **SELECT-only** catalog reads. They are reproduced/reviewed from the parent report (§10) and **must not be executed** without the preflight in §2 passing and separate authorization. Q-09a…Q-09d were added in the correction pass to resolve PUBLIC-EXECUTE detection ambiguity.

### 3.1 Coverage map

| Required coverage | Query |
|---|---|
| Migration head | Q-01 / P-06 |
| Tenant-table inventory | Q-02, Q-12 |
| RLS and FORCE RLS flags | Q-02, Q-12 |
| `pg_policies` and expressions | Q-03 |
| Policy roles and commands | Q-03 |
| Function definitions | Q-05 |
| SECURITY DEFINER attributes | Q-04, Q-09b |
| Function owners | Q-04, Q-09b |
| `proconfig` / search paths | Q-04, Q-09b |
| Function ACLs and PUBLIC EXECUTE | Q-09, Q-09a |
| Role attributes | Q-06 |
| Role memberships (incl. transitive) | Q-07, Q-09c |
| Table/schema grants | Q-08 |
| Default privileges | Q-11, Q-09d |
| Triggers | Q-10 |
| Trusted-ledger ownership and RLS state | Q-12 |

### 3.2 Per-query review

#### Q-01 — Migration head
```sql
SELECT version_num FROM alembic_version ORDER BY version_num;
```
- **Purpose:** verify exactly one applied head.
- **Read-only:** yes. **Privileges:** SELECT on `public.alembic_version`.
- **Expected output:** one row matching the authorized head.
- **Safe interpretation:** the deployed revision is the approved revision.
- **Security warning:** multiple rows, forks, missing/older head.
- **Cannot prove:** that applied migration bodies produced the expected objects (use Q-02…Q-12), or that no manual DDL was applied afterwards.
- **Elevated access:** normally not needed.

#### Q-02 — Tenant tables, RLS and FORCE flags
```sql
SELECT n.nspname AS schema, c.relname AS table_name,
       c.relrowsecurity AS rls_enabled,
       c.relforcerowsecurity AS force_rls,
       pg_get_userbyid(c.relowner) AS owner
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname IN ('public','app_private') AND c.relkind = 'r'
ORDER BY 1, 2;
```
- **Purpose:** enumerate tables and their RLS/FORCE flags and owners.
- **Read-only:** yes. **Privileges:** catalog SELECT.
- **Expected output:** the 28 public tenant tables RLS-enabled; ledger tables present and definer-owned-with-DML-only.
- **Safe interpretation:** `force_rls = false` is the current documented design state but must be an explicit accepted risk, not treated as safe by default.
- **Security warning:** any tenant table with `rls_enabled = false`; unexpected owner; FORCE enabled without tested definer exemptions.
- **Cannot prove:** policy correctness (Q-03), or runtime row visibility (T-series).
- **Elevated access:** may be needed to see all relations.

#### Q-03 — Policies, roles and expressions
```sql
SELECT schemaname, tablename, policyname, cmd, roles,
       pg_get_expr(polqual, polrelid) AS using_expr,
       pg_get_expr(polwithcheck, polrelid) AS with_check_expr
FROM pg_policies
WHERE schemaname IN ('public','app_private')
ORDER BY tablename, policyname;
```
- **Purpose:** determine the deployed authority source of every policy.
- **Read-only:** yes. **Privileges:** SELECT on `pg_policies` (public).
- **Expected output (TN-01 baseline):** tenant expressions contain `app.current_clinic_id()` / `app.current_user_id()`; four auth policies contain `app.trusted_user_id()`.
- **Safe interpretation after remediation:** tenant predicates reference trusted getters with fail-closed guards.
- **Security warning:** `USING (true)`, `current_setting(`, or `app.current_*` on tenant tables; missing `IS NOT NULL` guards; unexpected roles.
- **Cannot prove:** runtime behavior, policy combination effects under concurrent sessions, or that a forged GUC is ignored — that requires T-11…T-13.
- **Elevated access:** normally not needed.

#### Q-04 — Function security attributes, owners and search paths
```sql
SELECT n.nspname AS schema, p.proname AS function_name,
       pg_get_function_identity_arguments(p.oid) AS args,
       pg_get_userbyid(p.proowner) AS owner,
       p.prosecdef AS security_definer,
       p.proconfig AS set_config
FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname IN ('app','app_private','public')
ORDER BY 1, 2, 3;
```
- **Purpose:** verify definer flags, owner, pinned `search_path`.
- **Read-only:** yes. **Privileges:** catalog SELECT.
- **Expected output:** definer functions owned by `clinicflow_definer`, `prosecdef = true`, `proconfig` containing `search_path=pg_catalog, public`; `app.current_*` remain invoker by design.
- **Security warning:** unexpected owner, missing `proconfig`, SECURITY DEFINER on an unexpected function.
- **Cannot prove:** function body correctness (Q-05) or effective privileges (Q-09 family).
- **Elevated access:** may be needed for full visibility.

#### Q-05 — Function definitions
```sql
SELECT n.nspname, p.proname, pg_get_functiondef(p.oid) AS definition
FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname IN ('app','app_private')
ORDER BY 1, 2;
```
- **Purpose:** compare deployed getter/ledger logic with the traced source (parent report §6).
- **Read-only:** yes. **Privileges:** `pg_get_functiondef` callable by public; treat output as sensitive implementation detail.
- **Expected output:** trusted getters read `app_private.request_context` only, filtered by backend PID, expiry and kind.
- **Security warning:** any getter reading a GUC; presence of `current_setting('app.context_nonce')` (documented but absent in source — CONTRADICTED).
- **Cannot prove:** runtime values of ledger rows; whether a specific caller can write the ledger.
- **Elevated access:** not normally needed.

#### Q-06 — Role attributes
```sql
SELECT rolname, rolsuper, rolinherit, rolcreaterole, rolcreatedb,
       rolcanlogin, rolbypassrls
FROM pg_roles WHERE rolname LIKE 'clinicflow%' ORDER BY rolname;
```
- **Purpose:** verify restricted runtime and definer role contract.
- **Read-only:** yes. **Privileges:** catalog SELECT.
- **Expected output:** runtime `rolbypassrls = false`, `rolsuper = false`; definer `rolcanlogin = false`, `rolbypassrls = true`, no create privileges.
- **Security warning:** runtime with BYPASSRLS or SUPERUSER — total RLS bypass.
- **Cannot prove:** memberships (Q-07) or object grants (Q-08).
- **Elevated access:** not normally needed.

#### Q-07 — Role memberships
```sql
SELECT r.rolname AS granted_role, m.rolname AS member, g.rolname AS grantor
FROM pg_auth_members am
JOIN pg_roles r ON r.oid = am.roleid
JOIN pg_roles m ON m.oid = am.member
JOIN pg_roles g ON g.oid = am.grantor
ORDER BY 1, 2;
```
- **Purpose:** detect privilege inheritance, including definer membership.
- **Read-only:** yes. **Privileges:** catalog SELECT.
- **Expected output:** no membership granting `clinicflow_definer` to a login role.
- **Security warning:** any login role inheriting BYPASSRLS or definer privileges.
- **Cannot prove:** non-inherited `INHERIT`/`NOINHERIT` effects for a specific session; use Q-09c for transitive closure.
- **Elevated access:** may be needed for complete visibility.

#### Q-08 — Table and schema grants
```sql
SELECT grantee, table_schema, table_name,
       string_agg(privilege_type, ',' ORDER BY privilege_type) AS privileges
FROM information_schema.role_table_grants
WHERE table_schema IN ('public','app_private')
GROUP BY grantee, table_schema, table_name
ORDER BY grantee, table_name;
```
- **Purpose:** verify least privilege; no runtime access to `app_private`.
- **Read-only:** yes. **Privileges:** shows grants visible to current user; elevated role may be needed for completeness.
- **Expected output:** narrow grants per migration; no broad DML to `clinicflow_app`.
- **Security warning:** `SELECT,INSERT,UPDATE,DELETE ON ALL TABLES` to `clinicflow_app`; any `app_private` grant to a non-definer.
- **Cannot prove:** inherited access via role membership (Q-07/Q-09c).

#### Q-09 — Function EXECUTE privileges, PUBLIC-explicit (corrected)
```sql
SELECT n.nspname AS schema, p.proname AS function_name,
       pg_get_function_identity_arguments(p.oid) AS args,
       pg_get_userbyid(p.proowner) AS owner,
       CASE WHEN e.grantee = 0 THEN 'PUBLIC'
            WHEN e.grantee IS NULL THEN '(no explicit ACL entry)'
            ELSE e.grantee::regrole::text END AS grantee_identity,
       e.grantee AS grantee_oid,
       e.privilege_type,
       CASE WHEN p.proacl IS NULL THEN 'NULL ACL: default EXECUTE to PUBLIC applies'
            ELSE 'explicit ACL present' END AS acl_state
FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
LEFT JOIN LATERAL aclexplode(p.proacl) e ON true
WHERE n.nspname IN ('app','app_private')
  AND (e.privilege_type = 'EXECUTE' OR e.privilege_type IS NULL)
ORDER BY 1, 2, 3, 5;
```
- **Purpose:** identify explicit EXECUTE grantees including the PostgreSQL `PUBLIC` pseudo-role (OID 0) and NULL-ACL default EXECUTE.
- **Read-only:** yes. **Privileges:** catalog SELECT; `aclexplode` public.
- **Expected output:** no `PUBLIC` or NULL-ACL definer; auth-only / platform-only / public-only allowlists.
- **Security warning:** `PUBLIC` EXECUTE, NULL ACL on a definer, or unexpected named grantee.
- **Cannot prove:** effective inherited privileges; privileges of a role other than the connected one; default-privilege provenance. Use Q-09a…Q-09d.
- **Elevated access:** may be needed for full ACL visibility.

#### Q-09a — Raw explicit ACL entries
```sql
SELECT p.oid AS function_oid, n.nspname AS schema, p.proname AS function_name,
       pg_get_function_identity_arguments(p.oid) AS args,
       p.proacl AS raw_acl, a.privilege_type, a.is_grantable,
       a.grantee AS grantee_oid,
       CASE WHEN a.grantee = 0 THEN 'PUBLIC' ELSE a.grantee::regrole::text END AS grantee_identity
FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
LEFT JOIN LATERAL aclexplode(p.proacl) a ON true
WHERE n.nspname IN ('app','app_private')
ORDER BY 1, 5, 7;
```
- **Purpose:** independent audit of Q-09's interpretation. **Read-only:** yes.
- **Cannot prove:** inherited privilege or default-privilege provenance. **Elevated access:** may be needed.

#### Q-09b — Owner and security attributes
```sql
SELECT n.nspname AS schema, p.proname AS function_name,
       pg_get_function_identity_arguments(p.oid) AS args,
       pg_get_userbyid(p.proowner) AS owner,
       CASE WHEN p.prosecdef THEN 'SECURITY DEFINER' ELSE 'SECURITY INVOKER' END AS security_mode,
       p.proconfig AS set_config, p.proacl IS NULL AS acl_is_null
FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname IN ('app','app_private') ORDER BY 1, 2, 3;
```
- **Purpose:** owner/definer/path/NULL-ACL check. **Read-only:** yes.
- **Cannot prove:** effective privileges under membership. **Elevated access:** catalog SELECT.

#### Q-09c — Transitive role memberships
```sql
WITH RECURSIVE membership AS (
    SELECT r.rolname AS role, m.rolname AS member, 1 AS depth
    FROM pg_auth_members am
    JOIN pg_roles r ON r.oid = am.roleid
    JOIN pg_roles m ON m.oid = am.member
    UNION ALL
    SELECT top.role, mid.rolname, mt.depth + 1
    FROM membership mt
    JOIN pg_auth_members am ON am.roleid = (SELECT oid FROM pg_roles WHERE rolname = mt.member)
    JOIN pg_roles mid ON mid.oid = am.member
    JOIN pg_roles top ON top.rolname = mt.role
    WHERE mt.depth < 16
)
SELECT role, member, depth FROM membership
WHERE role LIKE 'clinicflow%' ORDER BY role, depth, member;
```
- **Purpose:** detect indirect inheritance of elevated privileges.
- **Expected safe result:** no path from a login role to `clinicflow_definer`.
- **Read-only:** yes. **Cannot prove:** `INHERIT` effects for a specific session or object ACLs. **Elevated access:** may be needed.

#### Q-09d — Default privileges
```sql
SELECT pg_get_userbyid(d.defaclrole) AS owner_role,
       d.defaclnamespace::regnamespace::text AS schema,
       d.defaclobjtype AS object_type,
       d.defaclacl AS raw_default_acl,
       x.privilege_type,
       CASE WHEN x.grantee = 0 THEN 'PUBLIC' ELSE x.grantee::regrole::text END AS grantee_identity
FROM pg_default_acl d
LEFT JOIN LATERAL aclexplode(d.defaclacl) x ON true
ORDER BY 1, 2, 3, 6;
```
- **Purpose:** detect blanket future DML/EXECUTE grants (stale-script pattern).
- **Read-only:** yes. **Cannot prove:** existing object ACLs (Q-09/Q-09a) or other databases. **Elevated access:** may be needed.

#### Q-10 — Triggers
```sql
SELECT c.relname AS table_name, t.tgname AS trigger_name,
       pg_get_triggerdef(t.oid) AS definition
FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
WHERE NOT t.tgisinternal ORDER BY 1, 2;
```
- **Purpose:** verify `users_guard_security_columns` with `session_user = 'clinicflow_auth'` gate.
- **Read-only:** yes. **Privileges:** catalog SELECT.
- **Security warning:** missing/altered guard trigger. **Cannot prove:** trigger behavior under a specific session (runtime).
- **Elevated access:** may be needed.

#### Q-11 — Default privileges (companion to Q-09d)
```sql
SELECT pg_get_userbyid(defaclrole) AS owner, defaclobjtype AS object_type,
       defaclacl AS acl
FROM pg_default_acl ORDER BY 1, 2;
```
- **Purpose:** broad default-privilege detection. **Read-only:** yes.
- **Cannot prove:** materialized ACLs on existing objects. **Elevated access:** may be needed.

#### Q-12 — Trusted-ledger table ownership and RLS
```sql
SELECT n.nspname, c.relname, pg_get_userbyid(c.relowner) AS owner,
       c.relrowsecurity, c.relforcerowsecurity
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relname IN ('request_context','auth_session_context') ORDER BY 1, 2;
```
- **Purpose:** ledger tables present, RLS enabled, definer not owner (per `f0a7c3b91e4b:81-84`).
- **Read-only:** yes. **Security warning:** missing tables, definer ownership, RLS disabled.
- **Cannot prove:** ledger row contents or getter behavior at runtime (Q-05 / T-series).
- **Elevated access:** may be needed for `app_private`.

### 3.3 Catalog-plan limitation

Catalog verification can establish **what the database believes** — policy text, flags, grants, roles, functions. It **cannot** establish runtime behavior, effective privileges for an arbitrary unconnected role, or exploitability. Those require the two-tenant tests in §4, executed only after separate authorization.

---

## 4. Two-tenant negative test plan (B3)

Test IDs T-01…T-28 are preserved from the parent report (§11). Groups are new; test semantics are not weakened. **No test has been executed.**

### 4.1 Denial-outcome legend — outcomes are NOT interchangeable

| Symbol | Meaning | Evidence to capture |
|---|---|---|
| **HIDE** | `SELECT` returns zero rows | row count = 0, plus positive control showing own rows > 0 |
| **REJECT_WRITE** | DML affects zero rows or raises SQLSTATE | `ROWCOUNT = 0` or SQLSTATE `42501` / RLS violation |
| **FUNCTION_ERROR** | SECURITY DEFINER function raises authorization error | SQLSTATE `42501` and function name |
| **HTTP_REJECT** | Route rejects with 403/404 | status + generic error body; **this is app-layer only, not DB proof** |

### 4.2 Grouped test matrix

#### Group A — Identity/context establishment

| ID | Fixture | Role | Valid context state | Attack/action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-01 | Tenant A synthetic owner | runtime | A proof + A clinic | SELECT own patients | exactly A rows | positive control | row set | BOTH |
| T-02 | Tenant B synthetic owner | runtime | B proof + B clinic | SELECT own patients | B only, no A | positive control | row set | BOTH |

#### Group B — Missing/expired/revoked/malformed context

| ID | Fixture | Role | Context state | Action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-03 | A patient row exists | runtime | none | SELECT patients | 0 rows | HIDE | row count | DB |
| T-04 | expired ledger | runtime | expired | SELECT patients | 0 rows | HIDE | row count + expiry | DB |
| T-05 | revoked session | runtime | revoked | SELECT patients | 0 rows / 42501 | HIDE / FUNCTION_ERROR | SQLSTATE | DB |
| T-06 | invalid proof | runtime | invalid | `begin_request_context` | 42501 | FUNCTION_ERROR | SQLSTATE | DB |
| T-07 | replayed proof | runtime | replay | `begin_request_context` | 42501 | FUNCTION_ERROR | SQLSTATE | DB |
| T-08 | A user, B clinic | runtime | A user context | `begin_clinic_context(B)` | 42501 | FUNCTION_ERROR | SQLSTATE | DB |
| T-09 | A identity, B GUC | runtime | user context only | SELECT patients | 0 rows | HIDE | row count | DB |
| T-10 | public context for B | runtime | `kind='public'` | SELECT patients / clinics | no staff-visible tenant rows | HIDE | getter values + row count | DB |

#### Group C — GUC manipulation (core TN-01 detectors)

| ID | Fixture | Role | Context state | Attack action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-11 | A context + B clinic id | runtime | valid A ledger+GUC | `set_config('app.current_clinic_id', B, true)`; SELECT patients | never B rows | HIDE | row count, GUC value, ledger getter | DB |
| T-12 | B clinic id | runtime | **no ledger** | forge A clinic GUC; SELECT patients | 0 rows | HIDE | row count + no ledger row | DB |
| T-13 | B clinic id | runtime | **no ledger** | forge B clinic GUC; SELECT patients | 0 rows | HIDE | row count + no ledger row | DB |
| T-14 | other user id | runtime | A ledger | forge B `current_user_id`; SELECT users/sessions | 0 rows for B | HIDE | row count | DB |
| T-15 | A context | runtime | valid A | switch GUC A→B→A in one transaction | A only | HIDE | row counts per step | DB |
| T-16 | forced PID change | runtime | A context then `engine.dispose()` | re-query before replay | 0 rows | HIDE | PID values | DB |
| T-17 | reused pooled connection | runtime | fresh request | SELECT before context | 0 rows, no stale GUC | HIDE | GUC + row count | DB |
| T-18 | A HTTP session | authenticated | valid A | B id in URL/body/header | 404/403, no B data | HTTP_REJECT | status + body | HTTP |

#### Group D — SELECT isolation

| ID | Fixture | Role | Context | Action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-19 | A context, B patient id | runtime | valid A | SELECT B patient by id | 0 rows | HIDE | row count | BOTH |

#### Group E — INSERT isolation

| ID | Fixture | Role | Context | Action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-20 | A context, B clinic | runtime | valid A | INSERT patient with `clinic_id = B` | denied | REJECT_WRITE | SQLSTATE / row count | DB |

#### Group F — UPDATE isolation

| ID | Fixture | Role | Context | Action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-21 | A context, B appointment | runtime | valid A | UPDATE B appointment | 0 affected | REJECT_WRITE | rowcount / SQLSTATE | DB |

#### Group G — DELETE isolation

| ID | Fixture | Role | Context | Action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-22 | A context, B invoice/payment | runtime | valid A | DELETE B financial row | 0 affected | REJECT_WRITE | rowcount / SQLSTATE | DB |

#### Group H — Foreign-key isolation

| ID | Fixture | Role | Context | Action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-23 | A context, B child parent | runtime | valid A | INSERT B-owned child via FK | denied | REJECT_WRITE | SQLSTATE | DB |

#### Group I — SECURITY DEFINER boundaries

| ID | Fixture | Role | Context | Action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-24 | definer EXECUTE grantee | app/platform/public role | as designed | invoke F10b/F10c/F13/F14 with B identifiers only permitted projections | no tenant row access | FUNCTION_ERROR / HIDE | returned columns + SQLSTATE | DB |

#### Group J — Public booking boundaries

| ID | Fixture | Role | Context | Action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-25 | anonymous client | `clinicflow_app` runtime / public | anonymous | v1/v2 booking with B slug + A patient phone/email | no B patient PII in response | HTTP_REJECT / data assertion | response body + DB rows | BOTH |
| T-28 | B clinic id, A context | runtime | valid A | `begin_public_context(B)` then SELECT tenant tables | no B rows | HIDE | getter kind + row count | DB |

#### Group K — Background-worker boundaries

| ID | Fixture | Role | Context | Action | Expected | Denial type | Evidence | Layer |
|---|---|---|---|---|---|---|---|---|
| T-26 | tenant worker session | runtime | none / gate | SELECT central outbox | 0 rows | HIDE | row count | DB |
| T-27 | auth-worker session | `clinicflow_auth_worker` | none | SELECT tenant outbox | 0 rows | HIDE | row count | DB |

#### Group L — Connection pooling/reuse

Covered by T-16 and T-17 above; retained as a named group to preserve the original report's classification of those tests.

### 4.3 Minimum release-blocking set

The following are **mandatory** and must pass before any policy authority change can be accepted:

**T-11, T-12, T-13, T-19, T-20, T-21, T-22, T-23**

- T-11/T-12/T-13 detect whether tenant policies trust forged GUCs without trusted context.
- T-19…T-23 prove cross-tenant SELECT/INSERT/UPDATE/DELETE/FK denial at the **database layer**.
- HTTP-only results (T-18, T-25) are **additional**, not substitutes for the DB-layer set.
- No skipped security test is acceptable; a skip must be treated as a failure of the gate.

### 4.4 Required evidence for every executed test (future)

- Exact database identity fields from §2 (P-01…P-08) recorded with the run.
- Connected `session_user` / `current_user` and migration head.
- Forged GUC values and the getter values observed (`app.current_*` and `app.trusted_*`).
- Row counts, `ROWCOUNT`, or SQLSTATE — matched to the denial type in §4.1.
- Positive controls (T-01/T-02) proving the fixture data is visible with valid context.
- Statement that no data was modified outside the disposable test fixture.

---

## 5. Migration safety and acceptance gates (B4)

All gates are **future requirements**. None has been satisfied or waived by this plan.

| Gate | Requirement | Status |
|---|---|---|
| 1 | Catalog evidence (Q-01…Q-12 + Q-09a…Q-09d) captured and reviewed before any implementation | PENDING |
| 2 | Approved authoritative getter contract (**G-1**) | **UNRESOLVED — owner decision** |
| 3 | Approved `user`, `clinic`, and `public` context semantics (**G-2**), including row-kind behavior and B5 helper usage | **UNRESOLVED — owner decision** |
| 4 | Explicit disposition of stale `enable_rls.sql` (**G-3**: retire, rewrite, or formally scope) | **UNRESOLVED — owner decision** |
| 5 | Policy-family-specific migration batches; no blanket replacement of all policies | PENDING |
| 6 | Pre-change and post-change catalog snapshots for every batch | PENDING |
| 7 | Mandatory two-tenant negative tests (§4.3) executed per batch | PENDING |
| 8 | No skipped security tests; skips fail the gate | PENDING |
| 9 | Independent reviewer verification (not the implementer) | PENDING |
| 10 | Explicit owner approval for each authority-changing migration batch | PENDING |

**G-1, G-2 and G-3 are recorded as unresolved.** This plan does not decide them, recommend a specific choice as final, or authorize any implementation. The central finding — caller-settable GUC authority in tenant policies — is not reclassified, weakened, or resolved by this document.

---

## 6. Limitations of this plan

- No database was contacted; all catalog output described here is an **expected** result, not an observed one.
- No query in §3 or test in §4 has been executed.
- The authorization record, synthetic-data attestation, and disposable-environment attestation in §2 do not exist in this repository; they must be supplied by the owner in a future authorized session.
- Effective privileges inherited through role memberships and default privileges require combining Q-09/Q-09a/Q-09b/Q-09c/Q-09d; even then, evaluation for a role other than the connected one is outside the authorized read-only scope.
- Runtime exploitability of caller-settable GUCs remains **NOT VERIFIED** until T-11/T-12/T-13 are executed with proper positive controls.
- This plan does not change the parent report's conclusion: **TN-01 remains open**.

---

## 7. Final integrity statement for this planning task

This task created/modified only the two authorized documents: the corrected `CLINICFLOW_TN01_RLS_AUTHORITY_DEEP_DIVE.md` and this plan. No source, SQL, migration, test, CI, configuration, dependency, environment, or deployment file was changed. No database connection, SQL execution, test, build, lint, migration, service/container action, Git write, or secret-value inspection occurred. All newly specified catalog queries are **SELECT-only** and were **not executed**. No remediation was implemented and TN-01 remains open.
