"""Authorization matrix: unauthenticated, wrong-role and cross-school access.

Each regression documents an endpoint that previously trusted any logged-in
user (or any user of the school) and is now scoped to real authority.
"""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.models import School, SchoolClass, Student, Teacher
from app.main import app
from tests.conftest import TestAsyncSessionLocal
from tests.factories.teacher_factory import create_teacher_factory
from tests.factories.world import build_school_world

UNAUTHENTICATED_ENDPOINTS = [
    ("GET", "/api/v1/auth/me"),
    ("GET", "/api/v1/schools/me"),
    ("PATCH", "/api/v1/schools/profile"),
    ("DELETE", "/api/v1/schools/profile"),
    ("GET", "/api/v1/classes/any-class"),
    ("DELETE", "/api/v1/classes/any-class"),
    ("GET", "/api/v1/students"),
    ("GET", "/api/v1/teachers"),
    ("GET", "/api/v1/teachers/any-teacher"),
    ("GET", "/api/v1/exams"),
    ("GET", "/api/v1/exams/any-exam"),
    ("GET", "/api/v1/exams/any-exam/export/excel"),
    ("GET", "/api/v1/exams/any-exam/export/pdf"),
    ("GET", "/api/v1/sections/exam/any-exam"),
    ("GET", "/api/v1/questions/bank"),
    ("POST", "/api/v1/questions/bank/copy"),
    ("GET", "/api/v1/join-requests/school/me"),
    ("GET", "/api/v1/teacher-requests/school/any-school"),
    ("GET", "/api/v1/imports/worker-status"),
    ("GET", "/api/v1/audit/logs"),
    ("GET", "/api/v1/teacher/results/overview"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(("method", "path"), UNAUTHENTICATED_ENDPOINTS)
async def test_unauthenticated_requests_are_rejected(clean_db, method, path):
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as anon:
        response = await anon.request(method, path, json={})
    assert response.status_code == 401, (method, path, response.text)


async def _fresh(model, row_id: str, column: str):
    """Read one column in a new session (the test session may hold stale state)."""
    async with TestAsyncSessionLocal() as session:
        return await session.scalar(
            select(getattr(model, column)).where(model.id == row_id)
        )


@pytest.fixture
async def worlds(db_session):
    a = await build_school_world(db_session, "a")
    b = await build_school_world(db_session, "b")
    await db_session.commit()
    return a, b


# ── School profile ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
@pytest.mark.parametrize("who", ["student_user", "teacher_user"])
async def test_non_principals_cannot_edit_or_delete_their_school(
    worlds, auth_client_factory, db_session, who
):
    a, _ = worlds
    school_id = a.school.id
    client = await auth_client_factory(getattr(a, who))
    patch = await client.patch("/api/v1/schools/profile", json={"name": "Hacked"})
    delete = await client.delete("/api/v1/schools/profile")
    assert patch.status_code == 403
    assert delete.status_code == 403
    assert await _fresh(School, school_id, "name") not in (None, "Hacked")


@pytest.mark.asyncio
async def test_owner_principal_can_edit_school(worlds, auth_client_factory):
    a, _ = worlds
    client = await auth_client_factory(a.principal_user)
    response = await client.patch("/api/v1/schools/profile", json={"name": "Renamed"})
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"


# ── Classes ───────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
@pytest.mark.parametrize("who", ["student_user", "teacher_user"])
async def test_non_principals_cannot_delete_classes(
    worlds, auth_client_factory, db_session, who
):
    a, _ = worlds
    class_id = a.class_a.id
    client = await auth_client_factory(getattr(a, who))
    response = await client.delete(f"/api/v1/classes/{class_id}")
    assert response.status_code == 403
    assert await _fresh(SchoolClass, class_id, "id") == class_id


@pytest.mark.asyncio
async def test_principal_cannot_delete_other_schools_class(
    worlds, auth_client_factory, db_session
):
    a, b = worlds
    client = await auth_client_factory(a.principal_user)
    response = await client.delete(f"/api/v1/classes/{b.class_b.id}")
    assert response.status_code == 403
    own = await client.delete(f"/api/v1/classes/{a.class_b.id}")
    assert own.status_code == 204


@pytest.mark.asyncio
async def test_assigning_unaffiliated_teacher_does_not_enrol_them(
    worlds, auth_client_factory, db_session
):
    a, _ = worlds
    loner = await create_teacher_factory(db_session)
    await db_session.commit()
    client = await auth_client_factory(a.principal_user)
    response = await client.post(
        f"/api/v1/classes/{a.class_b.id}/assign-teacher",
        json={"teacherId": loner.id},
    )
    assert response.status_code == 400
    assert await _fresh(Teacher, loner.id, "schoolId") is None


@pytest.mark.asyncio
async def test_transfer_allocates_free_roll_number(worlds, auth_client_factory, db_session):
    a, _ = worlds
    # class_b already has a student holding roll "1" (the transferee also has "1").
    from tests.factories.student_factory import create_student_factory

    await create_student_factory(db_session, school_class=a.class_b, roll_no="1")
    await db_session.commit()
    client = await auth_client_factory(a.principal_user)
    response = await client.post(
        f"/api/v1/classes/{a.class_b.id}/assign-student",
        json={"studentId": a.student.id},
    )
    assert response.status_code == 200, response.text
    assert await _fresh(Student, a.student.id, "classId") == a.class_b.id
    assert await _fresh(Student, a.student.id, "rollNo") != "1"


# ── Join requests ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_teacher_cannot_review_requests_for_classes_they_do_not_teach(
    worlds, auth_client_factory
):
    a, _ = worlds
    client = await auth_client_factory(a.teacher_user)
    taught = await client.get(f"/api/v1/join-requests/class/{a.class_a.id}")
    untaught = await client.get(f"/api/v1/join-requests/class/{a.class_b.id}")
    assert taught.status_code == 200
    assert untaught.status_code == 403


@pytest.mark.asyncio
async def test_teacher_school_join_request_list_is_class_scoped(
    worlds, auth_client_factory, db_session
):
    from app.core.models import ClassJoinRequest
    from tests.factories.user_factory import create_user_factory

    a, _ = worlds
    for school_class in (a.class_a, a.class_b):
        applicant = await create_user_factory(db_session)
        db_session.add(
            ClassJoinRequest(studentUserId=applicant.id, classId=school_class.id)
        )
    await db_session.commit()

    teacher_view = await (await auth_client_factory(a.teacher_user)).get(
        "/api/v1/join-requests/school/me"
    )
    principal_view = await (await auth_client_factory(a.principal_user)).get(
        "/api/v1/join-requests/school/me"
    )
    assert teacher_view.status_code == 200
    assert {r["classId"] for r in teacher_view.json()} == {a.class_a.id}
    assert {r["classId"] for r in principal_view.json()} == {a.class_a.id, a.class_b.id}


# ── Teachers directory, exams and sections ───────────────────────────────────


@pytest.mark.asyncio
async def test_teacher_directory_is_school_scoped(worlds, auth_client_factory):
    a, b = worlds
    client = await auth_client_factory(a.student_user)
    listing = await client.get("/api/v1/teachers")
    assert listing.status_code == 200
    ids = {t["id"] for t in listing.json()}
    assert a.teacher.id in ids and b.teacher.id not in ids
    other = await client.get(f"/api/v1/teachers/{b.teacher.id}")
    assert other.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("who", ["student_user", "teacher_user"])
async def test_other_school_cannot_read_exam_or_sections(
    worlds, auth_client_factory, who
):
    a, b = worlds
    client = await auth_client_factory(getattr(a, who))
    exam = await client.get(f"/api/v1/exams/{b.exam.id}")
    sections = await client.get(f"/api/v1/sections/exam/{b.exam.id}")
    assert exam.status_code == 404
    assert sections.status_code == 404
    own_sections = await client.get(f"/api/v1/sections/exam/{a.exam.id}")
    assert own_sections.status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["export/excel", "export/pdf", "results", "analytics"])
