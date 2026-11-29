"""Bounded tool-use loop: model proposes a step, runtime validates and executes it."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.ai.guardrails.injection import fence
from app.ai.providers.base import LLMMessage, LLMRequest
from app.ai.runtime.agent import BASE_RULES, Agent
from app.ai.runtime.context import AgentContext, BudgetExceeded
from app.ai.runtime.tools import ToolRegistry


class AgentStep(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action: Literal["call_tool", "final"]
    tool: str | None = Field(default=None, max_length=80)
    args: dict[str, Any] = Field(default_factory=dict)
    answer: str | None = Field(default=None, max_length=8000)

    @model_validator(mode="after")
    def _complete(self) -> AgentStep:
        if self.action == "call_tool" and not self.tool:
            raise ValueError("call_tool requires tool")
        if self.action == "final" and not (self.answer or "").strip():
            raise ValueError("final requires answer")
        return self


STEP_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["call_tool", "final"]},
        "tool": {"type": "string"},
        "args": {"type": "object"},
        "answer": {"type": "string"},
    },
    "required": ["action"],
}


@dataclass
class LoopOutcome:
    answer: str
    stopped: Literal["final", "step_limit", "budget"]


def _compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), default=str)


def _system_prompt(agent: Agent, registry: ToolRegistry, ctx: AgentContext, hints: list[dict]) -> str:
    catalog = registry.catalog(agent.tools, ctx.role)
    return (
        f"{agent.system_prompt.strip()}\n{BASE_RULES.strip()}\n"
        f"Available tools (JSON): {_compact(catalog)}\n"
        f"Suggested first steps (JSON, may be empty): {_compact(hints)}\n"
        f"Request scope ids (trusted, from the application): {_compact(ctx.scope)}"
    )


def _fallback_answer(facts: list[str]) -> str:
    if not facts:
        return "I couldn't complete that request within my limits. Please try a narrower question."
    return "Here is what I found:\n" + "\n".join(f"- {fact}" for fact in facts[:8])


async def run_agent_loop(
    agent: Agent, ctx: AgentContext, message: str, registry: ToolRegistry
) -> LoopOutcome:
    suggestions = agent.suggest_tools(ctx, message)
    prefetch = [s for s in suggestions if (tool := registry.get(s.name)) is not None
                and tool.kind == "read" and s.name in agent.tools]
    hints = [{"name": s.name, "args": s.args} for s in suggestions if s not in prefetch]
    messages = [
        LLMMessage("system", _system_prompt(agent, registry, ctx, hints)),
        LLMMessage("user", fence("user_message", message, limit=4000)),
    ]
    called: list[str] = []
    seen: set[str] = set()
    facts: list[str] = []
    # Early exit on the deterministic route: run the planner's read-only suggestions before
    # the first model call, so the model answers from their results instead of spending one
    # round trip per tool. Same registry path (allowlist, role check, argument validation);
    # draft tools (themselves model calls) are left for the model to decide.
    for suggestion in prefetch:
        signature = f"{suggestion.name}:{json.dumps(suggestion.args, sort_keys=True, default=str)}"
        seen.add(signature)
        record, observation = await registry.invoke(ctx, suggestion.name, suggestion.args, allowed=agent.tools)
        called.append(record.name)
        if record.status == "ok" and record.summary:
            facts.append(record.summary)
        step = {"action": "call_tool", "tool": suggestion.name, "args": suggestion.args}
        messages.append(LLMMessage("assistant", _compact(step)))
        messages.append(LLMMessage("user", f"Tool result for {suggestion.name}:\n{observation}"))
    while True:
        try:
            ctx.budget.check()
        except BudgetExceeded as exc:
            stopped = "step_limit" if "step" in str(exc) else "budget"
            return LoopOutcome(_fallback_answer(facts), stopped)  # type: ignore[arg-type]
        request = LLMRequest(
            messages=list(messages),
            purpose="agent_step",
            json_schema=STEP_SCHEMA,
            max_output_tokens=1200,
            metadata={"agent": agent.name, "suggested_tools": hints, "called": called, "facts": facts},
        )
        step, response = await ctx.gateway.generate_structured(request, AgentStep)
        ctx.budget.consume(response)
        if step.action == "final":
            return LoopOutcome(step.answer or "", "final")

        signature = f"{step.tool}:{json.dumps(step.args, sort_keys=True, default=str)}"
        tool = registry.get(step.tool or "")
        if signature in seen:
            observation = fence("tool_result", json.dumps({"error": "Duplicate call; answer now."}))
        elif tool is not None and tool.kind == "draft" and tool.name in called:
            # Draft tools are expensive model calls: at most one per run.
            observation = fence("tool_result", json.dumps({"error": "Drafts already produced; answer now."}))
        else:
            seen.add(signature)
            record, observation = await registry.invoke(
                ctx, step.tool or "", step.args, allowed=agent.tools
            )
            called.append(record.name)
            if record.status == "ok" and record.summary:
                facts.append(record.summary)
        messages.append(LLMMessage("assistant", _compact(step.model_dump(exclude_none=True))))
        messages.append(LLMMessage("user", f"Tool result for {step.tool}:\n{observation}"))
