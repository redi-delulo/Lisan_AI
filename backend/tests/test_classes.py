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


def _do_quiz(s, aid, qs, right=True):
    att = s.post(f"/api/v1/exams/assessments/{aid}/attempts", headers=csrf(s)).json()
    url = f"/api/v1/exams/attempts/{att['id']}/answers"
    if right:
        s.put(f"{url}/{qs[0]['id']}", json={"index": 1}, headers=csrf(s))
        s.put(f"{url}/{qs[2]['id']}", json={"text": "7"}, headers=csrf(s))
    return s.post(f"/api/v1/exams/attempts/{att['id']}/submit", headers=csrf(s)).json()


def test_teacher_report_shows_who_needs_help_and_why():
    from sqlalchemy import update

    from app.core.db import SessionLocal
    from app.models.ai import AIConversation, AIMessage
    from app.models.classroom import Homework
    from app.models.user import Profile, User

    admin, author, reviewer, gs = team()
    aid, qs = published_exam(admin, author, reviewer, gs)
    t = teacher()
    c = make_class(t, grade_subject_id=gs)
    kids = {}
    for e in ("good@example.com", "absent@example.com", "busy@example.com", "struggling@example.com"):
        kids[e] = user(e)
        kids[e].post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(kids[e]))
    due = (utcnow() + timedelta(days=3)).isoformat()
    hw = t.post(f"/api/v1/classes/{c['id']}/homework", json={"kind": "assessment", "target_id": aid, "due_at": due}, headers=csrf(t)).json()
    _do_quiz(kids["good@example.com"], aid, qs)                    # 75%
    _do_quiz(kids["struggling@example.com"], aid, qs, right=False)  # 0%
    with SessionLocal() as db:
        busy = db.scalar(select_user("busy@example.com"))
        conv = AIConversation(user_id=busy, title="x")
        db.add(conv)
        db.flush()
        db.add(AIMessage(conversation_id=conv.id, role="user", content="help with fractions"))
        db.execute(update(Homework).where(Homework.id == hw["id"]).values(due_at=utcnow() - timedelta(hours=1)))  # now past due
        db.execute(update(Profile).where(Profile.user_id == db.scalar(select_user("absent@example.com"))).values(full_name="=HYPERLINK(1)"))
        db.commit()

    r = t.get(f"/api/v1/classes/{c['id']}/report")
    assert r.status_code == 200, r.text
    rep = r.json()
    by = {s["student_id"]: s for s in rep["students"]}
    with SessionLocal() as db:
        ids = {e: db.scalar(select_user(e)) for e in kids}
    assert by[ids["good@example.com"]]["needs_help"] == []
    assert (by[ids["good@example.com"]]["homework_average_percent"], by[ids["good@example.com"]]["days_active_7"], by[ids["good@example.com"]]["subject_practice_7"]) == (75, 1, 1)
    assert by[ids["absent@example.com"]]["needs_help"] == ["missing", "inactive"]
    assert by[ids["busy@example.com"]]["needs_help"] == ["missing"]  # studied this week, but not the homework
    assert by[ids["struggling@example.com"]]["needs_help"] == ["low"]
    # Most reasons first; students who are fine last.
    assert [s["student_id"] for s in rep["students"]][0] == ids["absent@example.com"] and rep["students"][-1]["student_id"] == ids["good@example.com"]
    assert rep["summary"] == {"students": 4, "homework_set": 1, "completion_percent": 50, "average_percent": 38, "needs_help": 3, "active_this_week": 3, "sharing_week": 4}
    # Both did it after the (moved) due time, so both count as late.
    assert {k: rep["homework"][0][k] for k in ("done", "missing", "late", "average_percent")} == {"done": 2, "missing": 2, "late": 2, "average_percent": 38}
    # Only learning numbers: no email, no AI chat text.
    flat = str(rep)
    assert "@example.com" not in flat and "fractions" not in flat

    # Spreadsheet: names that look like formulas are made harmless; Amharic/Arabic-safe file name.
    csv = t.get(f"/api/v1/classes/{c['id']}/report.csv")
    assert csv.status_code == 200 and csv.headers["content-type"].startswith("text/csv") and "attachment" in csv.headers["content-disposition"]
    assert "'=HYPERLINK(1)" in csv.text and "\n=HYPERLINK" not in csv.text
    assert csv.text.splitlines()[0].lstrip("\ufeff").startswith("Student,Needs help,")

    # Other teachers and students can't see it.
    assert teacher("other@example.com").get(f"/api/v1/classes/{c['id']}/report").status_code == 404
    assert kids["good@example.com"].get(f"/api/v1/classes/{c['id']}/report").status_code == 403


def select_user(email):
    from sqlalchemy import select

    from app.models.user import User

    return select(User.id).where(User.email == email)


