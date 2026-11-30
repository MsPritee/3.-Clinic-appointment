# 03 — Secure Patient Appointment Tracking — Backend Design (PROPOSED)

**Status:** all current-state statements CONFIRMED from source; all API/DB designs PROPOSED — nothing implemented.
**Repos:** ClinicFlow `CA v1`; Sunrise standalone `Standalone clinic\Clinic 1`.

---

## 1. Current capabilities verified (CONFIRMED)

- **No OTP/verification-code flow exists.** `AuthTokenPurpose` only `password_reset`, `email_verification` (`backend/app/models/enums.py:135-137`); no `otp`/`track` code in `backend/app`. Sunrise report states this too (`PATIENT_TRACKING_SECURITY_REPORT.md:7,11-17`).
- **No tracking API or frontend page.** Public routes are only the four in `public.py:97-198`; `Sunrise/src/App.tsx:15-25` has no tracking route; confirmation copy explicitly says secure tracking unavailable (`ClinicBookingFlow.tsx:447-449`).
- **Reusable token primitives DO exist:** `create_auth_token(user_id, purpose)` (`services/auth.py:392-411`) issues CSPRNG raw token (`security.py:122-123`), TTL 30 min, stores only `hash_token()` (`security.py:126-127`), DB write via definer `app.auth_issue_token` with purpose whitelist (`f0a7c3b91e47...py:51-97`). Single-use consumption via `app.auth_consume_reset_token`/`app.auth_consume_verify_token` (same migration 207–370), with **uniform generic errors** for reused/expired/invalid (`services/auth.py:427-480`). `auth_token_dedupe_key()` (`security.py:135-156`) keeps raw tokens out of outbox dedupe keys.
- **No SMS/OTP provider.** Delivery adapter is email-only (`tasks/email.py:14-41`); `notification_outbox.recipient_email` is NOT NULL (`models/platform.py:92`). `SimulatedDeliveryAdapter` (`notifications.py:397-416`) is explicitly a no-op labelled "no SMS/WhatsApp"; `record_simulated_delivery()` 419–460 writes a dev outbox row. **No paid service is approved.**
- **Public-booking patients have no portal identity.** `find_or_create_patient` called with no `user` (`public.py:180-186`) → `user_id=NULL`, no membership (`patients.py:68-95,117-120`); portal reuse therefore cannot verify these patients. Patient model has `user_id` nullable + partial unique `(clinic_id,user_id)` (`models/catalog.py:27-39,44-46`).
- **References are sequential/guessable:** `APT-000167` via clinic-scoped atomic counter (`counters.py:16-35`); unique `(clinic_id, reference)` (`models/appointment.py:33`). **Reference alone must never grant access.**
- **Public anonymous context:** `get_anonymous_request_db` (`deps.py:244-251`) has no user identity; `get_public_clinic` sets clinic context only after definer active-clinic lookup (`tenancy.py:90-128`). No anonymous appointment read endpoint exists; reference search is staff-only (`booking.py:806-814`).
- **Rate limiting is a library, not enforced per-route:** `AUTH_RATE_LIMIT` defined (`rate_limit.py:248`) but unused; only production `GENERAL_RATE_LIMIT` wired (`main.py:62-63`). Tracking must not assume auth throttling exists.

## 2. Chosen direction (PROPOSED)

- **Verification method:** OTP to the phone number on the appointment, because portal reuse is impossible for `user_id=NULL` patients. Since no SMS provider exists, ship a clearly labelled **simulated/dev delivery adapter** behind a `TrackingDeliveryAdapter` interface; real provider only after owner approval and budget. Never claim SMS/WhatsApp delivery.
- **Tenant resolution:** derive `clinic_id` from the appointment row matched by `(reference, phone)`; never trust a client clinic id/slug for the tracking calls. Set `app.current_clinic_id` only after that server-side match.
- **Token model:** opaque, purpose-bound, appointment-scoped, short-lived, hashed at rest; derive both clinic and appointment from the token row; never reuse the user-session JWT machinery (`get_token_identity` requires v2 token + `cf_ctx`).

