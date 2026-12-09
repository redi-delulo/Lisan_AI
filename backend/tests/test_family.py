"""Guardian consent, child accounts, parental controls and their enforcement."""
from __future__ import annotations

import json
import re
from datetime import date

import pytest
from sqlalchemy import select

from app.ai.registry import StaticSelector
from app.api.ai import get_selector
from app.core.db import SessionLocal
from app.main import app
from app.models.audit import AuditLog
from app.services.family import age_on, within_hours
from app.services.mailer import OUTBOX
from tests.conftest import PASSWORD, csrf, make_client, signup, verify
from tests.test_ai import GOOD, FakeProvider


def years_ago(n: int) -> str:
    today = date.today()
    return today.replace(year=today.year - n).isoformat() if not (today.month == 2 and today.day == 29) else date(today.year - n, 2, 28).isoformat()


@pytest.fixture
def ai():
    provider = FakeProvider("gemini", [GOOD] * 50)
    app.dependency_overrides[get_selector] = lambda: StaticSelector([provider])
    yield provider
    app.dependency_overrides.pop(get_selector, None)


def parent_client(email="mum@example.com"):
    c = make_client()
    signup(c, email, role="parent", name="Amina Parent")
    verify(c)
    return c


def invite_token(to: str) -> str:
    mail = next(m for m in reversed(OUTBOX) if m["to"] == to and "family-invite" in m["text"])
    return re.search(r"token=([\w-]+)", mail["text"]).group(1)


# --- unit ------------------------------------------------------------------
def test_age_and_hours_rules():
    assert age_on(date(2010, 6, 15), date(2026, 6, 14)) == 15
    assert age_on(date(2010, 6, 15), date(2026, 6, 15)) == 16
    assert within_hours("16:00", "15:00", "19:00") and not within_hours("19:00", "15:00", "19:00")
    assert within_hours("23:30", "22:00", "06:00") and not within_hours("12:00", "22:00", "06:00")
    assert within_hours("03:00", None, None)


# --- sign-up age rules -------------------------------------------------------
def test_under_13_cannot_self_register(client):
    r = client.post("/api/v1/auth/signup", json={"full_name": "Little One", "email": "kid@example.com", "password": PASSWORD, "date_of_birth": years_ago(10), "guardian_email": "mum@example.com"})
    assert r.status_code == 422 and "parent" in r.json()["detail"]


def test_teen_needs_guardian_email_and_cannot_use_own(client):
    body = {"full_name": "Teen", "email": "teen@example.com", "password": PASSWORD, "date_of_birth": years_ago(15)}
    assert client.post("/api/v1/auth/signup", json=body).status_code == 422
    assert client.post("/api/v1/auth/signup", json={**body, "guardian_email": "teen@example.com"}).status_code == 422


def test_minor_cannot_sign_up_as_parent(client):
    r = client.post("/api/v1/auth/signup", json={"full_name": "Teen", "email": "t@example.com", "password": PASSWORD, "role": "parent", "date_of_birth": years_ago(16)})
    assert r.status_code == 422


def test_teen_signup_is_restricted_until_guardian_consents(client, ai):
    data = signup(client, "teen@example.com", dob=years_ago(15), guardian_email="mum@example.com")
    assert data["user"]["roles"] == ["child_student"]
    assert data["user"]["is_minor"] is True and data["user"]["guardian_status"] == "pending"
    verify(client)
    r = client.post("/api/v1/ai/conversations", json={}, headers=csrf(client))
    assert r.status_code == 403 and "parent or guardian" in r.json()["detail"]

    token = invite_token("mum@example.com")
    # Someone else's parent account cannot accept it.
    stranger = parent_client("stranger@example.com")
    assert stranger.post("/api/v1/family/invites/accept", json={"token": token}, headers=csrf(stranger)).status_code == 403

    mum = parent_client("mum@example.com")
    r = mum.post("/api/v1/family/invites/accept", json={"token": token}, headers=csrf(mum))
    assert r.status_code == 200, r.text
    assert r.json()["link_status"] == "active" and r.json()["consent_method"] == "guardian_invite"
    assert mum.post("/api/v1/family/invites/accept", json={"token": token}, headers=csrf(mum)).status_code == 400  # single use

    assert client.get("/api/v1/auth/me").json()["user"]["guardian_status"] == "active"
    assert client.post("/api/v1/ai/conversations", json={}, headers=csrf(client)).status_code == 201


