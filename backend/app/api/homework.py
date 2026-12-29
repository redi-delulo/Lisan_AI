"""Homework from tutors: set after a lesson, handed in by the student, marked by the tutor, seen by parents.

- The tutor sets homework on a confirmed lesson (or a whole group lesson): a title, what to do and a due date
  (up to 60 days ahead). Up to 5 a lesson.
- The student hands it in: some text and, if they like, one file (PDF, Word, JPG or PNG, up to 10 MB). They can change
  it until it is marked. Late hand-ins are allowed and shown as late.
- The tutor marks it once: an optional score out of 100 and a comment.
- A child's parent or guardian sees the homework, the hand-in and the mark. Notices about a child go to the parent.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.lesson_files import CONFIRMED, _my_group, _open, _read, _store
from app.api.marketplace import _call_role, _first_name
from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.i18n import tx
from app.models.base import as_utc, utcnow
from app.models.family import ParentChildLink
from app.models.marketplace import Booking, GroupLesson, LessonHomework, LessonHomeworkSubmission, TutorProfile
from app.models.school import StoredFile
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.school.uploads import content_disposition
from app.services import audit, family
from app.services.notices import iso, notify
from app.services.storage import get_storage

router = APIRouter(tags=["homework"])

MAX_PER_LESSON = 5
MAX_DAYS_AHEAD = 60
MAX_TEXT = 5000


class HomeworkIn(StrictModel):
    title: str = Field(min_length=2, max_length=120)
    instructions: str = Field(default="", max_length=3000)
    due_at: datetime


class MarkIn(StrictModel):
    score: int | None = Field(default=None, ge=0, le=100)
    feedback: str = Field(default="", max_length=2000)


class SubmissionOut(BaseModel):
    id: str
    student_name: str
    text: str
    file_name: str | None
    submitted_at: datetime
    late: bool
    score: int | None
    feedback: str
    marked_at: datetime | None


class HomeworkOut(BaseModel):
    id: str
    title: str
    instructions: str
    due_at: datetime
    created_at: datetime
    subject: str
    tutor_name: str
    lesson_start: datetime | None
    booking_id: str | None
    for_group: bool
    overdue: bool
    can_submit: bool                      # the student can hand in or change their answer now
    mine: SubmissionOut | None            # the student's (or the child's) hand-in
    submissions: list[SubmissionOut]      # for the tutor: every hand-in
    seats: int                            # for the tutor: how many students should hand it in


def _sub_out(db: Session, s: LessonHomeworkSubmission, h: LessonHomework, tutor_view: bool) -> SubmissionOut:
    st = db.get(User, s.student_user_id)
    f = db.get(StoredFile, s.file_id) if s.file_id else None
    return SubmissionOut(id=s.id, student_name=(_first_name(st) if tutor_view else st.profile.full_name) if st else "", text=s.text,
                         file_name=f.original_name if f else None, submitted_at=as_utc(s.submitted_at), late=as_utc(s.submitted_at) > as_utc(h.due_at),
                         score=s.score, feedback=s.feedback, marked_at=as_utc(s.marked_at) if s.marked_at else None)


def _bookings_of(db: Session, h: LessonHomework) -> list[Booking]:
    """The confirmed lessons this homework is for: its lesson, or every confirmed seat of its group."""
    if h.booking_id:
        b = db.get(Booking, h.booking_id)
        return [b] if b else []
    return list(db.scalars(select(Booking).where(Booking.group_id == h.group_id, Booking.status.in_(("accepted", "completed")),
                                                Booking.payment_status.in_(CONFIRMED))))


def _out(db: Session, h: LessonHomework, *, role: str, student_id: str | None) -> HomeworkOut:
    t = db.get(TutorProfile, h.tutor_profile_id)
    tu = db.get(User, t.user_id) if t else None
    b0 = db.get(Booking, h.booking_id) if h.booking_id else None
    g = db.get(GroupLesson, h.group_id) if h.group_id else None
    subject = b0.subject if b0 else g.subject if g else ""
    start = as_utc(b0.start_at) if b0 else as_utc(g.start_at) if g else None
    mine = None
    subs: list[SubmissionOut] = []
    if role == "tutor":
        subs = [_sub_out(db, s, h, True) for s in db.scalars(select(LessonHomeworkSubmission).where(LessonHomeworkSubmission.homework_id == h.id)
                                                                .order_by(LessonHomeworkSubmission.submitted_at))]
    elif student_id:
        s = db.scalar(select(LessonHomeworkSubmission).where(LessonHomeworkSubmission.homework_id == h.id, LessonHomeworkSubmission.student_user_id == student_id))
        mine = _sub_out(db, s, h, False) if s else None
    can_submit = role == "student" and (mine is None or mine.marked_at is None) and any(_open(b) for b in _bookings_of(db, h) if b.student_user_id == student_id)
    return HomeworkOut(id=h.id, title=h.title, instructions=h.instructions, due_at=as_utc(h.due_at), created_at=as_utc(h.created_at), subject=subject,
                       tutor_name=tu.profile.full_name if tu else "", lesson_start=start, booking_id=h.booking_id, for_group=h.group_id is not None,
                       overdue=utcnow() > as_utc(h.due_at) and mine is None, can_submit=can_submit, mine=mine, submissions=subs,
                       seats=len(_bookings_of(db, h)) if role == "tutor" else 0)


def _check_due(body: HomeworkIn) -> datetime:
    due = as_utc(body.due_at)
    if due <= utcnow() + timedelta(minutes=30):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a due date in the future.")
    if due > utcnow() + timedelta(days=MAX_DAYS_AHEAD):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("The due date can be up to {days} days ahead.", days=MAX_DAYS_AHEAD))
    return due


def _parent_of(db: Session, b: Booking) -> User | None:
    pid = b.guardian_user_id or db.scalar(select(ParentChildLink.parent_user_id).where(
        ParentChildLink.child_user_id == b.student_user_id, ParentChildLink.status == "active").limit(1))
    return db.get(User, pid) if pid else None


def _tell_student(db: Session, b: Booking, key: str, **params: str) -> None:
    """To the adult student, or to a child's parent (minors get no lesson notices)."""
    st = db.get(User, b.student_user_id)
    if family.is_minor(db, b.student_user_id):
        parent = _parent_of(db, b)
        if parent:
            notify(db, parent, key.replace("tutor_homework.", "tutor_homework.child_"), name=_first_name(st) if st else "", **params)
    else:
        notify(db, st, key, **params)


