"""Rate-limit middleware wiring tests.

The middleware is only added in production, so the main test application never
instantiates it. This module builds a small sub-application to prove that the
middleware matches the Starlette contract and that liveness/readiness probes
stay exempt from the intended limit.
"""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.rate_limit import RateLimit, RateLimitMiddleware, limiter

CLIENT_KEY = "ip:testclient"


def _build_app(limit: int = 2) -> FastAPI:
    probe_app = FastAPI()
    probe_app.add_middleware(RateLimitMiddleware, default_limits=[RateLimit(limit, 60)])

    @probe_app.get("/api/v1/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @probe_app.get("/api/v1/ready")
    def ready() -> dict[str, str]:
        return {"status": "ready"}

    @probe_app.get("/limited")
    def limited() -> dict[str, bool]:
        return {"ok": True}

    return probe_app


def test_middleware_instantiates_and_bypasses_health_and_readiness() -> None:
    limiter.reset(CLIENT_KEY)
    try:
        with TestClient(_build_app()) as client:
            for _ in range(5):
                assert client.get("/api/v1/health").status_code == 200
                assert client.get("/api/v1/ready").status_code == 200

            first = client.get("/limited")
            assert first.status_code == 200, first.text
            assert first.headers["X-RateLimit-Limit"] == "2"
            assert first.headers["X-RateLimit-Window"] == "60"

            second = client.get("/limited")
            assert second.status_code == 200, second.text

            third = client.get("/limited")
            assert third.status_code == 429, third.text
            assert third.headers["X-RateLimit-Limit"] == "2"
            assert "Retry-After" in third.headers
    finally:
        limiter.reset(CLIENT_KEY)
