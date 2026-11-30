# CF-SEC-1-C — G2 Evidence Baseline Report

**Date:** 2026-11-25
**Authorization:** OD-5 approved by owner on 2026-11-25 for evidence collection only.
**Runbook:** `docs/security/CF_SEC_1_C_G2_EVIDENCE_RUNBOOK.md`
**Evidence:** `var/evidence/g2-baseline-2026-11-25/INDEX.md` (E-00…E-12, SHA-256 + timestamps)
**Disposition vocabulary:** PASS (evidence supports criterion), FAIL (evidence contradicts criterion), PARTIAL (only part of criterion evidenced), BLOCKED (requires owner decision/authorization), NOT RUN (no evidence collected).

> **Correction note — 2026-11-25 (owner-approved D1/D2/D7).** The original capture record E-02 lists 29 public relations of which **28** have RLS enabled (`alembic_version` is `f|f`) and 0 are forced; policy count is 33. An earlier reading in this report described "29 RLS-enabled relations" and an `alembic_version` RLS anomaly. That was an interpretation error, not a change to evidence; the original evidence file and its SHA-256 are preserved unchanged. Source of correction: `docs/security/CF_SEC_1_C_O12_AND_METADATA_RESOLUTION.md` §3 and the O12 Stage-0 read-only probe. Current expected head is `b5c100000001` with `d2e4f7a1b903` retained as a historical checkpoint (owner decision D1).

---

## 1. Database identity and environment verification

| Item | Evidence | Value |
|---|---|---|
| Container | docker inspect | `clinicflow-rls-test`, image `postgres:16` (16.15), host `127.0.0.1:55432` |
| Database env | container env | `POSTGRES_DB=clinicflow_rls_test`, `POSTGRES_USER=clinicflow_test_admin` |
| Identity query | E-00 | `current_database()=clinicflow_rls_test`, `current_user=clinicflow_test_admin` |
| Disposable confirmation | container name + DB name + test credentials + `backend/tests/conftest.py` DSNs | Local disposable test cluster, not production |
| Data sample | read-only count query (not retained as evidence file) | 2 clinics / 215 appointments / 15 patients / 10 users — consistent with seeded demo/test data, not production |
| Read-only session | E-00 `current_setting('default_transaction_read_only')` | `on` |
| Other DBs present | read-only `pg_database` query | `clinicflow_rls_fresh`, `clinicflow_rls_pytest`, `clinicflow_rls_test`, `postgres`, templates — all local disposable |

**Stop conditions checked:** target positively identified as disposable; no unexpected production data; all capture commands read-only; no secrets/tokens/PII selected; no state modification attempted. None triggered.

---

## 2. Exact commands executed

All psql commands were run inside the disposable container with `PGPASSWORD=<test-only>` supplied via environment variable (not written to evidence) and `PGOPTIONS='-c default_transaction_read_only=on'`. DSNs/passwords are not recorded in evidence files.

