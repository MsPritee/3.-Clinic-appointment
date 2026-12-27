# ClinicFlow — Master Security Remediation Plan
## Comprehensive Security Assessment, Prioritization and Remediation Roadmap

**Status:** Documentation-only planning artifact. **No remediation implemented.**  
**Date:** 2026-12-06  
**Scope:** Repository inspection + supplied Stage 1 External-Evidence Collection Report + existing security/architecture evidence.  
**Authorization boundary:** This document does **not** authorize implementation, DB changes, migrations, config changes, deployment, or Git state changes.

## Evidence boundary and preservation

- Read-only Git inspection performed before and after document creation (see Section 10 / Final report). Existing modified, staged, untracked, and ignored work was preserved.
- No application source, migrations, schemas, SQL, DB functions/triggers/policies/grants, env/deployment config, or existing security/audit/register documents were modified.
- No DB connections, containers/services, migrations, DB experiments, tests, or POCs were run.
- No Git state-changing commands were run.

**Primary sources inspected (available):**
- Supplied Stage 1 External-Evidence Collection Report (user-provided, 2026-12-06 session context).
- `docs/security/CF_SEC_1_C_G2_EVIDENCE_REPORT.md`
- `docs/security/CF_SEC_1_C_O12_STAGE0_EVIDENCE.md`
- `docs/security/TENANT_CONTEXT_FLOW.md`
- `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md` (present as untracked file; read-only inspected)
- `docs/architecture-evolution/WP1_REVISION5_ERRATA_SIX_NARROW_POSTGRESQL_CORRECTNESS_CLARIFICATIONS.md` (present as untracked file; read-only inspected)
- `docs/architecture-evolution/F5_PHASE3_RECOVERY_AND_CONTEXT_ARCHITECTURE_RESEARCH.md` (targeted evidence lines)
- `docs/architecture-evolution/F5A_EXTERNAL_GENERATION_AUTHORITY_RECOVERY_BARRIER_RESEARCH.md` (targeted evidence lines)
- Code/config/migration evidence (read-only): `docker-compose.yml`, `.github/workflows/ci.yml`, `backend/Dockerfile`, `backend/app/core/config.py`, `backend/app/db/session.py`, `backend/app/api/deps.py` (grep evidence), `backend/app/core/idempotency.py`, `backend/app/services/idempotency.py`, `backend/app/services/booking.py` (grep evidence), `backend/app/api/v1/billing.py` (grep evidence), `backend/app/api/v1/appointments.py` (grep evidence), `backend/app/core/rate_limit.py`, `backend/app/main.py`, `backend/app/api/v1/auth.py` (grep evidence), `backend/app/services/auth.py` (grep evidence), `backend/app/services/notifications.py` (grep evidence), `backend/app/worker.py` (grep evidence), `backend/app/core/redaction.py` (grep evidence), `backend/alembic/versions/*` (targeted: `a39c3680c0c7`, `ec102d445fbc`, `d9c2e4b17f60`, `f0a7c3b91e45`, `f0a7c3b91e46`, `f0a7c3b91e4c`, `b4e7c2a91d38`, `f7a1c9d2e480`, `b1d4f6a90c72`, `a1c0d1000001`), `backend/scripts/enable_rls.sql`.

**Requested but unavailable source:**
- `docs/security/DASHBOARD_SECURITY_AND_ISOLATION_AUDIT.md` — **NOT FOUND** in repository (file/path search returned no match). Original finding IDs/descriptions from that audit could not be preserved because the document is unavailable. Any previously reported findings are therefore classified as **UNKNOWN / not revalidated** unless independently evidenced by available sources.

---

## Section 1 — Executive security assessment

### Overall verdict

**CONFIRMED:** ClinicFlow has meaningful security groundwork (RLS policies present in migrations, request-context plumbing, definer-function pattern, role hardening migrations, idempotency service for selected paths, redaction/rate-limit code).  
**PARTIALLY CONFIRMED / NOT PROVEN:** Core multi-tenant authorization invariants, end-to-end tenant isolation, and production-grade transaction/durability/recovery controls are **not independently proven**.  
**Overall security verdict:** **NOT PRODUCTION-SAFE** on current evidence.

### Explicit status answers

| Question | Status | Evidence summary |
|---|---|---|
| Safe for production? | **NO (NOT PROVEN / UNSAFE TO CLAIM)** | Production PG target/config unknown; G2 not closed; legacy GUC trust boundary unresolved; D7/HA/fencing not evidenced; I1-A/B/C not proven. |
| Tenant isolation independently proven? | **NO — NOT PROVEN / PARTIAL** | G2 report: 0 PASS, 3 FAIL, 3 PARTIAL, 1 BLOCKED, 13 NOT RUN; G2 not closed (`CF_SEC_1_C_G2_EVIDENCE_REPORT.md`). O12 Stage-0 shows legacy getters are caller-controlled and PUBLIC-executable; 27/33 policies depend on legacy getters (`CF_SEC_1_C_O12_STAGE0_EVIDENCE.md`). RLS enabled but no FORCE RLS observed. |
| Database authorization invariants proven? | **NO — NOT PROVEN** | Stage 1: I1-A/I1-B/I1-C NOT PROVEN. No WP1 binding trigger/function/composite-FK enforcing atomic binding/grant/protected-write coupling found. Runtime role retains some direct table grants (RLS-gated). |
| D7 implemented and verified? | **NO — NOT FOUND / UNKNOWN** | No D7 durability ack mechanism, HA/fencing, promotion barrier, or failover/incarnation controls found in repo config/code. F5/F5A mark provider/recovery authority unknown. |
| G1/G2 closed? | **NO — OPEN** | G2 explicitly NOT CLOSED in G2 report. G1 remains open per WP1/F5/F5A/Stage 1 evidence; no closure evidence. |

