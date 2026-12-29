"""Membership plans: list, my plan and today's usage, buy/renew (for me or a linked child), admin edits."""
from __future__ import annotations

import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.payments import PaymentOut, _out, priced, provider_dep
from app.api.schemas import StrictModel
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.membership.service import active_subscription, daily_limit, used_today
from app.models.base import as_utc, utcnow
from app.models.family import ParentChildLink
from app.models.membership import Plan, Subscription
from app.models.payments import Payment
from app.models.user import User
from app.payments.providers import Payer, PaymentProvider, PaymentUnavailable
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.services import audit, family
from app.i18n import tx

router = APIRouter(tags=["membership"])


class PlanOut(BaseModel):
    key: str
    name: str
    price_birr: int
    period_days: int
    ai_uses_per_day: int
    description: str
    features: list[str]
    active: bool


def _plan_out(p: Plan) -> PlanOut:
    return PlanOut(key=p.key, name=p.name, price_birr=p.price_birr, period_days=p.period_days, ai_uses_per_day=p.ai_uses_per_day,
                   description=p.description, features=p.features, active=p.active)


@router.get("/membership/plans", response_model=list[PlanOut])
def plans(db: Session = Depends(get_db)) -> list[PlanOut]:
    return [_plan_out(p) for p in db.scalars(select(Plan).where(Plan.active.is_(True)).order_by(Plan.sort_order))]


class MemberStatus(BaseModel):
    user_id: str
    name: str
    plan_key: str
    plan_name: str
    ends_at: datetime | None
    ai_limit_today: int
    ai_used_today: int


class MyMembership(BaseModel):
    me: MemberStatus
    children: list[MemberStatus]
    can_buy_for_self: bool
    history: list[dict]


def _status_for(db: Session, user: User) -> MemberStatus:
    sub = active_subscription(db, user.id)
    limit, name = daily_limit(db, user.id)
    # A renewal may already be queued after the current period: show the last end date of this plan.
    ends = None
    if sub is not None:
        ends = max((as_utc(s.ends_at) for s in db.scalars(select(Subscription).where(
            Subscription.user_id == user.id, Subscription.plan_key == sub.plan_key, Subscription.status == "active")) if s.ends_at), default=None)
    return MemberStatus(user_id=user.id, name=user.profile.full_name, plan_key=sub.plan_key if sub else "free", plan_name=name,
                        ends_at=ends, ai_limit_today=limit, ai_used_today=used_today(db, user.id))


def _children(db: Session, parent_id: str) -> list[User]:
    links = db.scalars(select(ParentChildLink).where(ParentChildLink.parent_user_id == parent_id, ParentChildLink.status == "active"))
    return [u for u in (db.get(User, link.child_user_id) for link in links) if u is not None]


