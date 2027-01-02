"""Bounded, in-process rate limiting for self-hosted API deployments.

This guard intentionally stores only client IPs and monotonic request timestamps.
It does not log request bodies, credentials, or client-provided payloads.
"""

from collections import deque
import ipaddress
import math
import os
import threading
import time

from fastapi import Request
from fastapi.responses import JSONResponse


def _positive_int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    value = int(raw)
    if value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _client_identity(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    if os.environ.get("COLDGUARD_TRUST_PROXY", "").lower() not in ("1", "true", "yes"):
        return peer

    # Only enable with a trusted proxy that overwrites X-Forwarded-For.
    # Untrusted/malformed forwarded values cannot create arbitrary bucket names.
    forwarded = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
    if forwarded:
        try:
            return str(ipaddress.ip_address(forwarded))
        except ValueError:
            pass
    return peer


class SlidingWindowLimiter:
    """A process-local rate limit with a bounded number of client buckets."""

    def __init__(self):
        self._lock = threading.Lock()
        self._clients: dict[str, deque[float]] = {}

    def clear(self) -> None:
        """Clear only rate-limit counters (useful for test isolation)."""
        with self._lock:
            self._clients.clear()

    def check(
        self, client: str, *, requests: int, seconds: int, max_clients: int,
        now: float | None = None,
    ) -> int | None:
        """Return Retry-After seconds if denied, otherwise record and allow."""
        now = time.monotonic() if now is None else now
        cutoff = now - seconds
        with self._lock:
            bucket = self._clients.get(client)
            if bucket is not None:
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()
                if not bucket:
                    del self._clients[client]
                    bucket = None

            if bucket is None:
                if len(self._clients) >= max_clients:
                    # Evict only expired buckets. Never evict active buckets:
                    # doing so would let new identities reset their quota.
                    for key, values in list(self._clients.items()):
                        while values and values[0] <= cutoff:
                            values.popleft()
                        if not values:
                            del self._clients[key]
                if len(self._clients) >= max_clients:
                    return seconds  # fail closed at the memory cap
                bucket = deque()
                self._clients[client] = bucket

            if len(bucket) >= requests:
                return max(1, math.ceil(bucket[0] + seconds - now))
            bucket.append(now)
            return None


limiter = SlidingWindowLimiter()


async def api_rate_limit(request: Request, call_next):
    """Limit every HTTP request except the public liveness check."""
    if request.method == "GET" and request.url.path == "/health":
        return await call_next(request)

    requests = _positive_int_env("COLDGUARD_RATE_LIMIT_REQUESTS", 120)
    window = _positive_int_env("COLDGUARD_RATE_LIMIT_WINDOW_SECONDS", 60)
    clients = _positive_int_env("COLDGUARD_RATE_LIMIT_MAX_CLIENTS", 4096)
    retry_after = limiter.check(
        _client_identity(request),
        requests=requests,
        seconds=window,
        max_clients=clients,
    )
    if retry_after is not None:
        return JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded. Please retry later."},
            headers={"Retry-After": str(retry_after)},
        )
    return await call_next(request)