### Status vocabulary used

CONFIRMED, PARTIALLY CONFIRMED, NOT PROVEN, NOT FOUND, UNKNOWN, RESOLVED WITH EVIDENCE, OWNER DECISION REQUIRED.

---

## Section 2 — Consolidated security threat register

| ID | Security domain | Threat/finding | Evidence/source | Severity | Confidence | Affected component | Status |
|---|---|---|---|---|---|---|---|
| CF-LEG-AUDIT-001 | Audit baseline | Requested dashboard security/isolation audit (`docs/security/DASHBOARD_SECURITY_AND_ISOLATION_AUDIT.md`) unavailable; original finding IDs cannot be preserved/revalidated. | File search returned no match. | High (process risk) | CONFIRMED | Security governance/evidence baseline | NOT FOUND / UNKNOWN (prior findings not revalidated) |
| CF-G2-001 | Tenant isolation / RLS evidence | G2 baseline not closed: 0 PASS, 3 FAIL, 3 PARTIAL, 1 BLOCKED, 13 NOT RUN. | `CF_SEC_1_C_G2_EVIDENCE_REPORT.md` §4-5 | Critical | CONFIRMED | RLS/tenant isolation program | CONFIRMED open gap |
| CF-G2-002 | Migration/expected-set drift | G2-01/02/03 fail due to head/count mismatches vs written criteria (head `b5c100000001`, 33 policies, 28 RLS-enabled relations, `alembic_version` RLS off) pending owner-accepted updated criteria. | G2 report §3-4; `CF_SEC_1_C_O12_AND_METADATA_RESOLUTION.md` referenced in report | Medium | CONFIRMED | Evidence criteria / migration governance | CONFIRMED (documentation/evidence mismatch) |
| CF-O12-001 | Tenant isolation / authorization context | Legacy context getters `app.current_clinic_id()` / `app.current_user_id()` are SECURITY INVOKER, PUBLIC EXECUTE, and return caller-set GUC values; caller can set valid UUIDs. | `CF_SEC_1_C_O12_STAGE0_EVIDENCE.md` §4.1, §6, S-01/S-13 | Critical | CONFIRMED | DB context boundary; all legacy-getter-dependent policies | CONFIRMED vulnerability/gap (runtime exploitability NOT PROVEN) |
| CF-O12-002 | Tenant isolation / RLS policy dependency | 27/33 policies depend on legacy getters; only 4 use trusted getters. | O12 Stage-0 §5, S-03/S-06/S-07 | Critical | CONFIRMED | RLS policies for tenant tables | CONFIRMED |
| CF-O12-003 | Privileged function / audit integrity | `app.platform_set_clinic_status()` (SECURITY DEFINER) reads `app.current_user_id()` for audit actor. | O12 Stage-0 §5, S-16 | High | CONFIRMED | Platform clinic status / audit logs | CONFIRMED |
| CF-O12-004 | DB privilege hardening | PUBLIC revoke of legacy getters is unsafe standalone because no explicit runtime-role EXECUTE grants exist for them; cutover requires coordinated policy/function/grant sequencing. | O12 Stage-0 §4.1, §8-9 | High | CONFIRMED | DB function ACLs/migration planning | CONFIRMED planning constraint |
| CF-RLS-001 | RLS force/bypass | No `FORCE ROW LEVEL SECURITY` found; some tables explicitly `NO FORCE ROW LEVEL SECURITY` (availability tables). Table-owner/bypass paths remain a risk if role topology changes. | Stage 1; `ec102d445fbc` enables RLS; `f0a7c3b91e4c:57-58` NO FORCE RLS; grep no FORCE RLS | High | CONFIRMED | RLS-enforced tenant tables | PARTIALLY CONFIRMED control / gap open |
| CF-RLS-002 | Privileged role | `clinicflow_definer` is NOLOGIN BYPASSRLS; definer-owned SECURITY DEFINER functions exist. | `d9c2e4b17f60:14,96-97,114-116,138-140,602,609,618` | High | CONFIRMED | Privileged DB functions / role boundary | PARTIALLY CONFIRMED (by design) — needs strict scope review |
| CF-RLS-003 | Direct DML grants | Runtime role retains/granted direct table privileges for some operations (e.g., availability CRUD) while relying on RLS; prior broad grants also exist historically. | `ec102d445fbc` grants; `f0a7c3b91e4c:92-95`; Stage 1 C4 | High | PARTIALLY CONFIRMED | Runtime DB role / tenant tables | PARTIALLY CONFIRMED |
| CF-CTX-001 | Request-context binding | Request context is GUC/ledger based: `set_config`/`begin_request_context`/`end_request_contexts` with nonce; policies currently mostly read `app.current_*`. | `session.py:125-333`; `api/deps.py:131-220`; `TENANT_CONTEXT_FLOW.md`; O12 S-07 | High | CONFIRMED | API DB session context / RLS | PARTIALLY CONFIRMED (plumbing exists, trust boundary incomplete) |
| CF-WP1-001 | WP1 D1 | Trusted transaction identity primitive remains unresolved in WP1 sense (beyond GUC/ledger split). | WP1 errata §4; Stage 1 | High | CONFIRMED | WP1 architecture | OWNER DECISION REQUIRED / NOT PROVEN |
| CF-WP1-002 | WP1 D2 | Authoritative business write path not fully proven for all protected writes. | Stage 1 C4; WP1 errata | High | PARTIALLY CONFIRMED | Booking/billing/protected writes | NOT PROVEN |
| CF-WP1-003 | WP1 D3 / G1 | Authoritative allow/deny gate not proven DB-enforced for all protected writes. | Stage 1; no WP1 binding trigger found | Critical | CONFIRMED gap | DB authorization gate | NOT PROVEN / OPEN |
| CF-WP1-004 | WP1 D4 / G2 | Atomic claim-before-write not proven. | Stage 1 | Critical | CONFIRMED gap | Protected writes / grants | NOT PROVEN / OPEN |
| CF-WP1-005 | WP1 D5 | Idempotency exists for some paths but full D5 atomicity/reconciliation not proven; legacy core idempotency unused and unsafe pattern. | `services/idempotency.py:3-22,147-160`; `core/idempotency.py:45-124`; Stage 1 | High | CONFIRMED | Patient/booking/billing idempotency | PARTIALLY CONFIRMED |
| CF-WP1-006 | WP1 D6 | Audit completeness/tamper evidence for protected-write decisions not proven. | WP1 errata context; no dedicated evidence | Medium | NOT PROVEN | Audit/logging | NOT PROVEN |
| CF-WP1-007 | WP1 D7 / G1 | Durability acknowledgement, HA/fencing/failover/incarnation controls absent in repo evidence. | Stage 1 §3; F5/F5A; docker-compose/CI no HA config | Critical | CONFIRMED absence in repo | Deployment/DB HA/recovery | NOT FOUND / OWNER DECISION REQUIRED |
| CF-WP1-008 | I1-A | Binding authority/lifecycle not proven. | Stage 1 §6 | High | CONFIRMED gap | Authorization architecture | NOT PROVEN |
| CF-WP1-009 | I1-B | Atomic binding/grant/protected-write coupling not proven. | Stage 1 §6; no binding trigger/function | Critical | CONFIRMED gap | DB/business write path | NOT PROVEN |
| CF-WP1-010 | I1-C | Grant consumption enforcement not proven across all protected writes. | Stage 1 §6 | Critical | CONFIRMED gap | Protected writes | NOT PROVEN |
| CF-TXN-001 | Unknown-commit reconciliation | No runtime unknown-commit reconciliation mechanism found; timeout/commit failure semantics not fully reconciled. | Stage 1; WP1 E3/E4; idempotency service limited tx semantics | High | PARTIALLY CONFIRMED | API/worker/db workflows | NOT FOUND |
| CF-TXN-002 | DB timeout controls | No server-side tx timeout settings configured in repo; only test-local `statement_timeout`. Production PG settings unknown. | config/session/compose/CI grep; `test_a23_b6_helper_rollback.py:93` | High | CONFIRMED | DB/runtime ops | NOT FOUND / UNKNOWN (deployment) |
| CF-TXN-003 | Prepared transaction scope | No 2PC/prepared-tx evidence; `transaction_timeout` would not cover prepared tx on PG17 per docs (scope decision needed). | Stage 1; WP1 E4 | Medium | PARTIALLY CONFIRMED | DB tx policy | OWNER DECISION REQUIRED |
| CF-AUTH-001 | Authentication/session | JWT+DB-session validation exists; refresh rotation/revocation present in code paths. Security properties not independently revalidated end-to-end in this pass. | `api/deps.py`, `services/auth.py`, G2 not-run suites | Medium | PARTIALLY CONFIRMED | Auth API/session | PARTIALLY CONFIRMED / NOT PROVEN |
| CF-AUTH-002 | Reset/verification token handling | Password reset/email verification token flows exist; token dedupe/outbox handling present. Abuse/rate-limit/expiry/one-time guarantees need focused verification. | `api/v1/auth.py:135-162`; `services/auth.py:458-471+`; `services/notifications.py`; `worker.py` | Medium | PARTIALLY CONFIRMED | Auth recovery flows | PARTIALLY CONFIRMED |
| CF-AUTHZ-001 | Object-level / role-level authorization | Route-level dependencies and service checks exist in places, but complete object-level coverage not independently proven. G2 cross-tenant/object tests NOT RUN. | `TENANT_CONTEXT_FLOW.md`; G2 report G2-10/11/16 NOT RUN | High | NOT PROVEN | API endpoints/services | NOT PROVEN |
| CF-API-001 | Input validation / mass assignment | Pydantic schemas used broadly (repo pattern), but no endpoint-by-endpoint mass-assignment review completed; prior audit unavailable. | codebase pattern (partial), missing audit | Medium | NOT PROVEN | API schemas/endpoints | NOT PROVEN / not revalidated |
| CF-ABUSE-001 | Rate limiting | In-memory rate limiter middleware exists (default 100/min) and auth/payment constants defined, but limiter is process-local and not applied per-route for sensitive endpoints; no distributed enforcement. | `backend/app/core/rate_limit.py:24-249`; `main.py:63` | Medium | CONFIRMED | API abuse control | PARTIALLY CONFIRMED |
| CF-ABUSE-002 | CSRF | No CSRF middleware/token validation found in backend app search. Cookie-based flows may need CSRF assessment depending deployment/auth mode. | grep `CSRF/csrf` no matches | Medium | PARTIALLY CONFIRMED | Browser-auth flows | NOT PROVEN / needs assessment |
| CF-UPLOAD-001 | Upload/storage security | No upload/storage handlers found in backend app search. | grep `upload/UploadFile/multipart/storage` no matches | Low | PARTIALLY CONFIRMED | File handling | NOT FOUND (current surface) |
| CF-LOG-001 | Sensitive-data logging/redaction | Redaction filter exists and SQLAlchemy hides parameters; not independently verified across all logs/exceptions. | `core/redaction.py`; `db/session.py:20-23` | Medium | PARTIALLY CONFIRMED | Logging/observability | PARTIALLY CONFIRMED |
| CF-SECRET-001 | Secrets/config | Secret validation rejects placeholders/short secrets; production config includes rate limits/CORS/cookie settings. Deployment secret management unknown. | `core/config.py:5-167` | Medium | PARTIALLY CONFIRMED | Config/secrets | PARTIALLY CONFIRMED / UNKNOWN (deployment) |
| CF-DEPS-001 | Dependency/supply chain | Dependencies declared (`fastapi`, `sqlalchemy`, `alembic`, `psycopg`, `pyjwt`, etc.) but no SBOM/CVE scan evidence in this pass. | `backend/pyproject.toml` (not deeply reviewed), CI installs deps | Medium | NOT PROVEN | Build/dependencies | NOT PROVEN |
| CF-TEST-001 | Security regression coverage | Many security tests/docs exist, but critical G2/O12/WP1 suites not run / not passing as closure evidence; O12 Stage-0 and G2 report show NOT RUN/PARTIAL. | G2 report; O12 Stage-0 | High | CONFIRMED | Verification program | CONFIRMED gap |

