from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.sections.schemas import SectionCreateRequest, SectionResponse


def _row(**overrides):
    base = {
        "id": "sec-1",
        "examId": "exam-1",
        "name": "Physics",
        "questionType": "SHORT_ANSWER",
        "marksPerQuestion": 0,
        "sortOrder": 1,
        "createdAt": datetime.now(UTC),
        "updatedAt": datetime.now(UTC),
    }
    base.update(overrides)
    return base


def test_response_serialises_imported_section_names_and_zero_marks():
    # Regression: imported sections broke exam GET with a response 500.
    section = SectionResponse.model_validate(_row())
    assert section.name == "Physics"
    assert section.marksPerQuestion == 0


def test_create_request_still_enforces_authoring_rules():
    with pytest.raises(ValidationError):
        SectionCreateRequest(
            examId="exam-1",
            name="Physics",
            questionType="SHORT_ANSWER",
            marksPerQuestion=5,
        )
    with pytest.raises(ValidationError):
        SectionCreateRequest(
            examId="exam-1",
            name="Section A",
            questionType="SHORT_ANSWER",
            marksPerQuestion=0,
        )
