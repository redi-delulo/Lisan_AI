"""Age rules, guardian links and enforcement of parental controls.

All checks run on the backend. A child account can never relax its own
restrictions; only an actively linked guardian can change them.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ai import AIConversation, AIMessage
from app.models.base import utcnow
from app.models.family import ParentChildLink, ParentControls, StudentProfile
from app.models.user import User


def age_on(dob: date, today: date) -> int:
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def age_of(dob: date) -> int:
    return age_on(dob, utcnow().date())


def is_minor(db: Session, user_id: str) -> bool:
    sp = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))
    return sp is not None and age_of(sp.date_of_birth) < get_settings().adult_age


def guardian_status(db: Session, child_id: str) -> str:
    """none | pending | active"""
    statuses = set(db.scalars(select(ParentChildLink.status).where(ParentChildLink.child_user_id == child_id)))
    if "active" in statuses:
        return "active"
    if "pending" in statuses:
        return "pending"
    return "none"


def active_link(db: Session, parent_id: str, child_id: str) -> ParentChildLink:
    """The parent must have an ACTIVE link to this child. 404 otherwise (don't reveal the child exists)."""
    link = db.scalar(
        select(ParentChildLink).where(
            ParentChildLink.parent_user_id == parent_id,
            ParentChildLink.child_user_id == child_id,
            ParentChildLink.status == "active",
        )
    )
    if link is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Child not found.")
    return link


def controls_for(db: Session, child_id: str) -> ParentControls:
    controls = db.scalar(select(ParentControls).where(ParentControls.child_user_id == child_id))
    if controls is None:
        controls = ParentControls(child_user_id=child_id)
        db.add(controls)
        db.flush()
    return controls


def _local_now(user: User) -> datetime:
    try:
        zone = ZoneInfo(user.profile.time_zone or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo("UTC")
    return utcnow().astimezone(zone)


def within_hours(now_hhmm: str, start: str | None, end: str | None) -> bool:
    if not start or not end:
        return True
    if start <= end:
        return start <= now_hhmm < end
    return now_hhmm >= start or now_hhmm < end  # window crosses midnight


@dataclass
class ChildAccess:
    allowed: bool
    reason: str | None = None


def child_ai_access(db: Session, user: User, *, sending: bool) -> ChildAccess:
    """Decide whether a minor may use the AI tutor right now. Adults always pass."""
    if not is_minor(db, user.id):
        return ChildAccess(True)
    if guardian_status(db, user.id) != "active":
        return ChildAccess(False, "Your parent or guardian needs to approve your account before you can use the AI tutor.")
    controls = controls_for(db, user.id)
    if not controls.ai_chat_enabled:
        return ChildAccess(False, "Your parent or guardian has turned off the AI tutor for now.")
    local = _local_now(user)
    if not within_hours(local.strftime("%H:%M"), controls.allowed_start, controls.allowed_end):
        return ChildAccess(False, f"The AI tutor is open from {controls.allowed_start} to {controls.allowed_end}. Please come back then.")
    if sending:
        # Midnight in the child's time zone, converted to UTC for the query.
        day_start_local = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        sent_today = db.scalar(
            select(func.count(AIMessage.id))
            .join(AIConversation, AIConversation.id == AIMessage.conversation_id)
            .where(AIConversation.user_id == user.id, AIMessage.role == "user", AIMessage.created_at >= day_start_local)
        ) or 0
        if sent_today >= controls.daily_ai_messages:
            return ChildAccess(False, "You have used today's AI practice time set by your parent. Great work — see you tomorrow!")
    return ChildAccess(True)


def enforce_child_ai_access(db: Session, user: User, *, sending: bool) -> None:
    access = child_ai_access(db, user, sending=sending)
    if not access.allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, access.reason)
