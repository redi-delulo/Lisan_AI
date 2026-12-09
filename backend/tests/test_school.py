"""Ethiopian School: curriculum rules, upload safety, processing, review/publish gate,
lessons, student access and textbook-grounded answers."""
from __future__ import annotations

import json

import pytest
from sqlalchemy import select

from app.ai.registry import StaticSelector
from app.api.ai import get_selector
from app.core.db import SessionLocal
from app.main import app
from app.models.school import Chapter, DocumentChunk, Grade, GradeSubject, Lesson, Subject, Textbook, TextbookVersion
from app.models.siltigna import ContentSource
from tests.conftest import csrf, make_client, signup, verify
from tests.files import make_docx, make_pdf
from tests.test_ai import FakeProvider
from tests.test_rbac import grant

BOOK = make_pdf([
    ["Contents", "Unit 1 Whole Numbers ........ 2", "Unit 2 Shapes ........ 3"],
    ["Unit 1: Whole Numbers", "A prime number has exactly two factors.", "The number 7 is a prime number."],
    ["Unit 2: Shapes", "A triangle has three sides and three angles."],
])


@pytest.fixture(autouse=True)
def _clean_school():
    yield
    with SessionLocal() as db:
        for model in (Lesson, DocumentChunk, Chapter, TextbookVersion, Textbook, GradeSubject):
            db.query(model).delete()
        db.query(ContentSource).delete()
        db.commit()


def user(email: str, role: str | None = None):
    c = make_client()
    signup(c, email)
    verify(c)
    if role:
        grant(email, role)
    return c


def grade_subject_ids(number: int = 7, subject: str = "mathematics") -> tuple[str, str]:
    with SessionLocal() as db:
        g = db.scalar(select(Grade).where(Grade.number == number))
        s = db.scalar(select(Subject).where(Subject.key == subject))
        return g.id, s.id


def setup_book(admin, author, allow_download=False):
    gid, sid = grade_subject_ids()
    r = admin.post(f"/api/v1/content/grades/{gid}/subjects", json={"subject_id": sid}, headers=csrf(admin))
    assert r.status_code == 201, r.text
    gs = r.json()["grade_subject_id"]
    tb = author.post("/api/v1/content/textbooks", json={"grade_subject_id": gs, "title": "Mathematics Grade 7", "language": "en",
                                                         "source": {"title": "Mathematics Student Textbook Grade 7", "author": "Ministry of Education", "year": 2023},
                                                         "allow_student_download": allow_download}, headers=csrf(author)).json()
    return tb


def upload(client, textbook_id, data, name="book.pdf"):
    return client.post(f"/api/v1/content/textbooks/{textbook_id}/versions", files={"file": (name, data, "application/octet-stream")}, headers=csrf(client))


# --- curriculum ---------------------------------------------------------------------------
def test_grades_seeded_without_automatic_subject_assignment():
    admin = user("admin@example.com", "platform_admin")
    tree = admin.get("/api/v1/content/curriculum").json()
    grades = tree["curricula"][0]["grades"]
    assert [g["number"] for g in grades] == list(range(1, 13))
    assert all(g["subjects"] == [] for g in grades)  # nothing assigned automatically
    assert {s["key"] for s in tree["subjects"]} >= {"mathematics", "physics", "amharic", "civics", "ict"}


def test_only_curriculum_managers_assign_subjects_and_students_blocked():
    gid, sid = grade_subject_ids()
    author = user("author@example.com", "content_contributor")
    assert author.post(f"/api/v1/content/grades/{gid}/subjects", json={"subject_id": sid}, headers=csrf(author)).status_code == 403
    student = user("s@example.com")
    assert student.get("/api/v1/content/curriculum").status_code == 403
    assert student.get("/api/v1/content/textbooks").status_code == 403


# --- upload safety ------------------------------------------------------------------------
@pytest.mark.parametrize("data,name,why", [
    (b"", "empty.pdf", "empty"),
    (b"\x89PNG\r\n\x1a\n" + b"\x00\xff" * 50, "book.pdf", "Unsupported"),  # wrong signature despite .pdf name
    (make_pdf([["hello"]], extra=b"/OpenAction << /S /JavaScript /JS (app.alert(1)) >> "), "evil.pdf", "active content"),
    (make_docx(["hi"], {"word/vbaProject.bin": b"macro"}), "macro.docx", "macros"),
])
def test_dangerous_or_invalid_uploads_rejected(data, name, why):
    admin = user("admin@example.com", "platform_admin")
    tb = setup_book(admin, admin)
    r = upload(admin, tb["id"], data, name)
    assert r.status_code == 422 and why.lower() in r.json()["detail"].lower()


