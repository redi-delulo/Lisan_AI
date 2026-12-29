"""Payments for tutor lessons (master prompt: 25 % platform / 75 % tutor), tutor payouts and refunds.

Money is stored in minor units (santim for ETB: 1 Birr = 100 santim) to avoid rounding errors.
A payment is only marked paid after the provider's verify API confirms the amount and currency.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class Payment(IdMixin, TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (Index("ix_payments_paid_at", "paid_at"),)

    purpose: Mapped[str] = mapped_column(String(16), default="lesson", server_default="lesson", nullable=False)  # lesson | membership | package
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
