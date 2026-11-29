import pytest
from pydantic import ValidationError

from app.questions.schemas import QuestionCreateRequest


def test_valid_rubric_preserves_decimal_marks_and_normalizes_labels():
    result = QuestionCreateRequest(
        text="Design a reliable ticket reservation flow.",
        questionType="ESSAY",
        marks=5,
        gradingRubric=[
            {"criterion": " Locking ", "marks": 2.75},
            {"criterion": "Retry handling", "marks": 2.25},
        ],
    )
    assert result.gradingRubric[0]["criterion"] == "Locking"
    assert result.gradingRubric[0]["marks"] == 2.75


@pytest.mark.parametrize("rubric", [
    [{"criterion": "Transactions", "marks": 4}],
    [{"criterion": "Consistency", "marks": 6}],
    [{"criterion": "Transactions", "marks": 3}, {"criterion": "transactions", "marks": 2}],
    [{"criterion": "Transactions", "marks": float("inf")}],
    [{"criterion": "", "marks": 5}],
    [{"criterion": "Transactions", "marks": True}],
])
def test_invalid_rubrics_are_rejected_for_new_questions(rubric):
    with pytest.raises(ValidationError):
        QuestionCreateRequest(text="Explain locking.", questionType="ESSAY", marks=5, gradingRubric=rubric)
