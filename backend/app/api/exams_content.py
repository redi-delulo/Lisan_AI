"""Content workspace for exam preparation: question bank (write → submit → review) and
assessments (draft → publish). AI can draft questions from a chapter of a licensed
textbook, but drafts are never shown to students until a reviewer approves them.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.providers import ChatTurn
from app.ai.registry import ProviderSelector
from app.ai.tutor import TutorUnavailable, call_structured
from app.api.ai import get_selector
from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.exams.service import InvalidQuestion, is_locked, validate_question
from app.models.base import utcnow
from app.models.exams import Assessment, AssessmentQuestion, Question
from app.models.school import Chapter, DocumentChunk, Grade, GradeSubject, Subject, Textbook, TextbookVersion
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.school.service import label_for, licence_ok, page_label
from app.services import audit
from app.i18n import message_of

router = APIRouter(prefix="/content", tags=["exam-content"])


def _staff(ctx: AuthContext = Depends(current_auth)) -> AuthContext:
    if not ({"content:create", "content:review", "content:publish"} & ctx.permissions):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to do this.")
    return ctx


def _gs_label(db: Session, gs_id: str) -> str:
    gs = db.get(GradeSubject, gs_id)
    if gs is None:
        return ""
    return f"{db.get(Grade, gs.grade_id).name} — {db.get(Subject, gs.subject_id).name}"  # type: ignore[union-attr]


def _chapter_book(db: Session, chapter_id: str) -> tuple[Chapter, TextbookVersion, Textbook]:
    ch = db.get(Chapter, chapter_id)
    v = db.get(TextbookVersion, ch.textbook_version_id) if ch else None
    tb = db.get(Textbook, v.textbook_id) if v else None
    if ch is None or v is None or tb is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chapter not found.")
    return ch, v, tb


# --- Questions ---------------------------------------------------------------------------------
class QuestionIn(StrictModel):
    grade_subject_id: str
    chapter_id: str | None = None
    kind: Literal["single_choice", "true_false", "short_answer"]
    language: str = Field(default="en", pattern="^(en|am|ar|om|ti|so|sil)$")
    stem: str = Field(min_length=3, max_length=2000)
    options: list[str] = Field(default_factory=list, max_length=6)
    answer: dict[str, Any]
    explanation: str = Field(default="", max_length=2000)
    difficulty: Literal["easy", "medium", "hard"] = "medium"


class QuestionOut(BaseModel):
    id: str
    grade_subject_id: str
    grade_subject: str
    chapter_id: str | None
    chapter_title: str | None
    kind: str
    language: str
    stem: str
    options: list[str]
    answer: dict[str, Any]
    explanation: str
    difficulty: str
    origin: str
    source_page: int | None
    review_status: str
    review_comment: str
    created_by: str | None
    locked: bool
    updated_at: datetime


def question_out(db: Session, q: Question) -> QuestionOut:
    ch = db.get(Chapter, q.chapter_id) if q.chapter_id else None
    return QuestionOut(id=q.id, grade_subject_id=q.grade_subject_id, grade_subject=_gs_label(db, q.grade_subject_id), chapter_id=q.chapter_id,
                       chapter_title=f"{ch.number}. {ch.title}" if ch else None, kind=q.kind, language=q.language, stem=q.stem,
                       options=q.options, answer=q.answer, explanation=q.explanation, difficulty=q.difficulty, origin=q.origin,
                       source_page=q.source_page, review_status=q.review_status, review_comment=q.review_comment,
                       created_by=q.created_by, locked=is_locked(db, q), updated_at=q.updated_at)


def _check_links(db: Session, gs_id: str, chapter_id: str | None) -> None:
    if db.get(GradeSubject, gs_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a grade and subject.")
    if chapter_id:
        _ch, _v, tb = _chapter_book(db, chapter_id)
        if tb.grade_subject_id != gs_id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "That chapter belongs to a different grade or subject.")


@router.get("/questions", response_model=list[QuestionOut])
def list_questions(grade_subject_id: str | None = None, chapter_id: str | None = None,
                   review_status: str | None = Query(default=None, pattern="^(draft|in_review|approved|needs_changes|retired)$"),
                   ctx: AuthContext = Depends(_staff), db: Session = Depends(get_db)) -> list[QuestionOut]:
    stmt = select(Question).order_by(Question.updated_at.desc()).limit(300)
    if grade_subject_id:
        stmt = stmt.where(Question.grade_subject_id == grade_subject_id)
    if chapter_id:
        stmt = stmt.where(Question.chapter_id == chapter_id)
    if review_status:
        stmt = stmt.where(Question.review_status == review_status)
    return [question_out(db, q) for q in db.scalars(stmt)]


@router.post("/questions", response_model=QuestionOut, status_code=status.HTTP_201_CREATED)
def create_question(body: QuestionIn, ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> QuestionOut:
    _check_links(db, body.grade_subject_id, body.chapter_id)
    try:
        options, answer = validate_question(body.kind, body.options, body.answer)
    except InvalidQuestion as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message_of(e)) from None
    q = Question(grade_subject_id=body.grade_subject_id, chapter_id=body.chapter_id, kind=body.kind, language=body.language, stem=body.stem,
                 options=options, answer=answer, explanation=body.explanation, difficulty=body.difficulty, created_by=ctx.user.id)
    db.add(q)
    db.commit()
    return question_out(db, q)


def _own_assessment_or_reviewer(ctx: AuthContext, a: Assessment) -> None:
    """Draft exams can be changed by their author or a reviewer, not by every content creator."""
    if a.created_by != ctx.user.id and "content:review" not in ctx.permissions:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the author or a reviewer can change this exam.")


def _own_or_reviewer(ctx: AuthContext, q: Question) -> None:
    if q.created_by != ctx.user.id and "content:review" not in ctx.permissions:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the author or a reviewer can change this question.")


@router.patch("/questions/{question_id}", response_model=QuestionOut)
def edit_question(question_id: str, body: QuestionIn, ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> QuestionOut:
    q = db.get(Question, question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
    _own_or_reviewer(ctx, q)
    if q.review_status == "retired" or is_locked(db, q):
        raise HTTPException(status.HTTP_409_CONFLICT, "Students have already seen this question. Retire it and write a new one so past results stay correct.")
    _check_links(db, body.grade_subject_id, body.chapter_id)
    try:
        options, answer = validate_question(body.kind, body.options, body.answer)
    except InvalidQuestion as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message_of(e)) from None
    q.grade_subject_id, q.chapter_id, q.kind, q.language, q.stem = body.grade_subject_id, body.chapter_id, body.kind, body.language, body.stem
    q.options, q.answer, q.explanation, q.difficulty = options, answer, body.explanation, body.difficulty
    q.review_status, q.reviewed_by = "draft", None  # any change needs a fresh review
    db.commit()
    return question_out(db, q)


@router.post("/questions/{question_id}/submit", response_model=QuestionOut)
def submit_question(question_id: str, ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> QuestionOut:
    q = db.get(Question, question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
    _own_or_reviewer(ctx, q)
    if q.review_status not in ("draft", "needs_changes"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Only drafts can be sent for review.")
    q.review_status = "in_review"
    db.commit()
    return question_out(db, q)


class ReviewIn(StrictModel):
    decision: Literal["approve", "needs_changes"]
    comment: str = Field(default="", max_length=2000)


@router.post("/questions/{question_id}/review", response_model=QuestionOut)
def review_question(question_id: str, body: ReviewIn, request: Request, ctx: AuthContext = Depends(require_permission("content:review")),
                    db: Session = Depends(get_db)) -> QuestionOut:
    q = db.get(Question, question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
    if q.review_status != "in_review":
        raise HTTPException(status.HTTP_409_CONFLICT, "This question is not waiting for review.")
    if q.created_by == ctx.user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Someone else must review your own question.")
    if body.decision == "needs_changes" and not body.comment:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Say what needs to change.")
    q.review_status = "approved" if body.decision == "approve" else "needs_changes"
    q.review_comment, q.reviewed_by = body.comment, ctx.user.id
    audit.record(db, f"question.{body.decision}", actor_user_id=ctx.user.id, target_type="question", target_id=q.id, request=request)
    db.commit()
    return question_out(db, q)


@router.post("/questions/{question_id}/retire", response_model=QuestionOut)
def retire_question(question_id: str, request: Request, ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db)) -> QuestionOut:
    q = db.get(Question, question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
    q.review_status = "retired"
    audit.record(db, "question.retired", actor_user_id=ctx.user.id, target_type="question", target_id=q.id, request=request)
    db.commit()
    return question_out(db, q)


# --- AI drafts from a chapter -------------------------------------------------------------------
class DraftItem(BaseModel):
    kind: Literal["single_choice", "true_false", "short_answer"]
    stem: str = Field(min_length=3, max_length=1000)
    options: list[str] = Field(default_factory=list, max_length=6)
    answer_index: int | None = None
    answer_true: bool | None = None
    accepted_answers: list[str] = Field(default_factory=list, max_length=10)
    explanation: str = Field(default="", max_length=1000)
    source: str = Field(min_length=1, max_length=12)


class DraftSet(BaseModel):
    questions: list[DraftItem] = Field(min_length=1, max_length=10)


class DraftIn(StrictModel):
    count: int = Field(default=5, ge=1, le=10)
    kinds: list[Literal["single_choice", "true_false", "short_answer"]] = Field(default_factory=lambda: ["single_choice", "true_false"], min_length=1)
    difficulty: Literal["easy", "medium", "hard"] = "medium"


class DraftOut(BaseModel):
    created: list[QuestionOut]
    rejected: int


def _draft_prompt(grade: str, ch: Chapter, body: DraftIn, excerpts: list[tuple[str, str]], language: str) -> str:
    joined = "\n\n".join(f"[{label}] {text}" for label, text in excerpts)
    return f"""You help a teacher write {body.difficulty} practice questions for {grade}, chapter {ch.number}: "{ch.title}".
