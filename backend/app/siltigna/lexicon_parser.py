"""Parser for the text layer of the Amharic–Silt'e Dictionary (Hussein M. Musa, SIL Ethiopia, 2014).

Entry format (from the dictionary's own guide, section 1 and 5):

    HEADWORD POS. {SILTE₁፥ SILTE₂} [Amharic example። Silt'e example።] [ተመ. CROSS-REF]
    HEADWORD POS. 1 • {...}
                  2 • {...} ተመ. X
    – SUB-ENTRY {...}                derived / compound form of the previous headword

Headwords are Amharic; text in {…} is Silt'e. "ተመ." means "see also".

The book is copyrighted. This module only turns the text into records; the
importer stores them as UNREVIEWED and NOT LICENSED, and nothing is shown to
students or used by the AI until a licence is recorded and a reviewer approves
each entry. Do not commit extracted data to the repository.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

POS_MAP = {
    "ስ": "noun", "ግ": "verb", "ቅ": "adjective", "ተወ": "adverb", "ተግ": "adverb",
    "መፃ": "conjunction", "መዋ": "preposition", "ተስ": "pronoun", "ረግ": "auxiliary verb",
    "ቀአ": "interjection", "ቃአ": "interjection",
}

_ETH = r"ሀ-፿"
_PAGE_NUMBER = re.compile(r"^\s*\d+\s+\d+\s+\d+\s*$")          # e.g. "28311 11 11" (top of page only)
_SECTION_LETTER = re.compile(rf"^\s*[{_ETH}]\s*$")              # e.g. "መ"
_POS = re.compile(rf"^(?P<pos>[{_ETH}]{{1,3}})\.\s*")
_SENSE = re.compile(r"^(?P<num>\d+)\s*•\s*")
_XREF = re.compile(r"\s*ተመ\.\s*(?P<xref>[^{}]+?)\s*$")


@dataclass
class LexiconRecord:
    amharic: str                      # headword or sub-entry form (Amharic)
    siltigna: list[str]               # Silt'e equivalents for this sense
    part_of_speech: str | None
    sense: int | None
    parent_headword: str | None       # set for "–" sub-entries
    example_amharic: str | None = None
    example_siltigna: str | None = None
    see_also: str | None = None
    page: int | None = None
    raw: str = ""
    notes: list[str] = field(default_factory=list)


def _split_variants(inside: str) -> list[str]:
    parts = re.split(r"[፥፤፣]", inside)
    return [re.sub(r"\s+", " ", p).strip() for p in parts if p.strip()]


def logical_lines(page_text: str) -> list[str]:
    """Drop running headers, page numbers and section letters; re-join lines broken inside {…}."""
    lines = page_text.split("\n")
    out: list[str] = []
    buf = ""
    for i, line in enumerate(lines):
        if i == 0:
            continue  # running header: first and last headword of the page
        if (i <= 2 and _PAGE_NUMBER.match(line)) or _SECTION_LETTER.match(line) or not line.strip():
            continue
        piece = line.strip()
        if buf:
            joiner = "" if buf.endswith("-") else " "
            buf = buf + joiner + piece
        else:
            buf = piece
        if buf.count("{") <= buf.count("}"):
            # A line with no "{" (and not a "see also") continues the previous entry,
            # e.g. a wrapped example sentence.
            if "{" not in buf and not buf.startswith("ተመ.") and out:
                out[-1] = out[-1] + " " + buf
            else:
                out.append(buf)
            buf = ""
    if buf:
        out.append(buf)
    return out


def _parse_body(text: str) -> tuple[str | None, int | None, list[str], str | None, str | None, str | None] | None:
    """Parse 'POS. N • {…} rest'. Returns (pos, sense, variants, ex_am, ex_sil, see_also)."""
    pos = None
    m = _POS.match(text)
    if m and m.group("pos") in POS_MAP:
        pos = POS_MAP[m.group("pos")]
        text = text[m.end():]
    sense = None
    m = _SENSE.match(text)
    if m:
        sense = int(m.group("num"))
        text = text[m.end():]
    if not text.startswith("{") or "}" not in text:
        return None
    close = text.index("}")
    variants = _split_variants(text[1:close])
    rest = text[close + 1:]
    see_also = None
    xm = _XREF.search(rest)
    if xm:
        see_also = xm.group("xref").strip()
        rest = rest[: xm.start()]
    ex_am = ex_sil = None
    sentences = [s.strip() for s in rest.split("።") if s.strip()]
    if len(sentences) >= 2:
        ex_am, ex_sil = sentences[0] + "።", sentences[1] + "።"
    return pos, sense, variants, ex_am, ex_sil, see_also


def parse_page(page_text: str, page_number: int | None = None) -> list[LexiconRecord]:
    records: list[LexiconRecord] = []
    current_head: str | None = None
    for line in logical_lines(page_text):
        xref_only = re.match(r"^ተመ\.\s*(.+)$", line)
        if xref_only and records:
            records[-1].see_also = xref_only.group(1).strip()
            continue
        sense_only = _SENSE.match(line)
        if sense_only and records:
            body = _parse_body(line)
            if body:
                pos, sense, variants, ex_am, ex_sil, xref = body
                last = records[-1]
                records.append(LexiconRecord(last.amharic, variants, last.part_of_speech, sense, last.parent_headword,
                                             ex_am, ex_sil, xref, page_number, line))
            continue
        sub = line.startswith(("–", "-"))
        text = line.lstrip("–- ").strip()
        brace = text.find("{")
        if brace <= 0:
            continue
        # The headword is everything before the POS / sense / brace.
        head_part = text[:brace]
        m = re.match(rf"^(?P<head>.+?)\s+(?=(?:[{_ETH}]{{1,3}}\.\s*)?(?:\d+\s*•\s*)?$)", head_part)
        head = (m.group("head") if m else head_part).strip()
        body = _parse_body(text[len(head):].strip())
        if not body or not head:
            continue
        pos, sense, variants, ex_am, ex_sil, xref = body
        if sub:
            records.append(LexiconRecord(head, variants, pos, sense, current_head, ex_am, ex_sil, xref, page_number, line))
        else:
            current_head = head
            records.append(LexiconRecord(head, variants, pos, sense, None, ex_am, ex_sil, xref, page_number, line))
    return records


def parse_pages(pages: list[str], first_page_number: int = 1) -> list[LexiconRecord]:
    out: list[LexiconRecord] = []
    for offset, text in enumerate(pages):
        out.extend(parse_page(text, first_page_number + offset))
    return out
