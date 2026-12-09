"""Students, guardians and parental controls (master prompt §6–7)."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class StudentProfile(IdMixin, TimestampMixin, Base):
    __tablename__ = "student_profiles"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    grade_level: Mapped[int | None] = mapped_column(Integer)  # 1–12, optional


class ParentChildLink(IdMixin, TimestampMixin, Base):
    """A guardian's verified relationship to a child account.

    status: pending (invite sent, not yet accepted) | active | revoked
    consent_method: parent_created (the guardian created the account) | guardian_invite
    """

    __tablename__ = "parent_child_links"
    __table_args__ = (
        UniqueConstraint("parent_user_id", "child_user_id", name="uq_parent_child_links_pair"),
        Index("ix_parent_child_links_child_status", "child_user_id", "status"),
    )

    parent_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    child_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    consent_method: Mapped[str] = mapped_column(String(24), nullable=False)
    # For pending invites: the address the invite was sent to, and the hashed one-time token.
    invite_email: Mapped[str | None] = mapped_column(String(254))
    invite_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    invite_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ParentControls(IdMixin, TimestampMixin, Base):
    """Per-child settings. Enforced on the backend for every child request."""

    __tablename__ = "parent_controls"

    child_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    ai_chat_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    daily_ai_messages: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    # Allowed learning hours in the child's time zone, "HH:MM". Null = any time.
    allowed_start: Mapped[str | None] = mapped_column(String(5))
    allowed_end: Mapped[str | None] = mapped_column(String(5))
    # Used by the tutor marketplace (Phase 7) and payments (Phase 8).
    require_tutor_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_booking_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
