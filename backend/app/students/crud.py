import base64
import json

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

import app.core.database as db
from app.core.models import School, SchoolClass, Student, User
from app.students.schemas import (
    StudentCreate,
    StudentFilterParams,
    StudentListItemResponse,
    StudentUpdate,
)
from app.users.crud import ensure_email_available


async def get_student_by_user_id(user_id: str, session: AsyncSession | None = None):
    """Get student by user ID with user data and auto-cascade school affiliation if needed"""

    async def _do_get(s: AsyncSession):
        stmt = (
            select(Student)
            .where(Student.userId == user_id)
            .options(
                selectinload(Student.user),
                selectinload(Student.schoolClass),
                selectinload(Student.school),
            )
        )
        student = (await s.execute(stmt)).scalar_one_or_none()
        if student:
            if getattr(student, "schoolClass", None):
                if not student.schoolId and student.schoolClass.schoolId:
                    student.schoolId = student.schoolClass.schoolId
                    await s.commit()
                    await s.refresh(student)
        return student

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def get_student_by_id(student_id: str, session: AsyncSession | None = None):
    """Get student by primary ID with user data and auto-cascade school affiliation if needed"""

    async def _do_get(s: AsyncSession):
        stmt = (
            select(Student)
            .where(Student.id == student_id)
            .options(
                selectinload(Student.user),
                selectinload(Student.schoolClass),
                selectinload(Student.school),
            )
        )
        student = (await s.execute(stmt)).scalar_one_or_none()
        if student:
            if getattr(student, "schoolClass", None):
                if not student.schoolId and student.schoolClass.schoolId:
                    student.schoolId = student.schoolClass.schoolId
                    await s.commit()
                    await s.refresh(student)
        return student

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


STUDENT_LIST_HARD_CAP = 5000


