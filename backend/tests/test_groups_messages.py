"""Group lessons, messages with tutors, calendar links and discount codes."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.audit import AuditLog
from app.models.base import utcnow
from app.models.marketplace import Booking, GroupLesson
from app.models.payments import Payment
from tests.conftest import csrf
from tests.test_family import child_login, create_child, parent_client
from tests.test_lesson_reports import notices_for
from tests.test_lesson_series import cleared_tutor
from tests.test_marketplace import first_open, live_tutor
from tests.test_payments import accepted_lesson, chapa, pay, signed  # noqa: F401 — the fixture
from tests.test_school import user


def group_body(start: str, **extra) -> dict:
    return {"start_at": start, "duration_minutes": 60, "subject": "Mathematics", "title": "Fractions for Grade 7", "description": "Bring paper.",
            "seats": 2, "price_amount": 150, "audience": "adults"} | extra


def pay_seat(chapa, payer, booking_id, amount):  # noqa: F811
    return pay(chapa, payer, booking_id, amount)


def ended(group_id: str) -> None:
    with SessionLocal() as db:
        g = db.get(GroupLesson, group_id)
        g.start_at, g.end_at = utcnow() - timedelta(hours=2), utcnow() - timedelta(hours=1)
        for b in db.scalars(select(Booking).where(Booking.group_id == group_id)):
            b.start_at, b.end_at = g.start_at, g.end_at
        db.commit()


# --- group lessons -------------------------------------------------------------------------------
def test_group_lesson_join_pay_cancel(chapa):  # noqa: F811
    admin, tc, tid = live_tutor()  # 400 Birr an hour, open every day
    a, b, c = user("a@example.com"), user("b@example.com"), user("c@example.com")
    start = first_open(a, tid)
    assert tc.post("/api/v1/tutors/me/groups", json=group_body(start, price_amount=500), headers=csrf(tc)).status_code == 422  # above one-to-one
    assert tc.post("/api/v1/tutors/me/groups", json=group_body(start, audience="children"), headers=csrf(tc)).status_code == 403  # not cleared
    assert tc.post("/api/v1/tutors/me/groups", json=group_body(start, seats=7), headers=csrf(tc)).status_code == 422
    r = tc.post("/api/v1/tutors/me/groups", json=group_body(start), headers=csrf(tc))
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["seats_left"] == 2 and g["full_price"] == 400 and g["students"] == []
    # The time is taken for one-to-one lessons, and the tutor can't put two groups at once.
    assert start not in a.get(f"/api/v1/tutors/{tid}/open-times?duration=60&days=14").json()
    assert tc.post("/api/v1/tutors/me/groups", json=group_body(start), headers=csrf(tc)).status_code == 409
    # Students find it and join.
    [card] = a.get("/api/v1/groups").json()
    assert card["id"] == g["id"] and card["tutor_name"] == "Selam Ahmed" and card["my_booking_id"] is None
    assert a.get(f"/api/v1/tutors/{tid}/groups").json()[0]["id"] == g["id"]
    ja = a.post(f"/api/v1/groups/{g['id']}/join", json={}, headers=csrf(a))
    assert ja.status_code == 201 and ja.json()["status"] == "accepted" and ja.json()["payment_status"] == "awaiting_payment"
    assert a.post(f"/api/v1/groups/{g['id']}/join", json={}, headers=csrf(a)).status_code == 409  # once
    jb = b.post(f"/api/v1/groups/{g['id']}/join", json={}, headers=csrf(b)).json()
    assert c.post(f"/api/v1/groups/{g['id']}/join", json={}, headers=csrf(c)).status_code == 409  # full
    assert tc.post(f"/api/v1/groups/{g['id']}/join", json={}, headers=csrf(tc)).status_code == 422  # not yourself
    assert notices_for("tutor@example.com").count("group.joined") == 2
    seat = next(x for x in a.get("/api/v1/bookings").json() if x["id"] == ja.json()["booking_id"])
    assert seat["group_title"] == "Fractions for Grade 7" and seat["group_seats"] == 2 and seat["group_taken"] == 2 and seat["can_pay"]
    # Seats don't show in the tutor's one-to-one list; the group shows them by first name.
    assert not [x for x in tc.get("/api/v1/bookings").json() if x["group_id"]]
    [mine] = tc.get("/api/v1/tutors/me/groups").json()
    assert sorted(s["name"] for s in mine["students"]) == ["Selam", "Selam"] and mine["can_cancel"] and mine["room_booking_id"] is None
    # A pays 150 Birr; the tutor's share is 75% of it. B cancels (unpaid): the seat is free again.
    pay_seat(chapa, a, ja.json()["booking_id"], "150.00")
    assert tc.get("/api/v1/tutors/me/groups").json()[0]["room_booking_id"] == ja.json()["booking_id"]
    assert b.post(f"/api/v1/bookings/{jb['booking_id']}/cancel", json={}, headers=csrf(b)).status_code == 200
    assert c.get("/api/v1/groups").json()[0]["seats_left"] == 1
    assert tc.get("/api/v1/payments/earnings").json()["pending_cents"] == 15000 * 75 // 100
    # The tutor cancels the group: the paid seat is refunded in full, everyone is told.
    r = tc.post(f"/api/v1/tutors/me/groups/{g['id']}/cancel", json={"reason": "I am ill"}, headers=csrf(tc))
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    seat = next(x for x in a.get("/api/v1/bookings").json() if x["id"] == ja.json()["booking_id"])
    assert seat["status"] == "cancelled" and seat["payment_status"] == "refund_pending"
    assert "group.cancelled" in notices_for("a@example.com")
    assert a.get("/api/v1/groups").json() == []
    assert start in a.get(f"/api/v1/tutors/{tid}/open-times?duration=60&days=14").json()


def test_group_done_and_one_report_for_all(chapa):  # noqa: F811
    admin, tc, tid = live_tutor()
    a, b = user("a@example.com"), user("b@example.com")
    g = tc.post("/api/v1/tutors/me/groups", json=group_body(first_open(a, tid), price_amount=0, seats=3), headers=csrf(tc)).json()
    for s in (a, b):
        r = s.post(f"/api/v1/groups/{g['id']}/join", json={}, headers=csrf(s))
        assert r.json()["payment_status"] == "not_required"  # a free group needs no payment
    assert tc.post(f"/api/v1/tutors/me/groups/{g['id']}/complete", headers=csrf(tc)).status_code == 409  # not over yet
    ended(g["id"])
    assert tc.post(f"/api/v1/tutors/me/groups/{g['id']}/cancel", json={}, headers=csrf(tc)).status_code == 409  # too late
    r = tc.post(f"/api/v1/tutors/me/groups/{g['id']}/complete", headers=csrf(tc))
    assert r.status_code == 200 and r.json()["status"] == "completed"
    r = tc.put(f"/api/v1/tutors/me/groups/{g['id']}/report", json={"covered": "Adding fractions", "homework": "Page 12", "how_it_went": "doing_well"},
               headers=csrf(tc))
    assert r.status_code == 200 and r.json()["report"]["covered"] == "Adding fractions"
    for email, s in (("a@example.com", a), ("b@example.com", b)):
        [lesson] = s.get("/api/v1/bookings").json()
        assert lesson["status"] == "completed" and lesson["report"]["homework"] == "Page 12" and lesson["can_review"]
        assert notices_for(email).count("lesson.report") == 1


def test_children_group_needs_parent_and_never_mixes():
    tc, tid = cleared_tutor()
    adult = user("adult@example.com")
    g = tc.post("/api/v1/tutors/me/groups", json=group_body(first_open(adult, tid), audience="children"), headers=csrf(tc)).json()
    assert adult.post(f"/api/v1/groups/{g['id']}/join", json={}, headers=csrf(adult)).status_code == 403
    adults_group = tc.post("/api/v1/tutors/me/groups", json=group_body((datetime.fromisoformat(first_open(adult, tid)) + timedelta(hours=3)).isoformat()),
                           headers=csrf(tc)).json()
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    assert [x["id"] for x in kid.get("/api/v1/groups").json()] == [g["id"]]  # children see children's groups only
    assert kid.post(f"/api/v1/groups/{adults_group['id']}/join", json={}, headers=csrf(kid)).status_code == 403
    r = kid.post(f"/api/v1/groups/{g['id']}/join", json={}, headers=csrf(kid))
    assert r.status_code == 201 and r.json()["status"] == "pending_guardian"
    assert "lesson.guardian_approval_group" in notices_for("mum@example.com")
    assert notices_for("tutor@example.com").count("group.joined") == 0  # not before the parent says yes
    r = mum.post(f"/api/v1/family/bookings/{r.json()['booking_id']}/approve", json={}, headers=csrf(mum))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "accepted" and r.json()["payment_status"] == "awaiting_payment" and r.json()["can_pay"]
    assert notices_for("tutor@example.com").count("group.joined") == 1
    assert "group.child_joined_pay" in notices_for("mum@example.com")
    [mine] = [x for x in tc.get("/api/v1/tutors/me/groups").json() if x["id"] == g["id"]]
    assert mine["students"][0]["name"] == "Abel" and mine["students"][0]["is_minor"]
    # Reports in children's groups can't hold contact details.
    ended(g["id"])
    with SessionLocal() as db:
        db.scalar(select(Booking).where(Booking.group_id == g["id"])).payment_status = "paid"
        db.commit()
    assert tc.put(f"/api/v1/tutors/me/groups/{g['id']}/report", json={"covered": "Call me on 0911 223 344"}, headers=csrf(tc)).status_code == 422


# --- messages ------------------------------------------------------------------------------------
def test_messages_rules_notices_block_and_report():
    admin, tc, tid = live_tutor()
    s = user("student@example.com")
    r = s.post(f"/api/v1/tutors/{tid}/messages", json={"body": "Hello, do you teach Grade 9 algebra?"}, headers=csrf(s))
    assert r.status_code == 201, r.text
    th = r.json()
    assert th["other_name"] == "Selam Ahmed" and th["messages"][0]["mine"] and th["can_send"]
    s.post(f"/api/v1/messages/{th['id']}", json={"body": "Evenings are best for me."}, headers=csrf(s))
    assert notices_for("tutor@example.com").count("message.to_tutor") == 1  # one notice until the tutor reads
    assert tc.get("/api/v1/messages/unread").json() == {"count": 2}
    [mine] = tc.get("/api/v1/messages").json()
    assert mine["role"] == "tutor" and mine["other_name"] == "Selam" and mine["unread"] == 2
    d = tc.get(f"/api/v1/messages/{th['id']}").json()
    assert [m["mine"] for m in d["messages"]] == [False, False]
    assert tc.get("/api/v1/messages/unread").json() == {"count": 0}
    assert tc.post(f"/api/v1/messages/{th['id']}", json={"body": "Yes! Book a time on my page."}, headers=csrf(tc)).status_code == 201
    assert notices_for("student@example.com").count("message.from_tutor") == 1
    # No contact details, either way.
    for text in ("Call me on +251 911 223 344", "Email me at selam@mail.com", "See www.example.com"):
        r = tc.post(f"/api/v1/messages/{th['id']}", json={"body": text}, headers=csrf(tc))
        assert r.status_code == 422 and "Keep messages on Lisan" in r.json()["detail"], text
    # Strangers can't read it; a parent writes about a child only to tutors cleared for children.
    other = user("other@example.com")
    assert other.get(f"/api/v1/messages/{th['id']}").status_code == 404
    mum = parent_client()
    child = create_child(mum)
    assert mum.post(f"/api/v1/tutors/{tid}/messages", json={"body": "Hi", "child_id": child["id"]}, headers=csrf(mum)).status_code == 409
    kid = child_login()
    assert kid.post(f"/api/v1/tutors/{tid}/messages", json={"body": "Hi"}, headers=csrf(kid)).status_code == 403
    # Block, then report: our team can read reported conversations only, and each read is logged.
    assert s.post(f"/api/v1/messages/{th['id']}/block", headers=csrf(s)).json()["blocked_by_me"]
    assert tc.post(f"/api/v1/messages/{th['id']}", json={"body": "Hello?"}, headers=csrf(tc)).status_code == 409
    assert tc.post(f"/api/v1/messages/{th['id']}/unblock", headers=csrf(tc)).status_code == 409  # only who closed it
    assert admin.get(f"/api/v1/admin/messages/{th['id']}").status_code == 404  # not reported
    assert tc.post(f"/api/v1/messages/{th['id']}/report", json={"reason": "Rude"}, headers=csrf(tc)).json()["reported"]
    [rep] = admin.get("/api/v1/admin/messages/reported").json()
    assert rep["report_reason"] == "Rude" and rep["user_name"] == "Selam Ahmed"
    assert len(admin.get(f"/api/v1/admin/messages/{th['id']}").json()["messages"]) == 3
    with SessionLocal() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "message.admin_read", AuditLog.target_id == th["id"])) is not None
    assert admin.post(f"/api/v1/admin/messages/{th['id']}", json={"action": "reopen"}, headers=csrf(admin)).status_code == 200
    assert admin.get("/api/v1/admin/messages/reported").json() == []
    assert s.post(f"/api/v1/messages/{th['id']}", json={"body": "Sorry, all fine."}, headers=csrf(s)).status_code == 201


def test_parent_writes_about_a_child_to_a_cleared_tutor():
    tc, tid = cleared_tutor()
    mum = parent_client()
    child = create_child(mum)
    r = mum.post(f"/api/v1/tutors/{tid}/messages", json={"body": "Could you help Abel with reading?", "child_id": child["id"]}, headers=csrf(mum))
    assert r.status_code == 201, r.text
    [th] = tc.get("/api/v1/messages").json()
    assert th["child_name"] == "Abel" and th["other_name"] == "Amina"
    # Asking about another family's child is refused.
    other = parent_client("dad@example.com")
    assert other.post(f"/api/v1/tutors/{tid}/messages", json={"body": "Hi", "child_id": child["id"]}, headers=csrf(other)).status_code in (403, 404)


# --- calendar ------------------------------------------------------------------------------------
def test_calendar_link_and_single_lesson(chapa):  # noqa: F811
    admin, tc, s, bid = accepted_lesson()
    assert s.get(f"/api/v1/bookings/{bid}/calendar.ics").status_code == 409  # not paid yet
    pay(chapa, s, bid)
    one = s.get(f"/api/v1/bookings/{bid}/calendar.ics")
    assert one.status_code == 200 and one.headers["content-type"].startswith("text/calendar")
    assert "SUMMARY:Lisan: Mathematics lesson with Selam Ahmed" in one.text and f"UID:{bid}@lisan" in one.text and "\r\n" in one.text
    assert user("x@example.com").get(f"/api/v1/bookings/{bid}/calendar.ics").status_code == 404
    assert s.get("/api/v1/calendar/feed").json()["active"] is False
    link = s.post("/api/v1/calendar/feed", headers=csrf(s)).json()
    assert link["webcal_url"].startswith("webcal://") and "calendar.google.com" in link["google_url"]
    path = "/api/v1/calendar/" + link["url"].rsplit("/", 1)[1]
    anon = user("y@example.com")  # no sign-in needed for the link, any client works
    feed = anon.get(path)
    assert feed.status_code == 200 and f"UID:{bid}@lisan" in feed.text and "Fractions" not in feed.text  # no notes
    assert "BEGIN:VALARM" in feed.text
    # The tutor's feed names the student by first name.
    tlink = tc.post("/api/v1/calendar/feed", headers=csrf(tc)).json()
    assert "lesson with Selam\r\n" in anon.get("/api/v1/calendar/" + tlink["url"].rsplit("/", 1)[1]).text
    # A new link stops the old one; turning it off stops it too.
    again = s.post("/api/v1/calendar/feed", headers=csrf(s)).json()
    assert anon.get(path).status_code == 404
    assert s.get("/api/v1/calendar/feed").json()["active"] is True
    assert s.delete("/api/v1/calendar/feed", headers=csrf(s)).status_code == 204
    assert anon.get("/api/v1/calendar/" + again["url"].rsplit("/", 1)[1]).status_code == 404
    assert anon.get("/api/v1/calendar/" + "0" * 64 + ".ics").status_code == 404


def test_ics_folds_long_lines():
    from app.api.calendar import Event, ics
    text = ics([Event("x", utcnow(), utcnow() + timedelta(hours=1), "Lisan: " + "ሰላም " * 40, "a;b,c\nd", "https://x")])
    for line in text.split("\r\n"):
        assert len(line.encode()) <= 75
    assert "DESCRIPTION:a\\;b\\,c\\nd" in text


# --- discount codes ------------------------------------------------------------------------------
def test_discount_codes_for_lessons_and_membership(chapa):  # noqa: F811
    fin = user("money@example.com", "finance_admin")
    assert fin.post("/api/v1/admin/discounts", json={"code": "BIG50", "percent": 50, "applies_to": "lessons"}, headers=csrf(fin)).status_code == 422
    assert fin.post("/api/v1/admin/discounts", json={"code": "no spaces", "percent": 10, "applies_to": "lessons"}, headers=csrf(fin)).status_code == 422
    r = fin.post("/api/v1/admin/discounts", json={"code": "welcome20", "percent": 20, "applies_to": "lessons", "max_uses": 1}, headers=csrf(fin))
    assert r.status_code == 201 and r.json()["code"] == "WELCOME20"
    code_id = r.json()["id"]
    assert fin.post("/api/v1/admin/discounts", json={"code": "WELCOME20", "percent": 10, "applies_to": "all"}, headers=csrf(fin)).status_code == 409
    assert fin.post("/api/v1/admin/discounts", json={"code": "PLAN50", "percent": 50, "applies_to": "membership"}, headers=csrf(fin)).status_code == 201
    admin, tc, s, bid = accepted_lesson()
    assert s.post("/api/v1/admin/discounts", json={"code": "MINE", "percent": 10, "applies_to": "all"}, headers=csrf(s)).status_code == 403
    assert s.post("/api/v1/discounts/check", json={"code": "Welcome20", "purpose": "lesson"}, headers=csrf(s)).json() == {"code": "WELCOME20", "percent": 20}
    assert s.post("/api/v1/discounts/check", json={"code": "PLAN50", "purpose": "lesson"}, headers=csrf(s)).status_code == 409
    assert s.post("/api/v1/discounts/check", json={"code": "NOPE", "purpose": "lesson"}, headers=csrf(s)).status_code == 404
    # Paying with the code: 400 − 20% = 320 Birr. The tutor still gets 75% of 400; Lisan's share pays the discount.
    r = s.post(f"/api/v1/payments/bookings/{bid}/checkout", json={"code": "welcome20"}, headers=csrf(s))
    assert r.status_code == 201 and r.json()["amount_cents"] == 32000 and r.json()["discount_cents"] == 8000
    assert chapa.inits[-1]["amount"] == "320.00"
    ref = chapa.inits[-1]["tx_ref"]
    chapa.paid[ref] = ("success", "320.00")
    raw, headers = signed({"event": "charge.success", "tx_ref": ref, "status": "success"})
    s.post("/api/v1/payments/chapa/webhook", content=raw, headers=headers)
    with SessionLocal() as db:
        p = db.scalar(select(Payment).where(Payment.booking_id == bid, Payment.status == "paid"))
        assert (p.amount_cents, p.tutor_amount_cents, p.platform_fee_cents, p.discount_cents) == (32000, 30000, 2000, 8000)
    assert tc.get("/api/v1/payments/earnings").json()["pending_cents"] == 30000
    # Used up (one use in total), and each person once.
    other = user("other@example.com")
    assert other.post("/api/v1/discounts/check", json={"code": "WELCOME20", "purpose": "lesson"}, headers=csrf(other)).status_code == 409
    assert fin.patch(f"/api/v1/admin/discounts/{code_id}", json={"max_uses": 5}, headers=csrf(fin)).json()["uses"] == 1
    assert s.post("/api/v1/discounts/check", json={"code": "WELCOME20", "purpose": "package"}, headers=csrf(s)).status_code == 409  # already used
    assert other.post("/api/v1/discounts/check", json={"code": "WELCOME20", "purpose": "package"}, headers=csrf(other)).status_code == 200
    # Switched off, or ended: refused.
    fin.patch(f"/api/v1/admin/discounts/{code_id}", json={"active": False}, headers=csrf(fin))
    assert other.post("/api/v1/discounts/check", json={"code": "WELCOME20", "purpose": "lesson"}, headers=csrf(other)).status_code == 404
    fin.patch(f"/api/v1/admin/discounts/{code_id}", json={"active": True, "ends_at": (utcnow() - timedelta(minutes=1)).isoformat()}, headers=csrf(fin))
    assert other.post("/api/v1/discounts/check", json={"code": "WELCOME20", "purpose": "lesson"}, headers=csrf(other)).status_code == 409
    # Membership: half price (the plan's price can differ when other tests changed it).
    price = next(p["price_birr"] for p in other.get("/api/v1/membership/plans").json() if p["key"] == "standard")
    r = other.post("/api/v1/membership/checkout", json={"plan_key": "standard", "code": "plan50"}, headers=csrf(other))
    assert r.status_code == 201, r.text
    paid = price * 100 - (price * 100 * 50 // 100) // 100 * 100  # whole Birr off
    assert r.json()["amount_cents"] == paid and chapa.inits[-1]["amount"] == f"{paid / 100:.2f}"
    # Finance sees uses and the total given.
    codes = {c["code"]: c for c in fin.get("/api/v1/admin/discounts").json()}
    assert codes["WELCOME20"]["uses"] == 1 and codes["WELCOME20"]["discount_given_cents"] == 8000
    assert fin.get("/api/v1/finance/summary").json()["discounts_given_cents"] == 8000
    paid = [x for x in fin.get("/api/v1/finance/payments?status=paid").json() if x["discount_code"] == "WELCOME20"]
    assert paid and paid[0]["discount_cents"] == 8000
