"""Notices: short messages to one person inside Lisan (lesson updates, payments, account changes, study reminders).

The title and body are English templates with {placeholders}; the website and the app translate the template and
then fill in `params`, so a notice shows in the reader's own language. `note` is text another person wrote (a
tutor's reason, an admin's comment): it is shown as written, never translated.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class Notice(IdMixin, Base):
    __tablename__ = "notices"
    __table_args__ = (Index("ix_notices_user_created", "user_id", "created_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # lesson | payment | account | reminder
    key: Mapped[str] = mapped_column(String(48), nullable=False)  # template key, see app.services.notices.TEMPLATES
    params: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(64))  # a screen: "bookings", "family", "earnings", ...
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
