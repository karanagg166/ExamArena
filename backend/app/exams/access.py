"""Read-visibility rules for exam metadata (not solutions)."""

from typing import Any

from app.core import authz
from app.exams.schemas import ExamResponse
from app.users.schemas import UserResponse


async def can_view_exam_metadata(
    current_user: UserResponse, exam: ExamResponse, session: Any = None
) -> bool:
    """Managers always; other users only for published exams of their own school.

    Evaluates ``exam#view_metadata``: ``manage`` plus staff/students of the
    owner's school while published (students also see published exams whose
    owner has no school).
    """
    if exam is None or not getattr(exam, "id", None):
        return False
    return await authz.check("exam", exam.id, "view_metadata", current_user.id, session)
