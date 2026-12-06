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


@pytest.mark.asyncio
async def test_two_schools_cannot_both_claim_an_unaffiliated_teacher(db_session):
    """Each principal locks only their own request row. Both approvals used to
    read ``teacher.schoolId is None`` and both succeed, so the teacher ended up
    in whichever school committed last while the other school's approval said
    APPROVED. Locking the teacher row makes the second approval see the first.
    """
    from app.core.models import Role, Teacher, TeacherSchoolJoinRequest
    from app.teacher_requests.crud import decide_teacher_school_request
    from tests.factories.school_factory import create_school_factory
    from tests.factories.teacher_factory import create_teacher_factory
    from tests.factories.user_factory import create_user_factory

    school_a = await create_school_factory(db_session, school_code="CLAIM-A")
    school_b = await create_school_factory(db_session, school_code="CLAIM-B")
    teacher_user = await create_user_factory(
        db_session, role=Role.TEACHER, email="teacher.claimed@test.examarena.dev"
    )
    teacher = await create_teacher_factory(db_session, user=teacher_user, school=None)
    requests = [
        TeacherSchoolJoinRequest(teacherId=teacher.id, schoolId=school.id)
        for school in (school_a, school_b)
    ]
    db_session.add_all(requests)
    await db_session.commit()
    teacher_id = teacher.id
    request_ids = [r.id for r in requests]

    results = await asyncio.gather(
        *[decide_teacher_school_request(rid, "APPROVED", "Principal") for rid in request_ids],
        return_exceptions=True,
    )

    successes = [r for r in results if not isinstance(r, BaseException)]
    failures = [r for r in results if isinstance(r, BaseException)]
    assert len(successes) == 1, results
    assert len(failures) == 1 and "another school" in str(failures[0]), failures
    db_session.expire_all()
    school_id = await db_session.scalar(select(Teacher.schoolId).where(Teacher.id == teacher_id))
    assert school_id == successes[0].schoolId
