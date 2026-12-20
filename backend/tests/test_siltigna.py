"""Siltigna: parsers (synthetic fixtures only — no copyrighted text in the repo), publish gate,
review workflow, suggestions, learner endpoints and retrieval-augmented tutoring."""
from __future__ import annotations

import json

import pytest
from sqlalchemy import select

from app.ai.registry import StaticSelector
from app.api.ai import get_selector
from app.core.db import SessionLocal
from app.main import app
from app.models.siltigna import ContentSource, SiltignaEntry
from app.siltigna.importer import import_lexicon_pages, import_proverb_spreads
from app.siltigna.lexicon_parser import parse_page
from app.siltigna.proverbs_parser import parse_spreads
from app.siltigna.service import normalize
from tests.conftest import PASSWORD, csrf, make_client, signup, verify
from tests.test_ai import FakeProvider
from tests.test_family import child_login, create_child, parent_client
from tests.test_rbac import grant

# Synthetic pages in the books' layouts. Latin placeholders stand in for words;
# only the format markers (POS abbreviations, •, {}, ፥, ተመ., ።) are real.
LEXICON_PAGE = """alpha delta
  2831 1 1
ሀ
alpha ስ. {SILA፥ SILB}
beta ግ. 1 • {SILC}
 2 • {SILD፥
SILE} ተመ. alpha
– beta gamma {SILF}
delta ቅ. {SILG} delta example
one። silte example two።
ተመ. beta
epsilon {SILH}
"""
PROVERB_SPREAD = """216
SILPROV one።
AMPROV one።
SILPROV two
continued።
AMPROV two። (a note
here።)
12
Introduction text that is not a proverb।
More intro።
"""


@pytest.fixture(autouse=True)
def _clean_sources():
    yield
    with SessionLocal() as db:
        db.query(SiltignaEntry).delete()
        db.query(ContentSource).delete()
        db.commit()


# --- parsers --------------------------------------------------------------------------
def test_lexicon_parser_handles_senses_subentries_wraps_examples_and_xrefs():
    recs = parse_page(LEXICON_PAGE, 30)
    got = [(r.amharic, r.siltigna, r.part_of_speech, r.sense, r.parent_headword, r.see_also) for r in recs]
    assert got == [
        ("alpha", ["SILA", "SILB"], "noun", None, None, None),
        ("beta", ["SILC"], "verb", 1, None, None),
        ("beta", ["SILD", "SILE"], "verb", 2, None, "alpha"),
        ("beta gamma", ["SILF"], None, None, "beta", None),
        ("delta", ["SILG"], "adjective", None, None, "beta"),
        ("epsilon", ["SILH"], None, None, None, None),
    ]
    delta = recs[4]
    assert delta.example_amharic == "delta example one።" and delta.example_siltigna == "silte example two።"
    assert all(r.page == 30 for r in recs)


def test_proverbs_parser_pairs_lines_joins_wraps_and_skips_intro_pages():
    recs = parse_spreads([PROVERB_SPREAD])
    assert [(r.siltigna, r.amharic, r.note, r.page) for r in recs] == [
        ("SILPROV one።", "AMPROV one።", None, 216),
        ("SILPROV two continued።", "AMPROV two።", "a note here።", 216),
    ]


def test_normalize_folds_ethiopic_homophones_and_punctuation():
    assert normalize("ሐሰት") == normalize("ሀሰት")
    assert normalize("ሠላም") == normalize("ሰላም")
    assert normalize("ዐይን") == normalize("አይን")
    assert normalize("ፀሐይ") == normalize("ጸሀይ")
    assert normalize("ሰላም፥ Hello!") == "ሰላም hello"


# --- publish gate -----------------------------------------------------------------------
def staff(email="rev@example.com", role="curriculum_reviewer"):
    c = make_client()
    signup(c, email)
    verify(c)
    grant(email, role)
    return c


