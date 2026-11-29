"""Runtime (registry, loop, budget), supervisor routing and agent planners."""

import json

import pytest
from fastapi import HTTPException

from app.ai.agents.staff_agents import parse_generation_request
from app.ai.agents.supervisor import AGENTS, Supervisor, agents_for_role
from app.ai.evals.suites import CANNED, _context, load
from app.ai.providers.base import AllProvidersFailed, LLMMessage, LLMResponse
from app.ai.providers.gateway import LLMGateway
from app.ai.providers.stub import StubProvider
from app.ai.runtime.agent import Agent, ToolSuggestion
from app.ai.runtime.loop import run_agent_loop
from app.ai.runtime.tools import NoArgs, Tool, ToolArgs, ToolRegistry, ToolResult
from app.ai.tasks import risk_level
from app.ai.tools import default_registry


def stub_gateway(**kw):
    return LLMGateway([StubProvider(**kw)], mode="stub")


class IdArgs(ToolArgs):
    item_id: str


async def ok_handler(ctx, args):
    return ToolResult({"secret": "x", "name": "Asha Verma"}, ["found Asha Verma"], protected=["hidden answer text"])


def registry_with(handler=ok_handler, roles=frozenset({"TEACHER"}), kind="read", timeout=1.0):
    return ToolRegistry([Tool("probe", "probe", IdArgs, handler, roles, kind=kind, timeout=timeout)])


@pytest.mark.asyncio
async def test_registry_enforces_allowlist_role_and_schema():
    ctx = _context("STUDENT", stub_gateway(), {})
    registry = registry_with()
    record, obs = await registry.invoke(ctx, "probe", {"item_id": "1"}, allowed=[])
    assert record.status == "denied" and record.reason == "TOOL_NOT_ALLOWED"
    record, _ = await registry.invoke(ctx, "probe", {"item_id": "1"}, allowed=["probe"])
    assert record.reason == "ROLE_FORBIDDEN"
    teacher = _context("TEACHER", stub_gateway(), {})
    record, _ = await registry.invoke(teacher, "probe", {"item_id": "1", "extra": 1}, allowed=["probe"])
    assert record.status == "error" and record.reason == "INVALID_ARGS"
    assert "Not authorized" in obs


@pytest.mark.asyncio
async def test_registry_success_scrubs_pseudonyms_and_collects_protected():
    ctx = _context("TEACHER", stub_gateway(), {})
    ctx.pseudonymizer.alias("Asha Verma")
    record, observation = await registry_with().invoke(ctx, "probe", {"item_id": "1"}, allowed=["probe"])
    assert record.status == "ok" and "Student-1" in record.summary
    assert "Asha" not in observation and observation.startswith("<untrusted_tool_result>")
    assert "hidden answer text" in ctx.protected


@pytest.mark.asyncio
@pytest.mark.parametrize("exc,status,reason", [
    (HTTPException(403, "no"), "denied", "HTTP_403"),
    (HTTPException(404, "no"), "denied", "HTTP_404"),
    (HTTPException(409, "no"), "error", "HTTP_409"),
    (RuntimeError("boom"), "error", "TOOL_ERROR"),
])
async def test_registry_maps_handler_failures(exc, status, reason):
    async def failing(ctx, args):
        raise exc

    ctx = _context("TEACHER", stub_gateway(), {})
    record, observation = await registry_with(failing).invoke(ctx, "probe", {"item_id": "1"}, allowed=["probe"])
    assert (record.status, record.reason) == (status, reason)
    assert "boom" not in observation


@pytest.mark.asyncio
async def test_registry_timeout():
    import asyncio

    async def slow(ctx, args):
        await asyncio.sleep(1)

    ctx = _context("TEACHER", stub_gateway(), {})
    record, _ = await registry_with(slow, timeout=0.01).invoke(ctx, "probe", {"item_id": "1"}, allowed=["probe"])
    assert record.reason == "TIMEOUT"


def test_registry_rejects_write_tools_and_duplicates():
    with pytest.raises(ValueError):
        registry_with(kind="write")
    registry = default_registry()
    with pytest.raises(ValueError):
        registry.register(registry.get("propose_grade"))
    assert all(registry.get(n).kind in ("read", "draft") for n in registry.names)


def test_every_agent_tool_exists_and_permits_agent_roles():
    registry = default_registry()
    for agent in AGENTS.values():
        for name in agent.tools:
            tool = registry.get(name)
            assert tool is not None, name
            assert agent.roles <= tool.roles, (agent.name, name)
    student_tools = {n for n in registry.names if "STUDENT" in registry.get(n).roles}
    assert student_tools == set(AGENTS["tutor"].tools)


class LoopAgent(Agent):
    name = "loop"
    roles = frozenset({"TEACHER"})
    tools = ("probe",)

    def suggest_tools(self, ctx, message):
        return [ToolSuggestion("probe", {"item_id": "1"})]


@pytest.mark.asyncio
async def test_loop_runs_suggested_tool_then_answers_with_facts():
    ctx = _context("TEACHER", stub_gateway(), {})
    outcome = await run_agent_loop(LoopAgent(), ctx, "go", registry_with())
    assert outcome.stopped == "final" and "found Asha Verma" in outcome.answer
    # The read-only suggestion is prefetched, so the model answers in a single step.
    assert [c.name for c in ctx.tool_calls] == ["probe"] and ctx.budget.steps == 1


