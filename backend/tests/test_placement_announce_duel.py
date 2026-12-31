"""Placement test, class announcements, offline chapter practice and quiz duels."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.classroom import Duel
from app.models.exams import Attempt, Question
from app.models.notice import Notice
from app.models.school import Grade, GradeSubject, Subject
from app.models.user import User
from tests.conftest import csrf
from tests.test_classes import make_class, teacher
from tests.test_family import child_login, create_child, parent_client
from tests.test_school import user


def gs_for(grade: int, subject: str = "mathematics") -> str:
    with SessionLocal() as db:
        g = db.scalar(select(Grade).where(Grade.number == grade))
        s = db.scalar(select(Subject).where(Subject.key == subject))
        gs = db.scalar(select(GradeSubject).where(GradeSubject.grade_id == g.id, GradeSubject.subject_id == s.id))
        if gs is None:
            gs = GradeSubject(grade_id=g.id, subject_id=s.id)
            db.add(gs)
            db.commit()
        return gs.id


def add_questions(gs: str, n: int, prefix: str = "Q") -> list[str]:
    """True/false questions whose right answer is True."""
    ids = []
    with SessionLocal() as db:
        for i in range(n):
            q = Question(grade_subject_id=gs, kind="true_false", stem=f"{prefix} {i}", options=[], answer={"value": True}, review_status="approved")
            db.add(q)
            db.flush()
            ids.append(q.id)
        db.commit()
    return ids


def subject_id(key: str = "mathematics") -> str:
    with SessionLocal() as db:
        return db.scalar(select(Subject.id).where(Subject.key == key))


def uid(email: str) -> str:
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.email == email))


# --- Placement ----------------------------------------------------------------------------------
def answer_all(s, t, right_until_grade: int):
    """Answer right for grades <= right_until_grade, wrong above."""
    while t["status"] == "in_progress":
        q = t["question"]
        with SessionLocal() as db:
            qq = db.get(Question, q["id"])
            grade = db.get(Grade, db.get(GradeSubject, qq.grade_subject_id).grade_id).number
        r = s.post(f"/api/v1/placement/{t['id']}/answer", json={"question_id": q["id"], "value": grade <= right_until_grade}, headers=csrf(s))
        assert r.status_code == 200, r.text
        t = r.json()
        assert "correct_answer" not in str(t)
    return t


def test_placement_climbs_and_stops():
    for g in (5, 6, 7, 8, 9):
        add_questions(gs_for(g), 3, f"G{g}")
    s = user("learner@example.com")
    subs = s.get("/api/v1/placement/subjects").json()
    maths = next(x for x in subs if x["id"] == subject_id())
    assert maths["grades"] == [5, 6, 7, 8, 9]
    t = s.post("/api/v1/placement", json={"subject_id": maths["id"], "start_grade": 6}, headers=csrf(s)).json()
    assert t["status"] == "in_progress" and t["question"]["kind"] == "true_false"
    # Resume instead of a second test.
    assert s.post("/api/v1/placement", json={"subject_id": maths["id"], "start_grade": 6}, headers=csrf(s)).json()["id"] == t["id"]
    done = answer_all(s, t, right_until_grade=7)
    assert done["status"] == "done" and done["result_grade"] == 7
    assert {g["grade"]: g["passed"] for g in done["grades"]} == {6: True, 7: True, 8: False}
    assert s.get("/api/v1/placement/me").json()[0]["result_grade"] == 7
    # A wrong answer to a stale question is refused.
    assert s.post(f"/api/v1/placement/{t['id']}/answer", json={"question_id": t["question"]["id"], "value": True}, headers=csrf(s)).status_code == 409


def test_placement_goes_down_and_needs_questions():
    for g in (3, 4, 5):
        add_questions(gs_for(g), 2, f"G{g}")
    s = user("learner@example.com")
    sid = subject_id()
    done = answer_all(s, s.post("/api/v1/placement", json={"subject_id": sid, "start_grade": 5}, headers=csrf(s)).json(), right_until_grade=3)
    assert done["result_grade"] == 3
    # Nothing passed at all: the lowest grade tried.
    done = answer_all(s, s.post("/api/v1/placement", json={"subject_id": sid, "start_grade": 4}, headers=csrf(s)).json(), right_until_grade=0)
    assert done["result_grade"] == 3
    english = subject_id("english")
    r = s.post("/api/v1/placement", json={"subject_id": english, "start_grade": 4}, headers=csrf(s))
    assert r.status_code == 404 and "not enough" in r.json()["detail"]


# --- Announcements ------------------------------------------------------------------------------
def test_announcements_reach_students_and_guardians():
    t = teacher()
    c = make_class(t)
    adult = user("adult@example.com")
    adult.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(adult))
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    kid.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(kid))
    rid = mum.get("/api/v1/classes/guardian-requests").json()[0]["membership_id"]
    mum.post(f"/api/v1/classes/memberships/{rid}/guardian", json={"decision": "allow"}, headers=csrf(mum))
    bad = t.post(f"/api/v1/classes/{c['id']}/announcements", json={"text": "Call me on +251 911 234 567"}, headers=csrf(t))
    assert bad.status_code == 422
    a = t.post(f"/api/v1/classes/{c['id']}/announcements", json={"text": "Bring your ruler tomorrow."}, headers=csrf(t))
    assert a.status_code == 201, a.text
    assert adult.get("/api/v1/classes/me").json()["classes"][0]["announcements"][0]["text"] == "Bring your ruler tomorrow."
    assert kid.get(f"/api/v1/classes/{c['id']}/announcements").json()[0]["text"] == "Bring your ruler tomorrow."
    assert mum.get(f"/api/v1/classes/{c['id']}/announcements").status_code == 200
    assert mum.get("/api/v1/classes/guardian-classes").json()[0]["announcements"][0]["text"] == "Bring your ruler tomorrow."
    with SessionLocal() as db:
        keys = {(n.user_id, n.key) for n in db.scalars(select(Notice))}
    assert (uid("adult@example.com"), "class.announcement") in keys
    assert any(k == "class.announcement_child" for _, k in keys)
    assert user("outsider@example.com").get(f"/api/v1/classes/{c['id']}/announcements").status_code == 404
    assert adult.post(f"/api/v1/classes/{c['id']}/announcements", json={"text": "hi"}, headers=csrf(adult)).status_code in (403, 404)
    assert t.delete(f"/api/v1/classes/{c['id']}/announcements/{a.json()['id']}", headers=csrf(t)).status_code == 204
    assert adult.get(f"/api/v1/classes/{c['id']}/announcements").json() == []


# --- Offline chapter practice ---------------------------------------------------------------------
def test_offline_submit_marks_once():
    s = user("learner@example.com")
    gs = gs_for(7)
    qids = add_questions(gs, 3)
    with SessionLocal() as db:
        att = Attempt(user_id=uid("learner@example.com"), mode="chapter_practice", grade_subject_id=gs, title="Practice — Fractions",
                      items=[{"question_id": q, "points": 1} for q in qids], max_score=3)
        db.add(att)
        db.commit()
        aid = att.id
    body = {"answers": [{"question_id": qids[0], "value": True}, {"question_id": qids[1], "value": False}, {"question_id": "nope", "value": True}]}
    r = s.post(f"/api/v1/exams/attempts/{aid}/offline-submit", json=body, headers=csrf(s))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "submitted" and r.json()["score"] == 1
    again = s.post(f"/api/v1/exams/attempts/{aid}/offline-submit", json={"answers": [{"question_id": qids[1], "value": True}]}, headers=csrf(s))
    assert again.json()["score"] == 1  # already marked: the result is shown again, unchanged


# --- Quiz duels ---------------------------------------------------------------------------------
def duel_class(questions: int = 6):
    gs = gs_for(7)
    add_questions(gs, questions)
    t = teacher()
    c = make_class(t, grade_subject_id=gs)
    a, b = user("amina@example.com"), user("bilal@example.com")
    for x in (a, b):
        x.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(x))
    return t, c, a, b


def test_duel_flow_and_winner():
    t, c, a, b = duel_class()
    assert a.get(f"/api/v1/classes/{c['id']}/duel-opponents").status_code == 403  # off by default
    t.patch(f"/api/v1/classes/{c['id']}", json={"duels_on": True}, headers=csrf(t))
    opp = a.get(f"/api/v1/classes/{c['id']}/duel-opponents").json()
    assert opp["enough_questions"] is True and len(opp["opponents"]) == 1
    d = a.post("/api/v1/duels", json={"class_id": c["id"], "membership_id": opp["opponents"][0]["membership_id"]}, headers=csrf(a))
    assert d.status_code == 201, d.text
    did = d.json()["id"]
    assert a.post("/api/v1/duels", json={"class_id": c["id"], "membership_id": opp["opponents"][0]["membership_id"]}, headers=csrf(a)).status_code == 409
    with SessionLocal() as db:
        assert db.scalar(select(Notice.key).where(Notice.user_id == uid("bilal@example.com"), Notice.key == "duel.invite"))
    sa = a.post(f"/api/v1/duels/{did}/start", headers=csrf(a)).json()
    assert len(sa["items"]) == 5 and "answer" not in sa["items"][0] and "correct_answer" not in sa["items"][0]
    ra = a.post(f"/api/v1/duels/{did}/finish", json={"answers": [{"question_id": q["id"], "value": True} for q in sa["items"][:4]]}, headers=csrf(a)).json()
    assert ra["my_score"] == 4 and ra["status"] == "open" and "review" not in ra
    sb = b.post(f"/api/v1/duels/{did}/start", headers=csrf(b)).json()
    rb = b.post(f"/api/v1/duels/{did}/finish", json={"answers": [{"question_id": q["id"], "value": True} for q in sb["items"]]}, headers=csrf(b)).json()
    assert rb["status"] == "done" and rb["result"] == "win" and rb["other_score"] == 4 and len(rb["review"]) == 5
    assert a.get(f"/api/v1/duels/{did}").json()["result"] == "loss"
    assert a.post(f"/api/v1/duels/{did}/start", headers=csrf(a)).status_code == 409
    assert user("outsider@example.com").get(f"/api/v1/duels/{did}").status_code == 404


def test_duel_decline_expiry_and_limits():
    t, c, a, b = duel_class()
    t.patch(f"/api/v1/classes/{c['id']}", json={"duels_on": True}, headers=csrf(t))
    mid = a.get(f"/api/v1/classes/{c['id']}/duel-opponents").json()["opponents"][0]["membership_id"]
    did = a.post("/api/v1/duels", json={"class_id": c["id"], "membership_id": mid}, headers=csrf(a)).json()["id"]
    assert a.post(f"/api/v1/duels/{did}/decline", headers=csrf(a)).status_code == 409  # only the one challenged can say no
    assert b.post(f"/api/v1/duels/{did}/decline", headers=csrf(b)).json()["status"] == "declined"
    did2 = a.post("/api/v1/duels", json={"class_id": c["id"], "membership_id": mid}, headers=csrf(a)).json()["id"]
    with SessionLocal() as db:
        d = db.get(Duel, did2)
        d.expires_at = d.created_at - timedelta(minutes=1)
        db.commit()
    assert a.get("/api/v1/duels").json()[0]["status"] == "expired"
    assert b.post(f"/api/v1/duels/{did2}/start", headers=csrf(b)).status_code == 409


def test_duel_needs_enough_questions():
    t, c, a, b = duel_class(questions=3)
    t.patch(f"/api/v1/classes/{c['id']}", json={"duels_on": True}, headers=csrf(t))
    opp = a.get(f"/api/v1/classes/{c['id']}/duel-opponents").json()
    assert opp == {"enough_questions": False, "opponents": []}