def encode_student_cursor(roll_no: str, student_id: str) -> str:
    raw = json.dumps([roll_no, student_id]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_student_cursor(cursor: str) -> tuple[str, str]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        roll_no, student_id = json.loads(base64.urlsafe_b64decode(padded))
        return str(roll_no), str(student_id)
    except Exception as exc:
        raise ValueError("Invalid cursor") from exc


def _contains(column, value: str):
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.ilike(f"%{escaped}%", escape="\\")


async def get_students(
    filters: StudentFilterParams,
    session: AsyncSession | None = None,
    *,
    limit: int | None = None,
    cursor: str | None = None,
) -> tuple[list[StudentListItemResponse], str | None]:
    """List students; every filter and the page boundary run in SQL.

    Keyset pagination on (rollNo, id): pass ``limit`` (and the returned
    cursor) to page; without ``limit`` the full scoped list is returned up to
    a hard safety cap. Returns (items, next_cursor).
    """

    async def _do_get_all(s: AsyncSession):
        stmt = (
            select(Student, User, SchoolClass, School)
            .join(User, User.id == Student.userId)
            .join(SchoolClass, SchoolClass.id == Student.classId)
            .join(School, School.id == Student.schoolId)
        )
        if filters.scopeSchoolId:
            stmt = stmt.where(Student.schoolId == filters.scopeSchoolId)
        if filters.scopeClassId:
            stmt = stmt.where(Student.classId == filters.scopeClassId)
        if filters.scopeClassIds is not None:
            stmt = stmt.where(Student.classId.in_(filters.scopeClassIds))
        if filters.scopeUserId is not None:
            stmt = stmt.where(Student.userId == filters.scopeUserId)
        for value, column in (
            (filters.rollNo, Student.rollNo),
            (filters.name, User.name),
            (filters.email, User.email),
            (filters.classYear, SchoolClass.year),
            (filters.section, SchoolClass.section),
            (filters.schoolName, School.name),
            (filters.schoolCode, School.schoolCode),
        ):
            if value:
                stmt = stmt.where(_contains(column, value))
        if cursor:
            after_roll, after_id = decode_student_cursor(cursor)
            stmt = stmt.where(tuple_(Student.rollNo, Student.id) > (after_roll, after_id))
        page = min(max(1, limit), 500) if limit is not None else STUDENT_LIST_HARD_CAP
        stmt = stmt.order_by(Student.rollNo, Student.id).limit(page + 1)

        rows = (await s.execute(stmt)).all()
        has_more = len(rows) > page
        rows = rows[:page]
        results = [
            StudentListItemResponse(
                id=student.id,
                userId=student.userId,
                rollNo=student.rollNo,
                classId=student.classId,
                className=school_class.name,
                schoolId=student.schoolId,
                schoolName=school.name,
                name=user.name or "",
                email=user.email or "",
                phoneNo=user.phoneNo,
            )
            for student, user, school_class, school in rows
        ]
        next_cursor = (
            encode_student_cursor(rows[-1][0].rollNo, rows[-1][0].id)
            if has_more and rows
            else None
        )
        return results, next_cursor

    if session:
        return await _do_get_all(session)
    async with db.get_session() as s:
        return await _do_get_all(s)


async def get_students_by_class_id(class_id: str, session: AsyncSession | None = None):
    """Get all students for a given class ID"""

    async def _do_get(s: AsyncSession):
        stmt = (
            select(Student)
            .where(Student.classId == class_id)
            .options(
                selectinload(Student.user),
                selectinload(Student.schoolClass),
                selectinload(Student.school),
            )
        )
        students = (await s.execute(stmt)).scalars().all()
        return students

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def create_student(
    student_data: StudentCreate, session: AsyncSession | None = None
):
    """Create student record"""
    computed_parent_name = (
        student_data.parentName
        or student_data.fatherName
        or student_data.motherName
        or student_data.guardianName
        or ""
    )
    computed_parent_email = (
        student_data.parentEmail
        or student_data.fatherEmail
        or student_data.motherEmail
        or student_data.guardianEmail
        or ""
    )

    async def _do_create(s: AsyncSession):
        student = Student(
            userId=student_data.userId,
            rollNo=student_data.rollNo,
            parentName=computed_parent_name,
            parentEmail=computed_parent_email,
            fatherName=student_data.fatherName,
            fatherEmail=student_data.fatherEmail,
            fatherPhoneNo=student_data.fatherPhoneNo,
            motherName=student_data.motherName,
            motherEmail=student_data.motherEmail,
            motherPhoneNo=student_data.motherPhoneNo,
            guardianName=student_data.guardianName,
            guardianRelation=student_data.guardianRelation,
            guardianEmail=student_data.guardianEmail,
            guardianPhoneNo=student_data.guardianPhoneNo,
            schoolId=student_data.schoolId,
            classId=student_data.classId,
        )
        s.add(student)
        await s.commit()
        await s.refresh(student)

        stmt = (
            select(Student)
            .where(Student.userId == student_data.userId)
            .options(selectinload(Student.user), selectinload(Student.schoolClass))
        )
        res = (await s.execute(stmt)).scalar_one_or_none()
        return res

    if session:
        return await _do_create(session)
    async with db.get_session() as s:
        return await _do_create(s)


async def update_student(
    user_id: str, student_data: StudentUpdate, session: AsyncSession | None = None
):
    """Update student record and associated user data"""
    update_dict = student_data.model_dump(exclude_unset=True)
    user_data = update_dict.pop("user", None)

    # Roll number, schoolId, and classId are strictly immutable once assigned by school administration
    update_dict.pop("rollNo", None)
    update_dict.pop("schoolId", None)
    update_dict.pop("classId", None)

    async def _do_update(s: AsyncSession):
        if user_data and user_data.get("email"):
            await ensure_email_available(s, user_id, user_data["email"])
        if user_data:
            user_stmt = select(User).where(User.id == user_id)
            user = (await s.execute(user_stmt)).scalar_one_or_none()
            if user:
                for k, v in user_data.items():
                    setattr(user, k, v)

        if update_dict:
            student_stmt = select(Student).where(Student.userId == user_id)
            student = (await s.execute(student_stmt)).scalar_one_or_none()
            if student:
                for k, v in update_dict.items():
                    setattr(student, k, v)

        await s.commit()

        stmt = (
            select(Student)
            .where(Student.userId == user_id)
            .options(selectinload(Student.user), selectinload(Student.schoolClass))
        )
        res = (await s.execute(stmt)).scalar_one_or_none()
        return res

    if session:
        return await _do_update(session)
    async with db.get_session() as s:
        return await _do_update(s)


async def delete_student(user_id: str, session: AsyncSession | None = None):
    """Delete student record"""

    async def _do_delete(s: AsyncSession):
        stmt = select(Student).where(Student.userId == user_id)
        student = (await s.execute(stmt)).scalar_one_or_none()
        if student:
            await s.delete(student)
            await s.commit()
            return student
        return None

    if session:
        return await _do_delete(session)
    async with db.get_session() as s:
        return await _do_delete(s)
