"""Persist authenticated proctoring signals with an attempt-scoped transaction."""

from fastapi import HTTPException
from sqlalchemy import select

from app.attempts.schemas import ProctoringViolationRequest
from app.audit.actions import AuditAction, AuditResourceType
from app.audit.service import record_audit_event
from app.core.database import get_session
from app.core.models import AuditLog, StudentExam, StudentExamStatus

LEGACY_VIOLATIONS = {
    "Switched tab or minimized window": "TAB_SWITCH",
    "Exited fullscreen": "FULLSCREEN_EXIT",
    "Window lost focus": "WINDOW_BLUR",
    "Attempted to open DevTools": "DEVTOOLS",
}
MAX_RECORDED_WARNINGS = 100


async def record_violation(
    attempt_id: str, actor_id: str, payload: ProctoringViolationRequest
) -> int:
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
                return attempt.warningCount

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
        await session.commit()
        return attempt.warningCount
