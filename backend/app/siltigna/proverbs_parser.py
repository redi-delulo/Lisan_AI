"""Parser for the text layer of *Silt'e Proverbs* (Hussein M. Musa & Awel Mohammed, 2015 edition).

Layout: each proverb is a Silt'e sentence followed by its Amharic meaning,
sometimes with an explanation in parentheses. The PDF holds printed booklet
spreads (two printed pages per PDF page, out of order), so we split by the
printed page numbers and keep only the proverb section (printed pages 13–227).

Copyrighted: records are imported as unreviewed and unlicensed. Do not commit
extracted data to the repository.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_PAGE_NO = re.compile(r"^\s*(\d{1,3})\s*$")
_SECTION = re.compile(r"^\s*-\s*[ሀ-፿]\s*-\s*$")
FIRST_PROVERB_PAGE, LAST_PROVERB_PAGE = 13, 227


@dataclass
class ProverbRecord:
    siltigna: str
    amharic: str
    note: str | None
    page: int


def printed_pages(pdf_page_text: str) -> list[tuple[int, list[str]]]:
    """Split one PDF page (a spread) into (printed page number, lines)."""
    pages: list[tuple[int, list[str]]] = []
    current: tuple[int, list[str]] | None = None
    for line in pdf_page_text.split("\n"):
        m = _PAGE_NO.match(line)
        if m:
            current = (int(m.group(1)), [])
            pages.append(current)
            continue
        if current is not None and line.strip():
            current[1].append(line.strip())
    return pages


def _complete(buf: str) -> bool:
    return buf.count("(") <= buf.count(")") and (buf.endswith("።") or buf.endswith("።)") or buf.endswith(")"))


def sentences(lines: list[str]) -> list[str]:
    out: list[str] = []
    buf = ""
    for line in lines:
        if _SECTION.match(line):
            continue
        buf = f"{buf} {line}".strip() if buf else line
        if _complete(buf):
            out.append(buf)
            buf = ""
    return out


def parse_spreads(pdf_pages: list[str]) -> list[ProverbRecord]:
    records: list[ProverbRecord] = []
    for text in pdf_pages:
        for number, lines in printed_pages(text):
            if not FIRST_PROVERB_PAGE <= number <= LAST_PROVERB_PAGE:
                continue
            units = sentences(lines)
            for i in range(0, len(units) - 1, 2):
                silt, am = units[i], units[i + 1]
                note = None
                m = re.search(r"\((.+)\)\s*$", am)
                if m and am.index("(") > 0:
                    note = m.group(1).strip()
                    am = am[: am.index("(")].strip()
                records.append(ProverbRecord(silt, am, note, number))
    records.sort(key=lambda r: r.page)
    return records
