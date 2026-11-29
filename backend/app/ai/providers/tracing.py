"""Optional LangSmith run tracing over its REST API (no SDK dependency).

Enabled only when ``LANGSMITH_API_KEY`` is set and ``LANGSMITH_TRACING`` is truthy.
Traces carry purpose, provider, model, token counts, latency and outcome — never prompt
or completion text, so student answers and identities do not leave the platform
through the tracing channel. Failures are swallowed: tracing must never break a call.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)
DEFAULT_ENDPOINT = "https://api.smith.langchain.com"
_pending: set[asyncio.Task] = set()


def tracing_enabled() -> bool:
    flag = (settings.LANGSMITH_TRACING or "").strip().strip('"').lower()
    return bool(settings.LANGSMITH_API_KEY) and flag in {"1", "true", "yes", "on"}


def _endpoint() -> str:
    value = (settings.LANGSMITH_ENDPOINT or "").strip().strip('"')
    return (value or DEFAULT_ENDPOINT).rstrip("/")


async def _post_run(run: dict[str, Any]) -> None:
    try:
        async with httpx.AsyncClient(timeout=3.0, trust_env=False) as client:
            await client.post(
                f"{_endpoint()}/runs",
                headers={"x-api-key": settings.LANGSMITH_API_KEY or ""},
                json=run,
            )
    except Exception as exc:  # pragma: no cover - network best effort
        logger.debug("LangSmith trace dropped: %s", type(exc).__name__)


def trace_llm_call(
    *,
    purpose: str,
    provider: str,
    model: str,
    started: datetime,
    outcome: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    error: str | None = None,
) -> None:
    if not tracing_enabled():
        return
    run = {
        "id": str(uuid.uuid4()),
        "name": f"exam-arena.{purpose}",
        "run_type": "llm",
        "session_name": settings.LANGSMITH_PROJECT or "exam-arena",
        "start_time": started.isoformat(),
        "end_time": datetime.now(UTC).isoformat(),
        "inputs": {"purpose": purpose},
        "outputs": {"outcome": outcome},
        "error": error,
        "extra": {
            "metadata": {"provider": provider, "model": model},
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
        },
    }
    try:
        task = asyncio.get_running_loop().create_task(_post_run(run))
    except RuntimeError:
        return
    _pending.add(task)
    task.add_done_callback(_pending.discard)
