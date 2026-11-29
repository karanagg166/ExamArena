"""Query-count budget for ReBAC decisions (regression guard + measurement).

Prints the measured numbers with ``-s``; the assertions are upper bounds.
"""

from __future__ import annotations

import time

import pytest
from sqlalchemy import event

from app.core.authz import authorizer, user
from app.core.school_access import resolve_staff_access
from app.users.schemas import UserResponse
from tests.authz import legacy_oracle as legacy
from tests.conftest import test_engine
from tests.factories.exam_factory import create_exam_factory
from tests.factories.world import build_school_world


class QueryCounter:
    def __init__(self) -> None:
        self.count = 0

    def __call__(self, *args, **kwargs) -> None:
        self.count += 1

    def __enter__(self):
        event.listen(test_engine.sync_engine, "before_cursor_execute", self)
        return self

    def __exit__(self, *exc):
        event.remove(test_engine.sync_engine, "before_cursor_execute", self)


async def _measure(coro_factory):
    with QueryCounter() as counter:
        start = time.perf_counter()
        result = await coro_factory()
        elapsed = (time.perf_counter() - start) * 1000
    return result, counter.count, elapsed


@pytest.mark.asyncio
async def test_decision_query_budgets(db_session):
    world = await build_school_world(db_session, "cost")
    exams = [world.exam] + [
        await create_exam_factory(db_session, teacher=world.teacher) for _ in range(49)
    ]
    await db_session.commit()
    teacher = UserResponse.model_validate(world.teacher_user)
    report = {}

    db_session.info.pop("authz_engine", None)
    _, q, ms = await _measure(lambda: resolve_staff_access(teacher, db_session))
    report["resolve_staff_access(teacher) new"] = (q, ms)
    _, q_old, ms_old = await _measure(
        lambda: legacy.resolve_staff_access(world.teacher_user, db_session)
    )
    report["resolve_staff_access(teacher) legacy"] = (q_old, ms_old)
    assert q <= 8

    db_session.info.pop("authz_engine", None)
    ids = [e.id for e in exams]
    granted, q_bulk, ms_bulk = await _measure(
        lambda: authorizer(db_session).check_bulk(
            "exam", ids, "manage", user(world.teacher_user.id)
        )
    )
    assert granted == set(ids)
    report["exam#manage x50 bulk (owner)"] = (q_bulk, ms_bulk)
    assert q_bulk <= 2  # owner short-circuits the union in one query

    db_session.info.pop("authz_engine", None)
    _, q_one, ms_one = await _measure(
        lambda: authorizer(db_session).check_bulk(
            "exam", ids, "manage", user(world.student_user.id)
        )
    )
    report["exam#manage x50 bulk (denied student)"] = (q_one, ms_one)
    assert q_one <= 6  # every branch evaluated once for all 50 ids

    _, q_memo, _ = await _measure(
        lambda: authorizer(db_session).check_bulk(
            "exam", ids, "manage", user(world.student_user.id)
        )
    )
    report["same check again (memoized)"] = (q_memo, 0.0)
    assert q_memo == 0

    for name, (queries, millis) in report.items():
        print(f"{name}: {queries} queries, {millis:.1f} ms")
