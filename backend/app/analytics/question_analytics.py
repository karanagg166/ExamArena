"""Question-level ("item") analytics for one exam.

For every question: how many finished attempts answered or skipped it, how
many got it right, the mean score, and how often each option was picked, so a
teacher can spot the hardest questions and the most tempting wrong answer.
"""

from __future__ import annotations

from collections import defaultdict

from fastapi import HTTPException, status
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analytics.constants import FINISHED_ATTEMPT_STATUSES
from app.analytics.schemas import (
    ExamQuestionAnalyticsResponse,
    QuestionAnalyticsItem,
    QuestionOptionPick,
)
from app.core.models import (
    Correctness,
    Exam,
    Question,
    Role,
    SelectedOption,
    StudentExam,
    StudentExamAnswer,
)
from app.exams.permissions import can_manage_exam
from app.users.schemas import UserResponse


async def get_exam_question_analytics(
    exam_id: str, current_user: UserResponse, session: AsyncSession
) -> ExamQuestionAnalyticsResponse:
    exam = (
        await session.execute(
            select(Exam)
            .where(Exam.id == exam_id)
            .options(selectinload(Exam.questions).selectinload(Question.options))
        )
    ).scalar_one_or_none()
    if not exam:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exam not found")
    if current_user.role != Role.ADMIN and not await can_manage_exam(current_user, exam, session):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access analytics for this exam",
        )

    finished = and_(
        StudentExam.examId == exam_id, StudentExam.status.in_(FINISHED_ATTEMPT_STATUSES)
    )
    finished_attempts = int(
        await session.scalar(select(func.count()).select_from(StudentExam).where(finished)) or 0
    )
    answers = await _answer_rows(session, finished)
    picks = await _option_picks(session, finished)

    questions = sorted(exam.questions, key=lambda q: (q.questionNumber, q.id))
    return ExamQuestionAnalyticsResponse(
        examId=exam_id,
        finishedAttempts=finished_attempts,
        questions=[
            _question_item(q, answers.get(q.id, []), picks.get(q.id, {}), finished_attempts)
            for q in questions
        ],
    )


async def _answer_rows(session: AsyncSession, finished) -> dict[str, list[tuple]]:
    """(answered, isCorrect, marksAwarded) per answer, grouped by question."""
    has_option = (
        select(SelectedOption.id)
        .where(SelectedOption.studentExamAnswerId == StudentExamAnswer.id)
        .exists()
    )
    answered = has_option | (func.length(func.trim(func.coalesce(StudentExamAnswer.textAnswer, ""))) > 0)
    rows = await session.execute(
        select(
            StudentExamAnswer.questionId,
            answered.label("answered"),
            StudentExamAnswer.isCorrect,
            StudentExamAnswer.marksAwarded,
        )
        .join(StudentExam, StudentExam.id == StudentExamAnswer.studentExamId)
        .where(finished)
    )
    grouped: dict[str, list[tuple]] = defaultdict(list)
    for question_id, is_answered, correctness, marks in rows.all():
        grouped[question_id].append((bool(is_answered), correctness, marks))
    return grouped


async def _option_picks(session: AsyncSession, finished) -> dict[str, dict[str, int]]:
    rows = await session.execute(
        select(StudentExamAnswer.questionId, SelectedOption.optionId, func.count())
        .join(StudentExamAnswer, StudentExamAnswer.id == SelectedOption.studentExamAnswerId)
        .join(StudentExam, StudentExam.id == StudentExamAnswer.studentExamId)
        .where(finished)
        .group_by(StudentExamAnswer.questionId, SelectedOption.optionId)
    )
    picks: dict[str, dict[str, int]] = defaultdict(dict)
    for question_id, option_id, count in rows.all():
        picks[question_id][option_id] = int(count)
    return picks


def _question_item(
    question: Question,
    answers: list[tuple],
    picks: dict[str, int],
    finished_attempts: int,
) -> QuestionAnalyticsItem:
    answered = [a for a in answers if a[0]]
    correct = sum(1 for _, c, _ in answered if c == Correctness.FULLY_CORRECT)
    partial = sum(1 for _, c, _ in answered if c == Correctness.PARTIALLY_CORRECT)
    graded_marks = [m for _, _, m in answered if m is not None]
    pending = len(answered) - len(graded_marks)
    skipped = max(0, finished_attempts - len(answered))

    scored = len(graded_marks) + skipped
    marks = float(question.marks or 0)
    average = None
    if scored and marks > 0:
        average = round(100.0 * max(0.0, sum(graded_marks)) / (scored * marks), 2)
    graded_answered = len(graded_marks)
    correct_rate = round(100.0 * correct / graded_answered, 2) if graded_answered else None

    return QuestionAnalyticsItem(
        questionId=question.id,
        questionNumber=question.questionNumber,
        text=question.text,
        questionType=str(getattr(question.questionType, "value", question.questionType)),
        marks=marks,
        answeredCount=len(answered),
        skippedCount=skipped,
        correctCount=correct,
        partialCount=partial,
        pendingCount=pending,
        correctRate=correct_rate,
        averageScorePercent=average,
        options=[
            QuestionOptionPick(
                optionId=option.id,
                text=option.text,
                isCorrect=bool(option.isCorrect),
                pickedCount=picks.get(option.id, 0),
            )
            for option in sorted(question.options or [], key=lambda o: (o.optionNumber, o.id))
        ],
    )
