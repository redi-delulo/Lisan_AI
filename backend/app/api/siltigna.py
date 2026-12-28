"""Siltigna dictionary, proverbs and quiz for learners; review and licensing for staff.

Learners only ever see entries that are APPROVED by a reviewer AND come from a
source with a recorded licence (see app.siltigna.service.published).
"""
from __future__ import annotations

import random
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.models.base import utcnow
from app.models.siltigna import LICENSE_STATUSES, ContentSource, SiltignaEntry, SiltignaReviewRecord, SiltignaSuggestion
from app.rbac.deps import AuthContext, current_auth, require_permission, require_recent_password
from app.services import audit
from app.models.user import User
from app.services.notices import notify
from app.siltigna.prompts import BY_KEY as PROMPT_BY_KEY, PROMPTS, TOPICS
from app.services.storage import get_storage
from app.siltigna import audio
from app.siltigna.service import build_search_text, normalize, published, search
from app.i18n import message_of, say, tx

router = APIRouter(prefix="/siltigna", tags=["siltigna"])

EDITABLE = ("siltigna_text", "amharic_text", "english_text", "part_of_speech", "example_amharic", "example_siltigna", "note", "dialect", "topic")


# --- Shapes -------------------------------------------------------------------------------
class EntryOut(BaseModel):
    id: str
    entry_type: str
    siltigna_text: str
    amharic_text: str
    english_text: str | None
    part_of_speech: str | None
    sense: int | None
    parent_headword: str | None
    example_amharic: str | None
    example_siltigna: str | None
    note: str | None
    dialect: str | None
    topic: str | None = None
    has_audio: bool = False
    source_title: str
    source_ref: str


class ReviewEntryOut(EntryOut):
    review_status: str
    version: int
    license_status: str
    see_also: str | None


def _src_cache(db: Session) -> dict[str, ContentSource]:
    return {s.id: s for s in db.scalars(select(ContentSource))}


def _entry_out(e: SiltignaEntry, sources: dict[str, ContentSource], review: bool = False) -> EntryOut:
    src = sources[e.source_id]
    data = dict(
        id=e.id, entry_type=e.entry_type, siltigna_text=e.siltigna_text, amharic_text=e.amharic_text,
        english_text=e.english_text, part_of_speech=e.part_of_speech, sense=e.sense, parent_headword=e.parent_headword,
        example_amharic=e.example_amharic, example_siltigna=e.example_siltigna, note=e.note, dialect=e.dialect, topic=e.topic, has_audio=bool(e.audio_key),
        source_title=src.title, source_ref=e.source_ref,
    )
    if review:
        return ReviewEntryOut(**data, review_status=e.review_status, version=e.version, license_status=src.license_status, see_also=e.see_also)
    return EntryOut(**data)


def _learner(ctx: AuthContext = Depends(current_auth)) -> AuthContext:
    if not limiter.hit(f"silt:{ctx.user.id}", 120, 60):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please slow down.")
    return ctx


# --- Learners -------------------------------------------------------------------------------
@router.get("/guide")
def silt_guide(lang: str = Query("en", max_length=5)) -> dict:
    """Public sound-and-spelling guide (facts with attribution; not dictionary data), in en, am or ar."""
    from app.siltigna.guide import guide

    return guide(lang)