1. **Identity preflight (E-00):** `psql -U clinicflow_test_admin -d clinicflow_rls_test -Atc "SELECT current_database(), current_user, inet_server_addr(), inet_server_port(), current_setting('default_transaction_read_only');"`
2. **Migration head (E-01):** from `backend/`, `DATABASE_URL=<disposable DSN>` `python -m alembic current`
3. **RLS flags (E-02):** `SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind='r' ORDER BY relname;`
4. **Policies (E-03):** `SELECT schemaname, tablename, policyname, roles, cmd FROM pg_policies WHERE schemaname='public' ORDER BY tablename, policyname;`
5. **Policy count (E-04):** `SELECT count(*) AS policy_count FROM pg_policies WHERE schemaname='public';`
6. **Roles (E-05):** `SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolbypassrls, rolcanlogin FROM pg_roles WHERE rolname LIKE 'clinicflow%' ORDER BY rolname;`
7. **Memberships (E-06):** `SELECT r.rolname, m.rolname FROM pg_auth_members am JOIN pg_roles r ON r.oid=am.roleid JOIN pg_roles m ON m.oid=am.member ORDER BY r.rolname, m.rolname;`
8. **Runtime privileges (E-07):** `has_table_privilege('clinicflow_rls_runtime', table_name, 'SELECT'|'INSERT'|'UPDATE'|'DELETE')` over `information_schema.tables` in `public`.
9. **Outbox counts (E-08):** `SELECT count(*) AS outbox_rows, count(*) FILTER (WHERE sent_at IS NULL) AS unsent FROM notification_outbox;` — **body column never selected**.
10. **Function ownership / PUBLIC EXECUTE (E-09):** `pg_proc` joined to `pg_namespace` for schemas `app`, `app_private`; `pg_get_userbyid(proowner)`, `prosecdef`, `has_function_privilege('public', oid, 'EXECUTE')`.
11. **Function EXECUTE matrix (E-10):** `has_function_privilege('clinicflow_rls_runtime'|'clinicflow_auth'|'clinicflow_platform', oid, 'EXECUTE')` for auth/app/assert/begin functions in `app`.
12. **app_private privileges (E-11):** `has_table_privilege('clinicflow_rls_runtime', ..., 'SELECT'|'INSERT'|'UPDATE')` for `app_private` and `app` tables.
13. **auth/platform table grants (E-12):** counts of `has_table_privilege('clinicflow_auth'|'clinicflow_platform', 'public.'||table_name, DML)`.

No command created, altered or dropped any object; no migration, seed, grant, revoke, policy or function change.

---

## 3. Observed facts

| Fact | Value | Evidence |
|---|---|---|
| Alembic head | `b5c100000001 (head)` | E-01 |
| Public relations listed / RLS-enabled / forced | 29 / 28 / 0 (`alembic_version` is RLS-off; `availability_impacts` and `notification_reads` are RLS-on tenant tables) | E-02 |
| FORCE RLS relations | 0 | E-02 |
| Policies | 33 | E-03, E-04 |
| Runtime role attributes | `NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS`, LOGIN | E-05 |
| Definer role | `BYPASSRLS`, NOLOGIN | E-05 |
| Runtime membership | inherits `clinicflow_app` only (plus test admin role separately) | E-06 |
| Runtime `auth_sessions` privileges | SELECT/INSERT/UPDATE/DELETE all **false** | E-07 |
| Runtime `users` | SELECT/UPDATE true; INSERT/DELETE false | E-07 |
| Runtime `auth_tokens` | SELECT true; writes false | E-07 |
| auth/platform table grants | 0 / 0 / 0 / 0 for each | E-12 |
| Runtime auth function EXECUTE | false for all listed auth functions | E-10 |
| Auth role auth function EXECUTE | true for all listed auth functions | E-10 |
| PUBLIC EXECUTE on app functions | false for 35; true for legacy getters `app.current_clinic_id` and `app.current_user_id` | E-09 |
| Function ownership | 33/37 owned by `clinicflow_definer`; 4 exceptions (2 legacy getters, `guard_user_security_columns`, `is_active_clinic_admin`) owned by test admin | E-09 |
| app_private tables | runtime has no SELECT/INSERT/UPDATE on `auth_session_context` or `request_context` | E-11 |
| Outbox | 5 rows, 3 unsent (counts only) | E-08 |

---

## 4. G2-01 … G2-20 dispositions (independently checked against evidence)

