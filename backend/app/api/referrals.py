"""Invite friends: your code and link, who you invited, and your reward codes."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.models.base import as_utc, utcnow
from app.models.marketplace import Referral
from app.models.payments import DiscountCode, Payment
from app.payments.discounts import USED
from app.rbac.deps import AuthContext, current_auth
from app.services import family, referrals

router = APIRouter(tags=["referrals"])


class RewardCode(BaseModel):
    code: str
    percent: int
    ends_at: datetime | None
    used: bool
    expired: bool


class ReferralsOut(BaseModel):
    code: str
    link: str
    invited: int          # signed up with your code
    rewarded: int         # had their first paid lesson
    reward_percent: int
    rewards: list[RewardCode]   # your personal codes


@router.get("/referrals/me", response_model=ReferralsOut)
def my_referrals(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> ReferralsOut:
    if family.is_minor(db, ctx.user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Inviting friends is for adults.")
    rc = referrals.code_for(db, ctx.user)
    db.commit()
    invited = db.scalar(select(func.count(Referral.id)).where(Referral.referrer_user_id == ctx.user.id)) or 0
    rewarded = db.scalar(select(func.count(Referral.id)).where(Referral.referrer_user_id == ctx.user.id, Referral.rewarded_at.is_not(None))) or 0
    now = utcnow()
    out = []
    for c in db.scalars(select(DiscountCode).where(DiscountCode.owner_user_id == ctx.user.id).order_by(DiscountCode.created_at.desc()).limit(50)):
        used = db.scalar(select(Payment.id).where(Payment.discount_code_id == c.id, Payment.status.in_(USED)).limit(1)) is not None
        out.append(RewardCode(code=c.code, percent=c.percent, ends_at=as_utc(c.ends_at) if c.ends_at else None, used=used,
                              expired=bool(c.ends_at and as_utc(c.ends_at) <= now)))
    return ReferralsOut(code=rc.code, link=f"{get_settings().web_base_url.rstrip('/')}/signup?ref={rc.code}", invited=int(invited), rewarded=int(rewarded),
                        reward_percent=referrals.REWARD_PERCENT, rewards=out)
