"""Student tutor tools: the caller's OWN released results only.

Mirrors the REST policy: attempts are scoped to the authenticated student's profile
(``attempts/router.get_attempt``) and solutions are revealed only when the exam's
results are released (``exams/router`` uses ``reveal_solutions=exam.isResultsReleased``).
Unreleased exams contribute nothing but a count; their answer keys are added to the
protected set so the output guard can block any leak.
"""

from __future__ import annotations

from collections import defaultdict

from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.ai.runtime.context import AgentContext
from app.ai.runtime.tools import NoArgs, Tool, ToolArgs, ToolResult
from app.core.models import (
    Exam,
    Question,
    StudentExam,
    StudentExamAnswer,
    StudentExamStatus,
)

STUDENT = frozenset({"STUDENT"})
# Closed attempts: submitted by the student, or closed and scored at the deadline.
DONE = (StudentExamStatus.SUBMITTED, StudentExamStatus.GRADED, StudentExamStatus.EXPIRED)


class ExamArgs(ToolArgs):
    exam_id: str = Field(min_length=1, max_length=64)


def _require_student(ctx: AgentContext) -> str:
    if ctx.role != "STUDENT" or not ctx.student_id:
        raise HTTPException(403, "Student profile required")
    return ctx.student_id


async def _attempts(ctx: AgentContext, student_id: str) -> list[StudentExam]:
    rows = await ctx.session.scalars(
        select(StudentExam)
        .where(StudentExam.studentId == student_id, StudentExam.status.in_(DONE))
        .options(selectinload(StudentExam.exam))
        .order_by(StudentExam.submittedAt.desc())
        .limit(50)
    )
    return list(rows.all())


def _subject(exam: Exam) -> str:
    return exam.subject.value if exam.subject else "GENERAL"


async def _protect_unreleased(ctx: AgentContext, exam_ids: list[str]) -> list[str]:
    if not exam_ids:
        return []
    questions = await ctx.session.scalars(
        select(Question).where(Question.examId.in_(exam_ids)).options(selectinload(Question.options))
    )
    secrets: list[str] = []
    for q in questions.all():
        secrets.extend(filter(None, [q.referenceAnswer, q.explanation]))
        secrets.extend(o.text for o in q.options if o.isCorrect and len(o.text or "") >= 4)
    return secrets


async def get_my_released_results(ctx: AgentContext, _: NoArgs) -> ToolResult:
    student_id = _require_student(ctx)
    attempts = await _attempts(ctx, student_id)
    released = [a for a in attempts if a.exam and a.exam.isResultsReleased]
    withheld = [a.examId for a in attempts if a.exam and not a.exam.isResultsReleased]
    results = []
    facts = []
    for attempt in released:
        exam = attempt.exam
        pct = round(attempt.marksObtained / exam.maxMarks * 100, 1) if exam.maxMarks else 0.0
        results.append({
            "examId": exam.id, "exam": exam.name, "subject": _subject(exam),
            "marks": attempt.marksObtained, "maxMarks": exam.maxMarks, "percentage": pct,
        })
        facts.append(f"{exam.name} ({_subject(exam)}): {attempt.marksObtained:g}/{exam.maxMarks} ({pct}%)")
    if withheld:
        facts.append(f"{len(withheld)} submitted exam(s) are awaiting result release")
    return ToolResult(
        data={"releasedResults": results, "awaitingRelease": len(withheld)},
        facts=facts or ["No released results yet"],
        protected=await _protect_unreleased(ctx, withheld),
    )


