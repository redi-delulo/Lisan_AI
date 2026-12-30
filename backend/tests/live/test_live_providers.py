"""Live calls to real AI providers. Skipped unless LIVE_AI_TESTS=1 and a key is set.

    LIVE_AI_TESTS=1 GROQ_API_KEY=... python -m pytest tests/live -q
"""
from __future__ import annotations

import os

import pytest

from app.ai.providers import ChatTurn
from app.ai.registry import PROVIDER_KEYS, env_key, env_model, make_adapter
from app.ai.tutor import TutorReply, parse_json, system_prompt
from app.core.config import get_settings

pytestmark = pytest.mark.skipif(os.environ.get("LIVE_AI_TESTS") != "1", reason="set LIVE_AI_TESTS=1 to call real providers")


@pytest.mark.parametrize("key", PROVIDER_KEYS)
def test_provider_returns_valid_tutor_json(key):
    s = get_settings()
    api_key, model = env_key(s, key), env_model(s, key)
    if not api_key or not model:
        pytest.skip(f"{key} not configured")
    adapter = make_adapter(key, api_key, model, s)
    result = adapter.complete(system_prompt("en", "en", "beginner"), [ChatTurn("user", "I learn English every days.")], json_mode=True, max_tokens=500)
    reply = parse_json(result.text, TutorReply)
    assert "every day" in (reply.correction or "").lower()
