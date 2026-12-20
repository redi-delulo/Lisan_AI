"""Regression tests for the security review (rc26)."""
from __future__ import annotations

from app.school.uploads import content_disposition
from tests.conftest import csrf
from tests.test_marketplace import PNG, PROFILE, upload_doc
from tests.test_school import user


def test_file_names_in_any_language_download_without_errors():
    tutor = user("tutor@example.com")
    assert tutor.put("/api/v1/tutors/me", json=PROFILE, headers=csrf(tutor)).status_code == 200
    doc = upload_doc(tutor, data=PNG, name="መታወቂያ.png").json()
    admin = user("admin@example.com", "platform_admin")
    r = admin.get(f"/api/v1/admin/tutors/documents/{doc['id']}/file")
    assert r.status_code == 200  # was a server error: the Amharic name could not go into the header
    cd = r.headers["content-disposition"]
    assert cd.startswith("inline; ") and "filename*=UTF-8''%E1%88%98" in cd


def test_header_cannot_be_split_by_a_file_name():
    v = content_disposition("attachment", 'x"\r\nSet-Cookie: a=b.pdf')
    assert "\r" not in v and "\n" not in v and v.count('"') == 2


def test_reviewers_cannot_approve_their_own_siltigna():
    from tests.test_siltigna import staff

    rev = staff()
    other = staff("rev2@example.com")
    r = rev.post("/api/v1/siltigna/suggestions", json={"prompt_key": "greet_hello", "siltigna_text": "OWN", "agree_to_license": True}, headers=csrf(rev))
    assert r.status_code == 201
    sid = r.json()["id"]
    assert rev.post(f"/api/v1/siltigna/review/suggestions/{sid}", json={"action": "accept"}, headers=csrf(rev)).status_code == 403
    entry = other.post(f"/api/v1/siltigna/review/suggestions/{sid}", json={"action": "accept"}, headers=csrf(other)).json()["entry_id"]
    assert rev.post(f"/api/v1/siltigna/review/entries/{entry}", json={"action": "approve"}, headers=csrf(rev)).status_code == 403
    assert other.post(f"/api/v1/siltigna/review/entries/{entry}", json={"action": "approve"}, headers=csrf(other)).status_code == 200


def test_content_creators_cannot_change_someone_elses_draft_exam():
    from tests.test_exams import team

    admin, author, reviewer, gs = team()
    a = author.post("/api/v1/content/assessments", json={"grade_subject_id": gs, "title": "Mine", "pass_percent": 50}, headers=csrf(author)).json()
    teacher = user("teach@example.com", "school_teacher")  # has content:create
    body = {"grade_subject_id": gs, "title": "Changed", "pass_percent": 50}
    assert teacher.patch(f"/api/v1/content/assessments/{a['id']}", json=body, headers=csrf(teacher)).status_code == 403
    assert teacher.put(f"/api/v1/content/assessments/{a['id']}/questions", json=[], headers=csrf(teacher)).status_code == 403
    assert author.patch(f"/api/v1/content/assessments/{a['id']}", json=body, headers=csrf(author)).status_code == 200


def test_too_large_requests_are_refused_before_reading():
    from tests.conftest import make_client

    c = make_client()
    big = "x" * (2 * 1024 * 1024)
    r = c.post("/api/v1/auth/login", content=('{"login":"a@b.co","password":"' + big + '"}').encode(), headers={"content-type": "application/json"})
    assert r.status_code == 413
    # Streamed (no Content-Length) is counted too.
    def gen():
        for _ in range(3):
            yield b"x" * (512 * 1024)
    r = c.post("/api/v1/auth/login", content=gen(), headers={"content-type": "application/json"})
    assert r.status_code == 413
    # Normal requests are not affected.
    assert c.post("/api/v1/auth/login", json={"login": "a@b.co", "password": "nope-nope-1"}).status_code == 401


def _postgres() -> bool:
    import os

    return (os.environ.get("TEST_DATABASE_URL") or "").startswith("postgresql")


def test_two_students_cannot_book_the_same_time_at_the_same_moment():
    """Real parallel requests. On PostgreSQL the tutor row lock makes the second one wait and then see the clash.
    (SQLite allows one writer at a time anyway.)"""
    import threading

    import pytest

    from tests.test_marketplace import book, first_open, live_tutor

    if not _postgres():
        pytest.skip("needs PostgreSQL for real parallel transactions")
    admin, tc, tid = live_tutor()
    a, b = user("a@example.com"), user("b@example.com")
    start = first_open(a, tid)
    results: list[int] = []
    gate = threading.Barrier(2)

    def go(c):
        gate.wait()
        results.append(book(c, tid, start).status_code)

    threads = [threading.Thread(target=go, args=(c,)) for c in (a, b)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [201, 409], results