**Note on duplication:** CF-O12-001/002/003 are related (same legacy-getter trust boundary) but listed separately because they affect different controls (context trust, policy dependency surface, definer audit integrity). CF-WP1-003/004/009/010 overlap by design and are cross-referenced through WP1 traceability.

---

## Section 3 — Critical and high-priority remediation

### Prioritization rules

- Priority reflects security impact/dependency, **not** evidence confidence.
- Unverified but potentially severe risks are listed as **urgent investigation** items where not independently confirmed.
- A confirmed exploitable vulnerability must not wait for full WP1 architecture closure.

### P0 — Immediate security containment (confirmed/urgent)

| Priority | Item | Why P0 | Evidence confidence | Required immediate action (planning only) |
|---|---|---|---|---|
| P0 | CF-O12-001/002/003 legacy caller-controlled GUC context boundary | Caller-set GUCs can drive legacy getters; 27 policies + 1 definer audit path depend on them. Potential tenant-isolation/authz bypass risk. | CONFIRMED mechanism; exploitability in deployed runtime **NOT PROVEN** | Treat as urgent containment/investigation: confirm runtime role exposure and feasible exploit paths in controlled authorized test; plan coordinated cutover to trusted context getters (O12 Stage-1 sequence) before any PUBLIC revoke. |
| P0 | CF-G2-001 G2 not closed / missing negative proof | No independent proof tenant isolation holds under forged context/cross-tenant scenarios. | CONFIRMED | Block production claim; execute/obtain authorized evidence for G2-05–20 on correct disposable target after owner-accepted criteria. |
| P0 | CF-LEG-AUDIT-001 missing requested audit | Prior critical/high findings may exist but cannot be revalidated. | CONFIRMED missing | Locate/provide the audit or perform a new authorized security audit; do not assume absent. |

