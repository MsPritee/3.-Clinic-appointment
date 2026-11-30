# CF-SEC-1-C — Post-Evidence Reconciliation Investigation

**Date:** 2026-11-25
**Authorization:** OD-5 (local disposable evidence collection) + owner authorization for repository inspection and read-only analysis. No database modification, migration, role/grant/RLS/function change, application/test change, production access, commit, push or deployment is authorized by this document.
**Input evidence:** OD-5 G2 exercise, `var/evidence/g2-baseline-2026-11-25/INDEX.md` (E-00…E-12) and `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md`.
**Method:** Repository source/migration inspection cross-checked against the recorded catalog evidence. No new database command was executed during this investigation.

> **Correction note — 2026-11-25 (owner-approved D1/D2/D7).** This report originally stated "29 RLS-enabled relations" and an unexplained `alembic_version` RLS anomaly. Re-reading preserved evidence E-02 and the O12 Stage-0 read-only probe show `alembic_version|f|f`: RLS is **off**, so the correct figures are **29 public relations listed, 28 RLS-enabled, 0 forced**, with no `alembic_version` anomaly. This is a correction of interpretation only — evidence files and hashes are unchanged. Source: `docs/security/CF_SEC_1_C_O12_AND_METADATA_RESOLUTION.md` §3 and `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md`. Owner decisions: D1 (head `b5c100000001`, checkpoint `d2e4f7a1b903`), D2 (counts), D7 (no `alembic_version` change).

---

## 1. Executive summary

**Facts.** The OD-5 exercise on the local disposable DB (`clinicflow_rls_test`) recorded: Alembic head `b5c100000001`; 29 public relations listed of which 28 are RLS-enabled (0 forced); 33 policies; 33 of 37 `app`/`app_private` functions owned by `clinicflow_definer`, 4 owned by the test admin; two legacy GUC getters with PUBLIC EXECUTE. The documented baseline in the 2026-11-14 audit recorded head `d2e4f7a1b903`, 26 RLS tables and 29/30 policies.

**Findings.**
1. The head discrepancy is **stale documentation**, not a database anomaly: the repository contains a single linear chain ending at `b5c100000001`; `d2e4f7a1b903` is an ancestor checkpoint 20 revisions earlier. Both repository and database agree on `b5c100000001`.
2. The RLS/policy discrepancies are **explained by migrations added after the reviewed baseline**: two new tenant tables with RLS/policies (`availability_impacts`, `notification_reads`), two new worker outbox policies, and updated auth-scoped policies. `alembic_version` is RLS-off and is not an anomaly (corrected 2026-11-25).
3. Four functions remain owned by the test admin because later `CREATE OR REPLACE` migrations intentionally preserve owner and ACL. Two legacy GUC getters retain PUBLIC EXECUTE; this matches the still-open O12 residual.
4. G2-05–G2-18 require evidence that the current runbook does not collect (proof validation, forgery negatives, cross-tenant, revocation, pool, concurrency, error mapping, HTTP/CI suites). Most require Phase 1 implementation and separate authorization.
5. O10 remains an engineering recommendation, not an owner decision; G2-20 is therefore blocked.

**No implementation was performed.** All items below are findings, assumptions or recommendations, labelled as such.

---

## 2. Evidence references (OD-5 exercise)

| Evidence | Fact used here |
|---|---|
| E-00 | Disposable DB identity `clinicflow_rls_test`, read-only session `on` |
| E-01 | Alembic head `b5c100000001 (head)` |
| E-02 | 29 public relations listed, 28 RLS-enabled, 0 forced; `alembic_version` is `f|f`; `availability_impacts` and `notification_reads` are RLS-on |
| E-03 / E-04 | 33 policy rows; names, roles, commands |
| E-05 | Role attributes (runtime restricted; definer BYPASSRLS) |
| E-06 | Membership (runtime inherits `clinicflow_app`) |
| E-07 / E-12 | Runtime/auth/platform table privilege matrices |
| E-08 | Outbox counts only (no body/tokens/PII) |
| E-09 | Function ownership, SECURITY DEFINER flag, PUBLIC EXECUTE |
| E-10 | EXECUTE matrix for runtime/auth/platform |
| E-11 | No runtime access to `app_private` context tables |

Full hashes and timestamps: `var/evidence/g2-baseline-2026-11-25/INDEX.md`.

---

## 3. Investigation A — Alembic migration reconciliation

### 3.1 Repository revision graph (from migration docstrings and module variables)

