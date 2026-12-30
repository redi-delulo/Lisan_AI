"""Teacher marketplace: applying, documents, verification, listing, availability, bookings,
guardian approval for children, meeting links, completion, reviews and suspension."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.marketplace import Booking
from app.models.audit import AuditLog
from tests.conftest import csrf, make_client
from tests.test_family import child_login, create_child, parent_client
from tests.test_school import user

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
PROFILE = {
    "headline": "Maths and physics tutor for Grades 7–12",
    "bio": "I taught mathematics at a secondary school in Addis Ababa for eight years and enjoy patient, step-by-step lessons.",
    "subjects": ["Mathematics", "Physics"], "languages": ["en", "am"], "grades": [7, 8, 9], "hourly_rate": 400,
    "time_zone": "UTC", "date_of_birth": "1990-05-01", "wants_to_teach_minors": False,
}
ALL_WEEK = [{"weekday": d, "start_minute": 0, "end_minute": 1440} for d in range(7)]


def upload_doc(c, kind="id_document", data=PNG, name="id.png"):
    return c.post("/api/v1/tutors/me/documents", data={"kind": kind}, files={"file": (name, data, "application/octet-stream")}, headers=csrf(c))


def applicant(email="tutor@example.com", minors=False, slots=None):
    c = user(email)
    assert c.put("/api/v1/tutors/me", json=PROFILE | {"wants_to_teach_minors": minors}, headers=csrf(c)).status_code == 200
    assert upload_doc(c).status_code == 201
    if minors:
        assert upload_doc(c, "background_check", PNG, "police.png").status_code == 201
    assert c.put("/api/v1/tutors/me/availability", json=slots or ALL_WEEK, headers=csrf(c)).status_code == 200
    r = c.post("/api/v1/tutors/me/submit", headers=csrf(c))
    assert r.json()["status"] == "submitted", r.text
    return c, r.json()


def approve(admin, profile, minors=False):
    for d in profile["documents"]:
        assert admin.post(f"/api/v1/admin/tutors/documents/{d['id']}", json={"status": "accepted"}, headers=csrf(admin)).status_code == 200
    r = admin.post(f"/api/v1/admin/tutors/{profile['id']}/review", json={"decision": "approve", "minors_cleared": minors}, headers=csrf(admin))
    assert r.status_code == 200, r.text
    return r.json()


def live_tutor(minors=False, slots=None):
    admin = user("admin@example.com", "platform_admin")
    tc, prof = applicant(minors=minors, slots=slots)
    approve(admin, prof, minors)
    return admin, tc, prof["id"]


def first_open(c, tutor_id, duration=60) -> str:
    times = c.get(f"/api/v1/tutors/{tutor_id}/open-times?duration={duration}").json()
    assert times, "no open times"
    return times[0]


def book(c, tutor_id, start=None, subject="Mathematics", duration=60):
    return c.post("/api/v1/bookings", json={"tutor_id": tutor_id, "start_at": start or first_open(c, tutor_id, duration), "duration_minutes": duration,
                                            "subject": subject, "note": "Fractions please"}, headers=csrf(c))


# --- applying ----------------------------------------------------------------------------------
def test_application_rules():
    c = user("young@example.com")
    r = c.put("/api/v1/tutors/me", json=PROFILE | {"date_of_birth": (utcnow().date() - timedelta(days=365 * 17)).isoformat()}, headers=csrf(c))
    assert r.status_code == 403 and "18" in r.json()["detail"]
    assert c.put("/api/v1/tutors/me", json=PROFILE | {"time_zone": "Mars/Base"}, headers=csrf(c)).status_code == 422
    assert c.put("/api/v1/tutors/me", json=PROFILE | {"languages": ["xx"]}, headers=csrf(c)).status_code == 422
    assert c.put("/api/v1/tutors/me", json=PROFILE, headers=csrf(c)).json()["status"] == "draft"
    assert c.post("/api/v1/tutors/me/submit", headers=csrf(c)).status_code == 409  # no ID yet
    assert upload_doc(c, data=b"plain text pretending", name="id.txt").status_code == 422  # text not allowed for documents
    assert upload_doc(c, data=b"MZ\x90\x00" + b"\x00" * 50, name="id.png").status_code == 422
    assert upload_doc(c).status_code == 201
    assert c.post("/api/v1/tutors/me/submit", headers=csrf(c)).status_code == 409  # no availability yet
    bad = [{"weekday": 0, "start_minute": 600, "end_minute": 720}, {"weekday": 0, "start_minute": 700, "end_minute": 800}]
    assert c.put("/api/v1/tutors/me/availability", json=bad, headers=csrf(c)).status_code == 422  # overlap
    c.put("/api/v1/tutors/me/availability", json=ALL_WEEK, headers=csrf(c))
    c.put("/api/v1/tutors/me", json=PROFILE | {"wants_to_teach_minors": True}, headers=csrf(c))
    r = c.post("/api/v1/tutors/me/submit", headers=csrf(c))
    assert r.status_code == 409 and "background" in r.json()["detail"]
    # Children can't apply at all.
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    assert kid.put("/api/v1/tutors/me", json=PROFILE, headers=csrf(kid)).status_code == 403


def test_verification_and_private_documents():
    admin = user("admin@example.com", "platform_admin")
    tc, prof = applicant()
    anon = make_client()
    assert anon.get("/api/v1/tutors").json() == []  # not listed before approval
    assert tc.get("/api/v1/admin/tutors").status_code == 403
    doc = prof["documents"][0]
    assert tc.get(f"/api/v1/admin/tutors/documents/{doc['id']}/file").status_code == 403
    r = admin.post(f"/api/v1/admin/tutors/{prof['id']}/review", json={"decision": "approve"}, headers=csrf(admin))
    assert r.status_code == 409 and "identity" in r.json()["detail"]  # ID not checked yet
    f = admin.get(f"/api/v1/admin/tutors/documents/{doc['id']}/file")
    assert f.status_code == 200 and f.content == PNG and f.headers["cache-control"] == "no-store"
    with SessionLocal() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "tutor.document_viewed")) is not None
    r = admin.post(f"/api/v1/admin/tutors/{prof['id']}/review", json={"decision": "approve", "minors_cleared": True}, headers=csrf(admin))
    assert r.status_code == 409  # can't clear for minors without an accepted background check
    approve(admin, prof)
    me = tc.get("/api/v1/auth/me").json()
    assert "tutor:teach" in (me.get("user") or me)["permissions"]
    cards = anon.get("/api/v1/tutors").json()
    assert [c["name"] for c in cards] == ["Selam Ahmed"] and "email" not in cards[0] and "date_of_birth" not in cards[0]
    assert anon.get("/api/v1/tutors?subject=physics&language=am&grade=8").json() and not anon.get("/api/v1/tutors?grade=12").json()
    # Editing a live profile sends it back for checking and hides it.
    assert tc.put("/api/v1/tutors/me", json=PROFILE | {"hourly_rate": 450}, headers=csrf(tc)).json()["status"] == "submitted"
    assert anon.get("/api/v1/tutors").json() == []


def test_admin_cannot_verify_self():
    admin = user("admin@example.com", "platform_admin")
    admin.put("/api/v1/tutors/me", json=PROFILE, headers=csrf(admin))
    upload_doc(admin)
    admin.put("/api/v1/tutors/me/availability", json=ALL_WEEK, headers=csrf(admin))
    prof = admin.post("/api/v1/tutors/me/submit", headers=csrf(admin)).json()
    r = admin.post(f"/api/v1/admin/tutors/{prof['id']}/review", json={"decision": "approve"}, headers=csrf(admin))
    assert r.status_code == 403


# --- booking (adults) ----------------------------------------------------------------------------
def test_adult_booking_lifecycle_and_reviews():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    start = first_open(s, tid)
    r = book(s, tid, start)
    assert r.status_code == 201, r.text
    b = r.json()
    assert (b["status"], b["price_amount"], b["currency"], b["payment_status"]) == ("requested", 400, "ETB", "not_required")
    # The slot disappears and nobody else can take it.
    assert start not in s.get(f"/api/v1/tutors/{tid}/open-times").json()
    other = user("other@example.com")
    assert book(other, tid, start).status_code == 409
    assert book(other, tid, start, subject="Chemistry").status_code == 422  # not one of the tutor's subjects
    too_soon = (utcnow() + timedelta(minutes=30)).replace(second=0, microsecond=0, minute=0).isoformat()
    assert book(other, tid, too_soon).status_code == 422
    assert book(tc, tid).status_code == 422  # can't book yourself
    # Tutor sees the request with the student's first name only.
    tb = next(x for x in tc.get("/api/v1/bookings").json() if x["role"] == "tutor")
    assert tb["student_name"] == "Selam" and tb["note"] == "Fractions please"
    assert other.post(f"/api/v1/bookings/{b['id']}/accept", headers=csrf(other)).status_code == 403  # not a tutor
    acc = tc.post(f"/api/v1/bookings/{b['id']}/accept", headers=csrf(tc)).json()
    assert (acc["status"], acc["payment_status"]) == ("accepted", "awaiting_payment")
    with SessionLocal() as db:  # payment itself is covered in test_payments.py
        db.get(Booking, b["id"]).payment_status = "paid"
        db.commit()
    assert tc.patch(f"/api/v1/bookings/{b['id']}/meeting", json={"meeting_url": "http://meet.example.com/x"}, headers=csrf(tc)).status_code == 422
    assert tc.patch(f"/api/v1/bookings/{b['id']}/meeting", json={"meeting_url": "javascript:alert(1)"}, headers=csrf(tc)).status_code == 422
    assert tc.patch(f"/api/v1/bookings/{b['id']}/meeting", json={"meeting_url": "https://meet.jit.si/lisan-abc"}, headers=csrf(tc)).status_code == 200
    mine = s.get("/api/v1/bookings").json()[0]
    assert mine["meeting_url"] == "https://meet.jit.si/lisan-abc" and mine["tutor_name"] == "Selam Ahmed"
    assert tc.post(f"/api/v1/bookings/{b['id']}/complete", headers=csrf(tc)).status_code == 409  # not finished yet
    assert s.post(f"/api/v1/bookings/{b['id']}/review", json={"rating": 5}, headers=csrf(s)).status_code == 409
    with SessionLocal() as db:
        row = db.get(Booking, b["id"])
        row.start_at, row.end_at = utcnow() - timedelta(hours=2), utcnow() - timedelta(hours=1)
        db.commit()
    assert tc.post(f"/api/v1/bookings/{b['id']}/complete", headers=csrf(tc)).json()["status"] == "completed"
    assert other.post(f"/api/v1/bookings/{b['id']}/review", json={"rating": 1}, headers=csrf(other)).status_code == 404
    r = s.post(f"/api/v1/bookings/{b['id']}/review", json={"rating": 4, "comment": "Clear and patient."}, headers=csrf(s))
    assert r.status_code == 201 and r.json()["my_review"]["rating"] == 4
    assert s.post(f"/api/v1/bookings/{b['id']}/review", json={"rating": 5}, headers=csrf(s)).status_code == 409
    detail = make_client().get(f"/api/v1/tutors/{tid}").json()
    assert (detail["rating"], detail["reviews"], detail["lessons_completed"]) == (4.0, 1, 1)
    assert detail["recent_reviews"][0]["student"] == "Selam"


def test_availability_is_respected_in_tutor_time_zone():
    # Tutor teaches Mondays 18:00–20:00 Addis Ababa time (UTC+3) = 15:00–17:00 UTC.
    admin = user("admin@example.com", "platform_admin")
    tc = user("tutor@example.com")
    tc.put("/api/v1/tutors/me", json=PROFILE | {"time_zone": "Africa/Addis_Ababa"}, headers=csrf(tc))
    upload_doc(tc)
    tc.put("/api/v1/tutors/me/availability", json=[{"weekday": 0, "start_minute": 18 * 60, "end_minute": 20 * 60}], headers=csrf(tc))
    prof = tc.post("/api/v1/tutors/me/submit", headers=csrf(tc)).json()
    approve(admin, prof)
    s = user("student@example.com")
    times = [datetime.fromisoformat(t) for t in s.get(f"/api/v1/tutors/{prof['id']}/open-times?duration=60").json()]
    assert times and all(t.weekday() == 0 and t.hour in (15, 16) for t in times) and {t.minute for t in times} <= {0, 30}
    assert not any(t.hour == 16 and t.minute == 30 for t in times)  # 16:30 + 60 min would pass 17:00
    nxt = times[0]
    assert book(s, prof["id"], (nxt + timedelta(hours=2)).isoformat()).status_code == 409  # 17:00 UTC is outside the window
    assert book(s, prof["id"], nxt.isoformat()).status_code == 201


def test_student_can_cancel_and_open_requests_are_capped():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    times = s.get(f"/api/v1/tutors/{tid}/open-times?duration=30").json()
    ids = [book(s, tid, times[i * 2], duration=30).json()["id"] for i in range(5)]
    r = book(s, tid, times[11], duration=30)
    assert r.status_code == 429 and "5 requests" in r.json()["detail"]
    assert s.post(f"/api/v1/bookings/{ids[0]}/cancel", json={"reason": "Exam moved"}, headers=csrf(s)).json()["status"] == "cancelled"
    assert book(s, tid, times[11], duration=30).status_code == 201
    eve = user("eve@example.com")
    assert eve.post(f"/api/v1/bookings/{ids[1]}/cancel", json={}, headers=csrf(eve)).status_code == 404


# --- children ----------------------------------------------------------------------------------
def test_child_bookings_need_cleared_tutor_and_guardian_approval():
    admin, tc, tid = live_tutor(minors=False)
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    assert kid.get("/api/v1/tutors").json() == []  # not cleared for under-18s → invisible to children
    assert kid.get(f"/api/v1/tutors/{tid}").status_code == 404
    # Clear the tutor for minors (needs an accepted background check).
    tc.put("/api/v1/tutors/me", json=PROFILE | {"wants_to_teach_minors": True}, headers=csrf(tc))
    upload_doc(tc, "background_check", PNG, "police.png")
    prof = tc.get("/api/v1/tutors/me").json()
    approve(admin, prof, minors=True)
    assert [c["teaches_minors"] for c in kid.get("/api/v1/tutors").json()] == [True]
    r = book(kid, tid)
    assert r.status_code == 201 and r.json()["status"] == "pending_guardian", r.text
    bid = r.json()["id"]
    # The tutor can't see or answer it until a guardian approves.
    assert all(b["id"] != bid for b in tc.get("/api/v1/bookings").json())
    assert tc.post(f"/api/v1/bookings/{bid}/accept", headers=csrf(tc)).status_code == 404
    dad = parent_client("dad@example.com")
    assert dad.post(f"/api/v1/family/bookings/{bid}/approve", headers=csrf(dad)).status_code == 404
    pending = mum.get(f"/api/v1/family/children/{child['id']}/bookings").json()
    assert pending[0]["needs_guardian"] and pending[0]["tutor_name"] == "Selam Ahmed"
    assert mum.post(f"/api/v1/family/bookings/{bid}/approve", headers=csrf(mum)).json()["status"] == "requested"
    assert tc.post(f"/api/v1/bookings/{bid}/accept", headers=csrf(tc)).json()["student_is_minor"] is True


def test_suspension_cancels_open_bookings_and_hides_tutor():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    bid = book(s, tid).json()["id"]
    assert admin.post(f"/api/v1/admin/tutors/{tid}/review", json={"decision": "suspend"}, headers=csrf(admin)).status_code == 422  # reason required
    admin.post(f"/api/v1/admin/tutors/{tid}/review", json={"decision": "suspend", "comment": "Complaint under review"}, headers=csrf(admin))
    assert s.get("/api/v1/tutors").json() == []
    assert s.get("/api/v1/bookings").json()[0]["status"] == "cancelled"
    assert tc.put("/api/v1/tutors/me", json=PROFILE, headers=csrf(tc)).status_code == 403
    assert bid
