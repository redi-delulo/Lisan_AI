"""Teacher marketplace API.

- /tutors/me…      a person applying to teach, and approved tutors managing their profile
- /tutors…         browsing approved tutors and their open times
- /bookings…       students request lessons; tutors accept, decline, complete
- /admin/tutors…   verifiers check documents and approve, reject or suspend tutors

Guardian approval of a child's booking lives in the family router.
"""
from __future__ import annotations

import hashlib
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.marketplace.badges import accepted_docs, badges_for, first_lesson_price, promo_info
from app.marketplace.service import (
    DURATIONS, clashes, days_off, expire_stale, extras_of, in_extra, inside_availability, notice_window, on_time_off, open_times, price_for, slots_of, valid_zone, zone,
)
from app.models.base import as_utc, utcnow
from app.models.family import ParentChildLink
from app.models.marketplace import OPEN_BOOKING_STATUSES, AvailabilitySlot, Booking, FavouriteTutor, GroupLesson, LessonJoin, LessonPackage, LessonReport, TutorDocument, TutorProfile, TutorReview
from app.models.rbac import Role, UserRole
from app.models.school import StoredFile
from app.models.user import User
from app.payments.service import start_refund
from app.core.config import get_settings
from app.rbac.deps import AuthContext, current_auth, optional_auth, require_permission
from app.school.uploads import content_disposition, UploadRejected, safe_display_name, validate_upload
from app.services import audit, calls, family
from app.services.notices import iso, notify
from app.services.storage import get_storage
from app.i18n import message_of, translate, tx

router = APIRouter(tags=["marketplace"])

LANGS = {"en": "English", "am": "Amharic", "ar": "Arabic", "om": "Afaan Oromo", "ti": "Tigrinya", "so": "Somali", "sil": "Siltigna"}




def _first_name(user: User) -> str:
    return (user.profile.full_name.split() or ["Student"])[0]


# =============================================================================================
# Applying to teach / managing my tutor profile
# =============================================================================================
class TutorIn(StrictModel):
    headline: str = Field(min_length=10, max_length=200)
    bio: str = Field(min_length=50, max_length=4000)
    subjects: list[str] = Field(min_length=1, max_length=10)
    languages: list[str] = Field(min_length=1, max_length=7)
    grades: list[int] = Field(default_factory=list, max_length=12)
    hourly_rate: int = Field(ge=0, le=100000)
    time_zone: str = Field(default="Africa/Addis_Ababa", max_length=64)
    date_of_birth: date
    wants_to_teach_minors: bool = False
    years_experience: int = Field(default=0, ge=0, le=60)

    @field_validator("subjects")
    @classmethod
    def _subjects(cls, v: list[str]) -> list[str]:
        out = [s.strip() for s in v if s.strip()]
        if not out or any(len(s) > 60 for s in out):
            raise ValueError("Each subject must be 1–60 characters.")
        return list(dict.fromkeys(out))

    @field_validator("languages")
    @classmethod
    def _langs(cls, v: list[str]) -> list[str]:
        if any(x not in LANGS for x in v):
            raise ValueError("Unknown language.")
        return list(dict.fromkeys(v))

    @field_validator("grades")
    @classmethod
    def _grades(cls, v: list[int]) -> list[int]:
        if any(not 1 <= g <= 12 for g in v):
            raise ValueError("Grades are 1–12.")
        return sorted(set(v))


class DocumentOut(BaseModel):
    id: str
    kind: str
    title: str = ""
    file_name: str
    status: str
    created_at: datetime


class SlotIO(StrictModel):
    weekday: int = Field(ge=0, le=6)
    start_minute: int = Field(ge=0, le=1440)
    end_minute: int = Field(ge=0, le=1440)


class MyTutorOut(BaseModel):
    id: str
    status: str
    headline: str
    bio: str
    subjects: list[str]
    languages: list[str]
    grades: list[int]
    hourly_rate: int
    currency: str
    time_zone: str
    date_of_birth: date | None
    wants_to_teach_minors: bool
    minors_cleared: bool
    review_comment: str
    documents: list[DocumentOut]
    availability: list[SlotIO]
    package_discount: int = 0
    video_status: str = "none"     # none | pending | approved | rejected
    video_note: str = ""
    years_experience: int = 0
    promo_kind: str = "none"       # none | first_discount | trial
    promo_percent: int = 0
    trial_price: int = 0
    badges: list[dict] = []        # what new students see on the profile


def _doc_out(db: Session, d: TutorDocument) -> DocumentOut:
    f = db.get(StoredFile, d.file_id)
    return DocumentOut(id=d.id, kind=d.kind, title=d.title, file_name=f.original_name if f else "", status=d.status, created_at=as_utc(d.created_at))


def _my_out(db: Session, t: TutorProfile) -> MyTutorOut:
    docs = db.scalars(select(TutorDocument).where(TutorDocument.tutor_profile_id == t.id).order_by(TutorDocument.created_at)).all()
    slots = sorted(slots_of(db, t), key=lambda s: (s.weekday, s.start_minute))
    return MyTutorOut(id=t.id, status=t.status, headline=t.headline, bio=t.bio, subjects=t.subjects, languages=t.languages, grades=t.grades,
                      hourly_rate=t.hourly_rate, currency=t.currency, time_zone=t.time_zone, date_of_birth=t.date_of_birth,
                      wants_to_teach_minors=t.wants_to_teach_minors, minors_cleared=t.minors_cleared, review_comment=t.review_comment,
                      documents=[_doc_out(db, d) for d in docs],
                      availability=[SlotIO(weekday=s.weekday, start_minute=s.start_minute, end_minute=s.end_minute) for s in slots],
                      package_discount=t.package_discount, video_status=t.video_status, video_note=t.video_note,
                      years_experience=t.years_experience, promo_kind=t.promo_kind, promo_percent=t.promo_percent, trial_price=t.trial_price,
                      badges=badges_for([d for d in docs if d.status == "accepted"],
                                        db.scalar(select(func.count(Booking.id)).where(Booking.tutor_profile_id == t.id, Booking.status == "completed")) or 0))


def _applicant(ctx: AuthContext = Depends(require_permission("tutor:apply"))) -> AuthContext:
    if ctx.user.email is None or ctx.user.email_verified_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email before applying to teach.")
    return ctx


def _my_profile(db: Session, user_id: str) -> TutorProfile:
    t = db.scalar(select(TutorProfile).where(TutorProfile.user_id == user_id))
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You have not started a tutor application yet.")
    return t