async def test_exam_results_and_exports_are_manager_only(
    worlds, auth_client_factory, path
):
    a, b = worlds
    student = await auth_client_factory(a.student_user)
    other_teacher = await auth_client_factory(b.teacher_user)
    assert (await student.get(f"/api/v1/exams/{a.exam.id}/{path}")).status_code == 403
    assert (
        await other_teacher.get(f"/api/v1/exams/{a.exam.id}/{path}")
    ).status_code == 403


@pytest.mark.asyncio
async def test_worker_status_is_staff_only(worlds, auth_client_factory):
    a, _ = worlds
    student = await auth_client_factory(a.student_user)
    assert (await student.get("/api/v1/imports/worker-status")).status_code == 403


@pytest.mark.asyncio
async def test_audit_logs_are_admin_only(worlds, auth_client_factory):
    a, _ = worlds
    for user in (a.student_user, a.teacher_user, a.principal_user):
        client = await auth_client_factory(user)
        assert (await client.get("/api/v1/audit/logs")).status_code == 403


# ── Teacher requests ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_school_join_approval_cannot_move_teacher_between_schools(
    worlds, auth_client_factory, db_session
):
    from app.core.models import TeacherSchoolJoinRequest

    a, b = worlds
    # Teacher of school A has a stale pending request to school B.
    stale = TeacherSchoolJoinRequest(teacherId=a.teacher.id, schoolId=b.school.id)
    db_session.add(stale)
    await db_session.commit()

    client = await auth_client_factory(b.principal_user)
    response = await client.patch(
        f"/api/v1/teacher-requests/school-requests/{stale.id}",
        json={"status": "APPROVED"},
    )
    assert response.status_code == 409
    assert await _fresh(Teacher, a.teacher.id, "schoolId") == a.school.id