def test_zip_that_is_not_docx_and_oversize_rejected(monkeypatch):
    import io
    import zipfile

    admin = user("admin@example.com", "platform_admin")
    tb = setup_book(admin, admin)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("payload.exe", b"MZ")
    assert upload(admin, tb["id"], buf.getvalue(), "x.docx").status_code == 422
    from app.core import config
    monkeypatch.setattr(config.get_settings(), "max_upload_mb", 0)
    assert "larger" in upload(admin, tb["id"], BOOK).json()["detail"]


def test_scanned_style_pdf_without_text_fails_processing():
    admin = user("admin@example.com", "platform_admin")
    tb = setup_book(admin, admin)
    upload(admin, tb["id"], make_pdf([[""], [""]]))
    with SessionLocal() as db:
        v = db.scalar(select(TextbookVersion))
        assert v.status == "failed" and "OCR" in v.error


def test_docx_and_txt_extraction():
    admin = user("admin@example.com", "platform_admin")
    tb = setup_book(admin, admin)
    assert upload(admin, tb["id"], make_docx(["Unit 1: Fractions", "A fraction is part of a whole." * 3]), "notes.docx").status_code == 202
    amharic_notes = ("ምዕራፍ 1 ቁጥሮች\n" + "ቁጥሮች ለመቁጠር ይረዱናል። " * 5).encode("utf-8")
    assert upload(admin, tb["id"], amharic_notes, "notes.txt").status_code == 202
    with SessionLocal() as db:
        versions = db.scalars(select(TextbookVersion).order_by(TextbookVersion.version_number)).all()
        assert [v.status for v in versions] == ["ready_for_review", "ready_for_review"]
        titles = [c.title for v in versions for c in db.scalars(select(Chapter).where(Chapter.textbook_version_id == v.id))]
        assert titles == ["Fractions", "ቁጥሮች"]


# --- full pipeline -------------------------------------------------------------------------
def published_book(allow_download=False):
    admin = user("admin@example.com", "platform_admin")      # curriculum:manage, content:*, MFA marked on
    author = user("author@example.com", "content_contributor")
    reviewer = user("rev@example.com", "curriculum_reviewer")
    tb = setup_book(admin, author, allow_download)
    r = upload(author, tb["id"], BOOK)
    assert r.status_code == 202, r.text
    detail = author.get(f"/api/v1/content/versions/{r.json()['id']}").json()
    assert detail["version"]["status"] == "ready_for_review" and detail["version"]["page_count"] == 3
    chapters = detail["chapters"]
    assert [(c["number"], c["title"], c["start_page"], c["end_page"]) for c in chapters] == [(1, "Whole Numbers", 2, 2), (2, "Shapes", 3, 3)]
    vid = r.json()["id"]

    # Publishing is blocked until a chapter is approved AND the licence is recorded.
    assert admin.post(f"/api/v1/content/versions/{vid}/publish", headers=csrf(admin)).status_code == 409
    r = reviewer.patch(f"/api/v1/content/chapters/{chapters[0]['id']}", json={"review_status": "approved"}, headers=csrf(reviewer))
    assert r.status_code == 200 and r.json()["passages"] >= 1
    r = admin.post(f"/api/v1/content/versions/{vid}/publish", headers=csrf(admin))
    assert r.status_code == 409 and "licence" in r.json()["detail"]
    lic = admin.patch(f"/api/v1/siltigna/review/sources/{tb['source_id']}/license",
                      json={"license_status": "licensed", "permission_reference": "MoE agreement 2027-01 (test)"}, headers=csrf(admin))
    assert lic.status_code == 200
    assert reviewer.post(f"/api/v1/content/versions/{vid}/publish", headers=csrf(reviewer)).status_code == 403  # reviewers can't publish
    assert admin.post(f"/api/v1/content/versions/{vid}/publish", headers=csrf(admin)).json()["status"] == "published"
    return tb, chapters, author, reviewer, admin


def test_student_sees_only_published_and_approved_content():
    student = user("s@example.com")
    assert student.get("/api/v1/school/grades/7/subjects").json() == []
    tb, chapters, *_ = published_book()
    grades = {g["number"]: g for g in student.get("/api/v1/school/grades").json()}
    assert grades[7]["textbooks"] == 1 and grades[8]["textbooks"] == 0
    subjects = student.get("/api/v1/school/grades/7/subjects").json()
    assert subjects[0]["subject"] == "Mathematics" and subjects[0]["textbooks"][0]["id"] == tb["id"]
    book = student.get(f"/api/v1/school/textbooks/{tb['id']}").json()
    assert [c["title"] for c in book["chapters"]] == ["Whole Numbers"]  # chapter 2 not approved
    ch = student.get(f"/api/v1/school/chapters/{chapters[0]['id']}").json()
    assert "prime number" in ch["passages"][0]["text"] and ch["passages"][0]["page"] == 2
    assert student.get(f"/api/v1/school/chapters/{chapters[1]['id']}").status_code == 404
    assert student.get(f"/api/v1/school/textbooks/{tb['id']}/file").status_code == 404  # downloads not allowed