@router.get("/tutors/me", response_model=MyTutorOut | None)
def my_tutor(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> MyTutorOut | None:
    t = db.scalar(select(TutorProfile).where(TutorProfile.user_id == ctx.user.id))
    return _my_out(db, t) if t else None


@router.put("/tutors/me", response_model=MyTutorOut)
def save_my_tutor(body: TutorIn, request: Request, ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> MyTutorOut:
    if family.age_of(body.date_of_birth) < 18 or family.is_minor(db, ctx.user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You must be 18 or older to teach on Lisan.")
    if not valid_zone(body.time_zone):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown time zone.")
    t = db.scalar(select(TutorProfile).where(TutorProfile.user_id == ctx.user.id))
    if t is None:
        t = TutorProfile(user_id=ctx.user.id)
        db.add(t)
    if t.status == "suspended":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your tutor profile is suspended. Please contact support.")
    was_live = t.status == "approved"
    for k, v in body.model_dump().items():
        setattr(t, k, v)
    if was_live:
        # Public profile changes need a fresh check. Existing bookings are not affected.
        t.status, t.submitted_at = "submitted", utcnow()
        audit.record(db, "tutor.profile_changed_after_approval", actor_user_id=ctx.user.id, target_type="tutor_profile", target_id=t.id, request=request)
    db.commit()
    return _my_out(db, t)


@router.post("/tutors/me/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(request: Request, kind: Literal["id_document", "qualification", "background_check"] = Form(...), file: UploadFile = File(...),
                          title: str = Form(default="", max_length=120), ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> DocumentOut:
    t = _my_profile(db, ctx.user.id)
    if kind == "qualification" and len(title.strip()) < 3:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Say what the qualification is, for example “BEd Mathematics, Addis Ababa University”.")
    if not limiter.hit(f"tutordoc:{ctx.user.id}", 20, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many uploads. Please try again later.")
    data = await file.read(10 * 1024 * 1024 + 1)
    try:
        checked = validate_upload(data, allow_images=True, allow_text=False, max_mb=10)
    except UploadRejected as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message_of(e)) from None
    key = get_storage().save(data, checked.suffix)
    stored = StoredFile(storage_key=key, original_name=safe_display_name(file.filename or "document"), content_type=checked.content_type,
                        size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), scan_status=checked.scan_status, uploaded_by=ctx.user.id)
    db.add(stored)
    db.flush()
    doc = TutorDocument(tutor_profile_id=t.id, kind=kind, file_id=stored.id, title=title.strip() if kind == "qualification" else "")
    db.add(doc)
    audit.record(db, "tutor.document_uploaded", actor_user_id=ctx.user.id, target_type="tutor_profile", target_id=t.id, request=request, details={"kind": kind})
    db.commit()
    return _doc_out(db, doc)


@router.post("/tutors/me/submit", response_model=MyTutorOut)
def submit_application(request: Request, ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> MyTutorOut:
    t = _my_profile(db, ctx.user.id)
    if t.status not in ("draft", "rejected"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Your application is already being checked or is live.")
    kinds = set(db.scalars(select(TutorDocument.kind).where(TutorDocument.tutor_profile_id == t.id, TutorDocument.status != "rejected")))
    if "id_document" not in kinds:
        raise HTTPException(status.HTTP_409_CONFLICT, "Upload an identity document (ID card or passport) first.")
    if t.wants_to_teach_minors and "background_check" not in kinds:
        raise HTTPException(status.HTTP_409_CONFLICT, "To teach students under 18, upload a police clearance / background check.")
    if not slots_of(db, t):
        raise HTTPException(status.HTTP_409_CONFLICT, "Add at least one weekly time when you can teach.")
    t.status, t.submitted_at, t.review_comment = "submitted", utcnow(), ""
    audit.record(db, "tutor.application_submitted", actor_user_id=ctx.user.id, target_type="tutor_profile", target_id=t.id, request=request)
    db.commit()
    return _my_out(db, t)


@router.put("/tutors/me/availability", response_model=MyTutorOut)
def set_availability(slots: list[SlotIO], ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> MyTutorOut:
    t = _my_profile(db, ctx.user.id)
    if len(slots) > 42:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Too many time windows (42 at most).")
    ordered = sorted(slots, key=lambda s: (s.weekday, s.start_minute))
    for i, s in enumerate(ordered):
        if s.end_minute - s.start_minute < 30 or s.start_minute % 15 or s.end_minute % 15:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Each window must be at least 30 minutes and use 15-minute steps.")
        if i and ordered[i - 1].weekday == s.weekday and ordered[i - 1].end_minute > s.start_minute:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Two time windows overlap on the same day.")
    before = {(sl.weekday, m) for sl in slots_of(db, t) for m in range(sl.start_minute, sl.end_minute, 15)}
    db.query(AvailabilitySlot).filter(AvailabilitySlot.tutor_profile_id == t.id).delete()
    for s in ordered:
        db.add(AvailabilitySlot(tutor_profile_id=t.id, **s.model_dump()))
    db.commit()
    added = {(s.weekday, m) for s in ordered for m in range(s.start_minute, s.end_minute, 15)} - before
    if len(added) >= 2:  # at least 30 new minutes a week
        from app.api.tutor_extras import announce_new_times

        announce_new_times(db, t)
    return _my_out(db, t)


# =============================================================================================
# Browsing tutors
# =============================================================================================
class TutorCard(BaseModel):
    id: str
    name: str
    headline: str
    bio: str
    subjects: list[str]
    languages: list[str]
    grades: list[int]
    hourly_rate: int
    currency: str
    time_zone: str
    teaches_minors: bool
    rating: float | None
    reviews: int
    lessons_completed: int
    next_open: datetime | None = None   # the first time open to book, only when the list was asked for "free this week"
    package_discount: int = 0           # lesson packages offered at this discount (0 = none)
    has_video: bool = False             # an approved intro video
    favourite: bool = False             # the signed-in person saved this tutor
    badges: list[dict] = []             # checked by our team, or from Lisan's records: [{key, label, detail}]
    years_experience: int = 0           # what the tutor says
    promo: dict | None = None           # for new students: {kind: first_discount, percent} or {kind: trial, minutes, price}


def _rating(db: Session, tutor_id: str) -> tuple[float | None, int]:
    avg, n = db.execute(select(func.avg(TutorReview.rating), func.count(TutorReview.id))
                        .where(TutorReview.tutor_profile_id == tutor_id, TutorReview.hidden.is_(False))).one()
    return (round(float(avg), 1) if avg is not None else None), int(n)


def _card(db: Session, t: TutorProfile) -> TutorCard:
    u = db.get(User, t.user_id)
    rating, n = _rating(db, t.id)
    done = db.scalar(select(func.count(Booking.id)).where(Booking.tutor_profile_id == t.id, Booking.status == "completed")) or 0
    return TutorCard(id=t.id, name=u.profile.full_name if u else "", headline=t.headline, bio=t.bio, subjects=t.subjects, languages=t.languages,  # type: ignore[union-attr]
                     grades=t.grades, hourly_rate=t.hourly_rate, currency=t.currency, time_zone=t.time_zone, teaches_minors=t.minors_cleared,
                     rating=rating, reviews=n, lessons_completed=done, package_discount=t.package_discount, has_video=t.video_status == "approved",
                     badges=badges_for(accepted_docs(db, [t.id]).get(t.id, []), done), years_experience=t.years_experience, promo=promo_info(t))


def _viewer_is_minor(db: Session, ctx: AuthContext | None) -> bool:
    return ctx is not None and family.is_minor(db, ctx.user.id)


SORTS = ("recommended", "rating", "price_low", "price_high")


def _ratings(db: Session, ids: list[str]) -> dict[str, tuple[float, int]]:
    """Average rating and count for many tutors in one query (hidden reviews left out)."""
    if not ids:
        return {}
    rows = db.execute(select(TutorReview.tutor_profile_id, func.avg(TutorReview.rating), func.count(TutorReview.id))
                      .where(TutorReview.tutor_profile_id.in_(ids), TutorReview.hidden.is_(False)).group_by(TutorReview.tutor_profile_id)).all()
    return {r[0]: (float(r[1]), int(r[2])) for r in rows}


def _completed(db: Session, ids: list[str]) -> dict[str, int]:
    if not ids:
        return {}
    rows = db.execute(select(Booking.tutor_profile_id, func.count(Booking.id)).where(Booking.tutor_profile_id.in_(ids), Booking.status == "completed")
                      .group_by(Booking.tutor_profile_id)).all()
    return {r[0]: int(r[1]) for r in rows}


def _score(avg: float | None, n: int) -> float:
    """'Recommended' order: the average pulled towards 4 stars until a tutor has a few reviews, so one 5-star review
    does not beat twenty 4.8s."""
    prior, weight = 4.0, 3
    return ((avg or 0) * n + prior * weight) / (n + weight)


@router.get("/tutors", response_model=list[TutorCard])
def list_tutors(subject: str | None = Query(default=None, max_length=60), language: str | None = Query(default=None, max_length=8),
                grade: int | None = Query(default=None, ge=1, le=12), max_rate: int | None = Query(default=None, ge=0),
                min_rating: float | None = Query(default=None, ge=1, le=5), free_week: bool = Query(default=False),
                sort: str = Query(default="recommended"),
                ctx: AuthContext | None = Depends(optional_auth), db: Session = Depends(get_db)) -> list[TutorCard]:
    if sort not in SORTS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown sort order.")
    minor = _viewer_is_minor(db, ctx)
    picked = []
    for t in db.scalars(select(TutorProfile).where(TutorProfile.status == "approved").order_by(TutorProfile.approved_at)):
        if minor and not t.minors_cleared:
            continue
        if subject and not any(subject.lower() in s.lower() for s in t.subjects):
            continue
        if language and language not in t.languages:
            continue
        if grade and t.grades and grade not in t.grades:
            continue
        if max_rate is not None and t.hourly_rate > max_rate:
            continue
        picked.append(t)
    ids = [t.id for t in picked]
    ratings, done = _ratings(db, ids), _completed(db, ids)
    faves = set(db.scalars(select(FavouriteTutor.tutor_profile_id).where(FavouriteTutor.user_id == ctx.user.id))) if ctx else set()
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_([t.user_id for t in picked])))} if picked else {}
    docs = accepted_docs(db, ids)
    out = []
    for t in picked:
        avg, n = ratings.get(t.id, (None, 0))
        if min_rating is not None and (avg is None or avg < min_rating):
            continue
        nxt = None
        if free_week:
            times = open_times(db, t, 60, 7) or open_times(db, t, 30, 7)
            if not times:
                continue
            nxt = times[0]
        u = users.get(t.user_id)
        out.append(TutorCard(id=t.id, name=u.profile.full_name if u and u.profile else "", headline=t.headline, bio=t.bio, subjects=t.subjects,
                             languages=t.languages, grades=t.grades, hourly_rate=t.hourly_rate, currency=t.currency, time_zone=t.time_zone,
                             teaches_minors=t.minors_cleared, rating=round(avg, 1) if avg is not None else None, reviews=n,
                             lessons_completed=done.get(t.id, 0), next_open=nxt, package_discount=t.package_discount,
                             has_video=t.video_status == "approved", favourite=t.id in faves,
                             badges=badges_for(docs.get(t.id, []), done.get(t.id, 0)), years_experience=t.years_experience, promo=promo_info(t)))
    if sort == "recommended":
        out.sort(key=lambda c: (-_score(c.rating, c.reviews), -c.lessons_completed))
    elif sort == "rating":
        out.sort(key=lambda c: (c.rating is None, -(c.rating or 0), -c.reviews))
    elif sort == "price_low":
        out.sort(key=lambda c: c.hourly_rate)
    else:
        out.sort(key=lambda c: -c.hourly_rate)
    return out


def _approved(db: Session, tutor_id: str, ctx: AuthContext | None) -> TutorProfile:
    t = db.get(TutorProfile, tutor_id)
    if t is None or t.status != "approved" or (_viewer_is_minor(db, ctx) and not t.minors_cleared):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tutor not found.")
    return t


class ReviewOut(BaseModel):
    id: str
    rating: int
    comment: str
    student: str        # the adult student's first name; empty for a child's lesson or a removed account
    by_parent: bool     # written by the parent or guardian of a child student
    created_at: datetime
    reply: str | None = None        # the tutor's answer, if any
    reply_at: datetime | None = None


def _review_out(db: Session, r: TutorReview) -> ReviewOut:
    return ReviewOut(id=r.id, rating=r.rating, comment=r.comment, student=_reviewer_name(db, r), by_parent=r.by_guardian,
                     created_at=as_utc(r.created_at), reply=r.reply, reply_at=as_utc(r.reply_at) if r.reply_at else None)


def _reviewer_name(db: Session, r: TutorReview) -> str:
    """Only adult students are named, by first name. Children are never named, even in old reviews."""
    if r.by_guardian or family.is_minor(db, r.student_user_id):
        return ""
    u = db.get(User, r.student_user_id)
    return _first_name(u) if u else ""


class TutorDetail(TutorCard):
    recent_reviews: list[ReviewOut]


@router.get("/tutors/{tutor_id}", response_model=TutorDetail)
def tutor_detail(tutor_id: str, ctx: AuthContext | None = Depends(optional_auth), db: Session = Depends(get_db)) -> TutorDetail:
    t = _approved(db, tutor_id, ctx)
    reviews = []
    for r in db.scalars(select(TutorReview).where(TutorReview.tutor_profile_id == t.id, TutorReview.hidden.is_(False)).order_by(TutorReview.created_at.desc()).limit(10)):
        reviews.append(_review_out(db, r))
    fave = ctx is not None and db.scalar(select(FavouriteTutor.id).where(FavouriteTutor.user_id == ctx.user.id, FavouriteTutor.tutor_profile_id == t.id)) is not None
    return TutorDetail(**(_card(db, t).model_dump() | {"favourite": fave}), recent_reviews=reviews)


@router.get("/tutors/{tutor_id}/open-times", response_model=list[datetime])
def tutor_open_times(tutor_id: str, duration: int = Query(default=60), days: int = Query(default=14, ge=1, le=60),
                     ctx: AuthContext | None = Depends(optional_auth), db: Session = Depends(get_db)) -> list[datetime]:
    if duration not in DURATIONS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Lessons are 30, 60, 90 or 120 minutes.")
    return open_times(db, _approved(db, tutor_id, ctx), duration, days)


# =============================================================================================
# Bookings
# =============================================================================================
MAX_WEEKS = 8
REVIEW_DAYS = 30


class BookingIn(StrictModel):
    tutor_id: str
    start_at: datetime
    duration_minutes: int
    subject: str = Field(min_length=1, max_length=60)
    note: str = Field(default="", max_length=1000)
    weeks: int = Field(default=1, ge=1, le=MAX_WEEKS)  # 1 = one lesson; 2-8 = the same time every week
    package_id: str | None = None                       # book from a lesson package (no payment per lesson)


class BookingOut(BaseModel):
    id: str
    role: Literal["student", "tutor", "guardian"]
    status: str
    status_reason: str
    start_at: datetime
    end_at: datetime
    duration_minutes: int
    subject: str
    note: str
    price_amount: int
    currency: str
    payment_status: str
    can_pay: bool
    meeting_url: str | None
    tutor_id: str
    tutor_name: str
    student_name: str
    student_is_minor: bool
    needs_guardian: bool
    can_review: bool
    my_review: dict | None
    series_id: str | None          # lessons booked as "every week" share this
    series_index: int              # this lesson's place in the series (1 = first); 1 for a single lesson
    series_size: int               # lessons in the series; 1 for a single lesson
    series_waiting: int            # lessons in the series still waiting for this person's answer (tutor or guardian)
    package_id: str | None         # booked from a lesson package
    group_id: str | None           # a seat in a group lesson
    group_title: str | None
    group_seats: int               # seats in the group (0 for a one-to-one lesson)
    group_taken: int               # seats taken now
    files: list[dict]              # worksheets and notes the tutor shared (with this lesson or its group)
    on_time_off: bool              # for the tutor: this open lesson falls on a day they marked as time off
    report: dict | None            # the tutor's lesson report, for the tutor, the student and the parent
    can_report: bool               # the tutor can write or change the report now
    calls_available: bool          # built-in video lessons are switched on and this lesson is confirmed
    call_opens_at: datetime
    call_closes_at: datetime
    joined: dict[str, bool]        # who has come to the video room: {"tutor": ..., "student": ...}
    free_cancel_until: datetime | None  # the student can cancel for a full refund until then (paid or unpaid open lessons)
    can_move: bool                 # this person can ask to move the lesson to another time now
    moves_left: int
    move: dict | None              # an open request to move the lesson: {id, start_at, end_at, note, by_me, proposed_by}
    can_report_no_show: bool       # the student or parent can say the tutor didn't come
    dispute: dict | None           # a missed-lesson dispute: {status: can_dispute|open|refunded|tutor_paid, ...}
    promo: str | None = None       # a tutor promotion used for this lesson: first_discount | trial
    my_note: str | None = None     # the viewer's own private note on this lesson (students and parents; never shown to the tutor)


def _booking_out(db: Session, b: Booking, role: Literal["student", "tutor", "guardian"], viewer: str | None = None) -> BookingOut:
    from app.api import disputes, lesson_files, lesson_moves

    t = db.get(TutorProfile, b.tutor_profile_id)
    tu = db.get(User, t.user_id) if t else None
    st = db.get(User, b.student_user_id)
    rev = db.scalar(select(TutorReview).where(TutorReview.booking_id == b.id))
    minor = family.is_minor(db, b.student_user_id)
    payable = b.status == "accepted" and b.payment_status == "awaiting_payment" and as_utc(b.start_at) > utcnow()
    can_pay = payable and ((role == "student" and not minor) or role == "guardian")
    lesson_on = b.status == "accepted" and b.payment_status in ("paid", "not_required")
    opens, closes = call_window(b)
    came = set(db.scalars(select(LessonJoin.role).where(LessonJoin.booking_id == b.id).distinct())) if b.status in ("accepted", "completed") else set()
    g = db.get(GroupLesson, b.group_id) if b.group_id else None
    if g is not None and b.status in ("accepted", "completed") and db.scalar(
            select(LessonJoin.id).join(Booking, Booking.id == LessonJoin.booking_id).where(Booking.group_id == g.id, LessonJoin.role == "tutor").limit(1)):
        came.add("tutor")  # in a group the tutor joins once, through any seat
    joined = {"tutor": "tutor" in came, "student": "student" in came}
    g_taken = 0
    if g is not None:
        g_taken = int(db.scalar(select(func.count(Booking.id)).where(Booking.group_id == g.id, Booking.status.in_(OPEN_BOOKING_STATUSES))) or 0)
    rep = db.scalar(select(LessonReport).where(LessonReport.booking_id == b.id)) if b.status in ("accepted", "completed") else None
    index, size, waiting = 1, 1, 0
    if b.series_id:
        rows = db.execute(select(Booking.id, Booking.status).where(Booking.series_id == b.series_id).order_by(Booking.start_at)).all()
        ids = [r.id for r in rows]
        index, size = ids.index(b.id) + 1, len(ids)
        wait_for = {"tutor": "requested", "guardian": "pending_guardian"}.get(role)
        waiting = sum(1 for r in rows if r.status == wait_for)
    reviewer = role == "guardian" if minor else role == "student"
    # Tutors see the student's first name only; students and guardians see the tutor's full name.
    student_name = (_first_name(st) if role == "tutor" else st.profile.full_name) if st else ""
    return BookingOut(
        id=b.id, role=role, status=b.status, status_reason=translate(b.status_reason), start_at=as_utc(b.start_at), end_at=as_utc(b.end_at),
        duration_minutes=b.duration_minutes, subject=b.subject, note=b.note, price_amount=b.price_amount, currency=b.currency,
        payment_status=b.payment_status, can_pay=can_pay, meeting_url=b.meeting_url if lesson_on else None, tutor_id=b.tutor_profile_id,
        tutor_name=tu.profile.full_name if tu else "", student_name=student_name, student_is_minor=minor,
        needs_guardian=b.status == "pending_guardian", can_review=reviewer and rev is None and _review_open(b),
        my_review={"rating": rev.rating, "comment": rev.comment} if rev and reviewer else None,
        series_id=b.series_id, series_index=index, series_size=size, series_waiting=waiting, package_id=b.package_id,
        group_id=b.group_id, group_title=g.title if g else None, group_seats=g.seats if g else 0, group_taken=g_taken,
        files=[x.model_dump(mode="json") for x in lesson_files.files_for(db, b, role == "tutor")] if b.status in ("accepted", "completed") else [],
        on_time_off=role == "tutor" and b.status in ("requested", "accepted") and t is not None and as_utc(b.start_at) > utcnow()
        and on_time_off(days_off(db, t.id), zone(t.time_zone), as_utc(b.start_at), as_utc(b.end_at)),
        calls_available=lesson_on and calls.available(), call_opens_at=opens, call_closes_at=closes, joined=joined,
        report=_report_out(rep), can_report=role == "tutor" and _can_report(b),
        free_cancel_until=lesson_moves.free_cancel_until(b) if b.status in ("pending_guardian", "requested", "accepted") else None,
        can_move=lesson_moves.can_move(b) and lesson_moves.pending(db, b) is None, moves_left=max(0, lesson_moves.MAX_MOVES - b.reschedule_count),
        move=lesson_moves.move_info(db, b, role) if b.status == "accepted" else None,
        can_report_no_show=role != "tutor" and lesson_moves.can_report_no_show(db, b),
        dispute=disputes.dispute_info(db, b, role) if b.no_show_at else None, promo=b.promo,
        my_note=_my_note(db, b, role, viewer),
    )


def _my_note(db: Session, b: Booking, role: str, viewer: str | None) -> str | None:
    """The private note of the person looking: the student's own, or a parent's own. Tutors never see notes."""
    if role == "tutor":
        return None
    from app.models.marketplace import LessonNote

    who = b.student_user_id if role == "student" else viewer
    if who is None:
        return None
    return db.scalar(select(LessonNote.text).where(LessonNote.booking_id == b.id, LessonNote.user_id == who))


def _review_open(b: Booking) -> bool:
    return b.status == "completed" and utcnow() <= as_utc(b.end_at) + timedelta(days=REVIEW_DAYS)


def _series_starts(t: TutorProfile, start: datetime, weeks: int) -> list[datetime]:
    """The same local time every week in the tutor's time zone (so a clock change does not move the lesson)."""
    tz = zone(t.time_zone)
    local = start.astimezone(tz)
    out = []
    for k in range(weeks):
        wall = (local.replace(tzinfo=None) + timedelta(weeks=k)).replace(tzinfo=tz)
        out.append(wall.astimezone(timezone.utc))
    return out


def _guardian_for(db: Session, child_id: str) -> User | None:
    link = db.scalar(select(ParentChildLink).where(ParentChildLink.child_user_id == child_id, ParentChildLink.status == "active").order_by(ParentChildLink.created_at))
    return db.get(User, link.parent_user_id) if link else None


@router.post("/bookings", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(body: BookingIn, request: Request, ctx: AuthContext = Depends(require_permission("bookings:create")), db: Session = Depends(get_db)) -> BookingOut:
    if ctx.user.email is not None and ctx.user.email_verified_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email first.")
    t = _approved(db, body.tutor_id, ctx)
    if t.user_id == ctx.user.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "You can't book yourself.")
    if body.duration_minutes not in DURATIONS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Lessons are 30, 60, 90 or 120 minutes.")
    if body.subject not in t.subjects:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose one of the tutor's subjects.")
    pk = None
    if body.package_id:
        from app.payments.service import package_left

        pk = db.get(LessonPackage, body.package_id)
        if pk is None or pk.student_user_id != ctx.user.id or pk.tutor_profile_id != t.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Package not found.")
        if pk.status != "active":
            raise HTTPException(status.HTTP_409_CONFLICT, "This package can't be used now.")
        if body.duration_minutes != pk.duration_minutes or body.subject != pk.subject:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("This package is for {subject} lessons of {n} minutes.", subject=pk.subject, n=pk.duration_minutes))
        if package_left(db, pk) < body.weeks:
            raise HTTPException(status.HTTP_409_CONFLICT, tx("Your package has {n} lessons left.", n=package_left(db, pk)))
    start = (body.start_at if body.start_at.tzinfo else body.start_at.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
    end = start + timedelta(minutes=body.duration_minutes)
    earliest, latest = notice_window()
    if not earliest <= start <= latest:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a time at least a few hours from now and within the next two months.")
    if start.minute % 15 or start.second or start.microsecond:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Lessons start on the quarter hour.")
    starts = _series_starts(t, start, body.weeks)
    if starts[-1] > latest:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("The last weekly lesson must be within the next {days} days. Choose fewer weeks.",
                                                                      days=get_settings().booking_max_days_ahead))
    slots, tz, off, extra = slots_of(db, t), zone(t.time_zone), days_off(db, t.id), extras_of(db, t.id)
    many = len(starts) > 1
    # Lock the tutor while checking and booking, so two students cannot take the same time at the same moment.
    db.execute(select(TutorProfile.id).where(TutorProfile.id == t.id).with_for_update())
    for week, s0 in enumerate(starts, 1):
        e0 = s0 + timedelta(minutes=body.duration_minutes)
        if not (inside_availability(slots, tz, s0, e0) or in_extra(extra, s0, e0)) or on_time_off(off, tz, s0, e0):
            raise HTTPException(status.HTTP_409_CONFLICT, tx("Week {n}: the tutor is not available at that time.", n=week) if many
                                else "The tutor is not available at that time.")
        if clashes(db, tutor_id=t.id, start=s0, end=e0):
            raise HTTPException(status.HTTP_409_CONFLICT, tx("Week {n}: that time is already taken.", n=week) if many
                                else "That time was just taken. Please choose another.")
        if clashes(db, student_id=ctx.user.id, start=s0, end=e0):
            raise HTTPException(status.HTTP_409_CONFLICT, tx("Week {n}: you already have a lesson at that time.", n=week) if many
                                else "You already have a lesson at that time.")
    # A weekly series counts as one request here.
    open_count = db.scalar(select(func.count(func.distinct(func.coalesce(Booking.series_id, Booking.id))))
                           .where(Booking.student_user_id == ctx.user.id, Booking.status.in_(("pending_guardian", "requested")))) or 0
    if open_count >= 5:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You have 5 requests waiting for an answer. Wait for a reply or cancel one.")
    if not limiter.hit(f"booking:{ctx.user.id}", 10, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many booking requests this hour.")

    minor = family.is_minor(db, ctx.user.id)
    guardian = _guardian_for(db, ctx.user.id) if minor else None
    if minor and guardian is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A parent or guardian must be linked to your account before you can book a tutor.")
    needs_guardian = False
    if guardian is not None:
        c = family.controls_for(db, ctx.user.id)
        needs_guardian = c.require_tutor_approval or c.require_booking_approval
    series = str(uuid.uuid4()) if many else None
    normal = price_for(t, body.duration_minutes)
    first_price, promo = (normal, None) if pk else first_lesson_price(db, t, ctx.user.id, body.duration_minutes, normal)
    made = []
    for k, s0 in enumerate(starts):
        made.append(Booking(student_user_id=ctx.user.id, tutor_profile_id=t.id, start_at=s0, end_at=s0 + timedelta(minutes=body.duration_minutes),
                            duration_minutes=body.duration_minutes, subject=body.subject, note=body.note,
                            status="pending_guardian" if needs_guardian else "requested", guardian_user_id=guardian.id if guardian else None,
                            price_amount=pk.price_amount // pk.size if pk else (first_price if k == 0 else normal), currency=t.currency,
                            series_id=series, package_id=pk.id if pk else None, promo=promo if k == 0 else None))
    db.add_all(made)
    db.flush()
    b = made[0]
    audit.record(db, "booking.created", actor_user_id=ctx.user.id, target_type="booking", target_id=b.id, request=request,
                 details={"weeks": len(made)} if many else None)
    db.commit()
    tutor_user = db.get(User, t.user_id)
    if needs_guardian:
        if many:
            notify(db, guardian, "lesson.guardian_approval_series", name=ctx.user.profile.full_name, n=len(made), subject=body.subject, when=iso(start))
        else:
            notify(db, guardian, "lesson.guardian_approval", name=ctx.user.profile.full_name, subject=body.subject, when=iso(start))
    elif many:
        notify(db, tutor_user, "lesson.new_series", n=len(made), subject=body.subject, when=iso(start))
    else:
        notify(db, tutor_user, "lesson.new_request", subject=body.subject, when=iso(start))
    return _booking_out(db, b, "student")


@router.get("/bookings", response_model=list[BookingOut])
def my_bookings(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[BookingOut]:
    out: list[BookingOut] = []
    for b in db.scalars(select(Booking).where(Booking.student_user_id == ctx.user.id).order_by(Booking.start_at.desc()).limit(100)):
        expire_stale(db, b)
        out.append(_booking_out(db, b, "student"))
    t = db.scalar(select(TutorProfile).where(TutorProfile.user_id == ctx.user.id))
    if t is not None:
        for b in db.scalars(select(Booking).where(Booking.tutor_profile_id == t.id, Booking.status != "pending_guardian", Booking.group_id.is_(None))
                            .order_by(Booking.start_at.desc()).limit(200)):
            expire_stale(db, b)
            out.append(_booking_out(db, b, "tutor"))
    db.commit()
    return out


@router.get("/bookings/{booking_id}", response_model=BookingOut)
def one_booking(booking_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> BookingOut:
    """One lesson, for its student, its tutor or the child's parent (the lesson room uses it for group lessons)."""
    b = db.get(Booking, booking_id)
    role = _call_role(db, b, ctx.user.id) if b else None
    if b is None or role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    expire_stale(db, b)
    db.commit()
    return _booking_out(db, b, role)


def _as_tutor(db: Session, booking_id: str, user_id: str) -> Booking:
    b = db.get(Booking, booking_id)
    t = db.get(TutorProfile, b.tutor_profile_id) if b else None
    # Tutors never see a child's request before the guardian approves it.
    if b is None or t is None or t.user_id != user_id or b.status == "pending_guardian":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    expire_stale(db, b)
    return b


class ReasonIn(StrictModel):
    reason: str = Field(default="", max_length=500)


def _accept(db: Session, b: Booking) -> bool:
    """Accept one requested lesson unless the tutor already has another accepted lesson at that time."""
    if b.status != "requested" or as_utc(b.start_at) <= utcnow():
        return False
    if db.scalar(select(Booking.id).where(Booking.tutor_profile_id == b.tutor_profile_id, Booking.status == "accepted", Booking.id != b.id,
                                          Booking.start_at < b.end_at, Booking.end_at > b.start_at).limit(1)):
        return False
    b.status = "accepted"
    b.payment_status = "paid" if b.package_id else "awaiting_payment" if b.price_amount > 0 else "not_required"  # package lessons are paid already
    return True


def _tell_accepted(db: Session, b: Booking, n: int) -> None:
    student = db.get(User, b.student_user_id)
    pay = "_pay" if b.payment_status == "awaiting_payment" else ""
    if n > 1:
        if not family.is_minor(db, b.student_user_id):
            notify(db, student, "lesson.series_accepted" + pay, n=n, subject=b.subject, when=iso(b.start_at))
        if b.guardian_user_id:
            notify(db, db.get(User, b.guardian_user_id), "lesson.child_series_accepted" + pay, n=n, subject=b.subject, when=iso(b.start_at))
        return
    if not family.is_minor(db, b.student_user_id):
        notify(db, student, "lesson.accepted" + pay, subject=b.subject, when=iso(b.start_at))
    if b.guardian_user_id:
        notify(db, db.get(User, b.guardian_user_id), "lesson.child_accepted" + pay, subject=b.subject, when=iso(b.start_at))


def _live_tutor(db: Session, b: Booking) -> None:
    t = db.get(TutorProfile, b.tutor_profile_id)
    if t is None or t.status != "approved":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your tutor profile is not live right now.")


@router.post("/bookings/{booking_id}/accept", response_model=BookingOut)
def accept_booking(booking_id: str, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> BookingOut:
    b = _as_tutor(db, booking_id, ctx.user.id)
    _live_tutor(db, b)
    if b.status != "requested":
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "This request can't be accepted any more.")
    if not _accept(db, b):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already accepted another lesson at this time.")
    audit.record(db, "booking.accepted", actor_user_id=ctx.user.id, target_type="booking", target_id=b.id, request=request)
    db.commit()
    _tell_accepted(db, b, 1)
    return _booking_out(db, b, "tutor")


class SeriesResult(BaseModel):
    done: int      # lessons accepted, declined or approved
    left: int      # lessons in the series still waiting (for example a clash with another accepted lesson)
    message: str


def _series_of(db: Session, b: Booking, status_: str) -> list[Booking]:
    if not b.series_id:
        return [b]
    rows = list(db.scalars(select(Booking).where(Booking.series_id == b.series_id).order_by(Booking.start_at)))
    for x in rows:
        expire_stale(db, x)
    return [x for x in rows if x.status == status_]


@router.post("/bookings/{booking_id}/accept-series", response_model=SeriesResult)
def accept_series(booking_id: str, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> SeriesResult:
    """Accept every waiting lesson of a weekly series. Lessons that clash with another accepted lesson stay waiting."""
    b = _as_tutor(db, booking_id, ctx.user.id)
    _live_tutor(db, b)
    waiting = _series_of(db, b, "requested")
    db.execute(select(TutorProfile.id).where(TutorProfile.id == b.tutor_profile_id).with_for_update())
    done = [x for x in waiting if _accept(db, x)]
    if not done:
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "None of these lessons can be accepted. Check for clashes with lessons you already accepted.")
    audit.record(db, "booking.series_accepted", actor_user_id=ctx.user.id, target_type="booking", target_id=done[0].id, request=request,
                 details={"accepted": len(done), "series": b.series_id})
    db.commit()
    _tell_accepted(db, done[0], len(done))
    left = len(waiting) - len(done)
    msg = tx("Accepted {n} lessons.", n=len(done)) if not left else tx("Accepted {n} lessons. {left} clash with lessons you already accepted, so they are still waiting.",
                                                                       n=len(done), left=left)
    return SeriesResult(done=len(done), left=left, message=translate(msg))


@router.post("/bookings/{booking_id}/decline-series", response_model=SeriesResult)
def decline_series(booking_id: str, body: ReasonIn, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> SeriesResult:
    b = _as_tutor(db, booking_id, ctx.user.id)
    waiting = _series_of(db, b, "requested")
    if not waiting:
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "No lessons in this series are waiting for your answer.")
    for x in waiting:
        x.status, x.status_reason, x.cancelled_by = "declined", body.reason, "tutor"
    db.commit()
    first = waiting[0]
    if len(waiting) > 1:
        notify(db, db.get(User, first.student_user_id), "lesson.series_declined", n=len(waiting), subject=first.subject, when=iso(first.start_at))
    else:
        notify(db, db.get(User, first.student_user_id), "lesson.declined", note=body.reason, subject=first.subject, when=iso(first.start_at))
    return SeriesResult(done=len(waiting), left=0, message=translate(tx("Declined {n} lessons.", n=len(waiting))))


@router.post("/bookings/{booking_id}/decline", response_model=BookingOut)
def decline_booking(booking_id: str, body: ReasonIn, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> BookingOut:
    b = _as_tutor(db, booking_id, ctx.user.id)
    if b.status not in ("requested", "accepted"):
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "This booking can't be declined now.")
    if b.status == "accepted" and as_utc(b.start_at) <= utcnow():
        raise HTTPException(status.HTTP_409_CONFLICT, "The lesson has already started.")
    b.status, b.status_reason, b.cancelled_by = ("declined" if b.status == "requested" else "cancelled"), body.reason, "tutor"
    if start_refund(db, b, "Cancelled by the tutor."):
        b.status_reason = (body.reason + " " + tx("A full refund is on its way.")).strip()  # just the note is translated when shown
    elif b.payment_status == "awaiting_payment":
        b.payment_status = "not_required"
    db.commit()
    notify(db, db.get(User, b.student_user_id), "lesson.declined" if b.status == "declined" else "lesson.cancelled_by_tutor",
           note=b.status_reason, subject=b.subject, when=iso(b.start_at))
    return _booking_out(db, b, "tutor")


class MeetingIn(StrictModel):
    meeting_url: str = Field(max_length=500)


_SAFE_URL = re.compile(r"^https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/[^\s<>\"']*)?$")


@router.patch("/bookings/{booking_id}/meeting", response_model=BookingOut)
def set_meeting(booking_id: str, body: MeetingIn, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> BookingOut:
    b = _as_tutor(db, booking_id, ctx.user.id)
    if b.status != "accepted":
        raise HTTPException(status.HTTP_409_CONFLICT, "Add a meeting link after accepting the lesson.")
    if not _SAFE_URL.match(body.meeting_url):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Use a full https:// link (for example Google Meet, Zoom or Jitsi).")
    b.meeting_url = body.meeting_url
    db.commit()
    return _booking_out(db, b, "tutor")


@router.post("/bookings/{booking_id}/complete", response_model=BookingOut)
def complete_booking(booking_id: str, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> BookingOut:
    b = _as_tutor(db, booking_id, ctx.user.id)
    if b.status != "accepted" or as_utc(b.end_at) > utcnow():
        raise HTTPException(status.HTTP_409_CONFLICT, "You can mark a lesson as done after it ends.")
    if b.payment_status not in ("paid", "not_required"):
        raise HTTPException(status.HTTP_409_CONFLICT, "This lesson was not paid.")
    b.status = "completed"
    db.commit()
    from app.services import referrals
    referrals.reward_if_due(db, b)  # an invited friend's first paid lesson: both get a reward code
    return _booking_out(db, b, "tutor")


# =============================================================================================
# Lesson reports
# =============================================================================================
REPORT_DAYS = 7  # the tutor can write or change the report for this long after the lesson
HOW_IT_WENT = ("needs_practice", "doing_well", "excellent")
# The same rule as the room's chat: in lessons with a student under 18, contact details stay inside Lisan.
CONTACT = re.compile(r"(https?://|www\.|\b[\w.+-]+@[\w-]+\.[\w.-]+|(?:\+|\b)\d[\d\s().-]{6,}\d)", re.I)


def _can_report(b: Booking) -> bool:
    end = as_utc(b.end_at)
    return b.status in ("accepted", "completed") and b.payment_status in ("paid", "not_required") and end <= utcnow() < end + timedelta(days=REPORT_DAYS)


def _report_out(r: LessonReport | None) -> dict | None:
    return None if r is None else {"covered": r.covered, "homework": r.homework, "how_it_went": r.how_it_went, "updated_at": as_utc(r.updated_at).isoformat()}


class ReportIn(StrictModel):
    covered: str = Field(min_length=3, max_length=1000)
    homework: str = Field(default="", max_length=1000)
    how_it_went: Literal["needs_practice", "doing_well", "excellent"] | None = None


@router.put("/bookings/{booking_id}/report", response_model=BookingOut)
def write_report(booking_id: str, body: ReportIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")),
                 db: Session = Depends(get_db)) -> BookingOut:
    b = _as_tutor(db, booking_id, ctx.user.id)
    if not _can_report(b):
        raise HTTPException(status.HTTP_409_CONFLICT, tx("You can write a lesson report after the lesson ends, for {days} days.", days=REPORT_DAYS))
    covered, homework = body.covered.strip(), body.homework.strip()
    if len(covered) < 3:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Say what you covered in the lesson.")
    minor = family.is_minor(db, b.student_user_id)
    if minor and (CONTACT.search(covered) or CONTACT.search(homework)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Links, phone numbers and email addresses can't be sent in lessons with students under 18.")
    if not limiter.hit(f"report:{ctx.user.id}", 60, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please try again later.")
    r = db.scalar(select(LessonReport).where(LessonReport.booking_id == b.id))
    first = r is None
    if first:
        r = LessonReport(booking_id=b.id, tutor_user_id=ctx.user.id, covered=covered, homework=homework, how_it_went=body.how_it_went)
        db.add(r)
    else:
        r.covered, r.homework, r.how_it_went = covered, homework, body.how_it_went
    audit.record(db, "booking.report_written" if first else "booking.report_changed", actor_user_id=ctx.user.id, target_type="booking",
                 target_id=b.id, request=request)
    db.commit()
    if first:  # one notice, when the report first arrives
        tutor = ctx.user.profile.full_name
        if not minor:
            notify(db, db.get(User, b.student_user_id), "lesson.report", tutor=tutor, subject=b.subject, when=iso(b.start_at))
        guardian = b.guardian_user_id or (db.scalar(select(ParentChildLink.parent_user_id).where(
            ParentChildLink.child_user_id == b.student_user_id, ParentChildLink.status == "active").limit(1)) if minor else None)
        if guardian:
            notify(db, db.get(User, guardian), "lesson.child_report", tutor=tutor, subject=b.subject, when=iso(b.start_at))
    return _booking_out(db, b, "tutor")


# =============================================================================================
# Live video lessons
# =============================================================================================
def call_window(b: Booking) -> tuple[datetime, datetime]:
    s = get_settings()
    return (as_utc(b.start_at) - timedelta(minutes=s.calls_join_early_minutes),
            as_utc(b.end_at) + timedelta(minutes=s.calls_stay_after_minutes))


class CallIn(StrictModel):
    backup: bool = False  # the app asks for the backup server when the main one can't be reached


class CallOut(BaseModel):
    url: str
    token: str
    room: str
    expires_at: datetime
    role: Literal["student", "tutor", "guardian"]
    server: Literal["primary", "backup"]
    has_backup: bool
    subject: str
    tutor_name: str
    student_name: str


def _call_role(db: Session, b: Booking, user_id: str) -> Literal["student", "tutor", "guardian"] | None:
    if b.student_user_id == user_id:
        return "student"
    t = db.get(TutorProfile, b.tutor_profile_id)
    if t is not None and t.user_id == user_id and b.status != "pending_guardian":
        return "tutor"
    if db.scalar(select(ParentChildLink.id).where(ParentChildLink.parent_user_id == user_id, ParentChildLink.child_user_id == b.student_user_id,
                                                  ParentChildLink.status == "active").limit(1)):
        return "guardian"  # a parent or guardian may join their child's lesson at any time
    return None


@router.post("/bookings/{booking_id}/call", response_model=CallOut)
def join_call(booking_id: str, body: CallIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> CallOut:
    b = db.get(Booking, booking_id)
    role = _call_role(db, b, ctx.user.id) if b else None
    if b is None or role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    found = calls.servers()
    if not found:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Video lessons are not available yet. Use the meeting link from your tutor, if there is one.")
    server = next((x for x in found if x.name == "backup"), None) if body.backup else found[0]
    if server is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The video server can't be reached right now. Please try again in a minute.")
    expire_stale(db, b)
    if b.status != "accepted" or b.payment_status not in ("paid", "not_required"):
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "This lesson is not confirmed, so the video room is closed.")
    t = db.get(TutorProfile, b.tutor_profile_id)
    if t is None or t.status != "approved":
        raise HTTPException(status.HTTP_409_CONFLICT, "This tutor can't teach right now, so the video room is closed.")
    opens, closes = call_window(b)
    now = utcnow()
    if now < opens:
        raise HTTPException(status.HTTP_409_CONFLICT, tx("The video room opens {minutes} minutes before the lesson starts.",
                                                                minutes=get_settings().calls_join_early_minutes))
    if now >= closes:
        raise HTTPException(status.HTTP_409_CONFLICT, "This lesson has ended, so the video room is closed.")
    if not limiter.hit(f"call:{ctx.user.id}:{b.id}", 30, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries to join. Please wait a few minutes.")

    st = db.get(User, b.student_user_id)
    tu = db.get(User, t.user_id)
    first = _first_name(st) if st else ""
    tutor_name = tu.profile.full_name if tu else ""
    # Inside the room everyone sees the student's first name only, as tutors do everywhere else.
    # A parent shows by first name; the website and app add a "parent" label from the role in the pass.
    shown = {"student": first, "tutor": tutor_name, "guardian": _first_name(ctx.user)}[role]
    room = calls.room_name(b.group_id or b.id)  # everyone in a group lesson meets in one room
    token = calls.join_token(server, identity=f"{role}:{ctx.user.id}", name=shown, room=room,
                             expires_at=int(closes.timestamp()), metadata={"role": role},
                             sources=calls.PARENT if role == "guardian" else calls.TUTOR_AND_STUDENT)
    first_time = db.scalar(select(LessonJoin.id).where(LessonJoin.booking_id == b.id, LessonJoin.user_id == ctx.user.id).limit(1)) is None
    db.add(LessonJoin(booking_id=b.id, user_id=ctx.user.id, role=role, server=server.name))
    if first_time:
        audit.record(db, "booking.call_joined", actor_user_id=ctx.user.id, target_type="booking", target_id=b.id,
                     details={"role": role, "server": server.name}, request=request)
    db.commit()
    g = db.get(GroupLesson, b.group_id) if b.group_id else None
    return CallOut(url=server.url, token=token, room=room, expires_at=closes, role=role, server=server.name,
                   has_backup=len(found) > 1, subject=b.subject, tutor_name=tutor_name,
                   student_name=g.title if (g and role == "tutor") else st.profile.full_name if (st and role != "tutor") else first)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: str, body: ReasonIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> BookingOut:
    b = db.get(Booking, booking_id)
    if b is None or b.student_user_id != ctx.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    expire_stale(db, b)
    if b.status not in ("pending_guardian", "requested", "accepted") or as_utc(b.start_at) <= utcnow():
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "This booking can't be cancelled now.")
    was_with_tutor = b.status in ("requested", "accepted")
    b.status, b.status_reason, b.cancelled_by = "cancelled", body.reason, "student"
    if b.payment_status == "paid":
        hours_left = (as_utc(b.start_at) - utcnow()).total_seconds() / 3600
        if hours_left >= get_settings().full_refund_hours:
            start_refund(db, b, "Cancelled by the student in time for a full refund.")
        else:
            b.payment_status = "not_refunded"  # late cancellation: the tutor keeps the lesson fee
    elif b.payment_status == "awaiting_payment":
        b.payment_status = "not_required"
    db.commit()
    if was_with_tutor:
        t = db.get(TutorProfile, b.tutor_profile_id)
        notify(db, db.get(User, t.user_id) if t else None, "lesson.cancelled_by_student", subject=b.subject, when=iso(b.start_at))
    if b.group_id:
        from app.api.groups import seat_freed

        seat_freed(db, b.group_id)
    return _booking_out(db, b, "student")


class ReviewIn(StrictModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)


def _save_review(db: Session, b: Booking, rating: int, comment: str, *, by_guardian: bool) -> None:
    if b.status != "completed":
        raise HTTPException(status.HTTP_409_CONFLICT, "You can review a tutor after the lesson is completed.")
    if db.scalar(select(TutorReview.id).where(TutorReview.booking_id == b.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already reviewed this lesson.")
    if not _review_open(b):
        raise HTTPException(status.HTTP_409_CONFLICT, tx("You can rate a lesson for {days} days after it ends.", days=REVIEW_DAYS))
    db.add(TutorReview(booking_id=b.id, tutor_profile_id=b.tutor_profile_id, student_user_id=b.student_user_id, rating=rating,
                       comment=comment.strip(), by_guardian=by_guardian))
    db.commit()
    t = db.get(TutorProfile, b.tutor_profile_id)
    notify(db, db.get(User, t.user_id) if t else None, "lesson.new_review", rating=rating, subject=b.subject, when=iso(b.start_at))


@router.post("/bookings/{booking_id}/review", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def review_booking(booking_id: str, body: ReviewIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> BookingOut:
    b = db.get(Booking, booking_id)
    if b is None or b.student_user_id != ctx.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    if family.is_minor(db, ctx.user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your parent or guardian can rate this lesson.")
    _save_review(db, b, body.rating, body.comment, by_guardian=False)
    return _booking_out(db, b, "student")


# =============================================================================================
# Guardian decisions (called from the family router)
# =============================================================================================
def guardian_bookings(db: Session, parent_id: str, child_id: str) -> list[BookingOut]:
    family.active_link(db, parent_id, child_id)
    out = []
    for b in db.scalars(select(Booking).where(Booking.student_user_id == child_id).order_by(Booking.start_at.desc()).limit(50)):
        expire_stale(db, b)
        out.append(_booking_out(db, b, "guardian", parent_id))
    db.commit()
    return out


def guardian_decide(db: Session, parent: User, booking_id: str, approve: bool, reason: str, request: Request, series: bool = False) -> BookingOut:
    b = db.get(Booking, booking_id)
    if b is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    family.active_link(db, parent.id, b.student_user_id)
    expire_stale(db, b)
    if b.status != "pending_guardian":
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "This booking is not waiting for your approval.")
    t = db.get(TutorProfile, b.tutor_profile_id)
    if approve and (t is None or t.status != "approved" or not t.minors_cleared):
        raise HTTPException(status.HTTP_409_CONFLICT, "This tutor can't take the lesson any more.")
    if b.group_id:
        return _guardian_group_seat(db, parent, b, approve, reason, request)
    group = _series_of(db, b, "pending_guardian") if series else [b]
    for x in group:
        x.status = "requested" if approve else "declined"
        x.status_reason = "" if approve else (reason or tx("Declined by parent or guardian."))
        x.guardian_user_id, x.guardian_decided_at = parent.id, utcnow()
        if not approve:
            x.cancelled_by = "guardian"
    audit.record(db, "booking.guardian_" + ("approved" if approve else "declined"), actor_user_id=parent.id, target_type="booking", target_id=b.id, request=request,
                 details={"lessons": len(group)} if len(group) > 1 else None)
    db.commit()
    if approve:
        first = group[0]
        tutor_user = db.get(User, t.user_id) if t else None
        if len(group) > 1:
            notify(db, tutor_user, "lesson.new_series_approved", n=len(group), subject=first.subject, when=iso(first.start_at))
        else:
            notify(db, tutor_user, "lesson.new_request_approved", subject=first.subject, when=iso(first.start_at))
    return _booking_out(db, b, "guardian", parent.id)


def _guardian_group_seat(db: Session, parent: User, b: Booking, approve: bool, reason: str, request: Request) -> BookingOut:
    from app.api.groups import approve_seat, joined_seat

    if approve:
        approve_seat(db, b)
    else:
        b.status, b.status_reason, b.cancelled_by = "declined", reason or tx("Declined by parent or guardian."), "guardian"
    b.guardian_user_id, b.guardian_decided_at = parent.id, utcnow()
    audit.record(db, "booking.guardian_" + ("approved" if approve else "declined"), actor_user_id=parent.id, target_type="booking", target_id=b.id,
                 request=request, details={"group_id": b.group_id})
    db.commit()
    g = db.get(GroupLesson, b.group_id)
    if approve and g is not None:
        joined_seat(db, g, b)
    elif not approve:
        from app.api.groups import seat_freed

        seat_freed(db, b.group_id)
    return _booking_out(db, b, "guardian", parent.id)


def guardian_review(db: Session, parent: User, booking_id: str, rating: int, comment: str) -> BookingOut:
    """A parent or guardian rates a child's completed lesson. The child is never named on the tutor's page."""
    b = db.get(Booking, booking_id)
    if b is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    family.active_link(db, parent.id, b.student_user_id)
    _save_review(db, b, rating, comment, by_guardian=True)
    return _booking_out(db, b, "guardian", parent.id)


# =============================================================================================
# Verification (administrators)
# =============================================================================================
class AdminTutorOut(MyTutorOut):
    user_id: str
    name: str
    email: str | None
    submitted_at: datetime | None


def _admin_out(db: Session, t: TutorProfile) -> AdminTutorOut:
    u = db.get(User, t.user_id)
    return AdminTutorOut(**_my_out(db, t).model_dump(), user_id=t.user_id, name=u.profile.full_name if u else "", email=u.email if u else None,  # type: ignore[union-attr]
                         submitted_at=as_utc(t.submitted_at) if t.submitted_at else None)


@router.get("/admin/tutors", response_model=list[AdminTutorOut])
def admin_tutors(status_: str | None = Query(default=None, alias="status", pattern="^(draft|submitted|approved|rejected|suspended|video|documents)$"),
                 ctx: AuthContext = Depends(require_permission("tutors:verify")), db: Session = Depends(get_db)) -> list[AdminTutorOut]:
    """status=video: tutors whose intro video waits for a check."""
    stmt = select(TutorProfile).order_by(TutorProfile.submitted_at.desc().nullslast(), TutorProfile.created_at.desc()).limit(200)
    if status_ == "video":
        stmt = stmt.where(TutorProfile.video_status == "pending")
    elif status_ == "documents":  # live tutors who added a document (a qualification, say) that waits for a check
        stmt = stmt.where(TutorProfile.status == "approved", TutorProfile.id.in_(select(TutorDocument.tutor_profile_id).where(TutorDocument.status == "pending")))
    elif status_:
        stmt = stmt.where(TutorProfile.status == status_)
    return [_admin_out(db, t) for t in db.scalars(stmt)]


@router.get("/admin/tutors/documents/{document_id}/file")
def admin_document_file(document_id: str, request: Request, ctx: AuthContext = Depends(require_permission("tutors:verify")), db: Session = Depends(get_db)) -> Response:
    d = db.get(TutorDocument, document_id)
    f = db.get(StoredFile, d.file_id) if d else None
    if d is None or f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    audit.record(db, "tutor.document_viewed", actor_user_id=ctx.user.id, target_type="tutor_document", target_id=d.id, request=request)
    db.commit()
    return Response(get_storage().read(f.storage_key), media_type=f.content_type, headers={
        "Content-Disposition": content_disposition("inline", f.original_name), "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox"})


class DocDecisionIn(StrictModel):
    status: Literal["accepted", "rejected"]


@router.post("/admin/tutors/documents/{document_id}", response_model=DocumentOut)
def admin_document_decision(document_id: str, body: DocDecisionIn, request: Request, ctx: AuthContext = Depends(require_permission("tutors:verify")),
                            db: Session = Depends(get_db)) -> DocumentOut:
    d = db.get(TutorDocument, document_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    d.status = body.status
    audit.record(db, f"tutor.document_{body.status}", actor_user_id=ctx.user.id, target_type="tutor_document", target_id=d.id, request=request)
    db.commit()
    return _doc_out(db, d)


class TutorDecisionIn(StrictModel):
    decision: Literal["approve", "reject", "suspend"]
    comment: str = Field(default="", max_length=2000)
    minors_cleared: bool = False


@router.post("/admin/tutors/{tutor_id}/review", response_model=AdminTutorOut)
def admin_review_tutor(tutor_id: str, body: TutorDecisionIn, request: Request, ctx: AuthContext = Depends(require_permission("tutors:verify")),
                       db: Session = Depends(get_db)) -> AdminTutorOut:
    t = db.get(TutorProfile, tutor_id)
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tutor not found.")
    if t.user_id == ctx.user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Someone else must verify your own tutor profile.")
    if body.decision == "approve":
        if t.status != "submitted":
            raise HTTPException(status.HTTP_409_CONFLICT, "Only submitted applications can be approved.")
        accepted_ids = db.scalar(select(func.count(TutorDocument.id)).where(TutorDocument.tutor_profile_id == t.id, TutorDocument.kind == "id_document", TutorDocument.status == "accepted"))
        if not accepted_ids:
            raise HTTPException(status.HTTP_409_CONFLICT, "Accept the identity document first.")
        if body.minors_cleared:
            ok_bg = db.scalar(select(func.count(TutorDocument.id)).where(TutorDocument.tutor_profile_id == t.id, TutorDocument.kind == "background_check", TutorDocument.status == "accepted"))
            if not ok_bg:
                raise HTTPException(status.HTTP_409_CONFLICT, "Accept a background check before clearing this tutor for students under 18.")
        t.status, t.approved_at, t.minors_cleared = "approved", utcnow(), body.minors_cleared
        role = db.scalar(select(Role).where(Role.key == "teacher"))
        if role and not db.scalar(select(UserRole.id).where(UserRole.user_id == t.user_id, UserRole.role_id == role.id)):
            db.add(UserRole(user_id=t.user_id, role_id=role.id, granted_by=ctx.user.id))
    elif body.decision == "reject":
        if not body.comment:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Tell the applicant what to fix.")
        t.status = "rejected"
    else:
        if not body.comment:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Give a reason for the suspension.")
        t.status, t.minors_cleared = "suspended", False
        # Open requests can't go ahead with a suspended tutor.
        for b in db.scalars(select(Booking).where(Booking.tutor_profile_id == t.id, Booking.status.in_(("pending_guardian", "requested", "accepted")))):
            b.status, b.status_reason, b.cancelled_by = "cancelled", "The tutor is no longer available.", "tutor"
            if not start_refund(db, b, "Tutor suspended.") and b.payment_status == "awaiting_payment":
                b.payment_status = "not_required"
            notify(db, db.get(User, b.student_user_id), "lesson.tutor_unavailable", commit=False, subject=b.subject, when=iso(b.start_at))
    t.review_comment, t.reviewed_by = body.comment, ctx.user.id
    audit.record(db, f"tutor.{body.decision}", actor_user_id=ctx.user.id, target_type="tutor_profile", target_id=t.id, request=request,
                 details={"minors_cleared": t.minors_cleared})
    db.commit()
    applicant = db.get(User, t.user_id)
    key = {"approve": "tutor.approved", "reject": "tutor.changes", "suspend": "tutor.suspended"}[body.decision]
    notify(db, applicant, key, note=None if body.decision == "approve" else body.comment)
    return _admin_out(db, t)


# =============================================================================================
# Reviews: the tutor's own list and one reply each; administrators can hide and show reviews
# =============================================================================================
class MyReviewOut(ReviewOut):
    subject: str
    lesson_at: datetime
    hidden: bool
    can_reply: bool


@router.get("/tutors/me/reviews", response_model=list[MyReviewOut])
def my_reviews(ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> list[MyReviewOut]:
    t = _my_profile(db, ctx.user.id)
    out = []
    for r in db.scalars(select(TutorReview).where(TutorReview.tutor_profile_id == t.id).order_by(TutorReview.created_at.desc()).limit(100)):
        b = db.get(Booking, r.booking_id)
        out.append(MyReviewOut(**_review_out(db, r).model_dump(), subject=b.subject if b else "", lesson_at=as_utc(b.start_at) if b else as_utc(r.created_at),
                               hidden=r.hidden, can_reply=r.reply is None and not r.hidden))
    return out


class ReplyIn(StrictModel):
    text: str = Field(min_length=1, max_length=1000)


@router.put("/tutors/me/reviews/{review_id}/reply", response_model=MyReviewOut)
def reply_to_review(review_id: str, body: ReplyIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")),
                    db: Session = Depends(get_db)) -> MyReviewOut:
    t = _my_profile(db, ctx.user.id)
    r = db.get(TutorReview, review_id)
    if r is None or r.tutor_profile_id != t.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found.")
    if r.hidden:
        raise HTTPException(status.HTTP_409_CONFLICT, "This review is hidden, so it can't be answered.")
    if r.reply is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You already answered this review.")
    text = body.text.strip()
    if not text:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Write your answer first.")
    b = db.get(Booking, r.booking_id)
    if b is not None and family.is_minor(db, b.student_user_id) and CONTACT.search(text):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Links, phone numbers and email addresses can't be sent in lessons with students under 18.")
    r.reply, r.reply_at = text, utcnow()
    audit.record(db, "tutor.review_replied", actor_user_id=ctx.user.id, target_type="tutor_review", target_id=r.id, request=request)
    db.commit()
    if b is not None:
        tu = db.get(User, t.user_id)
        name = tu.profile.full_name if tu and tu.profile else ""
        if r.by_guardian and b.guardian_user_id:
            notify(db, db.get(User, b.guardian_user_id), "lesson.child_review_reply", tutor=name, subject=b.subject, when=iso(b.start_at))
        elif not r.by_guardian:
            notify(db, db.get(User, b.student_user_id), "lesson.review_reply", tutor=name, subject=b.subject, when=iso(b.start_at))
    return next(x for x in my_reviews(ctx, db) if x.id == r.id)


class AdminReviewOut(ReviewOut):
    tutor_id: str
    tutor_name: str
    hidden: bool
    reports: int


@router.get("/admin/tutors/reviews", response_model=list[AdminReviewOut])
def admin_reviews(hidden: bool | None = Query(default=None), ctx: AuthContext = Depends(require_permission("tutors:verify")),
                  db: Session = Depends(get_db)) -> list[AdminReviewOut]:
    from app.models.moderation import Report

    q = select(TutorReview).order_by(TutorReview.created_at.desc()).limit(200)
    if hidden is not None:
        q = q.where(TutorReview.hidden.is_(hidden))
    rows = list(db.scalars(q))
    counts = dict(db.execute(select(Report.target_id, func.count(Report.id))  # open reports from users ("Report review")
                             .where(Report.target_type == "review", Report.status == "open", Report.target_id.in_([r.id for r in rows]))
                             .group_by(Report.target_id)).all()) if rows else {}
    out = []
    for r in rows:
        t = db.get(TutorProfile, r.tutor_profile_id)
        tu = db.get(User, t.user_id) if t else None
        out.append(AdminReviewOut(**_review_out(db, r).model_dump(), tutor_id=r.tutor_profile_id, tutor_name=tu.profile.full_name if tu and tu.profile else "",
                                  hidden=r.hidden, reports=int(counts.get(r.id, 0))))
    return out


@router.post("/admin/tutors/reviews/{review_id}/show", status_code=status.HTTP_204_NO_CONTENT)
def show_review(review_id: str, request: Request, ctx: AuthContext = Depends(require_permission("tutors:verify")), db: Session = Depends(get_db)) -> None:
    r = db.get(TutorReview, review_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found.")
    r.hidden = False
    audit.record(db, "tutor.review_shown", actor_user_id=ctx.user.id, target_type="tutor_review", target_id=r.id, request=request)
    db.commit()


@router.post("/admin/tutors/reviews/{review_id}/hide", status_code=status.HTTP_204_NO_CONTENT)
def hide_review(review_id: str, request: Request, ctx: AuthContext = Depends(require_permission("tutors:verify")), db: Session = Depends(get_db)) -> None:
    r = db.get(TutorReview, review_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found.")
    r.hidden = True
    audit.record(db, "tutor.review_hidden", actor_user_id=ctx.user.id, target_type="tutor_review", target_id=r.id, request=request)
    db.commit()

