"""Teacher dashboard overview: totals across the classes a teacher teaches."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analytics.constants import (
    FINISHED_ATTEMPT_STATUSES,
)
from app.analytics.schemas import (
    TeacherResultsOverviewResponse,
)
from app.attempts.completion import (
    attempts_with_pending_grading,
)
from app.core.models import (
    Exam,
    Role,
    SchoolClass,
    StudentExam,
    StudentExamStatus,
    Teacher,
    TeacherClass,
)
from app.core.school_access import resolve_staff_access
from app.teachers.crud import get_teacher_by_user_id
from app.users.schemas import UserResponse


async def get_teacher_overview(
    current_user: UserResponse,
    session: AsyncSession,
) -> TeacherResultsOverviewResponse:
    """Computes aggregate analytics overview for the authenticated teacher or principal."""
    teacher: Teacher | None = None
    if current_user.role != Role.ADMIN:
        teacher = await get_teacher_by_user_id(current_user.id, session=session)
        if not teacher:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Teacher profile not found for current user",
            )

    # 1. Scope exams by permissions
    exam_stmt = select(Exam.id)
    if current_user.role == Role.TEACHER and teacher:
        exam_stmt = exam_stmt.where(Exam.teacherId == teacher.id)
    elif current_user.role == Role.PRINCIPAL and teacher:
        # Live principal authority (ownership or principal linkage), never
        # just a stale teacher.schoolId.
        principal_school_id = (
            await resolve_staff_access(current_user, session)
        ).school_id
        exam_stmt = exam_stmt.join(Teacher, Exam.teacherId == Teacher.id).where(
            Teacher.schoolId == principal_school_id
        )
    # ADMIN: no filter on exams

    exam_ids_result = await session.execute(exam_stmt)
    scoped_exam_ids = [row[0] for row in exam_ids_result.all()]
    total_exams = len(scoped_exam_ids)

    # 2. Scope classes
    class_stmt = select(func.count(func.distinct(SchoolClass.id)))
    if current_user.role == Role.TEACHER and teacher:
        # Classes in teacher's school where teacher is primary teacher or assigned via TeacherClass
        class_stmt = class_stmt.outerjoin(
            TeacherClass, SchoolClass.id == TeacherClass.classId
        ).where(
            SchoolClass.schoolId == teacher.schoolId,
            (SchoolClass.teacherId == teacher.id)
            | (TeacherClass.teacherId == teacher.id),
        )
    elif current_user.role == Role.PRINCIPAL and teacher:
        class_stmt = class_stmt.where(SchoolClass.schoolId == principal_school_id)
    # ADMIN: all classes

    classes_count = (await session.execute(class_stmt)).scalar_one() or 0

    if not scoped_exam_ids:
        return TeacherResultsOverviewResponse(
            totalExams=0,
            totalAttempts=0,
            gradedAttempts=0,
            pendingGradingAttempts=0,
            averagePercentage=0.0,
            classes=int(classes_count),
        )

    # 3. Query attempt aggregations scoped strictly to authorized exams
    attempt_stmt = (
        select(
            func.count(StudentExam.id).label("total_attempts"),
            func.count(
                case(
                    (
                        StudentExam.status == StudentExamStatus.GRADED,
                        StudentExam.id,
                    ),
                    else_=None,
                )
            ).label("graded_attempts"),
            func.count(
                case(
                    (
                        StudentExam.status == StudentExamStatus.SUBMITTED,
                        StudentExam.id,
                    ),
                    else_=None,
                )
            ).label("pending_grading"),
            func.avg(
                case(
                    (
                        Exam.maxMarks > 0,
                        (StudentExam.marksObtained / Exam.maxMarks) * 100.0,
                    ),
                    else_=0.0,
                )
            ).label("avg_percentage"),
        )
        .join(Exam, StudentExam.examId == Exam.id)
        .where(
            StudentExam.examId.in_(scoped_exam_ids),
            StudentExam.status.in_(FINISHED_ATTEMPT_STATUSES),
        )
    )

    row = (await session.execute(attempt_stmt)).one()
    avg_pct = round(float(row.avg_percentage or 0.0), 2)

    # EXPIRED attempts are final unless subjective answers await grading.
    expired_ids = (
        await session.scalars(
            select(StudentExam.id).where(
                StudentExam.examId.in_(scoped_exam_ids),
                StudentExam.status == StudentExamStatus.EXPIRED,
            )
        )
    ).all()
    expired_pending = len(
        await attempts_with_pending_grading(session, expired_ids)
    )
    expired_final = len(expired_ids) - expired_pending

    return TeacherResultsOverviewResponse(
        totalExams=total_exams,
        totalAttempts=int(row.total_attempts or 0),
        gradedAttempts=int(row.graded_attempts or 0) + expired_final,
        pendingGradingAttempts=int(row.pending_grading or 0) + expired_pending,
        averagePercentage=avg_pct,
        classes=int(classes_count),
    )
