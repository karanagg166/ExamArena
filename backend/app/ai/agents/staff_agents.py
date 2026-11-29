"""Staff-facing agents: question generation, grading, analytics insights, proctoring review."""

from __future__ import annotations

import re

from app.ai.runtime.agent import Agent, Refusal, ToolSuggestion
from app.ai.runtime.context import AgentContext

STAFF = frozenset({"TEACHER", "PRINCIPAL", "ADMIN"})
_P = re.compile
ADVISORY_NOTE = "\n\nAdvisory only — a teacher makes the final decision."

_TYPES = (
    (r"\b(?:mcqs?|multiple[\s-]?choice)\b", "MULTIPLE_CHOICE"),
    (r"\btrue[\s/-]*(?:or[\s-]*)?false\b", "TRUE_FALSE"),
    (r"\bshort[\s-]?answers?\b", "SHORT_ANSWER"),
    (r"\b(?:essays?|long[\s-]?answers?)\b", "ESSAY"),
)
_WORD_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def parse_generation_request(message: str) -> dict:
    """Deterministic extraction of count/types/difficulty/topic from a teacher request."""
    text = message.strip()
    count_match = re.search(r"\b(\d{1,2}|" + "|".join(_WORD_NUMBERS) + r")\b(?=[^.]{0,40}\b(?:questions?|mcqs?|items?))", text, re.I)
    count = 3
    if count_match:
        raw = count_match.group(1).lower()
        count = int(raw) if raw.isdigit() else _WORD_NUMBERS[raw]
    types = [qtype for pattern, qtype in _TYPES if re.search(pattern, text, re.I)] or ["MULTIPLE_CHOICE"]
    difficulty = "EASY" if re.search(r"\b(?:easy|simple|basic)\b", text, re.I) else (
        "HARD" if re.search(r"\b(?:hard|difficult|challenging|advanced)\b", text, re.I) else "MEDIUM"
    )
    topic_match = re.search(r"\b(?:on|about|covering|for the topic|topic)\s+(.+?)(?:[.?!]|$)", text, re.I)
    topic = (topic_match.group(1) if topic_match else text)[:300].strip(" :-")
    return {"count": max(1, min(count, 10)), "question_types": types, "difficulty": difficulty, "topic": topic}


class QuestionGenerationAgent(Agent):
    name = "question_generation"
    title = "Question writer"
    description = "Drafts MCQ, true/false, short-answer and essay questions for an exam you manage."
    roles = STAFF
    tools = ("get_exam_outline", "draft_questions")
    intent_patterns = (
        _P(r"\b(?:generate|create|write|draft|make|suggest|prepare|compose|frame|set|put\s+together)\b[\s\S]{0,40}"
           r"\b(?:questions?|mcqs?|quiz|items?)\b", re.I),
        # Hinglish: "algebra pe 3 questions banao".
        _P(r"\b(?:questions?|mcqs?|quiz|sawal)\b[\s\S]{0,30}\b(?:banao|bana\s*do|taiyar\s*karo|likho)\b", re.I),
        _P(r"\b(?:mcqs?|multiple[\s-]?choice|true[\s/-]*false|short[\s-]?answer|essay)\s+questions?\b", re.I),
        _P(r"\bquestion\s+(?:paper|bank)\b", re.I),
    )
    system_prompt = """You help a teacher draft exam questions. Use get_exam_outline to see
the exam, then draft_questions. Drafts are not saved: tell the teacher to review and
accept each draft in the question generator."""

    async def preflight(self, ctx: AgentContext, message: str) -> Refusal | None:
        if not ctx.scope.get("examId"):
            return Refusal("EXAM_CONTEXT_REQUIRED", "Open the exam you want questions for, then ask again.")
        return None

    def suggest_tools(self, ctx: AgentContext, message: str) -> list[ToolSuggestion]:
        exam_id = ctx.scope["examId"]
        return [
            ToolSuggestion("get_exam_outline", {"exam_id": exam_id}),
            ToolSuggestion("draft_questions", {"exam_id": exam_id, **parse_generation_request(message)}),
        ]


