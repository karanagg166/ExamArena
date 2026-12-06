"""Keep ``Exam.maxMarks`` equal to the marks actually on the paper.

``maxMarks`` is the denominator of every percentage (results, exports,
analytics, pass rate). It used to be computed only when an exam was created
with inline questions, so an exam whose questions were added later through
``/questions``, the bank or an import kept its placeholder total (often 1) and
a 40-mark score showed as 4000%.
"""

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Exam, Question


async def sync_exam_max_marks(session: AsyncSession, exam_id: str | None) -> None:
    """Set the exam total to the sum of its question marks (caller commits).

    An exam with no questions keeps the total its teacher declared.
    """
    if not exam_id:
        return
    await session.flush()
    total = await session.scalar(
        select(func.coalesce(func.sum(Question.marks), 0)).where(
            Question.examId == exam_id
        )
    )
    if total and total > 0:
        await session.execute(
            update(Exam).where(Exam.id == exam_id).values(maxMarks=int(total))
        )
