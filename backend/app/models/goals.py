"""Weekly learning goals and streak freezes."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class LearningGoal(IdMixin, Base):
    """One weekly goal per learner (Monday to Sunday in their own time zone)."""

    __tablename__ = "learning_goals"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)  # days | words | exercises
    target: Mapped[int] = mapped_column(Integer, nullable=False)
    set_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))  # the learner, or a parent
    nudged_week: Mapped[str | None] = mapped_column(String(10))   # e.g. 2026-12-28 (the Monday): mid-week nudge sent
    reached_week: Mapped[str | None] = mapped_column(String(10))  # the week the "goal reached" notice was sent
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class StreakFreeze(IdMixin, Base):
    """A missed day the learner covered with their monthly streak freeze: it keeps the streak going."""

    __tablename__ = "streak_freezes"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_streak_freezes_day"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)  # the learner's own date that was covered
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