| Criterion | Disposition | Evidence | Independent check / reason |
|---|---|---|---|
| **G2-01** migration head | **FAIL** | E-01 | Criterion as written required head equal to reviewed `d2e4f7a1b903`; actual head is `b5c100000001`. Clean upgrade path from `d2e4f7a1b903` was **not** verified (would require a migration run, outside scope). Owner decision D1 (2026-11-25) confirms `b5c100000001` as current expected head and `d2e4f7a1b903` as historical checkpoint; the criterion text still needs updating before it can be re-evaluated. |
| **G2-02** policy count | **FAIL — reconciliation supplied** | E-03, E-04 | Actual 33 vs documented 29/30. Reconciliation: 26 base tenant policies + 3 net from splitting `clinic_memberships` into 4 = 29; + 2 new tenant tables (`availability_impacts`, `notification_reads`) = 31; + 2 `clinicflow_auth_worker` outbox policies = 33. Explanation is evidence-backed, but the expected set has not been owner-accepted; criterion not closed. |
| **G2-03** RLS / forced counts | **FAIL** | E-02 | 28 RLS-enabled relations vs documented 26; forced 0 matches. 28 = 26 original + 2 new tenant tables (`availability_impacts`, `notification_reads`). `alembic_version` has RLS off. Requires owner acceptance of updated expected set (D2 approved). |
| **G2-04** roles / grants / no PUBLIC | **PARTIAL** | E-05, E-06, E-07, E-09, E-10, E-12 | Runtime inherits app only; auth/platform have no table grants; definer owns 33/37 app functions and has BYPASSRLS. However 4 functions are owned by the test admin and two legacy GUC getters retain PUBLIC EXECUTE. Criterion not fully met. |
| **G2-05** proof validation | **NOT RUN** | — | Requires executing AC/N7 proof tests; baseline is catalog-only. |
| **G2-06** no caller-set GUC read | **NOT RUN** | — | Requires source grep + AC-02/N3/N4 execution. |
| **G2-07** N3 forged clinic GUC | **NOT RUN** | — | Requires DB transcript. |
| **G2-08** N4 forged clinic GUC | **NOT RUN** | — | Requires DB transcript. |
| **G2-09** N7 forgery / a–o | **NOT RUN** | — | Requires DB + HTTP transcripts. ACL evidence (E-07/E-10/E-11) is supportive but not a substitute for forgery tests. |
| **G2-10** cross-tenant | **NOT RUN** | — | Requires table-by-table AC matrix. |
| **G2-11** patient-level | **NOT RUN** | — | Requires PT-HTTP/PT-DB; O10 remains a recommendation only. |
| **G2-12** revocation | **NOT RUN** | — | Requires N7l/N7m + HTTP. |
| **G2-13** pool reuse | **NOT RUN** | — | Requires N7n pool test. |
| **G2-14** concurrency | **NOT RUN** | — | Requires N7j. |
| **G2-15** error mapping / no leakage | **NOT RUN** | — | Requires error tests + log capture. |
| **G2-16** restricted runtime | **PARTIAL** | E-05, E-07, E-10, E-11 | ACL matrix supports: no auth_sessions access, no auth function EXECUTE, no private context table access, no CREATEROLE/CREATEDB/BYPASSRLS. Negative probes not executed; criterion requires both ACL matrix and probes. |
| **G2-17** HTTP suite | **NOT RUN** | — | Requires CI artifact on cutover configuration. |
| **G2-18** CI mandatory suites | **NOT RUN** | — | Requires role-separated CI run with no skip/xfail. |
| **G2-19** evidence retention | **PARTIAL** | INDEX.md | Baseline evidence indexed with SHA-256/timestamps; before/after catalog, cutover record, owner approvals and residual acceptance are absent. Without an anchor, disposition remains `INCOMPLETE — BLOCKED`. |
| **G2-20** patient residual | **BLOCKED** | O10 record | O10 Option B is a recommendation only, not an owner risk acceptance. |

**Result: 0 PASS, 3 FAIL, 3 PARTIAL, 1 BLOCKED, 13 NOT RUN.** G2 is **NOT CLOSED**. G2-01–04 evidence does not automatically close G2-05–20.

---

## 5. CF-SEC-1-C status

**CF-SEC-1-C must remain PARTIAL / IN REVIEW, not DONE.** The baseline was captured and indexed; the 29-vs-30 reconciliation explanation was derived from evidence; but the actual counts diverge from documented expectations, no owner acceptance of an updated expected set exists, and no anchor exists. Completion requires owner disposition on G2-01/02/03 and G2-20, plus the separate suites for G2-05–20.

---

## 6. Confirmation of prohibited actions

No production database was contacted. No migration, schema, role, membership, grant, privilege, RLS policy/table setting, SECURITY DEFINER function, application code, test, security check, signing architecture, commit, push or deployment was changed. No secrets, tokens, credentials or personal data were collected into evidence. This report does not close any independent-review finding, does not accept G2, and does not authorize Phase 1 implementation.
