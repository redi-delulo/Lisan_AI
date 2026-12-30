"""Weekly learning goals and the monthly streak freeze.

A goal is for one week, Monday to Sunday in the learner's own time zone, and repeats every week until changed:
- days:      days with learning (the same active days as streaks: AI tutor, practice, exams, tutor lessons, offline study)
- words:     different word review cards reviewed that week
- exercises: practice sets and finished exams that week

A learner sets their own goal; a parent sets a linked child's. On Thursday (learner's time) a learner below half
their goal gets one nudge; reaching it sends one "goal reached" notice. Both at most once a week.

Streak freeze: once a calendar month, a learner who missed yesterday (and was active the day before) can cover it,
so the streak goes on. It is not an active day for goals or the week dots.

- GET    /goals/me                      goal, this week's progress, and whether a freeze can be used now
- PUT    /goals/me                      set it
- DELETE /goals/me                      remove it
- POST   /goals/freeze                  cover yesterday with this month's freeze
- GET|PUT /family/children/{id}/goal    the same for a parent
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.i18n import tx
from app.models.ai import AIPracticeItem
from app.models.base import as_utc, utcnow
from app.models.exams import Attempt
from app.models.goals import LearningGoal, StreakFreeze
from app.models.reviews import ReviewCard
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth
from app.reports.achievements import _zone, achievements
from app.services import family
from app.services.notices import notify

router = APIRouter(tags=["goals"])
LIMITS = {"days": (1, 7), "words": (5, 500), "exercises": (1, 100)}
NO_FREEZE = tx("There is no missed day to cover right now.")
FREEZE_USED = tx("You have already used this month's streak freeze.")


class GoalIn(StrictModel):
    kind: Literal["days", "words", "exercises"]
    target: int


class GoalOut(BaseModel):
    kind: str | None
    target: int
    progress: int
    reached: bool
    week_start: date
    days_left: int            # days left this week, today included
    set_by_parent: bool
    freeze_available: bool    # yesterday can be covered now
    freeze_used_this_month: bool
    current_streak: int


def _week_start(today: date) -> date:
    return today - timedelta(days=today.weekday())


def _bounds(day: date, tz) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=tz).astimezone(timezone.utc)
    return start, start + timedelta(days=7)


def progress(db: Session, user_id: str, kind: str, week: date, tz, active: set[date]) -> int:
    start, end = _bounds(week, tz)
    if kind == "days":
        return sum(1 for i in range(7) if week + timedelta(days=i) in active)
    if kind == "words":
        return db.scalar(select(func.count(ReviewCard.id)).where(ReviewCard.user_id == user_id, ReviewCard.last_reviewed_at >= start,
                                                                 ReviewCard.last_reviewed_at < end)) or 0
    practice = db.scalar(select(func.count(AIPracticeItem.id)).where(AIPracticeItem.user_id == user_id, AIPracticeItem.created_at >= start,
                                                                     AIPracticeItem.created_at < end)) or 0
    exams = db.scalar(select(func.count(Attempt.id)).where(Attempt.user_id == user_id, Attempt.status != "in_progress",
                                                           Attempt.submitted_at >= start, Attempt.submitted_at < end)) or 0
    return practice + exams


def _freeze_state(db: Session, user_id: str, today: date, active: set[date], tz) -> tuple[bool, bool]:
    """(can be used now, already used this calendar month). The month is the learner's own, by when it was used."""
    freezes = list(db.scalars(select(StreakFreeze).where(StreakFreeze.user_id == user_id)))
    used = any((d := as_utc(f.created_at).astimezone(tz).date()).year == today.year and d.month == today.month for f in freezes)
    frozen = {f.day for f in freezes}
    y, before = today - timedelta(days=1), today - timedelta(days=2)
    available = not used and y not in active and y not in frozen and (before in active or before in frozen)
    return available, used


