"""Competitive exam formats (JEE Mains, NEET, custom) with negative marking."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.factories.world import build_school_world


@pytest.mark.asyncio
@pytest.mark.parametrize("exam_type", ["JEE_MAINS", "NEET", "CUSTOM"])
async def test_teacher_can_create_competitive_exam_types(
    db_session, auth_client_factory, exam_type
):
    world = await build_school_world(db_session, "et")
    await db_session.commit()
    client = await auth_client_factory(world.teacher_user)
    response = await client.post(
        "/api/v1/exams",
        json={
            "name": f"{exam_type} mock",
            "description": "Full-length paper",
            "scheduledAt": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "duration": 180,
            "type": exam_type,
            "negativeMarking": True,
            "negativeMarks": 1,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["type"] == exam_type
    assert body["negativeMarking"] is True
    assert body["negativeMarks"] == 1


@pytest.mark.asyncio
async def test_unknown_exam_type_is_rejected(db_session, auth_client_factory):
    world = await build_school_world(db_session, "eu")
    await db_session.commit()
    client = await auth_client_factory(world.teacher_user)
    response = await client.post(
        "/api/v1/exams",
        json={
            "name": "Bad",
            "description": "x",
            "scheduledAt": datetime.now(UTC).isoformat(),
            "duration": 30,
            "type": "OLYMPIAD",
        },
    )
    assert response.status_code == 422