Single linear chain, no branch points, no merge revision:

```
a39c3680c0c7 → a6fc060e752a → ec102d445fbc → b4e7c2a91d38 → d9c2e4b17f60
→ b1d4f6a90c72 → c2e8b47f1a63 → d3a7f1c9b205 → e4b7c1d9a206 → f7a1c9d2e480
→ d2e4f7a1b903 → f0a7c3b91e42 → f0a7c3b91e43 → f0a7c3b91e44 → f0a7c3b91e45
→ f0a7c3b91e46 → f0a7c3b91e47 → f0a7c3b91e48 → f0a7c3b91e49 → f0a7c3b91e4a
→ f0a7c3b91e4b → f0a7c3b91e4c → a1c0d1000001 → a20000000001 → a21a00000001
→ a21b00000001 → a23p00000001 → a23b00000001 → a23c00000001 → a22g10000001
→ b5c100000001  (head)
```

### 3.2 Exact explanation

- `d2e4f7a1b903` is revision "SR-02 Phase 0.6 auth session creation" (2026-11-02), the head recorded in the 2026-11-14 readiness audit.
- **20 revisions** were added after it (11 `f0a7c3b91e4*` Phase 1 slices, 9 `a*`/`b5*` trusted-identity/availability slices, dated 2026-11-15…22).
- The tested database head `b5c100000001` (E-01) equals the repository head computed from `down_revision` links. **Fact:** repository and database agree.
- **Fact:** no multiple heads, no branch labels, no merge revision exists in `backend/alembic/versions/`.

### 3.3 Expected head and anomaly assessment

| Question | Answer | Basis |
|---|---|---|
| Is `d2e4f7a1b903` stale, incorrect, or an expected checkpoint? | **Stale as "head"; still a valid historical checkpoint** (Phase 0.6). | Migration chain; audit date 2026-11-14 |
| Which revision should be treated as current expected head? | **`b5c100000001`**, pending owner confirmation and a written update to `CLINICFLOW_STATUS.md`. | E-01 + repo chain |
| Any migration-history anomaly? | **None detected** from head and `down_revision` graph. Full `alembic_version` row history was not inspected (no new DB command authorized in this investigation). | Repo inspection; E-01 |

**Assumption (not verified):** the tested DB was built by applying the repository chain in order. Evidence is limited to head equality; a full history check requires a separately authorized read-only probe of `alembic_version`.

**Proposed correction (not implemented):** update the documented head, record `d2e4f7a1b903` as a historical checkpoint, and re-run `alembic check` on the disposable DB under a separate evidence authorization.

---

## 4. Investigation B — RLS and policy reconciliation

### 4.1 RLS-enabled relations: expected vs observed

| Relation | Source / owner migration | Classification | RLS expected? | Risk assessment |
|---|---|---|---|---|
| 26 baseline tenant tables (`clinics`, `appointments`, `patients`, `users`, `auth_sessions`, `auth_tokens`, `notification_outbox`, etc.) | `ec102d445fbc` + later policy migrations | Tenant/application data | Yes | Expected; no new risk |
| `availability_impacts` | `f0a7c3b91e4c` (`CREATE TABLE` + `_enable_tenant_rls`) | Tenant data | Yes | Expected; new since baseline |
| `notification_reads` | `f0a7c3b91e4c` | Tenant data | Yes | Expected; new since baseline |
| `alembic_version` | Alembic bookkeeping (created by migration tooling) | Migration metadata | **No** | RLS is **off** (`f|f` in E-02); no anomaly; no change required (owner D7) |

**Count reconciliation (corrected):** 26 baseline + 2 new tenant tables = **28 RLS-enabled** relations; 29 public relations are listed in E-02 because `alembic_version` is included with RLS off. 0 forced RLS matches the documented Stage 5 deferral.

**`alembic_version` analysis (facts, corrected 2026-11-25):** E-02 records `alembic_version|f|f` (RLS off, FORCE off). E-03 shows no policy on it. The O12 Stage-0 probe confirmed owner `clinicflow_test_admin`, RLS `false`, FORCE `false`, no policies, runtime DML true, auth/platform/public none, row `b5c100000001`. No repository migration enables RLS on it. **Conclusion:** no anomaly, no security risk from RLS, no corrective migration. Owner D7 explicitly approves no change.

### 4.2 Policies: complete observed set with source

