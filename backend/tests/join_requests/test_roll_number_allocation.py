"""Custom roll numbers must not break automatic numbering.

Regression: approving a student with a custom roll number at or above the
class counter left ``nextRollNo`` pointing at it, so the next automatic
approval reused the number and failed on the unique (class, rollNo) key with
a 500, blocking every later approval in that class.
"""

import pytest

from app.core.models import ClassJoinRequest, JoinRequestStatus, Role, SchoolClass
from app.join_requests.crud import decide_join_request
from tests.conftest import TestAsyncSessionLocal
from tests.factories.class_factory import create_class_factory
from tests.factories.school_factory import create_school_factory
from tests.factories.user_factory import create_user_factory


@pytest.mark.asyncio
async def test_auto_roll_number_skips_a_custom_one(db_session):
    school = await create_school_factory(db_session, school_code="ROLL-SKIP-1")
    school_class = await create_class_factory(db_session, school=school, next_roll_no=3)
    requests = []
    for tag in ("custom", "auto"):
        user = await create_user_factory(
            db_session, role=Role.STUDENT, email=f"roll.{tag}@test.examarena.dev"
        )
        request = ClassJoinRequest(
            studentUserId=user.id,
            classId=school_class.id,
            status=JoinRequestStatus.PENDING,
        )
        db_session.add(request)
        requests.append(request)
    await db_session.flush()
    request_ids = [r.id for r in requests]
    class_id = school_class.id
    await db_session.commit()

    async with TestAsyncSessionLocal() as session:
        custom = await decide_join_request(
            request_ids[0], JoinRequestStatus.APPROVED, "teacher", roll_no="3", session=session
        )
    async with TestAsyncSessionLocal() as session:
        auto = await decide_join_request(
            request_ids[1], JoinRequestStatus.APPROVED, "teacher", session=session
        )

    assert custom.status == JoinRequestStatus.APPROVED
    assert auto.status == JoinRequestStatus.APPROVED
    async with TestAsyncSessionLocal() as session:
        refreshed = await session.get(SchoolClass, class_id)
        assert refreshed.nextRollNo == 5
