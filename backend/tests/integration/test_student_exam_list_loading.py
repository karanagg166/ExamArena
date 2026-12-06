"""GET /exams/student stays cheap as a school's exams and attempts grow.

Regression: the list eager-loaded every question, option and every student's
attempt for every published exam in the school, then threw the questions
away. It now loads a per-exam question count and only the caller's attempts.
"""

import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Role, StudentExamStatus
from tests.conftest import test_engine
from tests.factories.attempt_factory import create_attempt_factory
from tests.factories.exam_factory import create_exam_factory, create_question_factory
from tests.factories.student_factory import create_student_factory
from tests.factories.user_factory import create_user_factory
from tests.factories.world import build_school_world


@pytest.mark.asyncio
async def test_student_exam_list_counts_questions_without_loading_them(
    auth_client_factory, db_session: AsyncSession
):
    w = await build_school_world(db_session, "sel")
    for number in (1, 2, 3):
        await create_question_factory(
            db_session,
            exam=w.exam,
            question_number=number,
            options_data=[{"text": "4", "isCorrect": True}, {"text": "5"}],
        )
    second_exam = await create_exam_factory(db_session, teacher=w.teacher, name="Second")
    classmate_user = await create_user_factory(
        db_session, role=Role.STUDENT, email=f"classmate.{w.student.id[:6]}@test.dev"
    )
    classmate = await create_student_factory(
        db_session, user=classmate_user, school_class=w.class_a
    )
    # A classmate's attempt must not be reported as this student's.
    await create_attempt_factory(
        db_session, exam=w.exam, student=classmate, status=StudentExamStatus.SUBMITTED
    )
    own = await create_attempt_factory(db_session, exam=second_exam, student=w.student)
    await db_session.commit()
    client = await auth_client_factory(w.student_user)

    statements: list[str] = []

    def record(_conn, _cursor, statement, *_args):
        statements.append(statement)

    event.listen(test_engine.sync_engine, "before_cursor_execute", record)
    try:
        res = await client.get("/api/v1/exams/student")
    finally:
        event.remove(test_engine.sync_engine, "before_cursor_execute", record)

    assert res.status_code == 200, res.text
    by_id = {item["id"]: item for item in res.json()}
    first = by_id[w.exam.id]
    assert first["questionCount"] == 3
    assert first["questions"] == []
    assert first["studentStatus"] == "NOT_ATTEMPTED"
    assert first["attemptId"] is None
    second = by_id[second_exam.id]
    assert second["questionCount"] == 0
    assert second["studentStatus"] == "IN_PROGRESS"
    assert second["attemptId"] == own.id

    assert not any('FROM "QuestionOption"' in sql for sql in statements), statements
    assert not any(
        'FROM "Question"' in sql and "count(" not in sql.lower() for sql in statements
    ), statements


@pytest.mark.asyncio
async def test_student_exam_list_can_be_paged(
    auth_client_factory, db_session: AsyncSession
):
    w = await build_school_world(db_session, "selp")
    await create_exam_factory(db_session, teacher=w.teacher, name="Second")
    await create_exam_factory(db_session, teacher=w.teacher, name="Third")
    await db_session.commit()
    client = await auth_client_factory(w.student_user)

    everything = await client.get("/api/v1/exams/student")
    page = await client.get("/api/v1/exams/student?limit=2&offset=1")
    assert everything.status_code == 200, everything.text
    assert page.status_code == 200, page.text
    all_ids = [item["id"] for item in everything.json()]
    assert len(all_ids) == 3
    assert [item["id"] for item in page.json()] == all_ids[1:3]

    too_big = await client.get("/api/v1/exams/student?limit=501")
    assert too_big.status_code == 422
