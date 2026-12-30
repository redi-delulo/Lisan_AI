"""A child's tutor lessons in a week, with the tutor's lesson report, for the parent's weekly summary
(Family → This week, the app's week screen and the weekly email)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import as_utc
from app.models.marketplace import Booking, LessonReport, TutorProfile, TutorReview
from app.models.user import User

HOW = {"needs_practice": "Needs more practice", "doing_well": "Doing well", "excellent": "Excellent"}
SHOWN = ("accepted", "completed")


def week_lessons(db: Session, child_id: str, first_day: date, last_day: date) -> list[dict]:
    """Confirmed and completed lessons that started on first_day to last_day (UTC days, both included), oldest first."""
    from app.api.marketplace import _review_open

    start = datetime.combine(first_day, time.min, tzinfo=timezone.utc)
    end = datetime.combine(last_day + timedelta(days=1), time.min, tzinfo=timezone.utc)
    out = []
    rows = db.scalars(select(Booking).where(Booking.student_user_id == child_id, Booking.status.in_(SHOWN),
                                            Booking.start_at >= start, Booking.start_at < end).order_by(Booking.start_at))
    for b in rows:
        t = db.get(TutorProfile, b.tutor_profile_id)
        tu = db.get(User, t.user_id) if t else None
        rep = db.scalar(select(LessonReport).where(LessonReport.booking_id == b.id))
        rated = db.scalar(select(TutorReview.rating).where(TutorReview.booking_id == b.id))
        out.append({
            "id": b.id, "subject": b.subject, "start_at": as_utc(b.start_at).isoformat(), "duration_minutes": b.duration_minutes,
            "status": b.status, "tutor_name": tu.profile.full_name if tu and tu.profile else "",
            "report": {"covered": rep.covered, "homework": rep.homework, "how_it_went": rep.how_it_went} if rep else None,
            "rating": rated, "can_rate": rated is None and _review_open(b),
        })
    return out


def lessons_text(items: list[dict]) -> str:
    """Plain-text lines for the weekly email."""
    if not items:
        return ""
    lines = ["Tutor lessons:"]
    for x in items:
        day = datetime.fromisoformat(x["start_at"]).strftime("%a %d %b")
        head = f"- {day}: {x['subject']} with {x['tutor_name']}" if x["tutor_name"] else f"- {day}: {x['subject']}"
        if x["status"] != "completed":
            head += " (not marked as completed yet)"
        lines.append(head)
        r = x["report"]
        if r is None:
            if x["status"] == "completed":
                lines.append("  No lesson report yet.")
            continue
        lines.append(f"  Covered: {r['covered']}")
        if r["homework"]:
            lines.append(f"  Homework: {r['homework']}")
        if r["how_it_went"] in HOW:
            lines.append(f"  How it went: {HOW[r['how_it_went']]}")
    return "\n".join(lines)


def week_homework(db: Session, child_id: str, first_day: date, last_day: date) -> list[dict]:
    """Homework from tutors that was due, handed in or marked on first_day to last_day (UTC days), for the parent's week."""
    from app.api.homework import child_homework

    start = datetime.combine(first_day, time.min, tzinfo=timezone.utc)
    end = datetime.combine(last_day + timedelta(days=1), time.min, tzinfo=timezone.utc)

    out = []
    for h in child_homework(db, child_id):
        mine = h.mine
        if not (start <= h.due_at < end or (mine and (start <= mine.submitted_at < end or (mine.marked_at and start <= mine.marked_at < end)))):
            continue
        out.append({"id": h.id, "title": h.title, "subject": h.subject, "tutor_name": h.tutor_name, "due_at": h.due_at.isoformat(),
                    "handed_in": mine is not None, "late": bool(mine and mine.late), "score": mine.score if mine else None,
                    "marked": bool(mine and mine.marked_at), "overdue": h.overdue})
    return out


def homework_text(items: list[dict]) -> str:
    if not items:
        return ""
    lines = ["Homework from tutors:"]
    for x in items:
        state = ("marked" + (f", {x['score']} out of 100" if x["score"] is not None else "")) if x["marked"] else \
            ("handed in" + (" late" if x["late"] else "")) if x["handed_in"] else ("not handed in, due date passed" if x["overdue"] else "not handed in yet")
        lines.append(f"- {x['title']} ({x['subject']}): {state}")
    return "\n".join(lines)
