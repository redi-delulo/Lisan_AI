"""Daily study reminders. Run every hour (Railway cron "5 * * * *"):

    python -m app.reports.reminders            # send
    python -m app.reports.reminders --dry-run  # print, send nothing

A learner who turned the reminder on gets one notice at their chosen hour (their own time zone) on days they
have not learned yet, and an email too if they asked for it. With a study plan, the reminder is about the
plan's tasks still to do that day. Safe to run more than once an hour: at most one
reminder per person per day. Learners turn it on or off on their Profile page.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, time, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.ops.jobs import track
from app.models.base import utcnow
from app.models.notice import Notice
from app.models.user import Profile, User
from app.reports.achievements import _zone, achievements
from app.services.notices import notify
from app.services.study_plan import pending_today


def run(db: Session, now: datetime | None = None, dry_run: bool = False) -> int:
    now = now or utcnow()
    sent = 0
    for p in db.scalars(select(Profile).where(Profile.study_reminder.is_(True))):
        user = db.get(User, p.user_id)
        if user is None or not user.is_active:
            continue
        tz = _zone(db, user.id)
        local = now.astimezone(tz)
        if local.hour != p.study_reminder_hour:
            continue
        day_start = datetime.combine(local.date(), time.min, tzinfo=tz).astimezone(timezone.utc)
        already = db.scalar(select(Notice.id).where(Notice.user_id == user.id, Notice.kind == "reminder",
                                                    Notice.created_at >= day_start).limit(1))
        if already:
            continue
        email = p.study_reminder_email and user.email_verified_at is not None
        # With a study plan: remind about today's plan tasks, even after some learning, while any are left.
        left, plan, days = pending_today(db, user.id, now)
        if plan is not None and left > 0:
            if dry_run:
                print(f"--- {user.id}: plan, {left} task(s) left, email {email}")
            else:
                notify(db, user, "reminder.plan", email=email, n=str(left), days=str(days), exam=plan.exam_name)
            sent += 1
            continue
        a = achievements(db, user.id)
        db.commit()  # badges seen for the first time are recorded
        if a.active_today:
            continue
        if dry_run:
            print(f"--- {user.id}: streak {a.current_streak}, email {email}")
        elif a.current_streak > 0:
            notify(db, user, "reminder.streak", email=email, streak=str(a.current_streak))
        else:
            notify(db, user, "reminder.start", email=email)
        sent += 1
    return sent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.dry_run:
        with SessionLocal() as db:
            n = run(db, dry_run=True)
    else:
        with track("reminders") as record, SessionLocal() as db:
            from app.api.goals import nudge_goals

            n = record.count = run(db) + nudge_goals(db)
    print(f"{'Would send' if args.dry_run else 'Sent'} {n} study reminder(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