def import_fixture() -> ContentSource:
    with SessionLocal() as db:
        added, skipped = import_lexicon_pages(db, [LEXICON_PAGE], 30)
        assert (added, skipped) == (6, 0)
        assert import_lexicon_pages(db, [LEXICON_PAGE], 30) == (0, 6)  # idempotent
        src = db.scalar(select(ContentSource))
        assert src.license_status == "pending_permission"
        return src


def entry_id(amharic: str) -> str:
    with SessionLocal() as db:
        return db.scalar(select(SiltignaEntry.id).where(SiltignaEntry.amharic_text == amharic))


def test_nothing_visible_until_approved_and_licensed():
    src = import_fixture()
    learner = make_client()
    signup(learner, "l@example.com")
    assert learner.get("/api/v1/siltigna/search?q=alpha").json() == []
    assert learner.get("/api/v1/siltigna/status").json()["tutoring_available"] is False

    rev = staff()
    r = rev.post(f"/api/v1/siltigna/review/entries/{entry_id('alpha')}", json={"action": "approve"}, headers=csrf(rev))
    assert r.status_code == 200 and r.json()["review_status"] == "approved"
    assert learner.get("/api/v1/siltigna/search?q=alpha").json() == []  # approved but NOT licensed

    # Reviewers cannot record licences; admins can, with a permission reference.
    assert rev.patch(f"/api/v1/siltigna/review/sources/{src.id}/license", json={"license_status": "licensed", "permission_reference": "x"}, headers=csrf(rev)).status_code == 403
    admin = staff("admin@example.com", "platform_admin")
    url = f"/api/v1/siltigna/review/sources/{src.id}/license"
    assert admin.patch(url, json={"license_status": "licensed"}, headers=csrf(admin)).status_code == 422
    r = admin.patch(url, json={"license_status": "licensed", "permission_reference": "Letter from the author, 2027-01-10, ref LIS-1"}, headers=csrf(admin))
    assert r.status_code == 200 and r.json()["license_status"] == "licensed"

    found = learner.get("/api/v1/siltigna/search?q=alpha").json()
    assert [e["siltigna_text"] for e in found] == ["SILA፥ SILB"]
    assert found[0]["source_ref"] == "p. 30"
    assert learner.get("/api/v1/siltigna/search?q=beta").json() == []  # still unreviewed


def test_review_rules_and_versioned_history():
    import_fixture()
    rev = staff()
    eid = entry_id("alpha")
    assert rev.post(f"/api/v1/siltigna/review/entries/{eid}", json={"action": "reject"}, headers=csrf(rev)).status_code == 422
    rev.post(f"/api/v1/siltigna/review/entries/{eid}", json={"action": "approve"}, headers=csrf(rev))
    r = rev.post(f"/api/v1/siltigna/review/entries/{eid}", json={"action": "edit", "edits": {"english_text": "first letter"}}, headers=csrf(rev)).json()
    assert r["version"] == 2 and r["review_status"] == "unreviewed"  # edits to approved content need re-approval
    assert rev.post(f"/api/v1/siltigna/review/entries/{eid}", json={"action": "edit", "edits": {"source_id": "x"}}, headers=csrf(rev)).status_code == 422
    hist = rev.get(f"/api/v1/siltigna/review/entries/{eid}/history").json()
    assert [h["action"] for h in hist] == ["approve", "edit"] and hist[1]["changes"] == {"english_text": [None, "first letter"]}
    queue = rev.get("/api/v1/siltigna/review/entries?status=unreviewed").json()
    assert queue["total"] == 6


def test_students_cannot_use_review_endpoints():
    import_fixture()
    s = make_client()
    signup(s, "s@example.com")
    assert s.get("/api/v1/siltigna/review/entries").status_code == 403
    assert s.post(f"/api/v1/siltigna/review/entries/{entry_id('alpha')}", json={"action": "approve"}, headers=csrf(s)).status_code == 403