def test_adult_student_is_not_restricted(client, ai):
    data = signup(client)
    assert data["user"]["is_minor"] is False and data["user"]["roles"] == ["student"]
    verify(client)
    assert client.post("/api/v1/ai/conversations", json={}, headers=csrf(client)).status_code == 201


# --- parent-created child accounts -------------------------------------------
def create_child(parent, username="abel.k", age=9):
    r = parent.post("/api/v1/family/children", json={
        "full_name": "Abel K", "username": username, "password": "abel-reads-2026", "date_of_birth": years_ago(age), "grade_level": 3,
    }, headers=csrf(parent))
    assert r.status_code == 201, r.text
    return r.json()


def child_login(username="abel.k", password="abel-reads-2026"):
    c = make_client()
    r = c.post("/api/v1/auth/login", json={"login": username, "password": password})
    assert r.status_code == 200, r.text
    return c


def test_parent_creates_child_who_signs_in_with_username_and_chats(ai):
    mum = parent_client()
    child = create_child(mum)
    assert child["age"] == 9 and child["link_status"] == "active" and child["consent_method"] == "parent_created"
    kid = child_login()
    me = kid.get("/api/v1/auth/me").json()["user"]
    assert me["username"] == "abel.k" and me["email"] is None and me["guardian_status"] == "active"
    conv = kid.post("/api/v1/ai/conversations", json={}, headers=csrf(kid)).json()["id"]
    assert kid.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "I has a cat."}, headers=csrf(kid)).status_code == 200

    # Parent sees activity and can read the conversation (audited).
    children = mum.get("/api/v1/family/children").json()
    assert children[0]["ai_messages_last_7_days"] == 1 and children[0]["conversations"] == 1
    convs = mum.get(f"/api/v1/family/children/{child['id']}/conversations").json()
    msgs = mum.get(f"/api/v1/family/children/{child['id']}/conversations/{convs[0]['id']}/messages").json()
    assert msgs[0]["content"] == "I has a cat."
    with SessionLocal() as db:
        assert "family.child_conversation_viewed" in set(db.scalars(select(AuditLog.action)))


def test_parent_cannot_create_adult_or_duplicate_username():
    mum = parent_client()
    r = mum.post("/api/v1/family/children", json={"full_name": "Big", "username": "big.one", "password": "abel-reads-2026", "date_of_birth": years_ago(19)}, headers=csrf(mum))
    assert r.status_code == 422
    create_child(mum)
    r = mum.post("/api/v1/family/children", json={"full_name": "Copy", "username": "abel.k", "password": "abel-reads-2026", "date_of_birth": years_ago(8)}, headers=csrf(mum))
    assert r.status_code == 409


def test_students_cannot_use_parent_endpoints(client):
    signup(client)
    verify(client)
    assert client.get("/api/v1/family/children").status_code == 403
    r = client.post("/api/v1/family/children", json={"full_name": "X Y", "username": "xy.zz", "password": "abel-reads-2026", "date_of_birth": years_ago(9)}, headers=csrf(client))
    assert r.status_code == 403


def test_unverified_parent_cannot_create_children(client):
    signup(client, "p@example.com", role="parent")
    assert client.get("/api/v1/family/children").status_code == 403


def test_other_parent_cannot_see_or_control_child(ai):
    mum = parent_client()
    child = create_child(mum)
    other = parent_client("other@example.com")
    assert other.get("/api/v1/family/children").json() == []
    assert other.get(f"/api/v1/family/children/{child['id']}").status_code == 404
    assert other.get(f"/api/v1/family/children/{child['id']}/conversations").status_code == 404
    other.post("/api/v1/auth/reauth", json={"password": PASSWORD}, headers=csrf(other))
    r = other.patch(f"/api/v1/family/children/{child['id']}/controls", json={"ai_chat_enabled": True}, headers=csrf(other))
    assert r.status_code == 404


