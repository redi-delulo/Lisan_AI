"""Profile photos: re-encoded (no hidden data), private to the person, guardians and staff."""
from __future__ import annotations

import io

from PIL import Image

from tests.conftest import csrf
from tests.test_family import create_child, parent_client
from tests.test_school import user


def jpeg_with_gps(size=(800, 600), color=(200, 30, 30)) -> bytes:
    img = Image.new("RGB", size, color)
    exif = Image.Exif()
    exif[0x010F] = "SecretCam"  # camera maker
    exif[0x8825] = {1: "N", 2: (9.0, 1.0, 30.0), 3: "E", 4: (38.0, 45.0, 0.0)}  # GPS
    out = io.BytesIO()
    img.save(out, format="JPEG", exif=exif)
    return out.getvalue()


def upload(s, data, name="me.jpg", path="/api/v1/me/photo"):
    return s.put(path, files={"file": (name, data, "image/jpeg")}, headers=csrf(s))


def test_upload_strips_hidden_data_and_makes_square():
    s = user("photo@example.com")
    assert s.get("/api/v1/auth/me").json()["user"]["profile"]["photo_url"] is None
    raw = jpeg_with_gps()
    assert b"SecretCam" in raw
    r = upload(s, raw)
    assert r.status_code == 200, r.text
    url = r.json()["profile"]["photo_url"]
    assert url.endswith("?v=1")
    img = s.get(url)
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg" and "private" in img.headers["cache-control"]
    assert b"SecretCam" not in img.content
    with Image.open(io.BytesIO(img.content)) as out:
        assert out.size == (512, 512) and not out.getexif()
    # Replacing bumps the version; removing clears it.
    assert upload(s, jpeg_with_gps(color=(0, 0, 255))).json()["profile"]["photo_url"].endswith("?v=2")
    r = s.delete("/api/v1/me/photo", headers=csrf(s))
    assert r.json()["profile"]["photo_url"] is None
    assert s.get(url).status_code == 404


def test_rejects_non_images_tiny_and_huge_files():
    s = user("bad@example.com")
    assert upload(s, b"%PDF-1.4 not a photo").status_code == 422
    assert upload(s, b"<svg xmlns='http://www.w3.org/2000/svg'/>", "x.svg").status_code == 422
    tiny = io.BytesIO(); Image.new("RGB", (20, 20)).save(tiny, format="PNG")
    assert upload(s, tiny.getvalue(), "t.png").status_code == 422
    assert upload(s, b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024 + 10)).status_code == 422
    gif = io.BytesIO(); Image.new("RGB", (100, 100)).save(gif, format="GIF")
    assert upload(s, gif.getvalue(), "a.gif").status_code == 422
    png = io.BytesIO(); Image.new("RGBA", (300, 200), (0, 0, 0, 0)).save(png, format="PNG")  # transparent → white background
    assert upload(s, png.getvalue(), "p.png").status_code == 200


def test_only_owner_guardian_and_staff_can_see():
    mum = parent_client()
    child = create_child(mum)
    r = upload(mum, jpeg_with_gps(), path=f"/api/v1/family/children/{child['id']}/photo")
    assert r.status_code == 200, r.text
    url = r.json()["photo_url"]
    assert mum.get(url).status_code == 200
    stranger = user("stranger@example.com")
    assert stranger.get(url).status_code == 404
    dad = parent_client("dad@example.com")
    assert upload(dad, jpeg_with_gps(), path=f"/api/v1/family/children/{child['id']}/photo").status_code == 404
    assert dad.delete(f"/api/v1/family/children/{child['id']}/photo", headers=csrf(dad)).status_code == 404
    assert mum.delete(f"/api/v1/family/children/{child['id']}/photo", headers=csrf(mum)).json() == {"photo_url": None}


def test_signed_out_cannot_fetch(client):
    s = user("own@example.com")
    url = upload(s, jpeg_with_gps()).json()["profile"]["photo_url"]
    assert client.get(url).status_code == 401


def test_account_deletion_removes_photo():
    from app.core.db import SessionLocal
    from app.models.user import Profile
    from app.services.storage import get_storage
    s = user("gone@example.com")
    upload(s, jpeg_with_gps())
    with SessionLocal() as db:
        key = db.query(Profile.photo_key).join(Profile.user).filter_by(email="gone@example.com").scalar()
    assert key and get_storage()._path(key).exists()
    r = s.post("/api/v1/me/delete", json={"password": "learn-arabic-2026", "confirm": "DELETE"}, headers=csrf(s))
    assert r.status_code == 204, r.text
    assert not get_storage()._path(key).exists()


def test_staff_with_user_access_can_see_but_only_with_two_step():
    from tests.test_rbac import grant
    s = user("member@example.com")
    url = upload(s, jpeg_with_gps()).json()["profile"]["photo_url"]
    no_2step = user("support@example.com")
    grant("support@example.com", "super_admin", mfa=False)
    assert no_2step.get(url).status_code == 404
    admin = user("admin2@example.com", role="super_admin")  # 2-step on
    assert admin.get(url).status_code == 200