def test_suggestions_flow_and_children_cannot_submit():
    import_fixture()
    s = make_client()
    signup(s, "native@example.com")
    body = {"siltigna_text": "NEWSIL", "amharic_text": "newam", "comment": "common word", "agree_to_license": False}
    assert s.post("/api/v1/siltigna/suggestions", json=body, headers=csrf(s)).status_code == 422
    assert s.post("/api/v1/siltigna/suggestions", json={**body, "agree_to_license": True}, headers=csrf(s)).status_code == 201
    fix = {"entry_id": entry_id("alpha"), "siltigna_text": "SILA2", "agree_to_license": True}
    assert s.post("/api/v1/siltigna/suggestions", json=fix, headers=csrf(s)).status_code == 201

    mum = parent_client()
    create_child(mum)
    kid = child_login()
    assert kid.post("/api/v1/siltigna/suggestions", json={**body, "agree_to_license": True}, headers=csrf(kid)).status_code == 403

    rev = staff()
    sugg = rev.get("/api/v1/siltigna/review/suggestions").json()
    assert len(sugg) == 2
    new = next(x for x in sugg if x["entry_id"] is None)
    r = rev.post(f"/api/v1/siltigna/review/suggestions/{new['id']}", json={"action": "accept"}, headers=csrf(rev)).json()
    rev.post(f"/api/v1/siltigna/review/entries/{r['entry_id']}", json={"action": "approve"}, headers=csrf(rev))
    # Community contributions are the platform's own content, so they publish once approved.
    assert s.get("/api/v1/siltigna/search?q=newam").json()[0]["siltigna_text"] == "NEWSIL"
    corr = next(x for x in sugg if x["entry_id"])
    rev.post(f"/api/v1/siltigna/review/suggestions/{corr['id']}", json={"action": "accept"}, headers=csrf(rev))
    hist = rev.get(f"/api/v1/siltigna/review/entries/{entry_id('alpha')}/history").json()
    assert hist[-1]["action"] == "suggestion_accepted" and hist[-1]["changes"]["siltigna_text"][1] == "SILA2"


def publish_all():
    with SessionLocal() as db:
        for e in db.scalars(select(SiltignaEntry)):
            e.review_status = "approved"
        for s in db.scalars(select(ContentSource)):
            s.license_status = "licensed"
        db.commit()


def test_learner_flashcards_proverbs_and_quiz():
    import_fixture()
    with SessionLocal() as db:
        import_proverb_spreads(db, [PROVERB_SPREAD])
    publish_all()
    c = make_client()
    signup(c, "l@example.com")
    st = c.get("/api/v1/siltigna/status").json()
    assert st == {"published_entries": 8, "published_words": 6, "published_proverbs": 2, "tutoring_available": True}
    assert len(c.get("/api/v1/siltigna/flashcards?count=3").json()) == 3
    assert {p["siltigna_text"] for p in c.get("/api/v1/siltigna/proverbs?count=5").json()} == {"SILPROV one።", "SILPROV two continued።"}
    q = c.get("/api/v1/siltigna/quiz?count=2").json()
    assert len(q) == 2 and len(q[0]["options"]) == 4
    with SessionLocal() as db:
        answer = db.get(SiltignaEntry, q[0]["entry_id"]).amharic_text
    assert c.post("/api/v1/siltigna/quiz/check", json={"entry_id": q[0]["entry_id"], "choice": answer}, headers=csrf(c)).json()["correct"] is True


