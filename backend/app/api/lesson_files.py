"""Lesson files: worksheets and notes a tutor shares with a lesson (or a whole group lesson).

- Only the tutor uploads. PDF, Word (.docx), JPG or PNG, up to 10 MB; PDFs with scripts or forms are refused and files are
  virus-scanned when a scanner is set up (as for all uploads).
- The student, a child's parent or guardian, and the tutor can download. In a group lesson, everyone with a confirmed seat.
- From when the lesson is confirmed until 30 days after it. Up to 10 files a lesson.
- The tutor can remove a file. Students and parents can report one (the usual Report button), like any content.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.marketplace import _call_role
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.i18n import message_of, tx
from app.models.base import as_utc, utcnow
from app.models.family import ParentChildLink
from app.models.marketplace import Booking, GroupLesson, LessonFile, TutorProfile
from app.models.school import StoredFile
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.school.uploads import UploadRejected, content_disposition, safe_display_name, validate_upload
from app.services import audit, family
from app.services.notices import iso, notify
from app.services.storage import get_storage

router = APIRouter(tags=["lesson files"])

MAX_MB = 10
MAX_FILES = 10
DAYS_AFTER = 30
CONFIRMED = ("paid", "not_required")


class LessonFileOut(BaseModel):
    id: str
    name: str
    size_bytes: int
    content_type: str
    created_at: datetime
    for_group: bool
    can_delete: bool


def _out(db: Session, lf: LessonFile, f: StoredFile, tutor: bool) -> LessonFileOut:
    return LessonFileOut(id=lf.id, name=f.original_name, size_bytes=f.size_bytes, content_type=f.content_type, created_at=as_utc(lf.created_at),
                         for_group=lf.group_id is not None, can_delete=tutor)


def files_for(db: Session, b: Booking, tutor: bool) -> list[LessonFileOut]:
    """The files of a lesson: its own, and its group's for a seat in a group lesson."""
    cond = [LessonFile.booking_id == b.id] + ([LessonFile.group_id == b.group_id] if b.group_id else [])
    rows = db.execute(select(LessonFile, StoredFile).join(StoredFile, StoredFile.id == LessonFile.file_id).where(or_(*cond)).order_by(LessonFile.created_at)).all()
    return [_out(db, lf, f, tutor) for lf, f in rows]


def _open(b: Booking) -> bool:
    """Files can be shared and read while the lesson is confirmed, and for 30 days after it."""
    return b.status in ("accepted", "completed") and b.payment_status in CONFIRMED and utcnow() < as_utc(b.end_at) + timedelta(days=DAYS_AFTER)


async def _read(file: UploadFile) -> tuple[bytes, object]:
    data = await file.read(MAX_MB * 1024 * 1024 + 1)
    try:
        checked = validate_upload(data, allow_images=True, allow_text=False, max_mb=MAX_MB)
    except UploadRejected as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message_of(e)) from None
    return data, checked


def _store(db: Session, data: bytes, checked, name: str, user_id: str) -> StoredFile:  # noqa: ANN001
    key = get_storage().save(data, checked.suffix)
    f = StoredFile(storage_key=key, original_name=safe_display_name(name or f"lesson-file{checked.suffix}"), content_type=checked.content_type,
                   size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), scan_status=checked.scan_status, uploaded_by=user_id)
    db.add(f)
    db.flush()
    return f


def _tell(db: Session, b: Booking, tutor: str) -> None:
    """One notice per lesson per hour, to the adult student or the child's parent."""
    params = {"tutor": tutor, "subject": b.subject, "when": iso(b.start_at)}
    if family.is_minor(db, b.student_user_id):
        parent = b.guardian_user_id or db.scalar(select(ParentChildLink.parent_user_id).where(
            ParentChildLink.child_user_id == b.student_user_id, ParentChildLink.status == "active").limit(1))
        if parent:
            notify(db, db.get(User, parent), "lesson.child_files", **params)
    else:
        notify(db, db.get(User, b.student_user_id), "lesson.files", **params)


def _recent(db: Session, *, booking_id: str | None = None, group_id: str | None = None, but: str) -> bool:
    cond = LessonFile.booking_id == booking_id if booking_id else LessonFile.group_id == group_id
    return db.scalar(select(LessonFile.id).where(cond, LessonFile.id != but, LessonFile.created_at > utcnow() - timedelta(hours=1)).limit(1)) is not None


