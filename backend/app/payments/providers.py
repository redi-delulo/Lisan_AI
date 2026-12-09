"""Payment provider adapters. Only Chapa for now (Telebirr, cards and Ethiopian banks through one API).

Docs: https://developer.chapa.co — initialize: POST /transaction/initialize; verify: GET /transaction/verify/{tx_ref};
webhooks are signed with HMAC-SHA256 (headers `x-chapa-signature` over the raw body, `chapa-signature` over the secret).
"""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Protocol

import httpx

from app.core.config import get_settings


class PaymentUnavailable(Exception):
    """The provider is not configured or could not be reached."""


@dataclass
class Checkout:
    checkout_url: str


@dataclass
class Verification:
    status: str              # success | pending | failed | not_found
    amount_cents: int | None
    currency: str | None
    reference: str | None


@dataclass
class Payer:
    email: str
    first_name: str
    last_name: str


class PaymentProvider(Protocol):
    name: str

    def initialize(self, *, tx_ref: str, amount_cents: int, currency: str, payer: Payer, callback_url: str, return_url: str, title: str,
                   description: str) -> Checkout: ...

    def verify(self, tx_ref: str) -> Verification: ...

    def valid_webhook(self, raw_body: bytes, headers: dict[str, str]) -> bool: ...


def to_cents(value: object) -> int | None:
    try:
        return int((Decimal(str(value)) * 100).to_integral_value())
    except (InvalidOperation, ValueError):
        return None


class ChapaProvider:
    name = "chapa"

    def __init__(self, secret_key: str, webhook_secret: str | None, base_url: str, client: httpx.Client | None = None):
        self._key = secret_key
        self._hook = webhook_secret
        self._base = base_url.rstrip("/")
        self._client = client or httpx.Client(timeout=20)

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"}

    def initialize(self, *, tx_ref: str, amount_cents: int, currency: str, payer: Payer, callback_url: str, return_url: str, title: str,
                   description: str) -> Checkout:
        body = {
            "amount": f"{amount_cents / 100:.2f}", "currency": currency, "email": payer.email,
            "first_name": payer.first_name[:50] or "Lisan", "last_name": payer.last_name[:50] or "User", "tx_ref": tx_ref,
            "callback_url": callback_url, "return_url": return_url,
            "customization": {"title": title[:16], "description": description[:50]},
        }
        try:
            r = self._client.post(f"{self._base}/transaction/initialize", json=body, headers=self._headers())
        except httpx.HTTPError as e:
            raise PaymentUnavailable("Could not reach the payment service.") from e
        data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        url = (data.get("data") or {}).get("checkout_url") if isinstance(data, dict) else None
        local_stub = self._base.startswith("http://127.0.0.1") and isinstance(url, str) and url.startswith("http://127.0.0.1")
        if r.status_code != 200 or data.get("status") != "success" or not isinstance(url, str) or not (url.startswith("https://") or local_stub):
            raise PaymentUnavailable(str(data.get("message") or "The payment service refused the request."))
        return Checkout(checkout_url=url)

    def verify(self, tx_ref: str) -> Verification:
        try:
            r = self._client.get(f"{self._base}/transaction/verify/{tx_ref}", headers=self._headers())
        except httpx.HTTPError as e:
            raise PaymentUnavailable("Could not reach the payment service.") from e
        try:
            data = r.json()
        except ValueError:
            raise PaymentUnavailable("Unexpected answer from the payment service.") from None
        d = data.get("data") if isinstance(data, dict) else None
        if r.status_code == 404 or not isinstance(d, dict):
            return Verification("not_found", None, None, None)
        status = str(d.get("status", "")).lower()
        return Verification(status if status in ("success", "pending", "failed") else "pending", to_cents(d.get("amount")),
                            str(d.get("currency") or "") or None, str(d.get("reference") or "") or None)

    def valid_webhook(self, raw_body: bytes, headers: dict[str, str]) -> bool:
        if not self._hook:
            return False
        secret = self._hook.encode()
        x_sig = headers.get("x-chapa-signature", "")
        c_sig = headers.get("chapa-signature", "")
        body_ok = bool(x_sig) and hmac.compare_digest(hmac.new(secret, raw_body, hashlib.sha256).hexdigest(), x_sig)
        key_ok = bool(c_sig) and hmac.compare_digest(hmac.new(secret, secret, hashlib.sha256).hexdigest(), c_sig)
        return body_ok or key_ok


def get_payment_provider() -> PaymentProvider | None:
    s = get_settings()
    if not s.chapa_secret_key:
        return None
    return ChapaProvider(s.chapa_secret_key.get_secret_value(), s.chapa_webhook_secret.get_secret_value() if s.chapa_webhook_secret else None,
                         s.chapa_base_url)
