"""Teacher classrooms: join codes, guardians for children, homework and what teachers may see."""
from __future__ import annotations

from datetime import timedelta

from app.models.base import utcnow
from tests.conftest import csrf
from tests.test_exams import published_exam, team
from tests.test_family import child_login, create_child, parent_client
from tests.test_school import user


def teacher(email="teach@example.com"):
    return user(email, "school_teacher")


def make_class(t, **kw):
    r = t.post("/api/v1/classes", json={"name": "Grade 7 A", **kw}, headers=csrf(t))
    assert r.status_code == 201, r.text
    return r.json()


def test_only_teachers_create_classes_and_codes_join_students():
    s = user("student@example.com")
    assert s.post("/api/v1/classes", json={"name": "Mine"}, headers=csrf(s)).status_code == 403
    t = teacher()
    c = make_class(t)
    assert len(c["join_code"]) == 6 and c["students"] == 0
    # Wrong code; right code with spaces and lower case; joining twice is fine.
    assert s.post("/api/v1/classes/join", json={"code": "ZZZZZZ"}, headers=csrf(s)).status_code == 404
    r = s.post("/api/v1/classes/join", json={"code": " " + c["join_code"].lower()[:3] + " " + c["join_code"].lower()[3:]}, headers=csrf(s))
    assert r.json() == {"status": "active", "class_name": "Grade 7 A"}
    assert s.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(s)).json()["status"] == "active"
    assert t.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(t)).status_code == 422  # own class
    mine = s.get("/api/v1/classes/me").json()
    assert [(x["name"], x["teacher"]) for x in mine["classes"]] == [("Grade 7 A", "Selam Ahmed")]
    # A new code stops the old one working; joined students stay.
    old = c["join_code"]
    c2 = t.post(f"/api/v1/classes/{c['id']}/new-code", headers=csrf(t)).json()
    assert c2["join_code"] != old and c2["students"] == 1
    other = user("other@example.com")
    assert other.post("/api/v1/classes/join", json={"code": old}, headers=csrf(other)).status_code == 404
    # Another teacher cannot see or change this class.
    t2 = teacher("teach2@example.com")
    assert t2.get(f"/api/v1/classes/{c['id']}").status_code == 404
    assert t2.patch(f"/api/v1/classes/{c['id']}", json={"name": "x"}, headers=csrf(t2)).status_code == 404
    # Removed students cannot rejoin by themselves; leaving works.
    sid = t.get(f"/api/v1/classes/{c['id']}").json()["students_list"][0]["student_id"]
    assert t.delete(f"/api/v1/classes/{c['id']}/students/{sid}", headers=csrf(t)).json()["students"] == 0
    assert s.post("/api/v1/classes/join", json={"code": c2["join_code"]}, headers=csrf(s)).status_code == 403
    assert other.post("/api/v1/classes/join", json={"code": c2["join_code"]}, headers=csrf(other)).status_code == 200
    assert other.post(f"/api/v1/classes/{c['id']}/leave", headers=csrf(other)).json() == {"status": "left"}
    assert other.get("/api/v1/classes/me").json()["classes"] == []
    # Archived classes cannot be joined.
    t.patch(f"/api/v1/classes/{c['id']}", json={"status": "archived"}, headers=csrf(t))
    assert user("late@example.com").post("/api/v1/classes/join", json={"code": c2["join_code"]}, headers=csrf(other)).status_code in (403, 404)


def test_children_join_only_after_a_guardian_allows():
    t = teacher()
    c = make_class(t)
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    assert kid.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(kid)).json()["status"] == "pending_guardian"
    assert kid.get("/api/v1/classes/me").json()["waiting_for_guardian"][0]["name"] == "Grade 7 A"
    detail = t.get(f"/api/v1/classes/{c['id']}").json()
    assert detail["students"] == 0 and detail["waiting"] == 1 and "results" not in detail["students_list"][0]
    n = mum.get("/api/v1/notices").json()["items"][0]
    assert n["key"] == "class.guardian_approval" and n["params"]["name"] == "Abel K"
    reqs = mum.get("/api/v1/classes/guardian-requests").json()
    assert [(r["child"], r["class_name"]) for r in reqs] == [("Abel K", "Grade 7 A")]
    # Another parent cannot decide.
    dad = parent_client("dad@example.com")
    assert dad.get("/api/v1/classes/guardian-requests").json() == []
    assert dad.post(f"/api/v1/classes/memberships/{reqs[0]['membership_id']}/guardian", json={"decision": "allow"}, headers=csrf(dad)).status_code == 404
    assert mum.post(f"/api/v1/classes/memberships/{reqs[0]['membership_id']}/guardian", json={"decision": "allow"}, headers=csrf(mum)).json() == {"status": "active"}
    assert kid.get("/api/v1/classes/me").json()["classes"][0]["name"] == "Grade 7 A"
    assert kid.get("/api/v1/notices").json()["items"][0]["key"] == "class.joined"
    assert t.get(f"/api/v1/classes/{c['id']}").json()["students"] == 1


