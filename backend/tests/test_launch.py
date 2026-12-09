"""Launch checks: readiness probe and client IP behind proxies."""
from __future__ import annotations

from starlette.requests import Request

from app.core import config
from app.services.audit import client_ip
from tests.conftest import make_client


def req(xff: str | None, peer: str = "10.0.0.9") -> Request:
    headers = [(b"x-forwarded-for", xff.encode())] if xff else []
    return Request({"type": "http", "headers": headers, "client": (peer, 1234)})


def test_readiness_checks_database():
    r = make_client().get("/api/v1/health/ready")
    assert r.status_code == 200 and r.json() == {"status": "ready"}


def test_client_ip_trusts_only_configured_hops(monkeypatch):
    s = config.get_settings()
    monkeypatch.setattr(s, "trusted_proxy_hops", 0)
    assert client_ip(req("1.2.3.4")) == "10.0.0.9"  # not behind a trusted proxy: ignore the header
    monkeypatch.setattr(s, "trusted_proxy_hops", 1)
    assert client_ip(req("6.6.6.6, 41.1.2.3")) == "41.1.2.3"  # a forged left entry is ignored
    monkeypatch.setattr(s, "trusted_proxy_hops", 2)
    assert client_ip(req("6.6.6.6, 41.1.2.3, 10.1.1.1")) == "41.1.2.3"
    assert client_ip(req(None)) == "10.0.0.9"
