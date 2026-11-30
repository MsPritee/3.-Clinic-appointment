# 05 — Public API Abuse Protection Assessment

Status: CONFIRMED from current source unless noted. Proposed controls only. No owner-approved numeric limits exist.

---

## 1. What exists today (CONFIRMED)

| Control | Implementation | Coverage |
|---|---|---|
| Rate limiter | In-memory token bucket, process-global (`core/rate_limit.py:24-84,84`); `window_seconds` unused (36-42); buckets never evicted | `GENERAL_RATE_LIMIT` 100/60 only (`rate_limit.py:249`), wired **only when `settings.is_production`** (`main.py:61-63`) |
| Client key | `request.state.user_id` (set later in deps, effectively dead for middleware), then **client-controlled `X-API-Key`**, then IP; no trusted-proxy/`X-Forwarded-For` handling (`rate_limit.py:96-117`; `Dockerfile:15`) | spoofable/defeatable |
| Per-route limits | `APPOINTMENT_RATE_LIMIT`, `PAYMENT_RATE_LIMIT`, `AUTH_RATE_LIMIT` defined (246-248) but **unused**; `@rate_limit` decorator never applied | none |
| Middleware order | Registration CORS→GZip→Correlation→RateLimit→request_context (`main.py:41-63`); Starlette effective order is reverse → 429 responses bypass CORS and correlation | cross-origin clients cannot read `Retry-After`; OPTIONS preflight counted |
| 429 shape | Raw `{"detail": "Rate limit exceeded"}` with `X-RateLimit-*`/`Retry-After` (`rate_limit.py:222-233`) — differs from app `{"error":{...}}` contract | inconsistent |
| CORS | `FRONTEND_ORIGINS` allowlist + credentials (`main.py:41-55`; `config.py:73,153-155`); `require_trusted_origin` only on `/auth/refresh` and `/auth/logout` (`auth.py:89-91,106`); **not on public routes** | CORS ≠ authentication; direct API abuse unaffected |
| HTTPS | HSTS header only in production (`main.py:89-92`); no app-level TLS enforcement; `cookie_secure` default false (`config.py:74`) | deploy-time concern |
| Idempotency | Strong DB-backed booking key (`booking.py:180-301,417-436`); key optional; different keys with same phone can duplicate patients (no unique `(clinic,phone)`, `models/catalog.py:25-31`, `patients.py:40-65,98-139`) | partially protective |
| Client-side controls | Sunrise: double-submit guard, per-slot key regeneration, same key on retry (`ClinicBookingFlow.tsx:74-78,144-150,164-195`); **no throttling/debounce/CAPTCHA**; buttons disabled while submitting | advisory only |
| Logging | Request log omits query/body/IP/PII (`main.py:93-102`); redaction filter (`logging.py:12-58`, `redaction.py:33-226`); **no rate-limit event/metric/alert** | limited observability |
| Tracking | No tracking endpoints or OTP attempt counters exist (`Sunrise/PATIENT_TRACKING_SECURITY_REPORT.md:5-28`) | none |

`VITE_STANDALONE_RETURN_ORIGINS` is in the **ClinicFlow frontend** (`frontend/.env.example:4-7`, `lib/standalone.ts:20-45`), not in Sunrise. It is an open-redirect guard for `returnTo`, not an API control. Sunrise validates its API base URL (`publicApi.ts:95-114`).

## 2. Distributed behaviour (CONFIRMED / INFERRED)

- `limiter` is process-local; N replicas ⇒ ~N× allowance; restart resets buckets. No Redis/SlowAPI dependency in `pyproject.toml`. No shared store or ingress limiter configured (`docker-compose.yml:18-31`).
- Correctness of duplicate prevention does **not** depend on the limiter: unique idempotency key + advisory xact lock + `EXCLUDE` constraint (`booking.py:258-301,368-377`) work across replicas.
- Sticky sessions are not configured; DB session pooling for RLS is unrelated to limiter affinity.

## 3. Layered policy proposal (PROPOSED — no arbitrary numbers approved)

**Owner decision (OD-12) required for all thresholds.** The values below are design placeholders only, clearly marked "proposed, tune with evidence"; the security decision packages record OD-7 open on numeric limits and shared store (`CLINICFLOW_PHASE0_9R_A...md:97,456`; `0_9O.md:32,118`).

| Layer | Control | Basis |
|---|---|---|
| Network / ingress | TLS termination; trusted-proxy configuration with normalized client IP; ingress/WAF global + per-IP limits; do not rely on CORS | current app has no proxy config; `X-Forwarded-For` ignored |
| App identity/order | Ignore `X-API-Key`; derive identity from trusted proxy IP or verified user id **before** rate limiting; register middleware in reverse so CORS/correlation wrap 429; explicit `RATE_LIMIT_ENABLED` + configurable thresholds instead of `is_production`; standard `{"error":...}` 429 body | middleware order and spoofable key are confirmed |
| Per-route | Wire the existing dead constants into real route limits; per-clinic and per-phone-hash buckets for booking (clinic known only after resolution → route-level dependency/decorator, not global middleware); per-IP + per-reference for profile/availability | `rate_limit.py:246-249`; `tenancy.py:90-109` |
| Tracking (future) | DB-backed verification-session counters: per reference, per phone hash, per IP; attempt counter + TTL + single-use; generic errors; no code in URLs/logs | `PATIENT_TRACKING_SECURITY_REPORT.md:47-71,98-104` |
| DB constraints | Unique `(clinic_id, phone)`/`(clinic_id,email)` for patients; advisory lock in `find_or_create_patient`; keep slot `EXCLUDE` + idempotency unique keys | GAP-13; `0_9B.md:444` |
| Idempotency | Make public write key mandatory or server-generated; route all public writes through the definer boundary; do not revive legacy `core/idempotency.py` | current key optional |
| Frontend | Keep double-submit guard and key-on-slot semantics; add CAPTCHA/proof-of-work only if owner approves (raises cost, does not bound volume); surface 429 with friendly message after CORS fix | `ClinicBookingFlow.tsx`; `0_9E.md:260` |
| Observability | Add hashed bucket-key + route + status log and a 429 counter/alert; keep request logs free of IP/body/PII | `0_9B.md:471` |

## 4. Decisions required (no defaults assumed)

1. Numeric thresholds, windows, lockout durations, and whether preflight OPTIONS counts.
2. Single-instance in-process limiter vs shared store/ingress limiter before multi-replica deployment.
3. CAPTCHA/proof-of-work scope (owner approval).
4. Key derivation: hashed normalized IP / phone hash; never raw phone/email in logs.
5. Whether all public writes require a caller idempotency key.
6. Definition of "public credential" for readiness (OD-13) — related but separate.

## 5. Acceptance criteria (PROPOSED)

- Spoofing `X-API-Key` per request cannot bypass a bucket.
- Cross-origin 429 responses include CORS headers and a readable `Retry-After`.
- Per-clinic and per-reference limits verifiable with synthetic traffic.
- Tracking verification attempt limits enforced in DB, not only in-process.
- 429 events observable in logs/metrics; no PII in rate-limit logs.
- Multi-replica behaviour documented and tested (or ingress limiter in place).
- Existing booking idempotency and slot-exclusion suites remain green.

No implementation performed.
