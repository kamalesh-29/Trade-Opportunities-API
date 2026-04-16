"""
Tests for the analysis endpoints of Trade Opportunities API.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


# ═════════════════════════════════════════════════════════════════════════════
# Health & Info
# ═════════════════════════════════════════════════════════════════════════════


class TestHealthAndInfo:
    """Tests for system health and informational endpoints."""

    def test_root_endpoint(self):
        """Root endpoint should return API info with endpoint listing."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert "version" in data
        assert "endpoints" in data
        assert "/analyze/{sector}" in data["endpoints"].values() or \
               data["endpoints"].get("analyze") == "/analyze/{sector}"

    def test_health_check(self):
        """Health endpoint should return 200 with status 'healthy'."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "uptime_seconds" in data

    def test_list_sectors(self):
        """Sectors endpoint should return all supported sectors."""
        response = client.get("/sectors")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "sectors" in data
        assert data["total"] > 0
        assert "pharmaceuticals" in data["sectors"] or \
               "Pharmaceuticals" in data["sectors"].values()


# ═════════════════════════════════════════════════════════════════════════════
# Authentication
# ═════════════════════════════════════════════════════════════════════════════


class TestAuthentication:
    """Tests for the authentication system."""

    def test_register_new_user(self):
        """Registering a new user should return 201 with an API key."""
        response = client.post(
            "/auth/register",
            json={"username": "testuser_register", "password": "testpass123"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "success"
        assert data["api_key"] is not None
        assert len(data["api_key"]) > 10

    def test_register_duplicate_user(self):
        """Registering a duplicate username should return 409."""
        client.post(
            "/auth/register",
            json={"username": "duplicate_user", "password": "pass123"},
        )
        response = client.post(
            "/auth/register",
            json={"username": "duplicate_user", "password": "pass456"},
        )
        assert response.status_code == 409

    def test_login_valid_credentials(self):
        """Login with valid credentials should return the API key."""
        client.post(
            "/auth/register",
            json={"username": "login_test_user", "password": "loginpass"},
        )
        response = client.post(
            "/auth/login",
            json={"username": "login_test_user", "password": "loginpass"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["api_key"] is not None

    def test_login_invalid_credentials(self):
        """Login with wrong password should return 401."""
        client.post(
            "/auth/register",
            json={"username": "bad_login_user", "password": "correct"},
        )
        response = client.post(
            "/auth/login",
            json={"username": "bad_login_user", "password": "wrong"},
        )
        assert response.status_code == 401


# ═════════════════════════════════════════════════════════════════════════════
# Sector Validation
# ═════════════════════════════════════════════════════════════════════════════


class TestSectorValidation:
    """Tests for input validation on the analysis endpoint."""

    def test_invalid_sector_returns_400(self):
        """An invalid sector name should return HTTP 400."""
        response = client.get("/analyze/invalid_sector_xyz")
        assert response.status_code == 400
        data = response.json()
        assert "detail" in data

    def test_invalid_api_key_returns_401(self):
        """An invalid API key should return HTTP 401."""
        response = client.get(
            "/analyze/pharmaceuticals",
            headers={"X-API-Key": "totally-invalid-key"},
        )
        assert response.status_code == 401


# ═════════════════════════════════════════════════════════════════════════════
# Analysis Endpoint (Integration — may require network)
# ═════════════════════════════════════════════════════════════════════════════


class TestAnalysisEndpoint:
    """
    Integration tests for the /analyze/{sector} endpoint.

    These tests hit real external services (DuckDuckGo, Gemini)
    and are marked with 'integration' so they can be skipped in CI
    if network is unavailable.
    """

    @pytest.mark.integration
    def test_analyze_valid_sector_guest(self):
        """Guest user should be able to analyze a valid sector."""
        response = client.get("/analyze/technology")
        # Should succeed or return 503 if external services are down
        assert response.status_code in (200, 503)
        if response.status_code == 200:
            data = response.json()
            assert data["status"] == "success"
            assert data["sector"] == "technology"
            assert len(data["report_markdown"]) > 100
            assert "metadata" in data

    @pytest.mark.integration
    def test_analyze_with_api_key(self):
        """Authenticated user should get a successful analysis."""
        # Register and get key
        reg = client.post(
            "/auth/register",
            json={"username": "analysis_tester", "password": "test123"},
        )
        api_key = reg.json().get("api_key", "")

        response = client.get(
            "/analyze/agriculture",
            headers={"X-API-Key": api_key},
        )
        assert response.status_code in (200, 503)
        if response.status_code == 200:
            data = response.json()
            assert data["sector"] == "agriculture"
            assert "report_markdown" in data