@router.get("/membership/me", response_model=MyMembership)
def my_membership(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> MyMembership:
    history = []
    for s in db.scalars(select(Subscription).where((Subscription.user_id == ctx.user.id) | (Subscription.payer_user_id == ctx.user.id),
                                                   Subscription.status == "active").order_by(Subscription.created_at.desc()).limit(20)):
        who = db.get(User, s.user_id)
        history.append({"plan_name": s.plan_name, "for": who.profile.full_name if who else "", "starts_at": as_utc(s.starts_at) if s.starts_at else None,
                        "ends_at": as_utc(s.ends_at) if s.ends_at else None})
    return MyMembership(me=_status_for(db, ctx.user), children=[_status_for(db, c) for c in _children(db, ctx.user.id)],
                        can_buy_for_self=not family.is_minor(db, ctx.user.id) and ctx.user.email is not None, history=history)


class BuyIn(StrictModel):
    plan_key: str = Field(max_length=32)
    for_user_id: str | None = None
    code: str | None = Field(default=None, max_length=24)  # a discount code


@router.post("/membership/checkout", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def buy(body: BuyIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db),
        provider: PaymentProvider | None = Depends(provider_dep)) -> PaymentOut:
    plan = db.scalar(select(Plan).where(Plan.key == body.plan_key, Plan.active.is_(True)))
    if plan is None or plan.price_birr <= 0:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Choose a paid plan.")
    beneficiary = ctx.user
    if body.for_user_id and body.for_user_id != ctx.user.id:
        family.active_link(db, ctx.user.id, body.for_user_id)  # parents may buy for their linked children
        beneficiary = db.get(User, body.for_user_id)  # type: ignore[assignment]
    if family.is_minor(db, ctx.user.id) or not ctx.user.email:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please ask your parent or guardian to buy a plan for you.")
    if ctx.user.email_verified_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email first.")
    current = active_subscription(db, beneficiary.id)
    if current is not None and current.plan_key != plan.key:
        raise HTTPException(status.HTTP_409_CONFLICT, tx("The {plan} plan is active until {date}. You can renew it now, or choose a different plan after it ends.",
                               plan=current.plan_name, date=f"{as_utc(current.ends_at):%Y-%m-%d}"))  # type: ignore[arg-type]
    if provider is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Online payment is not set up yet. Please try again later.")
    if not limiter.hit(f"checkout:{ctx.user.id}", 10, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many payment attempts. Please wait a little.")
    sub = Subscription(user_id=beneficiary.id, payer_user_id=ctx.user.id, plan_key=plan.key, plan_name=plan.name,
                       ai_uses_per_day=plan.ai_uses_per_day, period_days=plan.period_days)
    db.add(sub)
    db.flush()
    money = priced(db, ctx.user, body.code, "membership", plan.price_birr * 100, tutor_share=False)
    amount = money["amount_cents"]
    p = Payment(purpose="membership", subscription_id=sub.id, payer_user_id=ctx.user.id, provider=provider.name, tx_ref=f"lisan-{secrets.token_hex(12)}",
                currency="ETB", **money)
    db.add(p)
    db.flush()
    s = get_settings()
    names = (ctx.user.profile.full_name or "Lisan User").split()
    try:
        co = provider.initialize(tx_ref=p.tx_ref, amount_cents=amount, currency="ETB", payer=Payer(ctx.user.email, names[0], " ".join(names[1:])),
                                 callback_url=f"{s.api_base_url.rstrip('/')}/api/v1/payments/chapa/callback",
                                 return_url=f"{s.web_base_url.rstrip('/')}/pricing?payment={p.id}", title="Lisan Membership", description=f"{plan.name} plan")
    except PaymentUnavailable as e:
        p.status, p.failure_reason, sub.status = "failed", str(e)[:500], "cancelled"
        db.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The payment service is not available right now. Please try again.") from None
    p.checkout_url = co.checkout_url
    audit.record(db, "membership.checkout", actor_user_id=ctx.user.id, target_type="subscription", target_id=sub.id, request=request,
                 details={"plan": plan.key, "for": beneficiary.id, "amount_cents": amount})
    db.commit()
    return _out(p)


class PlanEdit(StrictModel):
    name: str = Field(min_length=2, max_length=64)
    price_birr: int = Field(ge=0, le=1_000_000)
    period_days: int = Field(ge=1, le=366)
    ai_uses_per_day: int = Field(ge=0, le=100_000)
    description: str = Field(default="", max_length=500)
    features: list[str] = Field(default_factory=list, max_length=12)
    active: bool = True


@router.get("/admin/membership/plans", response_model=list[PlanOut])
def admin_plans(ctx: AuthContext = Depends(require_permission("plans:manage")), db: Session = Depends(get_db)) -> list[PlanOut]:
    return [_plan_out(p) for p in db.scalars(select(Plan).order_by(Plan.sort_order))]


@router.put("/admin/membership/plans/{key}", response_model=PlanOut)
def edit_plan(key: str, body: PlanEdit, request: Request, ctx: AuthContext = Depends(require_permission("plans:manage")), db: Session = Depends(get_db)) -> PlanOut:
    p = db.scalar(select(Plan).where(Plan.key == key))
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plan not found.")
    if key == "free" and (body.price_birr != 0 or not body.active):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The Free plan must stay free and active.")
    before = {"price_birr": p.price_birr, "ai_uses_per_day": p.ai_uses_per_day, "active": p.active}
    for k, v in body.model_dump().items():
        setattr(p, k, [f.strip() for f in v if f.strip()][:12] if k == "features" else v)
    p.updated_at = utcnow()
    audit.record(db, "plan.updated", actor_user_id=ctx.user.id, target_type="plan", target_id=p.id, request=request,
                 details={"before": before, "after": {"price_birr": p.price_birr, "ai_uses_per_day": p.ai_uses_per_day, "active": p.active}})
    db.commit()
    return _plan_out(p)
