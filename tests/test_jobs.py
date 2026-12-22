"""Tests for the async batch job queue endpoints (POST /jobs, GET /jobs/{id}, DELETE /jobs/{id})."""

import logging
import time

import pytest
from fastapi.testclient import TestClient

from api.jobs import JobManager
from api.main import _analyse_batch_item, app


SAMPLE_CSV = (
    "timestamp,temperature_celsius\n"
    "2025-01-01T00:00:00,4.0\n"
    "2025-01-01T01:00:00,4.5\n"
    "2025-01-01T02:00:00,5.0\n"
)


@pytest.fixture()
def client():
    return TestClient(app)


def _wait_for_completion(client: TestClient, job_id: str, timeout: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        resp = client.get(f"/jobs/{job_id}")
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] in ("completed", "failed", "cancelled"):
            return data
        time.sleep(0.05)
    raise AssertionError(f"Job {job_id} did not finish within {timeout}s")


def test_submit_and_poll_job(client: TestClient):
    payload = {
        "batch": [
            {"vaccine": "DPT", "csv_data": SAMPLE_CSV, "label": "PHC-Alpha"},
            {"vaccine": "OPV", "csv_data": SAMPLE_CSV, "label": "PHC-Beta"},
        ],
        "n_mc_samples": 100,
    }
    submit_resp = client.post("/jobs", json=payload)
    assert submit_resp.status_code == 202
    body = submit_resp.json()
    assert body["job_id"].startswith("job-")
    assert body["status"] == "queued"

    final = _wait_for_completion(client, body["job_id"])
    assert final["status"] == "completed"
    assert final["progress"]["completed"] == 2
    assert final["progress"]["total"] == 2
    assert final["progress"]["percent"] == 100.0
    assert final["summary"]["total"] == 2
    assert len(final["results"]) == 2


def test_get_unknown_job_returns_404(client: TestClient):
    resp = client.get("/jobs/job-doesnotexist")
    assert resp.status_code == 404


def test_cancel_job(client: TestClient):
    payload = {
        "batch": [
            {"vaccine": "DPT", "csv_data": SAMPLE_CSV, "label": f"Lot-{i}"}
            for i in range(10)
        ],
        "n_mc_samples": 100,
    }
    submit_resp = client.post("/jobs", json=payload)
    assert submit_resp.status_code == 202
    job_id = submit_resp.json()["job_id"]

    del_resp = client.delete(f"/jobs/{job_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] in ("cancelled", "completed")

    # Deleting an unknown job returns 404
    assert client.delete("/jobs/job-unknown999").status_code == 404


def test_job_expiry_ttl():
    manager = JobManager(worker_fn=_analyse_batch_item, ttl_seconds=1, backend="thread")
    try:
        rec = manager.store.create(total=1)
        job_id = rec["job_id"]
        assert manager.get_job(job_id) is not None
        time.sleep(1.1)
        assert manager.get_job(job_id) is None
        assert manager.cancel_job(job_id) is None
    finally:
        manager.shutdown()


def test_job_logs_contain_no_facility_or_csv_data(client: TestClient, caplog):
    secret_label = "FACILITY-SECRET-XYZ-999"
    payload = {
        "batch": [{"vaccine": "DPT", "csv_data": SAMPLE_CSV, "label": secret_label}],
        "n_mc_samples": 100,
    }
    with caplog.at_level(logging.INFO, logger="coldguard.jobs"):
        resp = client.post("/jobs", json=payload)
        assert resp.status_code == 202
        _wait_for_completion(client, resp.json()["job_id"])

    log_text = "\n".join(r.getMessage() for r in caplog.records)
    assert secret_label not in log_text
    assert "timestamp,temperature_celsius" not in log_text


def test_job_queue_full_raises_and_returns_429(client: TestClient, monkeypatch):
    from api import main as api_main
    from api.jobs import JobQueueFullError

    def _raise_full(*args, **kwargs):
        raise JobQueueFullError("Maximum active jobs (10) reached")

    monkeypatch.setattr(api_main.job_manager, "submit", _raise_full)
    payload = {
        "batch": [{"vaccine": "DPT", "csv_data": SAMPLE_CSV}],
        "n_mc_samples": 100,
    }
    resp = client.post("/jobs", json=payload)
    assert resp.status_code == 429


def test_worker_exception_is_sanitized():
    def _failing_worker(idx, item, ctx):
        raise ValueError("SECRET-CSV-ROW-DATA-12345")

    manager = JobManager(worker_fn=_failing_worker, backend="thread")
    try:
        rec = manager.submit(["dummy"], None)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            cur = manager.get_job(rec["job_id"])
            if cur and cur["status"] == "completed":
                assert "SECRET-CSV-ROW-DATA-12345" not in cur["results"][0]["error"]
                assert "ValueError" in cur["results"][0]["error"]
                return
            time.sleep(0.05)
        raise AssertionError("Job did not complete in time")
    finally:
        manager.shutdown()


def test_job_running_longer_than_ttl_keeps_its_results():
    # The TTL used to count from submission, so a job that ran longer than
    # the TTL was purged mid-run and its results were lost (404 on poll).
    def _slow_worker(idx, item, ctx):
        time.sleep(0.6)
        return {"index": idx, "status": "error", "error": "stub"}

    manager = JobManager(worker_fn=_slow_worker, ttl_seconds=1, max_workers=1, backend="thread")
    try:
        rec = manager.submit(["a", "b", "c"], None)
        deadline = time.monotonic() + 10.0
        final = None
        while time.monotonic() < deadline:
            final = manager.get_job(rec["job_id"])
            assert final is not None, "job record expired while the job was still active"
            if final["status"] == "completed":
                break
            time.sleep(0.05)
        assert final is not None and final["status"] == "completed"
        assert len(final["results"]) == 3
        assert final["expires_at"] > final["created_at"]
        time.sleep(1.1)
        assert manager.get_job(rec["job_id"]) is None
    finally:
        manager.shutdown()


def test_broken_executor_is_replaced_for_later_jobs():
    # A dead worker process (OOM kill, segfault) breaks the pool; the broken
    # pool used to be cached, so every later job failed until a restart.
    from concurrent.futures import BrokenExecutor

    class _BrokenPool:
        def submit(self, *args, **kwargs):
            raise BrokenExecutor("worker process died")

        def shutdown(self, wait=True, cancel_futures=False):
            pass

    def _ok_worker(idx, item, ctx):
        return {"index": idx, "status": "error", "error": "stub"}

    manager = JobManager(worker_fn=_ok_worker, backend="thread")
    manager._executor = _BrokenPool()

    def _wait(job_id):
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            cur = manager.get_job(job_id)
            if cur and cur["status"] in ("completed", "failed", "cancelled"):
                return cur
            time.sleep(0.02)
        raise AssertionError("job did not finish")

    try:
        first = _wait(manager.submit(["a"], None)["job_id"])
        assert first["status"] == "failed"
        second = _wait(manager.submit(["a", "b"], None)["job_id"])
        assert second["status"] == "completed"
        assert len(second["results"]) == 2
    finally:
        manager.shutdown()
