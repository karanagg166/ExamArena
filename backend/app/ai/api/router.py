"""FastAPI routes for the AI agent layer (``/api/v1/ai/...``)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.agents.supervisor import agents_for_role
from app.ai.api.schemas import (
    AgentInfo,
    AgentListResponse,
    ChatRequest,
    ChatResponse,
    InsightsRequest,
    InsightsResponse,
    ProctoringSummaryResponse,
)
from app.ai.guardrails.rate_limit import AIRateLimitExceeded
from app.ai.providers.base import ProviderError
from app.ai.question_gen.schemas import (
    QuestionGenerationRequest,
    QuestionGenerationResponse,
)
from app.ai.question_gen.service import QuestionSourceRejected
from app.ai.service import AgentService, role_of
from app.ai.tasks import AITasks
from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.rbac import enforce_rbac_permission
from app.users.schemas import UserResponse

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])
CurrentUser = Annotated[UserResponse, Depends(get_current_user)]
Session = Annotated[AsyncSession, Depends(get_db)]
_ID = Path(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


def get_agent_service() -> AgentService:
    return AgentService()


def get_ai_tasks(service: Annotated[AgentService, Depends(get_agent_service)]) -> AITasks:
    return AITasks(service)


def _rate_limited(exc: AIRateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"detail": str(exc)},
        headers={"Retry-After": str(max(1, exc.retry_after))},
    )


def _require_ai(user: UserResponse, action: str = "use") -> None:
    enforce_rbac_permission(user.role, "ai", action, "The AI assistant is not available for your role")


@router.get("/agents", response_model=AgentListResponse)
async def list_agents(current_user: CurrentUser) -> AgentListResponse:
    _require_ai(current_user)
    return AgentListResponse(agents=[
        AgentInfo(name=a.name, title=a.title, description=a.description)
        for a in agents_for_role(role_of(current_user))
    ])


@router.post("/agents/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    current_user: CurrentUser,
    session: Session,
    service: Annotated[AgentService, Depends(get_agent_service)],
):
    _require_ai(current_user)
    try:
        return await service.chat(
            current_user, session, body.message, agent_hint=body.agent,
            scope=body.context.model_dump(exclude_none=True) if body.context else {},
        )
    except AIRateLimitExceeded as exc:
        return _rate_limited(exc)


@router.post("/questions/generate", response_model=QuestionGenerationResponse)
async def generate_questions(
    body: QuestionGenerationRequest,
    current_user: CurrentUser,
    session: Session,
    tasks: Annotated[AITasks, Depends(get_ai_tasks)],
):
    _require_ai(current_user, "author")
    try:
        return await tasks.generate_questions(current_user, session, body)
    except AIRateLimitExceeded as exc:
        return _rate_limited(exc)
    except QuestionSourceRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "AI question generation is temporarily unavailable.") from exc


@router.post("/proctoring/attempts/{attempt_id}/summary", response_model=ProctoringSummaryResponse)
async def proctoring_summary(
    current_user: CurrentUser,
    session: Session,
    tasks: Annotated[AITasks, Depends(get_ai_tasks)],
    attempt_id: str = _ID,
):
    _require_ai(current_user, "review")
    try:
        return await tasks.proctoring_summary(current_user, session, attempt_id)
    except AIRateLimitExceeded as exc:
        return _rate_limited(exc)
    except ProviderError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "AI summary is temporarily unavailable.") from exc


@router.post("/analytics/insights", response_model=InsightsResponse)
async def analytics_insights(
    body: InsightsRequest,
    current_user: CurrentUser,
    session: Session,
    tasks: Annotated[AITasks, Depends(get_ai_tasks)],
):
    _require_ai(current_user, "review")
    try:
        return await tasks.insights(current_user, session, body.scope, body.id)
    except AIRateLimitExceeded as exc:
        return _rate_limited(exc)
    except ProviderError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "AI insights are temporarily unavailable.") from exc
