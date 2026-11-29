"""Legacy exam rules over *mocked* records, for router unit tests.

Router unit tests mock crud lookups (teacher, student, exam) with fakes that
do not exist in the database, so the ReBAC engine (which reads tables) cannot
see them. These helpers decide from the mocks with the exact legacy rules;
the real engine is proven equivalent to those rules in test_rebac_parity.py.
"""

from __future__ import annotations

from app.core.models import Role
from tests.authz.legacy_oracle import can_manage_exam as legacy_can_manage_exam


def patch_exam_rules(mocker, module: str, teacher_lookup, student_lookup=None) -> None:
    async def manage(user, exam, session=None):
        teacher = await teacher_lookup(user.id)
        return legacy_can_manage_exam(user, teacher, exam)

    async def view_metadata(user, exam, session=None):
        if user.role == Role.ADMIN:
            return True
        exam_school_id = exam.teacher.schoolId if exam.teacher else None
        if user.role == Role.STUDENT:
            student = await student_lookup(user.id) if student_lookup else None
            return bool(
                student
                and exam.isPublished
                and (exam_school_id is None or student.schoolId == exam_school_id)
            )
        teacher = await teacher_lookup(user.id)
        if legacy_can_manage_exam(user, teacher, exam):
            return True
        return bool(
            teacher
            and exam.isPublished
            and teacher.schoolId
            and teacher.schoolId == exam_school_id
        )

    mocker.patch(f"{module}.can_manage_exam", side_effect=manage)
    try:
        mocker.patch(f"{module}.can_view_exam_metadata", side_effect=view_metadata)
    except AttributeError:
        pass
