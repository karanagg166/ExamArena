"""Negative marking for exams created with inline questions.

Regression: ``create_exam`` derived each section's penalty from the *first*
question only and never stored per-question ``negativeMarks``. An exam with
``negativeMarking=True`` and inline questions scored wrong answers as 0, and a
penalty on any later question in the section was silently dropped.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Role
from tests.factories.class_factory import create_class_factory
from tests.factories.school_factory import create_school_factory
from tests.factories.student_factory import create_student_factory
from tests.factories.teacher_factory import create_teacher_factory
from tests.factories.user_factory import create_user_factory


def _mcq(text: str, **extra) -> dict:
    return {
        "text": text,
        "marks": 4,
        "questionType": "MULTIPLE_CHOICE",
        "section": "Section A",
        "options": [
            {"optionNumber": 1, "text": "right", "isCorrect": True},
            {"optionNumber": 2, "text": "wrong", "isCorrect": False},
        ],
        **extra,
    }


@pytest.mark.asyncio
async def test_inline_questions_inherit_exam_penalty_and_keep_their_own(
    auth_client_factory, db_session: AsyncSession
):
    school = await create_school_factory(db_session, school_code="NEG-INL-01")
    school_class = await create_class_factory(db_session, school=school)
    teacher_user = await create_user_factory(
        db_session, role=Role.TEACHER, email="teacher.neg.inline@test.examarena.dev"
    )
    await create_teacher_factory(db_session, user=teacher_user, school=school)
    student_user = await create_user_factory(
        db_session, role=Role.STUDENT, email="student.neg.inline@test.examarena.dev"
    )
    await create_student_factory(
        db_session, user=student_user, school=school, school_class=school_class
    )
    await db_session.commit()

    teacher = await auth_client_factory(teacher_user)
    scheduled = (datetime.now(UTC) - timedelta(minutes=5)).isoformat()
    create = await teacher.post(
        "/api/v1/exams",
        json={
            "name": "Mock JEE",
            "description": "Negative marking paper",
            "scheduledAt": scheduled,
            "duration": 30,
            "type": "MIDTERM",
            "isPublished": True,
            "negativeMarking": True,
            "negativeMarks": 1,
            "questions": [
                _mcq("Q1 inherits the exam penalty"),
                _mcq("Q2 has its own penalty", negativeMarks=2),
                _mcq("Q3 answered correctly"),
            ],
        },
    )
    assert create.status_code == 201, create.text
    exam = create.json()
    # Q1 and Q2 wrong, Q3 right. Scores are floored at 0, so a correct answer
    # keeps the total positive enough to see each penalty: 4 - 1 - 2 = 1.
    chosen_option = {
        q["id"]: next(
            o["id"]
            for o in q["options"]
            if o["isCorrect"] == q["text"].startswith("Q3")
        )
        for q in exam["questions"]
    }

    student = await auth_client_factory(student_user)
    start = await student.post("/api/v1/attempts/start", json={"examId": exam["id"]})
    assert start.status_code == 201, start.text
    attempt = start.json()

    submit = await student.post(
        "/api/v1/attempts/submit",
        json={
            "id": attempt["id"],
            "answers": [
                {
                    "id": answer["id"],
                    "selectedOptions": [{"optionId": chosen_option[answer["questionId"]]}],
                }
                for answer in attempt["answers"]
            ],
        },
    )
    assert submit.status_code == 200, submit.text

    released = await teacher.post(f"/api/v1/exams/{exam['id']}/release-results")
    assert released.status_code == 200, released.text
    result = await student.get(f"/api/v1/attempts/{attempt['id']}")
    assert result.status_code == 200
    assert result.json()["marksObtained"] == pytest.approx(1.0)


@pytest.mark.asyncio
async def test_first_question_penalty_does_not_become_the_section_default(
    auth_client_factory, db_session: AsyncSession
):
    """Regression: the section took its penalty from the first question when
    that question had its own, so later questions in the section without one
    were penalised at that rate instead of the exam's."""
    school = await create_school_factory(db_session, school_code="NEG-INL-02")
    school_class = await create_class_factory(db_session, school=school)
    teacher_user = await create_user_factory(
        db_session, role=Role.TEACHER, email="teacher.neg.first@test.examarena.dev"
    )
    await create_teacher_factory(db_session, user=teacher_user, school=school)
    student_user = await create_user_factory(
        db_session, role=Role.STUDENT, email="student.neg.first@test.examarena.dev"
    )
    await create_student_factory(
        db_session, user=student_user, school=school, school_class=school_class
    )
    await db_session.commit()

    teacher = await auth_client_factory(teacher_user)
    create = await teacher.post(
        "/api/v1/exams",
        json={
            "name": "Mock JEE 2",
            "description": "Negative marking paper",
            "scheduledAt": (datetime.now(UTC) - timedelta(minutes=5)).isoformat(),
            "duration": 30,
            "type": "MIDTERM",
            "isPublished": True,
            "negativeMarking": True,
            "negativeMarks": 1,
            "questions": [
                _mcq("W1 has its own penalty", negativeMarks=2),
                _mcq("W2 inherits the exam penalty"),
                _mcq("R1 answered correctly"),
                _mcq("R2 answered correctly"),
            ],
        },
    )
    assert create.status_code == 201, create.text
    exam = create.json()
    chosen_option = {
        q["id"]: next(
            o["id"] for o in q["options"] if o["isCorrect"] == q["text"].startswith("R")
        )
        for q in exam["questions"]
    }

    student = await auth_client_factory(student_user)
    start = await student.post("/api/v1/attempts/start", json={"examId": exam["id"]})
    assert start.status_code == 201, start.text
    attempt = start.json()
    submit = await student.post(
        "/api/v1/attempts/submit",
        json={
            "id": attempt["id"],
            "answers": [
                {
                    "id": answer["id"],
                    "selectedOptions": [{"optionId": chosen_option[answer["questionId"]]}],
                }
                for answer in attempt["answers"]
            ],
        },
    )
    assert submit.status_code == 200, submit.text

    released = await teacher.post(f"/api/v1/exams/{exam['id']}/release-results")
    assert released.status_code == 200, released.text
    result = await student.get(f"/api/v1/attempts/{attempt['id']}")
    assert result.status_code == 200
    # 4 + 4 for the right answers, -2 (its own penalty) and -1 (the exam's).
    assert result.json()["marksObtained"] == pytest.approx(5.0)
