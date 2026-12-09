"""Membership plans (Free, Standard, Premium, Platinum) and paid 30-day subscriptions.

Plans are rows, so an administrator can change prices and limits without a code change.
A subscription is a one-time payment for `period_days` (Chapa has no automatic monthly billing);
paying again for the same plan extends it. Each payment keeps its own amount, so a later price
change never alters what someone already paid.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin, utcnow


class Plan(IdMixin, TimestampMixin, Base):
    __tablename__ = "plans"

    key: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)  # free | standard | premium | platinum
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    price_birr: Mapped[int] = mapped_column(Integer, nullable=False)
    period_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    ai_uses_per_day: Mapped[int] = mapped_column(Integer, nullable=False)  # AI tutor messages + practice sets + chapter questions
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    features: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Subscription(IdMixin, Base):
    __tablename__ = "subscriptions"
    __table_args__ = (Index("ix_subscriptions_user_ends", "user_id", "ends_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)  # who gets the plan
    payer_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    plan_key: Mapped[str] = mapped_column(String(32), nullable=False)
    plan_name: Mapped[str] = mapped_column(String(64), nullable=False)
    ai_uses_per_day: Mapped[int] = mapped_column(Integer, nullable=False)  # snapshot at purchase
    period_days: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)  # pending | active | cancelled
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
