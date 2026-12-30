"""Phone notifications (app.services.push): registering phones, what a push says, when it is sent, and the FCM client."""
from __future__ import annotations

import base64
import json

import httpx
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.core.db import SessionLocal
from app.models.push import PushDevice
from app.models.user import User
from app.services import push
from app.services.notices import TEMPLATES, notify
from tests.conftest import csrf
from tests.test_school import user

def uid(c) -> str:
    return c.get("/api/v1/auth/me").json()["user"]["id"]


TOKEN = "phone-token-" + "a" * 30


@pytest.fixture
def phones(monkeypatch):
    """A fake FCM: records what would be sent. Sends happen at once instead of in the background."""
    sent: list[tuple[str, dict]] = []
    replies: dict[str, str] = {}

    def fake(token: str, message: dict) -> str:
        sent.append((token, message))
        return replies.get(token, "ok")

    monkeypatch.setattr(push, "sender", fake)
    monkeypatch.setattr(push, "run", lambda job: job())
    return sent, replies


def register(c, token=TOKEN, lang="en", platform="android"):
    return c.post("/api/v1/push/devices", json={"token": token, "platform": platform, "lang": lang}, headers=csrf(c))


def send_notice(user_id: str, key="class.joined", **params):
    params = params or {"class_name": "Grade 3", "teacher": "Ato Kebede"}
    with SessionLocal() as db:
        notify(db, db.get(User, user_id), key, email=False, **params)


def test_without_firebase_phone_notifications_are_unavailable():
    c = user("nofcm@example.com")
    assert c.get("/api/v1/push/status").json() == {"available": False, "phones": 0}
    r = register(c)
    assert r.status_code == 503 and r.json()["detail"] == "Phone notifications are not available yet."
    send_notice(uid(c))  # notices still work
    assert c.get("/api/v1/notices").json()["unread"] == 1


def test_a_push_shows_only_the_translated_title_and_goes_after_the_commit(phones):
    sent, _ = phones
    c = user("pusher@example.com")
    assert c.get("/api/v1/push/status").json()["available"] is True
    assert register(c, lang="am").json() == {"ok": True}
    assert register(c, token="bad token!").status_code == 422
    send_notice(uid(c))
    assert len(sent) == 1
    token, msg = sent[0]
    assert token == TOKEN
    title = TEMPLATES["class.joined"][2]
    assert msg["notification"]["title"] == push.translate(title, "am") != title
    assert msg["notification"]["body"] == push.translate("Open Lisan to see it.", "am")
    # Nothing personal: no class name, teacher or other params anywhere in the push.
    assert "Grade 3" not in json.dumps(msg, ensure_ascii=False) and "Kebede" not in json.dumps(msg, ensure_ascii=False)
    assert msg["data"]["link"] == "classes"

    # A change that is rolled back sends nothing.
    with SessionLocal() as db:
        notify(db, db.get(User, uid(c)), "class.joined", email=False, commit=False, class_name="X", teacher="Y")
        db.rollback()
    assert len(sent) == 1


def test_pushes_stop_when_that_sign_in_ends_and_gone_phones_are_removed(phones):
    sent, replies = phones
    c = user("phones@example.com")
    register(c)
    other = user("phones2@example.com")
    # The same phone signs in to another account: it now belongs to that account only.
    register(other)
    other_id = uid(other)
    send_notice(uid(c))
    assert sent == []
    send_notice(other_id)
    assert [t for t, _ in sent] == [TOKEN]
    # Sign out: the phone gets nothing more and is removed.
    assert other.post("/api/v1/auth/logout", headers=csrf(other)).status_code == 204
    send_notice(other_id)
    assert len(sent) == 1
    with SessionLocal() as db:
        assert db.scalars(select(PushDevice)).all() == []
    # FCM says the app was removed from the phone: the phone is deleted.
    register(c, token="gone-token-" + "b" * 30)
    replies["gone-token-" + "b" * 30] = "gone"
    send_notice(uid(c))
    with SessionLocal() as db:
        assert db.scalars(select(PushDevice)).all() == []


def test_at_most_five_phones_and_removing_only_your_own(phones):
    c = user("many@example.com")
    for i in range(7):
        assert register(c, token=f"token-{i}-" + "c" * 30).status_code == 200
    with SessionLocal() as db:
        tokens = {d.token for d in db.scalars(select(PushDevice))}
    assert len(tokens) == 5 and "token-6-" + "c" * 30 in tokens and "token-0-" + "c" * 30 not in tokens
    stranger = user("stranger@example.com")
    stranger.post("/api/v1/push/devices/remove", json={"token": "token-6-" + "c" * 30}, headers=csrf(stranger))
    assert c.get("/api/v1/push/status").json()["phones"] == 5
    c.post("/api/v1/push/devices/remove", json={"token": "token-6-" + "c" * 30}, headers=csrf(c))
    assert c.get("/api/v1/push/status").json()["phones"] == 4


