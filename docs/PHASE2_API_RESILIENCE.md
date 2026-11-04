# Phase 2: API Resilience - Implementation Summary

## Overview
Phase 2 implemented API resilience features to improve reliability, prevent abuse, and enable safe retry of operations. This includes idempotency, rate limiting, request correlation, and RLS context infrastructure.

## Completed Features

### 1. Idempotency Middleware ✅
**File:** `backend/app/core/idempotency.py`

**Purpose:** Enable safe retry of write operations (appointments, payments) without causing duplicates.

**Implementation:**
- `compute_request_hash()`: Hashes request method, path, and body
- `check_idempotency()`: Checks if idempotency key was used before
- `store_idempotency()`: Stores response for future retries
- `idempotent_operation()`: Decorator for endpoint-level idempotency

**Usage:**
```python
from app.core.idempotency import idempotent_operation

@router.post("/appointments")
@idempotent_operation(scope="appointment", ttl_seconds=3600)
async def create_appointment(request: Request, db: Session = Depends(get_db), ...):
    # Implementation
    ...
```

**Client Usage:**
```bash
curl -X POST https://api.example.com/api/v1/appointments \
  -H "Authorization: Bearer <token>" \
  -H "Idempotency-Key: <unique-key>" \
  -H "Content-Type: application/json" \
  -d '{"patient_id": "...", "doctor_id": "..."}'
```

**Database Table:** `idempotency_keys` (already exists in schema)
- `scope`: Operation type (e.g., "appointment", "payment")
- `key`: Client-provided idempotency key
- `request_hash`: Hash of request parameters
- `response_json`: Cached response
- `status_code`: HTTP status code
- `expires_at`: When the cache entry expires

**Behavior:**
- If key exists with same hash: Return cached response
- If key exists with different hash: Return 409 Conflict
- If key doesn't exist: Execute operation and cache response
- If no key provided: Execute normally (not idempotent)

**Tests:** `backend/tests/test_idempotency.py`
- Test duplicate prevention
- Test different keys allow different requests
- Test conflict with different parameters
- Test normal operation without key

### 2. Rate Limiting Middleware ✅
**File:** `backend/app/core/rate_limit.py`

**Purpose:** Prevent API abuse and ensure fair resource allocation.

**Implementation:**
- `RateLimiter`: In-memory token bucket algorithm
- `RateLimit`: Configuration class for rate limit rules
- `get_client_identifier()`: Extracts client ID (user → API key → IP)
- `rate_limit()`: Decorator for endpoint-level rate limiting
- `RateLimitMiddleware`: Global middleware for all requests

**Rate Limits:**
- `APPOINTMENT_RATE_LIMIT`: 10 requests/minute
- `PAYMENT_RATE_LIMIT`: 5 requests/minute
- `AUTH_RATE_LIMIT`: 5 requests/minute
- `GENERAL_RATE_LIMIT`: 100 requests/minute

**Usage (Decorator):**
```python
from app.core.rate_limit import rate_limit

@router.post("/appointments")
@rate_limit(max_requests=10, window_seconds=60)
async def create_appointment(...):
    # Implementation
    ...
```

**Usage (Middleware):**
```python
from app.core.rate_limit import RateLimitMiddleware, GENERAL_RATE_LIMIT

app.add_middleware(RateLimitMiddleware, default_limits=[GENERAL_RATE_LIMIT])
```

**Response Headers:**
- `X-RateLimit-Limit`: Maximum requests
- `X-RateLimit-Remaining`: Remaining requests
- `X-RateLimit-Window`: Time window in seconds
- `X-RateLimit-Reset`: When limit resets
- `Retry-After`: Seconds to wait (on 429)

**Behavior:**
- Health checks (`/api/v1/health`, `/api/v1/ready`) bypass rate limiting
- Rate limits are per-client (not global)
- Returns 429 Too Many Requests when limit exceeded
- Disabled in development (only enabled in production)

**Tests:** `backend/tests/test_rate_limit.py`
- Test rate limit enforcement
- Test rate limit headers
- Test health check bypass
- Test separate limits per client

**Production Considerations:**
- Current implementation uses in-memory storage
- For distributed systems, replace with Redis-based implementation
- Example Redis libraries: `redis`, `aioredis`, `fastapi-limiter`

### 3. Request Correlation IDs ✅
**File:** `backend/app/core/correlation.py`

**Purpose:** Enable distributed tracing across services and logs.

**Implementation:**
- `CorrelationMiddleware`: FastAPI middleware for correlation IDs
- `get_correlation_id()`: Helper to get correlation ID in endpoints

**Usage:**
```python
from app.core.correlation import get_correlation_id

@router.get("/appointments")
async def get_appointments(request: Request):
    correlation_id = get_correlation_id(request)
    logger.info(f"Processing request", correlation_id=correlation_id)
    ...
```

**Behavior:**
- Checks for `X-Correlation-ID` header
- Generates UUID if not present
- Stores in `request.state.correlation_id`
- Adds to response headers
- Included in structured logs

**Client Usage:**
```bash
curl -X GET https://api.example.com/api/v1/appointments \
  -H "Authorization: Bearer <token>" \
  -H "X-Correlation-ID: <tracking-id>"
```

**Response Headers:**
- `X-Correlation-ID`: The correlation ID for the request

**Integration:**
- Integrated with existing request context middleware in `main.py`
- Correlation ID included in request logs
- Can be used with distributed tracing systems (Jaeger, Zipkin, Datadog)

