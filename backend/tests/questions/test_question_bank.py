"""Question bank: difficulty/category metadata, filtering, scoped reuse.

Also regressions for per-question negative marks being silently dropped and
for PATCH accepting objective questions with no/too many correct options.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.attempts.crud import _auto_grade_answers
from app.core.models import QuestionType
from tests.factories.world import build_school_world


def mcq(exam_id: str, text: str, **extra) -> dict:
    return {
        "examId": exam_id,
        "text": text,
        "marks": 4,
        "questionType": "MULTIPLE_CHOICE",
        "options": [
            {"text": "right", "optionNumber": 1, "isCorrect": True},
            {"text": "wrong", "optionNumber": 2, "isCorrect": False},
        ],
        **extra,
    }


@pytest.fixture
async def worlds(db_session):
    a = await build_school_world(db_session, "qa")
    b = await build_school_world(db_session, "qb")
    await db_session.commit()
    return a, b


@pytest.mark.asyncio
async def test_metadata_and_negative_marks_are_persisted(worlds, auth_client_factory):
    a, _ = worlds
    client = await auth_client_factory(a.teacher_user)
    created = await client.post(
        "/api/v1/questions",
        json=mcq(
            a.exam.id,
            "Speed of light?",
            difficulty="HARD",
            category="  Optics   basics ",
            negativeMarks=1.5,
        ),
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["difficulty"] == "HARD"
    assert body["category"] == "Optics basics"
    assert body["negativeMarks"] == 1.5

    patched = await client.patch(
        f"/api/v1/questions/{body['id']}", json={"difficulty": "EASY", "category": ""}
    )
    assert patched.status_code == 200
    assert patched.json()["difficulty"] == "EASY"
    assert patched.json()["category"] is None


@pytest.mark.asyncio
async def test_invalid_difficulty_is_rejected(worlds, auth_client_factory):
    a, _ = worlds
    client = await auth_client_factory(a.teacher_user)
    response = await client.post(
        "/api/v1/questions", json=mcq(a.exam.id, "Q", difficulty="IMPOSSIBLE")
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_bank_filters_and_categories(worlds, auth_client_factory):
    a, _ = worlds
    client = await auth_client_factory(a.teacher_user)
    for number, (text, difficulty, category) in enumerate(
        [
            ("Newton first law", "EASY", "Mechanics"),
            ("Lens maker formula", "HARD", "Optics"),
            ("Projectile range", "MEDIUM", "mechanics"),
        ],
        start=1,
    ):
        r = await client.post(
            "/api/v1/questions",
            json=mcq(a.exam.id, text, difficulty=difficulty, category=category,
                     questionNumber=number),
        )
        assert r.status_code == 201, r.text

    hard = (await client.get("/api/v1/questions/bank?difficulty=HARD")).json()
    assert [q["text"] for q in hard] == ["Lens maker formula"]
    assert hard[0]["examName"] == a.exam.name

    mech = (await client.get("/api/v1/questions/bank?category=MECHANICS")).json()
    assert {q["text"] for q in mech} == {"Newton first law", "Projectile range"}

    search = (await client.get("/api/v1/questions/bank?search=lens")).json()
    assert len(search) == 1

    cats = (await client.get("/api/v1/questions/bank/categories")).json()
    assert {c.lower() for c in cats} == {"mechanics", "optics"}


@pytest.mark.asyncio
async def test_bank_is_scoped_and_copy_clones_answer_key(
    worlds, auth_client_factory, db_session
):
    a, b = worlds
    owner = await auth_client_factory(a.teacher_user)
    src = (
        await owner.post("/api/v1/questions", json=mcq(a.exam.id, "Reusable", category="X"))
    ).json()

    outsider = await auth_client_factory(b.teacher_user)
    assert (await outsider.get("/api/v1/questions/bank")).json() == []
    stolen = await outsider.post(
        "/api/v1/questions/bank/copy",
        json={"examId": b.exam.id, "questionIds": [src["id"]]},
    )
    assert stolen.status_code == 404

    # Principal of school A sees the school's questions in the bank.
    principal = await auth_client_factory(a.principal_user)
    assert any(
        q["id"] == src["id"]
        for q in (await principal.get("/api/v1/questions/bank")).json()
    )

    from tests.factories.exam_factory import create_exam_factory

    target = await create_exam_factory(db_session, teacher=a.teacher, name="Target")
    await db_session.commit()
    copied = await owner.post(
        "/api/v1/questions/bank/copy",
        json={"examId": target.id, "questionIds": [src["id"]], "section": "Section B"},
    )
    assert copied.status_code == 201, copied.text
    clone = copied.json()[0]
    assert clone["id"] != src["id"]
    assert clone["examId"] == target.id
    assert clone["section"] == "Section B"
    assert clone["category"] == "X"
    assert sorted(o["isCorrect"] for o in clone["options"]) == [False, True]


@pytest.mark.asyncio
async def test_students_cannot_use_the_bank(worlds, auth_client_factory):
    a, _ = worlds
    student = await auth_client_factory(a.student_user)
    assert (await student.get("/api/v1/questions/bank")).status_code == 403


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "options",
    [
        [],
        [{"text": "a", "optionNumber": 1, "isCorrect": False}],
        [
            {"text": "a", "optionNumber": 1, "isCorrect": True},
            {"text": "b", "optionNumber": 2, "isCorrect": True},
        ],
    ],
)
async def test_patch_keeps_objective_questions_gradable(
    worlds, auth_client_factory, options
):
    a, _ = worlds
    client = await auth_client_factory(a.teacher_user)
    q = (await client.post("/api/v1/questions", json=mcq(a.exam.id, "Q"))).json()
    response = await client.patch(f"/api/v1/questions/{q['id']}", json={"options": options})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_section_id_must_belong_to_the_exam(worlds, auth_client_factory, db_session):
    from tests.factories.exam_factory import create_section_factory

    a, b = worlds
    foreign = await create_section_factory(db_session, exam=b.exam)
    await db_session.commit()
    client = await auth_client_factory(a.teacher_user)
    response = await client.post(
        "/api/v1/questions", json=mcq(a.exam.id, "Q", sectionId=foreign.id)
    )
    assert response.status_code == 422


def _graded_wrong_answer(question_neg, exam_neg):
    correct = SimpleNamespace(id="o1", isCorrect=True)
    wrong = SimpleNamespace(id="o2", isCorrect=False)
    question = SimpleNamespace(
        id="q1", marks=4, options=[correct, wrong], examSection=None,
        sectionId=None, section="General", negativeMarks=question_neg,
    )
    exam = SimpleNamespace(
        questions=[question], sections=[],
        negativeMarking=exam_neg > 0, negativeMarks=exam_neg,
    )
    answer = SimpleNamespace(
        questionId="q1", questionType=QuestionType.MULTIPLE_CHOICE,
        selectedOptions=[SimpleNamespace(optionId="o2")],
        marksAwarded=None, isCorrect=None, gradingStatus=None,
    )
    total, _ = _auto_grade_answers(SimpleNamespace(exam=exam, answers=[answer]))
    return total


def test_per_question_negative_marks_override_exam_policy():
    assert _graded_wrong_answer(question_neg=2.0, exam_neg=1.0) == -2.0
    assert _graded_wrong_answer(question_neg=None, exam_neg=1.0) == -1.0
    assert _graded_wrong_answer(question_neg=None, exam_neg=0.0) == 0.0


@pytest.mark.asyncio
async def test_duplicate_question_number_is_a_conflict_not_500(
    worlds, auth_client_factory
):
    a, _ = worlds
    client = await auth_client_factory(a.teacher_user)
    first = await client.post("/api/v1/questions", json=mcq(a.exam.id, "One"))
    second = await client.post("/api/v1/questions", json=mcq(a.exam.id, "Two"))
    assert first.status_code == 201
    assert second.status_code == 409
