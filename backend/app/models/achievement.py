"""Badges a learner has earned. Stored once earned, so deleting old chats never takes a badge away."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class UserBadge(IdMixin, Base):
    __tablename__ = "user_badges"
    __table_args__ = (UniqueConstraint("user_id", "badge_key", name="uq_user_badges_user_badge"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    badge_key: Mapped[str] = mapped_column(String(32), nullable=False)
    earned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)  # when the learner actually did it
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class OfflineStudyDay(IdMixin, Base):
    """A day the learner studied saved lessons or word cards in the app without internet.

    The app sends these when it is back online. They count for the learning streak only (not for other
    badges), at most one per day, and only for recent days (see app.api.reports.offline_days).
    """

    __tablename__ = "offline_study_days"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_offline_study_days_user_day"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)  # the learner's own calendar day
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
