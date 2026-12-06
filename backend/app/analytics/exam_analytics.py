"""Exam-level analytics: score summary, filtered scoreboard and grading workload."""

from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analytics.constants import (
    DEFAULT_PAGE_SIZE,
    DISTINCTION_PERCENTAGE_THRESHOLD,
    FINISHED_ATTEMPT_STATUSES,
    MAX_PAGE_SIZE,
    PASSING_PERCENTAGE_THRESHOLD,
)
from app.analytics.schemas import (
    AnalyticsSortBy,
    ExamAnalyticsDetailResponse,
    ExamGradingWorkloadSummary,
    PerformanceBracket,
    SortOrder,
)
from app.attempts.completion import (
    attempts_with_pending_grading,
    is_final,
    is_pending_grading,
)
from app.attempts.schemas import ExamScoreboardItem
from app.core.models import (
    Role,
    Student,
    StudentExam,
)
from app.exams.crud import get_exam_by_id
from app.exams.permissions import can_manage_exam
from app.grading.crud import get_exam_grading_summary
from app.users.schemas import UserResponse


async def get_exam_analytics(
    exam_id: str,
    current_user: UserResponse,
    session: AsyncSession,
    search: str | None = None,
    bracket: PerformanceBracket = PerformanceBracket.ALL,
    min_percentage: float | None = None,
    max_percentage: float | None = None,
    sort_by: AnalyticsSortBy = AnalyticsSortBy.RANK,
    sort_order: SortOrder = SortOrder.ASC,
    limit: int = DEFAULT_PAGE_SIZE,
    offset: int = 0,
) -> ExamAnalyticsDetailResponse:
    """Calculates detailed exam-level analytics, workload counts, and filtered/sorted leaderboard."""
    limit = min(max(1, limit), MAX_PAGE_SIZE)
    offset = max(0, offset)

    exam = await get_exam_by_id(exam_id, session=session)
    if not exam:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Exam not found"
        )

    # Authorize caller to manage this exam
    if current_user.role != Role.ADMIN:
        if not await can_manage_exam(current_user, exam, session):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access analytics for this exam",
            )

    # 1. Workload counts using Phase A logic
    workload_data = await get_exam_grading_summary(exam_id, session)
    workload = ExamGradingWorkloadSummary(
        totalSubjectiveAnswers=workload_data.get("totalSubjectiveAnswers", 0),
        pendingSubjectiveCount=workload_data.get("pending", 0),
        aiSuggestionsReadyCount=workload_data.get("aiSuggestionsReady", 0),
        teacherGradedSubjectiveCount=workload_data.get("teacherGraded", 0),
    )

    # 2. Fetch all student attempts for this exam with deterministic tie-break ordering
    stmt = (
        select(StudentExam)
        .where(
            StudentExam.examId == exam_id,
            StudentExam.status.in_(FINISHED_ATTEMPT_STATUSES),
        )
        .options(selectinload(StudentExam.student).selectinload(Student.user))
        .order_by(StudentExam.marksObtained.desc(), StudentExam.id.asc())
    )
    results = (await session.execute(stmt)).scalars().all()
    pending_ids = await attempts_with_pending_grading(
        session, [se.id for se in results]
    )

    max_marks = exam.maxMarks if exam.maxMarks > 0 else 1
    all_items: list[ExamScoreboardItem] = []
    all_percentages: list[float] = []
    graded_count = 0
    pending_count = 0

    for i, se in enumerate(results):
        student = se.student
        user = student.user if student else None
        student_name = user.name if user else "Unknown"
        roll_no = student.rollNo if student else ""
        pct = round((se.marksObtained / max_marks) * 100.0, 2)
        all_percentages.append(pct)

        if is_final(se.status, se.id, pending_ids):
            graded_count += 1
        elif is_pending_grading(se.status, se.id, pending_ids):
            pending_count += 1

        item = ExamScoreboardItem(
            rank=i + 1,
            attemptId=se.id,
            studentId=student.id if student else "",
            studentName=student_name,
            rollNo=roll_no,
            marksObtained=se.marksObtained,
            maxMarks=exam.maxMarks,
            percentage=pct,
            status=(
                se.status.value if hasattr(se.status, "value") else str(se.status)
            ),
            startedAt=se.startedAt,
            submittedAt=se.submittedAt,
        )
        all_items.append(item)

    # Compute overarching statistics before applying pagination/filters
    total_attempts = len(all_items)
    avg_pct = (
        round(sum(all_percentages) / len(all_percentages), 2)
        if all_percentages
        else 0.0
    )
    high_pct = max(all_percentages) if all_percentages else 0.0
    low_pct = min(all_percentages) if all_percentages else 0.0
    passed_count = sum(
        1 for p in all_percentages if p >= PASSING_PERCENTAGE_THRESHOLD
    )
    pass_rate = (
        round((passed_count / len(all_percentages)) * 100.0, 2)
        if all_percentages
        else 0.0
    )

    # 3. Apply filters to leaderboard
    filtered_items = all_items

    if search and search.strip():
        q = search.strip().lower()
        filtered_items = [
            it
            for it in filtered_items
            if q in it.studentName.lower() or q in it.rollNo.lower()
        ]

    if bracket == PerformanceBracket.PASSED:
        filtered_items = [
            it
            for it in filtered_items
            if it.percentage >= PASSING_PERCENTAGE_THRESHOLD
        ]
    elif bracket == PerformanceBracket.FAILED:
        filtered_items = [
            it
            for it in filtered_items
            if it.percentage < PASSING_PERCENTAGE_THRESHOLD
        ]
    elif bracket == PerformanceBracket.DISTINCTION:
        filtered_items = [
            it
            for it in filtered_items
            if it.percentage >= DISTINCTION_PERCENTAGE_THRESHOLD
        ]

    if min_percentage is not None:
        filtered_items = [
            it for it in filtered_items if it.percentage >= min_percentage
        ]
    if max_percentage is not None:
        filtered_items = [
            it for it in filtered_items if it.percentage <= max_percentage
        ]

    # 4. Safe sorting
    reverse = sort_order == SortOrder.DESC
    if sort_by == AnalyticsSortBy.SCORE or sort_by == AnalyticsSortBy.PERCENTAGE:
        filtered_items.sort(
            key=lambda x: (x.marksObtained, -x.rank), reverse=reverse
        )
    elif sort_by == AnalyticsSortBy.NAME:
        filtered_items.sort(key=lambda x: x.studentName.lower(), reverse=reverse)
    elif sort_by == AnalyticsSortBy.ROLL_NO:
        filtered_items.sort(key=lambda x: x.rollNo, reverse=reverse)
    elif sort_by == AnalyticsSortBy.SUBMITTED_AT:
        filtered_items.sort(
            key=lambda x: x.submittedAt or datetime.min, reverse=reverse
        )
    else:
        # Default RANK
        filtered_items.sort(key=lambda x: x.rank, reverse=reverse)

    total_filtered_count = len(filtered_items)
    paginated_items = filtered_items[offset : offset + limit]

    sub_val = (
        exam.subject.value
        if exam.subject and hasattr(exam.subject, "value")
        else (str(exam.subject) if exam.subject else "General")
    )

    return ExamAnalyticsDetailResponse(
        examId=exam.id,
        examTitle=exam.name,
        examCode=exam.examCode,
        subject=sub_val,
        maxMarks=exam.maxMarks,
        totalAttempts=total_attempts,
        gradedAttempts=graded_count,
        pendingGradingAttempts=pending_count,
        averagePercentage=avg_pct,
        highestPercentage=high_pct,
        lowestPercentage=low_pct,
        passRate=pass_rate,
        workload=workload,
        leaderboard=paginated_items,
        totalCount=total_filtered_count,
        limit=limit,
        offset=offset,
    )
