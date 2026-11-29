"""Old-vs-new authorization parity over a fixture matrix.

Every (user x resource x permission) decision of the ReBAC engine must equal
the legacy rule it replaced (tests/authz/legacy_oracle.py). The world mixes
the awkward cases the legacy code encodes: owner vs appointed principals,
principals without authority, admins with/without a school, homeroom vs
assigned teachers, schoolless teachers, unpublished exams, cross-school users.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.core.authz import ObjectRef, authorizer, user
from app.core.models import (
    ClassJoinRequest,
    CourseMaterial,
    CourseMaterialDocumentType,
    Principal,
    Role,
    StudentExam,
    Subject,
    User,
)
from tests.authz import legacy_oracle as legacy
from tests.factories.attempt_factory import create_attempt_factory
from tests.factories.class_factory import create_class_factory
from tests.factories.exam_factory import create_exam_factory
from tests.factories.student_factory import create_student_factory
from tests.factories.teacher_factory import create_teacher_factory
from tests.factories.user_factory import create_user_factory
from tests.factories.world import build_school_world


async def _user(session, role: Role, tag: str) -> User:
    return await create_user_factory(
        session, role=role, email=f"{tag}.{uuid.uuid4().hex[:6]}@test.dev"
    )


def _material(school, school_class=None, uploader=None) -> CourseMaterial:
    return CourseMaterial(
        schoolId=school.id,
        classId=school_class.id if school_class else None,
        uploadedBy=uploader.id,
        subject=Subject.MATHS,
        title="Notes",
        originalFileName="n.pdf",
        fileSize=10,
        mimeType="application/pdf",
        documentType=list(CourseMaterialDocumentType)[0],
        searchSphereCollectionId="c",
    )


@pytest.fixture
async def matrix(db_session):
    s = db_session
    a = await build_school_world(s, "pa")
    b = await build_school_world(s, "pb")

    appointed = await _user(s, Role.PRINCIPAL, "appointed")
    appointed_t = await create_teacher_factory(s, user=appointed, school=a.school)
    s.add(Principal(schoolId=a.school.id, teacherId=appointed_t.id, experience=5))
    # Principal role + teacher row in A, but no Principal row and no school owned.
    powerless = await _user(s, Role.PRINCIPAL, "powerless")
    await create_teacher_factory(s, user=powerless, school=a.school)
    # Principal row pointing at another school than the teacher's: no authority.
    mismatched = await _user(s, Role.PRINCIPAL, "mismatched")
    mismatched_t = await create_teacher_factory(s, user=mismatched, school=a.school)
    s.add(Principal(schoolId=b.school.id, teacherId=mismatched_t.id, experience=5))
    admin_a = await _user(s, Role.ADMIN, "admin-a")
    await create_teacher_factory(s, user=admin_a, school=a.school)
    admin_free = await _user(s, Role.ADMIN, "admin-free")
    homeroom = await _user(s, Role.TEACHER, "homeroom")
    homeroom_t = await create_teacher_factory(s, user=homeroom, school=a.school)
    class_c = await create_class_factory(
        s, school=a.school, teacher=homeroom_t, name="C"
    )
    idle = await _user(s, Role.TEACHER, "idle")
    await create_teacher_factory(s, user=idle, school=a.school)
    loner = await _user(s, Role.TEACHER, "loner")
    loner_t = await create_teacher_factory(s, user=loner, school=None)
    student_c = await _user(s, Role.STUDENT, "student-c")
    student_c_row = await create_student_factory(
        s, user=student_c, school_class=class_c
    )
    nobody = await _user(s, Role.STUDENT, "nobody")  # no Student profile

    draft = await create_exam_factory(s, teacher=a.teacher, is_published=False)
    homeroom_exam = await create_exam_factory(s, teacher=homeroom_t)
    orphan_exam = await create_exam_factory(s, teacher=loner_t)  # owner has no school

    attempts = [
        await create_attempt_factory(s, exam=a.exam, student=a.student),
        await create_attempt_factory(s, exam=homeroom_exam, student=student_c_row),
        await create_attempt_factory(s, exam=b.exam, student=b.student),
    ]
    materials = [
        _material(a.school, None, a.principal_user),
        _material(a.school, a.class_a, a.teacher_user),
        _material(a.school, a.class_b, a.principal_user),
        _material(a.school, class_c, homeroom),
        _material(b.school, None, b.principal_user),
    ]
    joins = [
        ClassJoinRequest(studentUserId=nobody.id, classId=a.class_a.id),
        ClassJoinRequest(studentUserId=nobody.id, classId=class_c.id),
        ClassJoinRequest(studentUserId=nobody.id, classId=b.class_b.id),
    ]
    s.add_all(materials + joins)
    await s.commit()

    users = list((await s.scalars(select(User).order_by(User.email))).all())
    assert len(users) >= 16
    return {
        "users": users,
        "schools": [a.school.id, b.school.id],
        "classes": [a.class_a.id, a.class_b.id, class_c.id, b.class_a.id, b.class_b.id],
        "exams": [a.exam.id, b.exam.id, draft.id, homeroom_exam.id, orphan_exam.id],
        "attempts": [x.id for x in attempts],
        "materials": [m.id for m in materials],
        "joins": [j.id for j in joins],
    }


CASES = [
    ("exam", "exams", "manage", legacy.exam_manage),
    ("exam", "exams", "view_metadata", legacy.exam_view_metadata),
    ("class", "classes", "staff_access", legacy.class_staff_access),
    ("school", "schools", "administer", legacy.school_administer),
    ("school", "schools", "manage", legacy.school_manage),
    ("attempt", "attempts", "view", legacy.attempt_view),
    ("course_material", "materials", "view", legacy.material_view),
    ("join_request", "joins", "decide", legacy.join_request_decide),
]


@pytest.mark.asyncio
async def test_engine_matches_legacy_decisions(matrix, db_session):
    mismatches: list[str] = []
    grants = denies = 0
    for rtype, key, permission, oracle in CASES:
        ids = matrix[key]
        for u in matrix["users"]:
            # Fresh engine per user: no memo leaks across subjects.
            db_session.info.pop("authz_engine", None)
            backend = authorizer(db_session)
            allowed = await backend.check_bulk(rtype, ids, permission, user(u.id))
            for rid in ids:
                expected = await oracle(db_session, u, rid)
                actual = rid in allowed
                single = await backend.check(
                    ObjectRef(rtype, rid), permission, user(u.id)
                )
                if expected != actual or single != actual:
                    mismatches.append(
                        f"{rtype}:{rid}#{permission} {u.role}:{u.email} "
                        f"legacy={expected} bulk={actual} single={single}"
                    )
                grants += expected
                denies += not expected
    assert not mismatches, "\n".join(mismatches)
    # The matrix must exercise both outcomes heavily to mean anything.
    assert grants > 60 and denies > 200, (grants, denies)


@pytest.mark.asyncio
async def test_lookup_resources_agrees_with_check(matrix, db_session):
    for rtype, key, permission, _ in CASES:
        for u in matrix["users"]:
            db_session.info.pop("authz_engine", None)
            backend = authorizer(db_session)
            looked_up = await backend.lookup_resources(rtype, permission, user(u.id))
            checked = await backend.check_bulk(
                rtype, matrix[key], permission, user(u.id)
            )
            assert looked_up & set(matrix[key]) == checked, (rtype, permission, u.email)


@pytest.mark.asyncio
async def test_lookup_subjects_agrees_with_check(matrix, db_session):
    for rtype, key, permission, _ in CASES:
        granted: dict[str, set[str]] = {}
        for u in matrix["users"]:
            db_session.info.pop("authz_engine", None)
            hits = await authorizer(db_session).check_bulk(
                rtype, matrix[key], permission, user(u.id)
            )
            for rid in hits:
                granted.setdefault(rid, set()).add(u.id)
        all_users = {u.id for u in matrix["users"]}
        for rid in matrix[key]:
            db_session.info.pop("authz_engine", None)
            holders = await authorizer(db_session).lookup_subjects(
                ObjectRef(rtype, rid), permission, "user"
            )
            assert holders & all_users == granted.get(rid, set()), (
                rtype,
                rid,
                permission,
            )


@pytest.mark.asyncio
async def test_expand_explains_attempt_view(matrix, db_session):
    attempt = await db_session.get(StudentExam, matrix["attempts"][0])
    tree = await authorizer(db_session).expand(ObjectRef("attempt", attempt.id), "view")
    rendered = repr(tree)
    assert "#owner" in rendered and "->" not in rendered
    assert tree["node"] == f"attempt:{attempt.id}#view"
    assert "exam:" in rendered and "#manage" in rendered


@pytest.mark.asyncio
async def test_resolve_staff_access_matches_legacy(matrix, db_session):
    from fastapi import HTTPException

    from app.core.school_access import resolve_staff_access
    from app.users.schemas import UserResponse

    for u in matrix["users"]:
        try:
            old = await legacy.resolve_staff_access(u, db_session)
            expected = (
                old.school_id,
                None if old.class_ids is None else set(old.class_ids),
            )
        except legacy.Denied:
            expected = "denied"
        db_session.info.pop("authz_engine", None)
        try:
            new = await resolve_staff_access(UserResponse.model_validate(u), db_session)
            actual = (
                new.school_id,
                None if new.class_ids is None else set(new.class_ids),
            )
        except HTTPException as exc:
            assert exc.status_code == 403
            actual = "denied"
        assert actual == expected, (u.role, u.email, expected, actual)
