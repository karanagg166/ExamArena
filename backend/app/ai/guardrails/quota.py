"""Per-user AI quota for endpoints outside the AI router.

Grounded answers over course materials call an LLM too, so they spend from
the same per-minute allowance as the AI assistant.
"""

from fastapi import HTTPException, status

from app.ai.guardrails.rate_limit import AIRateLimitExceeded, AIUsageLimiter
from app.core.config import settings


async def enforce_ai_request_quota(user_id: str) -> None:
    """Raise 429 (with Retry-After) when ``user_id`` is over its AI allowance."""
    limiter = AIUsageLimiter(
        settings.AI_USER_REQUESTS_PER_MINUTE, settings.AI_USER_DAILY_TOKEN_BUDGET
    )
    try:
        await limiter.check_request(user_id)
    except AIRateLimitExceeded as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
            headers={"Retry-After": str(max(1, exc.retry_after))},
        ) from exc
