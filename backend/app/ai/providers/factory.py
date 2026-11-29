"""Build the process-wide gateway from settings. Tests and CI resolve to the stub."""

from __future__ import annotations

from functools import lru_cache

from app.ai.providers.base import LLMProvider
from app.ai.providers.circuit import CircuitBreaker
from app.ai.providers.cohere_provider import CohereProvider
from app.ai.providers.gateway import LLMGateway
from app.ai.providers.http_providers import GeminiProvider, GroqProvider
from app.ai.providers.stub import StubProvider
from app.core.config import Settings, settings

OFFLINE_ENVIRONMENTS = {"ci", "test", "testing"}


def resolve_mode(config: Settings) -> str:
    mode = (config.AI_PROVIDER_MODE or "auto").strip().lower()
    if mode in {"stub", "live"}:
        return mode
    if config.COHERE_STUB_MODE or config.ENVIRONMENT.strip().lower() in OFFLINE_ENVIRONMENTS:
        return "stub"
    return "live"


def build_live_providers(config: Settings) -> list[LLMProvider]:
    available: dict[str, LLMProvider] = {
        "groq": GroqProvider(config.GROQ_API_KEY, config.GROQ_MODEL),
        "gemini": GeminiProvider(config.GOOGLE_API_KEY or config.GEMINI_API_KEY, config.GEMINI_MODEL),
        "cohere": CohereProvider(config.COHERE_API_KEY, config.COHERE_MODEL),
    }
    order = [name.strip().lower() for name in config.AI_PROVIDER_ORDER.split(",") if name.strip()]
    providers = [available[name] for name in dict.fromkeys(order) if name in available]
    return providers or list(available.values())


def build_gateway(config: Settings, *, mode: str | None = None) -> LLMGateway:
    resolved = mode or resolve_mode(config)
    breaker = CircuitBreaker(
        failure_threshold=config.AI_BREAKER_FAILURES,
        cooldown_seconds=config.AI_BREAKER_COOLDOWN_SECONDS,
    )
    providers: list[LLMProvider] = (
        [StubProvider()] if resolved == "stub" else build_live_providers(config)
    )
    return LLMGateway(
        providers,
        timeout=config.AI_REQUEST_TIMEOUT_SECONDS,
        max_retries=config.AI_MAX_RETRIES,
        breaker=breaker,
        mode=resolved,
    )


@lru_cache(maxsize=1)
def get_llm_gateway() -> LLMGateway:
    return build_gateway(settings)
