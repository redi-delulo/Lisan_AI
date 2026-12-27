"""One log line per request, with a request ID, for monitoring and for finding a problem a user reports.

    INFO lisan.request rid=3f9c1a7b2e4d5f60 GET /api/v1/notices 200 12ms

- Only the method, the path (never the query string or the body), the status and the time are logged.
- The ID is sent back in the X-Request-ID header and is in the "Unhandled error" log line, so a support request
  ("it said Something went wrong") can be matched to the error.
- Server errors (5xx) and slow requests (over SLOW_MS) are logged as warnings, so log alerts can watch for them.
- Health checks are not logged (the platform calls them every few seconds).
"""
from __future__ import annotations

import logging
import re
import secrets
import time
from contextvars import ContextVar

from starlette.types import ASGIApp, Message, Receive, Scope, Send

log = logging.getLogger("lisan.request")
request_id: ContextVar[str] = ContextVar("request_id", default="-")
SLOW_MS = 2000
_SAFE_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")
_QUIET = ("/api/v1/health", "/api/v1/health/ready")


class RequestLog:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = dict(scope.get("headers") or []).get(b"x-request-id", b"").decode("latin-1")
        rid = incoming if _SAFE_ID.match(incoming) else secrets.token_hex(8)
        # Not reset afterwards: the error handler runs outside this middleware and logs the same ID. Each request
        # runs in its own context, so the value never leaks to another request.
        request_id.set(rid)
        status = 500
        start = time.perf_counter()

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message.setdefault("headers", [])
                message["headers"] = [*message["headers"], (b"x-request-id", rid.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            ms = int((time.perf_counter() - start) * 1000)
            path = scope.get("path", "")
            if path not in _QUIET:
                level = logging.WARNING if status >= 500 or ms > SLOW_MS else logging.INFO
                log.log(level, "rid=%s %s %s %s %sms%s", rid, scope.get("method", ""), path[:200], status, ms, " SLOW" if ms > SLOW_MS else "")
