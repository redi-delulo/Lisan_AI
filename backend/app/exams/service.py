"""Question validation, marking and attempt life-cycle. Marking is done here only (server side)."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models.base import as_utc, utcnow
from app.models.exams import QUESTION_KINDS, Assessment, AssessmentQuestion, Attempt, AttemptAnswer, Question
from app.siltigna.service import normalize

GRACE = timedelta(seconds=30)  # network delay allowance after the time limit


class InvalidQuestion(ValueError):
    pass


def validate_question(kind: str, options: list[str], answer: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    """Check a question is well-formed. Returns cleaned (options, answer)."""
    if kind not in QUESTION_KINDS:
        raise InvalidQuestion("Unknown question type.")
    if kind == "single_choice":
        opts = [o.strip() for o in options if o and o.strip()]
        if not 2 <= len(opts) <= 6:
            raise InvalidQuestion("A multiple-choice question needs 2 to 6 options.")
        if len({normalize(o) for o in opts}) != len(opts):
            raise InvalidQuestion("Two options are the same.")
        idx = answer.get("index")
        if not isinstance(idx, int) or isinstance(idx, bool) or not 0 <= idx < len(opts):
            raise InvalidQuestion("Choose which option is correct.")
        return opts, {"index": idx}
    if kind == "true_false":
        if not isinstance(answer.get("value"), bool):
            raise InvalidQuestion("Say whether the statement is true or false.")
        return [], {"value": answer["value"]}
    accepted = [a.strip() for a in answer.get("accepted", []) if isinstance(a, str) and a.strip()]
    if not 1 <= len(accepted) <= 10 or any(len(a) > 200 for a in accepted):
        raise InvalidQuestion("Give 1 to 10 accepted short answers (each up to 200 characters).")
    return [], {"accepted": accepted}


def mark(q: Question, response: dict[str, Any]) -> bool:
    if q.kind == "single_choice":
        return response.get("index") == q.answer["index"] and not isinstance(response.get("index"), bool)
    if q.kind == "true_false":
        return response.get("value") is q.answer["value"]
    text = response.get("text")
    if not isinstance(text, str) or not text.strip():
        return False
    return normalize(text) in {normalize(a) for a in q.answer["accepted"]}


def valid_response(q: Question, response: dict[str, Any]) -> bool:
    if q.kind == "single_choice":
        i = response.get("index")
        return isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(q.options)
    if q.kind == "true_false":
        return isinstance(response.get("value"), bool)
    t = response.get("text")
    return isinstance(t, str) and 0 < len(t.strip()) <= 300


def student_view(q: Question) -> dict[str, Any]:
    """What a student sees before submitting: never the answer or explanation."""
    return {"id": q.id, "kind": q.kind, "stem": q.stem, "options": q.options, "language": q.language}


def correct_text(q: Question) -> str:
    if q.kind == "single_choice":
        return q.options[q.answer["index"]]
    if q.kind == "true_false":
        return "True" if q.answer["value"] else "False"
    return " / ".join(q.answer["accepted"])


def is_locked(db: Session, q: Question) -> bool:
    """Used in any attempt or any published/archived assessment."""
    used_in_attempt = db.scalar(select(exists().where(AttemptAnswer.question_id == q.id)))
    if used_in_attempt:
        return True
    for a in db.scalars(select(Assessment).join(AssessmentQuestion, AssessmentQuestion.assessment_id == Assessment.id).where(AssessmentQuestion.question_id == q.id)):
        if a.status != "draft":
            return True
    return any(q.id in [i["question_id"] for i in att.items] for att in db.scalars(select(Attempt).where(Attempt.grade_subject_id == q.grade_subject_id)))


def finalize(db: Session, attempt: Attempt, status: str) -> None:
    """Mark every saved answer and close the attempt. Unanswered questions score 0."""
    points = {i["question_id"]: i["points"] for i in attempt.items}
    total = 0
    for ans in db.scalars(select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id)):
        q = db.get(Question, ans.question_id)
        ok = q is not None and mark(q, ans.response)
        ans.is_correct = ok
        ans.points_awarded = points.get(ans.question_id, 0) if ok else 0
        total += ans.points_awarded
    attempt.score = total
    attempt.status = status
    attempt.submitted_at = utcnow()


def expire_if_due(db: Session, attempt: Attempt) -> bool:
    """Close an in-progress attempt whose time ran out. Returns True if it is now closed."""
    if attempt.status == "in_progress" and attempt.due_at is not None and utcnow() > as_utc(attempt.due_at) + GRACE:
        finalize(db, attempt, "expired")
        return True
    return attempt.status != "in_progress"
