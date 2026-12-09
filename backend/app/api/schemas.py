"""Request/response schemas. Inputs are strictly validated; extra fields are rejected."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

LanguageCode = Literal["en", "ar", "am", "sil"]
Level = Literal["beginner", "intermediate", "advanced"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# --- Auth -----------------------------------------------------------------
class SignupIn(StrictModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    # Only self-service roles are accepted; the server re-checks this.
    role: Literal["student", "parent"] = "student"
    preferred_language: LanguageCode = "en"
    learning_language: LanguageCode | None = None
    time_zone: str = Field(default="UTC", max_length=64)


class LoginIn(StrictModel):
    email: EmailStr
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


class ProfileOut(BaseModel):
    full_name: str
    preferred_language: str
    learning_language: str | None
    proficiency_level: str | None
    country: str | None
    time_zone: str


class MeOut(BaseModel):
    id: str
    email: str
    email_verified: bool
    roles: list[str]
    permissions: list[str]
    profile: ProfileOut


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

    @field_validator("country")
    @classmethod
    def _upper(cls, v: str | None) -> str | None:
        return v.upper() if v else v


# --- Admin ----------------------------------------------------------------
class AdminUserOut(BaseModel):
    id: str
    email: str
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