# --- controls ------------------------------------------------------------------
def test_controls_need_recent_password_and_are_enforced(ai, monkeypatch):
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    url = f"/api/v1/family/children/{child['id']}/controls"

    # Sign-in counts as a fresh password check; simulate it going stale.
    from app.core import config
    monkeypatch.setattr(config.get_settings(), "reauth_window_minutes", 0)
    r = mum.patch(url, json={"ai_chat_enabled": False}, headers=csrf(mum))
    assert r.status_code == 403 and r.headers.get("x-reauth-required") == "1"
    monkeypatch.setattr(config.get_settings(), "reauth_window_minutes", 10)
    assert mum.post("/api/v1/auth/reauth", json={"password": "wrong-pass-1"}, headers=csrf(mum)).status_code == 400
    assert mum.post("/api/v1/auth/reauth", json={"password": PASSWORD}, headers=csrf(mum)).status_code == 204

    # Turn AI off -> child blocked.
    assert mum.patch(url, json={"ai_chat_enabled": False}, headers=csrf(mum)).json()["ai_chat_enabled"] is False
    r = kid.post("/api/v1/ai/conversations", json={}, headers=csrf(kid))
    assert r.status_code == 403 and "turned off" in r.json()["detail"]

    # Daily limit of 2 messages.
    mum.patch(url, json={"ai_chat_enabled": True, "daily_ai_messages": 2}, headers=csrf(mum))
    conv = kid.post("/api/v1/ai/conversations", json={}, headers=csrf(kid)).json()["id"]
    codes = [kid.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": f"hi {i}"}, headers=csrf(kid)).status_code for i in range(3)]
    assert codes == [200, 200, 403]

    # Allowed hours that exclude now (window of one minute that is not now).
    assert mum.patch(url, json={"allowed_start": "12:00"}, headers=csrf(mum)).status_code == 422  # both needed
    mum.patch(url, json={"daily_ai_messages": 50, "allowed_start": "03:00", "allowed_end": "03:01"}, headers=csrf(mum))
    from app.services import family as fam
    monkeypatch.setattr(fam, "within_hours", lambda *a: False)
    r = kid.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "hi"}, headers=csrf(kid))
    assert r.status_code == 403 and "open from" in r.json()["detail"]


def test_child_cannot_change_own_controls_or_role():
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    r = kid.patch(f"/api/v1/family/children/{child['id']}/controls", json={"ai_chat_enabled": True}, headers=csrf(kid))
    assert r.status_code == 403
    r = kid.patch("/api/v1/me/profile", json={"date_of_birth": "1990-01-01"}, headers=csrf(kid))
    assert r.status_code == 422


def test_parent_resets_child_password_and_unlink_rules():
    mum = parent_client()
    child = create_child(mum)
    kid = child_login()
    r = mum.post(f"/api/v1/family/children/{child['id']}/password", json={"new_password": "new-abel-pass-9"}, headers=csrf(mum))
    assert r.status_code == 204
    assert kid.get("/api/v1/auth/me").status_code == 401  # child's sessions revoked
    child_login(password="new-abel-pass-9")
    # The only guardian of a parent-created account cannot unlink and orphan it.
    assert mum.post(f"/api/v1/family/children/{child['id']}/unlink", headers=csrf(mum)).status_code == 409


def test_guardian_can_unlink_invited_teen(client):
    signup(client, "teen@example.com", dob=years_ago(16), guardian_email="mum@example.com")
    mum = parent_client("mum@example.com")
    child = mum.post("/api/v1/family/invites/accept", json={"token": invite_token("mum@example.com")}, headers=csrf(mum)).json()
    assert mum.post(f"/api/v1/family/children/{child['id']}/unlink", headers=csrf(mum)).status_code == 204
    assert client.get("/api/v1/auth/me").json()["user"]["guardian_status"] == "none"


def test_teen_can_resend_invite_but_adult_cannot(client):
    signup(client, "teen@example.com", dob=years_ago(14), guardian_email="old@example.com")
    r = client.post("/api/v1/family/guardian-invite", json={"guardian_email": "dad@example.com"}, headers=csrf(client))
    assert r.status_code == 202
    old_token = invite_token("old@example.com")
    old = parent_client("old@example.com")
    assert old.post("/api/v1/family/invites/accept", json={"token": old_token}, headers=csrf(old)).status_code == 400  # superseded
    adult = make_client()
    signup(adult, "adult@example.com")
    assert adult.post("/api/v1/family/guardian-invite", json={"guardian_email": "x@example.com"}, headers=csrf(adult)).status_code == 400


def test_family_actions_are_audited():
    mum = parent_client()
    child = create_child(mum)
    mum.patch(f"/api/v1/family/children/{child['id']}/controls", json={"daily_ai_messages": 10}, headers=csrf(mum))
    with SessionLocal() as db:
        actions = set(db.scalars(select(AuditLog.action)))
    assert {"family.child_created", "family.controls_updated"} <= actions
