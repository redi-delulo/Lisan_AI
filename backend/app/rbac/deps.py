"""FastAPI dependencies for authentication, CSRF and permission checks.

Every protected route declares `Depends(require_permission("..."))` (or
`current_user`). There are no scattered role checks in route bodies.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import hash_token, tokens_equal
from app.models.base import as_utc, utcnow
from app.models.rbac import Role, UserRole
from app.models.user import User, UserSession
from app.rbac.permissions import STAFF_PERMISSIONS, permissions_for_roles

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@dataclass
class AuthContext:
    user: User
    session: UserSession
    roles: set[str] = field(default_factory=set)
    permissions: set[str] = field(default_factory=set)
    via_cookie: bool = True
    mfa_pending: bool = False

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
    return AuthContext(
        user=user, session=session, roles=roles, permissions=permissions_for_roles(roles),
        via_cookie=via_cookie, mfa_pending=session.mfa_pending,
    )


def session_auth(ctx: AuthContext | None = Depends(optional_auth)) -> AuthContext:
    """Signed in, possibly still waiting for the 2-step code (used by /auth/me, /auth/mfa/verify, logout)."""
    if ctx is None:
        raise _unauthorized()
    return ctx


def current_auth(ctx: AuthContext = Depends(session_auth)) -> AuthContext:
    """Fully signed in (2-step code entered when required)."""
    if ctx.mfa_pending:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please enter your 2-step verification code.")
    return ctx


def require_recent_password(ctx: AuthContext = Depends(current_auth)) -> AuthContext:
    """Sensitive settings (e.g. parental controls) need the password re-entered recently."""
    window = timedelta(minutes=get_settings().reauth_window_minutes)
    if ctx.session.reauth_at is None or as_utc(ctx.session.reauth_at) < utcnow() - window:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Please confirm your password to change this setting.", headers={"X-Reauth-Required": "1"})
    return ctx


def require_permission(*permissions: str):
    """Dependency factory: the user must hold ALL listed permissions."""

    def checker(ctx: AuthContext = Depends(current_auth)) -> AuthContext:
        if not all(ctx.can(p) for p in permissions):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission to do this.")
        if get_settings().require_staff_mfa and STAFF_PERMISSIONS.intersection(permissions) and ctx.user.mfa_enabled_at is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Turn on 2-step verification in your profile to use admin tools.", headers={"X-MFA-Setup-Required": "1"})
        return ctx

    return checker
