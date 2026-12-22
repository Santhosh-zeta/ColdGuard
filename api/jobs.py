"""
In-memory async job queue for large batch ColdGuard audits.

Privacy invariant:
    Patient, facility, and CSV payload data are never written to logs or
    persisted to disk. Job metadata only tracks job_id, status, counts, and timestamps.
"""

from __future__ import annotations

import logging
import multiprocessing
import os
import sys
import threading
import time
import uuid
from concurrent.futures import BrokenExecutor, Future, ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("coldguard.jobs")


class JobQueueFullError(Exception):
    """Raised when the maximum number of active (queued/running) jobs is reached."""


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


class InMemoryJobStore:
    """Thread-safe in-memory job store with configurable TTL expiry.

    The TTL counts from a job's last activity (creation, a status change or
    progress), so a job that runs longer than the TTL keeps its record and a
    finished job keeps its results for a full TTL after it ends.
    """

    def __init__(self, ttl_seconds: int = 3600) -> None:
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._monotonic_expiry: Dict[str, float] = {}

    def purge_expired(self) -> int:
        now_mono = time.monotonic()
        with self._lock:
            expired = [
                jid for jid, exp in self._monotonic_expiry.items() if now_mono >= exp
            ]
            for jid in expired:
                self._jobs.pop(jid, None)
                self._monotonic_expiry.pop(jid, None)
            return len(expired)

    def create(self, total: int) -> Dict[str, Any]:
        self.purge_expired()
        now = _utc_now()
        expires = now + timedelta(seconds=self.ttl_seconds)
        job_id = f"job-{uuid.uuid4().hex[:12]}"
        record: Dict[str, Any] = {
            "job_id": job_id,
            "status": JobStatus.QUEUED.value,
            "progress": {"completed": 0, "total": total, "percent": 0.0},
            "created_at": _iso(now),
            "updated_at": _iso(now),
            "expires_at": _iso(expires),
            "results": None,
            "summary": None,
            "error": None,
        }
        with self._lock:
            self._jobs[job_id] = record
            self._monotonic_expiry[job_id] = time.monotonic() + self.ttl_seconds
        logger.info("job_created job_id=%s total=%d", job_id, total)
        return dict(record)

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        now_mono = time.monotonic()
        with self._lock:
            exp = self._monotonic_expiry.get(job_id)
            if exp is None or now_mono >= exp:
                self._jobs.pop(job_id, None)
                self._monotonic_expiry.pop(job_id, None)
                return None
            rec = self._jobs.get(job_id)
            if rec is None:
                return None
            return {
                **rec,
                "progress": dict(rec["progress"]),
            }

    def _touch(self, job_id: str, rec: Dict[str, Any]) -> None:
        """Record activity on *rec* and push its expiry a full TTL ahead (lock held)."""
        now = _utc_now()
        rec["updated_at"] = _iso(now)
        rec["expires_at"] = _iso(now + timedelta(seconds=self.ttl_seconds))
        self._monotonic_expiry[job_id] = time.monotonic() + self.ttl_seconds

    def update(self, job_id: str, **fields: Any) -> Optional[Dict[str, Any]]:
        with self._lock:
            rec = self._jobs.get(job_id)
            if rec is None:
                return None
            rec.update(fields)
            self._touch(job_id, rec)
            return {**rec, "progress": dict(rec["progress"])}

    def increment_progress(self, job_id: str, completed: int, total: int) -> None:
        pct = round((completed / total) * 100.0, 2) if total > 0 else 100.0
        with self._lock:
            rec = self._jobs.get(job_id)
            if rec is None:
                return
            rec["progress"] = {"completed": completed, "total": total, "percent": pct}
            self._touch(job_id, rec)


