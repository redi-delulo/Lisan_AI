"""Word review cards (spaced repetition; see app/reviews/scheduler.py).

A learner saves words from an AI vocabulary set, from the reviewed Siltigna dictionary, or writes their own. Cards
come back for review when they are due. Cards are private to the learner.

- GET    /reviews/summary            how many are due now, in all, and learned
- GET    /reviews/due                the cards due now (oldest first)
- GET    /reviews/cards              all my cards (search with q)
- POST   /reviews/cards              save a word
- DELETE /reviews/cards/{id}         remove one
- POST   /reviews/cards/{id}/grade   again | hard | good | easy
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.schemas import StrictModel
from app.core.db import get_db
from app.core.rate_limit import limiter
from app.i18n import tx
from app.models.ai import AIPracticeItem
from app.models.base import as_utc, utcnow
from app.models.reviews import ReviewCard
from app.models.siltigna import SiltignaEntry
from app.rbac.deps import AuthContext, current_auth
from app.reviews.scheduler import LEARNED_DAYS, State, due_after, next_state
from app.siltigna.service import published

router = APIRouter(prefix="/reviews", tags=["reviews"])
MAX_CARDS = 3000
LANGUAGES = ("en", "ar", "am", "silt")
TOO_MANY = tx("You have 3000 word cards, the most you can keep. Remove some you know well to add new ones.")


class CardOut(BaseModel):
    id: str
    language: str
    source: str
    front: str
    back: str
    example: str
    due_at: datetime
    interval_days: float
    reps: int
    lapses: int
    learned: bool
    has_audio: bool = False  # a reviewed Siltigna word with a recording


class CardIn(StrictModel):
    source: Literal["vocabulary", "siltigna", "own"]
    item_id: str | None = Field(default=None, max_length=36)       # vocabulary: the AI vocabulary set
    word: str | None = Field(default=None, max_length=60)          # vocabulary: which word of the set
    entry_id: str | None = Field(default=None, max_length=36)      # siltigna: the dictionary entry
    language: Literal["en", "ar", "am", "silt"] | None = None      # own
    front: str | None = Field(default=None, max_length=120)        # own: the word or phrase
    back: str | None = Field(default=None, max_length=300)         # own: what it means
    example: str | None = Field(default=None, max_length=300)


class GradeIn(StrictModel):
    grade: Literal["again", "hard", "good", "easy"]


def _out(c: ReviewCard, audio: bool = False) -> CardOut:
    return CardOut(id=c.id, language=c.language, source=c.source, front=c.front, back=c.back, example=c.example, due_at=as_utc(c.due_at),
                   interval_days=c.interval_days, reps=c.reps, lapses=c.lapses, learned=c.interval_days >= LEARNED_DAYS, has_audio=audio)


def _audio(db: Session, cards: list[ReviewCard]) -> set[str]:
    ids = [c.siltigna_entry_id for c in cards if c.siltigna_entry_id]
    if not ids:
        return set()
    return set(db.scalars(select(SiltignaEntry.id).where(SiltignaEntry.id.in_(ids), SiltignaEntry.audio_key.is_not(None))))


def _outs(db: Session, cards: list[ReviewCard]) -> list[CardOut]:
    audio = _audio(db, cards)
    return [_out(c, c.siltigna_entry_id in audio) for c in cards]


def _key(text: str) -> str:
    return " ".join(text.split()).lower()[:120]


@router.get("/summary")
def summary(ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> dict:
    uid = ctx.user.id
    total = db.scalar(select(func.count(ReviewCard.id)).where(ReviewCard.user_id == uid)) or 0
    due = db.scalar(select(func.count(ReviewCard.id)).where(ReviewCard.user_id == uid, ReviewCard.due_at <= utcnow())) or 0
    learned = db.scalar(select(func.count(ReviewCard.id)).where(ReviewCard.user_id == uid, ReviewCard.interval_days >= LEARNED_DAYS)) or 0
    return {"due": due, "total": total, "learned": learned}


@router.get("/due", response_model=list[CardOut])
def due_cards(limit: int = Query(default=20, ge=1, le=50), language: str | None = Query(default=None, max_length=8),
              ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[CardOut]:
    stmt = select(ReviewCard).where(ReviewCard.user_id == ctx.user.id, ReviewCard.due_at <= utcnow())
    if language:
        stmt = stmt.where(ReviewCard.language == language)
    return _outs(db, list(db.scalars(stmt.order_by(ReviewCard.due_at).limit(limit))))


@router.get("/cards", response_model=list[CardOut])
def list_cards(q: str = Query(default="", max_length=60), offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100),
               ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> list[CardOut]:
    stmt = select(ReviewCard).where(ReviewCard.user_id == ctx.user.id)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(ReviewCard.front_key.like(like), func.lower(ReviewCard.back).like(like)))
    return _outs(db, list(db.scalars(stmt.order_by(ReviewCard.created_at.desc()).offset(offset).limit(limit))))


@router.post("/cards", response_model=CardOut, status_code=201)
def add_card(body: CardIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> CardOut:
    uid = ctx.user.id
    if not limiter.hit(f"reviewadd:{uid}", 300, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please slow down.")
    if (db.scalar(select(func.count(ReviewCard.id)).where(ReviewCard.user_id == uid)) or 0) >= MAX_CARDS:
        raise HTTPException(status.HTTP_409_CONFLICT, TOO_MANY)
    entry_id = None
    if body.source == "vocabulary":
        item = db.get(AIPracticeItem, body.item_id or "")
        if item is None or item.user_id != uid or item.kind != "vocabulary":
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
        w = next((w for w in item.payload.get("words", []) if _key(w.get("word", "")) == _key(body.word or "")), None)
        if w is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
        language, front, back, example = item.language, w["word"], w["meaning"], w.get("example", "")
    elif body.source == "siltigna":
        e = db.scalar(published(select(SiltignaEntry)).where(SiltignaEntry.id == (body.entry_id or "")))
        if e is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
        language, front = "silt", e.siltigna_text
        back = e.amharic_text + (f" · {e.english_text}" if e.english_text else "")
        example, entry_id = e.example_siltigna or "", e.id
    else:
        if not (body.language and body.front and body.front.strip() and body.back and body.back.strip()):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Write the word and what it means.")
        language, front, back, example = body.language, body.front.strip(), body.back.strip(), (body.example or "").strip()
    key = _key(front)
    existing = db.scalar(select(ReviewCard).where(ReviewCard.user_id == uid, ReviewCard.language == language, ReviewCard.front_key == key))
    if existing is not None:
        return _out(existing)  # already saved: keep its review history
    c = ReviewCard(user_id=uid, language=language, source=body.source, siltigna_entry_id=entry_id, front=front[:120], front_key=key,
                   back=back[:300], example=example[:300])
    db.add(c)
    db.commit()
    return _out(c)


@router.delete("/cards/{card_id}", status_code=204)
def remove_card(card_id: str, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> None:
    c = db.get(ReviewCard, card_id)
    if c is None or c.user_id != ctx.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
    db.delete(c)
    db.commit()


@router.post("/cards/{card_id}/grade", response_model=CardOut)
def grade_card(card_id: str, body: GradeIn, ctx: AuthContext = Depends(current_auth), db: Session = Depends(get_db)) -> CardOut:
    c = db.get(ReviewCard, card_id)
    if c is None or c.user_id != ctx.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")
    if not limiter.hit(f"reviewgrade:{ctx.user.id}", 600, 3600):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please slow down.")
    now = utcnow()
    s = next_state(State(c.ease, c.interval_days, c.reps, c.lapses), body.grade)
    c.ease, c.interval_days, c.reps, c.lapses = s.ease, s.interval_days, s.reps, s.lapses
    c.due_at, c.last_reviewed_at = due_after(now, s), now
    db.commit()
    return _outs(db, [c])[0]
