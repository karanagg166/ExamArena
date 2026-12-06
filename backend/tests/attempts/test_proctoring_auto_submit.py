"""Regression: the warning limit was enforced only by the browser.

A modified client could ignore the lockdown and keep answering. The server now
scores saved answers and submits the attempt at the limit (student reports).
"""

from uuid import uuid4

import pytest
from sqlalchemy import select

from app.attempts.proctoring import AUTO_SUBMIT_WARNING_LIMIT
from app.core.models import (
    GradingStatus,
    QuestionOption,
    StudentExam,
    StudentExamStatus,
)
from tests.conftest import TestAsyncSessionLocal
from tests.factories.attempt_factory import (
    create_attempt_answer_factory,
    create_attempt_factory,
)
from tests.factories.exam_factory import create_question_factory
from tests.factories.world import build_school_world


async def _attempt_row(attempt_id: str) -> StudentExam:
    async with TestAsyncSessionLocal() as session:
        return await session.scalar(select(StudentExam).where(StudentExam.id == attempt_id))


@pytest.fixture
async def live_attempt(db_session):
    w = await build_school_world(db_session, "pr")
    question = await create_question_factory(
        db_session,
        exam=w.exam,
        marks=5,
        options_data=[{"text": "4", "isCorrect": True}, {"text": "5"}],
    )
    correct_id = await db_session.scalar(
        select(QuestionOption.id).where(
            QuestionOption.questionId == question.id, QuestionOption.isCorrect.is_(True)
        )
    )
    attempt = await create_attempt_factory(db_session, exam=w.exam, student=w.student)
    await create_attempt_answer_factory(
        db_session,
        attempt=attempt,
        question=question,
        selected_option_ids=[correct_id],
        grading_status=GradingStatus.PENDING,
    )
    await db_session.commit()
    return w, attempt


async def _report(client, attempt_id):
    return await client.post(
        f"/api/v1/attempts/{attempt_id}/proctoring-violation",
        json={"violationType": "TAB_SWITCH", "eventId": str(uuid4())},
    )


@pytest.mark.asyncio
async def test_student_reports_at_limit_submit_and_score_attempt(
    live_attempt, auth_client_factory
):
    w, attempt = live_attempt
    client = await auth_client_factory(w.student_user)
    for _ in range(AUTO_SUBMIT_WARNING_LIMIT - 1):
        response = await _report(client, attempt.id)
        assert response.json()["autoSubmitted"] is False
    final = await _report(client, attempt.id)
    assert final.status_code == 200
    assert final.json()["autoSubmitted"] is True

    row = await _attempt_row(attempt.id)
    assert row.status == StudentExamStatus.GRADED
    assert row.marksObtained == 5
    assert row.submittedAt is not None
    assert (await _report(client, attempt.id)).status_code == 409


@pytest.mark.asyncio
async def test_staff_flags_alone_never_close_the_attempt(live_attempt, auth_client_factory):
    w, attempt = live_attempt
    teacher = await auth_client_factory(w.teacher_user)
    for _ in range(AUTO_SUBMIT_WARNING_LIMIT + 1):
        response = await _report(teacher, attempt.id)
        assert response.status_code == 200
        assert response.json()["autoSubmitted"] is False
    assert (await _attempt_row(attempt.id)).status == StudentExamStatus.IN_PROGRESS


@pytest.mark.asyncio
async def test_limit_reached_after_deadline_closes_as_expired(
    live_attempt, auth_client_factory, db_session
):
    """A late final report must not dress an overdue attempt up as on-time."""
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import update

    w, attempt = live_attempt
    late_start = datetime.now(UTC) - timedelta(minutes=w.exam.duration + 5)
    await db_session.execute(
        update(StudentExam).where(StudentExam.id == attempt.id).values(startedAt=late_start)
    )
    await db_session.commit()

    client = await auth_client_factory(w.student_user)
    for _ in range(AUTO_SUBMIT_WARNING_LIMIT):
        response = await _report(client, attempt.id)
    assert response.json()["autoSubmitted"] is True

    row = await _attempt_row(attempt.id)
    assert row.status == StudentExamStatus.EXPIRED
    assert row.marksObtained == 5
