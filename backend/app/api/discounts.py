"""Discount codes API: people check a code before paying; finance staff create and switch codes off.

Codes are never deleted (payments point at them); they are switched off instead. Every change is in the audit log.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.i18n import tx
from app.models.base import as_utc
from app.models.payments import DiscountCode, Payment
from app.payments import discounts
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.services import audit

router = APIRouter(tags=["discounts"])


class CheckIn(StrictModel):
    code: str = Field(min_length=1, max_length=24)
    purpose: Literal["lesson", "package", "membership"]


class CheckOut(BaseModel):
    code: str
    percent: int


@router.post("/discounts/check", response_model=CheckOut)
def check_code(body: CheckIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> CheckOut:
    """Tells the person how much a code takes off, before they pay. The checkout checks it again."""
    c = discounts.find(db, ctx.user.id, body.code, body.purpose)
    return CheckOut(code=c.code, percent=c.percent)


# --- Finance staff -------------------------------------------------------------------------------
class CodeIn(StrictModel):
    code: str = Field(min_length=3, max_length=24)
    percent: int = Field(ge=5, le=90)
    applies_to: Literal["lessons", "membership", "all"]
    max_uses: int | None = Field(default=None, ge=1, le=100000)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    note: str = Field(default="", max_length=500)


class CodeEdit(StrictModel):
    active: bool | None = None
    max_uses: int | None = Field(default=None, ge=1, le=100000)
    ends_at: datetime | None = None
    note: str | None = Field(default=None, max_length=500)


class CodeOut(BaseModel):
    id: str
    code: str
    percent: int
    applies_to: str
    max_uses: int | None
    uses: int
    discount_given_cents: int
    starts_at: datetime | None
    ends_at: datetime | None
    active: bool
    note: str
    created_at: datetime


def _utc(d: datetime | None) -> datetime | None:
    return None if d is None else (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def _out(db: Session, c: DiscountCode, stats: dict[str, tuple[int, int]] | None = None) -> CodeOut:
    if stats is None:
        stats = _stats(db, [c.id])
    n, given = stats.get(c.id, (0, 0))
    return CodeOut(id=c.id, code=c.code, percent=c.percent, applies_to=c.applies_to, max_uses=c.max_uses, uses=n, discount_given_cents=given,
                   starts_at=as_utc(c.starts_at) if c.starts_at else None, ends_at=as_utc(c.ends_at) if c.ends_at else None,
                   active=c.active, note=c.note, created_at=as_utc(c.created_at))


def _stats(db: Session, ids: list[str]) -> dict[str, tuple[int, int]]:
    if not ids:
        return {}
    rows = db.execute(select(Payment.discount_code_id, func.count(Payment.id), func.coalesce(func.sum(Payment.discount_cents), 0))
                      .where(Payment.discount_code_id.in_(ids), Payment.status.in_(discounts.USED)).group_by(Payment.discount_code_id)).all()
    return {cid: (int(n), int(s)) for cid, n, s in rows}


@router.get("/admin/discounts", response_model=list[CodeOut])
def list_codes(ctx: AuthContext = Depends(require_permission("finance:read")), db: Session = Depends(get_db)) -> list[CodeOut]:
    # Personal reward codes (invite a friend) are not listed one by one; their uses are in the payments.
    codes = list(db.scalars(select(DiscountCode).where(DiscountCode.owner_user_id.is_(None)).order_by(DiscountCode.created_at.desc()).limit(300)))
    stats = _stats(db, [c.id for c in codes])
    return [_out(db, c, stats) for c in codes]


@router.post("/admin/discounts", response_model=CodeOut, status_code=status.HTTP_201_CREATED)
def create_code(body: CodeIn, request: Request, ctx: AuthContext = Depends(require_permission("finance:manage")), db: Session = Depends(get_db)) -> CodeOut:
    code = discounts.normalise(body.code)
    if not discounts.CODE.match(code):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Use 3 to 24 letters, digits or dashes, starting with a letter or digit.")
    top = discounts.max_percent(body.applies_to)
    if body.percent > top:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("Lesson codes can take at most {n}% off: Lisan pays the discount from its share, so tutors still get their full share.", n=top)
                            if body.applies_to != "membership" else tx("Membership codes can take at most {n}% off.", n=top))
    starts, ends = _utc(body.starts_at), _utc(body.ends_at)
    if starts and ends and ends <= starts:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The end must be after the start.")
    if db.scalar(select(DiscountCode.id).where(DiscountCode.code == code)):
        raise HTTPException(status.HTTP_409_CONFLICT, "This code already exists. Choose another.")
    c = DiscountCode(code=code, percent=body.percent, applies_to=body.applies_to, max_uses=body.max_uses, starts_at=starts, ends_at=ends,
                     note=body.note.strip(), created_by=ctx.user.id)
    db.add(c)
    db.flush()
    audit.record(db, "discount.created", actor_user_id=ctx.user.id, target_type="discount_code", target_id=c.id, request=request,
                 details={"code": code, "percent": body.percent, "applies_to": body.applies_to})
    db.commit()
    return _out(db, c)


@router.patch("/admin/discounts/{code_id}", response_model=CodeOut)
def edit_code(code_id: str, body: CodeEdit, request: Request, ctx: AuthContext = Depends(require_permission("finance:manage")),
              db: Session = Depends(get_db)) -> CodeOut:
    c = db.get(DiscountCode, code_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Discount code not found.")
    changed = body.model_dump(exclude_unset=True)
    if "active" in changed and body.active is not None:
        c.active = body.active
    if "max_uses" in changed:
        c.max_uses = body.max_uses
    if "ends_at" in changed:
        ends = _utc(body.ends_at)
        if ends and c.starts_at and ends <= as_utc(c.starts_at):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The end must be after the start.")
        c.ends_at = ends
    if "note" in changed and body.note is not None:
        c.note = body.note.strip()
    audit.record(db, "discount.changed", actor_user_id=ctx.user.id, target_type="discount_code", target_id=c.id, request=request,
                 details={k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in changed.items()})
    db.commit()
    return _out(db, c)
