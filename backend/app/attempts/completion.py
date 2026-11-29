"""Shared completion semantics for finished exam attempts.

An attempt is *finished* once the student submits it or the deadline closes it
(EXPIRED attempts are scored from saved drafts and remain gradable). A finished
attempt is *final* when no answer is still awaiting grading; otherwise it is
*pending grading*. Analytics, result pages and exports must agree on this.
"""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import GradingStatus, StudentExamAnswer, StudentExamStatus
from app.grading.crud import GRADABLE_ATTEMPT_STATUSES

FINISHED_ATTEMPT_STATUSES = GRADABLE_ATTEMPT_STATUSES


async def attempts_with_pending_grading(
    session: AsyncSession, attempt_ids: Iterable[str]
) -> set[str]:
    """Return the attempt ids that still have at least one PENDING answer."""
    ids = list(dict.fromkeys(attempt_ids))
    if not ids:
        return set()
    rows = await session.scalars(
        select(StudentExamAnswer.studentExamId)
        .where(
            StudentExamAnswer.studentExamId.in_(ids),
            StudentExamAnswer.gradingStatus == GradingStatus.PENDING,
        )
        .distinct()
    )
    return set(rows.all())


def is_finished(status: StudentExamStatus) -> bool:
    return status in FINISHED_ATTEMPT_STATUSES


def is_final(status: StudentExamStatus, attempt_id: str, pending_ids: set[str]) -> bool:
    """GRADED, or EXPIRED with nothing left to grade."""
    if status == StudentExamStatus.GRADED:
        return True
    return status == StudentExamStatus.EXPIRED and attempt_id not in pending_ids


def is_pending_grading(
    status: StudentExamStatus, attempt_id: str, pending_ids: set[str]
) -> bool:
    """SUBMITTED, or EXPIRED with subjective answers still awaiting grading."""
    if status == StudentExamStatus.SUBMITTED:
        return True
    return status == StudentExamStatus.EXPIRED and attempt_id in pending_ids
