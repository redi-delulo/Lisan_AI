"""Exam preparation: question review, publish gate, hidden answers, server-side marking,
time limits, locking, chapter practice, AI drafts, progress and the parent view."""
from __future__ import annotations

import json
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.ai.registry import StaticSelector
from app.api.ai import get_selector
from app.core.db import SessionLocal
from app.exams.service import InvalidQuestion, validate_question
from app.main import app
from app.models.base import utcnow
from app.models.exams import Attempt
from tests.conftest import csrf
from tests.test_ai import FakeProvider
from tests.test_family import child_login, create_child, parent_client
from tests.test_school import grade_subject_ids, published_book, user

Q = "/api/v1/content/questions"


def assign_math(admin) -> str:
    gid, sid = grade_subject_ids()
    r = admin.post(f"/api/v1/content/grades/{gid}/subjects", json={"subject_id": sid}, headers=csrf(admin))
    assert r.status_code == 201, r.text
    return r.json()["grade_subject_id"]


def approved_question(author, reviewer, gs, **kw) -> dict:
    body = {"grade_subject_id": gs, "kind": "single_choice", "stem": "Which number is prime?", "options": ["4", "7", "9"],
            "answer": {"index": 1}, "explanation": "7 has only two factors."} | kw
    r = author.post(Q, json=body, headers=csrf(author))
    assert r.status_code == 201, r.text
    qid = r.json()["id"]
    assert author.post(f"{Q}/{qid}/submit", headers=csrf(author)).json()["review_status"] == "in_review"
    r = reviewer.post(f"{Q}/{qid}/review", json={"decision": "approve"}, headers=csrf(reviewer))
    assert r.json()["review_status"] == "approved", r.text
    return r.json()


def team():
    admin = user("admin@example.com", "platform_admin")
    author = user("author@example.com", "content_contributor")
    reviewer = user("rev@example.com", "curriculum_reviewer")
    return admin, author, reviewer, assign_math(admin)


def published_exam(admin, author, reviewer, gs, *, time_limit=None, questions=None, kind="quiz"):
    qs = questions or [
        approved_question(author, reviewer, gs),
        approved_question(author, reviewer, gs, kind="true_false", stem="A triangle has four sides.", options=[], answer={"value": False}),
        approved_question(author, reviewer, gs, kind="short_answer", stem="What is 3 + 4?", options=[], answer={"accepted": ["7", "seven"]}),
    ]
    a = author.post("/api/v1/content/assessments", json={"grade_subject_id": gs, "title": "Grade 7 Maths quiz", "time_limit_minutes": time_limit,
                                                         "pass_percent": 60, "kind": kind}, headers=csrf(author)).json()
    r = author.put(f"/api/v1/content/assessments/{a['id']}/questions", json=[{"question_id": q["id"], "points": 1 if i else 2} for i, q in enumerate(qs)],
                   headers=csrf(author))
    assert r.status_code == 200 and r.json()["max_score"] == 4, r.text
    assert reviewer.post(f"/api/v1/content/assessments/{a['id']}/publish", headers=csrf(reviewer)).status_code == 403  # reviewers can't publish
    r = admin.post(f"/api/v1/content/assessments/{a['id']}/publish", headers=csrf(admin))
    assert r.json()["status"] == "published", r.text
    return a["id"], qs


# --- question rules --------------------------------------------------------------------------
@pytest.mark.parametrize("kind,options,answer", [
    ("single_choice", ["only one"], {"index": 0}),
    ("single_choice", ["A", "a "], {"index": 0}),
    ("single_choice", ["A", "B"], {"index": 2}),
    ("single_choice", ["A", "B"], {"index": True}),
    ("true_false", [], {"value": "yes"}),
    ("short_answer", [], {"accepted": ["  "]}),
    ("essay", [], {}),
])
def test_invalid_questions_rejected(kind, options, answer):
    with pytest.raises(InvalidQuestion):
        validate_question(kind, options, answer)


