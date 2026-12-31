"""Placement test: which grade should I start a subject at?

- GET  /placement/subjects            subjects that have enough checked questions, with the grades they cover
- POST /placement                     {subject_id, start_grade}: start (or resume) a test
- GET  /placement/{id}                the current question, or the result
- POST /placement/{id}/answer         {question_id, index | value | text}
- GET  /placement/me                  my latest result for each subject

How it works: two checked questions per grade, starting at the grade the learner says they are in. Both right: one
grade up. Otherwise: one grade down. It stops when it would go back to a grade already tried, at grade 1 or 12, or
after 12 questions. The suggestion is the highest grade where both questions were right (or the lowest grade tried).
Answers are marked on the server and are never shown: the questions stay in the exam bank.
"""
from __future__ import annotations

import random

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.exams import AnswerIn, _student
from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.exams.service import mark, student_view, valid_response
from app.i18n import tx
from app.models.base import as_utc, utcnow
from app.models.exams import Question
from app.models.placement import PlacementTest
from app.models.school import Grade, GradeSubject, Subject
from app.rbac.deps import AuthContext

router = APIRouter(prefix="/placement", tags=["placement"])

PER_GRADE = 2
MAX_QUESTIONS = 12
NOT_ENOUGH = tx("There are not enough checked questions for a placement test in this subject yet.")


def _pool(db: Session, subject_id: str, grade: int, used: set[str]) -> list[Question]:
    rows = db.scalars(select(Question).join(GradeSubject, GradeSubject.id == Question.grade_subject_id).join(Grade, Grade.id == GradeSubject.grade_id)
                      .where(GradeSubject.subject_id == subject_id, Grade.number == grade, Question.review_status == "approved"))
    return [q for q in rows if q.id not in used]


def _grades_with_questions(db: Session, subject_id: str) -> list[int]:
    rows = db.execute(select(Grade.number, func.count(Question.id)).join(GradeSubject, GradeSubject.grade_id == Grade.id)
                      .join(Question, Question.grade_subject_id == GradeSubject.id)
                      .where(GradeSubject.subject_id == subject_id, Question.review_status == "approved").group_by(Grade.number))
    return sorted(n for n, c in rows if c >= PER_GRADE)


