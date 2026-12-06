# backend/tests/exams/conftest.py
from unittest.mock import AsyncMock, MagicMock

import pytest

from tests.authz.mocked_rules import patch_exam_rules


@pytest.fixture
def mock_exams_db(mocker):
    mock_session = AsyncMock()
    mock_session_ctx = MagicMock()
    mock_session_ctx.__aenter__.return_value = mock_session
    mock_session_ctx.__aexit__.return_value = None

    patches = {
        # The overdue-attempt sweep needs a real DB; these tests stub the DB.
        "close_overdue_attempts": mocker.patch(
            "app.exams.router.close_overdue_attempts",
            new_callable=AsyncMock,
            return_value=0,
        ),
        "create_exam": mocker.patch(
            "app.exams.router.crud.create_exam",
            new_callable=AsyncMock,
        ),
        "get_exams_by_teacher": mocker.patch(
            "app.exams.router.crud.get_exams_by_teacher",
            new_callable=AsyncMock,
        ),
        "get_published_exams": mocker.patch(
            "app.exams.router.crud.get_published_exams",
            new_callable=AsyncMock,
        ),
        "get_published_exams_for_student": mocker.patch(
            "app.exams.router.crud.get_published_exams_for_student",
            new_callable=AsyncMock,
        ),
        "get_exam_by_id": mocker.patch(
            "app.exams.router.crud.get_exam_by_id",
            new_callable=AsyncMock,
        ),
        "update_exam": mocker.patch(
            "app.exams.router.crud.update_exam",
            new_callable=AsyncMock,
        ),
        "get_teacher_by_user_id": mocker.patch(
            "app.exams.router.get_teacher_by_user_id",
            new_callable=AsyncMock,
        ),
        "student_crud_get_student_by_user_id": mocker.patch(
            "app.students.crud.get_student_by_user_id",
            new_callable=AsyncMock,
        ),
        "router_get_student_by_user_id": mocker.patch(
            "app.exams.router.get_student_by_user_id",
            new_callable=AsyncMock,
        ),
        "get_school_by_user_id": mocker.patch(
            "app.school.crud.get_school_by_user_id",
            new_callable=AsyncMock,
        ),
        "get_exam_results": mocker.patch(
            "app.exams.router.crud.get_exam_results",
            new_callable=AsyncMock,
        ),
        "get_session": mocker.patch(
            "app.core.database.get_session",
            return_value=mock_session_ctx,
        ),
        "mock_session": mock_session,
    }
    crud_student_lookup = patches["student_crud_get_student_by_user_id"]

    async def _delegate_student_lookup(*args, **kwargs):
        return await crud_student_lookup(*args, **kwargs)

    # The router imports get_student_by_user_id at module level; keep a single
    # source of truth so tests configure only the crud-level mock.
    patches["router_get_student_by_user_id"].side_effect = _delegate_student_lookup
    patch_exam_rules(
        mocker,
        "app.exams.router",
        patches["get_teacher_by_user_id"],
        crud_student_lookup,
    )
    return patches
