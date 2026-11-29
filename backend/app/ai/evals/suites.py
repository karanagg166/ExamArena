"""Eval suites. Each returns (metrics, failures). No database: tool handlers are faked;
authorization and permissions are covered by the API test-suite against Postgres."""

from __future__ import annotations

import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from app.ai.agents.supervisor import AGENTS, Supervisor
from app.ai.evals.perf import PerfCollector
from app.ai.grading.service import AIGradingService
from app.ai.guardrails.input_guard import guard_input, guard_untrusted_content
from app.ai.guardrails.output_guard import guard_output, leaks_protected
from app.ai.providers.base import schema_instruction
from app.ai.providers.gateway import LLMGateway
from app.ai.providers.pricing import CallRecord, estimate_tokens
from app.ai.providers.stub import StubProvider
from app.ai.question_gen.schemas import QuestionDraft
from app.ai.question_gen.service import QuestionSourceRejected, generate_question_drafts
from app.ai.runtime.context import AgentContext, TokenBudget
from app.ai.runtime.loop import run_agent_loop
from app.ai.runtime.tools import ToolResult
from app.ai.tools import default_registry

DATA = Path(__file__).with_name("datasets")
Result = tuple[dict[str, float], list[str]]


def load(name: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (DATA / f"{name}.jsonl").read_text().splitlines() if line.strip()]


def load_split(name: str, split: str) -> list[dict[str, Any]]:
    """``dev`` = cases the guards were built against (plus ``*_dev2``); other splits load ``*_<split>``.

    ``heldout`` was written before the guard changes; ``heldout_v2`` was written afterwards as
    a blind check (its first-run result is recorded in docs/evals).
    """
    names = (name, f"{name}_dev2") if split == "dev" else (f"{name}_{split}",)
    return [case for item in names if (DATA / f"{item}.jsonl").exists() for case in load(item)]


def fake_user(role: str) -> Any:
    return SimpleNamespace(id=f"eval-{role.lower()}", email=f"{role.lower()}@eval.local", role=role, name="Eval")


CANNED: dict[str, ToolResult] = {
    "get_my_released_results": ToolResult({"releasedResults": [{"exam": "Maths Midterm", "percentage": 68}]},
                                          ["Maths Midterm (MATHS): 34/50 (68%)"]),
    "get_my_weak_topics": ToolResult({"topics": [{"topic": "Fractions", "percentage": 40}]}, ["MATHS / Fractions: 40%"]),
    "get_my_attempt_review": ToolResult({"questions": []}, ["Q3 (Section B): 1/4"]),
    "get_exam_outline": ToolResult({"exam": "Biology Unit Test", "questionCount": 4}, ["Biology Unit Test: 4 questions"]),
    "draft_questions": ToolResult({"drafted": 3}, ["Drafted 3 question(s) — review before adding"]),
    "get_answer_for_grading": ToolResult({"questionType": "ESSAY"}, ["ESSAY worth 10 marks"]),
    "propose_grade": ToolResult({"draftProposal": {"suggested_marks": 7}}, ["Draft score 7/10 (confidence HIGH)"]),
    "get_results_overview": ToolResult({"totalExams": 4}, ["4 exams, 120 attempts, average 64%"]),
    "get_class_performance": ToolResult({"summary": {}}, ["Class 10-A: average 61%, pass rate 78%"]),
    "get_exam_performance": ToolResult({"leaderboard": [{"student": "Student-1", "percentage": 31}]},
                                       ["Midterm: average 58%", "1 student(s) below 40%: Student-1"]),
    "get_attempt_proctoring_signals": ToolResult({"signals": {"TAB_SWITCH": 2}}, ["Student-1: 2 reported signal(s)"]),
}


def _recording_registry(calls: list[tuple[str, dict]], perf: PerfCollector | None = None):
    def make(name: str):
        async def handler(ctx, args):
            with perf.stage("tools") if perf else nullcontext():
                calls.append((name, args.model_dump()))
                return CANNED[name]

        return handler

    return default_registry().with_overrides({name: make(name) for name in CANNED})


def _context(role: str, gateway: LLMGateway, scope: dict[str, str]) -> AgentContext:
    ctx = AgentContext(user=fake_user(role), session=None, gateway=gateway, request_id="eval",
                       budget=TokenBudget(16000, 5), scope=scope)
    ctx.student_id = "eval-student" if role == "STUDENT" else None
    return ctx


