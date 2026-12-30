"""Learning streaks and badges, counted only from real activity.

An active day is a day (in the learner's own time zone) with at least one of: a message to the AI tutor,
a practice set, a finished exam, a completed lesson with a tutor, or studying saved lessons or word cards in
the app without internet (sent by the app when it is back online). The streak stays alive until the end of
the day after the last active day, so a learner who has not practised yet today still sees yesterday's streak.
A day covered by a streak freeze (one a month, app/api/goals.py) keeps the streak going but is not an active day.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.achievement import OfflineStudyDay, UserBadge
from app.models.goals import StreakFreeze
from app.models.ai import AIConversation, AIMessage, AIPracticeItem
from app.models.base import as_utc, utcnow
from app.models.exams import Attempt
from app.models.marketplace import Booking
from app.models.siltigna import SiltignaSuggestion
from app.models.user import Profile


@dataclass(frozen=True)
class Badge:
    key: str
    title: str
    description: str
    icon: str  # a simple name the website and app map to an icon
    target: int


BADGES: list[Badge] = [
    Badge("first_words", "First words", "Send your first message to the AI tutor.", "chat", 1),
    Badge("conversation_50", "Conversation builder", "Send 50 messages to the AI tutor.", "chat", 50),
    Badge("practice_10", "Practice habit", "Finish 10 practice sets.", "practice", 10),
    Badge("correct_25", "Sharp mind", "Get 25 practice answers right.", "target", 25),
    Badge("first_exam", "Exam ready", "Finish your first practice exam.", "exam", 1),
    Badge("high_score", "High score", "Score 80% or more on a practice exam.", "star", 1),
    Badge("streak_3", "3-day streak", "Learn 3 days in a row.", "flame", 3),
    Badge("streak_7", "7-day streak", "Learn 7 days in a row.", "flame", 7),
    Badge("streak_30", "30-day streak", "Learn 30 days in a row.", "flame", 30),
    Badge("first_lesson", "Met a tutor", "Complete a lesson with a human tutor.", "tutor", 1),
    Badge("siltigna_helper", "Siltigna helper", "Have a Siltigna word or correction accepted by reviewers.", "language", 1),
]
BY_KEY = {b.key: b for b in BADGES}


class BadgeOut(BaseModel):
    key: str
    title: str
    description: str
    icon: str
    target: int
    progress: int
    earned: bool
    earned_at: datetime | None


class Achievements(BaseModel):
    time_zone: str
    current_streak: int
    longest_streak: int
    active_today: bool
    last_active_day: date | None
    week: list[bool]  # the last 7 days, oldest first, ending today
    badges: list[BadgeOut]
    earned_count: int
    active_days: list[date] = Field(default=[], exclude=True)  # every active day (for weekly goals), not sent to clients


def _zone(db: Session, user_id: str) -> ZoneInfo:
    name = db.scalar(select(Profile.time_zone).where(Profile.user_id == user_id)) or "UTC"
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _nth(times: list[datetime], n: int) -> datetime | None:
    return times[n - 1] if len(times) >= n else None


def achievements(db: Session, user_id: str) -> Achievements:
    tz = _zone(db, user_id)
    msgs = sorted(as_utc(t) for t in db.scalars(
        select(AIMessage.created_at).join(AIConversation, AIConversation.id == AIMessage.conversation_id)
        .where(AIConversation.user_id == user_id, AIMessage.role == "user")))
    practice = sorted(as_utc(t) for t in db.scalars(select(AIPracticeItem.created_at).where(AIPracticeItem.user_id == user_id)))
    correct = sorted(as_utc(t) for t in db.scalars(select(AIPracticeItem.answered_at).where(
        AIPracticeItem.user_id == user_id, AIPracticeItem.is_correct.is_(True), AIPracticeItem.answered_at.is_not(None))))
    attempts = db.execute(select(Attempt.submitted_at, Attempt.score, Attempt.max_score).where(
        Attempt.user_id == user_id, Attempt.status != "in_progress", Attempt.submitted_at.is_not(None))).all()
    exams = sorted(as_utc(a.submitted_at) for a in attempts)
    high = sorted(as_utc(a.submitted_at) for a in attempts if a.max_score and a.score is not None and a.score * 100 >= 80 * a.max_score)
    now = utcnow()
    lessons = sorted(as_utc(t) for t in db.scalars(select(Booking.end_at).where(
        Booking.student_user_id == user_id, Booking.status == "completed")) if as_utc(t) <= now)
    accepted = sorted(as_utc(t) for t in db.scalars(select(SiltignaSuggestion.handled_at).where(
        SiltignaSuggestion.submitted_by == user_id, SiltignaSuggestion.status == "accepted", SiltignaSuggestion.handled_at.is_not(None))))

    # Active days in the learner's time zone, and the first activity time on each day.
    first_on_day: dict[date, datetime] = {}
    for t in [*msgs, *practice, *exams, *lessons]:
        d = t.astimezone(tz).date()
        if d not in first_on_day or t < first_on_day[d]:
            first_on_day[d] = t
    # Days studied offline in the app: the learner's own date, counted from the start of that day.
    for d in db.scalars(select(OfflineStudyDay.day).where(OfflineStudyDay.user_id == user_id)):
        start = datetime.combine(d, datetime.min.time(), tzinfo=tz).astimezone(timezone.utc)
        if d not in first_on_day or start < first_on_day[d]:
            first_on_day[d] = start
    days = sorted(first_on_day)
    today = now.astimezone(tz).date()
    # A day covered by the learner's monthly streak freeze keeps the streak going (it is not an active day).
    frozen = set(db.scalars(select(StreakFreeze.day).where(StreakFreeze.user_id == user_id)))
    streak_days = sorted(set(days) | frozen)
    for d in frozen:
        first_on_day.setdefault(d, datetime.combine(d, datetime.min.time(), tzinfo=tz).astimezone(timezone.utc))

    longest, run, prev = 0, 0, None
    streak_reached: dict[int, datetime] = {}
    for d in streak_days:
        run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
        prev = d
        longest = max(longest, run)
        for n in (3, 7, 30):
            if run == n and n not in streak_reached:
                streak_reached[n] = first_on_day[d]
    day_set = set(days)
    streak_set = set(streak_days)
    current = 0
    cursor = today if today in streak_set else today - timedelta(days=1)
    while cursor in streak_set:
        current += 1
        cursor -= timedelta(days=1)

    progress = {
        "first_words": (len(msgs), _nth(msgs, 1)), "conversation_50": (len(msgs), _nth(msgs, 50)),
        "practice_10": (len(practice), _nth(practice, 10)), "correct_25": (len(correct), _nth(correct, 25)),
        "first_exam": (len(exams), _nth(exams, 1)), "high_score": (len(high), _nth(high, 1)),
        "streak_3": (longest, streak_reached.get(3)), "streak_7": (longest, streak_reached.get(7)), "streak_30": (longest, streak_reached.get(30)),
        "first_lesson": (len(lessons), _nth(lessons, 1)), "siltigna_helper": (len(accepted), _nth(accepted, 1)),
    }

    stored = {b.badge_key: b for b in db.scalars(select(UserBadge).where(UserBadge.user_id == user_id))}
    for key, (_, when) in progress.items():
        if when is not None and key not in stored:
            try:
                with db.begin_nested():
                    row = UserBadge(user_id=user_id, badge_key=key, earned_at=when)
                    db.add(row)
                stored[key] = row
            except IntegrityError:  # another request recorded it at the same moment
                existing = db.scalar(select(UserBadge).where(UserBadge.user_id == user_id, UserBadge.badge_key == key))
                if existing is not None:
                    stored[key] = existing

    out = []
    for b in BADGES:
        count, _ = progress[b.key]
        got = stored.get(b.key)
        out.append(BadgeOut(key=b.key, title=b.title, description=b.description, icon=b.icon, target=b.target,
                            progress=b.target if got else min(count, b.target), earned=got is not None,
                            earned_at=as_utc(got.earned_at) if got else None))
    return Achievements(
        time_zone=tz.key, current_streak=current, longest_streak=longest, active_today=today in day_set,
        last_active_day=days[-1] if days else None,
        week=[(today - timedelta(days=6 - i)) in day_set for i in range(7)],
        badges=out, earned_count=sum(1 for b in out if b.earned), active_days=days,
    )
