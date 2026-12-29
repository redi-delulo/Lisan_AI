"""Working out a student's study tasks from their plan and their real practice results.

Nothing here is invented or stored: each day's tasks come from the chapters that have checked practice questions and
from the student's own closed practice attempts.

How chapters are chosen (a simple spaced-practice rule, like flash-card boxes):
- A chapter's level is the average of its last two practice scores.
- It comes back after 2 days below 60 %, 5 days below 80 %, and 10 days otherwise.
- Order: weak chapters that are due, then chapters not practised yet (in book order), then other chapters that are due.
  Subjects take turns, so each day mixes them.
- Each 15 minutes a day is one practice set (5 questions). On the last study day of each week, in the last 6 weeks
  before the exam, a published mock exam takes the place of two practice sets.
- Done means a practice set or mock exam finished on that day (in the student's time zone).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import as_utc
from app.models.exams import Assessment, Attempt, Question
from app.models.marketplace import StudyPlan
from app.models.school import Grade, GradeSubject, Subject
from app.reports.achievements import _zone
from app.school.service import published_chapter

TASK_MINUTES = 15
MOCK_WEEKS = 6
MOCK_SLOTS = 2


@dataclass
class Material:
    grade_subject_id: str
    grade: int
    subject: str
    chapters: list[tuple[str, int, str]] = field(default_factory=list)  # (id, number, title)
    mocks: list[tuple[str, str]] = field(default_factory=list)  # (id, title)


def material(db: Session, only: list[str] | None = None) -> dict[str, Material]:
    """Grade subjects that have something to practise: published chapters with checked questions, and published mock exams."""
    out: dict[str, Material] = {}

    def entry(gs_id: str) -> Material | None:
        if gs_id not in out:
            gs = db.get(GradeSubject, gs_id)
            g = db.get(Grade, gs.grade_id) if gs else None
            sj = db.get(Subject, gs.subject_id) if gs else None
            if gs is None or g is None or sj is None:
                return None
            out[gs_id] = Material(gs_id, g.number, sj.name)
        return out[gs_id]

    q = select(Question.grade_subject_id, Question.chapter_id).where(Question.review_status == "approved", Question.chapter_id.is_not(None))
    if only is not None:
        q = q.where(Question.grade_subject_id.in_(only))
    for gs_id, ch_id in db.execute(q.group_by(Question.grade_subject_id, Question.chapter_id)).all():
        found = published_chapter(db, ch_id)
        if found and (m := entry(gs_id)):
            m.chapters.append((ch_id, found[0].number, found[0].title))
    mq = select(Assessment).where(Assessment.status == "published", Assessment.kind == "mock_exam")
    if only is not None:
        mq = mq.where(Assessment.grade_subject_id.in_(only))
    for a in db.scalars(mq):
        if m := entry(a.grade_subject_id):
            m.mocks.append((a.id, a.title))
    for m in out.values():
        m.chapters.sort(key=lambda c: (c[1], c[2]))
    return out


def _pct(score: int | None, max_score: int) -> int | None:
    return None if score is None or not max_score else round(100 * score / max_score)


def _finished_at(a: Attempt) -> datetime:
    return as_utc(a.submitted_at or a.due_at or a.started_at)


def interval_days(level: int) -> int:
    return 2 if level < 60 else 5 if level < 80 else 10


def quota(plan: StudyPlan) -> int:
    return max(1, plan.minutes_per_day // TASK_MINUTES)


def plan_view(db: Session, user_id: str, plan: StudyPlan, now: datetime) -> dict:
    tz = _zone(db, user_id)
    today = now.astimezone(tz).date()
    mats = material(db, list(plan.grade_subject_ids))
    chapter_of = {c[0]: (m, c) for m in mats.values() for c in m.chapters}
    mock_of = {x[0]: (m, x) for m in mats.values() for x in m.mocks}

    # Closed attempts on the plan's chapters and mock exams, oldest first.
    history: dict[str, list[tuple[date, int | None]]] = {}
    done_on: dict[date, list[dict]] = {}
    attempts = db.scalars(select(Attempt).where(Attempt.user_id == user_id, Attempt.status != "in_progress",
                                                Attempt.grade_subject_id.in_(list(plan.grade_subject_ids)))
                          .order_by(Attempt.started_at))
    for a in attempts:
        key = a.chapter_id if a.mode == "chapter_practice" else a.assessment_id
        if key not in chapter_of and key not in mock_of:
            continue
        d = _finished_at(a).astimezone(tz).date()
        p = _pct(a.score, a.max_score)
        history.setdefault(key, []).append((d, p))
        if key in chapter_of:
            m, c = chapter_of[key]
            done_on.setdefault(d, []).append({"kind": "practice", "id": key, "title": c[2], "subject": m.subject, "grade": m.grade, "percent": p})
        else:
            m, x = mock_of[key]
            done_on.setdefault(d, []).append({"kind": "mock", "id": key, "title": x[1], "subject": m.subject, "grade": m.grade, "percent": p})

    # Chapters in order of need, subjects taking turns.
    ranked: list[tuple[tuple, dict]] = []
    for m in mats.values():
        mine: list[tuple[tuple, dict]] = []
        for ch_id, number, title in m.chapters:
            h = [x for x in history.get(ch_id, []) if x[0] < today]
            scores = [p for _, p in h if p is not None][-2:]
            last = h[-1][0] if h else None
            task = {"kind": "practice", "id": ch_id, "title": title, "subject": m.subject, "grade": m.grade, "last_percent": scores[-1] if scores else None}
            if not h:
                mine.append(((1, number), {**task, "reason": "new"}))
                continue
            level = round(sum(scores) / len(scores)) if scores else 0
            due = (today - last).days >= interval_days(level) if last else True
            if due and level < 60:
                mine.append(((0, level), {**task, "reason": "weak"}))
            elif due:
                mine.append(((2, level), {**task, "reason": "review"}))
            else:
                mine.append(((4, -(today - last).days if last else 0), {**task, "reason": "review"}))
        mine.sort(key=lambda x: x[0])
        ranked += [((i,) + k, t) for i, (k, t) in enumerate(mine)]
    ranked.sort(key=lambda x: (x[0][1] == 4, x[0][0], x[0][1], x[0][2]))  # "not due yet" only when nothing else is left
    days_left = (plan.exam_date - today).days

    def is_study_day(d: date) -> bool:
        return str(d.weekday()) in plan.days

    def mock_day(d: date) -> bool:
        if not mock_of or not is_study_day(d) or (plan.exam_date - d).days > MOCK_WEEKS * 7 or d > plan.exam_date:
            return False
        last = max((x for x in range(7) if str(x) in plan.days), default=d.weekday())
        return d.weekday() == last

    done_today = done_on.get(today, [])
    tasks = [{**t, "done": True} for t in done_today]
    pending: list[dict] = []
    if is_study_day(today) and today <= plan.exam_date:
        slots = quota(plan) - len(done_today)
        if mock_day(today) and not any(t["kind"] == "mock" for t in done_today):
            taken = {k: max(d for d, _ in v) for k, v in history.items() if k in mock_of}
            mid = min(mock_of, key=lambda k: (k in taken, taken.get(k, date.min)))
            m, x = mock_of[mid]
            pending.append({"kind": "mock", "id": mid, "title": x[1], "subject": m.subject, "grade": m.grade, "reason": "mock",
                            "last_percent": next((p for _, p in reversed(history.get(mid, []))), None), "done": False})
            slots -= MOCK_SLOTS
        seen = {t["id"] for t in done_today}
        for _, t in ranked:
            if slots <= 0:
                break
            if t["id"] in seen:
                continue
            pending.append({**t, "done": False})
            seen.add(t["id"])
            slots -= 1
    tasks += pending

    monday = today - timedelta(days=today.weekday())
    start = as_utc(plan.created_at).astimezone(tz).date()
    week = []
    for k in range(7):
        d = monday + timedelta(days=k)
        planned = quota(plan) if is_study_day(d) and start <= d <= plan.exam_date else 0
        week.append({"date": d.isoformat(), "study_day": is_study_day(d), "planned": planned, "done": len(done_on.get(d, [])) if d <= today else 0})
    return {"today": today.isoformat(), "tasks": tasks, "pending": len(pending), "study_day": is_study_day(today), "week": week,
            "days_left": days_left, "no_material": not chapter_of and not mock_of,
            "practised_chapters": sum(1 for k in history if k in chapter_of), "chapters": len(chapter_of)}


def pending_today(db: Session, user_id: str, now: datetime | None = None) -> tuple[int, StudyPlan | None, int]:
    """(tasks still to do today, the plan, days until the exam). (0, None, 0) without a plan."""
    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == user_id))
    if plan is None:
        return 0, None, 0
    v = plan_view(db, user_id, plan, now or datetime.now(timezone.utc))
    return v["pending"], plan, v["days_left"]
