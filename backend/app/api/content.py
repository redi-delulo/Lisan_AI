"""Content workspace: curriculum structure, textbook uploads and review, lessons.

Upload pipeline (master prompt §12): upload → validation (size, signature, active
content, optional virus scan) → private storage → text extraction → proposed
chapters → reviewer confirms chapters → publish (licence required) → students.
"""
from __future__ import annotations

import hashlib

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.config import get_settings
from app.core.db import SessionLocal, get_db
from app.core.rate_limit import limiter
from app.models.base import utcnow
from app.models.school import Chapter, Curriculum, DocumentChunk, Grade, GradeSubject, Lesson, StoredFile, Subject, Textbook, TextbookVersion
from app.models.siltigna import PUBLISHABLE_LICENSES, ContentSource
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.school.service import assign_chunks, process_version
from app.school.uploads import UploadRejected, safe_display_name, validate_upload
from app.services import audit
from app.services.storage import get_storage
from app.i18n import message_of, tx

router = APIRouter(prefix="/content", tags=["content"])


def _staff(ctx: AuthContext = Depends(current_auth)) -> AuthContext:
    if not ({"content:create", "content:review", "curriculum:manage"} & ctx.permissions):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to do this.")
    return ctx


# --- Curriculum ---------------------------------------------------------------------------
class SubjectOut(BaseModel):
    id: str
    key: str
    name: str
    name_am: str


class GradeOut(BaseModel):
    id: str
    number: int
    name: str
    subjects: list[dict]  # [{grade_subject_id, subject: SubjectOut}]


class CurriculumOut(BaseModel):
    id: str
    key: str
    name: str
    version_label: str
    region: str | None
    is_active: bool
    grades: list[GradeOut]


class CurriculumTree(BaseModel):
    curricula: list[CurriculumOut]
    subjects: list[SubjectOut]


def _subject_out(s: Subject) -> SubjectOut:
    return SubjectOut(id=s.id, key=s.key, name=s.name, name_am=s.name_am)


def curriculum_tree(db: Session) -> CurriculumTree:
    subjects = {s.id: s for s in db.scalars(select(Subject).order_by(Subject.name))}
    out = []
    for c in db.scalars(select(Curriculum).order_by(Curriculum.created_at)):
        grades = []
        for g in db.scalars(select(Grade).where(Grade.curriculum_id == c.id).order_by(Grade.number)):
            links = db.scalars(select(GradeSubject).where(GradeSubject.grade_id == g.id)).all()
            subs = sorted(({"grade_subject_id": gs.id, "subject": _subject_out(subjects[gs.subject_id]).model_dump()} for gs in links), key=lambda x: x["subject"]["name"])
            grades.append(GradeOut(id=g.id, number=g.number, name=g.name, subjects=subs))
        out.append(CurriculumOut(id=c.id, key=c.key, name=c.name, version_label=c.version_label, region=c.region, is_active=c.is_active, grades=grades))
    return CurriculumTree(curricula=out, subjects=[_subject_out(s) for s in subjects.values()])


@router.get("/curriculum", response_model=CurriculumTree)
def get_curriculum(ctx: AuthContext = Depends(_staff), db: Session = Depends(get_db)) -> CurriculumTree:
    return curriculum_tree(db)


class SubjectIn(StrictModel):
    key: str = Field(pattern=r"^[a-z0-9][a-z0-9\-]{1,47}$")
    name: str = Field(min_length=2, max_length=100)
    name_am: str = Field(default="", max_length=100)


