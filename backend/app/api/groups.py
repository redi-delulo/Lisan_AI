"""Group lessons: one tutor and 2 to 6 students at the same time, for a lower price per student.

- The tutor picks the time, subject, number of seats and the price per seat (no more than a one-to-one lesson).
- A student joins a seat; the seat is a booking of its own (Booking.group_id): paid, cancelled, rated and reported like any
  lesson. No tutor answer is needed: offering the group is the tutor's yes.
- Children's groups are only for students under 18 and only from tutors cleared to teach children; a child's seat needs the
  parent's approval when the family's controls ask for it. Adults' groups are only for adults. The two never mix.
- Everyone in a group meets in one video room. Students see each other by first name only.
- The tutor can cancel the group: everyone who paid gets a full refund.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.marketplace import CONTACT, DURATIONS, REPORT_DAYS, ReasonIn, _first_name, _guardian_for, _report_out
from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.i18n import tx
from app.marketplace.service import clashes, days_off, expire_stale, notice_window, on_time_off, price_for, zone
from app.models.base import as_utc, utcnow
from app.models.family import ParentChildLink
from app.models.marketplace import OPEN_BOOKING_STATUSES, Booking, GroupLesson, GroupWaitlist, LessonReport, TutorProfile
from app.models.user import User
from app.payments.service import start_refund
from app.rbac.deps import AuthContext, current_auth, optional_auth, require_permission
from app.services import audit, family
from app.services.notices import iso, notify

router = APIRouter(tags=["groups"])

MIN_SEATS, MAX_SEATS = 2, 6
MAX_OPEN_GROUPS = 20
HOLDS_SEAT = OPEN_BOOKING_STATUSES  # waiting for a parent, or joined (paid or not yet)


def taken(db: Session, group_ids: list[str]) -> dict[str, int]:
    if not group_ids:
        return {}
    rows = db.execute(select(Booking.group_id, func.count(Booking.id)).where(Booking.group_id.in_(group_ids), Booking.status.in_(HOLDS_SEAT))
                      .group_by(Booking.group_id)).all()
    return {g: int(n) for g, n in rows}


def _tutor(db: Session, user_id: str) -> TutorProfile:
    t = db.scalar(select(TutorProfile).where(TutorProfile.user_id == user_id))
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tutor profile not found.")
    return t


def _settle(db: Session, g: GroupLesson) -> None:
    """Seats nobody paid for before the start can't happen; done groups stay done."""
    for b in db.scalars(select(Booking).where(Booking.group_id == g.id, Booking.status.in_(HOLDS_SEAT))):
        expire_stale(db, b)


# --- What students see ---------------------------------------------------------------------------
class GroupCard(BaseModel):
    id: str
    tutor_id: str
    tutor_name: str
    title: str
    description: str
    subject: str
    start_at: datetime
    end_at: datetime
    duration_minutes: int
    seats: int
    seats_left: int
    price_amount: int
    currency: str
    full_price: int        # the tutor's one-to-one price for the same length, to show the saving
    audience: str          # adults | children
    status: str
    my_booking_id: str | None  # the viewer's seat, if they have one
    waiting: int = 0           # people on the waiting list
    my_waitlist_place: int | None = None  # the viewer's place on the waiting list (1 = next)


