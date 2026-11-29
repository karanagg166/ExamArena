"""Relation providers: every ReBAC relation is a SQL view over existing tables.

Each provider is a ``SELECT resource_id, subject_id`` over the tables that
already own the fact (Teacher.schoolId, TeacherClass, Student.classId,
Exam.teacherId, ...). The engine filters that view by resource ids (check /
expand) or by subject ids (lookup_resources) with ``IN`` lists, so there is no
tuple table to keep in sync and nothing can drift from the source of truth.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from sqlalchemy import Select, and_, exists, literal, select
from sqlalchemy.orm import aliased

from app.core.authz.engine import Pairs, RelationProvider
from app.core.authz.types import SubjectRef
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
    StudentExamAnswer,
    Teacher,
    TeacherClass,
    User,
)

PLATFORM_ID = "examarena"


@dataclass(frozen=True)
class SqlRelation:
    """A relation backed by a two-column select labelled ``rid`` / ``sid``."""

    subject_type: str
    build: Callable[[], Select]

    def _view(self):
        return self.build().subquery()

    async def by_resources(self, session, ids: Sequence[str]) -> Pairs:
        view = self._view()
        rows = await session.execute(
            select(view.c.rid, view.c.sid).where(view.c.rid.in_(list(ids)))
        )
        return [(rid, SubjectRef(self.subject_type, sid)) for rid, sid in rows]

    async def by_subjects(self, session, subjects: Sequence[SubjectRef]) -> Pairs:
        wanted = [
            s.id for s in subjects if s.type == self.subject_type and not s.relation
        ]
        if not wanted:
            return []
        view = self._view()
        rows = await session.execute(
            select(view.c.rid, view.c.sid).where(view.c.sid.in_(wanted))
        )
        return [(rid, SubjectRef(self.subject_type, sid)) for rid, sid in rows]


def _pair(rid, sid) -> Select:
    return select(rid.label("rid"), sid.label("sid"))


def _platform(model) -> SqlRelation:
    return SqlRelation("platform", lambda: _pair(model.id, literal(PLATFORM_ID)))


def _users_with_role(role_clause) -> SqlRelation:
    return SqlRelation(
        "user", lambda: _pair(literal(PLATFORM_ID), User.id).where(role_clause)
    )


def _teacher_school(role_clause) -> SqlRelation:
    return SqlRelation(
        "user",
        lambda: (
            _pair(Teacher.schoolId, Teacher.userId)
            .join(User, User.id == Teacher.userId)
            .where(Teacher.schoolId.is_not(None), role_clause)
        ),
    )


def _school_owner() -> Select:
    return (
        _pair(School.id, School.createdBy)
        .join(User, User.id == School.createdBy)
        .where(User.role == Role.PRINCIPAL)
    )


def _appointed_principal() -> Select:
    owns_school = exists().where(School.createdBy == User.id)
    return (
        _pair(Principal.schoolId, Teacher.userId)
        .join(Teacher, Teacher.id == Principal.teacherId)
        .join(User, User.id == Teacher.userId)
        .where(
            User.role == Role.PRINCIPAL,
            Principal.schoolId.is_not(None),
            Principal.schoolId == Teacher.schoolId,
            ~owns_school,
        )
    )


def _student_school(consistent_class: bool) -> Callable[[], Select]:
    def build() -> Select:
        stmt = (
            _pair(Student.schoolId, Student.userId)
            .join(User, User.id == Student.userId)
            .where(User.role == Role.STUDENT)
        )
        if consistent_class:
            stmt = stmt.join(
                SchoolClass,
                and_(
                    SchoolClass.id == Student.classId,
                    SchoolClass.schoolId == Student.schoolId,
                ),
            )
        return stmt

    return build


def _class_teacher(assigned: bool) -> Select:
    if assigned:
        stmt = (
            _pair(TeacherClass.classId, Teacher.userId)
            .join(Teacher, Teacher.id == TeacherClass.teacherId)
            .join(SchoolClass, SchoolClass.id == TeacherClass.classId)
        )
    else:
        stmt = _pair(SchoolClass.id, Teacher.userId).join(
            Teacher, Teacher.id == SchoolClass.teacherId
        )
    return stmt.join(User, User.id == Teacher.userId).where(
        User.role == Role.TEACHER, Teacher.schoolId == SchoolClass.schoolId
    )


def _class_student() -> Select:
    return (
        _pair(Student.classId, Student.userId)
        .join(User, User.id == Student.userId)
        .join(SchoolClass, SchoolClass.id == Student.classId)
        .where(User.role == Role.STUDENT, SchoolClass.schoolId == Student.schoolId)
    )


def _exam_owner() -> Select:
    return (
        _pair(Exam.id, Teacher.userId)
        .join(Teacher, Teacher.id == Exam.teacherId)
        .join(User, User.id == Teacher.userId)
        .where(User.role != Role.STUDENT)
    )


def _exam_school(published_only: bool) -> Callable[[], Select]:
    def build() -> Select:
        stmt = (
            _pair(Exam.id, Teacher.schoolId)
            .join(Teacher, Teacher.id == Exam.teacherId)
            .where(Teacher.schoolId.is_not(None))
        )
        return stmt.where(Exam.isPublished.is_(True)) if published_only else stmt

    return build


def _exam_published_platform() -> Select:
    return (
        _pair(Exam.id, literal(PLATFORM_ID))
        .join(Teacher, Teacher.id == Exam.teacherId)
        .where(Exam.isPublished.is_(True), Teacher.schoolId.is_(None))
    )


def _attempt_owner() -> Select:
    return (
        _pair(StudentExam.id, Student.userId)
        .join(Student, Student.id == StudentExam.studentId)
        .join(User, User.id == Student.userId)
        .where(User.role == Role.STUDENT)
    )


def _material(column, shared: bool) -> Callable[[], Select]:
    def build() -> Select:
        stmt = _pair(CourseMaterial.id, column)
        if shared:
            return stmt.where(CourseMaterial.classId.is_(None))
        return stmt.where(column.is_not(None))

    return build


def build_providers() -> dict[tuple[str, str], RelationProvider]:
    non_student = User.role != Role.STUDENT
    student_of = aliased(Student)
    return {
        ("platform", "admin"): _users_with_role(User.role == Role.ADMIN),
        ("platform", "student"): _users_with_role(
            and_(
                User.role == Role.STUDENT,
                exists().where(student_of.userId == User.id),
            )
        ),
        ("school", "platform"): _platform(School),
        ("school", "owner"): SqlRelation("user", _school_owner),
        ("school", "appointed_principal"): SqlRelation("user", _appointed_principal),
        ("school", "affiliated_admin"): _teacher_school(User.role == Role.ADMIN),
        ("school", "principal_teacher"): _teacher_school(User.role == Role.PRINCIPAL),
        ("school", "faculty"): _teacher_school(User.role == Role.TEACHER),
        ("school", "staff"): _teacher_school(non_student),
        ("school", "student"): SqlRelation("user", _student_school(False)),
        ("school", "enrolled_student"): SqlRelation("user", _student_school(True)),
        ("class", "school"): SqlRelation(
            "school", lambda: _pair(SchoolClass.id, SchoolClass.schoolId)
        ),
        ("class", "homeroom_teacher"): SqlRelation(
            "user", lambda: _class_teacher(False)
        ),
        ("class", "assigned_teacher"): SqlRelation(
            "user", lambda: _class_teacher(True)
        ),
        ("class", "student"): SqlRelation("user", _class_student),
        ("exam", "platform"): _platform(Exam),
        ("exam", "owner"): SqlRelation("user", _exam_owner),
        ("exam", "school"): SqlRelation("school", _exam_school(False)),
        ("exam", "published_school"): SqlRelation("school", _exam_school(True)),
        ("exam", "published_platform"): SqlRelation(
            "platform", _exam_published_platform
        ),
        ("attempt", "owner"): SqlRelation("user", _attempt_owner),
        ("attempt", "exam"): SqlRelation(
            "exam", lambda: _pair(StudentExam.id, StudentExam.examId)
        ),
        ("answer", "attempt"): SqlRelation(
            "attempt",
            lambda: _pair(StudentExamAnswer.id, StudentExamAnswer.studentExamId),
        ),
        ("course_material", "school"): SqlRelation(
            "school", _material(CourseMaterial.schoolId, shared=False)
        ),
        ("course_material", "class"): SqlRelation(
            "class", _material(CourseMaterial.classId, shared=False)
        ),
        ("course_material", "shared_in"): SqlRelation(
            "school", _material(CourseMaterial.schoolId, shared=True)
        ),
        ("join_request", "platform"): _platform(ClassJoinRequest),
        ("join_request", "requester"): SqlRelation(
            "user", lambda: _pair(ClassJoinRequest.id, ClassJoinRequest.studentUserId)
        ),
        ("join_request", "class"): SqlRelation(
            "class", lambda: _pair(ClassJoinRequest.id, ClassJoinRequest.classId)
        ),
    }


__all__ = ["PLATFORM_ID", "SqlRelation", "build_providers"]