def goal_out(db: Session, user_id: str) -> GoalOut:
    a = achievements(db, user_id)
    tz = _zone(db, user_id)
    today = utcnow().astimezone(tz).date()
    week = _week_start(today)
    active = set(a.active_days)
    g = db.scalar(select(LearningGoal).where(LearningGoal.user_id == user_id))
    n = progress(db, user_id, g.kind, week, tz, active) if g else 0
    available, used = _freeze_state(db, user_id, today, active, tz)
    return GoalOut(kind=g.kind if g else None, target=g.target if g else 0, progress=n, reached=bool(g) and n >= g.target, week_start=week,
                   days_left=7 - today.weekday(), set_by_parent=bool(g and g.set_by and g.set_by != user_id),
                   freeze_available=available, freeze_used_this_month=used, current_streak=a.current_streak)


def _save(db: Session, user_id: str, body: GoalIn, by: str) -> None:
    low, high = LIMITS[body.kind]
    if not low <= body.target <= high:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("Choose a goal between {low} and {high}.", low=low, high=high))
    g = db.scalar(select(LearningGoal).where(LearningGoal.user_id == user_id))
    if g is None:
        db.add(LearningGoal(user_id=user_id, kind=body.kind, target=body.target, set_by=by))
    else:
        g.kind, g.target, g.set_by = body.kind, body.target, by
        g.reached_week = None
    db.commit()


@router.get("/goals/me", response_model=GoalOut)
def my_goal(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> GoalOut:
    out = goal_out(db, ctx.user.id)
    _maybe_reached(db, ctx.user, out)
    return out


@router.put("/goals/me", response_model=GoalOut)
def set_my_goal(body: GoalIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> GoalOut:
    _save(db, ctx.user.id, body, ctx.user.id)
    return goal_out(db, ctx.user.id)


@router.delete("/goals/me", status_code=204)
def remove_my_goal(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> None:
    g = db.scalar(select(LearningGoal).where(LearningGoal.user_id == ctx.user.id))
    if g is not None:
        db.delete(g)
        db.commit()


@router.post("/goals/freeze", response_model=GoalOut)
def use_freeze(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> GoalOut:
    uid = ctx.user.id
    tz = _zone(db, uid)
    today = utcnow().astimezone(tz).date()
    available, used = _freeze_state(db, uid, today, set(achievements(db, uid).active_days), tz)
    if used:
        raise HTTPException(status.HTTP_409_CONFLICT, FREEZE_USED)
    if not available:
        raise HTTPException(status.HTTP_409_CONFLICT, NO_FREEZE)
    db.add(StreakFreeze(user_id=uid, day=today - timedelta(days=1)))
    db.commit()
    return goal_out(db, uid)


@router.get("/family/children/{child_id}/goal", response_model=GoalOut)
def child_goal(child_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> GoalOut:
    family.active_link(db, ctx.user.id, child_id)
    return goal_out(db, child_id)


@router.put("/family/children/{child_id}/goal", response_model=GoalOut)
def set_child_goal(child_id: str, body: GoalIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> GoalOut:
    family.active_link(db, ctx.user.id, child_id)
    _save(db, child_id, body, ctx.user.id)
    return goal_out(db, child_id)


def _maybe_reached(db: Session, user: User, out: GoalOut) -> None:
    if not out.reached:
        return
    g = db.scalar(select(LearningGoal).where(LearningGoal.user_id == user.id))
    wk = out.week_start.isoformat()
    if g is None or g.reached_week == wk:
        return
    g.reached_week = wk
    notify(db, user, "goal.reached", email=False, commit=False)
    db.commit()


def nudge_goals(db: Session, now: datetime | None = None) -> int:
    """Thursday in the learner's time zone, from 17:00: one nudge if they are below half their goal."""
    now = as_utc(now or utcnow())
    sent = 0
    for g in list(db.scalars(select(LearningGoal))):
        tz = _zone(db, g.user_id)
        local = now.astimezone(tz)
        week = _week_start(local.date()).isoformat()
        if local.weekday() != 3 or local.hour < 17 or g.nudged_week == week:
            continue
        user = db.get(User, g.user_id)
        if user is None or not user.is_active:
            continue
        n = progress(db, g.user_id, g.kind, _week_start(local.date()), tz, set(achievements(db, g.user_id).active_days))
        g.nudged_week = week
        if n * 2 < g.target:
            notify(db, user, "goal.nudge", email=False, commit=False, progress=str(n), target=str(g.target))
            sent += 1
    db.commit()
    return sent
