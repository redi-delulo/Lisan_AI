"""Certificates a learner earns from real results on Lisan. Nothing is given away for free:

- mock_exam: a published mock exam, submitted (not expired) with a score at or above its pass mark
- streak:    a learning streak of 30, 100 or 365 days in a row (the longest streak counts)

Each certificate is stored once, with a random code. Anyone with the code can check it at /verify/<code>.
That page shows the first name only, what it was for, and the date. A child's certificate is printed with the
first name only too. Certificates are made when the learner opens their certificates list, so nothing runs in
the background. Staff can take one back (revoked_at) if it turns out a result was not real.
"""
from __future__ import annotations

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import as_utc, utcnow
from app.models.exams import Assessment, Attempt
from app.models.marketplace import Certificate
from app.models.school import Grade, GradeSubject, Subject
from app.models.user import User
from app.reports.achievements import achievements
from app.services import family

STREAKS = (30, 100, 365)
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I


def _code() -> str:
    raw = "".join(secrets.choice(_ALPHABET) for _ in range(12))
    return f"{raw[:4]}-{raw[4:8]}-{raw[8:]}"


def holder_name(db: Session, user: User) -> str:
    name = (user.profile.full_name if user.profile else "").strip()
    if not name:
        return "Learner"
    return name.split()[0] if family.is_minor(db, user.id) else name


def first_name(c: Certificate) -> str:
    return (c.holder_name.split() or ["Learner"])[0]


def _subject_label(db: Session, gs_id: str) -> str:
    row = db.execute(select(Grade.number, Subject.name).join(GradeSubject, GradeSubject.grade_id == Grade.id)
                     .join(Subject, Subject.id == GradeSubject.subject_id).where(GradeSubject.id == gs_id)).first()
    return f"Grade {row.number} {row.name}" if row else ""


def earn(db: Session, user: User) -> list[Certificate]:
    """Record any certificate the learner has earned and does not have yet. Returns all of theirs, newest first."""
    have = {(c.kind, c.subject_key) for c in db.scalars(select(Certificate).where(Certificate.user_id == user.id))}
    name = holder_name(db, user)
    new: list[Certificate] = []
    passed = db.execute(select(Attempt, Assessment).join(Assessment, Assessment.id == Attempt.assessment_id).where(
        Attempt.user_id == user.id, Attempt.mode == "assessment", Attempt.status == "submitted", Attempt.score.is_not(None),
        Assessment.kind == "mock_exam").order_by(Attempt.submitted_at)).all()
    for at, a in passed:
        if not at.max_score or at.score * 100 < a.pass_percent * at.max_score or ("mock_exam", a.id) in have:
            continue
        have.add(("mock_exam", a.id))
        pct = round(at.score * 100 / at.max_score)
        sub = _subject_label(db, a.grade_subject_id)
        new.append(Certificate(user_id=user.id, code=_code(), kind="mock_exam", subject_key=a.id, title=a.title[:255],
                               detail=(f"{sub} · {pct}%" if sub else f"{pct}%"), holder_name=name,
                               issued_at=as_utc(at.submitted_at) if at.submitted_at else utcnow()))
    longest = achievements(db, user.id).longest_streak
    for n in STREAKS:
        if longest >= n and ("streak", str(n)) not in have:
            new.append(Certificate(user_id=user.id, code=_code(), kind="streak", subject_key=str(n), title=f"{n}-day learning streak",
                                   detail="", holder_name=name))
    if new:
        db.add_all(new)
        db.commit()
    return list(db.scalars(select(Certificate).where(Certificate.user_id == user.id).order_by(Certificate.issued_at.desc())))
