"""Lesson reports: the tutor writes one after the lesson; the student and the parent see it; children's rules."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.marketplace import Booking
from app.models.notice import Notice
from app.models.user import User
from tests.conftest import csrf
from tests.test_calls import confirmed_lesson
from tests.test_family import child_login, create_child, parent_client
from tests.test_marketplace import PNG, PROFILE, approve, live_tutor, upload_doc
from tests.test_school import user

REPORT = {"covered": "Fractions: adding with different denominators.", "homework": "Page 42, questions 1–6.", "how_it_went": "doing_well"}


def ended(bid, days_ago=0):
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.end_at = utcnow() - timedelta(minutes=5, days=days_ago)
        b.start_at = b.end_at - timedelta(minutes=60)
        db.commit()


def report(c, bid, body=REPORT):
    return c.put(f"/api/v1/bookings/{bid}/report", json=body, headers=csrf(c))


def notices_for(email):
    with SessionLocal() as db:
        uid = db.scalar(select(User.id).where(User.email == email))
        return [n.key for n in db.scalars(select(Notice).where(Notice.user_id == uid))]


def test_tutor_writes_and_student_sees_the_report():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = confirmed_lesson(s, tid)
    lesson = next(x for x in tc.get("/api/v1/bookings").json() if x["id"] == bid)
    assert lesson["can_report"] is False and lesson["report"] is None
    r = report(tc, bid)
    assert r.status_code == 409 and "after the lesson ends" in r.json()["detail"]  # not before it ends
    ended(bid)
    assert next(x for x in tc.get("/api/v1/bookings").json() if x["id"] == bid)["can_report"] is True
    r = report(tc, bid)
    assert r.status_code == 200, r.text
    assert r.json()["report"]["covered"] == REPORT["covered"] and r.json()["report"]["how_it_went"] == "doing_well"
    mine = next(x for x in s.get("/api/v1/bookings").json() if x["id"] == bid)
    assert mine["report"]["homework"] == "Page 42, questions 1–6." and mine["can_report"] is False
    assert notices_for("student@example.com").count("lesson.report") == 1
    # The tutor can change it; no second notice.
    assert report(tc, bid, REPORT | {"homework": ""}).json()["report"]["homework"] == ""
    assert notices_for("student@example.com").count("lesson.report") == 1
    # Only this lesson's tutor; the student can't write one.
    assert report(s, bid).status_code == 403
    assert report(user("other-tutor-not-approved@example.com"), bid).status_code == 403


def test_report_window_and_checks():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = confirmed_lesson(s, tid)
    ended(bid, days_ago=8)
    assert report(tc, bid).status_code == 409  # more than 7 days after the lesson
    ended(bid)
    assert report(tc, bid, {"covered": "  ", "homework": ""}).status_code == 422
    assert report(tc, bid, REPORT | {"how_it_went": "great"}).status_code == 422
    with SessionLocal() as db:
        db.get(Booking, bid).payment_status = "awaiting_payment"
        db.commit()
    assert report(tc, bid).status_code == 409  # not for unpaid lessons
    # Adults may share a link to a resource.
    with SessionLocal() as db:
        db.get(Booking, bid).payment_status = "paid"
        db.commit()
    assert report(tc, bid, REPORT | {"homework": "Read https://example.org/fractions"}).status_code == 200


def test_childs_report_goes_to_the_parent_without_contact_details():
    admin, tc, tid = live_tutor(minors=False)
    tc.put("/api/v1/tutors/me", json=PROFILE | {"wants_to_teach_minors": True}, headers=csrf(tc))
    upload_doc(tc, "background_check", PNG, "police.png")
    approve(admin, tc.get("/api/v1/tutors/me").json(), minors=True)
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    bid = confirmed_lesson(kid, tid)
    ended(bid)
    for bad in ("Call me on 0911 234 567", "see www.example.com", "mail me: tutor@example.com"):
        r = report(tc, bid, REPORT | {"homework": bad})
        assert r.status_code == 422 and "under 18" in r.json()["detail"], bad
    assert report(tc, bid).status_code == 200
    seen = mum.get(f"/api/v1/family/children/{child['id']}/bookings").json()
    assert seen[0]["report"]["covered"] == REPORT["covered"]
    assert notices_for("mum@example.com").count("lesson.child_report") == 1
    with SessionLocal() as db:
        kid_id = db.scalar(select(Booking.student_user_id).where(Booking.id == bid))
        assert not [n for n in db.scalars(select(Notice).where(Notice.user_id == kid_id)) if n.key == "lesson.report"]  # children get no email
    assert kid.get("/api/v1/bookings").json()[0]["report"]["covered"] == REPORT["covered"]  # but see it in their lessons
