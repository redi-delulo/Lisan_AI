"""Calendar export: confirmed lessons in Google, Apple or Outlook calendars.

- A private link (iCalendar feed) that a calendar app checks every few hours. Anyone with the link can see the lesson times
  and subjects in it, so it is long and random, only its hash is stored, and the person can turn it off or make a new one
  (the old link then stops working).
- A single lesson can also be downloaded as an .ics file.
- Events hold the subject, the time, the other person's name (a student's first name only) and a link to Lisan.
  They never hold meeting links, notes or prices.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.marketplace import _call_role, _first_name
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.base import as_utc, utcnow
from app.models.family import ParentChildLink
from app.models.marketplace import Booking, CalendarFeed, GroupLesson, TutorProfile
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth
from app.services import audit

router = APIRouter(tags=["calendar"])

PAST, AHEAD = timedelta(days=30), timedelta(days=90)
CONFIRMED = ("paid", "not_required")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# --- iCalendar text ------------------------------------------------------------------------------
def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n")


def _fold(line: str) -> str:
    """Lines longer than 75 bytes are split, as RFC 5545 asks (never inside a UTF-8 character)."""
    out, cur = [], b""
    for ch in line:
        b = ch.encode()
        if len(cur) + len(b) > (75 if not out else 74):
            out.append(cur.decode())
            cur = b""
        cur += b
    out.append(cur.decode())
    return "\r\n ".join(out)


def _stamp(d: datetime) -> str:
    return as_utc(d).strftime("%Y%m%dT%H%M%SZ")


class Event:
    def __init__(self, uid: str, start: datetime, end: datetime, summary: str, description: str, url: str) -> None:
        self.uid, self.start, self.end, self.summary, self.description, self.url = uid, start, end, summary, description, url


def ics(events: list[Event], name: str = "Lisan lessons") -> str:
    now = _stamp(utcnow())
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Lisan AI Tutor//Lessons//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             f"X-WR-CALNAME:{_esc(name)}", "REFRESH-INTERVAL;VALUE=DURATION:PT4H", "X-PUBLISHED-TTL:PT4H"]
    for e in events:
        lines += ["BEGIN:VEVENT", f"UID:{e.uid}@lisan", f"DTSTAMP:{now}", f"DTSTART:{_stamp(e.start)}", f"DTEND:{_stamp(e.end)}",
                  f"SUMMARY:{_esc(e.summary)}", f"DESCRIPTION:{_esc(e.description)}", f"URL:{e.url}",
                  "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-PT30M", f"DESCRIPTION:{_esc(e.summary)}", "END:VALARM", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(x) for x in lines) + "\r\n"


def _web(path: str) -> str:
    return f"{get_settings().web_base_url.rstrip('/')}/{path}"


def _names(db: Session, ids: set[str]) -> dict[str, User]:
    return {u.id: u for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}


def _event(db: Session, b: Booking, role: str, users: dict[str, User], tutors: dict[str, TutorProfile], groups: dict[str, GroupLesson]) -> Event:
    t = tutors.get(b.tutor_profile_id)
    tutor = users.get(t.user_id) if t else None
    tutor_name = tutor.profile.full_name if tutor and tutor.profile else ""
    st = users.get(b.student_user_id)
    g = groups.get(b.group_id) if b.group_id else None
    if role == "tutor":
        summary = f"Lisan: {b.subject} lesson with {_first_name(st) if st else ''}"
    elif role == "guardian":
        summary = f"Lisan: {_first_name(st) if st else ''}'s {b.subject} lesson with {tutor_name}"
    else:
        summary = f"Lisan: {b.subject} lesson with {tutor_name}"
    if g is not None and role != "tutor":
        summary = f"Lisan group lesson: {g.title} ({tutor_name})"
    page = "family" if role == "guardian" else "bookings"
    return Event(b.id, b.start_at, b.end_at, summary, f"Open Lisan to join the lesson: {_web(page)}", _web(page))


def lesson_events(db: Session, user: User) -> list[Event]:
    now = utcnow()
    window = (Booking.start_at >= now - PAST, Booking.start_at <= now + AHEAD, Booking.status.in_(("accepted", "completed")), Booking.payment_status.in_(CONFIRMED))
    picked: list[tuple[Booking, str]] = [(b, "student") for b in db.scalars(select(Booking).where(Booking.student_user_id == user.id, *window))]
    kids = list(db.scalars(select(ParentChildLink.child_user_id).where(ParentChildLink.parent_user_id == user.id, ParentChildLink.status == "active")))
    if kids:
        picked += [(b, "guardian") for b in db.scalars(select(Booking).where(Booking.student_user_id.in_(kids), *window))]
    t = db.scalar(select(TutorProfile).where(TutorProfile.user_id == user.id))
    tutor_groups: list[GroupLesson] = []
    if t is not None:
        picked += [(b, "tutor") for b in db.scalars(select(Booking).where(Booking.tutor_profile_id == t.id, Booking.group_id.is_(None), *window))]
        tutor_groups = list(db.scalars(select(GroupLesson).where(GroupLesson.tutor_profile_id == t.id, GroupLesson.status.in_(("open", "completed")),
                                                                 GroupLesson.start_at >= now - PAST, GroupLesson.start_at <= now + AHEAD)))
    tutors = {x.id: x for x in db.scalars(select(TutorProfile).where(TutorProfile.id.in_({b.tutor_profile_id for b, _ in picked})))} if picked else {}
    groups = {g.id: g for g in db.scalars(select(GroupLesson).where(GroupLesson.id.in_({b.group_id for b, _ in picked if b.group_id})))} if picked else {}
    users = _names(db, {b.student_user_id for b, _ in picked} | {x.user_id for x in tutors.values()})
    events = [_event(db, b, role, users, tutors, groups) for b, role in picked]
    for g in tutor_groups:
        events.append(Event(g.id, g.start_at, g.end_at, f"Lisan group lesson: {g.title}", f"Open Lisan to teach the group: {_web('teach')}", _web("teach")))
    seen, out = set(), []
    for e in sorted(events, key=lambda x: as_utc(x.start)):
        if e.uid not in seen:  # a parent who is also the student, for example
            seen.add(e.uid)
            out.append(e)
    return out


def _calendar_response(text: str, filename: str) -> Response:
    return Response(content=text, media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'inline; filename="{filename}"', "Cache-Control": "private, max-age=900"})


# --- The private link ----------------------------------------------------------------------------
class FeedOut(BaseModel):
    active: bool
    created_at: datetime | None
    last_used_at: datetime | None


class NewFeedOut(FeedOut):
    url: str          # https link: Outlook and other apps ("subscribe from web")
    webcal_url: str   # Apple Calendar and most phones open this directly
    google_url: str   # opens Google Calendar's "add by URL" for this link


@router.get("/calendar/feed", response_model=FeedOut)
def feed_status(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> FeedOut:
    f = db.scalar(select(CalendarFeed).where(CalendarFeed.user_id == ctx.user.id))
    return FeedOut(active=f is not None, created_at=as_utc(f.created_at) if f else None, last_used_at=as_utc(f.last_used_at) if f and f.last_used_at else None)


@router.post("/calendar/feed", response_model=NewFeedOut)
def new_feed(request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> NewFeedOut:
    """Make the private link (or a new one: the old link stops working). The link is shown only now."""
    if not limiter.hit(f"calfeed:{ctx.user.id}", 10, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please try again later.")
    token = secrets.token_hex(32)
    f = db.scalar(select(CalendarFeed).where(CalendarFeed.user_id == ctx.user.id))
    if f is None:
        f = CalendarFeed(user_id=ctx.user.id, token_hash=_hash(token))
        db.add(f)
    else:
        f.token_hash, f.created_at, f.last_used_at = _hash(token), utcnow(), None
    audit.record(db, "calendar.link_made", actor_user_id=ctx.user.id, target_type="user", target_id=ctx.user.id, request=request)
    db.commit()
    url = f"{get_settings().api_base_url.rstrip('/')}/api/v1/calendar/{token}.ics"
    webcal = "webcal://" + url.split("://", 1)[1]
    return NewFeedOut(active=True, created_at=as_utc(f.created_at), last_used_at=None, url=url, webcal_url=webcal,
                      google_url="https://calendar.google.com/calendar/r?cid=" + quote(webcal, safe=""))


@router.delete("/calendar/feed", status_code=status.HTTP_204_NO_CONTENT)
def stop_feed(request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> None:
    f = db.scalar(select(CalendarFeed).where(CalendarFeed.user_id == ctx.user.id))
    if f is not None:
        db.delete(f)
        audit.record(db, "calendar.link_stopped", actor_user_id=ctx.user.id, target_type="user", target_id=ctx.user.id, request=request)
        db.commit()


@router.get("/calendar/{token}.ics")
def read_feed(token: str, db: Session = Depends(get_db)) -> Response:
    """Read by calendar apps, without signing in: the secret link is the key."""
    if len(token) != 64 or not limiter.hit(f"calread:{token[:16]}", 120, 3600):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
    f = db.scalar(select(CalendarFeed).where(CalendarFeed.token_hash == _hash(token)))
    user = db.get(User, f.user_id) if f else None
    if f is None or user is None or not user.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
    if f.last_used_at is None or as_utc(f.last_used_at) < utcnow() - timedelta(hours=1):
        f.last_used_at = utcnow()
        db.commit()
    return _calendar_response(ics(lesson_events(db, user)), "lisan-lessons.ics")


@router.get("/bookings/{booking_id}/calendar.ics")
def one_lesson(booking_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> Response:
    b = db.get(Booking, booking_id)
    role = _call_role(db, b, ctx.user.id) if b else None
    if b is None or role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found.")
    if b.status not in ("accepted", "completed") or b.payment_status not in CONFIRMED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only confirmed lessons can be added to a calendar.")
    t = db.get(TutorProfile, b.tutor_profile_id)
    users = _names(db, {b.student_user_id} | ({t.user_id} if t else set()))
    groups = {b.group_id: g} if b.group_id and (g := db.get(GroupLesson, b.group_id)) else {}
    e = _event(db, b, role, users, {t.id: t} if t else {}, groups)
    return _calendar_response(ics([e], "Lisan lesson"), f"lisan-lesson-{as_utc(b.start_at):%Y-%m-%d}.ics")