class JobManager:
    """
    Manages async batch analysis jobs using an in-memory store and an
    in-process executor (ProcessPoolExecutor with ``spawn`` on POSIX,
    ThreadPoolExecutor on Windows).
    """

    def __init__(
        self,
        worker_fn: Callable[[int, Any, Any], dict],
        ttl_seconds: Optional[int] = None,
        max_workers: Optional[int] = None,
        backend: Optional[str] = None,
        max_active_jobs: Optional[int] = None,
    ) -> None:
        self.worker_fn = worker_fn
        self.ttl_seconds = (
            ttl_seconds
            if ttl_seconds is not None
            else int(os.environ.get("COLDGUARD_JOB_TTL_SECONDS", "3600"))
        )
        self.max_workers = (
            max_workers
            if max_workers is not None
            else int(os.environ.get("COLDGUARD_JOB_WORKERS", "2"))
        )
        self.max_active_jobs = (
            max_active_jobs
            if max_active_jobs is not None
            else int(os.environ.get("COLDGUARD_JOB_MAX_ACTIVE", "10"))
        )
        default_backend = "thread" if sys.platform == "win32" else "process"
        self.backend = backend or os.environ.get("COLDGUARD_JOB_BACKEND", default_backend)
        self.store = InMemoryJobStore(ttl_seconds=self.ttl_seconds)
        self._cancel_flags: Dict[str, threading.Event] = {}
        self._lock = threading.Lock()
        self._executor = None

    def _get_executor(self):
        with self._lock:
            if self._executor is None:
                if self.backend == "thread":
                    self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
                else:
                    ctx = multiprocessing.get_context("spawn")
                    self._executor = ProcessPoolExecutor(
                        max_workers=self.max_workers, mp_context=ctx
                    )
            return self._executor

    def _discard_executor(self, executor: Any) -> None:
        """Drop a broken pool (e.g. a worker process was killed) so the next
        job gets a fresh one instead of failing until the server restarts."""
        with self._lock:
            if self._executor is executor:
                self._executor = None
        try:
            executor.shutdown(wait=False, cancel_futures=True)
        except Exception:  # pragma: no cover - best effort on a dead pool
            pass

    def submit(self, items: List[Any], request_ctx: Any) -> Dict[str, Any]:
        with self._lock:
            if len(self._cancel_flags) >= self.max_active_jobs:
                raise JobQueueFullError(
                    f"Maximum active jobs ({self.max_active_jobs}) reached"
                )
            record = self.store.create(total=len(items))
            job_id = record["job_id"]
            cancel_event = threading.Event()
            self._cancel_flags[job_id] = cancel_event

        coordinator = threading.Thread(
            target=self._run_job,
            args=(job_id, items, request_ctx, cancel_event),
            daemon=True,
        )
        coordinator.start()
        return record

    def _run_job(
        self,
        job_id: str,
        items: List[Any],
        request_ctx: Any,
        cancel_event: threading.Event,
    ) -> None:
        total = len(items)
        results: List[Optional[dict]] = [None] * total
        executor = None

        try:
            if cancel_event.is_set():
                return
            self.store.update(job_id, status=JobStatus.RUNNING.value)
            logger.info("job_started job_id=%s", job_id)
            chunk_size = max(1, self.max_workers * 2)
            completed_count = 0

            for start in range(0, total, chunk_size):
                if cancel_event.is_set():
                    break
                # Fetched per chunk, so a pool discarded as broken is replaced.
                executor = self._get_executor()
                chunk = items[start : start + chunk_size]
                chunk_futures: Dict[Future, int] = {
                    executor.submit(self.worker_fn, start + offset, item, request_ctx): start + offset
                    for offset, item in enumerate(chunk)
                }
                for fut, idx in chunk_futures.items():
                    if cancel_event.is_set():
                        fut.cancel()
                        continue
                    try:
                        results[idx] = fut.result()
                    except Exception as exc:
                        if isinstance(exc, BrokenExecutor):
                            self._discard_executor(executor)
                        results[idx] = {
                            "index": idx,
                            "status": "error",
                            "error": f"{type(exc).__name__}: item analysis failed",
                        }
                    completed_count += 1
                    self.store.increment_progress(job_id, completed_count, total)

            with self._lock:
                if cancel_event.is_set():
                    self.store.update(job_id, status=JobStatus.CANCELLED.value)
                    logger.info("job_cancelled job_id=%s", job_id)
                    return

                final_results = [r for r in results if r is not None]
                summary = {
                    "total": len(final_results),
                    "use": 0,
                    "investigate": 0,
                    "discard": 0,
                    "errors": 0,
                }
                for r in final_results:
                    if r.get("status") == "ok":
                        decision = r["analysis"]["decision_output"]["decision"].lower()
                        summary[decision] = summary.get(decision, 0) + 1
                    else:
                        summary["errors"] += 1

                self.store.update(
                    job_id,
                    status=JobStatus.COMPLETED.value,
                    results=final_results,
                    summary=summary,
                )
                logger.info("job_completed job_id=%s total=%d", job_id, len(final_results))
        except Exception as exc:
            if isinstance(exc, BrokenExecutor) and executor is not None:
                self._discard_executor(executor)
            self.store.update(
                job_id,
                status=JobStatus.FAILED.value,
                error=f"{type(exc).__name__}: job execution failed",
            )
            logger.error("job_failed job_id=%s error=%s", job_id, type(exc).__name__)
        finally:
            with self._lock:
                self._cancel_flags.pop(job_id, None)

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        return self.store.get(job_id)

    def cancel_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        rec = self.store.get(job_id)
        if rec is None:
            return None
        if rec["status"] in (
            JobStatus.COMPLETED.value,
            JobStatus.CANCELLED.value,
            JobStatus.FAILED.value,
        ):
            return rec
        with self._lock:
            rec = self.store.get(job_id)
            if rec is None or rec["status"] in (
                JobStatus.COMPLETED.value,
                JobStatus.CANCELLED.value,
                JobStatus.FAILED.value,
            ):
                return rec
            flag = self._cancel_flags.get(job_id)
            if flag is not None:
                flag.set()
            updated = self.store.update(job_id, status=JobStatus.CANCELLED.value)
        logger.info("job_cancel_requested job_id=%s", job_id)
        return updated

    def shutdown(self) -> None:
        with self._lock:
            if self._executor is not None:
                self._executor.shutdown(wait=False, cancel_futures=True)
                self._executor = None