def test_siltigna_tutoring_uses_only_approved_references_and_valid_citations():
    import_fixture()
    provider = FakeProvider("groq", [json.dumps({"reply": "In Siltigna: SILA.", "sources": ["S1", "S9"], "feedback_type": "vocabulary"})] * 3)
    app.dependency_overrides[get_selector] = lambda: StaticSelector([provider])
    try:
        c = make_client()
        signup(c, "l@example.com")
        verify(c)
        assert c.post("/api/v1/ai/conversations", json={"learning_language": "sil"}, headers=csrf(c)).status_code == 409
        # Asking about Siltigna before anything is published: the model is told it has NO reference.
        conv = c.post("/api/v1/ai/conversations", json={}, headers=csrf(c)).json()["id"]
        c.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "What is alpha in Siltigna?"}, headers=csrf(c))
        assert "No approved Siltigna reference" in provider.systems[-1] and "SILA" not in provider.systems[-1]

        publish_all()
        conv = c.post("/api/v1/ai/conversations", json={"learning_language": "sil", "explanation_language": "en"}, headers=csrf(c)).json()["id"]
        msgs = c.post(f"/api/v1/ai/conversations/{conv}/messages", json={"content": "How do I say alpha?"}, headers=csrf(c)).json()
        assert "[S1] Siltigna: SILA፥ SILB | Amharic: alpha" in provider.systems[-1]
        sources = msgs[1]["feedback"]["sources"]
        assert [s["label"] for s in sources] == ["S1"] and sources[0]["siltigna"] == "SILA፥ SILB"  # S9 was never supplied
    finally:
        app.dependency_overrides.pop(get_selector, None)


def test_license_change_needs_recent_password(monkeypatch):
    src = import_fixture()
    admin = staff("admin@example.com", "platform_admin")
    from app.core import config
    monkeypatch.setattr(config.get_settings(), "reauth_window_minutes", 0)
    r = admin.patch(f"/api/v1/siltigna/review/sources/{src.id}/license", json={"license_status": "licensed", "permission_reference": "ref"}, headers=csrf(admin))
    assert r.status_code == 403 and r.headers.get("x-reauth-required") == "1"
    monkeypatch.setattr(config.get_settings(), "reauth_window_minutes", 10)
    assert admin.post("/api/v1/auth/reauth", json={"password": PASSWORD}, headers=csrf(admin)).status_code == 204


def test_guide_is_public_and_attributed():
    from tests.conftest import make_client

    g = make_client().get("/api/v1/siltigna/guide").json()
    assert len(g["vowel_orders"]) == 7 and g["attribution"]["license"] == "CC BY-SA 4.0"
    assert any("5 short and 5 long vowels" in f for f in g["facts"])


def test_guide_in_amharic_and_arabic_keeps_examples():
    from app.siltigna.guide import FACTS, VOWEL_ORDERS
    from tests.conftest import make_client

    c = make_client()
    for lang, word in (("am", "አናባቢዎች"), ("ar", "حركات")):
        g = c.get(f"/api/v1/siltigna/guide?lang={lang}").json()
        assert g["lang"] == lang and len(g["facts"]) == len(FACTS) and any(word in f for f in g["facts"])
        assert g["attribution"]["license"] == "CC BY-SA 4.0" and "wikipedia.org" in g["attribution"]["url"]
        for v, en in zip(g["vowel_orders"], VOWEL_ORDERS):
            assert [(e, tr) for e, tr, _ in v["examples"]] == [(e, tr) for e, tr, _ in en["examples"]]  # Ethiopic + transcription unchanged
    assert c.get("/api/v1/siltigna/guide?lang=xx").json()["lang"] == "en"


def test_ai_gets_spelling_facts_but_still_no_invented_words():
    from app.ai.tutor import siltigna_block

    none = siltigna_block([])
    assert "SOUND AND SPELLING FACTS" in none and "Do NOT give any Siltigna word" in none
    assert siltigna_block(None) == ""  # not a Siltigna question: nothing added


