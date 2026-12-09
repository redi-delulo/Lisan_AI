"""Authentication: sign-up, sign-in/out, email verification, password reset."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.schemas import (
    ChangePasswordIn,
    EmailIn,
    LoginIn,
    MeOut,
    ProfileOut,
    ResetPasswordIn,
    SessionOut,
    SignupIn,
    TokenIn,
)
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.core.security import (
    hash_password,
    hash_token,
    new_token,
    password_needs_rehash,
    validate_password_strength,
    verify_password,
)
from app.models.base import as_utc, utcnow
from app.models.rbac import Role, UserRole
from app.models.user import AuthToken, Profile, User, UserSession
from app.rbac.deps import AuthContext, current_auth, role_keys_for
from app.rbac.permissions import SELF_SERVICE_ROLES, permissions_for_roles
from app.services import audit
from app.services.mailer import send_email

router = APIRouter(prefix="/auth", tags=["auth"])

VERIFY_TTL = timedelta(hours=48)
RESET_TTL = timedelta(hours=1)
GENERIC_LOGIN_ERROR = "Email or password is not correct."


def _too_many() -> HTTPException:
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Please wait a few minutes and try again.")


def build_me(db: Session, user: User, roles: set[str] | None = None) -> MeOut:
    roles = roles if roles is not None else role_keys_for(db, user.id)
    p = user.profile
    return MeOut(
        id=user.id,
        email=user.email,
        email_verified=user.email_verified_at is not None,
        roles=sorted(roles),
        permissions=sorted(permissions_for_roles(roles)),
        profile=ProfileOut(
            full_name=p.full_name,
            preferred_language=p.preferred_language,
            learning_language=p.learning_language,
            proficiency_level=p.proficiency_level,
            country=p.country,
            time_zone=p.time_zone,
        ),
    )


def _issue_auth_token(db: Session, user: User, purpose: str, ttl: timedelta) -> str:
    # Invalidate earlier unused tokens of the same purpose.
    db.execute(
        update(AuthToken)
        .where(AuthToken.user_id == user.id, AuthToken.purpose == purpose, AuthToken.used_at.is_(None))
        .values(used_at=utcnow())
    )
    raw = new_token()
    now = utcnow()
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=hash_token(raw), created_at=now, expires_at=now + ttl))
    return raw


def _consume_auth_token(db: Session, raw: str, purpose: str) -> AuthToken:
    token = db.scalar(select(AuthToken).where(AuthToken.token_hash == hash_token(raw), AuthToken.purpose == purpose))
    if token is None or token.used_at is not None or as_utc(token.expires_at) <= utcnow():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This link is invalid or has expired. Please request a new one.")
    token.used_at = utcnow()
    return token


def _send_verification(db: Session, user: User) -> None:
    raw = _issue_auth_token(db, user, "verify_email", VERIFY_TTL)
    link = f"{get_settings().web_base_url}/verify-email?token={raw}"
    send_email(user.email, "Verify your Lisan AI Tutor account", f"Welcome to Lisan AI Tutor!\n\nVerify your email:\n{link}\n\nThis link expires in 48 hours.")


def _start_session(db: Session, user: User, request: Request, response: Response, client: str) -> SessionOut:
    settings = get_settings()
    raw = new_token()
    csrf = new_token()
    now = utcnow()
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(raw),
            csrf_token=csrf,
            created_at=now,
            expires_at=now + timedelta(hours=settings.session_ttl_hours),
            ip_address=audit.client_ip(request),
            user_agent=(request.headers.get("user-agent") or "")[:255],
        )
    )
    user.last_login_at = now
    me = build_me(db, user)
    if client == "mobile":
        return SessionOut(user=me, csrf_token=csrf, access_token=raw)

    max_age = settings.session_ttl_hours * 3600
    response.set_cookie(
        settings.session_cookie_name, raw, max_age=max_age, httponly=True,
        secure=settings.secure_cookies, samesite="lax", path="/",
    )
    # Readable by the web app so it can echo it in the X-CSRF-Token header.
    response.set_cookie(
        settings.csrf_cookie_name, csrf, max_age=max_age, httponly=False,
        secure=settings.secure_cookies, samesite="lax", path="/",
    )
    return SessionOut(user=me, csrf_token=csrf)


def _clear_cookies(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")


@router.post("/signup", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def signup(body: SignupIn, request: Request, response: Response, db: Session = Depends(get_db)) -> SessionOut:
    settings = get_settings()
    if not limiter.hit(f"signup:{audit.client_ip(request)}", settings.signup_per_hour_per_ip, 3600):
        raise _too_many()
    if body.role not in SELF_SERVICE_ROLES:  # defence in depth; schema already restricts it
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This role cannot be chosen at sign-up.")
    problem = validate_password_strength(body.password)
    if problem:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, problem)

    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists. Please sign in.")

    user = User(email=email, password_hash=hash_password(body.password))
    user.profile = Profile(
        full_name=body.full_name,
        preferred_language=body.preferred_language,
        learning_language=body.learning_language,
        time_zone=body.time_zone or "UTC",
    )
    db.add(user)
    db.flush()
    role = db.scalar(select(Role).where(Role.key == body.role))
    if role is None:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Roles are not set up. Run database migrations.")
    db.add(UserRole(user_id=user.id, role_id=role.id))
    db.flush()  # autoflush is off; make the role visible to build_me()
    audit.record(db, "auth.signup", actor_user_id=user.id, target_type="user", target_id=user.id, request=request, details={"role": body.role})
    _send_verification(db, user)
    result = _start_session(db, user, request, response, "web")
    db.commit()
    return result


@router.post("/login", response_model=SessionOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> SessionOut:
    settings = get_settings()
    email = body.email.lower()
    ip = audit.client_ip(request)
    if not (
        limiter.hit(f"login:ip:{ip}", settings.login_attempts_per_15min * 5, 900)
        and limiter.hit(f"login:email:{email}", settings.login_attempts_per_15min, 900)
    ):
        raise _too_many()

    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(body.password, user.password_hash if user else None)
    if not user or not ok:
        audit.record(db, "auth.login_failed", target_type="user", target_id=user.id if user else None, request=request)
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, GENERIC_LOGIN_ERROR)
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is disabled. Please contact support.")
    if user.password_hash and password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)

    result = _start_session(db, user, request, response, body.client)
    audit.record(db, "auth.login", actor_user_id=user.id, target_type="user", target_id=user.id, request=request, details={"client": body.client})
    db.commit()
    return result


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> Response:
    session = db.get(UserSession, ctx.session.id)
    if session:
        session.revoked_at = utcnow()
    audit.record(db, "auth.logout", actor_user_id=ctx.user.id, request=request)
    db.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    _clear_cookies(response)
    return response


@router.get("/me", response_model=SessionOut)
def me(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> SessionOut:
    return SessionOut(user=build_me(db, ctx.user, ctx.roles), csrf_token=ctx.session.csrf_token)


@router.post("/verify-email", status_code=status.HTTP_204_NO_CONTENT)
def verify_email(body: TokenIn, request: Request, db: Session = Depends(get_db)) -> Response:
    token = _consume_auth_token(db, body.token, "verify_email")
    user = db.get(User, token.user_id)
    if user and user.email_verified_at is None:
        user.email_verified_at = utcnow()
        audit.record(db, "auth.email_verified", actor_user_id=user.id, request=request)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/resend-verification", status_code=status.HTTP_204_NO_CONTENT)
def resend_verification(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> Response:
    if not limiter.hit(f"verify:{ctx.user.id}", 3, 3600):
        raise _too_many()
    if ctx.user.email_verified_at is None:
        user = db.get(User, ctx.user.id)
        assert user is not None
        _send_verification(db, user)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(body: EmailIn, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    # Same answer whether or not the account exists (no account enumeration).
    message = {"message": "If an account exists for this email, we have sent a reset link."}
    email = body.email.lower()
    if not limiter.hit(f"forgot:{email}", 3, 3600) or not limiter.hit(f"forgot:ip:{audit.client_ip(request)}", 20, 3600):
        return message
    user = db.scalar(select(User).where(User.email == email))
    if user and user.is_active:
        raw = _issue_auth_token(db, user, "reset_password", RESET_TTL)
        link = f"{get_settings().web_base_url}/reset-password?token={raw}"
        send_email(user.email, "Reset your Lisan AI Tutor password", f"Use this link to choose a new password:\n{link}\n\nThis link expires in 1 hour. If you did not ask for this, you can ignore this email.")
        audit.record(db, "auth.password_reset_requested", target_type="user", target_id=user.id, request=request)
        db.commit()
    return message


def _revoke_all_sessions(db: Session, user_id: str, except_session_id: str | None = None) -> None:
    stmt = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if except_session_id:
        stmt = stmt.where(UserSession.id != except_session_id)
    db.execute(stmt.values(revoked_at=utcnow()))


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(body: ResetPasswordIn, request: Request, db: Session = Depends(get_db)) -> Response:
    problem = validate_password_strength(body.new_password)
    if problem:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, problem)
    token = _consume_auth_token(db, body.token, "reset_password")
    user = db.get(User, token.user_id)
    if user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This link is invalid or has expired. Please request a new one.")
    user.password_hash = hash_password(body.new_password)
    # Receiving the email proves ownership of the address.
    user.email_verified_at = user.email_verified_at or utcnow()
    _revoke_all_sessions(db, user.id)
    audit.record(db, "auth.password_reset", actor_user_id=user.id, request=request)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: ChangePasswordIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> Response:
    if not limiter.hit(f"chpw:{ctx.user.id}", 5, 900):
        raise _too_many()
    user = db.get(User, ctx.user.id)
    assert user is not None
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is not correct.")
    problem = validate_password_strength(body.new_password)
    if problem:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, problem)
    user.password_hash = hash_password(body.new_password)
    _revoke_all_sessions(db, user.id, except_session_id=ctx.session.id)
    audit.record(db, "auth.password_changed", actor_user_id=user.id, request=request)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
