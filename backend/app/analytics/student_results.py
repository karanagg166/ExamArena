"""A student's result history as seen by their teacher (or themselves)."""

from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analytics.access import (
    managed_exam_ids,
    verify_student_access,
)
from app.analytics.constants import (
    DEFAULT_PAGE_SIZE,
    FINISHED_ATTEMPT_STATUSES,
    MAX_PAGE_SIZE,
    PASSING_PERCENTAGE_THRESHOLD,
)
from app.analytics.schemas import (
    StudentPerformanceSummary,
    StudentResultHistoryItem,
    StudentResultsResponse,
)
from app.attempts.completion import (
    attempts_with_pending_grading,
    is_final,
)
from app.core.models import (
    Exam,
    Role,
    Student,
    StudentExam,
    Subject,
)
from app.students.crud import get_student_by_id
from app.users.schemas import UserResponse


async def get_student_results_for_teacher(
    student_id: str,
    current_user: UserResponse,
    session: AsyncSession,
    subject: Subject | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = DEFAULT_PAGE_SIZE,
    offset: int = 0,
) -> StudentResultsResponse:
    """Retrieves authorized student performance summary and paginated exam result history."""
    limit = min(max(1, limit), MAX_PAGE_SIZE)
    offset = max(0, offset)

    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="dateFrom must be less than or equal to dateTo",
        )

    student = await get_student_by_id(student_id, session=session)
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Student not found"
        )

    # Check school/role authorization
    await verify_student_access(
        current_user, student, session
    )

    # Retrieve student attempts
    stmt = (
        select(StudentExam)
        .where(
            StudentExam.studentId == student_id,
            StudentExam.status.in_(FINISHED_ATTEMPT_STATUSES),
        )
        .options(
            selectinload(StudentExam.exam).selectinload(Exam.teacher),
            selectinload(StudentExam.student).selectinload(Student.schoolClass),
        )
        .order_by(StudentExam.submittedAt.desc(), StudentExam.id.asc())
    )

    if date_from:
        stmt = stmt.where(StudentExam.submittedAt >= date_from)
    if date_to:
        stmt = stmt.where(StudentExam.submittedAt <= date_to)

    attempts = (await session.execute(stmt)).scalars().all()
    managed = await managed_exam_ids(
        current_user, session, {att.examId for att in attempts}
    )

    # Scope exams to what caller may access
    filtered_attempts: list[StudentExam] = []
    for att in attempts:
        exam = att.exam
        if not exam:
            continue
        if subject and exam.subject != subject:
            continue

        if managed is not None and exam.id not in managed:
            continue

        filtered_attempts.append(att)

    finalized_percentages: list[float] = []
    pending_subjective_count = 0
    history_items: list[StudentResultHistoryItem] = []

    # Students must not learn scores before the teacher releases results.
    redact_unreleased = current_user.role == Role.STUDENT
    pending_ids = await attempts_with_pending_grading(
        session, [att.id for att in filtered_attempts]
    )
    for att in filtered_attempts:
        exam = att.exam
        max_m = exam.maxMarks if exam and exam.maxMarks > 0 else 1
        hidden = redact_unreleased and not exam.isResultsReleased
        pct = round((att.marksObtained / max_m) * 100.0, 2)
        final = is_final(att.status, att.id, pending_ids) and not hidden

        if final:
            finalized_percentages.append(pct)
        elif not hidden:
            pending_subjective_count += 1

        sub_val = (
            exam.subject.value
            if exam.subject and hasattr(exam.subject, "value")
            else (str(exam.subject) if exam.subject else "General")
        )

        history_items.append(
            StudentResultHistoryItem(
                attemptId=att.id,
                examId=exam.id,
                examTitle=exam.name,
                examCode=exam.examCode,
                subject=sub_val,
                date=att.submittedAt or att.startedAt,
                marksObtained=None if hidden else att.marksObtained,
                maxMarks=exam.maxMarks,
                percentage=None if hidden else pct,
                status=(
                    att.status.value
                    if hasattr(att.status, "value")
                    else str(att.status)
                ),
                isFinalized=final,
                isResultsReleased=bool(exam.isResultsReleased),
                classId=student.classId,
                className=student.className,
            )
        )

    # Performance summary on finalized attempts only
    total_exams = len(filtered_attempts)
    passed_count = sum(
        1 for p in finalized_percentages if p >= PASSING_PERCENTAGE_THRESHOLD
    )
    failed_count = sum(
        1 for p in finalized_percentages if p < PASSING_PERCENTAGE_THRESHOLD
    )
    avg_pct = (
        round(sum(finalized_percentages) / len(finalized_percentages), 2)
        if finalized_percentages
        else 0.0
    )
    high_pct = max(finalized_percentages) if finalized_percentages else 0.0
    low_pct = min(finalized_percentages) if finalized_percentages else 0.0

    user_name = student.user.name if student.user else "Student"

    summary = StudentPerformanceSummary(
        studentId=student.id,
        studentName=user_name,
        rollNo=student.rollNo,
        totalExams=total_exams,
        averagePercentage=avg_pct,
        highestPercentage=high_pct,
        lowestPercentage=low_pct,
        passed=passed_count,
        failed=failed_count,
        pendingSubjectiveGradingExams=pending_subjective_count,
    )

    total_count = len(history_items)
    paginated_history = history_items[offset : offset + limit]

    return StudentResultsResponse(
        summary=summary,
        history=paginated_history,
        limit=limit,
        offset=offset,
        totalCount=total_count,
    )
