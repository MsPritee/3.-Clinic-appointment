# 06 — Architecture Compliance Summary

**Audit date:** 2026-11-19
**Overall headline:** the implementation genuinely follows the *functional* architecture for the most part, but diverges materially from the owner-approved *security target* architecture for the public boundary and trusted context. No P0 exploit was confirmed in this audit; four P1 deviations are confirmed.

## 1. Scoring method

Per requirement in `02_ARCHITECTURE_COMPLIANCE_MATRIX.md`:
- weight = 1 for MATCH, 0.5 for PARTIAL MATCH, 0 for MISMATCH / NOT IMPLEMENTED.
- denominator = MATCH + PARTIAL MATCH + MISMATCH + NOT IMPLEMENTED.
- NOT VERIFIED and NOT APPLICABLE are excluded and reported explicitly.
- compliance % = weighted points / denominator × 100, rounded to one decimal.
- **Override rule:** a confirmed P0 finding would cap the overall verdict regardless of score. No P0 was confirmed; P1 findings are listed prominently below.

## 2. Category scores

| Category | M | P | MM | NI | NA | Denominator | Points | Compliance | Main reason |
|---|---|---|---|---|---|---|---|---|---|
| Overall architecture | 10 | 6 | 0 | 0 | 1 | 16 | 13.0 | **81.3%** | Modular backend and single DB present; separate apps/APIs realised as route groups; standalone mode ≠ independent sites |
| Frontend/backend separation | 3 | 3 | 0 | 0 | 0 | 6 | 4.5 | **75.0%** | Clean client/API split; duplicated phone validation and slot picker; hand-maintained types |
| Tenant architecture | 5 | 2 | 1 | 0 | 0 | 8 | 6.0 | **75.0%** | Strong clinic resolution/RLS; own-data only in app layer; trusted getter flip missing |
| Public clinic website integration | 7 | 1 | 0 | 0 | 0 | 8 | 7.5 | **93.8%** | Public APIs and branding data-driven; one SPA rather than separate sites |
| Appointment and booking flow | 10 | 1 | 0 | 0 | 0 | 11 | 10.5 | **95.5%** | Full server-side rules, idempotency, invoice, audit; doctors not notified, 409 flattening |
| Database architecture | 6 | 1 | 0 | 0 | 0 | 7 | 6.5 | **92.9%** | Single authoritative DB, FKs/exclusion/roles; offline CLI seed bypass is an operator caveat |
| Security and RLS | 6 | 5 | 4 | 0 | 1 | 15 | 8.5 | **56.7%** | Real auth/tenant controls, but public boundary/projection/role deviate from approved target; limiter/cookie/outbox issues |
| Reception and doctor workflows | 5 | 1 | 0 | 0 | 0 | 6 | 5.5 | **91.7%** | Workflows work; two divergent status/permission maps |
| Billing and payment flow | 6 | 1 | 0 | 0 | 0 | 7 | 6.5 | **92.9%** | Idempotent payments and receipts; refunds lack idempotency/lock |
| Queue management | 5 | 0 | 0 | 0 | 0 | 5 | 5.0 | **100.0%** | Atomic tokens, transitions, no public PII |
| Patient appointment tracking | 4 | 1 | 0 | 0 | 0 | 5 | 4.5 | **90.0%** | Own appointments/notifications/invoices; no anonymous reference verification flow |

**Weighted overall:** 78.0 / 94 = **83.0%** (94 scored requirements; 2 NOT APPLICABLE excluded; 0 NOT VERIFIED).

## 3. Overall assessment by dimension

- **Technically implemented:** yes — nearly all modules and flows exist.
- **Functionally verified:** largely — through source tracing and prior test suites; not re-executed in this audit.
- **Usability verified:** not part of this audit (prior AI manual report covers it).
- **Security verified:** partially — tenant resolution and clinic RLS are well evidenced; public boundary, getter flip, own-data DB predicates, rate limiting and cookie hardening are not at target.
- **Partially verified:** security target compliance, multi-website topology, patient tracking.
- **Not verified:** live DB behaviour (DB offline during audit), production deployment config, browser behaviour (no browser session used here).

