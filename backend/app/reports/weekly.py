"""Weekly progress email to parents. Run once a week (Railway cron):

    python -m app.reports.weekly            # send
    python -m app.reports.weekly --dry-run  # print, send nothing

Safe to run twice: each parent gets at most one email per ISO week (recorded in the audit log).
Parents can turn it off on their Profile page.
"""
from __future__ import annotations

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.ops.jobs import track
from app.models.audit import AuditLog
from app.models.base import utcnow
from app.models.family import ParentChildLink
from app.models.user import User
from app.reports.learner import learner_report, report_text
from app.reports.tutor_lessons import homework_text, lessons_text, week_homework, week_lessons
from app.services import audit
from app.services.mailer import send_email


def week_key() -> str:
    y, w, _ = utcnow().isocalendar()
    return f"{y}-W{w:02d}"


def run(db: Session, dry_run: bool = False) -> int:
    key = week_key()
    sent = 0
    parents: dict[str, list[str]] = {}
    for link in db.scalars(select(ParentChildLink).where(ParentChildLink.status == "active")):
        parents.setdefault(link.parent_user_id, []).append(link.child_user_id)
    for parent_id, children in parents.items():
        parent = db.get(User, parent_id)
        if parent is None or not parent.email or parent.email_verified_at is None or not parent.is_active or not parent.profile.weekly_report_email:
            continue
        already = db.scalar(select(AuditLog.id).where(AuditLog.action == "report.weekly_sent", AuditLog.target_id == parent_id,
                                                      AuditLog.details["week"].as_string() == key).limit(1))
        if already:
            continue
        parts = []
        for child_id in children:
            if db.get(User, child_id) is None:
                continue
            r = learner_report(db, child_id, 7)
            lessons = lessons_text(week_lessons(db, child_id, r.period_start, r.period_end))
            hw = homework_text(week_homework(db, child_id, r.period_start, r.period_end))
            parts.append(report_text(r) + ("\n" + lessons if lessons else "") + ("\n" + hw if hw else ""))
        if not parts:
            continue
        web = get_settings().web_base_url.rstrip("/")
        text = ("Here is this week's learning summary.\n\n" + "\n\n".join(parts)
                + f"\n\nSee details and change settings in Family: {web}/family\nTo stop these emails, turn off \"Weekly report email\" on your Profile page.")
        if dry_run:
            print(f"--- to {parent.email}\n{text}\n")
        else:
            send_email(parent.email, "Weekly learning report", text + "\n\n— Lisan AI Tutor")
            audit.record(db, "report.weekly_sent", actor_user_id=None, target_type="user", target_id=parent_id, details={"week": key, "children": len(parts)})
            db.commit()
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
        with track("weekly") as record, SessionLocal() as db:
            n = record.count = run(db)
    print(f"{'Would send' if args.dry_run else 'Sent'} {n} weekly report email(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
