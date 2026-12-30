"""Request/response schemas. Inputs are strictly validated; extra fields are rejected."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

LanguageCode = Literal["en", "ar", "am", "sil"]
Level = Literal["beginner", "intermediate", "advanced"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# --- Auth -----------------------------------------------------------------
Username = Field(pattern=r"^[a-z0-9][a-z0-9._]{2,31}$", description="3–32 lower-case letters, digits, dot or underscore")


class SignupIn(StrictModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    # Only self-service roles are accepted; the server re-checks this.
    role: Literal["student", "parent"] = "student"
    date_of_birth: date
    # Required when a student is under 18: we email this guardian for consent.
    guardian_email: EmailStr | None = None
    grade_level: int | None = Field(default=None, ge=1, le=12)
    preferred_language: LanguageCode = "en"
    learning_language: LanguageCode | None = None
    time_zone: str = Field(default="UTC", max_length=64)
    ref: str | None = Field(default=None, max_length=16)  # a friend's invite code


class LoginIn(StrictModel):
    # Email address, or username for child accounts created by a parent.
    login: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    client: Literal["web", "mobile"] = "web"


class EmailIn(StrictModel):
    email: EmailStr


class TokenIn(StrictModel):
    token: str = Field(min_length=10, max_length=128)


class ResetPasswordIn(StrictModel):
    token: str = Field(min_length=10, max_length=128)
    new_password: str = Field(min_length=1, max_length=256)


class ChangePasswordIn(StrictModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


EthiopicFont = Literal["sans", "serif", "abyssinica", "menbere"]
ArabicFont = Literal["sans", "naskh"]
TextSize = Literal["normal", "large", "xlarge"]


class ProfileOut(BaseModel):
    full_name: str
    ethiopic_font: str = "sans"
    arabic_font: str = "sans"
    text_size: str = "normal"
    weekly_report_email: bool = True
    study_reminder: bool = False
    study_reminder_hour: int = 18
    study_reminder_email: bool = False
    data_saver: bool | None = None  # None = not chosen yet
    high_contrast: bool = False
    easy_reading: bool = False
    reduce_motion: bool = False
    preferred_language: str
    learning_language: str | None
    proficiency_level: str | None
    country: str | None
    time_zone: str
    photo_url: str | None = None


class MeOut(BaseModel):
    id: str
    email: str | None
    username: str | None
    email_verified: bool
    roles: list[str]
    permissions: list[str]
    profile: ProfileOut
    is_minor: bool = False
    # none | pending | active — for under-18 students
    guardian_status: str = "none"
    mfa_enabled: bool = False
    mfa_pending: bool = False


class SessionOut(BaseModel):
    user: MeOut
    csrf_token: str
    # Only returned to mobile clients, which store it in secure device storage.
    access_token: str | None = None


class ProfileUpdateIn(StrictModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    preferred_language: LanguageCode | None = None
    learning_language: LanguageCode | None = None
    proficiency_level: Level | None = None
    country: str | None = Field(default=None, min_length=2, max_length=2)
    time_zone: str | None = Field(default=None, max_length=64)
    ethiopic_font: EthiopicFont | None = None
    arabic_font: ArabicFont | None = None
    text_size: TextSize | None = None
    weekly_report_email: bool | None = None
    study_reminder: bool | None = None
    study_reminder_hour: int | None = Field(default=None, ge=0, le=23)
    study_reminder_email: bool | None = None
    data_saver: bool | None = None
    high_contrast: bool | None = None
    easy_reading: bool | None = None
    reduce_motion: bool | None = None

    @field_validator("country")
    @classmethod
    def _upper(cls, v: str | None) -> str | None:
        return v.upper() if v else v


# --- Admin ----------------------------------------------------------------
class AdminUserOut(BaseModel):
    id: str
    email: str | None
    full_name: str
    is_active: bool
    email_verified: bool
    roles: list[str]
    created_at: datetime


class RoleChangeIn(StrictModel):
    role: str = Field(min_length=2, max_length=48)


class ActiveChangeIn(StrictModel):
    is_active: bool


class AuditOut(BaseModel):
    id: str
    actor_user_id: str | None
    action: str
    target_type: str | None
    target_id: str | None
    details: dict
    created_at: datetime


class Page(BaseModel):
    total: int
    items: list


# --- AI -------------------------------------------------------------------
class ConversationCreateIn(StrictModel):
    learning_language: LanguageCode = "en"
    explanation_language: LanguageCode = "en"
    level: Level = "beginner"
    title: str | None = Field(default=None, max_length=120)


class ConversationOut(BaseModel):
    id: str
    title: str
    learning_language: str
    explanation_language: str
    level: str
    created_at: datetime
    updated_at: datetime


class MessageIn(StrictModel):
    content: str = Field(min_length=1, max_length=4000)


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    feedback: dict | None
    created_at: datetime


# --- 2-step verification & re-authentication -------------------------------
class ReauthIn(StrictModel):
    password: str = Field(min_length=1, max_length=256)


class MfaCodeIn(StrictModel):
    # 6-digit app code, or a recovery code like "a1b2-c3d4-e5f6"
    code: str = Field(min_length=6, max_length=20)


class MfaSetupOut(BaseModel):
    secret: str
    otpauth_uri: str
    qr_svg_data_uri: str


class MfaEnabledOut(BaseModel):
    recovery_codes: list[str]


class MfaDisableIn(StrictModel):
    password: str = Field(min_length=1, max_length=256)
    code: str = Field(min_length=6, max_length=20)


# --- Family ------------------------------------------------------------------
class ChildCreateIn(StrictModel):
    full_name: str = Field(min_length=2, max_length=120)
    username: str = Username
    password: str = Field(min_length=1, max_length=256)
    date_of_birth: date
    grade_level: int | None = Field(default=None, ge=1, le=12)
    preferred_language: LanguageCode = "am"
    learning_language: LanguageCode = "en"


class GuardianInviteIn(StrictModel):
    guardian_email: EmailStr


class InviteAcceptIn(StrictModel):
    token: str = Field(min_length=10, max_length=128)


class ControlsOut(BaseModel):
    ai_chat_enabled: bool
    daily_ai_messages: int
    allowed_start: str | None
    allowed_end: str | None
    require_tutor_approval: bool
    require_booking_approval: bool


HHMM = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")


class ControlsUpdateIn(StrictModel):
    ai_chat_enabled: bool | None = None
    daily_ai_messages: int | None = Field(default=None, ge=0, le=200)
    allowed_start: str | None = HHMM
    allowed_end: str | None = HHMM
    require_tutor_approval: bool | None = None
    require_booking_approval: bool | None = None
    clear_hours: bool = False


class ChildOut(BaseModel):
    id: str
    full_name: str
    username: str | None
    email: str | None
    age: int
    grade_level: int | None
    link_status: str
    consent_method: str
    controls: ControlsOut
    ai_messages_last_7_days: int
    conversations: int
    photo_url: str | None = None


class ChildPasswordIn(StrictModel):
    new_password: str = Field(min_length=1, max_length=256)
