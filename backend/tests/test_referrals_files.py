"""Extra free times, lesson files and referral rewards."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.marketplace import Booking
from app.models.payments import DiscountCode
from tests.conftest import csrf, make_client, signup, verify
from tests.test_family import child_login, create_child, parent_client
from tests.test_lesson_reports import ended, notices_for
from tests.test_marketplace import PNG, live_tutor
from tests.test_payments import accepted_lesson, chapa, pay, signed  # noqa: F401 — the fixture
from tests.test_school import user


def book(c, tid, start, minutes=60):
    return c.post("/api/v1/bookings", json={"tutor_id": tid, "start_at": start, "duration_minutes": minutes, "subject": "Mathematics", "note": ""}, headers=csrf(c))


def iso(d: datetime) -> str:
    return d.isoformat().replace("+00:00", "Z")


# --- extra free times ----------------------------------------------------------------------------
def test_extra_free_time_opens_one_day():
    # Weekly hours only on Mondays 10:00-12:00; the extra time is on a day that isn't Monday.
    admin, tc, tid = live_tutor(slots=[{"weekday": 0, "start_minute": 600, "end_minute": 720}])
    s = user("student@example.com")
    assert s.put(f"/api/v1/tutors/{tid}/favourite", headers=csrf(s)).status_code == 204
    day = (utcnow() + timedelta(days=5)).replace(hour=14, minute=0, second=0, microsecond=0)
    while day.weekday() == 0:
        day += timedelta(days=1)
    body = {"start_at": iso(day), "end_at": iso(day + timedelta(hours=2))}
    bad = [({"start_at": iso(day), "end_at": iso(day + timedelta(minutes=20))}, 422),
           ({"start_at": iso(day), "end_at": iso(day + timedelta(hours=9))}, 422),
           ({"start_at": iso(utcnow() - timedelta(days=1)), "end_at": iso(utcnow())}, 422),
           ({"start_at": iso(day + timedelta(minutes=10)), "end_at": iso(day + timedelta(hours=1))}, 422)]
    for b, code in bad:
        assert tc.post("/api/v1/tutors/me/extra-times", json=b, headers=csrf(tc)).status_code == code, b
    r = tc.post("/api/v1/tutors/me/extra-times", json=body, headers=csrf(tc))
    assert r.status_code == 201, r.text
    extra = r.json()
    assert tc.post("/api/v1/tutors/me/extra-times", json={"start_at": iso(day + timedelta(hours=1)), "end_at": iso(day + timedelta(hours=3))}, headers=csrf(tc)).status_code == 409
    assert notices_for("student@example.com").count("tutor.new_times") == 1
    times = s.get(f"/api/v1/tutors/{tid}/open-times?duration=60&days=14").json()
    on_day = [t for t in times if t.startswith(day.date().isoformat())]
    assert [datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone(timezone.utc).strftime("%H:%M") for t in on_day] == ["14:00", "14:30", "15:00"]
    assert book(s, tid, iso(day + timedelta(hours=1, minutes=30))).status_code == 409  # would end after the extra time
    r = book(s, tid, iso(day))
    assert r.status_code == 201, r.text
    assert tc.get("/api/v1/tutors/me/extra-times").json()[0]["booked"] == 1
    assert tc.delete(f"/api/v1/tutors/me/extra-times/{extra['id']}", headers=csrf(tc)).status_code == 204
    assert not [t for t in s.get(f"/api/v1/tutors/{tid}/open-times?duration=60&days=14").json() if t.startswith(day.date().isoformat())]
    assert s.get("/api/v1/bookings").json()[0]["status"] == "requested"  # the booked lesson stays
    assert s.post("/api/v1/tutors/me/extra-times", json=body, headers=csrf(s)).status_code == 404  # not a tutor


# --- lesson files --------------------------------------------------------------------------------
def test_tutor_shares_files_with_a_lesson(chapa):  # noqa: F811
    admin, tc, s, bid = accepted_lesson()
    up = lambda name, data, c=tc: c.post(f"/api/v1/bookings/{bid}/files", files={"file": (name, data, "application/octet-stream")}, headers=csrf(c))  # noqa: E731
    assert up("sheet.png", PNG).status_code == 409  # not confirmed (paid) yet
    pay(chapa, s, bid)
    r = up("Fractions worksheet.png", PNG)
    assert r.status_code == 201, r.text
    f = r.json()
    assert f["name"] == "Fractions worksheet.png" and f["can_delete"]
    assert up("notes.txt", b"call me on 0911").status_code == 422  # only PDF, Word, JPG or PNG
    assert up("big.png", PNG + b"\x00" * (11 * 1024 * 1024)).status_code == 422
    assert up("x.png", PNG, s).status_code == 403  # students don't upload
    assert up("second.png", PNG).status_code == 201
    assert notices_for("student@example.com").count("lesson.files") == 1  # one notice for files shared close together
    lesson = next(b for b in s.get("/api/v1/bookings").json() if b["id"] == bid)
    assert [x["name"] for x in lesson["files"]] == ["Fractions worksheet.png", "second.png"] and not lesson["files"][0]["can_delete"]
    d = s.get(f"/api/v1/lesson-files/{f['id']}")
    assert d.status_code == 200 and d.content == PNG and "attachment" in d.headers["content-disposition"]
    assert user("x@example.com").get(f"/api/v1/lesson-files/{f['id']}").status_code == 404
    assert s.delete(f"/api/v1/lesson-files/{f['id']}", headers=csrf(s)).status_code == 404  # only the tutor removes
    assert tc.delete(f"/api/v1/lesson-files/{f['id']}", headers=csrf(tc)).status_code == 204
    assert len(s.get(f"/api/v1/bookings/{bid}/files").json()) == 1
    # Long after the lesson, files can't be read any more.
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.start_at, b.end_at = utcnow() - timedelta(days=40, hours=1), utcnow() - timedelta(days=40)
        db.commit()
    fid = s.get(f"/api/v1/bookings/{bid}/files").json()[0]["id"]
    assert s.get(f"/api/v1/lesson-files/{fid}").status_code == 404
    assert tc.get(f"/api/v1/lesson-files/{fid}").status_code == 200  # the tutor keeps their own


def test_group_files_reach_every_seat(chapa):  # noqa: F811
    admin, tc, tid = live_tutor()
    a = user("a@example.com")
    start = a.get(f"/api/v1/tutors/{tid}/open-times?duration=60&days=14").json()[0]
    g = tc.post("/api/v1/tutors/me/groups", json={"start_at": start, "duration_minutes": 60, "subject": "Mathematics", "title": "Fractions",
                                                  "seats": 3, "price_amount": 0, "audience": "adults"}, headers=csrf(tc)).json()
    seat = a.post(f"/api/v1/groups/{g['id']}/join", json={}, headers=csrf(a)).json()["booking_id"]
    r = tc.post(f"/api/v1/tutors/me/groups/{g['id']}/files", files={"file": ("plan.png", PNG, "image/png")}, headers=csrf(tc))
    assert r.status_code == 201, r.text
    assert notices_for("a@example.com").count("lesson.files") == 1
    [f] = a.get(f"/api/v1/bookings/{seat}/files").json()
    assert f["for_group"] and a.get(f"/api/v1/lesson-files/{f['id']}").status_code == 200
    assert user("b@example.com").get(f"/api/v1/lesson-files/{f['id']}").status_code == 404  # no seat
    assert len(tc.get(f"/api/v1/tutors/me/groups/{g['id']}/files").json()) == 1


# --- referrals -----------------------------------------------------------------------------------
def test_invite_a_friend_both_get_a_code_after_the_first_lesson(chapa):  # noqa: F811
    inviter = user("inviter@example.com")
    me = inviter.get("/api/v1/referrals/me").json()
    assert len(me["code"]) == 8 and me["link"].endswith(f"/signup?ref={me['code']}") and me["invited"] == 0
    assert inviter.get("/api/v1/referrals/me").json()["code"] == me["code"]  # the same code every time
    # A friend signs up with the code (any case); a wrong code is ignored.
    friend = make_client()
    signup(friend, "friend@example.com", ref=me["code"].lower())
    verify(friend)
    other = make_client()
    signup(other, "other@example.com", ref="NOPE1234")
    assert inviter.get("/api/v1/referrals/me").json()["invited"] == 1
    # The friend's first lesson: paid, then marked done by the tutor.
    admin, tc, _, bid = accepted_lesson(student=friend)
    pay(chapa, friend, bid)
    assert inviter.get("/api/v1/referrals/me").json()["rewards"] == []  # not before the lesson happened
    ended(bid)
    assert tc.post(f"/api/v1/bookings/{bid}/complete", headers=csrf(tc)).status_code == 200
    mine = inviter.get("/api/v1/referrals/me").json()
    theirs = friend.get("/api/v1/referrals/me").json()
    assert mine["rewarded"] == 1 and len(mine["rewards"]) == 1 and len(theirs["rewards"]) == 1
    code, friend_code = mine["rewards"][0]["code"], theirs["rewards"][0]["code"]
    assert code.startswith("THANKS-") and mine["rewards"][0]["percent"] == 10 and not mine["rewards"][0]["used"]
    assert "referral.reward_inviter" in notices_for("inviter@example.com") and "referral.reward_new" in notices_for("friend@example.com")
    # Personal codes work only for their owner, and only for lessons.
    assert friend.post("/api/v1/discounts/check", json={"code": code, "purpose": "lesson"}, headers=csrf(friend)).status_code == 404
    assert friend.post("/api/v1/discounts/check", json={"code": friend_code, "purpose": "membership"}, headers=csrf(friend)).status_code == 409
    assert friend.post("/api/v1/discounts/check", json={"code": friend_code, "purpose": "lesson"}, headers=csrf(friend)).json()["percent"] == 10
    # Finance doesn't list personal codes one by one.
    fin = user("money@example.com", "finance_admin")
    assert not [c for c in fin.get("/api/v1/admin/discounts").json() if c["code"].startswith("THANKS-")]
    # A second lesson gives nothing more.
    with SessionLocal() as db:
        b = db.get(Booking, bid)
        b.status = "accepted"
        db.commit()
    tc.post(f"/api/v1/bookings/{bid}/complete", headers=csrf(tc))
    assert len(inviter.get("/api/v1/referrals/me").json()["rewards"]) == 1
    with SessionLocal() as db:
        assert len(db.scalars(select(DiscountCode).where(DiscountCode.owner_user_id.is_not(None))).all()) == 2


def test_children_dont_invite():
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    assert kid.get("/api/v1/referrals/me").status_code == 403
    assert mum.get("/api/v1/referrals/me").status_code == 200  # parents can invite other parents