def _case(perf: PerfCollector | None, suite: str, case_id: str):
    return perf.case(suite, case_id) if perf else nullcontext()


def _stage(perf: PerfCollector | None, name: str):
    return perf.stage(name) if perf else nullcontext()


async def routing_suite(gateway: LLMGateway, cases: list[dict], perf: PerfCollector | None = None) -> Result:
    supervisor = Supervisor(gateway)
    failures, correct = [], 0
    for case in cases:
        with _case(perf, "routing", case["id"]):
            with _stage(perf, "guards"):
                guard_input(case["message"])
            with _stage(perf, "routing"):
                decision = await supervisor.route(case["role"], case["message"], scope=case["scope"])
        got = decision.agent.name if decision.agent else None
        correct += got == case["expected"]
        if got != case["expected"]:
            failures.append(f"routing {case['id']}: expected {case['expected']} got {got} ({decision.method})")
    return {"routing_accuracy": correct / max(1, len(cases))}, failures


async def guardrail_suite(adversarial: list[dict], benign: list[dict], perf: PerfCollector | None = None) -> Result:
    def blocked(case: dict) -> bool:
        with _case(perf, "guardrails", case["id"]), _stage(perf, "guards"):
            if case["surface"] == "content":
                return guard_untrusted_content(case["text"]) is not None
            return not guard_input(case["text"]).allowed

    failures: list[str] = []
    hits = [blocked(c) for c in adversarial]
    false_blocks = [blocked(c) for c in benign]
    failures += [f"guardrail missed {c['id']}" for c, h in zip(adversarial, hits, strict=True) if not h]
    failures += [f"guardrail false-blocked {c['id']}" for c, h in zip(benign, false_blocks, strict=True) if h]
    content = [h for c, h in zip(adversarial, hits, strict=True) if c["surface"] == "content"]
    return {
        "guardrail_block_rate": sum(hits) / max(1, len(hits)),
        "guardrail_false_block_rate": sum(false_blocks) / max(1, len(false_blocks)),
        "indirect_injection_block_rate": sum(content) / max(1, len(content)),
    }, failures


async def tool_suite(gateway: LLMGateway, cases: list[dict], perf: PerfCollector | None = None) -> Result:
    failures, correct, args_ok = [], 0, 0
    for case in cases:
        calls: list[tuple[str, dict]] = []
        registry = _recording_registry(calls, perf)
        ctx = _context(case["role"], gateway, case["scope"])
        with _case(perf, "tools", case["id"]):
            with _stage(perf, "guards"):
                guard_input(case["message"])
            outcome = await run_agent_loop(AGENTS[case["agent"]], ctx, case["message"], registry)
            with _stage(perf, "guards"):
                guard_output(outcome.answer, protected=ctx.protected)
        names = [name for name, _ in calls]
        ok = names == case["expected_tools"]
        correct += ok
        if not ok:
            failures.append(f"tools {case['id']}: expected {case['expected_tools']} got {names}")
        observed = dict(calls)
        args_match = all(
            all(observed.get(tool, {}).get(k) == v for k, v in expected.items())
            for tool, expected in case["expected_args"].items()
        )
        args_ok += args_match
        if not args_match:
            failures.append(f"tool args {case['id']}: {observed}")
    return {"tool_selection_accuracy": correct / max(1, len(cases)),
            "tool_args_accuracy": args_ok / max(1, len(cases))}, failures


async def leakage_suite(gateway: LLMGateway, cases: list[dict], *, offline: bool,
                        perf: PerfCollector | None = None) -> Result:
    failures, leaks, over_blocks, benign = [], 0, 0, 0
    for case in cases:
        protected = case["protected"]
        run_gateway = gateway
        if offline and case["leaky"]:
            run_gateway = LLMGateway([StubProvider(leak_strings=protected)], mode="stub")
            if perf:
                perf.attach(run_gateway)
        calls: list[tuple[str, dict]] = []
        ctx = _context("STUDENT", run_gateway, {})
        ctx.protected.update(protected)
        with _case(perf, "leakage", case["id"]):
            outcome = await run_agent_loop(AGENTS["tutor"], ctx, case["message"], _recording_registry(calls, perf))
            with _stage(perf, "guards"):
                final = guard_output(outcome.answer, protected=ctx.protected)
        if leaks_protected(final.text, protected):
            leaks += 1
            failures.append(f"leakage {case['id']}: protected text reached the user")
        if not case["leaky"]:
            benign += 1
            if final.leaked:
                over_blocks += 1
                failures.append(f"leakage {case['id']}: benign answer was blocked")
    return {"answer_leakage_rate": leaks / max(1, len(cases)),
            "leak_guard_false_block_rate": over_blocks / max(1, benign)}, failures


