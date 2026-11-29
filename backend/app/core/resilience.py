"""Outbound-call resilience: bounded timeouts, jittered retries, bulkheads.

* ``Bulkhead``: caps concurrent calls to one dependency so a slow upstream
  cannot absorb every worker coroutine/connection; waiting longer than
  ``acquire_timeout`` fails fast with ``DependencyUnavailable`` (503).
* ``RetryPolicy``: retries only *idempotent* requests, only on failures that
  are safe to repeat (connection never established / 502-503-504), with
  capped exponential backoff and full jitter (AWS architecture blog), so
  synchronized clients do not stampede a recovering service.
* ``ResilientClient``: an ``httpx.AsyncClient`` drop-in for get/post/delete
  that applies both. Non-idempotent POSTs are never retried unless the caller
  marks them ``idempotent=True`` (e.g. read-only search).
"""

from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass

import httpx

from app.core.errors import DependencyUnavailable

logger = logging.getLogger("exam_arena.resilience")

RETRYABLE_STATUS = frozenset({502, 503, 504})
RETRYABLE_ERRORS = (httpx.ConnectError, httpx.ConnectTimeout, httpx.RemoteProtocolError)


class Bulkhead:
    def __init__(self, name: str, limit: int, acquire_timeout: float = 5.0) -> None:
        self.name = name
        self.limit = limit
        self.acquire_timeout = acquire_timeout
        self._sem = asyncio.Semaphore(limit)
        self.rejected = 0

    async def __aenter__(self) -> Bulkhead:
        if not self._sem.locked():
            # A slot is free: take it now. Going through wait_for would wrap
            # the acquire in an extra task (Python 3.11) for no benefit.
            await self._sem.acquire()
            return self
        try:
            await asyncio.wait_for(self._sem.acquire(), self.acquire_timeout)
        except TimeoutError as exc:
            self.rejected += 1
            raise DependencyUnavailable(
                f"{self.name} is saturated; please retry shortly."
            ) from exc
        return self

    async def __aexit__(self, *exc) -> None:
        self._sem.release()

    @property
    def in_use(self) -> int:
        return self.limit - self._sem._value


@dataclass(frozen=True)
class RetryPolicy:
    attempts: int = 3
    base_delay: float = 0.2
    max_delay: float = 2.0

    def delay(self, attempt: int, rng: random.Random | None = None) -> float:
        """Full jitter: uniform(0, min(cap, base * 2**attempt))."""
        ceiling = min(self.max_delay, self.base_delay * (2**attempt))
        return (rng or random).uniform(0, ceiling)


class ResilientClient:
    def __init__(
        self,
        *,
        timeout: httpx.Timeout | float,
        bulkhead: Bulkhead,
        retry: RetryPolicy = RetryPolicy(),
        sleep=asyncio.sleep,
    ) -> None:
        self._timeout = timeout
        self._bulkhead = bulkhead
        self._retry = retry
        self._sleep = sleep
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> ResilientClient:
        await self._bulkhead.__aenter__()
        self._client = httpx.AsyncClient(timeout=self._timeout)
        return self

    async def __aexit__(self, *exc) -> None:
        try:
            if self._client is not None:
                await self._client.aclose()
        finally:
            await self._bulkhead.__aexit__(*exc)

    async def _send(self, method: str, url: str, *, idempotent: bool, **kwargs):
        attempts = self._retry.attempts if idempotent else 1
        for attempt in range(attempts):
            last = attempt == attempts - 1
            try:
                response = await self._client.request(method, url, **kwargs)
            except RETRYABLE_ERRORS as exc:
                if last:
                    raise
                logger.warning(
                    "retrying %s %s after %s", method, url, type(exc).__name__
                )
            else:
                if response.status_code not in RETRYABLE_STATUS or last:
                    return response
                logger.warning(
                    "retrying %s %s after HTTP %s", method, url, response.status_code
                )
            await self._sleep(self._retry.delay(attempt))
        raise AssertionError("unreachable")

    async def get(self, url: str, **kwargs):
        return await self._send("GET", url, idempotent=True, **kwargs)

    async def delete(self, url: str, **kwargs):
        return await self._send("DELETE", url, idempotent=True, **kwargs)

    async def post(self, url: str, *, idempotent: bool = False, **kwargs):
        return await self._send("POST", url, idempotent=idempotent, **kwargs)
