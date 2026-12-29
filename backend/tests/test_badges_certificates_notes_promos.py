"""Tutor badges, certificates, private lesson notes and tutor promotions."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.exams import Attempt
from app.models.marketplace import Booking, Certificate, TutorProfile
from tests.conftest import csrf, make_client
from tests.test_exams import published_exam, team
from tests.test_family import create_child
from tests.test_marketplace import PNG, book, first_open, live_tutor, upload_doc
from tests.test_school import user


# --- badges ---------------------------------------------------------------------------------------
def test_badges_show_only_what_was_checked():
    admin, tc, tid = live_tutor()
    card = make_client().get(f"/api/v1/tutors/{tid}").json()
    assert [b["key"] for b in card["badges"]] == ["id_checked"]  # the ID was accepted when the tutor was approved
    # A qualification needs a title, and shows only once our team accepts it.
    assert upload_doc(tc, kind="qualification").status_code == 422
    r = tc.post("/api/v1/tutors/me/documents", data={"kind": "qualification", "title": "BEd Mathematics, Addis Ababa University"},
                files={"file": ("deg.png", PNG, "application/octet-stream")}, headers=csrf(tc))
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["title"].startswith("BEd")
    assert [b["key"] for b in make_client().get(f"/api/v1/tutors/{tid}").json()["badges"]] == ["id_checked"]
    waiting = admin.get("/api/v1/admin/tutors?status=documents").json()
    assert [t["id"] for t in waiting] == [tid]
    assert admin.post(f"/api/v1/admin/tutors/documents/{doc['id']}", json={"status": "accepted"}, headers=csrf(admin)).status_code == 200
    badges = make_client().get(f"/api/v1/tutors/{tid}").json()["badges"]
    assert {"key": "qualification", "label": "Qualification checked", "detail": "BEd Mathematics, Addis Ababa University"} in badges
    listed = next(c for c in make_client().get("/api/v1/tutors").json() if c["id"] == tid)
    assert listed["badges"] == badges
    # Years of experience are the tutor's own words, not a badge. A live tutor's change goes back for a check, as before.
    mine = tc.get("/api/v1/tutors/me").json()
    assert mine["badges"] == badges


# --- promotions -----------------------------------------------------------------------------------
def test_first_lesson_discount_only_once():
    _, tc, tid = live_tutor()
    assert tc.put("/api/v1/tutors/me/promotion", json={"kind": "first_discount", "percent": 7}, headers=csrf(tc)).status_code == 422
    r = tc.put("/api/v1/tutors/me/promotion", json={"kind": "first_discount", "percent": 25}, headers=csrf(tc))
    assert r.status_code == 200 and r.json()["promo_percent"] == 25
    assert make_client().get(f"/api/v1/tutors/{tid}").json()["promo"] == {"kind": "first_discount", "percent": 25}
    s = user("student@example.com")
    first = book(s, tid).json()
    assert first["price_amount"] == 300 and first["promo"] == "first_discount"  # 400 less 25 %
    times = s.get(f"/api/v1/tutors/{tid}/open-times?duration=60&days=14").json()
    second = book(s, tid, times[-1]).json()
    assert second["price_amount"] == 400 and second["promo"] is None  # already a student of this tutor
    # Someone else is still new.
    other = user("other@example.com")
    assert book(other, tid, times[-5]).json()["price_amount"] == 300


def test_trial_lesson_is_30_minutes():
    _, tc, tid = live_tutor()
    assert tc.put("/api/v1/tutors/me/promotion", json={"kind": "trial", "trial_price": 200}, headers=csrf(tc)).status_code == 422  # not less than 200
    assert tc.put("/api/v1/tutors/me/promotion", json={"kind": "trial", "trial_price": 0}, headers=csrf(tc)).status_code == 200
    s = user("student@example.com")
    hour = book(s, tid).json()
    assert hour["price_amount"] == 400 and hour["promo"] is None  # the trial is for a 30-minute lesson only
    with SessionLocal() as db:
        db.get(Booking, hour["id"]).status = "cancelled"
        db.commit()
    trial = book(s, tid, first_open(s, tid, 30), duration=30).json()
    assert trial["price_amount"] == 0 and trial["promo"] == "trial"
    tc.put("/api/v1/tutors/me/promotion", json={"kind": "none"}, headers=csrf(tc))
    with SessionLocal() as db:
        t = db.get(TutorProfile, tid)
        assert (t.promo_kind, t.promo_percent, t.trial_price) == ("none", 0, 0)
    assert make_client().get(f"/api/v1/tutors/{tid}").json()["promo"] is None


# --- private lesson notes -------------------------------------------------------------------------
def test_lesson_note_is_private():
    _, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = book(s, tid).json()["id"]
    r = s.put(f"/api/v1/bookings/{bid}/my-note", json={"text": "  Ask about common denominators.  "}, headers=csrf(s))
    assert r.status_code == 200 and r.json()["text"] == "Ask about common denominators."
    assert s.get(f"/api/v1/bookings/{bid}/my-note").json()["text"] == "Ask about common denominators."
    mine = next(b for b in s.get("/api/v1/bookings").json() if b["id"] == bid)
    assert mine["my_note"] == "Ask about common denominators."
    # The tutor never sees it, and can't open it.
    theirs = next(b for b in tc.get("/api/v1/bookings").json() if b["id"] == bid)
    assert theirs["my_note"] is None
    assert tc.get(f"/api/v1/bookings/{bid}/my-note").status_code == 404
    assert user("stranger@example.com").get(f"/api/v1/bookings/{bid}/my-note").status_code == 404
    assert s.put(f"/api/v1/bookings/{bid}/my-note", json={"text": "x" * 4001}, headers=csrf(s)).status_code == 422
    # Emptying it removes it.
    assert s.put(f"/api/v1/bookings/{bid}/my-note", json={"text": "  "}, headers=csrf(s)).json()["text"] == ""
    assert s.get(f"/api/v1/bookings/{bid}/my-note").json() == {"text": "", "updated_at": None}


def test_parent_keeps_own_note_on_child_lesson():
    _, tc, tid = live_tutor(minors=True)
    mum = user("mum@example.com", "parent")
    kid = create_child(mum)
    from tests.test_family import child_login

    k = child_login()
    bid = book(k, tid).json()["id"]
    assert mum.put(f"/api/v1/bookings/{bid}/my-note", json={"text": "Check her homework after."}, headers=csrf(mum)).status_code == 200
    assert k.get(f"/api/v1/bookings/{bid}/my-note").json()["text"] == ""  # each person has their own note
    seen = mum.get(f"/api/v1/family/children/{kid['id']}/bookings").json()
    assert next(b for b in seen if b["id"] == bid)["my_note"] == "Check her homework after."


# --- certificates ---------------------------------------------------------------------------------
def _passed(student_email, score=4):
    admin, author, reviewer, gs = team()
    aid, _ = published_exam(admin, author, reviewer, gs, kind="mock_exam")
    s = user(student_email)
    with SessionLocal() as db:
        from app.models.user import User

        uid = db.scalar(select(User.id).where(User.email == student_email))
        db.add(Attempt(user_id=uid, mode="assessment", assessment_id=aid, grade_subject_id=gs, title="Grade 7 Maths quiz", items=[],
                       status="submitted", started_at=utcnow() - timedelta(minutes=30), submitted_at=utcnow(), score=score, max_score=4))
        db.commit()
    return admin, s


def test_certificate_for_a_passed_mock_exam_and_public_check():
    admin, s = _passed("learner@example.com")
    certs = s.get("/api/v1/certificates/me").json()
    assert len(certs) == 1 and certs[0]["kind"] == "mock_exam" and certs[0]["detail"].endswith("100%")
    assert s.get("/api/v1/certificates/me").json() == certs  # recorded once
    code = certs[0]["code"]
    anon = make_client()
    chk = anon.get(f"/api/v1/certificates/check/{code.lower()}").json()
    assert chk["valid"] is True and " " not in chk["first_name"]  # first name only
    assert anon.get("/api/v1/certificates/check/AAAA-BBBB-CCCC").status_code == 404
    assert s.post(f"/api/v1/admin/certificates/{code}/revoke", json={"reason": "Not real"}, headers=csrf(s)).status_code == 403
    r = admin.post(f"/api/v1/admin/certificates/{code}/revoke", json={"reason": "The result was not real."}, headers=csrf(admin))
    assert r.status_code == 200 and r.json()["revoked"] is True
    assert anon.get(f"/api/v1/certificates/check/{code}").json()["valid"] is False


def test_no_certificate_below_the_pass_mark():
    _, s = _passed("learner@example.com", score=2)  # 50 % < 60 %
    assert s.get("/api/v1/certificates/me").json() == []
    with SessionLocal() as db:
        assert db.scalar(select(Certificate.id)) is None


def test_streak_certificate(monkeypatch):
    from app.reports import certificates as certs

    class A:
        longest_streak = 31

    monkeypatch.setattr(certs, "achievements", lambda db, uid: A())
    s = user("learner@example.com")
    got = s.get("/api/v1/certificates/me").json()
    assert [(c["kind"], c["streak_days"]) for c in got] == [("streak", 30)]