*No independently evidenced active production data breach was observed in this read-only repo pass; absence of evidence is not proof of safety.*

### P1 — Core tenant and authorization correctness

- CF-RLS-001/002/003: RLS force model, definer/BYPASSRLS scope, direct DML privilege boundaries.
- CF-CTX-001: complete trusted-context cutover (request lifecycle + policy/function dependencies).
- CF-AUTHZ-001: object-level and role-level endpoint coverage.
- CF-WP1-001/002/003/004/008/009/010: D1-D4, G1/G2, I1-A/B/C design and proof.
- CF-TEST-001: negative cross-tenant/forgery/object-level regression suites.

### P2 — Transaction and operational resilience

- CF-WP1-005 / CF-TXN-001: D5 idempotency correctness and unknown-commit reconciliation.
- CF-WP1-007: D7 durability acknowledgement, HA, physical fencing, failover, restore/clone/incarnation safety.
- CF-TXN-002/003: transaction/timeout/pooler controls and prepared-tx scope decision.

### P3 — Additional security hardening

- CF-AUTH-001/002: auth/session/reset/verification hardening verification.
- CF-ABUSE-001/002: rate limiting, abuse prevention, CSRF assessment/controls.
- CF-UPLOAD-001: keep absent or harden before introducing uploads.
- CF-LOG-001 / CF-SECRET-001: logging redaction and secret/config deployment controls.
- CF-DEPS-001: dependency/SBOM/CVE process.
- CF-API-001: endpoint mass-assignment/input validation review.

---

## Section 4 — WP1, D1–D7 and G1–G9 integration

