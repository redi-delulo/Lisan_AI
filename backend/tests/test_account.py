"""Download my data and delete my account (self and by a guardian)."""
from __future__ import annotations

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.ai import AIConversation
from app.models.marketplace import TutorDocument
from app.models.school import StoredFile
from app.models.user import User
from app.services.storage import get_storage
from tests.conftest import PASSWORD, csrf, make_client
from tests.test_family import child_login, create_child, parent_client
from tests.test_marketplace import book, live_tutor
from tests.test_membership import uid, use_ai
from tests.test_school import user


def login(email: str, password: str = PASSWORD):
    c = make_client()
    return c, c.post("/api/v1/auth/login", json={"login": email, "password": password})


def delete(c, password=PASSWORD, confirm="DELETE"):
    return c.post("/api/v1/me/delete", json={"password": password, "confirm": confirm}, headers=csrf(c))


def test_export_contains_my_data_and_no_secrets():
    s = user("s@example.com")
    use_ai(uid("s@example.com"), 2)
    r = s.get("/api/v1/me/export")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"] and r.headers["cache-control"] == "no-store"
    data = r.json()
    assert data["account"]["email"] == "s@example.com" and data["profile"]["full_name"] == "Selam Ahmed"
    assert len(data["ai_conversations"]) == 1 and len(data["ai_conversations"][0]["messages"]) == 2
    text = r.text.lower()
    assert "password" not in text and "argon2" not in text and "mfa_secret" not in text
    assert make_client().get("/api/v1/me/export").status_code == 401


def test_delete_my_account():
    admin, tc, tid = live_tutor()
    s = user("s@example.com")
    use_ai(uid("s@example.com"), 3)
    bid = book(s, tid).json()["id"]
    sid = uid("s@example.com")
    assert s.get("/api/v1/me/deletion-check").json() == {"can_delete": True, "problems": []}
    assert delete(s, confirm="yes").status_code == 422
    assert delete(s, password="wrong-password-1").status_code == 400
    assert delete(s).status_code == 204
    assert s.get("/api/v1/auth/me").status_code == 401  # signed out everywhere
    assert login("s@example.com")[1].status_code == 401
    with SessionLocal() as db:
        u = db.get(User, sid)
        assert (u.email, u.password_hash, u.is_active, u.profile.full_name) == (None, None, False, "Deleted user") and u.deleted_at is not None
        assert db.scalar(select(AIConversation.id).where(AIConversation.user_id == sid)) is None
    # The tutor sees the request was cancelled, without the student's name.
    tb = next(b for b in tc.get("/api/v1/bookings").json() if b["id"] == bid)
    assert tb["status"] == "cancelled" and tb["student_name"] == "Deleted" and tb["note"] == ""
    # The email address can be used again.
    assert user("s@example.com").get("/api/v1/auth/me").status_code == 200


def test_parent_deletes_child_first_and_children_cannot_delete_themselves():
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    assert kid.get("/api/v1/me/deletion-check").json()["can_delete"] is False
    assert kid.post("/api/v1/me/delete", json={"password": "abel-reads-2026", "confirm": "DELETE"}, headers=csrf(kid)).status_code == 403
    check = mum.get("/api/v1/me/deletion-check").json()
    assert check["can_delete"] is False and "child" in check["problems"][0]
    assert delete(mum).status_code == 409
    dad = parent_client("dad@example.com")
    assert dad.post(f"/api/v1/family/children/{child['id']}/delete", json={"password": PASSWORD, "confirm": "DELETE"}, headers=csrf(dad)).status_code == 404
    assert mum.post(f"/api/v1/family/children/{child['id']}/delete", json={"password": "nope-nope-1", "confirm": "DELETE"}, headers=csrf(mum)).status_code == 400
    assert mum.post(f"/api/v1/family/children/{child['id']}/delete", json={"password": PASSWORD, "confirm": "DELETE"}, headers=csrf(mum)).status_code == 204
    assert kid.get("/api/v1/auth/me").status_code == 401
    assert mum.get("/api/v1/family/children").json() == []
    assert delete(mum).status_code == 204


def test_tutor_deletion_removes_identity_documents():
    admin, tc, tid = live_tutor()
    with SessionLocal() as db:
        keys = [db.get(StoredFile, d.file_id).storage_key for d in db.scalars(select(TutorDocument))]
    assert keys and all(get_storage().read(k) for k in keys)
    assert delete(tc).status_code == 204
    with SessionLocal() as db:
        assert db.scalar(select(TutorDocument.id)) is None
    for k in keys:
        try:
            get_storage().read(k)
            raise AssertionError("document file still stored")
        except (OSError, FileNotFoundError):
            pass
    assert make_client().get("/api/v1/tutors").json() == []
