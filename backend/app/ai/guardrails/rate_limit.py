"""Per-user request rate limit and daily token budget backed by the shared Redis client.

Works with real Redis (atomic INCR + EXPIRE), the Upstash REST client and the in-memory
fallback (GET/SET). If Redis is unreachable the limiter fails *closed* for budget writes
only when it cannot read at all — a cache outage must not turn into unlimited LLM spend.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

from app.core import redis as app_redis

logger = logging.getLogger(__name__)


class AIRateLimitExceeded(Exception):
    def __init__(self, message: str, retry_after: int):
        super().__init__(message)
        self.retry_after = retry_after


@dataclass
class AIUsageLimiter:
    requests_per_minute: int
    daily_token_budget: int
    prefix: str = "ai:limit"

    def _client(self) -> Any | None:
        try:
            return app_redis.get_redis()
        except RuntimeError:
            return None

    async def _increment(self, client: Any, key: str, amount: int, ttl: int) -> int:
        if hasattr(client, "incrby") and hasattr(client, "expire"):
            value = int(await client.incrby(key, amount))
            if value == amount:
                await client.expire(key, ttl)
            return value
        current = int(await client.get(key) or 0) + amount
        await client.set(key, str(current), ex=ttl)
        return current

    async def check_request(self, user_id: str) -> None:
        client = self._client()
        if client is None:
            logger.warning("AI limiter has no Redis client; rejecting AI request")
            raise AIRateLimitExceeded("The AI assistant is temporarily unavailable.", 30)
        now = int(time.time())
        window = now // 60
        minute_key = f"{self.prefix}:rpm:{user_id}:{window}"
        day_key = f"{self.prefix}:tokens:{user_id}:{now // 86400}"
        try:
            used_tokens = int(await client.get(day_key) or 0)
            if used_tokens >= self.daily_token_budget:
                raise AIRateLimitExceeded(
                    "Daily AI usage limit reached. Please try again tomorrow.",
                    86400 - now % 86400,
                )
            count = await self._increment(client, minute_key, 1, 120)
        except AIRateLimitExceeded:
            raise
        except Exception as exc:
            logger.warning("AI limiter Redis error: %s", type(exc).__name__)
            raise AIRateLimitExceeded("The AI assistant is temporarily unavailable.", 30) from exc
        if count > self.requests_per_minute:
            raise AIRateLimitExceeded(
                "Too many AI requests. Please wait a minute and try again.", 60 - now % 60
            )

    async def record_tokens(self, user_id: str, tokens: int) -> None:
        client = self._client()
        if client is None or tokens <= 0:
            return
        now = int(time.time())
        try:
            await self._increment(client, f"{self.prefix}:tokens:{user_id}:{now // 86400}", tokens, 90000)
        except Exception as exc:  # accounting must not fail a completed answer
            logger.warning("AI token accounting failed: %s", type(exc).__name__)
