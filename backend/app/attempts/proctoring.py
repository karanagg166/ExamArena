"""Persist authenticated proctoring signals with an attempt-scoped transaction."""

import os
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.attempts.schemas import ProctoringViolationRequest
from app.audit.actions import AuditAction, AuditResourceType
from app.audit.service import record_audit_event
from app.core.database import get_session
from app.core.models import (
    AuditLog,
    Exam,
    Question,
    StudentExam,
    StudentExamAnswer,
    StudentExamStatus,
)

LEGACY_VIOLATIONS = {
    "Switched tab or minimized window": "TAB_SWITCH",
    "Exited fullscreen": "FULLSCREEN_EXIT",
    "Window lost focus": "WINDOW_BLUR",
    "Attempted to open DevTools": "DEVTOOLS",
}
MAX_RECORDED_WARNINGS = 100
# Matches the client lockdown policy (MAX_PROCTORING_WARNINGS). Enforced here
# too, so a modified client cannot keep an attempt open past the limit.
AUTO_SUBMIT_WARNING_LIMIT = max(1, int(os.getenv("PROCTORING_AUTO_SUBMIT_WARNINGS", "3")))


@dataclass(frozen=True)
class ViolationResult:
    warning_count: int
    auto_submitted: bool = False


async def _close_attempt_for_violations(session: AsyncSession, attempt: StudentExam) -> None:
    """Score saved drafts and submit, exactly like an explicit submission."""
    from app.attempts.crud import _auto_grade_answers

    loaded = (
        await session.execute(
            select(StudentExam)
            .where(StudentExam.id == attempt.id)
            .options(
                selectinload(StudentExam.exam)
                .selectinload(Exam.questions)
                .selectinload(Question.options),
                selectinload(StudentExam.exam)
                .selectinload(Exam.questions)
                .selectinload(Question.examSection),
                selectinload(StudentExam.exam).selectinload(Exam.sections),
                selectinload(StudentExam.answers).selectinload(
                    StudentExamAnswer.selectedOptions
                ),
            )
        )
    ).scalar_one()
    total, has_pending = _auto_grade_answers(loaded)
    loaded.marksObtained = max(0.0, round(total, 2))
    loaded.submittedAt = datetime.now(UTC)
    loaded.status = StudentExamStatus.SUBMITTED if has_pending else StudentExamStatus.GRADED


async def record_violation(
    attempt_id: str,
    actor_id: str,
    payload: ProctoringViolationRequest,
    *,
    enforce_auto_submit: bool = False,
) -> ViolationResult:
    """Count a signal; a student's own lockdown report at the limit submits the attempt.

    Staff-reported signals are counted but never close the attempt themselves.
    """
    async with get_session() as session:
        stmt = select(StudentExam).where(StudentExam.id == attempt_id).with_for_update()
        attempt = (await session.execute(stmt)).scalar_one_or_none()
        if attempt is None:
            raise HTTPException(status_code=404, detail="Attempt not found")

        event_id = str(payload.eventId) if payload.eventId else None
        if event_id:
            duplicate = select(AuditLog.id).where(
                AuditLog.action == AuditAction.PROCTORING_VIOLATION.value,
                AuditLog.resourceId == attempt.id,
                AuditLog.actorId == actor_id,
                AuditLog.metadata_["eventId"].as_string() == event_id,
            ).limit(1)
            if (await session.execute(duplicate)).scalar_one_or_none() is not None:
                return ViolationResult(attempt.warningCount)

        if attempt.status != StudentExamStatus.IN_PROGRESS:
            raise HTTPException(status_code=409, detail="Only active attempts accept proctoring reports")
        if attempt.warningCount >= MAX_RECORDED_WARNINGS:
            raise HTTPException(status_code=429, detail="Attempt warning limit reached")

        attempt.warningCount += 1
        await record_audit_event(
            action=AuditAction.PROCTORING_VIOLATION,
            resource_type=AuditResourceType.PROCTORING,
            resource_id=attempt.id,
            actor_id=actor_id,
            metadata={
                "examId": attempt.examId,
                "studentId": attempt.studentId,
                "violationType": LEGACY_VIOLATIONS.get(payload.violationType, payload.violationType),
                "eventId": event_id,
                "warningCount": attempt.warningCount,
            },
            session=session,
        )
        auto_submitted = (
            enforce_auto_submit and attempt.warningCount >= AUTO_SUBMIT_WARNING_LIMIT
        )
        if auto_submitted:
            await _close_attempt_for_violations(session, attempt)
        await session.commit()
        return ViolationResult(attempt.warningCount, auto_submitted)
