"""Unique-constraint violations are a 409, not a 500.

Regression: creating a school with a code another school already uses hit the
database unique constraint and surfaced as "An internal server error occurred".
"""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import is_unique_violation
from app.core.models import Role
from tests.factories.user_factory import create_user_factory

SCHOOL = {
    "name": "Conflict Academy",
    "address": "1 Unique Road",
    "city": "Pune",
    "state": "Maharashtra",
    "country": "India",
    "pincode": "411001",
    "schoolCode": "DUP-CODE-01",
    "type": "PUBLIC",
}


@pytest.mark.asyncio
async def test_duplicate_school_code_is_409(auth_client_factory, db_session: AsyncSession):
    first = await create_user_factory(db_session, role=Role.PRINCIPAL, email="first.dup@test.examarena.dev")
    second = await create_user_factory(db_session, role=Role.PRINCIPAL, email="second.dup@test.examarena.dev")
    await db_session.commit()

    created = await (await auth_client_factory(first)).post("/api/v1/schools", json=SCHOOL)
    assert created.status_code == 201, created.text

    clash = await (await auth_client_factory(second)).post(
        "/api/v1/schools", json={**SCHOOL, "name": "Another Academy"}
    )
    assert clash.status_code == 409, clash.text
    assert clash.json()["code"] == "CONFLICT"


def test_only_unique_violations_count_as_conflicts():
    class Orig(Exception):
        def __init__(self, sqlstate):
            self.sqlstate = sqlstate

    class Wrapped(Exception):
        def __init__(self, sqlstate):
            self.orig = Orig(sqlstate)

    assert is_unique_violation(Wrapped("23505"))
    assert not is_unique_violation(Wrapped("23503"))  # foreign key: still a bug
    assert not is_unique_violation(ValueError("plain"))
