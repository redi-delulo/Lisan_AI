"""2-step verification (TOTP) and its requirement for staff."""
from __future__ import annotations

import pyotp
from sqlalchemy import select

from app.core.db import SessionLocal
from app.models.user import User
from tests.conftest import PASSWORD, csrf, make_client, signup
from tests.test_rbac import grant


def enable_mfa(client) -> tuple[str, list[str]]:
    setup = client.post("/api/v1/auth/mfa/setup", headers=csrf(client)).json()
    assert setup["qr_svg_data_uri"].startswith("data:image/svg+xml")
    secret = setup["secret"]
    assert client.post("/api/v1/auth/mfa/enable", json={"code": "000000"}, headers=csrf(client)).status_code == 400
    r = client.post("/api/v1/auth/mfa/enable", json={"code": pyotp.TOTP(secret).now()}, headers=csrf(client))
    assert r.status_code == 200
    return secret, r.json()["recovery_codes"]


def test_secret_is_encrypted_at_rest(client):
    signup(client)
    secret, codes = enable_mfa(client)
    assert len(codes) == 8
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "selam@example.com"))
        assert secret not in (user.mfa_secret_encrypted or "")
        assert all(c not in str(user.mfa_recovery_hashes) for c in codes)


def next_code(secret: str) -> str:
    import time

    return pyotp.TOTP(secret).at(time.time() + 30)


def test_login_requires_code_after_enabling(client):
    signup(client)
    secret, codes = enable_mfa(client)
    c = make_client()
    r = c.post("/api/v1/auth/login", json={"login": "selam@example.com", "password": PASSWORD})
    assert r.json()["user"]["mfa_pending"] is True
    # A pending session can do nothing except verify / me / logout.
    assert c.get("/api/v1/me").status_code == 401
    assert c.get("/api/v1/auth/me").status_code == 200
    assert c.post("/api/v1/auth/mfa/verify", json={"code": "123456"}, headers=csrf(c)).status_code == 400
    # The code just used to turn 2-step on cannot be used again (each code works once)...
    assert c.post("/api/v1/auth/mfa/verify", json={"code": pyotp.TOTP(secret).now()}, headers=csrf(c)).status_code == 400
    # ...the next code works (one step of clock drift is allowed).
    r = c.post("/api/v1/auth/mfa/verify", json={"code": next_code(secret)}, headers=csrf(c))
    assert r.status_code == 200 and r.json()["user"]["mfa_pending"] is False
    assert c.get("/api/v1/me").status_code == 200


def test_recovery_code_works_once(client):
    signup(client)
    _, codes = enable_mfa(client)
    for expected in (200, 400):
        c = make_client()
        c.post("/api/v1/auth/login", json={"login": "selam@example.com", "password": PASSWORD})
        assert c.post("/api/v1/auth/mfa/verify", json={"code": codes[0]}, headers=csrf(c)).status_code == expected


def test_staff_admin_access_needs_mfa_and_staff_cannot_disable(client):
    signup(client, "admin@example.com")
    grant("admin@example.com", "platform_admin", mfa=False)
    assert client.get("/api/v1/admin/users").status_code == 403
    secret, _ = enable_mfa(client)
    assert client.get("/api/v1/admin/users").status_code == 200
    r = client.post("/api/v1/auth/mfa/disable", json={"password": PASSWORD, "code": pyotp.TOTP(secret).now()}, headers=csrf(client))
    assert r.status_code == 403


def test_student_can_disable_with_password_and_code(client):
    signup(client)
    secret, _ = enable_mfa(client)
    bad = client.post("/api/v1/auth/mfa/disable", json={"password": "wrong-pass-1", "code": pyotp.TOTP(secret).now()}, headers=csrf(client))
    assert bad.status_code == 400
    ok = client.post("/api/v1/auth/mfa/disable", json={"password": PASSWORD, "code": next_code(secret)}, headers=csrf(client))
    assert ok.status_code == 204
    assert client.get("/api/v1/auth/me").json()["user"]["mfa_enabled"] is False


def test_a_code_cannot_be_replayed_even_on_another_device(client):
    import time

    signup(client, "replay@example.com")
    secret, _ = enable_mfa(client)
    code = next_code(secret)
    a, b = make_client(), make_client()
    for c in (a, b):
        c.post("/api/v1/auth/login", json={"login": "replay@example.com", "password": PASSWORD})
    assert a.post("/api/v1/auth/mfa/verify", json={"code": code}, headers=csrf(a)).status_code == 200
    # Someone who saw the code (shoulder-surfing, a phishing page) cannot sign in with it.
    assert b.post("/api/v1/auth/mfa/verify", json={"code": code}, headers=csrf(b)).status_code == 400
    # Older codes are refused too once a newer one was used.
    assert b.post("/api/v1/auth/mfa/verify", json={"code": pyotp.TOTP(secret).at(time.time() - 30)}, headers=csrf(b)).status_code == 400