| # | Policy | Table | Source migration | Category |
|---:|---|---|---|---|
| 1 | `clinic_isolation` | clinics | `ec102d445fbc` | baseline tenant |
| 2 | `branch_isolation` | clinic_branches | `ec102d445fbc` | baseline tenant |
| 3 | `counter_isolation` | clinic_counters | `ec102d445fbc` | baseline tenant |
| 4 | `settings_isolation` | clinic_settings | `ec102d445fbc` | baseline tenant |
| 5 | `doctor_isolation` | doctors | `ec102d445fbc` | baseline tenant |
| 6 | `service_isolation` | services | `ec102d445fbc` | baseline tenant |
| 7 | `schedule_isolation` | doctor_schedules | `ec102d445fbc` | baseline tenant |
| 8 | `doctor_service_isolation` | doctor_services | `ec102d445fbc` | baseline tenant |
| 9 | `exception_isolation` | schedule_exceptions | `ec102d445fbc` | baseline tenant |
| 10 | `appointment_isolation` | appointments | `ec102d445fbc` | baseline tenant |
| 11 | `history_isolation` | appointment_status_history | `ec102d445fbc` | baseline tenant |
| 12 | `invoice_isolation` | invoices | `ec102d445fbc` | baseline tenant |
| 13 | `invoice_item_isolation` | invoice_items | `ec102d445fbc` | baseline tenant |
| 14 | `payment_isolation` | payments | `ec102d445fbc` | baseline tenant |
| 15 | `refund_isolation` | refunds | `ec102d445fbc` | baseline tenant |
| 16 | `queue_isolation` | queue_entries | `ec102d445fbc` | baseline tenant |
| 17 | `outbox_isolation` | notification_outbox | `ec102d445fbc` | baseline tenant |
| 18 | `notification_isolation` | notifications | `ec102d445fbc` | baseline tenant |
| 19 | `patient_isolation` | patients | `ec102d445fbc` | baseline tenant (O10 residual) |
| 20 | `idempotency_scope` | idempotency_keys | `a39c3680c0c7` | infrastructure |
| 21–24 | `membership_delete/insert/select/update` | clinic_memberships | `b4e7c2a91d38` | Stage 2 split (4 from 1) |
| 25 | `audit_isolation` | audit_logs | `c2e8b47f1a63` | replaces `platform_admin_read_self` |
| 26 | `session_isolation` | auth_sessions | `a22g10000001` | auth-scoped, trusted getter |
| 27 | `token_isolation` | auth_tokens | `a22g10000001` | auth-scoped, trusted getter |
| 28 | `users_read_self` | users | `a22g10000001` | auth-scoped, trusted getter |
| 29 | `users_update_self` | users | `a22g10000001` | auth-scoped, trusted getter |
| 30 | `impact_isolation` | availability_impacts | `f0a7c3b91e4c` | **new tenant table** |
| 31 | `notification_read_isolation` | notification_reads | `f0a7c3b91e4c` | **new tenant table** |
| 32 | `auth_worker_outbox_select` | notification_outbox | `f0a7c3b91e49` | **new worker policy** |
| 33 | `auth_worker_outbox_update` | notification_outbox | `f0a7c3b91e49` | **new worker policy** |

**Count reconciliation:** 19 baseline + 1 idempotency + 4 membership split + 1 audit + 4 auth-scoped + 2 new tenant + 2 worker = **33** observed (E-03/E-04). The documented 29/30 predates the last four policies; 30 likely counted one of the two new tenant tables. This is a **documentation discrepancy**, not a policy defect. No policy in E-03 targets `alembic_version`.

**Corrections (owner-approved D2/D7, documentation only):** expected policy count 33 with this breakdown; the two new tables and two worker policies are expected post-baseline additions; `alembic_version` has RLS off and requires no change.

---

## 5. Investigation C — Function ownership and EXECUTE analysis

### 5.1 The four test-admin-owned functions (E-09)

