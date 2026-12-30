"""Gift cards: lesson money bought for someone else.

- An adult buys a gift of 50 to 10,000 Birr (Chapa). It becomes active when the payment arrives and lasts a year.
- The receiver claims the code (adults, or a parent for their child). Only the person who claimed it can use it.
- At checkout for a lesson or a package, the gift pays as much of the price as it can (after any discount code);
  Chapa takes the rest. If the gift covers everything, no Chapa payment is needed.
- The balance is never stored: it is the gift's amount minus what payments used (minus what came back after refunds).
  A checkout that is still open holds its part for 2 hours.
- Tutors are paid their usual share of the full price; Lisan pays it from the gift money it already holds.
"""
from __future__ import annotations

import secrets
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.i18n import tx
from app.models.base import as_utc, utcnow
from app.models.payments import GiftCard, Payment

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
HOLD = timedelta(hours=2)
LASTS = timedelta(days=365)


def new_code(db: Session) -> str:
    while True:
        code = "GIFT-" + "".join(secrets.choice(ALPHABET) for _ in range(10))
        if not db.scalar(select(GiftCard.id).where(GiftCard.code == code)):
            return code


def used(db: Session, card_id: str) -> int:
    counted = or_(Payment.status.in_(("paid", "refund_pending", "refunded")), (Payment.status == "initiated") & (Payment.created_at > utcnow() - HOLD))
    return int(db.scalar(select(func.coalesce(func.sum(Payment.gift_cents - Payment.gift_returned_cents), 0))
                         .where(Payment.gift_card_id == card_id, Payment.purpose != "gift", counted)) or 0)


def balance(db: Session, card: GiftCard) -> int:
    if card.status != "active" or (card.expires_at and as_utc(card.expires_at) <= utcnow()):
        return 0
    return max(0, card.amount_cents - used(db, card.id))


def usable(db: Session, user_id: str, code: str) -> GiftCard:
    card = db.scalar(select(GiftCard).where(GiftCard.code == code.strip().upper()))
    if card is None or card.owner_user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gift not found. Claim the gift code on your Profile first.")
    if card.expires_at and as_utc(card.expires_at) <= utcnow():
        raise HTTPException(status.HTTP_409_CONFLICT, "This gift has expired.")
    if balance(db, card) <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "This gift is used up.")
    return card


def take(db: Session, user_id: str, code: str | None, amount_cents: int) -> tuple[GiftCard | None, int]:
    """(the card, how much of amount_cents it pays). Locks the card so two checkouts can't spend the same money."""
    if not code:
        return None, 0
    card = usable(db, user_id, code)
    db.execute(select(GiftCard.id).where(GiftCard.id == card.id).with_for_update())
    return card, min(balance(db, card), amount_cents)


def returned_on_refund(p: Payment) -> None:
    """A full refund puts the gift part back on the card at once (only the Chapa part waits for finance)."""
    p.gift_returned_cents = p.gift_cents


def describe(db: Session, card: GiftCard, viewer_id: str) -> dict:
    left = balance(db, card)
    expired = bool(card.expires_at and as_utc(card.expires_at) <= utcnow())
    mine = card.owner_user_id == viewer_id
    return {"id": card.id, "code": card.code if (mine or card.buyer_user_id == viewer_id) and card.status == "active" else None,
            "amount_cents": card.amount_cents, "balance_cents": left if mine else None, "recipient_name": card.recipient_name,
            "message": card.message, "status": "expired" if expired and card.status == "active" else card.status,
            "claimed": card.owner_user_id is not None, "expires_at": as_utc(card.expires_at).isoformat() if card.expires_at else None,
            "created_at": as_utc(card.created_at).isoformat()}


def limit_text(n: int) -> str:
    return tx("A gift can be {low} to {high} Birr, in steps of 50.", low=50, high=n)
