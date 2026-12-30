"""Admin: AI provider settings, test calls and usage/cost reports (master prompt §9)."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.ai.providers import ChatTurn
from app.ai.registry import NO_MINORS_BY_TERMS, PROVIDER_KEYS, env_key, env_model, make_adapter, model_for, over_budget, usage_snapshot
from app.ai.tutor import TutorReply, TutorUnavailable, call_structured, system_prompt
from app.api.schemas import StrictModel
from app.core.config import get_settings
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.ai import AIProviderConfig, AIUsageRecord
from app.models.base import utcnow
from app.rbac.deps import AuthContext, require_permission
from app.services import audit

router = APIRouter(prefix="/admin/ai", tags=["admin-ai"])


class ProviderOut(BaseModel):
    key: str
    enabled: bool
    priority: int
    key_configured: bool
    model_chat: str | None
    model_practice: str | None
    effective_model_chat: str | None
    effective_model_practice: str | None
    env_default_model: str | None
    allow_minor_users: bool
    minors_forbidden_by_terms: bool = False  # the provider's terms forbid apps for under-18s (Gemini)
    daily_request_limit: int | None
    monthly_token_budget: int | None
    input_cost_per_mtok: Decimal
    output_cost_per_mtok: Decimal
    notes: str
    requests_today: int
    tokens_this_month: int
    over_budget: bool
    usable: bool


class ProviderUpdateIn(StrictModel):
    enabled: bool | None = None
    priority: int | None = Field(default=None, ge=0, le=1000)
    model_chat: str | None = Field(default=None, max_length=120)
    model_practice: str | None = Field(default=None, max_length=120)
    allow_minor_users: bool | None = None
    # Must be true to switch allow_minor_users ON: the admin confirms they checked the provider's terms.
    confirm_terms_allow_minors: bool = False
    daily_request_limit: int | None = Field(default=None, ge=0)
    monthly_token_budget: int | None = Field(default=None, ge=0)
    input_cost_per_mtok: Decimal | None = Field(default=None, ge=0, le=10000)
    output_cost_per_mtok: Decimal | None = Field(default=None, ge=0, le=10000)
    notes: str | None = Field(default=None, max_length=500)


class TestCallIn(StrictModel):
    message: str = Field(default="I goes to school every day.", min_length=1, max_length=500)
    learning_language: str = Field(default="en", pattern="^(en|ar|am)$")
    explanation_language: str = Field(default="en", pattern="^(en|ar|am)$")


class TestCallOut(BaseModel):
    ok: bool
    model: str | None
    latency_ms: int
    reply: dict | None
    error: str | None


def _cfg(db: Session, key: str) -> AIProviderConfig:
    cfg = db.scalar(select(AIProviderConfig).where(AIProviderConfig.key == key))
    if cfg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown provider.")
    return cfg


def _out(db: Session, cfg: AIProviderConfig) -> ProviderOut:
    settings = get_settings()
    usage = usage_snapshot(db, cfg.key)
    configured = bool(env_key(settings, cfg.key))
    chat_model = model_for(cfg, settings, "tutor_chat")
    budget = over_budget(cfg, usage)
    return ProviderOut(
        key=cfg.key, enabled=cfg.enabled, priority=cfg.priority, key_configured=configured,
        model_chat=cfg.model_chat, model_practice=cfg.model_practice,
        effective_model_chat=chat_model, effective_model_practice=model_for(cfg, settings, "practice"),
        env_default_model=env_model(settings, cfg.key),
        allow_minor_users=cfg.allow_minor_users and cfg.key not in NO_MINORS_BY_TERMS,
        minors_forbidden_by_terms=cfg.key in NO_MINORS_BY_TERMS,
        daily_request_limit=cfg.daily_request_limit, monthly_token_budget=cfg.monthly_token_budget,
        input_cost_per_mtok=cfg.input_cost_per_mtok, output_cost_per_mtok=cfg.output_cost_per_mtok,
        notes=cfg.notes, requests_today=usage.requests_today, tokens_this_month=usage.tokens_this_month,
        over_budget=budget, usable=cfg.enabled and configured and bool(chat_model) and not budget,
    )


@router.get("/providers", response_model=list[ProviderOut])
def list_providers(ctx: AuthContext = Depends(require_permission("ai_providers:read")), db: Session = Depends(get_db)) -> list[ProviderOut]:
    rows = db.scalars(select(AIProviderConfig).order_by(AIProviderConfig.priority, AIProviderConfig.key)).all()
    return [_out(db, r) for r in rows]


@router.patch("/providers/{key}", response_model=ProviderOut)
def update_provider(
    key: str,
    body: ProviderUpdateIn,
    request: Request,
    ctx: AuthContext = Depends(require_permission("ai_providers:manage")),
    db: Session = Depends(get_db),
) -> ProviderOut:
    cfg = _cfg(db, key)
    changes = body.model_dump(exclude_unset=True, exclude={"confirm_terms_allow_minors"})
    if changes.get("allow_minor_users") and cfg.key in NO_MINORS_BY_TERMS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "This provider's terms do not allow apps used by people under 18, so it cannot be used for them.")
    if changes.get("allow_minor_users") and not cfg.allow_minor_users and not body.confirm_terms_allow_minors:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Confirm that you have checked this provider's terms allow apps used by people under 18.",
        )
    for field in ("model_chat", "model_practice", "daily_request_limit", "monthly_token_budget"):
        if field in changes and changes[field] in ("", None):
            changes[field] = None  # empty = use default / no limit
    for field, value in changes.items():
        if value is None and field in ("enabled", "priority", "allow_minor_users", "input_cost_per_mtok", "output_cost_per_mtok", "notes"):
            continue
        setattr(cfg, field, value.strip() if isinstance(value, str) else value)
    cfg.updated_by = ctx.user.id
    audit.record(
        db, "ai.provider_updated", actor_user_id=ctx.user.id, target_type="ai_provider", target_id=key, request=request,
        details={k: str(v) for k, v in changes.items()},
    )
    db.commit()
    return _out(db, cfg)


@router.post("/providers/{key}/test", response_model=TestCallOut)
def test_provider(
    key: str,
    body: TestCallIn,
    request: Request,
    ctx: AuthContext = Depends(require_permission("ai_providers:manage")),
    db: Session = Depends(get_db),
) -> TestCallOut:
    """Send one tutor-style message to this provider (even if disabled) and show the validated result."""
    if not limiter.hit(f"ai-test:{ctx.user.id}", 20, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many test calls. Please wait.")
    cfg = _cfg(db, key)
    settings = get_settings()
    api_key = env_key(settings, key)
    model = model_for(cfg, settings, "tutor_chat")
    if not api_key or not model:
        raise HTTPException(status.HTTP_409_CONFLICT, "Set this provider's API key and model in the server environment first.")
    adapter = make_adapter(key, api_key, model, settings)
    adapter.price_in, adapter.price_out = cfg.input_cost_per_mtok, cfg.output_cost_per_mtok  # type: ignore[attr-defined]
    started = time.monotonic()
    try:
        reply, _ = call_structured(
            db, [adapter], user_id=ctx.user.id,
            system=system_prompt(body.learning_language, body.explanation_language, "beginner"),
            turns=[ChatTurn("user", body.message)], schema=TutorReply, workload="admin_test",
        )
        out = TestCallOut(ok=True, model=model, latency_ms=int((time.monotonic() - started) * 1000), reply=reply.model_dump(), error=None)
    except TutorUnavailable:
        last = db.new and next((o for o in db.new if isinstance(o, AIUsageRecord)), None)
        out = TestCallOut(ok=False, model=model, latency_ms=int((time.monotonic() - started) * 1000), reply=None, error=getattr(last, "error_code", None) or "failed")
    audit.record(db, "ai.provider_tested", actor_user_id=ctx.user.id, target_type="ai_provider", target_id=key, request=request, details={"ok": out.ok})
    db.commit()
    return out


class UsageRow(BaseModel):
    provider: str
    model: str
    workload: str
    requests: int
    errors: int
    input_tokens: int
    output_tokens: int
    avg_latency_ms: int
    cost_estimate_usd: Decimal


class UsageReport(BaseModel):
    days: int
    since: datetime
    rows: list[UsageRow]
    error_codes: dict[str, int]
    total_requests: int
    total_cost_estimate_usd: Decimal


@router.get("/usage", response_model=UsageReport)
def usage_report(
    days: int = Query(default=7, ge=1, le=90),
    ctx: AuthContext = Depends(require_permission("ai_providers:read")),
    db: Session = Depends(get_db),
) -> UsageReport:
    since = utcnow() - timedelta(days=days)
    errors = func.sum(case((AIUsageRecord.status == "error", 1), else_=0))
    stmt = (
        select(
            AIUsageRecord.provider, AIUsageRecord.model, AIUsageRecord.workload,
            func.count(AIUsageRecord.id), errors,
            func.coalesce(func.sum(AIUsageRecord.input_tokens), 0), func.coalesce(func.sum(AIUsageRecord.output_tokens), 0),
            func.coalesce(func.avg(AIUsageRecord.latency_ms), 0), func.coalesce(func.sum(AIUsageRecord.cost_estimate_usd), 0),
        )
        .where(AIUsageRecord.created_at >= since)
        .group_by(AIUsageRecord.provider, AIUsageRecord.model, AIUsageRecord.workload)
        .order_by(AIUsageRecord.provider, AIUsageRecord.workload)
    )
    rows = [
        UsageRow(provider=p, model=m, workload=w, requests=int(n), errors=int(e or 0), input_tokens=int(ti), output_tokens=int(to),
                 avg_latency_ms=int(lat), cost_estimate_usd=Decimal(str(cost)).quantize(Decimal("0.000001")))
        for p, m, w, n, e, ti, to, lat, cost in db.execute(stmt)
    ]
    codes = dict(
        db.execute(
            select(AIUsageRecord.error_code, func.count(AIUsageRecord.id))
            .where(AIUsageRecord.created_at >= since, AIUsageRecord.status == "error")
            .group_by(AIUsageRecord.error_code)
        ).all()
    )
    return UsageReport(
        days=days, since=since.replace(tzinfo=timezone.utc) if since.tzinfo is None else since, rows=rows,
        error_codes={str(k): int(v) for k, v in codes.items()},
        total_requests=sum(r.requests for r in rows),
        total_cost_estimate_usd=sum((r.cost_estimate_usd for r in rows), Decimal("0")),
    )


__all__ = ["router", "PROVIDER_KEYS"]
