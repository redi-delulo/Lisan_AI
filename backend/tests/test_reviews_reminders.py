"""Tutor replies to reviews, the administrators' review list, lesson reminders and tutor search filters."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.marketplace import AvailabilitySlot, Booking, TutorProfile
from app.models.notice import Notice
from app.models.user import User
from app.ops import lesson_reminders
from tests.conftest import csrf
from tests.test_family import child_login, create_child, parent_client
from tests.test_lesson_reports import notices_for
from tests.test_lesson_series import book_weeks, cleared_tutor, complete
from tests.test_marketplace import PROFILE, applicant, approve, live_tutor
from tests.test_school import user


def rated(student, tid, stars=4, comment="Clear"):
    bid = book_weeks(student, tid, 1).json()["id"]
    complete(bid)
    assert student.post(f"/api/v1/bookings/{bid}/review", json={"rating": stars, "comment": comment}, headers=csrf(student)).status_code == 201
    return bid


# --- replies -------------------------------------------------------------------------------------
def test_tutor_answers_a_review_once():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    rated(s, tid)
    [mine] = tc.get("/api/v1/tutors/me/reviews").json()
    assert mine["can_reply"] and mine["reply"] is None and mine["subject"] == "Mathematics"
    assert tc.put(f"/api/v1/tutors/me/reviews/{mine['id']}/reply", json={"text": "   "}, headers=csrf(tc)).status_code == 422
    r = tc.put(f"/api/v1/tutors/me/reviews/{mine['id']}/reply", json={"text": "Thank you! See you next week."}, headers=csrf(tc))
    assert r.status_code == 200, r.text
    assert r.json()["reply"] == "Thank you! See you next week." and r.json()["can_reply"] is False
    assert tc.put(f"/api/v1/tutors/me/reviews/{mine['id']}/reply", json={"text": "Again"}, headers=csrf(tc)).status_code == 409
    page = s.get(f"/api/v1/tutors/{tid}").json()
    assert page["recent_reviews"][0]["reply"] == "Thank you! See you next week."
    assert notices_for("student@example.com").count("lesson.review_reply") == 1
    # Only the tutor of that review.
    other_tc, other = applicant(email="other@example.com")
    approve(admin, other)
    assert other_tc.put(f"/api/v1/tutors/me/reviews/{mine['id']}/reply", json={"text": "Hi"}, headers=csrf(other_tc)).status_code == 404
    assert s.get("/api/v1/tutors/me/reviews").status_code == 403


def test_reply_to_a_parents_review_goes_to_the_parent_without_contact_details():
    tc, tid = cleared_tutor()
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    bid = book_weeks(kid, tid, 1).json()["id"]
    complete(bid)
    assert mum.post(f"/api/v1/family/bookings/{bid}/review", json={"rating": 5}, headers=csrf(mum)).status_code == 201
    [mine] = tc.get("/api/v1/tutors/me/reviews").json()
    assert mine["by_parent"] and mine["student"] == ""
    r = tc.put(f"/api/v1/tutors/me/reviews/{mine['id']}/reply", json={"text": "Call me on 0911 234 567"}, headers=csrf(tc))
    assert r.status_code == 422 and "under 18" in r.json()["detail"]
    assert tc.put(f"/api/v1/tutors/me/reviews/{mine['id']}/reply", json={"text": "Thank you, Abel worked hard."}, headers=csrf(tc)).status_code == 200
    assert notices_for("mum@example.com").count("lesson.child_review_reply") == 1


def test_admins_list_hide_and_show_reviews():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    rated(s, tid, 1, "Rude")
    [rv] = admin.get("/api/v1/admin/tutors/reviews").json()
    assert rv["tutor_name"] == "Selam Ahmed" and rv["hidden"] is False and rv["reports"] == 0
    assert s.post("/api/v1/moderation/reports", json={"target_type": "review", "target_id": rv["id"], "reason": "harassment", "details": ""}, headers=csrf(s)).status_code == 201
    assert admin.get("/api/v1/admin/tutors/reviews").json()[0]["reports"] == 1
    assert admin.post(f"/api/v1/admin/tutors/reviews/{rv['id']}/hide", headers=csrf(admin)).status_code == 204
    assert admin.get("/api/v1/admin/tutors/reviews?hidden=true").json()[0]["id"] == rv["id"]
    assert s.get(f"/api/v1/tutors/{tid}").json()["reviews"] == 0
    assert tc.put(f"/api/v1/tutors/me/reviews/{rv['id']}/reply", json={"text": "Sorry"}, headers=csrf(tc)).status_code == 409  # hidden
    assert admin.post(f"/api/v1/admin/tutors/reviews/{rv['id']}/show", headers=csrf(admin)).status_code == 204
    assert s.get(f"/api/v1/tutors/{tid}").json()["reviews"] == 1
    assert s.get("/api/v1/admin/tutors/reviews").status_code == 403


# --- reminders -----------------------------------------------------------------------------------
def at(bid, minutes, status="accepted", payment="paid"):
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.status, b.payment_status = status, payment
        b.start_at = utcnow() + timedelta(minutes=minutes)
        b.end_at = b.start_at + timedelta(minutes=60)
        db.commit()


def run_reminders():
    with SessionLocal() as db:
        return lesson_reminders.send_due(db)


def test_lesson_reminders_once_an_hour_before():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    ids = [book_weeks(s, tid, 1).json()["id"]]
    for _ in range(3):
        ids.append(s.post("/api/v1/bookings", json={"tutor_id": tid, "start_at": (utcnow() + timedelta(days=3 + len(ids))).replace(hour=10, minute=0, second=0, microsecond=0).isoformat(),
                                                    "duration_minutes": 60, "subject": "Mathematics", "note": ""}, headers=csrf(s)).json()["id"])
    soon, later, unpaid, too_late = ids
    at(soon, 65)
    at(later, 120)
    at(unpaid, 65, payment="awaiting_payment")
    at(too_late, 5)
    assert run_reminders() == 1
    assert notices_for("student@example.com").count("lesson.reminder") == 1
    assert notices_for("tutor@example.com").count("lesson.tutor_reminder") == 1
    assert run_reminders() == 0  # once only
    at(later, 60)
    assert run_reminders() == 1 and notices_for("student@example.com").count("lesson.reminder") == 2


def test_childs_lesson_reminder_goes_to_the_parent():
    tc, tid = cleared_tutor()
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    bid = book_weeks(kid, tid, 1).json()["id"]
    mum.post(f"/api/v1/family/bookings/{bid}/approve", headers=csrf(mum))
    with SessionLocal() as db:
        db.get(Booking, bid).guardian_user_id = db.scalar(select(User.id).where(User.email == "mum@example.com"))
        db.commit()
    at(bid, 65)
    assert run_reminders() == 1
    assert notices_for("mum@example.com").count("lesson.child_reminder") == 1
    with SessionLocal() as db:
        kid_id = db.get(Booking, bid).student_user_id
        assert not db.scalars(select(Notice).where(Notice.user_id == kid_id, Notice.key.like("lesson.%reminder"))).all()
        tutor_notice = db.scalars(select(Notice).where(Notice.key == "lesson.tutor_reminder")).one()
        assert tutor_notice.params["student"] == "Abel"  # first name only


# --- search filters ------------------------------------------------------------------------------
def test_tutor_search_filters_and_sorting():
    admin, tc, tid = live_tutor()
    cheap_c, cheap = applicant(email="cheap@example.com")
    approve(admin, cheap)
    with SessionLocal() as db:
        db.get(TutorProfile, cheap["id"]).hourly_rate = 150
        db.commit()
    s = user("student@example.com")
    rated(s, tid, 5, "Great")
    ids = lambda **q: [t["id"] for t in s.get("/api/v1/tutors", params=q).json()]
    assert ids(sort="price_low") == [cheap["id"], tid]
    assert ids(sort="price_high") == [tid, cheap["id"]]
    assert ids(sort="rating") == [tid, cheap["id"]]  # unrated last
    assert ids(min_rating=4.5) == [tid]
    assert ids(max_rate=200) == [cheap["id"]]
    assert s.get("/api/v1/tutors", params={"sort": "nope"}).status_code == 422
    free = s.get("/api/v1/tutors", params={"free_week": "true"}).json()
    assert {t["id"] for t in free} == {tid, cheap["id"]} and all(t["next_open"] for t in free)
    # A tutor with no free time this week drops out of "free this week".
    with SessionLocal() as db:
        db.query(AvailabilitySlot).filter(AvailabilitySlot.tutor_profile_id == cheap["id"]).delete()
        db.commit()
    assert ids(free_week="true") == [tid]
