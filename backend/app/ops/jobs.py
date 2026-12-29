"""Record each run of a background job (see app.models.ops.JobRun).

    with track("reminders") as run:
        run.count = send_things()

A failure is recorded (the error type only) and raised again, so the scheduler also sees the job failed.
Only the last 200 runs of each job are kept.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import timedelta
from typing import Iterator

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.models.base import as_utc, utcnow
from app.models.ops import JobRun

KEEP = 200
# How often each job should succeed. Preflight and the system status warn when the last success is older.
EXPECTED = {"reminders": timedelta(hours=2), "weekly": timedelta(days=8), "lesson_reminders": timedelta(minutes=30)}


def expected() -> dict[str, timedelta]:
    """The jobs that should be running. Closing lesson rooms only matters when video lessons are on."""
    from app.services import calls

    return EXPECTED | ({"lesson_rooms": timedelta(minutes=30)} if calls.available() else {})


@contextmanager
def track(name: str, session_factory=SessionLocal) -> Iterator[JobRun]:
    with session_factory() as db:
        run = JobRun(name=name, started_at=utcnow())
        db.add(run)
        db.commit()
        try:
            yield run
        except BaseException as e:
            db.rollback()
            run.ok, run.finished_at, run.error = False, utcnow(), type(e).__name__[:200]
            db.add(run)
            db.commit()
            raise
        run.ok, run.finished_at = True, utcnow()
        db.add(run)
        old = db.scalars(select(JobRun.id).where(JobRun.name == name).order_by(JobRun.started_at.desc()).offset(KEEP)).all()
        if old:
            db.execute(delete(JobRun).where(JobRun.id.in_(old)))
        db.commit()


def job_status(db: Session, now=None) -> list[dict]:
    """For each job: last run, last success, and whether it is late or failing."""
    now = now or utcnow()
    out = []
    for name, every in expected().items():
        last = db.scalar(select(JobRun).where(JobRun.name == name).order_by(JobRun.started_at.desc()).limit(1))
        good = db.scalar(select(JobRun).where(JobRun.name == name, JobRun.ok.is_(True)).order_by(JobRun.started_at.desc()).limit(1))
        last_ok = as_utc(good.finished_at or good.started_at) if good else None
        if last is None:
            state = "never ran"
        elif not last.ok and last.finished_at is not None:
            state = f"last run failed ({last.error})"
        elif last_ok is None or now - last_ok > every:
            state = "late"
        else:
            state = "ok"
        out.append({"name": name, "state": state, "last_run": as_utc(last.started_at).isoformat() if last else None,
                    "last_success": last_ok.isoformat() if last_ok else None, "sent": good.count if good else None,
                    "error": last.error if last else None})
    return out
