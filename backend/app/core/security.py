"""Password hashing and opaque token helpers.

- Passwords: Argon2id via argon2-cffi (OWASP-recommended).
- Session / verification / reset tokens: 256-bit random values. Only a
  SHA-256 hash is stored, so a database leak does not expose live tokens.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from app.i18n import tx

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()

# A real hash used to equalise timing when the email does not exist.
_DUMMY_HASH = _hasher.hash("lisan-timing-equaliser")

PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def validate_password_strength(password: str) -> str | None:
    """Return a simple, user-facing problem description, or None if acceptable."""
    if len(password) < PASSWORD_MIN_LENGTH:
        return tx("Password must be at least {n} characters.", n=PASSWORD_MIN_LENGTH)
    if len(password) > PASSWORD_MAX_LENGTH:
        return tx("Password must be at most {n} characters.", n=PASSWORD_MAX_LENGTH)
    if password.isdigit() or password.isalpha():
        return tx("Use a mix of letters and numbers.")
    return None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
