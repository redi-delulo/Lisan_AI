"""Booking rules: availability windows in the tutor's time zone, clashes, notice, expiry."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.base import as_utc, utcnow
from app.models.marketplace import OPEN_BOOKING_STATUSES, AvailabilityExtra, AvailabilitySlot, Booking, GroupLesson, TutorProfile, TutorTimeOff
from app.i18n import tx

DURATIONS = (30, 60, 90, 120)
STEP_MINUTES = 30


def zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def valid_zone(name: str) -> bool:
    try:
        ZoneInfo(name)
        return True
    except (ZoneInfoNotFoundError, ValueError):
        return False


def slots_of(db: Session, tutor: TutorProfile) -> list[AvailabilitySlot]:
    return list(db.scalars(select(AvailabilitySlot).where(AvailabilitySlot.tutor_profile_id == tutor.id)))


def inside_availability(slots: list[AvailabilitySlot], tz: ZoneInfo, start: datetime, end: datetime) -> bool:
    """The whole lesson must sit inside one weekly window, on one local day."""
    ls, le = start.astimezone(tz), end.astimezone(tz)
    if ls.date() != le.date() and not (le.hour == 0 and le.minute == 0 and le.date() == ls.date() + timedelta(days=1)):
        return False
    s_min = ls.hour * 60 + ls.minute
    e_min = s_min + int((end - start).total_seconds() // 60)
    return any(sl.weekday == ls.weekday() and sl.start_minute <= s_min and e_min <= sl.end_minute for sl in slots)


def extras_of(db: Session, tutor_id: str) -> list[tuple[datetime, datetime]]:
    """One-off extra free times that haven't ended yet, as (start, end) in UTC."""
    return [(as_utc(x.start_at), as_utc(x.end_at)) for x in db.scalars(
        select(AvailabilityExtra).where(AvailabilityExtra.tutor_profile_id == tutor_id, AvailabilityExtra.end_at > utcnow()).order_by(AvailabilityExtra.start_at))]


def in_extra(extras: list[tuple[datetime, datetime]], start: datetime, end: datetime) -> bool:
    return any(a <= start and end <= b for a, b in extras)


def days_off(db: Session, tutor_id: str) -> list[tuple[date, date]]:
    """The tutor's time off that has not ended yet (first and last day, tutor's time zone)."""
    today = utcnow().date() - timedelta(days=1)
    return [(o.first_day, o.last_day) for o in db.scalars(select(TutorTimeOff).where(TutorTimeOff.tutor_profile_id == tutor_id, TutorTimeOff.last_day >= today))]


def on_time_off(off: list[tuple[date, date]], tz: ZoneInfo, start: datetime, end: datetime) -> bool:
    """True if any part of the lesson falls on a day off (local days of its start and of its last minute)."""
    if not off:
        return False
    days = {start.astimezone(tz).date(), (end - timedelta(minutes=1)).astimezone(tz).date()}
    return any(a <= d <= b for d in days for a, b in off)


def clashes(db: Session, *, tutor_id: str | None = None, student_id: str | None = None, start: datetime, end: datetime, ignore: str | None = None) -> bool:
    cond = [Booking.status.in_(OPEN_BOOKING_STATUSES), Booking.start_at < end, Booking.end_at > start]
    if tutor_id:
        cond.append(Booking.tutor_profile_id == tutor_id)
    if student_id:
        cond.append(Booking.student_user_id == student_id)
    if ignore:
        cond.append(Booking.id != ignore)
    if db.scalar(select(Booking.id).where(and_(*cond)).limit(1)) is not None:
        return True
    if tutor_id:  # a group lesson the tutor offers takes the time even before anyone joins
        return db.scalar(select(GroupLesson.id).where(GroupLesson.tutor_profile_id == tutor_id, GroupLesson.status == "open",
                                                      GroupLesson.start_at < end, GroupLesson.end_at > start).limit(1)) is not None
    return False


def notice_window() -> tuple[datetime, datetime]:
    s = get_settings()
    now = utcnow()
    return now + timedelta(hours=s.booking_min_notice_hours), now + timedelta(days=s.booking_max_days_ahead)


def open_times(db: Session, tutor: TutorProfile, duration: int, days: int = 14) -> list[datetime]:
    """Start times (UTC) the student could request, every 30 minutes, inside availability, without clashes."""
    tz = zone(tutor.time_zone)
    slots = slots_of(db, tutor)
    earliest, latest = notice_window()
    horizon = min(latest, utcnow() + timedelta(days=days))
    busy = [(as_utc(b.start_at), as_utc(b.end_at)) for b in db.scalars(
        select(Booking).where(Booking.tutor_profile_id == tutor.id, Booking.status.in_(OPEN_BOOKING_STATUSES), Booking.end_at > earliest))]
    busy += [(as_utc(g.start_at), as_utc(g.end_at)) for g in db.scalars(
        select(GroupLesson).where(GroupLesson.tutor_profile_id == tutor.id, GroupLesson.status == "open", GroupLesson.end_at > earliest))]
    off = days_off(db, tutor.id)
    out: list[datetime] = []
    day = earliest.astimezone(tz).date()
    while datetime.combine(day, datetime.min.time(), tz) < horizon:
        if any(a <= day <= b for a, b in off):
            day += timedelta(days=1)
            continue
        for sl in (s for s in slots if s.weekday == day.weekday()):
            m = sl.start_minute
            while m + duration <= sl.end_minute:
                start = datetime.combine(day, datetime.min.time(), tz) + timedelta(minutes=m)
                start_utc = start.astimezone(timezone.utc)
                end_utc = start_utc + timedelta(minutes=duration)
                if earliest <= start_utc <= horizon and not any(s < end_utc and e > start_utc for s, e in busy):
                    out.append(start_utc)
                m += STEP_MINUTES
        day += timedelta(days=1)
    # One-off extra free times, every 30 minutes inside each.
    for a, b in extras_of(db, tutor.id):
        s = a
        while s + timedelta(minutes=duration) <= b:
            e = s + timedelta(minutes=duration)
            if earliest <= s <= horizon and not any(x < e and y > s for x, y in busy) and not on_time_off(off, tz, s, e):
                out.append(s)
            s += timedelta(minutes=STEP_MINUTES)
    return sorted(set(out))


def price_for(tutor: TutorProfile, duration: int) -> int:
    return round(tutor.hourly_rate * duration / 60)


def expire_stale(db: Session, booking: Booking) -> None:
    """Requests nobody answered before the lesson time can't happen any more."""
    if booking.status in ("pending_guardian", "requested") and as_utc(booking.start_at) <= utcnow():
        booking.status, booking.status_reason = "expired", tx("No answer before the lesson time.")
    elif booking.status == "accepted" and booking.payment_status == "awaiting_payment" and as_utc(booking.start_at) <= utcnow():
        booking.status, booking.status_reason = "expired", tx("Not paid before the lesson time.")
