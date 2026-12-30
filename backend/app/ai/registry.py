"""Chooses which AI providers may serve a request.

A provider is used only if ALL of these hold:
- its API key is set in the server environment (keys never live in the DB or UI);
- an admin has it enabled in `ai_providers`;
- for users under 18: an admin has confirmed `allow_minor_users`, and the provider is not one whose terms
  forbid apps likely to be used by under-18s (NO_MINORS_BY_TERMS: never used for them, whatever the setting);
- its daily request limit and monthly token budget are not used up.

Providers are tried in ascending `priority`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timezone
from decimal import Decimal
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.providers import GeminiProvider, OpenAICompatibleProvider, Provider
from app.core.config import Settings, get_settings
from app.models.ai import AIProviderConfig, AIUsageRecord
from app.models.base import utcnow

PROVIDER_KEYS = ("gemini", "groq", "openrouter", "openai")
# The Gemini API terms do not allow apps likely to be used by people under 18. While Lisan uses Gemini, the AI tutor
# is for adults only: these providers are never chosen for a minor, and admins cannot switch them on for minors.
NO_MINORS_BY_TERMS = frozenset({"gemini"})
WORKLOADS = ("tutor_chat", "practice", "admin_test", "evaluation")

_BASE_URLS = {
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "openai": "https://api.openai.com/v1",
}


def env_key(settings: Settings, key: str) -> str | None:
    secret = getattr(settings, f"{key}_api_key", None)
    return secret.get_secret_value() if secret else None


def env_model(settings: Settings, key: str) -> str | None:
    return getattr(settings, f"{key}_model", None)


def model_for(cfg: AIProviderConfig, settings: Settings, workload: str) -> str | None:
    override = cfg.model_practice if workload == "practice" else cfg.model_chat
    return override or cfg.model_chat or env_model(settings, cfg.key)


def make_adapter(key: str, api_key: str, model: str, settings: Settings) -> Provider:
    if key == "gemini":
        return GeminiProvider(api_key, model, settings.ai_timeout_seconds)
    base = settings.openai_base_url if key == "openai" else _BASE_URLS[key]
    return OpenAICompatibleProvider(key, base, api_key, model, settings.ai_timeout_seconds)


@dataclass
class UsageSnapshot:
    requests_today: int
    tokens_this_month: int


def usage_snapshot(db: Session, key: str) -> UsageSnapshot:
    now = utcnow()
    day_start = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    month_start = day_start.replace(day=1)
    requests_today = db.scalar(
        select(func.count(AIUsageRecord.id)).where(AIUsageRecord.provider == key, AIUsageRecord.created_at >= day_start)
    ) or 0
    tokens = db.scalar(
        select(func.coalesce(func.sum(func.coalesce(AIUsageRecord.input_tokens, 0) + func.coalesce(AIUsageRecord.output_tokens, 0)), 0))
        .where(AIUsageRecord.provider == key, AIUsageRecord.created_at >= month_start)
    ) or 0
    return UsageSnapshot(int(requests_today), int(tokens))


def over_budget(cfg: AIProviderConfig, usage: UsageSnapshot) -> bool:
    if cfg.daily_request_limit is not None and usage.requests_today >= cfg.daily_request_limit:
        return True
    if cfg.monthly_token_budget is not None and usage.tokens_this_month >= cfg.monthly_token_budget:
        return True
    return False


class ProviderSelector(Protocol):
    def select(self, db: Session, *, minor: bool, workload: str) -> list[Provider]: ...


class DbProviderSelector:
    def select(self, db: Session, *, minor: bool, workload: str) -> list[Provider]:
        settings = get_settings()
        chosen: list[Provider] = []
        for cfg in db.scalars(select(AIProviderConfig).order_by(AIProviderConfig.priority, AIProviderConfig.key)):
            api_key = env_key(settings, cfg.key)
            model = model_for(cfg, settings, workload)
            if not (cfg.enabled and api_key and model):
                continue
            if minor and (not cfg.allow_minor_users or cfg.key in NO_MINORS_BY_TERMS):
                continue
            if over_budget(cfg, usage_snapshot(db, cfg.key)):
                continue
            adapter = make_adapter(cfg.key, api_key, model, settings)
            adapter.price_in = cfg.input_cost_per_mtok  # type: ignore[attr-defined]
            adapter.price_out = cfg.output_cost_per_mtok  # type: ignore[attr-defined]
            chosen.append(adapter)
        return chosen


class StaticSelector:
    """Fixed list, used by tests and the evaluation runner."""

    def __init__(self, providers: list[Provider]) -> None:
        self.providers = providers

    def select(self, db: Session, *, minor: bool, workload: str) -> list[Provider]:
        return list(self.providers)


def estimate_cost(provider: Provider, input_tokens: int | None, output_tokens: int | None) -> Decimal | None:
    price_in = getattr(provider, "price_in", None)
    price_out = getattr(provider, "price_out", None)
    if price_in is None or price_out is None or (input_tokens is None and output_tokens is None):
        return None
    million = Decimal(1_000_000)
    return (Decimal(input_tokens or 0) * Decimal(price_in) + Decimal(output_tokens or 0) * Decimal(price_out)) / million