@router.get("/status")
def silt_status(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    counts = dict(db.execute(published(select(SiltignaEntry.entry_type, func.count(SiltignaEntry.id))).group_by(SiltignaEntry.entry_type)).all())
    total = sum(counts.values())
    return {"published_entries": total, "published_words": counts.get("word", 0) + counts.get("phrase", 0),
            "published_proverbs": counts.get("proverb", 0), "tutoring_available": total > 0}


@router.get("/search", response_model=list[EntryOut])
def search_entries(q: str = Query(min_length=1, max_length=60), type: Literal["word", "phrase", "proverb"] | None = None,
                   ctx: AuthContext = Depends(_learner), db: Session = Depends(get_db)) -> list[EntryOut]:
    sources = _src_cache(db)
    return [_entry_out(e, sources) for e in search(db, q, limit=20, entry_type=type)]


def _random_published(db: Session, types: tuple[str, ...], count: int) -> list[SiltignaEntry]:
    return list(db.scalars(published(select(SiltignaEntry)).where(SiltignaEntry.entry_type.in_(types)).order_by(func.random()).limit(count)))


@router.get("/flashcards", response_model=list[EntryOut])
def flashcards(count: int = Query(default=10, ge=1, le=30), topic: str | None = Query(default=None, max_length=16),
               ctx: AuthContext = Depends(_learner), db: Session = Depends(get_db)) -> list[EntryOut]:
    sources = _src_cache(db)
    if topic:
        stmt = published(select(SiltignaEntry)).where(SiltignaEntry.entry_type.in_(("word", "phrase")), SiltignaEntry.topic == topic)
        return [_entry_out(e, sources) for e in db.scalars(stmt.order_by(func.random()).limit(count))]
    return [_entry_out(e, sources) for e in _random_published(db, ("word", "phrase"), count)]


@router.get("/topics")
def topics(ctx: AuthContext = Depends(_learner), db: Session = Depends(get_db)) -> list[dict]:
    """Topics that have approved words or phrases, with how many (for word cards by topic)."""
    rows = dict(db.execute(published(select(SiltignaEntry.topic, func.count(SiltignaEntry.id)))
                           .where(SiltignaEntry.topic.is_not(None), SiltignaEntry.entry_type.in_(("word", "phrase")))
                           .group_by(SiltignaEntry.topic)).all())
    return [{"topic": t, "count": int(rows[t])} for t in TOPICS if rows.get(t)]


@router.get("/prompts")
def phrase_requests(ctx: AuthContext = Depends(require_permission("content:suggest")), db: Session = Depends(get_db)) -> dict:
    """Everyday words and sentences we still need in Siltigna. Native speakers answer them; reviewers check each answer.

    status: needed (nobody answered yet) | waiting (an answer is waiting for a reviewer) | done (approved)
    """
    done = set(db.scalars(published(select(SiltignaEntry.source_ref)).where(SiltignaEntry.source_ref.like("prompt:%"))))
    pending_entries = set(db.scalars(select(SiltignaEntry.source_ref).where(SiltignaEntry.source_ref.like("prompt:%"),
                                                                          SiltignaEntry.review_status.in_(("unreviewed", "needs_changes")))))
    open_s = set(db.scalars(select(SiltignaSuggestion.prompt_key).where(SiltignaSuggestion.status == "open", SiltignaSuggestion.prompt_key.is_not(None))))
    mine = set(db.scalars(select(SiltignaSuggestion.prompt_key).where(SiltignaSuggestion.submitted_by == ctx.user.id, SiltignaSuggestion.prompt_key.is_not(None))))
    items = []
    for p in PROMPTS:
        ref = f"prompt:{p.key}"
        state = "done" if ref in done else "waiting" if (ref in pending_entries or p.key in open_s) else "needed"
        items.append({"key": p.key, "topic": p.topic, "english": p.english, "amharic": p.amharic, "status": state, "answered_by_me": p.key in mine})
    return {"topics": list(TOPICS), "items": items}


@router.get("/proverbs", response_model=list[EntryOut])
def proverbs(count: int = Query(default=5, ge=1, le=20), ctx: AuthContext = Depends(_learner), db: Session = Depends(get_db)) -> list[EntryOut]:
    sources = _src_cache(db)
    return [_entry_out(e, sources) for e in _random_published(db, ("proverb",), count)]


class QuizQuestion(BaseModel):
    entry_id: str
    siltigna_text: str
    options: list[str]


@router.get("/quiz", response_model=list[QuizQuestion])
def quiz(count: int = Query(default=5, ge=1, le=20), ctx: AuthContext = Depends(_learner), db: Session = Depends(get_db)) -> list[QuizQuestion]:
    """"What does this Siltigna word mean?" with 4 Amharic options taken from other approved entries."""
    pool = _random_published(db, ("word",), max(count * 4, 12))
    if len(pool) < 4:
        return []
    questions: list[QuizQuestion] = []
    for e in pool[:count]:
        others = [o.amharic_text for o in pool if o.id != e.id and o.amharic_text != e.amharic_text]
        options = random.sample(others, k=min(3, len(others))) + [e.amharic_text]
        random.shuffle(options)
        questions.append(QuizQuestion(entry_id=e.id, siltigna_text=e.siltigna_text, options=options))
    return questions


class QuizCheckIn(StrictModel):
    entry_id: str = Field(min_length=1, max_length=64)
    choice: str = Field(min_length=1, max_length=500)


@router.post("/quiz/check")
def quiz_check(body: QuizCheckIn, ctx: AuthContext = Depends(_learner), db: Session = Depends(get_db)) -> dict:
    e = db.scalar(published(select(SiltignaEntry)).where(SiltignaEntry.id == body.entry_id))
    if e is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found.")
    return {"correct": body.choice.strip() == e.amharic_text.strip(), "answer": e.amharic_text}


class SuggestionIn(StrictModel):
    entry_id: str | None = Field(default=None, max_length=64)
    prompt_key: str | None = Field(default=None, max_length=32)  # answering a phrase request
    siltigna_text: str | None = Field(default=None, max_length=500)
    amharic_text: str | None = Field(default=None, max_length=500)
    english_text: str | None = Field(default=None, max_length=500)
    comment: str = Field(default="", max_length=1000)
    # Contributors allow Lisan to use their contribution (needed to publish community entries).
    agree_to_license: bool


@router.post("/suggestions", status_code=status.HTTP_201_CREATED)
def suggest(body: SuggestionIn, ctx: AuthContext = Depends(require_permission("content:suggest")), db: Session = Depends(get_db)) -> dict:
    if not body.agree_to_license:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please agree that Lisan may use your contribution.")
    if not limiter.hit(f"silt-suggest:{ctx.user.id}", 30, 86400):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Thank you! You have reached today's limit for suggestions.")
    if body.entry_id and db.get(SiltignaEntry, body.entry_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entry not found.")
    prompt = None
    if body.prompt_key:
        prompt = PROMPT_BY_KEY.get(body.prompt_key)
        if prompt is None or body.entry_id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown phrase request.")
        if not (body.siltigna_text or "").strip():
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please write the Siltigna.")
        # The Amharic and English are the request's own; the speaker gives the Siltigna.
        body.amharic_text, body.english_text = prompt.amharic, prompt.english
    if not body.entry_id and not (body.siltigna_text and body.amharic_text):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "A new entry needs both the Siltigna and the Amharic text.")
    if not any([body.siltigna_text, body.amharic_text, body.english_text, body.comment.strip()]):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please write your correction.")
    s = SiltignaSuggestion(entry_id=body.entry_id, submitted_by=ctx.user.id, siltigna_text=(body.siltigna_text or "").strip() or None,
                           amharic_text=body.amharic_text, english_text=body.english_text, comment=body.comment,
                           prompt_key=prompt.key if prompt else None, topic=prompt.topic if prompt else None)
    db.add(s)
    db.commit()
    return {"id": s.id, "message": say("Thank you! A reviewer will check your suggestion.")}


# --- Reviewers ------------------------------------------------------------------------------
class SourceOut(BaseModel):
    id: str
    key: str
    title: str
    author: str
    year: int | None
    kind: str
    license_status: str
    license_notes: str
    permission_reference: str
    counts: dict[str, int]


def _source_out(db: Session, s: ContentSource) -> SourceOut:
    counts = dict(db.execute(select(SiltignaEntry.review_status, func.count(SiltignaEntry.id)).where(SiltignaEntry.source_id == s.id).group_by(SiltignaEntry.review_status)).all())
    return SourceOut(id=s.id, key=s.key, title=s.title, author=s.author, year=s.year, kind=s.kind, license_status=s.license_status,
                     license_notes=s.license_notes, permission_reference=s.permission_reference, counts={k: int(v) for k, v in counts.items()})


@router.get("/review/sources", response_model=list[SourceOut])
def review_sources(ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db)) -> list[SourceOut]:
    return [_source_out(db, s) for s in db.scalars(select(ContentSource).order_by(ContentSource.created_at))]


