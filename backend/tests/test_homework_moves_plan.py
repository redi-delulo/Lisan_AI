"""Homework from tutors, moving lessons, the tutor-didn't-come rule, earnings by month and study plans."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.exams import Attempt
from app.models.marketplace import Booking, LessonJoin, StudyPlan
from app.models.payments import Payment
from app.models.user import Profile, User
from tests.conftest import csrf
from tests.test_exams import approved_question
from tests.test_family import child_login, create_child, parent_client
from tests.test_calls import confirmed_lesson
from tests.test_lesson_reports import ended, notices_for
from tests.test_marketplace import PNG, PROFILE, approve, live_tutor, upload_doc
from tests.test_payments import accepted_lesson, chapa, pay, signed  # noqa: F401 — the fixture
from tests.test_school import published_book, user


def iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def homework(c, bid, title="Fractions page 12", days=3):
    return c.post(f"/api/v1/bookings/{bid}/homework", json={"title": title, "instructions": "Do questions 1 to 5.", "due_at": iso(utcnow() + timedelta(days=days))},
                  headers=csrf(c))


def hand_in(c, hid, text="My answers: 1/2, 3/4", file=None):
    files = {"file": file} if file else None
    return c.put(f"/api/v1/homework/{hid}/submission", data={"text": text}, files=files, headers=csrf(c))


# --- homework ------------------------------------------------------------------------------------
def test_homework_set_handed_in_and_marked(chapa):  # noqa: F811
    admin, tc, s, bid = accepted_lesson()
    assert homework(tc, bid).status_code == 409  # not paid yet
    pay(chapa, s, bid)
    assert tc.post(f"/api/v1/bookings/{bid}/homework", json={"title": "Late", "due_at": iso(utcnow() - timedelta(hours=1))}, headers=csrf(tc)).status_code == 422
    assert homework(tc, bid, days=90).status_code == 422
    assert homework(s, bid).status_code == 403  # students don't set homework
    r = homework(tc, bid)
    assert r.status_code == 201, r.text
    hid = r.json()["id"]
    assert notices_for("student@example.com").count("tutor_homework.new") == 1
    mine = s.get("/api/v1/homework").json()
    assert [h["title"] for h in mine] == ["Fractions page 12"] and mine[0]["can_submit"] and mine[0]["mine"] is None
    assert hand_in(s, hid, text="  ").status_code == 422  # nothing to hand in
    assert hand_in(s, hid, file=("notes.txt", b"plain text", "text/plain")).status_code == 422  # only PDF, Word, JPG or PNG
    r = hand_in(s, hid, file=("answers.png", PNG, "image/png"))
    assert r.status_code == 200, r.text
    assert r.json()["mine"]["file_name"] == "answers.png" and not r.json()["mine"]["late"]
    assert notices_for("tutor@example.com").count("tutor_homework.submitted") == 1
    assert hand_in(s, hid, text="Changed my answer").status_code == 200  # can change until marked
    assert notices_for("tutor@example.com").count("tutor_homework.submitted") == 1  # told once
    other = user("other@example.com")
    assert hand_in(other, hid).status_code == 404
    seen = tc.get(f"/api/v1/bookings/{bid}/homework").json()[0]
    sub = seen["submissions"][0]
    assert sub["text"] == "Changed my answer" and sub["file_name"] == "answers.png" and seen["seats"] == 1
    assert tc.get(f"/api/v1/homework-submissions/{sub['id']}/file").content == PNG
    assert other.get(f"/api/v1/homework-submissions/{sub['id']}/file").status_code == 404
    assert tc.delete(f"/api/v1/homework/{hid}", headers=csrf(tc)).status_code == 409  # handed in: stays
    assert tc.post(f"/api/v1/homework/{hid}/submissions/{sub['id']}/mark", json={}, headers=csrf(tc)).status_code == 422
    r = tc.post(f"/api/v1/homework/{hid}/submissions/{sub['id']}/mark", json={"score": 85, "feedback": "Good work. Check question 4."}, headers=csrf(tc))
    assert r.status_code == 200 and r.json()["submissions"][0]["score"] == 85
    assert tc.post(f"/api/v1/homework/{hid}/submissions/{sub['id']}/mark", json={"score": 90}, headers=csrf(tc)).status_code == 409
    assert notices_for("student@example.com").count("tutor_homework.marked") == 1
    h = s.get("/api/v1/homework").json()[0]
    assert h["mine"]["score"] == 85 and h["mine"]["feedback"].startswith("Good work") and not h["can_submit"]
    assert hand_in(s, hid).status_code == 409  # marked: closed
    second = homework(tc, bid, title="Extra").json()["id"]
    assert tc.delete(f"/api/v1/homework/{second}", headers=csrf(tc)).status_code == 204
    for k in range(4):
        assert homework(tc, bid, title=f"More {k}").status_code == 201
    assert homework(tc, bid, title="Too many").status_code == 409  # 5 a lesson
    data = s.get("/api/v1/me/export").json()
    assert data["homework_handed_in"][0]["score"] == 85


def test_childs_homework_reaches_the_parent():
    admin, tc, tid = live_tutor()
    tc.put("/api/v1/tutors/me", json=PROFILE | {"wants_to_teach_minors": True}, headers=csrf(tc))
    upload_doc(tc, "background_check", PNG, "police.png")
    approve(admin, tc.get("/api/v1/tutors/me").json(), minors=True)
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    bid = confirmed_lesson(kid, tid)
    hid = homework(tc, bid).json()["id"]
    assert notices_for("mum@example.com").count("tutor_homework.child_new") == 1
    assert hand_in(kid, hid).status_code == 200
    sub = tc.get(f"/api/v1/bookings/{bid}/homework").json()[0]["submissions"][0]
    tc.post(f"/api/v1/homework/{hid}/submissions/{sub['id']}/mark", json={"score": 70}, headers=csrf(tc))
    seen = mum.get(f"/api/v1/family/children/{child['id']}/homework").json()
    assert seen[0]["mine"]["score"] == 70 and not seen[0]["can_submit"]
    assert notices_for("mum@example.com").count("tutor_homework.child_marked") == 1
    assert hand_in(mum, hid).status_code == 404  # parents see, the child hands in


# --- moving a lesson -----------------------------------------------------------------------------
def test_lesson_moved_when_both_agree(chapa):  # noqa: F811
    admin, tc, s, bid = accepted_lesson(far=True)
    pay(chapa, s, bid)
    lesson = next(b for b in s.get("/api/v1/bookings").json() if b["id"] == bid)
    assert lesson["can_move"] and lesson["moves_left"] == 2 and lesson["free_cancel_until"]
    tid = lesson["tutor_id"]
    times = [t for t in s.get(f"/api/v1/tutors/{tid}/open-times?duration=60&days=14").json()]
    new = times[-5]
    r = s.post(f"/api/v1/bookings/{bid}/move", json={"start_at": new, "note": "School trip"}, headers=csrf(s))
    assert r.status_code == 200, r.text
    move = r.json()["move"]
    assert move["by_me"] and not r.json()["can_move"]
    assert s.post(f"/api/v1/bookings/{bid}/move", json={"start_at": times[-6]}, headers=csrf(s)).status_code == 409  # one open request
    assert notices_for("tutor@example.com").count("lesson.move_request") == 1
    assert s.post(f"/api/v1/bookings/{bid}/move/{move['id']}/accept", headers=csrf(s)).status_code == 403  # not your own
    r = tc.post(f"/api/v1/bookings/{bid}/move/{move['id']}/accept", headers=csrf(tc))
    assert r.status_code == 200, r.text
    assert r.json()["start_at"].replace("+00:00", "Z") == new and r.json()["moves_left"] == 1 and r.json()["payment_status"] == "paid"
    assert notices_for("student@example.com").count("lesson.moved") == 1
    # The tutor asks next; the student declines.
    r = tc.post(f"/api/v1/bookings/{bid}/move", json={"start_at": times[-8]}, headers=csrf(tc))
    assert r.status_code == 200, r.text
    rid = r.json()["move"]["id"]
    assert s.post(f"/api/v1/bookings/{bid}/move/{rid}/decline", headers=csrf(s)).json()["move"] is None
    assert notices_for("tutor@example.com").count("lesson.move_declined") == 1
    # A student can only pick the tutor's open times; the tutor can offer any time that is free for both.
    assert tc.put("/api/v1/tutors/me/availability", json=[{"weekday": 0, "start_minute": 600, "end_minute": 660}], headers=csrf(tc)).status_code == 200
    r = s.post(f"/api/v1/bookings/{bid}/move", json={"start_at": times[-9]}, headers=csrf(s))
    assert r.status_code == 409, r.text
    r = tc.post(f"/api/v1/bookings/{bid}/move", json={"start_at": times[-9]}, headers=csrf(tc))
    assert r.status_code == 200, r.text
    s.post(f"/api/v1/bookings/{bid}/move/{r.json()['move']['id']}/accept", headers=csrf(s))
    assert tc.put("/api/v1/tutors/me/availability", json=[{"weekday": d, "start_minute": 0, "end_minute": 1440} for d in range(7)], headers=csrf(tc)).status_code == 200
    r = s.post(f"/api/v1/bookings/{bid}/move", json={"start_at": times[-10]}, headers=csrf(s))
    assert r.status_code == 409 and "2" in r.json()["detail"]  # moved twice already


def test_no_moves_close_to_the_lesson(chapa):  # noqa: F811
    admin, tc, s, bid = accepted_lesson()
    pay(chapa, s, bid)
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.start_at = utcnow() + timedelta(hours=10)
        b.end_at = b.start_at + timedelta(hours=1)
        db.commit()
    lesson = next(b for b in s.get("/api/v1/bookings").json() if b["id"] == bid)
    assert not lesson["can_move"]
    r = s.post(f"/api/v1/bookings/{bid}/move", json={"start_at": iso(utcnow() + timedelta(days=3))}, headers=csrf(s))
    assert r.status_code == 409 and "24" in r.json()["detail"]


# --- the tutor didn't come -----------------------------------------------------------------------
def test_tutor_no_show_refunds_in_full(chapa, monkeypatch):  # noqa: F811
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "calls_url", "wss://call.example.com")
    monkeypatch.setattr(get_settings(), "calls_api_key", "APIlisan")
    from pydantic import SecretStr
    monkeypatch.setattr(get_settings(), "calls_api_secret", SecretStr("x" * 40))
    admin, tc, s, bid = accepted_lesson()
    pay(chapa, s, bid)
    assert s.post(f"/api/v1/bookings/{bid}/no-show", json={}, headers=csrf(s)).status_code == 409  # not started
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.start_at = utcnow() - timedelta(minutes=20)
        b.end_at = b.start_at + timedelta(hours=1)
        db.commit()
    assert next(b for b in s.get("/api/v1/bookings").json() if b["id"] == bid)["can_report_no_show"]
    assert tc.post(f"/api/v1/bookings/{bid}/no-show", json={}, headers=csrf(tc)).status_code == 409  # only the student side
    r = s.post(f"/api/v1/bookings/{bid}/no-show", json={"note": "Waited 20 minutes."}, headers=csrf(s))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "cancelled" and r.json()["payment_status"] == "refund_pending"
    with SessionLocal() as db:
        assert db.scalar(select(Payment.status).where(Payment.booking_id == bid)) == "refund_pending"
    assert notices_for("tutor@example.com").count("lesson.no_show") == 1
    assert tc.post(f"/api/v1/bookings/{bid}/complete", headers=csrf(tc)).status_code == 409


def test_no_show_not_allowed_when_the_tutor_came(chapa, monkeypatch):  # noqa: F811
    from pydantic import SecretStr

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "calls_url", "wss://call.example.com")
    monkeypatch.setattr(get_settings(), "calls_api_key", "APIlisan")
    monkeypatch.setattr(get_settings(), "calls_api_secret", SecretStr("x" * 40))
    admin, tc, s, bid = accepted_lesson()
    pay(chapa, s, bid)
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.start_at = utcnow() - timedelta(minutes=20)
        b.end_at = b.start_at + timedelta(hours=1)
        tutor_uid = db.scalar(select(User.id).where(User.email == "tutor@example.com"))
        db.add(LessonJoin(booking_id=bid, user_id=tutor_uid, role="tutor", server="primary"))
        db.commit()
    assert s.post(f"/api/v1/bookings/{bid}/no-show", json={}, headers=csrf(s)).status_code == 409


# --- earnings by month ---------------------------------------------------------------------------
def test_earnings_by_month_and_statement(chapa):  # noqa: F811
    admin, tc, s, bid = accepted_lesson()
    pay(chapa, s, bid)
    ended(bid)
    assert tc.post(f"/api/v1/bookings/{bid}/complete", headers=csrf(tc)).status_code == 200
    m = tc.get("/api/v1/payments/earnings/months").json()
    assert len(m["months"]) == 12
    now = m["months"][-1]
    with SessionLocal() as db:
        p = db.scalar(select(Payment).where(Payment.booking_id == bid))
        tutor_cents, paid = p.tutor_amount_cents, p.amount_cents
    assert now["lessons"] == 1 and now["earned_cents"] == tutor_cents and now["paid_cents"] == paid
    assert sum(x["earned_cents"] for x in m["months"][:-1]) == 0
    year = int(now["month"][:4])
    assert m["years"] == [year]
    r = tc.get(f"/api/v1/payments/earnings/statement?year={year}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and "attachment" in r.headers["content-disposition"]
    text = r.content.decode("utf-8-sig")
    assert "Mathematics" in text and f"{tutor_cents / 100:.2f}" in text and "Total" in text
    assert s.get("/api/v1/payments/earnings/months").status_code == 403


# --- study plan ----------------------------------------------------------------------------------
def plan_material():
    tb, chapters, author, reviewer, admin = published_book()
    gs = tb["grade_subject_id"]
    ch = chapters[0]["id"]
    for k in range(3):
        approved_question(author, reviewer, gs, chapter_id=ch, stem=f"Which number is prime? ({k})")
    return gs, ch


def test_study_plan_tasks_come_from_real_practice():
    gs, ch = plan_material()
    s = user("s@example.com")
    opts = s.get("/api/v1/study-plan/options").json()
    assert [(o["grade_subject_id"], o["chapters"]) for o in opts] == [(gs, 1)]
    assert s.get("/api/v1/study-plan").json()["plan"] is None
    exam = (date.today() + timedelta(days=30)).isoformat()
    body = {"exam_name": "Grade 8 national exam", "exam_date": exam, "grade_subject_ids": [gs], "minutes_per_day": 30, "days": "0123456", "reminder_hour": 17}
    assert s.put("/api/v1/study-plan", json=body | {"exam_date": "2020-01-01"}, headers=csrf(s)).status_code == 422
    assert s.put("/api/v1/study-plan", json=body | {"minutes_per_day": 20}, headers=csrf(s)).status_code == 422
    assert s.put("/api/v1/study-plan", json=body | {"grade_subject_ids": ["nope"]}, headers=csrf(s)).status_code == 422
    r = s.put("/api/v1/study-plan", json=body, headers=csrf(s))
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["plan"]["tasks_per_day"] == 2 and v["reminder"] == {"on": True, "hour": 17}
    assert [(t["id"], t["reason"], t["done"]) for t in v["tasks"]] == [(ch, "new", False)]  # one chapter has questions
    assert v["days_left"] in (29, 30, 31) and len(v["week"]) == 7
    # Practise it: the task is done today.
    att = s.post(f"/api/v1/exams/chapters/{ch}/practice", headers=csrf(s)).json()
    s.post(f"/api/v1/exams/attempts/{att['id']}/submit", headers=csrf(s))
    v = s.get("/api/v1/study-plan").json()
    assert v["tasks"][0]["done"] and v["pending"] == 0
    # Two days later, with a weak score, it comes back as "weak".
    with SessionLocal() as db:
        a = db.get(Attempt, att["id"])
        a.started_at = a.started_at - timedelta(days=3)
        a.submitted_at = (a.submitted_at or utcnow()) - timedelta(days=3)
        a.score = 0
        db.commit()
    v = s.get("/api/v1/study-plan").json()
    assert [(t["reason"], t["last_percent"]) for t in v["tasks"]] == [("weak", 0)]
    assert s.delete("/api/v1/study-plan", headers=csrf(s)).status_code == 204
    assert s.get("/api/v1/study-plan").json()["plan"] is None


def test_plan_reminder_counts_tasks_left():
    from app.reports.reminders import run

    gs, ch = plan_material()
    s = user("s@example.com")
    exam = (date.today() + timedelta(days=20)).isoformat()
    s.put("/api/v1/study-plan", json={"exam_name": "Final exam", "exam_date": exam, "grade_subject_ids": [gs], "minutes_per_day": 15,
                                      "days": "0123456", "reminder_hour": 12}, headers=csrf(s))
    with SessionLocal() as db:
        uid = db.scalar(select(User.id).where(User.email == "s@example.com"))
        tz = db.scalar(select(Profile.time_zone).where(Profile.user_id == uid)) or "UTC"
        from zoneinfo import ZoneInfo

        noon = datetime.now(ZoneInfo(tz)).replace(hour=12, minute=5)
        assert run(db, now=noon.astimezone(timezone.utc)) >= 1
        assert db.scalar(select(StudyPlan.exam_name).where(StudyPlan.user_id == uid)) == "Final exam"
    assert "reminder.plan" in notices_for("s@example.com")


def test_parent_sees_childs_plan():
    gs, ch = plan_material()
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    exam = (date.today() + timedelta(days=10)).isoformat()
    assert kid.put("/api/v1/study-plan", json={"exam_name": "Grade 6 exam", "exam_date": exam, "grade_subject_ids": [gs], "minutes_per_day": 15,
                                              "days": "012345"}, headers=csrf(kid)).status_code == 200
    seen = mum.get(f"/api/v1/family/children/{child['id']}/exams").json()
    assert seen["plan"]["exam_name"] == "Grade 6 exam" and seen["plan"]["days_left"] in (9, 10, 11)

