"""Rate limiter: in memory, and shared through Redis when configured."""
from __future__ import annotations

import os
import shutil
import threading

import pytest

from app.core.rate_limit import MemoryRateLimiter, RedisRateLimiter

REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://localhost:6390/15")


def _redis_or_skip() -> RedisRateLimiter:
    rl = RedisRateLimiter(REDIS_URL)
    try:
        rl._redis.ping()
    except Exception:  # noqa: BLE001
        pytest.skip("no Redis for tests (set TEST_REDIS_URL)" if not shutil.which("redis-server") else "Redis not running")
    rl.reset()
    return rl


@pytest.mark.parametrize("make", [MemoryRateLimiter, _redis_or_skip], ids=["memory", "redis"])
def test_limit_and_window(make, monkeypatch):
    rl = make()
    assert all(rl.hit("k", 3, 60) for _ in range(3))
    assert rl.hit("k", 3, 60) is False
    assert rl.hit("other", 3, 60) is True  # keys are separate
    # A very short window frees up again.
    assert rl.hit("short", 1, 0.2) and not rl.hit("short", 1, 0.2)
    import time

    time.sleep(0.3)
    assert rl.hit("short", 1, 0.2)


def test_redis_is_shared_between_servers_and_atomic():
    a = _redis_or_skip()
    b = RedisRateLimiter(REDIS_URL)  # a second API server
    allowed: list[bool] = []
    gate = threading.Barrier(20)

    def go(rl):
        gate.wait()
        allowed.append(rl.hit("login:id:x", 5, 900))

    threads = [threading.Thread(target=go, args=(a if i % 2 else b,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert allowed.count(True) == 5  # exactly the limit, across both servers, even all at once
    assert a._redis.ttl(RedisRateLimiter.PREFIX + "login:id:x") <= 900  # cleans itself up


def test_redis_down_falls_back_to_memory():
    rl = RedisRateLimiter("redis://localhost:1/0")  # nothing listens here
    assert all(rl.hit("k", 2, 60) for _ in range(2))
    assert rl.hit("k", 2, 60) is False
