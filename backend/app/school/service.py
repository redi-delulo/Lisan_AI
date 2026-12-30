"""Textbook processing, the publish gate for school content, and passage retrieval."""
from __future__ import annotations

import logging
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.school import Chapter, DocumentChunk, StoredFile, Textbook, TextbookVersion
from app.models.siltigna import PUBLISHABLE_LICENSES, ContentSource
from app.school.extract import chunk_pages, extract_pages, propose_chapters
from app.services.storage import get_storage
from app.siltigna.service import normalize

log = logging.getLogger("lisan.school")

KIND_BY_TYPE = {"application/pdf": "pdf", "text/plain; charset=utf-8": "txt"}


def file_kind(f: StoredFile) -> str:
    return KIND_BY_TYPE.get(f.content_type, "docx")


def process_version(db: Session, version_id: str) -> None:
    """Extract text, propose chapters and build passages. Safe to call from a background task."""
    v = db.get(TextbookVersion, version_id)
    if v is None or v.status != "processing":
        return
    f = db.get(StoredFile, v.file_id)
    assert f is not None
    try:
        pages = extract_pages(file_kind(f), get_storage().read(f.storage_key))
    except ValueError as e:  # a clear, safe message from the extractor (e.g. file too large once unpacked)
        v.status, v.error = "failed", str(e)
        db.commit()
        return
    except Exception:  # noqa: BLE001 - report a simple error, keep details in logs
        log.exception("Text extraction failed for version %s", v.id)
        v.status, v.error = "failed", "The text could not be read from this file."
        db.commit()
        return
    v.page_count = len(pages) if pages and pages[0].number is not None else None
    if sum(len(p.text) for p in pages) < 40 * max(1, len(pages)) * 0.25:
        v.status = "failed"
        v.error = "This file has almost no text (it may be scanned images). Scanned books need OCR, which is not supported yet."
        db.commit()
        return

    proposed = propose_chapters(pages)
    last_page = pages[-1].number if pages else None
    chapters: list[Chapter] = []
    for i, pc in enumerate(proposed):
        nxt = proposed[i + 1].start_page if i + 1 < len(proposed) else None
        end = (nxt - 1) if (nxt is not None) else last_page
        ch = Chapter(textbook_version_id=v.id, number=pc.number, title=pc.title, start_page=pc.start_page, end_page=end, review_status="proposed")
        db.add(ch)
        chapters.append(ch)
    db.flush()
    for i, c in enumerate(chunk_pages(pages)):
        db.add(DocumentChunk(textbook_version_id=v.id, page=c.page, ordinal=i, text=c.text, search_text=c.search_text))
    db.flush()
    assign_chunks(db, v.id)
    v.status, v.error = "ready_for_review", None
    db.commit()


def assign_chunks(db: Session, version_id: str) -> None:
    """(Re)attach passages to chapters by page range (after a reviewer edits ranges)."""
    chapters = list(db.scalars(select(Chapter).where(Chapter.textbook_version_id == version_id, Chapter.review_status != "rejected").order_by(Chapter.number)))
    for chunk in db.scalars(select(DocumentChunk).where(DocumentChunk.textbook_version_id == version_id)):
        chunk.chapter_id = None
        if chunk.page is None:
            chunk.chapter_id = chapters[0].id if len(chapters) == 1 else None
            continue
        for ch in chapters:
            if ch.start_page is not None and ch.start_page <= chunk.page and (ch.end_page is None or chunk.page <= ch.end_page):
                chunk.chapter_id = ch.id
                break


def licence_ok(db: Session, textbook: Textbook) -> bool:
    src = db.get(ContentSource, textbook.source_id)
    return src is not None and src.license_status in PUBLISHABLE_LICENSES


def published_version(db: Session, textbook: Textbook) -> TextbookVersion | None:
    if not licence_ok(db, textbook):
        return None
    return db.scalar(select(TextbookVersion).where(TextbookVersion.textbook_id == textbook.id, TextbookVersion.status == "published"))


def published_chapter(db: Session, chapter_id: str) -> tuple[Chapter, TextbookVersion, Textbook] | None:
    """A chapter students may see: approved, in the published version, of a licensed textbook."""
    ch = db.get(Chapter, chapter_id)
    if ch is None or ch.review_status != "approved":
        return None
    v = db.get(TextbookVersion, ch.textbook_version_id)
    if v is None or v.status != "published":
        return None
    tb = db.get(Textbook, v.textbook_id)
    if tb is None or not licence_ok(db, tb):
        return None
    return ch, v, tb


def retrieve_passages(db: Session, chapter: Chapter, question: str, k: int = 5) -> list[DocumentChunk]:
    chunks = list(db.scalars(select(DocumentChunk).where(DocumentChunk.chapter_id == chapter.id).order_by(DocumentChunk.ordinal)))
    terms = {t for t in normalize(question).split() if len(t) >= 3}
    scored = []
    for c in chunks:
        words = c.search_text.split()
        score = sum(words.count(t) for t in terms) + sum(1 for t in terms if t in c.search_text) * 2
        scored.append((score, c.ordinal, c))
    best = [c for s, _, c in sorted(scored, key=lambda x: (-x[0], x[1])) if s > 0][:k]
    return best or chunks[:3]


def label_for(chunk: DocumentChunk, i: int) -> str:
    return f"p{chunk.page}" if chunk.page is not None else f"e{i + 1}"


def page_label(label: str) -> str:
    m = re.fullmatch(r"p(\d+)", label)
    return f"page {m.group(1)}" if m else "excerpt"
