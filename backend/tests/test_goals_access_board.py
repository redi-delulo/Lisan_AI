"""Weekly goals and streak freezes, easy-reading settings, class weekly board."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.ai import AIPracticeItem
from app.models.achievement import OfflineStudyDay
from app.models.base import utcnow
from app.models.goals import LearningGoal
from app.models.notice import Notice
from app.models.user import User
from tests.conftest import csrf
from tests.test_classes import make_class, teacher
from tests.test_family import child_login, create_child, parent_client
from tests.test_school import user


def _uid(email):
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.email == email))


def _practice(uid, when, n=1):
    with SessionLocal() as db:
        for _ in range(n):
            db.add(AIPracticeItem(user_id=uid, kind="grammar", language="en", level="beginner", provider="t", model="m", payload={}, created_at=when))
        db.commit()


def _study_day(uid, day):
    with SessionLocal() as db:
        db.add(OfflineStudyDay(user_id=uid, day=day))
        db.commit()


def test_weekly_goal_progress_and_reached_notice():
    s = user("learner@example.com")
    uid = _uid("learner@example.com")
    g = s.get("/api/v1/goals/me").json()
    assert g["kind"] is None and g["progress"] == 0
    assert s.put("/api/v1/goals/me", json={"kind": "days", "target": 9}, headers=csrf(s)).status_code == 422
    r = s.put("/api/v1/goals/me", json={"kind": "exercises", "target": 2}, headers=csrf(s))
    assert r.status_code == 200 and r.json()["target"] == 2 and r.json()["progress"] == 0
    _practice(uid, utcnow())
    assert s.get("/api/v1/goals/me").json()["progress"] == 1
    _practice(uid, utcnow())
    g = s.get("/api/v1/goals/me").json()
    assert g["reached"] is True
    s.get("/api/v1/goals/me")  # the "reached" notice is sent once a week
    with SessionLocal() as db:
        assert len(db.scalars(select(Notice).where(Notice.user_id == uid, Notice.key == "goal.reached")).all()) == 1
    # Last week's practice doesn't count.
    s.put("/api/v1/goals/me", json={"kind": "exercises", "target": 5}, headers=csrf(s))
    _practice(uid, utcnow() - timedelta(days=8))
    assert s.get("/api/v1/goals/me").json()["progress"] == 2
    assert s.delete("/api/v1/goals/me", headers=csrf(s)).status_code == 204
    assert s.get("/api/v1/goals/me").json()["kind"] is None


def test_parent_sets_child_goal():
    mum = user("mum@example.com", "parent")
    kid = create_child(mum)
    r = mum.put(f"/api/v1/family/children/{kid['id']}/goal", json={"kind": "days", "target": 4}, headers=csrf(mum))
    assert r.status_code == 200 and r.json()["target"] == 4
    k = child_login()
    g = k.get("/api/v1/goals/me").json()
    assert g["kind"] == "days" and g["set_by_parent"] is True
    stranger = user("stranger@example.com", "parent")
    assert stranger.get(f"/api/v1/family/children/{kid['id']}/goal").status_code in (403, 404)


def test_streak_freeze_covers_one_missed_day_a_month():
    s = user("learner@example.com")
    uid = _uid("learner@example.com")
    today = utcnow().astimezone(timezone.utc).date()  # the test user's time zone is UTC
    for back in (4, 3, 2):  # active 4, 3 and 2 days ago; missed yesterday
        _study_day(uid, today - timedelta(days=back))
    g = s.get("/api/v1/goals/me").json()
    assert g["freeze_available"] is True and g["current_streak"] == 0
    r = s.post("/api/v1/goals/freeze", headers=csrf(s))
    assert r.status_code == 200, r.text
    g = r.json()
    assert g["current_streak"] == 4 and g["freeze_used_this_month"] is True and g["freeze_available"] is False
    assert s.post("/api/v1/goals/freeze", headers=csrf(s)).status_code == 409
    # The covered day keeps the streak but is not an active day for the week dots.
    a = s.get("/api/v1/achievements/me").json()
    assert a["current_streak"] == 4 and a["week"][-2] is False


def test_no_freeze_when_nothing_was_missed():
    s = user("learner@example.com")
    assert s.get("/api/v1/goals/me").json()["freeze_available"] is False
    assert s.post("/api/v1/goals/freeze", headers=csrf(s)).status_code == 409


def test_goal_nudge_on_thursday_evening_once():
    from app.api.goals import nudge_goals

    s = user("learner@example.com")
    uid = _uid("learner@example.com")
    s.put("/api/v1/goals/me", json={"kind": "days", "target": 6}, headers=csrf(s))
    thursday = datetime(2026, 12, 31, 18, 0, tzinfo=timezone.utc)  # a Thursday
    with SessionLocal() as db:
        assert nudge_goals(db, thursday - timedelta(hours=3)) == 0  # before 17:00
        assert nudge_goals(db, thursday) == 1
        assert nudge_goals(db, thursday + timedelta(hours=1)) == 0
        assert db.scalar(select(LearningGoal.nudged_week)) == "2026-12-28"


def test_easy_reading_settings():
    s = user("learner@example.com")
    p = s.get("/api/v1/auth/me").json()["user"]["profile"]
    assert (p["high_contrast"], p["easy_reading"], p["reduce_motion"]) == (False, False, False)
    r = s.patch("/api/v1/me/profile", json={"high_contrast": True, "easy_reading": True, "reduce_motion": True}, headers=csrf(s))
    p = r.json()["profile"]
    assert (p["high_contrast"], p["easy_reading"], p["reduce_motion"]) == (True, True, True)
    p = s.patch("/api/v1/me/profile", json={"high_contrast": False}, headers=csrf(s)).json()["profile"]
    assert p["high_contrast"] is False and p["easy_reading"] is True


def test_class_board_first_names_points_and_choices():
    t = teacher()
    c = make_class(t)
    a = user("amina@example.com")
    b = user("bilal@example.com")
    for x in (a, b):
        assert x.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(x)).status_code == 200
    assert a.get(f"/api/v1/classes/{c['id']}/board").json() == {"on": False, "rows": []}  # off until the teacher turns it on
    assert t.patch(f"/api/v1/classes/{c['id']}", json={"leaderboard_on": True}, headers=csrf(t)).json()["leaderboard_on"] is True
    _practice(_uid("amina@example.com"), utcnow(), n=2)  # 1 day + 2 exercises = 20 points
    board = a.get(f"/api/v1/classes/{c['id']}/board").json()
    assert board["on"] is True and [r["points"] for r in board["rows"]] == [20, 0]
    top = board["rows"][0]
    assert top["me"] is True and top["place"] == 1 and " " not in top["name"]  # first names only
    assert board["my_place"] == 1
    # Not a member: no board.
    assert user("outsider@example.com").get(f"/api/v1/classes/{c['id']}/board").status_code == 404
    # A student can leave the board.
    mid = next(x for x in b.get("/api/v1/classes/me").json()["classes"])["membership_id"]
    assert b.put(f"/api/v1/classes/memberships/{mid}/board", json={"on_board": False}, headers=csrf(b)).json() == {"on_board": False}
    assert len(t.get(f"/api/v1/classes/{c['id']}/board").json()["rows"]) == 1


def test_child_can_leave_board_but_only_guardian_puts_back():
    t = teacher()
    c = make_class(t)
    t.patch(f"/api/v1/classes/{c['id']}", json={"leaderboard_on": True}, headers=csrf(t))
    mum = parent_client()
    create_child(mum)
    k = child_login()
    k.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(k))
    rid = mum.get("/api/v1/classes/guardian-requests").json()[0]["membership_id"]
    assert mum.post(f"/api/v1/classes/memberships/{rid}/guardian", json={"decision": "allow"}, headers=csrf(mum)).json() == {"status": "active"}
    mine = k.get("/api/v1/classes/me").json()["classes"][0]
    assert mine["can_show_on_board"] is False
    mid = mine["membership_id"]
    assert k.put(f"/api/v1/classes/memberships/{mid}/board", json={"on_board": False}, headers=csrf(k)).status_code == 200
    assert k.put(f"/api/v1/classes/memberships/{mid}/board", json={"on_board": True}, headers=csrf(k)).status_code == 403
    assert mum.put(f"/api/v1/classes/memberships/{mid}/board", json={"on_board": True}, headers=csrf(mum)).json() == {"on_board": True}
