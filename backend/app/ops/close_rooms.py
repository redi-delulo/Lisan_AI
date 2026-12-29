"""Close video lesson rooms on the call server when the lesson time is over.

    python -m app.ops.close_rooms      # run every 5 minutes (cron: */5 * * * *)

The website and the app already leave the room at the end time; this also disconnects anyone still in it (for
example an old copy of the page). Only lessons that someone joined are closed, once each. Safe to re-run.
"""
from __future__ import annotations

import sys
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.marketplace import Booking, LessonJoin
from app.ops.jobs import track
from app.services import calls


def close_finished(db: Session, post=None) -> int:
    found = {s.name: s for s in calls.servers()}
    if not found:
        return 0
    now = utcnow()
    after = timedelta(minutes=get_settings().calls_stay_after_minutes)
    # Lessons whose room time ended in the last two days, that someone joined, not closed yet; with the servers used.
    rows = db.execute(
        select(Booking, LessonJoin.server).join(LessonJoin, LessonJoin.booking_id == Booking.id)
        .where(Booking.call_room_closed_at.is_(None), Booking.end_at < now - after, Booking.end_at > now - timedelta(days=2))
        .distinct()
    ).all()
    used: dict[str, tuple[Booking, set[str]]] = {}
    for b, server in rows:
        used.setdefault(b.id, (b, set()))[1].add(server)
    closed = 0
    done_rooms: set[str] = set()  # the seats of a group lesson share one room
    for b, names in used.values():
        room = b.group_id or b.id
        if room in done_rooms or all(calls.close_room(found[n], calls.room_name(room), post=post) for n in names if n in found):
            done_rooms.add(room)
            b.call_room_closed_at = now
            closed += 1
    db.commit()
    return closed


def main() -> int:
    with track("lesson_rooms") as run, SessionLocal() as db:
        run.count = close_finished(db)
    print(f"Closed {run.count} lesson room(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
