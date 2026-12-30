"""Word review cards (spaced repetition), data saver setting, monthly tutor reports."""
from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.ai import AIPracticeItem
from app.models.base import as_utc, utcnow
from app.models.marketplace import Booking, TutorMonthlyReport
from app.models.notice import Notice
from app.models.reviews import ReviewCard
from app.models.siltigna import ContentSource, SiltignaEntry
from app.models.user import User
from app.reviews.scheduler import State, next_state
from tests.conftest import csrf, make_client
from tests.test_family import child_login, create_child
from tests.test_marketplace import book, live_tutor
from tests.test_school import user
from tests.test_siltigna import import_fixture, publish_all


# --- the scheduler ----------------------------------------------------------------------------
def test_sm2_intervals():
    s = State(2.5, 0, 0, 0)
    s = next_state(s, "good")
    assert (s.interval_days, s.reps) == (1.0, 1)
    s = next_state(s, "good")
    assert s.interval_days == 3.0
    s = next_state(s, "good")
    assert s.interval_days == 7.5 and s.ease == 2.5
    s = next_state(s, "again")
    assert (s.interval_days, s.reps, s.lapses) == (0.0, 0, 1) and s.ease == 2.3
    assert next_state(State(1.3, 0, 0, 2), "again").ease == 1.3  # never below 1.3
    e = next_state(State(2.5, 0, 0, 0), "easy")
    assert e.interval_days == 4.0 and e.ease == 2.65
    h = next_state(State(2.5, 10, 3, 0), "hard")
    assert h.interval_days == 12.0 and h.ease == 2.35
    assert next_state(State(2.5, 300, 9, 0), "good").interval_days == 365.0


def _uid(email):
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.email == email))


# --- review cards ------------------------------------------------------------------------------
def test_save_review_and_schedule_words():
    s = user("learner@example.com")
    uid = _uid("learner@example.com")
    with SessionLocal() as db:
        item = AIPracticeItem(user_id=uid, kind="vocabulary", language="en", level="beginner", provider="test", model="m",
                              payload={"words": [{"word": "harvest", "meaning": "gathering crops", "example": "The harvest was good."}]})
        db.add(item)
        db.commit()
        item_id = item.id
    r = s.post("/api/v1/reviews/cards", json={"source": "vocabulary", "item_id": item_id, "word": "Harvest"}, headers=csrf(s))
    assert r.status_code == 201, r.text
    card = r.json()
    assert card["front"] == "harvest" and card["back"] == "gathering crops"
    # Saving the same word again keeps the one card.
    assert s.post("/api/v1/reviews/cards", json={"source": "vocabulary", "item_id": item_id, "word": "harvest"}, headers=csrf(s)).json()["id"] == card["id"]
    own = s.post("/api/v1/reviews/cards", json={"source": "own", "language": "ar", "front": "كتاب", "back": "book"}, headers=csrf(s)).json()
    assert s.post("/api/v1/reviews/cards", json={"source": "own", "language": "ar", "front": " "}, headers=csrf(s)).status_code == 422
    assert s.get("/api/v1/reviews/summary").json() == {"due": 2, "total": 2, "learned": 0}
    assert [c["front"] for c in s.get("/api/v1/reviews/due").json()] == ["harvest", "كتاب"]
    g = s.post(f"/api/v1/reviews/cards/{card['id']}/grade", json={"grade": "good"}, headers=csrf(s)).json()
    assert g["interval_days"] == 1.0
    s.post(f"/api/v1/reviews/cards/{own['id']}/grade", json={"grade": "again"}, headers=csrf(s))
    assert s.get("/api/v1/reviews/summary").json()["due"] == 0  # "again" comes back in 10 minutes
    with SessionLocal() as db:
        c = db.get(ReviewCard, own["id"])
        assert timedelta(minutes=9) < (as_utc(c.due_at) - utcnow()) <= timedelta(minutes=10)
        db.get(ReviewCard, card["id"]).interval_days = 30
        db.commit()
    assert s.get("/api/v1/reviews/summary").json()["learned"] == 1
    assert [c["front"] for c in s.get("/api/v1/reviews/cards?q=book").json()] == ["كتاب"]
    # Cards are private.
    other = user("other@example.com")
    assert other.post(f"/api/v1/reviews/cards/{card['id']}/grade", json={"grade": "good"}, headers=csrf(other)).status_code == 404
    assert other.post("/api/v1/reviews/cards", json={"source": "vocabulary", "item_id": item_id, "word": "harvest"}, headers=csrf(other)).status_code == 404
    assert other.get("/api/v1/reviews/cards").json() == []
    assert s.delete(f"/api/v1/reviews/cards/{own['id']}", headers=csrf(s)).status_code == 204
    assert s.get("/api/v1/reviews/summary").json()["total"] == 1


@pytest.fixture
def silt():
    import_fixture()
    yield
    with SessionLocal() as db:
        db.query(ReviewCard).delete()
        db.query(SiltignaEntry).delete()
        db.query(ContentSource).delete()
        db.commit()


