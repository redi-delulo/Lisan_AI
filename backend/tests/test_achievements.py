"""Streaks and badges: counted from real activity, in the learner's own time zone, and kept once earned."""
from __future__ import annotations

from datetime import datetime, timedelta

from app.core.db import SessionLocal
from app.models.ai import AIConversation, AIMessage
from app.models.base import utcnow
from app.models.user import Profile
from tests.test_family import create_child, parent_client
from tests.test_membership import uid
from tests.test_reports import take_exam
from tests.test_exams import published_exam, team
from tests.conftest import csrf
from tests.test_school import user


def chat_at(user_id: str, *times: datetime) -> str:
    with SessionLocal() as db:
        conv = AIConversation(user_id=user_id, title="t")
        db.add(conv)
        db.flush()
        for t in times:
            db.add(AIMessage(conversation_id=conv.id, role="user", content="hi", created_at=t))
        db.commit()
        return conv.id


def badge(r, key):
    return next(b for b in r["badges"] if b["key"] == key)


def test_new_learner_has_nothing_yet():
    s = user("new@example.com")
    r = s.get("/api/v1/achievements/me").json()
    assert (r["current_streak"], r["longest_streak"], r["earned_count"], r["active_today"]) == (0, 0, 0, False)
    assert r["week"] == [False] * 7 and len(r["badges"]) == 11
    assert badge(r, "first_words") == {**badge(r, "first_words"), "earned": False, "progress": 0, "target": 1, "earned_at": None}


def test_streak_counts_consecutive_days_and_survives_until_end_of_next_day():
    s = user("streak@example.com")
    me = uid("streak@example.com")
    now = utcnow()
    # active 4 days ago .. yesterday (4 days in a row), nothing today
    chat_at(me, *[now - timedelta(days=d) for d in (4, 3, 2, 1)])
    r = s.get("/api/v1/achievements/me").json()
    assert (r["current_streak"], r["longest_streak"], r["active_today"]) == (4, 4, False)
    assert r["week"] == [False, False, True, True, True, True, False]
    assert badge(r, "streak_3")["earned"] and not badge(r, "streak_7")["earned"] and badge(r, "streak_7")["progress"] == 4
    # the 3-day badge is dated the day the learner reached 3 days, not today
    assert badge(r, "streak_3")["earned_at"][:10] == (now - timedelta(days=2)).date().isoformat()
    chat_at(me, now)
    r = s.get("/api/v1/achievements/me").json()
    assert (r["current_streak"], r["active_today"]) == (5, True)


def test_gap_breaks_streak_but_longest_is_kept():
    s = user("gap@example.com")
    me = uid("gap@example.com")
    now = utcnow()
    chat_at(me, *[now - timedelta(days=d) for d in (10, 9, 8, 7, 3)])
    r = s.get("/api/v1/achievements/me").json()
    assert (r["current_streak"], r["longest_streak"]) == (0, 4)


def test_days_follow_the_learners_time_zone():
    s = user("tz@example.com")
    me = uid("tz@example.com")
    with SessionLocal() as db:
        db.query(Profile).filter(Profile.user_id == me).update({"time_zone": "Africa/Addis_Ababa"})  # UTC+3
        db.commit()
    # 20:30 UTC is 23:30 in Addis Ababa; 21:30 UTC is 00:30 the next local day: one UTC day, two local days.
    base = (utcnow() - timedelta(days=3)).replace(hour=20, minute=30, second=0, microsecond=0)
    chat_at(me, base, base + timedelta(hours=1))
    r = s.get("/api/v1/achievements/me").json()
    assert r["time_zone"] == "Africa/Addis_Ababa" and r["longest_streak"] == 2


def test_badges_from_exams_and_kept_after_chats_are_deleted():
    admin, author, reviewer, gs = team()
    aid, qs = published_exam(admin, author, reviewer, gs)
    s = user("badges@example.com")
    me = uid("badges@example.com")
    conv = chat_at(me, utcnow())
    take_exam(s, aid, qs)  # 50 %: exam badge, not high score
    r = s.get("/api/v1/achievements/me").json()
    assert badge(r, "first_words")["earned"] and badge(r, "first_exam")["earned"] and not badge(r, "high_score")["earned"]
    assert r["earned_count"] == 2
    with SessionLocal() as db:
        db.query(AIMessage).filter(AIMessage.conversation_id == conv).delete()
        db.query(AIConversation).filter(AIConversation.id == conv).delete()
        db.commit()
    r = s.get("/api/v1/achievements/me").json()
    assert badge(r, "first_words")["earned"] and badge(r, "first_words")["progress"] == 1


def test_parent_sees_only_own_childs_achievements():
    mum = parent_client()
    child = create_child(mum)
    chat_at(child["id"], utcnow())
    r = mum.get(f"/api/v1/family/children/{child['id']}/achievements").json()
    assert r["current_streak"] == 1 and badge(r, "first_words")["earned"]
    dad = parent_client("dad@example.com")
    assert dad.get(f"/api/v1/family/children/{child['id']}/achievements").status_code == 404


def test_requires_sign_in(client):
    assert client.get("/api/v1/achievements/me").status_code == 401


def test_offline_study_days_keep_the_streak_once_each_and_only_recent():
    from datetime import date

    s = user("offline@example.com")
    me = uid("offline@example.com")
    with SessionLocal() as db:
        db.query(Profile).filter(Profile.user_id == me).update({"time_zone": "Africa/Addis_Ababa"})
        db.commit()
    today = utcnow().astimezone(__import__("zoneinfo").ZoneInfo("Africa/Addis_Ababa")).date()
    days = [(today - timedelta(days=n)).isoformat() for n in (0, 1, 2)]
    r = s.post("/api/v1/activity/offline-days", json={"days": days + [days[0], (today - timedelta(days=30)).isoformat(), (today + timedelta(days=2)).isoformat()]}, headers=csrf(s))
    assert r.status_code == 200, r.text
    assert r.json() == {"recorded": 3, "ignored": 2}
    # Sending the same days again records nothing new.
    assert s.post("/api/v1/activity/offline-days", json={"days": days}, headers=csrf(s)).json()["recorded"] == 0
    a = s.get("/api/v1/achievements/me").json()
    assert a["current_streak"] == 3 and a["active_today"] is True and a["week"][-3:] == [True, True, True]
    assert badge(a, "streak_3")["earned"] is True
    # Offline days count only for the streak, not for other badges.
    assert badge(a, "first_words")["earned"] is False and badge(a, "practice_10")["progress"] == 0
    # The export includes them; bad input is refused.
    assert len(s.get("/api/v1/me/export").json()["offline_study_days"]) == 3
    assert s.post("/api/v1/activity/offline-days", json={"days": []}, headers=csrf(s)).status_code == 422
    assert s.post("/api/v1/activity/offline-days", json={"days": ["not-a-date"]}, headers=csrf(s)).status_code == 422
    assert isinstance(date.fromisoformat(days[0]), date)


def test_offline_days_need_sign_in():
    from fastapi.testclient import TestClient

    from app.main import app

    assert TestClient(app).post("/api/v1/activity/offline-days", json={"days": ["2026-12-19"]}).status_code == 401
