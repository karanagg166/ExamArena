"""Authorization helpers composed from the same primitives the REST routers use."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

import app.exams.crud as exam_crud
from app.core.models import Role
from app.core.rbac import enforce_rbac_permission
from app.exams.permissions import can_manage_exam
from app.teachers.crud import get_teacher_by_user_id
from app.users.schemas import UserResponse


async def require_exam_manager(
    user: UserResponse, exam_id: str, session: AsyncSession | None, *, rbac: tuple[str, str] = ("questions", "create")
) -> tuple[Any, Any]:
    """Same checks as ``questions.router._require_exam_manager``; returns (exam, teacher)."""
    enforce_rbac_permission(user.role, rbac[0], rbac[1], "Only teachers can manage this exam")
    teacher = None
    if user.role != Role.ADMIN:
        teacher = await get_teacher_by_user_id(user.id)
        if not teacher:
            raise HTTPException(status_code=403, detail="Teacher profile not found")
    exam = await exam_crud.get_exam_by_id(exam_id, session=session)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    if not await can_manage_exam(user, exam, session):
        raise HTTPException(status_code=403, detail="Not authorized to manage this exam")
    return exam, teacher