def test_only_reviewed_siltigna_words_can_be_saved(silt):
    k = user("kid@example.com")
    with SessionLocal() as db:
        eid = db.scalar(select(SiltignaEntry.id).where(SiltignaEntry.entry_type == "word"))
    assert k.post("/api/v1/reviews/cards", json={"source": "siltigna", "entry_id": eid}, headers=csrf(k)).status_code == 404
    publish_all()
    r = k.post("/api/v1/reviews/cards", json={"source": "siltigna", "entry_id": eid}, headers=csrf(k))
    assert r.status_code == 201 and r.json()["language"] == "silt"


# --- data saver ---------------------------------------------------------------------------------
def test_data_saver_setting():
    s = user("learner@example.com")
    assert s.get("/api/v1/auth/me").json()["user"]["profile"]["data_saver"] is None  # not chosen yet
    r = s.patch("/api/v1/me/profile", json={"data_saver": True}, headers=csrf(s))
    assert r.status_code == 200 and r.json()["profile"]["data_saver"] is True
    assert s.patch("/api/v1/me/profile", json={"data_saver": False}, headers=csrf(s)).json()["profile"]["data_saver"] is False


# --- monthly reports ----------------------------------------------------------------------------
def _completed_last_month(tid, student_email, s):
    from app.api.monthly_reports import _bounds, previous_month

    b = book(s, tid).json()
    start, _ = _bounds(previous_month())
    with SessionLocal() as db:
        row = db.get(Booking, b["id"])
        row.status, row.start_at, row.end_at = "completed", start + timedelta(days=3), start + timedelta(days=3, hours=1)
        db.commit()
    return b["id"]


def test_tutor_writes_monthly_report_and_student_reads_it():
    from app.api.monthly_reports import previous_month

    _, tc, tid = live_tutor()
    s = user("student@example.com")
    _completed_last_month(tid, "student@example.com", s)
    month = previous_month()
    rows = tc.get("/api/v1/tutors/me/monthly-reports").json()
    assert len(rows) == 1 and rows[0]["lessons"] == 1 and rows[0]["report"] is None
    sid = rows[0]["student_id"]
    body = {"student_id": sid, "month": month, "progress": "Good progress with fractions and word problems this month.", "next_steps": "Practise division."}
    assert tc.put("/api/v1/tutors/me/monthly-reports", json={**body, "progress": "Call me on 0911 223344 for extra help please"}, headers=csrf(tc)).status_code == 422
    assert tc.put("/api/v1/tutors/me/monthly-reports", json={**body, "month": "2020-01"}, headers=csrf(tc)).status_code == 422
    assert tc.put("/api/v1/tutors/me/monthly-reports", json={**body, "student_id": _uid("tutor@example.com")}, headers=csrf(tc)).status_code == 403
    r = tc.put("/api/v1/tutors/me/monthly-reports", json=body, headers=csrf(tc))
    assert r.status_code == 200, r.text
    mine = s.get("/api/v1/bookings/monthly-reports").json()
    assert len(mine) == 1 and mine[0]["progress"].startswith("Good progress") and mine[0]["lessons"] == 1
    # Changing it doesn't tell the student again.
    tc.put("/api/v1/tutors/me/monthly-reports", json={**body, "next_steps": "Practise long division."}, headers=csrf(tc))
    with SessionLocal() as db:
        assert len(db.scalars(select(Notice).where(Notice.user_id == _uid("student@example.com"), Notice.key == "tutor_report.new")).all()) == 1
        assert db.scalar(select(TutorMonthlyReport.next_steps)) == "Practise long division."
    assert user("stranger@example.com").get("/api/v1/bookings/monthly-reports").json() == []


def test_parent_reads_child_report_and_tutors_get_one_reminder():
    from app.api.monthly_reports import previous_month, remind_tutors

    _, tc, tid = live_tutor(minors=True)
    mum = user("mum@example.com", "parent")
    kid = create_child(mum)
    k = child_login()
    _completed_last_month(tid, None, k)
    now = utcnow().replace(day=2)
    with SessionLocal() as db:
        assert remind_tutors(db, now) == 1
        assert remind_tutors(db, now) == 0  # once a month
        assert remind_tutors(db, now.replace(day=10)) == 0
    tc.put("/api/v1/tutors/me/monthly-reports", json={"student_id": kid["id"], "month": previous_month(),
                                                      "progress": "Reads short stories aloud with confidence now."}, headers=csrf(tc))
    seen = mum.get(f"/api/v1/family/children/{kid['id']}/monthly-reports").json()
    assert len(seen) == 1 and seen[0]["student_name"] == "Abel"
    with SessionLocal() as db:
        assert db.scalar(select(Notice.key).where(Notice.user_id == _uid("mum@example.com"), Notice.key == "tutor_report.child_new")) is not None
    assert user("stranger@example.com").get(f"/api/v1/family/children/{kid['id']}/monthly-reports").status_code in (403, 404)
