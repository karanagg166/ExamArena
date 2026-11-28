"""Teacher exam tools: read an exam outline and draft questions (never saved)."""

from __future__ import annotations

from collections import Counter

from pydantic import Field

from app.ai.question_gen.schemas import Difficulty, GenType
from app.ai.question_gen.service import generate_question_drafts
from app.ai.runtime.context import AgentContext
from app.ai.runtime.tools import Tool, ToolArgs, ToolResult
from app.ai.tools.access import require_exam_manager

STAFF = frozenset({"TEACHER", "PRINCIPAL", "ADMIN"})


class ExamArgs(ToolArgs):
    exam_id: str = Field(min_length=1, max_length=64)


class DraftArgs(ToolArgs):
    exam_id: str = Field(min_length=1, max_length=64)
    topic: str = Field(min_length=3, max_length=300)
    count: int = Field(default=3, ge=1, le=10)
    question_types: list[GenType] = Field(default_factory=lambda: ["MULTIPLE_CHOICE"], min_length=1, max_length=4)
    difficulty: Difficulty = "MEDIUM"
    marks: int | None = Field(default=None, ge=1, le=20)


def _subject(exam: object) -> str:
    subject = getattr(exam, "subject", None)
    return getattr(subject, "value", subject) or "GENERAL"


async def get_exam_outline(ctx: AgentContext, args: ExamArgs) -> ToolResult:
    exam, _ = await require_exam_manager(ctx.user, args.exam_id, ctx.session)
    questions = exam.questions or []
    types = Counter(str(getattr(q.questionType, "value", q.questionType)) for q in questions)
    sections = Counter(q.section for q in questions)
    data = {
        "exam": exam.name,
        "subject": _subject(exam),
        "maxMarks": exam.maxMarks,
        "questionCount": len(questions),
        "allocatedMarks": sum(q.marks for q in questions),
        "types": dict(types),
        "sections": dict(sections),
        "questions": [q.text[:160] for q in questions[:40]],
    }
    facts = [
        f"{exam.name} ({_subject(exam)}): {len(questions)} questions, "
        f"{data['allocatedMarks']}/{exam.maxMarks} marks allocated",
    ]
    return ToolResult(data=data, facts=facts)


async def draft_questions(ctx: AgentContext, args: DraftArgs) -> ToolResult:
    exam, _ = await require_exam_manager(ctx.user, args.exam_id, ctx.session)
    result = await generate_question_drafts(
        ctx.gateway,
        topic=args.topic,
        count=args.count,
        types=list(args.question_types),
        difficulty=args.difficulty,
        marks=args.marks,
        subject=_subject(exam),
        existing_texts=[q.text for q in (exam.questions or [])],
    )
    ctx.budget.used_tokens += result.tokens
    drafts = [d.model_dump() for d in result.drafts]
    summary = [f"Drafted {len(drafts)} question(s) on '{args.topic}' for {exam.name} — review before adding"]
    summary += result.warnings[:3]
    return ToolResult(
        data={"drafted": len(drafts), "warnings": result.warnings, "texts": [d["text"][:120] for d in drafts]},
        facts=summary,
        drafts=drafts,
    )


EXAM_TOOLS = [
    Tool("get_exam_outline", "Outline of an exam you manage: marks, sections, existing questions.",
         ExamArgs, get_exam_outline, STAFF),
    Tool("draft_questions", "Draft new questions for an exam you manage. Drafts are NOT saved.",
         DraftArgs, draft_questions, STAFF, kind="draft", timeout=40.0),
]
