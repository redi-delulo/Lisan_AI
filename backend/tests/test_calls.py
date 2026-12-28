"""Live video lessons: who may join, when the room is open, the join pass, the backup server, and settings checks."""
from __future__ import annotations

import json
from datetime import timedelta

import pytest
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.core.db import SessionLocal
from app.models.audit import AuditLog
from app.models.base import utcnow
from app.models.marketplace import Booking, LessonJoin
from app.services import calls
from tests.conftest import csrf
from tests.test_family import child_login, create_child, parent_client
from tests.test_marketplace import PNG, PROFILE, approve, book, live_tutor, upload_doc
from tests.test_school import user

SECRET = "s" * 40
BACKUP_SECRET = "b" * 40


@pytest.fixture
def call_server(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "calls_url", "wss://call.example.com")
    monkeypatch.setattr(s, "calls_api_key", "APIlisan")
    monkeypatch.setattr(s, "calls_api_secret", SecretStr(SECRET))
    return s


def with_backup(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "calls_backup_url", "wss://lisan.livekit.cloud")
    monkeypatch.setattr(s, "calls_backup_api_key", "APIbackup")
    monkeypatch.setattr(s, "calls_backup_api_secret", SecretStr(BACKUP_SECRET))


def confirmed_lesson(student, tid, starts_in=timedelta(minutes=5)):
    r = book(student, tid)
    assert r.status_code == 201, r.text
    bid = r.json()["id"]
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.status, b.payment_status = "accepted", "paid"
        b.start_at = utcnow() + starts_in
        b.end_at = b.start_at + timedelta(minutes=60)
        db.commit()
    return bid


def join(c, bid, **body):
    return c.post(f"/api/v1/bookings/{bid}/call", json=body, headers=csrf(c))


def test_off_without_a_call_server():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = confirmed_lesson(s, tid)
    r = join(s, bid)
    assert r.status_code == 503 and "not available yet" in r.json()["detail"]
    assert s.get("/api/v1/bookings").json()[0]["calls_available"] is False


def test_student_and_tutor_get_their_own_pass(call_server):
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = confirmed_lesson(s, tid)
    mine = s.get("/api/v1/bookings").json()[0]
    assert mine["calls_available"] is True and mine["joined"] == {"tutor": False, "student": False}

    r = join(s, bid)
    assert r.status_code == 200, r.text
    out = r.json()
    assert (out["url"], out["role"], out["server"], out["has_backup"]) == ("wss://call.example.com", "student", "primary", False)
    claims = calls.read_token(out["token"], SECRET)
    assert claims["iss"] == "APIlisan" and claims["sub"].startswith("student:")
    assert claims["video"] == {"room": f"lisan-lesson-{bid}", "roomJoin": True, "canPublish": True, "canSubscribe": True,
                               "canPublishData": False, "canUpdateOwnMetadata": False}
    assert "roomAdmin" not in claims["video"] and "roomRecord" not in claims["video"]  # never recorded, no admin rights
    assert json.loads(claims["metadata"]) == {"role": "student"}
    assert claims["name"] == "Selam"  # first name only inside the room
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        assert abs(claims["exp"] - (b.end_at.timestamp() if b.end_at.tzinfo else b.end_at.replace(tzinfo=__import__("datetime").timezone.utc).timestamp())
                   - 600) < 2  # the pass runs out when the room closes
    with pytest.raises(ValueError):
        calls.read_token(out["token"], "x" * 40)  # signed with the server's secret only

    t = join(tc, bid).json()
    tclaims = calls.read_token(t["token"], SECRET)
    assert t["role"] == "tutor" and tclaims["sub"].startswith("tutor:") and tclaims["name"] == "Selam Ahmed"
    assert tclaims["video"]["room"] == claims["video"]["room"] and tclaims["jti"] != claims["jti"]
    assert t["student_name"] == "Selam"  # tutors see the first name only
    assert s.get("/api/v1/bookings").json()[0]["joined"] == {"tutor": True, "student": True}

    join(s, bid)  # joining again is recorded, but audited once
    with SessionLocal() as db:
        assert len(db.scalars(select(LessonJoin).where(LessonJoin.booking_id == bid)).all()) == 3
        assert len(db.scalars(select(AuditLog).where(AuditLog.action == "booking.call_joined")).all()) == 2


