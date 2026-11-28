"""Builds a small two-school world for AI API authorization tests."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import (
    AuditLog,
    GradingStatus,
    QuestionType,
    Role,
    StudentExamStatus,
)
from tests.factories import (
    assign_teacher_to_class_factory,
    create_attempt_answer_factory,
    create_attempt_factory,
    create_class_factory,
    create_exam_factory,
    create_question_factory,
    create_school_factory,
    create_student_factory,
    create_teacher_factory,
    create_user_factory,
)

RELEASED_ANSWER = "Mitochondria release energy through respiration"
UNRELEASED_ANSWER = "Chlorophyll absorbs sunlight for photosynthesis"


@dataclass
class School:
    teacher_user: Any
    teacher: Any
    klass: Any
    student_user: Any
    student: Any
    released_exam: Any
    unreleased_exam: Any
    attempt: Any
    essay_answer: Any


async def build_school(db: AsyncSession, tag: str) -> School:
    suffix = uuid4().hex[:6]
    school = await create_school_factory(db, school_code=f"AI-{tag}-{suffix}")
    teacher_user = await create_user_factory(db, role=Role.TEACHER, email=f"t.{tag}.{suffix}@test.dev")
    teacher = await create_teacher_factory(db, user=teacher_user, school=school)
    klass = await create_class_factory(db, school=school, teacher=teacher)
    await assign_teacher_to_class_factory(db, teacher=teacher, school_class=klass)
    student_user = await create_user_factory(
        db, role=Role.STUDENT, email=f"s.{tag}.{suffix}@test.dev", name=f"Asha {tag}"
    )
    student = await create_student_factory(db, user=student_user, school=school, school_class=klass)
    past = datetime.now(UTC) - timedelta(days=3)

    released = await create_exam_factory(
        db, teacher=teacher, name=f"Biology {tag}", scheduled_at=past, is_results_released=True, max_marks=10
    )
    mcq = await create_question_factory(
        db, exam=released, text="What do mitochondria do?", marks=5,
        options_data=[{"text": RELEASED_ANSWER, "isCorrect": True}, {"text": "Store water", "isCorrect": False}],
    )
    essay = await create_question_factory(
        db, exam=released, question_number=2, text="Explain photosynthesis.", marks=5,
        question_type=QuestionType.ESSAY, explanation=None,
    )
    essay.referenceAnswer = "Plants use light, water and carbon dioxide to make glucose and oxygen."
    essay.gradingRubric = [
        {"criterion": "Inputs", "marks": 3, "description": "light, water, carbon dioxide"},
        {"criterion": "Outputs", "marks": 2, "description": "glucose and oxygen"},
    ]
    attempt = await create_attempt_factory(
        db, exam=released, student=student, status=StudentExamStatus.SUBMITTED,
        marks_obtained=6, submitted_at=past + timedelta(minutes=30),
    )
    await create_attempt_answer_factory(db, attempt=attempt, question=mcq, marks_awarded=5,
                                        grading_status=GradingStatus.AUTO_GRADED)
    essay_answer = await create_attempt_answer_factory(
        db, attempt=attempt, question=essay, text_answer="Plants use light and water to make glucose.",
        marks_awarded=1, grading_status=GradingStatus.PENDING,
    )

    unreleased = await create_exam_factory(
        db, teacher=teacher, name=f"Chemistry {tag}", scheduled_at=past, is_results_released=False
    )
    hidden = await create_question_factory(
        db, exam=unreleased, text="Which pigment absorbs light?",
        options_data=[{"text": UNRELEASED_ANSWER, "isCorrect": True}, {"text": "Keratin", "isCorrect": False}],
    )
    pending = await create_attempt_factory(
        db, exam=unreleased, student=student, status=StudentExamStatus.SUBMITTED, marks_obtained=1,
        submitted_at=past,
    )
    await create_attempt_answer_factory(db, attempt=pending, question=hidden, marks_awarded=1)
    for kind in ("TAB_SWITCH", "TAB_SWITCH", "FULLSCREEN_EXIT"):
        db.add(AuditLog(action="PROCTORING_VIOLATION", resourceType="PROCTORING", resourceId=attempt.id,
                        actorId=student_user.id, metadata_={"violationType": kind},
                        timestamp=past + timedelta(minutes=5)))
    await db.flush()
    return School(teacher_user, teacher, klass, student_user, student, released, unreleased, attempt, essay_answer)


async def start_active_attempt(db: AsyncSession, world: School) -> None:
    live = await create_exam_factory(db, teacher=world.teacher, name="Live quiz", scheduled_at=datetime.now(UTC))
    await create_attempt_factory(db, exam=live, student=world.student, status=StudentExamStatus.IN_PROGRESS)
