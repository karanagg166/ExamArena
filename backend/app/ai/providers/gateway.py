"""Ordered multi-provider gateway with timeouts, bounded retries, breaker and validation.

Call flow per request::

    for provider in order:
        skip if unconfigured or circuit open
        try up to (1 + max_retries) times for retryable errors (timeout / 5xx / network)
        validate output (JSON schema / caller validator) -> invalid counts as a failure
        on success: close circuit, return
    raise AllProvidersFailed
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
import time
from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.ai.providers.base import (
    AllProvidersFailed,
    LLMMessage,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    ProviderConfigError,
    ProviderError,
    ProviderResponseError,
    ProviderTimeout,
)
from app.ai.providers.circuit import CircuitBreaker
from app.ai.providers.pricing import CallRecord
from app.ai.providers.tracing import trace_llm_call

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)
Validator = Callable[[LLMResponse], None]


class LLMGateway:
    def __init__(
        self,
        providers: Sequence[LLMProvider],
        *,
        timeout: float = 20.0,
        max_retries: int = 1,
        breaker: CircuitBreaker | None = None,
        backoff_seconds: float = 0.5,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        mode: str = "live",
    ):
        if not providers:
            raise ValueError("LLMGateway needs at least one provider")
        self.providers = list(providers)
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.breaker = breaker or CircuitBreaker()
        self.backoff_seconds = backoff_seconds
        self._sleep = sleep
        self.mode = mode
        # Optional per-attempt hook (evals, metrics). Receives counts only, never text.
        self.observer: Callable[[CallRecord], None] | None = None

    def _observe(self, provider: LLMProvider, request: LLMRequest, started: float,
                 response: LLMResponse | None, *, ok: bool = True) -> None:
        if self.observer is None:
            return
        elapsed = (time.perf_counter() - started) * 1000
        if response is None:
            record = CallRecord(provider.name, provider.model, request.purpose,
                                request.estimated_input_tokens(), 0, elapsed, ok=False)
        else:
            record = CallRecord(response.provider, response.model, request.purpose,
                                response.input_tokens or request.estimated_input_tokens(),
                                response.output_tokens, elapsed, ok=ok)
        self.observer(record)

    @property
    def provider_names(self) -> list[str]:
        return [p.name for p in self.providers]

    def status(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "providers": [
                {
                    "name": p.name,
                    "model": p.model,
                    "configured": p.is_configured(),
                    "circuit": self.breaker.state(p.name),
                }
                for p in self.providers
            ],
        }

    async def _call_once(self, provider: LLMProvider, request: LLMRequest) -> LLMResponse:
        try:
            async with asyncio.timeout(self.timeout):
                return await provider.generate(request, timeout=self.timeout)
        except TimeoutError:
            raise ProviderTimeout("Provider call exceeded deadline", provider=provider.name) from None

    async def generate(self, request: LLMRequest, *, validator: Validator | None = None) -> LLMResponse:
        attempts: list[tuple[str, str]] = []
        for provider in self.providers:
            if not provider.is_configured():
                attempts.append((provider.name, "not_configured"))
                continue
            if not self.breaker.allow(provider.name):
                attempts.append((provider.name, "circuit_open"))
                continue
            tries = 0
            while True:
                started = datetime.now(UTC)
                clock = time.perf_counter()
                response = None
                try:
                    response = await self._call_once(provider, request)
                    if validator is not None:
                        validator(response)
                except ProviderConfigError as exc:
                    attempts.append((provider.name, "config_error"))
                    logger.warning("AI provider %s misconfigured: %s", provider.name, exc)
                    break
                except ProviderError as exc:
                    tries += 1
                    # An invalid (schema-failing) response still spent the call's tokens.
                    self._observe(provider, request, clock, response, ok=False)
                    self.breaker.record_failure(provider.name)
                    trace_llm_call(
                        purpose=request.purpose, provider=provider.name, model=provider.model,
                        started=started, outcome="error", error=type(exc).__name__,
                    )
                    retry = exc.retryable and tries <= self.max_retries and self.breaker.allow(provider.name)
                    logger.warning(
                        "AI provider %s failed (%s, try %d)%s", provider.name,
                        type(exc).__name__, tries, "; retrying" if retry else "; falling back",
                    )
                    if not retry:
                        attempts.append((provider.name, type(exc).__name__))
                        break
                    await self._sleep(self.backoff_seconds * (2 ** (tries - 1)) + random.uniform(0, 0.1))
                    continue
                self.breaker.record_success(provider.name)
                self._observe(provider, request, clock, response)
                trace_llm_call(
                    purpose=request.purpose, provider=response.provider, model=response.model,
                    started=started, outcome="ok", input_tokens=response.input_tokens,
                    output_tokens=response.output_tokens,
                )
                return response
        raise AllProvidersFailed("No AI provider produced a valid response", attempts=attempts)

    async def generate_structured(self, request: LLMRequest, model_cls: type[T]) -> tuple[T, LLMResponse]:
        """Generate JSON validated against ``model_cls``; invalid output falls back."""
        if request.json_schema is None:
            request.json_schema = model_cls.model_json_schema()
        parsed: dict[str, T] = {}

        def validate(response: LLMResponse) -> None:
            if len(response.text) > 60_000:
                raise ProviderResponseError("Structured output too large", provider=response.provider)
            try:
                parsed["value"] = model_cls.model_validate_json(response.text)
            except ValidationError:
                raise ProviderResponseError(
                    "Structured output failed schema validation", provider=response.provider
                ) from None

        response = await self.generate(request, validator=validate)
        return parsed["value"], response

    async def extract_structured_json(
        self,
        messages: list[dict[str, str]],
        schema: dict[str, Any],
        temperature: float = 0.0,
        *,
        purpose: str = "grading",
        metadata: dict[str, Any] | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Drop-in replacement for ``CohereClient.extract_structured_json`` (grading)."""

        def validate(response: LLMResponse) -> None:
            try:
                json.loads(response.text)
            except ValueError:
                raise ProviderResponseError("Provider returned non-JSON", provider=response.provider) from None

        request = LLMRequest(
            messages=[LLMMessage(m["role"], m["content"]) for m in messages],  # type: ignore[arg-type]
            purpose=purpose,
            json_schema=schema,
            temperature=temperature,
            max_output_tokens=2048,
            metadata=metadata or {},
        )
        response = await self.generate(request, validator=validate)
        return response.text, {
            "provider": response.provider,
            "model": response.model,
            "duration_ms": response.latency_ms,
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
        }
