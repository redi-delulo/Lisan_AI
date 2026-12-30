"""Buying, claiming and seeing gift cards (see app/payments/gifts.py)."""
from __future__ import annotations

import re
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.payments import PaymentOut, _out, _require, provider_dep
from app.api.schemas import StrictModel
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.base import as_utc, utcnow
from app.models.payments import GiftCard, Payment
from app.payments import gifts
from app.payments.providers import Payer, PaymentProvider, PaymentUnavailable
from app.rbac.deps import AuthContext, current_auth
from app.services import audit, family

router = APIRouter(prefix="/gifts", tags=["gifts"])

MIN_BIRR, MAX_BIRR = 50, 10000
CONTACT = re.compile(r"(https?://|www\.|\S+@\S+\.\S+|(?:\+?\d[\s-]?){8,})", re.I)


class GiftIn(StrictModel):
    amount_birr: int = Field(ge=MIN_BIRR, le=MAX_BIRR)
    recipient_name: str = Field(min_length=2, max_length=100)
    recipient_email: EmailStr | None = None
    message: str = Field(default="", max_length=200)


class ClaimIn(StrictModel):
    code: str = Field(min_length=6, max_length=24)


class GiftsOut(BaseModel):
    bought: list[dict]
    mine: list[dict]       # gifts this person claimed, with their balance
    balance_cents: int     # all usable gift money together


def _adult(db: Session, ctx: AuthContext) -> None:
    if family.is_minor(db, ctx.user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please ask your parent or guardian: gifts are for adults.")
    if ctx.user.email is None or ctx.user.email_verified_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email first.")


@router.get("", response_model=GiftsOut)
def my_gifts(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> GiftsOut:
    bought = db.scalars(select(GiftCard).where(GiftCard.buyer_user_id == ctx.user.id, GiftCard.status != "awaiting_payment").order_by(GiftCard.created_at.desc()))
    mine = list(db.scalars(select(GiftCard).where(GiftCard.owner_user_id == ctx.user.id).order_by(GiftCard.expires_at)))
    return GiftsOut(bought=[gifts.describe(db, c, ctx.user.id) for c in bought], mine=[gifts.describe(db, c, ctx.user.id) for c in mine],
                    balance_cents=sum(gifts.balance(db, c) for c in mine))


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def buy(body: GiftIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db),
        provider: PaymentProvider | None = Depends(provider_dep)) -> PaymentOut:
    _adult(db, ctx)
    if body.amount_birr % 50:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, gifts.limit_text(MAX_BIRR))
    if CONTACT.search(body.message):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Links, phone numbers and email addresses can't be put in a gift message.")
    prov = _require(provider)
    if not limiter.hit(f"gift:{ctx.user.id}", 5, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many payment attempts. Please wait a little.")
    cents = body.amount_birr * 100
    card = GiftCard(code=gifts.new_code(db), buyer_user_id=ctx.user.id, amount_cents=cents, recipient_name=body.recipient_name.strip(),
                    recipient_email=str(body.recipient_email).lower() if body.recipient_email else None, message=body.message.strip())
    db.add(card)
    db.flush()
    # The money is held for the receiver's lessons: no tutor share and no Lisan fee yet (those come when it pays for a lesson).
    p = Payment(purpose="gift", gift_card_id=card.id, payer_user_id=ctx.user.id, provider=prov.name, tx_ref=f"lisan-{secrets.token_hex(12)}",
                currency="ETB", amount_cents=cents, platform_fee_cents=0, tutor_amount_cents=0)
    db.add(p)
    db.flush()
    s = get_settings()
    names = (ctx.user.profile.full_name or "Lisan User").split()
    try:
        co = prov.initialize(tx_ref=p.tx_ref, amount_cents=cents, currency="ETB", payer=Payer(ctx.user.email, names[0], " ".join(names[1:])),  # type: ignore[arg-type]
                             callback_url=f"{s.api_base_url.rstrip('/')}/api/v1/payments/chapa/callback",
                             return_url=f"{s.web_base_url.rstrip('/')}/profile?payment={p.id}", title="Lisan Gift", description="Lesson gift")
    except PaymentUnavailable as e:
        p.status, p.failure_reason = "failed", str(e)[:500]
        card.status = "cancelled"
        db.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The payment service is not available right now. Please try again.") from None
    p.checkout_url = co.checkout_url
    audit.record(db, "gift.bought", actor_user_id=ctx.user.id, target_type="gift_card", target_id=card.id, request=request, details={"amount_cents": cents})
    db.commit()
    return _out(p)


@router.post("/claim")
def claim(body: ClaimIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    _adult(db, ctx)
    if not limiter.hit(f"gift-claim:{ctx.user.id}", 10, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Please try again later.")
    card = db.scalar(select(GiftCard).where(GiftCard.code == body.code.strip().upper()).with_for_update())
    if card is None or card.status != "active":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gift not found. Check the code and try again.")
    if card.owner_user_id is not None and card.owner_user_id != ctx.user.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "Someone already claimed this gift.")
    if card.expires_at and as_utc(card.expires_at) <= utcnow():
        raise HTTPException(status.HTTP_409_CONFLICT, "This gift has expired.")
    if card.owner_user_id is None:
        card.owner_user_id, card.claimed_at = ctx.user.id, utcnow()
        audit.record(db, "gift.claimed", actor_user_id=ctx.user.id, target_type="gift_card", target_id=card.id, request=request)
        db.commit()
    return gifts.describe(db, card, ctx.user.id)
