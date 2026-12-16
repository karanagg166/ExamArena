"""Exercise real document extraction and review without a worker or hosted model."""

from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pytest
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import select

from app.core.config import settings
from app.core.models import Question, QuestionOption, Role
from tests.factories.exam_factory import create_exam_factory
from tests.factories.school_factory import create_school_factory
from tests.factories.teacher_factory import create_teacher_factory
from tests.factories.user_factory import create_user_factory

FIXTURES = Path(__file__).parents[1] / "fixtures"


def pdf(*lines):
    stream = BytesIO()
    canvas = Canvas(stream)
    for index, line in enumerate(lines):
        canvas.drawString(60, 750 - index * 20, line)
    canvas.save()
    return stream.getvalue()


@pytest.fixture(autouse=True)
def numbered_mode(monkeypatch):
    monkeypatch.setattr(settings, "NEXT_PUBLIC_NUMBERED_PDF_IMPORTS", True)
    monkeypatch.setattr(settings, "COHERE_API_KEY", None)
    monkeypatch.setattr(settings, "ALLOW_IN_PROCESS_IMPORT_FALLBACK", False)
    with patch(
        "arq.create_pool", side_effect=AssertionError("unexpected Redis call")
    ) as connect:
        yield
        connect.assert_not_called()


async def test_paper_and_key_require_teacher_confirmation(
    auth_client_factory, db_session
):
    principal = await create_user_factory(db_session, role=Role.PRINCIPAL)
    school = await create_school_factory(db_session, creator_user=principal)
    user = await create_user_factory(db_session, role=Role.TEACHER)
    teacher = await create_teacher_factory(db_session, user=user, school=school)
    exam = await create_exam_factory(db_session, teacher=teacher)
    await db_session.commit()
    client = await auth_client_factory(user)
    ready = await client.get("/api/health/ready")
    assert ready.json()["import_mode"] == "numbered_pdf"
    base = f"/api/v1/exams/{exam.id}"
    paper = (FIXTURES / "question_papers/simple_mcq.pdf").read_bytes()
    response = await client.post(
        base + "/question-imports",
        files={"file": ("paper.pdf", paper, "application/pdf")},
    )
    assert response.status_code == 202, response.text
    draft = response.json()
    assert draft["status"] == "NEEDS_REVIEW"
    assert len(draft["questions"]) == 2
    assert draft["questions"][0]["marks"] == 2
    stmt = select(Question).where(Question.examId == exam.id)
    assert not (await db_session.execute(stmt)).scalars().all()
    await db_session.commit()
    result = await client.post(f"/api/v1/question-imports/{draft['id']}/confirm")
    assert result.status_code == 200, result.text
    assert result.json()["createdQuestionsCount"] == 2

    response = await client.post(
        base + "/answer-key-imports",
        files={
            "file": ("key.pdf", pdf("Answer key", "1. A", "2. B"), "application/pdf")
        },
    )
    assert response.status_code == 202, response.text
    key = response.json()
    assert key["status"] == "NEEDS_REVIEW"
    result = await client.post(f"/api/v1/answer-key-imports/{key['id']}/confirm")
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "COMPLETED"
    chosen = await db_session.scalars(
        select(QuestionOption.text)
        .join(Question)
        .where(Question.examId == exam.id, QuestionOption.isCorrect.is_(True))
        .order_by(Question.questionNumber)
    )
    assert list(chosen) == ["H2O", "Mars"]
    await db_session.commit()

    bad = await client.post(
        base + "/question-imports",
        files={"file": ("image.png", b"invalid", "image/png")},
    )
    assert bad.status_code == 415


@pytest.mark.parametrize(
    "bad",
    [
        "Unnumbered paragraph",
        "1. First\n1. Duplicate",
        "1. First\n3. Missing",
        "1. Test\nA. Only option",
        "1. Test\nA. First\nC. Missing",
        "1. No score [0 marks]",
        "1(a). Ambiguous subquestion",
    ],
)
def test_invalid_papers_do_not_create_partial_drafts(bad):
    from app.ai.extraction.document import DocumentExtractionError
    from app.ai.extraction.numbered_pdf import parse_paper

    with pytest.raises(DocumentExtractionError):
        parse_paper(bad)


async def test_published_examples_and_limits():
    from app.ai.extraction.document import DocumentExtractionError
    from app.ai.extraction.numbered_pdf import parse_key, parse_paper, read_pdf

    samples = Path(__file__).resolve().parents[3] / "public/samples"
    paper = await read_pdf((samples / "questions.pdf").read_bytes(), "application/pdf")
    key = await read_pdf((samples / "answers.pdf").read_bytes(), "application/pdf")
    questions = parse_paper(paper.text).questions
    answers = parse_key(key.text).answers
    assert len(questions) == len(answers) == 2
    for question, answer, correct in zip(
        questions, answers, ["Mars", "H2O"], strict=True
    ):
        assert question.question_number == answer.question_reference
        assert [
            o.text for o in question.options if o.label in answer.selected_options
        ] == [correct]
    for content in [b"broken", b"x" * (3 * 1024 * 1024 + 1), pdf(" ")]:
        with pytest.raises(DocumentExtractionError):
            await read_pdf(content, "application/pdf")
    with pytest.raises(DocumentExtractionError):
        parse_key("1. A, A")
