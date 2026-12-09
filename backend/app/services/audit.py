"""Audit logging helper. Callers commit together with the action they record."""
from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.config import get_settings

from app.models.audit import AuditLog

_FORBIDDEN_KEYS = {"password", "token", "api_key", "secret", "content"}


def client_ip(request: Request | None) -> str | None:
    """The visitor's address. Behind proxies, read X-Forwarded-For from the right, skipping only the
    number of hops we trust (entries further left can be forged by the client)."""
    if request is None:
        return None
    hops = get_settings().trusted_proxy_hops
    xff = request.headers.get("x-forwarded-for")
    if hops and xff:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            return parts[-hops] if len(parts) >= hops else parts[0]
    return request.client.host if request.client else None


def record(
    db: Session,
    action: str,
    *,
    actor_user_id: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    request: Request | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    safe_details = {k: v for k, v in (details or {}).items() if k.lower() not in _FORBIDDEN_KEYS}
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        ip_address=client_ip(request),
        details=safe_details,
    )
    db.add(entry)
    return entry
