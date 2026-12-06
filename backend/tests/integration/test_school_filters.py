"""``GET /schools`` filters are substring matches.

Regression: the ``email`` filter was typed ``EmailStr``, so a partial value
such as ``?email=school.edu`` raised a ValidationError inside the handler and
returned 500 instead of the matching schools.
"""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Role
from tests.factories.school_factory import create_school_factory
from tests.factories.user_factory import create_user_factory


@pytest.mark.asyncio
async def test_partial_email_filter_matches_instead_of_500(
    auth_client_factory, db_session: AsyncSession
):
    await create_school_factory(
        db_session, name="Filter Match School", school_code="FILT-01", email="office@filtermatch.edu"
    )
    await create_school_factory(
        db_session, name="Filter Other School", school_code="FILT-02", email="office@other.org"
    )
    user = await create_user_factory(
        db_session, role=Role.PRINCIPAL, email="principal.filters@test.examarena.dev"
    )
    await db_session.commit()

    client = await auth_client_factory(user)
    resp = await client.get("/api/v1/schools", params={"email": "filtermatch.edu"})

    assert resp.status_code == 200, resp.text
    assert [school["name"] for school in resp.json()] == ["Filter Match School"]
