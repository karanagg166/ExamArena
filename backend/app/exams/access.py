"""Read-visibility rules for exam metadata (not solutions)."""

from app.core.models import Role
from app.exams.permissions import can_manage_exam
from app.exams.schemas import ExamResponse
from app.students.crud import get_student_by_user_id
from app.teachers.crud import get_teacher_by_user_id
from app.users.schemas import UserResponse


async def can_view_exam_metadata(current_user: UserResponse, exam: ExamResponse) -> bool:
    """Managers always; other users only for published exams of their own school."""
    if current_user.role == Role.ADMIN:
        return True
    exam_school_id = exam.teacher.schoolId if exam.teacher else None
    if current_user.role == Role.STUDENT:
        student = await get_student_by_user_id(current_user.id)
        return bool(
            student
            and exam.isPublished
            and (exam_school_id is None or student.schoolId == exam_school_id)
        )
    teacher = await get_teacher_by_user_id(current_user.id)
    if can_manage_exam(current_user, teacher, exam):
        return True
    return bool(
        teacher
        and exam.isPublished
        and teacher.schoolId
        and teacher.schoolId == exam_school_id
    )