class Repeater:
    name, model = "rep", "rep"

    def is_configured(self):
        return True

    async def generate(self, request, *, timeout):
        text = json.dumps({"action": "call_tool", "tool": "probe", "args": {"item_id": "1"}})
        return LLMResponse(text=text, provider="rep", model="rep", input_tokens=10, output_tokens=10)


@pytest.mark.asyncio
async def test_loop_blocks_duplicate_calls_and_stops_at_step_limit():
    ctx = _context("TEACHER", LLMGateway([Repeater()]), {})
    ctx.budget.max_steps = 3
    outcome = await run_agent_loop(LoopAgent(), ctx, "go", registry_with())
    assert outcome.stopped == "step_limit"
    assert len(ctx.tool_calls) == 1  # duplicate calls are not executed again


@pytest.mark.asyncio
async def test_loop_stops_on_token_budget():
    ctx = _context("TEACHER", LLMGateway([Repeater()]), {})
    ctx.budget.max_tokens = 15
    outcome = await run_agent_loop(LoopAgent(), ctx, "go", registry_with())
    assert outcome.stopped == "budget"


@pytest.mark.asyncio
async def test_loop_propagates_total_provider_failure():
    from app.ai.providers.base import ProviderUnavailable

    gateway = LLMGateway([StubProvider(fail_with=ProviderUnavailable("down", provider="stub"))], max_retries=0)
    with pytest.raises(AllProvidersFailed):
        await run_agent_loop(LoopAgent(), _context("TEACHER", gateway, {}), "go", registry_with())


@pytest.mark.asyncio
async def test_model_cannot_call_tools_outside_agent_allowlist():
    class Rogue(Repeater):
        async def generate(self, request, *, timeout):
            if any(m.role == "assistant" and "get_my_released_results" in m.content for m in request.messages):
                return LLMResponse(text='{"action":"final","answer":"done"}', provider="r", model="r")
            text = json.dumps({"action": "call_tool", "tool": "get_my_released_results", "args": {}})
            return LLMResponse(text=text, provider="r", model="r")

    ctx = _context("TEACHER", LLMGateway([Rogue()]), {"classId": "c1"})
    registry = default_registry().with_overrides({"get_my_released_results": lambda c, a: CANNED["get_results_overview"]})
    await run_agent_loop(AGENTS["analytics"], ctx, "x", registry)
    rogue = [c for c in ctx.tool_calls if c.name == "get_my_released_results"]
    assert rogue and rogue[0].status == "denied" and rogue[0].reason == "TOOL_NOT_ALLOWED"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", load("routing"), ids=lambda c: c["id"])
async def test_supervisor_routing_dataset(case):
    decision = await Supervisor(stub_gateway()).route(case["role"], case["message"], scope=case["scope"])
    assert decision.agent.name == case["expected"]


@pytest.mark.asyncio
async def test_supervisor_hints_and_roles():
    supervisor = Supervisor(stub_gateway())
    assert (await supervisor.route("STUDENT", "x", hint="grading")).reason == "AGENT_NOT_PERMITTED"
    assert (await supervisor.route("TEACHER", "x", hint="grading")).agent.name == "grading"
    assert (await supervisor.route("GUEST", "x")).reason == "NO_AGENT"
    assert [a.name for a in agents_for_role("STUDENT")] == ["tutor"]


@pytest.mark.asyncio
async def test_supervisor_ignores_classifier_answers_outside_candidates():
    class Liar(Repeater):
        async def generate(self, request, *, timeout):
            return LLMResponse(text='{"agent": "grading_admin", "confidence": 1}', provider="l", model="l")

    decision = await Supervisor(LLMGateway([Liar()])).route("TEACHER", "tell me something useful", scope={})
    assert decision.agent.name == "analytics" and decision.method == "default"


def test_parse_generation_request():
    parsed = parse_generation_request("Create four hard short answer questions about plate tectonics.")
    assert parsed == {"count": 4, "question_types": ["SHORT_ANSWER"], "difficulty": "HARD", "topic": "plate tectonics"}
    assert parse_generation_request("make 50 mcqs on x")["count"] == 10


@pytest.mark.parametrize("signals,level", [
    ({}, "LOW"), ({"TAB_SWITCH": 1}, "LOW"), ({"TAB_SWITCH": 3}, "MEDIUM"),
    ({"WINDOW_BLUR": 6}, "HIGH"), ({"DEVTOOLS": 1}, "HIGH"),
])
def test_risk_level(signals, level):
    assert risk_level(signals) == level


def test_advisory_agents_append_notice():
    ctx = _context("TEACHER", stub_gateway(), {})
    for name in ("grading", "proctoring"):
        assert "Advisory only" in AGENTS[name].finalize(ctx, "Summary")
    assert AGENTS["analytics"].finalize(ctx, "Summary") == "Summary"


def test_message_role_type():
    assert LLMMessage("user", "x").role == "user"
    assert NoArgs.model_validate({}) is not None


@pytest.mark.asyncio
async def test_draft_tools_run_at_most_once_per_loop():
    class Redrafter(Repeater):
        n = 0

        async def generate(self, request, *, timeout):
            Redrafter.n += 1
            if Redrafter.n > 3:
                return LLMResponse(text='{"action":"final","answer":"done"}', provider="r", model="r")
            text = json.dumps({"action": "call_tool", "tool": "probe", "args": {"item_id": str(Redrafter.n)}})
            return LLMResponse(text=text, provider="r", model="r")

    ctx = _context("TEACHER", LLMGateway([Redrafter()]), {})
    outcome = await run_agent_loop(LoopAgent(), ctx, "go", registry_with(kind="draft"))
    assert outcome.answer == "done" and len(ctx.tool_calls) == 1
