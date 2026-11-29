"""Request, model-output and draft schemas for teacher question generation."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

GenType = Literal["MULTIPLE_CHOICE", "TRUE_FALSE", "SHORT_ANSWER", "ESSAY"]
Difficulty = Literal["EASY", "MEDIUM", "HARD"]
SUBJECTIVE = {"SHORT_ANSWER", "ESSAY"}


class QuestionGenerationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    examId: str = Field(min_length=1, max_length=64)
    topic: str = Field(min_length=3, max_length=300)
    count: int = Field(default=5, ge=1, le=10)
    questionTypes: list[GenType] = Field(default_factory=lambda: ["MULTIPLE_CHOICE"], min_length=1, max_length=4)
    difficulty: Difficulty = "MEDIUM"
    marksPerQuestion: int | None = Field(default=None, ge=1, le=20)
    sourceText: str | None = Field(default=None, max_length=12000)


class GeneratedOption(BaseModel):
    model_config = ConfigDict(extra="ignore")
    text: str = Field(min_length=1, max_length=500)
    isCorrect: bool


class GeneratedRubricItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    criterion: str = Field(min_length=1, max_length=200)
    marks: float = Field(gt=0, le=20)
    description: str | None = Field(default="", max_length=1000)


class GeneratedQuestion(BaseModel):
    model_config = ConfigDict(extra="ignore")
    questionType: GenType
    text: str = Field(min_length=5, max_length=2000)
    marks: int = Field(default=1, ge=1, le=20)
    difficulty: Difficulty = "MEDIUM"
    options: list[GeneratedOption] = Field(default_factory=list, max_length=8)
    referenceAnswer: str | None = Field(default=None, max_length=4000)
    explanation: str | None = Field(default=None, max_length=2000)
    gradingRubric: list[GeneratedRubricItem] | None = Field(default=None, max_length=12)

    @field_validator("marks", mode="before")
    @classmethod
    def _round_marks(cls, value: object) -> object:
        return round(value) if isinstance(value, float) else value


class GeneratedQuestionSet(BaseModel):
    model_config = ConfigDict(extra="ignore")
    questions: list[GeneratedQuestion] = Field(default_factory=list, max_length=12)
    warnings: list[str] = Field(default_factory=list, max_length=20)


class DraftOption(BaseModel):
    text: str
    isCorrect: bool


class RubricItem(BaseModel):
    criterion: str
    marks: float
    description: str = ""


class QuestionDraft(BaseModel):
    draftId: str
    questionType: GenType
    text: str
    marks: int
    difficulty: Difficulty
    options: list[DraftOption]
    referenceAnswer: str | None
    explanation: str | None
    gradingRubric: list[RubricItem] | None
    topic: str
    warnings: list[str] = Field(default_factory=list)


class QuestionGenerationResponse(BaseModel):
    drafts: list[QuestionDraft]
    warnings: list[str]
    provider: str | None
    requestId: str
