from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.questions.schemas import (
    QuestionCreateRequest,
    QuestionResponse,
    QuestionUpdateRequest,
)
from app.sections.schemas import SectionResponse


class ExamType(StrEnum):
    MIDTERM = "MIDTERM"
    FINAL = "FINAL"
    QUIZ = "QUIZ"
    ASSIGNMENT = "ASSIGNMENT"
    MOCK = "MOCK"
    # Competitive-exam formats (typically +4/-1 marking) and free-form.
    JEE_MAINS = "JEE_MAINS"
    NEET = "NEET"
    CUSTOM = "CUSTOM"


class Subject(StrEnum):
    MATHS = "MATHS"
    SCIENCE = "SCIENCE"
    HISTORY = "HISTORY"
    LITERATURE = "LITERATURE"
    ART = "ART"
    MUSIC = "MUSIC"
    PHYSICAL_EDUCATION = "PHYSICAL_EDUCATION"


class ExamBase(BaseModel):
    name: str
    description: str
    scheduledAt: datetime
    duration: int = Field(ge=5)
    maxMarks: int = Field(default=0, ge=0)
    instructions: str | None = None
    isPublished: bool = False
    isPublic: bool = True
    isResultsReleased: bool = False
    negativeMarking: bool = False
    negativeMarks: float = Field(default=0.0, ge=0)
    subject: str | None = None
    type: ExamType
    examCode: str | None = None
    accessPassword: str | None = None
    hasAccessPassword: bool = False
    questionCount: int | None = None

    @field_validator("name", "description")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value cannot be empty")
        return cleaned


class ExamCreateRequest(ExamBase):
    questions: list[QuestionCreateRequest] | None = None


class ExamUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    scheduledAt: datetime | None = None
    duration: int | None = Field(default=None, ge=5)
    maxMarks: int | None = Field(default=None, ge=0)
    instructions: str | None = None
    isPublished: bool | None = None
    isPublic: bool | None = None
    # isResultsReleased is deliberately absent: release goes through
    # POST /exams/{id}/release-results, which checks pending grading.
    negativeMarking: bool | None = None
    negativeMarks: float | None = Field(default=None, ge=0)
    subject: str | None = None
    type: ExamType | None = None
    examCode: str | None = None
    accessPassword: str | None = None
    questions: list[QuestionUpdateRequest] | None = None

    @field_validator("name", "description")
    @classmethod
    def validate_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value cannot be empty")
        return cleaned


class SchoolInfo(BaseModel):
    id: str
    name: str = "School"
    model_config = ConfigDict(from_attributes=True)


class UserInfo(BaseModel):
    name: str = "Teacher"
    model_config = ConfigDict(from_attributes=True)


class TeacherInfo(BaseModel):
    id: str
    schoolId: str | None = None
    user: UserInfo | None = None
    school: SchoolInfo | None = None
    model_config = ConfigDict(from_attributes=True)


class ExamResponse(ExamBase):
    id: str
    examCode: str
    createdAt: datetime
    updatedAt: datetime
    teacher: TeacherInfo | None = None
    sections: list[SectionResponse] | None = None
    questions: list[QuestionResponse] | None = None
    hasAccessPassword: bool = False
    accessPassword: str | None = None
    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="after")
    def sanitize_sensitive_fields(self):
        # Determine whether a password was configured
        if self.accessPassword:
            self.hasAccessPassword = True
        # NEVER return accessPassword or its hash in API responses
        self.accessPassword = None
        return self


class StudentExamListItemResponse(ExamResponse):
    studentStatus: str | None = None
    attemptId: str | None = None
    model_config = ConfigDict(from_attributes=True)
