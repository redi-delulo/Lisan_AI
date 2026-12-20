"""Pronunciation recordings for Siltigna entries.

Reviewers (native speakers) record a word. Phones and browsers record in different formats (Chrome: WebM/Opus,
Safari and iPhone: MP4/AAC, Android: often Ogg or 3GP), and iPhones cannot play WebM. So every recording is
converted on the server to one format that plays everywhere: MP3, mono, at most 10 seconds.

Needs the `ffmpeg` program on the server (railpack.json installs it on Railway). Without it, recording is turned
off and says so; nothing else breaks.
"""
from __future__ import annotations

import hashlib
import hmac
import shutil
import subprocess
import time

from app.core.config import get_settings

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_SECONDS = 10
URL_TTL_SECONDS = 15 * 60


class AudioError(ValueError):
    """A recording we cannot use (message is shown to the reviewer)."""


def sniff(data: bytes) -> str | None:
    """The container format, from the first bytes only (never from the file name or the browser's claim)."""
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"  # also Matroska; ffmpeg reads both with the same demuxer
    if data[:4] == b"OggS":
        return "ogg"
    if data[4:8] == b"ftyp":
        return "mp4"  # also .m4a and .3gp
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0):
        return "mp3"
    return None


_DEMUXER = {"webm": "matroska", "ogg": "ogg", "mp4": "mov", "wav": "wav", "mp3": "mp3"}


def available() -> bool:
    return shutil.which("ffmpeg") is not None


def to_mp3(data: bytes) -> bytes:
    if not data:
        raise AudioError("The recording is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise AudioError("The recording is too long. Please keep it under 10 seconds.")
    fmt = sniff(data)
    if fmt is None:
        raise AudioError("Please send a sound recording (WebM, Ogg, MP4/M4A, WAV or MP3).")
    exe = shutil.which("ffmpeg")
    if exe is None:
        raise RuntimeError("ffmpeg is not installed")
    # The input format is fixed (no guessing), only the pipe is allowed, and metadata is dropped.
    cmd = [exe, "-nostdin", "-hide_banner", "-loglevel", "error", "-protocol_whitelist", "pipe", "-f", _DEMUXER[fmt],
           "-i", "pipe:0", "-t", str(MAX_SECONDS), "-vn", "-map_metadata", "-1", "-ac", "1", "-ar", "22050", "-c:a", "libmp3lame",
           "-b:a", "64k", "-f", "mp3", "pipe:1"]
    try:
        out = subprocess.run(cmd, input=data, capture_output=True, timeout=20, check=False)  # noqa: S603 — fixed arguments, no shell
    except subprocess.TimeoutExpired:
        raise AudioError("Could not read this recording. Please try again.") from None
    if out.returncode != 0 or len(out.stdout) < 500:
        raise AudioError("Could not read this recording. Please try again.")
    return out.stdout


def _sig(entry_id: str, audio_key: str, exp: int) -> str:
    key = get_settings().secret_key.get_secret_value().encode()
    return hmac.new(key, f"silt-audio:{entry_id}:{audio_key}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def signed_query(entry_id: str, audio_key: str, now: float | None = None) -> str:
    """A short-lived link for the app's audio player (players cannot send a sign-in header)."""
    exp = int((now or time.time()) + URL_TTL_SECONDS)
    return f"exp={exp}&sig={_sig(entry_id, audio_key, exp)}"


def check_signature(entry_id: str, audio_key: str, exp: int, sig: str) -> bool:
    return exp >= time.time() and hmac.compare_digest(sig, _sig(entry_id, audio_key, exp))
