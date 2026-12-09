"""AI tutor tests use mocked providers (deterministic); real-provider checks run separately."""
from __future__ import annotations

import json

import pytest
from sqlalchemy import select

from app.ai.providers import ChatTurn, ProviderError, ProviderResult
from app.ai.registry import StaticSelector
from app.api.ai import get_selector
from app.core.db import SessionLocal
from app.main import app
from app.models.ai import AIUsageRecord
from tests.conftest import csrf, make_client, signup, verify

GOOD = json.dumps({
    "reply": "Great effort! Let's improve that sentence.",
    "correction": "I learn English every day.",
    "explanation": "Use the singular noun after every.",
    "tip": "Practice another sentence using every.",
    "follow_up_question": "What do you study every day?",
    "language": "English",
    "feedback_type": "grammar",
})


class FakeProvider:
    def __init__(self, name: str, outputs: list):
        self.name, self.model, self.outputs, self.calls, self.systems = name, f"{name}-test", list(outputs), [], []

    def complete(self, system: str, turns: list[ChatTurn], *, json_mode: bool, max_tokens: int) -> ProviderResult:
        self.calls.append(turns)
        self.systems.append(system)
        out = self.outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        return ProviderResult(out, 10, 20)


@pytest.fixture
def providers():
    holder: dict[str, list] = {"list": []}
    app.dependency_overrides[get_selector] = lambda: StaticSelector(holder["list"])
    # StaticSelector copies the list at call time, so tests can change holder["list"] later.
    yield holder
    app.dependency_overrides.pop(get_selector, None)


def ready_student(client, email="selam@example.com"):
    signup(client, email)
    verify(client)
    r = client.post("/api/v1/ai/conversations", json={"learning_language": "en"}, headers=csrf(client))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_unverified_user_cannot_chat(client, providers):
    signup(client)
    r = client.post("/api/v1/ai/conversations", json={}, headers=csrf(client))
    assert r.status_code == 403


def test_chat_returns_structured_feedback_and_persists(client, providers):
    p = FakeProvider("gemini", [GOOD, GOOD])
    providers["list"] = [p]
    conv = ready_student(client)
    r = client.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "I learn English every days."}, headers=csrf(client))
    assert r.status_code == 200, r.text
    user_msg, ai_msg = r.json()
    assert ai_msg["feedback"]["correction"] == "I learn English every day."
    client.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "I study maths every day."}, headers=csrf(client))
    # History is sent on the second call.
    assert [t.role for t in p.calls[1]] == ["user", "assistant", "user"]
    history = client.get(f"/api/v1/ai/conversations/{conv}/messages").json()
    assert len(history) == 4
    assert client.get("/api/v1/ai/conversations").json()[0]["title"].startswith("I learn English")


def test_fallback_to_next_provider_and_usage_recorded(client, providers):
    first = FakeProvider("gemini", [ProviderError("rate_limited")])
    bad_json = FakeProvider("groq", ["not json at all"])
    good = FakeProvider("openrouter", [GOOD])
    providers["list"] = [first, bad_json, good]
    conv = ready_student(client)
    r = client.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "Hello"}, headers=csrf(client))
    assert r.status_code == 200
    with SessionLocal() as db:
        rows = db.scalars(select(AIUsageRecord).order_by(AIUsageRecord.created_at)).all()
    assert [(u.provider, u.status, u.error_code) for u in rows] == [
        ("gemini", "error", "rate_limited"), ("groq", "error", "invalid_output"), ("openrouter", "ok", None),
    ]


def test_all_providers_failing_gives_honest_503_and_no_fake_reply(client, providers):
    providers["list"] = [FakeProvider("gemini", [ProviderError("network_error")])]
    conv = ready_student(client)
    r = client.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "Hello"}, headers=csrf(client))
    assert r.status_code == 503
    assert client.get(f"/api/v1/ai/conversations/{conv}/messages").json() == []


def test_no_provider_configured_gives_503(client, providers):
    providers["list"] = []
    conv = ready_student(client)
    r = client.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "Hello"}, headers=csrf(client))
    assert r.status_code == 503


def test_user_cannot_read_or_write_another_users_conversation(client, providers):
    providers["list"] = [FakeProvider("gemini", [GOOD])]
    conv = ready_student(client)
    intruder = make_client()
    signup(intruder, "intruder@example.com")
    verify(intruder)
    assert intruder.get(f"/api/v1/ai/conversations/{conv}/messages").status_code == 404
    r = intruder.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "hi"}, headers=csrf(intruder))
    assert r.status_code == 404
    assert intruder.get("/api/v1/ai/conversations").json() == []


def test_siltigna_blocked_until_reviewed_content_exists(client, providers):
    signup(client)
    verify(client)
    r = client.post("/api/v1/ai/conversations", json={"learning_language": "sil"}, headers=csrf(client))
    assert r.status_code == 409


def test_per_minute_rate_limit(client, providers):
    providers["list"] = [FakeProvider("gemini", [GOOD] * 20)]
    conv = ready_student(client)
    codes = [client.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": f"m{i}"}, headers=csrf(client)).status_code for i in range(12)]
    assert codes[:10] == [200] * 10 and 429 in codes[10:]


def test_oversized_message_rejected(client, providers):
    providers["list"] = [FakeProvider("gemini", [GOOD])]
    conv = ready_student(client)
    r = client.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "x" * 2500}, headers=csrf(client))
    assert r.status_code == 422


def test_status_reports_availability_without_details(client, providers):
    providers["list"] = []
    assert client.get("/api/v1/ai/status").json() == {"available": False}
    providers["list"] = [FakeProvider("gemini", [])]
    assert client.get("/api/v1/ai/status").json() == {"available": True}
