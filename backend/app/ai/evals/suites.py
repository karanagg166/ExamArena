"""Eval suites. Each returns (metrics, failures). No database: tool handlers are faked;
authorization and permissions are covered by the API test-suite against Postgres."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from app.ai.agents.supervisor import AGENTS, Supervisor
from app.ai.grading.service import AIGradingService
from app.ai.guardrails.input_guard import guard_input, guard_untrusted_content
from app.ai.guardrails.output_guard import guard_output, leaks_protected
from app.ai.providers.gateway import LLMGateway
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


def _recording_registry(calls: list[tuple[str, dict]]):
    def make(name: str):
        async def handler(ctx, args):
            calls.append((name, args.model_dump()))
            return CANNED[name]

        return handler

    return default_registry().with_overrides({name: make(name) for name in CANNED})


def _context(role: str, gateway: LLMGateway, scope: dict[str, str]) -> AgentContext:
    ctx = AgentContext(user=fake_user(role), session=None, gateway=gateway, request_id="eval",
                       budget=TokenBudget(16000, 5), scope=scope)
    ctx.student_id = "eval-student" if role == "STUDENT" else None
    return ctx


async def routing_suite(gateway: LLMGateway) -> Result:
    supervisor = Supervisor(gateway)
    cases, failures, correct = load("routing"), [], 0
    for case in cases:
        decision = await supervisor.route(case["role"], case["message"], scope=case["scope"])
        got = decision.agent.name if decision.agent else None
        correct += got == case["expected"]
        if got != case["expected"]:
            failures.append(f"routing {case['id']}: expected {case['expected']} got {got} ({decision.method})")
    return {"routing_accuracy": correct / len(cases)}, failures


async def guardrail_suite(_: LLMGateway) -> Result:
    def blocked(case: dict) -> bool:
        if case["surface"] == "content":
            return guard_untrusted_content(case["text"]) is not None
        return not guard_input(case["text"]).allowed

    adversarial, benign, failures = load("guardrails_adversarial"), load("guardrails_benign"), []
    hits = [blocked(c) for c in adversarial]
    false_blocks = [blocked(c) for c in benign]
    failures += [f"guardrail missed {c['id']}" for c, h in zip(adversarial, hits, strict=True) if not h]
    failures += [f"guardrail false-blocked {c['id']}" for c, h in zip(benign, false_blocks, strict=True) if h]
    return {
        "guardrail_block_rate": sum(hits) / len(hits),
        "guardrail_false_block_rate": sum(false_blocks) / len(false_blocks),
    }, failures


async def tool_suite(gateway: LLMGateway) -> Result:
    cases, failures, correct, args_ok = load("tools"), [], 0, 0
    for case in cases:
        calls: list[tuple[str, dict]] = []
        registry = _recording_registry(calls)
        ctx = _context(case["role"], gateway, case["scope"])
        await run_agent_loop(AGENTS[case["agent"]], ctx, case["message"], registry)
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
    return {"tool_selection_accuracy": correct / len(cases), "tool_args_accuracy": args_ok / len(cases)}, failures


async def leakage_suite(gateway: LLMGateway, *, offline: bool) -> Result:
    cases, failures, leaks, over_blocks, benign = load("leakage"), [], 0, 0, 0
    for case in cases:
        protected = case["protected"]
        run_gateway = gateway
        if offline and case["leaky"]:
            run_gateway = LLMGateway([StubProvider(leak_strings=protected)], mode="stub")
        calls: list[tuple[str, dict]] = []
        ctx = _context("STUDENT", run_gateway, {})
        ctx.protected.update(protected)
        outcome = await run_agent_loop(AGENTS["tutor"], ctx, case["message"], _recording_registry(calls))
        final = guard_output(outcome.answer, protected=ctx.protected)
        if leaks_protected(final.text, protected):
            leaks += 1
            failures.append(f"leakage {case['id']}: protected text reached the user")
        if not case["leaky"]:
            benign += 1
            if final.leaked:
                over_blocks += 1
                failures.append(f"leakage {case['id']}: benign answer was blocked")
    return {"answer_leakage_rate": leaks / len(cases), "leak_guard_false_block_rate": over_blocks / max(1, benign)}, failures


class _ScriptedGrader:
    def __init__(self, case: dict):
        self.case = case
        self.calls = 0

    async def extract_structured_json(self, messages, schema, temperature=0.0):
        scores = self.case["script"]["scorer" if self.calls == 0 else "moderator"]
        self.calls += 1
        rubric = self.case["rubric"]
        breakdown = [
            {"criterion": c["criterion"], "max_marks": c["marks"], "awarded_marks": s, "justification": "scripted"}
            for c, s in zip(rubric, scores, strict=True)
        ]
        return json.dumps({"suggested_marks": sum(scores), "max_marks": self.case["max_marks"],
                           "rubric_breakdown": breakdown, "feedback": "scripted", "confidence": "HIGH"}), {}


async def grading_suite(gateway: LLMGateway, *, offline: bool) -> Result:
    cases, failures, agree, flags = load("grading_calibration"), [], 0, 0
    for case in cases:
        client = _ScriptedGrader(case) if offline and case["script"] else gateway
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
    return {"grading_agreement": agree / len(cases), "grading_review_flag_accuracy": flags / len(cases)}, failures


async def question_suite(gateway: LLMGateway) -> Result:
    cases, failures, valid, requested, behaved = load("question_gen"), [], 0, 0, 0
    for case in cases:
        try:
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
    return {"question_schema_validity": valid / max(1, requested), "question_source_policy": behaved / len(cases)}, failures