def test_review_rules_and_students_blocked():
    admin, author, reviewer, gs = team()
    student = user("s@example.com")
    assert student.get(Q).status_code == 403
    assert student.post(Q, json={"grade_subject_id": gs, "kind": "true_false", "stem": "x is y", "answer": {"value": True}}, headers=csrf(student)).status_code == 403
    q = author.post(Q, json={"grade_subject_id": gs, "kind": "true_false", "stem": "7 is prime.", "answer": {"value": True}}, headers=csrf(author)).json()
    assert reviewer.post(f"{Q}/{q['id']}/review", json={"decision": "approve"}, headers=csrf(reviewer)).status_code == 409  # not submitted yet
    author.post(f"{Q}/{q['id']}/submit", headers=csrf(author))
    assert admin.post(f"{Q}/{q['id']}/review", json={"decision": "needs_changes"}, headers=csrf(admin)).status_code == 422  # comment required
    # Authors who are also reviewers still can't approve their own work.
    own = admin.post(Q, json={"grade_subject_id": gs, "kind": "true_false", "stem": "9 is prime.", "answer": {"value": False}}, headers=csrf(admin)).json()
    admin.post(f"{Q}/{own['id']}/submit", headers=csrf(admin))
    assert admin.post(f"{Q}/{own['id']}/review", json={"decision": "approve"}, headers=csrf(admin)).status_code == 403
    # Approved, then edited → back to draft.
    reviewer.post(f"{Q}/{q['id']}/review", json={"decision": "approve"}, headers=csrf(reviewer))
    r = author.patch(f"{Q}/{q['id']}", json={"grade_subject_id": gs, "kind": "true_false", "stem": "7 is a prime number.", "answer": {"value": True}}, headers=csrf(author))
    assert r.json()["review_status"] == "draft"
    # Another contributor can't edit someone else's question.
    other = user("other@example.com", "content_contributor")
    assert other.patch(f"{Q}/{q['id']}", json={"grade_subject_id": gs, "kind": "true_false", "stem": "hacked", "answer": {"value": True}}, headers=csrf(other)).status_code == 403


def test_publish_needs_every_question_approved():
    admin, author, reviewer, gs = team()
    draft = author.post(Q, json={"grade_subject_id": gs, "kind": "true_false", "stem": "7 is prime.", "answer": {"value": True}}, headers=csrf(author)).json()
    a = author.post("/api/v1/content/assessments", json={"grade_subject_id": gs, "title": "Quiz"}, headers=csrf(author)).json()
    assert admin.post(f"/api/v1/content/assessments/{a['id']}/publish", headers=csrf(admin)).status_code == 409  # empty
    author.put(f"/api/v1/content/assessments/{a['id']}/questions", json=[{"question_id": draft["id"]}], headers=csrf(author))
    r = admin.post(f"/api/v1/content/assessments/{a['id']}/publish", headers=csrf(admin))
    assert r.status_code == 409 and "approved" in r.json()["detail"]
    student = user("s@example.com")
    assert student.get("/api/v1/exams/assessments").json() == []  # drafts are invisible
    assert student.post(f"/api/v1/exams/assessments/{a['id']}/attempts", headers=csrf(student)).status_code == 404