| Requirement | Current evidence | Open gap | Required decision | Remediation dependency | Verification criteria | Status |
|---|---|---|---|---|---|---|
| D1 Trusted transaction identity primitive | GUC/ledger context primitives exist (`begin_request_context`, trusted getters), but 27 policies still depend on legacy GUC getters; caller-set GUCs observed. | Trusted identity not fully authoritative across policies/functions. | O12 cutover decision (D3 in O12 Stage-0) and execution approval. | CF-O12-001/002/004, deployment DB evidence. | All relevant policies/functions use trusted identity; legacy getters cannot be caller-forged; negative forgery tests pass. | PARTIALLY CONFIRMED / OWNER DECISION REQUIRED |
| D2 Authoritative business write path | Some writes via services/definer functions; direct table grants remain for some tables. | No single proven authoritative path for all protected writes. | Define authoritative write paths per domain. | Inventory of write paths; privilege hardening. | Protected writes only through approved paths; direct DML blocked where not approved. | NOT PROVEN |
| D3 Authoritative allow/deny gate | RLS policies exist; legacy context trust weak. No WP1 gate object. | Gate not proven trustworthy/complete. | O12 + WP1 gate model. | D1, RLS cutover, policy review. | Forged context/tenant mismatch denied; cross-tenant matrix passes. | NOT PROVEN |
| D4 Atomic claim-before-write | No WP1 mechanism found. | No atomic binding/grant claim tied to write. | WP1 design/owner approval. | D1-D3, D5. | Concurrent/replay attempts cannot produce unauthorized or duplicate committed effects. | NOT PROVEN |
| D5 Idempotency/duplicate prevention | Service uses `INSERT...ON CONFLICT DO NOTHING` on `uq_idempotency_scope_key` for some flows; legacy core idempotency unused. | Not proven for all protected writes; no full reconciliation. | D5 scope/behavior decisions; E1/E4 related decisions. | D2/D4, schema constraints. | Same-key replay returns same outcome; different payload conflicts; no duplicate committed business rows. | PARTIALLY CONFIRMED |
| D6 Audit completeness | Audit tables/functions exist in parts; definer function writes audit actor from legacy getter. | Completeness/tamper/actor integrity not proven. | Audit requirements/retention. | D1/D2, logging policy. | Protected-write decisions produce required audit records with trusted actor/tenant. | NOT PROVEN |
| D7 Durability acknowledgement | No repo evidence of D7 mechanism/HA/fencing. | D7 undefined/unimplemented/unverified. | D7 contract, provider/HA/fencing model. | Deployment evidence, WP1 E3/E4 decisions. | Authoritative ack defined; failover/fencing/restore scenarios proven. | NOT FOUND / OWNER DECISION REQUIRED |
| G1 | D7/authority gap documented in F5/F5A; no closure evidence. | External generation authority/fencing/durability barrier absent. | Owner architecture decision. | D7, deployment/provider facts. | Proven authority/fence/recovery barrier. | OPEN |
| G2 | D7 physical fencing / failover safety not evidenced. | No fencing/promotion/split-brain controls. | Owner/provider decision. | D7/G1. | Former primary cannot accept authoritative writes after promotion/fence. | OPEN |
| G3 | Unknown from available WP1 source (WP1 Rev-5 body not in repo). | Gap definition not revalidated from source text. | Obtain WP1 Rev-5 source. | WP1 source. | Source-reviewed gap closure criteria. | UNKNOWN |
| G4 | Unknown from available WP1 source. | Same as G3. | Obtain WP1 Rev-5 source. | WP1 source. | Same. | UNKNOWN |
| G5 | Unknown from available WP1 source. | Same as G3. | Obtain WP1 Rev-5 source. | WP1 source. | Same. | UNKNOWN |
| G6 | Unknown from available WP1 source. | Same as G3. | Obtain WP1 Rev-5 source. | WP1 source. | Same. | UNKNOWN |
| G7 | Unknown from available WP1 source. | Same as G3. | Obtain WP1 Rev-5 source. | WP1 source. | Same. | UNKNOWN |
| G8 | Unknown from available WP1 source. | Same as G3. | Obtain WP1 Rev-5 source. | WP1 source. | Same. | UNKNOWN |
| G9 | Unknown from available WP1 source. | Same as G3. | Obtain WP1 Rev-5 source. | WP1 source. | Same. | UNKNOWN |
| I1-A | Context primitives exist; no WP1 binding lifecycle. | Binding authority/lifecycle unimplemented/unproven. | WP1 I1-A design approval. | D1/D3. | Binding lifecycle enforced and tested. | NOT PROVEN |
| I1-B | No DB coupling mechanism found. | Atomic binding/grant/protected-write coupling missing. | WP1 I1-B design approval. | D2/D4/D5/I1-A. | No protected write commits without valid binding+grant consumption. | NOT PROVEN |
| I1-C | No complete consumption enforcement proof. | Grant replay/partial consumption possible in unproven areas. | WP1 I1-C design approval. | I1-B. | Reuse/stale/invalid grants fail closed. | NOT PROVEN |
| E1 (WP1 errata) | Documentation clarification only. | Retention/reconciliation not implemented. | Owner decisions on retention/reconciliation. | D5/D7. | Evidence-backed reconciliation/retention behavior. | OWNER DECISION REQUIRED |
| E2 (WP1 errata) | Documentation clarification only; no trigger exists. | Trigger privilege/mode/call-path unverified. | Target PG version + SECURITY INVOKER/DEFINER decision. | D1-D4/I1-B, PG target evidence. | Target-version verified privilege model and tests. | OWNER DECISION REQUIRED / NOT PROVEN |
| E3 (WP1 errata) | Documentation clarification only. | D7/COMMIT ordering unproven. | D7 contract. | D7/G1/G2. | Durability ordering evidence. | OWNER DECISION REQUIRED |
| E4 (WP1 errata) | Repo shows PG17 images in dev/CI; no timeout config; no prod target. | `transaction_timeout` availability/behavior and prepared-tx scope unresolved for real target. | Production PG target + timeout strategy + prepared-tx scope. | Ops/deployment evidence. | Verified PG target/config and timeout behavior. | OWNER DECISION REQUIRED |
| E5 (WP1 errata) | Documentation clarification only. | Composite FK not a complete invariant. | WP1 design choice. | I1-B design. | Enforced invariant with approved mechanism. | OWNER DECISION REQUIRED |
| E6 (WP1 errata) | Idempotency service uses named conflict target `(scope,key)`. | Only partial path evidence; not full D5/WP1 closure. | Confirm scope for all protected writes. | D5. | All protected writes use approved conflict targets/semantics. | PARTIALLY CONFIRMED |

