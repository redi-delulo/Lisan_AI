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
    MfaCodeIn,
    MfaDisableIn,
    MfaEnabledOut,
    MfaSetupOut,
    ProfileOut,
    ReauthIn,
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
from app.models.family import StudentProfile
from app.models.user import AuthToken, Profile, User, UserSession
from app.rbac.deps import AuthContext, current_auth, role_keys_for, session_auth
from app.rbac.permissions import ROLES, SELF_SERVICE_ROLES, permissions_for_roles
from app.services import audit, family, mfa, photos
from app.services.mailer import send_email
from app.i18n import say, tx

router = APIRouter(prefix="/auth", tags=["auth"])

VERIFY_TTL = timedelta(hours=48)
RESET_TTL = timedelta(hours=1)
GENERIC_LOGIN_ERROR = tx("Email or password is not correct.")


def _too_many() -> HTTPException:
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Please wait a few minutes and try again.")


def build_me(db: Session, user: User, roles: set[str] | None = None, *, mfa_pending: bool = False) -> MeOut:
    roles = roles if roles is not None else role_keys_for(db, user.id)
    p = user.profile
    minor = family.is_minor(db, user.id)
    return MeOut(
        id=user.id,
        email=user.email,
        username=user.username,
        is_minor=minor,
        guardian_status=family.guardian_status(db, user.id) if minor else "none",
        mfa_enabled=user.mfa_enabled_at is not None,
        mfa_pending=mfa_pending,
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
            photo_url=photos.photo_url(user),
            ethiopic_font=p.ethiopic_font,
            arabic_font=p.arabic_font,
            text_size=p.text_size,
            weekly_report_email=p.weekly_report_email,
            study_reminder=p.study_reminder,
            study_reminder_hour=p.study_reminder_hour,
            study_reminder_email=p.study_reminder_email,
            data_saver=p.data_saver,
            high_contrast=p.high_contrast,
            easy_reading=p.easy_reading,
            reduce_motion=p.reduce_motion,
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


def send_guardian_invite(db: Session, child: User, guardian_email: str) -> None:
    """Create a pending link and email the guardian a one-time consent link (7 days)."""
    from app.models.family import ParentChildLink

    for old in db.scalars(select(ParentChildLink).where(ParentChildLink.child_user_id == child.id, ParentChildLink.status == "pending")):
        old.status = "revoked"
        old.revoked_at = utcnow()
        old.invite_token_hash = None
    raw = new_token()
    db.add(
        ParentChildLink(
            child_user_id=child.id,
            status="pending",
            consent_method="guardian_invite",
            invite_email=guardian_email.lower(),
            invite_token_hash=hash_token(raw),
            invite_expires_at=utcnow() + timedelta(days=7),
        )
    )
    db.flush()  # autoflush is off; make the pending link visible to build_me()
    link = f"{get_settings().web_base_url}/family-invite?token={raw}"
    send_email(
        guardian_email,
        f"{child.profile.full_name} wants to learn on Lisan AI Tutor",
        f"Hello,\n\n{child.profile.full_name} created a student account on Lisan AI Tutor and gave your email as their parent or guardian.\n"
        f"Because they are under 18, they need your approval before they can use the AI tutor.\n\n"
        f"To review and approve, open this link and sign in (or create a free parent account) with this email address:\n{link}\n\n"
        f"The link expires in 7 days. If you do not know this student, you can ignore this email.",
    )


def _send_verification(db: Session, user: User) -> None:
    raw = _issue_auth_token(db, user, "verify_email", VERIFY_TTL)
    link = f"{get_settings().web_base_url}/verify-email?token={raw}"
    send_email(user.email, "Verify your Lisan AI Tutor account", f"Welcome to Lisan AI Tutor!\n\nVerify your email:\n{link}\n\nThis link expires in 48 hours.")


def _start_session(db: Session, user: User, request: Request, response: Response, client: str) -> SessionOut:
    settings = get_settings()
    raw = new_token()
    csrf = new_token()
    now = utcnow()
    pending = user.mfa_enabled_at is not None
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(raw),
            csrf_token=csrf,
            created_at=now,
            expires_at=now + timedelta(hours=settings.session_ttl_hours),
            ip_address=audit.client_ip(request),
            user_agent=(request.headers.get("user-agent") or "")[:255],
            mfa_pending=pending,
            # Signing in counts as entering the password just now.
            reauth_at=None if pending else now,
        )
    )
    user.last_login_at = now
    me = build_me(db, user, mfa_pending=pending)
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

    age = family.age_of(body.date_of_birth)
    if age < 0 or age > 120:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please check your date of birth.")
    if body.role == "parent" and age < settings.adult_age:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Parent and guardian accounts are for adults (18 or older).")
    minor = body.role == "student" and age < settings.adult_age
    if minor and age < settings.min_self_signup_age:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            tx("Children under {age} need a parent to create their account. Ask your parent to sign up as a parent and add you.", age=settings.min_self_signup_age),
        )
    if minor and not body.guardian_email:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Students under 18 must give a parent or guardian's email address.")

    email = body.email.lower()
    if minor and body.guardian_email and body.guardian_email.lower() == email:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please use your parent or guardian's own email address.")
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
    if body.role == "student":
        db.add(StudentProfile(user_id=user.id, date_of_birth=body.date_of_birth, grade_level=body.grade_level))
    role_key = "child_student" if minor else body.role
    role = db.scalar(select(Role).where(Role.key == role_key))
    if role is None:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Roles are not set up. Run database migrations.")
    db.add(UserRole(user_id=user.id, role_id=role.id))
    db.flush()  # autoflush is off; make the role visible to build_me()
    from app.services import referrals
    invited = referrals.attach(db, user, body.ref)
    audit.record(db, "auth.signup", actor_user_id=user.id, target_type="user", target_id=user.id, request=request,
                 details={"role": role_key, **({"invited": True} if invited else {})})
    _send_verification(db, user)
    if minor and body.guardian_email:
        send_guardian_invite(db, user, body.guardian_email)
        audit.record(db, "family.guardian_invite_sent", actor_user_id=user.id, target_type="user", target_id=user.id, request=request)
    result = _start_session(db, user, request, response, "web")
    db.commit()
    return result


