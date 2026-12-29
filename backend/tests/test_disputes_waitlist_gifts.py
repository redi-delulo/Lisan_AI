"""Missed-lesson disputes, group waiting lists, homework reminders and gift cards."""
from __future__ import annotations

from datetime import timedelta

from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.marketplace import Booking, GroupWaitlist, LessonHomework
from app.models.payments import GiftCard, Payment
from tests.conftest import csrf
from tests.test_homework_moves_plan import homework, iso
from tests.test_lesson_reports import notices_for
from tests.test_payments import accepted_lesson, chapa, pay, signed  # noqa: F401 — the fixture
from tests.test_school import user


def calls_on(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "calls_url", "wss://call.example.com")
    monkeypatch.setattr(s, "calls_api_key", "APIlisan")
    monkeypatch.setattr(s, "calls_api_secret", SecretStr("x" * 40))


def started(bid, minutes_ago=20):
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.start_at = utcnow() - timedelta(minutes=minutes_ago)
        b.end_at = b.start_at + timedelta(hours=1)
        db.commit()


# --- disputes ------------------------------------------------------------------------------------
def _missed(chapa, monkeypatch):  # noqa: F811
    calls_on(monkeypatch)
    admin, tc, s, bid = accepted_lesson()
    pay(chapa, s, bid)
    started(bid)
    assert s.post(f"/api/v1/bookings/{bid}/no-show", json={"note": "Waited 20 minutes."}, headers=csrf(s)).status_code == 200
    return admin, tc, s, bid


def test_tutor_disputes_and_finance_decides_refund(chapa, monkeypatch):  # noqa: F811
    _, tc, s, bid = _missed(chapa, monkeypatch)
    admin = user("money@example.com", "finance_admin")
    lesson = next(b for b in tc.get("/api/v1/bookings").json() if b["id"] == bid)
    assert lesson["dispute"]["status"] == "can_dispute"
    assert tc.post(f"/api/v1/bookings/{bid}/dispute", json={"note": "short"}, headers=csrf(tc)).status_code == 422
    r = tc.post(f"/api/v1/bookings/{bid}/dispute", json={"note": "I waited in the room for 30 minutes."}, headers=csrf(tc))
    assert r.status_code == 201, r.text
    assert r.json()["dispute"]["status"] == "open"
    assert tc.post(f"/api/v1/bookings/{bid}/dispute", json={"note": "Again, I was there all along."}, headers=csrf(tc)).status_code == 409
    assert notices_for("student@example.com").count("lesson.disputed") == 1
    # Finance can't send the refund while the dispute is open.
    with SessionLocal() as db:
        pid = db.scalar(select(Payment.id).where(Payment.booking_id == bid))
    fin = admin.get("/api/v1/finance/payments").json()
    assert next(p for p in fin if p["id"] == pid)["disputed"]
    r = admin.post(f"/api/v1/finance/payments/{pid}/refunded", json={"reference": "CHAPA-R1"}, headers=csrf(admin))
    assert r.status_code == 409
    d = admin.get("/api/v1/admin/disputes").json()[0]
    assert d["status"] == "open" and d["tutor_note"].startswith("I waited") and d["student_note"].startswith("The tutor didn't come") and d["joins"] == []
    assert s.get("/api/v1/admin/disputes").status_code == 403
    r = admin.post(f"/api/v1/admin/disputes/{d['id']}/decide", json={"decision": "refund", "note": "No tutor join in the room records."}, headers=csrf(admin))
    assert r.status_code == 200 and r.json()["status"] == "refunded"
    assert admin.post(f"/api/v1/admin/disputes/{d['id']}/decide", json={"decision": "pay_tutor", "note": "x" * 5}, headers=csrf(admin)).status_code == 409
    assert admin.post(f"/api/v1/finance/payments/{pid}/refunded", json={"reference": "CHAPA-R1"}, headers=csrf(admin)).status_code == 200
    assert notices_for("tutor@example.com").count("lesson.dispute_refund") == 1


def test_dispute_decided_for_the_tutor(chapa, monkeypatch):  # noqa: F811
    _, tc, s, bid = _missed(chapa, monkeypatch)
    admin = user("money@example.com", "finance_admin")
    tc.post(f"/api/v1/bookings/{bid}/dispute", json={"note": "My internet showed me in the room."}, headers=csrf(tc))
    d = admin.get("/api/v1/admin/disputes").json()[0]
    r = admin.post(f"/api/v1/admin/disputes/{d['id']}/decide", json={"decision": "pay_tutor", "note": "The tutor was there."}, headers=csrf(admin))
    assert r.status_code == 200 and r.json()["status"] == "tutor_paid"
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        assert b.status == "completed" and b.payment_status == "paid"
        assert db.scalar(select(Payment.status).where(Payment.booking_id == bid)) == "paid"
    assert tc.get("/api/v1/payments/earnings").json()["available_cents"] > 0
    assert notices_for("student@example.com").count("lesson.dispute_tutor_paid_student") == 1


