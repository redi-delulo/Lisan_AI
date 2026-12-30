"""Background job runs (study reminders, weekly reports), so a job that stops running or keeps failing is noticed.

`python -m app.ops.preflight` and the admin system status read this table.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class JobRun(IdMixin, Base):
    __tablename__ = "job_runs"
    __table_args__ = (Index("ix_job_runs_name_started", "name", "started_at"),)

    name: Mapped[str] = mapped_column(String(32), nullable=False)  # reminders | weekly
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ok: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # messages sent
    error: Mapped[str | None] = mapped_column(String(200))  # the error type only, never data
