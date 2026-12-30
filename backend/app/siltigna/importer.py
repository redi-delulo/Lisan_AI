"""Import the Siltigna dictionary or proverbs PDF into the review queue.

    python -m app.siltigna.importer lexicon  /path/Amharic_Silte_Lexicon.pdf
    python -m app.siltigna.importer proverbs /path/Silte_Proverbs.pdf

Every imported entry is UNREVIEWED and its source is PENDING_PERMISSION, so
nothing is visible to students or the AI until (1) an administrator records
the copyright holder's permission and (2) reviewers approve entries one by one.
Re-running is safe: entries already imported are skipped.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.siltigna import ContentSource, SiltignaEntry
from app.siltigna.lexicon_parser import parse_pages
from app.siltigna.proverbs_parser import parse_spreads
from app.siltigna.service import build_search_text

SOURCES = {
    "lexicon": dict(
        key="musa-2014-amharic-silte-dictionary", kind="dictionary",
        title="Amharic–Silt'e / Silt'e–Amharic Dictionary (የአማርኛ-ስልጥኛ መዝገበ ቃላት)",
        author="Hussein M. Musa", publisher="In consultation with SIL Ethiopia", year=2014,
        license_notes="© 2014, all rights reserved. Written permission required before use.",
    ),
    "proverbs": dict(
        key="musa-mohammed-2015-silte-proverbs", kind="proverbs",
        title="Silt'e Proverbs (መህማቾት – የስልጤ ምሳሌያዊ አነጋገሮች)",
        author="Hussein M. Musa; Awel Mohammed", publisher="", year=2015,
        license_notes="Originally published 1995; this edition © 2015. Written permission required before use.",
    ),
}


def _key(*parts: object) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:64]


def get_or_create_source(db: Session, kind: str, sha256: str | None) -> ContentSource:
    spec = SOURCES[kind]
    src = db.scalar(select(ContentSource).where(ContentSource.key == spec["key"]))
    if src is None:
        src = ContentSource(**spec, license_status="pending_permission", file_sha256=sha256)
        db.add(src)
        db.flush()
    return src


def import_lexicon_pages(db: Session, pages: list[str], first_page: int, sha256: str | None = None) -> tuple[int, int]:
    src = get_or_create_source(db, "lexicon", sha256)
    existing = set(db.scalars(select(SiltignaEntry.import_key).where(SiltignaEntry.source_id == src.id)))
    added = skipped = 0
    for r in parse_pages(pages, first_page):
        key = _key(r.amharic, r.sense, "፥".join(r.siltigna), r.parent_headword)
        if key in existing:
            skipped += 1
            continue
        existing.add(key)
        e = SiltignaEntry(
            source_id=src.id, import_key=key, source_ref=f"p. {r.page}" if r.page else "",
            entry_type="phrase" if " " in r.amharic.strip() else "word",
            siltigna_text="፥ ".join(r.siltigna), amharic_text=r.amharic, part_of_speech=r.part_of_speech,
            sense=r.sense, parent_headword=r.parent_headword, example_amharic=r.example_amharic,
            example_siltigna=r.example_siltigna, see_also=r.see_also, review_status="unreviewed",
        )
        e.search_text = build_search_text(e)
        db.add(e)
        added += 1
    db.commit()
    return added, skipped


def import_proverb_spreads(db: Session, spreads: list[str], sha256: str | None = None) -> tuple[int, int]:
    src = get_or_create_source(db, "proverbs", sha256)
    existing = set(db.scalars(select(SiltignaEntry.import_key).where(SiltignaEntry.source_id == src.id)))
    added = skipped = 0
    for r in parse_spreads(spreads):
        key = _key(r.siltigna, r.amharic)
        if key in existing:
            skipped += 1
            continue
        existing.add(key)
        e = SiltignaEntry(
            source_id=src.id, import_key=key, source_ref=f"p. {r.page}", entry_type="proverb",
            siltigna_text=r.siltigna, amharic_text=r.amharic, note=r.note, review_status="unreviewed",
        )
        e.search_text = build_search_text(e)
        db.add(e)
        added += 1
    db.commit()
    return added, skipped


def main() -> int:
    from app.core.db import SessionLocal

    parser = argparse.ArgumentParser(prog="app.siltigna.importer")
    parser.add_argument("kind", choices=["lexicon", "proverbs"])
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--first-page", type=int, default=20, help="lexicon: first PDF page with entries (1-based)")
    args = parser.parse_args()
    if not args.pdf.is_file():
        print(f"File not found: {args.pdf}", file=sys.stderr)
        return 2
    data = args.pdf.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    pages = [p.extract_text() or "" for p in PdfReader(args.pdf).pages]
    with SessionLocal() as db:
        if args.kind == "lexicon":
            added, skipped = import_lexicon_pages(db, pages[args.first_page - 1:], args.first_page, sha)
        else:
            added, skipped = import_proverb_spreads(db, pages, sha)
    print(f"Imported {added} new entries ({skipped} already present). All are UNREVIEWED and the source is PENDING PERMISSION.")
    print("Nothing is visible to students until a licence is recorded and reviewers approve entries.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
