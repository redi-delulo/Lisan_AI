"""The signed-in user's own account. Users can only ever reach their own record here."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.auth import build_me
from app.api.schemas import MeOut, ProfileUpdateIn
from app.core.db import get_db
from app.models.user import User
from app.rbac.deps import AuthContext, require_permission
from app.services import audit

router = APIRouter(prefix="/me", tags=["account"])


@router.get("", response_model=MeOut)
def read_me(ctx: AuthContext = Depends(require_permission("profile:read_own")), db: Session = Depends(get_db)) -> MeOut:
    return build_me(db, ctx.user, ctx.roles)


@router.patch("/profile", response_model=MeOut)
def update_profile(
    body: ProfileUpdateIn,
    request: Request,
    ctx: AuthContext = Depends(require_permission("profile:update_own")),
    db: Session = Depends(get_db),
) -> MeOut:
    user = db.get(User, ctx.user.id)
    assert user is not None
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    for key, value in changes.items():
        setattr(user.profile, key, value)
    audit.record(db, "profile.updated", actor_user_id=user.id, target_type="user", target_id=user.id, request=request, details={"fields": sorted(changes)})
    db.commit()
    return build_me(db, user, ctx.roles)