### 4. RLS Context Infrastructure ✅
**Files:**
- `backend/app/db/session.py` (updated)
- `backend/app/db/rls.py` (created)
- `backend/app/api/deps.py` (updated)
- `backend/app/core/rls_middleware.py` (created)

**Purpose:** Prepare infrastructure for Row-Level Security context setting.

**Implementation:**

**Database Session Functions:**
- `get_db_with_rls()`: Session generator that sets RLS session variables
- `set_rls_context()`: Context manager for setting RLS variables
- `set_rls_on_session()`: Session-level RLS context setting

**Updated Dependencies:**
- `get_current_user()`: Now stores user_id in request.state
- RLS context stored in request.state for use by database sessions

**Behavior:**
- When `get_db_with_rls()` is called, it sets:
  - `SET LOCAL app.current_user_id = '<user_id>'`
  - `SET LOCAL app.current_clinic_id = '<clinic_id>'`
- Variables are transaction-scoped (cleared on transaction end)
- Prevents connection pool leaks from context bleed

**Usage:**
```python
from app.db.session import get_db_with_rls

@router.post("/appointments")
async def create_appointment(
    db: Session = Depends(get_db_with_rls),
    user_id: str = Depends(get_current_user_id),
    clinic_id: str = Depends(get_current_clinic_id),
):
    # Database operations here are scoped to the clinic
    ...
```

**Integration Status:**
- Infrastructure is in place
- RLS is NOT enabled on tables (requires DB admin to run `scripts/enable_rls.sql`)
- Application dependencies still use `get_db()` (not `get_db_with_rls()`)
- To enable RLS, update endpoint dependencies to use `get_db_with_rls()`

**Security Note:**
- RLS context is set from authenticated server-side identity
- Never set from untrusted request headers
- Uses `SET LOCAL` for transaction-scoped isolation
- Connection pool reuse cannot leak context between requests

### 5. Main Application Updates ✅
**File:** `backend/app/main.py`

**Changes:**
- Added `CorrelationMiddleware` for request tracing
- Added `RateLimitMiddleware` (production only)
- Updated CORS headers to include `X-Correlation-ID`
- Updated request context to use correlation ID
- Included correlation ID in logs

**Middleware Order:**
1. CORSMiddleware
2. GZipMiddleware
3. CorrelationMiddleware (NEW)
4. RateLimitMiddleware (NEW, production only)
5. Request context middleware

## Architecture Changes

### Middleware Stack
```
Request → CORS → GZip → Correlation → Rate Limit → Request Context → Endpoint
```

### Database Session Flow
```
Without RLS:
Request → get_current_user() → get_db() → Database Operations

With RLS (when enabled):
Request → get_current_user() → get_db_with_rls() → SET LOCAL Variables → Database Operations
```

## Configuration

### Environment Variables
No new environment variables required. Rate limiting is controlled via:
- `ENVIRONMENT`: Set to "production" to enable rate limiting
- Rate limit thresholds are configured in code (can be moved to settings)

### Production Checklist
Before enabling in production:
- [ ] Test idempotency with real retry scenarios
- [ ] Configure appropriate rate limits for expected traffic
- [ ] Replace in-memory rate limiter with Redis if using multiple instances
- [ ] Enable RLS in database (run `scripts/enable_rls.sql`)
- [ ] Update endpoint dependencies to use `get_db_with_rls()`
- [ ] Test RLS with actual multi-tenant scenarios
- [ ] Monitor rate limit enforcement and adjust thresholds
- [ ] Set up distributed tracing with correlation IDs

## Testing

### Idempotency Tests
```bash
cd backend
.venv/Scripts/python -m pytest tests/test_idempotency.py -v
```

### Rate Limit Tests
```bash
cd backend
.venv/Scripts/python -m pytest tests/test_rate_limit.py -v
```

### Security Tests (RLS)
```bash
cd backend
.venv/Scripts/python -m pytest tests/test_security.py -v
```

Note: Security tests verify RLS logic but won't enforce it until RLS is enabled in the database.

## Known Limitations

### Idempotency
- Cached responses are stored in database (no distributed cache)
- TTL is fixed at 1 hour (configurable per endpoint)
- Only works for endpoints that use the decorator
- POST requests only (not GET/PUT/PATCH/DELETE by default)

### Rate Limiting
- In-memory storage (not distributed)
- Resets on application restart
- No burst allowance beyond token bucket
- IP-based fallback may be affected by proxies

### RLS Context
- Not currently enabled in production
- Requires database administrator to enable
- Requires updating all endpoint dependencies
- Performance impact not yet measured

## Next Steps

### Immediate
1. Test idempotency and rate limiting in staging
2. Measure performance impact of middleware
3. Configure appropriate rate limits for production

### For RLS Enablement
1. Update endpoint dependencies to use `get_db_with_rls()`
2. Test with RLS enabled in staging database
3. Verify fail-closed behavior
4. Monitor performance impact
5. Enable in production after validation

### Future Enhancements
1. Replace in-memory rate limiter with Redis
2. Add distributed tracing integration (Jaeger, Zipkin)
3. Add metrics for rate limit violations
4. Add metrics for idempotency cache hits
5. Add circuit breaker pattern for dependent services

## References

- Idempotency best practices: https://stripe.com/blog/idempotency
- Rate limiting algorithms: https://en.wikipedia.org/wiki/Token_bucket
- PostgreSQL RLS: https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- Distributed tracing: https://opentelemetry.io/
