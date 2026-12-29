"""Discount codes: checking a code and working out the price at checkout.

Rules:
- A code is upper-case letters, digits and dashes. People can type it in any case.
- A code works for lessons (single lessons, group lessons and packages), for membership plans, or for all.
- For lessons Lisan pays the discount out of its own 25%, so a lesson code takes at most 25% off and the
  tutor's share does not change. Membership codes can take up to 90% off.
- Each person can use a code once. A personal code (a referral reward) works only for its owner. A code can also have a total number of uses and start and end dates.
- A use counts once the payment is made. Payments still open don't count, so a few people paying at the
  same moment can go past the limit by a little; finance sees every use.
"""
from __future__ import annotations

import re
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.rate_limit import limiter
from app.i18n import tx
from app.models.base import as_utc, utcnow
from app.models.payments import DiscountCode, Payment

Purpose = Literal["lesson", "package", "membership"]
CODE = re.compile(r"^[A-Z0-9][A-Z0-9-]{2,23}$")
LESSON_MAX = 25
MEMBERSHIP_MAX = 90
USED = ("paid", "refund_pending", "refunded")


def normalise(code: str) -> str:
    return code.strip().upper()


def max_percent(applies_to: str) -> int:
    return MEMBERSHIP_MAX if applies_to == "membership" else LESSON_MAX


def uses(db: Session, code_id: str) -> int:
    return int(db.scalar(select(func.count(Payment.id)).where(Payment.discount_code_id == code_id, Payment.status.in_(USED))) or 0)


def find(db: Session, user_id: str, code: str, purpose: Purpose) -> DiscountCode:
    """The usable code, or an error that says why it can't be used."""
    if not limiter.hit(f"discount:{user_id}", 20, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Please try again later.")
    c = db.scalar(select(DiscountCode).where(DiscountCode.code == normalise(code)))
    now = utcnow()
    if c is None or not c.active or (c.starts_at and as_utc(c.starts_at) > now) or (c.owner_user_id and c.owner_user_id != user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This discount code doesn't exist or isn't active.")
    if c.ends_at and as_utc(c.ends_at) <= now:
        raise HTTPException(status.HTTP_409_CONFLICT, "This discount code has ended.")
    kind = "membership" if purpose == "membership" else "lessons"
    if c.applies_to not in (kind, "all"):
        raise HTTPException(status.HTTP_409_CONFLICT, "This code is for lessons only." if c.applies_to == "lessons" else "This code is for membership plans only.")
    if c.max_uses is not None and uses(db, c.id) >= c.max_uses:
        raise HTTPException(status.HTTP_409_CONFLICT, "This discount code has been used up.")
    if db.scalar(select(Payment.id).where(Payment.discount_code_id == c.id, Payment.payer_user_id == user_id, Payment.status.in_(USED)).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already used this discount code.")
    return c


def off(amount_cents: int, percent: int) -> int:
    """Cents taken off, rounded down to a whole Birr so prices stay simple."""
    return (amount_cents * percent // 100) // 100 * 100


def apply(db: Session, user_id: str, code: str | None, purpose: Purpose, amount_cents: int) -> tuple[DiscountCode | None, int]:
    """(code, cents off) for a checkout. No code: (None, 0)."""
    if not code or not code.strip():
        return None, 0
    c = find(db, user_id, code, purpose)
    cut = off(amount_cents, c.percent)
    if cut <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "This price is too small for a discount.")
    if amount_cents - cut < 100:
        raise HTTPException(status.HTTP_409_CONFLICT, tx("The price after the discount must be at least {n} Birr.", n=1))
    return c, cut
