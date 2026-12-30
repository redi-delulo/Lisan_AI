"""Remind people that a tutor lesson starts soon: about an hour before, once per lesson.

    python -m app.ops.lesson_reminders      # run every 10 minutes (cron: */10 * * * *)

Only confirmed lessons (accepted and paid, or free). The tutor and an adult student get a notice (in Lisan, by
email and on their phones); for a child's lesson the parent or guardian gets it instead, as with other lesson
notices. Lessons starting in less than 10 minutes are skipped (too late to help). Safe to re-run.

It also reminds students about homework from a tutor that is due in the next 24 hours and not handed in yet
(once per homework; a child's parent gets it instead).
"""
from __future__ import annotations

import sys
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.marketplace import Booking, GroupLesson, TutorProfile
from app.models.user import User
from app.ops.jobs import track
from app.services import family
from app.services.notices import iso, notify

AHEAD = timedelta(minutes=70)   # with a 10-minute schedule, each lesson is reminded 60-70 minutes before
TOO_LATE = timedelta(minutes=10)


def first_name(u: User | None) -> str:
    name = (u.profile.full_name if u and u.profile else "").strip()
    return name.split()[0] if name else ""


def send_due(db: Session) -> int:
    now = utcnow()
    due = db.scalars(select(Booking).where(Booking.status == "accepted", Booking.payment_status.in_(("paid", "not_required")),
                                           Booking.reminded_at.is_(None), Booking.start_at > now + TOO_LATE, Booking.start_at <= now + AHEAD)
                     .order_by(Booking.start_at)).all()
    tutor_told: set[str] = set()  # group lessons: the tutor gets one reminder, not one per student
    for b in due:
        already = b.group_id is not None and (b.group_id in tutor_told or db.scalar(select(Booking.id).where(
            Booking.group_id == b.group_id, Booking.id != b.id, Booking.reminded_at.is_not(None)).limit(1)) is not None)
        b.reminded_at = now  # first, so a mail problem never sends twice
        db.commit()
        t = db.get(TutorProfile, b.tutor_profile_id)
        tutor = db.get(User, t.user_id) if t else None
        student = db.get(User, b.student_user_id)
        tutor_name = tutor.profile.full_name if tutor and tutor.profile else ""
        when = iso(b.start_at)
        if b.group_id is None:
            notify(db, tutor, "lesson.tutor_reminder", subject=b.subject, student=first_name(student), when=when)
        elif not already:
            tutor_told.add(b.group_id)
            g = db.get(GroupLesson, b.group_id)
            notify(db, tutor, "lesson.tutor_group_reminder", title=g.title if g else b.subject, when=when)
        if family.is_minor(db, b.student_user_id):
            if b.guardian_user_id:
                notify(db, db.get(User, b.guardian_user_id), "lesson.child_reminder", name=first_name(student), subject=b.subject,
                       tutor=tutor_name, when=when)
        else:
            notify(db, student, "lesson.reminder", subject=b.subject, tutor=tutor_name, when=when)
    return len(due)


HOMEWORK_AHEAD = timedelta(hours=24)


def homework_due(db: Session) -> int:
    """Remind students (or a child's parent) about homework due within a day that they haven't handed in."""
    from app.api.homework import _bookings_of, _tell_student
    from app.models.marketplace import LessonHomework, LessonHomeworkSubmission

    now = utcnow()
    sent = 0
    for h in db.scalars(select(LessonHomework).where(LessonHomework.reminded_at.is_(None), LessonHomework.due_at > now,
                                                     LessonHomework.due_at <= now + HOMEWORK_AHEAD)).all():
        h.reminded_at = now
        db.commit()
        done = set(db.scalars(select(LessonHomeworkSubmission.student_user_id).where(LessonHomeworkSubmission.homework_id == h.id)))
        t = db.get(TutorProfile, h.tutor_profile_id)
        tutor = db.get(User, t.user_id) if t else None
        for b in _bookings_of(db, h):
            if b.student_user_id in done or b.status not in ("accepted", "completed"):
                continue
            _tell_student(db, b, "tutor_homework.due_soon", tutor=tutor.profile.full_name if tutor else "", title=h.title, when=iso(h.due_at))
            sent += 1
    return sent


def main() -> int:
    with track("lesson_reminders") as run, SessionLocal() as db:
        from app.api.monthly_reports import remind_tutors

        run.count = send_due(db) + homework_due(db) + remind_tutors(db)
    print(f"Sent {run.count} lesson, homework and monthly report reminder(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