# --- taking an exam --------------------------------------------------------------------------
def test_answers_hidden_until_submit_then_marked_on_server():
    admin, author, reviewer, gs = team()
    aid, qs = published_exam(admin, author, reviewer, gs)
    s = user("s@example.com")
    cards = s.get("/api/v1/exams/assessments?grade=7").json()
    assert [(c["title"], c["questions"], c["max_score"], c["best_percent"]) for c in cards] == [("Grade 7 Maths quiz", 3, 4, None)]
    assert s.get("/api/v1/exams/assessments?grade=8").json() == []
    att = s.post(f"/api/v1/exams/assessments/{aid}/attempts", headers=csrf(s)).json()
    leaked = json.dumps(att)
    assert not ({"answer", "correct_answer", "explanation", "is_correct"} & {k for q in att["questions"] for k in q})
    assert "7 has only" not in leaked and "seven" not in leaked
    # Resume instead of a second attempt.
    assert s.post(f"/api/v1/exams/assessments/{aid}/attempts", headers=csrf(s)).json()["id"] == att["id"]
    url = f"/api/v1/exams/attempts/{att['id']}/answers"
    assert s.put(f"{url}/{qs[0]['id']}", json={"text": "7"}, headers=csrf(s)).status_code == 422  # wrong answer shape
    assert s.put(f"{url}/{qs[0]['id']}", json={"index": 1}, headers=csrf(s)).status_code == 204   # correct (2 points)
    assert s.put(f"{url}/{qs[1]['id']}", json={"value": True}, headers=csrf(s)).status_code == 204  # wrong
    assert s.put(f"{url}/{qs[2]['id']}", json={"text": "  SEVEN "}, headers=csrf(s)).status_code == 204  # correct after normalising
    # Someone else can't see or touch this attempt.
    eve = user("eve@example.com")
    assert eve.get(f"/api/v1/exams/attempts/{att['id']}").status_code == 404
    assert eve.put(f"{url}/{qs[0]['id']}", json={"index": 0}, headers=csrf(eve)).status_code == 404
    res = s.post(f"/api/v1/exams/attempts/{att['id']}/submit", headers=csrf(s)).json()
    assert (res["status"], res["score"], res["max_score"], res["percent"], res["passed"]) == ("submitted", 3, 4, 75, True)
    assert [q["is_correct"] for q in res["questions"]] == [True, False, True]
    assert res["questions"][1]["correct_answer"] == "False" and res["questions"][0]["explanation"] == "7 has only two factors."
    assert s.put(f"{url}/{qs[0]['id']}", json={"index": 0}, headers=csrf(s)).status_code == 409  # closed
    assert s.get("/api/v1/exams/assessments").json()[0]["best_percent"] == 75
    prog = s.get("/api/v1/exams/progress").json()
    assert (prog["attempts"], prog["questions_answered"], prog["correct"]) == (1, 3, 2)
    assert prog["subjects"][0] | {} == {"grade": 7, "subject": "Mathematics", "attempts": 1, "answered": 3, "correct": 2, "average_percent": 75, "last_percent": 75}


def test_time_limit_enforced_on_server():
    admin, author, reviewer, gs = team()
    aid, qs = published_exam(admin, author, reviewer, gs, time_limit=10)
    s = user("s@example.com")
    att = s.post(f"/api/v1/exams/assessments/{aid}/attempts", headers=csrf(s)).json()
    assert att["due_at"] is not None
    s.put(f"/api/v1/exams/attempts/{att['id']}/answers/{qs[0]['id']}", json={"index": 1}, headers=csrf(s))
    with SessionLocal() as db:
        a = db.get(Attempt, att["id"])
        a.due_at = utcnow() - timedelta(minutes=2)
        db.commit()
    r = s.put(f"/api/v1/exams/attempts/{att['id']}/answers/{qs[1]['id']}", json={"value": False}, headers=csrf(s))
    assert r.status_code == 409 and "Time is up" in r.json()["detail"]
    res = s.get(f"/api/v1/exams/attempts/{att['id']}").json()
    assert (res["status"], res["score"]) == ("expired", 2)  # saved answer still counts; late one does not


def test_used_questions_are_locked_and_can_be_retired():
    admin, author, reviewer, gs = team()
    aid, qs = published_exam(admin, author, reviewer, gs)
    body = {"grade_subject_id": gs, "kind": "single_choice", "stem": "Changed", "options": ["1", "2"], "answer": {"index": 0}}
    r = author.patch(f"{Q}/{qs[0]['id']}", json=body, headers=csrf(author))
    assert r.status_code == 409 and "Retire" in r.json()["detail"]
    assert author.put(f"/api/v1/content/assessments/{aid}/questions", json=[], headers=csrf(author)).status_code == 409  # published exam frozen
    assert reviewer.post(f"{Q}/{qs[0]['id']}/retire", headers=csrf(reviewer)).json()["review_status"] == "retired"