@router.post("/subjects", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(body: SubjectIn, request: Request, ctx: AuthContext = Depends(require_permission("curriculum:manage")), db: Session = Depends(get_db)) -> SubjectOut:
    if db.scalar(select(Subject.id).where(Subject.key == body.key)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A subject with this key already exists.")
    s = Subject(key=body.key, name=body.name, name_am=body.name_am)
    db.add(s)
    audit.record(db, "curriculum.subject_created", actor_user_id=ctx.user.id, target_type="subject", target_id=body.key, request=request)
    db.commit()
    return _subject_out(s)


class AssignIn(StrictModel):
    subject_id: str = Field(min_length=1, max_length=64)


@router.post("/grades/{grade_id}/subjects", status_code=status.HTTP_201_CREATED)
def assign_subject(grade_id: str, body: AssignIn, request: Request, ctx: AuthContext = Depends(require_permission("curriculum:manage")), db: Session = Depends(get_db)) -> dict:
    """An administrator confirms that this subject is taught in this grade."""
    if db.get(Grade, grade_id) is None or db.get(Subject, body.subject_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Grade or subject not found.")
    if db.scalar(select(GradeSubject.id).where(GradeSubject.grade_id == grade_id, GradeSubject.subject_id == body.subject_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "This subject is already assigned to the grade.")
    gs = GradeSubject(grade_id=grade_id, subject_id=body.subject_id, assigned_by=ctx.user.id)
    db.add(gs)
    audit.record(db, "curriculum.subject_assigned", actor_user_id=ctx.user.id, target_type="grade", target_id=grade_id, request=request, details={"subject_id": body.subject_id})
    db.commit()
    return {"grade_subject_id": gs.id}


@router.delete("/grade-subjects/{gs_id}", status_code=status.HTTP_204_NO_CONTENT)
def unassign_subject(gs_id: str, request: Request, ctx: AuthContext = Depends(require_permission("curriculum:manage")), db: Session = Depends(get_db)) -> None:
    gs = db.get(GradeSubject, gs_id)
    if gs is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
    if db.scalar(select(Textbook.id).where(Textbook.grade_subject_id == gs_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "This grade subject has textbooks. Remove them first.")
    db.delete(gs)
    audit.record(db, "curriculum.subject_unassigned", actor_user_id=ctx.user.id, target_type="grade_subject", target_id=gs_id, request=request)
    db.commit()


# --- Textbooks --------------------------------------------------------------------------------
class SourceInfoIn(StrictModel):
    title: str = Field(min_length=2, max_length=255)
    author: str = Field(default="", max_length=255)
    publisher: str = Field(default="", max_length=255)
    year: int | None = Field(default=None, ge=1900, le=2100)


class TextbookIn(StrictModel):
    grade_subject_id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=255)
    language: str = Field(default="en", pattern=r"^(en|am|ar|sil|om|ti|so)$")
    source: SourceInfoIn
    allow_student_download: bool = False


class VersionOut(BaseModel):
    id: str
    version_number: int
    status: str
    page_count: int | None
    error: str | None
    file_name: str
    scan_status: str
    chapters: int
    approved_chapters: int


class TextbookOut(BaseModel):
    id: str
    grade_subject_id: str
    grade: int
    subject: str
    title: str
    language: str
    source_id: str
    source_title: str
    license_status: str
    allow_student_download: bool
    versions: list[VersionOut]


def _version_out(db: Session, v: TextbookVersion) -> VersionOut:
    f = db.get(StoredFile, v.file_id)
    counts = dict(db.execute(select(Chapter.review_status, func.count(Chapter.id)).where(Chapter.textbook_version_id == v.id).group_by(Chapter.review_status)).all())
    return VersionOut(id=v.id, version_number=v.version_number, status=v.status, page_count=v.page_count, error=v.error,
                      file_name=f.original_name if f else "", scan_status=f.scan_status if f else "", chapters=sum(counts.values()),
                      approved_chapters=counts.get("approved", 0))


def textbook_out(db: Session, tb: Textbook) -> TextbookOut:
    gs = db.get(GradeSubject, tb.grade_subject_id)
    grade = db.get(Grade, gs.grade_id) if gs else None
    subject = db.get(Subject, gs.subject_id) if gs else None
    src = db.get(ContentSource, tb.source_id)
    versions = db.scalars(select(TextbookVersion).where(TextbookVersion.textbook_id == tb.id).order_by(TextbookVersion.version_number.desc())).all()
    return TextbookOut(id=tb.id, grade_subject_id=tb.grade_subject_id, grade=grade.number if grade else 0, subject=subject.name if subject else "",
                       title=tb.title, language=tb.language, source_id=tb.source_id, source_title=src.title if src else "",
                       license_status=src.license_status if src else "", allow_student_download=tb.allow_student_download,
                       versions=[_version_out(db, v) for v in versions])


@router.get("/textbooks", response_model=list[TextbookOut])
def list_textbooks(ctx: AuthContext = Depends(_staff), db: Session = Depends(get_db)) -> list[TextbookOut]:
    return [textbook_out(db, tb) for tb in db.scalars(select(Textbook).order_by(Textbook.created_at.desc()))]


@router.post("/textbooks", response_model=TextbookOut, status_code=status.HTTP_201_CREATED)
def create_textbook(body: TextbookIn, request: Request, ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> TextbookOut:
    if db.get(GradeSubject, body.grade_subject_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Grade subject not found. An administrator must assign the subject to the grade first.")
    src = ContentSource(key=f"textbook-{hashlib.sha256((body.source.title + utcnow().isoformat()).encode()).hexdigest()[:16]}",
                        title=body.source.title, author=body.source.author, publisher=body.source.publisher, year=body.source.year,
                        kind="textbook", license_status="pending_permission",
                        license_notes="Needs a licence or written permission before students can see it.")
    db.add(src)
    db.flush()
    tb = Textbook(grade_subject_id=body.grade_subject_id, title=body.title, language=body.language, source_id=src.id,
                  allow_student_download=body.allow_student_download, created_by=ctx.user.id)
    db.add(tb)
    audit.record(db, "content.textbook_created", actor_user_id=ctx.user.id, target_type="textbook", target_id=tb.id, request=request)
    db.commit()
    return textbook_out(db, tb)


def _process_in_background(version_id: str) -> None:
    with SessionLocal() as db:
        process_version(db, version_id)


@router.post("/textbooks/{textbook_id}/versions", response_model=VersionOut, status_code=status.HTTP_202_ACCEPTED)
async def upload_version(textbook_id: str, request: Request, background: BackgroundTasks, file: UploadFile = File(...),
                         ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> VersionOut:
    tb = db.get(Textbook, textbook_id)
    if tb is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Textbook not found.")
    if not limiter.hit(f"upload:{ctx.user.id}", 20, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many uploads. Please wait.")
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)  # read at most limit+1 bytes
    try:
        checked = validate_upload(data)
    except UploadRejected as exc:
        audit.record(db, "content.upload_rejected", actor_user_id=ctx.user.id, target_type="textbook", target_id=tb.id, request=request, details={"reason": str(exc)})
        db.commit()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message_of(exc)) from None
    key = get_storage().save(data, checked.suffix)
    stored = StoredFile(storage_key=key, original_name=safe_display_name(file.filename or ""), content_type=checked.content_type,
                        size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), scan_status=checked.scan_status, uploaded_by=ctx.user.id)
    db.add(stored)
    db.flush()
    number = (db.scalar(select(func.max(TextbookVersion.version_number)).where(TextbookVersion.textbook_id == tb.id)) or 0) + 1
    v = TextbookVersion(textbook_id=tb.id, version_number=number, file_id=stored.id, status="processing", uploaded_by=ctx.user.id)
    db.add(v)
    audit.record(db, "content.textbook_uploaded", actor_user_id=ctx.user.id, target_type="textbook_version", target_id=v.id, request=request,
                 details={"sha256": stored.sha256, "size": stored.size_bytes, "scan": stored.scan_status})
    db.commit()
    background.add_task(_process_in_background, v.id)
    return _version_out(db, v)


class ChapterOut(BaseModel):
    id: str
    number: int
    title: str
    start_page: int | None
    end_page: int | None
    review_status: str
    passages: int
    preview: str


class VersionDetail(BaseModel):
    version: VersionOut
    textbook: TextbookOut
    chapters: list[ChapterOut]


def _chapter_out(db: Session, ch: Chapter) -> ChapterOut:
    chunks = db.scalars(select(DocumentChunk).where(DocumentChunk.chapter_id == ch.id).order_by(DocumentChunk.ordinal)).all()
    return ChapterOut(id=ch.id, number=ch.number, title=ch.title, start_page=ch.start_page, end_page=ch.end_page,
                      review_status=ch.review_status, passages=len(chunks), preview=(chunks[0].text[:300] if chunks else ""))


@router.get("/versions/{version_id}", response_model=VersionDetail)
def version_detail(version_id: str, ctx: AuthContext = Depends(_staff), db: Session = Depends(get_db)) -> VersionDetail:
    v = db.get(TextbookVersion, version_id)
    if v is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Version not found.")
    tb = db.get(Textbook, v.textbook_id)
    chapters = db.scalars(select(Chapter).where(Chapter.textbook_version_id == v.id).order_by(Chapter.number)).all()
    return VersionDetail(version=_version_out(db, v), textbook=textbook_out(db, tb), chapters=[_chapter_out(db, c) for c in chapters])  # type: ignore[arg-type]


class ChapterIn(StrictModel):
    number: int | None = Field(default=None, ge=1, le=200)
    title: str | None = Field(default=None, min_length=1, max_length=255)
    start_page: int | None = Field(default=None, ge=1)
    end_page: int | None = Field(default=None, ge=1)
    review_status: str | None = Field(default=None, pattern="^(proposed|approved|rejected)$")


def _check_editable(v: TextbookVersion) -> None:
    if v.status not in ("ready_for_review",):
        raise HTTPException(status.HTTP_409_CONFLICT, "Chapters can only be changed while the version is waiting for review.")


@router.patch("/chapters/{chapter_id}", response_model=ChapterOut)
def update_chapter(chapter_id: str, body: ChapterIn, ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db)) -> ChapterOut:
    ch = db.get(Chapter, chapter_id)
    if ch is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chapter not found.")
    v = db.get(TextbookVersion, ch.textbook_version_id)
    _check_editable(v)  # type: ignore[arg-type]
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(ch, field, value)
    if ch.start_page and ch.end_page and ch.end_page < ch.start_page:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The end page must be after the start page.")
    if v and v.page_count and ((ch.start_page or 0) > v.page_count or (ch.end_page or 0) > v.page_count):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("This book has {n} pages.", n=v.page_count))
    if body.review_status:
        ch.reviewed_by = ctx.user.id
    db.flush()
    assign_chunks(db, ch.textbook_version_id)
    db.commit()
    return _chapter_out(db, ch)


@router.post("/versions/{version_id}/chapters", response_model=ChapterOut, status_code=status.HTTP_201_CREATED)
def add_chapter(version_id: str, body: ChapterIn, ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db)) -> ChapterOut:
    v = db.get(TextbookVersion, version_id)
    if v is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Version not found.")
    _check_editable(v)
    if not body.number or not body.title:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Chapter number and title are required.")
    if db.scalar(select(Chapter.id).where(Chapter.textbook_version_id == v.id, Chapter.number == body.number)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A chapter with this number already exists.")
    ch = Chapter(textbook_version_id=v.id, number=body.number, title=body.title, start_page=body.start_page, end_page=body.end_page, review_status="proposed")
    db.add(ch)
    db.flush()
    assign_chunks(db, v.id)
    db.commit()
    return _chapter_out(db, ch)


class DecisionIn(StrictModel):
    comment: str = Field(default="", max_length=1000)


@router.post("/versions/{version_id}/publish", response_model=VersionOut)
def publish_version(version_id: str, request: Request, ctx: AuthContext = Depends(require_permission("content:publish")), db: Session = Depends(get_db)) -> VersionOut:
    v = db.get(TextbookVersion, version_id)
    if v is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Version not found.")
    if v.status != "ready_for_review":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only a version waiting for review can be published.")
    tb = db.get(Textbook, v.textbook_id)
    src = db.get(ContentSource, tb.source_id) if tb else None
    if src is None or src.license_status not in PUBLISHABLE_LICENSES:
        raise HTTPException(status.HTTP_409_CONFLICT, "Record the licence or written permission for this textbook before publishing it.")
    if not db.scalar(select(Chapter.id).where(Chapter.textbook_version_id == v.id, Chapter.review_status == "approved")):
        raise HTTPException(status.HTTP_409_CONFLICT, "Approve at least one chapter before publishing.")
    for old in db.scalars(select(TextbookVersion).where(TextbookVersion.textbook_id == v.textbook_id, TextbookVersion.status == "published")):
        old.status = "archived"
    v.status, v.published_by, v.published_at = "published", ctx.user.id, utcnow()
    audit.record(db, "content.textbook_published", actor_user_id=ctx.user.id, target_type="textbook_version", target_id=v.id, request=request)
    db.commit()
    return _version_out(db, v)


@router.post("/versions/{version_id}/reject", response_model=VersionOut)
def reject_version(version_id: str, body: DecisionIn, request: Request, ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db)) -> VersionOut:
    v = db.get(TextbookVersion, version_id)
    if v is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Version not found.")
    if v.status not in ("ready_for_review", "failed"):
        raise HTTPException(status.HTTP_409_CONFLICT, "This version cannot be rejected now.")
    v.status, v.error = "rejected", body.comment or v.error
    audit.record(db, "content.textbook_rejected", actor_user_id=ctx.user.id, target_type="textbook_version", target_id=v.id, request=request)
    db.commit()
    return _version_out(db, v)


@router.get("/sources/textbooks")
def textbook_sources(ctx: AuthContext = Depends(_staff), db: Session = Depends(get_db)) -> list[dict]:
    return [{"id": s.id, "title": s.title, "author": s.author, "year": s.year, "license_status": s.license_status, "permission_reference": s.permission_reference}
            for s in db.scalars(select(ContentSource).where(ContentSource.kind == "textbook").order_by(ContentSource.created_at))]


# --- Lessons ----------------------------------------------------------------------------------
class LessonIn(StrictModel):
    title: str = Field(min_length=2, max_length=255)
    objectives: str = Field(default="", max_length=2000)
    body: str = Field(min_length=10, max_length=30000)


class LessonOut(BaseModel):
    id: str
    chapter_id: str
    number: int
    title: str
    objectives: str
    body: str
    review_status: str
    review_comment: str
    version: int
    created_by: str | None


def lesson_out(lesson: Lesson) -> LessonOut:
    return LessonOut(id=lesson.id, chapter_id=lesson.chapter_id, number=lesson.number, title=lesson.title, objectives=lesson.objectives, body=lesson.body,
                     review_status=lesson.review_status, review_comment=lesson.review_comment, version=lesson.version, created_by=lesson.created_by)


@router.get("/chapters/{chapter_id}/lessons", response_model=list[LessonOut])
def chapter_lessons(chapter_id: str, ctx: AuthContext = Depends(_staff), db: Session = Depends(get_db)) -> list[LessonOut]:
    return [lesson_out(lesson) for lesson in db.scalars(select(Lesson).where(Lesson.chapter_id == chapter_id).order_by(Lesson.number))]


@router.post("/chapters/{chapter_id}/lessons", response_model=LessonOut, status_code=status.HTTP_201_CREATED)
def create_lesson(chapter_id: str, body: LessonIn, ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> LessonOut:
    if db.get(Chapter, chapter_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chapter not found.")
    number = (db.scalar(select(func.max(Lesson.number)).where(Lesson.chapter_id == chapter_id)) or 0) + 1
    lesson = Lesson(chapter_id=chapter_id, number=number, title=body.title, objectives=body.objectives, body=body.body, created_by=ctx.user.id)
    db.add(lesson)
    db.commit()
    return lesson_out(lesson)


@router.patch("/lessons/{lesson_id}", response_model=LessonOut)
def edit_lesson(lesson_id: str, body: LessonIn, ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> LessonOut:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lesson not found.")
    if lesson.created_by != ctx.user.id and not ctx.can("content:review"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the author or a reviewer can edit this lesson.")
    lesson.title, lesson.objectives, lesson.body = body.title, body.objectives, body.body
    lesson.version += 1
    lesson.review_status = "draft"  # any change needs a new review
    db.commit()
    return lesson_out(lesson)


@router.post("/lessons/{lesson_id}/submit", response_model=LessonOut)
def submit_lesson(lesson_id: str, ctx: AuthContext = Depends(require_permission("content:create")), db: Session = Depends(get_db)) -> LessonOut:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or (lesson.created_by != ctx.user.id and not ctx.can("content:review")):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lesson not found.")
    if lesson.review_status not in ("draft", "needs_changes"):
        raise HTTPException(status.HTTP_409_CONFLICT, "This lesson is already in review or approved.")
    lesson.review_status = "in_review"
    db.commit()
    return lesson_out(lesson)


class LessonReviewIn(StrictModel):
    action: str = Field(pattern="^(approve|needs_changes)$")
    comment: str = Field(default="", max_length=2000)


@router.post("/lessons/{lesson_id}/review", response_model=LessonOut)
def review_lesson(lesson_id: str, body: LessonReviewIn, request: Request, ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db)) -> LessonOut:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lesson not found.")
    if lesson.created_by == ctx.user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Someone else must review your lesson.")  # separation of duties
    if lesson.review_status != "in_review":
        raise HTTPException(status.HTTP_409_CONFLICT, "This lesson is not waiting for review.")
    if body.action == "needs_changes" and not body.comment.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please explain what needs to change.")
    lesson.review_status = "approved" if body.action == "approve" else "needs_changes"
    lesson.review_comment, lesson.reviewed_by = body.comment, ctx.user.id
    audit.record(db, f"content.lesson_{lesson.review_status}", actor_user_id=ctx.user.id, target_type="lesson", target_id=lesson.id, request=request)
    db.commit()
    return lesson_out(lesson)