@router.post("/login", response_model=SessionOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> SessionOut:
    settings = get_settings()
    login_id = body.login.strip().lower()
    ip = audit.client_ip(request)
    if not (
        limiter.hit(f"login:ip:{ip}", settings.login_attempts_per_15min * 5, 900)
        and limiter.hit(f"login:id:{login_id}", settings.login_attempts_per_15min, 900)
    ):
        raise _too_many()

    column = User.email if "@" in login_id else User.username
    user = db.scalar(select(User).where(column == login_id))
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
def logout(request: Request, response: Response, ctx: AuthContext = Depends(session_auth), db: Session = Depends(get_db)) -> Response:
    session = db.get(UserSession, ctx.session.id)
    if session:
        session.revoked_at = utcnow()
    audit.record(db, "auth.logout", actor_user_id=ctx.user.id, request=request)
    db.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    _clear_cookies(response)
    return response


@router.get("/me", response_model=SessionOut)
def me(ctx: AuthContext = Depends(session_auth), db: Session = Depends(get_db)) -> SessionOut:
    return SessionOut(user=build_me(db, ctx.user, ctx.roles, mfa_pending=ctx.mfa_pending), csrf_token=ctx.session.csrf_token)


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
    if ctx.user.email_verified_at is None and ctx.user.email:
        user = db.get(User, ctx.user.id)
        assert user is not None
        _send_verification(db, user)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(body: EmailIn, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    # Same answer whether or not the account exists (no account enumeration).
    message = {"message": say("If an account exists for this email, we have sent a reset link.")}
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


# --- Re-authentication ----------------------------------------------------------
@router.post("/reauth", status_code=status.HTTP_204_NO_CONTENT)
def reauth(body: ReauthIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> Response:
    """Confirm the password before a sensitive change (valid for REAUTH_WINDOW_MINUTES)."""
    if not limiter.hit(f"reauth:{ctx.user.id}", 5, 900):
        raise _too_many()
    if not verify_password(body.password, ctx.user.password_hash):
        audit.record(db, "auth.reauth_failed", actor_user_id=ctx.user.id, request=request)
        db.commit()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Password is not correct.")
    session = db.get(UserSession, ctx.session.id)
    assert session is not None
    session.reauth_at = utcnow()
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 2-step verification ---------------------------------------------------------
def _is_staff(roles: set[str]) -> bool:
    return any(ROLES[r].administrative for r in roles if r in ROLES)


@router.post("/mfa/setup", response_model=MfaSetupOut)
def mfa_setup(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> MfaSetupOut:
    """Start setup: returns a QR code for an authenticator app. Not active until /mfa/enable."""
    if ctx.user.mfa_enabled_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "2-step verification is already on.")
    user = db.get(User, ctx.user.id)
    assert user is not None
    secret = mfa.new_secret()
    user.mfa_secret_encrypted = mfa.encrypt_secret(secret)
    db.commit()
    uri, svg = mfa.provisioning(secret, user.email or user.username or user.id)
    return MfaSetupOut(secret=secret, otpauth_uri=uri, qr_svg_data_uri=svg)


@router.post("/mfa/enable", response_model=MfaEnabledOut)
def mfa_enable(body: MfaCodeIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> MfaEnabledOut:
    if not limiter.hit(f"mfa:{ctx.user.id}", 10, 900):
        raise _too_many()
    user = db.get(User, ctx.user.id)
    assert user is not None
    secret = mfa.decrypt_secret(user.mfa_secret_encrypted or "")
    if user.mfa_enabled_at is not None or secret is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Start 2-step setup first.")
    if not mfa.use_code(user, secret, body.code):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That code is not correct. Check the time on your phone and try again.")
    plain, hashes = mfa.new_recovery_codes()
    user.mfa_enabled_at = utcnow()
    user.mfa_recovery_hashes = hashes
    audit.record(db, "auth.mfa_enabled", actor_user_id=user.id, request=request)
    db.commit()
    return MfaEnabledOut(recovery_codes=plain)


@router.post("/mfa/verify", response_model=SessionOut)
def mfa_verify(body: MfaCodeIn, request: Request, ctx: AuthContext = Depends(session_auth), db: Session = Depends(get_db)) -> SessionOut:
    """Second sign-in step: accepts an app code or a one-time recovery code."""
    if not ctx.mfa_pending:
        return SessionOut(user=build_me(db, ctx.user, ctx.roles), csrf_token=ctx.session.csrf_token)
    if not limiter.hit(f"mfa:{ctx.user.id}", 10, 900):
        raise _too_many()
    user = db.get(User, ctx.user.id)
    assert user is not None
    secret = mfa.decrypt_secret(user.mfa_secret_encrypted or "")
    ok = secret is not None and mfa.use_code(user, secret, body.code)
    used_recovery = False
    if not ok:
        remaining = mfa.use_recovery_code(user.mfa_recovery_hashes, body.code)
        if remaining is not None:
            user.mfa_recovery_hashes = remaining
            ok = used_recovery = True
    if not ok:
        audit.record(db, "auth.mfa_failed", actor_user_id=user.id, request=request)
        db.commit()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That code is not correct.")
    session = db.get(UserSession, ctx.session.id)
    assert session is not None
    session.mfa_pending = False
    session.reauth_at = utcnow()
    audit.record(db, "auth.mfa_verified", actor_user_id=user.id, request=request, details={"recovery_code": used_recovery})
    db.commit()
    return SessionOut(user=build_me(db, user, ctx.roles), csrf_token=session.csrf_token)


@router.post("/mfa/disable", status_code=status.HTTP_204_NO_CONTENT)
def mfa_disable(body: MfaDisableIn, request: Request, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> Response:
    if get_settings().require_staff_mfa and _is_staff(ctx.roles):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Staff accounts must keep 2-step verification on.")
    if not limiter.hit(f"mfa:{ctx.user.id}", 10, 900):
        raise _too_many()
    user = db.get(User, ctx.user.id)
    assert user is not None
    secret = mfa.decrypt_secret(user.mfa_secret_encrypted or "")
    if user.mfa_enabled_at is None or secret is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "2-step verification is not on.")
    if not verify_password(body.password, user.password_hash) or not mfa.use_code(user, secret, body.code):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Password or code is not correct.")
    user.mfa_enabled_at = None
    user.mfa_secret_encrypted = None
    user.mfa_recovery_hashes = None
    user.mfa_last_step = None
    audit.record(db, "auth.mfa_disabled", actor_user_id=user.id, request=request)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