def _add(db: Session, request: Request, ctx: AuthContext, body: HomeworkIn, *, booking: Booking | None = None, group: GroupLesson | None = None) -> HomeworkOut:
    due = _check_due(body)
    cond = LessonHomework.booking_id == booking.id if booking else LessonHomework.group_id == group.id  # type: ignore[union-attr]
    if (db.scalar(select(func.count(LessonHomework.id)).where(cond)) or 0) >= MAX_PER_LESSON:
        raise HTTPException(status.HTTP_409_CONFLICT, tx("A lesson can have up to {n} homework tasks.", n=MAX_PER_LESSON))
    if not limiter.hit(f"homework:{ctx.user.id}", 40, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please try again later.")
    tutor_id = booking.tutor_profile_id if booking else group.tutor_profile_id  # type: ignore[union-attr]
    h = LessonHomework(tutor_profile_id=tutor_id, booking_id=booking.id if booking else None, group_id=group.id if group else None,
                       title=body.title.strip(), instructions=body.instructions.strip(), due_at=due)
    db.add(h)
    db.flush()
    audit.record(db, "homework.set", actor_user_id=ctx.user.id, target_type="lesson_homework", target_id=h.id, request=request)
    db.commit()
    for b in _bookings_of(db, h):
        _tell_student(db, b, "tutor_homework.new", tutor=ctx.user.profile.full_name, subject=b.subject, title=h.title, when=iso(h.due_at))
    return _out(db, h, role="tutor", student_id=None)


# --- Tutor ---------------------------------------------------------------------------------------
@router.post("/bookings/{booking_id}/homework", response_model=HomeworkOut, status_code=status.HTTP_201_CREATED)
def set_homework(booking_id: str, body: HomeworkIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")),
                 db: Session = Depends(get_db)) -> HomeworkOut:
    b = db.get(Booking, booking_id)
    t = db.get(TutorProfile, b.tutor_profile_id) if b else None
    if b is None or t is None or t.user_id != ctx.user.id or b.group_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    if not _open(b):
        raise HTTPException(status.HTTP_409_CONFLICT, "Homework can be set once a lesson is confirmed.")
    return _add(db, request, ctx, body, booking=b)


@router.post("/tutors/me/groups/{group_id}/homework", response_model=HomeworkOut, status_code=status.HTTP_201_CREATED)
def set_group_homework(group_id: str, body: HomeworkIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")),
                       db: Session = Depends(get_db)) -> HomeworkOut:
    g = _my_group(db, ctx.user.id, group_id)
    if g.status == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, "Homework can be set once a lesson is confirmed.")
    return _add(db, request, ctx, body, group=g)


