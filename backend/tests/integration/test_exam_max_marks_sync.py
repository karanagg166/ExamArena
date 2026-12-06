"""Exam totals follow the questions on the paper.

Regression: ``Exam.maxMarks`` was only computed for inline questions at create
time. Questions added later via ``/questions`` left the placeholder total, so
percentages in results, exports and analytics were wildly wrong.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Exam
from tests.conftest import TestAsyncSessionLocal
from tests.factories.world import build_school_world


async def _max_marks(exam_id: str) -> int:
    async with TestAsyncSessionLocal() as session:
        return await session.scalar(select(Exam.maxMarks).where(Exam.id == exam_id))


def _question(exam_id: str, number: int, marks: int) -> dict:
    return {
        "examId": exam_id,
        "questionNumber": number,
        "text": f"Question {number}",
        "marks": marks,
        "questionType": "SHORT_ANSWER",
    }


@pytest.mark.asyncio
async def test_question_crud_keeps_exam_total_in_sync(
    auth_client_factory, db_session: AsyncSession
):
    w = await build_school_world(db_session, "mm")
    w.exam.maxMarks = 1
    exam_id = w.exam.id
    await db_session.commit()
    teacher = await auth_client_factory(w.teacher_user)

    first = await teacher.post("/api/v1/questions", json=_question(exam_id, 1, 4))
    second = await teacher.post("/api/v1/questions", json=_question(exam_id, 2, 6))
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert await _max_marks(exam_id) == 10

    patched = await teacher.patch(
        f"/api/v1/questions/{first.json()['id']}", json={"marks": 5}
    )
    assert patched.status_code == 200, patched.text
    assert await _max_marks(exam_id) == 11

    deleted = await teacher.delete(f"/api/v1/questions/{second.json()['id']}")
    assert deleted.status_code in (200, 204), deleted.text
    assert await _max_marks(exam_id) == 5


@pytest.mark.asyncio
async def test_deleting_a_section_drops_its_questions_from_the_total(
    auth_client_factory, db_session: AsyncSession
):
    """Deleting a section cascades to its questions; the total must follow."""
    w = await build_school_world(db_session, "mmsec")
    exam_id = w.exam.id
    await db_session.commit()
    teacher = await auth_client_factory(w.teacher_user)

    section = await teacher.post(
        "/api/v1/sections",
        json={
            "examId": exam_id,
            "name": "Section B",
            "questionType": "SHORT_ANSWER",
            "marksPerQuestion": 6,
        },
    )
    assert section.status_code == 201, section.text
    kept = await teacher.post("/api/v1/questions", json=_question(exam_id, 1, 4))
    in_section = await teacher.post(
        "/api/v1/questions",
        json={
            **_question(exam_id, 2, 6),
            "section": "Section B",
            "sectionId": section.json()["id"],
        },
    )
    assert kept.status_code == 201, kept.text
    assert in_section.status_code == 201, in_section.text
    assert await _max_marks(exam_id) == 10

    deleted = await teacher.delete(f"/api/v1/sections/{section.json()['id']}")
    assert deleted.status_code == 204, deleted.text
    assert await _max_marks(exam_id) == 4
