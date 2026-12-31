"""Student exam preparation: published quizzes and mock exams, chapter practice, results and progress.

Correct answers and explanations are only returned after an attempt is closed.
Time limits are enforced on the server (with a short grace period for slow networks).
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.exams.service import correct_text, expire_if_due, finalize, student_view, valid_response
from app.models.base import as_utc, utcnow
from app.models.exams import Assessment, AssessmentQuestion, Attempt, AttemptAnswer, Question
from app.models.school import Grade, GradeSubject, Subject
from app.rbac.deps import AuthContext, require_permission
from app.school.service import published_chapter

router = APIRouter(prefix="/exams", tags=["exams"])

PRACTICE_SIZE = 5


def _student(ctx: AuthContext = Depends(require_permission("exams:take"))) -> AuthContext:
    if ctx.user.email_verified_at is None and ctx.user.email is not None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email first.")
    return ctx


def _gs_label(db: Session, gs_id: str) -> tuple[int, str]:
    gs = db.get(GradeSubject, gs_id)
    return db.get(Grade, gs.grade_id).number, db.get(Subject, gs.subject_id).name  # type: ignore[union-attr]


# --- Listing ---------------------------------------------------------------------------------
class AssessmentCard(BaseModel):
    id: str
    title: str
    kind: str
    grade: int
    subject: str
    instructions: str
    questions: int
    max_score: int
    time_limit_minutes: int | None
    pass_percent: int
    best_percent: int | None
    attempts: int
    in_progress_attempt_id: str | None


def _questions_of(db: Session, a: Assessment) -> list[AssessmentQuestion]:
    return list(db.scalars(select(AssessmentQuestion).where(AssessmentQuestion.assessment_id == a.id).order_by(AssessmentQuestion.position)))


def _pct(score: int | None, max_score: int) -> int | None:
    return None if score is None or max_score == 0 else round(100 * score / max_score)


@router.get("/assessments", response_model=list[AssessmentCard])
def list_assessments(grade: int | None = Query(default=None, ge=1, le=12), ctx: AuthContext = Depends(_student),
                     db: Session = Depends(get_db)) -> list[AssessmentCard]:
    out = []
    for a in db.scalars(select(Assessment).where(Assessment.status == "published", Assessment.kind != "competition").order_by(Assessment.published_at.desc())):
        g, subject = _gs_label(db, a.grade_subject_id)
        if grade is not None and g != grade:
            continue
        aqs = _questions_of(db, a)
        mine = db.scalars(select(Attempt).where(Attempt.user_id == ctx.user.id, Attempt.assessment_id == a.id)).all()
        for att in mine:
            expire_if_due(db, att)
        closed = [_pct(t.score, t.max_score) for t in mine if t.status != "in_progress"]
        open_ = next((t.id for t in mine if t.status == "in_progress"), None)
        out.append(AssessmentCard(
            id=a.id, title=a.title, kind=a.kind, grade=g, subject=subject, instructions=a.instructions, questions=len(aqs),
            max_score=sum(x.points for x in aqs), time_limit_minutes=a.time_limit_minutes, pass_percent=a.pass_percent,
            best_percent=max((p for p in closed if p is not None), default=None), attempts=len(mine), in_progress_attempt_id=open_,
        ))
    db.commit()
    return out


# --- Attempts --------------------------------------------------------------------------------
class AttemptView(BaseModel):
    id: str
    mode: str
    title: str
    status: str
    started_at: datetime
    due_at: datetime | None
    server_now: datetime
    submitted_at: datetime | None
    score: int | None
    max_score: int
    percent: int | None
    passed: bool | None
    questions: list[dict[str, Any]]  # student view + saved response (+ result fields once closed)


def _view(db: Session, att: Attempt) -> AttemptView:
    answers = {a.question_id: a for a in db.scalars(select(AttemptAnswer).where(AttemptAnswer.attempt_id == att.id))}
    closed = att.status != "in_progress"
    a = db.get(Assessment, att.assessment_id) if att.assessment_id else None
    reveal = closed and (a is None or a.show_answers_after)
    marks = closed
    if att.mode == "competition":
        # Keep answers — and which questions were right — secret until the competition is over for everyone,
        # so early finishers cannot pass answers on. The total score is shown straight away.
        from app.models.competition import Competition
        comp = db.scalar(select(Competition).where(Competition.assessment_id == att.assessment_id))
        ended = comp is not None and utcnow() > as_utc(comp.ends_at)
        reveal, marks = reveal and ended, closed and ended
    qs = []
    for item in att.items:
        q = db.get(Question, item["question_id"])
        if q is None:
            continue
        ans = answers.get(q.id)
        d = student_view(q) | {"points": item["points"], "response": ans.response if ans else None}
        if marks:
            d |= {"is_correct": bool(ans and ans.is_correct), "points_awarded": (ans.points_awarded or 0) if ans else 0}
        if reveal:
            d |= {"correct_answer": correct_text(q), "explanation": q.explanation, "source_page": q.source_page}
        qs.append(d)
    pct = _pct(att.score, att.max_score) if closed else None
    passed = (pct >= a.pass_percent) if (pct is not None and a is not None) else None
    return AttemptView(id=att.id, mode=att.mode, title=att.title, status=att.status, started_at=as_utc(att.started_at), due_at=as_utc(att.due_at) if att.due_at else None,
                       server_now=utcnow(), submitted_at=as_utc(att.submitted_at) if att.submitted_at else None, score=att.score if closed else None, max_score=att.max_score,
                       percent=pct, passed=passed, questions=qs)


def _own_attempt(db: Session, attempt_id: str, user_id: str) -> Attempt:
    att = db.get(Attempt, attempt_id)
    if att is None or att.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attempt not found.")
    return att


@router.post("/assessments/{assessment_id}/attempts", response_model=AttemptView, status_code=status.HTTP_201_CREATED)
def start_attempt(assessment_id: str, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> AttemptView:
    a = db.get(Assessment, assessment_id)
    if a is None or a.status != "published" or a.kind == "competition":  # competition papers start only through /competitions
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exam not found.")
    # Resume an unfinished attempt instead of starting a second one.
    for att in db.scalars(select(Attempt).where(Attempt.user_id == ctx.user.id, Attempt.assessment_id == a.id, Attempt.status == "in_progress")):
        if not expire_if_due(db, att):
            db.commit()
            return _view(db, att)
    if not limiter.hit(f"exam:start:{ctx.user.id}", 30, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You have started many exams this hour. Please take a break.")
    aqs = _questions_of(db, a)
    items = [{"question_id": x.question_id, "points": x.points} for x in aqs]
    now = utcnow()
    att = Attempt(user_id=ctx.user.id, mode="assessment", assessment_id=a.id, grade_subject_id=a.grade_subject_id, title=a.title,
                  items=items, started_at=now, max_score=sum(x.points for x in aqs),
                  due_at=now + timedelta(minutes=a.time_limit_minutes) if a.time_limit_minutes else None)
    db.add(att)
    db.commit()
    return _view(db, att)


@router.post("/chapters/{chapter_id}/practice", response_model=AttemptView, status_code=status.HTTP_201_CREATED)
def chapter_practice(chapter_id: str, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> AttemptView:
    found = published_chapter(db, chapter_id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chapter not found.")
    ch, _v, tb = found
    pool = db.scalars(select(Question).where(Question.chapter_id == ch.id, Question.review_status == "approved")).all()
    if not pool:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There are no checked practice questions for this chapter yet.")
    if not limiter.hit(f"exam:start:{ctx.user.id}", 30, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You have started many practice sets this hour. Please take a break.")
    chosen = random.sample(list(pool), min(PRACTICE_SIZE, len(pool)))
    att = Attempt(user_id=ctx.user.id, mode="chapter_practice", chapter_id=ch.id, grade_subject_id=tb.grade_subject_id,
                  title=f"Practice — {ch.title}"[:255], items=[{"question_id": q.id, "points": 1} for q in chosen], max_score=len(chosen))
    db.add(att)
    db.commit()
    return _view(db, att)


@router.get("/attempts/{attempt_id}", response_model=AttemptView)
def get_attempt(attempt_id: str, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> AttemptView:
    att = _own_attempt(db, attempt_id, ctx.user.id)
    expire_if_due(db, att)
    db.commit()
    return _view(db, att)


class AnswerIn(StrictModel):
    index: int | None = Field(default=None, ge=0, le=5)
    value: bool | None = None
    text: str | None = Field(default=None, max_length=300)


@router.put("/attempts/{attempt_id}/answers/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def save_answer(attempt_id: str, question_id: str, body: AnswerIn, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> None:
    att = _own_attempt(db, attempt_id, ctx.user.id)
    if expire_if_due(db, att):
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "Time is up. Your saved answers have been marked.")
    if question_id not in {i["question_id"] for i in att.items}:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not in this attempt.")
    q = db.get(Question, question_id)
    response = body.model_dump(exclude_none=True)
    if q is None or not valid_response(q, response):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "That answer does not fit this question.")
    ans = db.scalar(select(AttemptAnswer).where(AttemptAnswer.attempt_id == att.id, AttemptAnswer.question_id == q.id))
    if ans is None:
        db.add(AttemptAnswer(attempt_id=att.id, question_id=q.id, response=response))
    else:
        ans.response, ans.answered_at = response, utcnow()
    db.commit()


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptView)
def submit(attempt_id: str, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> AttemptView:
    att = _own_attempt(db, attempt_id, ctx.user.id)
    if not expire_if_due(db, att):
        finalize(db, att, "submitted")
    db.commit()
    return _view(db, att)


class OfflineAnswer(AnswerIn):
    question_id: str = Field(min_length=1, max_length=64)


class OfflineSubmitIn(StrictModel):
    answers: list[OfflineAnswer] = Field(max_length=PRACTICE_SIZE)


@router.post("/attempts/{attempt_id}/offline-submit", response_model=AttemptView)
def offline_submit(attempt_id: str, body: OfflineSubmitIn, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> AttemptView:
    """Answers given in the app without internet (a downloaded chapter practice), sent all at once, then marked."""
    att = _own_attempt(db, attempt_id, ctx.user.id)
    if att.mode != "chapter_practice":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only chapter practice can be done offline.")
    if att.status != "in_progress":
        return _view(db, att)  # already sent (for example from another try): show the result again
    wanted = {i["question_id"] for i in att.items}
    for a in body.answers:
        q = db.get(Question, a.question_id)
        response = a.model_dump(exclude_none=True, exclude={"question_id"})
        if a.question_id not in wanted or q is None or not valid_response(q, response):
            continue  # skip a stale or broken answer rather than lose the whole set
        ans = db.scalar(select(AttemptAnswer).where(AttemptAnswer.attempt_id == att.id, AttemptAnswer.question_id == q.id))
        if ans is None:
            db.add(AttemptAnswer(attempt_id=att.id, question_id=q.id, response=response))
        else:
            ans.response = response
    db.flush()
    finalize(db, att, "submitted")
    db.commit()
    return _view(db, att)


class AttemptSummary(BaseModel):
    id: str
    mode: str
    title: str
    grade: int
    subject: str
    status: str
    started_at: datetime
    submitted_at: datetime | None
    score: int | None
    max_score: int
    percent: int | None


def attempt_summaries(db: Session, user_id: str, limit: int = 50) -> list[AttemptSummary]:
    out = []
    for att in db.scalars(select(Attempt).where(Attempt.user_id == user_id).order_by(Attempt.started_at.desc()).limit(limit)):
        expire_if_due(db, att)
        g, subject = _gs_label(db, att.grade_subject_id)
        closed = att.status != "in_progress"
        out.append(AttemptSummary(id=att.id, mode=att.mode, title=att.title, grade=g, subject=subject, status=att.status,
                                  started_at=as_utc(att.started_at), submitted_at=as_utc(att.submitted_at) if att.submitted_at else None, score=att.score if closed else None,
                                  max_score=att.max_score, percent=_pct(att.score, att.max_score) if closed else None))
    return out


@router.get("/attempts", response_model=list[AttemptSummary])
def my_attempts(ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> list[AttemptSummary]:
    out = attempt_summaries(db, ctx.user.id)
    db.commit()
    return out


class SubjectProgress(BaseModel):
    grade: int
    subject: str
    attempts: int
    answered: int
    correct: int
    average_percent: int | None
    last_percent: int | None


class Progress(BaseModel):
    attempts: int
    questions_answered: int
    correct: int
    subjects: list[SubjectProgress]


def progress_for(db: Session, user_id: str) -> Progress:
    """Real numbers from closed attempts only. Nothing is estimated."""
    by: dict[str, dict[str, Any]] = {}
    for att in db.scalars(select(Attempt).where(Attempt.user_id == user_id).order_by(Attempt.started_at)):
        expire_if_due(db, att)
        if att.status == "in_progress":
            continue
        s = by.setdefault(att.grade_subject_id, {"attempts": 0, "answered": 0, "correct": 0, "pcts": []})
        s["attempts"] += 1
        answers = db.scalars(select(AttemptAnswer).where(AttemptAnswer.attempt_id == att.id)).all()
        s["answered"] += len(answers)
        s["correct"] += sum(1 for a in answers if a.is_correct)
        if (p := _pct(att.score, att.max_score)) is not None:
            s["pcts"].append(p)
    subjects = []
    for gs_id, s in by.items():
        g, subject = _gs_label(db, gs_id)
        subjects.append(SubjectProgress(grade=g, subject=subject, attempts=s["attempts"], answered=s["answered"], correct=s["correct"],
                                        average_percent=round(sum(s["pcts"]) / len(s["pcts"])) if s["pcts"] else None,
                                        last_percent=s["pcts"][-1] if s["pcts"] else None))
    subjects.sort(key=lambda x: (x.grade, x.subject))
    return Progress(attempts=sum(s.attempts for s in subjects), questions_answered=sum(s.answered for s in subjects),
                    correct=sum(s.correct for s in subjects), subjects=subjects)


@router.get("/progress", response_model=Progress)
def my_progress(ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> Progress:
    out = progress_for(db, ctx.user.id)
    db.commit()
    return out


@router.get("/chapters/{chapter_id}/practice-available")
def practice_available(chapter_id: str, ctx: AuthContext = Depends(_student), db: Session = Depends(get_db)) -> dict:
    if published_chapter(db, chapter_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chapter not found.")
    n = len(db.scalars(select(Question.id).where(Question.chapter_id == chapter_id, Question.review_status == "approved")).all())
    return {"questions": n}

