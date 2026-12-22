"""Tests for the dependency-free, in-process request-rate limiter."""

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.rate_limit import SlidingWindowLimiter, limiter


@pytest.fixture(autouse=True)
def rate_limit_settings(monkeypatch):
    monkeypatch.delenv("COLDGUARD_API_KEY", raising=False)
    monkeypatch.setenv("COLDGUARD_RATE_LIMIT_REQUESTS", "2")
    monkeypatch.setenv("COLDGUARD_RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.setenv("COLDGUARD_RATE_LIMIT_MAX_CLIENTS", "4096")
    monkeypatch.delenv("COLDGUARD_TRUST_PROXY", raising=False)
    limiter.clear()
    yield
    limiter.clear()


def test_rate_limit_returns_existing_429_json_shape_and_retry_after():
    with TestClient(app) as client:
        assert client.get("/vaccines").status_code == 200
        assert client.get("/vaccines").status_code == 200
        response = client.get("/vaccines")
        assert response.status_code == 429
        assert response.json() == {"detail": "Rate limit exceeded. Please retry later."}
        assert int(response.headers["retry-after"]) >= 1


def test_public_health_is_unlimited():
    with TestClient(app) as client:
        for _ in range(5):
            assert client.get("/health").status_code == 200
        assert client.get("/vaccines").status_code == 200


def test_untrusted_x_forwarded_for_cannot_reset_quota():
    with TestClient(app) as client:
        assert client.get("/vaccines", headers={"X-Forwarded-For": "198.51.100.1"}).status_code == 200
        assert client.get("/vaccines", headers={"X-Forwarded-For": "198.51.100.2"}).status_code == 200
        assert client.get("/vaccines", headers={"X-Forwarded-For": "198.51.100.3"}).status_code == 429


def test_trusted_proxy_uses_first_forwarded_ip(monkeypatch):
    monkeypatch.setenv("COLDGUARD_TRUST_PROXY", "true")
    monkeypatch.setenv("COLDGUARD_RATE_LIMIT_REQUESTS", "1")
    with TestClient(app) as client:
        first = client.get("/vaccines", headers={"X-Forwarded-For": "198.51.100.1, 10.0.0.1"})
        repeat = client.get("/vaccines", headers={"X-Forwarded-For": "198.51.100.1, 10.0.0.2"})
        second = client.get("/vaccines", headers={"X-Forwarded-For": "198.51.100.2"})
        assert first.status_code == 200
        assert repeat.status_code == 429
        assert second.status_code == 200


def test_malformed_proxy_ip_does_not_create_a_spoofable_bucket(monkeypatch):
    monkeypatch.setenv("COLDGUARD_TRUST_PROXY", "true")
    monkeypatch.setenv("COLDGUARD_RATE_LIMIT_REQUESTS", "1")
    with TestClient(app) as client:
        assert client.get("/vaccines", headers={"X-Forwarded-For": "not-an-ip"}).status_code == 200
        assert client.get("/vaccines", headers={"X-Forwarded-For": "other-invalid-ip"}).status_code == 429


def test_sliding_window_exact_expiration():
    state = SlidingWindowLimiter()
    opts = {"requests": 2, "seconds": 60, "max_clients": 3}
    assert state.check("client-A", now=0.0, **opts) is None
    assert state.check("client-A", now=59.0, **opts) is None
    assert state.check("client-A", now=59.5, **opts) == 1
    assert state.check("client-A", now=60.0, **opts) is None
    assert state.check("client-A", now=60.1, **opts) == 59


def test_client_bucket_limit_fails_closed_until_expiration():
    state = SlidingWindowLimiter()
    opts = {"requests": 1, "seconds": 30, "max_clients": 2}
    assert state.check("A", now=0.0, **opts) is None
    assert state.check("B", now=0.0, **opts) is None
    assert state.check("C", now=5.0, **opts) == 30
    assert state.check("C", now=30.0, **opts) is None
