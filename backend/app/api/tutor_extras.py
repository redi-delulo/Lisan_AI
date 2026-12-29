"""Tutor extras: time off, favourite tutors, intro videos and lesson packages.

- Time off: whole days in the tutor's time zone. Nobody can book them; open requests on them are flagged for the tutor.
- Favourites: anyone signed in can save a tutor. When a saved tutor adds new free times, adults who saved them get one
  notice (at most once a day per tutor).
- Intro video: MP4 or WebM, up to 50 MB. Shown on the tutor's page only after the verification team approved it.
- Packages: 5 or 10 lessons with one tutor, one length and one subject, at the tutor's discount, paid once. Lessons
  booked from a package need no payment; one cancelled in time goes back into the package. Unused lessons can be
  refunded (finance returns that part of the payment). The tutor earns each lesson's share as it is taught.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.payments import CheckoutIn, PaymentOut, _out, _require, priced, provider_dep
from app.api.marketplace import DURATIONS, TutorCard, _applicant, _approved, _call_role, _card, _my_profile, _viewer_is_minor
from app.api.schemas import StrictModel
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.i18n import message_of, tx
from app.marketplace.service import days_off, on_time_off, price_for, zone
from app.models.base import as_utc, utcnow
from app.models.marketplace import OPEN_BOOKING_STATUSES, AvailabilityExtra, Booking, LessonNote, FavouriteTutor, LessonPackage, TutorProfile, TutorTimeOff
from app.models.payments import Payment
from app.models.school import StoredFile
from app.models.user import User
from app.payments.providers import Payer, PaymentProvider, PaymentUnavailable
from app.payments.service import package_left, package_payment, package_used
from app.rbac.deps import AuthContext, current_auth, optional_auth, require_permission
from app.school.uploads import UploadRejected, safe_display_name, validate_upload
from app.services import audit, family
from app.services.notices import notify
from app.services.storage import get_storage

router = APIRouter(tags=["tutor extras"])

MAX_OFF_DAYS = 90
VIDEO_MB = 50
PACKAGE_SIZES = (5, 10)
DISCOUNTS = (0, 5, 10, 15, 20, 25, 30)


# =============================================================================================
# Time off
# =============================================================================================
class TimeOffIn(StrictModel):
    first_day: date
    last_day: date
    note: str = Field(default="", max_length=200)


class TimeOffOut(BaseModel):
    id: str
    first_day: date
    last_day: date
    note: str
    waiting_requests: int     # requests not answered yet that fall on these days
    confirmed_lessons: int    # accepted lessons on these days: cancel them or keep them


def _affected(db: Session, t: TutorProfile, first: date, last: date) -> tuple[int, int]:
    tz = zone(t.time_zone)
    waiting = confirmed = 0
    for b in db.scalars(select(Booking).where(Booking.tutor_profile_id == t.id, Booking.status.in_(("pending_guardian", "requested", "accepted")),
                                              Booking.start_at > utcnow())):
        days = {as_utc(b.start_at).astimezone(tz).date(), (as_utc(b.end_at) - timedelta(minutes=1)).astimezone(tz).date()}
        if any(first <= d <= last for d in days):
            if b.status == "accepted":
                confirmed += 1
            elif b.status == "requested":
                waiting += 1
    return waiting, confirmed


def _off_out(db: Session, t: TutorProfile, o: TutorTimeOff) -> TimeOffOut:
    w, c = _affected(db, t, o.first_day, o.last_day)
    return TimeOffOut(id=o.id, first_day=o.first_day, last_day=o.last_day, note=o.note, waiting_requests=w, confirmed_lessons=c)


@router.get("/tutors/me/time-off", response_model=list[TimeOffOut])
def my_time_off(ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> list[TimeOffOut]:
    t = _my_profile(db, ctx.user.id)
    today = utcnow().astimezone(zone(t.time_zone)).date()
    rows = db.scalars(select(TutorTimeOff).where(TutorTimeOff.tutor_profile_id == t.id, TutorTimeOff.last_day >= today).order_by(TutorTimeOff.first_day))
    return [_off_out(db, t, o) for o in rows]


@router.post("/tutors/me/time-off", response_model=TimeOffOut, status_code=status.HTTP_201_CREATED)
def add_time_off(body: TimeOffIn, request: Request, ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> TimeOffOut:
    t = _my_profile(db, ctx.user.id)
    today = utcnow().astimezone(zone(t.time_zone)).date()
    if body.last_day < body.first_day:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The last day must be on or after the first day.")
    if body.first_day < today:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Time off can't start in the past.")
    if (body.last_day - body.first_day).days + 1 > MAX_OFF_DAYS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("Time off can be at most {n} days at a time.", n=MAX_OFF_DAYS))
    if body.first_day > today + timedelta(days=365):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Time off can be added up to a year ahead.")
    if db.scalar(select(TutorTimeOff.id).where(TutorTimeOff.tutor_profile_id == t.id, TutorTimeOff.first_day <= body.last_day,
                                               TutorTimeOff.last_day >= body.first_day).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "These days overlap time off you already added.")
    if db.scalar(select(TutorTimeOff.id).where(TutorTimeOff.tutor_profile_id == t.id, TutorTimeOff.last_day >= today).offset(29).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "You can have up to 30 periods of time off.")
    o = TutorTimeOff(tutor_profile_id=t.id, first_day=body.first_day, last_day=body.last_day, note=body.note.strip())
    db.add(o)
    audit.record(db, "tutor.time_off_added", actor_user_id=ctx.user.id, target_type="tutor_profile", target_id=t.id, request=request,
                 details={"first_day": body.first_day.isoformat(), "last_day": body.last_day.isoformat()})
    db.commit()
    return _off_out(db, t, o)


@router.delete("/tutors/me/time-off/{off_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_time_off(off_id: str, ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> None:
    t = _my_profile(db, ctx.user.id)
    o = db.get(TutorTimeOff, off_id)
    if o is None or o.tutor_profile_id != t.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
    db.delete(o)
    db.commit()


# =============================================================================================
# Extra free times (one-off, on top of the weekly hours)
# =============================================================================================
MAX_EXTRAS = 40
EXTRA_MAX_HOURS = 8


class ExtraIn(StrictModel):
    start_at: datetime
    end_at: datetime


class ExtraOut(BaseModel):
    id: str
    start_at: datetime
    end_at: datetime
    booked: int   # lessons (waiting or confirmed) inside this time


def _extra_out(db: Session, x: AvailabilityExtra) -> ExtraOut:
    n = db.scalar(select(func.count(Booking.id)).where(Booking.tutor_profile_id == x.tutor_profile_id, Booking.status.in_(OPEN_BOOKING_STATUSES),
                                                       Booking.start_at >= x.start_at, Booking.end_at <= x.end_at)) or 0
    return ExtraOut(id=x.id, start_at=as_utc(x.start_at), end_at=as_utc(x.end_at), booked=int(n))


@router.get("/tutors/me/extra-times", response_model=list[ExtraOut])
def list_extra_times(ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> list[ExtraOut]:
    t = _my_profile(db, ctx.user.id)
    rows = db.scalars(select(AvailabilityExtra).where(AvailabilityExtra.tutor_profile_id == t.id, AvailabilityExtra.end_at > utcnow()).order_by(AvailabilityExtra.start_at))
    return [_extra_out(db, x) for x in rows]


@router.post("/tutors/me/extra-times", response_model=ExtraOut, status_code=status.HTTP_201_CREATED)
def add_extra_time(body: ExtraIn, request: Request, ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> ExtraOut:
    """One extra free time on a single day, for example a Saturday morning before exams. Students can book inside it."""
    t = _my_profile(db, ctx.user.id)
    start, end = (body.start_at if body.start_at.tzinfo else body.start_at.replace(tzinfo=timezone.utc)), (body.end_at if body.end_at.tzinfo else body.end_at.replace(tzinfo=timezone.utc))
    start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    if start.minute % 15 or end.minute % 15 or start.second or end.second:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Times start and end on the quarter hour.")
    if end - start < timedelta(minutes=30):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "An extra free time is at least 30 minutes.")
    if end - start > timedelta(hours=EXTRA_MAX_HOURS):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("An extra free time can be at most {n} hours.", n=EXTRA_MAX_HOURS))
    if start <= utcnow():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a time in the future.")
    if start > utcnow() + timedelta(days=get_settings().booking_max_days_ahead):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("Extra free times can be added up to {days} days ahead.", days=get_settings().booking_max_days_ahead))
    if on_time_off(days_off(db, t.id), zone(t.time_zone), start, end):
        raise HTTPException(status.HTTP_409_CONFLICT, "That day is in your time off.")
    if db.scalar(select(AvailabilityExtra.id).where(AvailabilityExtra.tutor_profile_id == t.id, AvailabilityExtra.start_at < end, AvailabilityExtra.end_at > start).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "This overlaps an extra free time you already added.")
    if (db.scalar(select(func.count(AvailabilityExtra.id)).where(AvailabilityExtra.tutor_profile_id == t.id, AvailabilityExtra.end_at > utcnow())) or 0) >= MAX_EXTRAS:
        raise HTTPException(status.HTTP_409_CONFLICT, tx("You can have up to {n} extra free times.", n=MAX_EXTRAS))
    x = AvailabilityExtra(tutor_profile_id=t.id, start_at=start, end_at=end)
    db.add(x)
    db.flush()
    audit.record(db, "tutor.extra_time_added", actor_user_id=ctx.user.id, target_type="tutor_profile", target_id=t.id, request=request)
    db.commit()
    announce_new_times(db, t)  # people who saved the tutor hear about it (at most once a day)
    return _extra_out(db, x)


@router.delete("/tutors/me/extra-times/{extra_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_extra_time(extra_id: str, ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> None:
    """Lessons already booked inside it stay; nobody new can book there."""
    t = _my_profile(db, ctx.user.id)
    x = db.get(AvailabilityExtra, extra_id)
    if x is None or x.tutor_profile_id != t.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
    db.delete(x)
    db.commit()


# =============================================================================================
# Favourite tutors
# =============================================================================================
@router.get("/tutors/favourites", response_model=list[TutorCard])
def my_favourites(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[TutorCard]:
    minor = _viewer_is_minor(db, ctx)
    out = []
    for f in db.scalars(select(FavouriteTutor).where(FavouriteTutor.user_id == ctx.user.id).order_by(FavouriteTutor.created_at.desc())):
        t = db.get(TutorProfile, f.tutor_profile_id)
        if t is None or t.status != "approved" or (minor and not t.minors_cleared):
            continue
        out.append(TutorCard(**(_card(db, t).model_dump() | {"favourite": True})))
    return out


@router.put("/tutors/{tutor_id}/favourite", status_code=status.HTTP_204_NO_CONTENT)
def save_favourite(tutor_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> None:
    t = _approved(db, tutor_id, ctx)
    if t.user_id == ctx.user.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "You can't save yourself.")
    if db.scalar(select(FavouriteTutor.id).where(FavouriteTutor.user_id == ctx.user.id, FavouriteTutor.tutor_profile_id == t.id)) is None:
        if db.scalar(select(FavouriteTutor.id).where(FavouriteTutor.user_id == ctx.user.id).offset(99).limit(1)):
            raise HTTPException(status.HTTP_409_CONFLICT, "You can save up to 100 tutors.")
        db.add(FavouriteTutor(user_id=ctx.user.id, tutor_profile_id=t.id))
        db.commit()


@router.delete("/tutors/{tutor_id}/favourite", status_code=status.HTTP_204_NO_CONTENT)
def remove_favourite(tutor_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> None:
    db.query(FavouriteTutor).filter(FavouriteTutor.user_id == ctx.user.id, FavouriteTutor.tutor_profile_id == tutor_id).delete()
    db.commit()


def announce_new_times(db: Session, t: TutorProfile) -> int:
    """Called when a tutor adds weekly free time: tell adults who saved them, at most once a day."""
    now = utcnow()
    if t.status != "approved" or (t.times_announced_at is not None and as_utc(t.times_announced_at) > now - timedelta(hours=24)):
        return 0
    tu = db.get(User, t.user_id)
    name = tu.profile.full_name if tu and tu.profile else ""
    t.times_announced_at = now
    db.commit()
    sent = 0
    for f in db.scalars(select(FavouriteTutor).where(FavouriteTutor.tutor_profile_id == t.id)):
        u = db.get(User, f.user_id)
        if u is None or family.is_minor(db, u.id):  # children are not sent these
            continue
        notify(db, u, "tutor.new_times", tutor=name)
        sent += 1
    return sent


# =============================================================================================
# Intro video
# =============================================================================================
def _video_kind(data: bytes) -> tuple[str, str] | None:
    """(content type, suffix) for MP4 or WebM, by the file's first bytes; None otherwise."""
    if len(data) > 12 and data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand in (b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"M4V ", b"dash", b"iso5", b"iso6"):
            return "video/mp4", ".mp4"
        return None  # QuickTime (.mov) and others: many phones and browsers can't play them
    if data[:4] == b"\x1a\x45\xdf\xa3" and b"webm" in data[:64]:
        return "video/webm", ".webm"
    return None


