"""Placement test: a short adaptive test that suggests which grade to start a subject at.

Uses only questions a reviewer approved. Correct answers are never shown (the questions stay in the bank).
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class PlacementTest(IdMixin, Base):
    __tablename__ = "placement_tests"
    __table_args__ = (Index("ix_placement_tests_user_started", "user_id", "started_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject_id: Mapped[str] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    start_grade: Mapped[int] = mapped_column(Integer, nullable=False)
    current_grade: Mapped[int] = mapped_column(Integer, nullable=False)
    # [{"question_id", "grade", "correct"}]; the last item may be unanswered ("correct": null)
    items: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="in_progress", nullable=False)  # in_progress | done
    result_grade: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