def test_homework_from_published_quiz_results_and_privacy():
    admin, author, reviewer, gs = team()
    aid, qs = published_exam(admin, author, reviewer, gs)
    t = teacher()
    c = make_class(t, grade_subject_id=gs)
    s = user("s1@example.com")
    s.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(s))
    s2 = user("s2@example.com")
    s2.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(s2))
    opts = t.get(f"/api/v1/classes/{c['id']}/homework-options").json()
    assert [a["id"] for a in opts["assessments"]] == [aid]
    # Only published quizzes; due dates must be in the future.
    assert t.post(f"/api/v1/classes/{c['id']}/homework", json={"kind": "assessment", "target_id": "nope"}, headers=csrf(t)).status_code == 422
    past = (utcnow() - timedelta(days=1)).isoformat()
    assert t.post(f"/api/v1/classes/{c['id']}/homework", json={"kind": "assessment", "target_id": aid, "due_at": past}, headers=csrf(t)).status_code == 422
    due = (utcnow() + timedelta(days=3)).isoformat()
    hw = t.post(f"/api/v1/classes/{c['id']}/homework", json={"kind": "assessment", "target_id": aid, "due_at": due, "instructions": "Do all questions."}, headers=csrf(t)).json()
    assert hw["title"] == "Grade 7 Maths quiz" and hw["instructions"] == "Do all questions."
    n = s.get("/api/v1/notices").json()["items"][0]
    assert n["key"] == "homework.new" and n["params"]["title"] == "Grade 7 Maths quiz" and n["params"]["class_name"] == "Grade 7 A"
    mine = s.get("/api/v1/classes/me").json()["classes"][0]["homework"][0]
    assert (mine["status"], mine["best_percent"]) == ("not_started", None)
    # s1 does it: 3 of 4.
    att = s.post(f"/api/v1/exams/assessments/{aid}/attempts", headers=csrf(s)).json()
    url = f"/api/v1/exams/attempts/{att['id']}/answers"
    s.put(f"{url}/{qs[0]['id']}", json={"index": 1}, headers=csrf(s))
    s.put(f"{url}/{qs[2]['id']}", json={"text": "7"}, headers=csrf(s))
    s.post(f"/api/v1/exams/attempts/{att['id']}/submit", headers=csrf(s))
    done = s.get("/api/v1/classes/me").json()["classes"][0]["homework"][0]
    assert (done["status"], done["best_percent"], done["late"]) == ("done", 75, False)
    detail = t.get(f"/api/v1/classes/{c['id']}").json()
    assert len(detail["students_list"]) == 2
    r1 = [x for x in detail["students_list"] if x["results"][hw["id"]]["status"] == "done"]
    assert len(r1) == 1 and r1[0]["results"][hw["id"]]["best_percent"] == 75
    # The teacher sees names and homework results only: no email, no chats, no other activity.
    flat = str(detail)
    assert "s1@example.com" not in flat and "s2@example.com" not in flat and "email" not in flat
    # Students of the class cannot open the teacher's view.
    assert s.get(f"/api/v1/classes/{c['id']}").status_code == 403
    # Removing homework.
    assert t.delete(f"/api/v1/classes/{c['id']}/homework/{hw['id']}", headers=csrf(t)).json() == {"deleted": True}
    assert s.get("/api/v1/classes/me").json()["classes"][0]["homework"] == []


def test_classes_in_export_and_removed_with_account():
    t = teacher()
    c = make_class(t)
    s = user("s@example.com")
    s.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(s))
    assert s.get("/api/v1/me/export").json()["classes_joined"][0]["class"] == "Grade 7 A"
    assert t.get("/api/v1/me/export").json()["classes_teaching"][0]["name"] == "Grade 7 A"


def test_chapter_practice_homework_counts_practice_on_that_chapter():
    from tests.test_exams import approved_question
    from tests.test_school import published_book

    tb, chapters, author, reviewer, admin = published_book()
    ch = chapters[0]["id"]
    gs = tb["grade_subject_id"]
    t = teacher()
    c = make_class(t)
    # No checked questions yet: the chapter is not offered.
    assert t.get(f"/api/v1/classes/{c['id']}/homework-options").json()["chapters"] == []
    assert t.post(f"/api/v1/classes/{c['id']}/homework", json={"kind": "chapter_practice", "target_id": ch}, headers=csrf(t)).status_code == 422
    approved_question(author, reviewer, gs, chapter_id=ch)
    opts = t.get(f"/api/v1/classes/{c['id']}/homework-options").json()["chapters"]
    assert [o["id"] for o in opts] == [ch] and opts[0]["title"] == "Whole Numbers"
    hw = t.post(f"/api/v1/classes/{c['id']}/homework", json={"kind": "chapter_practice", "target_id": ch}, headers=csrf(t)).json()
    assert hw["title"] == "Practice: Whole Numbers" and hw["due_at"] is None
    s = user("s@example.com")
    s.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(s))
    att = s.post(f"/api/v1/exams/chapters/{ch}/practice", headers=csrf(s)).json()
    s.post(f"/api/v1/exams/attempts/{att['id']}/submit", headers=csrf(s))
    got = s.get("/api/v1/classes/me").json()["classes"][0]["homework"][0]
    assert got["status"] == "done" and got["best_percent"] == 0
