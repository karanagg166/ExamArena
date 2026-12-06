from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, model_validator

from app.questions.schemas import QuestionType

# ─── Enums (match Prisma) ────────────────────────────────────────────────────


class AttemptStatus(StrEnum):
    IN_PROGRESS = "IN_PROGRESS"
    SUBMITTED = "SUBMITTED"
    GRADED = "GRADED"
    EXPIRED = "EXPIRED"
    NOT_ATTEMPTED = "NOT_ATTEMPTED"


class GradingStatus(StrEnum):
    PENDING = "PENDING"
    AUTO_GRADED = "AUTO_GRADED"
    MANUALLY_GRADED = "MANUALLY_GRADED"


class Correctness(StrEnum):
    FULLY_CORRECT = "FULLY_CORRECT"
    PARTIALLY_CORRECT = "PARTIALLY_CORRECT"
    INCORRECT = "INCORRECT"


# ─── SelectedOption (Prisma: SelectedOption) ─────────────────────────────────


class SelectedOptionCreate(BaseModel):
    """Frontend sends only optionId — server links it to the answer"""

    optionId: str


class SelectedOptionResponse(BaseModel):
    id: str | None = None
    studentExamAnswerId: str | None = None
    optionId: str

    class Config:
        from_attributes = True


# ─── StudentExamAnswer (Prisma: StudentExamAnswer) ──────────────────────────


class StudentAnswerCreate(BaseModel):
    """When starting exam: create empty answer shells per question"""

    questionId: str
    questionType: QuestionType


class StudentAnswerUpdate(BaseModel):
    """When submitting: student fills in their answer for a question"""

    id: str
    textAnswer: str | None = None
    selectedOptions: list[SelectedOptionCreate] | None = None


class StudentAnswerResponse(BaseModel):
    """Full answer record returned from server"""

    id: str
    studentExamId: str
    questionId: str
    questionType: QuestionType
    textAnswer: str | None = None
    marksAwarded: float | None = None
    feedback: str | None = None
    isCorrect: Correctness | None = None
    gradingStatus: GradingStatus | None = GradingStatus.PENDING
    createdAt: datetime
    updatedAt: datetime
    selectedOptions: list[SelectedOptionResponse] | None = None

    class Config:
        from_attributes = True


# ─── StudentExam (Prisma: StudentExam) ───────────────────────────────────────


class StudentExamCreate(BaseModel):
    """When starting exam: frontend sends examId and optional examCode or accessPassword"""

    examId: str
    examCode: str | None = None
    accessPassword: str | None = None


class StudentExamSubmit(BaseModel):
    """When submitting exam: send all answers at once"""

    id: str
    answers: list[StudentAnswerUpdate]

    @model_validator(mode="after")
    def validate_unique_answer_references(self):
        answer_ids = [answer.id for answer in self.answers]
        if len(answer_ids) != len(set(answer_ids)):
            raise ValueError("Each answer may only be submitted once")
        for answer in self.answers:
            option_ids = [item.optionId for item in answer.selectedOptions or []]
            if len(option_ids) != len(set(option_ids)):
                raise ValueError("Each option may only be selected once per answer")
        return self


class StudentExamUpdate(BaseModel):
    """For teacher/admin grading or status updates"""

    id: str
    marksObtained: float | None = None
    status: AttemptStatus | None = None
    submittedAt: datetime | None = None


class StudentExamResponse(BaseModel):
    """Full attempt record returned from server"""

    id: str
    studentId: str
    examId: str
    marksObtained: float | None = None
    startedAt: datetime
    submittedAt: datetime | None = None
    status: AttemptStatus = AttemptStatus.IN_PROGRESS
    isResultsReleased: bool = False
    draftRevision: int = 0
    warningCount: int = 0
    answers: list[StudentAnswerResponse] | None = None

    class Config:
        from_attributes = True


class StudentExamHistoryItem(BaseModel):
    """Row in a student's complete exam history table."""

    id: str
    examId: str
    examTitle: str
    examCode: str
    subject: str | None = None
    examType: str
    scheduledAt: datetime
    submittedAt: datetime | None = None
    status: str
    marksObtained: float | None = None
    maxMarks: int
    percentage: float | None = None
    isResultsReleased: bool

    class Config:
        from_attributes = True


class ExamScoreboardItem(BaseModel):
    """Row in an exam's results scoreboard leaderboard."""

    rank: int
    attemptId: str
    studentId: str
    studentName: str
    rollNo: str
    marksObtained: float
    maxMarks: int
    percentage: float
    status: str
    warningCount: int = 0
    startedAt: datetime | None = None
    submittedAt: datetime | None = None
    # Finished (submitted or deadline-expired) attempts with answers awaiting grading.
    hasPendingGrading: bool = False

    class Config:
        from_attributes = True


class ProctoringViolationRequest(BaseModel):
    """Proctoring violation event reported by student client or exam proctor."""

    violationType: Literal[
        "TAB_SWITCH", "FULLSCREEN_EXIT", "WINDOW_BLUR", "DEVTOOLS",
        "Switched tab or minimized window", "Exited fullscreen",
        "Window lost focus", "Attempted to open DevTools",
    ]
    eventId: UUID | None = None


class StudentDraftAnswerItem(BaseModel):
    """Single question draft answer payload."""

    id: str | None = None
    questionId: str
    textAnswer: str | None = None
    selectedOptions: list[SelectedOptionCreate] | None = None


class StudentExamDraftUpdate(BaseModel):
    """Batched server-side draft autosave request with durable revision and sequence tracking."""

    clientSequence: int = 0
    baseRevision: int | None = None
    answers: list[StudentDraftAnswerItem]

    @model_validator(mode="after")
    def validate_unique_draft_references(self):
        # Duplicates would violate the (answer, option) unique key at commit
        # and surface as a 500 instead of a validation error.
        question_ids = [answer.questionId for answer in self.answers]
        if len(question_ids) != len(set(question_ids)):
            raise ValueError("Each question may only appear once per draft")
        for answer in self.answers:
            option_ids = [item.optionId for item in answer.selectedOptions or []]
            if len(option_ids) != len(set(option_ids)):
                raise ValueError("Each option may only be selected once per answer")
        return self


class StudentExamDraftResponse(BaseModel):
    """Server acknowledgment of draft answer save."""

    attemptId: str
    savedCount: int
    clientSequence: int
    revision: int = 0
    applied: bool = True
    conflict: bool = False
    savedAt: datetime
    timeRemainingSeconds: int | None = None

