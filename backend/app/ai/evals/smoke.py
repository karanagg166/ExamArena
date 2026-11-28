"""Live provider smoke test: one tiny text call and one JSON call per configured provider.

Usage (from backend/): ``uv run python -m app.ai.evals.smoke``
Makes at most 2 calls per provider. Prints provider/model/outcome/latency only — never
keys, prompts or completions beyond a short sanity value.
"""

from __future__ import annotations

import asyncio
import json
import sys

from app.ai.providers.base import LLMMessage, LLMRequest, ProviderError
from app.ai.providers.factory import build_live_providers
from app.core.config import settings

SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "integer"}},
    "required": ["answer"],
}


async def smoke() -> int:
    results = []
    for provider in build_live_providers(settings):
        row = {"provider": provider.name, "model": provider.model}
        if not provider.is_configured():
            row["status"] = "not_configured"
            results.append(row)
            continue
        try:
            text = await provider.generate(
                LLMRequest(
                    messages=[LLMMessage("user", "Reply with exactly the word: pong")],
                    purpose="smoke", max_output_tokens=256,
                ),
                timeout=20,
            )
            structured = await provider.generate(
                LLMRequest(
                    messages=[
                        LLMMessage("system", "You are a calculator."),
                        LLMMessage("user", "What is 2 + 3? Return JSON."),
                    ],
                    purpose="smoke", json_schema=SCHEMA, max_output_tokens=256,
                ),
                timeout=20,
            )
            answer = json.loads(structured.text).get("answer")
            row.update(
                status="ok",
                text_ok="pong" in text.text.lower(),
                json_ok=answer == 5,
                latency_ms=[text.latency_ms, structured.latency_ms],
                tokens=text.total_tokens + structured.total_tokens,
            )
        except (ProviderError, ValueError) as exc:
            row.update(status="error", error=f"{type(exc).__name__}: {exc}")
        results.append(row)
    for row in results:
        print(json.dumps(row))
    return 0 if any(r.get("status") == "ok" for r in results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(smoke()))
