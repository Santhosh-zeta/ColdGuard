"""Regression tests for optional bearer authentication."""
import pytest
from fastapi.testclient import TestClient
from api.main import app


def test_auth_disabled(monkeypatch):
    monkeypatch.delenv("COLDGUARD_API_KEY", raising=False)
    with TestClient(app) as client:
        assert client.get("/vaccines").status_code == 200
        assert client.get("/docs").status_code == 200


@pytest.mark.parametrize("headers", [
    {}, {"Authorization": "wrong"}, {"Authorization": "Basic test-key"},
    {"Authorization": "Bearer wrong"}, {"Authorization": "Bearer"},
    [(b"authorization", b"Bearer \xe9")],
    [("Authorization", "Bearer test-key"), ("Authorization", "Bearer wrong")],
])
def test_invalid_auth(monkeypatch, headers):
    monkeypatch.setenv("COLDGUARD_API_KEY", "test-key")
    with TestClient(app) as client:
        response = client.get("/vaccines", headers=headers)
        assert response.status_code == 401
        assert response.json() == {"detail": "Invalid or missing API key"}
        assert response.headers["www-authenticate"] == "Bearer"
        assert "test-key" not in response.text


def test_valid_auth_and_public_health(monkeypatch):
    monkeypatch.setenv("COLDGUARD_API_KEY", "test-key")
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/vaccines", headers={"Authorization": "Bearer test-key"}).status_code == 200
        assert client.get("/docs").status_code == 401
        assert client.get("/openapi.json").status_code == 401


def test_auth_before_validation(monkeypatch):
    monkeypatch.setenv("COLDGUARD_API_KEY", "test-key")
    with TestClient(app) as client:
        assert client.post("/analyse", json={}).status_code == 401
        assert client.post("/analyse", json={}, headers={"Authorization": "Bearer test-key"}).status_code == 422
        assert client.post("/jobs", json={}).status_code == 401
        assert client.delete("/jobs/unknown").status_code == 401
