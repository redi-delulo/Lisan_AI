"""Money rules: the 25/75 split, settling a payment after provider verification, refunds, tutor earnings."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.base import utcnow
from app.membership.service import activate
from app.models.marketplace import Booking
from app.models.membership import Subscription
from app.models.payments import Payment, Payout
from app.payments.providers import PaymentProvider, Verification


def split(amount_cents: int) -> tuple[int, int]:
    """Returns (platform_fee, tutor_amount). The fee is rounded to the nearest santim; the tutor gets the rest."""
    fee = (amount_cents * get_settings().platform_fee_percent + 50) // 100
    return fee, amount_cents - fee


def paid_payment(db: Session, booking_id: str) -> Payment | None:
    return db.scalar(select(Payment).where(Payment.booking_id == booking_id, Payment.status.in_(("paid", "refund_pending", "refunded"))))


def apply_verification(db: Session, p: Payment, v: Verification) -> bool:
    """Update a payment from the provider's verify answer. Idempotent. Returns True if it became paid now."""
    if p.status != "initiated":
        return False
    if v.status == "success":
        if v.amount_cents != p.amount_cents or (v.currency or "").upper() != p.currency:
            p.status, p.failure_reason = "failed", f"Amount or currency did not match (got {v.amount_cents} {v.currency})."
            return False
        if p.purpose == "membership":
            sub = db.get(Subscription, p.subscription_id) if p.subscription_id else None
            p.paid_at, p.provider_reference = utcnow(), v.reference
            if sub is None or sub.status != "pending":
                p.status, p.refund_reason = "refund_pending", "Duplicate or unknown membership payment."
                return False
            p.status = "paid"
            activate(db, sub)
            return True
        b = db.get(Booking, p.booking_id) if p.booking_id else None
        if b is not None and paid_payment(db, b.id) is not None:
            # Paid twice for one lesson: keep this one as a refund for finance to return.
            p.status, p.paid_at, p.provider_reference = "refund_pending", utcnow(), v.reference
            p.refund_reason = "Duplicate payment for the same lesson."
            return False
        p.status, p.paid_at, p.provider_reference = "paid", utcnow(), v.reference
        if b is not None:
            if b.status == "accepted":
                b.payment_status = "paid"
            else:
                # Lesson was cancelled or expired while the student was paying: give the money back.
                p.status, p.refund_reason = "refund_pending", "The lesson was no longer active when the payment arrived."
                b.payment_status = "refund_pending"
                return False
        return True
    if v.status == "failed":
        p.status, p.failure_reason = "failed", "The payment failed or was cancelled."
    return False


def settle(db: Session, provider: PaymentProvider, p: Payment) -> bool:
    return apply_verification(db, p, provider.verify(p.tx_ref))


def start_refund(db: Session, booking: Booking, reason: str) -> bool:
    """Mark a paid lesson for a full refund (finance completes it in the provider dashboard)."""
    p = db.scalar(select(Payment).where(Payment.booking_id == booking.id, Payment.status == "paid"))
    if p is None:
        return False
    p.status, p.refund_reason = "refund_pending", reason
    booking.payment_status = "refund_pending"
    return True


@dataclass
class Earnings:
    pending_cents: int      # paid, lesson not finished yet
    available_cents: int    # earned and not yet requested
    requested_cents: int    # payout requested, not sent yet
    paid_out_cents: int


def earnings(db: Session, tutor_profile_id: str) -> Earnings:
    rows = db.execute(select(Booking.status, func.coalesce(func.sum(Payment.tutor_amount_cents), 0))
                      .join(Payment, Payment.booking_id == Booking.id)
                      .where(Booking.tutor_profile_id == tutor_profile_id, Payment.status == "paid")
                      .group_by(Booking.status)).all()
    pending = sum(int(v) for s, v in rows if s == "accepted")
    # Completed lessons, and late cancellations by the student (no refund), are earned.
    earned = sum(int(v) for s, v in rows if s in ("completed", "cancelled"))
    payouts = db.execute(select(Payout.status, func.coalesce(func.sum(Payout.amount_cents), 0))
                         .where(Payout.tutor_profile_id == tutor_profile_id).group_by(Payout.status)).all()
    requested = sum(int(v) for s, v in payouts if s == "requested")
    paid_out = sum(int(v) for s, v in payouts if s == "paid")
    return Earnings(pending, earned - requested - paid_out, requested, paid_out)