def test_no_dispute_after_72_hours(chapa, monkeypatch):  # noqa: F811
    admin, tc, s, bid = _missed(chapa, monkeypatch)
    with SessionLocal() as db:
        db.get(Booking, bid).no_show_at = utcnow() - timedelta(hours=73)
        db.commit()
    assert tc.post(f"/api/v1/bookings/{bid}/dispute", json={"note": "I was there, really, all along."}, headers=csrf(tc)).status_code == 409


# --- waiting list --------------------------------------------------------------------------------
def _full_group(tc, seats=2):
    start = (utcnow() + timedelta(days=5)).replace(hour=9, minute=0, second=0, microsecond=0)
    r = tc.post("/api/v1/tutors/me/groups", json={"title": "Fractions together", "description": "", "subject": "Mathematics", "start_at": iso(start),
                                                  "duration_minutes": 60, "seats": seats, "price_amount": 150, "audience": "adults"}, headers=csrf(tc))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_waiting_list_gets_the_freed_seat():
    from tests.test_marketplace import live_tutor

    admin, tc, tid = live_tutor()
    gid = _full_group(tc)
    a, b, c, d = (user(f"{n}@example.com") for n in ("amina", "bilal", "chala", "dawit"))
    seats = {}
    for x, name in ((a, "amina"), (b, "bilal")):
        r = x.post(f"/api/v1/groups/{gid}/join", json={}, headers=csrf(x))
        assert r.status_code == 201, r.text
        seats[name] = r.json()["booking_id"]
    assert c.post(f"/api/v1/groups/{gid}/join", json={}, headers=csrf(c)).status_code == 409  # full
    assert a.post(f"/api/v1/groups/{gid}/waitlist", headers=csrf(a)).status_code == 409  # already has a seat
    r = c.post(f"/api/v1/groups/{gid}/waitlist", headers=csrf(c))
    assert r.status_code == 200 and r.json()["my_waitlist_place"] == 1 and r.json()["waiting"] == 1
    assert d.post(f"/api/v1/groups/{gid}/waitlist", headers=csrf(d)).json()["my_waitlist_place"] == 2
    # Dawit leaves the list and joins again: he goes to the back.
    d.delete(f"/api/v1/groups/{gid}/waitlist", headers=csrf(d))
    assert d.post(f"/api/v1/groups/{gid}/waitlist", headers=csrf(d)).json()["my_waitlist_place"] == 2
    # Amina cancels: Chala gets her seat at once.
    assert a.post(f"/api/v1/bookings/{seats['amina']}/cancel", json={"reason": ""}, headers=csrf(a)).status_code == 200
    mine = c.get("/api/v1/bookings").json()
    assert [(x["group_id"], x["status"], x["payment_status"]) for x in mine] == [(gid, "accepted", "awaiting_payment")]
    assert notices_for("chala@example.com").count("group.waitlist_seat") == 1
    card = next(g for g in d.get("/api/v1/groups").json() if g["id"] == gid)
    assert card["seats_left"] == 0 and card["my_waitlist_place"] == 1
    with SessionLocal() as db:
        assert db.scalar(select(GroupWaitlist.status).where(GroupWaitlist.user_id == db.scalar(select(Booking.student_user_id).where(Booking.id == mine[0]["id"])))) == "seated"
    assert c.post(f"/api/v1/groups/{gid}/waitlist", headers=csrf(c)).status_code == 409  # has a seat now


# --- homework reminders --------------------------------------------------------------------------
def test_homework_due_tomorrow_is_reminded_once(chapa):  # noqa: F811
    from app.ops.lesson_reminders import homework_due

    admin, tc, s, bid = accepted_lesson()
    pay(chapa, s, bid)
    hid = homework(tc, bid, days=3).json()["id"]
    second = homework(tc, bid, title="Already done", days=3).json()["id"]
    s.put(f"/api/v1/homework/{second}/submission", data={"text": "done"}, headers=csrf(s))
    with SessionLocal() as db:
        for x in (hid, second):
            db.get(LessonHomework, x).due_at = utcnow() + timedelta(hours=20)
        db.commit()
        assert homework_due(db) == 1
        assert homework_due(db) == 0
    assert notices_for("student@example.com").count("tutor_homework.due_soon") == 1


# --- gifts ---------------------------------------------------------------------------------------
def buy_gift(chapa, buyer, amount=500, **kw):  # noqa: F811
    r = buyer.post("/api/v1/gifts", json={"amount_birr": amount, "recipient_name": "Hana", "recipient_email": "hana@example.com", "message": "Happy birthday!"} | kw,
                   headers=csrf(buyer))
    assert r.status_code == 201, r.text
    ref = chapa.inits[-1]["tx_ref"]
    chapa.paid[ref] = ("success", f"{amount}.00")
    raw, headers = signed({"event": "charge.success", "tx_ref": ref, "status": "success", "amount": f"{amount}.00", "currency": "ETB"})
    assert buyer.post("/api/v1/payments/chapa/webhook", content=raw, headers=headers).status_code == 200
    return r.json()