@pytest.mark.asyncio
async def test_class_request_approval_requires_current_school_membership(
    worlds, auth_client_factory, db_session
):
    from app.core.models import TeacherClassJoinRequest

    a, _ = worlds
    req = TeacherClassJoinRequest(teacherId=a.teacher.id, classId=a.class_b.id)
    db_session.add(req)
    teacher = await db_session.get(Teacher, a.teacher.id)
    teacher.schoolId = None  # left the school after requesting
    await db_session.commit()

    client = await auth_client_factory(a.principal_user)
    response = await client.patch(
        f"/api/v1/teacher-requests/{req.id}", json={"status": "APPROVED"}
    )
    assert response.status_code == 409
    assert await _fresh(SchoolClass, a.class_b.id, "teacherId") is None


@pytest.mark.asyncio
async def test_teacher_request_status_filter_is_validated(worlds, auth_client_factory):
    a, _ = worlds
    client = await auth_client_factory(a.principal_user)
    response = await client.get(
        f"/api/v1/teacher-requests/school/{a.school.id}?status_filter=BOGUS"
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_school_class_listing_hides_other_schools_join_codes(
    worlds, auth_client_factory
):
    a, b = worlds
    client = await auth_client_factory(a.student_user)
    other = await client.get(f"/api/v1/schools/{b.school.id}/classes")
    assert other.status_code == 403
    own = await client.get(f"/api/v1/schools/{a.school.id}/classes")
    assert own.status_code == 200
    assert [c["id"] for c in own.json()] == [a.class_a.id]


@pytest.mark.asyncio
async def test_profile_update_with_taken_email_is_conflict(worlds, auth_client_factory):
    """Real-DB regression for ensure_email_available in student/teacher updates."""
    a, b = worlds
    student = await auth_client_factory(a.student_user)
    teacher = await auth_client_factory(a.teacher_user)
    taken = b.student_user.email
    r1 = await student.put("/api/v1/students/me", json={"user": {"email": taken}})
    r2 = await teacher.put("/api/v1/teachers/me", json={"user": {"email": taken}})
    assert r1.status_code == 409
    assert r2.status_code == 409
