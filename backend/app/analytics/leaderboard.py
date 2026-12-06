"""Class leaderboard: ranked student averages over finished attempts."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analytics.access import (
    managed_exam_ids,
    verify_class_access,
)
from app.analytics.constants import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    PASSING_PERCENTAGE_THRESHOLD,
)
from app.analytics.schemas import (
    ClassLeaderboardEntry,
    ClassLeaderboardResponse,
)
from app.attempts.completion import (
    attempts_with_pending_grading,
    is_final,
    is_finished,
)
from app.core.models import (
    Student,
    StudentExam,
)
from app.school_class.crud import get_school_class_by_id
from app.users.schemas import UserResponse


async def get_class_leaderboard(
    class_id: str,
    current_user: UserResponse,
    session: AsyncSession,
    search: str | None = None,
    min_percentage: float | None = None,
    max_percentage: float | None = None,
    limit: int = DEFAULT_PAGE_SIZE,
    offset: int = 0,
) -> ClassLeaderboardResponse:
    """Computes class-wide leaderboard aggregating normalized percentages across finalized exams."""
    limit = min(max(1, limit), MAX_PAGE_SIZE)
    offset = max(0, offset)

    school_class = await get_school_class_by_id(class_id, session=session)
    if not school_class:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Class not found"
        )

    await verify_class_access(current_user, school_class, session)

    student_stmt = (
        select(Student)
        .where(Student.classId == class_id)
        .options(
            selectinload(Student.user),
            selectinload(Student.studentExams).selectinload(StudentExam.exam),
        )
    )
    students = (await session.execute(student_stmt)).scalars().all()

    managed = await managed_exam_ids(
        current_user,
        session,
        {se.examId for st in students for se in (st.studentExams or [])},
    )

    raw_entries: list[dict[str, Any]] = []
    pending_ids = await attempts_with_pending_grading(
        session,
        [se.id for st in students for se in (st.studentExams or [])],
    )

    for st in students:
        user = st.user
        student_name = user.name if user else "Unknown Student"
        roll_no = st.rollNo or ""

        # Search filter
        if search:
            s_lower = search.strip().lower()
            if (
                s_lower not in student_name.lower()
                and s_lower not in roll_no.lower()
            ):
                continue

        # Compute normalized percentage across finalized exams
        finalized_percentages: list[float] = []
        exams_attempted_count = 0
        passed_count = 0

        for se in st.studentExams or []:
            exam = se.exam
            if not exam or not is_finished(se.status):
                continue
            # If teacher, verify exam can be managed by this teacher
            if managed is not None and exam.id not in managed:
                continue

            exams_attempted_count += 1

            # Only final attempts (GRADED, or EXPIRED with nothing left to
            # grade) count towards the official performance ranking.
            if is_final(se.status, se.id, pending_ids):
                max_m = exam.maxMarks if exam.maxMarks > 0 else 1
                pct = round((se.marksObtained / max_m) * 100.0, 2)
                finalized_percentages.append(pct)
                if pct >= PASSING_PERCENTAGE_THRESHOLD:
                    passed_count += 1

        avg_percentage = (
            round(sum(finalized_percentages) / len(finalized_percentages), 2)
            if finalized_percentages
            else 0.0
        )

        # Filtering on min / max percentage
        if min_percentage is not None and avg_percentage < min_percentage:
            continue
        if max_percentage is not None and avg_percentage > max_percentage:
            continue

        raw_entries.append(
            {
                "studentId": st.id,
                "studentName": student_name,
                "rollNo": roll_no,
                "examsAttempted": exams_attempted_count,
                "finalizedExamsCount": len(finalized_percentages),
                "averagePercentage": avg_percentage,
                "passedExamsCount": passed_count,
            }
        )

    # Deterministic sorting: averagePercentage desc, rollNo asc, studentName asc
    raw_entries.sort(
        key=lambda item: (
            -item["averagePercentage"],
            item["rollNo"],
            item["studentName"].lower(),
        )
    )

    total_students = len(raw_entries)
    paginated = raw_entries[offset : offset + limit]

    leaderboard: list[ClassLeaderboardEntry] = []
    for idx, entry in enumerate(paginated):
        rank = offset + idx + 1
        leaderboard.append(
            ClassLeaderboardEntry(
                rank=rank,
                studentId=entry["studentId"],
                studentName=entry["studentName"],
                rollNo=entry["rollNo"],
                examsAttempted=entry["examsAttempted"],
                finalizedExamsCount=entry["finalizedExamsCount"],
                averagePercentage=entry["averagePercentage"],
                passedExamsCount=entry["passedExamsCount"],
            )
        )

    return ClassLeaderboardResponse(
        classId=class_id,
        className=school_class.name,
        totalStudents=total_students,
        leaderboard=leaderboard,
        limit=limit,
        offset=offset,
    )