def _limits(db: Session, user_id: str, count: int) -> None:
    if count >= MAX_FILES:
        raise HTTPException(status.HTTP_409_CONFLICT, tx("A lesson can have up to {n} files.", n=MAX_FILES))
    if not limiter.hit(f"lessonfile:{user_id}", 30, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many uploads. Please try again tomorrow.")


# --- One lesson ----------------------------------------------------------------------------------
@router.get("/bookings/{booking_id}/files", response_model=list[LessonFileOut])
def lesson_files(booking_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[LessonFileOut]:
    b = db.get(Booking, booking_id)
    role = _call_role(db, b, ctx.user.id) if b else None
    if b is None or role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    return files_for(db, b, role == "tutor") if b.status in ("accepted", "completed") else []


@router.post("/bookings/{booking_id}/files", response_model=LessonFileOut, status_code=status.HTTP_201_CREATED)
async def share_file(booking_id: str, request: Request, file: UploadFile = File(...), ctx: AuthContext = Depends(require_permission("tutor:teach")),
                     db: Session = Depends(get_db)) -> LessonFileOut:
    b = db.get(Booking, booking_id)
    t = db.get(TutorProfile, b.tutor_profile_id) if b else None
    if b is None or t is None or t.user_id != ctx.user.id or b.status == "pending_guardian":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    if not _open(b):
        raise HTTPException(status.HTTP_409_CONFLICT, tx("Files can be shared once a lesson is confirmed, until {days} days after it.", days=DAYS_AFTER))
    _limits(db, ctx.user.id, db.scalar(select(func.count(LessonFile.id)).where(LessonFile.booking_id == b.id)) or 0)
    data, checked = await _read(file)
    f = _store(db, data, checked, file.filename or "", ctx.user.id)
    lf = LessonFile(booking_id=b.id, file_id=f.id, uploaded_by=ctx.user.id)
    db.add(lf)
    db.flush()
    audit.record(db, "lesson.file_shared", actor_user_id=ctx.user.id, target_type="booking", target_id=b.id, request=request, details={"size": len(data)})
    db.commit()
    if not _recent(db, booking_id=b.id, but=lf.id):
        _tell(db, b, ctx.user.profile.full_name)
    return _out(db, lf, f, True)


# --- A group lesson ------------------------------------------------------------------------------
def _my_group(db: Session, user_id: str, group_id: str) -> GroupLesson:
    t = db.scalar(select(TutorProfile).where(TutorProfile.user_id == user_id))
    g = db.get(GroupLesson, group_id)
    if t is None or g is None or g.tutor_profile_id != t.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group lesson not found.")
    return g


@router.get("/tutors/me/groups/{group_id}/files", response_model=list[LessonFileOut])
def group_files(group_id: str, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> list[LessonFileOut]:
    g = _my_group(db, ctx.user.id, group_id)
    rows = db.execute(select(LessonFile, StoredFile).join(StoredFile, StoredFile.id == LessonFile.file_id).where(LessonFile.group_id == g.id)
                      .order_by(LessonFile.created_at)).all()
    return [_out(db, lf, f, True) for lf, f in rows]


@router.post("/tutors/me/groups/{group_id}/files", response_model=LessonFileOut, status_code=status.HTTP_201_CREATED)
async def share_group_file(group_id: str, request: Request, file: UploadFile = File(...), ctx: AuthContext = Depends(require_permission("tutor:teach")),
                           db: Session = Depends(get_db)) -> LessonFileOut:
    g = _my_group(db, ctx.user.id, group_id)
    if g.status == "cancelled" or utcnow() >= as_utc(g.end_at) + timedelta(days=DAYS_AFTER):
        raise HTTPException(status.HTTP_409_CONFLICT, tx("Files can be shared once a lesson is confirmed, until {days} days after it.", days=DAYS_AFTER))
    _limits(db, ctx.user.id, db.scalar(select(func.count(LessonFile.id)).where(LessonFile.group_id == g.id)) or 0)
    data, checked = await _read(file)
    f = _store(db, data, checked, file.filename or "", ctx.user.id)
    lf = LessonFile(group_id=g.id, file_id=f.id, uploaded_by=ctx.user.id)
    db.add(lf)
    db.flush()
    audit.record(db, "lesson.file_shared", actor_user_id=ctx.user.id, target_type="group_lesson", target_id=g.id, request=request, details={"size": len(data)})
    db.commit()
    if not _recent(db, group_id=g.id, but=lf.id):
        for b in db.scalars(select(Booking).where(Booking.group_id == g.id, Booking.status.in_(("accepted", "completed")), Booking.payment_status.in_(CONFIRMED))):
            _tell(db, b, ctx.user.profile.full_name)
    return _out(db, lf, f, True)


# --- Download and remove -------------------------------------------------------------------------
def _may_read(db: Session, lf: LessonFile, user_id: str) -> tuple[bool, bool]:
    """(can read, is the tutor)."""
    if lf.booking_id:
        b = db.get(Booking, lf.booking_id)
        role = _call_role(db, b, user_id) if b else None
        return (role is not None and (role == "tutor" or _open(b)), role == "tutor")  # type: ignore[arg-type]
    g = db.get(GroupLesson, lf.group_id) if lf.group_id else None
    if g is None:
        return False, False
    t = db.get(TutorProfile, g.tutor_profile_id)
    if t is not None and t.user_id == user_id:
        return True, True
    for b in db.scalars(select(Booking).where(Booking.group_id == g.id)):
        if _open(b) and _call_role(db, b, user_id) in ("student", "guardian"):
            return True, False
    return False, False


@router.get("/lesson-files/{file_id}")
def download(file_id: str, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> Response:
    lf = db.get(LessonFile, file_id)
    ok, _ = _may_read(db, lf, ctx.user.id) if lf else (False, False)
    f = db.get(StoredFile, lf.file_id) if lf and ok else None
    if f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found.")
    if not limiter.hit(f"lessonfile-dl:{ctx.user.id}", 200, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please try again later.")
    data = get_storage().read(f.storage_key)
    return Response(content=data, media_type=f.content_type, headers={
        "Content-Disposition": content_disposition("attachment", f.original_name), "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store", "Content-Security-Policy": "default-src 'none'; sandbox"})


@router.delete("/lesson-files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove(file_id: str, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> None:
    lf = db.get(LessonFile, file_id)
    ok, tutor = _may_read(db, lf, ctx.user.id) if lf else (False, False)
    if lf is None or not (ok and tutor):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found.")
    f = db.get(StoredFile, lf.file_id)
    db.delete(lf)
    db.flush()
    if f is not None:
        get_storage().delete(f.storage_key)
        db.delete(f)
    audit.record(db, "lesson.file_removed", actor_user_id=ctx.user.id, target_type="lesson_file", target_id=file_id, request=request)
    db.commit()

