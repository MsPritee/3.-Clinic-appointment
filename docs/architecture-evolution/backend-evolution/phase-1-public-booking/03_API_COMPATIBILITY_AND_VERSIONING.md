# 03 — API Compatibility and Versioning

## Caller inventory performed
Searched all available `.py`, `.ts`, `.tsx` and `.md` files (excluding venv/node_modules/.local) for `/public/clinics/.../book`, `submitPublicBooking` and `AppointmentOut`.
Callers found:
1. `backend/tests/test_api.py`, `test_booking_idempotency.py`, `test_public_booking_workflow.py`, `test_req10_multiclinic_isolation.py`, `test_req9_clinic_context_resolution.py` — v1.
2. `frontend/src/pages/public/ClinicBooking.tsx` — ClinicFlow's own generic public page uses v1 and was **not changed**.
3. Sunrise standalone `src/services/clinicflow/publicApi.ts` — migrated to v2.
No other integrations found.

## Existing versioning convention
Only `/api/v1` exists (`backend/app/api/router.py:18`); API version is the path prefix. No content negotiation or header versioning convention exists.

## Chosen strategy
Additive path version `/api/v2` for the changed response; v1 route keeps `response_model=AppointmentOut` and identical behaviour. Both call the same orchestration and `create_booking`. A new `api_v2_router` is included in `backend/app/main.py`.

## Deprecation / risk note
The legacy v1 booking response continues to expose patient PII, invoice and queue objects. It is retained for compatibility; its exposure risk is documented in `05_SECURITY_AND_TENANT_ISOLATION_REVIEW.md`. Deprecation requires owner decision (do not remove in Phase 1).

No undisclosed duplicate contracts: both routes are documented here and in OpenAPI via their response models.
