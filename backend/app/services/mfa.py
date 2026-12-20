"""2-step verification with time-based one-time codes (TOTP, RFC 6238).

Works with Google Authenticator, Microsoft Authenticator, Authy, 1Password, etc.
The shared secret is encrypted at rest with a key derived from SECRET_KEY.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from datetime import datetime, timezone

import pyotp
import segno
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.security import hash_token, tokens_equal

ISSUER = "Lisan AI Tutor"
RECOVERY_CODE_COUNT = 8


def _fernet() -> Fernet:
    raw = get_settings().secret_key.get_secret_value().encode("utf-8")
    key = base64.urlsafe_b64encode(hashlib.sha256(b"lisan-mfa-v1:" + raw).digest())
    return Fernet(key)


def encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str) -> str | None:
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken:
        return None


def new_secret() -> str:
    return pyotp.random_base32()


def provisioning(secret: str, account_label: str) -> tuple[str, str]:
    """Return (otpauth URI, QR code as an SVG data URI)."""
    uri = pyotp.TOTP(secret).provisioning_uri(name=account_label, issuer_name=ISSUER)
    svg = segno.make(uri, error="m").svg_data_uri(scale=5, border=2)
    return uri, svg


def code_step(secret: str, code: str, now: float | None = None) -> int | None:
    """The 30-second time step the code belongs to (now, or one step either side for clock drift); None if wrong."""
    code = code.strip().replace(" ", "")
    if not (code.isdigit() and len(code) == 6):
        return None
    totp = pyotp.TOTP(secret)
    t = time.time() if now is None else now
    current = totp.timecode(datetime.fromtimestamp(t, tz=timezone.utc))
    for step in (current - 1, current, current + 1):
        if hmac.compare_digest(totp.generate_otp(step), code):
            return step
    return None


def use_code(user, secret: str, code: str) -> bool:  # noqa: ANN001 — app.models.user.User
    """Check a code and use it up: each code works once, so a code someone saw or intercepted cannot be replayed."""
    step = code_step(secret, code)
    if step is None or (user.mfa_last_step is not None and step <= user.mfa_last_step):
        return False
    user.mfa_last_step = step
    return True


def verify_code(secret: str, code: str) -> bool:
    """Only checks a code (no use-up). Sign-in and settings use use_code()."""
    return code_step(secret, code) is not None


def new_recovery_codes() -> tuple[list[str], list[str]]:
    """Return (plain codes to show once, hashes to store)."""
    plain = [f"{secrets.token_hex(2)}-{secrets.token_hex(2)}-{secrets.token_hex(2)}" for _ in range(RECOVERY_CODE_COUNT)]
    return plain, [hash_token(c) for c in plain]


def use_recovery_code(hashes: list[str] | None, code: str) -> list[str] | None:
    """If `code` matches an unused recovery code, return the remaining hashes; else None."""
    if not hashes:
        return None
    candidate = hash_token(code.strip().lower())
    for stored in hashes:
        if tokens_equal(stored, candidate):
            return [h for h in hashes if h != stored]
    return None
