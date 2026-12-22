"""Request-body and Monte Carlo work limits for self-hosted ColdGuard.

The ASGI middleware enforces the byte cap *before* handing the request to
FastAPI's JSON parser. It also handles streaming requests without trusting a
client-supplied Content-Length. Only bounded data is retained in memory.
"""

import csv
import io
import os

from starlette.responses import JSONResponse


def positive_env_int(name: str, default: int) -> int:
    """Read a strictly positive integer, failing on misconfiguration."""
    value = int(os.environ.get(name, str(default)))
    if value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


def enforce_mc_work_limit(samples: int, readings: int) -> None:
    """Reject requests that would run too many sample/readings iterations."""
    maximum = positive_env_int("COLDGUARD_MAX_MC_WORK", 25_000_000)
    if samples * readings > maximum:
        raise ValueError(
            f"Monte Carlo work exceeds COLDGUARD_MAX_MC_WORK ({maximum} "
            "samples x readings); reduce n_mc_samples, items, or readings"
        )


def count_csv_readings(csv_data: str) -> int:
    """Count logical data rows without parsing all CSV fields into memory."""
    try:
        rows = csv.reader(io.StringIO(csv_data))
        # A header precedes readings; skip blank lines like the API CSV parser.
        count = sum(1 for row in rows if any(value.strip() for value in row))
        return max(0, count - 1)
    except csv.Error:
        # The analyzer will report malformed CSV as an item error. Be
        # conservative when estimating its budget rather than returning 500.
        return max(0, len(csv_data.splitlines()) - 1)


class RequestBodyLimitMiddleware:
    """ASGI byte cap, checked before downstream JSON parsing or validation."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        maximum = positive_env_int("COLDGUARD_MAX_REQUEST_BODY_BYTES", 10_485_760)
        headers = [
            value for key, value in scope.get("headers", [])
            if key.lower() == b"content-length"
        ]
        if len(headers) > 1:
            return await JSONResponse(
                {"detail": "Conflicting Content-Length headers."}, status_code=400
            )(scope, receive, send)
        if headers:
            try:
                declared_text = headers[0].decode("ascii")
                if not declared_text.isdecimal():
                    raise ValueError("Malformed Content-Length")
                declared = int(declared_text)
            except (ValueError, UnicodeDecodeError):
                return await JSONResponse(
                    {"detail": "Invalid Content-Length header."}, status_code=400
                )(scope, receive, send)
            if declared > maximum:
                return await self._reject(scope, receive, send, maximum)

        # Bounded read-ahead: body is rejected before FastAPI decodes JSON.
        # This also protects chunked bodies with missing/understated lengths.
        chunks = []
        total = 0
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            if event["type"] != "http.request":
                return
            payload = event.get("body", b"")
            total += len(payload)
            if total > maximum:
                return await self._reject(scope, receive, send, maximum)
            chunks.append(payload)
            if not event.get("more_body", False):
                break

        body = b"".join(chunks)
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        return await self.app(scope, replay, send)

    @staticmethod
    async def _reject(scope, receive, send, maximum: int):
        response = JSONResponse(
            {"detail": f"Request body exceeds {maximum} bytes."},
            status_code=413,
        )
        await response(scope, receive, send)
