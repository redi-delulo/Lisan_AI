"""Notices and daily study reminders."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.ai import AIConversation, AIMessage
from app.models.notice import Notice
from app.models.user import Profile, User
from app.reports import reminders
from app.services import mailer
from app.services.notices import TEMPLATES, notify
from tests.conftest import csrf
from tests.test_marketplace import book, first_open, live_tutor
from tests.test_membership import uid
from tests.test_school import user

ROOT = Path(__file__).resolve().parents[2]


def notices(c):
    return c.get("/api/v1/notices").json()


def test_lesson_flow_sends_notices_and_emails_and_they_can_be_read():
    admin, tc, tid = live_tutor()
    tutor_notices = notices(tc)
    assert [n["key"] for n in tutor_notices["items"]] == ["tutor.approved"]
    s = user("student@example.com")
    start = first_open(s, tid)
    b = book(s, tid, start).json()
    n = notices(tc)
    new = n["items"][0]
    assert n["unread"] == 2 and new["key"] == "lesson.new_request" and new["link"] == "bookings"
    assert new["title"] == "New lesson request" and "{subject}" in new["body"] and new["params"]["subject"] == "Mathematics"
    assert datetime.fromisoformat(new["params"]["when"]) == datetime.fromisoformat(start)  # the app shows it in local time
    mail = mailer.OUTBOX[-1]
    assert mail["subject"] == "New lesson request" and "Mathematics" in mail["text"] and "UTC" in mail["text"] and "{" not in mail["text"]
    assert tc.post(f"/api/v1/bookings/{b['id']}/decline", json={"reason": "I am away that week."}, headers=csrf(tc)).status_code == 200
    d = notices(s)["items"][0]
    assert d["key"] == "lesson.declined" and d["note"] == "I am away that week."
    assert "I am away that week." in mailer.OUTBOX[-1]["text"]
    # Mark one, then all, as read. Nobody can read someone else's notices.
    assert tc.post("/api/v1/notices/read", json={"ids": [new["id"]]}, headers=csrf(tc)).json()["unread"] == 1
    assert s.post("/api/v1/notices/read", json={"ids": [new["id"]]}, headers=csrf(s)).json()["unread"] == 1  # not hers: nothing changes
    assert notices(tc)["unread"] == 1
    assert tc.post("/api/v1/notices/read", json={}, headers=csrf(tc)).json()["unread"] == 0
    assert all(x["read"] for x in notices(tc)["items"])
    # Included in "Download my data".
    assert len(s.get("/api/v1/me/export").json()["notices"]) == 1


def test_notice_email_failure_keeps_the_notice(monkeypatch):
    s = user("fail@example.com")
    def boom(*a, **k):
        raise RuntimeError("Email delivery failed")
    monkeypatch.setattr("app.services.notices.send_email", boom)
    with SessionLocal() as db:
        notify(db, db.get(User, uid("fail@example.com")), "payout.account_changed", method="telebirr", last4="1234")
    assert notices(s)["items"][0]["params"] == {"method": "telebirr", "last4": "1234"}


def set_reminder(email, hour, by_email=True, tz="Africa/Addis_Ababa"):
    c = user(email)
    r = c.patch("/api/v1/me/profile", json={"study_reminder": True, "study_reminder_hour": hour, "study_reminder_email": by_email, "time_zone": tz}, headers=csrf(c))
    assert r.status_code == 200, r.text
    p = r.json()["profile"]
    assert (p["study_reminder"], p["study_reminder_hour"], p["study_reminder_email"]) == (True, hour, by_email)
    return c


def at_local_hour(hour, tz_offset=3):
    now = datetime.now(timezone.utc)
    local = now + timedelta(hours=tz_offset)
    return local.replace(hour=hour, minute=5, second=0, microsecond=0) - timedelta(hours=tz_offset)


def test_daily_reminder_at_the_chosen_hour_once_a_day_and_not_after_learning():
    c = set_reminder("remind@example.com", 18)
    assert c.patch("/api/v1/me/profile", json={"study_reminder_hour": 24}, headers=csrf(c)).status_code == 422
    quiet = user("quiet@example.com")  # reminder off (the default)
    assert quiet.get("/api/v1/auth/me").json()["user"]["profile"]["study_reminder"] is False
    with SessionLocal() as db:
        assert reminders.run(db, now=at_local_hour(17)) == 0  # not the chosen hour
        before = len(mailer.OUTBOX)
        assert reminders.run(db, now=at_local_hour(18)) == 1
        assert reminders.run(db, now=at_local_hour(18) + timedelta(minutes=30)) == 0  # once a day
    n = notices(c)["items"][0]
    assert n["key"] == "reminder.start" and n["kind"] == "reminder"
    assert len(mailer.OUTBOX) == before + 1 and mailer.OUTBOX[-1]["subject"] == "Time to learn"
    assert notices(quiet)["items"] == []

    # A learner who already learned today gets no reminder.
    busy = set_reminder("busy@example.com", 18, by_email=False)
    with SessionLocal() as db:
        conv = AIConversation(user_id=uid("busy@example.com"), title="t")
        db.add(conv)
        db.flush()
        db.add(AIMessage(conversation_id=conv.id, role="user", content="hi", created_at=datetime.now(timezone.utc)))
        db.commit()
        hour_now = (datetime.now(timezone.utc) + timedelta(hours=3)).hour
        db.query(Profile).filter(Profile.user_id == uid("busy@example.com")).update({"study_reminder_hour": hour_now})
        db.commit()
        reminders.run(db)
        assert db.scalar(select(Notice.id).where(Notice.user_id == uid("busy@example.com"))) is None
    assert notices(busy)["items"] == []


def test_every_notice_text_is_translated_on_the_website_and_in_the_app():
    web = (ROOT / "components/screens/notices.tsx").read_text(encoding="utf-8")
    app = (ROOT / "mobile/lib/screens/notices.dart").read_text(encoding="utf-8")
    for key, (_, _, title, body) in TEMPLATES.items():
        for text in (title, body):
            assert f'"{text}"' in web, f"website is missing notice text for {key}: {text}"
            assert re.search(re.escape(f"'{text}'") + "|" + re.escape(f'"{text}"'), app), f"app is missing notice text for {key}: {text}"