class LicenseIn(StrictModel):
    license_status: Literal["pending_permission", "licensed", "public_domain", "own_content", "rejected"]
    permission_reference: str = Field(default="", max_length=255)
    license_notes: str | None = Field(default=None, max_length=2000)


@router.patch("/review/sources/{source_id}/license", response_model=SourceOut)
def record_license(source_id: str, body: LicenseIn, request: Request,
                   ctx: AuthContext = Depends(require_permission("content:license")),
                   _recent: AuthContext = Depends(require_recent_password), db: Session = Depends(get_db)) -> SourceOut:
    src = db.get(ContentSource, source_id)
    if src is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Source not found.")
    if body.license_status == "licensed" and not body.permission_reference.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Describe the written permission (who, when, reference) before marking a source as licensed.")
    old = src.license_status
    src.license_status = body.license_status
    src.permission_reference = body.permission_reference.strip()
    if body.license_notes is not None:
        src.license_notes = body.license_notes
    src.license_recorded_by, src.license_recorded_at = ctx.user.id, utcnow()
    audit.record(db, "content.license_changed", actor_user_id=ctx.user.id, target_type="content_source", target_id=src.id, request=request,
                 details={"from": old, "to": body.license_status, "reference": src.permission_reference})
    db.commit()
    return _source_out(db, src)


