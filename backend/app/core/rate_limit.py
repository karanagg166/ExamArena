"""Small in-process sliding-window limiter for credential endpoints.

This is defense in depth against password guessing and signup floods. It is
per-process (each worker keeps its own windows), so limits are approximate in
multi-worker deployments, but it never depends on Redis being reachable.
"""

from __future__ import annotations

import math
import os
import time
from collections import deque
from dataclasses import dataclass, field

from fastapi import HTTPException, status


@dataclass
class SlidingWindowLimiter:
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


def _env_int(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, default)))
    except ValueError:
        return default


# Failed logins for one account from one client, and for one account overall.
login_failures_per_client = SlidingWindowLimiter(
    _env_int("LOGIN_MAX_FAILURES_PER_CLIENT", 10), 15 * 60
)
login_failures_per_account = SlidingWindowLimiter(
    _env_int("LOGIN_MAX_FAILURES_PER_ACCOUNT", 25), 15 * 60
)
signups_per_client = SlidingWindowLimiter(_env_int("SIGNUP_MAX_PER_CLIENT", 20), 60 * 60)

ALL_LIMITERS = (login_failures_per_client, login_failures_per_account, signups_per_client)


def reset_all_limiters() -> None:
    for limiter in ALL_LIMITERS:
        limiter.reset()


def raise_if_limited(limiter: SlidingWindowLimiter, key: str, detail: str) -> None:
    wait = limiter.retry_after(key)
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            headers={"Retry-After": str(wait)},
        )
