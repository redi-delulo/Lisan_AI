"""Sliding-window rate limiter: at most `limit` hits per key in the last `window_seconds`.

Two stores, same interface `hit(key, limit, window_seconds) -> bool`:

- In memory (default): right for one API server.
- Redis (set RATE_LIMIT_REDIS_URL): shared by all API servers, so limits add up across them. One small Lua script
  per hit does the whole check-and-record atomically on the Redis server, using Redis's own clock (servers with
  slightly different clocks still agree). Keys expire by themselves after their window.

If Redis cannot be reached, the limiter falls back to the in-memory store for that hit (and logs it), so limits
keep working per server instead of either blocking everyone or letting everything through.
"""
from __future__ import annotations

import logging
import secrets
import threading
import time
from collections import defaultdict, deque

log = logging.getLogger("lisan.rate_limit")


class MemoryRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._last_prune = 0.0

    # Forget keys that have been quiet for an hour, so many different visitors (or an attack from many
    # addresses) cannot make the store grow without limit. Checked at most once a minute.
    _PRUNE_EVERY = 60.0
    _IDLE = 3600.0

    def _prune(self, now: float) -> None:
        if now - self._last_prune < self._PRUNE_EVERY:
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


# KEYS[1] = the key; ARGV = limit, window in microseconds, a unique member. Returns 1 if allowed, 0 if not.
_LUA = """
local t = redis.call('TIME')
local now = tonumber(t[1]) * 1000000 + tonumber(t[2])
local window = tonumber(ARGV[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[1]) then
  return 0
end
redis.call('ZADD', KEYS[1], now, ARGV[3])
redis.call('PEXPIRE', KEYS[1], math.ceil(window / 1000))
return 1
"""


class RedisRateLimiter:
    PREFIX = "lisan:rl:"

    def __init__(self, url: str) -> None:
        import redis  # only needed when Redis is configured

        self._redis = redis.Redis.from_url(url, socket_timeout=0.5, socket_connect_timeout=0.5)
        self._script = self._redis.register_script(_LUA)
        self._fallback = MemoryRateLimiter()
        self._warned_at = 0.0

    def hit(self, key: str, limit: int, window_seconds: float) -> bool:
        try:
            member = f"{time.time_ns()}-{secrets.token_hex(4)}"
            return bool(self._script(keys=[self.PREFIX + key], args=[limit, int(window_seconds * 1_000_000), member]))
        except Exception:  # noqa: BLE001 — Redis down or slow: keep limiting on this server
            now = time.monotonic()
            if now - self._warned_at > 60:
                self._warned_at = now
                log.exception("Rate limiter: Redis unavailable, using this server's memory for now")
            return self._fallback.hit(key, limit, window_seconds)

    def reset(self) -> None:
        self._fallback.reset()
        for k in self._redis.scan_iter(match=self.PREFIX + "*", count=500):
            self._redis.delete(k)


class _Limiter:
    """Picks the store from settings on first use (tests and the CLI can import this module freely)."""

    def __init__(self) -> None:
        self._impl: MemoryRateLimiter | RedisRateLimiter | None = None
        self._lock = threading.Lock()

    def _store(self) -> MemoryRateLimiter | RedisRateLimiter:
        if self._impl is None:
            with self._lock:
                if self._impl is None:
                    from app.core.config import get_settings

                    url = get_settings().rate_limit_redis_url
                    self._impl = RedisRateLimiter(url) if url else MemoryRateLimiter()
        return self._impl

    def hit(self, key: str, limit: int, window_seconds: float) -> bool:
        return self._store().hit(key, limit, window_seconds)

    def reset(self) -> None:
        self._store().reset()

    def use(self, impl: MemoryRateLimiter | RedisRateLimiter | None) -> None:
        """For tests: switch the store (None = choose again from settings)."""
        self._impl = impl


RateLimiter = MemoryRateLimiter  # older name
limiter = _Limiter()
