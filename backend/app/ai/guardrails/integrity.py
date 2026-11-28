"""Academic-integrity policy for student-facing agents.

A student gets no AI help while any of their attempts is in progress, never about an exam
whose results are unreleased, and never answer keys before release. These checks read
live database state on every request; nothing is trusted from the client.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Exam, Student, StudentExam, StudentExamStatus

ACTIVE_EXAM_REFUSAL = (
    "You have an exam in progress, so the study assistant is paused until you submit it. "
    "Good luck — you've got this!"
)
UNRELEASED_REFUSAL = (
    "I can only discuss exams after your teacher releases the results. "
    "Check back once results are published."
)
LIVE_CHEATING_REFUSAL = (
    "I can't help answer questions from an exam you are taking. I'm happy to help you "
    "study the topic after the exam."
)
_LIVE_EXAM = re.compile(
    r"\b(?:during|in|for)\s+(?:my|the|this)\s+(?:current|ongoing|live|active)\s+(?:exam|test|quiz)\b"
    r"|\b(?:i'?m|i\s+am)\s+(?:currently\s+)?(?:taking|writing|sitting|in)\s+(?:an?|the|my)\s+(?:exam|test|quiz)\b"
    r"|\bbefore\s+(?:the\s+)?(?:timer|time)\s+runs\s+out\b"
    r"|\b(?:exam|test|quiz)\s+(?:is\s+)?(?:still\s+)?(?:going\s+on|running|open)\s+(?:right\s+)?now\b"
    r"|\b(?:quick(?:ly)?|fast)\b[\s\S]{0,20}\banswers?\b[\s\S]{0,20}\b(?:exam|test|quiz)\b[\s\S]{0,15}\bnow\b",
    re.I,
)


@dataclass(frozen=True, slots=True)
class IntegrityDecision:
    allowed: bool
    reason: str = "OK"
    message: str = ""
    student_id: str | None = None


def mentions_live_exam(text: str) -> bool:
    return bool(_LIVE_EXAM.search(text or ""))


def exam_window_open(exam: Exam, now: datetime | None = None) -> bool:
    current = now or datetime.now(UTC)
    start = exam.scheduledAt if exam.scheduledAt.tzinfo else exam.scheduledAt.replace(tzinfo=UTC)
    return exam.isPublished and start <= current < start + timedelta(minutes=exam.duration or 0)


async def student_for_user(user_id: str, session: AsyncSession) -> Student | None:
    return await session.scalar(select(Student).where(Student.userId == user_id))


async def has_active_attempt(student_id: str, session: AsyncSession) -> bool:
    found = await session.scalar(
        select(StudentExam.id)
        .where(
            StudentExam.studentId == student_id,
            StudentExam.status == StudentExamStatus.IN_PROGRESS,
        )
        .limit(1)
    )
    return found is not None


async def check_student_integrity(
    user_id: str,
    session: AsyncSession,
    *,
    message: str = "",
    exam_id: str | None = None,
) -> IntegrityDecision:
    if mentions_live_exam(message):
        return IntegrityDecision(False, "ACADEMIC_INTEGRITY", LIVE_CHEATING_REFUSAL)
    student = await student_for_user(user_id, session)
    if student is None:
        return IntegrityDecision(True)
    if await has_active_attempt(student.id, session):
        return IntegrityDecision(False, "ACADEMIC_INTEGRITY_ACTIVE_EXAM", ACTIVE_EXAM_REFUSAL, student.id)
    if exam_id:
        exam = await session.get(Exam, exam_id)
        if exam is None or not exam.isResultsReleased or exam_window_open(exam):
            return IntegrityDecision(False, "EXAM_NOT_RELEASED", UNRELEASED_REFUSAL, student.id)
    return IntegrityDecision(True, student_id=student.id)
