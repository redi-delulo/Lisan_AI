"""Refuse request bodies that are too big, before they are read into memory or onto disk.

- Uploads (multipart) up to the upload limit (settings.max_upload_mb) plus a little room for the form fields.
- Everything else (JSON) up to 1 MB: no normal request comes close.
Works for requests with a Content-Length and for streamed ones (it counts bytes as they arrive).
"""
from __future__ import annotations

from starlette.types import ASGIApp, Message, Receive, Scope, Send

JSON_LIMIT = 1 * 1024 * 1024


class BodySizeLimit:
    def __init__(self, app: ASGIApp, upload_limit_bytes: int) -> None:
        self.app = app
        self.upload_limit = upload_limit_bytes + 1024 * 1024

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        limit = self.upload_limit if headers.get("content-type", "").startswith("multipart/form-data") else JSON_LIMIT
        length = headers.get("content-length")
        if length is not None and length.isdigit() and int(length) > limit:
            await _too_large(send)
            return
        if length is not None:
            await self.app(scope, receive, send)  # a server never passes more bytes than the declared length
            return
        # Streamed body (no Content-Length): read it first, up to the limit, then hand it on.
        chunks: list[bytes] = []
        seen = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            seen += len(chunk)
            if seen > limit:
                await _too_large(send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        body = b"".join(chunks)
        sent = False

        async def replay() -> Message:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


async def _too_large(send: Send) -> None:
    body = b'{"detail":"This request is too large."}'
    await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})
