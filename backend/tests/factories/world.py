"""Two-school fixture world for authorization-matrix tests."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import (
    Exam,
    Role,
    School,
    SchoolClass,
    Student,
    Teacher,
    User,
)
from tests.factories.class_factory import create_class_factory
from tests.factories.exam_factory import create_exam_factory
from tests.factories.school_factory import create_school_factory
from tests.factories.student_factory import create_student_factory
from tests.factories.teacher_factory import (
    assign_teacher_to_class_factory,
    create_teacher_factory,
)
from tests.factories.user_factory import create_user_factory


@dataclass
class SchoolWorld:
    """One school: owner principal, a teacher assigned to class_a only, a student."""

    school: School
    principal_user: User
    teacher_user: User
    teacher: Teacher
    class_a: SchoolClass  # taught by `teacher`
    class_b: SchoolClass  # not taught by `teacher`
    student_user: User
    student: Student
    exam: Exam  # published, owned by `teacher`


async def build_school_world(session: AsyncSession, tag: str) -> SchoolWorld:
    suffix = f"{tag}{uuid.uuid4().hex[:4]}".lower()
    principal_user = await create_user_factory(
        session, role=Role.PRINCIPAL, email=f"principal.{suffix}@test.dev"
    )
    school = await create_school_factory(
        session, creator_user=principal_user, school_code=f"SCH-{suffix.upper()}"
    )
    teacher_user = await create_user_factory(
        session, role=Role.TEACHER, email=f"teacher.{suffix}@test.dev"
    )
    teacher = await create_teacher_factory(session, user=teacher_user, school=school)
    class_a = await create_class_factory(
        session, school=school, name=f"A {suffix}", section=f"A-{suffix}"
    )
    class_b = await create_class_factory(
        session, school=school, name=f"B {suffix}", section=f"B-{suffix}"
    )
    await assign_teacher_to_class_factory(session, teacher=teacher, school_class=class_a)
    student_user = await create_user_factory(
        session, role=Role.STUDENT, email=f"student.{suffix}@test.dev"
    )
    student = await create_student_factory(
        session, user=student_user, school_class=class_a
    )
    exam = await create_exam_factory(session, teacher=teacher, name=f"Exam {suffix}")
    return SchoolWorld(
        school=school,
        principal_user=principal_user,
        teacher_user=teacher_user,
        teacher=teacher,
        class_a=class_a,
        class_b=class_b,
        student_user=student_user,
        student=student,
        exam=exam,
    )
