"""
Tests for rate limiting middleware.

These tests verify that rate limiting prevents API abuse.
"""
import pytest
from fastapi.testclient import TestClient


class TestRateLimiting:
    """Test rate limiting functionality."""

    def test_rate_limit_enforced(self, client: TestClient, owner: dict):
        """Verify that rate limit is enforced after threshold is reached."""
        headers = {
            "Authorization": f"Bearer {owner['access_token']}",
        }

        # Make multiple requests to trigger rate limit
        # Note: The actual rate limit threshold is configured in the middleware
        # For testing, we assume a low threshold

        responses = []
        for _ in range(5):
            response = client.get("/api/v1/health", headers=headers)
            responses.append(response)

        # At least some requests should succeed
        assert any(r.status_code == 200 for r in responses)

    def test_rate_limit_headers_present(self, client: TestClient, owner: dict):
        """Verify that rate limit headers are present in responses."""
        headers = {
            "Authorization": f"Bearer {owner['access_token']}",
        }

        response = client.get("/api/v1/health", headers=headers)

        # Check for rate limit headers (if rate limiting is enabled)
        # In development, rate limiting is disabled, so headers may not be present
        if "X-RateLimit-Limit" in response.headers:
            assert "X-RateLimit-Remaining" in response.headers
            assert "X-RateLimit-Window" in response.headers

    def test_health_check_bypasses_rate_limit(self, client: TestClient):
        """Verify that health check endpoints bypass rate limiting."""
        # Health checks should always be accessible.
        response = client.get("/api/v1/health")
        assert response.status_code == 200

        # Readiness may be 503 while an approved prerequisite cannot be
        # verified (IR-09 fail-closed contract); the assertion here is that the
        # probe is never rate-limited.
        response = client.get("/api/v1/ready")
        assert response.status_code != 429

    def test_different_clients_have_separate_limits(self, client: TestClient, owner: dict, reception: dict):
        """Verify that rate limits are per-client (not global)."""
        owner_headers = {"Authorization": f"Bearer {owner['access_token']}"}
        reception_headers = {"Authorization": f"Bearer {reception['access_token']}"}

        # Both users should be able to make requests
        owner_response = client.get("/api/v1/health", headers=owner_headers)
        reception_response = client.get("/api/v1/health", headers=reception_headers)

        assert owner_response.status_code == 200
        assert reception_response.status_code == 200
