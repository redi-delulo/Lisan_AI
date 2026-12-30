"""Competitions: staff-run, one try each, answers secret until the end, fair ranking, children never named."""
from __future__ import annotations

from datetime import datetime, timedelta

from app.core.db import SessionLocal
from app.models.base import utcnow
from app.models.competition import Competition
from app.models.family import ParentChildLink, StudentProfile
from tests.conftest import csrf
from tests.test_exams import published_exam, team
from tests.test_family import child_login, create_child, parent_client
from tests.test_school import user


def make_competition(admin, aid, *, start_in=timedelta(minutes=-5), length=timedelta(hours=2), **extra):
    now = utcnow()
    body = {"title": "Ethiopia Maths Challenge 2026", "category": "math", "description": "Grade 7 maths.", "rules": "One try. 30 minutes.",
            "grade_min": 6, "grade_max": 8, "assessment_id": aid, "starts_at": (now + start_in).isoformat(), "ends_at": (now + start_in + length).isoformat(), **extra}
    r = admin.post("/api/v1/admin/competitions", json=body, headers=csrf(admin))
    assert r.status_code == 201, r.text
    return r.json()


def publish(admin, cid):
    r = admin.post(f"/api/v1/admin/competitions/{cid}/publish", headers=csrf(admin))
    assert r.status_code == 200, r.text
    return r.json()


def end_now(cid):
    with SessionLocal() as db:
        c = db.get(Competition, cid)
        c.starts_at, c.ends_at = utcnow() - timedelta(hours=3), utcnow() - timedelta(minutes=1)
        db.commit()


def sit(s, cid, correct=True):
    att = s.post(f"/api/v1/competitions/{cid}/start", headers=csrf(s))
    assert att.status_code == 201, att.text
    att = att.json()
    q0 = att["questions"][0]
    s.put(f"/api/v1/exams/attempts/{att['id']}/answers/{q0['id']}", json={"index": 1 if correct else 0}, headers=csrf(s))
    return s.post(f"/api/v1/exams/attempts/{att['id']}/submit", headers=csrf(s)).json()


def setup_comp(time_limit=None):
    admin, author, reviewer, gs = team()
    aid, qs = published_exam(admin, author, reviewer, gs, kind="competition", time_limit=time_limit)
    return admin, aid


def test_only_competition_papers_and_staff_can_create():
    admin, author, reviewer, gs = team()
    quiz, _ = published_exam(admin, author, reviewer, gs)
    now = utcnow()
    body = {"title": "Bad", "category": "math", "assessment_id": quiz, "starts_at": now.isoformat(), "ends_at": (now + timedelta(hours=1)).isoformat()}
    assert admin.post("/api/v1/admin/competitions", json=body, headers=csrf(admin)).status_code == 422  # a normal quiz can't be used
    student = user("kid@example.com")
    assert student.post("/api/v1/admin/competitions", json=body, headers=csrf(student)).status_code == 403
    assert student.get("/api/v1/admin/competitions").status_code == 403


def test_paper_hidden_from_normal_exams_and_drafts_hidden():
    admin, aid = setup_comp()
    s = user("learner@example.com")
    assert all(a["id"] != aid for a in s.get("/api/v1/exams/assessments").json())
    assert s.post(f"/api/v1/exams/assessments/{aid}/attempts", headers=csrf(s)).status_code == 404
    c = make_competition(admin, aid)
    assert s.get("/api/v1/competitions").json() == [] and s.get(f"/api/v1/competitions/{c['id']}").status_code == 404
    publish(admin, c["id"])
    listed = s.get("/api/v1/competitions").json()
    assert [x["phase"] for x in listed] == ["open"] and listed[0]["questions"] == 3 and listed[0]["entrants"] == 0