class EntryPage(BaseModel):
    total: int
    items: list[ReviewEntryOut]


@router.get("/review/entries", response_model=EntryPage)
def review_entries(
    status_: Literal["unreviewed", "approved", "needs_changes", "rejected"] | None = Query(default="unreviewed", alias="status"),
    source_id: str | None = None, q: str | None = Query(default=None, max_length=60),
    entry_type: Literal["word", "phrase", "proverb"] | None = None,
    limit: int = Query(default=20, ge=1, le=100), offset: int = Query(default=0, ge=0),
    ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db),
) -> EntryPage:
    stmt = select(SiltignaEntry)
    if status_:
        stmt = stmt.where(SiltignaEntry.review_status == status_)
    if source_id:
        stmt = stmt.where(SiltignaEntry.source_id == source_id)
    if entry_type:
        stmt = stmt.where(SiltignaEntry.entry_type == entry_type)
    if q:
        stmt = stmt.where(SiltignaEntry.search_text.like(f"%{normalize(q)}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(SiltignaEntry.created_at, SiltignaEntry.id).limit(limit).offset(offset))  # import order = book order
    sources = _src_cache(db)
    return EntryPage(total=total, items=[_entry_out(e, sources, review=True) for e in rows])  # type: ignore[misc]


class ReviewIn(StrictModel):
    action: Literal["approve", "reject", "needs_changes", "edit"]
    comment: str = Field(default="", max_length=2000)
    edits: dict[str, str | None] = Field(default_factory=dict)


_NEXT = {"approve": "approved", "reject": "rejected", "needs_changes": "needs_changes"}


def apply_review(db: Session, e: SiltignaEntry, reviewer_id: str, action: str, edits: dict[str, str | None], comment: str) -> None:
    bad = set(edits) - set(EDITABLE)
    if bad:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, tx("These fields cannot be edited: {fields}", fields=", ".join(sorted(bad))))
    if edits.get("topic") and edits["topic"] not in TOPICS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown topic.")
    changes: dict[str, list] = {}
    for f, v in edits.items():
        v = v.strip() if isinstance(v, str) else v
        required = f in ("siltigna_text", "amharic_text")
        if required and not v:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Siltigna and Amharic text cannot be empty.")
        new = v if required else (v or None)
        if getattr(e, f) != new:
            changes[f] = [getattr(e, f), new]
            setattr(e, f, new)
    from_status = e.review_status
    if changes:
        e.version += 1
        e.search_text = build_search_text(e)
    if action in _NEXT:
        e.review_status = _NEXT[action]
    elif changes:
        e.review_status = "unreviewed" if from_status == "approved" else from_status  # an edit to approved content needs a fresh approval
    e.reviewed_by, e.reviewed_at = reviewer_id, utcnow()
    db.add(SiltignaReviewRecord(entry_id=e.id, reviewer_id=reviewer_id, action=action, from_status=from_status,
                                to_status=e.review_status, version=e.version, changes=changes, comment=comment))


@router.post("/review/entries/{entry_id}", response_model=ReviewEntryOut)
def review_entry(entry_id: str, body: ReviewIn, ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db)) -> ReviewEntryOut:
    e = db.get(SiltignaEntry, entry_id)
    if e is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entry not found.")
    if body.action in ("reject", "needs_changes") and not body.comment.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please add a short comment explaining the problem.")
    if body.action == "approve" and e.import_key.startswith("suggestion:"):
        author = db.scalar(select(SiltignaSuggestion.submitted_by).where(SiltignaSuggestion.id == e.import_key.split(":", 1)[1]))
        if author == ctx.user.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Someone else must approve the word you suggested.")
    apply_review(db, e, ctx.user.id, body.action, body.edits, body.comment)
    db.commit()
    return _entry_out(e, _src_cache(db), review=True)  # type: ignore[return-value]


class HistoryOut(BaseModel):
    action: str
    from_status: str
    to_status: str
    version: int
    changes: dict
    comment: str
    reviewer_id: str | None
    created_at: str


