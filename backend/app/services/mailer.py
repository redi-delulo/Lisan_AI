"""Outgoing email. `console` for development, `resend` for production."""
from __future__ import annotations

import logging

import httpx

from app.core.config import get_settings

log = logging.getLogger("lisan.mail")

# Development/test only: the last messages sent, so tests can read links.
OUTBOX: list[dict[str, str]] = []


def send_email(to: str, subject: str, text: str) -> None:
    settings = get_settings()
    if settings.email_backend == "console":
        if settings.environment == "production":  # also enforced at startup
            raise RuntimeError("Console email backend is not allowed in production")
        OUTBOX.append({"to": to, "subject": subject, "text": text})
        del OUTBOX[:-50]
        log.info("DEV EMAIL to=%s subject=%s\n%s", to, subject, text)
        return

    assert settings.resend_api_key is not None
    response = httpx.post(
        "https://api.resend.com/emails",
        headers={"Authorization": f"Bearer {settings.resend_api_key.get_secret_value()}"},
        json={"from": settings.email_from, "to": [to], "subject": subject, "text": text},
        timeout=15,
    )
    if response.status_code >= 400:
        # Do not log the body: it can echo the recipient's details.
        log.error("Email delivery failed with status %s", response.status_code)
        raise RuntimeError("Email delivery failed")
