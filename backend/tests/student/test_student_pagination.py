"""/students: SQL-side filters and keyset pagination (no in-memory paging)."""

import pytest

from tests.factories.student_factory import create_student_factory
from tests.factories.user_factory import create_user_factory
from tests.factories.world import build_school_world


@pytest.mark.asyncio
async def test_keyset_pages_cover_every_student_once(db_session, auth_client_factory):
    world = await build_school_world(db_session, "pg")
    for i in range(11):
        user = await create_user_factory(
            db_session, email=f"pg{i}@test.dev", name=f"Pupil {i:02d}"
        )
        await create_student_factory(
            db_session, user=user, school_class=world.class_a, roll_no=f"R{i:03d}"
        )
    await db_session.commit()
    principal = await auth_client_factory(world.principal_user)

    full = await principal.get("/api/v1/students")
    assert full.status_code == 200
    assert "x-next-cursor" not in full.headers
    expected = [s["id"] for s in full.json()]
    assert len(expected) == 12  # world student + 11

    seen, cursor = [], None
    for _ in range(10):
        params = {"limit": 5, **({"cursor": cursor} if cursor else {})}
        page = await principal.get("/api/v1/students", params=params)
        assert page.status_code == 200
        assert len(page.json()) <= 5
        seen += [s["id"] for s in page.json()]
        cursor = page.headers.get("x-next-cursor")
        if not cursor:
            break
    assert seen == expected

    bad = await principal.get("/api/v1/students", params={"limit": 5, "cursor": "%%%"})
    assert bad.status_code == 400


@pytest.mark.asyncio
async def test_filters_run_in_sql_and_escape_wildcards(db_session, auth_client_factory):
    world = await build_school_world(db_session, "fl")
    user = await create_user_factory(
        db_session, email="wild@test.dev", name="100% Sure"
    )
    await create_student_factory(db_session, user=user, school_class=world.class_a)
    await db_session.commit()
    principal = await auth_client_factory(world.principal_user)

    hit = await principal.get("/api/v1/students", params={"name": "100%"})
    assert [s["email"] for s in hit.json()] == ["wild@test.dev"]
    # "%" must be literal, not a wildcard matching everyone.
    none = await principal.get("/api/v1/students", params={"name": "%"})
    assert [s["email"] for s in none.json()] == ["wild@test.dev"]
    by_code = await principal.get(
        "/api/v1/students", params={"schoolCode": world.school.schoolCode.lower()}
    )
    assert len(by_code.json()) == 2
