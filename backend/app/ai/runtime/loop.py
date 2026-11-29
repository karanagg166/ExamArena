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


def _system_prompt(agent: Agent, registry: ToolRegistry, ctx: AgentContext, hints: list[dict]) -> str:
    catalog = registry.catalog(agent.tools, ctx.role)
    return (
        f"{agent.system_prompt.strip()}\n{BASE_RULES}\n"
        f"Available tools (JSON): {json.dumps(catalog)}\n"
        f"Suggested first steps (JSON, may be empty): {json.dumps(hints)}\n"
        f"Request scope ids (trusted, from the application): {json.dumps(ctx.scope)}"
    )


def _fallback_answer(facts: list[str]) -> str:
    if not facts:
        return "I couldn't complete that request within my limits. Please try a narrower question."
    return "Here is what I found:\n" + "\n".join(f"- {fact}" for fact in facts[:8])


async def run_agent_loop(
    agent: Agent, ctx: AgentContext, message: str, registry: ToolRegistry
) -> LoopOutcome:
    suggestions = agent.suggest_tools(ctx, message)
    hints = [{"name": s.name, "args": s.args} for s in suggestions]
    messages = [
        LLMMessage("system", _system_prompt(agent, registry, ctx, hints)),
        LLMMessage("user", fence("user_message", message, limit=4000)),
    ]
    called: list[str] = []
    seen: set[str] = set()
    facts: list[str] = []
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
        messages.append(LLMMessage("assistant", step.model_dump_json(exclude_none=True)))
        messages.append(LLMMessage("user", f"Tool result for {step.tool}:\n{observation}"))
