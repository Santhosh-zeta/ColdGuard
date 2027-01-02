"""Optional bearer-token authentication for self-hosted API deployments."""
import hmac
import os

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from typing import Awaitable, Callable


async def api_key_auth(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    expected = os.environ.get("COLDGUARD_API_KEY")
    if not expected or (request.method == "GET" and request.url.path == "/health"):
        return await call_next(request)

    headers = request.headers.getlist("authorization")
    scheme, separator, supplied = (headers[0] if len(headers) == 1 else "").partition(" ")
    if (
        not separator
        or scheme.lower() != "bearer"
        or not supplied
        or not hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))
    ):
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid or missing API key"},
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await call_next(request)
