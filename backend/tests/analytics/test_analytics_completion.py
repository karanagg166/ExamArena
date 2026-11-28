"""Regression: EXPIRED attempts are finished; IN_PROGRESS never skews analytics.

Also covers result-release redaction in the student analytics alias and the
release gate for deadline-expired attempts with pending subjective answers.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.core.models import GradingStatus, QuestionType, StudentExamStatus
from tests.factories.attempt_factory import (
    create_attempt_answer_factory,
    create_attempt_factory,
)
from tests.factories.exam_factory import create_question_factory
from tests.factories.student_factory import create_student_factory
from tests.factories.world import build_school_world


@pytest.fixture
async def scored_world(db_session):
    """Exam (max 100) with: GRADED 80, EXPIRED 60 (final), EXPIRED 40 with a
    pending essay, and an IN_PROGRESS attempt that must be ignored."""
    w = await build_school_world(db_session, "an")
    essay = await create_question_factory(
        db_session, exam=w.exam, question_type=QuestionType.ESSAY, explanation=None
    )
    now = datetime.now(UTC)
    graded = await create_attempt_factory(
        db_session, exam=w.exam, student=w.student,
        status=StudentExamStatus.GRADED, marks_obtained=80, submitted_at=now,
    )
    s2 = await create_student_factory(db_session, school_class=w.class_a)
    expired_final = await create_attempt_factory(
        db_session, exam=w.exam, student=s2,
        status=StudentExamStatus.EXPIRED, marks_obtained=60, submitted_at=now,
    )
    s3 = await create_student_factory(db_session, school_class=w.class_a)
    expired_pending = await create_attempt_factory(
        db_session, exam=w.exam, student=s3,
        status=StudentExamStatus.EXPIRED, marks_obtained=40, submitted_at=now,
    )
    await create_attempt_answer_factory(
        db_session, attempt=expired_pending, question=essay,
        text_answer="draft", grading_status=GradingStatus.PENDING,
    )
    s4 = await create_student_factory(db_session, school_class=w.class_a)
    await create_attempt_factory(
        db_session, exam=w.exam, student=s4, status=StudentExamStatus.IN_PROGRESS
    )
    await db_session.commit()
    return w, graded, expired_final, expired_pending


@pytest.mark.asyncio
async def test_exam_analytics_counts_expired_and_ignores_in_progress(
    scored_world, auth_client_factory
):
    w, graded, expired_final, expired_pending = scored_world
    client = await auth_client_factory(w.teacher_user)
    response = await client.get(f"/api/v1/exams/{w.exam.id}/analytics")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["totalAttempts"] == 3
    assert body["gradedAttempts"] == 2  # GRADED + final EXPIRED
    assert body["pendingGradingAttempts"] == 1  # EXPIRED with pending essay
    assert body["averagePercentage"] == 60.0
    assert body["lowestPercentage"] == 40.0
    ids = {row["attemptId"] for row in body["leaderboard"]}
    assert ids == {graded.id, expired_final.id, expired_pending.id}


@pytest.mark.asyncio
async def test_teacher_overview_counts_expired_attempts(scored_world, auth_client_factory):
    w, *_ = scored_world
    client = await auth_client_factory(w.teacher_user)
    body = (await client.get("/api/v1/teacher/results/overview")).json()
    assert body["totalAttempts"] == 3
    assert body["gradedAttempts"] == 2
    assert body["pendingGradingAttempts"] == 1
    assert body["averagePercentage"] == 60.0


@pytest.mark.asyncio
async def test_class_analytics_and_leaderboard_include_expired(
    scored_world, auth_client_factory
):
    w, *_ = scored_world
    client = await auth_client_factory(w.teacher_user)
    summary = (await client.get(f"/api/v1/classes/{w.class_a.id}/analytics")).json()[
        "summary"
    ]
    assert summary["totalAttempts"] == 3
    assert summary["gradedAttempts"] == 2
    assert summary["pendingGradingAttempts"] == 1

    board = (await client.get(f"/api/v1/classes/{w.class_a.id}/leaderboard")).json()
    finalized = {e["studentId"]: e["finalizedExamsCount"] for e in board["leaderboard"]}
    attempted = {e["studentId"]: e["examsAttempted"] for e in board["leaderboard"]}
    assert sum(finalized.values()) == 2
    assert sum(attempted.values()) == 3  # the IN_PROGRESS attempt is not counted


@pytest.mark.asyncio
async def test_class_results_ignore_in_progress(scored_world, auth_client_factory):
    w, *_ = scored_world
    client = await auth_client_factory(w.teacher_user)
    body = (await client.get(f"/api/v1/classes/{w.class_a.id}/results")).json()
    assert body["totalSubmissions"] == 3
    assert body["classAveragePercentage"] == 60.0


@pytest.mark.asyncio
async def test_release_blocked_by_expired_attempt_with_pending_essay(
    scored_world, auth_client_factory
):
    w, *_ = scored_world
    client = await auth_client_factory(w.teacher_user)
    response = await client.post(f"/api/v1/exams/{w.exam.id}/release-results")
    assert response.status_code == 400
    assert "pending" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_results_scoreboard_flags_pending_and_ranks_finished_first(
    scored_world, auth_client_factory
):
    w, graded, expired_final, expired_pending = scored_world
    client = await auth_client_factory(w.teacher_user)
    rows = (await client.get(f"/api/v1/exams/{w.exam.id}/results")).json()
    assert [r["status"] for r in rows][-1] == "IN_PROGRESS"
    pending = {r["attemptId"]: r["hasPendingGrading"] for r in rows}
    assert pending[expired_pending.id] is True
    assert pending[expired_final.id] is False
    assert pending[graded.id] is False


@pytest.mark.asyncio
async def test_student_cannot_see_unreleased_scores_via_analytics_alias(
    scored_world, auth_client_factory, db_session
):
    w, *_ = scored_world
    client = await auth_client_factory(w.student_user)
    body = (await client.get(f"/api/v1/students/{w.student.id}/results")).json()
    item = body["history"][0]
    assert item["isResultsReleased"] is False
    assert item["marksObtained"] is None and item["percentage"] is None
    assert body["summary"]["averagePercentage"] == 0.0

    w.exam.isResultsReleased = True
    db_session.add(w.exam)
    await db_session.commit()
    released = (await client.get(f"/api/v1/students/{w.student.id}/results")).json()
    assert released["history"][0]["marksObtained"] == 80
    assert released["summary"]["averagePercentage"] == 80.0
