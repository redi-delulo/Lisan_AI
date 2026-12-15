"""Text extraction, chapter proposal and chunking for textbooks."""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass

from defusedxml import ElementTree  # blocks entity-expansion ("billion laughs") and external-entity tricks

from app.siltigna.service import normalize


# Text of a Word file, unpacked. Real textbooks are a few MB; this stops zip bombs.
MAX_DOCX_XML_BYTES = 60 * 1024 * 1024


@dataclass
class Page:
    number: int | None  # 1-based page; None for DOCX/TXT (no fixed pages)
    text: str


def extract_pages(kind: str, data: bytes) -> list[Page]:
    if kind == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return [Page(i + 1, (p.extract_text() or "").strip()) for i, p in enumerate(reader.pages)]
    if kind == "docx":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_XML_BYTES:  # a small upload that unpacks to gigabytes ("zip bomb")
                raise ValueError("This Word file is too large to read. Please save it as PDF and upload again.")
            root = ElementTree.fromstring(z.read(info))
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        paras = ["".join(t.text or "" for t in p.iter(f"{ns}t")) for p in root.iter(f"{ns}p")]
        return [Page(None, "\n".join(paras).strip())]
    return [Page(None, data.decode("utf-8").strip())]


_WORDS = {w: i + 1 for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split())}
_AM_ORD = {w: i + 1 for i, w in enumerate("አንድ ሁለት ሦስት አራት አምስት ስድስት ሰባት ስምንት ዘጠኝ አስር አስራ".split())}
_HEADING = re.compile(r"^\s*(?:unit|chapter)\s+(?P<num>\d{1,2}|[a-z]+)\b[\s:.\-–]*(?P<title>.*)$", re.IGNORECASE)
_HEADING_AM = re.compile(r"^\s*(?:ምዕራፍ|ምእራፍ|ክፍል)\s+(?P<num>\d{1,2}|\S+)[\s:፡.\-–]*(?P<title>.*)$")
_TOC_LINE = re.compile(r"(\.{3,}|…{2,}|\s{3,})\s*\d+\s*$")


@dataclass
class ProposedChapter:
    number: int
    title: str
    start_page: int | None


def _num(token: str) -> int | None:
    token = token.lower()
    if token.isdigit():
        return int(token)
    return _WORDS.get(token) or _AM_ORD.get(token)


def propose_chapters(pages: list[Page]) -> list[ProposedChapter]:
    """Find 'Unit 1 …' / 'Chapter 2 …' / 'ምዕራፍ ሶስት …' headings; skip table-of-contents lines.
    Takes the first real occurrence of each number, in increasing order."""
    found: dict[int, ProposedChapter] = {}
    last = 0
    for page in pages:
        for line in page.text.split("\n")[:40]:  # headings appear near the top of a page
            if _TOC_LINE.search(line):
                continue
            m = _HEADING.match(line) or _HEADING_AM.match(line)
            if not m:
                continue
            n = _num(m.group("num"))
            if n is None or n in found or n <= last or n > 60:
                continue
            title = re.sub(r"\s+", " ", m.group("title")).strip(" :.-–") or f"Chapter {n}"
            found[n] = ProposedChapter(n, title[:200], page.number)
            last = n
    if not found:
        return [ProposedChapter(1, "Whole book", pages[0].number if pages else None)]
    return [found[k] for k in sorted(found)]


@dataclass
class Chunk:
    page: int | None
    text: str
    search_text: str


def chunk_pages(pages: list[Page], target: int = 1200) -> list[Chunk]:
    chunks: list[Chunk] = []
    for page in pages:
        paras = [p.strip() for p in re.split(r"\n\s*\n|\n(?=[A-Zሀ-፿0-9])", page.text) if p.strip()]
        buf = ""
        for para in paras:
            if buf and len(buf) + len(para) > target:
                chunks.append(Chunk(page.number, buf, normalize(buf)))
                buf = ""
            while len(para) > target * 1.5:  # very long paragraph: split at a sentence end
                cut = max(para.rfind(". ", 0, target), para.rfind("። ", 0, target), target)
                chunks.append(Chunk(page.number, para[: cut + 1].strip(), normalize(para[: cut + 1])))
                para = para[cut + 1 :].strip()
            buf = f"{buf}\n{para}".strip()
        if buf:
            chunks.append(Chunk(page.number, buf, normalize(buf)))
    return chunks