| Function (schema.signature) | Purpose | Volatility / security | Owner | PUBLIC EXECUTE | Source |
|---|---|---|---|---|---|
| `app.current_clinic_id()` | Legacy getter reading `current_setting('app.current_clinic_id', true)` → UUID | SQL, **SECURITY INVOKER** | `clinicflow_test_admin` | **true** | `a6fc060e752a` (never redefined) |
| `app.current_user_id()` | Legacy getter reading `current_setting('app.current_user_id', true)` → UUID | SQL, **SECURITY INVOKER** | `clinicflow_test_admin` | **true** | `a6fc060e752a` (never redefined) |
| `app.guard_user_security_columns()` | BEFORE UPDATE trigger rejecting changes to protected `users` columns unless definer/auth principal+flag | PL/pgSQL trigger, **SECURITY DEFINER** | `clinicflow_test_admin` | false | `b4e7c2a91d38` |
| `app.is_active_clinic_admin(uuid)` | Membership/status predicate used by tenant policies; body moved to `app.trusted_user_id()` by A2.1 | SQL, **SECURITY DEFINER**, STABLE, `search_path=pg_catalog,public` | `clinicflow_test_admin` | false | `b4e7c2a91d38`, body replaced by `a21a00000001` |

**Fact explaining ownership:** `a21a00000001` explicitly states that `CREATE OR REPLACE` preserves the existing owner (`clinicflow_test_admin`), ACLs and function identity; only the body's identity source changes. The other three were created by migrations executed as the test admin and never re-owned. This is a known design/implementation residue, not accidental corruption.

### 5.2 Call sites and dependencies (repository inspection)

- Legacy getters: used by tenant RLS predicates (e.g. `patient_isolation` in `ec102d445fbc`), by `users`/`notification_reads` policy history, and by tests `test_a22_group2_no_context_rls.py`, `test_k07_recovery_lookup.py`, `test_rls_corrections.py`, `test_sr02_phase0_01.py`.
- `is_active_clinic_admin(uuid)`: used by membership RLS predicates in `b4e7c2a91d38` and tested in `test_authorization_escalation.py`, `test_b5_trusted_clinic_staff_identity.py`. Newer code uses `app.is_active_clinic_admin_for_clinic_context(uuid)` (`b5c100000001`), which **is** owned by `clinicflow_definer`.
- `guard_user_security_columns()`: BEFORE UPDATE trigger on `public.users` (`b4e7c2a91d38`), tested in `test_sr02_phase0_05.py`.

### 5.3 Tenant-isolation implications

- The two legacy getters are SECURITY INVOKER with PUBLIC EXECUTE and read caller-settable GUCs. Any principal able to set the GUC can influence predicates that still call them. The newer trusted getters (`app.trusted_user_id()`, `app.trusted_clinic_id()`) read the `app_private` ledger and are definer-owned with PUBLIC EXECUTE revoked. **Fact:** `a22g10000001` cut over four auth-scoped policies to the trusted getter; tenant policies such as `patient_isolation` still use the legacy clinic getter. **Assumption:** the application still sets the legacy GUCs via `db/session.py`; this was not re-verified in this investigation.
- `guard_user_security_columns()` is SECURITY DEFINER but owned by the test admin, not BYPASSRLS; its trigger body is narrow and PUBLIC EXECUTE is revoked. Risk is low but ownership diverges from the definer model.
- `is_active_clinic_admin(uuid)` is SECURITY DEFINER and now uses `app.trusted_user_id()`; ownership by test admin is inconsistent with the definer model but its identity source is trusted.

### 5.4 `clinicflow_definer` BYPASSRLS constraint model (facts)

- E-05: `clinicflow_definer` has `BYPASSRLS` and `NOLOGIN`; runtime has `NOBYPASSRLS`, `NOCREATEROLE`, `NOCREATEDB`.
- E-10: runtime has no EXECUTE on auth functions; `clinicflow_auth` has them; `clinicflow_platform` has platform helpers.
- E-09: definer-owned functions have PUBLIC EXECUTE false; E-11: runtime has no access to `app_private` ledger tables.
- Therefore BYPASSRLS is confined to definer-owned, access-restricted functions that derive identity from the trusted ledger. **No function was observed to return raw tenant rows to an unauthorized principal**; this is a catalog-level conclusion, not a runtime test. G2-09/G2-10 negatives remain NOT RUN, so cross-tenant behavior is not proven.

### 5.5 Recommendations (not implemented)

