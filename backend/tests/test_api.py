"""
Test suite for FastAPI API endpoints.
Covers success flow, error flow, input validation, and schema enforcement.
"""
import pytest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestResolveEndpoint:
    """Tests for POST /api/v1/resolve."""

    VALID_PAYLOAD = {
        "issue_url": "https://github.com/test-owner/test-repo/issues/123",
        "issue_title": "Bug: calculate_average crashes with empty list",
        "issue_body": "Integer division by zero causes crash.",
        "github_token": "FAKE_TOKEN_XYZ"
    }

    MOCK_SUCCESS_RESPONSE = {
        "pr_url": "https://github.com/test-owner/test-repo/pull/1",
        "is_resolved": True,
        "tests_passed": True,
        "iteration_count": 1,
        "test_results": "--- UNIT TEST EXECUTION SUCCESS ---\nRan 2 tests in 0.000s\nOK\n"
    }

    def test_success_flow(self):
        with patch("app.agents.graph.execute_openweaver_pipeline", new_callable=AsyncMock) as mock_pipeline:
            mock_pipeline.return_value = self.MOCK_SUCCESS_RESPONSE

            response = client.post("/api/v1/resolve", json=self.VALID_PAYLOAD)

            assert response.status_code == 200
            json_data = response.json()
            assert json_data["is_resolved"] is True
            assert json_data["tests_passed"] is True
            assert json_data["pr_url"] == "https://github.com/test-owner/test-repo/pull/1"
            assert "test_results" in json_data

    def test_pipeline_error_returns_500(self):
        with patch("app.agents.graph.execute_openweaver_pipeline", new_callable=AsyncMock) as mock_pipeline:
            mock_pipeline.side_effect = RuntimeError("Google API Quota Exceeded")

            response = client.post("/api/v1/resolve", json=self.VALID_PAYLOAD)

            assert response.status_code == 500
            json_data = response.json()
            assert "detail" in json_data
            assert "Google API Quota Exceeded" in json_data["detail"]

    def test_empty_issue_url_returns_400(self):
        payload = {**self.VALID_PAYLOAD, "issue_url": "   "}
        with patch("app.agents.graph.execute_openweaver_pipeline", new_callable=AsyncMock):
            response = client.post("/api/v1/resolve", json=payload)
            assert response.status_code == 400
            assert "issue_url" in response.json()["detail"].lower()

    def test_empty_issue_title_returns_400(self):
        payload = {**self.VALID_PAYLOAD, "issue_title": "   "}
        with patch("app.agents.graph.execute_openweaver_pipeline", new_callable=AsyncMock):
            response = client.post("/api/v1/resolve", json=payload)
            assert response.status_code == 400
            assert "issue_title" in response.json()["detail"].lower()

    def test_missing_required_fields_returns_422(self):
        response = client.post("/api/v1/resolve", json={})
        assert response.status_code == 422

    def test_malformed_json_body_returns_422(self):
        response = client.post(
            "/api/v1/resolve",
            content="not json",
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 422

    def test_optional_gemini_api_key_accepted(self):
        """BYOK: gemini_api_key should be accepted and forwarded."""
        payload = {**self.VALID_PAYLOAD, "gemini_api_key": "AIzaSy_test_key"}
        with patch("app.agents.graph.execute_openweaver_pipeline", new_callable=AsyncMock) as mock_pipeline:
            mock_pipeline.return_value = self.MOCK_SUCCESS_RESPONSE
            response = client.post("/api/v1/resolve", json=payload)
            assert response.status_code == 200
            # Verify the key was passed through
            call_kwargs = mock_pipeline.call_args[1]
            assert call_kwargs["gemini_api_key"] == "AIzaSy_test_key"


class TestHealthEndpoint:
    """Tests for GET /health."""

    def test_health_check_returns_200(self):
        response = client.get("/health")
        assert response.status_code == 200
        json_data = response.json()
        assert json_data["status"] == "healthy"
