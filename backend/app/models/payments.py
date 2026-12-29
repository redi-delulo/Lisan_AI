"""Payments for tutor lessons (master prompt: 25 % platform / 75 % tutor), tutor payouts and refunds.

Money is stored in minor units (santim for ETB: 1 Birr = 100 santim) to avoid rounding errors.
A payment is only marked paid after the provider's verify API confirms the amount and currency.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class Payment(IdMixin, TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (Index("ix_payments_paid_at", "paid_at"),)

    purpose: Mapped[str] = mapped_column(String(16), default="lesson", server_default="lesson", nullable=False)  # lesson | membership | package | gift
    package_id: Mapped[str | None] = mapped_column(ForeignKey("lesson_packages.id", ondelete="RESTRICT"), index=True)
    booking_id: Mapped[str | None] = mapped_column(ForeignKey("bookings.id", ondelete="RESTRICT"), index=True)
    subscription_id: Mapped[str | None] = mapped_column(ForeignKey("subscriptions.id", ondelete="RESTRICT"), index=True)
    payer_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    provider: Mapped[str] = mapped_column(String(16), nullable=False)  # chapa
    tx_ref: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    platform_fee_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    tutor_amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    # initiated | paid | failed | refund_pending | refunded
    status: Mapped[str] = mapped_column(String(16), default="initiated", nullable=False)
    checkout_url: Mapped[str | None] = mapped_column(String(500))
    provider_reference: Mapped[str | None] = mapped_column(String(128))
    failure_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refund_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # Part refund (unused lessons of a package): how much to give back. None = the whole amount.
    refund_cents: Mapped[int | None] = mapped_column(Integer)
    refund_reference: Mapped[str | None] = mapped_column(String(128))
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refunded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # A discount code used for this payment: amount_cents is what was paid, discount_cents what was taken off.
    # For lessons Lisan pays the discount from its share: tutor_amount_cents is still worked out from the full price.
    discount_code_id: Mapped[str | None] = mapped_column(ForeignKey("discount_codes.id", ondelete="RESTRICT"), index=True)
    discount_cents: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    # A gift card: for purpose "gift" the card being bought; for lessons and packages, the card that paid gift_cents of the price
    # (amount_cents is then only what was paid with Chapa). gift_returned_cents went back onto the card after a refund.
    gift_card_id: Mapped[str | None] = mapped_column(ForeignKey("gift_cards.id", ondelete="RESTRICT"), index=True)
    gift_cents: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    gift_returned_cents: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)


class GiftCard(IdMixin, TimestampMixin, Base):
    """A gift of lesson money (Birr) bought for someone else. The receiver claims the code; it then pays for their lessons
    or packages (or their child's) until it is used up or a year has passed. The balance is worked out from payments."""

    __tablename__ = "gift_cards"

    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    buyer_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    owner_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)  # who claimed it
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="ETB", nullable=False)
    recipient_name: Mapped[str] = mapped_column(String(100), nullable=False)
    recipient_email: Mapped[str | None] = mapped_column(String(320))
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="awaiting_payment", nullable=False)  # awaiting_payment | active | cancelled
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DiscountCode(IdMixin, TimestampMixin, Base):
    """A code like WELCOME20 that takes a percentage off a payment. Each person can use a code once."""

    __tablename__ = "discount_codes"

    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)  # upper case
    percent: Mapped[int] = mapped_column(Integer, nullable=False)
    applies_to: Mapped[str] = mapped_column(String(12), nullable=False)  # lessons (lessons and packages) | membership | all
    max_uses: Mapped[int | None] = mapped_column(Integer)  # None = no limit
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)  # for staff only
    # A personal code (referral rewards): only this person can use it.
    owner_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class PayoutAccount(IdMixin, TimestampMixin, Base):
    """Where a tutor wants to be paid. The full account number is encrypted at rest."""

    __tablename__ = "payout_accounts"

    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="CASCADE"), unique=True, nullable=False)
    method: Mapped[str] = mapped_column(String(16), nullable=False)  # bank | telebirr
    bank_name: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    account_name: Mapped[str] = mapped_column(String(150), nullable=False)
    account_number_enc: Mapped[str] = mapped_column(Text, nullable=False)
    account_last4: Mapped[str] = mapped_column(String(4), nullable=False)


class Payout(IdMixin, TimestampMixin, Base):
    __tablename__ = "payouts"

    tutor_profile_id: Mapped[str] = mapped_column(ForeignKey("tutor_profiles.id", ondelete="RESTRICT"), index=True, nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="requested", nullable=False)  # requested | paid | rejected
    # Snapshot of where the money was sent (the full number stays encrypted on the account).
    method: Mapped[str] = mapped_column(String(16), nullable=False)
    bank_name: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    account_name: Mapped[str] = mapped_column(String(150), nullable=False)
    account_last4: Mapped[str] = mapped_column(String(4), nullable=False)
    account_number_enc: Mapped[str] = mapped_column(Text, nullable=False)
    reference: Mapped[str | None] = mapped_column(String(128))
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    processed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
