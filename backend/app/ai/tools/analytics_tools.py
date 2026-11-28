"""Teacher/principal analytics tools backed by the existing ``AnalyticsService``.

Each handler runs the same RBAC check as the REST route and delegates to the service,
which enforces school/class scope (``require_staff_class`` / ``can_manage_exam``).
Student names are replaced with per-request aliases before any data reaches a model.
"""

from __future__ import annotations

from pydantic import Field

from app.ai.runtime.context import AgentContext
from app.ai.runtime.tools import NoArgs, Tool, ToolArgs, ToolResult
from app.analytics.service import AnalyticsService
from app.core.rbac import enforce_rbac_permission

STAFF = frozenset({"TEACHER", "PRINCIPAL", "ADMIN"})


class ClassArgs(ToolArgs):
    class_id: str = Field(min_length=1, max_length=64)


class ExamArgs(ToolArgs):
    exam_id: str = Field(min_length=1, max_length=64)


async def get_results_overview(ctx: AgentContext, _: NoArgs) -> ToolResult:
    enforce_rbac_permission(ctx.user.role, "analytics", "read")
    overview = await AnalyticsService.get_teacher_overview(current_user=ctx.user, session=ctx.session)
    data = overview.model_dump()
    return ToolResult(
        data=data,
        facts=[
            f"{data['totalExams']} exams, {data['totalAttempts']} attempts, "
            f"{data['pendingGradingAttempts']} pending grading, average {data['averagePercentage']}%"
        ],
    )


async def get_class_performance(ctx: AgentContext, args: ClassArgs) -> ToolResult:
    enforce_rbac_permission(ctx.user.role, "analytics", "read")
    result = await AnalyticsService.get_class_analytics(
        class_id=args.class_id, current_user=ctx.user, session=ctx.session
    )
    summary = result.summary
    exams = [
        {
            "exam": e.examTitle, "subject": e.subject, "attempted": e.studentsAttempted,
            "average": e.averagePercentage, "passRate": e.passRate,
            "pendingSubjective": e.pendingSubjectiveCount, "released": e.isResultsReleased,
        }
        for e in result.exams[:20]
    ]
    facts = [
        f"Class {summary.className}: {summary.totalStudents} students, average "
        f"{summary.classAveragePercentage}%, pass rate {summary.passRate}%, grading "
        f"{summary.gradingCompletionRate}% complete"
    ]
    weakest = sorted(exams, key=lambda e: e["average"])[:2]
    facts += [f"Lowest average: {e['exam']} ({e['average']}%)" for e in weakest]
    return ToolResult(
        data={"summary": summary.model_dump(exclude={"classId"}), "exams": exams}, facts=facts
    )


async def get_exam_performance(ctx: AgentContext, args: ExamArgs) -> ToolResult:
    enforce_rbac_permission(ctx.user.role, "analytics", "read")
    result = await AnalyticsService.get_exam_analytics(
        exam_id=args.exam_id, current_user=ctx.user, session=ctx.session, limit=50
    )
    board = []
    for row in result.leaderboard:
        item = row.model_dump()
        alias = ctx.pseudonymizer.alias(item.get("studentName"))
        board.append({
            "student": alias,
            "percentage": item.get("percentage"),
            "rank": item.get("rank"),
        })
    work = result.workload
    facts = [
        f"{result.examTitle}: {result.totalAttempts} attempts, average {result.averagePercentage}%, "
        f"pass rate {result.passRate}%, range {result.lowestPercentage}-{result.highestPercentage}%",
        f"{work.pendingSubjectiveCount} subjective answers pending, {work.aiSuggestionsReadyCount} AI drafts ready",
    ]
    struggling = [b for b in board if (b["percentage"] or 0) < 40]
    if struggling:
        facts.append(f"{len(struggling)} student(s) below 40%: " + ", ".join(b["student"] for b in struggling[:5]))
    return ToolResult(
        data={
            "exam": result.examTitle, "subject": result.subject, "average": result.averagePercentage,
            "passRate": result.passRate, "workload": work.model_dump(), "leaderboard": board,
        },
        facts=facts,
    )


ANALYTICS_TOOLS = [
    Tool("get_results_overview", "Overall exam/attempt/grading stats for exams you manage.",
         NoArgs, get_results_overview, STAFF),
    Tool("get_class_performance", "Performance summary of one class you are assigned to.",
         ClassArgs, get_class_performance, STAFF),
    Tool("get_exam_performance", "Score distribution, workload and pseudonymised leaderboard of one exam you manage.",
         ExamArgs, get_exam_performance, STAFF),
]
