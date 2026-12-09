"""Ethiopian School learning: curriculum structure, textbooks, chapters, lessons (master prompt §11–12).

Hierarchy: Curriculum → Grade → Subject (via GradeSubject) → Textbook → TextbookVersion
→ Chapter → Lesson. Subjects are assigned to grades explicitly by an administrator;
nothing is assigned automatically.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin, utcnow


class Curriculum(IdMixin, TimestampMixin, Base):
    __tablename__ = "curricula"

    key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    country: Mapped[str] = mapped_column(String(2), default="ET", nullable=False)
    version_label: Mapped[str] = mapped_column(String(64), default="", nullable=False)  # e.g. "2023 revision"
    region: Mapped[str | None] = mapped_column(String(100))  # regional variation, if any
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Grade(IdMixin, Base):
    __tablename__ = "grades"
    __table_args__ = (UniqueConstraint("curriculum_id", "number", name="uq_grades_curriculum_number"),)

    curriculum_id: Mapped[str] = mapped_column(ForeignKey("curricula.id", ondelete="CASCADE"), nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1–12
    name: Mapped[str] = mapped_column(String(64), nullable=False)


class Subject(IdMixin, Base):
    __tablename__ = "subjects"

    key: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    name_am: Mapped[str] = mapped_column(String(100), default="", nullable=False)


class GradeSubject(IdMixin, Base):
    __tablename__ = "grade_subjects"
    __table_args__ = (UniqueConstraint("grade_id", "subject_id", name="uq_grade_subjects_pair"),)

    grade_id: Mapped[str] = mapped_column(ForeignKey("grades.id", ondelete="CASCADE"), nullable=False)
    subject_id: Mapped[str] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    assigned_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class StoredFile(IdMixin, Base):
    """An uploaded file. Stored under a random key; the original name is kept only for display."""

    __tablename__ = "files"

    storage_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    scan_status: Mapped[str] = mapped_column(String(16), nullable=False)  # clean | not_scanned
    uploaded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Textbook(IdMixin, TimestampMixin, Base):
    __tablename__ = "textbooks"

    grade_subject_id: Mapped[str] = mapped_column(ForeignKey("grade_subjects.id", ondelete="RESTRICT"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    # Licence lives on the source (same gate as Siltigna content).
    source_id: Mapped[str] = mapped_column(ForeignKey("content_sources.id", ondelete="RESTRICT"), nullable=False)
    allow_student_download: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class TextbookVersion(IdMixin, TimestampMixin, Base):
    """status: processing → ready_for_review → published (→ archived) | rejected | failed"""

    __tablename__ = "textbook_versions"
    __table_args__ = (UniqueConstraint("textbook_id", "version_number", name="uq_textbook_versions_number"),)

    textbook_id: Mapped[str] = mapped_column(ForeignKey("textbooks.id", ondelete="CASCADE"), index=True, nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    file_id: Mapped[str] = mapped_column(ForeignKey("files.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="processing", nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(String(500))
    uploaded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    published_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Chapter(IdMixin, TimestampMixin, Base):
    """Proposed automatically from headings; a reviewer confirms title and page range."""

    __tablename__ = "chapters"
    __table_args__ = (UniqueConstraint("textbook_version_id", "number", name="uq_chapters_version_number"),)

    textbook_version_id: Mapped[str] = mapped_column(ForeignKey("textbook_versions.id", ondelete="CASCADE"), index=True, nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    start_page: Mapped[int | None] = mapped_column(Integer)
    end_page: Mapped[int | None] = mapped_column(Integer)
    review_status: Mapped[str] = mapped_column(String(16), default="proposed", nullable=False)  # proposed | approved | rejected
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class Lesson(IdMixin, TimestampMixin, Base):
    """A short teaching unit written by Lisan authors, attached to a chapter."""

    __tablename__ = "lessons"
    __table_args__ = (UniqueConstraint("chapter_id", "number", name="uq_lessons_chapter_number"),)

    chapter_id: Mapped[str] = mapped_column(ForeignKey("chapters.id", ondelete="CASCADE"), index=True, nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    objectives: Mapped[str] = mapped_column(Text, default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(String(16), default="draft", nullable=False)  # draft | in_review | approved | needs_changes
    review_comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class DocumentChunk(IdMixin, Base):
    """A passage of extracted textbook text with its page, used for reading and retrieval."""

    __tablename__ = "document_chunks"
    __table_args__ = (Index("ix_document_chunks_version_chapter", "textbook_version_id", "chapter_id"),)

    textbook_version_id: Mapped[str] = mapped_column(ForeignKey("textbook_versions.id", ondelete="CASCADE"), nullable=False)
    chapter_id: Mapped[str | None] = mapped_column(ForeignKey("chapters.id", ondelete="SET NULL"))
    page: Mapped[int | None] = mapped_column(Integer)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    search_text: Mapped[str] = mapped_column(Text, nullable=False)
