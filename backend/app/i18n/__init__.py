"""Server messages in the user's language (English, Amharic, Arabic).

Messages are written in English. A message with values is a template: `tx("You can request up to {amount}.", amount=...)`
returns the English text (it is a `str`), and remembers the template and values, so the error handler can translate the
template and then put the values in. Translations live in `server_texts.json` (checked by tests/test_server_texts.py).

The language of a request comes from, in order: the `X-Lisan-Lang` header (the app), the `lisan_lang` cookie (the
website), then the browser's Accept-Language. Anything else is English.
"""
from __future__ import annotations

import json
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from typing import Any

LANGS = ("en", "am", "ar")
_FILE = Path(__file__).with_name("server_texts.json")
current_lang: ContextVar[str] = ContextVar("current_lang", default="en")


class Msg(str):
    """An English message that knows its template and values."""

    template: str
    params: dict[str, Any]

    def __new__(cls, template: str, **params: Any) -> "Msg":
        obj = super().__new__(cls, template.format(**params) if params else template)
        obj.template, obj.params = template, params
        return obj


def tx(template: str, **params: Any) -> Msg:
    return Msg(template, **params)


@lru_cache
def texts() -> dict[str, dict[str, str]]:
    return json.loads(_FILE.read_text(encoding="utf-8")) if _FILE.exists() else {}


def translate(message: str, lang: str | None = None) -> str:
    lang = lang or current_lang.get()
    template, params = (message.template, message.params) if isinstance(message, Msg) else (message, {})
    if lang == "en":
        return str(message)
    out = texts().get(lang, {}).get(template)
    if out is None:
        return str(message)
    try:
        return out.format(**params) if params else out
    except (KeyError, IndexError, ValueError):
        return str(message)


def say(template: str, **params: Any) -> str:
    """A message translated now, for answers that are not errors (e.g. {"message": say("...")})."""
    return translate(tx(template, **params))


def message_of(error: BaseException) -> str:
    """The message an exception was raised with, keeping its template (str(error) would lose it)."""
    first = error.args[0] if error.args else ""
    return first if isinstance(first, str) else str(error)


def join_texts(messages: list[str], lang: str | None = None) -> str:
    """Several messages as one, each translated."""
    return " ".join(translate(m, lang) for m in messages)


def pick_lang(header: str | None, cookie: str | None, accept: str | None) -> str:
    for value in (header, cookie):
        v = (value or "").strip().lower()[:2]
        if v in LANGS:
            return v
    for part in (accept or "").split(","):
        v = part.split(";")[0].strip().lower()[:2]
        if v in LANGS:
            return v
    return "en"
