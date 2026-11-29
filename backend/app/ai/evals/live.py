"""Live-eval safety rails: a hard call cap and pacing under the free-tier per-minute limits."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable

from app.ai.providers.base import LLMRequest, LLMResponse
from app.ai.providers.gateway import LLMGateway, Validator
from app.ai.providers.pricing import CallRecord

KEYS = ("GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "COHERE_API_KEY")


class CallCapReached(RuntimeError):
    """The live run hit ``--max-calls``; the remaining suites are skipped."""


def pace_gateway(gateway: LLMGateway, *, max_calls: int, pace: float,
                 on_wait: Callable[[float], None] | None = None) -> LLMGateway:
    """Space gateway requests ``pace`` seconds apart (outside the provider timeout) and stop
    before the provider-attempt count would exceed ``max_calls``."""
    state = {"used": 0, "last": 0.0}
    lock = asyncio.Lock()
    original = gateway.generate
    previous = gateway.observer

    def observe(record: CallRecord) -> None:
        state["used"] += 1
        if previous is not None:
            previous(record)

    async def generate(request: LLMRequest, *, validator: Validator | None = None) -> LLMResponse:
        async with lock:
            if state["used"] >= max_calls:
                raise CallCapReached(f"live call cap {max_calls} reached")
            wait = state["last"] + pace - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
                if on_wait is not None:
                    on_wait(wait * 1000)
            state["last"] = time.monotonic()
        return await original(request, validator=validator)

    gateway.observer = observe
    gateway.generate = generate  # type: ignore[method-assign]
    return gateway
