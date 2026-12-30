"""Monthly tutor reports: once a month a tutor writes a short progress note for each student they taught.

- A tutor can write one for a student who had at least one completed lesson with them that month (UTC months),
  for the current month or the month before. It can be changed later; the student side is told only the first time.
- An adult student reads it in Lessons; for a child, the parent reads it in Family (the child too, in Lessons).
- Links, phone numbers and email addresses can't be put in a report, as in messages.
- On the 1st–3rd of a month, tutors who taught students last month and haven't written all their reports get one
  reminder (app.ops.lesson_reminders runs `remind_tutors`).

- GET /tutors/me/monthly-reports?month=YYYY-MM     the tutor's students that month, each with its report or none
- PUT /tutors/me/monthly-reports                    write or change one
- GET /bookings/monthly-reports                     a student's reports
- GET /family/children/{id}/monthly-reports         a parent's view of a child's reports
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.marketplace import CONTACT, _applicant, _first_name, _my_profile
from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.i18n import tx
from app.models.base import as_utc, utcnow
from app.models.family import ParentChildLink
from app.models.marketplace import Booking, TutorMonthlyReport, TutorProfile
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth
from app.services import family
from app.services.notices import notify

router = APIRouter(tags=["monthly-reports"])
NO_CONTACT = tx("Keep reports on Lisan: links, phone numbers and email addresses can't be put in them.")
NOT_YOURS = tx("You can write a report only for a student you taught that month.")
BAD_MONTH = tx("You can write reports for this month or last month.")


def month_of(dt: datetime) -> str:
    return as_utc(dt).strftime("%Y-%m")


def _bounds(month: str) -> tuple[datetime, datetime]:
    y, m = int(month[:4]), int(month[5:7])
    start = datetime(y, m, 1, tzinfo=timezone.utc)
    end = datetime(y + (m == 12), 1 if m == 12 else m + 1, 1, tzinfo=timezone.utc)
    return start, end


def previous_month(now: datetime | None = None) -> str:
    now = as_utc(now or utcnow())
    return f"{now.year - 1}-12" if now.month == 1 else f"{now.year}-{now.month - 1:02d}"


def _allowed_months() -> tuple[str, str]:
    return month_of(utcnow()), previous_month()


def taught(db: Session, tutor_id: str, month: str) -> dict[str, int]:
    """student id -> completed lessons with this tutor that month."""
    start, end = _bounds(month)
    rows = db.execute(select(Booking.student_user_id, func.count(Booking.id)).where(
        Booking.tutor_profile_id == tutor_id, Booking.status == "completed", Booking.start_at >= start, Booking.start_at < end)
        .group_by(Booking.student_user_id)).all()
    return {sid: int(n) for sid, n in rows}


class ReportOut(BaseModel):
    id: str
    month: str
    lessons: int
    progress: str
    next_steps: str
    tutor_name: str
    student_name: str
    updated_at: datetime


class StudentMonth(BaseModel):
    student_id: str
    student_name: str
    lessons: int
    report: ReportOut | None


class ReportIn(StrictModel):
    student_id: str = Field(max_length=36)
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    progress: str = Field(min_length=20, max_length=2000)
    next_steps: str = Field(default="", max_length=1000)


def _out(db: Session, r: TutorMonthlyReport) -> ReportOut:
    t = db.get(TutorProfile, r.tutor_profile_id)
    tu = db.get(User, t.user_id) if t else None
    st = db.get(User, r.student_user_id)
    return ReportOut(id=r.id, month=r.month, lessons=r.lessons, progress=r.progress, next_steps=r.next_steps,
                     tutor_name=tu.profile.full_name if tu and tu.profile else "", student_name=_first_name(st) if st else "",
                     updated_at=as_utc(r.updated_at))


@router.get("/tutors/me/monthly-reports", response_model=list[StudentMonth])
def my_students_month(month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"), ctx: AuthContext = Depends(_applicant),
                      db: Session = Depends(get_db)) -> list[StudentMonth]:
    t = _my_profile(db, ctx.user.id)
    month = month or previous_month()
    counts = taught(db, t.id, month)
    reports = {r.student_user_id: r for r in db.scalars(select(TutorMonthlyReport).where(
        TutorMonthlyReport.tutor_profile_id == t.id, TutorMonthlyReport.month == month))}
    out = []
    for sid in set(counts) | set(reports):
        st = db.get(User, sid)
        r = reports.get(sid)
        out.append(StudentMonth(student_id=sid, student_name=_first_name(st) if st else "", lessons=counts.get(sid, r.lessons if r else 0),
                                report=_out(db, r) if r else None))
    return sorted(out, key=lambda s: s.student_name.lower())


@router.put("/tutors/me/monthly-reports", response_model=ReportOut)
def write_report(body: ReportIn, ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> ReportOut:
    t = _my_profile(db, ctx.user.id)
    if body.month not in _allowed_months():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, BAD_MONTH)
    lessons = taught(db, t.id, body.month).get(body.student_id, 0)
    if lessons < 1:
        raise HTTPException(status.HTTP_403_FORBIDDEN, NOT_YOURS)
    if CONTACT.search(body.progress) or CONTACT.search(body.next_steps):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, NO_CONTACT)
    if not limiter.hit(f"monthlyreport:{ctx.user.id}", 120, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please slow down.")
    r = db.scalar(select(TutorMonthlyReport).where(TutorMonthlyReport.tutor_profile_id == t.id, TutorMonthlyReport.student_user_id == body.student_id,
                                                   TutorMonthlyReport.month == body.month))
    new = r is None
    if new:
        r = TutorMonthlyReport(tutor_profile_id=t.id, student_user_id=body.student_id, month=body.month, lessons=lessons,
                               progress=body.progress.strip(), next_steps=body.next_steps.strip())
        db.add(r)
    else:
        r.progress, r.next_steps, r.lessons = body.progress.strip(), body.next_steps.strip(), lessons
    db.flush()
    if new:
        _tell(db, r, ctx.user)
    db.commit()
    return _out(db, r)


def _tell(db: Session, r: TutorMonthlyReport, tutor: User) -> None:
    st = db.get(User, r.student_user_id)
    tname = tutor.profile.full_name if tutor.profile else ""
    when = _month_name(r.month)
    if st is None:
        return
    if family.is_minor(db, st.id):
        for pid in db.scalars(select(ParentChildLink.parent_user_id).where(ParentChildLink.child_user_id == st.id, ParentChildLink.status == "active")):
            notify(db, db.get(User, pid), "tutor_report.child_new", tutor=tname, name=_first_name(st), month=when, commit=False)
    else:
        notify(db, st, "tutor_report.new", tutor=tname, month=when, commit=False)


def _month_name(month: str) -> str:
    return datetime(int(month[:4]), int(month[5:7]), 1).strftime("%B %Y")


def _reports_for(db: Session, student_id: str) -> list[ReportOut]:
    rows = db.scalars(select(TutorMonthlyReport).where(TutorMonthlyReport.student_user_id == student_id)
                      .order_by(TutorMonthlyReport.month.desc(), TutorMonthlyReport.updated_at.desc()).limit(60))
    return [_out(db, r) for r in rows]


@router.get("/bookings/monthly-reports", response_model=list[ReportOut])
def my_reports(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[ReportOut]:
    return _reports_for(db, ctx.user.id)


@router.get("/family/children/{child_id}/monthly-reports", response_model=list[ReportOut])
def child_reports(child_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[ReportOut]:
    family.active_link(db, ctx.user.id, child_id)
    return _reports_for(db, child_id)


def remind_tutors(db: Session, now: datetime | None = None) -> int:
    """On the 1st–3rd of a month: one reminder to each tutor with unwritten reports for last month."""
    now = as_utc(now or utcnow())
    if now.day > 3:
        return 0
    month = previous_month(now)
    start, end = _bounds(month)
    tutor_ids = set(db.scalars(select(Booking.tutor_profile_id).where(Booking.status == "completed", Booking.start_at >= start,
                                                                      Booking.start_at < end).distinct()))
    sent = 0
    for t in db.scalars(select(TutorProfile).where(TutorProfile.id.in_(tutor_ids))) if tutor_ids else []:
        if t.report_reminded_month == month:
            continue
        students = set(taught(db, t.id, month))
        done = set(db.scalars(select(TutorMonthlyReport.student_user_id).where(TutorMonthlyReport.tutor_profile_id == t.id,
                                                                               TutorMonthlyReport.month == month)))
        t.report_reminded_month = month
        if students - done:
            notify(db, db.get(User, t.user_id), "tutor_report.reminder", month=_month_name(month), n=str(len(students - done)), commit=False)
            sent += 1
    db.commit()
    return sent
