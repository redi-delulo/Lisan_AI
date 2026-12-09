"""2-step verification with time-based one-time codes (TOTP, RFC 6238).

Works with Google Authenticator, Microsoft Authenticator, Authy, 1Password, etc.
The shared secret is encrypted at rest with a key derived from SECRET_KEY.
"""
from __future__ import annotations

import base64
import hashlib
import secrets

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


def verify_code(secret: str, code: str) -> bool:
    code = code.strip().replace(" ", "")
    return code.isdigit() and len(code) == 6 and pyotp.TOTP(secret).verify(code, valid_window=1)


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
