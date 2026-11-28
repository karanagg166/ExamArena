"""Multi-provider LLM layer: Groq, Gemini, Cohere with fallback, plus a deterministic stub."""

from app.ai.providers.base import (
    AllProvidersFailed,
    LLMMessage,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    ProviderConfigError,
    ProviderError,
    ProviderRateLimited,
    ProviderResponseError,
    ProviderTimeout,
    ProviderUnavailable,
)
from app.ai.providers.factory import build_gateway, get_llm_gateway, resolve_mode
from app.ai.providers.gateway import LLMGateway
from app.ai.providers.stub import StubProvider

__all__ = [
    "AllProvidersFailed",
    "LLMGateway",
    "LLMMessage",
    "LLMProvider",
    "LLMRequest",
    "LLMResponse",
    "ProviderConfigError",
    "ProviderError",
    "ProviderRateLimited",
    "ProviderResponseError",
    "ProviderTimeout",
    "ProviderUnavailable",
    "StubProvider",
    "build_gateway",
    "get_llm_gateway",
    "resolve_mode",
]
