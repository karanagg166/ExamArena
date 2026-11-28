"""Per-request agent state: caller identity, DB session, budget, trace and guard inputs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.guardrails.pii import Pseudonymizer
from app.ai.providers.base import LLMResponse
from app.ai.providers.gateway import LLMGateway
from app.users.schemas import UserResponse


class BudgetExceeded(RuntimeError):
    """The run hit its token or step ceiling."""


@dataclass
class TokenBudget:
    max_tokens: int
    max_steps: int
    used_tokens: int = 0
    steps: int = 0
    providers: list[str] = field(default_factory=list)

    def check(self) -> None:
        if self.steps >= self.max_steps:
            raise BudgetExceeded("Agent step limit reached")
        if self.used_tokens >= self.max_tokens:
            raise BudgetExceeded("Agent token budget exhausted")

    def consume(self, response: LLMResponse) -> None:
        self.steps += 1
        self.used_tokens += response.total_tokens
        self.providers.append(response.provider)


ToolStatus = Literal["ok", "denied", "error"]


@dataclass
class ToolCallRecord:
    name: str
    status: ToolStatus
    kind: str = "read"
    reason: str | None = None
    summary: str = ""


@dataclass
class AgentContext:
    user: UserResponse
    session: AsyncSession | None
    gateway: LLMGateway
    request_id: str
    budget: TokenBudget
    scope: dict[str, str] = field(default_factory=dict)
    pseudonymizer: Pseudonymizer = field(default_factory=Pseudonymizer)
    protected: set[str] = field(default_factory=set)
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    drafts: list[dict[str, Any]] = field(default_factory=list)
    student_id: str | None = None

    @property
    def role(self) -> str:
        role = self.user.role
        return str(role.value if hasattr(role, "value") else role).upper()

    @property
    def provider(self) -> str | None:
        return self.budget.providers[-1] if self.budget.providers else None
