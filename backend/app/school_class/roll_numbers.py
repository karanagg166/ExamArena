"""Roll-number allocation within a class.

Roll numbers are unique per class (``student_classid_rollno_key``). The class
row must be locked (``SELECT ... FOR UPDATE``) by the caller so two approvals
cannot hand out the same number.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import SchoolClass, Student


async def _taken_roll_numbers(session: AsyncSession, class_id: str) -> set[str]:
    rows = await session.scalars(select(Student.rollNo).where(Student.classId == class_id))
    return set(rows.all())


async def allocate_next_roll_no(session: AsyncSession, school_class: SchoolClass) -> str:
    """Next free number at or after ``nextRollNo``; advances the counter past it.

    Skips numbers already taken, e.g. by a teacher-assigned custom roll number.
    """
    taken = await _taken_roll_numbers(session, school_class.id)
    candidate = max(int(school_class.nextRollNo or 1), 1)
    while str(candidate) in taken:
        candidate += 1
    school_class.nextRollNo = candidate + 1
    return str(candidate)


def note_custom_roll_no(school_class: SchoolClass, roll_no: str) -> None:
    """Keep the counter ahead of a custom numeric roll number."""
    if roll_no.isdigit():
        school_class.nextRollNo = max(int(school_class.nextRollNo or 1), int(roll_no) + 1)
