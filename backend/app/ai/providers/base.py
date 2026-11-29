"""Provider-neutral request/response types and the error taxonomy used for fallback."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class LLMMessage:
    role: Role
    content: str


@dataclass(slots=True)
class LLMRequest:
    """One model call.

    ``purpose`` names the calling step (router, agent_step, question_generation, ...).
    ``metadata`` carries structured hints that only the deterministic stub provider reads;
    real providers ignore it, so production prompts never depend on it.
    """

    messages: list[LLMMessage]
    purpose: str = "generic"
    json_schema: dict[str, Any] | None = None
    temperature: float = 0.0
    max_output_tokens: int = 1024
    metadata: dict[str, Any] = field(default_factory=dict)

    def estimated_input_tokens(self) -> int:
        # ~4 characters per token is a conservative planning estimate. Providers without
        # native schema enforcement append the schema instruction, so count it too.
        schema = len(schema_instruction(self.json_schema)) if self.json_schema is not None else 0
        return (sum(len(m.content) for m in self.messages) + schema) // 4 + 16


@dataclass(frozen=True, slots=True)
class LLMResponse:
    text: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


class ProviderError(RuntimeError):
    """Base class. ``retryable`` errors may be retried on the same provider."""

    retryable = False

    def __init__(self, message: str, *, provider: str = "unknown"):
        super().__init__(message)
        self.provider = provider


class ProviderConfigError(ProviderError):
    """Provider has no key or an invalid model configuration. Skip it."""


class ProviderTimeout(ProviderError):
    retryable = True


class ProviderRateLimited(ProviderError):
    retryable = False  # retrying a 429 immediately burns quota; fall back instead


class ProviderUnavailable(ProviderError):
    """Network failure or 5xx."""

    retryable = True


class ProviderResponseError(ProviderError):
    """4xx (non-429) or a malformed/empty body. Not retryable on the same provider."""


class AllProvidersFailed(ProviderError):
    """Every configured provider failed or was skipped (open circuit, no key)."""

    def __init__(self, message: str, *, attempts: list[tuple[str, str]]):
        super().__init__(message, provider="gateway")
        self.attempts = attempts


@runtime_checkable
class LLMProvider(Protocol):
    name: str
    model: str

    def is_configured(self) -> bool: ...

    async def generate(self, request: LLMRequest, *, timeout: float) -> LLMResponse: ...


def compact_schema(node: Any, *, in_properties: bool = False) -> Any:
    """Drop ``title``/``description`` annotations (not properties that happen to use those
    names). Pydantic schemas carry long field descriptions the system prompts already state;
    sending them on every structured call roughly doubles the schema's token cost."""
    if isinstance(node, dict):
        return {
            key: compact_schema(value, in_properties=key == "properties" and not in_properties)
            for key, value in node.items()
            if in_properties or key not in ("title", "description") or not isinstance(value, str)
        }
    if isinstance(node, list):
        return [compact_schema(item) for item in node]
    return node


def schema_instruction(schema: dict[str, Any]) -> str:
    """Appended to the system prompt for providers without native schema enforcement."""
    import json

    return (
        "\n\nRespond with a single JSON object only (no markdown fences, no prose) that "
        "conforms to this JSON schema:\n" + json.dumps(compact_schema(schema), separators=(",", ":"))
    )


def strip_json_fences(text: str) -> str:
    value = (text or "").strip()
    if value.startswith("```"):
        lines = value.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        value = "\n".join(lines).strip()
    return value
