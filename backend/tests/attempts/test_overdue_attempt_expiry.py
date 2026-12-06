"""Abandoned attempts are closed once their deadline passes.

Regression: only the student's own client closed an overdue attempt (via a
late draft save or submit). A student who closed the browser left the attempt
IN_PROGRESS forever, so its pending essay never reached the grading queue and
the teacher could release results with it ungraded.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.attempts.expiry import attempt_deadline, expire_overdue_attempts
from app.core.models import GradingStatus, QuestionType, StudentExam, StudentExamStatus
from tests.conftest import TestAsyncSessionLocal
from tests.factories.attempt_factory import (
    create_attempt_answer_factory,
    create_attempt_factory,
)
from tests.factories.exam_factory import create_question_factory
from tests.factories.world import build_school_world


async def _status(attempt_id: str) -> StudentExamStatus:
    async with TestAsyncSessionLocal() as session:
        return await session.scalar(
            select(StudentExam.status).where(StudentExam.id == attempt_id)
        )


@pytest.fixture
async def abandoned_essay(db_session):
    w = await build_school_world(db_session, "exp")
    essay = await create_question_factory(
        db_session, exam=w.exam, question_type=QuestionType.ESSAY, marks=10
    )
    attempt = await create_attempt_factory(
        db_session,
        exam=w.exam,
        student=w.student,
        started_at=datetime.now(UTC) - timedelta(minutes=w.exam.duration + 10),
    )
    await create_attempt_answer_factory(
        db_session,
        attempt=attempt,
        question=essay,
        text_answer="Saved draft before the browser closed.",
        grading_status=GradingStatus.PENDING,
    )
    await db_session.commit()
    return w, attempt


def test_deadline_includes_grace_and_ignores_untimed_exams():
    started = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
    attempt = StudentExam(startedAt=started)

    class _Exam:
        duration = 30

    assert attempt_deadline(attempt, _Exam()) == started + timedelta(minutes=31)
    _Exam.duration = 0
    assert attempt_deadline(attempt, _Exam()) is None


@pytest.mark.asyncio
async def test_sweep_closes_only_overdue_attempts(abandoned_essay, db_session):
    w, overdue = abandoned_essay
    other = await build_school_world(db_session, "exp2")
    fresh = await create_attempt_factory(db_session, exam=w.exam, student=other.student)
    await db_session.commit()

    async with TestAsyncSessionLocal() as session:
        closed = await expire_overdue_attempts(session, w.exam.id)

    assert closed == 1
    assert await _status(overdue.id) == StudentExamStatus.EXPIRED
    assert await _status(fresh.id) == StudentExamStatus.IN_PROGRESS


@pytest.mark.asyncio
async def test_release_blocked_by_abandoned_ungraded_essay(
    abandoned_essay, auth_client_factory
):
    w, attempt = abandoned_essay
    teacher = await auth_client_factory(w.teacher_user)

    resp = await teacher.post(f"/api/v1/exams/{w.exam.id}/release-results")

    assert resp.status_code == 400
    assert "pending" in resp.json()["detail"].lower()
    assert await _status(attempt.id) == StudentExamStatus.EXPIRED
