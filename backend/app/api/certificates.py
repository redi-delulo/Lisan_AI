"""Certificates (see app/reports/certificates.py for what earns one).

- GET  /certificates/me                       my certificates (earned ones are recorded now)
- GET  /family/children/{id}/certificates     a linked child's certificates (parents)
- GET  /certificates/check/{code}             public check: first name, what for, date, still valid
- POST /admin/certificates/{code}/revoke      staff take one back (users:update)
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.base import as_utc, utcnow
from app.models.marketplace import Certificate
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.reports import certificates as certs
from app.services import audit, family

router = APIRouter(tags=["certificates"])


class CertificateOut(BaseModel):
    code: str
    kind: str          # mock_exam | streak
    title: str
    detail: str
    holder_name: str
    issued_at: datetime
    revoked: bool
    streak_days: int | None = None   # for a streak certificate, so the title can be shown in the reader's language


def _out(c: Certificate) -> CertificateOut:
    return CertificateOut(code=c.code, kind=c.kind, title=c.title, detail=c.detail, holder_name=c.holder_name,
                          issued_at=as_utc(c.issued_at), revoked=c.revoked_at is not None,
                          streak_days=int(c.subject_key) if c.kind == "streak" else None)


@router.get("/certificates/me", response_model=list[CertificateOut])
def my_certificates(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[CertificateOut]:
    return [_out(c) for c in certs.earn(db, ctx.user)]


@router.get("/family/children/{child_id}/certificates", response_model=list[CertificateOut])
def child_certificates(child_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[CertificateOut]:
    family.active_link(db, ctx.user.id, child_id)
    child = db.get(User, child_id)
    if child is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Child not found.")
    return [_out(c) for c in certs.earn(db, child)]


class CheckOut(BaseModel):
    valid: bool
    first_name: str
    kind: str
    title: str
    detail: str
    issued_at: datetime
    streak_days: int | None = None


@router.get("/certificates/check/{code}", response_model=CheckOut)
def check_certificate(code: str, request: Request, db: Session = Depends(get_db)) -> CheckOut:
    ip = request.client.host if request.client else "?"
    if not limiter.hit(f"certcheck:{ip}", 60, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many checks. Please try again later.")
    c = db.scalar(select(Certificate).where(Certificate.code == code.strip().upper()[:16]))
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No certificate has this code.")
    return CheckOut(valid=c.revoked_at is None, first_name=certs.first_name(c), kind=c.kind, title=c.title, detail=c.detail,
                    issued_at=as_utc(c.issued_at), streak_days=int(c.subject_key) if c.kind == "streak" else None)


class RevokeIn(StrictModel):
    reason: str = Field(min_length=5, max_length=500)


@router.post("/admin/certificates/{code}/revoke", response_model=CertificateOut)
def revoke_certificate(code: str, body: RevokeIn, request: Request, ctx: AuthContext = Depends(require_permission("users:update")),
                       db: Session = Depends(get_db)) -> CertificateOut:
    c = db.scalar(select(Certificate).where(Certificate.code == code.strip().upper()[:16]))
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No certificate has this code.")
    if c.revoked_at is None:
        c.revoked_at = utcnow()
        audit.record(db, "certificate.revoked", actor_user_id=ctx.user.id, target_type="certificate", target_id=c.id, request=request,
                     details={"reason": body.reason})
        db.commit()
    return _out(c)
