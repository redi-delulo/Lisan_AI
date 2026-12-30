"""A class's weekly practice board.

Points this week (Monday to Sunday, UTC), from real activity only:
  10 for each day with learning (the same active days as streaks), 5 for each finished practice set or exam,
  1 for each word card reviewed. Only first names are shown, and only students who are on the board
  (class_members.on_board). Ties share a place. Nothing is stored: it is worked out when someone opens it.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ai import AIPracticeItem
from app.models.base import utcnow
from app.models.classroom import ClassMember, Classroom
from app.models.exams import Attempt
from app.models.reviews import ReviewCard
from app.models.user import User
from app.reports.achievements import achievements

DAY, EXERCISE, WORD = 10, 5, 1


def week_bounds(now: datetime | None = None) -> tuple[datetime, datetime]:
    today = (now or utcnow()).astimezone(timezone.utc).date()
    start = datetime.combine(today - timedelta(days=today.weekday()), time.min, tzinfo=timezone.utc)
    return start, start + timedelta(days=7)


def points_for(db: Session, user_id: str, start: datetime, end: datetime) -> dict:
    days = sum(1 for d in achievements(db, user_id).active_days if start.date() <= d < end.date())
    exercises = (db.scalar(select(func.count(AIPracticeItem.id)).where(AIPracticeItem.user_id == user_id, AIPracticeItem.created_at >= start,
                                                                       AIPracticeItem.created_at < end)) or 0) + \
        (db.scalar(select(func.count(Attempt.id)).where(Attempt.user_id == user_id, Attempt.status != "in_progress",
                                                        Attempt.submitted_at >= start, Attempt.submitted_at < end)) or 0)
    words = db.scalar(select(func.count(ReviewCard.id)).where(ReviewCard.user_id == user_id, ReviewCard.last_reviewed_at >= start,
                                                              ReviewCard.last_reviewed_at < end)) or 0
    return {"days": days, "exercises": exercises, "words": words, "points": days * DAY + exercises * EXERCISE + words * WORD}


def board(db: Session, c: Classroom, viewer_id: str) -> dict:
    start, end = week_bounds()
    rows = []
    for m in db.scalars(select(ClassMember).where(ClassMember.class_id == c.id, ClassMember.status == "active", ClassMember.on_board.is_(True))):
        u = db.get(User, m.student_id)
        if u is None or not u.is_active:
            continue
        name = ((u.profile.full_name if u.profile else "") or "").split() or ["Student"]
        rows.append({"name": name[0], "me": m.student_id == viewer_id, **points_for(db, m.student_id, start, end)})
    rows.sort(key=lambda r: (-r["points"], r["name"].lower()))
    place, last = 0, None
    for i, r in enumerate(rows):
        if r["points"] != last:
            place, last = i + 1, r["points"]
        r["place"] = place
    return {"week_start": start.date().isoformat(), "rows": rows, "my_place": next((r["place"] for r in rows if r["me"]), None)}