def test_phrase_requests_answered_by_native_speakers_reviewed_then_shown_by_topic():
    from app.siltigna.prompts import BY_KEY, PROMPTS

    s = make_client()
    signup(s, "speaker@example.com")
    p = s.get("/api/v1/siltigna/prompts").json()
    assert len(p["items"]) == len(PROMPTS) and {i["status"] for i in p["items"]} == {"needed"}
    assert "greetings" in p["topics"]
    hello = next(i for i in p["items"] if i["key"] == "greet_hello")
    assert hello["amharic"] == "ሰላም" and hello["english"] == "Hello"
    # Answering needs the Siltigna and the licence agreement; unknown requests are refused.
    base = {"prompt_key": "greet_hello", "agree_to_license": True}
    assert s.post("/api/v1/siltigna/suggestions", json=base, headers=csrf(s)).status_code == 422
    assert s.post("/api/v1/siltigna/suggestions", json={**base, "prompt_key": "nope", "siltigna_text": "X"}, headers=csrf(s)).status_code == 422
    # The speaker gives only the Siltigna: the Amharic and English come from the request, whatever is sent.
    r = s.post("/api/v1/siltigna/suggestions", json={**base, "siltigna_text": " SIL-HELLO ", "amharic_text": "something else"}, headers=csrf(s))
    assert r.status_code == 201
    mine = next(i for i in s.get("/api/v1/siltigna/prompts").json()["items"] if i["key"] == "greet_hello")
    assert mine["status"] == "waiting" and mine["answered_by_me"] is True
    # Nothing is shown to students yet.
    assert s.get("/api/v1/siltigna/topics").json() == []

    rev = staff()
    sugg = rev.get("/api/v1/siltigna/review/suggestions").json()
    a = next(x for x in sugg if x["prompt_key"] == "greet_hello")
    assert (a["siltigna_text"], a["amharic_text"], a["english_text"], a["topic"]) == ("SIL-HELLO", "ሰላም", "Hello", "greetings")
    accepted = rev.post(f"/api/v1/siltigna/review/suggestions/{a['id']}", json={"action": "accept", "comment": "Good."}, headers=csrf(rev)).json()
    # Accepted but not yet approved: still waiting, still hidden.
    assert next(i for i in s.get("/api/v1/siltigna/prompts").json()["items"] if i["key"] == "greet_hello")["status"] == "waiting"
    assert s.get("/api/v1/siltigna/flashcards?topic=greetings").json() == []
    n = s.get("/api/v1/notices").json()["items"][0]
    assert n["key"] == "siltigna.accepted" and n["params"] == {"siltigna": "SIL-HELLO"} and n["note"] == "Good."
    assert rev.post(f"/api/v1/siltigna/review/entries/{accepted['entry_id']}", json={"action": "approve"}, headers=csrf(rev)).status_code == 200
    assert next(i for i in s.get("/api/v1/siltigna/prompts").json()["items"] if i["key"] == "greet_hello")["status"] == "done"
    assert s.get("/api/v1/siltigna/topics").json() == [{"topic": "greetings", "count": 1}]
    cards = s.get("/api/v1/siltigna/flashcards?topic=greetings").json()
    assert [(c["siltigna_text"], c["amharic_text"], c["topic"]) for c in cards] == [("SIL-HELLO", BY_KEY["greet_hello"].amharic, "greetings")]
    assert s.get("/api/v1/siltigna/flashcards?topic=food").json() == []
    # Reviewers can set a topic, but only a known one.
    e = accepted["entry_id"]
    assert rev.post(f"/api/v1/siltigna/review/entries/{e}", json={"action": "edit", "edits": {"topic": "sports"}}, headers=csrf(rev)).status_code == 422
    # Children cannot answer phrase requests (same rule as suggestions).
    mum = parent_client()
    create_child(mum)
    kid = child_login()
    assert kid.get("/api/v1/siltigna/prompts").status_code == 403


def test_prompts_have_no_siltigna_and_are_well_formed():
    from app.siltigna.prompts import PROMPTS, TOPICS

    ethiopic = __import__("re").compile(r"[\u1200-\u139F]")
    for p in PROMPTS:
        assert p.topic in TOPICS and p.english.strip() and ethiopic.search(p.amharic), p
        assert not ethiopic.search(p.english), p


