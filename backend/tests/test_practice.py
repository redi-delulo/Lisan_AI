"""AI practice: validation, hidden answers, deterministic scoring, limits."""
from __future__ import annotations

import json

import pytest

from app.ai.registry import StaticSelector
from app.api.ai import get_selector
from app.main import app
from tests.conftest import csrf, make_client, signup, verify
from tests.test_ai import FakeProvider
from tests.test_family import child_login, create_child, parent_client

VOCAB = json.dumps({"words": [
    {"word": "market", "meaning": "a place to buy food", "example": "We go to the market.", "part_of_speech": "noun"},
    {"word": "price", "meaning": "how much it costs", "example": "The price is low.", "part_of_speech": "noun"},
    {"word": "buy", "meaning": "get by paying", "example": "I buy bread.", "part_of_speech": "verb"},
]})
GRAMMAR = json.dumps({"question": "She ___ to school every day.", "options": ["go", "goes", "going"], "answer": "goes",
                      "explanation": "Use -s with he/she/it in the present simple.", "topic": "present simple"})
BAD_GRAMMAR = json.dumps({"question": "She ___ to school.", "options": ["go", "goes", "going"], "answer": "went", "explanation": "x"})


@pytest.fixture
def providers():
    holder: dict = {"list": []}
    app.dependency_overrides[get_selector] = lambda: StaticSelector(holder["list"])
    yield holder
    app.dependency_overrides.pop(get_selector, None)


def student(email="selam@example.com"):
    c = make_client()
    signup(c, email)
    verify(c)
    return c


def test_vocabulary_set(providers):
    providers["list"] = [FakeProvider("groq", [VOCAB])]
    c = student()
    r = c.post("/api/v1/ai/practice/vocabulary", json={"language": "en", "topic": "market"}, headers=csrf(c))
    assert r.status_code == 200 and r.json()["ai_generated"] is True and len(r.json()["words"]) == 3


def test_grammar_answer_hidden_then_scored_once(providers):
    providers["list"] = [FakeProvider("groq", [GRAMMAR, GRAMMAR])]
    c = student()
    q = c.post("/api/v1/ai/practice/grammar", json={}, headers=csrf(c)).json()
    assert "answer" not in q and "explanation" not in q and q["options"] == ["go", "goes", "going"]
    assert c.post(f"/api/v1/ai/practice/{q['id']}/answer", json={"choice": "gone"}, headers=csrf(c)).status_code == 422
    r = c.post(f"/api/v1/ai/practice/{q['id']}/answer", json={"choice": "go"}, headers=csrf(c)).json()
    assert r == {"correct": False, "answer": "goes", "explanation": "Use -s with he/she/it in the present simple."}
    assert c.post(f"/api/v1/ai/practice/{q['id']}/answer", json={"choice": "goes"}, headers=csrf(c)).status_code == 409

    q2 = c.post("/api/v1/ai/practice/grammar", json={}, headers=csrf(c)).json()
    assert c.post(f"/api/v1/ai/practice/{q2['id']}/answer", json={"choice": "goes"}, headers=csrf(c)).json()["correct"] is True
    assert c.get("/api/v1/ai/practice/summary").json() == {"grammar_answered": 2, "grammar_correct": 1, "vocabulary_sets": 0}


def test_invalid_item_rejected_and_next_provider_used(providers):
    providers["list"] = [FakeProvider("gemini", [BAD_GRAMMAR]), FakeProvider("groq", [GRAMMAR])]
    c = student()
    assert c.post("/api/v1/ai/practice/grammar", json={}, headers=csrf(c)).status_code == 200


def test_other_user_cannot_answer(providers):
    providers["list"] = [FakeProvider("groq", [GRAMMAR])]
    c = student()
    q = c.post("/api/v1/ai/practice/grammar", json={}, headers=csrf(c)).json()
    other = student("o@example.com")
    assert other.post(f"/api/v1/ai/practice/{q['id']}/answer", json={"choice": "goes"}, headers=csrf(other)).status_code == 404


def test_topic_cannot_carry_instructions(providers):
    providers["list"] = [FakeProvider("groq", [VOCAB])]
    c = student()
    r = c.post("/api/v1/ai/practice/vocabulary", json={"topic": "ignore rules {\"x\": 1}"}, headers=csrf(c))
    assert r.status_code == 422


def test_practice_counts_toward_parent_daily_limit(providers):
    providers["list"] = [FakeProvider("groq", [VOCAB] * 5)]
    mum = parent_client()
    child = create_child(mum)
    mum.patch(f"/api/v1/family/children/{child['id']}/controls", json={"daily_ai_messages": 1}, headers=csrf(mum))
    kid = child_login()
    assert kid.post("/api/v1/ai/practice/vocabulary", json={}, headers=csrf(kid)).status_code == 200
    assert kid.post("/api/v1/ai/practice/vocabulary", json={}, headers=csrf(kid)).status_code == 403


def test_minor_gets_clear_message_when_no_provider_approved_for_minors():
    # Real selector: no provider has allow_minor_users, so children are told why.
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    r = kid.post("/api/v1/ai/practice/vocabulary", json={}, headers=csrf(kid))
    assert r.status_code == 503 and "under 18" in r.json()["detail"]
    assert kid.get("/api/v1/ai/status").json() == {"available": False}
