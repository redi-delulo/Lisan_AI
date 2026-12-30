"""Uploaded Word files are parsed safely: no entity-expansion tricks, no zip bombs."""
import io
import zipfile

import pytest

from app.school import extract
from app.school.extract import extract_pages


def _docx(xml: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", xml)
    return buf.getvalue()


NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def test_normal_docx_text_is_read():
    pages = extract_pages("docx", _docx(f'<w:document {NS}><w:body><w:p><w:r><w:t>Chapter 1 Numbers</w:t></w:r></w:p></w:body></w:document>'))
    assert pages[0].text == "Chapter 1 Numbers"


def test_entity_expansion_is_refused():
    bomb = ('<?xml version="1.0"?><!DOCTYPE d [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">'
            '<!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]>'
            f'<w:document {NS}><w:body><w:p><w:r><w:t>&c;</w:t></w:r></w:p></w:body></w:document>')
    with pytest.raises(Exception):
        extract_pages("docx", _docx(bomb))


def test_zip_bomb_is_refused(monkeypatch):
    monkeypatch.setattr(extract, "MAX_DOCX_XML_BYTES", 1000)
    big = f'<w:document {NS}><w:body>' + "<w:p><w:r><w:t>x</w:t></w:r></w:p>" * 500 + "</w:body></w:document>"
    with pytest.raises(ValueError, match="too large"):
        extract_pages("docx", _docx(big))