**G1/G2 remain OPEN.** G3-G9 remain **UNKNOWN** here because WP1 Revision-5 source text is not present in the repository; do not mark closed or resolved.

---

## Section 5 — Remediation work packages

| WP ID | Objective | Threats addressed | Exact affected components/files (known) | Required prerequisite evidence | Proposed remediation scope | Dependencies | Risks of changing existing behavior | Required regression tests | Security verification criteria | Explicit approval required before implementation |
|---|---|---|---|---|---|---|---|---|---|---|
| WP-00 | Establish security baseline and evidence inventory | CF-LEG-AUDIT-001, CF-G2-002, CF-TEST-001 | `docs/security/*`, `docs/architecture-evolution/*`, missing dashboard audit | Read-only repo access; owner-provided missing audit/artifacts | Reconcile source inventory; locate missing dashboard audit; freeze evidence index; do not rewrite history. | None | Low (documentation only) | N/A (doc) | Evidence inventory complete; missing items explicitly listed. | Owner approval to treat inventory as baseline |
| WP-01 | Confirm deployment PG/security baseline | CF-WP1-007, CF-TXN-002/003, CF-SECRET-001 | `docker-compose.yml`, `.github/workflows/ci.yml`, `backend/app/core/config.py`, deployment env/provider (external) | Owner-provided deployment/DB config evidence | Capture actual PG version/provider/topology/settings/secret management; classify prod vs dev/CI. | WP-00 | None if read-only | Config verification checklist | PG target/settings/HA posture VERIFIED or explicitly UNKNOWN. | Owner authorization to access/delegate deployment evidence |
| WP-02 | O12 legacy-getter containment and cutover plan | CF-O12-001..004, CF-CTX-001, CF-WP1-001/003 | RLS policies in migrations (`ec102d445fbc` etc.), `app.platform_set_clinic_status` (`d9c2e4b17f60`), `app.current_*` functions, app DB context code | WP-01 where relevant; disposable test env approval; O12 decision | Design coordinated migration: trusted-context lifecycle, policy rewrites, definer function update, explicit grants, legacy getter delegation/revoke sequencing. | WP-00, WP-01, Gate 0/2 | High: auth/policy breakage can deny legitimate access or open gaps | N3/N4/N7 forgery negatives; cross-tenant matrix; auth/session HTTP tests | No caller-set GUC can authorize tenant data; policies/functions use trusted context. | Owner decision D3/O12 + implementation approval |
| WP-03 | RLS/role/privilege hardening | CF-RLS-001..003, CF-WP1-002 | `ec102d445fbc`, `d9c2e4b17f60`, `f0a7c3b91e4c`, `b1d4f6a90c72`, future role migrations | Role/grant inventory on target; WP-01 | Review FORCE RLS strategy; minimize direct DML grants; constrain definer scope/search_path/ownership; remove obsolete enable_rls script usage. | WP-01, WP-02 | High: can break writes/worker/admin flows | Role/privilege matrix tests; CRUD smoke per role | Runtime role cannot bypass intended boundaries; definer functions least privilege. | Owner approval + DBA/ops review |
| WP-04 | API auth/session/object-level authorization hardening | CF-AUTH-001/002, CF-AUTHZ-001, CF-API-001 | `api/deps.py`, `api/v1/*`, `services/*`, auth routes/services | Endpoint inventory; WP-02 context model | Verify object-level checks per endpoint; tighten role checks; review reset/verify token lifecycle; document auth boundaries. | WP-02 | Medium: may block existing flows | Endpoint authz tests, negative IDOR/cross-tenant tests, auth flow tests | Unauthorized role/tenant/object access denied. | Owner approval for behavior changes |
| WP-05 | WP1 authorization invariant design (I1-A/B/C, D2-D4) | CF-WP1-001..004/008..010 | Booking/billing/protected write paths, DB functions/triggers/policies (future) | WP-01, WP-02, owner decisions on WP1/E2/E5 | Produce approved design for binding/grant/consumption/protected-write coupling; no code yet. | WP-02, WP-03 | High if later implemented poorly | Design review checklist | Design proves fail-closed invariants before implementation. | Explicit owner approval of WP1 design |
| WP-06 | Idempotency and unknown-commit handling | CF-WP1-005, CF-TXN-001, E1/E6 | `services/idempotency.py`, `core/idempotency.py` (legacy), booking/billing/catalog endpoints/services | WP-05 decisions; DB constraint inventory | Standardize idempotency pattern; remove/retire legacy unused unsafe decorator path; define reconciliation for unknown outcomes. | WP-05 | Medium/high: duplicate/missing business effects | Concurrency/retry/replay tests; crash/timeout simulations (authorized) | No duplicate committed effects; unknown outcomes reconciled safely. | Owner approval; implementation gate |
| WP-07 | D7 durability/HA/fencing/recovery program | CF-WP1-007, CF-TXN-002/003, G1/G2 | Deployment/provider config/runbooks (external), outbox/worker behavior | WP-01 deployment facts; owner D7 decision | Define D7 ack contract, HA topology, fencing, failover, backup/restore/clone/incarnation controls, tx timeout strategy. | WP-01 | Operational | Failover/fencing/restore drills (authorized) | D7/G1/G2 criteria evidenced. | Owner/provider/ops approval |
| WP-08 | Operational/app hardening | CF-ABUSE-001/002, CF-LOG-001, CF-SECRET-001, CF-DEPS-001, CF-UPLOAD-001, CF-API-001 | `core/rate_limit.py`, `main.py`, config, logging, dependency manifests, future upload code | WP-01, WP-04 | Distributed/routed rate limits, CSRF assessment, logging/secret hardening, dependency scanning, upload guardrails before use. | WP-01/04 | Medium: client behavior/rate-limit false positives | Abuse tests, CSRF tests, dependency scan, config validation | Hardening controls verified without breaking legitimate flows. | Owner approval |
| WP-09 | Independent security verification | CF-TEST-001, CF-G2-001 | Test suites/CI/evidence runbooks | WP-02..08 as applicable | Execute approved negative/positive security suites; capture evidence artifacts. | Prior WPs | Low | Full security regression suite | Criteria in Section 6 met with evidence. | Owner approval for test execution/evidence handling |

