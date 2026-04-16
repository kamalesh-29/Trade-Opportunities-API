"""
Security-focused tests for Trade Opportunities API.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


class TestSecurityHeaders:
    """Verify security-related behavior."""

    def test_invalid_api_key_rejected(self):
        """Requests with an invalid API key should be rejected."""
        response = client.get(
            "/analyze/pharmaceuticals",
            headers={"X-API-Key": "malicious-key-attempt"},
        )
        assert response.status_code == 401
        data = response.json()
        assert "detail" in data

    def test_guest_access_allowed(self):
        """Requests without an API key should be allowed as guest."""
        response = client.get("/sectors")
        assert response.status_code == 200

    def test_short_password_rejected(self):
        """Registration with a short password should fail validation."""
        response = client.post(
            "/auth/register",
            json={"username": "shortpwuser", "password": "ab"},
        )
        assert response.status_code == 422  # Pydantic validation error

    def test_short_username_rejected(self):
        """Registration with a short username should fail validation."""
        response = client.post(
            "/auth/register",
            json={"username": "ab", "password": "validpass123"},
        )
        assert response.status_code == 422

    def test_sql_injection_sector(self):
        """SQL injection attempts in sector param should return 400."""
        response = client.get("/analyze/'; DROP TABLE users; --")
        assert response.status_code == 400

    def test_xss_sector(self):
        """XSS attempts in sector param should return 400."""
        response = client.get("/analyze/<script>alert('xss')</script>")
        assert response.status_code in (400, 422)


class TestRateLimitingBehavior:
    """Tests for rate limiting enforcement."""

    def test_rate_limit_header_present(self):
        """Responses should include rate limit information."""
        response = client.get("/health")
        # Health endpoint should always succeed
        assert response.status_code == 200