async def get_my_attempt_review(ctx: AgentContext, args: ExamArgs) -> ToolResult:
    student_id = _require_student(ctx)
    attempt = await ctx.session.scalar(
        select(StudentExam)
        .where(StudentExam.studentId == student_id, StudentExam.examId == args.exam_id)
        .options(
            selectinload(StudentExam.exam),
            selectinload(StudentExam.answers).selectinload(StudentExamAnswer.question).selectinload(Question.options),
            selectinload(StudentExam.answers).selectinload(StudentExamAnswer.selectedOptions),
        )
    )
    if attempt is None or attempt.status not in DONE:
        raise HTTPException(404, "Attempt not found")
    if not attempt.exam.isResultsReleased:
        raise HTTPException(403, "Results not released")
    items = []
    facts = []
    for answer in sorted(attempt.answers, key=lambda a: a.question.questionNumber if a.question else 0):
        q = answer.question
        if q is None:
            continue
        selected = {s.optionId for s in answer.selectedOptions}
        item = {
            "number": q.questionNumber, "type": q.questionType.value, "section": q.section,
            "question": (q.text or "")[:400], "marks": q.marks,
            "awarded": answer.marksAwarded, "feedback": (answer.feedback or "")[:400] or None,
        }
        if q.options:
            item["yourChoice"] = [o.text for o in q.options if o.id in selected]
            item["correct"] = [o.text for o in q.options if o.isCorrect]
        else:
            item["yourAnswer"] = (answer.textAnswer or "")[:600]
            item["modelAnswer"] = (q.referenceAnswer or "")[:600] or None
        items.append(item)
        if answer.marksAwarded is not None and answer.marksAwarded < q.marks:
            facts.append(f"Q{q.questionNumber} ({q.section}): {answer.marksAwarded:g}/{q.marks}")
    return ToolResult(
        data={"exam": attempt.exam.name, "questions": items[:40]},
        facts=facts[:10] or [f"Full marks on every question in {attempt.exam.name}"],
    )


async def get_my_weak_topics(ctx: AgentContext, _: NoArgs) -> ToolResult:
    student_id = _require_student(ctx)
    rows = await ctx.session.execute(
        select(Question.section, Exam.subject, Question.marks, StudentExamAnswer.marksAwarded)
        .join(StudentExamAnswer, StudentExamAnswer.questionId == Question.id)
        .join(StudentExam, StudentExam.id == StudentExamAnswer.studentExamId)
        .join(Exam, Exam.id == StudentExam.examId)
        .where(
            StudentExam.studentId == student_id,
            StudentExam.status.in_(DONE),
            Exam.isResultsReleased.is_(True),
            StudentExamAnswer.marksAwarded.is_not(None),
        )
        .limit(2000)
    )
    totals: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0.0, 0.0])
    for section, subject, marks, awarded in rows.all():
        key = (subject.value if subject else "GENERAL", section or "General")
        totals[key][0] += float(awarded or 0)
        totals[key][1] += float(marks or 0)
    topics = sorted(
        (
            {"subject": s, "topic": t, "percentage": round(a / m * 100, 1)}
            for (s, t), (a, m) in totals.items() if m > 0
        ),
        key=lambda x: x["percentage"],
    )
    facts = [f"{t['subject']} / {t['topic']}: {t['percentage']}%" for t in topics[:5]]
    return ToolResult(data={"topics": topics[:15]}, facts=facts or ["No graded released answers yet"])


STUDENT_TOOLS = [
    Tool("get_my_released_results", "Your released exam scores (unreleased exams are withheld).",
         NoArgs, get_my_released_results, STUDENT),
    Tool("get_my_attempt_review", "Question-by-question review of one of YOUR released exams.",
         ExamArgs, get_my_attempt_review, STUDENT),
    Tool("get_my_weak_topics", "Your weakest sections/topics across released exams.",
         NoArgs, get_my_weak_topics, STUDENT),
]


async def protected_strings_for_student(ctx: AgentContext) -> list[str]:
    """Answer-key strings of every exam this student attempted whose results are unreleased."""
    student_id = _require_student(ctx)
    attempts = await _attempts(ctx, student_id)
    return await _protect_unreleased(ctx, [a.examId for a in attempts if a.exam and not a.exam.isResultsReleased])
