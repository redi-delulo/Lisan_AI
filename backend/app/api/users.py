"""The signed-in user's own account. Users can only ever reach their own record here."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.auth import build_me
from app.api.schemas import MeOut, ProfileUpdateIn, StrictModel
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.core.security import verify_password
from app.models.family import ParentChildLink
from app.models.rbac import Role, UserRole
from app.models.user import User
from app.rbac.deps import AuthContext, current_auth, require_permission
from app.services import account, audit
from app.services.family import is_minor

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


# --- Your data: export and deletion -----------------------------------------------------------------
@router.get("/export")
def export_my_data(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> JSONResponse:
    if not limiter.hit(f"export:{ctx.user.id}", 5, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "You can download your data 5 times a day.")
    data = account.export_data(db, ctx.user)
    audit.record(db, "account.exported", actor_user_id=ctx.user.id, target_type="user", target_id=ctx.user.id)
    db.commit()
    return JSONResponse(data, headers={"Content-Disposition": 'attachment; filename="lisan-my-data.json"', "Cache-Control": "no-store"})


@router.get("/deletion-check")
def deletion_check(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    problems = account.deletion_blockers(db, ctx.user)
    if is_minor(db, ctx.user.id) and _has_guardian(db, ctx.user.id):
        problems.insert(0, "Your parent or guardian manages this account. Ask them to delete it in Family.")
    return {"can_delete": not problems, "problems": problems}


class DeleteIn(StrictModel):
    password: str = Field(min_length=1, max_length=256)
    confirm: str = Field(max_length=16)


def _has_guardian(db: Session, user_id: str) -> bool:
    return db.scalar(select(ParentChildLink.id).where(ParentChildLink.child_user_id == user_id, ParentChildLink.status == "active").limit(1)) is not None


def _check_password(user: User, password: str) -> None:
    if not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That password is not correct.")


@router.post("/delete", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_account(body: DeleteIn, request: Request, response: Response, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> None:
    if not limiter.hit(f"delete:{ctx.user.id}", 5, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many tries. Please wait an hour.")
    if body.confirm != "DELETE":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Type DELETE to confirm.")
    user = db.get(User, ctx.user.id)
    assert user is not None
    _check_password(user, body.password)
    if is_minor(db, user.id) and _has_guardian(db, user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your parent or guardian manages this account. Ask them to delete it in Family.")
    if "super_admin" in ctx.roles:
        others = db.scalar(select(func.count(UserRole.id)).join(Role, Role.id == UserRole.role_id).where(Role.key == "super_admin", UserRole.user_id != user.id))
        if not others:
            raise HTTPException(status.HTTP_409_CONFLICT, "You are the only super administrator. Give the role to someone else first.")
    account.require_no_blockers(db, user)
    audit.record(db, "account.deleted", actor_user_id=user.id, target_type="user", target_id=user.id, request=request)
    account.delete_account(db, user)
    db.commit()
    s = get_settings()
    response.delete_cookie(s.session_cookie_name, path="/")
    response.delete_cookie(s.csrf_cookie_name, path="/")
