"""Siltigna (Silt'e) learning content with licensing and linguistic review (master prompt §10)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin, utcnow

# Only these licence states allow content to be shown to students or used by the AI.
PUBLISHABLE_LICENSES = ("licensed", "public_domain", "own_content")
LICENSE_STATUSES = ("pending_permission", "licensed", "public_domain", "own_content", "rejected")
REVIEW_STATUSES = ("unreviewed", "approved", "needs_changes", "rejected")


class ContentSource(IdMixin, TimestampMixin, Base):
    """Where content came from, and whether we are allowed to use it."""

    __tablename__ = "content_sources"

    key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    author: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    publisher: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    year: Mapped[int | None] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)  # dictionary | proverbs | community
    license_status: Mapped[str] = mapped_column(String(24), default="pending_permission", nullable=False)
    license_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # e.g. "Letter from H. M. Musa dated 2027-01-10, ref LIS-001" — evidence of permission.
    permission_reference: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    license_recorded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    license_recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    file_sha256: Mapped[str | None] = mapped_column(String(64))


class SiltignaEntry(IdMixin, TimestampMixin, Base):
    __tablename__ = "siltigna_entries"
    __table_args__ = (
        UniqueConstraint("source_id", "import_key", name="uq_siltigna_entries_source_import"),
        Index("ix_siltigna_entries_status_type", "review_status", "entry_type"),
    )

    source_id: Mapped[str] = mapped_column(ForeignKey("content_sources.id", ondelete="RESTRICT"), index=True, nullable=False)
    import_key: Mapped[str] = mapped_column(String(64), nullable=False)  # stable hash for idempotent re-imports
    source_ref: Mapped[str] = mapped_column(String(64), default="", nullable=False)  # e.g. "p. 30"
    entry_type: Mapped[str] = mapped_column(String(16), nullable=False)  # word | phrase | proverb
    siltigna_text: Mapped[str] = mapped_column(Text, nullable=False)
    amharic_text: Mapped[str] = mapped_column(Text, nullable=False)
    english_text: Mapped[str | None] = mapped_column(Text)  # only filled/verified by a reviewer
    part_of_speech: Mapped[str | None] = mapped_column(String(32))
    sense: Mapped[int | None] = mapped_column(Integer)
    parent_headword: Mapped[str | None] = mapped_column(String(255))
    example_amharic: Mapped[str | None] = mapped_column(Text)
    example_siltigna: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    see_also: Mapped[str | None] = mapped_column(String(255))
    dialect: Mapped[str | None] = mapped_column(String(64))
    topic: Mapped[str | None] = mapped_column(String(16), index=True)  # see app.siltigna.prompts.TOPICS
    # Pronunciation (MP3) recorded by a reviewer; storage key, see app.siltigna.audio.
    audio_key: Mapped[str | None] = mapped_column(String(96))
    audio_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    audio_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_status: Mapped[str] = mapped_column(String(16), default="unreviewed", nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    # Normalized text (Ethiopic homophone letters folded) for search and retrieval.
    search_text: Mapped[str] = mapped_column(Text, default="", nullable=False)


class SiltignaReviewRecord(IdMixin, Base):
    """Every review decision and edit, with the before/after values (content versioning)."""

    __tablename__ = "siltigna_review_records"

    entry_id: Mapped[str] = mapped_column(ForeignKey("siltigna_entries.id", ondelete="CASCADE"), index=True, nullable=False)
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(24), nullable=False)  # approve | reject | needs_changes | edit | suggestion_accepted
    from_status: Mapped[str] = mapped_column(String(16), nullable=False)
    to_status: Mapped[str] = mapped_column(String(16), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    changes: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)  # field -> [old, new]
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SiltignaSuggestion(IdMixin, Base):
    """A correction or new entry proposed by a native speaker, waiting for a reviewer."""

    __tablename__ = "siltigna_suggestions"

    entry_id: Mapped[str | None] = mapped_column(ForeignKey("siltigna_entries.id", ondelete="CASCADE"), index=True)
    submitted_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    siltigna_text: Mapped[str | None] = mapped_column(Text)
    amharic_text: Mapped[str | None] = mapped_column(Text)
    english_text: Mapped[str | None] = mapped_column(Text)
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # Answer to a phrase request (app.siltigna.prompts), if it is one.
    prompt_key: Mapped[str | None] = mapped_column(String(32), index=True)
    topic: Mapped[str | None] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="open", nullable=False)  # open | accepted | rejected
    handled_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
