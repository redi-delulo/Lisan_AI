"""Tutor time off, favourite tutors, intro videos and lesson packages."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select

from app.core.db import SessionLocal
from app.marketplace.service import open_times
from app.models.base import utcnow
from app.models.marketplace import Booking, LessonPackage, TutorProfile
from app.models.payments import Payment
from tests.conftest import csrf
from tests.test_family import child_login, create_child, parent_client
from tests.test_lesson_reports import notices_for
from tests.test_lesson_series import cleared_tutor
from tests.test_marketplace import first_open, live_tutor
from tests.test_payments import chapa, signed  # noqa: F401 — the fixture
from tests.test_school import user

MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 2000
MOV = b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00qt  " + b"\x00" * 2000


def book(c, tid, start, **extra):
    return c.post("/api/v1/bookings", json={"tutor_id": tid, "start_at": start, "duration_minutes": 60, "subject": "Mathematics", "note": ""} | extra,
                  headers=csrf(c))


# --- time off ------------------------------------------------------------------------------------
def test_time_off_blocks_booking_and_flags_requests():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    start = first_open(s, tid)
    day = datetime.fromisoformat(start).date()  # the tutor's time zone is UTC in tests
    later = (datetime.fromisoformat(start) + timedelta(days=3)).isoformat()
    bid = book(s, tid, later).json()["id"]
    r = tc.post("/api/v1/tutors/me/time-off", json={"first_day": (day + timedelta(days=2)).isoformat(), "last_day": (day + timedelta(days=4)).isoformat(),
                                                    "note": "Exams"}, headers=csrf(tc))
    assert r.status_code == 201, r.text
    assert r.json()["waiting_requests"] == 1 and r.json()["confirmed_lessons"] == 0
    # Those days have no open times and can't be booked.
    with SessionLocal() as db:
        t = db.get(TutorProfile, tid)
        assert not [x for x in open_times(db, t, 60, 14) if day + timedelta(days=2) <= x.date() <= day + timedelta(days=4)]
    r = book(s, tid, (datetime.fromisoformat(start) + timedelta(days=2)).isoformat())
    assert r.status_code == 409 and "not available" in r.json()["detail"]
    # The waiting request is flagged for the tutor.
    mine = next(b for b in tc.get("/api/v1/bookings").json() if b["id"] == bid)
    assert mine["on_time_off"] is True
    assert next(b for b in s.get("/api/v1/bookings").json() if b["id"] == bid)["on_time_off"] is False  # only the tutor sees it
    # Checks.
    bad = [({"first_day": day.isoformat(), "last_day": (day - timedelta(days=1)).isoformat()}, 422),
           ({"first_day": (day - timedelta(days=5)).isoformat(), "last_day": day.isoformat()}, 422),
           ({"first_day": day.isoformat(), "last_day": (day + timedelta(days=100)).isoformat()}, 422),
           ({"first_day": (day + timedelta(days=3)).isoformat(), "last_day": (day + timedelta(days=6)).isoformat()}, 409)]
    for body, code in bad:
        assert tc.post("/api/v1/tutors/me/time-off", json=body, headers=csrf(tc)).status_code == code, body
    [off] = tc.get("/api/v1/tutors/me/time-off").json()
    assert off["note"] == "Exams"
    assert tc.delete(f"/api/v1/tutors/me/time-off/{off['id']}", headers=csrf(tc)).status_code == 204
    assert book(s, tid, (datetime.fromisoformat(start) + timedelta(days=2)).isoformat()).status_code == 201
    assert s.post("/api/v1/tutors/me/time-off", json={"first_day": day.isoformat(), "last_day": day.isoformat()}, headers=csrf(s)).status_code == 404  # no tutor profile


# --- favourites ----------------------------------------------------------------------------------
def test_favourites_and_new_times_notice():
    admin, tc, tid = live_tutor(slots=[{"weekday": 0, "start_minute": 600, "end_minute": 720}])
    s = user("student@example.com")
    assert s.put(f"/api/v1/tutors/{tid}/favourite", headers=csrf(s)).status_code == 204
    assert s.put(f"/api/v1/tutors/{tid}/favourite", headers=csrf(s)).status_code == 204  # twice is fine
    [fav] = s.get("/api/v1/tutors/favourites").json()
    assert fav["id"] == tid and fav["favourite"] is True
    assert s.get(f"/api/v1/tutors/{tid}").json()["favourite"] is True
    assert {t["id"]: t["favourite"] for t in s.get("/api/v1/tutors").json()} == {tid: True}
    assert tc.put(f"/api/v1/tutors/{tid}/favourite", headers=csrf(tc)).status_code == 422  # not yourself
    # New weekly time → one notice; more changes the same day → none.
    more = [{"weekday": 0, "start_minute": 600, "end_minute": 720}, {"weekday": 2, "start_minute": 600, "end_minute": 720}]
    tc.put("/api/v1/tutors/me/availability", json=more, headers=csrf(tc))
    assert notices_for("student@example.com").count("tutor.new_times") == 1
    tc.put("/api/v1/tutors/me/availability", json=more + [{"weekday": 4, "start_minute": 600, "end_minute": 720}], headers=csrf(tc))
    assert notices_for("student@example.com").count("tutor.new_times") == 1
    # Removing time never announces.
    with SessionLocal() as db:
        db.get(TutorProfile, tid).times_announced_at = None
        db.commit()
    tc.put("/api/v1/tutors/me/availability", json=more[:1], headers=csrf(tc))
    assert notices_for("student@example.com").count("tutor.new_times") == 1
    assert s.delete(f"/api/v1/tutors/{tid}/favourite", headers=csrf(s)).status_code == 204
    assert s.get("/api/v1/tutors/favourites").json() == []


# --- intro video ---------------------------------------------------------------------------------
def test_intro_video_needs_approval_and_supports_ranges():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    up = lambda data, name="intro.mp4": tc.post("/api/v1/tutors/me/video", files={"file": (name, data, "video/mp4")}, headers=csrf(tc))
    assert up(MOV, "intro.mov").status_code == 422
    assert up(b"not a video at all" * 10).status_code == 422
    assert up(MP4).status_code == 201
    assert tc.get("/api/v1/tutors/me").json()["video_status"] == "pending"
    assert s.get(f"/api/v1/tutors/{tid}/video").status_code == 404  # not before approval
    assert s.get(f"/api/v1/tutors/{tid}").json()["has_video"] is False
    assert tc.get("/api/v1/tutors/me/video").content == MP4  # the tutor can watch it
    assert admin.get(f"/api/v1/admin/tutors/{tid}/video").status_code == 200
    r = admin.post(f"/api/v1/admin/tutors/{tid}/video", json={"decision": "reject"}, headers=csrf(admin))
    assert r.status_code == 422  # a note is needed
    admin.post(f"/api/v1/admin/tutors/{tid}/video", json={"decision": "reject", "note": "Please show your face."}, headers=csrf(admin))
    me = tc.get("/api/v1/tutors/me").json()
    assert me["video_status"] == "rejected" and me["video_note"] == "Please show your face."
    assert notices_for("tutor@example.com").count("tutor.video_rejected") == 1
    up(MP4)
    assert admin.post(f"/api/v1/admin/tutors/{tid}/video", json={"decision": "approve"}, headers=csrf(admin)).json()["video_status"] == "approved"
    assert s.get(f"/api/v1/tutors/{tid}").json()["has_video"] is True
    full = s.get(f"/api/v1/tutors/{tid}/video")
    assert full.status_code == 200 and full.content == MP4 and full.headers["content-type"] == "video/mp4"
    part = s.get(f"/api/v1/tutors/{tid}/video", headers={"Range": "bytes=10-19"})
    assert part.status_code == 206 and part.content == MP4[10:20] and part.headers["content-range"] == f"bytes 10-19/{len(MP4)}"
    assert s.get(f"/api/v1/tutors/{tid}/video", headers={"Range": "bytes=99999-"}).status_code == 416
    assert s.post("/api/v1/tutors/me/video", files={"file": ("x.mp4", MP4, "video/mp4")}, headers=csrf(s)).status_code == 404  # no tutor profile
    assert tc.delete("/api/v1/tutors/me/video", headers=csrf(tc)).status_code == 204
    assert s.get(f"/api/v1/tutors/{tid}/video").status_code == 404


# --- packages ------------------------------------------------------------------------------------
def pay_package(chapa, payer, pkid, amount):  # noqa: F811
    r = payer.post(f"/api/v1/payments/packages/{pkid}/checkout", headers=csrf(payer))
    assert r.status_code == 201, r.text
    ref = chapa.inits[-1]["tx_ref"]
    chapa.paid[ref] = ("success", amount)
    raw, headers = signed({"event": "charge.success", "tx_ref": ref, "status": "success", "amount": amount, "currency": "ETB"})
    assert payer.post("/api/v1/payments/chapa/webhook", content=raw, headers=headers).status_code == 200


def test_package_buy_book_cancel_and_refund(chapa):  # noqa: F811
    admin, tc, tid = live_tutor()  # 400 Birr an hour
    s = user("student@example.com")
    body = {"tutor_id": tid, "size": 5, "duration_minutes": 60, "subject": "Mathematics"}
    assert s.post("/api/v1/packages", json=body, headers=csrf(s)).status_code == 409  # no packages offered yet
    assert tc.put("/api/v1/tutors/me/packages", json={"discount": 12}, headers=csrf(tc)).status_code == 422
    assert tc.put("/api/v1/tutors/me/packages", json={"discount": 10}, headers=csrf(tc)).json() == {"package_discount": 10}
    assert s.get(f"/api/v1/tutors/{tid}").json()["package_discount"] == 10
    assert s.post("/api/v1/packages", json=body | {"size": 7}, headers=csrf(s)).status_code == 422
    pk = s.post("/api/v1/packages", json=body, headers=csrf(s)).json()
    assert pk["price_amount"] == 1800 and pk["status"] == "awaiting_payment" and pk["can_pay"]  # 5 × 400 − 10%
    start = first_open(s, tid)
    assert book(s, tid, start, package_id=pk["id"]).status_code == 409  # not paid yet
    pay_package(chapa, s, pk["id"], "1800.00")
    [pk] = s.get("/api/v1/packages").json()
    assert pk["status"] == "active" and pk["left"] == 5
    assert notices_for("tutor@example.com").count("payment.package_sold") == 1
    # Book 3 weekly lessons from it; wrong length is refused.
    assert book(s, tid, start, package_id=pk["id"], duration_minutes=90).status_code == 422
    r = book(s, tid, start, package_id=pk["id"], weeks=3)
    assert r.status_code == 201, r.text
    first = r.json()
    assert first["package_id"] == pk["id"] and first["price_amount"] == 360
    assert s.get("/api/v1/packages").json()[0]["left"] == 2
    assert book(s, tid, (datetime.fromisoformat(start) + timedelta(hours=3)).isoformat(), package_id=pk["id"], weeks=3).status_code == 409  # only 2 left
    # The tutor accepts: no payment needed, the lesson is confirmed.
    assert tc.post(f"/api/v1/bookings/{first['id']}/accept-series", headers=csrf(tc)).json()["done"] == 3
    lesson = next(b for b in s.get("/api/v1/bookings").json() if b["id"] == first["id"])
    assert lesson["payment_status"] == "paid" and lesson["can_pay"] is False
    # Cancelling early gives the lesson back.
    with SessionLocal() as db:
        series = db.scalars(select(Booking).where(Booking.series_id == db.get(Booking, first["id"]).series_id).order_by(Booking.start_at)).all()
        ids = [b.id for b in series]
    assert s.post(f"/api/v1/bookings/{ids[2]}/cancel", json={}, headers=csrf(s)).status_code == 200
    assert s.get("/api/v1/packages").json()[0]["left"] == 3
    # Teach one, cancel one too late: both count; the tutor earns 2 lessons' share.
    with SessionLocal() as db:
        a = db.get(Booking, ids[0])
        a.status = "completed"
        db.get(Booking, ids[1]).start_at = utcnow() + timedelta(hours=2)
        db.get(Booking, ids[1]).end_at = utcnow() + timedelta(hours=3)
        db.commit()
    assert s.post(f"/api/v1/bookings/{ids[1]}/cancel", json={}, headers=csrf(s)).status_code == 200
    assert s.get("/api/v1/packages").json()[0]["left"] == 3
    e = tc.get("/api/v1/payments/earnings").json()
    share = 180000 * 75 // 100 // 5
    assert e["available_cents"] == 2 * share and e["pending_cents"] == 0
    assert len([x for x in e["lines"] if x["tutor_amount_cents"] == share]) == 2
    # Refund the 3 unused lessons; finance sees the part amount.
    r = s.post(f"/api/v1/packages/{pk['id']}/refund", headers=csrf(s))
    assert r.status_code == 200 and r.json()["status"] == "refund_pending" and r.json()["left"] == 0
    assert s.post(f"/api/v1/packages/{pk['id']}/refund", headers=csrf(s)).status_code == 409
    fin = user("money@example.com", "finance_admin")
    [pending] = fin.get("/api/v1/finance/payments?status=refund_pending").json()
    assert pending["refund_cents"] == 3 * 36000 and "package" in pending["subject"]
    assert fin.get("/api/v1/finance/summary").json()["refunds_pending_cents"] == 3 * 36000
    assert fin.post(f"/api/v1/finance/payments/{pending['id']}/refunded", json={"reference": "RF-9"}, headers=csrf(fin)).status_code == 200
    assert s.get("/api/v1/packages").json()[0]["status"] == "refunded"
    assert tc.get("/api/v1/payments/earnings").json()["available_cents"] == 2 * share  # the tutor keeps what was taught
    with SessionLocal() as db:
        assert db.scalar(select(Payment).where(Payment.package_id == pk["id"])).status == "refunded"


def test_parent_buys_a_package_for_a_child(chapa):  # noqa: F811
    tc, tid = cleared_tutor()
    tc.put("/api/v1/tutors/me/packages", json={"discount": 20}, headers=csrf(tc))
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    body = {"tutor_id": tid, "size": 10, "duration_minutes": 30, "subject": "Mathematics"}
    assert kid.post("/api/v1/packages", json=body, headers=csrf(kid)).status_code in (403,)  # children don't buy
    pk = mum.post("/api/v1/packages", json=body | {"child_id": child["id"]}, headers=csrf(mum)).json()
    assert pk["for_child"] and pk["price_amount"] == 1600  # 10 × 200 − 20%
    pay_package(chapa, mum, pk["id"], "1600.00")
    # The child sees it and books from it (the parent still approves the lesson).
    [mine] = kid.get(f"/api/v1/packages?tutor_id={tid}").json()
    assert mine["left"] == 10 and mine["can_refund"] is False  # only the payer can ask for a refund
    r = book(kid, tid, first_open(kid, tid, 30), package_id=pk["id"], duration_minutes=30)
    assert r.status_code == 201 and r.json()["status"] == "pending_guardian"
    assert mum.get("/api/v1/packages").json()[0]["left"] == 9
    assert notices_for("mum@example.com").count("payment.package_received") == 1
    with SessionLocal() as db:
        assert db.get(LessonPackage, pk["id"]).payer_user_id != db.get(LessonPackage, pk["id"]).student_user_id
