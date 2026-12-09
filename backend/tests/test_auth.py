from __future__ import annotations

from tests.conftest import PASSWORD, csrf, last_email_token, make_client, signup, verify


def test_signup_sets_secure_session_and_student_role(client):
    data = signup(client)
    assert data["user"]["roles"] == ["student"]
    assert data["user"]["email_verified"] is False
    assert "access_token" not in data or data["access_token"] is None
    set_cookie = client.cookies.get("lisan_session")
    assert set_cookie and set_cookie not in str(data)  # session token never in the body


def test_session_cookie_is_httponly(client):
    r = client.post("/api/v1/auth/signup", json={"full_name": "A B", "email": "a@example.com", "password": PASSWORD, "date_of_birth": "1990-01-01"})
    cookies = r.headers.get_list("set-cookie")
    session_cookie = next(c for c in cookies if c.startswith("lisan_session="))
    assert "HttpOnly" in session_cookie and "SameSite=lax" in session_cookie


def test_signup_rejects_privileged_role(client):
    r = client.post("/api/v1/auth/signup", json={"full_name": "Eve", "email": "eve@example.com", "password": PASSWORD, "role": "super_admin", "date_of_birth": "1990-01-01"})
    assert r.status_code == 422


def test_signup_rejects_weak_password_and_duplicate_email(client):
    r = client.post("/api/v1/auth/signup", json={"full_name": "Weak", "email": "w@example.com", "password": "short", "date_of_birth": "1990-01-01"})
    assert r.status_code == 422
    signup(client, "dup@example.com")
    r = make_client().post("/api/v1/auth/signup", json={"full_name": "Dup", "email": "DUP@example.com", "password": PASSWORD, "date_of_birth": "1990-01-01"})
    assert r.status_code == 409


def test_login_logout_flow(client):
    signup(client)
    c = make_client()
    assert c.post("/api/v1/auth/login", json={"login": "selam@example.com", "password": "wrong-password-1"}).status_code == 401
    r = c.post("/api/v1/auth/login", json={"login": "SELAM@example.com", "password": PASSWORD})
    assert r.status_code == 200
    assert c.get("/api/v1/auth/me").status_code == 200
    assert c.post("/api/v1/auth/logout", headers=csrf(c)).status_code == 204
    assert c.get("/api/v1/auth/me").status_code == 401


def test_login_error_is_same_for_unknown_email(client):
    signup(client)
    a = client.post("/api/v1/auth/login", json={"login": "selam@example.com", "password": "wrong-password-1"})
    b = client.post("/api/v1/auth/login", json={"login": "nobody@example.com", "password": "wrong-password-1"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_login_is_rate_limited(client):
    signup(client)
    codes = [client.post("/api/v1/auth/login", json={"login": "selam@example.com", "password": "nope-nope-1"}).status_code for _ in range(12)]
    assert 429 in codes


def test_csrf_required_for_cookie_mutations(client):
    signup(client)
    assert client.post("/api/v1/auth/logout").status_code == 403
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": "forged"}).status_code == 403
    assert client.post("/api/v1/auth/logout", headers=csrf(client)).status_code == 204


def test_mobile_bearer_login_skips_cookies(client):
    signup(client)
    c = make_client()
    r = c.post("/api/v1/auth/login", json={"login": "selam@example.com", "password": PASSWORD, "client": "mobile"})
    token = r.json()["access_token"]
    assert token and not c.cookies.get("lisan_session")
    fresh = make_client()
    assert fresh.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert fresh.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"}).status_code == 204
    assert fresh.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_email_verification_is_single_use(client):
    signup(client)
    token = last_email_token()
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 204
    assert client.get("/api/v1/auth/me").json()["user"]["email_verified"] is True
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 400


def test_password_reset_revokes_sessions_and_does_not_enumerate(client):
    signup(client)
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "ghost@example.com"})
    known = client.post("/api/v1/auth/forgot-password", json={"email": "selam@example.com"})
    assert unknown.status_code == known.status_code == 202 and unknown.json() == known.json()

    token = last_email_token()
    r = make_client().post("/api/v1/auth/reset-password", json={"token": token, "new_password": "brand-new-pass-7"})
    assert r.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401  # old session revoked
    c = make_client()
    assert c.post("/api/v1/auth/login", json={"login": "selam@example.com", "password": "brand-new-pass-7"}).status_code == 200
    assert make_client().post("/api/v1/auth/reset-password", json={"token": token, "new_password": "another-pass-8"}).status_code == 400


def test_change_password_requires_current_password(client):
    signup(client)
    verify(client)
    bad = client.post("/api/v1/auth/change-password", json={"current_password": "wrong-pass-1", "new_password": "next-pass-123"}, headers=csrf(client))
    assert bad.status_code == 400
    ok = client.post("/api/v1/auth/change-password", json={"current_password": PASSWORD, "new_password": "next-pass-123"}, headers=csrf(client))
    assert ok.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 200  # current session kept


def test_profile_update_own_only(client):
    signup(client)
    r = client.patch("/api/v1/me/profile", json={"full_name": "Selam A.", "country": "et", "proficiency_level": "intermediate"}, headers=csrf(client))
    assert r.status_code == 200
    assert r.json()["profile"]["country"] == "ET"
    # Unknown fields (e.g. trying to set roles) are rejected outright.
    r = client.patch("/api/v1/me/profile", json={"roles": ["super_admin"]}, headers=csrf(client))
    assert r.status_code == 422


def test_unauthenticated_requests_are_rejected(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/me").status_code == 401
    assert client.patch("/api/v1/me/profile", json={}).status_code == 401


def test_reading_preferences_saved_and_validated(client):
    signup(client)
    me = client.get("/api/v1/auth/me").json()["user"]["profile"]
    assert (me["ethiopic_font"], me["arabic_font"], me["text_size"]) == ("sans", "sans", "normal")
    r = client.patch("/api/v1/me/profile", json={"ethiopic_font": "abyssinica", "arabic_font": "naskh", "text_size": "large"}, headers=csrf(client))
    assert r.status_code == 200 and r.json()["profile"]["ethiopic_font"] == "abyssinica"
    assert client.patch("/api/v1/me/profile", json={"ethiopic_font": "comic-sans"}, headers=csrf(client)).status_code == 422
