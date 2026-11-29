"""Verbatim copies of the pre-ReBAC authorization rules (parity oracle).

These mirror, line for line, the decision logic that lived in
exams/permissions.py (can_manage_exam), exams/access.py, core/school_access.py,
attempts/router.py, course_materials/permissions.py + crud visibility and
join_requests/router.py before they were migrated to app.core.authz. Only data
loading is adapted to use the test session.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.models import (
    ClassJoinRequest,
    CourseMaterial,
    Exam,
    Principal,
    Role,
    School,
    SchoolClass,
    Student,
    StudentExam,
    Teacher,
    TeacherClass,
    User,
)


class Denied(Exception):
    pass


@dataclass(frozen=True)
class SchoolAccess:
    school_id: str
    class_ids: tuple[str, ...] | None

    def permits(self, school_id: str, class_id: str) -> bool:
        return self.school_id == school_id and (
            self.class_ids is None or class_id in self.class_ids
        )


async def _teacher(session: AsyncSession, user_id: str) -> Teacher | None:
    return await session.scalar(select(Teacher).where(Teacher.userId == user_id))


async def _student(session: AsyncSession, user_id: str) -> Student | None:
    return await session.scalar(select(Student).where(Student.userId == user_id))


async def _exam(session: AsyncSession, exam_id: str) -> Exam:
    return (
        await session.execute(
            select(Exam).where(Exam.id == exam_id).options(selectinload(Exam.teacher))
        )
    ).scalar_one()


def can_manage_exam(user: User, teacher, exam) -> bool:
    if user.role == Role.ADMIN:
        return True
    if not teacher or not exam.teacher:
        return False
    if exam.teacher.id == teacher.id:
        return True
    return bool(
        user.role == Role.PRINCIPAL
        and teacher.schoolId
        and exam.teacher.schoolId == teacher.schoolId
    )


async def exam_manage(session, user: User, exam_id: str) -> bool:
    return can_manage_exam(
        user, await _teacher(session, user.id), await _exam(session, exam_id)
    )


async def exam_view_metadata(session, user: User, exam_id: str) -> bool:
    exam = await _exam(session, exam_id)
    if user.role == Role.ADMIN:
        return True
    exam_school_id = exam.teacher.schoolId if exam.teacher else None
    if user.role == Role.STUDENT:
        student = await _student(session, user.id)
        return bool(
            student
            and exam.isPublished
            and (exam_school_id is None or student.schoolId == exam_school_id)
        )
    teacher = await _teacher(session, user.id)
    if can_manage_exam(user, teacher, exam):
        return True
    return bool(
        teacher
        and exam.isPublished
        and teacher.schoolId
        and teacher.schoolId == exam_school_id
    )


async def resolve_staff_access(user: User, session) -> SchoolAccess:
    row = (
        await session.execute(
            select(User.role, Teacher.id, Teacher.schoolId)
            .outerjoin(Teacher, Teacher.userId == User.id)
            .where(User.id == user.id)
        )
    ).one_or_none()
    if row is None or row.role not in (Role.TEACHER, Role.PRINCIPAL, Role.ADMIN):
        raise Denied
    if row.role == Role.PRINCIPAL:
        owned = await session.scalar(
            select(School.id).where(School.createdBy == user.id)
        )
        if owned is not None:
            return SchoolAccess(owned, None)
        principal_school = await session.scalar(
            select(Principal.schoolId).where(Principal.teacherId == row.id)
        )
        if not principal_school or principal_school != row.schoolId:
            raise Denied
    if not row.schoolId:
        raise Denied
    if row.role in (Role.PRINCIPAL, Role.ADMIN):
        return SchoolAccess(row.schoolId, None)
    assigned = select(TeacherClass.classId).where(TeacherClass.teacherId == row.id)
    class_ids = (
        await session.scalars(
            select(SchoolClass.id).where(
                SchoolClass.schoolId == row.schoolId,
                or_(SchoolClass.teacherId == row.id, SchoolClass.id.in_(assigned)),
            )
        )
    ).all()
    return SchoolAccess(row.schoolId, tuple(class_ids))


async def class_staff_access(session, user: User, class_id: str) -> bool:
    school_id = await session.scalar(
        select(SchoolClass.schoolId).where(SchoolClass.id == class_id)
    )
    try:
        return (await resolve_staff_access(user, session)).permits(school_id, class_id)
    except Denied:
        return False


async def school_administer(session, user: User, school_id: str) -> bool:
    try:
        access = await resolve_staff_access(user, session)
    except Denied:
        return False
    return access.school_id == school_id and access.class_ids is None


async def school_manage(session, user: User, school_id: str) -> bool:
    if user.role == Role.ADMIN:
        return True
    if user.role != Role.PRINCIPAL:
        return False
    return await school_administer(session, user, school_id)


async def attempt_view(session, user: User, attempt_id: str) -> bool:
    attempt = await session.get(StudentExam, attempt_id)
    if user.role == Role.STUDENT:
        student = await _student(session, user.id)
        return bool(student and attempt.studentId == student.id)
    if user.role == Role.ADMIN:
        return True
    if user.role in (Role.TEACHER, Role.PRINCIPAL):
        teacher = await _teacher(session, user.id)
        if not teacher:
            return False
        return can_manage_exam(user, teacher, await _exam(session, attempt.examId))
    return False


async def material_view(session, user: User, material_id: str) -> bool:
    material = await session.get(CourseMaterial, material_id)
    if user.role in (Role.TEACHER, Role.PRINCIPAL, Role.ADMIN):
        try:
            access = await resolve_staff_access(user, session)
        except Denied:
            return False
        school_id, class_ids = access.school_id, access.class_ids
    elif user.role == Role.STUDENT:
        student = await _student(session, user.id)
        if not student or not student.schoolId or not student.classId:
            return False
        found = await session.scalar(
            select(SchoolClass.id).where(
                SchoolClass.id == student.classId,
                SchoolClass.schoolId == student.schoolId,
            )
        )
        if found is None:
            return False
        school_id, class_ids = student.schoolId, (student.classId,)
    else:
        return False
    # crud.get_course_material_by_id visibility
    if material.schoolId != school_id:
        return False
    return (
        class_ids is None or material.classId is None or material.classId in class_ids
    )


async def join_request_decide(session, user: User, request_id: str) -> bool:
    request = await session.get(ClassJoinRequest, request_id)
    school_class = await session.get(SchoolClass, request.classId)
    if user.role not in (Role.TEACHER, Role.PRINCIPAL, Role.ADMIN):
        return False
    if user.role == Role.ADMIN:
        return True
    try:
        access = await resolve_staff_access(user, session)
    except Denied:
        return False
    return access.school_id == school_class.schoolId and access.permits(
        school_class.schoolId, school_class.id
    )
