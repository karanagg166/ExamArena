"""Question-level analytics for an exam (item analysis)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Role
from tests.factories.class_factory import create_class_factory
from tests.factories.school_factory import create_school_factory
from tests.factories.student_factory import create_student_factory
from tests.factories.teacher_factory import create_teacher_factory
from tests.factories.user_factory import create_user_factory


def _mcq(text: str) -> dict:
    return {
        "text": text,
        "marks": 4,
        "questionType": "MULTIPLE_CHOICE",
        "options": [
            {"optionNumber": 1, "text": "right", "isCorrect": True},
            {"optionNumber": 2, "text": "tempting", "isCorrect": False},
        ],
    }


async def _setup(db_session: AsyncSession):
    school = await create_school_factory(db_session, school_code="QAN-01")
    school_class = await create_class_factory(db_session, school=school)
    teacher_user = await create_user_factory(
        db_session, role=Role.TEACHER, email="teacher.qan@test.examarena.dev"
    )
    await create_teacher_factory(db_session, user=teacher_user, school=school)
    outsider_user = await create_user_factory(
        db_session, role=Role.TEACHER, email="outsider.qan@test.examarena.dev"
    )
    await create_teacher_factory(db_session, user=outsider_user, school=school)
    students = []
    for name in ("right", "wrong", "skip", "live"):
        user = await create_user_factory(
            db_session, role=Role.STUDENT, email=f"student.qan.{name}@test.examarena.dev"
        )
        await create_student_factory(db_session, user=user, school=school, school_class=school_class)
        students.append(user)
    await db_session.commit()
    return teacher_user, outsider_user, students


@pytest.mark.asyncio
async def test_question_analytics_counts_finished_attempts(
    auth_client_factory, db_session: AsyncSession
):
    teacher_user, outsider_user, students = await _setup(db_session)
    teacher = await auth_client_factory(teacher_user)
    create = await teacher.post(
        "/api/v1/exams",
        json={
            "name": "Item analysis",
            "description": "Two questions",
            "scheduledAt": (datetime.now(UTC) - timedelta(minutes=5)).isoformat(),
            "duration": 30,
            "type": "MIDTERM",
            "isPublished": True,
            "questions": [_mcq("Q1"), _mcq("Q2")],
        },
    )
    assert create.status_code == 201, create.text
    exam = create.json()
    q1 = next(q for q in exam["questions"] if q["text"] == "Q1")
    right = next(o["id"] for o in q1["options"] if o["isCorrect"])
    tempting = next(o["id"] for o in q1["options"] if not o["isCorrect"])

    # Q1: one right, one wrong, one skipped; Q2 left blank by everyone.
    # The fourth student is still writing and must not be counted.
    for user, choice in zip(students, (right, tempting, None, right), strict=True):
        client = await auth_client_factory(user)
        attempt = (await client.post("/api/v1/attempts/start", json={"examId": exam["id"]})).json()
        if user is students[-1]:
            continue
        answers = [
            {
                "id": a["id"],
                "selectedOptions": [{"optionId": choice}] if choice and a["questionId"] == q1["id"] else [],
            }
            for a in attempt["answers"]
        ]
        submit = await client.post("/api/v1/attempts/submit", json={"id": attempt["id"], "answers": answers})
        assert submit.status_code == 200, submit.text

    resp = await teacher.get(f"/api/v1/exams/{exam['id']}/question-analytics")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["finishedAttempts"] == 3
    first, second = data["questions"]
    assert first["questionId"] == q1["id"]
    assert (first["answeredCount"], first["skippedCount"], first["correctCount"]) == (2, 1, 1)
    assert first["correctRate"] == pytest.approx(50.0)
    assert first["averageScorePercent"] == pytest.approx(33.33)  # 4 of 12 marks
    assert {o["text"]: o["pickedCount"] for o in first["options"]} == {"right": 1, "tempting": 1}
    assert (second["answeredCount"], second["skippedCount"]) == (0, 3)
    assert second["correctRate"] is None

    outsider = await auth_client_factory(outsider_user)
    denied = await outsider.get(f"/api/v1/exams/{exam['id']}/question-analytics")
    assert denied.status_code == 403
    student = await auth_client_factory(students[0])
    assert (await student.get(f"/api/v1/exams/{exam['id']}/question-analytics")).status_code == 403