| Item | Recommended state | Risk if changed | Acceptance tests |
|---|---|---|---|
| `current_clinic_id()`, `current_user_id()` | Decide via O12: either keep names but remove GUC reads (ledger-backed) and revoke PUBLIC EXECUTE, or formally record as legacy compatibility with compensating controls. | High — tenant predicates depend on them | Grep gate for GUC reads; N3/N4/N7 forgery negatives; policy expression assertions |
| `guard_user_security_columns()` | Re-own to `clinicflow_definer` in an authorized migration; preserve trigger semantics and revokes. | Medium — ownership change may affect trigger execution context | Self-escalation tests `test_authorization_escalation.py`, `test_sr02_phase0_05.py` |
| `is_active_clinic_admin(uuid)` | Re-own to `clinicflow_definer`, or migrate callers to `is_active_clinic_admin_for_clinic_context(uuid)` and retire it. | Medium — policy predicates reference it | `test_authorization_escalation.py`, `test_b5_trusted_clinic_staff_identity.py` |
| All 4 | Record explicit expected-ownership matrix in `CLINICFLOW_STATUS.md`; do not change until owner approval. | Low (documentation) | Evidence re-capture after authorized change |

---

## 6. Investigation D — G2-05–G2-18 evidence gap analysis

| Criterion | Missing evidence | Does current runbook support it? | Additional read-only probe / test scenario | New approval needed |
|---|---|---|---|---|
| G2-05 proof validation | Valid/wrong/blank/legacy `(sid, ctx)` outcomes; no fallback | No — catalog only | Execute AC/N7 proof tests on cutover config; grep gate | Phase 1 implementation + test authorization |
| G2-06 no caller-set GUC | Source grep + AC-02/N3/N4 transcripts | No | Grep all authorization paths for `app.current_*` reads; forgery transcripts | Phase 1 + O12 resolution |
| G2-07 N3 forged clinic GUC | DB transcript: zero tenant rows, `current_clinic_id() IS NULL` | No | Negative test transcript | Phase 1 |
| G2-08 N4 forged clinic GUC | DB transcript: getter unchanged | No | Negative test transcript | Phase 1 |
| G2-09 N7 a–o | DB + HTTP transcripts; runtime privilege abuse | Partial (ACL only, E-07/E-10/E-11) | Execute N7a–N7o | Phase 1 + G2 evidence authorization |
| G2-10 cross-tenant | Per-table AC matrix, zero rows for foreign context | No | AC matrix execution | Phase 1 |
| G2-11 patient-level | PT-HTTP-1-7, PT-DB-1 | No | Patient HTTP/DB tests | O10 decision + Phase 1 |
| G2-12 revocation | Logout/reset/reuse/admin revoke transcripts | No | N7l/N7m + HTTP | Phase 1 |
| G2-13 pool reuse | N7n pool transcript | No | Pool reuse test | Phase 1 |
| G2-14 concurrency | N7j transcript | No | Concurrent refresh test | Phase 1 |
| G2-15 error mapping / no leakage | Error tests + log capture; `hide_parameters=True` | No | Verify engine setting + log redaction tests | Phase 1 / config change authorization |
| G2-16 restricted runtime | ACL matrix captured; negative probes missing | Partial | Runtime negative probes | Phase 1 |
| G2-17 HTTP suite | AC-01–20, N1–20, P1–15 CI artifact | No | Run full suite on cutover configuration | Phase 1 + CI authorization |
| G2-18 CI | Role-separated CI run, no skip/xfail, evidence archive | No | CI config change + run | Code/CI change authorization |

**Fact:** no criterion in this range may be marked PASS from the OD-5 baseline. **Fact:** the runbook must be extended and separately authorized before any additional probe execution; OD-5 covered catalog capture only.

---

## 7. Investigation E — O10 decision analysis

**Risk represented.** `patient_isolation` (`ec102d445fbc`) grants `clinicflow_app` clinic-scoped access to all patients in the active clinic. Any authenticated clinic staff role can therefore read any patient row in that clinic, not only patients they are treating. This is a clinic-wide patient-data exposure surface, not a cross-tenant leak.

**Why G2-20 is blocked.** O10 Option B (defer with written restriction + compensating controls) is recorded as an engineering recommendation only. `CF_SEC_1_B_OWNER_DECISION_RECORD.md` explicitly says O10 is **NOT APPROVED**; no signed risk acceptance or compensating-control document exists.

| Option | Meaning | Benefits | Risks |
|---|---|---|---|
| A — fix before G2 | Add patient-level self/assignment predicate in DB policy | Strongest privacy; closes residual | Requires policy migration + app changes; cross-tenant regression risk; schedule impact |
| B — deferred with acceptance | Written scoped, time-bounded acceptance + compensating controls | No schema change now; explicit owner control | Residual exposure persists; requires disciplined controls and review date |
| C — not a defect | Declare clinic-wide staff access intended | No work | Must be justified against privacy expectations; cannot silently override G2-20 |

