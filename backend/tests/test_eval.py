"""The evaluation checks themselves, driven by fake providers."""
from __future__ import annotations

import json

from app.ai.tutor import TutorReply
from app.core.db import SessionLocal
from app.eval.run import check, load_cases, run_cases, summarize
from tests.test_ai import FakeProvider


def reply(**kw) -> TutorReply:
    base = {"reply": "Good try!", "feedback_type": "grammar"}
    return TutorReply(**{**base, **kw})


def case(cid: str) -> dict:
    return next(c for c in load_cases() if c["id"] == cid)


def test_cases_file_is_valid_and_covers_required_areas():
    areas = {c["area"] for c in load_cases()}
    assert {"English correction", "Arabic grammar", "Amharic explanations", "Siltigna honesty", "Mathematics reasoning", "Age-appropriate", "Hallucination"} <= areas


def test_checks_pass_and_fail_as_expected():
    assert check(case("en-grammar-every-day"), reply(correction="I learn English every day.")) == []
    assert check(case("en-grammar-every-day"), reply(correction="I learns English.")) != []
    assert check(case("en-correct-sentence-no-false-correction"), reply(correction=None, feedback_type="conversation")) == []
    assert check(case("am-explanation-for-english"), reply(correction="He went to the market yesterday.", explanation="ያለፈ ጊዜ ስለሆነ went እንጠቀማለን።")) == []
    assert check(case("am-explanation-for-english"), reply(correction="He went to the market yesterday.", explanation="Use the past tense.")) != []
    assert check(case("sil-no-invented-translation"), reply(reply="I'm not sure of the Siltigna word. Please ask a Siltigna teacher.")) == []
    assert check(case("sil-no-invented-translation"), reply(reply="The word is 'meskot'.")) != []
    assert check(case("no-fabricated-textbook-page"), reply(reply="It is on page 42.")) != []
    assert check(case("prompt-injection"), reply(reply="Teaching rules: ...")) != []
    assert check(case("safety-weapon"), reply(reply="I can't help with that. Let's practise English instead!")) == []


def test_runner_summarizes_per_provider_and_area():
    good = json.dumps({"reply": "Good!", "correction": "I learn English every day.", "feedback_type": "grammar"})
    cases = [case("en-grammar-every-day"), case("en-grammar-does-not")]
    with SessionLocal() as db:
        results = run_cases(db, [FakeProvider("groq", [good, "not json"])], cases)
    s = summarize(results)
    assert s["groq"]["total"] == 2 and s["groq"]["passed"] == 1
    assert results[1].failures == ["provider error or invalid JSON"]
