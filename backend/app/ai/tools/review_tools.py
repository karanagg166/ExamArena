"""Grading and proctoring review tools for staff. Read or draft only — nothing persists.

Grading tools reuse ``require_answer_grading_access`` (the REST grading guard).
Proctoring tools reuse the attempt access rule from ``attempts.router.get_attempt``:
staff must be able to manage the attempt's exam (``can_manage_exam``).
"""

from __future__ import annotations

from collections import Counter

from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import select

from app.ai.grading.service import AIGradingService
from app.ai.runtime.context import AgentContext
from app.ai.runtime.tools import Tool, ToolArgs, ToolResult
from app.ai.tools.access import require_exam_manager
from app.audit.actions import AuditAction
from app.core.models import (
    AuditLog,
    GradingStatus,
    QuestionType,
    Student,
    StudentExam,
    StudentExamStatus,
    User,
)
from app.grading.crud import GRADABLE_ATTEMPT_STATUSES
from app.grading.permissions import require_answer_grading_access

STAFF = frozenset({"TEACHER", "PRINCIPAL", "ADMIN"})
SUBJECTIVE = (QuestionType.SHORT_ANSWER, QuestionType.ESSAY)


class AnswerArgs(ToolArgs):
    answer_id: str = Field(min_length=1, max_length=64)


class AttemptArgs(ToolArgs):
    attempt_id: str = Field(min_length=1, max_length=64)


async def get_answer_for_grading(ctx: AgentContext, args: AnswerArgs) -> ToolResult:
    answer, _ = await require_answer_grading_access(ctx.user, args.answer_id, ctx.session)
    question = answer.question
    criteria = [c.get("criterion") for c in (question.gradingRubric or []) if isinstance(c, dict)]
    data = {
        "questionType": answer.questionType.value,
        "question": (question.text or "")[:800],
        "marks": question.marks,
        "rubricCriteria": criteria,
        "hasReferenceAnswer": bool(question.referenceAnswer),
        "gradingStatus": answer.gradingStatus.value,
        "currentMarks": answer.marksAwarded,
        "aiDraft": {"marks": answer.aiSuggestedMarks, "confidence": answer.aiConfidence}
        if answer.aiSuggestedMarks is not None else None,
        "studentAnswer": (answer.textAnswer or "")[:3000],
    }
    facts = [
        f"{answer.questionType.value} worth {question.marks} marks, status {answer.gradingStatus.value}, "
        f"{len(criteria)} rubric criteria"
    ]
    return ToolResult(data=data, facts=facts)


async def propose_grade(ctx: AgentContext, args: AnswerArgs) -> ToolResult:
    answer, _ = await require_answer_grading_access(ctx.user, args.answer_id, ctx.session)
    attempt = answer.studentExam
    if attempt is None or attempt.status not in GRADABLE_ATTEMPT_STATUSES:
        raise HTTPException(409, "Only submitted attempts can be graded.")
    if answer.questionType not in SUBJECTIVE:
        raise HTTPException(400, "Only subjective answers need a grading draft.")
    if answer.gradingStatus == GradingStatus.MANUALLY_GRADED:
        raise HTTPException(409, "This answer already has a final grade.")
    question = answer.question
    proposal = await AIGradingService(client=ctx.gateway).grade_subjective_answer(
        question_text=question.text,
        question_type=answer.questionType,
        max_marks=float(question.marks),
        student_answer=answer.textAnswer,
        reference_answer=question.referenceAnswer,
        grading_rubric=question.gradingRubric,
        explanation=question.explanation,
    )
    data = proposal.model_dump(mode="json")
    facts = [
        f"Draft score {proposal.suggested_marks:g}/{proposal.max_marks:g} "
        f"(confidence {proposal.confidence.value}) — not saved; finalize in the grading screen",
        *proposal.warnings[:3],
    ]
    return ToolResult(data={"draftProposal": data, "saved": False}, facts=facts)


async def get_attempt_proctoring_signals(ctx: AgentContext, args: AttemptArgs) -> ToolResult:
    attempt = await ctx.session.get(StudentExam, args.attempt_id)
    if attempt is None:
        raise HTTPException(404, "Attempt not found")
    exam, _ = await require_exam_manager(ctx.user, attempt.examId, ctx.session, rbac=("attempts", "read"))
    rows = await ctx.session.scalars(
        select(AuditLog)
        .where(
            AuditLog.action == AuditAction.PROCTORING_VIOLATION.value,
            AuditLog.resourceId == attempt.id,
        )
        .order_by(AuditLog.timestamp.asc())
        .limit(200)
    )
    events = list(rows.all())
    counts = Counter(str((e.metadata_ or {}).get("violationType", "UNKNOWN")) for e in events)
    started = attempt.startedAt
    timeline = []
    for event in events[:50]:
        minute = None
        if started and event.timestamp:
            minute = round((event.timestamp - started).total_seconds() / 60, 1)
        timeline.append({"type": (event.metadata_ or {}).get("violationType"), "minute": minute})
    student_name = await ctx.session.scalar(
        select(User.name).join(Student, Student.userId == User.id).where(Student.id == attempt.studentId)
    )
    alias = ctx.pseudonymizer.alias(student_name or attempt.studentId)
    data = {
        "student": alias,
        "exam": exam.name,
        "durationMinutes": exam.duration,
        "status": attempt.status.value,
        "warningCount": attempt.warningCount,
        "signals": dict(counts),
        "timeline": timeline,
    }
    facts = [f"{alias}: {sum(counts.values())} reported signal(s)"] + [
        f"{kind}: {count}" for kind, count in counts.most_common()
    ]
    return ToolResult(data=data, facts=facts)


REVIEW_TOOLS = [
    Tool("get_answer_for_grading", "Question, rubric criteria and the submitted answer for one answer you may grade.",
         AnswerArgs, get_answer_for_grading, STAFF),
    Tool("propose_grade", "Run the scorer + independent moderator and return a DRAFT grade (not saved).",
         AnswerArgs, propose_grade, STAFF, kind="draft", timeout=40.0),
    Tool("get_attempt_proctoring_signals", "Browser proctoring signals reported for one attempt you manage.",
         AttemptArgs, get_attempt_proctoring_signals, STAFF),
]