def test_only_people_in_the_lesson_can_join(call_server):
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = confirmed_lesson(s, tid)
    for outsider in (user("eve@example.com"), admin):
        assert join(outsider, bid).status_code == 404
    assert join(s, "no-such-booking").status_code == 404


def test_room_opens_and_closes_on_time(call_server):
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = confirmed_lesson(s, tid, starts_in=timedelta(minutes=30))
    r = join(s, bid)
    assert r.status_code == 409 and "10 minutes before" in r.json()["detail"]
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.start_at, b.end_at = utcnow() - timedelta(minutes=70), utcnow() - timedelta(minutes=11)
        db.commit()
    r = join(s, bid)
    assert r.status_code == 409 and "ended" in r.json()["detail"]
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.end_at = utcnow() - timedelta(minutes=5)  # still inside the 10 minutes after the end
        db.commit()
    assert join(s, bid).status_code == 200


def test_unconfirmed_or_unpaid_lessons_stay_closed(call_server):
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = confirmed_lesson(s, tid)
    with SessionLocal() as db:
        db.get(Booking, bid).payment_status = "awaiting_payment"
        db.commit()
    assert join(s, bid).status_code == 409
    assert s.get("/api/v1/bookings").json()[0]["calls_available"] is False
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.payment_status, b.status = "paid", "cancelled"
        db.commit()
    assert join(tc, bid).status_code == 409


def test_suspended_tutor_cannot_teach(call_server):
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = confirmed_lesson(s, tid)
    r = admin.post(f"/api/v1/admin/tutors/{tid}/review", json={"decision": "suspend", "comment": "Complaint under review"}, headers=csrf(admin))
    assert r.status_code == 200, r.text
    assert join(s, bid).status_code == 409


def test_parent_can_join_their_childs_lesson(call_server):
    admin, tc, tid = live_tutor(minors=False)
    tc.put("/api/v1/tutors/me", json=PROFILE | {"wants_to_teach_minors": True}, headers=csrf(tc))
    upload_doc(tc, "background_check", PNG, "police.png")
    approve(admin, tc.get("/api/v1/tutors/me").json(), minors=True)
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    bid = confirmed_lesson(kid, tid)
    r = join(mum, bid)
    assert r.status_code == 200, r.text
    claims = calls.read_token(r.json()["token"], SECRET)
    assert r.json()["role"] == "guardian" and json.loads(claims["metadata"]) == {"role": "guardian"}
    assert claims["sub"].startswith("guardian:")
    assert join(kid, bid).json()["role"] == "student"
    lessons = mum.get(f"/api/v1/family/children/{child['id']}/bookings").json()
    assert lessons[0]["calls_available"] is True and lessons[0]["joined"]["student"] is True
    assert join(parent_client("dad@example.com"), bid).status_code == 404  # not linked to this child


def test_backup_server(call_server, monkeypatch):
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = confirmed_lesson(s, tid)
    r = join(s, bid, backup=True)
    assert r.status_code == 503 and "can't be reached" in r.json()["detail"]
    with_backup(monkeypatch)
    assert join(s, bid).json()["has_backup"] is True
    r = join(s, bid, backup=True)
    out = r.json()
    assert (out["url"], out["server"]) == ("wss://lisan.livekit.cloud", "backup")
    assert calls.read_token(out["token"], BACKUP_SECRET)["iss"] == "APIbackup"


def test_settings_are_checked():
    ok = Settings(calls_url="wss://call.example.com", calls_api_key="k", calls_api_secret=SecretStr(SECRET))
    assert calls.config_problems(ok) == []
    assert any("together" in p for p in calls.config_problems(Settings(calls_url="wss://call.example.com")))
    assert any("wss://" in p for p in calls.config_problems(Settings(calls_url="https://x", calls_api_key="k", calls_api_secret=SecretStr(SECRET))))
    assert any("32" in p for p in calls.config_problems(Settings(calls_url="wss://x", calls_api_key="k", calls_api_secret=SecretStr("short"))))
    assert any("main call server" in p for p in calls.config_problems(
        Settings(calls_backup_url="wss://b", calls_backup_api_key="k", calls_backup_api_secret=SecretStr(SECRET))))