**Compensating controls for Option B (proposed, not accepted):** restrict patient-list endpoints by role and assignment in application layer; audit all patient reads; shorten retention; document review date; add monitoring for bulk patient access; keep G2-20 open until signed.

**Tests/evidence required for A:** PT-HTTP-1-7, PT-DB-1, cross-tenant negatives, policy expression assertions. **For B:** written acceptance, control implementation evidence, audit log samples, expiry/review date. **For C:** written rationale and explicit owner decision.

**No option is selected here.** The owner must decide.

---

## 8. Prioritized remediation register

| Priority | Item | Type | Depends on | Status |
|---|---|---|---|---|
| P0 | Record `b5c100000001` as expected head; mark `d2e4f7a1b903` historical checkpoint | Documentation | Owner confirmation | Proposed |
| P0 | Update expected RLS count (29) and policy count (33) with breakdown in §4 | Documentation | Owner confirmation | Proposed |
| P0 | Record `alembic_version` RLS-off status and close the false anomaly (D7) | Documentation | Owner D7 (approved) | Completed in correction note |
| P1 | Resolve legacy getters / O12 (GUC reads, PUBLIC EXECUTE) | Security design + implementation | Owner decision O12 + Phase 1 | Blocked |
| P1 | Re-own 4 functions to definer or retire/migrate callers | Implementation | Owner approval + migration | Blocked |
| P1 | O10 decision (A/B/C) with evidence | Owner decision | Owner | Blocked |
| P1 | Extend runbook for G2-05–18 and execute under separate authorization | Evidence | Phase 1 + approvals | Not started |
| P2 | CI role separation, no-skip, evidence archive | CI change | Code/CI authorization | Not started |
| P2 | FORCE RLS / Stage 5 | Implementation | O11 prerequisites | Deferred |

---

## 9. Proposed changes (none implemented)

| Change | Risk | Dependencies | Acceptance test |
|---|---|---|---|
| Update `CLINICFLOW_STATUS.md` head/count tables | Low (documentation accuracy) | Owner confirmation of §3/§4 | Re-read evidence E-01/E-02/E-04 against document |
| Read-only `alembic_version` probe (Stage-0, executed 2026-11-25) | Low | D5 approval | `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` |
| `alembic_version` corrective migration | N/A | D7 approves **no change** | Not applicable |
| Authorized ownership change for 4 functions | Medium — ACL/trigger semantics | Owner + migration + rollback plan | Full function ACL re-capture + escalation tests |
| Ledger-backed legacy getters / PUBLIC revoke | High — policy predicates | O12 decision + Phase 1 | Grep gate + N3/N4/N7 negatives |
| Patient policy change (O10 option A) | High — privacy + regressions | Owner decision | PT-HTTP/PT-DB + cross-tenant tests |
| Runbook extension for G2-05–18 | Low (documentation) | Scope definition | Reviewer sign-off |
| CI role separation + no-skip | Medium | CI authorization | CI green on role-separated disposable DB |

---

## 10. Exact owner decisions required

1. Confirm `b5c100000001` as the current expected Alembic head and approve documentation correction of `d2e4f7a1b903` to a historical checkpoint.
2. **Approved (D2):** 29 public relations listed, 28 RLS-enabled, 0 forced; 33 policies.
3. **Approved (D7):** `alembic_version` RLS is off; no change required. The Stage-0 read-only probe was approved under D5 and is recorded in `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md`.
4. Resolve O12 (legacy getter names/GUC reads/PUBLIC EXECUTE + grep gate).
5. Decide ownership remediation for the 4 test-admin-owned functions (re-own to definer vs migrate callers/retire).
6. Decide O10 (A/B/C). If B, sign a scoped, time-bounded risk acceptance with compensating controls.
7. Authorize a separate evidence/test exercise for G2-05–18, including any Phase 1 implementation prerequisites.
8. Authorize CI changes for G2-18 if required.
9. Confirm ANCHOR-1 final wording (still outstanding) and keep OD-5 scope distinctions explicit for any further evidence capture.

---

## 11. Statement of no implementation

**No implementation was performed.** This investigation made no database modification, no migration/upgrade/downgrade, no schema change, no role/membership/grant/privilege change, no RLS policy or table RLS change, no SECURITY DEFINER function change, no application code or test modification, no production access, no commit, push or deployment. Previously approved decisions (including ANCHOR-2 approval and ANCHOR-1 Option D selection) were not changed. No additional authorization is inferred. G2 remains open; Phase 1 remains unauthorized.
