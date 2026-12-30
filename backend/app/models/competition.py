"""Competitions run by Lisan on top of the exam engine. Nothing here is invented: every competition is
created by staff, every score comes from a marked attempt, and leaderboards appear only after staff publish results."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class Competition(IdMixin, Base):
    __tablename__ = "competitions"

    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False)  # math | science | english | coding | other
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    rules: Mapped[str] = mapped_column(Text, default="", nullable=False)
    grade_min: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    grade_max: Mapped[int] = mapped_column(Integer, default=12, nullable=False)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("assessments.id", ondelete="RESTRICT"), index=True, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="draft", nullable=False)  # draft | published | cancelled
    results_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CompetitionEntry(IdMixin, Base):
    __tablename__ = "competition_entries"
    __table_args__ = (UniqueConstraint("competition_id", "user_id", name="uq_competition_entries_pair"),)

    competition_id: Mapped[str] = mapped_column(ForeignKey("competitions.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    show_name: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # adults only; children are never named
    attempt_id: Mapped[str | None] = mapped_column(ForeignKey("attempts.id", ondelete="SET NULL"))
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
