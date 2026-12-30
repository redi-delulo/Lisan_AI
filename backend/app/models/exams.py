"""Exam preparation (master prompt module 4): question bank, quizzes and mock exams, attempts.

Rules:
- Only questions a reviewer approved can be used in a published assessment.
- Correct answers never leave the server before an attempt is submitted.
- Marking happens on the server; time limits are enforced on the server.
- A question that has been used in an attempt or a published assessment is locked:
  retire it and write a new one instead of changing past results.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin, utcnow

QUESTION_KINDS = ("single_choice", "true_false", "short_answer")


class Question(IdMixin, TimestampMixin, Base):
    __tablename__ = "questions"
    __table_args__ = (Index("ix_questions_gs_status", "grade_subject_id", "review_status"),)

    grade_subject_id: Mapped[str] = mapped_column(ForeignKey("grade_subjects.id", ondelete="RESTRICT"), nullable=False)
    chapter_id: Mapped[str | None] = mapped_column(ForeignKey("chapters.id", ondelete="SET NULL"), index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    stem: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)  # single_choice only
    # single_choice: {"index": n}; true_false: {"value": bool}; short_answer: {"accepted": [..]}
    answer: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(8), default="medium", nullable=False)  # easy | medium | hard
    origin: Mapped[str] = mapped_column(String(16), default="teacher", nullable=False)  # teacher | ai_draft
    source_page: Mapped[int | None] = mapped_column(Integer)  # textbook page an AI draft was based on
    review_status: Mapped[str] = mapped_column(String(16), default="draft", nullable=False)  # draft | in_review | approved | needs_changes | retired
    review_comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class Assessment(IdMixin, TimestampMixin, Base):
    __tablename__ = "assessments"

    grade_subject_id: Mapped[str] = mapped_column(ForeignKey("grade_subjects.id", ondelete="RESTRICT"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), default="quiz", nullable=False)  # quiz | mock_exam
    instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    time_limit_minutes: Mapped[int | None] = mapped_column(Integer)
    pass_percent: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    show_answers_after: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="draft", nullable=False)  # draft | published | archived
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    published_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AssessmentQuestion(IdMixin, Base):
    __tablename__ = "assessment_questions"
    __table_args__ = (UniqueConstraint("assessment_id", "question_id", name="uq_assessment_questions_pair"),)

    assessment_id: Mapped[str] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True, nullable=False)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id", ondelete="RESTRICT"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    points: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class Attempt(IdMixin, Base):
    __tablename__ = "attempts"
    __table_args__ = (Index("ix_attempts_user_started", "user_id", "started_at"), Index("ix_attempts_started", "started_at"))

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)  # assessment | chapter_practice
    assessment_id: Mapped[str | None] = mapped_column(ForeignKey("assessments.id", ondelete="SET NULL"), index=True)
    chapter_id: Mapped[str | None] = mapped_column(ForeignKey("chapters.id", ondelete="SET NULL"))
    grade_subject_id: Mapped[str] = mapped_column(ForeignKey("grade_subjects.id", ondelete="RESTRICT"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    # Ordered snapshot: [{"question_id": .., "points": n}]
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="in_progress", nullable=False)  # in_progress | submitted | expired
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[int | None] = mapped_column(Integer)
    max_score: Mapped[int] = mapped_column(Integer, nullable=False)


class AttemptAnswer(IdMixin, Base):
    __tablename__ = "attempt_answers"
    __table_args__ = (UniqueConstraint("attempt_id", "question_id", name="uq_attempt_answers_pair"),)

    attempt_id: Mapped[str] = mapped_column(ForeignKey("attempts.id", ondelete="CASCADE"), index=True, nullable=False)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id", ondelete="RESTRICT"), nullable=False)
    response: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    is_correct: Mapped[bool | None] = mapped_column(Boolean)
    points_awarded: Mapped[int | None] = mapped_column(Integer)
    answered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
