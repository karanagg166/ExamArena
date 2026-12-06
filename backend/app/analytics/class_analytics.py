"""Per-class performance summary and exam breakdown."""

from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analytics.access import (
    managed_exam_ids,
    verify_class_access,
)
from app.analytics.constants import (
    FINISHED_ATTEMPT_STATUSES,
    PASSING_PERCENTAGE_THRESHOLD,
)
from app.analytics.schemas import (
    ClassAnalyticsSummary,
    ClassExamPerformanceItem,
    ClassResultsResponse,
)
from app.attempts.completion import (
    attempts_with_pending_grading,
    is_final,
)
from app.core.models import (
    Exam,
    Student,
    StudentExam,
    Subject,
)
from app.grading.crud import get_exam_grading_summaries
from app.school_class.crud import get_school_class_by_id
from app.users.schemas import UserResponse


async def get_class_analytics(
    class_id: str,
    current_user: UserResponse,
    session: AsyncSession,
    subject: Subject | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> ClassResultsResponse:
    """Calculates comprehensive performance breakdown and exam analytics for a school class."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="dateFrom must be less than or equal to dateTo",
        )

    school_class = await get_school_class_by_id(class_id, session=session)
    if not school_class:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Class not found"
        )

    # Verify access & cross-school isolation
    await verify_class_access(current_user, school_class, session)

    # 1. Fetch students in the class
    student_stmt = (
        select(Student)
        .where(Student.classId == class_id)
        .options(selectinload(Student.user))
        .order_by(Student.rollNo.asc())
    )
    students = (await session.execute(student_stmt)).scalars().all()
    student_ids = [s.id for s in students]
    total_students = len(students)

    if not student_ids:
        return ClassResultsResponse(
            summary=ClassAnalyticsSummary(
                classId=class_id,
                className=school_class.name,
                year=school_class.year,
                section=school_class.section,
                totalStudents=0,
                totalExams=0,
                totalAttempts=0,
                gradedAttempts=0,
                pendingGradingAttempts=0,
                classAveragePercentage=0.0,
                highestPercentage=0.0,
                lowestPercentage=0.0,
                passRate=0.0,
                gradingCompletionRate=0.0,
            ),
            exams=[],
        )

    # 2. Build attempts query for enrolled students
    attempts_stmt = (
        select(StudentExam)
        .where(
            StudentExam.studentId.in_(student_ids),
            StudentExam.status.in_(FINISHED_ATTEMPT_STATUSES),
        )
        .options(
            selectinload(StudentExam.exam).selectinload(Exam.teacher),
            selectinload(StudentExam.student).selectinload(Student.user),
        )
    )

    if date_from:
        attempts_stmt = attempts_stmt.where(StudentExam.submittedAt >= date_from)
    if date_to:
        attempts_stmt = attempts_stmt.where(StudentExam.submittedAt <= date_to)

    attempts = (await session.execute(attempts_stmt)).scalars().all()

    # Teacher authorization filtering: ensure teacher only sees exams they can manage
    managed = await managed_exam_ids(
        current_user, session, {att.examId for att in attempts}
    )

    authorized_attempts: list[StudentExam] = []
    for att in attempts:
        exam = att.exam
        if not exam:
            continue
        if subject and exam.subject != subject:
            continue
        # Check exam management permission if teacher
        if managed is not None and exam.id not in managed:
            continue
        authorized_attempts.append(att)

    # Group by exam
    exams_map: dict[str, list[StudentExam]] = {}
    for att in authorized_attempts:
        exams_map.setdefault(att.examId, []).append(att)

    exam_performance_list: list[ClassExamPerformanceItem] = []
    all_percentages: list[float] = []

    # One grouped query instead of one per exam.
    workloads = await get_exam_grading_summaries(list(exams_map), session)

    for exam_id, exam_attempts in exams_map.items():
        exam = exam_attempts[0].exam
        max_m = exam.maxMarks if exam.maxMarks > 0 else 1
        attempt_percentages = [
            round((att.marksObtained / max_m) * 100.0, 2) for att in exam_attempts
        ]
        all_percentages.extend(attempt_percentages)

        passed_count = sum(
            1 for p in attempt_percentages if p >= PASSING_PERCENTAGE_THRESHOLD
        )
        avg_p = (
            round(sum(attempt_percentages) / len(attempt_percentages), 2)
            if attempt_percentages
            else 0.0
        )
        high_p = max(attempt_percentages) if attempt_percentages else 0.0
        low_p = min(attempt_percentages) if attempt_percentages else 0.0
        pass_rate = (
            round((passed_count / len(attempt_percentages)) * 100.0, 2)
            if attempt_percentages
            else 0.0
        )

        workload = workloads[exam_id]

        subject_val = (
            exam.subject.value
            if exam.subject and hasattr(exam.subject, "value")
            else (str(exam.subject) if exam.subject else "General")
        )

        exam_performance_list.append(
            ClassExamPerformanceItem(
                examId=exam.id,
                examTitle=exam.name,
                examCode=exam.examCode,
                subject=subject_val,
                maxMarks=exam.maxMarks,
                studentsAttempted=len(exam_attempts),
                averagePercentage=avg_p,
                highestPercentage=high_p,
                lowestPercentage=low_p,
                passRate=pass_rate,
                pendingSubjectiveCount=workload.get("pending", 0),
                aiSuggestionsReadyCount=workload.get("aiSuggestionsReady", 0),
                teacherGradedSubjectiveCount=workload.get("teacherGraded", 0),
                isResultsReleased=exam.isResultsReleased,
            )
        )

    total_attempts = len(authorized_attempts)
    pending_ids = await attempts_with_pending_grading(
        session, [att.id for att in authorized_attempts]
    )
    graded_count = sum(
        1
        for att in authorized_attempts
        if is_final(att.status, att.id, pending_ids)
    )
    pending_count = total_attempts - graded_count

    class_avg = (
        round(sum(all_percentages) / len(all_percentages), 2)
        if all_percentages
        else 0.0
    )
    highest_pct = max(all_percentages) if all_percentages else 0.0
    lowest_pct = min(all_percentages) if all_percentages else 0.0
    overall_passed = sum(
        1 for p in all_percentages if p >= PASSING_PERCENTAGE_THRESHOLD
    )
    overall_pass_rate = (
        round((overall_passed / len(all_percentages)) * 100.0, 2)
        if all_percentages
        else 0.0
    )
    completion_rate = (
        round((graded_count / total_attempts) * 100.0, 2)
        if total_attempts > 0
        else 0.0
    )

    # Sort exams by title for deterministic response
    exam_performance_list.sort(key=lambda x: x.examTitle.lower())

    summary = ClassAnalyticsSummary(
        classId=class_id,
        className=school_class.name,
        year=school_class.year,
        section=school_class.section,
        totalStudents=total_students,
        totalExams=len(exams_map),
        totalAttempts=total_attempts,
        gradedAttempts=graded_count,
        pendingGradingAttempts=pending_count,
        classAveragePercentage=class_avg,
        highestPercentage=highest_pct,
        lowestPercentage=lowest_pct,
        passRate=overall_pass_rate,
        gradingCompletionRate=completion_rate,
    )

    return ClassResultsResponse(summary=summary, exams=exam_performance_list)
