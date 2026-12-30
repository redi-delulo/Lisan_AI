"""Live video lessons on LiveKit: who may join a lesson room, and the short-lived join pass (an access token).

The pass is a JWT signed with the server's API secret (HS256), exactly as LiveKit expects. It is made here,
on the backend, so the secret never leaves the server. Each pass is for one person, one lesson room, and runs
out when the room closes. Lessons are never recorded: the pass gives no recording or admin rights.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import uuid
from dataclasses import dataclass
from typing import Any

from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class CallServer:
    name: str  # "primary" | "backup"
    url: str
    api_key: str
    api_secret: str


def _server(name: str, url: str, key: str, secret: Any) -> CallServer | None:
    value = secret.get_secret_value() if secret is not None else ""
    if url and key and value:
        return CallServer(name, url.rstrip("/"), key, value)
    return None


def servers(s: Settings | None = None) -> list[CallServer]:
    s = s or get_settings()
    found = [_server("primary", s.calls_url, s.calls_api_key, s.calls_api_secret),
             _server("backup", s.calls_backup_url, s.calls_backup_api_key, s.calls_backup_api_secret)]
    return [x for x in found if x is not None]


def available() -> bool:
    return bool(servers())


def config_problems(s: Settings) -> list[str]:
    out: list[str] = []
    for label, url, key, secret in (("CALLS", s.calls_url, s.calls_api_key, s.calls_api_secret),
                                    ("CALLS_BACKUP", s.calls_backup_url, s.calls_backup_api_key, s.calls_backup_api_secret)):
        given = [bool(url), bool(key), secret is not None]
        if any(given) and not all(given):
            out.append(f"{label}_URL, {label}_API_KEY and {label}_API_SECRET must be set together")
        if url and not url.startswith("wss://"):
            out.append(f"{label}_URL must start with wss://")
        if secret is not None and len(secret.get_secret_value()) < 32:
            out.append(f"{label}_API_SECRET must be at least 32 characters")
    if s.calls_backup_url and not s.calls_url:
        out.append("CALLS_BACKUP_URL is set but CALLS_URL is not: set the main call server first")
    return out


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


TUTOR_AND_STUDENT = ["camera", "microphone", "screen_share", "screen_share_audio"]
PARENT = ["camera", "microphone"]  # a parent who joins can be seen and heard, but does not share a screen


def join_token(server: CallServer, *, identity: str, name: str, room: str, expires_at: int, metadata: dict[str, str],
               sources: list[str] | None = None, now: int | None = None) -> str:
    now = int(time.time()) if now is None else now
    claims = {
        "iss": server.api_key, "sub": identity, "nbf": now - 10, "exp": expires_at, "jti": uuid.uuid4().hex,
        "name": name, "metadata": json.dumps(metadata, separators=(",", ":")),
        "video": {"room": room, "roomJoin": True, "canPublish": True, "canSubscribe": True,
                  "canPublishSources": sources or TUTOR_AND_STUDENT,
                  "canPublishData": True, "canUpdateOwnMetadata": False},  # data: the room's text chat (never stored)
    }
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64(json.dumps(claims, separators=(",", ":")).encode())
    sig = hmac.new(server.api_secret.encode(), f"{header}.{body}".encode(), hashlib.sha256).digest()
    return f"{header}.{body}.{_b64(sig)}"


def read_token(token: str, secret: str) -> dict[str, Any]:
    """Check a pass the way LiveKit does (used by tests and the stand-in server). Raises ValueError."""
    try:
        header, body, sig = token.split(".")
        want = hmac.new(secret.encode(), f"{header}.{body}".encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(want, base64.urlsafe_b64decode(sig + "=" * (-len(sig) % 4))):
            raise ValueError("bad signature")
        if json.loads(base64.urlsafe_b64decode(header + "=" * (-len(header) % 4))).get("alg") != "HS256":
            raise ValueError("bad algorithm")
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except ValueError:
        raise
    except Exception as e:  # noqa: BLE001
        raise ValueError("not a token") from e
    now = time.time()
    if claims.get("exp", 0) < now or claims.get("nbf", 0) > now + 1:
        raise ValueError("expired or not yet valid")
    return claims


def room_name(booking_id: str) -> str:
    return f"lisan-lesson-{booking_id}"


def admin_token(server: CallServer, room: str, now: int | None = None) -> str:
    """A 5-minute pass for the call server's room API (to close a room). Never given to a browser or app."""
    now = int(time.time()) if now is None else now
    claims = {"iss": server.api_key, "sub": "lisan-server", "nbf": now - 10, "exp": now + 300, "jti": uuid.uuid4().hex,
              "video": {"room": room, "roomCreate": True, "roomAdmin": True}}
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64(json.dumps(claims, separators=(",", ":")).encode())
    sig = hmac.new(server.api_secret.encode(), f"{header}.{body}".encode(), hashlib.sha256).digest()
    return f"{header}.{body}.{_b64(sig)}"


def api_base(server: CallServer) -> str:
    """https:// address of the server's room API, from its wss:// (or local ws://) address."""
    return "https://" + server.url[len("wss://"):] if server.url.startswith("wss://") else "http://" + server.url.removeprefix("ws://")


def close_room(server: CallServer, room: str, post=None) -> bool:
    """End a room on the call server: everyone still in it is disconnected. True when the room is gone."""
    import httpx

    post = post or httpx.post
    try:
        r = post(f"{api_base(server)}/twirp/livekit.RoomService/DeleteRoom", json={"room": room}, timeout=10,
                 headers={"Authorization": f"Bearer {admin_token(server, room)}"})
    except Exception:  # noqa: BLE001  (try again on the next run)
        return False
    if r.status_code == 200:
        return True
    try:
        return r.json().get("code") == "not_found"  # already gone (nobody left, or closed before)
    except Exception:  # noqa: BLE001
        return False
