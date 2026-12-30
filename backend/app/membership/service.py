"""Which plan applies to a user right now, their daily AI limit, and activating paid subscriptions."""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.base import as_utc, utcnow
from app.models.membership import Plan, Subscription
from app.services.ai_quota import ai_uses_since
from app.i18n import tx

FALLBACK_FREE_LIMIT = 20  # used only if the plans table is empty


def active_subscription(db: Session, user_id: str) -> Subscription | None:
    now = utcnow()
    subs = [s for s in db.scalars(select(Subscription).where(Subscription.user_id == user_id, Subscription.status == "active"))
            if s.starts_at and s.ends_at and as_utc(s.starts_at) <= now < as_utc(s.ends_at)]
    return max(subs, key=lambda s: s.ai_uses_per_day, default=None)


def free_plan(db: Session) -> Plan | None:
    return db.scalar(select(Plan).where(Plan.key == "free"))


def daily_limit(db: Session, user_id: str) -> tuple[int, str]:
    """(limit, plan name). The platform ceiling AI_MESSAGES_PER_DAY always applies on top."""
    sub = active_subscription(db, user_id)
    if sub is not None:
        limit, name = sub.ai_uses_per_day, sub.plan_name
    else:
        free = free_plan(db)
        limit, name = (free.ai_uses_per_day, free.name) if free else (FALLBACK_FREE_LIMIT, "Free")
    return min(limit, get_settings().ai_messages_per_day), name


def used_today(db: Session, user_id: str) -> int:
    return ai_uses_since(db, user_id, datetime.combine(utcnow().date(), time.min, tzinfo=timezone.utc))


def enforce_plan_quota(db: Session, user_id: str) -> None:
    limit, name = daily_limit(db, user_id)
    if used_today(db, user_id) >= limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            tx("You have used today's {n} AI messages on the {plan} plan. Come back tomorrow, or see Pricing for a plan with more.", n=limit, plan=name))


def activate(db: Session, sub: Subscription) -> None:
    """Start now, or straight after the current period of the same plan (renewal)."""
    now = utcnow()
    same = [as_utc(s.ends_at) for s in db.scalars(select(Subscription).where(
        Subscription.user_id == sub.user_id, Subscription.plan_key == sub.plan_key, Subscription.status == "active", Subscription.id != sub.id))
        if s.ends_at and as_utc(s.ends_at) > now]
    start = max(same, default=now)
    sub.status, sub.starts_at, sub.ends_at = "active", start, start + timedelta(days=sub.period_days)