@router.get("/tutors/me/groups/{group_id}/homework", response_model=list[HomeworkOut])
def group_homework(group_id: str, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> list[HomeworkOut]:
    g = _my_group(db, ctx.user.id, group_id)
    return [_out(db, h, role="tutor", student_id=None) for h in db.scalars(select(LessonHomework).where(LessonHomework.group_id == g.id).order_by(LessonHomework.created_at))]


def _my_homework(db: Session, user_id: str, homework_id: str) -> LessonHomework:
    h = db.get(LessonHomework, homework_id)
    t = db.get(TutorProfile, h.tutor_profile_id) if h else None
    if h is None or t is None or t.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Homework not found.")
    return h


@router.delete("/homework/{homework_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_homework(homework_id: str, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> None:
    h = _my_homework(db, ctx.user.id, homework_id)
    if db.scalar(select(LessonHomeworkSubmission.id).where(LessonHomeworkSubmission.homework_id == h.id).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Homework that was handed in can't be removed.")
    db.delete(h)
    audit.record(db, "homework.removed", actor_user_id=ctx.user.id, target_type="lesson_homework", target_id=homework_id, request=request)
    db.commit()


@router.post("/homework/{homework_id}/submissions/{submission_id}/mark", response_model=HomeworkOut)
def mark(homework_id: str, submission_id: str, body: MarkIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")),
         db: Session = Depends(get_db)) -> HomeworkOut:
    h = _my_homework(db, ctx.user.id, homework_id)
    s = db.get(LessonHomeworkSubmission, submission_id)
    if s is None or s.homework_id != h.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Homework not found.")
    if s.marked_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This homework is already marked.")
    if body.score is None and not body.feedback.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Add a score or a comment.")
    s.score, s.feedback, s.marked_at = body.score, body.feedback.strip(), utcnow()
    audit.record(db, "tutor_homework.marked", actor_user_id=ctx.user.id, target_type="lesson_homework_submission", target_id=s.id, request=request)
    db.commit()
    b = next((x for x in _bookings_of(db, h) if x.student_user_id == s.student_user_id), None)
    if b is not None:
        _tell_student(db, b, "tutor_homework.marked", tutor=ctx.user.profile.full_name, title=h.title)
    return _out(db, h, role="tutor", student_id=None)


# --- One lesson: everyone on it ------------------------------------------------------------------
@router.get("/bookings/{booking_id}/homework", response_model=list[HomeworkOut])
def lesson_homework(booking_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[HomeworkOut]:
    b = db.get(Booking, booking_id)
    role = _call_role(db, b, ctx.user.id) if b else None
    if b is None or role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    if b.status not in ("accepted", "completed"):
        return []
    cond = [LessonHomework.booking_id == b.id] + ([LessonHomework.group_id == b.group_id] if b.group_id else [])
    rows = db.scalars(select(LessonHomework).where(or_(*cond)).order_by(LessonHomework.created_at))
    return [_out(db, h, role=role, student_id=b.student_user_id) for h in rows]


# --- Student -------------------------------------------------------------------------------------
def _student_homework(db: Session, student_id: str, role: str) -> list[HomeworkOut]:
    bookings = list(db.scalars(select(Booking).where(Booking.student_user_id == student_id, Booking.status.in_(("accepted", "completed")),
                                                    Booking.payment_status.in_(CONFIRMED))))
    ids = [b.id for b in bookings]
    groups = [b.group_id for b in bookings if b.group_id]
    if not ids:
        return []
    cond = [LessonHomework.booking_id.in_(ids)] + ([LessonHomework.group_id.in_(groups)] if groups else [])
    rows = db.scalars(select(LessonHomework).where(or_(*cond))
                      .where(LessonHomework.due_at > utcnow() - timedelta(days=60)).order_by(LessonHomework.due_at))
    return [_out(db, h, role=role, student_id=student_id) for h in rows]


@router.get("/homework", response_model=list[HomeworkOut])
def my_homework(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[HomeworkOut]:
    """The student's homework from the last 60 days (by due date), done or not."""
    return _student_homework(db, ctx.user.id, "student")


def child_homework(db: Session, child_id: str) -> list[HomeworkOut]:
    return _student_homework(db, child_id, "guardian")


@router.put("/homework/{homework_id}/submission", response_model=HomeworkOut)
async def hand_in(homework_id: str, request: Request, text: str = Form(default="", max_length=MAX_TEXT), file: UploadFile | None = File(default=None),
                  remove_file: bool = Form(default=False), ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> HomeworkOut:
    h = db.get(LessonHomework, homework_id)
    b = next((x for x in _bookings_of(db, h) if x.student_user_id == ctx.user.id), None) if h else None
    if h is None or b is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Homework not found.")
    if not _open(b):
        raise HTTPException(status.HTTP_409_CONFLICT, "This homework is closed.")
    s = db.scalar(select(LessonHomeworkSubmission).where(LessonHomeworkSubmission.homework_id == h.id, LessonHomeworkSubmission.student_user_id == ctx.user.id))
    if s is not None and s.marked_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This homework is already marked.")
    if not limiter.hit(f"homework-in:{ctx.user.id}", 40, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many uploads. Please try again tomorrow.")
    new_file = None
    if file is not None and (file.filename or file.size):
        data, checked = await _read(file)
        new_file = _store(db, data, checked, file.filename or "", ctx.user.id)
    first = s is None
    s = s or LessonHomeworkSubmission(homework_id=h.id, student_user_id=ctx.user.id)
    old = s.file_id if (new_file or remove_file) else None
    if new_file:
        s.file_id = new_file.id
    elif remove_file:
        s.file_id = None
    s.text = text.strip()
    if not s.text and not s.file_id:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Write your answer or add a file.")
    s.submitted_at = utcnow()
    db.add(s)
    db.flush()
    if old:
        f = db.get(StoredFile, old)
        if f is not None:
            get_storage().delete(f.storage_key)
            db.delete(f)
    audit.record(db, "homework.handed_in", actor_user_id=ctx.user.id, target_type="lesson_homework", target_id=h.id, request=request)
    db.commit()
    if first:
        t = db.get(TutorProfile, h.tutor_profile_id)
        notify(db, db.get(User, t.user_id) if t else None, "tutor_homework.submitted", student=_first_name(ctx.user), title=h.title)
    return _out(db, h, role="student", student_id=ctx.user.id)


@router.get("/homework-submissions/{submission_id}/file")
def submission_file(submission_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> Response:
    """The file of a hand-in: for the student, their parent or guardian, and the tutor."""
    s = db.get(LessonHomeworkSubmission, submission_id)
    h = db.get(LessonHomework, s.homework_id) if s else None
    ok = False
    if s and h:
        b = next((x for x in _bookings_of(db, h) if x.student_user_id == s.student_user_id), None)
        ok = b is not None and _call_role(db, b, ctx.user.id) is not None
    f = db.get(StoredFile, s.file_id) if ok and s and s.file_id else None
    if f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found.")
    if not limiter.hit(f"lessonfile-dl:{ctx.user.id}", 200, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please try again later.")
    return Response(content=get_storage().read(f.storage_key), media_type=f.content_type, headers={
        "Content-Disposition": content_disposition("attachment", f.original_name), "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store", "Content-Security-Policy": "default-src 'none'; sandbox"})

