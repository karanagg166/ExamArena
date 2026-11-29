"""Sliding-window limiters for credential and access-code endpoints.

Windows live in Redis (a sorted set per key, updated by one Lua script), so
every API worker and instance shares the same counts. If Redis is not
configured (in-memory fallback client) or a Redis call fails, the limiter
falls back to a per-process window: limits become approximate per process but
never fail open entirely and never turn a Redis outage into a login outage.
"""

from __future__ import annotations

import logging
import math
import time
import uuid
from collections import deque
from dataclasses import dataclass, field

from fastapi import HTTPException, status

logger = logging.getLogger("exam_arena.rate_limit")


@dataclass
class SlidingWindowLimiter:
    """Per-process sliding window; also the fallback for the Redis limiter."""

    limit: int
    window_seconds: float
    _hits: dict[str, deque[float]] = field(default_factory=dict)

    def _recent(self, key: str, now: float) -> deque[float]:
        hits = self._hits.get(key)
        if not hits:
            return deque()
        while hits and now - hits[0] >= self.window_seconds:
            hits.popleft()
        if not hits:
            # Keep memory bounded to keys with recent activity.
            del self._hits[key]
        return hits

    def retry_after(self, key: str, now: float | None = None) -> int:
        """Seconds until another hit is allowed (0 when under the limit)."""
        now = time.monotonic() if now is None else now
        hits = self._recent(key, now)
        if len(hits) < self.limit:
            return 0
        return max(1, math.ceil(self.window_seconds - (now - hits[0])))

    def hit(self, key: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        self._recent(key, now)
        self._hits.setdefault(key, deque()).append(now)

    def reset(self, key: str | None = None) -> None:
        if key is None:
            self._hits.clear()
        else:
            self._hits.pop(key, None)


# KEYS[1]=window key; ARGV: now_ms, window_ms, limit, member ("" = check only).
# Returns seconds until the next hit is allowed (0 = allowed).
_WINDOW_SCRIPT = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
if ARGV[4] ~= '' then
  redis.call('ZADD', key, now, ARGV[4])
  redis.call('PEXPIRE', key, window)
end
local count = redis.call('ZCARD', key)
if count < limit then return 0 end
local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
local wait = math.ceil(((tonumber(oldest[2]) + window) - now) / 1000)
if wait < 1 then wait = 1 end
return wait
"""


def _shared_redis():
    """Return a client that can run Lua, or None to use the local window."""
    import app.core.redis as app_redis

    client = app_redis.redis_client
    if client is None or isinstance(client, app_redis.InMemoryRedisFallback):
        return None
    return client


async def _eval(client, keys: list[str], args: list[str]) -> int:
    import app.core.redis as app_redis

    if isinstance(client, app_redis.UpstashRedisRESTClient):
        result = await client._execute(
            ["EVAL", _WINDOW_SCRIPT, len(keys), *keys, *args]
        )
    else:
        result = await client.eval(_WINDOW_SCRIPT, len(keys), *keys, *args)
    return int(result or 0)


@dataclass
class RateLimiter:
    """Distributed sliding window keyed by ``name:key`` with local fallback."""

    name: str
    limit: int
    window_seconds: float
    local: SlidingWindowLimiter = field(init=False)

    def __post_init__(self) -> None:
        self.local = SlidingWindowLimiter(self.limit, self.window_seconds)

    def _key(self, key: str) -> str:
        return f"ratelimit:{self.name}:{key}"

    async def _run(self, key: str, member: str) -> int | None:
        client = _shared_redis()
        if client is None:
            return None
        try:
            return await _eval(
                client,
                [self._key(key)],
                [
                    str(int(time.time() * 1000)),
                    str(int(self.window_seconds * 1000)),
                    str(self.limit),
                    member,
                ],
            )
        except Exception as exc:  # Redis down: degrade to per-process limits.
            logger.warning("rate limiter %s using local fallback: %s", self.name, exc)
            return None

    async def retry_after(self, key: str) -> int:
        shared = await self._run(key, "")
        return self.local.retry_after(key) if shared is None else shared

    async def hit(self, key: str) -> None:
        # Always record locally too, so a Redis outage starts from real counts.
        self.local.hit(key)
        await self._run(key, f"{time.time_ns()}-{uuid.uuid4().hex[:8]}")

    async def reset(self, key: str | None = None) -> None:
        self.local.reset(key)
        client = _shared_redis()
        if client is None or key is None:
            return
        try:
            await client.delete(self._key(key))
        except Exception as exc:
            logger.warning("rate limiter %s reset failed: %s", self.name, exc)


def _settings():
    from app.core.config import settings

    return settings


# Failed logins for one account from one client, and for one account overall.
login_failures_per_client = RateLimiter(
    "login-client", max(1, _settings().LOGIN_MAX_FAILURES_PER_CLIENT), 15 * 60
)
login_failures_per_account = RateLimiter(
    "login-account", max(1, _settings().LOGIN_MAX_FAILURES_PER_ACCOUNT), 15 * 60
)
signups_per_client = RateLimiter(
    "signup-client", max(1, _settings().SIGNUP_MAX_PER_CLIENT), 60 * 60
)
# Wrong access passwords for one (student, exam) pair.
exam_access_failures = RateLimiter(
    "exam-access",
    max(1, _settings().EXAM_ACCESS_MAX_FAILURES),
    max(60, _settings().EXAM_ACCESS_WINDOW_SECONDS),
)

ALL_LIMITERS = (
    login_failures_per_client,
    login_failures_per_account,
    signups_per_client,
    exam_access_failures,
)


def reset_all_limiters() -> None:
    """Reset per-process windows (tests; Redis keys expire on their own)."""
    for limiter in ALL_LIMITERS:
        limiter.local.reset()


async def raise_if_limited(limiter: RateLimiter, key: str, detail: str) -> None:
    wait = await limiter.retry_after(key)
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            headers={"Retry-After": str(wait)},
        )