@router.get("/review/entries/{entry_id}/history", response_model=list[HistoryOut])
def entry_history(entry_id: str, ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db)) -> list[HistoryOut]:
    rows = db.scalars(select(SiltignaReviewRecord).where(SiltignaReviewRecord.entry_id == entry_id).order_by(SiltignaReviewRecord.created_at))
    return [HistoryOut(action=r.action, from_status=r.from_status, to_status=r.to_status, version=r.version, changes=r.changes,
                       comment=r.comment, reviewer_id=r.reviewer_id, created_at=r.created_at.isoformat()) for r in rows]


class SuggestionOut(BaseModel):
    id: str
    entry_id: str | None
    current: ReviewEntryOut | None
    siltigna_text: str | None
    amharic_text: str | None
    english_text: str | None
    comment: str
    prompt_key: str | None = None
    topic: str | None = None
    status: str
    created_at: str


@router.get("/review/suggestions", response_model=list[SuggestionOut])
def list_suggestions(status_: Literal["open", "accepted", "rejected"] = Query(default="open", alias="status"),
                     ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db)) -> list[SuggestionOut]:
    sources = _src_cache(db)
    out = []
    for s in db.scalars(select(SiltignaSuggestion).where(SiltignaSuggestion.status == status_).order_by(SiltignaSuggestion.created_at).limit(100)):
        entry = db.get(SiltignaEntry, s.entry_id) if s.entry_id else None
        out.append(SuggestionOut(id=s.id, entry_id=s.entry_id, current=_entry_out(entry, sources, review=True) if entry else None,  # type: ignore[arg-type]
                                 siltigna_text=s.siltigna_text, amharic_text=s.amharic_text, english_text=s.english_text,
                                 comment=s.comment, prompt_key=s.prompt_key, topic=s.topic,
                                 status=s.status, created_at=s.created_at.isoformat()))
    return out


class HandleSuggestionIn(StrictModel):
    action: Literal["accept", "reject"]
    comment: str = Field(default="", max_length=1000)


COMMUNITY = dict(key="community-contributions", kind="community", title="Community contributions (native speakers)",
                 author="Lisan AI Tutor users", license_status="own_content",
                 license_notes="Contributors agreed that Lisan may use their submissions.")


@router.post("/review/suggestions/{suggestion_id}")
def handle_suggestion(suggestion_id: str, body: HandleSuggestionIn, ctx: AuthContext = Depends(require_permission("content:review")),
                      db: Session = Depends(get_db)) -> dict:
    s = db.get(SiltignaSuggestion, suggestion_id)
    if s is None or s.status != "open":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Suggestion not found or already handled.")
    if s.submitted_by == ctx.user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Someone else must check your own suggestion.")
    entry_id = s.entry_id
    if body.action == "accept":
        edits = {k: v for k, v in (("siltigna_text", s.siltigna_text), ("amharic_text", s.amharic_text), ("english_text", s.english_text)) if v}
        if s.entry_id:
            e = db.get(SiltignaEntry, s.entry_id)
            assert e is not None
            # Applying a correction sends the entry back for a final approval by a reviewer.
            apply_review(db, e, ctx.user.id, "suggestion_accepted", edits, f"Suggestion accepted. {body.comment}".strip())
        else:
            src = db.scalar(select(ContentSource).where(ContentSource.key == COMMUNITY["key"]))
            if src is None:
                src = ContentSource(**COMMUNITY)
                db.add(src)
                db.flush()
            e = SiltignaEntry(source_id=src.id, import_key=f"suggestion:{s.id}",
                              source_ref=f"prompt:{s.prompt_key}" if s.prompt_key else "community", topic=s.topic,
                              entry_type="phrase" if " " in (s.amharic_text or "") else "word",
                              siltigna_text=s.siltigna_text or "", amharic_text=s.amharic_text or "", english_text=s.english_text,
                              review_status="unreviewed")
            e.search_text = build_search_text(e)
            db.add(e)
            db.flush()
            entry_id = e.id
    s.status = "accepted" if body.action == "accept" else "rejected"
    s.handled_by, s.handled_at = ctx.user.id, utcnow()
    if s.submitted_by and s.submitted_by != ctx.user.id:
        notify(db, db.get(User, s.submitted_by), "siltigna.accepted" if s.status == "accepted" else "siltigna.not_used", commit=False, email=False,
               note=body.comment or None, siltigna=s.siltigna_text or "")
    db.commit()
    return {"status": s.status, "entry_id": entry_id}


