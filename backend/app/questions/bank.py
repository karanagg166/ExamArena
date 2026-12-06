"""Question bank: reuse questions across the exams a teacher may manage."""

from __future__ import annotations

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.models import Exam, Question, QuestionOption, QuestionType, Teacher
from app.exams.marks import sync_exam_max_marks
from app.questions.schemas import (
    QuestionBankItem,
    QuestionDifficulty,
    QuestionResponse,
)

BANK_MAX_PAGE_SIZE = 100


def bank_scope(stmt: Select, *, teacher_id: str | None, school_id: str | None) -> Select:
    """Restrict a Question query to exams owned by a teacher or a whole school.

    Both None means unrestricted (platform admin).
    """
    stmt = stmt.join(Exam, Question.examId == Exam.id)
    if teacher_id is not None:
        return stmt.where(Exam.teacherId == teacher_id)
    if school_id is not None:
        return stmt.join(Teacher, Exam.teacherId == Teacher.id).where(
            Teacher.schoolId == school_id
        )
    return stmt


async def list_bank_questions(
    session: AsyncSession,
    *,
    teacher_id: str | None,
    school_id: str | None,
    difficulty: QuestionDifficulty | None = None,
    category: str | None = None,
    question_type: QuestionType | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[QuestionBankItem]:
    stmt = bank_scope(
        select(Question, Exam.name), teacher_id=teacher_id, school_id=school_id
    )
    if difficulty is not None:
        stmt = stmt.where(Question.difficulty == difficulty.value)
    if category and category.strip():
        stmt = stmt.where(func.lower(Question.category) == category.strip().lower())
    if question_type is not None:
        stmt = stmt.where(Question.questionType == question_type)
    if search and search.strip():
        stmt = stmt.where(Question.text.ilike(f"%{search.strip()}%"))
    stmt = (
        stmt.options(selectinload(Question.options))
        .order_by(Question.createdAt.desc(), Question.id.asc())
        .limit(min(max(limit, 1), BANK_MAX_PAGE_SIZE))
        .offset(max(offset, 0))
    )
    rows = (await session.execute(stmt)).all()
    items: list[QuestionBankItem] = []
    for question, exam_name in rows:
        item = QuestionBankItem.model_validate(question)
        item.examName = exam_name
        items.append(item)
    return items


async def list_bank_categories(
    session: AsyncSession, *, teacher_id: str | None, school_id: str | None
) -> list[str]:
    stmt = bank_scope(
        select(Question.category).distinct(),
        teacher_id=teacher_id,
        school_id=school_id,
    ).where(Question.category.is_not(None))
    categories = (await session.scalars(stmt)).all()
    return sorted({c for c in categories if c}, key=str.lower)


async def copy_bank_questions(
    session: AsyncSession,
    *,
    question_ids: list[str],
    target_exam_id: str,
    section: str | None,
    teacher_id: str | None,
    school_id: str | None,
) -> list[QuestionResponse]:
    """Clone in-scope questions (with options) into the target exam.

    Raises LookupError when any requested id is missing or out of scope, so a
    caller can never copy another school's questions by guessing ids.
    """
    wanted = list(dict.fromkeys(question_ids))
    stmt = bank_scope(
        select(Question).where(Question.id.in_(wanted)),
        teacher_id=teacher_id,
        school_id=school_id,
    ).options(selectinload(Question.options))
    sources = {q.id: q for q in (await session.scalars(stmt)).all()}
    if len(sources) != len(wanted):
        raise LookupError("Some questions were not found in your question bank")

    max_numbers: dict[str, int] = {}
    clones: list[Question] = []
    for qid in wanted:
        src = sources[qid]
        target_section = section or src.section
        if target_section not in max_numbers:
            max_numbers[target_section] = (
                await session.scalar(
                    select(func.max(Question.questionNumber)).where(
                        Question.examId == target_exam_id,
                        Question.section == target_section,
                    )
                )
                or 0
            )
        max_numbers[target_section] += 1
        clone = Question(
            examId=target_exam_id,
            section=target_section,
            questionNumber=max_numbers[target_section],
            text=src.text,
            marks=src.marks,
            imageUrl=src.imageUrl,
            wordLimit=src.wordLimit,
            explanation=src.explanation,
            referenceAnswer=src.referenceAnswer,
            gradingRubric=src.gradingRubric,
            negativeMarks=src.negativeMarks,
            difficulty=src.difficulty,
            category=src.category,
            questionType=src.questionType,
        )
        clone.options = [
            QuestionOption(
                optionNumber=opt.optionNumber,
                text=opt.text,
                isCorrect=opt.isCorrect,
                imageUrl=opt.imageUrl,
            )
            for opt in sorted(src.options or [], key=lambda o: o.optionNumber)
        ]
        session.add(clone)
        clones.append(clone)
    await sync_exam_max_marks(session, target_exam_id)
    await session.commit()

    ids = [c.id for c in clones]
    reloaded = (
        await session.scalars(
            select(Question)
            .where(Question.id.in_(ids))
            .options(selectinload(Question.options))
        )
    ).all()
    by_id = {q.id: q for q in reloaded}
    return [QuestionResponse.model_validate(by_id[i]) for i in ids]
