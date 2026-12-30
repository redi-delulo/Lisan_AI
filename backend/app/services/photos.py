"""Profile photos.

Every upload is decoded and re-drawn as a fresh 512×512 JPEG. This removes hidden data such as GPS
location and camera details, rejects files that are not real images, and stops "image bombs".
Who can see a photo: the person, their linked guardians (for children), and staff with users:read.
Photos are never shown on public pages.
"""
from __future__ import annotations

import io

from fastapi import HTTPException, status
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.family import ParentChildLink
from app.models.user import User
from app.services.storage import get_storage
from app.i18n import message_of

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000  # about 7,000 × 5,700; larger is refused before decoding
SIZE = 512
ALLOWED = {"JPEG", "PNG", "WEBP"}


class PhotoRejected(ValueError):
    pass


def process(data: bytes) -> bytes:
    if len(data) > MAX_BYTES:
        raise PhotoRejected("The photo is too large. Please choose one under 5 MB.")
    try:
        with Image.open(io.BytesIO(data), formats=sorted(ALLOWED)) as probe:
            fmt = probe.format
            w, h = probe.size
        if fmt not in ALLOWED:
            raise PhotoRejected("Please choose a JPG, PNG or WebP photo.")
        if w * h > MAX_PIXELS or w < 64 or h < 64:
            raise PhotoRejected("Please choose a photo between 64×64 and about 40 megapixels.")
        with Image.open(io.BytesIO(data), formats=sorted(ALLOWED)) as img:
            img.load()
            img = ImageOps.exif_transpose(img)  # keep the photo the right way up, then drop all metadata
            if img.mode not in ("RGB", "L"):
                background = Image.new("RGB", img.size, (255, 255, 255))
                background.paste(img.convert("RGBA"), mask=img.convert("RGBA").getchannel("A"))
                img = background
            img = ImageOps.fit(img.convert("RGB"), (SIZE, SIZE), method=Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=85, optimize=True)  # no exif/icc passed: nothing hidden is kept
            return out.getvalue()
    except PhotoRejected:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise PhotoRejected("This file is not a photo we can read. Please choose a JPG, PNG or WebP photo.") from None


def set_photo(db: Session, user: User, data: bytes) -> None:
    try:
        jpeg = process(data)
    except PhotoRejected as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message_of(e)) from None
    storage = get_storage()
    old = user.profile.photo_key
    user.profile.photo_key = storage.save(jpeg, ".jpg")
    user.profile.photo_version = (user.profile.photo_version or 0) + 1
    if old:
        try:
            storage.delete(old)
        except OSError:
            pass


def remove_photo(db: Session, user: User) -> None:
    key = user.profile.photo_key
    if key:
        try:
            get_storage().delete(key)
        except OSError:
            pass
    user.profile.photo_key = None
    user.profile.photo_version = (user.profile.photo_version or 0) + 1


def photo_url(user: User) -> str | None:
    p = user.profile
    return f"/api/v1/users/{user.id}/photo?v={p.photo_version}" if p and p.photo_key else None


def can_view(db: Session, viewer: User, viewer_can_read_users: bool, owner_id: str) -> bool:
    if viewer.id == owner_id:
        return True
    if viewer_can_read_users and (not get_settings().require_staff_mfa or viewer.mfa_enabled_at is not None):
        return True
    return db.scalar(select(ParentChildLink.id).where(ParentChildLink.parent_user_id == viewer.id, ParentChildLink.child_user_id == owner_id,
                                                       ParentChildLink.status == "active")) is not None
