# ClinicFlow — Production Readiness Progress Tracker

**Single source of truth for task status.** Update only when evidence is recorded.
**Convention:** `CF-<pillar>-<phase>-<nn>` (see `docs/PRODUCTION_READINESS_MASTER_ROADMAP.md` §9.6).
**Status flow:** `NOT STARTED → IN PROGRESS → IN REVIEW → DONE (evidence recorded)` or `BLOCKED (reason)`.

A task is `DONE` only when its exit evidence exists and is linked. "Code written" is not done.

## Board

| ID | Pillar | Phase | Title | Depends on | Effort | Owner | Status | Evidence |
|---|---|---|---|---|---:|---|---|---|
| CF-BASE-0-01 | Docs | 0 | Create current implementation baseline | — | 2 | — | NOT STARTED | — |
| CF-BASE-0-02 | Docs | 0 | Reconcile CLINICFLOW_STATUS.md | CF-SEC-1-A/B | 1 | — | NOT STARTED | — |
| CF-BASE-0-03 | Testing | 0 | Fix disposable-DB setup errors | — | 2 | — | NOT STARTED | — |
| CF-BASE-0-04 | Testing | 0 | Re-run backend suite on role-separated DB | CF-BASE-0-03 | 1 | — | NOT STARTED | — |
| CF-BASE-0-05 | QA | 0 | Manual E2E plan + execution | CF-BASE-0-01 | 3 | — | NOT STARTED | — |
| CF-APP-0-01 | Backend | 0 | Fix back-navigation to clinic website | CF-BASE-0-01 | 1 | — | NOT STARTED | — |
| CF-APP-0-02 | Backend | 0 | Fix payment-method display & cash confirmation | CF-BASE-0-01 | 2 | — | NOT STARTED | — |
| CF-APP-0-03 | Frontend | 0 | Fix "Book Another Visit" | CF-BASE-0-01 | 1 | — | NOT STARTED | — |
| CF-APP-0-04 | Frontend | 0 | Mobile-number validation UX | CF-BASE-0-01 | 1 | — | NOT STARTED | — |
| CF-APP-0-05 | Backend | 0 | Online-payment server-side verification | CF-BASE-0-01 | 3 | — | NOT STARTED | — |
| CF-APP-0-06 | Backend | 0 | Cash receipt follows authorized confirmation | CF-APP-0-02 | 1 | — | NOT STARTED | — |
| CF-APP-0-07 | Frontend | 0 | Clinic branding on booking/tracking | CF-BASE-0-01 | 2 | — | NOT STARTED | — |
| CF-FE-0-01 | Frontend | 0 | Add Vitest + RTL; first tests | — | 2 | agent | DONE | 17 tests passing (format, api, useAuth) |
| CF-FE-0-02 | Frontend | 0 | Playwright E2E skeleton | CF-FE-0-01 | 3 | agent | DONE | 3 smoke tests passing (home/login/404) |
| CF-PERF-0-02 | Frontend | 0 | Lighthouse CI config + baseline run | — | 1 | agent | DONE | perf 93 / a11y 91 / bp 96 / seo 91 |
| CF-A11Y-0-01 | Frontend | 0 | axe-core audit on all public routes | — | 2 | agent | DONE | 6 routes, 0 serious/critical violations |
| CF-FE-0-03 | Frontend | 0 | E2E expansion (login/booking/queue/billing) | CF-FE-0-02 | 2 | agent | DONE | 5 flow tests passing |
| CF-BASE-0-01 | Docs | 0 | Current implementation baseline | — | 2 | agent | DONE | endpoint map (77), RLS table list, test counts |
| CF-CI-0-01 | CI/CD | 0 | Frontend unit test step in CI | CF-FE-0-01 | 1 | agent | DONE | .github/workflows/ci.yml updated |
| CF-PERF-0-01 | Frontend | 0 | Route-level code splitting (lazy pages) | — | 1 | agent | DONE | main bundle 747KB → 71KB |
| CF-DOC-0-01 | Docs | 0 | Create MODULE_BOUNDARIES.md | CF-BASE-0-01 | 1 | agent | IN REVIEW | docs/MODULE_BOUNDARIES.md exists (documentation only; no module refactoring done) |
| CF-SEC-1-A | Security | 1 | Independent re-review of 0.9J | — | 4 | (existing) | DONE | `docs/security/SR02_PHASE1_INDEPENDENT_REVIEW_0_9J.md` (2026-11-14, verdict NOT READY) |
| CF-SEC-1-B | Security | 1 | Owner decision record (doc-only correction) | CF-SEC-1-A | 5 | owner/agent | PARTIALLY COMPLETE | docs/security/CF_SEC_1_B_OWNER_DECISION_RECORD.md — ANCHOR-2 APPROVED (9 conditions imported); ANCHOR-1 Option D selected, wording outstanding; O10 B recommendation only; O12 unresolved; OD-5 BLOCKED; ANCHOR-6 BLOCKED; 13 IR findings mapped |
| CF-SEC-1-C | Security | 1 | G2 evidence baseline + reconcile 29 vs 30 | CF-SEC-1-B | 5 | agent | PARTIAL / IN REVIEW | OD-5 executed on local disposable DB: evidence E-00…E-12 in var/evidence/g2-baseline-2026-11-25/INDEX.md; report docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md (corrected 2026-11-25 per owner D1/D2/D7: head b5c100000001, checkpoint d2e4f7a1b903, 29 relations/28 RLS-enabled/0 forced, 33 policies, no alembic_version anomaly). G2: 0 PASS / 3 FAIL / 3 PARTIAL / 1 BLOCKED / 13 NOT RUN. G2 NOT CLOSED; O10 and O12 unresolved. |
| CF-SEC-1-C-INV | Security | 1 | Post-evidence reconciliation investigation | CF-SEC-1-C | 3 | agent | DONE (report delivered) | docs/security/CF_SEC_1_C_POST_EVIDENCE_RECONCILIATION.md — migration graph, RLS/policy map, 4-function ACL analysis, G2-05–18 gaps, O10 analysis. Investigation only; no implementation, DB change, or authorization inferred. |
| CF-SEC-1-C-O12 | Security | 1 | O12 + ownership + metadata resolution package | CF-SEC-1-C-INV | 3 | agent | DONE (package delivered) | docs/security/CF_SEC_1_C_O12_AND_METADATA_RESOLUTION.md — getter call-site inventory, 6 determinations, staged migration proposal, ownership recommendations, read-only alembic_version probes (owner=test_admin, RLS=false, no policies), corrected count (28 RLS-enabled of 29), owner decisions D1–D7. No implementation. |
| CF-SEC-1-C-O12-S0 | Security | 1 | O12 Stage-0 read-only probe (D5) | CF-SEC-1-C-O12 | 2 | agent | DONE (evidence delivered) | docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md — 17 evidence files with hashes; 27/33 policies depend on legacy getters, 4 trusted; legacy getters PUBLIC-executable and caller-controlled; trusted getters ledger-backed; 1 definer function invokes legacy getter; PUBLIC revoke unsafe without cutover. No implementation. |
| CF-DOC-CORR-1 | Docs | 1 | Apply owner-approved D1/D2/D7 corrections | CF-SEC-1-C-O12-S0 | 1 | agent | DONE | Correction notes added to CF_SEC_1_C_G2_EVIDENCE_REPORT.md, CF_SEC_1_C_POST_EVIDENCE_RECONCILIATION.md and CURRENT_IMPLEMENTATION_BASELINE.md; original evidence files/hashes preserved. |
| CF-SEC-1-C-O12-S1 | Security | 1 | O12 Stage-1 remediation design | CF-SEC-1-C-O12-S0 | 5 | agent | DONE (design delivered) | docs/security/CF_SEC_1_C_O12_STAGE1_IMPLEMENTATION_PLAN.md — 27-policy inventory with per-policy semantics, before/after architecture, 6-step migration order, role privilege matrix, 18 acceptance scenarios, rollback, G2 evidence map, owner checkpoints CP-0..CP-5. No implementation; O12 not resolved. |
| CF-SEC-1-C-O12-S1-REV | Security | 1 | Independent Stage-1 design review | CF-SEC-1-C-O12-S1 | 4 | agent | DONE (review delivered) | docs/security/CF_SEC_1_C_O12_STAGE1_INDEPENDENT_REVIEW.md — verdict NOT READY; 14 findings (3 Critical, 2 High, 7 Medium, 2 Low): kind-aware user identity, public cleanup, rolling deployment gate, begin_public_context grants, atomic M1+M2, plus test-quality gaps. No implementation. |
| CF-SEC-1-C-O12-S1-CORR | Security | 1 | Stage-1 design corrections | CF-SEC-1-C-O12-S1-REV | 5 | agent | DONE (correction delivered) | docs/security/CF_SEC_1_C_O12_STAGE1_CORRECTIONS.md — all 14 findings addressed with traceability; TRUSTED_USER() continuity proof, end_public_contexts design, enforced deployment gate, atomic cutover, 27-policy mapping, function matrix, 26-test matrix. Original design/review unchanged; no implementation; O12 not resolved. |
| CF-SEC-1-C-O12-S1-REREV | Security | 1 | Independent Stage-1 re-review | CF-SEC-1-C-O12-S1-CORR | 4 | agent | DONE (review delivered) | docs/security/CF_SEC_1_C_O12_STAGE1_INDEPENDENT_REREVIEW.md — verdict NEEDS CORRECTIONS; F-01 RESOLVED, F-05/F-07/F-08/F-09/F-10/F-12/F-13 RESOLVED (design), F-02/F-03/F-04/F-06/F-11/F-14 PARTIAL; new blockers R-01 (4 trusted policies not kind-aware), R-02 (≤5m clinic TTL), R-03 (gate/inventory), R-04 (public cleanup authorization), R-05 (public write enforcement). F-11 authoritative severity High; original summary count error recorded. No implementation. |
| CF-SEC-1-C-O12-S1-ADD | Security | 1 | Re-review correction addendum (R-01…R-05) | CF-SEC-1-C-O12-S1-REREV | 4 | agent | DONE (addendum delivered) | docs/security/CF_SEC_1_C_O12_STAGE1_REREVIEW_ADDENDUM.md — R-01 policy-by-policy rationale (users only change; auth policies stay), R-02 verified TTL table (clinic ≤5m), R-03 13-caller inventory + mechanical gate design (infra absent → partial), R-04 full end_public_contexts contract, R-05 DB-vs-app enforcement alternatives; 8 added RLS tests. No implementation; O12 unresolved. |
| CF-SEC-1-C-O12-S1-FOCUS | Security | 1 | Focused independent re-review | CF-SEC-1-C-O12-S1-ADD | 4 | agent | DONE (review delivered) | docs/security/CF_SEC_1_C_O12_STAGE1_FOCUSED_REREVIEW.md — verdict NEEDS CORRECTIONS; R-02 RESOLVED; R-01 PARTIAL (N-01 other-user lookups), R-03 correctly unresolved infra (N-02 topology manifest), R-04 PARTIAL (N-03 backend_start/untracked nonce), R-05 NEEDS CORRECTION (N-04 union predicate). No implementation; O12 unresolved. |
| CF-SEC-1-C-O12-S1-FINAL | Security | 1 | Final correction addendum (N-01…N-04) | CF-SEC-1-C-O12-S1-FOCUS | 4 | agent | DONE (addendum delivered) | docs/security/CF_SEC_1_C_O12_STAGE1_FINAL_ADDENDUM.md — N-01 two definer lookup helpers + admin-created User gap; N-02 manifest/registry/gate architecture (infra absent); N-03 establishment-bound pid/backend_start/nonce cleanup + TTL fallback; N-04 staff/public union predicates for 10 tables; 14 new RLS tests. No implementation; O12 unresolved. |
| CF-SEC-1-D1 | Security | 1 | Slice 1: context store | CF-SEC-1-C | 8 | — | NOT STARTED | — |
| CF-SEC-1-D2 | Security | 1 | Slice 2: trusted context | CF-SEC-1-D1 | 12 | — | NOT STARTED | — |
| CF-SEC-1-D3 | Security | 1 | Slice 3: verification matrix | CF-SEC-1-D2 | 14 | — | NOT STARTED | — |
| CF-SEC-1-D4 | Security | 1 | Slice 4: cutover + G2 | CF-SEC-1-D3 | 6 | — | NOT STARTED | — |
| CF-SEC-1-H1 | Security | 1 | Stage 5: FORCE RLS | CF-SEC-1-D4 | 7 | — | NOT STARTED | — |
| CF-SEC-1-H2 | Security | 1 | Outbox/worker remediation | CF-SEC-1-D4 | 10 | — | NOT STARTED | — |
| CF-SEC-1-H3 | Security | 1 | Auth completion (B3/B4/U3) | CF-SEC-1-D4 | 10 | — | NOT STARTED | — |

## Notes

- Phase 2–6 tasks are not yet broken down; expand when entering those phases (do not pre-create speculative tasks).
- Add rows as new work is scoped; never delete rows, mark `SUPERSEDED` instead.