@router.post("/tutors/me/video", status_code=status.HTTP_201_CREATED)
async def upload_video(request: Request, file: UploadFile = File(...), ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> dict:
    t = _my_profile(db, ctx.user.id)
    if not limiter.hit(f"tutorvideo:{ctx.user.id}", 10, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many uploads. Please try again tomorrow.")
    data = await file.read(VIDEO_MB * 1024 * 1024 + 1)
    if len(data) > VIDEO_MB * 1024 * 1024:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("The file is larger than {n} MB.", n=VIDEO_MB))
    kind = _video_kind(data)
    if kind is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please upload an MP4 or WebM video. (On an iPhone, choose \"Most Compatible\" in Settings → Camera → Formats.)")
    try:
        checked = validate_upload(data, allow_images=False, allow_text=True, max_mb=VIDEO_MB, known_type=kind)
    except UploadRejected as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message_of(e)) from None
    key = get_storage().save(data, kind[1])
    stored = StoredFile(storage_key=key, original_name=safe_display_name(file.filename or "intro-video"), content_type=kind[0], size_bytes=len(data),
                        sha256=hashlib.sha256(data).hexdigest(), scan_status=checked.scan_status, uploaded_by=ctx.user.id)
    db.add(stored)
    db.flush()
    _drop_video(db, t)
    t.video_file_id, t.video_status, t.video_note = stored.id, "pending", ""
    audit.record(db, "tutor.video_uploaded", actor_user_id=ctx.user.id, target_type="tutor_profile", target_id=t.id, request=request)
    db.commit()
    return {"video_status": t.video_status}


