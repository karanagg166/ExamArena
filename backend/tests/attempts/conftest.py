# backend/tests/attempts/conftest.py
from unittest.mock import AsyncMock

import pytest

from tests.dummy_data.students import make_fake_student


@pytest.fixture
def mock_attempts_db(mocker):
    patches = {
        "start_exam_attempt": mocker.patch(
            "app.attempts.router.crud.start_exam_attempt",
            new_callable=AsyncMock,
        ),
        "get_attempt_by_id": mocker.patch(
            "app.attempts.router.crud.get_attempt_by_id",
            new_callable=AsyncMock,
        ),
        "submit_exam_attempt": mocker.patch(
            "app.attempts.router.crud.submit_exam_attempt",
            new_callable=AsyncMock,
        ),
        "save_attempt_draft": mocker.patch(
            "app.attempts.router.crud.save_attempt_draft",
            new_callable=AsyncMock,
        ),
        "get_student_by_user_id": AsyncMock(return_value=make_fake_student()),
    }

    # attempt#view over the mocked records (legacy rule: the owning student;
    # admins; staff only through exam management, which these mocks never
    # grant). The real engine is covered by tests/authz.
    async def _attempt_view(rtype, rid, permission, user_id, session=None):
        from app.api.deps import get_current_user
        from app.main import app

        user = app.dependency_overrides[get_current_user]()
        if user.role == "ADMIN":
            return True
        if user.role != "STUDENT":
            return False
        student = await patches["get_student_by_user_id"](user_id)
        attempt = patches["get_attempt_by_id"].return_value
        return bool(student and attempt and attempt.studentId == student.id)

    patches["authz_check"] = mocker.patch(
        "app.attempts.router.authz.check", side_effect=_attempt_view
    )
    return patches
