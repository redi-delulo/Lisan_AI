"""A learner's progress report for the last N days, built only from real activity records."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ai import AIConversation, AIMessage, AIPracticeItem
from app.models.base import as_utc, utcnow
from app.models.exams import Attempt
from app.models.marketplace import Booking
from app.models.school import Grade, GradeSubject, Subject
from app.models.user import User


class DayActivity(BaseModel):
    date: date
    ai_messages: int
    practice_sets: int
    exams: int


class SubjectResult(BaseModel):
    subject: str
    grade: int
    attempts: int
    average_percent: int


class LearnerReport(BaseModel):
    user_id: str
    name: str
    days: int
    period_start: date
    period_end: date
    days_active: int
    ai_messages: int
    practice_sets: int
    practice_checked: int
    practice_correct: int
    exams_finished: int
    exam_average_percent: int | None
    subjects: list[SubjectResult]
    strongest: str | None
    needs_practice: str | None
    lessons_completed: int
    activity: list[DayActivity]


def learner_report(db: Session, user_id: str, days: int = 7, before_days: int = 0) -> LearnerReport:
    """The last `days` days (UTC), ending today — or ending `before_days` days ago (e.g. 7 = the week before)."""
    end_day = utcnow().date() - timedelta(days=before_days)
    start_day = end_day - timedelta(days=days - 1)
    since = datetime.combine(start_day, time.min, tzinfo=timezone.utc)
    until = datetime.combine(end_day + timedelta(days=1), time.min, tzinfo=timezone.utc)
    per_day: dict[date, list[int]] = defaultdict(lambda: [0, 0, 0])

    msgs = db.scalars(select(AIMessage.created_at).join(AIConversation, AIConversation.id == AIMessage.conversation_id)
                      .where(AIConversation.user_id == user_id, AIMessage.role == "user", AIMessage.created_at >= since, AIMessage.created_at < until)).all()
    for t in msgs:
        per_day[as_utc(t).date()][0] += 1
    practice = db.scalars(select(AIPracticeItem).where(AIPracticeItem.user_id == user_id, AIPracticeItem.created_at >= since, AIPracticeItem.created_at < until)).all()
    for p in practice:
        per_day[as_utc(p.created_at).date()][1] += 1
    attempts = db.scalars(select(Attempt).where(Attempt.user_id == user_id, Attempt.status != "in_progress", Attempt.submitted_at >= since, Attempt.submitted_at < until)).all()
    by_subject: dict[str, list[int]] = defaultdict(list)
    for a in attempts:
        per_day[as_utc(a.submitted_at).date()][2] += 1  # type: ignore[arg-type]
        if a.max_score and a.score is not None:
            by_subject[a.grade_subject_id].append(round(100 * a.score / a.max_score))
    subjects = []
    for gs_id, pcts in by_subject.items():
        gs = db.get(GradeSubject, gs_id)
        if gs is None:
            continue
        subjects.append(SubjectResult(subject=db.get(Subject, gs.subject_id).name, grade=db.get(Grade, gs.grade_id).number,  # type: ignore[union-attr]
                                      attempts=len(pcts), average_percent=round(sum(pcts) / len(pcts))))
    subjects.sort(key=lambda s: -s.average_percent)
    all_pcts = [p for v in by_subject.values() for p in v]
    checked = [p for p in practice if p.is_correct is not None]
    lessons = db.scalars(select(Booking.id).where(Booking.student_user_id == user_id, Booking.status == "completed", Booking.end_at >= since, Booking.end_at < until)).all()
    u = db.get(User, user_id)
    activity = [DayActivity(date=start_day + timedelta(days=i), ai_messages=per_day[start_day + timedelta(days=i)][0],
                            practice_sets=per_day[start_day + timedelta(days=i)][1], exams=per_day[start_day + timedelta(days=i)][2]) for i in range(days)]
    return LearnerReport(
        user_id=user_id, name=u.profile.full_name if u else "", days=days, period_start=start_day, period_end=end_day,
        days_active=sum(1 for d in activity if d.ai_messages or d.practice_sets or d.exams), ai_messages=len(msgs), practice_sets=len(practice),
        practice_checked=len(checked), practice_correct=sum(1 for p in checked if p.is_correct), exams_finished=len(attempts),
        exam_average_percent=round(sum(all_pcts) / len(all_pcts)) if all_pcts else None, subjects=subjects,
        strongest=f"Grade {subjects[0].grade} {subjects[0].subject}" if len(subjects) >= 2 else None,
        needs_practice=f"Grade {subjects[-1].grade} {subjects[-1].subject}" if len(subjects) >= 2 and subjects[-1].average_percent < 60 else None,
        lessons_completed=len(lessons), activity=activity,
    )


def report_text(r: LearnerReport) -> str:
    """Plain-language summary for emails."""
    lines = [f"{r.name}: {r.period_start:%d %b} – {r.period_end:%d %b}",
             f"- Active on {r.days_active} of {r.days} days",
             f"- AI tutor messages: {r.ai_messages}; practice sets: {r.practice_sets}"
             + (f" ({r.practice_correct} of {r.practice_checked} checked answers correct)" if r.practice_checked else "")]
    if r.exams_finished:
        lines.append(f"- Quizzes and exams finished: {r.exams_finished}, average {r.exam_average_percent}%")
        lines += [f"    · Grade {s.grade} {s.subject}: {s.average_percent}% ({s.attempts})" for s in r.subjects]
    if r.needs_practice:
        lines.append(f"- Could use more practice: {r.needs_practice}")
    if r.lessons_completed:
        lines.append(f"- Tutor lessons completed: {r.lessons_completed}")
    if r.days_active == 0:
        lines.append("- No learning activity this week. A short daily practice helps a lot!")
    return "\n".join(lines)
