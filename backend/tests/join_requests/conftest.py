from unittest.mock import AsyncMock

import pytest

from app.core.school_access import SchoolAccess


@pytest.fixture
def mock_join_request_db(mocker):
    mocks = {
        "get_student_by_user_id": mocker.patch(
            "app.join_requests.router.get_student_by_user_id", new_callable=AsyncMock
        ),
        "get_class_by_join_code": mocker.patch(
            "app.join_requests.router.get_class_by_join_code", new_callable=AsyncMock
        ),
        "create_or_reopen_join_request": mocker.patch(
            "app.join_requests.router.create_or_reopen_join_request",
            new_callable=AsyncMock,
        ),
        "get_join_requests_for_user": mocker.patch(
            "app.join_requests.router.get_join_requests_for_user",
            new_callable=AsyncMock,
        ),
        "get_school_class_by_id": mocker.patch(
            "app.join_requests.router.get_school_class_by_id", new_callable=AsyncMock
        ),
        "get_join_requests_for_class": mocker.patch(
            "app.join_requests.router.get_join_requests_for_class",
            new_callable=AsyncMock,
        ),
        "get_join_request_by_id": mocker.patch(
            "app.join_requests.router.get_join_request_by_id", new_callable=AsyncMock
        ),
        "get_teacher_by_user_id": mocker.patch(
            "app.join_requests.router.get_teacher_by_user_id", new_callable=AsyncMock
        ),
        "decide_join_request": mocker.patch(
            "app.join_requests.router.decide_join_request", new_callable=AsyncMock
        ),
    }

    async def _access_from_mocked_teacher(current_user):
        teacher = mocks["get_teacher_by_user_id"].return_value
        return SchoolAccess(getattr(teacher, "schoolId", None) or "", None)

    mocks["staff_access"] = mocker.patch(
        "app.join_requests.router._staff_access",
        side_effect=_access_from_mocked_teacher,
    )
    return mocks
