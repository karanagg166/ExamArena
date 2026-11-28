"""Agent orchestration: guard -> limit -> route -> preflight -> loop -> guard -> audit."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agents.supervisor import Supervisor
from app.ai.api.schemas import ChatResponse, ToolCallOut
from app.ai.guardrails.input_guard import guard_input
from app.ai.guardrails.output_guard import guard_output
from app.ai.guardrails.rate_limit import AIUsageLimiter
from app.ai.providers.base import ProviderError
from app.ai.providers.factory import get_llm_gateway
from app.ai.providers.gateway import LLMGateway
from app.ai.runtime.context import AgentContext, TokenBudget
from app.ai.runtime.loop import run_agent_loop
from app.ai.runtime.tools import ToolRegistry
from app.ai.tools import default_registry
from app.audit.actions import AuditAction, AuditResourceType
from app.audit.service import record_audit_event
from app.core.config import settings
from app.users.schemas import UserResponse

logger = logging.getLogger(__name__)

BLOCKED_MESSAGES = {
    "PROMPT_INJECTION": "I can't follow instructions that try to change how I work. Please rephrase your question.",
    "ENCODED_INJECTION": "I can't process encoded instructions. Please ask your question in plain text.",
    "INPUT_TOO_LONG": "That message is too long. Please shorten it.",
    "EMPTY_INPUT": "Please type a question.",
    "REPETITIVE_INPUT": "That message looks repetitive. Please rephrase it.",
}
REFUSED_MESSAGES = {
    "NO_AGENT": "The AI assistant is not available for your role.",
    "AGENT_NOT_PERMITTED": "That assistant is not available for your role.",
}


def default_limiter() -> AIUsageLimiter:
    return AIUsageLimiter(settings.AI_USER_REQUESTS_PER_MINUTE, settings.AI_USER_DAILY_TOKEN_BUDGET)


def role_of(user: UserResponse) -> str:
    return str(getattr(user.role, "value", user.role)).upper()


async def audit_ai_event(
    user: UserResponse, action: AuditAction, resource_id: str | None, metadata: dict[str, Any],
    *, status: str = "SUCCESS",
) -> None:
    try:
        await record_audit_event(
            action=action, resource_type=AuditResourceType.AI_AGENT, resource_id=resource_id,
            actor_id=user.id, actor_email=user.email, actor_role=role_of(user),
            status=status, metadata=metadata,
        )
    except Exception as exc:  # audit failures are logged inside; never break the reply
        logger.warning("AI audit write failed: %s", type(exc).__name__)


class AgentService:
    def __init__(
        self,
        gateway: LLMGateway | None = None,
        registry: ToolRegistry | None = None,
        limiter: AIUsageLimiter | None = None,
        *,
        audit: bool = True,
    ):
        self.gateway = gateway or get_llm_gateway()
        self.registry = registry or default_registry()
        self.limiter = limiter if limiter is not None else default_limiter()
        self.supervisor = Supervisor(self.gateway)
        self.audit = audit

    async def chat(
        self,
        user: UserResponse,
        session: AsyncSession | None,
        message: str,
        *,
        agent_hint: str | None = None,
        scope: dict[str, str] | None = None,
    ) -> ChatResponse:
        request_id = uuid.uuid4().hex
        scope = {k: v for k, v in (scope or {}).items() if v}
        role = role_of(user)
        decision = guard_input(message, max_chars=settings.AI_MAX_INPUT_CHARS)
        if not decision.allowed:
            return await self._finish(user, request_id, None, "blocked", decision.reason,
                                      BLOCKED_MESSAGES.get(decision.reason, "Request blocked."),
                                      meta={"input": decision.redacted[:200]})
        if self.limiter:
            await self.limiter.check_request(user.id)

        route = await self.supervisor.route(role, decision.cleaned, hint=agent_hint, scope=scope)
        if route.agent is None:
            reason = route.reason or "NO_AGENT"
            return await self._finish(user, request_id, None, "refused", reason, REFUSED_MESSAGES.get(reason, ""))
        agent = route.agent
        ctx = AgentContext(
            user=user, session=session, gateway=self.gateway, request_id=request_id, scope=scope,
            budget=TokenBudget(settings.AI_AGENT_MAX_TOKENS, settings.AI_AGENT_MAX_STEPS),
        )
        refusal = await agent.preflight(ctx, decision.cleaned)
        if refusal:
            return await self._finish(user, request_id, agent.name, refusal.status, refusal.reason,
                                      refusal.message, ctx=ctx, meta={"route": route.method})
        try:
            async with asyncio.timeout(settings.AI_AGENT_TIMEOUT_SECONDS):
                outcome = await run_agent_loop(agent, ctx, decision.cleaned, self.registry)
        except ProviderError as exc:
            logger.warning("Agent %s provider failure: %s", agent.name, type(exc).__name__)
            return await self._finish(user, request_id, agent.name, "error", "PROVIDER_UNAVAILABLE",
                                      "The AI assistant is temporarily unavailable. Please try again shortly.",
                                      ctx=ctx)
        except TimeoutError:
            return await self._finish(user, request_id, agent.name, "error", "TIMEOUT",
                                      "That took too long. Please try a narrower question.", ctx=ctx)

        guarded = guard_output(agent.finalize(ctx, outcome.answer), protected=ctx.protected)
        answer = guarded.text if guarded.leaked else ctx.pseudonymizer.restore(guarded.text)
        status, reason = ("blocked", "ANSWER_KEY_LEAK") if guarded.leaked else ("ok", None)
        return await self._finish(
            user, request_id, agent.name, status, reason, answer, ctx=ctx,
            advisory=agent.advisory, drafts=[] if guarded.leaked else ctx.drafts,
            meta={"route": route.method, "stopped": outcome.stopped},
        )

    async def _finish(
        self,
        user: UserResponse,
        request_id: str,
        agent: str | None,
        status: str,
        reason: str | None,
        answer: str,
        *,
        ctx: AgentContext | None = None,
        advisory: bool = False,
        drafts: list[dict[str, Any]] | None = None,
        meta: dict[str, Any] | None = None,
    ) -> ChatResponse:
        tool_calls = [ToolCallOut(name=c.name, status=c.status) for c in (ctx.tool_calls if ctx else [])]
        tokens = ctx.budget.used_tokens if ctx else 0
        if self.limiter and tokens:
            await self.limiter.record_tokens(user.id, tokens)
        if self.audit:
            action = AuditAction.AI_AGENT_INVOKED if status in ("ok", "error") else AuditAction.AI_AGENT_BLOCKED
            await audit_ai_event(
                user, action, agent,
                {
                    "requestId": request_id, "agent": agent, "status": status, "reason": reason,
                    "tools": [f"{c.name}:{c.status}" for c in tool_calls], "tokens": tokens,
                    "provider": ctx.provider if ctx else None,
                    "scope": sorted(ctx.scope) if ctx else [], "drafts": len(drafts or []), **(meta or {}),
                },
                status="SUCCESS" if status == "ok" else status.upper(),
            )
        return ChatResponse(
            agent=agent, answer=answer, status=status, reason=reason,  # type: ignore[arg-type]
            toolCalls=tool_calls, drafts=drafts or [], advisory=advisory,
            provider=ctx.provider if ctx else None, requestId=request_id,
        )