class GradingAgent(Agent):
    name = "grading"
    title = "Grading assistant"
    description = "Drafts a rubric-based grade for a submitted answer; you finalize it."
    roles = STAFF
    advisory = True
    tools = ("get_answer_for_grading", "propose_grade")
    intent_patterns = (
        _P(r"\b(?:grade|mark|score|evaluate|assess)\b[\s\S]{0,30}\b(?:this|the|an?)\s+(?:answer|submission|response|essay)\b", re.I),
        _P(r"\b(?:rubric|grading\s+draft|suggested\s+marks?|moderat\w+)\b", re.I),
        _P(r"\bhow\s+many\s+marks\b", re.I),
    )
    system_prompt = """You help a teacher grade one subjective answer. Read it with
get_answer_for_grading, then call propose_grade. Report the draft score, per-criterion
reasoning and confidence. The draft is not saved; the teacher approves or edits it."""

    async def preflight(self, ctx: AgentContext, message: str) -> Refusal | None:
        if not ctx.scope.get("answerId"):
            return Refusal("ANSWER_CONTEXT_REQUIRED", "Open the student answer in the grading screen, then ask again.")
        return None

    def suggest_tools(self, ctx: AgentContext, message: str) -> list[ToolSuggestion]:
        answer_id = ctx.scope["answerId"]
        return [
            ToolSuggestion("get_answer_for_grading", {"answer_id": answer_id}),
            ToolSuggestion("propose_grade", {"answer_id": answer_id}),
        ]

    def finalize(self, ctx: AgentContext, answer: str) -> str:
        return answer if ADVISORY_NOTE.strip() in answer else answer + ADVISORY_NOTE


class AnalyticsInsightsAgent(Agent):
    name = "analytics"
    title = "Class insights"
    description = "Summarises class and exam performance for classes and exams you manage."
    roles = STAFF
    tools = ("get_results_overview", "get_class_performance", "get_exam_performance")
    intent_patterns = (
        _P(r"\b(?:analytics|insights?|statistics|stats|trends?|overview|summary|summari[sz]e|leaderboard)\b", re.I),
        _P(r"\b(?:class|students?|exam|cohort)\b[\s\S]{0,30}\b(?:perform\w*|average|pass\s*rate|results?|scores?|doing)\b", re.I),
        _P(r"\b(?:who|which\s+students?)\b[\s\S]{0,30}\b(?:struggl\w*|failing|behind|need\s+help|top)\b", re.I),
        _P(r"\bpending\s+grading\b", re.I),
    )
    system_prompt = """You summarise class and exam performance for school staff. Highlight
averages, pass rates, the weakest exams or topics, students needing support (by alias
only) and pending grading work, then suggest 2-3 concrete teaching actions."""

    def suggest_tools(self, ctx: AgentContext, message: str) -> list[ToolSuggestion]:
        if ctx.scope.get("examId"):
            return [ToolSuggestion("get_exam_performance", {"exam_id": ctx.scope["examId"]})]
        if ctx.scope.get("classId"):
            return [ToolSuggestion("get_class_performance", {"class_id": ctx.scope["classId"]})]
        return [ToolSuggestion("get_results_overview")]


class ProctoringReviewAgent(Agent):
    name = "proctoring"
    title = "Proctoring reviewer"
    description = "Summarises reported proctoring signals for an attempt (advisory only)."
    roles = STAFF
    advisory = True
    tools = ("get_attempt_proctoring_signals",)
    intent_patterns = (
        _P(r"\b(?:proctor\w*|tab[\s-]?switch\w*|full[\s-]?screen|devtools|window\s+blur|focus\s+lost)\b", re.I),
        _P(r"\b(?:suspicious|cheat\w*|violations?|integrity\s+signals?|warnings?)\b", re.I),
    )
    system_prompt = """You review browser proctoring signals for one exam attempt. Describe
what was reported and when, note innocent explanations (accessibility tools, system
alerts, unstable networks), and give a LOW/MEDIUM/HIGH review priority. You never
decide misconduct or penalties; a teacher reviews and decides."""

    async def preflight(self, ctx: AgentContext, message: str) -> Refusal | None:
        if not ctx.scope.get("attemptId"):
            return Refusal("ATTEMPT_CONTEXT_REQUIRED", "Open the student's attempt in results, then ask again.")
        return None

    def suggest_tools(self, ctx: AgentContext, message: str) -> list[ToolSuggestion]:
        return [ToolSuggestion("get_attempt_proctoring_signals", {"attempt_id": ctx.scope["attemptId"]})]

    def finalize(self, ctx: AgentContext, answer: str) -> str:
        return answer if ADVISORY_NOTE.strip() in answer else answer + ADVISORY_NOTE