Write in the textbook's language ({language}). Use ONLY facts from these textbook excerpts:

{joined}

Rules:
- Write exactly {body.count} questions of these types: {", ".join(body.kinds)}.
- Every question must be answerable from ONE excerpt. Set "source" to that excerpt's label (e.g. "p12"). Never invent a label.
- single_choice: 3–4 plausible options, exactly one correct, "answer_index" is its 0-based position.
- true_false: a clear statement; "answer_true" is true or false.
- short_answer: a one-word or short-phrase answer; list accepted spellings in "accepted_answers".
- "explanation": one or two simple sentences a student can learn from.
- No trick questions, no "all of the above".
Respond with ONLY JSON: {{"questions": [{{"kind": "single_choice", "stem": "...", "options": ["..."], "answer_index": 0, "answer_true": null, "accepted_answers": [], "explanation": "...", "source": "p12"}}]}}"""


@router.post("/chapters/{chapter_id}/draft-questions", response_model=DraftOut, status_code=status.HTTP_201_CREATED)
def draft_questions(chapter_id: str, body: DraftIn, request: Request, ctx: AuthContext = Depends(require_permission("content:create")),
                    db: Session = Depends(get_db), selector: ProviderSelector = Depends(get_selector)) -> DraftOut:
    ch, v, tb = _chapter_book(db, chapter_id)
    if ch.review_status != "approved":
        raise HTTPException(status.HTTP_409_CONFLICT, "Approve the chapter first so its pages are checked.")
    if not licence_ok(db, tb):
        raise HTTPException(status.HTTP_409_CONFLICT, "Record the textbook's licence before making questions from it.")
    if not limiter.hit(f"draftq:{ctx.user.id}", 20, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many drafts this hour. Please try again later.")
    chunks = db.scalars(select(DocumentChunk).where(DocumentChunk.chapter_id == ch.id).order_by(DocumentChunk.ordinal).limit(12)).all()
    if not chunks:
        raise HTTPException(status.HTTP_409_CONFLICT, "This chapter has no text to make questions from.")
    excerpts = [(label_for(c, i), c.text[:1200]) for i, c in enumerate(chunks)]
    pages = {label: c.page for (label, _), c in zip(excerpts, chunks, strict=True)}
    providers = selector.select(db, minor=False, workload="practice")
    if not providers:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No AI provider is available right now.")
    try:
        result, provider = call_structured(db, providers, user_id=ctx.user.id, system=_draft_prompt(_gs_label(db, tb.grade_subject_id), ch, body, excerpts, tb.language),
                                           turns=[ChatTurn("user", "Write the questions now.")], schema=DraftSet, workload="practice", max_tokens=2500)
    except TutorUnavailable:
        db.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The AI could not write questions right now. Please try again.") from None

    created, rejected = [], 0
    for item in result.questions:
        if item.source not in pages or item.kind not in body.kinds:
            rejected += 1
            continue
        answer = {"index": item.answer_index} if item.kind == "single_choice" else {"value": item.answer_true} if item.kind == "true_false" else {"accepted": item.accepted_answers}
        try:
            options, answer = validate_question(item.kind, item.options, answer)
        except InvalidQuestion:
            rejected += 1
            continue
        q = Question(grade_subject_id=tb.grade_subject_id, chapter_id=ch.id, kind=item.kind, language=tb.language, stem=item.stem, options=options,
                     answer=answer, explanation=item.explanation, difficulty=body.difficulty, origin="ai_draft", source_page=pages[item.source],
                     created_by=ctx.user.id, review_comment=f"AI draft ({provider.name}) from {page_label(item.source)}. Check it against the book.")
        db.add(q)
        created.append(q)
    db.flush()
    audit.record(db, "question.ai_drafted", actor_user_id=ctx.user.id, target_type="chapter", target_id=ch.id, request=request,
                 details={"created": len(created), "rejected": rejected, "provider": provider.name})
    db.commit()
    return DraftOut(created=[question_out(db, q) for q in created], rejected=rejected)


# --- Assessments ---------------------------------------------------------------------------------
class AssessmentIn(StrictModel):
    grade_subject_id: str
    title: str = Field(min_length=3, max_length=255)
    kind: Literal["quiz", "mock_exam", "competition"] = "quiz"  # competition: only reachable through a competition
    instructions: str = Field(default="", max_length=3000)
    time_limit_minutes: int | None = Field(default=None, ge=1, le=300)
    pass_percent: int = Field(default=50, ge=0, le=100)
    show_answers_after: bool = True


class ItemIn(StrictModel):
    question_id: str
    points: int = Field(default=1, ge=1, le=20)


class AssessmentOut(BaseModel):
    id: str
    grade_subject_id: str
    grade_subject: str
    title: str
    kind: str
    instructions: str
    time_limit_minutes: int | None
    pass_percent: int
    show_answers_after: bool
    status: str
    created_by: str | None
    published_at: datetime | None
    items: list[dict[str, Any]]  # {question_id, points, stem, kind, review_status}
    max_score: int


def assessment_out(db: Session, a: Assessment) -> AssessmentOut:
    items = []
    for x in db.scalars(select(AssessmentQuestion).where(AssessmentQuestion.assessment_id == a.id).order_by(AssessmentQuestion.position)):
        q = db.get(Question, x.question_id)
        items.append({"question_id": x.question_id, "points": x.points, "stem": q.stem if q else "", "kind": q.kind if q else "",
                      "review_status": q.review_status if q else "missing"})
    return AssessmentOut(id=a.id, grade_subject_id=a.grade_subject_id, grade_subject=_gs_label(db, a.grade_subject_id), title=a.title, kind=a.kind,
                         instructions=a.instructions, time_limit_minutes=a.time_limit_minutes, pass_percent=a.pass_percent,
                         show_answers_after=a.show_answers_after, status=a.status, created_by=a.created_by, published_at=a.published_at,
                         items=items, max_score=sum(i["points"] for i in items))


def _draft_assessment(db: Session, assessment_id: str) -> Assessment:
    a = db.get(Assessment, assessment_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exam not found.")
    if a.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, "Published exams can't be changed. Archive it and make a new one.")
    return a


@router.get("/assessments", response_model=list[AssessmentOut])
def list_assessments(ctx: AuthContext = Depends(_staff), db: Session = Depends(get_db)) -> list[AssessmentOut]:
    return [assessment_out(db, a) for a in db.scalars(select(Assessment).order_by(Assessment.updated_at.desc()).limit(200))]


@router.post("/assessments", response_model=AssessmentOut, status_code=status.HTTP_201_CREATED)
def create_assessment(body: AssessmentIn, ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> AssessmentOut:
    _check_links(db, body.grade_subject_id, None)
    a = Assessment(**body.model_dump(), created_by=ctx.user.id)
    db.add(a)
    db.commit()
    return assessment_out(db, a)


@router.patch("/assessments/{assessment_id}", response_model=AssessmentOut)
def edit_assessment(assessment_id: str, body: AssessmentIn, ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> AssessmentOut:
    a = _draft_assessment(db, assessment_id)
    _own_assessment_or_reviewer(ctx, a)
    _check_links(db, body.grade_subject_id, None)
    if body.grade_subject_id != a.grade_subject_id and db.scalar(select(AssessmentQuestion.id).where(AssessmentQuestion.assessment_id == a.id).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Remove the questions before changing the grade or subject.")
    for k, val in body.model_dump().items():
        setattr(a, k, val)
    db.commit()
    return assessment_out(db, a)


@router.put("/assessments/{assessment_id}/questions", response_model=AssessmentOut)
def set_questions(assessment_id: str, items: list[ItemIn], ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> AssessmentOut:
    a = _draft_assessment(db, assessment_id)
    _own_assessment_or_reviewer(ctx, a)
    if len(items) > 200 or len({i.question_id for i in items}) != len(items):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Each question can appear once (up to 200).")
    for i in items:
        q = db.get(Question, i.question_id)
        if q is None or q.grade_subject_id != a.grade_subject_id or q.review_status == "retired":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Every question must be active and from the exam's grade and subject.")
    db.query(AssessmentQuestion).filter(AssessmentQuestion.assessment_id == a.id).delete()
    for pos, i in enumerate(items, start=1):
        db.add(AssessmentQuestion(assessment_id=a.id, question_id=i.question_id, position=pos, points=i.points))
    a.updated_at = utcnow()
    db.commit()
    return assessment_out(db, a)


@router.post("/assessments/{assessment_id}/publish", response_model=AssessmentOut)
def publish_assessment(assessment_id: str, request: Request, ctx: AuthContext = Depends(require_permission("content:publish")),
                       db: Session = Depends(get_db)) -> AssessmentOut:
    a = _draft_assessment(db, assessment_id)
    out = assessment_out(db, a)
    if not out.items:
        raise HTTPException(status.HTTP_409_CONFLICT, "Add at least one question first.")
    if any(i["review_status"] != "approved" for i in out.items):
        raise HTTPException(status.HTTP_409_CONFLICT, "Every question must be approved by a reviewer before publishing.")
    a.status, a.published_by, a.published_at = "published", ctx.user.id, utcnow()
    audit.record(db, "assessment.published", actor_user_id=ctx.user.id, target_type="assessment", target_id=a.id, request=request)
    db.commit()
    return assessment_out(db, a)


@router.post("/assessments/{assessment_id}/archive", response_model=AssessmentOut)
def archive_assessment(assessment_id: str, request: Request, ctx: AuthContext = Depends(require_permission("content:publish")),
                       db: Session = Depends(get_db)) -> AssessmentOut:
    a = db.get(Assessment, assessment_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exam not found.")
    a.status = "archived"
    audit.record(db, "assessment.archived", actor_user_id=ctx.user.id, target_type="assessment", target_id=a.id, request=request)
    db.commit()
    return assessment_out(db, a)
