"""Invite a friend: when the friend's first paid lesson is done, both get a personal discount code.

Rules:
- Adults get an invite code (students 18+, parents, tutors). Children can't invite and aren't counted as invited.
- A friend counts when they sign up with the code (?ref= on the sign-up page). Wrong codes are ignored, never an error.
- The reward comes once, after the friend's first paid lesson (or package lesson) is marked done: the payment is real and
  the lesson happened. For a parent, a lesson they paid for their child counts.
- Each reward is a personal code (only that person can use it): 10% off one lesson or package, valid for 90 days.
  Lisan pays it from its share, like other lesson codes.
- At most 20 rewards a year for the person who invites; after that only the friend gets a code.
"""
from __future__ import annotations

import secrets
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import utcnow
from app.models.marketplace import Booking, LessonPackage, Referral, ReferralCode
from app.models.payments import DiscountCode, Payment
from app.models.user import User
from app.services import family
from app.services.notices import notify

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I, easy to read aloud
REWARD_PERCENT = 10
REWARD_DAYS = 90
MAX_REWARDS_A_YEAR = 20


def _random(n: int) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(n))


def code_for(db: Session, user: User) -> ReferralCode:
    """The person's invite code, made the first time they ask for it."""
    rc = db.scalar(select(ReferralCode).where(ReferralCode.user_id == user.id))
    if rc is None:
        while True:
            code = _random(8)
            if db.scalar(select(ReferralCode.id).where(ReferralCode.code == code)) is None:
                break
        rc = ReferralCode(user_id=user.id, code=code)
        db.add(rc)
        db.flush()
    return rc


def attach(db: Session, new_user: User, code: str | None) -> bool:
    """At sign-up: link the new person to whoever invited them. Returns True if linked."""
    if not code or not code.strip() or family.is_minor(db, new_user.id):
        return False
    rc = db.scalar(select(ReferralCode).where(ReferralCode.code == code.strip().upper()))
    if rc is None or rc.user_id == new_user.id:
        return False
    referrer = db.get(User, rc.user_id)
    if referrer is None or not referrer.is_active:
        return False
    db.add(Referral(referrer_user_id=rc.user_id, referred_user_id=new_user.id))
    db.flush()
    return True


def _payer(db: Session, b: Booking) -> str | None:
    if b.package_id:
        pk = db.get(LessonPackage, b.package_id)
        return pk.payer_user_id if pk else None
    p = db.scalar(select(Payment).where(Payment.booking_id == b.id, Payment.status == "paid", Payment.amount_cents > 0))
    return p.payer_user_id if p else None


def _reward_code(db: Session, owner: User) -> DiscountCode:
    while True:
        code = f"THANKS-{_random(6)}"
        if db.scalar(select(DiscountCode.id).where(DiscountCode.code == code)) is None:
            break
    c = DiscountCode(code=code, percent=REWARD_PERCENT, applies_to="lessons", max_uses=1, ends_at=utcnow() + timedelta(days=REWARD_DAYS),
                     note="Referral reward", owner_user_id=owner.id)
    db.add(c)
    db.flush()
    return c


def reward_if_due(db: Session, booking: Booking) -> int:
    """Call after a lesson is marked done (and committed). Gives the rewards once. Returns how many codes were made."""
    payer_id = _payer(db, booking)
    if payer_id is None:
        return 0
    ref = db.scalar(select(Referral).where(Referral.referred_user_id == payer_id, Referral.rewarded_at.is_(None)).with_for_update())
    if ref is None:
        return 0
    friend, inviter = db.get(User, ref.referred_user_id), db.get(User, ref.referrer_user_id)
    ref.rewarded_at = utcnow()
    made = 0
    until = f"{utcnow() + timedelta(days=REWARD_DAYS):%Y-%m-%d}"
    friend_code = _reward_code(db, friend) if friend and friend.is_active else None
    year = utcnow() - timedelta(days=365)
    recent = db.scalar(select(func.count(Referral.id)).where(Referral.referrer_user_id == ref.referrer_user_id, Referral.rewarded_at >= year)) or 0
    inviter_code = _reward_code(db, inviter) if inviter and inviter.is_active and recent < MAX_REWARDS_A_YEAR else None  # the count does not include this one yet
    db.commit()
    name = (friend.profile.full_name.split() or [""])[0] if friend and friend.profile else ""
    if friend_code:
        made += 1
        notify(db, friend, "referral.reward_new", code=friend_code.code, n=REWARD_PERCENT, date=until)
    if inviter_code:
        made += 1
        notify(db, inviter, "referral.reward_inviter", name=name, code=inviter_code.code, n=REWARD_PERCENT, date=until)
    return made
