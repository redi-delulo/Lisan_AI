"""FastAPI application entry point.

Run locally:  uvicorn app.main:app --reload   (from the backend/ folder)
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.core.body_limit import BodySizeLimit
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.api import admin, admin_ai, ai, auth, content, family, practice, school, siltigna, users, exams, exams_content, marketplace, payments, membership, photos, reports, competitions, notices, classes, push, admin_system
from app.core.config import get_settings
from app.ops.request_log import RequestLog, request_id

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("lisan")

settings = get_settings()
settings.validate_for_production()

app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    # Interactive API docs are useful locally but not exposed in production.
    docs_url=None if settings.environment == "production" else "/api/docs",
    openapi_url=None if settings.environment == "production" else "/api/openapi.json",
    redoc_url=None,
)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token", "Authorization"],
    )

# Compress larger JSON answers (lists, reports): much faster on slow mobile networks.
app.add_middleware(GZipMiddleware, minimum_size=1024)
# Too-large bodies are refused before they are read (see app/core/body_limit.py).
app.add_middleware(BodySizeLimit, upload_limit_bytes=settings.max_upload_mb * 1024 * 1024)
# Outermost: one log line per request with a request ID (app/ops/request_log.py).
app.add_middleware(RequestLog)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    # Simple messages; never echo submitted values (they may contain passwords).
    fields = sorted({".".join(str(p) for p in err["loc"][1:]) for err in exc.errors()})
    return JSONResponse(status_code=422, content={"detail": "Please check these fields: " + ", ".join(fields), "fields": fields})


@app.exception_handler(Exception)
async def unhandled_error(_request: Request, exc: Exception) -> JSONResponse:
    log.exception("Unhandled error: %s rid=%s", type(exc).__name__, request_id.get())
    return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})


@app.get("/api/v1/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/health/ready", tags=["health"])
def ready() -> JSONResponse:
    """Readiness for the load balancer: the database must answer. Reveals no details."""
    from sqlalchemy import text

    from app.core.db import SessionLocal

    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return JSONResponse({"status": "ready"})
    except Exception:  # noqa: BLE001
        return JSONResponse({"status": "database unavailable"}, status_code=503)


for router in (auth.router, users.router, admin.router, admin_ai.router, ai.router, practice.router, family.router, siltigna.router, content.router, school.router, exams.router, exams_content.router, marketplace.router, payments.router, membership.router, reports.router, photos.router, competitions.router, notices.router, classes.router, push.router, admin_system.router):
    app.include_router(router, prefix="/api/v1")
