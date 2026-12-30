from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, false, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimestampMixin


class User(IdMixin, TimestampMixin, Base):
    """An account. Personal details live in `profiles`; roles in `user_roles`."""

    __tablename__ = "users"
    __table_args__ = (Index("ix_users_created_at", "created_at"),)

    # Email is optional only for child accounts created by a parent (they sign in with a username).
    email: Mapped[str | None] = mapped_column(String(254), unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when the person deletes their account; the row stays (anonymised) so money records keep their links.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 2-step verification (TOTP). The secret is encrypted with SECRET_KEY.
    mfa_secret_encrypted: Mapped[str | None] = mapped_column(String(255))
    mfa_enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # SHA-256 hashes of unused one-time recovery codes.
    mfa_recovery_hashes: Mapped[list[str] | None] = mapped_column(JSON)
    mfa_last_step: Mapped[int | None] = mapped_column(Integer)  # last 2-step code's time step: each code works once

    profile: Mapped[Profile] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class Profile(IdMixin, TimestampMixin, Base):
    __tablename__ = "profiles"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    learning_language: Mapped[str | None] = mapped_column(String(16))
    proficiency_level: Mapped[str | None] = mapped_column(String(16))
    country: Mapped[str | None] = mapped_column(String(2))
    time_zone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    # Profile photo: a re-encoded square JPEG in file storage; version changes on every update (cache busting).
    photo_key: Mapped[str | None] = mapped_column(String(80))
    photo_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    # Reading preferences: Ethiopic (Amharic/Siltigna) and Arabic font styles, and text size.
    ethiopic_font: Mapped[str] = mapped_column(String(16), default="sans", server_default="sans", nullable=False)
    arabic_font: Mapped[str] = mapped_column(String(16), default="sans", server_default="sans", nullable=False)
    text_size: Mapped[str] = mapped_column(String(16), default="normal", server_default="normal", nullable=False)
    weekly_report_email: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)  # parents: weekly child summary
    # Daily study reminder (off until the learner turns it on): a notice at this hour in their time zone if they
    # have not learned yet that day, and an email too when study_reminder_email is on.
    study_reminder: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    study_reminder_hour: Mapped[int] = mapped_column(Integer, default=18, server_default="18", nullable=False)
    study_reminder_email: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    # Data saver: fewer and smaller downloads for slow or costly internet (camera off by default in lessons, low video
    # quality, no video preloading). None = not chosen yet (the website then follows the browser's Save-Data hint).
    data_saver: Mapped[bool | None] = mapped_column(Boolean)
    # Easier reading (website and app): high-contrast colours, an easy-reading English font with more spacing, less motion.
    high_contrast: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    easy_reading: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    reduce_motion: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)

    user: Mapped[User] = relationship(back_populates="profile")


class UserSession(IdMixin, Base):
    """Server-side session. The browser only holds an opaque random token."""

    __tablename__ = "user_sessions"
    __table_args__ = (Index("ix_user_sessions_user_active", "user_id", "revoked_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # True until the 2-step code is entered; such a session can do nothing else.
    mfa_pending: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Last time the password was re-entered (for sensitive settings).
    reauth_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))


class AuthToken(IdMixin, Base):
    """Single-use tokens for email verification and password reset."""

    __tablename__ = "auth_tokens"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)  # verify_email | reset_password
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
