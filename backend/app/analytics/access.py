"""Who may see which analytics: class, student and exam scopes."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import authz
from app.core.models import (
    Role,
    Student,
    Teacher,
)
from app.core.school_access import require_staff_class
from app.teachers.crud import get_teacher_by_user_id
from app.users.schemas import UserResponse


async def managed_exam_ids(
    current_user: UserResponse, session: AsyncSession, exam_ids: set[str]
) -> set[str] | None:
    """Teachers only see exams they manage: one batched ``exam#manage`` check.

    Returns None for other roles (their scope is enforced elsewhere).
    """
    if current_user.role != Role.TEACHER:
        return None
    return await authz.authorizer(session).check_bulk(
        "exam", exam_ids, "manage", authz.user(current_user.id)
    )


async def verify_class_access(
    current_user: UserResponse,
    school_class: Any,
    session: AsyncSession,
) -> Teacher | None:
    """Validates that current user is authorized to view analytics for this class."""
    await require_staff_class(
        current_user, school_class.schoolId, school_class.id, session
    )
    return await get_teacher_by_user_id(current_user.id, session=session)


async def verify_student_access(
    current_user: UserResponse,
    student: Student,
    session: AsyncSession,
) -> Teacher | None:
    """Validates that current user is authorized to view student history and analytics."""
    if current_user.role == Role.STUDENT:
        if student.userId != current_user.id:
            raise HTTPException(403, "Students can only view their own results.")
        return None
    await require_staff_class(
        current_user, student.schoolId, student.classId, session
    )
    return await get_teacher_by_user_id(current_user.id, session=session)
