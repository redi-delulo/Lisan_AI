"""Notices for the signed-in person.

- GET  /notices                 newest first (up to 50) and the unread count
- POST /notices/read            mark some ({ids}) or all ({}) as read
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.models.base import utcnow
from app.models.notice import Notice
from app.rbac.deps import AuthContext, current_auth
from app.services.notices import notice_out

router = APIRouter(tags=["notices"])


@router.get("/notices")
def my_notices(limit: int = Query(default=30, ge=1, le=50), ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(Notice).where(Notice.user_id == ctx.user.id).order_by(Notice.created_at.desc(), Notice.id.desc()).limit(limit))
    unread = db.scalar(select(func.count(Notice.id)).where(Notice.user_id == ctx.user.id, Notice.read_at.is_(None))) or 0
    return {"items": [notice_out(n) for n in rows], "unread": unread}


class ReadIn(StrictModel):
    ids: list[str] | None = Field(default=None, max_length=100)


@router.post("/notices/read")
def mark_read(body: ReadIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    q = update(Notice).where(Notice.user_id == ctx.user.id, Notice.read_at.is_(None))
    if body.ids is not None:
        q = q.where(Notice.id.in_(body.ids))
    db.execute(q.values(read_at=utcnow()))
    db.commit()
    unread = db.scalar(select(func.count(Notice.id)).where(Notice.user_id == ctx.user.id, Notice.read_at.is_(None))) or 0
    return {"unread": unread}