def test_gift_bought_claimed_and_pays_a_lesson(chapa):  # noqa: F811
    buyer = user("mum@example.com")
    assert buyer.post("/api/v1/gifts", json={"amount_birr": 55, "recipient_name": "Hana"}, headers=csrf(buyer)).status_code == 422  # steps of 50
    assert buyer.post("/api/v1/gifts", json={"amount_birr": 100, "recipient_name": "Hana", "message": "Call 0911 223344"}, headers=csrf(buyer)).status_code == 422
    buy_gift(chapa, buyer, 500)
    bought = buyer.get("/api/v1/gifts").json()["bought"][0]
    code = bought["code"]
    assert code.startswith("GIFT-") and bought["status"] == "active" and not bought["claimed"]
    assert "payment.gift" in notices_for("mum@example.com")
    admin, tc, s, bid = accepted_lesson(far=True)
    assert s.post(f"/api/v1/payments/bookings/{bid}/checkout", json={"gift_code": code}, headers=csrf(s)).status_code == 404  # not claimed
    r = s.post("/api/v1/gifts/claim", json={"code": code.lower()}, headers=csrf(s))
    assert r.status_code == 200 and r.json()["balance_cents"] == 50000
    other = user("other@example.com")
    assert other.post("/api/v1/gifts/claim", json={"code": code}, headers=csrf(other)).status_code == 409  # someone already claimed it
    # The lesson costs 400 Birr: the gift pays it all, no Chapa payment.
    before = len(chapa.inits)
    r = s.post(f"/api/v1/payments/bookings/{bid}/checkout", json={"gift_code": code}, headers=csrf(s))
    assert r.status_code == 201 and r.json()["status"] == "paid" and r.json()["gift_cents"] == 40000 and r.json()["amount_cents"] == 0
    assert len(chapa.inits) == before
    assert next(b for b in s.get("/api/v1/bookings").json() if b["id"] == bid)["payment_status"] == "paid"
    assert s.get("/api/v1/gifts").json()["balance_cents"] == 10000
    # The tutor still gets 75 % of the full price.
    with SessionLocal() as db:
        p = db.scalar(select(Payment).where(Payment.booking_id == bid))
        assert p.tutor_amount_cents == 30000 and p.platform_fee_cents == 10000
    # Cancelling in time puts the gift money back on the card at once.
    assert s.post(f"/api/v1/bookings/{bid}/cancel", json={"reason": ""}, headers=csrf(s)).status_code == 200
    assert s.get("/api/v1/gifts").json()["balance_cents"] == 50000
    with SessionLocal() as db:
        assert db.scalar(select(Payment.status).where(Payment.booking_id == bid)) == "refunded"


def test_gift_pays_part_and_chapa_the_rest(chapa):  # noqa: F811
    buyer = user("mum@example.com")
    buy_gift(chapa, buyer, 100)
    code = buyer.get("/api/v1/gifts").json()["bought"][0]["code"]
    admin, tc, s, bid = accepted_lesson()
    s.post("/api/v1/gifts/claim", json={"code": code}, headers=csrf(s))
    r = s.post(f"/api/v1/payments/bookings/{bid}/checkout", json={"gift_code": code}, headers=csrf(s))
    assert r.status_code == 201 and r.json()["status"] == "initiated" and r.json()["gift_cents"] == 10000 and r.json()["amount_cents"] == 30000
    assert chapa.inits[-1]["amount"] in ("300.00", "300", 300, 300.0)
    assert s.get("/api/v1/gifts").json()["balance_cents"] == 0  # held while paying
    ref = chapa.inits[-1]["tx_ref"]
    chapa.paid[ref] = ("success", "300.00")
    raw, headers = signed({"event": "charge.success", "tx_ref": ref, "status": "success", "amount": "300.00", "currency": "ETB"})
    s.post("/api/v1/payments/chapa/webhook", content=raw, headers=headers)
    assert next(b for b in s.get("/api/v1/bookings").json() if b["id"] == bid)["payment_status"] == "paid"
    with SessionLocal() as db:
        card = db.scalar(select(GiftCard).where(GiftCard.code == code))
        from app.payments.gifts import balance

        assert balance(db, card) == 0


def test_children_cannot_buy_or_claim_gifts():
    from tests.test_family import child_login, create_child, parent_client

    mum = parent_client()
    create_child(mum)
    kid = child_login()
    assert kid.post("/api/v1/gifts", json={"amount_birr": 100, "recipient_name": "Hana"}, headers=csrf(kid)).status_code == 403
    assert kid.post("/api/v1/gifts/claim", json={"code": "GIFT-ABCDEFGHJK"}, headers=csrf(kid)).status_code == 403
