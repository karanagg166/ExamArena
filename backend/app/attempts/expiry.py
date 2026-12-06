"""Attempt deadlines and closing overdue attempts.

An attempt may be answered until ``startedAt + duration`` plus a short network
grace. Past that it is closed as EXPIRED and scored from its saved drafts.
Closing used to happen only when the student's own client called back (draft
save or submit), so an attempt whose browser was simply closed stayed
IN_PROGRESS forever: it was invisible to grading, analytics and the release
gate, and kept a live view of the paper. ``expire_overdue_attempts`` closes
those lazily from the staff-side reads that depend on them.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.models import (
    Exam,
    Question,
    StudentExam,
    StudentExamAnswer,
    StudentExamStatus,
)

SUBMISSION_GRACE = timedelta(minutes=1)

# Everything the auto-grader reads: questions with options and sections, and
# the attempt's answers with their selected options.
ATTEMPT_GRADING_OPTIONS = (
    selectinload(StudentExam.exam)
    .selectinload(Exam.questions)
    .selectinload(Question.options),
    selectinload(StudentExam.exam)
    .selectinload(Exam.questions)
    .selectinload(Question.examSection),
    selectinload(StudentExam.exam).selectinload(Exam.sections),
    selectinload(StudentExam.answers).selectinload(StudentExamAnswer.selectedOptions),
)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def attempt_deadline(attempt: StudentExam, exam: Exam | None) -> datetime | None:
    """Last moment (grace included) the attempt may still change, or None if untimed."""
    duration = getattr(exam, "duration", None) if exam else None
    started_at = getattr(attempt, "startedAt", None)
    if (
        not isinstance(duration, int | float)
        or duration <= 0
        or not isinstance(started_at, datetime)
    ):
        return None
    return _aware(started_at) + timedelta(minutes=float(duration)) + SUBMISSION_GRACE


def is_past_deadline(attempt: StudentExam, exam: Exam | None, now: datetime) -> bool:
    deadline = attempt_deadline(attempt, exam)
    return deadline is not None and now > deadline


def close_as_expired(attempt: StudentExam, now: datetime) -> None:
    """Score saved drafts and mark the attempt EXPIRED (caller commits)."""
    from app.attempts.crud import _auto_grade_answers

    total, _ = _auto_grade_answers(attempt)
    attempt.marksObtained = max(0.0, round(total, 2))
    attempt.submittedAt = attempt.submittedAt or now
    attempt.status = StudentExamStatus.EXPIRED


async def expire_overdue_attempts(session: AsyncSession, exam_id: str) -> int:
    """Close every IN_PROGRESS attempt of ``exam_id`` whose deadline has passed.

    Rows another request holds (a student submitting right now) are skipped;
    that request settles them itself. Returns how many attempts were closed.
    """
    rows = await session.execute(
        select(StudentExam)
        .where(
            StudentExam.examId == exam_id,
            StudentExam.status == StudentExamStatus.IN_PROGRESS,
        )
        .with_for_update(skip_locked=True)
        .options(*ATTEMPT_GRADING_OPTIONS)
    )
    now = datetime.now(UTC)
    closed = 0
    for attempt in rows.scalars().all():
        if is_past_deadline(attempt, attempt.exam, now):
            close_as_expired(attempt, now)
            closed += 1
    await session.commit()
    return closed


async def close_overdue_attempts(exam_id: str) -> int:
    """``expire_overdue_attempts`` in its own session, for route handlers."""
    import app.core.database as db

    async with db.get_session() as session:
        return await expire_overdue_attempts(session, exam_id)