def test_push_texts_cover_every_notice_title():
    for lang in ("am", "ar"):
        for key, (_, _, title, _) in TEMPLATES.items():
            assert title in push.texts()[lang], f"{lang}: {key} title not translated (run node scripts/export-i18n-dart.mjs)"
        assert "Open Lisan to see it." in push.texts()[lang]


# --- The FCM client ---------------------------------------------------------------------------------------------

def _account(monkeypatch) -> rsa.RSAPrivateKey:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    raw = json.dumps({"type": "service_account", "project_id": "lisan-test", "client_email": "push@lisan-test.iam.gserviceaccount.com", "private_key": pem})
    monkeypatch.setattr(get_settings(), "fcm_service_account_json", SecretStr(raw))
    push._tokens.clear()
    monkeypatch.setattr(push, "_sleep", lambda s: None)
    return key


def _fake_fcm(monkeypatch, replies: list[httpx.Response]):
    calls: list[httpx.Request] = []

    def handle(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        if req.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": f"access-{len([c for c in calls if c.url.host == 'oauth2.googleapis.com'])}", "expires_in": 3600})
        return replies.pop(0)

    monkeypatch.setattr(push, "_http", lambda: httpx.Client(transport=httpx.MockTransport(handle)))
    return calls


def test_fcm_client_signs_in_sends_and_understands_the_answers(monkeypatch):
    key = _account(monkeypatch)
    assert push.available()
    calls = _fake_fcm(monkeypatch, [httpx.Response(503, headers={"Retry-After": "1"}), httpx.Response(200, json={"name": "m1"})])
    assert push.fcm_sender(TOKEN, {"notification": {"title": "Lesson update", "body": "Open Lisan to see it."}}) == "ok"
    oauth, first, second = calls
    # The sign-in is a JWT signed with the service account key.
    assertion = dict(x.split("=", 1) for x in oauth.content.decode().split("&"))["assertion"]
    header, claims, sig = assertion.split(".")
    pad = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))  # noqa: E731
    key.public_key().verify(pad(sig), f"{header}.{claims}".encode(), padding.PKCS1v15(), hashes.SHA256())
    body = json.loads(pad(claims))
    assert body["iss"] == "push@lisan-test.iam.gserviceaccount.com" and body["scope"].endswith("/auth/firebase.messaging")
    assert str(second.url) == "https://fcm.googleapis.com/v1/projects/lisan-test/messages:send"
    assert second.headers["Authorization"] == "Bearer access-1"
    assert json.loads(second.content)["message"]["token"] == TOKEN

    # The app was removed from the phone.
    _fake_fcm(monkeypatch, [httpx.Response(404, json={"error": {"status": "NOT_FOUND"}})])
    assert push.fcm_sender(TOKEN, {}) == "gone"
    # An expired access token is renewed once.
    calls = _fake_fcm(monkeypatch, [httpx.Response(401, json={"error": {"status": "UNAUTHENTICATED"}}), httpx.Response(200, json={})])
    assert push.fcm_sender(TOKEN, {}) == "ok"
    assert [c.url.host for c in calls] == ["fcm.googleapis.com", "oauth2.googleapis.com", "fcm.googleapis.com"]
    # Other refusals: not sent, the phone is kept.
    _fake_fcm(monkeypatch, [httpx.Response(403, json={"error": {"status": "PERMISSION_DENIED"}})])
    assert push.fcm_sender(TOKEN, {}) == "failed"


def test_a_broken_service_account_is_refused_in_production():
    with pytest.raises(ValueError, match="not valid JSON"):
        push.parse_service_account("{not json")
    with pytest.raises(ValueError, match="missing client_email, private_key"):
        push.parse_service_account(json.dumps({"project_id": "x"}))
    s = Settings(environment="production", database_url="postgresql://x/y", email_backend="resend", resend_api_key="k", secret_key="s" * 40,
                 fcm_service_account_json=json.dumps({"project_id": "x", "client_email": "a@b", "private_key": "nope"}))
    with pytest.raises(RuntimeError, match="FCM_SERVICE_ACCOUNT_JSON: private_key could not be read"):
        s.validate_for_production()


def test_pushes_are_sent_in_the_background_without_slowing_the_change(monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(push, "sender", lambda token, message: sent.append(token) or "ok")
    c = user("background@example.com")
    register(c)
    send_notice(uid(c))
    push.wait_idle()
    assert sent == [TOKEN]
