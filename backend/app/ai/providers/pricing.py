"""Token, cost and free-tier quota accounting for LLM gateway calls.

ExamArena runs on free tiers, so the real bill is $0 and the binding limit is quota
(requests/minute, tokens/minute, requests/day, tokens/day). ``PRICING`` holds approximate
paid-tier list prices (USD per 1M tokens) so evals can still report a paid-equivalent cost
and so prompt growth shows up as a cost regression. ``FREE_TIER`` holds the per-model
free quotas; verify both against the provider consoles before relying on them.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

# model -> (input USD / 1M tokens, output USD / 1M tokens)
PRICING: dict[str, tuple[float, float]] = {
    "openai/gpt-oss-120b": (0.15, 0.60),
    "openai/gpt-oss-20b": (0.075, 0.30),
    "llama-3.1-8b-instant": (0.05, 0.08),
    "gemini-3.1-flash-lite": (0.10, 0.40),
    "gemini-3.5-flash-lite": (0.10, 0.40),
    "command-r-08-2024": (0.15, 0.60),
    "deterministic-stub-v1": (0.15, 0.60),  # priced like the primary so offline gates track prompt size
}
DEFAULT_PRICE = (0.30, 2.50)

# provider -> (requests/min, requests/day, tokens/min, tokens/day) on the free tier.
FREE_TIER: dict[str, tuple[int, int, int, int]] = {
    "groq": (30, 1000, 8000, 200000),
    "gemini": (15, 1000, 250000, 1000000),
    "cohere": (20, 33, 100000, 1000000),  # trial keys: ~1000 calls/month
    "stub": (30, 1000, 8000, 200000),  # mirrors the primary so offline headroom is meaningful
}


def estimate_tokens(text: str) -> int:
    """~4 characters per token, the same planning estimate ``LLMRequest`` uses."""
    return max(1, math.ceil(len(text) / 4)) if text else 0


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICING.get(model, DEFAULT_PRICE)
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


@dataclass(frozen=True, slots=True)
class CallRecord:
    provider: str
    model: str
    purpose: str
    input_tokens: int
    output_tokens: int
    latency_ms: float = 0.0
    ok: bool = True


def percentiles(values: Iterable[float], points: Mapping[str, float] | None = None) -> dict[str, float]:
    ordered = sorted(values)
    points = points or {"p50": 0.50, "p95": 0.95, "p99": 0.99}
    if not ordered:
        return {name: 0.0 for name in points} | {"n": 0}
    return {name: round(ordered[max(0, math.ceil(len(ordered) * q) - 1)], 2) for name, q in points.items()} | {
        "n": len(ordered)
    }


def summarize_calls(calls: Iterable[CallRecord], *, requests: int) -> dict:
    """Per-request tokens, paid-equivalent cost and free-tier headroom for a batch of calls."""
    rows = list(calls)
    requests = max(1, requests)
    per_provider: dict[str, list[CallRecord]] = defaultdict(list)
    for row in rows:
        per_provider[row.provider].append(row)
    tokens_in = sum(r.input_tokens for r in rows if r.ok)
    tokens_out = sum(r.output_tokens for r in rows if r.ok)
    cost = sum(cost_usd(r.model, r.input_tokens, r.output_tokens) for r in rows if r.ok)
    quota: dict[str, dict[str, float]] = {}
    for provider, items in sorted(per_provider.items()):
        rpm, rpd, tpm, tpd = FREE_TIER.get(provider, FREE_TIER["groq"])
        calls_per_request = len(items) / requests
        tokens_per_request = sum(r.input_tokens + r.output_tokens for r in items) / requests
        quota[provider] = {
            "calls_per_request": round(calls_per_request, 3),
            "tokens_per_request": round(tokens_per_request, 1),
            "requests_per_minute": round(min(rpm / calls_per_request,
                                             tpm / tokens_per_request if tokens_per_request else math.inf), 2),
            "requests_per_day": round(min(rpd / calls_per_request,
                                          tpd / tokens_per_request if tokens_per_request else math.inf), 1),
            "daily_requests_quota_used_pct": round(100 * len(items) / rpd, 2),
            "daily_tokens_quota_used_pct": round(100 * sum(r.input_tokens + r.output_tokens for r in items) / tpd, 2),
        }
    binding = min(quota.items(), key=lambda kv: kv[1]["requests_per_minute"]) if quota else None
    return {
        "calls": len(rows),
        "failed_calls": sum(not r.ok for r in rows),
        "calls_per_request": round(len(rows) / requests, 3),
        "input_tokens_per_request": round(tokens_in / requests, 1),
        "output_tokens_per_request": round(tokens_out / requests, 1),
        "paid_equivalent_cost_per_request_usd": round(cost / requests, 8),
        "paid_equivalent_cost_per_1k_requests_usd": round(1000 * cost / requests, 4),
        "actual_cost_usd": 0.0,
        "quota": quota,
        "binding_quota": {"provider": binding[0], **binding[1]} if binding else None,
    }
