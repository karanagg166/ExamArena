"""Regression: concurrent approvals of one teacher class request.

Without a row lock both approvals read PENDING; the second then inserted a
duplicate TeacherClass and failed with a unique violation (HTTP 500).
"""

import asyncio

import pytest
from sqlalchemy import func, select

from app.core.models import (
    JoinRequestStatus,
    Subject,
    TeacherClass,
    TeacherClassJoinRequest,
)
from app.teacher_requests.crud import decide_teacher_class_request
from tests.factories.world import build_school_world


@pytest.mark.asyncio
async def test_concurrent_approvals_apply_once(db_session):
    world = await build_school_world(db_session, "tcr")
    request = TeacherClassJoinRequest(
        teacherId=world.teacher.id,
        classId=world.class_b.id,
        subject=Subject.MATHS,
        status=JoinRequestStatus.PENDING,
    )
    db_session.add(request)
    await db_session.commit()

    results = await asyncio.gather(
        *[
            decide_teacher_class_request(request.id, "APPROVED", "Principal")
            for _ in range(3)
        ],
        return_exceptions=True,
    )
    successes = [r for r in results if not isinstance(r, BaseException)]
    failures = [r for r in results if isinstance(r, BaseException)]
    assert len(successes) == 1
    assert all(
        isinstance(f, ValueError) and "already been decided" in str(f) for f in failures
    ), failures
    count = await db_session.scalar(
        select(func.count())
        .select_from(TeacherClass)
        .where(
            TeacherClass.teacherId == world.teacher.id,
            TeacherClass.classId == world.class_b.id,
        )
    )
    assert count == 1
