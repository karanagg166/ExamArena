"""Student study/tutor agent: explains the caller's OWN released results and weak topics."""

from __future__ import annotations

import re

from app.ai.guardrails.integrity import check_student_integrity
from app.ai.runtime.agent import Agent, Refusal, ToolSuggestion
from app.ai.runtime.context import AgentContext
from app.ai.tools.student_tools import protected_strings_for_student

_P = re.compile


class StudentTutorAgent(Agent):
    name = "tutor"
    title = "Study coach"
    description = "Explains your released results, weak topics and how to improve."
    roles = frozenset({"STUDENT"})
    tools = ("get_my_released_results", "get_my_attempt_review", "get_my_weak_topics")
    intent_patterns = (
        _P(r"\b(?:my|i)\b[\s\S]{0,40}\b(?:results?|scores?|marks?|grades?|performance|percentage)\b", re.I),
        _P(r"\b(?:weak|weakest|improve|struggl\w*|revise|revision|study|practice|focus|prepare)\b", re.I),
        _P(r"\b(?:explain|why\s+did\s+i|where\s+did\s+i|what\s+did\s+i)\b[\s\S]{0,40}\b(?:lose|wrong|mistake|miss\w*)\b", re.I),
        _P(r"\b(?:teach|tutor|understand|help\s+me\s+(?:learn|with))\b", re.I),
    )
    system_prompt = """You are a supportive study coach for a school student.
Explain the student's own RELEASED results, identify weak topics and give a short,
concrete study plan. Teach concepts; do not just hand over answers. Never discuss any
exam that is not in the released results, and never help with an exam in progress."""

    async def preflight(self, ctx: AgentContext, message: str) -> Refusal | None:
        decision = await check_student_integrity(
            ctx.user.id, ctx.session, message=message, exam_id=ctx.scope.get("examId")
        )
        if not decision.allowed:
            return Refusal(decision.reason, decision.message)
        ctx.student_id = decision.student_id
        if ctx.student_id is None:
            return Refusal("NO_STUDENT_PROFILE", "Join a class to see your results with the study coach.")
        ctx.protected.update(await protected_strings_for_student(ctx))
        return None

    def suggest_tools(self, ctx: AgentContext, message: str) -> list[ToolSuggestion]:
        exam_id = ctx.scope.get("examId")
        suggestions = [ToolSuggestion("get_my_released_results")]
        if re.search(r"\b(?:weak|improve|focus|topic|study|revise|practice|struggl)", message, re.I):
            suggestions.append(ToolSuggestion("get_my_weak_topics"))
        if exam_id:
            suggestions.append(ToolSuggestion("get_my_attempt_review", {"exam_id": exam_id}))
        return suggestions
