"""FastAPI dependencies for authentication, CSRF and permission checks.

Every protected route declares `Depends(require_permission("..."))` (or
`current_user`). There are no scattered role checks in route bodies.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import hash_token, tokens_equal
from app.models.base import as_utc, utcnow
from app.models.rbac import Role, UserRole
from app.models.user import User, UserSession
from app.rbac.permissions import permissions_for_roles

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@dataclass
class AuthContext:
    user: User
    session: UserSession
    roles: set[str] = field(default_factory=set)
    permissions: set[str] = field(default_factory=set)
    via_cookie: bool = True

    def can(self, permission: str) -> bool:
        return permission in self.permissions


def role_keys_for(db: Session, user_id: str) -> set[str]:
    rows = db.scalars(select(Role.key).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user_id))
    return set(rows)


def _unauthorized() -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in.")


def _read_token(request: Request) -> tuple[str | None, bool]:
    """Return (token, via_cookie). Mobile apps use `Authorization: Bearer`."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None, False
    return request.cookies.get(get_settings().session_cookie_name), True


def optional_auth(request: Request, db: Session = Depends(get_db)) -> AuthContext | None:
    token, via_cookie = _read_token(request)
    if not token:
        return None
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if session is None or session.revoked_at is not None or as_utc(session.expires_at) <= utcnow():
        return None
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        return None

    # CSRF: cookie-authenticated state changes must echo the session's CSRF
    # token in a header. Bearer-token clients are not exposed to CSRF.
    if via_cookie and request.method not in SAFE_METHODS:
        sent = request.headers.get("x-csrf-token", "")
        if not sent or not tokens_equal(sent, session.csrf_token):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Security check failed. Please refresh the page.")

    roles = role_keys_for(db, user.id)
    return AuthContext(user=user, session=session, roles=roles, permissions=permissions_for_roles(roles), via_cookie=via_cookie)


def current_auth(ctx: AuthContext | None = Depends(optional_auth)) -> AuthContext:
    if ctx is None:
        raise _unauthorized()
    return ctx


def require_permission(*permissions: str):
    """Dependency factory: the user must hold ALL listed permissions."""

    def checker(ctx: AuthContext = Depends(current_auth)) -> AuthContext:
        if not all(ctx.can(p) for p in permissions):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to do this.")
        return ctx

    return checker