---

## Section 6 — Verification and acceptance criteria

| Domain | Criterion | Test designed | Test executed | Test passed | Independently verified |
|---|---|---|---|---|---|
| Tenant isolation | Clinic A cannot read/modify Clinic B rows for every tenant table. | PARTIAL (G2 matrix referenced) | NOT RUN (G2-10) | NOT PROVEN | NO |
| Forged context | Caller-supplied GUC/headers/params cannot establish trusted tenant identity. | PARTIAL (O12/G2 N3/N4/N7 defined) | NOT RUN / Stage-0 only showed mechanism | NOT PROVEN | NO |
| Role authz | Receptionist cannot perform clinic-admin/platform-admin actions. | NOT PROVEN in this pass | NOT RUN | NOT PROVEN | NO |
| Object-level authz | Doctor cannot access unauthorized clinic/appointment/patient data by ID tampering. | NOT PROVEN | NOT RUN | NOT PROVEN | NO |
| RLS boundaries | Runtime role cannot bypass approved DB authorization boundaries; FORCE/owner bypass behavior verified per design. | PARTIAL (G2-16/ACL evidence) | PARTIAL | NOT PROVEN | NO |
| Privileged functions | Definer functions use least privilege, pinned search_path, safe ownership, no caller-controlled identity. | PARTIAL (O12/SR02 evidence) | PARTIAL | NOT PROVEN | NO |
| I1-A/B/C | Grant replay/stale/invalid binding fails closed; protected write cannot commit without required authorization consumption. | NO (design pending) | NO | NOT PROVEN | NO |
| Idempotency | Duplicate same-key request does not create duplicate committed business effect; different payload conflicts. | PARTIAL (tests may exist, not run) | NOT RUN | NOT PROVEN | NO |
| Unknown commit | Timeout/connection loss/commit uncertainty reconciled without assuming success/rollback. | NO | NO | NOT PROVEN | NO |
| HA/fencing | Failover cannot allow unfenced former primary to accept authoritative writes. | NO | NO | NOT PROVEN | NO |
| Restore/clone/incarnation | Restored/cloned DB cannot silently reuse old authorization epoch. | NO | NO | NOT PROVEN | NO |
| Legitimate flows | Existing booking/scheduling/reception/billing/admin/platform flows still work after controls. | PARTIAL | NOT RUN | NOT PROVEN | NO |

**Rule:** No criterion above is marked passed. Evidence collection/execution is required.

---

## Section 7 — Dependency and change-risk matrix

| Change area | Depends on | Can break if mishandled | Risk | Preferred approach |
|---|---|---|---|---|
| Legacy getter/O12 cutover | O12 decision, trusted context lifecycle, explicit grants, policy rewrite sequencing | All tenant-scoped reads/writes, login-adjacent flows, platform status audit, background jobs | Critical | Single reviewed migration sequence with rollback rehearsal on disposable DB (per O12 Stage-0). |
| RLS policy rewrites | Trusted getter correctness, role grants, app context setup | Appointment/queue/billing/catalog/patient/admin queries return empty/deny | Critical | Table-by-table or domain-batched cutover with negative/positive tests. |
| FORCE RLS / role grants | Owner role topology, migration role needs, definer design | Migrations, admin maintenance, worker jobs | High | Explicit role inventory first; smallest privilege changes. |
| Definer function changes | Caller identity source, search_path/ownership review | Auth, platform admin, public lookup, outbox operations | High | One function family at a time; signature/contract tests. |
| Idempotency standardization | Endpoint inventory, DB constraints, tx semantics | Booking/payment/queue duplicates or false conflicts | High | Keep existing unique constraints; migrate callers incrementally. |
| D7/HA/fencing | Provider/deployment facts, owner decision | Availability, failover, recovery, split-brain safety | Critical | Design/runbook before implementation; no prod assumption. |
| Rate limit/CSRF hardening | Client/auth flow understanding | Legitimate browser/API clients, login/reset flows | Medium | Observe existing flows; staged rollout. |
| Auth token/reset changes | Notification/outbox contract, user UX | Password reset/email verification | Medium | Preserve token one-time/expiry semantics; add tests. |

