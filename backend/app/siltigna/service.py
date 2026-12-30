"""Siltigna content rules: normalization, the publish gate, search and retrieval."""
from __future__ import annotations

import re
import unicodedata

from sqlalchemy import Select, and_, case, func, select
from sqlalchemy.orm import Session

from app.models.siltigna import PUBLISHABLE_LICENSES, ContentSource, SiltignaEntry

# Ethiopic letters that are pronounced the same in Amharic/Silt'e and are often
# written interchangeably. Each family is a block of 8 code points
# (7 vowel orders + a labialised form); we fold the variant onto the base family.
_FOLD_FAMILIES = {0x1210: 0x1200, 0x1280: 0x1200, 0x1220: 0x1230, 0x12D0: 0x12A0, 0x1340: 0x1338}
_FOLD = {chr(var + i): chr(base + i) for var, base in _FOLD_FAMILIES.items() for i in range(8)}
_PUNCT = re.compile(r"[፡-፨!-/:-@\[-`{-~«»“”‘’]+")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").lower()
    text = "".join(_FOLD.get(ch, ch) for ch in text)
    text = _PUNCT.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def build_search_text(e: SiltignaEntry) -> str:
    return normalize(" ".join(filter(None, [e.siltigna_text, e.amharic_text, e.english_text or "", e.parent_headword or ""])))


def published(stmt: Select) -> Select:
    """Restrict a query on SiltignaEntry to content students may see: approved AND licensed."""
    return stmt.join(ContentSource, ContentSource.id == SiltignaEntry.source_id).where(
        and_(SiltignaEntry.review_status == "approved", ContentSource.license_status.in_(PUBLISHABLE_LICENSES))
    )


def published_count(db: Session) -> int:
    return db.scalar(published(select(func.count(SiltignaEntry.id)))) or 0


def search(db: Session, query: str, *, limit: int = 20, entry_type: str | None = None) -> list[SiltignaEntry]:
    q = normalize(query)
    if not q:
        return []
    like = f"%{q}%"
    stmt = published(select(SiltignaEntry)).where(SiltignaEntry.search_text.like(like))
    if entry_type:
        stmt = stmt.where(SiltignaEntry.entry_type == entry_type)
    # Exact word matches first, then shorter entries.
    exact = case((func.lower(SiltignaEntry.amharic_text) == query.strip().lower(), 0), (func.lower(SiltignaEntry.siltigna_text) == query.strip().lower(), 0), else_=1)
    return list(db.scalars(stmt.order_by(exact, func.length(SiltignaEntry.search_text)).limit(limit)))


_STOP = {"the", "a", "an", "is", "what", "how", "say", "in", "of", "to", "for", "word", "siltigna", "silte", "silt'e", "ስልጥኛ", "ስልጤ", "ምንድን", "ነው", "እንዴት", "በስልጥኛ"}


def retrieve(db: Session, message: str, *, limit: int = 6) -> list[SiltignaEntry]:
    """Lexical retrieval of approved entries relevant to a student's message (for RAG)."""
    terms = [t for t in normalize(message).split() if len(t) >= 2 and t not in _STOP][:8]
    found: dict[str, SiltignaEntry] = {}
    for term in terms:
        for e in search(db, term, limit=3):
            found.setdefault(e.id, e)
            if len(found) >= limit:
                return list(found.values())
    return list(found.values())


def mentions_siltigna(message: str) -> bool:
    return bool(re.search(r"silt[i'’]?[eg]|siltigna|ስልጥኛ|ስልጤ", message, re.IGNORECASE))
