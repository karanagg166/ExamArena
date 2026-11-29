"""Jittered retries only for idempotent calls; bulkhead caps concurrency."""

import asyncio
import random

import httpx
import pytest

from app.core.errors import DependencyUnavailable
from app.core.resilience import Bulkhead, ResilientClient, RetryPolicy

_orig = httpx.AsyncClient


def _patch(monkeypatch, handler):
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _orig(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", factory)


async def _no_sleep(_):
    return None


def test_full_jitter_is_bounded_and_spread():
    policy = RetryPolicy(base_delay=0.2, max_delay=2.0)
    rng = random.Random(7)
    delays = [policy.delay(5, rng) for _ in range(200)]
    assert all(0 <= d <= 2.0 for d in delays)
    assert max(delays) - min(delays) > 1.0  # not synchronized
    assert all(policy.delay(0, rng) <= 0.2 for _ in range(50))


@pytest.mark.asyncio
async def test_idempotent_get_retries_transient_failures(monkeypatch):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("refused", request=request)
        if calls["n"] == 2:
            return httpx.Response(503)
        return httpx.Response(200, json={"ok": True})

    _patch(monkeypatch, handler)
    async with ResilientClient(
        timeout=1, bulkhead=Bulkhead("t", 2), sleep=_no_sleep
    ) as c:
        response = await c.get("http://upstream/x")
    assert response.status_code == 200 and calls["n"] == 3


@pytest.mark.asyncio
async def test_non_idempotent_post_is_never_retried(monkeypatch):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(503)

    _patch(monkeypatch, handler)
    async with ResilientClient(
        timeout=1, bulkhead=Bulkhead("t", 2), sleep=_no_sleep
    ) as c:
        assert (await c.post("http://upstream/create")).status_code == 503
        assert calls["n"] == 1
        assert (
            await c.post("http://upstream/search", idempotent=True)
        ).status_code == 503
        assert calls["n"] == 4  # 1 + 3 attempts


@pytest.mark.asyncio
async def test_bulkhead_rejects_when_saturated():
    bulkhead = Bulkhead("slow", limit=2, acquire_timeout=0.05)
    release = asyncio.Event()

    async def hold():
        async with bulkhead:
            await release.wait()

    holders = [asyncio.create_task(hold()) for _ in range(2)]
    try:
        # Let both holders take their slot; how many loop turns that needs
        # differs between Python versions, so wait for the state itself.
        for _ in range(100):
            if bulkhead.in_use == 2:
                break
            await asyncio.sleep(0)
        assert bulkhead.in_use == 2
        with pytest.raises(DependencyUnavailable):
            async with bulkhead:
                pass
        assert bulkhead.rejected == 1
    finally:
        # Always release, or a failed assertion leaves the holders blocked
        # forever and the event loop teardown hangs the whole run.
        release.set()
        await asyncio.wait_for(asyncio.gather(*holders), 5)
    async with bulkhead:
        assert bulkhead.in_use == 1
