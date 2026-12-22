"""Regression tests for the ASGI request-size and analysis-work limits."""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.main import AnalysisRequest, BatchRequest, JobBatchRequest, app
from api.request_limits import RequestBodyLimitMiddleware, count_csv_readings


READINGS_CSV = (
    "timestamp,temperature_celsius\n"
    "0,5.0\n"
    "3600,5.5\n"
    "7200,5.0\n"
)


@pytest.fixture(autouse=True)
def limit_configuration(monkeypatch):
    monkeypatch.delenv("COLDGUARD_API_KEY", raising=False)
    monkeypatch.setenv("COLDGUARD_MAX_REQUEST_BODY_BYTES", "4096")
    monkeypatch.setenv("COLDGUARD_MAX_MC_WORK", "1000000")


def test_valid_request_is_not_modified():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        body = {
            "vaccine": "DPT",
            "timestamps": [0, 3600],
            "temperatures_c": [5.0, 5.5],
            "n_mc_samples": 100,
        }
        response = client.post("/analyse", json=body)
        assert response.status_code == 200


def test_oversized_body_is_413_before_json_decoding(monkeypatch):
    monkeypatch.setenv("COLDGUARD_MAX_REQUEST_BODY_BYTES", "100")
    with TestClient(app) as client:
        response = client.post(
            "/analyse",
            content=b"invalid-json" + b"x" * 100,
            headers={"content-type": "application/json"},
        )
        assert response.status_code == 413
        assert response.json() == {"detail": "Request body exceeds 100 bytes."}

        # A body below the cap still reaches FastAPI's normal JSON validation.
        response = client.post(
            "/analyse", content=b"{", headers={"content-type": "application/json"}
        )
        assert response.status_code == 422


def _asgi_request(headers, chunks):
    """Run the middleware with a raw streaming request and a spy downstream."""
    called = []
    messages = iter([
        {"type": "http.request", "body": chunk, "more_body": i < len(chunks) - 1}
        for i, chunk in enumerate(chunks)
    ])
    sent = []

    async def receive():
        return next(messages)

    async def send(message):
        sent.append(message)

    async def downstream(scope, receive, send):
        called.append(True)
        request = await receive()
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": request["body"]})

    scope = {"type": "http", "method": "POST", "path": "/analyse", "headers": headers}
    asyncio.run(RequestBodyLimitMiddleware(downstream)(scope, receive, send))
    return sent, called


def test_stream_without_content_length_is_limited(monkeypatch):
    monkeypatch.setenv("COLDGUARD_MAX_REQUEST_BODY_BYTES", "4")
    messages, called = _asgi_request([], [b"ab", b"cde"])
    assert called == []
    assert messages[0]["status"] == 413
    assert json.loads(messages[1]["body"])["detail"].startswith("Request body exceeds")

    messages, called = _asgi_request([], [b"ab", b"cd"])
    assert called == [True]
    assert messages[0]["status"] == 200
    assert messages[1]["body"] == b"abcd"


def test_content_length_is_checked_before_read_and_cannot_be_understated(monkeypatch):
    monkeypatch.setenv("COLDGUARD_MAX_REQUEST_BODY_BYTES", "4")
    messages, called = _asgi_request([(b"content-length", b"5")], [b"abcde"])
    assert messages[0]["status"] == 413
    assert not called

    messages, called = _asgi_request([(b"content-length", b"2")], [b"ab", b"cde"])
    assert messages[0]["status"] == 413
    assert not called

    messages, called = _asgi_request([(b"content-length", b"wrong")], [b"a"])
    assert messages[0]["status"] == 400
    assert not called


def test_analysis_work_cap_is_enforced_for_analysis_and_export(monkeypatch):
    monkeypatch.setenv("COLDGUARD_MAX_MC_WORK", "199")
    body = {
        "vaccine": "DPT",
        "timestamps": [0, 3600],
        "temperatures_c": [5.0, 5.5],
        "n_mc_samples": 100,
    }
    with TestClient(app) as client:
        for endpoint, extra in [
            ("/analyse", {}),
            ("/export/dhis2", {"org_unit": "ABC123"}),
        ]:
            response = client.post(endpoint, json={**body, **extra})
            assert response.status_code == 422
            assert "COLDGUARD_MAX_MC_WORK" in response.text

    monkeypatch.setenv("COLDGUARD_MAX_MC_WORK", "200")
    AnalysisRequest.model_validate(body)


def test_aggregate_budget_covers_batch_and_async_jobs(monkeypatch):
    monkeypatch.setenv("COLDGUARD_MAX_MC_WORK", "599")
    payload = {
        "n_mc_samples": 100,
        "batch": [
            {"vaccine": "DPT", "csv_data": READINGS_CSV},
            {"vaccine": "BCG", "csv_data": READINGS_CSV},
        ],
    }
    assert count_csv_readings(READINGS_CSV) == 3
    for model in (BatchRequest, JobBatchRequest):
        with pytest.raises(ValidationError, match="COLDGUARD_MAX_MC_WORK"):
            model.model_validate(payload)

    with TestClient(app) as client:
        assert client.post("/batch-analyse", json=payload).status_code == 422
        assert client.post("/jobs", json=payload).status_code == 422

    monkeypatch.setenv("COLDGUARD_MAX_MC_WORK", "600")
    assert len(BatchRequest.model_validate(payload).batch) == 2
    assert len(JobBatchRequest.model_validate(payload).batch) == 2


def test_many_small_and_empty_chunks_preserve_exact_body(monkeypatch):
    monkeypatch.setenv("COLDGUARD_MAX_REQUEST_BODY_BYTES", "4")
    messages, called = _asgi_request([], [b""] * 1000 + [b"a", b"b", b"c", b"d"])
    assert called == [True]
    assert messages[1]["body"] == b"abcd"


def test_csv_work_count_handles_alternative_delimiters_and_line_endings():
    assert count_csv_readings("timestamp;temperature\r0;5\r3600;6\r") == 2
    assert count_csv_readings("timestamp,temperature\r\n0,5\r\n\r\n3600,6") == 2
    assert count_csv_readings('timestamp,temperature\n"0\n",5\n3600,6') == 3


def test_duplicate_content_length_is_rejected():
    messages, called = _asgi_request(
        [(b"content-length", b"1"), (b"content-length", b"2")], [b"a"]
    )
    assert messages[0]["status"] == 400
    assert not called