def _cards(db: Session, groups: list[GroupLesson], viewer_id: str | None) -> list[GroupCard]:
    n = taken(db, [g.id for g in groups])
    mine: dict[str, str] = {}
    if viewer_id and groups:
        for gid, bid in db.execute(select(Booking.group_id, Booking.id).where(Booking.group_id.in_([g.id for g in groups]), Booking.student_user_id == viewer_id,
                                                                               Booking.status.in_((*HOLDS_SEAT, "completed")))):
            mine[gid] = bid
    tutors = {t.id: t for t in db.scalars(select(TutorProfile).where(TutorProfile.id.in_({g.tutor_profile_id for g in groups})))} if groups else {}
    names = {u.id: (u.profile.full_name if u.profile else "") for u in db.scalars(select(User).where(User.id.in_({t.user_id for t in tutors.values()})))} if tutors else {}
    queues: dict[str, list[str]] = {}
    if groups:
        for gid, uid in db.execute(select(GroupWaitlist.group_id, GroupWaitlist.user_id).where(GroupWaitlist.group_id.in_([g.id for g in groups]),
                                                                                             GroupWaitlist.status == "waiting").order_by(GroupWaitlist.created_at)):
            queues.setdefault(gid, []).append(uid)
    out = []
    for g in groups:
        t = tutors.get(g.tutor_profile_id)
        q = queues.get(g.id, [])
        out.append(GroupCard(id=g.id, tutor_id=g.tutor_profile_id, tutor_name=names.get(t.user_id, "") if t else "", title=g.title, description=g.description,
                             subject=g.subject, start_at=as_utc(g.start_at), end_at=as_utc(g.end_at), duration_minutes=g.duration_minutes, seats=g.seats,
                             seats_left=max(0, g.seats - n.get(g.id, 0)), price_amount=g.price_amount, currency=g.currency,
                             full_price=price_for(t, g.duration_minutes) if t else g.price_amount, audience=g.audience, status=g.status,
                             my_booking_id=mine.get(g.id), waiting=len(q),
                             my_waitlist_place=q.index(viewer_id) + 1 if viewer_id and viewer_id in q else None))
    return out


def _viewer_minor(db: Session, ctx: AuthContext | None) -> bool:
    return ctx is not None and family.is_minor(db, ctx.user.id)


def _upcoming(db: Session, ctx: AuthContext | None, *where) -> list[GroupCard]:  # noqa: ANN002
    earliest, _ = notice_window()
    stmt = (select(GroupLesson).join(TutorProfile, TutorProfile.id == GroupLesson.tutor_profile_id)
            .where(GroupLesson.status == "open", GroupLesson.start_at >= earliest, TutorProfile.status == "approved", *where)
            .order_by(GroupLesson.start_at).limit(100))
    if _viewer_minor(db, ctx):
        stmt = stmt.where(GroupLesson.audience == "children")  # children never see adults' groups
    return _cards(db, list(db.scalars(stmt)), ctx.user.id if ctx else None)


@router.get("/groups", response_model=list[GroupCard])
def list_groups(subject: str | None = Query(default=None, max_length=60), audience: Literal["adults", "children"] | None = None,
                ctx: AuthContext | None = Depends(optional_auth), db: Session = Depends(get_db)) -> list[GroupCard]:
    where = []
    if subject:
        where.append(GroupLesson.subject == subject)
    if audience:
        where.append(GroupLesson.audience == audience)
    return _upcoming(db, ctx, *where)


# --- The tutor's own groups ----------------------------------------------------------------------
class GroupIn(StrictModel):
    start_at: datetime
    duration_minutes: int
    subject: str = Field(min_length=1, max_length=60)
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(default="", max_length=1000)
    seats: int = Field(ge=MIN_SEATS, le=MAX_SEATS)
    price_amount: int = Field(ge=0)
    audience: Literal["adults", "children"]


class Seat(BaseModel):
    booking_id: str
    name: str            # first name only
    is_minor: bool
    status: str
    payment_status: str


class MyGroupOut(GroupCard):
    status_reason: str
    students: list[Seat]
    room_booking_id: str | None   # open the video room through this seat (any confirmed seat)
    can_cancel: bool
    can_complete: bool
    can_report: bool
    report: dict | None


def _mine(db: Session, g: GroupLesson) -> MyGroupOut:
    card = _cards(db, [g], None)[0]
    seats = list(db.scalars(select(Booking).where(Booking.group_id == g.id).order_by(Booking.created_at)))
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_({b.student_user_id for b in seats})))} if seats else {}
    shown = [b for b in seats if b.status in (*HOLDS_SEAT, "completed")]
    confirmed = [b for b in shown if b.status in ("accepted", "completed") and b.payment_status in ("paid", "not_required")]
    now = utcnow()
    end = as_utc(g.end_at)
    rep = db.scalar(select(LessonReport).where(LessonReport.booking_id.in_([b.id for b in confirmed])).order_by(LessonReport.updated_at.desc())) if confirmed else None
    return MyGroupOut(**card.model_dump(), status_reason=g.status_reason,
                      students=[Seat(booking_id=b.id, name=_first_name(users[b.student_user_id]) if b.student_user_id in users else "",
                                     is_minor=family.is_minor(db, b.student_user_id), status=b.status, payment_status=b.payment_status) for b in shown],
                      room_booking_id=confirmed[0].id if confirmed and g.status != "cancelled" else None,
                      can_cancel=g.status == "open" and as_utc(g.start_at) > now,
                      can_complete=g.status == "open" and end <= now and bool(confirmed),
                      can_report=g.status in ("open", "completed") and bool(confirmed) and end <= now < end + timedelta(days=REPORT_DAYS),
                      report=_report_out(rep))