@router.get("/subjects")
def subjects(ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> list[dict]:
    out = []
    for s in db.scalars(select(Subject).order_by(Subject.name)):
        grades = _grades_with_questions(db, s.id)
        if grades:
            out.append({"id": s.id, "name": s.name, "grades": grades})
    return out


def _nearest(grades: list[int], g: int) -> int:
    return min(grades, key=lambda x: (abs(x - g), x))


def _next_question(db: Session, t: PlacementTest) -> bool:
    """Add the next question for t.current_grade. False when there is none left there."""
    pool = _pool(db, t.subject_id, t.current_grade, {i["question_id"] for i in t.items})
    if not pool:
        return False
    easy_first = sorted(pool, key=lambda q: {"easy": 0, "medium": 1, "hard": 2}.get(q.difficulty, 1))
    q = random.choice(easy_first[: max(1, len(easy_first) // 2 + 1)])
    t.items = [*t.items, {"question_id": q.id, "grade": t.current_grade, "correct": None}]
    return True


def _finish(t: PlacementTest) -> None:
    passed, tried = _grade_results(t)
    good = [g for g, ok in passed.items() if ok]
    t.result_grade = max(good) if good else min(tried)
    t.status, t.finished_at = "done", utcnow()


def _grade_results(t: PlacementTest) -> tuple[dict[int, bool], list[int]]:
    by: dict[int, list[bool]] = {}
    for i in t.items:
        if i["correct"] is not None:
            by.setdefault(i["grade"], []).append(bool(i["correct"]))
    return {g: len(v) >= PER_GRADE and all(v) for g, v in by.items() if len(v) >= PER_GRADE}, sorted(by)


def _advance(db: Session, t: PlacementTest) -> None:
    answered = [i for i in t.items if i["correct"] is not None]
    here = [i for i in answered if i["grade"] == t.current_grade]
    if len(answered) >= MAX_QUESTIONS:
        return _finish(t)
    if len(here) < PER_GRADE:
        if not _next_question(db, t):
            _finish(t)
        return
    passed, tried = _grade_results(t)
    grades = _grades_with_questions(db, t.subject_id)
    step = 1 if passed.get(t.current_grade) else -1
    candidates = [g for g in grades if (g > t.current_grade if step > 0 else g < t.current_grade)]
    nxt = (min(candidates) if step > 0 else max(candidates)) if candidates else None
    if nxt is None or nxt in tried:
        return _finish(t)
    t.current_grade = nxt
    if not _next_question(db, t):
        _finish(t)


def _subject_name(db: Session, subject_id: str) -> str:
    s = db.get(Subject, subject_id)
    return s.name if s else ""


def _out(db: Session, t: PlacementTest) -> dict:
    answered = sum(1 for i in t.items if i["correct"] is not None)
    d = {"id": t.id, "subject_id": t.subject_id, "subject": _subject_name(db, t.subject_id), "status": t.status, "answered": answered,
         "max_questions": MAX_QUESTIONS, "start_grade": t.start_grade, "started_at": as_utc(t.started_at).isoformat()}
    if t.status == "done":
        passed, _ = _grade_results(t)
        d |= {"result_grade": t.result_grade, "finished_at": as_utc(t.finished_at).isoformat() if t.finished_at else None,
              "grades": [{"grade": g, "passed": ok} for g, ok in sorted(passed.items())], "question": None}
    else:
        q = db.get(Question, t.items[-1]["question_id"]) if t.items else None
        d["question"] = student_view(q) if q else None
    return d


class StartIn(StrictModel):
    subject_id: str = Field(min_length=1, max_length=64)
    start_grade: int = Field(ge=1, le=12)


@router.post("", status_code=status.HTTP_201_CREATED)
def start(body: StartIn, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> dict:
    if db.get(Subject, body.subject_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Subject not found.")
    open_ = db.scalar(select(PlacementTest).where(PlacementTest.user_id == ctx.user.id, PlacementTest.subject_id == body.subject_id,
                                                  PlacementTest.status == "in_progress"))
    if open_ is not None:
        return _out(db, open_)
    grades = _grades_with_questions(db, body.subject_id)
    if not grades:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_ENOUGH)
    if not limiter.hit(f"placement:{ctx.user.id}", 6, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You have started many placement tests today. Please try again tomorrow.")
    g = _nearest(grades, body.start_grade)
    t = PlacementTest(user_id=ctx.user.id, subject_id=body.subject_id, start_grade=body.start_grade, current_grade=g, items=[])
    _next_question(db, t)
    db.add(t)
    db.commit()
    return _out(db, t)


@router.get("/me")
def my_results(ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> list[dict]:
    latest: dict[str, PlacementTest] = {}
    for t in db.scalars(select(PlacementTest).where(PlacementTest.user_id == ctx.user.id, PlacementTest.status == "done").order_by(PlacementTest.finished_at.desc())):
        latest.setdefault(t.subject_id, t)
    return [{"id": t.id, "subject_id": t.subject_id, "subject": _subject_name(db, t.subject_id), "result_grade": t.result_grade,
             "finished_at": as_utc(t.finished_at).isoformat() if t.finished_at else None} for t in latest.values()]


def _own(db: Session, test_id: str, user_id: str) -> PlacementTest:
    t = db.get(PlacementTest, test_id)
    if t is None or t.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Placement test not found.")
    return t


@router.get("/{test_id}")
def get_test(test_id: str, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> dict:
    return _out(db, _own(db, test_id, ctx.user.id))


class PlacementAnswerIn(AnswerIn):
    question_id: str = Field(min_length=1, max_length=64)


@router.post("/{test_id}/answer")
def answer(test_id: str, body: PlacementAnswerIn, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> dict:
    t = _own(db, test_id, ctx.user.id)
    if t.status != "in_progress" or not t.items or t.items[-1]["question_id"] != body.question_id or t.items[-1]["correct"] is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This question is no longer open. Please reload.")
    q = db.get(Question, body.question_id)
    response = body.model_dump(exclude_none=True, exclude={"question_id"})
    if q is None or not valid_response(q, response):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "That answer does not fit this question.")
    items = [dict(i) for i in t.items]
    items[-1]["correct"] = mark(q, response)
    t.items = items
    _advance(db, t)
    db.commit()
    return _out(db, t)
