"""Released results must never turn into a live answer key.

Regressions covered:
- A student whose attempt is still IN_PROGRESS when results are released must
  not receive ``isCorrect`` / explanations from ``GET /exams/{id}``.
- A student who never attempted cannot start an exam after its results are out.
- ``isResultsReleased`` can only change through ``/release-results`` (which
  enforces the pending-grading gate), never through create or PATCH.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Exam, Role, StudentExamStatus
from tests.factories.attempt_factory import create_attempt_factory
from tests.factories.class_factory import create_class_factory
from tests.factories.exam_factory import create_exam_factory, create_question_factory
from tests.factories.school_factory import create_school_factory
from tests.factories.student_factory import create_student_factory
from tests.factories.teacher_factory import create_teacher_factory
from tests.factories.user_factory import create_user_factory


async def _released_exam_setup(db_session: AsyncSession, suffix: str):
    school = await create_school_factory(db_session, school_code=f"REL-INT-{suffix}")
    school_class = await create_class_factory(db_session, school=school)
    teacher_user = await create_user_factory(
        db_session, role=Role.TEACHER, email=f"teacher.relint.{suffix}@test.examarena.dev"
    )
    teacher = await create_teacher_factory(db_session, user=teacher_user, school=school)
    exam = await create_exam_factory(
        db_session,
        teacher=teacher,
        is_published=True,
        is_results_released=True,
        scheduled_at=datetime.now(UTC) - timedelta(minutes=5),
    )
    await create_question_factory(
        db_session,
        exam=exam,
        text="2 + 2 = ?",
        explanation="Four.",
        options_data=[
            {"text": "3", "isCorrect": False},
            {"text": "4", "isCorrect": True},
        ],
    )
    student_user = await create_user_factory(
        db_session, role=Role.STUDENT, email=f"student.relint.{suffix}@test.examarena.dev"
    )
    student = await create_student_factory(
        db_session, user=student_user, school=school, school_class=school_class
    )
    return exam, teacher_user, student, student_user


@pytest.mark.asyncio
async def test_in_progress_attempt_does_not_see_solutions_after_release(
    auth_client_factory, db_session: AsyncSession
):
    exam, _, student, student_user = await _released_exam_setup(db_session, "A")
    await create_attempt_factory(
        db_session, exam=exam, student=student, status=StudentExamStatus.IN_PROGRESS
    )
    await db_session.commit()

    client = await auth_client_factory(student_user)
    resp = await client.get(f"/api/v1/exams/{exam.id}")

    assert resp.status_code == 200
    questions = resp.json()["questions"]
    assert questions, "the student still needs the paper to finish the attempt"
    for question in questions:
        assert question["explanation"] is None
        assert all(option["isCorrect"] is False for option in question["options"])


@pytest.mark.asyncio
async def test_finished_attempt_sees_solutions_after_release(
    auth_client_factory, db_session: AsyncSession
):
    exam, _, student, student_user = await _released_exam_setup(db_session, "B")
    await create_attempt_factory(
        db_session,
        exam=exam,
        student=student,
        status=StudentExamStatus.GRADED,
        submitted_at=datetime.now(UTC),
    )
    await db_session.commit()

    client = await auth_client_factory(student_user)
    resp = await client.get(f"/api/v1/exams/{exam.id}")

    assert resp.status_code == 200
    options = resp.json()["questions"][0]["options"]
    assert any(option["isCorrect"] for option in options)


@pytest.mark.asyncio
async def test_cannot_start_exam_after_results_released(
    auth_client_factory, db_session: AsyncSession
):
    exam, _, _, student_user = await _released_exam_setup(db_session, "C")
    await db_session.commit()

    client = await auth_client_factory(student_user)
    resp = await client.post("/api/v1/attempts/start", json={"examId": exam.id})

    assert resp.status_code == 400
    assert "released" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_patch_cannot_release_results(
    auth_client_factory, db_session: AsyncSession
):
    exam, teacher_user, _, _ = await _released_exam_setup(db_session, "D")
    exam_id = exam.id
    await db_session.execute(
        update(Exam).where(Exam.id == exam_id).values(isResultsReleased=False)
    )
    await db_session.commit()

    client = await auth_client_factory(teacher_user)
    resp = await client.patch(
        f"/api/v1/exams/{exam_id}", json={"isResultsReleased": True}
    )

    assert resp.status_code == 200
    assert resp.json()["isResultsReleased"] is False
    db_session.expire_all()
    stored = (
        await db_session.execute(select(Exam.isResultsReleased).where(Exam.id == exam_id))
    ).scalar_one()
    assert stored is False


@pytest.mark.asyncio
async def test_create_cannot_start_released(
    auth_client_factory, db_session: AsyncSession
):
    _, teacher_user, _, _ = await _released_exam_setup(db_session, "E")
    await db_session.commit()

    client = await auth_client_factory(teacher_user)
    resp = await client.post(
        "/api/v1/exams",
        json={
            "name": "Released on create",
            "description": "Should start unreleased",
            "scheduledAt": "2026-11-15T09:00:00Z",
            "duration": 30,
            "type": "MIDTERM",
            "isPublished": True,
            "isResultsReleased": True,
        },
    )

    assert resp.status_code == 201
    assert resp.json()["isResultsReleased"] is False
