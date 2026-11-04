"""
Rate limiting middleware to prevent API abuse.

This middleware implements rate limiting using a token bucket algorithm.
For production, consider using Redis for distributed rate limiting.

Usage:
    @rate_limit(max_requests=100, window_seconds=60)
    async def endpoint(...):
        ...

Or use middleware:
    app.add_middleware(RateLimitMiddleware, default_limits=[RateLimit(100, 60)])
"""
import time
from collections import defaultdict
from collections.abc import Callable

from fastapi import HTTPException, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp


class RateLimiter:
    """
    In-memory rate limiter using token bucket algorithm.

    For production use, replace with Redis-based implementation.
    """

    def __init__(self):
        # Store: {key: {"tokens": int, "last_update": float}}
        self.buckets = defaultdict(dict)
        self.locks = defaultdict(lambda: None)

    def allow_request(
        self,
        key: str,
        max_tokens: int,
        refill_rate: float,
        window_seconds: int,
    ) -> bool:
        """
        Check if a request should be allowed based on rate limit.

        Args:
            key: Unique identifier for the client (e.g., IP address, user ID)
            max_tokens: Maximum number of tokens (burst capacity)
            refill_rate: Tokens to add per second
            window_seconds: Time window for the rate limit

        Returns:
            True if request is allowed, False otherwise
        """
        now = time.time()
        bucket = self.buckets[key]

        if not bucket:
            # First request for this key
            bucket["tokens"] = max_tokens - 1
            bucket["last_update"] = now
            return True

        # Calculate time elapsed and refill tokens
        elapsed = now - bucket["last_update"]
        tokens_to_add = elapsed * refill_rate
        bucket["tokens"] = min(max_tokens, bucket["tokens"] + tokens_to_add)
        bucket["last_update"] = now

        # Check if we have enough tokens
        if bucket["tokens"] >= 1:
            bucket["tokens"] -= 1
            return True

        return False

    def reset(self, key: str) -> None:
        """Reset the rate limit for a specific key."""
        if key in self.buckets:
            del self.buckets[key]


# Global rate limiter instance
limiter = RateLimiter()


class RateLimit:
    """Configuration for a rate limit rule."""

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.refill_rate = max_requests / window_seconds


def get_client_identifier(request: Request) -> str:
    """
    Get a unique identifier for the client.

    Priority:
    1. User ID from JWT (if authenticated)
    2. API key (if present)
    3. IP address
    """
    # Try to get user ID from request state (set by auth middleware)
    if hasattr(request.state, "user_id"):
        return f"user:{request.state.user_id}"

    # Try API key
    api_key = request.headers.get("X-API-Key")
    if api_key:
        return f"api_key:{api_key}"

    # Fall back to IP address
    # Note: In production with reverse proxy, use X-Forwarded-For
    client_host = request.client.host if request.client else "unknown"
    return f"ip:{client_host}"


def rate_limit(
    max_requests: int,
    window_seconds: int,
    key_func: Callable[[Request], str] | None = None,
):
    """
    Decorator to apply rate limiting to an endpoint.

    Args:
        max_requests: Maximum number of requests allowed
        window_seconds: Time window in seconds
        key_func: Optional function to extract rate limit key from request

    Example:
        @router.post("/appointments")
        @rate_limit(max_requests=10, window_seconds=60)
        async def create_appointment(...):
            ...
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            # Extract request from kwargs
            request = kwargs.get("request")
            if not request:
                # If no request, just execute the function
                return func(*args, **kwargs)

            # Get client identifier
            if key_func:
                key = key_func(request)
            else:
                key = get_client_identifier(request)

            # Check rate limit
            allowed = limiter.allow_request(
                key=key,
                max_tokens=max_requests,
                refill_rate=max_requests / window_seconds,
                window_seconds=window_seconds,
            )

            if not allowed:
                raise HTTPException(
                    status_code=429,
                    detail=(
                        f"Rate limit exceeded: {max_requests} requests per "
                        f"{window_seconds} seconds"
                    ),
                    headers={
                        "X-RateLimit-Limit": str(max_requests),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(int(time.time()) + window_seconds),
                    },
                )

            return func(*args, **kwargs)

        return wrapper
    return decorator


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    FastAPI middleware for automatic rate limiting.

    This middleware applies rate limits to all requests based on
    configured rules.

    To use, add to FastAPI app:
        app.add_middleware(
            RateLimitMiddleware,
            default_limits=[RateLimit(100, 60)]  # 100 requests per minute
        )

    Starlette instantiates middleware as ``middleware(app, **kwargs)`` and then
    calls ``dispatch(request, call_next)`` for each HTTP request. The previous
    ``__init__(default_limits)``/``async __call__(request, call_next)`` pair did
    not match either contract, so enabling the middleware in production would
    have failed at application construction or dropped the wrapped app.
    """

    def __init__(self, app: ASGIApp, default_limits: list[RateLimit] | None = None):
        super().__init__(app)
        self.default_limits = default_limits or [RateLimit(100, 60)]

    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks
        if request.url.path in ["/api/v1/health", "/api/v1/ready"]:
            return await call_next(request)

        # Get client identifier
        key = get_client_identifier(request)

        # Check each rate limit rule
        for limit in self.default_limits:
            allowed = limiter.allow_request(
                key=key,
                max_tokens=limit.max_requests,
                refill_rate=limit.refill_rate,
                window_seconds=limit.window_seconds,
            )

            if not allowed:
                return Response(
                    content='{"detail": "Rate limit exceeded"}',
                    status_code=429,
                    media_type="application/json",
                    headers={
                        "X-RateLimit-Limit": str(limit.max_requests),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(int(time.time()) + limit.window_seconds),
                        "Retry-After": str(limit.window_seconds),
                    },
                )

        # Process the request
        response = await call_next(request)

        # Add rate limit headers to response
        response.headers["X-RateLimit-Limit"] = str(self.default_limits[0].max_requests)
        response.headers["X-RateLimit-Window"] = str(self.default_limits[0].window_seconds)

        return response


# Specific rate limits for different endpoint types
APPOINTMENT_RATE_LIMIT = RateLimit(max_requests=10, window_seconds=60)  # 10 appointments/min
PAYMENT_RATE_LIMIT = RateLimit(max_requests=5, window_seconds=60)  # 5 payments/min
AUTH_RATE_LIMIT = RateLimit(max_requests=5, window_seconds=60)  # 5 auth attempts/min
GENERAL_RATE_LIMIT = RateLimit(max_requests=100, window_seconds=60)  # 100 requests/min
