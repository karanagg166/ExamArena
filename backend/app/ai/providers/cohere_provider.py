"""Cohere adapter for the gateway, reusing the existing SDK client configuration."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import cohere
import httpx

from app.ai.clients.cohere_client import (
    _sanitize_schema_for_cohere,
    clean_and_extract_json,
)
from app.ai.providers.base import (
    LLMRequest,
    LLMResponse,
    ProviderConfigError,
    ProviderRateLimited,
    ProviderResponseError,
    ProviderTimeout,
    ProviderUnavailable,
)


class CohereProvider:
    name = "cohere"

    def __init__(self, api_key: str | None, model: str, client: Any | None = None):
        self._api_key = api_key
        self.model = model
        self._client = client

    def is_configured(self) -> bool:
        return bool(self._api_key) or self._client is not None

    def _sdk(self, timeout: float) -> Any:
        if self._client is None:
            if not self._api_key:
                raise ProviderConfigError("Cohere key unavailable", provider=self.name)
            self._client = cohere.ClientV2(api_key=self._api_key, timeout=timeout)
        return self._client

    async def generate(self, request: LLMRequest, *, timeout: float) -> LLMResponse:
        sdk = self._sdk(timeout)
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_output_tokens,
        }
        if request.json_schema is not None:
            kwargs["response_format"] = {
                "type": "json_object",
                "schema": _sanitize_schema_for_cohere(request.json_schema),
            }
        started = time.perf_counter()
        try:
            response = await asyncio.to_thread(lambda: sdk.chat(**kwargs))
        except cohere.TooManyRequestsError as exc:
            raise ProviderRateLimited("Cohere rate limit reached", provider=self.name) from exc
        except (cohere.UnauthorizedError, cohere.ForbiddenError) as exc:
            raise ProviderConfigError("Cohere rejected credentials", provider=self.name) from exc
        except (httpx.TimeoutException, TimeoutError, cohere.GatewayTimeoutError) as exc:
            raise ProviderTimeout("Cohere request timed out", provider=self.name) from exc
        except (
            cohere.InternalServerError,
            cohere.ServiceUnavailableError,
            httpx.NetworkError,
        ) as exc:
            raise ProviderUnavailable("Cohere service unavailable", provider=self.name) from exc
        except (cohere.BadRequestError, cohere.UnprocessableEntityError) as exc:
            raise ProviderResponseError("Cohere rejected request", provider=self.name) from exc
        except Exception as exc:  # SDK raises assorted ApiError subclasses
            raise ProviderUnavailable(
                f"Cohere error: {type(exc).__name__}", provider=self.name
            ) from exc

        try:
            text = response.message.content[0].text
        except (AttributeError, IndexError, TypeError):
            raise ProviderResponseError("Cohere response missing content", provider=self.name) from None
        if not isinstance(text, str) or not text.strip():
            raise ProviderResponseError("Cohere returned empty content", provider=self.name)
        tokens = getattr(getattr(response, "usage", None), "tokens", None)
        return LLMResponse(
            text=clean_and_extract_json(text) if request.json_schema else text.strip(),
            provider=self.name,
            model=self.model,
            input_tokens=int(getattr(tokens, "input_tokens", 0) or 0),
            output_tokens=int(getattr(tokens, "output_tokens", 0) or 0),
            latency_ms=round((time.perf_counter() - started) * 1000, 1),
        )
