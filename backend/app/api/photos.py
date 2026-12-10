"""Profile photos.

- PUT    /me/photo                         upload or replace your photo (multipart field "file")
- DELETE /me/photo                         remove it
- PUT    /family/children/{id}/photo       a guardian sets their child's photo; DELETE removes it
- GET    /users/{id}/photo                 the image; only the person, linked guardians and staff (users:read)
"""
from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.auth import build_me
from app.api.schemas import MeOut
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.services import audit, family, photos
from app.services.storage import get_storage

router = APIRouter(tags=["photos"])


async def _read(file: UploadFile, user_id: str) -> bytes:
    if not limiter.hit(f"photo:{user_id}", 20, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many photo changes. Please try again later.")
    return await file.read(photos.MAX_BYTES + 1)


@router.put("/me/photo", response_model=MeOut)
async def set_my_photo(request: Request, file: UploadFile = File(...), ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> MeOut:
    data = await _read(file, ctx.user.id)
    photos.set_photo(db, ctx.user, data)
    audit.record(db, "profile.photo_set", actor_user_id=ctx.user.id, target_type="user", target_id=ctx.user.id, request=request)
    db.commit()
    return build_me(db, ctx.user, ctx.roles)


@router.delete("/me/photo", response_model=MeOut)
def delete_my_photo(request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> MeOut:
    photos.remove_photo(db, ctx.user)
    audit.record(db, "profile.photo_removed", actor_user_id=ctx.user.id, target_type="user", target_id=ctx.user.id, request=request)
    db.commit()
    return build_me(db, ctx.user, ctx.roles)


def _child(db: Session, ctx: AuthContext, child_id: str) -> User:
    family.active_link(db, ctx.user.id, child_id)
    child = db.get(User, child_id)
    if child is None or child.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Child not found.")
    return child


@router.put("/family/children/{child_id}/photo")
async def set_child_photo(child_id: str, request: Request, file: UploadFile = File(...), ctx: AuthContext = Depends(require_permission("family:manage")),
                          db: Session = Depends(get_db)) -> dict:
    child = _child(db, ctx, child_id)
    data = await _read(file, ctx.user.id)
    photos.set_photo(db, child, data)
    audit.record(db, "profile.photo_set_by_guardian", actor_user_id=ctx.user.id, target_type="user", target_id=child_id, request=request)
    db.commit()
    return {"photo_url": photos.photo_url(child)}


@router.delete("/family/children/{child_id}/photo")
def delete_child_photo(child_id: str, request: Request, ctx: AuthContext = Depends(require_permission("family:manage")), db: Session = Depends(get_db)) -> dict:
    child = _child(db, ctx, child_id)
    photos.remove_photo(db, child)
    audit.record(db, "profile.photo_removed_by_guardian", actor_user_id=ctx.user.id, target_type="user", target_id=child_id, request=request)
    db.commit()
    return {"photo_url": None}


@router.get("/users/{user_id}/photo")
def get_photo(user_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> Response:
    owner = db.get(User, user_id)
    # Same answer for "no such user", "no photo" and "not allowed", so the endpoint can't be used to probe accounts.
    if owner is None or owner.profile is None or not owner.profile.photo_key or not photos.can_view(db, ctx.user, ctx.can("users:read"), user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No photo.")
    try:
        data = get_storage().read(owner.profile.photo_key)
    except OSError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No photo.") from None
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff",
                                                            "Content-Security-Policy": "default-src 'none'"})
