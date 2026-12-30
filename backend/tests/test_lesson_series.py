"""Weekly lessons, ratings from students and parents, and tutor lessons in the parent's week."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.base import as_utc, utcnow
from app.models.marketplace import Booking, TutorReview
from tests.conftest import csrf
from tests.test_family import child_login, create_child, parent_client
from tests.test_lesson_reports import REPORT, ended, notices_for, report
from tests.test_marketplace import PNG, PROFILE, approve, first_open, live_tutor, upload_doc
from tests.test_school import user


def book_weeks(c, tid, weeks, start=None):
    return c.post("/api/v1/bookings", json={"tutor_id": tid, "start_at": start or first_open(c, tid), "duration_minutes": 60,
                                            "subject": "Mathematics", "note": "", "weeks": weeks}, headers=csrf(c))


def series_of(bid):
    with SessionLocal() as db:
        sid = db.get(Booking, bid).series_id
        return list(db.scalars(select(Booking).where(Booking.series_id == sid).order_by(Booking.start_at)))


def cleared_tutor():
    admin, tc, tid = live_tutor(minors=False)
    tc.put("/api/v1/tutors/me", json=PROFILE | {"wants_to_teach_minors": True}, headers=csrf(tc))
    upload_doc(tc, "background_check", PNG, "police.png")
    approve(admin, tc.get("/api/v1/tutors/me").json(), minors=True)
    return tc, tid


def complete(bid, days_ago=0):
    ended(bid, days_ago)
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.status, b.payment_status = "completed", "paid"
        db.commit()


# --- weekly lessons ------------------------------------------------------------------------------
def test_weekly_series_is_booked_and_accepted_together():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    r = book_weeks(s, tid, 4)
    assert r.status_code == 201, r.text
    first = r.json()
    assert first["series_size"] == 4 and first["series_index"] == 1 and first["series_id"]
    lessons = series_of(first["id"])
    assert len(lessons) == 4 and all(x.status == "requested" for x in lessons)
    gaps = {as_utc(b.start_at) - as_utc(a.start_at) for a, b in zip(lessons, lessons[1:])}
    assert gaps == {timedelta(weeks=1)}
    assert notices_for("tutor@example.com").count("lesson.new_series") == 1  # one notice, not four
    assert next(x for x in tc.get("/api/v1/bookings").json() if x["id"] == first["id"])["series_waiting"] == 4
    # A series counts as one open request, so more requests are still possible.
    assert book_weeks(s, tid, 1, start=(datetime.fromisoformat(first["start_at"]) + timedelta(hours=2)).isoformat()).status_code == 201
    # Someone else's clash in week 3 keeps that lesson waiting.
    with SessionLocal() as db:
        other = db.get(Booking, lessons[2].id)
        db.add(Booking(student_user_id=other.student_user_id, tutor_profile_id=other.tutor_profile_id, start_at=other.start_at, end_at=other.end_at,
                       duration_minutes=60, subject="Mathematics", status="accepted", price_amount=0, currency="ETB", payment_status="not_required"))
        db.commit()
    r = tc.post(f"/api/v1/bookings/{first['id']}/accept-series", headers=csrf(tc))
    assert r.status_code == 200, r.text
    assert r.json()["done"] == 3 and r.json()["left"] == 1 and "clash" in r.json()["message"]
    assert [x.status for x in series_of(first["id"])] == ["accepted", "accepted", "requested", "accepted"]
    assert all(x.payment_status == "awaiting_payment" for x in series_of(first["id"]) if x.status == "accepted")  # each lesson paid on its own
    assert notices_for("student@example.com").count("lesson.series_accepted_pay") == 1
    # Declining the rest of the series.
    r = tc.post(f"/api/v1/bookings/{first['id']}/decline-series", json={"reason": "Busy that week"}, headers=csrf(tc))
    assert r.json()["done"] == 1 and series_of(first["id"])[2].status == "declined"
    assert tc.post(f"/api/v1/bookings/{first['id']}/decline-series", json={}, headers=csrf(tc)).status_code == 409
    # Only the tutor of the lessons.
    assert s.post(f"/api/v1/bookings/{first['id']}/accept-series", headers=csrf(s)).status_code == 403


def test_weekly_series_checks():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    assert book_weeks(s, tid, 9).status_code == 422  # at most 8 weeks
    late = (utcnow() + timedelta(days=40)).replace(hour=10, minute=0, second=0, microsecond=0)
    r = book_weeks(s, tid, 8, start=late.isoformat())
    assert r.status_code == 422 and "within the next 60 days" in r.json()["detail"]
    start = first_open(s, tid)
    assert book_weeks(s, tid, 1, start=(datetime.fromisoformat(start) + timedelta(weeks=2)).isoformat()).status_code == 201
    r = book_weeks(s, tid, 3, start=start)
    assert r.status_code == 409 and r.json()["detail"].startswith("Week 3:"), r.text
    with SessionLocal() as db:
        assert db.scalar(select(Booking.id).where(Booking.series_id.is_not(None))) is None  # nothing half-booked


def test_parent_approves_a_childs_series_at_once():
    tc, tid = cleared_tutor()
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    r = book_weeks(kid, tid, 3)
    assert r.status_code == 201 and r.json()["status"] == "pending_guardian"
    assert notices_for("mum@example.com").count("lesson.guardian_approval_series") == 1
    seen = mum.get(f"/api/v1/family/children/{child['id']}/bookings").json()
    assert {x["series_waiting"] for x in seen} == {3}
    r = mum.post(f"/api/v1/family/bookings/{r.json()['id']}/approve", json={"series": True}, headers=csrf(mum))
    assert r.status_code == 200, r.text
    assert [x.status for x in series_of(r.json()["id"])] == ["requested"] * 3
    assert notices_for("tutor@example.com").count("lesson.new_series_approved") == 1


# --- ratings -------------------------------------------------------------------------------------
def test_ratings_from_adults_and_parents():
    tc, tid = cleared_tutor()
    s = user("student@example.com")
    r = book_weeks(s, tid, 2)
    adult_bid = r.json()["id"]
    complete(adult_bid)
    assert next(x for x in s.get("/api/v1/bookings").json() if x["id"] == adult_bid)["can_review"] is True
    r = s.post(f"/api/v1/bookings/{adult_bid}/review", json={"rating": 5, "comment": "Very clear"}, headers=csrf(s))
    assert r.status_code == 201 and r.json()["my_review"]["rating"] == 5
    assert notices_for("tutor@example.com").count("lesson.new_review") == 1

    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    kid_bid = book_weeks(kid, tid, 1).json()["id"]
    complete(kid_bid)
    # The child can't rate; the parent can, from Family.
    assert next(x for x in kid.get("/api/v1/bookings").json() if x["id"] == kid_bid)["can_review"] is False
    assert kid.post(f"/api/v1/bookings/{kid_bid}/review", json={"rating": 4}, headers=csrf(kid)).status_code == 403
    mine = next(x for x in mum.get(f"/api/v1/family/children/{child['id']}/bookings").json() if x["id"] == kid_bid)
    assert mine["can_review"] is True
    dad = parent_client("dad@example.com")
    assert dad.post(f"/api/v1/family/bookings/{kid_bid}/review", json={"rating": 1}, headers=csrf(dad)).status_code == 404
    r = mum.post(f"/api/v1/family/bookings/{kid_bid}/review", json={"rating": 4, "comment": "Patient tutor"}, headers=csrf(mum))
    assert r.status_code == 201, r.text
    assert r.json()["my_review"] == {"rating": 4, "comment": "Patient tutor"} and r.json()["can_review"] is False
    assert mum.post(f"/api/v1/family/bookings/{kid_bid}/review", json={"rating": 4}, headers=csrf(mum)).status_code == 409

    page = s.get(f"/api/v1/tutors/{tid}").json()
    assert page["rating"] == 4.5 and page["reviews"] == 2
    by = {x["comment"]: x for x in page["recent_reviews"]}
    assert by["Very clear"]["student"] and not by["Very clear"]["by_parent"]
    assert by["Patient tutor"]["student"] == "" and by["Patient tutor"]["by_parent"]  # the child is never named
    # An old review written by a child (before this rule) is shown without a name too.
    with SessionLocal() as db:
        db.query(TutorReview).filter(TutorReview.booking_id == kid_bid).update({"by_guardian": False})
        db.commit()
    assert {x["student"] for x in s.get(f"/api/v1/tutors/{tid}").json()["recent_reviews"] if x["comment"] == "Patient tutor"} == {""}


def test_rating_window_closes_after_30_days():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = book_weeks(s, tid, 1).json()["id"]
    complete(bid, days_ago=31)
    assert s.get("/api/v1/bookings").json()[0]["can_review"] is False
    r = s.post(f"/api/v1/bookings/{bid}/review", json={"rating": 3}, headers=csrf(s))
    assert r.status_code == 409 and "30 days" in r.json()["detail"]


# --- the parent's week ---------------------------------------------------------------------------
def test_tutor_lessons_and_reports_in_the_parents_week():
    tc, tid = cleared_tutor()
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    bid = book_weeks(kid, tid, 1).json()["id"]
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.status, b.payment_status = "accepted", "paid"
        db.commit()
    ended(bid)
    assert report(tc, bid).status_code == 200
    with SessionLocal() as db:
        db.get(Booking, bid).status = "completed"
        db.commit()
    week = mum.get("/api/v1/family/weekly").json()["children"][0]
    [lesson] = week["tutor_lessons"]
    assert lesson["subject"] == "Mathematics" and lesson["tutor_name"] == "Selam Ahmed" and lesson["status"] == "completed"
    assert lesson["report"]["covered"] == REPORT["covered"] and lesson["can_rate"] is True and lesson["rating"] is None
    # Lessons older than the week are left out.
    ended(bid, days_ago=9)
    assert mum.get("/api/v1/family/weekly").json()["children"][0]["tutor_lessons"] == []


def test_weekly_email_lists_tutor_lessons(monkeypatch):
    from app.reports import weekly

    tc, tid = cleared_tutor()
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    bid = book_weeks(kid, tid, 1).json()["id"]
    complete(bid)
    with SessionLocal() as db:
        db.get(Booking, bid).status = "accepted"
        db.commit()
    assert report(tc, bid).status_code == 200
    complete(bid)
    sent = []
    monkeypatch.setattr(weekly, "send_email", lambda to, subject, text: sent.append(text))
    with SessionLocal() as db:
        assert weekly.run(db) == 1
    assert "Tutor lessons:" in sent[0] and "Mathematics with Selam Ahmed" in sent[0] and "Homework: Page 42" in sent[0]
    assert "How it went: Doing well" in sent[0]
