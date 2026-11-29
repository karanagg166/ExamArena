import re
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, field_validator


class QuestionType(StrEnum):
    MULTIPLE_CHOICE = "MULTIPLE_CHOICE"
    MULTIPLE_SELECT = "MULTIPLE_SELECT"
    TRUE_FALSE = "TRUE_FALSE"
    SHORT_ANSWER = "SHORT_ANSWER"
    ESSAY = "ESSAY"


SECTION_NAME_PATTERN = re.compile(r"^Section [A-Z]$")


class SectionFields(BaseModel):
    """Shape shared by section inputs and responses (no input validation)."""

    name: str
    description: str | None = None
    questionType: QuestionType
    marksPerQuestion: int
    durationMinutes: int | None = None
    negativeMarking: bool = False
    negativeMarks: float = 0.0


class SectionBase(SectionFields):
    """Validated input for teacher-authored sections."""

    @field_validator("name")
    @classmethod
    def validate_section_name(cls, v: str) -> str:
        if not SECTION_NAME_PATTERN.match(v):
            raise ValueError(
                'Section name must follow the pattern "Section A", "Section B", etc. '
                "(uppercase letter A-Z only)"
            )
        return v

    @field_validator("marksPerQuestion")
    @classmethod
    def validate_marks(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("marksPerQuestion must be greater than 0")
        return v

    @field_validator("negativeMarks")
    @classmethod
    def validate_negative_marks(cls, v: float) -> float:
        if v < 0:
            raise ValueError(
                "negativeMarks cannot be negative (specify absolute deduction value)"
            )
        return v


class SectionCreateRequest(SectionBase):
    examId: str


class SectionUpdateRequest(BaseModel):
    description: str | None = None
    questionType: QuestionType | None = None
    marksPerQuestion: int | None = None
    durationMinutes: int | None = None
    negativeMarking: bool | None = None
    negativeMarks: float | None = None

    @field_validator("marksPerQuestion")
    @classmethod
    def validate_marks(cls, v: int | None) -> int | None:
        if v is not None and v <= 0:
            raise ValueError("marksPerQuestion must be greater than 0")
        return v

    @field_validator("negativeMarks")
    @classmethod
    def validate_negative_marks(cls, v: float | None) -> float | None:
        if v is not None and v < 0:
            raise ValueError("negativeMarks cannot be negative")
        return v


class SectionResponse(SectionFields):
    # Responses must serialise every stored row. Sections created by AI import
    # or legacy data may not follow the authoring rules (e.g. "Physics"), and
    # re-validating them here turned GET /exams/{id} into a 500.
    id: str
    examId: str
    sortOrder: int
    createdAt: datetime
    updatedAt: datetime

    model_config = ConfigDict(from_attributes=True)
