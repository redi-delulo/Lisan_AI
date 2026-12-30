"""Word review cards: words a learner saved, shown again for review at growing intervals (spaced repetition)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class ReviewCard(IdMixin, Base):
    __tablename__ = "review_cards"
    __table_args__ = (
        UniqueConstraint("user_id", "language", "front_key", name="uq_review_cards_word"),
        Index("ix_review_cards_due", "user_id", "due_at"),
    )

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False)  # en | ar | am | silt
    source: Mapped[str] = mapped_column(String(16), nullable=False)  # vocabulary | siltigna | own
    siltigna_entry_id: Mapped[str | None] = mapped_column(ForeignKey("siltigna_entries.id", ondelete="SET NULL"))
    front: Mapped[str] = mapped_column(String(120), nullable=False)
    front_key: Mapped[str] = mapped_column(String(120), nullable=False)  # front, trimmed and lower-cased: one card per word
    back: Mapped[str] = mapped_column(String(300), nullable=False)
    example: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # SM-2 scheduling
    ease: Mapped[float] = mapped_column(Float, default=2.5, nullable=False)
    interval_days: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # correct reviews in a row
    lapses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
