"""Phone notifications for the signed-in person (see app.services.push).

- GET    /push/status     {available}: False until Firebase is set up on the server
- POST   /push/devices    {token, platform, lang}: this phone gets pushes while this sign-in lasts
- POST   /push/devices/remove {token}: this phone gets no more pushes
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.base import utcnow
from app.models.push import PushDevice
from app.rbac.deps import AuthContext, current_auth
from app.services import push

router = APIRouter(tags=["push"])
MAX_PHONES = 5


@router.get("/push/status")
def push_status(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    phones = db.scalars(select(PushDevice.platform).where(PushDevice.user_id == ctx.user.id)).all()
    return {"available": push.available(), "phones": len(phones)}


class DeviceIn(StrictModel):
    token: str = Field(min_length=20, max_length=512, pattern=r"^[A-Za-z0-9_\-:.]+$")
    platform: Literal["android", "ios"]
    lang: Literal["en", "am", "ar"] = "en"


class DeviceOut(StrictModel):
    token: str = Field(min_length=1, max_length=512)


@router.post("/push/devices")
def register_phone(body: DeviceIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    if not push.available():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Phone notifications are not available yet.")
    if not limiter.hit(f"push-register:{ctx.user.id}", 30, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Please try again later.")
    device = db.scalar(select(PushDevice).where(PushDevice.token == body.token).with_for_update())
    now = utcnow()
    if device is None:
        device = PushDevice(token=body.token, user_id=ctx.user.id, session_id=ctx.session.id, platform=body.platform, created_at=now)
        db.add(device)
    # The same phone signed in to another account: it now belongs to this sign-in only.
    device.user_id, device.session_id, device.platform, device.lang, device.updated_at = ctx.user.id, ctx.session.id, body.platform, body.lang, now
    db.flush()
    # At most MAX_PHONES per person: the phones not seen for longest are dropped.
    extra = db.scalars(select(PushDevice.id).where(PushDevice.user_id == ctx.user.id).order_by(PushDevice.updated_at.desc(), PushDevice.id).offset(MAX_PHONES)).all()
    if extra:
        db.execute(delete(PushDevice).where(PushDevice.id.in_(extra)))
    db.commit()
    return {"ok": True}


@router.post("/push/devices/remove")
def remove_phone(body: DeviceOut, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    db.execute(delete(PushDevice).where(PushDevice.token == body.token, PushDevice.user_id == ctx.user.id))
    db.commit()
    return {"ok": True}
