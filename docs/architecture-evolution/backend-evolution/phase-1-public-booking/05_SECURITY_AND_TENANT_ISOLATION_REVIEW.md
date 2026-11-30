# 05 — Security and Tenant Isolation Review (Phase 1 scope)

## Verified current behaviour (CONFIRMED)
- Public routes use anonymous DB session; tenant resolved server-side by definer `app.public_clinic_profile(slug)`; no client clinic UUID trusted.
- Doctor/service/branch and slot validation remain in `resolve_service`/`bookable_slot`/`create_booking` (shared engine).
- Idempotency remains DB-backed with clinic scope; v2 uses the same key/payload semantics.
- Cross-clinic denial and Req9 generic 404 remain unchanged in source; tests written but not executed (DB unavailable).
- New response contains no patient PII, UUIDs, invoice or queue objects.
- v1 legacy response still exposes those fields — remaining risk, documented, not changed.

## Outstanding security work (NOT in Phase 1)
- Zero-grant `clinicflow_public` role and definer booking boundary NOT implemented.
- `begin_public_context` unused; anonymous session still uses clinic GUC.
- Trusted getters exist but RLS policies still use GUCs.
- Rate limiter remains production-only, in-process, partly keyed by client-controlled `X-API-Key`; CORS/429 ordering weakness unchanged. Do not treat `X-API-Key` as identity.

## Phase 1 result
No authentication, authorization, validation, tenant, RLS, role, grant or policy control was weakened. New route uses the same dependencies as v1. The public booking boundary is **not** claimed fully hardened.
