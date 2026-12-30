"""Phones that get push notifications (Firebase Cloud Messaging).

One row per phone. It belongs to the sign-in session that registered it: when that session ends (sign out, "sign
out everywhere", password reset, expiry), the phone gets no more pushes and the row is removed at the next send.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class PushDevice(IdMixin, Base):
    __tablename__ = "push_devices"
    __table_args__ = (Index("ix_push_devices_user", "user_id"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    session_id: Mapped[str] = mapped_column(ForeignKey("user_sessions.id", ondelete="CASCADE"), nullable=False)
    token: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    platform: Mapped[str] = mapped_column(String(8), nullable=False)  # android | ios
    lang: Mapped[str] = mapped_column(String(8), default="en", nullable=False)  # en | am | ar: language of the push text
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
