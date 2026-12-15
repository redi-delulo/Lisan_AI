"""Simple sliding-window rate limiter.

This in-process implementation is correct for a single API instance.
When the API is scaled to several instances, replace the store with Redis
(the interface `hit(key, limit, window_seconds)` stays the same).
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    # Forget keys that have been quiet for an hour, so many different visitors (or an attack from many
    # addresses) cannot make the store grow without limit. Checked at most once a minute.
    _PRUNE_EVERY = 60.0
    _IDLE = 3600.0

    def _prune(self, now: float) -> None:
        if now - getattr(self, "_last_prune", 0.0) < self._PRUNE_EVERY:
            return
        self._last_prune = now
        for k in [k for k, b in self._hits.items() if not b or now - b[-1] > self._IDLE]:
            del self._hits[k]

    def hit(self, key: str, limit: int, window_seconds: float) -> bool:
        """Record one hit. Return True if allowed, False if over the limit."""
        now = time.monotonic()
        with self._lock:
            self._prune(now)
            bucket = self._hits[key]
            while bucket and now - bucket[0] > window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()