**No broad rewrite recommended** where narrow, evidence-backed fixes are possible.

---

## Section 8 — Implementation approval gates

| Gate | Name | Required evidence / approval | Status |
|---|---|---|---|
| Gate 0 | Security baseline and evidence accepted | WP-00/WP-01 evidence package; missing audit disposition; owner acceptance. | NOT COMPLETE |
| Gate 1 | P0 containment plan approved | O12 containment/cutover plan, G2 evidence plan, urgent investigation scope approved. | NOT COMPLETE |
| Gate 2 | Tenant-isolation and privilege remediation approved | WP-02/WP-03 design reviewed; target PG/role facts known. | NOT COMPLETE |
| Gate 3 | WP1 authorization design approved | WP-05 design (D1-D6, I1-A/B/C, E1-E6 decisions) approved. | NOT COMPLETE |
| Gate 4 | D5/D7 transaction and recovery design approved | WP-06/WP-07 approved; D7 contract/fencing/runbook accepted. | NOT COMPLETE |
| Gate 5 | Implementation independently reviewed | Code/migration review evidence. | NOT COMPLETE |
| Gate 6 | Security regression and isolation tests passed | Executed passing evidence for Section 6 criteria. | NOT COMPLETE |
| Gate 7 | Production-readiness assessment approved | Owner-approved go/no-go with residual risks documented. | NOT COMPLETE |

No gate is complete. Owner approval is required where stated.

---

## Section 9 — Immediate next actions (smallest practical order)

1. **Obtain missing dashboard audit or formally declare it unavailable** (CF-LEG-AUDIT-001). If found, extract IDs and revalidate against current code.
2. **Establish actual deployment PostgreSQL/provider/security configuration** (WP-01): exact PG version, managed provider/topology, HA/replication settings, `transaction_timeout`/`statement_timeout`/`idle_in_transaction_session_timeout`/`lock_timeout`/`synchronous_commit`/`synchronous_standby_names`/`max_prepared_transactions`, role topology, secret management. (Smallest blocker-clearing step.)
3. **Run an authorized, read-only/controlled O12 risk confirmation** on disposable non-production environment: confirm whether runtime credentials can exploit caller-set GUC path under current policy set; capture evidence (no production DB).
4. **Approve O12 cutover plan** (WP-02) based on Stage-0 sequence; do not apply PUBLIC revoke standalone.
5. **Reconcile G2 acceptance criteria to actual head/policy/table counts** (owner decision path already noted in G2 report) and schedule G2-05–20 evidence runs.
6. **Start privilege/RLS hardening review** (WP-03) in parallel with O12 planning; prioritize definer scope and direct DML grants.
7. **After P0/P1 containment decisions,** proceed to WP1 D5/D7 design packages (WP-05/06/07). Do not block confirmed app-level vulnerability fixes on full WP1 architecture.

---

## Section 10 — Final limitations and unresolved decisions

### Missing external deployment evidence
- Actual production PostgreSQL provider, version, topology, HA/replication, failover/fencing, backup/restore/clone/incarnation controls.
- Deployed DB settings for timeouts/isolation/replication/prepared transactions.
- Runtime role memberships/grants/ownership in deployed DB.
- Secret management, WAF/proxy/rate-limit infrastructure, CSRF protections at edge.

### Missing runtime database evidence
- No live DB inspection performed.
- No runtime proof of trigger/function privilege behavior, RLS enforcement under real roles, or failover behavior.

### Unverified findings
- Requested dashboard security audit findings (document missing).
- Endpoint-by-endpoint object-level authorization completeness.
- Auth/reset/verification abuse resistance in deployed configuration.
- Dependency CVE posture.
- All Section 6 criteria.

### Owner decisions required
- O12/D3 legacy getter handling and cutover authorization.
- Actual production PG target/provider and accepted baseline.
- D7 durability/ack/fencing/HA model.
- Prepared-transaction scope.
- Total tx-lifetime timeout strategy per target PG.
- WP1 D1-D6, I1-A/B/C, E1-E6 decisions; G3-G9 source review.
- G2 expected-set acceptance (G2-01/02/03/20 path).

### Implementation approvals still required
- Any code/migration/policy/function/role/config change.
- Any test execution against non-disposable or shared environments.
- Any deployment/runbook change.

### Security controls not independently verified
- Tenant isolation end-to-end.
- I1-A/B/C and WP1 controls.
- D7/HA/fencing/recovery.
- Unknown-commit reconciliation.
- Complete authz/object-level coverage.
- Abuse/rate-limit/CSRF effectiveness.

**Explicit statement:** Creating this plan does **not** remediate vulnerabilities, does **not** close G1/G2, does **not** prove tenant isolation, and does **not** make ClinicFlow production-ready.