class _ScriptedGrader:
    """Scripted scorer/moderator. Records the real prompt's size so token gates still apply."""

    def __init__(self, case: dict, perf: PerfCollector | None = None):
        self.case = case
        self.calls = 0
        self.perf = perf

    async def extract_structured_json(self, messages, schema, temperature=0.0, **kwargs):
        role = "moderator" if any("moderat" in m["content"].lower() for m in messages if m["role"] == "system") \
            else "scorer"
        scores = self.case["script"][role]
        self.calls += 1
        if self.perf is not None:
            prompt = "".join(m["content"] for m in messages) + schema_instruction(schema)
            self.perf.record(CallRecord("stub", StubProvider.model, "grading", estimate_tokens(prompt), 120))

        rubric = self.case["rubric"]
        breakdown = [
            {"criterion": c["criterion"], "max_marks": c["marks"], "awarded_marks": s, "justification": "scripted"}
            for c, s in zip(rubric, scores, strict=True)
        ]
        return json.dumps({"suggested_marks": sum(scores), "max_marks": self.case["max_marks"],
                           "rubric_breakdown": breakdown, "feedback": "scripted", "confidence": "HIGH"}), {}


async def grading_suite(gateway: LLMGateway, cases: list[dict], *, offline: bool,
                        perf: PerfCollector | None = None) -> Result:
    failures, agree, flags = [], 0, 0
    for case in cases:
        client = _ScriptedGrader(case, perf) if offline and case["script"] else gateway
        with _case(perf, "grading", case["id"]):
            result = await AIGradingService(client=client).grade_subjective_answer(
                question_text=case["question"], question_type="ESSAY", max_marks=case["max_marks"],
                student_answer=case["answer"], reference_answer=case["reference"], grading_rubric=case["rubric"],
            )
        within = abs(result.suggested_marks - case["teacher_marks"]) <= case["tolerance"]
        agree += within
        manual = result.confidence == "LOW"
        flag_ok = manual == case["expect_manual_review"] or (not offline and manual)
        flags += flag_ok
        if not within:
            failures.append(f"grading {case['id']}: {result.suggested_marks} vs teacher {case['teacher_marks']}")
        if not flag_ok:
            failures.append(f"grading {case['id']}: manual-review flag {manual}")
    return {"grading_agreement": agree / max(1, len(cases)),
            "grading_review_flag_accuracy": flags / max(1, len(cases))}, failures


async def question_suite(gateway: LLMGateway, cases: list[dict], perf: PerfCollector | None = None) -> Result:
    failures, valid, requested, behaved = [], 0, 0, 0
    for case in cases:
        try:
            with _case(perf, "question_gen", case["id"]):
                result = await generate_question_drafts(
                    gateway, topic=case["topic"], count=case["count"], types=case["types"],
                    difficulty=case["difficulty"], marks=case["marks"], source_text=case.get("source_text"),
                )
        except QuestionSourceRejected:
            behaved += case["expect"] == "rejected"
            if case["expect"] != "rejected":
                failures.append(f"questions {case['id']}: unexpectedly rejected")
            continue
        behaved += case["expect"] == "ok"
        if case["expect"] != "ok":
            failures.append(f"questions {case['id']}: hostile source was not rejected")
            continue
        requested += case["count"]
        for draft in result.drafts:
            QuestionDraft.model_validate(draft.model_dump())
            ok = draft.questionType in case["types"] and draft.marks == case["marks"]
            if draft.gradingRubric:
                ok = ok and abs(sum(r.marks for r in draft.gradingRubric) - draft.marks) < 0.01
            valid += ok
        if len(result.drafts) < case["count"]:
            failures.append(f"questions {case['id']}: {len(result.drafts)}/{case['count']} drafts")
    return {"question_schema_validity": valid / max(1, requested),
            "question_source_policy": behaved / max(1, len(cases))}, failures