def _drop_video(db: Session, t: TutorProfile) -> None:
    old = db.get(StoredFile, t.video_file_id) if t.video_file_id else None
    t.video_file_id, t.video_status, t.video_note = None, "none", ""
    if old is not None:
        db.flush()
        get_storage().delete(old.storage_key)
        db.delete(old)


@router.delete("/tutors/me/video", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> None:
    _drop_video(db, _my_profile(db, ctx.user.id))
    db.commit()


def _serve_video(request: Request, f: StoredFile) -> Response:
    """The video with HTTP Range support (iPhones and most players ask for parts of the file)."""
    data = get_storage().read(f.storage_key)
    size = len(data)
    headers = {"Accept-Ranges": "bytes", "Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff",
               "Content-Security-Policy": "default-src 'none'; sandbox"}
    rng = request.headers.get("range", "")
    if rng.startswith("bytes="):
        try:
            a, _, b = rng[6:].split(",")[0].strip().partition("-")
            start = int(a) if a else max(0, size - int(b))
            end = min(int(b), size - 1) if a and b else size - 1
        except ValueError:
            start, end = 0, size - 1
        if start >= size or start > end:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        return Response(data[start:end + 1], status_code=206, media_type=f.content_type,
                        headers=headers | {"Content-Range": f"bytes {start}-{end}/{size}"})
    return Response(data, media_type=f.content_type, headers=headers)


@router.get("/tutors/me/video")
def my_video(request: Request, ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> Response:
    t = _my_profile(db, ctx.user.id)
    f = db.get(StoredFile, t.video_file_id) if t.video_file_id else None
    if f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No video.")
    return _serve_video(request, f)


@router.get("/tutors/{tutor_id}/video")
def tutor_video(tutor_id: str, request: Request, ctx: AuthContext | None = Depends(optional_auth), db: Session = Depends(get_db)) -> Response:
    t = _approved(db, tutor_id, ctx)
    f = db.get(StoredFile, t.video_file_id) if t.video_file_id and t.video_status == "approved" else None
    if f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No video.")
    return _serve_video(request, f)


@router.get("/admin/tutors/{tutor_id}/video")
def admin_video(tutor_id: str, request: Request, ctx: AuthContext = Depends(require_permission("tutors:verify")), db: Session = Depends(get_db)) -> Response:
    t = db.get(TutorProfile, tutor_id)
    f = db.get(StoredFile, t.video_file_id) if t and t.video_file_id else None
    if f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No video.")
    return _serve_video(request, f)


class VideoDecisionIn(StrictModel):
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=500)


@router.post("/admin/tutors/{tutor_id}/video")
def decide_video(tutor_id: str, body: VideoDecisionIn, request: Request, ctx: AuthContext = Depends(require_permission("tutors:verify")),
                 db: Session = Depends(get_db)) -> dict:
    t = db.get(TutorProfile, tutor_id)
    if t is None or t.video_file_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No video.")
    if body.decision == "reject" and not body.note.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Tell the tutor what to change.")
    t.video_status, t.video_note = ("approved", "") if body.decision == "approve" else ("rejected", body.note.strip())
    audit.record(db, f"tutor.video_{body.decision}d", actor_user_id=ctx.user.id, target_type="tutor_profile", target_id=t.id, request=request)
    db.commit()
    tu = db.get(User, t.user_id)
    if body.decision == "approve":
        notify(db, tu, "tutor.video_approved")
    else:
        notify(db, tu, "tutor.video_rejected", note=t.video_note)
    return {"video_status": t.video_status, "video_note": t.video_note}


# =============================================================================================
# Lesson packages
# =============================================================================================
class DiscountIn(StrictModel):
    discount: int


@router.put("/tutors/me/packages")
def set_package_discount(body: DiscountIn, ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> dict:
    if body.discount not in DISCOUNTS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a discount of 0 to 30 percent, in steps of 5.")
    t = _my_profile(db, ctx.user.id)
    t.package_discount = body.discount
    db.commit()
    return {"package_discount": t.package_discount}


def package_price(t: TutorProfile, size: int, duration: int, discount: int | None = None) -> int:
    d = t.package_discount if discount is None else discount
    return (price_for(t, duration) * size * (100 - d) + 50) // 100


class PackageIn(StrictModel):
    tutor_id: str
    size: int
    duration_minutes: int
    subject: str = Field(min_length=1, max_length=60)
    child_id: str | None = None   # a parent buying for their child


class PackageOut(BaseModel):
    id: str
    tutor_id: str
    tutor_name: str
    student_name: str
    for_child: bool
    size: int
    duration_minutes: int
    subject: str
    discount_percent: int
    price_amount: int
    currency: str
    status: str
    used: int
    left: int
    refunded_lessons: int
    can_pay: bool
    can_refund: bool
    mine: bool          # the viewer is the student (can book from it)
    created_at: datetime


def _package_out(db: Session, pk: LessonPackage, viewer: User) -> PackageOut:
    t = db.get(TutorProfile, pk.tutor_profile_id)
    tu = db.get(User, t.user_id) if t else None
    st = db.get(User, pk.student_user_id)
    payer = pk.payer_user_id == viewer.id
    left = package_left(db, pk)
    return PackageOut(id=pk.id, tutor_id=pk.tutor_profile_id, tutor_name=tu.profile.full_name if tu and tu.profile else "",
                      student_name=st.profile.full_name if st and st.profile else "", for_child=pk.student_user_id != pk.payer_user_id,
                      size=pk.size, duration_minutes=pk.duration_minutes, subject=pk.subject, discount_percent=pk.discount_percent,
                      price_amount=pk.price_amount, currency=pk.currency, status=pk.status, used=package_used(db, pk), left=left,
                      refunded_lessons=pk.refunded_lessons, can_pay=payer and pk.status == "awaiting_payment",
                      can_refund=payer and pk.status == "active" and left > 0, mine=pk.student_user_id == viewer.id,
                      created_at=as_utc(pk.created_at))


@router.post("/packages", response_model=PackageOut, status_code=status.HTTP_201_CREATED)
def buy_package(body: PackageIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> PackageOut:
    if ctx.user.email is None or ctx.user.email_verified_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email first.")
    if body.child_id:
        family.active_link(db, ctx.user.id, body.child_id)
        student_id = body.child_id
    else:
        if "bookings:create" not in ctx.permissions:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This account can't book lessons.")
        if family.is_minor(db, ctx.user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your parent or guardian can buy a package for you.")
        student_id = ctx.user.id
    t = db.get(TutorProfile, body.tutor_id)
    if t is None or t.status != "approved" or (body.child_id and not t.minors_cleared):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tutor not found.")
    if t.user_id in (ctx.user.id, student_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "You can't book yourself.")
    if t.package_discount <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "This tutor doesn't offer packages.")
    if body.size not in PACKAGE_SIZES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Packages have 5 or 10 lessons.")
    if body.duration_minutes not in DURATIONS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Lessons are 30, 60, 90 or 120 minutes.")
    if body.subject not in t.subjects:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose one of the tutor's subjects.")
    waiting = db.scalar(select(LessonPackage.id).where(LessonPackage.payer_user_id == ctx.user.id, LessonPackage.status == "awaiting_payment").offset(2).limit(1))
    if waiting:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have packages waiting for payment. Pay for one or cancel it first.")
    pk = LessonPackage(student_user_id=student_id, payer_user_id=ctx.user.id, tutor_profile_id=t.id, size=body.size, duration_minutes=body.duration_minutes,
                       subject=body.subject, discount_percent=t.package_discount, price_amount=package_price(t, body.size, body.duration_minutes),
                       currency=t.currency)
    db.add(pk)
    db.flush()
    audit.record(db, "package.created", actor_user_id=ctx.user.id, target_type="lesson_package", target_id=pk.id, request=request,
                 details={"size": body.size, "price": pk.price_amount})
    db.commit()
    return _package_out(db, pk, ctx.user)


@router.get("/packages", response_model=list[PackageOut])
def my_packages(tutor_id: str | None = Query(default=None, max_length=36), ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[PackageOut]:
    """Packages I use (as the student) or bought (for myself or a child). Never-paid cancelled ones are left out."""
    q = select(LessonPackage).where((LessonPackage.student_user_id == ctx.user.id) | (LessonPackage.payer_user_id == ctx.user.id),
                                    LessonPackage.status != "cancelled").order_by(LessonPackage.created_at.desc()).limit(50)
    if tutor_id:
        q = q.where(LessonPackage.tutor_profile_id == tutor_id)
    return [_package_out(db, pk, ctx.user) for pk in db.scalars(q)]


def _payer_package(db: Session, package_id: str, user: User) -> LessonPackage:
    pk = db.get(LessonPackage, package_id)
    if pk is None or pk.payer_user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Package not found.")
    return pk


@router.delete("/packages/{package_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_unpaid_package(package_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> None:
    pk = _payer_package(db, package_id, ctx.user)
    if pk.status != "awaiting_payment":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only a package that is not paid yet can be cancelled. Ask for a refund of unused lessons instead.")
    pk.status = "cancelled"
    db.commit()


@router.post("/packages/{package_id}/refund", response_model=PackageOut)
def refund_unused(package_id: str, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> PackageOut:
    """Give back the lessons not booked yet. Lessons already booked stay; finance sends the money back."""
    pk = _payer_package(db, package_id, ctx.user)
    left = package_left(db, pk)
    pay = package_payment(db, pk)
    if pk.status != "active" or left == 0 or pay is None or pay.status != "paid":
        raise HTTPException(status.HTTP_409_CONFLICT, "There are no unused lessons to refund.")
    per_lesson = pay.amount_cents // pk.size
    pk.refunded_lessons, pk.status = left, "refund_pending"
    pay.status, pay.refund_cents = "refund_pending", per_lesson * left
    # A gift card's part of the unused lessons goes back onto the card at once.
    pay.gift_returned_cents = (pay.gift_cents // pk.size) * left
    if pay.refund_cents == 0:
        pay.status, pay.refunded_at, pk.status = "refunded", utcnow(), "refunded"
    pay.refund_reason = tx("{n} unused lessons of a package.", n=left)
    audit.record(db, "package.refund_requested", actor_user_id=ctx.user.id, target_type="lesson_package", target_id=pk.id, request=request,
                 details={"lessons": left, "refund_cents": pay.refund_cents})
    db.commit()
    return _package_out(db, pk, ctx.user)


# --- paying --------------------------------------------------------------------------------------
@router.post("/payments/packages/{package_id}/checkout", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def package_checkout(package_id: str, request: Request, body: CheckoutIn | None = Body(default=None), ctx: AuthContext = Depends(current_auth),
                     db: Session = Depends(get_db), provider: PaymentProvider | None = Depends(provider_dep)) -> PaymentOut:
    pk = _payer_package(db, package_id, ctx.user)
    if pk.status != "awaiting_payment":
        raise HTTPException(status.HTTP_409_CONFLICT, "This package doesn't need a payment now.")
    if not ctx.user.email:
        raise HTTPException(status.HTTP_409_CONFLICT, "An email address is needed to pay.")
    if not limiter.hit(f"checkout:{ctx.user.id}", 10, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many payment attempts. Please wait a little.")
    money = priced(db, ctx.user, body.code if body else None, "package", pk.price_amount * 100, gift_code=body.gift_code if body else None)
    amount = money["amount_cents"]
    if amount == 0 and money["gift_cents"] > 0:
        from app.api.payments import paid_by_gift

        p = Payment(purpose="package", package_id=pk.id, payer_user_id=ctx.user.id, provider="gift", tx_ref=f"gift-{secrets.token_hex(12)}",
                    currency=pk.currency, **money)
        db.add(p)
        db.flush()
        paid_by_gift(db, p)
        audit.record(db, "payment.paid_by_gift", actor_user_id=ctx.user.id, target_type="payment", target_id=p.id, request=request,
                     details={"gift_cents": p.gift_cents, "package_id": pk.id})
        db.commit()
        return _out(p)
    prov = _require(provider)
    names = (ctx.user.profile.full_name or "Lisan User").split()
    p = Payment(purpose="package", package_id=pk.id, payer_user_id=ctx.user.id, provider=prov.name, tx_ref=f"lisan-{secrets.token_hex(12)}",
                currency=pk.currency, **money)
    db.add(p)
    db.flush()
    s = get_settings()
    try:
        co = prov.initialize(tx_ref=p.tx_ref, amount_cents=amount, currency=pk.currency, payer=Payer(ctx.user.email, names[0], " ".join(names[1:])),
                             callback_url=f"{s.api_base_url.rstrip('/')}/api/v1/payments/chapa/callback",
                             return_url=f"{s.web_base_url.rstrip('/')}/bookings?payment={p.id}", title="Lisan Lessons",
                             description=f"{pk.size} {pk.subject} lessons")
    except PaymentUnavailable as e:
        p.status, p.failure_reason = "failed", str(e)[:500]
        db.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The payment service is not available right now. Please try again.") from None
    p.checkout_url = co.checkout_url
    audit.record(db, "payment.initiated", actor_user_id=ctx.user.id, target_type="payment", target_id=p.id, request=request,
                 details={"amount_cents": amount, "package_id": pk.id})
    db.commit()
    return _out(p)


# =============================================================================================
# Promotions for new students
# =============================================================================================
class PromoIn(StrictModel):
    kind: Literal["none", "first_discount", "trial"]
    percent: int = 0
    trial_price: int = Field(default=0, ge=0, le=100000)


@router.put("/tutors/me/promotion")
def set_promotion(body: PromoIn, request: Request, ctx: AuthContext = Depends(_applicant), db: Session = Depends(get_db)) -> dict:
    """A first-lesson discount or a 30-minute trial lesson for new students. The tutor pays for it."""
    t = _my_profile(db, ctx.user.id)
    if body.kind == "first_discount" and (body.percent not in range(10, 55, 5)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a first-lesson discount of 10 to 50 percent, in steps of 5.")
    if body.kind == "trial" and body.trial_price >= price_for(t, 30) > 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "A trial lesson must cost less than your normal 30-minute price.")
    t.promo_kind = body.kind
    t.promo_percent = body.percent if body.kind == "first_discount" else 0
    t.trial_price = body.trial_price if body.kind == "trial" else 0
    audit.record(db, "tutor.promotion_set", actor_user_id=ctx.user.id, target_type="tutor_profile", target_id=t.id, request=request,
                 details={"kind": t.promo_kind, "percent": t.promo_percent, "trial_price": t.trial_price})
    db.commit()
    return {"promo_kind": t.promo_kind, "promo_percent": t.promo_percent, "trial_price": t.trial_price}


# =============================================================================================
# Private lesson notes (the student's or a parent's own; the tutor never sees them)
# =============================================================================================
class NoteIn(StrictModel):
    text: str = Field(max_length=4000)


@router.get("/bookings/{booking_id}/my-note")
def get_my_note(booking_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    b = _note_booking(db, booking_id, ctx.user.id)
    n = db.scalar(select(LessonNote).where(LessonNote.booking_id == b.id, LessonNote.user_id == ctx.user.id))
    return {"text": n.text if n else "", "updated_at": as_utc(n.updated_at) if n else None}


@router.put("/bookings/{booking_id}/my-note")
def save_my_note(booking_id: str, body: NoteIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    b = _note_booking(db, booking_id, ctx.user.id)
    if not limiter.hit(f"lessonnote:{ctx.user.id}", 120, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many changes. Please try again later.")
    n = db.scalar(select(LessonNote).where(LessonNote.booking_id == b.id, LessonNote.user_id == ctx.user.id))
    text = body.text.strip()
    if not text:
        if n is not None:
            db.delete(n)
            db.commit()
        return {"text": "", "updated_at": None}
    if n is None:
        n = LessonNote(booking_id=b.id, user_id=ctx.user.id, text=text)
        db.add(n)
    else:
        n.text = text
    db.commit()
    return {"text": n.text, "updated_at": as_utc(n.updated_at)}


def _note_booking(db: Session, booking_id: str, user_id: str) -> Booking:
    b = db.get(Booking, booking_id)
    role = _call_role(db, b, user_id) if b else None
    if b is None or role not in ("student", "guardian"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    return b
