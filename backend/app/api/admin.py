"""Administration: users, roles and audit logs. Every action is permission-checked and audited."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.schemas import ActiveChangeIn, AdminUserOut, AuditOut, Page, RoleChangeIn
from app.core.db import get_db
from app.models.audit import AuditLog
from app.models.base import utcnow
from app.models.rbac import Role, UserRole
from app.models.user import Profile, User, UserSession
from app.rbac.deps import AuthContext, require_permission, role_keys_for
from app.rbac.permissions import ROLES
from app.services import audit

router = APIRouter(prefix="/admin", tags=["admin"])


def _user_out(db: Session, user: User) -> AdminUserOut:
    return AdminUserOut(
        id=user.id,
        email=user.email,
        full_name=user.profile.full_name,
        is_active=user.is_active,
        email_verified=user.email_verified_at is not None,
        roles=sorted(role_keys_for(db, user.id)),
        created_at=user.created_at,
    )


def _get_user(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    return user


@router.get("/users", response_model=Page)
def list_users(
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    ctx: AuthContext = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
) -> Page:
    stmt = select(User).join(Profile)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(User.email).like(like), func.lower(User.username).like(like), func.lower(Profile.full_name).like(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    users = db.scalars(stmt.order_by(User.created_at.desc()).limit(limit).offset(offset)).all()
    return Page(total=total, items=[_user_out(db, u) for u in users])


def _check_can_change_role(ctx: AuthContext, target: User, role_key: str) -> None:
    definition = ROLES.get(role_key)
    if definition is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown role.")
    if definition.administrative and not ctx.can("roles:assign_admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a super administrator can change administrative roles.")
    if not ctx.can("roles:assign"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to do this.")
    if target.id == ctx.user.id:
        # Prevent self-escalation and accidental self-lockout.
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot change your own roles.")


@router.post("/users/{user_id}/roles", response_model=AdminUserOut)
def grant_role(
    user_id: str,
    body: RoleChangeIn,
    request: Request,
    ctx: AuthContext = Depends(require_permission("roles:assign")),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    target = _get_user(db, user_id)
    _check_can_change_role(ctx, target, body.role)
    role = db.scalar(select(Role).where(Role.key == body.role))
    assert role is not None
    exists = db.scalar(select(UserRole.id).where(UserRole.user_id == target.id, UserRole.role_id == role.id))
    if not exists:
        db.add(UserRole(user_id=target.id, role_id=role.id, granted_by=ctx.user.id))
        audit.record(db, "rbac.role_granted", actor_user_id=ctx.user.id, target_type="user", target_id=target.id, request=request, details={"role": body.role})
        db.commit()
    return _user_out(db, target)


@router.delete("/users/{user_id}/roles/{role_key}", response_model=AdminUserOut)
def revoke_role(
    user_id: str,
    role_key: str,
    request: Request,
    ctx: AuthContext = Depends(require_permission("roles:assign")),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    target = _get_user(db, user_id)
    _check_can_change_role(ctx, target, role_key)
    role = db.scalar(select(Role).where(Role.key == role_key))
    assert role is not None
    link = db.scalar(select(UserRole).where(UserRole.user_id == target.id, UserRole.role_id == role.id))
    if link:
        db.delete(link)
        audit.record(db, "rbac.role_revoked", actor_user_id=ctx.user.id, target_type="user", target_id=target.id, request=request, details={"role": role_key})
        db.commit()
    return _user_out(db, target)


@router.patch("/users/{user_id}/active", response_model=AdminUserOut)
def set_active(
    user_id: str,
    body: ActiveChangeIn,
    request: Request,
    ctx: AuthContext = Depends(require_permission("users:update")),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    target = _get_user(db, user_id)
    if target.id == ctx.user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot disable your own account.")
    target_roles = role_keys_for(db, target.id)
    if any(ROLES[r].administrative for r in target_roles if r in ROLES) and not ctx.can("roles:assign_admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a super administrator can disable staff accounts.")
    target.is_active = body.is_active
    if not body.is_active:
        for session in db.scalars(select(UserSession).where(UserSession.user_id == target.id, UserSession.revoked_at.is_(None))):
            session.revoked_at = utcnow()
    audit.record(db, "user.activated" if body.is_active else "user.deactivated", actor_user_id=ctx.user.id, target_type="user", target_id=target.id, request=request)
    db.commit()
    return _user_out(db, target)


@router.get("/audit-logs", response_model=Page)
def list_audit_logs(
    action: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: AuthContext = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> Page:
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)).all()
    return Page(
        total=total,
        items=[AuditOut(id=r.id, actor_user_id=r.actor_user_id, action=r.action, target_type=r.target_type, target_id=r.target_id, details=r.details, created_at=r.created_at) for r in rows],
    )