# --- Pronunciation recordings ---------------------------------------------------------------
def _audio_response(data: bytes) -> Response:
    return Response(data, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff",
                                                            "Content-Security-Policy": "default-src 'none'"})


def _audio_entry(db: Session, entry_id: str, reviewer: bool) -> SiltignaEntry:
    stmt = select(SiltignaEntry).where(SiltignaEntry.id == entry_id)
    e = db.scalar(stmt if reviewer else published(stmt))
    # Same answer for "no entry", "not published" and "no recording".
    if e is None or not e.audio_key:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No recording.")
    return e


@router.get("/entries/{entry_id}/audio")
def entry_audio(entry_id: str, ctx: AuthContext = Depends(_learner), db: Session = Depends(get_db)) -> Response:
    """The recording of an approved entry (reviewers: any entry). Signed in with the website cookie or the app token."""
    e = _audio_entry(db, entry_id, ctx.can("content:review"))
    try:
        return _audio_response(get_storage().read(e.audio_key))  # type: ignore[arg-type]
    except OSError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No recording.") from None


@router.get("/entries/{entry_id}/audio-link")
def entry_audio_link(entry_id: str, ctx: AuthContext = Depends(_learner), db: Session = Depends(get_db)) -> dict:
    """A link valid for 15 minutes, for audio players that cannot send the sign-in (the app)."""
    e = _audio_entry(db, entry_id, ctx.can("content:review"))
    return {"path": f"/siltigna/audio/{e.id}?{audio.signed_query(e.id, e.audio_key)}"}  # type: ignore[arg-type]


@router.get("/audio/{entry_id}")
def signed_audio(entry_id: str, exp: int = Query(...), sig: str = Query(max_length=64), db: Session = Depends(get_db)) -> Response:
    e = db.get(SiltignaEntry, entry_id)
    if e is None or not e.audio_key or not audio.check_signature(e.id, e.audio_key, exp, sig):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No recording.")
    try:
        return _audio_response(get_storage().read(e.audio_key))
    except OSError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No recording.") from None


@router.get("/review/audio-status")
def audio_status(ctx: AuthContext = Depends(require_permission("content:review"))) -> dict:
    return {"available": audio.available()}


@router.put("/review/entries/{entry_id}/audio", response_model=ReviewEntryOut)
async def record_audio(entry_id: str, file: UploadFile = File(...), ctx: AuthContext = Depends(require_permission("content:review")),
                       db: Session = Depends(get_db)) -> ReviewEntryOut:
    """A reviewer adds or replaces the pronunciation. Any format a phone or browser records; stored as MP3."""
    e = db.get(SiltignaEntry, entry_id)
    if e is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entry not found.")
    if not limiter.hit(f"silt-audio:{ctx.user.id}", 120, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many recordings. Please try again later.")
    if not audio.available():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Recording is not available on this server yet.")
    data = await file.read(audio.MAX_UPLOAD_BYTES + 1)
    try:
        mp3 = audio.to_mp3(data)
    except audio.AudioError as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message_of(err)) from None
    storage = get_storage()
    old = e.audio_key
    e.audio_key, e.audio_by, e.audio_at = storage.save(mp3, ".mp3"), ctx.user.id, utcnow()
    db.add(SiltignaReviewRecord(entry_id=e.id, reviewer_id=ctx.user.id, action="audio_added" if not old else "audio_replaced",
                                from_status=e.review_status, to_status=e.review_status, version=e.version, changes={}, comment=""))
    db.commit()
    if old:
        storage.delete(old)
    return _entry_out(e, _src_cache(db), review=True)  # type: ignore[return-value]


@router.delete("/review/entries/{entry_id}/audio", response_model=ReviewEntryOut)
def remove_audio(entry_id: str, ctx: AuthContext = Depends(require_permission("content:review")), db: Session = Depends(get_db)) -> ReviewEntryOut:
    e = db.get(SiltignaEntry, entry_id)
    if e is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entry not found.")
    old = e.audio_key
    if old:
        e.audio_key, e.audio_by, e.audio_at = None, None, None
        db.add(SiltignaReviewRecord(entry_id=e.id, reviewer_id=ctx.user.id, action="audio_removed", from_status=e.review_status,
                                    to_status=e.review_status, version=e.version, changes={}, comment=""))
        db.commit()
        get_storage().delete(old)
    return _entry_out(e, _src_cache(db), review=True)  # type: ignore[return-value]


__all__ = ["router", "LICENSE_STATUSES"]
