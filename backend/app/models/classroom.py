"""Teacher classrooms: a teacher's class, its students and homework.

Privacy rules (enforced in app.api.classes):
- A teacher sees only students' names and their results on this class's homework: never chats, emails,
  other activity or other classes.
- A child (under 18) joins only after a linked guardian allows it.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, false, true, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class Classroom(IdMixin, Base):
    __tablename__ = "classrooms"

    teacher_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    grade_subject_id: Mapped[str | None] = mapped_column(ForeignKey("grade_subjects.id", ondelete="SET NULL"))
    join_code: Mapped[str] = mapped_column(String(8), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="active", nullable=False)  # active | archived
    # Weekly practice board for the class (first names only). Off until the teacher turns it on.
    leaderboard_on: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    # Quiz duels between classmates (first names only, no chat). Off until the teacher turns them on.
    duels_on: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ClassMember(IdMixin, Base):
    __tablename__ = "class_members"
    __table_args__ = (UniqueConstraint("class_id", "student_id", name="uq_class_members_pair"),)

    class_id: Mapped[str] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), index=True, nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    # active | pending_guardian | declined | removed | left
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))  # the guardian, for children
    # The student (adults) or guardian (children) agreed that the teacher also sees how many days they studied and
    # their practice in this class's subject (the teacher report). Memberships from before this was asked: False.
    shares_week: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    # A student (or a child's guardian) can keep the student off the class board.
    on_board: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)


class Homework(IdMixin, Base):
    __tablename__ = "homework"
    __table_args__ = (Index("ix_homework_class_created", "class_id", "created_at"),)

    class_id: Mapped[str] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # assessment | chapter_practice
    assessment_id: Mapped[str | None] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"))
    chapter_id: Mapped[str | None] = mapped_column(ForeignKey("chapters.id", ondelete="CASCADE"))
    instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ClassAnnouncement(IdMixin, Base):
    """A short note from the teacher to the whole class (students and, for children, their guardians)."""
    __tablename__ = "class_announcements"
    __table_args__ = (Index("ix_class_announcements_class_created", "class_id", "created_at"),)

    class_id: Mapped[str] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False)
    author_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Duel(IdMixin, Base):
    """Two classmates answer the same checked questions, each in their own time. No chat."""
    __tablename__ = "duels"
    __table_args__ = (Index("ix_duels_challenger", "challenger_id", "created_at"), Index("ix_duels_opponent", "opponent_id", "created_at"))

    class_id: Mapped[str] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), nullable=False)
    challenger_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    opponent_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    question_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="open", nullable=False)  # open | done | declined | expired
    winner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DuelTurn(IdMixin, Base):
    __tablename__ = "duel_turns"
    __table_args__ = (UniqueConstraint("duel_id", "user_id", name="uq_duel_turns_pair"),)

    duel_id: Mapped[str] = mapped_column(ForeignKey("duels.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    answers: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)  # [{question_id, response, correct}]
    score: Mapped[int | None] = mapped_column(Integer)
    seconds: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