## 4. Confirmed P1 findings (do not hide behind the score)

1. GAP-01 — public booking returns full `AppointmentOut` (patient/invoice/queue) instead of the approved minimal confirmation.
2. GAP-02 — public booking uses the anonymous clinic-GUC session rather than the approved zero-grant public role + definer operation.
3. GAP-03 — refunds are non-idempotent and unlocked.
4. GAP-04 — trusted context getters exist but no RLS policy uses them.
5. GAP-05 — receptionist completion diverges between status and queue paths.

No **P0** was confirmed: no cross-tenant read/write, auth bypass, or data loss was demonstrated in this audit. Prior Req9/Req10/RLS suites report denial, but those suites were **not re-run here**.

## 5. Answers to the audit questions

1. **How much is implemented?** 83.0% weighted compliance across 94 scored requirements; all major modules exist.
2. **What matches completely?** Frontend/backend API separation, single authoritative DB, server-side tenant resolution, generic 404, clinic-scoped RLS invocation, slot/booking rules and idempotency, queue tokens/transitions, payments/receipts, reports, clinic configuration boundaries.
3. **What is partial?** Independent website topology, separate apps/APIs, doctor/patient own-data at DB layer, trusted-context policy flip, rate limiting, cookie hardening, worker outbox, patient verification semantics, refund integrity.
4. **What contradicts the expected architecture?** Public booking write boundary and response projection (vs owner-approved security target); policy reliance on GUCs instead of trusted getters.
5. **What important parts are not implemented?** Zero-grant public role / F22 definer booking, minimal public confirmation projection, doctor/patient RLS predicates, DB-level own-data enforcement, fully functional readiness probes, worker tenant context, public tracking-by-reference (postponed/derived only).
6. **Critical security or tenant-isolation gaps?** No confirmed P0; four P1 deviations above. Clinic isolation itself is strong in source and prior tests.
7. **Does the Sunrise integration follow the expected design?** Partially. There is no Sunrise-specific business logic (only seed data and demo copy), and Sunrise uses the generic slug-based public API with its brand colour. But it is the same SPA rather than an independently deployed branded website.
8. **Can the implementation support multiple independently branded clinic websites without duplicating the core booking system?** Yes at the **data/API** level (slug-keyed APIs, brand fields, one shared backend booking core). No at the **deployment** level (one SPA/build; standalone mode only changes layout and return link).
9. **Top 10 gaps:** GAP-01…GAP-10 in `05_ARCHITECTURE_GAP_ANALYSIS.md`.
10. **Recommended order:** public boundary/projection (owner decision) → refund integrity → trusted getter flip → unified transitions → scoping/worker → operational hardening → maintainability.

## 6. Important unresolved questions for the owner

1. Is "independently branded clinic websites" a strict deployment requirement (separate hosts/themes), or is the data-driven standalone mode acceptable?
2. Is the breaking public confirmation projection change (SC-03) approved?
3. Should the F22 definer booking / `clinicflow_public` zero-grant role be implemented now, given it is a Phase 3 target in the security programme?
4. Should the R4 trusted-getter flip be scheduled before or after the public boundary rework?
5. Should doctor/patient own-data RLS predicates be added, accepting migration/test effort?
6. How should worker context be established without weakening the AF-15 fail-closed gate?
7. Should receptionist `complete` be permitted consistently in both paths, or removed from queue path?
8. Are synthetic-only demo operations acceptable for the CLI seed bypass caveat?

## 7. Preservation statement

No application code, configuration, migration, database object, RLS policy or role was modified during this audit. No tests were executed. Git state at audit start: branch `main`, HEAD `6bb269f first commit`, 137 dirty entries, no staged changes; only documentation under `docs/architecture-evolution/` was added. No commit/push/deployment.