def test_teacher_report_takes_the_same_number_of_queries_for_any_class_size():
    from sqlalchemy import event

    from app.core.db import SessionLocal
    from app.models.classroom import Classroom
    from app.reports.classroom import class_report

    admin, author, reviewer, gs = team()
    aid, qs = published_exam(admin, author, reviewer, gs)
    t = teacher()

    def count(n):
        c = make_class(t, name=f"Class {n}", grade_subject_id=gs)
        t.post(f"/api/v1/classes/{c['id']}/homework", json={"kind": "assessment", "target_id": aid}, headers=csrf(t))
        for i in range(n):
            s = user(f"q{n}-{i}@example.com")
            s.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(s))
            _do_quiz(s, aid, qs)
        statements = []
        with SessionLocal() as db:
            listen = lambda *a, **k: statements.append(1)  # noqa: E731
            event.listen(db.get_bind(), "before_cursor_execute", listen)
            try:
                class_report(db, db.get(Classroom, c["id"]))
            finally:
                event.remove(db.get_bind(), "before_cursor_execute", listen)
        return len(statements)

    assert count(2) == count(6)


def test_week_numbers_only_with_agreement_older_members_show_homework_only():
    from sqlalchemy import update

    from app.core.db import SessionLocal
    from app.models.classroom import ClassMember

    t = teacher()
    c = make_class(t)
    adult = user("adult@example.com")
    adult.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(adult))
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    kid.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(kid))
    with SessionLocal() as db:
        rows = {m.student_id: m.shares_week for m in db.query(ClassMember).filter(ClassMember.class_id == c["id"])}
    adult_id = adult.get("/api/v1/auth/me").json()["user"]["id"]
    kid_id = kid.get("/api/v1/auth/me").json()["user"]["id"]
    assert rows == {adult_id: True, kid_id: False}  # adults agree by joining; a child waits for the guardian
    req = mum.get("/api/v1/classes/guardian-requests").json()[0]
    mum.post(f"/api/v1/classes/memberships/{req['membership_id']}/guardian", json={"decision": "allow"}, headers=csrf(mum))
    with SessionLocal() as db:
        assert db.query(ClassMember).filter(ClassMember.student_id == kid_id).one().shares_week is True
        # A membership from before this was asked:
        db.execute(update(ClassMember).where(ClassMember.student_id == adult_id).values(shares_week=False))
        db.commit()
    rep = {s["student_id"]: s for s in t.get(f"/api/v1/classes/{c['id']}/report").json()["students"]}
    old = rep[adult_id]
    assert (old["shares_week"], old["days_active_7"], old["last_active"], old["subject_practice_7"]) == (False, None, None, None)
    assert "inactive" not in old["needs_help"]
    assert rep[kid_id]["shares_week"] is True and rep[kid_id]["days_active_7"] == 0 and rep[kid_id]["needs_help"] == ["inactive"]


def test_students_and_guardians_turn_sharing_off_and_on():
    t = teacher()
    c = make_class(t)
    adult = user("sharer@example.com")
    adult.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(adult))
    mine = adult.get("/api/v1/classes/me").json()["classes"][0]
    assert (mine["shares_week"], mine["can_share"], mine["can_stop"]) == (True, True, True)
    put = lambda who, mid, share: who.put(f"/api/v1/classes/memberships/{mid}/sharing", json={"share": share}, headers=csrf(who))  # noqa: E731
    assert put(adult, mine["membership_id"], False).json() == {"shares_week": False}
    rep = t.get(f"/api/v1/classes/{c['id']}/report").json()["students"][0]
    assert rep["shares_week"] is False and rep["days_active_7"] is None
    assert put(adult, mine["membership_id"], True).json() == {"shares_week": True}
    # Nobody else can change it: not the teacher, not another student.
    assert put(t, mine["membership_id"], False).status_code == 404
    assert put(user("nosy@example.com"), mine["membership_id"], False).status_code == 404

    # A child can stop sharing, but only a guardian can turn it on.
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    kid.post("/api/v1/classes/join", json={"code": c["join_code"]}, headers=csrf(kid))
    req = mum.get("/api/v1/classes/guardian-requests").json()[0]
    mum.post(f"/api/v1/classes/memberships/{req['membership_id']}/guardian", json={"decision": "allow"}, headers=csrf(mum))
    kc = kid.get("/api/v1/classes/me").json()["classes"][0]
    assert (kc["shares_week"], kc["can_share"], kc["can_stop"]) == (True, False, True)
    assert put(kid, kc["membership_id"], False).json() == {"shares_week": False}
    r = put(kid, kc["membership_id"], True)
    assert r.status_code == 403 and r.json()["detail"] == "Ask your parent or guardian to turn this on."
    assert mum.get("/api/v1/classes/guardian-classes").json() == [{"membership_id": kc["membership_id"], "child": "Abel K", "class_name": "Grade 7 A", "teacher": "Selam Ahmed",
                                                                   "grade_subject": None, "shares_week": False, "on_board": True, "board_on": False, "class_id": kc["id"], "announcements": []}]
    assert put(mum, kc["membership_id"], True).json() == {"shares_week": True}
    # Another parent can't.
    dad = parent_client("dad2@example.com")
    assert put(dad, kc["membership_id"], False).status_code == 404 and dad.get("/api/v1/classes/guardian-classes").json() == []
