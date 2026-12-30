"""Admin AI provider settings, the provider selector rules, test calls and usage reports."""
from __future__ import annotations

import json
from decimal import Decimal

import pytest
from pydantic import SecretStr
from sqlalchemy import select

from app.ai.registry import DbProviderSelector, estimate_cost
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models.ai import AIProviderConfig, AIUsageRecord
from app.models.audit import AuditLog
from tests.conftest import csrf, make_client, signup
from tests.test_ai import GOOD, FakeProvider
from tests.test_rbac import grant


@pytest.fixture
def keys(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "gemini_api_key", SecretStr("g-key"))
    monkeypatch.setattr(s, "groq_api_key", SecretStr("q-key"))
    yield s


@pytest.fixture(autouse=True)
def _reset_provider_rows():
    yield
    with SessionLocal() as db:
        seeded_priority = {"gemini": 10, "groq": 20, "openrouter": 30, "openai": 40}
        for cfg in db.scalars(select(AIProviderConfig)):
            cfg.enabled, cfg.allow_minor_users = True, False
            cfg.priority = seeded_priority[cfg.key]
            cfg.daily_request_limit = cfg.monthly_token_budget = None
            cfg.model_chat = cfg.model_practice = None
            cfg.input_cost_per_mtok = cfg.output_cost_per_mtok = Decimal("0")
        db.commit()


def admin():
    c = make_client()
    signup(c, "admin@example.com")
    grant("admin@example.com", "platform_admin")
    return c


def test_providers_seeded_and_listed_without_secrets(keys):
    c = admin()
    r = c.get("/api/v1/admin/ai/providers")
    assert r.status_code == 200
    rows = {p["key"]: p for p in r.json()}
    assert set(rows) == {"gemini", "groq", "openrouter", "openai"}
    assert rows["gemini"]["key_configured"] is True and rows["openai"]["key_configured"] is False
    assert rows["gemini"]["allow_minor_users"] is False
    assert "g-key" not in r.text and "q-key" not in r.text


def test_students_and_staff_without_mfa_blocked():
    s = make_client()
    signup(s, "s@example.com")
    assert s.get("/api/v1/admin/ai/providers").status_code == 403
    assert s.get("/api/v1/admin/ai/usage").status_code == 403


def test_allowing_minors_needs_terms_confirmation_and_is_audited():
    c = admin()
    r = c.patch("/api/v1/admin/ai/providers/groq", json={"allow_minor_users": True}, headers=csrf(c))
    assert r.status_code == 422
    r = c.patch("/api/v1/admin/ai/providers/groq", json={"allow_minor_users": True, "confirm_terms_allow_minors": True, "priority": 5, "daily_request_limit": 100}, headers=csrf(c))
    assert r.status_code == 200 and r.json()["allow_minor_users"] is True and r.json()["priority"] == 5
    with SessionLocal() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "ai.provider_updated")) is not None


def test_selector_rules_enabled_key_minor_budget_and_order(keys):
    with SessionLocal() as db:
        sel = DbProviderSelector()
        assert [p.name for p in sel.select(db, minor=False, workload="tutor_chat")] == ["gemini", "groq"]
        assert sel.select(db, minor=True, workload="tutor_chat") == []  # nobody approved for minors yet

        groq = db.scalar(select(AIProviderConfig).where(AIProviderConfig.key == "groq"))
        gem = db.scalar(select(AIProviderConfig).where(AIProviderConfig.key == "gemini"))
        groq.allow_minor_users = True
        groq.priority = 1
        groq.model_practice = "llama-practice"
        db.commit()
        assert [p.name for p in sel.select(db, minor=False, workload="tutor_chat")] == ["groq", "gemini"]
        assert [p.name for p in sel.select(db, minor=True, workload="tutor_chat")] == ["groq"]
        assert sel.select(db, minor=False, workload="practice")[0].model == "llama-practice"

        gem.enabled = False
        groq.daily_request_limit = 1
        db.add(AIUsageRecord(provider="groq", model="m", workload="tutor_chat", status="ok", latency_ms=5))
        db.commit()
        assert sel.select(db, minor=False, workload="tutor_chat") == []  # gemini disabled, groq over its daily limit


def test_cost_estimate():
    p = FakeProvider("x", [])
    p.price_in, p.price_out = Decimal("0.10"), Decimal("0.40")
    assert estimate_cost(p, 1_000_000, 500_000) == Decimal("0.30")
    assert estimate_cost(FakeProvider("y", []), 10, 10) is None


def test_admin_test_call_uses_validated_output(keys, monkeypatch):
    c = admin()
    import app.api.admin_ai as module

    fake = FakeProvider("gemini", [GOOD, "not json"])
    monkeypatch.setattr(module, "make_adapter", lambda *a, **k: fake)
    r = c.post("/api/v1/admin/ai/providers/gemini/test", json={}, headers=csrf(c))
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["reply"]["correction"]
    r = c.post("/api/v1/admin/ai/providers/gemini/test", json={}, headers=csrf(c))
    assert r.json()["ok"] is False and r.json()["error"] == "invalid_output"
    # A provider with no key cannot be tested.
    assert c.post("/api/v1/admin/ai/providers/openai/test", json={}, headers=csrf(c)).status_code == 409


def test_usage_report_aggregates():
    with SessionLocal() as db:
        db.add_all([
            AIUsageRecord(provider="groq", model="m1", workload="tutor_chat", status="ok", input_tokens=100, output_tokens=50, latency_ms=200, cost_estimate_usd=Decimal("0.001")),
            AIUsageRecord(provider="groq", model="m1", workload="tutor_chat", status="error", error_code="rate_limited", latency_ms=100),
            AIUsageRecord(provider="gemini", model="m2", workload="practice", status="ok", input_tokens=10, output_tokens=10, latency_ms=300),
        ])
        db.commit()
    c = admin()
    r = c.get("/api/v1/admin/ai/usage?days=7").json()
    groq = next(row for row in r["rows"] if row["provider"] == "groq")
    assert groq["requests"] == 2 and groq["errors"] == 1 and groq["input_tokens"] == 100 and groq["avg_latency_ms"] == 150
    assert r["error_codes"] == {"rate_limited": 1}
    assert r["total_requests"] == 3 and Decimal(str(r["total_cost_estimate_usd"])) == Decimal("0.001")


def test_gemini_is_never_used_for_minors(keys):
    """The Gemini API terms do not allow apps likely to be used by under-18s, so the AI tutor is adults-only on it."""
    c = admin()
    r = c.patch("/api/v1/admin/ai/providers/gemini", json={"allow_minor_users": True, "confirm_terms_allow_minors": True}, headers=csrf(c))
    assert r.status_code == 422
    rows = {p["key"]: p for p in c.get("/api/v1/admin/ai/providers").json()}
    assert rows["gemini"]["minors_forbidden_by_terms"] is True and rows["groq"]["minors_forbidden_by_terms"] is False
    with SessionLocal() as db:
        # Even if the flag were set in the database directly, a minor never gets Gemini.
        db.scalar(select(AIProviderConfig).where(AIProviderConfig.key == "gemini")).allow_minor_users = True
        db.scalar(select(AIProviderConfig).where(AIProviderConfig.key == "groq")).enabled = False
        db.commit()
        sel = DbProviderSelector()
        assert sel.select(db, minor=True, workload="tutor_chat") == []
        assert [p.name for p in sel.select(db, minor=False, workload="tutor_chat")] == ["gemini"]
