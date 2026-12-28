"""Admin → System: the pre-launch check (app.ops.preflight) and background jobs, for staff with system:read.

- GET /admin/system   {stage, checked_at, database_version, code_version, summary, checks[], jobs[]}

Nothing here is secret: check texts are fixed templates and their values are settings and versions.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.base import utcnow
from app.ops.jobs import job_status
from app.ops.preflight import code_head, database_version, run_checks
from app.rbac.deps import AuthContext, require_permission

router = APIRouter(tags=["admin"])


@router.get("/admin/system")
def system_status(ctx: AuthContext = Depends(require_permission("system:read")), db: Session = Depends(get_db)) -> dict:
    from fastapi import HTTPException, status

    if not limiter.hit(f"admin-system:{ctx.user.id}", 30, 3600):  # each check pings Redis and writes a test file
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Please try again later.")
    settings = get_settings()
    checks = [c.out() for c in run_checks(db, settings, settings.deployment_stage)]
    return {
        "stage": settings.deployment_stage,
        "checked_at": utcnow().isoformat(),
        "database_version": database_version(db),
        "code_version": code_head(),
        "summary": {lvl: sum(1 for c in checks if c["level"] == lvl) for lvl in ("FAIL", "WARN", "PASS")},
        "checks": sorted(checks, key=lambda c: ("FAIL", "WARN", "PASS").index(c["level"])),
        "jobs": job_status(db),
    }
