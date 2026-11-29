"""HTTP contracts for the AI agent endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.question_gen.schemas import QuestionDraft

AgentName = Literal["tutor", "question_generation", "grading", "analytics", "proctoring"]
ChatStatus = Literal["ok", "blocked", "refused", "error"]
_ID = Field(default=None, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class ChatScope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    examId: str | None = _ID
    attemptId: str | None = _ID
    classId: str | None = _ID
    answerId: str | None = _ID


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=4000)
    agent: AgentName | None = None
    context: ChatScope | None = None


class ToolCallOut(BaseModel):
    name: str
    status: Literal["ok", "denied", "error"]


class ChatResponse(BaseModel):
    agent: str | None
    answer: str
    status: ChatStatus
    reason: str | None = None
    toolCalls: list[ToolCallOut] = Field(default_factory=list)
    drafts: list[QuestionDraft] = Field(default_factory=list)
    advisory: bool = False
    provider: str | None = None
    requestId: str


class AgentInfo(BaseModel):
    name: str
    title: str
    description: str


class AgentListResponse(BaseModel):
    agents: list[AgentInfo]


class SignalCount(BaseModel):
    type: str
    count: int


class ProctoringSummaryResponse(BaseModel):
    attemptId: str
    summary: str
    riskLevel: Literal["LOW", "MEDIUM", "HIGH"]
    signals: list[SignalCount]
    advisory: bool = True
    provider: str | None = None


class InsightsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["overview", "class", "exam"] = "overview"
    id: str | None = _ID


class InsightsResponse(BaseModel):
    scope: str
    insights: str
    highlights: list[str]
    provider: str | None = None