## 3. Proposed API contracts (PROPOSED)

### 3.1 Start verification
- `POST /api/v1/public/appointments/verification/start` (anonymous DB dependency)
- Request: `{ reference: str(pattern ^APT-\d{6}$, <=32), phone: str(6..32) }`
- Response (always identical shape, HTTP 202): `{ verification_id: uuid, expires_in_seconds: 300, masked_phone: str }`; unmatched reference/phone returns a syntactically valid but unconsumable id with equivalent work/timing. No 404/403 oracle.
- Checks: one active appointment match within resolved clinic; apply INR phone rule after tenant resolution; rate-limit per IP + phone + reference; cooldown per reference.
- Errors: 422 only for malformed shape; 429 `Retry-After` on abuse; generic message otherwise.
- Lifetime/replay: 5 min; new start invalidates prior record for same `(reference, phone)`.
- Audit: `tracking.verification_started` with reference, masked phone, clinic_id — no code/raw phone/verification id in logs.

### 3.2 Confirm verification
- `POST /api/v1/public/appointments/verification/confirm`
- Request: `{ verification_id: uuid, code: str(6 digits) }`
- Response: `200 { tracking_token: str, token_type: "bearer", expires_in_seconds: 900 }`
- Checks: compare constant-time against stored `hash_token(code)`; enforce attempts (5), expiry, consumed/locked; single-use; bind to one `(clinic_id, appointment_id)`.
- Errors: one generic code/message for wrong code / expired / consumed / locked / unknown id (mirror `reset_password`'s uniform `ValidationError`, `services/auth.py:446-454`); 429 with `Retry-After` after lockout.
- Replay: mark verification consumed atomically **before** issuing token; token issuance via definer storing only `hash_token(raw)`.
- Audit: `tracking.verification_confirmed` / `tracking.code_failed` (counts only, never the code).

### 3.3 Retrieve tracking information
- `GET /api/v1/public/appointments/track` with `Authorization: Bearer <tracking_token>`
- Request: none; appointment identity comes from token row.
- Response: narrow `TrackingOut` (§4).
- Checks: hash lookup of token, `purpose='appointment_tracking'`, `expires_at > now`, `used_at IS NULL`, derive clinic/appointment from row, set clinic context from row, RLS enforces tenant scope; **do not** call `get_token_identity`/`get_request_db` (user-session semantics).
- Errors: 401 generic for missing/expired/reused/unknown token; 404 generic if appointment inactive.
- Lifetime: 15 min, no refresh; rate-limit per token and IP.
- Audit: `tracking.info_viewed` (request id, clinic, appointment id — no token/phone).

### 3.4 Revoke / expire
- `POST /api/v1/public/appointments/tracking/revoke` (Bearer) → `200 {revoked:true}` idempotent, generic for unknown tokens; worker sweep marks expired rows; audit `tracking.token_revoked`.

## 4. Minimal tracking response projection (PROPOSED)

Include only:
`reference`, `clinic_name`, `doctor_name` (display_name only), `service_name`, `start_at` + `timezone`, `appointment_status` (`confirmed` etc.), `queue_status` (enum label), `payment_status` as a **separate small enum** (e.g. `unpaid|paid|refunded`, derived from invoice status — not `InvoiceMini`), `instructions` (static clinic guidance).

**Owner decision:** include `queue_number` only when queue status is `called|in_progress` (capacity hint risk).

**Exclude:** all internal UUIDs (`id`, `clinic_id`, patient/doctor/service/branch/invoice/queue ids); patient PII (full name, phone, email, DOB, patient_number, address); invoice financial detail (`invoice_number`, `total_minor`, `fee_minor`, `paid_minor`, `balance_minor`); `source`, `rescheduled_count`, `cancelled_reason`, `created_at`, status history, other appointments, membership/user data. **Never reuse `AppointmentOut`** (`schemas/appointment.py:45-64`, `serializers.py:41-107`).

Keep three statuses distinct and separately labelled: appointment status, queue status, payment status.

## 5. Security requirements → concrete controls (PROPOSED)

| Threat | Control grounded in existing patterns |
|---|---|
| Reference enumeration | Reference + phone required; identical generic 202 + dummy hash on no-match (mirrors `DUMMY_PASSWORD_HASH`, `security.py:14-16`); per-IP/phone/reference limits; references are sequential so never accept bare reference |
| Cross-clinic / cross-patient | clinic/appointment derived from server-resolved row/token; fail-closed RLS `appointment_isolation` (`ec102d445fbc...:332-345`); definer lookups with pinned `search_path` (pattern `d9c2e4b17f60...:259-286`) |
| OTP brute force/replay | store only `hash_token(code)`; constant-time compare; 5 attempts; lockout/backoff; single-use `used_at` (pattern `auth_consume_*`, F25 migration 207–370) |
| Token reuse across appointments/expiry | token row carries purpose, clinic, appointment, unique token hash, `expires_at`, `used_at/revoked_at`; validate all on each use; purpose in dedupe key (`security.py:135-156`) |
| Excessive requests | wire per-phone/reference/token rate keys into `core/rate_limit.py` (currently only prod general bucket); shared store required before multi-instance deployment |
| Sensitive logs | never log raw phone/code/verification id/token; masked phone + request id only; follow `ConsoleEmailSender` (no body), outbox redaction (`notifications.py:229-237,660-666`), `hide_parameters=True` |
| Token generation/storage | CSPRNG `secrets.token_urlsafe` (`security.py:122-123`), persist `hash_token()` only, unique index (pattern `uq_auth_tokens_token_hash`) |
| Audit | `write_audit()` (`services/audit.py:10-30`) for started/confirmed/failed/viewed/revoked; `AuditLog.meta` masked data only; RLS `audit_isolation` |

## 6. Likely DB objects / migrations (PROPOSED)

- **Avoid widening `AuthTokenPurpose` enum** (`enums.py:135-137` backed by native enum in `a39c3680c0c7...:170-181`); prefer a separate tracking purpose domain/table.
- Tables: `tracking_verifications` (id, clinic_id, appointment_id, reference, `phone_hash`, `code_hash`, masked_phone, expires_at, attempts, status), `tracking_tokens` (id, clinic_id, appointment_id, verification_id FK, purpose, unique `token_hash`, expires_at, used_at/revoked_at); optional append-only attempt log.
- Delivery: reuse `notification_outbox` with a clearly labelled kind; note `recipient_email NOT NULL` (`models/platform.py:92`) — phone recipients need either a schema change or a simulated row with masked recipient.
- Definers (owner `clinicflow_definer`, pinned `search_path`, `REVOKE ALL FROM PUBLIC`, narrow GRANT): `app.tracking_start_verification`, `app.tracking_confirm_code`, `app.tracking_token_resolve`, `app.tracking_revoke` (patterns F25 migration 51–97, 207–370; `f0a7c3b91e4b` search_path remediation).
- RLS: `tracking_verification_isolation`, `tracking_token_isolation` clinic-only fail-closed (pattern `ec102d445fbc...`); revoke runtime direct DML on token/code tables analogous to `auth_tokens` (`d9c2e4b17f60...:640,769`; `f0a7c3b91e48...`).
- App wiring: new schemas/service/router in `backend/app`, router included in `api/router.py:18-30`; `write_audit` calls. **No changes to existing appointment/patient records.**

## 7. Tests required (currently absent)

Enumeration parity (matched vs unmatched response shape/timing), brute-force lockout, OTP replay, token replay/expiry/revocation, cross-clinic and cross-patient denial, rate-limit behaviour, log redaction, simulated-adapter labelling, and minimal-projection field assertions.

## 8. Sunrise frontend prerequisites (PROPOSED)

A tracking page must be built only after the backend exists; current code deliberately has none (`Sunrise/src/App.tsx:15-25`, `ClinicBookingFlow.tsx:447-449`). The DTO must match `TrackingOut` exactly; never store tracking tokens in localStorage; use Bearer in memory only.

No implementation performed.