@router.get("/tutors/me/groups", response_model=list[MyGroupOut])
def my_groups(ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> list[MyGroupOut]:
    t = _tutor(db, ctx.user.id)
    since = utcnow() - timedelta(days=30)
    groups = list(db.scalars(select(GroupLesson).where(GroupLesson.tutor_profile_id == t.id, GroupLesson.end_at >= since).order_by(GroupLesson.start_at.desc()).limit(60)))
    for g in groups:
        _settle(db, g)
    db.commit()
    return [_mine(db, g) for g in groups]


@router.post("/tutors/me/groups", response_model=MyGroupOut, status_code=status.HTTP_201_CREATED)
def create_group(body: GroupIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> MyGroupOut:
    t = _tutor(db, ctx.user.id)
    if t.status != "approved":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your tutor profile is not live right now.")
    if body.duration_minutes not in DURATIONS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Lessons are 30, 60, 90 or 120 minutes.")
    if body.subject not in t.subjects:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose one of your subjects.")
    if body.audience == "children" and not t.minors_cleared:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only tutors cleared to teach children can offer children's groups.")
    full = price_for(t, body.duration_minutes)
    if body.price_amount > full:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("The price per student can't be more than your one-to-one price ({n} {currency}).",
                                                                      n=full, currency=t.currency))
    start = (body.start_at if body.start_at.tzinfo else body.start_at.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
    end = start + timedelta(minutes=body.duration_minutes)
    earliest, latest = notice_window()
    if not earliest <= start <= latest:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a time at least a few hours from now and within the next two months.")
    if start.minute % 15 or start.second or start.microsecond:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Lessons start on the quarter hour.")
    if on_time_off(days_off(db, t.id), zone(t.time_zone), start, end):
        raise HTTPException(status.HTTP_409_CONFLICT, "That day is in your time off.")
    db.execute(select(TutorProfile.id).where(TutorProfile.id == t.id).with_for_update())
    if clashes(db, tutor_id=t.id, start=start, end=end):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have a lesson or group at that time.")
    if db.scalar(select(func.count(GroupLesson.id)).where(GroupLesson.tutor_profile_id == t.id, GroupLesson.status == "open", GroupLesson.start_at > utcnow())) >= MAX_OPEN_GROUPS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, tx("You can have up to {n} upcoming group lessons.", n=MAX_OPEN_GROUPS))
    if not limiter.hit(f"group:{ctx.user.id}", 20, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please try again later.")
    g = GroupLesson(tutor_profile_id=t.id, start_at=start, end_at=end, duration_minutes=body.duration_minutes, subject=body.subject,
                    title=body.title.strip(), description=body.description.strip(), seats=body.seats, price_amount=body.price_amount,
                    currency=t.currency, audience=body.audience)
    db.add(g)
    db.flush()
    audit.record(db, "group.created", actor_user_id=ctx.user.id, target_type="group_lesson", target_id=g.id, request=request,
                 details={"seats": g.seats, "price": g.price_amount, "audience": g.audience})
    db.commit()
    return _mine(db, g)


@router.get("/tutors/{tutor_id}/groups", response_model=list[GroupCard])
def tutor_groups(tutor_id: str, ctx: AuthContext | None = Depends(optional_auth), db: Session = Depends(get_db)) -> list[GroupCard]:
    return _upcoming(db, ctx, GroupLesson.tutor_profile_id == tutor_id)


def _own(db: Session, user_id: str, group_id: str) -> GroupLesson:
    t = _tutor(db, user_id)
    g = db.get(GroupLesson, group_id)
    if g is None or g.tutor_profile_id != t.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group lesson not found.")
    _settle(db, g)
    return g


def _tell(db: Session, b: Booking, key: str, **params: str) -> None:
    """A notice about a seat: to an adult student, or to a child's parent (children get no lesson notices of their own)."""
    if family.is_minor(db, b.student_user_id):
        parent = b.guardian_user_id or db.scalar(select(ParentChildLink.parent_user_id).where(
            ParentChildLink.child_user_id == b.student_user_id, ParentChildLink.status == "active").limit(1))
        if parent:
            notify(db, db.get(User, parent), key.replace("group.", "group.child_", 1) if key.startswith("group.") else "lesson.child_report", **params)
    else:
        notify(db, db.get(User, b.student_user_id), key, **params)


@router.post("/tutors/me/groups/{group_id}/cancel", response_model=MyGroupOut)
def cancel_group(group_id: str, body: ReasonIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")),
                 db: Session = Depends(get_db)) -> MyGroupOut:
    g = _own(db, ctx.user.id, group_id)
    if g.status != "open" or as_utc(g.start_at) <= utcnow():
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "This group lesson can't be cancelled now.")
    g.status, g.status_reason = "cancelled", body.reason.strip()
    seats = list(db.scalars(select(Booking).where(Booking.group_id == g.id, Booking.status.in_(HOLDS_SEAT))))
    for b in seats:
        b.status, b.status_reason, b.cancelled_by = "cancelled", body.reason.strip() or tx("Cancelled by the tutor."), "tutor"
        if b.payment_status == "paid":
            start_refund(db, b, "The tutor cancelled the group lesson.")
        elif b.payment_status == "awaiting_payment":
            b.payment_status = "not_required"
    audit.record(db, "group.cancelled", actor_user_id=ctx.user.id, target_type="group_lesson", target_id=g.id, request=request, details={"seats": len(seats)})
    db.commit()
    for b in seats:
        _tell(db, b, "group.cancelled", title=g.title, when=iso(g.start_at))
    return _mine(db, g)


@router.post("/tutors/me/groups/{group_id}/complete", response_model=MyGroupOut)
def complete_group(group_id: str, ctx: AuthContext = Depends(require_permission("tutor:teach")), db: Session = Depends(get_db)) -> MyGroupOut:
    g = _own(db, ctx.user.id, group_id)
    if g.status != "open" or as_utc(g.end_at) > utcnow():
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "You can mark a lesson as done after it ends.")
    done: list[Booking] = []
    for b in db.scalars(select(Booking).where(Booking.group_id == g.id, Booking.status == "accepted", Booking.payment_status.in_(("paid", "not_required")))):
        b.status = "completed"
        done.append(b)
    if not done:
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "No student had a confirmed seat in this group lesson.")
    g.status = "completed"
    db.commit()
    from app.services import referrals
    for b in done:
        referrals.reward_if_due(db, b)
    return _mine(db, g)