def _sound(fmt: str, seconds: int = 2) -> bytes:
    import subprocess
    import tempfile
    from pathlib import Path

    codec = {"webm": ["-c:a", "libopus"], "m4a": ["-c:a", "aac"], "ogg": ["-c:a", "libvorbis"], "wav": []}[fmt]
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / f"s.{fmt}"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", *codec, str(out)], check=True)
        return out.read_bytes()


needs_ffmpeg = pytest.mark.skipif(__import__("shutil").which("ffmpeg") is None, reason="ffmpeg not installed")


@needs_ffmpeg
def test_pronunciation_recorded_by_reviewers_converted_to_mp3_and_only_published_entries_play():
    from app.siltigna import audio

    import_fixture()
    rev = staff()
    eid = entry_id("alpha")
    put = lambda c, data, name="rec.webm": c.put(f"/api/v1/siltigna/review/entries/{eid}/audio", files={"file": (name, data, "audio/webm")}, headers=csrf(c))  # noqa: E731
    # Students cannot record; non-audio is refused (by content, not by name).
    s = make_client()
    signup(s, "learner-audio@example.com")
    assert put(s, _sound("webm")).status_code == 403
    assert put(rev, b"<html>not audio</html>" * 40).status_code == 422
    assert rev.get("/api/v1/siltigna/review/audio-status").json() == {"available": True}
    # Every phone and browser format becomes MP3.
    for fmt in ("webm", "m4a", "ogg", "wav"):
        r = put(rev, _sound(fmt), f"rec.{fmt}")
        assert r.status_code == 200, (fmt, r.text)
        assert r.json()["has_audio"] is True
    got = rev.get(f"/api/v1/siltigna/entries/{eid}/audio")
    assert got.status_code == 200 and got.headers["content-type"] == "audio/mpeg" and audio.sniff(got.content) == "mp3"
    # Not published yet: students get nothing (same answer as "no recording").
    assert s.get(f"/api/v1/siltigna/entries/{eid}/audio").status_code == 404
    publish_all()
    assert s.get(f"/api/v1/siltigna/search?q=alpha").json()[0]["has_audio"] is True
    assert s.get(f"/api/v1/siltigna/entries/{eid}/audio").status_code == 200
    # The app's player uses a short-lived signed link (no sign-in header needed); a changed link fails.
    path = s.get(f"/api/v1/siltigna/entries/{eid}/audio-link").json()["path"]
    anon = make_client()
    assert anon.get(f"/api/v1{path}").status_code == 200
    assert anon.get(f"/api/v1{path[:-2]}00").status_code == 404
    # Longer recordings are cut to 10 seconds.
    put(rev, _sound("webm", 14))
    import subprocess
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".mp3") as f:
        f.write(rev.get(f"/api/v1/siltigna/entries/{eid}/audio").content)
        f.flush()
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f.name], capture_output=True, text=True).stdout)
    assert dur <= audio.MAX_SECONDS + 0.2
    # Removing it; the history keeps the record.
    assert rev.delete(f"/api/v1/siltigna/review/entries/{eid}/audio", headers=csrf(rev)).json()["has_audio"] is False
    assert s.get(f"/api/v1/siltigna/entries/{eid}/audio").status_code == 404
    assert anon.get(f"/api/v1{path}").status_code == 404
    actions = [h["action"] for h in rev.get(f"/api/v1/siltigna/review/entries/{eid}/history").json()]
    assert actions.count("audio_added") == 1 and actions.count("audio_replaced") == 4 and actions[-1] == "audio_removed"


def test_recording_says_unavailable_without_ffmpeg(monkeypatch):
    import_fixture()
    rev = staff()
    monkeypatch.setattr("app.siltigna.audio.shutil.which", lambda _: None)
    assert rev.get("/api/v1/siltigna/review/audio-status").json() == {"available": False}
    r = rev.put(f"/api/v1/siltigna/review/entries/{entry_id('alpha')}/audio", files={"file": ("a.webm", b"x", "audio/webm")}, headers=csrf(rev))
    assert r.status_code == 503 and "not available" in r.json()["detail"]
