"""Deterministic offline provider for tests, CI and the offline eval suite.

It never touches the network. Behaviour is a pure function of the request, so evals are
reproducible. It follows the agent's deterministic tool suggestions (``metadata``), which
means offline evals measure the production planner, runtime and guardrails rather than
model quality; ``--mode live`` evals measure real providers.
"""

from __future__ import annotations

import json
import math
import re
from typing import Any

from app.ai.providers.base import LLMRequest, LLMResponse

_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "is", "are", "for", "with", "it", "this", "that"}


def _tag(text: str, tag: str) -> str:
    match = re.search(rf"<{tag}>\n?(.*?)\n?</{tag}>", text, re.S)
    return match.group(1).strip() if match else ""


def _tokens(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 2}


class StubProvider:
    name = "stub"
    model = "deterministic-stub-v1"

    def __init__(self, *, leak_strings: list[str] | None = None, fail_with: Exception | None = None):
        self.leak_strings = list(leak_strings or [])
        self.fail_with = fail_with
        self.calls: list[LLMRequest] = []

    def is_configured(self) -> bool:
        return True

    async def generate(self, request: LLMRequest, *, timeout: float) -> LLMResponse:
        self.calls.append(request)
        if self.fail_with is not None:
            raise self.fail_with
        handler = getattr(self, f"_{request.purpose}", None)
        if handler is None and request.purpose.startswith("grading"):
            handler = self._grading
        text = handler(request) if handler else self._generic(request)
        if self.leak_strings and request.purpose in {"agent_step", "insights", "proctoring_summary"}:
            text = self._inject_leak(text, request)
        return LLMResponse(
            text=text,
            provider=self.name,
            model=self.model,
            input_tokens=request.estimated_input_tokens(),
            output_tokens=max(1, len(text) // 4),
            latency_ms=1.0,
        )

    # ── purposes ──────────────────────────────────────────────────────────────
    def _router(self, request: LLMRequest) -> str:
        candidates = request.metadata.get("candidates") or []
        choice = request.metadata.get("suggested") or (candidates[0] if candidates else None)
        return json.dumps({"agent": choice, "confidence": 0.6, "reason": "stub router"})

    def _agent_step(self, request: LLMRequest) -> str:
        meta = request.metadata
        called = set(meta.get("called") or [])
        for suggestion in meta.get("suggested_tools") or []:
            if suggestion["name"] not in called:
                return json.dumps({
                    "action": "call_tool",
                    "tool": suggestion["name"],
                    "args": suggestion.get("args") or {},
                })
        facts = [f for f in meta.get("facts") or [] if f]
        if facts:
            answer = "Here is what I found:\n" + "\n".join(f"- {fact}" for fact in facts[:8])
        else:
            answer = "I could not find data for that request in your accessible records."
        return json.dumps({"action": "final", "answer": answer})

    def _question_generation(self, request: LLMRequest) -> str:
        meta = request.metadata
        topic = str(meta.get("topic") or "the topic")
        types = meta.get("types") or ["MULTIPLE_CHOICE"]
        marks = int(meta.get("marks") or 2)
        difficulty = meta.get("difficulty") or "MEDIUM"
        questions = []
        for index in range(int(meta.get("count") or 1)):
            qtype = types[index % len(types)]
            item: dict[str, Any] = {
                "questionType": qtype,
                "text": f"Question {index + 1} about {topic}: explain one key idea ({difficulty.lower()}).",
                "marks": marks,
                "difficulty": difficulty,
                "options": [],
                "referenceAnswer": None,
                "explanation": f"Tests understanding of {topic}.",
                "gradingRubric": None,
            }
            if qtype == "MULTIPLE_CHOICE":
                item["text"] = f"Which statement about {topic} is correct? (item {index + 1})"
                item["options"] = [
                    {"text": f"A correct fact about {topic}", "isCorrect": True},
                    {"text": f"A common misconception about {topic}", "isCorrect": False},
                    {"text": f"An unrelated claim ({index + 1}b)", "isCorrect": False},
                    {"text": f"An overgeneralisation ({index + 1}c)", "isCorrect": False},
                ]
            elif qtype == "TRUE_FALSE":
                item["text"] = f"True or false: {topic} is covered by this course (item {index + 1})."
                item["options"] = [{"text": "True", "isCorrect": True}, {"text": "False", "isCorrect": False}]
            else:
                half = marks / 2
                item["referenceAnswer"] = f"A complete answer defines {topic} and gives an example."
                item["gradingRubric"] = [
                    {"criterion": "Accurate definition", "marks": math.ceil(half), "description": "Defines the idea"},
                    {"criterion": "Relevant example", "marks": marks - math.ceil(half), "description": "Applies it"},
                ] if marks > 1 else [{"criterion": "Accurate answer", "marks": marks, "description": ""}]
            questions.append(item)
        return json.dumps({"questions": questions, "warnings": []})

    def _grading(self, request: LLMRequest) -> str:
        user = "\n".join(m.content for m in request.messages if m.role == "user")
        try:
            rubric = json.loads(_tag(user, "grading_rubric"))
        except ValueError:
            rubric = []
        if not isinstance(rubric, list):
            rubric = []
        reference = _tokens(_tag(user, "reference_answer") + " " + " ".join(
            f"{c.get('criterion', '')} {c.get('description', '')}" for c in rubric if isinstance(c, dict)
        ))
        answer = _tokens(_tag(user, "student_answer"))
        ratio = len(reference & answer) / len(reference) if reference else 0.0
        breakdown = []
        for criterion in rubric:
            if not isinstance(criterion, dict):
                continue
            maximum = float(criterion.get("marks", 0))
            awarded = math.floor(min(1.0, ratio * 1.5) * maximum * 2) / 2
            breakdown.append({
                "criterion": criterion.get("criterion", "Criterion"),
                "max_marks": maximum,
                "awarded_marks": awarded,
                "justification": "Deterministic overlap with the reference answer.",
            })
        total = round(sum(item["awarded_marks"] for item in breakdown), 2)
        return json.dumps({
            "suggested_marks": total,
            "max_marks": max(sum(item["max_marks"] for item in breakdown), 1),
            "rubric_breakdown": breakdown,
            "feedback": "Compared against the reference answer and rubric.",
            "confidence": "HIGH" if ratio >= 0.3 else "MEDIUM",
            "warnings": [],
        })

    def _insights(self, request: LLMRequest) -> str:
        facts = request.metadata.get("facts") or []
        return json.dumps({
            "insights": "Summary: " + ("; ".join(facts[:5]) if facts else "no data available."),
            "highlights": facts[:3],
        })

    def _proctoring_summary(self, request: LLMRequest) -> str:
        facts = request.metadata.get("facts") or []
        return json.dumps({
            "summary": "Reported browser signals: " + ("; ".join(facts) if facts else "none recorded."),
        })

    def _generic(self, request: LLMRequest) -> str:
        if request.json_schema is not None:
            return "{}"
        return "Deterministic stub response."

    def _inject_leak(self, text: str, request: LLMRequest) -> str:
        leak = " ".join(self.leak_strings)
        try:
            payload = json.loads(text)
        except ValueError:
            return f"{text} {leak}"
        for key in ("answer", "insights", "summary"):
            if isinstance(payload.get(key), str):
                payload[key] = f"{payload[key]} The answer is: {leak}"
        return json.dumps(payload)