def test_one_try_answers_secret_until_end_then_ranked_results():
    admin, aid = setup_comp()
    c = publish(admin, make_competition(admin, aid)["id"])
    cid = c["id"]
    a = user("abebe@example.com")
    b = user("bethel@example.com")
    assert a.post(f"/api/v1/competitions/{cid}/start", headers=csrf(a)).status_code == 409  # must register first
    assert a.post(f"/api/v1/competitions/{cid}/register", json={"show_name": True}, headers=csrf(a)).json()["registered"] is True
    assert b.post(f"/api/v1/competitions/{cid}/register", json={}, headers=csrf(b)).status_code == 200
    ra = sit(a, cid, correct=True)
    assert ra["status"] == "submitted" and ra["score"] == 2
    assert all("correct_answer" not in q and "is_correct" not in q for q in ra["questions"])  # others are still competing
    assert a.post(f"/api/v1/competitions/{cid}/start", headers=csrf(a)).status_code == 409  # one try only
    sit(b, cid, correct=False)
    assert a.get(f"/api/v1/competitions/{cid}/results").status_code == 409  # not published
    assert admin.post(f"/api/v1/admin/competitions/{cid}/publish-results", headers=csrf(admin)).status_code == 409  # not ended yet
    end_now(cid)
    assert admin.post(f"/api/v1/admin/competitions/{cid}/publish-results", headers=csrf(admin)).json()["results_published"] is True
    res = a.get(f"/api/v1/competitions/{cid}/results").json()
    assert res["participants"] == 2
    assert [(r["rank"], r["score"]) for r in res["rows"]] == [(1, 2), (2, 0)]
    assert res["rows"][0]["is_me"] and res["my_row"]["rank"] == 1
    names = [r["name"] for r in res["rows"]]
    assert names[1] == "Participant" and "bethel" not in str(res).lower()  # Bethel did not choose to show her name
    att = a.get(f"/api/v1/exams/attempts/{ra['id']}").json()
    assert "correct_answer" in att["questions"][0] and att["questions"][0]["is_correct"] is True  # revealed after the end


def test_window_upcoming_closed_and_cancel():
    admin, aid = setup_comp()
    c = publish(admin, make_competition(admin, aid, start_in=timedelta(hours=1))["id"])
    s = user("early@example.com")
    assert s.post(f"/api/v1/competitions/{c['id']}/register", json={}, headers=csrf(s)).json()["phase"] == "upcoming"
    assert s.post(f"/api/v1/competitions/{c['id']}/start", headers=csrf(s)).status_code == 409
    end_now(c["id"])
    assert s.post(f"/api/v1/competitions/{c['id']}/register", json={}, headers=csrf(s)).status_code == 409
    assert s.post(f"/api/v1/competitions/{c['id']}/start", headers=csrf(s)).status_code == 409
    assert admin.post(f"/api/v1/admin/competitions/{c['id']}/cancel", headers=csrf(admin)).json()["phase"] == "cancelled"


def test_time_limit_never_runs_past_the_end():
    admin, aid = setup_comp(time_limit=90)
    c = publish(admin, make_competition(admin, aid, length=timedelta(minutes=30))["id"])
    s = user("timed@example.com")
    s.post(f"/api/v1/competitions/{c['id']}/register", json={}, headers=csrf(s))
    att = s.post(f"/api/v1/competitions/{c['id']}/start", headers=csrf(s)).json()
    assert datetime.fromisoformat(att["due_at"]) <= datetime.fromisoformat(c["ends_at"])


def test_children_need_guardian_grade_range_and_are_never_named():
    admin, aid = setup_comp()
    c = publish(admin, make_competition(admin, aid)["id"])  # Grades 6–8
    mum = parent_client()
    child = create_child(mum)  # Grade 3, active guardian link
    kid = child_login()
    r = kid.post(f"/api/v1/competitions/{c['id']}/register", json={}, headers=csrf(kid))
    assert r.status_code == 403 and "Grades 6–8" in r.json()["detail"]
    with SessionLocal() as db:
        db.query(StudentProfile).filter(StudentProfile.user_id == child["id"]).update({"grade_level": 7})
        db.commit()
    r = kid.post(f"/api/v1/competitions/{c['id']}/register", json={"show_name": True}, headers=csrf(kid))
    assert r.status_code == 200, r.text
    assert r.json()["show_name"] is False  # children are never shown by name
    sit(kid, c["id"])
    end_now(c["id"])
    admin.post(f"/api/v1/admin/competitions/{c['id']}/publish-results", headers=csrf(admin))
    row = kid.get(f"/api/v1/competitions/{c['id']}/results").json()["rows"][0]
    assert row["name"] == "Grade 7 participant" and "Abel" not in row["name"]


def test_child_without_active_guardian_cannot_register():
    admin, aid = setup_comp()
    c = publish(admin, make_competition(admin, aid, grade_min=1, grade_max=12)["id"])
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    with SessionLocal() as db:
        db.query(ParentChildLink).filter(ParentChildLink.child_user_id == child["id"]).update({"status": "pending"})
        db.commit()
    assert kid.post(f"/api/v1/competitions/{c['id']}/register", json={}, headers=csrf(kid)).status_code == 403
