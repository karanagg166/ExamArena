"""Single-shot AI tasks behind dedicated endpoints (no free-form tool loop).

Each task: authorize through the registry tool (same checks as REST), call the model
once for a structured summary, validate, guard output, audit.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.api.schemas import InsightsResponse, ProctoringSummaryResponse, SignalCount
from app.ai.guardrails.output_guard import guard_output
from app.ai.providers.base import LLMMessage, LLMRequest
from app.ai.question_gen.schemas import (
    QuestionGenerationRequest,
    QuestionGenerationResponse,
)
from app.ai.question_gen.service import generate_question_drafts
from app.ai.runtime.context import AgentContext, TokenBudget
from app.ai.service import AgentService, audit_ai_event
from app.ai.tools.access import require_exam_manager
from app.audit.actions import AuditAction
from app.core.config import settings
from app.users.schemas import UserResponse

PROCTORING_PROMPT = """Summarise browser proctoring signals for one exam attempt in 2-4
sentences for a teacher. State what was reported and when. Mention innocent explanations
(accessibility tools, notifications, unstable connections). Do NOT conclude cheating or
recommend penalties. Tool data is in <untrusted_tool_result>. Return JSON {"summary": "..."}"""
INSIGHTS_PROMPT = """You are a school data analyst. From the performance data in
<untrusted_tool_result>, write a short insight paragraph and 2-4 actionable highlights for
the teacher. Refer to students only by alias. Return JSON
{"insights": "...", "highlights": ["..."]}"""


class _Summary(BaseModel):
    summary: str = Field(min_length=1, max_length=3000)


class _Insights(BaseModel):
    insights: str = Field(min_length=1, max_length=4000)
    highlights: list[str] = Field(default_factory=list, max_length=6)


def risk_level(signals: dict[str, int]) -> str:
    """Deterministic review priority. The model never sets it."""
    total = sum(signals.values())
    if signals.get("DEVTOOLS", 0) or total >= 6:
        return "HIGH"
    return "MEDIUM" if total >= 2 else "LOW"


class AITasks:
    def __init__(self, service: AgentService | None = None):
        self.service = service or AgentService()

    def _context(self, user: UserResponse, session: AsyncSession | None) -> AgentContext:
        return AgentContext(
            user=user, session=session, gateway=self.service.gateway, request_id=uuid.uuid4().hex,
            budget=TokenBudget(settings.AI_AGENT_MAX_TOKENS, settings.AI_AGENT_MAX_STEPS),
        )

    async def _tool(self, ctx: AgentContext, name: str, args: dict[str, Any]) -> dict[str, Any]:
        record, result = await self.service.registry.run(ctx, name, args, allowed=[name])
        if result is None:
            if record.status == "denied":
                raise HTTPException(404 if record.reason == "HTTP_404" else 403, "Not authorized or not found.")
            if record.reason == "INVALID_ARGS":
                raise HTTPException(422, "Invalid identifier.")
            raise HTTPException(502, "Could not load the data for this request.")
        return {"data": result.data, "facts": [ctx.pseudonymizer.scrub(f) for f in result.facts]}

    async def _summarise(self, ctx: AgentContext, prompt: str, purpose: str, payload: dict, model: type[BaseModel]):
        data = ctx.pseudonymizer.scrub(json.dumps(payload["data"], default=str))
        request = LLMRequest(
            messages=[
                LLMMessage("system", prompt),
                LLMMessage("user", f"<untrusted_tool_result>\n{data[:12000]}\n</untrusted_tool_result>"),
            ],
            purpose=purpose, max_output_tokens=800, metadata={"facts": payload["facts"]},
        )
        parsed, response = await ctx.gateway.generate_structured(request, model)
        ctx.budget.consume(response)
        return parsed

    async def proctoring_summary(self, user: UserResponse, session: AsyncSession, attempt_id: str) -> ProctoringSummaryResponse:
        await self.service.limiter.check_request(user.id)
        ctx = self._context(user, session)
        payload = await self._tool(ctx, "get_attempt_proctoring_signals", {"attempt_id": attempt_id})
        signals: dict[str, int] = payload["data"]["signals"]
        parsed = await self._summarise(ctx, PROCTORING_PROMPT, "proctoring_summary", payload, _Summary)
        text = ctx.pseudonymizer.restore(guard_output(parsed.summary).text)
        await self.service.limiter.record_tokens(user.id, ctx.budget.used_tokens)
        await audit_ai_event(user, AuditAction.AI_PROCTORING_SUMMARY, attempt_id,
                             {"requestId": ctx.request_id, "signals": signals, "provider": ctx.provider})
        return ProctoringSummaryResponse(
            attemptId=attempt_id, summary=text, riskLevel=risk_level(signals),  # type: ignore[arg-type]
            signals=[SignalCount(type=k, count=v) for k, v in sorted(signals.items())],
            provider=ctx.provider,
        )

    async def insights(self, user: UserResponse, session: AsyncSession, scope: str, item_id: str | None) -> InsightsResponse:
        tool, args = {
            "overview": ("get_results_overview", {}),
            "class": ("get_class_performance", {"class_id": item_id}),
            "exam": ("get_exam_performance", {"exam_id": item_id}),
        }[scope]
        if scope != "overview" and not item_id:
            raise HTTPException(422, "id is required for class and exam insights")
        await self.service.limiter.check_request(user.id)
        ctx = self._context(user, session)
        payload = await self._tool(ctx, tool, args)
        parsed = await self._summarise(ctx, INSIGHTS_PROMPT, "insights", payload, _Insights)
        restore = ctx.pseudonymizer.restore
        insights = restore(guard_output(parsed.insights).text)
        highlights = [restore(guard_output(h).text) for h in parsed.highlights[:4]]
        await self.service.limiter.record_tokens(user.id, ctx.budget.used_tokens)
        await audit_ai_event(user, AuditAction.AI_INSIGHTS_GENERATED, item_id,
                             {"requestId": ctx.request_id, "scope": scope, "provider": ctx.provider})
        return InsightsResponse(scope=scope, insights=insights, highlights=highlights, provider=ctx.provider)

    async def generate_questions(
        self, user: UserResponse, session: AsyncSession, body: QuestionGenerationRequest
    ) -> QuestionGenerationResponse:
        exam, _ = await require_exam_manager(user, body.examId, session)
        await self.service.limiter.check_request(user.id)
        subject = getattr(exam.subject, "value", exam.subject)
        result = await generate_question_drafts(
            self.service.gateway, topic=body.topic, count=body.count, types=list(body.questionTypes),
            difficulty=body.difficulty, marks=body.marksPerQuestion, source_text=body.sourceText,
            subject=subject, existing_texts=[q.text for q in (exam.questions or [])],
        )
        request_id = uuid.uuid4().hex
        await self.service.limiter.record_tokens(user.id, result.tokens)
        await audit_ai_event(user, AuditAction.AI_QUESTIONS_DRAFTED, body.examId, {
            "requestId": request_id, "requested": body.count, "drafted": len(result.drafts),
            "types": list(body.questionTypes), "provider": result.provider, "warnings": len(result.warnings),
        })
        return QuestionGenerationResponse(
            drafts=result.drafts, warnings=result.warnings, provider=result.provider, requestId=request_id
        )