class GroupReportIn(StrictModel):
    covered: str = Field(min_length=3, max_length=1000)
    homework: str = Field(default="", max_length=1000)
    how_it_went: Literal["needs_practice", "doing_well", "excellent"] | None = None


@router.put("/tutors/me/groups/{group_id}/report", response_model=MyGroupOut)
def group_report(group_id: str, body: GroupReportIn, request: Request, ctx: AuthContext = Depends(require_permission("tutor:teach")),
                 db: Session = Depends(get_db)) -> MyGroupOut:
    """One report for the whole group; every student (and each child's parent) sees it with their lesson."""
    g = _own(db, ctx.user.id, group_id)
    end = as_utc(g.end_at)
    if not end <= utcnow() < end + timedelta(days=REPORT_DAYS):
        raise HTTPException(status.HTTP_409_CONFLICT, tx("You can write a lesson report after the lesson ends, for {days} days.", days=REPORT_DAYS))
    covered, homework = body.covered.strip(), body.homework.strip()
    if len(covered) < 3:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Say what you covered in the lesson.")
    if g.audience == "children" and (CONTACT.search(covered) or CONTACT.search(homework)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Links, phone numbers and email addresses can't be sent in lessons with students under 18.")
    if not limiter.hit(f"report:{ctx.user.id}", 60, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please try again later.")
    seats = list(db.scalars(select(Booking).where(Booking.group_id == g.id, Booking.status.in_(("accepted", "completed")),
                                                  Booking.payment_status.in_(("paid", "not_required")))))
    if not seats:
        raise HTTPException(status.HTTP_409_CONFLICT, "No student had a confirmed seat in this group lesson.")
    first: list[Booking] = []
    for b in seats:
        r = db.scalar(select(LessonReport).where(LessonReport.booking_id == b.id))
        if r is None:
            db.add(LessonReport(booking_id=b.id, tutor_user_id=ctx.user.id, covered=covered, homework=homework, how_it_went=body.how_it_went))
            first.append(b)
        else:
            r.covered, r.homework, r.how_it_went = covered, homework, body.how_it_went
    audit.record(db, "group.report_written", actor_user_id=ctx.user.id, target_type="group_lesson", target_id=g.id, request=request)
    db.commit()
    tutor = ctx.user.profile.full_name
    for b in first:
        _tell(db, b, "lesson.report", tutor=tutor, subject=b.subject, when=iso(b.start_at))
    return _mine(db, g)


# --- Joining -------------------------------------------------------------------------------------
class JoinIn(StrictModel):
    note: str = Field(default="", max_length=500)


class JoinOut(BaseModel):
    booking_id: str
    status: str            # accepted (pay next, if not free) | pending_guardian
    payment_status: str


def _check(db: Session, user: User, g: GroupLesson, *, need_seat: bool) -> tuple[TutorProfile, bool]:
    """The rules for taking a seat (or waiting for one). Returns (tutor, is the person under 18)."""
    t = db.get(TutorProfile, g.tutor_profile_id)
    if t is None or t.status != "approved":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group lesson not found.")
    if t.user_id == user.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "You can't book yourself.")
    earliest, _ = notice_window()
    if g.status != "open" or as_utc(g.start_at) < earliest:
        raise HTTPException(status.HTTP_409_CONFLICT, "This group lesson can't be joined any more.")
    minor = family.is_minor(db, user.id)
    if minor and g.audience != "children":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This group lesson is for adults.")
    if not minor and g.audience == "children":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This group lesson is for students under 18.")
    if minor and not t.minors_cleared:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group lesson not found.")
    if db.scalar(select(Booking.id).where(Booking.group_id == g.id, Booking.student_user_id == user.id, Booking.status.in_(HOLDS_SEAT)).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have a seat in this group lesson.")
    if need_seat and taken(db, [g.id]).get(g.id, 0) >= g.seats:
        raise HTTPException(status.HTTP_409_CONFLICT, "This group lesson is full.")
    if clashes(db, student_id=user.id, start=as_utc(g.start_at), end=as_utc(g.end_at)):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have a lesson at that time.")
    if minor and _guardian_for(db, user.id) is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A parent or guardian must be linked to your account before you can book a tutor.")
    return t, minor


def _seat(db: Session, user: User, g: GroupLesson, t: TutorProfile, minor: bool, note: str) -> tuple[Booking, User | None, bool]:
    """Make the seat booking. Returns (booking, guardian, needs the guardian's approval)."""
    guardian = _guardian_for(db, user.id) if minor else None
    needs_guardian = False
    if guardian is not None:
        c = family.controls_for(db, user.id)
        needs_guardian = c.require_tutor_approval or c.require_booking_approval
    pay = "awaiting_payment" if g.price_amount > 0 else "not_required"
    b = Booking(student_user_id=user.id, tutor_profile_id=t.id, start_at=g.start_at, end_at=g.end_at, duration_minutes=g.duration_minutes,
                subject=g.subject, note=note, status="pending_guardian" if needs_guardian else "accepted",
                guardian_user_id=guardian.id if guardian else None, price_amount=g.price_amount, currency=g.currency,
                payment_status="not_required" if needs_guardian else pay, group_id=g.id)
    db.add(b)
    db.flush()
    return b, guardian, needs_guardian


def fill_from_waitlist(db: Session, g: GroupLesson) -> int:
    """Give free seats to the people waiting, first come first served. Someone who can't take the seat any more
    (a clash, too late, no guardian) is skipped. Returns how many got a seat. The caller holds the group lock."""
    done = 0
    while taken(db, [g.id]).get(g.id, 0) < g.seats:
        w = db.scalar(select(GroupWaitlist).where(GroupWaitlist.group_id == g.id, GroupWaitlist.status == "waiting").order_by(GroupWaitlist.created_at).limit(1))
        if w is None:
            break
        user = db.get(User, w.user_id)
        try:
            if user is None or not user.is_active:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
            t, minor = _check(db, user, g, need_seat=True)
        except HTTPException as e:
            w.status, w.note, w.decided_at = "skipped", str(e.detail)[:300], utcnow()
            continue
        b, guardian, needs_guardian = _seat(db, user, g, t, minor, "")
        w.status, w.booking_id, w.decided_at = "seated", b.id, utcnow()
        audit.record(db, "group.waitlist_seated", actor_user_id=None, target_type="booking", target_id=b.id, details={"group_id": g.id})
        db.commit()
        if needs_guardian:
            notify(db, guardian, "lesson.guardian_approval_group", name=user.profile.full_name, title=g.title, when=iso(g.start_at))
        elif minor:
            if b.payment_status == "awaiting_payment":
                notify(db, guardian, "group.child_waitlist_seat", name=_first_name(user), title=g.title, when=iso(g.start_at))
            t_user = db.get(User, t.user_id)
            notify(db, t_user, "group.joined", name=_first_name(user), title=g.title, when=iso(g.start_at), taken=taken(db, [g.id]).get(g.id, 0), seats=g.seats)
        else:
            notify(db, user, "group.waitlist_seat" if b.payment_status == "awaiting_payment" else "group.waitlist_seat_free", title=g.title, when=iso(g.start_at))
            joined_seat(db, g, b)
        done += 1
    db.commit()
    return done


def seat_freed(db: Session, group_id: str | None) -> None:
    """Call after a seat booking was cancelled or declined."""
    if not group_id:
        return
    g = db.scalar(select(GroupLesson).where(GroupLesson.id == group_id).with_for_update())
    if g is not None and g.status == "open":
        fill_from_waitlist(db, g)


@router.post("/groups/{group_id}/join", response_model=JoinOut, status_code=status.HTTP_201_CREATED)
def join_group(group_id: str, body: JoinIn, request: Request, ctx: AuthContext = Depends(require_permission("bookings:create")),
               db: Session = Depends(get_db)) -> JoinOut:
    if ctx.user.email is not None and ctx.user.email_verified_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email first.")
    # Lock the group while counting seats, so two students can't take the last seat at the same moment.
    g = db.scalar(select(GroupLesson).where(GroupLesson.id == group_id).with_for_update())
    if g is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group lesson not found.")
    _settle(db, g)
    fill_from_waitlist(db, g)  # people waiting come first
    g = db.scalar(select(GroupLesson).where(GroupLesson.id == group_id).with_for_update())
    t, minor = _check(db, ctx.user, g, need_seat=True)  # type: ignore[arg-type]
    if not limiter.hit(f"booking:{ctx.user.id}", 10, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many booking requests this hour.")
    b, guardian, needs_guardian = _seat(db, ctx.user, g, t, minor, body.note.strip())  # type: ignore[arg-type]
    w = db.scalar(select(GroupWaitlist).where(GroupWaitlist.group_id == g.id, GroupWaitlist.user_id == ctx.user.id))  # type: ignore[union-attr]
    if w is not None and w.status == "waiting":
        w.status, w.booking_id, w.decided_at = "seated", b.id, utcnow()
    audit.record(db, "group.joined", actor_user_id=ctx.user.id, target_type="booking", target_id=b.id, request=request, details={"group_id": g.id})  # type: ignore[union-attr]
    db.commit()
    if needs_guardian:
        notify(db, guardian, "lesson.guardian_approval_group", name=ctx.user.profile.full_name, title=g.title, when=iso(g.start_at))  # type: ignore[union-attr]
    else:
        joined_seat(db, g, b)  # type: ignore[arg-type]
    return JoinOut(booking_id=b.id, status=b.status, payment_status=b.payment_status)


MAX_WAITING = 20


@router.post("/groups/{group_id}/waitlist", response_model=GroupCard)
def wait_for_seat(group_id: str, request: Request, ctx: AuthContext = Depends(require_permission("bookings:create")), db: Session = Depends(get_db)) -> GroupCard:
    if ctx.user.email is not None and ctx.user.email_verified_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please verify your email first.")
    g = db.scalar(select(GroupLesson).where(GroupLesson.id == group_id).with_for_update())
    if g is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group lesson not found.")
    _settle(db, g)
    _check(db, ctx.user, g, need_seat=False)
    if taken(db, [g.id]).get(g.id, 0) < g.seats:
        raise HTTPException(status.HTTP_409_CONFLICT, "This group lesson has a free seat: join it now.")
    waiting = db.scalar(select(func.count(GroupWaitlist.id)).where(GroupWaitlist.group_id == g.id, GroupWaitlist.status == "waiting")) or 0
    w = db.scalar(select(GroupWaitlist).where(GroupWaitlist.group_id == g.id, GroupWaitlist.user_id == ctx.user.id))
    if w is None or w.status != "waiting":
        if waiting >= MAX_WAITING:
            raise HTTPException(status.HTTP_409_CONFLICT, tx("The waiting list is full ({n} people).", n=MAX_WAITING))
        if w is None:
            w = GroupWaitlist(group_id=g.id, user_id=ctx.user.id)
            db.add(w)
        w.status, w.created_at, w.decided_at, w.booking_id, w.note = "waiting", utcnow(), None, None, ""
        audit.record(db, "group.waitlist_joined", actor_user_id=ctx.user.id, target_type="group_lesson", target_id=g.id, request=request)
        db.commit()
    return _cards(db, [g], ctx.user.id)[0]


@router.delete("/groups/{group_id}/waitlist", response_model=GroupCard)
def leave_waitlist(group_id: str, ctx: AuthContext = Depends(require_permission("bookings:create")), db: Session = Depends(get_db)) -> GroupCard:
    g = db.get(GroupLesson, group_id)
    if g is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group lesson not found.")
    w = db.scalar(select(GroupWaitlist).where(GroupWaitlist.group_id == g.id, GroupWaitlist.user_id == ctx.user.id, GroupWaitlist.status == "waiting"))
    if w is not None:
        w.status, w.decided_at = "left", utcnow()
        db.commit()
    return _cards(db, [g], ctx.user.id)[0]


def joined_seat(db: Session, g: GroupLesson, b: Booking) -> None:
    """Tell the tutor (and a child's parent, who pays) that a seat was taken."""
    t = db.get(TutorProfile, g.tutor_profile_id)
    st = db.get(User, b.student_user_id)
    n = taken(db, [g.id]).get(g.id, 0)
    notify(db, db.get(User, t.user_id) if t else None, "group.joined", name=_first_name(st) if st else "", title=g.title, when=iso(g.start_at),
           taken=n, seats=g.seats)
    if b.guardian_user_id and b.payment_status == "awaiting_payment":
        notify(db, db.get(User, b.guardian_user_id), "group.child_joined_pay", name=_first_name(st) if st else "", title=g.title, when=iso(g.start_at))


def approve_seat(db: Session, b: Booking) -> None:
    """A parent approved a child's seat: it is taken now, if the group still has room."""
    g = db.scalar(select(GroupLesson).where(GroupLesson.id == b.group_id).with_for_update())
    if g is None or g.status != "open" or as_utc(g.start_at) <= utcnow():
        raise HTTPException(status.HTTP_409_CONFLICT, "This group lesson can't be joined any more.")
    others = taken(db, [g.id]).get(g.id, 0) - (1 if b.status in HOLDS_SEAT else 0)
    if others >= g.seats:
        raise HTTPException(status.HTTP_409_CONFLICT, "This group lesson is full.")
    b.status = "accepted"
    b.payment_status = "awaiting_payment" if b.price_amount > 0 else "not_required"