# --- chapter practice and AI drafts -------------------------------------------------------------
@pytest.fixture
def selector():
    holder: dict[str, list] = {"list": []}
    app.dependency_overrides[get_selector] = lambda: StaticSelector(holder["list"])
    yield holder
    app.dependency_overrides.pop(get_selector, None)


def test_ai_drafts_are_grounded_and_need_review_then_power_chapter_practice(selector):
    tb, chapters, author, reviewer, admin = published_book()
    ch = chapters[0]["id"]
    drafts = {"questions": [
        {"kind": "single_choice", "stem": "Which number is prime?", "options": ["4", "7", "8"], "answer_index": 1, "explanation": "7 has two factors.", "source": "p2"},
        {"kind": "true_false", "stem": "A prime has exactly two factors.", "answer_true": True, "source": "p2"},
        {"kind": "true_false", "stem": "Invented page", "answer_true": True, "source": "p99"},          # label we never supplied
        {"kind": "single_choice", "stem": "Broken", "options": ["1", "2"], "answer_index": 5, "source": "p2"},  # bad index
    ]}
    selector["list"] = [FakeProvider("gemini", [json.dumps(drafts)])]
    s = user("s@example.com")
    assert s.post(f"/api/v1/exams/chapters/{ch}/practice", headers=csrf(s)).status_code == 404  # nothing checked yet
    r = author.post(f"/api/v1/content/chapters/{ch}/draft-questions", json={"count": 4}, headers=csrf(author))
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["rejected"] == 2 and len(out["created"]) == 2
    assert all(q["origin"] == "ai_draft" and q["review_status"] == "draft" and q["source_page"] == 2 for q in out["created"])
    assert s.get(f"/api/v1/exams/chapters/{ch}/practice-available").json() == {"questions": 0}  # drafts never reach students
    for q in out["created"]:
        author.post(f"{Q}/{q['id']}/submit", headers=csrf(author))
        reviewer.post(f"{Q}/{q['id']}/review", json={"decision": "approve"}, headers=csrf(reviewer))
    att = s.post(f"/api/v1/exams/chapters/{ch}/practice", headers=csrf(s)).json()
    assert att["mode"] == "chapter_practice" and len(att["questions"]) == 2 and att["due_at"] is None
    # Unapproved chapter (2) can't be drafted from.
    assert author.post(f"/api/v1/content/chapters/{chapters[1]['id']}/draft-questions", json={}, headers=csrf(author)).status_code == 409


# --- parents -----------------------------------------------------------------------------------
def test_parent_sees_linked_childs_results_only():
    admin, author, reviewer, gs = team()
    aid, qs = published_exam(admin, author, reviewer, gs)
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    att = kid.post(f"/api/v1/exams/assessments/{aid}/attempts", headers=csrf(kid)).json()
    kid.put(f"/api/v1/exams/attempts/{att['id']}/answers/{qs[0]['id']}", json={"index": 1}, headers=csrf(kid))
    kid.post(f"/api/v1/exams/attempts/{att['id']}/submit", headers=csrf(kid))
    view = mum.get(f"/api/v1/family/children/{child['id']}/exams").json()
    assert view["progress"]["attempts"] == 1 and view["attempts"][0]["percent"] == 50
    other = parent_client("dad@example.com")
    assert other.get(f"/api/v1/family/children/{child['id']}/exams").status_code in (403, 404)
    with SessionLocal() as db:
        assert db.scalar(select(Attempt.score)) == 2


def test_attempt_times_are_sent_with_utc_offset():
    admin, author, reviewer, gs = team()
    aid, _qs = published_exam(admin, author, reviewer, gs, time_limit=10)
    s = user("s@example.com")
    att = s.post(f"/api/v1/exams/assessments/{aid}/attempts", headers=csrf(s)).json()
    again = s.get(f"/api/v1/exams/attempts/{att['id']}").json()  # read back from the database
    import re
    for key in ("started_at", "due_at", "server_now"):
        assert re.search(r"(Z|[+-]\d\d:\d\d)$", again[key]), again[key]  # explicit offset, never a bare local time