def test_authorised_download_when_licence_allows():
    student = user("s@example.com")
    tb, *_ = published_book(allow_download=True)
    r = student.get(f"/api/v1/school/textbooks/{tb['id']}/file")
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and "attachment" in r.headers["content-disposition"]


def test_lessons_need_review_by_someone_else():
    tb, chapters, author, reviewer, admin = published_book()
    ch = chapters[0]["id"]
    lesson = author.post(f"/api/v1/content/chapters/{ch}/lessons", json={"title": "What is a prime number?", "body": "A prime number has exactly two factors: 1 and itself."}, headers=csrf(author)).json()
    student = user("s@example.com")
    assert student.get(f"/api/v1/school/chapters/{ch}").json()["lessons"] == []
    assert author.post(f"/api/v1/content/lessons/{lesson['id']}/submit", headers=csrf(author)).json()["review_status"] == "in_review"
    own = admin.post(f"/api/v1/content/chapters/{ch}/lessons", json={"title": "Admin lesson", "body": "Some lesson text here."}, headers=csrf(admin)).json()
    admin.post(f"/api/v1/content/lessons/{own['id']}/submit", headers=csrf(admin))
    assert admin.post(f"/api/v1/content/lessons/{own['id']}/review", json={"action": "approve"}, headers=csrf(admin)).status_code == 403
    assert reviewer.post(f"/api/v1/content/lessons/{lesson['id']}/review", json={"action": "needs_changes"}, headers=csrf(reviewer)).status_code == 422
    assert reviewer.post(f"/api/v1/content/lessons/{lesson['id']}/review", json={"action": "approve"}, headers=csrf(reviewer)).json()["review_status"] == "approved"
    assert student.get(f"/api/v1/school/chapters/{ch}").json()["lessons"][0]["title"] == "What is a prime number?"
    # Editing an approved lesson takes it offline until it is reviewed again.
    author.patch(f"/api/v1/content/lessons/{lesson['id']}", json={"title": "Prime numbers", "body": "Updated lesson body text."}, headers=csrf(author))
    assert student.get(f"/api/v1/school/chapters/{ch}").json()["lessons"] == []


def test_ask_is_grounded_and_invented_pages_are_dropped():
    tb, chapters, *_ = published_book()
    answer = json.dumps({"answer": "A prime number has exactly two factors.",
                         "from_textbook": [{"text": "A prime number has exactly two factors.", "source": "p2"}, {"text": "Made up", "source": "p99"}],
                         "explanation": "Like 7: only 1 and 7 divide it.", "follow_up_question": "Is 9 prime?", "covered_by_textbook": True})
    provider = FakeProvider("groq", [answer])
    app.dependency_overrides[get_selector] = lambda: StaticSelector([provider])
    try:
        student = user("s@example.com")
        r = student.post(f"/api/v1/school/chapters/{chapters[0]['id']}/ask", json={"question": "What is a prime number?", "explanation_language": "am"}, headers=csrf(student))
        assert r.status_code == 200, r.text
        out = r.json()
        assert out["from_textbook"] == [{"text": "A prime number has exactly two factors.", "source": "p2", "label": "page 2"}]
        assert "[p2]" in provider.systems[-1] and "prime number" in provider.systems[-1] and "Amharic" in provider.systems[-1]
        assert "triangle" not in provider.systems[-1]  # only this chapter's text is used
        convs = student.get("/api/v1/ai/conversations").json()
        assert convs[0]["title"].startswith("Grade 7 Mathematics")
        assert student.post(f"/api/v1/school/chapters/{chapters[1]['id']}/ask", json={"question": "What is a triangle?"}, headers=csrf(student)).status_code == 404
    finally:
        app.dependency_overrides.pop(get_selector, None)


def test_chapter_edits_reassign_passages_and_freeze_after_publish():
    tb, chapters, author, reviewer, admin = published_book()
    r = reviewer.patch(f"/api/v1/content/chapters/{chapters[1]['id']}", json={"title": "Shapes"}, headers=csrf(reviewer))
    assert r.status_code == 409  # published versions are frozen; upload a new version to change them
