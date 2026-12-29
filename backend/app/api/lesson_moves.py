"""Moving a lesson to another time, and the rule for a tutor who doesn't come.

Moving (rescheduling):
- Either side asks: the student (or a child's parent or guardian) or the tutor. The other side accepts or declines.
- Only a confirmed one-to-one lesson, and only while it can still be cancelled for a full refund
  (at least `full_refund_hours` before it starts). So moving can't be used to get round the cancellation rule.
- The new time must be free for both. A student can only choose the tutor's open times; a tutor can choose any time
  that is free for both (not on their time off).
- A lesson can be moved at most twice. One open request at a time. A request that wasn't answered before the free
  cancellation time ends expires. The payment stays with the lesson.

A tutor who doesn't come:
- For a lesson with built-in video (no outside meeting link), if the tutor never joined the room, the student or their
  parent can say so from 15 minutes after the start until 24 hours after the end. The lesson is cancelled as the
  tutor's, and the money goes back in full (a package lesson goes back into the package). The tutor is told.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.marketplace import BookingOut, _booking_out, _call_role, _first_name
from app.api.schemas import StrictModel
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.i18n import tx
from app.marketplace.service import clashes, days_off, extras_of, in_extra, inside_availability, notice_window, on_time_off, slots_of, zone
from app.models.base import as_utc, utcnow
from app.models.family import ParentChildLink
from app.models.marketplace import Booking, LessonJoin, RescheduleRequest, TutorProfile
from app.models.user import User
from app.payments.service import start_refund
from app.rbac.deps import AuthContext, current_auth
from app.services import audit, calls, family
from app.services.notices import iso, notify

router = APIRouter(tags=["lesson moves"])

MAX_MOVES = 2
NO_SHOW_AFTER_MIN = 15
NO_SHOW_UNTIL_H = 24


class MoveIn(StrictModel):
    start_at: datetime
    note: str = Field(default="", max_length=300)


class NoShowIn(StrictModel):
    note: str = Field(default="", max_length=300)


def free_cancel_until(b: Booking) -> datetime:
    return as_utc(b.start_at) - timedelta(hours=get_settings().full_refund_hours)


def _side(role: str | None) -> str | None:
    return {"student": "student", "guardian": "student", "tutor": "tutor"}.get(role or "")


def pending(db: Session, b: Booking) -> RescheduleRequest | None:
    r = db.scalar(select(RescheduleRequest).where(RescheduleRequest.booking_id == b.id, RescheduleRequest.status == "pending"))
    if r is not None and (utcnow() >= free_cancel_until(b) or b.status != "accepted"):
        r.status, r.decided_at = "expired", utcnow()
        db.flush()
        return None
    return r


def can_move(b: Booking) -> bool:
    return b.status == "accepted" and not b.group_id and b.reschedule_count < MAX_MOVES and utcnow() < free_cancel_until(b)


def _tutor_joined(db: Session, b: Booking) -> bool:
    return db.scalar(select(LessonJoin.id).where(LessonJoin.booking_id == b.id, LessonJoin.role == "tutor").limit(1)) is not None


def can_report_no_show(db: Session, b: Booking) -> bool:
    if b.status != "accepted" or b.group_id or b.meeting_url or b.payment_status not in ("paid", "not_required") or not calls.available():
        return False
    now = utcnow()
    if not as_utc(b.start_at) + timedelta(minutes=NO_SHOW_AFTER_MIN) <= now <= as_utc(b.end_at) + timedelta(hours=NO_SHOW_UNTIL_H):
        return False
    return not _tutor_joined(db, b)


def move_info(db: Session, b: Booking, role: str) -> dict | None:
    r = pending(db, b)
    if r is None:
        return None
    return {"id": r.id, "start_at": as_utc(r.start_at).isoformat(), "end_at": as_utc(r.end_at).isoformat(), "note": r.note,
            "by_me": r.proposed_by == _side(role), "proposed_by": r.proposed_by}


def _check_free(db: Session, b: Booking, start: datetime, end: datetime, by: str) -> None:
    t = db.get(TutorProfile, b.tutor_profile_id)
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    earliest, latest = notice_window()
    if not earliest <= start <= latest:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a time at least a few hours from now and within the next two months.")
    if start.minute % 15 or start.second or start.microsecond:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Lessons start on the quarter hour.")
    if start == as_utc(b.start_at):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a different time.")
    tz = zone(t.time_zone)
    if on_time_off(days_off(db, t.id), tz, start, end):
        raise HTTPException(status.HTTP_409_CONFLICT, "The tutor is not available at that time.")
    if by == "student" and not (inside_availability(slots_of(db, t), tz, start, end) or in_extra(extras_of(db, t.id), start, end)):
        raise HTTPException(status.HTTP_409_CONFLICT, "The tutor is not available at that time.")
    if clashes(db, tutor_id=t.id, start=start, end=end, ignore=b.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "That time is already taken." if by == "student" else "You already have a lesson at that time.")
    if clashes(db, student_id=b.student_user_id, start=start, end=end, ignore=b.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "The student already has a lesson at that time." if by == "tutor" else "You already have a lesson at that time.")


def _parent(db: Session, b: Booking) -> User | None:
    pid = b.guardian_user_id or db.scalar(select(ParentChildLink.parent_user_id).where(
        ParentChildLink.child_user_id == b.student_user_id, ParentChildLink.status == "active").limit(1))
    return db.get(User, pid) if pid else None


def _tell_student_side(db: Session, b: Booking, key: str, **params: str) -> None:
    st = db.get(User, b.student_user_id)
    if family.is_minor(db, b.student_user_id):
        p = _parent(db, b)
        if p:
            notify(db, p, key.replace("lesson.", "lesson.child_"), name=_first_name(st) if st else "", **params)
    else:
        notify(db, st, key, **params)


def _tell_tutor(db: Session, b: Booking, key: str, **params: str) -> None:
    t = db.get(TutorProfile, b.tutor_profile_id)
    notify(db, db.get(User, t.user_id) if t else None, key, **params)


def _load(db: Session, booking_id: str, user_id: str) -> tuple[Booking, str]:
    b = db.get(Booking, booking_id)
    side = _side(_call_role(db, b, user_id)) if b else None
    if b is None or side is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    return b, side


def _role(db: Session, b: Booking, user_id: str) -> str:
    return _call_role(db, b, user_id) or "student"


@router.post("/bookings/{booking_id}/move", response_model=BookingOut)
def ask_to_move(booking_id: str, body: MoveIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> BookingOut:
    b, side = _load(db, booking_id, ctx.user.id)
    if b.group_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "Group lessons can't be moved. The tutor sets their time.")
    if b.status != "accepted":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only confirmed lessons can be moved.")
    if b.reschedule_count >= MAX_MOVES:
        raise HTTPException(status.HTTP_409_CONFLICT, tx("A lesson can be moved {n} times.", n=MAX_MOVES))
    if utcnow() >= free_cancel_until(b):
        raise HTTPException(status.HTTP_409_CONFLICT, tx("Lessons can be moved up to {hours} hours before they start.", hours=get_settings().full_refund_hours))
    if pending(db, b) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "There is already a request to move this lesson. Wait for an answer or withdraw it.")
    if not limiter.hit(f"move:{ctx.user.id}", 10, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please try again later.")
    start = (body.start_at if body.start_at.tzinfo else body.start_at.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
    end = start + timedelta(minutes=b.duration_minutes)
    _check_free(db, b, start, end, side)
    r = RescheduleRequest(booking_id=b.id, proposed_by=side, by_user_id=ctx.user.id, start_at=start, end_at=end, note=body.note.strip())
    db.add(r)
    db.flush()
    audit.record(db, "booking.move_requested", actor_user_id=ctx.user.id, target_type="booking", target_id=b.id, request=request,
                 details={"by": side, "start_at": start.isoformat()})
    db.commit()
    if side == "tutor":
        _tell_student_side(db, b, "lesson.move_request", who=ctx.user.profile.full_name, subject=b.subject, when=iso(start))
    else:
        st = db.get(User, b.student_user_id)
        _tell_tutor(db, b, "lesson.move_request", who=_first_name(st) if st else "", subject=b.subject, when=iso(start))
    return _booking_out(db, b, _role(db, b, ctx.user.id))  # type: ignore[arg-type]


def _request(db: Session, b: Booking, request_id: str) -> RescheduleRequest:
    r = db.get(RescheduleRequest, request_id)
    if r is None or r.booking_id != b.id or pending(db, b) is None or r.status != "pending":
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "This request is no longer open.")
    return r


@router.post("/bookings/{booking_id}/move/{request_id}/{decision}", response_model=BookingOut)
def answer_move(booking_id: str, request_id: str, decision: str, request: Request, ctx: AuthContext = Depends(current_auth),
                db: Session = Depends(get_db)) -> BookingOut:
    if decision not in ("accept", "decline", "withdraw"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
    b, side = _load(db, booking_id, ctx.user.id)
    # Lock the tutor while checking and moving, as when booking.
    db.execute(select(TutorProfile.id).where(TutorProfile.id == b.tutor_profile_id).with_for_update())
    r = _request(db, b, request_id)
    mine = r.proposed_by == side
    if (decision == "withdraw") != mine:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can withdraw your own request, or answer the other side's.")
    if decision == "accept":
        _check_free(db, b, as_utc(r.start_at), as_utc(r.end_at), r.proposed_by)
        b.start_at, b.end_at = r.start_at, r.end_at
        b.reminded_at, b.call_room_closed_at = None, None
        b.reschedule_count += 1
        r.status = "accepted"
    else:
        r.status = "declined" if decision == "decline" else "withdrawn"
    r.decided_at = utcnow()
    audit.record(db, f"booking.move_{r.status}", actor_user_id=ctx.user.id, target_type="booking", target_id=b.id, request=request)
    db.commit()
    if decision == "accept":
        params = {"subject": b.subject, "when": iso(b.start_at)}
        _tell_student_side(db, b, "lesson.moved", **params)
        _tell_tutor(db, b, "lesson.moved", **params)
    elif decision == "decline":
        params = {"subject": b.subject, "when": iso(r.start_at)}
        if r.proposed_by == "tutor":
            _tell_tutor(db, b, "lesson.move_declined", **params)
        else:
            _tell_student_side(db, b, "lesson.move_declined", **params)
    return _booking_out(db, b, _role(db, b, ctx.user.id))  # type: ignore[arg-type]


@router.post("/bookings/{booking_id}/no-show", response_model=BookingOut)
def tutor_did_not_come(booking_id: str, body: NoShowIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> BookingOut:
    b, side = _load(db, booking_id, ctx.user.id)
    if side != "student" or not can_report_no_show(db, b):
        raise HTTPException(status.HTTP_409_CONFLICT, tx("You can say the tutor didn't come from {n} minutes after the start, if they never joined the video room.",
                                                         n=NO_SHOW_AFTER_MIN))
    b.status, b.cancelled_by, b.no_show_at = "cancelled", "tutor", utcnow()
    b.status_reason = (tx("The tutor didn't come to the lesson.") + (" " + body.note.strip() if body.note.strip() else "")).strip()
    refunded = start_refund(db, b, "The tutor didn't come to the lesson.")
    if b.payment_status == "awaiting_payment":
        b.payment_status = "not_required"
    for r in db.scalars(select(RescheduleRequest).where(RescheduleRequest.booking_id == b.id, RescheduleRequest.status == "pending")):
        r.status, r.decided_at = "expired", utcnow()
    audit.record(db, "booking.tutor_no_show", actor_user_id=ctx.user.id, target_type="booking", target_id=b.id, request=request,
                 details={"refund": refunded, "package": bool(b.package_id)})
    db.commit()
    st = db.get(User, b.student_user_id)
    _tell_tutor(db, b, "lesson.no_show", student=_first_name(st) if st else "", subject=b.subject, when=iso(b.start_at))
    return _booking_out(db, b, _role(db, b, ctx.user.id))  # type: ignore[arg-type]
