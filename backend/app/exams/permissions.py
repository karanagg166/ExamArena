from typing import Any

from app.core import authz
from app.exams.schemas import ExamResponse
from app.users.schemas import UserResponse


async def can_manage_exam(
    current_user: UserResponse,
    exam: Any,
    session: Any = None,
) -> bool:
    """Return whether a user may view solutions or mutate an exam.

    Evaluates ``exam#manage`` in the ReBAC engine (platform admin, the owning
    teacher, or a principal of the owner's school), reading live assignments.
    """
    if exam is None or not getattr(exam, "id", None):
        return False
    return await authz.check("exam", exam.id, "manage", current_user.id, session)


def redact_exam_solutions(
    exam: Any,
    *,
    include_questions: bool,
    reveal_solutions: bool = False,
) -> ExamResponse:
    """Create a student-safe/public-safe exam payload without answer keys."""
    source = (
        exam if isinstance(exam, ExamResponse) else ExamResponse.model_validate(exam)
    )
    redacted = source.model_copy(deep=True)
    # Lists that never loaded questions (questions=None) bring their own count.
    if redacted.questions is not None or redacted.questionCount is None:
        redacted.questionCount = len(redacted.questions or [])
    redacted.accessPassword = None

    if not include_questions:
        redacted.questions = []
        return redacted

    if not reveal_solutions:
        for question in redacted.questions or []:
            question.explanation = None
            question.referenceAnswer = None
            question.gradingRubric = None
            for option in question.options or []:
                option.isCorrect = False
    return redacted
